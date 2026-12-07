> **Draft historical record.** Preserved from the delivered IE source. Dates, approval notes and execution counts below describe that increment, not current subsystem acceptance. See [current verification summary](../input-evaluation-verification.md).

# SYSEN 5900 — Input Evaluation | 18 P0 Test Design Baseline Candidate

**Project:** Cornell University · SYSEN 5900 · Bugs26 / Bug Report Evaluator  
**Subsystem:** Input Evaluation (IE)  
**Document version:** Human Sign-off Candidate v5 · 2026-11-17  
**Test owners:** Julian (11) · Lurui (7)  
**Review status:** Both AI cross-reviews received and reconciled; no remaining blocking design comments; **Julian and Lurui formal human signatures pending**.  
**Execution status:** **0 of 18 implemented or executed** as of this baseline candidate. **0 requirements verified** based on these test cases.

**Baseline status:** This is the content-complete sign-off candidate. It becomes the frozen **18 P0 Test Design Baseline v1** only after both human owners sign Section 5. Design approval does not mean a test is executable, passing, or that its requirement has been verified.

> **Scope:** This is the combined, reviewable **baseline candidate**, not executable test code, an approved interface contract, or evidence of requirement verification. Each test keeps its original ID and requirement mapping. The overall V3 plan contains 48 proposed tests; this document collects the **18 P0** subset and reconciled cross-review feedback. Do not mark an item Approved or RED-ready solely because a test specification appears here.

### Final cross-review reconciliation

| Feedback item | Disposition in this candidate |
|---|---|
| IE2-T01: characterize quotation/source resolution | **Accepted against the team-verified pinned IE2 revision.** Every quotation must match the report text exactly and every source reference must resolve. Checks remain evidence-type-specific; absence evidence must not fabricate a quotation. |
| IE3-T03: support one or more affected criteria | **Accepted.** The objective and oracle now use independently predefined `A_expected`, with `A_actual` derived only after execution. |
| IE6-T03: real output versus RED readiness | **Accepted.** Missing real output does not block writing an initial RED test; it blocks final interface verification using actual boundary captures. |
| IE5-T02: provisional quotation equality | **Accepted for Gate 2.** Use `source.quote == claim_text` until both interface owners approve a different representation. This is a provisional interface rule, not a permanent design decision. |

## 1. Executive status: all 18 P0 draft tests

| Owner | Test ID | Requirement | Draft design status / next gate |
|---|---|---|---|
| Lurui | IE1-T01 | IE1 | Ready for human design approval; RED still requires pinned E4, approved F-01/oracle, shared Git SHA, and explicit authorization |
| Julian | IE2-T01 | IE2 | Revised; create evidence/line-span fixtures, preserve manual inspection |
| Lurui | IE3-T01 | IE3 | Needs fixture F-03 and reviewed M oracle across full title/body |
| Lurui | IE3-T03 | IE3 | Blocked: architecture-compatible failure injection and predeclared affected set A |
| Lurui | IE3-T04 | IE3 | Needs human-reviewed all-concluded fixture |
| Lurui | IE5-T01 | IE5 | Blocked: OI-8 claim-ID scope and multi-claim fixture |
| Lurui | IE5-T02 | IE5 | Gate 2 provisional rule is `source.quote == claim_text`; needs Unicode/multiple-occurrence fixture |
| Lurui | IE5-T03 | IE5 | Blocked: output→snapshot→project contract and named-version fixture |
| Julian | IE6-T03 | IE6 | RED preparation may begin after design/contract approval; full integration verification still needs real boundary captures |
| Julian | IE7-T01 | IE7 | Blocked: approved claim/context boundary (OI-7), single-claim fixture |
| Julian | IE7-T02 | IE7 | Blocked: OI-7 multi-claim handoff and separate CI routing verification |
| Julian | IE7-T04 | IE7 | Supporting zero-claim test; needs human-reviewed no-claim oracle |
| Julian | IE8-T01 | IE8 | Supporting valid-input control; D-01 contract decision pending |
| Julian | IE8-T03 | IE8 | Blocked: D-03 raw-JSON/Pydantic error ownership and observable response |
| Julian | IE9-T01 | IE9 | Needs synthetic multi-report fixture and real IE artifact inventory |
| Julian | IE9-T02 | IE9 | Reviewable for human design approval; runtime inventory needed to execute |
| Julian | IE11-T01 | IE11 | Reviewable for human design approval; independently observe pinned loaded revision |
| Julian | IE11-T02 | IE11 | Conditional: depends on real external-model usage; no-model alternative IE11-T03 |

**Scope check:** 18 P0 design entries; no test execution results, no approved semantic gold set, and no official sign-off included. `Ready for human design approval` is separate from `Ready to execute RED`. The synthetic Integration output sample is **not** evidence from the actual IE implementation.

## 2. Julian's 11 P0 — revised proposed test cases

**Source:** `JULIAN_11_P0_FEEDBACK_RECONCILIATION_2026-11-17.md` (based on V3, Julian self-review and Lurui AI cross-review). The short per-test specifications below preserve the reconciled objective, setup, checks, expected behavior, pass condition and blockers; implementation-level step-by-step scripts are **not** yet written.

