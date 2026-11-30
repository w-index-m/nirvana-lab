"""ヴァルハラ(Prometheus)の拡張: 能動監視(blackbox_exporter)と BGP の隣接(BGP4-MIB)

1. エミュレータが BGP4-MIB(bgpLocalAs・bgpPeerTable)を SNMP で返す
2. snmp_exporter のモジュールに BGP4-MIB、警報に BGP 断・フラップ(iac と gnmi-quickstart.sh で同じ)
3. iac/nirvana-monitoring: blackbox_exporter(:9118)・probes の宛先・能動監視の警報(active_rules.yml)
4. ラボ用の DNS・HTTP サーバー(lab/probe_targets.py)
5. ニルヴァーナ単体版: ヴァルハラから能動監視と BGP を読み、状態ボードの「能動監視」・「警」・「情」にする
6. gnmi-quickstart.sh: 装置への ping は既定で、--probe-dns / --probe-url で DNS・Web も

本物の blackbox_exporter 0.25・snmp_exporter 0.28・Prometheus 2.54 とエミュレータで deploy.sh check を流して確かめた
(docs/valhalla-active-monitoring.md)。ここではネットワークに出ずに組み立てと読み方を固定する。
"""
import os
import re
import subprocess
import sys

import pytest
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'cyber-view-standalone'))
from cvs import config as sa_config  # noqa: E402
from cvs import sources as S  # noqa: E402
from cvs.collector import Collector  # noqa: E402
from cvs.valhalla_views import AlertImporter  # noqa: E402

NVM = os.path.join(ROOT, 'iac', 'nirvana-monitoring')
CTM = os.path.join(ROOT, 'iac', 'cisco-traffic-monitoring')
QS = os.path.join(ROOT, 'cyber-view-standalone', 'gnmi-quickstart.sh')


def _y(*p):
    with open(os.path.join(*p), encoding='utf-8') as f:
        return yaml.safe_load(f)


# ── 1. エミュレータの BGP4-MIB ─────────────────────────────
def test_emulator_serves_bgp4_mib():
    from engine.protocols import BgpSession, bgp_engine, snmp_agent
    dev = 'bgpmib-r1'
    n = bgp_engine._node(dev)
    n['enabled'], n['local_as'] = True, 65001
    n['sessions'] = {
        'bgpmib-r2': BgpSession('bgpmib-r2', 'R2', 65002, state='Established', uptime=1.0,
                                neighbor_ip='10.77.12.2', established_count=3),
        'bgpmib-r3': BgpSession('bgpmib-r3', 'R3', 65003, state='Active', neighbor_ip='10.77.13.3'),
    }
    snmp_agent.devices[dev] = {'type': 'cisco'}
    try:
        mib = {o: (t, v) for o, t, v in snmp_agent._build_mib(dev) if o.startswith('1.3.6.1.2.1.15.')}
    finally:
        bgp_engine.nodes.pop(dev, None)
        snmp_agent.devices.pop(dev, None)
    assert mib['1.3.6.1.2.1.15.2.0'] == ('INTEGER', '65001')                 # bgpLocalAs
    po = '1.3.6.1.2.1.15.3.1'
    assert mib[f'{po}.2.10.77.12.2'] == ('INTEGER', '6')                     # established
    assert mib[f'{po}.2.10.77.13.3'] == ('INTEGER', '3')                     # active
    assert mib[f'{po}.9.10.77.12.2'] == ('INTEGER', '65002')                 # bgpPeerRemoteAs
    assert mib[f'{po}.15.10.77.12.2'] == ('Counter32', '3')                  # 張り直しの回数
    assert mib[f'{po}.7.10.77.13.3'] == ('IpAddress', '10.77.13.3')


def test_established_count_goes_up_when_session_establishes():
    from engine.protocols import BgpSession
    s = BgpSession('x', 'X', 1)
    assert s.established_count == 0
    src = open(os.path.join(ROOT, 'engine', 'protocols.py'), encoding='utf-8').read()
    assert "session.state = 'Established'\n        session.uptime = time.time()\n        session.established_count += 1" in src


