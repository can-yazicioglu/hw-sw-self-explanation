"""The wind turbine controller example of [1] (Göttsch and Fey), Sec. IV.

What comes from the paper:

* Fig. 3: the hardware model M_b (states H0 stopped, H1 idle, H2 rotating,
  H3 generating) and the software model M_a (S0 off, S1 transitioning, S2 on).
  Every drawn edge is listed below with its label as printed, except that
  the bar over S_eB is written "not S_eB". Erroneous
  transitions are not drawn in the figure: every input that no drawn edge
  takes is a self-loop with the output err, as the caption says.
* Fig. 2: the hardware reads the wind class W0 to W3 and the software's
  command. The software reads the park's demand P0 or P1 and the hardware's
  status.
* Sec. IV-A: the observed trace of a and the wind classes observed by b.
* Sec. IV-B: the state after the trace and the erroneous input.
* The output err in the software's command alphabet (Sec. III-B: err is part
  of the output alphabet of every machine), and therefore in the belief's
  input alphabet (Sec. III-A: the belief's inputs are a's outputs).

What is ours:

* The timing used to replay the trace: in each step the hardware reacts to
  the wind class of that step and to the software's command of the previous
  step (S_eB before the first step), and the software reacts to the demand
  and to the hardware's status of the same step. The paper gives the step
  semantics (Definition 2, and one transition of each machine per step in
  Sec. IV-C) but does not say how the wind classes line up with the steps or
  which command the hardware sees at the start. With this timing the
  machines of Fig. 3 produce the printed trace.
* The order of the fields and values in the alphabets, which fixes the order
  in which a search tries the inputs.
"""

from __future__ import annotations

from collections.abc import Callable

from selfx.mealy import ERR, NONE, Alphabet, Mealy, ModelError

WINDS = ("W0", "W1", "W2", "W3")
DEMANDS = ("P0", "P1")
STATUS = ("H_nR", "H_spin", "H_power", "H_brake")
COMMANDS = ("S_eB", "S_dB", "S_w", "S_r")

HARDWARE_STATES = ("H0", "H1", "H2", "H3")
SOFTWARE_STATES = ("S0", "S1", "S2")

# The hardware's inputs: the wind class (external) and the software's command (shared).
HARDWARE_INPUTS = Alphabet.of(wind=WINDS, cmd=COMMANDS)
HARDWARE_OUTPUTS = Alphabet.of(status=(*STATUS, ERR))
# The software's inputs: the park's demand (external) and the hardware's status (shared).
SOFTWARE_INPUTS = Alphabet.of(demand=DEMANDS, status=STATUS)
SOFTWARE_OUTPUTS = Alphabet.of(cmd=(*COMMANDS, ERR))
# The belief of a about b (Sec. III-A): its inputs are a's commands, its
# outputs are a's status inputs, plus err and the unknown output none.
BELIEF_INPUTS = Alphabet.of(cmd=(*COMMANDS, ERR))
BELIEF_OUTPUTS = Alphabet.of(status=(*STATUS, ERR, NONE))

Guard = Callable[[str, str], bool]


def _hw(text: str, guard: Guard, out: str, target: str) -> tuple[str, Guard, str, str]:
    return text, guard, out, target


# Fig. 3, top. (source, label as printed with the bar written "not", guard over
# (wind, cmd), output, target).
# "|" is or, "&" is and, a bar over S_eB is "not S_eB".
HARDWARE_EDGES: dict[str, list[tuple[str, Guard, str, str]]] = {
    "H0": [
        _hw("W3|S_eB / H_nR", lambda w, c: w == "W3" or c == "S_eB", "H_nR", "H0"),
        _hw("W0&S_dB / H_nR", lambda w, c: w == "W0" and c == "S_dB", "H_nR", "H1"),
        _hw(
            "(W1|W2)&S_dB / H_spin",
            lambda w, c: w in ("W1", "W2") and c == "S_dB",
            "H_spin",
            "H2",
        ),
    ],
    "H1": [
        _hw("W3|S_eB / H_brake", lambda w, c: w == "W3" or c == "S_eB", "H_brake", "H0"),
        _hw("W0&not S_eB / H_nR", lambda w, c: w == "W0" and c != "S_eB", "H_nR", "H1"),
        _hw(
            "(W1|W2)&not S_eB / H_spin",
            lambda w, c: w in ("W1", "W2") and c != "S_eB",
            "H_spin",
            "H2",
        ),
    ],
    "H2": [
        _hw("W3|S_eB / H_brake", lambda w, c: w == "W3" or c == "S_eB", "H_brake", "H0"),
        _hw("W0&not S_eB / H_nR", lambda w, c: w == "W0" and c != "S_eB", "H_nR", "H1"),
        _hw("W1&not S_eB / H_spin", lambda w, c: w == "W1" and c != "S_eB", "H_spin", "H2"),
        _hw("W2&not S_eB / H_power", lambda w, c: w == "W2" and c != "S_eB", "H_power", "H3"),
    ],
    "H3": [
        _hw("W3|S_eB / H_brake", lambda w, c: w == "W3" or c == "S_eB", "H_brake", "H0"),
        _hw("W0&not S_eB / H_nR", lambda w, c: w == "W0" and c != "S_eB", "H_nR", "H1"),
        _hw("W1&not S_eB / H_spin", lambda w, c: w == "W1" and c != "S_eB", "H_spin", "H2"),
        _hw("W2&not S_eB / H_power", lambda w, c: w == "W2" and c != "S_eB", "H_power", "H3"),
    ],
}

