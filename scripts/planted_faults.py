"""Sanity checks that must fail.

Each planted fault is a deliberately wrong model, a removed assumption or a
wrong bound. The script passes only if every fault is caught. The faults are
caught by the check functions that the test suite uses, with one exception:
the fault at bound 4 of the wind park case is caught by an assertion in
`planted_engine.py` that repeats `tests/test_windpark.py::test_bounds`. A
pipeline whose checks cannot fail proves nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))


def expect_caught(label: str, check) -> bool:
    try:
        check()
    except AssertionError:
        print(f"caught: {label}")
        return True
    print(f"NOT CAUGHT: {label}")
    return False


def mealy() -> list[bool]:
    from tests import handworked as hw

    return [
        expect_caught(
            "toggle machine with a wrong transition",
            lambda: hw.check_toggle(hw.toggle(wrong_transition=True)),
        ),
    ]


def main() -> None:
    groups = {"mealy": mealy}
    try:
        from scripts import planted_engine  # added in phase 2

        groups.update(planted_engine.GROUPS)
    except ImportError:
        pass
    if len(sys.argv) != 2 or sys.argv[1] not in groups:
        print(f"usage: planted_faults.py {{{'|'.join(groups)}}}")
        sys.exit(2)
    results = groups[sys.argv[1]]()
    if not results or not all(results):
        sys.exit(1)
    print(f"all {len(results)} planted faults were caught")


if __name__ == "__main__":
    main()
