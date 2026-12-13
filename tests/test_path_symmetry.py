"""
経路の非対称チェック(engine/path_symmetry.py)のテスト

- 計算部分: 対称 / FW が片側だけの非対称 / ループ / Null0 と経路なしのブラックホール / ECMP
- 実機出力の読み取り: show ip route(ECMP の続き行・Null0・L 行)と show ip interface brief
- エミュレータ: /api/path-symmetry がスタティック経路の戻り漏れをブラックホールとして出す

実行: pytest tests/test_path_symmetry.py -v -p no:cacheprovider
"""

import os
import sys
import time
import uuid

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')

from engine.path_symmetry import (  # noqa: E402
    check_symmetry, format_report, parse_ios_interface_brief,
    parse_ios_show_ip_route, trace,
)


def _r(dev, *ifs, routes=(), stateful=False):
    return dev, {
        'stateful': stateful,
        'interfaces': [{'name': n, 'ip': ip, 'prefix': p} for n, ip, p in ifs],
        'routes': list(routes),
    }


def _conn(net, plen, iface='x'):
    return {'network': net, 'prefix': plen, 'connected': True, 'iface': iface}


def _via(net, plen, *nhs):
    return {'network': net, 'prefix': plen, 'next_hops': list(nhs)}


def _square(back_via_fw=False):
    """A ─ R2 ─ B と A ─ FW3 ─ B の四角形。A の LAN は 10.1.0.0/24、B の LAN は 10.2.0.0/24。

    A は B の LAN へ R2 経由。B が A の LAN へどちらで戻るかで対称/非対称が決まる。
    """
    return dict([
        _r('A', ('lan', '10.1.0.1', 24), ('a2', '10.0.12.1', 30), ('a3', '10.0.13.1', 30),
           routes=[_conn('10.1.0.0', 24), _conn('10.0.12.0', 30), _conn('10.0.13.0', 30),
                   _via('10.2.0.0', 24, '10.0.12.2')]),
        _r('R2', ('a', '10.0.12.2', 30), ('b', '10.0.24.2', 29),
           routes=[_conn('10.0.12.0', 30), _conn('10.0.24.0', 29),
                   _via('10.1.0.0', 24, '10.0.12.1'), _via('10.2.0.0', 24, '10.0.24.4')]),
        _r('FW3', ('a', '10.0.13.3', 30), ('b', '10.0.34.3', 29), stateful=True,
           routes=[_conn('10.0.13.0', 30), _conn('10.0.34.0', 29),
                   _via('10.1.0.0', 24, '10.0.13.1'), _via('10.2.0.0', 24, '10.0.34.4')]),
        _r('B', ('lan', '10.2.0.4', 24), ('b2', '10.0.24.4', 29), ('b3', '10.0.34.4', 29),
           routes=[_conn('10.2.0.0', 24), _conn('10.0.24.0', 29), _conn('10.0.34.0', 29),
                   _via('10.1.0.0', 24, '10.0.34.3' if back_via_fw else '10.0.24.2')]),
    ])


