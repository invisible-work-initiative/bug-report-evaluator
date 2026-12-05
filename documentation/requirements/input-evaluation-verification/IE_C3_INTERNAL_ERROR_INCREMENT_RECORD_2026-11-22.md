> **Draft historical record.** Preserved from the delivered IE source. Dates, approval notes and execution counts below describe that increment, not current subsystem acceptance. See [current verification summary](../input-evaluation-verification.md).

# C3 internal-error increment — provenance record

Prepared 2026-11-22 (America/New_York). Historical implementation/approval trace, not new authority, requirements/interface approval or full verification.

## Starting baseline and delivered scope

Accepted parent baseline: a305bf4c0e55f727426089424ea87f157fb7a50e, tree a741eba90b27a4ae7a880ba6627dd29643d78298, accepted by Julian under APR-BASE-2026-11-22-01 / D-OWNER-02. Its earlier catalog/limited C3 implementation trace remains in IE_C3_LOCAL_INCREMENT_RECORD_2026-11-22.md. This new record supplements it without rewriting history. The future commit SHA is unknown until authorized Git execution and is not invented here.

WO-010 authored the approved IE3-T03 test and F-06 internal-fault oracle. WO-011 added a guard only around the actual c3.assess call. Ordinary exceptions produce one C3 unevaluated/null/internal_error finding and matching diagnostic, with whole-report source_reference and no invented quotation or missing-content rating. Other six findings/diagnostics remain unchanged. The guard does not catch BaseException or unrelated catalog/result construction; supported normal C3 grammar is unchanged. Exception type name is reported without raw message. Same-instance recovery/process-control/guard-locality supporting checks are included.

## Actual decisions and test oracle

Julian is the active IE human owner under D-OWNER-02; no Lurui or second-human signature is asserted. On 2026-11-22 Julian instructed “以后1代表批准”: reply 1 approves a concrete pending scope.

- APR-WO010-2026-11-22-01: reply 1 plus explicit numeric-approval clarification approved IE3-T03-only design instantiation, immutable F-06/oracle, real local RuntimeError injection, independent affected sets, reasoned Claude technical review and test-only RED.
- APR-WO011-2026-11-22-01: reply 1 to the concrete GREEN scope approved narrow ordinary-exception containment, new supporting tests, unchanged original primary test/inputs and actual targeted/full regression before independent review.

F-06's title/body equal the prior approved explicit_body control. Baseline C3 is P; B={C1,C2,C4,C5,C6,C7} are already unavailable. Fault delta={C3}; expected total A/summary={C1,C2,C3,C4,C5,C6,C7}. C3 becomes internal_error, never ordinary missing-information M/U. This does not show six healthy concluded criteria surviving a fault. No overall processing_status assertion is added to core IE3-T03. Existing partial assembly/diagnostic details are provisional implementation policy, not final interface approval.

The oracle's internal pending/red_authorized=false fields remain historical proposal metadata to preserve the test's pinned SHA. Actual external scoped approval above governs this case; no global v5 or new task approval follows. F-06 is synthetic and its initial label/example URL assert no historical/fetched provenance. Fault injection is test-only; actual production causes of exceptions were not exercised.

## Independent review and execution evidence

WO-010 real control passed, then injected RuntimeError escaped; no fault result existed and fault-result assertions were not reached. GPT independently reviewed that genuine runtime gap before GREEN.

WO-011 on 2026-11-22: support RED 7 cases, 4 failures and 3 already passing; final targeted 7 passed (IE3-T03 + 6 support cases); full suite 371 total / 368 passed / 3 original IF-11 skips / no failures/errors. All previous 364 test IDs retained. Primary test unchanged; fault-result assertions now execute and pass. This record/any subsequent commit did not run new tests and must not claim post-commit execution.

GPT review ai-workspace/reports/WO-011_INDEPENDENT_REVIEW_2026-11-22.md recommends accept the bounded increment, no blocking finding. It reconciled 13 raw command records/JUnit, exact diffs and four saved output pairs, and inspected the recorded script's zero-difference comparison for 26 prior normal inputs, without rerunning product/tests. Raw logs/coordination are preserved locally but intentionally excluded from this snapshot. Exact local evidence identities:

- `ai-workspace/reports/logs/WO-011/commands.jsonl`: SHA-256 `b3e075d115b8c000a3868d2055cfdb6640609b33e77126c38e09dc046275c308`.

- `ai-workspace/reports/logs/WO-011/targeted-results.xml`: SHA-256 `a96be155fee923de8c33713bc00c2df8bce2312bdfc73f64c5eea898a7ec1c46`.

- `ai-workspace/reports/logs/WO-011/regression-results.xml`: SHA-256 `2a323eea798b0888bbe65fc090b8bd5affd9b06257b194682a6eae305df198e3`.

- `ai-workspace/reports/logs/WO-011/f06-control-and-fault-actual.json`: SHA-256 `389427219371a628f47aaa3250714118ff3fbd4885fb2af4faba7df7c127a854`.


## Fixed payload and remaining limits

- `src/input_evaluation/evaluator.py`: SHA-256 `c3caefc42f7c426c0fff2f8d37ebede9c7f499b534fed586632c14571ec74691`.
- `tests/test_ie3_t03.py`: SHA-256 `954c3d3eebc68b3d460e27892fa20951f05968b3728445d0347ea208a04bc27f`.
- `tests/test_c3_internal_error_containment.py`: SHA-256 `02b69410b30d0b74977bde65ca201dac6a8c90330afef8fe1878d98d73a95879`.
- `tests/fixtures/F-06_C3_INTERNAL_ERROR_CONTROL.json`: SHA-256 `5cd5d59c27700196045b4b7cad02ad0d1a1b3d931f1f569b2e211fb5baa29864`.
- `tests/fixtures/IE3-T03_F06_Oracle.json`: SHA-256 `d1bc1973356d73db81acbb66fffc3778096046f38fdce6ea15069a457e7ffb20`.

No complete IE3/IE2/product verification, general C3 language accuracy, other six criterion semantics, N/A, claim extraction, default Integration switch, package validation, publication or new-baseline acceptance is created by this record. Prior source/criteria/interface/v5 and earlier approvals are unchanged. Further execution requires its concrete scoped human decision.
