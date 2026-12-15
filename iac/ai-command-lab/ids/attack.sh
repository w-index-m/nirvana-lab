#!/bin/sh
# 攻撃役(atk)の中で動かす、検知を試すための 5 種類の通信。
#   docker exec clab-idslab-atk sh /attack.sh
# 相手はこのラボの srv(10.0.70.10)だけです。外のネットワークには向けないでください。
SRV=${SRV:-10.0.70.10}
echo "1) ポートスキャン(nmap、1〜200 番)"
nmap -sS -Pn -n -T4 -p 1-200 "$SRV" | tail -1
echo "2) ping スイープ(10.0.70.1〜20)"
nmap -sn -PE -n 10.0.70.1-20 | tail -1
echo "3) SSH への接続を 7 回くり返す(総当たりのまね)"
for i in 1 2 3 4 5 6 7; do echo | nc -w1 "$SRV" 22 >/dev/null 2>&1; done
echo "4) URL に ../ を入れる(ディレクトリトラバーサルのまね)"
curl -s -m5 --path-as-is "http://$SRV/../../etc/passwd" >/dev/null
echo "5) URL に UNION SELECT を入れる(SQL インジェクションのまね)"
curl -s -m5 "http://$SRV/item?id=1%20UNION%20SELECT%20pw" >/dev/null
echo "ふつうの通信: $(curl -s -m5 "http://$SRV/")"
echo "検知の結果: tail ids/logs/fast.log"
