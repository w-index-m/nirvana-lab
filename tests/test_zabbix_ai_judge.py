"""Zabbix + AI 判断(単体版、ネットワーク・docker 非依存)

1. Zabbix の問題をまとめ、根本・優先度・根拠・時系列を付ける(cvs/zabbix_judge.py)
2. 問題の解決(problem.get から消えた)を「情」にし、未解決のあいだはネットワーク観点に数え続ける
3. 判断を Zabbix の問題にコメントとして書く(event.acknowledge、設定で有効にしたときだけ)
4. CPU・メモリ・IF の速度を Zabbix から読む
5. 設定画面の「Zabbix につながるか試す」
"""
import os
import sys
import time

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'cyber-view-standalone'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server as sa_server  # noqa: E402
import setup_gui as G  # noqa: E402
from cvs import config as sa_config  # noqa: E402
from cvs import zabbix_judge as ZJ  # noqa: E402
from cvs.collector import Collector  # noqa: E402
from test_nirvana_zabbix_addon import FakeZabbix, _snmp_if  # noqa: E402


class ProblemZabbix(FakeZabbix):
    def __init__(self):
        self.problems = []       # problem.get の行(hostid 付き)
        self.acks = []
        self.ack_error = None
        super().__init__()

    def handle(self, m, p):
        if m == 'problem.get':
            return [{k: v for k, v in x.items() if k != 'hostid'} for x in self.problems if x['hostid'] in p['hostids']]
        if m == 'event.acknowledge':
            if self.ack_error:
                raise RuntimeError(self.ack_error)
            self.acks.append(p)
            return {'eventids': p['eventids']}
        if m == 'apiinfo.version':
            return '7.0.32'
        if m == 'item.get' and p.get('countOutput'):
            return str(len([i for i in self.items if 'Bits received' in i['name']]))
        return super().handle(m, p)


@pytest.fixture
def zbx():
    f = ProblemZabbix()
    yield f
    f.srv.shutdown()


def _cfg(zbx, write_back=False, speed=None):
    ln = {'a': 'r1', 'a_if': 'GigabitEthernet0/0/0', 'b': 'r2', 'b_if': 'GigabitEthernet0/0/0'}
    if speed:
        ln['speed'] = speed
    return sa_config.validate({
        'devices': [
            {'id': 'r1', 'hostname': 'R1', 'type': 'cisco', 'mgmt_ip': '10.9.0.1',
             'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.9.12.1', 'prefix': 30}]},
            {'id': 'r2', 'hostname': 'R2', 'type': 'cisco', 'mgmt_ip': '10.9.0.2',
             'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.9.12.2', 'prefix': 30}]},
            {'id': 'r3', 'hostname': 'R3', 'type': 'cisco', 'mgmt_ip': '10.9.0.3',
             'interfaces': [{'name': 'GigabitEthernet0/0/0', 'ip': '10.9.23.3', 'prefix': 30}]},
        ],
        'links': [ln],
        'sources': {'zabbix': {'url': zbx.url, 'token': 't', 'write_back': write_back}}})


def _hosts(zbx):
    zbx.hosts = [{'hostid': str(i), 'host': f'R{i}', 'name': f'R{i}', 'interfaces': [_snmp_if(f'10.9.0.{i}')]}
                 for i in (1, 2, 3)]


def test_correlate_groups_by_device_and_link_and_picks_root():
    t = 1_000_000
    probs = [
        {'eventid': 11, 'dev': 'r2', 'host': 'R2', 'name': 'Interface Gi0/0/0(): Link down', 'severity': 3, 'clock': t + 20},
        {'eventid': 10, 'dev': 'r1', 'host': 'R1', 'name': 'Unavailable by ICMP ping', 'severity': 4, 'clock': t + 40},
        {'eventid': 12, 'dev': 'r1', 'host': 'R1', 'name': 'High CPU utilization', 'severity': 2, 'clock': t + 30},
        {'eventid': 20, 'dev': 'r3', 'host': 'R3', 'name': 'High memory utilization', 'severity': 2, 'clock': t + 30},
        {'eventid': 30, 'dev': 'r3', 'host': 'R3', 'name': 'Interface Gi0/0/1(): Link down', 'severity': 3,
         'clock': t - 4000, 'resolved_at': t - 3000},
    ]
    inc = ZJ.correlate(probs, [('r1', 'r2')], window=300, now=t + 100)
    assert [i['priority'] for i in inc] == ['P1', 'P3', 'resolved']
    top = inc[0]
    # R1 の到達不可が根本(早く出たリンク断より「装置に届かない」を優先)、R2 のリンク断・R1 の CPU は症状
    assert top['root']['eventid'] == '10' and top['root']['kind'] == 'unreachable'
    assert sorted(top['eventids']) == ['10', '11', '12'] and top['devices'] == ['R1', 'R2']
    assert '症状' in top['explanation'] and top['status'] == 'open' and top['end'] is None
    assert any('eventid 11' in e for e in top['evidence']) and top['start'] == t + 20
    assert inc[1]['devices'] == ['R3'] and inc[1]['root']['kind'] == 'memory'      # つながっていない R3 は別
    assert inc[2]['status'] == 'resolved' and inc[2]['duration'] == 1000
    rows = ZJ.ai_rows(inc)
    assert any('%ZABBIX-2-PROBLEM: Unavailable by ICMP ping' in r['msg'] for r in rows)
    assert any('RESOLVED' in r['msg'] for r in rows)
    msg = ZJ.write_back_message(top, 'AI の説明')
    assert msg.startswith('[Nirvana] P1 R1: 装置に届かない') and '説明: AI の説明' in msg and len(msg) <= 2048


