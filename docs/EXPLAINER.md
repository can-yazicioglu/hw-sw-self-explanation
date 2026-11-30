# Explainer

A walk-through for someone who knows propositional logic, SAT, transition systems and a little temporal logic, and has not used an SMT solver in a project. It starts from what you know, works one scenario completely by hand, does the same for the method of [1], and then goes through the code file by file. At the end there is a 30-minute path and twenty-four questions with short answers.

## 1. The idea in one paragraph

Two systems interact. One of them, the addressee, has a simple picture of the other and expects a certain behaviour. The other one, the explainer, knows more: its own detailed state machine and the conditions it is in. When the expected behaviour cannot happen, the explainer should say why. The method of [3] turns "why" into a question about logic. Write down everything that both sides assume. If all of it together is contradictory, find assumptions of the explainer that can be dropped to make the rest consistent again. Those assumptions are the explanation.

## 2. From SAT to what the solver does here

**SAT.** You know the question "is there an assignment that makes this propositional formula true". A SAT solver answers it and gives the assignment if there is one.

**SMT.** An SMT solver answers the same question for formulas that also talk about other things, for example integers. In this repository the variables for states, inputs and outputs are integers that are used as indices into small finite sets, for example the index of a state. The switches described below are Booleans. So the formulas here could be translated to pure SAT. We use the SMT solver z3 because [3] uses SMT and because it gives two features directly: assumptions and unsatisfiable cores.

**Assumption literals.** Suppose you want to switch a constraint C on and off without rebuilding the formula. Introduce a fresh Boolean variable p and add the implication "p implies C" once. Then ask the solver for satisfiability "under the assumption p". If p is assumed, C must hold. If p is not assumed, the solver is free to make p false and C does not matter. Engine S gives every assumption of the instance such a switch.

**Unsatisfiable core.** If the answer under a set of assumed switches is "unsatisfiable", the solver can name a subset of the switches that is already contradictory together with the rest of the formula. That subset is an unsatisfiable core. A core points to where the conflict lies. It need not be minimal: it may contain switches that have nothing to do with the conflict. You will see below that this matters.

## 3. From transition systems to a formula: bounded unrolling

**Mealy machine.** A transition system with inputs and outputs: a finite set of states, an initial state, and for every state and input symbol exactly one next state and one output symbol. Here input and output symbols are tuples of named fields, for example the device input (op, txen, baud, ctsen, cts).

**Unrolling.** Fix a number of steps k. Create variables for the state before each step (k + 1 of them), the input of each step and the output of each step. Add the constraint "the state before step 0 is the initial state". For every step, every state q and every input symbol s add: if the state is q and the input is s, then the next state and the output are what the machine's tables say. Any assignment that satisfies these constraints is a run of the machine of length k, and every run is such an assignment. This is the construction of bounded model checking that you may know from temporal logic.

**Two machines.** Unroll both machines side by side. Nothing connects them yet. The connection comes from assumptions.

## 4. The method of [3] in the terms of this repository

An instance has the addressee's machine A, the explainer's machine E and a list of assumptions. Each assumption is a condition on a single step, with the range of steps where it must hold. There are three classes.

- Class A, hard: what the addressee expects or does. In the UART case: the driver writes a byte in step 0 and then stays idle.
- Class C, hard: how the two are connected, and the explanation target. In the UART case: the device sees the bus accesses the driver makes, and at the last step the device status equals what the driver expects.
- Class E, soft, each with a weight: the conditions the explainer is in. In the UART case: the transmitter enable bit, the baud clock, the flow-control setting, the CTS line.

The instance is **consistent** at bound k if there is a joint run of length k that satisfies every assumption. If it is not, an **explanation** is a set of soft assumptions whose removal makes the instance consistent. It is **minimal** if no proper subset is also an explanation.

Removing a soft assumption does not claim that the condition is false. It frees the corresponding input: the solver may now choose its value. If freeing the CTS line makes everything fit, then the CTS line is why things did not fit. This is the counterfactual reading that [3] describes.

