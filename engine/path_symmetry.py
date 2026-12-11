"""
経路の非対称チェック(行きと帰りで通る機器が違う所を探す)

各ルータのルーティングテーブルを集め、宛先ごとに1ホップずつ辿って行きの経路と
帰りの経路を出し、通る機器が違えば「非対称」として出す。同じ辿り方で次も見つかる:

- ループ        : 同じ機器に2回戻ってくる
- ブラックホール : 途中の機器に宛先への経路が無い / Null0 に捨てられる / 次ホップの持ち主がいない
- ECMP          : 1台で次ホップが複数に分かれる(分岐ごとに経路を辿る)

非対称そのものは ECMP や意図した設計でも起きる。問題になりやすいのは、片側の経路
だけにファイアウォール・NAT・ロードバランサなど状態を持つ機器が入る場合
(戻りのパケットがセッションを知らない機器に着いて捨てられる)なので、そこを
severity='high' として強調する。

計算部分(check_symmetry / trace)はエミュレータに依存しない。入力は次の形の dict:

    {
      "R1": {
        "stateful": false,              # FW / NAT / LB なら true
        "interfaces": [{"name": "Gi0/0", "ip": "10.0.12.1", "prefix": 30}, ...],
        "routes": [
          {"network": "10.0.0.0", "prefix": 24, "connected": true, "iface": "Gi0/1"},
          {"network": "0.0.0.0",  "prefix": 0,  "next_hops": ["10.0.12.2"]},
          {"network": "192.0.2.0", "prefix": 24, "discard": true},     # Null0
        ],
      },
      ...
    }

エミュレータからは snapshot_from_emulator()、実機からは show ip route /
show ip interface brief の出力を parse_ios_show_ip_route() /
parse_ios_interface_brief() で読んで同じ形にすれば、同じチェックが使える。
"""

import ipaddress
import re
from typing import Dict, Iterable, List, Optional, Tuple

STATEFUL_TYPES = {'asa', 'fortigate', 'bigip', 'alb'}

MAX_HOPS = 32
MAX_PATHS = 16


# ── 計算(エミュレータ非依存) ─────────────────────────────

class _Index:
    def __init__(self, devices: dict):
        self.devices = devices
        self.ip_owner: Dict[str, str] = {}
        self.routes: Dict[str, List[Tuple[ipaddress.IPv4Network, dict]]] = {}
        self.subnets: Dict[str, List[Tuple[ipaddress.IPv4Network, str]]] = {}
        for dev, d in devices.items():
            for i in d.get('interfaces', []):
                ip = i.get('ip')
                if not ip:
                    continue
                self.ip_owner[ip] = dev
                try:
                    net = ipaddress.ip_network(f"{ip}/{int(i.get('prefix', 24))}", strict=False)
                except ValueError:
                    continue
                self.subnets.setdefault(dev, []).append((net, i.get('name', '')))
            rs = []
            for r in d.get('routes', []):
                try:
                    net = ipaddress.ip_network(f"{r['network']}/{int(r['prefix'])}", strict=False)
                except (KeyError, ValueError):
                    continue
                rs.append((net, r))
            # 最長一致を先に
            rs.sort(key=lambda x: x[0].prefixlen, reverse=True)
            self.routes[dev] = rs

    def lookup(self, dev: str, dst: str) -> Optional[dict]:
        ip = ipaddress.ip_address(dst)
        for net, r in self.routes.get(dev, []):
            if ip in net:
                return r
        # ルーティングテーブルに直結が載っていない入力(実機の一部出力)向けの補い
        for net, ifname in self.subnets.get(dev, []):
            if ip in net:
                return {'network': str(net.network_address), 'prefix': net.prefixlen,
                        'connected': True, 'iface': ifname}
        return None

    def owner_on_subnet(self, dev: str, dst: str, route: dict) -> Optional[str]:
        """直結経路で届く宛先: 宛先 IP を持つ機器(同じセグメント上)。いなければ None"""
        return self.ip_owner.get(dst)


