#!/bin/bash
echo "ネットワークラボ エミュレーター 起動中..."
cd "$(dirname "$0")"

# 依存パッケージは「requirements.txt が変わった時」か「主要パッケージが import できない時」だけ入れる。
# 以前は起動のたびに pip install を走らせていて、入れる物が無くても数秒〜かかっていた。
# 強制的に入れ直したい時は FORCE_PIP_INSTALL=1 ./start.sh
STAMP=".deps-installed"
REQ_HASH="$(sha256sum requirements.txt 2>/dev/null | cut -d' ' -f1)"
need_install=0
if [ "${FORCE_PIP_INSTALL:-0}" = "1" ]; then
    need_install=1
elif [ ! -f "$STAMP" ] || [ "$(cat "$STAMP" 2>/dev/null)" != "$REQ_HASH" ]; then
    need_install=1
elif ! python -c "import fastapi, uvicorn" >/dev/null 2>&1; then
    need_install=1
fi

if [ "$need_install" = "1" ]; then
    echo "依存パッケージを確認・インストールしています..."
    if pip install -r requirements.txt -q 2>/dev/null; then
        echo "$REQ_HASH" > "$STAMP"
    fi
fi

python app.py
