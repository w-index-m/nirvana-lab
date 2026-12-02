"""
gNMI で装置を見るための設定画面(コマンドを打たずに使う)

  python setup_gui.py            → http://localhost:8092/ を開く
  (Windows は start-nirvana.bat をダブルクリック)

画面で入れるのは装置の IP(と必要ならポート・ユーザー・パスワード)だけ。ボタンを押すと:
  1. gnmi-quickstart.sh up(gnmic と Prometheus の用意・設定・起動・確認)
     Windows では WSL の中で動かす(gnmic は Linux 版しか無いため)
  2. ニルヴァーナ(server.py)の設定を書いて、8091 番で起動する
     「Grafana と Loki も動かす」を選ぶと、Loki と Grafana も WSL の中で動かし、ニルヴァーナが受けた syslog の写しを Loki に送る
  3. 結果と、うまくいかないときの原因の目安を画面に出す

標準ライブラリだけで動く(ニルヴァーナ本体は requirements.txt が要る)。
パスワードは画面からこの機械の中だけで受け渡し、ファイルには gnmic の設定(本人だけ読める)にしか書かない。
"""
import argparse
import html
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUICKSTART = HERE / 'gnmi-quickstart.sh'
STATE_DIR = Path(os.environ.get('NIRVANA_SETUP_DIR', Path.home() / '.nirvana-gnmi'))
GUI_VERSION = '17'
NETFLOW_PORT = 2055
SFLOW_PORT = 6343
SYSLOG_PORT = int(os.environ.get('NIRVANA_SYSLOG_PORT', '514'))
LOKI_PORT = 3100
GRAFANA_PORT = 3000
NIRVANA_PORT = int(os.environ.get('NIRVANA_PORT', '8091'))
NIRVANA_ZBX_PORT = int(os.environ.get('NIRVANA_ZABBIX_PORT', '8093'))
ZABBIX_WEB_PORT = 8080
MODES = ('native', 'zabbix', 'both')
ANSI = re.compile(r'\x1b\[[0-9;]*m')
PORT_RE = re.compile(r'^[A-Za-z][A-Za-z\-]*\d+(?:/\d+)*(?:\.\d+)?$')

_lock = threading.Lock()
_procs = {}          # 名前(nirvana / nirvana-zabbix)→ この画面から起動した Popen
_lock_launch = threading.Lock()


# ── 入力の確かめ ───────────────────────────────────────
def parse_form(d, saved_user=None):
    """{'target','ports','user','password'} を確かめて返す。おかしければ ValueError(日本語)。
    saved_user: 前回ネイティブで起動したときのユーザー。同じユーザーならパスワードは空でよい
    (gnmi-quickstart.sh が前回の gnmic.yaml に保存したものを使う)"""
    targets = [t.strip() for t in str(d.get('target', '')).split(',') if t.strip()]
    if not targets:
        raise ValueError('装置の IP を入れてください')
    for t in targets:
        host, _, port = t.partition(':')
        try:
            ipaddress.ip_address(host)
        except ValueError:
            raise ValueError(f'IP アドレスの形ではありません: {t}') from None
        if port and not (port.isdigit() and 0 < int(port) < 65536):
            raise ValueError(f'ポート番号がおかしいです: {t}')
    ports = [p.strip() for p in str(d.get('ports') or 'Gi1/0/1').split(',') if p.strip()]
    for p in ports:
        if not PORT_RE.match(p):
            raise ValueError(f'ポート名の形ではありません: {p}(例 Gi1/0/1)')
    user = str(d.get('user') or 'admin').strip()
    if not re.match(r'^[\w.@-]{1,64}$', user):
        raise ValueError('ユーザー名に使えない文字があります')
    mode = str(d.get('mode') or 'native').lower()
    if mode not in MODES:
        raise ValueError(f'モードがおかしいです: {mode}')
    password = str(d.get('password') or '')
    if not password and mode != 'zabbix' and user != saved_user:   # Zabbix アドオンモードは gNMI を使わないので要らない
        raise ValueError('パスワードを入れてください')
    community = str(d.get('community', 'public') or '').strip()
    if community and not re.match(r'^[!-~]{1,64}$', community):
        raise ValueError('SNMP community に使えない文字があります(空白・日本語は不可)')
    loki = d.get('loki', False) not in (False, None, '', 0, '0', 'false', 'off')
    return {'targets': targets, 'ports': ports, 'user': user, 'password': password, 'community': community,
            'loki': loki, 'mode': mode}


# ── gnmi-quickstart.sh を動かす(Windows は WSL の中で) ──
def on_windows():
    return os.name == 'nt'


WSL = ['wsl', '--cd', '~', '-e']


def quickstart_cmd(action, form=None):
    """(argv, stdin のバイト列 or None, 追加の環境変数) を返す"""
    args = [action]
    env = {'GNMI_FROM_GUI': '1'}
    if form:
        args += ['--target', ','.join(form['targets']), '--ports', ','.join(form['ports']),
                 '--user', form['user'], '--wait', '90']
        if form['password']:
            env['GNMI_PASSWORD'] = form['password']           # 空なら前回保存したもの(gnmic.yaml)を使う
        if form.get('community'):
            env['GNMI_SNMP_COMMUNITY'] = form['community']   # snmp_exporter も動かし、ヴァルハラに SNMP を貯める
        if form.get('loki'):
            env['GNMI_LOKI'] = '1'                           # Loki と Grafana も動かす
    if on_windows():
        # Windows の git は改行を CRLF にすることがあるので、中身を LF にして標準入力で渡す。
        # 文字列で渡すと Windows の Python が改行を CRLF に戻すので、バイト列で渡す
        script = QUICKSTART.read_bytes().replace(b'\r\n', b'\n')
        env['WSLENV'] = ':'.join(filter(None, [os.environ.get('WSLENV', ''), 'GNMI_FROM_GUI/u',
                                                'GNMI_PASSWORD/u' if form else '',
                                                'GNMI_SNMP_COMMUNITY/u' if form and form.get('community') else '',
                                                'GNMI_LOKI/u' if form and form.get('loki') else '']))
        # --cd ~: 呼び出し元の Windows フォルダへ移ろうとして失敗する(chdir ... failed)のを避ける
        return WSL + ['bash', '-s', '--'] + args, script, env
    return ['bash', str(QUICKSTART)] + args, None, env


NO_VALUES_YET = 3      # gnmi-quickstart.sh up: 道具は起動したが、装置からまだ値が来ない


def run_quickstart(action, form=None, timeout=300):
    """(結果, 出力)。結果は True / False / 'no_values'(道具は動いているが装置から値が来ない)"""
    argv, stdin, extra = quickstart_cmd(action, form)
    env = dict(os.environ, **extra)
    try:
        p = subprocess.run(argv, input=stdin, capture_output=True, timeout=timeout, env=env)
        out = ANSI.sub('', (p.stdout or b'').decode('utf-8', 'replace') + (p.stderr or b'').decode('utf-8', 'replace'))
        if p.returncode == NO_VALUES_YET:
            return 'no_values', out
        return p.returncode == 0, out
    except FileNotFoundError:
        return False, ('WSL が見つかりません。PowerShell で「wsl --install」を実行して Ubuntu を入れてください'
                       if on_windows() else 'bash が見つかりません')
    except subprocess.TimeoutExpired:
        return False, f'{timeout} 秒たっても終わりませんでした'


def stop_manual():
    """前に手で起動した gnmic / Prometheus を止める(ポートの取り合いを解く)"""
    sh = ('pkill -f "gnmic --config" ; pkill -f "prometheus --config" ; pkill -f snmp_exporter ; '
          'pkill -f "loki.*-config.file" ; pkill -f "grafana server" ; sleep 1 ; echo stopped')
    argv = WSL + ['bash', '-c', sh] if on_windows() else ['bash', '-c', sh]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        return True, (p.stdout or '').strip() or '止めました'
    except Exception as e:  # noqa: BLE001
        return False, str(e)


