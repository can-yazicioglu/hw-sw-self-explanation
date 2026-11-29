"""Render the generated parts of the README from the result files.

    python scripts/render.py --update    rewrite the blocks in README.md

Every result number in the README lives in one of these blocks. `check_readme.py`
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
    from selfx.cases import turbine_controller, uart, uart_driver, windpark

    rows = [
        ("Wind park view (addressee)", windpark.park_view()),
        ("Wind turbine (explainer)", windpark.turbine()),
        ("UART driver view (addressee)", uart.driver_view()),
        ("UART transmitter (explainer)", uart.device()),
        ("Wind turbine software of [1] (component a)", turbine_controller.software()),
        ("Wind turbine hardware of [1] (partner b)", turbine_controller.hardware()),
        ("UART driver (component a)", uart_driver.driver()),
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
            f"distinct table entries (the empty explanation included), "
            f"{h['table_index_bits']} bits as a table index against "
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
    lines += [
        "",
        f"Core sizes with the default weights: in {h['default_core_holds_every_assumption']} of "
        f"{h['scenarios']} scenarios the default z3 core of the opening round held every "
        "assumption of the instance.",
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


def _boxes(rows: list[dict]) -> str:
    """The box of Fig. 1 per horizon, runs of equal boxes merged."""
    runs: list[list] = []
    for row in rows:
        if runs and runs[-1][0] == row["box"] and runs[-1][2] == row["k"] - 1:
            runs[-1][2] = row["k"]
        else:
            runs.append([row["box"], row["k"], row["k"]])
    return ", ".join(
        f"{box} for k = {lo}" if lo == hi else f"{box} for k = {lo} to {hi}" for box, lo, hi in runs
    )


def _sym(values: list) -> str:
    return "(" + ", ".join(values) + ")"


def block_engine_g() -> str:
    g = load("engine_g.json")
    h = load("headline.json")["engine_g"]
    lo, hi = h["horizons"]
    lines = [
        f"- UART: engine S finds a mismatch in {h['mismatch']} of {h['uart_scenarios']} "
        f"scenarios. In {h['same_step']} of these {h['mismatch']} the driver of engine G meets "
        "its erroneous transition at step t, where t is the earliest bound at which engine S "
        "finds the mismatch.",
        f"- In {h['quiet']} of {h['uart_scenarios']} scenarios neither engine reacts, up to "
        f"bound {h['steps']} and in {h['steps']} steps.",
        f"- Reading fed: in {h['fed_request_every_horizon']} of {h['mismatch']} mismatch "
        f"scenarios engine G answers with an explanation request to the device for every "
        f"horizon from {lo} to {hi} (box J). Engine S names conditions of the device.",
        "",
        "| Scenario | Engine S: earliest bound with a mismatch "
        "| Engine G: the driver stops at step "
        "| Engine S: explanation, reduced core | Engine G, reading listing "
        "| Engine G, reading fed |",
        "|---|---|---|---|---|---|",
    ]
    for key, rec in g.items():
        if not key.startswith("uart:"):
            continue
        first, stop = rec["engine_s_first_mismatch_bound"], rec["engine_g_stop_step"]
        s_cell = str(first) if first is not None else f"none up to {g['steps']}"
        g_cell = str(stop) if stop is not None else f"none in {g['steps']} steps"
        if "search" in rec:
            listing = _boxes(rec["search"]["listing"]["horizons"])
            fed = _boxes(rec["search"]["fed"]["horizons"])
            explanation = fmt_set(sorted(rec["engine_s_explanation"]))
        else:
            explanation, listing, fed = "none needed", "no search", "no search"
        lines.append(
            f"| `{key}` | {s_cell} | {g_cell} | {explanation} | {listing} | {fed} |"
        )
    return "\n".join(lines)


def block_engine_g_search() -> str:
    g = load("engine_g.json")
    first_k, last_k = g["horizons"][0], g["horizons"][-1]
    example = g["controller:example"]
    cases = [("[1], Sec. IV-B", example["start"], example["requested"], example["search"])]
    uart = [key for key, rec in g.items() if key.startswith("uart:") and "search" in rec]
    groups: dict[str, list[str]] = {}
    for key in uart:
        rec = g[key]
        same = json.dumps([rec["engine_g_state"], rec["engine_g_input"], rec["search"]])
        groups.setdefault(same, []).append(key)
    for keys in groups.values():
        rec = g[keys[0]]
        label = (
            f"UART, all {len(keys)} mismatch scenarios"
            if len(keys) == len(uart)
            else "UART, " + ", ".join(f"`{key}`" for key in keys)
        )
        cases.append((label, rec["engine_g_state"], rec["engine_g_input"], rec["search"]))
    lines = [
        "| Case | Start | Requested input | Reading | Largest horizon with a path "
        f"(k up to {last_k}) | The path for that horizon | Error-free runs that may revisit "
        f"states, k from {first_k} to {last_k} |",
        "|---|---|---|---|---|---|---|",
    ]
    for label, start, requested, search in cases:
        for reading in ("listing", "fed"):
            rows = search[reading]["horizons"]
            ok = [row for row in rows if row["status"] == "ok"]
            longest = max((row["k"] for row in ok), default=0)
            path = ", ".join(_sym(i) for i in ok[-1]["path"]) if ok else "none"
            runs = [row["k"] for row in rows if row["run_exists_engine_s"]]
            if len(runs) == len(rows):
                runs_cell = "for every k"
            elif not runs:
                runs_cell = "for no k"
            else:
                runs_cell = "for k = " + ", ".join(map(str, runs))
            lines.append(
                f"| {label} | {_sym(start)} | {_sym(requested)} | {reading} | {longest} "
                f"| {path} | {runs_cell} |"
            )
    return "\n".join(lines)


BLOCKS = {
    "headline": block_headline,
    "models": block_models,
    "scenarios": block_scenarios,
    "sweep": block_sweep,
    "bits": block_bits,
    "timings": block_timings,
    "engine_g": block_engine_g,
    "engine_g_search": block_engine_g_search,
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
