"""
エッジ監視(CDN)— /cyber-view の EDGE

公開しているサイト(Akamai / Cloudflare / CloudFront / Fastly など CDN の向こう)に、この場所から本物の HTTP(S) で
つなぎ、次を定期的に記録する。

- 内訳の時間: 名前解決 → 接続 → TLS → 最初の応答 → 受信
- 応答ヘッダーから: どの CDN か・どの拠点(POP)が答えたか・キャッシュに当たったか(HIT / MISS / 対象外)
- 証明書の残り日数
- オリジン(CDN の裏の本体)も指定すれば直接つないで比べ、「エッジ側の疑い」「オリジン側の疑い」を分ける

見えるのは「この場所から見たエッジ」だけ。ほかの地域からの見え方や、CDN の中の配信量・ログは分からない
(後者は CDN 事業者の契約と API が要る)。

ラボ版・スタンドアロン版で共通のファイル(cyber-view-standalone/cvs/ に同じものを置く)。標準ライブラリだけで動く。
"""

import http.client
import ipaddress
import os
import re
import socket
import ssl
import threading
import time
import urllib.parse
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from .latency_history import series_id

SLOW_MS = float(os.environ.get('NETLAB_EDGE_SLOW_MS', '1000'))      # 最初の応答まで
CERT_DAYS = float(os.environ.get('NETLAB_EDGE_CERT_DAYS', '14'))   # Let's Encrypt 等は残り 30 日で自動更新するので、それより短く
# クラウドのリージョンまでの遅延を見る宛先(ボタンで足せる)。どれも各社が公開しているリージョンごとの窓口
#   AWS: dynamodb.<リージョン>.amazonaws.com/ping(200 を返す)
#   Azure: <リージョン>.api.cognitive.microsoft.com / Google Cloud: storage.<リージョン>.rep.googleapis.com
#   後の2つは鍵なしでは 4xx を返すが、リージョンまで届いて返事が来たということなので「届いた」と数える(probe)
_CLOUD_REGIONS = {
    'AWS': ('https://dynamodb.{}.amazonaws.com/ping', ('ap-northeast-1', 'ap-northeast-3', 'ap-southeast-1', 'us-east-1')),
    'Azure': ('https://{}.api.cognitive.microsoft.com/', ('japaneast', 'japanwest', 'southeastasia', 'eastus')),
    'Google Cloud': ('https://storage.{}.rep.googleapis.com/', ('asia-northeast1', 'asia-northeast2', 'asia-southeast1', 'us-east4')),
}
CLOUD_TARGETS = {c: [{'name': f"{'GCP' if c == 'Google Cloud' else c} {city}", 'url': u.format(r), 'origin': ''}
                     for city, r in zip(('東京', '大阪', 'シンガポール', 'バージニア'), rs)] for c, (u, rs) in _CLOUD_REGIONS.items()}
CLOUD_OF = {t['url']: c for c, ts in CLOUD_TARGETS.items() for t in ts}
HOLD_DOWN = 2       # 続けて失敗したら「警」(1回だけの取りこぼしでは鳴らさない)
HOLD_SLOW = 3
CLOUD_SLOW_TIMES = 3     # 遠いリージョンは正常でも 1 秒近くかかるので、クラウドの固定の線はこの倍(主に「普段」と比べる)
USUAL_TIMES, USUAL_PLUS_MS = 3, 100      # 普段の3倍以上、かつ 100ms 以上遅ければ「普段より遅い」
CACHE_LOST = 5      # 当たっていたキャッシュが、続けてこの回数外れたら「注」
MAX_TARGETS = 24
MAX_BODY = 65536    # 本文はここまで読んで切る(大きなファイルを毎回落とさない)
RESTRICTED_PORTS = {80, 443, 8080, 8443}

