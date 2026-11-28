# Plan

## Scope

A small reimplementation and exercise around two papers on self-explanation between interacting Mealy machines ([1] and [3] in `SOURCES.md`), plus one new use case: a UART transmitter (hardware) explains itself to the abstract view a simple driver (low-level software) has of it.

Order of priorities when they conflict: correctness, honesty, reproducibility, clarity, scope.

## The problem instance (used by every engine and oracle)

An instance is (M_A, M_E, Gamma_A, Gamma_C, Gamma_E, w, k).

- M_A and M_E are deterministic, input-complete Mealy machines. Inputs and outputs are tuples of named fields with finite domains.
- A joint run of length k picks an input for each machine at each of the steps 0 to k-1. States and outputs follow from the transition and output functions, starting in the initial states.
- An assumption is a formula over one step (inputs, outputs, state before and state after, of both machines) together with a range of steps where it must hold. This covers the two kinds of assumption that [3] gives as examples (a condition at one step, a condition at all steps).
- Gamma_A and Gamma_C are hard. The explanation target T is one of the Gamma_C assumptions. Gamma_E is soft and each soft assumption has a weight.
- The instance is consistent at bound k if some joint run satisfies every assumption. If it is not, an explanation is a set E of soft assumptions such that the instance without E is consistent. E is minimal if no proper subset of E is an explanation.

## Phases and acceptance criteria

| Phase | Content | Accepted when |
|---|---|---|
| 0 | Sources, notes, plan | Every source has a mark. Notes checked against the papers a second time. Deviations listed. |
| 1 | Mealy machines: data structure, validation, simulation, product, series composition with feedback (Definition 2 of [1]), Graphviz export | Hand-worked examples pass. Property tests on random machines pass. A planted wrong transition fails a test. |
| 2 | Engine S after [3]: bounded unrolling, hard and soft assumptions, target, unsatisfiable core, greedy weighted explanation | Agrees with the layered checker on every test instance and with the trace enumerator wherever the instance is small enough. Every explanation restores consistency. Every satisfiable answer comes with a run that a solver-free replay accepts. The wind park reconstruction returns the explanation the paper reports. Planted faults (wrong transition, missing assumption, wrong bound) fail tests. |
| 3 | UART transmitter and driver view | The driver view agrees with the device under nominal conditions for all short action sequences. At least four mismatch scenarios, each with its set of minimal explanations and the greedy result written by hand before the engine runs. |
| 4 (optional) | Engine G after [1] | Only if phases 0 to 3 and 6 to 8 are green. |
| 5 (optional) | All minimal explanations against the greedy choice, timings, explanation size in bits, precomputed table | Only if phases 0 to 3 and 6 to 8 are green. |
| 6 | README, EXPLAINER, CLAIMS, REPORT, `make check` | `make check` regenerates all results and fails if a README number differs. Every README sentence with a fact has a row in `CLAIMS.md`. |
| 7 | Fresh-eyes reviews | At least two rounds by a reviewer that sees only the repository. A final round with no material finding. |
| 8 | Release audit and GitHub | Fresh clone, clean environment from the lock file, all gates pass, results identical to the committed ones. Link, spelling, licence and secret checks. History clean. |

## Oracles

- Consistency: two solver-free checkers that share no code with engine S. A trace enumerator that tries every joint input sequence and evaluates the assumptions on the finished trace (small instances only). A layered reachability checker that works step by step (also for the case studies). All three must agree.
- Explanations: brute force over all subsets of the soft assumptions with the solver-free checker gives the true set of minimal explanations.
- Reproduction: the explanation reported in [3] for the wind park case.
- Planted faults: each must make a test fail.

## Risks

| Risk | Handling |
|---|---|
| [3] was read through a tool and not on the pages | Marked "read in part". Notes carry a "check by eye" list. Claims about [3] are kept to what several passes agreed on. |
| [3] prints no transition tables and no weights | The wind park model is our own, built from the prose and Table I. The README says so. We say "returns the reported explanation on our reconstruction" and never "reproduces the authors' model". |
| Solver cores are not unique | The greedy result is checked for the properties that must always hold (it restores consistency). Exact sets are asserted only where the hand derivation shows that every core leads to the same result, or with our own deterministic core reduction. |
| Deadline | The minimum set ships first. Optional phases are added only on a green base. |

## Out of scope

- Any comparison of our timings with the timings in the papers.
- Hardware implementation, synthesis, RTL. The use case is a model.
- The traffic controller case of [3] (see deviations).
- Matching the numbers of the random simulation in [1].

## Deviations from the task description, with reasons

1. [3] was not read twice on the typeset pages. The PDF host is blocked in the build environment and the PDF link returned "page not found" in a desktop browser on 28 November 2026. It was read through a reading tool in four passes. Marked "read in part".
2. The Zenodo archive of [3] was not inspected. Only the record pages were read. No code or model comes from it.
3. Because of 1 and 2 and because the paper prints no transition tables, the wind park "reproduction" is a reconstruction. The acceptance criterion is worded accordingly.
4. The traffic controller case is not built. The paper gives the assumption table and state names but no transitions, and a second reconstruction would add little evidence beyond the first.
5. The explicit-state oracle is implemented twice (trace enumerator and layered reachability). This is an addition.
6. The GitHub repository could not be created from the build session. It was created by hand and the build pushes to it.
7. The author's git identity was not configured in the build session. The identity of the author's existing public repository is used and recorded in `DECISIONS.md`.
8. Phase 5 was built before phase 4, and phase 4 (an engine after [1]) is not built. See `DECISIONS.md` (D21) and `REPORT.md`.
