"""Bounded local C3 (expected behavior) assessor — WO-006.

WO-028 (APR-WO028-2026-11-26-01): on a structured issue-template report (report_structure.parse(...).structured)
the WO-028 section at the end of this module applies (criterion view + direct section-role support); flat text
keeps the rules below unchanged.

Deterministic English pattern rules. No model, network or external data. It reads the complete immutable title and
raw_body, splits them into statements (lines, then sentence ends), and classifies every statement. Headings are only
structural cues; an empty "Expected behavior" heading is never treated as missing information by itself.

Supported statement forms (case-insensitive, ordinary whitespace):
  * expectation  - "After/When/Once/Upon <condition>, <subject> should [not] <outcome>."
                   "<subject> should [not] <outcome> [after/when/once/upon <condition>]"  (also in the title)
                   "I/We expected <subject> to [not] <outcome> [after/when/once/upon <condition>]."
                   where <outcome> is exactly one of the approved concrete outcomes (WO-008 positive gate):
                   "remain open", "close", "be saved"  (each optionally negated by "not").
  * vague        - "It/This should work [properly|correctly|fine|normally|as expected|as intended]."
                   "This should not happen."  "It/This should be fixed."
                   An expectation form whose whole <outcome> is exactly one of: "[just] work", "[just] function",
                   "do something", "be better", "be fixed|resolved|addressed|corrected|improved" (not negated).
                   (general statements: insufficient)
  * Any other <outcome> in an expectation form is unsupported (unknown): it is never guessed to be P or M.
  * environment  - "I am running/using version X [on <platform>]", "Running/Using/On version X ...", "X on <platform>"
  * action       - "I/We <past-tense action verb> ..."  (opened, clicked, selected, ...)
  * observation  - "<short subject> <observed verb> ..."  (closed, crashes, displayed, failed, ...),
                   "<feature> crash|failure|error|freeze|hang" (title), "Error|Exception|... <text>"
  * frequency    - "It/This happens|occurs every time|always|sometimes|... [on version X]"
  * known heading - "### Expected behavior", "### Steps to reproduce", ... (structure only)

Decision rules:
  1. Any statement outside these forms, any reference to an external source (specification, documentation, ...)
     and any normative wording that is not a supported expectation -> unevaluated (unsupported_content).
     Unknown text, other languages and unverifiable references are never treated as absence. N/A is not implemented.
  2. Two expectations with the same subject, compatible condition and the same outcome, one negated -> U.
     Other combinations of several expectations on the same subject/condition -> unevaluated (cannot tell whether
     they conflict; no guessing).
  3. One or more supported, non-conflicting expectations -> P, quoting each expectation exactly.
  4. No expectation (or only vague ones) and at least one observation -> M, with whole-report absence evidence.
     Without an observed behaviour, applicability is not established -> unevaluated.
Report text is data: imperative instructions inside it are just unsupported statements.

Boundary safeguards (WO-007):
  * Intent wording ("designed", "meant", "intended", "intention", "purpose", "planned", "supposed", ...) outside a
    supported expectation form makes a statement unknown, so it can never be consumed as an observation and turn a
    report that conveys intended behaviour into a whole-report absence (M). Such design-intent phrasing is not a
    supported expectation form either, so C3 abstains.
  * An observation is not accepted when its remainder contains an infinitive-like "to <word>" (other than "to" + a
    determiner or number), e.g. "was designed to remain open"; the pattern cannot certify that such a clause is purely
    observational.

Positive outcome gate (WO-008, replaces WO-007's negative vague-word filter):
  * Each expectation outcome is classified as specific (complete match of an approved concrete outcome), vague
    (complete match of an approved general form) or unsupported (anything else, including arbitrary suffixes after
    a recognized word). Only specific outcomes can yield P or U; only vague ones count toward M; unsupported ones
    make the statement unknown, so C3 abstains. New concrete outcome types require new independently approved
    controls.
"""
import re
from dataclasses import dataclass
from typing import Optional

from integration.models import IEEvidence, IELines, IEReportRecord

