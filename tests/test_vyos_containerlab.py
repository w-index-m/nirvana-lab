"""ニルバーナから containerlab の VyOS を操作する部分(engine/vyos_client.py・/api/vyos/*・
tools/vyos_mcp.py)の試験。

本物の VyOS はこの環境で動かせないので、
  - HTTP API: tools/vyos_fake_api.py(本物と同じ形で受け答えする偽物)を実ソケットで立てる
  - SSH: paramiko の SSHClient の代わりに、送られた命令を覚える偽物を差し込む
で、送る中身・受け取り方・仕分け・承認・元に戻す・記録を確かめる。
"""
import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient

import app as app_module
from engine import vyos_client as V
from tools import vyos_fake_api
from tools.vyos_mcp import Server


@pytest.fixture
def fake_api():
    srv, fake = vyos_fake_api.serve(0, name="vy1", key="admin")
    yield f"http://127.0.0.1:{srv.server_address[1]}", fake
    srv.shutdown()
    srv.server_close()


def _settings(tmp_path, nodes, **kw):
    s = V.Settings(nodes_spec=nodes, audit_path=str(tmp_path / "audit.jsonl"),
                   inventory=str(tmp_path / "none.json"), timeout=5)
    for k, v in kw.items():
        setattr(s, k, v)
    return s


@pytest.fixture
def api_client(tmp_path, fake_api):
    url, fake = fake_api
    s = _settings(tmp_path, f"vy1={url}", transport="api")
    return V.VyosClient(s, {"api": V.ApiTransport(s)}, root=str(tmp_path)), fake


# ── 仕分け ──
class TestClassify:
    @pytest.mark.parametrize("cmd", ["show interfaces", "show ip route", "show version",
                                     "show configuration commands", "ping 10.10.0.2", "traceroute 10.10.0.2"])
    def test_show_ok(self, cmd):
        assert V.classify_show(cmd)[0] == "autonomous"

    @pytest.mark.parametrize("cmd", ["reboot", "set system host-name x", "show interfaces; reboot",
                                     "show version | grep x", "configure", "delete system image", "", "ls /"])
    def test_show_forbid(self, cmd):
        assert V.classify_show(cmd)[0] == "forbid"

    @pytest.mark.parametrize("line", ["set interfaces ethernet eth1 address 10.10.0.1/24",
                                      "delete interfaces ethernet eth1 address 10.10.0.1/24",
                                      "set protocols static route 0.0.0.0/0 next-hop 10.10.0.2",
                                      "set system host-name vy1-new"])
    def test_config_confirm(self, line):
        assert V.classify_config(line)[0] == "confirm"

    @pytest.mark.parametrize("line", ["set interfaces ethernet eth0 address 1.2.3.4/24",
                                      "delete service https", "delete service ssh",
                                      "set service https api keys id x key y",
                                      "set system login user admin authentication plaintext-password z",
                                      "delete system login", "delete interfaces", "delete",
                                      "run reboot", "commit", "set system host-name a; reboot"])
    def test_config_forbid(self, line):
        assert V.classify_config(line)[0] == "forbid"

    def test_config_skip_blank_and_comment(self):
        assert V.classify_config("")[0] == "skip"
        assert V.classify_config("# メモ")[0] == "skip"


