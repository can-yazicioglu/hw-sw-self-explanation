"""Engine G: the model-based engine after [1] (Göttsch and Fey, IEEE ESL 2026).

Written from the paper. In the paper's terms:

* The self-explainable component a has a complete model of itself, M_a, and
  a belief about its partner b, M̂_b. Both are input-complete Mealy machines
  ([1], Sec. III-A and III-B). An input that a does not handle gives the
  output err. An unknown answer of the belief is the output none. The
  belief's inputs are a's shared outputs and its outputs are the shared part
  of a's inputs.
* The two are composed in series with a feedback loop, M_a;b̂ (Definition 2,
  `mealy.series_feedback`).
* For an input i in the composed state (s_a, ŝ_b) the decision structure of
  Fig. 1 decides: take the transition (box C), start adapting the belief (D),
  consult b (E), or, if a's own output is err, run the error-avoidance search
  of Algorithm 1 and then explain an alternative path (H), request an
  explanation of b's behaviour (I), or send b an explanation request to
  confirm that there is no error-free path (J). `decide` reports the box, and
  a run with the real partner stops at the first box other than C (`run`),
  so the belief is not adapted during a run.

We are unsure about two points of Algorithm 1 (notes V1, V2 and V2a in
docs/PAPER_NOTES.md), so the search has two readings:

* "listing": the listing as printed. The search state is (s_a, ŝ_b) and the
  search tries every input of a, every value of the part that b sends
  included.
* "fed": the reading of note V2a. The part of a's input that b sends is fed
  back. In the first step it is the shared part of the requested input, which
  a has already received, and afterwards it is the belief's answer of the step
  before. Only the external part is varied, and the search state is
  (s_a, ŝ_b, pending shared input).

Which of the two the authors' implementation uses is not known here.

Our own choices: the order in which inputs are tried (the order of the
alphabet, first field slowest), the belief update rule `adapt` (it is not the
k-Tails learner that [1] uses), that a run stops at the first step whose
outcome is not C, and that a symbol with several fields counts as err (or
none) if any of its fields is err (or none), in a's output, in the belief's
answer and in `adapt` (decision D43, [1] has one symbol per part). This
module contains no solver code.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass, field
from itertools import product as cartesian

from selfx.mealy import ERR, NONE, Alphabet, Mealy, ModelError, State, Symbol, series_feedback

LISTING = "listing"
FED = "fed"
READINGS = (LISTING, FED)

OK, FAIL = "ok", "fail"
UNKNOWN, NO_PATH = "unknown", "noPath"

# The actions of Fig. 1 of [1], by the letter of their box.
BOXES = {
    "C": "take the transition and update the state of a and the believed state of b",
    "D": "start adapting the belief",
    "E": "consult b to verify the belief and whether to avoid",
    "H": "explain the alternative: input i leads to err, propose path pi",
    "I": "request an explanation about the behaviour of b",
    "J": "send b an explanation request: no known error-free path",
}


class BeliefConflict(ModelError):
    """An observation contradicts a known entry of the belief."""


@dataclass(frozen=True)
class Component:
    """a's own model and a's belief about b, wired as in Definition 2.

    `shared_out` names the output fields of a that b receives. They must be
    the belief's input fields. The belief's output fields are the shared part
    of a's input. The remaining input fields of a are its external part.
    """

    own: Mealy
    belief: Mealy
    shared_out: tuple[str, ...]
    composed: Mealy = field(init=False, repr=False, compare=False)
    shared_in: tuple[str, ...] = field(init=False, compare=False)
    external_in: tuple[str, ...] = field(init=False, compare=False)

    def __post_init__(self) -> None:
        shared_out = tuple(self.shared_out)
        composed = series_feedback(self.own, self.belief, shared_out)
        shared_in = self.belief.outputs.names
        for name in shared_in:
            if name not in self.own.inputs.names:
                raise ModelError(f"belief output {name!r} is not an input field of a")
            answers = set(self.belief.outputs.domain(name))
            receives = set(self.own.inputs.domain(name))
            missing = receives - answers
            if missing:
                raise ModelError(f"the belief can never answer {sorted(map(str, missing))}")
            # Definition 2: the belief's outputs are a's shared inputs. Apart
            # from err and none it may answer nothing that a cannot receive.
            extra = answers - receives - {ERR, NONE}
            if extra:
                raise ModelError(
                    f"the belief can answer {sorted(map(str, extra))} as {name!r}, "
                    "which a cannot receive"
                )
        external_in = tuple(n for n in self.own.inputs.names if n not in shared_in)
        object.__setattr__(self, "shared_out", shared_out)
        object.__setattr__(self, "composed", composed)
        object.__setattr__(self, "shared_in", shared_in)
        object.__setattr__(self, "external_in", external_in)

    # -- parts of symbols ------------------------------------------------------

    def sent(self, a_output: Symbol) -> Symbol:
        """The part of a's output that b receives (o_a^s)."""
        return tuple(a_output[self.own.outputs.position(f)] for f in self.shared_out)

    def kept(self, a_output: Symbol) -> Symbol:
        """The external part of a's output (o_a^e)."""
        return tuple(
            v for f, v in zip(self.own.outputs.names, a_output, strict=True)
            if f not in self.shared_out
        )  # fmt: skip

    def received(self, a_input: Symbol) -> Symbol:
        """The part of a's input that b sends, in the order of the belief's outputs."""
        return tuple(a_input[self.own.inputs.position(f)] for f in self.shared_in)

    def assemble(self, external: Sequence[Hashable], shared: Sequence[Hashable]) -> Symbol:
        """a's input from its external part and the part b sends."""
        values = dict(zip(self.external_in, external, strict=True))
        values.update(zip(self.shared_in, shared, strict=True))
        symbol = tuple(values[f] for f in self.own.inputs.names)
        self.own.inputs.check(symbol)
        return symbol

    def externals(self) -> list[tuple[Hashable, ...]]:
        """Every external part of a's input, first field varying slowest."""
        return list(cartesian(*(self.own.inputs.domain(f) for f in self.external_in)))


