"""自律ラボの課題を作る途中で見つけた OSPF の再現度の不具合(docs/autolab.md の表)。

課題ごとに「障害を入れると壊れる → 正解で直る」を本物のエミュレータで確かめる(tools/autolab の golden 実行)。
あわせて show / running-config の出力も見る。
"""
import os
import re
import sys
import time
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.autolab import scenarios as S  # noqa: E402
from tools.autolab.agent import golden_agent  # noqa: E402
from tools.autolab.lab import TestClientTransport  # noqa: E402
from tools.autolab.orchestrator import run_one  # noqa: E402


@pytest.fixture(scope='module')
def client():
    os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
    from fastapi.testclient import TestClient
    import app as A
    c = TestClient(A.app)
    # 起動時に saved_config.json(前のテストが書いたもの)を読み込ませない。読むと前のテストの装置が戻り、
    # その装置が 203.0.113.1:22 などを握ったままになって、後のテストの SSH リスナーが起動できなかった
    saved, A.SAVED_CONFIG_PATH = A.SAVED_CONFIG_PATH, A.SAVED_CONFIG_PATH.with_name('no-such-saved-config.json')
    try:
        c.__enter__()
    finally:
        A.SAVED_CONFIG_PATH = saved
    yield c
    # __exit__ はしない: アプリの終了処理が共有の裏の処理(SSH・フロー等)を止め、後のテストが落ちる


@pytest.mark.parametrize('sid', [i for i in S.all_ids() if i != 'ospf-area-mismatch'])   # エリアは test_autolab で見る
def test_fault_breaks_and_golden_fix_recovers(client, sid, tmp_path):
    sc = S.load(sid)
    r = run_one(sc, TestClientTransport(client), golden_agent(sc), str(tmp_path), settle=4, verify_timeout=40,
                log=lambda *a: None)
    assert r['gates']['fault_reproduced'], r['gates']
    assert r['gates']['golden_changes_config'], '正解の変更が running-config に出ない'
    assert r['status'] == 'SOLVED_GOLDEN', (r['status'], r['reason'], r['verify'])


def _pair(client, cfg_a, cfg_b):
    p = 'ff' + uuid.uuid4().hex[:5]
    a, b = p + 'a', p + 'b'
    for d in (a, b):
        client.post('/api/device', json={'id': d, 'type': 'cisco', 'hostname': d.upper()})
    client.post('/api/link', json={'a': a, 'b': b, 'iface_a': 'GigabitEthernet0/0/0', 'iface_b': 'GigabitEthernet0/0/0'})
    for d, ip, extra in ((a, '10.231.0.1', cfg_a), (b, '10.231.0.2', cfg_b)):
        for x in (['configure terminal', 'interface GigabitEthernet0/0/0', f'ip address {ip} 255.255.255.252',
                   'no shutdown'] + extra.get('if', []) + ['exit', 'router ospf 1', f'router-id {ip}',
                                                            'network 10.231.0.0 0.0.0.3 area 0'] + extra.get('router', []) + ['end']):
            client.post('/api/cli', json={'device_id': d, 'command': x})
    return a, b


def _cli(client, d, cmd):
    return client.post('/api/cli', json={'device_id': d, 'command': cmd}).json().get('output', '')


def _full(client, d):
    return 'Full' in _cli(client, d, 'show ip ospf neighbor')


def _wait(fn, t=10):
    end = time.time() + t
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.5)
    return fn()


def test_auth_on_one_side_only_blocks_both_sides_and_logs(client):
    a, b = _pair(client, {'if': ['ip ospf authentication message-digest', 'ip ospf message-digest-key 1 md5 K1']}, {})
    time.sleep(4)
    assert not _full(client, a) and not _full(client, b)          # 以前は認証の無い側だけ Full になった
    assert _wait(lambda: 'mismatched Authentication type' in _cli(client, b, 'show logging'))


def test_passive_and_timers_show_in_running_config_and_ospf_interface(client):
    a, b = _pair(client, {'if': ['ip ospf hello-interval 3', 'ip ospf dead-interval 12']},
                 {'router': ['passive-interface GigabitEthernet0/0/0']})
    rc_a, rc_b = _cli(client, a, 'show running-config'), _cli(client, b, 'show running-config')
    assert ' ip ospf hello-interval 3' in rc_a and ' ip ospf dead-interval 12' in rc_a
    assert ' router-id 10.231.0.2' in rc_b and ' passive-interface GigabitEthernet0/0/0' in rc_b
    oi = _cli(client, a, 'show ip ospf interface GigabitEthernet0/0/0')
    assert 'Hello 3, Dead 12' in oi and 'GigabitEthernet0/0/1' not in oi       # 指定した IF だけ
    assert 'No Hellos (Passive interface)' in _cli(client, b, 'show ip ospf interface')
    time.sleep(3)
    assert not _full(client, a)
    for x in ('configure terminal', 'router ospf 1', 'no passive-interface GigabitEthernet0/0/0', 'end'):
        _cli(client, b, x)
    time.sleep(2)
    assert not _full(client, a)                                    # Hello の食い違いがまだある
    for x in ('configure terminal', 'interface GigabitEthernet0/0/0', 'no ip ospf hello-interval',
              'no ip ospf dead-interval', 'end'):
        _cli(client, a, x)
    assert _wait(lambda: _full(client, a) and _full(client, b), 15)


def test_no_network_drops_adjacency_now_and_neighbor_count_per_interface(client):
    a, b = _pair(client, {}, {})
    assert _wait(lambda: _full(client, a), 10)
    oi = _cli(client, a, 'show ip ospf interface GigabitEthernet0/0/0')
    assert re.search(r'Neighbor Count is 1, Adjacent neighbor count is 1', oi)
    assert _cli(client, a, 'configure terminal') is not None
    _cli(client, a, 'router ospf 1')
    assert 'Network not found' in _cli(client, a, 'no network 10.231.0.0 0.0.0.3 area 5')
    _cli(client, a, 'no network 10.231.0.0 0.0.0.3 area 0')
    _cli(client, a, 'end')
    assert not _full(client, a) and not _full(client, b)           # Dead を待たずに落ちる
    assert 'network 10.231.0.0' not in _cli(client, a, 'show running-config')
