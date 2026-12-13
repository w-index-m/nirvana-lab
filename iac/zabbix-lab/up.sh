#!/usr/bin/env bash
# Zabbix 7.0(検証用)を起動し、ニルヴァーナから読むための準備をする。
#   ./up.sh [装置の IP ...]     既定は 10.240.12.1 10.240.12.2(エミュレータの CR1 / CR2)
#   ./up.sh down                コンテナを止める(データは残す)
#   ./up.sh destroy             コンテナとデータを消す
# やること:
#   1. docker compose up -d(db / server / web)、API が応答するまで待つ
#   2. 画面用の Admin のパスワードを既定の zabbix から変える(新しいパスワードは .admin_password)
#   3. ニルヴァーナ用の読み取り専用ユーザー(nirvana-ro、グループ Network を読むだけ)と API トークン
#      トークンは画面に出さず ./.nirvana_token(600)に書く。ニルヴァーナには ZABBIX_TOKEN として渡す
#   4. 装置を「Cisco IOS by SNMP」で登録(community は ZABBIX_SNMP_COMMUNITY、既定 netlab-ro)、
#      すぐに値を取らせ、sysName が取れたらホスト名をそれに変える
# 環境変数: ZABBIX_DIR(compose とトークンを置くフォルダ。既定はこのファイルの場所。設定画面は ~/nirvana-zabbix)
#           ZABBIX_NO_DEFAULT_DEVICES=1(IP を渡さなければ装置を登録しない)、ZBX_REGISTRY(イメージの取得元)
set -euo pipefail
cd "${ZABBIX_DIR:-$(dirname "$0")}"
export ZABBIX_SNMP_COMMUNITY="${ZABBIX_SNMP_COMMUNITY:-netlab-ro}"
export ZBX_API="${ZBX_API:-http://127.0.0.1:${ZBX_WEB_PORT:-8080}/api_jsonrpc.php}"

case "${1:-}" in
  down) docker compose stop; exit 0 ;;
  destroy) docker compose down -v; rm -f .nirvana_token .admin_password; exit 0 ;;
esac

# 段階の行(STAGE n/5 …)は設定画面が「今どこか」の表示に使う
echo "STAGE 1/5 イメージを取ってきます(初回は数分。約 1GB)"
docker compose up --no-start --quiet-pull 2>&1 | grep -viE "^ *(Container|Volume|Network) .* (Creat|Start)" || true
echo "STAGE 2/5 コンテナを起動します"
docker compose up -d
echo "STAGE 3/5 Zabbix の起動を待っています($ZBX_API、初回はデータベースの作成で 2〜4 分)"
for _ in $(seq 1 120); do
  v=$(curl -s --noproxy '*' -H 'Content-Type: application/json-rpc' \
      -d '{"jsonrpc":"2.0","method":"apiinfo.version","params":{},"id":1}' "$ZBX_API" || true)
  case "$v" in *'"result"'*) break ;; esac
  v=''
  sleep 5
done
[ -n "$v" ] || { echo "Zabbix の API が応答しません。docker compose logs server web を見てください" >&2; exit 1; }

