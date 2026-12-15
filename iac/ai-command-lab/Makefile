# AI コマンド実行ラボ(containerlab)の操作をまとめたもの。
# 使い方: make help / make up / make up TOPO=iol-switch.clab.yml
# 設計メモ: docs/ai-driven-command-lab.md、使い方: このフォルダの README.md
#
# sudo を打つのは人だけです。AI(MCP サーバ)には sudo も Docker も渡しません。

TOPO ?= ailab.clab.yml

# IOL のイメージ名。自分で作ったイメージの名前に合わせて上書きします。
#   例: make up IOL_IMAGE=vrnetlab/cisco_iol:17.18.02 IOL_L2_IMAGE=vrnetlab/cisco_iol:L2-17.18.02
# トポロジ側も同じ既定値を持っているので、何も指定しなければこの名前を使います。
IOL_IMAGE    ?= vrnetlab/cisco_iol:17.16.01a
IOL_L2_IMAGE ?= vrnetlab/cisco_iol:L2-17.16.01a
# VyOS は ISO から自分で作るイメージ(make vyos-image)、SR Linux は無料で pull できるイメージ
VYOS_IMAGE   ?= vyos:1.5-stream
SRL_IMAGE    ?= ghcr.io/nokia/srlinux:25.3.1
# vIOS は CML の qcow2 から vrnetlab で作る VM のイメージ(README の「VM を混ぜる」)
VIOS_IMAGE   ?= vrnetlab/cisco_vios:159-3.M10

# sudo は環境変数を引き継がないので env で渡します(destroy でも同じ値が要ります)。
CLAB = sudo env IOL_IMAGE=$(IOL_IMAGE) IOL_L2_IMAGE=$(IOL_L2_IMAGE) VYOS_IMAGE=$(VYOS_IMAGE) SRL_IMAGE=$(SRL_IMAGE) VIOS_IMAGE=$(VIOS_IMAGE) containerlab

# make gnmi で読む SR Linux と、読むパス
GNMI_HOST ?= 172.30.35.11
GNMI_PATH ?= /network-instance[name=default]/protocols/bgp/neighbor[peer-address=*]/session-state
GNMIC     ?= $(shell command -v gnmic 2>/dev/null || echo docker run --rm --network host ghcr.io/openconfig/gnmic:latest)

# make netem で使う(例: make netem KIND=slow NODE=f1 IF=eth1 TOPO=frr-triangle.clab.yml)
KIND ?= slow
NODE ?= f1
IF   ?= eth1

# make uplink-bgp で使う(例: make uplink-bgp PEER=192.168.1.1 PEER_AS=65001)
PEER    ?=
PEER_AS ?=

.PHONY: help up reset down status save graph devices images check gnmi vyos-image netem netem-show netem-clear uplink-up uplink-down uplink-show uplink-bgp check-kvm

help:    ## このヘルプ
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/'

up:      ## 立てる(前回の保存した設定があれば使う)
	$(CLAB) deploy -t $(TOPO)
	mkdir -p .netlab
	$(CLAB) inspect -t $(TOPO) --format json > .netlab/inventory.json
	@python3 netlab_inventory.py --topology $(TOPO) --inventory .netlab/inventory.json

reset:   ## 全部消してから立て直す(保存した設定も作り直す)
	$(CLAB) deploy -t $(TOPO) --reconfigure
	mkdir -p .netlab
	$(CLAB) inspect -t $(TOPO) --format json > .netlab/inventory.json

down:    ## 片付ける(ラボのフォルダごと消す)
	$(CLAB) destroy -t $(TOPO) --cleanup
	rm -f .netlab/inventory.json

status:  ## 一覧と管理 IP
	$(CLAB) inspect -t $(TOPO)

save:    ## 機器の設定を保存(IOL は write memory が走る)
	$(CLAB) save -t $(TOPO)

graph:   ## 図をブラウザで見る(:50080)
	$(CLAB) graph -t $(TOPO)

devices: ## AI がつなぐ機器の一覧(.netlab/inventory.json を読む)
	@python3 netlab_inventory.py --topology $(TOPO) --inventory .netlab/inventory.json

images:  ## 手元にある IOL / FRR / VyOS / SR Linux / vIOS のイメージ
	@docker images --format '{{.Repository}}:{{.Tag}}\t{{.Size}}' | grep -E 'cisco_iol|cisco_vios|frrouting|vyos|srlinux' || echo "IOL / FRR / VyOS / SR Linux / vIOS のイメージがありません(README の「イメージを用意する」)"

check:   ## トポロジの書き方だけ確かめる(機器は立てない)
	@python3 netlab_inventory.py --topology $(TOPO) --check

gnmi:    ## SR Linux の BGP の状態を gNMI で読む(make up TOPO=srl-gnmi.clab.yml の後)
	$(GNMIC) -a $(GNMI_HOST):57400 --skip-verify -u admin -p 'NokiaSrl1!' -e json_ietf get --path '$(GNMI_PATH)'

vyos-image: ## VyOS の ISO からイメージを作る(例: make vyos-image ISO=~/vyos-1.5-stream-2025-Q1-generic-amd64.iso)
	@test -n "$(ISO)" || { echo "ISO=<VyOS の ISO のパス> を付けてください"; exit 1; }
	./build_vyos_image.sh "$(ISO)" "$(VYOS_IMAGE)"

netem:   ## リンクに遅延・ロスを入れる(例: make netem KIND=slow NODE=f1 IF=eth1。型は netem.sh の先頭)
	CLAB="$(CLAB)" ./netem.sh $(KIND) $(NODE) $(IF) $(TOPO)

netem-show: ## 今入っている遅延・ロス(全ノード)
	$(CLAB) tools netem show -t $(TOPO)

netem-clear: ## 遅延・ロスを外す(例: make netem-clear NODE=f1 IF=eth1)
	CLAB="$(CLAB)" ./netem.sh clear $(NODE) $(IF) $(TOPO)

uplink-up: ## WSL2 側で外の実機への道をつなぐ(uplink.clab.yml を起動したあと)
	./uplink.sh up

uplink-down: ## uplink-up で足したものを外す
	./uplink.sh down

uplink-show: ## 外とのつなぎの様子(経路・NAT・BGP)
	./uplink.sh show

uplink-bgp: ## edge から実機へ BGP を張る(例: make uplink-bgp PEER=192.168.1.1 PEER_AS=65001)
	@test -n "$(PEER)" -a -n "$(PEER_AS)" || { echo "PEER=<実機の IP> PEER_AS=<実機の AS> を付けてください"; exit 1; }
	./uplink.sh bgp $(PEER) $(PEER_AS)

check-kvm: ## VM(vIOS)を動かせるか確かめる(/dev/kvm・CPU 数・空きメモリ)
	@if [ -e /dev/kvm ]; then echo "OK  /dev/kvm があります: $$(ls -l /dev/kvm)"; else echo "NG  /dev/kvm がありません(README の「VM を混ぜる」の .wslconfig と BIOS の仮想化支援)"; fi
	@echo "    CPU: $$(nproc) 個"
	@awk '/MemAvailable/ {printf "    空きメモリ: %d MB(vIOS 1 台に約 512 MB + α)\n", $$2/1024}' /proc/meminfo
	@grep -qE 'vmx|svm' /proc/cpuinfo && echo "OK  CPU の仮想化支援(vmx/svm)が見えます" || echo "NG  CPU の仮想化支援(vmx/svm)が見えません"
