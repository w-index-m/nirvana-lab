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
            {"name": "clab-vyos-vy1", "kind": "vyosnetworks_vyos", "ipv4_address": "172.30.36.11/24",
             "state": "running", "lab_name": "vyos", "image": "vyos:latest"},
            {"name": "clab-vyos-vy2", "kind": "vyosnetworks_vyos", "ipv4_address": "172.30.36.12/24",
             "state": "exited", "lab_name": "vyos"},
            {"name": "clab-vyos-r1", "kind": "linux", "ipv4_address": "172.30.36.20/24", "state": "running"}]}
        ns = V.parse_inventory(old)
        assert [(n.name, n.host, n.lab) for n in ns] == [("vy1", "172.30.36.11", "vyos")]
        new = {"vyos": [{"name": "clab-vyos-vy2", "kind": "vyosnetworks_vyos",
                         "ipv4_address": "172.30.36.12/24", "state": "running"}]}
        assert [(n.name, n.host) for n in V.parse_inventory(new)] == [("vy2", "172.30.36.12")]

    def test_env_overrides_inventory(self, tmp_path):
        inv = tmp_path / "inv.json"
        inv.write_text(json.dumps({"vyos": [{"name": "clab-vyos-vy1", "kind": "vyosnetworks_vyos",
                                             "ipv4_address": "172.30.36.11/24", "state": "running"}]}))
        s = V.Settings(nodes_spec="vy1=172.30.36.99,vy3=172.30.36.13", inventory=str(inv))
        got = {n.name: n.host for n in V.load_nodes(s)}
        assert got == {"vy1": "172.30.36.99", "vy3": "172.30.36.13"}

    def test_host_allowed(self):
        assert V.host_allowed("172.30.36.11", V.DEFAULT_ALLOW)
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
        assert V.rollback_lines(before, after) == ["delete c", "set b 'y'"]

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

        s = _settings(tmp_path, "vy1=172.30.36.11", api_key="k1")
        t = V.ApiTransport(s, httpx_transport=httpx.MockTransport(handler))
        t.configure("172.30.36.11", ["set system host-name 'vy 1'"], save=True)
        assert str(seen[0].url) == "https://172.30.36.11/configure"
        form = dict(x.split("=", 1) for x in seen[0].content.decode().split("&"))
        from urllib.parse import unquote_plus
        assert unquote_plus(form["key"]) == "k1"
        assert json.loads(unquote_plus(form["data"])) == [{"op": "set", "path": ["system", "host-name", "vy 1"]}]
        assert str(seen[1].url).endswith("/config-file")

    def test_bad_key_message(self, tmp_path):
        t = V.ApiTransport(_settings(tmp_path, ""), httpx_transport=httpx.MockTransport(
            lambda r: httpx.Response(401, json={"success": False, "error": "Valid API key is required"})))
        with pytest.raises(V.VyosError, match="鍵が違います"):
            t.show("172.30.36.11", "show version")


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
        s = _settings(tmp_path, "vy1=172.30.36.11:2222", transport="ssh", password="lab-pw")
        c = V.VyosClient(s, {"ssh": V.SshTransport(s, client_factory=lambda: FakeSsh(
            b"PING 10.10.0.2 56(84) bytes\n4 packets transmitted, 4 received\n"))}, root=str(tmp_path))
        out = c.run("vy1", "ping 10.10.0.2")
        assert "4 received" in out["output"] and out["via"] == "ssh"
        f = FakeSsh.instances[-1]
        assert f.cmds == [f"{V.OP_WRAPPER} ping 10.10.0.2 count 4"]
        host, kw = f.connected
        assert host == "172.30.36.11" and kw["port"] == 2222
        assert kw["username"] == "admin" and kw["password"] == "lab-pw"
        c.run("vy1", "show ip route")
        assert FakeSsh.instances[-1].cmds == [f"{V.OP_WRAPPER} show ip route"]

    def test_configure_script(self, tmp_path):
        FakeSsh.instances.clear()
        s = _settings(tmp_path, "")
        t = V.SshTransport(s, client_factory=lambda: FakeSsh(b""))
        t.configure("172.30.36.11", ["set system host-name vy1-new"], save=True)
        f = FakeSsh.instances[-1]
        assert f.cmds == ["vbash -s"]
        body = "".join(f.stdin)
        assert body.startswith(V.SCRIPT_HEAD)
        assert body.splitlines()[1:] == ["configure", "set system host-name vy1-new", "commit", "save", "exit"]

    def test_commit_failure_raises(self, tmp_path):
        t = V.SshTransport(_settings(tmp_path, ""), client_factory=lambda: FakeSsh(b"Commit failed\n"))
        with pytest.raises(V.VyosError, match="断りました"):
            t.configure("172.30.36.11", ["set x y"])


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

    def _tools(self, srv):
        return srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]

    def test_tools_and_flow(self, api_client):
        c, fake = api_client
        srv = Server(client=c, out=io.StringIO())
        init = srv.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}})
        assert init["result"]["serverInfo"]["name"] == "nirvana-lab-vyos"
        assert "人だけ" in init["result"]["instructions"]
        names = [t["name"] for t in self._tools(srv)]
        assert names == ["list_devices", "run_show", "get_config", "propose_config", "request_apply",
                         "request_rollback", "get_change", "get_audit_log"]
        devs = json.loads(self._call(srv, "list_devices", {})["content"][0]["text"])
        assert devs["devices"][0]["name"] == "vy1"
        r = self._call(srv, "run_show", {"device": "vy1", "command": "reboot"})
        assert r["isError"]
        ch = json.loads(self._call(srv, "propose_config", {
            "device": "vy1", "lines": ["set system host-name vy1-mcp"]})["content"][0]["text"])
        recs = json.loads(self._call(srv, "get_audit_log", {"limit": 3})["content"][0]["text"])["records"]
        assert recs[-1]["who"] == "mcp"
        assert ch["proposer"] == "mcp"


