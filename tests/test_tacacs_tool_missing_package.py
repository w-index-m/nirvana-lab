"""tacacs_plus が無い環境でも、ツールが分かりやすい案内を出して終わる。"""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, 'tools', 'nexus_cmd_to_tacacs.py')


def _load_without_tacacs(monkeypatch):
    monkeypatch.setitem(sys.modules, 'tacacs_plus', None)
    monkeypatch.setitem(sys.modules, 'tacacs_plus.client', None)
    monkeypatch.setitem(sys.modules, 'tacacs_plus.flags', None)
    spec = importlib.util.spec_from_file_location('nexus_cmd_to_tacacs_nopkg', TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_missing_tacacs_plus_prints_install_hint(monkeypatch, capsys):
    mod = _load_without_tacacs(monkeypatch)
    monkeypatch.setattr(sys, 'argv', ['nexus_cmd_to_tacacs.py', '--device', 'nexus', '--command', 'show version'])
    assert mod.main() == 2
    assert 'pip install tacacs_plus' in capsys.readouterr().err


def test_docstring_names_the_package():
    with open(TOOL, encoding='utf-8') as f:
        assert 'pip install tacacs_plus' in f.read()
