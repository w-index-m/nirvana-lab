"""操作パネルの「AI(ローカル)に次の手を聞く」。

結果の欄に出た失敗のログを、この PC の Ollama(ローカル LLM)に渡して、
次にやることを日本語で返してもらう。
- 送り先は Ollama だけ(クラウドの AI には送らない)。届かなければ設定の案内を返す
- 送る前に password・community・トークンらしき長い文字列を伏せる
- 提案できるボタンは ACTIONS の id だけ(画面の既存のボタンへの案内)。コマンドは実行しない
- 「reload」「write erase」等の危ない命令を含む行は返さない
"""
import json
import os
import re
import time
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

DEFAULT_MODEL = 'qwen2.5:7b'     # 日本語が通じて、普通の PC(メモリ 8GB〜)で動く大きさ
MANUAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'docs', 'nirvana-manual.md')

TOKENISH = re.compile(r'\b[A-Za-z0-9|_\-+/=]{32,}\b')


def scrub(text, limit=4000):
    """秘密を伏せ、長すぎれば末尾(エラーが出やすい方)を残す"""
    text = log_ai.redact(str(text or ''))
    text = TOKENISH.sub('<REDACTED>', text)
    return text[-limit:]


# ── 操作マニュアルから関係のありそうな節を選んで渡す(小さなモデルが画面の言葉で答えるように) ──
_manual_cache = {}


def manual_sections(path=None):
    """[(見出し, 本文)]。マニュアルが無い配布物では []"""
    path = path or MANUAL
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return []
    if _manual_cache.get('key') == (path, mt):
        return _manual_cache['secs']
    text = open(path, encoding='utf-8').read()
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', text)          # 画像は要らない
    secs, head, buf = [], '', []
    for line in text.splitlines():
        if re.match(r'^#{2,3} ', line):
            if head and buf:
                secs.append((head, '\n'.join(buf).strip()))
            head, buf = line.lstrip('#').strip(), []
        elif head:
            buf.append(line)
    if head and buf:
        secs.append((head, '\n'.join(buf).strip()))
    secs = [(h, b) for h, b in secs if b and not h.startswith(('目次', '12.')) and 'AI(ローカル)' not in h]
    _manual_cache.update(key=(path, mt), secs=secs)
    return secs


def _grams(text):
    """日本語は単語の区切りが無いので、2 文字ずつの組と英数字の語で比べる"""
    text = text.lower()
    words = set(re.findall(r'[a-z0-9_]{3,}', text))
    jp = re.sub(r'[\x00-\x7f\s]+', ' ', text)
    return words | {jp[i:i + 2] for i in range(len(jp) - 1) if ' ' not in jp[i:i + 2]}


def manual_snippets(log, limit=2200, path=None):
    """「困ったとき」の表 + 出力と言葉の重なりが大きい節 2 つまで"""
    secs = manual_sections(path)
    if not secs:
        return ''
    q = _grams(log)
    trouble = next(((h, b) for h, b in secs if h.startswith('11.')), None)
    scored = sorted(((len(q & _grams(h + b)) / (1 + len(b) / 2000), h, b) for h, b in secs
                     if not h.startswith('11.')), reverse=True)
    picked = ([trouble] if trouble else []) + [(h, b) for sc, h, b in scored[:2] if sc > 0]
    out, n = [], 0
    for h, b in picked:
        b = b[:900]
        if n + len(b) > limit:
            break
        out.append(f'【{h}】\n{b}')
        n += len(b)
    return '\n\n'.join(out)


def ollama_target(env):
    """(base_url, model)。model は設定が無ければ入っているモデルの先頭(get_models で引く)"""
    base = (env.get('OLLAMA_URL') or 'http://localhost:11434').rstrip('/')
    model = env.get('OLLAMA_MODEL') or (env.get('NIRVANA_AI_MODEL') if (env.get('NIRVANA_AI_PROVIDER') or '').lower() == 'ollama' else '')
    return base, model


def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))   # localhost を社内プロキシに回さない


