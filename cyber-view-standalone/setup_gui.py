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
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUICKSTART = HERE / 'gnmi-quickstart.sh'
STATE_DIR = Path(os.environ.get('NIRVANA_SETUP_DIR', Path.home() / '.nirvana-gnmi'))
GUI_VERSION = '29'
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
    if not targets and str(d.get('mode') or 'native').lower() != 'zabbix':
        raise ValueError('装置の IP を入れてください(アドオンモードなら空でよい: Zabbix・LibreNMS から装置を取り込みます)')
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
    if secrets.get('LIBRENMS_TOKEN') and secrets.get('LIBRENMS_URL'):
        # LibreNMS の装置の状態・ポートの流量・警報・イベントログ(読むだけ)。装置は管理 IP で結び付く
        lines += ['  librenms:', f'    url: {secrets["LIBRENMS_URL"]}', '    token: ${LIBRENMS_TOKEN}']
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
    ('LIBRENMS_URL', 'LibreNMS の URL(例 http://192.168.1.50。アドオンモードで読む)'),
    ('LIBRENMS_TOKEN', 'LibreNMS の API トークン(読み取りだけの利用者のもので可)'),
    ('NIRVANA_SNMP_COMMUNITY', 'SNMP community(自動起動のとき使う。空なら WSL の設定から読む)'),
    ('ANTHROPIC_API_KEY', 'Claude の API キー(AI ログ解析)'),
    ('GROQ_API_KEY', 'Groq の API キー(AI ログ解析)'),
    ('NIRVANA_AI_PROVIDER', 'AI ログ解析で使うもの(ollama など)'),
    ('OLLAMA_URL', 'Ollama の URL(既定 http://localhost:11434。「AI に次の手を聞く」もこれを使う)'),
    ('OLLAMA_MODEL', 'Ollama のモデル名(例 qwen2.5:7b。空なら入っているものの先頭)'),
    ('NIRVANA_EDGE_URLS', 'エッジ監視で見るサイト(カンマ区切り。例 会社サイト|https://www.example.com/)'),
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


def addon_inventory(secrets=None, probe=True):
    """Zabbix・LibreNMS に登録済みの装置から、ニルヴァーナの設定(dict)を作る。(cfg or None, 説明の行)
    装置・IF・IF の IP を読み、同じ /30・/31 の 2 台と LibreNMS の LLDP/CDP をリンクにする。読むだけ"""
    from cvs import installer as I
    from cvs.link_evidence import norm_if
    s = load_secrets() if secrets is None else secrets
    notes, parts, srcs, log_hosts = [], [], {}, []
    if s.get('ZABBIX_TOKEN'):
        url = s.get('ZABBIX_URL') or ZABBIX_URL
        try:
            from cvs.sources import Zabbix
            meta = {}
            inv = I.zabbix_inventory(Zabbix(url=url, token=s['ZABBIX_TOKEN']), probe=probe, notes=notes, meta=meta,
                                     snmp_community=s.get('NIRVANA_SNMP_COMMUNITY') or None)
            parts.append(inv)
            log_hosts = meta.get('log_hosts') or []
            notes.insert(0, f'Zabbix: 装置 {len(inv)} 台')
            srcs['zabbix'] = {'url': url, 'token': '${ZABBIX_TOKEN}', **({'log_hosts': log_hosts} if log_hosts else {})}
        except Exception as e:  # noqa: BLE001
            notes.insert(0, f'Zabbix: 読めませんでした({str(e)[:120]})')
    lnms_links = []
    if s.get('LIBRENMS_TOKEN') and s.get('LIBRENMS_URL'):
        try:
            from cvs.sources import LibreNMS
            meta = {}
            inv = I.librenms_inventory(LibreNMS(url=s['LIBRENMS_URL'], token=s['LIBRENMS_TOKEN']), notes=notes, meta=meta)
            parts.append(inv)
            lnms_links = meta.get('links') or []
            notes.insert(0, f'LibreNMS: 装置 {len(inv)} 台')
            srcs['librenms'] = {'url': s['LIBRENMS_URL'], 'token': '${LIBRENMS_TOKEN}'}
        except Exception as e:  # noqa: BLE001
            notes.insert(0, f'LibreNMS: 読めませんでした({str(e)[:120]})')
    merged = I.merge_inventories(*parts)
    if not merged:
        return None, notes or ['ZABBIX_TOKEN か LIBRENMS_URL・LIBRENMS_TOKEN を「つなぎ先」タブで入れてください']
    cfg = I.build_config({'devices': merged, 'prometheus': None, 'loki': None, 'zabbix': None,
                          'mrtg': [], 'cacti': [], 'cacti_db': None}, title='ADD-ON')
    # LibreNMS の LLDP/CDP のつながりを足す(/30・/31 の推定と重ならないものだけ)
    did_of = {}
    for dv in cfg['devices']:
        for k in (dv.get('librenms_host'), dv['hostname'], dv.get('mgmt_ip')):
            if k:
                did_of[str(k).lower()] = dv['id']
    used = {(ln['a'], norm_if(ln['a_if'])) for ln in cfg['links']} | {(ln['b'], norm_if(ln['b_if'])) for ln in cfg['links']}
    for host_a, if_a, host_b, if_b in lnms_links:
        a = did_of.get(str(host_a).lower()) or next((dv['id'] for dv in cfg['devices'] if dv['hostname'] == host_a), None)
        b = did_of.get(str(host_b).lower())
        if a and b and a != b and (a, norm_if(if_a)) not in used and (b, norm_if(if_b)) not in used:
            cfg['links'].append({'a': a, 'a_if': if_a, 'b': b, 'b_if': if_b})
            used |= {(a, norm_if(if_a)), (b, norm_if(if_b))}
    cfg['sources'] = srcs
    notes.append(f"ニルヴァーナの装置 {len(cfg['devices'])} 台・リンク {len(cfg['links'])} 本")
    return cfg, notes


def addon_preview():
    """「取り込める装置を確かめる」: 何台・どの装置・何本のリンクを取り込むか(起動はしない)"""
    cfg, notes = addon_inventory()
    if not cfg:
        return False, '\n'.join(notes)
    lines = [*notes, '']
    for dv in cfg['devices'][:30]:
        ips = sum(1 for i in dv['interfaces'] if i.get('ip'))
        lines.append(f"・{dv['hostname']}({dv.get('mgmt_ip') or 'IP なし'}・{dv['type']})IF {len(dv['interfaces'])} 個"
                     f"(IP あり {ips})")
    if len(cfg['devices']) > 30:
        lines.append(f"…ほか {len(cfg['devices']) - 30} 台")
    for ln in cfg['links'][:20]:
        lines.append(f"  リンク: {ln['a']} {ln['a_if']} ⇄ {ln['b']} {ln['b_if']}")
    if not cfg['links']:
        lines.append('  リンク: 見つかりません(IF の IP が /30・/31 で向かい合う 2 台か、LibreNMS の LLDP/CDP が要ります)')
    lines.append('')
    lines.append('モードで「アドオン」を選び、装置の IP は空のまま「開始」を押すと、この内容で起動します')
    return True, '\n'.join(lines)


def addon_config_text(cfg):
    import yaml
    return ('# 設定画面が Zabbix・LibreNMS から取り込んだ装置(「開始」のたびに作り直す)\n'
            + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=200))


def has_addon(secrets=None):
    """アドオンモードで読む既存の監視(Zabbix・LibreNMS)のトークンがあるか"""
    s = load_secrets() if secrets is None else secrets
    return bool(s.get('ZABBIX_TOKEN') or (s.get('LIBRENMS_TOKEN') and s.get('LIBRENMS_URL')))


def _config_devices():
    """前回「開始」で作った nirvana.yaml の装置(無ければ空)"""
    try:
        import yaml
        cfg = yaml.safe_load((STATE_DIR / 'nirvana.yaml').read_text(encoding='utf-8')) or {}
    except Exception:  # noqa: BLE001
        return []
    return [d for d in cfg.get('devices') or [] if d.get('snmp', True) is not False and d.get('type') != 'pc']


def edge_check():
    """nirvana.env の NIRVANA_EDGE_URLS のサイトへ1回ずつつなぐ。(ok, ログ)"""
    from cvs import edge_watch as E
    try:
        ts = [E.check_target(t) for t in E.parse_targets(load_secrets().get('NIRVANA_EDGE_URLS', ''))]
    except ValueError as e:
        return False, str(e)
    if not ts:
        return False, '「つなぎ先」タブの「エッジ監視(CDN)」にサイトの URL を入れて保存してください'
    if len(ts) > E.MAX_TARGETS:
        return False, f'宛先は {E.MAX_TARGETS} 件までです(今 {len(ts)} 件)'
    from concurrent.futures import ThreadPoolExecutor
    lines, ok = [], True
    with ThreadPoolExecutor(max_workers=6) as ex:
        rs = list(ex.map(lambda t: E.probe(t['url'], timeout=8), ts))
    for t, r in zip(ts, rs):
        ok = ok and bool(r['status'])
        lines.append(E.summary_line(t['name'], r, t['url']))
        if t['origin']:
            o = E.probe(t['url'], origin=t['origin'], timeout=8)
            lines.append(f"   オリジン {t['origin']}: " + (f"HTTP {o['status']}、{o['ttfb_ms']:.0f}ms" if o['status'] else o['error']))
    return ok, '\n'.join(lines + ['', 'ニルヴァーナを起動し直すと、画面の EDGE に出ます'])


def edge_add_cloud(cloud='AWS'):
    """クラウド(AWS / Azure / Google Cloud)のリージョンまでの遅延を見る宛先を、今の一覧に足す(入っているものは足さない)"""
    from cvs import edge_watch as E
    ts = E.parse_targets(load_secrets().get('NIRVANA_EDGE_URLS', ''))
    if cloud not in E.CLOUD_TARGETS:
        return False, '知らないクラウドです'
    new = [c for c in E.CLOUD_TARGETS[cloud] if c['url'] not in {t['url'] for t in ts}]
    if not new:
        return True, f'{cloud} の宛先は、もう入っています'
    if len(ts) + len(new) > E.MAX_TARGETS:
        return False, f'宛先は {E.MAX_TARGETS} 件までなので足せませんでした(今 {len(ts)} 件)'
    save_secrets({'NIRVANA_EDGE_URLS': E.target_text(ts + new).replace('\n', ',')})
    return True, '足しました: ' + '、'.join(c['name'] for c in new) + '\nニルヴァーナを起動し直すと測り始めます。1 週間ぶんの履歴は、画面の EDGE の「履歴」で見られます'


