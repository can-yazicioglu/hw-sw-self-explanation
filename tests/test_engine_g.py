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
  converse need not hold: Algorithm 1 keeps one shortest path to each search
  state, so it misses runs that visit a search state twice or reach one by a
  longer way.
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
    """a with zero to two external inputs x0, x1, one or two shared inputs y0,
    y1, one or two shared outputs z0, z1 (they may be err) and an optional
    external output e. The fields of every alphabet come in a random order,
    and the belief reads and answers them in an order of its own. Valid
    outputs are drawn three times as often as err and none, so that long
    error-free paths occur."""
    n_external = draw(st.integers(0, 2))
    external = {f"x{n}": tuple(range(draw(st.integers(1, 3 - n)))) for n in range(n_external)}
    n_shared = draw(st.integers(1, 2))
    shared = {f"y{n}": tuple(range(draw(st.integers(1, 4 - n_shared)))) for n in range(n_shared)}
    fields = [*external.items(), *shared.items()]
    a_inputs = Alphabet(tuple(draw(st.permutations(fields))))
    sent = {f"z{n}": (*range(draw(st.integers(1, 2))), ERR) for n in range(draw(st.integers(1, 2)))}
    out_fields = [*sent.items(), *([("e", (0, ERR))] if draw(st.booleans()) else [])]
    a_outputs = Alphabet(tuple(draw(st.permutations(out_fields))))
    shared_out = tuple(draw(st.permutations(list(sent))))
    b_inputs = Alphabet(tuple((f, sent[f]) for f in shared_out))
    b_outputs = Alphabet(
        tuple((f, (*shared[f], ERR, NONE)) for f in draw(st.permutations(list(shared))))
    )
    values = {"e": (0, 0, 0, ERR)}
    values |= {f: (*(v for v in dom if v != ERR),) * 3 + (ERR,) for f, dom in sent.items()}
    values |= {f: (*dom * 3, ERR, NONE) for f, dom in shared.items()}
    a_states = tuple(f"s{n}" for n in range(draw(st.integers(1, 4))))
    b_states = tuple(f"u{n}" for n in range(draw(st.integers(1, 3))))
    own = _table(draw, "a", a_states, a_inputs, a_outputs, values)
    belief = _table(draw, "b", b_states, b_inputs, b_outputs, values)
    start = (draw(st.sampled_from(own.states)), draw(st.sampled_from(belief.states)))
    requested = draw(st.sampled_from(own.inputs.symbols()))
    return own, belief, shared_out, start, requested


@settings(max_examples=400, deadline=None)
@given(components(), st.integers(1, 4), st.sampled_from(engine_g.READINGS))
def test_search_agrees_with_the_distance_layers(case, k, reading):
    own, belief, so, start, requested = case
    comp = engine_g.Component(own, belief, so)
    found = engine_g.search(comp, start, k, reading, requested)
    want = reach.expected(own, belief, so, start, k, reading, requested)
    assert (found.status, found.reason) == want
    if found.status == "ok":
        assert reach.check_path(own, belief, so, start, k, reading, requested, found.path) == []
        assert reach.longest(own, belief, so, start, reading, requested) >= k
    else:
        assert found.path == ()
        assert reach.longest(own, belief, so, start, reading, requested) < k


@settings(max_examples=400, deadline=None)
@given(components(), st.sampled_from(engine_g.READINGS))
def test_search_at_the_largest_distance_and_one_beyond(case, reading):
    # Random graphs are shallow, so most random horizons fail. Here the
    # horizon is the largest distance m that the oracle finds, and m + 1.
    own, belief, so, start, requested = case
    comp = engine_g.Component(own, belief, so)
    m = reach.longest(own, belief, so, start, reading, requested)
    if m >= 1:
        found = engine_g.search(comp, start, m, reading, requested)
        assert found.status == "ok"
        assert reach.check_path(own, belief, so, start, m, reading, requested, found.path) == []
    beyond = engine_g.search(comp, start, m + 1, reading, requested)
    assert (beyond.status, beyond.reason) == reach.expected(
        own, belief, so, start, m + 1, reading, requested
    )
    assert beyond.status == "fail"


@settings(max_examples=200, deadline=None)
@given(components(), st.integers(1, 3), st.sampled_from(engine_g.READINGS))
def test_a_returned_path_is_an_error_free_run(case, k, reading):
    own, belief, so, start, requested = case
    comp = engine_g.Component(own, belief, so)
    found = engine_g.search(comp, start, k, reading, requested)
    inst = pathcheck.instance(own, belief, so, start, reading, requested)
    exists = explicit.consistent(inst, k)
    # Two methods for the same question: the instance for engine S with the
    # solver-free checker, and the oracle's walks over search states.
    assert exists == reach.walk_exists(own, belief, so, start, k, reading, requested)
    if found.status == "ok":
        assert exists
    if not exists:
        assert found.status == "fail"


