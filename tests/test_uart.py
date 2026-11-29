"""UART use case. Every expected value below was derived by hand.

Notation for the device state: (shift register busy, bytes in the FIFO).
IDLE (0,0), DONE (0,0, just finished), TX (1,0), TX_Q1 (1,1), TX_FULL (1,2),
HOLD_1 (0,1), HOLD_FULL (0,2).

The driver view for "write once, then idle" is: sending after step 0, done
after step 1, ready after step 2. The device agrees only if the character
starts in step 0 (needs the transmitter enabled and no flow-control hold) and
finishes in step 1 (needs the baud clock).
"""

from __future__ import annotations

from itertools import product

import pytest

from selfx import bruteforce, engine_s, explicit
from selfx.cases import uart
from selfx.spec import reweighted, without_assumptions

DEV = uart.device()
DRV = uart.driver_view()


def sym(op="idle", txen=1, baud=1, ctsen=0, cts=1):
    return DEV.inputs.sym(op=op, txen=txen, baud=baud, ctsen=ctsen, cts=cts)


# -- the device on its own ------------------------------------------------------------


def test_device_shape():
    assert len(DEV.states) == 7 and DEV.inputs.size() == 32
    assert DEV.reachable() == set(DEV.states)
    assert len(DRV.states) == 3 and DRV.inputs.size() == 2


def test_single_byte_by_hand():
    run = DEV.simulate([sym("write"), sym(), sym()])
    assert run.states == ("IDLE", "TX", "DONE", "IDLE")
    assert run.outputs == (("sending", "ok"), ("done", "ok"), ("ready", "ok"))


def test_back_to_back_writes_by_hand():
    # The second byte enters the FIFO in the step in which the first one
    # finishes, and starts in the same step.
    run = DEV.simulate([sym("write"), sym("write"), sym(), sym()])
    assert run.states == ("IDLE", "TX", "TX", "DONE", "IDLE")


def test_disabled_transmitter_fills_and_overruns_by_hand():
    off = dict(txen=0)
    run = DEV.simulate([sym("write", **off)] * 3 + [sym(**off)])
    assert run.states == ("IDLE", "HOLD_1", "HOLD_FULL", "HOLD_FULL", "HOLD_FULL")
    assert [o[1] for o in run.outputs] == ["disabled", "disabled", "overrun", "disabled"]
    assert {o[0] for o in run.outputs} == {"sending"}


def test_stopped_clock_fills_behind_the_shift_register_by_hand():
    noclk = dict(baud=0)
    run = DEV.simulate([sym("write", **noclk)] * 4 + [sym()] * 4)
    assert run.states == (
        "IDLE", "TX", "TX_Q1", "TX_FULL", "TX_FULL",  # the fourth write is lost
        "TX_Q1", "TX", "DONE", "IDLE",
    )  # fmt: skip
    assert [o[1] for o in run.outputs[:4]] == ["ok", "no_clock", "no_clock", "overrun"]


def test_cts_and_disable_do_not_cut_a_running_character_by_hand():
    # Flow control and the enable bit only hold back the start of a character.
    run = DEV.simulate([sym("write", ctsen=1, cts=1), sym(ctsen=1, cts=0)])
    assert run.states == ("IDLE", "TX", "DONE")
    run = DEV.simulate([sym("write"), sym(txen=0)])
    assert run.states == ("IDLE", "TX", "DONE")
    # A waiting byte starts as soon as CTS is asserted again.
    run = DEV.simulate([sym("write", ctsen=1, cts=0), sym(ctsen=1, cts=0), sym(ctsen=1, cts=1)])
    assert run.states == ("IDLE", "HOLD_1", "HOLD_1", "TX")
    assert [o[1] for o in run.outputs] == ["flow_blocked", "flow_blocked", "ok"]
    # With flow control switched off the CTS line does not matter.
    assert DEV.simulate([sym("write", ctsen=0, cts=0)]).states == ("IDLE", "TX")


def test_write_into_a_full_fifo_is_lost_even_if_a_slot_frees_in_the_same_step_by_hand():
    # Room is judged at the start of the step. Fill behind a stopped clock:
    # TX, TX_Q1, TX_FULL. Then write once more with the clock running. In that
    # step the character in the shift register finishes and the next one
    # starts, so a slot frees, but the FIFO was full at the start: the byte is
    # lost. Two bytes are left: TX_Q1, then TX, then DONE.
    noclk = dict(baud=0)
    run = DEV.simulate([sym("write", **noclk)] * 3 + [sym("write")] + [sym()] * 3)
    assert run.states == ("IDLE", "TX", "TX_Q1", "TX_FULL", "TX_Q1", "TX", "DONE", "IDLE")
    assert run.outputs[3] == ("sending", "overrun")


