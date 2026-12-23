#!/usr/bin/env python3
"""AI コマンド実行ラボの「機器の一覧」を作る小さな道具。

MCP サーバ(tools/netlab/、設計メモ docs/ai-driven-command-lab.md)が
機器を見つけるときと同じ決まりで、containerlab の結果を読みます。

- ``make up`` が書いた ``.netlab/inventory.json``(``containerlab inspect --format json``)を読む
- ``state`` が ``running`` のものだけ
- コンテナ名 ``clab-<ラボ名>-<ノード名>`` からノード名を取り出す
- 管理 IP(``172.30.30.11/24`` のようにプレフィクス付きで返る)の ``/24`` を外し、
  トポロジに書いた管理サブネットの中にあるものだけ

``--check`` はトポロジファイルだけを見て、書き方の間違いを探します(機器は立てません)。

標準ライブラリだけで動きます。PyYAML があればそれでトポロジを読み、
無ければこのラボのひな形が使う書き方だけを読む簡単な読み取りに切り替えます。
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys
from pathlib import Path

# このラボで使う kind と、AI がつなぐ方法
ACCESS = {
    "cisco_iol": "ssh admin@<IP>(パスワード admin)",
    "frr": "ssh admin@<IP>(vtysh が開く)",
    "vyosnetworks_vyos": "ssh admin@<IP>(パスワード admin)",
    "nokia_srlinux": "ssh admin@<IP>(パスワード NokiaSrl1!)、gNMI は <IP>:57400",
    # vrnetlab の VM。起動に数分かかる(KVM が要る)
    "cisco_vios": "ssh admin@<IP>(パスワード admin、VM の起動に数分)",
    # 監視・攻撃役などの部品。AI がつなぐ機器の一覧には入れない(read_devices で外す)
    "linux": "docker exec -it clab-<LAB>-<NAME> sh(監視などの部品)",
}
# AI がつなぐ機器ではない kind
HELPER_KINDS = {"linux"}
# containerlab が同じ機器として受け付ける別名
KIND_ALIAS = {"srl": "nokia_srlinux"}
# リンクの端に書ける、ノードではない特別な名前(containerlab の短い書き方)
#   host:<IF>     線の片側を containerlab を動かしている Linux に出す
#   macvlan:<IF>  Linux の物理 IF に macvlan でつなぐ
#   mgmt-net:<IF> 管理ネットワークのブリッジにつなぐ
SPECIAL_ENDPOINTS = {"host", "macvlan", "mgmt-net"}

_ENV_RE = re.compile(r"\$\{(\w+)(?::?[=-]([^}]*))?\}")


def expand_env(text: str, env: dict | None = None) -> str:
    """containerlab と同じく ${VAR:=既定値} を展開する(よく使う形だけ)。"""
    env = os.environ if env is None else env

    def repl(m: re.Match) -> str:
        val = env.get(m.group(1))
        if val:
            return val
        return m.group(2) if m.group(2) is not None else ""

    return _ENV_RE.sub(repl, text)


# ---------------------------------------------------------------- トポロジを読む

def _parse_yaml(text: str) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError:
        return _parse_simple(text)
    return yaml.safe_load(text) or {}


def _parse_simple(text: str) -> dict:
    """PyYAML が無いとき用。このフォルダのひな形の書き方(2 つずつの字下げ)だけ読む。"""
    topo: dict = {"mgmt": {}, "topology": {"nodes": {}, "links": []}}
    section = node = None
    for raw in text.splitlines():
        line = raw.split(" #")[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        key, _, val = line.strip().partition(":")
        val = val.strip().strip('"')
        if indent == 0:
            section = key
            if key == "name":
                topo["name"] = val
        elif section == "mgmt" and indent == 2:
            topo["mgmt"][key] = val
        elif section and section.startswith("topology") and indent == 2:
            section = "topology." + key
        elif section == "topology.nodes":
            if indent == 4:
                node = key
                topo["topology"]["nodes"][node] = {}
            elif indent == 6 and node:
                if val.startswith("[") and val.endswith("]"):
                    val = [v.strip().strip('"') for v in val[1:-1].split(",") if v.strip()]
                topo["topology"]["nodes"][node][key] = val
        elif section == "topology.links" and line.strip().startswith("- endpoints:"):
            ends = re.findall(r'"([^"]+)"', line)
            topo["topology"]["links"].append({"endpoints": ends})
    return topo


def load_topology(path: str | Path, env: dict | None = None) -> dict:
    text = expand_env(Path(path).read_text(encoding="utf-8"), env)
    topo = _parse_yaml(text)
    nodes = {}
    defaults = (topo.get("topology") or {}).get("defaults") or {}
    for name, cfg in ((topo.get("topology") or {}).get("nodes") or {}).items():
        cfg = {**defaults, **(cfg or {})}
        kind = cfg.get("kind", "")
        nodes[name] = {
            "kind": KIND_ALIAS.get(kind, kind),
            "type": str(cfg.get("type", "") or "").lower(),
            "image": cfg.get("image", ""),
            "mgmt_ipv4": cfg.get("mgmt-ipv4", ""),
            "startup_config": cfg.get("startup-config", ""),
        }
    links = []
    for ln in (topo.get("topology") or {}).get("links") or []:
        links.append(list(ln.get("endpoints") or []))
    return {
        "name": topo.get("name", ""),
        "subnet": (topo.get("mgmt") or {}).get("ipv4-subnet", ""),
        "nodes": nodes,
        "links": links,
    }


# ---------------------------------------------------------------- 書き方の確認

_IOL_IF = re.compile(r"^(?:Ethernet|e)(\d+)/(\d+)$", re.I)
_ETH_IF = re.compile(r"^eth(\d+)$")
_SRL_IF = re.compile(r"^(?:e1-(\d+)|ethernet-1/(\d+))$")
# containerlab の cisco_vios が受け付ける形(nodes/cisco_vios/cisco-vios.go)
_VIOS_IF = re.compile(r"^(?:eth(\d+)|(?:Gi|GigabitEthernet)\s?(\d+))$")


def _is_l2(node: dict) -> bool:
    if node["type"]:
        return node["type"] == "l2"
    # containerlab と同じ: type が無ければイメージ名に l2 が入っているかで決まる
    return "l2" in node["image"].rsplit("/", 1)[-1].lower()


def check_topology(topo: dict, base_dir: str | Path = ".") -> list[str]:
    """間違いの一覧を返す(空なら問題なし)。"""
    errs: list[str] = []
    if not topo["name"]:
        errs.append("name がありません")
    try:
        subnet = ipaddress.ip_network(topo["subnet"])
    except ValueError:
        errs.append(f"mgmt の ipv4-subnet が読めません: {topo['subnet']!r}")
        subnet = None
    seen_ip: dict[str, str] = {}
    for name, n in topo["nodes"].items():
        if n["kind"] not in ACCESS:
            errs.append(f"{name}: kind {n['kind']!r} はこのラボでは使いません({', '.join(ACCESS)})")
        if n["kind"] == "cisco_iol":
            if n["type"] not in ("", "iol", "l2"):
                errs.append(f"{name}: type は iol か l2 です({n['type']!r})")
            tag = n["image"].rsplit(":", 1)[-1] if ":" in n["image"] else ""
            if _is_l2(n) and not tag.lower().startswith("l2-"):
                errs.append(f"{name}: L2 なのにイメージ {n['image']!r} が L2 版に見えません(タグは L2-<版>)")
            if not _is_l2(n) and tag.lower().startswith("l2-"):
                errs.append(f"{name}: L2 版のイメージ {n['image']!r} に type: l2 がありません")
        if n["kind"] == "cisco_vios" and n["type"] not in ("", "router", "switch"):
            errs.append(f"{name}: vIOS の type は router か switch です({n['type']!r})")
        ip = n["mgmt_ipv4"]
        if not ip:
            errs.append(f"{name}: mgmt-ipv4 がありません(MCP サーバは固定の管理 IP で機器を探します)")
        else:
            try:
                addr = ipaddress.ip_address(ip)
            except ValueError:
                errs.append(f"{name}: mgmt-ipv4 が読めません: {ip!r}")
            else:
                if subnet and addr not in subnet:
                    errs.append(f"{name}: mgmt-ipv4 {ip} が管理サブネット {subnet} の外です")
                if ip in seen_ip:
                    errs.append(f"{name}: mgmt-ipv4 {ip} が {seen_ip[ip]} と同じです")
                seen_ip[ip] = name
        sc = n["startup_config"]
        if sc and not (Path(base_dir) / sc).is_file():
            errs.append(f"{name}: startup-config のファイル {sc} がありません")
        elif sc and n["kind"] == "vyosnetworks_vyos":
            # VyOS の startup-config は containerlab の既定の設定を丸ごと置き換える
            # ので、ログイン・SSH・管理 IF を自分で書いておかないと入れなくなる
            body = (Path(base_dir) / sc).read_text(encoding="utf-8")
            for need in ("ethernet eth0", "user admin", "ssh {"):
                if need not in body:
                    errs.append(f"{name}: {sc} に {need!r} がありません(VyOS は既定の設定が置き換わります)")
    used: dict[str, int] = {}
    for ends in topo["links"]:
        if len(ends) != 2:
            errs.append(f"リンクの端は 2 つです: {ends}")
            continue
        for ep in ends:
            node, _, intf = ep.partition(":")
            if node in SPECIAL_ENDPOINTS and node not in topo["nodes"]:
                if not intf:
                    errs.append(f"リンク {ep}: {node}: の後ろに Linux 側の IF 名がありません")
                elif len(intf) > 15:
                    errs.append(f"リンク {ep}: Linux の IF 名は 15 文字までです({intf})")
                continue
            if node not in topo["nodes"]:
                errs.append(f"リンク {ep}: ノード {node} がありません")
                continue
            kind = topo["nodes"][node]["kind"]
            if kind == "cisco_iol":
                m = _IOL_IF.match(intf)
                if not m:
                    errs.append(f"リンク {ep}: IOL のインタフェースは Ethernet<スロット>/<ポート> です")
                elif (m.group(1), m.group(2)) == ("0", "0"):
                    errs.append(f"リンク {ep}: Ethernet0/0 は管理用です(データは Ethernet0/1 から)")
                elif int(m.group(2)) > 3:
                    errs.append(f"リンク {ep}: IOL のポートは 0〜3 です(4 つ目の次は Ethernet1/0)")
            elif kind in ("frr", "vyosnetworks_vyos"):
                m = _ETH_IF.match(intf)
                label = "FRR" if kind == "frr" else "VyOS"
                if not m or m.group(1) == "0":
                    errs.append(f"リンク {ep}: {label} のインタフェースは eth1, eth2, …(eth0 は管理用)")
            elif kind == "nokia_srlinux":
                m = _SRL_IF.match(intf)
                if not m or (m.group(1) or m.group(2)) == "0":
                    errs.append(f"リンク {ep}: SR Linux のインタフェースは e1-1 か ethernet-1/1 の形です")
            elif kind == "cisco_vios":
                m = _VIOS_IF.match(intf)
                if not m or m.group(1) == "0":
                    errs.append(f"リンク {ep}: vIOS のインタフェースは eth1, eth2, …(eth0 は管理用)か Gi<番号> です")
            key = f"{node}:{intf.lower()}"
            used[key] = used.get(key, 0) + 1
    for key, cnt in used.items():
        if cnt > 1:
            errs.append(f"{key} が {cnt} 本のリンクで使われています")
    return errs


# ---------------------------------------------------------------- 一覧を作る

def read_devices(inventory: dict, topo: dict) -> tuple[list[dict], list[str]]:
    """inspect の JSON から、AI がつないでよい機器だけを返す。"""
    try:
        subnet = ipaddress.ip_network(topo["subnet"])
    except ValueError:
        subnet = None
    lab = topo["name"]
    prefix = f"clab-{lab}-"
    devices: list[dict] = []
    skipped: list[str] = []
    rows = inventory.get(lab)
    if rows is None:
        # ラボ名が違うときは全部見て、名前で絞る
        rows = [r for v in inventory.values() if isinstance(v, list) for r in v]
    for r in rows:
        cname = r.get("name", "")
        if not cname.startswith(prefix):
            skipped.append(f"{cname}: ラボ {lab} の機器ではありません")
            continue
        node = cname[len(prefix):]
        if r.get("state") != "running":
            skipped.append(f"{node}: 動いていません(state={r.get('state')})")
            continue
        ip_raw = (r.get("ipv4_address") or "").split("/")[0]
        try:
            ip = ipaddress.ip_address(ip_raw)
        except ValueError:
            skipped.append(f"{node}: 管理 IP がありません")
            continue
        if subnet and ip not in subnet:
            skipped.append(f"{node}: 管理 IP {ip} が {subnet} の外です")
            continue
        tnode = topo["nodes"].get(node, {})
        kind = r.get("kind") or tnode.get("kind", "")
        kind = KIND_ALIAS.get(kind, kind)
        if kind in HELPER_KINDS:
            skipped.append(f"{node}: 監視などの部品なので、AI がつなぐ機器には入れません")
            continue
        devices.append({
            "name": node,
            "kind": kind,
            "role": "L2 スイッチ" if (kind == "cisco_iol" and _is_l2({**tnode, "image": r.get("image", tnode.get("image", ""))}))
                    or (kind == "cisco_vios" and (tnode.get("type") or r.get("type")) == "switch")
                    else ("ルータ" if kind else ""),
            "ip": str(ip),
            "image": r.get("image", ""),
            "access": ACCESS.get(kind, "(このラボでは使わない kind)").replace("<IP>", str(ip)),
        })
    devices.sort(key=lambda d: d["name"])
    return devices, skipped


def _table(devices: list[dict]) -> str:
    if not devices:
        return "動いている機器はありません。"
    head = ["機器", "種類", "管理 IP", "入り方"]
    rows = [[d["name"], f"{d['kind']}({d['role']})", d["ip"], d["access"]] for d in devices]
    return "\n".join(" | ".join(c) for c in [head] + rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--topology", required=True, help="トポロジファイル(*.clab.yml)")
    ap.add_argument("--inventory", default=".netlab/inventory.json")
    ap.add_argument("--check", action="store_true", help="トポロジの書き方だけ確かめる")
    ap.add_argument("--json", action="store_true", help="一覧を JSON で出す")
    a = ap.parse_args(argv)

    topo = load_topology(a.topology)
    if a.check:
        errs = check_topology(topo, Path(a.topology).parent)
        if errs:
            print(f"{a.topology}: 直すところが {len(errs)} 件あります")
            for e in errs:
                print("  - " + e)
            return 1
        print(f"{a.topology}: OK(ラボ {topo['name']}、機器 {len(topo['nodes'])} 台、"
              f"リンク {len(topo['links'])} 本、管理 {topo['subnet']})")
        return 0

    inv_path = Path(a.inventory)
    if not inv_path.is_file():
        print(f"{inv_path} がありません。先に make up を実行します。", file=sys.stderr)
        return 1
    inventory = json.loads(inv_path.read_text(encoding="utf-8"))
    devices, skipped = read_devices(inventory, topo)
    if a.json:
        print(json.dumps({"lab": topo["name"], "devices": devices, "skipped": skipped},
                         ensure_ascii=False, indent=2))
        return 0
    print(_table(devices))
    for s in skipped:
        print("  (外した) " + s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
