"""Fail if the README and the results disagree.

Checks:
* every generated block equals what `render.py` produces from the results,
* no digit appears outside the generated blocks, except in a short list of
  contexts (reference numbers, citation years, versions, paths and commands),
* every number word outside the blocks is either a listed fact, which is then
  checked against the code or the results, or a listed phrase without a fact,
* the README names only make targets that exist and avoids a few words.

This lowers the risk of a wrong number in the text. It is not a proof: ordinals
and words such as "half" or "twice" are not scanned, and a sentence can be
wrong without containing a number.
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
WORD = {
    w: n
    for n, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve".split()
    )
}
# "one" is left out of the scan: it is nearly always a pronoun or an article.
NUMBER_WORD = re.compile(
    r"\b("
    + "|".join(w for w in WORD if w != "one")
    + r"|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
    r"|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|dozen)\b",
    re.I,
)
# Digits that may appear in the hand-written text.
ALLOWED_DIGITS = re.compile(
    r"\[\d\]"  # reference numbers
    r"|\((DATE|REW) 20\d\d\)|(DATE\)|REW\)|access|Zenodo|Letters), 20\d\d"  # citation years
    r"|Python \d+(\.\d+)*|\bz3\b|v\d+\.\d+\.\d+"  # versions and the solver name
    r"|Sec\. [IVX]+|pp\. \d+-\d+|Definition \d|Algorithm \d|Eq\. \d|Figure \d"
)


# A code span may hold a digit only if it is a name, a path, a command or a
# set of assumption names. Anything else with a digit is treated as a number.
CODE_WITH_DIGITS = re.compile(
    r"[A-Za-z_][\w.@:+\-/]*"  # one word that starts with a letter: E.1, cts@0, a path
    r"|make [\w =:.@\-]+"  # a make command
    r"|\{[A-Z]\.\d(, [A-Z]\.\d)*\}"  # a set of assumption names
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
        (r"names (\w+) turbine states", lambda m: n(m[1]) == len(turbine.states)),
        (r"the same (\w+) as our model", lambda m: n(m[1]) == len(turbine.states)),
        (r"Table III lists ten\b", lambda m: True),  # from [3], Table III (claim C43)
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


# Phrases with a number word that state no checkable quantity.
NEUTRAL = re.compile(
    r"two interacting systems|compares the two|Two things are worth|Three more points"
    r"|two cores|two ways",
)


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

    fact_list = facts(ROOT / "results")
    for line in outside.splitlines():
        # Digits: bare numbers in code spans count, paths and commands do not.
        for span in re.findall(r"`([^`]*)`", line):
            if re.search(r"\d", span) and not CODE_WITH_DIGITS.fullmatch(span):
                errors.append(f"number in a code span outside a block: `{span}`")
        plain = re.sub(r"`[^`]*`|\]\([^)]*\)|<[^>]*>|https?://\S+", " ", line)
        if re.search(r"\d", ALLOWED_DIGITS.sub(" ", plain)):
            errors.append(f"number outside a generated block: {line.strip()[:90]}")
        # Number words: each must be a checked fact or a listed neutral phrase.
        rest = plain
        for regex, check in fact_list:
            for m in re.finditer(regex, plain):
                try:
                    ok = check(m)
                except KeyError:
                    continue  # the word in the group is not a number word
                if not ok:
                    errors.append(f"README states '{m[0]}', the code or results say otherwise")
                rest = rest.replace(m[0], " ")
        rest = NEUTRAL.sub(" ", rest)
        for m in NUMBER_WORD.finditer(rest):
            errors.append(f"unchecked number word '{m[0]}' in: {line.strip()[:80]}")

    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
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