def trace(devices: dict, start: str, dst: str, *, index: Optional[_Index] = None,
          max_hops: int = MAX_HOPS, max_paths: int = MAX_PATHS) -> List[dict]:
    """start から dst まで辿る。ECMP では分岐ごとに 1 本ずつ返す。

    戻り値: [{'hops': [機器...], 'result': 'delivered'|'blackhole'|'loop'|'hop_limit',
              'reason': str, 'ecmp_at': [機器...]}]
    """
    idx = index or _Index(devices)
    out: List[dict] = []

    def walk(dev, hops, ecmp_at):
        if len(out) >= max_paths:
            return
        hops = hops + [dev]
        if idx.ip_owner.get(dst) == dev:
            out.append({'hops': hops, 'result': 'delivered', 'reason': '', 'ecmp_at': ecmp_at})
            return
        if len(hops) > max_hops:
            out.append({'hops': hops, 'result': 'hop_limit', 'reason': f'{max_hops} ホップを超えた',
                        'ecmp_at': ecmp_at})
            return
        r = idx.lookup(dev, dst)
        if r is None:
            out.append({'hops': hops, 'result': 'blackhole',
                        'reason': f'{dev} に {dst} への経路が無い', 'ecmp_at': ecmp_at})
            return
        if r.get('discard'):
            out.append({'hops': hops, 'result': 'blackhole',
                        'reason': f'{dev} で {r["network"]}/{r["prefix"]} が Null0 に捨てられる',
                        'ecmp_at': ecmp_at})
            return
        if r.get('connected') or not r.get('next_hops'):
            owner = idx.owner_on_subnet(dev, dst, r)
            if owner and owner != dev:
                out.append({'hops': hops + [owner], 'result': 'delivered', 'reason': '',
                            'ecmp_at': ecmp_at})
            else:
                # 宛先は直結セグメント上のホスト(機器としては登録されていない)
                out.append({'hops': hops, 'result': 'delivered', 'reason': '', 'ecmp_at': ecmp_at})
            return
        nhs = list(dict.fromkeys(r['next_hops']))
        branch = ecmp_at + [dev] if len(nhs) > 1 else ecmp_at
        for nh in nhs:
            nxt = idx.ip_owner.get(nh)
            if nxt is None:
                out.append({'hops': hops, 'result': 'blackhole',
                            'reason': f'{dev} の次ホップ {nh} を持つ機器がいない', 'ecmp_at': branch})
                continue
            if nxt in hops:
                out.append({'hops': hops + [nxt], 'result': 'loop',
                            'reason': f'{nxt} に戻ってくる', 'ecmp_at': branch})
                continue
            walk(nxt, hops, branch)

    walk(start, [], [])
    return out


def representative_ip(device: dict) -> Optional[str]:
    """機器の代表アドレス: Loopback があればそれ、無ければ一番広いセグメントの IP"""
    ifs = [i for i in device.get('interfaces', []) if i.get('ip')]
    if not ifs:
        return None
    for i in ifs:
        if (i.get('name') or '').lower().startswith(('loopback', 'lo')):
            return i['ip']
    return min(ifs, key=lambda i: int(i.get('prefix', 24)))['ip']


def _components(idx: '_Index') -> Dict[str, str]:
    """同じセグメント(ネットワークアドレスとプレフィックス長が同じ IF)を持つ機器どうしを
    つながっているとみなし、つながりごとに代表の機器名を返す"""
    parent = {d: d for d in idx.devices}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    seen: Dict[ipaddress.IPv4Network, str] = {}
    for dev, nets in idx.subnets.items():
        for net, _ in nets:
            if net.prefixlen >= 32:
                continue
            if net in seen:
                parent[find(dev)] = find(seen[net])
            else:
                seen[net] = dev
    return {d: find(d) for d in parent}


def _paths(traces: Iterable[dict]) -> set:
    return {tuple(t['hops']) for t in traces if t['result'] == 'delivered'}


