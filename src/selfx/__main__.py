"""Explain one scenario on the command line.

make explain S=--list
make explain S=uart:flow_blocked

The make target sets the module path. Without it: PYTHONPATH=src python -m selfx ...
"""

from __future__ import annotations

import sys

from selfx import bruteforce, engine_s, explicit
from selfx.experiments import scenario_instances


def show(key: str) -> None:
    table = {k: (inst, bound) for k, inst, bound in scenario_instances()}
    if key not in table:
        raise SystemExit(f"unknown scenario {key!r}. Try: make explain S=--list")
    inst, k = table[key]
    target = next(a for a in inst.hard if a.steps.last_only)
    print(f"Scenario {key}, bound k = {k}")
    print("\nAssumptions:")
    for a in inst.assumptions:
        kind = f"soft, weight {a.weight}" if a.soft else "hard"
        print(f"  {a.name:10} [{kind}] {a.text}")
    real = explicit.layered(inst, k, without=[target.name])
    if real is None:
        print(f"\nNo run satisfies all assumptions except the target {target.name}.")
    else:
        print(f"\nWhat happens (every assumption holds except the target {target.name}):")
        for role, _ in inst.machines:
            print(f"  {role} states:  " + " -> ".join(map(str, real.states[role])))
            outputs = "  ".join("/".join(map(str, o)) for o in real.outputs[role])
            print(f"  {role} outputs: {outputs}")
    truth = bruteforce.minimal_explanations(inst, k)
    print("\nAll minimal explanations (solver-free brute force):")
    for s in truth.sets:
        print("  {" + ", ".join(sorted(s)) + "}")
    print("\nGreedy explanation after [3]:")
    for mode in engine_s.CORE_MODES:
        res = engine_s.explain(inst, k, core_mode=mode)
        chosen = ", ".join(res.explanation)
        tag = "minimal" if bruteforce.is_minimal(inst, k, res.explanation) else "not minimal"
        print(f"  core mode {mode:10} -> {{{chosen}}} ({tag}, {res.solver_calls} solver calls)")
    res = engine_s.explain(inst, k, core_mode="reduced")
    print("\nThe explanation in words (reduced core):")
    for name in res.explanation:
        print(f"  {inst.get(name).text}")


def main(argv: list[str]) -> None:
    if argv == ["--list"]:
        for key, _, bound in scenario_instances():
            print(f"{key} (bound {bound})")
    elif len(argv) == 1:
        show(argv[0])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