The greedy algorithm of [3]:

1. Check the unrolling with all assumptions. Satisfiable: nothing to explain.
2. Unsatisfiable: take an unsatisfiable core. Among the soft assumptions in it, pick the one with the highest weight. Put it into the explanation and switch it off.
3. Check again. Repeat until the check is satisfiable.

## 5. One scenario by hand: flow_blocked

Run `make explain S=uart:flow_blocked` to see the same content printed.

**The device.** State = (is the shift register busy, how many bytes wait in the FIFO, and a flag that is set when a character has just finished and nothing is left to send). In each step: a busy shift register finishes its character if the baud clock runs. A written byte enters the FIFO if there was room. If the shift register is now free, a byte waits, the transmitter is enabled and flow control does not hold it back, the next character starts. Flow control holds back only if it is switched on (ctsen = 1) and CTS is deasserted (cts = 0).

**The driver view.** Three states. A write leads to "sending". From "sending" one step without a write leads to "done". Otherwise "ready".

**The assumptions, bound k = 2.**

| Name | Class | Says |
|---|---|---|
| `A.write0` | hard | The driver writes in step 0. |
| `A.idle` | hard | The driver does not write from step 1 on. |
| `C.link` | hard | The device sees the driver's bus accesses. |
| `C.target` | hard | At the last step the device status equals the driver's expectation. |
| `txen` | soft, weight 2 | The transmitter is enabled, at every step. |
| `baud` | soft, weight 2 | The baud clock runs, at every step. |
| `ctsen` | soft, weight 1 | Flow control is switched on, at every step. |
| `cts` | soft, weight 2 | CTS is deasserted, at every step. |

**What the driver expects.** Step 0 is a write, so "sending". Step 1 is idle after "sending", so "done".

**What the device does.** Step 0: the byte enters the FIFO. The shift register is free and the transmitter is enabled, but flow control is on and CTS is deasserted, so no character starts. State HOLD_1, status "sending". Step 1: nothing changes. State HOLD_1, status "sending".

**Consistent?** The target demands "done" at the last step and the device says "sending". All inputs are fixed by the assumptions, so there is no other run. The instance is inconsistent. An explanation is needed.

**Which removals help?** For the status "done" after step 1 the character must start in step 0 and finish in step 1.

- Remove `cts`: the solver may set CTS to asserted. The character starts in step 0 and finishes in step 1. Consistent.
- Remove `ctsen`: the solver may switch flow control off. Then CTS does not matter. Consistent.
- Remove `txen` or `baud`: this only allows the solver to make things worse. Still inconsistent.

So there are exactly two minimal explanations: {cts} and {ctsen}.

**The greedy result.** A minimal conflict among the soft assumptions is {cts, ctsen}: both are needed for the hold. The weights are 2 for `cts` and 1 for `ctsen`, so the greedy step picks `cts`. The next check is satisfiable. The explanation is {cts}: "CTS is deasserted".

**What a non-minimal core does.** With default settings z3 returned a core for this scenario that contained all eight assumptions. Among the soft ones three have weight 2, and our tie rule takes the smallest name, which is `baud`. So the greedy step removed `baud` first, which does not help, and `cts` in the next round. The result {baud, cts} restores consistency and is not minimal. This is why the results are reported for three ways of getting the core.

## 6. Engine G after [1], and one search by hand

**The idea.** In [1] a component a has a complete model of itself and a belief about its partner b. Both are Mealy machines. An input that a does not handle gives the output `err`, and unless stated otherwise the state stays the same ([1], Sec. III-B). An answer of the belief that a does not know yet is the output `none`. The two machines are composed in series with a feedback loop (Definition 2 of [1]): a's shared output goes to the belief in the same step, and the belief's answer becomes the shared part of a's input in the next step. Engine S asks "why can the expectation not be met". Engine G asks "this input is not handled, what now".

