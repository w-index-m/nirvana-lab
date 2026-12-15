"""iac/ai-command-lab(containerlab で IOL/FRR/VyOS/SR Linux を動かすラボのひな形)の確認。

containerlab・IOL のイメージはこの試験では使いません。トポロジの書き方と、
make up が書く inspect の JSON から機器の一覧を作る部分だけを確かめます。
containerlab の公式スキーマ(clab.schema.json)があれば、それでも検証します
(環境変数 CLAB_SCHEMA にパスを入れたときだけ)。
"""
import importlib.util
import json
import os
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent / "iac" / "ai-command-lab"
TOPOS = sorted(LAB.glob("*.clab.yml"))

spec = importlib.util.spec_from_file_location("netlab_inventory", LAB / "netlab_inventory.py")
ni = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ni)


def test_templates_exist():
    names = {p.name for p in TOPOS}
    assert {"ailab.clab.yml", "frr-triangle.clab.yml", "iol-pair.clab.yml",
            "iol-switch.clab.yml", "vyos-mix.clab.yml", "srl-gnmi.clab.yml",
            "monitor.clab.yml", "ids.clab.yml", "uplink.clab.yml"} <= names


@pytest.mark.parametrize("path", TOPOS, ids=lambda p: p.name)
def test_topology_check_passes(path):
    topo = ni.load_topology(path, env={})
    assert ni.check_topology(topo, LAB) == []


@pytest.mark.parametrize("path", TOPOS, ids=lambda p: p.name)
def test_simple_parser_matches_yaml(path):
    """PyYAML が無い環境でも同じ内容に読めること。"""
    yaml = pytest.importorskip("yaml")
    text = ni.expand_env(path.read_text(encoding="utf-8"), {})
    a = ni._parse_simple(text)
    b = yaml.safe_load(text)
    # 入れ子の設定(stages など)は簡易版では読まない。読む必要があるのは平らな値だけ
    flat = {n: {k: v for k, v in cfg.items() if not isinstance(v, dict)}
            for n, cfg in b["topology"]["nodes"].items()}
    assert {n: {k: v for k, v in cfg.items() if v != ""} for n, cfg in a["topology"]["nodes"].items()} == \
        {n: {k: v for k, v in cfg.items() if v != ""} for n, cfg in flat.items()}
    assert a["mgmt"]["ipv4-subnet"] == b["mgmt"]["ipv4-subnet"]
    assert [l["endpoints"] for l in a["topology"]["links"]] == \
        [l["endpoints"] for l in b["topology"]["links"]]


def test_image_env_override():
    topo = ni.load_topology(LAB / "iol-switch.clab.yml",
                            env={"IOL_IMAGE": "vrnetlab/cisco_iol:17.18.02",
                                 "IOL_L2_IMAGE": "vrnetlab/cisco_iol:L2-17.18.02"})
    assert topo["nodes"]["r1"]["image"] == "vrnetlab/cisco_iol:17.18.02"
    assert topo["nodes"]["sw1"]["image"] == "vrnetlab/cisco_iol:L2-17.18.02"
    assert ni.check_topology(topo, LAB) == []
    # 既定値
    topo = ni.load_topology(LAB / "iol-switch.clab.yml", env={})
    assert topo["nodes"]["sw1"]["image"] == "vrnetlab/cisco_iol:L2-17.16.01a"
    assert topo["nodes"]["sw1"]["type"] == "l2"


