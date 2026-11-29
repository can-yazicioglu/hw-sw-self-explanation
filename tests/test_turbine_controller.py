"""The wind turbine controller example of [1], Sec. IV, with engine G.

Every expected value in this file was derived by hand from Fig. 3, Fig. 4
and the text of Sec. IV-A and IV-B of [1]. The check functions take the
machines as arguments, so that the planted-fault script can pass a wrong
model and confirm that a check fails.

Search of Sec. IV-B, derived by hand. Start: a in S2, the belief of Fig. 4 in
its only state, requested input (P1, H_brake). The software handles
(P1, H_brake) in no state, so the input is erroneous and the search runs.

Reading "listing" (Algorithm 1 as printed: the search state is the pair of
states, every input of a is tried, the demand varies slowest). From S2 every
input with P0 leads to S0 with S_eB (belief: H_nR), (P1, H_nR) and
(P1, H_spin) lead to S1 with S_w (belief: H_power), (P1, H_power) leads to S2
with S_r (belief: H_brake), and (P1, H_brake) is err. The first input that
reaches S0 is (P0, H_nR). After this one step all three composed states are
visited, so no state lies at distance 2. Result: a path of length 1 for
k = 1, and (fail, noPath) for every k from 2 on. The belief knows every
command, so the reason is noPath and not unknown.

Reading "fed" (note V2a: the shared part of each input is fed back, at the
start the shared part of the requested input and afterwards the belief's
prediction, and only the demand is varied. The search state holds the pending
status). From (S2, H_brake): P0 leads to S0 with S_eB, belief H_nR. P1 is err.
From (S0, H_nR): P0 leads back to (S0, H_nR), visited. P1 leads to S1 with
S_dB, belief H_spin. From (S1, H_spin): P0 leads to (S0, H_nR), visited. P1
leads to S1 with S_w, belief H_power. From (S1, H_power): P0 leads to
(S0, H_nR), and P1 leads to S2 with S_r, belief H_brake, which is the start.
Both are visited. Result: P0 for k = 1, P0 P1 for k = 2, P0 P1 P1 for k = 3,
(fail, noPath) from k = 4 on.

Error-free runs of length k that may revisit states exist in both readings
for every k: P0 and then P0 again keeps the software in S0 with S_eB and the
belief answers H_nR each time.
"""

from __future__ import annotations

import pytest

from selfx import engine_g, engine_s, explicit, pathcheck, reach
from selfx.cases import turbine_controller as tc
from selfx.mealy import ERR, NONE, Mealy

# -- Fig. 3 -----------------------------------------------------------------------------

# One input per drawn edge of the hardware: (state, wind, cmd) -> (next, status).
HARDWARE_SPOT_CHECKS = {
    ("H0", "W3", "S_dB"): ("H0", "H_nR"),  # W3|S_eB / H_nR, loop
    ("H0", "W1", "S_eB"): ("H0", "H_nR"),  # W3|S_eB / H_nR, loop
    ("H0", "W0", "S_dB"): ("H1", "H_nR"),  # W0&S_dB / H_nR
    ("H0", "W1", "S_dB"): ("H2", "H_spin"),  # (W1|W2)&S_dB / H_spin
    ("H0", "W2", "S_dB"): ("H2", "H_spin"),
    ("H1", "W1", "S_eB"): ("H0", "H_brake"),  # W3|S_eB / H_brake
    ("H1", "W0", "S_w"): ("H1", "H_nR"),  # W0&not S_eB / H_nR, loop
    ("H1", "W2", "S_r"): ("H2", "H_spin"),  # (W1|W2)&not S_eB / H_spin
    ("H2", "W3", "S_w"): ("H0", "H_brake"),  # W3|S_eB / H_brake
    ("H2", "W0", "S_dB"): ("H1", "H_nR"),  # W0&not S_eB / H_nR
    ("H2", "W1", "S_w"): ("H2", "H_spin"),  # W1&not S_eB / H_spin, loop
    ("H2", "W2", "S_r"): ("H3", "H_power"),  # W2&not S_eB / H_power
    ("H3", "W0", "S_eB"): ("H0", "H_brake"),  # W3|S_eB / H_brake
    ("H3", "W0", "S_r"): ("H1", "H_nR"),  # W0&not S_eB / H_nR
    ("H3", "W1", "S_dB"): ("H2", "H_spin"),  # W1&not S_eB / H_spin
    ("H3", "W2", "S_w"): ("H3", "H_power"),  # W2&not S_eB / H_power, loop
}
# One input per drawn edge of the software: (state, demand, status) -> (next, cmd).
SOFTWARE_SPOT_CHECKS = {
    ("S0", "P0", "H_brake"): ("S0", "S_eB"),  # P0&(H_nR|H_brake) / S_eB, loop
    ("S0", "P1", "H_nR"): ("S1", "S_dB"),  # P1&H_nR / S_dB
    ("S1", "P0", "H_power"): ("S0", "S_eB"),  # P0 / S_eB
    ("S1", "P1", "H_spin"): ("S1", "S_w"),  # P1&(H_nR|H_spin) / S_w, loop
    ("S1", "P1", "H_power"): ("S2", "S_r"),  # P1&H_power / S_r
    ("S2", "P1", "H_nR"): ("S1", "S_w"),  # P1&(H_nR|H_spin) / S_w
    ("S2", "P1", "H_power"): ("S2", "S_r"),  # P1&H_power / S_r, loop
    ("S2", "P0", "H_brake"): ("S0", "S_eB"),  # P0 / S_eB
}
# Erroneous inputs, by hand: the hardware errs only in H0, on a command S_w or
# S_r with the wind W0, W1 or W2. The software errs in S0 on every input except
# (P0, H_nR), (P0, H_brake), (P1, H_nR), and in S1 and S2 only on (P1, H_brake).
HARDWARE_ERRORS = {(w, c) for w in ("W0", "W1", "W2") for c in ("S_w", "S_r")}
SOFTWARE_ERRORS = {
    "S0": {(p, h) for p in tc.DEMANDS for h in tc.STATUS}
    - {("P0", "H_nR"), ("P0", "H_brake"), ("P1", "H_nR")},
    "S1": {("P1", "H_brake")},
    "S2": {("P1", "H_brake")},
}


