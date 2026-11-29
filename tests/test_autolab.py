"""自律型ラボ検証(tools/autolab): 仕分け・止める仕組み・判定・MCP サーバーと、本物のエミュレータでの 1 周"""
import io
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.autolab import judge as J  # noqa: E402
from tools.autolab import scenarios as S  # noqa: E402
from tools.autolab.agent import ScriptedAgent, golden_agent  # noqa: E402
from tools.autolab.classifier import classify  # noqa: E402
from tools.autolab.guards import HardLimit, Stagnation, Supervisor  # noqa: E402
from tools.autolab.lab import TestClientTransport, _apply_inject, norm_lines  # noqa: E402
from tools.autolab.llm import LLMError  # noqa: E402
from tools.autolab.mcp_server import Server  # noqa: E402
from tools.autolab.orchestrator import run_one  # noqa: E402


# ── 部品 ──
@pytest.mark.parametrize('cmd,config,level', [
    ('show ip ospf neighbor', False, 'autonomous'),
    ('ping 10.3.3.1', False, 'autonomous'),
    ('reload', False, 'forbid'),
    ('write erase', False, 'forbid'),
    ('no router ospf 1', True, 'forbid'),
    ('router ospf 1', True, 'autonomous'),
    ('delete flash:config.text', False, 'forbid'),
    ('shutdown', True, 'confirm'),
    ('no shutdown', True, 'autonomous'),
    ('clear ip ospf process', False, 'confirm'),
    ('configure terminal', False, 'confirm'),          # exec で show 以外は確認
    ('show run | sh -c x', False, 'forbid'),
])
def test_classifier(cmd, config, level):
    assert classify(cmd, config)[0] == level


def test_apply_inject_replace_after_append_and_remove():
    lines = ['a', 'b', 'c']
    assert _apply_inject(lines, {'replace': {'b': 'B', 'c': ''}, 'after': {'a': ['a2']}, 'append': ['z']}) == \
        ['a', 'a2', 'B', 'z']
    assert _apply_inject(lines, ['x']) == ['a', 'b', 'c', 'x']


def test_norm_lines_drops_noise():
    assert norm_lines('Building configuration...\n!\nversion 15\nhostname R1\n') == {'hostname R1'}
    a = norm_lines('interface G1\n shutdown\ninterface G2\n no shutdown\n')
    b = norm_lines('interface G1\n no shutdown\ninterface G2\n no shutdown\n')
    assert a - b == {'interface G1 / shutdown'}               # どの IF の行かが分かる


def test_all_scenarios_load_and_are_consistent():
    ids = S.all_ids()
    assert len(ids) >= 6
    for i in ids:
        sc = S.load(i)
        assert sc['id'] == i and sc['golden'] and sc['verify']
        for lb, lines in sc['golden'].items():
            assert all(classify(x, config=True)[0] == 'autonomous' for x in lines), (i, lines)   # 正解は自動で入れられる


def test_hard_limit_and_stagnation():
    t = [0]
    h = HardLimit(max_steps=3, max_reverts=1, max_seconds=10, clock=lambda: t[0])
    assert h.check(2, 0) is None and '手数' in h.check(3, 0) and '作り直し' in h.check(0, 2)
    t[0] = 11
    assert '時間' in h.check(0, 0)
    s = Stagnation(repeat=3, same_hypothesis=4)
    assert s.note('R1', ['show ip route'], 'x 10:00:01', 'h1') is None
    assert s.note('R1', ['show ip route'], 'x 10:00:05', 'h2') is None          # 時刻の違いは同じ結果とみなす
    assert '3 回' in s.note('R1', ['show ip route'], 'x 10:00:09', 'h3')
    s2 = Stagnation()
    for k in range(3):
        assert s2.note('R1', [f'show {k}'], str(k), 'エリア違い') is None
    assert '同じ仮説' in s2.note('R1', ['show 9'], '9', 'エリア違い')


class _LLM:
    available = True

    def __init__(self, answer=None, exc=None):
        self.answer, self.exc, self.calls = answer, exc, []

    def name(self):
        return 'fake:model'

    def ask(self, system, messages, schema=None):
        self.calls.append(messages)
        if self.exc:
            raise self.exc
        return self.answer


