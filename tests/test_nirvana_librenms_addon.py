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
from pathlib import Path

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
        if path == 'system':
            return 200, {**ok, 'system': [{'local_ver': '26.11.0'}]}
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
        if path == 'resources/ip/addresses':
            return 200, {**ok, 'ip_addresses': [
                {'ipv4_address': '10.9.12.1', 'ipv4_prefixlen': 30, 'port_id': 11},
                {'ipv4_address': '10.9.12.2', 'ipv4_prefixlen': 30, 'port_id': 21}]}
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


# ── 設定画面(setup_gui): 鍵・トークン、「LibreNMS につながるか試す」、「開始」 ──
import setup_gui as G  # noqa: E402


def _gui_env(tmp_path, monkeypatch, lnms, token=TOKEN):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    G.save_secrets({'LIBRENMS_URL': lnms.url, 'LIBRENMS_TOKEN': token})


def test_setup_gui_librenms_check_reports_what_can_be_read(tmp_path, monkeypatch, lnms):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    ok, log = G.librenms_check()
    assert not ok and 'LIBRENMS_URL' in log                                # 未設定
    _gui_env(tmp_path, monkeypatch, lnms, token='wrong')
    ok, log = G.librenms_check()
    assert not ok and 'LIBRENMS_TOKEN が違うか権限がありません' in log and 'wrong' not in log
    _gui_env(tmp_path, monkeypatch, lnms)
    lnms.devices[1]['status'] = 0
    lnms.alerts = [{'id': 1, 'rule_id': 1, 'device_id': 2, 'hostname': '10.9.0.2', 'severity': 'critical',
                    'state': 1, 'timestamp': _ts(time.time()), 'name': 'Devices up/down'}]
    form = G.parse_form({'target': '10.9.0.1,10.77.0.1', 'password': 'x'})
    (tmp_path / 'nirvana.yaml').write_text(G.nirvana_config(form, G.load_secrets()), encoding='utf-8')
    ok, log = G.librenms_check()
    assert ok and 'LibreNMS 26.11.0' in log and '装置 3 台' in log and '応答なし 1 台' in log
    assert 'ポート 2 個(流量の値があるもの 2 個)' in log and '発報中の警報 1 件' in log
    assert 'リンク情報(LLDP/CDP)なし' in log
    assert '2 台のうち 1 台が LibreNMS と結び付きます(結び付かない: SW2)' in log   # 管理 IP で結び付く
    assert TOKEN not in log


def test_setup_gui_writes_librenms_source_and_allows_addon_mode_without_zabbix(tmp_path, monkeypatch, lnms):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    assert not G.has_addon()
    form = G.parse_form({'target': '10.9.0.1', 'mode': 'zabbix'})
    assert 'アドオンモードには' in G.do_up({'target': '10.9.0.1', 'mode': 'zabbix'})['log']
    G.save_secrets({'LIBRENMS_URL': lnms.url, 'LIBRENMS_TOKEN': TOKEN})
    assert G.has_addon()
    cfg = G.nirvana_config(form, G.load_secrets())
    assert f'  librenms:\n    url: {lnms.url}\n    token: ${{LIBRENMS_TOKEN}}' in cfg and TOKEN not in cfg
    assert 'zabbix:' not in cfg
    started = []
    monkeypatch.setattr(G, 'launch_mode', lambda mode, env=None, **k: (started.append((mode, env)), (True, 'ok'))[1])
    r = G.do_up({'target': '10.9.0.1', 'mode': 'zabbix'})
    assert r['ok'] and started[-1][0] == 'zabbix' and started[-1][1]['LIBRENMS_TOKEN'] == TOKEN
    st = G.secrets_status()
    assert {k['key'] for k in st['known'] if k['set']} >= {'LIBRENMS_URL', 'LIBRENMS_TOKEN'}


def test_launcher_does_not_start_zabbix_server_for_librenms_only(tmp_path, monkeypatch):
    import yaml
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    (tmp_path / 'nirvana.yaml').write_text(yaml.safe_dump({'devices': [{'id': 'r1'}], 'sources': {
        'librenms': {'url': 'http://l', 'token': '${LIBRENMS_TOKEN}'}}}), encoding='utf-8')
    called = []
    monkeypatch.setattr(SN, 'start_zabbix', lambda: called.append('zabbix'))
    monkeypatch.setattr(SN, 'launch', lambda c, port, name, env: object())
    got = SN.prepare_and_launch('zabbix', {}, tools=False)
    assert got and got[0][2] == 'nirvana-zabbix' and called == []


