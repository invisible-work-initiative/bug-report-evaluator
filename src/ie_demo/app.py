"""Input Evaluation local demo app (WO-030 revision 2, APR-DRAFT-2026-11-29-01).

An IE-owned, localhost-only wrapper around the EXISTING Integration pipeline. It injects the real
`input_evaluation.evaluator.CriterionEvaluator` and the existing `PlaceholderClaimInvestigator` through the documented
`pipeline.run(..., evaluator=..., investigator=...)` seam. It does not change Integration's default app
(`python -m integration` still uses the placeholder evaluator), its interfaces, schemas or CI code, and it does not
monkeypatch or fake any result. Claim Investigation is a placeholder here: every identified claim is shown as NOT
CHECKED. Reports stay in memory; nothing is stored or logged. GitHub-link fetching is disabled in this demo (paste or
upload only) so the demo never fetches reports.
"""
import json
import re
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from claim_investigation.placeholder import PlaceholderClaimInvestigator
from input_evaluation.evaluator import EVALUATOR_VERSION, CriterionEvaluator
from integration import pipeline, web
from integration.intake import InputEvaluationError
from integration.models import CRITERIA

HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "samples"
MAX_BYTES = web.MAX_BYTES
MAX_REQUEST = web.MAX_REQUEST


def identity() -> dict:
    """What this demo actually runs (shown on every page and at /health)."""
    return {"input_evaluation": "CriterionEvaluator (real Input Evaluation)",
            "input_evaluation_version": EVALUATOR_VERSION.split(" (")[0],
            "input_evaluation_placeholder": False,
            "claim_investigation": "PlaceholderClaimInvestigator (NOT connected: claims are not checked)",
            "claim_investigation_placeholder": True,
            "integration_pipeline": "integration.pipeline.run (existing, unchanged)",
            "github_fetch": "disabled in this demo"}


RATING_NAMES = {"P": "Present", "M": "Missing or insufficient", "U": "Unclear", "N/A": "Not applicable"}
# Top summary box -> the criterion whose conclusion it must agree with, and the section concept it may quote.
SUMMARY_SOURCES = {"expected": ("C3", "expected_behavior", "an expected outcome"),
                   "observed": ("C4", "observed_behavior", "what actually happened")}


def _finding(output, criterion_id):
    return next((f for f in output.ie.criterion_findings if f.criterion_id == criterion_id), None)


def _inside(evidence, section) -> bool:
    lines, span = evidence.lines, section.source_lines
    return bool(evidence.source == "raw_body" and lines and span and span.start <= lines.start <= span.end)


def summary_box(output, which: str) -> dict:
    """Display-only summary for the top Expected / What happened boxes (WO-030 display correction).

    The box is driven by the evaluator's own C3/C4 conclusion, never by section recognition alone:
    * Present: an actual excerpt. The recognized section is quoted only when the evaluator's evidence lies inside it;
      otherwise the evaluator's cited quotations are shown. Every other cited location is listed, not dropped.
    * Missing / Unclear / Not applicable: the evaluator's own conclusion and explanation. Only a Missing rating, which
      is the evaluator's absence conclusion, may say the information is absent.
    * Not evaluated / rejected / failed: 'not determined'. A missing section never implies the report lacks it.
    Nothing here changes the returned evaluation."""
    cid, concept, what = SUMMARY_SOURCES[which]
    box = {"criterion": cid, "what": what, "section": None, "excerpts": [], "others": [], "explanation": ""}
    ie = output.ie
    section = next((s for s in output.record.sections if s.semantic_concept == concept
                    and s.recognition == "recognized" and s.status == "provided"), None)
    if ie.processing_status in ("invalid_input", "failed"):
        return {**box, "state": "not_run"}
    f = _finding(output, cid)
    if f is None or not f.rating:
        reason = f.unevaluated_reason.code if f is not None and f.unevaluated_reason else "not evaluated"
        return {**box, "state": "unevaluated", "reason": reason, "section": section,
                "explanation": f.explanation if f is not None else ""}
    quotes = [e for e in f.evidence if e.basis == "quotation" and e.quote]
    box.update(rating=f.rating, rating_name=RATING_NAMES.get(f.rating, f.rating), explanation=f.explanation)
    if f.rating == "P":
        if section is not None and any(_inside(e, section) for e in quotes):
            return {**box, "state": "present", "section": section,
                    "others": [e for e in quotes if not _inside(e, section)]}
        return {**box, "state": "present", "excerpts": quotes}
    if f.rating == "M":
        return {**box, "state": "missing", "section": section}
    return {**box, "state": "unclear" if f.rating == "U" else "not_applicable", "excerpts": quotes, "section": section}