### IE2-T01 — Evidence traceability (P0, Test; supplemental Inspection)

- **Test objective:** Show that every real IE criterion finding contains an inspectable evidence basis traceable to the correct immutable report. Where the approved evidence representation uses quotations and source locators, quotations must match the cited report text and locators must resolve.
- **Fixture / setup:** F-01 as structural input, plus F-04 (to be created) with LF/CRLF, Unicode, title evidence and multi-line section spans; actual IE output only. Do **not** use `04_OUTPUT_SAMPLE.json` as real IE evidence.
- **Procedure:** Run actual IE; freeze the request/snapshot; inspect every finding's evidence. Resolve `quotation` against its exact title/body occurrence and, when supplied, validate `section_id`, start/end lines. For `absence_check` validate checked source/scope and explanation; for `source_reference` validate its source pointer and explanation. For title/whole-report evidence with `lines=null`, do not invent line positions.
- **Expected result:** Every finding has >=1 inspectable evidence item or source reference traceable to the same immutable report. For quotation-based evidence, the quotation matches the original report text exactly and its source locator resolves. Absence findings identify the inspected source/scope and do not fabricate quotations.
- **Pass:** All evidence bases meet the applicable locator/quotation rules; none dangle, point outside bounds, or cross to the wrong snapshot. **Separate IE2 Inspection** must later confirm substantive support, including missing-information findings. Mechanical matching alone cannot verify all of IE2.
- **Requirement-level obligations:** The team verified the pinned IE2 revision in `input_system-requirements_final_Version.md`: every quotation must match the originating report text exactly and every source reference must resolve. Apply these obligations by evidence type: exact matching for quotation evidence, successful resolution for source-reference evidence, and an inspectable source/scope without a fabricated quotation for absence evidence.
- **Readiness:** Design revised; needs F-04, true IE output, applicable source-mapping rules, and human review. E11 manual Inspection remains blocked independently.

### IE6-T03 — Actual finding handoff (P0, Interface Test)

- **Objective:** Verify the findings that IE actually generates are made available to Integration in the agreed format, including all evidence bases and unevaluated reasons.
- **RED setup:** Approved processable input (e.g. F-01), frozen expected mapping/transport assumption, chosen interface test boundary or double, and shared code SHA. Real IE output is not required to author the failing test.
- **Full-verification setup:** Actual IE evaluator (not placeholder), frozen `(request_id, snapshot_id)`, Integration receiver/adapter, and captures on both sides. F-IE-REAL-01 must be *captured from actual execution*, not copied from a synthetic sample.
- **Procedure:** First encode the approved/provisionally recorded boundary assertions as a RED test and confirm it fails for the intended missing or nonconforming handoff behavior. For full verification, capture IE's produced result and the corresponding object/record consumed by Integration; apply the **approved interface field mapping** and compare the full criterion-finding multiset, criteria IDs/version, evidence items/bases, unevaluated flags/reasons and correlation identifiers.
- **Expected:** All IE-generated findings and required supporting information remain present, unduplicated and **semantically unchanged** after handoff. Approved serialization, wrapping or renaming that preserves meaning is allowed.
- **Pass:** 1:1 finding correspondence by approved keys; no missing, duplicate or semantically altered required data. Store actual request/result captures and code commit. **Do not require byte-identical JSON** unless the formally approved interface later requires it.
- **RED readiness:** Absence of real IE output does **not** prevent writing an initial failing interface test. RED preparation may begin once both humans approve this test design, the expected field mapping/transport assumption is explicitly recorded, an interface test double or capture boundary is chosen, and a shared code SHA is fixed. The test should fail until the implementation produces and hands off the required result.
- **Full verification readiness:** Full IE6 interface verification remains **blocked** until IE and Integration produce real boundary captures under an approved interface agreement. A test double, synthetic sample, or provisional developer baseline cannot serve as final integration evidence.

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

## 3. Lurui's 7 P0 — detailed proposed test cases

**Source:** `LURUI_7_P0_TEST_DESIGN(3).md`, incorporating Julian AI cross-review. Human decisions are pending. The detailed preconditions, procedure, expected results, pass/fail criteria and blockers are preserved below. Note: internal heading numbers here reflect their original source document.

## 3. IE1-T01 — Complete Criterion Finding Coverage

### Test ID / Requirement ID

- **Test ID:** IE1-T01
- **Requirement:** IE1 — Complete Criterion Evaluation
- **Original verification method:** Test

### Test Objective

Demonstrate that, for one processable structured report, Input Evaluation produces exactly one finding for every criterion in the **pinned published criteria version**, with no missing or duplicate criterion and with the correct criteria version recorded.

This test checks finding coverage, uniqueness, and version identification. It does **not** determine whether individual P/M/N/A/U ratings are semantically correct.

### Preconditions

1. A specific published criteria revision is selected **before the run** and pinned by immutable identifier or commit reference.
2. The independent expected criterion ID list is read from that pinned published artifact, not inferred from the evaluator's output or the version the evaluator claims it loaded.
3. F-01 has passed structural input-contract review and is considered processable for this test.
4. A fixed evaluator code baseline is recorded.
5. The result is generated by the actual evaluator; the synthetic output sample is not used as actual output.

### Test Input / Fixture