# ── 修正 1: 承認は人だけ(AI が自分で承認の印を付けられない) ──
class TestHumanOnlyApproval:
    def _call(self, srv, name, args, mid=1):
        return srv.handle({"jsonrpc": "2.0", "id": mid, "method": "tools/call",
                           "params": {"name": name, "arguments": args}})["result"]

    def test_mcp_has_no_way_to_apply(self, api_client):
        c, fake = api_client
        srv = Server(client=c, out=io.StringIO())
        tools = srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        for t in tools:                         # 承認の引数を持つ道具が無い
            assert "approve" not in t["inputSchema"]["properties"], t["name"]
        assert not {"apply_config", "rollback"} & {t["name"] for t in tools}
        ch = json.loads(self._call(srv, "propose_config", {
            "device": "vy1", "lines": ["set system host-name vy1-mcp"]})["content"][0]["text"])
        # 以前の抜け道: approve=true を自分で付けて apply_config を呼ぶ → 道具が無い
        r = srv.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                        "params": {"name": "apply_config", "arguments": {"change_id": ch["id"], "approve": True}}})
        assert r["error"]["code"] == -32602
        # 頼む道具に approve を足しても、知らない引数として断られる
        r = self._call(srv, "request_apply", {"change_id": ch["id"], "approve": True})
        assert r["isError"] and "approve" in r["content"][0]["text"]
        assert "vy1-mcp" not in fake.commands()

    def test_request_does_not_touch_device(self, api_client):
        c, fake = api_client
        srv = Server(client=c, out=io.StringIO())
        before = fake.commands()
        ch = json.loads(self._call(srv, "propose_config", {
            "device": "vy1", "lines": ["set system host-name vy1-mcp"]})["content"][0]["text"])
        r = json.loads(self._call(srv, "request_apply", {"change_id": ch["id"], "save": True})["content"][0]["text"])
        assert r["state"] == "proposed" and r["request"] == "apply" and r["request_save"] is True
        assert "人" in r["next_step"] and ch["id"] in r["next_step"]
        assert fake.commands() == before and not fake.saved
        got = json.loads(self._call(srv, "get_change", {"change_id": ch["id"]})["content"][0]["text"])
        assert got["state"] == "proposed"
        # 入れていない案は戻すよう頼めない
        assert self._call(srv, "request_rollback", {"change_id": ch["id"]})["isError"]

    def test_client_refuses_mcp_and_ai_even_with_approve(self, api_client):
        c, fake = api_client
        ch = c.propose("vy1", ["set system host-name vy1-x"], who="mcp")
        for who in ("mcp", "ai"):
            with pytest.raises(V.VyosError, match="人だけ"):
                c.apply(ch["id"], approve=True, who=who)
        assert "vy1-x" not in fake.commands()
        c.apply(ch["id"], approve=True, who="ui")
        with pytest.raises(V.VyosError, match="人だけ"):
            c.rollback(ch["id"], approve=True, who="mcp")

    def test_store_is_shared_between_processes(self, tmp_path, fake_api):
        """MCP 側の client で出した案と頼みが、別の client(ニルヴァーナ側)に見える。"""
        url, fake = fake_api
        s = _settings(tmp_path, f"vy1={url}", transport="api")
        mcp_side = V.VyosClient(s, {"api": V.ApiTransport(s)}, root=str(tmp_path))
        ui_side = V.VyosClient(s, {"api": V.ApiTransport(s)}, root=str(tmp_path))
        ch = mcp_side.propose("vy1", ["set system host-name vy1-shared"], "AI の案", who="mcp")
        mcp_side.request(ch["id"], "apply", save=False, who="mcp")
        pend = ui_side.pending()
        assert [p["id"] for p in pend] == [ch["id"]] and pend[0]["request"] == "apply"
        ui_side.apply(ch["id"], approve=True, who="ui")
        assert "vy1-shared" in fake.commands()
        got = mcp_side.get_change(ch["id"])
        assert got["state"] == "applied" and got["decided_by"] == "ui" and got["request"] == ""
        with pytest.raises(V.VyosError, match="applied"):      # 二重には入れない
            mcp_side.request(ch["id"], "apply")
        mcp_side.request(ch["id"], "rollback", who="mcp")
        assert ui_side.pending()[0]["request"] == "rollback"
        ui_side.rollback(ch["id"], approve=True, who="ui")
        assert "vy1-shared" not in fake.commands() and ui_side.pending() == []
        stored = json.loads((tmp_path / "vyos_changes.json").read_text())
        assert stored["changes"][0]["state"] == "rolled_back"
        assert "before" not in stored["changes"][0]                # 設定の全文は置かない

    def test_endpoint_lists_pending(self, web):
        cl, fake = web
        c = V.get_client()
        ch = c.propose("vy1", ["set system host-name vy1-ep"], "MCP から", who="mcp")
        c.request(ch["id"], "apply", who="mcp")
        d = cl.get("/api/vyos/changes").json()
        assert d["ok"] and d["pending"][0]["id"] == ch["id"] and d["pending"][0]["request"] == "apply"
        r = cl.post("/api/vyos/apply", json={"change_id": ch["id"], "approve": True})
        assert r.json()["ok"] and "vy1-ep" in fake.commands()
        assert cl.get("/api/vyos/changes").json()["pending"] == []
        assert "承認待ち" in cl.get("/vyos").text

    def test_human_cli(self, api_client):
        from tools.vyos_mcp import human
        c, fake = api_client
        ch = c.propose("vy1", ["set system host-name vy1-cli"], who="mcp")
        out = io.StringIO()
        assert human(["pending"], client=c, out=out) == 0 and ch["id"] in out.getvalue()
        # パイプ(AI がシェルから流し込む形)では動かない
        out = io.StringIO()
        assert human(["approve", ch["id"]], client=c, inp=io.StringIO(ch["id"] + "\n"), out=out, isatty=False) == 2
        assert "端末" in out.getvalue() and "vy1-cli" not in fake.commands()
        # ID の打ち直しが違えば止める
        out = io.StringIO()
        assert human(["approve", ch["id"]], client=c, inp=io.StringIO("wrong\n"), out=out, isatty=True) == 1
        assert "vy1-cli" not in fake.commands()
        out = io.StringIO()
        assert human(["approve", ch["id"], "--save"], client=c, inp=io.StringIO(ch["id"] + "\n"),
                     out=out, isatty=True) == 0
        assert "vy1-cli" in fake.commands() and fake.saved
        assert c.get_change(ch["id"])["decided_by"] == "human-cli"
        out = io.StringIO()
        assert human(["rollback", ch["id"]], client=c, inp=io.StringIO(ch["id"] + "\n"), out=out, isatty=True) == 0
        assert "vy1-cli" not in fake.commands()


