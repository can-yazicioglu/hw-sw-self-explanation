"""Regenerate every result of the repository.

    python scripts/run_all.py --write    write results/ (after an intended change)
    python scripts/run_all.py --check    regenerate and compare with results/

Everything except the timings must be reproduced exactly. Timings are
compared with a stated tolerance: the fresh median must lie within a factor
of TIMING_TOLERANCE of the committed one. That catches a broken measurement
and still passes on a slower or faster machine.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from selfx import engine_s, experiments  # noqa: E402

RESULTS = ROOT / "results"
REPS, WARMUP = 30, 5
CHECK_REPS, CHECK_WARMUP = 5, 2
LOOKUPS_PER_SAMPLE = 100_000
TIMING_TOLERANCE = 25.0


def dump(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def engine_g_headline(g: dict) -> dict:
    """The counts quoted in the engine G block of the README (first method)."""
    uart = {key: rec for key, rec in g.items() if key.startswith("uart:")}
    mismatch = [k for k, r in uart.items() if r["engine_s_first_mismatch_bound"] is not None]
    return {
        "uart_scenarios": len(uart),
        "mismatch": len(mismatch),
        "same_step": sum(
            1
            for k in mismatch
            if uart[k]["engine_g_stop_step"] == uart[k]["engine_s_first_mismatch_bound"]
        ),
        "quiet": sum(
            1
            for r in uart.values()
            if r["engine_s_first_mismatch_bound"] is None and r["engine_g_stop_step"] is None
        ),
        "fed_request_every_horizon": sum(
            1
            for k in mismatch
            if all(row["box"] == "J" for row in uart[k]["search"]["fed"]["horizons"])
        ),
        "steps": g["steps"],
        "horizons": [g["horizons"][0], g["horizons"][-1]],
    }


def headline(scenarios: dict, table: dict, sweep: dict, g: dict) -> dict:
    """The numbers quoted in the README text (first method)."""
    n = len(scenarios)
    modes = engine_s.CORE_MODES
    return {
        "engine_g": engine_g_headline(g),
        "scenarios": n,
        "scenarios_with_several_minimal": sum(
            1 for s in scenarios.values() if len(s["minimal_explanations"]) > 1
        ),
        "greedy_minimal": {
            m: sum(1 for s in scenarios.values() if s["greedy"][m]["is_minimal"]) for m in modes
        },
        "greedy_smallest": {
            m: sum(1 for s in scenarios.values() if s["greedy"][m]["is_smallest"]) for m in modes
        },
        "default_core_holds_every_assumption": sum(
            1
            for s in scenarios.values()
            if set(s["greedy"]["solver"]["cores"][0])
            == set(s["soft_assumptions"]) | set(s["hard_assumptions"])
        ),
        "sweep_runs": sum(cell["reduced"]["runs"] for cell in sweep.values()),
        "sweep_minimal": {m: sum(cell[m]["minimal"] for cell in sweep.values()) for m in modes},
        "sweep_smallest": {m: sum(cell[m]["smallest"] for cell in sweep.values()) for m in modes},
        "table_situations": table["situations"],
        "table_explained": sum(1 for d in table["details"].values() if d["status"] == "explained"),
        "table_not_minimal": sum(
            1
            for d in table["details"].values()
            if d["status"] == "explained" and not d["is_minimal"]
        ),
        "table_distinct_explanations": len(table["explanations"]),
        "table_index_bits": table["index_bits"],
        "table_subset_bits": table["subset_bits"],
    }


def deterministic() -> dict[str, str]:
    """File name -> exact file content for everything that must reproduce."""
    scenarios = experiments.scenario_report()
    records = experiments.weight_sweep()
    sweep = experiments.summarise_sweep(records)
    table = experiments.precomputed_table()
    engine_g = experiments.engine_g_report()
    meta = {
        "solver": f"z3 {engine_s.z3.get_version_string()}",
        "sweep_seed": experiments.SWEEP_SEED,
        "sweep_runs_per_scenario": experiments.SWEEP_RUNS,
        "weight_range": list(experiments.WEIGHT_RANGE),
    }
    from scripts.make_figures import figure_files

    files = {
        "scenarios.json": dump(scenarios),
        "sweep_summary.json": dump(sweep),
        "raw/sweep.jsonl": "".join(json.dumps(r, sort_keys=True) + "\n" for r in records),
        "table.json": dump(table),
        "headline.json": dump(headline(scenarios, table, sweep, engine_g)),
        "meta.json": dump(meta),
        "engine_g.json": dump(engine_g),
    }
    files.update({f"../figures/{name}": text for name, text in figure_files().items()})
    return files


# -- timings ---------------------------------------------------------------------


def environment() -> dict:
    cpu = platform.processor() or "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    mem_gb = None
    try:
        mem_gb = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (ValueError, OSError):
        pass
    return {
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "memory_gb": mem_gb,
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "z3": engine_s.z3.get_version_string(),
    }


def quartiles(samples: list[float]) -> dict:
    q1, median, q3 = statistics.quantiles(samples, n=4, method="inclusive")
    return {"q1": q1, "median": median, "q3": q3}


def measure(fn, reps: int, warmup: int) -> list[float]:
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(reps):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1e3)  # milliseconds
    return samples


def timings(reps: int, warmup: int) -> dict:
    """Wall-clock times per scenario.

    "build": constructing the unrolled formulas (Python and z3 objects).
    "greedy_*": one greedy explanation on a prebuilt unrolling. This includes
    copying the formulas into a new solver context.
    "all_minimal": all minimal explanations on a prebuilt unrolling, likewise.
    An explanation from scratch costs build plus the method.
    """
    samples: dict = {}
    for key, inst, k in experiments.scenario_instances():
        base = engine_s.Encoding(inst, k)
        cell = {"build": measure(lambda inst=inst, k=k: engine_s.Encoding(inst, k), reps, warmup)}
        for mode in engine_s.CORE_MODES:
            cell[f"greedy_{mode}"] = measure(
                lambda mode=mode, inst=inst, k=k, base=base: engine_s.explain(
                    inst, k, core_mode=mode, base=base
                ),
                reps,
                warmup,
            )
        cell["all_minimal"] = measure(
            lambda inst=inst, k=k, base=base: engine_s.all_minimal_explanations(inst, k, base),
            reps,
            warmup,
        )
        samples[key] = cell
    # Run-time side of the precomputed table: one dictionary lookup per situation.
    table = experiments.precomputed_table()
    entries = table["entries"]
    keys = list(entries)

    def lookups():
        for n in range(LOOKUPS_PER_SAMPLE):
            entries[keys[n % len(keys)]]

    lookup_ns = [ms * 1e6 / LOOKUPS_PER_SAMPLE for ms in measure(lookups, reps, warmup)]
    return {
        "environment": environment(),
        "repetitions": reps,
        "warmup": warmup,
        "unit": "milliseconds per call, nanoseconds per table lookup",
        "samples_ms": samples,
        "table_lookup_ns": lookup_ns,
        "summary_ms": {
            key: {method: quartiles(vals) for method, vals in cell.items()}
            for key, cell in samples.items()
        },
        "summary_table_lookup_ns": quartiles(lookup_ns),
    }


# -- main --------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()

    files = deterministic()
    if args.write:
        for name, text in files.items():
            path = (RESULTS / name).resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        (RESULTS / "timings.json").write_text(dump(timings(REPS, WARMUP)), encoding="utf-8")
        print(f"wrote {len(files) + 1} files")
        return

    failed = False
    for name, text in files.items():
        path = (RESULTS / name).resolve()
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            print(f"DIFFERS: {path.relative_to(ROOT)}")
            failed = True
    # No stale files: the result folders hold exactly what this script writes.
    expected = {(RESULTS / name).resolve() for name in files} | {RESULTS / "timings.json"}
    present = {
        p for folder in (RESULTS, ROOT / "figures") for p in folder.rglob("*") if p.is_file()
    }
    for path in sorted(present - expected):
        print(f"STALE FILE: {path.relative_to(ROOT)}")
        failed = True
    committed = json.loads((RESULTS / "timings.json").read_text(encoding="utf-8"))
    fresh = timings(CHECK_REPS, CHECK_WARMUP)
    for key, cell in fresh["summary_ms"].items():
        for method, stats in cell.items():
            old = committed["summary_ms"][key][method]["median"]
            ratio = stats["median"] / old
            if not (1 / TIMING_TOLERANCE <= ratio <= TIMING_TOLERANCE):
                print(
                    f"TIMING OUT OF TOLERANCE: {key} {method}: "
                    f"{stats['median']:.2f} ms, committed {old:.2f} ms"
                )
                failed = True
    look_old = committed["summary_table_lookup_ns"]["median"]
    look_ratio = fresh["summary_table_lookup_ns"]["median"] / look_old
    if not (1 / TIMING_TOLERANCE <= look_ratio <= TIMING_TOLERANCE):
        print("TIMING OUT OF TOLERANCE: table lookup")
        failed = True
    if failed:
        sys.exit(1)
    print(
        f"{len(files)} result files reproduced exactly, "
        f"timings within a factor of {TIMING_TOLERANCE:g}"
    )


if __name__ == "__main__":
    main()
