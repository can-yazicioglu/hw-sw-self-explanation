"""Problem description shared by all engines and oracles: data only.

An instance has named Mealy machines and a list of assumptions. An assumption
is a formula about one step together with the range of steps where it must
hold. The formula tree below is plain data. Every engine and every oracle has
its own interpreter for it, so that they share a description of the scenario
and nothing else.

Roles and classes follow [3], Sec. IV: assumptions of class "A" (addressee's
expectations) and "C" (connectivity, including the explanation target) are
hard, assumptions of class "E" (explainer's conditions) are soft and carry a
weight.
"""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass, field

from selfx.mealy import Mealy, ModelError

# -- references to values at one step ------------------------------------------

KINDS = ("in", "out", "state", "next")


@dataclass(frozen=True)
class Ref:
    """A value of one machine at the current step.

    kind "in" / "out": the input or output field `field` at this step.
    kind "state": the state before this step. kind "next": the state after it.
    """

    machine: str
    kind: str
    field: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ModelError(f"unknown reference kind {self.kind!r}")
        if (self.kind in ("in", "out")) != (self.field is not None):
            raise ModelError("'in' and 'out' references need a field, state references have none")


def inp(machine: str, field_name: str) -> Ref:
    return Ref(machine, "in", field_name)


def out(machine: str, field_name: str) -> Ref:
    return Ref(machine, "out", field_name)


def state(machine: str) -> Ref:
    return Ref(machine, "state")


def nxt(machine: str) -> Ref:
    return Ref(machine, "next")


# -- formulas about one step ----------------------------------------------------


@dataclass(frozen=True)
class Eq:
    """The referenced value equals a constant."""

    ref: Ref
    value: Hashable


@dataclass(frozen=True)
class Same:
    """Two referenced values are equal."""

    left: Ref
    right: Ref


@dataclass(frozen=True)
class Not:
    arg: Formula


@dataclass(frozen=True)
class And:
    args: tuple[Formula, ...]


@dataclass(frozen=True)
class Or:
    args: tuple[Formula, ...]


@dataclass(frozen=True)
class Implies:
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Top:
    """The formula that is always true."""


Formula = Eq | Same | Not | And | Or | Implies | Top

# -- step ranges ----------------------------------------------------------------


@dataclass(frozen=True)
class Steps:
    """Which steps 0 .. k-1 an assumption constrains.

    all_steps(): every step. at(t): step t only. between(lo, hi): lo <= t < hi.
    last(): step k-1. A step outside 0 .. k-1 constrains nothing at that bound.
    """

    lo: int = 0
    hi: int | None = None  # None means "up to the bound"
    last_only: bool = False

    def resolve(self, k: int) -> range:
        if self.last_only:
            return range(k - 1, k) if k >= 1 else range(0)
        hi = k if self.hi is None else min(self.hi, k)
        return range(max(self.lo, 0), max(hi, 0))


def all_steps() -> Steps:
    return Steps()


def at(t: int) -> Steps:
    return Steps(t, t + 1)


def between(lo: int, hi: int) -> Steps:
    return Steps(lo, hi)


def from_step(lo: int) -> Steps:
    return Steps(lo, None)


def last() -> Steps:
    return Steps(last_only=True)


# -- assumptions and instances ---------------------------------------------------

CLASSES = ("A", "C", "E")


@dataclass(frozen=True)
class Assumption:
    name: str
    cls: str  # "A", "C" or "E"
    formula: Formula
    steps: Steps = field(default_factory=Steps)
    weight: int = 1  # used for soft assumptions only
    text: str = ""  # what the assumption says, for reports

    def __post_init__(self) -> None:
        if self.cls not in CLASSES:
            raise ModelError(f"assumption {self.name}: unknown class {self.cls!r}")
        if self.weight < 0:
            raise ModelError(f"assumption {self.name}: negative weight")

    @property
    def soft(self) -> bool:
        return self.cls == "E"


