# Decisions

Each entry: the choice, the reason, and whether it changes what can be claimed.

| No | Decision | Reason | Changes a claim? |
|---|---|---|---|
| D1 | Commits use the identity `can-yazicioglu <252903975+can-yazicioglu@users.noreply.github.com>`. | The build session had a default identity that is not Can's. This is the identity on his public repository `lwip-fuzzing-showcase`. | No. Awaiting Can's confirmation. Nothing is public before he confirms. |
| D2 | Python 3.13.18 and z3-solver 5.4.1.0, pinned in `requirements.lock`. | Versions available in the build environment. The task asks for Python 3.11 or later. | No. |
| D3 | Assumptions are data (a small formula tree), with one interpreter per engine or oracle. | The oracles must share no code with engine S. Sharing only the data description of a scenario keeps the logic independent and lets random instances be generated for cross-checks. | No. |
| D4 | Assumptions are step-local formulas with a step range. | Covers both examples of assumptions in [3] (a condition at one step, a condition at all steps) and keeps the solver-free check simple. Assumptions that relate different steps are not supported. | Yes, a limitation. Stated in the README. |
| D5 | The explanation target compares an "outward state" output of both machines at the last step. | [3] gives the target as equal final states, and its two machines have different state sets. The mapping is not printed. | Yes. Stated as our reading. |
| D6 | Greedy step: among the soft assumptions in the core, the highest weight is moved to the explanation first. Ties are broken by name in ascending order. | The listing and Eq. 7 of [3] take the highest weight. Ties are not specified, a fixed rule is needed for determinism. | Yes for ties. Stated as our rule. |
| D7 | Engine S has two core modes: `solver` (the core as z3 returns it, as in [3]) and `reduced` (our deletion-based reduction to a minimal core in a fixed order). | Solver cores are not unique and may change between solver versions. The reduced mode makes the greedy result a function of the instance only. | Yes. Results state which mode produced them. |
| D8 | If the hard assumptions alone are inconsistent, engine S returns the outcome `hard_conflict` and no explanation. | No subset of the soft assumptions can restore consistency in that case. We did not find the case discussed in [3]. | Yes. Stated as our addition. |
| D9 | The wind park model (11 turbine states, 3 park states, transitions, the internal `protect` choice, weights) is our own construction from the prose and Table I of [3]. | The paper prints neither transitions nor weights, and the archive was not read. | Yes. The README calls it a reconstruction. |
| D10 | Wind park weights: condition facts (E.1, E.2) weigh 2, rules (E.3, E.4) weigh 1. | The paper reports the wind speed fact E.1 as the explanation. In our reconstruction E.1 and E.3 are both minimal explanations, so the weights decide. The choice "report a condition before a rule" selects the reported one. This is a choice made to match the paper and is disclosed as such. | Yes. Stated in the README together with the result for reversed weights. |
| D11 | The traffic controller case is not built. | Not enough detail in the paper (no transitions). | Yes. Stated as not done. |
| D12 | The wind speed and battery level are symbolic classes (above or below the threshold) and not numbers. | Mealy machines here have finite alphabets. The thresholds of Table I only distinguish two classes each. | No. |