def test_check_finds_mistakes(tmp_path):
    (tmp_path / "r1.cfg").write_text("!\n")
    bad = tmp_path / "bad.clab.yml"
    bad.write_text("""name: bad
mgmt:
  network: bad-mgmt
  ipv4-subnet: 172.30.40.0/24
topology:
  nodes:
    r1:
      kind: cisco_iol
      image: vrnetlab/cisco_iol:17.16.01a
      mgmt-ipv4: 172.30.41.11
      startup-config: r1.cfg
    sw1:
      kind: cisco_iol
      image: vrnetlab/cisco_iol:L2-17.16.01a
      type: iol
      mgmt-ipv4: 172.30.40.12
      startup-config: missing.cfg
    f1:
      kind: frr
      mgmt-ipv4: 172.30.40.12
  links:
    - endpoints: ["r1:Ethernet0/0", "sw1:Ethernet0/1"]
    - endpoints: ["r1:Ethernet0/4", "f1:eth0"]
    - endpoints: ["sw1:Ethernet0/1", "f1:eth1"]
""")
    errs = "\n".join(ni.check_topology(ni.load_topology(bad, env={}), tmp_path))
    assert "管理サブネット" in errs           # r1 の管理 IP が外
    assert "type: l2 がありません" in errs     # L2 版のイメージなのに type: iol
    assert "missing.cfg" in errs
    assert "172.30.40.12 が sw1 と同じ" in errs
    assert "Ethernet0/0 は管理用" in errs
    assert "ポートは 0〜3" in errs
    assert "eth0 は管理用" in errs
    assert "sw1:ethernet0/1 が 2 本" in errs


INSPECT = {
    "ailab": [
        {"lab_name": "ailab", "name": "clab-ailab-r1", "image": "vrnetlab/cisco_iol:17.16.01a",
         "kind": "cisco_iol", "state": "running", "ipv4_address": "172.30.30.11/24"},
        {"lab_name": "ailab", "name": "clab-ailab-r2", "image": "vrnetlab/cisco_iol:17.16.01a",
         "kind": "cisco_iol", "state": "exited", "ipv4_address": "172.30.30.12/24"},
        {"lab_name": "ailab", "name": "clab-ailab-r3", "image": "quay.io/frrouting/frr:containerlab-10.7.1",
         "kind": "frr", "state": "running", "ipv4_address": "172.30.30.13/24"},
        {"lab_name": "ailab", "name": "clab-ailab-rogue", "image": "x", "kind": "linux",
         "state": "running", "ipv4_address": "10.9.9.9/24"},
    ]
}


def test_read_devices_from_inspect():
    topo = ni.load_topology(LAB / "ailab.clab.yml", env={})
    devices, skipped = ni.read_devices(INSPECT, topo)
    assert [(d["name"], d["ip"], d["kind"]) for d in devices] == [
        ("r1", "172.30.30.11", "cisco_iol"), ("r3", "172.30.30.13", "frr")]
    assert devices[0]["access"].startswith("ssh admin@172.30.30.11")
    assert any("r2" in s and "動いていません" in s for s in skipped)
    assert any("rogue" in s and "外" in s for s in skipped)


def test_l2_role_from_inspect():
    topo = ni.load_topology(LAB / "iol-switch.clab.yml", env={})
    inv = {"iol-switch": [
        {"name": "clab-iol-switch-sw1", "kind": "cisco_iol", "state": "running",
         "image": "vrnetlab/cisco_iol:L2-17.16.01a", "ipv4_address": "172.30.33.13/24"},
        {"name": "clab-iol-switch-r1", "kind": "cisco_iol", "state": "running",
         "image": "vrnetlab/cisco_iol:17.16.01a", "ipv4_address": "172.30.33.11/24"}]}
    devices, _ = ni.read_devices(inv, topo)
    roles = {d["name"]: d["role"] for d in devices}
    assert roles == {"r1": "ルータ", "sw1": "L2 スイッチ"}


