"""Bounded local C2 (steps to reproduce) assessor - WO-022 (correction 1: operation/operand grammar).

WO-028 (APR-WO028-2026-11-26-01): on a structured issue-template report (report_structure.parse(...).structured)
the WO-028 section at the end of this module applies (criterion view + direct section-role support); flat text
keeps the rules below unchanged.

Deterministic English pattern rules, independent of c1.py, c3.py and c4.py (it neither calls them nor uses their
ratings). No model, network, execution or external data. It reads the complete immutable title and raw_body, splits them
into statements (lines, then sentence ends; a leading step number stays with its step) and classifies every statement.

E4 C2 asks whether another person could *attempt* to trigger the behavior from the supplied actions, prerequisites and
inputs. It does not execute anything or prove that the bug reproduces. Step numbering, a trigger word or a link alone does
not establish completeness, and no missing filename/format/destination is invented when the reported trigger does not
depend on one.

Statement classes (case-insensitive, ordinary whitespace; optional "Case <X>:" label and "<n>." / "<n>)" step number):
  * step         - an imperative step "<verb> ..." with a verb from a closed procedural set (start, open, type, click,
                   use, launch, select, press, ...), or a first-person past action "I/We <action> ..." (positive action
                   grammar). A step whose words state an outcome (crash, error, broken, ...) or a contrast is unknown.
                   A step is parsed into operations: one per verb-led clause (split at ",", "and", "then" only where the
                   next segment starts with a supported verb; otherwise it is noun-phrase coordination) plus one
                   "after/before/while/by/when <gerund> ..." sub-clause. Quoted literals are input data, not operations.
                   "drag and drop <x>" is one compound operator; a bare "drop" right after a drag drops the dragged item.
                   A trigger step has an operation whose own verb is a trigger verb (click, press, select, choose, tap,
                   run, submit, drag, drop) with an operand; a trigger word elsewhere does not count.
  * vague step   - "do something/anything/stuff [to it]", "try something", or any operation whose action or operand is
                   explicitly unidentified ("an unspecified button", "after doing something to the document").
  * incomplete   - a step with an operation lacking the operand its verb requires ("Click.", "Run.", "type hello then
                   run"): what to act on, type or run is not stated.
  * prerequisite - "[For this/the same attempt, ]<subject> must be enabled|disabled [before <...>]".
  * admission    - an explicit statement that an essential input is not supplied: "The <problem> happens only with one
                   particular <thing>; its <detail> is not included/supplied/provided/attached."
  * static       - "Static <defect|typo|error> at|in <file> line <n>." and its inline content
                   "Inline text at that location: "<text>"."
  * neutral      - observations/failures, error output, expectations, environment, frequency, a title topic phrase,
                   known headings: they do not describe a procedure.
  * reference    - external material (linked/attached document, specification, see ...); anything else is unknown
                   (including report text that issues instructions - report text is data).

Decision rules:
  1. No statements, any reference or any unknown statement -> unevaluated (unsupported_content).
  2. A static declaration with precise file and line plus inline inspectable content -> N/A, quoting both. A static
     declaration without inline content -> unevaluated.
  3. Opposite enabled/disabled states for the same subject: both explicit same-attempt prerequisites -> U quoting both;
     in different explicit cases -> no conflict; otherwise (cannot tell simultaneous from sequential) -> unevaluated.
  4. An admitted missing essential input, a vague required step, an incomplete step, no steps at all, or steps without
     any trigger operation -> M with a whole-report absence_check.
  5. Otherwise (steps including a trigger) -> P, quoting every step and prerequisite statement exactly.
"""
import re
from dataclasses import dataclass
from typing import Optional

from integration.models import IEEvidence, IELines, IEReportRecord

from . import report_structure as _rs

ENGINE = "local English C2 rules (WO-022 supported subset)"

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_STEP_NUMBER_ONLY = re.compile(r"^\d{1,2}[.)]$")
_HEADING = re.compile(r"^#{1,6}\s*(?P<label>.*?)\s*#*$")
_KNOWN_HEADINGS = {
    "expected behavior", "expected behaviour", "expected result", "expected outcome", "actual behavior",
    "actual behaviour", "actual result", "observed behavior", "observed behaviour", "what happened",
    "steps to reproduce", "reproduction steps", "how to reproduce", "version", "versions", "environment",
    "evidence", "logs", "screenshots", "additional details", "additional context", "additional information",
    "other details", "description", "summary", "bug description",
}
_REFERENCE = re.compile(r"\b(specifications?|specs?|documentation|docs|manual|requirements?|rfc|standard|section|"
                        r"linked|attached|attachment|link|url|defined by|according to|as described|described in|"
                        r"as documented|see|refer|referenced)\b")
