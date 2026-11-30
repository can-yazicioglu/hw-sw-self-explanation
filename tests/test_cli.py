"""The command line entry point prints what the scenario tests assert."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from selfx.__main__ import main

# The meaning of the boxes that occur, in the words of tests/test_engine_g.py.
LEGEND = (
    "  The boxes of Fig. 1 of [1]:\n"
    "    H: explain the alternative: input i leads to err, propose path pi\n"
    "    J: send b an explanation request: no known error-free path\n"
)


def test_list(capsys):
    main(["--list"])
    out = capsys.readouterr().out
    assert "uart:flow_blocked (bound 2)" in out and "windpark:high_wind (bound 7)" in out
    assert out.strip().splitlines()[-1] == "controller:example (engine G only)"
    assert len(out.strip().splitlines()) == 9


def test_show_flow_blocked(capsys):
    main(["uart:flow_blocked"])
    out = capsys.readouterr().out
    assert "IDLE -> HOLD_1 -> HOLD_1" in out
    assert "ready -> sending -> done" in out
    assert "  {cts}\n  {ctsen}\n" in out
    assert "core mode reduced    -> {cts} (minimal" in out
    assert "  CTS is deasserted.\n" in out
    # Engine G on the driver's side, as derived in tests/test_uart_driver.py.
    assert "driver states: IDLE -> BUSY -> WAIT\n" in out
    assert "  device states: IDLE -> HOLD_1 -> HOLD_1\n" in out
    assert "Step 2: in ('WAIT', 'done') the driver does not handle ('nothing', 'sending')." in out
    assert "reading listing k=1: H ('nothing', 'done'), k=2: J," in out
    assert "reading fed     k=1: J, k=2: J, k=3: J, k=4: J, k=5: J, k=6: J\n" in out
    assert LEGEND in out


def test_show_the_example_of_the_paper(capsys):
    main(["controller:example"])
    out = capsys.readouterr().out
    # As derived in tests/test_turbine_controller.py.
    trace = (
        "(P0, H_nR)/S_eB  (P1, H_nR)/S_dB  (P1, H_spin)/S_w  (P1, H_power)/S_r  (P1, H_brake)/err"
    )
    assert trace in out
    assert "software states: S0 -> S0 -> S1 -> S1 -> S2 -> S2" in out
    assert "hardware states: H0 -> H0 -> H0 -> H2 -> H3 -> H0" in out
    assert "state ('S2', 'Hhat0'), requested input ('P1', 'H_brake')" in out
    assert "S_eB/H_nR  S_dB/H_spin  S_w/H_power  S_r/H_brake  err/none" in out
    listing = "".join(f"    k={k}: box J\n" for k in range(2, 7))
    assert "  reading listing:\n    k=1: box H (P0, H_nR)\n" + listing in out
    fed = (
        "  reading fed:\n"
        "    k=1: box H (P0, H_brake)\n"
        "    k=2: box H (P0, H_brake) (P1, H_nR)\n"
        "    k=3: box H (P0, H_brake) (P1, H_nR) (P1, H_spin)\n"
    )
    assert fed + "".join(f"    k={k}: box J\n" for k in range(4, 7)) in out
    assert LEGEND in out


def test_nominal_driver_is_shown_without_a_stop(capsys):
    from selfx.__main__ import show_driver
    from selfx.cases import uart

    show_driver(uart.NOMINAL)
    out = capsys.readouterr().out
    assert "The driver takes every transition in 8 steps. Nothing to explain." in out


def test_every_scenario_can_be_shown(capsys):
    from selfx.experiments import scenario_instances

    for key, _, bound in scenario_instances():
        main([key])
        out = capsys.readouterr().out
        assert f"Scenario {key}, bound k = {bound}" in out
        assert "What happens" in out and "core mode reduced" in out
        assert ("Engine G after [1], the driver's side" in out) == key.startswith("uart:")


def test_a_contradictory_instance_is_reported_not_crashed(capsys, monkeypatch):
    # Found in review: the variant whose soft assumptions contradict each
    # other crashed the command line.
    import selfx.__main__ as cli
    from selfx.cases import windpark

    monkeypatch.setattr(
        cli, "scenario_instances", lambda: [("variant", windpark.instance(battery="low"), 7)]
    )
    main(["variant"])
    assert "No run satisfies all assumptions except the target" in capsys.readouterr().out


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
