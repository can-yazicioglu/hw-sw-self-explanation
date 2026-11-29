"""Planted faults for the engines and case studies (see planted_faults.py)."""

from __future__ import annotations

from dataclasses import replace
from functools import partial


def _expect_caught(label, check) -> bool:
    from scripts.planted_faults import expect_caught

    return expect_caught(label, check)


def engine() -> list[bool]:
    from selfx import engine_s
    from selfx.cases import windpark
    from tests.lamp import check_lamp, lamp_instance
    from tests.test_windpark import check_windpark

    reduced = partial(engine_s.explain, core_mode="reduced")

    def without(name):
        def make():
            inst = windpark.instance()
            return replace(inst, assumptions=tuple(a for a in inst.assumptions if a.name != name))

        return make

    def broken_turbine():
        # Wrong transition: the turbine reaches normal operation one step early.
        inst = windpark.instance()
        turbine = inst.machine("E")
        delta, lam = dict(turbine.delta), dict(turbine.lam)
        for (state, symbol), _target in turbine.delta.items():
            fields = turbine.inputs.as_dict(symbol)
            if (
                state == "SYNC_CONNECT"
                and fields["cmd"] == "normal"
                and fields["protect"] == "none"
            ):
                delta[(state, symbol)] = "NORMAL_OPERATION"
                lam[(state, symbol)] = ("normal",)
        wrong = replace(turbine, delta=delta, lam=lam)
        return replace(inst, machines=(inst.machines[0], ("E", wrong)))

    return [
        _expect_caught(
            "lamp that lights without power (wrong transition)",
            lambda: check_lamp(reduced, 1, make=partial(lamp_instance, lights_without_power=True)),
        ),
        _expect_caught(
            "lamp scenario without assumption E1 (missing assumption)",
            lambda: check_lamp(reduced, 1, make=partial(lamp_instance, drop=("E1",))),
        ),
        _expect_caught(
            "wind park without rule E.3 (missing assumption)",
            lambda: check_windpark(make=without("E.3")),
        ),
        _expect_caught(
            "wind park without the target C.2 (missing assumption)",
            lambda: check_windpark(make=without("C.2")),
        ),
        _expect_caught(
            "wind park at bound 4 instead of 7 (wrong bound)", lambda: check_windpark(k=4)
        ),
        _expect_caught(
            "turbine with a shortened start-up chain at bound 4 is not a hard conflict",
            lambda: _bound4_is_hard_conflict(broken_turbine()),
        ),
    ]


def _bound4_is_hard_conflict(inst) -> None:
    from selfx import engine_s

    assert engine_s.explain(inst, 4, core_mode="reduced").status == "hard_conflict"


def internals() -> list[bool]:
    """Faults planted in engine S and in the oracle themselves (not in a model)."""
    from selfx import engine_s, explicit
    from selfx.spec import Implies, Same
    from tests.test_engine_s import check_same_semantics
    from tests.test_uart import check_scenario
    from tests.test_windpark import check_windpark

    results = []

    # 1. The greedy step takes the lightest assumption instead of the heaviest.
    original_choose = engine_s.choose
    engine_s.choose = lambda candidates, weight: min(candidates, key=lambda n: (weight[n], n))
    try:
        results.append(
            _expect_caught(
                "engine S that removes the lightest assumption of the core",
                lambda: check_scenario("flow_blocked"),
            )
        )
    finally:
        engine_s.choose = original_choose

    # 2. The encoding compares positions in the domains instead of values.
    original_compile = engine_s.Encoding._compile

    def wrong_compile(self, formula, t):
        if isinstance(formula, Same):
            return self._ref(formula.left, t)[0] == self._ref(formula.right, t)[0]
        return original_compile(self, formula, t)

    engine_s.Encoding._compile = wrong_compile
    try:
        results.append(
            _expect_caught(
                "engine S that compares domain positions instead of values",
                lambda: check_same_semantics(),
            )
        )
    finally:
        engine_s.Encoding._compile = original_compile

    # 3. The oracle evaluates an implication as its converse.
    original_holds = explicit.holds

    def wrong_holds(formula, lookup):
        if isinstance(formula, Implies):
            return (not wrong_holds(formula.right, lookup)) or wrong_holds(formula.left, lookup)
        return original_holds(formula, lookup)

    explicit.holds = wrong_holds
    try:
        results.append(
            _expect_caught(
                "solver-free oracle that reads an implication backwards",
                lambda: check_windpark(),
            )
        )
    finally:
        explicit.holds = original_holds
    return results


