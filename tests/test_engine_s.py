"""Engine S against hand-worked results and against the solver-free oracles."""

from __future__ import annotations

from functools import partial

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from selfx import bruteforce, engine_s, explicit
from tests.instances import instances
from tests.lamp import check_lamp, lamp_instance

reduced = partial(engine_s.explain, core_mode="reduced")
solver = partial(engine_s.explain, core_mode="solver")


@pytest.mark.parametrize("k", [1, 2, 3])
def test_lamp_by_hand_reduced_core(k):
    check_lamp(reduced, k)


@pytest.mark.parametrize("k", [1, 2, 3])
def test_lamp_solver_core_mode(k):
    # With the solver's own core only the properties that hold for every core
    # are asserted. An unsatisfiable core of this instance must contain E1, so
    # E1 is always removed. E3 has a higher weight and may be removed too if
    # the solver puts it into a core.
    inst = lamp_instance(power=0, fuse="ok")
    res = solver(inst, k)
    assert res.status == "explained"
    assert "E1" in res.explanation and set(res.explanation) <= {"E1", "E3"}
    inst = lamp_instance(power=0, fuse="blown")
    res = solver(inst, k)
    assert res.status == "explained" and {"E1", "E2"} <= set(res.explanation)
    assert explicit.consistent(inst, k, res.explanation)
    assert solver(lamp_instance(power=1), k).status == "consistent"
    assert solver(lamp_instance(pin_power_hard=True), k).status == "hard_conflict"


def test_missing_assumption_is_caught():
    # Without E1 the lamp scenario is consistent, so the hand-worked check fails.
    with pytest.raises(AssertionError):
        check_lamp(reduced, 1, make=partial(lamp_instance, drop=("E1",)))


def test_wrong_transition_is_caught():
    with pytest.raises(AssertionError):
        check_lamp(reduced, 1, make=partial(lamp_instance, lights_without_power=True))


def test_arguments_are_checked():
    inst = lamp_instance()
    with pytest.raises(ValueError):
        engine_s.explain(inst, 1, core_mode="fast")
    with pytest.raises(ValueError):
        engine_s.Encoding(inst, -1)
    assert engine_s.is_consistent(inst, 0)
    assert [r.status for r in engine_s.scan_bounds(inst, 2)] == ["explained", "explained"]


@settings(max_examples=300, deadline=None)
@given(instances(), st.integers(0, 3), st.data())
def test_consistency_agrees_with_both_solver_free_checkers(inst, k, data):
    names = [a.name for a in inst.assumptions]
    without = data.draw(st.lists(st.sampled_from(names), unique=True)) if names else []
    smt = engine_s.is_consistent(inst, k, without)
    assert smt == (explicit.layered(inst, k, without) is not None)
    assert smt == (explicit.enumerate_traces(inst, k, without) is not None)


@settings(max_examples=300, deadline=None)
@given(instances(), st.integers(0, 3), st.sampled_from(engine_s.CORE_MODES))
def test_greedy_explanation_properties(inst, k, mode):
    res = engine_s.explain(inst, k, core_mode=mode)
    truth = bruteforce.minimal_explanations(inst, k)
    soft = {a.name: a.weight for a in inst.soft}
    hard = [a.name for a in inst.hard]
    assert res.core_mode == mode
    if truth.hard_conflict:
        assert res.status == "hard_conflict" and res.explanation == () and res.witness is None
        return
    if truth.sets == (frozenset(),):
        assert res.status == "consistent" and res.explanation == () and res.cores == ()
    else:
        assert res.status == "explained"
        removed = res.explanation
        assert len(set(removed)) == len(removed) >= 1 and set(removed) <= set(soft)
        # The explanation restores consistency (solver-free check) ...
        assert explicit.consistent(inst, k, removed)
        # ... and it contains at least one true minimal explanation.
        assert any(minimal <= set(removed) for minimal in truth.sets)
        # Each round removed the heaviest soft assumption of its core, ties by name.
        assert len(res.cores) == len(removed)
        gone: set[str] = set()
        for core, pick in zip(res.cores, removed, strict=True):
            candidates = [n for n in core if n in soft and n not in gone]
            assert pick == min(candidates, key=lambda n: (-soft[n], n))
            # A core is a conflict: the hard assumptions with the soft part of
            # the core are inconsistent on their own.
            core_soft = set(core) & set(soft)
            outside = set(soft) - core_soft
            assert not explicit.consistent(inst, k, outside)
            if mode == "reduced":
                assert set(core) <= set(soft)
                for name in core_soft:  # and no proper subset conflicts
                    assert explicit.consistent(inst, k, outside | {name})
            else:
                assert set(core) <= set(soft) | set(hard)
            gone.add(pick)
    # The returned run really is a run of the relaxed instance.
    run = explicit.replay(inst, res.witness)
    assert run.k == k
    assert explicit.violated(inst, run, without=res.explanation) == []


@settings(max_examples=150, deadline=None)
@given(instances(), st.integers(0, 3))
def test_all_minimal_explanations_by_solver_equal_brute_force(inst, k):
    by_smt = engine_s.all_minimal_explanations(inst, k)
    truth = bruteforce.minimal_explanations(inst, k)
    assert by_smt.hard_conflict == truth.hard_conflict
    assert set(by_smt.sets) == set(truth.sets)


@settings(max_examples=100, deadline=None)
@given(instances(), st.integers(0, 3))
def test_reduced_mode_does_not_depend_on_the_solver_seed(inst, k):
    first = engine_s.explain(inst, k, core_mode="reduced", seed=0)
    second = engine_s.explain(inst, k, core_mode="reduced", seed=12345)
    assert (first.status, first.explanation, first.cores) == (
        second.status,
        second.explanation,
        second.cores,
    )
