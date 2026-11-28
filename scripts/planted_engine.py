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
