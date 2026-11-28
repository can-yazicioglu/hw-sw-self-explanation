"""Phase 5: comparison of the greedy choice with all minimal explanations,
explanation sizes, and a precomputed table. Pure functions that return plain
data. Timing lives in scripts/run_all.py.

Terms used in the results:

* minimal: no proper subset of the explanation restores consistency.
* smallest: a minimal explanation with the fewest assumptions.
* subset bits: the explanation sent as a bit mask over the soft assumptions,
  one bit per soft assumption.
* index bits: the explanation sent as an index into a table of the distinct
  explanations that sender and receiver both hold.
"""

from __future__ import annotations

import random
from math import ceil, log2

from selfx import bruteforce, engine_s
from selfx.cases import uart, windpark
from selfx.spec import Instance, reweighted

SWEEP_SEED = 20261128
SWEEP_RUNS = 100
WEIGHT_RANGE = (1, 4)


def scenario_instances() -> list[tuple[str, Instance, int]]:
    """(key, instance, bound) for every mismatch scenario of the repository.

    In a mismatch scenario all assumptions except the explanation target can
    hold together: something really happens, and it is not what the addressee
    expects. The wind park variant with high wind and low battery is not in
    this list, because there the explainer's own assumptions contradict each
    other (two rules demand different next states). It is kept as an engine
    test in tests/test_windpark.py."""
    k = windpark.BASELINE_BOUND
    items = [
        ("windpark:high_wind", windpark.instance(), k),
        ("windpark:low_battery", windpark.instance(wind="below", battery="low"), k),
    ]
    items += [(f"uart:{s.key}", uart.instance(s), s.bound) for s in uart.SCENARIOS]
    return items


def _sorted_sets(sets) -> list[list[str]]:
    return sorted((sorted(s) for s in sets), key=lambda s: (len(s), s))


def _greedy_record(instance: Instance, k: int, mode: str, minimal_sets) -> dict:
    res = engine_s.explain(instance, k, core_mode=mode)
    chosen = frozenset(res.explanation)
    smallest = min((len(s) for s in minimal_sets), default=0)
    return {
        "status": res.status,
        "explanation": list(res.explanation),
        "cores": [list(c) for c in res.cores],
        "solver_calls": res.solver_calls,
        "is_minimal": res.status != engine_s.HARD_CONFLICT
        and bruteforce.is_minimal(instance, k, chosen),
        "is_smallest": res.status != engine_s.HARD_CONFLICT
        and bruteforce.is_minimal(instance, k, chosen)
        and len(chosen) == smallest,
    }


def scenario_report() -> dict:
    """All minimal explanations (two methods) and the greedy results per scenario."""
    report = {}
    for key, inst, k in scenario_instances():
        truth = bruteforce.minimal_explanations(inst, k)  # solver-free
        by_smt = engine_s.all_minimal_explanations(inst, k)  # with the solver
        soft = sorted(a.name for a in inst.soft)
        report[key] = {
            "bound": k,
            "soft_assumptions": soft,
            "hard_assumptions": sorted(a.name for a in inst.hard),
            "weights": {a.name: a.weight for a in inst.soft},
            "minimal_explanations": _sorted_sets(truth.sets),
            "minimal_explanations_smt": _sorted_sets(by_smt.sets),
            "all_minimal_solver_calls": by_smt.solver_calls,
            "greedy": {
                mode: _greedy_record(inst, k, mode, truth.sets) for mode in engine_s.CORE_MODES
            },
            "subset_bits": len(soft),
        }
    return report


