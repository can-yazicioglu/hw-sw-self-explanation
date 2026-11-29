"""Deterministic, input-complete Mealy machines with structured alphabets.

A Mealy machine is M = (S, s0, Sigma, Omega, delta, lambda) with total
functions delta: S x Sigma -> S and lambda: S x Sigma -> Omega (Definition 1
of [1], and the tuple of [3]).

Alphabets here are products of named fields with finite domains, so a symbol
is a tuple with one value per field. A plain alphabet is the special case of
one field. Structured alphabets are what both papers use informally: [1]
splits inputs and outputs into an external and a shared part, and the
assumptions of [3] talk about single quantities such as the wind speed.

This module contains no solver code.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import product as cartesian

Symbol = tuple[Hashable, ...]
State = Hashable

ERR = "err"  # output of an inadmissible input ([1], Sec. III-B)
NONE = "none"  # output of unknown behaviour in a belief model ([1], Sec. III-B)


class ModelError(ValueError):
    """Raised when a machine or alphabet is not well formed."""


@dataclass(frozen=True)
class Alphabet:
    """A finite alphabet: the product of named fields with finite domains."""

    fields: tuple[tuple[str, tuple[Hashable, ...]], ...]

    def __post_init__(self) -> None:
        names = [name for name, _ in self.fields]
        if not names:
            raise ModelError("an alphabet needs at least one field")
        if len(set(names)) != len(names):
            raise ModelError(f"duplicate field names: {names}")
        for name, domain in self.fields:
            if not domain:
                raise ModelError(f"field '{name}' has an empty domain")
            if len(set(domain)) != len(domain):
                raise ModelError(f"field '{name}' has duplicate values")

    @staticmethod
    def of(**fields: Iterable[Hashable]) -> Alphabet:
        """Alphabet.of(op=("idle", "write"), cts=(0, 1))"""
        return Alphabet(tuple((name, tuple(domain)) for name, domain in fields.items()))

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.fields)

    def domain(self, field: str) -> tuple[Hashable, ...]:
        for name, domain in self.fields:
            if name == field:
                return domain
        raise ModelError(f"no field '{field}' in alphabet {self.names}")

    def position(self, field: str) -> int:
        try:
            return self.names.index(field)
        except ValueError:
            raise ModelError(f"no field '{field}' in alphabet {self.names}") from None

    def symbols(self) -> list[Symbol]:
        """All symbols, in a fixed order (first field varies slowest)."""
        return [tuple(values) for values in cartesian(*(domain for _, domain in self.fields))]

    def sym(self, **values: Hashable) -> Symbol:
        """Build a symbol from field values and check it."""
        if set(values) != set(self.names):
            raise ModelError(f"expected fields {self.names}, got {tuple(values)}")
        symbol = tuple(values[name] for name in self.names)
        self.check(symbol)
        return symbol

    def check(self, symbol: Symbol) -> None:
        if not isinstance(symbol, tuple) or len(symbol) != len(self.fields):
            raise ModelError(f"symbol {symbol!r} does not fit fields {self.names}")
        for value, (name, domain) in zip(symbol, self.fields, strict=True):
            if value not in domain:
                raise ModelError(f"value {value!r} is not in the domain of '{name}'")

    def as_dict(self, symbol: Symbol) -> dict[str, Hashable]:
        return dict(zip(self.names, symbol, strict=True))

    def size(self) -> int:
        n = 1
        for _, domain in self.fields:
            n *= len(domain)
        return n


@dataclass(frozen=True)
class Run:
    """The result of simulating k inputs: k+1 states and k outputs."""

    states: tuple[State, ...]
    inputs: tuple[Symbol, ...]
    outputs: tuple[Symbol, ...]


@dataclass(frozen=True)
class Mealy:
    """A deterministic, input-complete Mealy machine."""

    name: str
    states: tuple[State, ...]
    initial: State
    inputs: Alphabet
    outputs: Alphabet
    delta: Mapping[tuple[State, Symbol], State]
    lam: Mapping[tuple[State, Symbol], Symbol]

    def __post_init__(self) -> None:
        self.validate()

    # -- construction -----------------------------------------------------

    @staticmethod
    def from_function(
        name: str,
        states: Sequence[State],
        initial: State,
        inputs: Alphabet,
        outputs: Alphabet,
        step: Callable[[State, dict[str, Hashable]], tuple[State, dict[str, Hashable]]],
    ) -> Mealy:
        """Tabulate `step(state, input_fields) -> (next_state, output_fields)`."""
        delta: dict[tuple[State, Symbol], State] = {}
        lam: dict[tuple[State, Symbol], Symbol] = {}
        for state in states:
            for symbol in inputs.symbols():
                nxt, out = step(state, inputs.as_dict(symbol))
                delta[(state, symbol)] = nxt
                lam[(state, symbol)] = outputs.sym(**out)
        return Mealy(name, tuple(states), initial, inputs, outputs, delta, lam)

    @staticmethod
    def from_partial(
        name: str,
        states: Sequence[State],
        initial: State,
        inputs: Alphabet,
        outputs: Alphabet,
        transitions: Mapping[tuple[State, Symbol], tuple[State, Symbol]],
        default_output: Symbol,
    ) -> Mealy:
        """Complete a partial transition table with self-loops.

        Every (state, input) pair that is not listed becomes a self-loop with
        `default_output`. With the output `err` this is the input completion
        of [1], Sec. III-B, and with `none` it is an unknown belief entry.
        """
        delta: dict[tuple[State, Symbol], State] = {}
        lam: dict[tuple[State, Symbol], Symbol] = {}
        for key in transitions:
            if key[0] not in states:
                raise ModelError(f"{name}: transition from unknown state {key[0]!r}")
            inputs.check(key[1])
        for state in states:
            for symbol in inputs.symbols():
                nxt, out = transitions.get((state, symbol), (state, default_output))
                delta[(state, symbol)] = nxt
                lam[(state, symbol)] = out
        return Mealy(name, tuple(states), initial, inputs, outputs, delta, lam)

    # -- validation -------------------------------------------------------

    def validate(self) -> None:
        if not self.states:
            raise ModelError(f"{self.name}: the state set is empty")
        if len(set(self.states)) != len(self.states):
            raise ModelError(f"{self.name}: duplicate states")
        if self.initial not in self.states:
            raise ModelError(f"{self.name}: initial state {self.initial!r} is not a state")
        expected = {(s, i) for s in self.states for i in self.inputs.symbols()}
        for table, label in ((self.delta, "delta"), (self.lam, "lambda")):
            keys = set(table)
            if keys != expected:
                missing = sorted(map(repr, expected - keys))[:3]
                extra = sorted(map(repr, keys - expected))[:3]
                raise ModelError(
                    f"{self.name}: {label} is not a total function on S x Sigma "
                    f"(missing {missing}, unexpected {extra})"
                )
        state_set = set(self.states)
        for key, target in self.delta.items():
            if target not in state_set:
                raise ModelError(f"{self.name}: delta{key!r} = {target!r} is not a state")
        for symbol in self.lam.values():
            self.outputs.check(symbol)

    # -- behaviour --------------------------------------------------------

    def step(self, state: State, symbol: Symbol) -> tuple[State, Symbol]:
        return self.delta[(state, symbol)], self.lam[(state, symbol)]

    def simulate(self, inputs: Sequence[Symbol], start: State | None = None) -> Run:
        state = self.initial if start is None else start
        if state not in self.states:
            raise ModelError(f"{self.name}: {state!r} is not a state")
        states = [state]
        outputs = []
        for symbol in inputs:
            self.inputs.check(symbol)
            state, out = self.step(state, symbol)
            states.append(state)
            outputs.append(out)
        return Run(tuple(states), tuple(inputs), tuple(outputs))

    def reachable(self) -> set[State]:
        seen = {self.initial}
        frontier = [self.initial]
        symbols = self.inputs.symbols()
        while frontier:
            state = frontier.pop()
            for symbol in symbols:
                nxt = self.delta[(state, symbol)]
                if nxt not in seen:
                    seen.add(nxt)
                    frontier.append(nxt)
        return seen

    # -- export -----------------------------------------------------------

    def to_dot(self, hide_output: Symbol | None = None) -> str:
        """Graphviz text. Parallel edges are merged. `hide_output` drops edges
        with that output (used to hide `err` self-loops, as the figures in [1] do)."""
        ids = {state: f"q{n}" for n, state in enumerate(self.states)}
        lines = [f'digraph "{self.name}" {{', "  rankdir=LR;", "  node [shape=circle];"]
        lines.append('  __start [shape=point, label=""];')
        for state in self.states:
            lines.append(f'  {ids[state]} [label="{_label(state)}"];')
        lines.append(f"  __start -> {ids[self.initial]};")
        edges: dict[tuple[State, State], list[str]] = {}
        for state in self.states:
            for symbol in self.inputs.symbols():
                out = self.lam[(state, symbol)]
                if hide_output is not None and out == hide_output:
                    continue
                key = (state, self.delta[(state, symbol)])
                edges.setdefault(key, []).append(f"{_label(symbol)} / {_label(out)}")
        for (src, dst), labels in edges.items():
            text = "\\n".join(labels)
            lines.append(f'  {ids[src]} -> {ids[dst]} [label="{text}"];')
        lines.append("}")
        return "\n".join(lines) + "\n"


def _label(value: object) -> str:
    if isinstance(value, tuple):
        return ",".join(str(v) for v in value)
    return str(value)


# -- compositions -------------------------------------------------------------


def product(m1: Mealy, m2: Mealy, name: str | None = None) -> Mealy:
    """Synchronous product without any wiring.

    This is the composition of [3] (Eq. 4): the joint unrolling is simply the
    conjunction of both unrollings, and the coupling between the machines is
    left to the connectivity assumptions. Field names get the prefix of the
    machine name, for example "A.cmd".
    """
    inputs = Alphabet(_prefixed(m1) + _prefixed(m2))
    outputs = Alphabet(_prefixed(m1, out=True) + _prefixed(m2, out=True))
    n1 = len(m1.inputs.fields)
    states = tuple((s1, s2) for s1 in m1.states for s2 in m2.states)
    delta: dict[tuple[State, Symbol], State] = {}
    lam: dict[tuple[State, Symbol], Symbol] = {}
    for s1, s2 in states:
        for symbol in inputs.symbols():
            i1, i2 = symbol[:n1], symbol[n1:]
            delta[((s1, s2), symbol)] = (m1.delta[(s1, i1)], m2.delta[(s2, i2)])
            lam[((s1, s2), symbol)] = m1.lam[(s1, i1)] + m2.lam[(s2, i2)]
    return Mealy(
        name or f"{m1.name}x{m2.name}",
        states,
        (m1.initial, m2.initial),
        inputs,
        outputs,
        delta,
        lam,
    )


def _prefixed(m: Mealy, out: bool = False) -> tuple[tuple[str, tuple[Hashable, ...]], ...]:
    alphabet = m.outputs if out else m.inputs
    return tuple((f"{m.name}.{name}", domain) for name, domain in alphabet.fields)


def series_feedback(
    m1: Mealy, m2: Mealy, shared_out: Sequence[str], name: str | None = None
) -> Mealy:
    """Series composition with feedback loop, Definition 2 of [1].

    `shared_out` names the output fields of m1 that form its shared output.
    They must be exactly the input fields of m2, in order and with the same
    domains. The remaining output fields of m1 are its external output.

    For a state (s1, s2) and an input i of m1:
        (o1_external, o1_shared) = lambda1(s1, i)
        o2 = lambda2(s2, o1_shared)
        delta((s1, s2), i)  = (delta1(s1, i), delta2(s2, o1_shared))
        lambda((s1, s2), i) = (o1_external, o2)

    The composed input alphabet is the input alphabet of m1. Feeding o2 back as
    the shared part of the next input is done by `run_feedback`, because the
    definition leaves the composed machine's input alphabet unchanged.
    """
    shared = tuple(shared_out)
    shared_fields = tuple((f, m1.outputs.domain(f)) for f in shared)
    if shared_fields != m2.inputs.fields:
        raise ModelError(
            f"shared output of {m1.name} {shared_fields} does not match "
            f"the input alphabet of {m2.name} {m2.inputs.fields}"
        )
    shared_pos = [m1.outputs.position(f) for f in shared]
    ext_fields = tuple(f for f in m1.outputs.fields if f[0] not in shared)
    ext_pos = [m1.outputs.position(f) for f, _ in ext_fields]
    clash = {f for f, _ in ext_fields} & set(m2.outputs.names)
    if clash:
        raise ModelError(f"output field names clash: {sorted(clash)}")
    outputs = Alphabet(ext_fields + m2.outputs.fields)
    states = tuple((s1, s2) for s1 in m1.states for s2 in m2.states)
    delta: dict[tuple[State, Symbol], State] = {}
    lam: dict[tuple[State, Symbol], Symbol] = {}
    for s1, s2 in states:
        for symbol in m1.inputs.symbols():
            o1 = m1.lam[(s1, symbol)]
            o1_shared = tuple(o1[p] for p in shared_pos)
            o1_ext = tuple(o1[p] for p in ext_pos)
            delta[((s1, s2), symbol)] = (m1.delta[(s1, symbol)], m2.delta[(s2, o1_shared)])
            lam[((s1, s2), symbol)] = o1_ext + m2.lam[(s2, o1_shared)]
    return Mealy(
        name or f"{m1.name};{m2.name}",
        states,
        (m1.initial, m2.initial),
        m1.inputs,
        outputs,
        delta,
        lam,
    )


def run_feedback(
    composed: Mealy,
    external_inputs: Sequence[Mapping[str, Hashable]],
    first_shared: Mapping[str, Hashable],
    feedback: Mapping[str, str],
) -> Run:
    """Simulate a series composition and close the feedback loop.

    `feedback` maps an input field of the composition to the output field
    whose value it receives in the next step (in Definition 2 of [1] the output
    of the second machine becomes the new shared input). `first_shared` gives those input fields for
    step 0. `external_inputs` gives the remaining input fields for each step.
    """
    state = composed.initial
    shared = dict(first_shared)
    states, inputs, outputs = [state], [], []
    for external in external_inputs:
        symbol = composed.inputs.sym(**external, **shared)
        state, out = composed.step(state, symbol)
        out_fields = composed.outputs.as_dict(out)
        shared = {in_field: out_fields[out_field] for in_field, out_field in feedback.items()}
        states.append(state)
        inputs.append(symbol)
        outputs.append(out)
    return Run(tuple(states), tuple(inputs), tuple(outputs))
