#!/bin/sh
# ラボ(uplink.clab.yml)と、WSL2 の外にある実機をつなぐ
#
# 使い方: ./uplink.sh <やること> [引数]
#   up                  WSL2 側で道をつなぐ(clab-uplink に IP、転送、NAT、ファイアウォールの許可)
#   down                up で足したものを外す
#   show                今の様子(WSL2 の経路・NAT、edge の BGP)
#   bgp <実機の IP> <実機の AS>
#                       edge(AS 65098)から実機へ BGP を張る(実機側の設定は README)
#
# up は WSL2(containerlab を動かしている Linux)の上で打ちます。
# 実機から見ると、ラボからの通信は Windows の IP から来たように見えます(NAT)。
#
# UPLINK_DRY=1 を付けると、打つコマンドを表示するだけで実行しません。
# 替えられるもの: HOST_IF(既定 clab-uplink)、WAN_IF(既定は WSL2 の既定経路の口)、
#   EDGE(既定 clab-uplinklab-edge)、SUDO(既定 sudo)
set -eu

usage() {
	sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'
	exit 2
}

[ $# -ge 1 ] || usage
ACT=$1
HOST_IF=${HOST_IF:-clab-uplink}
EDGE=${EDGE:-clab-uplinklab-edge}
SUDO=${SUDO-sudo}
HOST_IP=10.0.99.1/30
EDGE_IP=10.0.99.2
LAB_NETS="10.0.98.0/24 10.0.99.0/30"
LAB_AS=65098
TAG=ailab-uplink

run() {
	if [ "${UPLINK_DRY:-}" = 1 ]; then
		echo "$*"
	else
		# shellcheck disable=SC2086
		$SUDO "$@"
	fi
}

wan_if() {
	if [ -n "${WAN_IF:-}" ]; then
		echo "$WAN_IF"
	elif [ "${UPLINK_DRY:-}" = 1 ]; then
		echo eth0
	else
		ip route show default | awk '{for (i = 1; i < NF; i++) if ($i == "dev") {print $(i + 1); exit}}'
	fi
}

# Docker が動いていると FORWARD の既定が DROP になるので、Docker が用意する DOCKER-USER に許可を足す
fwd_chain() {
	if [ "${UPLINK_DRY:-}" = 1 ] || $SUDO iptables -n -L DOCKER-USER >/dev/null 2>&1; then
		echo DOCKER-USER
	else
		echo FORWARD
	fi
}

# 同じ規則が無いときだけ足す(-C で確かめてから -I/-A)
add_rule() {
	table=$1; shift
	if [ "${UPLINK_DRY:-}" = 1 ]; then
		echo "iptables -t $table $*" | sed 's/ -C / -I /'
		return
	fi
	if ! $SUDO iptables -t "$table" "$@" 2>/dev/null; then
		ins=$(echo "$*" | sed 's/^-C /-I /')
		# shellcheck disable=SC2086
		$SUDO iptables -t "$table" $ins
	fi
}

del_rule() {
	table=$1; shift
	if [ "${UPLINK_DRY:-}" = 1 ]; then
		echo "iptables -t $table $*" | sed 's/ -C / -D /'
		return
	fi
	ins=$(echo "$*" | sed 's/^-C /-D /')
	# shellcheck disable=SC2086
	while $SUDO iptables -t "$table" "$@" 2>/dev/null; do $SUDO iptables -t "$table" $ins; done
}

rules() {
	f=$1
	wan=$(wan_if)
	chain=$(fwd_chain)
	for net in $LAB_NETS; do
		$f nat -C POSTROUTING -s "$net" -o "$wan" -m comment --comment "$TAG" -j MASQUERADE
	done
	$f filter -C "$chain" -i "$HOST_IF" -m comment --comment "$TAG" -j ACCEPT
	$f filter -C "$chain" -o "$HOST_IF" -m comment --comment "$TAG" -j ACCEPT
}

case "$ACT" in
	up)
		if [ "${UPLINK_DRY:-}" != 1 ] && ! ip link show "$HOST_IF" >/dev/null 2>&1; then
			echo "$HOST_IF がありません。先に make up TOPO=uplink.clab.yml でラボを立ててください" >&2
			exit 1
		fi
		run ip addr replace "$HOST_IP" dev "$HOST_IF"
		run ip link set "$HOST_IF" up
		run sysctl -qw net.ipv4.ip_forward=1
		run ip route replace 10.0.98.0/24 via "$EDGE_IP" dev "$HOST_IF"
		rules add_rule
		echo "つなぎました: ラボ(10.0.98.0/24)→ $HOST_IF → $(wan_if) → 外"
		;;
	down)
		rules del_rule
		run ip route del 10.0.98.0/24 via "$EDGE_IP" dev "$HOST_IF" 2>/dev/null || true
		echo "外しました(ラボそのものは make down で消します)"
		;;
	show)
		echo "--- WSL2 の経路"
		ip route show 10.0.98.0/24 2>/dev/null || true
		echo "--- WSL2 の NAT・許可(コメント $TAG)"
		$SUDO iptables-save 2>/dev/null | grep -- "$TAG" || echo "(ありません)"
		echo "--- edge の BGP"
		docker exec "$EDGE" vtysh -c "show bgp summary" 2>/dev/null || echo "(edge が動いていません)"
		;;
	bgp)
		[ $# -ge 3 ] || usage
		PEER=$2
		PEER_AS=$3
		case "$PEER_AS" in
			''|*[!0-9]*) echo "AS は数字で指定してください: $PEER_AS" >&2; exit 2 ;;
		esac
		# 実機へは既定経路で届くので、既定経路で次ホップを解決してよいことにする
		set -- vtysh -c "configure terminal" \
			-c "ip nht resolve-via-default" \
			-c "router bgp $LAB_AS" \
			-c "bgp router-id $EDGE_IP" \
			-c "no bgp ebgp-requires-policy" \
			-c "neighbor $PEER remote-as $PEER_AS" \
			-c "neighbor $PEER ebgp-multihop 8" \
			-c "address-family ipv4 unicast" \
			-c "network 10.0.98.0/24" \
			-c "end" -c "write memory"
		if [ "${UPLINK_DRY:-}" = 1 ]; then
			echo "docker exec $EDGE $*"
		else
			docker exec "$EDGE" "$@"
			docker exec "$EDGE" vtysh -c "show bgp summary"
		fi
		;;
	*)
		usage
		;;
esac
