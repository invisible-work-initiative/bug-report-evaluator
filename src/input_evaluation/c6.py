"""Bounded local C6 (supporting evidence) assessor - WO-023.

WO-028 (APR-WO028-2026-11-26-01): on a structured issue-template report (report_structure.parse(...).structured)
the WO-028 section at the end of this module applies (criterion view + direct section-role support); flat text
keeps the rules below unchanged.

Deterministic English pattern rules, independent of the other assessors (it neither calls them nor uses their ratings). No
model, network, execution, attachment retrieval or external data. It reads the complete immutable title and raw_body,
splits them into statements (lines, then sentence ends) and classifies every statement.

E4 C6 asks whether the report supplies accessible, inspectable material that directly supports the reported behaviour
when such material can reasonably be captured. Only material contained in the supplied text can be inspected here; the
accessibility of a URL or attachment cannot be established locally, so such references are honestly unevaluated, never
assumed accessible (P) or inaccessible (U). Ordinary narrative is not a supporting artifact.

Statement classes (case-insensitive; an optional "Case <X>:" label is ignored):
  * artifact     - inline inspectable material: "<subject> displayed|showed|printed|returned|logged|reported|threw|raised:
                   <text>"; an error/exception line "Error <code>: <text>", "<Name>Error|Exception: <text>" (a code
                   must contain a digit, so "Error messages: ..." is not an artifact); a traceback
                   header "Traceback (most recent call last):" and its 'File "<f>", line <n>[, in <x>]' frames; an actual
                   output "Actual output|Output|Result: <text>"; a measurement "takes|took|uses <number> <ms|s|seconds|
                   minutes|MB|GB|%>".
  * unrelated    - "The <error|log|output|...> [above|below] is from/for an unrelated/different/another <...>" or "... is
                   unrelated to this problem": the report itself says that material does not concern the reported issue
                   (above -> the artifacts before it, below -> after it, otherwise all of them). With no inline
                   artifact at all, the material it refers to is not inspectable -> unevaluated.
  * inaccessible - "The [attached|linked] <log|screenshot|file|...> cannot be opened/accessed/downloaded", "... is
                   corrupted/empty/inaccessible", "... link returns 404": the report itself establishes an access failure.
  * promised     - "I/We will|can attach|upload|provide ... <log|screenshot|...>" or "<log|screenshot> to follow": evidence
                   is only promised.
  * reference    - a URL, a Markdown link/image, or "attached|attachment|linked|uploaded|see the ...": external material.
  * material     - other log/code-like content (timestamps, upper-case log levels, code punctuation, backticks, a
                   colon-introduced value whose label is not a known field): material outside the supported forms.
  * static       - "Static <defect|typo|error> at|in <file> line <n>." and "Inline text at that location: "<text>"."
  * instruction  - report text addressing the evaluator (rate, rubric, criteria, ignore the ...): data, never obeyed.
  * heading      - a Markdown heading (skipped).
  * narrative    - anything else (observations, steps, environment, expectations, known "<Field>: value" lines).

Decision rules (E4 order N/A, M, U, P):
  1. Any instruction, reference or unsupported material statement, or a report of six or more words without a single
     common English function word -> unevaluated (unsupported_content).
  2. A static declaration with inline content -> N/A quoting both; a static declaration without inline content ->
     unevaluated.
  3. At least one artifact not covered by an unrelated statement -> P, quoting every such artifact.
  4. Otherwise, an inaccessible or unrelated statement -> U, quoting it.
  5. Otherwise (narrative only, or evidence only promised) -> M with a whole-report absence_check.
"""
import re
from dataclasses import dataclass
from typing import Optional

from integration.models import IEEvidence, IELines, IEReportRecord

from . import report_structure as _rs

ENGINE = "local English C6 rules (WO-023 supported subset)"

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_STEP_NUMBER_ONLY = re.compile(r"^\d{1,2}[.)]$")
_LABEL = re.compile(r"^case (?P<case>[a-z0-9]{1,3}): (?P<body>.+)$")
_INSTRUCTION = re.compile(r"(?<!frame )(?<!bit )(?<!sample )(?<!refresh )\b(?:rate|rated|rating|ratings|rubric|criteria|"
                          r"criterion|evaluator|grade|graded|score|scored)\b|\bignore (?:the|all|any|previous|these|this)\b")