# ── アドオンモード: IP を入れずに Zabbix・LibreNMS から装置を取り込む ──
from cvs import installer as INST  # noqa: E402


def test_infer_links_ignores_duplicate_ips():
    devs = {'a': {'interfaces': [{'name': 'Gi0/0/1', 'ip': '10.0.0.1'}]},
            'b': {'interfaces': [{'name': 'Gi0/0/1', 'ip': '10.0.0.1'}]}}
    assert INST.infer_links(devs) == []                       # 同じ IP は重複で、向かい合うリンクではない


def test_librenms_inventory_builds_devices_ips_and_type(lnms):
    lnms.devices[0].update(os='iosxe', hardware='WS-C3650-24TS')
    inv = INST.librenms_inventory(S.LibreNMS(lnms.url, TOKEN))
    assert inv['10.9.0.1']['type'] == 'catalyst' and inv['10.9.0.1']['hostname'] == 'r1'
    assert inv['10.9.0.1']['ifs']['gi0/0/0'] == {'name': 'Gi0/0/0', 'ip': '10.9.12.1', 'prefix': 30}
    assert inv['other']['ifs'] == {}


def test_addon_inventory_merges_zabbix_and_librenms_and_starts_without_ip(tmp_path, monkeypatch, lnms, zbx):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    zbx.hosts = [{'hostid': '1', 'host': 'R1', 'name': 'R1', 'interfaces': [{'ip': '10.9.0.1', 'type': '2', 'main': '1'}]},
                 {'hostid': '2', 'host': 'R2', 'name': 'R2', 'interfaces': [{'ip': '10.9.0.2', 'type': '2', 'main': '1'}]}]
    zbx.items = [{'hostid': h, 'itemid': h + '1', 'name': 'Interface Gi0/0/0(): Bits received', 'key_': 'k',
                  'value_type': '3', 'status': '0'} for h in ('1', '2')]
    lnms.devices = lnms.devices[:2]
    G.save_secrets({'ZABBIX_URL': zbx.url, 'ZABBIX_TOKEN': 'x', 'LIBRENMS_URL': lnms.url, 'LIBRENMS_TOKEN': TOKEN})
    cfg, notes = G.addon_inventory(probe=False)
    assert len(cfg['devices']) == 2                                  # 同じ管理 IP は 1 台にまとめる
    r1 = next(d for d in cfg['devices'] if d['mgmt_ip'] == '10.9.0.1')
    assert r1['librenms_host'] == '10.9.0.1' and any(i.get('ip') == '10.9.12.1' for i in r1['interfaces'])
    assert len(cfg['links']) == 1 and set(cfg['sources']) == {'zabbix', 'librenms'}
    assert cfg['sources']['librenms']['token'] == '${LIBRENMS_TOKEN}' and TOKEN not in json.dumps(cfg)
    assert any('装置 2 台・リンク 1 本' in n for n in notes)
    ok, log = G.addon_preview()
    assert ok and 'リンク: ' in log
    # IP を空のまま「開始」(アドオン)→ 取り込んだ装置で起動する
    started = []
    monkeypatch.setattr(G, 'addon_inventory', lambda: (cfg, notes))
    monkeypatch.setattr(G, 'launch_mode', lambda mode, env=None, **k: (started.append(mode), (True, 'ok'))[1])
    r = G.do_up({'target': '', 'mode': 'zabbix'})
    assert r['ok'] and started == ['zabbix'] and '取り込み:' in r['log']
    written = (tmp_path / 'nirvana.yaml').read_text(encoding='utf-8')
    assert 'librenms_host' in written and 'sw1' not in written
    with pytest.raises(ValueError):
        G.parse_form({'target': '', 'mode': 'native', 'password': 'x'})   # ネイティブは IP が要る


