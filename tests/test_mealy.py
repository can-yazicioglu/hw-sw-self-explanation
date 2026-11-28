"""Phase 1 tests: hand-worked examples and properties of random machines."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from selfx.mealy import Alphabet, Mealy, ModelError, product, run_feedback, series_feedback
from tests import handworked as hw
from tests.strategies import alphabets, input_words, machines

# -- hand-worked ---------------------------------------------------------------


def test_toggle_by_hand():
    hw.check_toggle(hw.toggle())


def test_wrong_transition_is_caught():
    with pytest.raises(AssertionError):
        hw.check_toggle(hw.toggle(wrong_transition=True))


def test_series_composition_by_hand():
    hw.check_series(hw.requester(), hw.server())


def test_product_by_hand():
    hw.check_product(hw.toggle(), hw.server())


def test_err_completion_by_hand():
    hw.check_door(hw.door())


# -- validation ----------------------------------------------------------------


def test_alphabet_rejects_bad_input():
    with pytest.raises(ModelError):
        Alphabet(())
    with pytest.raises(ModelError):
        Alphabet.of(a=())
    with pytest.raises(ModelError):
        Alphabet.of(a=(1, 1))
    ab = Alphabet.of(a=(0, 1), b=("x",))
    assert ab.symbols() == [(0, "x"), (1, "x")]
    assert ab.size() == 2
    assert ab.sym(a=1, b="x") == (1, "x")
    with pytest.raises(ModelError):
        ab.sym(a=2, b="x")
    with pytest.raises(ModelError):
        ab.sym(a=1)
    with pytest.raises(ModelError):
        ab.check((1,))


def test_machine_rejects_broken_tables():
    good = hw.toggle()
    # delta not total
    partial = {k: v for k, v in good.delta.items() if k != ("odd", (1,))}
    with pytest.raises(ModelError):
        Mealy("T", good.states, "even", hw.X, hw.Y, partial, good.lam)
    # target is not a state
    broken = dict(good.delta)
    broken[("odd", (1,))] = "nowhere"
    with pytest.raises(ModelError):
        Mealy("T", good.states, "even", hw.X, hw.Y, broken, good.lam)
    # output outside the alphabet
    bad_out = dict(good.lam)
    bad_out[("odd", (1,))] = ("boom",)
    with pytest.raises(ModelError):
        Mealy("T", good.states, "even", hw.X, hw.Y, good.delta, bad_out)
    # unknown initial state
    with pytest.raises(ModelError):
        Mealy("T", good.states, "start", hw.X, hw.Y, good.delta, good.lam)
    # duplicate states
    with pytest.raises(ModelError):
        Mealy("T", ("even", "even"), "even", hw.X, hw.Y, good.delta, good.lam)
    with pytest.raises(ModelError):
        good.simulate([(7,)])


def test_series_rejects_mismatched_alphabets():
    with pytest.raises(ModelError):
        series_feedback(hw.requester(), hw.toggle(), shared_out=("req",))


def test_dot_export_lists_every_state_and_hides_err():
    dot = hw.door().to_dot()
    assert dot.startswith('digraph "door"')
    assert dot.count('[label="closed"]') == 1 and dot.count('[label="opened"]') == 1
    assert "err" in dot
    hidden = hw.door().to_dot(hide_output=("err",))
    assert "err" not in hidden
    assert "open / ok" in hidden and "close / ok" in hidden


# -- properties of random machines --------------------------------------------


@settings(max_examples=150, deadline=None)
@given(st.data())
def test_simulation_is_prefix_closed(data):
    m = data.draw(machines())
    u = data.draw(input_words(m))
    v = data.draw(input_words(m))
    whole = m.simulate(u + v)
    first = m.simulate(u)
    assert whole.states[: len(u) + 1] == first.states
    assert whole.outputs[: len(u)] == first.outputs
    # Continuing from the state reached after u gives the rest.
    rest = m.simulate(v, start=first.states[-1])
    assert whole.states[len(u) :] == rest.states
    assert whole.outputs[len(u) :] == rest.outputs
    assert len(whole.states) == len(whole.outputs) + 1
    assert set(whole.states) <= m.reachable()


@settings(max_examples=100, deadline=None)
@given(st.data())
def test_product_runs_both_machines_side_by_side(data):
    m1 = data.draw(machines(name="P"))
    m2 = data.draw(machines(name="Q"))
    prod = product(m1, m2)
    assert len(prod.states) == len(m1.states) * len(m2.states)
    assert prod.inputs.size() == m1.inputs.size() * m2.inputs.size()
    u1 = data.draw(input_words(m1, max_len=5))
    u2 = data.draw(
        st.lists(st.sampled_from(m2.inputs.symbols()), min_size=len(u1), max_size=len(u1))
    )
    joint = prod.simulate([a + b for a, b in zip(u1, u2, strict=True)])
    r1, r2 = m1.simulate(u1), m2.simulate(u2)
    assert joint.states == tuple(zip(r1.states, r2.states, strict=True))
    assert joint.outputs == tuple(a + b for a, b in zip(r1.outputs, r2.outputs, strict=True))


@settings(max_examples=100, deadline=None)
@given(st.data())
def test_series_composition_matches_step_by_step_cosimulation(data):
    # M1: inputs (ext, sh), outputs (led, req). M2: input req, output with the
    # same domain as M1's shared input, so the loop can be closed.
    sh_dom = tuple(range(data.draw(st.integers(1, 3))))
    req_dom = tuple(range(data.draw(st.integers(1, 3))))
    in1 = Alphabet.of(ext=tuple(range(data.draw(st.integers(1, 3)))), sh=sh_dom)
    out1 = Alphabet.of(led=tuple(range(data.draw(st.integers(1, 2)))), req=req_dom)
    m1 = data.draw(machines(name="A", inputs=in1, outputs=out1))
    m2 = data.draw(
        machines(name="B", inputs=Alphabet.of(req=req_dom), outputs=Alphabet.of(back=sh_dom))
    )
    comp = series_feedback(m1, m2, shared_out=("req",))
    ext = data.draw(st.lists(st.sampled_from(in1.domain("ext")), max_size=6))
    first = data.draw(st.sampled_from(sh_dom))
    run = run_feedback(comp, [{"ext": e} for e in ext], {"sh": first}, {"sh": "back"})
    # Independent co-simulation with the two machines only.
    s1, s2, sh = m1.initial, m2.initial, first
    for t, e in enumerate(ext):
        assert run.states[t] == (s1, s2)
        o1 = m1.lam[(s1, (e, sh))]
        n1 = m1.delta[(s1, (e, sh))]
        req = (o1[1],)
        o2 = m2.lam[(s2, req)]
        n2 = m2.delta[(s2, req)]
        assert run.inputs[t] == (e, sh)
        assert run.outputs[t] == (o1[0], o2[0])
        s1, s2, sh = n1, n2, o2[0]
    assert run.states[-1] == (s1, s2)


@settings(max_examples=60, deadline=None)
@given(st.data())
def test_from_function_and_from_partial_give_total_tables(data):
    ins = data.draw(alphabets("i"))
    outs = Alphabet.of(o=("a", "b", "err"))
    m = data.draw(machines(inputs=ins, outputs=outs))
    # Rebuild through from_function: identical tables.
    rebuilt = Mealy.from_function(
        m.name,
        m.states,
        m.initial,
        ins,
        outs,
        lambda s, i: (m.delta[(s, ins.sym(**i))], outs.as_dict(m.lam[(s, ins.sym(**i))])),
    )
    assert rebuilt == m
    # Drop a random subset of entries and complete with err self-loops.
    keys = sorted(m.delta, key=repr)
    kept = data.draw(st.lists(st.sampled_from(keys), unique=True, max_size=len(keys)))
    partial = {k: (m.delta[k], m.lam[k]) for k in kept}
    completed = Mealy.from_partial(m.name, m.states, m.initial, ins, outs, partial, ("err",))
    for k in keys:
        if k in partial:
            assert (completed.delta[k], completed.lam[k]) == partial[k]
        else:
            assert completed.delta[k] == k[0] and completed.lam[k] == ("err",)