from . import report_structure as _rs

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_HEADING = re.compile(r"^#{1,6}\s*(?P<label>.*?)\s*#*$")
_KNOWN_HEADINGS = {
    "expected behavior", "expected behaviour", "expected result", "expected outcome", "actual behavior",
    "actual behaviour", "actual result", "observed behavior", "observed behaviour", "what happened",
    "steps to reproduce", "reproduction steps", "how to reproduce", "version", "versions", "environment",
    "evidence", "logs", "screenshots", "additional details", "additional context", "additional information",
    "other details", "description", "summary", "bug description",
}
_REFERENCE = re.compile(r"\b(specifications?|specs?|documentation|docs|manual|requirements?|rfc|standard|section|"
                        r"defined by|according to|as described|as documented|see)\b")
_NORMATIVE = re.compile(r"\b(should|shouldn't|must|expect|expected|expects|expecting|supposed|ought|need|needs|want|"
                        r"designed|meant|intention|intentions|purpose|planned|"
                        r"wants|would|instead|correct|correctly|proper|properly|desired|intended|ideally|normally|"
                        r"usual|usually)\b")
_NP = r"(?:the |this |my |an? )?[a-z][\w-]*(?: [a-z][\w-]*){0,3}"
_COND = r"(?:after|when|once|upon|on)"
_EXPECT = [
    re.compile(rf"^{_COND} (?P<cond>[^,]+), (?P<subj>{_NP}) should (?P<neg>not )?(?P<pred>.+)$"),
    re.compile(rf"^(?P<subj>{_NP}) should (?P<neg>not )?(?P<pred>.+?)(?: (?:after|when|once|upon) (?P<cond>.+))?$"),
    re.compile(rf"^(?:i|we) expected (?P<subj>{_NP}) to (?P<neg>not )?(?P<pred>.+?)"
               rf"(?: (?:after|when|once|upon) (?P<cond>.+))?$"),
]
_VAGUE = [
    re.compile(r"^(?:it|this|that|everything) should (?:just )?(?:work|function)"
               r"(?: (?:properly|correctly|fine|normally|as expected|as intended))?$"),
    re.compile(r"^this should not happen$"),
    re.compile(r"^(?:it|this|that) should be fixed$"),
]
_INFINITIVE_TAIL = re.compile(r"\bto (?!(?:the|a|an|this|that|these|those|my|your|its|our|their|his|her|\d)\b)[a-z]")

# WO-008 positive outcome gate. Whole predicate after "should [not]" / "expected ... to [not]", normalized
# (lower case, collapsed whitespace, final full stop removed). Negation is parsed separately.
_SPECIFIC_PREDICATES = {"remain open", "close", "be saved"}
_VAGUE_PREDICATES = {"work", "just work", "function", "just function", "do something", "be better", "be fixed",
                     "be resolved", "be addressed", "be corrected", "be improved"}


def _outcome_class(predicate: str, negated: bool) -> str:
    """'specific' for a complete approved concrete outcome, 'vague' for a complete approved general expectation,
    otherwise 'unsupported'. There is no fallback: an unrecognized predicate is never treated as specific or vague.
    Negated vague forms are only the pronoun sentence "This should not happen." (handled by _VAGUE)."""
    if predicate in _SPECIFIC_PREDICATES:
        return "specific"
    if not negated and predicate in _VAGUE_PREDICATES:
        return "vague"
    return "unsupported"
_PRONOUNS = {"it", "this", "that", "they", "everything", "something", "we", "i"}
_VERSION = r"(?:version |v)?\d[\w.\-]*"
_ENV = [
    re.compile(rf"^(?:(?:i am|i'm|we are) )?(?:running|using|on) {_VERSION}(?: on [a-z][\w.\- ]{{0,40}})?$"),
    re.compile(rf"^{_VERSION} on [a-z][\w.\- ]{{0,40}}$"),
]
_ACTION_VERBS = ("opened|clicked|selected|pressed|chose|typed|entered|ran|started|launched|saved|loaded|created|"
                 "uploaded|downloaded|tapped|dragged|dropped|installed|upgraded|updated|closed|exported|imported|"
                 "printed|navigated|went|tried|attempted|used|enabled|disabled|set|changed|edited|deleted|added|"
                 "removed|copied|pasted")
