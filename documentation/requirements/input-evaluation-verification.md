> **Draft implementation and verification record.** Publishing this Alpha does not baseline the subsystem requirements or approve an interface agreement.

# Input Evaluation implementation and verification

**Owners:** Julian Jiang (Yulinjiang599), Lurui Zheng (lz668-zlr).  
**Source delivery:** `bug-report-evaluator-ie-source.zip`, SHA-256 `bf2a2ee1ef0ada7e2966ebc73748938ee666e572dc33e795bcb8e6c3439e0391`.  
**Integration prerequisite:** PR #17, commit `0341e8f772c7f69b52b0c50112b38e52fda18ae7`.  
**Publication date:** December 5, 2026.

## Implemented behavior

The real [CriterionEvaluator](../../src/input_evaluation/evaluator.py) implements the existing
[InputEvaluator protocol](../../src/integration/interfaces.py). It evaluates C1–C7 with bounded local English rules,
preserves quotation/source/line evidence, identifies claims without checking their truth, and records criteria and
evaluator provenance. It makes no network or external-model call.

The [IE demo](../../src/ie_demo/app.py) injects the real evaluator into the unchanged Integration pipeline.
Claim Investigation remains a declared placeholder. The team's default `python -m integration` entry point
continues using its existing placeholder evaluator; switching that default requires Integration coordination.

Run from a source checkout:

```bash
python3 run_ie_demo.py
python3 run_ie_demo.py --test
```

The launcher creates an isolated environment using the hashed [dependency lock](../../requirements/ie-demo.lock.txt).
The demo accepts paste/upload, shows evidence and limits, and provides JSON output; GitHub fetching is disabled in
this IE-owned demo. The optional macOS packaging recipe is experimental; the supported route is the source launcher.

## Test evidence and scope

The publication candidate is checked with the complete supplied suite, including the existing Integration tests.
**Publication-candidate run (December 5, 2026): 1356 passed, 4 skipped, 1 warning, exit 0.**
This was run from a newly created candidate-local editable environment using the supplied hashed lock.
The final result and skipped-test reasons are also recorded in the PR. Test names and frozen JSON fixtures are retained so the assertions
and independent oracles can be inspected.

| Behavior | Evidence | Limit |
|---|---|---|
| Per-criterion findings and pinned criteria | `tests/test_ie1_t01.py`, `tests/test_ie_criteria_core.py` | Structural and bounded behavior, not broad semantic acceptance |
| Exact evidence/source resolution | `tests/test_ie2_t01.py`, `tests/test_ie_evidence_resolver.py` | Tested fixtures; does not prove all possible inputs |
| Missing vs unevaluated outcomes | `tests/test_ie3_t01.py`, `tests/test_ie3_t03.py`, `tests/test_ie3_t04.py` | Component fault injection is explicitly declared |
| Claim identity, text, context and versions | `tests/test_ie5_t01.py` to `test_ie5_t03.py` | Extraction only; no claim investigation |
| Real IE findings cross Integration | `tests/test_ie6_t03_real_boundary.py` | Local in-process mapping; not owner-approved final verification |
| Real IE claims build one request each | `tests/test_ie7_real_boundary.py` | CI recording double/placeholder; no real CI ran |
| Valid and malformed record boundary | `tests/test_ie8_validation_boundary.py` | Invalid records raise Pydantic ValidationError before evaluation |
| Privacy and provenance controls | `tests/test_ie9_privacy_inventory.py`, `tests/test_ie11_provenance.py` | Scoped automated checks, not comprehensive independent audit |
| HTML/JSON demo | `tests/test_ie_demo.py`, `tests/test_run_ie_demo.py` | Localhost/source route; CI still placeholder |
| Integration-owned contract checks | `tests/test_ie_agreement.py` | Many cases use fake IE; they are not all real-evaluator evidence |

Three Integration tests for timeout/retry/correlation remain skipped pending the shared transport decision.
One historical REAL25 checker-control test is skipped because its saved workspace probe file is outside this
source delivery; the corresponding literal semantic regressions still execute.
Historical records under [test design](input-evaluation-test-design/) and
[increment verification](input-evaluation-verification/) retain their original dates/counts/approval notes.
Those historical counts do not describe the current runnable code.

## Frozen criteria and directory migration

[Quality criteria](input-evaluation-quality-criteria.md) is a byte-identical copy of the historic calibration blob
`9872656b09211a66aa18a1bdfb227ff1bed71673`, also packaged at
`src/input_evaluation/data/quality-criteria.md`. The original provenance remains
`git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md`.
Moving the current repository copy does not rewrite that historical commit/path or change criteria bytes.

[Requirements](input-evaluation.md), the [working agreement](../working-agreements/input-evaluation.md),
test-design records and increment records now follow the team's type-based document layout.
The existing [IE–Integration draft](../interfaces/input-evaluation-integration.md) is not replaced by this
implementation publication.

## Known open work before formal handoff

- Agree and approve the shared interface with both owners; the Slack proposal and code compatibility are not PR approval.
- Coordinate a team startup path using real IE, and a real CI connection and joint run.
- Define who converts record-validation failures into the contract's structured `invalid_input` response.
- Resolve the draft `input_degraded` diagnostic behavior for valid raw text after structure parsing degrades.
- Finalize transport, timeout, retry and duplicate/correlation semantics.
- Run formal human-labelled historical quality/claim-recall evaluation; IE4 recall ≥80% is not established by fixture tests.
- Preserve honest partial/unevaluated outcomes. No formal real-report coverage or final system acceptance is claimed.

