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
    for name in ("README.md", "PROGRESS.md", "REPORT.md"):
        if (ROOT / name).is_file():
            files.append(ROOT / name)
    return files


def style() -> None:
    """Prose rules of this repository: no em dash, no semicolon outside code."""
    bad = []
    for path in prose_files():
        in_code = False
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            plain = re.sub(r"`[^`]*`", "", line)  # inline code is exempt
            plain = re.sub(r"\]\([^)]*\)", "]", plain)  # link targets are exempt
            if "—" in plain or ";" in plain:
                bad.append(f"{path.relative_to(ROOT)}:{no}: {line.strip()[:80]}")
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


def claims() -> None:
    path = ROOT / "docs" / "CLAIMS.md"
    if not path.is_file():
        fail("missing docs/CLAIMS.md")
    rows = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.startswith("| C")]
    if len(rows) < 10:
        fail("CLAIMS.md: fewer than ten claim rows")
    missing = []
    for row in rows:
        for ref in re.findall(r"`([^`]+)`", row):
            target, _, test = ref.partition("::")
            if "/" not in target or target.startswith("make"):
                continue
            if not (ROOT / target).exists():
                missing.append(f"{row.split('|')[1].strip()}: {target}")
            elif test and f"def {test}(" not in (ROOT / target).read_text(encoding="utf-8"):
                missing.append(f"{row.split('|')[1].strip()}: no test {test} in {target}")
    if missing:
        fail("CLAIMS.md points to missing files:\n" + "\n".join(missing))
    print(f"claims ok ({len(rows)} rows)")


def review() -> None:
    path = ROOT / "docs" / "REVIEW.md"
    if not path.is_file():
        fail("missing docs/REVIEW.md")
    text = path.read_text(encoding="utf-8")
    rounds = [int(n) for n in re.findall(r"^## Round (\d+)", text, flags=re.M)]
    if len(rounds) < 2:
        fail("REVIEW.md: fewer than two rounds")
    if rounds != sorted(rounds):
        fail("REVIEW.md: the rounds are not in ascending order")
    # The section of the round with the highest number, up to the next heading.
    last = re.split(rf"^## Round {max(rounds)}\b.*$", text, flags=re.M)[1]
    last = re.split(r"^## ", last, flags=re.M)[0]
    if "Material findings: none" not in last:
        fail(f"REVIEW.md: round {max(rounds)} does not state 'Material findings: none'")
    print(f"review log ok ({len(rounds)} rounds)")


if __name__ == "__main__":
    commands = {
        "docs0": docs0,
        "style": style,
        "papers": papers,
        "claims": claims,
        "review": review,
    }
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        fail(f"usage: checks.py {{{'|'.join(commands)}}}")
    commands[sys.argv[1]]()