- **Input:** `F-01_INTEGRATION_INPUT_SAMPLE.json` or a reviewed immutable copy.
- **Reference data:** the criterion IDs loaded from the pinned published criteria revision.
- **Current illustration only:** the current candidate list is C1–C7, but the test must not permanently hard-code seven findings.

### Test Procedure

1. Record the evaluator baseline, fixture hash, and pinned criteria identifier.
2. Read and preserve the independent expected criterion ID list from the pinned published artifact before running the evaluator.
3. Submit F-01 to the actual Input Evaluation boundary.
4. Capture the complete evaluator output without replacing it with the Integration-provided output sample.
5. Extract every `criterion_id` and `criteria_version` from `criterion_findings`.
6. Compare the finding ID multiset with the pinned criterion ID set.
7. Check the version recorded by each finding against the pinned criteria identifier actually used for the run.
8. Save the actual output and comparison result as future execution evidence.

### Expected Result

- The finding IDs exactly equal the IDs in the pinned criteria version.
- Every pinned criterion appears once and only once.
- No additional or unknown criterion finding appears.
- Every finding records the independently expected pinned criteria version. IE11 separately verifies which revision was actually loaded by the run.
- No semantic claim is made about whether the finding ratings are correct.

### Pass / Fail Condition

**Pass only if all conditions hold:**

```text
set(finding_ids) == set(pinned_criterion_ids)
len(finding_ids) == len(pinned_criterion_ids)
count(each pinned criterion ID) == 1
every finding.criteria_version == independently pinned expected criteria version
```

Fail if any criterion is missing, duplicated, unknown, or associated with an incorrect or absent criteria version.

### Verification Method

**Test.** Automated or repeatable comparison of actual evaluator output with the pinned criterion list. Human review confirms that the pinned list and captured baseline are the intended references.

### Dependencies / Blockers

- E4/published quality-criteria revision must be pinned before execution.
- F-01 currently uses `body_source=current`; its use as a processable structural control must be accepted for this test.
- Actual evaluator output does not yet exist.

### Test Design Status

**Ready for human design approval.** AI cross-review is complete. RED remains unauthorized until the criteria revision, approved F-01 fixture/oracle, shared Git SHA, and explicit human RED authorization are recorded.

---

## 4. IE3-T01 — Missing Information Is a Conclusion, Not Unevaluated

### Test ID / Requirement ID

- **Test ID:** IE3-T01
- **Requirement:** IE3 — Unevaluated Criteria
- **Related approved decision rule:** When a criterion applies and the required information is absent or insufficient, the rating is M. U is reserved for contradictory or uninterpretable information.
- **Original verification method:** Test

### Test Objective

Demonstrate that when a criterion clearly applies and the report simply omits required information, Input Evaluation reaches a concluded **M** result instead of classifying the criterion as unevaluated or U.

This test must not assume that every absence is M: N/A remains possible when the criterion genuinely does not apply.

### Preconditions

1. The pinned criteria revision includes the approved P/M/N/A/U definitions and decision order.
2. A human-reviewed fixture identifies one specific applicable criterion whose required information is clearly absent.
3. Two reviewers confirm the expected M oracle and record any disagreement before the fixture is approved.
4. The fixture contains no contradiction that would justify U and no condition making the criterion N/A.

### Test Input / Fixture

- **Planned fixture:** F-03, a legal immutable report with a deliberately absent information item.
- **Recommended first case:** a report for which C3 applies, observed behavior is present, and expected behavior is completely absent from the **entire immutable title and raw body**, including prose outside named sections. The approved fixture record must state why C3 applies, why no precise specification/documentation reference makes a separate expected-behavior statement unnecessary, and why the omission is M rather than N/A or U.
- The fixture has not yet been created or approved.

### Test Procedure

1. Record the fixture snapshot/hash, pinned criteria version, and approved human oracle.
2. Search the complete immutable title and raw body and confirm from the oracle that the selected criterion applies and its required information is absent everywhere, not merely absent from one section.
3. Submit the fixture to the actual evaluator.
4. Locate the finding for the selected criterion.
5. Inspect `evaluation_status`, `rating`, evidence basis, and `unevaluated_criteria`.
6. Confirm that the evaluator did not infer missing information or invent supporting text.
7. Preserve actual output for later verification evidence.

### Expected Result

- The targeted criterion has `evaluation_status=concluded` or the approved equivalent.
- The targeted criterion has rating M.
- The targeted criterion is not listed in `unevaluated_criteria`.
- The result is not U because the missing item is identifiable rather than contradictory or uninterpretable.
- The evidence basis identifies the inspected report scope without fabricating a quotation.

### Pass / Fail Condition

Pass if the targeted applicable criterion is concluded as M, is absent from `unevaluated_criteria`, and the result contains no invented report information.

Fail if the targeted criterion is marked unevaluated, rated U without contradiction/uninterpretability, rated N/A despite the approved applicability oracle, omitted, or supported with fabricated content.

### Verification Method

**Test**, with an independently reviewed semantic oracle derived from the approved quality-criteria decision rules.

### Dependencies / Blockers

- F-03 does not yet exist.
- The criterion-specific M oracle requires independent human review and adjudication.
- The output representation remains subject to the final interface agreement; the semantic distinction M versus unevaluated must remain observable regardless of field names.

