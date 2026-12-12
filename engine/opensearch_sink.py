"""
ニルヴァーナ自身のログ(アプリのエラー・API の呼び出し記録)を OpenSearch / Elasticsearch に送る。
あわせて、OpenSearch に貯めた装置の syslog を AI 解析用に取り出す。

使い方(どちらも環境変数で有効にする。未設定なら何もしない):
  NIRVANA_OPENSEARCH_URL=http://127.0.0.1:9200   送り先(Elasticsearch でも同じ _bulk API で受かる)
  NIRVANA_OPENSEARCH_APP_INDEX=nirvana-app        アプリのログの索引名の頭(既定 nirvana-app → nirvana-app-YYYY.MM.DD)
  NIRVANA_OPENSEARCH_SYSLOG_INDEX=nirvana-syslog  装置 syslog を取り出す索引名の頭(既定 nirvana-syslog)
  NIRVANA_OPENSEARCH_USER / NIRVANA_OPENSEARCH_PASSWORD  Basic 認証が要るとき

送るもの:
  - Python の logging(root と uvicorn.error)の WARNING 以上。例外は traceback も付ける
  - uvicorn.access の API 呼び出し記録(client / method / path / status)
送信は別スレッドでまとめて(_bulk)行い、届かなくてもアプリは止めない(標準エラーに1回だけ知らせる)。
"""
import base64
import json
import logging
import os
import queue
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from datetime import datetime, timezone


def _headers(env):
    h = {'Content-Type': 'application/json'}
    user, pw = env.get('NIRVANA_OPENSEARCH_USER'), env.get('NIRVANA_OPENSEARCH_PASSWORD')
    if user:
        h['Authorization'] = 'Basic ' + base64.b64encode(f'{user}:{pw or ""}'.encode()).decode()
    return h


def record_to_doc(record):
    """logging.LogRecord → 索引に入れる1件。uvicorn.access は項目に分ける"""
    doc = {
        '@timestamp': datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
        'service': 'nirvana', 'logger': record.name, 'level': record.levelname, 'level_no': record.levelno,
        'module': record.module, 'func': record.funcName, 'line': record.lineno,
    }
    if record.name == 'uvicorn.access' and isinstance(record.args, tuple) and len(record.args) >= 5:
        client, method, path, _ver, status = record.args[:5]
        doc.update({'kind': 'access', 'client': str(client), 'method': str(method), 'path': str(path),
                    'status': int(status) if str(status).isdigit() else status,
                    'message': f'{method} {path} {status}'})
    else:
        doc['kind'] = 'app'
        try:
            doc['message'] = record.getMessage()
        except Exception:  # noqa: BLE001
            doc['message'] = str(record.msg)
    if record.exc_info:
        doc['exception'] = ''.join(traceback.format_exception(*record.exc_info))[-8000:]
    return doc