def _has(symbol: Symbol, value: str) -> bool:
    return any(v == value for v in symbol)


# -- Algorithm 1 -----------------------------------------------------------------


@dataclass(frozen=True)
class Search:
    status: str  # "ok" or "fail"
    reason: str | None  # None for ok, "unknown" or "noPath" for fail
    path: tuple[Symbol, ...]  # inputs of a, empty for fail


def _candidates(comp: Component, reading: str, pending: Symbol | None) -> list[Symbol]:
    if reading == LISTING:
        return comp.own.inputs.symbols()  # line 9: every input of a
    return [comp.assemble(external, pending) for external in comp.externals()]


def search(
    comp: Component,
    start: tuple[State, State],
    k: int,
    reading: str = LISTING,
    requested: Symbol | None = None,
) -> Search:
    """Algorithm 1 of [1], error avoidance by search. Line numbers refer to
    the listing. In the reading "listing" the requested input is not used,
    as in the listing (note V4). In the reading "fed" its shared part is the
    first pending shared input."""
    if k <= 0:
        raise ValueError("the horizon k must be positive (Algorithm 1 requires k > 0)")
    if reading not in READINGS:
        raise ValueError(f"reading must be one of {READINGS}")
    if start not in set(comp.composed.states):
        raise ModelError(f"{start!r} is not a state of the composition")
    if reading == FED:
        if requested is None:
            raise ValueError("the reading 'fed' needs the requested input")
        comp.own.inputs.check(requested)
        root = (start, comp.received(requested))
    else:
        root = (start, None)
    own, belief = comp.own, comp.belief

    unknown_found = False  # line 1
    visited = {root}  # line 2
    queue: deque = deque()  # line 3
    queue.append((root, ()))  # line 4
    while queue:  # line 5
        node, path = queue.popleft()  # line 6
        if len(path) >= k:  # line 7
            return Search(OK, None, path)  # line 8
        q, pending = node
        for i in _candidates(comp, reading, pending):  # line 9
            q_a, q_b = q  # line 10
            o_a = own.lam[(q_a, i)]  # line 11
            o_a_shared = comp.sent(o_a)
            o_b = belief.lam[(q_b, o_a_shared)]  # line 12
            if _has(comp.kept(o_a), ERR) or _has(o_a_shared, ERR) or _has(o_b, ERR):  # line 13
                continue  # line 14
            if _has(o_b, NONE):  # line 15
                unknown_found = True  # line 16
                continue  # line 17
            q_next = comp.composed.delta[(q, i)]  # line 18
            node_next = (q_next, o_b if reading == FED else None)
            if node_next not in visited:  # line 19
                visited.add(node_next)  # line 20
                queue.append((node_next, (*path, i)))  # line 21
    if unknown_found:  # line 22
        return Search(FAIL, UNKNOWN, ())  # line 23
    return Search(FAIL, NO_PATH, ())  # line 25


# -- Fig. 1: the decision for one input -------------------------------------------


@dataclass(frozen=True)
class Outcome:
    box: str  # the letter of the action in Fig. 1
    search: Search | None = None
    next_state: tuple[State, State] | None = None  # for box C

    @property
    def alternative(self) -> Symbol | None:
        """The alternative input i_alt = pi[0] proposed in box H."""
        return self.search.path[0] if self.box == "H" else None