# ── 2. snmp_exporter と BGP の警報 ─────────────────────────
def test_snmp_module_walks_bgp4_mib_and_quickstart_copy_matches():
    mod = _y(CTM, 'snmp_exporter', 'snmp.yml')['modules']['cisco_if']
    names = {m['name'] for m in mod['metrics']}
    assert {'bgpLocalAs', 'bgpPeerState', 'bgpPeerFsmEstablishedTransitions', 'bgpPeerFsmEstablishedTime'} <= names
    peer = next(m for m in mod['metrics'] if m['name'] == 'bgpPeerState')
    assert peer['indexes'] == [{'labelname': 'bgpPeerRemoteAddr', 'type': 'InetAddressIPv4'}]
    assert peer['lookups'][0]['labelname'] == 'bgpPeerRemoteAs'
    qs = open(QS, encoding='utf-8').read()
    block = re.search(r"<<'SNMPMOD'\n(.*?)\nSNMPMOD", qs, re.S).group(1)
    assert yaml.safe_load(block)['modules'] == _y(CTM, 'snmp_exporter', 'snmp.yml')['modules']


def test_bgp_alert_rules():
    rules = {r.get('alert'): r for g in _y(CTM, 'prometheus', 'alert_rules.yml')['groups'] for r in g['rules']}
    assert rules['CiscoBgpPeerDown']['expr'] == 'bgpPeerState != 6'
    assert 'bgpPeerFsmEstablishedTransitions' in rules['CiscoBgpPeerFlapping']['expr']
    assert rules['CiscoBgpPeerDown']['labels']['severity'] == 'critical'


# ── 3. iac/nirvana-monitoring の blackbox ───────────────────
def test_compose_runs_blackbox_and_valhalla_reads_probes():
    comp = _y(NVM, 'docker-compose.yml')
    bb = comp['services']['blackbox-exporter']
    assert bb['image'].startswith('prom/blackbox-exporter:') and 'NET_RAW' in bb['cap_add']
    assert '--web.listen-address=:9118' in bb['command']
    vols = comp['services']['valhalla']['volumes']
    assert './prometheus/probes:/etc/prometheus/probes:ro' in vols
    assert './prometheus/active_rules.yml:/etc/prometheus/active_rules.yml:ro' in vols
    prom = _y(NVM, 'prometheus', 'prometheus.yml')
    assert '/etc/prometheus/active_rules.yml' in prom['rule_files']
    job = next(j for j in prom['scrape_configs'] if j['job_name'] == 'blackbox')
    assert job['metrics_path'] == '/probe'
    assert job['file_sd_configs'][0]['files'] == ['/etc/prometheus/probes/*.yml']
    rel = job['relabel_configs']
    assert rel[0] == {'source_labels': ['module'], 'target_label': '__param_module'}
    assert rel[-1]['replacement'] == '127.0.0.1:9118'
    # SNMP の宛先(targets/*.yml)と能動監視の宛先(probes/*.yml)は別のフォルダ(混ざると SNMP を ping 宛先に投げる)
    snmp = next(j for j in prom['scrape_configs'] if j['job_name'] == 'cisco-snmp')
    assert snmp['file_sd_configs'][0]['files'] == ['/etc/prometheus/targets/*.yml']


def test_probe_targets_use_defined_modules_and_known_devices():
    modules = _y(NVM, 'blackbox', 'blackbox.yml')['modules']
    assert {'icmp', 'dns_lab', 'tls_expiry', 'tls_verify', 'http_2xx'} <= set(modules)
    assert modules['tls_expiry']['tcp']['tls_config']['insecure_skip_verify'] is True
    assert 'tls_config' not in modules['tls_verify']['tcp']          # こちらはきちんと検証する
    devs = {d['id'] for d in _y(NVM, 'nirvana', 'config.yaml')['devices']}
    groups = _y(NVM, 'prometheus', 'probes', 'lab.yml')
    assert {g['labels']['module'] for g in groups} == {'icmp', 'dns_lab', 'tls_expiry', 'tls_verify', 'http_2xx'}
    for g in groups:
        assert g['labels']['module'] in modules and g['labels']['probe_name']
        if 'device' in g['labels']:
            assert g['labels']['device'] in devs