def test_cli_devices_json(tmp_path, capsys):
    inv = tmp_path / "inventory.json"
    inv.write_text(json.dumps(INSPECT))
    rc = ni.main(["--topology", str(LAB / "ailab.clab.yml"), "--inventory", str(inv), "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["lab"] == "ailab" and len(out["devices"]) == 2


def test_cli_missing_inventory(tmp_path):
    assert ni.main(["--topology", str(LAB / "ailab.clab.yml"),
                    "--inventory", str(tmp_path / "none.json")]) == 1


def test_makefile_targets_and_images():
    mk = (LAB / "Makefile").read_text(encoding="utf-8")
    for target in ("up:", "down:", "reset:", "status:", "devices:", "check:", "images:"):
        assert target in mk
    assert "inspect -t $(TOPO) --format json > .netlab/inventory.json" in mk
    # Makefile とトポロジの既定のイメージ名がそろっていること
    for line in ("IOL_IMAGE    ?= vrnetlab/cisco_iol:17.16.01a",
                 "IOL_L2_IMAGE ?= vrnetlab/cisco_iol:L2-17.16.01a",
                 "VYOS_IMAGE   ?= vyos:1.5-stream",
                 "SRL_IMAGE    ?= ghcr.io/nokia/srlinux:25.3.1"):
        assert line in mk
    # sudo の先へ 4 つとも渡していること
    for var in ("IOL_IMAGE", "IOL_L2_IMAGE", "VYOS_IMAGE", "SRL_IMAGE"):
        assert f"{var}=$({var})" in mk
    for p in TOPOS:
        for img in ("${IOL_IMAGE:=", "${IOL_L2_IMAGE:=", "${VYOS_IMAGE:=", "${SRL_IMAGE:=", "${VIOS_IMAGE:="):
            for seg in p.read_text(encoding="utf-8").split(img)[1:]:
                default = seg.split("}")[0]
                assert default in mk, (p.name, default)


def test_vyos_srl_mistakes(tmp_path):
    (tmp_path / "v1.boot").write_text("interfaces {\n}\n")
    bad = tmp_path / "bad.clab.yml"
    bad.write_text("""name: bad2
mgmt:
  network: bad2-mgmt
  ipv4-subnet: 172.30.40.0/24
topology:
  nodes:
    v1:
      kind: vyosnetworks_vyos
      mgmt-ipv4: 172.30.40.21
      startup-config: v1.boot
    s1:
      kind: srl
      mgmt-ipv4: 172.30.40.11
  links:
    - endpoints: ["v1:eth0", "s1:ethernet-1/0"]
    - endpoints: ["v1:ge-0/0/1", "s1:eth1"]
""")
    topo = ni.load_topology(bad, env={})
    assert topo["nodes"]["s1"]["kind"] == "nokia_srlinux"   # srl は別名
    errs = "\n".join(ni.check_topology(topo, tmp_path))
    assert "VyOS のインタフェースは eth1" in errs
    assert "SR Linux のインタフェースは e1-1" in errs
    assert "'user admin' がありません" in errs              # 既定が置き換わるのに入り方が無い


def test_vyos_config_keeps_containerlab_template():
    """v1.config.boot は containerlab の既定を土台にしていて、入り方・API が残っていること。"""
    txt = (LAB / "vyos-mix" / "v1.config.boot").read_text(encoding="utf-8")
    for need in ("{{ .ShortName }}", "{{ $cert }}", "plaintext-password \"admin\"",
                 "ssh {", "api {", "vyos-config-version:", "system-as \"65001\"",
                 "remote-as \"65002\"", "area 0 {", "community netlab-ro"):
        assert need in txt, need
    import re
    body = re.sub(r'"[^"]*"', "", txt.split("*/ -}}", 2)[-1])
    body = "\n".join(ln for ln in body.splitlines() if not ln.startswith("//"))
    assert body.count("{") - body.count("{{") * 2 == body.count("}") - body.count("}}") * 2


def test_inspect_with_vyos_and_srl():
    topo = ni.load_topology(LAB / "srl-gnmi.clab.yml", env={})
    inv = {"srlgnmi": [
        {"name": "clab-srlgnmi-s1", "kind": "srl", "state": "running",
         "image": "ghcr.io/nokia/srlinux:25.3.1", "ipv4_address": "172.30.35.11/24"}]}
    devices, _ = ni.read_devices(inv, topo)
    assert devices[0]["kind"] == "nokia_srlinux"
    assert "NokiaSrl1!" in devices[0]["access"] and "172.30.35.11:57400" in devices[0]["access"]
    topo = ni.load_topology(LAB / "vyos-mix.clab.yml", env={})
    inv = {"vyosmix": [
        {"name": "clab-vyosmix-v1", "kind": "vyosnetworks_vyos", "state": "running",
         "image": "vyos:1.5-stream", "ipv4_address": "172.30.34.21/24"}]}
    devices, _ = ni.read_devices(inv, topo)
    assert devices[0]["access"] == "ssh admin@172.30.34.21(パスワード admin)"


def test_vyos_build_script():
    import subprocess
    sh = LAB / "build_vyos_image.sh"
    assert os.access(sh, os.X_OK)
    assert subprocess.run(["bash", "-n", str(sh)]).returncode == 0
    r = subprocess.run([str(sh), "/nonexistent.iso"], capture_output=True, text=True)
    assert r.returncode == 1 and "ISO が見つかりません" in r.stderr
    txt = sh.read_text(encoding="utf-8")
    for need in ("bsdtar -xf", "live/filesystem.squashfs", "sqfs2tar", "systemctl mask",
                 'CMD ["/sbin/init"]'):
        assert need in txt


def test_iol_configs_are_ascii():
    """IOL に流す設定は ASCII だけ(日本語のコメントを入れない)。"""
    for p in [*LAB.glob("*/*.cfg"), *LAB.glob("*/*.cli"), *LAB.glob("*/*.conf")]:
        p.read_text(encoding="utf-8").encode("ascii")


@pytest.mark.skipif(not os.environ.get("CLAB_SCHEMA"), reason="CLAB_SCHEMA が無い")
@pytest.mark.parametrize("path", TOPOS, ids=lambda p: p.name)
def test_official_schema(path):
    jsonschema = pytest.importorskip("jsonschema")
    yaml = pytest.importorskip("yaml")
    # スキーマの \p{L}/\p{N}(JavaScript の書き方)を Python の re で読める形に
    txt = Path(os.environ["CLAB_SCHEMA"]).read_text(encoding="utf-8")
    schema = json.loads(txt.replace("\\\\p{L}", "\\\\w").replace("\\\\p{N}", "\\\\d"))
    doc = yaml.safe_load(ni.expand_env(path.read_text(encoding="utf-8"), {}))
    errs = [e.message for e in jsonschema.Draft7Validator(schema).iter_errors(doc)]
    assert errs == []


def _mon_ip(topo, name):
    return topo["nodes"][name]["mgmt_ipv4"]


def test_monitor_lab_parts_point_at_each_other():
    """監視ラボ: 各設定の宛先が、トポロジーの管理 IP とずれていないこと。"""
    import yaml
    topo = ni.load_topology(LAB / "monitor.clab.yml", env={})
    mon = LAB / "monitor"
    prom = yaml.safe_load((mon / "prometheus.yml").read_text(encoding="utf-8"))
    jobs = {j["job_name"]: j for j in prom["scrape_configs"]}
    assert jobs["gnmic"]["static_configs"][0]["targets"] == [f"{_mon_ip(topo, 'gnmic')}:9804"]
    snmp = jobs["snmp"]
    assert snmp["static_configs"][0]["targets"] == [_mon_ip(topo, "s1")]
    assert any(r.get("replacement") == f"{_mon_ip(topo, 'snmp')}:9116"
               for r in snmp["relabel_configs"])
    gn = yaml.safe_load((mon / "gnmic.yaml").read_text(encoding="utf-8"))
    assert list(gn["targets"]) == [f"{_mon_ip(topo, 's1')}:57400"]
    assert gn["outputs"]["prom"]["listen"] == ":9804"
    alloy = (mon / "config.alloy").read_text(encoding="utf-8")
    assert '"0.0.0.0:1514"' in alloy and '"udp"' in alloy
    assert f"http://{_mon_ip(topo, 'loki')}:3100/loki/api/v1/push" in alloy
    s1 = (mon / "s1.cli").read_text(encoding="utf-8")
    assert f"remote-server {_mon_ip(topo, 'alloy')} " in s1 and "remote-port 1514" in s1
    ds = yaml.safe_load((mon / "grafana/datasources/datasources.yml").read_text(encoding="utf-8"))
    urls = {d["uid"]: d["url"] for d in ds["datasources"]}
    assert urls["monlab-prom"] == f"http://{_mon_ip(topo, 'prometheus')}:9090"
    assert urls["monlab-loki"] == f"http://{_mon_ip(topo, 'loki')}:3100"
    dash = json.loads((mon / "grafana/dashboards/monlab.json").read_text(encoding="utf-8"))
    used = {p["datasource"]["uid"] for p in dash["panels"]}
    assert used <= set(urls)


def test_monitor_parts_are_not_ai_devices():
    topo = ni.load_topology(LAB / "monitor.clab.yml", env={})
    inv = {"monlab": [
        {"name": "clab-monlab-s1", "kind": "srl", "state": "running",
         "image": "ghcr.io/nokia/srlinux:25.3.1", "ipv4_address": "172.30.40.11/24"},
        {"name": "clab-monlab-grafana", "kind": "linux", "state": "running",
         "image": "grafana/grafana:12.1.1", "ipv4_address": "172.30.40.106/24"}]}
    devices, skipped = ni.read_devices(inv, topo)
    assert [d["name"] for d in devices] == ["s1"]
    assert any("grafana" in s and "部品" in s for s in skipped)


def test_ids_lab_addresses_line_up():
    """攻撃と検知のラボ: r1・攻撃役・サーバー役・Suricata のアドレスがそろっていること。"""
    import re
    yaml = pytest.importorskip("yaml")
    ids = LAB / "ids"
    doc = yaml.safe_load((LAB / "ids.clab.yml").read_text(encoding="utf-8"))
    nodes = doc["topology"]["nodes"]
    r1 = (ids / "r1.frr.conf").read_text(encoding="utf-8")
    gw_atk, gw_srv = re.findall(r"ip address (\S+)/24", r1)
    atk_ip = nodes["atk"]["exec"][0].split()[3].split("/")[0]
    srv_ip = nodes["srv"]["exec"][0].split()[3].split("/")[0]
    assert f"via {gw_atk.split('/')[0]}" in nodes["atk"]["exec"][1]
    assert f"via {gw_srv.split('/')[0]}" in nodes["srv"]["exec"][1]
    # 両端の機器はチェックサムの計算をカードに任せない(Suricata の写しで壊れるため)
    for n in ("atk", "srv"):
        assert "ethtool -K eth1 tx off" in nodes[n]["exec"]
    assert f'SRV=${{SRV:-{srv_ip}}}' in (ids / "attack.sh").read_text(encoding="utf-8")
    suri = yaml.safe_load((ids / "suricata.yaml").read_text(encoding="utf-8"))
    home = suri["vars"]["address-groups"]["HOME_NET"]
    assert home == f"[{srv_ip.rsplit('.', 1)[0]}.0/24]"
    assert atk_ip.rsplit(".", 1)[0] != srv_ip.rsplit(".", 1)[0]
    # Suricata は eth1 と eth2 のあいだにはさまる
    af = {a["interface"]: a for a in suri["af-packet"] if "interface" in a}
    assert af["eth1"]["copy-iface"] == "eth2" and af["eth2"]["copy-iface"] == "eth1"
    assert {(lk["endpoints"][0], lk["endpoints"][1]) for lk in doc["topology"]["links"]} == {
        ("atk:eth1", "ids:eth1"), ("ids:eth2", "r1:eth1"), ("r1:eth2", "srv:eth1")}
    assert nodes["ids"]["entrypoint"] == "/etc/suricata/lab/start.sh"
    assert os.access(ids / "start.sh", os.X_OK) and os.access(ids / "attack.sh", os.X_OK)


def test_ids_rules_only_alert():
    """ルールは見張るだけ(drop しない)で、番号が重ならないこと。"""
    import re
    rules = [ln for ln in (LAB / "ids/local.rules").read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.lstrip().startswith("#")]
    assert len(rules) == 5
    assert all(ln.startswith("alert ") for ln in rules)
    sids = [int(re.search(r"sid:(\d+);", ln).group(1)) for ln in rules]
    assert len(set(sids)) == len(sids)


def test_ids_parts_are_not_ai_devices():
    topo = ni.load_topology(LAB / "ids.clab.yml", env={})
    inv = {"idslab": [
        {"name": f"clab-idslab-{n}", "kind": topo["nodes"][n]["kind"], "state": "running",
         "image": topo["nodes"][n]["image"], "ipv4_address": topo["nodes"][n]["mgmt_ipv4"] + "/24"}
        for n in ("r1", "atk", "ids", "srv")]}
    devices, skipped = ni.read_devices(inv, topo)
    assert [d["name"] for d in devices] == ["r1"]
    assert len(skipped) == 3


NETEM = LAB / "netem.sh"


def _netem(*args):
    import subprocess
    return subprocess.run(["sh", str(NETEM), *args], capture_output=True, text=True,
                          env=dict(os.environ, NETEM_DRY="1", CLAB="containerlab"))


@pytest.mark.parametrize("kind,expect", [
    ("slow", "set -t frr-triangle.clab.yml -n f1 -i eth1 --delay 100ms"),
    ("jitter", "set -t frr-triangle.clab.yml -n f1 -i eth1 --delay 50ms --jitter 30ms"),
    ("lossy", "set -t frr-triangle.clab.yml -n f1 -i eth1 --loss 5"),
    ("narrow", "set -t frr-triangle.clab.yml -n f1 -i eth1 --rate 1000"),
    ("cut", "set -t frr-triangle.clab.yml -n f1 -i eth1 --loss 100"),
    ("clear", "reset -t frr-triangle.clab.yml -n f1 -i eth1"),
])
def test_netem_presets(kind, expect):
    r = _netem(kind, "f1", "eth1")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "containerlab tools netem " + expect


def test_netem_uses_documented_flags_only():
    import re
    # containerlab tools netem set の公式の説明にある項目だけを使うこと
    allowed = {"--delay", "--jitter", "--loss", "--rate", "--corruption"}
    used = set(re.findall(r"--[a-z]+", NETEM.read_text(encoding="utf-8").split("case")[1]))
    assert used <= allowed, used - allowed


def test_netem_other_topology_and_bad_kind():
    r = _netem("slow", "r1", "eth2", "ailab.clab.yml")
    assert "-t ailab.clab.yml -n r1 -i eth2" in r.stdout
    bad = _netem("melt", "f1", "eth1")
    assert bad.returncode != 0 and "知らない型" in bad.stderr
    assert _netem().returncode == 2


def test_netem_make_targets():
    mk = (LAB / "Makefile").read_text(encoding="utf-8")
    for target in ("netem:", "netem-show:", "netem-clear:"):
        assert target in mk
    assert "./netem.sh $(KIND) $(NODE) $(IF) $(TOPO)" in mk
    assert os.access(NETEM, os.X_OK)
    # 例に出したノードと IF が三角形のラボにあること
    tri = (LAB / "frr-triangle.clab.yml").read_text(encoding="utf-8")
    assert '["f1:eth1", "f2:eth1"]' in tri


UPLINK = LAB / "uplink.sh"


def _uplink(*args, **env):
    import subprocess
    return subprocess.run(["sh", str(UPLINK), *args], capture_output=True, text=True,
                          env=dict(os.environ, UPLINK_DRY="1", WAN_IF="eth0", **env))


def test_host_endpoint_is_allowed_but_checked(tmp_path):
    base = """name: t
topology:
  nodes:
    a:
      kind: linux
      image: alpine:3
  links:
    - endpoints: ["a:eth1", "%s"]
"""
    ok = tmp_path / "ok.clab.yml"
    ok.write_text(base % "host:clab-uplink")

    def link_errs(path):
        return [e for e in ni.check_topology(ni.load_topology(path, env={}), tmp_path)
                if e.startswith("リンク")]
    assert link_errs(ok) == []
    for bad in ("host:", "host:this-name-is-too-long"):
        p = tmp_path / "bad.clab.yml"
        p.write_text(base % bad)
        assert link_errs(p), bad


def test_uplink_up_down_dry_run():
    up = _uplink("up")
    assert up.returncode == 0, up.stderr
    assert "ip addr replace 10.0.99.1/30 dev clab-uplink" in up.stdout
    assert "ip route replace 10.0.98.0/24 via 10.0.99.2 dev clab-uplink" in up.stdout
    assert "-s 10.0.98.0/24 -o eth0 -m comment --comment ailab-uplink -j MASQUERADE" in up.stdout
    assert "-I DOCKER-USER -i clab-uplink" in up.stdout
    down = _uplink("down")
    assert down.returncode == 0, down.stderr
    # up で足した規則を同じ形で外すこと
    added = [ln.replace(" -I ", " -D ") for ln in up.stdout.splitlines() if ln.startswith("iptables")]
    removed = [ln for ln in down.stdout.splitlines() if ln.startswith("iptables")]
    assert sorted(added) == sorted(removed)
    assert "ip route del 10.0.98.0/24" in down.stdout


def test_uplink_bgp_dry_run_and_errors():
    r = _uplink("bgp", "192.168.1.1", "65001")
    assert r.returncode == 0, r.stderr
    for part in ("docker exec clab-uplinklab-edge vtysh", "ip nht resolve-via-default",
                 "router bgp 65098", "neighbor 192.168.1.1 remote-as 65001",
                 "neighbor 192.168.1.1 ebgp-multihop 8", "network 10.0.98.0/24"):
        assert part in r.stdout
    assert _uplink("bgp", "192.168.1.1", "abc").returncode == 2
    assert _uplink("bgp", "192.168.1.1").returncode == 2
    assert _uplink().returncode == 2


def test_uplink_addresses_agree():
    import yaml
    topo = yaml.safe_load((LAB / "uplink.clab.yml").read_text(encoding="utf-8"))
    edge = topo["topology"]["nodes"]["edge"]
    assert ["edge:eth1", "host:clab-uplink"] in [ln["endpoints"] for ln in topo["topology"]["links"]]
    # edge の既定経路は WSL2 側(uplink.sh の HOST_IP)へ向けること
    assert any("default via 10.0.99.1 dev eth1" in c for c in edge["exec"])
    frr = (LAB / edge["startup-config"]).read_text(encoding="utf-8")
    assert "ip address 10.0.99.2/30" in frr and "ip address 10.0.98.1/24" in frr
    assert "ip nht resolve-via-default" in frr
    sh = UPLINK.read_text(encoding="utf-8")
    assert "HOST_IP=10.0.99.1/30" in sh and "EDGE_IP=10.0.99.2" in sh
    assert any("10.0.98.10/24" in c for c in topo["topology"]["nodes"]["pc"]["exec"])


def test_uplink_make_targets():
    mk = (LAB / "Makefile").read_text(encoding="utf-8")
    for target in ("uplink-up:", "uplink-down:", "uplink-show:", "uplink-bgp:"):
        assert target in mk
    assert "./uplink.sh bgp $(PEER) $(PEER_AS)" in mk
    assert os.access(UPLINK, os.X_OK)


# --- vrnetlab の VM(vIOS)を混ぜる -------------------------------------------

def test_vios_lab_lines_up():
    import yaml
    topo = yaml.safe_load((LAB / "vios.clab.yml").read_text(encoding="utf-8"))
    assert topo["mgmt"]["ipv4-subnet"] == "172.30.43.0/24"
    nodes = topo["topology"]["nodes"]
    assert topo["topology"]["kinds"]["cisco_vios"]["image"] == "${VIOS_IMAGE:=vrnetlab/cisco_vios:159-3.M10}"
    # 2 台目は 1 台目の VM が起動し終わってから(同時に起動すると重くなるため)
    assert nodes["v2"]["stages"]["create"]["wait-for"] == [{"node": "v1", "stage": "healthy"}]
    v1 = (LAB / nodes["v1"]["startup-config"]).read_text(encoding="utf-8")
    v2 = (LAB / nodes["v2"]["startup-config"]).read_text(encoding="utf-8")
    f1 = (LAB / nodes["f1"]["startup-config"]).read_text(encoding="utf-8")
    # 3 本のリンクの両端が同じサブネット
    assert "10.43.12.1 255.255.255.0" in v1 and "10.43.12.2 255.255.255.0" in v2
    assert "10.43.13.1 255.255.255.0" in v1 and "ip address 10.43.13.3/24" in f1
    assert "10.43.23.2 255.255.255.0" in v2 and "ip address 10.43.23.3/24" in f1
    # 管理用の Gi0/0 は containerlab のテンプレートが受け持つので触らない
    for cfg in (v1, v2):
        body = "\n".join(ln for ln in cfg.splitlines() if not ln.startswith("!"))
        assert "GigabitEthernet0/0\n" not in body and "vrf" not in body.lower()


def test_vios_interface_and_type_checks(tmp_path):
    base = (LAB / "vios.clab.yml").read_text(encoding="utf-8")
    for name in ("v1.cfg", "v2.cfg", "f1.conf"):
        (tmp_path / "vios").mkdir(exist_ok=True)
        (tmp_path / "vios" / name).write_text((LAB / "vios" / name).read_text(encoding="utf-8"))
    ok = tmp_path / "ok.clab.yml"
    ok.write_text(base.replace('["v1:eth1", "v2:eth1"]', '["v1:Gi1", "v2:GigabitEthernet1"]'))
    assert ni.check_topology(ni.load_topology(ok, env={}), tmp_path) == []
    bad = tmp_path / "bad.clab.yml"
    bad.write_text(base.replace('["v1:eth1", "v2:eth1"]', '["v1:eth0", "v2:Fa0/1"]')
                       .replace("kind: cisco_vios\n      mgmt-ipv4: 172.30.43.11",
                                "kind: cisco_vios\n      type: l3\n      mgmt-ipv4: 172.30.43.11"))
    errs = ni.check_topology(ni.load_topology(bad, env={}), tmp_path)
    assert sum("vIOS のインタフェース" in e for e in errs) == 2, errs
    assert any("vIOS の type" in e for e in errs), errs


def test_vios_role_and_access():
    topo = ni.load_topology(LAB / "vios.clab.yml", env={})
    topo["nodes"]["v2"]["type"] = "switch"
    inv = {"vioslab": [
        {"name": "clab-vioslab-v1", "kind": "cisco_vios", "state": "running",
         "image": "vrnetlab/cisco_vios:159-3.M10", "ipv4_address": "172.30.43.11/24"},
        {"name": "clab-vioslab-v2", "kind": "cisco_vios", "state": "running",
         "image": "vrnetlab/cisco_vios:L2-20200929", "ipv4_address": "172.30.43.12/24"}]}
    devices, _ = ni.read_devices(inv, topo)
    roles = {d["name"]: d["role"] for d in devices}
    assert roles == {"v1": "ルータ", "v2": "L2 スイッチ"}
    assert devices[0]["access"].startswith("ssh admin@172.30.43.11")


def test_vios_make_targets():
    mk = (LAB / "Makefile").read_text(encoding="utf-8")
    assert "VIOS_IMAGE   ?= vrnetlab/cisco_vios:159-3.M10" in mk
    assert "VIOS_IMAGE=$(VIOS_IMAGE)" in mk and "cisco_vios|" in mk
    assert "check-kvm:" in mk and "/dev/kvm" in mk

