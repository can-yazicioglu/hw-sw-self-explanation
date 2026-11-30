# Paper notes

Notes in our own words. Section numbers refer to the papers. `SOURCES.md` says how each paper was read.
The papers are the authority. Where these notes and a paper disagree, the paper is right and the note is a bug.

## [3] Alkhiyami, Martino, Fey (DATE 2026)

Read through a text reading tool, not on the typeset pages (see `SOURCES.md`). Section 4 of these notes lists what a reader with the PDF should check by eye.

### 1. What the paper does

- Goal (Sec. I): when the behaviour one system expects from another differs from what it perceives, the second system should explain the difference. An explanation is a subset of assumptions that keeps expected and perceived behaviour from matching.
- Contributions named (Sec. I): a modelling approach that does not need complete specifications, a reduction of self-explanation to bounded model checking and SMT solving, and case studies.

### 2. Definitions and algorithm

- Mealy machine (Sec. III-A): a tuple with a finite state set Q, input alphabet, output alphabet, transition function, output function and initial state q0. Transition and output functions are total.
- Assumption (Sec. III-A): a set of permitted input and output sequences. It can express a condition at one time step (example: a wind speed value at a given step) or over all steps (example: a wind speed bound). Behaviour that is missing from the state machine can be written as assumptions.
- Bounded unrolling (Sec. III-B, Eq. 1 to 3): the machine is unrolled for k steps from q0. The assumptions are conjoined. The paper uses standard bounded model checking with Mealy machines plus assumptions.
- Bound k (Sec. III-B): two statements. If no path exists for a bound, the bound is increased. The minimal k that leads to a mismatch is sought. The algorithm listing itself takes k as given.
- Roles (Sec. IV): explainer E and addressee A. M_E is the explainer's own model. M_A is the explainer's state space as the addressee sees it.
- Assumption classes (Sec. IV-A): Gamma_A (the addressee's expectations, for example issued commands), Gamma_E (the explainer's environmental and internal conditions, not known to the addressee), Gamma_C (connectivity, the exchange of commands and feedback).
- Hard and soft (Sec. IV-A): Gamma_A and Gamma_C are hard. Gamma_E is soft. Explanations are drawn from Gamma_E only.
- Explanation target (Sec. IV): T is a subset of Gamma_C. Sec. IV-B gives it the form that both models end in the same final state, written as an equality of the two states at step k.
- Explanation (Sec. IV-A): if T cannot be achieved, a minimal subset E of Gamma_E whose removal lets T be achieved.
- Weights (Sec. IV-A): a function from Gamma_E to the natural numbers. The paper calls the values penalties for removed assumptions.
- Formalisation (Sec. IV-B, Eq. 4 to 7): the joint unrolling is the conjunction of both unrollings. All three assumption classes are conjoined. If the result is satisfiable, no explanation is needed. If it is unsatisfiable, the highest-weighted soft assumption inside an unsatisfiable core is selected (Eq. 7 uses argmax). After Eq. 7 the paper says that several minimal cores can exist, that these cores "may not overlap", and that the solver may return a core that is not minimal. It handles this with a greedy approach over one core.
- Algorithm (Sec. V), in our words:
  1. Start with an empty explanation.
  2. Build the joint unrolling with all assumptions.
  3. While the solver answers "unsatisfiable": take the soft assumptions that occur in the unsatisfiable core, order them by weight, move the highest-weighted one into the explanation, and check again without the assumptions in the explanation.
  4. Return the explanation.
- Properties claimed (Sec. V): the explanation is causal (the removed assumptions are linked to the inconsistency) and counterfactual (without them consistency is restored).
- Open points named by the authors: several minimal explanations can exist and the algorithm picks one by a heuristic order, exploring all of them is future work (Sec. V). Solving the bounded instances at run time is not feasible for real-time use, so the authors plan to explore storing precomputed explanations for anticipated situations (Sec. VIII).

### 3. Case studies and reported results

