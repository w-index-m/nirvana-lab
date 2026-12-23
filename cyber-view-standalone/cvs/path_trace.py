"""
途中の経路の遅延(TCP の traceroute)— /cyber-view の EDGE の「途中の経路」

エッジ監視の宛先まで、1段ずつ何回か測り、「ここから先がずっと遅い」段を見つける。

- Linux(管理者権限あり): Web と同じ TCP のポート(443 など)で送る。ファイアウォールを通りやすい
- Linux(管理者権限なし): UDP で送る。途中の段は見えるが、宛先まで届かないことが多い
- Windows: OS の ICMP の機能(IcmpSendEcho)で送る。管理者権限は要らない

読み方の注意(画面と説明書にも書く):
- 返事をしない段(*)は故障とは限らない。返事をしない設定の機器やファイアウォールは多い
- ある段だけ遅くて次の段が速いのは、その機器が返事を後回しにしているだけ。だから「その段から先の最小値」が
  どこで上がるかを見る(analyze)
- 見えるのは行きの経路の段だけ。時間には帰り道も含まれ、帰りの経路は別かもしれない

ラボ版・スタンドアロン版で共通のファイル。標準ライブラリだけで動く。
"""

import errno
import os
import select
import socket
import statistics
import struct
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

MAX_HOPS = 30
ROUNDS = 5
TIMEOUT = 0.9            # SYN の再送(1秒)より短くする。再送の返事を取り違えないため
QUIET_STOP = 8           # 返事の無い段がこれだけ続いたら、その先は調べない
STEP_MS = 20             # 「ここで遅くなる」と示す最小の増え方
WORSE_TIMES, WORSE_MS = 3, 50     # 普段のその区間の3倍以上、かつ 50ms 以上増えたら「注」
HOLD = 2

_IP_RECVERR = 11
_MSG_ERRQUEUE = 0x2000


class TraceError(Exception):
    pass


# ── 送り方ごとの1回ぶん: ttls をまとめて送り、{ttl: (相手, ms, 着いたか)} を返す ──
def _round_tcp(addr, port, ttls, timeout):
    out, socks, by_port = {}, {}, {}
    icmp = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
    try:
        icmp.setblocking(False)
        for ttl in ttls:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setblocking(False)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, ttl)
            s.bind(('', 0))
            by_port[s.getsockname()[1]] = ttl
            socks[s] = (ttl, time.perf_counter())
            e = s.connect_ex((addr, port))
            if e == 0:                                   # 同じ機械の中など、すぐつながった
                out[ttl] = (addr, 0.0, True)
            elif e not in (errno.EINPROGRESS, errno.EWOULDBLOCK):
                raise TraceError(f'送れません({os.strerror(e)})')
        sent = {ttl: t for ttl, t in socks.values()}
        end = time.perf_counter() + timeout
        wait = {s for s, (ttl, _t) in socks.items() if ttl not in out}
        while wait and time.perf_counter() < end:
            rd, wr, ex = select.select([icmp], list(wait), list(wait), max(0, end - time.perf_counter()))
            now = time.perf_counter()
            if rd:                                       # 先に ICMP を読む(どの段の返事かはこちらにしか無い)
                while True:
                    try:
                        data, (src, _p) = icmp.recvfrom(2048)
                    except (BlockingIOError, InterruptedError):
                        break
                    hit = _quoted_tcp(data, addr, port)
                    ttl = by_port.get(hit)
                    if ttl and ttl not in out:
                        out[ttl] = (src, (now - sent[ttl]) * 1000, src == addr)
            for s in set(wr) | set(ex):
                ttl, t0 = socks[s]
                e = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if e in (0, errno.ECONNREFUSED) and ttl not in out:      # つながった・断られた = 宛先まで着いた
                    out[ttl] = (addr, (now - t0) * 1000, True)
                wait.discard(s)
            wait = {s for s in wait if socks[s][0] not in out}
            if not wait:
                break
            if not rd and not wr and not ex:
                break
        # connect が先に失敗で返り、ICMP がまだ届いていない段を少しだけ待つ
        last = time.perf_counter() + 0.05
        while len(out) < len(ttls) and time.perf_counter() < last:
            if not select.select([icmp], [], [], max(0, last - time.perf_counter()))[0]:
                break
            now = time.perf_counter()
            data, (src, _p) = icmp.recvfrom(2048)
            ttl = by_port.get(_quoted_tcp(data, addr, port))
            if ttl and ttl not in out:
                out[ttl] = (src, (now - sent[ttl]) * 1000, src == addr)
    finally:
        icmp.close()
        for s in socks:
            s.close()
    return out


