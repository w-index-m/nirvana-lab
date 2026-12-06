"""操作パネルの「AI(ローカル)に次の手を聞く」。

結果の欄に出た失敗のログを、この PC の Ollama(ローカル LLM)に渡して、
次にやることを日本語で返してもらう。
- 送り先は Ollama だけ(クラウドの AI には送らない)。届かなければ設定の案内を返す
- 送る前に password・community・トークンらしき長い文字列を伏せる
- 提案できるボタンは ACTIONS の id だけ(画面の既存のボタンへの案内)。コマンドは実行しない
- 「reload」「write erase」等の危ない命令を含む行は返さない
"""
import json
import re
import urllib.error
import urllib.request

from . import log_ai

# AI が勧めてよいボタン(id → 画面の文言、AI に渡す説明)
ACTIONS = {
    'install_docker': ('docker を入れる', 'WSL(Ubuntu)に docker と docker compose を入れる'),
    'prune': ('使っていない docker のデータを片付ける', '名前の無い docker イメージと作業用キャッシュを消して空きを作る'),
    'lab_open': ('検証用 LibreNMS の欄を開く', '「つなぎ先」タブの検証用 LibreNMS の欄を開く(立て直す・消す)'),
    'zcheck': ('Zabbix につながるか試す', 'Zabbix の URL・トークンが正しいか試す'),
    'lcheck': ('LibreNMS につながるか試す', 'LibreNMS の URL・トークンが正しいか試す'),
    'goto_start': ('「はじめる」タブを開く', 'モード・装置の IP・パスワードを入れて開始する画面'),
    'goto_conn': ('「つなぎ先」タブを開く', 'Zabbix・LibreNMS・AI の URL やトークンを入れる画面'),
    'goto_svc': ('「稼働状況」タブを開く', '各サービス(WSL・gnmic・Prometheus・ニルヴァーナ等)の起動・停止・ログ'),
    'goto_auto': ('「自動起動」タブを開く', 'ログオン時の自動起動、WSL を起こしたら docker も起動する設定'),
}

SCHEMA = {
    'type': 'object',
    'properties': {
        'cause': {'type': 'string'},
        'steps': {'type': 'array', 'items': {'type': 'string'}},
        'button': {'type': 'string'},
        'confidence': {'type': 'string', 'enum': ['low', 'medium', 'high']},
    },
    'required': ['cause', 'steps', 'button', 'confidence'],
}

SYSTEM = (
    'あなたはネットワーク可視化ツール「ニルヴァーナ」の操作パネル(ブラウザの設定画面)の案内役です。'
    '利用者はコマンド操作に慣れていません。失敗したときの出力を読み、原因の見立てと、次にやることを'
    '画面のボタン操作で日本語で答えてください。'
    '・steps は 3 つまで、1 つ 80 文字以内。ターミナルのコマンドは書かない(どうしても必要なときだけ 1 行)'
    '・button は次の一覧の id から 1 つ、合うものが無ければ空文字: {actions}'
    '・出力から分からないことは推測で断定せず、confidence を low にする'
    '・装置の再起動・設定の消去・データの削除は勧めない'
)

TOKENISH = re.compile(r'\b[A-Za-z0-9|_\-+/=]{32,}\b')


def scrub(text, limit=4000):
    """秘密を伏せ、長すぎれば末尾(エラーが出やすい方)を残す"""
    text = log_ai.redact(str(text or ''))
    text = TOKENISH.sub('<REDACTED>', text)
    return text[-limit:]


def ollama_target(env):
    """(base_url, model)。model は設定が無ければ入っているモデルの先頭(get_models で引く)"""
    base = (env.get('OLLAMA_URL') or 'http://localhost:11434').rstrip('/')
    model = env.get('OLLAMA_MODEL') or (env.get('NIRVANA_AI_MODEL') if (env.get('NIRVANA_AI_PROVIDER') or '').lower() == 'ollama' else '')
    return base, model


def get_models(base, timeout=4):
    req = urllib.request.Request(base + '/api/tags', headers={'User-Agent': log_ai.UA})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # localhost を社内プロキシに回さない
    with opener.open(req, timeout=timeout) as r:
        return [m.get('name') for m in json.loads(r.read().decode()).get('models', []) if m.get('name')]


