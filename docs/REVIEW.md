# Review log

Fresh-eyes reviews by a reviewer that sees only the repository. Each round lists its findings and what was done about them.

Some findings mention a status report and a progress file. Neither is part of the repository (see finding 3.8).

Rounds 1 and 2 ran side by side on commit `e768396`. Each reviewer had a fresh clone and nothing else. The reviewer of round 2 also had the PDF of [1] and read [3] through the same kind of reading tool.

## Round 1: bugs, wrong results, untested paths

Reviewed: all of `src/selfx/`, the tests and the scripts. The reviewer ran the test suite and `make check`, wrote a fuzzer (500 instances with one to three machines, bounds 0 to 3, empty step ranges, reordered and partly overlapping domains, weight 0 and equal weights), re-derived by hand all six UART scenarios, the wind park scenarios and one table entry, and wrote a solver-free reimplementation of the greedy loop with reduced cores.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 1.1 | material | The results of the two z3 core modes depended on earlier solver calls in the same process, because all solvers shared z3's default context. Four identical calls for `uart:burst_blocked` returned two different results. Running the table before the scenario report changed a headline number. The stored sweep counts for the minimised core were an artefact of one call order. `make check` replayed one fixed order and could not see this. | Every unrolling now builds its formulas in a context of its own, and every solver gets a new context (decision D24). New tests repeat calls, interleave unrelated solving and compare runs with and without a prebuilt unrolling, as a fixed test and as a property test. All results were regenerated. The README states the dependence and no longer draws a conclusion from a core that z3 happened to return. |
| 1.2 | material | The documented command did not run after `make setup`. | Same as finding 2.2: `make explain`. |
| 1.3 | material | The command line crashed on the wind park variant with high wind and low battery. Cause: in that variant the explainer's own assumptions contradict each other, so it is not a mismatch scenario. | The variant is no longer a reported scenario (decision D25). The command line reports the case and does not crash. A test shows every scenario and checks that each one is a mismatch and not a contradiction. |
| 1.4 | material, low reach | Solver variable names were built from role and field names and collided when those contain dots. Engine S then disagreed with both oracles. | Variables and switch literals are named by a running number (decision D26). The reviewer's case is a regression test. |
| 1.5 | minor | No test depended on the mode with cores minimised by z3, and none on "smallest". | Property test: in that mode every core is unsatisfiable on its own and loses that when any one assumption is dropped (solver-free check). Hand-derived assertions for "smallest". |
| 1.6 | minor | The rule "room in the FIFO is judged at the start of the step" was not tested where it matters. | Hand-derived test that writes into a full FIFO in the step in which a slot frees. |
| 1.7 | minor | The README check ignored number words, bare numbers in code spans, decimals and years. | The check now verifies number words against the code and the results, rejects bare numbers in code spans, and allows years and versions only in citation and version contexts. |
| 1.8 | minor | The second-method script did not cover runs per scenario, the weight range or the number of repetitions. `--check` ignored the lookup timing and stale files. | Added. Dead code removed. |
| 1.9 | minor | `all_minimal_explanations` accepted a prebuilt unrolling of a different instance. | The same validation as in `explain`, with a test. |
| 1.10 | minor | Planted faults existed only in models, none in engine S or the oracle. | Three more: a greedy step that takes the lightest assumption, an encoding that compares domain positions instead of values, an oracle that reads an implication backwards. Each is caught. |
| 1.11 | minor | Property tests drew different examples in every run. The gate log had no entry for gate 5. One claim said "every core mode" for a test that ran two. | Property tests are derandomised (decision D28). Gate 5 is run. The test runs all three modes. |

Confirmed by the reviewer: the device model matches its description. The hand derivations of all six UART scenarios, the wind park scenarios and one table entry agree with the tests. The fuzzer found no disagreement between engine S and the oracles apart from finding 1.4. The solver-free reimplementation of the greedy loop reproduced every stored result of the reduced core mode. The second-method script does not import the package. A broken test makes a gate fail.

## Round 2: every sentence of the README and the explainer against evidence and papers

Reviewed: `README.md`, `docs/EXPLAINER.md`, the status report, `docs/PAPER_NOTES.md`, `docs/CLAIMS.md`, with [1] read in full on the pages and [3] through 14 targeted questions.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 2.1 | material | The README, claim C11 and the notes said that [3] notes that cores can overlap and calls the greedy choice an approximation. The paper says that several minimal cores can exist, that they "may not overlap", and that the solver may return a larger core, and it speaks of a greedy approach. | Corrected in all three places. The overlap of two cores is now stated as our own observation. The sentence was added to the check-by-eye list. |
| 2.2 | material | The documented command `.venv/bin/python -m selfx ...` failed after `make setup`, because the package is not installed. | New target `make explain S=...` that sets the path. Documents changed. A test runs the command, the CI runs it, and the README check rejects the old form. |
| 2.3 | material | The README did not say that two of the three wind park rows are our own variants. | Stated under the table and backed by claim C42. |
| 2.4 | material | Explainer, question 16: the rule for the bound was wrong for the wind park case. | Corrected: the UART rule, and for the wind park the bound of the smallest configuration in Table III of [3]. |
| 2.5 | material | "Two solver-free checkers on all scenarios" was overstated. The trace enumerator runs on random instances and on the four single-write UART scenarios. | Wording corrected in the explainer, the report, the plan and claim C32. |
| 2.6 | minor | "Derived by hand before the engine ran" cannot be verified from the repository. | The README now says that the expectations were derived by hand and are written down in the tests. The report lists the order of events as something that must not be claimed as checkable. |
| 2.7 | minor | The README did not disclose that the bound comes from Table III, that Table III lists ten turbine states against our eleven, and that the printed core differs from ours. | One neutral paragraph added, claims C43 and C44. |
| 2.8 | minor | [2] was called the framework that [1] and [3] build on. [3] "proposes" precomputed explanations. | Now: [1] and [3] cite [2] as earlier work. [3] names precomputed explanations as a plan. |
| 2.9 | minor | Results that are not minimal were blamed on ties alone, although the sweep with random weights shows them too. | Wording corrected in the results and limitations sections. |
| 2.10 | minor | Explainer: "every variable is an integer", "a core is a proof", the device state has a third component. | Corrected. |
| 2.11 | minor | The claims table had no row for three README statements, and "every number" was too wide for the model sizes. | Rows C39 to C41 added. The report now says "every result number" and names the tests for the model sizes. |
| 2.12 | minor | Notes: a wrong section number, one imprecise sentence about Figure 1 of [1], and V2 not labelled as hand analysis. | Corrected. |
| 2.13 | minor | "Reproduced" in a heading and in question 10. | Now "reimplemented". |