- Wind park and turbine (Sec. VI-A, VII-A). The park is the addressee and sees three outward states: shutdown, reduced speed, normal operation. The turbine is the explainer. Internal states named: power ramp up, power ramp down, synchronisation connect, synchronisation disconnect, acceleration, deceleration, blade adjustment, yaw alignment.
- Table I, in our words. A.1: the park keeps issuing the command "normal operation". C.1: the outward states are exclusive. C.2: if the park commands normal operation, the turbine must be in normal operation. E.1: the wind speed is above the threshold. E.2: the battery power is within safe limits. E.3: if the wind speed is above the threshold, the turbine must go to blade adjustment. E.4: if the battery power is below the threshold, the turbine goes to reduced speed.
- Reported result (Sec. VII-A): the unsatisfiable core is given as {A.1, C.2, E.3}. After removing E.1 no assumption is violated and the target is satisfied. The explanation is the wind speed assumption E.1.
- Traffic controller and vehicles (Sec. VI-B, VII-B). The controller is the addressee with three outward states: stop, slow, proceed. Each vehicle is an explainer with nine internal states. Table II has one A assumption, three C assumptions and ten E assumptions for two vehicles. Reported core {A.1, C.2, E.1, E.3}, explanation {E.1} (vehicle 1 detects a pedestrian).
- Scalability (Sec. VII-C): Table III enlarges the turbine model (10, 17, 24, 31 explainer states with k = 7, 14, 21, 28). For the smallest configuration the text of that section gives the count ten as well and lists eleven states by name, the three outward ones and the eight internal ones. Table IV raises the number of vehicles from 1 to 10 at k = 11. CPU time, memory, clause and variable counts are reported. We do not use or compare these numbers.
- Not found in the paper by our reading: the transition tables of the turbine and vehicle models, the weight values, the solver name and version, the machine.

### 4. Check by eye (for a reader with the PDF)

1. Table I and Table II: the wording and numbering of the assumptions as given above.
2. Sec. VII-A: the printed core {A.1, C.2, E.3} and the removed assumption E.1.
3. Sec. IV-A: that weights are described as penalties and that Eq. 7 and the listing take the highest weight first.
4. Sec. V: the algorithm listing has the steps given above and no loop over k.
5. Sec. IV-B: the form of the target constraint (equal final states).
6. Sec. IV-B after Eq. 7: the sentence about several minimal cores and whether they overlap.
7. Sec. VII-C and Table III: the text and the table give the count ten for the smallest turbine configuration, and the text lists eleven states by name for it (the three outward states and eight internal ones).

### 5. Points we are unsure about

- U1. The core printed for the wind park case contains E.3 and not E.1, and the removed assumption is E.1. With the algorithm as we read it, only soft assumptions inside the core are candidates. We do not know the reason (numbering, a non-minimal core, or the encoding). We draw no conclusion from it.
- U2. Weights are called penalties and are used with argmax. We follow the listing: the highest weight is removed first.
- U3. How k is chosen in the experiments is not stated. We treat k as a parameter.
- U4. The two machines have different state sets, so "same final state" needs a mapping. The paper does not print it. We compare an outward state that both machines output.
- U5. Whether the target is checked only at the last step. We check it at the last step, following Sec. IV-B.
- U6. What the algorithm returns when the hard assumptions alone are unsatisfiable. We did not find this case discussed. Our engine reports it as a separate outcome.
- U7. Tie-breaking between equal weights is not stated. We break ties by name.

## [1] Göttsch and Fey (IEEE Embedded Systems Letters, 2026)

Read in full on the pages.

### 1. What the paper does

- A self-explainable component a and its partner b are Mealy machines. a has a complete model of itself and a belief model of b that can be incomplete and is adapted (Sec. I, III).
- Contributions named (Sec. I): the formalisation with an adaptable belief, an error-avoidance algorithm based on breadth-first search that returns an alternative path or an explanation request, and a separation of types of explanations and explanation requests.

### 2. Definitions

- Definition 1: M = (S, s0, Sigma, Omega, delta, lambda) with total transition and output functions. The paper works with deterministic machines and says the extension to nondeterministic ones is possible (Sec. III-A, V).
- Alphabets are products of an external and a shared part. For the belief the paper simplifies: the belief's inputs are a's outputs, its outputs are a's inputs, and it has no external part (Sec. III-A).
- Input completeness (Sec. III-B): an input that is not admissible in a state gives the output `err` and, unless stated otherwise, a self-loop. Unknown behaviour in the belief is a self-loop with output `none`.
- Definition 2, series composition with feedback loop: states are pairs. The composed input alphabet is the first machine's input alphabet. The first machine's shared output is the second machine's input. The composed output is the first machine's external output together with the second machine's output. The second machine's output becomes the shared part of the next input.

### 3. Process and algorithm

- Decision structure (Sec. III-C, Fig. 1). For an input i in state (s_a, belief state):
  - a's own output is valid and the belief predicts a valid output: take the transition, update both states.
  - a's own output is valid and the belief predicts `none`: adapt the belief once the real output is observed.
  - a's own output is valid and the belief predicts `err`: ask b to verify the belief and whether to avoid.
  - a's own output is `err`: run the error-avoidance search. If a path is found, explain that input i leads to an error and propose the path. If the search met unknown transitions, ask b to explain its behaviour. Otherwise send b an explanation request to confirm that there is no error-free path.