def _quoted_tcp(data, addr, port):
    """ICMP(時間切れ・到達不可)に引用された、自分の TCP の送信元ポート。自分のでなければ None"""
    ihl = (data[0] & 15) * 4
    if len(data) < ihl + 8 + 28 or data[ihl] not in (3, 11):
        return None
    q = data[ihl + 8:]
    qh = (q[0] & 15) * 4
    if q[9] != socket.IPPROTO_TCP or q[16:20] != socket.inet_aton(addr) or len(q) < qh + 4:
        return None
    sport, dport = struct.unpack('!HH', q[qh:qh + 4])
    return sport if dport == port else None


def _round_udp(addr, port, ttls, timeout):
    """権限の要らない方法(Linux)。UDP のエラーの控えから、時間切れを返した相手を読む"""
    out, socks = {}, {}
    try:
        for ttl in ttls:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setblocking(False)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, ttl)
            s.setsockopt(socket.IPPROTO_IP, _IP_RECVERR, 1)
            socks[s] = (ttl, time.perf_counter())
            s.sendto(b'nirvana-path', (addr, 33434 + ttl))
        end = time.perf_counter() + timeout
        poll = select.poll()
        fds = {}
        for s in socks:
            poll.register(s, select.POLLERR)
            fds[s.fileno()] = s
        while fds and time.perf_counter() < end:
            for fd, _ev in poll.poll(max(0, (end - time.perf_counter()) * 1000)):
                now, s = time.perf_counter(), fds.pop(fd, None)
                poll.unregister(fd)
                if s is None:
                    continue
                try:
                    _d, anc, _f, _a = s.recvmsg(512, 512, _MSG_ERRQUEUE)
                except OSError:
                    continue
                for lv, ty, cd in anc:
                    if lv == socket.IPPROTO_IP and ty == _IP_RECVERR and len(cd) >= 24:
                        kind, code, src = cd[5], cd[6], socket.inet_ntoa(cd[20:24])
                        ttl, t0 = socks[s]
                        if cd[4] == 2 and kind in (3, 11):          # 2 = ICMP から
                            out[ttl] = (src, (now - t0) * 1000, src == addr or (kind == 3 and code == 3))
    finally:
        for s in socks:
            s.close()
    return out


def _round_windows(addr, _port, ttls, timeout):
    """Windows の IcmpSendEcho(管理者権限は不要)"""
    import ctypes
    from ctypes import wintypes as W

    class Opt(ctypes.Structure):
        _fields_ = [('Ttl', ctypes.c_ubyte), ('Tos', ctypes.c_ubyte), ('Flags', ctypes.c_ubyte),
                    ('OptionsSize', ctypes.c_ubyte), ('OptionsData', ctypes.c_void_p)]

    class Reply(ctypes.Structure):
        _fields_ = [('Address', ctypes.c_uint32), ('Status', ctypes.c_uint32), ('RoundTripTime', ctypes.c_uint32),
                    ('DataSize', ctypes.c_ushort), ('Reserved', ctypes.c_ushort), ('Data', ctypes.c_void_p), ('Options', Opt)]
    dll = ctypes.WinDLL('iphlpapi', use_last_error=True)
    dll.IcmpCreateFile.restype = W.HANDLE
    dll.IcmpCloseHandle.argtypes = [W.HANDLE]
    dll.IcmpSendEcho.argtypes = [W.HANDLE, ctypes.c_uint32, ctypes.c_void_p, W.WORD, ctypes.POINTER(Opt), ctypes.c_void_p, W.DWORD, W.DWORD]
    dll.IcmpSendEcho.restype = W.DWORD
    dst = struct.unpack('<I', socket.inet_aton(addr))[0]

    def one(ttl):
        h = dll.IcmpCreateFile()
        if h in (None, W.HANDLE(-1).value):
            raise TraceError('Windows の ICMP の機能を開けません')
        try:
            data, opt = b'nirvana-path', Opt(ttl, 0, 0, 0, None)
            buf = ctypes.create_string_buffer(ctypes.sizeof(Reply) + len(data) + 64)
            t0 = time.perf_counter()
            n = dll.IcmpSendEcho(h, dst, data, len(data), ctypes.byref(opt), buf, len(buf), int(timeout * 1000))
            ms = (time.perf_counter() - t0) * 1000
            if not n:
                return ttl, None
            r = Reply.from_buffer(buf)
            if r.Status not in (0, 11013, 11002, 11003, 11004, 11005):       # 応答 / 時間切れ(TTL)/ 到達不可
                return ttl, None
            src = socket.inet_ntoa(struct.pack('<I', r.Address))
            return ttl, (src, ms, r.Status == 0 or src == addr)
        finally:
            dll.IcmpCloseHandle(h)
    with ThreadPoolExecutor(max_workers=len(ttls)) as ex:
        return {t: v for t, v in ex.map(one, ttls) if v}


