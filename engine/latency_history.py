"""
遅延の履歴(エッジ監視・クラウド・回線チェック)を1週間ぶん残す

測った結果を1分ごとにまとめて SQLite に書き、期間を決めて取り出す。ニルヴァーナを起動し直しても残る。
1分に1行なので、12 か所を 8 日ぶん残しても 14 万行・十数 MB で収まる。宛先は番号(URL の要約値)で持ち、
URL そのものは保存しない(問い合わせ部にトークンが入っていることがあるため)。

ラボ版・スタンドアロン版で共通のファイル。標準ライブラリだけで動く。
"""

import hashlib
import os
import sqlite3
import statistics
import threading
import time

KEEP_DAYS = float(os.environ.get('NETLAB_LATENCY_DAYS', '8'))
MAX_POINTS = 336            # 1週間なら 30 分ごと


def series_id(kind, target):
    return f'{kind}|{hashlib.sha256(target.encode()).hexdigest()[:16]}'


class LatencyHistory:
    def __init__(self, path, keep_days=None, flush_every=30.0):
        self.path = str(path)
        self.keep = (KEEP_DAYS if keep_days is None else float(keep_days)) * 86400
        self.flush_every = flush_every
        self.error = None
        self._lock = threading.Lock()
        self._db_lock = threading.Lock()
        self._buf = {}
        self._last_flush = time.time()
        self._last_prune = 0.0
        self._ready = False
        self._usual = {}

    def _open(self):
        db = sqlite3.connect(self.path, timeout=10)
        if not self._ready:
            db.execute('CREATE TABLE IF NOT EXISTS latency (id TEXT, t INTEGER, n INTEGER, fail INTEGER, '
                       'ms_sum REAL, ms_max REAL, conn_n INTEGER, conn_sum REAL)')
            db.execute('CREATE INDEX IF NOT EXISTS latency_id_t ON latency (id, t)')
            db.commit()
            self._ready = True
        return db

    def add(self, sid, ms, conn_ms=None, now=None):
        """1回ぶん。ms=None は失敗(遅延の平均には入れず、失敗として数える)"""
        now = time.time() if now is None else now
        k = (sid, int(now // 60) * 60)
        with self._lock:
            b = self._buf.setdefault(k, [0, 0, 0.0, 0.0, 0, 0.0])
            b[0] += 1
            if ms is None:
                b[1] += 1
            else:
                b[2] += ms
                b[3] = max(b[3], ms)
                if conn_ms is not None:
                    b[4] += 1
                    b[5] += conn_ms
            due = time.time() - self._last_flush >= self.flush_every
        if due:
            self.flush()

    def flush(self, now=None):
        now = time.time() if now is None else now
        with self._db_lock:
            with self._lock:
                rows, self._buf = self._buf, {}
                self._last_flush = time.time()
            try:
                db = self._open()
                try:
                    with db:
                        db.executemany('INSERT INTO latency VALUES (?,?,?,?,?,?,?,?)', [(*k, *v) for k, v in rows.items()])
                        if now - self._last_prune > 3600:
                            db.execute('DELETE FROM latency WHERE t < ?', (now - self.keep,))
                            self._last_prune = now
                finally:
                    db.close()
                self.error = None
            except (sqlite3.Error, OSError) as e:       # 書けない場所でも、測ること自体は止めない
                self.error = f'履歴を保存できません({self.path}): {e}'
                self._ready = False
                with self._lock:                         # 次に書けるときのために少しだけ持っておく
                    if len(self._buf) < 5000:
                        for k, v in rows.items():
                            self._buf.setdefault(k, v)

    def usual(self, sid, now=None, days=7, min_minutes=60):
        """普段の遅延(直近1週間の、1分ごとの平均の中央値)。60 分ぶんたまるまでは None。10 分ごとに計算し直す"""
        now = time.time() if now is None else now
        c = self._usual.get(sid)
        if c and 0 <= now - c[0] < 600:
            return c[1]
        with self._db_lock:
            try:
                db = self._open()
                try:
                    v = [r[0] for r in db.execute('SELECT ms_sum / (n - fail) FROM latency WHERE id = ? AND t >= ? AND t <= ? '
                                                  'AND n > fail', (sid, now - days * 86400, now))]
                finally:
                    db.close()
            except (sqlite3.Error, OSError) as e:
                self.error = f'履歴を読めません: {e}'
                return None
        m = round(statistics.median(v), 1) if len(v) >= min_minutes else None
        self._usual[sid] = (now, m)
        return m

    def query(self, ids, hours, now=None):
        """{id: {'points': [[時刻, 平均ms, 最大ms, 接続の平均ms, 回数, 失敗], …], まとめ}}。hours は 1〜192"""
        now = time.time() if now is None else now
        hours = max(1.0, min(float(hours), 192.0))
        step = max(60, int(-(-hours * 3600 / MAX_POINTS // 60) * 60))
        start = int((now - hours * 3600) // step) * step
        self.flush(now)
        out = {}
        with self._db_lock:
            try:
                db = self._open()
            except (sqlite3.Error, OSError) as e:
                self.error = f'履歴を読めません: {e}'
                return {'from': start, 'to': now, 'step': step, 'series': {}}
            try:
                for sid in ids:
                    rows = db.execute('SELECT (t / ?) * ? AS b, SUM(n), SUM(fail), SUM(ms_sum), MAX(ms_max), SUM(conn_n), '
                                      'SUM(conn_sum) FROM latency WHERE id = ? AND t >= ? AND t <= ? GROUP BY b ORDER BY b',
                                      (step, step, sid, start, now)).fetchall()
                    pts, n = [], sum(r[1] for r in rows)
                    fail = sum(r[2] for r in rows)
                    for b, cnt, f, s, mx, cn, cs in rows:
                        good = cnt - f
                        pts.append([b, round(s / good, 1) if good else None, round(mx, 1) if good else None,
                                    round(cs / cn, 1) if cn else None, cnt, f])
                    good = n - fail
                    top = max((p for p in pts if p[2] is not None), key=lambda p: p[2], default=None)
                    out[sid] = {'points': pts, 'n': n, 'fail': fail,
                                'avg_ms': round(sum(r[3] for r in rows) / good, 1) if good else None,
                                'max_ms': top[2] if top else None, 'max_t': top[0] if top else None,
                                'ok_rate': round(good / n, 5) if n else None}
            finally:
                db.close()
        return {'from': start, 'to': now, 'step': step, 'series': out}


def view(history, targets, hours):
    """画面に渡す形。targets は [{'id','name','kind'}]"""
    q = history.query([t['id'] for t in targets], hours) if history else {'from': 0, 'to': 0, 'step': 60, 'series': {}}
    return {'from': q['from'], 'to': q['to'], 'step': q['step'], 'keep_days': history.keep / 86400 if history else 0,
            'error': history.error if history else None, 'rows': [{**t, **q['series'][t['id']]} for t in targets if t['id'] in q['series']]}