# A bare title topic phrase may name a documentation subject ("Static documentation typo") without pointing to external
# material; for such titles only explicit pointing words count as a reference.
_REFERENCE_STRONG = re.compile(r"\b(specifications?|specs?|linked|attached|attachment|link|url|defined by|according to|"
                               r"as described|described in|as documented|see|refer|referenced)\b")
_CONTRAST = re.compile(r"\b(but|however|although|though|yet|whereas|while|except|unless|or)\b|;")
_LABEL = re.compile(r"^(?:case (?P<case>[a-z0-9]{1,3}): )?(?:\d{1,2}[.)] )?(?P<body>.+)$")

_DET = r"(?:the|this|my|an?|its|our|their)"
_NP = rf"(?:{_DET} )?[a-z0-9][\w-]*(?: [a-z0-9][\w-]*){{0,3}}"
_PRED = r"[a-z][\w-]*(?: [a-z][\w-]*){0,3}"

_IMPERATIVE_VERBS = ("start|open|type|enter|click|use|launch|select|press|choose|tap|run|create|close|enable|disable|"
                     "install|navigate|go|set|change|paste|copy|drag|drop|upload|download|add|remove|delete|edit|load|"
                     "import|wait|scroll|resize|submit|restart|log in|sign in|switch|toggle|insert|save|export|print")
_IMPERATIVE = re.compile(rf"^(?:{_IMPERATIVE_VERBS})\b(?P<rest>.*)$")
_ACTION_VERBS = ("opened|clicked|selected|pressed|chose|typed|entered|ran|started|launched|saved|loaded|created|"
                 "uploaded|downloaded|tapped|dragged|dropped|installed|upgraded|updated|closed|exported|imported|"
                 "printed|navigated|went|tried|attempted|used|enabled|disabled|set|changed|edited|deleted|added|"
                 "removed|copied|pasted")
_ACT_OBJ = (r"(?:(?:the|a|an|my|its|our|their|this|that|some|no|all) )?[a-z0-9][\w.\-]*"
            r"(?: [a-z0-9][\w.\-]*){0,3}")
_ACT_CLAUSE = (rf"(?:then |also |first |again )?(?:{_ACTION_VERBS})(?: {_ACT_OBJ})?"
               rf"(?: with {_ACT_OBJ}(?: and {_ACT_OBJ})*(?: enabled| disabled)?)?")
_PAST_ACTION = re.compile(rf"^(?:i|we) {_ACT_CLAUSE}(?:(?:, and|,| and) {_ACT_CLAUSE})*$")