def librenms_check(now=None):
    """nirvana.env の LIBRENMS_URL / LIBRENMS_TOKEN で LibreNMS につながるか、何を持ってこられるか。(ok, ログ)"""
    sec = load_secrets()
    url, tok = sec.get('LIBRENMS_URL'), sec.get('LIBRENMS_TOKEN')
    if not url or not tok:
        return False, '「つなぎ先」タブに LIBRENMS_URL と LIBRENMS_TOKEN を入れて保存してください'
    now = time.time() if now is None else now
    try:
        from cvs.sources import LibreNMS
        L = LibreNMS(url=url, token=tok)
        sysinfo = (L.get('system').get('system') or [{}])[0]
        devs = L.devices()
    except Exception as e:  # noqa: BLE001
        if 'トークン' in str(e):
            return False, (f'{url} には届きましたが、LIBRENMS_TOKEN が違うか権限がありません\n'
                           'LibreNMS の「API Settings」でトークンを作り直し、「つなぎ先」タブで入れ直してください')
        return False, (f'{url} につながりません: {str(e)[:200]}\n'
                       'LibreNMS が動いているか、URL(http:// から)とトークンが正しいかを確かめてください')
    out = [f"つながりました: LibreNMS {sysinfo.get('local_ver') or '(版は不明)'}"]
    down = [d for d in devs if d['up'] is False]
    out.append(f'・装置 {len(devs)} 台' + (f"(応答なし {len(down)} 台: {', '.join(d['hostname'] for d in down[:5])})" if down else ''))
    errors = []
    try:
        ports = L.ports()
        n = sum(len(v) for v in ports.values())
        rated = sum(1 for v in ports.values() for e in v.values() if e.get('in_bps') or e.get('out_bps'))
        out.append(f'・ポート {n} 個(流量の値があるもの {rated} 個)')
    except Exception as e:  # noqa: BLE001
        errors.append(f'ポート: {str(e)[:100]}')
    try:
        al = L.alerts()
        out.append(f'・発報中の警報 {len(al)} 件' + (f"({', '.join(a['hostname'] + ' ' + a['name'] for a in al[:3])})" if al else ''))
    except Exception as e:  # noqa: BLE001
        errors.append(f'警報: {str(e)[:100]}')
    try:
        ev = sum(len(L.eventlog(d['hostname'], now - 3600, limit=100)) for d in devs[:20])
        out.append(f'・直近 1 時間のイベントログ {ev} 件' + ('(装置が多いので先頭 20 台だけ数えました)' if len(devs) > 20 else ''))
    except Exception as e:  # noqa: BLE001
        errors.append(f'イベントログ: {str(e)[:100]}')
    try:
        lk = L.links()
        out.append(f'・リンク情報(LLDP/CDP) {len(lk)} 本' if lk else '・リンク情報(LLDP/CDP)なし')
    except Exception as e:  # noqa: BLE001
        errors.append(f'リンク: {str(e)[:100]}')
    cdevs = _config_devices()
    if cdevs:
        keys = {}
        for d in devs:
            for k in (d['hostname'], d['sysName'], d['ip']):
                if k:
                    keys[str(k).lower()] = d
        matched, missing = [], []
        for c in cdevs:
            cand = [c.get('librenms_host'), c.get('hostname'), c.get('mgmt_ip'), c.get('id')]
            cand += [i.get('ip') for i in c.get('interfaces') or []]
            (matched if any(str(x).lower() in keys for x in cand if x) else missing).append(c.get('hostname') or c['id'])
        out.append(f'・ニルヴァーナの装置 {len(cdevs)} 台のうち {len(matched)} 台が LibreNMS と結び付きます'
                   + (f"(結び付かない: {', '.join(missing[:5])})" if missing else ''))
    else:
        out.append('・ニルヴァーナの装置はまだありません(「開始」を 1 回押すと、結び付くかも確かめられます)')
    if errors:
        out.append('読めなかったもの: ' + ' / '.join(errors))
    out.append('モードで「アドオン」か「両方」を選んで「開始」を押すと、この LibreNMS を読みます')
    return True, '\n'.join(out)


def zabbix_check():
    """nirvana.env の ZABBIX_URL / ZABBIX_TOKEN で Zabbix につながるか(版・見えるホストの数・IF の流量のアイテムの数)"""
    sec = load_secrets()
    url, tok = sec.get('ZABBIX_URL') or ZABBIX_URL, sec.get('ZABBIX_TOKEN')
    if not tok:
        return False, '「つなぎ先」タブに ZABBIX_TOKEN を入れて保存してください'
    try:
        from cvs.sources import Zabbix
        z = Zabbix(url=url, token=tok)
        ver = z.call('apiinfo.version', {}, auth=False)
        hosts = z.call('host.get', {'output': ['hostid', 'name']})
        items = z.call('item.get', {'output': ['itemid'], 'search': {'name': 'Bits received'}, 'countOutput': True})
    except Exception as e:  # noqa: BLE001
        if re.search(r'Session terminated|re-login|Not authori[sz]ed|Invalid parameter', str(e)):
            return False, (f'{url} には届きましたが、ZABBIX_TOKEN が違うか期限切れです({str(e)[:120]})\n'
                           'Zabbix の「ユーザー設定 → API トークン」で作り直し、「つなぎ先」タブで入れ直してください')
        return False, (f'{url} につながりません: {str(e)[:200]}\n'
                       'Zabbix が動いているか(稼働状況の Zabbix の行)、URL とトークンが正しいかを確かめてください')
    names = ', '.join(h['name'] for h in hosts[:8]) + (' …' if len(hosts) > 8 else '')
    return True, (f'つながりました: Zabbix {ver}・見えるホスト {len(hosts)} 台({names})・IF の流量のアイテム {items} 個\n'
                  'モードで「アドオン」か「両方」を選んで「開始」を押すと、この Zabbix を読みます')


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
    ('librenms', '検証用の LibreNMS(docker)', 8000, 'librenms'),
    ('gnmic', 'gnmic', 9804, 'tools'),
    ('prometheus', 'Prometheus(ヴァルハラ)', 9090, 'tools'),
    ('snmp_exporter', 'snmp_exporter', 9116, 'tools'),
    ('loki', 'Loki', LOKI_PORT, 'tools'),
    ('grafana', 'Grafana', GRAFANA_PORT, 'tools'),
    ('nirvana', 'ニルヴァーナ ネイティブ', NIRVANA_PORT, 'nirvana'),
    ('nirvana-zabbix', 'ニルヴァーナ アドオン(Zabbix・LibreNMS)', NIRVANA_ZBX_PORT, 'nirvana'),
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
               'grafana': f'http://localhost:{port}/d/nirvana-gnmi', 'librenms': f'http://localhost:{port}/',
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
            import start_nirvana as SN
            code, out = _wsl(f'({SN.ZBX_CD} && docker compose logs --tail 40 2>&1) || '
                             'echo "~/zabbix(検証用は ~/nirvana-zabbix)が無いか docker が止まっています"')
            return True, out
        import start_nirvana as SN
        if action == 'stop':
            code, out = _wsl(f'{SN.ZBX_CD} && docker compose stop 2>&1 | tail -n 5')
            return code == 0, out or 'Zabbix を止めました'
        SN._capture = out = []
        try:
            if action == 'restart':
                _wsl(f'{SN.ZBX_CD} && docker compose stop >/dev/null 2>&1')
            SN.start_zabbix()
        finally:
            SN._capture = None
        return True, '\n'.join(out)
    if kind == 'librenms':
        if action == 'restart':
            librenms_lab('down')
            action = 'start'
        return librenms_lab('down' if action == 'stop' else action)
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


# ── 検証用の LibreNMS(iac/librenms-lab をボタンで立てる)──────────────
# compose と up.sh を WSL(Linux ならこの PC)の ~/nirvana-librenms に写して動かす。
# できたトークンは画面に出さず nirvana.env の LIBRENMS_URL / LIBRENMS_TOKEN に入れる
LIBRENMS_LAB_SRC = HERE.parent / 'iac' / 'librenms-lab'
LIBRENMS_LAB_DIR = '~/nirvana-librenms'
LIBRENMS_LAB_PORT = 8000
LIBRENMS_LAB_URL = f'http://127.0.0.1:{LIBRENMS_LAB_PORT}'
_IP_RE = re.compile(r'^\d{1,3}(\.\d{1,3}){3}$')
_lnms_job = {'running': False, 'result': None, 'started': None, 'action': None, 'stage': '', 'tail': [], 'lab': 'librenms'}
LAB_IMAGES_FALLBACK = ('mariadb:10.11', 'redis:7.2-alpine', 'librenms/librenms:26.11.0')
LAB_NEED_KB = 3_000_000          # イメージが無いとき: 取得(約 2GB)+ 展開・DB の余裕
LAB_NEED_KB_CACHED = 700_000     # イメージがあるとき: DB とデータの分

# 検証用の Zabbix(iac/zabbix-lab)。同じ仕組みで ~/nirvana-zabbix に写して動かす
ZABBIX_LAB_SRC = HERE.parent / 'iac' / 'zabbix-lab'
ZABBIX_LAB_URL = f'http://127.0.0.1:{ZABBIX_WEB_PORT}/api_jsonrpc.php'
LABS = {
    'librenms': {'name': 'LibreNMS', 'src': LIBRENMS_LAB_SRC, 'dir': LIBRENMS_LAB_DIR, 'port': LIBRENMS_LAB_PORT,
                 'env': 'LIBRENMS_DIR="$PWD" LIBRENMS_NO_DEFAULT_DEVICES=1', 'comm_env': 'LIBRENMS_SNMP_COMMUNITY',
                 'url': LIBRENMS_LAB_URL, 'url_key': 'LIBRENMS_URL', 'tok_key': 'LIBRENMS_TOKEN',
                 'web': LIBRENMS_LAB_URL + '/', 'user': 'admin', 'marker': 'librenms', 'path': '/login',
                 'log': 'librenms', 'strict_port': False, 'wait': '5 分ほど',
                 'check': '「LibreNMS につながるか試す」', 'need_kb': LAB_NEED_KB, 'need_kb_cached': LAB_NEED_KB_CACHED},
    'zabbix': {'name': 'Zabbix', 'src': ZABBIX_LAB_SRC, 'dir': '~/nirvana-zabbix', 'port': ZABBIX_WEB_PORT,
               'env': 'ZABBIX_DIR="$PWD" ZABBIX_NO_DEFAULT_DEVICES=1', 'comm_env': 'ZABBIX_SNMP_COMMUNITY',
               'url': ZABBIX_LAB_URL, 'url_key': 'ZABBIX_URL', 'tok_key': 'ZABBIX_TOKEN',
               'web': f'http://127.0.0.1:{ZABBIX_WEB_PORT}/', 'user': 'Admin', 'marker': 'zabbix', 'path': '/',
               'log': 'server', 'strict_port': True, 'wait': '2〜3 分',
               'check': '「Zabbix につながるか試す」', 'need_kb': 2_000_000, 'need_kb_cached': 500_000},
}


def _sh_quote(v):
    return "'" + str(v).replace("'", "'\\''") + "'"


def lab_images(lab='librenms'):
    try:
        txt = (LABS[lab]['src'] / 'docker-compose.yml').read_text(encoding='utf-8')
        imgs = sorted(set(re.sub(r'\$\{[A-Z_]+:-([^}]*)\}', r'\1', i)    # ${ZBX_REGISTRY:-docker.io} は既定の値で
                          for i in re.findall(r'^\s*image:\s*(\S+)', txt, re.M)))
        return tuple(imgs) or (LAB_IMAGES_FALLBACK if lab == 'librenms' else ())
    except OSError:
        return LAB_IMAGES_FALLBACK


def librenms_lab_script(action, ips=(), community='', lab='librenms'):
    """WSL / bash に標準入力で渡す本文(LF)。lab は 'librenms' / 'zabbix'
    action: up / down / destroy / start / log / secret / precheck / diskcheck / install_docker / prune"""
    import base64
    spec = LABS[lab]
    if action == 'precheck':
        # docker が入っているか(PRE 行で返す。止まっているだけなら ensure_docker が起こす)。
        # LAB EXISTS は検証用を前に作ったか(ポートが使われていても自分のものかを見分ける)
        return ('command -v docker >/dev/null 2>&1 || { echo "PRE NO_DOCKER"; exit 0; }\n'
                'docker compose version >/dev/null 2>&1 || { echo "PRE NO_COMPOSE"; exit 0; }\n'
                f'[ -s {spec["dir"]}/.nirvana_token ] && echo "LAB EXISTS"\n'
                'echo "PRE OK"\n').encode()
    if action == 'diskcheck':
        imgs = ' '.join(_sh_quote(i) for i in lab_images(lab))
        return ('root=$(docker info -f "{{.DockerRootDir}}" 2>/dev/null || echo /var/lib/docker)\n'
                '[ -e "$root" ] || root=/\n'
                'avail=$(df -Pk "$root" 2>/dev/null | awk \'NR==2{print $4}\')\n'
                'missing=0; for i in ' + imgs + '; do docker image inspect "$i" >/dev/null 2>&1 || missing=1; done\n'
                'echo "DISK $avail $missing $root"\n').encode()
    if action == 'install_docker':
        return ('set -e\nexport DEBIAN_FRONTEND=noninteractive\n'
                'echo "STAGE 1/3 パッケージの一覧を更新します"\napt-get update -q\n'
                'echo "STAGE 2/3 docker を入れます(数分)"\n'
                'apt-get install -y -q docker.io docker-compose-v2 || apt-get install -y -q docker.io docker-compose-plugin\n'
                'echo "STAGE 3/3 docker を起動します"\n'
                'service docker start >/dev/null 2>&1 || true\n'
                'u=$(getent passwd 1000 | cut -d: -f1); [ -n "$u" ] && usermod -aG docker "$u" || true\n'
                'docker --version; docker compose version\n').encode()
    if action == 'prune':
        return ('before=$(df -Pk "$(docker info -f "{{.DockerRootDir}}" 2>/dev/null || echo /)" | awk \'NR==2{print $4}\')\n'
                'docker image prune -f 2>&1 | tail -n 1\ndocker builder prune -f 2>&1 | tail -n 1\n'
                'after=$(df -Pk "$(docker info -f "{{.DockerRootDir}}" 2>/dev/null || echo /)" | awk \'NR==2{print $4}\')\n'
                'echo "FREED $before $after"\n').encode()
    d = spec['dir']
    lines = ['set -e', f'mkdir -p {d}', f'cd {d}']
    if action == 'up':
        for name in ('docker-compose.yml', 'up.sh'):
            b = (spec['src'] / name).read_bytes().replace(b'\r\n', b'\n')
            lines.append(f"printf '%s' {base64.b64encode(b).decode()} | base64 -d > {name}")
        lines.append('chmod +x up.sh')
        env = spec['env']
        if community:
            env += f' {spec["comm_env"]}={_sh_quote(community)}'
        lines.append(f'{env} ./up.sh ' + ' '.join(_sh_quote(i) for i in ips))
    else:
        lines.append('[ -f docker-compose.yml ] || { echo "NOT_CREATED"; exit 9; }')
        lines.append({'down': 'docker compose stop 2>&1 | tail -n 8',
                      'destroy': 'docker compose down -v 2>&1 | tail -n 8; rm -f .nirvana_token .admin_password',
                      'start': 'docker compose up -d 2>&1 | tail -n 8',
                      'log': f'docker compose logs --tail 30 {spec["log"]} 2>&1 | tail -n 60',
                      'secret': 'printf "TOKEN=%s\\n" "$(cat .nirvana_token 2>/dev/null)"; '
                                'printf "ADMIN=%s\\n" "$(cat .admin_password 2>/dev/null)"'}[action])
    return ('\n'.join(lines) + '\n').encode('utf-8')