POP_CITY = {'NRT': '東京', 'HND': '東京', 'TYO': '東京', 'KIX': '大阪', 'ITM': '大阪', 'OSA': '大阪', 'FUK': '福岡',
            'OKA': '那覇', 'CTS': '札幌', 'NGO': '名古屋', 'ICN': 'ソウル', 'TPE': '台北', 'HKG': '香港', 'SIN': 'シンガポール',
            'BOM': 'ムンバイ', 'SYD': 'シドニー', 'LAX': 'ロサンゼルス', 'SJC': 'サンノゼ', 'SFO': 'サンフランシスコ',
            'SEA': 'シアトル', 'PDX': 'ポートランド', 'DFW': 'ダラス', 'ORD': 'シカゴ', 'CHI': 'シカゴ', 'CMH': 'コロンバス',
            'IAD': 'ワシントンDC', 'ATL': 'アトランタ', 'MIA': 'マイアミ', 'JFK': 'ニューヨーク', 'EWR': 'ニューヨーク',
            'LHR': 'ロンドン', 'LCY': 'ロンドン', 'FRA': 'フランクフルト', 'AMS': 'アムステルダム', 'CDG': 'パリ', 'GRU': 'サンパウロ'}

_HIT = ('HIT', 'STALE', 'UPDATING', 'REVALIDATED', 'REFRESH')
_NOT_CACHEABLE = ('BYPASS', 'DYNAMIC', 'NOCACHE', 'NO_STORE', 'NOT_CACHEABLE', 'UNKNOWN', 'PASS')


def _cache_word(v):
    """CDN ごとに違う書き方を hit / miss / none(キャッシュの対象外)にそろえる"""
    u = (v or '').upper()
    if not u:
        return None
    if 'MISS' in u or 'EXPIRED' in u:
        return 'miss'
    if any(w in u for w in _NOT_CACHEABLE):
        return 'none'
    if any(w in u for w in _HIT):
        return 'hit'
    return None


def parse_edge(headers):
    """応答ヘッダー [(名前, 値)] から CDN・拠点・キャッシュの結果を読む"""
    h = {}
    for k, v in headers:
        h.setdefault(k.lower(), []).append(v)

    def last(k):                     # CDN が重なっているときは、いちばん手前(最後に付いた)ものを見る
        return h[k][-1].split(',')[-1].strip() if k in h else ''
    server = ' '.join(h.get('server', [])).lower()
    via = ' '.join(h.get('via', [])).lower()
    xcache = last('x-cache')
    timing = ','.join(h.get('server-timing', []))
    out = {'cdn': None, 'pop': None, 'cache': None, 'cache_raw': None, 'age': None}
    if 'cf-ray' in h or server == 'cloudflare':
        out['cdn'] = 'Cloudflare'
        m = re.search(r'-([A-Z]{3})$', last('cf-ray'))
        out['pop'] = m.group(1) if m else None
        out['cache_raw'] = last('cf-cache-status')
    elif 'akamai' in server or 'akamai' in xcache.lower() or any(k.startswith(('akamai-', 'x-akamai-')) for k in h) \
            or 'ak_p' in timing:
        out['cdn'] = 'Akamai'
        m = re.search(r'from (a[\w-]+)\.deploy', xcache)
        out['pop'] = m.group(1) if m else None
        m = re.search(r'cdn-cache\s*;\s*desc="?(\w+)', timing)
        out['cache_raw'] = xcache.split(' from ')[0] if xcache else (m.group(1) if m else '')
    elif 'x-amz-cf-id' in h or 'cloudfront' in via:
        out['cdn'] = 'CloudFront'
        m = re.match(r'([A-Z]{3})', last('x-amz-cf-pop'))
        out['pop'] = m.group(1) if m else None
        out['cache_raw'] = xcache
    elif last('x-served-by').startswith('cache-'):
        out['cdn'] = 'Fastly'
        m = re.search(r'-([A-Z]{3})$', last('x-served-by'))
        out['pop'] = m.group(1) if m else None
        out['cache_raw'] = xcache
    elif 'x-azure-ref' in h:
        out['cdn'] = 'Azure Front Door'
        out['cache_raw'] = xcache
    elif 'google' in via or server in ('gws', 'sffe', 'esf'):
        out['cdn'] = 'Google'
    else:
        out['cache_raw'] = xcache
    if not out['cache_raw'] and 'cache-status' in h:       # RFC 9211
        cs = h['cache-status'][-1]
        out['cache_raw'] = 'HIT' if re.search(r';\s*hit\b', cs) else 'MISS' if 'fwd' in cs else ''
    out['cache'] = _cache_word(out['cache_raw'])
    out['cache_raw'] = (out['cache_raw'] or '')[:40] or None
    a = last('age')
    out['age'] = int(a) if a.isdigit() else None
    out['city'] = POP_CITY.get(out['pop'])
    return out


