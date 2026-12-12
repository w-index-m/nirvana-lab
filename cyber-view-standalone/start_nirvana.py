"""ニルヴァーナを、モードを選んで起動する(PC の再起動の後にそのまま使える)。

  start-nirvana-cli.bat をダブルクリック(Windows)→ 番号でモードを選ぶ
  python start_nirvana.py --mode native|zabbix|both

モード:
  native  ネイティブモード        8091  自分で集める: gNMI(gnmic)・SNMP → ヴァルハラ(Prometheus)、syslog・フローを直接受ける
  zabbix  Zabbix アドオンモード    8093  既存の Zabbix を API で読むだけ(機器側の設定は不要)
  both    両方を並べる             8091 と 8093

やること:
  1. モードに要るものだけ WSL で起動する(Zabbix は ~/zabbix/compose.yaml(無ければ検証用の ~/nirvana-zabbix)を docker compose up -d、
     ネイティブは gnmic・Prometheus 等を前回の設定のまま gnmi-quickstart.sh restart)
  2. ~/.nirvana-gnmi/nirvana.yaml(設定画面が書いたもの)から、モードごとの設定
     nirvana-native.yaml(Zabbix を外したもの)/ nirvana-zabbix.yaml(Zabbix だけ)を作る
  3. nirvana.env の秘密(ZABBIX_TOKEN など)を環境変数にして起動し、ブラウザで開く
  4. Ctrl+C で止める(WSL の道具・Zabbix は動かしたまま)

前提: 設定画面(start-nirvana.bat)で 1 回「開始」して nirvana.yaml を作ってあること。Zabbix アドオンモードは
nirvana.env に ZABBIX_TOKEN が要る。SNMP の community は nirvana.env の NIRVANA_SNMP_COMMUNITY、無ければ WSL の
~/nirvana-gnmi/snmp-auth.yml から取る。
"""
import argparse
import os
import subprocess
import sys
import time
import webbrowser

import yaml

import setup_gui as gui

PORT_MAIN = gui.NIRVANA_PORT          # 8091
PORT_ZBX = int(os.environ.get('NIRVANA_ZABBIX_PORT', '8093'))
WSL = gui.WSL


_capture = None      # 設定画面から呼ぶときは、ここに出力を集めて画面に出す


def say(msg):
    if _capture is not None:
        _capture.append(msg)
    try:
        print(msg, flush=True)
    except (OSError, ValueError, AttributeError):
        pass          # pythonw(窓なし)で動かしているときは出す先が無い


def wsl_run(cmd, timeout=180, stdin=None, env=None, root=False):
    """WSL(Linux ならそのまま bash)でコマンドを動かす。(終了コード, 出力)。root=True は WSL の root で(パスワード不要)"""
    if gui.on_windows():
        argv = (['wsl', '-u', 'root', '-e', 'sh', '-c', cmd] if root else WSL + ['bash', '-lc', cmd])
    else:
        argv = ['bash', '-lc', cmd]
    try:
        p = subprocess.run(argv, input=stdin, capture_output=True, timeout=timeout, env=env)
    except FileNotFoundError:
        return 127, 'WSL(bash)が見つかりません'
    except subprocess.TimeoutExpired:
        return 124, f'{timeout} 秒たっても終わりませんでした'
    out = (p.stdout or b'').decode('utf-8', 'replace') + (p.stderr or b'').decode('utf-8', 'replace')
    return p.returncode, gui.ANSI.sub('', out).strip()


def ensure_docker():
    """WSL の docker が止まっていれば起こす(Windows は WSL の root で動かすのでパスワードは聞かれない)"""
    code, _ = wsl_run('docker info >/dev/null 2>&1', timeout=30)
    if code == 0:
        return True
    if gui.on_windows():
        wsl_run('service docker start >/dev/null 2>&1 || true', timeout=60, root=True)
    else:
        wsl_run('sudo -n service docker start >/dev/null 2>&1 || true', timeout=60)
    for _ in range(10):
        if wsl_run('docker info >/dev/null 2>&1', timeout=30)[0] == 0:
            return True
        time.sleep(1)
    return False


# Zabbix の compose の場所: 自分で入れた ~/zabbix、無ければ操作パネルで立てた検証用の ~/nirvana-zabbix
ZBX_CD = ('d=; for x in ~/zabbix ~/nirvana-zabbix; do '
          'if [ -f "$x/compose.yaml" ] || [ -f "$x/docker-compose.yml" ]; then d=$x; break; fi; done; '
          '[ -n "$d" ] || exit 9; cd "$d"')


def start_zabbix():
    if wsl_run(f'({ZBX_CD})', timeout=30)[0] == 0:
        ensure_docker()
    code, out = wsl_run(f'{ZBX_CD} && docker compose up -d 2>&1 | tail -n 5')
    if code == 9:
        say('  Zabbix: ~/zabbix/compose.yaml も検証用の ~/nirvana-zabbix も無いので飛ばします')
    elif code == 0:
        say('  Zabbix: 起動しました(画面 http://localhost:8080)')
    else:
        say(f'  Zabbix: 起動できませんでした(docker が止まっていれば WSL で「sudo service docker start」)\n{out}')


