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
            "monitor.clab.yml"} <= names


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
    assert a["topology"]["nodes"] == b["topology"]["nodes"]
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
        for img in ("${IOL_IMAGE:=", "${IOL_L2_IMAGE:=", "${VYOS_IMAGE:=", "${SRL_IMAGE:="):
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
