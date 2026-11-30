# hw-sw-self-explanation

A small reimplementation and exercise: the SMT-based self-explanation method of Alkhiyami, Martino and Fey [3] and the model-based method of Göttsch and Fey [1], each written from its paper and checked against solver-free oracles, and a new use case with a UART transmitter (hardware) and its driver (low-level software).

[![CI](https://github.com/can-yazicioglu/hw-sw-self-explanation/actions/workflows/ci.yml/badge.svg)](https://github.com/can-yazicioglu/hw-sw-self-explanation/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

## Main result

The method of [3] models two interacting systems as Mealy machines with assumptions. If the behaviour that one system (the addressee) expects cannot be matched by the other (the explainer), the explainer removes soft assumptions until both agree again. The removed assumptions are the explanation. The paper picks them greedily from an unsatisfiable core and names the search for all minimal explanations as future work. This repository implements the greedy method, computes all minimal explanations as well, and compares the two on eight scenarios.

<!-- BEGIN:headline -->
- 8 mismatch scenarios. 4 of them have more than one minimal explanation.
- With a reduced core the greedy result is a minimal explanation in 8 of 8 scenarios and a smallest one in 7 of 8.
- With a core that z3 minimises itself: minimal in 8 of 8, smallest in 7 of 8.
- With the core z3 returns by default: minimal in 2 of 8, smallest in 2 of 8.
- Precomputed table for 32 anticipated UART situations: 26 need an explanation, 8 distinct table entries (the empty explanation included), 3 bits as a table index against 4 bits as a subset of the soft assumptions.
<!-- END:headline -->

<!-- BEGIN:scenarios -->
| Scenario | Bound | All minimal explanations | Greedy, reduced core | Greedy, z3 core, minimised | Greedy, z3 core, default |
|---|---|---|---|---|---|
| `uart:burst_blocked` | 3 | {ctsen}, {cts@0, cts@1} | {cts@0, cts@1} (minimal, not smallest) | {cts@0, cts@1} (minimal, not smallest) | {baud, cts@0, cts@1} (not minimal) |
| `uart:disabled` | 2 | {txen} | {txen} | {txen} | {baud, cts, txen} (not minimal) |
| `uart:disabled_no_clock` | 2 | {baud, txen} | {baud, txen} | {baud, txen} | {baud, cts, txen} (not minimal) |
| `uart:flow_blocked` | 2 | {cts}, {ctsen} | {cts} | {cts} | {baud, cts} (not minimal) |
| `uart:late_enable` | 4 | {txen@0-2} | {txen@0-2} | {txen@0-2} | {baud, cts, txen@0-2} (not minimal) |
| `uart:no_clock` | 2 | {baud} | {baud} | {baud} | {baud} |
| `windpark:high_wind` | 7 | {E.1}, {E.3} | {E.1} | {E.1} | {E.1} |
| `windpark:low_battery` | 7 | {E.2}, {E.4} | {E.2} | {E.2} | {E.1, E.2} (not minimal) |
<!-- END:scenarios -->

How to read the table. "Minimal" means that no proper subset of the explanation restores consistency. "Smallest" means a minimal explanation with the fewest assumptions. The three greedy columns run the same algorithm and differ only in where the unsatisfiable core of each round comes from (see [Results](#results)). Only `windpark:high_wind` is the scenario of [3], run on our reconstruction of the wind park model (see below). The other wind park row is our own variant of it, in which `E.1` and `E.2` state other conditions than in Table I of [3]: the wind speed is below the threshold and the battery power is below its threshold. All entries are observations about our implementation, our encoding and our tie rule with one solver version. They say nothing about the implementation of the authors of [3], which we have not read.

![Timeline of the scenario burst_blocked: what the driver expects and what the device does](figures/uart_burst_blocked.svg)

Engine G after [1] answers another question: a component whose own model does not handle the input it receives searches for an error-free alternative or asks its partner for an explanation. On the UART use case both engines flag the same scenarios: the driver stops at step t where t is the earliest bound at which engine S finds a mismatch. Engine S names a cause. Engine G sends the device an explanation request in the reading `fed` (no error-free path is known), and in the reading `listing` it proposes a path of one step for the horizon one (see [Engine G and the comparison](#engine-g-and-the-comparison)).

## Quick start

One command sets up a virtual environment from the lock file, runs the tests, regenerates every result and compares it with the stored ones:

```sh
make setup && make check
```

It is tested with Python 3.13 and takes several minutes. Graphviz is not needed.

To explain one scenario by hand:

```sh
make explain S=uart:flow_blocked
```

## What was reimplemented from which paper

**[3] Alkhiyami, Martino, Fey (DATE 2026).** Engine S (`src/selfx/engine_s.py`) follows the paper: bounded unrolling of both Mealy machines, hard assumptions (the addressee's expectations and the connectivity, which includes the explanation target), soft assumptions (the explainer's conditions) with weights, and the greedy loop that moves the highest-weighted soft assumption of an unsatisfiable core into the explanation until the check is satisfiable.

The wind park case study is a reconstruction and not a reproduction of the authors' model:

- From the paper: the roles, the three outward states, the names of the eight internal turbine states, and the seven assumptions of Table I with their numbering.
- Ours, because the paper does not print it: all transitions, the mapping from internal to outward states, the encoding of each assumption, one wiring assumption, and the weights. The authors' archive [4] was not opened (see `docs/SOURCES.md`), and no code or model comes from it.
- We could read the paper only through a text reading tool and not on the typeset pages (details in `docs/SOURCES.md`). `docs/PAPER_NOTES.md` lists what a reader with the PDF should check by eye.

On this reconstruction engine S returns the explanation that the paper reports for the scenario in which the park commands normal operation while the wind speed is above the threshold: the wind speed assumption `E.1`. Two things are worth knowing about this result. In our model `E.1` (the wind speed fact) and `E.3` (the rule that sends the turbine to blade adjustment) are both minimal explanations, so the weights decide. We chose weights that rank a condition above a rule, which selects the reported explanation, and with the opposite ranking the same algorithm returns `E.3` (`tests/test_windpark.py`). The paper does not print its weights.

Three more points where our reconstruction and the printed paper differ or where we had to choose. The bound seven is the bound of the smallest configuration in Table III of [3]. For that configuration the paper gives the count ten, in the text and in Table III, and lists eleven turbine states by name, the same eleven as our model (the three outward states and the eight named internal ones). For this scenario the paper prints the core `{A.1, C.2, E.3}`, while every core in our model contains both `E.1` and `E.3`. We do not know the reasons and draw no conclusion from these differences.

The traffic controller case study of [3] is not built. The paper gives its assumption table and state names but no transitions, and a second reconstruction would add little.

**[1] Göttsch and Fey (IEEE Embedded Systems Letters, 2026).** Read in full. Engine G (`src/selfx/engine_g.py`) follows the paper. Component a has a complete model of itself and a belief about its partner b. Both are Mealy machines with the output `err` for an input that is not handled and the output `none` for an unknown answer of the belief, and they are composed in series with a feedback loop (Definition 2). For each input the decision structure of Fig. 1 leads to one of these actions: take the transition, start adapting the belief, consult b, or run the error-avoidance search of Algorithm 1 and then propose an alternative path, request an explanation of b's behaviour, or send b an explanation request. Engine G reports which box of Fig. 1 applies. A run stops as soon as a box other than taking the transition applies, so the belief is not adapted during a run.

We are unsure how the part of an input that b sends is chosen during the search. The listing of Algorithm 1 tries every input of a, while Definition 2 and the text of Sec. IV-B feed the belief's answer back as the next shared input (notes V1 and V2a in `docs/PAPER_NOTES.md`). Engine G therefore has two readings, reported side by side. The reading `listing` takes the listing as printed: its search state is the pair of states, and it tries every input of a. The reading `fed` feeds the belief's answer back as the next shared input and varies only the external part of the input. Its search state is the pair of states together with that pending input. We do not know which reading the authors' implementation uses.

The wind turbine controller example of the paper (`src/selfx/cases/turbine_controller.py`):

- From the paper: both machines of Fig. 3, transcribed edge by edge, the trace and the wind classes of Sec. IV-A, the belief of Fig. 4, and the state and the input of Sec. IV-B.
- Ours: the timing with which the trace is replayed (the paper does not say how the wind classes line up with the steps, or which command the hardware sees at the start, and with ours the machines of Fig. 3 produce the printed trace), the order in which the search tries inputs, and the rule that builds the belief from the trace. The paper adapts its belief with passive k-Tails, which is not implemented here. Our rule fills unknown answers with observed ones, and on the printed trace it gives the belief of Fig. 4.

In Sec. IV-B the paper relaxes the high power demand to the low one and reports an error-free path of length three. In the reading `fed` engine G returns a path of length three for the horizon three, and it starts with that relaxation. In the reading `listing` it returns a path only for the horizon one. Both are in the second table of [Engine G and the comparison](#engine-g-and-the-comparison). The simulation of Sec. IV-C is not repeated: it needs k-Tails, and its seeds and parameters are not given.

**[2] Fey, Fränzle, Drechsler (REW 2022).** A conceptual framework for self-explanation that [1] and [3] cite as earlier work. We read its abstract only, and nothing here rests on it.

## The UART use case

The explainer is a memory-mapped UART transmitter with a shift register and a two-entry transmit FIFO. It has a transmitter enable bit, needs a running baud clock to finish a character, and supports CTS flow control that can be switched on and that holds back only the start of the next character. The addressee is the view a simple driver has of the device: ready, sending, done. One step of the model is one character time. The device is our own design from generic UART behaviour and models no particular chip (`src/selfx/cases/uart.py`).

<!-- BEGIN:models -->
| Machine | States | Input symbols |
|---|---|---|
| Wind park view (addressee) | 3 | 3 |
| Wind turbine (explainer) | 11 | 36 |
| UART driver view (addressee) | 3 | 2 |
| UART transmitter (explainer) | 7 | 32 |
| Wind turbine software of [1] (component a) | 3 | 8 |
| Wind turbine hardware of [1] (partner b) | 4 | 16 |
| UART driver (component a) | 3 | 6 |
<!-- END:models -->

Under nominal conditions the driver view and the device status agree for every action sequence up to seven steps (`tests/test_uart.py`). In six scenarios they do not:

| Scenario | What happens in the device |
|---|---|
| `disabled` | The transmitter is disabled. The written byte waits in the FIFO. |
| `no_clock` | The baud clock is stopped. The character stays in the shift register. |
| `flow_blocked` | Flow control is on and CTS is deasserted. The byte waits in the FIFO. |
| `disabled_no_clock` | Two independent obstacles at once: the transmitter is disabled and the baud clock is stopped. |
| `burst_blocked` | Two writes while CTS is deasserted fill the FIFO. CTS is asserted afterwards and the device starts to send. |
| `late_enable` | Three writes before the transmitter is enabled. The third byte is lost and the rest is sent late. |

In all six the driver sees the status "sending" at a step where it expects "done".

The soft assumptions are the conditions the hardware knows and the driver does not: the enable bit, the baud clock, the flow control setting and the CTS line. For each scenario the trace, the set of all minimal explanations and the greedy result with a reduced core were derived by hand and are written down in `tests/test_uart.py`.

## Engine G and the comparison

Engine S explains why the explainer cannot behave as the addressee expects: its answer is a set of the explainer's conditions. Engine G is run by a component whose own model does not handle the input it receives: it searches for an error-free alternative or asks its partner for an explanation. On the UART use case the two meet as follows (`src/selfx/cases/uart_driver.py`):

- The driver is component a and the device is its partner b, as the software and the hardware are in the example of [1]. The driver's belief about the device is the driver view, the addressee model of the engine S scenarios.
- The driver is our own design. It requires that the device reports "sending" in the step of each write and "done" one character time after its last write. It reads only the status, so a byte lost to an overrun still shows "sending" (`late_enable`). Any other status is an input it does not handle.
- The driver reads a status one step after the device reports it (the feedback loop of Definition 2).

<!-- BEGIN:engine_g -->
- UART: engine S finds a mismatch in 6 of 7 scenarios. In 6 of these 6 the driver of engine G meets its erroneous transition at step t, where t is the earliest bound at which engine S finds the mismatch.
- In 1 of 7 scenarios neither engine reacts, up to bound 8 and in 8 steps.
- Reading fed: in 6 of 6 mismatch scenarios engine G answers with an explanation request to the device for every horizon from 1 to 6 (box J). Engine S names conditions of the device.

| Scenario | Engine S: earliest bound with a mismatch | Engine G: the driver stops at step | Engine S: explanation, reduced core | Engine G, reading listing | Engine G, reading fed |
|---|---|---|---|---|---|
| `uart:burst_blocked` | 3 | 3 | {cts@0, cts@1} | H for k = 1, J for k = 2 to 6 | J for k = 1 to 6 |
| `uart:disabled` | 2 | 2 | {txen} | H for k = 1, J for k = 2 to 6 | J for k = 1 to 6 |
| `uart:disabled_no_clock` | 2 | 2 | {baud, txen} | H for k = 1, J for k = 2 to 6 | J for k = 1 to 6 |
| `uart:flow_blocked` | 2 | 2 | {cts} | H for k = 1, J for k = 2 to 6 | J for k = 1 to 6 |
| `uart:late_enable` | 4 | 4 | {txen@0-2} | H for k = 1, J for k = 2 to 6 | J for k = 1 to 6 |
| `uart:no_clock` | 2 | 2 | {baud} | H for k = 1, J for k = 2 to 6 | J for k = 1 to 6 |
| `uart:nominal` | none up to 8 | none in 8 steps | none needed | no search | no search |
<!-- END:engine_g -->

How to read the table. Box H of Fig. 1 of [1] proposes an alternative path. Box J sends the partner an explanation request, because no error-free path is known. Each cell gives the box for the horizons k of the search. The expectations behind the table were derived by hand and are written down in `tests/test_uart.py` (engine S) and `tests/test_uart_driver.py` (engine G).

Where the engines agree, and why. They flag the same scenarios, and the driver stops at step t exactly when t is the earliest bound at which engine S finds a mismatch. This follows almost from the construction. While a byte is in flight the driver accepts only the status that the driver view predicts, and in every mismatch scenario the difference arises while a byte is in flight. The driver reads each status one step after the device reports it, and the bound t covers the steps before step t, so the two numbers agree. That both engines say so, each on its own encoding, checks the two encodings against each other.

Where they differ, and why. Engine S names a cause, because it reasons over the device's conditions. Engine G cannot: neither the driver's model nor its belief contains those conditions. In the reading `fed` it sends the device an explanation request in every mismatch scenario, which is the point at which an explanation by the device, such as the one of engine S, is needed. In the reading `listing` it proposes for the horizon one a path whose status is not the one the device sent, because that reading lets the search choose the part of the input that the partner sends.

The search itself, from the state at which each component stops:

<!-- BEGIN:engine_g_search -->
| Case | Start | Requested input | Reading | Largest horizon with a path (k up to 6) | The path for that horizon | Error-free runs that may revisit states, k from 1 to 6 |
|---|---|---|---|---|---|---|
| [1], Sec. IV-B | (S2, Hhat0) | (P1, H_brake) | listing | 1 | (P0, H_nR) | for every k |
| [1], Sec. IV-B | (S2, Hhat0) | (P1, H_brake) | fed | 3 | (P0, H_brake), (P1, H_nR), (P1, H_spin) | for every k |
| UART, all 6 mismatch scenarios | (WAIT, done) | (nothing, sending) | listing | 1 | (nothing, done) | for every k |
| UART, all 6 mismatch scenarios | (WAIT, done) | (nothing, sending) | fed | 0 | none | for no k |
<!-- END:engine_g_search -->

Algorithm 1 puts each search state into its queue once, with a shortest path to it, so it returns a path of length k only if some search state lies at distance k from the start. In the reading `listing` a search state is the pair of states, in the reading `fed` the pair of states together with the pending shared input. The path of length three in the reading `fed` passes the same pair of states twice, with different pending inputs. Wherever error-free runs exist in this table, they also exist for horizons beyond the largest one with a path. Such a run visits a search state twice, or reaches one by a longer way than the shortest. The right column comes from engine S, on an instance that poses the question without that restriction (`src/selfx/pathcheck.py`), and agrees with a solver-free search over walks (`src/selfx/reach.py`). None of this says how the authors count the length of a path (note V2). The expectations behind this table were derived by hand and are written down in `tests/test_turbine_controller.py` and `tests/test_uart_driver.py`.

The two wind park scenarios of [3] are not run on engine G. Engine G needs a component whose own model marks the inputs it does not handle, and a belief about its partner. Our reconstruction of the wind park has neither, and building them would add a further model of our own.

## Results

All numbers below are regenerated by `make check` and compared with this file.

### The greedy choice against all minimal explanations

The table under [Main result](#main-result) gives the eight scenarios with their default weights. The sweep below repeats them with random weights.

<!-- BEGIN:sweep -->
100 random weight assignments per scenario (weights 1 to 4, seed 20261128), 800 runs per core mode.

| Core mode | Result is a minimal explanation | Result is a smallest explanation |
|---|---|---|
| reduced core | 776 of 800 | 741 of 800 |
| z3 core, minimised | 786 of 800 | 751 of 800 |
| z3 core, default | 279 of 800 | 269 of 800 |

Core sizes with the default weights: in 6 of 8 scenarios the default z3 core of the opening round held every assumption of the instance.
<!-- END:sweep -->

What we take from this, for our implementation:

- The greedy result always restores consistency and always contains a minimal explanation. This is a tested property on random instances in all three core modes (`tests/test_engine_s.py`).
- Whether the result is itself minimal depends mostly on the core. With z3's default settings the cores we got were large (see the note under the table). The greedy step then removed assumptions that play no part whenever one of them had the highest weight in the core, or tied for it and came earlier by name.
- Which core z3 returns is not determined by the instance alone. With all solvers of a process in one shared solver context, identical calls returned different cores, and with them different results (found in the code review, see `docs/REVIEW.md`). Every run here therefore gets a solver context of its own. The numbers for the two z3 core modes hold for this procedure and the pinned z3 version.
- A core that is minimal over hard and soft assumptions together can hold more soft assumptions than a conflict with all hard assumptions needs. `tests/test_uart.py` checks one such set for `uart:burst_blocked` without a solver.
- With a core reduced over the soft assumptions only, the result can still be not minimal for some weights, because two cores share an assumption. One such case is derived by hand in `tests/test_uart.py`. [3] notes that several minimal cores can exist and that a solver may return a core that is not minimal, and it uses a greedy approach for that reason. That two cores of one instance share an assumption is our own observation on this scenario.
- A minimal result need not be a smallest one. In `uart:burst_blocked` the default weights give two CTS facts where the single flow-control setting would also do.

### Size of an explanation

<!-- BEGIN:bits -->
| Scenario | Soft assumptions | Bits as a subset |
|---|---|---|
| `uart:burst_blocked` | 6 | 6 |
| `uart:disabled` | 4 | 4 |
| `uart:disabled_no_clock` | 4 | 4 |
| `uart:flow_blocked` | 4 | 4 |
| `uart:late_enable` | 5 | 5 |
| `uart:no_clock` | 4 | 4 |
| `windpark:high_wind` | 4 | 4 |
| `windpark:low_battery` | 4 | 4 |

Precomputed table: 32 situations, 8 distinct explanations (the empty one included), so an index needs 3 bits. The same explanations as subsets of the 4 condition signals need 4 bits.
<!-- END:bits -->

The table follows the plan named in [3] to store precomputed explanations for anticipated situations. Here the situations are one or two writes with each of the four conditions held constant. The table is computed offline with engine S and checked entry by entry against a rule derived by hand (`tests/test_measure.py`).

### Timings

<!-- BEGIN:timings -->
Machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 2 logical CPUs, 7.8 GB, Linux 6.18.44-fc-v880. Python 3.13.18, z3 5.4.1. 30 repetitions after 5 warm-up runs. Median and interquartile range in milliseconds.

| Scenario | Build unrolling | Greedy, reduced core | Greedy, z3 core minimised | Greedy, z3 core default | All minimal explanations |
|---|---|---|---|---|---|
| `uart:burst_blocked` | 209.3 [194.2 to 329.2] | 31.9 [31.3 to 32.9] | 35.0 [34.3 to 37.7] | 26.3 [26.2 to 27.4] | 35.5 [34.5 to 36.8] |
| `uart:disabled` | 146.2 [138.9 to 164.8] | 20.6 [19.6 to 29.3] | 21.0 [20.5 to 21.7] | 19.3 [18.9 to 20.0] | 30.4 [25.9 to 31.2] |
| `uart:disabled_no_clock` | 196.4 [189.4 to 209.6] | 31.2 [30.1 to 32.3] | 32.4 [31.4 to 34.2] | 26.4 [25.1 to 28.7] | 32.0 [30.0 to 37.1] |
| `uart:flow_blocked` | 134.6 [133.1 to 139.2] | 19.5 [19.1 to 20.2] | 20.2 [19.9 to 20.9] | 18.8 [18.6 to 22.1] | 19.2 [19.0 to 19.6] |
| `uart:late_enable` | 276.1 [269.6 to 295.5] | 45.2 [42.9 to 49.6] | 58.6 [55.7 to 66.9] | 36.5 [35.9 to 38.5] | 43.8 [41.7 to 46.7] |
| `uart:no_clock` | 132.9 [132.3 to 134.4] | 19.8 [19.6 to 20.3] | 21.2 [20.9 to 21.7] | 19.2 [18.5 to 23.6] | 20.4 [19.9 to 21.0] |
| `windpark:high_wind` | 702.7 [670.5 to 794.8] | 98.6 [93.3 to 114.4] | 94.6 [92.1 to 99.9] | 86.6 [83.6 to 89.5] | 85.9 [85.4 to 87.0] |
| `windpark:low_battery` | 657.6 [648.7 to 698.3] | 98.9 [97.3 to 102.6] | 96.0 [94.6 to 99.5] | 88.2 [85.2 to 90.5] | 93.9 [91.0 to 124.9] |

Table lookup (one Python dictionary access): median 53 ns [52 to 54].
<!-- END:timings -->

These are software measurements in Python on a small virtual machine. They are not comparable with the timings in the papers, and no such comparison is intended. An explanation from scratch costs the build time plus the method time. At these sizes building the formulas in Python dominates, and enumerating all minimal explanations costs about as much as one greedy explanation.

## Limitations

- The paper [3] was read through a text reading tool. The wind park model is a reconstruction. Nothing here was compared with the authors' code.
- Assumptions are restricted to conditions on single steps with a step range. Assumptions that relate different steps are not supported.
- The explanation target compares an outward state that both machines output at the last step. This is our reading of the paper's requirement that both models end in the same final state.
- Ties between equal weights are broken by name. This rule is ours and it decides which assumption is removed whenever weights tie, in every core mode.
- All minimal explanations are found by trying subsets in order of size. The number of checks grows exponentially with the number of soft assumptions. The scenarios here have at most six.
- The UART model is coarse: one step is one character time, and there is no receiver, no parity and no framing. A lost byte is visible in the trace and not in the driver view, so "FIFO full" is a state of the device and not an assumption that can be part of an explanation.
- The results for the two z3 core modes belong to the pinned z3 version and to the way this code sets up the solver. Another version or another setup may return other cores.
- The precomputed table is a Python dictionary. Its lookup time says nothing about a hardware implementation.
- Engine G implements Algorithm 1 in two readings, because we are unsure how the part of an input that the partner sends is chosen during the search. We do not know which reading the authors' implementation uses.
- The belief of Fig. 4 is rebuilt from the trace with our own simple rule, not with passive k-Tails as [1] does. Engine G does not adapt the belief during a run, and the simulation of Sec. IV-C of [1] is not repeated.
- The timing used to replay the trace of [1] is ours. The UART driver, its deadline and its timing are ours, and they decide when engine G finds an explanation need in the UART scenarios.
- The wind park scenarios of [3] are not run on engine G. Engine G has no timing measurements.

## How to reproduce everything

| Command | What it does |
|---|---|
| `make setup` | Creates `.venv` from `requirements.lock`. |
| `make test` | Runs the test suite. |
| `make check` | Tests, then regenerates all results and compares them with `results/`, checks the quoted result numbers with a second script (recomputed from the raw logs, or compared with a second method stored next to them), and compares this README with the results. |
| `make results` | Rewrites `results/` and the figures. Use after an intended change and review the diff. |
| `make gate N=2` | Runs the checks of one phase and appends an entry to `docs/VERIFICATION.md`. |
| `make explain S=uart:burst_blocked` | Prints one scenario: assumptions, trace, all minimal explanations, greedy results, and for a UART scenario engine G on the driver's side. |
| `make explain S=controller:example` | Prints the example of [1]: the replayed trace, the belief built from it, and the search of Sec. IV-B in both readings. |

Everything except the timings must reproduce exactly. A fresh timing median must lie within a fixed factor of the stored one (`TIMING_TOLERANCE` in `scripts/run_all.py`).

## Repository layout

| Path | Content |
|---|---|
| `src/selfx/mealy.py` | Mealy machines, validation, simulation, compositions, Graphviz export |
| `src/selfx/spec.py` | Assumptions and instances as plain data |
| `src/selfx/engine_s.py` | Engine S after [3]. The only module that imports z3 |
| `src/selfx/engine_g.py` | Engine G after [1]: Algorithm 1 in two readings, the decision of Fig. 1, the belief rule |
| `src/selfx/explicit.py` | Solver-free consistency checks and replay |
| `src/selfx/bruteforce.py` | Solver-free search for all minimal explanations |
| `src/selfx/reach.py` | Solver-free oracle for engine G: distance layers, path check, walks |
| `src/selfx/pathcheck.py` | The error-free run question as an instance for engine S |
| `src/selfx/experiments.py` | The comparison experiments |
| `src/selfx/cases/` | Wind park reconstruction, the UART use case, the example of [1], the UART driver for engine G |
| `tests/` | Hand-worked examples, property tests, scenario tests |
| `scripts/` | Gates, result pipeline, second-method recomputation, checks |
| `results/` | Stored results and raw logs |
| `docs/EXPLAINER.md` | A walk-through from SAT to the code |
| `docs/CLAIMS.md` | The statements of this README with their evidence |
| `docs/SOURCES.md`, `docs/PAPER_NOTES.md` | What was read and how, and notes on the papers |
| `docs/PLAN.md`, `docs/DECISIONS.md`, `docs/VERIFICATION.md`, `docs/REVIEW.md` | Plan, choices, gate log, review log |

## References

- [1] F.-S. Göttsch and G. Fey, "Adaptable Mealy Machine Models for Self-Explainable Systems", IEEE Embedded Systems Letters, early access, 2026. https://doi.org/10.1109/LES.2026.3733188
- [2] G. Fey, M. Fränzle and R. Drechsler, "Self-Explanation in Systems of Systems", IEEE International Requirements Engineering Conference Workshops (REW), 2022, pp. 85-91. https://doi.org/10.1109/REW56159.2022.00023
- [3] M. Alkhiyami, G. Martino and G. Fey, "Automated Self-Explanation of Expected versus Perceived Behavior for Interacting Digital Systems", Design, Automation and Test in Europe Conference (DATE), 2026. https://doi.org/10.23919/DATE69613.2026.11539701
- [4] M. Alkhiyami, G. Martino and G. Fey, "Reproducing the Experiments of Automated Self-Explanation of Expected versus Perceived Behavior for Interacting Digital Systems", Zenodo, 2026. https://doi.org/10.5281/zenodo.18220339

## Use of AI

The code was written by AI coding agents (Claude, by Anthropic) under my direction, supervision and fixes. I set the scope, chose the papers and the use case, answered the design questions the agents raised, and approved the publication and the release. The tests were also written by me with the help of Claude agents. The checks (tests against solver-free oracles, planted faults, a second method for every result number, and independent review rounds) were also run by me and are logged in [docs/VERIFICATION.md](docs/VERIFICATION.md) and [docs/REVIEW.md](docs/REVIEW.md) by AI agents. I am responsible for the content.

## Licence

MIT, see [LICENSE](LICENSE).