def _lab_argv(root=False):
    """Windows は WSL の root で動かす(docker のグループに入っていなくても動く。パスワードは聞かれない)。
    Linux は root=True のときだけ sudo -n(パスワードが要るなら失敗する)"""
    if on_windows():
        return ['wsl', '-u', 'root', '--cd', '~', '-e', 'bash', '-s']
    if root and hasattr(os, 'geteuid') and os.geteuid() != 0:
        return ['sudo', '-n', 'bash', '-s']
    return ['bash', '-s']


def _run_bash_stdin(script, timeout, on_line=None, root=False):
    """(終了コード, 出力)。on_line があれば 1 行ずつ渡す(段階の表示に使う)"""
    try:
        p = subprocess.Popen(_lab_argv(root), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
    except FileNotFoundError:
        return 127, ('WSL が見つかりません。PowerShell で「wsl --install」を実行して Ubuntu を入れてください'
                     if on_windows() else 'bash が見つかりません')
    killed = []
    timer = threading.Timer(timeout, lambda: (killed.append(1), p.kill()))
    timer.start()
    out = []
    try:
        p.stdin.write(script)
        p.stdin.close()
        for raw in p.stdout:
            line = ANSI.sub('', raw.decode('utf-8', 'replace')).rstrip('\r\n')
            out.append(line)
            if on_line:
                on_line(line)
        p.wait()
    finally:
        timer.cancel()
    if killed:
        out.append(f'{timeout} 秒たっても終わりませんでした')
        return 124, '\n'.join(out).strip()
    return p.returncode, '\n'.join(out).strip()


def _port_is_other_than(lab, port=None):
    """ポートが開いていて、その監視ソフトではないもの(エミュレータ等)が使っているか"""
    spec = LABS[lab]
    port = port or spec['port']
    if not port_open(port):
        return False
    try:
        req = urllib.request.Request(f'http://127.0.0.1:{port}{spec["path"]}')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=5) as r:
            return spec['marker'] not in r.read(200000).decode('utf-8', 'replace').lower()
    except Exception:  # noqa: BLE001
        return True


def _port_is_other_than_librenms(port=LIBRENMS_LAB_PORT):
    return _port_is_other_than('librenms', port)


def explain_docker_error(out):
    """docker の英語のエラーを、次にやることの案内に。該当が無ければ ''"""
    o = (out or '').lower()
    if 'no space left on device' in o:
        return ('ディスクの空きが足りなくなりました(no space left on device)。\n'
                '・結果の欄の「使っていない docker のデータを片付ける」を押す\n'
                '・Windows なら、エクスプローラーで C ドライブの空きを増やす(WSL のディスクは C に置かれます)\n'
                'そのあと、もう一度「検証用の LibreNMS を立てる」を押してください')
    if 'toomanyrequests' in o or 'rate limit' in o:
        return ('Docker Hub の取得回数の上限に当たりました(toomanyrequests)。'
                '数時間おいてから、もう一度押してください(取得済みの分は残ります)')
    if 'permission denied' in o and 'docker' in o and 'sock' in o:
        return ('docker を使う権限がありません。WSL を一度止めてから(稼働状況タブの WSL の行の「停止」)、'
                'もう一度押してください。続くときは結果の欄の「docker を入れる」を押すと権限も付けます')
    if 'cannot connect to the docker daemon' in o:
        return 'docker が止まっています。「自動起動」タブの「WSL を起こしたら docker も起動するようにする」を押し、もう一度押してください'
    if ('dial tcp' in o or 'i/o timeout' in o or 'tls handshake' in o or 'could not resolve' in o
            or 'temporary failure in name resolution' in o):
        return 'インターネットから取得できませんでした。この PC がインターネットにつながるか(会社のプロキシ等)を確かめてください'
    return ''


def _lab_disk(run, lab='librenms'):
    """(空き KB, イメージが足りないか, 置き場所) 。読めなければ (None, True, '')"""
    code, out = run(librenms_lab_script('diskcheck', lab=lab), 60)
    m = re.search(r'^DISK (\d+) ([01]) (.*)$', out, re.M)
    if not m:
        return None, True, ''
    return int(m.group(1)), m.group(2) == '1', m.group(3).strip()


def _gb(kb):
    return f'{kb / 1_000_000:.1f} GB'


def lab_action(action, ips=None, community='', run=None, on_line=None, lab='librenms'):
    """(ok, ログ, 画面に出すボタンの一覧)。ボタンは 'install_docker' / 'prune'。lab は 'librenms' / 'zabbix'"""
    spec = LABS.get(lab)
    if not spec:
        return False, '知らない検証用の監視ソフトです', []
    nm = spec['name']
    run_root = run or (lambda s, t: _run_bash_stdin(s, t, on_line, root=True))
    run = run or (lambda s, t: _run_bash_stdin(s, t, on_line))
    if action == 'install_docker':
        code, out = run_root(librenms_lab_script('install_docker'), 1200)
        if code == 0:
            return True, out[-1500:] + f'\n\ndocker を入れました。もう一度「検証用の {nm} を立てる」を押してください', []
        if 'sudo' in out and ('password' in out or 'パスワード' in out):
            return False, ('管理者のパスワードが要るため、このボタンでは入れられません。ターミナルで次を実行してください:\n'
                           '  sudo apt install docker.io docker-compose-v2'), []
        return False, out[-2000:] + '\n\ndocker を入れられませんでした\n' + explain_docker_error(out), []
    if action == 'prune':
        code, out = run(librenms_lab_script('prune'), 600)
        m = re.search(r'^FREED (\d+) (\d+)$', out, re.M)
        if m:
            freed = max(0, int(m.group(2)) - int(m.group(1)))
            msg = f'片付けました(空きが {_gb(freed)} 増え、今の空きは {_gb(int(m.group(2)))})'
            if freed < 100_000:
                msg += ('\n片付けられるものがほとんどありませんでした。'
                        + ('エクスプローラーで C ドライブの不要なファイルを消してから' if on_windows()
                           else 'ディスクの不要なファイルを消してから')
                        + f'、もう一度「検証用の {nm} を立てる」を押してください')
            return True, msg, []
        return code == 0, out[-1500:] or '片付けました', []
    ips = [i.strip() for i in re.split(r'[,\s]+', ips or '') if i.strip()] if isinstance(ips, str) else list(ips or [])
    bad = [i for i in ips if not _IP_RE.match(i)]
    if bad:
        return False, '装置の IP の書き方が違います: ' + ', '.join(bad), []
    if action == 'up':
        if not (spec['src'] / 'docker-compose.yml').exists():
            return False, f'{spec["src"]} が見つかりません(リポジトリを丸ごと取ってきてください)', []
        port = spec['port']
        if (_port_is_other_than_librenms() if lab == 'librenms' else _port_is_other_than(lab)):
            return False, (f'ポート {port} を {nm} ではないものが使っています。'
                           '止めてからもう一度押してください(「稼働状況」タブで確かめられます)'), []
        code, pre = run(librenms_lab_script('precheck', lab=lab), 60)
        if spec['strict_port'] and port_open(port) and 'LAB EXISTS' not in pre:
            # 自分で入れた Zabbix がもう動いている。検証用を重ねて立てると、そちらの管理パスワードを変えてしまう
            return False, (f'この PC のポート {port} で {nm} がすでに動いています(検証用ではないもの)。\n'
                           f'その {nm} を使ってください: 上の URL とトークンを入れて{spec["check"]}を押します。\n'
                           f'検証用を立てたいときは、今の {nm} を止めてからもう一度押してください'), []
        if 'PRE NO_DOCKER' in pre or 'PRE NO_COMPOSE' in pre:
            what = 'docker' if 'NO_DOCKER' in pre else 'docker compose(docker の追加部品)'
            where = 'WSL(Ubuntu)' if on_windows() else 'この PC'
            return False, (f'{where} に {what} が入っていません。\n'
                           '結果の欄の「docker を入れる」を押すと入れます(数分。インターネットが要ります)。\n'
                           '終わったら、もう一度「検証用の LibreNMS を立てる」を押してください'), ['install_docker']
        import start_nirvana as SN
        SN._capture = cap = []
        try:
            docker_ok = SN.ensure_docker()
        finally:
            SN._capture = None
        if docker_ok is False:
            return False, ('docker が動いていません。\n' + '\n'.join(cap) +
                           '\n「自動起動」タブの「WSL を起こしたら docker も起動するようにする」を押してから、'
                           'もう一度押してください'), []
        avail, missing, root = _lab_disk(run, lab)
        need = spec['need_kb'] if missing else spec['need_kb_cached']
        if avail is not None and avail < need:
            return False, (f'docker の置き場所({root or "?"})の空きが {_gb(avail)} しかありません'
                           f'({"イメージの取得を含めて" if missing else ""}約 {_gb(need)} 要ります)。\n'
                           '・結果の欄の「使っていない docker のデータを片付ける」を押す\n'
                           '・Windows なら C ドライブの空きを増やす(WSL のディスクは C に置かれます)\n'
                           'そのあと、もう一度押してください'), ['prune']
        code, out = run(librenms_lab_script('up', ips, community, lab=lab), 1800)
        if code != 0:
            hint = explain_docker_error(out)
            return False, (out[-3000:] + f'\n\n{nm} を立てられませんでした' + ('\n' + hint if hint else '')), \
                (['prune'] if 'no space left' in out.lower() else [])
        code2, sec = run(librenms_lab_script('secret', lab=lab), 60)
        vals = dict(line.split('=', 1) for line in sec.splitlines() if '=' in line)
        tok, admin = vals.get('TOKEN', '').strip(), vals.get('ADMIN', '').strip()
        if not tok:
            return False, out[-2000:] + '\n\nトークンを読めませんでした', []
        save_secrets({spec['url_key']: spec['url'], spec['tok_key']: tok})
        out = re.sub(r'(?s)\n?画面: .*', '', out).strip()
        out = '\n'.join(ln for ln in out.splitlines() if not ln.startswith(('STAGE ', 'PRE ', 'DISK '))
                        and not re.match(r'\s*(Container|Volume|Network) \S+ (Creat|Start|Running)', ln)
                        and not re.search(r'distutils|Remainder of file ignored', ln))
        msg = [out, '', f'検証用の {nm} ができました。',
               f'・つなぎ先の {spec["url_key"]}({spec["url"]})と {spec["tok_key"]} を保存しました(トークンは表示しません)',
               f'・{nm} の画面: {spec["web"]} (ユーザー {spec["user"]})']
        if admin:
            msg.append(f'  {spec["user"]} のパスワード: {admin}(この PC の {spec["dir"]}/.admin_password にもあります)')
        msg += [f'・装置の値が {nm} に入るまで {spec["wait"]}かかります。そのあと{spec["check"]}で確かめ、',
                '  「はじめる」タブでアドオンを選んで「開始」してください']
        return True, '\n'.join(msg), []
    if action in ('down', 'destroy', 'start', 'log'):
        code, out = run(librenms_lab_script(action, lab=lab), 300)
        if 'NOT_CREATED' in out:
            return False, f'検証用の {nm} はまだ作っていません(「つなぎ先」タブの「検証用の {nm} を立てる」)', []
        if action == 'destroy' and code == 0:
            sec = load_secrets()
            if sec.get(spec['url_key']) == spec['url']:
                save_secrets(remove=[spec['url_key'], spec['tok_key']])
                out += f'\nつなぎ先の {spec["url_key"]}・{spec["tok_key"]}(検証用のもの)も消しました'
        done = {'down': '止めました(データは残っています。「起動」で戻せます)',
                'destroy': '消しました(データも消えます)', 'start': '起動しました', 'log': ''}[action]
        hint = '' if code == 0 else explain_docker_error(out)
        return code == 0, (out + ('\n' + done if done and code == 0 else '') + ('\n' + hint if hint else '')).strip(), []
    return False, '知らない操作です', []


