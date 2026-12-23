#!/usr/bin/env bash
# VyOS の ISO から containerlab 用のイメージを作る(WSL2 の Ubuntu で動かす想定)。
# 手順は containerlab の vyosnetworks_vyos のページ(2026-12-14 確認)をそのまま並べたもの:
#   ISO から live/filesystem.squashfs を取り出す → tar にする → 下の Dockerfile で docker build
# 使い方: ./build_vyos_image.sh <ISO のパス> [イメージ名(既定 vyos:1.5-stream)]
# containerlab で試されているのは VyOS 1.5 Q1 Stream 以降です。
set -euo pipefail

iso="${1:-}"
tag="${2:-vyos:1.5-stream}"
if [ -z "$iso" ] || [ ! -f "$iso" ]; then
  echo "ISO が見つかりません: '${iso}'" >&2
  echo "Stream 版は https://vyos.net/get/stream/ から無料で取れます(LTS は有料の契約が要ります)。" >&2
  exit 1
fi
for cmd in bsdtar sqfs2tar docker; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "$cmd がありません。先に入れてください:" >&2
    echo "  sudo apt-get update && sudo apt-get install -y squashfs-tools-ng libarchive-tools" >&2
    exit 1
  fi
done

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
echo "[1/3] ISO から filesystem.squashfs を取り出す"
bsdtar -xf "$iso" -C "$work" live/filesystem.squashfs
echo "[2/3] tar にする(数分かかります)"
sqfs2tar "$work/live/filesystem.squashfs" > "$work/rootfs.tar"
rm -f "$work/live/filesystem.squashfs"
cat > "$work/Dockerfile" <<'DOCKERFILE'
FROM scratch

ADD rootfs.tar /

RUN for service in\
    getty.target \
    auditd.service \
    ;do systemctl mask $service; done && \
    systemctl disable kea-dhcp-ddns-server.service

HEALTHCHECK --start-period=10s CMD systemctl is-system-running

CMD ["/sbin/init"]
DOCKERFILE
echo "[3/3] docker build -t $tag"
docker build -t "$tag" "$work"
echo "できました: $tag(make images で確かめられます)"
