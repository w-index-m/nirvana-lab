"""cyber view の ROUTER LINKS で、LLDP/CDP の配線チェックの4画面を撮る。

動いているエミュレーター(NETLAB_AUTH_DISABLE=1)に、機器5台・リンク6本の疑似の構成を作り、
正常 → 片側だけ → ポートの食い違い → 近隣から消えた、の順に疑似の近隣テーブルを書き換えて撮る。

    NETLAB_AUTH_DISABLE=1 python -m uvicorn app:app --host 127.0.0.1 --port 8765 &
    pip install playwright   # ブラウザは入っている Chrome を使う(channel="chrome")
    python tools/verification/neighbor_check_screens.py --out docs/images/neighbor-check

GitHub Actions では .github/workflows/cyber-view-screenshots.yml が回す。
"""
import argparse
import json
import os
import time
import urllib.request

from playwright.sync_api import sync_playwright

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def req(base, method, path, body=None):
    r = urllib.request.Request(base + path, method=method,
                               data=json.dumps(body).encode() if body is not None else None,
                               headers={'Content-Type': 'application/json'})
    return json.loads(OPENER.open(r, timeout=60).read() or b'{}')


# ルータ(L3)だけにする。L2 スイッチで三角形を作ると STP 無しで L2 ループになり、ループの警告が画面を覆う
DEVICES = [('core1', 'cisco', 'Core-R1'), ('core2', 'cisco', 'Core-R2'),
           ('dist1', 'cisco', 'Dist-R1'), ('fw1', 'fortigate', 'FW1'), ('edge1', 'cisco', 'Edge-R1')]
LINKS = [('core1', 'GigabitEthernet0/0/1', 'core2', 'GigabitEthernet0/0/1'),
         ('core1', 'GigabitEthernet0/0/2', 'dist1', 'GigabitEthernet0/0/2'),
         ('core2', 'GigabitEthernet0/0/2', 'dist1', 'GigabitEthernet0/0/3'),
         ('dist1', 'GigabitEthernet0/0/1', 'fw1', 'port1'),
         ('core2', 'GigabitEthernet0/0/3', 'edge1', 'GigabitEthernet0/0/0'),
         ('core1', 'GigabitEthernet0/0/3', 'edge1', 'GigabitEthernet0/0/1')]


def statuses(base):
    d = req(base, 'GET', '/api/traffic/links?window=60')
    return {f"{x['host_a']}-{x['host_b']}": x['nbr']['status'] for x in d['links']}, d['nbr_gone']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='http://127.0.0.1:8765')
    ap.add_argument('--out', default='docs/images/neighbor-check')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for i, t, h in DEVICES:
        req(a.base, 'POST', '/api/device', {'id': i, 'type': t, 'hostname': h})
    for x, ix, y, iy in LINKS:
        req(a.base, 'POST', '/api/link', {'a': x, 'b': y, 'iface_a': ix, 'iface_b': iy})

    with sync_playwright() as pw:
        br = pw.chromium.launch(channel=os.environ.get('PW_CHANNEL', 'chrome'))
        page = br.new_page(viewport={'width': 1600, 'height': 1000})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))

        def shot(name):
            page.goto(a.base + '/cyber-view', wait_until='domcontentloaded')
            page.wait_for_timeout(2500)
            page.click('#mLink')
            page.wait_for_timeout(5000)
            page.screenshot(path=os.path.join(a.out, name), type='jpeg', quality=80)   # PNG だと1枚1.5MB
            print(name, statuses(a.base))

        shot('1-normal.jpg')
        req(a.base, 'POST', '/api/topology/neighbors/simulate', {'device': 'fw1', 'peer': 'dist1', 'action': 'remove'})
        shot('2-one-side.jpg')
        req(a.base, 'POST', '/api/topology/neighbors/simulate',
            {'device': 'core2', 'peer': 'dist1', 'action': 'port', 'port': 'GigabitEthernet0/0/9'})
        shot('3-port-mismatch.jpg')
        req(a.base, 'DELETE', '/api/link', {'a': 'core1', 'b': 'edge1'})
        statuses(a.base)
        time.sleep(22)      # 「消えた」は2回続けて見えず、最後に見えてから20秒以上たった時だけ出る
        statuses(a.base)
        shot('4-gone.jpg')
        br.close()
    if errors:
        print('page errors:', errors[:5])
        raise SystemExit(1)


if __name__ == '__main__':
    main()
