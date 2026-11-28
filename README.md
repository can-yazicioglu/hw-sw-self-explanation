# hw-sw-self-explanation

A small reimplementation and exercise: the SMT-based self-explanation method of Alkhiyami, Martino and Fey [3], written from the paper, checked against solver-free oracles, and applied to a new use case in which a UART transmitter (hardware) explains itself to its driver (low-level software).

[![CI](https://github.com/can-yazicioglu/hw-sw-self-explanation/actions/workflows/ci.yml/badge.svg)](https://github.com/can-yazicioglu/hw-sw-self-explanation/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

## Main result

The method of [3] models two interacting systems as Mealy machines with assumptions. If the behaviour that one system (the addressee) expects cannot be matched by the other (the explainer), the explainer removes soft assumptions until both agree again. The removed assumptions are the explanation. The paper picks them greedily from an unsatisfiable core and names the search for all minimal explanations as future work. This repository implements the greedy method, computes all minimal explanations as well, and compares the two on nine scenarios.

<!-- BEGIN:headline -->
- 9 mismatch scenarios. 5 of them have more than one minimal explanation.
- With a reduced core the greedy result is a minimal explanation in 9 of 9 scenarios and a smallest one in 8 of 9.
- With a core that z3 minimises itself: minimal in 8 of 9, smallest in 8 of 9.
- With the core z3 returns by default: minimal in 3 of 9, smallest in 3 of 9.
- Precomputed table for 32 anticipated UART situations: 26 need an explanation, 8 distinct explanations, 3 bits as a table index against 4 bits as a subset of the soft assumptions.
<!-- END:headline -->

<!-- BEGIN:scenarios -->
| Scenario | Bound | All minimal explanations | Greedy, reduced core | Greedy, z3 core, minimised | Greedy, z3 core, default |
|---|---|---|---|---|---|
| `uart:burst_blocked` | 3 | {ctsen}, {cts@0, cts@1} | {cts@0, cts@1} (minimal, not smallest) | {baud, cts@0, cts@1} (not minimal) | {baud, cts@0, cts@1} (not minimal) |
| `uart:disabled` | 2 | {txen} | {txen} | {txen} | {baud, cts, txen} (not minimal) |
| `uart:disabled_no_clock` | 2 | {baud, txen} | {baud, txen} | {baud, txen} | {baud, cts, txen} (not minimal) |
| `uart:flow_blocked` | 2 | {cts}, {ctsen} | {cts} | {cts} | {baud, cts} (not minimal) |
| `uart:late_enable` | 4 | {txen@0-2} | {txen@0-2} | {txen@0-2} | {baud, cts, txen@0-2} (not minimal) |
| `uart:no_clock` | 2 | {baud} | {baud} | {baud} | {baud} |
| `windpark:high_wind` | 7 | {E.1}, {E.3} | {E.1} | {E.1} | {E.1} |
| `windpark:high_wind_low_battery` | 7 | {E.1, E.2}, {E.1, E.4}, {E.2, E.3}, {E.3, E.4} | {E.1, E.2} | {E.1, E.2} | {E.1, E.2} |
| `windpark:low_battery` | 7 | {E.2}, {E.4} | {E.2} | {E.2} | {E.1, E.2} (not minimal) |
<!-- END:scenarios -->

How to read the table. "Minimal" means that no proper subset of the explanation restores consistency. "Smallest" means a minimal explanation with the fewest assumptions. The three greedy columns run the same algorithm and differ only in where the unsatisfiable core of each round comes from (see [Results](#results)). Only `windpark:high_wind` is the scenario of [3]. The other two wind park rows are our own variants of it. All entries are observations about our implementation, our encoding and our tie rule with one solver version. They say nothing about the implementation of the authors of [3], which we have not read.

![Timeline of the scenario burst_blocked: what the driver expects and what the device does](figures/uart_burst_blocked.svg)

## Quick start

One command sets up a virtual environment from the lock file, runs the tests, regenerates every result and compares it with the stored ones:

```sh
make setup && make check
```

This needs Python 3.11 or later and takes a few minutes. Graphviz is not needed.

To explain one scenario by hand:

```sh
make explain S=uart:flow_blocked
```

## What was reimplemented from which paper

**[3] Alkhiyami, Martino, Fey (DATE 2026).** Engine S (`src/selfx/engine_s.py`) follows the paper: bounded unrolling of both Mealy machines, hard assumptions (the addressee's expectations and the connectivity, which includes the explanation target), soft assumptions (the explainer's conditions) with weights, and the greedy loop that moves the highest-weighted soft assumption of an unsatisfiable core into the explanation until the check is satisfiable.

The wind park case study is a reconstruction and not a reproduction of the authors' model:

- From the paper: the roles, the three outward states, the names of the eight internal turbine states, and the seven assumptions of Table I with their numbering.
- Ours, because the paper does not print it: all transitions, the mapping from internal to outward states, the encoding of each assumption, one wiring assumption, and the weights. The authors' archive [4] could not be opened from the build environment and no code or model comes from it.
- We could read the paper only through a text reading tool and not on the typeset pages (details in `docs/SOURCES.md`). `docs/PAPER_NOTES.md` lists what a reader with the PDF should check by eye.

On this reconstruction engine S returns the explanation that the paper reports for the scenario "the park commands normal operation while the wind speed is above the threshold": the wind speed assumption `E.1`. Two things are worth knowing about this result. In our model `E.1` (the wind speed fact) and `E.3` (the rule that sends the turbine to blade adjustment) are both minimal explanations, so the weights decide. We chose weights that rank a condition above a rule, which selects the reported explanation, and with the opposite ranking the same algorithm returns `E.3` (`tests/test_windpark.py`). The paper does not print its weights.

Three more points where our reconstruction and the printed paper differ or where we had to choose. The bound seven is the bound of the smallest configuration in Table III of [3]. That table lists ten turbine states for it, and our model has eleven (the three outward states and the eight named internal ones). For this scenario the paper prints the core `{A.1, C.2, E.3}`, while every core in our model contains both `E.1` and `E.3`. We do not know the reasons and draw no conclusion from these differences.

The traffic controller case study of [3] is not built. The paper gives its assumption table and state names but no transitions, and a second reconstruction would add little.

**[1] Göttsch and Fey (IEEE Embedded Systems Letters, 2026).** Read in full. It is not implemented here. The Mealy machine core follows its definitions (input completion with `err` self-loops, series composition with feedback loop), and `docs/PAPER_NOTES.md` holds our notes on its algorithm. An engine after [1] is left for later work.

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
<!-- END:models -->

Under nominal conditions the driver view and the device status agree for every action sequence up to seven steps (`tests/test_uart.py`). In six scenarios they do not:

| Scenario | What happens | What the driver sees |
|---|---|---|
| `disabled` | The driver writes a byte while the transmitter is disabled. | The device stays in "sending". |
| `no_clock` | The baud clock is stopped. | The character never finishes. |
| `flow_blocked` | Flow control is on and CTS is deasserted. | The byte waits in the FIFO. |
| `disabled_no_clock` | Two independent obstacles at once. | The device stays in "sending". |
| `burst_blocked` | Two writes while CTS is deasserted fill the FIFO. CTS is asserted afterwards. | The device needs longer than the driver expects. |
| `late_enable` | Three writes before the transmitter is enabled. The third byte is lost. | The device is still sending when the driver expects "done". |

The soft assumptions are the conditions the hardware knows and the driver does not: the enable bit, the baud clock, the flow control setting and the CTS line. For each scenario the trace, the set of all minimal explanations and the greedy result with a reduced core were derived by hand and are written down in `tests/test_uart.py`.

## Results

All numbers below are regenerated by `make check` and compared with this file.

### The greedy choice against all minimal explanations

The table under [Main result](#main-result) gives the nine scenarios with their default weights. The sweep below repeats them with random weights.

<!-- BEGIN:sweep -->
100 random weight assignments per scenario (weights 1 to 4, seed 20261128), 900 runs per core mode.

| Core mode | Result is a minimal explanation | Result is a smallest explanation |
|---|---|---|
| reduced core | 885 of 900 | 838 of 900 |
| z3 core, minimised | 852 of 900 | 823 of 900 |
| z3 core, default | 316 of 900 | 313 of 900 |

Core sizes with the default weights: in 6 of 9 scenarios the default z3 core of the opening round held every assumption of the instance. In `uart:burst_blocked` the core minimised by z3 held 3 of the 5 hard assumptions and 3 of the 6 soft ones, while a conflict needs only two soft ones together with all hard ones.
<!-- END:sweep -->

What we take from this, for our implementation:

- The greedy result always restores consistency and always contains a minimal explanation. This is a tested property on random instances in all three core modes (`tests/test_engine_s.py`).
- Whether the result is itself minimal depends mostly on the core. With z3's default settings the cores we got were large (see the note under the table). The greedy step then removed assumptions that play no part whenever one of them had the highest weight in the core, or tied for it and came earlier by name.
- A core that is minimal over hard and soft assumptions together can still hold more soft assumptions than necessary. In `uart:burst_blocked` z3 returned such a core (it leaves out some hard assumptions and holds more soft ones in exchange), and the result is not minimal.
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
| `windpark:high_wind_low_battery` | 4 | 4 |
| `windpark:low_battery` | 4 | 4 |

Precomputed table: 32 situations, 8 distinct explanations (the empty one included), so an index needs 3 bits. The same explanations as subsets of the 4 condition signals need 4 bits.
<!-- END:bits -->

The table follows the plan named in [3] to store precomputed explanations for anticipated situations. Here the situations are one or two writes with each of the four conditions held constant. The table is computed offline with engine S and checked entry by entry against a rule derived by hand (`tests/test_measure.py`).

### Timings

<!-- BEGIN:timings -->
Machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 2 logical CPUs, 7.8 GB, Linux 6.18.44-fc-v880. Python 3.13.18, z3 5.4.1. 30 repetitions after 5 warm-up runs. Median and interquartile range in milliseconds.

| Scenario | Build unrolling | Greedy, reduced core | Greedy, z3 core minimised | Greedy, z3 core default | All minimal explanations |
|---|---|---|---|---|---|
| `uart:burst_blocked` | 182.4 [179.0 to 190.4] | 19.0 [18.5 to 19.8] | 28.3 [27.3 to 29.6] | 16.8 [15.9 to 20.7] | 20.0 [19.6 to 20.4] |
| `uart:disabled` | 119.9 [117.1 to 123.1] | 10.1 [9.9 to 10.3] | 11.8 [11.4 to 12.5] | 15.6 [10.7 to 16.0] | 10.3 [10.0 to 10.6] |
| `uart:disabled_no_clock` | 122.3 [120.0 to 124.7] | 11.4 [11.1 to 11.6] | 14.3 [13.9 to 14.6] | 10.3 [10.2 to 10.5] | 10.5 [10.4 to 10.8] |
| `uart:flow_blocked` | 123.8 [119.1 to 133.4] | 9.9 [9.8 to 10.2] | 10.8 [10.5 to 11.1] | 10.3 [10.0 to 12.6] | 9.6 [9.4 to 9.9] |
| `uart:late_enable` | 236.4 [231.1 to 247.6] | 22.3 [21.7 to 22.6] | 30.1 [29.5 to 31.1] | 20.0 [19.8 to 20.1] | 22.7 [22.1 to 23.4] |
| `uart:no_clock` | 119.9 [117.6 to 121.7] | 10.0 [9.9 to 10.1] | 11.3 [11.0 to 11.7] | 9.0 [8.9 to 9.2] | 9.9 [9.8 to 10.0] |
| `windpark:high_wind` | 591.3 [579.2 to 648.2] | 52.7 [51.2 to 54.8] | 58.7 [55.3 to 61.7] | 52.2 [46.9 to 75.2] | 49.1 [48.0 to 51.1] |
| `windpark:high_wind_low_battery` | 610.9 [601.6 to 637.7] | 55.6 [54.4 to 60.8] | 59.9 [58.1 to 68.6] | 47.1 [46.6 to 48.5] | 53.0 [52.3 to 54.2] |
| `windpark:low_battery` | 601.5 [590.1 to 634.8] | 52.2 [51.2 to 54.0] | 56.1 [53.9 to 57.2] | 50.3 [48.2 to 59.4] | 49.5 [48.3 to 51.7] |

Table lookup (one Python dictionary access): median 86 ns [64 to 87].
<!-- END:timings -->

These are software measurements in Python on a small virtual machine. They are not comparable with the timings in the papers and we make no such comparison. An explanation from scratch costs the build time plus the method time. At these sizes building the formulas in Python dominates, and enumerating all minimal explanations costs about as much as one greedy explanation.

## Limitations

- The paper [3] was read through a text reading tool. The wind park model is a reconstruction. Nothing here was compared with the authors' code.
- Assumptions are restricted to conditions on single steps with a step range. Assumptions that relate different steps are not supported.
- The explanation target compares an outward state that both machines output at the last step. This is our reading of "both models end in the same state".
- Ties between equal weights are broken by name. This rule is ours and it decides which assumption is removed whenever weights tie, in every core mode.
- All minimal explanations are found by trying subsets in order of size. The number of checks grows exponentially with the number of soft assumptions. The scenarios here have at most six.
- The UART model is coarse: one step is one character time, and there is no receiver, no parity and no framing. A lost byte is visible in the trace and not in the driver view, so "FIFO full" is a state of the device and not an assumption that can be part of an explanation.
- The results for the two z3 core modes belong to the pinned z3 version. Another version may return other cores.
- The precomputed table is a Python dictionary. Its lookup time says nothing about a hardware implementation.
- [1] is not implemented.

## How to reproduce everything

| Command | What it does |
|---|---|
| `make setup` | Creates `.venv` from `requirements.lock`. |
| `make test` | Runs the test suite. |
| `make check` | Tests, then regenerates all results and compares them with `results/`, recomputes every quoted number from the raw logs with a second script, and compares this README with the results. |
| `make results` | Rewrites `results/` and the figures. Use after an intended change and review the diff. |
| `make gate N=2` | Runs the checks of one phase and appends an entry to `docs/VERIFICATION.md`. |
| `make explain S=uart:burst_blocked` | Prints one scenario: assumptions, trace, all minimal explanations, greedy results. |

Everything except the timings must reproduce exactly. A fresh timing median must lie within a fixed factor of the stored one (`TIMING_TOLERANCE` in `scripts/run_all.py`).

## Repository layout

| Path | Content |
|---|---|
| `src/selfx/mealy.py` | Mealy machines, validation, simulation, compositions, Graphviz export |
| `src/selfx/spec.py` | Assumptions and instances as plain data |
| `src/selfx/engine_s.py` | Engine S after [3]. The only module that imports z3 |
| `src/selfx/explicit.py` | Solver-free consistency checks and replay |
| `src/selfx/bruteforce.py` | Solver-free search for all minimal explanations |
| `src/selfx/experiments.py` | The comparison experiments |
| `src/selfx/cases/` | Wind park reconstruction and the UART use case |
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

## Licence

MIT, see [LICENSE](LICENSE).