def parse_targets(text):
    """「名前|URL|オリジン」をカンマか改行で並べたもの。名前とオリジンは省ける"""
    out = []
    for item in re.split(r'[,\n]+', text or ''):
        p = [x.strip() for x in item.split('|')]
        p = [x for x in p if x]
        if not p:
            continue
        i = next((k for k, x in enumerate(p) if '://' in x), None)
        if i is None:                         # https:// を省いた書き方
            i = 1 if len(p) >= 2 and '.' in p[1] else 0
            p[i] = 'https://' + p[i]
        out.append({'name': p[i - 1] if i else '', 'url': p[i], 'origin': p[i + 1] if len(p) > i + 1 else ''})
    return out


def target_text(targets):
    return '\n'.join('|'.join(x for x in (t['name'], t['url'], t['origin']) if x) for t in targets)


def cloud_texts():
    """画面のボタン用: {クラウド名: 入力欄の書き方}"""
    return {c: target_text(ts) for c, ts in CLOUD_TARGETS.items()}


def check_target(t):
    """1件の書き方を確かめて {name,url,origin,key} にする。おかしければ ValueError"""
    url = str(t.get('url') or '').strip()
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ('http', 'https') or not u.hostname:
        raise ValueError(f'URL は https:// か http:// で始めてください: {url[:80]}')
    if u.username or u.password:
        raise ValueError('URL にユーザー名・パスワードは書けません')
    if re.search(r'[\x00-\x20\x7f]', url):
        raise ValueError('URL に空白や制御文字は使えません')
    try:
        _ = u.port
    except ValueError:
        raise ValueError(f'ポート番号が正しくありません: {url[:80]}') from None
    origin = str(t.get('origin') or '').strip()
    if origin and not re.match(r'^[\w.-]+(:\d{1,5})?$', origin):
        raise ValueError(f'オリジンは IP かホスト名(:ポート)で書いてください: {origin[:80]}')
    name = str(t.get('name') or '').strip()[:40] or u.hostname
    # 画面・警報に出すのは問い合わせ部(?以降)を除いた形。トークン付きの URL を表示しないため
    return {'name': name, 'url': url, 'origin': origin, 'key': f'{name}|{u.scheme}://{u.netloc}{u.path or "/"}'}


class ProbeError(Exception):
    def __init__(self, kind, text):
        super().__init__(text)
        self.kind = kind


def _resolve(host, port, allow_private):
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as e:
        raise ProbeError('dns', f'名前解決に失敗({e.strerror or e})') from None
    addrs = [i[4][0] for i in infos]
    if not allow_private:
        addrs = [a for a in addrs if ipaddress.ip_address(a.split('%')[0]).is_global]
        if not addrs:
            raise ProbeError('blocked', '社内・自分自身のアドレスは測れません(NETLAB_EDGE_ALLOW_PRIVATE=1 で許可)')
    return addrs


def _proxy_for(scheme, host):
    if urllib.request.proxy_bypass(host):
        return None
    p = urllib.request.getproxies().get(scheme)
    if not p:
        return None
    u = urllib.parse.urlsplit(p if '://' in p else 'http://' + p)
    return (u.hostname, u.port or 8080) if u.hostname and not u.username else None