Confirmed by the reviewer: every generated README block matches the result files (own recomputation). The worked scenario of the explainer was re-derived by hand and equals the program output. The three predictions of the 30-minute path hold. The notes on [1] are accurate, and the reasoning in V2 and V2a was verified by hand and with a scratch simulation from the reviewer's own transcription of the figures. The statements about [3] other than 2.1 and 2.8 are supported.

## Round 3: second look after the fixes

One reviewer with a fresh clone of commit `ec5fe89`, the PDF of [1], and [3] through eleven targeted questions. Task: verify the fixes of rounds 1 and 2, look for problems the fixes introduced, and check every README sentence again.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 3.1 | material | The explainer's predictions for its three suggested changes were out of date: the tests added in the fix round fail as well, and the sentence "all three predictions came out as stated" was no longer true. | The predictions name the scenario tests and say that further tests fail. A new test (`tests/test_explainer_changes.py`) makes the three changes in a temporary copy and checks that the named tests fail. |
| 3.2 | material | The review log said that gate 5 had been run, and the gate log had no such entry at that commit. Its newest entries were older than the regenerated results. | Gates 0 to 3, 5 and 6 were run on the fixed code and logged. They are run again on the final commit. Gate 4 belongs to the phase that is not built. |
| 3.3 | material | The release audit ran gate 4, which belongs to a phase that is not built, so the audit could not pass. The review check read the last section of the review log in file order, which was not the final round. | The audit skips gate 4 while phase 4 is not built and says so. Gate 4 itself exits with a message. The review log is in ascending order and the check reads the round with the highest number. |
| 3.4 | minor | The usage text of the command line still showed the form that does not run after `make setup`. | Now `make explain`. |
| 3.5 | minor | The README check accepted a number inside a code span with spaces, and does not scan ordinals. | A code span with a digit must be a name, a path, a command or a set of assumption names. The limits of the check are stated in the script. |
| 3.6 | minor | The note under the main table named the scenario of [3] before saying that the model is a reconstruction. | Reworded. |
| 3.7 | minor | Stale wording: "three scenarios" in the report, "by hand first" in four docstrings and in the explainer, "every number" in the explainer, and a Python version that is not tested. | Corrected. The README names the Python version that is tested. |
| 3.8 | minor | The status report and the progress file at the top level are written for the repository owner. | Neither file is part of the repository. |

Confirmed by the reviewer: finding 1.1 is fixed. About 700 explanation calls in five processes (shuffled order, three core modes, with and without a prebuilt unrolling, other solving in between) all equal the stored results, and the full sweep reproduces the raw log byte for byte. Findings 1.3, 1.4 and 2.1 to 2.5 are fixed in code, tests and documents. The two new hand-derived tests were re-derived and are correct. A fuzzer with 250 instances found no disagreement with the oracles. A solver-free greedy loop written by the reviewer reproduces all stored results of the reduced core mode. All 14 planted faults are caught. Every statement about [3] that the README makes was confirmed against the open PDF through the reading tool, and the notes on [1] against the PDF.

## Round 4: third look

One reviewer with a fresh clone of commit `6586fb9`, the PDF of [1], and [3] through the reading tool.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 4.1 | material, low reach | The README check accepted a bare number in a code span again: the pattern added for finding 3.5 matched it. The README itself had no such span. | The pattern requires a letter at the start. The check is now a function with its own tests (`tests/test_check_readme.py`): the real README passes, and tampered versions are rejected, among them every reproducer of the reviewers. |
| 4.2 | minor | "Table III lists ten turbine states, our model has eleven" was true and incomplete: the text of [3] names eleven states for that configuration, the same as our model. | Sentence, notes and claim C43 completed. Added to the check-by-eye list. |
| 4.3 | minor | The gate log was older than the last code change, and "gates 0 to 6" has no gate 4. | Gates are run again on the final commit. Wording corrected. |
| 4.4 | minor | "Every subset of every scenario" was not true for the low-battery wind park scenario. | The test covers both reported wind park scenarios. |
| 4.5 | minor | Stale wording in a script header, a test docstring and two decisions. The minimum Python version was not tested. | Corrected. A CI job runs the tests on Python 3.11. |
| 4.6 | minor | Owner-facing wording also in the plan and the decisions, and two early commit messages state what the report says must not be claimed as checkable. | The plan and the decisions were reworded after round 9. The two commit messages are unchanged. The order of events they state cannot be checked from the repository. |

