"""エッジ監視(engine/edge_watch.py、/cyber-view の EDGE)。外のサイトには出ず、手元の HTTP サーバーで確かめる"""
import http.server
import os
import sys
import threading
import time

import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
from engine import edge_watch as E  # noqa: E402

AKAMAI = {'Server': 'AkamaiGHost', 'X-Cache': 'TCP_MEM_HIT from a23-45-67-89.deploy.akamaitechnologies.com (AkamaiGHost/11.6) (-)'}


@pytest.fixture()
def site():
    """応答の番号とヘッダーを差し替えられる、手元の「エッジ」"""
    made = []

    def make(status=200, headers=None):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                srv.seen.append((self.path, dict(self.headers)))
                self.send_response_only(srv.status)
                for k, v in srv.extra.items():
                    self.send_header(k, v)
                self.send_header('Content-Length', '2')
                self.end_headers()
                self.wfile.write(b'ok')

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
        srv.status, srv.extra, srv.seen = status, headers or {}, []
        srv.url = f'http://127.0.0.1:{srv.server_address[1]}/p?token=abc'
        srv.addr = f'127.0.0.1:{srv.server_address[1]}'
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        made.append(srv)
        return srv
    yield make
    for s in made:
        s.shutdown()
        s.server_close()


def _res(ok=True, status=200, ttfb=50.0, cache=None, cert=None, error=None, kind=None):
    r = {k: None for k in ('dns_ms', 'connect_ms', 'tls_ms', 'wait_ms', 'recv_ms', 'total_ms', 'ip', 'issuer', 'location')}
    r.update(E.parse_edge([]))
    r.update(ok=ok, status=status, ttfb_ms=ttfb, cache=cache, cache_raw=cache, cert_days=cert, error=error, error_kind=kind, via_proxy=False)
    return r


def _watch(**kw):
    fired, notes = [], []
    w = E.EdgeWatch(fire=lambda rule, key, name, d, now: fired.append((rule, d)), note=lambda n, t, now: notes.append(t), **kw)
    w.set_targets([{'name': 'S', 'url': 'https://www.example.com/a?key=secret'}])
    return w, w.targets[0], fired, notes


@pytest.mark.parametrize('headers,cdn,pop,cache', [
    ([('Server', 'cloudflare'), ('CF-RAY', 'a6eadbfebf46fced-NRT'), ('cf-cache-status', 'HIT')], 'Cloudflare', 'NRT', 'hit'),
    ([('Server', 'cloudflare'), ('CF-RAY', 'a6-ORD'), ('cf-cache-status', 'DYNAMIC')], 'Cloudflare', 'ORD', 'none'),
    ([('X-Served-By', 'cache-iad-1-IAD, cache-chi-2-CHI'), ('X-Cache', 'MISS, HIT')], 'Fastly', 'CHI', 'hit'),
    ([('X-Cache', 'Miss from cloudfront'), ('X-Amz-Cf-Pop', 'NRT57-C1'), ('X-Amz-Cf-Id', 'x')], 'CloudFront', 'NRT', 'miss'),
    (list(AKAMAI.items()), 'Akamai', 'a23-45-67-89', 'hit'),
    ([('Server-Timing', 'cdn-cache; desc=MISS, edge; dur=8, origin; dur=40'), ('Akamai-GRN', '0.1')], 'Akamai', None, 'miss'),
    ([('Cache-Status', 'ExampleCache; hit; ttl=30')], None, None, 'hit'),
    ([('Server', 'nginx')], None, None, None)])
def test_reads_cdn_pop_and_cache_from_headers(headers, cdn, pop, cache):
    r = E.parse_edge(headers)
    assert (r['cdn'], r['pop'], r['cache']) == (cdn, pop, cache)


def test_probe_measures_real_http(site):
    s = site(headers=AKAMAI)
    r = E.probe(s.url)
    assert r['ok'] and r['status'] == 200 and r['cdn'] == 'Akamai' and r['ip'] == '127.0.0.1'
    assert r['ttfb_ms'] > 0 and r['total_ms'] >= r['ttfb_ms'] and r['tls_ms'] is None
    assert s.seen[0][0] == '/p?token=abc'


def test_connection_refused_and_dns_failure_are_told_apart(site, monkeypatch):
    s = site()
    s.shutdown()
    s.server_close()
    assert E.probe(s.url)['error_kind'] == 'connect'

    def nx(*a, **k):
        raise OSError('Name or service not known')
    monkeypatch.setattr(E.socket, 'getaddrinfo', nx)
    monkeypatch.setattr(E, '_proxy_for', lambda *a: None)
    r = E.probe('https://no.example/')
    assert r['error_kind'] == 'dns' and E.verdict(r)[0] == 'site'


