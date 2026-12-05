> **Draft historical record.** Preserved from the delivered IE source. Dates, approval notes and execution counts below describe that increment, not current subsystem acceptance. See [current verification summary](../../input-evaluation-verification.md).

# Julian's 11 P0 Tests — Feedback Reconciliation & Revised Oracles

**Project:** Cornell SYSEN 5900 / Bugs26 / Input Evaluation (IE)  
**Date:** 2026-11-17  
**Owner:** Julian Jiang  
**Review inputs:** `IE1-IE11_Requirements_to_Test_Design_v3_2026-11-17.md`, `JULIAN_11_P0_SELF_REVIEW_2026-11-17(1).md`, Lurui AI's `JULIAN_P0_CROSS_REVIEW(1).md`, IE1–IE11 original requirements (Input-evaluation branch blob `0d9f379d0bffdb186b5dd21af540d66c0f2e5cf7`), and the unapproved full IE↔Integration draft (blob `ffb5bbb3d760daeb7b9ac8e91ee82c6a7bc3442d`).

**Status:** **AI reconciliation proposal — Awaiting Julian + Lurui human sign-off.** Tests not implemented or run. This document revises *test designs*; it neither changes requirements nor approves an interface agreement. **Requirements verified: 0.**  
**Source-version caveat:** Lurui's review listed the older Gate 1 input-only agreement. A newer, fuller but **still unapproved**, two-way IE↔Integration draft exists on `Input-evaluation` at `documentation/Interface Agreemtn/input-evaluation-integration.md`. Use the fuller draft to identify *proposals*, not as an approved contract.

## 1. Reconciliation summary

| Test ID | Feedback decision | Corrected role and expected behavior | Design disposition / RED readiness |
|---|---|---|---|
| **IE2-T01** | **Accept** with original-requirement clarification | Verify all evidence bases, exact quotation matching/locator resolution; retain separate human IE2 Inspection | Revised design; pending F-04/real IE output and human approval |
| **IE6-T03** | **Accept** | Compare IE-produced versus Integration-received **semantics and cardinality**, not bytes | Blocked: actual IE boundary + interface/transport agreement |
| **IE7-T01** | **Accept with architecture correction** | Make one identified claim and required context available to Integration; do not invent a separate IE request object | Blocked: OI-7/downstream mapping and real single-claim fixture |
| **IE7-T02** | **Accept with two-boundary distinction** | For several claims, test one IE-boundary record per identified claim; in *joint* test match those IDs to Integration-created CI requests | Blocked: OI-7, multi-claim fixture, real boundary |
| **IE7-T04** | **Accept** | Supporting no-claim control only; completed extraction + zero claims ≠ failure | Blocked: approved no-claim oracle; not primary IE7 evidence |
| **IE8-T01** | **Accept with source correction** | Positive input-contract control; `current` behavior is **proposed in the fuller draft** but **not yet approved** | Conditional supporting control; pending D-01/contract decision |
| **IE8-T03** | **Accept** | Invalid input produces observable non-normal error with reason at approved boundary; do not require malformed object to reach `evaluate()` | Blocked: D-03 pre-Pydantic error ownership |
| **IE9-T01** | **Accept** | Process multiple reports and inspect actual IE-controlled outputs/state; harness-only reporter grouping is not itself an exercise of IE reporter processing | Revised design; pending F-PRIV + real artifact inventory |
| **IE9-T02** | **Accept** | Human and automated inspection of *all* IE-owned logs, caches, state, files and telemetry | Ready for human design approval; execution needs inventory/implementation |
| **IE11-T01** | **Accept** | Compare provenance to **independently observed actual loaded criteria version**, not merely matching two fields in output | Ready for human design approval; RED needs pinned E4/real output |
| **IE11-T02** | **Accept conditionally** | Compare external-model provenance to actual independently recorded calls; if no models used, test `external_models=[]` under IE11-T03 | Conditional: needs model architecture and fixture; T03 should replace P0 T02 if no models used |

No item above is marked `Approved` or `Executed`. `P0` denotes priority, **not** readiness.

## 2. Revised test cases (authoritative proposals for the 11 Julian-owned P0 tests)

### IE2-T01 — Evidence traceability (P0, Test; supplemental Inspection)

