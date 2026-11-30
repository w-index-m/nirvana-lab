"""
スキャン・総当たりの検知(スタンドアロン版)

ニルヴァーナは装置宛ての通信を直接は見られない。装置が出す記録(syslog・フロー)を数えて判定する。
装置ひとつひとつは「1 行ずつ記録する」だけで、「スキャンだ」と判断するのはここ。

  ACL の拒否ログ  %SEC-6-IPACCESSLOGP / LOGDP / LOGNP(IOS・IOS-XE)、%ACLLOG-…(NX-OS)
                  同じ送信元 → 同じ宛先に window 秒で acl_ports 種類以上のポート  → conn_scan(ポートスキャン)
                  同じ送信元 → window 秒で acl_hosts 台以上の宛先                  → scan(スイープ)
  ログイン失敗    %SEC_LOGIN-4-LOGIN_FAILED(IOS の login on-failure log)・sshd の Failed password 等
                  同じ送信元から window 秒で login_failures 回以上                 → login_brute(総当たり)
                  %SEC_LOGIN-1-QUIET_MODE_ON(装置が login block-for で止めた)      → login_brute(すぐ)
  フロー          NetFlow / sFlow / IPFIX
                  同じ送信元 → 同じ宛先に window 秒で flow_ports 種類以上のポート → conn_scan
                  同じ送信元 → 自分の網(internal)の flow_hosts 台以上              → scan
                  (普通の利用者もたくさんのサーバーにつなぐので、台数は自分の網の中だけ数える)

閾値は sources.scan_detect で変えられる。警報の名前はラボ版・ATT&CK の対応表(attack_map.py)と同じ:
conn_scan と login_brute は src=装置・dst=相手の IP、scan は src=相手の IP。
"""
import ipaddress
import re
import threading
import time
from collections import deque

DEFAULTS = {'window': 60, 'acl_ports': 10, 'acl_hosts': 5, 'login_failures': 5,
            'flow_ports': 20, 'flow_hosts': 10, 'cooldown': 120}

_IP = r'(\d{1,3}(?:\.\d{1,3}){3})'
# IOS: list 120 denied tcp 192.0.2.50(51544) (GigabitEthernet1/0/1 ) -> 10.1.1.1(22), 1 packet
#      list 120 denied icmp 192.0.2.50 -> 10.1.1.1 (8/0), 1 packet
#      list 10 denied 192.0.2.50 1 packet(標準 ACL。宛先が無い)
ACL_IOS = re.compile(r'%(?:SEC|IPACL|FMANFP)[\w-]*-\d-IPACCESSLOG\w*:\s*list\s+(\S+)\s+(denied|permitted)\s+'
                     r'(?:(\w+)\s+)?' + _IP + r'(?:\((\d+)\))?(?:\s*\([^)]*\))?\s*(?:->\s*' + _IP + r'(?:\((\d+)\))?)?',
                     re.I)
# NX-OS: %ACLLOG-6-ACLLOG_FLOW_INTERVAL: Src IP: 192.0.2.50, Dst IP: 10.1.1.1, Src Port: 51544, Dst Port: 22, ...
ACL_NXOS = re.compile(r'%ACLLOG-\d-\w+:.*?Src IP:\s*' + _IP + r'.*?Dst IP:\s*' + _IP +
                      r'(?:.*?Src Port:\s*(\d+))?(?:.*?Dst Port:\s*(\d+))?', re.I)
LOGIN_FAIL = re.compile(r'%SEC_LOGIN-\d-LOGIN_FAILED:.*?\[Source:\s*' + _IP + r'\](?:.*?\[localport:\s*(\d+)\])?', re.I)
QUIET_ON = re.compile(r'%SEC_LOGIN-\d-QUIET_MODE_ON:(?:.*?\[Source:\s*' + _IP + r'\])?', re.I)
SSHD_FAIL = re.compile(r'(?:Failed password for (?:invalid user )?\S+ from|Authentication failed from|'
                       r'authentication failure;.*?rhost=)\s*' + _IP, re.I)


def parse_acl(msg):
    """ACL のログ 1 行 → {'acl','action','proto','src','sport','dst','dport'}。合わなければ None"""
    m = ACL_IOS.search(msg)
    if m:
        return {'acl': m.group(1), 'action': m.group(2).lower(), 'proto': (m.group(3) or 'ip').lower(),
                'src': m.group(4), 'sport': int(m.group(5) or 0), 'dst': m.group(6), 'dport': int(m.group(7) or 0)}
    m = ACL_NXOS.search(msg)
    if m:
        return {'acl': '', 'action': 'denied', 'proto': 'ip', 'src': m.group(1), 'sport': int(m.group(3) or 0),
                'dst': m.group(2), 'dport': int(m.group(4) or 0)}
    return None


def parse_login(msg):
    """ログイン失敗 → ('fail' | 'quiet', 送信元 IP or None, ポート)。合わなければ None"""
    m = QUIET_ON.search(msg)
    if m:
        return 'quiet', m.group(1), 0
    m = LOGIN_FAIL.search(msg)
    if m:
        return 'fail', m.group(1), int(m.group(2) or 0)
    m = SSHD_FAIL.search(msg)
    if m:
        return 'fail', m.group(1), 22
    return None