def _connect(addrs, port, timeout):
    err = None
    for a in addrs[:3]:
        try:
            return socket.create_connection((a, port), timeout=timeout), a
        except OSError as e:
            err = e
    kind = 'timeout' if isinstance(err, TimeoutError) else 'connect'
    raise ProbeError(kind, '接続が時間切れ' if kind == 'timeout' else f'接続できない({getattr(err, "strerror", None) or err})')


def probe(url, origin='', timeout=10.0, allow_private=True):
    """1回測る。origin を渡すと、名前は URL のまま・つなぐ先だけオリジンにする(CDN を通らない)"""
    u = urllib.parse.urlsplit(url)
    host, tls = u.hostname, u.scheme == 'https'
    port = u.port or (443 if tls else 80)
    to_host, to_port = host, port
    if origin:
        to_host, _, p = origin.partition(':')
        to_port = int(p) if p else port
    r = {'ok': False, 'status': None, 'error': None, 'error_kind': None, 'dns_ms': None, 'connect_ms': None, 'tls_ms': None,
         'wait_ms': None, 'recv_ms': None, 'ttfb_ms': None, 'total_ms': None, 'ip': None, 'cert_days': None,
         'issuer': None, 'via_proxy': False, 'location': None}
    r.update(parse_edge([]))
    t0 = time.perf_counter()
    ms = lambda a, b: round((b - a) * 1000, 1)  # noqa: E731
    sock = None
    try:
        if not allow_private and to_port not in RESTRICTED_PORTS:
            raise ProbeError('blocked', f'ポート {to_port} は測れません(80 / 443 / 8080 / 8443 だけ)')
        proxy = None if origin else _proxy_for(u.scheme, to_host)
        if proxy:
            # 社内のプロキシ経由。名前解決と接続はプロキシの仕事なので、内訳は出せない
            if not allow_private:
                try:
                    lit = ipaddress.ip_address(to_host)
                except ValueError:
                    lit = None
                if to_host == 'localhost' or (lit and not lit.is_global):
                    raise ProbeError('blocked', '社内・自分自身のアドレスは測れません')
            r['via_proxy'] = True
            sock, _a = _connect([proxy[0]], proxy[1], timeout)
            if tls:
                sock.sendall(f'CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n'.encode())
                buf = b''
                while b'\r\n\r\n' not in buf and len(buf) < 16384:
                    d = sock.recv(1)          # 1文字ずつ: 続く TLS を読み過ぎないため
                    if not d:
                        break
                    buf += d
                line = buf.split(b'\r\n')[0].decode('latin-1')
                if ' 200' not in line:
                    raise ProbeError('proxy', f'プロキシに断られた({line[:60]})')
            t2 = time.perf_counter()
            r['connect_ms'] = ms(t0, t2)
        else:
            addrs = _resolve(to_host, to_port, allow_private)
            t1 = time.perf_counter()
            r['dns_ms'] = ms(t0, t1)
            sock, r['ip'] = _connect(addrs, to_port, timeout)      # 調べたアドレスへそのままつなぐ(引き直さない)
            t2 = time.perf_counter()
            r['connect_ms'] = ms(t1, t2)
        sock.settimeout(timeout)
        # これが無いと、TLS の最後の小さな送信の確認が返るまでリクエストが手元に留まり(Nagle)、もう1往復ぶんが応答待ちに乗る
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        if tls:
            ctx = ssl.create_default_context()
            if origin:                    # オリジンは CDN 専用の証明書が普通。応答の有無だけを見るので検証しない
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            try:
                sock = ctx.wrap_socket(sock, server_hostname=host)
            except ssl.SSLCertVerificationError as e:
                raise ProbeError('cert', f'証明書の検証に失敗({e.verify_message})') from None
            except ssl.SSLError as e:
                raise ProbeError('tls', f'TLS の確立に失敗({e.reason or e})') from None
            c = sock.getpeercert() or {}
            if c.get('notAfter'):
                r['cert_days'] = round((ssl.cert_time_to_seconds(c['notAfter']) - time.time()) / 86400, 1)
                iss = {k: v for rdn in c.get('issuer', ()) for k, v in rdn}
                r['issuer'] = (iss.get('organizationName') or iss.get('commonName') or '')[:40] or None
        t3 = time.perf_counter()
        if tls:
            r['tls_ms'] = ms(t2, t3)
        path = (u.path or '/') + (f'?{u.query}' if u.query else '')
        if r['via_proxy'] and not tls:
            path = f'http://{u.netloc}{path}'
        path = urllib.parse.quote(path, safe="/:?&=%#[]@!$'()*+,;~-._")
        hostb = u.netloc.encode('idna').decode() if not u.netloc.isascii() else u.netloc
        # Pragma は Akamai に X-Cache を付けてもらう頼み(許している設定のときだけ付く。ほかの CDN には影響しない)
        sock.sendall((f'GET {path} HTTP/1.1\r\nHost: {hostb}\r\nUser-Agent: nirvana-edge-watch\r\nAccept: */*\r\n'
                      'Pragma: akamai-x-cache-on\r\nConnection: close\r\n\r\n').encode())
        resp = http.client.HTTPResponse(sock, method='GET')
        resp.begin()
        t4 = time.perf_counter()
        r['wait_ms'], r['ttfb_ms'] = ms(t3, t4), ms(t0, t4)
        r['status'] = resp.status
        r.update(parse_edge(resp.getheaders()))
        r['location'] = (resp.getheader('Location') or '').split('?')[0][:120] or None
        try:
            resp.read(MAX_BODY)
        except (OSError, http.client.HTTPException) as e:
            raise ProbeError('recv', f'本文の受信が途中で切れた({e})') from None
        t5 = time.perf_counter()
        r['recv_ms'], r['total_ms'] = ms(t4, t5), ms(t0, t5)
        resp.close()
        r['ok'] = resp.status < 400 or (resp.status < 500 and url in CLOUD_OF)
        if not r['ok']:
            r['error_kind'], r['error'] = 'http', f'HTTP {resp.status}'
    except ProbeError as e:
        r['error_kind'], r['error'] = e.kind, str(e)
    except TimeoutError:
        r['error_kind'], r['error'] = 'timeout', f'{timeout:.0f} 秒待っても応答がない'
    except (OSError, http.client.HTTPException, UnicodeError) as e:
        r['error_kind'], r['error'] = 'http' if isinstance(e, http.client.HTTPException) else 'connect', f'通信が切れた({e})'[:120]
    finally:
        if sock:
            sock.close()
    return r