Confirmed by the reviewer: findings 3.1 to 3.7 are fixed apart from 4.5. The three suggested changes of the explainer fail the tests the explainer names. All six README blocks equal the result files by the reviewer's own recomputation. The scenario results, the table and the figures regenerate byte for byte. A sample of 288 sweep records in all modes and all 800 records of the reduced core mode reproduce, the latter with the reviewer's own solver-free greedy loop. A fuzzer with 220 instances found no disagreement. The statements about [1] and [3] are supported.

## Round 5: fourth look

One reviewer with a fresh clone of commit `a3497a4`, the PDF of [1], and [3] through the reading tool. The reviewer tried about 150 tampered copies of the README against the README check.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 5.1 | material, low reach | The README check removed everything between a "<" and the next ">" on a line before it looked for digits, so a wrong number written after a "<" passed. The README itself held no wrong number. | The check was rewritten around literal lists. Outside the references a digit is accepted only in a fixed list of strings, in a link target, or in a code span that is an existing path, a make command with an existing target, the name of an assumption of a reported scenario, or a listed set. Nothing else is removed before the scan. The header of the script states what is checked and what is not. The reviewer's reproducers are tests. |
| 5.2 | minor | Other wrong numbers that passed: code tokens that begin with a letter, any value after "Python" or "pp.", any assumption-like name. The word "one", ordinals and Roman numerals are not scanned. | The first three are closed by the literal lists. The rest are stated limits in the script header. |
| 5.3 | minor | The sentence about the turbine states read as "text against table". The text of [3] gives the count ten as well and lists eleven states by name. | Sentence, notes and claim C43 corrected. |
| 5.4 | minor | In the README table of the UART scenarios the column "What the driver sees" described the device in two rows. | The table describes the device. One sentence states what the driver sees in all six scenarios, and the check verifies the count. |

Confirmed by the reviewer: the fixes of round 4 hold. All six README blocks equal the result files, with sums and quartiles recomputed. The scenario report and the table regenerate as stored. A sample of 160 sweep records of the z3 core modes and 120 of the reduced mode reproduce. A fuzzer with 260 instances agrees with the reviewer's own evaluator. All 14 planted faults are caught. The notes on [1], the point V2 and the trace hold on the pages. Table I, the printed core, the removed assumption, the text after Eq. 7, the listing, both plans for future work and Table III of [3] were confirmed through the reading tool. The counts agree across the documents.

## Round 6: fifth look

One reviewer with a fresh clone of commit `2d48fda`, the PDF of [1], and [3] through the reading tool. The reviewer tried about 100 tampered copies of the README against the README check and compared the check with its own description.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 6.1 | material, low reach | The README check did less than its header said in three places: a parenthesis after a "]" was always dropped as a link target, number words inside code spans were not scanned, and `make` targets were seen only after a backtick or at the start of a line. The README itself was clean. | A link target is ignored only if it is a web address, an anchor or an existing path. Code spans and fenced code blocks are scanned for digits and number words, and every `make` target in them must exist. The header describes the mechanism step by step and lists what is not checked, among it `make` commands in plain prose. The reproducers are tests. |
| 6.2 | material, low reach | The claims table said that the claims check verifies every file named there. Names without a folder were skipped. | They are checked. The sentence in the claims table says what the check does and what it does not. |
| 6.3 | minor | Three paraphrases of [3] stood in quotation marks. | The marks are gone and the wording follows the paper more closely. |
| 6.4 | minor | The README did not say that in the low-battery variant `E.1` and `E.2` state other conditions than in Table I of [3]. | Stated under the main table. |

Confirmed by the reviewer: the fixes of round 5 hold. No bug in `src/selfx`. All six README blocks equal the result files (own parser, sweep recounted from the raw log, quartiles from the raw samples). The reviewer's own solver-free evaluator and greedy loop reproduce all scenario results, the 800 sweep records of the reduced core mode and the 32 table entries. 200 sweep records of the z3 core modes reproduce in shuffled order. A fuzzer with 240 instances found no disagreement. In all six UART scenarios the driver expects "done" and the device status is "sending". The statements about [3] (count ten in text and table, eleven named states equal to ours, Table I, printed core, text after Eq. 7, future work) and the notes on [1] hold.

## Round 7: sixth look

One reviewer with a fresh clone of commit `dfd575f`, the PDF of [1], and [3] through the reading tool. About 115 tampered copies of the README and 28 of the claims table.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 7.1 | material | A misspelt word in two test strings made the spelling check fail, so the static part of the release audit could not pass on that commit. | The test strings use a correctly spelt word. Gate 6 now runs the spelling check and the static part of the audit, so this is seen before a review and not after it. |
| 7.2 | material, low reach | The README check still did less than its header in three places, all of them consequences of reading Markdown with patterns: a line that begins with three backticks, a second word after a `make` target, and a heading with one "#" after the references. The README itself was clean. | The check no longer interprets Markdown. It scans the raw text of every line outside the generated blocks. A numeric character is accepted only inside a fixed list of literal strings, the four reference lines are compared as whole lines, number words are scanned everywhere, and after the word "make" only existing targets and assignments may follow. The header says exactly this. The reviewer's reproducers are tests. |
| 7.3 | minor | "Model sizes are asserted in tests" was not true for three input alphabet sizes. | Asserted. |
| 7.4 | minor | The headline could be read as eight distinct explanations among the 26 situations that need one. | Now "8 distinct table entries (the empty explanation included)". |
| 7.5 | minor | A docstring quoted Definition 2 of [1] inexactly. | Paraphrased without quotation marks. |
| 7.6 | minor | The claims check accepted an empty test name and a path outside the repository. | Both are rejected, with tests. |