_ACTION = re.compile(rf"^(?:i|we) (?:then |also |first |again )?(?:{_ACTION_VERBS})\b.*$")
_OBS_VERBS = ("closes|closed|crashes|crashed|freezes|froze|hangs|hung|fails|failed|stops|stopped|exits|exited|quits|"
              "terminates|terminated|disappears|disappeared|displays|displayed|shows|showed|reports|reported|prints|"
              "returns|returned|throws|threw|raises|raised|became|turned|was|were|did not|didn't|does not|doesn't|"
              "cannot|can't|never")
_OBSERVATION = [
    re.compile(rf"^(?:the |this |my |an? )?[a-z0-9][\w-]*(?: [a-z0-9][\w-]*){{0,3}} (?:{_OBS_VERBS})\b.*$"),
    re.compile(r"^[a-z][\w-]*(?: [a-z][\w-]*){0,2} (?:crash|crashes|failure|error|freeze|hang)$"),
    re.compile(r"^(?:error|exception|traceback|fatal|warning)\b.*$"),
]
_FREQUENCY = re.compile(rf"^(?:it|this) (?:happens|occurs|happened|occurred) (?:every time|each time|always|"
                        rf"consistently|sometimes|often|occasionally|intermittently|reliably)(?: on {_VERSION})?$")

ENGINE = "local English C3 rules (WO-006 supported subset)"


@dataclass(frozen=True)
class Statement:
    text: str                 # exact supplied characters, surrounding whitespace removed
    source: str               # "title" or "raw_body"
    line: Optional[int]       # raw_body line (split on LF), None for the title
    kind: str = "unknown"     # expectation, vague, environment, action, observation, frequency, heading, reference
    subject: str = ""
    condition: Optional[str] = None
    negated: bool = False
    predicate: str = ""


@dataclass(frozen=True)
class C3Assessment:
    evaluation_status: str    # "concluded" or "unevaluated"
    rating: Optional[str]     # "P", "M", "U" or None
    explanation: str
    evidence: list
    reason: Optional[str]     # unevaluated reason message (code is unsupported_content)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower().rstrip(".!").strip()


def _strip_article(np: str) -> str:
    return re.sub(r"^(?:the|this|my|an?) ", "", np.strip())


def _statements(record: IEReportRecord) -> list:
    parts = [(record.title, "title", None)]
    parts += [(line, "raw_body", i) for i, line in enumerate(record.raw_body.split("\n"), start=1)]
    out = []
    for text, source, line in parts:
        for piece in _SENTENCE_END.split(text):
            if piece.strip():
                out.append(Statement(piece.strip(), source, line))
    return out


def _classify(st: Statement) -> Statement:
    n = _norm(st.text)
    heading = _HEADING.match(n)
    if heading:
        label = heading.group("label").rstrip("?:").strip()
        return _with(st, "heading" if label in _KNOWN_HEADINGS else "unknown")
    if _REFERENCE.search(n):
        return _with(st, "reference")
    if any(p.match(n) for p in _VAGUE):
        return _with(st, "vague")
    for pattern in _EXPECT:
        m = pattern.match(n)
        if m:
            subject = _strip_article(m.group("subj"))
            predicate = m.group("pred").strip()
            if subject in _PRONOUNS or _NORMATIVE.search(predicate) or not re.search(r"[a-z]", predicate):
                return _with(st, "unknown")
            negated = bool(m.group("neg"))
            outcome = _outcome_class(predicate, negated)
            if outcome == "vague":
                return _with(st, "vague")
            if outcome != "specific":
                return _with(st, "unknown")  # unrecognized outcome: never guessed P or M
            cond = m.group("cond")
            return Statement(st.text, st.source, st.line, "expectation", subject,
                             _strip_article(cond) if cond else None, negated, predicate)
    if _NORMATIVE.search(n):
        return _with(st, "unknown")
    if any(p.match(n) for p in _ENV):
        return _with(st, "environment")
    if _ACTION.match(n):
        return _with(st, "action")
    if _FREQUENCY.match(n):
        return _with(st, "frequency")
    if any(p.match(n) for p in _OBSERVATION) and not _INFINITIVE_TAIL.search(n):
        return _with(st, "observation")
    return _with(st, "unknown")


def _with(st: Statement, kind: str) -> Statement:
    return Statement(st.text, st.source, st.line, kind)


