"""Hand-worked examples for the Mealy machine core.

Every expected value in this file was worked out on paper before the code was
run. The check functions take the machine as an argument so that the planted
fault script can pass a deliberately wrong machine and confirm that the check
fails.
"""

from __future__ import annotations

from selfx.mealy import ERR, Alphabet, Mealy, product, run_feedback, series_feedback

# -- example 1: toggle ---------------------------------------------------------
# States even/odd. Input x. The state flips on x = 1. Output says what happened.

X = Alphabet.of(x=(0, 1))
Y = Alphabet.of(y=("same", "flip"))


def toggle(wrong_transition: bool = False) -> Mealy:
    delta = {
        ("even", (0,)): "even",
        ("even", (1,)): "even" if wrong_transition else "odd",
        ("odd", (0,)): "odd",
        ("odd", (1,)): "even",
    }
    lam = {
        ("even", (0,)): ("same",),
        ("even", (1,)): ("flip",),
        ("odd", (0,)): ("same",),
        ("odd", (1,)): ("flip",),
    }
    return Mealy("T", ("even", "odd"), "even", X, Y, delta, lam)


def check_toggle(machine: Mealy) -> None:
    run = machine.simulate([(1,), (1,), (0,), (1,)])
    assert run.states == ("even", "odd", "even", "even", "odd")
    assert run.outputs == (("flip",), ("flip",), ("same",), ("flip",))
    assert machine.simulate([]).states == ("even",)
    assert machine.reachable() == {"even", "odd"}


# -- example 2: requester and server, series composition with feedback ----------
# M1 has an external input `go` and a shared input `ack`. Its external output
# is `led`, its shared output is `req`. M2 reads `req` and answers with `ack`.

REQ_IN = Alphabet.of(go=(0, 1), ack=(0, 1))
REQ_OUT = Alphabet.of(led=("off", "on"), req=(0, 1))
SRV_IN = Alphabet.of(req=(0, 1))
SRV_OUT = Alphabet.of(ack=(0, 1))


def requester() -> Mealy:
    def step(state, i):
        if state == "idle":
            if i["go"] == 1:
                return "wait", {"led": "on", "req": 1}
            return "idle", {"led": "off", "req": 0}
        if i["ack"] == 1:
            return "idle", {"led": "off", "req": 0}
        return "wait", {"led": "on", "req": 1}

    return Mealy.from_function("req", ("idle", "wait"), "idle", REQ_IN, REQ_OUT, step)


def server() -> Mealy:
    def step(state, i):
        if state == "free":
            return ("busy" if i["req"] == 1 else "free"), {"ack": 0}
        return "free", {"ack": 1 if i["req"] == 1 else 0}

    return Mealy.from_function("srv", ("free", "busy"), "free", SRV_IN, SRV_OUT, step)


def check_series(m1: Mealy, m2: Mealy) -> None:
    comp = series_feedback(m1, m2, shared_out=("req",))
    # Definition 2: the input alphabet is that of M1, the output is
    # (external output of M1, output of M2).
    assert comp.inputs == m1.inputs
    assert comp.outputs.names == ("led", "ack")
    assert len(comp.states) == 4
    assert comp.initial == ("idle", "free")
    go1_ack0 = comp.inputs.sym(go=1, ack=0)
    go0_ack0 = comp.inputs.sym(go=0, ack=0)
    go0_ack1 = comp.inputs.sym(go=0, ack=1)
    assert comp.step(("idle", "free"), go1_ack0) == (("wait", "busy"), ("on", 0))
    assert comp.step(("wait", "busy"), go0_ack0) == (("wait", "free"), ("on", 1))
    assert comp.step(("wait", "free"), go0_ack1) == (("idle", "free"), ("off", 0))
    # Closed loop: go = 1, 0, 0, 0 and ack = 0 at the first step.
    run = run_feedback(
        comp,
        external_inputs=[{"go": 1}, {"go": 0}, {"go": 0}, {"go": 0}],
        first_shared={"ack": 0},
        feedback={"ack": "ack"},
    )
    assert run.states == (
        ("idle", "free"),
        ("wait", "busy"),
        ("wait", "free"),
        ("idle", "free"),
        ("idle", "free"),
    )
    assert run.outputs == (("on", 0), ("on", 1), ("off", 0), ("off", 0))


# -- example 3: product without wiring -----------------------------------------


def check_product(m1: Mealy, m2: Mealy) -> None:
    prod = product(m1, m2)
    assert prod.inputs.names == ("T.x", "srv.req")
    assert prod.outputs.names == ("T.y", "srv.ack")
    run = prod.simulate([(1, 1), (1, 1), (0, 0)])
    assert run.states == (("even", "free"), ("odd", "busy"), ("even", "free"), ("even", "free"))
    assert run.outputs == (("flip", 0), ("flip", 1), ("same", 0))


# -- example 4: input completion with err self-loops ----------------------------

DOOR_IN = Alphabet.of(cmd=("open", "close"))
DOOR_OUT = Alphabet.of(res=("ok", ERR))


def door() -> Mealy:
    transitions = {
        ("closed", ("open",)): ("opened", ("ok",)),
        ("opened", ("close",)): ("closed", ("ok",)),
    }
    return Mealy.from_partial(
        "door", ("closed", "opened"), "closed", DOOR_IN, DOOR_OUT, transitions, (ERR,)
    )


def check_door(machine: Mealy) -> None:
    # close in "closed" is not admissible: err and a self-loop. Same for open in "opened".
    run = machine.simulate([("close",), ("open",), ("open",), ("close",)])
    assert run.states == ("closed", "closed", "opened", "opened", "closed")
    assert run.outputs == ((ERR,), ("ok",), (ERR,), ("ok",))
