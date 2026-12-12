"""何も設定していない装置に、見本の OSPF/BGP ネイバーや経路が出ないことの確認。"""
import os
import sys

os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402

client = TestClient(app_module.app)


def _dev(id_, type_):
    client.post('/api/device', json={'id': id_, 'type': type_, 'hostname': id_})


def _cli(id_, cmd):
    return client.post('/api/cli', json={'device_id': id_, 'command': cmd}).json()['output']


def _enable(id_):
    _cli(id_, 'enable')


def test_fresh_catalyst_has_no_bgp():
    _dev('NS-C1', 'catalyst')
    _enable('NS-C1')
    for cmd in ('show ip bgp summary', 'show ip bgp'):
        out = _cli('NS-C1', cmd)
        assert 'BGP not active' in out, out
        assert '10.1.0.2' not in out and '192.168.2.0' not in out


def test_fresh_router_has_no_ospf_neighbor_or_lsa():
    _dev('NS-R1', 'cisco')
    _enable('NS-R1')
    for cmd in ('show ip ospf neighbor', 'show ip ospf', 'show ip ospf database'):
        out = _cli('NS-R1', cmd)
        assert '10.0.0.2' not in out, (cmd, out)
        assert 'FULL' not in out, (cmd, out)


def test_router_bgp_without_neighbors_shows_empty_summary():
    _dev('NS-R2', 'cisco')
    for c in ('enable', 'configure terminal', 'router bgp 65010', 'end'):
        _cli('NS-R2', c)
    out = _cli('NS-R2', 'show ip bgp summary')
    assert 'BGP not active' not in out
    assert '10.1.0.2' not in out


def test_fresh_asa_has_no_ospf_neighbor():
    _dev('NS-A1', 'asa')
    _enable('NS-A1')
    out = _cli('NS-A1', 'show ospf neighbor')
    assert '10.0.0.2' not in out and 'FULL' not in out