# ── ニルヴァーナ本体 ───────────────────────────────────
SYS_NAME, SYS_UPTIME = '1.3.6.1.2.1.1.5.0', '1.3.6.1.2.1.1.3.0'


def snmp_check(form, timeout=2.0):
    """各装置に SNMP で sysName を聞く(ニルヴァーナと同じく、この PC から直接)。結果は表示用の文字"""
    from cvs import snmp_client as SC
    out, ok = ['==> SNMP を確かめます'], 0
    for t in form['targets']:
        host = t.split(':')[0]
        try:
            v = SC.get(host, form['community'], [SYS_NAME, SYS_UPTIME], timeout=timeout, retries=1)
        except Exception as e:  # noqa: BLE001
            v, err = {}, str(e)
        else:
            err = ''
        if v.get(SYS_NAME) is not None:
            name = v[SYS_NAME].decode('utf-8', 'replace') if isinstance(v[SYS_NAME], bytes) else v[SYS_NAME]
            out.append(f' OK SNMP {host}: 応答あり(sysName {name})')
            ok += 1
        else:
            out.append(f' NG SNMP {host}: 応答がありません{(" (" + err + ")") if err else ""}\n'
                       '    community の綴り・装置の snmp-server community・ACL(この PC の IP を許可しているか)を確かめてください。'
                       'gNMI の表示はこのまま続けます')
    if not ok:
        out.append('    SNMP に応答した装置が無いので、今回は SNMP を使わずに起動します(誤って「応答なし」と出さないため)')
    return ok > 0, '\n'.join(out)


ZABBIX_URL = 'http://127.0.0.1:8080/api_jsonrpc.php'     # WSL の docker の Zabbix(Windows から localhost で届く)


def nirvana_config(form, secrets=None):
    """装置ごとに、選んだポートの先に「相手」を置いてリンクにする(相手は SNMP を持たない)。
    secrets(nirvana.env)に ZABBIX_TOKEN があれば Zabbix も読む(装置は管理 IP で Zabbix のホストと結び付く)"""
    lines = ['title: gNMI', 'poll_interval: 10', 'devices:']
    links = []
    for n, t in enumerate(form['targets'], 1):
        host = t.split(':')[0]
        lines += [f'  - id: sw{n}', f'    hostname: SW{n}', '    type: catalyst', f'    mgmt_ip: {host}',
                  '    interfaces:']
        for p in form['ports']:
            lines.append(f'      - {{name: "{expand_if(p)}"}}')
        # NETWORK 画面(IP アドレス空間)に置くため、管理 IP を持つ IF を1つ書く(どの IF かは分からないので mgmt)
        lines.append(f'      - {{name: mgmt, ip: "{host}", prefix: 24}}')
        for k, p in enumerate(form['ports'], 1):
            peer = f'sw{n}p{k}'
            lines += [f'  - id: {peer}', f'    hostname: "{p} の先"', '    type: pc', '    snmp: false',
                      '    interfaces:', '      - {name: eth0}']
            links.append(f'  - {{a: sw{n}, a_if: "{expand_if(p)}", b: {peer}, b_if: eth0}}')
    lines += ['links:'] + links
    lines += ['sources:', '  prometheus:', '    url: http://127.0.0.1:9090',
              # SNMP が使えるときは snmp_exporter の値もヴァルハラにある(同じポートは SNMP を優先し、無いところを gNMI で)
              *(['    flavor: both', '    job: snmp'] if form.get('community') else ['    flavor: gnmic']),
              '    gnmic_job: gnmic']
    # NetFlow v5/v9/IPFIX を UDP 2055、sFlow v5 を UDP 6343 で受ける(装置の送り先をこの PC にすると、NETWORK 画面に通信の粒が出る)
    # syslog を UDP 514 で直接受ける(装置の `logging host <この PC の IP>`)。AI ログ解析・syslog 観点・リンク断の SYSLOG 経路に使う
    lines += ['  syslog:', f'    listen: 0.0.0.0:{SYSLOG_PORT}']
    if form.get('loki'):
        # 受けた行の写しを WSL の Loki へ(Windows から WSL の TCP には localhost で届く)。Grafana のダッシュボードに出る
        lines.append(f'    loki_push: http://127.0.0.1:{LOKI_PORT}')
    lines += ['  flow:', f'    netflow: {NETFLOW_PORT}', f'    sflow: {SFLOW_PORT}',
              f'    store: "{(STATE_DIR / "flows.db").as_posix()}"', '    keep_days: 30']   # 保存して /flows でまとめる
    if form.get('community'):
        # SNMP で直接: 経路表・CPU(60秒)と流量・IF 状態(10秒)。community は設定に書かず環境変数で渡す
        lines += ['  snmp:', '    community: ${NIRVANA_SNMP_COMMUNITY}', '    interval: 30',
                  '    traffic: {interval: 10}']
    secrets = secrets or {}
    if secrets.get('ZABBIX_TOKEN'):
        # Zabbix の問題(警報)・IF の状態・ログ。流量はヴァルハラ(Prometheus)が優先。トークンは設定に書かない
        lines += ['  zabbix:', f'    url: {secrets.get("ZABBIX_URL") or ZABBIX_URL}', '    token: ${ZABBIX_TOKEN}']
    return '\n'.join(lines) + '\n'


def expand_if(n):
    for short, long in (('Gi', 'GigabitEthernet'), ('Te', 'TenGigabitEthernet'), ('Tw', 'TwoGigabitEthernet'),
                        ('Fa', 'FastEthernet'), ('Fo', 'FortyGigabitEthernet'), ('Hu', 'HundredGigE')):
        if n[:2].lower() == short.lower() and len(n) > 2 and n[2].isdigit():
            return long + n[2:]
    return n


def port_open(port, host='127.0.0.1'):
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


SECRETS_FILE = 'nirvana.env'


def load_secrets(path=None):
    """~/.nirvana-gnmi/nirvana.env の KEY=VALUE(CLOUDFLARE_API_TOKEN など)をニルヴァーナに渡す。
    リポジトリの外に置くので git に載らない。# から始まる行と空行は読まない"""
    path = Path(path) if path else STATE_DIR / SECRETS_FILE
    out = {}
    try:
        text = path.read_text(encoding='utf-8-sig')
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if re.match(r'^[A-Z][A-Z0-9_]*$', k) and v:
            out[k] = v
    return out


# 画面の「鍵・トークン」で扱うもの(値は画面に返さない。入っているかどうかだけ)
KNOWN_SECRETS = [
    ('ZABBIX_TOKEN', 'Zabbix の API トークン(Zabbix アドオンモード)'),
    ('ZABBIX_URL', 'Zabbix の API の URL(既定 ' + ZABBIX_URL + ')'),
    ('NIRVANA_SNMP_COMMUNITY', 'SNMP community(自動起動のとき使う。空なら WSL の設定から読む)'),
    ('ANTHROPIC_API_KEY', 'Claude の API キー(AI ログ解析)'),
    ('GROQ_API_KEY', 'Groq の API キー(AI ログ解析)'),
    ('NIRVANA_AI_PROVIDER', 'AI ログ解析で使うもの(ollama など)'),
    ('CLOUDFLARE_API_TOKEN', 'Cloudflare Radar のトークン(WORLD)'),
]
_KEY_RE = re.compile(r'^[A-Z][A-Z0-9_]*$')


def secrets_status():
    have = load_secrets()
    known = [k for k, _ in KNOWN_SECRETS]
    return {'known': [{'key': k, 'label': lb, 'set': bool(have.get(k))} for k, lb in KNOWN_SECRETS],
            'others': sorted(k for k in have if k not in known and k not in _NOT_FOR_NIRVANA),
            'path': str(STATE_DIR / SECRETS_FILE)}


