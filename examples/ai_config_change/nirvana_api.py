"""ニルヴァーナ(nirvana-lab)の HTTP API を呼ぶための小さな部品。

標準ライブラリ(urllib)だけで書いてあるので、追加のインストールなしで動く。
- RESTCONF(/restconf/{device_id}/...)は実機と同じ HTTP Basic 認証
- ニルヴァーナ自身の API(/api/*)はログインで受け取るセッショントークン

注意: URL に device_id が入るのはニルヴァーナ独自の形(1プロセスで複数装置を
扱うため)。実機の RESTCONF は https://<装置IP>/restconf/data/... なので、
このスクリプトをそのまま実機に向けても動かない(安全側)。
"""

import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request

# 既定はローカルのニルヴァーナ。環境変数で変えられる。
BASE_URL = os.environ.get("NIRVANA_URL", "http://127.0.0.1:8000")
USER = os.environ.get("NETLAB_AUTH_USER", "admin")
PASSWORD = os.environ.get("NETLAB_AUTH_PASS", "admin")


def _request(method, path, body=None, headers=None):
    """HTTP を1回送り、(ステータス, JSON または None) を返す。"""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method,
                                 headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            raw = res.read()
            return res.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:   # 4xx/5xx も中身を見せたいので例外にしない
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw.decode(errors="replace")


# ── RESTCONF(ietf-interfaces) ─────────────────────────────────────────
def _restconf_headers():
    token = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
    return {"Authorization": f"Basic {token}",
            "Accept": "application/yang-data+json",
            "Content-Type": "application/yang-data+json"}


def _interface_path(device_id, ifname):
    # GigabitEthernet1/0/1 の「/」は %2F にする(実機の RESTCONF と同じ書き方)
    return (f"/restconf/{device_id}/data/ietf-interfaces:interfaces/"
            f"interface={urllib.parse.quote(ifname, safe='')}")


def restconf_get_interface(device_id, ifname):
    """インタフェース1つの今の設定を読む。"""
    status, body = _request("GET", _interface_path(device_id, ifname),
                            headers=_restconf_headers())
    if status != 200:
        raise SystemExit(f"RESTCONF GET が失敗しました: HTTP {status} {body}")
    return body["ietf-interfaces:interface"]


def restconf_get_all_interfaces(device_id):
    """全インタフェースの今の設定を読む。"""
    status, body = _request("GET", f"/restconf/{device_id}/data/ietf-interfaces:interfaces",
                            headers=_restconf_headers())
    if status != 200:
        raise SystemExit(f"RESTCONF GET が失敗しました: HTTP {status} {body}")
    return body["ietf-interfaces:interfaces"]["interface"]


def restconf_put_interface(device_id, ifname, changes):
    """変えたい項目だけを PUT する(成功は 204 No Content)。"""
    payload = {"ietf-interfaces:interface": {"name": ifname, **changes}}
    status, body = _request("PUT", _interface_path(device_id, ifname),
                            body=payload, headers=_restconf_headers())
    if status != 204:
        raise SystemExit(f"RESTCONF PUT が失敗しました: HTTP {status} {body}")


# ── ニルヴァーナ自身の API(CLI を送る) ────────────────────────────────
_token = None


def _api_headers():
    global _token
    if _token is None:
        status, body = _request("POST", "/api/login",
                                body={"username": USER, "password": PASSWORD},
                                headers={"Content-Type": "application/json"})
        # NETLAB_AUTH_DISABLE=1 で起動していればトークンは要らない
        _token = body.get("token", "") if status == 200 and isinstance(body, dict) else ""
    return {"Content-Type": "application/json", "X-Session-Token": _token}


def cli(device_id, command):
    """CLI を1行送って出力を返す(実機に SSH で打つのと同じ扱い)。"""
    status, body = _request("POST", "/api/cli",
                            body={"device_id": device_id, "command": command},
                            headers=_api_headers())
    if status != 200:
        raise SystemExit(f"/api/cli が失敗しました: HTTP {status} {body}")
    return body.get("output", "")
