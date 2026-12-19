"""containerlab で動かす本物の VyOS をニルヴァーナから操作する。

ニルヴァーナの中に VyOS をまねる仕組みは作らず、WSL2 の containerlab で
動いている本物の VyOS(kind: vyosnetworks_vyos)へつなぐ。

入り方は 2 つ:
  api  VyOS の HTTP API(https://<管理IP>/show・/retrieve・/configure …)。
       containerlab の VyOS は最初から HTTP API が有効で、鍵はログインの
       パスワード(既定 admin)と同じ。
  ssh  ssh admin@<管理IP>。show は vyatta-op-cmd-wrapper、設定は vbash の
       スクリプト(configure / set / commit)。ping は SSH だけ。
  auto api を先に試し、届かなければ ssh(既定)。

安全のため:
  - つなぎ先は「ノード一覧に載っている」かつ「許可したネットワーク(既定は
    プライベートアドレスだけ)」の装置だけ。
  - show は自由に、設定は「案を出す(propose)→人が承認して入れる(apply)」の 2 段。
    AI(MCP)ができるのは案を出すことと「入れてほしい」と頼むこと(request)まで。
    入れる・戻すは人だけ(ニルヴァーナの /vyos か、端末の
    python3 -m tools.vyos_mcp approve <ID>)。who="mcp" の apply/rollback は断る。
  - 変更案は JSON に置き、MCP のプロセスとニルヴァーナで同じものを見る
    (NIRVANA_VYOS_CHANGES、既定 vyos_changes.json)。
  - 管理用の eth0・HTTP API・SSH・ログインユーザーを壊す設定、再起動・
    電源断・設定ファイルの読み込み・イメージの追加は入れない。
  - 出力のパスワード・鍵は伏せる。出力は 20,000 文字まで。
  - 操作は JSONL に記録する(NIRVANA_VYOS_AUDIT、既定 vyos_audit.jsonl)。

設定(環境変数):
  NIRVANA_VYOS_NODES       "vy1=172.30.36.11,vy2=172.30.36.12" のように名前=管理IP
  NIRVANA_VYOS_INVENTORY   containerlab inspect --format json の結果のファイル
                           (既定: .netlab/inventory.json と
                            iac/vyos-lab/.netlab/inventory.json があれば読む)
  NIRVANA_VYOS_USER / NIRVANA_VYOS_PASSWORD   既定 admin / admin(ラボの初期値)
  NIRVANA_VYOS_API_KEY     既定はパスワードと同じ
  NIRVANA_VYOS_CA          containerlab の CA(clab-<lab>/.tls/ca/ca.pem)。無ければ
                           証明書を確かめない(ラボ専用。画面に「未確認」と出す)
  NIRVANA_VYOS_TRANSPORT   api / ssh / auto(既定 auto)
  NIRVANA_VYOS_ALLOW       つないでよいネットワーク(カンマ区切り)。既定はプライベート
  NIRVANA_VYOS_TIMEOUT     秒(既定 30)
  NIRVANA_VYOS_CHANGES     変更案を置くファイル(既定 vyos_changes.json)
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import shlex
import threading
import tempfile
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

MAX_OUTPUT = 20000
DEFAULT_ALLOW = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")
DEFAULT_INVENTORIES = (".netlab/inventory.json", "iac/vyos-lab/.netlab/inventory.json",
                       "iac/ai-command-lab/.netlab/inventory.json")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class VyosError(Exception):
    """利用者に見せてよい失敗(つなげない・断った など)。"""


# ──────────────────────────────────────────────
# 設定とノード一覧
# ──────────────────────────────────────────────
@dataclass
class VyosNode:
    name: str
    host: str
    source: str = "env"          # env / inventory
    lab: str = ""
    image: str = ""

    def as_dict(self):
        return {"name": self.name, "host": self.host, "source": self.source,
                "lab": self.lab, "image": self.image}


@dataclass
class Settings:
    user: str = "admin"
    password: str = "admin"
    api_key: str = "admin"
    ca: str = ""
    transport: str = "auto"
    timeout: float = 30.0
    allow: Tuple[str, ...] = DEFAULT_ALLOW
    audit_path: str = "vyos_audit.jsonl"
    changes_path: str = "vyos_changes.json"
    nodes_spec: str = ""
    inventory: str = ""

    @classmethod
    def from_env(cls, env=None) -> "Settings":
        env = os.environ if env is None else env
        pw = env.get("NIRVANA_VYOS_PASSWORD", "admin")
        allow = tuple(a.strip() for a in env.get("NIRVANA_VYOS_ALLOW", "").split(",") if a.strip()) \
            or DEFAULT_ALLOW
        tr = env.get("NIRVANA_VYOS_TRANSPORT", "auto").strip().lower() or "auto"
        if tr not in ("api", "ssh", "auto"):
            tr = "auto"
        try:
            timeout = float(env.get("NIRVANA_VYOS_TIMEOUT", "30"))
        except ValueError:
            timeout = 30.0
        return cls(user=env.get("NIRVANA_VYOS_USER", "admin"), password=pw,
                   api_key=env.get("NIRVANA_VYOS_API_KEY", pw), ca=env.get("NIRVANA_VYOS_CA", ""),
                   transport=tr, timeout=timeout, allow=allow,
                   audit_path=env.get("NIRVANA_VYOS_AUDIT", "vyos_audit.jsonl"),
                   changes_path=env.get("NIRVANA_VYOS_CHANGES", "vyos_changes.json"),
                   nodes_spec=env.get("NIRVANA_VYOS_NODES", ""),
                   inventory=env.get("NIRVANA_VYOS_INVENTORY", ""))

    def public(self) -> dict:
        """画面に出してよい設定(パスワード・鍵は出さない)。"""
        return {"user": self.user, "transport": self.transport, "timeout": self.timeout,
                "allow": list(self.allow), "tls_verified": bool(self.ca),
                "password_is_default": self.password == "admin"}


def _strip_prefix(lab: str, name: str) -> str:
    pre = f"clab-{lab}-" if lab else ""
    if pre and name.startswith(pre):
        return name[len(pre):]
    m = re.match(r"clab-[^-]+-(.+)$", name)
    return m.group(1) if (m and not lab) else name


def parse_inventory(data) -> List[VyosNode]:
    """containerlab inspect --format json の結果から、動いている VyOS だけを取り出す。

    版によって形が違う: {"containers": [...]}(古い)/ {"<lab>": [...]}(新しい)/
    PR の netlab_inventory.py が書く {"<lab>": {"devices": [...]}} も読む。
    """
    groups: List[Tuple[str, list]] = []
    if isinstance(data, list):
        groups.append(("", data))
    elif isinstance(data, dict):
        if isinstance(data.get("containers"), list):
            groups.append(("", data["containers"]))
        for lab, v in data.items():
            if lab == "containers":
                continue
            if isinstance(v, list):
                groups.append((lab, v))
            elif isinstance(v, dict) and isinstance(v.get("devices"), list):
                groups.append((lab, v["devices"]))
    out: List[VyosNode] = []
    for lab, items in groups:
        for c in items:
            if not isinstance(c, dict):
                continue
            kind = str(c.get("kind", ""))
            if "vyos" not in kind.lower():
                continue
            if str(c.get("state", "running")).lower() != "running":
                continue
            ip = str(c.get("ipv4_address") or c.get("mgmt_ipv4") or c.get("host") or "").split("/")[0]
            if not ip:
                continue
            lab_name = lab or str(c.get("lab_name") or c.get("labName") or "")
            name = _strip_prefix(lab_name, str(c.get("name") or c.get("short_name") or ip))
            out.append(VyosNode(name=name, host=ip, source="inventory", lab=lab_name,
                                image=str(c.get("image", ""))))
    return out


def parse_nodes_spec(spec: str) -> List[VyosNode]:
    out = []
    for part in (spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            name, host = (s.strip() for s in part.split("=", 1))
        else:
            name = host = part
        if name and host:
            out.append(VyosNode(name=name, host=host))
    return out


def load_nodes(settings: Settings, root: str = ROOT) -> List[VyosNode]:
    nodes: Dict[str, VyosNode] = {}
    paths = [settings.inventory] if settings.inventory else [os.path.join(root, p) for p in DEFAULT_INVENTORIES]
    for p in paths:
        try:
            with open(p, encoding="utf-8") as f:
                for n in parse_inventory(json.load(f)):
                    nodes.setdefault(n.name, n)
        except (OSError, ValueError):
            continue
    for n in parse_nodes_spec(settings.nodes_spec):   # 手で書いたものが優先
        nodes[n.name] = n
    return list(nodes.values())


def host_allowed(host: str, allow) -> bool:
    """管理 IP が許可したネットワークに入っているか。名前は IP だけ許す
    (http://127.0.0.1:8443 のような試験用の書き方は IP 部分で判断する)。"""
    h = re.sub(r"^https?://", "", host).split("/")[0]
    h = h.rsplit(":", 1)[0] if h.count(":") == 1 else h
    try:
        ip = ipaddress.ip_address(h.strip("[]"))
    except ValueError:
        return False
    for a in allow:
        try:
            if ip in ipaddress.ip_network(a, strict=False):
                return True
        except ValueError:
            continue
    return False


# ──────────────────────────────────────────────
# コマンドの仕分け
# ──────────────────────────────────────────────
_SHELL = re.compile(r"[;|&`$<>\\]|\n")
_SHOW_OK = re.compile(r"^show(\s+[A-Za-z0-9_.:/@'\"=\-+ ]+)?$")
_PING_OK = re.compile(r"^(ping|traceroute)\s+[A-Za-z0-9_.:\-]+(\s+.*)?$")

# 設定のうち、入れるとニルヴァーナから入れなくなる・ラボが壊れるもの
_CFG_FORBID = [
    (re.compile(r"^(set|delete)\s+interfaces\s+ethernet\s+eth0(\s|$)"),
     "管理用の eth0 は変えません(つながらなくなるため)"),
    (re.compile(r"^delete\s+service\s+(https|ssh)(\s|$)"), "HTTP API・SSH は消しません(つながらなくなるため)"),
    (re.compile(r"^set\s+service\s+https\s+api\s+keys"), "HTTP API の鍵は変えません"),
    (re.compile(r"^(set|delete)\s+service\s+https\s+(listen-address|port|certificates)"),
     "HTTP API の待ち受けは変えません"),
    (re.compile(r"^(set|delete)\s+system\s+login\s+user\s+\S+\s+authentication"),
     "ログインのパスワード・鍵は変えません(HTTP API の鍵と同じため)"),
    (re.compile(r"^delete\s+system\s+login(\s|$)"), "ログインユーザーは消しません"),
    (re.compile(r"^delete\s+(system|interfaces|service)\s*$"), "まとめて消す設定は入れません"),
    (re.compile(r"^delete\s*$"), "全部を消す設定は入れません"),
]
_CFG_START = re.compile(r"^(set|delete|comment)\s+\S+")


def classify_show(command: str) -> Tuple[str, str]:
    c = (command or "").strip()
    if not c:
        return "forbid", "空のコマンドです"
    if _SHELL.search(c):
        return "forbid", "記号 ; | & $ ` < > \\ は使えません"
    if _SHOW_OK.match(c):
        return "autonomous", "show は読むだけなので実行します"
    if _PING_OK.match(c):
        return "autonomous", "ping / traceroute は回数を決めて実行します"
    if re.match(r"^(reboot|poweroff|reset|restart|clear|delete|add|install|generate|set|configure|"
                r"load|merge|save|commit|rollback|monitor|telnet|ssh|connect|run)\b", c):
        return "forbid", "この画面から実行するのは show・ping・traceroute だけです"
    return "forbid", "show・ping・traceroute で始まるコマンドだけ実行します"


def classify_config(line: str) -> Tuple[str, str]:
    c = (line or "").strip()
    if not c:
        return "skip", "空の行"
    if c.startswith("#"):
        return "skip", "コメント行"
    if _SHELL.search(c):
        return "forbid", "記号 ; | & $ ` < > \\ は使えません"
    if not _CFG_START.match(c):
        return "forbid", "set・delete・comment で始まる行だけ入れます"
    for rx, why in _CFG_FORBID:
        if rx.search(c):
            return "forbid", why
    return "confirm", "設定は承認してから入れます"


def config_ops(lines: List[str]) -> List[dict]:
    """'set interfaces ethernet eth1 address 10.0.0.1/24' → {"op":"set","path":[...]}。"""
    ops = []
    for ln in lines:
        toks = shlex.split(ln)
        if not toks:
            continue
        ops.append({"op": toks[0], "path": toks[1:]})
    return ops


# ──────────────────────────────────────────────
# 出力の後始末
# ──────────────────────────────────────────────
_SECRET = re.compile(
    r"((?:plaintext-password|encrypted-password|password|pre-shared-secret|secret|"
    r"key|community|authentication\s+md5|private-key|public-keys\s+\S+\s+key)\s+)('[^']*'|\"[^\"]*\"|\S+)",
    re.I)


def mask(text: str) -> str:
    if not text:
        return text
    out = []
    for ln in str(text).splitlines():
        # interfaces の "key" のような普通の語を消しすぎないよう、値の付いた行だけ
        out.append(_SECRET.sub(lambda m: m.group(1) + "'****'", ln))
    return "\n".join(out)


def cap(text: str, limit: int = MAX_OUTPUT) -> str:
    text = text or ""
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…(長いので {limit} 文字で切りました)"


# ──────────────────────────────────────────────
# 入り方: HTTP API
# ──────────────────────────────────────────────
class ApiTransport:
    """VyOS の HTTP API。httpx_transport はテストで偽物を差し込むため。"""
    name = "api"

    def __init__(self, settings: Settings, httpx_transport=None):
        self.s = settings
        self._t = httpx_transport

    def _base(self, host: str) -> str:
        return host if host.startswith(("http://", "https://")) else f"https://{host}"

    def _client(self):
        import httpx
        verify = self.s.ca if self.s.ca else False
        kw = {"timeout": self.s.timeout, "verify": verify, "trust_env": False}
        if self._t is not None:
            kw["transport"] = self._t
        return httpx.Client(**kw)

    def post(self, host: str, endpoint: str, data) -> dict:
        import httpx
        url = self._base(host).rstrip("/") + endpoint
        try:
            with self._client() as cl:
                r = cl.post(url, data={"data": json.dumps(data), "key": self.s.api_key})
        except httpx.HTTPError as e:
            raise VyosError(f"HTTP API に届きません({type(e).__name__}: {e})") from e
        try:
            body = r.json()
        except ValueError:
            raise VyosError(f"HTTP API の応答が JSON ではありません(HTTP {r.status_code})")
        if r.status_code == 401 or (isinstance(body, dict) and "invalid key" in str(body.get("error", "")).lower()):
            raise VyosError("HTTP API の鍵が違います(NIRVANA_VYOS_API_KEY / パスワード)")
        if not isinstance(body, dict):
            raise VyosError("HTTP API の応答の形が想定と違います")
        if not body.get("success"):
            err = str(body.get("error") or f"HTTP {r.status_code}")
            if "empty" in err.lower():      # 空の設定は失敗ではない
                return {"success": True, "data": ""}
            raise VyosError(f"VyOS が断りました: {err}")
        return body

    def info(self, host: str) -> dict:
        """/info(VyOS 1.5 の新しめの版から)。無い版(1.3・1.4 など。本物の 1.3 で 404 を確認)は
        /show version と /retrieve の host-name で代わりに調べる。"""
        import httpx
        url = self._base(host).rstrip("/") + "/info"
        try:
            with self._client() as cl:
                r = cl.get(url)
        except httpx.HTTPError as e:
            raise VyosError(f"HTTP API に届きません({type(e).__name__})") from e
        try:
            body = r.json() if r.status_code != 404 else None
        except ValueError:
            body = None
        if isinstance(body, dict):
            return body.get("data", body)
        ver = self.show(host, "show version")
        m = re.search(r"^Version:\s*(.+)$", ver, re.M)
        hn = self.post(host, "/retrieve", {"op": "showConfig", "path": ["system", "host-name"]})
        data = hn.get("data") if isinstance(hn.get("data"), dict) else {}
        return {"version": m.group(1).strip() if m else "", "hostname": data.get("host-name", "")}

    def show(self, host: str, command: str) -> str:
        path = shlex.split(command)[1:]
        body = self.post(host, "/show", {"op": "show", "path": path})
        return str(body.get("data") or "")

    def config_commands(self, host: str) -> str:
        return self.show(host, "show configuration commands")

    def ping(self, host: str, command: str) -> str:
        raise VyosError("ping・traceroute は SSH で実行します(NIRVANA_VYOS_TRANSPORT=ssh か auto)")

    def configure(self, host: str, lines: List[str], save: bool = False) -> str:
        body = self.post(host, "/configure", config_ops(lines))
        msg = str(body.get("data") or "")
        if save:
            self.post(host, "/config-file", {"op": "save"})
            msg = (msg + "\n" if msg else "") + "保存しました(config.boot)"
        return msg


# ──────────────────────────────────────────────
# 入り方: SSH
# ──────────────────────────────────────────────
OP_WRAPPER = "/opt/vyatta/bin/vyatta-op-cmd-wrapper"
SCRIPT_HEAD = "source /opt/vyatta/etc/functions/script-template\n"


class SshTransport:
    """ssh admin@<管理IP>。client_factory はテストで偽物を差し込むため。"""
    name = "ssh"

    def __init__(self, settings: Settings, client_factory: Optional[Callable] = None):
        self.s = settings
        self._factory = client_factory

    def _connect(self, host: str):
        h = re.sub(r"^https?://", "", host).split("/")[0]
        port = 22
        if h.count(":") == 1:
            h, p = h.split(":")
            port = int(p)
        if self._factory:
            cl = self._factory()
        else:
            import paramiko
            cl = paramiko.SSHClient()
            # ラボの装置は作り直すたびに鍵が変わるので、ここでは確かめない(ラボ専用)
            cl.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            cl.connect(h, port=port, username=self.s.user, password=self.s.password,
                       timeout=self.s.timeout, look_for_keys=False, allow_agent=False)
        except Exception as e:  # noqa: BLE001
            raise VyosError(f"SSH でつなげません({type(e).__name__}: {e})") from e
        return cl

    def _run(self, host: str, cmd: str, stdin_text: str = "") -> str:
        cl = self._connect(host)
        try:
            i, o, e = cl.exec_command(cmd, timeout=self.s.timeout)
            if stdin_text:
                i.write(stdin_text)
                i.flush()
                try:
                    i.channel.shutdown_write()
                except Exception:  # noqa: BLE001
                    pass
            out = o.read().decode("utf-8", "replace")
            err = e.read().decode("utf-8", "replace")
        finally:
            cl.close()
        return out + (("\n" + err) if err.strip() else "")

    def info(self, host: str) -> dict:
        out = self._run(host, f"{OP_WRAPPER} show version")
        ver = re.search(r"^Version:\s*(.+)$", out, re.M)
        try:
            hn = self._run(host, "hostname").strip().splitlines()
        except VyosError:
            hn = []
        return {"version": ver.group(1).strip() if ver else "", "hostname": hn[-1].strip() if hn else ""}

    def show(self, host: str, command: str) -> str:
        return self._run(host, OP_WRAPPER + " " + " ".join(shlex.quote(t) for t in shlex.split(command)))

    def config_commands(self, host: str) -> str:
        return self.show(host, "show configuration commands")

    def ping(self, host: str, command: str) -> str:
        return self._run(host, OP_WRAPPER + " " + " ".join(shlex.quote(t) for t in shlex.split(command)))

    def configure(self, host: str, lines: List[str], save: bool = False) -> str:
        body = SCRIPT_HEAD + "configure\n" + "".join(ln.strip() + "\n" for ln in lines) + "commit\n"
        if save:
            body += "save\n"
        body += "exit\n"
        out = self._run(host, "vbash -s", stdin_text=body)
        if re.search(r"(Commit failed|Set failed|Delete failed|is not valid|Invalid command)", out, re.I):
            raise VyosError("VyOS が設定を断りました:\n" + out.strip())
        return out


def _ping_command(command: str) -> str:
    """ping は回数を決めないと終わらないので count を付ける(最大 10)。"""
    toks = shlex.split(command)
    if toks and toks[0] == "ping":
        if "count" in toks:
            i = toks.index("count")
            try:
                n = max(1, min(10, int(toks[i + 1])))
            except (IndexError, ValueError):
                n = 4
            toks[i + 1:i + 2] = [str(n)]
        else:
            toks += ["count", "4"]
    return " ".join(toks)


# ──────────────────────────────────────────────
# 本体
# ──────────────────────────────────────────────
@dataclass
class Change:
    id: str
    node: str
    lines: List[str]
    rejected: List[dict]
    created: float
    reason: str = ""
    state: str = "proposed"          # proposed / applying / applied / partial / rolled_back / failed
    before: str = ""
    after: str = ""
    result: str = ""
    rollback_lines: List[str] = field(default_factory=list)
    proposer: str = "ui"              # 案を出した人(ui / mcp / ai)
    request: str = ""                 # AI が頼んだこと: "" / apply / rollback
    request_save: bool = False
    requested_at: float = 0.0
    requested_by: str = ""
    decided_by: str = ""              # 入れた・戻した人
    updated: float = 0.0

    _STORED = ("id", "node", "lines", "rejected", "created", "reason", "state", "result",
               "rollback_lines", "proposer", "request", "request_save", "requested_at",
               "requested_by", "decided_by", "updated")

    def as_dict(self):
        return {k: getattr(self, k) for k in self._STORED}

    @classmethod
    def from_dict(cls, d: dict) -> "Change":
        kw = {k: d[k] for k in cls._STORED if k in d}
        kw.setdefault("lines", [])
        kw.setdefault("rejected", [])
        kw.setdefault("created", 0.0)
        return cls(**kw)


def _set_lines(text: str) -> List[str]:
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip().startswith("set ")]