def save_secrets(updates=None, remove=()):
    """nirvana.env を書き換える(他の行・コメントは残す)。updates の空の値は「変えない」"""
    updates = {k: str(v) for k, v in (updates or {}).items() if str(v or '').strip()}
    for k, v in updates.items():
        if not _KEY_RE.match(k):
            raise ValueError(f'名前に使えない文字があります: {k}')
        if '\n' in v or '\r' in v:
            raise ValueError(f'{k} の値に改行は入れられません')
    for k in remove:
        if not _KEY_RE.match(k):
            raise ValueError(f'名前に使えない文字があります: {k}')
    path = STATE_DIR / SECRETS_FILE
    try:
        lines = path.read_text(encoding='utf-8-sig').splitlines()
    except OSError:
        lines = ['# ニルヴァーナの鍵・トークン(設定画面から書き換え。git に載らない場所)']
    out, done = [], set()
    for line in lines:
        k = line.split('=', 1)[0].strip() if '=' in line and not line.lstrip().startswith('#') else None
        if k in remove:
            continue
        if k in updates:
            out.append(f'{k}={updates[k].strip()}')
            done.add(k)
            continue
        out.append(line)
    out += [f'{k}={v.strip()}' for k, v in updates.items() if k not in done]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(out) + '\n', encoding='utf-8')
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return secrets_status()


# ── 装置のログイン情報(gNMI のユーザー・パスワードと SNMP community)──
# nirvana.env(本人だけ読める)に置く。パスワードは画面に返さない(「保存済み」だけ)。
# community は入力欄に戻すため読み込みで返す(設定画面は 127.0.0.1 でしか待ち受けない)
CRED_KEYS = {'user': 'GNMI_USER', 'password': 'GNMI_PASSWORD', 'community': 'NIRVANA_SNMP_COMMUNITY'}
_NOT_FOR_NIRVANA = ('GNMI_USER', 'GNMI_PASSWORD')   # ニルヴァーナ本体には渡さない


def secrets_for_nirvana():
    """ニルヴァーナ本体に環境変数で渡す秘密(装置のパスワードは除く)"""
    return {k: v for k, v in load_secrets().items() if k not in _NOT_FOR_NIRVANA}


def creds_status():
    s = load_secrets()
    return {'user': s.get('GNMI_USER', ''), 'has_password': bool(s.get('GNMI_PASSWORD')),
            'community': s.get('NIRVANA_SNMP_COMMUNITY', ''),
            'saved': any(s.get(k) for k in CRED_KEYS.values())}


def creds_action(body):
    """save / load / delete。(ok, ログ, 状態)"""
    action = str(body.get('action') or '')
    if action == 'load':
        st = creds_status()
        if not st['saved']:
            return False, '保存されたログイン情報はありません', st
        return True, '保存したものを読み込みました(パスワードは画面に出さず、空のまま「開始」すると使います)', st
    if action == 'delete':
        save_secrets(remove=list(CRED_KEYS.values()))
        return True, ('保存したログイン情報を消しました。次の「開始」ではパスワードの入力が要ります'
                      '(動いている gnmic の設定 gnmic.yaml はそのままです。止めるには「停止」)'), creds_status()
    if action != 'save':
        return False, 'action は save / load / delete です', creds_status()
    user = str(body.get('user') or '').strip()
    password = str(body.get('password') or '')
    community = str(body.get('community') or '').strip()
    if user and not re.match(r'^[\w.@-]{1,64}$', user):
        return False, 'ユーザー名に使えない文字があります', creds_status()
    if community and not re.match(r'^[!-~]{1,64}$', community):
        return False, 'SNMP community に使えない文字があります(空白・日本語は不可)', creds_status()
    if any(c in password for c in '\r\n'):
        return False, 'パスワードに改行は入れられません', creds_status()
    if password != password.strip():
        return False, 'パスワードの前後に空白は保存できません', creds_status()
    if not (user or password or community):
        return False, '保存する値がありません(ユーザー・パスワード・community のどれかを入れてください)', creds_status()
    save_secrets({'GNMI_USER': user, 'GNMI_PASSWORD': password, 'NIRVANA_SNMP_COMMUNITY': community})
    st = creds_status()
    return True, ('保存しました: ユーザー ' + (st['user'] or '(なし)') + ' ・ パスワード ' +
                  ('あり' if st['has_password'] else 'なし') + ' ・ community ' + ('あり' if st['community'] else 'なし')
                  + '(空の欄は前の値のまま)'), st


def zabbix_check():
    """nirvana.env の ZABBIX_URL / ZABBIX_TOKEN で Zabbix につながるか(版・見えるホストの数・IF の流量のアイテムの数)"""
    sec = load_secrets()
    url, tok = sec.get('ZABBIX_URL') or ZABBIX_URL, sec.get('ZABBIX_TOKEN')
    if not tok:
        return False, '下の「鍵・トークン」に ZABBIX_TOKEN を入れて保存してください'
    try:
        from cvs.sources import Zabbix
        z = Zabbix(url=url, token=tok)
        ver = z.call('apiinfo.version', {}, auth=False)
        hosts = z.call('host.get', {'output': ['hostid', 'name']})
        items = z.call('item.get', {'output': ['itemid'], 'search': {'name': 'Bits received'}, 'countOutput': True})
    except Exception as e:  # noqa: BLE001
        if re.search(r'Session terminated|re-login|Not authori[sz]ed|Invalid parameter', str(e)):
            return False, (f'{url} には届きましたが、ZABBIX_TOKEN が違うか期限切れです({str(e)[:120]})\n'
                           'Zabbix の「ユーザー設定 → API トークン」で作り直し、「鍵・トークン」に入れ直してください')
        return False, (f'{url} につながりません: {str(e)[:200]}\n'
                       'Zabbix が動いているか(稼働状況の Zabbix の行)、URL とトークンが正しいかを確かめてください')
    names = ', '.join(h['name'] for h in hosts[:8]) + (' …' if len(hosts) > 8 else '')
    return True, (f'つながりました: Zabbix {ver}・見えるホスト {len(hosts)} 台({names})・IF の流量のアイテム {items} 個\n'
                  'モードで「Zabbix アドオン」か「両方」を選んで「開始」を押すと、この Zabbix を読みます')


# ── 稼働状況と、項目ごとの起動・停止・再起動・ログ ──────────────
def _tail(path, n=40):
    try:
        return '\n'.join(Path(path).read_text(encoding='utf-8', errors='replace').splitlines()[-n:])
    except OSError:
        return '(ログはまだありません)'


def _wsl(cmd, timeout=120, root=False):
    import start_nirvana as SN
    return SN.wsl_run(cmd, timeout=timeout, root=root)


SERVICES = [
    # 名前, 表示名, ポート(動いているかの目安), 種類
    ('zabbix', 'Zabbix(WSL の docker)', ZABBIX_WEB_PORT, 'zabbix'),
    ('gnmic', 'gnmic', 9804, 'tools'),
    ('prometheus', 'Prometheus(ヴァルハラ)', 9090, 'tools'),
    ('snmp_exporter', 'snmp_exporter', 9116, 'tools'),
    ('loki', 'Loki', LOKI_PORT, 'tools'),
    ('grafana', 'Grafana', GRAFANA_PORT, 'tools'),
    ('nirvana', 'ニルヴァーナ ネイティブ', NIRVANA_PORT, 'nirvana'),
    ('nirvana-zabbix', 'ニルヴァーナ Zabbix アドオン', NIRVANA_ZBX_PORT, 'nirvana'),
]


def _decode_wsl(b):
    """wsl.exe の出力は UTF-16LE のことが多い(NUL が混ざる)"""
    if not b:
        return ''
    if b.count(b'\x00') > len(b) // 4:
        return b.decode('utf-16-le', 'replace').replace('\ufeff', '')
    return b.decode('utf-8', 'replace')


