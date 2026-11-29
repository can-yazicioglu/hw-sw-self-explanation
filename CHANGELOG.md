# Changelog

## 0.1.0

A small reimplementation and exercise on self-explanation between interacting Mealy machines.

What this version contains:

- A Mealy machine core with structured alphabets, input completion and series composition with a feedback loop, after the definitions of Göttsch and Fey [1].
- An implementation of the greedy SMT-based explanation method of Alkhiyami, Martino and Fey [3], written from the paper's description, with three ways of obtaining the unsatisfiable core and a search for all minimal explanations.
- Solver-free checkers and a brute-force search that the engine is tested against.
- A reconstruction of the wind park case from the description in [3], and a UART transmitter that explains itself to its driver in six mismatch scenarios.
- A comparison of the greedy result with all minimal explanations on eight scenarios, a sweep over random weights, a precomputed table for the anticipated UART situations, and timings.

How to check it: `make setup`, then `make check`. Every result number in the README is regenerated and compared. `docs/VERIFICATION.md` is the gate log and `docs/REVIEW.md` the review log.

What it does not contain: the algorithm of [1] is not implemented. The authors' code and the Zenodo archive of [3] were not used. The wind park model is a reconstruction, not the authors' model. Timings are Python on a virtual machine and say nothing about a real device.

The numbers in brackets refer to the reference list in `README.md`.
