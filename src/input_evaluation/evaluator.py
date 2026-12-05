"""Input Evaluation production entrypoint (implements integration.interfaces.InputEvaluator).

For a valid IEReportRecord it loads the integrity-checked pinned criteria catalog (WO-004) and returns one finding per
catalog criterion. C1 is assessed by the independent bounded local English rules in `c1.py` (WO-021), C2 by the
independent bounded local English rules in `c2.py` (WO-022), C3 by the
bounded local English rules in `c3.py` (WO-006) and C4 by the independent bounded local English rules in `c4.py`
(WO-017): P, M or U for the supported statement forms, and an explicit `unsupported_content` abstention otherwise.
C5, C6 and C7 are assessed by the independent bounded local English rules in `c5.py`, `c6.py` and `c7.py` (WO-023).
A catalog criterion without an assessor would still be explicitly *unevaluated* (dependency_unavailable). Claims are
identified by the independent bounded local English rules in `claims.py` (WO-024, extended by WO-028) after the criteria, without
reading their findings; the overall status is `completed` only if every criterion concluded, extraction completed
and no error diagnostic was produced, otherwise `partial`. It never reports a criteria version it did not load. If the catalog cannot be loaded or verified, the result is `failed`.
If the C3 assessment component itself raises an ordinary exception, only C3 is reported as unevaluated with reason
`internal_error` (WO-011); the guard covers that single call and never catches BaseException. The C4 assessment call
has its own separate guard of the same shape (WO-017), covering only `c4.assess(record)`, and so does the C1 call
(WO-021), covering only `c1.assess(record)`, and the C2 call (WO-022), covering only `c2.assess(record)`, and the C5,
C6 and C7 calls (WO-023), each covering only its own `cN.assess(record)`. The claim-extraction call (WO-024) has its
own guard of the same shape, covering only `claims.extract(record)`: an ordinary exception leaves every criterion
finding unchanged and reports extraction `not_performed` with no claims, `no_checkable_claims` null and an
`internal_error` diagnostic naming only the exception type.

WO-028: the assessors and claims.py read structured issue-template reports through the IE-owned, I/O-free
`report_structure.py`; this module's wiring is unchanged apart from the version label.

Not wired into integration.pipeline; the placeholder remains Integration's default until a later integration task.
"""
from datetime import datetime, timezone
from typing import Callable, Optional

from integration.models import (IEClaimExtraction, IEDiagnostic, IEEvidence, IEFinding, IEProvenance,
                                IEReportRecord, IEResult, IEUnevaluatedReason)
from pydantic import ValidationError

from . import c1, c2, c3, c4, c5, c6, c7, claims, criteria

# Distinct release label of this uncommitted increment (not a Git revision of the accepted baseline).
EVALUATOR_VERSION = ("input_evaluation.CriterionEvaluator/0.9.1.dev0 (REAL25 correction batch closeout: C7 relevant-clarity guard, "
                     "C5 product identity/attribution and bounded OS relevance; sentence-scoped "
                     "external material, inline version facts, evidence roles, C1/C7 coverage, E4 static-defect N/A; "
                     "WO-028 correction 3; WO-021 local English C1 rules for a limited "
                     "supported subset with C1 internal-error containment; WO-022 local English C2 rules for a limited "
                     "supported subset with C2 internal-error containment; local English C3 rules for a limited supported "
                     "subset, WO-007 boundary corrections, WO-008 positive outcome gate and WO-011 C3 internal-error "
                     "containment; WO-017 local English C4 rules for a limited supported subset with C4 internal-error "
                     "containment, WO-018/WO-019 C4 boundary corrections; WO-023 local English C5, C6 and C7 rules "
                     "for limited supported subsets with per-criterion internal-error containment; WO-024 local English "
                     "claim identification with claim internal-error containment; WO-028 source-preserving report "
                     "structure, structured-report C1-C7 adaptation, attributable claim forms and claim completeness "
                     "safety; no claim verification)")
