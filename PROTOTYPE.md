# Integration Subsystem Prototype

A small, in-memory prototype of the **Integration** subsystem of the bug report evaluator. It takes a bug report (pasted, uploaded as `.md`/`.txt`, or fetched from a public GitHub issue URL), preserves and structures it, runs Input Evaluation, sends each identified claim to Claim Investigation, and returns the combined results to the maintainer as an HTML page or JSON.

Input Evaluation (IE) and Claim Investigation (CI) belong to other teams. Their real code is now in this repository (`CriterionEvaluator`, `Gate2ClaimInvestigator`), behind small interfaces; the **placeholders stay the default** and the real subsystems are switched on by configuration (see [Choosing the subsystems](#choosing-the-subsystems)). Their data formats are the other teams' drafts, not ours: the `IE...` classes in `integration/models.py` follow the IE draft v1, the `CI...` classes follow the CI draft 0.2 (provisional). Integration's own classes are `RawReport`, `StructuredReport`, `CIRequest` (proposed) and `MaintainerOutput`.

No database. With the default placeholders, the only network call is the optional GitHub issue fetch (stdlib `urllib`). The real Claim Investigation runs in replay mode (no model call); for an explicit versioned file claim it may read public GitHub metadata. Nothing is written to disk or logged.

## Layout

One folder per subsystem in `src/`. Each subsystem team owns its folder and puts its code there; each folder's README says how to connect.

```
src/
  integration/          Integration (ours): intake, routing, output, web page
    models.py           data formats: IE*/CI* follow the other teams' drafts, the rest are ours
    interfaces.py       the two plug-in points: InputEvaluator, ClaimInvestigator
    intake.py           receive and structure the report (INT-1, INT-2)
    route.py            check IE's answer, one CI call per claim (INT-4, INT-5, INT-7)
    assemble.py         build the maintainer output (INT-5 to INT-8)
    pipeline.py         runs the steps in order
    github.py           fetch one GitHub issue by URL
    web.py, templates/  the maintainer page and JSON API (INT-1, INT-6)
    __main__.py         `python -m integration` starts the server
    subsystems.py       picks placeholder or real IE/CI (BUGS26_IE, BUGS26_CI)
  input_evaluation/
    evaluator.py        the real Input Evaluation (CriterionEvaluator), IE team
    placeholder.py      Integration's stand-in, still the default
  claim_investigation/
    gate2.py, alpha.py  the real Claim Investigation (Gate2ClaimInvestigator), CI team
    placeholder.py      Integration's stand-in, still the default; investigates nothing
  ie_demo/              the IE team's local demo app
tests/                  test_int_N.py checks requirement INT-N; *_agreement.py check the interface agreements
  system/               system tests: the real IE, Integration and real CI as one system, offline
samples/                example bug reports to try by hand and used by the tests
```

## Run

Needs Python 3.10 or newer. From the repository root:

```
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows PowerShell
source .venv/bin/activate           # macOS / Linux
python -m pip install -e ".[dev]"
python -m pytest
python -m integration                # http://127.0.0.1:8000/  (access log is off, INT-9)
python -m integration --ie real --ci real   # the whole system with the real subsystems
```

Paste a report, upload one from `samples/`, or give a GitHub issue URL (exactly one source). `samples/issue-form-report.md` is a synthetic issue-form style report that works offline and shows the claims table with Claim Investigation rows. JSON is also available (on Windows use `curl.exe`, plain `curl` is a PowerShell alias):
`curl -F "file=@samples/good-report.md" http://127.0.0.1:8000/api/evaluate`.
The optional repository URL for pasted or uploaded reports must be `https://github.com/OWNER/REPO` and listed in `supported_repos.txt`.
Set `GITHUB_TOKEN` to raise GitHub's rate limit (optional).

**Supported repositories (INT-1, admin note):** GitHub issues are accepted only from the repositories in `src/integration/supported_repos.txt` (one `owner/repo` per line, `#` comments, case-insensitive). The maintainer sees "This repository is not supported yet". To support another, add a line and restart the server.

## Pipeline

```
paste / .md,.txt upload / GitHub issue URL                 integration/web.py (+ integration/github.py)
  -> intake.receive()            INT-1   RawReport: title + raw_body verbatim, request_id (the INT-7 key) and snapshot_id, GitHub metadata
  -> intake.structure()          INT-2   StructuredReport: IE-style sections (exact slices of raw_body, 1-based source_lines)
  -> intake.verify_structured()  INT-2   every value, line range and label must check out, else PreparationError (run stops)
  -> InputEvaluator.evaluate()   INT-3   one IEReportRecord (raw_body + sections) -> IEResult
  -> route.match_ie()            INT-5   request_id + snapshot_id must match, C1-C7 once each, else InputEvaluationError (502)
  -> route.to_investigation()    INT-4   one CIRequest per identified claim -> ClaimInvestigator.investigate() -> CIResult
  -> assemble.build_output()     INT-5..8  MaintainerOutput: the snapshot (IEReportRecord), IEResult and CIResults passed through unchanged, could_not_check
  -> HTML page / JSON            INT-6
```

**Routing (mechanical, per the IE draft):** one CI call per entry in `identified_claims`. CI is skipped, and the reason is shown under Could not check, when IE's `processing_status` is `invalid_input` or `failed`, `claim_extraction.status` is `not_performed`, or `no_checkable_claims` is true. IE's draft has no decision field, so there is none. A CI answer for another claim or request, or with zero or several findings for the claim, is a failure for that claim and is listed under Could not check.

**Structuring (`intake.structure`):** a section starts at a markdown heading or a bold label line (`**Expected:** text`). Markers inside ``` / ~~~ fences (closing fence: same character, at least as long) and inside `<!-- ... -->` comments are ignored. A bold label followed by text counts only if it has a colon, and bold counts only for known labels. `## Expected: it should save` keeps the text after the colon as the value. Headings are matched to the six IE concepts (`bug_description`, `steps_to_reproduce`, `expected_behavior`, `observed_behavior`, `environment_version`, `supporting_evidence`) by known aliases: exactly, as a whole-word prefix, or (multi-word aliases, plus `version`/`versions`) as a whole-word suffix, never as a mid-word substring. Any other heading is kept as a section with `recognition: "unrecognized"` and `semantic_concept: null`.
- `value` is the exact text under the heading, without the heading line. `provided` values have edge whitespace cut off (by moving the span); `blank` values keep the exact whitespace. `_No response_` and HTML comments are copied as they are; IE decides if they are useful.
- A report with no headings is free-form: `sections: []`, `extraction.mode: "free_form"`. Nothing is made up. Text before the first heading is not a section; it stays in `raw_body`.
- `source_lines` are 1-based, split on LF (a CRLF is one break). If no heading is recognised, `extraction.mode` is `unsupported_template` with one diagnostic (`no_headings_recognised`); the sections are still sent. Unrecognized headings are not maintainer gaps: IE reads the raw text, and `recognition` says what was not matched. The snapshot (the record sent to IE) is kept for the run and is in the output JSON (decision 0007).
- No issue template is known, so `field_id`, `required` and `template_id` are `null`, and `absent` is never sent. `body_source` is always `current` (the initial text is not available).
- Pasted and uploaded reports have no issue number, URL or timestamps; those stay `null` and are never made up ("pending IE Q3": the IE draft requires them). The title is the GitHub issue title, `""` otherwise.

**Evidence (R3):** IE evidence carries `source`, `section_id` and 1-based `lines`; the result page links the lines into the original report view. CI evidence carries `type`, `reference` and `explanation`. Integration does not extract code references or versions: finding claims is IE's job (the placeholder IE does it with a regex).

**Failures:** if Claim Investigation raises, the failure goes to could-not-check and the run continues. If Input Evaluation raises, or its answer does not match the request, the maintainer gets an error page (HTTP 502), never a fake result. `invalid_input`, `failed` and `partial` results are shown as a failure or with their limits, never as a complete evaluation.

**Transport:** in-process Python calls, provisional pending the IE transport decision (2026-11-24). No timeout is defined.

## Choosing the subsystems

The placeholders are the default. Each subsystem is chosen on its own, by environment variable or on the command line:

| Setting | Values | Default |
|---|---|---|
| `BUGS26_IE` / `--ie` | `placeholder`, `real` (`CriterionEvaluator`) | `placeholder` |
| `BUGS26_CI` / `--ci` | `placeholder`, `real` (`Gate2ClaimInvestigator`, replay mode) | `placeholder` |

An unknown value stops the server at start. Passing `evaluator=` or `investigator=` to `pipeline.run` always wins. The result page says which subsystems are placeholders.

**Known gap (gate 2):** the real IE identifies claims only as "Version X supports ..." and "The file at P says ...", while the real CI decides only "The file `P` exists." at one named version (plus two recorded cases). With both real subsystems every claim IE identifies therefore ends as `unable to assess`, with CI's reason.

**Claim bridge ([decision 0008](documentation/decisions/0008-integration-claim-bridge.md)):** Integration also routes sentences stated word for word in CI's form (``The file `P` exists.`` / ``does not exist.``) that IE did not identify, with the version from the report's own `Version:` / `Commit:` line. IE's result is not changed; these claims are in `integration_claims` and marked "Found by Integration" on the page.

**Demo (after Software Systems' fabricated-claim test):** start `python -m integration --ie real --ci real`, click **Demo: real file claim (requests)** and **Evaluate**: the claim is **Supported** with a link to the file at commit `0e322af`. Then **Demo: fabricated file claim (requests)**: the fake file name is **Unable to assess** (GitHub HTTP 404), never supported. The real file works offline (CI's recorded metadata); the fabricated one needs internet to reach GitHub. `tests/system/test_known_gaps.py` records this as a strict expected failure; `tests/system/test_ci_outcomes.py` shows all four outcomes reaching the maintainer when the claim is in a form CI decides.

## System tests

`python -m pytest tests/system` runs the real IE, Integration and the real CI together, with outgoing network connections refused and recorded:

| File | Checks |
|---|---|
| `test_selection.py` | placeholder default, per-subsystem choice by env/CLI, injection, page note |
| `test_end_to_end.py` | every sample report end to end: complete result, IDs across both interfaces, no claim lost, claims passed verbatim, reproducible, JSON round trip, CI and IE failures contained, web API/page; TensorFlow #129799 matches the CI team's recorded run |
| `test_ci_outcomes.py` | supported, unsupported, partially supported and unable to assess reach the maintainer (API and page) |
| `test_bridge.py` | the claim bridge: real file claim supported with commit evidence, fabricated one never supported, IE result unchanged, no rewording, no version guessing, demo buttons |
| `test_known_gaps.py` | the IE/CI claim-form gap above, as strict expected failures |

## Plugging in your subsystem

1. Implement `InputEvaluator` or `ClaimInvestigator` from `src/integration/interfaces.py` (one method each).
2. Take and return the models from `integration/models.py` (the `IE...` or `CI...` classes; unknown fields are rejected).
3. Try it: `pipeline.run(text, "paste", evaluator=MyIE(), investigator=MyCI())`.
4. Make it selectable in `integration/subsystems.py` (as `real` is for IE and CI), and add it to `tests/system/`.
5. Run `pytest`. The interface agreements in `documentation/interfaces/` list the tests to re-run against your code.

**Could not check (R4):** IE `unevaluated_criteria` with reasons, `U` ratings, a non-`completed` processing status, an incomplete claim extraction with its reason, IE error diagnostics, CI `partially supported` and `unable to assess` and limitations, and Integration-level failures (skipped or failed CI calls). The maintainer page shows them in one list.

## Glossary of design IDs

The IDs below come from the team's SYSEN 5100 design compendium (HW7), which is not in this repository.

| ID | Meaning |
|---|---|
| IF02 | Integration to IE: the prepared report (fields in a consistent structure, original text, source links). |
| IF03 | Integration to IE: preparation issues (missing fields, problems). No guessed content. |
| IF04 | IE to Integration: quality assessment, sufficiency, missing information, limits. |
| IF05 | IE to Integration: checkable claims, each with its location in the original report. |
| IF06 | Integration to CI: report, claims, evaluation context, source links. |
| IF07 | CI to Integration: a finding per claim, with evidence and source links. |
| IF08 | CI to Integration: limits or failures, with reasons. Findings for other claims are kept. |
| IF11 | Design input from IE: required report fields and sufficiency rules. |
| IF12 | Design input from CI: claim and evidence fields. |
| BRE-DR.11 | Old routing rule (send to CI only when the report is sufficient AND there is a claim). Replaced by the mechanical rule above; the IE draft has no decision field. |

## Traceability

| Req | Implemented in | Test |
|---|---|---|
| INT-1 receive reports (paste, upload, GitHub) | `intake.receive`, `integration/github.py`, `integration/web.py` | `tests/test_int_1.py`, `tests/test_web.py` |
| INT-2 preserve and structure | `intake.receive` (verbatim), `intake.structure`, `intake.verify_structured` | `tests/test_int_2.py` |
| INT-3 send both versions to IE | `pipeline.run`, `intake.to_record`, `InputEvaluator` protocol | `tests/test_int_3.py` |
| INT-4 requests + context to CI | `route.to_investigation`, `ClaimInvestigator` protocol | `tests/test_int_4.py` |
| INT-5 collect findings | `route.match_ie`, `assemble.build_output` | `tests/test_int_5.py` |
| INT-6 output to maintainer | `assemble.build_output`, `integration/web.py`, templates | `tests/test_int_6.py`, `tests/test_web.py` |
| INT-7 reports linked to findings | `request_id`/`snapshot_id` matching, `claim_id` on CI results; `route`/`assemble` reject mismatches | `tests/test_int_7.py`, `tests/test_int_4.py` |
| INT-8 evidence unchanged | `IEResult` and `CIResult` objects are placed in the output as received | `tests/test_int_8.py` |
| INT-9 no reporter linking | no identity field in any model; GitHub `user` etc. dropped; no storage; no logging; access log off | `tests/test_int_9.py` |
| R4 state what was not checked | `assemble.could_not_check` | `tests/test_int_6.py`, `tests/test_int_4.py` |

## Placeholders / not done

- The placeholders below are the default until the team decides to switch (see [Choosing the subsystems](#choosing-the-subsystems)).
- `src/input_evaluation/placeholder.py`: rates a criterion `P` (with a quotation) when a section for it has content, and otherwise leaves it unevaluated (`unsupported_content`): a missing heading does not mean missing information, so it never says `M`. C6 and C7 are always unevaluated (`dependency_unavailable`), so the status is `partial`. It finds claims by regex and pins the criteria version `git:b1820e5:documentation/bug-report-quality-criteria.md`. Its findings are labelled `[PLACEHOLDER ...]`, and the page says Input Evaluation is a placeholder.
- `src/claim_investigation/placeholder.py`: raises "Claim Investigation not connected" and invents no outcome, so every claim is listed under Could not check as not investigated. The page says Claim Investigation is a placeholder.
- `intake.structure` is rule-based and will miss unusual formats; unmatched headings stay visible as `unrecognized` sections, nothing is guessed.
- GitHub fetch handles one issue by URL only (no webhooks, no listing, no comments). The GitHub call runs in the server's threadpool (endpoints are plain `def`) and is not cached. Owner/repo must be ASCII, `.`/`..` are refused.
- JSON download on the result page is a `data:` link, so nothing is kept on the server.
- Open questions to the IE and CI teams are in the two files under `documentation/interfaces/`.
