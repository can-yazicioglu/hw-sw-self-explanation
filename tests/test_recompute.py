"""The engine G part of the second-method script must reject tampered results.
Each case changes one value in a copy of results/engine_g.json or
results/scenarios.json and requires the error of the check that guards it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import recompute_from_logs as rc

RESULTS = Path(__file__).resolve().parent.parent / "results"
STORED = json.loads((RESULTS / "headline.json").read_text(encoding="utf-8"))["engine_g"]


def check(monkeypatch, tmp_path, change=None) -> list[str]:
    g = json.loads((RESULTS / "engine_g.json").read_text(encoding="utf-8"))
    scenarios = json.loads((RESULTS / "scenarios.json").read_text(encoding="utf-8"))
    if change is not None:
        change(g, scenarios)
    (tmp_path / "engine_g.json").write_text(json.dumps(g), encoding="utf-8")
    (tmp_path / "scenarios.json").write_text(json.dumps(scenarios), encoding="utf-8")
    monkeypatch.setattr(rc, "RESULTS", tmp_path)
    monkeypatch.setattr(rc, "errors", [])
    rc.check_engine_g(STORED)
    return rc.errors


def row(g, case="controller:example", reading="listing", k=1) -> dict:
    """The record of one horizon. For the example, k = 1 in the reading
    listing returns the path ((P0, H_nR))."""
    search = g[case]["search"]
    return search[reading]["horizons"][k - 1]


def no_runs(g, scenarios):
    row(g)["run_exists_engine_s"] = False
    row(g)["run_exists_walks"] = False


def box_i(g, scenarios):
    # One horizon of the reading fed of a UART record becomes box I (an
    # unknown answer). Engine G, the oracle, the box and the status still
    # agree, but the request for every horizon now holds in five scenarios.
    r = row(g, "uart:disabled", "fed")
    r["reason"], r["oracle"], r["box"] = "unknown", ["fail", "unknown"], "I"


# One change of the copy for each check, named by the label of that check.
CHANGES = {
    "engine G and oracle": lambda g, s: row(g)["oracle"].__setitem__(0, "fail"),
    "uart:disabled fed k=1: engine G and oracle": lambda g, s: row(
        g, "uart:disabled", "fed"
    ).__setitem__("oracle", ["ok", None]),
    "box of Fig. 1": lambda g, s: row(g).__setitem__("box", "J"),
    "the oracle's check of the path": lambda g, s: row(g).__setitem__(
        "path_problems", ["step 0: the transition is err"]
    ),
    "error-free runs, engine S and walks": lambda g, s: row(g).__setitem__(
        "run_exists_engine_s", False
    ),
    "a returned path but no error-free run": no_runs,
    "status": lambda g, s: g["controller:example"]["search"]["listing"].__setitem__(
        "longest_by_oracle", 0
    ),
    "path length": lambda g, s: row(g).__setitem__("path", []),
    "controller: belief from the logged trace": lambda g, s: g["controller:example"][
        "belief"
    ].__setitem__("S_eB", "H_spin"),
    "first mismatch, engine S and the solver-free checker": lambda g, s: g[
        "uart:disabled"
    ].__setitem__("engine_s_first_mismatch_bound", 3),
    "stop step, engine G and a plain replay": lambda g, s: g["uart:disabled"].__setitem__(
        "engine_g_stop_step", 3
    ),
    "earliest mismatch and the bound of the scenario report": lambda g, s: s[
        "uart:disabled"
    ].__setitem__("bound", 3),
    "explanation of engine S and the scenario report": lambda g, s: g[
        "uart:disabled"
    ].__setitem__("engine_s_explanation", ["baud"]),
    "engine G horizons are 1, 2, 3, ...": lambda g, s: g.__setitem__(
        "horizons", [2, 3, 4, 5, 6, 7]
    ),
    "engine G block counts": lambda g, s: g.__setitem__("steps", 9),
}
# Each case: the label of the check that must fail, and the change. Several
# cases may guard the same check.
CASES = {label: (label, change) for label, change in CHANGES.items()}
CASES["the count of requests for every horizon"] = ("engine G block counts", box_i)


def test_the_stored_results_pass(monkeypatch, tmp_path):
    assert check(monkeypatch, tmp_path) == []


@pytest.mark.parametrize("case", sorted(CASES))
def test_each_check_rejects_a_changed_value(monkeypatch, tmp_path, case):
    label, change = CASES[case]
    errors = check(monkeypatch, tmp_path, change)
    assert any(label in error for error in errors), errors