def hardware_by_rule(state: str, wind: str, cmd: str) -> tuple[str, str]:
    """Fig. 3 (top) read state by state. S_eB or W3 always wins: in H0 the
    hardware stays stopped and reports not rotating, elsewhere it brakes to
    H0. Otherwise H0 leaves only on S_dB (W0 to H1, W1 or W2 to H2) and errs on
    S_w and S_r. H1 to H3 follow the wind: W0 to H1, W1 to H2, W2 to H2 from H1
    and to H3 from H2 and H3."""
    if cmd == "S_eB" or wind == "W3":
        return ("H0", "H_nR") if state == "H0" else ("H0", "H_brake")
    if state == "H0":
        if cmd != "S_dB":
            return "H0", ERR
        return ("H1", "H_nR") if wind == "W0" else ("H2", "H_spin")
    if wind == "W0":
        return "H1", "H_nR"
    if wind == "W1" or state == "H1":
        return "H2", "H_spin"
    return "H3", "H_power"


def software_by_rule(state: str, demand: str, status: str) -> tuple[str, str]:
    """Fig. 3 (bottom) read state by state. S0 stays off on P0 with H_nR or
    H_brake and starts on P1 with H_nR. S1 and S2 switch off on P0, wait on P1
    with H_nR or H_spin, take power on P1 with H_power. H_brake with P1 is
    handled in no state."""
    if state == "S0":
        if demand == "P0" and status in ("H_nR", "H_brake"):
            return "S0", "S_eB"
        if demand == "P1" and status == "H_nR":
            return "S1", "S_dB"
        return "S0", ERR
    if demand == "P0":
        return "S0", "S_eB"
    if status in ("H_nR", "H_spin"):
        return "S1", "S_w"
    if status == "H_power":
        return "S2", "S_r"
    return state, ERR


def check_figure_3(hw: Mealy, sw: Mealy) -> None:
    for state in hw.states:
        for wind, cmd in hw.inputs.symbols():
            target, (status,) = hw.step(state, (wind, cmd))
            assert (target, status) == hardware_by_rule(state, wind, cmd), (state, wind, cmd)
    for state in sw.states:
        for demand, status in sw.inputs.symbols():
            target, (cmd,) = sw.step(state, (demand, status))
            assert (target, cmd) == software_by_rule(state, demand, status), (state, demand, status)
    for (state, wind, cmd), expected in HARDWARE_SPOT_CHECKS.items():
        target, (status,) = hw.step(state, (wind, cmd))
        assert (target, status) == expected, (state, wind, cmd)
    for (state, demand, status), expected in SOFTWARE_SPOT_CHECKS.items():
        target, (cmd,) = sw.step(state, (demand, status))
        assert (target, cmd) == expected, (state, demand, status)
    for state in hw.states:
        errors = {sym for sym in hw.inputs.symbols() if hw.lam[(state, sym)] == (ERR,)}
        assert errors == (HARDWARE_ERRORS if state == "H0" else set()), state
        assert all(hw.delta[(state, sym)] == state for sym in errors)
    for state in sw.states:
        errors = {sym for sym in sw.inputs.symbols() if sw.lam[(state, sym)] == (ERR,)}
        assert errors == SOFTWARE_ERRORS[state], state
        assert all(sw.delta[(state, sym)] == state for sym in errors)


