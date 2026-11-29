"""Phase 5: the precomputed table and the experiment functions."""

from __future__ import annotations

import pytest

from selfx import bruteforce, engine_s, experiments
from selfx.cases import uart


def expected_explanation(situation: dict) -> list[str]:
    """Hand rule for constant conditions, derived on paper.

    The device status equals the driver's expectation exactly if every
    character can start (transmitter enabled, and CTS asserted if flow control
    is on) and finish (baud clock). Each of the three obstacles must be
    removed. For the flow-control obstacle there are two ways (the CTS line or
    the flow-control setting) and the greedy step takes the CTS line because
    it has the higher weight.
    """
    chosen = []
    if situation["baud"] == 0:
        chosen.append("baud")
    if situation["ctsen"] == 1 and situation["cts"] == 0:
        chosen.append("cts")
    if situation["txen"] == 0:
        chosen.append("txen")
    return chosen


def test_precomputed_table_matches_the_hand_rule():
    table = experiments.precomputed_table()
    situations = experiments.uart_situations()
    assert len(situations) == table["situations"] == 32
    for situation in situations:
        key = experiments.situation_key(situation)
        want = expected_explanation(situation)
        assert table["details"][key]["explanation"] == want
        assert table["explanations"][table["entries"][key]] == want
        assert table["details"][key]["status"] == ("explained" if want else "consistent")
        assert table["details"][key]["is_minimal"]
    # Three independent obstacles: 2^3 distinct explanations, the empty one included.
    assert len(table["explanations"]) == 8 and table["explanations"][0] == []
    assert table["index_bits"] == 3 and table["subset_bits"] == 4
    # Consistent situations by hand: txen = 1, baud = 1 and not (ctsen = 1 and cts = 0),
    # that is 3 of 16 condition patterns, for one and for two writes.
    assert sum(1 for d in table["details"].values() if d["status"] == "consistent") == 6


def test_table_entries_restore_consistency():
    table = experiments.precomputed_table()
    for situation in experiments.uart_situations():
        inst, k = experiments.situation_instance(situation)
        entry = table["details"][experiments.situation_key(situation)]
        assert bruteforce.is_explanation(inst, k, entry["explanation"])


def test_scenario_report_two_methods_agree():
    report = experiments.scenario_report()
    assert len(report) == 2 + len(uart.SCENARIOS)
    for key, sc in report.items():
        assert sc["minimal_explanations"] == sc["minimal_explanations_smt"], key
        assert sc["subset_bits"] == len(sc["soft_assumptions"])
        for mode in engine_s.CORE_MODES:
            assert sc["greedy"][mode]["status"] == "explained"
        # The reduced-core results are the hand-derived ones of the scenario tests.
        assert sc["greedy"]["reduced"]["is_minimal"]
    # "Smallest", by hand: in the burst scenario the greedy result with a
    # reduced core has two assumptions and {ctsen} has one. In the
    # flow-control scenario both minimal explanations have one.
    assert not report["uart:burst_blocked"]["greedy"]["reduced"]["is_smallest"]
    assert report["uart:flow_blocked"]["greedy"]["reduced"]["is_smallest"]
    assert report["windpark:high_wind"]["greedy"]["reduced"]["is_smallest"]


def test_weight_sweep_is_deterministic_and_summarised_consistently():
    first = experiments.weight_sweep(runs=6, seed=7)
    second = experiments.weight_sweep(runs=6, seed=7)
    assert first == second
    assert experiments.weight_sweep(runs=6, seed=8) != first
    summary = experiments.summarise_sweep(first)
    for cell in summary.values():
        for mode in engine_s.CORE_MODES:
            assert cell[mode]["runs"] == 6
            assert 0 <= cell[mode]["smallest"] <= cell[mode]["minimal"] <= 6
    # Weights never change which explanations are minimal, and in reduced
    # mode the result always restores consistency.
    truth = {r["scenario"]: r["minimal_explanations"] for r in first if "soft" in r}
    by_key = {key: (inst, k) for key, inst, k in experiments.scenario_instances()}
    for rec in first:
        if rec.get("mode") == "reduced":
            inst, k = by_key[rec["scenario"]]
            assert bruteforce.is_explanation(inst, k, rec["explanation"])
            assert any(set(m) <= set(rec["explanation"]) for m in truth[rec["scenario"]])


def test_base_encoding_must_match():
    import pytest

    inst_a = uart.instance(uart.BY_KEY["disabled"])
    inst_b = uart.instance(uart.BY_KEY["no_clock"])
    base = engine_s.Encoding(inst_a, 2)
    assert engine_s.explain(inst_a, 2, "reduced", base=base).explanation == ("txen",)
    with pytest.raises(ValueError):
        engine_s.explain(inst_b, 2, "reduced", base=base)
    with pytest.raises(ValueError):
        engine_s.explain(inst_a, 3, "reduced", base=base)


