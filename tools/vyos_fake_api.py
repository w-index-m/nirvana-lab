"""VyOS の HTTP API をまねる小さな偽物(試験・画面の確認用)。

本物の VyOS をこの環境では動かせないため、engine/vyos_client.py の試験と
/vyos 画面の確認にこれを使う。本物と同じ形で受け答えする:
  GET  /info                              {"success": true, "data": {"version": ..., "hostname": ...}}
  POST /show        data={"op":"show","path":[...]}  key=<鍵>
  POST /retrieve    op showConfig / returnValues / exists
  POST /configure   {"op":"set|delete|comment","path":[...]} か その並び(すぐ commit される)
  POST /config-file op save / load
鍵が違えば {"success": false, "error": "invalid key"}(本物は 401)。

本物の VyOS 1.3.0-epa2(公式コンテナ)で確かめた振る舞いをまねている:
  - 値が 1 つの葉(host-name など)は set で置き換わる
  - static route に next-hop も blackhole も無いと commit が断られるが、それより前の行は入ったまま
    (VyOS は節ごとに commit する)
  - 古い版には GET /info が無い(has_info=False で 404 を返す)

ここで返す show の文面は本物に似せた見本で、本物の出力そのものではない。
使い方: python3 tools/vyos_fake_api.py --port 18443 --name vy1 [--key admin]
  → NIRVANA_VYOS_NODES=vy1=http://127.0.0.1:18443
"""
from __future__ import annotations

import argparse
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

VERSION = "1.5-stream-2025-Q2 (fake)"


def _q(tok: str) -> str:
    return tok if re.fullmatch(r"[A-Za-z0-9_.\-]+", tok) and not re.search(r"\d", tok) else f"'{tok}'"


_SINGLE = {("system", "host-name"), ("interfaces", "ethernet", "*", "description")}


def _single_prefix(path):
    for pat in _SINGLE:
        if len(path) == len(pat) + 1 and all(a == "*" or a == b for a, b in zip(pat, path)):
            return path[:-1]
    return None


class FakeVyos:
    def __init__(self, name: str = "vy1", key: str = "admin", has_info: bool = True):
        self.name = name
        self.key = key
        self.has_info = has_info
        self.lock = threading.Lock()
        self.saved = False
        self.requests = []          # 試験で中身を見るため
        self.paths = [
            ("interfaces", "ethernet", "eth0", "address", "dhcp"),
            ("interfaces", "ethernet", "eth0", "description", "mgmt"),
            ("interfaces", "ethernet", "eth1", "hw-id", "aa:c1:ab:00:00:01"),
            ("interfaces", "loopback", "lo"),
            ("service", "https", "api", "keys", "id", "clab", "key", "admin"),
            ("service", "ssh", "port", "22"),
            ("system", "host-name", name),
            ("system", "login", "user", "admin", "authentication", "encrypted-password", "$6$fakehash"),
        ]

    # ── 表示 ──
    def commands(self) -> str:
        out = []
        for p in self.paths:
            if len(p) >= 3 or p[0] == "system":
                out.append("set " + " ".join(p[:-1]) + " " + _q(p[-1]))
            else:
                out.append("set " + " ".join(p))
        return "\n".join(out)

    def show(self, path) -> str:
        key = " ".join(path)
        if key == "configuration commands":
            return self.commands()
        if key.startswith("interfaces"):
            rows = ["Codes: S - State, L - Link, u - Up, D - Down, A - Admin Down",
                    "Interface    IP Address                        S/L  Description",
                    "---------    ----------                        ---  -----------"]
            ifs = {}
            for p in self.paths:
                if p[0] == "interfaces" and len(p) >= 3:
                    d = ifs.setdefault(p[2], {"addr": [], "desc": ""})
                    if len(p) >= 5 and p[3] == "address":
                        d["addr"].append(p[4])
                    if len(p) >= 5 and p[3] == "description":
                        d["desc"] = p[4]
            for name, d in sorted(ifs.items()):
                addr = ", ".join(d["addr"]) or "-"
                rows.append(f"{name:<12} {addr:<33} u/u  {d['desc']}")
            return "\n".join(rows)
        if key == "version":
            return f"Version:          VyOS {VERSION}\nRelease train:    current\nHostname:         {self.name}"
        if key.startswith("ip route"):
            lines = ["Codes: K - kernel route, C - connected, S - static, O - OSPF, B - BGP", ""]
            for p in self.paths:
                if p[:3] == ("interfaces", "ethernet", p[2] if len(p) > 2 else "") and len(p) >= 5 \
                        and p[3] == "address" and "/" in p[4]:
                    lines.append(f"C>* {p[4]} is directly connected, {p[2]}")
            for p in self.paths:
                if p[:3] == ("protocols", "static", "route") and len(p) >= 6 and p[4] == "next-hop":
                    lines.append(f"S>* {p[3]} [1/0] via {p[5]}")
            return "\n".join(lines)
        return f"(fake) {key}: no output"

    # ── 設定 ──
    def apply_ops(self, ops):
        if isinstance(ops, dict):
            ops = [ops]
        with self.lock:
            for op in ops:
                path = tuple(str(t) for t in op.get("path", []))
                if op.get("op") == "set":
                    if not path:
                        return False, "Invalid set: empty path"
                    pre = _single_prefix(path)
                    if pre:
                        self.paths = [p for p in self.paths if p[:len(pre)] != pre or len(p) != len(path)]
                    if path not in self.paths:
                        self.paths.append(path)
                elif op.get("op") == "delete":
                    keep = [p for p in self.paths if p[:len(path)] != path]
                    if len(keep) == len(self.paths):
                        return False, f"Nothing to delete (the specified node does not exist): {' '.join(path)}"
                    self.paths = keep
                elif op.get("op") == "comment":
                    pass
                else:
                    return False, f"Invalid op: {op.get('op')}"
            for p in self.paths:
                if p[:3] == ("protocols", "static", "route") and len(p) == 4:
                    if not any(q[:4] == p and len(q) > 4 and q[4] in ("next-hop", "blackhole")
                               for q in self.paths):
                        self.paths = [q for q in self.paths if q[:4] != p]   # 断られた節だけ入らない
                        return False, (f"[ protocols static route {p[3]} ]\nMust add either a next-hop or "
                                       f"blackhole or dhcp-interface for route {p[3]}\n\n"
                                       f"[[protocols static route {p[3]}]] failed\nCommit failed")
        return True, ""


