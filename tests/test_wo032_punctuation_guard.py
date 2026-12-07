"""WO-032 (APR-WO032-2026-11-29-01): punctuation-only statements must not raise inside C2/C7 (WO-031 HH2/PL2/PL3
contained AttributeError). Synthetic minimal cases plus a matched positive control; no invented information."""
import pytest
from integration import intake
from input_evaluation import c2, c7


def _record(body, title="Export fails"):
    raw = intake.receive(body, "paste", None, title)
    return intake.to_record(raw, intake.structure(raw))


@pytest.mark.parametrize("punct", [".", "...", "........."])
@pytest.mark.parametrize("mod", [c2, c7])
def test_punctuation_only_statement_does_not_raise(mod, punct):
    body = f"### Problem Description\n\nThe export button does nothing.\n\n### Alternative Solutions\n\n{punct}\n"
    a = mod.assess(_record(body))
    assert a.rating != "P" or a.evidence  # never invents support from punctuation
    assert all(punct != (e.quote or "").strip() for e in a.evidence)


@pytest.mark.parametrize("mod", [c2, c7])
def test_positive_control_without_punctuation_still_assessed(mod):
    a = mod.assess(_record("### Problem Description\n\nThe export button does nothing.\n"))
    assert a.evaluation_status in ("concluded", "unevaluated")