# ── 修正 3: 知らない引数・足りない引数・型の違う引数は断る ──
class TestMcpArguments:
    def _call(self, srv, name, args):
        return srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": name, "arguments": args}})["result"]

    @pytest.mark.parametrize("name,args,word", [
        ("run_show", {"node": "vy1", "command": "show version"}, "node"),          # device の書き違い
        ("run_show", {"device": "vy1", "command": "show version", "x": 1}, "x"),
        ("run_show", {"device": "vy1"}, "command"),                                 # 足りない
        ("get_config", {}, "device"),
        ("propose_config", {"device": "vy1", "lines": "set system host-name a"}, "lines"),   # 配列でない
        ("propose_config", {"device": "vy1", "lines": [1, 2]}, "lines"),
        ("get_audit_log", {"limit": "30"}, "limit"),
        ("get_audit_log", {"limit": True}, "limit"),
        ("list_devices", {"verbose": True}, "verbose"),
    ])
    def test_rejects(self, api_client, name, args, word):
        c, fake = api_client
        r = self._call(Server(client=c, out=io.StringIO()), name, args)
        text = r["content"][0]["text"]
        assert r["isError"] and word in text
        assert "使える引数" in text or "で渡してください" in text
        assert "見つかりません" not in text            # 黙って空のノード名で進まない

    def test_unknown_names_the_allowed_ones(self, api_client):
        c, _ = api_client
        text = self._call(Server(client=c, out=io.StringIO()), "run_show",
                          {"node": "vy1", "command": "show version"})["content"][0]["text"]
        assert "node という引数はありません" in text and "device" in text and "command" in text

    def test_good_arguments_still_work(self, api_client):
        c, _ = api_client
        srv = Server(client=c, out=io.StringIO())
        assert not self._call(srv, "run_show", {"device": "vy1", "command": "show version"})["isError"]
        assert not self._call(srv, "get_audit_log", {"limit": 2})["isError"]
        assert not self._call(srv, "list_devices", {})["isError"]
        r = srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "list_devices"}})
        assert not r["result"]["isError"]