def pick_method():
    """この環境で使える測り方 (名前, 関数)。使えなければ TraceError"""
    if sys.platform == 'win32':
        return 'icmp', _round_windows
    try:
        socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP).close()
        return 'tcp', _round_tcp
    except OSError:
        pass
    if sys.platform.startswith('linux'):
        return 'udp', _round_udp
    raise TraceError('この OS では測れません(Linux か Windows)')


def analyze(hops):
    """段ごとの中央値から、どの区間で遅くなっているかを出す。
    floor[k] = その段から先(k 以降)の中央値の最小。返事を後回しにする機器だけが遅いとき、その先は速いので floor は上がらない"""
    known = [h for h in hops if h['ms'] is not None]
    floor, low = {}, None
    for h in reversed(known):
        low = h['ms'] if low is None else min(low, h['ms'])
        floor[h['ttl']] = low
    prev, prev_ttl = 0.0, 0
    for h in hops:
        h['floor'] = round(floor[h['ttl']], 1) if h['ttl'] in floor else None
        h['step'], h['from_ttl'] = None, None          # from_ttl = 前に返事のあった段(0 はこの場所)
        if h['floor'] is not None:
            h['step'], h['from_ttl'] = round(floor[h['ttl']] - prev, 1), prev_ttl
            prev, prev_ttl = floor[h['ttl']], h['ttl']
    slow = max((h for h in hops if h['step'] is not None), key=lambda h: h['step'], default=None)
    total = known[-1]['ms'] if known else None
    return {'slow_ttl': slow['ttl'] if slow and slow['step'] >= STEP_MS and slow['step'] >= 0.3 * prev else None, 'total_ms': total}


def trace(addr, port, rounds=ROUNDS, max_hops=MAX_HOPS, timeout=TIMEOUT, method=None):
    """addr(IPv4)まで測る。{'method','reached','hops':[{ttl,ips,sent,got,ms,best,floor,step}],'slow_ttl','total_ms'}"""
    name, fn = method or pick_method()
    seen = {}            # ttl -> [(相手, ms)]
    sent, last = {}, None

    def go(ttls):
        nonlocal last
        got = fn(addr, port, ttls, timeout)
        for t in ttls:
            sent[t] = sent.get(t, 0) + 1
        for t, (src, ms, arrived) in got.items():
            seen.setdefault(t, []).append((src, ms))
            if arrived:
                last = t if last is None else min(last, t)
    ttl = 1
    while ttl <= max_hops and last is None:           # 1周目: 6段ずつ、着くまで
        go(list(range(ttl, min(ttl + 6, max_hops + 1))))
        ttl += 6
        if last is None and ttl - 1 - max(seen, default=0) >= QUIET_STOP:
            break
    top = last or max(seen, default=0)
    for _r in range(rounds - 1):
        if not top:
            break
        go(list(range(1, top + 1)))
        top = min(top, last or top)                   # 経路が揺れて、もっと手前で着いたとき
    hops = []
    for t in range(1, (last or max(seen, default=0)) + 1):
        v = seen.get(t, [])
        ips = sorted({s for s, _m in v}, key=lambda i: -sum(1 for s, _m in v if s == i))
        hops.append({'ttl': t, 'ips': ips[:4], 'sent': sent.get(t, 0), 'got': len(v),
                     'ms': round(statistics.median(m for _s, m in v), 1) if v else None,
                     'best': round(min(m for _s, m in v), 1) if v else None})
    return {'method': name, 'addr': addr, 'port': port, 'reached': last is not None, 'hops': hops, **analyze(hops)}


_names = {}


