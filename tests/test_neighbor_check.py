"""LLDP/CDP の近隣テーブルによる配線チェック(engine/neighbor_check.py)のテスト"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from engine.neighbor_check import GoneTracker, annotate, classify_link, norm_port  # noqa: E402


def _n(dev, local, remote, proto='lldp'):
    return {'device': dev, 'local_if': local, 'remote_if': remote, 'proto': proto}


def test_norm_port_abbreviations():
    assert norm_port('GigabitEthernet1/0/1') == norm_port('Gi1/0/1') == 'gi1/0/1'
    assert norm_port('Te 1/1') == norm_port('TenGigabitEthernet1/1')


def test_ok_when_both_sides_agree():
    r = classify_link('A', 'B', [_n('B', 'Gi1/0/1', 'GigabitEthernet1/0/2')], [_n('A', 'Gi1/0/2', 'Gi1/0/1')])
    assert r['status'] == 'ok'


def test_one_side():
    r = classify_link('A', 'B', [_n('B', 'Gi1/0/1', 'Gi1/0/2')], [])
    assert r['status'] == 'one_side' and r['seen_by'] == ['A']


def test_port_mismatch():
    r = classify_link('A', 'B', [_n('B', 'Gi1/0/1', 'Gi1/0/3')], [_n('A', 'Gi1/0/2', 'Gi1/0/1')])
    assert r['status'] == 'port_mismatch'


def test_none_without_lldp_cdp():
    assert classify_link('A', 'B', [], [])['status'] == 'none'


def test_gone_after_two_misses_and_min_age():
    tr = GoneTracker(misses=2, min_age=20)
    links = [{'a': 'a', 'b': 'b', 'host_a': 'A', 'host_b': 'B'}]
    nb = {'a': [_n('B', 'Gi1', 'Gi2')], 'b': [_n('A', 'Gi2', 'Gi1')]}
    assert annotate(links, nb, tr, now=0) == []
    assert annotate([], {}, tr, now=5) == []           # 1回目の欠け
    assert annotate([], {}, tr, now=10) == []          # 2回目だが、最後に見えてから 20 秒たっていない
    gone = annotate([], {}, tr, now=30)
    assert len(gone) == 1 and gone[0]['host_a'] == 'A' and gone[0]['port_a'] == 'Gi1'
    assert annotate(links, nb, tr, now=40) == []       # また見えたら消える
