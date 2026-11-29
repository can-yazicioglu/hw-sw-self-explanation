"""Wind park reconstruction: expected results derived by hand.

Hand derivation for the scenario of [3], Sec. VII-A (wind above the
threshold, park commands normal operation):

* With all assumptions, E.1 makes the wind high at every step and E.3 then
  forces the turbine into BLADE_ADJUSTMENT at every step. Its outward state
  is "reduced", the park view says "normal": inconsistent.
* Without E.1 the wind may be below the threshold, E.3 has no effect, and the
  start-up chain SHUTDOWN, YAW_ALIGNMENT, ACCELERATION, SYNC_CONNECT,
  POWER_RAMP_UP, NORMAL_OPERATION needs five transitions. Consistent for k >= 5.
* Without E.3 the wind stays high but nothing forces blade adjustment.
  Consistent for k >= 5.
* E.2 and E.4 play no part (the battery is fine).

So the minimal explanations are {E.1} and {E.3}. Every unsatisfiable core
contains both. With weight 2 for facts and 1 for rules the candidates with
the highest weight are E.1 and possibly E.2, the tie goes to the smaller
name, so the greedy step picks E.1 in every core mode. For k < 5 normal
operation cannot be reached at all: the hard assumptions conflict.
"""

from __future__ import annotations

import pytest

from selfx import bruteforce, engine_s, explicit
from selfx.cases import windpark


def check_windpark(make=windpark.instance, k: int = windpark.BASELINE_BOUND) -> None:
    inst = make()
    truth = bruteforce.minimal_explanations(inst, k)
    assert not truth.hard_conflict
    assert set(truth.sets) == {frozenset({"E.1"}), frozenset({"E.3"})}
    for mode in engine_s.CORE_MODES:
        res = engine_s.explain(inst, k, core_mode=mode)
        assert res.status == "explained"
        assert res.explanation == ("E.1",)  # the explanation reported in [3]
        assert {"E.1", "E.3"} <= set(res.cores[0])
        run = explicit.replay(inst, res.witness)
        assert explicit.violated(inst, run, without=res.explanation) == []
        assert run.states["E"][-1] == "NORMAL_OPERATION"
    assert engine_s.explain(inst, k, core_mode="reduced").cores == (("E.1", "E.3"),)


def test_scenario_of_the_paper():
    check_windpark()


def test_model_shape():
    park, turbine = windpark.park_view(), windpark.turbine()
    assert len(park.states) == 3 and len(turbine.states) == 11
    assert park.inputs.size() == 3 and turbine.inputs.size() == 36
    assert turbine.reachable() == set(turbine.states)
    assert set(windpark.OUTWARD_OF) == set(turbine.states)
    for table in windpark.TOWARD.values():
        assert set(table) == set(turbine.states)
    # The start-up chain by hand: five transitions to normal operation.
    go = turbine.inputs.sym(cmd="normal", wind="below", battery="ok", protect="none")
    run = turbine.simulate([go] * 6)
    assert run.states == (
        "SHUTDOWN",
        "YAW_ALIGNMENT",
        "ACCELERATION",
        "SYNC_CONNECT",
        "POWER_RAMP_UP",
        "NORMAL_OPERATION",
        "NORMAL_OPERATION",
    )
    assert [o[0] for o in run.outputs] == ["shutdown"] * 3 + ["reduced", "normal", "normal"]
    # No input sequence under the command "normal" reaches normal operation in
    # fewer than five transitions, protective actions included (breadth-first
    # search over the turbine alone, independent of the engines).
    frontier, seen, depth = {"SHUTDOWN"}, {"SHUTDOWN"}, 0
    while "NORMAL_OPERATION" not in frontier:
        frontier = {
            turbine.delta[(q, s)]
            for q in frontier
            for s in turbine.inputs.symbols()
            if turbine.inputs.as_dict(s)["cmd"] == "normal"
        } - seen
        seen |= frontier
        depth += 1
    assert depth == 5
    # And back down: four transitions to shutdown.
    stop = turbine.inputs.sym(cmd="shutdown", wind="below", battery="ok", protect="none")
    down = turbine.simulate([stop] * 4, start="NORMAL_OPERATION")
    assert down.states[1:] == ("POWER_RAMP_DOWN", "SYNC_DISCONNECT", "DECELERATION", "SHUTDOWN")