def _cfg_tokens(line: str) -> List[str]:
    """'set a b 'c d'' → ['a', 'b', 'c d'](set/delete は外す)。"""
    try:
        toks = shlex.split(line)
    except ValueError:
        toks = line.split()
    return toks[1:] if toks and toks[0] in ("set", "delete") else toks


def rollback_lines(before: str, after: str) -> List[str]:
    """入れる前と後の 'show configuration commands' を比べ、元に戻す行を作る。
    増えた set 行 → 入れる前に無かったいちばん浅い節を delete、消えた set 行 → set。

    葉だけを delete すると、VyOS が親の節を中身の無いまま残して断ることがある
    (例: static route の next-hop だけ消すと「next-hop か blackhole が要る」で commit が失敗。
    本物の VyOS 1.3 で確認)。だから入れる前に無かった節ごと消す。"""
    b, a = _set_lines(before), _set_lines(after)
    bs, as_ = set(b), set(a)
    added = [ln for ln in a if ln not in bs]
    removed = [ln for ln in b if ln not in as_]
    before_paths = [_cfg_tokens(ln) for ln in b]
    prefixes = set()
    for t in before_paths:
        for k in range(1, len(t) + 1):
            prefixes.add(tuple(t[:k]))
    dels: List[tuple] = []
    for ln in added:
        t = _cfg_tokens(ln)
        cut = next((t[:k] for k in range(1, len(t) + 1) if tuple(t[:k]) not in prefixes), t)
        cut = tuple(cut)
        if any(cut[:len(d)] == d for d in dels):       # もっと浅い節を消すので要らない
            continue
        dels = [d for d in dels if d[:len(cut)] != cut]  # この節の下にある delete は要らない
        dels.append(cut)
    return ["delete " + shlex.join(list(d)) for d in dels] + removed