def wsl_info(run=subprocess.run):
    """WSL の状態。wsl -l -v は WSL を起こさずに読める。
    {'installed', 'distro'(既定のディストリ), 'running', 'version', 'distros': [...] }"""
    info = {'installed': False, 'distro': None, 'running': False, 'version': None, 'distros': []}
    try:
        p = run(['wsl', '-l', '-v'], capture_output=True, timeout=15)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return info
    text = _decode_wsl(p.stdout)
    for line in text.splitlines():
        m = re.match(r'^\s*(\*)?\s*(\S.*?)\s+(Running|Stopped|Installing|Converting|Uninstalling)\s+(\d)\s*$', line)
        if not m:
            continue
        d = {'name': m.group(2), 'state': m.group(3), 'version': int(m.group(4)), 'default': bool(m.group(1))}
        info['distros'].append(d)
    if info['distros']:
        info['installed'] = True
        d = next((x for x in info['distros'] if x['default']), info['distros'][0])
        info.update(distro=d['name'], running=d['state'] == 'Running', version=d['version'])
    return info


def wsl_action(action, run=subprocess.run):
    """WSL そのものの起動・停止(wsl --shutdown は WSL の中のものを全部止める)"""
    if not on_windows():
        return False, 'WSL は Windows のときだけ扱えます'
    try:
        if action in ('stop', 'restart'):
            run(['wsl', '--shutdown'], capture_output=True, timeout=60)
            if action == 'stop':
                return True, 'WSL を止めました(Zabbix・gnmic・Prometheus なども止まります。ニルヴァーナは Windows 側なので動いたまま)'
        if action in ('start', 'restart'):
            p = run(['wsl', '-e', 'true'], capture_output=True, timeout=120)
            info = wsl_info(run)
            if info['running']:
                return True, (f"WSL({info['distro']})を起動しました。中の Zabbix・gnmic などは「前回の設定で起動」か"
                              '各行の「起動」で動かします')
            return False, 'WSL を起動できませんでした\n' + _decode_wsl(p.stdout) + _decode_wsl(p.stderr)
        if action == 'log':
            p = run(['wsl', '-l', '-v'], capture_output=True, timeout=15)
            q = run(['wsl', '--status'], capture_output=True, timeout=15)
            return True, (_decode_wsl(p.stdout) + '\n' + _decode_wsl(q.stdout)).strip()
    except FileNotFoundError:
        return False, 'WSL が見つかりません。PowerShell で「wsl --install」を実行して Ubuntu を入れてください'
    except subprocess.TimeoutExpired:
        return False, 'wsl が時間内に終わりませんでした'
    return False, '知らない操作です'


def services():
    rows = []
    if on_windows():
        w = wsl_info()
        label = f"WSL({w['distro']}、WSL{w['version']})" if w['installed'] else 'WSL(入っていません)'
        rows.append({'name': 'wsl', 'label': label, 'port': None, 'kind': 'wsl', 'up': w['running'], 'url': None,
                     'installed': w['installed']})
    for name, label, port, kind in SERVICES:
        up = port_open(port)
        url = {'zabbix': f'http://localhost:{port}/', 'prometheus': f'http://localhost:{port}/targets',
               'grafana': f'http://localhost:{port}/d/nirvana-gnmi',
               'nirvana': f'http://localhost:{port}/?view=links',
               'nirvana-zabbix': f'http://localhost:{port}/?view=links'}.get(name)
        rows.append({'name': name, 'label': label, 'port': port, 'kind': kind, 'up': up, 'url': url if up else None})
    return rows


def service_action(name, action):
    """(ok, ログ)。tools(gnmic・Prometheus 等)はまとめて扱う(gnmi-quickstart.sh restart / down)"""
    if name == 'wsl' and action in ('start', 'stop', 'restart', 'log'):
        return wsl_action(action)
    kind = next((k for n, _, _, k in SERVICES if n == name), None)
    if kind is None or action not in ('start', 'stop', 'restart', 'log'):
        return False, '知らない項目・操作です'
    if kind == 'zabbix':
        if action == 'log':
            code, out = _wsl('cd ~/zabbix 2>/dev/null && docker compose logs --tail 40 2>&1 || echo "~/zabbix が無いか docker が止まっています"')
            return True, out
        if action == 'stop':
            code, out = _wsl('cd ~/zabbix && docker compose stop 2>&1 | tail -n 5')
            return code == 0, out or 'Zabbix を止めました'
        import start_nirvana as SN
        SN._capture = out = []
        try:
            if action == 'restart':
                _wsl('cd ~/zabbix && docker compose stop >/dev/null 2>&1')
            SN.start_zabbix()
        finally:
            SN._capture = None
        return True, '\n'.join(out)
    if kind == 'tools':
        if action == 'log':
            code, out = _wsl(f'for f in {name} gnmic prometheus; do [ -f ~/nirvana-gnmi/$f.log ] || continue; '
                             'echo "== $f.log"; tail -n 20 ~/nirvana-gnmi/$f.log; done | head -n 80')
            return True, out or '(ログはまだありません)'
        if action == 'stop':
            return run_quickstart('down')
        ok, out = run_quickstart('restart')
        if ok == NO_VALUES_YET or ok == 'no_values':
            return True, out + '\n(道具は起動しました。装置からはまだ値が来ていません)'
        return bool(ok), out
    # ニルヴァーナ
    port = NIRVANA_PORT if name == 'nirvana' else NIRVANA_ZBX_PORT
    if action == 'log':
        return True, _tail(STATE_DIR / f'{name}.log')
    if action in ('stop', 'restart'):
        _stop_one(name, port)
        if action == 'stop':
            return True, f'{name} を止めました'
    import start_nirvana as SN
    cfg = STATE_DIR / f"{'nirvana-native' if name == 'nirvana' else 'nirvana-zabbix'}.yaml"
    if not cfg.exists():
        return launch_mode('native' if name == 'nirvana' else 'zabbix', tools=False, zabbix_server=False)
    env = dict(os.environ, **secrets_for_nirvana())
    if name == 'nirvana' and not env.get('NIRVANA_SNMP_COMMUNITY'):
        env['NIRVANA_SNMP_COMMUNITY'] = SN.snmp_community_from_wsl()
    SN._capture = out = []
    try:
        p = SN.launch(cfg, port, name, env)
    finally:
        SN._capture = None
    if p:
        _procs[name] = p
    return bool(p), '\n'.join(out)


# ── 自動起動(Windows のログオン時・WSL の docker) ──────────────
AUTOSTART_NAME = 'nirvana-autostart.cmd'


def _startup_dir():
    return Path(os.environ.get('APPDATA', str(Path.home()))) / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs' / 'Startup'


def _desktop_dir():
    for d in (Path(os.environ.get('USERPROFILE', str(Path.home()))) / 'OneDrive' / 'Desktop',
              Path(os.environ.get('USERPROFILE', str(Path.home()))) / 'Desktop', Path.home() / 'Desktop'):
        if d.is_dir():
            return d
    return None


def _pythonw():
    w = Path(sys.executable).with_name('pythonw.exe')
    return str(w if w.exists() else sys.executable)


def autostart_cmd_text():
    """ログオン時に、窓を出さずに設定画面を裏で起動し、前回の設定で全部を起動する"""
    return ('@echo off\r\n'
            'rem Nirvana autostart: starts the setup screen hidden and launches the last mode (created by setup_gui.py)\r\n'
            f'cd /d "{HERE}"\r\n'
            f'start "" "{_pythonw()}" "{HERE / "setup_gui.py"}" --no-open --autostart\r\n')


def autostart_status():
    st = {'windows': on_windows(), 'logon': False, 'shortcut': False, 'wsl_docker': None}
    if on_windows():
        st['logon'] = (_startup_dir() / AUTOSTART_NAME).exists()
        d = _desktop_dir()
        st['shortcut'] = bool(d and (d / 'ニルヴァーナ設定.url').exists())
    return st