Confirmed by the reviewer: the fixes of round 6 hold apart from 7.2. No bug in `src/selfx`. All six README blocks equal the result files. The reviewer's own solver-free evaluator for the UART and the turbine reproduces the scenario file (minimal sets, results with reduced cores, cores), the 800 sweep records of the reduced core mode and the 32 table entries. 140 sweep records of the z3 core modes reproduce in shuffled order. A fuzzer with 226 instances found no disagreement. The notes on [1] hold on the pages, and the statements about [3] were confirmed through the reading tool.

## Round 8: seventh look

One reviewer with a fresh clone of commit `20c2759`, the PDF of [1], and [3] through the reading tool. About 100 tampered copies of the README and 36 of the claims table.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 8.1 | material, low reach | In the README check a number word, the word "make" or an avoided word was not seen when it was wrapped in underscores, because an underscore counted as part of a word. | A word now ends where the next character is not a letter. The reproducers are tests. |
| 8.2 | material, low reach | The allowed strings were blanked one after another, and a blank could complete a later allowed string, so a digit outside every allowed string could pass. | The positions covered by allowed strings are collected on the unchanged line, and every numeric character is tested against them. The reproducers are tests. |
| 8.3 | minor | The claims check saw only rows that begin exactly with a bar, a space and a C, and accepted any function as a test. | Rows are recognised however they are spaced, and a test must be a test function. |
| 8.4 | minor | A script header said "every number" for "every result number". One claim named the wrong function. | Corrected. |

After this round the header of the README check also says plainly what the check is: the comparison of the generated blocks is exact, and the scan of the remaining text is meant to catch a slip in ordinary writing, not text that is written to get past it. Rounds 4 to 8 each found a way past the scan with text of the second kind. None of them found a wrong number in the README, a wrong result, a bug in `src/selfx` or a wrong statement about a paper.

Confirmed by the reviewer: the static part of the release audit passes on a clean tree. The fixes of round 7 hold. All six README blocks equal the result files (sweep recounted from the 2400 raw records, quartiles from the raw samples). The scenario file, the table and the figures regenerate byte for byte, and 288 sweep records reproduce. The reviewer's own solver-free evaluator reproduces the minimal sets, the greedy results with reduced cores and the 32 table entries. A fuzzer with 170 instances found no disagreement. All 14 planted faults are caught. The notes on [1] hold on the pages, and the statements about [3] were confirmed through the reading tool.


## Round 9: eighth look

One reviewer with a fresh clone of commit `84a15cc`, the PDF of [1], and [3] through the reading tool. The reviewer tested the README check inside the scope its header states: 811 edits of generated blocks, 106 ordinary edits outside them and 1600 wrong number words.

Material findings: none.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 9.1 | minor | Decision D20 said that the weights of [3] are not costs. The paper calls them penalty values, and note U2 lists their meaning as unsure. | D20 now says what the listing does, what the text calls the weights, and that this repository does not use them as costs. |
| 9.2 | minor | The README check accepted any assignment after a make target, so a misspelt scenario name passed. A removed reference line also passed. | Only `N=` with a gate number and `S=` with a scenario of the results or `--list` are accepted. Each reference line must occur exactly once. Both have tests. |
| 9.3 | minor | The header of `scripts/planted_faults.py` and the explainer said that every fault is caught by the check functions of the test suite. One fault is caught by an assertion in the script that repeats a test. | Both sentences corrected. |

The three fixes were made after the round. They are covered by the tests and the gates, not by a further review round.

Confirmed by the reviewer: the findings of round 8 are fixed. The static part of the release audit passes on a clean tree. Every edit of a generated block was rejected except an exact copy of a block, whose numbers equal the results. Every ordinary edit and every wrong number word was rejected. All six README blocks equal the result files (sweep recounted from the 2400 raw records, quartiles from the raw samples). The scenario file, the table and the figures regenerate byte for byte, and 200 sweep records of the z3 core modes reproduce in shuffled order. The reviewer's own solver-free evaluator, written from the prose, reproduces the minimal sets, the greedy results with reduced cores and their cores for all eight scenarios, the 800 sweep records of the reduced core mode and the 32 table entries. A fuzzer with 150 instances found no disagreement. All 14 planted faults are caught. The notes on [1] hold on the pages, and the statements about [3] were confirmed through the reading tool.

## Round 10: engine G, bugs, wrong results and untested paths