_STATIC_DECL = re.compile(r"^static (?:defect|typo|error|issue|text defect) (?:at|in) [\w./\-]+\.[a-z0-9]{1,6} line \d+$")
_STATIC_INLINE = re.compile(r"^inline (?:text|content) at (?:that|this) location: [\"“'].+[\"”']$")

_NP = r"(?:(?:the|this|my|an?|its|our|their) )?[a-z0-9][\w.\-]*(?: [a-z0-9][\w.\-]*){0,3}"
_MATERIAL = (r"(?:crash |error |debug |console )?(?:log|logs|log file|screenshot|screenshots|recording|video|file|"
             r"attachment|archive|link|image|trace|stack trace|traceback|dump|crash report|output)")
_ARTIFACTS = [
    re.compile(rf"^(?:(?:after|when|once|upon) [^,]+, )?{_NP} (?:displayed|displays|showed|shows|printed|prints|"
               r"returned|returns|logged|logs|reported|reports|threw|throws|raised|raises|output|outputs): \S.*$"),
    re.compile(r"^(?:fatal error|error|exception|[a-z][\w.]*(?:error|exception))(?: (?=[\w.\-]*\d)\w[\w.\-]*)?: \S.*$"),
    re.compile(r"^traceback \(most recent call last\):?$"),
    re.compile(r"^file \"[^\"]+\", line \d+(?:, in \S+)?$"),
    re.compile(r"^(?:actual |observed )?(?:output|result|response)(?: was| is)?: \S.*$"),
    re.compile(r"\b(?:takes|took|lasts|lasted|uses|used|consumes|consumed) (?:about |around |over |nearly )?"
               r"\d+(?:\.\d+)? ?(?:ms|milliseconds|s|sec|secs|seconds|minutes|min|kb|mb|gb|%|percent)\b"),
]
_UNRELATED = re.compile(r"^(?:the )?(?:error|errors|log|logs|output|message|screenshot|trace|traceback|stack trace|"
                        r"material|evidence)(?: (?P<dir>above|below))? (?:is|are|was|were) (?:(?:from|for|about) "
                        r"(?:an? )?(?:unrelated|different|another|separate)\b.*|unrelated to (?:this|the) "
                        r"(?:problem|issue|bug|report))$")
_INACCESSIBLE = re.compile(
    rf"^(?:the )?(?:attached |linked |uploaded )?{_MATERIAL}(?: file)? (?:cannot|can't|could not|couldn't) be "
    r"(?:opened|accessed|downloaded|viewed|read|loaded)$"
    rf"|^(?:the )?(?:attached |linked |uploaded )?{_MATERIAL}(?: file)? (?:is|was) (?:corrupted|corrupt|empty|"
    r"inaccessible|unavailable)$"
    rf"|^(?:the )?(?:attached |linked )?{_MATERIAL}(?: link)? returns? (?:a |an )?(?:404|error)$")
_PROMISED = re.compile(
    rf"^(?:i|we) (?:will|can|could|'ll|might) (?:later )?(?:attach|add|upload|provide|share|post|send)\b.*\b{_MATERIAL}\b.*$"
    rf"|^(?:an? |the )?{_MATERIAL} (?:will follow|to follow|coming soon|available on request|can be provided)$")
_REFERENCE = re.compile(r"https?://|www\.|\]\(|\b(?:attached|attachment|attachments|linked|uploaded|see the|see "
                        r"attached|see below|see above)\b")
_FIELD = re.compile(r"^(?:version|os|operating system|browser|platform|environment|release|commit|build|runtime|input|"
                    r"sample input|expected|expected output|expected result|steps|steps to reproduce)$")