def test_active_rules_use_blackbox_metrics_and_quickstart_copy_matches():
    with open(os.path.join(NVM, 'prometheus', 'active_rules.yml'), encoding='utf-8') as f:
        text = f.read()
    rules = yaml.safe_load(text)['groups'][0]['rules']
    alerts = {r['alert'] for r in rules if 'alert' in r}
    assert {'ValhallaProbeFailed', 'ValhallaDnsSlow', 'ValhallaHttpSlow', 'ValhallaCertExpiringSoon',
            'ValhallaCertExpired', 'ValhallaTlsVerifyFailed', 'ValhallaPingLoss', 'ValhallaPingJitter'} <= alerts
    used = set()
    for r in rules:
        used |= set(re.findall(r'(?<![:\w])(probe_[a-z_]+)', r['expr']))   # valhalla:probe_… は記録ルール
    # blackbox_exporter 0.25 が実際に出すメトリクス(本物で確認)
    assert used <= {'probe_success', 'probe_icmp_duration_seconds', 'probe_dns_duration_seconds',
                    'probe_http_duration_seconds', 'probe_http_status_code', 'probe_ssl_earliest_cert_expiry'}, used
    # DNS の遅延は DNS サーバーへの問い合わせ時間(probe_dns_lookup_time_seconds は宛先の名前を引く時間で別物)
    assert not any('probe_dns_lookup_time_seconds' in r['expr'] for r in rules)
    qs = open(QS, encoding='utf-8').read()
    block = re.search(r"<<'ACTIVERULES'\n(.*?)\nACTIVERULES", qs, re.S).group(1)
    assert block == text.rstrip('\n')


def test_deploy_check_covers_bgp_and_probes():
    sh = open(os.path.join(NVM, 'deploy.sh'), encoding='utf-8').read()
    for needle in ('bgpPeerState{job="cisco-snmp"}', 'リンク断で隣接が落ちたのを検知', '張り直して Established に戻った',
                   'probe_dns_duration_seconds', 'probe_http_status_code', 'tls_verify', 'lab/probe_targets.py'):
        assert needle in sh, needle
    lab = open(os.path.join(NVM, 'lab', 'provision_nirvana_lab.sh'), encoding='utf-8').read()
    assert 'neighbor 10.240.12.2 remote-as 65002' in lab and 'neighbor 10.240.12.1 remote-as 65001' in lab


# ── 4. ラボ用の DNS ─────────────────────────────────────
def _dns_query(name, tid=0x1234):
    q = b''.join(bytes([len(p)]) + p.encode() for p in name.split('.')) + b'\x00'
    return tid.to_bytes(2, 'big') + b'\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00' + q + b'\x00\x01\x00\x01'


def test_lab_dns_answers_fails_and_slows(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(NVM, 'lab'))
    import probe_targets as PT
    monkeypatch.setattr(PT, 'STATE', str(tmp_path / 'state.json'))
    out, wait = PT.dns_answer(_dns_query('www.nirvana.lab'))
    assert out[:2] == b'\x12\x34' and out[3] & 0x0f == 0 and out[7] == 1 and wait == 0
    assert out.endswith(bytes([10, 240, 1, 80]))
    out, _ = PT.dns_answer(_dns_query('fail.nirvana.lab'))
    assert out[3] & 0x0f == 2                                   # SERVFAIL
    out, _ = PT.dns_answer(_dns_query('www.example.com'))
    assert out[3] & 0x0f == 3                                   # NXDOMAIN
    (tmp_path / 'state.json').write_text('{"dns_slow": true}')
    _, wait = PT.dns_answer(_dns_query('www.nirvana.lab'))
    assert wait > 1