def demo_gap_lines(output) -> list:
    """Reporter-facing 'Still needed' lines. Unlike integration.web.gap_lines, it only asks for reproduction steps
    when the evaluator itself concluded C2 Missing or Unclear (a missing recognized steps section alone is not a gap:
    C2 may accept reproduction from code or other content). Claim-extraction status (completed with no checkable
    claim, partial, not extracted) is not a request to the reporter; it is shown in the Claims section instead."""
    lines = []
    c2 = _finding(output, "C2")
    if output.ie.processing_status not in ("invalid_input", "failed") and c2 is not None:
        if c2.rating == "M":
            lines.append("Steps to reproduce: Input Evaluation rated C2 Missing or insufficient.")
        elif c2.rating == "U":
            lines.append("Steps to reproduce: Input Evaluation rated C2 Unclear.")
    return lines


_CRITERION_ITEM = re.compile(r"^(C[1-7]) not evaluated \((\w+)\): ")
_IE_ERROR_ITEM = re.compile(r"^Input Evaluation error (?P<code>\w+): (?P<msg>.*)$", re.S)
_UNEVALUATED_MSG = re.compile(r"^(C[1-7]) unevaluated: ")


def _abstained(output) -> set:
    return {f.criterion_id for f in output.ie.criterion_findings
            if not f.rating and f.unevaluated_reason and f.unevaluated_reason.code == "unsupported_content"}


def demo_limits(output) -> dict:
    """Display-only, de-duplicated view of output.could_not_check (REAL25 batch). The JSON is unchanged.
    * criteria: each criterion that abstained with unsupported_content, listed once; its reason is shown once, in the
      Not-evaluated table the line links to;
    * report: every other distinct limitation (a repeated copy of the same text is shown once);
    * errors: real failures (internal_error, invalid input, ...), never relabelled;
    * pending: checks a placeholder has not run (as integration.web.split_limits)."""
    abstained = _abstained(output)
    out = {"criteria": [], "report": [], "errors": [], "pending": []}
    plain = set()
    for item in output.could_not_check:
        low = item.lower()
        if "placeholder" in low or "notimplementederror" in low or "not connected" in low:
            out["pending"].append(item)
            continue
        m = _CRITERION_ITEM.match(item)
        if m and m.group(1) in abstained and m.group(2) == "unsupported_content":
            if m.group(1) not in out["criteria"]:
                out["criteria"].append(m.group(1))
            continue
        e = _IE_ERROR_ITEM.match(item)
        if e and e.group("code") == "unsupported_content":
            u = _UNEVALUATED_MSG.match(e.group("msg"))
            if (u and u.group(1) in abstained) or e.group("msg") in plain:
                continue  # the same abstention/limitation already listed above
            item = e.group("msg")
        elif e:
            out["errors"].append(item)
            continue
        if item not in plain:
            plain.add(item)
            out["report"].append(item)
    return out


def demo_diagnostics(output) -> list:
    """Display-only labels for ie.diagnostics (REAL25 batch): an unsupported_content abstention is an honest
    'Not evaluated' outcome, not an error. A criterion abstention already explained in the Not-evaluated table is not
    repeated. Every other diagnostic keeps its own severity. The JSON (severity "error") is unchanged."""
    abstained = _abstained(output)
    listed = set(demo_limits(output)["report"])
    out = []
    for d in output.ie.diagnostics:
        if d.code == "unsupported_content":
            u = _UNEVALUATED_MSG.match(d.message)
            if (u and u.group(1) in abstained) or d.message in listed:
                continue  # already shown once (Not-evaluated table or Could not check)
            out.append({"label": "Not evaluated", "cls": "NE", "code": d.code, "message": d.message})
        else:
            out.append({"label": d.severity, "cls": d.severity, "code": d.code, "message": d.message})
    return out


