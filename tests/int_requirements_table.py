"""Run the Integration requirements suite and print one row per requirement.

    python tests/int_requirements_table.py

The requirement text and parent come from documentation/requirements/integration.md.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "documentation" / "requirements" / "integration.md"
SUITE = Path(__file__).with_name("test_int_requirements.py")


def requirements():
    """{"INT-1": ("Receive bug reports", "R1"), ...} from the requirements document."""
    text = DOC.read_text(encoding="utf-8")
    found = re.findall(r"^## (INT-\d+) - (.+?)$.*?\*\*Parent\*\* - (\S+)", text, re.M | re.S)
    return {rid: (name, parent) for rid, name, parent in found}


class Results:
    def __init__(self):
        self.outcome = {}

    def pytest_runtest_logreport(self, report):
        m = re.search(r"test_INT_(\d+)_", report.nodeid)
        if m and (report.when == "call" or report.failed):
            key = f"INT-{m.group(1)}"
            if self.outcome.get(key) != "FAIL":
                self.outcome[key] = "PASS" if report.passed else "FAIL"


def main():
    results = Results()
    pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "-rN", str(SUITE)], plugins=[results])
    print("\n| Requirement | Parent | Result |\n|---|---|---|")
    for rid, (name, parent) in requirements().items():
        print(f"| {rid} {name} | {parent} | {results.outcome.get(rid, 'NO TEST')} |")
    return 0 if set(results.outcome.values()) == {"PASS"} else 1


if __name__ == "__main__":
    sys.exit(main())