@settings(max_examples=60, deadline=None)
@given(components(), st.integers(1, 3), st.sampled_from(engine_g.READINGS))
def test_engine_s_and_the_checker_agree_on_error_free_runs(case, k, reading):
    own, belief, so, start, requested = case
    inst = pathcheck.instance(own, belief, so, start, reading, requested)
    assert engine_s.is_consistent(inst, k) == explicit.consistent(inst, k)


@settings(max_examples=300, deadline=None)
@given(components(), st.integers(1, 3), st.sampled_from(engine_g.READINGS), st.data())
def test_decision_follows_figure_1(case, k, reading, data):
    own, belief, so, start, _ = case
    comp = engine_g.Component(own, belief, so)
    i = data.draw(st.sampled_from(own.inputs.symbols()))
    outcome = engine_g.decide(comp, start, i, k, reading)
    out_a = own.lam[(start[0], i)]
    to_b = tuple(out_a[own.outputs.position(f)] for f in so)
    out_b = belief.lam[(start[1], to_b)]
    if ERR in out_a:
        status, reason = reach.expected(own, belief, so, start, k, reading, i)
        box = "H" if status == "ok" else ("I" if reason == "unknown" else "J")
        assert outcome.box == box
    elif ERR in out_b:
        assert outcome.box == "E"
    elif NONE in out_b:
        assert outcome.box == "D"
    else:
        assert outcome.box == "C"
        expected_next = (own.delta[(start[0], i)], belief.delta[(start[1], to_b)])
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
    # Each check by its own message, so that another error further on does
    # not stand in for it.
    with pytest.raises(ModelError, match="is not a state of the composition"):
        engine_g.decide(comp, ("p", "nowhere"), (1, 0), 1)
    # In the reading fed the search uses only the shared part of the requested
    # input, so a wrong external part would otherwise pass unnoticed.
    with pytest.raises(ModelError, match="is not in the domain"):
        engine_g.search(comp, ("p", "u"), 1, engine_g.FED, (9, 0))
    with pytest.raises(ModelError, match="is not a possible answer of the belief"):
        pathcheck.instance(own, belief, ("z",), ("p", "u"), "fed", (1, 7))


def test_each_box_has_its_meaning_in_figure_1():
    # Fig. 1 of [1], box by box, in our words.
    assert engine_g.BOXES == {
        "C": "take the transition and update the state of a and the believed state of b",
        "D": "start adapting the belief",
        "E": "consult b to verify the belief and whether to avoid",
        "H": "explain the alternative: input i leads to err, propose path pi",
        "I": "request an explanation about the behaviour of b",
        "J": "send b an explanation request: no known error-free path",
    }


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
    with pytest.raises(ModelError, match="is not in the domain"):
        engine_g.adapt(b, "u", (7,), (0,))
    # Two fields on each side. The initial belief answers none in both. An
    # output of a with err in one field sends nothing, so its entry stays
    # none (decision D43).
    wide = engine_g.unknown_belief(
        "b", Alphabet.of(z0=(1, ERR), z1=(1, ERR)), Alphabet.of(y0=(1, NONE), y1=(1, NONE)), "u"
    )
    assert wide.step("u", (1, 1)) == ("u", (NONE, NONE))
    learned = engine_g.belief_from_trace(wide, [((ERR, 1), (1, 1)), ((1, 1), (1, 1))])
    assert learned.lam[("u", (ERR, 1))] == (NONE, NONE)
    assert learned.lam[("u", (1, 1))] == (1, 1)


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


# -- hand-derived cases that the random components cover only by chance ----------


def wired():
    """Several fields, each alphabet in its own order. a reads (y1, x, y0) and
    writes (z0, z1). b receives (z1, z0) and answers (y0, y1).
    a: p --(y1=1, x=1, y0=0) / (z0=0, z1=1)--> q --(y1=0, x=0, y0=0) / (0, 0)--> p,
    everything else is err (z0 = err). The belief has one state u: it answers
    (z1=1, z0=0) with (y0=0, y1=0), (z1=0, z0=0) with (y0=0, y1=1), and
    everything else with none."""
    own = Mealy.from_partial(
        "a", ("p", "q"), "p",
        Alphabet.of(y1=(0, 1), x=(0, 1), y0=(0,)),
        Alphabet.of(z0=(0, ERR), z1=(0, 1)),
        {("p", (1, 1, 0)): ("q", (0, 1)), ("q", (0, 0, 0)): ("p", (0, 0))},
        (ERR, 0),
    )  # fmt: skip
    belief = Mealy.from_partial(
        "b", ("u",), "u",
        Alphabet.of(z1=(0, 1), z0=(0, ERR)),
        Alphabet.of(y0=(0, ERR, NONE), y1=(0, 1, ERR, NONE)),
        {("u", (1, 0)): ("u", (0, 0)), ("u", (0, 0)): ("u", (0, 1))},
        (NONE, NONE),
    )  # fmt: skip
    return own, belief, ("z1", "z0")


