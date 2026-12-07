"""IE8-T01 / IE8-T03 - Input validation at the provisional IE-local boundary (WO-026).

Authorization: WO-026 revision 1, APR-WO026-2026-11-24-01 (Julian). Boundary (D-03, provisional, IE-local):
IEReportRecord.model_validate(raw dict) -> actual CriterionEvaluator().evaluate(record). A capturing delegate records
whether the actual evaluator was reached. Pre-evaluate rejection is observed as a structured pydantic ValidationError
(machine-detectable loc/type, human-readable text), not as an IEResult invalid_input; who catches/converts it for the
caller is NOT decided here (D-03), and no product wrapper, endpoint, schema or exception mapping is introduced.
GitHub-shaped records only (D-01 bounded): initial body positive control plus the scoped current-body fallback with the
not_initial_submission warning. IE8-T01 is a positive control and does not demonstrate invalid-input handling.
Inputs/expectations: hash-pinned tests/fixtures/WO026_VALIDATION_PRIVACY_PROVENANCE_v1.json (frozen before execution).
"""
import copy
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "WO026_VALIDATION_PRIVACY_PROVENANCE_v1.json"
FIXTURE_SHA256 = "f0adbfa3e3846722e639cf1c412c024a102fb93d3314ad06582f269ddc09f17c"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-026 fixture differs from its pinned SHA-256"
FX = json.loads(_fb)
POSITIVE = {c["case_id"]: c for c in FX["ie8_t01_positive"]}
REQUIRED = FX["ie8_t03_required_fields"]
WARNING = FX["not_initial_warning"]


class CapturingEvaluator:
    """Delegates to the actual evaluator and records each call (proves whether evaluation was reached)."""

    def __init__(self):
        self.inner, self.calls = CriterionEvaluator(), []

    def evaluate(self, record):
        self.calls.append(record.request_id)
        return self.inner.evaluate(record)


def validate_then_evaluate(raw, evaluator):
    """The provisional boundary sequence under test (D-03), exactly as an in-process caller would perform it."""
    record = IEReportRecord.model_validate(raw)
    return evaluator.evaluate(record)


@pytest.mark.parametrize("case_id", list(POSITIVE))
def test_IE8_T01_valid_github_record_is_accepted_and_evaluated(case_id):
    case = POSITIVE[case_id]
    raw = copy.deepcopy(case["record"])
    ev = CapturingEvaluator()
    result = json.loads(IEResult.model_validate(validate_then_evaluate(raw, ev)).model_dump_json())
    print(f"IE8-T01 [{case_id}] actual result: {json.dumps(result, ensure_ascii=False)}")
    v = []
    if raw != case["record"]:
        v.append("input dictionary was mutated")
    if ev.calls != [raw["request_id"]]:
        v.append(f"actual evaluator reached {ev.calls}, expected exactly once")
    if (result["request_id"], result["snapshot_id"]) != (raw["request_id"], raw["snapshot_id"]):
        v.append("result not correlated to the record")
    if result["processing_status"] in ("invalid_input", "failed"):
        v.append(f"valid record treated as {result['processing_status']}")
    if sorted(f["criterion_id"] for f in result["criterion_findings"]) != [f"C{i}" for i in range(1, 8)]:
        v.append("not one finding per criterion")
    warn = [d for d in result["diagnostics"] if d["code"] == WARNING["code"]]
    if case["expect_not_initial_warning"]:
        if len(warn) != 1 or (warn[0]["severity"], warn[0]["path"]) != (WARNING["severity"], WARNING["path"]) \
                or not warn[0]["message"].strip():
            v.append(f"current body needs exactly one {WARNING} diagnostic, got {warn}")
    elif warn:
        v.append(f"initial body must not carry {WARNING['code']}: {warn}")
    print(f"IE8-T01 [{case_id}] violations ({len(v)}): {v}")
    assert v == []


def test_IE8_T03_required_field_inventory_matches_model():
    """Drift guard: the frozen enumeration (read from models.py before execution) is exactly the model's required set."""
    model_required = [n for n, f in IEReportRecord.model_fields.items() if f.is_required()]
    print(f"model required fields: {model_required}; all fields: {list(IEReportRecord.model_fields)}")
    assert model_required == REQUIRED and list(IEReportRecord.model_fields) == REQUIRED


@pytest.mark.parametrize("field", REQUIRED)
def test_IE8_T03_one_missing_required_field_is_rejected_before_evaluation(field):
    base = POSITIVE[FX["ie8_t03_base_record"]]["record"]
    raw = copy.deepcopy(base)
    del raw[field]
    frozen_raw = copy.deepcopy(raw)
    ev = CapturingEvaluator()
    outcome = None
    with pytest.raises(ValidationError) as caught:
        outcome = validate_then_evaluate(raw, ev)
    errors = caught.value.errors()
    print(f"IE8-T03 [{field}] actual ValidationError: {json.dumps(errors, default=str)}")
    print(f"IE8-T03 [{field}] human-readable: {caught.value}")
    v = []
    if field in raw or set(raw) != set(base) - {field}:
        v.append("mutation did not remove exactly this one field")
    if raw != frozen_raw:
        v.append("malformed raw payload was altered by the boundary")
    exp = FX["ie8_t03_expected_error"]
    if len(errors) != exp["count"] or errors[0]["type"] != exp["type"] or tuple(errors[0]["loc"]) != (field,):
        v.append(f"error {[(e['type'], e['loc']) for e in errors]} != one {exp['type']} at ({field!r},)")
    if field not in str(caught.value) or "Field required" not in str(caught.value):
        v.append("reason text does not name the missing field")
    if ev.calls or outcome is not None:
        v.append(f"evaluator reached {ev.calls} / result produced {outcome!r}")
    print(f"IE8-T03 [{field}] violations ({len(v)}): {v}")
    assert v == []


@pytest.mark.parametrize("control", FX["ie8_t03_supporting_controls"], ids=lambda c: c["case_id"])
def test_IE8_T03_support_invalid_type_or_unknown_field_is_rejected(control):
    """Supporting controls (not required-omission nodes): wrong type, empty identifier, unknown top-level field."""
    raw = {**copy.deepcopy(POSITIVE[FX["ie8_t03_base_record"]]["record"]), **control["set"]}
    ev = CapturingEvaluator()
    with pytest.raises(ValidationError) as caught:
        validate_then_evaluate(raw, ev)
    errors = caught.value.errors()
    print(f"IE8-T03 support [{control['case_id']}] actual ValidationError: {json.dumps(errors, default=str)}")
    assert [(e["type"], list(e["loc"])) for e in errors] == [(control["type"], control["loc"])]
    assert ev.calls == []
