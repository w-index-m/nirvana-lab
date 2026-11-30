#!/usr/bin/env bash
# ニルヴァーナ監視スタックのデプロイ(IaC エントリポイント)
#
#   ./deploy.sh up       エミュレータにラボを作り、snmp_exporter / ヴァルハラ / Loki / syslog 中継 / ニルヴァーナを起動
#   ./deploy.sh status   各コンポーネントのヘルスと、ニルヴァーナが見ているもの
#   ./deploy.sh check    4つの経路(SNMP ポーリング・TRAP・syslog・フロー)と SNMP の許可制限、
#                        BGP の隣接と能動監視(ping・DNS・TLS・HTTP)を実際に試す
#                        (CR1 の Gi0/0/0 を一度 shutdown して戻す。ラボ専用)
#   ./deploy.sh down     コンテナ停止(データは残す)
#   ./deploy.sh destroy  コンテナとデータを削除
#
# 前提: エミュレータが起動済み(例: NETLAB_AUTH_DISABLE=1 python app.py)、docker compose v2
# 実機だけを見る場合は SKIP_LAB=1 ./deploy.sh up(nirvana/config.yaml と prometheus/targets/devices.yml を実機に書き換えておく)
set -euo pipefail
cd "$(dirname "$0")"
EMU="${EMU_URL:-http://localhost:8000}"
VALHALLA="http://127.0.0.1:9091"
NIRVANA="http://127.0.0.1:8090"
log() { echo "[deploy] $*"; }
wait_http() {  # wait_http <url> <name> [秒]
  for _ in $(seq 1 "${3:-90}"); do curl -sf -o /dev/null "$1" && { log "$2: ready"; return 0; }; sleep 1; done
  log "$2: $1 が応答しません"; return 1
}

case "${1:-up}" in
  up)
    command -v docker >/dev/null || { log "docker がありません"; exit 1; }
    docker info >/dev/null 2>&1 || { log "docker デーモンが動いていません (systemd が無い環境は: nohup dockerd &)"; exit 1; }
    if [ -z "${SKIP_LAB:-}" ]; then
      wait_http "$EMU/api/health" "emulator" 5 || { log "先にエミュレータを起動してください: NETLAB_AUTH_DISABLE=1 python app.py"; exit 1; }
      ./lab/provision_nirvana_lab.sh
      # 能動監視の宛先(ラボ用の DNS・HTTPS・HTTP)。実機なら prometheus/probes/*.yml を書き換える
      if ! curl -sf -o /dev/null http://127.0.0.1:8088/; then
        nohup python3 lab/probe_targets.py > lab/.probe_targets.log 2>&1 &
        echo $! > lab/.probe_targets.pid
      fi
    fi
    mkdir -p nirvana/data
    # 社内プロキシの独自 CA があればニルヴァーナのビルドに渡す(../../cyber-view-standalone/extra-ca/*.crt)
    docker compose up -d --build
    wait_http "http://127.0.0.1:9117/-/healthy" "snmp_exporter"
    wait_http "http://127.0.0.1:9118/-/healthy" "blackbox_exporter"
    wait_http "$VALHALLA/-/ready" "valhalla(prometheus)"
    wait_http "http://127.0.0.1:3101/ready" "loki" 120
    wait_http "$NIRVANA/api/health" "nirvana"
    log "ニルヴァーナ:   $NIRVANA/  (NETWORK / ROUTER LINKS / ATT&CK / WAN / DARKNET / BOARD)"
    log "ヴァルハラ:     $VALHALLA/targets   (警報: $VALHALLA/alerts)"
    log "トラフィックを流す: ../cisco-traffic-monitoring/lab/traffic_gen.sh"
    ;;
  status)
    docker compose ps
    curl -sf "$NIRVANA/api/health" && echo
    curl -sf "$NIRVANA/api/traffic/links" | python3 -c 'import json,sys
for l in json.load(sys.stdin)["links"]:
    print("  {} {} ⇄ {} {}  {}  {:.0f} bps".format(l["host_a"], l["iface_a"], l["host_b"], l["iface_b"], l["state"], l["ab_bps"] + l["ba_bps"]))' || true
    curl -sf "$NIRVANA/api/darknet" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  darknet:", d["sensor"]["label"], d["hour"]["cats"])' || true
    curl -sf "$NIRVANA/api/wan" | python3 -c 'import json,sys
