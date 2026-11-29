"""Explain one scenario on the command line.

make explain S=--list
make explain S=uart:flow_blocked
make explain S=controller:example

The make target sets the module path. Without it: PYTHONPATH=src python -m selfx ...
"""

from __future__ import annotations

import sys

from selfx import bruteforce, engine_g, engine_s, explicit
from selfx.cases import uart, uart_driver
from selfx.experiments import G_HORIZONS, G_STEPS, controller_record, scenario_instances

EXAMPLE = "controller:example"


def _boxes(outcomes: list[tuple[int, engine_g.Outcome]]) -> str:
    return ", ".join(
        f"k={k}: {o.box}" + (" " + " ".join(map(str, o.search.path)) if o.box == "H" else "")
        for k, o in outcomes
    )


def _legend(boxes: set[str]) -> None:
    print("  The boxes of Fig. 1 of [1]:")
    for box in sorted(boxes):
        print(f"    {box}: {engine_g.BOXES[box]}")


def show(key: str) -> None:
    if key == EXAMPLE:
        show_example()
        return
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
    if key.startswith("uart:"):
        show_driver(uart.BY_KEY[key.removeprefix("uart:")])


def show_driver(scenario: uart.Scenario) -> None:
    """Engine G on the driver's side of the same scenario."""
    print("\nEngine G after [1], the driver's side (driver = a, device = b, belief = driver view):")
    result, device = uart_driver.run_scenario(scenario, G_STEPS, 1, engine_g.FED)
    print("  driver states: " + " -> ".join(s.state[0] for s in result.steps))
    print("  device states: " + " -> ".join(device.states))
    if result.stopped_at is None:
        print(f"  The driver takes every transition in {G_STEPS} steps. Nothing to explain.")
        return
    last = result.steps[-1]
    print(
        f"  Step {result.stopped_at}: in {last.state} the driver does not handle {last.input}."
        " Its own output is err, so the error-avoidance search runs."
    )
    comp = uart_driver.component()
    seen = set()
    for reading in engine_g.READINGS:
        outcomes = [
            (k, engine_g.decide(comp, last.state, last.input, k, reading)) for k in G_HORIZONS
        ]
        print(f"  reading {reading:7} {_boxes(outcomes)}")
        seen |= {o.box for _, o in outcomes}
    _legend(seen)


def show_example() -> None:
    """The wind turbine controller example of [1], Sec. IV."""
    record = controller_record()
    print("The wind turbine controller example of [1], Sec. IV (machines of Fig. 3)")
    print("\nTrace of Sec. IV-A, replayed with our timing ((demand, status) / command):")
    print("  " + "  ".join(f"({p}, {s})/{c}" for (p, s), c in record["trace"]))
    print("  software states: " + " -> ".join(record["software_states"]))
    print("  hardware states: " + " -> ".join(record["hardware_states"]))
    print("\nBelief rebuilt from the trace with our update rule (Fig. 4), command / answer:")
    print("  " + "  ".join(f"{c}/{a}" for c, a in record["belief"].items()))
    print(
        f"\nSec. IV-B: state {tuple(record['start'])}, requested input "
        f"{tuple(record['requested'])}. The software's own output is err, so the search runs."
    )
    seen = set()
    for reading, cell in record["search"].items():
        print(f"  reading {reading}:")
        for row in cell["horizons"]:
            path = " ".join(f"({p}, {s})" for p, s in row["path"])
            print(f"    k={row['k']}: box {row['box']} {path}".rstrip())
            seen.add(row["box"])
    _legend(seen)
    print("\nWhich reading the authors' implementation uses is not known here (notes V1, V2, V2a).")


def main(argv: list[str]) -> None:
    if argv == ["--list"]:
        for key, _, bound in scenario_instances():
            print(f"{key} (bound {bound})")
        print(f"{EXAMPLE} (engine G only)")
    elif len(argv) == 1:
        show(argv[0])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
