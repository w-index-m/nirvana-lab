"""
既存の LibreNMS をニルヴァーナ(cyber-view-standalone)に足すときの回帰テスト(ネットワーク・docker 非依存)

- sources.LibreNMS: REST API(/api/v0)の devices / ports / processor / alerts / eventlog / links を読む
- Collector: 流量・ifOperStatus(POLL)・装置の down(応答なし)・CPU・警報(発報 → 解決で「情」)・イベントログ
- Zabbix と同時につないだとき: 同じ IF の流量は rate_order の順で 1 つ、警報は両方、モードは ADD-ON (ZABBIX + LIBRENMS)
本物の LibreNMS 26.11.0 / Zabbix 7.0 での確認は docs/nirvana-librenms-addon.md。
"""
import json
import os
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'cyber-view-standalone'))
sys.path.insert(0, os.path.dirname(__file__))
import server as sa_server  # noqa: E402
import start_nirvana as SN  # noqa: E402
from cvs import config as sa_config  # noqa: E402
from cvs import sources as S  # noqa: E402
from test_nirvana_zabbix_addon import FakeZabbix  # noqa: E402

TOKEN = 'lnms-test-token'


class FakeLibreNMS:
    """LibreNMS の /api/v0 の必要な分だけ(本物の 26.11.0 の応答の形に合わせる)"""

    def __init__(self):
        self.devices = [
            {'device_id': 1, 'hostname': '10.9.0.1', 'sysName': 'r1', 'ip': '10.9.0.1', 'status': 1,
             'status_reason': '', 'disabled': 0, 'ignore': 0},
            {'device_id': 2, 'hostname': '10.9.0.2', 'sysName': 'r2', 'ip': '10.9.0.2', 'status': 1,
             'status_reason': '', 'disabled': 0, 'ignore': 0},
            {'device_id': 3, 'hostname': 'other', 'sysName': 'x', 'ip': '10.99.0.1', 'status': 1,
             'status_reason': '', 'disabled': 0, 'ignore': 0},     # 設定に無い装置(無視する)
        ]
        # ifIn/OutOctets_rate は bytes/s
        self.ports = [
            {'port_id': 11, 'device_id': 1, 'ifName': 'Gi0/0/0', 'ifDescr': 'GigabitEthernet0/0/0',
             'ifOperStatus': 'up', 'ifAdminStatus': 'up', 'ifSpeed': 100000000,
             'ifInOctets_rate': 1000, 'ifOutOctets_rate': 2000},
            {'port_id': 21, 'device_id': 2, 'ifName': 'Gi0/0/0', 'ifDescr': 'GigabitEthernet0/0/0',
             'ifOperStatus': 'up', 'ifAdminStatus': 'up', 'ifSpeed': 100000000,
             'ifInOctets_rate': 2000, 'ifOutOctets_rate': 1000},
        ]
        self.alerts = []
        self.events = {}         # hostname -> [行]
        self.calls = []
        fake = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                u = urllib.parse.urlparse(self.path)
                q = dict(urllib.parse.parse_qsl(u.query))
                fake.calls.append((u.path, q))
                if self.headers.get('X-Auth-Token') != TOKEN:
                    return self._send(401, {'message': 'Unauthenticated.'})
                code, body = fake.handle(u.path[len('/api/v0/'):], q)
                self._send(code, body)

            def _send(self, code, body):
                b = json.dumps(body).encode()
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b)

            def log_message(self, *a):
                pass
        self.srv = HTTPServer(('127.0.0.1', 0), H)
        self.url = f'http://127.0.0.1:{self.srv.server_port}'
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def handle(self, path, q):
        ok = {'status': 'ok'}
        if path == 'devices':
            return 200, {**ok, 'devices': self.devices}
        if path == 'ports':
            return 200, {**ok, 'ports': self.ports}
        if path.startswith('devices/') and path.endswith('/health/device_processor'):
            did = int(path.split('/')[1])
            return 200, {**ok, 'graphs': [{'sensor_id': did * 100, 'desc': 'CPU'}]}
        if '/health/device_processor/' in path:
            did = int(path.split('/')[1])
            return 200, {**ok, 'graphs': [{'sensor_id': did * 100, 'processor_usage': 30 + did}]}
        if path == 'alerts':
            return 200, {**ok, 'alerts': [a for a in self.alerts if str(a['state']) == q.get('state', '1')]}
        if path.startswith('logs/eventlog/'):
            host = urllib.parse.unquote(path.split('/', 2)[2])
            return 200, {**ok, 'logs': self.events.get(host, [])}
        if path == 'resources/links':
            return 404, {'status': 'error', 'message': 'Links do not exist'}
        return 404, {'status': 'error', 'message': 'not found'}


