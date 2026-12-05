"""Bounded local C4 (observed behavior) assessor - WO-017.

WO-028 (APR-WO028-2026-11-26-01): on a structured issue-template report (report_structure.parse(...).structured)
the WO-028 section at the end of this module applies (criterion view + direct section-role support); flat text
keeps the rules below unchanged.

Deterministic English pattern rules, independent of c3.py (it does not call or share the C3 classifier). No model,
network or external data. It reads the complete immutable title and raw_body, splits them into statements (lines, then
sentence ends) and classifies every statement. Headings are structural cues only and never supply a result.

Statement classes (case-insensitive, ordinary whitespace):
  * observation  - "[<condition prefix>, ]<short subject> <outcome verb> [<remainder>]", where the outcome verb is an
                   observed form (closed, crashes, displayed, froze, ...) or an explicit negation "did not / didn't /
                   does not / doesn't / never <outcome lemma>"; "<feature> crash|failure|error|freeze|hang";
                   "Error|Exception|Traceback|Fatal ..." output. A negated observation is still an observation.
                   Condition prefixes: "After|When|Once|Upon <condition>," and "For the same <condition> attempt,".
                   The remainder must not contain normative/intent wording, an infinitive tail or a contrast word.
                   WO-018: the remainder must also be positively recognized. A content verb (displayed, showed,
                   printed, returned, threw, raised) carries its result in its object, so it is an observation only
                   with literal output after ":" or in quotes; a state verb (closed, crashed, froze, ...) carries the
                   outcome in the verb and accepts only a short patient object (crash/close/freeze/hang/stop/exit/quit/
                   terminate), a timing word and/or a condition tail. Any other remainder is unknown.
                   Error output counts only in literal syntax: "Error|Exception|Fatal [error]|<Name>Error [code]: <text>"
                   or "Traceback (most recent call last)"; other statements beginning with such a word are unknown.
                   WO-019: the optional [code] must be one token containing a digit (E42, Q17, 0x1F, 404) and a typed
                   name must be a single token ending in Error/Exception; an ordinary word in the code slot ("Error
                   messages: ...", "Error handling: ...") is a topic, not a code, so the statement is unknown.
  * vague result - "<subject> does not / doesn't / did not / didn't work [properly|correctly|...]",
                   "<subject> is/was broken|wrong", "It/This/That does not work", and (WO-018) a content verb whose
                   object is only a general evaluative term ("returned a wrong result", "gave incorrect output"):
                   no distinct observable result.
  * expectation  - "[<condition>, ]<subject> should [not] <short predicate> [after/when <condition>]",
                   "I/We expected <subject> to [not] <short predicate> ...", and general "It should work" forms.
  * intent       - "<subject> was/is designed|meant|intended|supposed to <short predicate> [after/when <condition>]".
  * environment, frequency, known heading, action: (WO-018) a whole statement matching the positive action grammar
    "I/We <action verb> [<short object>] [with <object> [and <object>]* [enabled|disabled]]" with further clauses
    joined by "," / "and"; no outcome word in it; and no output-producing action (exported, saved, printed,
    downloaded, created) with an object, because that object may describe the actual output. Otherwise unknown.
  * reference    - any reference to external content (linked/attached specification, documentation, see ...).
  * anything else is unknown (including report text that issues instructions - report text is data).

Decision rules:
  1. No statements, any reference or any unknown statement -> unevaluated (unsupported_content): content outside the
     supported forms may hide an outcome or a conflict, so P/M is never guessed. N/A is not implemented.
  2. Two observations with the same subject and outcome lemma but opposite polarity:
       - both explicitly "For the same <X> attempt" with the same X -> U, quoting both statements;
       - explicit, different conditions (e.g. Export vs Save) -> not a conflict;
       - otherwise (cannot tell whether they describe the same attempt) -> unevaluated (unsupported_content).
  3. One or more observations -> P, quoting each observation exactly (title quotes have no line locator).
  4. Only non-outcome statements (environment, actions, frequency, expectations, intent, vague results) -> M with a
     whole-report absence_check.
"""
import re
from dataclasses import dataclass
from typing import Optional

from integration.models import IEEvidence, IELines, IEReportRecord

from . import report_structure as _rs

