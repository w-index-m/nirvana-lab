#!/usr/bin/env python3
"""能動監視(blackbox_exporter)を確かめるための、ラボ用の小さなサーバー(標準ライブラリ + cryptography)

  DNS   127.0.0.1:5353/udp  *.nirvana.lab に A レコードを返す。
                            slow.* は 1.2 秒待ってから返し、fail.* は SERVFAIL を返す。
  HTTPS 127.0.0.1:8443      自己署名の証明書(既定で残り 20 日)。期限の「注」と検証失敗を見せるため
  HTTP  127.0.0.1:8088      /       すぐ 200
                            /slow   1.5 秒待って 200(応答が遅い)
                            /error  500

動作を変えるとき(deploy.sh の probe-fault から使う):
  ファイル lab/.probe_state.json に {"dns_slow": true, "http_slow_all": true, "http_error": true} を書くと
  www.nirvana.lab も遅くなる / / も遅くなる / / が 500 を返す。消すと戻る(毎回読み直す)。

  python3 lab/probe_targets.py            前で動かす(Ctrl+C で止める)
  python3 lab/probe_targets.py --days 3   証明書の残り日数を変える
"""
import argparse
import datetime
import http.server
import json
import os
import socket
import ssl
import struct
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, '.probe_state.json')
ANSWER_IP = '10.240.1.80'


def state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


# ── DNS ─────────────────────────────────────────────
def _qname(data, off=12):
    labels = []
    while data[off]:
        n = data[off]
        labels.append(data[off + 1:off + 1 + n].decode('ascii', 'replace'))
        off += n + 1
    return '.'.join(labels).lower(), off + 1


def dns_answer(data):
    """問い合わせ 1 件に答える。戻り値は (応答, 待つ秒数)"""
    tid, flags = struct.unpack('!HH', data[:4])
    name, off = _qname(data)
    qtype, _qclass = struct.unpack('!HH', data[off:off + 4])
    question = data[12:off + 4]
    st = state()
    rd = flags & 0x0100
    if not name.endswith('nirvana.lab'):
        rcode, answers = 3, b''                                   # NXDOMAIN
    elif name.startswith('fail.') or st.get('dns_fail'):
        rcode, answers = 2, b''                                   # SERVFAIL
    else:
        rcode = 0
        answers = b''
        if qtype in (1, 255):
            answers = (b'\xc0\x0c' + struct.pack('!HHIH', 1, 1, 60, 4)
                       + socket.inet_aton(ANSWER_IP))
    wait = 1.2 if (name.startswith('slow.') or st.get('dns_slow')) else 0.0
    hdr = struct.pack('!HHHHHH', tid, 0x8000 | 0x0400 | rd | 0x0080 | rcode, 1, 1 if answers else 0, 0, 0)
    return hdr + question + answers, wait


def serve_dns(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(('127.0.0.1', port))

    def reply(data, addr):
        try:
            out, wait = dns_answer(data)
            if wait:
                time.sleep(wait)
            s.sendto(out, addr)
        except Exception:
            pass

    while True:
        data, addr = s.recvfrom(512)
        threading.Thread(target=reply, args=(data, addr), daemon=True).start()


# ── HTTP / HTTPS ───────────────────────────────────
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        st = state()
        path = self.path.split('?')[0]
        if path == '/slow' or st.get('http_slow_all'):
            time.sleep(1.5)
        code = 500 if (path == '/error' or (st.get('http_error') and path == '/')) else 200
        body = f'nirvana lab portal {path} {code}\n'.encode()
        self.send_response(code)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def make_cert(days):
    """自己署名の証明書を作る(CN=portal.nirvana.lab、残り days 日)。戻り値は (cert, key) のファイル"""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'portal.nirvana.lab')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=days))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName('portal.nirvana.lab')]), critical=False)
            .sign(key, hashes.SHA256()))
    d = tempfile.mkdtemp(prefix='nirvana-probe-')
    cp, kp = os.path.join(d, 'cert.pem'), os.path.join(d, 'key.pem')
    with open(cp, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(kp, 'wb') as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
    return cp, kp


def serve_http(port, tls=None):
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler)
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(*tls)
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    srv.serve_forever()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dns-port', type=int, default=5353)
    ap.add_argument('--https-port', type=int, default=8443)
    ap.add_argument('--http-port', type=int, default=8088)
    ap.add_argument('--days', type=int, default=20, help='HTTPS の証明書の残り日数(既定 20 日 = 30 日前の「注」が出る)')
    a = ap.parse_args(argv)
    tls = make_cert(a.days)
    for fn, args in ((serve_dns, (a.dns_port,)), (serve_http, (a.http_port,)), (serve_http, (a.https_port, tls))):
        threading.Thread(target=fn, args=args, daemon=True).start()
    print(f'[probe-targets] DNS 127.0.0.1:{a.dns_port}/udp  HTTPS 127.0.0.1:{a.https_port}(残り {a.days} 日)'
          f'  HTTP 127.0.0.1:{a.http_port}', flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    sys.exit(main())