### Test Design Status

**Needs Fixture.** Do not begin RED until F-03 and its M oracle are reviewed.

---

## 5. IE3-T03 — Genuinely Non-Evaluable Criterion Has a Reason

### Test ID / Requirement ID

- **Test ID:** IE3-T03
- **Requirement:** IE3 — Unevaluated Criteria
- **Original verification method:** Test

### Test Objective

Demonstrate that when Input Evaluation genuinely cannot evaluate **one or more criteria** under a controlled condition, it identifies every criterion in the independently predefined affected set `A_expected` as unevaluated and states an inspectable reason, without converting the condition into M or U.

### Preconditions

1. The report input itself is valid and processable under the approved input contract.
2. A controlled test condition has an independently documented expected affected criterion set `A_expected`. Prefer `|A_expected|=1` only when the selected evaluator architecture can truthfully isolate the failure; do not assume a shared dependency failure affects exactly one criterion.
3. The failure type, `A_expected`, and expected reason code/message are defined and reviewed **before** the evaluator is run; they must not be derived from evaluator output.
4. The test mechanism does not rely on merely omitting report information; ordinary missing information belongs to IE3-T01.

### Test Input / Fixture

- **Base report:** a reviewed processable fixture.
- **Required controlled condition:** one of the following must be selected and documented before RED, together with its expected affected criterion set `A_expected`:
  - `dependency_unavailable`: a dependency required for evaluating the targeted criterion is deliberately unavailable; or
  - `unsupported_content`: the targeted criterion depends on content that the evaluator explicitly cannot inspect, while the remaining report is processable; or
  - another approved, reproducible criterion-level failure condition.
- **Planned fixture:** F-06 plus the controlled failure setup.

The final choice is currently unresolved. The test must not invent a failure type that the selected evaluator architecture cannot actually produce. If no realistic single-criterion failure exists, the approved fixture must exercise the truthful shared-failure path.

### Test Procedure

1. Record the base fixture, evaluator baseline, selected failure condition, and independently derived expected affected criterion set `A_expected`.
2. Run a control evaluation without the injected condition when feasible and confirm the input is otherwise processable.
3. Activate the approved failure condition using the documented observation mechanism.
4. Run Input Evaluation and capture the complete result.
5. Derive the observed affected set `A_actual` from the captured output, then inspect the evaluation status, rating, and reason for each criterion in `A_actual`.
6. Inspect `unevaluated_criteria` or its approved equivalent.
7. Confirm that unrelated criterion findings remain present; semantic correctness of their ratings is outside this test unless separately oracled.

### Expected Result

- `A_actual` equals the independently approved `A_expected`.
- Every criterion in `A_expected` is identified as unevaluated.
- Each affected criterion's rating is null/absent as defined by the approved output contract.
- Each affected criterion has a non-empty reason identifying the controlled failure condition.
- The explicit unevaluated summary equals `A_expected`.
- The condition is not reported as M or U.
- Every criterion outside `A_expected` remains represented as required by IE1. It is required to be concluded only when the injected condition does not legitimately affect it.

The original IE3 requirement does **not** independently define the overall `processing_status`. Any assertion that the whole result must be `partial`, `failed`, or not `completed` remains pending the approved output contract and is not part of this core IE3 pass condition.

### Pass / Fail Condition

Pass if `A_actual = A_expected`; every and only criterion in `A_expected` is explicitly unevaluated with the approved reason and no concluded rating; the unevaluated summary matches `A_expected`; and all criteria outside `A_expected` remain represented.

Fail if `A_actual != A_expected`; if an affected criterion is omitted, mislabeled M/U, given a concluded rating, or lacks a reason; if the unevaluated summary does not match `A_expected`; or if a criterion outside `A_expected` disappears.

### Verification Method

**Test** using a controlled and repeatable criterion-level failure condition.

### Dependencies / Blockers

- No approved fault-injection or unsupported-content mechanism exists yet.
- F-06 does not yet exist.
- The reason representation and overall processing-status semantics require interface confirmation.

### Test Design Status

**Blocked.** Julian should review the conceptual oracle, but RED cannot begin until a real, architecture-compatible failure condition is selected.

---

## 6. IE3-T04 — Explicitly No Unevaluated Criteria

### Test ID / Requirement ID

- **Test ID:** IE3-T04
- **Requirement:** IE3 — Unevaluated Criteria
- **Original verification method:** Test

### Test Objective

Demonstrate that when Input Evaluation reaches a conclusion for every criterion in the pinned published list, it explicitly states that no criterion remains unevaluated.

### Preconditions

1. The pinned criteria revision and authoritative criterion list are fixed.
2. A processable fixture has been independently reviewed and approved as an all-concluded control, with a recorded explanation of why each published criterion can be evaluated.
3. The fixture oracle does not require every rating to be P; M, U, or N/A are allowed if they are valid concluded ratings.
4. F-01 must not be treated as an approved all-concluded oracle merely because a synthetic output sample shows completed findings.

### Test Input / Fixture

- **Planned fixture:** an independently reviewed all-concluded report, which may be derived from F-01 only after human review.
- **Oracle:** every published criterion can receive one concluded P/M/N/A/U rating for this immutable report, with criterion-by-criterion reviewer rationale. The evaluator's own `concluded` status is not the independent oracle.

