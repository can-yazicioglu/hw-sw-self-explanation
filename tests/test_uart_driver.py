"""The UART use case from the driver's side, with engine G.

Every expected value in this file was derived by hand. The check function
takes the component as an argument, so that the planted-fault script can pass
a wrong driver or a wrong belief and confirm that the check fails.

Nominal conditions, by hand. In each of its states the driver accepts the
status that the driver view predicts: one step after a write it is in BUSY
and the view predicts sending, one step after an idle that followed a write it
is in WAIT and the view predicts done, otherwise it is in IDLE and the view
predicts ready, which IDLE accepts (it also accepts done). Under nominal
conditions the device status equals the driver view's prediction for every
action sequence (tests/test_uart.py). So the driver never reaches an
erroneous transition, and the run never stops.

The six mismatch scenarios, by hand. The driver's writes are those of the
engine S scenario, so the device runs exactly as in tests/test_uart.py. Its
status is sending in every step up to the scenario's bound, while the view
predicts done in the last of these steps. The driver reads a status one step
after the device reports it, so it meets the unexpected sending in WAIT at
step t = bound, with the input (nothing, sending). At that point the view has
seen the writes and one idle and is in its state done. Composed state:
(WAIT, done).

Search from (WAIT, done) for the requested input (nothing, sending), by hand.
WAIT handles only (nothing, done) and (send, done).

Reading "listing": (nothing, done) leads to IDLE and the view answers ready
(state ready), (send, done) leads to BUSY and the view answers sending (state
sending). From (IDLE, ready) and (BUSY, sending) every handled input leads to
one of the three visited states. Result: the path ((nothing, done)) for k = 1
(its status done is not what the device sent), (fail, noPath) from k = 2 on.

Reading "fed": the pending status is sending, the status the device sent, and
WAIT handles neither (nothing, sending) nor (send, sending). No step is possible.
Result: (fail, noPath) for every k, box J: an explanation request to the
device.

Error-free runs that may revisit states, by hand: in the fed reading none,
since no first step is valid. In the listing reading one exists for every k:
(nothing, done), then (nothing, ready) again and again.
"""

from __future__ import annotations

from itertools import product

import pytest

from selfx import engine_g, engine_s, explicit, pathcheck, reach
from selfx.cases import uart
from selfx.cases import uart_driver as ud
from selfx.mealy import ERR, NONE
from selfx.spec import Eq

DRV = ud.driver()
BEL = ud.belief()


def test_driver_tables_by_hand():
    handled = {
        "IDLE": {("nothing", "ready"), ("nothing", "done"), ("send", "ready"), ("send", "done")},
        "BUSY": {("nothing", "sending"), ("send", "sending")},
        "WAIT": {("nothing", "done"), ("send", "done")},
    }
    for state in DRV.states:
        for sym in DRV.inputs.symbols():
            target, (op,) = DRV.step(state, sym)
            if sym in handled[state]:
                assert op == ("write" if sym[0] == "send" else "idle")
            else:
                assert (target, op) == (state, ERR), (state, sym)
    assert DRV.states == ("IDLE", "BUSY", "WAIT") and DRV.inputs.size() == 6
    assert DRV.step("BUSY", ("nothing", "sending")) == ("WAIT", ("idle",))
    assert DRV.step("WAIT", ("nothing", "done")) == ("IDLE", ("idle",))
    assert DRV.step("WAIT", ("send", "done")) == ("BUSY", ("write",))


def test_belief_is_the_driver_view_with_an_unknown_err_input():
    view = uart.driver_view()
    for state in view.states:
        for sym in view.inputs.symbols():
            assert BEL.step(state, sym) == view.step(state, sym)
        assert BEL.step(state, (ERR,)) == (state, (NONE,))
    assert BEL.initial == view.initial == "ready"


def run(scenario: uart.Scenario, steps: int, k: int, reading: str, make=ud.component):
    device = ud.Device(scenario)
    result = engine_g.run(make(), ud.requests(scenario, steps), device, ud.FIRST_STATUS, k, reading)
    return result, device