@pytest.fixture
def lnms():
    f = FakeLibreNMS()
    yield f
    f.srv.shutdown()


@pytest.fixture
def zbx():
    f = FakeZabbix()
    yield f
    f.srv.shutdown()


def _cfg(sources, **extra):
    return sa_config.validate({
        'devices': [
            {'id': 'r1', 'hostname': 'R1', 'type': 'cisco', 'mgmt_ip': '10.9.0.1',
             'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.9.12.1', 'prefix': 30}]},
            {'id': 'r2', 'hostname': 'R2', 'type': 'cisco', 'mgmt_ip': '10.9.0.2',
             'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.9.12.2', 'prefix': 30}]},
        ],
        'links': [{'a': 'r1', 'a_if': 'GigabitEthernet0/0/0', 'b': 'r2', 'b_if': 'GigabitEthernet0/0/0'}],
        'sources': sources, **extra})


def _app(sources, **extra):
    app = sa_server.create_app(_cfg(sources, **extra), start_collector=False)
    return app, app.state.collector, TestClient(app)


def _ts(t):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t))


# ── sources.LibreNMS ──

def test_source_reads_devices_ports_cpu_alerts(lnms):
    L = S.LibreNMS(lnms.url, TOKEN)
    devs = {d['device_id']: d for d in L.devices()}
    assert devs[1]['up'] is True and devs[1]['sysName'] == 'r1'
    p = L.ports()
    assert p[1]['gi0/0/0']['in_bps'] == 8000 and p[1]['gi0/0/0']['out_bps'] == 16000   # bytes/s → bps
    assert p[1]['gi0/0/0']['oper'] == 'up' and p[1]['gi0/0/0']['speed'] == 100000000
    assert L.cpu(1) == 31
    assert L.links() == []            # 404 Links do not exist は「無い」


def test_source_bad_token_is_explained(lnms):
    with pytest.raises(RuntimeError, match='トークン'):
        S.LibreNMS(lnms.url, 'wrong').devices()


def test_admin_down_and_lowerlayerdown_are_down(lnms):
    lnms.ports[0]['ifAdminStatus'] = 'down'
    lnms.ports[1]['ifOperStatus'] = 'lowerLayerDown'
    p = S.LibreNMS(lnms.url, TOKEN).ports()
    assert p[1]['gi0/0/0']['oper'] == 'down' and p[2]['gi0/0/0']['oper'] == 'down'


def test_log_level_follows_state_after_change():
    lv = S.librenms_log_level
    assert lv('ifOperStatus: down -> up', 2) == 6           # 復旧は問題にしない
    assert lv('ifOperStatus: up -> down', 2) == 4
    assert lv('Device status changed to Down from snmp check.', 2) == 4
    assert lv('Device status changed to Up from snmp check.', 2) == 6
    assert lv('anything', 5) == 3 and lv('anything', 4) == 4
    assert lv('Device added', 2) is None


# ── Collector(LibreNMS だけ) ──

def test_librenms_only_rates_cpu_and_mode(lnms):
    app, col, c = _app({'librenms': {'url': lnms.url, 'token': TOKEN}})
    col.tick()
    ln = c.get('/api/traffic/links').json()['links'][0]
    assert ln['down'] is False
    assert ln['source'] == 'librenms'
    h = c.get('/api/traffic/health').json()
    assert h['mode'] == 'zabbix' and h['addons'] == ['librenms']      # アドオンモード(LibreNMS だけ)
    tr = [x for x in h['categories'] if x['key'] == 'traffic'][0]
    assert 'librenms' in tr['summary']
    hosts = c.get('/api/traffic/hosts').json()
    cpu = {d['id']: d.get('cpu') for d in hosts['hosts']}
    assert cpu.get('r1') == 31


def test_device_down_is_unreachable_and_port_down_is_poll_evidence(lnms):
    lnms.devices[1]['status'] = 0
    lnms.devices[1]['status_reason'] = 'snmp'
    lnms.ports[0]['ifOperStatus'] = 'down'
    app, col, c = _app({'librenms': {'url': lnms.url, 'token': TOKEN}})
    col.tick()
    ln = c.get('/api/traffic/links').json()['links'][0]
    assert ln['down'] is True and ln['evidence'].get('POLL') in ('down', 'lost')
    net = [x for x in c.get('/api/traffic/health').json()['categories'] if x['key'] == 'network'][0]
    assert net['state'] == 'crit' and any(u['id'] == 'r2' for u in net['unreachable'])