ENGINE = "local English C4 rules (WO-017 supported subset, WO-018/WO-019 boundary corrections)"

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
                        r"linked|attached|attachment|link|url|defined by|according to|as described|described in|"
                        r"as documented|see|refer|referenced)\b")
_NORMATIVE = re.compile(r"\b(should|shouldn't|must|expect|expected|expects|expecting|supposed|ought|need|needs|want|"
                        r"wants|would|could|designed|meant|intended|intention|intentions|purpose|planned|instead|"
                        r"correct|correctly|proper|properly|desired|ideally|normally|usual|usually)\b")
_CONTRAST = re.compile(r"\b(but|however|although|though|yet|whereas|while|except|unless|or)\b|;")
_INFINITIVE_TAIL = re.compile(r"\bto (?!(?:the|a|an|this|that|these|those|my|your|its|our|their|his|her|\d)\b)[a-z]")

_NP = r"(?:the |this |my |an? )?[a-z0-9][\w-]*(?: [a-z0-9][\w-]*){0,3}"
_PRED = r"[a-z][\w-]*(?: [a-z][\w-]*){0,3}"

# Observed outcome verb forms -> lemma. Negated observations use "did not|didn't|does not|doesn't|never <lemma>".
_OUTCOME_FORMS = {
    "close": "close", "closes": "close", "closed": "close",
    "crash": "crash", "crashes": "crash", "crashed": "crash",
    "freeze": "freeze", "freezes": "freeze", "froze": "freeze", "frozen": "freeze",
    "hang": "hang", "hangs": "hang", "hung": "hang",
    "fail": "fail", "fails": "fail", "failed": "fail",
    "stop": "stop", "stops": "stop", "stopped": "stop",
    "exit": "exit", "exits": "exit", "exited": "exit",
    "quit": "quit", "quits": "quit",
    "terminate": "terminate", "terminates": "terminate", "terminated": "terminate",
    "disappear": "disappear", "disappears": "disappear", "disappeared": "disappear",
    "display": "display", "displays": "display", "displayed": "display",
    "show": "show", "shows": "show", "showed": "show", "shown": "show",
    "print": "print", "prints": "print", "printed": "print",
    "return": "return", "returns": "return", "returned": "return",
    "throw": "throw", "throws": "throw", "threw": "throw",
    "raise": "raise", "raises": "raise", "raised": "raise",
    "open": "open", "opens": "open", "opened": "open",
    "respond": "respond", "responds": "respond", "responded": "respond",
    "load": "load", "loads": "load", "loaded": "load",
    "save": "save", "saves": "save", "saved": "save",
}
# Positive observed forms are the inflected forms only (closes, closed, ...) plus "quit" (identical past form); a bare
# lemma after a subject ("the app close") is not an accepted observation.
_POSITIVE_FORMS = "|".join(sorted((f for f in _OUTCOME_FORMS if f != _OUTCOME_FORMS[f] or f == "quit"),
                                  key=len, reverse=True))
_LEMMAS = "|".join(sorted(set(_OUTCOME_FORMS.values()), key=len, reverse=True))
_NEGATION = r"(?:did not|didn't|does not|doesn't|never)"
_COND_PREFIX = r"(?:(?P<same>for the same (?P<scond>[a-z0-9][\w-]*(?: [a-z0-9][\w-]*){0,2}) attempt)|" \
               r"(?:after|when|once|upon) (?P<cond>[^,]+)), "
_OBSERVATION = re.compile(rf"^(?:{_COND_PREFIX})?(?P<subj>{_NP}) (?:(?P<neg>{_NEGATION}) (?P<nlemma>{_LEMMAS})|"
                          rf"(?P<verb>{_POSITIVE_FORMS}))\b(?P<rest>.*)$")
_OBS_NOUN = re.compile(r"^(?P<subj>[a-z][\w-]*(?: [a-z][\w-]*){0,2}) (?P<noun>crash|crashes|failure|error|freeze|hang)$")
# WO-018: literal error output syntax only (keyword [code]: text, or a traceback header).
# WO-019: the optional code slot must be a single digit-bearing code token; an ordinary word there is not a code.
_ERROR_CODE = r"(?=[a-z0-9._\-]*\d)[a-z0-9][\w.\-]*"
_OBS_OUTPUT = re.compile(rf"^(?:(?:fatal(?: error)?|error|exception|[a-z][\w.]*(?:error|exception))(?: {_ERROR_CODE})?"
                         r": \S.*|traceback \(most recent call last\):?)$")