def decide(
    comp: Component, state: tuple[State, State], i: Symbol, k: int, reading: str = LISTING
) -> Outcome:
    """The decision structure of Fig. 1 of [1] for input i in state (s_a, ŝ_b)."""
    comp.own.inputs.check(i)
    if state not in set(comp.composed.states):
        raise ModelError(f"{state!r} is not a state of the composition")
    q_a, q_b = state
    o_a = comp.own.lam[(q_a, i)]  # A: is a's own transition valid?
    if _has(o_a, ERR):
        found = search(comp, state, k, reading, requested=i)  # F and G
        if found.status == OK:
            return Outcome("H", found)
        return Outcome("I" if found.reason == UNKNOWN else "J", found)
    o_b = comp.belief.lam[(q_b, comp.sent(o_a))]  # B: what does the belief predict?
    if _has(o_b, ERR):
        return Outcome("E")
    if _has(o_b, NONE):
        return Outcome("D")
    return Outcome("C", next_state=comp.composed.delta[(state, i)])


# -- a run with the real partner ----------------------------------------------------


@dataclass(frozen=True)
class RunStep:
    state: tuple[State, State]
    input: Symbol
    outcome: Outcome


@dataclass(frozen=True)
class RunResult:
    steps: tuple[RunStep, ...]
    stopped_at: int | None  # the first step whose outcome is not C, or None


def run(
    comp: Component,
    external_inputs: Sequence[Sequence[Hashable]],
    partner: Callable[[Symbol], Sequence[Hashable]],
    first_shared: Sequence[Hashable],
    k: int,
    reading: str = LISTING,
) -> RunResult:
    """The decision of Fig. 1 in every step of a run with the real partner b.

    In step t, a's input is the external part given for that step and the
    part that b sent in step t-1 (`first_shared` in step 0). `partner` is the
    real b: it receives a's shared output of the step and returns what b
    sends, which is the shared part of a's input in the next step. The run
    stops at the first step whose outcome is not C (our choice)."""
    state = comp.composed.initial
    shared = tuple(first_shared)
    steps = []
    for t, external in enumerate(external_inputs):
        i = comp.assemble(tuple(external), shared)
        outcome = decide(comp, state, i, k, reading)
        steps.append(RunStep(state, i, outcome))
        if outcome.box != "C":
            return RunResult(tuple(steps), t)
        o_a = comp.own.lam[(state[0], i)]
        shared = tuple(partner(comp.sent(o_a)))
        state = outcome.next_state
    return RunResult(tuple(steps), None)


# -- the belief ---------------------------------------------------------------------


def unknown_belief(name: str, inputs: Alphabet, outputs: Alphabet, state: State) -> Mealy:
    """The initial belief of Sec. IV-A of [1]: one state, and every transition
    is a loop with the output none."""
    return Mealy.from_partial(
        name, (state,), state, inputs, outputs, {}, tuple(NONE for _ in outputs.fields)
    )


def adapt(belief: Mealy, state: State, a_output: Symbol, observed: Symbol) -> Mealy:
    """Our belief update rule, not the k-Tails learner of [1]. An unknown entry
    (none in any field, decision D43) takes the observed output as a whole and
    keeps its target. An entry that is already known must agree with the
    observation."""
    belief.inputs.check(a_output)
    belief.outputs.check(tuple(observed))
    current = belief.lam[(state, a_output)]
    if current == tuple(observed):
        return belief
    if not _has(current, NONE):
        raise BeliefConflict(
            f"{belief.name}: {state} on {a_output} answers {current}, observed {tuple(observed)}"
        )
    lam = dict(belief.lam)
    lam[(state, a_output)] = tuple(observed)
    return Mealy(
        belief.name, belief.states, belief.initial, belief.inputs, belief.outputs,
        dict(belief.delta), lam,
    )  # fmt: skip


def belief_from_trace(
    belief: Mealy, observations: Sequence[tuple[Symbol, Symbol]]
) -> Mealy:
    """Apply `adapt` to a belief with one state. Each observation is a's shared
    output in one step and the shared part of a's input in the next step,
    that is, what b answered. Outputs err of a are skipped: such a step sends
    nothing to b."""
    if len(belief.states) != 1:
        raise ModelError("belief_from_trace works on a belief with one state")
    (state,) = belief.states
    for a_output, observed in observations:
        if _has(a_output, ERR):
            continue
        belief = adapt(belief, state, tuple(a_output), tuple(observed))
    return belief