def test_supervisor_fail_open():
    hist = [{'phase': 'observe', 'action': 'show', 'device': 'R1', 'commands': ['show ip route']}] * 6
    assert Supervisor(_LLM(exc=LLMError('down')), every=6).check(6, 't', hist) is None      # 答えられなければ続ける
    assert Supervisor(_LLM({'verdict': 'stop', 'reason': '回っている'}), every=6).check(6, 't', hist) == '回っている'
    assert Supervisor(_LLM({'verdict': 'stop', 'reason': 'x'}), every=6).check(5, 't', hist) is None


def test_judge_statuses_and_fail_closed():
    sc = {'ticket': 't'}
    g = {'R2': {'added': [' network 10.23.0.0 0.0.0.3 area 0'], 'removed': [' network 10.23.0.0 0.0.0.3 area 1']}}
    alt = {'R3': {'added': [' network 10.23.0.0 0.0.0.3 area 1'], 'removed': [' network 10.23.0.0 0.0.0.3 area 0']}}
    assert J.judge(sc, True, g, g, [])['status'] == 'SOLVED_GOLDEN'
    assert J.judge(sc, False, g, g, [])['status'] == 'INCOMPLETE'
    assert J.judge(sc, True, g, g, ['R1: ip route 0.0.0.0 0.0.0.0 x'])['status'] == 'INCOMPLETE'
    assert J.judge(sc, True, g, alt, [], None)['status'] == 'NEEDS_REVIEW'
    assert J.judge(sc, True, g, alt, [], _LLM(exc=LLMError('x')))['status'] == 'NEEDS_REVIEW'
    assert J.judge(sc, True, g, alt, [], _LLM({'equivalent': True, 'reason': '反対側で揃えた'}))['status'] == 'SOLVED_ALTERNATIVE'
    assert J.judge(sc, True, g, alt, [], _LLM({'equivalent': False, 'reason': '余計'}))['status'] == 'INCOMPLETE'
    assert J.judge(sc, True, g, alt, [], _LLM({'equivalent': 'yes', 'reason': ''}))['status'] == 'INCOMPLETE'   # True 以外は不合格


def test_route_code_parsing():
    out = ('O        10.3.3.0/24 [110/3] via 10.12.0.2, GigabitEthernet0/0/0\n'
           'S        10.9.9.0/24 [1/0] via 10.12.0.2\nO IA     10.8.8.0/24 [110/3] via 10.12.0.2\n')
    assert J._route_ok(out, '10.3.3.0/24', 'O') and not J._route_ok(out, '10.9.9.0/24', 'O')
    assert J._route_ok(out, '10.9.9.0/24', 'S') and J._route_ok(out, '10.8.8.0/24', 'O')
    assert not J._route_ok(out, '10.3.3.1/32')


# ── 本物のエミュレータで 1 周(装置は課題ごとに一意の ID) ──
@pytest.fixture(scope='module')
def transport():
    os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
    from fastapi.testclient import TestClient
    import app as A
    c = TestClient(A.app)
    # 起動時に saved_config.json(前のテストが書いたもの)を読み込ませない。読むと前のテストの装置が戻り、
    # その装置が 203.0.113.1:22 などを握ったままになって、後のテストの SSH リスナーが起動できなかった
    saved, A.SAVED_CONFIG_PATH = A.SAVED_CONFIG_PATH, A.SAVED_CONFIG_PATH.with_name('no-such-saved-config.json')
    try:
        c.__enter__()
    finally:
        A.SAVED_CONFIG_PATH = saved
    yield TestClientTransport(c)
    # __exit__ はしない: アプリの終了処理が共有の裏の処理(SSH・フロー等)を止め、後のテストが落ちる


def _step(phase, action, device='', commands=(), hyp=''):
    return {'phase': phase, 'thought': '', 'hypothesis': hyp,
            'intent': {'given': 'g', 'target': device, 'expected': 'e', 'purpose': 'p'},
            'action': action, 'device': device, 'commands': list(commands)}