# Action grammar inside a step (WO-022 correction 1). A step is split into operations: one per verb-led clause, plus an
# "after/before/while/by/when <gerund> ..." sub-clause. A quoted literal is input data, never an operation. A trigger is
# an operation whose own verb is a trigger verb; it counts only with an operand naming what is acted on.
_LITERAL = re.compile(r"\"[^\"]*\"|“[^”]*”")
_CLAUSE_SEP = re.compile(r"(,? and then |,? then |, and |, | and )")
_CLAUSE_PREFIX = r"(?:then |also |first |again |finally )?"
# "drag and drop <operand>" is one compound operator sharing its operand (joined before clause splitting).
_DRAG_DROP = re.compile(r"\b(?:drag and drop|drag-and-drop)\b|\bdragged and dropped\b")
_IMP_CLAUSE = re.compile(rf"^{_CLAUSE_PREFIX}(?P<verb>drag_and_drop|{_IMPERATIVE_VERBS})\b(?P<rest>.*)$")
_PAST_CLAUSE = re.compile(rf"^{_CLAUSE_PREFIX}(?P<verb>dragged_and_dropped|{_ACTION_VERBS}|submitted)\b(?P<rest>.*)$")
_SUBCLAUSE = re.compile(r"^(?P<main>.*?) (?:after|before|while|by|when) (?P<verb>[a-z]+ing)\b(?P<rest>.*)$")
_TRIGGER_FORMS = {
    "click": "click", "clicked": "click", "clicking": "click", "press": "press", "pressed": "press",
    "pressing": "press", "select": "select", "selected": "select", "selecting": "select", "choose": "choose",
    "chose": "choose", "choosing": "choose", "tap": "tap", "tapped": "tap", "tapping": "tap", "run": "run",
    "ran": "run", "running": "run", "submit": "submit", "submitted": "submit", "submitting": "submit",
    "drag": "drag", "dragged": "drag", "dragging": "drag", "drop": "drop", "dropped": "drop", "dropping": "drop",
    "drag_and_drop": "drag", "dragged_and_dropped": "drag",
}
# Verbs whose operation is meaningless without an operand (what to open, type, click, run, ...). Others (save, close,
# wait, restart, export, print, ...) may stand alone.
_NEEDS_OPERAND = set(_TRIGGER_FORMS) | {
    "open", "opened", "opening", "type", "typed", "typing", "enter", "entered", "entering", "use", "used", "using",
    "launch", "launched", "launching", "start", "started", "starting", "paste", "pasted", "pasting", "upload",
    "uploaded", "uploading", "download", "downloaded", "downloading", "load", "loaded", "loading", "import",
    "imported", "importing", "install", "installed", "installing", "insert", "inserting", "add", "added", "adding",
    "remove", "removed", "removing", "delete", "deleted", "deleting", "edit", "edited", "editing", "set", "setting",
    "change", "changed", "changing", "copy", "copied", "copying", "create", "created", "creating", "enable",
    "enabled", "enabling", "disable", "disabled", "disabling", "toggle", "toggling", "navigate", "navigated",
    "navigating", "go", "went", "going", "switch", "switching",
}
_FILLER = {"again", "now", "twice", "once", "exactly", "then", "quickly", "immediately", "first", "on", "at", "in",
           "into", "to", "with", "onto", "the", "a", "an"}
# An operand or action that is explicitly unidentified ("an unspecified button", "doing something to the document").
# REAL25: "click somewhere else" / "somewhere outside" means any point away from the current element (a defined
# focus-leaving action), not an unidentified operand; a bare "somewhere" still is.
_VAGUE_WORD = re.compile(r"\b(?:unspecified|unidentified|unnamed|unknown|something|anything|stuff|whatever|"
                         r"somewhere(?! else\b| outside\b)|somehow)\b")
# Words that make a step also state an outcome or a normative claim (then it is unknown, not a step).
_STEP_GUARD = re.compile(r"\b(?:crash|crashes|crashed|freeze|freezes|froze|hang|hangs|hung|error|errors|exception|"
                         r"fails|failed|broken|wrong|not|n't|never|nothing|works|worked|should|must|expected|"
                         r"rubric|rating|rate|mark)\b")
_VAGUE_STEP = re.compile(r"^(?:do (?:something|anything|stuff|whatever)(?: (?:to|with) (?:it|this|that))?|"
                         r"try (?:something|anything|stuff)(?: else)?)$")
_PREREQ = re.compile(rf"^(?:(?P<same>for (?:this|the) same attempt), )?(?P<subj>{_NP}) must be "
                     r"(?P<state>enabled|disabled)(?: before [a-z][\w\-' ]{0,60})?$")
_ADMISSION = re.compile(rf"^(?:the )?(?:crash|bug|problem|issue|failure|error) (?:only )?(?:happens|occurs) only "
                        rf"(?:with|for|in) (?:one|a) (?:particular|specific|certain) [a-z][\w-]*(?: [a-z][\w-]*){{0,2}}; "
                        rf"(?:its|their) [a-z][\w-]*(?: [a-z][\w-]*){{0,2}} (?:is|are) not "
                        r"(?:included|supplied|provided|given|attached|shared)$")
_STATIC_DECL = re.compile(r"^static (?:defect|typo|error|issue|text defect) (?:at|in) "
                          r"(?P<file>[\w./\-]+\.[a-z0-9]{1,6}) line (?P<line>\d+)$")
_STATIC_INLINE = re.compile(r"^inline (?:text|content) at (?:that|this) location: [\"“'].+[\"”']$")

# Neutral (non-procedural) statements.
_OBS_VERB = ("closes|closed|crashes|crashed|freezes|froze|hangs|hung|fails|failed|stops|stopped|exits|exited|quits|"
             "terminates|terminated|disappears|disappeared|displays|displayed|shows|showed|returns|returned|throws|"
             "threw|raises|raised")
