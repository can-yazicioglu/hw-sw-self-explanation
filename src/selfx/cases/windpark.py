"""Wind park and wind turbine: a reconstruction of the first case study of [3].

What comes from the paper: the roles (park = addressee, turbine = explainer),
the three outward states, the names of the eight internal states, and the
seven assumptions of Table I with their numbering.

What is ours, because the paper does not print it: every transition, the
mapping from internal to outward states, the internal `protect` choice, the
wiring assumption C.0, the encoding of each assumption as a formula, and the
weights. The authors' own encoding (Zenodo archive) was not read. This file
therefore shows that engine S returns the reported explanation on a model that
fits the paper's description. It does not show that the authors' model was
reproduced.
"""

from __future__ import annotations

from selfx.mealy import Alphabet, Mealy
from selfx.spec import (
    Assumption,
    Eq,
    Implies,
    Instance,
    Or,
    Same,
    all_steps,
    inp,
    last,
    nxt,
    out,
)

COMMANDS = ("shutdown", "reduced", "normal")
OUTWARD = COMMANDS  # the three outward states have the names of the commands

# -- the park's view of the turbine (addressee model) ----------------------------


def park_view() -> Mealy:
    """Three states. The park expects the turbine to be in the commanded mode."""
    return Mealy.from_function(
        "A",
        OUTWARD,
        "shutdown",
        Alphabet.of(cmd=COMMANDS),
        Alphabet.of(outward=OUTWARD),
        lambda state, i: (i["cmd"], {"outward": i["cmd"]}),
    )


# -- the turbine (explainer model) ------------------------------------------------

TURBINE_STATES = (
    "SHUTDOWN",
    "YAW_ALIGNMENT",
    "ACCELERATION",
    "SYNC_CONNECT",
    "POWER_RAMP_UP",
    "NORMAL_OPERATION",
    "REDUCED_SPEED",
    "POWER_RAMP_DOWN",
    "SYNC_DISCONNECT",
    "DECELERATION",
    "BLADE_ADJUSTMENT",
)

# Next state for each command when no protective action is taken.
TOWARD = {
    "normal": {
        "SHUTDOWN": "YAW_ALIGNMENT",
        "YAW_ALIGNMENT": "ACCELERATION",
        "ACCELERATION": "SYNC_CONNECT",
        "SYNC_CONNECT": "POWER_RAMP_UP",
        "POWER_RAMP_UP": "NORMAL_OPERATION",
        "NORMAL_OPERATION": "NORMAL_OPERATION",
        # From a protective state the turbine re-accelerates and synchronises
        # again. This keeps a protective action from being a shortcut to
        # normal operation (checked in tests/test_windpark.py).
        "REDUCED_SPEED": "ACCELERATION",
        "POWER_RAMP_DOWN": "POWER_RAMP_UP",
        "SYNC_DISCONNECT": "SYNC_CONNECT",
        "DECELERATION": "ACCELERATION",
        "BLADE_ADJUSTMENT": "ACCELERATION",
    },
    "shutdown": {
        "NORMAL_OPERATION": "POWER_RAMP_DOWN",
        "REDUCED_SPEED": "POWER_RAMP_DOWN",
        "POWER_RAMP_UP": "POWER_RAMP_DOWN",
        "POWER_RAMP_DOWN": "SYNC_DISCONNECT",
        "SYNC_CONNECT": "SYNC_DISCONNECT",
        "SYNC_DISCONNECT": "DECELERATION",
        "ACCELERATION": "DECELERATION",
        "BLADE_ADJUSTMENT": "DECELERATION",
        "DECELERATION": "SHUTDOWN",
        "YAW_ALIGNMENT": "SHUTDOWN",
        "SHUTDOWN": "SHUTDOWN",
    },
    "reduced": {
        "SHUTDOWN": "YAW_ALIGNMENT",
        "YAW_ALIGNMENT": "ACCELERATION",
        "ACCELERATION": "SYNC_CONNECT",
        "SYNC_CONNECT": "REDUCED_SPEED",
        "REDUCED_SPEED": "REDUCED_SPEED",
        "NORMAL_OPERATION": "REDUCED_SPEED",
        "POWER_RAMP_UP": "REDUCED_SPEED",
        "POWER_RAMP_DOWN": "REDUCED_SPEED",
        "SYNC_DISCONNECT": "SYNC_CONNECT",
        "DECELERATION": "ACCELERATION",
        "BLADE_ADJUSTMENT": "ACCELERATION",
    },
}

