"""The command line entry point prints what the scenario tests assert."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from selfx.__main__ import main


def test_list(capsys):
    main(["--list"])
    out = capsys.readouterr().out
    assert "uart:flow_blocked (bound 2)" in out and "windpark:high_wind (bound 7)" in out
    assert len(out.strip().splitlines()) == 9


def test_show_flow_blocked(capsys):
    main(["uart:flow_blocked"])
    out = capsys.readouterr().out
    assert "IDLE -> HOLD_1 -> HOLD_1" in out
    assert "ready -> sending -> done" in out
    assert "  {cts}\n  {ctsen}\n" in out
    assert "core mode reduced    -> {cts} (minimal" in out
    assert out.rstrip().endswith("CTS is deasserted.")


def test_unknown_scenario_and_usage():
    with pytest.raises(SystemExit):
        main(["uart:nope"])
    with pytest.raises(SystemExit):
        main([])


def test_documented_make_target_runs_the_module():
    # `make explain S=...` runs exactly this: the module with src on the path.
    root = Path(__file__).resolve().parent.parent
    makefile = (root / "Makefile").read_text(encoding="utf-8")
    assert "explain:\n\tPYTHONPATH=src $(PY) -m selfx $(S)" in makefile
    env = {**os.environ, "PYTHONPATH": "src"}
    done = subprocess.run(
        [sys.executable, "-m", "selfx", "uart:disabled"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "IDLE -> HOLD_1 -> HOLD_1" in done.stdout and "  {txen}\n" in done.stdout