class VyosClient:
    def __init__(self, settings: Optional[Settings] = None, transports: Optional[dict] = None,
                 root: str = ROOT):
        self.s = settings or Settings.from_env()
        self.root = root
        self.transports = transports or {"api": ApiTransport(self.s), "ssh": SshTransport(self.s)}
        self.changes: Dict[str, Change] = {}
        self._lock = threading.Lock()
        self._store_lock = threading.RLock()

    # ── ノード ──
    def nodes(self) -> List[VyosNode]:
        return load_nodes(self.s, self.root)

    def node(self, name: str) -> VyosNode:
        for n in self.nodes():
            if n.name == name:
                if not host_allowed(n.host, self.s.allow):
                    raise VyosError(f"{name} の管理 IP {n.host} は許可したネットワーク"
                                    f"({', '.join(self.s.allow)})の外です")
                return n
        raise VyosError(f"ノード {name!r} が見つかりません(NIRVANA_VYOS_NODES か inventory.json を確認)")

    def _order(self, want: str = "") -> List[str]:
        t = want or self.s.transport
        if t == "auto":
            return [k for k in ("api", "ssh") if k in self.transports]
        return [t] if t in self.transports else []

    def _call(self, name: str, fn: str, *args, prefer: str = ""):
        n = self.node(name)
        errs = []
        for key in self._order(prefer):
            try:
                return getattr(self.transports[key], fn)(n.host, *args), key
            except VyosError as e:
                errs.append(f"{key}: {e}")
                # 鍵違い・設定を断られた は別の入り方でも同じなので止める
                if "鍵が違" in str(e) or "断り" in str(e):
                    break
        raise VyosError(" / ".join(errs) or "入り方がありません")

    # ── 記録 ──
    def audit(self, event: dict):
        rec = dict(event, ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        path = self.s.audit_path
        if not os.path.isabs(path):
            path = os.path.join(self.root, path)
        try:
            with self._lock, open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def audit_tail(self, n: int = 50) -> List[dict]:
        path = self.s.audit_path
        if not os.path.isabs(path):
            path = os.path.join(self.root, path)
        try:
            with open(path, encoding="utf-8") as f:
                lines = f.readlines()[-n:]
        except OSError:
            return []
        out = []
        for ln in lines:
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
        return out

    # ── 変更案の置き場(MCP のプロセスとニルヴァーナで共有する) ──
    KEEP_CHANGES = 200

    def _changes_file(self) -> str:
        path = self.s.changes_path
        return path if os.path.isabs(path) else os.path.join(self.root, path)

    def _read_changes(self) -> Dict[str, Change]:
        try:
            with open(self._changes_file(), encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        out = {}
        for d in data.get("changes", []) if isinstance(data, dict) else []:
            try:
                ch = Change.from_dict(d)
            except TypeError:
                continue
            out[ch.id] = ch
        return out

    def _write_changes(self):
        path = self._changes_file()
        keep = sorted(self.changes.values(), key=lambda c: c.created)[-self.KEEP_CHANGES:]
        self.changes = {c.id: c for c in keep}
        d = os.path.dirname(path) or "."
        try:
            fd, tmp = tempfile.mkstemp(prefix=".vyos_changes.", dir=d)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"changes": [c.as_dict() for c in keep]}, f, ensure_ascii=False, indent=1)
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        except OSError:
            pass

    @contextmanager
    def _store(self):
        """ファイルの錠をかけて読み直し、抜けるときに書き戻す。"""
        with self._store_lock:
            lockf = None
            try:
                lockf = open(self._changes_file() + ".lock", "a")
                try:
                    import fcntl
                    fcntl.flock(lockf, fcntl.LOCK_EX)
                except (ImportError, OSError):
                    pass
            except OSError:
                lockf = None
            try:
                on_disk = self._read_changes()
                for cid, ch in on_disk.items():
                    mine = self.changes.get(cid)
                    if mine and mine.updated > ch.updated:
                        continue
                    if mine:       # 手元にだけある入れる前後の設定は残す
                        ch.before, ch.after = mine.before, mine.after
                    self.changes[cid] = ch
                yield self.changes
                self._write_changes()
            finally:
                if lockf:
                    lockf.close()

    def get_change(self, change_id: str) -> dict:
        with self._store() as chs:
            ch = chs.get(change_id)
        if not ch:
            raise VyosError("その変更案は見つかりません")
        return ch.as_dict()

    def list_changes(self, limit: int = 50) -> List[dict]:
        with self._store() as chs:
            items = sorted(chs.values(), key=lambda c: c.created, reverse=True)
        return [c.as_dict() for c in items[:max(1, limit)]]

    def pending(self) -> List[dict]:
        """人の判断を待っているもの(案のまま・戻してほしいと頼まれたもの)。"""
        with self._store() as chs:
            items = [c for c in chs.values()
                     if c.state in ("proposed", "partial")
                     or (c.state == "applied" and c.request == "rollback")]
        items.sort(key=lambda c: (0 if c.request else 1, -c.created))
        return [c.as_dict() for c in items]

    def request(self, change_id: str, action: str, save: bool = False, who: str = "mcp") -> dict:
        """AI が「入れてほしい / 戻してほしい」と頼むだけ。装置には触らない。"""
        if action not in ("apply", "rollback"):
            raise VyosError("頼めるのは apply か rollback だけです")
        with self._store() as chs:
            ch = chs.get(change_id)
            if not ch:
                raise VyosError("その変更案は見つかりません(作り直してください)")
            if action == "apply" and ch.state != "proposed":
                raise VyosError(f"この変更案は {ch.state} です")
            if action == "rollback" and ch.state not in ("applied", "partial"):
                raise VyosError("元に戻せる変更がありません")
            if action == "apply" and not ch.lines:
                raise VyosError("入れられる行がありません")
            ch.request, ch.request_save = action, bool(save) if action == "apply" else False
            ch.requested_at, ch.requested_by, ch.updated = time.time(), who, time.time()
            d = ch.as_dict()
        self.audit({"who": who, "node": ch.node, "action": "request_" + action, "change": ch.id,
                    "saved": d["request_save"]})
        return d

    @staticmethod
    def _human_only(who: str, what: str):
        if who in ("mcp", "ai"):
            raise VyosError(f"{what}のは人だけです。AI は request_{'apply' if what == '入れる' else 'rollback'}"
                            " で頼み、人がニルヴァーナの /vyos か端末で承認します")

    # ── 操作 ──
    def check(self, name: str) -> dict:
        n = self.node(name)
        res = {"node": name, "host": n.host, "api": None, "ssh": None}
        for key in ("api", "ssh"):
            if key not in self.transports:
                continue
            try:
                info = self.transports[key].info(n.host)
                res[key] = {"ok": True, "version": info.get("version", ""), "hostname": info.get("hostname", "")}
            except VyosError as e:
                res[key] = {"ok": False, "error": str(e)}
        return res

    def run(self, name: str, command: str, who: str = "ui") -> dict:
        level, why = classify_show(command)
        if level != "autonomous":
            self.audit({"who": who, "node": name, "action": "run", "command": command,
                        "result": "rejected", "reason": why})
            raise VyosError(why)
        is_ping = bool(re.match(r"^(ping|traceroute)\b", command.strip()))
        cmd = _ping_command(command.strip()) if is_ping else command.strip()
        try:
            out, via = self._call(name, "ping" if is_ping else "show", cmd,
                                  prefer="ssh" if is_ping and self.s.transport == "auto" else "")
        except VyosError as e:
            self.audit({"who": who, "node": name, "action": "run", "command": cmd, "result": "error",
                        "reason": str(e)})
            raise
        out = cap(mask(out))
        self.audit({"who": who, "node": name, "action": "run", "command": cmd, "result": "ok", "via": via,
                    "chars": len(out)})
        return {"node": name, "command": cmd, "via": via, "output": out}

    def config(self, name: str, who: str = "ui") -> dict:
        out, via = self._call(name, "config_commands")
        self.audit({"who": who, "node": name, "action": "config", "result": "ok", "via": via})
        return {"node": name, "via": via, "config": cap(mask(out))}

    def propose(self, name: str, lines, reason: str = "", who: str = "ui") -> dict:
        self.node(name)
        if isinstance(lines, str):
            lines = lines.splitlines()
        ok, rejected = [], []
        for ln in lines:
            level, why = classify_config(ln)
            if level == "skip":
                continue
            if level == "forbid":
                rejected.append({"line": ln.strip(), "reason": why})
            else:
                ok.append(ln.strip())
        now = time.time()
        ch = Change(id=uuid.uuid4().hex[:10], node=name, lines=ok, rejected=rejected,
                    created=now, reason=reason, proposer=who, updated=now)
        with self._store() as chs:
            chs[ch.id] = ch
        self.audit({"who": who, "node": name, "action": "propose", "change": ch.id, "lines": ok,
                    "rejected": rejected, "reason": reason})
        return ch.as_dict()

    def apply(self, change_id: str, approve: bool = False, save: bool = False, who: str = "ui") -> dict:
        self._human_only(who, "入れる")
        with self._store() as chs:
            ch = chs.get(change_id)
            if not ch:
                raise VyosError("その変更案は見つかりません(作り直してください)")
            if not approve:
                raise VyosError("承認(approve)が無いので入れません")
            if ch.state != "proposed":
                raise VyosError(f"この変更案は {ch.state} です")
            if not ch.lines:
                raise VyosError("入れられる行がありません")
            ch.state, ch.updated = "applying", time.time()     # 二重に入れないための印
        try:
            ch.before, _ = self._call(ch.node, "config_commands")
            res, via = self._call(ch.node, "configure", ch.lines, save)
            ch.after, _ = self._call(ch.node, "config_commands")
        except VyosError as e:
            # VyOS は節ごとに commit するので、断られても一部の行は入っていることがある
            # (本物の 1.3 で、host-name だけ入り static route は断られたのを確認)。
            # 入れる前の設定が取れていれば今の設定と比べ、変わっていたら partial にして戻せるようにする。
            state, rb = "failed", []
            if ch.before:
                try:
                    ch.after, _ = self._call(ch.node, "config_commands")
                    if _set_lines(ch.after) != _set_lines(ch.before):
                        state, rb = "partial", rollback_lines(ch.before, ch.after)
                except VyosError:
                    pass
            msg = str(e) + ("\n一部の行は入りました。元に戻すと入れる前の設定に戻ります。" if state == "partial" else "")
            with self._store() as chs:
                ch.state, ch.result, ch.updated, ch.decided_by = state, msg, time.time(), who
                ch.rollback_lines = rb
                chs[ch.id] = ch
            self.audit({"who": who, "node": ch.node, "action": "apply", "change": ch.id, "result": "error",
                        "reason": str(e), "partial": state == "partial"})
            if state == "partial":
                raise VyosError(msg) from e
            raise
        with self._store() as chs:
            ch.state = "applied"
            ch.result = cap(mask(res)) or "入れました"
            ch.rollback_lines = rollback_lines(ch.before, ch.after)
            ch.request, ch.request_save, ch.decided_by, ch.updated = "", False, who, time.time()
            chs[ch.id] = ch
        self.audit({"who": who, "node": ch.node, "action": "apply", "change": ch.id, "lines": ch.lines,
                    "result": "ok", "via": via, "saved": save})
        d = ch.as_dict()
        d["diff"] = {"added": [ln for ln in _set_lines(ch.after) if ln not in set(_set_lines(ch.before))],
                     "removed": [ln for ln in _set_lines(ch.before) if ln not in set(_set_lines(ch.after))]}
        return d

    def rollback(self, change_id: str, approve: bool = False, who: str = "ui") -> dict:
        self._human_only(who, "戻す")
        with self._store() as chs:
            ch = chs.get(change_id)
            if not ch or ch.state not in ("applied", "partial"):
                raise VyosError("元に戻せる変更がありません")
            if not approve:
                raise VyosError("承認(approve)が無いので戻しません")
            if not ch.rollback_lines:
                ch.state, ch.request, ch.decided_by, ch.updated = "rolled_back", "", who, time.time()
                return ch.as_dict()
        res, via = self._call(ch.node, "configure", ch.rollback_lines, False)
        with self._store() as chs:
            ch.state = "rolled_back"
            ch.result = cap(mask(res)) or "元に戻しました"
            ch.request, ch.decided_by, ch.updated = "", who, time.time()
            chs[ch.id] = ch
        self.audit({"who": who, "node": ch.node, "action": "rollback", "change": ch.id,
                    "lines": ch.rollback_lines, "result": "ok", "via": via})
        return ch.as_dict()


