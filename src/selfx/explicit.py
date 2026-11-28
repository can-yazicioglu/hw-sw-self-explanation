"""Solver-free checks: replay, a trace enumerator and layered reachability.

Nothing in this module imports a solver or shares code with engine S. It is
the independent oracle for the question "is this instance consistent at bound
k", and it validates every run that engine S returns.

Two search strategies answer the consistency question:

* `enumerate_traces` tries every joint input sequence of length k, simulates
  the machines and evaluates the assumptions on the finished trace. It is the
  definition written as code and is only usable for small instances.
* `layered` moves through the steps one at a time and keeps the set of joint
  states that are reachable under the assumptions. This is correct because
  every assumption constrains single steps (see `spec.Steps`), so whether a
  step is allowed depends only on the step number, the joint state and the
  joint input.

Both use the same formula evaluator `holds`.
"""

from __future__ import annotations

from collections.abc import Collection, Hashable, Mapping, Sequence
from dataclasses import dataclass
from itertools import product as cartesian

from selfx.mealy import State, Symbol
from selfx.spec import And, Eq, Formula, Implies, Instance, Not, Or, Ref, Same, Top


class TooLarge(RuntimeError):
    """The trace enumerator refuses instances with too many joint input sequences."""


@dataclass
class JointRun:
    """Inputs, states and outputs of every machine over k steps."""

    k: int
    inputs: dict[str, tuple[Symbol, ...]]
    states: dict[str, tuple[State, ...]]
    outputs: dict[str, tuple[Symbol, ...]]


def replay(instance: Instance, inputs: Mapping[str, Sequence[Symbol]]) -> JointRun:
    """Simulate every machine on its input word. All words must have equal length."""
    lengths = {len(word) for word in inputs.values()}
    if len(lengths) != 1 or set(inputs) != {role for role, _ in instance.machines}:
        raise ValueError("need one input word per machine, all of the same length")
    run = JointRun(lengths.pop(), {}, {}, {})
    for role, machine in instance.machines:
        single = machine.simulate(list(inputs[role]))
        run.inputs[role] = single.inputs
        run.states[role] = single.states
        run.outputs[role] = single.outputs
    return run


def value_at(instance: Instance, run: JointRun, ref: Ref, t: int) -> Hashable:
    machine = instance.machine(ref.machine)
    if ref.kind == "state":
        return run.states[ref.machine][t]
    if ref.kind == "next":
        return run.states[ref.machine][t + 1]
    if ref.kind == "in":
        return run.inputs[ref.machine][t][machine.inputs.position(ref.field)]
    return run.outputs[ref.machine][t][machine.outputs.position(ref.field)]


def holds(formula: Formula, lookup) -> bool:
    """Evaluate a step formula. `lookup(ref)` returns the value of a reference."""
    if isinstance(formula, Top):
        return True
    if isinstance(formula, Eq):
        return lookup(formula.ref) == formula.value
    if isinstance(formula, Same):
        return lookup(formula.left) == lookup(formula.right)
    if isinstance(formula, Not):
        return not holds(formula.arg, lookup)
    if isinstance(formula, And):
        return all(holds(g, lookup) for g in formula.args)
    if isinstance(formula, Or):
        return any(holds(g, lookup) for g in formula.args)
    if isinstance(formula, Implies):
        return (not holds(formula.left, lookup)) or holds(formula.right, lookup)
    raise TypeError(f"not a formula: {formula!r}")


def violated(instance: Instance, run: JointRun, without: Collection[str] = ()) -> list[str]:
    """Names of the assumptions (not in `without`) that the run breaks."""
    broken = []
    for a in instance.assumptions:
        if a.name in without:
            continue
        for t in a.steps.resolve(run.k):
            if not holds(a.formula, lambda ref, t=t: value_at(instance, run, ref, t)):
                broken.append(a.name)
                break
    return broken


def enumerate_traces(
    instance: Instance, k: int, without: Collection[str] = (), limit: int = 300_000
) -> JointRun | None:
    """Try every joint input sequence. Return a run that satisfies all
    assumptions outside `without`, or None if there is none."""
    alphabets = [machine.inputs.symbols() for _, machine in instance.machines]
    total = 1
    for symbols in alphabets:
        total *= len(symbols) ** k
    if total > limit:
        raise TooLarge(f"{total} joint input sequences exceed the limit of {limit}")
    roles = [role for role, _ in instance.machines]
    words = [list(cartesian(symbols, repeat=k)) for symbols in alphabets]
    for choice in cartesian(*words):
        run = replay(instance, dict(zip(roles, choice, strict=True)))
        if not violated(instance, run, without):
            return run
    return None


def layered(instance: Instance, k: int, without: Collection[str] = ()) -> JointRun | None:
    """Step-by-step reachability under the assumptions. Same answer as
    `enumerate_traces`, in time linear in k."""
    roles = [role for role, _ in instance.machines]
    machines = [machine for _, machine in instance.machines]
    positions = {role: n for n, role in enumerate(roles)}
    joint_inputs = list(cartesian(*(m.inputs.symbols() for m in machines)))
    active: list[list[Formula]] = [[] for _ in range(k)]
    for a in instance.assumptions:
        if a.name in without:
            continue
        for t in a.steps.resolve(k):
            active[t].append(a.formula)

    start = tuple(m.initial for m in machines)
    layers: list[dict[tuple, tuple | None]] = [{start: None}]
    for t in range(k):
        nxt: dict[tuple, tuple | None] = {}
        for joint in layers[t]:
            for symbols in joint_inputs:
                steps = [m.step(q, s) for m, q, s in zip(machines, joint, symbols, strict=True)]

                def lookup(ref: Ref, joint=joint, symbols=symbols, steps=steps) -> Hashable:
                    n = positions[ref.machine]
                    if ref.kind == "state":
                        return joint[n]
                    if ref.kind == "next":
                        return steps[n][0]
                    if ref.kind == "in":
                        return symbols[n][machines[n].inputs.position(ref.field)]
                    return steps[n][1][machines[n].outputs.position(ref.field)]

                if all(holds(f, lookup) for f in active[t]):
                    target = tuple(step[0] for step in steps)
                    if target not in nxt:
                        nxt[target] = (joint, symbols)
        if not nxt:
            return None
        layers.append(nxt)

    # Walk back from any state of the last layer to rebuild the inputs.
    joint = next(iter(layers[k]))
    words: list[list[Symbol]] = [[] for _ in machines]
    for t in range(k, 0, -1):
        joint, symbols = layers[t][joint]
        for n, symbol in enumerate(symbols):
            words[n].append(symbol)
    inputs = {role: tuple(reversed(words[n])) for n, role in enumerate(roles)}
    return replay(instance, inputs)


def consistent(instance: Instance, k: int, without: Collection[str] = ()) -> bool:
    return layered(instance, k, without) is not None