_OBS_TAIL = (r"(?: (?:the|this|my|an?|its|our|their) [a-z0-9][\w-]*(?: [a-z0-9][\w-]*){0,2})?"
             r"(?: (?:immediately|again|instantly|suddenly|unexpectedly|completely|silently|every time|each time|always))?"
             r"(?: (?:after|when|once|upon|during|on|at|before) [a-z0-9][\w\-' ]{0,60})?")
_OBSERVATION = [
    re.compile(rf"^(?:(?:after|when|once|upon) [^,]+, )?{_NP} (?:{_OBS_VERB}|did not \w+|does not \w+){_OBS_TAIL}$"),
    re.compile(rf"^{_NP} (?:displayed|displays|showed|shows|printed|prints|returned|returns): \S.*$"),
    re.compile(r"^[a-z][\w-]*(?: [a-z][\w-]*){0,2} (?:crash|crashes|failure|freeze|hang)$"),
    re.compile(r"^(?:(?:fatal(?: error)?|error|exception|[a-z][\w.]*(?:error|exception))(?: (?=[a-z0-9._\-]*\d)"
               r"[a-z0-9][\w.\-]*)?: \S.*|traceback \(most recent call last\):?)$"),
]
_YOU_TAIL = re.compile(r"\byou\b")
_EXPECT = [
    re.compile(rf"^(?:after|when|once|upon) [^,]+, {_NP} should (?:not )?{_PRED}$"),
    re.compile(rf"^{_NP} should (?:not )?{_PRED}(?: (?:after|when|once|upon) {_PRED})?$"),
    re.compile(rf"^(?:i|we) expected {_NP} to (?:not )?{_PRED}(?: (?:after|when|once|upon) {_PRED})?$"),
]
_VERSION = r"(?:version |v)?\d[\w.\-]*"
_ENV = [
    re.compile(rf"^(?:(?:i am|i'm|we are) )?(?:running|using|on) {_VERSION}(?: on [a-z][\w.\- ]{{0,40}})?$"),
    re.compile(rf"^{_VERSION} on [a-z][\w.\- ]{{0,40}}$"),
]
_FREQUENCY = re.compile(rf"^(?:it|this) (?:happens|occurs|happened|occurred) (?:every time|each time|always|"
                        rf"consistently|sometimes|often|occasionally|intermittently|reliably)(?: on {_VERSION})?$")
_TOPIC = re.compile(r"^[a-z][\w-]*(?: [a-z][\w-]*){0,3}$")
_STATE = re.compile(r"\b(?P<neg>no )?(?:(?:the|its|our|their) )?(?P<subj>(?:(?!and\b|with\b|or\b|a\b|an\b)[a-z][\w-]*)"
                    r"(?: (?!and\b|with\b|or\b)[a-z][\w-]*){0,2}) (?:must be |is |are )?(?P<state>enabled|disabled)\b")


@dataclass(frozen=True)
class Statement:
    text: str                  # exact supplied characters, surrounding whitespace removed
    source: str                # "title" or "raw_body"
    line: Optional[int]        # raw_body line (split on LF), None for the title
    kind: str = "unknown"      # step, vague_step, prerequisite, admission, static_decl, static_inline, neutral, ...
    case: Optional[str] = None
    trigger: bool = False
    same_attempt: bool = False
    gap: Optional[str] = None  # incomplete_step: the operation(s) lacking a required operand


@dataclass(frozen=True)
class C2Assessment:
    evaluation_status: str     # "concluded" or "unevaluated"
    rating: Optional[str]      # "P", "M", "U", "N/A" or None
    explanation: str
    evidence: list
    reason: Optional[str]      # unevaluated reason message (code is unsupported_content)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower().rstrip(".!").strip()


def _pieces(text: str) -> list:
    """Sentence pieces of one line with exact characters; a bare leading step number is kept with its step."""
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
    return [Statement(p, source, line) for text, source, line in parts for p in _pieces(text)]


def _with(st: Statement, kind: str, **kw) -> Statement:
    return Statement(st.text, st.source, st.line, kind, **kw)