**The decision for one input (Fig. 1 of [1]).** If a's own output is `err`, run the error-avoidance search. If it finds a path, propose it (box H). If it met unknown answers, ask b to explain its behaviour (box I). Otherwise send b an explanation request to confirm that there is no error-free path (box J). If a's own output is valid, look at the belief's answer: valid means take the transition (box C), `none` means start adapting the belief (box D), `err` means consult b (box E).

**The search (Algorithm 1 of [1]).** A breadth-first search with one visited set. A transition is valid if no output of a is `err` and the belief's answer is neither `err` nor `none`. The search returns the earliest path in the queue whose length reaches the horizon k. Each search state enters the queue once, with a shortest path to it. So a path of length k comes back only if some search state lies at distance k from the start.

**Two readings.** The listing tries every input of a, including every value of the part of the input that b sends, and its search state is the pair of states. Definition 2 and the text of the example feed the belief's answer back as that part of the next input. Engine G has both: the reading `listing` as printed, and the reading `fed`, which varies only the external part of the input and whose search state is the pair of states together with the pending shared input (notes V1, V2 and V2a in `docs/PAPER_NOTES.md`). Which one the authors use is not known here.

**The example of [1] by hand.** After the trace of Sec. IV-A the software is in S2, the belief of Fig. 4 is in its only state, and the hardware reports H_brake. The demand is P1. S2 does not handle (P1, H_brake), so the output is `err` and the search runs. The belief answers S_eB with H_nR, S_dB with H_spin, S_w with H_power and S_r with H_brake.

- Reading `listing`. From S2 every input with P0 leads to S0, the inputs (P1, H_nR) and (P1, H_spin) lead to S1, and (P1, H_power) stays in S2. After one step all three composed states are visited. So there is a path for k = 1, and for k = 2 the search fails with the reason noPath (box J).
- Reading `fed`. The pending status is H_brake. P0 leads to S0, the belief answers H_nR. From (S0, H_nR): P0 leads back to a visited search state, P1 leads to S1 with S_dB, answer H_spin. From (S1, H_spin): P1 leads to S1 with S_w, answer H_power. This is the same pair of states with another pending input, so it is a new search state. From (S1, H_power) both successors are visited. So the path P0, P1, P1 comes back for k = 3, and for k = 4 the search fails.

Error-free runs of any length exist in both readings: P0 and then P0 again keeps the software in S0. The search does not find them for larger k because it keeps only a shortest way to each search state, and a longer run either visits a search state twice or reaches one by a longer way. In the reading `listing`, for example, (P0, H_nR) and then (P1, H_nR) passes three different states, but S1 is already reached in one step. Engine S, asked the same question without that restriction, finds them (`src/selfx/pathcheck.py`).

**The UART from the driver's side.** The driver is component a, the device is b, and the driver view is the belief. The driver reads each status one step after the device reports it. It writes when asked and requires that the device reports "sending" in the step of each write and "done" one character time after its last write. In the scenario `disabled`: step 0, the driver reads "ready" and writes. Step 1, it reads "sending", reported in step 0, as expected, and idles. Step 2, it reads "sending", reported in step 1, where it expects "done". It does not handle that input, so the search runs from (WAIT, done). In the reading `fed` the pending status is "sending", and WAIT handles no input with "sending": no step is possible, box J, a request to the device. In the reading `listing` the search may pick the status "done" itself and finds a path of length one. Engine S on the device side names the cause, {txen}.

Run `make explain S=controller:example` and `make explain S=uart:disabled` to see both printed.

## 7. The code, file by file

Read them in this order.