def test_a_drawing_with_overlapping_or_unused_edges_is_refused():
    from selfx.mealy import ModelError

    def build(edges):
        return tc._from_edges(
            "software", tc.SOFTWARE_STATES, tc.SOFTWARE_INPUTS, tc.SOFTWARE_OUTPUTS, edges
        )

    overlapping = dict(tc.SOFTWARE_EDGES)
    overlapping["S1"] = [*overlapping["S1"], ("any / S_w", lambda p, h: True, "S_w", "S1")]
    with pytest.raises(ModelError):
        build(overlapping)
    unused = dict(tc.SOFTWARE_EDGES)
    unused["S0"] = [*unused["S0"], ("never / S_r", lambda p, h: False, "S_r", "S2")]
    with pytest.raises(ModelError):
        build(unused)


def test_figure_3_by_hand():
    hw, sw = tc.hardware(), tc.software()
    assert hw.states == ("H0", "H1", "H2", "H3") and hw.initial == "H0"
    assert sw.states == ("S0", "S1", "S2") and sw.initial == "S0"
    assert hw.inputs.size() == 16 and sw.inputs.size() == 8
    assert sum(len(edges) for edges in tc.HARDWARE_EDGES.values()) == 14
    assert sum(len(edges) for edges in tc.SOFTWARE_EDGES.values()) == 8
    check_figure_3(hw, sw)


# -- Sec. IV-A: trace and early belief --------------------------------------------------

TRACE = [
    (("P0", "H_nR"), "S_eB"),
    (("P1", "H_nR"), "S_dB"),
    (("P1", "H_spin"), "S_w"),
    (("P1", "H_power"), "S_r"),
    (("P1", "H_brake"), ERR),
]
SOFTWARE_STATES = ("S0", "S0", "S1", "S1", "S2", "S2")
HARDWARE_STATES = ("H0", "H0", "H0", "H2", "H3", "H0")
FIG_4 = {
    ("S_eB",): ("H_nR",),
    ("S_dB",): ("H_spin",),
    ("S_w",): ("H_power",),
    ("S_r",): ("H_brake",),
    (ERR,): (NONE,),
}


def check_trace(sw: Mealy, hw: Mealy) -> None:
    pairs, sw_states, hw_states = tc.replay_trace(sw, hw)
    assert pairs == TRACE
    assert sw_states == SOFTWARE_STATES  # a reaches S2
    assert hw_states == HARDWARE_STATES  # b has stopped in H0 after W3


def test_trace_of_section_4a_by_hand():
    check_trace(tc.software(), tc.hardware())


def observations() -> list[tuple[tuple[str], tuple[str]]]:
    """a's command in one step and the status a reads in the next step."""
    return [((TRACE[t][1],), (TRACE[t + 1][0][1],)) for t in range(len(TRACE) - 1)]


def initial_belief() -> Mealy:
    return engine_g.unknown_belief("belief", tc.BELIEF_INPUTS, tc.BELIEF_OUTPUTS, tc.BELIEF_STATE)


def figure_4_belief() -> Mealy:
    return engine_g.belief_from_trace(initial_belief(), observations())


def test_initial_belief_knows_nothing():
    b = initial_belief()
    assert b.states == (tc.BELIEF_STATE,)
    assert set(b.lam.values()) == {(NONE,)}
    assert set(b.delta.values()) == {tc.BELIEF_STATE}


def test_belief_from_the_trace_is_figure_4_by_hand():
    b = figure_4_belief()
    assert b.states == (tc.BELIEF_STATE,)
    assert {sym: b.lam[(tc.BELIEF_STATE, sym)] for sym in b.inputs.symbols()} == FIG_4
    assert set(b.delta.values()) == {tc.BELIEF_STATE}


def test_belief_rule_refuses_a_conflict():
    b = figure_4_belief()
    with pytest.raises(engine_g.BeliefConflict):
        engine_g.adapt(b, tc.BELIEF_STATE, ("S_eB",), ("H_spin",))
    assert engine_g.adapt(b, tc.BELIEF_STATE, ("S_eB",), ("H_nR",)) == b


# -- Sec. IV-B: error avoidance -----------------------------------------------------------

