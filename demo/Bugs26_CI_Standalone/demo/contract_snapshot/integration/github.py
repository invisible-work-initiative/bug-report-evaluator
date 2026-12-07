"""Snapshot of Integration's supported-repositories helper."""
from pathlib import Path

SUPPORTED_FILE = Path(__file__).with_name("supported_repos.txt")


def supported_repos() -> set[str]:
    lines = (line.strip().lower() for line in SUPPORTED_FILE.read_text(encoding="utf-8").splitlines())
    return {line for line in lines if line and not line.startswith("#")}
