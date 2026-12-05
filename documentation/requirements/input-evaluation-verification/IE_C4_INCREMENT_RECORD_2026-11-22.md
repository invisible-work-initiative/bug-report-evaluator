> **Draft historical record.** Preserved from the delivered IE source. Dates, approval notes and execution counts below describe that increment, not current subsystem acceptance. See [current verification summary](../input-evaluation-verification.md).

# Reviewed local C4 increment — provenance and limitations

Prepared 2026-11-22 before a proposed local snapshot; no commit SHA, new baseline acceptance or publication is claimed here. Accepted parent cd10c8de0cd2349103b66db85f0d432f3e0bfbbb; branch ie1-t01-red. Julian is active IE human owner under D-OWNER-02. This factual record accompanies the reviewed source/tests, not the mutable local coordination workspace or full raw logs.

## Scope and authority

WO-015 established genuine IE3-T04 RED; WO-016 established eleven C4 semantic controls and a migration inventory. WO-017 implemented a bounded English C4 engine, narrow per-C4 error containment and six approved test-module migrations, preserving C3 behavior and F06 v1 while adding an independently approved F06 v2 with healthy C4. WO-018 corrected vague outcomes, arbitrary action tails and error metatext; WO-019 corrected ordinary words accepted as error codes and updated provenance labels. Each executed work order had its own explicit Julian authorization (APR-WO015 through APR-WO019, 2026-11-22); exact records and full raw evidence remain in the local ai-workspace and are not included in this snapshot. Local snapshot authorization is separately proposed under APR-WO020-2026-11-22-01; this document itself grants none.

GPT independently reviewed the final WO-019 candidate and recommends acceptance of that limited correction. Earlier WO-017/018 revisions were REVISE due to reproducible semantic defects; those historical reports/evidence remain preserved and are superseded only for the corrected final scope. The six test migrations are approved expectation changes due to adding C4, not deleting C3 checks or making all findings pass. Existing F06 oracle v1 remains immutable; v2 explicitly requires C4 P to survive C3 fault and recovery.

## Observed evidence

Claude WO-019 pre-change test run: twelve nodes, six semantic failures and six already-passing coded/typed error controls, exit1. Final target run: **147 passed**, exit0. Final full run: **441 total, 437 passed, one failed, three skipped**, exit1. All prior429 node IDs retain status, twelve new nodes pass, no new skip/xfail. The only failure is original unchanged IE3-T04: five unsupported criteria C1/C2/C5/C6/C7 each contribute three violations, plus one nonempty-summary violation (16 total), none for C3/C4. Three IF-11 skips remain transport-decision dependent. These are actual **pre-snapshot** runs on the byte-identical code/tests/inputs, not a new run or post-commit result.

Local evidence: ai-workspace/reports/WO-019_C4_ERROR_OUTPUT_CORRECTION_REPORT.md and reports/logs/WO-019/ (22 command records, raw stdout, JUnit, diffs, before/after manifests and 24 same-call pre/post outputs). Independent audit and twelve additional reviewer diagnostic product calls, zero pytest: reports/logs/WO-019_GPT_REVIEW_2026-11-22/. Diagnostic calls are not approved test oracles or P0 results. All original P0 inputs/test-design and earlier raw evidence remain unchanged.

Final source SHA256: c4.py 8be56610945542ae9706684b46498db6e8122ae37a988981afa85659e0fd8163; evaluator.py ab1176035963cc898e366f3e14eb4e7c59b7fc6a9ff581caaf846aa478c7945d. Evaluator label 0.3.1.dev0; outside this constant its AST is unchanged from WO-018. Labels are provenance, not verification. Frozen WO-020 snapshot manifest records all file modes, Git blobs, bytes and SHA256; raw logs are preserved locally, not silently deleted.

## Remaining limits and risks

C4 remains a bounded deterministic English classifier. Ordinary unsupported prose safely abstains; no N/A, numeric/descriptive-output generalization or general-language capability is verified. A bare `Error: <text>` remains interpreted as literal output: `Error: examples only.` still yields P, while an explicit explanatory prefix causes abstention. That bare form is ambiguous between a real displayed message and metatext. This retained literal-output assumption is a known risk, not a claim that the meaning has been proved or a new approved oracle/contract. Future C4 substantive inspection should use independently adjudicated contextual pairs; no full C4 verification follows this snapshot.

Other five criteria and claim extraction remain unavailable; all outputs remain partial; Integration still defaults to its existing placeholder. E11 substantive support inspection, full IE2/IE3/requirements/v5 verification, claims, package validation and other pending P0 cases remain incomplete. Five of eighteen P0 IDs have execution evidence: four bounded passing and IE3-T04 RED; thirteen unstarted. A local snapshot preserves this honest incomplete state; it is not an all-green release or permission to publish.
