"""
データの取り込み口: Prometheus(snmp_exporter・gnmic)/ Loki / Zabbix / LibreNMS

どれも標準ライブラリの urllib だけで叩く(追加の依存を増やさない)。監視基盤は同じ構内に
あることが多いので、既定ではプロキシを通さない(sources.<name>.use_proxy: true で通す)。
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from .link_evidence import norm_if


def _opener(use_proxy=False):
    return urllib.request.build_opener() if use_proxy else urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _get_json(url, timeout, use_proxy=False, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with _opener(use_proxy).open(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


# ── Prometheus ─────────────────────────────────────────
# gnmic(prometheus 出力)が公開するメトリクス名。パス /interfaces/interface/state/... の
# "/" と "-" が "_" になる。装置は source ラベル(gnmic の target、"IP:ポート")、IF は interface_name。
GNMIC_IN = 'interfaces_interface_state_counters_in_octets'
GNMIC_OUT = 'interfaces_interface_state_counters_out_octets'
GNMIC_OPER = 'interfaces_interface_state_oper_status'


class Prometheus:
    """Prometheus から流量・IF の状態・収集できているかを読む。

    flavor(どの集め方の値を読むか):
      snmp   snmp_exporter(if_mib)。job のメトリクス ifHCIn/OutOctets・ifOperStatus、ラベル instance・ifName
      gnmic  gnmic の prometheus 出力(gNMI の OpenConfig)。gnmic_job のメトリクス
             interfaces_interface_state_counters_in/out_octets・…_oper_status、ラベル source・interface_name。
             oper-status は文字列なので gnmic 側で strings-as-labels: true にする(oper_status="UP" が付く)。
             状態の切り替わりを正しく拾うため export-timestamps: true も付ける
      both   両方読む。同じ装置・IF は snmp を優先し、無いところを gnmic で埋める
    装置は instance / source の IP(ポートを外したもの)で、設定の devices[].mgmt_ip と突き合わせる。
    """

    def __init__(self, url, job='snmp', timeout=3.0, use_proxy=False, flavor='snmp',
                 gnmic_job='gnmic', gnmic_prefix='', probe_job='blackbox', **_):
        self.url, self.job, self.timeout, self.use_proxy = url.rstrip('/'), job, timeout, use_proxy
        self.probe_job = probe_job
        self.flavor = (flavor or 'snmp').lower()
        if self.flavor not in ('snmp', 'gnmic', 'both'):
            raise ValueError(f'sources.prometheus.flavor は snmp / gnmic / both のどれか: {flavor}')
        self.gnmic_job = gnmic_job
        p = (gnmic_prefix.rstrip('_') + '_') if gnmic_prefix else ''
        self.g_in, self.g_out, self.g_oper = p + GNMIC_IN, p + GNMIC_OUT, p + GNMIC_OPER

    @property
    def use_snmp(self):
        return self.flavor in ('snmp', 'both')

    @property
    def use_gnmic(self):
        return self.flavor in ('gnmic', 'both')

    def query(self, q):
        d = _get_json(self.url + '/api/v1/query?' + urllib.parse.urlencode({'query': q}), self.timeout, self.use_proxy)
        if d.get('status') != 'success':
            raise RuntimeError(d.get('error') or 'query failed')
        return d['data']['result']

    def _by_if(self, q, conv=float, dev_label='instance', if_label='ifName'):
        out = {}
        for row in self.query(q):
            m = row.get('metric', {})
            if dev_label in m and if_label in m:
                try:
                    out[(m[dev_label].split(':')[0], norm_if(m[if_label]))] = conv(row['value'][1])
                except (TypeError, ValueError):
                    pass
        return out

    def _g_one(self, metric):
        """装置・IF ごとに 1 本にまとめる。/state をまとめて購読すると、カウンタにも oper_status 等の
        ラベルが付き、状態が変わるたびに系列が分かれる(古い方も expiration まで残る)。max で 1 本に
        してから rate を取る(subquery)ので、分かれ目でも流量が途切れず、2 重にも数えない"""
        return f'max by (source, interface_name) ({metric}{{job="{self.gnmic_job}"}})'

    def _g_by_if(self, q, conv=float):
        return self._by_if(q, conv, 'source', 'interface_name')

    @staticmethod
    def _merge(first, second):
        out = dict(second)
        out.update(first)
        return out

    def _pair(self, snmp_in, snmp_out, g_in, g_out, default=None):
        rin, rout = {}, {}
        if self.use_snmp:
            rin, rout = snmp_in(), snmp_out()
        if self.use_gnmic:
            gi, go = g_in(), g_out()
            keys = set(gi) | set(go)
            # 同じ装置・IF が snmp で取れていれば、snmp の組をそのまま使う
            keys -= set(rin) | set(rout)
            rin = self._merge(rin, {k: gi[k] for k in keys if k in gi})
            rout = self._merge(rout, {k: go[k] for k in keys if k in go})
        return {k: (rin.get(k, default), rout.get(k, default)) for k in set(rin) | set(rout)}

    def rates(self, window_s=60):
        """{(instance, if): (in_bps, out_bps)}"""
        w = f'{max(60, int(window_s))}s'
        sel = f'{{job="{self.job}"}}'
        return self._pair(lambda: self._by_if(f'rate(ifHCInOctets{sel}[{w}]) * 8'),
                          lambda: self._by_if(f'rate(ifHCOutOctets{sel}[{w}]) * 8'),
                          lambda: self._g_by_if(f'rate({self._g_one(self.g_in)}[{w}:15s]) * 8'),
                          lambda: self._g_by_if(f'rate({self._g_one(self.g_out)}[{w}:15s]) * 8'))

    def counters(self):
        sel = f'{{job="{self.job}"}}'
        return self._pair(lambda: self._by_if(f'ifHCInOctets{sel}'),
                          lambda: self._by_if(f'ifHCOutOctets{sel}'),
                          lambda: self._g_by_if(self._g_one(self.g_in)),
                          lambda: self._g_by_if(self._g_one(self.g_out)), default=0)

    def oper_status(self):
        """{(instance, if): 'up'|'down'}(IF-MIB 1=up、2=down・7=lowerLayerDown。OpenConfig は UP / DOWN・
        LOWER_LAYER_DOWN。それ以外は判定に使わない)"""
        out = {}
        if self.use_gnmic:
            # 状態が変わると、古い oper_status の系列も gnmic の expiration まで残る。系列ごとの
            # 最後の時刻(gnmic の export-timestamps: true で gNMI の通知時刻)が新しい方を採る
            m = f'{self.g_oper}{{job="{self.gnmic_job}"}}'
            q = f'topk by (source, interface_name) (1, timestamp({m}) and ({m} == 1))'
            for row in self.query(q):
                m = row.get('metric', {})
                st = (m.get('oper_status') or '').upper()
                if 'source' in m and 'interface_name' in m:
                    k = (m['source'].split(':')[0], norm_if(m['interface_name']))
                    if st == 'UP':
                        out[k] = 'up'
                    elif st in ('DOWN', 'LOWER_LAYER_DOWN'):
                        out[k] = 'down'
        if self.use_snmp:
            for k, v in self._by_if(f'ifOperStatus{{job="{self.job}"}}', lambda x: int(float(x))).items():
                if v == 1:
                    out[k] = 'up'
                elif v in (2, 7):
                    out[k] = 'down'
        return out

    def probes(self):
        """能動監視(blackbox_exporter)の結果。宛先(instance)とモジュールごとに 1 行。

        ヴァルハラ側の job(既定 blackbox)の probe_success を軸に、ping の往復・ロス・揺らぎ(5 分)、
        DNS の遅延、証明書の残り日数、HTTP の応答時間と状態コードを足す。blackbox が無ければ空。"""
        j = self.probe_job
        rows = {}

        def each(q):
            for r in self.query(q):
                m = r.get('metric', {})
                k = (m.get('instance', ''), m.get('module', ''))
                yield k, m, float(r['value'][1])

        for k, m, v in each(f'probe_success{{job="{j}"}}'):
            rows[k] = {'instance': k[0], 'module': k[1], 'name': m.get('probe_name') or k[0],
                       'device': m.get('device') or '', 'success': v == 1}
        if not rows:
            return []
        extra = (
            ('seconds', f'probe_duration_seconds{{job="{j}"}}', 1),
            ('rtt_ms', f'probe_icmp_duration_seconds{{job="{j}",phase="rtt"}}', 1000),
            ('loss', f'1 - avg_over_time(probe_success{{job="{j}",module=~"icmp.*"}}[5m])', 1),
            ('jitter_ms', f'stddev_over_time(probe_icmp_duration_seconds{{job="{j}",phase="rtt"}}[5m])', 1000),
            ('dns_ms', f'sum without (phase) (probe_dns_duration_seconds{{job="{j}"}})', 1000),   # DNS サーバーの応答
            ('http_ms', f'sum without (phase) (probe_http_duration_seconds{{job="{j}"}})', 1000),
            ('http_code', f'probe_http_status_code{{job="{j}"}}', 1),
            ('cert_days', f'(probe_ssl_earliest_cert_expiry{{job="{j}"}} - time()) / 86400', 1),
        )
        for key, q, mul in extra:
            for k, _m, v in each(q):
                if k in rows:
                    rows[k][key] = round(v * mul, 3)
        return sorted(rows.values(), key=lambda r: (r['module'], r['name']))

    def bgp_peers(self):
        """BGP の隣接(snmp_exporter の BGP4-MIB)。bgpPeerState 6 = established。
        flaps は直近 15 分に Established になった回数(張り直しの回数)"""
        if not self.use_snmp:
            return []
        out = {}
        for r in self.query(f'bgpPeerState{{job="{self.job}"}}'):
            m = r.get('metric', {})
            k = (m.get('instance', '').split(':')[0], m.get('bgpPeerRemoteAddr', ''))
            st = int(float(r['value'][1]))
            out[k] = {'instance': k[0], 'router': m.get('router') or '', 'peer': k[1],
                      'remote_as': m.get('bgpPeerRemoteAs') or '', 'state': st, 'established': st == 6,
                      'flaps': 0}
        if out:
            for r in self.query(f'increase(bgpPeerFsmEstablishedTransitions{{job="{self.job}"}}[15m])'):
                m = r.get('metric', {})
                k = (m.get('instance', '').split(':')[0], m.get('bgpPeerRemoteAddr', ''))
                if k in out:
                    out[k]['flaps'] = int(round(float(r['value'][1])))
        return sorted(out.values(), key=lambda x: (x['instance'], x['peer']))

    def targets_up(self):
        """{instance: True/False}(収集できているか)。gnmic は装置ごとの up を出さないので、
        snmp の分だけ(gnmic だけのときは空 = 応答なしの判定はしない)"""
        out = {}
        if not self.use_snmp:
            return out
        for row in self.query(f'up{{job="{self.job}"}}'):
            inst = row.get('metric', {}).get('instance')
            v = float(row['value'][1])
            if inst and v in (0, 1):
                out[inst.split(':')[0]] = v == 1
        return out


# ── Loki ───────────────────────────────────────────────
class Loki:
    def __init__(self, url, query='{job=~".+"}', timeout=3.0, use_proxy=False, limit=1000, **_):
        self.url, self.q, self.timeout, self.use_proxy, self.limit = url.rstrip('/'), query, timeout, use_proxy, limit

    def logs(self, start, end):
        """[{t, labels, msg}](古い順)"""
        d = _get_json(self.url + '/loki/api/v1/query_range?' + urllib.parse.urlencode(
            {'query': self.q, 'start': str(int(start * 1e9)), 'end': str(int(end * 1e9)),
             'limit': str(self.limit), 'direction': 'backward'}), self.timeout, self.use_proxy)
        if d.get('status') != 'success':
            raise RuntimeError(d.get('error') or 'query failed')
        out = []
        for st in d['data']['result']:
            lab = st.get('stream', {})
            for ts, line in st.get('values', []):
                out.append({'t': int(ts) / 1e9, 'labels': lab, 'msg': line})
        out.sort(key=lambda x: x['t'])
        return out


# ── Zabbix ─────────────────────────────────────────────
# 「Network interfaces by SNMP」系テンプレートのアイテム名(Zabbix 5.0〜7.x)
_ZBX_IF_ITEM = re.compile(r'^Interface\s+(.+?)(?:\(.*\))?:\s*(Bits received|Bits sent|Operational status|Speed)$')
# 装置の CPU・メモリ(テンプレートにより「#1: CPU utilization」「Processor: Memory utilization」「CPU utilization」など)
_ZBX_CPU_ITEM = re.compile(r'(^|:\s*)CPU utili[sz]ation$', re.I)
_ZBX_MEM_ITEM = re.compile(r'(^|:\s*)Memory utili[sz]ation$', re.I)
# Zabbix の重大度 → この画面の重大度(0/1 は表示しない)
ZBX_SEVERITY = {5: 'high', 4: 'high', 3: 'medium', 2: 'warning'}


class Zabbix:
    """Zabbix JSON-RPC API(api_jsonrpc.php)。token は API トークン(5.4 以降)。
    7.2 以降は Authorization ヘッダ、それより前は auth パラメータで送る(両方送っておく)"""

    def __init__(self, url, token='', user='', password='', timeout=5.0, use_proxy=False, **_):
        self.url, self.token, self.timeout, self.use_proxy = url, token, timeout, use_proxy
        self.user, self.password = user, password
        self._id = 0

    def call(self, method, params, auth=True):
        self._id += 1
        body = {'jsonrpc': '2.0', 'method': method, 'params': params, 'id': self._id}
        headers = {'Content-Type': 'application/json-rpc'}
        if auth and self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers=headers)
        with _opener(self.use_proxy).open(req, timeout=self.timeout) as r:
            d = json.loads(r.read().decode())
        if 'error' in d:
            raise RuntimeError(f"zabbix {method}: {d['error'].get('data') or d['error'].get('message')}")
        return d['result']

    def ensure_auth(self):
        if not self.token and self.user:
            self.token = self.call('user.login', {'username': self.user, 'password': self.password}, auth=False)

    def hosts(self, names, ips=()):
        """{host名 または IP: {'hostid', 'available': True/False/None}}(SNMP/エージェントの到達性)。
        names(Zabbix のホスト名)で引き、見つからない装置は ips(管理 IP)をホストのインタフェースの IP で引く
        (このときのキーは IP)"""
        self.ensure_auth()
        sel = {'output': ['hostid', 'host', 'name'], 'selectInterfaces': ['available', 'type', 'ip']}
        rows = self.call('host.get', {**sel, 'filter': {'host': list(names)}}) if names else []
        out = {}
        for h in rows:
            out[h['host']] = self._avail(h)
        got_ips = {i.get('ip') for h in rows for i in h.get('interfaces', [])}
        want = [ip for ip in ips if ip and ip not in got_ips]
        if want:
            ids = {}
            for i in self.call('hostinterface.get', {'output': ['hostid', 'ip'], 'filter': {'ip': want}}):
                ids.setdefault(i['hostid'], i['ip'])
            if ids:
                for h in self.call('host.get', {**sel, 'hostids': list(ids)}):
                    if h['hostid'] not in {v['hostid'] for v in out.values()}:
                        out[ids[h['hostid']]] = self._avail(h)
        return out

    @staticmethod
    def _avail(h):
        av = [int(i.get('available', 0)) for i in h.get('interfaces', [])]
        # 1=応答あり 2=応答なし 0=不明
        return {'hostid': h['hostid'],
                'available': True if 1 in av else False if av and all(a == 2 for a in av) else None}

    def interface_items(self, hostids):
        """{hostid: {if: {'in_bps','out_bps','oper'}}}"""
        if not hostids:
            return {}
        rows = self.call('item.get', {'output': ['hostid', 'name', 'lastvalue', 'lastclock', 'status'],
                                      'hostids': list(hostids), 'search': {'name': 'Interface'},
                                      'selectItemDiscovery': ['disable_source']})
        out = {}
        for it in rows:
            m = _ZBX_IF_ITEM.match(it.get('name', '').strip())
            if not m:
                continue
            ent = out.setdefault(it['hostid'], {}).setdefault(norm_if(m.group(1)), {})
            if str(it.get('status')) == '1':
                # Cisco 等のテンプレートは管理者が shutdown した IF(ifAdminStatus=down)を
                # 自動検出から外し、そのアイテムを「検出ルールにより無効化」する(disable_source=1)。
                # = その IF は落とされている。手で無効にしたアイテムは無視する
                if str((it.get('itemDiscovery') or {}).get('disable_source')) == '1':
                    ent['oper'] = 'down'
                    ent['lld_disabled'] = True
                continue
            if not it.get('lastclock') or it['lastclock'] == '0':
                continue
            try:
                v = float(it.get('lastvalue') or 0)
            except ValueError:
                continue
            if m.group(2) == 'Bits received':
                ent['in_bps'] = v
            elif m.group(2) == 'Bits sent':
                ent['out_bps'] = v
            elif m.group(2) == 'Speed':
                if v > 0:
                    ent['speed'] = v              # bps(テンプレートの ifHighSpeed×1000000 など)
            else:
                ent['oper'] = 'up' if int(v) == 1 else 'down' if int(v) in (2, 7) else None
        return out

    # ── ログ(ログ型アイテム・SNMP トラップ) ──
    # Zabbix の value_type / history の番号: 0=数値(float) 1=文字 2=ログ 3=整数 4=テキスト
    def log_items(self, hostids):
        """[{'itemid','hostid','name','key','value_type'}]
        ログ型のアイテム(エージェントの log[]・logrt[]・eventlog[]、ログ型のトラッパー等)と、
        SNMP トラップのアイテム(snmptrap[...] / snmptrap.fallback。文字・テキスト型でも拾う)"""
        if not hostids:
            return []
        base = {'output': ['itemid', 'hostid', 'name', 'key_', 'value_type'], 'hostids': list(hostids),
                'filter': {'status': 0}}
        rows = self.call('item.get', {**base, 'filter': {'status': 0, 'value_type': [2]}})
        rows += self.call('item.get', {**base, 'search': {'key_': 'snmptrap'}, 'startSearch': True})
        out, seen = [], set()
        for it in rows:
            if it['itemid'] in seen:
                continue
            seen.add(it['itemid'])
            out.append({'itemid': it['itemid'], 'hostid': it['hostid'], 'name': it.get('name', ''),
                        'key': it.get('key_', ''), 'value_type': int(it.get('value_type', 2))})
        return out

    def log_history(self, items, time_from, time_till, limit=2000):
        """[{'itemid','hostid','t','msg','key'}](古い順)。items は log_items() の戻り値"""
        by_id = {it['itemid']: it for it in items}
        by_vt = {}
        for it in items:
            by_vt.setdefault(it['value_type'], []).append(it['itemid'])
        out = []
        for vt, ids in by_vt.items():
            rows = self.call('history.get', {'output': 'extend', 'history': vt, 'itemids': ids,
                                             'time_from': int(time_from), 'time_till': int(time_till),
                                             'sortfield': 'clock', 'sortorder': 'ASC', 'limit': limit})
            for r in rows:
                it = by_id.get(r['itemid'])
                if not it:
                    continue
                t = int(r['clock']) + int(r.get('ns') or 0) / 1e9
                # SNMP トラップは複数行のテキスト(snmptrapd の書式)。1 行にまとめる
                msg = ' '.join(str(r.get('value') or '').split())
                if msg:
                    out.append({'itemid': it['itemid'], 'hostid': it['hostid'], 't': t, 'msg': msg[:1000],
                                'key': it['key']})
        out.sort(key=lambda x: x['t'])
        return out

    def host_metrics(self, hostids):
        """{hostid: {'cpu': %, 'mem': %}}(CPU・メモリの使用率。複数あれば一番高いもの)"""
        if not hostids:
            return {}
        rows = self.call('item.get', {'output': ['hostid', 'name', 'lastvalue', 'lastclock'], 'hostids': list(hostids),
                                      'search': {'name': 'utili'}, 'filter': {'status': 0}})
        out = {}
        for it in rows:
            name = it.get('name', '').strip()
            key = 'cpu' if _ZBX_CPU_ITEM.search(name) else 'mem' if _ZBX_MEM_ITEM.search(name) else None
            if not key or not it.get('lastclock') or it['lastclock'] == '0':
                continue
            try:
                v = float(it.get('lastvalue') or 0)
            except ValueError:
                continue
            ent = out.setdefault(it['hostid'], {})
            ent[key] = max(ent.get(key, 0.0), v)
        return out

    def acknowledge(self, eventids, message):
        """問題にコメントを付ける(event.acknowledge の action 4 = メッセージの追加)。
        トークンのユーザーにその問題への書き込み(確認)の権限が要る"""
        return self.call('event.acknowledge', {'eventids': [str(e) for e in eventids], 'action': 4,
                                                'message': str(message)[:2048]})

    def problems(self, hostids):
        """[{'hostid','name','severity','clock'}](未解決の問題)"""
        out = []
        for hid in hostids:
            for p in self.call('problem.get', {'output': ['eventid', 'name', 'severity', 'clock'],
                                               'hostids': [hid], 'recent': False}):
                out.append({'hostid': hid, 'eventid': p['eventid'], 'name': p['name'],
                            'severity': int(p['severity']), 'clock': int(p['clock'])})
        return out


# ── LibreNMS ─────────────────────────────────────────
# REST API(/api/v0/...)を API トークン(X-Auth-Token)で読むだけ。書き換えはしない。
# 日時は LibreNMS のサーバーの時刻帯(Docker 版は TZ)の文字列で返るので、tz で合わせる(既定はこの PC の時刻帯)
LNMS_SEVERITY = {'critical': 'high', 'warning': 'medium', 'ok': None}
# イベントログの重要度(LibreNMS の Severity: 1 Ok / 2 Info / 3 Notice / 4 Warning / 5 Error)→ syslog の重要度。
# 装置のダウンや IF の状態変化も Info で記録されるので、Warning 未満は None(文面から判断させる)
LNMS_LOG_LEVEL = {5: 3, 4: 4}
_LNMS_TO = re.compile(r'(?:->\s*|changed to\s+)(up|down|lowerlayerdown|notpresent)\b', re.I)


def librenms_log_level(msg, severity):
    """LibreNMS のイベントログの重要度(syslog の数字)。Warning/Error はそのまま、それ以外は文面の変化後の状態で決める
    (「ifOperStatus: down -> up」「Device status changed to Up」は復旧なので 6、down 側は 4。それ以外は None = 文面から推定)"""
    lv = LNMS_LOG_LEVEL.get(severity)
    if lv is not None:
        return lv
    m = _LNMS_TO.search(msg or '')
    if m:
        return 6 if m.group(1).lower() == 'up' else 4
    return None


class LibreNMS:
    def __init__(self, url, token='', timeout=5.0, use_proxy=False, tz=None, **_):
        self.url, self.token, self.timeout, self.use_proxy = url.rstrip('/'), token, timeout, use_proxy
        self.tz = tz

    def get(self, path, **params):
        q = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        try:
            d = _get_json(f'{self.url}/api/v0/{path}' + (f'?{q}' if q else ''), self.timeout, self.use_proxy,
                          headers={'X-Auth-Token': self.token, 'Accept': 'application/json'})
        except urllib.error.HTTPError as e:
            if e.code == 404:           # 「無い」(リンクが 1 本も無い等)は 404 で返る。空として扱う
                return {}
            if e.code in (401, 403):
                raise RuntimeError(f'librenms {path}: トークンが違うか権限がありません (HTTP {e.code})') from None
            raise
        if d.get('status') == 'error':
            raise RuntimeError(f"librenms {path}: {d.get('message')}")
        return d

    def to_epoch(self, s):
        """'2026-12-02 12:00:42' → epoch 秒(tz の時刻帯として読む)"""
        import datetime as dt
        if not s:
            return None
        x = dt.datetime.strptime(str(s)[:19], '%Y-%m-%d %H:%M:%S')
        if self.tz:
            from zoneinfo import ZoneInfo
            return x.replace(tzinfo=ZoneInfo(self.tz)).timestamp()
        return x.timestamp()          # この PC の時刻帯

    def devices(self):
        """[{'device_id','hostname','sysName','ip','up': True/False/None,'reason'}]
        up は LibreNMS の判定(ping と SNMP)。無効化・無視の装置は外す"""
        out = []
        for d in self.get('devices').get('devices', []):
            if str(d.get('disabled')) == '1' or str(d.get('ignore')) == '1':
                continue
            st = d.get('status')
            out.append({'device_id': d['device_id'], 'hostname': d.get('hostname'), 'sysName': d.get('sysName'),
                        'ip': d.get('ip') or d.get('overwrite_ip'),
                        'up': True if str(st) == '1' else False if str(st) == '0' else None,
                        'reason': d.get('status_reason') or '',
                        'os': d.get('os') or '', 'hardware': d.get('hardware') or ''})
        return out

    def ports(self):
        """{device_id: {正規化した IF 名: {'in_bps','out_bps','oper','speed','port_id','name'}}}
        LibreNMS の ifIn/OutOctets_rate はバイト/秒なので 8 倍する。ifName と ifDescr の両方で引けるようにする"""
        cols = 'port_id,device_id,ifName,ifDescr,ifOperStatus,ifAdminStatus,ifSpeed,ifInOctets_rate,ifOutOctets_rate,deleted,disabled'
        out = {}
        for p in self.get('ports', columns=cols).get('ports', []):
            if str(p.get('deleted')) == '1' or str(p.get('disabled')) == '1':
                continue
            ent = {'port_id': p['port_id'], 'name': p.get('ifName') or p.get('ifDescr')}
            if p.get('ifInOctets_rate') is not None:
                ent['in_bps'] = float(p['ifInOctets_rate']) * 8
            if p.get('ifOutOctets_rate') is not None:
                ent['out_bps'] = float(p['ifOutOctets_rate']) * 8
            op = str(p.get('ifOperStatus') or '').lower()
            if str(p.get('ifAdminStatus') or '').lower() == 'down':
                ent['oper'] = 'down'
            elif op:
                ent['oper'] = 'up' if op == 'up' else 'down' if op in ('down', 'lowerlayerdown') else None
            if p.get('ifSpeed'):
                ent['speed'] = float(p['ifSpeed'])
            ifs = out.setdefault(p['device_id'], {})
            for n in {p.get('ifName'), p.get('ifDescr')} - {None, ''}:
                ifs[norm_if(n)] = ent
        return out

    def cpu(self, device_id):
        """CPU 使用率(%)。プロセッサが複数あれば一番高いもの。無ければ None"""
        rows = self.get(f'devices/{device_id}/health/device_processor').get('graphs', [])
        best = None
        for r in rows:
            sid = r.get('sensor_id') or r.get('processor_id')
            if sid is None:
                continue
            for g in self.get(f'devices/{device_id}/health/device_processor/{sid}').get('graphs', []):
                if g.get('processor_usage') is not None:
                    best = max(best or 0.0, float(g['processor_usage']))
        return best

    def alerts(self):
        """未解決の警報 [{'id','device_id','hostname','name','severity','t'}](state=1 が発報中)"""
        out = []
        for a in self.get('alerts', state=1).get('alerts', []):
            out.append({'id': str(a['id']), 'device_id': a.get('device_id'), 'hostname': a.get('hostname'),
                        'name': a.get('name') or f"rule {a.get('rule_id')}", 'severity': str(a.get('severity') or '').lower(),
                        't': self.to_epoch(a.get('timestamp') or a.get('first_seen'))})
        return out

    def eventlog(self, hostname, since, limit=200):
        """イベントログ [{'event_id','t','type','msg','level','port_id'}](since 以降、古い順)"""
        import datetime as dt
        frm = dt.datetime.fromtimestamp(since, tz=__import__('zoneinfo').ZoneInfo(self.tz) if self.tz else None)
        rows = self.get(f'logs/eventlog/{urllib.parse.quote(str(hostname), safe="")}', limit=limit,
                        **{'from': frm.strftime('%Y-%m-%d %H:%M:%S')}).get('logs', [])
        out = []
        for r in rows:
            t = self.to_epoch(r.get('datetime'))
            if t is None:
                continue
            out.append({'event_id': r.get('event_id'), 't': t, 'type': r.get('type') or '', 'msg': r.get('message') or '',
                        'level': librenms_log_level(r.get('message'), int(r.get('severity') or 2)),
                        'port_id': r.get('reference') if r.get('type') == 'interface' else None})
        out.sort(key=lambda x: x['t'])
        return out

    def ip_addresses(self):
        """IF の IPv4 [{'port_id','ip','prefix'}](resources/ip/addresses。無ければ空)"""
        out = []
        for r in self.get('resources/ip/addresses').get('ip_addresses', []):
            ip = r.get('ipv4_address')
            if ip and r.get('port_id'):
                out.append({'port_id': r['port_id'], 'ip': ip, 'prefix': int(r.get('ipv4_prefixlen') or 24)})
        return out

    def links(self):
        """LLDP/CDP で見つけた隣接 [{'local_device_id','local_port_id','remote_hostname','remote_port','remote_device_id'}]"""
        out = []
        for ln in self.get('resources/links').get('links', []):
            out.append({'local_device_id': ln.get('local_device_id'), 'local_port_id': ln.get('local_port_id'),
                        'remote_hostname': ln.get('remote_hostname'), 'remote_port': ln.get('remote_port'),
                        'remote_device_id': ln.get('remote_device_id'), 'protocol': ln.get('protocol')})
        return out
