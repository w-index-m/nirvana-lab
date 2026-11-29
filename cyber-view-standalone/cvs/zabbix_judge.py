"""Zabbix の問題を読んで判断する(Zabbix + AI 判断)。

ルールで先にまとめてから、AI には説明をさせる(まとめ方・優先度は毎回同じ結果になるようにルールで決める):
  1. 同じ原因の問題をまとめる: 同じ装置、またはリンクでつながった装置で、2 分以内に続けて出たもの
     (5 分だと、起動直後の「再起動」と数分後の別の障害が 1 つにまとまってしまった。本物の Zabbix で確認)
  2. 根本を選ぶ: 装置に届かない > 再起動 > 温度・電源 > リンク断 > CPU > メモリ > 速度 > エラー > その他。同じ種類なら早く出た方
  3. 優先度: P1(重度以上か装置に届かない・未解決)/ P2(軽度以上・未解決)/ P3(それ以外)/ 解決済み
  4. 根拠: まとめに使った問題(イベント ID・時刻・重大度)をそのまま並べる
"""
import re
import time

KINDS = [
    ('unreachable', re.compile(r'unavailable by icmp|no snmp data|not available|unreachable|is down$|host.*down', re.I),
     '装置に届かない'),
    ('reboot', re.compile(r'has been restarted|restarted|uptime is less', re.I), '再起動'),
    ('env', re.compile(r'temperature|fan|power supply|psu|電源|温度', re.I), '温度・ファン・電源'),
    ('link', re.compile(r'link down|operational status|interface .*down', re.I), 'リンク断'),
    ('cpu', re.compile(r'cpu', re.I), 'CPU 高負荷'),
    ('memory', re.compile(r'memory', re.I), 'メモリ不足'),
    ('speed', re.compile(r'lower speed|half.?duplex|speed', re.I), '速度・デュプレックスの低下'),
    ('errors', re.compile(r'error|discard|crc', re.I), 'エラー・破棄の増加'),
]
ROOT_RANK = {k: i for i, (k, _, _) in enumerate(KINDS)}
ROOT_RANK['other'] = len(KINDS)
LABEL = {k: lb for k, _, lb in KINDS}
LABEL['other'] = 'その他'
SEV_NAME = {5: '致命的', 4: '重度', 3: '軽度', 2: '警告', 1: '情報', 0: '未分類'}


def kind_of(name):
    for k, rx, _ in KINDS:
        if rx.search(name or ''):
            return k
    return 'other'


def _when(t):
    return time.strftime('%H:%M:%S', time.localtime(t)) if t else '-'


