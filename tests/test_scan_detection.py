"""スキャン・総当たりの検知(単体版 cvs/scan_rules.py)と、エミュレータの ACL の log

ニルヴァーナは装置宛ての通信を直接は見られないので、装置が出す記録を数えて判定する。
  ACL の拒否ログ(%SEC-6-IPACCESSLOG…)  → conn_scan(同じ宛先に多くのポート)/ scan(多くの宛先)
  ログイン失敗(%SEC_LOGIN-…・sshd)      → login_brute
  フロー(NetFlow / sFlow)               → conn_scan / scan(台数は自分の網の中だけ)
エミュレータは vty の access-class で log 付きの行が拒否したとき、実機と同じ ACL のログを出す。
本物の nmap → エミュレータ → syslog → 単体版ニルヴァーナの通しは docs/scan-detection.md。
"""
import os
import sys

os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'cyber-view-standalone'))
from cvs import config as sa_config  # noqa: E402
from cvs import scan_rules as SR  # noqa: E402
from cvs.collector import Collector  # noqa: E402


# ── 行の読み取り(実機の書式) ─────────────────────────────
def test_parse_ios_acl_logs():
    a = SR.parse_acl('Nov 30 16:00:01 CR1 %SEC-6-IPACCESSLOGP: list VTY-IN denied tcp 192.0.2.50(51544) -> '
                     '10.1.1.1(22), 1 packet')
    assert a == {'acl': 'VTY-IN', 'action': 'denied', 'proto': 'tcp', 'src': '192.0.2.50', 'sport': 51544,
                 'dst': '10.1.1.1', 'dport': 22}
    a = SR.parse_acl('%SEC-6-IPACCESSLOGP: list 120 denied tcp 192.0.2.50(51544) (GigabitEthernet1/0/1 ) -> '
                     '10.1.1.1(443), 3 packets')
    assert a['dst'] == '10.1.1.1' and a['dport'] == 443
    a = SR.parse_acl('%SEC-6-IPACCESSLOGDP: list 120 denied icmp 192.0.2.50 -> 10.1.1.1 (8/0), 1 packet')
    assert a['proto'] == 'icmp' and a['dst'] == '10.1.1.1' and a['dport'] == 0
    a = SR.parse_acl('%SEC-6-IPACCESSLOGS: list 20 denied 192.0.2.50 1 packet')
    assert a['src'] == '192.0.2.50' and a['dst'] is None
    a = SR.parse_acl('%ACLLOG-6-ACLLOG_FLOW_INTERVAL: Src IP: 192.0.2.50, Dst IP: 10.1.1.1, Src Port: 40000, '
                     'Dst Port: 8080, Src Intf: Ethernet1/1, Protocol: "TCP"(6), Hit-count = 1')
    assert (a['src'], a['dst'], a['dport']) == ('192.0.2.50', '10.1.1.1', 8080)
    assert SR.parse_acl('%LINK-3-UPDOWN: Interface Gi1/0/1, changed state to down') is None


def test_parse_login_failures():
    assert SR.parse_login('%SEC_LOGIN-4-LOGIN_FAILED: Login failed [user: admin] [Source: 192.0.2.50] '
                          '[localport: 22] [Reason: Login Authentication Failed] at 16:00:01 JST') == ('fail', '192.0.2.50', 22)
    assert SR.parse_login('%SEC_LOGIN-1-QUIET_MODE_ON: Still timeleft for watching failures is 158 secs, '
                          '[user: admin] [Source: 192.0.2.50] [localport: 22]')[:2] == ('quiet', '192.0.2.50')
    assert SR.parse_login('sshd[812]: Failed password for invalid user oracle from 192.0.2.60 port 51000 ssh2') \
        == ('fail', '192.0.2.60', 22)
    assert SR.parse_login('%SEC_LOGIN-5-LOGIN_SUCCESS: Login Success [user: admin] [Source: 192.0.2.50]') is None


# ── 判定 ───────────────────────────────────────────
def _det(**cfg):
    fired = []
    devs = {'10.1.1.1': 'r1', '10.1.1.2': 'r2'}
    d = SR.ScanDetector(lambda rule, key, s, dd, detail, now: fired.append((rule, s, dd, detail)) or rule,
                        dev_of=lambda ip: devs.get(ip), internal=['10.1.0.0/16'], cfg=cfg)
    return d, fired


def _acl(src, dst, port):
    return f'%SEC-6-IPACCESSLOGP: list 120 denied tcp {src}(40000) -> {dst}({port}), 1 packet'


