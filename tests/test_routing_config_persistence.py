"""
Cisco/Catalyst のルーティングプロセス設定(router rip / ospf / bgp)の永続化テスト

以前は _save_config() が router ブロックを保存しておらず、アプリを再起動すると
running-config から router rip 等が消えていた(ルートインジェクターでの確認時に
発見)。running-config に出る router ブロックを保存し、起動時に CLI として
打ち直すことを確かめる。
"""

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import app
from engine.protocols import rip_engine
from engine.rules import DeviceState

DEV = 'persist-cat'


def test_extract_routing_cli_takes_only_router_blocks():
    cfg = '\n'.join([
        'hostname Cat1',
        '!',
        'interface Vlan10',
        ' ip address 10.9.9.1 255.255.255.0',
        '!',
        'router rip',
        ' version 2',
        ' network 10.9.9.0',
        '!',
        'router ospf 1',
        ' router-id 10.9.9.1',
        ' network 10.9.9.0 0.0.0.255 area 0',
        '!',
        'router bgp 65099',
        ' neighbor 10.9.9.100 remote-as 65001',
        'line con 0',
        ' exec-timeout 0 0',
        'end',
    ])
    assert app._extract_routing_cli(cfg) == [
        'router rip', ' version 2', ' network 10.9.9.0',
        'router ospf 1', ' router-id 10.9.9.1', ' network 10.9.9.0 0.0.0.255 area 0',
        'router bgp 65099', ' neighbor 10.9.9.100 remote-as 65001',
    ]


def test_router_rip_survives_save_and_restart(tmp_path, monkeypatch):
    cfg_path = tmp_path / 'saved_config.json'
    monkeypatch.setattr(app, 'SAVED_CONFIG_PATH', cfg_path)
    monkeypatch.setattr(app, 'device_sessions', {})
    rip_engine.nodes.pop(DEV, None)

    async def cli(*cmds):
        out = ''
        for c in cmds:
            out = (await app.cli_command({'device_id': DEV, 'command': c})).get('output', '')
        return out

    try:
        app.device_sessions[DEV] = DeviceState('catalyst', 'PersistCat')
        # RIP は network 文に合うIPを持つインターフェースが無いと有効にならない
        asyncio.run(cli('enable', 'configure terminal', 'interface Vlan10',
                        'ip address 10.9.9.1 255.255.255.0', 'exit',
                        'router rip', 'version 2', 'network 10.9.9.0', 'end'))
        app._save_config()

        saved = json.loads(cfg_path.read_text(encoding='utf-8'))
        lines = saved['devices'][DEV].get('routing_cli')
        assert lines and lines[0] == 'router rip', f'router rip が保存されていない: {lines}'
        assert ' network 10.9.9.0' in lines

        # 再起動相当: 装置とRIPエンジンの状態を消してから読み込み直す
        monkeypatch.setattr(app, 'device_sessions', {})
        rip_engine.nodes.pop(DEV, None)
        app._load_config()
        restored = app.device_sessions[DEV]
        assert restored._pending_routing_cli == lines
        mode_before = restored.mode

        asyncio.run(app._replay_routing_cli())

        assert restored.mode == mode_before, '打ち直した後にモードが戻っていない'
        assert restored._pending_routing_cli is None
        protocols = asyncio.run(cli('show ip protocols'))
        assert 'Routing Protocol is "rip"' in protocols, protocols
        running = asyncio.run(cli('show running-config'))
        assert 'router rip' in running and ' network 10.9.9.0' in running
    finally:
        rip_engine.nodes.pop(DEV, None)


def test_pending_routing_lines_kept_if_saved_before_replay(tmp_path, monkeypatch):
    """起動直後(打ち直す前)に自動保存が走っても、読み込んだ行を失わない。"""
    cfg_path = tmp_path / 'saved_config.json'
    monkeypatch.setattr(app, 'SAVED_CONFIG_PATH', cfg_path)
    monkeypatch.setattr(app, 'device_sessions', {})
    state = DeviceState('catalyst', 'PersistCat')
    state._pending_routing_cli = ['router rip', ' network 10.9.9.0']
    app.device_sessions[DEV] = state

    app._save_config()

    saved = json.loads(cfg_path.read_text(encoding='utf-8'))
    assert saved['devices'][DEV]['routing_cli'] == ['router rip', ' network 10.9.9.0']
