"""Fail if the README and the results disagree.

A lint for the README. It does not parse Markdown. It works on the raw text,
line by line, and does exactly this:

1. Generated blocks. Each block must equal what `render.py` produces from the
   results. The blocks are then set aside. Everything below is about the rest.
2. Reference lines. Each line of REFERENCES must occur exactly once. These
   lines are then set aside (their bibliographic data is covered by
   docs/SOURCES.md).
3. Numeric characters. In every other line a numeric character (a digit of
   any script, a superscript, a fraction) may appear only inside one of the
   strings of ALLOWED_LITERALS.
4. Number words ("two" to "twelve", "thirteen" to "nineteen", the tens,
   "hundred", "thousand", "dozen", in any letter case). Each must be part of
   a fact listed in `facts`, which is then checked against the code or the
   results, or of a phrase of NEUTRAL.
5. The word "make". Wherever it occurs, the words that follow it on the line,
   up to a backtick, a vertical bar, an ampersand or the end of the line,
   must be existing targets of the Makefile or one of two assignments: N= with
   a gate number of scripts/gate.sh, or S= with a scenario of the results or
   --list. The README therefore does not use "make" as an ordinary verb.
6. The words in AVOIDED and the string "-m selfx" must not occur.

A word here is a run of letters: in steps 4 to 6 a word ends where the next
character is not a letter, so emphasis marks and underscores do not hide it.

What it does not check: the word "one", ordinals, words such as "half" or
"twice", Roman numerals written with letters, and whether a right number
stands in a right sentence.

What this is and is not. Step 1 is an exact comparison: a result number in a
generated block cannot differ from the results. Steps 2 to 6 are a scan of
ordinary writing. They are meant to catch a slip when the text is edited,
not text that is written to get past them.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.render import BLOCKS, pattern  # noqa: E402
from selfx import engine_g, engine_s, experiments  # noqa: E402
from selfx.cases import uart, windpark  # noqa: E402

AVOIDED = ("novel", "state of the art", "state-of-the-art", "first", "breakthrough")
ALLOWED_LITERALS = (
    "[1]",
    "[2]",
    "[3]",
    "[4]",
    "z3",
    "Python 3.13",
    "(DATE 2026)",
    "(REW 2022)",
    "Letters, 2026)",
    "`E.1`",
    "`E.2`",
    "`E.3`",
    "`{A.1, C.2, E.3}`",  # the core printed in [3] (claim C44)
    "N=2",  # the example of `make gate`
    "Algorithm 1",  # [1], the error-avoidance search
    "Definition 2",  # [1], series composition with feedback loop
    "Fig. 1",  # [1], the decision structure
    "Fig. 3",  # [1], the machines of the wind turbine controller
    "Fig. 4",  # [1], the early belief
    "notes V1 and V2a",  # docs/PAPER_NOTES.md, points about Algorithm 1 of [1]
    "note V2",
)
# The reference list, line for line. See docs/SOURCES.md for how each entry was checked.
REFERENCES = (
    '- [1] F.-S. Göttsch and G. Fey, "Adaptable Mealy Machine Models for Self-Explainable '
    'Systems", IEEE Embedded Systems Letters, early access, 2026. '
    "https://doi.org/10.1109/LES.2026.3733188",
    '- [2] G. Fey, M. Fränzle and R. Drechsler, "Self-Explanation in Systems of Systems", IEEE '
    "International Requirements Engineering Conference Workshops (REW), 2022, pp. 85-91. "
    "https://doi.org/10.1109/REW56159.2022.00023",
    '- [3] M. Alkhiyami, G. Martino and G. Fey, "Automated Self-Explanation of Expected versus '
    'Perceived Behavior for Interacting Digital Systems", Design, Automation and Test in Europe '
    "Conference (DATE), 2026. https://doi.org/10.23919/DATE69613.2026.11539701",
    '- [4] M. Alkhiyami, G. Martino and G. Fey, "Reproducing the Experiments of Automated '
    'Self-Explanation of Expected versus Perceived Behavior for Interacting Digital Systems", '
    "Zenodo, 2026. https://doi.org/10.5281/zenodo.18220339",
)
WORD = {
    w: n
    for n, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve".split()
    )
}
# A word ends where the next character is not a letter (an underscore or an
# asterisk used for emphasis does not join it to anything).
START, END = r"(?<![A-Za-z])", r"(?![A-Za-z])"
NUMBER_WORD = re.compile(
    START + "(" + "|".join(w for w in WORD if w != "one") + r"|thirteen|fourteen|fifteen"
    r"|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty"
    r"|ninety|hundred|thousand|dozen)" + END,
    re.I,
)
# Phrases with a number word that state no checkable quantity.
NEUTRAL = re.compile(
    r"two interacting systems|compares the two|Two things are worth|Three more points"
    r"|two cores|two ways|the two meet|the two encodings|the two numbers",
)


def n(word: str) -> int:
    return WORD[word.lower()]


def facts(results: Path) -> list[tuple[str, object]]:
    """(pattern, check). The check gets the regex match and returns True if the
    README is right. A pattern without a group states a fixed fact."""
    headline = json.loads((results / "headline.json").read_text(encoding="utf-8"))
    scenarios = json.loads((results / "scenarios.json").read_text(encoding="utf-8"))
    turbine = windpark.turbine()
    table_one = [a for a in windpark.instance().assumptions if a.name != "C.0"]
    by_key = uart.BY_KEY
    burst = scenarios["uart:burst_blocked"]["greedy"]["reduced"]["explanation"]
    g = json.loads((results / "engine_g.json").read_text(encoding="utf-8"))
    fed_rows = g["controller:example"]["search"]["fed"]["horizons"]
    fed_longest = max((row["k"] for row in fed_rows if row["status"] == "ok"), default=0)
    return [
        (r"(\w+) scenarios\b(?! they)", lambda m: n(m[1]) == headline["scenarios"]),
        (r"In (\w+) scenarios they do not", lambda m: n(m[1]) == len(uart.SCENARIOS)),
        (r"In all (\w+) the driver", lambda m: n(m[1]) == len(uart.SCENARIOS)),
        (r"(\w+) greedy columns", lambda m: n(m[1]) == len(engine_s.CORE_MODES)),
        (r"all (\w+) core modes", lambda m: n(m[1]) == len(engine_s.CORE_MODES)),
        (
            r"the (\w+) z3 core modes",
            lambda m: n(m[1]) == sum(mode.startswith("solver") for mode in engine_s.CORE_MODES),
        ),
        (r"(\w+) outward states", lambda m: n(m[1]) == len(windpark.OUTWARD)),
        (
            r"(\w+) (named )?internal (turbine states|ones)",
            lambda m: n(m[1]) == len(turbine.states) - len(windpark.OUTWARD),
        ),
        (r"(\w+) assumptions of Table I", lambda m: n(m[1]) == len(table_one)),
        (r"(\w+) wiring assumption", lambda m: n(m[1]) == 1),
        (r"bound (\w+) is the bound", lambda m: n(m[1]) == windpark.BASELINE_BOUND),
        (r"gives the count ten\b", lambda m: True),  # from [3], Sec. VII-C and Table III (C43)
        (r"lists (\w+) turbine states by name", lambda m: n(m[1]) == len(turbine.states)),
        (r"the same (\w+) as our model", lambda m: n(m[1]) == len(turbine.states)),
        (r"(\w+)-entry transmit FIFO", lambda m: n(m[1]) == uart.FIFO_DEPTH),
        (r"up to (\w+) steps", lambda m: n(m[1]) == uart.NOMINAL_CHECK_STEPS),
        (
            r"(\w+) independent obstacles",
            lambda m: (
                [len(s) for s in scenarios["uart:disabled_no_clock"]["minimal_explanations"]]
                == [n(m[1])]
            ),
        ),
        (r"(\w+) writes while CTS", lambda m: n(m[1]) == by_key["burst_blocked"].writes),
        (r"(\w+) writes before the transmitter", lambda m: n(m[1]) == by_key["late_enable"].writes),
        (
            r"give (\w+) CTS facts",
            lambda m: len(burst) == n(m[1]) and all(x.startswith("cts@") for x in burst),
        ),
        (
            r"one or two writes",
            lambda m: {s["writes"] for s in experiments.uart_situations()} == {1, 2},
        ),
        (r"the (\w+) conditions held constant", lambda m: n(m[1]) == len(experiments.SIGNALS)),
        (
            r"at most (\w+)\.",
            lambda m: max(len(s["soft_assumptions"]) for s in scenarios.values()) == n(m[1]),
        ),
        (r"(\w+) readings", lambda m: n(m[1]) == len(engine_g.READINGS)),
        # [1], Sec. IV-B, as read on the page (claim C51).
        (r"reports an error-free path of length three\b", lambda m: True),
        (
            r"returns a path of length (\w+) for the horizon (\w+)",
            lambda m: n(m[1]) == n(m[2]) == fed_longest,
        ),
        (r"The path of length (\w+) in the reading", lambda m: n(m[1]) == fed_longest),
        (
            r"The (\w+) wind park scenarios",
            lambda m: n(m[1]) == sum(key.startswith("windpark:") for key in scenarios),
        ),
    ]


def check(text: str) -> list[str]:
    """All problems of a README text. Empty means the text passes."""
    errors = []
    outside = text
    for name, render in BLOCKS.items():
        match = pattern(name).search(text)
        if not match:
            errors.append(f"missing block {name}")
            continue
        if match.group(2) != render():
            errors.append(f"block '{name}' differs. Run: python scripts/render.py --update")
        outside = outside.replace(match.group(0), "")

    lowered = text.lower()
    for word in AVOIDED:
        if re.search(START + re.escape(word) + END, lowered):
            errors.append(f"README uses the avoided word '{word}'")

    lines = text.splitlines()
    for reference in REFERENCES:
        if lines.count(reference) != 1:
            errors.append(f"reference line missing, changed or repeated: {reference[:60]}")

    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    targets = set(re.findall(r"^([\w\-]+):", makefile, flags=re.M))
    gate_script = (ROOT / "scripts" / "gate.sh").read_text(encoding="utf-8")
    scenario_keys = json.loads((ROOT / "results" / "scenarios.json").read_text(encoding="utf-8"))
    assignments = {f"N={n}" for n in re.findall(r"^  (\d+)\)", gate_script, flags=re.M)}
    assignments |= {f"S={key}" for key in scenario_keys} | {"S=--list"}
    engine_g_keys = json.loads((ROOT / "results" / "engine_g.json").read_text(encoding="utf-8"))
    assignments |= {f"S={key}" for key in engine_g_keys if key.startswith("controller:")}
    fact_list = facts(ROOT / "results")
    for line in outside.splitlines():
        if line in REFERENCES:
            continue
        # Numeric characters.
        # Positions covered by an allowed literal, found in the unchanged line.
        allowed = set()
        for literal in ALLOWED_LITERALS:
            at = line.find(literal)
            while at != -1:
                allowed.update(range(at, at + len(literal)))
                at = line.find(literal, at + 1)
        if any(
            unicodedata.category(ch).startswith("N") and pos not in allowed
            for pos, ch in enumerate(line)
        ):
            errors.append(f"number outside a generated block: {line.strip()[:90]}")
        # Number words: each must be a checked fact or a listed neutral phrase.
        rest = line
        for regex, verify in fact_list:
            for m in re.finditer(regex, line):
                try:
                    ok = verify(m)
                except KeyError:
                    continue  # the word in the group is not a number word
                if not ok:
                    errors.append(f"README states '{m[0]}', the code or results say otherwise")
                rest = rest.replace(m[0], " ")
        rest = NEUTRAL.sub(" ", rest)
        for m in NUMBER_WORD.finditer(rest):
            errors.append(f"unchecked number word '{m[0]}' in: {line.strip()[:80]}")
        # The word "make": only existing targets and assignments may follow.
        for m in re.finditer(START + "make" + END + r"([^`|&\n]*)", line, flags=re.I):
            words = m[1].split()
            if not words:
                errors.append(f"'make' without a target in: {line.strip()[:80]}")
            for word in words:
                if word not in targets and word not in assignments:
                    errors.append(f"'make {word}': not a target or a known assignment")

    if "-m selfx" in text:
        errors.append("README runs the module directly. Use `make explain` (sets the path)")
    return errors


def main() -> None:
    errors = check((ROOT / "README.md").read_text(encoding="utf-8"))
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print(f"README: {len(BLOCKS)} generated blocks match the results, no stray numbers")


if __name__ == "__main__":
    main()
