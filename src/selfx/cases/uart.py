"""New use case: a UART transmitter explains itself to its driver.

Explainer E is a memory-mapped UART transmitter with a two-entry transmit
FIFO and a shift register. Addressee A is the abstract view a simple driver
has of it: ready, sending, done.

The device is our own design from generic UART behaviour (see the UART
entries in docs/SOURCES.md): a transmitter enable bit, a baud clock that the
shift register needs, a transmit FIFO, and CTS flow control that can be
switched on and that only holds back the start of the next character. It is
not the model of any particular chip.

One step of the model is one character time. In each step:

1. If the shift register holds a character and the baud clock runs, the
   character is finished.
2. If the driver writes and the FIFO had room at the start of the step, the
   byte enters the FIFO. Otherwise the byte is lost (overrun).
3. If the shift register is now empty, the FIFO holds a byte, the transmitter
   is enabled and flow control does not hold it back, the next character
   starts.
"""

from __future__ import annotations

from dataclasses import dataclass

from selfx.mealy import Alphabet, Mealy
from selfx.spec import (
    Assumption,
    Eq,
    Instance,
    Same,
    Steps,
    all_steps,
    at,
    from_step,
    inp,
    last,
    out,
)

FIFO_DEPTH = 2
NOMINAL_CHECK_STEPS = 7  # the nominal agreement is tested for action sequences up to this length
STATUS = ("ready", "sending", "done")

# Internal states: (shift register busy, bytes in the FIFO, a character just finished)
STATE_OF = {
    (0, 0, 0): "IDLE",
    (0, 0, 1): "DONE",
    (1, 0, 0): "TX",
    (1, 1, 0): "TX_Q1",
    (1, 2, 0): "TX_FULL",
    (0, 1, 0): "HOLD_1",
    (0, 2, 0): "HOLD_FULL",
}
PARTS_OF = {name: parts for parts, name in STATE_OF.items()}

DEVICE_INPUTS = Alphabet.of(
    op=("idle", "write"),  # what the driver does on the bus in this step
    txen=(0, 1),  # transmitter enable bit
    baud=(0, 1),  # baud clock running
    ctsen=(0, 1),  # CTS flow control enabled
    cts=(0, 1),  # CTS asserted by the other end (1 = it is ready to receive)
)
DEVICE_OUTPUTS = Alphabet.of(
    status=STATUS,  # what the driver can observe
    detail=("ok", "overrun", "disabled", "flow_blocked", "no_clock"),  # why, for traces
)


def device_step(state: str, i: dict) -> tuple[str, dict]:
    busy, fifo, _ = PARTS_OF[state]
    fifo_at_start = fifo
    was_busy = busy
    finished = busy == 1 and i["baud"] == 1
    if finished:
        busy = 0
    overrun = False
    if i["op"] == "write":
        if fifo_at_start < FIFO_DEPTH:
            fifo += 1
        else:
            overrun = True
    may_start = i["txen"] == 1 and (i["ctsen"] == 0 or i["cts"] == 1)
    if busy == 0 and fifo > 0 and may_start:
        busy, fifo = 1, fifo - 1
    done = 1 if finished and busy == 0 and fifo == 0 else 0
    if busy == 1 or fifo > 0:
        status = "sending"
    elif done:
        status = "done"
    else:
        status = "ready"
    if overrun:
        detail = "overrun"
    elif busy == 0 and fifo > 0:
        detail = "disabled" if i["txen"] == 0 else "flow_blocked"
    elif was_busy == 1 and not finished:
        detail = "no_clock"
    else:
        detail = "ok"
    return STATE_OF[(busy, fifo, done)], {"status": status, "detail": detail}


def device() -> Mealy:
    """The UART transmitter: seven states, 32 input symbols."""
    states = tuple(STATE_OF.values())
    return Mealy.from_function("E", states, "IDLE", DEVICE_INPUTS, DEVICE_OUTPUTS, device_step)


def driver_view() -> Mealy:
    """What a simple driver believes: a write makes the device send, one
    character time without a write finishes the job, then it is ready again."""

    def step(state, i):
        if i["op"] == "write":
            target = "sending"
        elif state == "sending":
            target = "done"
        else:
            target = "ready"
        return target, {"status": target}

    return Mealy.from_function(
        "A", STATUS, "ready", Alphabet.of(op=("idle", "write")), Alphabet.of(status=STATUS), step
    )


