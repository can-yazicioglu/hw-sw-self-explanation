"""Engine G against the solver-free oracle and against the question that
engine S answers, on random components. The hand-derived cases are in
tests/test_turbine_controller.py and tests/test_uart_driver.py.

What must hold, and why:

* Engine G and `reach` compute the result of Algorithm 1 in two different
  ways (a breadth-first search with a visited set, and distance layers). They
  must give the same status and reason, and every returned path must be a
  valid shortest path of length k.
* A returned path is an error-free run of length k. So if engine G returns a
  path, an error-free run of length k exists (`pathcheck` with the
  solver-free checker), and if no such run exists, engine G fails. The
  converse need not hold: Algorithm 1 never revisits a search state.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from selfx import engine_g, engine_s, explicit, pathcheck, reach
from selfx.mealy import ERR, NONE, Alphabet, Mealy, ModelError


def _table(draw, name, states, inputs, outputs, values):
    """A machine whose output fields draw from `values` (a field name to a
    list in which repeated entries make a value more likely)."""
    delta, lam = {}, {}
    for s in states:
        for sym in inputs.symbols():
            delta[(s, sym)] = draw(st.sampled_from(states))
            lam[(s, sym)] = tuple(draw(st.sampled_from(values[f])) for f in outputs.names)
    return Mealy(name, states, states[0], inputs, outputs, delta, lam)


@st.composite
def components(draw):
    """a with an optional external input x and a shared input y, an optional
    external output e and a shared output z (both may be err). The belief reads
    z and answers y, err or none. Valid outputs are drawn three times as often
    as err and none, so that long error-free paths occur."""
    y = tuple(range(draw(st.integers(1, 3))))
    inputs = {"x": tuple(range(draw(st.integers(1, 2))))} if draw(st.booleans()) else {}
    inputs["y"] = y
    z_ok = tuple(range(draw(st.integers(1, 2))))
    outputs = {"e": (0, ERR)} if draw(st.booleans()) else {}
    outputs["z"] = (*z_ok, ERR)
    a_states = tuple(f"s{n}" for n in range(draw(st.integers(1, 4))))
    b_states = tuple(f"u{n}" for n in range(draw(st.integers(1, 3))))
    own = _table(
        draw, "a", a_states, Alphabet.of(**inputs), Alphabet.of(**outputs),
        {"e": (0, 0, 0, ERR), "z": (*z_ok * 3, ERR)},
    )  # fmt: skip
    belief = _table(
        draw, "b", b_states, Alphabet.of(z=(*z_ok, ERR)), Alphabet.of(y=(*y, ERR, NONE)),
        {"y": (*y * 3, ERR, NONE)},
    )  # fmt: skip
    start = (draw(st.sampled_from(own.states)), draw(st.sampled_from(belief.states)))
    requested = draw(st.sampled_from(own.inputs.symbols()))
    return own, belief, start, requested


@settings(max_examples=400, deadline=None)
@given(components(), st.integers(1, 4), st.sampled_from(engine_g.READINGS))
def test_search_agrees_with_the_distance_layers(case, k, reading):
    own, belief, start, requested = case
    comp = engine_g.Component(own, belief, ("z",))
    found = engine_g.search(comp, start, k, reading, requested)
    want = reach.expected(own, belief, ("z",), start, k, reading, requested)
    assert (found.status, found.reason) == want
    if found.status == "ok":
        assert reach.check_path(own, belief, ("z",), start, k, reading, requested, found.path) == []
        assert reach.longest(own, belief, ("z",), start, reading, requested) >= k
    else:
        assert found.path == ()
        assert reach.longest(own, belief, ("z",), start, reading, requested) < k


@settings(max_examples=400, deadline=None)
@given(components(), st.sampled_from(engine_g.READINGS))
def test_search_at_the_largest_distance_and_one_beyond(case, reading):
    # Random graphs are shallow, so most random horizons fail. Here the
    # horizon is the largest distance m that the oracle finds, and m + 1.
    own, belief, start, requested = case
    comp = engine_g.Component(own, belief, ("z",))
    m = reach.longest(own, belief, ("z",), start, reading, requested)
    if m >= 1:
        found = engine_g.search(comp, start, m, reading, requested)
        assert found.status == "ok"
        assert reach.check_path(own, belief, ("z",), start, m, reading, requested, found.path) == []
    beyond = engine_g.search(comp, start, m + 1, reading, requested)
    assert (beyond.status, beyond.reason) == reach.expected(
        own, belief, ("z",), start, m + 1, reading, requested
    )
    assert beyond.status == "fail"


@settings(max_examples=200, deadline=None)
@given(components(), st.integers(1, 3), st.sampled_from(engine_g.READINGS))
def test_a_returned_path_is_an_error_free_run(case, k, reading):
    own, belief, start, requested = case
    comp = engine_g.Component(own, belief, ("z",))
    found = engine_g.search(comp, start, k, reading, requested)
    inst = pathcheck.instance(own, belief, ("z",), start, reading, requested)
    exists = explicit.consistent(inst, k)
    # Two methods for the same question: the instance for engine S with the
    # solver-free checker, and the oracle's walks over search states.
    assert exists == reach.walk_exists(own, belief, ("z",), start, k, reading, requested)
    if found.status == "ok":
        assert exists
    if not exists:
        assert found.status == "fail"


@settings(max_examples=60, deadline=None)
@given(components(), st.integers(1, 3), st.sampled_from(engine_g.READINGS))
def test_engine_s_and_the_checker_agree_on_error_free_runs(case, k, reading):
    own, belief, start, requested = case
    inst = pathcheck.instance(own, belief, ("z",), start, reading, requested)
    assert engine_s.is_consistent(inst, k) == explicit.consistent(inst, k)


@settings(max_examples=300, deadline=None)
@given(components(), st.integers(1, 3), st.sampled_from(engine_g.READINGS), st.data())
def test_decision_follows_figure_1(case, k, reading, data):
    own, belief, start, _ = case
    comp = engine_g.Component(own, belief, ("z",))
    i = data.draw(st.sampled_from(own.inputs.symbols()))
    outcome = engine_g.decide(comp, start, i, k, reading)
    out_a = own.lam[(start[0], i)]
    out_b = belief.lam[(start[1], (out_a[-1],))]  # z is the last output field
    if ERR in out_a:
        status, reason = reach.expected(own, belief, ("z",), start, k, reading, i)
        box = "H" if status == "ok" else ("I" if reason == "unknown" else "J")
        assert outcome.box == box
    elif ERR in out_b:
        assert outcome.box == "E"
    elif NONE in out_b:
        assert outcome.box == "D"
    else:
        assert outcome.box == "C"
        expected_next = (own.delta[(start[0], i)], belief.delta[(start[1], (out_a[-1],))])
        assert outcome.next_state == expected_next


# -- arguments and helpers -----------------------------------------------------------


def small():
    own = Mealy.from_partial(
        "a", ("p", "q"), "p", Alphabet.of(x=(0, 1), y=(0,)), Alphabet.of(z=(0, ERR)),
        {("p", (1, 0)): ("q", (0,)), ("q", (0, 0)): ("p", (0,))}, (ERR,),
    )  # fmt: skip
    belief = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(y=(0, ERR, NONE)),
        {("u", (0,)): ("u", (0,))}, (NONE,),
    )  # fmt: skip
    return own, belief


def test_small_example_by_hand():
    # p --(1,0)/0--> q --(0,0)/0--> p, everything else err. The belief answers 0.
    # Both readings: from p the only valid input is (1, 0), then (0, 0) back to
    # p, which is visited. A path for k = 1, noPath for k = 2.
    own, belief = small()
    comp = engine_g.Component(own, belief, ("z",))
    for reading in engine_g.READINGS:
        assert engine_g.search(comp, ("p", "u"), 1, reading, (0, 0)).path == ((1, 0),)
        assert engine_g.search(comp, ("p", "u"), 2, reading, (0, 0)).reason == "noPath"
    # An error-free run of length 2 exists: p, q, p.
    inst = pathcheck.instance(own, belief, ("z",), ("p", "u"), "fed", (0, 0))
    assert explicit.consistent(inst, 2) and engine_s.is_consistent(inst, 2)


def test_arguments_are_checked():
    own, belief = small()
    comp = engine_g.Component(own, belief, ("z",))
    with pytest.raises(ValueError):
        engine_g.search(comp, ("p", "u"), 0)
    with pytest.raises(ValueError):
        engine_g.search(comp, ("p", "u"), 1, "other")
    with pytest.raises(ValueError):
        engine_g.search(comp, ("p", "u"), 1, engine_g.FED)
    with pytest.raises(ModelError):
        engine_g.search(comp, ("p", "nowhere"), 1)
    with pytest.raises(ModelError):
        engine_g.decide(comp, ("p", "u"), (7, 0), 1)
    with pytest.raises(ValueError):
        pathcheck.instance(own, belief, ("z",), ("p", "u"), "fed")
    with pytest.raises(ValueError):
        pathcheck.instance(own, belief, ("z",), ("p", "u"), "other", (0, 0))


def test_component_checks_the_wiring():
    own, belief = small()
    wrong_field = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(w=(0, ERR, NONE)), {}, (NONE,)
    )
    with pytest.raises(ModelError):
        engine_g.Component(own, wrong_field, ("z",))
    mute = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(y=(ERR, NONE)), {}, (NONE,)
    )
    with pytest.raises(ModelError):
        engine_g.Component(own, mute, ("z",))
    with pytest.raises(ModelError):
        engine_g.Component(own, belief, ("x",))


def test_belief_helpers():
    b = engine_g.unknown_belief("b", Alphabet.of(z=(0, 1, ERR)), Alphabet.of(y=(0, NONE)), "u")
    learned = engine_g.belief_from_trace(b, [((0,), (0,)), ((ERR,), (0,)), ((1,), (0,))])
    assert learned.lam[("u", (0,))] == (0,) and learned.lam[("u", (1,))] == (0,)
    assert learned.lam[("u", (ERR,))] == (NONE,)  # a step with output err sends nothing
    with pytest.raises(ModelError):
        two = Mealy.from_partial(
            "b", ("u", "v"), "u", Alphabet.of(z=(0,)), Alphabet.of(y=(0, NONE)), {}, (NONE,)
        )
        engine_g.belief_from_trace(two, [])


def test_run_stops_at_the_first_step_that_is_not_taken():
    own, belief = small()
    comp = engine_g.Component(own, belief, ("z",))
    sent = []

    def partner(z):
        sent.append(z)
        return (0,)

    result = engine_g.run(comp, [(1,), (0,), (0,)], partner, (0,), 1, engine_g.FED)
    # (1,0) from p to q, (0,0) from q to p, then (0,0) in p is err: box H or J.
    assert result.stopped_at == 2
    assert [s.state for s in result.steps] == [("p", "u"), ("q", "u"), ("p", "u")]
    assert sent == [(0,), (0,)]
    assert result.steps[-1].outcome.box == "H"  # (1, 0) leads on, for k = 1
    assert engine_g.run(comp, [(1,), (0,)], partner, (0,), 1).stopped_at is None