def test_reversed_weights_select_the_rule():
    inst = windpark.instance(fact_weight=1, rule_weight=2)
    for mode in engine_s.CORE_MODES:
        res = engine_s.explain(inst, windpark.BASELINE_BOUND, core_mode=mode)
        assert res.status == "explained" and res.explanation == ("E.3",)


@pytest.mark.parametrize("k", range(1, 10))
def test_bounds(k):
    res = engine_s.explain(windpark.instance(), k, core_mode="reduced")
    truth = bruteforce.minimal_explanations(windpark.instance(), k)
    if k < 5:
        assert res.status == "hard_conflict" and truth.hard_conflict
    else:
        assert res.status == "explained" and res.explanation == ("E.1",)
        assert set(truth.sets) == {frozenset({"E.1"}), frozenset({"E.3"})}


def test_nominal_wind_needs_no_explanation():
    inst = windpark.instance(wind="below")
    assert engine_s.explain(inst, 7).status == "consistent"
    assert explicit.consistent(inst, 7) and explicit.consistent(inst, 5)
    assert engine_s.explain(inst, 4).status == "hard_conflict"
    assert not explicit.consistent(inst, 4)


def test_low_battery_variant():
    # Our variant, by hand: battery low and rule E.4 force REDUCED_SPEED.
    # Minimal explanations {E.2} and {E.4}. The greedy step picks the fact E.2.
    inst = windpark.instance(wind="below", battery="low")
    truth = bruteforce.minimal_explanations(inst, 7)
    assert set(truth.sets) == {frozenset({"E.2"}), frozenset({"E.4"})}
    res = engine_s.explain(inst, 7, core_mode="reduced")
    assert res.explanation == ("E.2",) and res.cores == (("E.2", "E.4"),)
    # With the solver's own core the result is not fixed by the instance: a
    # core may also hold the irrelevant fact E.1, which has the same weight as
    # E.2 and the smaller name, and is then removed first. Only what holds for
    # every core is asserted: E.2 is removed (E.4 never outweighs it), and at
    # most the facts are removed.
    res = engine_s.explain(inst, 7, core_mode="solver")
    assert res.status == "explained"
    assert "E.2" in res.explanation and set(res.explanation) <= {"E.1", "E.2"}
    assert explicit.consistent(inst, 7, res.explanation)


def test_high_wind_and_low_battery_variant():
    # This variant is not a mismatch scenario: the turbine's own assumptions
    # contradict each other, whatever the park expects. It is kept as a test
    # of the engine and is not part of the reported scenarios.
    inst = windpark.instance(wind="above", battery="low")
    assert explicit.layered(inst, 1, without=[a.name for a in inst.hard]) is None
    # By hand: E.3 and E.4 demand two different next states, and
    # normal operation needs both triggers switched off. Four minimal
    # explanations of size two. Reduced cores by deletion in name order:
    # round 1 core {E.2, E.4}, pick E.2. Round 2 core {E.1, E.3}, pick E.1.
    inst = windpark.instance(wind="above", battery="low")
    truth = bruteforce.minimal_explanations(inst, 7)
    assert set(truth.sets) == {
        frozenset({"E.1", "E.2"}),
        frozenset({"E.1", "E.4"}),
        frozenset({"E.2", "E.3"}),
        frozenset({"E.3", "E.4"}),
    }
    res = engine_s.explain(inst, 7, core_mode="reduced")
    assert res.status == "explained"
    assert res.explanation == ("E.2", "E.1")
    assert res.cores == (("E.2", "E.4"), ("E.1", "E.3"))
    assert bruteforce.is_minimal(inst, 7, res.explanation)


def test_solver_and_oracle_agree_on_every_subset():
    for inst in (windpark.instance(), windpark.instance(wind="below", battery="low")):
        soft = [a.name for a in inst.soft]
        smt = engine_s.consistency_checker(inst, 7)
        for mask in range(2 ** len(soft)):
            without = [n for bit, n in enumerate(soft) if mask >> bit & 1]
            assert smt(without) == explicit.consistent(inst, 7, without)