def set_logon_autostart(on):
    if not on_windows():
        return False, 'Windows のときだけ使えます(Linux は systemd や cron の @reboot で python3 setup_gui.py --no-open --autostart)'
    f = _startup_dir() / AUTOSTART_NAME
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        text = autostart_cmd_text()
        try:        # cmd は ANSI のコードページで読むので、日本語のフォルダ名は mbcs(Shift_JIS)で書く
            data = text.encode('ascii') if text.isascii() else text.encode('mbcs')
        except LookupError:
            data = text.encode('utf-8')
        f.write_bytes(data)
        d = _desktop_dir()
        if d:
            (d / 'ニルヴァーナ設定.url').write_text(f'[InternetShortcut]\r\nURL=http://localhost:{_gui_port}/\r\n',
                                                  encoding='utf-8')
        return True, (f'ログオン時に自動で起動します({f})。デスクトップに「ニルヴァーナ設定」のショートカットを置きました'
                      if d else f'ログオン時に自動で起動します({f})')
    f.unlink(missing_ok=True)
    return True, '自動起動をやめました'


WSL_DOCKER_BOOT = (
    "f=/etc/wsl.conf; touch $f; "
    "if grep -q 'service docker start' $f; then echo already; exit 0; fi; "
    "if grep -q '^\\[boot\\]' $f; then "
    "  if awk '/^\\[/{s=($0==\"[boot]\")} s && /^[[:space:]]*command[[:space:]]*=/{f=1} END{exit !f}' $f; then echo other; exit 4; fi; "
    "  sed -i '/^\\[boot\\]/a command = service docker start' $f; "
    "else printf '\\n[boot]\\ncommand = service docker start\\n' >> $f; fi; echo added")


def set_wsl_docker_boot():
    """WSL が起きたときに docker も起こす(/etc/wsl.conf の [boot] command)。WSL の root で書くのでパスワード不要"""
    if not on_windows():
        return False, 'Windows の WSL のときだけ使えます'
    code, out = _wsl(WSL_DOCKER_BOOT, timeout=60, root=True)
    if 'already' in out:
        return True, 'すでに設定されています(/etc/wsl.conf の [boot] command)'
    if code == 4 or 'other' in out:
        return False, '/etc/wsl.conf の [boot] に別の command があるので書き換えませんでした。手で「; service docker start」を足してください'
    if code == 0:
        return True, '/etc/wsl.conf に [boot] command = service docker start を足しました(次に WSL が起きたときから有効)'
    return False, out or '書けませんでした'


_gui_port = 8092


def start_nirvana(form):
    """nirvana.yaml(全部入り)を書き、選んだモードのニルヴァーナを起動する。
    native → 8091(Zabbix を外す)、zabbix → 8093(Zabbix だけ、WSL の Zabbix も起こす)、both → 両方"""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    secrets = secrets_for_nirvana()
    (STATE_DIR / 'nirvana.yaml').write_text(nirvana_config(form, secrets), encoding='utf-8')
    env = dict(os.environ, **secrets, NIRVANA_SNMP_COMMUNITY=form.get('community', ''))
    return launch_mode(form.get('mode', 'native'), env, tools=False)


def launch_mode(mode, env=None, tools=True, zabbix_server=True):
    """start_nirvana.py と同じ手順で起動する(自動起動・「前回の設定で起動」・稼働状況の「起動」から使う)。(ok, ログ)"""
    import start_nirvana as SN
    if env is None:
        env = dict(os.environ, **secrets_for_nirvana())
    with _lock_launch:
        SN._capture = out = []
        try:
            started = SN.prepare_and_launch(mode, env, zabbix_server=zabbix_server, tools=tools)
        finally:
            SN._capture = None
        ok = False
        for _, _, name, p in started:
            if p:
                _procs[name] = p
                ok = True
    if not ok and not out:
        out.append('ニルヴァーナが起動できませんでした')
    return ok, '\n'.join(out)


def saved_mode():
    mode = load_defaults().get('mode') or ('both' if load_secrets().get('ZABBIX_TOKEN') else 'native')
    return mode if mode in MODES else 'native'


def launch_saved():
    """前回「開始」した設定・モードのまま起動し直す(パスワード不要。PC の再起動後・自動起動用)"""
    return launch_mode(saved_mode())


def _stop_one(name, port):
    p = _procs.pop(name, None)
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
    f = STATE_DIR / f'{name}.pid'
    try:
        os.kill(int(f.read_text(encoding='utf-8').strip()), 15)
    except (OSError, ValueError):
        pass
    for _ in range(20):
        if not port_open(port):
            break
        time.sleep(0.25)
    f.unlink(missing_ok=True)
    return not port_open(port)


def _kill_recorded_nirvana():
    """前回この画面から起動したニルヴァーナ(pid を記録してある)を止める。止めたら True"""
    return _stop_one('nirvana', NIRVANA_PORT)


def stop_nirvana():
    stopped = [n for n, port in (('nirvana', NIRVANA_PORT), ('nirvana-zabbix', NIRVANA_ZBX_PORT))
               if (n in _procs or (STATE_DIR / f'{n}.pid').exists()) and _stop_one(n, port)]
    if stopped:
        return 'ニルヴァーナを止めました(' + ' / '.join(stopped) + ')'
    return 'ニルヴァーナは動いていません(この画面から起動したもの以外は止めません)'


# ── 状態 ───────────────────────────────────────────────
def prom_query(q):
    url = 'http://127.0.0.1:9090/api/v1/query?' + urllib.parse.urlencode({'query': q})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=3) as r:
        return json.loads(r.read().decode())['data']['result']


def status():
    s = {'gnmic': port_open(9804), 'prometheus': port_open(9090), 'nirvana': port_open(NIRVANA_PORT),
         'loki': port_open(LOKI_PORT), 'grafana': port_open(GRAFANA_PORT),
         'nirvana_zbx': port_open(NIRVANA_ZBX_PORT),
         'nirvana_zbx_url': f'http://localhost:{NIRVANA_ZBX_PORT}/?view=links',
         'services': services(), 'autostart': autostart_status(), 'secrets': secrets_status(),
         'mode': saved_mode(), 'launching': _lock_launch.locked(),
         'ports': [], 'nirvana_url': f'http://localhost:{NIRVANA_PORT}/?view=links',
         'grafana_url': f'http://localhost:{GRAFANA_PORT}/d/nirvana-gnmi'}
    if s['prometheus']:
        try:
            for r in prom_query('max by (source, interface_name, oper_status) '
                                '(interfaces_interface_state_counters_in_octets)'):
                m = r['metric']
                s['ports'].append({'device': m.get('source', ''), 'port': m.get('interface_name', ''),
                                   'oper': m.get('oper_status', ''), 'in_octets': r['value'][1]})
        except Exception as e:  # noqa: BLE001
            s['prom_error'] = str(e)
    return s


