#!/usr/bin/env bash
# containerlab inspect の結果を、ニルバーナが読むノード一覧(.netlab/inventory.json)に書く。
# ラボを作り直して IP が変わったら、もう一度動かす。
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$here/.netlab"
sudo containerlab inspect -t "$here/vyos.clab.yml" --format json > "$here/.netlab/inventory.json"
echo "書きました: $here/.netlab/inventory.json"
python3 - "$here/.netlab/inventory.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
rows = d.get("containers") or [c for v in d.values() if isinstance(v, list) for c in v]
for c in rows:
    print(f"  {c.get('name')}  {c.get('kind')}  {c.get('ipv4_address')}  {c.get('state')}")
PY