GROUPS = {"engine": engine, "internals": internals}


def uart() -> list[bool]:
    from dataclasses import replace

    from selfx.cases import uart as case
    from selfx.spec import without_assumptions
    from tests.test_uart import check_scenario

    def ignores_cts(scenario):
        # Wrong transition: a device that starts a character although flow
        # control should hold it back.
        inst = case.instance(scenario)
        dev = inst.machine("E")

        def step(state, i):
            return case.device_step(state, {**i, "ctsen": 0})

        wrong = type(dev).from_function("E", dev.states, dev.initial, dev.inputs, dev.outputs, step)
        return replace(inst, machines=(inst.machines[0], ("E", wrong)))

    return [
        _expect_caught(
            "UART device that ignores CTS (wrong transition)",
            lambda: check_scenario("flow_blocked", make=ignores_cts),
        ),
        _expect_caught(
            "flow-control scenario without the condition ctsen (missing assumption)",
            lambda: check_scenario(
                "flow_blocked", make=lambda s: without_assumptions(case.instance(s), ("ctsen",))
            ),
        ),
        _expect_caught(
            "disabled scenario without the target (missing assumption)",
            lambda: check_scenario(
                "disabled", make=lambda s: without_assumptions(case.instance(s), ("C.target",))
            ),
        ),
        _expect_caught(
            "burst scenario at bound 2 instead of 3 (wrong bound)",
            lambda: check_scenario("burst_blocked", bound=2),
        ),
    ]


GROUPS["uart"] = uart


# -- engine G (phase 4) ------------------------------------------------------------

# Faults inside engine G and its oracle are planted by editing a copy of the
# sources: (file, label, text to replace, replacement, check to run).
SOURCE_FAULTS = (
    (
        "src/selfx/engine_g.py",
        "engine G without the visited set of Algorithm 1 (line 19)",
        "            if node_next not in visited:  # line 19",
        "            if True:  # line 19",
        "check_section_4b(component())",
    ),
    (
        "src/selfx/engine_g.py",
        "engine G that takes an unknown answer of the belief as valid (line 15)",
        "            if _has(o_b, NONE):  # line 15",
        "            if False:  # line 15",
        "check_initial_belief(component(belief=initial_belief()))",
    ),
    (
        "src/selfx/engine_g.py",
        "engine G that does not feed the belief's answer back in the reading fed",
        "            node_next = (q_next, o_b if reading == FED else None)",
        "            node_next = (q_next, pending)",
        "check_section_4b(component())",
    ),
    (
        "src/selfx/reach.py",
        "oracle that accepts a path that is not a shortest one",
        "        if j + 1 >= len(found) or node not in found[j + 1]:",
        "        if False:",
        "check_oracle_rejects_wrong_paths()",
    ),
)