# ── ノード一覧・許可 ──
class TestNodes:
    def test_inventory_old_and_new_shapes(self):
        old = {"containers": [
            {"name": "clab-vyos-vy1", "kind": "vyosnetworks_vyos", "ipv4_address": "172.30.33.11/24",
             "state": "running", "lab_name": "vyos", "image": "vyos:latest"},
            {"name": "clab-vyos-vy2", "kind": "vyosnetworks_vyos", "ipv4_address": "172.30.33.12/24",
             "state": "exited", "lab_name": "vyos"},
            {"name": "clab-vyos-r1", "kind": "linux", "ipv4_address": "172.30.33.20/24", "state": "running"}]}
        ns = V.parse_inventory(old)
        assert [(n.name, n.host, n.lab) for n in ns] == [("vy1", "172.30.33.11", "vyos")]
        new = {"vyos": [{"name": "clab-vyos-vy2", "kind": "vyosnetworks_vyos",
                         "ipv4_address": "172.30.33.12/24", "state": "running"}]}
        assert [(n.name, n.host) for n in V.parse_inventory(new)] == [("vy2", "172.30.33.12")]

    def test_env_overrides_inventory(self, tmp_path):
        inv = tmp_path / "inv.json"
        inv.write_text(json.dumps({"vyos": [{"name": "clab-vyos-vy1", "kind": "vyosnetworks_vyos",
                                             "ipv4_address": "172.30.33.11/24", "state": "running"}]}))
        s = V.Settings(nodes_spec="vy1=172.30.33.99,vy3=172.30.33.13", inventory=str(inv))
        got = {n.name: n.host for n in V.load_nodes(s)}
        assert got == {"vy1": "172.30.33.99", "vy3": "172.30.33.13"}

    def test_host_allowed(self):
        assert V.host_allowed("172.30.33.11", V.DEFAULT_ALLOW)
        assert V.host_allowed("http://127.0.0.1:18443", V.DEFAULT_ALLOW)
        assert not V.host_allowed("8.8.8.8", V.DEFAULT_ALLOW)
        assert not V.host_allowed("vyos.example.com", V.DEFAULT_ALLOW)

    def test_public_ip_node_is_refused(self, tmp_path):
        s = _settings(tmp_path, "pub=8.8.8.8")
        c = V.VyosClient(s, {"api": V.ApiTransport(s)}, root=str(tmp_path))
        with pytest.raises(V.VyosError, match="許可したネットワーク"):
            c.run("pub", "show version")

    def test_unknown_node(self, api_client):
        c, _ = api_client
        with pytest.raises(V.VyosError, match="見つかりません"):
            c.run("nope", "show version")


# ── 出力の後始末・元に戻す行・AI の行 ──
class TestHelpers:
    def test_mask(self):
        t = ("set service https api keys id clab key 'admin'\n"
             "set system login user admin authentication encrypted-password '$6$abc'\n"
             "set interfaces ethernet eth1 address '10.10.0.1/24'")
        m = V.mask(t)
        assert "admin'" not in m.splitlines()[0] and "$6$abc" not in m
        assert "10.10.0.1/24" in m

    def test_rollback_lines(self):
        before = "set a 'x'\nset b 'y'"
        after = "set a 'x'\nset c 'z'"
        assert V.rollback_lines(before, after) == ["delete c 'z'", "set b 'y'"] or \
            set(V.rollback_lines(before, after)) == {"delete c 'z'", "set b 'y'"}

    def test_ai_lines(self):
        txt = "はい、次の設定です。\n```\n1. set interfaces ethernet eth1 address 10.10.0.1/24\n" \
              "- delete protocols static\ncommit\n```"
        assert V.ai_lines(txt) == ["set interfaces ethernet eth1 address 10.10.0.1/24",
                                   "delete protocols static"]

    def test_ping_count(self):
        assert V._ping_command("ping 10.0.0.1") == "ping 10.0.0.1 count 4"
        assert V._ping_command("ping 10.0.0.1 count 999") == "ping 10.0.0.1 count 10"

    def test_settings_from_env_defaults_and_public(self):
        s = V.Settings.from_env({})
        assert (s.user, s.password, s.api_key, s.transport) == ("admin", "admin", "admin", "auto")
        s = V.Settings.from_env({"NIRVANA_VYOS_PASSWORD": "lab-pw", "NIRVANA_VYOS_TRANSPORT": "bogus"})
        assert s.api_key == "lab-pw" and s.transport == "auto"
        pub = json.dumps(s.public())
        assert "lab-pw" not in pub


