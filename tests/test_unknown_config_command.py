"""
設定モードで打った不明なコマンドの扱いの回帰テスト。

以前は設定モードで何を打っても黙って受け付けて捨てていたため、
"foobar xyz" のようなタイプミスにも気付けず、ntp server や banner の
ように受け付けた設定も show running-config に出なかった。
"""

import os
import sys

os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402

client = TestClient(app_module.app)


def _device(device_id, device_type):
    client.post('/api/device', json={
        'id': device_id, 'type': device_type, 'hostname': device_id})

    def run(cmd):
        r = client.post('/api/cli', json={'device_id': device_id, 'command': cmd})
        return r.json().get('output', '')
    return run


def _config(device_id, device_type):
    run = _device(device_id, device_type)
    if device_type == 'sir':
        run('configure')
    else:
        run('enable')
        run('configure terminal')
    return run


def test_catalyst_rejects_unknown_word():
    run = _config('ucc-cat-1', 'catalyst')
    out = run('foobar xyz')
    assert out.startswith("% Invalid input detected at '^' marker.")


def test_nexus_rejects_unknown_word():
    run = _config('ucc-nx-1', 'nexus')
    assert run('foobar xyz').startswith("% Invalid command at '^' marker.")


def test_sir_rejects_unknown_word_and_does_not_keep_it():
    run = _config('ucc-sir-1', 'sir')
    assert run('foobar xyz') == '% Unknown command.'
    assert 'foobar' not in run('show running-config')


def test_real_but_unmodeled_commands_are_still_accepted():
    run = _config('ucc-cat-2', 'catalyst')
    run('router ospf 1')
    assert run('no auto-summary') == ''
    run('exit')
    assert run('int GigabitEthernet1/0/2') == ''   # 省略形も通る


def test_unmodeled_global_and_interface_lines_show_in_running_config():
    run = _config('ucc-cat-3', 'catalyst')
    for cmd in ('ntp server 10.0.0.5', 'banner motd ^C hello ^C',
                'interface GigabitEthernet1/0/2', 'speed 100', 'mtu 9000', 'end'):
        assert run(cmd) == '', cmd
    cfg = run('show running-config')
    assert 'ntp server 10.0.0.5' in cfg
    assert 'banner motd ^C hello ^C' in cfg
    block = cfg.split('interface GigabitEthernet1/0/2', 1)[1].split('!', 1)[0]
    assert ' speed 100' in block and ' mtu 9000' in block
    assert cfg.count('ntp server 10.0.0.5') == 1


def test_no_form_removes_remembered_line():
    run = _config('ucc-cat-4', 'catalyst')
    run('ntp server 10.0.0.6')
    run('no ntp server 10.0.0.6')
    run('end')
    assert 'ntp server 10.0.0.6' not in run('show running-config')


def test_nexus_unmodeled_line_shows_in_running_config():
    run = _config('ucc-nx-2', 'nexus')
    run('ntp server 10.0.0.7')
    run('end')
    assert 'ntp server 10.0.0.7' in run('show running-config')


def test_modeled_settings_are_not_duplicated_by_remembered_lines():
    """生成側がすでに出している種類の設定(username / snmp-server community)は、
    覚えた古い行を足さない。password → secret に変えたら password 行は消える"""
    run = _config('UC-DUP1', 'catalyst')
    run('username ops privilege 15 password weak1')
    run('username ops privilege 15 secret Str0ngP@ss')
    run('snmp-server community public ro')
    run('end')
    cfg = run('show running-config')
    ops = [ln for ln in cfg.splitlines() if ln.startswith('username ops')]
    assert len(ops) == 1 and 'secret' in ops[0], ops
    comm = [ln for ln in cfg.splitlines()
            if ln.lower().startswith('snmp-server community public')]
    assert len(comm) == 1, comm


def test_line_only_setting_typed_at_global_is_not_shown():
    run = _config('UC-DUP2', 'catalyst')
    run('transport input all')
    run('end')
    assert 'transport input all' not in run('show running-config')