# ── 画面 ───────────────────────────────────────────────
PAGE = """<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>gNMI 設定</title>
<style>
:root{--bg:#070d17;--card:#13213a;--fg:#dbe6f3;--mute:#8ba0b8;--acc:#4fd6e8;--ok:#5fe0a0;--ng:#ff5a6a;--warn:#f2a93b}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 "Meiryo","Hiragino Sans",sans-serif}
main{max-width:720px;margin:0 auto;padding:24px 16px}
h1{font-size:22px;margin:0 0 4px}p.sub{color:var(--mute);margin:0 0 20px}
.card{background:var(--card);border-radius:10px;padding:18px;margin-bottom:16px}
label{display:block;margin:10px 0 4px;color:var(--mute);font-size:13px}
input{width:100%;box-sizing:border-box;padding:10px;border-radius:6px;border:1px solid #2a3d5c;background:#0b1526;color:var(--fg);font-size:16px}
input.big{font-size:20px}
details summary{cursor:pointer;color:var(--mute);margin-top:12px}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}
button{padding:10px 18px;border:0;border-radius:6px;font-size:15px;cursor:pointer;background:#2a3d5c;color:var(--fg)}
button.main{background:var(--acc);color:#04121f;font-weight:bold}
button:disabled{opacity:.5;cursor:wait}
#msg{white-space:pre-wrap;font-family:Consolas,monospace;font-size:12.5px;max-height:320px;overflow:auto;background:#0b1526;padding:10px;border-radius:6px;display:none}
.badge{display:inline-block;padding:2px 10px;border-radius:12px;margin-right:6px;font-size:13px;background:#2a3d5c}
.on{background:var(--ok);color:#04121f}.off{background:var(--ng);color:#fff}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}td,th{padding:4px 6px;text-align:left;border-bottom:1px solid #2a3d5c}
a{color:var(--acc)}#open{display:none;font-size:17px}
.modes{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}.modes label{display:flex;gap:6px;align-items:center;margin:0;
padding:8px 12px;border:1px solid #2a3d5c;border-radius:8px;color:var(--fg);font-size:14px;cursor:pointer}
.modes input{width:auto}.modes label:has(input:checked){border-color:var(--acc);background:#0f2a40}
h2{font-size:16px;margin:0 0 6px}td button{padding:4px 10px;font-size:13px;margin-right:4px}
.sk{display:grid;grid-template-columns:1fr auto;gap:4px 8px;align-items:center}.sk small{color:var(--mute)}
.set{color:var(--ok)}.unset{color:var(--mute)}
</style></head><body><main>
<h1>gNMI で装置を見る <small style="font-size:12px;opacity:.5">版 __VER__</small></h1>
<p class="sub">装置の IP を入れて、モードを選んで「開始」を押すだけです。ユーザー・パスワード・community は「ログイン情報を保存」で保存すると、次から空のまま「開始」できます。</p>
<div class="card">
<label for="target">装置の IP(複数はカンマ区切り)</label>
<input id="target" class="big" placeholder="192.168.1.1" value="__TARGET__" autofocus>
<label for="password">パスワード(装置の gNMI 用のユーザー)</label>
<input id="password" type="password" autocomplete="current-password">
<label for="community">SNMP community(読み取り用。空にすると SNMP は使わない。経路表・CPU も見えるようになる)</label>
<input id="community" value="public" autocomplete="off">
<label style="display:flex;gap:8px;align-items:center;color:var(--fg);font-size:15px"><input id="loki" type="checkbox" style="width:auto" __LOKI__>
Grafana と Loki も動かす(syslog を Grafana でも見る。初回は約 150 MB を取ってきます)</label>
<label>モード</label>
<div class="modes">
<label><input type="radio" name="mode" value="native" __M_NATIVE__>ネイティブ(8091: gNMI・SNMP → ヴァルハラ、syslog を直接受ける)</label>
<label><input type="radio" name="mode" value="zabbix" __M_ZABBIX__>Zabbix アドオン(8093: 既存の Zabbix を読むだけ。パスワード不要)</label>
<label><input type="radio" name="mode" value="both" __M_BOTH__>両方を並べる(8091 と 8093)</label>
</div>
<div class="row" style="margin-top:6px">
<button id="c_save" title="入力したユーザー・パスワード・community をこの PC に保存します(空の欄は前の値のまま)">ログイン情報を保存</button>
<button id="c_load" title="保存したユーザー・community を欄に戻します(パスワードは画面に出しません)">保存したものを読み込む</button>
<button id="c_del" title="保存したユーザー・パスワード・community を消します">保存したものを削除</button>
</div>
<p class="sub" id="c_note" style="margin:4px 0 0"></p>
<details><summary>詳しい設定(ふつうは変えなくてよい)</summary>
<label for="ports">見るポート(カンマ区切り)</label><input id="ports" value="__PORTS__">
<label for="user">ユーザー</label><input id="user" value="__USER__">
</details>
<div class="row">
<button class="main" id="start">開始</button>
<button id="stop">停止</button>
<button id="relaunch" title="前回「開始」した設定・モードのまま、パスワードを入れずに全部を起動します(PC の再起動の後に)">前回の設定で起動</button>
<button id="free" title="前に手で起動した gnmic・Prometheus を止めます">手で起動したものを止める</button>
</div></div>
<div class="card"><h2>稼働状況</h2>
<table id="svc"></table><pre id="svclog" style="display:none;white-space:pre-wrap;font-family:Consolas,monospace;font-size:12px;max-height:260px;overflow:auto;background:#0b1526;padding:8px;border-radius:6px"></pre></div>
<div class="card"><h2>鍵・トークン</h2>
<p class="sub" style="margin:0 0 8px">入れた値はこの PC の <code id="spath"></code> に保存し、画面には「設定済み」としか出しません。空のまま保存した欄は変えません。</p>
<div class="sk" id="sk"></div>
<div class="row"><button id="ssave">保存</button><button id="zcheck" title="ZABBIX_URL と ZABBIX_TOKEN で Zabbix につながるか確かめます">Zabbix につながるか試す</button></div></div>
<div class="card"><h2>自動起動</h2>
<label style="display:flex;gap:8px;align-items:center;color:var(--fg);font-size:15px"><input id="as_logon" type="checkbox" style="width:auto">
Windows にサインインしたら、前回の設定で全部を自動で起動する(窓は出さない。デスクトップに「ニルヴァーナ設定」のショートカットを置く)</label>
<div class="row"><button id="as_docker">WSL を起こしたら docker も起動するようにする</button></div>
<p class="sub" id="as_note" style="margin:8px 0 0"></p></div>
<div class="card"><div id="badges"></div><p><a id="open" target="_blank">ニルヴァーナの画面を開く ›</a> <a id="openz" target="_blank" style="display:none;margin-left:16px">Zabbix アドオンの画面 ›</a> <a id="flows" target="_blank" style="display:none;margin-left:16px">フロー集計 ›</a> <a id="grafana" target="_blank" style="display:none;margin-left:16px">Grafana ›</a></p>
<table id="ports_t"></table><pre id="msg"></pre></div>
</main><script>
const $=id=>document.getElementById(id);
function say(t){const m=$('msg');m.style.display='block';m.textContent=t;m.scrollTop=m.scrollHeight}
function busy(b){for(const id of ['start','stop','free','relaunch'])$(id).disabled=b}
const esc=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const modeVal=()=>(document.querySelector('input[name=mode]:checked')||{}).value||'native';
let skDrawn=false;
async function post(path,body){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});return r.json()}
async function refresh(){
  const s=await (await fetch('/api/status')).json();
  const b=(n,v)=>`<span class="badge ${v?'on':'off'}">${n} ${v?'動作中':'停止'}</span>`;
  $('badges').innerHTML='';
  $('grafana').href=s.grafana_url;$('grafana').style.display=s.grafana?'inline':'none';
  $('open').href=s.nirvana_url;$('open').style.display=s.nirvana?'inline':'none';
  $('openz').href=s.nirvana_zbx_url;$('openz').style.display=s.nirvana_zbx?'inline':'none';
  $('svc').innerHTML='<tr><th>項目</th><th>状態</th><th>操作</th></tr>'+s.services.map(v=>`<tr><td>${v.url?`<a href="${esc(v.url)}" target="_blank">${esc(v.label)}</a>`:esc(v.label)} ${v.port?`<small style="color:var(--mute)">:${v.port}</small>`:''}</td>
    <td><span class="badge ${v.up?'on':'off'}">${v.up?'動作中':'停止'}</span></td>
    <td>${v.kind==='tools'&&v.name!=='gnmic'?'':`<button data-n="${v.name}" data-a="start">起動</button><button data-n="${v.name}" data-a="stop">停止</button><button data-n="${v.name}" data-a="restart">再起動</button>`}<button data-n="${v.name}" data-a="log">ログ</button></td></tr>`).join('')+
    '<tr><td colspan="3"><small style="color:var(--mute)">gnmic・Prometheus・snmp_exporter・Loki・Grafana はまとめて動きます(gnmic の行の操作で全部)</small></td></tr>';
  $('spath').textContent=s.secrets.path;
  if(!skDrawn){skDrawn=true;$('sk').innerHTML=s.secrets.known.map(k=>`<label for="sk_${k.key}" style="grid-column:1/-1;margin-top:8px">${esc(k.label)} <b>${k.key}</b> <span id="st_${k.key}"></span></label>
    <input id="sk_${k.key}" type="password" autocomplete="off" placeholder="変えないなら空のまま"><button data-rm="${k.key}" title="nirvana.env から消す">消す</button>`).join('')+
    (s.secrets.others.length?`<small style="grid-column:1/-1">ほかに入っているもの: ${s.secrets.others.map(esc).join(', ')}</small>`:'');}
  for(const k of s.secrets.known){const e=$('st_'+k.key);if(e)e.innerHTML=k.set?'<span class="set">設定済み</span>':'<span class="unset">未設定</span>'}
  $('as_logon').checked=s.autostart.logon;$('as_logon').disabled=!s.autostart.windows;$('as_docker').disabled=!s.autostart.windows;
  $('as_note').textContent=s.autostart.windows?(s.autostart.logon?'自動起動: 有効(前回のモード: '+s.mode+')':'自動起動: 無効'):'自動起動の設定は Windows のときだけ使えます';
  if(s.launching)say('起動しています…(前回の設定)');
  $('flows').href=s.nirvana_url.split('?')[0].replace(/[/]$/,'')+'/flows';$('flows').style.display=s.nirvana?'inline':'none';
  $('ports_t').innerHTML=s.ports.length?'<tr><th>装置</th><th>ポート</th><th>状態</th><th>受信バイト</th></tr>'+
    s.ports.map(p=>`<tr><td>${p.device}</td><td>${p.port}</td><td>${p.oper}</td><td>${Number(p.in_octets).toLocaleString()}</td></tr>`).join(''):'';
}
$('start').onclick=async()=>{
  busy(true);say('準備しています(初回は gnmic・Prometheus の取得で数分かかることがあります)…');
  try{await post('/api/up',{target:$('target').value,ports:$('ports').value,user:$('user').value,password:$('password').value,community:$('community').value,loki:$('loki').checked,mode:modeVal()});
    await waitResult(true);}
  catch(e){say('エラー: '+e)}busy(false);refresh();
};
// 結果は裏で作るので、終わるまで取りに行く(画面を開き直しても続きが見える)
async function waitResult(open){
  const t0=Date.now();
  for(;;){
    let j;try{j=await (await fetch('/api/result')).json()}catch(e){await new Promise(r=>setTimeout(r,3000));continue}
    if(!j.running){const r=j.result;if(r){say((r.ok?'うまくいきました\\n\\n':'うまくいきませんでした\\n\\n')+r.log);
      if(open&&r.ok&&r.nirvana_url)window.open(r.nirvana_url,'_blank');}return}
    say(`準備しています… ${Math.round((Date.now()-t0)/1000)} 秒(初回はダウンロードで数分かかることがあります)`);refresh();
    await new Promise(r=>setTimeout(r,3000));
  }
}
$('stop').onclick=async()=>{busy(true);const r=await post('/api/down');say(r.log);busy(false);refresh()};
$('free').onclick=async()=>{busy(true);const r=await post('/api/free');say(r.log);busy(false);refresh()};
$('relaunch').onclick=async()=>{busy(true);say('前回の設定で起動しています(Zabbix・gnmic・Prometheus・ニルヴァーナ)…');const r=await post('/api/relaunch');say((r.ok?'起動しました\\n\\n':'うまくいきませんでした\\n\\n')+r.log);busy(false);refresh()};
$('svc').onclick=async e=>{const b=e.target.closest('button');if(!b)return;const n=b.dataset.n,a=b.dataset.a;
  if(n==='wsl'&&(a==='stop'||a==='restart')&&!confirm('WSL を止めると、中の Zabbix・gnmic・Prometheus なども止まります。よろしいですか?'))return;
  const lg=$('svclog');lg.style.display='block';lg.textContent=(a==='log'?'ログを読んでいます…':'実行しています…');
  b.disabled=true;const r=await post('/api/service',{name:n,action:a});b.disabled=false;lg.textContent=(r.ok?'':'うまくいきませんでした\\n')+(r.log||'');refresh()};
$('ssave').onclick=async()=>{const set={};for(const i of document.querySelectorAll('#sk input')){if(i.value.trim())set[i.id.slice(3)]=i.value.trim()}
  const r=await post('/api/secrets',{set});say(r.log);if(r.ok)for(const i of document.querySelectorAll('#sk input'))i.value='';refresh()};
$('sk').onclick=async e=>{const k=e.target.dataset&&e.target.dataset.rm;if(!k)return;if(!confirm(k+' を nirvana.env から消しますか?'))return;
  const r=await post('/api/secrets',{remove:[k]});say(r.ok?k+' を消しました':r.log);refresh()};
$('zcheck').onclick=async()=>{say('Zabbix につないでいます…');const r=await post('/api/zabbix_check');say((r.ok?'':'うまくいきませんでした\\n')+r.log)};
$('as_logon').onchange=async()=>{const r=await post('/api/autostart',{what:'logon',on:$('as_logon').checked});say(r.log);refresh()};
function credNote(c){
  $('c_note').textContent=c&&c.saved?('保存済み: ユーザー '+(c.user||'(なし)')+' ・ パスワード '+(c.has_password?'あり':'なし')+' ・ community '+(c.community?'あり':'なし')):'ログイン情報は保存されていません';
  $('password').placeholder=c&&c.has_password?'保存済み(ユーザー '+(c.user||$('user').value)+')を使うなら空のまま。変えるときだけ入力':'';
}
$('c_save').onclick=async()=>{const r=await post('/api/creds',{action:'save',user:$('user').value,password:$('password').value,community:$('community').value});
  say(r.log);if(r.ok)$('password').value='';credNote(r.creds)};
$('c_load').onclick=async()=>{const r=await post('/api/creds',{action:'load'});say(r.log);
  if(r.ok){if(r.creds.user)$('user').value=r.creds.user;if(r.creds.community)$('community').value=r.creds.community;$('password').value=''}credNote(r.creds)};
$('c_del').onclick=async()=>{if(!confirm('保存したユーザー・パスワード・community を消しますか?'))return;
  const r=await post('/api/creds',{action:'delete'});say(r.log);credNote(r.creds)};
post('/api/creds',{action:'load'}).then(r=>{credNote(r.creds);if(r.ok&&r.creds.community)$('community').value=r.creds.community}).catch(()=>{});
$('as_docker').onclick=async()=>{const r=await post('/api/autostart',{what:'wsl_docker'});say(r.log)};
refresh();setInterval(refresh,10000);
fetch('/api/result').then(r=>r.json()).then(j=>{if(j.running){busy(true);waitResult(false).then(()=>{busy(false);refresh()})}});
</script></body></html>"""