SEMANTIC_UNAVAILABLE = "Semantic criterion evaluation is not implemented in this Input Evaluation release."


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class CriterionEvaluator:
    """Evaluates one IEReportRecord against the pinned quality criteria and returns an IEResult."""

    def __init__(self, read_resource: Optional[Callable[[], bytes]] = None):
        self._read_resource = read_resource or criteria.read_packaged_resource

    def evaluate(self, record: IEReportRecord) -> IEResult:
        try:
            catalog = criteria.load_catalog(self._read_resource())
        except (criteria.CriteriaCatalogError, OSError, ModuleNotFoundError) as e:
            return self._failed(record, f"The quality criteria could not be loaded: {e}")
        try:
            return self._evaluated_result(record, catalog)
        except ValidationError as e:  # e.g. a catalog criterion the provisional result schema cannot represent
            return self._failed(record, f"The loaded criteria cannot be represented in the result schema: "
                                        f"{e.error_count()} validation error(s).")

    def _evaluated_result(self, record: IEReportRecord, catalog: criteria.CriteriaCatalog) -> IEResult:
        findings, diagnostics = [], []
        for c in catalog.criteria:
            if c.id == "C1":
                finding, diagnostic = self._c1_finding(record, catalog)
                findings.append(finding)
                if diagnostic:
                    diagnostics.append(diagnostic)
                continue
            if c.id == "C2":
                finding, diagnostic = self._c2_finding(record, catalog)
                findings.append(finding)
                if diagnostic:
                    diagnostics.append(diagnostic)
                continue
            if c.id == "C3":
                finding, diagnostic = self._c3_finding(record, catalog)
                findings.append(finding)
                if diagnostic:
                    diagnostics.append(diagnostic)
                continue
            if c.id == "C4":
                finding, diagnostic = self._c4_finding(record, catalog)
                findings.append(finding)
                if diagnostic:
                    diagnostics.append(diagnostic)
                continue
            if c.id == "C5":
                finding, diagnostic = self._c5_finding(record, catalog)
                findings.append(finding)
                if diagnostic:
                    diagnostics.append(diagnostic)
                continue
            if c.id == "C6":
                finding, diagnostic = self._c6_finding(record, catalog)
                findings.append(finding)
                if diagnostic:
                    diagnostics.append(diagnostic)
                continue
            if c.id == "C7":
                finding, diagnostic = self._c7_finding(record, catalog)
                findings.append(finding)
                if diagnostic:
                    diagnostics.append(diagnostic)
                continue
            findings.append(IEFinding(
                criterion_id=c.id,
                criteria_version=catalog.version,
                evaluation_status="unevaluated",
                rating=None,
                explanation=(f"{c.id} was not evaluated: {SEMANTIC_UNAVAILABLE} "
                             "No conclusion is drawn about whether the report provides this information."),
                evidence=[IEEvidence(
                    basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole report was received, but its content was not assessed against {c.id}.")],
                unevaluated_reason=IEUnevaluatedReason(code="dependency_unavailable", message=SEMANTIC_UNAVAILABLE),
            ))
            diagnostics.append(IEDiagnostic(severity="error", code="dependency_unavailable", path=None,
                                            message=f"{c.id} unevaluated: {SEMANTIC_UNAVAILABLE}"))
        extraction, identified, no_claims, claim_diagnostic = self._claims(record)
        if claim_diagnostic:
            diagnostics.append(claim_diagnostic)
        if record.body_source == "current":
            diagnostics.append(IEDiagnostic(
                severity="warning", code="not_initial_submission", path="/body_source",
                message="The supplied report is the current issue body; later edits may be included."))
        unevaluated = [f.criterion_id for f in findings if f.evaluation_status == "unevaluated"]
        done = (not unevaluated and extraction.status == "completed"
                and not any(d.severity == "error" for d in diagnostics))
        return IEResult(
            schema_version="1.0",
            request_id=record.request_id,
            snapshot_id=record.snapshot_id,
            processing_status="completed" if done else "partial",
            criterion_findings=findings,
            unevaluated_criteria=unevaluated,
            claim_extraction=extraction,
            identified_claims=identified,
            no_checkable_claims=no_claims,
            diagnostics=diagnostics,
            provenance=IEProvenance(criteria_version=catalog.version, evaluator_version=EVALUATOR_VERSION,
                                    external_models=[], evaluated_at=_now()),
        )

    @staticmethod
    def _claims(record: IEReportRecord):
        """WO-024: (claim_extraction, identified_claims, no_checkable_claims, diagnostic or None)."""
        try:
            x = claims.extract(record)
        except Exception as e:  # WO-024: only the claim engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            reason = (f"Claim extraction failed with an internal error ({type(e).__name__}); no claims were identified "
                      "or ruled out.")
            return (IEClaimExtraction(status="not_performed", reason=reason), [], None,
                    IEDiagnostic(severity="error", code="internal_error", path=None,
                                 message=f"Claim extraction not performed: {reason}"))
        if x.status == "completed":
            return IEClaimExtraction(status="completed", reason=None), list(x.claims), not x.claims, None
        # partial: the exact supported claims are kept; no_checkable_claims is False when claims were found (IE draft
        # 4.2 "false if claims were found"), null otherwise because further claims cannot be ruled out.
        return (IEClaimExtraction(status="partial", reason=x.reason), list(x.claims), False if x.claims else None,
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"Claim extraction partial: {x.reason}"))

    @staticmethod
    def _c1_finding(record: IEReportRecord, catalog: criteria.CriteriaCatalog):
        try:
            a = c1.assess(record)
        except Exception as e:  # WO-021: only the C1 engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            return CriterionEvaluator._c1_internal_error(catalog, type(e).__name__)
        if a.evaluation_status == "concluded":
            return IEFinding(criterion_id="C1", criteria_version=catalog.version, evaluation_status="concluded",
                             rating=a.rating, explanation=a.explanation, evidence=a.evidence,
                             unevaluated_reason=None), None
        return (IEFinding(criterion_id="C1", criteria_version=catalog.version, evaluation_status="unevaluated",
                          rating=None, explanation=a.explanation, evidence=a.evidence,
                          unevaluated_reason=IEUnevaluatedReason(code="unsupported_content", message=a.reason)),
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"C1 unevaluated: {a.reason}"))

    @staticmethod
    def _c1_internal_error(catalog: criteria.CriteriaCatalog, exception_type: str):
        """C1 finding and diagnostic when the local C1 assessment component raised an ordinary exception."""
        reason = (f"The local C1 assessment component failed with an internal error ({exception_type}), "
                  "so C1 could not be evaluated.")
        finding = IEFinding(
            criterion_id="C1", criteria_version=catalog.version, evaluation_status="unevaluated", rating=None,
            explanation=(f"C1 was not evaluated because its local assessment component failed internally "
                         f"({exception_type}). No conclusion is drawn about whether the report describes the bug."),
            evidence=[IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None,
                                 quote=None, explanation="The whole title and raw_body were received, but the C1 "
                                                         "assessment could not be completed because of an internal "
                                                         "error.")],
            unevaluated_reason=IEUnevaluatedReason(code="internal_error", message=reason))
        return finding, IEDiagnostic(severity="error", code="internal_error", path=None,
                                     message=f"C1 unevaluated: {reason}")

    @staticmethod
    def _c2_finding(record: IEReportRecord, catalog: criteria.CriteriaCatalog):
        try:
            a = c2.assess(record)
        except Exception as e:  # WO-022: only the C2 engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            return CriterionEvaluator._c2_internal_error(catalog, type(e).__name__)
        if a.evaluation_status == "concluded":
            return IEFinding(criterion_id="C2", criteria_version=catalog.version, evaluation_status="concluded",
                             rating=a.rating, explanation=a.explanation, evidence=a.evidence,
                             unevaluated_reason=None), None
        return (IEFinding(criterion_id="C2", criteria_version=catalog.version, evaluation_status="unevaluated",
                          rating=None, explanation=a.explanation, evidence=a.evidence,
                          unevaluated_reason=IEUnevaluatedReason(code="unsupported_content", message=a.reason)),
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"C2 unevaluated: {a.reason}"))

    @staticmethod
    def _c2_internal_error(catalog: criteria.CriteriaCatalog, exception_type: str):
        """C2 finding and diagnostic when the local C2 assessment component raised an ordinary exception."""
        reason = (f"The local C2 assessment component failed with an internal error ({exception_type}), "
                  "so C2 could not be evaluated.")
        finding = IEFinding(
            criterion_id="C2", criteria_version=catalog.version, evaluation_status="unevaluated", rating=None,
            explanation=(f"C2 was not evaluated because its local assessment component failed internally "
                         f"({exception_type}). No conclusion is drawn about whether the report supplies reproduction "
                         "steps."),
            evidence=[IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None,
                                 quote=None, explanation="The whole title and raw_body were received, but the C2 "
                                                         "assessment could not be completed because of an internal "
                                                         "error.")],
            unevaluated_reason=IEUnevaluatedReason(code="internal_error", message=reason))
        return finding, IEDiagnostic(severity="error", code="internal_error", path=None,
                                     message=f"C2 unevaluated: {reason}")

    @staticmethod
    def _c3_finding(record: IEReportRecord, catalog: criteria.CriteriaCatalog):
        try:
            a = c3.assess(record)
        except Exception as e:  # WO-011: only the C3 engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            return CriterionEvaluator._c3_internal_error(catalog, type(e).__name__)
        if a.evaluation_status == "concluded":
            return IEFinding(criterion_id="C3", criteria_version=catalog.version, evaluation_status="concluded",
                             rating=a.rating, explanation=a.explanation, evidence=a.evidence,
                             unevaluated_reason=None), None
        return (IEFinding(criterion_id="C3", criteria_version=catalog.version, evaluation_status="unevaluated",
                          rating=None, explanation=a.explanation, evidence=a.evidence,
                          unevaluated_reason=IEUnevaluatedReason(code="unsupported_content", message=a.reason)),
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"C3 unevaluated: {a.reason}"))

    @staticmethod
    def _c3_internal_error(catalog: criteria.CriteriaCatalog, exception_type: str):
        """C3 finding and diagnostic when the local C3 assessment component raised an ordinary exception."""
        reason = (f"The local C3 assessment component failed with an internal error ({exception_type}), "
                  "so C3 could not be evaluated.")
        finding = IEFinding(
            criterion_id="C3", criteria_version=catalog.version, evaluation_status="unevaluated", rating=None,
            explanation=(f"C3 was not evaluated because its local assessment component failed internally "
                         f"({exception_type}). No conclusion is drawn about whether the report states an expected "
                         "outcome."),
            evidence=[IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None,
                                 quote=None, explanation="The whole title and raw_body were received, but the C3 "
                                                         "assessment could not be completed because of an internal "
                                                         "error.")],
            unevaluated_reason=IEUnevaluatedReason(code="internal_error", message=reason))
        return finding, IEDiagnostic(severity="error", code="internal_error", path=None,
                                     message=f"C3 unevaluated: {reason}")

    @staticmethod
    def _c4_finding(record: IEReportRecord, catalog: criteria.CriteriaCatalog):
        try:
            a = c4.assess(record)
        except Exception as e:  # WO-017: only the C4 engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            return CriterionEvaluator._c4_internal_error(catalog, type(e).__name__)
        if a.evaluation_status == "concluded":
            return IEFinding(criterion_id="C4", criteria_version=catalog.version, evaluation_status="concluded",
                             rating=a.rating, explanation=a.explanation, evidence=a.evidence,
                             unevaluated_reason=None), None
        return (IEFinding(criterion_id="C4", criteria_version=catalog.version, evaluation_status="unevaluated",
                          rating=None, explanation=a.explanation, evidence=a.evidence,
                          unevaluated_reason=IEUnevaluatedReason(code="unsupported_content", message=a.reason)),
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"C4 unevaluated: {a.reason}"))

    @staticmethod
    def _c4_internal_error(catalog: criteria.CriteriaCatalog, exception_type: str):
        """C4 finding and diagnostic when the local C4 assessment component raised an ordinary exception."""
        reason = (f"The local C4 assessment component failed with an internal error ({exception_type}), "
                  "so C4 could not be evaluated.")
        finding = IEFinding(
            criterion_id="C4", criteria_version=catalog.version, evaluation_status="unevaluated", rating=None,
            explanation=(f"C4 was not evaluated because its local assessment component failed internally "
                         f"({exception_type}). No conclusion is drawn about whether the report states the observed "
                         "behavior."),
            evidence=[IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None,
                                 quote=None, explanation="The whole title and raw_body were received, but the C4 "
                                                         "assessment could not be completed because of an internal "
                                                         "error.")],
            unevaluated_reason=IEUnevaluatedReason(code="internal_error", message=reason))
        return finding, IEDiagnostic(severity="error", code="internal_error", path=None,
                                     message=f"C4 unevaluated: {reason}")

    @staticmethod
    def _c5_finding(record: IEReportRecord, catalog: criteria.CriteriaCatalog):
        """WO-023: C5 finding from the independent local C5 assessor, with its own narrow internal-error guard."""
        try:
            a = c5.assess(record)
        except Exception as e:  # WO-023: only the C5 engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            reason = (f"The local C5 assessment component failed with an internal error ({type(e).__name__}), "
                      "so C5 could not be evaluated.")
            return (IEFinding(
                criterion_id="C5", criteria_version=catalog.version, evaluation_status="unevaluated", rating=None,
                explanation=(f"C5 was not evaluated because its local assessment component failed internally "
                             f"({type(e).__name__}). No conclusion is drawn about whether the report identifies its "
                             "version and environment."),
                evidence=[IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None,
                                     quote=None, explanation="The whole title and raw_body were received, but the C5 "
                                                             "assessment could not be completed because of an internal "
                                                             "error.")],
                unevaluated_reason=IEUnevaluatedReason(code="internal_error", message=reason)),
                IEDiagnostic(severity="error", code="internal_error", path=None, message=f"C5 unevaluated: {reason}"))
        if a.evaluation_status == "concluded":
            return IEFinding(criterion_id="C5", criteria_version=catalog.version, evaluation_status="concluded",
                             rating=a.rating, explanation=a.explanation, evidence=a.evidence,
                             unevaluated_reason=None), None
        return (IEFinding(criterion_id="C5", criteria_version=catalog.version, evaluation_status="unevaluated",
                          rating=None, explanation=a.explanation, evidence=a.evidence,
                          unevaluated_reason=IEUnevaluatedReason(code="unsupported_content", message=a.reason)),
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"C5 unevaluated: {a.reason}"))

    @staticmethod
    def _c6_finding(record: IEReportRecord, catalog: criteria.CriteriaCatalog):
        """WO-023: C6 finding from the independent local C6 assessor, with its own narrow internal-error guard."""
        try:
            a = c6.assess(record)
        except Exception as e:  # WO-023: only the C6 engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            reason = (f"The local C6 assessment component failed with an internal error ({type(e).__name__}), "
                      "so C6 could not be evaluated.")
            return (IEFinding(
                criterion_id="C6", criteria_version=catalog.version, evaluation_status="unevaluated", rating=None,
                explanation=(f"C6 was not evaluated because its local assessment component failed internally "
                             f"({type(e).__name__}). No conclusion is drawn about whether the report supplies supporting "
                             "evidence."),
                evidence=[IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None,
                                     quote=None, explanation="The whole title and raw_body were received, but the C6 "
                                                             "assessment could not be completed because of an internal "
                                                             "error.")],
                unevaluated_reason=IEUnevaluatedReason(code="internal_error", message=reason)),
                IEDiagnostic(severity="error", code="internal_error", path=None, message=f"C6 unevaluated: {reason}"))
        if a.evaluation_status == "concluded":
            return IEFinding(criterion_id="C6", criteria_version=catalog.version, evaluation_status="concluded",
                             rating=a.rating, explanation=a.explanation, evidence=a.evidence,
                             unevaluated_reason=None), None
        return (IEFinding(criterion_id="C6", criteria_version=catalog.version, evaluation_status="unevaluated",
                          rating=None, explanation=a.explanation, evidence=a.evidence,
                          unevaluated_reason=IEUnevaluatedReason(code="unsupported_content", message=a.reason)),
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"C6 unevaluated: {a.reason}"))

    @staticmethod
    def _c7_finding(record: IEReportRecord, catalog: criteria.CriteriaCatalog):
        """WO-023: C7 finding from the independent local C7 assessor, with its own narrow internal-error guard."""
        try:
            a = c7.assess(record)
        except Exception as e:  # WO-023: only the C7 engine call; BaseException (SystemExit, KeyboardInterrupt) propagates
            reason = (f"The local C7 assessment component failed with an internal error ({type(e).__name__}), "
                      "so C7 could not be evaluated.")
            return (IEFinding(
                criterion_id="C7", criteria_version=catalog.version, evaluation_status="unevaluated", rating=None,
                explanation=(f"C7 was not evaluated because its local assessment component failed internally "
                             f"({type(e).__name__}). No conclusion is drawn about whether the report is clear and "
                             "specific."),
                evidence=[IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None,
                                     quote=None, explanation="The whole title and raw_body were received, but the C7 "
                                                             "assessment could not be completed because of an internal "
                                                             "error.")],
                unevaluated_reason=IEUnevaluatedReason(code="internal_error", message=reason)),
                IEDiagnostic(severity="error", code="internal_error", path=None, message=f"C7 unevaluated: {reason}"))
        if a.evaluation_status == "concluded":
            return IEFinding(criterion_id="C7", criteria_version=catalog.version, evaluation_status="concluded",
                             rating=a.rating, explanation=a.explanation, evidence=a.evidence,
                             unevaluated_reason=None), None
        return (IEFinding(criterion_id="C7", criteria_version=catalog.version, evaluation_status="unevaluated",
                          rating=None, explanation=a.explanation, evidence=a.evidence,
                          unevaluated_reason=IEUnevaluatedReason(code="unsupported_content", message=a.reason)),
                IEDiagnostic(severity="error", code="unsupported_content", path=None,
                             message=f"C7 unevaluated: {a.reason}"))

    @staticmethod
    def _failed(record: IEReportRecord, why: str) -> IEResult:
        return IEResult(
            schema_version="1.0",
            request_id=record.request_id,
            snapshot_id=record.snapshot_id,
            processing_status="failed",
            criterion_findings=[],
            unevaluated_criteria=[],
            claim_extraction=IEClaimExtraction(status="not_performed",
                                               reason="No evaluation was performed because the criteria were not loaded."),
            identified_claims=[],
            no_checkable_claims=None,
            diagnostics=[IEDiagnostic(severity="error", code="internal_error", path=None, message=why)],
            provenance=IEProvenance(criteria_version=None, evaluator_version=EVALUATOR_VERSION,
                                    external_models=[], evaluated_at=_now()),
        )