# ── 修正 2: VyOS ラボの管理用アドレスがほかのラボと重ならない ──
def test_vyos_lab_subnet_does_not_overlap_other_labs():
    import glob
    import ipaddress
    import os

    import yaml
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    nets = {}
    for f in glob.glob(os.path.join(root, "iac", "**", "*.clab.yml"), recursive=True):
        mgmt = (yaml.safe_load(open(f, encoding="utf-8")) or {}).get("mgmt") or {}
        if mgmt.get("ipv4-subnet"):
            nets[os.path.relpath(f, root)] = ipaddress.ip_network(mgmt["ipv4-subnet"])
    vy = nets.pop(os.path.join("iac", "vyos-lab", "vyos.clab.yml"))
    assert vy == ipaddress.ip_network("172.30.36.0/24")
    assert nets, "ほかのラボの定義が見つかりません"
    for name, n in nets.items():
        assert not vy.overlaps(n), name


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


# ── 本物の VyOS(公式コンテナ 1.3.0-epa2)で見つけたこと ──
class TestFoundOnRealVyos:
    def test_rollback_deletes_new_node_not_only_leaf(self):
        """next-hop だけ消すと VyOS が「next-hop か blackhole が要る」で断る。入れる前に無かった節ごと消す。"""
        before = "set protocols static\nset system host-name 'vyos'"
        after = ("set protocols static route 198.51.100.0/24 next-hop 10.10.0.1\n"
                 "set system host-name 'vy3-lab'")
        rb = V.rollback_lines(before, after)
        assert rb[0] == "delete protocols static route"
        assert "delete system host-name vy3-lab" in rb and "set system host-name 'vyos'" in rb
        assert "set protocols static" in rb
        # 親が無かったときは親ごと。値に空白があっても引用符で 1 語のまま
        rb = V.rollback_lines("set system host-name 'a'",
                              "set system host-name 'a'\nset interfaces ethernet eth1 description 'my link'\n"
                              "set interfaces ethernet eth1 address '10.0.0.1/24'")
        assert rb == ["delete interfaces"]
        rb = V.rollback_lines("set interfaces ethernet eth1 hw-id 'aa'",
                              "set interfaces ethernet eth1 hw-id 'aa'\n"
                              "set interfaces ethernet eth1 description 'my link'")
        assert rb == ["delete interfaces ethernet eth1 description"]

    def test_rollback_of_static_route_goes_through(self, api_client):
        c, fake = api_client
        ch = c.propose("vy1", ["set protocols static route 198.51.100.0/24 next-hop 10.10.0.1"])
        c.apply(ch["id"], approve=True)
        assert "198.51.100.0/24" in c.run("vy1", "show ip route")["output"]
        assert c.rollback(ch["id"], approve=True)["state"] == "rolled_back"
        assert "198.51.100.0/24" not in fake.commands()

    def test_partly_applied_change_can_be_rolled_back(self, api_client):
        c, fake = api_client
        ch = c.propose("vy1", ["set system host-name vy1-part", "set protocols static route 192.0.2.0/24"])
        with pytest.raises(V.VyosError, match="一部の行は入りました"):
            c.apply(ch["id"], approve=True)
        assert "vy1-part" in fake.commands()                  # 断られる前の行は入っている
        got = c.get_change(ch["id"])
        assert got["state"] == "partial" and got["rollback_lines"]
        assert [p["id"] for p in c.pending()] == [ch["id"]]   # 人に見えるように承認待ちへ
        c.rollback(ch["id"], approve=True)
        assert "vy1-part" not in fake.commands() and "host-name 'vy1'" in fake.commands()

    def test_refused_without_change_is_failed(self, api_client):
        c, fake = api_client
        ch = c.propose("vy1", ["set protocols static route 192.0.2.0/24"])
        with pytest.raises(V.VyosError, match="next-hop"):
            c.apply(ch["id"], approve=True)
        assert c.get_change(ch["id"])["state"] == "failed"

    def test_check_without_info_endpoint(self, tmp_path):
        srv, fake = vyos_fake_api.serve(0, name="old", key="admin", has_info=False)
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}"
            s = _settings(tmp_path, f"old={url}", transport="api")
            c = V.VyosClient(s, {"api": V.ApiTransport(s)}, root=str(tmp_path))
            r = c.check("old")
            assert r["api"]["ok"] and "fake" in r["api"]["version"] and r["api"]["hostname"] == "old"
        finally:
            srv.shutdown()
            srv.server_close()
