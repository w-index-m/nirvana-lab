"""
動いているエミュレーターで、経路の非対称チェックと OSPF NSSA を確かめる(15項目)

手順と期待する結果: docs/verification/path-symmetry-nssa.md

    NETLAB_AUTH_DISABLE=1 python -m uvicorn app:app --host 127.0.0.1 --port 8765
    python3 tools/verification/path_symmetry_nssa_live.py [--base http://127.0.0.1:8765] [t_fw t_nssa ...]

アドレスが重ならないよう、起動し直したエミュレーターで流す(機器 ID には実行ごとの印を付ける)。
アドレスは 10.240.0.0〜10.245.255.255 を使う(他の構成と重ならないこと)。
"""
import argparse
import json
import uuid
import re
import sys
import time
import urllib.parse
import urllib.request

BASE = 'http://127.0.0.1:8765'
SUF = '-' + uuid.uuid4().hex[:4]
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RESULTS = []


def req(method, path, body=None, params=None):
    url = BASE + path + ('?' + urllib.parse.urlencode(params) if params else '')
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method,
                               headers={'Content-Type': 'application/json'})
    with OPENER.open(r, timeout=60) as resp:
        raw = resp.read().decode()
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def dev(i, t, h):
    req('POST', '/api/device', {'id': i + SUF, 'type': t, 'hostname': h})


def link(a, ia, b, ib):
    req('POST', '/api/link', {'a': a + SUF, 'b': b + SUF, 'iface_a': ia, 'iface_b': ib})


def cli(d, *cmds):
    out = ''
    for c in cmds:
        out = req('POST', '/api/cli', {'device_id': d + SUF, 'command': c})['output']
    return out


def _n(x):
    """機器 ID から実行ごとの印を外す"""
    return x[:-len(SUF)] if isinstance(x, str) and x.endswith(SUF) else x


def ios_if(name, ip, mask):
    return ['interface ' + name, f'ip address {ip} {mask}', 'no shutdown', 'exit']


def sym(src, dst, **kw):
    return req('GET', '/api/path-symmetry', params={'src': src + SUF, 'dst': dst + SUF, **kw})


def wait(pred, t=40):
    end = time.time() + t
    while time.time() < end:
        try:
            if pred():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1)
    return False


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'\n    {detail}'), flush=True)


def paths(r, side):
    return [(' > '.join(_n(h) for h in t['hops']), t['result']) for t in r[side]]


M30, M24 = '255.255.255.252', '255.255.255.0'
G0, G1, G2 = 'GigabitEthernet0/0/0', 'GigabitEthernet0/0/1', 'GigabitEthernet0/0/2'


def t_fw():
    for d, t, h in (('va', 'cisco', 'V-A'), ('vr2', 'cisco', 'V-R2'), ('vfw', 'asa', 'V-FW'), ('vb', 'cisco', 'V-B')):
        dev(d, t, h)
    link('va', G0, 'vr2', G0)
    link('va', G1, 'vfw', 'GigabitEthernet0/1')
    link('vr2', G1, 'vb', G0)
    link('vfw', 'GigabitEthernet0/0', 'vb', G1)
    cli('va', 'configure terminal', *ios_if(G0, '10.240.12.1', M30), *ios_if(G1, '10.240.13.1', M30),
        *ios_if(G2, '10.240.1.1', M24), 'ip route 10.240.2.0 255.255.255.0 10.240.12.2', 'end')
    cli('vr2', 'configure terminal', *ios_if(G0, '10.240.12.2', M30), *ios_if(G1, '10.240.24.2', M30),
        'ip route 10.240.1.0 255.255.255.0 10.240.12.1', 'ip route 10.240.2.0 255.255.255.0 10.240.24.4', 'end')
    cli('vfw', 'enable', '', 'configure terminal',
              'interface GigabitEthernet0/1', 'nameif inside', 'security-level 100',
              'ip address 10.240.13.3 255.255.255.252', 'no shutdown', 'exit',
              'interface GigabitEthernet0/0', 'nameif outside', 'security-level 0',
              'ip address 10.240.34.3 255.255.255.252', 'no shutdown', 'exit',
              'route inside 10.240.1.0 255.255.255.0 10.240.13.1',
              'route outside 10.240.2.0 255.255.255.0 10.240.34.4', 'end')
    cli('vb', 'configure terminal', *ios_if(G0, '10.240.24.4', M30), *ios_if(G1, '10.240.34.4', M30),
        *ios_if(G2, '10.240.2.4', M24), 'ip route 10.240.1.0 255.255.255.0 10.240.34.3', 'end')
    r = None

    def ok():
        nonlocal r
        res = sym('va', 'vb')['results']
        r = res[0] if res else None
        return r and 'asymmetric' in r['issues']
    wait(ok, 20)
    check('FW が戻りだけに入る非対称を high で出す',
          r and r['severity'] == 'high' and [_n(x) for x in r['stateful_on_one_side']] == ['vfw']
          and paths(r, 'forward') == [('va > vr2 > vb', 'delivered')]
          and paths(r, 'reverse') == [('vb > vfw > va', 'delivered')],
          json.dumps(r and {k: r[k] for k in ('issues', 'severity', 'stateful_on_one_side')},
                     ensure_ascii=False) + str(r and (paths(r, 'forward'), paths(r, 'reverse'))))
    # 戻りを R2 経由に直すと消える
    cli('vb', 'configure terminal', 'no ip route 10.240.1.0 255.255.255.0 10.240.34.3',
        'ip route 10.240.1.0 255.255.255.0 10.240.24.2', 'end')
    check('戻りを R2 経由に直すと何も出ない', wait(lambda: sym('va', 'vb')['results'] == [], 20),
          json.dumps(sym('va', 'vb'), ensure_ascii=False)[:600])