# ── HTTP API の送り方(形だけ) ──
class TestApiRequestShape:
    def test_post_form_fields(self, tmp_path):
        seen = []

        def handler(req):
            seen.append(req)
            return httpx.Response(200, json={"success": True, "data": "ok", "error": None})

        s = _settings(tmp_path, "vy1=172.30.33.11", api_key="k1")
        t = V.ApiTransport(s, httpx_transport=httpx.MockTransport(handler))
        t.configure("172.30.33.11", ["set system host-name 'vy 1'"], save=True)
        assert str(seen[0].url) == "https://172.30.33.11/configure"
        form = dict(x.split("=", 1) for x in seen[0].content.decode().split("&"))
        from urllib.parse import unquote_plus
        assert unquote_plus(form["key"]) == "k1"
        assert json.loads(unquote_plus(form["data"])) == [{"op": "set", "path": ["system", "host-name", "vy 1"]}]
        assert str(seen[1].url).endswith("/config-file")

    def test_bad_key_message(self, tmp_path):
        t = V.ApiTransport(_settings(tmp_path, ""), httpx_transport=httpx.MockTransport(
            lambda r: httpx.Response(401, json={"success": False, "error": "Valid API key is required"})))
        with pytest.raises(V.VyosError, match="鍵が違います"):
            t.show("172.30.33.11", "show version")


# ── 偽の HTTP API に実際につなぐ ──
class TestAgainstFakeApi:
    def test_check_show_config(self, api_client):
        c, _ = api_client
        r = c.check("vy1")
        assert r["api"]["ok"] and "fake" in r["api"]["version"]
        out = c.run("vy1", "show interfaces")["output"]
        assert "eth1" in out
        cfg = c.config("vy1")["config"]
        assert "set system host-name" in cfg
        assert "$6$fakehash" not in cfg and "key 'admin'" not in cfg

    def test_propose_apply_rollback(self, api_client):
        c, fake = api_client
        ch = c.propose("vy1", ["set interfaces ethernet eth1 address 10.10.0.1/24",
                               "set interfaces ethernet eth0 address 1.2.3.4/24", "run reboot"], "試験")
        assert ch["lines"] == ["set interfaces ethernet eth1 address 10.10.0.1/24"]
        assert len(ch["rejected"]) == 2
        with pytest.raises(V.VyosError, match="承認"):
            c.apply(ch["id"], approve=False)
        assert "10.10.0.1/24" not in fake.commands()      # 承認が無ければ何も入らない
        done = c.apply(ch["id"], approve=True, save=True)
        assert done["state"] == "applied" and fake.saved
        assert any("10.10.0.1/24" in a for a in done["diff"]["added"])
        assert "10.10.0.1/24" in c.run("vy1", "show interfaces")["output"]
        with pytest.raises(V.VyosError, match="承認"):
            c.rollback(ch["id"], approve=False)
        rb = c.rollback(ch["id"], approve=True)
        assert rb["state"] == "rolled_back"
        assert "10.10.0.1/24" not in fake.commands()

    def test_vyos_refusal_is_reported(self, api_client):
        c, _ = api_client
        ch = c.propose("vy1", ["delete protocols static route 9.9.9.0/24"])
        with pytest.raises(V.VyosError, match="断りました"):
            c.apply(ch["id"], approve=True)
        assert c.changes[ch["id"]].state == "failed"

    def test_ping_needs_ssh(self, api_client):
        c, _ = api_client
        with pytest.raises(V.VyosError, match="SSH"):
            c.run("vy1", "ping 10.10.0.2")

    def test_audit_written(self, api_client):
        c, _ = api_client
        c.run("vy1", "show version")
        with pytest.raises(V.VyosError):
            c.run("vy1", "reboot")
        recs = c.audit_tail(10)
        assert [r["result"] for r in recs[-2:]] == ["ok", "rejected"]
        assert all("admin" != r.get("key") for r in recs)


# ── SSH(paramiko の代わりの偽物) ──
class _Stream(io.BytesIO):
    pass


