"""The README check must reject wrong numbers. Each case below is a tampered
copy of the README. Several of them were found by the reviewers."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.check_readme import check

README = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")


def test_the_real_readme_passes():
    assert check(README) == []


@pytest.mark.parametrize(
    "addition",
    [
        "The result is minimal in 9 of the scenarios.",
        "The result is minimal in `9` of the scenarios.",
        "It holds in `7/8` of the cases.",
        "It holds in `99.5` percent of the cases.",
        "It holds in (`9 of 8` cases).",
        "It holds in 99.5 percent of the cases.",
        "We ran 2050 runs.",
        "There are seventeen scenarios.",
        "The device has twelve states.",
        "For bounds < 5 the hard assumptions conflict (k -> status).",
        "The result is minimal in <5 of 8 scenarios and never in >half.",
        "The bound is `k9` here.",
        "The bound is `bound:9` here.",
        "The explanation is `E.9`.",
        "The core is `{A.1, C.2, E.4}`.",
        "This needs Python 3.11 and nothing else.",
        "See pp. 85-99 of the paper.",
        "See `docs/NOPE7.md` for details.",
        "The greedy result is minimal in [3](9 of 8) scenarios.",
        "See [the table](9) for it.",
        "The result is minimal in `nine` of the scenarios.",
        "Run `python -m selfx uart:disabled` to see it.",
        "Run `make chek` to see it.",
        "```\nmake setup && make chek\n```",
        "```\nminimal in 9 of 8 scenarios\n```",
        "```\nminimal in nine scenarios\n```",
        "It holds in \u00bd of the cases, that is \u2079 scenarios.",
        "## 5 Results",
        "See Table 2 and [9 of 8](README.md).",
        "The solver is z39 and the paper is [3]9.",
        "This is a novel method.",
        "Run `make nothing` to see it.",
        "Run `.venv/bin/python -m selfx uart:disabled` to see it.",
    ],
)
def test_tampered_text_is_rejected(addition):
    assert check(README + "\n" + addition + "\n") != []


@pytest.mark.parametrize(
    "old,new",
    [
        ("compares the two on eight scenarios", "compares the two on nine scenarios"),
        ("a two-entry transmit FIFO", "a four-entry transmit FIFO"),
        ("In six scenarios they do not", "In five scenarios they do not"),
        ("up to seven steps", "up to nine steps"),
        ("the three outward states, the names", "the four outward states, the names"),
        ("lists eleven turbine states by name", "lists twelve turbine states by name"),
        ("In all six the driver", "In all five the driver"),
    ],
)
def test_wrong_number_words_are_rejected(old, new):
    assert old in README
    assert check(README.replace(old, new)) != []


def test_a_changed_block_is_rejected():
    assert "of 8 scenarios" in README
    assert check(README.replace("of 8 scenarios", "of 9 scenarios", 1)) != []
