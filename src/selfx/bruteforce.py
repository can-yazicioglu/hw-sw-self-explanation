"""Brute force over all subsets of the soft assumptions (solver-free).

Gives the true set of minimal explanations of an instance at a bound. It is
exponential in the number of soft assumptions and meant as an oracle.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from itertools import combinations

from selfx import explicit
from selfx.spec import Instance

Checker = Callable[[Instance, int, Collection[str]], bool]


@dataclass(frozen=True)
class MinimalExplanations:
    """`hard_conflict` is True when no subset of the soft assumptions helps.
    Otherwise `sets` lists every minimal explanation. A consistent instance
    has exactly one minimal explanation, the empty set."""

    hard_conflict: bool
    sets: tuple[frozenset[str], ...]


def minimal_explanations(
    instance: Instance, k: int, checker: Checker = explicit.consistent
) -> MinimalExplanations:
    soft = sorted(a.name for a in instance.soft)
    if not checker(instance, k, soft):
        return MinimalExplanations(True, ())
    found: list[frozenset[str]] = []
    for size in range(len(soft) + 1):
        for subset in combinations(soft, size):
            candidate = frozenset(subset)
            if any(smaller <= candidate for smaller in found):
                continue  # a proper subset already restores consistency
            if checker(instance, k, candidate):
                found.append(candidate)
    return MinimalExplanations(False, tuple(found))


def is_explanation(
    instance: Instance, k: int, removed: Collection[str], checker: Checker = explicit.consistent
) -> bool:
    return checker(instance, k, removed)


def is_minimal(
    instance: Instance, k: int, removed: Collection[str], checker: Checker = explicit.consistent
) -> bool:
    removed = frozenset(removed)
    if not checker(instance, k, removed):
        return False
    return all(not checker(instance, k, removed - {name}) for name in removed)