def test_several_fields_in_different_orders_by_hand():
    # Requested input (y1=1, x=0, y0=0) in p: err, so the search runs.
    # Fed reading: the pending answer is (y0=0, y1=1), so only x varies.
    # x=0 is err, x=1 gives (1, 1, 0): a goes to q and sends (z1=1, z0=0), the
    # belief answers (0, 0). From q with that pending answer, x=0 gives (0, 0, 0)
    # back to p with the answer (0, 1): the start, visited. A path for k = 1,
    # noPath for k = 2. Listing reading: the same path, and from q only (0, 0, 0)
    # is valid and leads back to p. Runs of every length exist: p, q, p, ...
    own, belief, so = wired()
    comp = engine_g.Component(own, belief, so)
    assert comp.shared_in == ("y0", "y1") and comp.external_in == ("x",)
    assert comp.received((1, 0, 0)) == (0, 1)
    assert comp.assemble((1,), (0, 0)) == (0, 1, 0)
    assert comp.sent((0, 1)) == (1, 0)
    for reading in engine_g.READINGS:
        assert engine_g.search(comp, ("p", "u"), 1, reading, (1, 0, 0)).path == ((1, 1, 0),)
        assert engine_g.search(comp, ("p", "u"), 2, reading, (1, 0, 0)).reason == "noPath"
        inst = pathcheck.instance(own, belief, so, ("p", "u"), reading, (1, 0, 0))
        for k in (1, 2, 3):
            assert explicit.consistent(inst, k)
            assert reach.walk_exists(own, belief, so, ("p", "u"), k, reading, (1, 0, 0))
        assert reach.expected(own, belief, so, ("p", "u"), 1, reading, (1, 0, 0)) == ("ok", None)


def test_inputs_are_tried_in_the_order_of_the_alphabet_by_hand():
    # Both inputs of p lead on, x = 0 first: the path for k = 1 is ((0, 0),).
    own = Mealy.from_partial(
        "a", ("p", "q0", "q1"), "p", Alphabet.of(x=(0, 1), y=(0,)), Alphabet.of(z=(0, ERR)),
        {("p", (0, 0)): ("q0", (0,)), ("p", (1, 0)): ("q1", (0,))}, (ERR,),
    )  # fmt: skip
    belief = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(y=(0, ERR, NONE)),
        {("u", (0,)): ("u", (0,))}, (NONE,),
    )  # fmt: skip
    comp = engine_g.Component(own, belief, ("z",))
    for reading in engine_g.READINGS:
        assert engine_g.search(comp, ("p", "u"), 1, reading, (0, 0)).path == ((0, 0),)


def test_external_fields_vary_with_the_first_field_slowest_by_hand():
    # Two external fields. From p only (x0=0, x1=1) and (x0=1, x1=0) lead on.
    # With the first field slowest, (0, 1) comes before (1, 0), so the path for
    # k = 1 is ((0, 1, 0),) in both readings.
    own = Mealy.from_partial(
        "a", ("p", "q0", "q1"), "p",
        Alphabet.of(x0=(0, 1), x1=(0, 1), y=(0,)), Alphabet.of(z=(0, ERR)),
        {("p", (0, 1, 0)): ("q0", (0,)), ("p", (1, 0, 0)): ("q1", (0,))}, (ERR,),
    )  # fmt: skip
    belief = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(y=(0, ERR, NONE)),
        {("u", (0,)): ("u", (0,))}, (NONE,),
    )  # fmt: skip
    comp = engine_g.Component(own, belief, ("z",))
    assert comp.externals() == [(0, 0), (0, 1), (1, 0), (1, 1)]
    for reading in engine_g.READINGS:
        assert engine_g.search(comp, ("p", "u"), 1, reading, (0, 0, 0)).path == ((0, 1, 0),)


def test_err_comes_before_none_by_hand():
    # The belief answers (err, none): Fig. 1 consults b (box E), and the search
    # skips the transition at line 13 before line 15 could note an unknown answer.
    own = Mealy.from_partial(
        "a", ("p",), "p", Alphabet.of(y0=(0,), y1=(0,)), Alphabet.of(z=(0, ERR)),
        {("p", (0, 0)): ("p", (0,))}, (ERR,),
    )  # fmt: skip
    belief = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)),
        Alphabet.of(y0=(0, ERR, NONE), y1=(0, ERR, NONE)),
        {("u", (0,)): ("u", (ERR, NONE))}, (NONE, NONE),
    )  # fmt: skip
    comp = engine_g.Component(own, belief, ("z",))
    assert engine_g.decide(comp, ("p", "u"), (0, 0), 1).box == "E"
    for reading in engine_g.READINGS:
        assert engine_g.search(comp, ("p", "u"), 1, reading, (0, 0)).reason == "noPath"


