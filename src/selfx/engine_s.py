"""Engine S: the SMT engine after [3] (Alkhiyami, Martino, Fey, DATE 2026).

Written from the paper's description. Steps, in the paper's terms:

* Bounded unrolling (Sec. III-B, IV-B): every machine is unrolled for k steps
  from its initial state. The joint unrolling is the conjunction of the
  unrollings. Nothing wires the machines together except assumptions.
* Assumptions (Sec. IV-A): classes A and C are hard, class E is soft. The
  explanation target is one of the C assumptions.
* Check (Sec. IV-B): satisfiable means no explanation is needed.
* Greedy explanation (Sec. V): while the check is unsatisfiable, take the soft
  assumptions inside an unsatisfiable core, move the one with the highest
  weight into the explanation, and check again without it.

Our own choices, which the paper does not fix (see docs/DECISIONS.md):
ties between equal weights are broken by name, a conflict among the hard
assumptions alone is reported as `hard_conflict`, and next to the solver's own
core (`core_mode="solver"`) there is a deterministic reduced core
(`core_mode="reduced"`).

This module is the only one that imports z3.
"""

from __future__ import annotations

from collections.abc import Collection, Hashable
from dataclasses import dataclass

import z3

from selfx.mealy import Symbol
from selfx.spec import And, Eq, Formula, Implies, Instance, Not, Or, Ref, Same, Top

CONSISTENT = "consistent"  # no explanation needed
EXPLAINED = "explained"  # removing the explanation restores consistency
HARD_CONFLICT = "hard_conflict"  # the hard assumptions alone are inconsistent


@dataclass(frozen=True)
class Result:
    status: str
    explanation: tuple[str, ...]  # soft assumptions in the order they were removed
    cores: tuple[tuple[str, ...], ...]  # the core used in each iteration
    witness: dict[str, tuple[Symbol, ...]] | None  # input words of a satisfying run
    solver_calls: int
    core_mode: str


class Encoding:
    """The unrolled instance in z3, with one switch literal per assumption."""

    def __init__(self, instance: Instance, k: int, seed: int = 0) -> None:
        if k < 0:
            raise ValueError("the bound must not be negative")
        self.instance = instance
        self.k = k
        self.calls = 0
        self.solver = z3.Solver()
        self.solver.set("random_seed", seed)
        self._vars: dict[tuple[str, str, str | None, int], z3.ArithRef] = {}
        for role, machine in instance.machines:
            self._unroll(role, machine)
        self.literals: dict[str, z3.BoolRef] = {}
        for a in instance.assumptions:
            literal = z3.Bool(f"assume[{a.name}]")
            self.literals[a.name] = literal
            body = [self._compile(a.formula, t) for t in a.steps.resolve(k)]
            self.solver.add(z3.Implies(literal, z3.And(body) if body else z3.BoolVal(True)))

    # -- variables and unrolling ---------------------------------------------

    def _var(self, role: str, kind: str, field: str | None, t: int, size: int) -> z3.ArithRef:
        key = (role, kind, field, t)
        if key not in self._vars:
            var = z3.Int(f"{role}.{kind}.{field or 'q'}@{t}")
            self.solver.add(var >= 0, var < size)  # the value is an index into the domain
            self._vars[key] = var
        return self._vars[key]

    def _unroll(self, role: str, machine) -> None:
        states = machine.states
        index = {state: n for n, state in enumerate(states)}
        q = [self._var(role, "state", None, t, len(states)) for t in range(self.k + 1)]
        self.solver.add(q[0] == index[machine.initial])
        in_fields = machine.inputs.fields
        out_fields = machine.outputs.fields
        for t in range(self.k):
            ins = [self._var(role, "in", f, t, len(dom)) for f, dom in in_fields]
            outs = [self._var(role, "out", f, t, len(dom)) for f, dom in out_fields]
            for state in states:
                for symbol in machine.inputs.symbols():
                    here = [q[t] == index[state]]
                    here += [
                        var == dom.index(value)
                        for var, value, (_, dom) in zip(ins, symbol, in_fields, strict=True)
                    ]
                    target, output = machine.step(state, symbol)
                    then = [q[t + 1] == index[target]]
                    then += [
                        var == dom.index(value)
                        for var, value, (_, dom) in zip(outs, output, out_fields, strict=True)
                    ]
                    self.solver.add(z3.Implies(z3.And(here), z3.And(then)))

    # -- formulas ---------------------------------------------------------------

    def _ref(self, ref: Ref, t: int) -> tuple[z3.ArithRef, tuple[Hashable, ...]]:
        """The variable of a reference at step t and the domain it indexes."""
        domain = self.instance.domain(ref)
        if ref.kind == "state":
            return self._vars[(ref.machine, "state", None, t)], domain
        if ref.kind == "next":
            return self._vars[(ref.machine, "state", None, t + 1)], domain
        return self._vars[(ref.machine, ref.kind, ref.field, t)], domain

    def _compile(self, formula: Formula, t: int) -> z3.BoolRef:
        if isinstance(formula, Top):
            return z3.BoolVal(True)
        if isinstance(formula, Eq):
            var, domain = self._ref(formula.ref, t)
            return var == domain.index(formula.value)
        if isinstance(formula, Same):
            # The two domains may list their values in different orders, so
            # the comparison goes through the values and not the indices.
            left, left_dom = self._ref(formula.left, t)
            right, right_dom = self._ref(formula.right, t)
            common = [v for v in left_dom if v in right_dom]
            return z3.Or(
                [z3.And(left == left_dom.index(v), right == right_dom.index(v)) for v in common]
            )
        if isinstance(formula, Not):
            return z3.Not(self._compile(formula.arg, t))
        if isinstance(formula, And):
            return z3.And([self._compile(g, t) for g in formula.args])
        if isinstance(formula, Or):
            return z3.Or([self._compile(g, t) for g in formula.args])
        if isinstance(formula, Implies):
            return z3.Implies(self._compile(formula.left, t), self._compile(formula.right, t))
        raise TypeError(f"not a formula: {formula!r}")

    # -- queries ----------------------------------------------------------------

    def check(self, active: Collection[str]) -> bool:
        """True if the unrolling together with the named assumptions is satisfiable."""
        self.calls += 1
        answer = self.solver.check(*[self.literals[name] for name in sorted(active)])
        if answer == z3.unknown:
            raise RuntimeError(f"solver answered unknown: {self.solver.reason_unknown()}")
        return answer == z3.sat

    def core(self) -> tuple[str, ...]:
        """Assumption names in the solver's unsatisfiable core of the last check."""
        by_literal = {str(lit): name for name, lit in self.literals.items()}
        return tuple(sorted(by_literal[str(lit)] for lit in self.solver.unsat_core()))

    def reduced_core(self, hard: Collection[str], soft: Collection[str]) -> tuple[str, ...]:
        """A minimal set of soft assumptions that conflicts with the hard ones.

        Deletion in ascending name order: an assumption is dropped if the rest
        is still unsatisfiable. The result depends on the instance only, not
        on solver internals. Call only when hard + soft is unsatisfiable."""
        kept = sorted(soft)
        for name in sorted(soft):
            trial = [n for n in kept if n != name]
            if not self.check([*hard, *trial]):
                kept = trial
        return tuple(kept)

    def witness(self) -> dict[str, tuple[Symbol, ...]]:
        """Input words of the model of the last satisfiable check."""
        model = self.solver.model()
        words: dict[str, tuple[Symbol, ...]] = {}
        for role, machine in self.instance.machines:
            word = []
            for t in range(self.k):
                symbol = []
                for field, domain in machine.inputs.fields:
                    var = self._vars[(role, "in", field, t)]
                    symbol.append(domain[model.eval(var, model_completion=True).as_long()])
                word.append(tuple(symbol))
            words[role] = tuple(word)
        return words