def check_symmetry(devices: dict, pairs: Optional[List[Tuple[str, str]]] = None,
                   include_ok: bool = False) -> dict:
    """機器の組ごとに行きと帰りを辿って比べる。

    pairs を渡さなければ、ルーティングテーブルを持つ全機器の代表アドレスどうしを
    総当たりで比べる。pairs は (送信元IP, 宛先IP) のリスト。
    """
    idx = _Index(devices)
    if pairs is None:
        reps = [(d, representative_ip(devices[d])) for d in sorted(devices)
                if devices[d].get('routes')]
        reps = [(d, ip) for d, ip in reps if ip]
        # 線でつながっていない機器どうし(別々の構成)は比べない
        comp = _components(idx)
        pairs = [(a_ip, b_ip) for i, (a, a_ip) in enumerate(reps) for (b, b_ip) in reps[i + 1:]
                 if comp.get(a) == comp.get(b)]

    results = []
    summary = {'pairs': 0, 'asymmetric': 0, 'asymmetric_stateful': 0,
               'loops': 0, 'blackholes': 0, 'ecmp': 0}
    for a_ip, b_ip in pairs:
        a, b = idx.ip_owner.get(a_ip), idx.ip_owner.get(b_ip)
        if not a or not b or a == b:
            continue
        summary['pairs'] += 1
        fwd = trace(devices, a, b_ip, index=idx)
        rev = trace(devices, b, a_ip, index=idx)
        fwd_p, rev_p = _paths(fwd), {tuple(reversed(p)) for p in _paths(rev)}
        issues = []
        loops = [t for t in fwd + rev if t['result'] == 'loop']
        holes = [t for t in fwd + rev if t['result'] in ('blackhole', 'hop_limit')]
        ecmp = sorted({d for t in fwd + rev for d in t['ecmp_at']})
        if loops:
            issues.append('loop')
            summary['loops'] += 1
        if holes:
            issues.append('blackhole')
            summary['blackholes'] += 1
        if ecmp:
            issues.append('ecmp')
            summary['ecmp'] += 1
        asym = bool(fwd_p and rev_p and fwd_p != rev_p)
        stateful = []
        if asym:
            issues.append('asymmetric')
            summary['asymmetric'] += 1
            # 行きにしか(帰りにしか)通らない機器のうち、状態を持つもの
            f_dev = {d for p in fwd_p for d in p}
            r_dev = {d for p in rev_p for d in p}
            only = (f_dev - r_dev) | (r_dev - f_dev)
            # ECMP で片方の枝だけ通る機器も「行きと帰りで違い得る」ので含める
            common = {d for p in fwd_p & rev_p for d in p}
            only |= {d for p in fwd_p ^ rev_p for d in p} - common
            stateful = sorted(d for d in only if devices.get(d, {}).get('stateful'))
            if stateful:
                summary['asymmetric_stateful'] += 1
        if not issues and not include_ok:
            continue
        sev = ('high' if (stateful or loops or holes) else
               'info' if issues else 'ok')
        results.append({
            'src': a, 'dst': b, 'src_ip': a_ip, 'dst_ip': b_ip,
            'issues': issues, 'severity': sev,
            'forward': fwd, 'reverse': rev,
            'stateful_on_one_side': stateful,
            'ecmp_at': ecmp,
        })
    results.sort(key=lambda r: ({'high': 0, 'info': 1, 'ok': 2}[r['severity']], r['src'], r['dst']))
    return {'summary': summary, 'results': results}


