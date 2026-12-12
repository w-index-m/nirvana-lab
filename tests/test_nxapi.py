"""NX-API(feature nxapi → POST /ins/{device_id})"""
import os
import sys
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


@pytest.fixture(scope='module')
def client():
    os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
    from fastapi.testclient import TestClient
    import app as A
    c = TestClient(A.app)
    saved, A.SAVED_CONFIG_PATH = A.SAVED_CONFIG_PATH, A.SAVED_CONFIG_PATH.with_name('no-such-saved-config.json')
    try:
        c.__enter__()
    finally:
        A.SAVED_CONFIG_PATH = saved
    yield c


def _cli(client, d, *cmds):
    out = ''
    for x in cmds:
        out = client.post('/api/cli', json={'device_id': d, 'command': x}).json().get('output', '')
    return out


def _nexus(client, nxapi=True):
    d = 'nx' + uuid.uuid4().hex[:6]
    client.post('/api/device', json={'id': d, 'type': 'nexus', 'hostname': d.upper()})
    if nxapi:
        _cli(client, d, 'configure terminal', 'feature nxapi', 'end')
    return d


def _ins(typ, cmds):
    return {'ins_api': {'version': '1.0', 'type': typ, 'chunk': '0', 'sid': '1',
                        'input': cmds, 'output_format': 'json'}}


def test_needs_feature_nxapi_and_nexus(client):
    d = _nexus(client, nxapi=False)
    r = client.post(f'/ins/{d}', json=_ins('cli_show', 'show version'))
    assert r.status_code == 404 and 'feature nxapi' in r.json()['error']
    c = 'c' + uuid.uuid4().hex[:6]
    client.post('/api/device', json={'id': c, 'type': 'cisco', 'hostname': 'C'})
    assert client.post(f'/ins/{c}', json=_ins('cli_show', 'show version')).status_code == 404


def test_feature_shows_in_running_config_and_show_feature(client):
    d = _nexus(client)
    assert 'feature nxapi' in _cli(client, d, 'show running-config')
    assert any(ln.startswith('nxapi') and 'enabled' in ln for ln in _cli(client, d, 'show feature').splitlines())


def test_ins_api_cli_show_and_cli_conf(client):
    d = _nexus(client)
    r = client.post(f'/ins/{d}', json=_ins('cli_show', 'show version'))
    assert r.status_code == 200
    o = r.json()['ins_api']['outputs']['output']
    assert o['code'] == '200' and 'NXOS: version' in o['body']

    r = client.post(f'/ins/{d}', json=_ins('cli_conf', 'interface Ethernet1/1 ;no switchport ;'
                                                      'ip address 10.81.1.1/24 ;no shutdown'))
    outs = r.json()['ins_api']['outputs']['output']
    assert [o['code'] for o in outs] == ['200'] * 4
    assert '10.81.1.1' in _cli(client, d, 'show ip interface brief')
    # 設定後も CLI のモードは元のまま(exec)
    assert client.post('/api/cli', json={'device_id': d, 'command': 'show clock'}).json().get('mode') == 'exec'


def test_ins_api_multiple_and_error(client):
    d = _nexus(client)
    outs = client.post(f'/ins/{d}', json=_ins('cli_show', 'show version ;show bogus')).json()[
        'ins_api']['outputs']['output']
    assert outs[0]['code'] == '200' and outs[1]['code'] == '400' and 'clierror' in outs[1]


def test_jsonrpc_batch(client):
    d = _nexus(client)
    req = [{'jsonrpc': '2.0', 'method': 'cli_ascii', 'params': {'cmd': 'show version', 'version': 1}, 'id': 1},
           {'jsonrpc': '2.0', 'method': 'cli', 'params': {'cmd': 'hostname NXRPC', 'version': 1}, 'id': 2},
           {'jsonrpc': '2.0', 'method': 'cli', 'params': {'cmd': 'show bogus', 'version': 1}, 'id': 3}]
    r = client.post(f'/ins/{d}', json=req, headers={'Content-Type': 'application/json-rpc'})
    res = r.json()
    assert 'NXOS: version' in res[0]['result']['msg']
    assert res[1] == {'jsonrpc': '2.0', 'result': None, 'id': 2}
    assert res[2]['error']['code'] == -32602
    assert 'hostname NXRPC' in _cli(client, d, 'show running-config')
