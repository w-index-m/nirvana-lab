"""
ログイン後のトークン署名に使う秘密の文字列の回帰テスト。

以前は NETLAB_SECRET が未設定だとソースに書かれた固定値
"netlab-default-secret-change-me" で署名していたため、ソースを読めば
誰でも有効なトークンを作れた。いまは環境変数・パスワードからの導出・
起動時に作るランダムなファイルのどれかを使い、固定値では通らない。
"""

import hashlib
import hmac
import os
import sys
import time

os.environ.setdefault('NETLAB_AUTH_DISABLE', '1')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import app as app_module  # noqa: E402


def _token_signed_with(secret: bytes) -> str:
    payload = f"{int(time.time()) + 3600}.deadbeef"
    sig = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def test_old_public_default_secret_is_not_accepted():
    forged = _token_signed_with(b"netlab-default-secret-change-me")
    assert not app_module._valid_token(forged)


def test_issued_token_is_valid():
    assert app_module._valid_token(app_module._new_token())


def test_env_secret_wins(monkeypatch):
    monkeypatch.setenv("NETLAB_SECRET", "from-env")
    secret, source = app_module._resolve_token_secret()
    assert (secret, source) == (b"from-env", "env")


def test_secret_derived_from_custom_password(monkeypatch):
    monkeypatch.delenv("NETLAB_SECRET", raising=False)
    monkeypatch.setenv("NETLAB_AUTH_PASS", "x")
    monkeypatch.setattr(app_module, "_AUTH_PASS", "Str0ngPass")
    secret_a, source = app_module._resolve_token_secret()
    assert source == "derived"
    monkeypatch.setattr(app_module, "_AUTH_PASS", "OtherPass")
    secret_b, _ = app_module._resolve_token_secret()
    assert secret_a != secret_b


def test_secret_file_is_created_and_reused(monkeypatch, tmp_path):
    monkeypatch.delenv("NETLAB_SECRET", raising=False)
    monkeypatch.delenv("NETLAB_AUTH_PASS", raising=False)
    path = tmp_path / ".netlab_secret"
    monkeypatch.setattr(app_module, "_SECRET_FILE", str(path))
    first, source = app_module._resolve_token_secret()
    assert source == "file" and path.exists()
    second, _ = app_module._resolve_token_secret()
    assert first == second
    assert first != b"netlab-default-secret-change-me"