class _Window:
    """キーごとに (時刻, 値) を window 秒だけ持ち、種類の数を返す"""

    def __init__(self):
        self.d = {}

    def add(self, key, value, now, window):
        dq = self.d.setdefault(key, deque())
        dq.append((now, value))
        while dq and now - dq[0][0] > window:
            dq.popleft()
        if len(self.d) > 20000:                    # 古いキーを捨てる(送信元を偽装した大量の通信への備え)
            for k in [k for k, q in self.d.items() if not q or now - q[-1][0] > window][:5000]:
                del self.d[k]
        return {v for _, v in dq}


class ScanDetector:
    def __init__(self, fire, dev_of=lambda ip: None, internal=(), cfg=None):
        """fire(rule, key, src, dst, detail, now) で警報を出す。dev_of は IP → 装置 ID。
        internal は自分の網(フローのスイープは、この中の宛先だけ数える)"""
        self.fire, self.dev_of = fire, dev_of
        self.cfg = dict(DEFAULTS, **(cfg or {}))
        self.internal = [ipaddress.ip_network(str(n), strict=False) for n in internal or ()]
        self._ports, self._hosts, self._fails = _Window(), _Window(), _Window()
        self._last = {}
        self._lock = threading.Lock()
        self.counts = {'acl': 0, 'login': 0, 'flow': 0}

    def _is_internal(self, ip):
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return any(a in n for n in self.internal)

    def _fire(self, rule, key, src, dst, detail, now):
        k = (rule, key)
        if now - self._last.get(k, -1e18) < self.cfg['cooldown']:
            return None
        self._last[k] = now
        return self.fire(rule, key, src, dst, detail, now)

    # ── syslog ──
    def on_log(self, dev, msg, now=None):
        now = time.time() if now is None else now
        c, w = self.cfg, self.cfg['window']
        with self._lock:
            a = parse_acl(msg)
            if a and a['action'] == 'denied':
                self.counts['acl'] += 1
                at = (self.dev_of(a['dst']) or dev) if a['dst'] else dev
                out = None
                if a['dst'] and a['dport']:
                    ports = self._ports.add(('acl', a['src'], a['dst']), a['dport'], now, w)
                    if len(ports) >= c['acl_ports']:
                        out = self._fire('conn_scan', f"acl|{a['src']}|{a['dst']}", at, a['src'],
                                         f"{a['src']} → {a['dst']} を {w}秒に {len(ports)} ポート(ACL の拒否ログ。"
                                         f"例 {','.join(map(str, sorted(ports)[:6]))})", now)
                # 標準 ACL のログ(IPACCESSLOGS)は宛先が無いので、ログを出した装置を宛先として数える
                hosts = self._hosts.add(('acl', a['src']), a['dst'] or f'{dev}', now, w)
                if len(hosts) >= c['acl_hosts']:
                    out = self._fire('scan', f"acl|{a['src']}", a['src'], None,
                                     f"{a['src']} が {w}秒に {len(hosts)} 台を叩いた(ACL の拒否ログ。"
                                     f"例 {', '.join(sorted(map(str, hosts))[:4])})", now) or out
                return out
            lg = parse_login(msg)
            if lg:
                self.counts['login'] += 1
                kind, src, port = lg
                if kind == 'quiet':
                    return self._fire('login_brute', f'quiet|{dev}|{src}', dev, src,
                                      f"装置がログインを止めた(login block-for)。送信元 {src or '不明'}", now)
                if not src:
                    return None
                n = len(self._fails.add(('login', dev, src), now, now, w))
                if n >= c['login_failures']:
                    return self._fire('login_brute', f'fail|{dev}|{src}', dev, src,
                                      f"{src} から {w}秒に {n} 回ログイン失敗" + (f"(port {port})" if port else ''), now)
        return None

    # ── フロー ──
    def on_flow(self, fl, now=None):
        now = fl.get('t') if now is None else now
        now = time.time() if now is None else now
        src, dst = fl.get('src'), fl.get('dst')
        if not src or not dst or self.dev_of(src):        # 自分の装置が出した通信は数えない
            return None
        c, w = self.cfg, self.cfg['window']
        proto = str(fl.get('proto', '')).lower()
        dport = int(fl.get('dport') or 0)
        out = None
        with self._lock:
            self.counts['flow'] += 1
            if dport and proto in ('tcp', 'udp', '6', '17'):
                ports = self._ports.add(('flow', src, dst), dport, now, w)
                if len(ports) >= c['flow_ports']:
                    out = self._fire('conn_scan', f'flow|{src}|{dst}', self.dev_of(dst) or dst, src,
                                     f"{src} → {dst} を {w}秒に {len(ports)} ポート(フロー。"
                                     f"例 {','.join(map(str, sorted(ports)[:6]))})", now)
            if self._is_internal(dst):
                hosts = self._hosts.add(('flow', src), dst, now, w)
                if len(hosts) >= c['flow_hosts']:
                    out = self._fire('scan', f'flow|{src}', src, None,
                                     f"{src} が {w}秒に自分の網の {len(hosts)} 台へ(フロー。"
                                     f"例 {', '.join(sorted(hosts)[:4])})", now) or out
        return out
