> **Draft historical record.** Preserved from the delivered IE source. Dates, approval notes and execution counts below describe that increment, not current subsystem acceptance. See [current verification summary](../input-evaluation-verification.md).

# IE1-T01 — F-01 fixture and independent oracle review

Status: **Proposed; pending Julian and Lurui approval.** No evaluator tests run, no RED authorization, no requirement verified.

## Fixture
- Source: Integration's original `02_Integration_to_Input_Evaluation_INPUT_SAMPLE(1).json`.
- Preserved byte-for-byte as `F-01_INTEGRATION_INPUT_SAMPLE.json`.
- File SHA-256: `ea900db9acb9758b28eafb74c0a1ab5f15edf7b7324de0867e9e5b72944eb6dd`.
- Report-text SHA-256 (UTF-8 title + LF + raw_body): `909176277b689fd255dd339260c02c3112bbff125da871e9818bb2837fae6462`.
- Request: `req-001`; snapshot: `snap-123-a`.
- Static review: input fields and nested field types inspected against `IEReportRecord` in [Integration prototype](https://github.com/invisible-work-initiative/bug-report-evaluator/blob/2f97711fb218aee4266a285ff7885d9687e7a873/src/integration/models.py); JSON parsed, and all six section labels, values and LF-based source line ranges checked against raw_body. No executable Pydantic model validation or evaluator run is claimed.
- `body_source=current` is accepted by the prototype model and proposed as a fallback in the draft interface with `not_initial_submission` warning. Joint acceptance of this assumption for this structural fixture is pending; no initial-submission authenticity is asserted. The warning itself is not an IE1-T01 assertion.

## Independent oracle
- Proposed E4: `git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md`.
- [Pinned source](https://github.com/invisible-work-initiative/bug-report-evaluator/blob/b1820e55e2f5e3a03a8888fad1a4805b3356832b/documentation/bug-report-quality-criteria.md).
- Criteria blob: `9872656b09211a66aa18a1bdfb227ff1bed71673` (identical to Julian's selected fork revision `26f55a9b3b9c918f43ae5c40a83a92df01520e97`).
- Expected IDs independently extracted from the Final Criteria Decisions: C1, C2, C3, C4, C5, C6, C7. The earlier Candidate Criteria table repeats these IDs and must not be counted again.
- Exactly one finding per expected ID, no missing, unknown or duplicate IDs; every finding's `criteria_version` equals the agreed pinned identifier.
- Compare against the pinned list, not the evaluator's reported criterion set or the synthetic output sample. The list is frozen for this fixture/revision, not a permanent seven-item implementation constraint.
- Rating correctness, claim extraction, and actual loaded-version fidelity (IE11) are outside this oracle. Do not require all ratings P or use synthetic output as actual evidence.
- Machine-readable expected values: `IE1-T01_F01_Oracle.json`.

## Human decisions (to be completed)
| Decision | Julian | Lurui |
|---|---|---|
| Accept E4 commit/path and version identifier | Pending | Pending |
| Accept unchanged F-01 and its SHA-256 | Pending | Pending |
| Accept current-body provisional structural-control assumption | Pending | Pending |
| Accept independent IE1-T01 oracle | Pending | Pending |

Shared code commit: Pending (distinct from E4). IE1-T01 design approval: Pending. Explicit RED authorization: No.