def page(defaults):
    return (PAGE.replace('__TARGET__', html.escape(defaults.get('target', '')))
            .replace('__PORTS__', html.escape(defaults.get('ports', 'Gi1/0/1')))
            .replace('__USER__', html.escape(defaults.get('user', 'admin')))
            .replace('__LOKI__', 'checked' if defaults.get('loki', True) else '')
            .replace('__M_NATIVE__', 'checked' if defaults.get('mode', 'native') == 'native' else '')
            .replace('__M_ZABBIX__', 'checked' if defaults.get('mode') == 'zabbix' else '')
            .replace('__M_BOTH__', 'checked' if defaults.get('mode') == 'both' else '')
            .replace('__VER__', GUI_VERSION))


def load_defaults():
    try:
        return json.loads((STATE_DIR / 'last.json').read_text(encoding='utf-8'))
    except Exception:  # noqa: BLE001
        return {}


def saved_password_user():
    """保存したパスワードがあれば、そのユーザー(ユーザーを保存していなければ前回のユーザー)。無ければ None"""
    s = load_secrets()
    if not s.get('GNMI_PASSWORD'):
        return None
    return s.get('GNMI_USER') or load_defaults().get('user') or 'admin'


def do_up(body):
    try:
        form = parse_form(body, saved_user=saved_password_user())
    except ValueError as e:
        return {'ok': False, 'log': str(e)}
    if not form['password'] and form['mode'] != 'zabbix':
        form['password'] = load_secrets().get('GNMI_PASSWORD', '')    # 保存したもの(同じユーザーのときだけここに来る)
    with _lock:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        (STATE_DIR / 'last.json').write_text(json.dumps(
            {'target': ','.join(form['targets']), 'ports': ','.join(form['ports']), 'user': form['user'],
             'loki': form['loki'], 'mode': form['mode']}),
            encoding='utf-8')   # パスワードは保存しない
        if form['mode'] == 'zabbix':
            # Zabbix アドオンモード: 装置に gNMI でつながないので gnmic・Prometheus は使わない
            if not load_secrets().get('ZABBIX_TOKEN'):
                return {'ok': False, 'log': 'Zabbix アドオンモードには ZABBIX_TOKEN が要ります。'
                                            '下の「鍵・トークン」に入れて保存してから、もう一度「開始」を押してください'}
            ok2, log2 = start_nirvana(form)
            return {'ok': ok2, 'log': log2,
                    'nirvana_url': f'http://localhost:{NIRVANA_ZBX_PORT}/?view=links' if ok2 else None}
        ok, log = run_quickstart('up', form)
        no_values = ok == 'no_values'
        if not ok:
            if 'すでに使われています' in log:
                log += '\n\n→「手で起動したものを止める」を押してから、もう一度「開始」を押してください'
            return {'ok': False, 'log': log}
        if form.get('community') and not no_values:
            snmp_ok, text = snmp_check(form)
            log += '\n' + text
            if not snmp_ok:
                form = dict(form, community='')
        # 装置から値が来なくてもニルヴァーナは起動する(装置が動き出せば、そのまま値が入る。
        # SNMP も装置が止まっているだけかもしれないので外さない)
        ok2, log2 = start_nirvana(form)
        if ok2 and no_values:
            log2 = ('注意: 装置からまだ値が届いていません(装置が止まっている・IP やパスワードの違い・装置の gNMI の設定)。\n'
                    '      ニルヴァーナは起動しました。装置が動き出せば、そのまま値が入ります。\n' + log2)
        if ok2 and form.get('loki'):
            log2 += (f'\nGrafana: http://localhost:{GRAFANA_PORT}/d/nirvana-gnmi(見るだけならログイン不要。編集は admin / admin)'
                     f'\nsyslog はニルヴァーナが受け、その写しを Loki(:{LOKI_PORT})に送ります')
        return {'ok': ok2, 'log': log + '\n' + log2,
                'nirvana_url': f'http://localhost:{NIRVANA_PORT}/?view=links' if ok2 else None}


