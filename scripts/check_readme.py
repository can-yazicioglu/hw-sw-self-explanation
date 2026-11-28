"""Fail if any generated block of the README differs from the result files,
if a number appears outside the generated blocks without being listed, or if
the README uses a word this repository avoids."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.render import BLOCKS, pattern  # noqa: E402

AVOIDED = ("novel", "state of the art", "state-of-the-art", "first", "breakthrough")
# Numbers that may appear in the hand-written text: reference numbers, years,
# version numbers, section and step references. Everything else belongs in a block.
ALLOWED_NUMBER_CONTEXT = re.compile(
    r"\[\d\]|20\d\d|v?\d+\.\d+(\.\d+)*|Python \d+(\.\d+)*|\bz3\b|Sec\. [IVX]+"
    r"|10\.\d{4,}/\S+|pp\. \d+-\d+"
    r"|\bstep \d\b|\bphases? \d|\bgate \d|N=\d|30-minute|11420/\d+|doi\.org/\S+"
    r"|Definition \d|Algorithm \d|Eq\. \d|Figure \d"
)


def main() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    errors = []
    outside = text
    for name, render in BLOCKS.items():
        match = pattern(name).search(text)
        if not match:
            errors.append(f"missing block {name}")
            continue
        if match.group(2) != render():
            errors.append(
                f"block '{name}' differs from the results. Run: python scripts/render.py --update"
            )
        outside = outside.replace(match.group(0), "")
    lowered = text.lower()
    for word in AVOIDED:
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            errors.append(f"README uses the avoided word '{word}'")
    for line in outside.splitlines():
        plain = re.sub(r"`[^`]*`|\]\([^)]*\)|<[^>]*>", " ", line)
        plain = ALLOWED_NUMBER_CONTEXT.sub(" ", plain)
        if re.search(r"\d", plain):
            errors.append(f"number outside a generated block: {line.strip()[:90]}")
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    for target in set(re.findall(r"`make (\w+)", text) + re.findall(r"^make (\w+)", text, re.M)):
        if not re.search(rf"^{target}:", makefile, re.M):
            errors.append(f"README names the make target '{target}', which does not exist")
    if ".venv/bin/python -m selfx" in text:
        errors.append("README runs the module directly. Use `make explain` (sets the path)")
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print(f"README: {len(BLOCKS)} generated blocks match the results, no stray numbers")


if __name__ == "__main__":
    main()
