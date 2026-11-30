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
        "Run `make verify` to see it.",
        "```\nmake setup && make verify\n```",
        "```sh\nmake setup bogus\n```",
        "Run `make check bogus` or `make -B check`.",
        "Then run make verify by hand.",
        "```x``` The result is minimal in 9 of 8 scenarios.",
        "``` 9 of 8\n``` 9 of 8",
        "- [5] A. Nobody, minimal in 9 of 8 scenarios, 2026.",
        "```\nminimal in 9 of 8 scenarios\n```",
        "```\nminimal in nine scenarios\n```",
        "It holds in \u00bd of the cases, that is \u2079 scenarios.",
        "## 5 Results",
        "See Table 2 and [9 of 8](README.md).",
        "The solver is z39 and the paper is [3]9.",
        "Run _make_ verify to see it.",
        "This is a _novel_ method.",
        "There are __seventeen__ scenarios.",
        "Tested with Pythonz33.13 only.",
        "Tested with Python[2]3.13 only.",
        "See (DATEz32026) for it.",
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
        ("a two-entry transmit FIFO", "a _four_-entry transmit FIFO"),
        ("In six scenarios they do not", "In __five__ scenarios they do not"),
        ("In six scenarios they do not", "In *five* scenarios they do not"),
        ("two readings, reported side by side", "three readings, reported side by side"),
        (
            "returns a path of length three for the horizon three",
            "returns a path of length four for the horizon four",
        ),
        ("The path of length three in the reading", "The path of length four in the reading"),
        ("The two wind park scenarios", "The three wind park scenarios"),
    ],
)
def test_wrong_number_words_are_rejected(old, new):
    assert old in README
    assert check(README.replace(old, new)) != []


def test_a_changed_block_is_rejected():
    assert "of 8 scenarios" in README
    assert check(README.replace("of 8 scenarios", "of 9 scenarios", 1)) != []


def test_a_number_under_another_heading_is_rejected():
    # Found in review: a heading with one "#" must not hide what follows it.
    assert "\n## Licence\n" in README
    tampered = README.replace(
        "\n## Licence\n", "\n# Summary\n\nMinimal in 9 of 8 scenarios.\n\n## Licence\n"
    )
    assert check(tampered) != []


def test_a_changed_reference_line_is_rejected():
    assert "pp. 85-91" in README
    assert check(README.replace("pp. 85-91", "pp. 85-99")) != []


def test_a_removed_or_repeated_reference_line_is_rejected():
    line = next(ln for ln in README.splitlines() if ln.startswith("- [4]"))
    assert check(README.replace(line + "\n", "", 1)) != []
    assert check(README.replace(line + "\n", line + "\n" + line + "\n", 1)) != []


def test_a_misspelt_scenario_after_make_is_rejected():
    assert "S=uart:flow_blocked" in README
    assert check(README.replace("S=uart:flow_blocked", "S=uart:flow_bloked", 1)) != []
    assert check(README.replace("S=uart:flow_blocked", "X=uart:flow_blocked", 1)) != []
    assert check(README.replace("S=uart:flow_blocked", "S=--list", 1)) == []
