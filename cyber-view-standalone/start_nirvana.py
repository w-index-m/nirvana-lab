"""8091(設定画面の設定)と 8093(Zabbix だけ)のニルヴァーナを、1 回でまとめて起動する。

  start-nirvana-pair.bat をダブルクリック(Windows)、または  python start_nirvana_pair.py

やること(PC の再起動の後にそのまま使える):
  1. WSL の Zabbix(~/zabbix/compose.yaml があれば docker compose up -d)を起動する
  2. gnmic・Prometheus(・snmp_exporter・Loki・Grafana)を前回の設定のまま起動し直す(gnmi-quickstart.sh restart)
  3. ~/.nirvana-gnmi/nirvana.yaml(設定画面が書いたもの)から、Zabbix だけを読む nirvana-zabbix.yaml を作る
  4. nirvana.env の秘密(ZABBIX_TOKEN など)を環境変数にして、8091 と 8093 を起動する
  5. Ctrl+C で 2 つとも止める(WSL の道具・Zabbix は動かしたまま)

前提: 設定画面(start-nirvana-gnmi.bat)で 1 回「開始」して nirvana.yaml を作ってあること。
SNMP の community は nirvana.env の NIRVANA_SNMP_COMMUNITY、無ければ WSL の ~/nirvana-gnmi/snmp-auth.yml から取る。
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


def say(msg):
    print(msg, flush=True)


def wsl_run(cmd, timeout=180, stdin=None, env=None):
    """WSL(Linux ならそのまま bash)でコマンドを動かす。(終了コード, 出力)"""
    argv = WSL + ['bash', '-lc', cmd] if gui.on_windows() else ['bash', '-lc', cmd]
    try:
        p = subprocess.run(argv, input=stdin, capture_output=True, timeout=timeout, env=env)
    except FileNotFoundError:
        return 127, 'WSL(bash)が見つかりません'
    except subprocess.TimeoutExpired:
        return 124, f'{timeout} 秒たっても終わりませんでした'
    out = (p.stdout or b'').decode('utf-8', 'replace') + (p.stderr or b'').decode('utf-8', 'replace')
    return p.returncode, gui.ANSI.sub('', out).strip()


def start_zabbix():
    code, out = wsl_run('[ -f ~/zabbix/compose.yaml ] || exit 9; cd ~/zabbix && '
                        '(docker info >/dev/null 2>&1 || sudo -n service docker start >/dev/null 2>&1 || true) && '
                        'docker compose up -d 2>&1 | tail -n 5')
    if code == 9:
        say('  Zabbix: ~/zabbix/compose.yaml が無いので飛ばします')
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


def zabbix_config(cfg):
    """nirvana.yaml の中身から、Zabbix だけを読む設定を作る(無ければ None)。syslog・フローの受け口は 8091 と取り合うので外す"""
    src = (cfg or {}).get('sources') or {}
    if 'zabbix' not in src:
        return None
    out = dict(cfg)
    out['sources'] = {'zabbix': src['zabbix']}
    out['title'] = 'Zabbix'
    return out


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


def main(argv=None):
    ap = argparse.ArgumentParser(description='8091 と 8093(Zabbix だけ)のニルヴァーナをまとめて起動する')
    ap.add_argument('--no-zabbix-server', action='store_true', help='WSL の Zabbix(docker)を起動しない')
    ap.add_argument('--no-tools', action='store_true', help='gnmic・Prometheus を起動し直さない')
    ap.add_argument('--no-browser', action='store_true', help='ブラウザを開かない')
    a = ap.parse_args(argv)

    main_cfg = gui.STATE_DIR / 'nirvana.yaml'
    if not main_cfg.exists():
        say(f'{main_cfg} がありません。先に start-nirvana-gnmi.bat(設定画面)で 1 回「開始」を押してください')
        return 1
    say('[1/3] WSL の道具を起動します')
    if not a.no_zabbix_server:
        start_zabbix()
    if not a.no_tools:
        restart_tools()

    say('[2/3] 設定を用意します')
    cfg = yaml.safe_load(main_cfg.read_text(encoding='utf-8')) or {}
    zcfg = zabbix_config(cfg)
    zbx_path = gui.STATE_DIR / 'nirvana-zabbix.yaml'
    if zcfg:
        zbx_path.write_text(yaml.safe_dump(zcfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
        say(f'  {zbx_path} を作りました')
    else:
        say('  nirvana.yaml に Zabbix が入っていないので 8093 は起動しません(nirvana.env に ZABBIX_TOKEN を書いて設定画面で「開始」)')
    secrets = gui.load_secrets()
    env = dict(os.environ, **secrets)
    if 'snmp' in (cfg.get('sources') or {}) and not env.get('NIRVANA_SNMP_COMMUNITY'):
        env['NIRVANA_SNMP_COMMUNITY'] = snmp_community_from_wsl()
        if not env['NIRVANA_SNMP_COMMUNITY']:
            say('  SNMP の community が分かりません(nirvana.env に NIRVANA_SNMP_COMMUNITY=... を書いてください)')

    say('[3/3] ニルヴァーナを起動します')
    procs = [p for p in (launch(main_cfg, PORT_MAIN, 'nirvana', env),
                         launch(zbx_path, PORT_ZBX, 'nirvana-zabbix', env) if zcfg else None) if p]
    if not procs:
        return 1
    if not a.no_browser:
        webbrowser.open(f'http://localhost:{PORT_MAIN}/?view=links')
        if zcfg:
            webbrowser.open(f'http://localhost:{PORT_ZBX}/?view=links')
    say('\n動いています。止めるときはこの画面で Ctrl+C(WSL の gnmic・Prometheus・Zabbix は動いたまま)')
    try:
        wait_until_stopped(procs)
    except KeyboardInterrupt:
        say('止めます…')
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for name in ('nirvana', 'nirvana-zabbix'):
            (gui.STATE_DIR / f'{name}.pid').unlink(missing_ok=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