1. `src/selfx/mealy.py`. `Alphabet` is a product of named fields. `Mealy` holds the two tables and checks that they are total. `simulate` runs an input word. `product` puts two machines side by side without wiring (the composition of [3]). `series_feedback` and `run_feedback` implement Definition 2 of [1]. `from_partial` completes a partial table with `err` self-loops as in [1]. No solver here.
2. `src/selfx/spec.py`. Pure data. `Ref` names a value at one step (an input field, an output field, the state before or after the step). The formula classes `Eq`, `Same`, `Not`, `And`, `Or`, `Implies`, `Top` build conditions. `Steps` says where an assumption applies. `Assumption` and `Instance` tie it together and validate names and values.
3. `src/selfx/engine_s.py`. The only file that imports z3. `Encoding` builds the unrolling (`_unroll`), compiles formulas (`_compile`), and gives each assumption its switch literal. Every solver gets a z3 context of its own, because the core z3 returns can otherwise depend on what was solved earlier in the same process. `check` asks the solver under a set of switches. `core` reads the solver's core. `reduced_core` shrinks a conflict by deleting soft assumptions one at a time in name order. `explain` is the greedy loop. `all_minimal_explanations` tries subsets by increasing size.
4. `src/selfx/explicit.py`. The solver-free oracle. `replay` simulates. `holds` evaluates a formula on concrete values. `violated` lists broken assumptions of a run. `enumerate_traces` tries every joint input sequence. `layered` keeps the set of reachable joint states step by step.
5. `src/selfx/bruteforce.py`. All minimal explanations by trying every subset with the solver-free check.
6. `src/selfx/cases/windpark.py` and `src/selfx/cases/uart.py`. The models and scenarios as data.
7. `src/selfx/experiments.py` and `scripts/run_all.py`. The comparison experiments and the pipeline that writes `results/`.
8. `src/selfx/engine_g.py`. Engine G. `Component` holds a's model, the belief and the wiring. `search` is Algorithm 1, line by line, with the two readings. `decide` is Fig. 1 for one input. `run` applies `decide` step by step against the real partner. `unknown_belief` is the initial belief of Sec. IV-A of [1]. `adapt` and `belief_from_trace` are our belief rule. No solver here.
9. `src/selfx/reach.py`. The oracle for engine G. It computes the distance layers over valid transitions, the expected result for each horizon, checks a returned path step by step, and decides whether a walk of length k that may revisit states exists. It shares no code with engine G.
10. `src/selfx/pathcheck.py`. The question "is there an error-free run of length k" as an instance for engine S: the two machines, hard assumptions for the wiring and the validity of each step, and in the reading `fed` a register that holds the belief's answer.
11. `src/selfx/cases/turbine_controller.py` and `src/selfx/cases/uart_driver.py`. The example of [1] (Fig. 3 edge by edge, the trace, the scenario of Sec. IV-B) and the UART driver with its belief.
12. `tests/`. `handworked.py`, `lamp.py`, `test_windpark.py`, `test_uart.py`, `test_turbine_controller.py` and `test_uart_driver.py` contain the hand-derived expectations. `instances.py` generates random instances for the property tests, and `test_engine_g.py` random components.

## 8. How the results are checked

- **Expected results derived by hand.** Each scenario test states the trace, all minimal explanations and the greedy result with a reduced core as derived on paper. In one case such an expectation disagreed with the engine and was right: the wind park model had an error (decision D13).
- **Independent oracles.** Engine S must agree with the layered checker on every test instance, and with the trace enumerator wherever the instance is small enough for it (the random instances and the UART scenarios with a single write). Its explanations are compared with the brute-force set of minimal explanations. Every satisfying run the solver returns is replayed without the solver.
- **Planted faults.** `scripts/planted_faults.py` passes deliberately wrong models, missing assumptions and wrong bounds to the check functions of the test suite and requires them to fail. One fault is caught by an assertion in the script that repeats a test.
- **Two methods for every result number.** `scripts/recompute_from_logs.py` recomputes the quoted result numbers of engine S from the stored logs without importing the package. For engine G it checks the second method stored next to each value and recounts the counts of the block. The model sizes are computed from the code and asserted in tests.
- **Engine G.** The paths and boxes for the example of [1] and the UART scenarios are derived by hand in `tests/test_turbine_controller.py` and `tests/test_uart_driver.py`. On random components engine G must give the result that the oracle computes from distance layers, and every returned path must pass the oracle's step-by-step check. A returned path is an error-free run, so the solver-free checker must find one on the instance that engine S also answers (`src/selfx/pathcheck.py`), and where it finds none engine G must fail. On random instances engine S agrees with the checker, and the checker agrees with the oracle's walks. Ten planted faults (wrong transitions, a wrong belief, a wrong horizon, faults inside the engine and the oracle, a missing assumption in the error-free run question) must be caught (`scripts/planted_faults.py g`).
- **Gates.** `scripts/gate.sh N` runs all checks of a phase and logs the result in `docs/VERIFICATION.md`.