def test_alert_fires_then_resolves_as_info(lnms):
    now = time.time()
    lnms.alerts = [{'id': 7, 'rule_id': 1, 'device_id': 2, 'hostname': '10.9.0.2', 'severity': 'critical',
                    'state': 1, 'timestamp': _ts(now - 30), 'name': 'Devices up/down'}]
    app, col, c = _app({'librenms': {'url': lnms.url, 'token': TOKEN}})
    col.poll_librenms_alerts(now)
    al = c.get('/api/traffic/alerts').json()
    al = al.get('alerts', al)
    a = [x for x in al if x['rule'] == 'librenms_alert']
    assert len(a) == 1 and a[0]['severity'] == 'high' and 'R2' in a[0]['detail']
    net = [x for x in c.get('/api/traffic/health').json()['categories'] if x['key'] == 'network'][0]
    assert 'LibreNMS の警報 1件' in net['summary']
    col.poll_librenms_alerts(now + 5)          # 同じ警報は重ねない
    al = c.get('/api/traffic/alerts').json()
    assert len([x for x in al.get('alerts', al) if x['rule'] == 'librenms_alert']) == 1
    lnms.alerts = []                           # 解決
    col.poll_librenms_alerts(now + 10)
    ev = c.get('/api/traffic/routes').json()['events']
    assert any(e['kind'] == 'lnms_ok' and e['dev'] == 'r2' for e in ev)


def test_api_error_does_not_count_as_resolved(lnms):
    now = time.time()
    lnms.alerts = [{'id': 8, 'rule_id': 2, 'device_id': 1, 'hostname': '10.9.0.1', 'severity': 'warning',
                    'state': 1, 'timestamp': _ts(now), 'name': 'Port status up/down'}]
    app, col, c = _app({'librenms': {'url': lnms.url, 'token': TOKEN}})
    col.poll_librenms_alerts(now)
    col.lnms.token = 'wrong'                   # 読めなくなった
    col.poll_librenms_alerts(now + 10)
    assert col._lnms_open and 'librenms' in col.errors
    ev = c.get('/api/traffic/routes').json()['events']
    assert not any(e['kind'] == 'lnms_ok' for e in ev)


def test_eventlog_into_log_flow_with_port_names(lnms):
    now = time.time()
    lnms.events['10.9.0.2'] = [
        {'event_id': 1, 'datetime': _ts(now - 20), 'type': 'interface', 'reference': 21, 'severity': 2,
         'message': 'ifOperStatus: up -> down'},
        {'event_id': 2, 'datetime': _ts(now - 10), 'type': 'interface', 'reference': 21, 'severity': 2,
         'message': 'ifOperStatus: down -> up'},
    ]
    app, col, c = _app({'librenms': {'url': lnms.url, 'token': TOKEN}})
    col.tick()
    d = c.get('/api/traffic/logs?since=0&limit=20').json()
    msgs = [(x['host'], x['msg']) for x in d['logs']]
    assert ('R2', 'LibreNMS: Gi0/0/0 ifOperStatus: up -> down') in msgs
    assert d['source'] == 'librenms'
    sy = [x for x in c.get('/api/traffic/health').json()['categories'] if x['key'] == 'syslog'][0]
    assert 'warning 1' in sy['summary']        # 復旧(down -> up)は warning にしない
    assert col.poll_librenms_logs() == 0       # 同じ行は重ねない


def test_logs_can_be_turned_off(lnms):
    app, col, c = _app({'librenms': {'url': lnms.url, 'token': TOKEN, 'logs': False}})
    assert col.poll_librenms_logs() == 0
    assert not any(p.startswith('/api/v0/logs') for p, _ in lnms.calls)


def test_devices_matched_by_librenms_host(lnms):
    lnms.devices[0].update(hostname='core-r1.example', sysName='core-r1', ip='192.0.2.1')
    cfg = _cfg({'librenms': {'url': lnms.url, 'token': TOKEN}})
    cfg['devices'][0]['librenms_host'] = 'core-r1.example'
    app = sa_server.create_app(sa_config.validate(cfg), start_collector=False)
    assert app.state.collector._librenms_map()[1][0] == 'r1'


# ── Zabbix と LibreNMS を同時に ──

def _zbx_lab(zbx, in_bps=5e6):
    now = time.time()
    zbx.hosts = [{'hostid': '1', 'host': 'R1', 'name': 'R1', 'interfaces': [{'ip': '10.9.0.1', 'type': '2', 'available': '1'}]},
                 {'hostid': '2', 'host': 'R2', 'name': 'R2', 'interfaces': [{'ip': '10.9.0.2', 'type': '2', 'available': '1'}]}]
    zbx.items = []
    for hid in ('1', '2'):
        for n, v in (('Bits received', in_bps), ('Bits sent', in_bps), ('Operational status', 1)):
            zbx.items.append({'hostid': hid, 'itemid': f'{hid}{n}', 'name': f'Interface Gi0/0/0(): {n}',
                              'key_': n, 'value_type': '3', 'status': '0', 'lastvalue': str(v),
                              'lastclock': str(int(now))})