### Test Procedure

1. Record the fixture hash, approved all-concluded oracle, pinned criteria version, and evaluator baseline.
2. Submit the fixture to the actual evaluator.
3. Compare the criterion findings with the pinned criterion list.
4. Confirm that every finding has a concluded status and an allowed concluded rating.
5. Inspect the explicit `unevaluated_criteria` representation.
6. Preserve the actual result and oracle record.

### Expected Result

- Every criterion in the pinned list has a concluded finding.
- `unevaluated_criteria` is explicitly present and empty, or the approved interface provides an equally explicit representation of “none unevaluated.”
- No criterion is silently missing.
- The test does not require all ratings to be P.

### Pass / Fail Condition

Pass if every pinned criterion has exactly one concluded finding and the output explicitly states that no criterion remains unevaluated.

Fail if any criterion is missing, any finding is unevaluated despite the approved control oracle, or the output omits/ambiguously represents the required “none unevaluated” statement.

### Verification Method

**Test**, supported by human inspection of the fixture oracle before execution.

### Dependencies / Blockers

- An approved all-concluded fixture does not yet exist.
- F-01 is currently only a structural sample.
- The pinned criteria revision must be fixed.

### Test Design Status

**Needs Fixture.** Julian must confirm the oracle design; a reviewed control report is required before RED.

---

## 7. IE5-T01 — Claim Identifier Uniqueness

### Test ID / Requirement ID

- **Test ID:** IE5-T01
- **Requirement:** IE5 — Claim Traceability
- **Original verification method:** Test; Inspection

### Test Objective

Demonstrate that every identified claim receives a non-empty identifier and that identifiers are unique within the scope approved by the IE↔Integration contract.

This test does not independently measure claim recall and does not require the evaluator to identify claims not included in the approved fixture oracle.

### Preconditions

1. The interface owners approve the claim-ID uniqueness scope, such as within one response or the tuple `(request_id, claim_id)`.
2. A reviewed immutable report contains at least two distinct checkable claims, and the execution must produce at least two actual distinct identified claim records before uniqueness is considered exercised.
3. The reviewed claim oracle identifies the distinct source passages without assuming that the synthetic output sample is correct.
4. The evaluator and fixture baselines are recorded.

### Test Input / Fixture

- **Planned fixture:** F-08, containing at least two independently reviewed checkable claims.
- **Required input identifiers:** `request_id` and `snapshot_id` from the approved input contract.
- **Required result information:** each identified claim's `claim_id` and the correlation data required by the approved output contract.

### Test Procedure

1. Record the approved uniqueness scope, fixture hash, claim oracle, and evaluator baseline.
2. Submit F-08 to Input Evaluation.
3. Capture all identified claim records.
4. Confirm each claim record has a non-empty identifier.
5. Construct the uniqueness key exactly as defined by the approved contract.
6. Check the keys for collisions within the approved scope.
7. Inspect whether each identifier remains associated with one distinguishable claim record and source passage.
8. If the run produces fewer than two actual identified claim records, record this scenario as **Inconclusive / Not Exercised**, not Pass. Missing extraction belongs to IE4 or a separate extraction test and must not be silently converted into an IE5 uniqueness pass or failure.

### Expected Result

- Every identified claim has a non-empty identifier.
- No two distinct identified claims share the same uniqueness key within the contract-defined scope.
- Each identifier remains associated with one claim and its source information.
- At least two actual distinct identified claim records are present, preventing a vacuous uniqueness pass.

### Pass / Fail Condition

Pass if at least two actual distinct identified claim records are present, all have non-empty IDs, and the contract-defined uniqueness keys contain no collision.

Fail if an exercised run contains at least two actual claims and an ID is missing, two distinct claims collide within the approved scope, or an identifier cannot be associated with one distinguishable claim record. A 0–1 claim run is Inconclusive / Not Exercised rather than Pass.

### Verification Method

**Test** for uniqueness plus **Inspection** of ID-to-claim/source associations, consistent with IE5's original method.

### Dependencies / Blockers

- OI-8/claim ID uniqueness scope is not approved.
- F-08 and its human-reviewed claim oracle do not yet exist.
- The current output JSON is a synthetic structural example, not proof of real identifier behavior.

### Test Design Status

**Blocked.** The test specification can be reviewed, but RED must wait for the uniqueness scope and fixture.

---

## 8. IE5-T02 — Exact Claim Text Preservation

### Test ID / Requirement ID

- **Test ID:** IE5-T02
- **Requirement:** IE5 — Claim Traceability
- **Original verification method:** Test; Inspection

### Test Objective

Demonstrate that each identified `claim_text` preserves the exact wording of its originating report passage and can be located unambiguously in the immutable title or raw body.

### Preconditions

1. An immutable reviewed report contains checkable claims in the title and/or raw body.
2. The fixture includes punctuation, Unicode text, whitespace, or repeated wording sufficient to expose accidental paraphrasing or normalization.
3. Human reviewers approve the expected exact claim substrings and their occurrences.
4. For Gate 2, the current IE–Integration draft and Integration prototype establish the provisional rule `source.quote == claim_text`. It remains in force until both interface owners approve a different representation.