for p in json.load(sys.stdin)["paths"]: print("  wan: {} {} ms loss {:.0%}".format(p["label"], p["rtt_ms"], p["loss"]))' || true
    ;;
  check)
    pass=0; fail=0
    ok() { log "OK   $*"; pass=$((pass+1)); }
    ng() { log "NG   $*"; fail=$((fail+1)); }
    emu_cli() { curl -sf -H 'Content-Type: application/json' -X POST "$EMU/api/cli" \
                  -d "$(python3 -c 'import json,sys;print(json.dumps({"device_id":sys.argv[1],"command":sys.argv[2]}))' "$1" "$2")" >/dev/null; }
    # 1) SNMP ポーリング: ヴァルハラが3台とも取れているか
    up=$(curl -sf "$VALHALLA/api/v1/query" --data-urlencode 'query=sum(up{job="cisco-snmp"})' \
         | python3 -c 'import json,sys;r=json.load(sys.stdin)["data"]["result"];print(int(float(r[0]["value"][1])) if r else 0)' || echo 0)
    [ "$up" -ge 3 ] && ok "SNMP ポーリング: ヴァルハラが $up 台から取得" || ng "SNMP ポーリング: up=$up"
    # 2) SNMP の許可制限: 許可した範囲からは応答、それ以外(10.99.0.9)からは無応答
    if command -v snmpget >/dev/null; then
      if snmpget -v2c -c netlab-ro -t1 -r0 10.240.12.1 1.3.6.1.2.1.1.5.0 >/dev/null 2>&1; then ok "SNMP 許可: 10.240.0.0/16 からは応答"; else ng "SNMP 許可: 許可した送信元から応答なし"; fi
      if ip addr add 10.99.0.9/32 dev lo 2>/dev/null || ip addr show dev lo | grep -q 10.99.0.9; then
        if snmpget -v2c -c netlab-ro -t1 -r0 --clientaddr=10.99.0.9 10.240.12.1 1.3.6.1.2.1.1.5.0 >/dev/null 2>&1; then
          ng "SNMP 制限: 許可していない 10.99.0.9 から読めてしまう"; else ok "SNMP 制限: 許可していない 10.99.0.9 からは無応答"; fi
      else log "SKIP SNMP 制限(lo に 10.99.0.9 を足す権限がありません)"; fi
    else log "SKIP SNMP 許可/制限(snmpget がありません: apt-get install snmp)"; fi
    # 3) フロー: CR2 から ping を流し、ニルヴァーナが NetFlow / sFlow を受けているか
    emu_cli cr2 "ping 10.240.1.1 repeat 20"; emu_cli nx1 "ping 10.240.12.1 count 20"; sleep 5
    fl=$(curl -sf "$NIRVANA/api/darknet" | python3 -c 'import json,sys;print(json.load(sys.stdin)["sensor"]["label"])' || echo '')
    case "$fl" in *フロー*) ok "フロー: $fl" ;; *) ng "フロー: ニルヴァーナがフローを受けていません ($fl)" ;; esac
    q() { curl -sf "$VALHALLA/api/v1/query" --data-urlencode "query=$1" | python3 -c 'import json,sys
r=json.load(sys.stdin)["data"]["result"];print(" ".join(x["value"][1] for x in r) or "-")' || echo -; }
    # 4) BGP: ヴァルハラが BGP4-MIB で CR1 ⇄ CR2 の隣接を Established(6)と見ているか
    bg=$(q 'bgpPeerState{job="cisco-snmp"}')
    case "$bg" in "6 6") ok "BGP: bgpPeerState = $bg(6 = established)" ;; *) ng "BGP: bgpPeerState = $bg" ;; esac
    # 5) TRAP / syslog / POLL: CR1 ⇄ CR2 を一度落として、ニルヴァーナがどの経路で断を見たか
    emu_cli cr1 "configure terminal"; emu_cli cr1 "interface GigabitEthernet0/0/0"; emu_cli cr1 "shutdown"; emu_cli cr1 "end"
    log "CR1 Gi0/0/0 を shutdown しました。ヴァルハラの次の取得(15秒)を待ちます"
    sleep 25
    ev=$(curl -sf "$NIRVANA/api/traffic/links" | python3 -c 'import json,sys
for l in json.load(sys.stdin)["links"]:
    if {l["host_a"], l["host_b"]} == {"CR1", "CR2"}: print(" ".join(l.get("down_sources") or []))' || echo '')
    for src in TRAP SYSLOG POLL; do
      case " $ev " in *" $src "*) ok "リンク断を $src で検知" ;; *) ng "リンク断を $src で検知できていません (検知: ${ev:-なし})" ;; esac
    done
    bg=$(q 'bgpPeerState{job="cisco-snmp"}')
    case "$bg" in *6*) ng "BGP: リンク断の間も Established のまま ($bg)" ;; *) ok "BGP: リンク断で隣接が落ちたのを検知 (bgpPeerState = $bg)" ;; esac
    emu_cli cr1 "configure terminal"; emu_cli cr1 "interface GigabitEthernet0/0/0"; emu_cli cr1 "no shutdown"; emu_cli cr1 "end"
    log "CR1 Gi0/0/0 を戻しました"
    bg=-
    for _ in $(seq 1 12); do bg=$(q 'bgpPeerState{job="cisco-snmp"}'); [ "$bg" = "6 6" ] && break; sleep 10; done
    [ "$bg" = "6 6" ] && ok "BGP: 張り直して Established に戻った" || ng "BGP: 戻らない ($bg)"
    fl=$(q 'max(increase(bgpPeerFsmEstablishedTransitions{job="cisco-snmp"}[15m]))')
    log "    BGP の張り直し(15分): $fl 回(3 回以上で CiscoBgpPeerFlapping)"
    lk=$(curl -sfG "http://127.0.0.1:3101/loki/api/v1/query_range" --data-urlencode 'query={job="netlab-syslog"} |= "UPDOWN"' \
         --data-urlencode "start=$(( $(date +%s) - 300 ))000000000" | python3 -c 'import json,sys;print(sum(len(s["values"]) for s in json.load(sys.stdin)["data"]["result"]))' || echo 0)
    [ "$lk" -gt 0 ] && ok "syslog: Loki に UPDOWN が $lk 行" || ng "syslog: Loki に UPDOWN がありません"
    # 6) 能動監視: blackbox の4種類が取れているか → DNS を遅く・HTTP を 500 にして、値が変わるか
    for m in icmp dns_lab tls_expiry http_2xx; do
      v=$(q "min(probe_success{job=\"blackbox\",module=\"$m\"})")
      [ "$v" = "1" ] && ok "能動監視 $m: 成功" || ng "能動監視 $m: probe_success=$v"
    done
    d=$(q 'min((probe_ssl_earliest_cert_expiry{module="tls_expiry"} - time()) / 86400)')
    python3 -c "import sys; sys.exit(0 if 0 < float('$d' if '$d' != '-' else -1) < 30 else 1)" \
      && ok "証明書: 残り $(printf %.0f "$d") 日(30 日未満なので「注」)" || ng "証明書の残り日数: $d"
    v=$(q 'probe_success{module="tls_verify"}')
    [ "$v" = "0" ] && ok "証明書の検証: 自己署名なので失敗を検知" || ng "証明書の検証: probe_success=$v"
    echo '{"dns_slow": true, "http_error": true}' > lab/.probe_state.json
    log "DNS を遅く、HTTP を 500 にしました。ヴァルハラの次の取得を待ちます"; sleep 35
    v=$(q 'max(sum without (phase) (probe_dns_duration_seconds{module="dns_lab"}))')
    python3 -c "import sys; sys.exit(0 if float('$v' if '$v' != '-' else 0) > 1 else 1)" \
      && ok "DNS の遅延を検知: ${v} 秒" || ng "DNS の遅延: $v"
    v=$(q 'max(probe_http_status_code{probe_name="ポータル(トップ)"})')
    [ "$v" = "500" ] && ok "HTTP の異常を検知: $v" || ng "HTTP の状態コード: $v"
    rm -f lab/.probe_state.json
    log "DNS と HTTP を戻しました"
    log "結果: OK $pass / NG $fail"
    [ "$fail" -eq 0 ]
    ;;
  down)    docker compose down; [ -f lab/.probe_targets.pid ] && kill "$(cat lab/.probe_targets.pid)" 2>/dev/null; rm -f lab/.probe_targets.pid ;;
  destroy) docker compose down -v; rm -rf nirvana/data/*; [ -f lab/.probe_targets.pid ] && kill "$(cat lab/.probe_targets.pid)" 2>/dev/null; rm -f lab/.probe_targets.pid ;;
  *) echo "usage: $0 {up|status|check|down|destroy}"; exit 2 ;;
esac
