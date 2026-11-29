"""Fail if the README and the results disagree.

A lint for the README. What it checks:

1. Every generated block equals what `render.py` produces from the results.
2. Digits outside the generated blocks. Outside the section "References" a
   digit may appear only
   * in one of the literal strings of ALLOWED_LITERALS,
   * in a link target,
   * in a code span that is an existing path, a `make` command with an
     existing target, the name of an assumption of a reported scenario, or
     one of the sets in ALLOWED_SETS.
3. Number words outside the blocks ("two" to "twelve", the tens, "hundred",
   "thousand", "dozen"): each must be a fact listed in `facts`, which is then
   checked against the code or the results, or a phrase of NEUTRAL.
4. The README names only `make` targets that exist, does not run the module
   directly, and avoids the words in AVOIDED.

What it does not check: the word "one", ordinals, words such as "half" or
"twice", Roman numerals, whether a right number stands in a right sentence,
and the bibliographic data in the section "References" (see docs/SOURCES.md
for those). It lowers the risk of a wrong number. It is not a proof.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.render import BLOCKS, pattern  # noqa: E402
from selfx import engine_s, experiments  # noqa: E402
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
)
ALLOWED_SETS = ("{A.1, C.2, E.3}",)  # the core printed in [3] (claim C44)
WORD = {
    w: n
    for n, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve".split()
    )
}
NUMBER_WORD = re.compile(
    r"\b(" + "|".join(w for w in WORD if w != "one") + r"|thirteen|fourteen|fifteen|sixteen"
    r"|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
    r"|hundred|thousand|dozen)\b",
    re.I,
)
# Phrases with a number word that state no checkable quantity.
NEUTRAL = re.compile(
    r"two interacting systems|compares the two|Two things are worth|Three more points"
    r"|two cores|two ways",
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
    ]


def assumption_names() -> set[str]:
    names = set()
    for _, inst, _ in experiments.scenario_instances():
        names |= {a.name for a in inst.assumptions}
    return names


def code_span_ok(span: str, names: set[str], makefile: str) -> bool:
    """May this code span contain a digit?"""
    if span in names or span in ALLOWED_SETS:
        return True
    command = re.fullmatch(r"make (\w+)( [A-Z]=[\w:.@\-]+)*", span)
    if command:
        return re.search(rf"^{command[1]}:", makefile, re.M) is not None
    return "/" in span and " " not in span and (ROOT / span).exists()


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
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            errors.append(f"README uses the avoided word '{word}'")

    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    names = assumption_names()
    fact_list = facts(ROOT / "results")
    in_references = False
    for line in outside.splitlines():
        if line.startswith("## "):
            in_references = line.strip() == "## References"
        # Code spans: a digit needs a reason.
        for span in re.findall(r"`([^`]*)`", line):
            if re.search(r"\d", span) and not code_span_ok(span, names, makefile):
                errors.append(f"number in a code span outside a block: `{span}`")
        plain = re.sub(r"`[^`]*`", " ", line)  # code spans are judged above
        plain = re.sub(r"\]\([^)]*\)", "]", plain)  # link targets
        # Digits in the text.
        if not in_references:
            digits = plain
            for literal in ALLOWED_LITERALS:
                digits = digits.replace(literal, " ")
            if re.search(r"\d", digits):
                errors.append(f"number outside a generated block: {line.strip()[:90]}")
        # Number words: each must be a checked fact or a listed neutral phrase.
        rest = plain
        for regex, verify in fact_list:
            for m in re.finditer(regex, plain):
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

    for target in set(re.findall(r"`make (\w+)", text) + re.findall(r"^make (\w+)", text, re.M)):
        if not re.search(rf"^{target}:", makefile, re.M):
            errors.append(f"README names the make target '{target}', which does not exist")
    if ".venv/bin/python -m selfx" in text:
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