_job = {'running': False, 'result': None, 'started': None}


def start_up(body):
    """「開始」を裏で動かす(数分かかることがあるので、画面は /api/result を取りに来る)"""
    with _lock:
        if _job['running']:
            return {'started': False, 'running': True}
        _job.update(running=True, result=None, started=time.time())

    def work():
        try:
            r = do_up(body)
        except Exception as e:  # noqa: BLE001
            r = {'ok': False, 'log': f'途中で失敗しました: {e}'}
        _job.update(running=False, result=r)
    threading.Thread(target=work, daemon=True).start()
    return {'started': True, 'running': True}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype='application/json; charset=utf-8'):
        data = body.encode('utf-8') if isinstance(body, str) else body
        try:
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
            pass        # ブラウザが先に切った(画面を閉じた・再読み込みした)

    def do_GET(self):
        if self.path == '/' or self.path.startswith('/?'):
            return self._send(200, page(load_defaults()), 'text/html; charset=utf-8')
        if self.path == '/api/status':
            return self._send(200, json.dumps(status(), ensure_ascii=False))
        if self.path == '/api/result':
            return self._send(200, json.dumps(dict(_job), ensure_ascii=False))
        self._send(404, '{}')

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(n) or b'{}')
        except ValueError:
            body = {}
        if self.path == '/api/up':
            return self._send(200, json.dumps(start_up(body), ensure_ascii=False))
        if self.path == '/api/down':
            ok, log = run_quickstart('down')
            return self._send(200, json.dumps({'ok': ok, 'log': log + '\n' + stop_nirvana()}, ensure_ascii=False))
        if self.path == '/api/free':
            ok, log = stop_manual()
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        if self.path == '/api/secrets':
            try:
                st = save_secrets(body.get('set') or {}, body.get('remove') or [])
            except ValueError as e:
                return self._send(200, json.dumps({'ok': False, 'log': str(e)}, ensure_ascii=False))
            return self._send(200, json.dumps({'ok': True, 'log': '保存しました(次にニルヴァーナを起動したときから使われます)',
                                               'secrets': st}, ensure_ascii=False))
        if self.path == '/api/service':
            ok, log = service_action(str(body.get('name', '')), str(body.get('action', '')))
            return self._send(200, json.dumps({'ok': bool(ok), 'log': log}, ensure_ascii=False))
        if self.path == '/api/zabbix_check':
            ok, log = zabbix_check()
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        if self.path == '/api/relaunch':
            ok, log = launch_saved()
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        if self.path == '/api/creds':
            ok, log, st = creds_action(body)
            return self._send(200, json.dumps({'ok': ok, 'log': log, 'creds': st}, ensure_ascii=False))
        if self.path == '/api/autostart':
            what, on = body.get('what'), bool(body.get('on'))
            ok, log = set_wsl_docker_boot() if what == 'wsl_docker' else set_logon_autostart(on)
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        self._send(404, '{}')


def _is_setup_gui(port):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                f'http://127.0.0.1:{port}/api/status', timeout=3) as r:
            return 'services' in json.loads(r.read().decode())
    except Exception:  # noqa: BLE001
        return False


def _autostart_run():
    ok, log = launch_saved()
    _job.update(running=False, result={'ok': ok, 'log': '自動起動(前回の設定)\n' + log,
                                       'nirvana_url': None})


class _Server(ThreadingHTTPServer):
    allow_reuse_address = False   # Windows の SO_REUSEADDR は二重起動を許してしまう


def main(argv=None):
    ap = argparse.ArgumentParser(description='gNMI 設定画面')
    ap.add_argument('--port', type=int, default=8092)
    ap.add_argument('--no-open', action='store_true', help='ブラウザを開かない')
    ap.add_argument('--autostart', action='store_true',
                    help='起動したら前回の設定・モードで全部を起動する(ログオン時の自動起動用。パスワード不要)')
    a = ap.parse_args(argv)
    global _gui_port
    _gui_port = a.port
    if not QUICKSTART.exists():
        sys.exit(f'{QUICKSTART} がありません')
    if not on_windows() and not shutil.which('bash'):
        sys.exit('bash がありません')
    if port_open(a.port):
        url = f'http://localhost:{a.port}/'
        if _is_setup_gui(a.port):
            # 自動起動などで、もう裏で動いている。画面を開くだけにする
            print(f'設定画面はもう動いています: {url}', flush=True)
            if not a.no_open:
                webbrowser.open(url)
            return
        # Windows では同じポートに2つ目が bind できてしまい、古い設定画面が答え続けることがある
        sys.exit(f'{a.port} 番はもう使われています。前に開いた設定画面(黒いウィンドウ)をすべて閉じてから、'
                 'もう一度起動してください')
    srv = _Server(('127.0.0.1', a.port), Handler)   # この PC の中からだけ開ける
    url = f'http://localhost:{a.port}/'
    print(f'設定画面: {url}(閉じるときはこの画面で Ctrl + C)  版 {GUI_VERSION}', flush=True)
    if not a.no_open:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    if a.autostart:
        threading.Thread(target=_autostart_run, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_nirvana()


if __name__ == '__main__':
    main()
