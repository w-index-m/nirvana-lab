"""
監視データを集めて、画面(cyber_view.html)が使う形にまとめる

- 流量: Prometheus(snmp_exporter の ifHCIn/OutOctets)→ 無ければ Zabbix(Bits received/sent)
  → LibreNMS(ポートの ifIn/OutOctets_rate)→ SNMP 直接(sources.snmp.traffic: 実機の ifHCIn/OutOctets の差)
  → MRTG / Cacti。順番は sources.rate_order で変えられる(例: [librenms, zabbix, prometheus])
- リンク断の検知経路: SYSLOG(Loki のログ)/ TRAP(この画面が受ける SNMP trap)/
  POLL(Prometheus の ifOperStatus、Zabbix の Operational status)。STATE はラボ専用なので無し
- 応答なし: Prometheus の up=0、Zabbix のインタフェース到達性=応答なし、LibreNMS の装置の状態=down
- アラート: link_down / syslog_error / フラップ各種 / Zabbix の問題 / LibreNMS の警報
"""
import re
import threading
import time
from collections import defaultdict, deque

from . import sources as S
from .analytics import FLAP_RULE_IDS, RECOVERY, Analytics
from .link_evidence import norm_if, parse_log_link_event, traps
from .syslog_receiver import LokiPusher, SyslogReceiver
from . import valhalla as V
from .valhalla_views import AlertImporter

# 画面に出す呼び名(メトリクス収集基盤 Prometheus は Cyber View では「ヴァルハラ」と呼ぶ)
DISPLAY_NAME = {'prometheus': 'ヴァルハラ'}

EVIDENCE_ORDER = ('STATE', 'SYSLOG', 'TRAP', 'POLL')
UTIL_WARN, UTIL_CRIT = 0.5, 0.8
TRAP_STALE_AFTER = 90.0


def classify(util, down):
    if down:
        return 'down'
    return 'crit' if util >= UTIL_CRIT else 'warn' if util >= UTIL_WARN else 'ok'