# ── 5. ニルヴァーナ単体版 ─────────────────────────────────
def _row(metric, value):
    return {'metric': metric, 'value': [0, str(value)]}


class FakeProm(S.Prometheus):
    def __init__(self):
        super().__init__('http://prom', job='cisco-snmp')
        self.probe_ok = {'http_2xx': 1, 'icmp': 1}
        self.bgp_state = 6

    def query(self, q):
        if q == 'probe_success{job="blackbox"}':
            return [_row({'instance': '10.9.0.1', 'module': 'icmp', 'probe_name': 'R1 ping', 'device': 'r1'},
                         self.probe_ok['icmp']),
                    _row({'instance': 'http://portal/', 'module': 'http_2xx', 'probe_name': 'ポータル'},
                         self.probe_ok['http_2xx']),
                    _row({'instance': 'portal:443', 'module': 'tls_expiry', 'probe_name': '証明書'}, 1),
                    _row({'instance': 'portal:443', 'module': 'tls_verify', 'probe_name': '証明書の検証'}, 0),
                    _row({'instance': '10.9.0.53', 'module': 'dns_lab', 'probe_name': 'DNS'}, 1)]
        if q.startswith('(probe_ssl_earliest_cert_expiry'):
            return [_row({'instance': 'portal:443', 'module': 'tls_expiry'}, 12.4)]
        if q.startswith('sum without (phase) (probe_http_duration_seconds'):
            return [_row({'instance': 'http://portal/', 'module': 'http_2xx'}, 0.05)]
        if q.startswith('probe_http_status_code'):
            return [_row({'instance': 'http://portal/', 'module': 'http_2xx'}, 200)]
        if q.startswith('sum without (phase) (probe_dns_duration_seconds'):
            return [_row({'instance': '10.9.0.53', 'module': 'dns_lab'}, 0.8)]
        if q.startswith('1 - avg_over_time(probe_success'):
            return [_row({'instance': '10.9.0.1', 'module': 'icmp'}, 0.0)]
        if q.startswith('probe_icmp_duration_seconds'):
            return [_row({'instance': '10.9.0.1', 'module': 'icmp'}, 0.0012)]
        if q == 'bgpPeerState{job="cisco-snmp"}':
            return [_row({'instance': '10.9.0.1', 'router': 'R1', 'bgpPeerRemoteAddr': '10.9.12.2',
                          'bgpPeerRemoteAs': '65002'}, self.bgp_state)]
        if q.startswith('increase(bgpPeerFsmEstablishedTransitions'):
            return [_row({'instance': '10.9.0.1', 'bgpPeerRemoteAddr': '10.9.12.2'}, 1)]
        return []


def test_prometheus_reads_probes_and_bgp():
    p = FakeProm()
    rows = {r['module']: r for r in p.probes()}
    assert rows['icmp']['rtt_ms'] == 1.2 and rows['icmp']['loss'] == 0 and rows['icmp']['device'] == 'r1'
    assert rows['tls_expiry']['cert_days'] == 12.4
    assert rows['http_2xx']['http_ms'] == 50 and rows['http_2xx']['http_code'] == 200
    assert rows['dns_lab']['dns_ms'] == 800
    assert rows['tls_verify']['success'] is False
    b = p.bgp_peers()
    assert b == [{'instance': '10.9.0.1', 'router': 'R1', 'peer': '10.9.12.2', 'remote_as': '65002', 'state': 6,
                  'established': True, 'flaps': 1}]


def test_prometheus_without_blackbox_gives_no_probes():
    class Empty(S.Prometheus):
        def query(self, q):
            return []
    p = Empty('http://prom')
    assert p.probes() == [] and p.bgp_peers() == []