# WO-018: verbs whose object is the result (literal output required) vs verbs that carry the outcome themselves.
_CONTENT_LEMMAS = {"display", "show", "print", "return", "throw", "raise"}
_PATIENT_LEMMAS = {"crash", "close", "freeze", "hang", "stop", "exit", "quit", "terminate"}
_LITERAL_OUTPUT = re.compile(r"^(?::\s*\S.*|\s*[\"“'].+[\"”'])$")
_TIMING = r"(?: (?:immediately|again|instantly|suddenly|unexpectedly|completely|silently|right away|every time|each time|always))?"
_COND_TAIL = r"(?: (?:after|when|once|upon|during|on|at|before) [a-z0-9][\w\-' ]{0,60})?"
_PATIENT_OBJ = r"(?: (?:the|this|my|an?|its|our|their) [a-z0-9][\w-]*(?: [a-z0-9][\w-]*){0,2})?"
_STATE_TAIL = re.compile(rf"^{_TIMING}{_COND_TAIL}$")
_PATIENT_TAIL = re.compile(rf"^{_PATIENT_OBJ}{_TIMING}{_COND_TAIL}$")
_GENERAL_RESULT = (r"(?:returned|returns|produced|produces|gave|gives|showed|shows|displayed|displays|printed|prints) "
                   r"(?:a |an |the |some )?(?:wrong|incorrect|bad|broken) "
                   r"(?:result|results|output|outputs|value|values|answer|answers|response|data)")
_VAGUE_RESULT = [
    re.compile(rf"^{_NP} (?:does not|doesn't|did not|didn't) (?:work|function)"
               r"(?: (?:properly|correctly|right|well|fine|normally|as expected|at all))?$"),
    re.compile(rf"^{_NP} (?:is|was|seems|looks) (?:broken|wrong)$"),
    re.compile(rf"^{_NP} {_GENERAL_RESULT}$"),  # WO-018: general evaluative object only
]
_EXPECT = [
    re.compile(rf"^(?:after|when|once|upon) [^,]+, {_NP} should (?:not )?{_PRED}$"),
    re.compile(rf"^{_NP} should (?:not )?{_PRED}(?: (?:after|when|once|upon) {_PRED})?$"),
    re.compile(rf"^(?:i|we) expected {_NP} to (?:not )?{_PRED}(?: (?:after|when|once|upon) {_PRED})?$"),
    re.compile(r"^(?:it|this|that|everything) should (?:just )?(?:work|function)"
               r"(?: (?:properly|correctly|fine|normally|as expected|as intended))?$"),
]
_INTENT = re.compile(rf"^{_NP} (?:was|is|were|are) (?:designed|meant|intended|supposed) to {_PRED}"
                     rf"(?: (?:after|when|once|upon) {_PRED})?$")
_VERSION = r"(?:version |v)?\d[\w.\-]*"
_ENV = [
    re.compile(rf"^(?:(?:i am|i'm|we are) )?(?:running|using|on) {_VERSION}(?: on [a-z][\w.\- ]{{0,40}})?$"),
    re.compile(rf"^{_VERSION} on [a-z][\w.\- ]{{0,40}}$"),
]
_ACTION_VERBS = ("opened|clicked|selected|pressed|chose|typed|entered|ran|started|launched|saved|loaded|created|"
                 "uploaded|downloaded|tapped|dragged|dropped|installed|upgraded|updated|closed|exported|imported|"
                 "printed|navigated|went|tried|attempted|used|enabled|disabled|set|changed|edited|deleted|added|"
                 "removed|copied|pasted")
_ACTION = re.compile(rf"^(?:i|we) (?:then |also |first |again )?(?:{_ACTION_VERBS})\b(?P<rest>.*)$")
# WO-018 positive action grammar (whole statement) and output-producing actions whose object may be the result.
_ACT_OBJ = (r"(?:(?:the|a|an|my|its|our|their|this|that|some|no|all) )?[a-z0-9][\w.\-]*"
            r"(?: [a-z0-9][\w.\-]*){0,3}")