AI_SYSTEM = (
    "あなたは VyOS 1.5 のネットワーク技術者です。利用者の依頼を満たす VyOS の設定コマンドを"
    "1 行に 1 つ、set / delete で始まる形だけで出してください。説明・コードブロック・commit・save・"
    "configure は書かないでください。管理用の eth0、service https、service ssh、system login は変えないでください。"
)


def ai_prompt(request: str, current_config: str) -> str:
    return (f"今の設定(show configuration commands):\n{current_config[:6000]}\n\n"
            f"依頼:\n{request}\n\nVyOS の set / delete 行だけを出してください。")


def ai_lines(text: str) -> List[str]:
    """LLM の答えから set/delete/comment 行だけを拾う(説明やコードブロックは捨てる)。"""
    out = []
    for ln in (text or "").splitlines():
        ln = ln.strip().strip("`").strip()
        ln = re.sub(r"^[-*\d.)\s]+(?=(set|delete|comment)\s)", "", ln)
        if re.match(r"^(set|delete|comment)\s+\S", ln):
            out.append(ln)
    return out


_client: Optional[VyosClient] = None


def get_client() -> VyosClient:
    """アプリ全体で 1 つ(変更案を覚えておくため)。設定は起動時の環境変数。"""
    global _client
    if _client is None:
        _client = VyosClient()
    return _client


def reset_client(client: Optional[VyosClient] = None):
    global _client
    _client = client