def test_acl_port_scan_and_cooldown():
    d, fired = _det()
    for i, p in enumerate(range(20, 29)):
        d.on_log('r1', _acl('192.0.2.50', '10.1.1.1', p), now=100 + i)
    assert not fired                                   # 9 ポートではまだ
    d.on_log('r1', _acl('192.0.2.50', '10.1.1.1', 80), now=110)
    assert fired[0][:3] == ('conn_scan', 'r1', '192.0.2.50') and '10 ポート' in fired[0][3]
    d.on_log('r1', _acl('192.0.2.50', '10.1.1.1', 81), now=111)
    assert len(fired) == 1                             # 同じ相手はしばらく出さない
    for i, p in enumerate(range(30, 40)):              # 冷却(120 秒)の後に、また 10 ポート
        d.on_log('r1', _acl('192.0.2.50', '10.1.1.1', p), now=400 + i)
    assert len(fired) == 2


def test_acl_ports_outside_window_are_forgotten():
    d, fired = _det()
    for i, p in enumerate(range(20, 30)):
        d.on_log('r1', _acl('192.0.2.50', '10.1.1.1', p), now=100 + i * 10)   # 90 秒かけて 10 ポート
    assert not fired


def test_acl_sweep_counts_hosts_and_standard_acl_counts_devices():
    d, fired = _det()
    for i in range(5):
        d.on_log('r1', _acl('192.0.2.70', f'10.1.2.{i}', 22), now=100 + i)
    assert fired[-1][:2] == ('scan', '192.0.2.70') and '5 台' in fired[-1][3]
    d, fired = _det()
    for i, dev in enumerate(['r1', 'r2', 'r3', 'r4', 'r5']):   # 標準 ACL のログは宛先が無い → 装置で数える
        d.on_log(dev, '%SEC-6-IPACCESSLOGS: list 20 denied 192.0.2.80 1 packet', now=100 + i)
    assert fired and fired[-1][0] == 'scan'


def test_login_brute_and_quiet_mode():
    d, fired = _det()
    line = ('%SEC_LOGIN-4-LOGIN_FAILED: Login failed [user: admin] [Source: 192.0.2.90] [localport: 22] '
            '[Reason: Login Authentication Failed]')
    for i in range(4):
        d.on_log('r1', line, now=100 + i)
    assert not fired
    d.on_log('r1', line, now=105)
    assert fired[0][:3] == ('login_brute', 'r1', '192.0.2.90') and '5 回' in fired[0][3]
    d2, f2 = _det()
    d2.on_log('r2', '%SEC_LOGIN-1-QUIET_MODE_ON: Still timeleft for watching failures is 60 secs, '
                    '[user: admin] [Source: 192.0.2.91] [localport: 22]', now=100)
    assert f2[0][:3] == ('login_brute', 'r2', '192.0.2.91')


def test_flow_scan_internal_sweep_and_no_false_positive():
    d, fired = _det()
    for i, p in enumerate(range(1000, 1019)):
        d.on_flow({'src': '192.0.2.50', 'dst': '10.1.1.1', 'proto': 'tcp', 'dport': p, 't': 100 + i * 0.1})
    assert not fired
    d.on_flow({'src': '192.0.2.50', 'dst': '10.1.1.1', 'proto': 'tcp', 'dport': 2000, 't': 102})
    assert fired[0][:3] == ('conn_scan', 'r1', '192.0.2.50')
    d, fired = _det()
    for i in range(10):                                # 自分の網の 10 台へ
        d.on_flow({'src': '10.9.9.9', 'dst': f'10.1.3.{i}', 'proto': 'tcp', 'dport': 445, 't': 100 + i})
    assert fired[0][:2] == ('scan', '10.9.9.9')
    d, fired = _det()
    for i in range(50):                                # 普通の PC がインターネットのたくさんのサーバーへ 443
        d.on_flow({'src': '10.1.5.5', 'dst': f'203.0.113.{i}', 'proto': 'tcp', 'dport': 443, 't': 100 + i})
    assert not fired
    for p in range(100, 140):                          # 自分の装置が出した通信は数えない
        d.on_flow({'src': '10.1.1.1', 'dst': '10.1.1.2', 'proto': 'udp', 'dport': p, 't': 200})
    assert not fired


def test_thresholds_can_be_changed():
    d, fired = _det(acl_ports=3, window=30)
    for i, p in enumerate((22, 23, 80)):
        d.on_log('r1', _acl('192.0.2.50', '10.1.1.1', p), now=100 + i)
    assert fired and fired[0][0] == 'conn_scan'


# ── 単体版に組み込んだ時 ──────────────────────────────
def _collector(extra=None):
    cfg = sa_config.validate({
        'devices': [{'id': 'r1', 'hostname': 'R1', 'type': 'cisco', 'mgmt_ip': '10.1.1.1',
                     'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.1.1.1', 'prefix': 24}]}],
        'links': [], 'sources': dict({'prometheus': {'url': 'http://127.0.0.1:1'}}, **(extra or {}))})
    return Collector(cfg)