def _ask(base, model, system, user, timeout=240):
    body = {'model': model, 'stream': False, 'format': SCHEMA, 'options': {'temperature': 0.2},
            'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}
    req = urllib.request.Request(base + '/api/chat', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'User-Agent': log_ai.UA})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as r:
        d = json.loads(r.read().decode())
    return log_ai._loose_json(d['message']['content'])


def clean(result, allowed=None):
    """AI の答えを画面に出せる形に(ボタンは一覧のものだけ、危ない命令の行は落とす)"""
    allowed = set(allowed or ACTIONS)
    steps, dropped = [], 0
    for s in (result.get('steps') or [])[:5]:
        s = str(s).strip()
        if not s:
            continue
        if any(log_ai.BLOCKED.search(part) for part in re.split(r'[`「」\n]', s)):
            dropped += 1
            continue
        steps.append(s[:200])
    btn = str(result.get('button') or '').strip()
    conf = result.get('confidence') if result.get('confidence') in ('low', 'medium', 'high') else 'low'
    return {'cause': str(result.get('cause') or '').strip()[:400], 'steps': steps[:3],
            'button': btn if btn in allowed else '', 'confidence': conf, 'dropped': dropped}


def ask_next_step(log, context=None, env=None, hint='', ask=None, models=None):
    """→ {'ok', 'source': 'ollama'|'none', 'model', 'cause', 'steps', 'button', 'confidence', 'note'}"""
    env = env or {}
    base, model = ollama_target(env)
    if ask is None:
        try:
            have = models if models is not None else get_models(base)
        except (OSError, urllib.error.URLError, ValueError) as e:
            return {'ok': False, 'source': 'none', 'note': (
                f'この PC の Ollama({base})に届きませんでした({e.__class__.__name__})。\n'
                '・Ollama を入れて起動してください(https://ollama.com からインストール → 「ollama pull qwen2.5:7b」)\n'
                '・別の場所で動かしているなら「つなぎ先」タブの AI に OLLAMA_URL を入れて「保存」\n'
                + (f'\nAI を使わない見立て: {hint}' if hint else ''))}
        if not have:
            return {'ok': False, 'source': 'none', 'note': (
                'Ollama は動いていますが、モデルが 1 つも入っていません。「ollama pull qwen2.5:7b」で入れてください'
                + (f'\n\nAI を使わない見立て: {hint}' if hint else ''))}
        if not model or model not in have and f'{model}:latest' not in have:
            model = have[0]
        ask = lambda s, u: _ask(base, model, s, u)  # noqa: E731
    actions = '; '.join(f'{k}={v[1]}' for k, v in ACTIONS.items())
    ctx = context or {}
    user = ('画面: ' + json.dumps(ctx, ensure_ascii=False)[:1200] + '\n'
            + (f'ルールでの見立て(参考): {hint}\n' if hint else '')
            + '結果の欄に出た出力:\n' + scrub(log))
    try:
        res = clean(ask(SYSTEM.format(actions=actions), user))
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'source': 'ollama', 'model': model, 'note': (
            f'Ollama({model})から答えを受け取れませんでした: {e}'
            + (f'\n\nAI を使わない見立て: {hint}' if hint else ''))}
    if not res['cause'] and not res['steps']:
        return {'ok': False, 'source': 'ollama', 'model': model,
                'note': 'AI が答えを返しませんでした' + (f'\n\nAI を使わない見立て: {hint}' if hint else '')}
    return {'ok': True, 'source': 'ollama', 'model': model, **res}


def render(r):
    """画面の結果の欄に出す文"""
    if not r.get('ok'):
        return r.get('note', '答えを受け取れませんでした')
    conf = {'high': '高', 'medium': '中', 'low': '低'}[r['confidence']]
    lines = [f'AI(ローカル {r.get("model", "")})の見立て ― 確からしさ: {conf}', '', '原因の見立て:', '  ' + (r['cause'] or '(不明)')]
    if r['steps']:
        lines += ['', '次にやること:'] + [f'  {i}. {s}' for i, s in enumerate(r['steps'], 1)]
    if r['button']:
        lines += ['', f'下の「{ACTIONS[r["button"]][0]}」が近道です。']
    if r.get('dropped'):
        lines += ['', f'(危ない操作を含む提案 {r["dropped"]} 件は表示しませんでした)']
    lines += ['', '※ AI の提案は参考意見です。押す前に内容を確かめてください。何も自動では実行しません。']
    return '\n'.join(lines)
