"""A hand-worked instance for the engines: a lamp and what its user expects.

Explainer E, the lamp: it is lit after a step exactly if the command is "on",
mains power is present and the fuse is intact. Addressee A, the user's view:
the lamp is lit exactly if the command is "on".

Every expected result in `check_lamp` was worked out on paper first:

* power off, fuse intact: the only minimal explanation is {E1}.
* power off and fuse blown: the only minimal explanation is {E1, E2}. The
  reduced core is found by deletion in name order. Round 1: without E1 the
  rest still conflicts (blown fuse), so E1 is dropped. Without E2 the rest is
  consistent, so E2 stays. E3 is dropped. Core {E2}, pick E2. Round 2: core
  {E1}, pick E1. Explanation in removal order: (E2, E1).
* power on, fuse intact: consistent, the empty explanation.
* a hard assumption that pins the power to 0: no soft assumption can help.

E3 ("the lamp starts in state off") is true in every run. It has the highest
weight on purpose: a greedy step that looked at weights without looking at
the core would pick it.
"""

from __future__ import annotations

from selfx import bruteforce, explicit
from selfx.mealy import Alphabet, Mealy
from selfx.spec import Assumption, Eq, Instance, Same, all_steps, at, inp, last, out, state

LIGHT = Alphabet.of(light=("dark", "lit"))


def lamp(lights_without_power: bool = False) -> Mealy:
    def step(_state, i):
        powered = i["power"] == 1 or lights_without_power
        if i["cmd"] == "on" and powered and i["fuse"] == "ok":
            return "on", {"light": "lit"}
        return "off", {"light": "dark"}

    inputs = Alphabet.of(cmd=("off", "on"), power=(0, 1), fuse=("ok", "blown"))
    return Mealy.from_function("E", ("off", "on"), "off", inputs, LIGHT, step)


def view() -> Mealy:
    def step(_state, i):
        return ("on", {"light": "lit"}) if i["cmd"] == "on" else ("off", {"light": "dark"})

    return Mealy.from_function(
        "A", ("off", "on"), "off", Alphabet.of(cmd=("off", "on")), LIGHT, step
    )


def lamp_instance(
    power: int = 0,
    fuse: str = "ok",
    pin_power_hard: bool = False,
    drop: tuple[str, ...] = (),
    lights_without_power: bool = False,
) -> Instance:
    assumptions = [
        Assumption("A1", "A", Eq(inp("A", "cmd"), "on"), all_steps(), text="The user commands on."),
        Assumption("C1", "C", Same(inp("A", "cmd"), inp("E", "cmd")), all_steps(), text="Wiring."),
        Assumption("T", "C", Same(out("A", "light"), out("E", "light")), last(), text="Target."),
        Assumption("E1", "E", Eq(inp("E", "power"), power), all_steps(), 2, text="Mains power."),
        Assumption("E2", "E", Eq(inp("E", "fuse"), fuse), all_steps(), 1, text="Fuse."),
        Assumption("E3", "E", Eq(state("E"), "off"), at(0), 3, text="The lamp starts off."),
    ]
    if pin_power_hard:
        assumptions.append(
            Assumption("A2", "A", Eq(inp("E", "power"), 0), all_steps(), text="Power pinned to 0.")
        )
    kept = tuple(a for a in assumptions if a.name not in drop)
    return Instance("lamp", (("A", view()), ("E", lamp(lights_without_power))), kept)


def check_lamp(explain, k: int, make=lamp_instance) -> None:
    """`explain(instance, k)` must behave like engine S in reduced core mode."""
    # power off, fuse intact
    inst = make(power=0, fuse="ok")
    res = explain(inst, k)
    assert res.status == "explained"
    assert res.explanation == ("E1",)
    assert res.cores == (("E1",),)
    assert bruteforce.minimal_explanations(inst, k).sets == (frozenset({"E1"}),)
    # power off and fuse blown
    inst = make(power=0, fuse="blown")
    res = explain(inst, k)
    assert res.status == "explained"
    assert res.explanation == ("E2", "E1")
    assert res.cores == (("E2",), ("E1",))
    assert bruteforce.minimal_explanations(inst, k).sets == (frozenset({"E1", "E2"}),)
    run = explicit.replay(inst, res.witness)
    assert explicit.violated(inst, run, without=res.explanation) == []
    assert run.outputs["E"][-1] == ("lit",)
    # nominal
    inst = make(power=1, fuse="ok")
    res = explain(inst, k)
    assert res.status == "consistent" and res.explanation == () and res.cores == ()
    assert bruteforce.minimal_explanations(inst, k).sets == (frozenset(),)
    # the hard assumptions alone conflict
    inst = make(power=0, fuse="ok", pin_power_hard=True)
    res = explain(inst, k)
    assert res.status == "hard_conflict" and res.explanation == () and res.witness is None
    assert bruteforce.minimal_explanations(inst, k).hard_conflict