def test_driver_view_by_hand():
    w, i = ("write",), ("idle",)
    run = DRV.simulate([w, i, i, w, w, i])
    assert run.states == ("ready", "sending", "done", "ready", "sending", "sending", "done")


@pytest.mark.parametrize("ctsen,cts", [(0, 0), (0, 1), (1, 1)])
def test_driver_view_matches_the_device_under_nominal_conditions(ctsen, cts):
    # For every action sequence of up to seven steps the driver's view and the
    # observable device status are equal when nothing is wrong.
    for length in range(uart.NOMINAL_CHECK_STEPS + 1):
        for ops in product(("idle", "write"), repeat=length):
            device_run = DEV.simulate([sym(op, ctsen=ctsen, cts=cts) for op in ops])
            driver_run = DRV.simulate([(op,) for op in ops])
            assert [o[0] for o in device_run.outputs] == [o[0] for o in driver_run.outputs]


# -- scenarios -----------------------------------------------------------------------

# key: (device states of the real run up to the bound, details,
#       all minimal explanations, greedy result with reduced cores, cores)
EXPECTED = {
    "disabled": (
        ("IDLE", "HOLD_1", "HOLD_1"),
        ("disabled", "disabled"),
        [{"txen"}],
        ("txen",),
        (("txen",),),
    ),
    "no_clock": (
        ("IDLE", "TX", "TX"),
        ("ok", "no_clock"),
        [{"baud"}],
        ("baud",),
        (("baud",),),
    ),
    "flow_blocked": (
        ("IDLE", "HOLD_1", "HOLD_1"),
        ("flow_blocked", "flow_blocked"),
        [{"cts"}, {"ctsen"}],
        ("cts",),
        (("cts", "ctsen"),),
    ),
    "disabled_no_clock": (
        ("IDLE", "HOLD_1", "HOLD_1"),
        ("disabled", "disabled"),
        [{"baud", "txen"}],
        ("txen", "baud"),
        (("txen",), ("baud",)),
    ),
    "burst_blocked": (
        ("IDLE", "HOLD_1", "HOLD_FULL", "TX_Q1"),
        ("flow_blocked", "flow_blocked", "ok"),
        [{"ctsen"}, {"cts@0", "cts@1"}],
        ("cts@1", "cts@0"),
        (("cts@1", "ctsen"), ("cts@0", "ctsen")),
    ),
    "late_enable": (
        ("IDLE", "HOLD_1", "HOLD_FULL", "HOLD_FULL", "TX_Q1"),
        ("disabled", "disabled", "overrun", "ok"),
        [{"txen@0-2"}],
        ("txen@0-2",),
        (("txen@0-2",),),
    ),
}


def check_scenario(key: str, make=uart.instance, bound: int | None = None) -> None:
    scenario = uart.BY_KEY[key]
    inst = make(scenario)
    k = scenario.bound if bound is None else bound
    states, details, minimal, greedy, cores = EXPECTED[key]
    # What really happens: the run that satisfies everything except the target.
    real = explicit.layered(inst, k, without=["C.target"])
    assert real is not None
    assert real.states["E"] == states
    assert tuple(o[1] for o in real.outputs["E"]) == details
    assert real.outputs["A"][-1] == ("done",) and real.outputs["E"][-1][0] == "sending"
    # The mismatch first shows at the scenario's bound.
    for earlier in range(1, k):
        assert engine_s.explain(inst, earlier, core_mode="reduced").status == "consistent"
        assert explicit.consistent(inst, earlier)
    # All minimal explanations (solver-free brute force).
    truth = bruteforce.minimal_explanations(inst, k)
    assert not truth.hard_conflict
    assert set(truth.sets) == {frozenset(s) for s in minimal}
    # Greedy explanation with reduced cores.
    res = engine_s.explain(inst, k, core_mode="reduced")
    assert res.status == "explained"
    assert res.explanation == greedy
    assert res.cores == cores
    run = explicit.replay(inst, res.witness)
    assert explicit.violated(inst, run, without=res.explanation) == []
    # Greedy explanation with the solver's own cores: what holds for every core.
    res = engine_s.explain(inst, k, core_mode="solver")
    assert res.status == "explained"
    assert explicit.consistent(inst, k, res.explanation)
    assert any(frozenset(s) <= set(res.explanation) for s in minimal)


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_scenario(key):
    check_scenario(key)


def test_every_scenario_has_an_expectation():
    assert {s.key for s in uart.SCENARIOS} == set(EXPECTED)
    assert len(uart.SCENARIOS) >= 4