# Fig. 3, bottom. (source, label as printed, guard over (demand, status), output, target).
SOFTWARE_EDGES: dict[str, list[tuple[str, Guard, str, str]]] = {
    "S0": [
        (
            "P0&(H_nR|H_brake) / S_eB",
            lambda p, h: p == "P0" and h in ("H_nR", "H_brake"),
            "S_eB",
            "S0",
        ),
        ("P1&H_nR / S_dB", lambda p, h: p == "P1" and h == "H_nR", "S_dB", "S1"),
    ],
    "S1": [
        ("P0 / S_eB", lambda p, h: p == "P0", "S_eB", "S0"),
        ("P1&(H_nR|H_spin) / S_w", lambda p, h: p == "P1" and h in ("H_nR", "H_spin"), "S_w", "S1"),
        ("P1&H_power / S_r", lambda p, h: p == "P1" and h == "H_power", "S_r", "S2"),
    ],
    "S2": [
        ("P0 / S_eB", lambda p, h: p == "P0", "S_eB", "S0"),
        ("P1&(H_nR|H_spin) / S_w", lambda p, h: p == "P1" and h in ("H_nR", "H_spin"), "S_w", "S1"),
        ("P1&H_power / S_r", lambda p, h: p == "P1" and h == "H_power", "S_r", "S2"),
    ],
}


def _from_edges(
    name: str,
    states: tuple[str, ...],
    inputs: Alphabet,
    outputs: Alphabet,
    edges: dict[str, list[tuple[str, Guard, str, str]]],
) -> Mealy:
    """Build a machine from drawn edges. An input that no edge takes is a
    self-loop with the output err ([1], Sec. III-B and the caption of Fig. 3).
    Two edges that take the same input would make the drawing ambiguous, and
    an edge that takes no input would be a transcription slip: both are errors."""
    transitions = {}
    used = set()
    for state in states:
        for symbol in inputs.symbols():
            hits = [e for e in edges[state] if e[1](*symbol)]
            if len(hits) > 1:
                raise ModelError(f"{name}: {state} {symbol} matches {[h[0] for h in hits]}")
            if hits:
                text, _, output, target = hits[0]
                transitions[(state, symbol)] = (target, (output,))
                used.add((state, text))
    for state in states:
        for text, *_ in edges[state]:
            if (state, text) not in used:
                raise ModelError(f"{name}: edge {state} '{text}' takes no input")
    return Mealy.from_partial(name, states, states[0], inputs, outputs, transitions, (ERR,))


def hardware() -> Mealy:
    """M_b of Fig. 3 (top): four states, input (wind, cmd), output status."""
    return _from_edges(
        "hardware", HARDWARE_STATES, HARDWARE_INPUTS, HARDWARE_OUTPUTS, HARDWARE_EDGES
    )


def software() -> Mealy:
    """M_a of Fig. 3 (bottom): three states, input (demand, status), output cmd."""
    return _from_edges(
        "software", SOFTWARE_STATES, SOFTWARE_INPUTS, SOFTWARE_OUTPUTS, SOFTWARE_EDGES
    )


# -- Sec. IV-A: the trace ------------------------------------------------------------

TRACE_DEMANDS = ("P0", "P1", "P1", "P1", "P1")  # the demands in the trace of a
TRACE_WINDS = ("W1", "W0", "W2", "W2", "W3")  # the wind classes observed by b
FIRST_COMMAND = "S_eB"  # the command the hardware sees before the first step (our timing)


def replay_trace(
    sw: Mealy | None = None, hw: Mealy | None = None
) -> tuple[list[tuple[tuple[str, str], str]], tuple[str, ...], tuple[str, ...]]:
    """Run both machines of Fig. 3 on the inputs of Sec. IV-A with our timing.

    Returns the input-output pairs of a, the states of a and the states of b.
    """
    sw = sw or software()
    hw = hw or hardware()
    s, h, last_cmd = sw.initial, hw.initial, FIRST_COMMAND
    pairs, sw_states, hw_states = [], [s], [h]
    for demand, wind in zip(TRACE_DEMANDS, TRACE_WINDS, strict=True):
        h, (status,) = hw.step(h, (wind, last_cmd))
        s, (cmd,) = sw.step(s, (demand, status))
        pairs.append(((demand, status), cmd))
        sw_states.append(s)
        hw_states.append(h)
        last_cmd = cmd
    return pairs, tuple(sw_states), tuple(hw_states)


# -- Sec. IV-B: the error-avoidance scenario -----------------------------------------

BELIEF_STATE = "Hhat0"  # the single state of the belief in Fig. 4
START = ("S2", BELIEF_STATE)  # a in S2, the belief in its only state
REQUESTED = ("P1", "H_brake")  # the next P1 input while b reports H_brake
