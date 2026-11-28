"""Hypothesis strategy for small random instances (two machines, random assumptions)."""

from __future__ import annotations

from hypothesis import strategies as st

from selfx.mealy import Alphabet
from selfx.spec import (
    And,
    Assumption,
    Eq,
    Implies,
    Instance,
    Not,
    Or,
    Same,
    Steps,
    Top,
    inp,
    nxt,
    out,
    state,
)
from tests.strategies import machines

A_IN = Alphabet.of(c=(0, 1))
E_IN = Alphabet.of(c=(0, 1), e=(0, 1))
# The two output domains list the shared values in different orders on purpose.
A_OUT = Alphabet.of(o=(0, 1))
E_OUT = Alphabet.of(o=(1, 0, 2))


@st.composite
def formulas(draw, a_states, e_states):
    atoms = st.one_of(
        st.builds(Eq, st.just(inp("A", "c")), st.sampled_from((0, 1))),
        st.builds(Eq, st.just(inp("E", "c")), st.sampled_from((0, 1))),
        st.builds(Eq, st.just(inp("E", "e")), st.sampled_from((0, 1))),
        st.builds(Eq, st.just(out("A", "o")), st.sampled_from((0, 1))),
        st.builds(Eq, st.just(out("E", "o")), st.sampled_from((0, 1, 2))),
        st.builds(Eq, st.just(state("A")), st.sampled_from(a_states)),
        st.builds(Eq, st.just(nxt("A")), st.sampled_from(a_states)),
        st.builds(Eq, st.just(state("E")), st.sampled_from(e_states)),
        st.builds(Eq, st.just(nxt("E")), st.sampled_from(e_states)),
        st.just(Same(out("A", "o"), out("E", "o"))),
        st.just(Same(inp("A", "c"), inp("E", "c"))),
        st.just(Same(nxt("A"), nxt("E"))),
        st.just(Same(state("E"), nxt("A"))),
        st.just(Top()),
    )
    tree = st.recursive(
        atoms,
        lambda sub: st.one_of(
            st.builds(Not, sub),
            st.builds(lambda a, b: And((a, b)), sub, sub),
            st.builds(lambda a, b: Or((a, b)), sub, sub),
            st.builds(Implies, sub, sub),
        ),
        max_leaves=4,
    )
    return draw(tree)


steps = st.one_of(
    st.just(Steps()),
    st.builds(lambda t: Steps(t, t + 1), st.integers(0, 3)),
    st.builds(lambda lo, n: Steps(lo, lo + n), st.integers(0, 2), st.integers(0, 3)),
    st.builds(lambda lo: Steps(lo, None), st.integers(0, 3)),
    st.just(Steps(last_only=True)),
)


@st.composite
def instances(draw, max_hard: int = 3, max_soft: int = 4) -> Instance:
    a = draw(machines(name="A", max_states=3, inputs=A_IN, outputs=A_OUT))
    e = draw(machines(name="E", max_states=3, inputs=E_IN, outputs=E_OUT))
    assumptions = []
    for n in range(draw(st.integers(0, max_hard))):
        cls = draw(st.sampled_from(("A", "C")))
        f = draw(formulas(a.states, e.states))
        assumptions.append(Assumption(f"H{n}", cls, f, draw(steps)))
    for n in range(draw(st.integers(0, max_soft))):
        f = draw(formulas(a.states, e.states))
        assumptions.append(Assumption(f"S{n}", "E", f, draw(steps), draw(st.integers(1, 3))))
    return Instance("random", (("A", a), ("E", e)), tuple(assumptions))