### Test Input / Fixture

- **Planned fixture:** F-08 or a dedicated immutable Unicode/multi-occurrence claim fixture.
- **Reference fields:** original `title`, `raw_body`, `snapshot_id`, and fixture hash.
- **Expected claim records:** reviewed exact text substrings and source occurrences.

### Test Procedure

1. Record the immutable input text, fixture hash, expected exact substrings, and expected occurrences.
2. Submit the fixture to the actual evaluator.
3. For each identified claim, read `claim_text` and its source reference.
4. Resolve the source reference against the same immutable title/raw body.
5. Compare `claim_text` with the referenced source passage as Unicode text without normalization. Confirm that the declared source type (`title` or `raw_body`) is correct.
6. For repeated wording, confirm the locator selects the correct occurrence and context.
7. Confirm that `source.quote == claim_text` exactly under the provisional Gate 2 rule and that the quotation resolves to the declared title/body occurrence and section/line range when one is supplied.
8. Record any paraphrase, punctuation replacement, whitespace normalization, inferred wording, source mismatch, or occurrence mismatch.
9. If the run produces no actual identified claim, record the scenario as **Inconclusive / Not Exercised**, not Pass.

### Expected Result

- `claim_text` is an exact Unicode text substring of the immutable title or raw body.
- `source.quote == claim_text` under the provisional Gate 2 rule; the declared source type is correct; and the locator points to the same immutable occurrence.
- The evaluator does not paraphrase, replace punctuation, normalize whitespace, or add inferred words unless a later approved contract explicitly permits that behavior.
- At least one actual identified claim exercises the preservation assertion.

### Pass / Fail Condition

Pass if at least one actual identified claim is present; every identified claim's text exactly matches a substring in the referenced source occurrence; every `source.quote` exactly equals its `claim_text`; and every source locator resolves unambiguously.

Fail if an exercised claim is paraphrased, normalized without approval, inferred, associated with the wrong source/occurrence, not found in the immutable report text, or has `source.quote != claim_text`. An empty claim list is Inconclusive / Not Exercised, not Pass.

### Verification Method

**Test** for exact comparisons plus **Inspection** of repeated/ambiguous occurrences.

### Dependencies / Blockers

- The required immutable multi-claim Unicode fixture and oracle do not yet exist.
- This equality rule is provisional because the interface draft is not yet formally approved. A different representation requires explicit approval by both interface owners and a reviewed revision of this test.

### Test Design Status

**Needs Fixture.** The comparison rule is reviewable now; RED waits for the approved fixture.

---

## 9. IE5-T03 — Claim Source, Project, Context, and Version Traceability

### Test ID / Requirement ID

- **Test ID:** IE5-T03
- **Requirement:** IE5 — Claim Traceability
- **Original verification method:** Test; Inspection

### Test Objective

Demonstrate that, using only information exposed by Input Evaluation together with the agreed immutable input snapshot, an independent reviewer can trace each identified claim to:

1. its originating report;
2. its project;
3. its exact source passage;
4. the relevant report context; and
5. every applicable project version explicitly named in the report.

The test checks traceability, not whether the claim is true.

### Preconditions

1. The IE output contract identifies the approved report-correlation fields and source-reference representation.
2. The contract resolves whether `repository`, `issue_number`, and `issue_url` may be null for pasted/uploaded reports and how project identity is represented in that case.
3. A reviewed GitHub-shaped fixture contains at least one checkable claim, non-null known project metadata, an exact source passage, relevant context, and an explicitly named project version.
4. The reviewer is not allowed to rely on hidden evaluator state or the synthetic output sample.

### Test Input / Fixture

- **Planned first fixture:** F-08/F-09 or a dedicated GitHub-shaped immutable report containing non-null repository metadata and an explicit version such as `2.3.1`. Pasted/uploaded source behavior remains a separate blocked policy case.
- **Input-side fields expected to support traceability, subject to contract approval:**
  - `request_id`;
  - `snapshot_id`;
  - `repository`;
  - `issue_number` and/or `issue_url` when applicable;
  - `title` and `raw_body`;
  - `sections[].section_id` and `source_lines` when available.
- **Output-side fields expected to support traceability, subject to contract approval:**
  - `claim_id`;
  - `claim_text`;
  - `source.basis`, `source.source`, `source.section_id`, `source.lines`, and `source.quote` or their approved equivalents;
  - `relevant_context`;
  - `named_project_versions`;
  - report/request/snapshot correlation at the containing result boundary.

### Test Procedure

1. Record the fixture, immutable snapshot/hash, project identity, reviewed claim passage, relevant context, and explicitly named version oracle.
2. Submit the fixture to the actual evaluator.
3. Resolve the approved correlation chain: `IE output request_id/snapshot_id → Integration-held immutable snapshot → repository/issue metadata and title/raw_body → claim source locator → relevant_context/named_project_versions`.
4. Give the captured output and only the contract-authorized snapshot/reference material to an independent reviewer.
5. Ask the reviewer to identify the originating report and project through that chain rather than by opening an unlinked fixture directly.
6. Resolve the claim's source locator and compare it with the exact source passage.
7. Confirm that `relevant_context` is associated with the correct claim and report location.
8. Compare `named_project_versions` with versions explicitly named and applicable to the claim; do not accept invented versions.
9. Confirm that at least one actual identified claim exercises the named-version branch; otherwise record the scenario as Inconclusive / Not Exercised for the full IE5-T03 case.
10. As a **supporting test-harness negative control**, deliberately pair a copied output with a mismatched snapshot and confirm that the traceability checker rejects the join. This guard does not replace the real positive IE run.
11. Record every missing, ambiguous, or mismatched traceability link.