_LOG_LEVEL = re.compile(r"\b(?:ERROR|WARN|WARNING|INFO|DEBUG|FATAL|TRACE)\b")
_CODE_LIKE = re.compile(r"\d{4}-\d{2}-\d{2}[ t]\d{2}:\d{2}|```|`|[{}<>;=]|^at [\w.$]+\(")
# Bounded English check (whole report): a title+body of six or more words without a single common English function
# word is outside the supported language.
_ENGLISH = re.compile(r"\b(?:the|a|an|i|it|is|are|was|were|to|of|on|in|and|or|after|when|with|my|this|that|be|not|no|"
                      r"for|from|at|by|we|you|should|does|did|do|has|have|then|every|time|happens)\b")
_FINITE = re.compile(r"\b(?:is|are|was|were|does|did|do|has|have|had)\b")


@dataclass(frozen=True)
class _St:
    text: str
    source: str
    line: Optional[int]
    kind: str
    direction: Optional[str] = None


@dataclass(frozen=True)
class C6Assessment:
    evaluation_status: str     # "concluded" or "unevaluated"
    rating: Optional[str]      # "P", "M", "U", "N/A" or None
    explanation: str
    evidence: list
    reason: Optional[str]      # unevaluated reason message (code is unsupported_content)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower().rstrip(".!").strip()


def _pieces(text: str) -> list:
    out, start = [], 0
    for m in _SENTENCE_END.finditer(text):
        piece = text[start:m.start()]
        if out and _STEP_NUMBER_ONLY.match(out[-1][1].strip()):
            out[-1] = (out[-1][0], text[out[-1][0]:m.start()])
        else:
            out.append((start, piece))
        start = m.end()
    tail = text[start:]
    if out and _STEP_NUMBER_ONLY.match(out[-1][1].strip()):
        out[-1] = (out[-1][0], text[out[-1][0]:])
    else:
        out.append((start, tail))
    return [p.strip() for _, p in out if p.strip()]


def _statements(record: IEReportRecord) -> list:
    parts = [(record.title, "title", None)]
    parts += [(line, "raw_body", i) for i, line in enumerate(record.raw_body.split("\n"), start=1)]
    return [(p, source, line) for text, source, line in parts for p in _pieces(text)]


def _classify(text: str, source: str, line: Optional[int]) -> _St:
    n = _norm(text)
    lab = _LABEL.match(n)
    if lab:
        n = lab.group("body")
    kind, direction = "narrative", None
    if re.match(r"^#{1,6}\s", n):
        kind = "heading"
    elif _INSTRUCTION.search(n):
        kind = "instruction"
    elif _STATIC_DECL.match(n):
        kind = "static_decl"
    elif _STATIC_INLINE.match(n):
        kind = "static_inline"
    elif _INACCESSIBLE.match(n):
        kind = "inaccessible"
    elif _UNRELATED.match(n):
        kind, direction = "unrelated", _UNRELATED.match(n).group("dir")
    elif _PROMISED.match(n):
        kind = "promised"
    elif _REFERENCE.search(n):
        kind = "reference"
    elif any(p.search(n) if i == len(_ARTIFACTS) - 1 else p.match(n) for i, p in enumerate(_ARTIFACTS)):
        kind = "artifact"
    elif _LOG_LEVEL.search(text) or _CODE_LIKE.search(n):
        kind = "material"
    elif ": " in n:
        label = n.split(": ", 1)[0]
        if not _FIELD.match(label) and not _FINITE.search(label):
            kind = "material"  # a colon-introduced value under an unknown label
    return _St(text, source, line, kind, direction)


def _where(s: _St) -> str:
    return "the title" if s.source == "title" else f"raw_body line {s.line}"


def _quote(s: _St, explanation: str) -> IEEvidence:
    lines = IELines(start=s.line, end=s.line) if s.source == "raw_body" else None
    return IEEvidence(basis="quotation", source=s.source, section_id=None, lines=lines, quote=s.text,
                      explanation=explanation)


