"""経路計算や設定反映のコールバックで起きた例外が、黙って捨てられずにログへ残ることの確認。"""
import logging

from engine.protocols import OspfEngine


def test_ospf_recalc_failure_is_logged_and_others_continue(caplog):
    e = OspfEngine()
    e.nodes = {'R1': {'enabled': True}, 'R2': {'enabled': True}}
    done = []

    def recalc(dev):
        if dev == 'R1':
            raise RuntimeError('boom')
        done.append(dev)

    e._recalc_routes = recalc
    with caplog.at_level(logging.ERROR, logger='engine.protocols'):
        e._recalc_all()
    assert done == ['R2']
    assert any('R1' in r.getMessage() and r.exc_info for r in caplog.records)


def test_ospf_flood_failure_is_logged(caplog):
    e = OspfEngine()
    e.nodes = {'R1': {'enabled': True, 'area_id': '0'}}
    e.area_networks = {}

    def flood(area):
        raise RuntimeError('flood boom')

    e._flood_lsdb_area = flood
    with caplog.at_level(logging.ERROR, logger='engine.protocols'):
        e._refresh_lsa('R1')
    assert any('area 0' in r.getMessage() and r.exc_info for r in caplog.records)