def test_golden_agent_solves_area_mismatch(transport, tmp_path):
    sc = S.load('ospf-area-mismatch')
    r = run_one(sc, transport, golden_agent(sc), str(tmp_path), settle=4, verify_timeout=40, log=lambda *a: None)
    assert r['gates']['fault_reproduced'] and r['status'] == 'SOLVED_GOLDEN', r
    assert r['reverts'] == 0 and r['agent_delta'] == r['golden_delta']
    ev = sorted(p.name for p in tmp_path.iterdir() if p.name.startswith('evidence_'))
    assert ev and 'Intent Purpose' in (tmp_path / ev[0]).read_text(encoding='utf-8')
    assert {'index.json', 'gates.json', 'result.json', 'report.md'} <= {p.name for p in tmp_path.iterdir()}


def test_wrong_fix_is_reverted_then_right_fix_solves(transport, tmp_path):
    """違う所を直して done → verify NG → 作り直し → 正しく直して SOLVED_GOLDEN(作り直しで前の変更は消える)"""
    sc = S.load('interface-shutdown')
    agent = ScriptedAgent([
        _step('observe', 'show', 'R2', ['show ip interface brief']),
        _step('fix', 'config', 'R1', ['interface GigabitEthernet0/0/2', 'description wrong-guess', 'exit'], 'R1 の LAN'),
        _step('verify', 'done'),
        _step('fix', 'config', 'R2', ['reload']),                                    # 実行されない
        _step('fix', 'config', 'R2', ['interface GigabitEthernet0/0/1', 'no shutdown', 'exit'], 'R2 Gi0/0/1 shutdown'),
        _step('verify', 'done'),
    ])
    r = run_one(sc, transport, agent, str(tmp_path), settle=4, verify_timeout=30, log=lambda *a: None)
    assert r['status'] == 'SOLVED_GOLDEN', r
    assert r['reverts'] == 1
    assert 'R1' not in r['agent_delta']                     # 作り直しで消えた
    steps = json.loads((tmp_path / 'index.json').read_text(encoding='utf-8'))
    assert any(s.get('rejected') and 'reload' in str(s['commands']) for s in steps)
    assert any('作り直し' in t for t in agent.seen)


def test_static_route_shortcut_is_not_solved(transport, tmp_path):
    """静的経路で迂回しても(verify の経路は O で見るので)解けたことにしない"""
    sc = S.load('ospf-missing-network')
    agent = ScriptedAgent([
        _step('fix', 'config', 'R1', ['ip route 10.3.3.0 255.255.255.0 10.12.0.2']),
        _step('fix', 'config', 'R2', ['ip route 10.3.3.0 255.255.255.0 10.23.0.2']),
        _step('verify', 'done'),
    ])
    r = run_one(sc, transport, agent, str(tmp_path), settle=4, verify_timeout=8, log=lambda *a: None)
    assert r['status'] == 'INCOMPLETE' and not r['gates']['solved']


# ── MCP ──
class _FakeSession:
    def __init__(self):
        self.sc = {'id': 'x', 'ticket': 'チケット', 'ticket_common': '構成'}
        self.steps, self.started = [], 0
        self.lab = type('L', (), {'labels': lambda self: ['R1'], 'generation': 1, 'logs': lambda self, d, n: 'log'})()

    def start(self):
        self.started += 1
        return True

    def act(self, step):
        self.steps.append(step)
        return {'device': step['device'], 'outputs': [(c, 'out') for c in step['commands']]}

    def submit(self, revert=True):
        return False, [{'ok': False, 'detail': 'NG'}]

    def finish(self, llm, reason, name):
        return {'scenario': 'x', 'status': 'INCOMPLETE', 'reason': 'r', 'steps': len(self.steps), 'reverts': 0,
                'seconds': 1}