def t_loop():
    for d, h in (('vl1', 'V-L1'), ('vl2', 'V-L2'), ('vl3', 'V-L3')):
        dev(d, 'cisco', h)
    link('vl1', G0, 'vl2', G0)
    link('vl2', G1, 'vl3', G0)
    cli('vl1', 'configure terminal', *ios_if(G0, '10.241.12.1', M30), *ios_if(G1, '10.241.1.1', M24),
        'ip route 10.241.3.0 255.255.255.0 10.241.12.2', 'end')
    cli('vl2', 'configure terminal', *ios_if(G0, '10.241.12.2', M30), *ios_if(G1, '10.241.23.2', M30),
        'ip route 10.241.3.0 255.255.255.0 10.241.12.1', 'ip route 10.241.1.0 255.255.255.0 10.241.12.1', 'end')
    cli('vl3', 'configure terminal', *ios_if(G0, '10.241.23.3', M30), *ios_if(G1, '10.241.3.1', M24),
        'ip route 10.241.1.0 255.255.255.0 10.241.23.2', 'end')
    r = None

    def ok():
        nonlocal r
        res = sym('vl1', 'vl3')['results']
        r = res[0] if res else None
        return r and 'loop' in r['issues']
    wait(ok, 20)
    check('ループ(L1 > L2 > L1)を出す',
          r and r['severity'] == 'high' and ('vl1 > vl2 > vl1', 'loop') in paths(r, 'forward'),
          str(r and (r['issues'], paths(r, 'forward'), paths(r, 'reverse'))))


def t_null0():
    for d, h in (('vk1', 'V-K1'), ('vk2', 'V-K2')):
        dev(d, 'cisco', h)
    link('vk1', G0, 'vk2', G0)
    cli('vk1', 'configure terminal', *ios_if(G0, '10.242.12.1', M30), *ios_if(G1, '10.242.1.1', M24),
        'ip route 10.242.2.0 255.255.255.0 10.242.12.2', 'end')
    cli('vk2', 'configure terminal', *ios_if(G0, '10.242.12.2', M30), *ios_if(G1, '10.242.2.1', M24),
        'ip route 10.242.1.0 255.255.255.0 10.242.12.1', 'ip route 10.242.1.0 255.255.255.128 Null0', 'end')
    r = None

    def ok():
        nonlocal r
        res = sym('vk1', 'vk2')['results']
        r = res[0] if res else None
        return r and 'blackhole' in r['issues']
    wait(ok, 20)
    check('Null0 に捨てられる戻りをブラックホールとして出す',
          r and r['severity'] == 'high' and r['reverse'][0]['result'] == 'blackhole'
          and 'Null0' in r['reverse'][0]['reason'] and r['forward'][0]['result'] == 'delivered',
          str(r and (r['issues'], r['forward'], r['reverse'])))


