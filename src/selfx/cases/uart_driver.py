"""The UART use case seen from the driver, for engine G (after [1]).

Roles as in the example of [1], where the self-explainable component a is
the software and its partner b the hardware: here a is the driver and b the
UART transmitter of `uart.py`. The driver's belief about the device is the
driver view of `uart.py`, the addressee model of the engine S scenarios,
extended to the input err (unknown, output none) so that Definition 2 of [1]
can compose it with the driver.

The driver is our own design. It sends one byte for each request of the
application and polls the status. It requires that the device reports
"sending" in the step of each write and "done" one character time after its
last write. It reads only the status, so a byte lost to an overrun still
shows "sending" (scenario late_enable). A status it does not expect is an
input it does not handle: an erroneous transition, a self-loop with the
output err ([1], Sec. III-B).

Timing (Definition 2 of [1]): in step t the driver reads the request of the
application and the status the device reported in step t-1, and writes or
idles. The device reacts to that in the same step. Before step 0 the driver
reads "ready", because the device starts idle (our assumption).
"""

from __future__ import annotations

from selfx import engine_g
from selfx.cases import uart
from selfx.mealy import ERR, NONE, Alphabet, Mealy, ModelError
from selfx.spec import Eq

DRIVER_STATES = ("IDLE", "BUSY", "WAIT")
# External part: the application's request ("send" a byte, or "nothing").
# Shared part: the device status.
DRIVER_INPUTS = Alphabet.of(req=("nothing", "send"), status=uart.STATUS)
DRIVER_OUTPUTS = Alphabet.of(op=("idle", "write", ERR))
BELIEF_INPUTS = Alphabet.of(op=("idle", "write", ERR))
BELIEF_OUTPUTS = Alphabet.of(status=(*uart.STATUS, ERR, NONE))
FIRST_STATUS = ("ready",)  # what the driver reads before step 0

# (state, request, status) -> (next state, op). Everything else is err.
DRIVER_TABLE = {
    ("IDLE", "nothing", "ready"): ("IDLE", "idle"),
    ("IDLE", "nothing", "done"): ("IDLE", "idle"),
    ("IDLE", "send", "ready"): ("BUSY", "write"),
    ("IDLE", "send", "done"): ("BUSY", "write"),
    ("BUSY", "nothing", "sending"): ("WAIT", "idle"),  # the byte was taken
    ("BUSY", "send", "sending"): ("BUSY", "write"),  # the byte was taken, write the next one
    ("WAIT", "nothing", "done"): ("IDLE", "idle"),  # the last byte finished in time
    ("WAIT", "send", "done"): ("BUSY", "write"),
}


def driver() -> Mealy:
    """Component a: three states, input (req, status), output op."""
    transitions = {
        (state, (req, status)): (target, (op,))
        for (state, req, status), (target, op) in DRIVER_TABLE.items()
    }
    return Mealy.from_partial(
        "driver", DRIVER_STATES, "IDLE", DRIVER_INPUTS, DRIVER_OUTPUTS, transitions, (ERR,)
    )


def belief() -> Mealy:
    """The driver's belief about the device: the driver view of uart.py,
    with the input err added as an unknown self-loop (output none)."""
    view = uart.driver_view()
    transitions = {
        (state, symbol): (view.delta[(state, symbol)], view.lam[(state, symbol)])
        for state in view.states
        for symbol in view.inputs.symbols()
    }
    return Mealy.from_partial(
        "belief", view.states, view.initial, BELIEF_INPUTS, BELIEF_OUTPUTS, transitions, (NONE,)
    )


def component() -> engine_g.Component:
    return engine_g.Component(driver(), belief(), shared_out=("op",))


# -- the real device as the partner b ----------------------------------------------


def conditions_at(scenario: uart.Scenario, t: int) -> dict[str, int]:
    """The value of each hardware condition at step t, from the soft
    assumptions of the engine S scenario (each is "signal has value" on a
    range of steps)."""
    values: dict[str, int] = {}
    for a in scenario.conditions:
        f = a.formula
        if not (isinstance(f, Eq) and f.ref.machine == "E" and f.ref.kind == "in"):
            raise ModelError(f"{a.name}: not a condition on a device input")
        if a.steps.last_only:
            raise ModelError(f"{a.name}: a condition at the last step has no fixed step")
        if t in a.steps.resolve(t + 1):
            if f.ref.field in values:
                raise ModelError(f"two conditions fix {f.ref.field} at step {t}")
            values[f.ref.field] = f.value
    missing = set(uart.DEVICE_INPUTS.names) - {"op"} - set(values)
    if missing:
        raise ModelError(f"no condition fixes {sorted(missing)} at step {t}")
    return values


class Device:
    """The UART transmitter under the conditions of a scenario, as a partner
    that answers each op of the driver with the status of that step."""

    def __init__(self, scenario: uart.Scenario) -> None:
        self.scenario = scenario
        self.machine = uart.device()
        self.state = self.machine.initial
        self.t = 0
        self.states = [self.state]

    def __call__(self, op: tuple[str, ...]) -> tuple[str, ...]:
        symbol = uart.DEVICE_INPUTS.sym(op=op[0], **conditions_at(self.scenario, self.t))
        self.state, (status, _detail) = self.machine.step(self.state, symbol)
        self.states.append(self.state)
        self.t += 1
        return (status,)


def requests(scenario: uart.Scenario, steps: int) -> list[tuple[str]]:
    """The application asks for a byte in the steps where the driver of the
    engine S scenario writes, and for nothing afterwards."""
    return [("send",) if t < scenario.writes else ("nothing",) for t in range(steps)]


def run_scenario(
    scenario: uart.Scenario, steps: int, k: int, reading: str
) -> tuple[engine_g.RunResult, Device]:
    """The driver with its belief, in a closed loop with the real device."""
    device = Device(scenario)
    result = engine_g.run(
        component(), requests(scenario, steps), device, FIRST_STATUS, k, reading
    )
    return result, device