class OpenSearchLogHandler(logging.Handler):
    def __init__(self, url, prefix='nirvana-app', env=None, flush_sec=2.0, max_queue=5000):
        super().__init__()
        self.url, self.prefix = url.rstrip('/'), prefix
        self.headers = _headers(env if env is not None else os.environ)
        self.q = queue.Queue(maxsize=max_queue)
        self.flush_sec, self.sent, self.dropped, self._warned = flush_sec, 0, 0, False
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._loop, name='opensearch-log', daemon=True)
        self._t.start()

    def emit(self, record):
        if record.name.startswith('urllib3') or threading.current_thread() is self._t:
            return                                    # 送信そのもののログで輪にならないように
        try:
            self.q.put_nowait(record_to_doc(record))
        except queue.Full:
            self.dropped += 1
        except Exception:  # noqa: BLE001
            self.handleError(record)

    def _take(self):
        docs = []
        while len(docs) < 500:
            try:
                docs.append(self.q.get_nowait())
            except queue.Empty:
                break
        return docs

    def flush_now(self):
        docs = self._take()
        if not docs:
            return 0
        lines = []
        for d in docs:
            lines.append(json.dumps({'index': {'_index': f"{self.prefix}-{d['@timestamp'][:10].replace('-', '.')}"}}))
            lines.append(json.dumps(d, ensure_ascii=False, default=str))
        req = urllib.request.Request(self.url + '/_bulk', data=('\n'.join(lines) + '\n').encode(), method='POST',
                                     headers={**self.headers, 'Content-Type': 'application/x-ndjson'})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                res = json.loads(r.read() or b'{}')
            bad = sum(1 for i in res.get('items', []) if i.get('index', {}).get('error'))
            self.sent += len(docs) - bad
            self.dropped += bad
        except Exception as e:  # noqa: BLE001 - 届かなくてもアプリは止めない
            self.dropped += len(docs)
            if not self._warned:
                self._warned = True
                print(f'[opensearch] アプリのログを送れません({self.url}): {e}', file=sys.stderr)
        return len(docs)

    def _loop(self):
        while not self._stop.wait(self.flush_sec):
            self.flush_now()

    def close(self):
        self._stop.set()
        self.flush_now()
        super().close()


_installed = []


def install_from_env(env=None):
    """NIRVANA_OPENSEARCH_URL があれば、アプリのログを OpenSearch へ送る handler を付ける。付けたら handler を返す"""
    env = env if env is not None else os.environ
    url = env.get('NIRVANA_OPENSEARCH_URL')
    if not url or _installed:
        return _installed[0] if _installed else None
    h = OpenSearchLogHandler(url, env.get('NIRVANA_OPENSEARCH_APP_INDEX', 'nirvana-app'), env)
    h.setLevel(logging.INFO)
    for name, level in (('', logging.WARNING), ('uvicorn.error', logging.WARNING), ('uvicorn.access', logging.INFO)):
        lg = logging.getLogger(name)
        lg.addHandler(h)
        if lg.level == logging.NOTSET or lg.level > level:
            lg.setLevel(level)
    # root は WARNING 以上だけ。access(INFO)は uvicorn.access に付けた分で拾う
    h.addFilter(lambda r: r.name == 'uvicorn.access' or r.levelno >= logging.WARNING)
    _installed.append(h)
    return h


def fetch_syslog_rows(start_ts, end_ts, env=None, size=1000, host=None):
    """OpenSearch の装置 syslog(nirvana-syslog-*)を、log_ai が読む形 [{'t','host','sev','msg'}] で返す"""
    env = env if env is not None else os.environ
    url = env.get('NIRVANA_OPENSEARCH_URL')
    if not url:
        raise RuntimeError('NIRVANA_OPENSEARCH_URL が設定されていません')
    prefix = env.get('NIRVANA_OPENSEARCH_SYSLOG_INDEX', 'nirvana-syslog')
    flt = [{'range': {'@timestamp': {'gte': int(start_ts * 1000), 'lte': int(end_ts * 1000), 'format': 'epoch_millis'}}}]
    if host:
        flt.append({'term': {'host': host}})
    body = {'size': max(1, min(5000, int(size))), 'sort': [{'@timestamp': 'asc'}], 'query': {'bool': {'filter': flt}}}
    req = urllib.request.Request(url.rstrip('/') + f'/{prefix}-*/_search', data=json.dumps(body).encode(),
                                 headers=_headers(env), method='POST')
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'OpenSearch HTTP {e.code}: {e.read().decode("utf-8", "replace")[:200]}') from None
    rows = []
    for h in res.get('hits', {}).get('hits', []):
        s = h.get('_source', {})
        try:
            t = datetime.fromisoformat(str(s.get('@timestamp')).replace('Z', '+00:00')).timestamp()
        except ValueError:
            t = time.time()
        rows.append({'t': t, 'host': s.get('host') or s.get('source_ip') or '?', 'sev': s.get('severity', 6),
                     'msg': s.get('message', '')})
    return rows