@pytest.mark.parametrize("ctsen,cts", [(0, 0), (0, 1), (1, 1)])
def test_nominal_conditions_never_stop_the_driver(ctsen, cts):
    good = tuple(
        uart.condition(sig, value)
        for sig, value in {"txen": 1, "baud": 1, "ctsen": ctsen, "cts": cts}.items()
    )
    for length in range(uart.NOMINAL_CHECK_STEPS + 1):
        for reqs in product(("nothing", "send"), repeat=length):
            device = ud.Device(uart.Scenario("x", "x", 0, good, 1))
            result = engine_g.run(
                ud.component(), [(r,) for r in reqs], device, ud.FIRST_STATUS, 1, engine_g.FED
            )
            assert result.stopped_at is None, reqs
            ops = tuple("write" if r == "send" else "idle" for r in reqs)
            assert len(device.states) == length + 1 and len(ops) == length


# key: (step at which the driver meets an erroneous transition, driver states
# up to that step, device states up to that step)
EXPECTED = {
    "disabled": (2, ("IDLE", "BUSY", "WAIT"), ("IDLE", "HOLD_1", "HOLD_1")),
    "no_clock": (2, ("IDLE", "BUSY", "WAIT"), ("IDLE", "TX", "TX")),
    "flow_blocked": (2, ("IDLE", "BUSY", "WAIT"), ("IDLE", "HOLD_1", "HOLD_1")),
    "disabled_no_clock": (2, ("IDLE", "BUSY", "WAIT"), ("IDLE", "HOLD_1", "HOLD_1")),
    "burst_blocked": (
        3,
        ("IDLE", "BUSY", "BUSY", "WAIT"),
        ("IDLE", "HOLD_1", "HOLD_FULL", "TX_Q1"),
    ),
    "late_enable": (
        4,
        ("IDLE", "BUSY", "BUSY", "BUSY", "WAIT"),
        ("IDLE", "HOLD_1", "HOLD_FULL", "HOLD_FULL", "TX_Q1"),
    ),
}
ERR_STATE = ("WAIT", "done")
ERR_INPUT = ("nothing", "sending")
LISTING_PATHS = {1: (("nothing", "done"),)}
FED_PATHS: dict[int, tuple] = {}
EXPECTED_PATHS = {engine_g.LISTING: LISTING_PATHS, engine_g.FED: FED_PATHS}
HORIZONS = range(1, 7)
STEPS = 8  # longer than every bound


def check_driver_scenario(key: str, make=ud.component) -> None:
    scenario = uart.BY_KEY[key]
    stop, driver_states, device_states = EXPECTED[key]
    for reading, paths in EXPECTED_PATHS.items():
        for k in HORIZONS:
            result, device = run(scenario, STEPS, k, reading, make)
            assert result.stopped_at == stop, (key, reading, k)
            assert tuple(s.state[0] for s in result.steps) == driver_states
            assert tuple(device.states) == device_states
            last = result.steps[-1]
            assert last.state == ERR_STATE and last.input == ERR_INPUT
            if k in paths:
                assert last.outcome.box == "H" and last.outcome.search.path == paths[k]
            else:
                assert last.outcome.box == "J", (key, reading, k)
                assert last.outcome.search.reason == "noPath"


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_driver_scenario(key):
    check_driver_scenario(key)


def test_every_uart_scenario_has_a_driver_expectation():
    assert {s.key for s in uart.SCENARIOS} == set(EXPECTED)


def test_nominal_scenario_by_hand():
    result, device = run(uart.NOMINAL, STEPS, 1, engine_g.FED)
    assert result.stopped_at is None
    assert tuple(s.state[0] for s in result.steps) == (
        "IDLE", "BUSY", "WAIT", "IDLE", "IDLE", "IDLE", "IDLE", "IDLE",
    )  # fmt: skip
    assert device.states[:4] == ["IDLE", "TX", "DONE", "IDLE"]


