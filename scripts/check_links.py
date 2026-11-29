"""Check relative links and in-page anchors of the Markdown files (no network)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")


def anchors(text: str) -> set[str]:
    found = set()
    for line in text.splitlines():
        if line.startswith("#"):
            title = line.lstrip("#").strip().lower()
            title = re.sub(r"[^\w\- ]", "", title)
            found.add(title.replace(" ", "-"))
    return found


def main() -> None:
    errors = []
    files = [
        ROOT / "README.md",
        ROOT / "REPORT.md",
        ROOT / "PROGRESS.md",
        ROOT / "CHANGELOG.md",
        *sorted((ROOT / "docs").glob("*.md")),
    ]
    count = 0
    for path in files:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for target in LINK.findall(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            count += 1
            file_part, _, anchor = target.partition("#")
            dest = path if not file_part else (path.parent / file_part).resolve()
            if not dest.exists():
                errors.append(f"{path.relative_to(ROOT)}: missing target {target}")
            elif (
                anchor
                and dest.suffix == ".md"
                and anchor not in anchors(dest.read_text(encoding="utf-8"))
            ):
                errors.append(f"{path.relative_to(ROOT)}: missing anchor {target}")
        # Paths written as inline code must exist too.
        for ref in re.findall(r"`((?:src|tests|scripts|docs|results|figures)/[\w./\-]+)`", text):
            count += 1
            if not (ROOT / ref).exists():
                errors.append(f"{path.relative_to(ROOT)}: path in text does not exist: {ref}")
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print(f"{count} relative links and paths ok")


if __name__ == "__main__":
    main()