def correlate(problems, links=(), window=120, now=None):
    """problems: [{eventid, dev, host, name, severity(0-5), clock, resolved_at(None 可)}]
    links: [(dev_a, dev_b)] つながり。戻り値: 優先度の高い順の incident のリスト"""
    now = time.time() if now is None else now
    ps = sorted(problems, key=lambda p: (p['clock'], str(p['eventid'])))
    parent = list(range(len(ps)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        parent[find(i)] = find(j)

    adj = {}
    for a, b in links:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            if ps[j]['clock'] - ps[i]['clock'] > window:
                break
            a, b = ps[i].get('dev'), ps[j].get('dev')
            if a and b and (a == b or b in adj.get(a, ())):
                union(i, j)
    groups = {}
    for i, p in enumerate(ps):
        groups.setdefault(find(i), []).append(p)

    out = []
    for g in groups.values():
        for p in g:
            p.setdefault('kind', kind_of(p['name']))
        root = min(g, key=lambda p: (ROOT_RANK[p['kind']], p['clock']))
        open_ = [p for p in g if not p.get('resolved_at')]
        sev = max(int(p.get('severity', 0)) for p in g)
        devs = sorted({p.get('host') or p.get('dev') or '?' for p in g})
        start = min(p['clock'] for p in g)
        end = None if open_ else max(p['resolved_at'] for p in g)
        if not open_:
            prio = 'resolved'
        elif max(int(p.get('severity', 0)) for p in open_) >= 4 or any(p['kind'] == 'unreachable' for p in open_):
            prio = 'P1'
        elif max(int(p.get('severity', 0)) for p in open_) >= 3:
            prio = 'P2'
        else:
            prio = 'P3'
        symptoms = [p for p in g if p is not root]
        expl = f"{root.get('host') or root.get('dev')}: {LABEL[root['kind']]}({root['name']})"
        same = [p for p in symptoms if p['kind'] == root['kind']]
        other = [p for p in symptoms if p['kind'] != root['kind']]
        hosts = lambda ps: ', '.join(sorted({p.get('host') or p.get('dev') for p in ps}))  # noqa: E731
        if same:
            expl += f"。同じ時間帯に {hosts(same)} でも同じ「{LABEL[root['kind']]}」が {len(same)} 件"
        if other:
            expl += (f"。{hosts(other)} の {len(other)} 件({'・'.join(sorted({LABEL[p['kind']] for p in other}))})は"
                     + ('これに続いて出た症状とみられる' if root['kind'] in ('unreachable', 'reboot', 'env', 'link')
                        else '同じ時間帯に出ている'))
        timeline = []
        for p in g:
            timeline.append({'t': p['clock'], 'what': 'start', 'host': p.get('host'), 'name': p['name']})
            if p.get('resolved_at'):
                timeline.append({'t': p['resolved_at'], 'what': 'resolved', 'host': p.get('host'), 'name': p['name']})
        timeline.sort(key=lambda x: x['t'])
        out.append({
            'id': str(root['eventid']), 'priority': prio, 'status': 'open' if open_ else 'resolved',
            'root': {'eventid': str(root['eventid']), 'host': root.get('host'), 'dev': root.get('dev'),
                     'name': root['name'], 'kind': root['kind'], 'label': LABEL[root['kind']]},
            'explanation': expl, 'severity': sev, 'severity_name': SEV_NAME.get(sev, str(sev)),
            'devices': devs, 'count': len(g), 'open': len(open_), 'start': start, 'end': end,
            'duration': round((end or now) - start),
            'eventids': [str(p['eventid']) for p in g],
            'evidence': [f"{_when(p['clock'])} [{SEV_NAME.get(int(p.get('severity', 0)), p.get('severity'))}] "
                         f"{p.get('host') or p.get('dev')}: {p['name']} (eventid {p['eventid']})"
                         + (f" → {_when(p['resolved_at'])} 解決" if p.get('resolved_at') else '')
                         for p in sorted(g, key=lambda p: p['clock'])],
            'timeline': timeline,
        })
    order = {'P1': 0, 'P2': 1, 'P3': 2, 'resolved': 3}
    out.sort(key=lambda x: (order[x['priority']], -x['severity'], -x['count'], -x['start']))
    return out


def ai_rows(incidents):
    """AI に渡す行(ログ解析と同じ形)。1 件の問題 = 1 行、解決も 1 行"""
    rows = []
    for inc in incidents:
        for e in inc['timeline']:
            sev = 6 if e['what'] == 'resolved' else (2 if inc['severity'] >= 4 else 4)
            tag = 'RESOLVED' if e['what'] == 'resolved' else 'PROBLEM'
            rows.append({'t': e['t'], 'dev': inc['root']['dev'], 'host': e['host'], 'sev': sev,
                         'msg': f"%ZABBIX-{sev}-{tag}: {e['name']} (incident {inc['id']} {inc['priority']})"})
    rows.sort(key=lambda r: r['t'])
    return rows


def summary(incidents):
    """AI が無いときの説明(まとめた結果を、優先度の高い順に 1 文ずつ)"""
    open_ = [i for i in incidents if i['status'] == 'open']
    if not open_:
        return f"未解決の問題はありません(解決済み {len(incidents)} 件)。"
    head = f"未解決のまとまり {len(open_)} 件。先に見るのは {open_[0]['priority']} の {open_[0]['root']['host']}「{open_[0]['root']['label']}」。"
    return head + ' / '.join(f"{i['priority']} {i['root']['host']} {i['root']['label']}({i['count']} 件)" for i in open_[:5])


def write_back_message(inc, ai_summary=''):
    """Zabbix の問題に付けるコメント(event.acknowledge の message、2048 文字まで)"""
    msg = (f"[Nirvana] {inc['priority']} {inc['explanation']}。関連 {inc['count']} 件"
           f"(eventid {', '.join(inc['eventids'][:10])})")
    if ai_summary:
        msg += f"。説明: {ai_summary}"
    return msg[:2048]
