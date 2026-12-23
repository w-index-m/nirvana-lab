#!/bin/sh
# リンクに遅延・ロス・帯域の制限を入れる(containerlab tools netem を、決まった型で打つだけ)
#
# 使い方: ./netem.sh <型> <ノード> <IF> [トポロジ]
#   例:   ./netem.sh slow f1 eth1 frr-triangle.clab.yml
#
# 型:
#   slow    遅い回線        片道 100ms 遅らせる
#   jitter  ゆれる回線      片道 50ms ± 30ms
#   lossy   ときどき落ちる  5% の通信を捨てる
#   narrow  細い回線        1 Mbit/s に絞る
#   cut     切れたのと同じ  100% 捨てる(線はつながったまま)
#   clear   もとに戻す
#
# 効くのはそのノードからその IF へ「出ていく」向きだけです(containerlab の netem と同じ)。
# 両方向に入れたいときは、線の反対側のノード・IF にも同じ型を入れます。
#
# NETEM_DRY=1 を付けると、打つコマンドを表示するだけで実行しません。
# CLAB でコマンドを替えられます(make netem は Makefile の CLAB を渡します)。
set -eu

usage() {
	sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
	exit 2
}

[ $# -ge 3 ] || usage
KIND=$1
NODE=$2
IFACE=$3
TOPO=${4:-frr-triangle.clab.yml}
CLAB=${CLAB:-sudo containerlab}

case "$KIND" in
	slow)   SUB=set;   ARGS="--delay 100ms" ;;
	jitter) SUB=set;   ARGS="--delay 50ms --jitter 30ms" ;;
	lossy)  SUB=set;   ARGS="--loss 5" ;;
	narrow) SUB=set;   ARGS="--rate 1000" ;;
	cut)    SUB=set;   ARGS="--loss 100" ;;
	clear)  SUB=reset; ARGS="" ;;
	*) echo "知らない型です: $KIND" >&2; usage ;;
esac

CMD="$CLAB tools netem $SUB -t $TOPO -n $NODE -i $IFACE${ARGS:+ $ARGS}"
if [ "${NETEM_DRY:-0}" = 1 ]; then
	echo "$CMD"
	exit 0
fi
echo "+ $CMD"
# shellcheck disable=SC2086  # CLAB と ARGS は空白で分けて渡したい
$CMD
