# Review log

Fresh-eyes reviews by a reviewer that sees only the repository. Each round lists its findings and what was done about them.

Some findings mention a status report and a progress file. Both were working documents and were removed from the repository after round 9 (see finding 3.8).

Rounds 1 and 2 ran side by side on commit `e768396`. Each reviewer had a fresh clone and nothing else. The reviewer of round 2 also had the PDF of [1] and read [3] through the same kind of reading tool as the build.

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
| 3.8 | minor | The status report and the progress file at the top level are written for the repository owner. | Both files were removed from the repository after round 9. |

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
