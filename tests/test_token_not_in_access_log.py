"""URL の ?token= がアクセスログに残らないこと、セッション確認がヘッダーで通ること。"""
import logging
import os
import sys

import pytest

import app as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _access_record(path):
    # uvicorn のアクセスログと同じ形: (client_addr, method, full_path, http_version, status_code)
    return logging.LogRecord('uvicorn.access', logging.INFO, __file__, 1,
                             '%s - "%s %s HTTP/%s" %d', ('127.0.0.1:5000', 'GET', path, '1.1', 200), None)


@pytest.mark.parametrize('flt', [A._HideTokenInAccessLog()])
def test_lab_filter_hides_token(flt):
    rec = _access_record('/ws/r1?token=abc.def-123&x=1')
    assert flt.filter(rec)
    msg = rec.getMessage()
    assert 'abc.def-123' not in msg and 'token=***' in msg and 'x=1' in msg


def test_lab_filter_is_installed_on_uvicorn_access():
    assert any(isinstance(f, A._HideTokenInAccessLog) for f in logging.getLogger('uvicorn.access').filters)


def test_standalone_filter_hides_token():
    sys.path.insert(0, os.path.join(ROOT, 'cyber-view-standalone'))
    import server as sa_server
    rec = _access_record('/?token=secret123')
    assert sa_server.HideTokenInAccessLog().filter(rec)
    assert 'secret123' not in rec.getMessage()


def test_session_refresh_accepts_header(monkeypatch):
    from fastapi.testclient import TestClient
    c = TestClient(A.app)
    tok = A._new_token()
    r = c.get('/api/session/refresh', headers={'X-Session-Token': tok})
    assert r.status_code == 200 and r.json()['ok'] is True
    # 古い画面のため URL でも受け付ける
    assert c.get('/api/session/refresh', params={'token': tok}).json()['ok'] is True
    assert c.get('/api/session/refresh', headers={'X-Session-Token': 'bad'}).status_code == 401


def test_index_page_sends_refresh_token_in_header():
    with open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8') as f:
        html = f.read()
    assert '/api/session/refresh?token=' not in html
