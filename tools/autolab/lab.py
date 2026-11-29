"""ラボの操作(エミュレータの HTTP API を叩く)。

  /api/device        {id, type, hostname}
  /api/device/<id>   DELETE
  /api/link          {a, b, iface_a, iface_b}
  /api/cli           {device_id, command}
  /api/testrun/event /cyber-view の「試」プレート(送れなくても止めない)

装置 ID は「<run の接頭辞>-<ラベル>」。AI にはラベル(R1・R2 …)だけを見せる。
作り直し(revert)は装置を消して同じ設定で作り直す: エミュレータでは数秒で済み、
CLI で 1 行ずつ戻すより確実(戻し忘れ・順番の違いが無い)。
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid


class HttpTransport:
    """本物のエミュレータ(python app.py)へ HTTP で送る"""

    def __init__(self, base_url=None, token=None, timeout=60):
        self.base = (base_url or os.environ.get('NETLAB_URL') or 'http://127.0.0.1:8000').rstrip('/')
        self.token = token if token is not None else os.environ.get('NETLAB_TOKEN', '')
        self.timeout = timeout

    def request(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['X-Session-Token'] = self.token
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status, json.loads(r.read().decode() or 'null')
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read().decode() or 'null')
            except Exception:  # noqa: BLE001
                return e.code, None


class TestClientTransport:
    """FastAPI の TestClient を使う(テスト用、サーバーを立てない)"""

    __test__ = False

    def __init__(self, client):
        self.c = client

    def request(self, method, path, body=None):
        r = self.c.request(method, path, json=body)
        try:
            return r.status_code, r.json()
        except Exception:  # noqa: BLE001
            return r.status_code, None


def norm_lines(text):
    """running-config を比べやすい行の集合にする(空行・! ・時刻・Building…は外す)。
    字下げした行は親の行を前に付ける(「interface Gi0/0/1 /  shutdown」)。付けないと、別の IF にもある
    " shutdown" と区別できず、shutdown → no shutdown の変更が差分に出なかった"""
    out = set()
    parent = ''
    for ln in (text or '').splitlines():
        s = ln.rstrip()
        t = s.strip()
        if not t or t == '!' or t.startswith(('Building configuration', 'Current configuration', '! Last', 'version ')):
            continue
        if re.match(r'^(ntp clock-period|! NVRAM)', t):
            continue
        if s[:1].isspace():
            out.add(f'{parent} /{s}' if parent else s)
        else:
            parent = t
            out.add(t)
    return out


class Lab:
    """1 つのシナリオのラボ。build() で作り、rebuild() で壊れた状態に戻し、teardown() で消す"""

    def __init__(self, scenario, transport, prefix=None, activity=True, run_id=None):
        self.sc = scenario
        self.t = transport
        self.prefix = prefix or 'al' + uuid.uuid4().hex[:6]
        self.generation = 0
        self.ids = {}
        self.activity = activity
        self.run_id = run_id or self.prefix

    # ── 装置 ID とラベル ──
    def dev_id(self, label):
        if label not in self.ids:
            raise KeyError(f'装置 {label} はありません(あるのは {", ".join(self.labels())})')
        return self.ids[label]

    def labels(self):
        return [d['label'] for d in self.sc['devices']]

    def _new_ids(self):
        self.generation += 1
        self.ids = {d['label']: f"{self.prefix}g{self.generation}-{d['label']}" for d in self.sc['devices']}

    # ── 作る・消す ──
    def build(self, inject=True, extra=None):
        """装置とリンクを作り、元の設定(と障害)を入れる。extra={label: [設定行]} は最後に足す(正解の確認用)"""
        self._new_ids()
        for d in self.sc['devices']:
            self.t.request('POST', '/api/device', {'id': self.ids[d['label']], 'type': d.get('type', 'cisco'),
                                                   'hostname': d.get('hostname', d['label'])})
        for ln in self.sc.get('links', []):
            self.t.request('POST', '/api/link', {'a': self.ids[ln['a']], 'b': self.ids[ln['b']],
                                                 'iface_a': ln.get('a_if'), 'iface_b': ln.get('b_if')})
        cfg = {k: list(v) for k, v in (self.sc.get('base') or {}).items()}
        if inject:
            for k, v in (self.sc.get('inject') or {}).items():
                cfg.setdefault(k, [])
                cfg[k] = _apply_inject(cfg[k], v)
        for k, v in (extra or {}).items():
            cfg.setdefault(k, []).extend(v)
        for label, lines in cfg.items():
            self.config(label, lines, record=False)
        return self.ids

    def teardown(self):
        for d in list(self.ids.values()):
            self.t.request('DELETE', f'/api/device/{d}')
        self.ids = {}

    def rebuild(self):
        """壊れた状態(障害を入れた直後)に戻す"""
        self.teardown()
        return self.build(inject=True)

    # ── コマンド ──
    def cli(self, label, command, record=True):
        st, d = self.t.request('POST', '/api/cli', {'device_id': self.dev_id(label), 'command': command})
        out = (d or {}).get('output', '') if isinstance(d, dict) else ''
        if st != 200:
            out = f'(エミュレータが {st} を返しました) {out}'
        if record:
            self.event('probe', name=command, device=self.dev_id(label), command=command)
        return out or ''

    def config(self, label, lines, record=True):
        """configure terminal 〜 end で設定を入れる。各行の出力を返す"""
        outs = [self.cli(label, 'configure terminal', record=False)]
        for ln in lines:
            outs.append(self.cli(label, ln, record=record))
        outs.append(self.cli(label, 'end', record=False))
        return outs

    def running_config(self, label):
        return self.cli(label, 'show running-config', record=False)

    def snapshot(self):
        return {lb: norm_lines(self.running_config(lb)) for lb in self.labels()}

    def logs(self, label, lines=40):
        out = self.cli(label, 'show logging', record=False)
        return '\n'.join(out.splitlines()[-lines:])

    # ── /cyber-view へ(送れなくても止めない) ──
    def event(self, kind, **kw):
        if not self.activity:
            return
        ev = {'kind': kind, 'suite': 'autolab', 'run': self.run_id, **kw}
        if kind not in ('start', 'end') and not ev.get('name'):
            ev['name'] = kind
        try:
            st, _ = self.t.request('POST', '/api/testrun/event', ev)
            if st == 404:
                self.activity = False
        except Exception:  # noqa: BLE001
            self.activity = False


def _apply_inject(lines, inj):
    """inject は {replace: {元の行: 新しい行(空なら消す)}, after: {元の行: [足す行]}, append: [行]} か、行のリスト"""
    if isinstance(inj, list):
        return lines + inj
    rep = inj.get('replace') or {}
    after = inj.get('after') or {}
    out = []
    for ln in lines:
        new = rep.get(ln, ln)
        if new:
            out.append(new)
        out.extend(after.get(ln, []))
    return out + list(inj.get('append') or [])


def wait_until(fn, timeout=60, interval=2.0, sleep=time.sleep, clock=time.monotonic):
    """fn() が (True, x) を返すまで待つ。戻り値は最後の (ok, x)"""
    end = clock() + timeout
    while True:
        ok, x = fn()
        if ok or clock() >= end:
            return ok, x
        sleep(interval)