def test_resolved_problem_becomes_info_and_network_counts_open_problems(zbx):
    _hosts(zbx)
    now = time.time()
    zbx.problems = [{'hostid': '1', 'eventid': '501', 'name': 'Interface Gi0/0/0(): Link down', 'severity': '3',
                     'clock': str(int(now - 900))}]
    col = Collector(_cfg(zbx))
    col.poll_zabbix_problems(now=now)
    assert list(col._zbx_open) == ['501']
    net = next(c for c in col.health()['categories'] if c['key'] == 'network')
    # 出てから 15 分たっても、解決するまでは数え続ける(以前は直近 5 分の警報だけを見ていた)
    assert net['state'] == 'warn' and 'Zabbix の問題 1件' in net['summary']
    zbx.problems = []
    col.poll_zabbix_problems(now=now + 60)
    assert not col._zbx_open
    ev = [e for e in col.snmp.watch.events if e['kind'] == 'zbx_ok']
    assert ev and 'Link down' in ev[0]['prefix'] and ev[0]['host'] == 'R1'
    assert next(c for c in col.health()['categories'] if c['key'] == 'network')['state'] == 'ok'
    inc = col.zabbix_judge(60, now=now + 60)
    assert inc[0]['status'] == 'resolved' and 959 <= inc[0]['duration'] <= 961


def test_api_failure_does_not_mark_problems_resolved(zbx):
    _hosts(zbx)
    zbx.problems = [{'hostid': '1', 'eventid': '7', 'name': 'High CPU utilization', 'severity': '3', 'clock': str(int(time.time()))}]
    col = Collector(_cfg(zbx))
    col.poll_zabbix_problems()
    zbx.srv.shutdown()
    zbx.srv.server_close()
    col.zbx.timeout = 0.5
    col.poll_zabbix_problems()
    assert list(col._zbx_open) == ['7'] and 'zabbix' in col.errors


def test_judge_api_and_write_back(zbx, monkeypatch):
    _hosts(zbx)
    now = int(time.time())
    zbx.problems = [{'hostid': '1', 'eventid': '801', 'name': 'Unavailable by ICMP ping', 'severity': '4', 'clock': str(now - 30)},
                    {'hostid': '2', 'eventid': '802', 'name': 'Interface Gi0/0/0(): Link down', 'severity': '3', 'clock': str(now - 40)}]
    for wb in (False, True):
        app = sa_server.create_app(_cfg(zbx, write_back=wb), start_collector=False)
        app.state.collector.poll_zabbix_problems()
        c = TestClient(app)
        r = c.get('/api/zabbix/judge?minutes=60').json()
        assert r['incidents'][0]['root']['eventid'] == '801' and r['incidents'][0]['priority'] == 'P1'
        r = c.post('/api/zabbix/judge', json={'minutes': 60, 'use_ai': True, 'write_back': True}).json()
        assert r['ai']['provider'] == 'rules' and r['ai']['summary'].startswith('未解決のまとまり 1 件。先に見るのは P1 の R1')   # AI が無ければまとめを説明に
        if not wb:
            assert r['written'] == [] and 'write_back: true' in r['write_back_error'] and zbx.acks == []
        else:
            assert r['written'] == ['801'] and zbx.acks[-1]['action'] == 4 and zbx.acks[-1]['eventids'] == ['801']
            assert zbx.acks[-1]['message'].startswith('[Nirvana] P1')
    zbx.ack_error = 'No permissions to referred object'
    r = c.post('/api/zabbix/judge', json={'write_back': True, 'use_ai': False}).json()
    assert r['written'] == [] and '権限' in r['write_back_error']


