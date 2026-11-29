"""The document checks must be able to fail. Each case is a tampered text."""

from __future__ import annotations

from pathlib import Path

from scripts.checks import claim_problems, review_problems, style_problems

ROOT = Path(__file__).resolve().parent.parent
CLAIMS = (ROOT / "docs" / "CLAIMS.md").read_text(encoding="utf-8")


def test_the_real_claims_table_passes():
    assert claim_problems(CLAIMS) == []


def test_tampered_claims_are_rejected():
    for old, new in (
        ("`Makefile`", "`Makefile.nope`"),
        ("`requirements.lock`", "`requirements.nope`"),
        ("`results/headline.json`", "`results/nothing.json`"),
        ("tests/test_cli.py::test_show_flow_blocked", "tests/test_cli.py::test_show_nothing"),
        ("`src/selfx/mealy.py`", "`mealy`"),
        ("`src/selfx/mealy.py`", "`/etc/hostname`"),
        ("`src/selfx/mealy.py`", "`../outside.py`"),
        ("tests/test_cli.py::test_show_flow_blocked", "tests/test_cli.py::"),
    ):
        assert old in CLAIMS
        assert claim_problems(CLAIMS.replace(old, new)) != [], new
    assert claim_problems(CLAIMS + " | C99 | s | `no/such/file.py` |\n") != []
    assert claim_problems(CLAIMS + "|C99|s|`no/such/file.py`|\n") != []
    assert claim_problems(CLAIMS + "| C99 | s | `tests/test_uart.py::sym` |\n") != []
    no_evidence = "\n".join(f"| C{n} | statement | nothing named |" for n in range(12))
    assert len(claim_problems(no_evidence)) == 12
    assert claim_problems("| C1 | s | `Makefile` |") == ["fewer than ten claim rows"]


def test_style_rules():
    assert style_problems("Plain text. Nothing wrong, `a; b` in code and [x](y;z) in a link.") == []
    assert style_problems("```\na; b\n```") == []
    assert style_problems("One thing; another thing.") != []
    assert style_problems("One thing — another thing.") != []


def test_review_log_rules():
    clean = "## Round 1: a\n\nfindings\n\n## Round 2: b\n\nMaterial findings: none.\n"
    assert review_problems(clean) == []
    assert review_problems("## Round 1: a\n\nMaterial findings: none.\n") != []
    assert review_problems("## Round 2: b\n\nMaterial findings: none.\n\n## Round 1: a\n") != []
    # The statement must be in the round with the highest number.
    assert (
        review_problems("## Round 1: a\n\nMaterial findings: none.\n\n## Round 2: b\n\nx\n") != []
    )
    assert review_problems(clean + "\n## Round 3: c\n\nOne material finding.\n") != []
