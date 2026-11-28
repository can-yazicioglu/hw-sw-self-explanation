"""The solver-free side: formula evaluator, replay, the two checkers, brute force."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from selfx import bruteforce, explicit
from selfx.mealy import ModelError
from selfx.spec import (
    And,
    Assumption,
    Eq,
    Implies,
    Instance,
    Not,
    Or,
    Ref,
    Same,
    Steps,
    Top,
    all_steps,
    at,
    between,
    from_step,
    inp,
    last,
    nxt,
    out,
    state,
)
from tests.instances import instances
from tests.lamp import lamp_instance


def test_step_ranges_by_hand():
    assert list(all_steps().resolve(3)) == [0, 1, 2]
    assert list(at(1).resolve(3)) == [1]
    assert list(at(5).resolve(3)) == []  # outside the bound: constrains nothing
    assert list(between(1, 9).resolve(3)) == [1, 2]
    assert list(from_step(2).resolve(4)) == [2, 3]
    assert list(last().resolve(3)) == [2]
    assert list(last().resolve(0)) == []
    assert list(Steps(-2, 2).resolve(3)) == [0, 1]


def test_formula_evaluation_by_hand():
    env = {inp("E", "power"): 1, out("E", "light"): "lit", out("A", "light"): "lit"}
    look = env.__getitem__
    assert explicit.holds(Top(), look)
    assert explicit.holds(Eq(inp("E", "power"), 1), look)
    assert not explicit.holds(Eq(inp("E", "power"), 0), look)
    assert explicit.holds(Same(out("A", "light"), out("E", "light")), look)
    assert not explicit.holds(Not(Top()), look)
    assert explicit.holds(And(()), look) and not explicit.holds(Or(()), look)
    assert explicit.holds(Implies(Eq(inp("E", "power"), 0), Not(Top())), look)  # false premise
    assert not explicit.holds(Implies(Top(), Eq(inp("E", "power"), 0)), look)
    with pytest.raises(TypeError):
        explicit.holds("power", look)


def test_replay_and_violations_by_hand():
    inst = lamp_instance(power=0, fuse="ok")
    # The user commands on for two steps, the lamp sees the same command and
    # has no power. Hand result: the lamp stays off and dark, the view is lit,
    # so only the target T is broken.
    run = explicit.replay(inst, {"A": [("on",), ("on",)], "E": [("on", 0, "ok")] * 2})
    assert run.k == 2
    assert run.states == {"A": ("off", "on", "on"), "E": ("off", "off", "off")}
    assert run.outputs == {"A": (("lit",), ("lit",)), "E": (("dark",), ("dark",))}
    assert explicit.violated(inst, run) == ["T"]
    assert explicit.violated(inst, run, without=["T"]) == []
    # With power the lamp lights. That breaks E1 (power is 0) and nothing else.
    run = explicit.replay(inst, {"A": [("on",)], "E": [("on", 1, "ok")]})
    assert explicit.violated(inst, run) == ["E1"]
    assert explicit.value_at(inst, run, nxt("E"), 0) == "on"
    assert explicit.value_at(inst, run, state("E"), 0) == "off"
    with pytest.raises(ValueError):
        explicit.replay(inst, {"A": [("on",)], "E": []})


def test_both_checkers_on_the_lamp_by_hand():
    inst = lamp_instance(power=0, fuse="ok")
    for k in (1, 2, 3):
        assert explicit.enumerate_traces(inst, k) is None
        assert explicit.layered(inst, k) is None
        for checker in (explicit.enumerate_traces, explicit.layered):
            run = checker(inst, k, without=["E1"])
            assert run is not None and explicit.violated(inst, run, without=["E1"]) == []
    assert explicit.layered(inst, 0) is not None  # no step, nothing to violate
    with pytest.raises(explicit.TooLarge):
        explicit.enumerate_traces(inst, 12)


def test_instance_validation():
    inst = lamp_instance()
    with pytest.raises(ModelError):
        Instance("bad", inst.machines, (Assumption("X", "E", Eq(inp("E", "nope"), 1)),))
    with pytest.raises(ModelError):
        Instance("bad", inst.machines, (Assumption("X", "E", Eq(inp("E", "power"), 7)),))
    with pytest.raises(ModelError):
        Instance("bad", inst.machines, (Assumption("X", "E", Eq(inp("Z", "power"), 1)),))
    with pytest.raises(ModelError):
        Instance("bad", inst.machines, (inst.assumptions[0], inst.assumptions[0]))
    with pytest.raises(ModelError):
        Instance(
            "bad",
            inst.machines,
            (Assumption("X", "E", Same(inp("E", "power"), out("E", "light"))),),
        )
    with pytest.raises(ModelError):
        Assumption("X", "Q", Top())
    with pytest.raises(ModelError):
        Ref("E", "in")
    with pytest.raises(ModelError):
        Ref("E", "state", "f")
    assert [a.name for a in inst.soft] == ["E1", "E2", "E3"]
    assert [a.name for a in inst.hard] == ["A1", "C1", "T"]
    assert inst.get("E1").weight == 2


@settings(max_examples=250, deadline=None)
@given(instances(), st.integers(0, 3), st.data())
def test_trace_enumeration_and_layered_reachability_agree(inst, k, data):
    names = [a.name for a in inst.assumptions]
    without = data.draw(st.lists(st.sampled_from(names), unique=True)) if names else []
    by_enumeration = explicit.enumerate_traces(inst, k, without)
    by_layers = explicit.layered(inst, k, without)
    assert (by_enumeration is None) == (by_layers is None)
    for run in (by_enumeration, by_layers):
        if run is not None:
            assert run.k == k
            assert explicit.violated(inst, run, without) == []


@settings(max_examples=120, deadline=None)
@given(instances(), st.integers(0, 3))
def test_brute_force_sets_are_minimal_explanations(inst, k):
    result = bruteforce.minimal_explanations(inst, k)
    soft = [a.name for a in inst.soft]
    if result.hard_conflict:
        assert result.sets == ()
        assert not explicit.consistent(inst, k, soft)
        return
    assert result.sets  # at least one way to restore consistency
    for s in result.sets:
        assert s <= set(soft)
        assert bruteforce.is_explanation(inst, k, s, checker=_by_enumeration)
        assert bruteforce.is_minimal(inst, k, s, checker=_by_enumeration)
    for s in result.sets:
        for other in result.sets:
            assert s == other or not s <= other  # pairwise incomparable
    if explicit.consistent(inst, k):
        assert result.sets == (frozenset(),)


def _by_enumeration(inst, k, without):
    return explicit.enumerate_traces(inst, k, without) is not None
