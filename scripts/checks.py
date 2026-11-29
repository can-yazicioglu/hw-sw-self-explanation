"""Document checks used by the gates. Each subcommand exits non-zero on failure."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKS = ("**read in full**", "**read in part**", "**not read**")


def fail(msg: str) -> None:
    print(msg)
    sys.exit(1)


def docs0() -> None:
    for name in ("SOURCES.md", "PLAN.md", "PAPER_NOTES.md", "DECISIONS.md"):
        if not (ROOT / "docs" / name).is_file():
            fail(f"missing docs/{name}")
    text = (ROOT / "docs" / "SOURCES.md").read_text(encoding="utf-8")
    # Every third-level entry (one source) must carry exactly one of the marks.
    entries = re.split(r"^### ", text, flags=re.M)[1:]
    if len(entries) < 4:
        fail("SOURCES.md: expected at least four source entries")
    for entry in entries:
        title = entry.splitlines()[0]
        if not any(mark in entry for mark in MARKS):
            fail(f"SOURCES.md: no mark for source '{title}'")
    plan = (ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")
    if "## Deviations" not in plan:
        fail("PLAN.md: no deviations section")
    notes = (ROOT / "docs" / "PAPER_NOTES.md").read_text(encoding="utf-8")
    if notes.count("Points we are unsure about") < 2:
        fail("PAPER_NOTES.md: each paper needs a list of unsure points")
    print("phase 0 documents ok")


def prose_files() -> list[Path]:
    files = sorted((ROOT / "docs").glob("*.md"))
    for name in ("README.md", "PROGRESS.md", "REPORT.md", "CHANGELOG.md"):
        if (ROOT / name).is_file():
            files.append(ROOT / name)
    return files


def style_problems(text: str) -> list[str]:
    """Prose rules of this repository: no em dash and no semicolon. Fenced code
    blocks, inline code and link targets are not scanned."""
    bad = []
    in_code = False
    for no, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        plain = re.sub(r"`[^`]*`", "", line)  # inline code is exempt
        plain = re.sub(r"\]\([^)\s]*\)", "]", plain)  # link targets are exempt
        if "\u2014" in plain or ";" in plain:
            bad.append(f"line {no}: {line.strip()[:80]}")
    return bad


def style() -> None:
    bad = []
    for path in prose_files():
        found = style_problems(path.read_text(encoding="utf-8"))
        bad += [f"{path.relative_to(ROOT)}, {item}" for item in found]
    if bad:
        fail("prose style violations:\n" + "\n".join(bad))
    print("prose style ok")


def papers() -> None:
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    if "papers/" not in ignore:
        fail(".gitignore does not exclude papers/")
    tracked = subprocess.run(
        ["git", "ls-files", "papers"], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout.strip()
    if tracked:
        fail(f"files under papers/ are tracked: {tracked}")
    history = subprocess.run(
        ["git", "log", "--all", "--name-only", "--format="],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    hits = [
        p for p in history.splitlines() if p.startswith("papers/") or p.lower().endswith(".pdf")
    ]
    if hits:
        fail(f"history contains paper files: {sorted(set(hits))}")
    print("papers folder ok")


def claim_problems(text: str) -> list[str]:
    """Problems of the claims table. In the evidence column every code span
    must be a file of this repository, or a test in the form file::test."""
    rows = [ln for ln in text.splitlines() if re.match(r"\s*\|\s*C\d+\s*\|", ln)]
    problems = [] if len(rows) >= 10 else ["fewer than ten claim rows"]
    for row in rows:
        number = row.split("|")[1].strip()
        evidence = row.rstrip().rstrip("|").rpartition("|")[2]
        refs = re.findall(r"`([^`]+)`", evidence)
        if not refs:
            problems.append(f"{number}: the evidence names no file")
        for ref in refs:
            target, sep, test = ref.partition("::")
            inside = not target.startswith("/") and ".." not in target.split("/")
            if not inside or not (ROOT / target).is_file():
                problems.append(f"{number}: {target} is not a file of this repository")
            elif sep and not test:
                problems.append(f"{number}: empty test name after {target}")
            elif test and (
                not test.startswith("test_")
                or f"\ndef {test}(" not in (ROOT / target).read_text(encoding="utf-8")
            ):
                problems.append(f"{number}: no test {test} in {target}")
    return problems


def claims() -> None:
    path = ROOT / "docs" / "CLAIMS.md"
    if not path.is_file():
        fail("missing docs/CLAIMS.md")
    text = path.read_text(encoding="utf-8")
    problems = claim_problems(text)
    if problems:
        fail("CLAIMS.md:\n" + "\n".join(problems))
    rows = sum(bool(re.match(r"\s*\|\s*C\d+\s*\|", ln)) for ln in text.splitlines())
    print(f"claims ok ({rows} rows)")


def spelling() -> None:
    """Run codespell over the documents and the code."""
    cmd = [
        sys.executable, "-m", "codespell_lib",
        "--skip", "*.json,*.jsonl,*.svg,*.lock,.venv,.git",
        "-L", "ans,te,nd",
        "README.md", "REPORT.md", "PROGRESS.md", "CHANGELOG.md", "CITATION.cff",
        "docs", "src", "tests", "scripts",
    ]  # fmt: skip
    done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        fail("spelling:\n" + (done.stdout + done.stderr).strip()[-600:])
    print("spelling ok")


def review_problems(text: str) -> list[str]:
    """The review log needs at least two rounds in ascending order, and the
    round with the highest number must state 'Material findings: none'."""
    rounds = [int(n) for n in re.findall(r"^## Round (\d+)", text, flags=re.M)]
    if len(rounds) < 2:
        return ["fewer than two rounds"]
    if rounds != sorted(rounds):
        return ["the rounds are not in ascending order"]
    last = re.split(rf"^## Round {max(rounds)}\b.*$", text, flags=re.M)[1]
    last = re.split(r"^## ", last, flags=re.M)[0]
    if "Material findings: none" not in last:
        return [f"round {max(rounds)} does not state 'Material findings: none'"]
    return []


def review() -> None:
    path = ROOT / "docs" / "REVIEW.md"
    if not path.is_file():
        fail("missing docs/REVIEW.md")
    text = path.read_text(encoding="utf-8")
    problems = review_problems(text)
    if problems:
        fail("REVIEW.md: " + problems[0])
    print(f"review log ok ({len(re.findall(r'^## Round', text, flags=re.M))} rounds)")


if __name__ == "__main__":
    commands = {
        "docs0": docs0,
        "style": style,
        "papers": papers,
        "claims": claims,
        "review": review,
        "spelling": spelling,
    }
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        fail(f"usage: checks.py {{{'|'.join(commands)}}}")
    commands[sys.argv[1]]()