def is_consistent(instance: Instance, k: int, without: Collection[str] = ()) -> bool:
    """Is there a joint run of length k that satisfies all assumptions outside `without`?"""
    encoding = Encoding(instance, k)
    return encoding.check([a.name for a in instance.assumptions if a.name not in without])


def consistency_checker(instance: Instance, k: int):
    """A function `without -> bool` that reuses one unrolling for many checks."""
    encoding = Encoding(instance, k)
    names = [a.name for a in instance.assumptions]

    def check(without: Collection[str] = ()) -> bool:
        return encoding.check([name for name in names if name not in without])

    return check


def explain(instance: Instance, k: int, core_mode: str = "solver", seed: int = 0) -> Result:
    """The greedy weighted explanation of [3], Sec. V."""
    if core_mode not in ("solver", "reduced"):
        raise ValueError("core_mode must be 'solver' or 'reduced'")
    encoding = Encoding(instance, k, seed)
    hard = [a.name for a in instance.hard]
    weight = {a.name: a.weight for a in instance.soft}
    remaining = set(weight)
    removed: list[str] = []
    cores: list[tuple[str, ...]] = []
    while True:
        if encoding.check([*hard, *remaining]):
            status = EXPLAINED if removed else CONSISTENT
            return Result(
                status, tuple(removed), tuple(cores), encoding.witness(), encoding.calls, core_mode
            )
        core = encoding.core()
        if core_mode == "reduced":
            core = encoding.reduced_core(hard, remaining)
        cores.append(core)
        candidates = [name for name in core if name in remaining]
        if not candidates:
            # The core holds hard assumptions only: no soft assumption can help.
            return Result(HARD_CONFLICT, (), tuple(cores), None, encoding.calls, core_mode)
        # Highest weight first ([3], Eq. 7 and the listing). Ties: smallest name.
        pick = min(candidates, key=lambda name: (-weight[name], name))
        removed.append(pick)
        remaining.discard(pick)


def scan_bounds(instance: Instance, k_max: int, core_mode: str = "reduced") -> list[Result]:
    """`explain` for every bound 1 .. k_max, to see where a mismatch first shows."""
    return [explain(instance, k, core_mode) for k in range(1, k_max + 1)]