def reverse_name(ip, timeout=2.0):
    """IP の逆引き(プロバイダ名の手がかり)。引けなければ空。待ちすぎないよう別スレッドで"""
    if ip in _names:
        return _names[ip]
    box = []
    th = threading.Thread(target=lambda: box.append(_ptr(ip)), daemon=True)
    th.start()
    th.join(timeout)
    if len(_names) > 5000:
        _names.clear()
    _names[ip] = box[0] if box else ''
    return _names[ip]


def _ptr(ip):
    try:
        return socket.gethostbyaddr(ip)[0][:80]
    except (OSError, UnicodeError):
        return ''


class PathWatch:
    """エッジ監視の宛先までの経路を、ときどき測って持っておく"""

    def __init__(self, targets, resolve, fire=None, interval=300.0, tracer=trace):
        self.targets, self.resolve = targets, resolve      # targets() -> [{'key','name','host','port'}] / resolve(host, port) -> [IP]
        self.fire = fire
        self.interval, self.tracer = max(60.0, float(interval)), tracer
        self.state = {}
        self.last_run = 0.0
        self.busy = False
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread = None

    def add(self, t, r, now=None):
        now = time.time() if now is None else now
        out = None
        with self._lock:
            s = self.state.setdefault(t['key'], {'steps': {}, 'worse': 0, 'warned': False})
            s['last'], s['t'], worst = r, now, None
            for h in r.get('hops', []):
                if h['step'] is None or not h['ips']:
                    continue
                old = s['steps'].setdefault(h['ips'][0], deque(maxlen=48))
                if len(old) >= 6:
                    u = statistics.median(old)
                    h['usual_step'] = round(u, 1)
                    if h['step'] >= max(u, 1) * WORSE_TIMES and h['step'] >= u + WORSE_MS and (worst is None or h['step'] > worst['step']):
                        worst = h
                old.append(h['step'])
            if len(s['steps']) > 200:                      # 経路がよく変わる宛先で、際限なく増やさない
                s['steps'] = dict(list(s['steps'].items())[-100:])
            s['worse'] = s['worse'] + 1 if worst else 0
            s['worst'] = worst['ttl'] if worst else None
            if worst and s['worse'] >= HOLD and not s['warned']:
                s['warned'] = True
                out = (f"{t['name']}: {worst['ttl']}段目({worst['ips'][0]})から先が +{worst['step']:.0f}ms"
                       f"(普段は +{worst['usual_step']:.0f}ms)")
            elif not worst:
                s['warned'] = False
        if out and self.fire:
            self.fire('path_slow', t['key'], t['name'], out, now)

    def run_once(self):
        self.busy, self.last_run = True, time.time()
        try:
            ts = self.targets()
            with self._lock:
                self.state = {k: v for k, v in self.state.items() if k in {t['key'] for t in ts}}
            done = {}
            for t in ts:                                   # 1つずつ(まとめて送ると、測ること自体が遅延を作る)
                if self._stop.is_set():
                    return
                try:
                    addr = next((a for a in self.resolve(t['host'], t['port']) if ':' not in a), None)
                    if not addr:
                        raise TraceError('IPv4 のアドレスがありません')
                    if (addr, t['port']) not in done:
                        r = self.tracer(addr, t['port'])
                        for h in r['hops']:
                            h['name'] = reverse_name(h['ips'][0]) if h['ips'] else ''
                        done[(addr, t['port'])] = r
                    r = {**done[(addr, t['port'])]}
                    r['hops'] = [dict(h) for h in r['hops']]
                    self.add(t, r)
                except Exception as e:  # noqa: BLE001
                    with self._lock:
                        s = self.state.setdefault(t['key'], {'steps': {}, 'worse': 0, 'warned': False})
                        s['last'], s['t'] = {'error': str(e)[:160] or type(e).__name__, 'hops': [], 'reached': False}, time.time()
        finally:
            self.busy = False

    def request_run(self):
        if self.busy or time.time() - self.last_run < 15:
            return False
        self._wake.set()
        return True

    def get(self, key):
        with self._lock:
            s = self.state.get(key)
            return {**s['last'], 't': s['t'], 'worst_ttl': s.get('worst')} if s and s.get('last') else None

    def start(self):
        if self._thread and self._thread.is_alive() and not self._stop.is_set():
            self._wake.set()
            return
        self._stop = stop = threading.Event()

        def loop():
            while not stop.is_set():
                self._wake.clear()
                try:
                    self.run_once()
                except Exception as e:  # noqa: BLE001
                    print(f'[path] {e}')
                self._wake.wait(self.interval)
        self._thread = threading.Thread(target=loop, name='path-watch', daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._wake.set()