- **Test objective:** Show that every real IE criterion finding contains an inspectable evidence item/source reference linked to the correct immutable report; quotations are exact and locators resolve.
- **Fixture / setup:** F-01 as structural input, plus F-04 (to be created) with LF/CRLF, Unicode, title evidence and multi-line section spans; actual IE output only. Do **not** use `04_OUTPUT_SAMPLE.json` as real IE evidence.
- **Procedure:** Run actual IE; freeze the request/snapshot; inspect every finding's evidence. Resolve `quotation` against its exact title/body occurrence and, when supplied, validate `section_id`, start/end lines. For `absence_check` validate checked source/scope and explanation; for `source_reference` validate its source pointer and explanation. For title/whole-report evidence with `lines=null`, do not invent line positions.
- **Expected result:** Every finding has >=1 inspectable evidence item or source reference. **Every quotation matches original text exactly**, each source locator resolves to the cited content in the same report, and absence findings do not fabricate quotations.
- **Pass:** All evidence bases meet the applicable locator/quotation rules; none dangle, point outside bounds, or cross to the wrong snapshot. **Separate IE2 Inspection** must later confirm substantive support, including missing-information findings. Mechanical matching alone cannot verify all of IE2.
- **Design decision:** Accept feedback expanding evidence types. **Reject any claim that exact quotations are merely an invented test rule:** the current original IE2 Requirement *explicitly* requires exact quotation matching and resolvable references.
- **Readiness:** Design revised; needs F-04, true IE output, applicable source-mapping rules, and human review. E11 manual Inspection remains blocked independently.

### IE6-T03 — Actual finding handoff (P0, Interface Test)

- **Objective:** Verify the findings that IE actually generates are made available to Integration in the agreed format, including all evidence bases and unevaluated reasons.
- **Fixture / setup:** Approved processable input (e.g. F-01), actual IE evaluator (not placeholder), frozen `(request_id, snapshot_id)`, Integration receiver/adapter, capture on both sides. F-IE-REAL-01 must be *captured from actual execution*, not copied from synthetic sample.
- **Procedure:** Capture IE's produced result and the corresponding object/record consumed by Integration. Apply the **approved interface field mapping** and compare the full criterion-finding multiset, criteria IDs/version, evidence items/bases, unevaluated flags/reasons and correlation identifiers.
- **Expected:** All IE-generated findings and required supporting information remain present, unduplicated and **semantically unchanged** after handoff. Approved serialization, wrapping or renaming that preserves meaning is allowed.
- **Pass:** 1:1 finding correspondence by approved keys; no missing, duplicate or semantically altered required data. Store actual request/result captures and code commit. **Do not require byte-identical JSON** unless the formally approved interface later requires it.
- **Readiness:** **Blocked** until IE produces actual outputs and Integration approves or explicitly agrees a provisional contract/transport for implementation. A provisional developer baseline is **not** a formally approved agreement.

### IE7-T01 — Single identified claim handoff (P0, Interface Test)

- **Objective:** Confirm one actually identified claim plus its required report context can be consumed by Integration for downstream investigation.
- **Fixture / setup:** Independently reviewed single-claim report F-CLAIM-01, real IE output and approved OI-7 mapping.
- **Procedure:** Run IE; capture output at IE→Integration boundary; locate the claim ID once; check exact claim text, source passage and every downstream-required context field available via IE output and agreed immutable input/snapshot reference.
- **Expected:** Exactly one IE-boundary representation for the actually identified claim, complete enough under the approved contract for Integration to build/send the investigation request.
- **Pass:** The claim is non-empty, uniquely keyed, available to Integration once, and every contract-required context item resolves. **Do not demand a separately named `investigation_request` field/object inside IE output unless contract owners approve that representation.** Integration→CI delivery is a *separate joint assertion*.
- **Readiness:** **Blocked** by OI-7, real fixture and actual handoff.

### IE7-T02 — Multiple claims, exactly-once mapping (P0, Interface + joint integration test)