def weight_sweep(runs: int = SWEEP_RUNS, seed: int = SWEEP_SEED) -> list[dict]:
    """Raw log: every scenario with `runs` random weight assignments.

    The minimal explanations do not depend on the weights, so they are
    computed once per scenario and logged in one extra record per scenario.
    Otherwise one record per (scenario, weights, core mode).
    """
    records = []
    for key, inst, k in scenario_instances():
        # One generator per scenario, so that the weights of a scenario do not
        # depend on which other scenarios exist.
        rng = random.Random(f"{seed}/{key}")
        truth = bruteforce.minimal_explanations(inst, k)
        minimal = _sorted_sets(truth.sets)
        soft = sorted(a.name for a in inst.soft)
        base = engine_s.Encoding(inst, k)  # weights are not part of the formulas
        for run in range(runs):
            weights = {name: rng.randint(*WEIGHT_RANGE) for name in soft}
            variant = reweighted(inst, weights)
            for mode in engine_s.CORE_MODES:
                res = engine_s.explain(variant, k, core_mode=mode, base=base)
                records.append(
                    {
                        "scenario": key,
                        "run": run,
                        "weights": [weights[name] for name in soft],
                        "mode": mode,
                        "explanation": sorted(res.explanation),
                    }
                )
        records.append({"scenario": key, "soft": soft, "minimal_explanations": minimal})
    return records


def summarise_sweep(records: list[dict]) -> dict:
    """Counts per scenario and core mode (first method, see recompute_from_logs.py)."""
    summary: dict = {}
    truth = {
        rec["scenario"]: [frozenset(s) for s in rec["minimal_explanations"]]
        for rec in records
        if "minimal_explanations" in rec
    }
    for rec in records:
        if "mode" not in rec:
            continue
        cell = summary.setdefault(rec["scenario"], {}).setdefault(
            rec["mode"], {"runs": 0, "minimal": 0, "smallest": 0}
        )
        minimal_sets = truth[rec["scenario"]]
        chosen = frozenset(rec["explanation"])
        cell["runs"] += 1
        if chosen in minimal_sets:
            cell["minimal"] += 1
            if len(chosen) == min(len(s) for s in minimal_sets):
                cell["smallest"] += 1
    return summary


# -- precomputed table for anticipated UART situations ------------------------------

SIGNALS = ("txen", "baud", "ctsen", "cts")


def uart_situations() -> list[dict]:
    """The anticipated situations: one or two writes, each condition constant."""
    situations = []
    for writes in (1, 2):
        for mask in range(16):
            values = {sig: mask >> bit & 1 for bit, sig in enumerate(SIGNALS)}
            situations.append({"writes": writes, **values})
    return situations


def situation_instance(situation: dict) -> tuple[Instance, int]:
    conditions = tuple(uart.condition(sig, situation[sig]) for sig in SIGNALS)
    scenario = uart.Scenario(
        "situation",
        "anticipated situation",
        situation["writes"],
        conditions,
        situation["writes"] + 1,
    )
    return uart.instance(scenario), scenario.bound


def situation_key(situation: dict) -> str:
    return "w{writes}:txen{txen}:baud{baud}:ctsen{ctsen}:cts{cts}".format(**situation)


def precomputed_table() -> dict:
    """Explanations for all anticipated situations, computed ahead of time.

    At run time the hardware would look up its situation and send the index
    of the explanation. `entries` maps a situation to an index into
    `explanations`. Index 0 is always "no explanation needed".
    """
    explanations: list[list[str]] = [[]]
    entries: dict[str, int] = {}
    details: dict[str, dict] = {}
    for situation in uart_situations():
        inst, k = situation_instance(situation)
        res = engine_s.explain(inst, k, core_mode="reduced")
        truth = bruteforce.minimal_explanations(inst, k)
        chosen = sorted(res.explanation)
        if chosen not in explanations:
            explanations.append(chosen)
        key = situation_key(situation)
        entries[key] = explanations.index(chosen)
        details[key] = {
            "bound": k,
            "status": res.status,
            "explanation": chosen,
            "minimal_explanations": _sorted_sets(truth.sets),
            "is_minimal": frozenset(chosen) in set(truth.sets),
        }
    distinct = len(explanations)
    return {
        "signals": list(SIGNALS),
        "situations": len(entries),
        "explanations": explanations,
        "entries": entries,
        "details": details,
        "index_bits": ceil(log2(distinct)) if distinct > 1 else 0,
        "subset_bits": len(SIGNALS),
    }
