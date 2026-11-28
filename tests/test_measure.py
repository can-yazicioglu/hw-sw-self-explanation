"""Phase 5: the precomputed table and the experiment functions."""

from __future__ import annotations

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