def verdict(r, o=None):
    """失敗の見立て: (side, 文)。side は edge / origin / site / access / None"""
    if r['ok']:
        if o is not None and not o['ok']:
            return 'origin', f"オリジンが応答しない({o['error']})。今はエッジが答えている"
        return None, ''
    k, st, cdn = r['error_kind'], r['status'] or 0, r.get('cdn') or 'エッジ'
    if k == 'dns':
        return 'site', '名前が引けない(DNS の設定か、この場所の回線)'
    if k == 'proxy':
        return 'site', 'この場所のプロキシが通していない(サイトが落ちているとは限らない)'
    if k == 'cert':
        return 'edge', 'エッジの証明書に問題'
    if k == 'blocked':
        return 'access', '測定の対象外'
    if st in (401, 403, 429):
        return 'access', f'{cdn} に断られた(WAF・ボット対策・認証の可能性。サイトが落ちているとは限らない)'
    if 400 <= st < 500:
        return 'origin', 'ページが無いか、URL の間違い'
    if o is not None:
        return ('edge', 'オリジンは応答しているので、エッジ側の疑い') if o['ok'] else \
            ('origin', f"オリジンも応答しないので、オリジン側の疑い({o['error']})")
    if st in (502, 503, 504) or 520 <= st <= 530:
        return 'origin', f'{cdn} は答えているが、裏のオリジンにつながらない疑い'
    if st >= 500:
        return 'origin', 'サーバー側のエラー'
    return 'site', 'エッジにつながらない(エッジの障害か、この場所の回線)'