def _rate_src(c):
    ln = c.get('/api/traffic/links').json()['links'][0]
    return ln, json.dumps(ln)


def test_both_addons_one_screen_rate_order_and_alerts(lnms, zbx):
    _zbx_lab(zbx)
    now = time.time()
    lnms.alerts = [{'id': 9, 'rule_id': 1, 'device_id': 1, 'hostname': '10.9.0.1', 'severity': 'warning',
                    'state': 1, 'timestamp': _ts(now), 'name': 'Port status up/down'}]
    src = {'zabbix': {'url': zbx.url, 'token': 'x'}, 'librenms': {'url': lnms.url, 'token': TOKEN}}
    app, col, c = _app(src)
    col.tick()
    h = c.get('/api/traffic/health').json()
    assert h['mode'] == 'zabbix' and h['addons'] == ['zabbix', 'librenms']
    ln, s = _rate_src(c)
    assert ln['source'] == 'zabbix'                            # 既定は Zabbix が先
    assert any(a['rule'] == 'librenms_alert' for a in (lambda d: d.get('alerts', d))(c.get('/api/traffic/alerts').json()))
    # 優先順を変えると LibreNMS の値になる
    app2, col2, c2 = _app(src | {'rate_order': ['librenms', 'zabbix']})
    col2.tick()
    assert _rate_src(c2)[0]['source'] == 'librenms'


def test_rate_falls_back_to_librenms_when_zabbix_has_no_item(lnms, zbx):
    _zbx_lab(zbx)
    zbx.items = [i for i in zbx.items if i['hostid'] != '2']   # R2 は Zabbix に流量が無い
    app, col, c = _app({'zabbix': {'url': zbx.url, 'token': 'x'}, 'librenms': {'url': lnms.url, 'token': TOKEN}})
    col.tick()
    assert _rate_src(c)[0]['source'] == 'librenms+zabbix'      # 片側ずつ別のデータ元(R1 は Zabbix、R2 は LibreNMS)


def test_mode_both_with_native_source(lnms):
    app, col, c = _app({'librenms': {'url': lnms.url, 'token': TOKEN},
                        'syslog': {'listen': '127.0.0.1:0'}})
    assert col.mode() == 'both' and col.addons() == ['librenms']


def test_launcher_keeps_librenms_in_addon_mode_and_drops_it_in_native():
    cfg = {'sources': {'zabbix': {'url': 'z'}, 'librenms': {'url': 'l'}, 'prometheus': {'url': 'p'},
                       'rate_order': ['librenms', 'zabbix']}}
    z = SN.zabbix_config(cfg)
    assert set(z['sources']) == {'zabbix', 'librenms', 'rate_order'} and z['mode'] == 'zabbix'
    n = SN.native_config(cfg)
    assert set(n['sources']) == {'prometheus'}
    assert SN.zabbix_config({'sources': {'librenms': {'url': 'l'}}})['sources'] == {'librenms': {'url': 'l'}}
    assert SN.native_config({'sources': {'librenms': {'url': 'l'}}}) is None


def test_screen_knows_librenms():
    html = open(os.path.join(ROOT, 'static', 'cyber_view.html'), encoding='utf-8').read()
    assert "librenms: '#c08bff'" in html and 'lnms_ok' in html and 'ADD-ON (' in html
    assert html == open(os.path.join(ROOT, 'cyber-view-standalone', 'web', 'cyber_view.html'), encoding='utf-8').read()


def test_zabbix_keeps_working_when_librenms_is_unreachable(zbx):
    """LibreNMS が止まっていても(接続拒否)、Zabbix の流量・リンクはそのまま出る。LibreNMS は addons_down に入る"""
    _zbx_lab(zbx)
    dead = 'http://127.0.0.1:9'                         # 何も待ち受けていない
    app, col, c = _app({'zabbix': {'url': zbx.url, 'token': 'x'}, 'librenms': {'url': dead, 'token': TOKEN, 'timeout': 1}})
    col.tick()
    ln = c.get('/api/traffic/links').json()['links'][0]
    assert ln['source'] == 'zabbix' and ln['down'] is False
    h = c.get('/api/traffic/health').json()
    assert h['addons'] == ['zabbix', 'librenms'] and h['addons_down'] == ['librenms']
    assert 'librenms' in h['errors'] and 'zabbix' not in h['errors']
    assert 'librenms' not in h['sources']['logs']      # 届かない LibreNMS はログの取得元に数えない
    net = [x for x in h['categories'] if x['key'] == 'network'][0]
    assert net['state'] != 'crit'                       # 届かないだけで「異常」にはしない
