"""途中の経路の試験用: 本物のルーター段(network namespace)を作る。root が必要(Linux)

  pc ─ r1 ─ r2 ═(遅い回線)═ r3 ─ r4 ─ sv        r2-r3 は TUN 2本を、遅らせて転送するスレッドでつなぐ
"""
import ctypes
import fcntl
import functools
import heapq
import os
import select
import struct
import subprocess
import sys
import threading
import time

NET = ['pc', 'r1', 'r2', 'r3', 'r4', 'sv']
SV = '10.77.5.2'


def own_process(test):
    """この試験だけを新しい pytest で動かす。全体テストのプロセスでは、前の試験が残した多数のスレッドに順番(GIL)を待たされ、
    遅らせる回線も計測も数十 ms ずれて「遅い区間」を取り違える(2026-12-31 に CI で2件落ちた)"""
    @functools.wraps(test)
    def outer(*a, **k):
        if os.environ.get('PATHLAB_CHILD'):
            return test(*a, **k)
        r = subprocess.run([sys.executable, '-m', 'pytest', '--noconftest', '-q', '-p', 'no:cacheprovider',
                            f'{sys.modules[test.__module__].__file__}::{test.__name__}'],
                           env={**os.environ, 'PATHLAB_CHILD': '1'}, capture_output=True, text=True, timeout=150)
        assert r.returncode == 0 and '1 passed' in r.stdout, r.stdout[-4000:] + r.stderr[-1000:]
    return outer


def _setns(fd):
    if ctypes.CDLL(None, use_errno=True).setns(fd, 0x40000000):
        raise OSError(ctypes.get_errno(), 'setns')


class PathLab:
    def __init__(self, delay=0.03):
        self.p, self.delay, self.stop = f'pl{os.getpid() % 100000}', delay, threading.Event()
        self.fds = []

    def ns(self, n):
        return f'{self.p}{n}'

    def sh(self, n, cmd, check=True):
        return subprocess.run(['ip', 'netns', 'exec', self.ns(n), 'sh', '-c', cmd], check=check, capture_output=True, text=True)

    def run_in(self, n, fn, *a):
        """fn をその namespace の中のスレッドで動かして結果を返す"""
        box = []

        def go():
            fd = os.open(f'/var/run/netns/{self.ns(n)}', os.O_RDONLY)
            try:
                _setns(fd)
                box.append((True, fn(*a)))
            except BaseException as e:  # noqa: BLE001
                box.append((False, e))
            finally:
                os.close(fd)
        th = threading.Thread(target=go)
        th.start()
        th.join(90)
        if not box:
            raise TimeoutError('run_in')
        if not box[0][0]:
            raise box[0][1]
        return box[0][1]

    def __enter__(self):
        try:
            self._up()
        except BaseException:
            self.__exit__()
            raise
        return self

    def _up(self):
        for n in NET:
            subprocess.run(['ip', 'netns', 'add', self.ns(n)], check=True, capture_output=True)
            self.sh(n, 'ip link set lo up; echo 1 > /proc/sys/net/ipv4/ip_forward; '
                       'echo 0 > /proc/sys/net/ipv4/icmp_ratelimit; echo 100000 > /proc/sys/net/ipv4/icmp_msgs_per_sec; true')
        for i in range(5):                          # i 番目の区間 = 10.77.<i+1>.0/24
            a, b = NET[i], NET[i + 1]
            if i == 2:
                self.fds = [self.run_in(a, self._tun), self.run_in(b, self._tun)]
                ia = ib = 'tun9'
            else:
                ia, ib = f'e{i}a', f'e{i}b'
                subprocess.run(['ip', 'link', 'add', ia, 'netns', self.ns(a), 'type', 'veth', 'peer', 'name', ib, 'netns', self.ns(b)],
                               check=True, capture_output=True)
            for n, dev, k in ((a, ia, 1), (b, ib, 2)):
                self.sh(n, f'ip addr add 10.77.{i + 1}.{k}/24 dev {dev}; ip link set {dev} up')
        for i, n in enumerate(NET):
            for net in range(1, 6):
                if net < i:
                    self.sh(n, f'ip route add 10.77.{net}.0/24 via 10.77.{i}.1')
                elif net > i + 1:
                    self.sh(n, f'ip route add 10.77.{net}.0/24 via 10.77.{i + 1}.2')
        threading.Thread(target=self._pump, daemon=True).start()

    @staticmethod
    def _tun():
        fd = os.open('/dev/net/tun', os.O_RDWR | os.O_NONBLOCK)
        fcntl.ioctl(fd, 0x400454ca, struct.pack('16sH22x', b'tun9', 0x1001))      # IFF_TUN | IFF_NO_PI
        return fd

    def _pump(self):
        q, n = [], 0
        while not self.stop.is_set():
            wait = min(0.05, max(0, q[0][0] - time.perf_counter())) if q else 0.05
            for fd in select.select(self.fds, [], [], wait)[0]:
                try:
                    pkt = os.read(fd, 65535)
                except OSError:
                    continue
                n += 1
                heapq.heappush(q, (time.perf_counter() + self.delay, n, self.fds[1 - self.fds.index(fd)], pkt))
            while q and q[0][0] <= time.perf_counter():
                _t, _n, out, pkt = heapq.heappop(q)
                try:
                    os.write(out, pkt)
                except OSError:
                    pass

    def __exit__(self, *_a):
        self.stop.set()
        time.sleep(0.1)
        for fd in self.fds:
            os.close(fd)
        for n in NET:
            subprocess.run(['ip', 'netns', 'del', self.ns(n)], capture_output=True)
