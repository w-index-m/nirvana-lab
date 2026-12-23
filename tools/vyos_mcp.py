"""VyOS 操作の MCP サーバー(stdio、JSON-RPC 2.0 を 1 行ずつ)。

外の AI(Claude Code・Cline など MCP クライアント)から containerlab の VyOS を操作する。
中身はニルバーナの画面(/vyos)と同じ engine/vyos_client.py なので、
仕分け(show だけ自動・設定は案→承認→投入)、伏せ字、記録(vyos_audit.jsonl)も同じ。

AI ができるのは「調べる・案を作る・入れて(戻して)ほしいと頼む」まで。
装置に入れる・戻すのは人だけで、MCP の道具にはその口が無い(承認の印を AI が自分で
付けられないように)。人が承認するのは次のどちらか:
  - ニルヴァーナの /vyos の「承認待ち」
  - 端末で python3 -m tools.vyos_mcp approve <ID> [--save] / rollback <ID> / pending
    (キーボードのある端末でだけ動き、ID を打ち直して確かめる)
変更案は vyos_changes.json(NIRVANA_VYOS_CHANGES)に置き、MCP とニルヴァーナで共有する。

  python3 -m tools.vyos_mcp          MCP サーバー(stdio)

Claude Code に登録する例(.mcp.json):
  {"mcpServers": {"vyos-lab": {"command": "python3", "args": ["-m", "tools.vyos_mcp"],
      "cwd": "<リポジトリ>", "env": {"NIRVANA_VYOS_NODES": "vy1=172.30.36.11,vy2=172.30.36.12"}}}}

道具:
  list_devices      つなげる VyOS の一覧(inventory.json か NIRVANA_VYOS_NODES)
  run_show          show / ping / traceroute だけ(設定を変える命令は断る)
  get_config        show configuration commands(秘密は **** に伏せる)
  propose_config    set/delete 行から変更案を作る(まだ入れない)。禁止の行は理由つきで外す
  request_apply     変更案を「入れてほしい」と頼む(装置には触らない。人の承認待ちになる)
  request_rollback  入れた変更案を「戻してほしい」と頼む(同じく人の承認待ち)
  get_change        変更案の今の状態(proposed / applied / rolled_back / failed)
  get_audit_log     操作の記録の末尾
知らない引数・足りない引数・型の違う引数はエラーで返す(黙って無視しない)。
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
HUMAN_STEP = ('人の承認待ちです。人がニルヴァーナの /vyos の「承認待ち」か、端末で '
              'python3 -m tools.vyos_mcp approve {id} を実行すると入ります。')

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
                    'system login を変える行は理由つきで外す。返った change_id を request_apply に渡して人に頼む。',
     'inputSchema': {'type': 'object', 'properties': {
         'device': {'type': 'string'},
         'lines': {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 50},
         'reason': {'type': 'string', 'description': '何のための変更か(記録に残る)'}},
         'required': ['device', 'lines'], 'additionalProperties': False}},
    {'name': 'request_apply',
     'description': '変更案を「入れてほしい」と人に頼む。装置には触らない。入れるのは人(ニルヴァーナの /vyos か端末)。'
                    '入ったかどうかは get_change で確かめる。',
     'inputSchema': {'type': 'object', 'properties': {
         'change_id': {'type': 'string'},
         'save': {'type': 'boolean', 'default': False, 'description': '入れたあと保存もしてほしいか(人が最後に決める)'}},
         'required': ['change_id'], 'additionalProperties': False}},
    {'name': 'request_rollback',
     'description': '入れた変更案を「戻してほしい」と人に頼む。装置には触らない。戻すのは人。',
     'inputSchema': {'type': 'object', 'properties': {'change_id': {'type': 'string'}},
                     'required': ['change_id'], 'additionalProperties': False}},
    {'name': 'get_change', 'description': '変更案の今の状態と結果(人が入れたか・戻したか)。',
     'inputSchema': {'type': 'object', 'properties': {'change_id': {'type': 'string'}},
                     'required': ['change_id'], 'additionalProperties': False},
     'annotations': {'readOnlyHint': True}},
    {'name': 'get_audit_log', 'description': '操作の記録(誰が・どの装置に・何をしたか)の末尾。',
     'inputSchema': {'type': 'object', 'properties': {'limit': {'type': 'integer', 'default': 30}},
                     'additionalProperties': False},
     'annotations': {'readOnlyHint': True}},
]


_JSON_TYPES = {'string': str, 'boolean': bool, 'array': list, 'object': dict}


def check_arguments(tool: dict, args) -> str:
    """inputSchema と照らし、違えばエラーの文を返す(合っていれば '')。"""
    schema = tool.get('inputSchema') or {}
    props = schema.get('properties') or {}
    allowed = ', '.join(props) or '(なし)'
    if not isinstance(args, dict):
        return f'引数はオブジェクトで渡してください。使える引数: {allowed}'
    unknown = [k for k in args if k not in props]
    if unknown:
        return (f'道具 {tool["name"]} に {", ".join(unknown)} という引数はありません。'
                f'使える引数: {allowed}')
    missing = [k for k in schema.get('required', []) if k not in args]
    if missing:
        return f'道具 {tool["name"]} には {", ".join(missing)} が必要です。使える引数: {allowed}'
    for k, v in args.items():
        t = props[k].get('type')
        if t == 'integer':
            ok = isinstance(v, int) and not isinstance(v, bool)
        elif t in _JSON_TYPES:
            ok = isinstance(v, _JSON_TYPES[t])
        else:
            ok = True
        if ok and t == 'array':
            it = (props[k].get('items') or {}).get('type')
            if it in _JSON_TYPES and not all(isinstance(x, _JSON_TYPES[it]) for x in v):
                ok = False
        if not ok:
            return f'引数 {k} は {t} で渡してください(今は {type(v).__name__})'
    return ''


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
        if name == 'request_apply':
            d = c.request(a['change_id'], 'apply', bool(a.get('save')), who='mcp')
            return dict(d, next_step=HUMAN_STEP.format(id=d['id']))
        if name == 'request_rollback':
            d = c.request(a['change_id'], 'rollback', who='mcp')
            return dict(d, next_step=HUMAN_STEP.format(id=d['id']).replace('approve', 'rollback'))
        if name == 'get_change':
            return c.get_change(a['change_id'])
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
                                                  '設定は propose_config で案を作り、request_apply で人に頼む。'
                                                  '装置に入れる・戻すのは人だけ(この道具には入れる口が無い)。'
                                                  '入ったかは get_change で確かめる。'})
        if method in ('notifications/initialized', 'notifications/cancelled') or mid is None:
            return None
        if method == 'ping':
            return self._ok(mid, {})
        if method == 'tools/list':
            return self._ok(mid, {'tools': TOOLS})
        if method == 'tools/call':
            p = msg.get('params') or {}
            name = p.get('name')
            tool = next((t for t in TOOLS if t['name'] == name), None)
            if tool is None:
                return self._err(mid, -32602, f'道具 {name} はありません')
            args = p.get('arguments')
            bad = check_arguments(tool, {} if args is None else args)
            if bad:
                return self._ok(mid, {'content': [{'type': 'text', 'text': f'エラー: {bad}'}], 'isError': True})
            try:
                res = self.call(name, args or {})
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


# ── 人が端末で承認する(MCP の道具ではない) ──
def _show_change(d, out):
    out.write(f"変更案 {d['id']}  装置 {d['node']}  状態 {d['state']}"
              f"{'  頼まれたこと ' + d['request'] if d.get('request') else ''}\n")
    if d.get('reason'):
        out.write(f"  理由: {d['reason']}\n")
    for ln in (d['rollback_lines'] if d.get('request') == 'rollback' else d['lines']):
        out.write(f"    {ln}\n")


def human(argv, client=None, inp=None, out=None, isatty=None):
    """approve / rollback / pending。キーボードのある端末でだけ、ID を打ち直して確かめる。"""
    inp, out = inp or sys.stdin, out or sys.stdout
    ap = argparse.ArgumentParser(prog='python3 -m tools.vyos_mcp',
                                 description='VyOS の変更案を人が承認する(AI からは呼べない)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('pending', help='承認待ちの一覧')
    a1 = sub.add_parser('approve', help='変更案を装置に入れる')
    a1.add_argument('change_id')
    a1.add_argument('--save', action='store_true', help='入れたあと保存もする')
    a2 = sub.add_parser('rollback', help='入れた変更案を元に戻す')
    a2.add_argument('change_id')
    ns = ap.parse_args(argv)
    c = client or VyosClient()
    if ns.cmd == 'pending':
        items = c.pending()
        if not items:
            out.write('承認待ちはありません\n')
        for d in items:
            _show_change(d, out)
        return 0
    tty = inp.isatty() if isatty is None else isatty
    if not tty:
        out.write('キーボードのある端末で実行してください(人の確認が要るため、パイプや AI からは動きません)\n')
        return 2
    try:
        d = c.get_change(ns.change_id)
    except VyosError as e:
        out.write(f'エラー: {e}\n')
        return 1
    _show_change(d, out)
    verb = '入れ' if ns.cmd == 'approve' else '戻し'
    out.write(f'{verb}ます。よければ変更案の ID ({d["id"]}) をもう一度打ってください: ')
    out.flush()
    typed = (inp.readline() or '').strip()
    if typed != d['id']:
        out.write('ID が違うので止めました\n')
        return 1
    try:
        if ns.cmd == 'approve':
            r = c.apply(d['id'], approve=True, save=ns.save, who='human-cli')
            out.write('入れました\n')
            for k, mark in (('added', '+'), ('removed', '-')):
                for ln in r.get('diff', {}).get(k, []):
                    out.write(f'  {mark} {ln}\n')
        else:
            c.rollback(d['id'], approve=True, who='human-cli')
            out.write('元に戻しました\n')
    except VyosError as e:
        out.write(f'エラー: {e}\n')
        return 1
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ('approve', 'rollback', 'pending'):
        return human(argv)
    argparse.ArgumentParser(description='VyOS 操作の MCP サーバー(stdio)。設定は NIRVANA_VYOS_* の環境変数。'
                                        '人の承認は approve <ID> / rollback <ID> / pending').parse_args(argv)
    real_out = sys.stdout
    sys.stdout = sys.stderr       # stdout は JSON-RPC 専用
    Server(out=real_out).serve()
    return 0


if __name__ == '__main__':
    sys.exit(main())