# What the park can observe of each internal state.
OUTWARD_OF = {
    "NORMAL_OPERATION": "normal",
    "REDUCED_SPEED": "reduced",
    "POWER_RAMP_UP": "reduced",
    "POWER_RAMP_DOWN": "reduced",
    "BLADE_ADJUSTMENT": "reduced",
    "SHUTDOWN": "shutdown",
    "YAW_ALIGNMENT": "shutdown",
    "ACCELERATION": "shutdown",
    "SYNC_CONNECT": "shutdown",
    "SYNC_DISCONNECT": "shutdown",
    "DECELERATION": "shutdown",
}

TURBINE_INPUTS = Alphabet.of(
    cmd=COMMANDS,
    wind=("below", "above"),  # wind speed relative to the threshold of Table I
    battery=("ok", "low"),  # battery power relative to the threshold of Table I
    protect=("none", "blade", "reduce"),  # internal choice of a protective action
)


def turbine() -> Mealy:
    """Eleven states. The state machine itself does not decide when a
    protective action is taken: `protect` is a free internal choice, and the
    rules E.3 and E.4 are assumptions, as in Table I of [3]."""

    def step(state, i):
        if i["protect"] == "blade":
            target = "BLADE_ADJUSTMENT"
        elif i["protect"] == "reduce":
            target = "REDUCED_SPEED"
        else:
            target = TOWARD[i["cmd"]][state]
        return target, {"outward": OUTWARD_OF[target]}

    return Mealy.from_function(
        "E", TURBINE_STATES, "SHUTDOWN", TURBINE_INPUTS, Alphabet.of(outward=OUTWARD), step
    )


# -- assumptions (numbering of Table I in [3]) -------------------------------------

FACT_WEIGHT = 2  # E.1, E.2: conditions the turbine observes
RULE_WEIGHT = 1  # E.3, E.4: rules the turbine follows


def instance(
    wind: str = "above",
    battery: str = "ok",
    fact_weight: int = FACT_WEIGHT,
    rule_weight: int = RULE_WEIGHT,
) -> Instance:
    """The scenario of [3], Sec. VII-A, is the default: the park commands
    normal operation while the wind speed is above the threshold."""
    wind_text = "exceeds" if wind == "above" else "is below"
    battery_text = "is within safe limits" if battery == "ok" else "is below the threshold"
    assumptions = (
        Assumption(
            "A.1",
            "A",
            Eq(inp("A", "cmd"), "normal"),
            all_steps(),
            text="The wind park issues the command normal operation at every step.",
        ),
        Assumption(
            "C.0",
            "C",
            Same(inp("E", "cmd"), inp("A", "cmd")),
            all_steps(),
            text="The turbine receives the command the park issues (our wiring assumption).",
        ),
        Assumption(
            "C.1",
            "C",
            Or(tuple(Eq(out("E", "outward"), v) for v in OUTWARD)),
            all_steps(),
            text="The turbine is in exactly one outward state. True by construction here.",
        ),
        Assumption(
            "C.2",
            "C",
            Same(out("A", "outward"), out("E", "outward")),
            last(),
            text="Target: at the last step the turbine is in the outward state the park "
            "expects. With A.1 this is normal operation.",
        ),
        Assumption(
            "E.1",
            "E",
            Eq(inp("E", "wind"), wind),
            all_steps(),
            fact_weight,
            text=f"The wind speed {wind_text} the threshold.",
        ),
        Assumption(
            "E.2",
            "E",
            Eq(inp("E", "battery"), battery),
            all_steps(),
            fact_weight,
            text=f"The battery power {battery_text}.",
        ),
        Assumption(
            "E.3",
            "E",
            Implies(Eq(inp("E", "wind"), "above"), Eq(nxt("E"), "BLADE_ADJUSTMENT")),
            all_steps(),
            rule_weight,
            text="If the wind speed exceeds the threshold, the turbine goes to blade adjustment.",
        ),
        Assumption(
            "E.4",
            "E",
            Implies(Eq(inp("E", "battery"), "low"), Eq(nxt("E"), "REDUCED_SPEED")),
            all_steps(),
            rule_weight,
            text="If the battery power is below the threshold, the turbine goes to reduced speed.",
        ),
    )
    return Instance(
        f"windpark(wind={wind},battery={battery})",
        (("A", park_view()), ("E", turbine())),
        assumptions,
    )


BASELINE_BOUND = 7  # the bound of the smallest configuration in Table III of [3]