def t_ecmp():
    for d, h in (('ve1', 'V-E1'), ('ve2', 'V-E2'), ('ve3', 'V-E3'), ('ve4', 'V-E4')):
        dev(d, 'cisco', h)
    link('ve1', G0, 've2', G0)
    link('ve1', G1, 've3', G0)
    link('ve2', G1, 've4', G0)
    link('ve3', G1, 've4', G1)
    cli('ve1', 'configure terminal', *ios_if(G0, '10.243.12.1', M30), *ios_if(G1, '10.243.13.1', M30),
        *ios_if(G2, '10.243.1.1', M24),
        'ip route 10.243.4.0 255.255.255.0 10.243.12.2', 'ip route 10.243.4.0 255.255.255.0 10.243.13.3', 'end')
    for d, a, b in (('ve2', '10.243.12.2', '10.243.24.2'), ('ve3', '10.243.13.3', '10.243.34.3')):
        nh_back = '10.243.12.1' if d == 've2' else '10.243.13.1'
        nh_fwd = '10.243.24.4' if d == 've2' else '10.243.34.4'
        cli(d, 'configure terminal', *ios_if(G0, a, M30), *ios_if(G1, b, M30),
            f'ip route 10.243.1.0 255.255.255.0 {nh_back}', f'ip route 10.243.4.0 255.255.255.0 {nh_fwd}', 'end')
    cli('ve4', 'configure terminal', *ios_if(G0, '10.243.24.4', M30), *ios_if(G1, '10.243.34.4', M30),
        *ios_if(G2, '10.243.4.1', M24), 'ip route 10.243.1.0 255.255.255.0 10.243.24.2', 'end')
    r = None

    def ok():
        nonlocal r
        res = sym('ve1', 've4')['results']
        r = res[0] if res else None
        return r and 'ecmp' in r['issues']
    wait(ok, 20)
    check('ECMP の分岐(E1 で2本)を両方辿り、FW が無いので info',
          r and [_n(x) for x in r['ecmp_at']] == ['ve1'] and r['severity'] == 'info'
          and sorted(paths(r, 'forward')) == [('ve1 > ve2 > ve4', 'delivered'), ('ve1 > ve3 > ve4', 'delivered')],
          str(r and (r['issues'], r['severity'], r['ecmp_at'], paths(r, 'forward'))) + '\n' + cli('ve1', 'show ip route'))


def t_symmetric_ospf():
    for d, h in (('vs1', 'V-S1'), ('vs2', 'V-S2'), ('vs3', 'V-S3')):
        dev(d, 'cisco', h)
    link('vs1', G0, 'vs2', G0)
    link('vs2', G1, 'vs3', G0)
    cli('vs1', 'configure terminal', *ios_if(G0, '10.244.12.1', M30), *ios_if(G1, '10.244.1.1', M24),
        'router ospf 1', 'network 10.244.0.0 0.0.255.255 area 0', 'end')
    cli('vs2', 'configure terminal', *ios_if(G0, '10.244.12.2', M30), *ios_if(G1, '10.244.23.2', M30),
        'router ospf 1', 'network 10.244.0.0 0.0.255.255 area 0', 'end')
    cli('vs3', 'configure terminal', *ios_if(G0, '10.244.23.3', M30), *ios_if(G1, '10.244.3.1', M24),
        'router ospf 1', 'network 10.244.0.0 0.0.255.255 area 0', 'end')
    wait(lambda: '10.244.1.0/24' in cli('vs3', 'show ip route') and '10.244.3.0/24' in cli('vs1', 'show ip route'), 45)
    rep = sym('vs1', 'vs3', include_ok='true')
    r = rep['results'][0] if rep['results'] else None
    check('OSPF の対称な経路は問題なし(ok)',
          r and r['severity'] == 'ok' and paths(r, 'forward') == [('vs1 > vs2 > vs3', 'delivered')]
          and paths(r, 'reverse') == [('vs3 > vs2 > vs1', 'delivered')],
          str(r and (r['issues'], paths(r, 'forward'), paths(r, 'reverse'))))