if [ $# -eq 0 ] && [ "${ZABBIX_NO_DEFAULT_DEVICES:-}" != 1 ]; then set -- 10.240.12.1 10.240.12.2; fi
export ZBX_IPS="${*:-}"
umask 077
python3 -S - <<'PY'   # -S: 標準ライブラリだけ使う(壊れた .pth があっても止まらない)
import json, os, re, secrets, sys, time, urllib.request
API = os.environ['ZBX_API']
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 127.0.0.1 にプロキシを通さない


def call(method, params, auth=None, timeout=60):
    h = {'Content-Type': 'application/json-rpc'}
    if auth:
        h['Authorization'] = 'Bearer ' + auth
    body = json.dumps({'jsonrpc': '2.0', 'method': method, 'params': params, 'id': 1}).encode()
    d = json.load(op.open(urllib.request.Request(API, body, h), timeout=timeout))
    if 'error' in d:
        raise RuntimeError(f"{method}: {d['error'].get('data') or d['error'].get('message')}")
    return d['result']


print('STAGE 4/5 管理パスワードとニルヴァーナ用のトークンを作ります', flush=True)
s = None
if os.path.exists('.admin_password'):
    try:
        s = call('user.login', {'username': 'Admin', 'password': open('.admin_password').read().strip()})
    except Exception:  # noqa: BLE001
        s = None
if s is None:
    for _ in range(24):          # 画面が上がってもしばらくはログインできないことがある
        try:
            s = call('user.login', {'username': 'Admin', 'password': 'zabbix'})
            break
        except Exception:  # noqa: BLE001
            time.sleep(5)
    if s is None:
        sys.exit('Admin でログインできません(パスワードを変えた場合は .admin_password に書いてください)')
    pw = secrets.token_urlsafe(14)
    uid = call('user.get', {'filter': {'username': 'Admin'}}, s)[0]['userid']
    call('user.update', {'userid': uid, 'current_passwd': 'zabbix', 'passwd': pw}, s)
    open('.admin_password', 'w').write(pw + '\n')
    s = call('user.login', {'username': 'Admin', 'password': pw})
    print('画面用の Admin のパスワードを変えました(.admin_password)')

grp = call('hostgroup.get', {'filter': {'name': ['Network']}}, s)
gid = grp[0]['groupid'] if grp else call('hostgroup.create', {'name': 'Network'}, s)['groupids'][0]
ug = call('usergroup.get', {'filter': {'name': ['nirvana-ro']}}, s)
if ug:
    ugid = ug[0]['usrgrpid']
else:
    ugid = call('usergroup.create', {'name': 'nirvana-ro',
                                     'hostgroup_rights': [{'id': gid, 'permission': 2}]}, s)['usrgrpids'][0]
ro = call('user.get', {'filter': {'username': 'nirvana-ro'}}, s)
role = call('role.get', {'filter': {'name': ['User role']}}, s)[0]['roleid']
rid = ro[0]['userid'] if ro else call('user.create', {
    'username': 'nirvana-ro', 'passwd': secrets.token_urlsafe(18), 'roleid': role,
    'usrgrps': [{'usrgrpid': ugid}]}, s)['userids'][0]
if not (os.path.exists('.nirvana_token') and os.path.getsize('.nirvana_token')):
    old = call('token.get', {'filter': {'userid': rid, 'name': 'nirvana'}}, s)
    if old:
        call('token.delete', [t['tokenid'] for t in old], s)
    tid = call('token.create', {'name': 'nirvana', 'userid': rid}, s)['tokenids'][0]
    open('.nirvana_token', 'w').write(call('token.generate', [tid], s)[0]['token'] + '\n')
    print('ニルヴァーナ用の読み取り専用トークンを .nirvana_token に書きました(表示はしません)')

print('STAGE 5/5 装置を登録します', flush=True)
ips = os.environ.get('ZBX_IPS', '').split()
if ips:
    tpl = call('template.get', {'filter': {'host': ['Cisco IOS by SNMP']}}, s)[0]['templateid']
    comm = os.environ['ZABBIX_SNMP_COMMUNITY']
    known = {i['ip'] for h in call('host.get', {'output': ['hostid'], 'selectInterfaces': ['ip']}, s)
             for i in h['interfaces']}
    new = []
    for ip in ips:
        if ip in known:
            print(f'登録済み: {ip}')
            continue
        print(f'登録しています: {ip}' + ('(テンプレートの展開で 1〜2 分かかります)' if not new else ''), flush=True)
        hid = call('host.create', {
            'host': ip, 'groups': [{'groupid': gid}], 'templates': [{'templateid': tpl}],
            'macros': [{'macro': '{$SNMP_COMMUNITY}', 'value': comm}],
            'interfaces': [{'type': 2, 'main': 1, 'useip': 1, 'ip': ip, 'dns': '', 'port': '161',
                            'details': {'version': 2, 'bulk': 1, 'community': '{$SNMP_COMMUNITY}'}}]}, s, timeout=600)['hostids'][0]
        new.append((hid, ip))
    # すぐに値を取らせる(既定のままだと IF の発見は 1 時間おき)
    for hid, _ip in new:
        ids = [r['itemid'] for r in call('discoveryrule.get', {'hostids': hid, 'output': ['itemid']}, s)]
        ids += [i['itemid'] for i in call('item.get', {'hostids': hid, 'output': ['itemid', 'key_']}, s)
                if i['key_'].startswith(('get[', 'walk['))]
        if ids:
            call('task.create', [{'type': 6, 'request': {'itemid': x}} for x in ids], s)
    # sysName が取れたらホスト名をそれにする(画面とニルヴァーナで装置の名前が分かりやすいように)
    left = dict(new)
    for _ in range(18):
        for hid in list(left):
            it = call('item.get', {'hostids': hid, 'filter': {'key_': 'system.name'}, 'output': ['lastvalue']}, s)
            name = re.sub(r'[^A-Za-z0-9._ -]', '-', (it[0]['lastvalue'] if it else '').strip())[:120]
            if name:
                try:
                    call('host.update', {'hostid': hid, 'host': name}, s)
                    print(f'ホスト名: {left[hid]} → {name}')
                except Exception as e:  # noqa: BLE001
                    print(f'ホスト名を変えられませんでした({left[hid]}): {e}')
                del left[hid]
        if not left:
            break
        time.sleep(10)
    for ip in left.values():
        print(f'まだ sysName が取れていません({ip}): SNMP に応答するか確かめてください。名前は IP のままです')
PY

cat <<EOF2

画面: ${ZBX_API%/api_jsonrpc.php}/(Admin / .admin_password)
ニルヴァーナの設定(config.yaml の sources):
  zabbix:
    url: $ZBX_API
    token: \${ZABBIX_TOKEN}
起動例: ZABBIX_TOKEN=\$(cat $(pwd)/.nirvana_token) python3 server.py -c config.yaml
EOF2