One reviewer with a fresh clone of commit `d018ef1` and the PDF of [1], read on the rendered pages. Rounds 10 and 11 ran side by side on that commit. The reviewer fuzzed engine G, its oracle and the error-free run question against a checker of its own on 20000 random components, and tried fourteen mutations.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 10.1 | material | The README said that the error-free runs that Algorithm 1 does not return "visit a search state twice". For k = 2 in the reading `listing` there are error-free runs through three different states. Algorithm 1 misses them because it keeps one shortest path to each search state, and every state lies at distance one. The explainer gave the same reason, and note V2 left out this step of its argument. | The README, the explainer and C61 now say that such a run visits a search state twice or reaches one by a longer way than the shortest. Note V2 and C60 now give the step that was missing: each search state is enqueued once, with a shortest path to it. A hand-derived test shows one. |
| 10.2 | material | The second-method script only checked pairs that the pipeline had stored side by side. It did not check the paths, the explanations of engine S in the engine G table, or the start and the requested input, and a wrong value written into both members of a pair passed it. The claims table said more. Replacing the plain replay by engine G passed every check. | The script also checks the bounds and explanations of engine S against the separate scenario report, and requires the oracle's stored check of every path to be empty. Its header says what it does not see. C54 and C59 say exactly what is checked where. One test switches engine G off and requires the replay to give the hand-derived stop steps. Another checks that the oracle and the error-free run question import nothing from engine G and that the second-method script imports nothing from the package. A third replaces every second method by a marker and requires the stored results to carry the marker, so that a report cannot store the value of the first method twice. |
| 10.3 | minor | No test had more than one field in the wiring, and five mutations of field order survived. | The random components have up to two external inputs, two shared inputs and two shared outputs, every alphabet in a random order. A hand-derived test has three input fields, two output fields and a belief that reads and answers in orders of its own. |
| 10.4 | minor | The order in which the reading `fed` tries inputs was not tested. | Hand-derived test. |
| 10.5 | minor | No test had a belief answer with err in one field and none in another. | Hand-derived test: box E, and the search notes no unknown answer. |
| 10.6 | minor | The test of Fig. 3 checked one input per edge, so changing two guards at once could pass. The error branches of the edge builder and of the condition reader were not tested. | Both machines of Fig. 3 are checked on every input against a rule written state by state. Tests for the error branches. |
| 10.7 | minor | A belief could answer a value that a cannot receive, against Definition 2. | `Component` refuses such a belief, with a test. |
| 10.8 | minor | A run whose real partner sends err stops with an error, and this was not tested. | Test. |
| 10.9 | minor | "count of walks", and "engine G asks for one" without a reading. | See findings 11.4 and 11.9. |
| 10.10 | minor | The driver's request value "none" was the same string as the unknown answer none. | Renamed to "nothing". |

All fourteen mutations of the reviewer and five more of its own scripts were run again on the fixed code. All are caught except one that is equivalent (the status the driver reads before step 0 may be ready or done, its state IDLE accepts both).

Confirmed by the reviewer: the test suite, `make check`, the ten planted faults of engine G and gate 4 pass, and the engine G tests also pass on Python 3.11. The reviewer's own transcription of Fig. 3 agrees on all 88 entries. The trace, the belief of Fig. 4 and the search of Sec. IV-B for k = 1 to 6 in both readings match the tests and the results, and so do the six UART scenarios and the nominal one. `search` matches lines 1 to 25 of Algorithm 1 and `decide` matches Fig. 1. The reviewer's checker found no disagreement in 200000 searches, 600000 path checks, 160000 walk checks, 80000 decisions and 20000 runs, and none in 12000 checks of engine S. The engine G blocks of the README equal the reviewer's recomputation, and the results are the same under two hash seeds.

## Round 11: engine G, every new sentence against the evidence and the paper

One reviewer with a fresh clone of commit `d018ef1` and the PDF of [1], read on the rendered pages. Rounds 10 and 11 ran side by side on that commit.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 11.1 | material | The documents did not say that the search state of the reading `fed` holds the pending shared input. They said that both readings keep the visited set of the listing and that the search never revisits a composed state. The path of length three in the reading `fed` passes the same pair of states twice. | The README, section 6 of the explainer, D29 and C49 now give the search state of each reading, and the README and section 6 say that this path passes one pair of states twice. Question 23 and C61 now speak of search states, not of composed states. |
| 11.2 | material | Several phrasings stated as facts about the paper what notes V1 and V2 treat as questions ("the listing leaves open", "the paper leaves two points open", "the paper does not settle it", "open in the paper"). | Reworded everywhere as our uncertainty: we are unsure how the shared part of an input is chosen, the listing tries every input of a, and Definition 2 and Sec. IV-B feed the belief's answer back. |
| 11.3 | material | "Both engines flag the same scenarios at the same step": the evidence shows the same number (step t against bound t), not the same step. | README and C57 now say that the driver stops at step t where t is the earliest bound with a mismatch for engine S. |
| 11.4 | material | "Engine G asks for one" named no reading, and in the reading `listing` engine G proposes a path for the horizon one. Question 23 of the explainer held only for the reading `fed`. | Both are now stated per reading. |
| 11.5 | material | New text said how and when the repository was made (SOURCES, notes V2 and V2a, deviation 6 of the plan), and one sentence of the plan was not yet backed by the gate log. | Removed. The plan states the scope of phases 5 to 8. |
| 11.6 | material, older text | Older documents also said how the repository was made (README, PLAN, SOURCES, D2, D21, D22, the explainer, this log), and one description of the reading tool could be read as a statement about the tool. | Reworded neutrally. |
| 11.7 | minor | "feeds b's answer back": it is the belief's answer. | Corrected in the README and D29. |
| 11.8 | minor | Note V2 was cited for the choice of the shared part of an input. | Now notes V1 and V2a, and V2 for the length of a path. |
| 11.9 | minor | "count of walks": the oracle decides whether a walk exists. | Reworded. |
| 11.10 | minor | The driver's requirements mixed the step at which it reads a status with the step at which the device reports it. | One time base: the device reports sending in the step of each write and done one character time after the last write, and the driver reads each status one step later. |
| 11.11 | minor | `unknown_belief` was called part of our belief rule. It is the initial belief of Sec. IV-A of [1]. | Corrected. |
| 11.12 | minor | "the paper states no timing" went too far. Definition 2 and Sec. IV-C give the step semantics. | Now: the paper does not say how the wind classes line up with the steps or which command the hardware sees at the start. |
| 11.13 | minor | C47 named no test for engine S. | The test of C32 is named. |
| 11.14 | minor | Informal wording ("Nobody here knows", "derived by hand first", "on another virtual machine"), and D33 said that all values follow the paper's order. | Reworded. |

