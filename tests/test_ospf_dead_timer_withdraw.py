"""OSPF: 対向のポートを止めて Dead timer でネイバーが消えたら、その対向から覚えた経路も消えること。

以前は Dead timer でネイバーを消しても自分の Router LSA を作り直していなかったため、
古いリンク経由の経路(例: Si-R の O 10.70.1.0/24 via 10.70.12.2, lan0)が経路表に残っていた。
"""
import os
import sys
import time
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


@pytest.fixture(scope='module')
def client():
    os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
    from fastapi.testclient import TestClient
    import app as A
    c = TestClient(A.app)
    saved, A.SAVED_CONFIG_PATH = A.SAVED_CONFIG_PATH, A.SAVED_CONFIG_PATH.with_name('no-such-saved-config.json')
    try:
        c.__enter__()
    finally:
        A.SAVED_CONFIG_PATH = saved
    yield c


@pytest.fixture(autouse=True)
def _no_real_wire_ospf(monkeypatch):
    """scapy が入った環境では router ospf で実ワイヤの OSPF 応答役も動き、loopback 越しに
    もう1つ隣接を作ってしまう。ここではエミュレータ内の隣接だけを見たいので止める。"""
    import engine.real_ospf_agent as R
    monkeypatch.setattr(R, 'ensure_ospf_agent', lambda *a, **k: None)


def _cli(client, d, *cmds):
    out = ''
    for x in cmds:
        out = client.post('/api/cli', json={'device_id': d, 'command': x}).json().get('output', '')
    return out


def _wait(fn, t):
    end = time.time() + t
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.5)
    return fn()


def _ospf_lines(client, d, net):
    return [ln for ln in _cli(client, d, 'show ip route').splitlines()
            if ln.lstrip().startswith('O') and net in ln]


def test_cisco_dead_timer_withdraws_learned_routes(client):
    p = 'dw' + uuid.uuid4().hex[:5]
    a, b = p + 'a', p + 'b'
    for d in (a, b):
        client.post('/api/device', json={'id': d, 'type': 'cisco', 'hostname': d.upper()})
    client.post('/api/link', json={'a': a, 'b': b, 'iface_a': 'GigabitEthernet0/0/0',
                                   'iface_b': 'GigabitEthernet0/0/0'})
    for d, ip in ((a, '10.71.12.2'), (b, '10.71.12.1')):
        lan = (['interface GigabitEthernet0/0/1', 'ip address 10.71.1.1 255.255.255.0', 'no shutdown', 'exit']
               if d == a else [])
        _cli(client, d, 'configure terminal', 'interface GigabitEthernet0/0/0',
             f'ip address {ip} 255.255.255.0', 'ip ospf hello-interval 1', 'ip ospf dead-interval 4',
             'no shutdown', 'exit', *lan, 'router ospf 1', f'router-id {ip}',
             'network 10.71.0.0 0.0.255.255 area 0', 'end')
    assert _wait(lambda: _ospf_lines(client, b, '10.71.1.0'), 20), 'OSPF 経路が入らない'

    # a 側だけポートを止める。b は Dead timer(4秒)でネイバーを消す
    _cli(client, a, 'configure terminal', 'interface GigabitEthernet0/0/0', 'shutdown', 'end')
    assert _wait(lambda: 'No neighbors' in _cli(client, b, 'show ip ospf neighbor'), 15)
    assert _wait(lambda: not _ospf_lines(client, b, '10.71.1.0'), 5), _ospf_lines(client, b, '10.71.1.0')


def test_sir_dead_timer_withdraws_route_from_catalyst(client):
    from engine.protocols import ospf_engine
    p = uuid.uuid4().hex[:5]
    s, c = 'ds' + p, 'dc' + p
    client.post('/api/device', json={'id': s, 'type': 'sir', 'hostname': 'SIR' + p})
    client.post('/api/device', json={'id': c, 'type': 'catalyst', 'hostname': 'CAT' + p})
    _cli(client, s, 'configure', 'ether 1 1 vlan untag 1', 'ether 1 2 vlan untag 2', 'lan 0 vlan 1',
         'lan 1 vlan 2', 'lan 0 ip address 10.72.12.1/24 3', 'lan 1 ip address 10.72.2.1/24 3', 'exit')
    client.post('/api/link', json={'a': s, 'iface_a': 'lan0', 'b': c, 'iface_b': 'GigabitEthernet1/0/1'})
    _cli(client, c, 'configure terminal', 'interface GigabitEthernet1/0/1', 'no switchport',
         'ip address 10.72.12.2 255.255.255.0', 'no shutdown', 'exit', 'interface GigabitEthernet1/0/2',
         'no switchport', 'ip address 10.72.1.1 255.255.255.0', 'no shutdown', 'end')
    _cli(client, s, 'configure', 'ospf use on', 'ospf area 0.0.0.0', 'lan 0 ip ospf use on',
         'lan 1 ip ospf use on', 'exit')
    _cli(client, c, 'configure terminal', 'ip routing', 'router ospf 1',
         'network 10.72.12.0 0.0.0.255 area 0', 'network 10.72.1.0 0.0.0.255 area 0', 'end')
    assert _wait(lambda: _ospf_lines(client, s, '10.72.1.0'), 60), 'Si-R に OSPF 経路が入らない'

    # テストを短くするため Dead timer を 4 秒にする(既定は 40 秒)
    ospf_engine.set_if_hello(s, 'lan0', hello=1, dead=4)
    ospf_engine.set_if_hello(c, 'GigabitEthernet1/0/1', hello=1, dead=4)
    _cli(client, c, 'configure terminal', 'interface GigabitEthernet1/0/1', 'shutdown', 'end')
    assert _wait(lambda: 'No neighbors' in _cli(client, s, 'show ip ospf neighbor'), 50)
    assert _wait(lambda: not _ospf_lines(client, s, '10.72.1.0'), 5), _ospf_lines(client, s, '10.72.1.0')