def test_origin_comparison_tells_which_side(site):
    edge, origin = site(503), site(200)
    r, o = E.probe(edge.url), E.probe(edge.url, origin=origin.addr)
    assert origin.seen[0][1]['Host'] == edge.addr          # オリジンにも元のサイト名で聞く
    assert E.verdict(r, o)[0] == 'edge'
    origin.status = 500
    assert E.verdict(r, E.probe(edge.url, origin=origin.addr))[0] == 'origin'
    edge.status = 200
    assert E.verdict(E.probe(edge.url), E.probe(edge.url, origin=origin.addr))[0] == 'origin'


def test_lab_refuses_private_addresses(site):
    s = site()
    r = E.probe(s.url.replace(s.addr.split(':')[1], '80'), allow_private=False)
    assert r['error_kind'] == 'blocked' and not s.seen
    assert E.probe(s.url, allow_private=False)['error_kind'] == 'blocked'      # 80/443 等のほかのポートも断る
    assert E.probe('http://169.254.169.254/latest/meta-data/', allow_private=False)['error_kind'] == 'blocked'


def test_down_needs_two_failures_and_recovery_is_noted():
    w, t, fired, notes = _watch()
    bad = _res(ok=False, status=None, ttfb=None, error='接続できない', kind='connect')
    w.add(t, _res())
    w.add(t, bad)
    assert not fired
    w.add(t, bad)
    w.add(t, bad)
    assert [f[0] for f in fired] == ['edge_down'] and w.health()['state'] == 'crit'
    w.add(t, _res())
    assert len(notes) == 1 and '戻った' in notes[0] and w.health()['state'] == 'ok'


def test_slow_cert_and_lost_cache_warn_once():
    w, t, fired, _ = _watch(slow_ms=300)
    for _i in range(4):
        w.add(t, _res(ttfb=900.0))
    w.add(t, _res(cert=5.0))
    w.add(t, _res(cert=4.9))
    for _i in range(3):
        w.add(t, _res(cache='hit'))
    for _i in range(6):
        w.add(t, _res(cache='miss'))
    assert [f[0] for f in fired] == ['edge_slow', 'edge_cert', 'edge_cache']
    assert w.snapshot()['targets'][0]['state'] == 'warn'


def test_never_cached_page_does_not_warn():
    w, t, fired, _ = _watch()
    for _i in range(10):
        w.add(t, _res(cache='miss'))
    assert not fired


def test_refused_by_waf_is_a_caution_not_an_outage_colour():
    w, t, _f, _n = _watch()
    w.add(t, _res(ok=False, status=403, error='HTTP 403', kind='http'))
    assert w.snapshot()['targets'][0]['state'] == 'warn'


def test_target_text_and_query_is_not_shown():
    ts = E.parse_targets('会社|https://a.example/x?key=1|203.0.113.9, b.example\nC|c.example/p')
    assert [(t['name'], t['url'], t['origin']) for t in ts] == [
        ('会社', 'https://a.example/x?key=1', '203.0.113.9'), ('', 'https://b.example', ''), ('C', 'https://c.example/p', '')]
    w, t, _f, _n = _watch()
    assert 'secret' not in str(w.snapshot()) and 'secret' in w.text()
    for bad in ('ftp://a/', 'https://u:p@a/', 'https://a/ b', 'https://a:99999/'):
        with pytest.raises(ValueError):
            E.check_target({'url': bad})
    with pytest.raises(ValueError):
        w.set_targets([{'url': f'https://a{i}.example/'} for i in range(E.MAX_TARGETS + 1)])


def test_stop_then_start_keeps_measuring(site):
    s = site()
    w = E.EdgeWatch()
    w.set_targets([{'name': 'x', 'url': s.url}])
    w.start()
    w.stop()
    w.start()
    n, end = len(s.seen), time.time() + 5
    while time.time() < end and not (w.snapshot()['targets'][0]['last'] and len(s.seen) > n):
        time.sleep(0.05)
    assert w._thread.is_alive() and w.snapshot()['targets'][0]['state'] == 'ok'
    w.stop()


