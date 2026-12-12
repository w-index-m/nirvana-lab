"""
相手側の shutdown でこちらのポートも down/down になる(実機と同じ)

サンドボックスで Zabbix + LibreNMS につないで CR2 Gi0/0/0 を shutdown したとき、
エミュレータは CR2 側だけを down にし、CR1 側の Gi0/0/0 は up のままで、届かない ping の
送信もカウンタに積んでいた(ニルヴァーナに断の間も約 18 Mbps と出ていた)。
- SNMP の ifOperStatus・show ip interface brief・show interfaces・gNMI の oper-status は相手の shutdown で down
- どちらかの端が shutdown のリンクには流量を積まない
- 相手側の装置も %LINK-3-UPDOWN / %LINEPROTO-5-UPDOWN を出す(show logging に残る)。戻すと up
"""
import os
import sys
import uuid

os.environ['NETLAB_AUTH_DISABLE'] = '1'

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import app as app_module  # noqa: E402
from engine.gnmi_agent import _oc_state  # noqa: E402
from engine.protocols import snmp_agent, vnet  # noqa: E402

_RUN = uuid.uuid4().hex[:6]
_NET = int(_RUN, 16) % 250 + 1   # 前回の試験の装置が saved_config.json から戻っても IP が重ならないように
OPER, HC_OUT = '1.3.6.1.2.1.2.2.1.8.', '1.3.6.1.2.1.31.1.1.1.10.'
IFNAME = '1.3.6.1.2.1.31.1.1.1.1.'


@pytest.fixture(scope='module')
def client():
    return TestClient(app_module.app)


def _cli(c, dev, *cmds):
    out = ''
    for cmd in cmds:
        out = c.post('/api/cli', json={'device_id': dev, 'command': cmd}).json().get('output', '')
    return out


def _lab(c, n):
    a, b = f'ps-a-{_RUN}-{n}', f'ps-b-{_RUN}-{n}'
    c.post('/api/device', json={'id': a, 'type': 'cisco', 'hostname': f'PSA{n}'})
    c.post('/api/device', json={'id': b, 'type': 'cisco', 'hostname': f'PSB{n}'})
    c.post('/api/link', json={'a': a, 'b': b, 'iface_a': 'GigabitEthernet0/0/0', 'iface_b': 'GigabitEthernet0/0/0'})
    _cli(c, a, 'configure terminal', 'interface GigabitEthernet0/0/0', f'ip address 10.{n}.{_NET}.1 255.255.255.252',
         'no shutdown', 'end')
    _cli(c, b, 'configure terminal', 'interface GigabitEthernet0/0/0', f'ip address 10.{n}.{_NET}.2 255.255.255.252',
         'no shutdown', 'end')
    return a, b


def _mib(dev):
    m = {o: str(v) for o, _t, v in snmp_agent._build_mib(dev)}
    idx = {v: o[len(IFNAME):] for o, v in m.items() if o.startswith(IFNAME)}
    return m, idx['Gi0/0/0']


def _shut(c, dev, on=True):
    _cli(c, dev, 'configure terminal', 'interface GigabitEthernet0/0/0', 'shutdown' if on else 'no shutdown', 'end')


def test_peer_shutdown_makes_this_side_down_everywhere(client):
    a, b = _lab(client, 171)
    m, i = _mib(a)
    assert m[OPER + i] == '1'
    _shut(client, b)
    assert vnet.peer_shut(a, 'GigabitEthernet0/0/0')
    m, i = _mib(a)
    assert m[OPER + i] == '2'                                            # SNMP
    brief = _cli(client, a, 'show ip interface brief')
    row = next(r for r in brief.splitlines() if r.startswith('GigabitEthernet0/0/0'))
    assert row.split()[-2:] == ['down', 'down']                          # 管理上は up のまま(administratively ではない)
    assert 'administratively' not in row
    assert _cli(client, a, 'show interfaces GigabitEthernet0/0/0').splitlines()[0] == \
        'GigabitEthernet0/0/0 is down, line protocol is down (notconnect)'
    st = app_module.device_sessions[a]
    assert _oc_state(a, 'GigabitEthernet0/0/0', st.interfaces['GigabitEthernet0/0/0'])['oper-status'] == 'DOWN'
    _shut(client, b, on=False)
    m, i = _mib(a)
    assert m[OPER + i] == '1'
    assert _oc_state(a, 'GigabitEthernet0/0/0', st.interfaces['GigabitEthernet0/0/0'])['oper-status'] == 'UP'


def test_no_traffic_counted_on_a_link_with_a_shut_end(client):
    a, b = _lab(client, 172)
    _shut(client, b)
    m, i = _mib(a)
    before = int(m[HC_OUT + i])
    assert 'Success rate is 0 percent' in _cli(client, a, f'ping 10.172.{_NET}.2 repeat 100 size 1500')
    m, _ = _mib(a)
    assert int(m[HC_OUT + i]) == before                                  # 届かない送信は積まない
    _shut(client, b, on=False)
    assert 'Success rate is 100 percent' in _cli(client, a, f'ping 10.172.{_NET}.2 repeat 100 size 1500')
    m, _ = _mib(a)
    assert int(m[HC_OUT + i]) - before == 100 * 1500


def test_peer_logs_link_down_and_up(client):
    a, b = _lab(client, 173)
    _shut(client, b)
    log = _cli(client, a, 'show logging')
    assert '%LINK-3-UPDOWN: Interface GigabitEthernet0/0/0, changed state to down' in log
    assert '%LINEPROTO-5-UPDOWN: Line protocol on Interface GigabitEthernet0/0/0, changed state to down' in log
    _shut(client, b)                                                     # 2回目の shutdown では重ねて出さない
    assert _cli(client, a, 'show logging').count('changed state to down') == log.count('changed state to down')
    _shut(client, b, on=False)
    assert '%LINK-3-UPDOWN: Interface GigabitEthernet0/0/0, changed state to up' in _cli(client, a, 'show logging')


def test_peer_already_shut_stays_quiet(client):
    a, b = _lab(client, 174)
    _shut(client, a)
    n_b = _cli(client, b, 'show logging').count('changed state to')
    _shut(client, a, on=False)
    _shut(client, b)                                                     # a は up なので a にはログが出る
    assert 'changed state to down' in _cli(client, a, 'show logging')
    # a を shutdown してから b を戻しても、a(shutdown 中)には up のログを出さない
    _shut(client, a)
    n_a = _cli(client, a, 'show logging').count('changed state to up')
    _shut(client, b, on=False)
    assert _cli(client, a, 'show logging').count('changed state to up') == n_a
    assert _cli(client, b, 'show logging').count('changed state to') >= n_b