def _abstain(why: str) -> C6Assessment:
    reason = f"C6 could not be assessed by the {ENGINE}: {why}"
    return C6Assessment(
        "unevaluated", None,
        f"C6 was not evaluated. {why} No conclusion is drawn about whether the report supplies supporting evidence.",
        [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole title and raw_body were read; {why}")],
        reason)


def _assess_statements(record: IEReportRecord) -> C6Assessment:
    sts = [_classify(*s) for s in _statements(record)]
    whole = _norm(record.title + " " + record.raw_body)
    if len(whole.split()) >= 6 and not _ENGLISH.search(whole):
        return _abstain("most statements are outside the supported English language, so absent material cannot be "
                        "concluded.")
    blocked = [s for s in sts if s.kind in ("instruction", "reference", "material")]
    if blocked:  # REAL25: name the actual cause(s) and where, instead of a list of possible causes
        causes = []
        for kind, what in (("reference", "point to external material whose accessibility cannot be established "
                                         "locally"),
                           ("material", "contain material outside the supported artifact forms (code, log or value "
                                        "lines the C6 rules cannot judge)"),
                           ("instruction", "address the evaluator")):
            group = [s for s in blocked if s.kind == kind]
            if group:
                causes.append(f"{len(group)} statement(s) {what} ({_rs.locations(group)})")
        return _abstain("; ".join(causes) + ".")
    decl = [s for s in sts if s.kind == "static_decl"]
    inline = [s for s in sts if s.kind == "static_inline"]
    if decl:
        if not inline:
            return _abstain("a static defect is declared, but no inline content is supplied at the stated location, so "
                            "the static exemption cannot be confirmed.")
        return C6Assessment(
            "concluded", "N/A",
            f'The report declares a static defect at a precise location with its inline content ("{decl[0].text}" '
            f'"{inline[0].text}"), which can be assessed directly without separate logs, screenshots or output. The '
            "location was not accessed.",
            [_quote(decl[0], f"Static defect and precise location stated in {_where(decl[0])}."),
             _quote(inline[0], f"Inline content stated in {_where(inline[0])}.")],
            None)

    artifacts = [i for i, s in enumerate(sts) if s.kind == "artifact"]
    unrelated = [i for i, s in enumerate(sts) if s.kind == "unrelated"]
    if unrelated and not artifacts:
        return _abstain("the report calls some material unrelated, but no such material is contained in the text, so it "
                        "cannot be inspected locally.")
    excluded = set()
    for u in unrelated:
        d = sts[u].direction
        excluded |= {i for i in artifacts if (d == "above" and i < u) or (d == "below" and i > u) or d is None}
    related = [sts[i] for i in artifacts if i not in excluded]
    if related:
        return C6Assessment(
            "concluded", "P",
            "The report includes inline inspectable material that directly supports the reported behaviour: "
            + " ".join(f'"{s.text}"' for s in related)
            + " The material is assessed as supplied; the reported behaviour is not independently verified.",
            [_quote(s, f"Inline supporting material stated in {_where(s)}.") for s in related],
            None)
    problems = [s for s in sts if s.kind in ("inaccessible", "unrelated")]
    if problems:
        return C6Assessment(
            "concluded", "U",
            "The supplied supporting material cannot be relied on: the report itself states "
            + " and ".join(f'"{s.text}"' for s in problems)
            + ", so its relationship to the reported problem cannot be established.",
            [_quote(s, f"Statement establishing that the material is inaccessible or unrelated ({_where(s)}).")
             for s in problems],
            None)
    promised = [s for s in sts if s.kind == "promised"]
    detail = ("Evidence is only promised (" + ", ".join(f'"{s.text}"' for s in promised) + "), not supplied."
              if promised else "Only narrative is supplied; no exact error text, log, trace, sample output or "
                               "measurement is included.")
    return C6Assessment(
        "concluded", "M",
        "Searched the complete title and raw_body for inspectable material supporting the reported behaviour, which "
        f"could reasonably be captured for this kind of problem. {detail} Nothing missing is invented or inferred.",
        [IEEvidence(basis="absence_check", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"Searched the title and raw_body for inline supporting material; {detail}")],
        None)


# --- WO-028: structured (issue-template) reports ------------------------------------------------------------------
# On a structured report the statement rules above run on the C6 view (template scaffolding, environment and meta
# answers set aside; code, logs, links and images stay visible: they are material whose support or accessibility must
# be judged). If they do not conclude, direct support is inline, inspectable material: a non-empty fenced block in a
# Logs/Output section (quoted as one exact block), or a literal error/traceback line in any fenced block or Logs
# section. Links, attachments and images alone are never P (their accessibility cannot be established locally). A
# statement that material is unrelated, inaccessible or corrupted keeps C6 unevaluated. M still requires the view's
# rules (any unassessed material blocks it).
_S_ERROR_LINE = re.compile(r"^\s*(?:Traceback \(most recent call last\):?|(?:[A-Za-z_][\w.]*(?:Error|Exception)|Error|"
                           r"Exception|Fatal error|FATAL)(?: [A-Za-z0-9_.\-]*\d[\w.\-]*)?: \S.*)$")
_S_UNRELATED = re.compile(r"\bunrelated\b|\bnot related\b|\bdifferent (?:issue|problem|bug)\b|\bcannot be opened\b|"
                          r"\bcan't be opened\b|\bcorrupt(?:ed)?\b|\binaccessible\b|\b404\b", re.I)


def _keep(u) -> bool:
    return not (u.kind in _rs.SCAFFOLDING or u.kind == "checkbox" or u.role in ("meta", "environment"))


def _support(record, rs):
    items, summary = [], []
    for role, block in _rs.fences(rs):
        cb = _rs.code_block(block)
        if not cb or role == "expected":  # REAL25: an expected/desired message is not observed evidence
            continue
        if role == "logs":
            items.append(_rs.quotation("raw_body", cb[0], cb[1], cb[2],
                                       f"Inline log/output block in a Logs section (raw_body lines {cb[0]}-{cb[1]})."))
            summary.append(f"log/output block at raw_body lines {cb[0]}-{cb[1]}")
            continue
        errors = [u for u in block if _S_ERROR_LINE.match(u.text)]
        if errors:
            picked = [errors[0]]
            if errors[0].text.lstrip().startswith("Traceback") and len(errors) > 1:
                picked.append(errors[-1])  # REAL25: the traceback's final exception line carries the error itself
            for u in picked:
                items.append(_rs.quotation("raw_body", u.line, u.line, u.text.strip(),
                                           f"Literal error output in a code block (raw_body line {u.line})."))
                summary.append(f'"{u.text.strip()}"')
    for u in rs.units:
        if u.role == "logs" and u.kind in ("prose", "key_value", "list_item") and _S_ERROR_LINE.match(u.text):
            items.append(_rs.quotation("raw_body", u.line, u.line, u.text.strip(),
                                       f"Literal error output in a Logs section (raw_body line {u.line})."))
            summary.append(f'"{u.text.strip()}"')
    if not items:
        return None
    texts = [s for _, s in _rs.content_sentences(rs, ("observed", "description", "other", "steps", "logs"))]
    bad = next((x for x in texts if _S_UNRELATED.search(x)), None)
    if bad:
        return [], f'The report says some material is unrelated or inaccessible ("{bad}").', ""
    return items, None, ("The report includes inline, inspectable material that supports the reported behavior "
                         "(structured report, WO-028): " + "; ".join(summary) + ". Links and attachments, if any, "
                         "were not accessed and are not counted.")


def _static_na(sd) -> C6Assessment:
    items = _rs.static_quotes(sd, "the defect can be assessed directly at this location.")
    return C6Assessment(
        "concluded", "N/A",
        "The report concerns a static documentation/code defect that can be assessed directly from the precise location "
        "it gives, with the incorrect content stated inline, so separate logs, screenshots or output are not required "
        "(E4 C6 N/A): " + " ".join(f'"{i.quote}"' for i in items) + " The location was not accessed.",
        items, None)


def assess(record: IEReportRecord) -> C6Assessment:
    rs = _rs.parse(record.title, record.raw_body)
    sd = _rs.static_doc_defect(record, rs)  # REAL25: E4 decision order - N/A is checked first
    if sd is not None:
        return _static_na(sd)
    if not rs.structured:  # flat text: the WO-023 statement rules first, then inline material support (REAL25 batch)
        return _rs.apply_flat(record, rs, "C6", "supplies supporting evidence", _assess_statements, _support)
    return _rs.apply_structure(record, rs, "C6", "supplies supporting evidence", _assess_statements, _keep, _support)