def librenms_lab(action, ips=None, community='', run=None, lab='librenms'):
    """(ok, ログ)。稼働状況タブ・テスト用の入口"""
    ok, log, _ = lab_action(action, ips, community, run=run, lab=lab)
    return ok, log


def start_librenms_lab(body):
    """裏で動かす(画面は /api/librenms_lab_result を取りに来る。stage が今の段階)"""
    action = str(body.get('action', 'up'))
    lab = str(body.get('lab') or 'librenms')
    if action not in ('up', 'destroy', 'install_docker', 'prune') or lab not in LABS:
        return {'started': False, 'running': False, 'error': '知らない操作です'}
    with _lock:
        if _lnms_job['running']:
            return {'started': False, 'running': True}
        _lnms_job.update(running=True, result=None, started=time.time(), action=action, stage='', tail=[], lab=lab)

    def on_line(line):
        if line.startswith('STAGE '):
            _lnms_job['stage'] = line[6:].strip()
        elif line.strip() and not re.match(r'(PRE|DISK|FREED) ', line):
            _lnms_job['tail'] = (_lnms_job['tail'] + [line[-160:]])[-4:]

    def work():
        try:
            ok, log, actions = lab_action(action, body.get('ips', ''),
                                          str(body.get('community', '') or '') or
                                          load_secrets().get('NIRVANA_SNMP_COMMUNITY', ''),
                                          on_line=on_line, lab=lab)
        except Exception as e:  # noqa: BLE001
            ok, log, actions = False, f'途中で失敗しました: {e}', []
        _lnms_job.update(running=False, result={'ok': ok, 'log': log, 'actions': actions})
    threading.Thread(target=work, daemon=True).start()
    return {'started': True, 'running': True}


# ── 点検(今の状態を確かめ、おかしいところと押すボタンを並べる) ──────
# state: ok / warn(注意) / ng(要対処) / skip(使っていない・確かめていない)
_last_checkup = {'t': 0, 'items': []}


def _needs(mode, secrets):
    """このモード・設定で使うもの"""
    native = mode in ('native', 'both')
    zbx_local = bool(secrets.get('ZABBIX_TOKEN')) and (secrets.get('ZABBIX_URL') or ZABBIX_URL).startswith(
        ('http://127.0.0.1:8080', 'http://localhost:8080'))
    lnms_lab = secrets.get('LIBRENMS_URL') == LIBRENMS_LAB_URL
    return {'native': native, 'addon': mode in ('zabbix', 'both') and has_addon(secrets),
            'zbx_local': zbx_local and mode in ('zabbix', 'both'), 'lnms_lab': lnms_lab,
            'docker': (zbx_local and mode in ('zabbix', 'both')) or lnms_lab}


def _docker_state():
    """'ok' / 'stopped' / 'none'(入っていない)"""
    code, out = _wsl('if docker info >/dev/null 2>&1; then echo DOCKER_OK; '
                     'elif command -v docker >/dev/null 2>&1; then echo DOCKER_STOP; else echo DOCKER_NONE; fi', timeout=30)
    return 'ok' if 'DOCKER_OK' in out else 'stopped' if 'DOCKER_STOP' in out else 'none'


def _http_reach(url, timeout=4):
    """HTTP の答えが返れば True(401 等でも届いてはいる)"""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'nirvana-setup'})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True
    except Exception:  # noqa: BLE001
        return False


def _nirvana_health(port, timeout=5):
    try:
        req = urllib.request.Request(f'http://127.0.0.1:{port}/api/traffic/health')
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:  # noqa: BLE001
        return None


def checkup(env=None):
    """→ [{'id','label','state','detail','action','action_label'}]"""
    sec = load_secrets()
    env = {**os.environ, **sec, **(env or {})}
    mode = saved_mode()
    need = _needs(mode, sec)
    items = []

    def add(id_, label, state, detail, action='', action_label=''):
        items.append({'id': id_, 'label': label, 'state': state, 'detail': detail,
                      'action': action, 'action_label': action_label})

    wsl_up = True
    uses_wsl = need['native'] or need['docker']
    if on_windows():
        w = wsl_info()
        wsl_up = w['running']
        if not w['installed']:
            add('wsl', 'WSL', 'ng' if uses_wsl else 'skip',
                'WSL(Ubuntu)が入っていません。PowerShell で「wsl --install」を実行して入れてください')
        elif not w['running']:
            add('wsl', 'WSL', 'ng' if uses_wsl else 'skip',
                f"WSL({w['distro']})が止まっています" + ('' if uses_wsl else '(今のモードでは使いません)'),
                'wsl_start', 'WSL を起こす')
        else:
            add('wsl', 'WSL', 'ok', f"WSL({w['distro']}、WSL{w['version']})は動いています")
    if need['docker']:
        if not wsl_up:
            add('docker', 'docker', 'skip', 'WSL が止まっているので確かめていません(WSL を起こしてから、もう一度点検)')
        else:
            d = _docker_state()
            if d == 'ok':
                add('docker', 'docker', 'ok', 'docker は動いています')
            elif d == 'stopped':
                add('docker', 'docker', 'ng', 'docker が止まっています(Zabbix・検証用の LibreNMS が動きません)',
                    'docker_start', 'docker を起動する')
            else:
                add('docker', 'docker', 'ng', 'docker が入っていません', 'install_docker', 'docker を入れる')
    if need['native']:
        for name, port in (('gnmic', 9804), ('prometheus', 9090)):
            label = dict((n, lb) for n, lb, _, _ in SERVICES)[name]
            if port_open(port):
                add(name, label, 'ok', f'動いています(ポート {port})')
            else:
                add(name, label, 'ng' if wsl_up else 'skip',
                    f'止まっています(ポート {port})' if wsl_up else 'WSL が止まっているので動いていません',
                    'svc:gnmic:restart' if wsl_up else '', 'gnmic・Prometheus を起動し直す' if wsl_up else '')
    if need['zbx_local'] and wsl_up:
        if port_open(ZABBIX_WEB_PORT):
            add('zabbix', 'Zabbix(WSL の docker)', 'ok', f'動いています(ポート {ZABBIX_WEB_PORT})', 'zcheck', 'つながるか試す')
        else:
            add('zabbix', 'Zabbix(WSL の docker)', 'ng', '止まっています', 'svc:zabbix:start', 'Zabbix を起動する')
    elif sec.get('ZABBIX_TOKEN') and mode in ('zabbix', 'both'):
        url = sec.get('ZABBIX_URL') or ZABBIX_URL
        ok = _http_reach(url)
        add('zabbix', 'Zabbix', 'ok' if ok else 'ng', f'{url} に' + ('届きます' if ok else '届きません'),
            'zcheck', 'Zabbix につながるか試す')
    if sec.get('LIBRENMS_URL') and mode in ('zabbix', 'both'):
        url = sec['LIBRENMS_URL']
        if need['lnms_lab'] and not port_open(LIBRENMS_LAB_PORT):
            add('librenms', '検証用の LibreNMS', 'ng' if wsl_up else 'skip', '止まっています',
                'svc:librenms:start' if wsl_up else '', '検証用の LibreNMS を起動する' if wsl_up else '')
        else:
            ok = _http_reach(url.rstrip('/') + '/api/v0')
            add('librenms', 'LibreNMS', 'ok' if ok else 'ng', f'{url} に' + ('届きます' if ok else '届きません'),
                'lcheck', 'LibreNMS につながるか試す')
    for name, port, want in (('nirvana', NIRVANA_PORT, mode in ('native', 'both')),
                             ('nirvana-zabbix', NIRVANA_ZBX_PORT, mode in ('zabbix', 'both'))):
        label = dict((n, lb) for n, lb, _, _ in SERVICES)[name]
        launched = (STATE_DIR / f'{name}.pid').exists()
        if not port_open(port):
            if want or launched:
                add(name, label, 'ng' if launched else 'warn',
                    '起動したはずが止まっています' if launched else '止まっています(まだ「開始」していなければ正常です)',
                    'goto_start', '「はじめる」タブを開く')
            continue
        h = _nirvana_health(port)
        if h is None:
            add(name, label, 'warn', f'動いていますが、状態を読めませんでした(ポート {port})')
            continue
        probs = []
        if h.get('addons_down'):
            probs.append('つながらないアドオン: ' + ', '.join(h['addons_down']))
        if (h.get('sources') or {}).get('metrics') in (None, 'none'):
            probs.append('流量の取得元がありません(装置から値が来ていません)')
        errs = [k for k in (h.get('errors') or {}) if k not in (h.get('addons_down') or [])]
        if errs:
            probs.append('取得で失敗しているもの: ' + ', '.join(sorted(errs))[:120])
        if probs:
            add(name, label, 'ng' if h.get('addons_down') else 'warn', ' / '.join(probs),
                'goto_conn' if h.get('addons_down') else 'goto_svc',
                '「つなぎ先」タブを開く' if h.get('addons_down') else '「稼働状況」タブを開く')
        else:
            src = (h.get('sources') or {}).get('metrics', '')
            add(name, label, 'ok', f'動いていて、値も来ています(取得元 {src})')
    try:
        from cvs import panel_ai
        base, model = panel_ai.ollama_target(env)
        have = panel_ai.get_models(base, timeout=3)
        if not have:
            add('ollama', 'AI(ローカル)', 'warn', 'Ollama は動いていますが、モデルがありません', 'aiprep', 'AI(ローカル)の準備')
        else:
            m = model if (model in have or f'{model}:latest' in have) else have[0]
            add('ollama', 'AI(ローカル)', 'ok', f'Ollama が動いています(モデル {m})')
    except Exception:  # noqa: BLE001
        add('ollama', 'AI(ローカル)', 'skip', 'Ollama に届きません(AI を使わないなら問題ありません)',
            'aiprep', 'AI(ローカル)の準備')
    try:
        free = shutil.disk_usage(str(Path.home())).free
        gb = free / 1e9
        add('disk', 'ディスクの空き', 'ng' if gb < 1 else 'warn' if gb < 3 else 'ok', f'{gb:.1f} GB 空いています'
            + ('(少なくなっています)' if gb < 3 else ''), 'prune' if gb < 3 and need['docker'] else '',
            '使っていない docker のデータを片付ける' if gb < 3 and need['docker'] else '')
    except OSError:
        pass
    _last_checkup.update(t=time.time(), items=items)
    return items


