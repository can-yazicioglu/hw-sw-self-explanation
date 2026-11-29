"""Solver-free oracle for engine G: what Algorithm 1 of [1] returns, computed
by another method.

Algorithm 1 is a breadth-first search with one visited set. Every search
state is enqueued once, together with a shortest path to it, and the search
returns the first dequeued entry whose path has length at least k. So it
returns (ok, pi) exactly when some search state lies at distance k from the
start, and pi is then a shortest path of length k. Otherwise it expands every
reachable search state and fails, with the reason "unknown" if one of them
has an input for which a's output contains no err and the belief's answer
contains none and no err (line 13 of Algorithm 1 is tested before line 15).

This module computes the distance layers directly, layer by layer, and checks
a returned path step by step. It shares no code with engine_g.py: it reads
the transition and output tables of the two machines and composes them
itself. A search state is the pair of states, and in the reading "fed" also
the pending shared input (see engine_g.py for the two readings).
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from itertools import product as cartesian

from selfx.mealy import ERR, NONE, Mealy, Symbol

Node = tuple[tuple[Hashable, Hashable], tuple | None]


def _root(own: Mealy, belief: Mealy, start, reading: str, requested) -> Node:
    if reading == "fed":
        pending = tuple(requested[own.inputs.position(f)] for f in belief.outputs.names)
        return (tuple(start), pending)
    return (tuple(start), None)


def _inputs(own: Mealy, belief: Mealy, node: Node, reading: str) -> list[Symbol]:
    if reading == "listing":
        return own.inputs.symbols()
    shared = belief.outputs.names
    others = [f for f in own.inputs.names if f not in shared]
    found = []
    for values in cartesian(*(own.inputs.domain(f) for f in others)):
        by_name = dict(zip(others, values, strict=True)) | dict(zip(shared, node[1], strict=True))
        found.append(tuple(by_name[f] for f in own.inputs.names))
    return found


def _move(
    own: Mealy, belief: Mealy, shared_out: Sequence[str], node: Node, symbol: Symbol, reading: str
) -> tuple[str, Node | None]:
    """'err', 'none' or 'valid', with the next search state if valid."""
    (sa, sb), _ = node
    out_a = own.lam[(sa, symbol)]
    to_b = tuple(out_a[own.outputs.position(f)] for f in shared_out)
    out_b = belief.lam[(sb, to_b)]
    if ERR in out_a or ERR in out_b:
        return "err", None
    if NONE in out_b:
        return "none", None
    states = (own.delta[(sa, symbol)], belief.delta[(sb, to_b)])
    return "valid", (states, out_b if reading == "fed" else None)


def layers(
    own: Mealy, belief: Mealy, shared_out: Sequence[str], start, reading: str, requested=None
) -> list[frozenset]:
    """Search states by distance from the start over valid transitions."""
    root = _root(own, belief, start, reading, requested)
    seen = {root}
    found = [frozenset({root})]
    while True:
        nxt = set()
        for node in found[-1]:
            for symbol in _inputs(own, belief, node, reading):
                kind, target = _move(own, belief, shared_out, node, symbol, reading)
                if kind == "valid" and target not in seen:
                    nxt.add(target)
        if not nxt:
            return found
        seen |= nxt
        found.append(frozenset(nxt))


def longest(
    own: Mealy, belief: Mealy, shared_out: Sequence[str], start, reading: str, requested=None
) -> int:
    """The largest horizon k for which Algorithm 1 returns a path."""
    return len(layers(own, belief, shared_out, start, reading, requested)) - 1


def expected(
    own: Mealy,
    belief: Mealy,
    shared_out: Sequence[str],
    start,
    k: int,
    reading: str,
    requested=None,
) -> tuple[str, str | None]:
    """(status, reason) that Algorithm 1 must return for horizon k."""
    found = layers(own, belief, shared_out, start, reading, requested)
    if len(found) > k:
        return "ok", None
    for layer in found:
        for node in layer:
            for symbol in _inputs(own, belief, node, reading):
                if _move(own, belief, shared_out, node, symbol, reading)[0] == "none":
                    return "fail", "unknown"
    return "fail", "noPath"


def walk_exists(
    own: Mealy,
    belief: Mealy,
    shared_out: Sequence[str],
    start,
    k: int,
    reading: str,
    requested=None,
) -> bool:
    """Is there an error-free run of length k, revisits allowed? The same
    question that `pathcheck` poses to engine S, answered here without a
    solver: the set of search states reachable in exactly j valid steps,
    for j = 0 .. k."""
    current = {_root(own, belief, start, reading, requested)}
    for _ in range(k):
        current = {
            target
            for node in current
            for symbol in _inputs(own, belief, node, reading)
            for kind, target in [_move(own, belief, shared_out, node, symbol, reading)]
            if kind == "valid"
        }
        if not current:
            return False
    return True


def check_path(
    own: Mealy,
    belief: Mealy,
    shared_out: Sequence[str],
    start,
    k: int,
    reading: str,
    requested,
    path: Sequence[Symbol],
) -> list[str]:
    """Problems of a path returned for horizon k: a wrong length, an input that
    is not a candidate, an invalid step, or a step that leaves the distance
    layer (then the path is not a shortest one). Empty means the path is right."""
    found = layers(own, belief, shared_out, start, reading, requested)
    if len(path) != k:
        return [f"length {len(path)}, expected {k}"]
    node = _root(own, belief, start, reading, requested)
    for j, symbol in enumerate(path):
        if tuple(symbol) not in _inputs(own, belief, node, reading):
            return [f"step {j}: {symbol} is not a candidate input"]
        kind, node = _move(own, belief, shared_out, node, tuple(symbol), reading)
        if kind != "valid":
            return [f"step {j}: the transition is {kind}"]
        if j + 1 >= len(found) or node not in found[j + 1]:
            return [f"step {j}: the path is not a shortest one"]
    return []