## 9. The 30-minute path

1. Read sections 1 to 5 of this file (10 minutes).
2. Run the one command and read its output next to section 5:

   ```sh
   make explain S=uart:flow_blocked
   ```

3. Read `src/selfx/cases/uart.py` from top to bottom (5 minutes). Then the function `explain` in `src/selfx/engine_s.py` (5 minutes).
4. Make three small changes, one at a time, and run `.venv/bin/python -m pytest -q tests/test_uart.py` after each. Undo each change afterwards with `git checkout src`.

   - **Change the weights.** In `src/selfx/cases/uart.py` set `W_SETTING = 3`. Prediction: where flow control is involved the greedy step now picks `ctsen`, so the scenario tests `flow_blocked` and `burst_blocked` fail at the line that compares the greedy result. The new answers are minimal explanations too. Only the choice changed.
   - **Break the device.** In `device_step` replace `finished = busy == 1 and i["baud"] == 1` with `finished = busy == 1`. Prediction: a stopped clock no longer matters. The scenario tests `no_clock` and `disabled_no_clock` fail, and so do several other tests that rely on the clock. This is what a planted fault looks like.
   - **Use a wrong bound.** In `SCENARIOS` change the bound of `burst_blocked` from 3 to 2. Prediction: at bound 2 the driver still expects "sending", there is nothing to explain, and the scenario test `burst_blocked` fails, together with the test that checks that every scenario is a mismatch.

   The test `tests/test_explainer_changes.py` makes these three changes in a temporary copy and checks that the named tests fail, so this list stays true.

5. Optional, for engine G: read section 6 and run `make explain S=controller:example`. The output lists the box and the path for each horizon, as derived in section 6.

## 10. Twenty-four questions and short answers

