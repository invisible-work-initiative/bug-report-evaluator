"""Pinned quality-criteria catalog for Input Evaluation (E4).

The catalog is read from a packaged byte copy of the pinned E4 document (`data/quality-criteria.md`). It is accepted
only if its Git blob identity equals the pinned blob, so the version label is bound to verified bytes rather than
trusted on its own. Only the "Final Criteria Decisions" table defines criteria: Keep/Revise rows are active, Remove rows
are excluded, and the earlier candidate tables are ignored. Changing the criteria revision means reviewing and updating
the pin below together with the packaged resource.
"""
import hashlib
import re
from dataclasses import dataclass
from importlib import resources
from typing import Optional

PINNED_COMMIT = "b1820e55e2f5e3a03a8888fad1a4805b3356832b"
PINNED_PATH = "documentation/bug-report-quality-criteria.md"
PINNED_BLOB = "9872656b09211a66aa18a1bdfb227ff1bed71673"
CRITERIA_VERSION = f"git:{PINNED_COMMIT}:{PINNED_PATH}"
RESOURCE = ("input_evaluation", "data/quality-criteria.md")

_FINAL_HEADING = re.compile(r"^##\s+Final Criteria Decisions\s*$", re.M)
_NEXT_HEADING = re.compile(r"^#{1,2}\s", re.M)
_ID = re.compile(r"^C[1-9][0-9]*$")
_DECISIONS = {"keep": "Keep", "revise": "Revise", "remove": "Remove"}


class CriteriaCatalogError(Exception):
    """The criteria resource is missing, fails its integrity check, or has no valid Final Criteria Decisions table."""


@dataclass(frozen=True)
class Criterion:
    id: str
    decision: str  # "Keep" or "Revise"
    definition: str


@dataclass(frozen=True)
class CriteriaCatalog:
    version: str
    blob: str
    criteria: tuple[Criterion, ...]

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in self.criteria)


def git_blob_sha1(data: bytes) -> str:
    """Git object id of `data` as a blob: sha1(b"blob <length>\\0" + data)."""
    return hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest()


def read_packaged_resource() -> bytes:
    package, name = RESOURCE
    return resources.files(package).joinpath(name).read_bytes()


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_final_decisions(text: str) -> tuple[Criterion, ...]:
    """Active criteria (Keep/Revise) from the Final Criteria Decisions table, in table order."""
    headings = list(_FINAL_HEADING.finditer(text))
    if len(headings) != 1:
        raise CriteriaCatalogError(f"expected exactly one 'Final Criteria Decisions' section, found {len(headings)}")
    body = text[headings[0].end():]
    following = _NEXT_HEADING.search(body)
    if following:
        body = body[:following.start()]
    rows = [line for line in body.splitlines() if line.strip().startswith("|")]
    if len(rows) < 2:
        raise CriteriaCatalogError("Final Criteria Decisions table is missing")
    header = [c.lower() for c in _cells(rows[0])]
    if len(header) < 3 or header[0] != "criterion" or "keep" not in header[1] or "remove" not in header[1] \
            or not all(set(c) <= set("-: ") and c for c in _cells(rows[1])):
        raise CriteriaCatalogError("Final Criteria Decisions table has an unexpected header")
    width = len(header)
    seen, active = set(), []
    for line in rows[2:]:
        cells = _cells(line)
        if len(cells) != width:
            raise CriteriaCatalogError(f"malformed Final Criteria Decisions row: {line.strip()!r}")
        cid, decision, definition = cells[0], _DECISIONS.get(cells[1].lower()), cells[2]
        if not _ID.match(cid) or decision is None or not definition:
            raise CriteriaCatalogError(f"malformed Final Criteria Decisions row: {line.strip()!r}")
        if cid in seen:
            raise CriteriaCatalogError(f"duplicate criterion id {cid}")
        seen.add(cid)
        if decision != "Remove":
            active.append(Criterion(cid, decision, definition))
    if not active:
        raise CriteriaCatalogError("Final Criteria Decisions table has no active (Keep/Revise) criteria")
    return tuple(active)


def load_catalog(data: Optional[bytes] = None, *, expected_blob: str = PINNED_BLOB,
                 version: str = CRITERIA_VERSION) -> CriteriaCatalog:
    """Verify and parse the criteria resource (the packaged pinned copy by default)."""
    if data is None:
        try:
            data = read_packaged_resource()
        except (OSError, ModuleNotFoundError) as e:
            raise CriteriaCatalogError(f"criteria resource could not be read: {type(e).__name__}: {e}") from None
    blob = git_blob_sha1(data)
    if blob != expected_blob:
        raise CriteriaCatalogError(f"criteria resource blob {blob} does not match pinned blob {expected_blob}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise CriteriaCatalogError(f"criteria resource is not UTF-8: {e}") from None
    return CriteriaCatalog(version=version, blob=blob, criteria=parse_final_decisions(text))