def _quote(st: Statement, explanation: str) -> IEEvidence:
    lines = IELines(start=st.line, end=st.line) if st.source == "raw_body" else None
    return IEEvidence(basis="quotation", source=st.source, section_id=None, lines=lines, quote=st.text,
                      explanation=explanation)


def _abstain(why: str) -> C3Assessment:
    reason = f"C3 could not be assessed by the {ENGINE}: {why}"
    return C3Assessment(
        "unevaluated", None,
        f"C3 was not evaluated. {why} No conclusion is drawn about whether the report states an expected outcome.",
        [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole title and raw_body were read; {why}")],
        reason)


def _same_case(a: Statement, b: Statement) -> bool:
    return a.subject == b.subject and (a.condition == b.condition or a.condition is None or b.condition is None)


def _assess_statements(record: IEReportRecord) -> C3Assessment:
    statements = [_classify(s) for s in _statements(record)]
    substantive = [s for s in statements if s.kind != "heading"]
    if not substantive:
        return _abstain("the report contains no statements to assess.")
    references = [s for s in substantive if s.kind == "reference"]
    unknown = [s for s in substantive if s.kind == "unknown"]
    if references:
        return _abstain(f"{len(references)} statement(s) refer to an external source whose content is not available "
                        f"to verify ({_rs.locations(references)}: \"{_rs.first_text(references)}\"), and no inline "
                        "statement established the expected outcome.")
    if unknown:
        return _abstain(f"{len(unknown)} statement(s) are outside the supported English statement patterns "
                        f"({_rs.locations(unknown)}).")

    expectations = [s for s in substantive if s.kind == "expectation"]
    for i, a in enumerate(expectations):
        for b in expectations[i + 1:]:
            if _same_case(a, b) and a.predicate == b.predicate and a.negated != b.negated:
                return C3Assessment(
                    "concluded", "U",
                    "The report states directly conflicting expected outcomes for the same subject and condition, "
                    "so the intended result cannot be determined reliably.",
                    [_quote(a, "One of two directly conflicting expected-outcome statements."),
                     _quote(b, "The other of two directly conflicting expected-outcome statements.")],
                    None)
    for i, a in enumerate(expectations):
        for b in expectations[i + 1:]:
            if _same_case(a, b) and (a.predicate, a.negated) != (b.predicate, b.negated):
                return _abstain("several expected outcomes are stated for the same subject and condition, and the "
                                "supported rules cannot determine whether they conflict.")
    if expectations:
        where = lambda s: "the title" if s.source == "title" else f"raw_body line {s.line}"
        return C3Assessment(
            "concluded", "P",
            "The report explicitly states the expected outcome: " + " ".join(f'"{s.text}"' for s in expectations),
            [_quote(s, f"Expected outcome stated in {where(s)}.") for s in expectations],
            None)

    if not [s for s in substantive if s.kind == "observation"]:
        return _abstain("no observed behavior is described, so applicability of C3 is not established.")
    vague = [s for s in substantive if s.kind == "vague"]
    general = (", except general expectations that do not specify an outcome (" +
               ", ".join(f'"{s.text}"' for s in vague) + ")") if vague else ""
    return C3Assessment(
        "concluded", "M",
        "Searched the complete title and raw_body for a statement of what should happen. Every statement describes "
        f"the environment, actions, observed behavior, error output or frequency{general}; no specific expected "
        "outcome is stated, and none is inferred.",
        [IEEvidence(basis="absence_check", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation="Searched the title and raw_body for a specific expected outcome; none found.")],
        None)


# --- WO-028: structured (issue-template) reports ------------------------------------------------------------------
# On a structured report the statement rules above run on the C3 view (template scaffolding, environment/meta answers,
# bare links and logs set aside; code and log lines that use expectation wording stay visible). If they do not
# conclude P/U, direct support is the content of an Expected-behaviour section: every sentence there must be a
# specific statement (three or more words; not a general "it should work"/"should be fixed" form; no reference to
# external specifications/documentation/links; not hedged, not a question, not an introduction ending in ":"; not text
# addressed to the evaluator), and a non-empty code block there is expected output. Any other content type in that
# section (image, link, table) means the expected result cannot be read from the text, so no structure-based P.
# Expectation wording (should, expected, must, supposed to, ...) in prose outside Expected sections, or two Expected
# sections, could state a different expected outcome and keeps C3 unevaluated. M still requires the view's rules.
_S_VAGUE = re.compile(r"^(?:it|this|that|everything|(?:the|this) (?:feature|function|app|application|program|tool))\s+"
                      r"(?:should|must)\s+(?:just\s+)?(?:work|function|be fixed|be resolved|be addressed|be corrected|"
                      r"be improved|be better|do something|not happen)\b(?:\s+(?:properly|correctly|fine|normally|"
                      r"as expected|as intended))?\W*$|^(?:it|this)\s+should\s+not\s+happen\W*$", re.I)
_S_REFERENCE = re.compile(r"\b(?:specification|specs?|documentation|docs|documented|defined by|according to|as described|"
                          r"described in|see|refer to|rfc|standard)\b|https?://|\]\(", re.I)
_S_MARKER = re.compile(r"\b(?:should|shouldn't|expected|expect|expects|supposed to|ought to|desired|must)\b", re.I)


def _keep(u) -> bool:
    if u.kind in _rs.SCAFFOLDING or u.kind in ("checkbox", "link", "image") or u.role in ("meta", "environment"):
        return False
    if u.kind == "code" or u.role in ("logs", "configuration"):
        return bool(_S_MARKER.search(u.text))
    return True


def _support(record, rs):
    sections = [x for x in rs.sections if x.role == "expected"]
    filled = [x for x in sections if any(u.kind not in _rs.SCAFFOLDING for u in rs.section_units(x.index)
                                         if u.line != x.line)]
    if not filled:
        return None
    if len(filled) > 1:
        return [], "The report has more than one Expected-behaviour section, which could state different outcomes.", ""
    sec = filled[0]
    units = [u for u in rs.section_units(sec.index) if u.line != sec.line and u.kind not in _rs.SCAFFOLDING]
    items, quotes = [], []
    for u in units:
        if u.kind == "code":
            continue
        if u.kind not in ("prose", "list_item", "blockquote", "key_value"):
            return None  # an image, link, table or checkbox: the expected result is not readable from the text
        for a, b in _rs.sentences(u.text):
            sent = u.text[a:b]
            # REAL25: a statement that is entirely inline code (a corrected expression) is a specific expected result
            code_only = bool(_rs.inline_code_spans(sent)) and not _rs.mask_inline_code(sent).strip(" .,;:")
            if ((len(sent.split()) < 3 and not code_only) or _S_VAGUE.match(sent) or _S_REFERENCE.search(sent) or _rs.HEDGE.search(sent)
                    or _rs.EVALUATOR_TEXT.search(sent) or sent.endswith(":") or _rs.is_question(sent)):  # WO-032
                return None
            quotes.append(sent)
            items.append(_rs.quotation("raw_body", u.line, u.line, sent,
                                       f"Expected outcome stated in the Expected-behaviour section (raw_body line "
                                       f"{u.line})."))
    for _, block in [g for g in _rs.fences(rs) if g[1] and g[1][0].section == sec.index]:
        cb = _rs.code_block(block)
        if cb:
            quotes.append(cb[2])
            items.append(_rs.quotation("raw_body", cb[0], cb[1], cb[2],
                                       f"Expected output given as a code block in the Expected-behaviour section "
                                       f"(raw_body lines {cb[0]}-{cb[1]})."))
    if not items:
        return None
    outside = [s for u, s in _rs.content_sentences(rs, ("observed", "description", "other", "steps"))
               if _S_MARKER.search(s)]
    if _S_MARKER.search(record.title):
        outside.insert(0, record.title.strip())
    if outside:
        return [], (f'Expectation wording outside the Expected-behaviour section ("{outside[0]}") could state a '
                    "different expected outcome."), ""
    summary = ("The report states the expected outcome in its Expected-behaviour section (structured report, WO-028): "
               + " ".join(f'"{q}"' for q in quotes) + " The stated expectation is recorded, not verified.")
    return items, None, summary


def assess(record: IEReportRecord) -> C3Assessment:
    rs = _rs.parse(record.title, record.raw_body)
    if not rs.structured:  # flat text: the WO-006..WO-008 statement rules apply unchanged
        return _assess_statements(record)
    return _rs.apply_structure(record, rs, "C3", "states an expected outcome", _assess_statements, _keep, _support)
