"""Fail if the README and the results disagree.

A lint for the README. It works line by line and does exactly this:

1. Generated blocks. Each block must equal what `render.py` produces from the
   results. The blocks are then set aside. Everything below is about the rest.
2. Fenced code blocks. A line that holds a digit or a number word must be a
   chain of `make` commands. Every `make` target in a fenced line must exist.
3. Code spans (text between backticks). A span that holds a digit or a number
   word must be an existing path, a `make` command, the name of an assumption
   of a reported scenario, or one of ALLOWED_SETS. Every `make` target in a
   span must exist.
4. Links. The target of a link is ignored if it is a web address, an anchor
   or an existing path. Any other parenthesis after a "]" is treated as text.
5. Digits in the remaining text (any numeric character). Outside the section
   "References" a digit may appear only inside one of the strings of
   ALLOWED_LITERALS.
6. Number words in the remaining text ("two" to "twelve", "thirteen" to
   "nineteen", the tens, "hundred", "thousand", "dozen"). Each must be part
   of a fact listed in `facts`, which is then checked against the code or
   the results, or of a phrase of NEUTRAL.
7. The words in AVOIDED and the string "-m selfx" must not occur.

What it does not check: the word "one", ordinals, words such as "half" or
"twice", Roman numerals, `make` commands written in plain prose, whether a
right number stands in a right sentence, and the bibliographic data in the
section "References" (docs/SOURCES.md covers those). It lowers the risk of a
wrong number in the README. It is not a proof.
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


MAKE_COMMAND = r"make \w+( [A-Z]=[\w:.@\-]+)*"
MAKE_CHAIN = re.compile(rf"{MAKE_COMMAND}( && {MAKE_COMMAND})*")


def assumption_names() -> set[str]:
    names = set()
    for _, inst, _ in experiments.scenario_instances():
        names |= {a.name for a in inst.assumptions}
    return names


def code_span_ok(span: str, names: set[str], makefile: str) -> bool:
    """May this code span contain a digit or a number word?"""
    if span in names or span in ALLOWED_SETS:
        return True
    if re.fullmatch(MAKE_COMMAND, span):
        return True  # the target itself is checked separately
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

    def has_digit(piece: str) -> bool:
        # Any numeric character: decimal digits of any script, superscripts,
        # fractions and Roman numeral characters.
        return any(unicodedata.category(ch).startswith("N") for ch in piece)

    def has_number(piece: str) -> bool:
        return has_digit(piece) or bool(NUMBER_WORD.search(piece))

    def check_targets(piece: str, where: str) -> None:
        for target in re.findall(r"\bmake (\w+)", piece):
            if not re.search(rf"^{target}:", makefile, re.M):
                errors.append(f"{where} names the make target '{target}', which does not exist")

    def link_target_ok(target: str) -> bool:
        if re.fullmatch(r"https?://\S+", target) or re.fullmatch(r"#[\w\-]+", target):
            return True
        path = target.split("#")[0]
        return bool(path) and " " not in target and (ROOT / path).exists()

    in_references = False
    in_fence = False
    for line in outside.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            check_targets(line, "a code block")
            if has_number(line) and not MAKE_CHAIN.fullmatch(line.strip()):
                errors.append(f"number in a code block: {line.strip()[:80]}")
            continue
        if line.startswith("## "):
            in_references = line.strip() == "## References"
        for span in re.findall(r"`([^`]*)`", line):
            check_targets(span, f"the code span `{span}`")
            if has_number(span) and not code_span_ok(span, names, makefile):
                errors.append(f"number in a code span outside a block: `{span}`")
        plain = re.sub(r"`[^`]*`", " ", line)  # code spans were judged above
        plain = re.sub(  # drop the targets of real links, keep everything else
            r"\]\(([^)]*)\)", lambda m: "]" if link_target_ok(m[1]) else m[0], plain
        )
        if not in_references:
            digits = plain
            for literal in ALLOWED_LITERALS:
                digits = digits.replace(literal, " ")
            if has_digit(digits):
                errors.append(f"number outside a generated block: {line.strip()[:90]}")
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