def test_collector_logs_become_security_alerts():
    col = _collector()
    assert [str(n) for n in col.sec.scan.internal] == ['10.1.1.0/24']    # 既定の「自分の網」は IF のサブネット
    for i in range(5):
        msg = ('%SEC_LOGIN-4-LOGIN_FAILED: Login failed [user: admin] [Source: 192.0.2.90] [localport: 22] '
               f'[Reason: Login Authentication Failed] at 16:00:0{i}')
        col.analytics.record_log('r1', 'R1', msg, 1000 + i)
        col.sec.on_log('r1', msg, 1000 + i)
    al = [a for a in col.analytics.alerts if a['rule'] == 'login_brute']
    assert al and al[0]['source'] == 'IDS' and al[0]['severity'] == 'high' and al[0]['src'] == 'r1'
    col.snapshot = lambda w=60: {'links': [], 'unreachable': [], 'sources_used': [], 'now': 1010}
    import time as _t
    real = _t.time
    _t.time = lambda: 1010
    try:
        sec = next(c for c in col.health()['categories'] if c['key'] == 'security')
    finally:
        _t.time = real
    assert sec['state'] == 'crit' and 'ログイン失敗の連続' in sec['details'][0]


def test_collector_scan_detect_settings_and_darknet_counts_as_security():
    col = _collector({'scan_detect': {'internal': ['172.16.0.0/12'], 'login_failures': 2}})
    assert [str(n) for n in col.sec.scan.internal] == ['172.16.0.0/12'] and col.sec.scan.cfg['login_failures'] == 2
    col.analytics.fire('darknet_scan', 'x', '198.51.100.7', None, 'darknet', now=1000)
    col.snapshot = lambda w=60: {'links': [], 'unreachable': [], 'sources_used': [], 'now': 1000}
    import time as _t
    real = _t.time
    _t.time = lambda: 1001
    try:
        sec = next(c for c in col.health()['categories'] if c['key'] == 'security')
    finally:
        _t.time = real
    assert sec['state'] == 'crit'


def test_screen_and_attack_map_know_the_rules():
    html = open(os.path.join(ROOT, 'static', 'cyber_view.html'), encoding='utf-8').read()
    assert "login_brute: 'BRUTE'" in html and "conn_scan: 'PSCAN'" in html and "scan: 'SCAN'" in html
    from cvs.attack_map import RULE_MAP
    assert {'conn_scan', 'scan', 'login_brute'} <= set(RULE_MAP)


# ── エミュレータの ACL の log ─────────────────────────
def test_emulator_vty_acl_log_lines():
    from fastapi.testclient import TestClient
    import app as A
    from engine import login_guard as LG
    c = TestClient(A.app)
    dev = 'scanlog-r1'
    c.post('/api/device', json={'id': dev, 'type': 'cisco', 'hostname': 'SCANLOG'})
    for cmd in ('configure terminal', 'ip access-list extended VTY-IN', 'permit tcp 10.0.0.0 0.255.255.255 any',
                'deny ip any any log', 'exit', 'access-list 20 permit 10.0.0.0 0.255.255.255',
                'access-list 20 deny any log', 'line vty 0 4', 'access-class VTY-IN in', 'end'):
        c.post('/api/cli', json={'device_id': dev, 'command': cmd})
    rc = c.post('/api/cli', json={'device_id': dev, 'command': 'show running-config'}).json()['output']
    assert ' deny ip any any log' in rc and 'access-list 20 deny any log' in rc
    st = A.device_sessions[dev]
    got = []
    old = LG._logger
    LG.set_logger(lambda d, fac, sev, mn, text: got.append(f'%{fac}-{sev}-{mn}: {text}'))
    try:
        assert LG.vty_denied(dev, st, '192.0.2.50', 51544, '10.1.1.1', 22) is True
        assert LG.vty_denied(dev, st, '10.2.2.2', 40000, '10.1.1.1', 22) is False      # 許可した送信元
        st.line_vty_access_class = '20'
        assert LG.vty_denied(dev, st, '192.0.2.51', 1, '10.1.1.1', 23) is True
    finally:
        LG.set_logger(old)
    assert got == ['%SEC-6-IPACCESSLOGP: list VTY-IN denied tcp 192.0.2.50(51544) -> 10.1.1.1(22), 1 packet',
                   '%SEC-6-IPACCESSLOGS: list 20 denied 192.0.2.51 1 packet']
    assert SR.parse_acl(got[0])['dport'] == 22 and SR.parse_acl(got[1])['dst'] is None