### Expected Result

- The claim can be correlated to one originating report/snapshot and one project under the approved contract.
- The correlation is demonstrated through the approved output key and saved snapshot, not by hidden evaluator state or direct access to an unlinked fixture.
- Its source reference resolves to the correct exact passage.
- Its relevant context is sufficient to distinguish the claim and understand the referenced passage without hidden state.
- Every applicable explicitly named project version is preserved.
- No version absent from the report is inferred into the claim record.
- At least one actual identified claim with an explicit applicable named version exercises the full traceability path.

### Pass / Fail Condition

Pass if at least one actual identified claim with an explicit named version is present and an independent reviewer can use only the approved exposed correlation chain to locate the correct report, project, exact passage, relevant context, and applicable explicitly named version for every identified claim in the fixture.

Fail if an exercised claim lacks a required traceability element, points to the wrong report/project/passage, depends on hidden state, loses an applicable named version, or introduces an unmentioned version. A run with no actual claim or no exercised named-version branch is Inconclusive / Not Exercised, not Pass.

### Verification Method

**Test** of field/link resolution plus independent **Inspection** using only approved exposed information.

### Dependencies / Blockers

- The current interface agreement primarily defines Integration→IE input and does not approve the complete IE output traceability contract.
- D-02/nullable repository and GitHub metadata behavior remains unresolved for pasted/uploaded inputs.
- The reviewed claim/version fixture does not yet exist.
- The Integration output sample is synthetic and cannot serve as actual IE traceability evidence.

### Test Design Status

**Blocked.** The conceptual test is ready for review, but the output contract and fixture must be approved before RED.

---

---

## 4. Open decisions before TDD and proposed solutions

| Priority | Open issue | Relevant tests | Proposed resolution / decision owner | What can proceed now? |
|---|---|---|---|---|
| 1 | **Freeze criteria revision (E4)** | IE1-T01, IE3-T01/T04, IE11-T01 | Julian + Lurui jointly select an immutable commit/path; derive expected criterion IDs independently of evaluator output; store revision in test-run metadata. | IE1 and IE11 RED harness can start after human design/fixture approval and baseline freeze. |
| 1 | **Choose shared repository baseline** | All | Review current `integration-prototype` or approved merge commit with both humans; freeze full SHA; branch for IE tests/code and document ownership. | Independent utility/assertion tests need not wait for all interface issues. |
| 1 | **Confirm accepted input and metadata (D-01/D-02)** | IE8-T01, IE5-T03, IE7 | Ask Integration owner to approve or revise proposed `body_source=current` fallback/warning and nullable `repository`/issue metadata for paste/upload. Current full draft proposes behavior but is **not approved**. | GitHub-shaped fixtures with populated metadata may be drafted; do not call them contract-approved. |
| 1 | **Fix IE8 invalid-input entrypoint (D-03)** | IE8-T03 | Integration and IE owners define raw JSON/Pydantic validation owner, exception handling, and externally observable non-normal response; create one-field-missing payloads. | Checker can be specified; interface RED held pending decision. |
| 1 | **Define IE claim handoff and OI-7/8** | IE5-T01/T03, IE7-T01/T02/T04 | IE + Integration + CI agree claim-ID uniqueness scope, IE `identified_claims` mapping, how Integration constructs `CIRequest`, required context, and exactly-once semantics. Existing Integration prototype is evidence of a proposal, not an approved contract. | Prepare claim fixtures and checker logic without assuming a final transport. |
| 1 | **Confirm or revise provisional quote rule** | IE5-T02, IE5-T03 | Use `source.quote == claim_text` for Gate 2. Both interface owners must explicitly approve it in the final agreement or jointly approve a different representation and revise the tests. | Fixture and RED test may use equality as a documented provisional assumption; this does not constitute final interface approval. |
| 2 | **Build and approve fixtures/oracles** | IE2, IE3, IE5, IE7, IE9 | Julian + Lurui create synthetic immutable JSON; record SHA-256 and pre-run expected results; jointly review missing-info M vs N/A/U, no-claim, multi-claim, Unicode, full-reporter-record inventory. | Can be done in parallel with contract questions. |
| 2 | **Choose error/failure injection strategy** | IE3-T03 | Determine real model/architecture dependency; independently predeclare `A_expected` and expected reason codes BEFORE run; derive `A_actual` only from the captured output. Full shared-model failure might affect many criteria. | Keep this test Blocked until reliable injection is defined. |
| 2 | **Inventory storage/privacy surfaces** | IE9-T01/T02 | Julian enumerates IE-owned logs, cache, state, telemetry, external logs (where applicable) and human reviewer signs inventory; construct synthetic multi-report scenarios. | IE9-T02 test design can be approved first; inspection executed after code exists. |
| 2 | **Model provenance strategy** | IE11-T02 | Determine if MVP calls an external model. If yes, record independent call ledger; if none, run IE11-T03 `external_models=[]` instead and revise P0 scope by human decision. | Version-trace utility can be tested independently. |