def _collector():
    cfg = sa_config.validate({
        'devices': [
            {'id': 'r1', 'hostname': 'R1', 'type': 'cisco', 'mgmt_ip': '10.9.0.1',
             'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.9.12.1', 'prefix': 30}]},
            {'id': 'r2', 'hostname': 'R2', 'type': 'cisco', 'mgmt_ip': '10.9.0.2',
             'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.9.12.2', 'prefix': 30}]}],
        'links': [{'a': 'r1', 'a_if': 'GigabitEthernet0/0/0', 'b': 'r2', 'b_if': 'GigabitEthernet0/0/0'}],
        'sources': {'prometheus': {'url': 'http://prom', 'job': 'cisco-snmp'}}})
    col = Collector(cfg)
    col.prom = FakeProm()
    return col


def test_collector_health_has_active_category_and_bgp_in_network():
    col = _collector()
    col.poll_active(now=1000)
    col.snapshot = lambda w=60: {'links': [], 'unreachable': [], 'sources_used': ['prometheus'], 'now': 1000}
    h = col.health()
    cats = {c['key']: c for c in h['categories']}
    act = cats['active']
    assert act['label'] == '能動監視' and act['state'] == 'warn'
    assert '証明書の検証' in ' '.join(act['details']) and '残り 12 日' in ' '.join(act['details'])
    assert '名前解決 800ms' in ' '.join(act['details'])
    assert act['summary'].startswith('2/5 正常')
    assert cats['network']['bgp'] == {'peers': 1, 'down': 0, 'flapping': 0}
    col.prom.bgp_state = 1
    col.poll_active(now=1010)
    h = col.health()
    net = next(c for c in h['categories'] if c['key'] == 'network')
    assert net['state'] == 'crit' and 'BGP 断 1' in net['summary']


def test_collector_turns_changes_into_alert_and_info():
    col = _collector()
    col.poll_active(now=1000)                       # 最初は基準を覚えるだけ
    assert not [a for a in col.analytics.alerts if a['rule'] in ('probe_fail', 'bgp_down')]
    col.prom.probe_ok['http_2xx'] = 0
    col.prom.bgp_state = 3
    col.poll_active(now=1010)
    rules = {a['rule']: a for a in col.analytics.alerts}
    assert rules['probe_fail']['source'] == 'NET' and 'ポータル' in rules['probe_fail']['detail']
    assert rules['bgp_down']['src'] == 'r1' and rules['bgp_down']['dst'] == 'r2'
    col.prom.probe_ok['http_2xx'] = 1
    col.prom.bgp_state = 6
    col.poll_active(now=1020)
    kinds = {e['kind']: e for e in col.snmp.watch.events}
    assert 'bgp_up' in kinds and kinds['bgp_up']['dev'] == 'r1' and kinds['bgp_up']['code'] == 'BGP'
    assert 'probe_ok' in kinds
    # 証明書の検証の失敗は「警」にしない(状態ボードの「注」とヴァルハラの警報で見せる)
    assert not [a for a in col.analytics.alerts if '検証' in a['detail']]


def test_alert_importer_skips_what_nirvana_already_detects():
    class A:
        def __init__(self):
            self.fired = []

        def fire(self, rule, key, src, dst, detail, **kw):
            self.fired.append(kw['name'])
            return {'rule': rule}
    alerts = [{'name': 'ValhallaProbeFailed', 'labels': {'probe_name': 'x'}, 'annotations': {}, 'severity': 'critical'},
              {'name': 'ValhallaCertExpiringSoon', 'labels': {}, 'annotations': {}, 'severity': 'warning'},
              {'name': 'CiscoBgpPeerDown', 'labels': {'router': 'R1', 'bgpPeerRemoteAddr': '10.9.12.2'},
               'annotations': {}, 'severity': 'critical'}]
    a = A()
    AlertImporter().run(alerts, a, lambda *k: None, skip={'ValhallaProbeFailed', 'CiscoBgpPeerDown'})
    assert a.fired == ['ヴァルハラ: ValhallaCertExpiringSoon']