class TestCore:
    def test_symmetric_pair_has_no_issue(self):
        devs = _square()
        rep = check_symmetry(devs, pairs=[('10.1.0.1', '10.2.0.4')])
        assert rep['summary']['pairs'] == 1
        assert rep['results'] == []
        ok = check_symmetry(devs, pairs=[('10.1.0.1', '10.2.0.4')], include_ok=True)
        assert ok['results'][0]['severity'] == 'ok'
        assert ok['results'][0]['forward'][0]['hops'] == ['A', 'R2', 'B']

    def test_return_through_firewall_only_is_high(self):
        devs = _square(back_via_fw=True)   # B は FW3 経由で戻る
        rep = check_symmetry(devs, pairs=[('10.1.0.1', '10.2.0.4')])
        r = rep['results'][0]
        assert 'asymmetric' in r['issues']
        assert r['severity'] == 'high'
        assert r['stateful_on_one_side'] == ['FW3']
        assert rep['summary']['asymmetric_stateful'] == 1
        assert r['reverse'][0]['hops'] == ['B', 'FW3', 'A']
        txt = format_report(rep)
        assert 'FW3' in txt and '!!' in txt

    def test_asymmetry_without_stateful_device_is_info(self):
        devs = _square(back_via_fw=True)
        devs['FW3']['stateful'] = False
        r = check_symmetry(devs, pairs=[('10.1.0.1', '10.2.0.4')])['results'][0]
        assert r['issues'] == ['asymmetric']
        assert r['severity'] == 'info'

    def test_loop_is_found(self):
        devs = dict([
            _r('X', ('l', '10.9.0.1', 24), ('p', '10.0.0.1', 30),
               routes=[_conn('10.9.0.0', 24), _conn('10.0.0.0', 30), _via('10.8.0.0', 24, '10.0.0.2')]),
            _r('Y', ('p', '10.0.0.2', 30),
               routes=[_conn('10.0.0.0', 30), _via('10.8.0.0', 24, '10.0.0.1')]),
        ])
        ts = trace(devs, 'X', '10.8.0.9')
        assert ts[0]['result'] == 'loop'
        assert ts[0]['hops'] == ['X', 'Y', 'X']

    def test_null0_and_missing_route_are_blackholes(self):
        devs = _square()
        devs['R2']['routes'].insert(0, {'network': '10.2.0.0', 'prefix': 25, 'discard': True})
        ts = trace(devs, 'A', '10.2.0.4')
        assert ts[0]['result'] == 'blackhole' and 'Null0' in ts[0]['reason']
        devs = _square()
        devs['B']['routes'] = [r for r in devs['B']['routes'] if r['network'] != '10.1.0.0']
        rep = check_symmetry(devs, pairs=[('10.1.0.1', '10.2.0.4')])
        r = rep['results'][0]
        assert 'blackhole' in r['issues'] and r['severity'] == 'high'
        assert rep['summary']['blackholes'] == 1

    def test_next_hop_nobody_owns_is_blackhole(self):
        devs = _square()
        devs['A']['routes'][-1] = _via('10.2.0.0', 24, '10.0.12.99')
        ts = trace(devs, 'A', '10.2.0.4')
        assert ts[0]['result'] == 'blackhole' and '10.0.12.99' in ts[0]['reason']

    def test_ecmp_traces_each_branch(self):
        devs = _square()
        devs['A']['routes'][-1] = _via('10.2.0.0', 24, '10.0.12.2', '10.0.13.3')
        ts = trace(devs, 'A', '10.2.0.4')
        assert {tuple(t['hops']) for t in ts} == {('A', 'R2', 'B'), ('A', 'FW3', 'B')}
        assert all(t['ecmp_at'] == ['A'] for t in ts)
        r = check_symmetry(devs, pairs=[('10.1.0.1', '10.2.0.4')])['results'][0]
        assert 'ecmp' in r['issues'] and r['ecmp_at'] == ['A']
        # 片方の枝だけ FW を通るので、戻りが R2 だけなら FW3 は片側にだけ現れる
        assert r['stateful_on_one_side'] == ['FW3']

    def test_all_pairs_by_default(self):
        rep = check_symmetry(_square(back_via_fw=True))
        assert rep['summary']['pairs'] == 6   # 4 台の総当たり
        assert rep['summary']['asymmetric_stateful'] >= 1


    def test_separate_labs_are_not_paired(self):
        devs = _square()
        devs.update(dict([
            _r('P', ('l', '10.50.0.1', 24), ('p', '10.50.12.1', 30),
               routes=[_conn('10.50.0.0', 24), _conn('10.50.12.0', 30)]),
            _r('Q', ('p', '10.50.12.2', 30), routes=[_conn('10.50.12.0', 30)]),
        ]))
        rep = check_symmetry(devs)
        assert rep['summary']['pairs'] == 6 + 1   # 四角形の 6 組 + P-Q の 1 組
        assert all({r['src'], r['dst']} <= {'P', 'Q'} or not ({r['src'], r['dst']} & {'P', 'Q'})
                   for r in rep['results'])

    def test_asa_style_session_routes(self):
        from types import SimpleNamespace
        from engine.path_symmetry import _session_routes
        st = SimpleNamespace(routes=[
            {'iface': 'inside', 'network': '10.1.0.0', 'mask': '255.255.255.0', 'nexthop': '10.0.13.1'},
            {'code': 'C', 'dest': '10.0.13.0/30', 'gw': 'directly'},   # 別形式は無視
        ])
        assert _session_routes(st) == [{'network': '10.1.0.0', 'prefix': 24, 'source': 'static',
                                        'next_hops': ['10.0.13.1']}]
        assert _session_routes(None) == []