- **Objective:** For >=2 actually identified claims, ensure IE provides each claim and required context once, and the downstream handoff mapping is testable.
- **Fixture / setup:** F-08 with >=2 reviewed claims, pinned request/snapshot, approved IE↔Integration + Integration↔CI contract, actual IE and Integration boundary captures.
- **Procedure:** First compare the **IE-produced identified claim IDs** and **Integration-received identified claim IDs** as multisets; ensure 1:1 occurrence and complete contexts. Then, in a **separate joint Integration test**, compare the multiset of `CIRequest.claim_id` actually constructed for forwarding with the set of IE identified claim IDs (one CI request per identified claim, if this is the approved downstream rule).
- **Expected:** No identified IE claim missing, duplicated or unexpectedly changed at IE→Integration; each one has approved investigation context. Separate joint assertion confirms downstream requests correspond exactly once.
- **Pass (IE7-side):** IE and Integration-received claim-ID multisets agree, with no duplicates and with all approved required fields. **Pass (joint integration-side):** CI-request ID multiset matches the identified claims 1:1, under the approved downstream representation. Neither check alone measures IE4 claim recall.
- **Readiness:** **Blocked** by OI-7, fixture/claim oracle and real boundary. Do not assume an extra request object at IE output; the draft exposes `identified_claims`, while Integration currently owns `CIRequest` construction.

### IE7-T04 — No checkable claims (P0 Supporting Control; not primary IE7 evidence)

- **Objective:** Make sure an independently approved no-claim report yields an explicit completed-zero-claims state rather than fabricated claims or a disguised extraction failure.
- **Fixture / setup:** F-NOCLAIM with independent no-claim oracle, approved claim-extraction status semantics, actual IE output.
- **Expected:** `identified_claims=[]`, `claim_extraction.status=completed`, and an explicit no-checkable-claims indication (per approved output format). At the *joint Integration boundary*, no CI investigation request is constructed.
- **Pass (IE-side):** Extraction completion is distinguishable from `not_performed` / `partial` and no claims are provided. **Joint:** zero actual CI requests. Keep a real multi-claim IE7 test as primary verification evidence.
- **Readiness:** **Blocked by oracle/interface**. Human decision may retain as P0 supporting or move to P1.

### IE8-T01 — Valid payload positive control (P0 Supporting Control)

- **Objective:** Confirm input satisfying the agreed contract is not incorrectly rejected as invalid; **this does not demonstrate IE8's required invalid-input handling**.
- **Fixture / setup:** Structurally valid F-01 (Integration synthetic input); approved or explicitly provisional input contract.
- **Expected:** Contract-conforming input is accepted at the chosen input-validation boundary and no input-contract error is issued. The result need not complete semantic evaluation for this test to pass.
- **Pass:** Input validation accepts every approved required field/type and does not incorrectly raise `invalid_input`. Do not call IE8 verified on this positive control alone.
- **Decision-source caveat:** The **full two-way IE↔Integration draft** explicitly proposes `body_source="current"` as a permitted fallback with `not_initial_submission` warning. That draft simultaneously describes initial-submission-only scoring scope and **has not been approved**; D-01 must reconcile the policy. The synthetic sample alone is *not* an approval.
- **Readiness:** Conditional/blocked by contract scope decision D-01 and ownership of provisional validation semantics.

### IE8-T03 — Required-field omission negative test (P0, Interface Test)

- **Objective:** Show that each missing required input condition produces an explicit, understandable non-normal outcome, never a completed evaluation.
- **Fixture / setup:** Start from a contract-valid record. Delete **exactly one** required field per parameterized case (e.g. `raw_body`; separately test `request_id`). Preserve malformed raw payload until the chosen tested entrypoint.
- **Expected:** The **approved observable boundary** reports an error/non-normal outcome identifying the missing field or violated condition; no normal `completed` IE evaluation is presented.
- **Pass:** Every one-field mutation is rejected with a machine-detectable non-normal outcome and human-interpretable reason. The test does **not** insist on `IEResult.processing_status=invalid_input` unless the approved contract assigns that result shape to the tested boundary.
- **Key blocker D-03:** The Integration Pydantic `IEReportRecord` may reject the malformed payload **before** `InputEvaluator.evaluate(record)` is called. Agree who catches pre-evaluate errors, what the caller receives, and which component owns IE8 acceptance evidence.
- **Readiness:** **Blocked by D-03**; meaningful RED cannot be written until the tested boundary/observable response is approved.