# -- scenarios ---------------------------------------------------------------------

# Weights: a condition observed at run time weighs 2, a configuration setting 1.
W_CONDITION = 2
W_SETTING = 1

SIGNAL_TEXT = {
    "txen": ("The transmitter is disabled.", "The transmitter is enabled."),
    "baud": ("The baud clock is stopped.", "The baud clock is running."),
    "ctsen": ("CTS flow control is switched off.", "CTS flow control is switched on."),
    "cts": ("CTS is deasserted.", "CTS is asserted."),
}


def condition(signal: str, value: int, steps: Steps | None = None, name: str | None = None):
    """A soft assumption: the hardware-side condition `signal` has `value`."""
    weight = W_SETTING if signal == "ctsen" else W_CONDITION
    return Assumption(
        name or signal,
        "E",
        Eq(inp("E", signal), value),
        steps or all_steps(),
        weight,
        text=SIGNAL_TEXT[signal][value],
    )


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    writes: int  # the driver writes in steps 0 .. writes-1 and then idles
    conditions: tuple[Assumption, ...]
    bound: int  # the first bound at which the driver's view and the device differ


def instance(scenario: Scenario) -> Instance:
    """Hard: what the driver does, the wiring, the target. Soft: the conditions."""
    hard = [
        Assumption(
            f"A.write{t}",
            "A",
            Eq(inp("A", "op"), "write"),
            at(t),
            text=f"The driver writes a byte in step {t}.",
        )
        for t in range(scenario.writes)
    ]
    hard.append(
        Assumption(
            "A.idle",
            "A",
            Eq(inp("A", "op"), "idle"),
            from_step(scenario.writes),
            text=f"The driver does not write from step {scenario.writes} on.",
        )
    )
    hard.append(
        Assumption(
            "C.link",
            "C",
            Same(inp("E", "op"), inp("A", "op")),
            all_steps(),
            text="The device sees the bus accesses the driver makes.",
        )
    )
    hard.append(
        Assumption(
            "C.target",
            "C",
            Same(out("A", "status"), out("E", "status")),
            last(),
            text="Target: at the last step the device status is what the driver expects.",
        )
    )
    return Instance(
        f"uart:{scenario.key}",
        (("A", driver_view()), ("E", device())),
        (*hard, *scenario.conditions),
    )


def _all_good(**override: int) -> tuple[Assumption, ...]:
    values = {"txen": 1, "baud": 1, "ctsen": 0, "cts": 1} | override
    return tuple(condition(signal, value) for signal, value in values.items())


NOMINAL = Scenario("nominal", "Nothing is wrong", 1, _all_good(ctsen=1), bound=2)

SCENARIOS = (
    Scenario("disabled", "The transmitter is disabled", 1, _all_good(txen=0), bound=2),
    Scenario("no_clock", "The baud clock is stopped", 1, _all_good(baud=0), bound=2),
    Scenario(
        "flow_blocked", "Flow control holds the byte back", 1, _all_good(ctsen=1, cts=0), bound=2
    ),
    Scenario(
        "disabled_no_clock",
        "The transmitter is disabled and the baud clock is stopped",
        1,
        _all_good(txen=0, baud=0),
        bound=2,
    ),
    Scenario(
        "burst_blocked",
        "A two-byte burst while CTS is deasserted fills the FIFO",
        2,
        (
            condition("txen", 1),
            condition("baud", 1),
            condition("ctsen", 1),
            condition("cts", 0, at(0), "cts@0"),
            condition("cts", 0, at(1), "cts@1"),
            condition("cts", 1, from_step(2), "cts@2+"),
        ),
        bound=3,
    ),
    Scenario(
        "late_enable",
        "A three-byte burst before the transmitter is enabled loses a byte",
        3,
        (
            condition("txen", 0, Steps(0, 3), "txen@0-2"),
            condition("txen", 1, from_step(3), "txen@3+"),
            condition("baud", 1),
            condition("ctsen", 0),
            condition("cts", 1),
        ),
        bound=4,
    ),
)

BY_KEY = {s.key: s for s in (NOMINAL, *SCENARIOS)}