def format_report(report: dict) -> str:
    """人が読む用の短い文章(CLI・ツール用)"""
    s = report['summary']
    lines = [f"{s['pairs']} 組を確認: 非対称 {s['asymmetric']}"
             f"(うち状態を持つ機器が片側だけ {s['asymmetric_stateful']})、"
             f"ループ {s['loops']}、ブラックホール {s['blackholes']}、ECMP {s['ecmp']}"]
    for r in report['results']:
        mark = '!!' if r['severity'] == 'high' else '--'
        lines.append(f"{mark} {r['src']}({r['src_ip']}) <-> {r['dst']}({r['dst_ip']}): {', '.join(r['issues'])}")
        for name, ts in (('行き', r['forward']), ('帰り', r['reverse'])):
            for t in ts:
                tail = '' if t['result'] == 'delivered' else f"  [{t['result']}: {t['reason']}]"
                lines.append(f"     {name}: {' > '.join(t['hops'])}{tail}")
        if r['stateful_on_one_side']:
            lines.append(f"     片側だけを通る状態を持つ機器: {', '.join(r['stateful_on_one_side'])}"
                         " (戻りのパケットが捨てられるおそれ)")
    return '\n'.join(lines)


# ── 実機の出力から読む ──────────────────────────────────

_RE_ROUTE = re.compile(
    r'^(?P<code>[A-Za-z][A-Za-z0-9 *]{0,7}?)\s+(?P<net>\d+\.\d+\.\d+\.\d+)(?:/(?P<plen>\d+))?'
    r'(?:\s+\[\d+/\d+\])?\s*(?:via\s+(?P<nh>\d+\.\d+\.\d+\.\d+))?'
    r'(?:.*?is directly connected,\s*(?P<cif>\S+))?(?:.*?,\s*(?P<oif>[A-Za-z][\w/.:-]*)\s*$)?')
_RE_CONT = re.compile(r'^\s+\[\d+/\d+\]\s+via\s+(?P<nh>\d+\.\d+\.\d+\.\d+)')
_RE_SUBNETTED = re.compile(r'^\s*(\d+\.\d+\.\d+\.\d+)/(\d+) is (?:variably )?subnetted')


def parse_ios_show_ip_route(text: str) -> List[dict]:
    """Cisco IOS / IOS-XE の show ip route を経路のリストにする(ECMP の続き行にも対応)。

    L(ローカル /32)は除く。Null0 行きは discard=True。
    """
    routes: List[dict] = []
    last = None
    for line in text.splitlines():
        if not line.strip() or line.startswith(('Codes:', 'Gateway of last resort')) \
                or _RE_SUBNETTED.match(line) or re.match(r'^\s+[a-zA-Z]{1,2} - ', line):
            continue
        m = _RE_CONT.match(line)
        if m and last is not None:
            last.setdefault('next_hops', []).append(m.group('nh'))
            continue
        m = _RE_ROUTE.match(line)
        if not m:
            continue
        code = m.group('code').strip()
        if code.startswith('L'):
            last = None
            continue
        net = m.group('net')
        plen = m.group('plen')
        if plen is None:
            plen = '0' if net == '0.0.0.0' else '32'
        r = {'network': net, 'prefix': int(plen), 'code': code}
        if m.group('cif'):
            r.update(connected=True, iface=m.group('cif'))
        elif m.group('nh'):
            r['next_hops'] = [m.group('nh')]
            if m.group('oif'):
                r['iface'] = m.group('oif')
        elif m.group('oif'):
            r['iface'] = m.group('oif')
        if (r.get('iface') or '').lower().startswith('null'):
            r = {'network': net, 'prefix': int(plen), 'code': code, 'discard': True}
        routes.append(r)
        last = r
    return routes


def parse_ios_interface_brief(text: str) -> List[dict]:
    """show ip interface brief の up/up で IP があるものだけ(プレフィックス長は別途必要)"""
    out = []
    for line in text.splitlines():
        p = line.split()
        if len(p) >= 6 and re.match(r'\d+\.\d+\.\d+\.\d+$', p[1]) and p[-1].lower() == 'up':
            out.append({'name': p[0], 'ip': p[1]})
    return out


# ── エミュレータの状態から読む ───────────────────────────

def _is_ip(s: str) -> bool:
    try:
        ipaddress.IPv4Address(s)
        return True
    except (ipaddress.AddressValueError, ValueError):
        return False