### IE9-T01 — Multiple reports, no cross-report reporter record (P0, Test + Inspection)

- **Objective:** Process several input reports, including reports whose synthetic origin is labeled the same only in the **isolated harness**; ensure no IE-controlled artifact constructs a reporter-to-multiple-submissions record.
- **Fixture / setup:** F-PRIV-01: immutable synthetic reports; the harness maintains the synthetic association but it is **not inserted into IE product inputs**. Record actual IE-controlled output, process state, log/cache/store artifacts for inspection.
- **Expected:** No IE result, state or retained artifact links one reporter identity to more than one report. Processing several reports does not create an inferred reporter history.
- **Pass:** Inspect all relevant IE artifacts after multi-report execution and find no disallowed reporter association. Record observed artifact inventory and its coverage. **Do not claim to have directly exercised an IE same-reporter field when IE receives no such field.**
- **Readiness:** Revised design; pending F-PRIV, real IE implementation and inventory. IE9-T02 provides the complementary deeper storage/log Inspection.

### IE9-T02 — Artifact inventory and privacy inspection (P0, Inspection + Test)

- **Objective:** Inspect *every* storage/recording surface IE owns or writes to ensure no retained cross-report reporter association.
- **Fixture / setup:** Actual IE run on multiple reports; inventory filesystem, databases, in-memory caches/state, logs, trace data, model prompt/response logs (if any), telemetry and relevant third-party surfaces to the extent IE controls them.
- **Expected:** No IE artifact associates a reporter identity with multiple submissions. No hidden cross-report keyed table/history exists.
- **Pass:** Inventory is documented and signed; automated searches/checks **and human Inspection** find no prohibited linkage. A schema lacking a `reporter` field is helpful but **not sufficient**. Record paths inspected, exclusions, checker commands and reviewer.
- **Readiness:** **Ready for human design approval**, not for claiming actual compliance; real execution and complete inventory are still required.

### IE11-T01 — Actual criteria-version provenance (P0, Inspection + Test)

- **Objective:** Completed real IE output must identify the exact criteria version actually used.
- **Fixture / setup:** Pin E4 published criteria revision; obtain independent runtime loader/configuration/commit record of that revision; capture real `processing_status=completed` result.
- **Expected:** `provenance.criteria_version` names the actual loaded criteria revision. Every finding carries the same criteria version; there is no invented or stale provenance.
- **Pass:** Provenance equals independently measured loaded revision (not merely a self-consistency comparison among result fields). All findings agree with that revision. Preserve loader evidence + produced output + commit.
- **Readiness:** **Ready for human design approval**; RED needs pinned E4, code baseline and execution path.

### IE11-T02 — Actual external-model version provenance (P0 conditional; Inspection + Test)

- **Objective:** When the completed evaluator **actually invokes external models**, record every used provider/model/version with no fabricated entries.
- **Fixture / setup:** F-PROV and a separate invocation ledger from a recording adapter/instrumented provider client; compare with actual `provenance.external_models`. A fake adapter can verify instrumentation, but **cannot by itself prove real provider version fidelity**.
- **Expected:** The set/multiset (as defined by approved contract) of model identities **actually invoked** matches the output's external-model provenance. Capture only version identifiers truly exposed by provider; note unresolved alias only if approved contract allows its warning.
- **Pass:** All actual external calls are accounted for and no unused/fictional model appears. Record independent calls, results, config and evaluator commit. For provider-alias-only cases, accurately disclose available identifier without claiming an unsupported immutable version.
- **If no external models are used:** Mark T02 **Not Applicable to that implementation path**, **not Fail**; promote **IE11-T03** (`external_models=[]` in actual completed no-model run) to P0 before claiming IE11 coverage.
- **Readiness:** **Conditional/Needs architecture and fixture**; not independently RED-ready as a formal real-provider provenance test.

## 3. Acceptance controls and unresolved decisions

### Design vs execution

- `Ready for human design approval` means the *proposed oracle* is reviewable; it **does not** mean fixture, implementation or RED run is ready.
- `Blocked` means a missing interface decision, approved oracle, real test boundary or real implementation, **not** a failed requirement.
- A synthetic result can be used for **contract smoke/harness self-tests only**, never as an evaluator's actual verification output.
- **IE2** requires additional manual support Inspection under E11 after mechanically correct evidence traces are produced.
- **IE9** requires Test **and** Inspection; runtime and stored-artifact evidence must both be saved.
- **IE11** requires a complete result and independent provenance observations; fake adapters are unit-test aids, not ground truth for real provider metadata.