def _caught_in_copy(path: str, old: str, new: str, call: str) -> None:
    """Edit a copy of the sources and run one check of the hand-derived tests
    there. Raises AssertionError if the check failed with an AssertionError,
    as it must."""
    import shutil
    import subprocess
    import sys
    import tempfile
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp)
        for item in ("src", "tests"):
            shutil.copytree(root / item, copy / item, ignore=shutil.ignore_patterns("__pycache__"))
        target = copy / path
        text = target.read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise RuntimeError(f"the text to replace is not unique in {path}")
        target.write_text(text.replace(old, new), encoding="utf-8")
        code = (
            "import sys; sys.path[:0] = ['src', '.']\n"
            "from tests.test_turbine_controller import *\n"
            f"{call}\n"
        )
        done = subprocess.run(
            [sys.executable, "-c", code], cwd=copy, capture_output=True, text=True, check=False
        )
    if done.returncode != 0 and "AssertionError" in done.stderr:
        raise AssertionError("the check failed, as it must")
    if done.returncode != 0:
        raise RuntimeError(f"the check crashed instead of failing:\n{done.stderr[-400:]}")


def engine_g_faults() -> list[bool]:
    from dataclasses import replace

    from selfx import engine_g, pathcheck
    from selfx.cases import turbine_controller as tc
    from selfx.cases import uart_driver as ud
    from selfx.spec import without_assumptions
    from tests import test_turbine_controller as t1
    from tests.test_uart_driver import check_driver_scenario, check_error_free_runs

    def wrong_software(state: str, label: str, target: str):
        # Wrong transition: the edge `label` of `state` leads to `target`.
        edges = dict(tc.SOFTWARE_EDGES)
        edges[state] = [
            (text, guard, out, target if text == label else old)
            for text, guard, out, old in edges[state]
        ]
        return tc._from_edges(
            "software", tc.SOFTWARE_STATES, tc.SOFTWARE_INPUTS, tc.SOFTWARE_OUTPUTS, edges
        )

    def wrong_belief():
        # Wrong belief: it expects H_spin after S_eB instead of H_nR (Fig. 4).
        b = t1.figure_4_belief()
        lam = dict(b.lam)
        lam[(tc.BELIEF_STATE, ("S_eB",))] = ("H_spin",)
        return replace(b, lam=lam)

    def lenient_driver():
        # Wrong transition: the driver accepts a late byte and keeps waiting.
        d = ud.driver()
        delta, lam = dict(d.delta), dict(d.lam)
        delta[("WAIT", ("nothing", "sending"))] = "WAIT"
        lam[("WAIT", ("nothing", "sending"))] = ("idle",)
        wrong = replace(d, delta=delta, lam=lam)
        return engine_g.Component(wrong, ud.belief(), ("op",))

    def without_feedback(*args):
        inst = pathcheck.instance(*args)
        dropped = tuple(a.name for a in inst.assumptions if a.name.startswith("C.feed."))
        return without_assumptions(inst, dropped) if dropped else inst

    results = [
        _expect_caught(
            "software of Fig. 3, S1 stays on P1 and H_power (trace of Sec. IV-A)",
            lambda: t1.check_trace(wrong_software("S1", "P1&H_power / S_r", "S1"), tc.hardware()),
        ),
        _expect_caught(
            "software of Fig. 3, S2 goes to S1 on P0 (search of Sec. IV-B)",
            lambda: t1.check_section_4b(t1.component(sw=wrong_software("S2", "P0 / S_eB", "S1"))),
        ),
        _expect_caught(
            "belief of Fig. 4 with a wrong answer",
            lambda: t1.check_section_4b(t1.component(belief=wrong_belief())),
        ),
        _expect_caught(
            "search of Sec. IV-B with the horizon one too large (wrong bound)",
            lambda: t1.check_section_4b(t1.component(), shift=1),
        ),
        _expect_caught(
            "UART driver that accepts a late byte (wrong transition)",
            lambda: check_driver_scenario("disabled", make=lenient_driver),
        ),
        _expect_caught(
            "error-free run question without the feedback from the belief (missing assumption)",
            lambda: check_error_free_runs(make=without_feedback),
        ),
    ]
    for path, label, old, new, call in SOURCE_FAULTS:
        results.append(
            _expect_caught(label, partial(_caught_in_copy, path, old, new, call))
        )
    return results


GROUPS["g"] = engine_g_faults