def load_samples() -> list:
    return json.loads((SAMPLES / "samples.json").read_text(encoding="utf-8"))


def _run(text: str, source: str, title: Optional[str]):
    return pipeline.run(text, source, None, title=title or None, evaluator=CriterionEvaluator(),
                        investigator=PlaceholderClaimInvestigator())


def create_app() -> FastAPI:
    app = FastAPI(title="Input Evaluation local demo (real IE, Claim Investigation placeholder)")
    templates = Jinja2Templates(directory=[str(HERE / "templates"), str(Path(web.__file__).parent / "templates")])
    templates.env.filters["short"] = web.short
    templates.env.globals.update(
        CRITERIA=CRITERIA, display_title=web.display_title, body_sections=web.body_sections,
        section_by_concept=web.section_by_concept, environment_line=web.environment_line, gap_lines=demo_gap_lines,
        summary_box=summary_box, split_limits=web.split_limits, demo_limits=demo_limits,
        demo_diagnostics=demo_diagnostics, DEMO=identity())

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        if request.url.path == "/evaluate":
            return templates.TemplateResponse(request, "error.html", {"message": exc.detail},
                                              status_code=exc.status_code)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    @app.middleware("http")
    async def limit_size(request: Request, call_next):
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > MAX_REQUEST:
            return await http_error(request, StarletteHTTPException(413, "Request is larger than 256 KB."))
        return await call_next(request)

    def evaluate_input(text: str, title: str, file: Optional[UploadFile], issue_url: str):
        if issue_url.strip():
            raise HTTPException(400, "GitHub links are disabled in the Input Evaluation local demo. Paste the report "
                                     "text or upload a .md/.txt file instead.")
        upload = b""
        if file is not None and file.filename:
            if not file.filename.lower().endswith((".md", ".txt")):
                raise HTTPException(400, "Only .md or .txt files are accepted.")
            upload = file.file.read(MAX_BYTES + 1)
        if bool(text.strip()) == bool(upload):
            raise HTTPException(400, "Provide exactly one of: pasted text or an uploaded .md/.txt file.")
        try:
            source = "paste"
            if upload:
                text, source = upload.decode("utf-8-sig"), "upload"
            if max(len(text.encode("utf-8")), len(upload)) > MAX_BYTES:
                raise HTTPException(413, "Report is larger than 200 KB.")
            return _run(text, source, title.strip())
        except InputEvaluationError as e:
            raise HTTPException(502, str(e)[:500])
        except ValueError as e:  # PreparationError, bad UTF-8, validation errors
            raise HTTPException(400, str(e)[:500])

    @app.get("/")
    def index(request: Request):
        return templates.TemplateResponse(request, "demo_index.html", {"samples": load_samples()})

    @app.get("/health")
    def health():
        return identity()

    @app.get("/samples/{name}")
    def sample_file(name: str):
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
            raise HTTPException(404)
        path = (SAMPLES / name).resolve()
        if path.parent != SAMPLES.resolve() or path.suffix.lower() not in {".md", ".txt"} or not path.is_file():
            raise HTTPException(404)
        return PlainTextResponse(path.read_text(encoding="utf-8"))

    @app.post("/evaluate")
    def evaluate(request: Request, text: str = Form(""), title: str = Form(""), issue_url: str = Form(""),
                 file: Optional[UploadFile] = File(None)):
        output = evaluate_input(text, title, file, issue_url)
        return templates.TemplateResponse(request, "demo_result.html", {"output": output, "issue_link": None})

    @app.post("/api/evaluate")
    def api_evaluate(text: str = Form(""), title: str = Form(""), issue_url: str = Form(""),
                     file: Optional[UploadFile] = File(None)):
        output = evaluate_input(text, title, file, issue_url)
        return {"demo": identity(), "output": json.loads(output.model_dump_json())}

    return app


app = create_app()