def test_screen_knows_the_new_marks():
    html = open(os.path.join(ROOT, 'static', 'cyber_view.html'), encoding='utf-8').read()
    for needle in ("active: 'PRB'", "probe_fail: 'PROBE'", "bgp_down: 'BGP'", "probe_ok: ['#3dff9a', 'INFO PROBE OK']",
                   "bgp_up: ['#3dff9a', 'INFO BGP UP']", "probe_fail: 'NET', bgp_down: 'NET'"):
        assert needle in html, needle
    with open(os.path.join(ROOT, 'cyber-view-standalone', 'web', 'cyber_view.html'), encoding='utf-8') as f:
        assert f.read() == html


# ── 6. gnmi-quickstart.sh ──────────────────────────────
def test_quickstart_adds_blackbox(tmp_path):
    r = subprocess.run(['bash', QS, 'config', '--target', '192.168.1.1,192.168.1.2', '--ports', 'Gi1/0/1',
                        '--user', 'admin', '--password', 'pw', '--probe-dns', '192.168.1.53=www.example.jp',
                        '--probe-url', 'https://portal.example.jp/login,http://intra/app', '--dir', str(tmp_path)],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    prom = yaml.safe_load((tmp_path / 'prometheus.yml').read_text())
    assert prom['rule_files'] == [str(tmp_path / 'active_rules.yml')]
    job = next(j for j in prom['scrape_configs'] if j['job_name'] == 'blackbox')
    got = [(g['targets'][0], g['labels']['module'], g['labels'].get('device')) for g in job['static_configs']]
    assert got == [('192.168.1.1', 'icmp', 'sw1'), ('192.168.1.2', 'icmp', 'sw2'), ('192.168.1.53', 'dns_1', None),
                   ('https://portal.example.jp/login', 'http_2xx', None), ('portal.example.jp:443', 'tls_expiry', None),
                   ('portal.example.jp:443', 'tls_verify', None), ('http://intra/app', 'http_2xx', None)]
    assert job['relabel_configs'][-1]['replacement'] == '127.0.0.1:9115'
    bb = yaml.safe_load((tmp_path / 'blackbox.yml').read_text())
    assert bb['modules']['dns_1']['dns']['query_name'] == 'www.example.jp'
    nvm = _y(NVM, 'blackbox', 'blackbox.yml')['modules']
    for m in ('icmp', 'tls_expiry', 'tls_verify', 'http_2xx'):
        assert bb['modules'][m] == nvm[m], m
    assert (tmp_path / 'active_rules.yml').read_text().rstrip('\n') == \
        open(os.path.join(NVM, 'prometheus', 'active_rules.yml'), encoding='utf-8').read().rstrip('\n')
    cfg = sa_config.load(str(tmp_path / 'nirvana.yaml'))
    assert cfg['sources']['prometheus']['probe_job'] == 'blackbox'
    r2 = subprocess.run(['bash', QS, 'config', '--target', '192.168.1.1', '--ports', 'Gi1/0/1', '--user', 'a',
                         '--password', 'p', '--no-probes', '--dir', str(tmp_path / 'np')],
                        capture_output=True, text=True, timeout=30)
    assert r2.returncode == 0, r2.stderr
    p2 = yaml.safe_load((tmp_path / 'np' / 'prometheus.yml').read_text())
    assert 'rule_files' not in p2 and [j['job_name'] for j in p2['scrape_configs']] == ['gnmic']
    assert not (tmp_path / 'np' / 'blackbox.yml').exists()


@pytest.mark.parametrize('m,ja', [('icmp', 'ping'), ('dns_lab', 'DNS'), ('dns_1', 'DNS'), ('tls_expiry', '証明書'),
                                  ('tls_verify', '証明書の検証'), ('http_2xx', 'HTTP')])
def test_module_names_in_japanese(m, ja):
    assert Collector.module_ja(m) == ja