LISTING_PATHS = {1: (("P0", "H_nR"),)}
FED_PATHS = {
    1: (("P0", "H_brake"),),
    2: (("P0", "H_brake"), ("P1", "H_nR")),
    3: (("P0", "H_brake"), ("P1", "H_nR"), ("P1", "H_spin")),
}
EXPECTED_PATHS = {engine_g.LISTING: LISTING_PATHS, engine_g.FED: FED_PATHS}
HORIZONS = range(1, 7)


def component(sw: Mealy | None = None, belief: Mealy | None = None) -> engine_g.Component:
    return engine_g.Component(sw or tc.software(), belief or figure_4_belief(), ("cmd",))


def check_section_4b(comp: engine_g.Component, shift: int = 0) -> None:
    """`shift` moves the horizon away from the one the expectation is for
    (used only to plant a wrong horizon)."""
    for reading, paths in EXPECTED_PATHS.items():
        for k in HORIZONS:
            outcome = engine_g.decide(comp, tc.START, tc.REQUESTED, k + shift, reading)
            if k in paths:
                assert outcome.box == "H", (reading, k)
                assert outcome.search.path == paths[k], (reading, k)
                assert outcome.alternative == paths[k][0]
            else:
                assert outcome.box == "J", (reading, k)
                assert (outcome.search.status, outcome.search.reason) == ("fail", "noPath")


def test_section_4b_by_hand():
    check_section_4b(component())


def test_fed_reading_relaxes_the_demand_and_keeps_the_status():
    # The first input of the fed reading changes P1 into P0 and keeps H_brake,
    # the status b reported: the relaxation that Sec. IV-B describes.
    first = FED_PATHS[1][0]
    assert first == ("P0", tc.REQUESTED[1]) and tc.REQUESTED[0] == "P1"


def check_initial_belief(unknown: engine_g.Component) -> None:
    # D: with the initial belief every answer is none.
    assert engine_g.decide(unknown, ("S0", tc.BELIEF_STATE), ("P0", "H_nR"), 1).box == "D"
    # I: the search from Sec. IV-B meets only unknown answers.
    for reading in engine_g.READINGS:
        for k in (1, 2, 3):
            outcome = engine_g.decide(unknown, tc.START, tc.REQUESTED, k, reading)
            assert outcome.box == "I"
            assert (outcome.search.status, outcome.search.reason) == ("fail", "unknown")


def test_other_boxes_of_figure_1_by_hand():
    comp = component()
    # C: (P1, H_power) in S2 gives S_r, the belief answers H_brake. In S1 it leads to S2.
    for start in (("S2", tc.BELIEF_STATE), ("S1", tc.BELIEF_STATE)):
        outcome = engine_g.decide(comp, start, ("P1", "H_power"), 1, engine_g.LISTING)
        assert outcome.box == "C" and outcome.next_state == ("S2", tc.BELIEF_STATE)
    check_initial_belief(component(belief=initial_belief()))
    # E: a belief that expects b to fail on S_r.
    entries = {
        (tc.BELIEF_STATE, sym): (tc.BELIEF_STATE, (ERR,) if sym == ("S_r",) else out)
        for sym, out in FIG_4.items()
    }
    failing = Mealy.from_partial(
        "belief", (tc.BELIEF_STATE,), tc.BELIEF_STATE, tc.BELIEF_INPUTS, tc.BELIEF_OUTPUTS,
        entries, (NONE,),
    )  # fmt: skip
    start = ("S1", tc.BELIEF_STATE)
    outcome = engine_g.decide(component(belief=failing), start, ("P1", "H_power"), 1)
    assert outcome.box == "E"


def test_a_belief_that_expects_b_to_fail_cuts_the_search_by_hand():
    # The belief of Fig. 4, except that it expects b to fail on S_dB. By hand:
    # fed reading, from (S2, H_brake) P0 leads to (S0, H_nR). There P0 leads back
    # and P1 sends S_dB, which the belief answers with err, so the transition is
    # skipped: a path for k = 1 only, and noPath (not unknown) after that.
    # Listing reading: S_dB is sent only from S0, and S0 is reached in one step
    # anyway, so the result is the one of Fig. 4: a path for k = 1 only.
    entries = {
        (tc.BELIEF_STATE, sym): (tc.BELIEF_STATE, (ERR,) if sym == ("S_dB",) else out)
        for sym, out in FIG_4.items()
    }
    failing = Mealy.from_partial(
        "belief", (tc.BELIEF_STATE,), tc.BELIEF_STATE, tc.BELIEF_INPUTS, tc.BELIEF_OUTPUTS,
        entries, (NONE,),
    )  # fmt: skip
    comp = component(belief=failing)
    first = {engine_g.FED: ("P0", "H_brake"), engine_g.LISTING: ("P0", "H_nR")}
    for reading in engine_g.READINGS:
        for k in HORIZONS:
            outcome = engine_g.decide(comp, tc.START, tc.REQUESTED, k, reading)
            if k == 1:
                assert outcome.box == "H" and outcome.search.path == (first[reading],)
            else:
                assert outcome.box == "J" and outcome.search.reason == "noPath", (reading, k)