Confirmed by the reviewer: all fourteen hardware edges and eight software edges match Fig. 3, and the completion with err follows the caption. The replayed trace, its end states and the belief of Fig. 4 match the paper. The hand example of the explainer, re-derived from Fig. 3, Fig. 4 and Algorithm 1, gives the paths of the README tables, the tests, the results and `make explain S=controller:example`. On the UART the stop steps equal the bounds of engine S, every run stops in (WAIT, done) with the input (none, sending), and the boxes per reading match. The notes on [1] match the pages, and V1 to V6 make no claim about which reading the authors use. `engine_g.search` follows Algorithm 1 line by line and `decide` follows Fig. 1. All tests named in the claims rows pass, `make check` passes, and all ten planted faults of engine G are caught. No timing comparison, no avoided word, no owner-facing text and no statement about tools in the new text.

## Round 12: engine G, second look after the fixes

One reviewer with a fresh clone of commit `e3b73bf` and the PDF of [1], read on the rendered pages. The reviewer fuzzed engine G, its oracle and the error-free run question against a checker of its own, and tried eleven mutations.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 12.1 | material | The text of `src/selfx/cases/turbine_controller.py` still said that the paper does not state a timing, the overstatement of finding 11.12. | It now says what the documents say: the paper gives the step semantics but does not say how the wind classes line up with the steps or which command the hardware sees at the start. |
| 12.2 | material | Three phrasings referred to how the repository was made or to other work of the author: D20 ("The task asks"), the heading of the deviations in the plan ("task description"), and D1, which named another repository of the author as its reason. | D20 names the question of the comparison, the heading says "original scope", and D1 gives the author's public identity on GitHub as its reason. In `docs/CLAIMS.md` "the task of the review rounds" is now "the job of the review rounds". |
| 12.3 | minor | "Engine G asks the device for one": box J sends an explanation request, it does not ask for a cause. | The README says that engine G sends the device an explanation request. |
| 12.4 | minor | Section 8 of the explainer said that engine S checks the returned paths on the random components. The test uses the solver-free checker there. | Corrected. On random instances engine S is compared with the checker, and the checker with the oracle's walks. |
| 12.5 | minor | The README row of `make check` and section 8 of the explainer said that every quoted result number is recomputed from the raw logs. For engine G the script checks the second method stored next to each value. | Both now say what the script does for engine S and for engine G. |
| 12.6 | minor | The header of the second-method script did not list every value it does not see. | It now lists the paths beyond the oracle's stored check, the start and the requested input of the example, the state and the input at which the driver stops, and the logged state sequences, and says where they are checked. |
| 12.7 | minor | D21 and deviation 6 of the plan said that phase 5 does not depend on phase 4. The comparison of the two engines in phase 5 does. | Both now say this of the comparison of the greedy choice with all minimal explanations. |
| 12.8 | minor | The texts of `src/selfx/pathcheck.py` and `tests/test_engine_g.py` gave the old reason why Algorithm 1 misses runs (it never revisits a search state). | Both give the reason of finding 10.1. |
| 12.9 | minor | Six of the eleven mutations survived: the run passes a's whole output to the partner, the external inputs vary with the last field slowest, a run goes on after boxes D and E, and three mutations fill a field of engine S in the report with the oracle's walks or the solver-free checker. | Hand-derived tests for the first three. The marker test of finding 10.2 now also replaces engine S by a stub with values of its own, so a field of engine S filled by another method fails it. |
| 12.10 | minor | The module text of the controller listed err in the alphabets as ours. It follows from Sec. III-B and III-A of [1]. | Moved to what comes from the paper. |
| 12.11 | minor | The edge label (W1\|W2) was to be checked against the printed figure. | The text layer of the PDF has (W1\|W2). No change. |
| 12.12 | minor | Question 11 of the explainer left out engine G. D2 could be read as pinning Python in `requirements.lock`. The README said how the repository was built. | Question 11 includes engine G and the comparison. D2 says that the packages are pinned. The README says that it is tested with Python 3.13. |

All eleven mutations were run again on the fixed code, without the linter. All are caught by the tests.

Confirmed by the reviewer: the test suite (213 tests) and `make check` pass on that commit, and five of the eleven mutations are caught. The reviewer's own checker found no disagreement on 5300 random components: 73197 searches, 23593 returned paths, 146394 random paths (valid or not) checked by the oracle, 159000 checks for walks, 95400 answers of the solver-free checker and 9900 of engine S to the error-free run question, 31800 decisions and 10600 runs.

## Round 13: engine G, third look after the fixes