def checkup_text(items):
    mark = {'ok': '○', 'warn': '△', 'ng': '×', 'skip': '－'}
    bad = [i for i in items if i['state'] == 'ng']
    head = ('点検: 対処が要るものが ' + str(len(bad)) + ' 件あります' if bad
            else '点検: 対処が要るものはありません')
    return head + '\n\n' + '\n'.join(f"{mark[i['state']]} {i['label']}: {i['detail']}" for i in items) + (
        '\n\n×=対処が要る △=注意 －=使っていない・確かめていない。下のボタンで対処できます' if bad else '')


def checkup_action(action):
    """点検のボタン(画面のタブ移動などは画面側で処理)"""
    if action == 'wsl_start':
        return wsl_action('start')
    if action == 'docker_start':
        import start_nirvana as SN
        SN._capture = cap = []
        try:
            ok = SN.ensure_docker()
        finally:
            SN._capture = None
        return bool(ok), ('docker を起動しました' if ok else 'docker を起動できませんでした\n' + '\n'.join(cap)
                          + '\n「自動起動」タブの「WSL を起こしたら docker も起動するようにする」も試してください')
    m = re.match(r'^svc:([\w-]+):(start|restart)$', action or '')
    if m:
        return service_action(m.group(1), m.group(2))
    return False, '知らない操作です'


def quick_alerts(st):
    """画面の上に出す注意(軽いものだけ。WSL を起こさない)"""
    out = []
    mode = st.get('mode', 'native')
    sec = load_secrets()
    need = _needs(mode, sec)
    w = next((r for r in st.get('services', []) if r['name'] == 'wsl'), None)
    if w and w.get('installed') and not w['up'] and (need['native'] or need['docker']):
        out.append({'text': 'WSL が止まっています。gnmic・Prometheus・Zabbix などが動きません', 'action': 'wsl_start',
                    'action_label': 'WSL を起こす'})
    for name, port, key in (('nirvana', NIRVANA_PORT, 'nirvana'), ('nirvana-zabbix', NIRVANA_ZBX_PORT, 'nirvana_zbx')):
        if (STATE_DIR / f'{name}.pid').exists() and not st.get(key) and not st.get('launching'):
            out.append({'text': ('ニルヴァーナ(' + ('ネイティブ' if name == 'nirvana' else 'アドオン')
                                 + ')が止まっています'), 'action': 'checkup', 'action_label': '点検する'})
    return out


# ── AI(ローカル)に次の手を聞く ─────────────────
_ai_job = {'running': False, 'result': None, 'started': None, 'action': None, 'stage': ''}


def ai_help_context(tab=''):
    """AI に渡す画面の様子(秘密は入れない: 鍵は入っているかどうかだけ)"""
    try:
        svc = [{'name': r['name'], 'up': r['up']} for r in services()]
    except Exception:  # noqa: BLE001
        svc = []
    sec = secrets_status()
    return {'version': GUI_VERSION, 'os': 'windows(WSL を使う)' if on_windows() else 'linux', 'tab': tab,
            'mode': saved_mode(), 'services': svc,
            'keys_set': [k['key'] for k in sec['known'] if k['set']],
            'checkup': [f"{i['label']}={i['state']}:{i['detail'][:60]}" for i in _last_checkup['items']
                        if i['state'] in ('ng', 'warn')] if time.time() - _last_checkup['t'] < 900 else []}


def ai_help(log, tab='', ask=None, models=None):
    from cvs import panel_ai
    hint = explain_docker_error(log)
    env = {**os.environ, **load_secrets()}
    r = panel_ai.ask_next_step(log, ai_help_context(tab), env=env, hint=hint, ask=ask, models=models)
    return {'ok': r.get('ok', False), 'log': panel_ai.render(r), 'button': r.get('button', ''),
            'label': panel_ai.ACTIONS.get(r.get('button', ''), ('', ''))[0], 'model': r.get('model', '')}


def ai_env():
    return {**os.environ, **load_secrets()}


def ai_prepare(on_stage=None, **kw):
    from cvs import panel_ai
    ok, log, model = panel_ai.prepare(ai_env(), on_stage=on_stage, **kw)
    if ok and load_secrets().get('OLLAMA_MODEL') != model:
        save_secrets({'OLLAMA_MODEL': model})
        log += f'\n(使うモデル {model} を「つなぎ先」タブの OLLAMA_MODEL に保存しました)'
    return {'ok': ok, 'log': log, 'button': '', 'model': model}


def ai_eval(on_stage=None, **kw):
    from cvs import panel_ai
    good, n, log = panel_ai.run_eval(ai_env(), on_case=lambda i, total, name: on_stage and on_stage(f'{i}/{total} {name}'), **kw)
    return {'ok': n > 0 and good == n, 'log': log, 'button': ''}


def start_ai_help(body):
    """action: ask(既定、結果の欄の内容を聞く)/ prepare(AI の準備)/ eval(答えの試験)"""
    action = str(body.get('action', 'ask'))
    log = str(body.get('log', ''))
    if action not in ('ask', 'prepare', 'eval'):
        return {'started': False, 'error': '知らない操作です'}
    if action == 'ask' and not log.strip():
        return {'started': False, 'error': '結果の欄が空です'}
    with _lock:
        if _ai_job['running']:
            return {'started': False, 'running': True}
        _ai_job.update(running=True, result=None, started=time.time(), action=action, stage='')

    def stage(text):
        _ai_job['stage'] = text

    def work():
        try:
            res = (ai_prepare(stage) if action == 'prepare' else ai_eval(stage) if action == 'eval'
                   else ai_help(log, str(body.get('tab', ''))))
        except Exception as e:  # noqa: BLE001
            res = {'ok': False, 'log': f'途中で失敗しました: {e}', 'button': ''}
        _ai_job.update(running=False, result=res)
    threading.Thread(target=work, daemon=True).start()
    return {'started': True, 'running': True}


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
    text = form.get('_config_text') or nirvana_config(form, secrets)
    (STATE_DIR / 'nirvana.yaml').write_text(text, encoding='utf-8')
    # 保存した community(nirvana.env)があっても落ちないように。画面で入れた community があればそちらを優先する
    env = dict(os.environ)
    env.update(secrets)
    if form.get('community'):
        env['NIRVANA_SNMP_COMMUNITY'] = form['community']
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
    mode = load_defaults().get('mode') or ('both' if has_addon() else 'native')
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


# ── 更新(git pull して設定画面を開き直す)──────────────────
REPO = HERE.parent


def _git(*args, timeout=120):
    git = shutil.which('git')
    if not git:
        raise FileNotFoundError('git')
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', LC_ALL='C')   # パスワードを聞かれて止まらないように
    return subprocess.run([git, '-C', str(REPO), *args], capture_output=True, text=True, timeout=timeout, env=env)


def update_app():
    """(結果, ログ)。結果は 'updated' / 'latest' / False。git で取ったフォルダだけ更新できる"""
    if not (REPO / '.git').exists():
        return False, (f'{REPO} は git で取ったフォルダではないため、ここからは更新できません\n'
                       'GitHub の「Code → Download ZIP」で取り直すか、git clone で取り直してください')
    try:
        before = _git('rev-parse', 'HEAD').stdout.strip()
        dirty = [ln[3:] for ln in _git('status', '--porcelain', '--untracked-files=no').stdout.splitlines() if ln.strip()]
        if dirty:
            return False, ('手元で書き換えたファイルがあるため、更新を止めました(上書きしないため):\n  ' + '\n  '.join(dirty[:10])
                           + '\n書き換えが要らなければ、そのファイルを元に戻してからもう一度「更新」を押してください')
        p = _git('pull', '--ff-only')
        if p.returncode != 0:
            msg = (p.stderr or p.stdout).strip()
            hint = ('GitHub にログインできませんでした(このフォルダで一度 git pull してログインを済ませてください)'
                    if re.search(r'Authentication|could not read Username|terminal prompts disabled', msg) else
                    'ネットワークにつながっているか確かめてください' if re.search(r'Could not resolve|unable to access', msg) else
                    '')
            return False, f'更新できませんでした: {msg[-300:]}' + (f'\n{hint}' if hint else '')
        after = _git('rev-parse', 'HEAD').stdout.strip()
    except FileNotFoundError:
        return False, 'git が見つかりません。Git for Windows(https://git-scm.com/)を入れてから、もう一度押してください'
    except subprocess.TimeoutExpired:
        return False, '更新が 2 分たっても終わりませんでした(ネットワークを確かめてください)'
    if before == after:
        return 'latest', 'もう最新です'
    log = _git('log', '--oneline', '--no-decorate', f'{before}..{after}').stdout.strip().splitlines()
    return 'updated', ('更新しました:\n  ' + '\n  '.join(log[:10]) + ('\n  …' if len(log) > 10 else ''))


