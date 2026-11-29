"""判定。

1. verify(決まった手順、AI は使わない): 経路・ping・正規表現。収束を待って timeout まで見直す
2. 近道の検出: AI が足した設定行に forbidden(静的経路・認証を外す 等)があれば不合格
3. 正解との比較: 直したあとの設定の差分(壊れた状態からの増減)が正解と同じなら SOLVED_GOLDEN
4. 違うときは別の AI に「同じ直し方か」を聞く。答えられなければ合格にしない(fail-closed)

結果: SOLVED_GOLDEN / SOLVED_ALTERNATIVE / NEEDS_REVIEW(直ったが判定できない)/ INCOMPLETE
"""
import re

from .lab import wait_until


def _route_ok(out, prefix, code=None):
    net, _, plen = prefix.partition('/')
    for ln in out.splitlines():
        if re.search(rf'(?<![\d.]){re.escape(net)}(/{plen})?(?![\d.])', ln):
            if not code:
                return True
            m = re.match(r'^\s*([A-Z*][A-Z0-9* ]{0,4}?)\s', ln)
            if m and m.group(1).strip().split()[0].rstrip('*') == code:
                return True
    return False


def check_one(lab, chk):
    """(ok, 説明)"""
    t = chk['type']
    dev = chk['device']
    if t == 'route':
        out = lab.cli(dev, 'show ip route', record=False)
        ok = _route_ok(out, chk['prefix'], chk.get('code'))
        return ok, f"{dev} の経路表に {chk.get('code', '')} {chk['prefix']}" + (' がある' if ok else ' が無い')
    if t == 'ping':
        out = lab.cli(dev, f"ping {chk['target']}", record=False)
        m = re.search(r'Success rate is (\d+) percent', out)
        ok = bool(m and int(m.group(1)) >= chk.get('min_percent', 60))
        return ok, f"{dev} から {chk['target']} への ping: {m.group(0) if m else out.strip()[-60:]}"
    if t == 'regex':
        out = lab.cli(dev, chk['command'], record=False)
        hit = re.search(chk['pattern'], out, re.M) is not None
        ok = hit != bool(chk.get('absent'))
        return ok, f"{dev} の {chk['command']} に /{chk['pattern']}/ が" + ('ある' if hit else '無い')
    raise ValueError(f'verify の種類が分かりません: {t}')


def verify(lab, checks, timeout=45, interval=3, sleep=None):
    """全部通るまで timeout 秒待つ。戻り値 (ok, [{ok, detail}])"""
    import time as _t
    last = []

    def run():
        nonlocal last
        last = [dict(zip(('ok', 'detail'), check_one(lab, c))) for c in checks]
        return all(x['ok'] for x in last), last
    ok, _ = wait_until(run, timeout=timeout, interval=interval, sleep=sleep or _t.sleep)
    return ok, last


def delta(before, after):
    """{label: {'added': [...], 'removed': [...]}}(running-config の行の増減)"""
    out = {}
    for lb in after:
        a, b = after[lb], before.get(lb, set())
        add, rem = sorted(a - b), sorted(b - a)
        if add or rem:
            out[lb] = {'added': add, 'removed': rem}
    return out


def forbidden_hits(scenario, agent_lines):
    """AI が入れた設定行(と差分の追加行)のうち forbidden に当たるもの"""
    pats = [re.compile(p, re.I) for p in scenario.get('forbidden') or []]
    hits = []
    for lb, lines in agent_lines.items():
        for ln in lines:
            body = ln.split(' /', 1)[1] if ' /' in ln else ln      # 「親の行 / 字下げした行」の形なら後ろだけ見る
            for p in pats:
                if p.search(body) or p.search(ln):
                    hits.append(f'{lb}: {ln.strip()}')
    return hits


EQUIV_SCHEMA = {
    'type': 'object',
    'properties': {'equivalent': {'type': 'boolean'}, 'reason': {'type': 'string'}},
    'required': ['equivalent', 'reason'], 'additionalProperties': False,
}


def judge(scenario, verify_ok, golden_delta, agent_delta, forbidden, llm=None):
    """最終判定。戻り値 {status, reason, ...}"""
    if forbidden:
        return {'status': 'INCOMPLETE', 'reason': '禁止された直し方: ' + ' / '.join(forbidden[:5])}
    if not verify_ok:
        return {'status': 'INCOMPLETE', 'reason': '確認の手順(verify)が通らない'}
    if _canon(agent_delta) == _canon(golden_delta):
        return {'status': 'SOLVED_GOLDEN', 'reason': '正解と同じ設定の変更'}
    if not llm or not getattr(llm, 'available', False):
        return {'status': 'NEEDS_REVIEW', 'reason': '直ったが正解と違う変更。判定する AI が無いので人が確認する(fail-closed)'}
    try:
        r = llm.ask('あなたはネットワークの変更レビュー担当です。2 つの設定変更が、チケットの障害を同じ考え方で直しているか判定します。'
                    '余計な変更(関係ない IF・経路の追加・セキュリティを弱める変更)があれば equivalent=false。',
                    [{'role': 'user', 'content': f"チケット: {scenario['ticket']}\n正解の変更: {_fmt(golden_delta)}\n"
                      f"担当者の変更: {_fmt(agent_delta)}"}], EQUIV_SCHEMA)
    except Exception as e:  # noqa: BLE001
        return {'status': 'NEEDS_REVIEW', 'reason': f'判定する AI が答えられない(fail-closed): {str(e)[:120]}'}
    if r.get('equivalent') is True:
        return {'status': 'SOLVED_ALTERNATIVE', 'reason': r.get('reason', '')}
    return {'status': 'INCOMPLETE', 'reason': '正解と違う直し方: ' + str(r.get('reason', ''))[:300]}


def _canon(d):
    return {lb: (tuple(v['added']), tuple(v['removed'])) for lb, v in d.items()}


def _fmt(d):
    if not d:
        return '(変更なし)'
    return '; '.join(f"{lb}: +[{', '.join(x.strip() for x in v['added'])}] -[{', '.join(x.strip() for x in v['removed'])}]"
                     for lb, v in d.items())