def restart_tools():
    argv, stdin, env = gui.quickstart_cmd('restart')
    env = dict(os.environ, **env)
    try:
        p = subprocess.run(argv, input=stdin, capture_output=True, timeout=240, env=env)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        say(f'  gnmic・Prometheus: 起動できませんでした({e})')
        return
    out = gui.ANSI.sub('', (p.stdout or b'').decode('utf-8', 'replace') + (p.stderr or b'').decode('utf-8', 'replace'))
    if p.returncode == 0:
        say('  gnmic・Prometheus: 起動し、装置から値が届いています')
    elif p.returncode == gui.NO_VALUES_YET:
        say('  gnmic・Prometheus: 起動しました。装置からはまだ値が届いていません(装置が止まっていないか確かめてください)')
    else:
        say('  gnmic・Prometheus: 起動できませんでした')
    tail = [ln for ln in out.splitlines() if ln.strip()][-6:]
    for ln in tail:
        say('    ' + ln)


MODES = {
    'native': 'ネイティブモード(gNMI・SNMP → ヴァルハラ、syslog・フローを直接受ける)',
    'zabbix': 'アドオンモード(既存の Zabbix・LibreNMS を読むだけ)',
    'both': '両方を並べる(8091 ネイティブ / 8093 Zabbix アドオン)',
}


def zabbix_config(cfg):
    """アドオンモードの設定: 既存の監視(Zabbix・LibreNMS)だけを読む(どちらも無ければ None)。
    syslog・フローの受け口は外す"""
    src = (cfg or {}).get('sources') or {}
    keep = {k: src[k] for k in ('zabbix', 'librenms') if src.get(k)}
    if not keep:
        return None
    if src.get('rate_order'):
        keep['rate_order'] = src['rate_order']
    out = dict(cfg)
    out['sources'] = keep
    out['title'] = 'ADD-ON' if 'librenms' in keep else 'ZABBIX ADD-ON'
    out['mode'] = 'zabbix'
    return out


def native_config(cfg):
    """ネイティブモードの設定: Zabbix・LibreNMS を外す(ほかのデータ元が無ければ None)"""
    src = dict((cfg or {}).get('sources') or {})
    src.pop('zabbix', None)
    src.pop('librenms', None)
    src.pop('rate_order', None)
    if not src:
        return None
    out = dict(cfg)
    out['sources'] = src
    out['title'] = 'NATIVE'
    out['mode'] = 'native'
    return out


def ask_mode(inp=input):
    keys = list(MODES)
    say('起動するモードを選んでください:')
    for i, k in enumerate(keys, 1):
        say(f'  {i}. {MODES[k]}')
    while True:
        a = (inp('番号 [3]: ') or '3').strip().lower()
        if a.isdigit() and 1 <= int(a) <= len(keys):
            return keys[int(a) - 1]
        if a in MODES:
            return a
        say('1〜3 の番号で選んでください')


def snmp_community_from_wsl():
    code, out = wsl_run('cat ~/nirvana-gnmi/snmp-auth.yml 2>/dev/null', timeout=30)
    if code != 0 or not out:
        return ''
    try:
        return str(yaml.safe_load(out)['auths']['nirvana']['community'])
    except Exception:  # noqa: BLE001
        return ''


def stop_port(port, pidfile):
    """前にこのスクリプトか設定画面が起動したもの(pid を記録してある)を止める"""
    try:
        pid = int(pidfile.read_text(encoding='utf-8').strip())
        os.kill(pid, 15)
    except (OSError, ValueError):
        pass
    for _ in range(20):
        if not gui.port_open(port):
            break
        time.sleep(0.25)
    pidfile.unlink(missing_ok=True)


def launch(cfg_path, port, name, env):
    pidfile = gui.STATE_DIR / f'{name}.pid'
    stop_port(port, pidfile)
    if gui.port_open(port):
        say(f'  {port}: ほかのプログラムが使っています(前に手で起動したニルヴァーナ? その画面で Ctrl+C してください)')
        return None
    log = open(gui.STATE_DIR / f'{name}.log', 'w', encoding='utf-8')  # noqa: SIM115
    p = subprocess.Popen([sys.executable, str(gui.HERE / 'server.py'), '-c', str(cfg_path), '--port', str(port)],
                         cwd=str(gui.HERE), stdout=log, stderr=log, env=env)
    pidfile.write_text(str(p.pid), encoding='utf-8')
    for _ in range(60):
        if p.poll() is not None:
            tail = (gui.STATE_DIR / f'{name}.log').read_text(encoding='utf-8', errors='replace')[-600:]
            say(f'  {port}: 起動できませんでした\n{tail}')
            return None
        if gui.port_open(port):
            say(f'  {port}: 起動しました  http://localhost:{port}/?view=links(ログ {gui.STATE_DIR / (name + ".log")})')
            return p
        time.sleep(0.5)
    say(f'  {port}: 起動を待ちきれませんでした({gui.STATE_DIR / (name + ".log")} を見てください)')
    return p


