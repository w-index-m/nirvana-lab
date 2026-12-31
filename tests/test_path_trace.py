"""途中の経路の遅延(engine/path_trace.py)"""
import os
import shutil
import subprocess
import sys
import time

import pytest

sys.path[:0] = [os.path.join(os.path.dirname(__file__), '..'), os.path.dirname(__file__)]
from engine import path_trace as P  # noqa: E402
from path_lab import own_process  # noqa: E402


def _hops(*ms):
    return [{'ttl': i + 1, 'ips': [] if m is None else [f'10.0.0.{i + 1}'], 'sent': 5, 'got': 0 if m is None else 5, 'ms': m, 'best': m}
            for i, m in enumerate(ms)]


def test_finds_where_it_gets_slow_and_ignores_a_lazy_router():
    h = _hops(1, 5, 90, 6, 60, 61)                 # 3段目は返事が遅いだけ(次が速い)。本当に遅いのは 4→5 段目
    r = P.analyze(h)
    assert r['slow_ttl'] == 5 and r['total_ms'] == 61
    assert [x['step'] for x in h] == [1, 4, 1, 0, 54, 1] and h[4]['from_ttl'] == 4


def test_silent_hop_is_reported_as_a_range():
    h = _hops(1, None, None, 80)
    assert P.analyze(h)['slow_ttl'] == 4 and h[3]['from_ttl'] == 1 and h[1]['step'] is None


def test_evenly_growing_or_short_path_has_no_culprit():
    assert P.analyze(_hops(1, 3, 6, 9))['slow_ttl'] is None
    assert P.analyze(_hops(*range(10, 110, 10)))['slow_ttl'] is None
    assert P.analyze([])['slow_ttl'] is None


def test_trace_stops_when_nobody_answers_and_counts_replies():
    calls = []

    def silent(addr, port, ttls, timeout):
        calls.append(ttls)
        return {}
    r = P.trace('192.0.2.1', 443, method=('x', silent))
    assert not r['reached'] and r['hops'] == [] and len(calls) == 2

    def three(addr, port, ttls, timeout):
        return {t: ((addr if t >= 3 else f'10.0.0.{t}'), 5.0 * min(t, 3), t >= 3) for t in ttls if t != 2}
    r = P.trace('192.0.2.1', 443, method=('x', three))
    assert r['reached'] and [(h['ttl'], h['got'], h['sent']) for h in r['hops']] == [(1, 5, 5), (2, 0, 5), (3, 5, 5)]


def test_warns_only_when_a_section_is_slower_than_usual():
    fired = []
    w = P.PathWatch(lambda: [], None, fire=lambda *a: fired.append(a))
    t = {'key': 'k', 'name': 'S'}

    def run(*ms):
        h = _hops(*ms)
        w.add(t, {'reached': True, 'hops': h, **P.analyze(h)})
    for _i in range(7):
        run(1, 5, 120, 125)                         # いつも 3段目で +115ms(海外など)。普段どおりなので知らせない
    assert not fired and w.get('k')['worst_ttl'] is None
    run(1, 205, 320, 325)
    assert not fired                                # 1回だけでは知らせない
    run(1, 205, 320, 325)
    run(1, 205, 320, 325)
    assert len(fired) == 1 and fired[0][0] == 'path_slow' and '2段目(10.0.0.2)から先が +204ms(普段は +4ms)' in fired[0][3]
    assert w.get('k')['worst_ttl'] == 2


def test_error_is_kept_per_target_and_does_not_stop_the_rest():
    def resolve(host, port):
        if host == 'bad':
            raise OSError('名前が引けない')
        return ['::1', '192.0.2.1']
    seen = []

    def tracer(addr, port):
        seen.append(addr)
        h = _hops(1)
        h[0]['ips'] = []
        return {'reached': True, 'hops': h, **P.analyze(h)}
    w = P.PathWatch(lambda: [{'key': 'b', 'name': 'b', 'host': 'bad', 'port': 443}, {'key': 'g', 'name': 'g', 'host': 'ok', 'port': 443}],
                    resolve, tracer=tracer)
    w.run_once()
    assert '引けない' in w.get('b')['error'] and w.get('g')['reached'] and seen == ['192.0.2.1']


