"""
OSPF NSSA の ABR まわり(Type-7 → Type-5 変換・Totally NSSA)の回帰テスト

構成: r1(area 0) -- r2(ABR: area 0 + area 5 NSSA) -- r3(area 5 NSSA, static を再配信)

- r3 が再配信した経路は、NSSA 内の r2 では N2、ABR を越えた r1 では E2 に見える
- r2 に `area 5 nssa no-summary` を入れると、r3 から O IA が消え、既定経路 O IA だけが残る
- show ip ospf / show ip protocols / running-config にエリア種別と no-summary が出る

実行: pytest tests/test_ospf_nssa_abr.py -v -p no:cacheprovider
"""

import os
import re
import sys
import time
import uuid

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
import app as app_module  # noqa: E402


@pytest.fixture(scope='module')
def client():
    with TestClient(app_module.app) as c:
        yield c


_RUN = uuid.uuid4().hex[:6]


def _id(dev_id):
    return f'{dev_id}-{_RUN}'


def _dev(c, dev_id, dtype, hostname):
    c.post('/api/device', json={'id': _id(dev_id), 'type': dtype, 'hostname': hostname})


def _cli(c, dev_id, *cmds):
    out = ''
    for cmd in cmds:
        out = c.post('/api/cli', json={'device_id': _id(dev_id), 'command': cmd}).json()['output']
    return out


def _wait(pred, timeout=45):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.5)
    return False


EXT = '198.51.100.0/24'


class TestOspfNssaAbr:
    @pytest.fixture
    def lab(self, client, request):
        tag = request.node.name[-10:]
        r1, r2, r3 = f'nssa-r1-{tag}', f'nssa-r2-{tag}', f'nssa-r3-{tag}'
        self.r1, self.r2, self.r3 = r1, r2, r3
        for d, h in ((r1, 'NSSA-R1'), (r2, 'NSSA-R2'), (r3, 'NSSA-R3')):
            _dev(client, d, 'cisco', h)
        client.post('/api/link', json={'a': _id(r1), 'b': _id(r2),
                                       'iface_a': 'GigabitEthernet0/0/0',
                                       'iface_b': 'GigabitEthernet0/0/0'})
        client.post('/api/link', json={'a': _id(r2), 'b': _id(r3),
                                       'iface_a': 'GigabitEthernet0/0/1',
                                       'iface_b': 'GigabitEthernet0/0/0'})
        _cli(client, r1, 'configure terminal',
             'interface GigabitEthernet0/0/0', 'ip address 10.231.12.1 255.255.255.252', 'no shutdown', 'exit',
             'interface GigabitEthernet0/0/1', 'ip address 10.231.1.1 255.255.255.0', 'no shutdown', 'exit',
             'router ospf 1', 'network 10.231.12.0 0.0.0.3 area 0',
             'network 10.231.1.0 0.0.0.255 area 0', 'end')
        _cli(client, r2, 'configure terminal',
             'interface GigabitEthernet0/0/0', 'ip address 10.231.12.2 255.255.255.252', 'no shutdown', 'exit',
             'interface GigabitEthernet0/0/1', 'ip address 10.231.23.1 255.255.255.252', 'no shutdown', 'exit',
             'router ospf 1', 'network 10.231.12.0 0.0.0.3 area 0',
             'network 10.231.23.0 0.0.0.3 area 5', 'area 5 nssa', 'end')
        _cli(client, r3, 'configure terminal',
             'interface GigabitEthernet0/0/0', 'ip address 10.231.23.2 255.255.255.252', 'no shutdown', 'exit',
             'interface GigabitEthernet0/0/1', 'ip address 10.231.3.1 255.255.255.0', 'no shutdown', 'exit',
             'ip route 198.51.100.0 255.255.255.0 Null0',
             'router ospf 1', 'network 10.231.23.0 0.0.0.3 area 5',
             'network 10.231.3.0 0.0.0.255 area 5', 'area 5 nssa',
             'redistribute static subnets', 'end')
        ok = _wait(lambda: EXT in _cli(client, r1, 'show ip route')
                   and '10.231.1.0/24' in _cli(client, r3, 'show ip route'))
        assert ok, (_cli(client, r1, 'show ip route'), _cli(client, r3, 'show ip route'))
        return client

    def test_n2_inside_nssa_and_e2_beyond_abr(self, lab):
        out2 = _cli(lab, self.r2, 'show ip route')
        assert re.search(r'^O N2\s+198\.51\.100\.0/24', out2, re.M), out2
        out1 = _cli(lab, self.r1, 'show ip route')
        assert re.search(r'^O E2\s+198\.51\.100\.0/24', out1, re.M), out1

    def test_plain_nssa_still_gets_inter_area_routes(self, lab):
        out3 = _cli(lab, self.r3, 'show ip route')
        assert re.search(r'^O IA\s+10\.231\.1\.0/24', out3, re.M), out3
        assert '0.0.0.0/0' not in out3

    def test_no_summary_replaces_ia_routes_with_default(self, lab):
        _cli(lab, self.r2, 'configure terminal', 'router ospf 1', 'area 5 nssa no-summary', 'end')
        assert _wait(lambda: '10.231.1.0/24' not in _cli(lab, self.r3, 'show ip route'), 20), \
            _cli(lab, self.r3, 'show ip route')
        out3 = _cli(lab, self.r3, 'show ip route')
        assert re.search(r'^O IA\*?\s+0\.0\.0\.0/0', out3, re.M), out3
        # 外部経路の変換は no-summary とは関係なく続く
        assert re.search(r'^O E2\s+198\.51\.100\.0/24', _cli(lab, self.r1, 'show ip route'), re.M)
        rc = _cli(lab, self.r2, 'show running-config')
        assert 'area 5 nssa no-summary' in rc, rc

    def test_show_ip_ospf_reports_area_kinds(self, lab):
        out2 = _cli(lab, self.r2, 'show ip ospf')
        assert 'It is an area border router' in out2, out2
        assert 'Number of areas in this router is 2. 1 normal 0 stub 1 nssa' in out2, out2
        assert 'It is a NSSA area' in out2
        assert 'Perform type-7/type-5 LSA translation' in out2
        out3 = _cli(lab, self.r3, 'show ip ospf')
        assert 'It is an autonomous system boundary router' in out3, out3
        proto = _cli(lab, self.r2, 'show ip protocols')
        assert '2. 1 normal 0 stub 1 nssa' in proto, proto