def test_adapt_fills_an_unknown_answer_and_keeps_its_target_by_hand():
    # Two belief states: u --0/none--> v and v --0/1--> u. Observing 1 in u
    # fills the entry and keeps its target v. In v the answer 1 is known, so
    # observing 0 there is refused.
    belief = Mealy.from_partial(
        "b", ("u", "v"), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(y=(0, 1, ERR, NONE)),
        {("u", (0,)): ("v", (NONE,)), ("v", (0,)): ("u", (1,))}, (NONE,),
    )  # fmt: skip
    adapted = engine_g.adapt(belief, "u", (0,), (1,))
    assert adapted.step("u", (0,)) == ("v", (1,))
    assert adapted.step("v", (0,)) == ("u", (1,))
    with pytest.raises(engine_g.BeliefConflict):
        engine_g.adapt(adapted, "v", (0,), (0,))
    # Two fields: an answer with none in one field is unknown as a whole and
    # is replaced as a whole (decision D43).
    two = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)),
        Alphabet.of(y0=(0, 1, ERR, NONE), y1=(0, 1, ERR, NONE)),
        {("u", (0,)): ("u", (NONE, 1))}, (NONE, NONE),
    )  # fmt: skip
    assert engine_g.adapt(two, "u", (0,), (0, 0)).step("u", (0,)) == ("u", (0, 0))


def test_a_belief_may_not_answer_what_a_cannot_receive():
    own, _ = small()
    loud = Mealy.from_partial(
        "b", ("u",), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(y=(0, 2, ERR, NONE)),
        {("u", (0,)): ("u", (2,))}, (NONE,),
    )  # fmt: skip
    with pytest.raises(ModelError):
        engine_g.Component(own, loud, ("z",))


def test_the_partner_receives_the_shared_output_in_its_own_order_by_hand():
    # wired(): a writes (z0, z1), b receives (z1, z0). Step 0: (1, 1, 0) in p
    # gives (z0=0, z1=1), so b receives (1, 0) and answers (0, 0). Step 1:
    # (0, 0, 0) in q gives (0, 0), so b receives (0, 0).
    own, belief, so = wired()
    comp = engine_g.Component(own, belief, so)
    received = []

    def partner(z):
        received.append(tuple(z))
        return (0, 0)

    result = engine_g.run(comp, [(1,), (0,)], partner, (0, 1), 1, engine_g.FED)
    assert result.stopped_at is None
    assert received == [(1, 0), (0, 0)]


def test_a_run_stops_at_boxes_d_and_e_by_hand():
    # small(): (1, 0) in p is valid for a. With a belief that knows nothing the
    # decision is D, with a belief that expects b to fail it is E. Either way
    # the run stops at step 0 (decision D37).
    own, _ = small()
    for answer, box in ((NONE, "D"), (ERR, "E")):
        belief = Mealy.from_partial(
            "b", ("u",), "u", Alphabet.of(z=(0, ERR)), Alphabet.of(y=(0, ERR, NONE)),
            {("u", (0,)): ("u", (answer,))}, (NONE,),
        )  # fmt: skip
        comp = engine_g.Component(own, belief, ("z",))
        result = engine_g.run(comp, [(1,), (0,)], lambda z: (0,), (0,), 1)
        assert result.stopped_at == 0 and result.steps[0].outcome.box == box


def test_a_partner_that_sends_err_stops_the_run_with_an_error():
    # a's input alphabet has no err, so a run cannot go on if the real partner
    # sends err. The run raises instead of guessing.
    own, belief = small()
    comp = engine_g.Component(own, belief, ("z",))
    with pytest.raises(ModelError):
        engine_g.run(comp, [(1,), (0,)], lambda z: (ERR,), (0,), 1, engine_g.FED)


def test_oracles_share_no_code_with_engine_g():
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent

    def imported(path: str) -> set[str]:
        tree = ast.parse((root / path).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                names.add(node.module or "")
                names.update(f"{node.module}.{a.name}" for a in node.names)
            elif isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
        return names

    for path in ("src/selfx/reach.py", "src/selfx/pathcheck.py"):
        assert not any("engine_g" in name for name in imported(path)), path
    assert not any(name.startswith("selfx") for name in imported("scripts/recompute_from_logs.py"))

