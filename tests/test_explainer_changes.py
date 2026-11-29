"""The three small changes suggested in docs/EXPLAINER.md, section 9.

Each change is made in a temporary copy of the sources, the UART tests are
run there, and the tests that the explainer names must be among the failures.
This keeps the explainer's predictions true when tests are added.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

CHANGES = {
    "weights": (
        "W_SETTING = 1\n",
        "W_SETTING = 3\n",
        {"test_scenario[flow_blocked]", "test_scenario[burst_blocked]"},
    ),
    "device": (
        'finished = busy == 1 and i["baud"] == 1\n',
        "finished = busy == 1\n",
        {"test_scenario[no_clock]", "test_scenario[disabled_no_clock]"},
    ),
    "bound": (
        "        bound=3,\n",
        "        bound=2,\n",
        {
            "test_scenario[burst_blocked]",
            "test_every_scenario_is_a_mismatch_and_not_a_contradiction",
        },
    ),
}


@pytest.mark.parametrize("name", sorted(CHANGES))
def test_suggested_change_fails_the_named_tests(name, tmp_path):
    old, new, named = CHANGES[name]
    for item in ("src", "tests", "pyproject.toml"):
        source = ROOT / item
        if source.is_dir():
            shutil.copytree(source, tmp_path / item, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy(source, tmp_path / item)
    target = tmp_path / "src" / "selfx" / "cases" / "uart.py"
    text = target.read_text(encoding="utf-8")
    assert text.count(old) == 1, "the line named in the explainer is no longer in uart.py"
    target.write_text(text.replace(old, new), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_uart.py"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    failed = set(re.findall(r"^FAILED tests/test_uart\.py::(\S+)", done.stdout, flags=re.M))
    assert done.returncode == 1, done.stdout[-500:]
    assert named <= failed, f"expected {sorted(named)} among the failures, got {sorted(failed)}"
    if name == "weights":
        assert failed == named  # only the choice changes, nothing else breaks
