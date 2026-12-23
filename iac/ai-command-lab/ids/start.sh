#!/bin/sh
# containerlab は起動のあとで eth1・eth2 をつなぐので、両方そろうまで待つ
for i in $(seq 1 120); do
  [ -e /sys/class/net/eth1 ] && [ -e /sys/class/net/eth2 ] && break
  sleep 1
done
ip link set eth1 up
ip link set eth2 up
# 橋の両側の MTU はそろえる(Suricata の文書: IPS では両方の MTU が同じであること)
ip link set eth1 mtu 1500
ip link set eth2 mtu 1500
exec /docker-entrypoint.sh -c /etc/suricata/lab/suricata.yaml --af-packet
