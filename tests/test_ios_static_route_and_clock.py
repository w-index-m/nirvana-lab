"""IOS系の show ip route static と show clock の確認。"""
import os
import re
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


def _run(id_, cmds):
    for c in cmds:
        _cli(id_, c)


def test_catalyst_static_uses_ios_route_table_and_skips_connected():
    _dev('SR-C1', 'catalyst')
    _run('SR-C1', ['enable', 'configure terminal',
                   'ip route 10.51.0.0 255.255.0.0 192.168.10.9', 'end'])
    out = _cli('SR-C1', 'show ip route static')
    assert 'Codes:' in out
    assert re.search(r'^S\s+10\.51\.0\.0/16 \[1/0\] via 192\.168\.10\.9', out, re.M), out
    assert '0.0.0.0           0' not in out
    assert 'Destination/Mask' not in out


def test_nexus_static_list_skips_connected():
    _dev('SR-N1', 'nexus')
    _run('SR-N1', ['configure terminal', 'ip route 10.52.0.0/16 192.168.100.9', 'end'])
    out = _cli('SR-N1', 'show ip route static')
    assert '10.52.0.0/16' in out
    assert '192.168.100.0/24' not in out


def test_show_clock_on_ios_and_nexus():
    _dev('SR-C2', 'catalyst')
    _cli('SR-C2', 'enable')
    out = _cli('SR-C2', 'show clock')
    assert re.match(r'^\*\d\d:\d\d:\d\d\.\d{3} UTC \w{3} \w{3} \d{1,2} \d{4}$', out), out
    _dev('SR-N2', 'nexus')
    out = _cli('SR-N2', 'show clock')
    assert 'UTC' in out and 'Time source is local' in out