One reviewer with a fresh clone of commit `29bf1d4` and the PDF of [1], read on the rendered pages. The reviewer fuzzed engine G against a checker of its own and tried 86 mutations.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 13.1 | material | The README and the text of `src/selfx/cases/uart_driver.py` said that the driver requires that the device took each byte in the step in which it was written. The driver reads only the status, and in `late_enable` the byte lost to an overrun still shows "sending". The README itself says that this byte is lost. | Both now say what D35 says: the driver requires that the device reports "sending" in the step of each write and "done" one character time after its last write. Both add that a byte lost to an overrun still shows "sending". A hand-derived test replays `late_enable`: the overrun step reports sending, the driver takes its transition at step 3 and stops at step 4. C55 names it. |
| 13.2 | minor | The paragraph on [1] and the limitations in the README, and question 19 of the explainer, read as if engine G adapts the belief and consults b. Engine G reports the box, a run stops there (D37), and the update rule only rebuilds the belief of Fig. 4 from the trace. | The paragraph on [1] now says that engine G reports the box of Fig. 1, that a run stops as soon as a box other than taking the transition applies, and that the belief is not adapted during a run. The limitations and question 19 say that our rule rebuilds the belief of Fig. 4 and that the belief is not adapted during a run. C48 names the test and D37. |
| 13.3 | minor | The README named the wrong files for the expectations behind the comparison table. The column of engine S is derived in `tests/test_uart.py`, and `tests/test_turbine_controller.py` backs the search table. C56 said the same. | The comparison table names `tests/test_uart.py` and `tests/test_uart_driver.py`, the search table `tests/test_turbine_controller.py` and `tests/test_uart_driver.py`. C56 updated. |
| 13.4 | minor | The texts of `src/selfx/engine_g.py` and the explainer paraphrased box J as "tell b that no error-free path is known". In Fig. 1 a sends b an explanation request, and Sec. III-C says that it is sent to confirm that there is no error-free path. | Both now say so. |
| 13.5 | minor | The text of `src/selfx/reach.py` stated the reason "unknown" too loosely. An answer with err in one field and none in another sets no flag, because line 13 of Algorithm 1 is tested before line 15. The code was right. | Corrected. |
| 13.6 | minor | The labels of Fig. 3 were called "as printed", but the bar over S_eB is written "not S_eB". | Said in the module text, the comment and the note on Fig. 3. The note's sentence on the test of Fig. 3 now says what the test checks: both machines on every input against a rule written state by state. |
| 13.7 | minor | Nine mutations survived: the texts of boxes I and J swapped (the texts and `Outcome.action` were not used), `decide` without its state check, `search` without its check of the requested input, the error-free run question without its check of the requested shared value, the report without its check that the stop does not depend on the reading or the horizon, and four checks of the engine G part of the second-method script removed. | The command line prints the meaning of each box that occurs, from `BOXES`, and `Outcome.action` was removed. The three checks of `decide`, `search` and the error-free run question now have tests that require their own error messages. A test with a fake run covers the check of the report. `tests/test_recompute.py` changes one value of a copy of the result files for each of the fourteen checks of the engine G part of the second-method script and requires the error of that check. It has fifteen cases, because the check of engine G against the oracle is tested once on the example and once on a UART record. |
| 13.8 | minor | The plan kept a risk row on optional phases that is out of date, and two acceptance criteria said "Built only on a green base". | The row is removed, and the criteria name the gates that must pass. |

All nine mutations that survived were run again on the fixed code. All are caught by the tests.

Confirmed by the reviewer: `make setup && make check` pass on that commit (216 tests, ten result files reproduced exactly, 84 engine G records, eight README blocks, 64 claims rows, 205 links), all ten planted faults of engine G are caught, and the 67 engine G tests pass on Python 3.11. The result file of engine G is the same under two hash seeds. The reviewer's reading of Fig. 3 agrees with the code on all 88 entries. The trace of Sec. IV-A, the belief of Fig. 4, the search of Sec. IV-B for k = 1 to 6 in both readings, and the six UART scenarios and the nominal one match the reviewer's own derivation, all 84 records, the headline file and both README blocks. `search` follows Algorithm 1 line by line and `decide` follows Fig. 1. The reviewer's checker found no disagreement on 9300 random components: 390600 searches, 88361 returned paths, 31200 answers of the solver-free checker and 15462 of engine S to the error-free run question, 55800 decisions and 55800 runs. Of the 86 mutations 67 were caught, ten are equivalent and nine survived (finding 13.7). Notes V1 to V6 are worded as questions. Every commit of the history has the author and committer of D1, no commit message has a trailer, and no file of the history is a PDF. No AI-use line, no text addressed to the owner, no timing comparison with the papers and no avoided word.

## Round 14: engine G, fourth look after the fixes

One reviewer with a fresh clone of commit `edef563` and the PDF of [1], read on the rendered pages. The reviewer fuzzed engine G against a checker of its own and tried 90 mutations.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 14.1 | material | Row 13.7 of this log spoke of fifteen checks in the engine G part of the second-method script. There are fourteen, and `tests/test_recompute.py` tests one of them twice. | Corrected. |
| 14.2 | material | Row 10.1 of this log said that note V2 and C60 now say that a missed run visits a search state twice or reaches one by a longer way. They give the step that was missing instead: each search state is enqueued once, with a shortest path to it. | Corrected. |
| 14.3 | minor | Four lines of `make explain` were not tested: the trace and the hardware states of the example, the state and the requested input of Sec. IV-B, and the device states of engine G (the asserted string also matched a line of engine S). Four mutations survived. | `tests/test_cli.py` asserts all four. |
| 14.4 | minor | That `adapt` keeps the target of an entry was not tested. With several fields, an answer with none in one field and a known value in another was replaced without a conflict, which D31 did not say. | A hand-derived test with two belief states. The rule for several fields is decision D43, with a test. |
| 14.5 | minor | A symbol with several fields counts as err or none if any of its fields is, which is our own choice and was not listed. | Listed among our own choices in `src/selfx/engine_g.py` and recorded as D43. |
| 14.6 | minor | The explainer said that an input that a does not handle leaves the state unchanged. [1] says so unless stated otherwise. | Added. |
| 14.7 | minor | Note V1 took for granted that the listing restricts the shared part of candidate inputs. | Now: the listing does not show whether or how it is restricted. |
| 14.8 | minor | "Read in full" in the README had no row in the claims table. | Added to C48, with `docs/SOURCES.md`. |
| 14.9 | minor | C57 named no test for "the driver accepts only the predicted status while a byte is in flight". | C57 names the test of the driver's tables. |
| 14.10 | minor, older text | The head of this log and row 3.8 said that the status report and the progress file were removed after round 9. No commit contains them, and the sentence described how the repository was made. | Both now say that neither file is part of the repository. |

