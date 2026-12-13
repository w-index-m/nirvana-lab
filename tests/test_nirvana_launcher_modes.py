"""モード(ネイティブ / Zabbix アドオン / 両方)を選んで起動する start_nirvana.py、画面のモード表示、gnmi-quickstart.sh restart"""
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent.parent / 'cyber-view-standalone'
sys.path.insert(0, str(HERE))

import setup_gui  # noqa: E402
import start_nirvana as pair  # noqa: E402

QS = HERE / 'gnmi-quickstart.sh'


def test_zabbix_config_keeps_devices_and_only_zabbix_source():
    cfg = {'title': 'gNMI', 'devices': [{'id': 'sw1'}], 'links': [{'a': 'sw1'}],
           'sources': {'prometheus': {'url': 'x'}, 'syslog': {'listen': '0.0.0.0:514'},
                       'flow': {'netflow': 2055}, 'zabbix': {'url': 'z', 'token': '${ZABBIX_TOKEN}'}}}
    z = pair.zabbix_config(cfg)
    assert z['sources'] == {'zabbix': {'url': 'z', 'token': '${ZABBIX_TOKEN}'}}
    assert z['title'] == 'ZABBIX ADD-ON' and z['mode'] == 'zabbix' and z['devices'] == cfg['devices'] and z['links'] == cfg['links']
    assert cfg['sources']['syslog']          # 元の設定は変えない
    assert pair.zabbix_config({'sources': {'prometheus': {}}}) is None
    n = pair.native_config(cfg)
    assert set(n['sources']) == {'prometheus', 'syslog', 'flow'} and n['mode'] == 'native' and n['title'] == 'NATIVE'
    assert 'zabbix' in cfg['sources']        # 元の設定は変えない
    assert pair.native_config({'sources': {'zabbix': {'url': 'z'}}}) is None


def test_ask_mode_by_number_and_default():
    answers = iter(['9', '2'])
    assert pair.ask_mode(lambda _: next(answers)) == 'zabbix'     # 範囲外は聞き直す
    assert pair.ask_mode(lambda _: '') == 'both'                  # Enter だけなら両方
    assert pair.ask_mode(lambda _: 'native') == 'native'


def test_collector_reports_mode():
    from cvs.collector import Collector
    z = {'url': 'http://127.0.0.1:9/api_jsonrpc.php', 'token': 't'}
    base = {'devices': [], 'links': []}
    assert Collector(dict(base, sources={'zabbix': z})).mode() == 'zabbix'
    assert Collector(dict(base, sources={'prometheus': {'url': 'http://127.0.0.1:9'}})).mode() == 'native'
    assert Collector(dict(base, sources={'prometheus': {'url': 'http://127.0.0.1:9'}, 'zabbix': z})).mode() == 'both'
    assert Collector(dict(base, mode='native', sources={'zabbix': z})).mode() == 'native'   # 設定の mode が優先


def test_screen_shows_mode_badge():
    html = (HERE.parent / 'static' / 'cyber_view.html').read_text(encoding='utf-8')
    assert "zabbix: ['ZABBIX ADD-ON', 'Zabbix アドオンモード'" in html and "native: ['NATIVE', 'ネイティブモード'" in html


def test_bat_calls_launcher_with_crlf_rule():
    bat = (HERE / 'start-nirvana-cli.bat').read_text(encoding='utf-8')
    assert 'start_nirvana.py' in bat
    attrs = (HERE.parent / '.gitattributes').read_text(encoding='utf-8')
    assert '*.bat text eol=crlf' in attrs


