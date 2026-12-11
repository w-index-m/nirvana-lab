"""
gNMI 設定画面(cyber-view-standalone/setup_gui.py)

- 入力の確かめ: IP 以外・空のパスワード・おかしなポート名を断る(コマンドに混ぜ込ませない)
- Windows では WSL の中で quickstart を動かす: 改行を LF にした本文を標準入力で渡し、パスワードは WSLENV で渡す
- ニルヴァーナの設定: 選んだポートの先に相手を置いてリンクにし、そのまま読める
- 開始の流れ: quickstart が失敗したらニルヴァーナは起動しない、ポートの取り合いには案内を足す、パスワードは保存しない
ネットワークや本物の gnmic には出ない(本物での確認は docs/nirvana-gnmi-via-gnmic.md)。
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'cyber-view-standalone'))
import setup_gui as G  # noqa: E402
from cvs import config as C  # noqa: E402


def test_parse_form_accepts_defaults_and_rejects_bad_input():
    f = G.parse_form({'target': '192.168.1.1', 'password': 'pw'})
    assert f == {'targets': ['192.168.1.1'], 'ports': ['Gi1/0/1'], 'user': 'admin', 'password': 'pw', 'community': 'public',
                 'loki': False, 'mode': 'native'}
    # Zabbix アドオンモードは装置に gNMI でつながないのでパスワードは要らない
    assert G.parse_form({'target': '192.168.1.1', 'mode': 'zabbix'})['mode'] == 'zabbix'
    with pytest.raises(ValueError):
        G.parse_form({'target': '192.168.1.1', 'password': 'x', 'mode': 'other'})
    assert G.parse_form({'target': '10.0.0.1, 10.0.0.2:57400', 'ports': 'Gi1/0/1,Te1/1/1', 'password': 'x'})['targets'] \
        == ['10.0.0.1', '10.0.0.2:57400']
    for bad in ({'target': '', 'password': 'x'}, {'target': 'sw1', 'password': 'x'},
                {'target': '10.0.0.1; rm -rf /', 'password': 'x'}, {'target': '10.0.0.1', 'password': ''},
                {'target': '10.0.0.1:99999', 'password': 'x'}, {'target': '10.0.0.1', 'ports': 'Gi1/0/1;id', 'password': 'x'},
                {'target': '10.0.0.1', 'user': 'a b', 'password': 'x'}):
        with pytest.raises(ValueError):
            G.parse_form(bad)


def test_quickstart_cmd_linux_and_windows(monkeypatch):
    form = G.parse_form({'target': '192.168.1.1', 'password': 'secret'})
    monkeypatch.setattr(G, 'on_windows', lambda: False)
    argv, stdin, env = G.quickstart_cmd('up', form)
    assert argv[:2] == ['bash', str(G.QUICKSTART)] and stdin is None
    assert 'secret' not in argv and env['GNMI_PASSWORD'] == 'secret' and env['GNMI_FROM_GUI'] == '1'
    monkeypatch.setattr(G, 'on_windows', lambda: True)
    monkeypatch.setenv('WSLENV', 'FOO')
    argv, stdin, env = G.quickstart_cmd('up', form)
    assert argv[:7] == ['wsl', '--cd', '~', '-e', 'bash', '-s', '--'] and argv[7] == 'up'
    assert isinstance(stdin, bytes) and b'\r' not in stdin and stdin.startswith(b'#!/usr/bin/env bash')
    assert env['WSLENV'].split(':') == ['FOO', 'GNMI_FROM_GUI/u', 'GNMI_PASSWORD/u', 'GNMI_SNMP_COMMUNITY/u']
    assert 'secret' not in argv and env['GNMI_SNMP_COMMUNITY'] == 'public'      # 既定 public で snmp_exporter も動かす
    off = G.parse_form({'target': '192.168.1.1', 'password': 'secret', 'community': ''})
    assert 'GNMI_SNMP_COMMUNITY' not in G.quickstart_cmd('up', off)[2]


def test_nirvana_config_links_each_port_and_loads(tmp_path):
    form = G.parse_form({'target': '192.168.1.1', 'ports': 'Gi1/0/1,Gi1/0/2', 'password': 'x'})
    p = tmp_path / 'n.yaml'
    p.write_text(G.nirvana_config(form), encoding='utf-8')
    cfg = C.load(str(p))
    assert cfg['sources']['prometheus']['flavor'] == 'both' and cfg['sources']['prometheus']['job'] == 'snmp'
    off = G.nirvana_config(G.parse_form({'target': '192.168.1.1', 'password': 'x', 'community': ''}))
    assert 'flavor: gnmic' in off and 'job: snmp' not in off
    sw = next(d for d in cfg['devices'] if d['id'] == 'sw1')
    assert sw['mgmt_ip'] == '192.168.1.1' and [i['name'] for i in sw['interfaces']] == \
        ['GigabitEthernet1/0/1', 'GigabitEthernet1/0/2', 'mgmt']
    assert sw['interfaces'][-1]['ip'] == '192.168.1.1'     # NETWORK 画面に置くための管理 IP
    assert [(ln['a'], ln['a_if'], ln['b']) for ln in cfg['links']] == \
        [('sw1', 'GigabitEthernet1/0/1', 'sw1p1'), ('sw1', 'GigabitEthernet1/0/2', 'sw1p2')]
    assert all(d.get('snmp') is False for d in cfg['devices'] if d['id'] != 'sw1')


def test_do_up_flow(monkeypatch, tmp_path):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    calls = []
    monkeypatch.setattr(G, 'start_nirvana', lambda form: (calls.append(form['community']), (True, 'started'))[1])
    monkeypatch.setattr(G, 'snmp_check', lambda form: (form['targets'] == ['10.9.9.9'], 'SNMP?'))
    monkeypatch.setattr(G, 'run_quickstart', lambda a, f=None: (False, 'NG ポート 9090 はすでに使われています'))
    r = G.do_up({'target': '192.168.1.1', 'password': 'pw'})
    assert r['ok'] is False and '手で起動したものを止める' in r['log'] and calls == []
    saved = json.loads((tmp_path / 'last.json').read_text(encoding='utf-8'))
    assert saved == {'target': '192.168.1.1', 'ports': 'Gi1/0/1', 'user': 'admin', 'loki': False, 'mode': 'native'}   # パスワードは保存しない
    monkeypatch.setattr(G, 'run_quickstart', lambda a, f=None: (True, 'OK'))
    r = G.do_up({'target': '192.168.1.1', 'password': 'pw'})
    assert r['ok'] and calls == [''] and r['nirvana_url'].endswith(':8091/?view=links')   # SNMP 無応答なら使わない
    r = G.do_up({'target': '10.9.9.9', 'password': 'pw'})
    assert r['ok'] and calls[-1] == 'public' and 'SNMP?' in r['log']
    assert G.do_up({'target': 'x', 'password': 'pw'})['ok'] is False


def test_page_and_launcher(tmp_path):
    html = G.page({'target': '192.168.1.1"><script>', 'ports': 'Gi1/0/1'})
    assert 'id="target"' in html and 'type="password"' in html and '<script>"' not in html
    bat = open(os.path.join(ROOT, 'cyber-view-standalone', 'start-nirvana.bat'), 'rb').read()
    assert b'\r\n' in bat and b'python setup_gui.py' in bat and bat.isascii() and b'>nul' in bat
    # 古い名前(start-nirvana-gnmi.bat)も同じ設定画面を開く
    old = open(os.path.join(ROOT, 'cyber-view-standalone', 'start-nirvana-gnmi.bat'), 'rb').read()
    assert b'\r\n' in old and b'start-nirvana.bat' in old and old.isascii()
    ga = open(os.path.join(ROOT, '.gitattributes'), encoding='utf-8').read()
    assert '*.sh text eol=lf' in ga


def test_snmp_community_adds_direct_polling_without_writing_the_secret(tmp_path, monkeypatch):
    """SNMP community を入れると sources.snmp(経路表・CPU・流量)を足す。community は設定ファイルに書かず環境変数で渡す"""
    with pytest.raises(ValueError):
        G.parse_form({'target': '192.168.1.1', 'password': 'x', 'community': 'a b'})
    form = G.parse_form({'target': '192.168.1.1', 'password': 'x', 'community': 'n1rv@na-RO'})
    text = G.nirvana_config(form)
    assert 'n1rv@na-RO' not in text and '${NIRVANA_SNMP_COMMUNITY}' in text
    (tmp_path / 'n.yaml').write_text(text, encoding='utf-8')
    monkeypatch.setenv('NIRVANA_SNMP_COMMUNITY', 'n1rv@na-RO')
    cfg = C.load(str(tmp_path / 'n.yaml'))
    snmp = cfg['sources']['snmp']
    assert snmp['community'] == 'n1rv@na-RO' and snmp['traffic'] == {'interval': 10}
    assert [d['mgmt_ip'] for d in cfg['devices'] if d.get('snmp') is not False] == ['192.168.1.1']
    off = G.parse_form({'target': '192.168.1.1', 'password': 'x', 'community': ''})
    assert 'snmp' not in G.nirvana_config(off).split('sources:')[1]


def test_snmp_check_reports_ok_and_ng(monkeypatch):
    from cvs import snmp_client as SC
    def fake_get(host, community, oids, **kw):
        if host == '10.0.0.1':
            return {G.SYS_NAME: b'Switch', G.SYS_UPTIME: 100}
        raise SC.SnmpError(f'{host}: 応答がありません')
    monkeypatch.setattr(SC, 'get', fake_get)
    ok, out = G.snmp_check(G.parse_form({'target': '10.0.0.1,10.0.0.2', 'password': 'x', 'community': 'ro'}))
    assert ok and 'OK SNMP 10.0.0.1: 応答あり(sysName Switch)' in out and 'NG SNMP 10.0.0.2' in out and 'ACL' in out
    ok, out = G.snmp_check(G.parse_form({'target': '10.0.0.2', 'password': 'x'}))      # 既定は public
    assert not ok and 'SNMP を使わずに起動' in out


def test_hosts_carry_cpu_from_snmp():
    """SNMP で取れた CPU 使用率を /api/traffic/hosts に載せる(ROUTER LINKS の装置名の下に出す)。古い値は出さない"""
    from cvs.snmp_poll import SnmpPoller
    p = SnmpPoller({'devices': [], 'sources': {'snmp': {'community': 'x', 'interval': 60}}}, None, {})
    assert p.cpu_of('sw1') is None
    p.cpu_now['sw1'] = (37.0, 1000.0)
    assert p.cpu_of('sw1', now=1100.0) == 37.0 and p.cpu_of('sw1', now=1000.0 + 181) is None
    with open(os.path.join(ROOT, 'static', 'cyber_view.html'), encoding='utf-8') as fh:
        page = fh.read()
    assert 'hostById[id].cpu' in page and 'CPU ${Math.round(cpu)}%' in page
    assert 'cpuStat(h.cpu)' in page and 'class="cpubar"' in page       # NETWORK 画面の装置の詳細(Host View のカード)にも


def _v9_packet(tid=256):
    """NetFlow v9: テンプレート(src,dst,sport,dport,proto,bytes(8),pkts(8))と、それを使うデータ1件"""
    import socket
    import struct
    spec = [(8, 4), (12, 4), (7, 2), (11, 2), (4, 1), (1, 8), (2, 8)]
    tmpl = struct.pack('!HH', tid, len(spec)) + b''.join(struct.pack('!HH', *f) for f in spec)
    tset = struct.pack('!HH', 0, 4 + len(tmpl)) + tmpl
    rec = (socket.inet_aton('192.168.1.10') + socket.inet_aton('192.168.1.20') + struct.pack('!HHB', 50000, 443, 6)
           + struct.pack('!QQ', 3280, 7))
    rec += b'\0' * (-len(rec) % 4)
    dset = struct.pack('!HH', tid, 4 + len(rec)) + rec
    hdr = struct.pack('!HHIIII', 9, 2, 0, 0, 1, 0)
    return hdr + tset, struct.pack('!HHIIII', 9, 1, 0, 0, 2, 0) + dset


def test_netflow_v9_and_ipfix_are_read_with_templates_and_setup_enables_2055():
    """3650 等の Flexible NetFlow は v5 を送れないので v9 / IPFIX を読む。テンプレートは送り元ごとに覚える
    (本物の送り手 softflowd の v5 / v9 / IPFIX で同じフローになることは docs/nirvana-gnmi-via-gnmic.md に記録)"""
    from cvs import flow_collector as F
    tmpl_pkt, data_pkt = _v9_packet()
    t = {}
    assert F.parse_netflow(data_pkt, '10.0.0.1', templates=t) == []          # テンプレート前のデータは読めない
    assert F.parse_netflow(tmpl_pkt, '10.0.0.1', templates=t) == []
    got = F.parse_netflow(data_pkt, '10.0.0.1', templates=t)
    assert [(g['src'], g['dst'], g['sport'], g['dport'], g['proto'], g['bytes'], g['packets'], g['via']) for g in got] == \
        [('192.168.1.10', '192.168.1.20', 50000, 443, 'tcp', 3280, 7, 'netflow9')]
    assert F.parse_netflow(data_pkt, '10.0.0.2', templates=t) == []          # 別の装置のテンプレートは使わない
    cfg_text = G.nirvana_config(G.parse_form({'target': '192.168.1.1', 'password': 'x', 'community': ''}))
    assert '  flow:\n    netflow: 2055\n    sflow: 6343' in cfg_text
    with open(os.path.join(ROOT, 'engine', 'flow_collector.py'), encoding='utf-8') as a, \
            open(os.path.join(ROOT, 'cyber-view-standalone', 'cvs', 'flow_collector.py'), encoding='utf-8') as b:
        assert a.read() == b.read()


def test_start_runs_in_background_and_result_is_polled(monkeypatch):
    """「開始」は裏で動かし、画面は /api/result を取りに来る(ブラウザが長い POST を切っても結果を失わない。
    二重に押しても1回だけ)。本物の gnmic・Prometheus・snmp_exporter とラボの装置で、途中で画面を開き直しても
    最後に「うまくいきました」が出ることを Playwright で確かめた"""
    import threading
    import time
    gate = threading.Event()
    monkeypatch.setattr(G, 'do_up', lambda body: (gate.wait(5), {'ok': True, 'log': 'OK'})[1])
    G._job.update(running=False, result=None)
    assert G.start_up({}) == {'started': True, 'running': True}
    assert G.start_up({}) == {'started': False, 'running': True}           # 走っている間は二重に動かさない
    assert G._job['running'] and G._job['result'] is None
    gate.set()
    for _ in range(50):
        if not G._job['running']:
            break
        time.sleep(0.05)
    assert G._job['result'] == {'ok': True, 'log': 'OK'}
    html = G.page({})
    assert "fetch('/api/result')" in html and 'replace(/\\/\\?' not in html


def test_secrets_file_is_passed_to_nirvana(tmp_path, monkeypatch):
    """~/.nirvana-gnmi/nirvana.env の KEY=VALUE(Cloudflare Radar のトークンなど)をニルヴァーナの環境変数に渡す"""
    f = tmp_path / 'nirvana.env'
    f.write_text('\ufeff# Cloudflare Radar\nCLOUDFLARE_API_TOKEN = "abc123"\n\nbad key=x\nEMPTY=\nNETLAB_GEOIP_FETCH=1\n',
                 encoding='utf-8')
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    assert G.load_secrets() == {'CLOUDFLARE_API_TOKEN': 'abc123', 'NETLAB_GEOIP_FETCH': '1'}
    assert G.load_secrets(tmp_path / 'none.env') == {}


def test_nirvana_starts_even_when_the_device_sends_no_values(monkeypatch, tmp_path):
    """装置が止まっている(gnmic に値が来ない)ときも、道具が動いていればニルヴァーナは起動する"""
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    calls, checked = [], []
    monkeypatch.setattr(G, 'start_nirvana', lambda form: (calls.append(form['community']), (True, 'started'))[1])
    monkeypatch.setattr(G, 'snmp_check', lambda form: (checked.append(1), (False, 'SNMP NG'))[1])
    monkeypatch.setattr(G, 'run_quickstart', lambda a, f=None: ('no_values', 'NG gnmic が装置から値を受け取れていません'))
    r = G.do_up({'target': '192.168.1.1', 'password': 'pw', 'community': 'public'})
    assert r['ok'] is True and r['nirvana_url'].endswith(':8091/?view=links')
    assert '装置からまだ値が届いていません' in r['log'] and 'NG gnmic' in r['log']
    assert calls == ['public'] and checked == []          # SNMP は装置が止まっているだけかもしれないので外さない


def test_quickstart_returns_3_when_only_the_values_are_missing():
    text = open(os.path.join(os.path.dirname(G.__file__), 'gnmi-quickstart.sh'), encoding='utf-8').read()
    assert 'else exit 3; fi ;;' in text and G.NO_VALUES_YET == 3


def test_run_quickstart_maps_exit_3(monkeypatch):
    class P:
        returncode, stdout, stderr = 3, b'NG', b''
    monkeypatch.setattr(G.subprocess, 'run', lambda *a, **k: P)
    assert G.run_quickstart('up', G.parse_form({'target': '192.168.1.1', 'password': 'x'}))[0] == 'no_values'
    P.returncode = 1
    assert G.run_quickstart('up', G.parse_form({'target': '192.168.1.1', 'password': 'x'}))[0] is False


def test_login_info_save_load_delete(tmp_path, monkeypatch):
    """「ログイン情報を保存 / 読み込む / 削除」: nirvana.env(600)に置き、パスワードは画面に返さない"""
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    ok, log, st = G.creds_action({'action': 'load'})
    assert not ok and not st['saved']
    ok, log, st = G.creds_action({'action': 'save', 'user': 'netops', 'password': 'S3cret!', 'community': 'my-ro'})
    assert ok and st == {'user': 'netops', 'has_password': True, 'community': 'my-ro', 'saved': True}
    assert 'S3cret!' not in json.dumps(st) + log                       # 値は返さない
    assert oct((tmp_path / 'nirvana.env').stat().st_mode & 0o777) == '0o600'
    ok, _, st = G.creds_action({'action': 'save', 'password': 'N3w!'})   # 空の欄は前の値のまま
    assert ok and st['user'] == 'netops' and st['community'] == 'my-ro' and G.load_secrets()['GNMI_PASSWORD'] == 'N3w!'
    for bad in ({'user': 'a b'}, {'community': 'x y'}, {'password': 'a\nb'}, {'password': ' p '}, {}):
        assert not G.creds_action({'action': 'save', **bad})[0]
    # 鍵・トークンの一覧にも、ニルヴァーナ本体に渡す環境にも出さない
    assert 'GNMI_PASSWORD' not in G.secrets_status()['others'] and 'GNMI_PASSWORD' not in G.secrets_for_nirvana()
    assert G.secrets_for_nirvana()['NIRVANA_SNMP_COMMUNITY'] == 'my-ro'
    ok, log, st = G.creds_action({'action': 'delete'})
    assert ok and not st['saved'] and 'GNMI' not in (tmp_path / 'nirvana.env').read_text()


def test_start_uses_the_saved_password_for_the_same_user(tmp_path, monkeypatch):
    """パスワード欄が空でも、保存したユーザーと同じなら保存したパスワードで「開始」する。別ユーザー・削除後は要る"""
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    seen = []
    monkeypatch.setattr(G, 'run_quickstart', lambda a, form=None, **k: (seen.append(form), (False, 'stop here'))[1])
    body = {'target': '192.168.1.1', 'user': 'netops', 'mode': 'native'}
    assert 'パスワード' in G.do_up(body)['log']                         # 保存なし
    G.creds_action({'action': 'save', 'user': 'netops', 'password': 'S3cret!'})
    assert G.do_up(body)['log'] == 'stop here' and seen[-1]['password'] == 'S3cret!'
    assert 'S3cret!' not in (tmp_path / 'last.json').read_text()        # last.json にはパスワードを書かない
    assert 'パスワード' in G.do_up({**body, 'user': 'other'})['log']      # 別ユーザー
    G.creds_action({'action': 'delete'})
    assert 'パスワード' in G.do_up(body)['log']
    assert 'ログイン情報を保存' in G.page({}) and 'c_del' in G.page({})


@pytest.mark.skipif(os.name == 'nt' or not shutil.which('bash') or not shutil.which('python3'), reason='bash と python3 が要る')
def test_quickstart_config_keeps_the_saved_password(tmp_path):
    """gnmi-quickstart.sh を手で動かすとき: 2 回目にパスワードを省くと前回の gnmic.yaml のもの(同じユーザー)を使う。特殊文字もそのまま"""
    sh = os.path.join(ROOT, 'cyber-view-standalone', 'gnmi-quickstart.sh')
    base = {**os.environ, 'GNMI_DIR': str(tmp_path)}
    base.pop('GNMI_PASSWORD', None)
    base.pop('GNMI_FROM_GUI', None)
    args = ['bash', sh, 'config', '--target', '192.0.2.1', '--user', 'admin']
    r = subprocess.run(args + ['--ports', 'Gi1/0/1'], env={**base, 'GNMI_PASSWORD': 'p@ss "x\\y'},
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    first = [ln for ln in (tmp_path / 'gnmic.yaml').read_text().splitlines() if ln.startswith('password')]
    assert oct((tmp_path / 'gnmic.yaml').stat().st_mode & 0o777) == '0o600'
    r = subprocess.run(args + ['--ports', 'Gi1/0/2'], env=base, capture_output=True, text=True, timeout=60,
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and '前回保存したもの' in r.stdout
    text = (tmp_path / 'gnmic.yaml').read_text()
    assert [ln for ln in text.splitlines() if ln.startswith('password')] == first and 'GigabitEthernet1/0/2' in text
    r = subprocess.run(['bash', sh, 'config', '--target', '192.0.2.1', '--user', 'other', '--ports', 'Gi1/0/2'],
                       env=base, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    assert r.returncode == 2 and '保存されたパスワードがありません' in r.stderr
    # 設定画面から(GNMI_FROM_GUI)は gnmic.yaml を読まない(削除したログイン情報を使わないため)
    r = subprocess.run(args + ['--ports', 'Gi1/0/2'], env={**base, 'GNMI_FROM_GUI': '1'}, capture_output=True,
                       text=True, timeout=60, stdin=subprocess.DEVNULL)
    assert r.returncode == 2 and '前回保存したもの' not in r.stdout


# ── 「更新」ボタン: git pull して設定画面を開き直す ──
def _git(cwd, *a):
    return subprocess.run(['git', '-c', 'user.email=t@t', '-c', 'user.name=t', *a], cwd=cwd, check=True,
                          capture_output=True, text=True)


@pytest.mark.skipif(not shutil.which('git'), reason='git が要る')
def test_update_button_pulls_and_reports(tmp_path, monkeypatch):
    origin, seed, a = tmp_path / 'origin.git', tmp_path / 'seed', tmp_path / 'a'
    _git(tmp_path, 'init', '-q', '--bare', '-b', 'main', str(origin))
    seed.mkdir()
    (seed / 'f.txt').write_text('1\n')
    _git(seed, 'init', '-q', '-b', 'main')
    _git(seed, 'add', '-A')
    _git(seed, 'commit', '-qm', 'v1')
    _git(seed, 'push', '-q', str(origin), 'main')
    _git(tmp_path, 'clone', '-q', str(origin), str(a))
    monkeypatch.setattr(G, 'REPO', a)
    assert G.update_app() == ('latest', 'もう最新です')
    assert G.do_update()['restarting'] is False
    (seed / 'f.txt').write_text('2\n')
    _git(seed, 'commit', '-qam', '新しい版')
    _git(seed, 'push', '-q', str(origin), 'main')
    (a / 'f.txt').write_text('local\n')                         # 手元で書き換えていたら上書きしない
    r, log = G.update_app()
    assert r is False and 'f.txt' in log and (a / 'f.txt').read_text() == 'local\n'
    _git(a, 'checkout', '--', 'f.txt')
    restarted = []
    monkeypatch.setattr(G, 'restart_self', lambda relaunch: restarted.append(relaunch))
    monkeypatch.setattr(G.threading, 'Timer', lambda s, f, args=(): type('T', (), {'start': lambda self: f(*args)})())
    monkeypatch.setattr(G, 'port_open', lambda port, host='127.0.0.1': port == G.NIRVANA_PORT)
    res = G.do_update()
    assert res['ok'] and res['restarting'] and '新しい版' in res['log'] and (a / 'f.txt').read_text() == '2\n'
    assert restarted == [True]                                  # 動いていたニルヴァーナも開き直す


def test_update_button_outside_git_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'REPO', tmp_path)
    r, log = G.update_app()
    assert r is False and 'git で取ったフォルダではない' in log
    assert 'id="upd"' in G.page({}) and "'/api/update'" in G.PAGE
    assert G.status.__code__  # status は version と pid を返す(画面が切り替わりを待つのに使う)


def test_panel_layout_tabs_result_panel_and_key_groups():
    """操作パネル(版 21): タブ・モードで出し分ける装置の欄・下に常に見える結果・つなぎ先のまとまり"""
    html = G.page({})
    for tab in ('start', 'conn', 'svc', 'auto'):
        assert f'data-t="{tab}"' in html and f'id="p_{tab}"' in html
    assert 'id="dev_native"' in html and 'id="dev_addon"' in html and 'function applyMode()' in html
    assert 'id="panel"' in html and "document.body.classList.add('pan')" in html     # 結果は画面の下に出す
    for key in ('ZABBIX_URL', 'LIBRENMS_TOKEN', 'ANTHROPIC_API_KEY', 'CLOUDFLARE_API_TOKEN'):
        assert f"'{key}'" in html                                              # どのまとまりに出すか
    assert "check:'zcheck'" in html and "check:'lcheck'" in html             # つながるか試すボタンはまとまりの中
    assert 'id="apreview"' in html and 'data-goto="conn"' in html            # アドオンの欄から「つなぎ先」へ
    assert '鍵・トークン」に' not in G.PAGE and 'ニルヴァーナ 操作パネル' in html


def test_start_nirvana_with_saved_community_does_not_crash(tmp_path, monkeypatch):
    """nirvana.env に NIRVANA_SNMP_COMMUNITY を保存していると「開始」が
    dict() got multiple values で落ちていた(サンドボックスの Zabbix・LibreNMS で発見)"""
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    monkeypatch.setattr(G, 'load_secrets', lambda: {'ZABBIX_TOKEN': 'z' * 8, 'NIRVANA_SNMP_COMMUNITY': 'saved-ro'})
    seen = []
    monkeypatch.setattr(G, 'launch_mode', lambda mode, env, tools=False: (seen.append(env), (True, 'ok'))[1])
    form = {'mode': 'zabbix', '_config_text': 'sources: {}\n', 'community': ''}
    assert G.start_nirvana(form) == (True, 'ok')
    assert seen[-1]['NIRVANA_SNMP_COMMUNITY'] == 'saved-ro'      # 画面が空なら保存したものを使う
    G.start_nirvana(dict(form, community='typed-ro'))
    assert seen[-1]['NIRVANA_SNMP_COMMUNITY'] == 'typed-ro'      # 画面で入れたものが優先