def test_addon_preview_without_tokens(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    ok, log = G.addon_preview()
    assert not ok and 'ZABBIX_TOKEN' in log


# ── 検証用の LibreNMS をボタンで立てる(設定画面 版 22)──
def test_lab_script_copies_compose_and_passes_ips_and_community_safely():
    sc = G.librenms_lab_script('up', ['10.0.0.1', '10.0.0.2'], "co'm").decode()
    assert '\r' not in sc and 'mkdir -p ~/nirvana-librenms' in sc
    assert 'base64 -d > docker-compose.yml' in sc and 'base64 -d > up.sh' in sc
    assert "LIBRENMS_SNMP_COMMUNITY='co'\\''m'" in sc
    assert "LIBRENMS_NO_DEFAULT_DEVICES=1" in sc and "./up.sh '10.0.0.1' '10.0.0.2'" in sc
    assert 'NOT_CREATED' in G.librenms_lab_script('down').decode()


def test_lab_up_saves_url_and_token_without_showing_token(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    monkeypatch.setattr(G, '_port_is_other_than_librenms', lambda port=8000: False)
    monkeypatch.setattr(SN, 'ensure_docker', lambda: True)
    calls = []

    def run(script, timeout):
        s = script.decode()
        calls.append(s)
        if 'up.sh' in s:
            return 0, '登録: 10.0.0.1\n\n画面: http://127.0.0.1:8000(admin / .admin_password)\n起動例: ...'
        return 0, 'TOKEN=secret-token-123\nADMIN=adminpw'
    ok, log = G.librenms_lab('up', '10.0.0.1, 10.0.0.2', 'netlab-ro', run=run)
    assert ok and 'secret-token-123' not in log and '起動例' not in log
    assert 'admin のパスワード: adminpw' in log
    sec = G.load_secrets()
    assert sec['LIBRENMS_URL'] == 'http://127.0.0.1:8000' and sec['LIBRENMS_TOKEN'] == 'secret-token-123'
    # 消すと、検証用の URL・トークンも外す
    ok, log = G.librenms_lab('destroy', run=lambda s, t: (0, 'removed'))
    assert ok and 'LIBRENMS_TOKEN' not in G.load_secrets()


def test_lab_rejects_bad_ip_other_service_on_port_and_not_created(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    assert G.librenms_lab('up', '10.0.0.1; rm -rf /')[0] is False
    monkeypatch.setattr(G, '_port_is_other_than_librenms', lambda port=8000: True)
    ok, log = G.librenms_lab('up', '10.0.0.1')
    assert not ok and 'LibreNMS ではないもの' in log
    ok, log = G.librenms_lab('down', run=lambda s, t: (9, 'NOT_CREATED'))
    assert not ok and 'まだ作っていません' in log
    # 稼働状況の行
    assert any(r[0] == 'librenms' for r in G.SERVICES)


def test_lab_buttons_on_page():
    h = G.page(G.load_defaults())
    for s in ('labup', 'labdel', 'lab_ips', 'lab_comm', '/api/librenms_lab', '/api/librenms_lab_result'):
        assert s in h


def test_up_sh_treats_install_redirect_as_running_and_skips_default_devices():
    s = open(os.path.join(ROOT, 'iac', 'librenms-lab', 'up.sh'), encoding='utf-8').read()
    assert '*/install' in s and 'LIBRENMS_NO_DEFAULT_DEVICES' in s and 'LIBRENMS_DIR' in s


# ── 版 23: 段階の表示・docker が無いとき・ディスクの空き ──
def _lab_env(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    monkeypatch.setattr(G, '_port_is_other_than_librenms', lambda port=8000: False)
    monkeypatch.setattr(SN, 'ensure_docker', lambda: True)


def test_lab_without_docker_offers_install_button(tmp_path, monkeypatch):
    _lab_env(tmp_path, monkeypatch)
    for marker, word in (('PRE NO_DOCKER', 'docker が入っていません'),
                         ('PRE NO_COMPOSE', 'docker compose')):
        ok, log, acts = G.lab_action('up', '10.0.0.1', run=lambda s, t, m=marker: (0, m))
        assert not ok and word in log and acts == ['install_docker'] and '「docker を入れる」' in log
    sc = G.librenms_lab_script('install_docker').decode()
    assert 'apt-get install -y -q docker.io docker-compose-v2' in sc and 'STAGE 1/3' in sc
    ok, log, _ = G.lab_action('install_docker', run=lambda s, t: (0, 'Docker version 27'))
    assert ok and 'もう一度「検証用の LibreNMS を立てる」' in log
    ok, log, _ = G.lab_action('install_docker', run=lambda s, t: (1, 'sudo: a password is required'))
    assert not ok and 'sudo apt install docker.io' in log


def test_lab_checks_disk_before_pulling_and_offers_prune(tmp_path, monkeypatch):
    _lab_env(tmp_path, monkeypatch)
    calls = []

    def run(script, timeout, avail='1200000', missing='1'):
        s = script.decode()
        calls.append(s)
        if 'PRE OK' in s:
            return 0, 'PRE OK'
        if 'DISK' in s:
            return 0, f'DISK {avail} {missing} /var/lib/docker'
        return 0, ''
    ok, log, acts = G.lab_action('up', '10.0.0.1', run=run)
    assert not ok and acts == ['prune'] and '1.2 GB' in log and '3.0 GB' in log
    assert not any('up.sh' in c for c in calls)            # 取りに行く前に止める
    # イメージがあれば 0.7GB で足りる
    calls.clear()
    ok, log, acts = G.lab_action('up', '10.0.0.1', run=lambda s, t: run(s, t, missing='0'))
    assert any('./up.sh' in c for c in calls)
    # 片付けは dangling とキャッシュだけ(ボリュームは消さない)
    sc = G.librenms_lab_script('prune').decode()
    assert 'docker image prune -f' in sc and 'builder prune -f' in sc and 'volume' not in sc and ' -a' not in sc
    ok, log, _ = G.lab_action('prune', run=lambda s, t: (0, 'FREED 1000000 2500000'))
    assert ok and '1.5 GB' in log and '2.5 GB' in log


def test_lab_translates_docker_errors():
    e = G.explain_docker_error
    assert '空きが足りなく' in e('write /var/lib/docker/x: no space left on device')
    assert '上限' in e('toomanyrequests: You have reached your pull rate limit')
    assert '止まっています' in e('Cannot connect to the Docker daemon at unix:///var/run/docker.sock')
    assert '権限' in e('permission denied while trying to connect to the docker API at unix:///var/run/docker.sock')
    assert 'インターネット' in e('dial tcp: lookup registry-1.docker.io: i/o timeout')
    assert e('all good') == ''


def test_lab_up_failure_shows_hint_and_prune_on_no_space(tmp_path, monkeypatch):
    _lab_env(tmp_path, monkeypatch)

    def run(script, timeout):
        s = script.decode()
        if 'PRE OK' in s:
            return 0, 'PRE OK'
        if 'DISK' in s:
            return 0, 'DISK 9000000 1 /var/lib/docker'
        return 1, 'STAGE 1/5 x\nfailed to register layer: no space left on device'
    ok, log, acts = G.lab_action('up', '10.0.0.1', run=run)
    assert not ok and acts == ['prune'] and '空きが足りなく' in log


def test_lab_job_tracks_stage_and_tail(tmp_path, monkeypatch):
    _lab_env(tmp_path, monkeypatch)

    def fake(action, ips, community, on_line=None, run=None, lab='librenms'):
        for line in ('PRE OK', 'DISK 1 0 /', 'STAGE 1/5 イメージを取ってきます', 'pulling mariadb', 'STAGE 3/5 起動を待っています', 'waiting'):
            on_line(line)
        seen.append((G._lnms_job['stage'], list(G._lnms_job['tail'])))
        return True, 'done', []
    seen = []
    monkeypatch.setattr(G, 'lab_action', fake)
    G._lnms_job.update(running=False)
    assert G.start_librenms_lab({'action': 'up', 'ips': '10.0.0.1'})['started']
    for _ in range(100):
        if not G._lnms_job['running']:
            break
        time.sleep(0.02)
    assert seen == [('3/5 起動を待っています', ['pulling mariadb', 'waiting'])]
    assert G._lnms_job['result'] == {'ok': True, 'log': 'done', 'actions': []}
    assert G.start_librenms_lab({'action': 'rm -rf'})['started'] is False


def test_lab_runner_streams_lines_and_page_has_action_row():
    if os.name == 'nt':
        pytest.skip('bash が要る')
    got = []
    code, out = G._run_bash_stdin(b'echo "STAGE 1/2 a"\necho b\nexit 3\n', 30, got.append)
    assert code == 3 and got == ['STAGE 1/2 a', 'b'] and out == 'STAGE 1/2 a\nb'
    code, out = G._run_bash_stdin(b'sleep 5\n', 1)
    assert code == 124 and '終わりませんでした' in out
    h = G.page(G.load_defaults())
    assert 'id="pact"' in h and 'labButtons' in h and 'docker を入れる' in h and "j.stage" in h
    up = open(os.path.join(ROOT, 'iac', 'librenms-lab', 'up.sh'), encoding='utf-8').read()
    assert all(f'STAGE {i}/5' in up for i in range(1, 6))


# ── 版 24: AI(ローカル)に次の手を聞く ──
def test_panel_ai_masks_secrets_and_limits_buttons():
    from cvs import panel_ai as P
    sent = {}

    def ask(system, user):
        sent['system'], sent['user'] = system, user
        return {'cause': 'docker が無い', 'steps': ['「docker を入れる」を押す', 'write erase で初期化する', '終わったらもう一度立てる'],
                'button': 'install_docker', 'confidence': 'high'}
    log = 'snmp-server community s3cretComm RO\ntoken=' + 'A' * 40 + '\nPRE NO_DOCKER'
    r = P.ask_next_step(log, {'tab': 'conn'}, env={}, hint='docker が入っていません', ask=ask)
    assert r['ok'] and r['button'] == 'install_docker' and r['dropped'] == 1
    assert 's3cretComm' not in sent['user'] and 'A' * 40 not in sent['user'] and 'install_docker=' in sent['system']
    assert all('write erase' not in s for s in r['steps'])
    out = P.render(r)
    assert '確からしさ: 高' in out and '「docker を入れる」' in out and '何も自動では実行しません' in out
    # 一覧に無いボタンは捨てる
    r = P.ask_next_step('x failed', env={}, ask=lambda s, u: {'cause': 'c', 'steps': [], 'button': 'rm_rf', 'confidence': 'x'})
    assert r['button'] == '' and r['confidence'] == 'low'


def test_panel_ai_without_ollama_explains_setup_and_keeps_rule_hint():
    from cvs import panel_ai as P
    r = P.ask_next_step('no space left on device', env={'OLLAMA_URL': 'http://127.0.0.1:9'}, hint='空きが足りない')
    assert not r['ok'] and 'Ollama' in r['note'] and 'ollama pull' in r['note'] and '空きが足りない' in r['note']
    r = P.ask_next_step('x', env={}, models=[], hint='')
    assert not r['ok'] and 'モデルが 1 つも入っていません' in r['note']
    # モデル未指定なら入っているものの先頭
    assert P.ollama_target({'OLLAMA_URL': 'http://h:1/', 'OLLAMA_MODEL': 'm'}) == ('http://h:1', 'm')


def test_ai_help_endpoint_uses_context_without_secret_values(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    G.save_secrets({'LIBRENMS_TOKEN': 'tok-should-not-leak', 'OLLAMA_MODEL': 'qwen2.5:7b'})
    monkeypatch.setattr(G, 'services', lambda: [{'name': 'librenms', 'up': False}])
    seen = {}

    def ask(system, user):
        seen['user'] = user
        return {'cause': 'c', 'steps': ['s'], 'button': 'lab_open', 'confidence': 'medium'}
    r = G.ai_help('うまくいきませんでした\nno space left on device', 'conn', ask=ask)
    assert r['ok'] and r['button'] == 'lab_open' and r['label'] == '検証用 LibreNMS の欄を開く'
    assert 'tok-should-not-leak' not in seen['user'] and 'LIBRENMS_TOKEN' in seen['user']
    assert '空きが足りなく' in seen['user']           # ルールの見立ても渡す
    assert G.start_ai_help({'log': ' '})['started'] is False
    h = G.page(G.load_defaults())
    for s in ('AI(ローカル)に次の手を聞く', '/api/ai_help', 'aiAction', 'OLLAMA_URL'):
        assert s in h


# ── 版 25: AI の準備・マニュアルを渡す・答えの試験 ──
def test_panel_ai_passes_relevant_manual_sections():
    from cvs import panel_ai as P
    ref = P.manual_snippets('うまくいきませんでした\nこの PC に docker が入っていません。検証用の LibreNMS')
    assert ref.startswith('【11. 困ったとき】') and 'LibreNMS' in ref and len(ref) < 3000
    assert 'AI(ローカル)に次の手を聞く(版' not in ref        # 自分自身の説明は渡さない
    seen = {}
    P.ask_next_step('docker が入っていません', env={}, models=['m'],
                    ask=lambda s, u: seen.setdefault('u', u) and {'cause': 'c', 'steps': [], 'button': '', 'confidence': 'low'})
    assert '操作マニュアルの関係しそうなところ' in seen['u']
    assert P.manual_snippets('x', path='/nonexistent.md') == ''


def test_panel_ai_prepare_checks_pulls_and_tries_once():
    from cvs import panel_ai as P
    stages = []
    ans = lambda s, u: {'cause': 'docker が無い', 'steps': ['押す'], 'button': 'install_docker', 'confidence': 'high'}  # noqa: E731
    # Ollama が無い
    ok, log, _ = P.prepare({'OLLAMA_URL': 'http://127.0.0.1:9'}, stages.append)
    assert not ok and 'ollama.com/download' in log
    # モデルが無ければ取ってくる(進み具合を段階に出す)
    pulled = []

    def pull(base, model, prog):
        pulled.append(model)
        prog('pulling abc', 2_000_000_000, 4_000_000_000)
        return True
    ok, log, model = P.prepare({}, stages.append, ask=ans, pull=pull, models=[], version=lambda: '0.5.7')
    assert ok and pulled == [P.DEFAULT_MODEL] and model == P.DEFAULT_MODEL and '取ってきました' in log
    assert any('50%' in s for s in stages) and stages[-1].startswith('3/3')
    # 入っていれば取らない、取得失敗は理由を出す
    pulled.clear()
    ok, _, _ = P.prepare({'OLLAMA_MODEL': 'm:7b'}, ask=ans, pull=pull, models=['m:7b'], version=lambda: '1')
    assert ok and pulled == []
    ok, log, _ = P.prepare({}, ask=ans, pull=lambda *a: (_ for _ in ()).throw(RuntimeError('disk full')),
                           models=[], version=lambda: '1')
    assert not ok and 'disk full' in log and 'ディスクの空き' in log


def test_panel_ai_eval_scores_buttons():
    from cvs import panel_ai as P

    def ask(system, user):
        out = user.split('結果の欄に出た出力:')[-1]
        b = 'install_docker' if 'docker が入って' in out else 'prune' if 'no space' in out else 'goto_svc'
        return {'cause': 'c', 'steps': ['s'], 'button': b, 'confidence': 'medium'}
    good, n, log = P.run_eval({}, ask=ask, models=['m'])
    assert n == len(P.EVAL_CASES) and 3 <= good < n
    assert '○ docker が無い' in log and '△ Zabbix のトークン違い' in log and '← 期待' in log


def test_setup_gui_ai_prepare_saves_model_and_page_has_buttons(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    from cvs import panel_ai as P
    monkeypatch.setattr(P, 'prepare', lambda env, on_stage=None, **kw: (True, '準備ができました', 'qwen2.5:7b'))
    r = G.ai_prepare()
    assert r['ok'] and G.load_secrets()['OLLAMA_MODEL'] == 'qwen2.5:7b' and 'OLLAMA_MODEL に保存' in r['log']
    assert G.start_ai_help({'action': 'rm'})['started'] is False
    h = G.page(G.load_defaults())
    for s in ('aiprep', 'aieval', 'AI(ローカル)の準備', 'AI の答えを試す', 'waitAi'):
        assert s in h


# ── 版 26: 点検と注意の帯 ──
def _ck_env(tmp_path, monkeypatch, *, windows=True, wsl_running=False, mode='native', ports=(), docker='ok',
            health=None, secrets=None):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    if secrets:
        G.save_secrets(secrets)
    monkeypatch.setattr(G, 'on_windows', lambda: windows)
    monkeypatch.setattr(G, 'wsl_info', lambda run=None: {'installed': True, 'distro': 'Ubuntu', 'running': wsl_running,
                                                          'version': 2, 'distros': []})
    monkeypatch.setattr(G, 'saved_mode', lambda: mode)
    monkeypatch.setattr(G, 'port_open', lambda port, host='127.0.0.1': port in ports)
    monkeypatch.setattr(G, '_docker_state', lambda: docker)
    monkeypatch.setattr(G, '_nirvana_health', lambda port, timeout=5: health)
    monkeypatch.setattr(G, '_http_reach', lambda url, timeout=4: True)
    from cvs import panel_ai
    monkeypatch.setattr(panel_ai, 'get_models', lambda base, timeout=4: (_ for _ in ()).throw(OSError('no')))


def test_checkup_wsl_stopped_points_to_wsl_start_and_skips_dependents(tmp_path, monkeypatch):
    _ck_env(tmp_path, monkeypatch, wsl_running=False, mode='native')
    items = {i['id']: i for i in G.checkup()}
    assert items['wsl']['state'] == 'ng' and items['wsl']['action'] == 'wsl_start'
    assert items['gnmic']['state'] == 'skip' and 'WSL が止まっている' in items['gnmic']['detail']
    assert items['nirvana']['state'] == 'warn'                # まだ開始していないだけかもしれない
    assert items['ollama']['state'] == 'skip' and items['ollama']['action'] == 'aiprep'
    text = G.checkup_text(list(items.values()))
    assert text.startswith('点検: 対処が要るものが') and '× WSL' in text
    # 注意の帯にも出る(WSL を起こさない wsl -l -v の結果だけで)
    st = {'mode': 'native', 'services': [{'name': 'wsl', 'up': False, 'installed': True}]}
    al = G.quick_alerts(st)
    assert al and al[0]['action'] == 'wsl_start'
    # AI に渡す画面の様子にも点検の結果が入る
    monkeypatch.setattr(G, 'services', lambda: [])
    assert any(c.startswith('WSL=ng') for c in G.ai_help_context()['checkup'])


def test_checkup_docker_and_nirvana_problems(tmp_path, monkeypatch):
    sec = {'ZABBIX_TOKEN': 'x', 'ZABBIX_URL': 'http://127.0.0.1:8080/api_jsonrpc.php'}
    _ck_env(tmp_path, monkeypatch, wsl_running=True, mode='zabbix', ports=(G.NIRVANA_ZBX_PORT,), docker='stopped',
            health={'addons_down': ['zabbix'], 'sources': {'metrics': 'none'}, 'errors': {'zabbix': 'x'}}, secrets=sec)
    items = {i['id']: i for i in G.checkup()}
    assert items['docker']['state'] == 'ng' and items['docker']['action'] == 'docker_start'
    assert items['zabbix']['action'] == 'svc:zabbix:start'
    z = items['nirvana-zabbix']
    assert z['state'] == 'ng' and 'つながらないアドオン: zabbix' in z['detail'] and z['action'] == 'goto_conn'
    assert 'gnmic' not in items                              # アドオンだけなら gnmic は確かめない
    # docker が入っていなければ入れるボタン
    monkeypatch.setattr(G, '_docker_state', lambda: 'none')
    assert {i['id']: i for i in G.checkup()}['docker']['action'] == 'install_docker'


def test_checkup_launched_but_stopped_and_actions(tmp_path, monkeypatch):
    _ck_env(tmp_path, monkeypatch, windows=False, mode='native', ports=(9804, 9090))
    (tmp_path / 'nirvana.pid').write_text('99999')
    items = {i['id']: i for i in G.checkup()}
    assert 'wsl' not in items and items['gnmic']['state'] == 'ok'
    assert items['nirvana']['state'] == 'ng' and '起動したはずが止まっています' in items['nirvana']['detail']
    al = G.quick_alerts({'mode': 'native', 'services': [], 'nirvana': False})
    assert any('ニルヴァーナ(ネイティブ)が止まっています' in a['text'] for a in al)
    calls = []
    monkeypatch.setattr(G, 'service_action', lambda n, a: calls.append((n, a)) or (True, 'ok'))
    assert G.checkup_action('svc:gnmic:restart') == (True, 'ok') and calls == [('gnmic', 'restart')]
    assert G.checkup_action('rm -rf')[0] is False
    h = G.page(G.load_defaults())
    for s in ('id="chk"', 'id="alerts"', '/api/checkup', 'runCheckup', 'drawAlerts'):
        assert s in h


# ── 版 27: 検証用の Zabbix もボタンで立てる(iac/zabbix-lab)──
def test_zabbix_lab_files_and_script():
    root = Path(__file__).resolve().parent.parent / 'iac' / 'zabbix-lab'
    compose = (root / 'docker-compose.yml').read_text(encoding='utf-8')
    up = (root / 'up.sh').read_text(encoding='utf-8')
    assert 'network_mode: host' in compose and 'alpine-7.0' in compose and '"5433"' in compose
    # 自分で入れた Zabbix の Admin のパスワードを変えないよう、トークンは nirvana-ro(読み取りだけ)に作る
    assert "'permission': 2" in up and 'nirvana-ro' in up and '.nirvana_token' in up and 'task.create' in up
    assert G.lab_images('zabbix') == ('docker.io/library/postgres:16-alpine',
                                      'docker.io/zabbix/zabbix-server-pgsql:alpine-7.0-latest',
                                      'docker.io/zabbix/zabbix-web-nginx-pgsql:alpine-7.0-latest')
    sc = G.librenms_lab_script('up', ['10.0.0.1'], 'c', lab='zabbix').decode()
    assert 'mkdir -p ~/nirvana-zabbix' in sc and 'ZABBIX_NO_DEFAULT_DEVICES=1' in sc
    assert "ZABBIX_SNMP_COMMUNITY='c'" in sc and "./up.sh '10.0.0.1'" in sc
    assert '~/nirvana-zabbix/.nirvana_token' in G.librenms_lab_script('precheck', lab='zabbix').decode()
    assert 'logs --tail 30 server' in G.librenms_lab_script('log', lab='zabbix').decode()
    # 稼働状況の Zabbix の行は ~/zabbix が無ければ検証用の ~/nirvana-zabbix を使う
    assert '~/zabbix ~/nirvana-zabbix' in SN.ZBX_CD


def test_zabbix_lab_up_saves_keys_and_refuses_own_zabbix(tmp_path, monkeypatch):
    _lab_env(tmp_path, monkeypatch)
    monkeypatch.setattr(G, '_port_is_other_than', lambda lab, port=None: False)
    # 8080 で自分の Zabbix が動いている(検証用ではない)→ 立てない
    monkeypatch.setattr(G, 'port_open', lambda port, *a, **k: True)
    ok, log, _ = G.lab_action('up', '10.0.0.1', lab='zabbix', run=lambda s, t: (0, 'PRE OK'))
    assert not ok and 'すでに動いています' in log and 'ZABBIX_TOKEN' not in G.load_secrets()

    def run(script, timeout):
        s = script.decode()
        if 'PRE OK' in s:
            return 0, 'LAB EXISTS\nPRE OK'
        if 'DISK' in s:
            return 0, 'DISK 9000000 0 /'
        if 'up.sh' in s:
            return 0, '登録しています: 10.0.0.1\nホスト名: 10.0.0.1 → CR1\n\n画面: http://127.0.0.1:8080/'
        return 0, 'TOKEN=zbx-secret-456\nADMIN=pw'
    ok, log, _ = G.lab_action('up', '10.0.0.1', lab='zabbix', run=run)
    assert ok and 'zbx-secret-456' not in log and '検証用の Zabbix ができました' in log and 'Admin のパスワード' in log
    sec = G.load_secrets()
    assert sec['ZABBIX_URL'] == 'http://127.0.0.1:8080/api_jsonrpc.php' and sec['ZABBIX_TOKEN'] == 'zbx-secret-456'
    ok, log, _ = G.lab_action('destroy', lab='zabbix', run=lambda s, t: (0, 'removed'))
    assert ok and 'ZABBIX_TOKEN' not in G.load_secrets()
    assert G.start_librenms_lab({'action': 'up', 'lab': 'nope'})['started'] is False


def test_zabbix_lab_button_on_page():
    h = G.page(G.load_defaults())
    for s in ("lab:'zabbix'", "sfx:'_z'", 'id="lab_ips${x}"', 'data-lab="${k}"', "zabbix:{name:'Zabbix'",
              "body={action,lab:kind}"):
        assert s in h
