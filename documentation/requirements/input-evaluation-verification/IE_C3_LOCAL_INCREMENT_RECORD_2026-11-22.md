> **Draft historical record.** Preserved from the delivered IE source. Dates, approval notes and execution counts below describe that increment, not current subsystem acceptance. See [current verification summary](../input-evaluation-verification.md).

# IE pinned criteria core and bounded local C3 increment — provenance record

Prepared 2026-11-22 (America/New_York). This is a historical implementation/approval trace, not requirements, interface approval, a release claim or new execution authority.

## Contents and limits

This increment contains a verified packaged E4 catalog, one finding per criterion with explicit unavailability, limited local English C3 P/M/U rules, positive recognition of complete remain-open/close-negation/be-saved predicate forms, known-vague M and unknown/reference abstention. Other six criterion semantics, N/A, claim extraction, general language coverage, Integration default wiring and distribution validation remain incomplete. Tests cover a bounded set; no complete IE1/IE3/IE2/product verification is asserted.

Base code commit: a83b122259eefe1b318833410bdda819dde1994a; base tree: 47be733916dcefe221c82261d021a07bdb742b87. This is the accepted local IE baseline, accepted by Julian on 2026-11-21 under APR-BASE-2026-11-21-01. The new increment's actual commit SHA must be obtained from Git after an authorized commit; it is not invented here.

E4: git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md, blob 9872656b09211a66aa18a1bdfb227ff1bed71673. The packaged copy is byte-identical to that blob; the catalog parser uses Final Criteria Decisions. The authoritative repository criteria/requirements/contracts are unchanged.

## Actual human decisions and review process

Julian instructed “先不管lurui了，都先由我代负责” on 2026-11-21. D-OWNER-02 records that Julian temporarily carries both IE task/approval responsibilities. This is not Lurui's signature, a second independent human review, delegated Lurui consent or another subsystem's approval.

The current chat records Julian's actual approvals, not AI approvals:
- APR-WO003-2026-11-21-01: E4 full pin and independent IDs, unchanged F-01/oracle with test-only current-body assumption, IE1-T01-only design and initial test/scaffold/RED attempt.
- APR-WO004-2026-11-21-01: pinned catalog and truthful unavailable-capability structural implementation plus supporting/regression tests. The starting scaffold failure was expressly disclosed; no finding-level behavioral RED was fabricated.
- APR-WO005-2026-11-21-01: IE3-T01-only design, unchanged F-03/independent C3-M oracle, explicit sole-human process departure with Claude reasoned static review, and real-entrypoint RED.
- APR-WO006-2026-11-21-01: bounded local English C3 rules, 11 independent supporting control inputs and documented per-case technical review, supporting RED then implementation and regression.
- APR-WO007-2026-11-21-01: three independently proposed boundary controls and limited correction of false M/P, unchanged old tests and regression. Their specific corrections were confirmed, while residual false P remained.
- APR-WO008-2026-11-21-01: two fixed engine-boundary controls and the positive supported-predicate correction, with old tests/inputs unchanged and full regression/output review.

For WO-003 through WO-008, Julian replied “批准” following each concrete scoped approval request. GPT recorded the scope/date; Claude executed and supplied raw evidence. GPT supplied independent code/evidence reviews. Sole-human review departures were explicit where required; Claude's static checks were technical/non-blind, not a second human signature.

## Immutable originals and metadata interpretation

`documentation/test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md` is included unchanged, SHA-256 099bf0671bda0d486e3f6fd02e7734629040f4571fe0497f91f672be5b68bf72. It remains a globally unsigned candidate; only the specifically identified IE1-T01 and IE3-T01 scope/process decisions above are recorded as approved. Do not infer all 18 designs are approved.

Original fixture/oracle/control bytes are preserved because tests independently pin their SHA-256 identities. Internal pending/red_authorized=false fields are historical proposal metadata, not the live authorization record. The dated actual external approvals above supersede those fields only for their exact scopes. They do not authorize later test/product changes by themselves. Do not edit immutable bytes merely to remove pending labels.

F-01 is synthetic and uses current body under the explicitly accepted structural-test assumption; it asserts no initial-submission authenticity. F-03 and supporting controls are synthetic; their initial labels and example URLs assert no fetched/historical provenance. Expected values are independent human-approved technical oracles, not canned product results. Supporting generated variants are not new P0 IDs.

## Execution evidence and independent review

Final WO-008 actual runs on 2026-11-21: 102 targeted passes; full suite 364 total / 361 passed / 3 existing IF-11 skips, no failures/errors. The skips are resend-after-timeout/same ID, re-evaluate/new ID, and reused ID/changed content, all pending transport decision. No additional skip/xfail was introduced. These are saved prior runs, not tests performed by this record or after a future commit.

GPT review on 2026-11-22 recommends accept the specifically authorized positive-domain correction; R1/R2/R3 corrective items are resolved within that increment. Report: ai-workspace/reports/WO-008_INDEPENDENT_REVIEW_2026-11-22.md. Raw logs and detailed reviews are retained in the local shared workspace and excluded from this code snapshot; their absence from a clean checkout is explicit. The following exact raw-evidence digests identify them without pretending the files are committed:

- `ai-workspace/reports/logs/WO-008/commands.jsonl`: SHA-256 `39c20a2f0de5096e659c05149bcdfbb805bf2d5a9fe725781ea344e6dd996e4d`.

- `ai-workspace/reports/logs/WO-008/targeted-results.xml`: SHA-256 `1e4b14dcfc7261d260ffee3fa3cc13bda093ba2d3a2880cb75583320166be2fb`.

- `ai-workspace/reports/logs/WO-008/regression-results.xml`: SHA-256 `d42bc4d3eaaee726f056e677d9865658c7e392f6eb2c07b3c3ee57b541cd1e5c`.

- `ai-workspace/reports/logs/WO-008/actual-results.json`: SHA-256 `a5d13a2c38b79d9abc16e5cf6d054a0d200afb687f622a8e1af8495d388f621f`.


No acceptance of the future full SHA as a new shared baseline, commit signature, external publication, broader semantic verification, privacy claim, model use or interface agreement is created by recording this trace. Original dated source and decisions take precedence over this concise record.