_ACT_CLAUSE = (rf"(?:then |also |first |again )?(?:{_ACTION_VERBS})(?: {_ACT_OBJ})?"
               rf"(?: with {_ACT_OBJ}(?: and {_ACT_OBJ})*(?: enabled| disabled)?)?")
_ACTION_FULL = re.compile(rf"^(?:i|we) {_ACT_CLAUSE}(?:(?:, and|,| and) {_ACT_CLAUSE})*$")
_OUTPUT_ACTION_WITH_OBJECT = re.compile(r"\b(?:exported|saved|printed|downloaded|created) (?!and\b)[a-z0-9]")
_FREQUENCY = re.compile(rf"^(?:it|this) (?:happens|occurs|happened|occurred) (?:every time|each time|always|"
                        rf"consistently|sometimes|often|occasionally|intermittently|reliably)(?: on {_VERSION})?$")
# Words that would make an action statement also report an outcome (it must then be treated as unknown).
_OUTCOME_WORD = re.compile(rf"\b(?:{'|'.join(sorted(_OUTCOME_FORMS, key=len, reverse=True))}|work|works|worked|"
                           r"working|error|errors|exception|warning|fatal|crash|nothing|happened|happens|broken|"
                           r"wrong|not|n't|never)\b")
_PRONOUN_SUBJECTS = {"it", "this", "that", "they", "everything", "something", "nothing"}


@dataclass(frozen=True)
class Statement:
    text: str                 # exact supplied characters, surrounding whitespace removed
    source: str               # "title" or "raw_body"
    line: Optional[int]       # raw_body line (split on LF), None for the title
    kind: str = "unknown"     # observation, vague, expectation, intent, environment, action, frequency, heading, ...
    subject: str = ""
    lemma: str = ""
    negated: bool = False
    condition: Optional[str] = None
    same_attempt: bool = False


@dataclass(frozen=True)
class C4Assessment:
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


def _with(st: Statement, kind: str, **kw) -> Statement:
    return Statement(st.text, st.source, st.line, kind, **kw)


def _classify(st: Statement) -> Statement:
    n = _norm(st.text)
    heading = _HEADING.match(n)
    if heading:
        label = heading.group("label").rstrip("?:").strip()
        return _with(st, "heading" if label in _KNOWN_HEADINGS else "unknown")
    if _REFERENCE.search(n):
        return _with(st, "reference")
    if any(p.match(n) for p in _VAGUE_RESULT):
        return _with(st, "vague")
    if any(p.match(n) for p in _EXPECT):
        return _with(st, "expectation")
    if _INTENT.match(n):
        return _with(st, "intent")
    if _NORMATIVE.search(n):
        return _with(st, "unknown")
    if any(p.match(n) for p in _ENV):
        return _with(st, "environment")
    action = _ACTION.match(n)
    if action:
        rest = action.group("rest")
        supported = (_ACTION_FULL.match(n) and not _OUTPUT_ACTION_WITH_OBJECT.search(n)
                     and not _OUTCOME_WORD.search(rest) and not _CONTRAST.search(rest))
        return _with(st, "action" if supported else "unknown")
    if _FREQUENCY.match(n):
        return _with(st, "frequency")
    m = _OBSERVATION.match(n)
    if m:
        rest = m.group("rest")
        if _CONTRAST.search(rest) or _INFINITIVE_TAIL.search(rest):
            return _with(st, "unknown")
        negated = bool(m.group("neg"))
        lemma = m.group("nlemma") if negated else _OUTCOME_FORMS[m.group("verb")]
        subj = m.group("subj")
        # correction 2: "the editor never closed" / "no longer closes" is a negated observation of "the editor"
        if not negated and re.search(r"\b(?:never|no longer|not|hardly|rarely|seldom|barely)$", subj):
            if not re.search(r"\b(?:never|no longer)$", subj):
                return _with(st, "unknown")
            subj, negated = re.sub(r"\s*\b(?:never|no longer)$", "", subj), True
        if lemma in _CONTENT_LEMMAS:
            recognized = bool(_LITERAL_OUTPUT.match(rest)) or (negated and bool(_STATE_TAIL.match(rest)))
        else:
            recognized = bool((_PATIENT_TAIL if lemma in _PATIENT_LEMMAS else _STATE_TAIL).match(rest))
        if not recognized:
            return _with(st, "unknown")  # WO-018: remainder not positively recognized; never guessed P
        cond = m.group("scond") or m.group("cond")
        return _with(st, "observation", subject=_strip_article(subj), lemma=lemma, negated=negated,
                     condition=_strip_article(cond) if cond else None, same_attempt=bool(m.group("same")))
    m = _OBS_NOUN.match(n)
    if m:
        return _with(st, "observation", subject=_strip_article(m.group("subj")), lemma=m.group("noun"))
    if _OBS_OUTPUT.match(n):
        return _with(st, "observation", subject="<output>", lemma="error")
    return _with(st, "unknown")