def _operations(body: str, past: bool) -> list:
    """(verb, operand) pairs of a step body (normalized, case label/number removed)."""
    text = _LITERAL.sub("literal", body)
    text = _DRAG_DROP.sub(lambda m: "dragged_and_dropped" if m.group(0).startswith("dragged") else "drag_and_drop", text)
    if past:
        text = re.sub(r"^(?:i|we) ", "", text)
    clause_re = _PAST_CLAUSE if past else _IMP_CLAUSE
    parts = _CLAUSE_SEP.split(text)
    clauses = [parts[0]]
    for sep, seg in zip(parts[1::2], parts[2::2]):
        # A boundary is a separator followed by a parsed operator; an operand that happens to be spelled like a verb
        # ("Click Export then run") never joins the next clause.
        if clause_re.match(seg):
            clauses.append(seg)
        else:
            clauses[-1] += sep + seg  # noun-phrase coordination ("a document and the plugin enabled")
    ops = []
    for clause in clauses:
        m = clause_re.match(clause.strip())
        if not m:
            ops.append((None, clause.strip()))
            continue
        verb, rest = m.group("verb"), m.group("rest")
        sub = _SUBCLAUSE.match(rest)
        if sub:
            ops.append((verb, sub.group("main")))
            ops.append((sub.group("verb"), sub.group("rest")))
        else:
            ops.append((verb, rest))
    return ops


def _has_operand(operand: str) -> bool:
    return any(w not in _FILLER for w in operand.split())


def _gerund_ops(tail: str) -> list:
    """Operation stated by a prerequisite's "before <gerund> ..." tail."""
    m = re.match(r"^(?P<verb>[a-z]+ing)\b(?P<rest>.*)$", _LITERAL.sub("literal", tail))
    return [(m.group("verb"), m.group("rest"))] if m else []


def _step(st: Statement, ops: list, kind: str, **kw) -> Statement:
    if any(_VAGUE_WORD.search(f"{v or ''} {o}") for v, o in ops):
        return _with(st, "vague_step", case=kw.get("case"))
    # A bare "drop" directly after a drag operation drops the dragged operand ("drag the file and drop").
    missing = [v for i, (v, o) in enumerate(ops) if v in _NEEDS_OPERAND and not _has_operand(o)
               and not (_TRIGGER_FORMS.get(v) == "drop" and i and _TRIGGER_FORMS.get(ops[i - 1][0]) == "drag")]
    if missing:
        return _with(st, "incomplete_step", case=kw.get("case"), gap=", ".join(missing))
    trigger = any(v in _TRIGGER_FORMS and _has_operand(o) for v, o in ops)
    return _with(st, kind, trigger=trigger, **kw)


def _classify(st: Statement) -> Statement:
    n = _norm(st.text)
    heading = _HEADING.match(n)
    if heading:
        label = heading.group("label").rstrip("?:").strip()
        return _with(st, "heading" if label in _KNOWN_HEADINGS else "unknown")
    title_topic = st.source == "title" and bool(_TOPIC.match(n))
    if (_REFERENCE_STRONG if title_topic else _REFERENCE).search(n):
        return _with(st, "reference")
    if _OBSERVATION[2].match(n) or _OBSERVATION[3].match(n):
        return _with(st, "neutral")  # nominal failure ("Export crash") or literal error output: not a step
    if _STATIC_DECL.match(n):
        return _with(st, "static_decl")
    if _STATIC_INLINE.match(n):
        return _with(st, "static_inline")
    if _ADMISSION.match(n):
        return _with(st, "admission")
    m = _PREREQ.match(n)
    if m:
        before = re.search(r" before (?P<tail>.*)$", n)
        return _step(st, _gerund_ops(before.group("tail")) if before else [], "prerequisite",
                     same_attempt=bool(m.group("same")))
    lab = _LABEL.match(n)
    if lab is None:  # WO-032: an empty-normalized (e.g. punctuation-only) statement is unsupported, never an error
        return _with(st, "unknown")
    case, body = lab.group("case"), lab.group("body")
    if _VAGUE_STEP.match(body):
        return _with(st, "vague_step", case=case)
    imperative, past = _IMPERATIVE.match(body), _PAST_ACTION.match(body)
    if imperative or past:
        if _STEP_GUARD.search(body) or _CONTRAST.search(body):
            return _with(st, "unknown")
        return _step(st, _operations(body, past=not imperative), "step", case=case)
    if case is not None or body != n:
        return _with(st, "unknown")  # a labeled/numbered line that is not a supported step
    if any(p.match(n) for p in _OBSERVATION):
        return _with(st, "unknown" if _YOU_TAIL.search(n) else "neutral")
    if any(p.match(n) for p in _EXPECT) or any(p.match(n) for p in _ENV) or _FREQUENCY.match(n):
        return _with(st, "neutral")
    if st.source == "title" and _TOPIC.match(n):
        return _with(st, "neutral")
    return _with(st, "unknown")