class EdgeWatch:
    """宛先ごとの推移と、失敗・遅延・証明書・キャッシュの判定"""

    def __init__(self, fire=None, note=None, interval=60.0, allow_private=True, slow_ms=None, maxlen=180, prober=probe):
        self.fire, self.note = fire, note          # fire(rule, key, name, detail, now) / note(name, text, now)
        self.interval = max(10.0, float(interval))
        self.allow_private, self.prober = allow_private, prober
        self.slow_ms = float(slow_ms) if slow_ms else SLOW_MS
        self.maxlen = maxlen
        self.path = None                           # PathWatch を入れると、宛先までの途中の経路も測る
        self.history = None                        # LatencyHistory を入れると、測るたびに1週間の履歴へも残す
        self.targets, self.state = [], {}
        self.last_run = 0.0
        self._lock = threading.Lock()
        self._run = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = None

    def set_targets(self, targets):
        ts, seen = [], set()
        for t in targets:
            c = check_target(t)
            if c['key'] not in seen:
                seen.add(c['key'])
                ts.append(c)
        if len(ts) > MAX_TARGETS:
            raise ValueError(f'宛先は {MAX_TARGETS} 件までです')
        with self._lock:
            self.targets = ts
            self.state = {k: v for k, v in self.state.items() if k in seen}
        self._wake.set()
        return ts

    def add(self, t, r, o=None, now=None):
        """1回分の結果を積み、変化を「警」「注」「情」にする"""
        now = time.time() if now is None else now
        side, why = verdict(r, o)
        usual = self.history.usual(series_id('edge', t['url']), now) if self.history else None
        late = self._late(r, usual, self.slow_ms * (CLOUD_SLOW_TIMES if t['url'] in CLOUD_OF else 1))
        out = []
        with self._lock:
            if t not in self.targets:              # 測っている間に外された
                return
            s = self.state.setdefault(t['key'], {'series': deque(maxlen=self.maxlen), 'caches': deque(maxlen=20), 'bad': 0,
                                                 'slow': 0, 'origin_bad': 0, 'warned': set(), 'hits': 0, 'misses': 0})
            s['last'], s['origin'], s['t'], s['side'], s['why'] = r, o, now, side, why
            s['usual'], s['late'] = usual, late
            s['series'].append((now, r['ttfb_ms'] if r['ok'] else None, r['status'], r['cache']))
            w = s['warned']

            def edge(rule, on, off, detail):
                if on and rule not in w:
                    w.add(rule)
                    out.append(('fire', rule, detail))
                elif off:
                    w.discard(rule)
            s['bad'] = 0 if r['ok'] else s['bad'] + 1
            if r['ok'] and 'edge_down' in w:
                out.append(('note', None, f"応答が戻った(HTTP {r['status']}、{r['ttfb_ms']:.0f}ms)"))
            edge('edge_down', s['bad'] >= HOLD_DOWN, r['ok'], f"{r['error']}。{why}")
            s['slow'] = s['slow'] + 1 if late else 0
            edge('edge_slow', s['slow'] >= HOLD_SLOW, r['ok'] and not late,
                 f'{late}。{HOLD_SLOW}回続いた')
            ob = r['ok'] and o is not None and not o['ok']
            s['origin_bad'] = s['origin_bad'] + 1 if ob else 0
            edge('edge_origin', s['origin_bad'] >= HOLD_DOWN, bool(o and o['ok']), why)
            d = r['cert_days']
            if d is not None:
                edge('edge_cert', d < CERT_DAYS, d >= CERT_DAYS, f'証明書の残り {d:.0f} 日')
            if r['ok'] and r['cache'] in ('hit', 'miss'):
                s['caches'].append(r['cache'])
                s['hits'], s['misses'] = (s['hits'] + 1, 0) if r['cache'] == 'hit' else (s['hits'], s['misses'] + 1)
                edge('edge_cache', s['misses'] >= CACHE_LOST and s['hits'] >= 3, r['cache'] == 'hit',
                     f"当たっていたキャッシュが {s['misses']} 回続けて外れた({r['cache_raw']})")
        if self.history:
            self.history.add(series_id('edge', t['url']), r['ttfb_ms'] if r['ok'] else None, r['connect_ms'], now)
        for kind, rule, text in out:               # 鍵を放してから知らせる
            if kind == 'fire' and self.fire:
                self.fire(rule, t['key'], t['name'], f"{t['name']}: {text}", now)
            elif kind == 'note' and self.note:
                self.note(t['name'], text, now)

    def run_once(self):
        """全部の宛先を1回ずつ測る。前の回がまだなら何もしない"""
        if not self._run.acquire(blocking=False):
            return False
        try:
            self.last_run = time.time()
            ts = list(self.targets)

            def one(t):
                r = self.prober(t['url'], allow_private=self.allow_private)
                o = self.prober(t['url'], origin=t['origin'], allow_private=self.allow_private) if t['origin'] else None
                self.add(t, r, o)
            if ts:
                with ThreadPoolExecutor(max_workers=min(6, len(ts))) as ex:
                    list(ex.map(one, ts))
            return True
        finally:
            self._run.release()

    def request_run(self):
        """「今すぐ測る」。続けて押されても 5 秒は空ける"""
        if time.time() - self.last_run < 5:
            return False
        self._wake.set()
        return True

    def start(self):
        if self._thread and self._thread.is_alive() and not self._stop.is_set():
            if self.path:                          # 宛先が変わったので、経路もすぐ測り直す
                self.path.start()
            return
        self._stop = stop = threading.Event()      # 止めた直後に始めても、前のスレッドの合図と混ざらない

        def loop():
            while not stop.is_set():
                self._wake.clear()
                try:
                    self.run_once()
                except Exception as e:  # noqa: BLE001
                    print(f'[edge] {e}')
                self._wake.wait(self.interval)
        self._thread = threading.Thread(target=loop, name='edge-watch', daemon=True)
        self._thread.start()
        if self.path:
            self.path.start()

    def stop(self):
        self._stop.set()
        self._wake.set()
        if self.path:
            self.path.stop()
        if self.history:
            self.history.flush()

    def _late(self, r, usual, line):
        """遅ければその理由の文、遅くなければ ''"""
        if not r['ok']:
            return ''
        ms = r['ttfb_ms']
        if usual and ms >= usual * USUAL_TIMES and ms >= usual + USUAL_PLUS_MS:
            return f'最初の応答まで {ms:.0f}ms(普段は {usual:.0f}ms)'
        return f'最初の応答まで {ms:.0f}ms(しきい値 {line:.0f}ms)' if ms >= line else ''

    def _level(self, s):
        r = s.get('last')
        if not r:
            return 'wait'
        if not r['ok']:
            return 'warn' if s['side'] == 'access' else 'bad'
        return 'warn' if (s['late'] or s['side'] or 'edge_cache' in s['warned']
                          or (r['cert_days'] is not None and r['cert_days'] < CERT_DAYS)) else 'ok'

    def issues(self, s):
        r = s['last']
        if not r['ok']:
            return [f"{r['error']}。{s['why']}"]
        out = [s['why']] if s['why'] else []
        if s['late']:
            out.append(s['late'])
        if r['cert_days'] is not None and r['cert_days'] < CERT_DAYS:
            out.append(f"証明書の残り {r['cert_days']:.0f} 日")
        if 'edge_cache' in s['warned']:
            out.append('キャッシュに当たらなくなった')
        return out

    def text(self):
        """今の宛先を入力欄の書き方に戻したもの"""
        return target_text(self.targets)

    def trace_targets(self):
        out = []
        for t in self.targets:
            u = urllib.parse.urlsplit(t['url'])
            out.append({'key': t['key'], 'name': t['name'], 'host': u.hostname, 'port': u.port or (443 if u.scheme == 'https' else 80)})
        return out

    def resolve(self, host, port):
        """途中の経路を測る相手のアドレス。測れる相手の決まりは HTTP と同じ"""
        if not self.allow_private and port not in RESTRICTED_PORTS:
            raise ProbeError('blocked', f'ポート {port} は測れません')
        return _resolve(host, port, self.allow_private)

    def history_targets(self):
        return [{'id': series_id('edge', t['url']), 'name': t['name'], 'kind': 'edge'} for t in self.targets]

    def snapshot(self):
        rows = []
        with self._lock:
            for t in self.targets:
                s = self.state.get(t['key']) or {}
                row = {'key': t['key'], 'name': t['name'], 'url': t['key'].split('|', 1)[1], 'has_origin': bool(t['origin']), 'cloud': CLOUD_OF.get(t['url']),
                       'state': self._level(s), 'last': s.get('last'), 't': s.get('t'), 'side': s.get('side'),
                       'issues': self.issues(s) if s.get('last') else [], 'origin': None, 'hit_rate': None, 'usual_ms': s.get('usual'),
                       'series': [list(x) for x in s.get('series', ())]}
                if self.path:
                    row['path'] = self.path.get(t['key'])
                if s.get('origin'):
                    row['origin'] = {k: s['origin'][k] for k in ('ok', 'status', 'error', 'ttfb_ms')}
                if s.get('caches'):
                    row['hit_rate'] = round(sum(1 for c in s['caches'] if c == 'hit') / len(s['caches']), 2)
                rows.append(row)
        return {'targets': rows, 'interval': self.interval, 'thresholds': {'slow_ms': self.slow_ms, 'cert_days': CERT_DAYS},
                'running': self._run.locked(), 'path_on': bool(self.path), 'path_busy': bool(self.path and self.path.busy), 'last_run': self.last_run, 'max': MAX_TARGETS}

    def health(self):
        """SYSTEM STATUS の観点。宛先が無ければ None(観点ごと出さない)"""
        rows = [x for x in self.snapshot()['targets'] if x['last']]
        if not rows:
            return None
        bad = [x for x in rows if x['state'] == 'bad']
        warn = [x for x in rows if x['state'] == 'warn']
        return {'key': 'edge', 'label': 'エッジ', 'state': 'crit' if bad else 'warn' if warn else 'ok',
                'summary': f'{len(rows) - len(bad) - len(warn)}/{len(rows)} 正常'
                           + (f' ・ 異常 {len(bad)}件' if bad else '') + (f' ・ 注意 {len(warn)}件' if warn else ''),
                'details': [f"{x['name']}: {i}" for x in bad + warn for i in x['issues'][:1]][:5]}