def _quote(st: Statement, explanation: str) -> IEEvidence:
    lines = IELines(start=st.line, end=st.line) if st.source == "raw_body" else None
    return IEEvidence(basis="quotation", source=st.source, section_id=None, lines=lines, quote=st.text,
                      explanation=explanation)


def _where(st: Statement) -> str:
    return "the title" if st.source == "title" else f"raw_body line {st.line}"


def _abstain(why: str) -> C4Assessment:
    reason = f"C4 could not be assessed by the {ENGINE}: {why}"
    return C4Assessment(
        "unevaluated", None,
        f"C4 was not evaluated. {why} No conclusion is drawn about whether the report states the observed behavior.",
        [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole title and raw_body were read; {why}")],
        reason)


def _opposed(a: Statement, b: Statement) -> bool:
    return (a.subject == b.subject and a.lemma == b.lemma and a.negated != b.negated
            and a.subject not in _PRONOUN_SUBJECTS | {"<output>"})


def _assess_statements(record: IEReportRecord) -> C4Assessment:
    statements = [_classify(s) for s in _statements(record)]
    substantive = [s for s in statements if s.kind != "heading"]
    if not substantive:
        return _abstain("the report contains no statements to assess.")
    references = [s for s in substantive if s.kind == "reference"]
    if references:
        return _abstain(f"{len(references)} statement(s) refer to external content that is not available in the "
                        f"report ({_rs.locations(references)}: \"{_rs.first_text(references)}\"), and no inline "
                        "statement established the observed result, so a stated result cannot be ruled in or out.")
    unknown = [s for s in substantive if s.kind == "unknown"]
    if unknown:
        return _abstain(f"{len(unknown)} statement(s) are outside the supported English statement patterns "
                        f"({_rs.locations(unknown)}) and may describe an observed result or a conflicting account.")

    observations = [s for s in substantive if s.kind == "observation"]
    for i, a in enumerate(observations):
        for b in observations[i + 1:]:
            if not _opposed(a, b):
                continue
            if a.same_attempt and b.same_attempt and a.condition == b.condition:
                return C4Assessment(
                    "concluded", "U",
                    "The report gives directly conflicting accounts of the same attempt "
                    f'("{a.text}" and "{b.text}"), so the actual result cannot be determined reliably.',
                    [_quote(a, f"One of two conflicting observed-behavior statements ({_where(a)})."),
                     _quote(b, f"The other of two conflicting observed-behavior statements ({_where(b)}).")],
                    None)
            if a.condition is not None and b.condition is not None and a.condition != b.condition:
                continue  # explicit different conditions: separate observations, not a conflict
            return _abstain("two statements describe opposite outcomes for the same subject, and the supported rules "
                            "cannot tell whether they refer to the same attempt.")
    if observations:
        return C4Assessment(
            "concluded", "P",
            "The report explicitly states what actually happened: " + " ".join(f'"{s.text}"' for s in observations),
            [_quote(s, f"Observed behavior stated in {_where(s)}.") for s in observations],
            None)

    vague = [s for s in substantive if s.kind == "vague"]
    general = (", except general statements that do not describe a distinct observable result (" +
               ", ".join(f'"{s.text}"' for s in vague) + ")") if vague else ""
    return C4Assessment(
        "concluded", "M",
        "Searched the complete title and raw_body for a statement of what actually happened. Every statement describes "
        f"the environment, actions, frequency, an expected or intended outcome{general}; no distinct observed result, "
        "symptom, output or error is stated, and none is inferred.",
        [IEEvidence(basis="absence_check", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation="Searched the title and raw_body for a distinct observed result; none found.")],
        None)


# --- WO-028: structured (issue-template) reports ------------------------------------------------------------------
# On a structured report (report_structure.parse(...).structured) the statement rules above run on the C4 view (template
# scaffolding, environment and meta-question sections set aside; code, logs and links stay visible because they may
# hold the actual result). If they do not conclude, direct support may come from an Observed/Description section: a
# sentence "<subject> <outcome verb> <...>" whose verb is a closed-set state verb (crashed, froze, closed, exited, ...)
# or a result verb (returns, raises, logs, takes, reads back as, ...) followed by a concrete detail (inline code, a
# number, quoted text, an exception name, empty/zero/null/inf ...), with no normative, vague, hedged or evaluator-
# addressed wording; or a literal error line in a fenced block of a Logs/Observed/Description section. A negated or
# "works fine"/"cannot reproduce" account of the same outcome anywhere in the report text keeps C4 unevaluated.
_S_ROLES = ("observed", "description", "other")
_S_STATE = (r"(?:crash|crashes|crashed|hangs|hung|freezes|froze|frozen|closes|closed|exits|exited|quits|stops|stopped|"
            r"terminates|terminated|disappears|disappeared)")
_S_VERB = re.compile(
    rf"(?<![\w\-./=`])(?:{_S_STATE}|returns|returned|raises|raised|throws|threw|fails|failed|logs|logged|prints|printed|shows|showed|"
    r"displays|displayed|produces|produced|gives|gave|reads back as|takes|took|loses|lost|ignores|ignored|emits|"
    r"emitted|outputs|overflows|overflowed|becomes|became|errors out|(?:does not|doesn't|did not|didn't|never) "
    r"(?:respond|load|open|save|display|show|print|return|start|appear|update|render|finish|complete))(?![\w\-/=`])", re.I)
_S_NORMATIVE = re.compile(r"\b(?:should|shouldn't|expected|expect|expects|must|supposed|ought|would like|want|wants)\b",
                          re.I)
_S_VAGUE = re.compile(r"\b(?:does not|doesn't|did not|didn't|is not|isn't) work(?:ing)?\b|\bnot working\b|"
                      r"\b(?:is|was|seems) (?:broken|wrong|buggy|weird)\b", re.I)
_S_PERSON = re.compile(r"^(?:i|we|you|they)\b", re.I)
_S_CONFLICT = re.compile(r"\bworks? (?:fine|correctly|as expected|normally)\b|\bworked (?:fine|correctly|as expected)\b|"
                         r"\bno (?:errors?|crash(?:es)?|problems?) (?:occurs?|appears?|happens?)\b|"
                         r"\b(?:cannot|can't|could not|couldn't|unable to) reproduce\b|\bnot reproducible\b|"
                         r"\b(?:does not|doesn't|did not|didn't) happen\b", re.I)
_S_ERROR_LINE = re.compile(r"^\s*(?:Traceback \(most recent call last\):?|(?:[A-Za-z_][\w.]*(?:Error|Exception)|Error|"
                           r"Exception|Fatal error|FATAL)(?: [A-Za-z0-9_.\-]*\d[\w.\-]*)?: \S.*)$")
_S_IRREGULAR = {"froze": "freeze", "frozen": "freeze", "hung": "hang", "threw": "throw", "took": "take", "lost": "lose",
                "gave": "give", "became": "become", "showed": "show", "crash": "crash"}
_S_TITLE_PREFIX = re.compile(r"^(?:\[[^\]]{1,40}\]\s*:?\s*|(?:BUG|Bug|bug)\s*:\s*)")
# a subject naming a reference, expected or theoretical value describes what should be, not what happened
_S_REFERENCE_SUBJECT = re.compile(r"\b(?:reference|expected|correct|mathematical|theoretical|desired|ideal|exact)\b", re.I)


def _s_observation(sentence: str):
    if (_S_NORMATIVE.search(sentence) or _S_VAGUE.search(sentence) or _rs.HEDGE.search(sentence)
            or _rs.EVALUATOR_TEXT.search(sentence) or _rs.is_question(sentence)):  # WO-032: also "...?**"
        return None
    # correction 1: a verb inside inline code or inside a hyphenated/option token ("--crash-reporter-id") is not a predicate
    m = next((x for x in _S_VERB.finditer(_rs.mask_inline_code(sentence))
              if not re.match(r"\s+by\b", sentence[x.end():])), None)
    if not m:  # a passive participle ("the values returned by X") is not the predicate
        return None
    subject = sentence[:m.start()].strip()
    if not re.search(r"\w", subject) or len(subject.split()) > 30 or _S_PERSON.match(subject) \
            or _S_REFERENCE_SUBJECT.search(subject):
        return None
    if re.fullmatch(_S_STATE, m.group(0), re.I) or _rs.has_concrete_detail(sentence[m.end():]):
        return m
    return None


def _s_base(verb: str) -> str:
    w = verb.split()[-1].lower() if verb.lower().startswith(("does", "did", "never")) else verb.split()[0].lower()
    return _S_IRREGULAR.get(w) or re.sub(r"(?:es|ed|s)$", "", w)


def _keep(u) -> bool:
    if u.kind in _rs.SCAFFOLDING or u.kind == "checkbox" or u.role in ("meta", "environment"):
        return False
    return True


def _support(record, rs):
    cands = []
    title = record.title.strip()
    t = title[_S_TITLE_PREFIX.match(title).end():] if _S_TITLE_PREFIX.match(title) else title
    if t and _s_observation(t) and not _rs.wrong_role(t):  # WO-032 evidence-role guard
        cands.append(("title", None, t, _s_observation(t), "Observed behavior stated in the title."))
    for u, sent in _rs.content_sentences(rs, _S_ROLES):
        if _rs.wrong_role(sent, rs, u):  # WO-032: never support from a question/control/negated/reference/fragment
            continue
        if _rs.depends_on_external(sent):  # REAL25: only the sentence that needs external material is scoped out
            continue
        m = _s_observation(sent)
        if m:
            cands.append(("raw_body", u.line, sent, m, f"Observed behavior stated in raw_body line {u.line} "
                                                         f"({u.role} section)."))
    for role, block in _rs.fences(rs):
        if role in _S_ROLES + ("logs",):
            for u in block:
                if _S_ERROR_LINE.match(u.text):
                    cands.append(("raw_body", u.line, u.text.strip(), None,
                                  f"Literal error output in a code block at raw_body line {u.line} ({role} section)."))
    if not cands:
        sd = _rs.static_doc_defect(record, rs)
        if sd is None:
            return None
        items = [_rs.quotation(src, line, line, quote, f"Incorrect documentation/code content stated in raw_body line "
                                                       f"{line} (static defect; the location was not accessed).")
                 for src, line, quote in sd.statements]
        return items, None, ("The report states the incorrect content it observed at the documented location: "
                             + " ".join(f'"{i.quote}"' for i in items)
                             + " This records what the report states; it is not independently verified.")
    texts = [title] + [s for _, s in _rs.content_sentences(rs, _S_ROLES + ("steps", "expected"))]
    conflict = next((x for x in texts if _S_CONFLICT.search(x)), None)
    bases = sorted({_s_base(m.group(0)) for _, _, _, m, _ in cands if m is not None})
    if bases and conflict is None:  # one combined pattern: linear in the report size
        neg = re.compile(rf"\b(?:did not|didn't|does not|doesn't|never|no longer)\s+(?:{'|'.join(map(re.escape, bases))})",
                         re.I)
        conflict = next((x for x in texts if neg.search(x)), None)
    if conflict is not None:
        return [], f'The report also contains an opposite or non-reproducing account ("{conflict}").', ""
    items = [_rs.quotation(src, line, line, q, e) for src, line, q, _, e in cands]
    summary = ("The report states what actually happened (structured report, WO-028): "
               + " ".join(f'"{q}"' for _, _, q, _, _ in cands)
               + " This records what the report states; it is not independently verified.")
    return items, None, summary


def assess(record: IEReportRecord) -> C4Assessment:
    rs = _rs.parse(record.title, record.raw_body)
    if not rs.structured:  # flat text: the WO-017..WO-019 statement rules first, then direct support (REAL25 batch)
        return _rs.apply_flat(record, rs, "C4", "states the observed behavior", _assess_statements, _support)
    return _rs.apply_structure(record, rs, "C4", "states the observed behavior", _assess_statements, _keep, _support)
