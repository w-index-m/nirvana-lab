"""
ニルヴァーナ自身のログを OpenSearch へ送る(engine/opensearch_sink.py)と、ログの日本語化(log_ai.explain_ja,
/api/ai/logs/explain)。OpenSearch と AI は手元で立てた代役で確かめる(外には出ない)。
"""
import json
import logging
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ['NETLAB_AUTH_DISABLE'] = '1'

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
import app as A  # noqa: E402
from engine import log_ai, opensearch_sink  # noqa: E402


class FakeOpenSearch:
    """_bulk を受けて覚え、_search には決まった syslog を返す"""
    def __init__(self):
        self.bulk = []
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()
                if self.path == '/_bulk':
                    lines = [json.loads(x) for x in body.strip().split('\n')]
                    fake.bulk += lines[1::2]
                    out = {'errors': False, 'items': [{'index': {'status': 201}} for _ in lines[1::2]]}
                else:
                    fake.search_path = self.path
                    fake.search_body = json.loads(body)
                    out = {'hits': {'hits': [
                        {'_source': {'@timestamp': '2026-12-12T05:52:34+00:00', 'host': 'CAT2', 'severity': 4,
                                     'message': '%LINK-3-UPDOWN: Interface GigabitEthernet1/0/1, changed state to down'}},
                        {'_source': {'@timestamp': '2026-12-12T05:53:12+00:00', 'host': 'CAT1', 'severity': 4,
                                     'message': '%OSPF-5-ADJCHG: Process 1, Nbr 10.70.13.2 on GigabitEthernet1/0/3 from FULL to DOWN, Neighbor Down: Dead timer expired'}},
                    ]}}
                data = json.dumps(out).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.srv = HTTPServer(('127.0.0.1', 0), H)
        self.url = f'http://127.0.0.1:{self.srv.server_port}'
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


@pytest.fixture()
def fake_os():
    f = FakeOpenSearch()
    yield f
    f.srv.shutdown()


def test_handler_ships_errors_and_access_records(fake_os):
    h = opensearch_sink.OpenSearchLogHandler(fake_os.url, 'nirvana-app', env={}, flush_sec=3600)
    lg = logging.getLogger('nirvana.test')
    lg.addHandler(h)
    try:
        try:
            1 / 0
        except ZeroDivisionError:
            lg.exception('API でエラー')
        acc = logging.LogRecord('uvicorn.access', logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
                                ('127.0.0.1:5000', 'GET', '/api/devices', '1.1', 500), None)
        h.handle(acc)
        assert h.flush_now() == 2
    finally:
        lg.removeHandler(h)
        h.close()
    err, acc_doc = fake_os.bulk
    assert err['kind'] == 'app' and err['level'] == 'ERROR' and 'ZeroDivisionError' in err['exception']
    assert acc_doc == {**acc_doc, 'kind': 'access', 'method': 'GET', 'path': '/api/devices', 'status': 500}
    assert h.sent == 2 and h.dropped == 0


def test_handler_never_breaks_app_when_unreachable():
    h = opensearch_sink.OpenSearchLogHandler('http://127.0.0.1:9', 'nirvana-app', env={}, flush_sec=3600)
    h.handle(logging.LogRecord('x', logging.ERROR, __file__, 1, 'boom', None, None))
    assert h.flush_now() == 1 and h.dropped == 1 and h.sent == 0
    h.close()


def test_fetch_syslog_rows(fake_os):
    rows = opensearch_sink.fetch_syslog_rows(1_000, 2_000, env={'NIRVANA_OPENSEARCH_URL': fake_os.url}, host='CAT1')
    assert fake_os.search_path == '/nirvana-syslog-*/_search'
    assert {'term': {'host': 'CAT1'}} in fake_os.search_body['query']['bool']['filter']
    assert rows[0]['host'] == 'CAT2' and rows[1]['sev'] == 4 and 'Dead timer' in rows[1]['msg']
    with pytest.raises(RuntimeError):
        opensearch_sink.fetch_syslog_rows(1, 2, env={})


LINES = ['05:52:34 CAT2 %LINK-3-UPDOWN: Interface GigabitEthernet1/0/1, changed state to down',
         '05:53:12 CAT1 %OSPF-5-ADJCHG: Process 1, Nbr 10.70.13.2 from FULL to DOWN, Dead timer expired']


def test_explain_ja_without_ai_fails_clearly_with_request():
    with pytest.raises(log_ai.AINotConfigured) as e:
        log_ai.explain_ja(LINES, env={})
    assert 'AI が設定されていない' in str(e.value)
    assert e.value.request['user'].startswith('[0] 05:52:34 CAT2')


def test_explain_ja_with_ai_redacts_and_restores_ips():
    seen = {}

    def ask(cfg, text, system=None, schema=None):
        seen.update(text=text, system=system, schema=schema)
        return {'overview': 'IP_1 との OSPF が切れた', 'items': [
            {'index': 0, 'ja': 'インタフェース GigabitEthernet1/0/1 がダウン', 'meaning': 'リンク断', 'level': '異常'},
            {'index': 1, 'ja': '隣接 IP_1 が FULL から DOWN(Dead タイマー満了)', 'meaning': 'Hello が届かない', 'level': '異常'},
        ]}, 'stub-model'
    out = log_ai.explain_ja(LINES, env={'ANTHROPIC_API_KEY': 'x'}, ask=ask)
    assert '10.70.13.2' not in seen['text'] and 'IP_1' in seen['text']
    assert seen['schema'] is log_ai.EXPLAIN_SCHEMA and '日本語' in seen['system']
    assert out['provider'] == 'claude' and out['model'] == 'stub-model'
    assert out['items'][1]['ja'] == '隣接 10.70.13.2 が FULL から DOWN(Dead タイマー満了)'
    assert out['overview'].startswith('10.70.13.2') and out['items'][0]['level'] == '異常'


def test_explain_endpoint(monkeypatch, fake_os):
    for k in ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'NIRVANA_AI_KEY', 'GROQ_API_KEY', 'OPENAI_API_KEY',
              'OLLAMA_URL', 'NIRVANA_AI_PROVIDER'):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv('NIRVANA_OPENSEARCH_URL', fake_os.url)
    c = TestClient(A.app)
    r = c.post('/api/ai/logs/explain', json={'lines': LINES})
    assert r.status_code == 503 and r.json()['request']['lines'] == 2
    r = c.post('/api/ai/logs/explain', json={'source': 'opensearch', 'minutes': 10, 'dry_run': True})
    assert r.status_code == 200 and 'Dead timer expired' in r.json()['request']['user']
    r = c.post('/api/ai/logs/analyze', json={'source': 'opensearch', 'minutes': 10, 'use_ai': False})
    assert r.status_code == 200
    assert {f['title'] for f in r.json()['findings']} >= {'インタフェース断', 'OSPF 隣接断'}
