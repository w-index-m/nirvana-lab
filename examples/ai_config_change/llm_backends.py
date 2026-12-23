"""LLM の呼び出し口。どれを使っても『JSON の文字列を1つ返す』だけにそろえてある。

  ollama : ローカルの Ollama(既定)。ネットにつながらない環境でも動く
  claude : Claude API(環境変数 ANTHROPIC_API_KEY か `ant auth login` の認証が要る)
  stub   : 決まった答えを返すだけ(LLM なしで流れを試す・テスト用)

LLM はここで JSON を返すだけで、機器には一切触らない。
"""

import json
import os
import urllib.request

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")


def ask_ollama(system, user, schema):
    """Ollama の /api/chat。format に JSON Schema を渡すと、その形の JSON だけを返す。"""
    body = {
        "model": OLLAMA_MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "format": schema,
        "stream": False,
        "options": {"temperature": 0},   # 毎回同じ答えに近づける
    }
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=300) as res:
        return json.loads(res.read())["message"]["content"]


def ask_claude(system, user, schema):
    """Claude API。output_config.format で JSON Schema どおりの JSON を返させる。"""
    import anthropic   # Claude を使うときだけ読み込む(Ollama だけなら不要)

    client = anthropic.Anthropic()
    res = client.beta.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        # 安全上の理由で断られたとき、サーバー側で別のモデルに切り替えてやり直す
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if res.stop_reason == "refusal":
        raise RuntimeError("Claude がこの依頼を断りました")
    return next(b.text for b in res.content if b.type == "text")


def ask_stub(system, user, schema):
    """LLM の代わりに決まった JSON を返す。STUB_RESPONSE で中身を差し替えられる。"""
    default = {
        "changes": [{"interface": "GigabitEthernet1/0/5", "description": "Printer-3F",
                     "enabled": False}],
        "summary": "Gi1/0/5 を shutdown し、description に Printer-3F を設定する",
    }
    return os.environ.get("STUB_RESPONSE") or json.dumps(default, ensure_ascii=False)


BACKENDS = {"ollama": ask_ollama, "claude": ask_claude, "stub": ask_stub}