@dataclass(frozen=True)
class Instance:
    """Machines (in a fixed order) and assumptions."""

    name: str
    machines: tuple[tuple[str, Mealy], ...]
    assumptions: tuple[Assumption, ...]

    def __post_init__(self) -> None:
        names = [a.name for a in self.assumptions]
        if len(set(names)) != len(names):
            raise ModelError(f"{self.name}: duplicate assumption names")
        roles = [r for r, _ in self.machines]
        if len(set(roles)) != len(roles):
            raise ModelError(f"{self.name}: duplicate machine names")
        for a in self.assumptions:
            for ref in refs_of(a.formula):
                self._check_ref(a.name, ref)
            for ref, value in constants_of(a.formula):
                self._check_value(a.name, ref, value)
            for left, right in pairs_of(a.formula):
                if set(self.domain(left)).isdisjoint(self.domain(right)):
                    raise ModelError(f"{a.name}: compared values can never be equal")

    def machine(self, role: str) -> Mealy:
        for r, m in self.machines:
            if r == role:
                return m
        raise ModelError(f"{self.name}: no machine named {role!r}")

    def domain(self, ref: Ref) -> tuple[Hashable, ...]:
        m = self.machine(ref.machine)
        if ref.kind == "in":
            return m.inputs.domain(ref.field)
        if ref.kind == "out":
            return m.outputs.domain(ref.field)
        return m.states

    def _check_ref(self, owner: str, ref: Ref) -> None:
        try:
            self.domain(ref)
        except ModelError as exc:
            raise ModelError(f"assumption {owner}: {exc}") from None

    def _check_value(self, owner: str, ref: Ref, value: Hashable) -> None:
        if value not in self.domain(ref):
            raise ModelError(f"assumption {owner}: {value!r} is not a possible value of {ref}")

    @property
    def soft(self) -> tuple[Assumption, ...]:
        return tuple(a for a in self.assumptions if a.soft)

    @property
    def hard(self) -> tuple[Assumption, ...]:
        return tuple(a for a in self.assumptions if not a.soft)

    def get(self, name: str) -> Assumption:
        for a in self.assumptions:
            if a.name == name:
                return a
        raise ModelError(f"{self.name}: no assumption named {name!r}")


# -- small traversals used for validation (no evaluation logic here) --------------


def subformulas(f: Formula):
    yield f
    if isinstance(f, Not):
        yield from subformulas(f.arg)
    elif isinstance(f, And | Or):
        for g in f.args:
            yield from subformulas(g)
    elif isinstance(f, Implies):
        yield from subformulas(f.left)
        yield from subformulas(f.right)


def refs_of(f: Formula) -> list[Ref]:
    found: list[Ref] = []
    for g in subformulas(f):
        if isinstance(g, Eq):
            found.append(g.ref)
        elif isinstance(g, Same):
            found.extend((g.left, g.right))
    return found


def constants_of(f: Formula) -> list[tuple[Ref, Hashable]]:
    return [(g.ref, g.value) for g in subformulas(f) if isinstance(g, Eq)]


def pairs_of(f: Formula) -> list[tuple[Ref, Ref]]:
    return [(g.left, g.right) for g in subformulas(f) if isinstance(g, Same)]


def reweighted(instance: Instance, weights: dict[str, int]) -> Instance:
    """A copy of the instance with new weights for the named soft assumptions."""
    from dataclasses import replace

    for name in weights:
        if not instance.get(name).soft:
            raise ModelError(f"{name} is not a soft assumption")
    changed = tuple(
        replace(a, weight=weights[a.name]) if a.name in weights else a for a in instance.assumptions
    )
    return replace(instance, assumptions=changed)


def without_assumptions(instance: Instance, names: tuple[str, ...]) -> Instance:
    """A copy of the instance that lacks the named assumptions."""
    from dataclasses import replace

    for name in names:
        instance.get(name)
    return replace(
        instance, assumptions=tuple(a for a in instance.assumptions if a.name not in names)
    )
