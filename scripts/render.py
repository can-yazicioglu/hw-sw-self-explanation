"""Render the generated parts of the README from the result files.

    python scripts/render.py --update    rewrite the blocks in README.md

Every number in the README lives in one of these blocks. `check_readme.py`
renders them again and fails if the README differs.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
MODES = (
    ("reduced", "reduced core"),
    ("solver_min", "z3 core, minimised"),
    ("solver", "z3 core, default"),
)


def load(name: str):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def fmt_set(names: list[str]) -> str:
    return "{" + ", ".join(names) + "}" if names else "{}"


def block_models() -> str:
    """Model sizes, computed from the code (the only block that imports the package)."""
    sys.path.insert(0, str(ROOT / "src"))
    from selfx.cases import uart, windpark

    rows = [
        ("Wind park view (addressee)", windpark.park_view()),
        ("Wind turbine (explainer)", windpark.turbine()),
        ("UART driver view (addressee)", uart.driver_view()),
        ("UART transmitter (explainer)", uart.device()),
    ]
    lines = ["| Machine | States | Input symbols |", "|---|---|---|"]
    for label, machine in rows:
        lines.append(f"| {label} | {len(machine.states)} | {machine.inputs.size()} |")
    return "\n".join(lines)


def block_headline() -> str:
    h = load("headline.json")
    g, s = h["greedy_minimal"], h["greedy_smallest"]
    n = h["scenarios"]
    return "\n".join(
        [
            f"- {n} mismatch scenarios. {h['scenarios_with_several_minimal']} of them have more "
            "than one minimal explanation.",
            f"- With a reduced core the greedy result is a minimal explanation in {g['reduced']} "
            f"of {n} scenarios and a smallest one in {s['reduced']} of {n}.",
            f"- With a core that z3 minimises itself: minimal in {g['solver_min']} of {n}, "
            f"smallest in {s['solver_min']} of {n}.",
            f"- With the core z3 returns by default: minimal in {g['solver']} of {n}, "
            f"smallest in {s['solver']} of {n}.",
            f"- Precomputed table for {h['table_situations']} anticipated UART situations: "
            f"{h['table_explained']} need an explanation, {h['table_distinct_explanations']} "
            f"distinct explanations, {h['table_index_bits']} bits as a table index against "
            f"{h['table_subset_bits']} bits as a subset of the soft assumptions.",
        ]
    )


def block_scenarios() -> str:
    scenarios = load("scenarios.json")
    head = "| Scenario | Bound | All minimal explanations | " + " | ".join(
        f"Greedy, {label}" for _, label in MODES
    )
    lines = [head + " |", "|---|---|---|" + "---|" * len(MODES)]
    for key, sc in scenarios.items():
        cells = []
        for mode, _ in MODES:
            rec = sc["greedy"][mode]
            if rec["is_smallest"]:
                note = ""
            elif rec["is_minimal"]:
                note = " (minimal, not smallest)"
            else:
                note = " (not minimal)"
            cells.append(fmt_set(sorted(rec["explanation"])) + note)
        minimal = ", ".join(fmt_set(s) for s in sc["minimal_explanations"])
        lines.append(f"| `{key}` | {sc['bound']} | {minimal} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def block_sweep() -> str:
    h = load("headline.json")
    meta = load("meta.json")
    runs = h["sweep_runs"]
    lo, hi = meta["weight_range"]
    lines = [
        f"{meta['sweep_runs_per_scenario']} random weight assignments per scenario "
        f"(weights {lo} to {hi}, seed {meta['sweep_seed']}), {runs} runs per core mode.",
        "",
        "| Core mode | Result is a minimal explanation | Result is a smallest explanation |",
        "|---|---|---|",
    ]
    for mode, label in MODES:
        lines.append(
            f"| {label} | {h['sweep_minimal'][mode]} of {runs} "
            f"| {h['sweep_smallest'][mode]} of {runs} |"
        )
    b = h["burst_minimised_core"]
    lines += [
        "",
        f"Core sizes with the default weights: in {h['default_core_holds_every_assumption']} of "
        f"{h['scenarios']} scenarios the default z3 core of the opening round held every "
        "assumption of the instance. In `uart:burst_blocked` the core minimised by z3 held "
        f"{b['hard_in_core']} of the {b['hard_total']} hard assumptions and {b['soft_in_core']} "
        f"of the {b['soft_total']} soft ones, while a conflict needs only two soft ones "
        "together with all hard ones.",
    ]
    return "\n".join(lines)


def block_bits() -> str:
    scenarios = load("scenarios.json")
    h = load("headline.json")
    lines = ["| Scenario | Soft assumptions | Bits as a subset |", "|---|---|---|"]
    for key, sc in scenarios.items():
        lines.append(f"| `{key}` | {len(sc['soft_assumptions'])} | {sc['subset_bits']} |")
    lines += [
        "",
        f"Precomputed table: {h['table_situations']} situations, "
        f"{h['table_distinct_explanations']} distinct explanations (the empty one included), "
        f"so an index needs {h['table_index_bits']} bits. The same explanations as subsets of "
        f"the {h['table_subset_bits']} condition signals need {h['table_subset_bits']} bits.",
    ]
    return "\n".join(lines)


def block_timings() -> str:
    t = load("timings.json")
    env = t["environment"]

    def cell(stats: dict) -> str:
        return f"{stats['median']:.1f} [{stats['q1']:.1f} to {stats['q3']:.1f}]"

    methods = ("build", "greedy_reduced", "greedy_solver_min", "greedy_solver", "all_minimal")
    lines = [
        f"Machine: {env['cpu']}, {env['logical_cpus']} logical CPUs, {env['memory_gb']} GB, "
        f"{env['os']}. Python {env['python']}, z3 {env['z3']}. "
        f"{t['repetitions']} repetitions after {t['warmup']} warm-up runs. "
        "Median and interquartile range in milliseconds.",
        "",
        "| Scenario | Build unrolling | Greedy, reduced core | Greedy, z3 core minimised | "
        "Greedy, z3 core default | All minimal explanations |",
        "|---|---|---|---|---|---|",
    ]
    for key, row in t["summary_ms"].items():
        lines.append(f"| `{key}` | " + " | ".join(cell(row[m]) for m in methods) + " |")
    look = t["summary_table_lookup_ns"]
    lines += [
        "",
        f"Table lookup (one Python dictionary access): median {look['median']:.0f} ns "
        f"[{look['q1']:.0f} to {look['q3']:.0f}].",
    ]
    return "\n".join(lines)


BLOCKS = {
    "headline": block_headline,
    "models": block_models,
    "scenarios": block_scenarios,
    "sweep": block_sweep,
    "bits": block_bits,
    "timings": block_timings,
}


def pattern(name: str) -> re.Pattern:
    return re.compile(rf"(<!-- BEGIN:{name} -->\n)(.*?)(\n<!-- END:{name} -->)", re.S)


def update(text: str) -> str:
    for name, render in BLOCKS.items():
        if not pattern(name).search(text):
            raise SystemExit(f"README.md has no block '{name}'")
        text = pattern(name).sub(lambda m, r=render: m.group(1) + r() + m.group(3), text)
    return text


if __name__ == "__main__":
    readme = ROOT / "README.md"
    if sys.argv[1:] == ["--update"]:
        readme.write_text(update(readme.read_text(encoding="utf-8")), encoding="utf-8")
        print("README blocks updated")
    else:
        for name, render in BLOCKS.items():
            print(f"--- {name}\n{render()}\n")
