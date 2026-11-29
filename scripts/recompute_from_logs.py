"""Second method for every result number quoted in the README.

This script does not import the package. It reads the committed result files
and raw logs and recomputes the quoted numbers with its own code:

* the sweep counts from the raw log results/raw/sweep.jsonl,
* "minimal" and "smallest" per scenario from the listed sets alone,
* runs per scenario and the weight range from the raw log, the number of
  repetitions from the number of timing samples,
* the agreement of the two ways to compute all minimal explanations,
* the table counts and the index width from the table entries,
* medians and quartiles from the raw timing samples,
* for engine G (results/engine_g.json): that each pair of methods that the
  pipeline stored side by side agrees (engine G and its oracle, engine S and
  the walks of the oracle for error-free runs, engine S and the solver-free
  checker for the earliest mismatch, the driver's run and a plain replay for
  the step where it stops), that the oracle found no problem in any returned
  path, that each per-horizon record fits the oracle's largest distance,
  that the bound and the explanation of engine S agree with the separate
  scenario report (results/scenarios.json), that the belief equals what the
  update rule gives on the logged trace, and the counts of the engine G block.
  Not seen here: a wrong value written into both members of a stored pair,
  and the values that have no second method in the file (the paths beyond
  the oracle's stored check of them, the start and the requested input of
  the example, the state and the input at which the driver stops, and the
  logged state sequences). `run_all.py --check` regenerates the files and
  sees all of these, and the tests pin the paths and states derived by hand.

It fails if any recomputed value differs from results/headline.json,
results/sweep_summary.json, the summaries in results/timings.json or the
pairs in results/engine_g.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"
MODES = ("solver", "solver_min", "reduced")
errors: list[str] = []


def load(name: str):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def expect(label: str, got, want) -> None:
    if got != want:
        errors.append(f"{label}: recomputed {got!r}, stored {want!r}")


def quantile(sorted_values: list[float], p: float) -> float:
    """Linear interpolation between the closest ranks (the 'inclusive' method)."""
    position = (len(sorted_values) - 1) * p
    low = int(position)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)


def close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def main() -> None:
    scenarios = load("scenarios.json")
    table = load("table.json")
    headline = load("headline.json")
    stored_sweep = load("sweep_summary.json")
    timings = load("timings.json")

    # -- scenarios ------------------------------------------------------------
    minimal_count = {m: 0 for m in MODES}
    smallest_count = {m: 0 for m in MODES}
    several = 0
    for key, sc in scenarios.items():
        sets = [frozenset(s) for s in sc["minimal_explanations"]]
        expect(
            f"{key}: two methods for all minimal explanations",
            sorted(map(sorted, sc["minimal_explanations_smt"])),
            sorted(map(sorted, sc["minimal_explanations"])),
        )
        for a in sets:  # the listed sets must be pairwise incomparable
            for b in sets:
                if a != b and a <= b:
                    errors.append(f"{key}: {sorted(a)} is a subset of {sorted(b)}")
        several += len(sets) > 1
        fewest = min(len(s) for s in sets)
        expect(f"{key}: subset bits", sc["subset_bits"], len(sc["soft_assumptions"]))
        for mode in MODES:
            chosen = frozenset(sc["greedy"][mode]["explanation"])
            is_minimal = chosen in sets
            is_smallest = is_minimal and len(chosen) == fewest
            expect(f"{key} {mode}: is_minimal", is_minimal, sc["greedy"][mode]["is_minimal"])
            expect(f"{key} {mode}: is_smallest", is_smallest, sc["greedy"][mode]["is_smallest"])
            minimal_count[mode] += is_minimal
            smallest_count[mode] += is_smallest
    everything = 0
    for sc in scenarios.values():
        names = sc["soft_assumptions"] + sc["hard_assumptions"]
        everything += sorted(sc["greedy"]["solver"]["cores"][0]) == sorted(names)
    expect(
        "default core holds every assumption",
        everything,
        headline["default_core_holds_every_assumption"],
    )
    expect("number of scenarios", len(scenarios), headline["scenarios"])
    expect(
        "scenarios with several minimal explanations",
        several,
        headline["scenarios_with_several_minimal"],
    )
    expect("greedy minimal per mode", minimal_count, headline["greedy_minimal"])
    expect("greedy smallest per mode", smallest_count, headline["greedy_smallest"])

    # -- sweep, from the raw log ---------------------------------------------
    truth: dict[str, list[frozenset]] = {}
    runs: list[dict] = []
    with (RESULTS / "raw" / "sweep.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            rec = json.loads(line)
            if "minimal_explanations" in rec:
                truth[rec["scenario"]] = [frozenset(s) for s in rec["minimal_explanations"]]
            else:
                runs.append(rec)
    sweep: dict = {}
    for rec in runs:
        sets = truth[rec["scenario"]]
        cell = sweep.setdefault(rec["scenario"], {}).setdefault(
            rec["mode"], {"minimal": 0, "runs": 0, "smallest": 0}
        )
        chosen = frozenset(rec["explanation"])
        cell["runs"] += 1
        if any(chosen == s for s in sets):
            cell["minimal"] += 1
            cell["smallest"] += len(chosen) == min(len(s) for s in sets)
    expect("sweep summary", sweep, stored_sweep)
    meta = load("meta.json")
    per_scenario = {cell[m]["runs"] for cell in sweep.values() for m in MODES}
    expect("runs per scenario and mode", per_scenario, {meta["sweep_runs_per_scenario"]})
    weights = [w for rec in runs for w in rec["weights"]]
    expect("weight range seen in the raw log", [min(weights), max(weights)], meta["weight_range"])
    expect("scenarios in the raw log", sorted(truth), sorted(scenarios))
    for key, sets in truth.items():
        expect(
            f"{key}: sweep log and scenario file list the same minimal explanations",
            sorted(map(sorted, sets)),
            sorted(map(sorted, scenarios[key]["minimal_explanations"])),
        )
    expect("sweep runs", sum(c["reduced"]["runs"] for c in sweep.values()), headline["sweep_runs"])
    expect(
        "sweep minimal",
        {m: sum(c[m]["minimal"] for c in sweep.values()) for m in MODES},
        headline["sweep_minimal"],
    )
    expect(
        "sweep smallest",
        {m: sum(c[m]["smallest"] for c in sweep.values()) for m in MODES},
        headline["sweep_smallest"],
    )

    # -- table ----------------------------------------------------------------
    details = table["details"]
    explained = [d for d in details.values() if d["status"] == "explained"]
    distinct = {tuple(d["explanation"]) for d in details.values()}
    bits = 0
    while 2**bits < len(distinct):
        bits += 1
    expect("table situations", len(details), headline["table_situations"])
    expect("table explained", len(explained), headline["table_explained"])
    expect(
        "table not minimal",
        sum(1 for d in explained if d["explanation"] not in d["minimal_explanations"]),
        headline["table_not_minimal"],
    )
    expect("table distinct explanations", len(distinct), headline["table_distinct_explanations"])
    expect("table index bits", bits, headline["table_index_bits"])
    expect("table subset bits", len(table["signals"]), headline["table_subset_bits"])
    for key, index in table["entries"].items():
        expect(f"table entry {key}", table["explanations"][index], details[key]["explanation"])

    # -- timings, from the raw samples ------------------------------------------
    def check_stats(label: str, samples: list[float], stored: dict) -> None:
        ordered = sorted(samples)
        for name, p in (("q1", 0.25), ("median", 0.5), ("q3", 0.75)):
            if not close(quantile(ordered, p), stored[name]):
                errors.append(
                    f"{label} {name}: recomputed {quantile(ordered, p)}, stored {stored[name]}"
                )
        if len(samples) != timings["repetitions"] or len(samples) < 30:
            errors.append(f"{label}: {len(samples)} samples, stated {timings['repetitions']}")

    for key, cell in timings["samples_ms"].items():
        for method, samples in cell.items():
            check_stats(f"{key} {method}", samples, timings["summary_ms"][key][method])
    check_stats("table lookup", timings["table_lookup_ns"], timings["summary_table_lookup_ns"])

    rows = check_engine_g(headline["engine_g"])

    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print(
        f"recomputed all quoted numbers from the logs: {len(runs)} sweep records, "
        f"{len(scenarios)} scenarios, {len(details)} table entries, timing samples, "
        f"{rows} engine G records"
    )


def check_engine_g(stored: dict) -> int:
    """Engine G: method pairs, per-horizon consistency, belief, block counts."""
    g = load("engine_g.json")
    scenarios = load("scenarios.json")
    horizons = g["horizons"]
    expect("engine G horizons are 1, 2, 3, ...", horizons, list(range(1, len(horizons) + 1)))
    example = g["controller:example"]
    # The belief by the update rule from the logged trace: the command of a in
    # one step is answered by the status a reads in the next step.
    belief = {command: "none" for command in example["belief"]}
    trace = example["trace"]
    for t in range(len(trace) - 1):
        if trace[t][1] != "err":
            belief[trace[t][1]] = trace[t + 1][0][1]
    expect("controller: belief from the logged trace", belief, example["belief"])
    cases = [("controller:example", example["search"])]
    uart = {key: rec for key, rec in g.items() if key.startswith("uart:")}
    for key, rec in uart.items():
        expect(
            f"{key}: first mismatch, engine S and the solver-free checker",
            rec["engine_s_first_mismatch_bound"],
            rec["engine_s_first_mismatch_bound_by_checker"],
        )
        expect(
            f"{key}: stop step, engine G and a plain replay",
            rec["engine_g_stop_step"],
            rec["engine_g_stop_step_by_replay"],
        )
        if rec["engine_s_first_mismatch_bound"] is not None:
            # The same engine, run separately for the scenario report.
            expect(
                f"{key}: earliest mismatch and the bound of the scenario report",
                rec["engine_s_first_mismatch_bound"],
                scenarios[key]["bound"],
            )
            expect(
                f"{key}: explanation of engine S and the scenario report",
                sorted(rec["engine_s_explanation"]),
                sorted(scenarios[key]["greedy"]["reduced"]["explanation"]),
            )
        if "search" in rec:
            cases.append((key, rec["search"]))
    count = 0
    for key, search in cases:
        for reading, cell in search.items():
            longest = cell["longest_by_oracle"]
            for row in cell["horizons"]:
                count += 1
                label = f"{key} {reading} k={row['k']}"
                found = [row["status"], row["reason"]]
                expect(f"{label}: engine G and oracle", found, row["oracle"])
                expect(f"{label}: status", row["status"], "ok" if row["k"] <= longest else "fail")
                length = row["k"] if row["k"] <= longest else 0
                expect(f"{label}: path length", len(row["path"]), length)
                expect(f"{label}: the oracle's check of the path", row["path_problems"], [])
                box = "H" if row["status"] == "ok" else ("I" if row["reason"] == "unknown" else "J")
                expect(f"{label}: box of Fig. 1", row["box"], box)
                expect(
                    f"{label}: error-free runs, engine S and walks",
                    row["run_exists_engine_s"],
                    row["run_exists_walks"],
                )
                if row["status"] == "ok" and not row["run_exists_walks"]:
                    errors.append(f"{label}: a returned path but no error-free run")
    mismatch = [k for k, r in uart.items() if r["engine_s_first_mismatch_bound"] is not None]
    recount = {
        "uart_scenarios": len(uart),
        "mismatch": len(mismatch),
        "same_step": sum(
            uart[k]["engine_g_stop_step_by_replay"]
            == uart[k]["engine_s_first_mismatch_bound_by_checker"]
            for k in mismatch
        ),
        "quiet": sum(
            r["engine_s_first_mismatch_bound_by_checker"] is None
            and r["engine_g_stop_step_by_replay"] is None
            for r in uart.values()
        ),
        "fed_request_every_horizon": sum(
            all(
                row["oracle"] == ["fail", "noPath"]
                for row in uart[k]["search"]["fed"]["horizons"]
            )
            for k in mismatch
        ),
        "steps": g["steps"],
        "horizons": [horizons[0], horizons[-1]],
    }
    expect("engine G block counts", recount, stored)
    return count


if __name__ == "__main__":
    main()
