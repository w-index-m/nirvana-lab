"""まとめて直した4件の確認。

1. show running-config interface X が running-config 全体を出していた
2. APRESIA の show spanning-tree が STP 有効時に Cisco の VLAN 別書式で出ていた
3. 取り込んだ(import)設定で shutdown の無いIFが administratively down になっていた
4. 仮想PCの curl/wget が宛先に関係なく固定ページを返し、PC で立てた http.server に届かなかった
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


def _id(prefix):
    return f'{prefix}-{uuid.uuid4().hex[:6]}'


def _dev(client, dev_id, dev_type):
    client.post('/api/device', json={'id': dev_id, 'type': dev_type, 'hostname': dev_id.upper()})


def _cli(client, d, *cmds):
    out = ''
    for x in cmds:
        out = client.post('/api/cli', json={'device_id': d, 'command': x}).json().get('output', '')
    return out


def _link(client, a, ia, b, ib):
    client.post('/api/link', json={'a': a, 'iface_a': ia, 'b': b, 'iface_b': ib})


# ── 1. show running-config interface ──

def test_catalyst_running_config_interface_shows_only_that_block(client):
    d = _id('rci')
    _dev(client, d, 'catalyst')
    _cli(client, d, 'enable', 'configure terminal', 'interface GigabitEthernet1/0/1',
         'description to-core', 'no switchport', 'ip address 10.98.1.1 255.255.255.0', 'end')
    out = _cli(client, d, 'show running-config interface GigabitEthernet1/0/1')
    assert 'interface GigabitEthernet1/0/1' in out
    assert ' description to-core' in out
    assert ' ip address 10.98.1.1 255.255.255.0' in out
    assert out.rstrip().endswith('end')
    assert 'hostname' not in out
    assert 'GigabitEthernet1/0/2' not in out
    assert 'line vty' not in out
    # 短縮形でも同じブロック
    short = _cli(client, d, 'sh run int gi1/0/1')
    assert 'interface GigabitEthernet1/0/1' in short and 'GigabitEthernet1/0/2' not in short
    assert 'Invalid input' in _cli(client, d, 'show running-config interface Bogus9/9')


def test_nexus_running_config_interface_shows_only_that_block(client):
    d = _id('rcn')
    _dev(client, d, 'nexus')
    _cli(client, d, 'configure terminal', 'interface Ethernet1/1',
         'ip address 10.98.2.1/24', 'end')
    out = _cli(client, d, 'show running-config interface e1/1')
    assert out.startswith('!Command: show running-config interface Ethernet1/1')
    assert 'ip address 10.98.2.1/24' in out
    assert 'hostname' not in out and 'mgmt0' not in out


# ── 2. APRESIA の show spanning-tree ──

def test_apresia_spanning_tree_uses_apresia_format_with_live_state(client):
    s2, s3, a1 = _id('stc2'), _id('stc3'), _id('sta1')
    _dev(client, s2, 'catalyst')
    _dev(client, s3, 'catalyst')
    _dev(client, a1, 'apresia')
    for d in (s2, s3):
        _cli(client, d, 'enable', 'configure terminal', 'spanning-tree mode rapid-pvst', 'end')
    _cli(client, s2, 'configure terminal', 'spanning-tree vlan 1 priority 4096', 'end')
    _cli(client, a1, 'configure terminal', 'spanning-tree mode rstp', 'end')
    _link(client, s2, 'GigabitEthernet1/0/2', s3, 'GigabitEthernet1/0/1')
    _link(client, s3, 'GigabitEthernet1/0/2', a1, 'Port1/0/1')
    _link(client, a1, 'Port1/0/2', s2, 'GigabitEthernet1/0/1')
    out = ''
    for _ in range(30):
        out = _cli(client, a1, 'show spanning-tree')
        if 'Port1/0/1' in out and 'Port1/0/2' in out and 'Priority 4097' in out:
            break
        time.sleep(0.5)
    assert 'Spanning Tree: Enabled (RSTP)' in out
    assert 'VLAN0001' not in out and 'Spanning tree enabled protocol' not in out
    assert 'Root Bridge   : Priority 4097' in out
    assert 'Port1/0/24' not in out  # 固定の見本ではなく実際のポート
    assert ' Vlan' not in out
    assert out == _cli(client, a1, 'show stp')


# ── 3. 取り込んだ設定のIF状態 ──

IMPORT_CFG = """hostname IMPX
!
interface GigabitEthernet1/0/1
 description uplink
 no switchport
 ip address 10.98.3.1 255.255.255.0
!
interface GigabitEthernet1/0/2
 shutdown
!
interface GigabitEthernet3/0/12
 no switchport
 ip address 10.98.4.1 255.255.255.0
!
interface TenGigabitEthernet1/1/8
 description ten
!
end
"""


def test_import_keeps_interfaces_up_unless_shutdown(client):
    d = _id('imp')
    _dev(client, d, 'catalyst')
    r = client.post(f'/api/device/{d}/import', json={'config': IMPORT_CFG}).json()
    assert r['ok']
    brief = _cli(client, d, 'show ip interface brief').splitlines()
    row = {line.split()[0]: line for line in brief[1:] if line.strip()}
    assert row['GigabitEthernet1/0/1'].split()[-2:] == ['up', 'up']
    assert row['GigabitEthernet3/0/12'].split()[-2:] == ['up', 'up']
    assert row['TenGigabitEthernet1/1/8'].split()[-2:] == ['up', 'up']
    assert 'administratively down' in row['GigabitEthernet1/0/2']
    # 長いIF名でも IP の列とくっつかない
    assert any(line.startswith('TenGigabitEthernet1/1/8 unassigned') for line in brief)


# ── 4. 仮想PC同士の HTTP ──

def test_pc_to_pc_http_reaches_real_http_server(client):
    from engine.mock_http_server import stop_mock_http_server
    sw, p1, p2 = _id('hsw'), _id('hp1'), _id('hp2')
    _dev(client, sw, 'catalyst')
    _dev(client, p1, 'pc')
    _dev(client, p2, 'pc')
    _link(client, p1, 'eth0', sw, 'GigabitEthernet1/0/5')
    _link(client, p2, 'eth0', sw, 'GigabitEthernet1/0/6')
    _cli(client, p1, 'ip addr add 10.98.5.11/24 dev eth0')
    _cli(client, p2, 'ip addr add 10.98.5.12/24 dev eth0')
    started = _cli(client, p2, 'python3 -m http.server 8080')
    if 'Serving HTTP' not in started:
        pytest.skip(f'cannot bind a local listener here: {started}')
    try:
        assert _cli(client, p1, 'curl http://10.98.5.12:8080/').strip() == p2.upper()
        verbose = _cli(client, p1, 'curl -v http://10.98.5.12:8080/')
        assert '< HTTP/1.0 200 OK' in verbose and p2.upper() in verbose
        assert 'saved [' in _cli(client, p1, 'wget http://10.98.5.12:8080/')
        # 待ち受けの無いポート / 誰も持っていないIP
        assert 'Connection refused' in _cli(client, p1, 'curl http://10.98.5.12:9090/')
        assert 'No route to host' in _cli(client, p1, 'curl http://10.98.5.99:8080/')
        assert 'No route to host' in _cli(client, p1, 'wget http://10.98.5.99/')
    finally:
        stop_mock_http_server('10.98.5.12', 8080)
