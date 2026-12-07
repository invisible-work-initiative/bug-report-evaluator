# Gate 2 review
Scope: supplied standalone CI alpha, system requirements, handoff and evidence, and the executable IE/Integration prototype at PR 18 commit 27b1f7f. Changes are local. Historical recordings and run evidence retain their original labels.

## Verified
- Four sample inputs yield one correlated finding each. See verification/four-cases.json.
- H02 and H03 replay recorded responses. The Requests example uses previously captured GitHub metadata. E42 has zero citations and an explicit limitation.
- A missing claim ID is rejected. A mismatched quotation returns unable to assess.
- The bundled snapshot of tensorflow/tensorflow#129799 produced one request and one result through real IE, Integration and CI. The maintainer page displays Unable to assess. See verification/tensorflow.
- Legacy three-state findings are normalized on read; a partial result can be recovered when the saved model_outcome identifies it. Older ambiguous records lack information to reconstruct a partial verdict.
- The local integration patch also rejects out-of-range citation endpoints and checks multiple references against one split of the report body.
- The model fixture and the IE sample and template files are explicitly packaged for installation.

## Remaining decisions and evidence gaps
1. Pick the common Gate 2 issue and approve the actual launch path. The dedicated review command injects both real components. The original IE-only demo still intentionally demonstrates its placeholder.
2. A new runtime claim normally needs version-matched code, logs or a test. The general investigator currently verifies narrow, explicitly phrased file assertions. Missing metadata or a failed search cannot establish nonexistence under R3.2.
3. Decide how to handle a claim that names no version or multiple versions, and how to identify admissible evidence for those cases.
4. R4.2 asks every R4.1 finding to explain why no conclusion was reached, even for a fully supported claim. Confirm the intended scope. Two requirements in the supplied PDF share R9; owners should assign a unique identifier and update traces together.
5. Benchmark scores reflect two supplied cases. No live Luna run, historical accuracy estimate or production latency/cost validation was performed in this review.
6. The existing H02 video shows contradicted. Label it historical or re-record it from the revised release. The two supplied handoff Markdown copies are identical.

## Team contract audit (01–04)
The official producer emits exactly the keys in template 03. Diagnostic provenance is available via --diagnostics. The receiver requires a matching request_id on new replies. All four case outputs and the TensorFlow snapshot report were regenerated. E42's real alpha outcome remains unable to assess; the supported sample explicitly assumes a hypothetical inspection. A confirmed tag/commit, executable evidence policy, and transport/time budget remain team decisions. The examples do not specify JSON Schema constraints for empty arrays, nullability, or extensions.
