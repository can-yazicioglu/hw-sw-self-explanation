# Changelog

## 0.2.0

Adds engine G, after the model-based method of Göttsch and Fey [1].

- Algorithm 1 of [1] (error avoidance by search) and the decision structure of its Fig. 1, written from the paper. We are unsure how the part of an input that the partner sends is chosen during the search, so the search has two readings, reported side by side. Which one the authors' implementation uses is not known here.
- The wind turbine controller example of [1]: both machines of Fig. 3 transcribed edge by edge, the trace of Sec. IV-A replayed with a timing of ours, the belief of Fig. 4 rebuilt from it with our own update rule, and the search of Sec. IV-B in both readings.
- The UART use case from the driver's side: the driver is the component, the device its partner, and the driver view its belief.
- A solver-free oracle for engine G, and the error-free run question posed to engine S.
- A comparison of the two engines on the UART scenarios and the example of [1].
- A statement on the use of AI at the end of the README.

What it does not contain: passive k-Tails and the simulation of Sec. IV-C of [1]. The wind park scenarios of [3] are not run on engine G.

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