class _Stdin:
    def __init__(self, sink):
        self.sink = sink
        self.channel = self

    def write(self, s):
        self.sink.append(s)

    def flush(self):
        pass

    def shutdown_write(self):
        pass


class FakeSsh:
    instances = []

    def __init__(self, answer=b"ok\n"):
        self.cmds, self.stdin, self.answer, self.connected = [], [], answer, None
        FakeSsh.instances.append(self)

    def connect(self, host, **kw):
        self.connected = (host, kw)

    def exec_command(self, cmd, timeout=None):
        self.cmds.append(cmd)
        return _Stdin(self.stdin), _Stream(self.answer), _Stream(b"")

    def close(self):
        pass


class TestSsh:
    def test_show_and_ping_use_op_wrapper(self, tmp_path):
        FakeSsh.instances.clear()
        s = _settings(tmp_path, "vy1=172.30.33.11:2222", transport="ssh", password="lab-pw")
        c = V.VyosClient(s, {"ssh": V.SshTransport(s, client_factory=lambda: FakeSsh(
            b"PING 10.10.0.2 56(84) bytes\n4 packets transmitted, 4 received\n"))}, root=str(tmp_path))
        out = c.run("vy1", "ping 10.10.0.2")
        assert "4 received" in out["output"] and out["via"] == "ssh"
        f = FakeSsh.instances[-1]
        assert f.cmds == [f"{V.OP_WRAPPER} ping 10.10.0.2 count 4"]
        host, kw = f.connected
        assert host == "172.30.33.11" and kw["port"] == 2222
        assert kw["username"] == "admin" and kw["password"] == "lab-pw"
        c.run("vy1", "show ip route")
        assert FakeSsh.instances[-1].cmds == [f"{V.OP_WRAPPER} show ip route"]

    def test_configure_script(self, tmp_path):
        FakeSsh.instances.clear()
        s = _settings(tmp_path, "")
        t = V.SshTransport(s, client_factory=lambda: FakeSsh(b""))
        t.configure("172.30.33.11", ["set system host-name vy1-new"], save=True)
        f = FakeSsh.instances[-1]
        assert f.cmds == ["vbash -s"]
        body = "".join(f.stdin)
        assert body.startswith(V.SCRIPT_HEAD)
        assert body.splitlines()[1:] == ["configure", "set system host-name vy1-new", "commit", "save", "exit"]

    def test_commit_failure_raises(self, tmp_path):
        t = V.SshTransport(_settings(tmp_path, ""), client_factory=lambda: FakeSsh(b"Commit failed\n"))
        with pytest.raises(V.VyosError, match="断りました"):
            t.configure("172.30.33.11", ["set x y"])


# ── /api/vyos/* と /vyos ──
@pytest.fixture
def web(api_client, monkeypatch):
    c, fake = api_client
    V.reset_client(c)
    monkeypatch.setattr(app_module, "_AUTH_DISABLED", True)
    yield TestClient(app_module.app), fake
    V.reset_client(None)