def get_models(base, timeout=4):
    req = urllib.request.Request(base + '/api/tags', headers={'User-Agent': log_ai.UA})
    with _opener().open(req, timeout=timeout) as r:
        return [m.get('name') for m in json.loads(r.read().decode()).get('models', []) if m.get('name')]


def _ask(base, model, system, user, timeout=240):
    body = {'model': model, 'stream': False, 'format': SCHEMA, 'options': {'temperature': 0.2},
            'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}
    req = urllib.request.Request(base + '/api/chat', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'User-Agent': log_ai.UA})
    with _opener().open(req, timeout=timeout) as r:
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


def ask_next_step(log, context=None, env=None, hint='', ask=None, models=None, manual=None):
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
    ref = manual_snippets(log) if manual is None else manual
    user = ('画面: ' + json.dumps(ctx, ensure_ascii=False)[:1200] + '\n'
            + (f'ルールでの見立て(参考): {hint}\n' if hint else '')
            + (f'操作マニュアルの関係しそうなところ(答えはこの画面の言葉で):\n{ref}\n\n' if ref else '')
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


# ── AI の準備(ボタン 1 つで: Ollama の確認 → モデルの取得 → 試しに 1 回) ──
def ollama_version(base, timeout=4):
    req = urllib.request.Request(base + '/api/version', headers={'User-Agent': log_ai.UA})
    with _opener().open(req, timeout=timeout) as r:
        return json.loads(r.read().decode()).get('version', '?')


def pull_model(base, model, on_progress=None, timeout=3600):
    """/api/pull を流しで読む。on_progress(status, done_bytes, total_bytes)。成功で True"""
    body = json.dumps({'model': model, 'name': model, 'stream': True}).encode()
    req = urllib.request.Request(base + '/api/pull', data=body,
                                 headers={'Content-Type': 'application/json', 'User-Agent': log_ai.UA})
    last = ''
    with _opener().open(req, timeout=timeout) as r:
        for raw in r:
            try:
                d = json.loads(raw.decode('utf-8', 'replace'))
            except ValueError:
                continue
            if d.get('error'):
                raise RuntimeError(d['error'])
            last = d.get('status', last)
            if on_progress:
                on_progress(last, d.get('completed') or 0, d.get('total') or 0)
    return last == 'success'


INSTALL_HELP = (
    'この PC で Ollama が動いていません({base})。\n'
    '・Windows: https://ollama.com/download から「Download for Windows」で入れて起動(タスクトレイにラマの絵が出ます)\n'
    '・別の PC・社内のサーバーで動かすなら、「つなぎ先」タブの AI の OLLAMA_URL にその宛先を入れて「保存」\n'
    '入れたら、もう一度「AI(ローカル)の準備」を押してください')


def prepare(env, on_stage=None, ask=None, pull=None, models=None, version=None):
    """→ (ok, ログ, 使うモデル)"""
    stage = on_stage or (lambda s: None)
    base, model = ollama_target(env)
    model = model or DEFAULT_MODEL
    stage('1/3 Ollama が動いているか確かめています')
    try:
        ver = version() if version else ollama_version(base)
        have = models if models is not None else get_models(base)
    except (OSError, urllib.error.URLError, ValueError):
        return False, INSTALL_HELP.format(base=base), model
    log = [f'Ollama {ver} が動いています({base})']
    if model in have or f'{model}:latest' in have:
        log.append(f'モデル {model} は入っています')
    else:
        stage(f'2/3 モデル {model} を取ってきています(初回は数 GB、数分〜数十分)')
        seen = {'t': 0}

        def prog(status, done, total):
            if time.time() - seen['t'] < 1 and status.startswith('pulling'):
                return
            seen['t'] = time.time()
            pct = f' {done * 100 // total}%({done / 1e9:.1f}/{total / 1e9:.1f} GB)' if total else ''
            stage(f'2/3 モデル {model} を取ってきています: {status}{pct}')
        try:
            ok = (pull or pull_model)(base, model, prog)
        except Exception as e:  # noqa: BLE001
            return False, '\n'.join(log + [f'モデル {model} を取ってこられませんでした: {e}',
                                            'インターネットにつながるか、ディスクの空き(数 GB)を確かめてください']), model
        if not ok:
            return False, '\n'.join(log + [f'モデル {model} の取得が終わりませんでした']), model
        log.append(f'モデル {model} を取ってきました')
    stage('3/3 試しに 1 回聞いています(1〜3 分)')
    t0 = time.time()
    r = ask_next_step('うまくいきませんでした\nこの PC に docker が入っていません。', {'tab': 'conn'},
                      env={**env, 'OLLAMA_MODEL': model}, ask=ask, models=[model], manual='')
    if not r.get('ok'):
        return False, '\n'.join(log + ['試しに聞いたところ、答えを受け取れませんでした:', r.get('note', '')]), model
    log.append(f'試しに聞きました({time.time() - t0:.0f} 秒): {r["cause"][:80]}')
    log.append('準備ができました。失敗が出たら結果の欄の「AI(ローカル)に次の手を聞く」を押してください')
    return True, '\n'.join(log), model


# ── 答えの試験(配る前・モデルを変えたときに、よくある失敗で並べて比べる) ──
EVAL_CASES = [
    {'name': 'docker が無い', 'log': 'うまくいきませんでした\n\nこの PC に docker が入っていません。',
     'expect': {'install_docker'}},
    {'name': 'ディスクの空き不足', 'log': 'うまくいきませんでした\nfailed to register layer: write /var/lib/docker/x: no space left on device',
     'expect': {'prune'}},
    {'name': 'Zabbix のトークン違い', 'log': 'うまくいきませんでした\nZabbix: Not authorized(トークンが違うか期限切れです)',
     'expect': {'goto_conn', 'zcheck'}},
    {'name': 'LibreNMS に届かない', 'log': 'うまくいきませんでした\nLibreNMS(http://192.0.2.10)に届きませんでした: Connection refused',
     'expect': {'goto_conn', 'lcheck'}},
    {'name': 'ポートが使用中', 'log': 'うまくいきませんでした\nポート 8000 を LibreNMS ではないものが使っています',
     'expect': {'goto_svc'}},
    {'name': '装置に届かない', 'log': 'うまくいきませんでした\n装置 192.0.2.1:9339 に届きません(gNMI)。i/o timeout',
     'expect': {'goto_start', ''}},
]


def run_eval(env, cases=None, ask=None, models=None, on_case=None):
    """→ (合っていた数, 件数, 表の文)"""
    cases = cases or EVAL_CASES
    rows, good = [], 0
    for i, c in enumerate(cases, 1):
        if on_case:
            on_case(i, len(cases), c['name'])
        t0 = time.time()
        r = ask_next_step(c['log'], {'tab': 'conn'}, env=env, ask=ask, models=models)
        dt = time.time() - t0
        if not r.get('ok'):
            rows.append(f'× {c["name"]}: 答えなし({r.get("note", "").splitlines()[0][:60]})')
            continue
        hit = r['button'] in c['expect']
        good += hit
        btn = ACTIONS[r['button']][0] if r['button'] else '(ボタンなし)'
        want = ' / '.join(ACTIONS[b][0] if b else '(なしでも可)' for b in sorted(c['expect']))
        conf = {'high': '高', 'medium': '中', 'low': '低'}[r['confidence']]
        rows.append(f'{"○" if hit else "△"} {c["name"]}: {btn}  確からしさ {conf}  {dt:.0f} 秒'
                    + ('' if hit else f'  ← 期待: {want}'))
    model = ollama_target(env)[1] or '(入っている先頭)'
    head = f'AI(ローカル)の答えの試験 ― モデル {model}: {good}/{len(cases)} 件で期待どおりのボタン'
    return good, len(cases), head + '\n\n' + '\n'.join(rows) + (
        '\n\n○=期待どおり △=ボタンが違う ×=答えなし。△が多いときは、OLLAMA_MODEL を大きめのモデルにして比べてください')