def test_main_without_config_tells_to_run_setup_first(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(setup_gui, 'STATE_DIR', tmp_path)
    assert pair.main(['--no-browser']) == 1
    assert '設定画面' in capsys.readouterr().out


def test_zabbix_mode_without_token_explains(tmp_path, monkeypatch, capsys):
    (tmp_path / 'nirvana.yaml').write_text(yaml.safe_dump({'devices': [], 'sources': {'prometheus': {'url': 'x'}}}),
                                           encoding='utf-8')
    monkeypatch.setattr(setup_gui, 'STATE_DIR', tmp_path)
    assert pair.main(['--no-browser', '--mode', 'zabbix']) == 1
    assert 'ZABBIX_TOKEN' in capsys.readouterr().out


def _free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.mark.parametrize('mode,expect', [('both', 2), ('native', 1), ('zabbix', 1)])
def test_main_starts_chosen_mode_and_passes_secrets(tmp_path, monkeypatch, mode, expect):
    """選んだモードの設定(nirvana-native.yaml / nirvana-zabbix.yaml)を作り、server.py を nirvana.env の秘密付きで起動する"""
    cfg = {'title': 'gNMI', 'poll_interval': 10,
           'devices': [{'id': 'sw1', 'hostname': 'SW1', 'type': 'catalyst', 'mgmt_ip': '127.0.0.1',
                        'interfaces': [{'name': 'GigabitEthernet1/0/1'}]}],
           'links': [],
           'sources': {'syslog': {'listen': f'127.0.0.1:{_free_port()}'},
                       'zabbix': {'url': 'http://127.0.0.1:9/api_jsonrpc.php', 'token': '${ZABBIX_TOKEN}'}}}
    (tmp_path / 'nirvana.yaml').write_text(yaml.safe_dump(cfg), encoding='utf-8')
    (tmp_path / 'nirvana.env').write_text('ZABBIX_TOKEN="dummy-for-test"\n', encoding='utf-8')
    monkeypatch.setattr(setup_gui, 'STATE_DIR', tmp_path)
    p1, p2 = _free_port(), _free_port()
    monkeypatch.setattr(pair, 'PORT_MAIN', p1)
    monkeypatch.setattr(pair, 'PORT_ZBX', p2)
    started = []
    real_launch = pair.launch

    def launch(cfg_path, port, name, env):
        assert env.get('ZABBIX_TOKEN') == 'dummy-for-test'
        p = real_launch(cfg_path, port, name, env)
        started.append(p)
        return p

    monkeypatch.setattr(pair, 'launch', launch)
    seen = {}

    def wait(procs):     # Ctrl+C の代わり: 2 つとも口が開いているのを見てから止める
        seen['open'] = [setup_gui.port_open(p1), setup_gui.port_open(p2)]
        raise KeyboardInterrupt

    monkeypatch.setattr(pair, 'wait_until_stopped', wait)
    assert pair.main(['--no-browser', '--no-tools', '--no-zabbix-server', '--mode', mode]) == 0
    assert len(started) == expect and all(p is not None for p in started)
    assert seen['open'] == [mode != 'zabbix', mode != 'native']
    if mode != 'native':
        z = yaml.safe_load((tmp_path / 'nirvana-zabbix.yaml').read_text(encoding='utf-8'))
        assert list(z['sources']) == ['zabbix'] and z['mode'] == 'zabbix'
    if mode != 'zabbix':
        n = yaml.safe_load((tmp_path / 'nirvana-native.yaml').read_text(encoding='utf-8'))
        assert 'zabbix' not in n['sources'] and n['mode'] == 'native'
    for p in started:
        p.wait(10)
    assert not (tmp_path / 'nirvana.pid').exists() and not (tmp_path / 'nirvana-zabbix.pid').exists()


def _qs(args, env):
    return subprocess.run(['bash', str(QS)] + args, capture_output=True, text=True, timeout=60,
                          env=dict(os.environ, **env))


def test_restart_without_previous_config_fails_kindly(tmp_path):
    r = _qs(['restart', '--dir', str(tmp_path)], {})
    assert r.returncode == 1 and '前回の設定がありません' in r.stdout + r.stderr


@pytest.mark.skipif(os.name == 'nt', reason='bash')
def test_restart_starts_tools_from_saved_config_without_password(tmp_path):
    """前回の設定(gnmic.yaml)があれば、パスワードを聞かずに gnmic と Prometheus を起動し直す。値が来なければ 3"""
    d = tmp_path / 'g'
    d.mkdir()
    (d / 'gnmic.yaml').write_text('x: 1\n')
    (d / 'prometheus.yml').write_text('x: 1\n')
    prom = d / 'prometheus-2.54.1.linux-amd64'
    prom.mkdir()
    binp = tmp_path / 'bin'
    binp.mkdir()
    for f in (prom / 'prometheus', binp / 'gnmic'):
        f.write_text('#!/bin/sh\nexec sleep 30\n')
        f.chmod(0o755)
    env = {'PATH': f'{binp}:{os.environ["PATH"]}'}
    try:
        r = _qs(['restart', '--dir', str(d), '--wait', '1'], env)
        out = r.stdout + r.stderr
        assert 'パスワード' not in out
        assert (d / 'gnmic.pid').exists() and (d / 'prometheus.pid').exists()
        assert not (d / 'snmp_exporter.pid').exists()       # snmp-auth.yml が無ければ動かさない
        assert r.returncode == 3
    finally:
        _qs(['down', '--dir', str(d)], env)
    assert not (d / 'gnmic.pid').exists()