def test_engine_g_report_matches_the_hand_derivations():
    # The stored comparison must say what tests/test_turbine_controller.py and
    # tests/test_uart_driver.py derive by hand.
    from tests import test_turbine_controller as t1
    from tests import test_uart_driver as t2

    report = experiments.engine_g_report()
    assert report["horizons"] == list(t1.HORIZONS) == list(t2.HORIZONS)
    example = report["controller:example"]
    assert [[list(i), o] for i, o in t1.TRACE] == example["trace"]
    assert example["belief"] == {c[0]: a[0] for c, a in t1.FIG_4.items()}
    for reading, paths in t1.EXPECTED_PATHS.items():
        rows = example["search"][reading]["horizons"]
        assert [tuple(map(tuple, r["path"])) for r in rows if r["status"] == "ok"] == [
            paths[k] for k in sorted(paths)
        ]
        assert all(r["run_exists_engine_s"] for r in rows)
    for scenario in uart.SCENARIOS:
        rec = report[f"uart:{scenario.key}"]
        stop = t2.EXPECTED[scenario.key][0]
        assert rec["engine_g_stop_step"] == rec["engine_s_first_mismatch_bound"] == stop
        assert (rec["engine_g_state"], rec["engine_g_input"]) == (
            list(t2.ERR_STATE),
            list(t2.ERR_INPUT),
        )
        for reading, paths in t2.EXPECTED_PATHS.items():
            rows = rec["search"][reading]["horizons"]
            assert [r["k"] for r in rows if r["box"] == "H"] == sorted(paths)
            assert all(r["box"] == "J" for r in rows if r["k"] not in paths)
            assert all(r["run_exists_engine_s"] == (reading == "listing") for r in rows)
    nominal = report["uart:nominal"]
    assert nominal["engine_g_stop_step"] is None
    assert nominal["engine_s_first_mismatch_bound"] is None
    assert "search" not in nominal


def test_second_method_for_the_stop_step_does_not_use_engine_g(monkeypatch):
    # The replay must give the hand-derived stop steps with engine G switched off.
    from selfx import engine_g
    from tests import test_uart_driver as t2

    def switched_off(*args, **kwargs):
        raise AssertionError("the second method called engine G")

    for name in ("run", "decide", "search", "Component"):
        monkeypatch.setattr(engine_g, name, switched_off)
    for scenario in uart.SCENARIOS:
        stop = experiments._driver_stop_by_replay(scenario, experiments.G_STEPS)
        assert stop == t2.EXPECTED[scenario.key][0]
    assert experiments._driver_stop_by_replay(uart.NOMINAL, experiments.G_STEPS) is None


def test_the_report_refuses_a_stop_that_depends_on_the_reading_or_the_horizon(monkeypatch):
    # The report stores one stop per scenario, so the stop must be the same for
    # both readings and every horizon. A fake run stops at the step k.
    from types import SimpleNamespace

    from selfx import explicit
    from selfx.cases import uart_driver

    class Fake:
        status = "consistent"
        explanation = ()

    monkeypatch.setattr(engine_s, "explain", lambda inst, k, core_mode: Fake())
    monkeypatch.setattr(engine_s, "is_consistent", lambda inst, k: True)
    monkeypatch.setattr(explicit, "consistent", lambda inst, k, without=(): True)

    def run_scenario(scenario, steps, k, reading):
        last = SimpleNamespace(state=("WAIT", "done"), input=("nothing", "sending"))
        return SimpleNamespace(stopped_at=k, steps=[last]), None

    monkeypatch.setattr(uart_driver, "run_scenario", run_scenario)
    with pytest.raises(RuntimeError, match="depends on the reading or the horizon"):
        experiments.engine_g_report()


def test_the_report_stores_what_each_second_method_returns(monkeypatch):
    # Each second method is replaced by a marker, and the report must carry the
    # marker in the field of that method. A report that wrote the value of the
    # first method twice would pass every comparison of values.
    from selfx import explicit, reach

    class Fake:
        def __init__(self, k):
            self.status = "consistent" if k < 3 else "explained"
            self.explanation = ("from engine S",)

    # Engine S is replaced as well, so that the fields of the first method can
    # be told apart from those of the second.
    monkeypatch.setattr(engine_s, "explain", lambda inst, k, core_mode: Fake(k))
    monkeypatch.setattr(engine_s, "is_consistent", lambda inst, k: "engine S")
    monkeypatch.setattr(experiments, "_driver_stop_by_replay", lambda scenario, steps: "replay")
    monkeypatch.setattr(explicit, "consistent", lambda inst, k, without=(): False)
    monkeypatch.setattr(reach, "expected", lambda *args: ("oracle", None))
    monkeypatch.setattr(reach, "walk_exists", lambda *args: "walks")
    monkeypatch.setattr(reach, "longest", lambda *args: "longest")
    monkeypatch.setattr(reach, "check_path", lambda *args: ["checked"])
    report = experiments.engine_g_report()
    cells = [report["controller:example"]["search"]]
    for scenario in (*uart.SCENARIOS, uart.NOMINAL):
        rec = report[f"uart:{scenario.key}"]
        assert rec["engine_g_stop_step_by_replay"] == "replay"
        assert rec["engine_s_first_mismatch_bound_by_checker"] == 1  # the checker says: bound 1
        assert rec["engine_s_first_mismatch_bound"] == 3  # the fake engine S says: bound 3
        assert rec["engine_s_explanation"] == ["from engine S"]
        if "search" in rec:
            cells.append(rec["search"])
    for cell in cells:
        for reading in cell.values():
            assert reading["longest_by_oracle"] == "longest"
            for row in reading["horizons"]:
                assert row["oracle"] == ["oracle", None]
                assert row["run_exists_walks"] == "walks"
                assert row["run_exists_engine_s"] == "engine S"
                assert row["path_problems"] == (["checked"] if row["status"] == "ok" else [])
