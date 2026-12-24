"""The licence check of tools/dependencies (T1030)."""

import importlib.util
import sys
from email.message import Message
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / "tools" / "dependencies" / "check_licences.py"
spec = importlib.util.spec_from_file_location("check_licences", PATH)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


@pytest.mark.parametrize("expression,build_only,good", [
    ("MIT", False, True), ("MIT AND ISC", False, True), ("(MIT OR SSPL-1.0)", False, True), ("MIT AND SSPL-1.0", False, False),
    ("BlueOak-1.0.0", True, True), ("BlueOak-1.0.0", False, False), ("GPL-2.0-only", False, False), ("", False, False),
])
def test_which_licences_pass(expression, build_only, good):
    assert check.allowed(expression, build_only) is good


def test_reads_words_and_expressions():
    old, new, none = Message(), Message(), Message()
    old["Classifier"] = "License :: OSI Approved :: MIT License"
    new["License-Expression"] = "BSD-3-Clause"
    none["License"] = "see the file"
    assert [check.licence_of(m) for m in (old, new, none)] == ["MIT", "BSD-3-Clause", ""]


def test_a_package_without_a_known_licence_fails(monkeypatch, capsys):
    monkeypatch.setattr(check, "npm_packages", lambda lock: [("strange", "1.0.0", "SSPL-1.0", False)])
    monkeypatch.setattr(sys, "argv", ["check"])
    assert check.main() == 1
    assert "strange 1.0.0: licence SSPL-1.0 needs a decision" in capsys.readouterr().out