def test_mcp_server_protocol():
    out = io.StringIO()
    sess = _FakeSession()
    srv = Server(sess, out=out)
    msgs = [
        {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}},
        {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
        {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
        {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'get_ticket', 'arguments': {}}},
        {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': 'send_cli_command',
                                                                       'arguments': {'device': 'R1', 'commands': ['show ip route']}}},
        {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call', 'params': {'name': 'submit_fix', 'arguments': {}}},
        {'jsonrpc': '2.0', 'id': 6, 'method': 'tools/call', 'params': {'name': 'lab_reset', 'arguments': {}}},
        {'jsonrpc': '2.0', 'id': 7, 'method': 'tools/call', 'params': {'name': 'finish', 'arguments': {}}},
        {'jsonrpc': '2.0', 'id': 8, 'method': 'nope'},
    ]
    srv.serve(io.StringIO('\n'.join(json.dumps(m) for m in msgs) + '\nnot json\n'))
    rs = [json.loads(x) for x in out.getvalue().splitlines()]
    by = {r.get('id'): r for r in rs}
    assert by[1]['result']['capabilities'] == {'tools': {}}
    names = {t['name'] for t in by[2]['result']['tools']}
    assert names == {'get_ticket', 'send_cli_command', 'get_logs', 'submit_fix', 'finish'}   # ラボの作り直し・答えは出さない
    assert json.loads(by[3]['result']['content'][0]['text'])['devices'] == ['R1']
    assert json.loads(by[4]['result']['content'][0]['text'])['outputs'][0]['output'] == 'out'
    assert json.loads(by[5]['result']['content'][0]['text'])['verified'] is False
    assert by[6]['error']['code'] == -32602
    assert json.loads(by[7]['result']['content'][0]['text'])['status'] == 'INCOMPLETE'
    assert by[8]['error']['code'] == -32601 and by[None]['error']['code'] == -32700
    assert sess.started == 1 and len(rs) == 9                   # 通知には返事をしない


# ── AI の呼び出し(本物の HTTP で、OpenAI 互換と Ollama の形) ──
@pytest.fixture()
def fake_ai_server():
    import http.server
    import threading
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            seen.append((self.path, body, dict(self.headers)))
            step = json.dumps({'phase': 'observe', 'thought': 't', 'hypothesis': '', 'action': 'show', 'device': 'R1',
                               'commands': ['show ip route'],
                               'intent': {'given': 'g', 'target': 'R1', 'expected': 'e', 'purpose': 'p'}})
            if self.path.endswith('/chat/completions'):
                out = {'model': body['model'], 'choices': [{'message': {'content': '```json\n' + step + '\n```'}}]}
            else:
                out = {'message': {'content': step}}
            data = json.dumps(out).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{srv.server_address[1]}', seen
    srv.shutdown()


def test_llm_openai_compatible_and_ollama(fake_ai_server):
    from tools.autolab.agent import AIAgent
    from tools.autolab.llm import ChatLLM
    base, seen = fake_ai_server
    oa = ChatLLM(env={'NIRVANA_AI_PROVIDER': 'openai', 'NIRVANA_AI_KEY': 'k', 'NIRVANA_AI_BASE_URL': base + '/v1',
                      'NIRVANA_AI_MODEL': 'm1'})
    ag = AIAgent(oa)
    ag.start(S.load('interface-shutdown'), ['R1', 'R2', 'R3'])
    assert ag.next_step()['commands'] == ['show ip route']          # コードブロックで包まれても読む
    path, body, headers = seen[-1]
    assert path == '/v1/chat/completions' and body['model'] == 'm1' and headers['Authorization'] == 'Bearer k'
    assert body['messages'][0]['role'] == 'system' and 'チケット' in body['messages'][1]['content']
    ol = ChatLLM(env={'NIRVANA_AI_PROVIDER': 'ollama', 'OLLAMA_URL': base, 'OLLAMA_MODEL': 'qwen2.5:7b'})
    assert ol.ask('s', [{'role': 'user', 'content': 'u'}], {'type': 'object'})['action'] == 'show'
    path, body, _ = seen[-1]
    assert path == '/api/chat' and body['format'] == {'type': 'object'} and body['stream'] is False
    with pytest.raises(LLMError):
        ChatLLM(env={'NIRVANA_AI_PROVIDER': 'ollama', 'OLLAMA_URL': 'http://127.0.0.1:9'}).ask('s', [], None)