def wait_until_stopped(procs):
    while any(p.poll() is None for p in procs):
        time.sleep(1)
    say('ニルヴァーナが止まりました(ログを見てください)')


def mode_configs(mode, cfg):
    """(ネイティブの設定 or None, Zabbix アドオンの設定 or None, 足りないものの説明)"""
    want_native, want_zbx = mode in ('native', 'both'), mode in ('zabbix', 'both')
    ncfg = native_config(cfg) if want_native else None
    zcfg = zabbix_config(cfg) if want_zbx else None
    why = []
    if want_zbx and not zcfg:
        why.append('アドオンモードには Zabbix か LibreNMS の設定が要ります: nirvana.env に ZABBIX_TOKEN=...'
                   '(または LIBRENMS_URL=... と LIBRENMS_TOKEN=...)を書き(設定画面の「つなぎ先」タブでも可)、'
                   '設定画面で「開始」を押し直してください')
    if want_native and not ncfg:
        why.append('ネイティブモードのデータ元がありません(設定画面で「開始」を押し直してください)')
    return ncfg, zcfg, why


def prepare_and_launch(mode, env, zabbix_server=True, tools=True):
    """nirvana.yaml からモードの設定を作り、要るものを起動する。[(設定ファイル, ポート, 名前, Popen or None)]"""
    main_cfg = gui.STATE_DIR / 'nirvana.yaml'
    if not main_cfg.exists():
        say(f'{main_cfg} がありません。先に設定画面(start-nirvana.bat)で 1 回「開始」を押してください')
        return []
    cfg = yaml.safe_load(main_cfg.read_text(encoding='utf-8')) or {}
    ncfg, zcfg, why = mode_configs(mode, cfg)
    for w in why:
        say(w)
    if not ncfg and not zcfg:
        return []
    say(f'モード: {MODES[mode]}')
    say('[1/3] WSL の道具を起動します')
    if zcfg and zabbix_server and 'zabbix' in (zcfg.get('sources') or {}):   # LibreNMS だけなら WSL の Zabbix は起こさない
        start_zabbix()
    if ncfg and tools:
        restart_tools()
    say('[2/3] 設定を用意します')
    env = dict(env)
    targets = []
    if ncfg:
        p = gui.STATE_DIR / 'nirvana-native.yaml'
        p.write_text(yaml.safe_dump(ncfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
        say(f'  {p} を作りました')
        targets.append((p, PORT_MAIN, 'nirvana'))
        if 'snmp' in ncfg['sources'] and not env.get('NIRVANA_SNMP_COMMUNITY'):
            env['NIRVANA_SNMP_COMMUNITY'] = snmp_community_from_wsl()
            if not env['NIRVANA_SNMP_COMMUNITY']:
                say('  SNMP の community が分かりません(nirvana.env に NIRVANA_SNMP_COMMUNITY=... を書いてください)')
    if zcfg:
        p = gui.STATE_DIR / 'nirvana-zabbix.yaml'
        p.write_text(yaml.safe_dump(zcfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
        say(f'  {p} を作りました')
        targets.append((p, PORT_ZBX, 'nirvana-zabbix'))
    say('[3/3] ニルヴァーナを起動します')
    return [(c, port, name, launch(c, port, name, env)) for c, port, name in targets]


def main(argv=None, inp=input):
    ap = argparse.ArgumentParser(description='ニルヴァーナをモードを選んで起動する(native / zabbix / both)')
    ap.add_argument('--mode', choices=list(MODES), help='省略すると番号で聞く')
    ap.add_argument('--no-zabbix-server', action='store_true', help='WSL の Zabbix(docker)を起動しない')
    ap.add_argument('--no-tools', action='store_true', help='gnmic・Prometheus を起動し直さない')
    ap.add_argument('--no-browser', action='store_true', help='ブラウザを開かない')
    a = ap.parse_args(argv)

    if not (gui.STATE_DIR / 'nirvana.yaml').exists():
        say(f'{gui.STATE_DIR / "nirvana.yaml"} がありません。先に start-nirvana.bat(設定画面)で 1 回「開始」を押してください')
        return 1
    mode = a.mode or ask_mode(inp)
    started = prepare_and_launch(mode, dict(os.environ, **gui.secrets_for_nirvana()),
                                 zabbix_server=not a.no_zabbix_server, tools=not a.no_tools)
    procs = [p for *_, p in started if p]
    if not procs:
        return 1
    if not a.no_browser:
        for _, port, _, p in started:
            if p:
                webbrowser.open(f'http://localhost:{port}/?view=links')
    say('\n動いています。止めるときはこの画面で Ctrl+C(WSL の gnmic・Prometheus・Zabbix は動いたまま)')
    try:
        wait_until_stopped(procs)
    except KeyboardInterrupt:
        say('止めます…')
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for _, _, name, _ in started:
            (gui.STATE_DIR / f'{name}.pid').unlink(missing_ok=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
