"""VyOS 操作の MCP サーバー(stdio、JSON-RPC 2.0 を 1 行ずつ)。

外の AI(Claude Code・Cline など MCP クライアント)から containerlab の VyOS を操作する。
中身はニルバーナの画面(/vyos)と同じ engine/vyos_client.py なので、
仕分け(show だけ自動・設定は案→承認→投入)、伏せ字、記録(vyos_audit.jsonl)も同じ。

  python3 -m tools.vyos_mcp

Claude Code に登録する例(.mcp.json):
  {"mcpServers": {"vyos-lab": {"command": "python3", "args": ["-m", "tools.vyos_mcp"],
      "cwd": "<リポジトリ>", "env": {"NIRVANA_VYOS_NODES": "vy1=172.30.33.11,vy2=172.30.33.12"}}}}

道具:
  list_devices      つなげる VyOS の一覧(inventory.json か NIRVANA_VYOS_NODES)
  run_show          show / ping / traceroute だけ(設定を変える命令は断る)
  get_config        show configuration commands(秘密は **** に伏せる)
  propose_config    set/delete 行から変更案を作る(まだ入れない)。禁止の行は理由つきで外す
  apply_config      変更案を入れる。approve=true が必要。MCP クライアントには利用者の確認を求める印を付ける
  rollback          入れた変更案を元に戻す。approve=true が必要
  get_audit_log     操作の記録の末尾
python 標準ライブラリ + engine/vyos_client.py(httpx / paramiko)だけで動く(mcp パッケージ不要)。
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.vyos_client import VyosClient, VyosError, host_allowed  # noqa: E402

PROTOCOL = '2025-06-18'
_CONFIRM = {'anthropic/requiresUserInteraction': True}

TOOLS = [
    {'name': 'list_devices', 'description': 'つなげる VyOS ノードの一覧(名前・管理 IP・許可の有無)。最初に呼ぶ。',
     'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
     'annotations': {'readOnlyHint': True}},
    {'name': 'run_show',
     'description': 'VyOS に show / ping / traceroute を送る(例: "show interfaces", "show ip route", '
                    '"ping 10.10.0.2")。設定を変える命令やシェルの記号は断る。',
     'inputSchema': {'type': 'object', 'properties': {
         'device': {'type': 'string'}, 'command': {'type': 'string'}},
         'required': ['device', 'command'], 'additionalProperties': False},
     'annotations': {'readOnlyHint': True}},
    {'name': 'get_config', 'description': '今の設定(show configuration commands)。パスワードや鍵は **** に伏せる。',
     'inputSchema': {'type': 'object', 'properties': {'device': {'type': 'string'}},
                     'required': ['device'], 'additionalProperties': False},
     'annotations': {'readOnlyHint': True}},
    {'name': 'propose_config',
     'description': 'VyOS の set / delete 行から変更案を作る(まだ入れない)。管理用の eth0・service https/ssh・'
                    'system login を変える行は理由つきで外す。返った change_id を apply_config に渡す。',
     'inputSchema': {'type': 'object', 'properties': {
         'device': {'type': 'string'},
         'lines': {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 50},
         'reason': {'type': 'string', 'description': '何のための変更か(記録に残る)'}},
         'required': ['device', 'lines'], 'additionalProperties': False}},
    {'name': 'apply_config',
     'description': '変更案を VyOS に入れる(commit。save=true なら保存も)。利用者が中身を確認して承認したときだけ '
                    'approve=true で呼ぶ。入れたあとの差分と元に戻す行を返す。',
     'inputSchema': {'type': 'object', 'properties': {
         'change_id': {'type': 'string'}, 'approve': {'type': 'boolean'},
         'save': {'type': 'boolean', 'default': False}},
         'required': ['change_id', 'approve'], 'additionalProperties': False},
     'annotations': {'destructiveHint': True}, '_meta': _CONFIRM},
    {'name': 'rollback',
     'description': 'apply_config で入れた変更を元に戻す。利用者が承認したときだけ approve=true で呼ぶ。',
     'inputSchema': {'type': 'object', 'properties': {
         'change_id': {'type': 'string'}, 'approve': {'type': 'boolean'}},
         'required': ['change_id', 'approve'], 'additionalProperties': False},
     'annotations': {'destructiveHint': True}, '_meta': _CONFIRM},
    {'name': 'get_audit_log', 'description': '操作の記録(誰が・どの装置に・何をしたか)の末尾。',
     'inputSchema': {'type': 'object', 'properties': {'limit': {'type': 'integer', 'default': 30}},
                     'additionalProperties': False},
     'annotations': {'readOnlyHint': True}},
]


class Server:
    def __init__(self, client=None, out=None):
        self.c = client or VyosClient()
        self.out = out or sys.stdout

    def call(self, name, a):
        c = self.c
        if name == 'list_devices':
            return {'devices': [dict(n.as_dict(), allowed=host_allowed(n.host, c.s.allow)) for n in c.nodes()],
                    'settings': c.s.public()}
        if name == 'run_show':
            return c.run(a.get('device', ''), a.get('command', ''), who='mcp')
        if name == 'get_config':
            return c.config(a.get('device', ''), who='mcp')
        if name == 'propose_config':
            return c.propose(a.get('device', ''), a.get('lines') or [], a.get('reason', ''), who='mcp')
        if name == 'apply_config':
            return c.apply(a.get('change_id', ''), bool(a.get('approve')), bool(a.get('save')), who='mcp')
        if name == 'rollback':
            return c.rollback(a.get('change_id', ''), bool(a.get('approve')), who='mcp')
        if name == 'get_audit_log':
            n = max(1, min(int(a.get('limit') or 30), 500))
            return {'records': c.audit_tail(n)}
        raise KeyError(name)

    def handle(self, msg):
        mid, method = msg.get('id'), msg.get('method')
        if method == 'initialize':
            return self._ok(mid, {'protocolVersion': msg.get('params', {}).get('protocolVersion') or PROTOCOL,
                                  'capabilities': {'tools': {}},
                                  'serverInfo': {'name': 'nirvana-lab-vyos', 'version': '1.0'},
                                  'instructions': 'list_devices で装置を確かめ、run_show と get_config で調べる。'
                                                  '設定は propose_config で案を作り、利用者の承認を得てから '
                                                  'apply_config(approve=true)で入れる。'})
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
                                      'isError': False})
            except VyosError as e:
                return self._ok(mid, {'content': [{'type': 'text', 'text': f'エラー: {e}'}], 'isError': True})
            except Exception as e:  # noqa: BLE001
                return self._ok(mid, {'content': [{'type': 'text', 'text': f'エラー: {type(e).__name__}: {e}'}],
                                      'isError': True})
        return self._err(mid, -32601, f'method {method} はありません')

    @staticmethod
    def _ok(mid, result):
        return {'jsonrpc': '2.0', 'id': mid, 'result': result}

    @staticmethod
    def _err(mid, code, message):
        return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': code, 'message': message}}

    def serve(self, inp=None):
        for line in (inp or sys.stdin):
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

    def _send(self, obj):
        self.out.write(json.dumps(obj, ensure_ascii=False) + '\n')
        self.out.flush()


def main(argv=None):
    argparse.ArgumentParser(description='VyOS 操作の MCP サーバー(stdio)。設定は NIRVANA_VYOS_* の環境変数').parse_args(argv)
    real_out = sys.stdout
    sys.stdout = sys.stderr       # stdout は JSON-RPC 専用
    Server(out=real_out).serve()
    return 0


if __name__ == '__main__':
    sys.exit(main())
