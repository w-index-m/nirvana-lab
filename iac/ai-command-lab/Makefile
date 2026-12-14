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

# sudo は環境変数を引き継がないので env で渡します(destroy でも同じ値が要ります)。
CLAB = sudo env IOL_IMAGE=$(IOL_IMAGE) IOL_L2_IMAGE=$(IOL_L2_IMAGE) containerlab

.PHONY: help up reset down status save graph devices images check

help:    ## このヘルプ
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/'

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

images:  ## 手元にある IOL / FRR のイメージ
	@docker images --format '{{.Repository}}:{{.Tag}}\t{{.Size}}' | grep -E 'cisco_iol|frrouting' || echo "IOL / FRR のイメージがありません(README の「IOL のイメージを作る」)"

check:   ## トポロジの書き方だけ確かめる(機器は立てない)
	@python3 netlab_inventory.py --topology $(TOPO) --check