def test_a_byte_lost_to_an_overrun_still_shows_sending():
    # late_enable, by hand: three writes while the transmitter is disabled. The
    # third finds the FIFO full, so HOLD_FULL stays HOLD_FULL and the byte is
    # lost (detail overrun), but the status of that step, step 2, is sending.
    # The driver reads it at step 3 in BUSY, as it expects, and takes the
    # transition (box C). It stops only at step 4, where it expects done.
    scenario = uart.BY_KEY["late_enable"]
    write = uart.DEVICE_INPUTS.sym(op="write", **ud.conditions_at(scenario, 2))
    assert uart.device().step("HOLD_FULL", write) == ("HOLD_FULL", ("sending", "overrun"))
    for reading in engine_g.READINGS:
        result, device = ud.run_scenario(scenario, 8, 1, reading)
        assert device.states[2:4] == ["HOLD_FULL", "HOLD_FULL"]
        step = result.steps[3]
        assert step.state[0] == "BUSY" and step.input == ("nothing", "sending")
        assert step.outcome.box == "C"
        assert result.stopped_at == 4


def test_both_engines_flag_the_same_scenarios_at_the_same_bound():
    # Engine S: the instance first becomes inconsistent at the scenario's bound.
    # Engine G: the driver meets its erroneous transition at the step with that
    # number (it reads the status one step after the device reports it).
    for scenario in uart.SCENARIOS:
        inst = uart.instance(scenario)
        stop = EXPECTED[scenario.key][0]
        assert stop == scenario.bound
        assert engine_s.explain(inst, stop, core_mode="reduced").status == "explained"
        assert engine_s.explain(inst, stop - 1, core_mode="reduced").status == "consistent"
    inst = uart.instance(uart.NOMINAL)
    for k in range(1, STEPS):
        assert engine_s.explain(inst, k, core_mode="reduced").status == "consistent"


def test_the_oracle_agrees_at_the_erroneous_step():
    for reading, paths in EXPECTED_PATHS.items():
        assert reach.longest(DRV, BEL, ("op",), ERR_STATE, reading, ERR_INPUT) == max(
            paths, default=0
        )
        for k in HORIZONS:
            status, reason = reach.expected(DRV, BEL, ("op",), ERR_STATE, k, reading, ERR_INPUT)
            assert (status, reason) == (("ok", None) if k in paths else ("fail", "noPath"))


def test_error_free_runs_at_the_erroneous_step_by_hand():
    check_error_free_runs()


def check_error_free_runs(make=pathcheck.instance) -> None:
    for reading, exists in ((engine_g.LISTING, True), (engine_g.FED, False)):
        inst = make(DRV, BEL, ("op",), ERR_STATE, reading, ERR_INPUT)
        for k in HORIZONS:
            assert explicit.consistent(inst, k) == exists
            assert engine_s.is_consistent(inst, k) == exists
            assert reach.walk_exists(DRV, BEL, ("op",), ERR_STATE, k, reading, ERR_INPUT) == exists



def test_conditions_must_be_plain_device_conditions():
    from selfx.mealy import ModelError
    from selfx.spec import Assumption, Not, Steps, all_steps, at, inp, last

    good = tuple(uart.condition(sig, 1) for sig in ("txen", "baud", "cts")) + (
        uart.condition("ctsen", 0),
    )
    assert ud.conditions_at(uart.Scenario("x", "x", 0, good, 1), 3) == {
        "txen": 1, "baud": 1, "cts": 1, "ctsen": 0,
    }  # fmt: skip
    wrong = (
        (*good[:3], Assumption("ctsen", "E", Not(Eq(inp("E", "ctsen"), 1)), all_steps())),
        (*good[:3], Assumption("ctsen", "E", Eq(inp("E", "ctsen"), 0), last())),
        (*good, uart.condition("cts", 0, at(3), "cts@3")),
        good[:3],
        (*good[:3], Assumption("ctsen", "E", Eq(inp("E", "ctsen"), 0), Steps(0, 2))),
    )
    for conditions in wrong:
        with pytest.raises(ModelError):
            ud.conditions_at(uart.Scenario("x", "x", 0, conditions, 1), 3)

