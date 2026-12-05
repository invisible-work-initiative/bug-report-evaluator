# Input Evaluation

Owners: Julian, Lurui (`#bugs26-evaluators`).

Requirements and current verification: [IE document index](../../documentation/requirements/README.md#input-evaluation).

`CriterionEvaluator` in [`evaluator.py`](evaluator.py) implements the Integration `InputEvaluator` interface
([../integration/interfaces.py](../integration/interfaces.py)). It takes an `IEReportRecord` and returns an `IEResult`
with C1–C7 findings, exact evidence lines, identified claims and diagnostics. It makes no network or model calls and
stores nothing. `placeholder.py` is Integration's original stand-in and is still the team default in
`integration/pipeline.py`. This draft does **not** switch that default.

## Local demo (December 7 runnable draft)

From a fresh checkout or source archive, use the single entry point (see the repository [README](../../README.md)):

```bash
python3 run_ie_demo.py                 # sets up .venv-ie-demo/ once from requirements/ie-demo.lock.txt, starts, opens the browser; Ctrl+C stops
```

Developers with an existing environment can still start it directly: `.venv/bin/python -m ie_demo [--port 8011]`.

Open **http://127.0.0.1:8010/**. Every page header (and `GET /health`) shows what is running: the real `CriterionEvaluator` and its version,
with Claim Investigation as a **placeholder**. The demo:

- sends pasted or uploaded text (`.md`/`.txt`, up to 200 KB, optional title) through the existing
  `integration.pipeline.run`, with `evaluator=CriterionEvaluator()` and `investigator=PlaceholderClaimInvestigator()`
  injected;
- shows the C1–C7 findings with the evidence quote and source line, which link to the numbered original text;
- shows the identified claims, the claim-extraction status and the "could not check" list;
- offers Download JSON. `POST /api/evaluate` returns the same output as JSON, and `GET /health` returns the identity;
- keeps localhost only, no storage, no access log, and **GitHub links disabled**.

Code lives in [`../ie_demo/`](../ie_demo/), a separate wrapper package, so the evaluator package itself stays I/O-free.

### Examples (buttons on the start page; files in `src/ie_demo/samples/`)

| Example | Source | What you should see |
|---|---|---|
| Synthetic: complete template | synthetic WO-028 control text | Evaluation completed: C1–C7 Present with quoted lines. One claim is identified and marked **Not checked**. |
| Real: tensorflow#129799 snapshot | public issue body (WO-029 snapshot; current body) | Partial evaluation: C5 is not evaluated (`unsupported_content`); C1–C4, C6 and C7 are Present; claim extraction is partial, and one exact claim (the title) is shown as not checked. |
| Synthetic: no checkable claim | synthetic WO-028 control text | Evaluation completed. Claim extraction completed with **no checkable claim**, a defined outcome. C2, C3 and C6 are Missing with an absence check. |

Invalid input, such as empty text or a GitHub link, shows a "Could not check this report" page (HTTP 400). The examples
illustrate behaviour only; they do not establish real-world coverage.

### Two-minute demo script

1. Run the start command, open the page and show the header naming the real `CriterionEvaluator` and the placeholder Claim
   Investigation.
2. Click **Synthetic: complete template**, then **Evaluate**. Point to a Present finding, click its line link, and show
   the highlighted original line. Show the claim row marked **Not checked**.
3. Go back, click **Real: tensorflow#129799 snapshot**, then **Evaluate**. Show the partial banner, the "Not evaluated"
   group with its reasons, and the claim-extraction line saying the extraction is partial.
4. Click **Synthetic: no checkable claim**. Show "No checkable claim was found (claim extraction completed)".
5. Submit an empty form and show the graceful error.

## Current limitations (honest draft state)

- **Claim Investigation is a placeholder.** No claim is checked, and none is presented as checked.
- **Real-report coverage is not formally accepted.** An earlier 20-report AI-reference diagnostic (WO-029)
  concluded 35 of 140 criterion cells and identified 4 of 62 internal claims. Those are historical
  diagnostic results, not a quality measurement for this delivered revision. Partial and not-evaluated
  results remain supported outcomes.
- No formal quality verification (human-labelled gold, IE4 ≥ 80% recall) has been done; that work is deferred, not
  waived.
- The demo uses the current body of any issue it is given; initial submissions are not recovered.
- `src/ie_demo` templates and samples are read from the source tree. An editable install (`pip install -e .`, as in
  this repo's `.venv`) is required; a built wheel would need package-data entries.

## Gate 2 readiness checklist (IE side only)

| Item | State |
|---|---|
| IE evaluator runs locally through the existing pipeline (demo) | ready (draft) |
| Evidence lines resolve to the submitted text | ready (tested) |
| Claim Investigation connected | **not connected**: placeholder (other team) |
| IE as the team default in `integration/pipeline.py` | **not switched**: needs an Integration decision |
| Owner-agreed interfaces / real CI handoff | **open**: not covered by this demo |
| Formal quality acceptance (human gold, IE4 80%) | **open**: deferred |
| Publication / merge to `main` | **not done**: needs team approval |