class TestEndpoints:
    def test_page_and_nodes(self, web):
        cl, _ = web
        r = cl.get("/vyos")
        assert r.status_code == 200 and "VyOS" in r.text
        assert "/vyos" in app_module._NO_AUTH_PATHS
        r = cl.get("/api/vyos/nodes")
        d = r.json()
        assert d["nodes"][0]["name"] == "vy1" and d["nodes"][0]["allowed"]
        assert "password" not in json.dumps(d["settings"]).replace("password_is_default", "")

    def test_flow(self, web):
        cl, fake = web
        r = cl.post("/api/vyos/show", json={"node": "vy1", "command": "show version"})
        assert r.json()["ok"] and "Version" in r.json()["output"]
        r = cl.post("/api/vyos/show", json={"node": "vy1", "command": "reboot"})
        assert r.status_code == 400 and not r.json()["ok"]
        r = cl.post("/api/vyos/propose", json={"node": "vy1",
                                               "lines": "set interfaces ethernet eth1 address 10.10.0.1/24"})
        ch = r.json()["change"]
        r = cl.post("/api/vyos/apply", json={"change_id": ch["id"], "approve": False})
        assert r.status_code == 400
        r = cl.post("/api/vyos/apply", json={"change_id": ch["id"], "approve": True})
        assert r.json()["ok"] and "10.10.0.1/24" in fake.commands()
        r = cl.post("/api/vyos/rollback", json={"change_id": ch["id"], "approve": True})
        assert r.json()["ok"] and "10.10.0.1/24" not in fake.commands()
        r = cl.get("/api/vyos/audit?limit=5")
        assert r.json()["records"]

    def test_ai_propose(self, web, monkeypatch):
        cl, _ = web
        monkeypatch.setattr(app_module, "LLM_BACKEND", "rules")
        r = cl.post("/api/vyos/ai_propose", json={"node": "vy1", "request": "eth1 に 10.10.0.1/24"})
        assert r.status_code == 503

        async def fake_llm(prompt, system=""):
            assert "show configuration commands" in prompt or "今の設定" in prompt
            return "set interfaces ethernet eth1 address 10.10.0.1/24\nset interfaces ethernet eth0 address dhcp"

        monkeypatch.setattr(app_module, "LLM_BACKEND", "groq")
        monkeypatch.setattr(app_module, "query_llm", fake_llm)
        r = cl.post("/api/vyos/ai_propose", json={"node": "vy1", "request": "eth1 に 10.10.0.1/24"})
        ch = r.json()["change"]
        assert ch["lines"] == ["set interfaces ethernet eth1 address 10.10.0.1/24"]
        assert ch["rejected"] and ch["state"] == "proposed"


# ── MCP サーバー ──
class TestMcp:
    def _call(self, srv, name, args, mid=1):
        return srv.handle({"jsonrpc": "2.0", "id": mid, "method": "tools/call",
                           "params": {"name": name, "arguments": args}})["result"]

    def test_tools_and_flow(self, api_client):
        c, fake = api_client
        srv = Server(client=c, out=io.StringIO())
        init = srv.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}})
        assert init["result"]["serverInfo"]["name"] == "nirvana-lab-vyos"
        names = [t["name"] for t in srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]]
        assert names == ["list_devices", "run_show", "get_config", "propose_config", "apply_config",
                         "rollback", "get_audit_log"]
        apply_tool = [t for t in srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
                      if t["name"] == "apply_config"][0]
        assert apply_tool["_meta"]["anthropic/requiresUserInteraction"] is True
        devs = json.loads(self._call(srv, "list_devices", {})["content"][0]["text"])
        assert devs["devices"][0]["name"] == "vy1"
        r = self._call(srv, "run_show", {"device": "vy1", "command": "reboot"})
        assert r["isError"]
        ch = json.loads(self._call(srv, "propose_config", {
            "device": "vy1", "lines": ["set system host-name vy1-mcp"]})["content"][0]["text"])
        assert self._call(srv, "apply_config", {"change_id": ch["id"], "approve": False})["isError"]
        r = self._call(srv, "apply_config", {"change_id": ch["id"], "approve": True})
        assert not r["isError"] and "vy1-mcp" in fake.commands()
        recs = json.loads(self._call(srv, "get_audit_log", {"limit": 3})["content"][0]["text"])["records"]
        assert recs[-1]["who"] == "mcp"

    def test_serve_lines(self, api_client):
        c, _ = api_client
        out = io.StringIO()
        Server(client=c, out=out).serve(io.StringIO(
            '{"jsonrpc":"2.0","id":1,"method":"ping"}\nnot json\n'
            '{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
            '{"jsonrpc":"2.0","id":2,"method":"nope"}\n'))
        resps = [json.loads(x) for x in out.getvalue().splitlines()]
        assert resps[0]["result"] == {} and resps[1]["error"]["code"] == -32700
        assert resps[2]["error"]["code"] == -32601 and len(resps) == 3
