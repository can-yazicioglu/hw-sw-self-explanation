# Verification log

Each gate run appends one dated entry. A gate passes only if every check in it passes.

## Gate 0: PASSED (2026-11-28 20:59 GMT)

- PASS: phase 0 documents exist and every source has a mark
- PASS: prose style of the documents
- PASS: papers folder is ignored and not tracked

## Gate 1: PASSED (2026-11-28 21:02 GMT)

- PASS: lint
- PASS: Mealy machine tests (hand-worked and property-based)
- PASS: planted fault: wrong transition is caught

## Gate 2: PASSED (2026-11-28 21:12 GMT)

- PASS: lint
- PASS: formula interpreters and solver-free checkers
- PASS: engine S against the oracles
- PASS: wind park reconstruction returns the reported explanation
- PASS: planted faults: wrong transition, missing assumption, wrong bound

## Gate 3: PASSED (2026-11-28 21:20 GMT)

- PASS: lint
- PASS: UART device, driver view and scenarios
- PASS: planted faults on the UART use case