### Decisions to ask the respective owners

| Decision | Questions / owner | Affected tests |
|---|---|---|
| **D-01: initial/current scope** | IE and Integration + systems team: Is current-body fallback admissible for Gate 2 and, if so, what warning/scope limitation? | IE8-T01; general input suitability |
| **D-02: nullable metadata** | IE + Integration: Can paste/upload have `repository`, `issue_url`, timestamps null; how is project identity preserved? | IE7, IE5-T03, broader contract |
| **D-03: invalid input boundary** | IE + Integration: Who catches Pydantic/raw-JSON failures? What observable result/error? | IE8-T03 |
| **OI-7 downstream request** | IE↔Integration↔CI: Is `identified_claims` the IE payload from which Integration constructs CI requests, or is a separate request representation required? Which IDs/fields are mandated? | IE7-T01/T02/T04 |
| **E4 pinned criteria revision** | Julian + Lurui: Which immutable criteria file revision is authoritative for tests? | IE11-T01, IE2 via ratings |
| **IE model architecture** | Julian + Lurui: Are real external models used? Does failure injection affect one criterion or all? | IE11-T02/T03, IE3-T03 |
| **IE artifact inventory** | Julian + Lurui + Integration: Which records/logs/state are owned or written by IE? | IE9-T01/T02 |

**Important:** Any eventual changes to an *approved* interface require approval from both interface owners. This document does not approve OI-7, D-01, D-02 or D-03.

## 4. Received Lurui response concerning the *other seven* tests — record only, do not conflate

Lurui's subsequent reconciliation of Julian AI's review of **Lurui-owned** cases accepts the recommendations for IE1-T01, IE3-T01/T03/T04 and IE5-T01, supports trace-path clarification on IE5-T03, and raises a reasonable requirement-level objection on IE5-T02.

- **IE5-T02 requirement level:** It is enough to show that `claim_text` is an exact Unicode substring of the referenced immutable report and that its locator identifies the correct occurrence; a longer contextual `source.quote` could also preserve traceability.
- **IE5-T02 proposed contract level:** The current **unapproved full draft** *explicitly* says that the `source` is a quotation Evidence object **whose `quote` equals `claim_text`**. Therefore neither unconditional equality **nor** unconditional relaxed containment should be silently stamped as an approved test oracle. Ask both interface owners to decide whether to retain equality or allow contextual quotes containing the claim, and then test the approved contract rule separately. A longer context can always be supplied via `relevant_context` in the current proposal.
- **IE5-T03 negative mismatch control:** Deliberately mismatching a claim to a wrong snapshot is a supporting **test-harness guard**, not primary IE5 compliance evidence. Formal positive traceability must come from actual IE output → approved correlation → immutable snapshot → project → exact passage → context → explicitly named version.

**Reply to Lurui:** Accept the general reconciliation, but flag the draft source.quote equality proposal for interface-owner resolution and keep the snapshot mutation as supporting negative-control evidence only.

## 5. Sign-off table — humans to fill, not AI

| Artifact | Julian decision/date | Lurui decision/date | State |
|---|---|---|---|
| IE2-T01 evidence test wording + manual Inspection | — | — | Pending |
| IE6-T03 semantics-preserving handoff | — | — | Pending |
| IE7-T01/T02/T04 OI-7 boundary and supporting cases | — | — | Blocked |
| IE8-T01/T03 input contract and D-03 ownership | — | — | Blocked |
| IE9-T01/T02 runtime + artifact inspection | — | — | Pending design approval |
| IE11-T01/T02 provenance + applicable no-model case | — | — | Pending design approval |

**Next operational step:** Julian sends this *reconciliation proposal* to Lurui, asks him to accept/reject the 11 test revisions and separately raises OI-7/D-01/D-03 with Integration. Only an individual test with signed human oracle, fixed fixture/criteria, agreed relevant interface and shared code baseline may enter RED. **No test has entered RED here.**