def summary_line(name, r, url=''):
    """1行のまとめ(操作パネルの「試す」用)"""
    if r['ok'] and url in CLOUD_OF:
        return f"○ {name}: 届いた、{r['ttfb_ms']:.0f}ms(接続 {r['connect_ms']:.0f}ms)"
    if not r['ok'] and not r['status']:
        return f"× {name}: {r['error']}。{verdict(r)[1]}"
    pop = f" {r['pop']}{'(' + r['city'] + ')' if r.get('city') else ''}" if r['pop'] else ''
    cache = {'hit': 'キャッシュに当たった', 'miss': 'キャッシュに当たらない', 'none': 'キャッシュの対象外'}.get(r['cache'], 'キャッシュは不明')
    cert = f"、証明書の残り {r['cert_days']:.0f} 日" if r['cert_days'] is not None else ''
    head = '○' if r['ok'] else '△'
    tail = '' if r['ok'] else f'。{verdict(r)[1]}'
    return f"{head} {name}: HTTP {r['status']}、{r['ttfb_ms']:.0f}ms、{r['cdn'] or 'CDN は不明'}{pop}、{cache}{cert}{tail}"


watch = EdgeWatch(allow_private=os.environ.get('NETLAB_EDGE_ALLOW_PRIVATE') == '1',
                  interval=os.environ.get('NETLAB_EDGE_INTERVAL') or 60)      # ラボ版が使う