### Suggested first RED candidate

**IE1-T01** (owner Lurui) is the agreed first TDD candidate: one finding per pinned criterion with the matching version, an independently pinned criteria revision, and an approved structurally valid F-01 fixture with expected results. Before RED, Julian and Lurui must: **(1)** pin the immutable C1–C7 criteria revision; **(2)** approve F-01 and its expected results independently of evaluator output; **(3)** freeze a shared Git commit SHA; and **(4)** record human approval for IE1-T01 in Section 5. A real evaluator output is not a prerequisite to writing the RED test; the absence of conforming output is what the initial failing test is intended to expose. Do **not** wait for all 18 items to be unblocked.

## 5. Human decisions / sign-off (to be completed)

### 5.1 Document-level design approval

By signing below, each owner confirms that the 18 P0 test **designs** are an acceptable shared baseline. This approval does **not** assert that fixtures, interfaces, implementation, execution, or requirement verification are complete.

| Human owner | Decision | Date | Signature / recorded approval reference |
|---|---|---|---|
| Julian | Pending formal sign-off | — | — |
| Lurui | Pending formal sign-off | — | — |

**Freeze rule:** After both rows record `Approved`, rename this document to `IE_18_P0_Test_Design_Baseline_v1_2026-11-17.md`. Subsequent design changes require a new reviewed revision; do not silently edit the frozen baseline.

### 5.2 Per-test execution readiness

The table below is intentionally separate from design approval. A test may have an approved design while its fixture, contract, oracle, implementation, or RED authorization remains pending.

| Test ID | Julian decision / date | Lurui decision / date | Fixture and contract readiness | Authorization to start RED |
|---|---|---|---|---|
| IE1-T01 | Pending | Pending | Pending or Blocked | No |
| IE2-T01 | Pending | Pending | Pending or Blocked | No |
| IE3-T01 | Pending | Pending | Pending or Blocked | No |
| IE3-T03 | Pending | Pending | Pending or Blocked | No |
| IE3-T04 | Pending | Pending | Pending or Blocked | No |
| IE5-T01 | Pending | Pending | Pending or Blocked | No |
| IE5-T02 | Pending | Pending | Pending or Blocked | No |
| IE5-T03 | Pending | Pending | Pending or Blocked | No |
| IE6-T03 | Pending | Pending | Pending or Blocked | No |
| IE7-T01 | Pending | Pending | Pending or Blocked | No |
| IE7-T02 | Pending | Pending | Pending or Blocked | No |
| IE7-T04 | Pending | Pending | Pending or Blocked | No |
| IE8-T01 | Pending | Pending | Pending or Blocked | No |
| IE8-T03 | Pending | Pending | Pending or Blocked | No |
| IE9-T01 | Pending | Pending | Pending or Blocked | No |
| IE9-T02 | Pending | Pending | Pending or Blocked | No |
| IE11-T01 | Pending | Pending | Pending or Blocked | No |
| IE11-T02 | Pending | Pending | Pending or Blocked | No |

### 5.3 IE1-T01 first RED authorization gate

| Entry condition | Required evidence | Owner(s) | Status |
|---|---|---|---|
| Pinned C1–C7 criteria revision | Immutable path/commit and independently extracted expected criterion IDs | Julian + Lurui | Pending |
| Approved F-01 fixture | Immutable fixture/hash plus human-approved expected structural results | Julian + Lurui | Pending |
| Shared Git baseline | Full commit SHA for the code from which the RED branch is created | Julian + Lurui | Pending |
| IE1-T01 design approval | Both human decisions recorded above | Julian + Lurui | Pending |
| Explicit RED authorization | Written `Authorized` decision with date and branch/test owner | Julian + Lurui | No |

**Start rule:** Begin IE1-T01 RED only when all five rows are complete. Preserve the initial failing output as RED evidence. Do not interpret authorization to write/run RED as a claim that IE1 is verified.

## 6. Source documents and revision control

- `IE1-IE11_Requirements_to_Test_Design_v3_2026-11-17.md` (original 48-test design proposal, includes these 18 P0 IDs).
- `JULIAN_11_P0_FEEDBACK_RECONCILIATION_2026-11-17.md` (Julian 11 proposed reconciled assertions).
- `LURUI_7_P0_TEST_DESIGN(3).md` (Lurui 7 revised specifications and their pending human reconciliation record).
- `IE_P0_Cross_Review_Tracker_2026-11-17.csv` (early tracker; statuses must be updated to match these revisions before use as an approval register).
- Original IE1–IE11 requirements, branch `Input-evaluation`, at `documentation/System Requirement/input_system-requirements_final_Version.md`.
- Unapproved full IE↔Integration draft, branch `Input-evaluation`, at `documentation/Interface Agreemtn/input-evaluation-integration.md`.

**Versioning caveat:** This is a single collated draft for team review, **not** a replacement for the formally approved interface, historical claim labels (E10), evidence inspection sample (E11), or runtime verification report. Record every later change through review and revision control.
