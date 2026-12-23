"""tools/mini-eve-ng(ブラウザだけで動くミニ EVE-NG)のエンジン試験を node で回す。

node が無い環境ではスキップする。
"""
import shutil
import subprocess
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parent.parent / "tools" / "mini-eve-ng"


@pytest.mark.skipif(shutil.which("node") is None, reason="node が無い")
def test_mini_eve_ng_engine():
    r = subprocess.run(["node", "test.js"], cwd=DIR, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "ALL PASS" in r.stdout


@pytest.mark.skipif(shutil.which("node") is None, reason="node が無い")
def test_mini_eve_ng_built_page_is_current():
    """index.html が index.src.html と engine.js から作り直したものと一致するか。"""
    src = (DIR / "index.src.html").read_text(encoding="utf-8")
    eng = (DIR / "engine.js").read_text(encoding="utf-8")
    built = (DIR / "index.html").read_text(encoding="utf-8")
    assert built == src.replace("/*ENGINE*/", eng, 1)