def make_handler(fake: FakeVyos):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # 静かに
            pass

        def _send(self, code, body):
            b = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/info" and fake.has_info:
                return self._send(200, {"success": True, "data": {"version": VERSION, "hostname": fake.name,
                                                                  "banner": "Welcome to VyOS"}, "error": None})
            if self.path == "/info":       # 古い版は nginx の 404(HTML)
                b = b"<html><body><h1>404 Not Found</h1></body></html>"
                self.send_response(404)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return
            self._send(404, {"success": False, "error": "not found", "data": None})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n).decode()
            ctype = self.headers.get("Content-Type", "")
            if "multipart" in ctype:
                fields = dict(re.findall(r'name="(\w+)"\r\n\r\n(.*?)\r\n--', raw, re.S))
            else:
                fields = {k: v[0] for k, v in parse_qs(raw).items()}
            fake.requests.append({"path": self.path, "fields": fields})
            if fields.get("key") != fake.key:
                return self._send(401, {"success": False, "error": "Valid API key is required", "data": None})
            try:
                data = json.loads(fields.get("data", "{}"))
            except ValueError:
                return self._send(400, {"success": False, "error": "invalid json", "data": None})
            if self.path == "/show":
                return self._send(200, {"success": True, "data": fake.show(data.get("path", [])), "error": None})
            if self.path == "/retrieve":
                op = data.get("op")
                path = tuple(data.get("path", []))
                if op == "exists":
                    ok = any(p[:len(path)] == path for p in fake.paths)
                    return self._send(200, {"success": True, "data": ok, "error": None})
                if op == "returnValues":
                    vals = [p[len(path)] for p in fake.paths if p[:len(path)] == path and len(p) > len(path)]
                    return self._send(200, {"success": True, "data": vals, "error": None})
                # showConfig: 本物と同じく入れ子の辞書(葉は {名前: 値})
                rest = [p[len(path):] for p in fake.paths if p[:len(path)] == path and len(p) > len(path)]
                if not rest:
                    return self._send(400, {"success": False, "data": None,
                                            "error": "Configuration under specified path is empty\n"})
                if path and all(len(r) == 1 for r in rest):
                    return self._send(200, {"success": True, "data": {path[-1]: rest[0][0]}, "error": None})
                tree: dict = {}
                for r in rest:
                    d = tree
                    for t in r[:-2]:
                        d = d.setdefault(t, {})
                    if len(r) >= 2:
                        d[r[-2]] = r[-1]
                    else:
                        d.setdefault(r[0], {})
                return self._send(200, {"success": True, "data": tree, "error": None})
            if self.path == "/configure":
                ok, err = fake.apply_ops(data)
                if not ok:
                    return self._send(400, {"success": False, "error": err, "data": None})
                return self._send(200, {"success": True, "data": None, "error": None})
            if self.path == "/config-file":
                if data.get("op") == "save":
                    fake.saved = True
                    return self._send(200, {"success": True, "data": "Saving configuration to '/config/config.boot'...\nDone",
                                            "error": None})
                return self._send(400, {"success": False, "error": "op not supported in fake", "data": None})
            self._send(404, {"success": False, "error": "not found", "data": None})
    return H


def serve(port: int = 0, name: str = "vy1", key: str = "admin", host: str = "127.0.0.1",
          has_info: bool = True):
    """裏で動かす。(server, fake) を返す。止めるのは server.shutdown()。"""
    fake = FakeVyos(name, key, has_info)
    srv = ThreadingHTTPServer((host, port), make_handler(fake))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, fake


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=18443)
    ap.add_argument("--name", default="vy1")
    ap.add_argument("--key", default="admin")
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv, _ = serve(a.port, a.name, a.key, a.host)
    print(f"fake VyOS API: http://{a.host}:{srv.server_address[1]}  (name={a.name})", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()
