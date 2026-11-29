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

from selfx import bruteforce, engine_g, engine_s, explicit, pathcheck, reach
from selfx.cases import turbine_controller, uart, uart_driver, windpark
from selfx.mealy import ERR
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


# -- phase 5, engine G: comparison with engine S ------------------------------------

G_HORIZONS = tuple(range(1, 7))  # horizons k for which the search is run
G_STEPS = 8  # steps of a UART run, and bounds 1 .. G_STEPS for engine S


def _g_cell(own, belief, shared_out, start, requested) -> dict:
    """The search for every horizon and reading, with the oracle and the
    error-free run question (two methods: engine S, and walks in `reach`)."""
    comp = engine_g.Component(own, belief, shared_out)
    cell = {}
    for reading in engine_g.READINGS:
        inst = pathcheck.instance(own, belief, shared_out, start, reading, requested)
        rows = []
        for k in G_HORIZONS:
            outcome = engine_g.decide(comp, start, requested, k, reading)
            found = outcome.search
            rows.append(
                {
                    "k": k,
                    "box": outcome.box,
                    "status": found.status,
                    "reason": found.reason,
                    "path": [list(i) for i in found.path],
                    # The oracle's step-by-step check of the path (empty: no problem).
                    "path_problems": reach.check_path(
                        own, belief, shared_out, start, k, reading, requested, found.path
                    )
                    if found.status == "ok"
                    else [],
                    "oracle": list(
                        reach.expected(own, belief, shared_out, start, k, reading, requested)
                    ),
                    "run_exists_engine_s": engine_s.is_consistent(inst, k),
                    "run_exists_walks": reach.walk_exists(
                        own, belief, shared_out, start, k, reading, requested
                    ),
                }
            )
        cell[reading] = {
            "horizons": rows,
            "longest_by_oracle": reach.longest(own, belief, shared_out, start, reading, requested),
        }
    return cell


def _driver_stop_by_replay(scenario: uart.Scenario, steps: int) -> int | None:
    """Second method for the step at which the driver stops: simulate the
    device on the scenario's writes, then the driver on what it reads, and
    find its first output err. No code of engine G is used."""
    ops = ["write" if t < scenario.writes else "idle" for t in range(steps)]
    device_inputs = [
        uart.DEVICE_INPUTS.sym(op=op, **uart_driver.conditions_at(scenario, t))
        for t, op in enumerate(ops)
    ]
    statuses = [out[0] for out in uart.device().simulate(device_inputs).outputs]
    reads = [uart_driver.FIRST_STATUS[0], *statuses[:-1]]
    requests = ["send" if op == "write" else "nothing" for op in ops]
    driver = uart_driver.driver()
    outputs = driver.simulate(list(zip(requests, reads, strict=True))).outputs
    return next((t for t, (op,) in enumerate(outputs) if op == ERR), None)


def controller_record() -> dict:
    """The wind turbine controller of [1]: the trace of Sec. IV-A, the belief
    of Fig. 4 rebuilt from it, and the search of Sec. IV-B."""
    sw = turbine_controller.software()
    pairs, sw_states, hw_states = turbine_controller.replay_trace()
    observations = [((pairs[t][1],), (pairs[t + 1][0][1],)) for t in range(len(pairs) - 1)]
    belief = engine_g.belief_from_trace(
        engine_g.unknown_belief(
            "belief",
            turbine_controller.BELIEF_INPUTS,
            turbine_controller.BELIEF_OUTPUTS,
            turbine_controller.BELIEF_STATE,
        ),
        observations,
    )
    state = turbine_controller.BELIEF_STATE
    return {
        "trace": [[list(i), o] for i, o in pairs],
        "software_states": list(sw_states),
        "hardware_states": list(hw_states),
        "belief": {sym[0]: belief.lam[(state, sym)][0] for sym in belief.inputs.symbols()},
        "start": list(turbine_controller.START),
        "requested": list(turbine_controller.REQUESTED),
        "search": _g_cell(sw, belief, ("cmd",), turbine_controller.START,
                          turbine_controller.REQUESTED),
    }  # fmt: skip


def engine_g_report() -> dict:
    """Engine G on the example of [1], Sec. IV-B, and on the UART scenarios,
    next to engine S on the same scenarios."""
    report: dict = {"horizons": list(G_HORIZONS), "steps": G_STEPS}
    report["controller:example"] = controller_record()
    # The UART scenarios: engine S on the device side, engine G on the driver side.
    for scenario in (*uart.SCENARIOS, uart.NOMINAL):
        inst = uart.instance(scenario)
        by_engine = [engine_s.explain(inst, k, core_mode="reduced") for k in range(1, G_STEPS + 1)]
        first = next((k for k, r in enumerate(by_engine, 1) if r.status != "consistent"), None)
        by_checker = next(
            (k for k in range(1, G_STEPS + 1) if not explicit.consistent(inst, k)), None
        )
        stops = set()
        for reading in engine_g.READINGS:
            for k in G_HORIZONS:
                result, _ = uart_driver.run_scenario(scenario, G_STEPS, k, reading)
                stops.add((result.stopped_at, result.steps[-1].state, result.steps[-1].input))
        if len(stops) != 1:
            raise RuntimeError(f"{scenario.key}: the stop depends on the reading or the horizon")
        stop, g_state, g_input = stops.pop()
        record = {
            "engine_s_first_mismatch_bound": first,
            "engine_s_first_mismatch_bound_by_checker": by_checker,
            "engine_s_explanation": list(by_engine[first - 1].explanation) if first else [],
            "engine_g_stop_step": stop,
            "engine_g_stop_step_by_replay": _driver_stop_by_replay(scenario, G_STEPS),
        }
        if stop is not None:
            record["engine_g_state"] = list(g_state)
            record["engine_g_input"] = list(g_input)
            record["search"] = _g_cell(
                uart_driver.driver(), uart_driver.belief(), ("op",), g_state, g_input
            )
        report[f"uart:{scenario.key}"] = record
    return report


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
