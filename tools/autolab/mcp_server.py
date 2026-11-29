"""MCP サーバー(stdio、JSON-RPC 2.0 を 1 行ずつ)。外の AI(Claude Code・Cline など MCP クライアント)が課題を解く。

  python3 -m tools.autolab.mcp_server --scenario ospf-area-mismatch [--url http://127.0.0.1:8000 | --inproc]

Claude Code に登録する例(.mcp.json):
  {"mcpServers": {"nirvana-lab": {"command": "python3", "args": ["-m", "tools.autolab.mcp_server",
      "--scenario", "ospf-area-mismatch", "--inproc"], "cwd": "<リポジトリ>"}}}

AI に見せる道具は課題を解くためのものだけ(ラボを作る・消す・答えを見る道具は出さない):
  get_ticket          チケットと装置の一覧
  send_cli_command    show/ping/traceroute か設定(config=true)。仕分けで禁止・要確認のものは実行しない
  get_logs            装置の show logging の末尾
  submit_fix          直ったと申告する。verify が通らなければラボを壊れた状態に作り直す
  finish              最終判定を出して終わる(report.md を書く)
python 標準ライブラリだけで書いている(mcp パッケージ不要)。
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.autolab import scenarios as S  # noqa: E402
from tools.autolab.llm import ChatLLM  # noqa: E402
from tools.autolab.session import Session  # noqa: E402

PROTOCOL = '2025-06-18'

TOOLS = [
    {'name': 'get_ticket', 'description': '障害チケットと、操作できる装置のラベルを返す。最初に呼ぶ。',
     'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}},
    {'name': 'send_cli_command',
     'description': '装置にコマンドを送る。config=false は show/ping/traceroute、config=true は設定行'
                    '(configure terminal と end は自動で付く)。intent に何を確かめたいかを書く(証跡に残る)。',
     'inputSchema': {'type': 'object', 'properties': {
         'device': {'type': 'string', 'description': 'R1 などのラベル'},
         'commands': {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 8},
         'config': {'type': 'boolean', 'default': False},
         'phase': {'type': 'string', 'enum': ['observe', 'isolate', 'fix', 'verify']},
         'hypothesis': {'type': 'string'},
         'intent': {'type': 'object', 'properties': {
             'given': {'type': 'string'}, 'target': {'type': 'string'},
             'expected': {'type': 'string'}, 'purpose': {'type': 'string'}}}},
         'required': ['device', 'commands'], 'additionalProperties': False}},
    {'name': 'get_logs', 'description': '装置のログ(show logging の末尾)',
     'inputSchema': {'type': 'object', 'properties': {'device': {'type': 'string'},
                                                       'lines': {'type': 'integer', 'default': 40}},
                     'required': ['device'], 'additionalProperties': False}},
    {'name': 'submit_fix', 'description': '直ったと申告する。決まった確認手順を実行し、通らなければラボを壊れた状態に作り直す。',
     'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}},
    {'name': 'finish', 'description': '終わる。最終判定(SOLVED_GOLDEN など)を返し、証跡と report.md を書く。',
     'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}},
]


class Server:
    def __init__(self, session, judge_llm=None, out=None):
        self.s = session
        self.judge_llm = judge_llm
        self.out = out or sys.stdout
        self.started = False
        self.finished = None

    def _ensure(self):
        if not self.started:
            ok = self.s.start()
            self.started = True
            if not ok:
                raise RuntimeError('課題が壊れていません(障害を入れても確認が通る)')

    def call(self, name, args):
        if self.finished and name != 'finish':
            return {'error': '終わった課題です', 'result': self.finished}
        self._ensure()
        sc = self.s.sc
        if name == 'get_ticket':
            return {'ticket': sc['ticket'].strip(), 'topology': (sc.get('ticket_common') or '').strip(),
                    'devices': self.s.lab.labels()}
        if name == 'send_cli_command':
            step = {'phase': args.get('phase', 'observe'), 'thought': '', 'hypothesis': args.get('hypothesis', ''),
                    'intent': args.get('intent') or {}, 'action': 'config' if args.get('config') else 'show',
                    'device': args.get('device', ''), 'commands': args.get('commands') or []}
            r = self.s.act(step)
            return {'device': r['device'], 'rejected': r.get('rejected'), 'note': r.get('note'),
                    'outputs': [{'command': c, 'output': o} for c, o in r['outputs']]}
        if name == 'get_logs':
            dev = args.get('device', '')
            if dev not in self.s.lab.labels():
                return {'error': f'装置 {dev!r} はありません'}
            return {'device': dev, 'log': self.s.lab.logs(dev, int(args.get('lines') or 40))}
        if name == 'submit_fix':
            self.s.steps.append({'phase': 'verify', 'action': 'done', 'device': '', 'commands': [],
                                 'generation': self.s.lab.generation})
            ok, detail = self.s.submit(revert=True)
            return {'verified': ok, 'checks': detail,
                    'note': None if ok else 'ラボを壊れた状態に作り直しました(設定変更はすべて消えています)'}
        if name == 'finish':
            if not self.finished:
                self.finished = self.s.finish(self.judge_llm, '', 'mcp')
            r = self.finished
            return {k: r[k] for k in ('scenario', 'status', 'reason', 'steps', 'reverts', 'seconds')}
        raise KeyError(name)

    def handle(self, msg):
        mid, method = msg.get('id'), msg.get('method')
        if method == 'initialize':
            return self._ok(mid, {'protocolVersion': msg.get('params', {}).get('protocolVersion') or PROTOCOL,
                                  'capabilities': {'tools': {}},
                                  'serverInfo': {'name': 'nirvana-lab-autolab', 'version': '1.0'},
                                  'instructions': '障害チケットを get_ticket で読み、send_cli_command で調べて直し、'
                                                  'submit_fix で確認、最後に finish を呼ぶ。'})
        if method in ('notifications/initialized', 'notifications/cancelled') or mid is None:
            return None
        if method == 'ping':
            return self._ok(mid, {})
        if method == 'tools/list':
            return self._ok(mid, {'tools': TOOLS})
        if method == 'tools/call':
            p = msg.get('params') or {}
            name = p.get('name')
            if name not in {t['name'] for t in TOOLS}:
                return self._err(mid, -32602, f'道具 {name} はありません')
            try:
                res = self.call(name, p.get('arguments') or {})
                return self._ok(mid, {'content': [{'type': 'text', 'text': json.dumps(res, ensure_ascii=False)}],
                                      'isError': bool(isinstance(res, dict) and res.get('error'))})
            except Exception as e:  # noqa: BLE001
                return self._ok(mid, {'content': [{'type': 'text', 'text': f'エラー: {e}'}], 'isError': True})
        return self._err(mid, -32601, f'method {method} はありません')

    @staticmethod
    def _ok(mid, result):
        return {'jsonrpc': '2.0', 'id': mid, 'result': result}

    @staticmethod
    def _err(mid, code, message):
        return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': code, 'message': message}}

    def serve(self, inp=None):
        inp = inp or sys.stdin
        for line in inp:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                self._send(self._err(None, -32700, 'JSON ではありません'))
                continue
            resp = self.handle(msg)
            if resp is not None:
                self._send(resp)
        if self.started and not self.finished:
            self.finished = self.s.finish(self.judge_llm, 'MCP クライアントが切れた', 'mcp')

    def _send(self, obj):
        self.out.write(json.dumps(obj, ensure_ascii=False) + '\n')
        self.out.flush()


def main(argv=None):
    ap = argparse.ArgumentParser(description='自律型ラボ検証の MCP サーバー(stdio)')
    ap.add_argument('--scenario', required=True)
    ap.add_argument('--url', default=None)
    ap.add_argument('--inproc', action='store_true')
    ap.add_argument('--out', default=os.path.join(ROOT, 'autolab_runs'))
    ap.add_argument('--allow-confirm', action='store_true')
    a = ap.parse_args(argv)
    # stdout は JSON-RPC 専用。エミュレータの print が混ざらないよう stderr に回す
    real_out = sys.stdout
    sys.stdout = sys.stderr
    from tools.autolab.orchestrator import make_transport
    transport, client = make_transport(a)
    sc = S.load(a.scenario)
    out_dir = os.path.join(a.out, time.strftime('%Y%m%d-%H%M%S') + '-mcp', sc['id'])
    llm = ChatLLM()
    srv = Server(Session(sc, transport, out_dir, allow_confirm=a.allow_confirm), llm if llm.available else None,
                 out=real_out)
    try:
        srv.serve()
    finally:
        if client:
            client.__exit__(None, None, None)
    return 0


if __name__ == '__main__':
    sys.exit(main())