IOS_ROUTE = """\
Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP
       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area

Gateway of last resort is 10.0.12.2 to network 0.0.0.0

S*    0.0.0.0/0 [1/0] via 10.0.12.2
      10.0.0.0/8 is variably subnetted, 5 subnets, 3 masks
C        10.0.12.0/30 is directly connected, GigabitEthernet0/0
L        10.0.12.1/32 is directly connected, GigabitEthernet0/0
O        10.2.0.0/24 [110/2] via 10.0.12.2, 00:01:02, GigabitEthernet0/0
                     [110/2] via 10.0.13.3, 00:01:02, GigabitEthernet0/1
O IA     10.3.0.0/24 [110/3] via 10.0.13.3, 00:00:10, GigabitEthernet0/1
S        192.0.2.0/24 is directly connected, Null0
"""

IOS_BRIEF = """\
Interface              IP-Address      OK? Method Status                Protocol
GigabitEthernet0/0     10.0.12.1       YES manual up                    up
GigabitEthernet0/1     10.0.13.1       YES manual up                    up
GigabitEthernet0/2     unassigned      YES unset  administratively down down
Loopback0              1.1.1.1         YES manual up                    up
"""


class TestIosParsers:
    def test_show_ip_route(self):
        rs = {f"{r['network']}/{r['prefix']}": r for r in parse_ios_show_ip_route(IOS_ROUTE)}
        assert '10.0.12.1/32' not in rs                       # L 行は除く
        assert rs['0.0.0.0/0']['next_hops'] == ['10.0.12.2']
        assert rs['10.0.12.0/30']['connected'] and rs['10.0.12.0/30']['iface'] == 'GigabitEthernet0/0'
        assert rs['10.2.0.0/24']['next_hops'] == ['10.0.12.2', '10.0.13.3']   # ECMP の続き行
        assert rs['10.3.0.0/24']['code'] == 'O IA'
        assert rs['192.0.2.0/24'].get('discard') is True

    def test_interface_brief(self):
        ifs = parse_ios_interface_brief(IOS_BRIEF)
        assert [i['name'] for i in ifs] == ['GigabitEthernet0/0', 'GigabitEthernet0/1', 'Loopback0']


# ── エミュレータ経由 ─────────────────────────────────

_RUN = uuid.uuid4().hex[:6]


def _id(d):
    return f'{d}-{_RUN}'


@pytest.fixture(scope='module')
def client():
    from fastapi.testclient import TestClient
    import app as app_module
    with TestClient(app_module.app) as c:
        yield c


def _cli(c, dev, *cmds):
    out = ''
    for cmd in cmds:
        out = c.post('/api/cli', json={'device_id': _id(dev), 'command': cmd}).json()['output']
    return out


def _wait(pred, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.5)
    return False


def test_api_reports_missing_return_route(client):
    for d, h in (('ps-r1', 'PS-R1'), ('ps-r2', 'PS-R2')):
        client.post('/api/device', json={'id': _id(d), 'type': 'cisco', 'hostname': h})
    client.post('/api/link', json={'a': _id('ps-r1'), 'b': _id('ps-r2'),
                                   'iface_a': 'GigabitEthernet0/0/0', 'iface_b': 'GigabitEthernet0/0/0'})
    _cli(client, 'ps-r1', 'configure terminal',
         'interface GigabitEthernet0/0/0', 'ip address 10.232.12.1 255.255.255.252', 'no shutdown', 'exit',
         'interface GigabitEthernet0/0/1', 'ip address 10.232.1.1 255.255.255.0', 'no shutdown', 'exit',
         'ip route 10.232.2.0 255.255.255.0 10.232.12.2', 'end')
    _cli(client, 'ps-r2', 'configure terminal',
         'interface GigabitEthernet0/0/0', 'ip address 10.232.12.2 255.255.255.252', 'no shutdown', 'exit',
         'interface GigabitEthernet0/0/1', 'ip address 10.232.2.1 255.255.255.0', 'no shutdown', 'exit', 'end')

    def _get():
        return client.get('/api/path-symmetry',
                          params={'src': _id('ps-r1'), 'dst': _id('ps-r2')}).json()

    assert _wait(lambda: _get()['summary']['blackholes'] == 1), _get()
    r = _get()['results'][0]
    assert r['forward'][0]['result'] == 'delivered'
    assert r['reverse'][0]['result'] == 'blackhole'

    # 戻りの経路を入れると問題なし
    _cli(client, 'ps-r2', 'configure terminal', 'ip route 10.232.1.0 255.255.255.0 10.232.12.1', 'end')
    assert _wait(lambda: _get()['results'] == []), _get()
    txt = client.get('/api/path-symmetry', params={'src': _id('ps-r1'), 'dst': _id('ps-r2'),
                                                   'format': 'text'}).text
    assert '1 組を確認' in txt