class Collector:
    def __init__(self, cfg):
        self.cfg = cfg
        src = cfg.get('sources') or {}
        self.prom = S.Prometheus(**src['prometheus']) if src.get('prometheus', {}).get('url') else None
        self.loki = S.Loki(**src['loki']) if src.get('loki', {}).get('url') else None
        self.zbx = S.Zabbix(**src['zabbix']) if src.get('zabbix', {}).get('url') else None
        # LibreNMS(既存の LibreNMS を API で読むだけ。Zabbix と同時に使える)
        self.lnms = S.LibreNMS(**src['librenms']) if (src.get('librenms') or {}).get('url') else None
        self.lnms_logs = bool(self.lnms) and (src.get('librenms') or {}).get('logs', True) is not False
        self._lnms_devs = {}                 # {LibreNMS の device_id: 装置}
        self._lnms_names = {}                # {LibreNMS の device_id: LibreNMS 上のホスト名}
        self._lnms_open = {}                 # 未解決の LibreNMS の警報 {id: 警報}
        self._lnms_seen = set()
        self._lnms_metrics, self._lnms_cpu_at = {}, 0.0
        self._lnms_log_until = time.time() - 300
        self._lnms_ports_by_id = {}          # {port_id: IF 名}(イベントログの IF の状態変化に名前を付ける)
        # 流量をどのデータ元から取るか(同じ装置が複数にあるときの優先順)
        self.rate_order = [str(x).lower() for x in (src.get('rate_order') or
                           ['prometheus', 'zabbix', 'librenms', 'snmp', 'legacy'])]
        # Zabbix が集めているログ(ログ型アイテム・SNMP トラップ)も取り込む(sources.zabbix.logs: false で止める)
        self.zbx_logs = bool(self.zbx) and (src.get('zabbix') or {}).get('logs', True) is not False
        self._zbx_log_items, self._zbx_log_items_at, self._zbx_log_extra = [], 0.0, set()
        self._zbx_log_until = time.time() - 300
        # 機器ではなく syslog サーバー等のホストに付いたログのアイテムも読む(行の中の IP・装置名で装置を決める)
        self.zbx_log_hosts = list((src.get('zabbix') or {}).get('log_hosts') or [])
        self.loki_labels = (src.get('loki') or {}).get('device_labels') or ['device_id', 'host', 'hostname', 'instance']
        sl = src.get('syslog') or {}
        self.syslog = SyslogReceiver(sl['listen'], self.on_syslog) if sl.get('listen') else None   # Loki が無くても直接受ける
        self.unknown_syslog = {}
        # 直接受けた syslog の写しを Loki にも入れる(Grafana で見る用)
        self.loki_push = LokiPusher(sl['loki_push']) if self.syslog and sl.get('loki_push') else None
        # linkDown の trap から、これだけ経っても POLL が up を返し続けるなら、linkUp の trap を取りこぼしたとみなす(秒)
        self.trap_stale_after = float((src.get('snmp_trap') or {}).get('stale_after', TRAP_STALE_AFTER))
        self._stale_traps = {}     # (装置, IF) -> 無効にした linkDown trap の時刻(同じ trap を二度と down に戻さない)
        self.devs = {d['id']: d for d in cfg['devices']}
        self.analytics = Analytics()
        self.analytics.device_type_of = lambda dev: (self.devs.get(dev) or {}).get('type')
        self._lookup = {}
        for d in cfg['devices']:
            keys = {d['id'], d['hostname'], d.get('mgmt_ip'), d.get('zabbix_host'), d.get('loki_host'), d.get('librenms_host')}
            keys |= {i.get('ip') for i in d['interfaces']}
            for k in keys:
                if k:
                    self._lookup.setdefault(str(k).lower(), d['id'])
        self.errors = {}
        self._cache = {}
        self._lock = threading.Lock()
        self._log_until = time.time() - 300
        self._zbx_seen = set()
        self._zbx_open = {}                  # 未解決の Zabbix の問題 {eventid: 問題}
        self._zbx_hist = deque(maxlen=2000)  # 出た問題(解決したものも)。判断と時系列に使う
        self._zbx_metrics = {}               # {装置: {'cpu','mem'}}(Zabbix から)
        self.zbx_write_back = bool(((cfg.get('sources') or {}).get('zabbix') or {}).get('write_back'))
        self._zbx_hosts = {}
        self._prev_down = {}
        self._prev_lost = set()
        self.active = {'probes': [], 'bgp': [], 't': 0}   # ヴァルハラの能動監視(blackbox)と BGP の隣接
        self._prev_probe = {}                # {(instance, module): 成功したか}
        self._prev_bgp = {}                  # {(instance, peer): established か}
        self.notes = {}                      # エラーではないが知らせたいこと(Cacti の DB から何本対応づけたか 等)
        self.hist = defaultdict(lambda: deque(maxlen=400))
        self.valhalla_alerts = AlertImporter()
        from .legacy_sources import LegacyRates
        self.legacy = LegacyRates(cfg, self.devs, lambda k: self.dev_of(k))   # MRTG・Cacti
        from .snmp_poll import SnmpPoller
        self.snmp = SnmpPoller(cfg, self.analytics, self.errors)   # 経路表・CPU を実機から直接(sources.snmp)
        from .security import SiteSecurity
        self.sec = SiteSecurity(cfg, self)        # ATT&CK・ネクサス・ダークネット・フロー・外部センサー・回線チェック
        if self.prom and not self.prom.use_proxy:
            V.OPENER = S._opener(False)     # 構内の監視基盤へは直接(sources と同じ扱い)
        self._stop = threading.Event()

    # ── 装置の特定 ──
    def dev_of(self, *keys):
        for k in keys:
            if k and str(k).lower() in self._lookup:
                return self._lookup[str(k).lower()]
            if k and ':' in str(k) and str(k).split(':')[0].lower() in self._lookup:
                return self._lookup[str(k).split(':')[0].lower()]
        return None

    def _dev_in_msg(self, msg):
        for d in self.devs.values():
            if d['hostname'] and d['hostname'] in msg:
                return d['id']
        return None

    # syslog サーバーがファイルに書く行の先頭(「時刻 送信元 」。RFC 3164 / RFC 3339 の時刻)。中継が重なると二重になる
    _SYSLOG_HDR = re.compile(r'^(?:<\d+>)?(?:[A-Z][a-z]{2} +\d+ \d\d:\d\d:\d\d(?:\.\d+)?'
                             r'|\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:?\d\d)?)\s+([^\s%:][^\s:]*):?\s+')

    def _split_syslog_header(self, msg):
        """(本文, [送信元…])。log[] で読んだ syslog のファイルの行から「時刻 送信元」を外す"""
        hosts = []
        for _ in range(3):
            m = self._SYSLOG_HDR.match(msg)
            if not m:
                break
            hosts.append(m.group(1))
            msg = msg[m.end():]
        return msg, hosts

    _IPV4 = re.compile(r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])')

    def _dev_in_line(self, msg):
        """行の中の IP(送信元として書かれていることが多い)→ 装置名 の順で装置を探す"""
        for ip in self._IPV4.findall(msg or ''):
            dev = self.dev_of(ip)
            if dev:
                return dev
        return self._dev_in_msg(msg)

    # ── 取り込み ──
    def poll_logs(self, now=None):
        if not self.loki:
            return 0
        now = time.time() if now is None else now
        start = self._log_until - 5          # 少し重ねて読む(重複は Analytics が除く)
        try:
            rows = self.loki.logs(start, now)
            self.errors.pop('loki', None)
        except Exception as e:  # noqa: BLE001 - 取れなくても他は動かす
            self.errors['loki'] = str(e)[:200]
            return 0
        n = 0
        for r in rows:
            lab = r['labels']
            dev = self.dev_of(*[lab.get(k) for k in self.loki_labels]) or self._dev_in_msg(r['msg'])
            if not dev:
                continue
            if self.analytics.record_log(dev, self.devs[dev]['hostname'], r['msg'], r['t'],
                                         lab.get('level') or lab.get('severity')):
                n += 1
                self.sec.on_log(dev, r['msg'], r['t'])
        self._log_until = now
        return n

    def on_syslog(self, ip, msg, t, sev=None):
        """sources.syslog で直接受けた1行(送信元 IP か本文の装置名で装置を決め、Loki の行と同じ流れに入れる)"""
        dev = self.dev_of(ip) or self._dev_in_msg(msg)
        if self.loki_push:      # 設定に無い装置の行も Grafana では見えるように、先に写しを送る
            self.loki_push.add(self.devs[dev]['hostname'] if dev else None, ip, msg, t, sev)
        if not dev:
            self.unknown_syslog[ip] = self.unknown_syslog.get(ip, 0) + 1   # 設定に無い装置から(mgmt_ip を確かめる)
            return False
        if self.analytics.record_log(dev, self.devs[dev]['hostname'], msg, t, sev):
            self.sec.on_log(dev, msg, t)
            return True
        return False

    def poll_zabbix_logs(self, now=None):
        """Zabbix のログ型アイテム・SNMP トラップの履歴(history.get)を、Loki・syslog と同じ流れに入れる"""
        if not self.zbx_logs:
            return 0
        now = time.time() if now is None else now
        try:
            hosts = self._zbx_hosts or self._zabbix_hosts()
            by_id = {v['hostid']: k for k, v in hosts.items()}
            if now - self._zbx_log_items_at > 300:          # アイテムの一覧は 5 分ごとに引き直す
                extra = self.zbx.hosts(self.zbx_log_hosts) if self.zbx_log_hosts else {}
                self._zbx_log_extra = {v['hostid'] for v in extra.values()}
                self._zbx_log_items = self.zbx.log_items(list(by_id) + sorted(self._zbx_log_extra - set(by_id)))
                self._zbx_log_items_at = now
            rows = self.zbx.log_history(self._zbx_log_items, self._zbx_log_until - 5, now) if self._zbx_log_items else []
            self.errors.pop('zabbix_logs', None)
        except Exception as e:  # noqa: BLE001 - 取れなくても他は動かす
            self.errors['zabbix_logs'] = str(e)[:200]
            return 0
        n = 0
        for r in rows:
            msg, senders = self._split_syslog_header(r['msg'])
            # 機器のホストのアイテム → その装置。log_hosts(syslog サーバー等)のアイテム → 行頭の送信元・行の中の IP・装置名
            if r['hostid'] in by_id:
                dev = self.dev_of(by_id[r['hostid']])
            else:
                dev = self.dev_of(*senders[::-1]) or self._dev_in_line(msg)
            if not dev or not msg:
                continue
            if self.analytics.record_log(dev, self.devs[dev]['hostname'], msg, r['t']):
                n += 1
                self.sec.on_log(dev, msg, r['t'])
        self._zbx_log_until = now
        return n

    def log_source(self):
        zl = self.zbx_logs and bool(self._zbx_log_items)
        return '+'.join([x for x, on in (('loki', self.loki), ('syslog', self.syslog), ('zabbix', zl),
                                         ('librenms', self.lnms_logs and not self.errors.get('librenms_logs'))) if on]) or 'none'

    # ── LibreNMS ──
    def _librenms_map(self):
        """LibreNMS の装置を設定の装置に対応づける(ホスト名・sysName・IP)。{device_id: (装置, LibreNMS の装置)}"""
        out = {}
        for d in self.lnms.devices():
            dev = self.dev_of(d['hostname'], d['sysName'], d['ip'])
            if dev:
                out[d['device_id']] = (dev, d)
        self._lnms_devs = {k: v[0] for k, v in out.items()}
        self._lnms_names = {k: v[1]['hostname'] for k, v in out.items()}
        return out

    def poll_librenms_alerts(self, now=None):
        """発報中の警報を読み、新しいものは「警」、消えたもの(解決)は「情」にする"""
        if not self.lnms:
            return
        now = time.time() if now is None else now
        try:
            if not self._lnms_devs:
                self._librenms_map()
            current = self.lnms.alerts()
        except Exception as e:  # noqa: BLE001 - 取れなかったときは「解決」と見なさない
            self.errors['librenms'] = str(e)[:200]
            return
        self.errors.pop('librenms', None)
        cur = set()
        for a in current:
            sev = S.LNMS_SEVERITY.get(a['severity'], 'medium')
            if sev is None:
                continue
            cur.add(a['id'])
            if a['id'] in self._lnms_open:
                continue
            dev = self._lnms_devs.get(a['device_id']) or self.dev_of(a['hostname'])
            host = self.devs[dev]['hostname'] if dev else a['hostname']
            self._lnms_open[a['id']] = {'id': a['id'], 'dev': dev, 'host': host, 'name': a['name'], 'severity': sev,
                                        't': a['t'] or now}
            if a['id'] not in self._lnms_seen:
                self._lnms_seen.add(a['id'])
                self.analytics.fire('librenms_alert', a['id'], dev, None, f"{host}: {a['name']}", now=a['t'] or now,
                                    severity=sev, name=f"LibreNMS: {a['name'][:40]}")
        for aid in list(self._lnms_open):
            if aid not in cur:
                a = self._lnms_open.pop(aid)
                self.snmp.watch.note(a['dev'] or a['host'], a['host'], 'lnms_ok',
                                     f"LibreNMS の警報が解決: {a['name'][:60]}", code='LNMS', now=now)

    def poll_librenms_logs(self, now=None):
        """LibreNMS のイベントログ(装置のダウン・IF の状態変化 等)を、他のログと同じ流れに入れる"""
        if not self.lnms_logs:
            return 0
        now = time.time() if now is None else now
        n = 0
        try:
            if not self._lnms_devs:
                self._librenms_map()
            if not self._lnms_ports_by_id:            # 最初の 1 回は流量の取得より先に来るので、IF 名の表をここで作る
                self._lnms_ports_by_id = {str(e['port_id']): e['name'] for ifs in self.lnms.ports().values()
                                          for e in ifs.values()}
            for did, dev in self._lnms_devs.items():
                for r in self.lnms.eventlog(self._lnms_names.get(did) or did, self._lnms_log_until - 5):
                    msg = r['msg']
                    if r['port_id'] and str(r['port_id']) in self._lnms_ports_by_id:
                        msg = f"{self._lnms_ports_by_id[str(r['port_id'])]} {msg}"
                    if self.analytics.record_log(dev, self.devs[dev]['hostname'], f'LibreNMS: {msg}', r['t'], r['level']):
                        n += 1
                        self.sec.on_log(dev, msg, r['t'])
            self.errors.pop('librenms_logs', None)
        except Exception as e:  # noqa: BLE001
            self.errors['librenms_logs'] = str(e)[:200]
            return 0
        self._lnms_log_until = now
        return n

    def poll_zabbix_problems(self, now=None):
        """未解決の問題を読み、新しいものは「警」、消えたもの(解決)は「情」にする"""
        if not self.zbx:
            return
        now = time.time() if now is None else now
        try:
            hosts = self._zabbix_hosts()
            by_id = {v['hostid']: k for k, v in hosts.items()}
            current = self.zbx.problems(list(by_id))
        except Exception as e:  # noqa: BLE001
            self.errors['zabbix'] = str(e)[:200]
            return                       # 取れなかったときは「解決」と見なさない
        self.errors.pop('zabbix', None)
        cur_ids = set()
        for p in current:
            sev = S.ZBX_SEVERITY.get(p['severity'])
            if not sev:
                continue
            eid = str(p['eventid'])
            cur_ids.add(eid)
            if eid in self._zbx_open:
                continue
            dev = self.dev_of(by_id.get(p['hostid']))
            prob = {'eventid': eid, 'dev': dev, 'host': self.devs[dev]['hostname'] if dev else by_id.get(p['hostid']),
                    'name': p['name'], 'severity': int(p['severity']), 'clock': p['clock'], 'resolved_at': None}
            self._zbx_open[eid] = prob
            self._zbx_hist.append(prob)
            if eid not in self._zbx_seen:
                self._zbx_seen.add(eid)
                self.analytics.fire('zabbix_problem', eid, dev, None, p['name'], now=p['clock'],
                                    severity=sev, name=f"Zabbix: {p['name'][:40]}")
        for eid in list(self._zbx_open):
            if eid not in cur_ids:
                prob = self._zbx_open.pop(eid)
                prob['resolved_at'] = now
                self.snmp.watch.note(prob['dev'] or prob['host'], prob['host'], 'zbx_ok',
                                     f"Zabbix の問題が解決: {prob['name'][:60]}", code='ZBX', now=now)

    def zabbix_judge(self, minutes=60, now=None):
        """Zabbix の問題をまとめ、根本・優先度・根拠・時系列を付ける(未解決は時刻によらず全部、解決済みは期間内)"""
        from . import zabbix_judge as ZJ
        now = time.time() if now is None else now
        start = now - minutes * 60
        probs = [p for p in self._zbx_hist if not p['resolved_at'] or p['resolved_at'] >= start]
        links = [(ln['a'], ln['b']) for ln in self.cfg['links']]
        return ZJ.correlate([dict(p) for p in probs], links, now=now)

    def _zabbix_hosts(self):
        names = [d.get('zabbix_host') or d['hostname'] for d in self.devs.values()]
        # 名前が Zabbix のホスト名と合わない装置は、管理 IP で引く(設定画面が作る SW1 等の名前でもつながる)
        ips = [d.get('mgmt_ip') for d in self.devs.values() if d.get('mgmt_ip') and d.get('snmp', True) is not False]
        self._zbx_hosts = self.zbx.hosts(names, ips)
        return self._zbx_hosts

    # ── 1回分の状態(短時間キャッシュ) ──
    def snapshot(self, window=60):
        window = max(10, min(int(window), 3600))
        with self._lock:
            c = self._cache.get(window)
            if c and time.time() - c[0] < 3:
                return c[1]
        snap = self._build(window)
        with self._lock:
            self._cache[window] = (time.time(), snap)
        return snap

    def _build(self, window):
        now = time.time()
        rates, oper, up, counters, zitems = {}, {}, {}, {}, {}
        if self.prom:
            try:
                rates = self.prom.rates(window)
                oper = self.prom.oper_status()
                up = self.prom.targets_up()
                counters = self.prom.counters()
                self.errors.pop('prometheus', None)
            except Exception as e:  # noqa: BLE001
                self.errors['prometheus'] = str(e)[:200]
        zavail = {}
        if self.zbx:
            try:
                hosts = self._zabbix_hosts()
                zi = self.zbx.interface_items([h['hostid'] for h in hosts.values()])
                try:
                    zm = self.zbx.host_metrics([h['hostid'] for h in hosts.values()])
                except Exception:  # noqa: BLE001
                    zm = {}          # CPU・メモリが無いテンプレートでも流量は出す
                for hname, h in hosts.items():
                    dev = self.dev_of(hname)
                    if dev:
                        zitems[dev] = zi.get(h['hostid'], {})
                        zavail[dev] = h['available']
                        if h['hostid'] in zm:
                            self._zbx_metrics[dev] = zm[h['hostid']]
                self.errors.pop('zabbix', None)
            except Exception as e:  # noqa: BLE001
                self.errors['zabbix'] = str(e)[:200]

        litems, lavail = {}, {}
        if self.lnms:
            try:
                m = self._librenms_map()
                ports = self.lnms.ports()
                for did, (dev, d) in m.items():
                    litems[dev] = ports.get(did, {})
                    lavail[dev] = d['up']
                self._lnms_ports_by_id = {str(e['port_id']): e['name'] for ifs in ports.values() for e in ifs.values()}
                if now - self._lnms_cpu_at > 60:          # CPU は 1 分ごと(装置ごとに問い合わせるので)
                    for did, (dev, _d) in m.items():
                        try:
                            c = self.lnms.cpu(did)
                        except Exception:  # noqa: BLE001
                            c = None
                        if c is not None:
                            self._lnms_metrics[dev] = {'cpu': c}
                    self._lnms_cpu_at = now
                self.errors.pop('librenms', None)
            except Exception as e:  # noqa: BLE001
                self.errors['librenms'] = str(e)[:200]

        legacy = {}
        if self.legacy.enabled():
            legacy = self.legacy.rates(now)
            for k in ('mrtg', 'cacti', 'cacti_db'):
                if k in self.legacy.errors:
                    self.errors[k] = self.legacy.errors[k]
                else:
                    self.errors.pop(k, None)
            self.notes.update(self.legacy.notes)

        sn = self.snmp.traffic_snapshot(window) if self.snmp.traffic_on else {'rates': {}, 'oper': {}, 'counters': {}, 'lost': {}}

        def end_rate(dev, ifn):
            """(in_bps, out_bps, 取得元)。既定は Prometheus → Zabbix → LibreNMS → SNMP 直接 → MRTG / Cacti の順
            (sources.rate_order で変えられる)"""
            n = norm_if(ifn)
            for src in self.rate_order:
                if src == 'prometheus':
                    k = (self.devs[dev].get('mgmt_ip'), n)
                    if k in rates and (rates[k][0] is not None or rates[k][1] is not None):
                        return rates[k][0], rates[k][1], 'prometheus'
                elif src in ('zabbix', 'librenms'):
                    z = (zitems if src == 'zabbix' else litems).get(dev, {}).get(n)
                    if z and ('in_bps' in z or 'out_bps' in z):
                        return z.get('in_bps'), z.get('out_bps'), src
                elif src == 'snmp':
                    sr = sn['rates'].get((dev, n))
                    if sr and (sr[0] is not None or sr[1] is not None):
                        return sr[0], sr[1], 'snmp'
                elif src in ('legacy', 'mrtg', 'cacti'):
                    lg = legacy.get((dev, n))
                    if lg:
                        return lg[0], lg[1], lg[2]
            return None, None, None

        # 検知経路
        seen = {}

        def note(src, dev, ifn, t, st):
            if dev and ifn:
                k = (src, dev, norm_if(ifn))
                if k not in seen or t >= seen[k][0]:
                    seen[k] = (t, st)
        for r in self.analytics.logs_between(now - 3600, now):
            ev = parse_log_link_event(r['msg'])
            if ev:
                note('SYSLOG', r['dev'], ev[0], r['t'], ev[1])
        for e in traps.snapshot():
            note('TRAP', self.dev_of(e['host'], e['src_ip']), e['iface'], e['t'], e['state'])
        for (inst, ifn), st in oper.items():
            note('POLL', self.dev_of(inst), ifn, now, st)
        for dev, ifs in zitems.items():
            for ifn, z in ifs.items():
                if z.get('oper'):
                    note('POLL', dev, ifn, now, z['oper'])
        for dev, ifs in litems.items():
            for ifn, z in ifs.items():
                if z.get('oper'):
                    note('POLL', dev, ifn, now, z['oper'])
        for (dev, ifn), st in sn['oper'].items():
            note('POLL', dev, ifn, now, st)
        # trap は UDP なので linkUp を取りこぼすことがある。それで「down」が残り続けないよう、
        # linkDown から trap_stale_after 秒以上たっても POLL(いまの状態の読み取り)が up なら、その trap の down は捨てる。
        # 新しい linkDown(POLL の更新が追いついていない間)は、そのまま down とする。POLL が無いときも捨てない。
        # 一度捨てた linkDown は覚えておき、あとで POLL が取れなくなっても(応答なし)down に戻さない。
        # それより新しい linkDown が届いたら、そちらは改めて判定する
        for (src, dev, ifn), (t, st) in list(seen.items()):
            if src == 'TRAP' and st == 'down':
                poll = seen.get(('POLL', dev, ifn))
                if self._stale_traps.get((dev, ifn)) == t or (
                        poll and poll[1] == 'up' and now - t >= self.trap_stale_after):
                    self._stale_traps[(dev, ifn)] = t
                    del seen[(src, dev, ifn)]
        lost = dict(sn['lost'])
        for inst, ok in up.items():
            d = self.dev_of(inst)
            if d and not ok:
                lost[d] = inst
        for d, av in zavail.items():
            if av is False:
                lost.setdefault(d, self.devs[d].get('mgmt_ip') or self.devs[d].get('zabbix_host') or d)
        for d, av in lavail.items():
            if av is False:
                lost.setdefault(d, self.devs[d].get('mgmt_ip') or self.devs[d].get('librenms_host') or d)

        links = []
        for ln in self.cfg['links']:
            a, b, ia, ib = ln['a'], ln['b'], ln['a_if'], ln['b_if']
            a_in, a_out, sa = end_rate(a, ia)
            b_in, b_out, sb = end_rate(b, ib)
            ab = a_out if a_out is not None else (b_in or 0.0)
            ba = b_out if b_out is not None else (a_in or 0.0)
            used = {s for s in (sa, sb) if s}
            ev = {k: None for k in EVIDENCE_ORDER}
            for src in ('SYSLOG', 'TRAP', 'POLL'):
                states = [seen[(src, d, norm_if(i))][1] for d, i in ((a, ia), (b, ib)) if (src, d, norm_if(i)) in seen]
                if states:
                    ev[src] = 'down' if 'down' in states else 'up'
            lost_ends = [d for d in (a, b) if d in lost]
            if lost_ends and ev['POLL'] != 'down':
                ev['POLL'] = 'lost'
            down_sources = [k for k in EVIDENCE_ORDER if ev[k] == 'down']
            down = bool(down_sources)
            # 速度: 設定 → Zabbix の IF の Speed(両端の小さい方)→ 既定
            zsp = [x for x in ((zitems.get(a, {}).get(norm_if(ia)) or {}).get('speed'),
                               (zitems.get(b, {}).get(norm_if(ib)) or {}).get('speed'),
                               (litems.get(a, {}).get(norm_if(ia)) or {}).get('speed'),
                               (litems.get(b, {}).get(norm_if(ib)) or {}).get('speed')) if x]
            speed = float((ln.get('speed') if ln.get('speed_set', True) else None) or (min(zsp) if zsp else 0)
                          or ln.get('speed') or self.cfg['link_speed_bps'])
            util = max(ab, ba) / speed if speed else 0.0
            key = (a, b)
            al = [x for x in self.analytics.alerts_between(now - window, now) if x['src'] in (a, b) or x['dst'] in (a, b)]
            links.append({
                'a': a, 'b': b, 'iface_a': ia, 'iface_b': ib, 'down': down, 'evidence': ev,
                'down_sources': down_sources, 'lost': [self.devs[d]['hostname'] for d in lost_ends],
                'host_a': self.devs[a]['hostname'], 'host_b': self.devs[b]['hostname'],
                'type_a': self.devs[a]['type'], 'type_b': self.devs[b]['type'],
                'ab_bps': round(ab), 'ba_bps': round(ba), 'util': util,
                'util_ab': ab / speed if speed else 0.0, 'util_ba': ba / speed if speed else 0.0,
                'flows_ok': 0, 'flows_ng': 0,
                'alerts': [{'rule': x['rule'], 'name': x['name'], 'severity': x['severity'], 't': x['t']} for x in al[-5:]],
                'state': 'lost' if lost_ends and not down else classify(util, down),
                'source': '+'.join(sorted(used)) if used else 'none',
                'series': self._series(key),
            })
        unreachable = [{'id': d, 'hostname': self.devs[d]['hostname'], 'instance': inst} for d, inst in lost.items()]
        return {'now': now, 'window': window, 'links': links, 'unreachable': unreachable,
                'oper': oper, 'zitems': zitems, 'litems': litems, 'counters': counters,
                'snmp_oper': sn['oper'], 'snmp_counters': sn['counters'],
                'sources_used': sorted({x for ln in links for x in ln['source'].split('+') if x != 'none'})}

    def _series(self, key, step=60):
        h = list(self.hist.get(key, ()))
        out, last = [], None
        for t, v in h:
            if last is None or t - last >= step:
                out.append(round(v))
                last = t
        return out[-60:]

    # ── 定期処理(ログ取り込み・アラート判定・履歴) ──
    def poll_valhalla_alerts(self):
        """⑤ ヴァルハラで発報中の警報を取り込む"""
        if not self.prom:
            return
        try:
            skip = set()
            if self.active.get('probes'):
                skip.add('ValhallaProbeFailed')      # 能動監視の失敗は poll_active が「警」にする
            if self.active.get('bgp'):
                skip.add('CiscoBgpPeerDown')         # BGP 隣接断も同じ
            self.valhalla_alerts.run(V.firing_alerts(self.prom.url), self.analytics, self.dev_of, skip=skip)
            self.errors.pop('valhalla_alerts', None)
        except Exception as e:  # noqa: BLE001
            self.errors['valhalla_alerts'] = str(e)[:200]

    # ── 能動監視と BGP(ヴァルハラから) ──
    ACTIVE_WARN = {'loss': 0.2, 'jitter_ms': 30, 'dns_ms': 500, 'http_ms': 1000, 'cert_days': 30}
    MODULE_JA = {'icmp': 'ping', 'dns': 'DNS', 'tls_expiry': '証明書', 'tls_verify': '証明書の検証',
                 'http': 'HTTP', 'tcp': 'TCP'}

    @classmethod
    def module_ja(cls, m):
        for k, v in cls.MODULE_JA.items():
            if m == k or m.startswith(k + '_') or m.startswith(k):
                return v
        return m

    @classmethod
    def probe_issues(cls, p):
        """1 行の能動監視の結果から、気になる点を返す([('crit'|'warn', 文)])"""
        w = cls.ACTIVE_WARN
        out = []
        if not p.get('success'):
            if p['module'].startswith('tls_verify'):
                out.append(('warn', '証明書の検証に失敗(期限・名前・信頼できない CA のどれか)'))
            else:
                out.append(('crit', f"{cls.module_ja(p['module'])} が失敗"))
        if p.get('loss') is not None and w['loss'] < p['loss'] < 1:
            out.append(('warn', f"ロス {p['loss'] * 100:.0f}%(5分)"))
        if p.get('jitter_ms') is not None and p['jitter_ms'] > w['jitter_ms']:
            out.append(('warn', f"揺らぎ {p['jitter_ms']:.0f}ms"))
        if p.get('dns_ms') is not None and p['dns_ms'] > w['dns_ms']:
            out.append(('warn', f"名前解決 {p['dns_ms']:.0f}ms"))
        if p.get('http_ms') is not None and p['http_ms'] > w['http_ms']:
            out.append(('warn', f"応答 {p['http_ms'] / 1000:.1f}秒"))
        if p.get('http_code') and p['http_code'] >= 400:
            out.append(('warn', f"HTTP {int(p['http_code'])}"))
        if p.get('cert_days') is not None and p['module'].startswith('tls_expiry'):
            if p['cert_days'] <= 0:
                out.append(('crit', '証明書の期限切れ'))
            elif p['cert_days'] < w['cert_days']:
                out.append(('warn', f"証明書の残り {p['cert_days']:.0f} 日"))
        return out

    def poll_active(self, now=None):
        """ヴァルハラから能動監視(blackbox)と BGP の隣接を読み、変化を「警」「情」にする"""
        if not self.prom:
            return
        now = time.time() if now is None else now
        try:
            probes = self.prom.probes()
            bgp = self.prom.bgp_peers()
            self.errors.pop('active', None)
        except Exception as e:  # noqa: BLE001
            self.errors['active'] = str(e)[:200]
            return
        self.active = {'probes': probes, 'bgp': bgp, 't': now}
        H = lambda d: (self.devs.get(d) or {}).get('hostname', d)  # noqa: E731
        for p in probes:
            if p['module'].startswith('tls_verify'):
                continue                    # 検証の失敗は「注」(状態ボード)で見せる。ヴァルハラの警報も来る
            k = (p['instance'], p['module'])
            dev = self.dev_of(p.get('device'), p['instance']) or p.get('device') or None
            was = self._prev_probe.get(k)
            if was is not None and was and not p['success']:
                self.analytics.fire('probe_fail', '|'.join(k), dev, None,
                                    f"{p['name']} ({p['instance']}) の {self.module_ja(p['module'])} 監視が失敗", now=now)
            elif was is False and p['success']:
                self.snmp.watch.note(dev or p['instance'], H(dev) if dev else p['name'], 'probe_ok',
                                     f"{p['name']} の {self.module_ja(p['module'])} が戻った", code='PROBE', now=now)
            self._prev_probe[k] = p['success']
        for b in bgp:
            k = (b['instance'], b['peer'])
            dev = self.dev_of(b['router'], b['instance'])
            peer = self.dev_of(b['peer'])
            was = self._prev_bgp.get(k)
            if was and not b['established']:
                self.analytics.fire('bgp_down', '|'.join(k), dev, peer,
                                    f"{b['router'] or b['instance']} の BGP 隣接 {b['peer']} (AS {b['remote_as']}) が "
                                    f"Established でない(state {b['state']})", now=now)
            elif was is False and b['established']:
                self.snmp.watch.note(dev or b['instance'], H(dev) if dev else b['router'], 'bgp_up',
                                     f"BGP 隣接 {b['peer']} (AS {b['remote_as']}) が Established に戻った", code='BGP', now=now)
            self._prev_bgp[k] = b['established']

    def tick(self):
        self.poll_logs()
        self.poll_zabbix_problems()
        self.poll_zabbix_logs()
        self.poll_librenms_alerts()
        self.poll_librenms_logs()
        self.poll_active()
        self.poll_valhalla_alerts()
        snap = self.snapshot(60)
        now = snap['now']
        for ln in snap['links']:
            key = (ln['a'], ln['b'])
            self.hist[key].append((now, ln['ab_bps'] + ln['ba_bps']))
            was = self._prev_down.get(key)
            if ln['down'] and not was:
                self.analytics.fire('link_down', f"{ln['a']}|{ln['iface_a']}", ln['a'], ln['b'],
                                    f"{ln['host_a']} {ln['iface_a']} ⇄ {ln['host_b']} {ln['iface_b']} が down "
                                    f"(検知: {' / '.join(ln['down_sources'])})", now=now)
            elif was and not ln['down']:      # 復旧は「情」
                self.snmp.watch.note(ln['a'], ln['host_a'], 'link_up',
                                     f"{ln['iface_a']} ⇄ {ln['host_b']} {ln['iface_b']}", code='LINK', now=now)
            self._prev_down[key] = ln['down']
        # ヴァルハラの取得で応答しなくなった装置は「警」、戻ったら「情」
        cur = {u['id']: u for u in snap['unreachable']}
        for d, u in cur.items():
            if d not in self._prev_lost:
                self.analytics.fire('snmp_lost', d, d, None, f"{u['hostname']} が SNMP に応答しない({u['instance']})", now=now)
        for d in self._prev_lost - set(cur):
            if d in self.devs:
                self.snmp.watch.note(d, self.devs[d]['hostname'], 'snmp_ok', 'SNMP の応答が戻った', code='SNMP', now=now)
        self._prev_lost = set(cur)
        return snap

    def start(self):
        if self.syslog:
            try:
                self.syslog.start()
            except OSError as e:
                self.errors['syslog'] = f'syslog の受け口 {self.syslog.addr[0]}:{self.syslog.addr[1]} を開けません: {e}'
                self.syslog = None
                self.loki_push = None
        if self.loki_push:
            self.loki_push.start()
        spec = (self.cfg.get('sources') or {}).get('snmp_trap', {}).get('listen')
        if spec:
            try:
                traps.start(spec)
            except OSError as e:
                self.errors['snmp_trap'] = str(e)

        def loop():
            while not self._stop.is_set():
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001
                    self.errors['tick'] = str(e)[:200]
                self._stop.wait(float(self.cfg['poll_interval']))
        threading.Thread(target=loop, daemon=True, name='cvs-collector').start()
        self.snmp.start()
        self.sec.start()

    def stop(self):
        self._stop.set()
        if self.syslog:
            self.syslog.stop()
        if self.loki_push:
            self.loki_push.stop()
        self.snmp.stop()
        self.sec.stop()

    # ── 画面向けのまとめ ──
    def hosts(self):
        snap = self.snapshot(60)
        peers = defaultdict(set)
        for ln in self.cfg['links']:
            peers[ln['a']].add(ln['b'])
            peers[ln['b']].add(ln['a'])
        out = []
        for d in self.devs.values():
            ifs = []
            for i in d['interfaces']:
                if not i.get('ip'):
                    continue
                k = (d.get('mgmt_ip'), norm_if(i['name']))
                sk = (d['id'], norm_if(i['name']))
                st = (snap['oper'].get(k) or (snap['zitems'].get(d['id'], {}).get(norm_if(i['name'])) or {}).get('oper')
                      or (snap['litems'].get(d['id'], {}).get(norm_if(i['name'])) or {}).get('oper')
                      or snap['snmp_oper'].get(sk))
                cin, cout = snap['counters'].get(k) or snap['snmp_counters'].get(sk, (0, 0))
                ifs.append({'name': i['name'], 'ip': i['ip'], 'prefix': int(i['prefix']), 'desc': i.get('desc', ''),
                            'up': st != 'down', 'in_bytes': cin, 'out_bytes': cout})
            if ifs:
                out.append({'id': d['id'], 'hostname': d['hostname'], 'type': d['type'], 'interfaces': ifs,
                            'peers': sorted(peers[d['id']]),
                            'cpu': self.snmp.cpu_of(d['id']) if self.snmp.cpu_of(d['id']) is not None
                            else (self._zbx_metrics.get(d['id']) or {}).get('cpu',
                                                                             (self._lnms_metrics.get(d['id']) or {}).get('cpu')),
                            'mem': (self._zbx_metrics.get(d['id']) or {}).get('mem')})
        return out

    ADDON_SOURCES = ('zabbix', 'librenms')

    def addons(self):
        """読むだけでつないでいる既存の監視(['zabbix', 'librenms'] のうち使っているもの)"""
        return [k for k, on in (('zabbix', self.zbx), ('librenms', self.lnms)) if on]

    def mode(self):
        """native(自分で集める)/ zabbix(アドオン: 既存の Zabbix・LibreNMS を読むだけ)/ both。
        設定の mode が優先、無ければデータ元から決める('addon' は 'zabbix' と同じ扱い)"""
        m = str(self.cfg.get('mode') or '').lower()
        if m == 'addon':
            return 'zabbix'
        if m in ('native', 'zabbix', 'both'):
            return m
        src = self.cfg.get('sources') or {}
        others = any(v for k, v in src.items() if k not in self.ADDON_SOURCES + ('rate_order',))
        if self.addons():
            return 'both' if others else 'zabbix'
        return 'native'

    def health(self, window=300):
        now = time.time()
        snap = self.snapshot(60)
        rank = {'ok': 0, 'warn': 1, 'crit': 2}
        cats = []
        H = lambda d: self.devs.get(d, {}).get('hostname', d)  # noqa: E731
        links, unreachable = snap['links'], snap['unreachable']
        al = self.analytics.alerts_between(now - window, now)
        # Zabbix の問題は、解決するまで数える(以前は出た直後の 5 分だけ)
        zp = [{'severity': S.ZBX_SEVERITY.get(p['severity'], 'warning'), 'src': p['dev'] or p['host'], 'detail': p['name']}
              for p in sorted(self._zbx_open.values(), key=lambda p: p['clock'])]
        lp = sorted(self._lnms_open.values(), key=lambda a: a['t'])
        down = [f"{x['host_a']} ⇄ {x['host_b']}" for x in links if x['down']]
        bgp = self.active.get('bgp') or []
        bgp_bad = [b for b in bgp if not b['established']]
        bgp_flap = [b for b in bgp if b['established'] and b.get('flaps', 0) >= 3]
        st = ('crit' if down or unreachable or bgp_bad or any(a['severity'] == 'high' for a in zp + lp)
              else 'warn' if zp or lp or bgp_flap else 'ok')
        summ = []
        if bgp_bad:
            summ.append(f'BGP 断 {len(bgp_bad)}')
        if bgp_flap:
            summ.append(f'BGP フラップ {len(bgp_flap)}')
        if down:
            summ.append(f'リンク断 {len(down)}本')
        if unreachable:
            summ.append(f'応答なし {len(unreachable)}台')
        if zp:
            summ.append(f'Zabbix の問題 {len(zp)}件')
        if lp:
            summ.append(f'LibreNMS の警報 {len(lp)}件')
        cats.append({'key': 'network', 'label': 'ネットワーク', 'state': st,
                     'summary': ' ・ '.join(summ) if summ else (f'リンク {len(links)}本 すべて up'
                                                              + (f' ・ BGP {len(bgp)} 隣接' if bgp else '')),
                     'unreachable': unreachable,
                     'details': ([f"応答なし: {u['hostname']} ({u['instance']})" for u in unreachable]
                                 + [f'断: {x}' for x in down][:5]
                                 + [f"検知: {x['host_a']} ⇄ {x['host_b']} = {' / '.join(x['down_sources'])}"
                                    for x in links if x['down']][:3]
                                 + [f"BGP 断: {b['router'] or b['instance']} → {b['peer']} (AS {b['remote_as']}) state {b['state']}"
                                    for b in bgp_bad][:3]
                                 + [f"BGP フラップ: {b['router'] or b['instance']} → {b['peer']} 15分で {b['flaps']} 回"
                                    for b in bgp_flap][:2]
                                 + [f"Zabbix: {H(a['src'])} {a['detail'][:60]}" for a in zp[-3:]]
                                 + [f"LibreNMS: {a['host']} {a['name'][:60]}" for a in lp[-3:]])[:6],
                     'bgp': {'peers': len(bgp), 'down': len(bgp_bad), 'flapping': len(bgp_flap)}})
        peak = max(links, key=lambda x: x['util'], default=None)
        pu = peak['util'] if peak else 0.0
        st = 'crit' if pu >= UTIL_CRIT else 'warn' if pu >= UTIL_WARN else 'ok'
        cats.append({'key': 'traffic', 'label': 'トラフィック', 'state': st,
                     'summary': f'最大使用率 {pu * 100:.1f}%' + (f" ・ 取得元 {'+'.join(DISPLAY_NAME.get(x, x) for x in snap['sources_used'])}"
                                                            if snap['sources_used'] else ' ・ 取得元なし'),
                     'details': [f"最大使用率 {pu * 100:.1f}% ({peak['host_a']} ⇄ {peak['host_b']})"] if peak else []})
        sec = [a for a in al if a['source'] in ('IDS', 'FW', 'DARKNET', 'SENSOR')]
        cats.append({'key': 'security', 'label': 'セキュリティ',
                     'state': 'crit' if any(a['severity'] == 'high' for a in sec) else 'warn' if sec else 'ok',
                     'summary': f'アラート {len(sec)}件' if sec else 'アラートなし',
                     'details': [f"{a['name']}: {a['detail'][:70]}" for a in sec[-4:]]})
        logs = self.analytics.logs_between(now - window, now)
        bad = [x for x in logs if not RECOVERY.search(x['msg'])]
        err = [x for x in bad if x['sev'] <= 3]
        warn = [x for x in bad if x['sev'] == 4]
        flaps = [a for a in al if a['rule'] in FLAP_RULE_IDS]
        st = 'crit' if err else 'warn' if (warn or flaps) else 'ok'
        log_src = self.log_source()
        cats.append({'key': 'syslog', 'label': 'syslog', 'state': st, 'source': log_src,
                     'source_error': (self.errors.get('loki') or self.errors.get('syslog') or self.errors.get('zabbix_logs')
                                      or self.errors.get('librenms_logs')),
                     'summary': (f'error以上 {len(err)} ・ warning {len(warn)} ・ 全 {len(logs)}件'
                                 + (f' ・ フラップ {len(flaps)}件' if flaps else '')),
                     'details': ([f"フラップ {H(a['src'])}: {a['name']} ({a['detail'][:60]})" for a in flaps[-3:]]
                                 + [f"{x['host']}: {x['msg'][:90]}" for x in (err + warn)[-4:]])[:5],
                     'flaps': len(flaps)})
        probes = self.active.get('probes') or []
        if probes:                  # 能動監視(ヴァルハラの blackbox)。無ければ観点ごと出さない
            iss = [(p, lv, t) for p in probes for lv, t in self.probe_issues(p)]
            st = 'crit' if any(lv == 'crit' for _p, lv, _t in iss) else 'warn' if iss else 'ok'
            ok_n = sum(1 for p in probes if not self.probe_issues(p))
            cats.append({'key': 'active', 'label': '能動監視', 'state': st, 'source': 'valhalla',
                         'summary': f'{ok_n}/{len(probes)} 正常' + (f' ・ 問題 {len(iss)}件' if iss else ''),
                         'details': [f"{p['name']}: {t}" for p, _lv, t in
                                     sorted(iss, key=lambda x: x[1] != 'crit')][:5]})
        edge = self.sec.edge.health()
        if edge:                    # エッジ監視(CDN)。宛先が無ければ観点ごと出さない
            cats.append(edge)
        overall = max((c['state'] for c in cats), key=lambda v: rank[v])
        metrics = '+'.join(snap['sources_used']) or ('prometheus' if self.prom else 'zabbix' if self.zbx
                                                     else 'librenms' if self.lnms else 'none')
        return {'overall': overall, 'categories': cats, 'window': window, 'now': now, 'mode': self.mode(),
                'addons': self.addons(),
                # つながらないアドオン(API の失敗が続いているもの)。画面のモード表示に ✕ を付ける
                'addons_down': [k for k in self.addons() if self.errors.get(k)],
                'sources': {'metrics': metrics, 'logs': log_src}, 'errors': dict(self.errors)}

    def logs(self, since=0, limit=30):
        now = time.time()
        start = since if since > 0 else now - 300
        rows = [r for r in self.analytics.logs_between(start, now) if r['t'] > since]
        return [{'t': r['t'], 'dev': r['dev'], 'host': r['host'], 'sev': r['sev'],
                 'recovery': bool(RECOVERY.search(r['msg'])), 'msg': r['msg'][:200]}
                for r in rows][-max(1, min(int(limit), 200)):]
