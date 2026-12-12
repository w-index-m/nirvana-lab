"""NX-API(Nexus の HTTP API)の要求の読み取りと応答の組み立て。

実機の NX-API は `feature nxapi` を入れると HTTP(S) の /ins で待ち受け、次の2つの形式を受け付ける。
  - ins_api 形式(Content-Type: application/json)
      {"ins_api": {"version": "1.0", "type": "cli_show", "chunk": "0", "sid": "1",
                   "input": "show version ;show clock", "output_format": "json"}}
  - JSON-RPC 形式(Content-Type: application/json-rpc)
      [{"jsonrpc": "2.0", "method": "cli", "params": {"cmd": "show version", "version": 1}, "id": 1}]

このエミュレータは1プロセスで複数装置を扱うため、URL は /ins/{device_id} にしている
(実機は装置の IP で区別するので /ins だけ)。

出力は CLI の表示そのもの(テキスト)を返す。実機の cli_show / method "cli" は
コマンドごとに構造化した JSON(TABLE_xxx/ROW_xxx)を返すが、それは再現していない。
"""
from typing import Any, Awaitable, Callable, List, Optional, Tuple

RunFn = Callable[[str], Awaitable[str]]

_SHOW_TYPES = ('cli_show', 'cli_show_ascii', 'cli_show_array')
_CONF_TYPES = ('cli_conf',)
_JSONRPC_METHODS = ('cli', 'cli_ascii', 'cli_array')


def split_commands(text: str) -> List[str]:
    """"show version ;show clock" のように ' ;' 区切りで並んだコマンドを分ける"""
    return [c.strip() for c in (text or '').split(';') if c.strip()]


def is_cli_error(output: str) -> bool:
    """CLI がエラーを返したか(NX-OS/IOS の "% Invalid ..." 形式)"""
    return (output or '').lstrip().startswith('%')


def _ins_output(cmd: str, out: str) -> dict:
    if is_cli_error(out):
        return {'input': cmd, 'clierror': out, 'msg': 'Input CLI command error', 'code': '400'}
    return {'input': cmd, 'msg': 'Success', 'code': '200', 'body': out}


async def handle_ins_api(req: dict, run_show: RunFn, run_conf: Callable[[List[str]], Awaitable[List[str]]]
                         ) -> Tuple[int, dict]:
    """ins_api 形式の要求を処理して (HTTP ステータス, 応答) を返す"""
    ins = req.get('ins_api') if isinstance(req, dict) else None
    if not isinstance(ins, dict):
        return 400, {'ins_api': {'outputs': {'output': {
            'msg': 'Request format is invalid: "ins_api" is missing', 'code': '400'}}}}
    typ = str(ins.get('type', ''))
    cmds = split_commands(str(ins.get('input', '')))
    if typ not in _SHOW_TYPES + _CONF_TYPES:
        return 400, {'ins_api': {'type': typ, 'version': ins.get('version', '1.0'), 'sid': 'eoc',
                                 'outputs': {'output': {'msg': f'Invalid type: {typ}', 'code': '400'}}}}
    if not cmds:
        return 400, {'ins_api': {'type': typ, 'version': ins.get('version', '1.0'), 'sid': 'eoc',
                                 'outputs': {'output': {'msg': 'Input CLI command is empty', 'code': '400'}}}}
    outputs = []
    if typ in _CONF_TYPES:
        for cmd, out in zip(cmds, await run_conf(cmds)):
            o = _ins_output(cmd, out)
            if o['code'] == '200':
                o['body'] = {}          # 実機の cli_conf は成功時に空の body を返す
            outputs.append(o)
    else:
        for cmd in cmds:
            if not cmd.lower().startswith('show'):
                outputs.append({'input': cmd, 'msg': 'Input CLI command error', 'code': '400',
                                'clierror': '% cli_show only accepts show commands'})
                continue
            outputs.append(_ins_output(cmd, await run_show(cmd)))
    return 200, {'ins_api': {'type': typ, 'version': ins.get('version', '1.0'), 'sid': 'eoc',
                             'outputs': {'output': outputs[0] if len(outputs) == 1 else outputs}}}


async def handle_jsonrpc(req: Any, run_show: RunFn, run_conf: Callable[[List[str]], Awaitable[List[str]]]
                         ) -> Tuple[int, Any]:
    """JSON-RPC 形式の要求(1件または配列)を処理する。

    show で始まるコマンドは show として、それ以外は設定モードで順に実行する(実機と同じ)。
    """
    single = isinstance(req, dict)
    items = [req] if single else req
    if not isinstance(items, list) or not items:
        return 400, _rpc_err(None, -32600, 'Invalid request')
    results = []
    conf_batch: List[Tuple[int, str, Any]] = []

    async def flush():
        if not conf_batch:
            return
        outs = await run_conf([c for _, c, _ in conf_batch])
        for (pos, cmd, rid), out in zip(conf_batch, outs):
            results[pos] = (_rpc_err(rid, -32602, 'Invalid params', out) if is_cli_error(out)
                            else {'jsonrpc': '2.0', 'result': None, 'id': rid})
        conf_batch.clear()

    for it in items:
        rid = it.get('id') if isinstance(it, dict) else None
        if not isinstance(it, dict) or it.get('jsonrpc') != '2.0' or it.get('method') not in _JSONRPC_METHODS:
            results.append(_rpc_err(rid, -32600, 'Invalid request'))
            continue
        cmd = str((it.get('params') or {}).get('cmd', '')).strip()
        if not cmd:
            results.append(_rpc_err(rid, -32602, 'Invalid params'))
            continue
        if cmd.lower().startswith('show'):
            await flush()
            out = await run_show(cmd)
            if is_cli_error(out):
                results.append(_rpc_err(rid, -32602, 'Invalid params', out))
            elif it['method'] == 'cli_ascii':
                results.append({'jsonrpc': '2.0', 'result': {'msg': out}, 'id': rid})
            else:
                results.append({'jsonrpc': '2.0', 'result': {'body': out}, 'id': rid})
        else:
            results.append(None)
            conf_batch.append((len(results) - 1, cmd, rid))
    await flush()
    return 200, (results[0] if single else results)


def _rpc_err(rid, code: int, message: str, data: Optional[str] = None) -> dict:
    err = {'code': code, 'message': message}
    if data:
        err['data'] = {'msg': data}
    return {'jsonrpc': '2.0', 'error': err, 'id': rid}
