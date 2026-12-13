"""日本語の依頼から、LLM に『変更の中身』だけを作らせて、人が承認してから RESTCONF で入れる。

  依頼(日本語) → LLM が JSON を返す → スクリプトが中身を検査 → 差分を表示
  → 人が y で承認 → 決まったコード(change_interface.py と同じ RESTCONF PUT)で適用 → 読み直し

LLM は機器に触らない。LLM の出力は「許可した項目だけ・実在するインタフェースだけ」に
通るかを検査し、通らなければ理由を LLM に返してやり直させ、それでもだめなら何もしない。

使い方:
  python ai_change.py "Gi1/0/5 を止めて、説明に Printer-3F と入れて"
  python ai_change.py --backend claude "Gi1/0/2 の説明を To-PC-2 にして"
  python ai_change.py --backend stub "(何でもよい。決まった答えで流れを試す)"
"""

import argparse
import json
import re
import sys

import llm_backends
import nirvana_api as api
from change_interface import cli_equivalent, show_diff

MAX_TRIES = 3          # LLM の答えが検査に通らないときに、やり直させる回数の上限
MAX_CHANGES = 5        # 1回の依頼で変えてよいインタフェースの数
DESC_RE = re.compile(r"^[\x20-\x7e]{0,80}$")   # description は半角の表示文字 80 文字まで

# LLM に返させる形。ここに無い項目(IP・VLAN など)は作れない。
SCHEMA = {
    "type": "object",
    "properties": {
        "changes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "interface": {"type": "string"},
                    "description": {"type": ["string", "null"]},
                    "enabled": {"type": ["boolean", "null"]},
                },
                "required": ["interface", "description", "enabled"],
                "additionalProperties": False,
            },
        },
        "summary": {"type": "string"},
    },
    "required": ["changes", "summary"],
    "additionalProperties": False,
}

SYSTEM = """あなたはネットワーク機器の変更内容を JSON で作る係です。機器には触れません。
変えてよいのはインタフェースの description と enabled(true=no shutdown, false=shutdown)だけです。
- interface は、下の一覧にある名前をそのまま使う(Gi1/0/5 は GigabitEthernet1/0/5)
- 変えない項目は null にする
- description は半角英数字と記号だけ、80 文字以内
- 依頼がこの範囲でできないときは changes を空にして、summary に理由を書く
- summary には変更内容を日本語で1文で書く"""


def validate(raw, current):
    """LLM の答えを検査し、(変更のリスト, 要約) を返す。だめなら ValueError。"""
    try:
        data = json.loads(raw)
    except ValueError:
        raise ValueError("JSON として読めません")
    if not isinstance(data, dict) or set(data) != {"changes", "summary"}:
        raise ValueError("最上位は changes と summary の2つだけにしてください")
    changes = data["changes"]
    if not isinstance(changes, list):
        raise ValueError("changes はリストにしてください")
    if not changes:
        raise ValueError(f"変更がありません(LLM の説明: {data['summary']})")
    if len(changes) > MAX_CHANGES:
        raise ValueError(f"一度に変えられるのは {MAX_CHANGES} 個までです")
    checked = []
    for c in changes:
        if not isinstance(c, dict) or set(c) - {"interface", "description", "enabled"}:
            raise ValueError(f"許可していない項目があります: {c}")
        name = c.get("interface")
        if name not in current:
            raise ValueError(f"存在しないインタフェースです: {name}")
        item = {}
        if c.get("description") is not None:
            if not isinstance(c["description"], str) or not DESC_RE.match(c["description"]):
                raise ValueError(f"description は半角の表示文字 80 文字までです: {c['description']!r}")
            item["description"] = c["description"]
        if c.get("enabled") is not None:
            if not isinstance(c["enabled"], bool):
                raise ValueError(f"enabled は true か false にしてください: {c['enabled']!r}")
            item["enabled"] = c["enabled"]
        if not item:
            raise ValueError(f"{name} に変える項目がありません")
        checked.append((name, item))
    return checked, str(data["summary"])


def ask_llm(backend, request, current):
    """LLM に聞き、検査に通るまで最大 MAX_TRIES 回やり直す。通らなければ終了。"""
    listing = "\n".join(f"- {n}: enabled={i.get('enabled')}, description={i.get('description')!r}"
                        for n, i in current.items())
    user = f"今のインタフェース一覧:\n{listing}\n\n依頼: {request}"
    for n in range(1, MAX_TRIES + 1):
        raw = backend(SYSTEM, user, SCHEMA)
        print(f"--- LLM の答え({n}回目) ---\n{raw}")
        try:
            return validate(raw, current)
        except ValueError as e:
            print(f"検査で不合格: {e}")
            user += f"\n\n前の答えは使えませんでした(理由: {e})。条件を守って作り直してください。"
    sys.exit("LLM の答えが検査に通らなかったので、何も変更せずに終わります。")


def main():
    p = argparse.ArgumentParser(description="日本語の依頼から LLM が変更案を作り、承認後に RESTCONF で入れる")
    p.add_argument("request", help='例: "Gi1/0/5 を止めて、説明に Printer-3F と入れて"')
    p.add_argument("--device", default="catalyst", help="ニルヴァーナの device_id(既定: catalyst)")
    p.add_argument("--backend", default="ollama", choices=sorted(llm_backends.BACKENDS),
                   help="LLM の種類(既定: ollama)")
    args = p.parse_args()

    # 1. 今の設定を読む(LLM に渡す一覧と、検査に使う)
    current = {i["name"]: i for i in api.restconf_get_all_interfaces(args.device)}

    # 2. LLM に変更案を作らせ、検査する
    print(f"=== 依頼: {args.request}(LLM: {args.backend}) ===")
    changes, summary = ask_llm(llm_backends.BACKENDS[args.backend], args.request, current)

    # 3. 差分を見せる
    print(f"\n=== 変更案: {summary} ===")
    todo = []
    for name, item in changes:
        print(f"\n[{args.device} {name}]")
        if show_diff(current[name], {**current[name], **item}):
            print(cli_equivalent(name, item))
            todo.append((name, item))
    if not todo:
        print("すでに狙いどおりの設定です。何もしません。")
        return

    # 4. 人が承認する(y 以外は中止)
    answer = input("\nこの内容で適用しますか? [y/N] ").strip().lower()
    if answer != "y":
        print("中止しました。何も変更していません。")
        return

    # 5. 決まったコードで適用し、読み直して確かめる
    ok = True
    for name, item in todo:
        api.restconf_put_interface(args.device, name, item)
        now = api.restconf_get_interface(args.device, name)
        good = all(now.get(k) == v for k, v in item.items())
        ok &= good
        print(f"{name}: {'狙いどおり変わりました' if good else '狙いと違います'} -> {json.dumps(now, ensure_ascii=False)}")
        print(api.cli(args.device, f"show running-config interface {name}"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