def test_nominal_scenario_needs_no_explanation():
    inst = uart.instance(uart.NOMINAL)
    for k in range(1, 6):
        assert engine_s.explain(inst, k).status == "consistent"
        assert explicit.consistent(inst, k)
    real = explicit.layered(inst, 3)
    assert real.states["E"] == ("IDLE", "TX", "DONE", "IDLE")
    assert real.states["A"] == ("ready", "sending", "done", "ready")


def test_every_scenario_is_a_mismatch_and_not_a_contradiction():
    # All assumptions except the target can hold together: something really
    # happens, and only the driver's expectation is not met.
    for scenario in uart.SCENARIOS:
        inst = uart.instance(scenario)
        assert explicit.layered(inst, scenario.bound, without=["C.target"]) is not None
        assert explicit.layered(inst, scenario.bound) is None


def test_a_core_over_hard_and_soft_assumptions_can_hold_more_soft_ones_by_hand():
    # Burst scenario. A conflict with all hard assumptions needs two soft
    # ones (ctsen with cts@0, or ctsen with cts@1). Without the hard
    # assumptions A.write0 and C.link the device need not see a write in step
    # 0, so the hold in step 0 alone no longer conflicts, and neither does the
    # hold in step 1 alone: the set below needs all three soft assumptions.
    # It is unsatisfiable and no element can be dropped (solver-free check).
    inst = uart.instance(uart.BY_KEY["burst_blocked"])
    names = [a.name for a in inst.assumptions]
    mixed = ["A.idle", "A.write1", "C.target", "cts@0", "cts@1", "ctsen"]

    def consistent(subset):
        return explicit.consistent(inst, 3, [n for n in names if n not in subset])

    assert not consistent(mixed)
    assert all(consistent([n for n in mixed if n != dropped]) for dropped in mixed)
    hard = [a.name for a in inst.hard]
    assert not consistent([*hard, "cts@0", "ctsen"]) and not consistent([*hard, "cts@1", "ctsen"])


def test_greedy_result_can_be_not_minimal_by_hand():
    # Burst scenario with other weights: cts@1 = 3, ctsen = 2, cts@0 = 1.
    # The reduced cores do not depend on weights: {cts@1, ctsen}, then
    # {cts@0, ctsen}. Round 1 picks cts@1 (3 > 2). Round 2 picks ctsen
    # (2 > 1). The result {cts@1, ctsen} restores consistency, but ctsen alone
    # would have been enough.
    inst = reweighted(
        uart.instance(uart.BY_KEY["burst_blocked"]), {"cts@1": 3, "ctsen": 2, "cts@0": 1}
    )
    res = engine_s.explain(inst, 3, core_mode="reduced")
    assert res.explanation == ("cts@1", "ctsen")
    assert res.cores == (("cts@1", "ctsen"), ("cts@0", "ctsen"))
    assert bruteforce.is_explanation(inst, 3, res.explanation)
    assert not bruteforce.is_minimal(inst, 3, res.explanation)
    assert bruteforce.is_minimal(inst, 3, {"ctsen"})


def test_solver_and_oracles_agree_on_every_subset_of_every_scenario():
    for scenario in (uart.NOMINAL, *uart.SCENARIOS):
        inst = uart.instance(scenario)
        soft = [a.name for a in inst.soft]
        for k in (scenario.bound - 1, scenario.bound, scenario.bound + 1):
            smt = engine_s.consistency_checker(inst, k)
            for mask in range(2 ** len(soft)):
                without = [n for bit, n in enumerate(soft) if mask >> bit & 1]
                assert smt(without) == explicit.consistent(inst, k, without)


def test_trace_enumeration_agrees_on_the_single_write_scenarios():
    # 64 joint symbols per step: bound 2 is small enough to try every sequence.
    for key in ("disabled", "no_clock", "flow_blocked", "disabled_no_clock"):
        inst = uart.instance(uart.BY_KEY[key])
        for without in ([], ["txen"], ["baud"], ["cts"], ["ctsen"], ["baud", "txen"]):
            by_enumeration = explicit.enumerate_traces(inst, 2, without) is not None
            assert by_enumeration == explicit.consistent(inst, 2, without)
            assert by_enumeration == engine_s.is_consistent(inst, 2, without)


def test_missing_assumption_and_wrong_bound_are_caught():
    with pytest.raises(AssertionError):
        check_scenario(
            "flow_blocked", make=lambda s: without_assumptions(uart.instance(s), ("ctsen",))
        )
    with pytest.raises(AssertionError):
        check_scenario("burst_blocked", bound=2)
