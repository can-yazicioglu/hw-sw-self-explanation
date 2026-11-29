"""The question "is there an error-free run of length k from a composed state"
as an instance for engine S and the solver-free checkers.

Algorithm 1 of [1] answers a related question with a breadth-first search
that keeps one shortest path to each search state, so it misses runs that
visit a search state twice or reach one by a longer way. This module states
the question without that restriction, so that engine S (and `explicit`) can answer it: a joint run
of a's own model and a's belief, starting in the given states, in which no
output of a is err and no answer of the belief is err or none.

The coupling is written as hard assumptions of class C:

* the belief reads a's shared output in the same step (Definition 2),
* in the reading "fed", a register R holds the belief's answer of the step
  before (at step 0 the shared part of the requested input), and a reads the
  shared part of its input from R. In the reading "listing" that part is free.

Only machines and assumptions are used here. No code of engine G is used.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import replace

from selfx.mealy import ERR, NONE, Alphabet, Mealy, ModelError
from selfx.spec import Assumption, Eq, Instance, Not, Same, all_steps, inp, out


def register(name: str, values: Sequence[Hashable], first: Hashable) -> Mealy:
    """Outputs the value it stored in the step before (`first` at step 0)."""
    alphabet = Alphabet.of(v=tuple(values))
    return Mealy.from_function(
        name, tuple(values), first, alphabet, alphabet, lambda s, i: (i["v"], {"v": s})
    )


def instance(
    own: Mealy,
    belief: Mealy,
    shared_out: Sequence[str],
    start,
    reading: str,
    requested=None,
) -> Instance:
    s_a, s_b = start
    machines = [("A", replace(own, initial=s_a)), ("B", replace(belief, initial=s_b))]
    hard = []
    for f in shared_out:
        hard.append(
            Assumption(f"C.wire.{f}", "C", Same(inp("B", f), out("A", f)), all_steps(),
                       text=f"The belief reads a's output {f}.")
        )  # fmt: skip
    for f in own.outputs.names:
        if ERR in own.outputs.domain(f):
            hard.append(
                Assumption(f"C.a.{f}", "C", Not(Eq(out("A", f), ERR)), all_steps(),
                           text=f"a's output {f} is not err.")
            )  # fmt: skip
    for f in belief.outputs.names:
        for bad in (ERR, NONE):
            if bad in belief.outputs.domain(f):
                hard.append(
                    Assumption(f"C.b.{f}.{bad}", "C", Not(Eq(out("B", f), bad)), all_steps(),
                               text=f"The belief's answer {f} is not {bad}.")
                )  # fmt: skip
    if reading == "fed":
        if requested is None:
            raise ValueError("the reading 'fed' needs the requested input")
        for f in belief.outputs.names:
            first = requested[own.inputs.position(f)]
            if first not in belief.outputs.domain(f):
                raise ModelError(f"{first!r} is not a possible answer of the belief")
            role = f"R.{f}"
            machines.append((role, register(role, belief.outputs.domain(f), first)))
            hard.append(
                Assumption(f"C.store.{f}", "C", Same(inp(role, "v"), out("B", f)), all_steps(),
                           text=f"R stores the belief's answer {f}.")
            )  # fmt: skip
            hard.append(
                Assumption(f"C.feed.{f}", "C", Same(inp("A", f), out(role, "v")), all_steps(),
                           text=f"a reads {f} from R.")
            )  # fmt: skip
    elif reading != "listing":
        raise ValueError(f"unknown reading {reading!r}")
    return Instance(f"error-free run from {tuple(start)} ({reading})", tuple(machines), tuple(hard))