def _lab_ok():
    return sys.platform.startswith('linux') and os.geteuid() == 0 and os.path.exists('/dev/net/tun') and \
        os.system('ip netns add plchk >/dev/null 2>&1 && ip netns del plchk') == 0


@pytest.mark.skipif(not _lab_ok(), reason='root と network namespace が要る')
@own_process
def test_real_routers_with_a_slow_link_and_a_silent_router():
    """途中のルーターは 443 を開けていない。それでも TTL 切れの返事で段が見える"""
    from path_lab import PathLab, SV
    with PathLab(delay=0.03) as lab:
        r = lab.run_in('pc', lambda: P.trace(SV, 443, method=('tcp', P._round_tcp)))      # 宛先も閉じている(断られる = 着いた)
        assert r['reached'] and [h['ips'] for h in r['hops']] == [['10.77.1.2'], ['10.77.2.2'], ['10.77.3.2'], ['10.77.4.2'], [SV]]
        assert r['slow_ttl'] == 3 and 55 < r['hops'][2]['step'] < 120
        # 2段目は返事をしない設定に、4段目は UDP を遮断(ファイアウォール)
        os.system(f'ip netns exec {lab.ns("r2")} iptables -A OUTPUT -p icmp --icmp-type time-exceeded -j DROP')
        os.system(f'ip netns exec {lab.ns("r4")} iptables -A FORWARD -p udp -j DROP')
        t = lab.run_in('pc', lambda: P.trace(SV, 443, rounds=2, method=('tcp', P._round_tcp)))
        assert t['reached'] and t['hops'][1]['ips'] == [] and t['slow_ttl'] == 3 and t['hops'][2]['from_ttl'] == 1
        u = lab.run_in('pc', lambda: P.trace(SV, 443, rounds=2, method=('udp', P._round_udp)))
        assert not u['reached'] and len(u['hops']) == 4 and u['slow_ttl'] == 3


_TLS_SERVER = '''
import http.server, ssl, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *a): pass
srv = http.server.HTTPServer(('0.0.0.0', 443), H)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(sys.argv[1], sys.argv[2])
srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
srv.serve_forever()
'''


@pytest.mark.skipif(not _lab_ok(), reason='root と network namespace が要る')
@pytest.mark.skipif(not shutil.which('openssl'), reason='openssl が要る')
@own_process
def test_wait_is_not_padded_with_an_extra_round_trip(tmp_path):
    """何もしていない https サーバーの「応答待ち」は往復1回ぶん。TLS の最後の小さな送信の確認を待って、リクエストが
    手元に留まる(Nagle)と、もう1往復ぶんがサーバーの時間に見えていた"""
    from path_lab import PathLab, SV

    from engine.edge_watch import probe
    key, crt = str(tmp_path / 'k.pem'), str(tmp_path / 'c.pem')
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=shop.example.test',
                    '-keyout', key, '-out', crt], check=True, capture_output=True)
    with PathLab(delay=0.05) as lab:
        srv = subprocess.Popen(['ip', 'netns', 'exec', lab.ns('sv'), sys.executable, '-c', _TLS_SERVER, crt, key])
        try:
            for _ in range(50):
                if 'LISTEN' in lab.sh('sv', 'ss -ltn "sport = :443"').stdout:
                    break
                time.sleep(0.1)
            # 混んだ CI では1回だけ大きく遅れることがあるので、5回の最小で比べる。Nagle の余分な1往復は毎回付くので最小でも残る
            rs = [lab.run_in('pc', probe, 'https://shop.example.test/', f'{SV}:443') for _ in range(5)]     # オリジン指定 = 証明書は見ない
        finally:
            srv.kill()
            srv.wait()
    assert all(r['ok'] for r in rs), rs
    connect, wait = min(r['connect_ms'] for r in rs), min(r['wait_ms'] for r in rs)
    assert connect >= 95, rs
    assert wait < 1.5 * connect, (connect, wait)
