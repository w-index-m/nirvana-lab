"""サーバー役: 80 番で小さな Web、22 番で SSH のふり(最初のあいさつだけ返す)。"""
import http.server
import socketserver
import threading


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"srv: hello\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class FakeSsh(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.sendall(b"SSH-2.0-OpenSSH_9.6\r\n")
        try:
            self.request.recv(256)
        except OSError:
            pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
ssh = socketserver.ThreadingTCPServer(("0.0.0.0", 22), FakeSsh)
threading.Thread(target=ssh.serve_forever, daemon=True).start()
http.server.ThreadingHTTPServer(("0.0.0.0", 80), Web).serve_forever()