- Valid transition (Sec. III-D): a's external and shared outputs are not `err`, and the belief's output for a's shared output is neither `err` nor `none`.
- Algorithm 1 (Sec. III-D): breadth-first search over the composed state space from the current state with a visited set and a queue of (state, path) pairs. A dequeued entry whose path has length at least k is returned as (ok, path). For every input of a, candidates with an `err` output are skipped, candidates whose belief output is `none` set a flag and are skipped, and unvisited successors are enqueued. When the queue is empty the result is (fail, unknown) if the flag is set and (fail, noPath) otherwise.
- Cost for deterministic models (Sec. V): the product of the two state counts and a's input alphabet size.

### 4. Case study

- Modules (Fig. 2): wind sensor (classes W0 to W3), hardware b, software a, wind park (demand P0, P1). Hardware reports HnR, Hspin, Hpower, Hbrake. Software sends SeB, SdB, Sw, Sr.
- Fig. 3 gives both machines (hardware H0 to H3, software S0 to S2). Erroneous transitions are not drawn, and the caption says that every state also has a self-loop with the output err. The figure is transcribed edge by edge in `src/selfx/cases/turbine_controller.py`: fourteen edges of the hardware, eight of the software, each with its label as printed (the bar over S_eB written "not S_eB"). Every input that no drawn edge takes is an err self-loop. A test checks both machines on every input against a rule written state by state.
- Sec. IV-A: the belief starts as one state with only `none` loops. A five-step trace and five wind classes are given. Passive k-Tails adapts the belief. Fig. 4 shows an early belief with one state.
- Timing that we derived from the trace and Fig. 3 (not stated as a rule in the paper): at each step the hardware reacts to the wind class of that step and to the software output of the previous step, starting from SeB. With this reading the trace of Sec. IV-A is reproduced exactly by the machines of Fig. 3 (`tests/test_turbine_controller.py`).
- The belief of Fig. 4 pairs each command of the trace with the status that a reads in the next step. Our update rule (fill an unknown answer with the observed one) rebuilds it from the trace. The paper uses passive k-Tails, which is not implemented here.
- Sec. IV-B: after the trace a is in S2 and b is in H0. The next input with demand P1 and status Hbrake is erroneous. Relaxing P1 to P0 gives the transition to S0 with output SeB, for which the belief predicts HnR, and HnR is valid for both demands in S0. The paper reports an error-free path of length 3.
- Sec. IV-C: a 3000-step random simulation. Reported: 279 avoided erroneous transitions, a belief of 53 states, 93.3 percent prediction accuracy. Seeds and k-Tails parameters are not given, so we do not try to match these numbers.

### 5. Points we are unsure about

- V1. Algorithm 1 iterates over all inputs of a. An input has a shared part that, by Definition 2, comes from the partner's previous output. The listing does not show whether or how the shared part of candidate inputs is restricted. The narrative of Sec. IV-B uses the belief's predicted output as the next shared input. Engine G implements both possibilities as two readings, `listing` and `fed` (decision D29). The question stays open.
- V2. With the listing as we read it, a state is enqueued at most once, with a shortest path to it, so the search returns a path of length k only if some composed state lies at distance k from the start. The early belief of Fig. 4 has one state and a has three, so the composition has three states, and from the state of Sec. IV-B both other states are reached in one step. A literal implementation then returns a path only for k = 1 from the state of Sec. IV-B, and engine G in the reading `listing` returns exactly this (`tests/test_turbine_controller.py`). The paper reports a path of length 3. We do not know how the authors' implementation counts length or treats revisits. This needs the authors' code or a statement from them, and we make no claim about it.
- V2a. If the search state also holds the pending shared input and only the external part of an input is varied, the path P0, P1, P1 of length 3 exists from the state of Sec. IV-B and starts with the relaxed demand that the paper describes. Engine G in the reading `fed` returns this path for k = 3, and no path for k = 4 or more. The path passes the pair of states (S1, belief state) twice, with different pending inputs. At the start the pending shared input is the shared part of the requested input, afterwards the belief's answer (decision D30). In this example both candidates for the start value are H_brake, the status the hardware reported and the belief's answer to S_r. This is one reading under which the reported length comes out. We do not know whether it is the authors' reading.
- V3. The horizon k used in Sec. IV-B is not stated.
- V4. The requested input is an argument of Algorithm 1 but is not used in the listing body. In the reading `fed` engine G uses its shared part as the first pending shared input.
- V5. The parameters of k-Tails are not given.
- V6. Fig. 1 describes the decision for one input. It does not say whether a takes its own transition while the belief is being adapted (box D), or what a does after it has sent an explanation or a request (boxes E, H, I, J). Engine G reports the box and a run stops there (decision D37).