def _session_routes(state) -> List[dict]:
    """rib_engine に載らない機種(ASA の `route <nameif> <net> <mask> <nh>`)の静的経路"""
    out = []
    for r in getattr(state, 'routes', None) or []:
        if not isinstance(r, dict) or not (r.get('network') and r.get('mask') and r.get('nexthop')):
            continue
        try:
            plen = ipaddress.IPv4Network(f"0.0.0.0/{r['mask']}").prefixlen
        except ValueError:
            continue
        nh = str(r['nexthop'])
        if nh.lower().startswith('null'):
            out.append({'network': r['network'], 'prefix': plen, 'source': 'static', 'discard': True})
        elif _is_ip(nh):
            out.append({'network': r['network'], 'prefix': plen, 'source': 'static', 'next_hops': [nh]})
    return out


def snapshot_from_emulator(device_types: Optional[Dict[str, str]] = None,
                           sessions: Optional[dict] = None) -> dict:
    """icmp_engine / rib_engine / nat_engine の今の状態を、check_symmetry の入力の形にする。

    device_types: {device_id: device_type}。FW・LB の判定に使う(無ければ NAT 設定だけで判定)。
    sessions: {device_id: DeviceState}。ASA など rib_engine に載らない機種の静的経路を足す。
    """
    from engine.protocols import icmp_engine, nat_engine, rib_engine, vnet

    device_types = device_types or {}
    sessions = sessions or {}
    devices = {}
    for dev, info in list(icmp_engine.device_ips.items()):
        dtype = device_types.get(dev, '')
        if dtype == 'pc':
            continue
        down = {vnet._norm_iface(x) for x in vnet.down_interfaces.get(dev, set())}
        ifaces = []
        for name, i in (info.get('interfaces') or {}).items():
            if not isinstance(i, dict) or not i.get('ip'):
                continue
            if i.get('shutdown') or vnet._norm_iface(name) in down:
                continue
            ifaces.append({'name': name, 'ip': i['ip'], 'prefix': int(i.get('prefix', 24))})
        try:
            best = rib_engine.get_best_routes(dev)
            ecmp = {f"{g['network']}/{g['prefix']}": g for g in rib_engine.get_ecmp_routes(dev)}
        except Exception:  # noqa: BLE001 — 1台の取得失敗で全体を止めない
            best, ecmp = [], {}
        routes = []
        for r in best:
            base = {'network': r['network'], 'prefix': int(r['prefix']), 'source': r.get('source')}
            if r.get('source') == 'connected':
                routes.append({**base, 'connected': True, 'iface': r.get('iface', '')})
                continue
            key = f"{r['network']}/{r['prefix']}"
            g = ecmp.get(key)
            raw = g['next_hops'] if g and g.get('source') == r.get('source') and len(g['next_hops']) > 1 \
                else [r.get('next_hop', '')]
            nhs, discard = [], False
            for nh in raw:
                nh = str(nh or '')
                if nh.lower().startswith('null'):
                    discard = True
                    continue
                res = icmp_engine.resolve_learned_next_hop(dev, nh) if nh else nh
                if _is_ip(res):
                    nhs.append(res)
            if discard and not nhs:
                routes.append({**base, 'discard': True})
            elif nhs:
                routes.append({**base, 'next_hops': nhs})
            else:
                # 出口 IF だけ指定のスタティック等: 直結と同じ扱い
                routes.append({**base, 'connected': True, 'iface': r.get('iface', '')})
        have = {(r['network'], int(r['prefix'])) for r in routes}
        for r in _session_routes(sessions.get(dev)):
            if (r['network'], r['prefix']) not in have:
                routes.append(r)
                have.add((r['network'], r['prefix']))
        cfg = nat_engine.cfg.get(dev) if dev in nat_engine.cfg else None
        has_nat = bool(cfg and (cfg.get('pat') or cfg.get('static') or cfg.get('napt_ifaces')))
        devices[dev] = {
            'hostname': info.get('hostname', dev),
            'type': dtype,
            'stateful': dtype in STATEFUL_TYPES or has_nat,
            'interfaces': ifaces,
            'routes': routes,
        }
    return devices
