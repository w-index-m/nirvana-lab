"""LLDP / CDP の近隣テーブルで、機器間リンクの配線を確かめる。

リンク(a の iface_a ⇔ b の iface_b)ごとに、両端の近隣テーブルを見比べて状態を付ける。

- ``ok``            両側が互いを見ていて、ポートも一致
- ``one_side``      片側だけが相手を見ている(相手側で LLDP/CDP がオフ、受信だけ止まっている、片方向の故障)
- ``port_mismatch`` 両側が互いを見ているが、名乗るポートが合わない(配線の間違い、途中に別の機器)
- ``none``          どちらも見ていない(LLDP/CDP を使っていないリンク。色は変えない)

前回まで近隣テーブルにあった組が、2回続けて両側から消えたら ``gone`` として別に返す
(近隣テーブルは保持時間の間は古い相手を残すので、1回の欠けでは出さない)。

入力は装置ごとの近隣の一覧 ``[{'device': 相手のホスト名, 'local_if': 自分のポート, 'remote_if': 相手のポート,
'proto': 'lldp'|'cdp'}]`` だけなので、エミュレーターでも実機(SNMP の lldpRemTable / cdpCacheTable、
show lldp/cdp neighbors)でも同じように使える。設計は docs/real-device-ingest.md の 4 章。
"""
import re
import time

_IF_ABBR = (
    ('hundredgigabitethernet', 'hu'), ('fortygigabitethernet', 'fo'), ('twentyfivegige', 'twe'),
    ('tengigabitethernet', 'te'), ('gigabitethernet', 'gi'), ('fastethernet', 'fa'),
    ('ethernet', 'eth'), ('port-channel', 'po'), ('loopback', 'lo'), ('vlan', 'vl'),
)


def norm_port(name):
    """ポート名をそろえる(GigabitEthernet1/0/1 → gi1/0/1、Gi1/0/1 → gi1/0/1、空白は詰める)"""
    s = re.sub(r'\s+', '', str(name or '')).lower()
    for full, ab in _IF_ABBR:
        if s.startswith(full):
            return ab + s[len(full):]
    m = re.match(r'([a-z\-]+)(\d.*)$', s)
    if m:
        head, rest = m.groups()
        for full, ab in _IF_ABBR:
            if full.startswith(head) and len(head) >= 2:
                return ab + rest
    return s


def neighbors_from_state(state):
    """エミュレーターの DeviceState から近隣の一覧を作る(LLDP と CDP をまとめる)"""
    out = []
    for n in getattr(state, 'lldp_neighbors', None) or []:
        out.append({'device': n.get('system_name') or n.get('device'), 'local_if': n.get('local_if'),
                    'remote_if': n.get('port_id'), 'proto': 'lldp'})
    for n in getattr(state, 'cdp_neighbors', None) or []:
        out.append({'device': n.get('device'), 'local_if': n.get('local_if'),
                    'remote_if': n.get('port'), 'proto': 'cdp'})
    return out


def _find(nbrs, host):
    """相手のホスト名に当たる近隣を返す(LLDP を優先)"""
    hit = [n for n in nbrs if n.get('device') == host]
    hit.sort(key=lambda n: 0 if n.get('proto') == 'lldp' else 1)
    return hit[0] if hit else None


def classify_link(host_a, host_b, nbrs_a, nbrs_b):
    """1本のリンクの状態と、両側が名乗るポートを返す"""
    na, nb = _find(nbrs_a, host_b), _find(nbrs_b, host_a)
    res = {'status': 'none', 'proto': (na or nb or {}).get('proto'),
           # a から見た「自分のポート ⇔ 相手(b)のポート」、b から見た同じもの
           'a_local': (na or {}).get('local_if'), 'a_says_b': (na or {}).get('remote_if'),
           'b_local': (nb or {}).get('local_if'), 'b_says_a': (nb or {}).get('remote_if'),
           'seen_by': [h for h, n in ((host_a, na), (host_b, nb)) if n]}
    if na and nb:
        same = (norm_port(na.get('remote_if')) == norm_port(nb.get('local_if'))
                and norm_port(nb.get('remote_if')) == norm_port(na.get('local_if')))
        res['status'] = 'ok' if same else 'port_mismatch'
    elif na or nb:
        res['status'] = 'one_side'
    return res


class GoneTracker:
    """前回まで見えていた近隣の組が消えたことを覚えておく"""

    def __init__(self, misses=2, keep=3600, min_age=20):
        # 画面の複数の場所が同じ周期に続けて読むことがあるので、回数に加えて「最後に見えてから min_age 秒」も要る
        self.misses, self.keep, self.min_age = misses, keep, min_age
        self.known = {}     # (host_x, host_y) → {'a','b','host_a','host_b','port_a','port_b','miss','last_seen','gone_at'}

    def update(self, seen, now=None):
        """seen: 今見えている組 [{'a','b','host_a','host_b','port_a','port_b'}]。消えた組の一覧を返す"""
        now = time.time() if now is None else now
        cur = {}
        for s in seen:
            key = tuple(sorted((s['host_a'], s['host_b'])))
            cur[key] = s
        for key, s in cur.items():
            self.known[key] = {**s, 'miss': 0, 'last_seen': now, 'gone_at': None}
        gone = []
        for key, k in list(self.known.items()):
            if key in cur:
                continue
            k['miss'] += 1
            if k['miss'] >= self.misses and now - k['last_seen'] >= self.min_age:
                if k['gone_at'] is None:
                    k['gone_at'] = now
                if now - k['gone_at'] > self.keep:
                    del self.known[key]
                    continue
                gone.append({x: k[x] for x in ('a', 'b', 'host_a', 'host_b', 'port_a', 'port_b',
                                               'last_seen', 'gone_at')})
        return gone


def annotate(links, neighbors_by_dev, tracker=None, now=None):
    """links の各要素に 'nbr' を付け、消えた組の一覧を返す。

    links: [{'a','b','host_a','host_b', ...}]、neighbors_by_dev: {装置ID: 近隣の一覧}
    """
    seen = []
    for ln in links:
        r = classify_link(ln['host_a'], ln['host_b'],
                          neighbors_by_dev.get(ln['a'], []), neighbors_by_dev.get(ln['b'], []))
        ln['nbr'] = r
        if r['status'] != 'none':
            seen.append({'a': ln['a'], 'b': ln['b'], 'host_a': ln['host_a'], 'host_b': ln['host_b'],
                         'port_a': r['a_local'] or r['b_says_a'], 'port_b': r['b_local'] or r['a_says_b']})
    return tracker.update(seen, now) if tracker else []
