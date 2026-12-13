"""インタフェースの description / 有効・無効を RESTCONF で変える(ニルヴァーナ用のデモ)。

流れ(実務の変更作業と同じ形にしてある):
  1. 今の設定を RESTCONF GET で読む
  2. 変えたい内容との差分を表示する(ドライラン。ここでは何も変えない)
  3. --apply を付けたときだけ RESTCONF PUT で変更する
  4. もう一度 GET で読み直し、狙いどおりになったか確かめる
  5. CLI の show running-config でも同じ結果か確かめる

使い方:
  # ドライラン(差分を見るだけ)
  python change_interface.py --device catalyst --interface GigabitEthernet1/0/1 \
      --description "Uplink to Core-SW"
  # 差分を確認して問題なければ適用
  python change_interface.py --device catalyst --interface GigabitEthernet1/0/1 \
      --description "Uplink to Core-SW" --apply
"""

import argparse
import difflib
import json
import sys

import nirvana_api as api


def parse_args():
    p = argparse.ArgumentParser(description="RESTCONF でインタフェース設定を変える(ニルヴァーナ用)")
    p.add_argument("--device", default="catalyst", help="ニルヴァーナの device_id(既定: catalyst)")
    p.add_argument("--interface", required=True, help="例: GigabitEthernet1/0/1")
    p.add_argument("--description", help="新しい description")
    state = p.add_mutually_exclusive_group()
    state.add_argument("--enable", action="store_true", help="no shutdown にする")
    state.add_argument("--disable", action="store_true", help="shutdown にする")
    p.add_argument("--apply", action="store_true",
                   help="実際に変更する。付けなければドライラン(差分表示のみ)")
    return p.parse_args()


def desired_changes(args):
    """コマンドライン引数から『変えたい項目』だけの辞書を作る。"""
    changes = {}
    if args.description is not None:
        changes["description"] = args.description
    if args.enable:
        changes["enabled"] = True
    if args.disable:
        changes["enabled"] = False
    return changes


def show_diff(before, after):
    """before/after の JSON を unified diff で表示する。差分があれば True。"""
    a = json.dumps(before, indent=2, ensure_ascii=False).splitlines()
    b = json.dumps(after, indent=2, ensure_ascii=False).splitlines()
    diff = list(difflib.unified_diff(a, b, "現在 (running)", "変更後 (予定)", lineterm=""))
    print("\n".join(diff) if diff else "(差分なし)")
    return bool(diff)


def cli_equivalent(ifname, changes):
    """同じ変更を CLI で入れるとどうなるか(作業手順書に貼る用)。"""
    lines = [f"interface {ifname}"]
    if "description" in changes:
        lines.append(f" description {changes['description']}")
    if "enabled" in changes:
        lines.append(" no shutdown" if changes["enabled"] else " shutdown")
    return "\n".join(lines)


def main():
    args = parse_args()
    changes = desired_changes(args)
    if not changes:
        sys.exit("変える項目がありません(--description / --enable / --disable のどれかを指定)")

    # 1. 今の設定を読む
    before = api.restconf_get_interface(args.device, args.interface)
    after = {**before, **changes}

    # 2. 差分を見せる
    print(f"=== 対象: {args.device} {args.interface} ===")
    if not show_diff(before, after):
        print("すでに狙いどおりの設定です。何もしません。")
        return
    print("\n--- CLI で入れる場合の相当コマンド ---")
    print(cli_equivalent(args.interface, changes))

    if not args.apply:
        print("\nドライランなので変更していません。問題なければ --apply を付けて再実行してください。")
        return

    # 3. 適用
    print("\n=== 適用(RESTCONF PUT) ===")
    api.restconf_put_interface(args.device, args.interface, changes)
    print("PUT 成功 (HTTP 204)")

    # 4. 読み直して確かめる
    now = api.restconf_get_interface(args.device, args.interface)
    ok = all(now.get(k) == v for k, v in changes.items())
    print("\n=== 読み直し(RESTCONF GET) ===")
    print(json.dumps(now, indent=2, ensure_ascii=False))
    print("結果:", "狙いどおり変わりました" if ok else "狙いと違います。確認してください")

    # 5. CLI 側でも確かめる
    print(f"\n=== CLI: show running-config interface {args.interface} ===")
    print(api.cli(args.device, f"show running-config interface {args.interface}"))

    # 元に戻すコマンドを出しておく(切り戻し手順)
    back = []
    if "description" in changes:
        back.append(f'--description "{before.get("description", "")}"')
    if "enabled" in changes:
        back.append("--enable" if before.get("enabled") else "--disable")
    print("切り戻すとき: python change_interface.py "
          f"--device {args.device} --interface {args.interface} {' '.join(back)} --apply")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