def test_the_oracle_agrees_on_section_4b():
    sw, belief = tc.software(), figure_4_belief()
    for reading, paths in EXPECTED_PATHS.items():
        assert reach.longest(sw, belief, ("cmd",), tc.START, reading, tc.REQUESTED) == max(paths)
        for k in HORIZONS:
            status, reason = reach.expected(
                sw, belief, ("cmd",), tc.START, k, reading, tc.REQUESTED
            )
            assert (status, reason) == (("ok", None) if k in paths else ("fail", "noPath"))
            if k in paths:
                assert not reach.check_path(
                    sw, belief, ("cmd",), tc.START, k, reading, tc.REQUESTED, paths[k]
                )


def test_the_oracle_rejects_wrong_paths_by_hand():
    check_oracle_rejects_wrong_paths()


def check_oracle_rejects_wrong_paths() -> None:
    sw, belief = tc.software(), figure_4_belief()
    fed = engine_g.FED

    def problems(k, path):
        return reach.check_path(sw, belief, ("cmd",), tc.START, k, fed, tc.REQUESTED, path)

    # Valid but not shortest: the second P0 returns to (S0, H_nR), already at distance 1.
    assert problems(3, (("P0", "H_brake"), ("P0", "H_nR"), ("P1", "H_nR"))) == [
        "step 1: the path is not a shortest one"
    ]
    # Invalid: P1 with H_brake is err in S2.
    assert problems(1, (("P1", "H_brake"),)) == ["step 0: the transition is err"]
    # Not a candidate in the fed reading: the pending status is H_brake, not H_nR.
    assert problems(1, (("P0", "H_nR"),)) == ["step 0: ('P0', 'H_nR') is not a candidate input"]
    # Wrong length.
    assert problems(3, FED_PATHS[2]) == ["length 2, expected 3"]
    assert problems(3, FED_PATHS[3]) == []


def test_no_error_free_run_with_the_initial_belief_by_hand():
    # The initial belief answers none to every command, so no step is
    # error-free: no run of any length in either reading, and engine G fails
    # with the reason unknown.
    sw, belief = tc.software(), initial_belief()
    comp = component(belief=belief)
    for reading in engine_g.READINGS:
        inst = pathcheck.instance(sw, belief, ("cmd",), tc.START, reading, tc.REQUESTED)
        for k in (1, 2, 3):
            assert not explicit.consistent(inst, k)
            assert not engine_s.is_consistent(inst, k)
            assert not reach.walk_exists(sw, belief, ("cmd",), tc.START, k, reading, tc.REQUESTED)
            assert engine_g.search(comp, tc.START, k, reading, tc.REQUESTED).reason == "unknown"


def test_a_valid_run_can_reach_a_state_by_a_longer_way_by_hand():
    # Reading listing: (P0, H_nR) leads to S0, then (P1, H_nR) to S1. Both steps
    # are valid and the three states differ, but S1 lies at distance 1, so this
    # run is not a shortest path and Algorithm 1 does not return it for k = 2.
    sw, belief = tc.software(), figure_4_belief()
    run = (("P0", "H_nR"), ("P1", "H_nR"))
    assert reach.check_path(
        sw, belief, ("cmd",), tc.START, 2, engine_g.LISTING, tc.REQUESTED, run
    ) == ["step 1: the path is not a shortest one"]
    outcome = engine_g.decide(component(), tc.START, tc.REQUESTED, 2, engine_g.LISTING)
    assert outcome.box == "J"


def test_runs_that_revisit_states_exist_for_every_horizon():
    # Engine S and the solver-free checker answer "is there an error-free run of
    # length k", with revisits allowed. By hand: yes for every k in both readings.
    sw, belief = tc.software(), figure_4_belief()
    for reading in engine_g.READINGS:
        inst = pathcheck.instance(sw, belief, ("cmd",), tc.START, reading, tc.REQUESTED)
        for k in HORIZONS:
            assert explicit.consistent(inst, k)
            assert engine_s.is_consistent(inst, k)
            assert reach.walk_exists(sw, belief, ("cmd",), tc.START, k, reading, tc.REQUESTED)
