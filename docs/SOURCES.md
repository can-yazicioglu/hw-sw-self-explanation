# Sources

Every source this repository relies on, with what was taken from it and how far it was read.
Marks: **read in full**, **read in part**, **not read**. A source marked "not read" carries no claim here.
All sources were opened on 28 November 2026.

## Primary papers

### [1] Göttsch and Fey, adaptable Mealy machine models

- F.-S. Göttsch and G. Fey, "Adaptable Mealy Machine Models for Self-Explainable Systems", IEEE Embedded Systems Letters, early access, 2026.
- DOI: https://doi.org/10.1109/LES.2026.3733188 (resolves to IEEE Xplore document 11690597).
- Copy used: the author's accepted version, 4 pages, held locally in the ignored `papers/` folder. It is not open access and is not part of this repository.
- Mark: **read in full**. The extracted text was read once. Then all formal parts (Definitions 1 and 2, Figure 1, Algorithm 1, Figures 2 to 5, the case study) were read again on the rendered pages while the notes were checked.
- Taken from it: Mealy machine definition, input completeness with `err` self-loops, `none` self-loops for unknown belief, series composition with feedback loop, the decision structure of Figure 1, Algorithm 1, the wind turbine models of Figure 3, the trace and the early belief of Section IV-A, the scenario of Section IV-B.
- Not verified by us: the exact publication date. The IEEE Xplore page returned no content to our tool.

### [3] Alkhiyami, Martino and Fey, automated self-explanation

- M. Alkhiyami, G. Martino and G. Fey, "Automated Self-Explanation of Expected versus Perceived Behavior for Interacting Digital Systems", Design, Automation and Test in Europe Conference (DATE), 2026.
- DOI: https://doi.org/10.23919/DATE69613.2026.11539701
- Metadata checked against the TUHH Open Research record https://hdl.handle.net/11420/63605 (title, authors, venue, DOI agree).
- Open PDF: https://past.date-conference.com/proceedings-archive/2026/DATA/388.pdf
- Mark: **read in part**. Important limitation: the PDF could not be downloaded into the build environment (the host is blocked there), and the same URL returned "page not found" in a desktop browser on the evening of 28 November 2026. The paper was read through a web reading tool that answers questions about the document text. Four passes of questions covered every section. We did not see the typeset pages, the figure, or the printed layout of the tables and equations. Everything we state about [3] is therefore listed in `PAPER_NOTES.md` together with a "check by eye" list for a reader who has the PDF.
- Taken from it: the structure of the method (two Mealy machines, assumption classes, hard and soft, explanation target, bounded unrolling, unsatisfiable core, greedy weighted choice), the algorithm listing, Tables I and II (assumption descriptions), the reported cores and explanations, the two open points named by the authors.
- Not given by the paper (as far as our reading shows): transition tables of the case study models, the weights, the solver.

### [2] Fey, Fränzle and Drechsler, self-explanation in systems of systems

- G. Fey, M. Fränzle and R. Drechsler, "Self-Explanation in Systems of Systems", 30th IEEE International Requirements Engineering Conference Workshops (REW 2022), pp. 85-91, 2022.
- DOI: https://doi.org/10.1109/REW56159.2022.00023
- Metadata checked against the TUHH Open Research record http://hdl.handle.net/11420/14267 and the dblp entry https://dblp.org/rec/conf/re/FeyFD22
- Mark: **read in part** (abstract only, from the TUHH record). The full text is not openly available to us.
- Taken from it: nothing beyond the fact that it gives the conceptual framework that [1] and [3] cite. No technical claim in this repository rests on [2].

## Artifacts

### Zenodo record of [3]

- "Reproducing the Experiments of Automated Self-Explanation of Expected versus Perceived Behavior for Interacting Digital Systems", M. Alkhiyami, G. Martino, G. Fey, Zenodo, 2026. Licence: Creative Commons Attribution 4.0 International.
- Version v1.0: https://doi.org/10.5281/zenodo.18220339 (one file, `ducode-master.zip`, 25.4 MB).
- Version v2: https://doi.org/10.5281/zenodo.19370221 (one file, `ducode-master.zip`, 25.1 MB). The record does not say what changed.
- Mark: **read in part** (the two record pages). The archive itself is **not read**: the build environment cannot reach zenodo.org and the archive preview is closed to our reading tool.
- Taken from it: nothing. No code, model or number in this repository comes from the archive.

## Related work seen during the search (context only)

All of the following are **not read** beyond a title or a search snippet. They are listed so that a reader knows what we saw. No claim rests on them.

- S. Schuler, F. D. Adegas and A. Anta, "Hybrid Modelling of a Wind Turbine (Benchmark Proposal)", 2017. Cited by [1] as the basis of its example.
- B. von Berg and B. K. Aichernig, "Extending AALpy with Passive Learning: A Generalized State-Merging Approach", arXiv:2506.06333, 2025. Cited by [1] for passive k-Tails.
- B. Könighofer et al., "Shield synthesis", Formal Methods in System Design 51(2), 2017. Cited by [1] for the composition.
- M. Blumreiter et al., "Towards Self-Explainable Cyber-Physical Systems", arXiv:1908.04698, 2019 (the MAB-EX loop).
- G. Fey and R. Drechsler, "Self-Explaining Digital Systems: Some Technical Steps", 2019, and R. Drechsler, C. Lüth, G. Fey and T. Güneysu, "Towards Self-Explaining Digital Systems: A Design Methodology for the Next Generation", IVSW 2018.
- R. Nieuwenhuis, A. Oliveras and E. Rodríguez-Carbonell, "WhyUnsat: A Practical Explanation Tool", SAT 2026, https://doi.org/10.4230/LIPIcs.SAT.2026.39 (a tool for explaining unsatisfiability, not about self-explanation).

## Search for other public implementations

Two web searches on 28 November 2026 (title of [3] with author names, and a keyword search for self-explanation with Mealy machines, unsatisfiable cores and SMT) returned one public implementation of [3]: the authors' own Zenodo record above. We found no public implementation of [1]. This is the result of a short search and not a statement that none exists.

## Tools

- `z3-solver` 5.4.1.0 from PyPI (https://pypi.org/project/z3-solver/), the solver used by engine S. Its behaviour is not taken on trust: every answer is checked against solver-free code in this repository.
- `pytest` 9.2.0, `hypothesis` 6.170.23, `ruff` 0.17.6, Graphviz 2.43.0 (optional, only for drawing).
