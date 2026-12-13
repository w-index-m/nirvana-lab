#!/usr/bin/env bash
# LibreNMS(検証用)を起動し、ニルヴァーナから読むための準備をする。
#   ./up.sh [装置の IP ...]     既定は 10.240.12.1 10.240.12.2(エミュレータの CR1 / CR2)
#   ./up.sh down                コンテナを止める(データは残す)
#   ./up.sh destroy             コンテナとデータを消す
# やること:
#   1. docker compose up -d(db / redis / librenms / dispatcher)、画面が応答するまで待つ
#   2. 画面用の管理ユーザー(admin、パスワードは .admin_password に保存)
#   3. ニルヴァーナ用の読み取り専用ユーザー(nirvana-ro、global-read)と API トークン
#      トークンは画面に出さず ./.nirvana_token(600)に書く。ニルヴァーナには LIBRENMS_TOKEN として渡す
#   4. 装置を SNMP v2c(community は LIBRENMS_SNMP_COMMUNITY、既定 netlab-ro)で登録し、すぐ 1 回ポーリング
# 環境変数: LIBRENMS_DIR(compose とトークンを置くフォルダ。既定はこのファイルの場所。設定画面は ~/nirvana-librenms)
#           LIBRENMS_NO_DEFAULT_DEVICES=1(IP を渡さなければ装置を登録しない)
set -euo pipefail
cd "${LIBRENMS_DIR:-$(dirname "$0")}"
COMMUNITY="${LIBRENMS_SNMP_COMMUNITY:-netlab-ro}"
URL="${LIBRENMS_URL:-http://127.0.0.1:8000}"

lnms() { docker compose exec -T --user librenms librenms lnms "$@"; }

case "${1:-}" in
  down) docker compose down; exit 0 ;;
  destroy) docker compose down -v; rm -f .nirvana_token .admin_password; exit 0 ;;
esac

# 段階の行(STAGE n/5 …)は設定画面が「今どこか」の表示に使う
echo "STAGE 1/5 イメージを取ってきます(初回は数分。約 2GB)"
docker compose up --no-start --quiet-pull 2>&1 | grep -viE "^ *(Container|Volume|Network) .* (Creat|Start)" || true
echo "STAGE 2/5 コンテナを起動します"
docker compose up -d
echo "STAGE 3/5 LibreNMS の起動を待っています($URL、初回は 3〜5 分)"
# 初めての起動では管理ユーザーがまだ無いので /login は /install へ 302 で飛ばす(それも「動いている」とみなす)
for _ in $(seq 1 120); do
  r=$(curl -s --noproxy '*' -o /dev/null -w '%{http_code} %{redirect_url}' "$URL/login" || true)
  code=${r%% *}
  case "$r" in "200 "*|"302 "*/install) code=200; break ;; esac
  sleep 5
done
[ "$code" = 200 ] || { echo "LibreNMS が応答しません(HTTP $code)。docker compose logs librenms を見てください" >&2; exit 1; }

echo "STAGE 4/5 管理ユーザーとニルヴァーナ用のトークンを作ります"
# 管理ユーザー(画面を見る用)。既にあれば作らない
pw=$(head -c 18 /dev/urandom | base64 | tr -d '/+=')
if lnms user:add -p "$pw" -r admin admin >/dev/null 2>&1; then
  (umask 077; printf '%s\n' "$pw" > .admin_password)
  echo "管理ユーザー admin を作りました(パスワードは .admin_password)"
fi

# ニルヴァーナ用: 読み取り専用ユーザーとトークン
if [ ! -s .nirvana_token ]; then
  lnms user:add -p "$(head -c 18 /dev/urandom | base64)" -r global-read nirvana-ro >/dev/null 2>&1 || true
  umask 077
  lnms api:token-create --name=nirvana nirvana-ro | grep -oE '[A-Za-z0-9|]{30,}' | head -1 > .nirvana_token
  [ -s .nirvana_token ] || { echo "トークンを作れませんでした" >&2; exit 1; }
  echo "ニルヴァーナ用の読み取り専用トークンを .nirvana_token に書きました(表示はしません)"
fi

# ポーリングは dispatcher(サイドカー)に任せる(既定の legacy だと cron が要り、このコンテナでは誰も取りに行かない)
for k in poller discovery services; do
  lnms config:set "schedule_type.$k" dispatcher >/dev/null 2>&1 || true
done

echo "STAGE 5/5 装置を登録します"
# 装置の登録
if [ $# -eq 0 ] && [ "${LIBRENMS_NO_DEFAULT_DEVICES:-}" != 1 ]; then set -- 10.240.12.1 10.240.12.2; fi
for ip in ${1+"$@"}; do
  if lnms device:add --v2c -c "$COMMUNITY" "$ip" >/dev/null 2>&1; then
    echo "登録: $ip"
  else
    echo "登録済みか、SNMP に応答しません: $ip"
  fi
done
lnms device:poll all -q >/dev/null 2>&1 || true

cat <<EOF

画面: $URL(admin / .admin_password)
ニルヴァーナの設定(config.yaml の sources):
  librenms:
    url: $URL
    token: \${LIBRENMS_TOKEN}
起動例: LIBRENMS_TOKEN=\$(cat $(pwd)/.nirvana_token) python3 server.py -c config.yaml
EOF