def t_nssa():
    for d, h in (('vn1', 'V-N1'), ('vn2', 'V-N2'), ('vn3', 'V-N3')):
        dev(d, 'cisco', h)
    link('vn1', G0, 'vn2', G0)
    link('vn2', G1, 'vn3', G0)
    cli('vn1', 'configure terminal', *ios_if(G0, '10.245.12.1', M30), *ios_if(G1, '10.245.1.1', M24),
        'router ospf 1', 'network 10.245.12.0 0.0.0.3 area 0', 'network 10.245.1.0 0.0.0.255 area 0', 'end')
    cli('vn2', 'configure terminal', *ios_if(G0, '10.245.12.2', M30), *ios_if(G1, '10.245.23.1', M30),
        'router ospf 1', 'network 10.245.12.0 0.0.0.3 area 0', 'network 10.245.23.0 0.0.0.3 area 5',
        'area 5 nssa', 'end')
    cli('vn3', 'configure terminal', *ios_if(G0, '10.245.23.2', M30), *ios_if(G1, '10.245.3.1', M24),
        'ip route 198.51.100.0 255.255.255.0 Null0',
        'router ospf 1', 'network 10.245.23.0 0.0.0.3 area 5', 'network 10.245.3.0 0.0.0.255 area 5',
        'area 5 nssa', 'redistribute static subnets', 'end')
    ext = '198.51.100.0/24'
    wait(lambda: ext in cli('vn1', 'show ip route') and '10.245.1.0/24' in cli('vn3', 'show ip route'), 60)
    o1, o2, o3 = (cli(d, 'show ip route') for d in ('vn1', 'vn2', 'vn3'))
    check('NSSA の中(ABR)では N2', re.search(r'^O N2\s+198\.51\.100\.0/24', o2, re.M), o2)
    check('ABR を越えた area 0 では E2(Type-7→Type-5)', re.search(r'^O E2\s+198\.51\.100\.0/24', o1, re.M), o1)
    check('ふつうの NSSA には O IA が届く', re.search(r'^O IA\s+10\.245\.1\.0/24', o3, re.M) and '0.0.0.0/0' not in o3, o3)
    so = cli('vn2', 'show ip ospf')
    check('show ip ospf に ABR・NSSA・変換が出る',
          'area border router' in so and 'NSSA' in so and 'translation' in so, so)
    cli('vn2', 'configure terminal', 'router ospf 1', 'area 5 nssa no-summary', 'end')
    wait(lambda: '10.245.1.0/24' not in cli('vn3', 'show ip route'), 30)
    o3 = cli('vn3', 'show ip route')
    check('no-summary で O IA が消え、既定経路だけになる',
          '10.245.1.0/24' not in o3 and '10.245.12.0/30' not in o3
          and re.search(r'^O IA\*?\s+0\.0\.0\.0/0', o3, re.M), o3)
    check('no-summary でも外部経路の変換は続く(area 0 で E2)',
          re.search(r'^O E2\s+198\.51\.100\.0/24', cli('vn1', 'show ip route'), re.M))
    check('no-summary 中、NSSA から area 0 へ既定経路で届く(非対称チェックで行き帰り)',
          sym('vn3', 'vn1')['results'] == [], json.dumps(sym('vn3', 'vn1'), ensure_ascii=False)[:800])
    cli('vn2', 'configure terminal', 'router ospf 1', 'area 5 nssa', 'end')
    check('no-summary を外すと O IA が戻る',
          wait(lambda: re.search(r'^O IA\s+10\.245\.1\.0/24', cli('vn3', 'show ip route'), re.M), 30),
          cli('vn3', 'show ip route'))


def t_all_pairs():
    t = time.time()
    rep = req('GET', '/api/path-symmetry')
    check(f"全機器の総当たりが返る({rep['summary']['pairs']} 組、{time.time() - t:.1f} 秒)",
          rep['summary']['pairs'] > 0, json.dumps(rep['summary']))
    print('  summary:', rep['summary'])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument('--base', default=BASE, help='エミュレーターの URL')
    ap.add_argument('only', nargs='*', help='流す試験だけ(例: t_fw t_nssa)')
    args = ap.parse_args()
    BASE = args.base
    only = args.only
    for fn in (t_fw, t_loop, t_null0, t_ecmp, t_symmetric_ospf, t_nssa, t_all_pairs):
        if only and fn.__name__ not in only:
            continue
        print('==', fn.__name__, flush=True)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            check(fn.__name__ + ' (例外)', False, repr(e))
    print(f"\n{sum(ok for _, ok, _ in RESULTS)}/{len(RESULTS)} PASS")
    sys.exit(0 if all(ok for _, ok, _ in RESULTS) else 1)