def test_cpu_memory_and_speed_from_zabbix(zbx):
    _hosts(zbx)
    now = str(int(time.time()))
    it = lambda hid, iid, name, v: {'hostid': hid, 'itemid': iid, 'name': name, 'key_': iid, 'value_type': '0',  # noqa: E731
                                    'status': '0', 'lastvalue': str(v), 'lastclock': now}
    zbx.items = [
        it('1', 'a1', 'Interface Gi0/0/0(): Bits sent', 50_000_000), it('1', 'a2', 'Interface Gi0/0/0(): Bits received', 1000),
        it('1', 'a3', 'Interface Gi0/0/0(): Speed', 100_000_000), it('2', 'b3', 'Interface Gi0/0/0(): Speed', 1_000_000_000),
        it('1', 'c1', '#1: CPU utilization', 37.5), it('1', 'c2', '#2: CPU utilization', 12),
        it('1', 'm1', 'Processor: Memory utilization', 61.2), it('1', 'm2', 'I/O: Memory utilization', 20),
    ]
    col = Collector(_cfg(zbx))
    snap = col.snapshot(60)
    ln = snap['links'][0]
    assert abs(ln['util'] - 0.5) < 1e-6          # 50 Mbps ÷ 小さい方の 100 Mbps(既定の速度ではない)
    h = {x['id']: x for x in col.hosts()}
    assert h['r1']['cpu'] == 37.5 and h['r1']['mem'] == 61.2
    assert Collector(_cfg(zbx, speed=1_000_000_000)).snapshot(60)['links'][0]['util'] < 0.06   # 設定の速度が優先


def test_setup_screen_zabbix_check(zbx, tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    assert G.zabbix_check()[0] is False
    _hosts(zbx)
    G.save_secrets({'ZABBIX_TOKEN': 't', 'ZABBIX_URL': zbx.url})
    ok, msg = G.zabbix_check()
    assert ok and 'Zabbix 7.0.32' in msg and 'ホスト 3 台' in msg
    G.save_secrets({'ZABBIX_URL': 'http://127.0.0.1:9/api_jsonrpc.php'})
    assert G.zabbix_check()[0] is False
    assert "check:'zcheck'" in G.page({}) and "'/api/zabbix_check'" in G.page({})   # つなぎ先タブの Zabbix のまとまりに出す


def test_screen_has_zabbix_judge_section():
    html = open(os.path.join(ROOT, 'static', 'cyber_view.html'), encoding='utf-8').read()
    assert "/api/zabbix/judge" in html and "zbx_ok: ['#3dff9a', 'INFO RESOLVED']" in html and 'function memStat' in html


def test_same_kind_on_two_devices_is_not_called_a_symptom():
    """本物の Zabbix で出た形: 2 台とも「再起動」→ 片方をもう片方の症状とは言わない。3 分後のリンク断は別のまとまり"""
    t = 2_000_000
    probs = [{'eventid': 24, 'dev': 'r2', 'host': 'CR2', 'name': 'Cisco IOS: CR2 has been restarted (uptime < 10m)', 'severity': 2, 'clock': t},
             {'eventid': 27, 'dev': 'r1', 'host': 'CR1', 'name': 'Cisco IOS: CR1 has been restarted (uptime < 10m)', 'severity': 2, 'clock': t + 14},
             {'eventid': 62, 'dev': 'r2', 'host': 'CR2', 'name': 'Cisco IOS: Interface Gi0/0/0(WAN to CR1 (tokyo)): Link down',
              'severity': 3, 'clock': t + 218}]
    inc = ZJ.correlate(probs, [('r1', 'r2')], now=t + 300)
    assert [(i['priority'], i['root']['kind'], i['count']) for i in inc] == [('P2', 'link', 1), ('P3', 'reboot', 2)]
    assert '同じ「再起動」' in inc[1]['explanation'] and '症状' not in inc[1]['explanation']
    assert ZJ.summary(inc).startswith('未解決のまとまり 2 件。先に見るのは P2 の CR2「リンク断」')


def test_setup_screen_says_when_the_token_is_wrong(tmp_path, monkeypatch):
    from cvs import sources as S
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    G.save_secrets({'ZABBIX_TOKEN': 'old'})

    def call(self, method, params, auth=True):
        if method == 'apiinfo.version':
            return '7.0.32'
        raise RuntimeError('zabbix host.get: Session terminated, re-login, please.')   # 本物の Zabbix 7.0 の返事
    monkeypatch.setattr(S.Zabbix, 'call', call)
    ok, msg = G.zabbix_check()
    assert not ok and 'ZABBIX_TOKEN が違うか期限切れ' in msg
