"""Hypothesis strategies for random machines (shared by several test files)."""

from __future__ import annotations

from hypothesis import strategies as st

from selfx.mealy import Alphabet, Mealy


@st.composite
def alphabets(draw, prefix: str, max_fields: int = 2, max_domain: int = 3) -> Alphabet:
    n = draw(st.integers(1, max_fields))
    fields = {}
    for f in range(n):
        size = draw(st.integers(1, max_domain))
        fields[f"{prefix}{f}"] = tuple(range(size))
    return Alphabet.of(**fields)


@st.composite
def machines(
    draw,
    name: str = "M",
    max_states: int = 4,
    inputs: Alphabet | None = None,
    outputs: Alphabet | None = None,
) -> Mealy:
    n = draw(st.integers(1, max_states))
    states = tuple(f"s{k}" for k in range(n))
    ins = inputs if inputs is not None else draw(alphabets("i"))
    outs = outputs if outputs is not None else draw(alphabets("o"))
    out_symbols = outs.symbols()
    delta, lam = {}, {}
    for s in states:
        for sym in ins.symbols():
            delta[(s, sym)] = draw(st.sampled_from(states))
            lam[(s, sym)] = draw(st.sampled_from(out_symbols))
    return Mealy(name, states, states[0], ins, outs, delta, lam)


def input_words(machine: Mealy, max_len: int = 6):
    return st.lists(st.sampled_from(machine.inputs.symbols()), max_size=max_len)
