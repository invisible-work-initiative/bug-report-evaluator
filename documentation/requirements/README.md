# Requirements

Put system requirements in [system.md](system.md). Put subsystem requirements in `<subsystem>.md`, such as [integration.md](integration.md). Put verification beside its requirements as `<subsystem>-verification.md` or `system-verification.md`. The system ConOps can be `system-conops.md` here.

For a new requirement, use [integration.md](integration.md) as the template: give it an ID, state its parent system requirement, and say how it will be checked by test, analysis, inspection, or demonstration. Use `INT`, `IE`, `CI`, or `SS` for the respective subsystem's IDs.

## Input Evaluation

- [Subsystem requirements](input-evaluation.md) — review draft; no new baseline acceptance.
- [Implementation and verification](input-evaluation-verification.md) — current execution scope and known limits.
- [Pinned quality criteria](input-evaluation-quality-criteria.md) — byte-identical historical calibration snapshot; its original Git provenance is preserved in evaluator outputs.
- [P0 design candidate](input-evaluation-test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md) — historical design record; current verification is listed separately.

Detailed historical test-design and increment records live under `input-evaluation-test-design/` and
`input-evaluation-verification/`. They remain drafts and do not imply interface-owner approval.

## Claim Investigation

- [Subsystem requirements, verification and tests](claim-investigation.md) — from the `claim-investigation` branch.
- [CI interface agreement](../interfaces/claim-investigation-agreement.md) — the CI team's side of the Integration interface.
