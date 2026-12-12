"""
受け付けた設定が show に反映されることの回帰テスト。

以前は次の設定が受け付けられるだけで、show の表示が変わらなかった。
- Catalyst: speed/duplex/mtu、spanning-tree mode mst、vrf definition、
  ntp server、ip dhcp pool
- Nexus: feature ospf、interface の description / switchport mode trunk、
  ip route、router ospf の router-id
- Si-R: show candidate-config が固定の見本を返していた
"""

import os
import sys

os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402

client = TestClient(app_module.app)


def _config(device_id, device_type):
    client.post('/api/device', json={
        'id': device_id, 'type': device_type, 'hostname': device_id})

    def run(cmd):
        r = client.post('/api/cli', json={'device_id': device_id, 'command': cmd})
        return r.json().get('output', '')
    if device_type == 'sir':
        run('configure')
    else:
        run('enable')
        run('configure terminal')
    return run


def test_catalyst_speed_duplex_mtu_in_show_interfaces():
    run = _config('crs-cat-1', 'catalyst')
    for cmd in ('interface GigabitEthernet1/0/2', 'speed 100', 'duplex full',
                'mtu 9000', 'end'):
        assert run(cmd) == '', cmd
    out = run('show interfaces GigabitEthernet1/0/2')
    assert 'MTU 9000 bytes, BW 100000 Kbit/sec' in out
    assert 'Full-duplex, 100Mb/s' in out


def test_catalyst_rejects_out_of_range_mtu():
    run = _config('crs-cat-2', 'catalyst')
    run('interface GigabitEthernet1/0/2')
    assert run('mtu 99999').startswith('% Invalid input')


def test_catalyst_mst_mode_shown():
    run = _config('crs-cat-3', 'catalyst')
    run('spanning-tree mode mst')
    run('end')
    assert run('show spanning-tree summary').startswith('Switch is in mst mode')
    assert 'spanning-tree mode mst' in run('show running-config')


def test_catalyst_vrf_definition():
    run = _config('crs-cat-4', 'catalyst')
    for cmd in ('vrf definition RED', 'rd 65000:1', 'address-family ipv4',
                'exit-address-family', 'exit', 'interface GigabitEthernet1/0/3',
                'vrf forwarding RED', 'end'):
        assert run(cmd) == '', cmd
    out = run('show vrf')
    assert 'RED' in out and '65000:1' in out and 'GigabitEthernet1/0/3' in out
    cfg = run('show running-config')
    assert 'vrf definition RED' in cfg and ' rd 65000:1' in cfg
    assert cfg.count('vrf definition RED') == 1


def test_catalyst_vrf_forwarding_needs_defined_vrf():
    run = _config('crs-cat-5', 'catalyst')
    run('interface GigabitEthernet1/0/3')
    assert 'not configured' in run('vrf forwarding NOPE')


def test_catalyst_ntp_follows_configuration():
    run = _config('crs-cat-6', 'catalyst')
    run('end')
    assert run('show ntp associations') == '%NTP is not enabled.'
    run('configure terminal')
    run('ntp server 10.0.0.5')
    run('end')
    out = run('show ntp associations')
    assert '10.0.0.5' in out and '.GPS.' not in out
    assert run('show ntp status').startswith('Clock is unsynchronized')


def test_catalyst_dhcp_pool_in_running_config():
    run = _config('crs-cat-7', 'catalyst')
    for cmd in ('ip dhcp excluded-address 10.9.9.1 10.9.9.10', 'ip dhcp pool P1',
                'network 10.9.9.0 255.255.255.0', 'default-router 10.9.9.1', 'end'):
        run(cmd)
    cfg = run('show running-config')
    assert 'ip dhcp excluded-address 10.9.9.1 10.9.9.10' in cfg
    assert 'ip dhcp pool P1' in cfg
    assert ' network 10.9.9.0 255.255.255.0' in cfg
    assert ' default-router 10.9.9.1' in cfg


def test_nexus_running_config_reflects_config():
    run = _config('crs-nx-1', 'nexus')
    for cmd in ('feature ospf', 'router ospf 1', 'router-id 1.1.1.1', 'exit',
                'interface Ethernet1/1', 'description uplink', 'switchport mode trunk',
                'exit', 'ip route 10.98.0.0/16 10.0.0.1', 'end'):
        run(cmd)
    cfg = run('show running-config')
    assert 'feature ospf' in cfg
    block = cfg.split('interface Ethernet1/1\n', 1)[1].split('\n\n', 1)[0]
    assert '  description uplink' in block
    assert '  switchport mode trunk' in block
    assert 'ip route 10.98.0.0/16 10.0.0.1' in cfg
    assert 'router ospf 1\n  router-id 1.1.1.1' in cfg


def test_sir_candidate_config_matches_running_config():
    run = _config('crs-sir-1', 'sir')
    run('lan 0 ip address 10.1.1.1/24 3')
    cand = run('show candidate-config')
    assert 'lan 0 ip address 10.1.1.1/24 3' in cand
    assert 'wan 1 ppp' not in cand
    assert cand == run('show running-config')
