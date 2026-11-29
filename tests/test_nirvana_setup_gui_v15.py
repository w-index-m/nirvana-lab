"""設定画面 版 15: モードの選択・鍵とトークンの入力・稼働状況の操作・自動起動"""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'cyber-view-standalone'))
import setup_gui as G  # noqa: E402


def test_page_has_modes_secrets_services_and_autostart():
    html = G.page({'mode': 'zabbix'})
    assert 'name="mode" value="zabbix" checked' in html and 'name="mode" value="native" >' in html
    for ident in ('id="relaunch"', 'id="svc"', 'id="sk"', 'id="ssave"', 'id="as_logon"', 'id="as_docker"'):
        assert ident in html
    assert "mode:modeVal()" in html


def test_secrets_are_saved_without_losing_other_lines_and_never_returned(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    (tmp_path / 'nirvana.env').write_text('# メモ\nCLOUDFLARE_API_TOKEN=cf\nZABBIX_TOKEN=old\n', encoding='utf-8')
    st = G.save_secrets({'ZABBIX_TOKEN': ' new-token ', 'GROQ_API_KEY': '', 'NIRVANA_AI_PROVIDER': 'ollama'})
    text = (tmp_path / 'nirvana.env').read_text(encoding='utf-8')
    assert '# メモ' in text and 'CLOUDFLARE_API_TOKEN=cf' in text and 'ZABBIX_TOKEN=new-token' in text
    assert 'GROQ_API_KEY' not in text                     # 空の欄は変えない
    assert G.load_secrets()['NIRVANA_AI_PROVIDER'] == 'ollama'
    dumped = json.dumps(st)
    assert 'new-token' not in dumped and 'cf' not in dumped.replace('cfg', '')     # 値は画面に返さない
    assert {k['key']: k['set'] for k in st['known']}['ZABBIX_TOKEN'] is True
    G.save_secrets(remove=['ZABBIX_TOKEN'])
    assert 'ZABBIX_TOKEN' not in G.load_secrets() and G.load_secrets()['CLOUDFLARE_API_TOKEN'] == 'cf'
    for bad in ({'bad key': 'x'}, {'ZABBIX_TOKEN': 'a\nEVIL=1'}):
        with pytest.raises(ValueError):
            G.save_secrets(bad)
    with pytest.raises(ValueError):
        G.save_secrets(remove=['x;rm'])


def test_zabbix_mode_needs_a_token_but_not_a_password(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    called = []
    monkeypatch.setattr(G, 'run_quickstart', lambda *a, **k: called.append('qs') or (True, ''))
    monkeypatch.setattr(G, 'start_nirvana', lambda form: (called.append(form['mode']), (True, 'started'))[1])
    r = G.do_up({'target': '192.168.1.1', 'mode': 'zabbix'})
    assert r['ok'] is False and 'ZABBIX_TOKEN' in r['log'] and called == []
    G.save_secrets({'ZABBIX_TOKEN': 't'})
    r = G.do_up({'target': '192.168.1.1', 'mode': 'zabbix'})
    assert r['ok'] and r['nirvana_url'].endswith(':8093/?view=links') and called == ['zabbix']   # gnmic は使わない
    assert json.loads((tmp_path / 'last.json').read_text(encoding='utf-8'))['mode'] == 'zabbix'


def test_relaunch_uses_the_last_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    seen = []
    monkeypatch.setattr(G, 'launch_mode', lambda mode, *a, **k: (seen.append(mode), (True, ''))[1])
    G.launch_saved()
    (tmp_path / 'nirvana.env').write_text('ZABBIX_TOKEN=t\n', encoding='utf-8')
    G.launch_saved()
    (tmp_path / 'last.json').write_text(json.dumps({'mode': 'zabbix'}), encoding='utf-8')
    G.launch_saved()
    assert seen == ['native', 'both', 'zabbix']      # 記録が無ければ、トークンがあるかで決める


def test_services_list_and_unknown_action():
    names = [s['name'] for s in G.services()]
    assert names[0] == 'zabbix' and 'nirvana' in names and 'nirvana-zabbix' in names and 'gnmic' in names
    assert G.service_action('nope', 'start')[0] is False
    assert G.service_action('nirvana', 'rm -rf')[0] is False


def test_nirvana_log_and_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'STATE_DIR', tmp_path)
    (tmp_path / 'nirvana-zabbix.log').write_text('\n'.join(f'line{i}' for i in range(100)), encoding='utf-8')
    ok, log = G.service_action('nirvana-zabbix', 'log')
    assert ok and log.splitlines()[-1] == 'line99' and len(log.splitlines()) == 40
    port = G.NIRVANA_ZBX_PORT
    if not G.port_open(port):
        assert G.service_action('nirvana-zabbix', 'stop')[0]


def test_logon_autostart_writes_startup_cmd_and_desktop_shortcut(tmp_path, monkeypatch):
    monkeypatch.setattr(G, 'on_windows', lambda: True)
    monkeypatch.setenv('APPDATA', str(tmp_path / 'AppData'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'u'))
    (tmp_path / 'u' / 'Desktop').mkdir(parents=True)
    ok, msg = G.set_logon_autostart(True)
    f = tmp_path / 'AppData' / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs' / 'Startup' / G.AUTOSTART_NAME
    text = f.read_bytes().decode()
    assert ok and '--no-open --autostart' in text and 'setup_gui.py' in text and '\r\n' in text
    assert (tmp_path / 'u' / 'Desktop' / 'ニルヴァーナ設定.url').read_text(encoding='utf-8').startswith('[InternetShortcut]')
    st = G.autostart_status()
    assert st['logon'] and st['shortcut']
    G.set_logon_autostart(False)
    assert not f.exists() and not G.autostart_status()['logon']


def test_autostart_is_windows_only_here(monkeypatch):
    monkeypatch.setattr(G, 'on_windows', lambda: False)
    assert G.set_logon_autostart(True)[0] is False and G.set_wsl_docker_boot()[0] is False


@pytest.mark.parametrize('before,expect,code', [
    ('', 'command = service docker start', 0),
    ('[boot]\nsystemd=true\n', 'command = service docker start', 0),
    ('[network]\nhostname=x\n', '[boot]\ncommand = service docker start', 0),
    ('[boot]\ncommand = echo hi\n', 'command = echo hi', 4),
])
def test_wsl_conf_boot_command(tmp_path, before, expect, code):
    """/etc/wsl.conf の [boot] に docker の起動を足す(別の command があれば書き換えない。2 回目は何もしない)"""
    f = tmp_path / 'wsl.conf'
    f.write_text(before)
    script = G.WSL_DOCKER_BOOT.replace('/etc/wsl.conf', str(f))
    r = subprocess.run(['sh', '-c', script], capture_output=True, text=True)
    assert r.returncode == code and expect in f.read_text()
    if code == 0:
        again = subprocess.run(['sh', '-c', script], capture_output=True, text=True)
        assert 'already' in again.stdout and f.read_text().count('service docker start') == 1


def test_second_launch_just_opens_the_running_screen(monkeypatch):
    monkeypatch.setattr(G, 'port_open', lambda port, host='127.0.0.1': True)
    monkeypatch.setattr(G, '_is_setup_gui', lambda port: True)
    opened = []
    monkeypatch.setattr(G.webbrowser, 'open', lambda url: opened.append(url))
    G.main(['--port', '8092'])
    assert opened == ['http://localhost:8092/']


@pytest.mark.skipif(not __import__('shutil').which('node'), reason='node が無い')
def test_page_script_is_valid_javascript(tmp_path):
    """PAGE は普通の Python 文字列なので、JS の '\\n' を '\n' と書くと本物の改行になり画面が空になる(版 15 で踏んだ)"""
    html = G.page({})
    js = html.split('<script>', 1)[1].split('</script>', 1)[0]
    f = tmp_path / 'page.js'
    f.write_text(js, encoding='utf-8')
    r = subprocess.run(['node', '--check', str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


class _Run:
    """wsl.exe の代わり。出力は本物と同じ UTF-16LE"""
    def __init__(self, state='Running'):
        self.state, self.calls = state, []

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        if argv[:3] == ['wsl', '-l', '-v']:
            out = (f'  NAME            STATE           VERSION\r\n* Ubuntu-26.04    {self.state}         2\r\n'
                   '  docker-desktop  Stopped         2\r\n').encode('utf-16-le')
        else:
            if argv == ['wsl', '--shutdown']:
                self.state = 'Stopped'
            if argv == ['wsl', '-e', 'true']:
                self.state = 'Running'
            out = b''
        return subprocess.CompletedProcess(argv, 0, out, b'')


def test_wsl_info_reads_utf16_without_starting_wsl():
    r = _Run('Stopped')
    w = G.wsl_info(r)
    assert w['installed'] and w['distro'] == 'Ubuntu-26.04' and w['running'] is False and w['version'] == 2
    assert [d['name'] for d in w['distros']] == ['Ubuntu-26.04', 'docker-desktop']
    assert r.calls == [['wsl', '-l', '-v']]          # 状態を見るだけでは WSL を起こさない

    def missing(*a, **k):
        raise FileNotFoundError
    assert G.wsl_info(missing)['installed'] is False


def test_wsl_row_and_actions(monkeypatch):
    r = _Run('Running')
    monkeypatch.setattr(G, 'on_windows', lambda: True)
    monkeypatch.setattr(G, 'wsl_info', lambda run=r: G.__dict__['_wsl_info_real'](r))
    rows = G.services()
    assert rows[0]['name'] == 'wsl' and rows[0]['up'] and 'Ubuntu-26.04' in rows[0]['label'] and rows[0]['port'] is None
    ok, msg = G.wsl_action('stop', r)
    assert ok and ['wsl', '--shutdown'] in r.calls and r.state == 'Stopped'
    ok, msg = G.wsl_action('start', r)
    assert ok and r.state == 'Running' and 'Ubuntu-26.04' in msg
    ok, msg = G.wsl_action('log', r)
    assert ok and 'Ubuntu-26.04' in msg
    monkeypatch.setattr(G, 'on_windows', lambda: False)
    assert G.wsl_action('start', r)[0] is False
    assert all(x['name'] != 'wsl' for x in G.services())        # Linux では WSL の行は出さない


G._wsl_info_real = G.wsl_info