def restart_self(relaunch):
    """新しいコードの設定画面を別に起動してから、この設定画面を閉じる(ポートが空くのを新しい方が待つ)"""
    args = [str(HERE / 'setup_gui.py'), '--no-open', '--port', str(_gui_port), '--wait-port']
    if relaunch:
        args.append('--autostart')            # 動いていたニルヴァーナを前回の設定で起動し直す
    kw = {'cwd': str(HERE)}
    if on_windows():
        kw['creationflags'] = getattr(subprocess, 'DETACHED_PROCESS', 0) | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
        exe = _pythonw()
    else:
        kw['start_new_session'] = True
        exe = sys.executable
    subprocess.Popen([exe, *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    srv = _server
    if srv is not None:
        threading.Thread(target=srv.shutdown, daemon=True).start()


_server = None


def do_update():
    r, log = update_app()
    if r != 'updated':
        return {'ok': bool(r), 'log': log, 'restarting': False}
    relaunch = port_open(NIRVANA_PORT) or port_open(NIRVANA_ZBX_PORT)
    log += ('\n\n設定画面を新しい版で開き直します(数秒で画面が読み込み直されます)'
            + ('。動いていたニルヴァーナも新しい版で起動し直します' if relaunch else ''))
    threading.Timer(1.0, restart_self, args=(relaunch,)).start()
    return {'ok': True, 'log': log, 'restarting': True}


def status():
    s = {'version': GUI_VERSION, 'pid': os.getpid(), 'addon_ready': has_addon(), 'gnmic': port_open(9804), 'prometheus': port_open(9090), 'nirvana': port_open(NIRVANA_PORT),
         'loki': port_open(LOKI_PORT), 'grafana': port_open(GRAFANA_PORT),
         'nirvana_zbx': port_open(NIRVANA_ZBX_PORT),
         'nirvana_zbx_url': f'http://localhost:{NIRVANA_ZBX_PORT}/?view=links',
         'services': services(), 'autostart': autostart_status(), 'secrets': secrets_status(),
         'mode': saved_mode(), 'launching': _lock_launch.locked(),
         'ports': [], 'nirvana_url': f'http://localhost:{NIRVANA_PORT}/?view=links',
         'grafana_url': f'http://localhost:{GRAFANA_PORT}/d/nirvana-gnmi'}
    try:
        s['alerts'] = quick_alerts(s)
    except Exception:  # noqa: BLE001
        s['alerts'] = []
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
<meta name="viewport" content="width=device-width,initial-scale=1"><title>ニルヴァーナ 操作パネル</title>
<style>
:root{--bg:#070d17;--card:#13213a;--card2:#0f1b30;--fg:#dbe6f3;--mute:#8ba0b8;--acc:#4fd6e8;--ok:#5fe0a0;--ng:#ff5a6a;--warn:#f2a93b;--line:#2a3d5c}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 "Meiryo","Hiragino Sans",sans-serif;padding-bottom:60px}body.pan{padding-bottom:42vh}
main{max-width:760px;margin:0 auto;padding:0 16px 24px}
header{position:sticky;top:0;z-index:5;background:rgba(7,13,23,.96);border-bottom:1px solid var(--line);margin:0 -16px 14px;padding:10px 16px}
.hrow{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
h1{font-size:19px;margin:0;flex:1}h1 small{font-size:12px;opacity:.5;font-weight:normal}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;align-items:center}
.chip{font-size:12.5px;padding:2px 10px;border-radius:12px;background:#2a3d5c;color:var(--fg);text-decoration:none}
.chip.on{background:var(--ok);color:#04121f}.chip.go{background:var(--acc);color:#04121f;font-weight:bold}
.tabs{display:flex;gap:4px;margin-top:10px;flex-wrap:wrap}
.tab{background:transparent;border:1px solid var(--line);color:var(--mute);padding:6px 14px;border-radius:8px 8px 0 0;font-size:14px}
.tab.cur{background:var(--card);color:var(--fg);border-color:var(--acc)}
.pane{display:none}.pane.cur{display:block}
p.sub{color:var(--mute);margin:0 0 12px;font-size:13.5px}
.card{background:var(--card);border-radius:10px;padding:16px 18px;margin-bottom:14px}
.step{display:flex;gap:10px;align-items:center;margin:0 0 8px;font-size:15px;font-weight:bold}
.step b{display:inline-flex;width:24px;height:24px;border-radius:50%;background:var(--acc);color:#04121f;align-items:center;justify-content:center;font-size:13px}
label{display:block;margin:10px 0 4px;color:var(--mute);font-size:13px}
input{width:100%;box-sizing:border-box;padding:10px;border-radius:6px;border:1px solid var(--line);background:#0b1526;color:var(--fg);font-size:16px}
input.big{font-size:20px}
details summary{cursor:pointer;color:var(--mute);margin-top:12px;font-size:13.5px}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px;align-items:center}
button{padding:9px 16px;border:0;border-radius:6px;font-size:14.5px;cursor:pointer;background:#2a3d5c;color:var(--fg)}
button:hover{filter:brightness(1.2)}
button.main{background:var(--acc);color:#04121f;font-weight:bold;font-size:17px;padding:11px 28px}
button.small{padding:5px 11px;font-size:13px}
button:disabled{opacity:.5;cursor:wait}
.modes{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px}
.modes label{display:block;margin:0;padding:10px 12px;border:1px solid var(--line);border-radius:8px;color:var(--fg);font-size:14px;cursor:pointer;background:var(--card2)}
.modes label b{font-size:15px}.modes label span{display:block;color:var(--mute);font-size:12.5px;margin-top:2px}
.modes input{width:auto;margin:0 6px 0 0;vertical-align:-1px}.modes label:has(input:checked){border-color:var(--acc);background:#0f2a40}
.info{background:#0f2a40;border-left:3px solid var(--acc);padding:8px 12px;border-radius:4px;font-size:13.5px;margin:8px 0}
.info.warn{border-color:var(--warn);background:#2a2010}
.badge{display:inline-block;padding:2px 10px;border-radius:12px;margin-right:6px;font-size:13px;background:#2a3d5c}
.on{background:var(--ok);color:#04121f}.off{background:var(--ng);color:#fff}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}td,th{padding:5px 6px;text-align:left;border-bottom:1px solid var(--line)}
a{color:var(--acc)}
h2{font-size:16px;margin:0 0 6px}td button{padding:4px 10px;font-size:13px;margin:1px 4px 1px 0}
.grp{border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin-top:10px;background:var(--card2)}
.grp h3{margin:0;font-size:15px}.grp .hint{color:var(--mute);font-size:12.5px;margin:2px 0 0}
.sk{display:grid;grid-template-columns:1fr auto;gap:4px 8px;align-items:center}.sk label{grid-column:1/-1;margin:8px 0 0}
.sk code{font-size:11px;color:var(--mute)}
.set{color:var(--ok)}.unset{color:var(--mute)}
#panel{position:fixed;left:0;right:0;bottom:0;z-index:9;display:none;background:#0b1526;border-top:2px solid var(--acc);box-shadow:0 -6px 18px rgba(0,0,0,.5)}
#panel .ph{display:flex;align-items:center;gap:8px;max-width:760px;margin:0 auto;padding:6px 16px;font-size:13px;color:var(--mute)}
#panel .ph span{flex:1}
#pact .aib{border-color:#b48cff;color:#e2d4ff}
#pact{max-width:760px;margin:0 auto;padding:0 16px 10px;display:flex;gap:8px;flex-wrap:wrap}#pact:empty{display:none}
#msg{white-space:pre-wrap;font-family:Consolas,monospace;font-size:12.5px;max-height:34vh;overflow:auto;max-width:760px;margin:0 auto;padding:4px 16px 12px;display:block}
.hide{display:none!important}
.hrow #chk{margin-left:auto}.hrow #chk+#upd{margin-left:6px}
#alerts:empty{display:none}#alerts .al{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:6px;padding:6px 10px;border:1px solid #c0662f;background:rgba(192,102,47,.16);border-radius:8px;font-size:13px}
#alerts .al span{flex:1;min-width:12em}
</style></head><body><main>
<header>
<div class="hrow"><h1>ニルヴァーナ 操作パネル <small>版 __VER__</small></h1>
<button id="chk" class="small" title="WSL・docker・ニルヴァーナ・つなぎ先・AI・ディスクの空きをまとめて確かめます">点検</button><button id="upd" class="small" title="新しい版を取ってきて、この画面と動いているニルヴァーナを新しい版で開き直します">更新</button></div>
<div id="alerts"></div>
<div class="chips" id="chips"><span id="badges"></span>
<a id="open" class="chip go hide" target="_blank">ニルヴァーナを開く ›</a>
<a id="openz" class="chip go hide" target="_blank">アドオンの画面を開く ›</a>
<a id="flows" class="chip hide" target="_blank">フロー集計 ›</a>
<a id="grafana" class="chip hide" target="_blank">Grafana ›</a></div>
<div class="tabs"><button class="tab" data-t="start">はじめる</button><button class="tab" data-t="conn">つなぎ先(Zabbix・LibreNMS・鍵)</button><button class="tab" data-t="svc">稼働状況</button><button class="tab" data-t="auto">自動起動</button></div>
</header>

<section class="pane" id="p_start">
<div class="card">
<div class="step"><b>1</b>見方(モード)を選ぶ</div>
<div class="modes">
<label><input type="radio" name="mode" value="native" __M_NATIVE__><b>ネイティブ</b><span>装置から gNMI・SNMP で直接読む(8091)</span></label>
<label><input type="radio" name="mode" value="zabbix" __M_ZABBIX__><b>アドオン</b><span>今の Zabbix・LibreNMS を読むだけ。パスワード不要(8093)</span></label>
<label><input type="radio" name="mode" value="both" __M_BOTH__><b>両方</b><span>上の 2 つを並べる(8091 と 8093)</span></label>
</div></div>

<div class="card" id="dev_native">
<div class="step"><b>2</b>装置につなぐ</div>
<label for="target">装置の IP(複数はカンマ区切り)</label>
<input id="target" class="big" placeholder="192.168.1.1" value="__TARGET__" autofocus>
<label for="password">パスワード(装置の gNMI 用のユーザー)</label>
<input id="password" type="password" autocomplete="current-password">
<label for="community">SNMP community(読み取り用。空にすると SNMP は使わない)</label>
<input id="community" value="public" autocomplete="off">
<div class="row" style="margin-top:8px">
<button class="small" id="c_save" title="入力したユーザー・パスワード・community をこの PC に保存します(空の欄は前の値のまま)">ログイン情報を保存</button>
<button class="small" id="c_load" title="保存したユーザー・community を欄に戻します(パスワードは画面に出しません)">保存したものを読み込む</button>
<button class="small" id="c_del" title="保存したユーザー・パスワード・community を消します">保存したものを削除</button>
<span class="sub" id="c_note" style="font-size:12.5px;color:var(--mute)"></span>
</div>
<details><summary>詳しい設定(ふつうは変えなくてよい)</summary>
<label for="ports">見るポート(カンマ区切り)</label><input id="ports" value="__PORTS__">
<label for="user">ユーザー</label><input id="user" value="__USER__">
<label style="display:flex;gap:8px;align-items:center;color:var(--fg);font-size:14px;margin-top:12px"><input id="loki" type="checkbox" style="width:auto" __LOKI__>
Grafana と Loki も動かす(syslog を Grafana でも見る。初回は約 150 MB を取ってきます)</label>
</details></div>

<div class="card" id="dev_addon">
<div class="step"><b>2</b>Zabbix・LibreNMS から装置を取り込む</div>
<p class="sub" style="margin:0">登録済みの装置・インタフェース・リンクをそのまま取り込みます。装置の IP を入れる必要はありません。</p>
<div class="info warn hide" id="addon_need">Zabbix か LibreNMS のつなぎ先がまだありません。<a href="#" data-goto="conn">「つなぎ先」タブ</a>で URL とトークンを入れてください。</div>
<div class="row" style="margin-top:8px"><button id="apreview" title="Zabbix・LibreNMS に登録済みの装置から、ニルヴァーナに取り込む装置とリンクを表示します(起動はしません)">取り込める装置を確かめる</button></div>
</div>

<div class="card">
<div class="step"><b>3</b>起動する</div>
<div class="row" style="margin-top:4px">
<button class="main" id="start">開始</button>
<button id="relaunch" title="前回「開始」した設定・モードのまま、パスワードを入れずに全部を起動します(PC の再起動の後に)">前回の設定で起動</button>
<button id="stop">停止</button>
</div></div>
</section>

<section class="pane" id="p_conn">
<div class="card"><h2>つなぎ先・鍵</h2>
<p class="sub">入れた値はこの PC の <code id="spath"></code> に保存し、画面には「設定済み」としか出しません。空のまま保存した欄は変えません。</p>
<div id="sk"></div>
<button id="ssave" class="hide">保存</button>
</div></section>

<section class="pane" id="p_svc">
<div class="card"><h2>稼働状況</h2>
<table id="svc"></table><pre id="svclog" style="display:none;white-space:pre-wrap;font-family:Consolas,monospace;font-size:12px;max-height:260px;overflow:auto;background:#0b1526;padding:8px;border-radius:6px"></pre>
<table id="ports_t"></table>
<div class="row"><button class="small" id="free" title="以前にコマンドで手で起動した gnmic・Prometheus を止めます(ポートの取り合いで起動できないとき)">手で起動したものを止める</button></div>
</div></section>

<section class="pane" id="p_auto">
<div class="card"><h2>自動起動</h2>
<label style="display:flex;gap:8px;align-items:center;color:var(--fg);font-size:15px"><input id="as_logon" type="checkbox" style="width:auto">
Windows にサインインしたら、前回の設定で全部を自動で起動する(窓は出さない。デスクトップに「ニルヴァーナ設定」のショートカットを置く)</label>
<div class="row"><button id="as_docker">WSL を起こしたら docker も起動するようにする</button></div>
<p class="sub" id="as_note" style="margin:8px 0 0"></p></div></section>
</main>
<div id="panel"><div class="ph"><span>結果</span><button class="small" id="pclose" title="閉じる">閉じる</button></div><pre id="msg"></pre><div id="pact"></div></div>
<script>
const $=id=>document.getElementById(id);
const NL=String.fromCharCode(10);
const TEXT_KEYS=['ZABBIX_URL','LIBRENMS_URL','NIRVANA_AI_PROVIDER','OLLAMA_URL','OLLAMA_MODEL','NIRVANA_EDGE_URLS'];
const KEY_GROUPS=[
 {id:'zbx',title:'Zabbix',hint:'今の Zabbix を読む(アドオン)。トークンは Zabbix の「ユーザー設定 → API トークン」で作ります',keys:['ZABBIX_URL','ZABBIX_TOKEN'],check:'zcheck',checkLabel:'Zabbix につながるか試す',lab:'zabbix'},
 {id:'lnms',title:'LibreNMS',hint:'今の LibreNMS を読む(アドオン)。トークンは LibreNMS の「API Settings」で作ります(読み取りだけの利用者で可)',keys:['LIBRENMS_URL','LIBRENMS_TOKEN'],check:'lcheck',checkLabel:'LibreNMS につながるか試す',lab:'librenms'},
 {id:'ai',title:'AI ログ解析',hint:'ログを AI でまとめる。使うものを 1 つ(ollama ならキーは要りません)。結果の欄の「AI(ローカル)に次の手を聞く」は Ollama だけを使います',keys:['NIRVANA_AI_PROVIDER','OLLAMA_URL','OLLAMA_MODEL','ANTHROPIC_API_KEY','GROQ_API_KEY'],ai:true},
 {id:'edge',title:'エッジ監視(CDN)',hint:'Akamai・Cloudflare などの向こうにある公開サイトへ、この PC から定期的につないで見ます(画面の EDGE)。「名前|URL」をカンマで並べます。CDN を通さない本体(オリジン)の IP が分かれば「名前|URL|IP」と書くと、どちら側の問題かも分かります。クラウドまでの遅延も同じ所で見られ、履歴は 1 週間残ります。保存したら、ニルヴァーナを起動し直してください',keys:['NIRVANA_EDGE_URLS'],check:'echeck',checkLabel:'サイトにつながるか試す',cloud:true},
 {id:'etc',title:'そのほか',hint:'',keys:['NIRVANA_SNMP_COMMUNITY','CLOUDFLARE_API_TOKEN']}];
// 検証用の監視ソフト(ボタンで docker に立てる)。sfx は画面の部品の id の後ろに付ける
const LABK={librenms:{name:'LibreNMS',sfx:'',time:'10 分ほど',urlKey:'LIBRENMS_URL',
   hint:'WSL の docker で LibreNMS を動かし(初回は 10 分ほど)、装置を登録して、上の URL とトークンを自動で入れます。画面は http://localhost:8000/'},
 zabbix:{name:'Zabbix',sfx:'_z',time:'5 分ほど',urlKey:'ZABBIX_URL',
   hint:'WSL の docker で Zabbix 7.0 を動かし(初回は 5 分ほど)、装置を登録して、上の URL と読み取り専用のトークンを自動で入れます。画面は http://localhost:8080/(ユーザー Admin)。自分で入れた Zabbix がこの PC の 8080 で動いているときは立てません'}};
let curLab='librenms';
function labHtml(k){const L=LABK[k],x=L.sfx;return `<details class="lab" id="lab${x}"><summary>${L.name} をまだ持っていないとき: 検証用をこの PC に立てる</summary>
<p class="hint">${L.hint}</p>
<div class="sk"><label for="lab_ips${x}">登録する装置の IP(カンマ区切り。空なら登録しない)</label><input id="lab_ips${x}" type="text" autocomplete="off" placeholder="例 192.168.1.1, 192.168.1.2">
<label for="lab_comm${x}">装置の SNMP community(空なら「ログイン情報」で保存したもの)</label><input id="lab_comm${x}" type="password" autocomplete="off"></div>
<div class="row" style="margin-top:8px"><button data-act="labup" data-lab="${k}">検証用の ${L.name} を立てる</button><button data-act="labdel" data-lab="${k}" title="コンテナとデータを消します">検証用の ${L.name} を消す</button></div></details>`}
function showTab(n){for(const b of document.querySelectorAll('.tab'))b.classList.toggle('cur',b.dataset.t===n);
  for(const p of document.querySelectorAll('.pane'))p.classList.toggle('cur',p.id==='p_'+n);
  try{localStorage.setItem('nirvanaTab',n)}catch(e){}}
function applyMode(){const m=modeVal();$('dev_native').classList.toggle('hide',m==='zabbix');$('dev_addon').classList.toggle('hide',m==='native')}
function say0(t,keep){if(!keep)$('pact').textContent='';$('panel').style.display='block';document.body.classList.add('pan');const m=$('msg');m.textContent=t;m.scrollTop=m.scrollHeight}
const FAIL_RE=/うまくいきませんでした|失敗しました|できませんでした|届きませんでした|応答しません|見つかりません|入っていません|足りません|しかありません|エラー|error|failed/i;
function say(t,keep){say0(t,keep);if(!keep&&FAIL_RE.test(t)&&!t.startsWith('AI(ローカル'))aiOffer()}
function aiOffer(){const p=$('pact');if(p.querySelector('[data-ai]'))return;const x=document.createElement('button');
  x.textContent='AI(ローカル)に次の手を聞く';x.dataset.ai='1';x.className='aib';x.title='この PC の Ollama に結果の欄の内容を渡して、次にやることを聞きます(クラウドには送りません)';
  x.onclick=()=>aiAsk(x);p.appendChild(x)}
const AI_GO={goto_start:'start',goto_conn:'conn',goto_svc:'svc',goto_auto:'auto'};
function aiAction(a){if(LAB_BTN[a])return labRun(a,null,curLab);
  if(AI_GO[a])return showTab(AI_GO[a]);
  if(a==='lab_open'){showTab('conn');const d=$('lab');if(d){d.open=true;d.scrollIntoView({block:'center'})}return}
  if(a==='zcheck'||a==='lcheck'){showTab('conn');const b=document.querySelector('[data-act='+a+']');if(b)b.click()}}
async function aiAsk(btn){const log=$('msg').textContent;let tab='start';try{tab=localStorage.getItem('nirvanaTab')||'start'}catch(e){}
  btn.disabled=true;const r0=await post('/api/ai_help',{log,tab});
  if(!r0.started&&!r0.running){btn.disabled=false;say0(r0.error||'聞けませんでした',true);return}
  const t0=Date.now();
  for(;;){await new Promise(z=>setTimeout(z,2000));let j;try{j=await (await fetch('/api/ai_help_result')).json()}catch(e){continue}
    if(!j.running){const r=j.result||{};if(!r.ok){say0(r.log||'答えを受け取れませんでした',true);btn.disabled=false;return}say0(r.log);
      if(r.button){const x=document.createElement('button');x.textContent=r.label;x.onclick=()=>aiAction(r.button);$('pact').appendChild(x)}
      return}
    say0(log+NL+NL+'― AI(ローカル)に聞いています… '+Math.round((Date.now()-t0)/1000)+' 秒(小さな PC では 1〜3 分かかります)',true)}}
const AI_RUN={prepare:'AI(ローカル)の準備をしています…',eval:'AI の答えを試しています(6 件、1 件 1〜3 分)…'};
async function aiJob(action,b){
  if(action==='prepare'&&!confirm('この PC の Ollama を確かめ、モデルが無ければ取ってきます(初回は数 GB)。よろしいですか?'))return;
  if(b)b.disabled=true;say0(AI_RUN[action]);
  const r0=await post('/api/ai_help',{action});if(!r0.started){say0(r0.error||'前の操作がまだ終わっていません。少し待ってください…');if(b)b.disabled=false;return}
  await waitAi(Date.now(),action);if(b)b.disabled=false;refresh()}
async function waitAi(t0,action){
  for(;;){await new Promise(z=>setTimeout(z,2000));let j;try{j=await (await fetch('/api/ai_help_result')).json()}catch(e){continue}
    if(!j.running){const r=j.result||{};say0((r.ok?'':'うまくいきませんでした'+NL+NL)+(r.log||''));return}
    const sec=Math.round((Date.now()-t0)/1000),tm=sec>=60?Math.floor(sec/60)+' 分 '+(sec%60)+' 秒':sec+' 秒';
    say0((AI_RUN[j.action]||'実行しています…')+NL+NL+(j.stage?('段階 '+j.stage):'')+NL+'経過 '+tm,true)}}
function busy(b){for(const id of ['start','stop','free','relaunch'])$(id).disabled=b}
const esc=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const modeVal=()=>(document.querySelector('input[name=mode]:checked')||{}).value||'native';
let skDrawn=false;
async function post(path,body){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});return r.json()}
async function refresh(){
  const s=await (await fetch('/api/status')).json();lastStatus=s;drawAlerts(s.alerts);
  const b=(n,v)=>`<span class="badge ${v?'on':'off'}">${n} ${v?'動作中':'停止'}</span>`;
  $('badges').innerHTML=`<span class="chip ${s.nirvana?'on':''}">ネイティブ ${s.nirvana?'動作中':'停止'}</span><span class="chip ${s.nirvana_zbx?'on':''}">アドオン ${s.nirvana_zbx?'動作中':'停止'}</span>`;
  $('grafana').href=s.grafana_url;$('grafana').classList.toggle('hide',!s.grafana);
  $('open').href=s.nirvana_url;$('open').classList.toggle('hide',!s.nirvana);
  $('openz').href=s.nirvana_zbx_url;$('openz').classList.toggle('hide',!s.nirvana_zbx);
  $('addon_need').classList.toggle('hide',!!s.addon_ready);
  $('svc').innerHTML='<tr><th>項目</th><th>状態</th><th>操作</th></tr>'+s.services.map(v=>`<tr><td>${v.url?`<a href="${esc(v.url)}" target="_blank">${esc(v.label)}</a>`:esc(v.label)} ${v.port?`<small style="color:var(--mute)">:${v.port}</small>`:''}</td>
    <td><span class="badge ${v.up?'on':'off'}">${v.up?'動作中':'停止'}</span></td>
    <td>${v.kind==='tools'&&v.name!=='gnmic'?'':`<button data-n="${v.name}" data-a="start">起動</button><button data-n="${v.name}" data-a="stop">停止</button><button data-n="${v.name}" data-a="restart">再起動</button>`}<button data-n="${v.name}" data-a="log">ログ</button></td></tr>`).join('')+
    '<tr><td colspan="3"><small style="color:var(--mute)">gnmic・Prometheus・snmp_exporter・Loki・Grafana はまとめて動きます(gnmic の行の操作で全部)</small></td></tr>';
  $('spath').textContent=s.secrets.path;
  if(!skDrawn){skDrawn=true;const byKey=Object.fromEntries(s.secrets.known.map(k=>[k.key,k]));const done=new Set();
    const field=k=>{done.add(k.key);return `<label for="sk_${k.key}">${esc(k.label)} <code>${k.key}</code> <span id="st_${k.key}"></span></label>
      <input id="sk_${k.key}" type="${TEXT_KEYS.includes(k.key)?'text':'password'}" autocomplete="off" placeholder="変えないなら空のまま"><button class="small" data-rm="${k.key}" title="この値を消す">消す</button>`};
    const grp=g=>{const ks=g.keys.map(x=>byKey[x]).filter(Boolean);if(!ks.length)return'';
      return `<div class="grp" data-g="${g.id}"><h3>${g.title}</h3><p class="hint">${g.hint}</p><div class="sk">${ks.map(field).join('')}</div>
      <div class="row" style="margin-top:8px"><button data-act="save">保存</button>${g.check?`<button data-act="${g.check}">${g.checkLabel}</button>`:''}${g.cloud?'</div><p class="hint" style="margin:10px 0 0">クラウドまでの遅延を足す(東京・大阪・シンガポール・バージニア)</p><div class="row">'+['AWS','Azure','Google Cloud'].map(c=>`<button data-act="ecloud" data-cloud="${c}">${c}</button>`).join(''):''}${g.ai?'<button data-act="aiprep" title="Ollama が動いているか確かめ、モデルが無ければ取ってきて、試しに 1 回聞きます">AI(ローカル)の準備</button><button data-act="aieval" title="よくある失敗 6 件で、AI が合うボタンを出すか試します">AI の答えを試す</button>':''}</div>${g.lab?labHtml(g.lab):''}</div>`};
    let h=KEY_GROUPS.map(grp).join('');const rest=s.secrets.known.filter(k=>!done.has(k.key));
    if(rest.length)h+=grp({id:'etc2',title:'そのほか',hint:'',keys:rest.map(k=>k.key)});
    if(s.secrets.others.length)h+=`<p class="hint">ほかに入っているもの: ${s.secrets.others.map(esc).join(', ')}</p>`;
    $('sk').innerHTML=h;if($('lab_ips')&&!$('lab_ips').value)$('lab_ips').value=$('target').value;}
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
async function saveKeys(scope){const set={};for(const i of scope.querySelectorAll('input')){if(i.value.trim())set[i.id.slice(3)]=i.value.trim()}
  if(!Object.keys(set).length){say('入れた値がありません(変えない欄は空のままで構いません)');return}
  const r=await post('/api/secrets',{set});say(r.log);if(r.ok)for(const i of scope.querySelectorAll('input'))i.value='';refresh()}
$('ssave').onclick=()=>saveKeys($('sk'));
const CHECKS={zcheck:['Zabbix につないでいます…','/api/zabbix_check'],lcheck:['LibreNMS につないでいます…','/api/librenms_check'],echeck:['サイトにつないでいます…','/api/edge_check'],ecloud:['足しています…','/api/edge_cloud']};
$('sk').onclick=async e=>{const b=e.target.closest('button');if(!b)return;
  if(b.dataset.rm){const k=b.dataset.rm;const lb=(b.closest('.sk')||document).querySelector('label[for=sk_'+k+']');
    if(!confirm('「'+(lb?lb.firstChild.textContent.trim():k)+'」を消しますか?'))return;
    const r=await post('/api/secrets',{remove:[k]});say(r.ok?k+' を消しました':r.log);refresh();return}
  const act=b.dataset.act;if(!act)return;
  if(act==='save'){await saveKeys(b.closest('.grp'));return}
  if(act==='labup'||act==='labdel'){await labRun(act==='labup'?'up':'destroy',b,b.dataset.lab);return}
  if(act==='aiprep'||act==='aieval'){await aiJob(act==='aiprep'?'prepare':'eval',b);return}
  const c=CHECKS[act];if(c){say(c[0]);b.disabled=true;const r=await post(c[1],b.dataset.cloud?{cloud:b.dataset.cloud}:undefined);b.disabled=false;say((r.ok?'':'うまくいきませんでした'+NL)+r.log)}};
let lastStatus=null;
const LAB_BTN={install_docker:['docker を入れる','docker を入れます(数分。インターネットが要ります)。よろしいですか?'],
  prune:['使っていない docker のデータを片付ける','使っていない docker のイメージ(名前の無いもの)と作業用のキャッシュを消します。LibreNMS・Zabbix などのデータ(ボリューム)と使っているイメージは消しません。よろしいですか?']};
const LAB_RUN={destroy:'消しています…',install_docker:'docker を入れています…',prune:'片付けています…'};
function labRunText(a,k){return a==='up'?'検証用の '+LABK[k||'librenms'].name+' を立てています…':(LAB_RUN[a]||'実行しています…')}
async function labRun(action,b,kind){
  kind=kind||curLab;curLab=kind;const L=LABK[kind];const tk=L.urlKey.replace('_URL','_TOKEN');
  const urlSet=lastStatus&&lastStatus.secrets.known.some(k=>k.key===L.urlKey&&k.set);
  if(action==='up'&&urlSet&&!confirm(L.urlKey+'・'+tk+' は設定済みです。検証用の '+L.name+' のものに置き換えます。よろしいですか?'))return;
  if(action==='destroy'&&!confirm('検証用の '+L.name+' のコンテナとデータを消します。よろしいですか?'))return;
  if(LAB_BTN[action]&&!confirm(LAB_BTN[action][1]))return;
  const body={action,lab:kind};if(action==='up'){body.ips=$('lab_ips'+L.sfx).value;body.community=$('lab_comm'+L.sfx).value}
  if(b)b.disabled=true;say(labRunText(action,kind));
  const r0=await post('/api/librenms_lab',body);if(!r0.started)say(r0.error||'前の操作がまだ終わっていません。少し待ってください…');
  await waitLab(Date.now());if(b)b.disabled=false;if(action==='up')$('lab_comm'+L.sfx).value='';refresh()}
function labButtons(acts){const p=$('pact');
  for(const a of acts||[]){if(!LAB_BTN[a])continue;const x=document.createElement('button');x.textContent=LAB_BTN[a][0];
    x.dataset.labact=a;x.onclick=()=>labRun(a,x,curLab);p.appendChild(x)}}
async function waitLab(t0){
  for(;;){let j;try{j=await (await fetch('/api/librenms_lab_result')).json()}catch(e){await new Promise(r=>setTimeout(r,3000));continue}
    if(!j.running){if(j.result){say((j.result.ok?'':'うまくいきませんでした'+NL+NL)+j.result.log);labButtons(j.result.actions)}return}
    const sec=Math.round((Date.now()-t0)/1000),tm=sec>=60?Math.floor(sec/60)+' 分 '+(sec%60)+' 秒':sec+' 秒';
    const st=j.stage?('段階 '+j.stage):'準備しています(docker・ディスクの空きを確かめています)';
    const tail=(j.tail||[]).length?NL+NL+'― 最近の出力 ―'+NL+j.tail.join(NL):'';
    if(j.lab)curLab=j.lab;
    say(labRunText(j.action,j.lab)+NL+NL+st+NL+'経過 '+tm+(j.action==='up'?'(初回は全部で '+LABK[j.lab||'librenms'].time+')':'')+tail);
    await new Promise(r=>setTimeout(r,2000))}}
// ── 点検 ──
const SERVER_ACT=a=>a==='wsl_start'||a==='docker_start'||a.startsWith('svc:');
async function doAct(a,b){
  if(a==='checkup')return runCheckup();
  if(SERVER_ACT(a)){if(b)b.disabled=true;say0('実行しています…');const r=await post('/api/checkup_action',{action:a});if(b)b.disabled=false;
    say0((r.ok?'':'うまくいきませんでした'+NL+NL)+r.log);refresh();if(r.ok)setTimeout(runCheckup,1500);return}
  if(a==='aiprep')return aiJob('prepare',b);
  return aiAction(a)}
async function runCheckup(){const b=$('chk');b.disabled=true;say0('点検しています(WSL・docker・ニルヴァーナ・つなぎ先・AI・ディスク)…');
  let r;try{r=await post('/api/checkup')}catch(e){b.disabled=false;say0('点検できませんでした');return}b.disabled=false;
  say(r.log);const p=$('pact');
  for(const it of r.items||[]){if(!it.action||!(it.state==='ng'||it.state==='warn'||(it.state==='skip'&&it.id==='wsl')))continue;
    if(p.querySelector(`[data-ca="${it.action}"]`))continue;
    const x=document.createElement('button');x.textContent=it.action_label||it.action;x.dataset.ca=it.action;x.onclick=()=>doAct(it.action,x);p.appendChild(x)}
  if(!r.ok)aiOffer()}
$('chk').onclick=runCheckup;
function drawAlerts(list){const a=$('alerts');a.textContent='';
  for(const al of list||[]){const d=document.createElement('div');d.className='al';const t=document.createElement('span');t.textContent='⚠ '+al.text;d.appendChild(t);
    if(al.action){const x=document.createElement('button');x.className='small';x.textContent=al.action_label;x.onclick=()=>doAct(al.action,x);d.appendChild(x)}
    a.appendChild(d)}}
$('apreview').onclick=async()=>{say('Zabbix・LibreNMS から装置を読んでいます…');const r=await post('/api/addon_preview');say((r.ok?'':'うまくいきませんでした\\n')+r.log)};
$('upd').onclick=async()=>{if(!confirm('新しい版を取ってきて、設定画面を開き直します。よろしいですか?'))return;
  let v0=null;try{v0=(await (await fetch('/api/status')).json()).pid}catch(e){}
  say('新しい版を確かめています…');const r=await post('/api/update');say((r.ok?'':'うまくいきませんでした\\n')+r.log);
  if(!r.restarting)return;
  for(let i=0;i<60;i++){await new Promise(z=>setTimeout(z,1500));
    try{const s=await (await fetch('/api/status')).json();if(s.pid&&s.pid!==v0){location.reload();return}}catch(e){}}
  say('新しい設定画面に切り替わりませんでした。start-nirvana.bat で開き直してください')};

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
for(const b of document.querySelectorAll('.tab'))b.onclick=()=>showTab(b.dataset.t);
document.addEventListener('click',e=>{const a=e.target.closest('[data-goto]');if(a){e.preventDefault();showTab(a.dataset.goto)}});
for(const r of document.querySelectorAll('input[name=mode]'))r.onchange=applyMode;
$('pclose').onclick=()=>{$('panel').style.display='none';document.body.classList.remove('pan')};
let t0='start';try{t0=localStorage.getItem('nirvanaTab')||'start'}catch(e){}
showTab($('p_'+t0)?t0:'start');applyMode();
refresh();setInterval(refresh,10000);
fetch('/api/result').then(r=>r.json()).then(j=>{if(j.running){busy(true);waitResult(false).then(()=>{busy(false);refresh()})}});
fetch('/api/librenms_lab_result').then(r=>r.json()).then(j=>{if(j.running)waitLab(j.started*1000)});
fetch('/api/ai_help_result').then(r=>r.json()).then(j=>{if(j.running&&j.action!=='ask')waitAi(j.started*1000,j.action)});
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
            # アドオンモード(Zabbix・LibreNMS): 装置に gNMI でつながないので gnmic・Prometheus は使わない
            if not has_addon():
                return {'ok': False, 'log': 'アドオンモードには ZABBIX_TOKEN か、LIBRENMS_URL と LIBRENMS_TOKEN が要ります。'
                                            '「つなぎ先」タブに入れて保存してから、もう一度「開始」を押してください'}
            pre = ''
            if not form['targets']:
                # 装置の IP が空なら、Zabbix・LibreNMS に登録済みの装置をそのまま取り込む
                cfg, notes = addon_inventory()
                if not cfg:
                    return {'ok': False, 'log': '取り込める装置がありませんでした\n' + '\n'.join(notes)}
                form['_config_text'] = addon_config_text(cfg)
                pre = '取り込み: ' + ' / '.join(notes) + '\n\n'
            ok2, log2 = start_nirvana(form)
            log2 = pre + log2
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
        if self.path == '/api/ai_help_result':
            return self._send(200, json.dumps(dict(_ai_job), ensure_ascii=False))
        if self.path == '/api/librenms_lab_result':
            return self._send(200, json.dumps(dict(_lnms_job), ensure_ascii=False))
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
        if self.path == '/api/update':
            return self._send(200, json.dumps(do_update(), ensure_ascii=False))
        if self.path == '/api/addon_preview':
            ok, log = addon_preview()
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        if self.path == '/api/librenms_check':
            ok, log = librenms_check()
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        if self.path == '/api/checkup':
            items = checkup()
            return self._send(200, json.dumps({'ok': not any(i['state'] == 'ng' for i in items), 'items': items,
                                               'log': checkup_text(items)}, ensure_ascii=False))
        if self.path == '/api/checkup_action':
            ok, log = checkup_action(str(body.get('action', '')))
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        if self.path == '/api/ai_help':
            return self._send(200, json.dumps(start_ai_help(body), ensure_ascii=False))
        if self.path == '/api/librenms_lab':
            return self._send(200, json.dumps(start_librenms_lab(body), ensure_ascii=False))
        if self.path == '/api/edge_cloud':
            ok, log = edge_add_cloud(str(body.get('cloud') or 'AWS'))
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
        if self.path == '/api/edge_check':
            ok, log = edge_check()
            return self._send(200, json.dumps({'ok': ok, 'log': log}, ensure_ascii=False))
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
    # Windows の SO_REUSEADDR は二重起動を許してしまうので使わない。Linux・macOS では待ち受け中のポートには
    # 二重に bind できないうえ、使わないと閉じた直後(TIME_WAIT)に開き直せない(「更新」で開き直すときに踏んだ)
    allow_reuse_address = os.name != 'nt'


def main(argv=None):
    ap = argparse.ArgumentParser(description='gNMI 設定画面')
    ap.add_argument('--port', type=int, default=8092)
    ap.add_argument('--no-open', action='store_true', help='ブラウザを開かない')
    ap.add_argument('--wait-port', action='store_true', help='ポートが空くまで待つ(「更新」で開き直すとき)')
    ap.add_argument('--autostart', action='store_true',
                    help='起動したら前回の設定・モードで全部を起動する(ログオン時の自動起動用。パスワード不要)')
    a = ap.parse_args(argv)
    global _gui_port
    _gui_port = a.port
    if not QUICKSTART.exists():
        sys.exit(f'{QUICKSTART} がありません')
    if not on_windows() and not shutil.which('bash'):
        sys.exit('bash がありません')
    if a.wait_port:
        for _ in range(120):                      # 古い設定画面が閉じるまで(最大 60 秒)
            if not port_open(a.port):
                break
            time.sleep(0.5)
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
    global _server
    for i in range(120 if a.wait_port else 1):
        try:
            srv = _Server(('127.0.0.1', a.port), Handler)   # この PC の中からだけ開ける
            break
        except OSError:
            if i == (119 if a.wait_port else 0):
                raise
            time.sleep(0.5)
    _server = srv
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
