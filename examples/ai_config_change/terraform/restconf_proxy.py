"""Terraform(iosxe プロバイダ)とニルヴァーナの間に置く、URL の形を合わせるだけの中継。

なぜ要るか:
  - 実機の RESTCONF:      https://<装置IP>/restconf/data/<パス>
  - ニルヴァーナ:          http://<エミュIP>/restconf/<device_id>/data/<パス>
  (ニルヴァーナは1プロセスで複数装置を持つので URL に device_id が入る)
  iosxe プロバイダは実機の形で送ってくるので、この中継が device_id を足して渡す。

ほかにやること:
  - PATCH(マージ)を PUT に読み替える。ニルヴァーナの PUT は「本文に入っている
    項目だけ変える」マージ動作なので、意味は同じになる。
  - 届いた要求と返した結果を1行ずつ表示する。プロバイダが何を呼んで、
    どこで失敗したかがそのまま見える(エミュレータに無いパスは 404 のまま返す)。

標準ライブラリだけで動く。HTTPS が要る場合は --cert/--key に自己署名証明書を渡す。

  python restconf_proxy.py                      # http://127.0.0.1:8443 → device catalyst
  python restconf_proxy.py --device cat1 --cert cert.pem --key key.pem
"""

import argparse
import http.server
import ssl
import urllib.error
import urllib.request

ARGS = None


class Handler(http.server.BaseHTTPRequestHandler):
    def _relay(self):
        method = self.command
        path = self.path
        if not path.startswith("/restconf/data"):
            # host-meta や yang-library など、エミュレータに無い入口はここで止まる
            self._reply(404, b'{"error": "not emulated by nirvana"}', method, path, "proxy")
            return
        target = path.replace("/restconf/data", f"/restconf/{ARGS.device}/data", 1)
        sent_method = "PUT" if method == "PATCH" else method
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() in ("authorization", "accept", "content-type")}
        req = urllib.request.Request(ARGS.upstream + target, data=body,
                                     method=sent_method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                self._reply(res.status, res.read(), method, path, sent_method,
                            res.headers.get("Content-Type"))
        except urllib.error.HTTPError as e:
            self._reply(e.code, e.read(), method, path, sent_method,
                        e.headers.get("Content-Type"))

    def _reply(self, status, data, method, path, sent, ctype=None):
        print(f"{method:6} {path} -> {sent} {status}", flush=True)
        self.send_response(status)
        self.send_header("Content-Type", ctype or "application/yang-data+json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    do_GET = do_PUT = do_PATCH = do_POST = do_DELETE = _relay

    def log_message(self, *args):   # 既定のアクセスログは使わない(上の1行で十分)
        pass


def main():
    global ARGS
    p = argparse.ArgumentParser(description="iosxe プロバイダ ⇔ ニルヴァーナの RESTCONF 中継")
    p.add_argument("--device", default="catalyst", help="ニルヴァーナの device_id")
    p.add_argument("--upstream", default="http://127.0.0.1:8000", help="ニルヴァーナの URL")
    p.add_argument("--listen", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8443)
    p.add_argument("--cert", help="HTTPS にするときの証明書(PEM)")
    p.add_argument("--key", help="HTTPS にするときの秘密鍵(PEM)")
    ARGS = p.parse_args()

    server = http.server.ThreadingHTTPServer((ARGS.listen, ARGS.port), Handler)
    scheme = "http"
    if ARGS.cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(ARGS.cert, ARGS.key)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        scheme = "https"
    print(f"{scheme}://{ARGS.listen}:{ARGS.port}/restconf/data/... -> "
          f"{ARGS.upstream}/restconf/{ARGS.device}/data/...", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