1. **What is a Mealy machine and why use it here?** A finite state machine whose output depends on state and input. Both papers model reactive systems this way, and a finite machine can be unrolled into a formula.
2. **What is an explanation in this framework?** A set of the explainer's soft assumptions whose removal makes expected and perceived behaviour consistent. It is defined in [3].
3. **Why does removing an assumption explain anything?** Removal frees the condition. If freeing it lets the expected behaviour happen, the condition is a cause of the mismatch in the counterfactual sense.
4. **What is the difference between hard and soft assumptions?** Hard ones always hold: what the addressee expects, the wiring and the target. Soft ones are the explainer's conditions and are the only candidates for an explanation.
5. **What is an unsatisfiable core?** A subset of the assumed switch literals that is already contradictory with the formula. It need not be minimal or unique.
6. **Why can the greedy result be not minimal?** Because the core may contain assumptions that are not needed for the conflict, and because two cores can share an assumption. In both cases an assumption is removed that a later removal makes redundant.
7. **How do you know your engine is right?** On random instances it agrees with two solver-free checkers and a brute-force search. On the scenarios it agrees with the layered checker and the brute-force search, and with the trace enumerator where the scenario is small enough. Every model it returns is replayed without the solver.
8. **Why two solver-free checkers?** The trace enumerator is the definition written as code and only works for tiny instances. The layered search is fast enough for the case studies. They check each other.
9. **Why is the layered search correct?** Every assumption here constrains single steps. So whether a step is allowed depends only on the step number, the joint state and the joint input, and reachable state sets can be computed step by step.
10. **What was taken from the DATE paper?** The method, reimplemented from the description. The wind park model here is a reconstruction from the paper's prose, and the engine returns the explanation the paper reports on it. The authors' model and their numbers are not reproduced.
11. **What does this repository add?** A small new use case (a UART transmitter and its driver), the comparison of the greedy choice with all minimal explanations on it, engine G with two readings of its search, the comparison of the two engines on the UART, and the checking infrastructure. It is an exercise, not a research result.
12. **Why a UART?** It is a simple device where the hardware knows things the driver does not: enable bit, clock, flow control. That is the situation in which a hardware explanation for low-level software makes sense.
13. **How big is an explanation?** As a subset of n soft assumptions it needs n bits. As an index into a table of the distinct explanations that both sides hold it needs the logarithm of the table size, rounded up.
14. **What would real-time use look like?** [3] names precomputed explanations for anticipated situations as a plan. Here a table for a small family of situations is computed offline and a lookup replaces the solver at run time.
15. **What do the timings mean?** They are Python measurements on a virtual machine. They show that building the formulas dominates at these sizes. They are not comparable with the papers and say nothing about hardware.
16. **What is the bound k and how is it chosen?** The number of steps that are unrolled. For each UART scenario it is the earliest step count at which the driver's expectation and the device differ, and a test checks that smaller bounds are consistent. For the wind park it is seven, the bound of the smallest configuration in Table III of [3]. There the mismatch can be explained from bound five on, and shorter bounds give a hard conflict.
17. **What happens if the hard assumptions contradict each other?** No removal of soft assumptions can help. The engine reports this as a separate outcome. In the wind park model it happens for bounds that are too short to reach normal operation.
18. **Why three core modes?** z3's default cores were far from minimal, which hid the behaviour of the greedy choice. So there is one mode with z3's own minimisation and one with a reduction over the soft assumptions that depends on the instance only. The code review also showed that z3's cores depended on earlier solver calls, which is why every run has its own solver context.
19. **What are the main limitations?** The paper [3] was read through a tool. The wind park model is a reconstruction. Assumptions are single-step conditions. The UART model is coarse. Engine G implements Algorithm 1 of [1] in two readings, rebuilds the belief of Fig. 4 with a simple rule of ours instead of k-Tails, does not adapt the belief during a run, and runs the UART scenarios with a driver of our own.
20. **What could come next?** Learn the belief with passive k-Tails and repeat the simulation of [1] in spirit. Put engine G on the device side, so that the hardware avoids an overrun and explains it. Look at what a table-based explanation costs in real hardware. Extend assumptions to conditions over several steps.
21. **What does engine G do that engine S does not?** It is run by the component that has a problem: an input its own model does not handle. It looks for an error-free way forward under its belief about the partner, or asks the partner. Engine S is run by the explainer and names the conditions that keep the expectation from being met.
22. **Why two readings of Algorithm 1?** The listing tries every input of a and keeps only the pair of states, while Definition 2 and the text of the example feed the belief's answer back as the next shared input. On the example of [1] the two give paths up to length one and three. We could not settle from the paper which one is meant, so both are reported.
23. **Why does the search stop at length three in the reading `fed`, and at length one in the reading `listing`, when longer error-free runs exist?** Each search state enters the queue once, with a shortest path to it, so a path of length k comes back only if a search state lies at distance k. A longer run visits a search state twice or reaches one by a longer way than the shortest. Engine S finds such runs because its unrolling allows both.
24. **How do you know engine G is right?** The results on the example and on the UART were derived by hand and are written into the tests. On random components a second method (distance layers) predicts every result, and every path is checked step by step. Planted faults in the engine, the oracle and the models are caught.