def test_lab_api_and_health(site, monkeypatch):
    import app as A
    from fastapi.testclient import TestClient
    from engine.edge_watch import watch
    monkeypatch.setattr(A, '_AUTH_DISABLED', True)
    monkeypatch.setattr(watch, 'allow_private', True)
    s, c = site(headers=AKAMAI), TestClient(A.app)
    A._edge_init()
    assert c.post('/api/edge/config', json={'text': 'ftp://x/'}).status_code == 400
    try:
        assert c.post('/api/edge/config', json={'text': f'手元|{s.url}'}).json()['can_config']
        end = time.time() + 5
        while time.time() < end and not c.get('/api/edge').json()['targets'][0]['last']:
            time.sleep(0.05)
        x = c.get('/api/edge').json()['targets'][0]
        assert x['last']['cdn'] == 'Akamai' and x['state'] == 'ok'
        cats = {k['key']: k for k in c.get('/api/traffic/health').json()['categories']}
        assert cats['edge']['summary'] == '1/1 正常'
    finally:
        c.post('/api/edge/config', json={'text': ''})
    assert 'edge' not in {k['key'] for k in c.get('/api/traffic/health').json()['categories']}


def test_setup_panel_check(site, monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(os.path.join(ROOT, 'cyber-view-standalone'))
    import setup_gui as G
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    assert not G.edge_check()[0]
    s = site(headers=AKAMAI)
    G.save_secrets({'NIRVANA_EDGE_URLS': f'会社サイト|{s.url}|{s.addr}'})
    ok, log = G.edge_check()
    assert ok and 'Akamai' in log and 'オリジン' in log and 'token=abc' not in log
    assert G.secrets_for_nirvana()['NIRVANA_EDGE_URLS']


def test_week_of_history_survives_a_restart(tmp_path):
    from engine.latency_history import LatencyHistory
    now, db = 1_800_000_000, tmp_path / 'h.db'
    h = LatencyHistory(db)
    for m in range(0, 9 * 1440, 10):                              # 9日ぶん(10分ごと)。失敗は1回だけ
        t = now - m * 60
        h.add('a', None if m == 60 else 20.0, 5.0, now=t)
    h.add('a', 300.0, 7.0, now=now - 3 * 86400)
    h.flush(now)
    q = LatencyHistory(db).query(['a', 'none'], 168, now=now)      # 開き直しても読める
    s = q['series']['a']
    assert q['step'] == 1800 and 330 <= len(s['points']) <= 338 and s['fail'] == 1 and s['max_ms'] == 300.0
    assert abs(s['max_t'] - (now - 3 * 86400)) <= 1800 and s['points'][0][0] >= now - 169 * 3600
    assert q['series']['none']['n'] == 0 and q['series']['none']['ok_rate'] is None
    assert LatencyHistory(db).query(['a'], 1, now=now)['step'] == 60
    old = LatencyHistory(db)._open().execute('SELECT MIN(t) FROM latency').fetchone()[0]
    assert old >= now - 8 * 86400 - 60                              # 8日より前は消える


def test_history_failure_does_not_stop_measuring(tmp_path):
    from engine.latency_history import LatencyHistory
    h = LatencyHistory(tmp_path / 'no' / 'such' / 'h.db', flush_every=0)
    h.add('a', 1.0)
    assert '保存できません' in h.error
    (tmp_path / 'no' / 'such').mkdir(parents=True)
    h.flush()
    assert h.error is None and h.query(['a'], 1)['series']['a']['n'] == 1


def test_watch_records_history_without_the_url(tmp_path):
    from engine.latency_history import LatencyHistory, view
    w, t, _f, _n = _watch()
    w.history = LatencyHistory(tmp_path / 'h.db')
    w.add(t, _res(ttfb=40.0))
    w.add(t, _res(ok=False, status=503, ttfb=5.0, error='HTTP 503', kind='http'))
    v = view(w.history, w.history_targets(), 1)
    assert [(r['name'], r['n'], r['fail'], r['avg_ms']) for r in v['rows']] == [('S', 2, 1, 40.0)]
    raw = (tmp_path / 'h.db').read_bytes()
    assert b'secret' not in raw and b'example.com' not in raw


def test_cloud_button_adds_once_and_keeps_existing(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(os.path.join(ROOT, 'cyber-view-standalone'))
    import setup_gui as G
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    G.save_secrets({'NIRVANA_EDGE_URLS': '会社|https://a.example/|203.0.113.9'})
    assert G.edge_add_cloud()[0]
    v = G.load_secrets()['NIRVANA_EDGE_URLS']
    assert v.startswith('会社|https://a.example/|203.0.113.9,AWS 東京|') and len(E.parse_targets(v)) == 5
    assert 'もう入っています' in G.edge_add_cloud()[1] and G.load_secrets()['NIRVANA_EDGE_URLS'] == v
    assert G.edge_add_cloud('Azure')[0] and G.edge_add_cloud('Google Cloud')[0] and not G.edge_add_cloud('X')[0]
    ts = [E.check_target(t) for t in E.parse_targets(G.load_secrets()['NIRVANA_EDGE_URLS'])]
    assert len(ts) == 13 and [t['name'] for t in ts if '東京' in t['name']] == ['AWS 東京', 'Azure 東京', 'GCP 東京']


def test_standalone_keeps_wan_probe_history(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(os.path.join(ROOT, 'cyber-view-standalone'))
    monkeypatch.delenv('NETLAB_LATENCY_DB', raising=False)
    from cvs import config, collector, security
    from cvs.latency_history import view
    cfg = config.validate({'devices': [{'id': 'a', 'hostname': 'A', 'interfaces': [{'name': 'e0'}]}], 'links': [],
                           'sources': {'wan_probe': [{'name': '本社', 'target': '10.0.0.1'}]}, '_dir': str(tmp_path)})
    c = collector.Collector(cfg)
    monkeypatch.setattr(security, 'ping', lambda t: (12.5, 0.0))
    c.sec.probe_tick()
    r = view(c.sec.history, c.sec.history_targets(), 1)['rows'][0]
    assert (r['name'], r['kind'], r['avg_ms']) == ('本社', 'wan', 12.5) and (tmp_path / 'latency_history.db').exists()


def test_slower_than_usual_warns_even_below_the_fixed_line(tmp_path):
    from engine.latency_history import LatencyHistory
    now = 1_800_000_000
    h = LatencyHistory(tmp_path / 'h.db')
    w, t, fired, _n = _watch()
    w.history, sid = h, w.history_targets()[0]['id']
    for m in range(1, 50):
        h.add(sid, 30.0, now=now - m * 60)
    h.flush(now)
    for i in range(3):
        w.add(t, _res(ttfb=300.0), now=now + i)
    assert not fired and h.usual(sid, now) is None                 # まだ 60 分ぶん無いので、普段は決めない
    for m in range(50, 3000):
        h.add(sid, 900.0 if m % 20 == 0 else 30.0, now=now - m * 60)
    h.flush(now)
    now += 700                                                      # 計算し直す間隔を過ぎた
    w.add(t, _res(ttfb=95.0), now=now)                              # 3倍だが 100ms 未満の差
    assert w.snapshot()['targets'][0]['usual_ms'] == 30.0 and w.snapshot()['targets'][0]['state'] == 'ok'
    for i in range(4):
        w.add(t, _res(ttfb=300.0), now=now + i)
    assert [f[0] for f in fired] == ['edge_slow'] and '普段は 30ms' in fired[0][1]
    w.add(t, _res(ttfb=31.0), now=now + 9)
    assert w.snapshot()['targets'][0]['state'] == 'ok'


def test_cloud_endpoint_answering_4xx_counts_as_reached(site, monkeypatch):
    s = site(404)
    assert not E.probe(s.url)['ok']                       # ふつうのサイトの 404 は失敗のまま
    monkeypatch.setitem(E.CLOUD_OF, s.url, 'Azure')
    r = E.probe(s.url)
    assert r['ok'] and r['status'] == 404 and '届いた' in E.summary_line('Azure 東京', r, s.url)
    w, t, fired, _n = _watch()
    w.set_targets([{'name': 'Azure 東京', 'url': s.url}])
    w.add(w.targets[0], r)
    x = w.snapshot()['targets'][0]
    assert x['cloud'] == 'Azure' and x['state'] == 'ok' and not x['issues']
    s.status = 503                                        # クラウド側の障害は失敗
    assert not E.probe(s.url)['ok']


def test_far_cloud_region_is_judged_by_its_usual_not_the_one_second_line():
    w, _t, fired, _n = _watch()
    w.set_targets(E.CLOUD_TARGETS['Azure'])
    t = w.targets[3]
    for _i in range(4):
        w.add(t, _res(ttfb=1200.0))
    assert not fired
    for _i in range(3):
        w.add(t, _res(ttfb=3200.0))
    assert [f[0] for f in fired] == ['edge_slow']