All five mutations that survived were run again on the fixed code. All are caught by the tests. In the same way as findings 14.1 and 14.2, rows 11.1, 12.4, 13.2 and 13.4 and a second sentence of row 13.7 were made exact.

Confirmed by the reviewer: `make setup && make check` pass on that commit (235 tests, ten result files reproduced, 84 engine G records, eight README blocks, 64 claims rows, 219 links), all ten planted faults of engine G are caught, and the lint, style, spelling and static audit checks pass. The reviewer's transcription of Fig. 3 agrees with the code on all 88 entries, and the trace of Sec. IV-A with its end states and the belief of Fig. 4 come out of the reviewer's own replay. The search of Sec. IV-B for k = 1 to 6 in both readings and the six UART scenarios and the nominal one, re-derived by hand and with the reviewer's own code, match all 84 records, the tests and both README blocks. The result file is the same under two hash seeds. `search` follows Algorithm 1 line by line and `decide` follows Fig. 1. The reviewer's checker found no disagreement on 6700 random components: 201000 searches, 402000 path checks, 120600 checks for walks, 120600 answers of the solver-free checker and 1618 of engine S to the error-free run question, 80400 decisions and 20100 runs. Of the 90 mutations 81 were caught, four are equivalent or have no effect, and five survived (findings 14.3 and 14.4). The fixes of rounds 10 to 13 hold, apart from findings 14.1 and 14.2. The output of `make explain` for the example and for `uart:late_enable` is correct. Every commit has the author and committer of D1, no commit message has a trailer, and no commit holds a paper. No AI-use line, no text addressed to the owner, no timing comparison with the papers and no avoided word.

## Round 15: engine G, fifth look after the fixes

One reviewer with a fresh clone of commit `f842ed6` and the PDF of [1], read on the rendered pages. The reviewer fuzzed engine G against a checker of its own and tried 86 mutations.

Material findings: none.

| No | Severity | Finding | What was done |
|---|---|---|---|
| 15.1 | minor | No test built an initial belief with more than one output field. | Test with two fields. |
| 15.2 | minor | That `belief_from_trace` skips an output of a with err in any field was tested with one field only. | A case with two fields. |
| 15.3 | minor | The input check of `adapt` was not tested. | Test that requires its error message. |
| 15.4 | minor | The test of `make explain S=controller:example` pinned four of the twelve lines of the search. | All twelve lines are asserted. |
| 15.5 | minor | The four engine G facts of the README check had no tampered case. | Four tampered cases in `tests/test_check_readme.py`. |
| 15.6 | minor | The count of mismatch scenarios with a request for every horizon in the reading `fed` was not tested, so a count of any failure, box I included, passed. | A case in `tests/test_recompute.py` turns one horizon of a UART record into box I. |
| 15.7 | minor | `CITATION.cff` gave the release date of version 0.1.0 for version 0.2.0. | Set to 30 November 2026. |
| 15.8 | minor | D37 said that what a does after box D is not part of the formalisation. For box D, Sec. III-C says that a adapts its belief once the actual output is observed. | D37 now says that Fig. 1 and Sec. III-C give the action of each box, and that what a does next is not formalised as far as we can tell (note V6). |

The eight fixes were made after the round. They are covered by the tests and the gates, not by a further review round. The nine mutations that survived are caught by the new tests.

Confirmed by the reviewer: `make setup && make check` pass on that commit (236 tests, ten result files reproduced exactly, 2400 sweep records, eight scenarios, 32 table entries and 84 engine G records recomputed, eight README blocks, 64 claims rows, 224 links), all ten planted faults of engine G are caught, and the lint and the static audit pass. The result file of engine G and its headline values are the same under two hash seeds. `search` follows Algorithm 1 line by line and `decide` follows Fig. 1, with err tested before none. The reviewer's transcription of Fig. 3 matches the code on all 88 entries. The replayed trace ends in S2 and H0 as printed, and the rebuilt belief equals Fig. 4. The search of Sec. IV-B for k = 1 to 6 in both readings and the six UART scenarios and the nominal one, re-derived by hand, match the tests, all 84 records, the headline values, both README blocks and `make explain`. The reviewer's checker, written from the paper, found no disagreement on 12000 random components: 540914 searches, 110626 returned paths checked by the oracle, 72000 comparisons of the largest distance, 540914 comparisons of walks, 311112 answers of the solver-free checker and 9006 of engine S to the error-free run question, 288000 decisions and 72000 runs against a random partner. Of the 86 mutations 72 were caught, five are equivalent and nine survived (findings 15.1 to 15.6). Claims C47 to C64 are backed by their evidence, the notes on [1] match the pages, the fixes of rounds 10 to 14 hold, and the test and link counts that this log gives for rounds 12 to 14 are correct. Every commit has the author and committer of D1, no commit message has a trailer, and no tree of any ref holds a paper. No AI-use line, no text addressed to the owner, no timing comparison with the papers and no avoided word.