def _quote(st: Statement, explanation: str) -> IEEvidence:
    lines = IELines(start=st.line, end=st.line) if st.source == "raw_body" else None
    return IEEvidence(basis="quotation", source=st.source, section_id=None, lines=lines, quote=st.text,
                      explanation=explanation)


def _where(st: Statement) -> str:
    return "the title" if st.source == "title" else f"raw_body line {st.line}"


def _abstain(why: str) -> C2Assessment:
    reason = f"C2 could not be assessed by the {ENGINE}: {why}"
    return C2Assessment(
        "unevaluated", None,
        f"C2 was not evaluated. {why} No conclusion is drawn about whether the report supplies reproduction steps.",
        [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole title and raw_body were read; {why}")],
        reason)


def _missing(detail: str) -> C2Assessment:
    return C2Assessment(
        "concluded", "M",
        "Searched the complete title and raw_body for the actions, prerequisites and inputs another person would need "
        f"to attempt reproduction. {detail} Nothing missing is invented or inferred.",
        [IEEvidence(basis="absence_check", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"Searched the title and raw_body for a complete attemptable procedure; {detail}")],
        None)


def _states(st: Statement):
    for m in _STATE.finditer(_norm(st.text)):
        state = m.group("state")
        if m.group("neg"):
            state = "disabled" if state == "enabled" else "enabled"
        yield m.group("subj"), state


def _assess_statements(record: IEReportRecord) -> C2Assessment:
    statements = [_classify(s) for s in _statements(record)]
    substantive = [s for s in statements if s.kind != "heading"]
    if not substantive:
        return _abstain("the report contains no statements to assess.")
    references = [s for s in substantive if s.kind == "reference"]
    if references:
        return _abstain(f"{len(references)} statement(s) depend on external material that is not available in the "
                        f"report ({_rs.locations(references)}: \"{_rs.first_text(references)}\"), and no inline "
                        "procedure was established, so the supplied procedure cannot be inspected.")
    unknown = [s for s in substantive if s.kind == "unknown"]
    if unknown:
        return _abstain(f"{len(unknown)} statement(s) are outside the supported English statement patterns "
                        f"({_rs.locations(unknown)}) and may contain or contradict reproduction information.")

    decl = [s for s in substantive if s.kind == "static_decl"]
    inline = [s for s in substantive if s.kind == "static_inline"]
    if decl:
        if not inline:
            return _abstain("a static defect is declared, but no inline inspectable content is supplied at the stated "
                            "location, so the static exemption cannot be confirmed.")
        return C2Assessment(
            "concluded", "N/A",
            "The report declares a static defect and supplies its precise location and the inline content at that "
            f'location ("{decl[0].text}" "{inline[0].text}"), so dynamic reproduction steps are not applicable. The '
            "location was not accessed and the defect is not independently verified.",
            [_quote(decl[0], f"Static defect and precise location stated in {_where(decl[0])}."),
             _quote(inline[0], f"Inline inspectable content stated in {_where(inline[0])}.")],
            None)

    procedural = [s for s in substantive if s.kind in ("step", "prerequisite")]
    seen = {}
    for s in procedural:
        for subj, state in _states(s):
            key = (subj, s.case)
            for other, other_state in seen.get(key, []):
                if other_state == state:
                    continue
                if s.kind == other.kind == "prerequisite" and s.same_attempt and other.same_attempt:
                    return C2Assessment(
                        "concluded", "U",
                        f'For the same attempt the report requires mutually exclusive prerequisites ("{other.text}" and '
                        f'"{s.text}"), so no interpretable sequence of actions is established.',
                        [_quote(other, f"One of two contradictory prerequisites ({_where(other)})."),
                         _quote(s, f"The other of two contradictory prerequisites ({_where(s)}).")],
                        None)
                return _abstain("opposite states are stated for the same item, and the supported rules cannot tell "
                                "whether they are simultaneous prerequisites or sequential actions.")
            seen.setdefault(key, []).append((s, state))

    admissions = [s for s in substantive if s.kind == "admission"]
    if admissions:
        return _missing("The report states that an essential input is not supplied (" +
                        ", ".join(f'"{s.text}"' for s in admissions) + ").")
    vague = [s for s in substantive if s.kind == "vague_step"]
    if vague:
        return _missing("A required action or its target is described only vaguely or explicitly left unidentified ("
                        + ", ".join(f'"{s.text}"' for s in vague) + ").")
    incomplete = [s for s in substantive if s.kind == "incomplete_step"]
    if incomplete:
        return _missing("A stated operation lacks the operand it requires (what to act on, type or run): "
                        + ", ".join(f'"{s.text}" ({s.gap})' for s in incomplete) + ".")
    if not procedural:
        return _missing("No actions, prerequisites or inputs are supplied; only the observed or expected behavior, "
                        "environment or frequency is described.")
    if not any(s.trigger for s in procedural):
        return _missing("Actions are supplied, but no triggering action is stated.")
    return C2Assessment(
        "concluded", "P",
        "The report supplies an attemptable procedure (state, inputs and a triggering action): "
        + " ".join(f'"{s.text}"' for s in procedural)
        + " This permits an attempt to reproduce; it does not show that the behavior actually reproduces.",
        [_quote(s, f"Reproduction {'prerequisite' if s.kind == 'prerequisite' else 'step'} stated in {_where(s)}.")
         for s in procedural],
        None)


# --- WO-028: structured (issue-template) reports ------------------------------------------------------------------
# On a structured report the statement rules above run on the C2 view (template scaffolding, environment/meta answers
# and log/output blocks set aside; code, configuration and links stay visible because they may hold the procedure or
# its inputs). If they do not conclude P/U, direct support comes from a Steps/Reproduction section: either an ordered or
# bulleted list of at least two items in which the WO-022 step grammar finds at least one complete triggering step and
# no item is a vague or incomplete step (an operation without its operand, e.g. "Click.") - correction 1 - quoted item
# by item; or a fenced code block with at least three substantive lines (not blank, comment or placeholder), quoted as
# one exact block. IE neither executes the code nor confirms that the steps are
# complete. A statement that an essential input/code cannot be shared or that the problem cannot be reproduced keeps
# C2 unevaluated. M still requires the view's rules.
_S_STEP = re.compile(r"^\s*(?:\d{1,3}[.)]|[-*+])\s+(?:then\s+|now\s+|first\s+|next\s+)?(?:open|click|start|type|select|"
                     r"press|enter|use|launch|run|install|go|navigate|choose|drag|drop|close|save|export|load|create|"
                     r"add|remove|delete|wait|scroll|hover|paste|copy|upload|download|set|enable|disable|restart|reload|"
                     r"refresh|double-click|right-click|tap|switch|change|edit|rename|move|resize|visit|insert|print|"
                     r"search|check|uncheck|toggle|expand|collapse|submit|import|apply|call|execute|configure|build|"
                     r"compile|define|write|put|make|connect|log in|sign in|trigger|send|play|zoom|focus|select)\b",
                     re.I)
# REAL25 batch: a listed step that starts with an imperative verb, also after a short leading phrase ending in a comma
# ("Under **Panel options**, enter a **Description** ..."); vague/operand-less steps are still rejected by _classify.
_S_IMPERATIVE = re.compile(r"^\s*(?:\d{1,3}[.)]|[-*+])\s+(?:[^,.;:]{1,60},\s+)?(?:then\s+|now\s+|first\s+|next\s+)?"
                           r"(?:open|click|start|type|select|press|enter|use|launch|run|install|go|navigate|choose|drag|"
                           r"drop|close|save|export|load|create|add|remove|delete|wait|scroll|hover|paste|copy|upload|"
                           r"download|set|enable|disable|restart|reload|refresh|double-click|right-click|tap|switch|"
                           r"change|edit|rename|move|resize|visit|insert|print|search|check|uncheck|toggle|expand|"
                           r"collapse|submit|import|apply|call|execute|configure|build|compile|define|write|put|make|"
                           r"connect|log in|sign in|trigger|send|play|zoom|focus|turn on|turn off|pick|fill|drag)\b",
                           re.I)
_S_ADMISSION = re.compile(r"\b(?:can't|cannot|can not|unable to|not able to) (?:share|provide|post|include|attach)\b|"
                          r"\b(?:not included|proprietary|confidential)\b|"
                          r"\b(?:cannot|can't|could not|couldn't|unable to) reproduce\b|\bnot reproducible\b", re.I)


_S_COMMENT = re.compile(r"^\s*(?:#|//|/\*|\*|--|<!--|;|%|rem\b)", re.I)
_S_PLACEHOLDER = re.compile(r"^\s*(?:\.\.\.|…|todo\b|tbd\b|fixme\b|<[^>]*>\s*$|\[[^\]]*\]\s*$)", re.I)


def _S_SUBSTANTIVE_CODE(text: str) -> bool:
    """Correction 1: a code line that does something - not blank, not a comment, not a placeholder."""
    return bool(text.strip()) and not _S_COMMENT.match(text) and not _S_PLACEHOLDER.match(text)


def _keep(u) -> bool:
    if u.kind in _rs.SCAFFOLDING or u.kind == "checkbox" or u.role in ("meta", "environment", "logs"):
        return False
    return True


def _support(record, rs):
    items, summary = [], []
    for sec in [x for x in rs.sections if x.role == "steps"]:
        units = [u for u in rs.section_units(sec.index) if u.line != sec.line]
        steps = [u for u in units if u.kind == "list_item"]
        parsed = [_classify(Statement(u.text.strip(), "raw_body", u.line)) for u in steps]
        if any(p.kind in ("vague_step", "incomplete_step", "admission") for p in parsed):
            return None  # correction 1: a listed step without its operand or with a vague action is not usable
        imperative = len(steps) >= 2 and all(_S_IMPERATIVE.match(u.text) and len(u.text.split()) >= 4 for u in steps)
        if len(steps) >= 2 and (any(p.kind == "step" and p.trigger for p in parsed) or imperative):
            for u in steps:
                q = u.text.strip()
                items.append(_rs.quotation("raw_body", u.line, u.line, q,
                                           f"Reproduction step listed in the Steps section (raw_body line {u.line})."))
                summary.append(q)
            continue
        for _, block in [g for g in _rs.fences(rs) if g[1] and g[1][0].section == sec.index]:
            if _rs.fence_role_problem(rs, block):  # WO-032: runtime output or a code excerpt is not a reproduction
                continue
            cb = _rs.code_block(block)
            if cb and sum(1 for u in block if _S_SUBSTANTIVE_CODE(u.text)) >= 3:
                items.append(_rs.quotation("raw_body", cb[0], cb[1], cb[2],
                                           f"Standalone reproduction code/input in the Steps section (raw_body lines "
                                           f"{cb[0]}-{cb[1]}); it is not executed by Input Evaluation."))
                summary.append(f"code block at raw_body lines {cb[0]}-{cb[1]}")
                # REAL25: every qualifying block of the Steps section is quoted (e.g. a config file AND the commands)
    if not items:
        return None
    texts = [s for _, s in _rs.content_sentences(rs, ("steps", "observed", "description", "other", "expected"))]
    admission = next((x for x in texts if _S_ADMISSION.search(x)), None)
    if admission:
        return [], f'The report states that an essential input or the reproduction is not available ("{admission}").', ""
    return items, None, ("Another person could attempt to trigger the behavior from the supplied reproduction "
                         "material (structured report, WO-028): " + "; ".join(f'"{x}"' if not x.startswith("code block")
                                                                              else x for x in summary)
                         + ". Input Evaluation does not execute it or confirm that it reproduces the problem.")


def _static_na(sd) -> C2Assessment:
    items = _rs.static_quotes(sd, "a static defect is assessed at this location without running anything.")
    return C2Assessment(
        "concluded", "N/A",
        "The report concerns a static documentation/code defect at a precise, directly inspectable location and states "
        "the incorrect content inline, so runtime reproduction steps do not apply (E4 C2 N/A): "
        + " ".join(f'"{i.quote}"' for i in items) + " The location was not accessed.",
        items, None)


def assess(record: IEReportRecord) -> C2Assessment:
    rs = _rs.parse(record.title, record.raw_body)
    sd = _rs.static_doc_defect(record, rs)  # REAL25: E4 decision order - N/A is checked first
    if sd is not None:
        return _static_na(sd)
    if not rs.structured:  # flat text: the WO-022 statement rules apply unchanged
        return _assess_statements(record)
    return _rs.apply_structure(record, rs, "C2", "supplies reproduction steps", _assess_statements, _keep, _support)
