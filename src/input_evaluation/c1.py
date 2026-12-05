"""Bounded local C1 (bug description) assessor - WO-021.

WO-028 (APR-WO028-2026-11-26-01): on a structured issue-template report (report_structure.parse(...).structured)
the WO-028 section at the end of this module applies (criterion view + direct section-role support); flat text
keeps the rules below unchanged.

Deterministic English pattern rules, independent of c3.py and c4.py (it neither calls them nor uses their ratings). No
model, network or external data. It reads the complete immutable title and raw_body, splits them into statements
(lines, then sentence ends) and classifies every statement. E4 C1: P needs both the affected feature/component and the
specific failure; a missing component, a general term ('broken', 'wrong', 'does not work'), actions or expectations alone
are M; contradictory accounts are U. N/A is not implemented.

Statement classes (case-insensitive, ordinary whitespace):
  * failure      - "[<condition prefix>, ]<subject> <failure verb> [<tail>]": a specific failure stated by an inflected
                   failure verb (crashes, closed, froze, hangs, failed, stopped, exited, quit, terminated, disappeared)
                   with an optional short patient object, timing word and condition tail; a content verb (displayed,
                   showed, printed, returned, threw, raised) whose literal output (after ":" or in quotes) is itself
                   literal error output (correction 1: other output such as a success message or "200 OK" is not a
                   failure and is unknown); a missing
                   response "did not / does not / never respond|load|open|save|display|show|print|return";
                   "<feature> crash|crashes|failure|freeze|hang" (noun form); literal error output
                   ("Error E42: ...", "ValueError: ...", "Traceback (most recent call last)") - a failure without a
                   component. Condition prefixes: "After|When|Once|Upon <condition>," and "For the same <X> attempt,".
  * non-failure  - an explicit negation of a failure verb ("the editor did not crash"); it never supports P but
                   participates in conflict detection.
  * component    - the failure's subject noun phrase when it is not a pronoun (impersonal or personal: it, we, you,
                   they, ...) or a generic placeholder noun. Only an impersonal pronoun subject (it/this/that) is bound,
                   and only to a title that is a positively recognized bare component noun phrase: optional determiner,
                   modifiers and a head from a closed set of software-component nouns ("Export button", "Search box").
                   Correction 1: a title that is a proposition ("Everything works", "The exporter works") or any other
                   unrecognized short phrase is not a component name and is unknown.
  * neutral      - environment, action, frequency, expectation ("should ...", "I expected ..."), design intent, vague
                   result ("<subject> is/was broken|wrong", "<subject> does not work", "returned a wrong result"),
                   a generic title topic ("Export issue", "Issue": head issue/problem/bug/...), known headings.
  * reference    - external material (linked/attached specification, documentation, see ...).
  * anything else is unknown (including report text that issues instructions - report text is data).

Decision rules:
  1. No statements, any reference or any unknown statement -> unevaluated (unsupported_content).
  2. A failure/non-failure pair with the same subject and lemma but opposite polarity: both explicitly "For the same <X>
     attempt" with the same X -> U quoting both; explicit different conditions -> no conflict; otherwise unevaluated.
  3. At least one failure with an identified component -> P, quoting each such statement exactly (and the title that
     supplies a bound pronoun's component).
  4. Otherwise (no failure, failures without a component, vague results, actions, expectations) -> M with a whole-report
     absence_check.
"""
import re
from dataclasses import dataclass
from typing import Optional

from integration.models import IEEvidence, IELines, IEReportRecord

from . import report_structure as _rs

ENGINE = "local English C1 rules (WO-021 supported subset)"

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

_DET = r"(?:the|this|my|an?|its|our|their)"
_NP = rf"(?:{_DET} )?[a-z0-9][\w-]*(?: [a-z0-9][\w-]*){{0,3}}"
_PRED = r"[a-z][\w-]*(?: [a-z][\w-]*){0,3}"
_PRONOUNS = {"it", "this", "that", "they", "these", "those", "everything", "something", "nothing", "he", "she",
             "we", "you", "i", "us", "me", "them", "him", "her", "someone", "somebody", "anyone", "nobody"}
_BINDABLE_PRONOUNS = {"it", "this", "that"}  # only impersonal pronouns may refer to a component title
# Correction 1: closed set of software-component head nouns for a bare component title (positive recognition).
_COMPONENT_HEADS = {
    "button", "buttons", "box", "panel", "dialog", "window", "menu", "page", "tab", "field", "form", "editor", "app",
    "application", "toolbar", "sidebar", "view", "screen", "list", "table", "icon", "widget", "bar", "pane", "modal",
    "popup", "exporter", "importer", "viewer", "plugin", "extension", "service", "server", "client", "module",
    "component", "feature", "command", "shortcut", "settings", "option", "picker", "selector", "uploader",
    "downloader", "installer", "updater", "player", "terminal", "console", "tree", "grid", "chart", "calendar",
    "dropdown", "checkbox", "slider", "search", "login", "export", "import", "preview", "inspector", "debugger"}
_GENERIC_HEADS = {"issue", "issues", "problem", "problems", "bug", "bugs", "error", "errors", "thing", "things",
                  "result", "results", "output", "report", "question", "request", "help", "behavior", "behaviour"}

_FAILURE_FORMS = {
    "crashes": "crash", "crashed": "crash", "closes": "close", "closed": "close", "freezes": "freeze",
    "froze": "freeze", "frozen": "freeze", "hangs": "hang", "hung": "hang", "fails": "fail", "failed": "fail",
    "stops": "stop", "stopped": "stop", "exits": "exit", "exited": "exit", "quits": "quit", "quit": "quit",
    "terminates": "terminate", "terminated": "terminate", "disappears": "disappear", "disappeared": "disappear",
}
_FAILURE_LEMMAS = sorted(set(_FAILURE_FORMS.values()), key=len, reverse=True)
_CONTENT_FORMS = {"displays": "display", "displayed": "display", "shows": "show", "showed": "show", "shown": "show",
                  "prints": "print", "printed": "print", "returns": "return", "returned": "return",
                  "throws": "throw", "threw": "throw", "raises": "raise", "raised": "raise"}
_MISSING_RESPONSE_LEMMAS = ["respond", "load", "open", "save", "display", "show", "print", "return"]
_PATIENT_LEMMAS = {"crash", "close", "freeze", "hang", "stop", "exit", "quit", "terminate"}
_NEGATION = r"(?:did not|didn't|does not|doesn't|never)"
_COND_PREFIX = (r"(?:(?P<same>for the same (?P<scond>[a-z0-9][\w-]*(?: [a-z0-9][\w-]*){0,2}) attempt)|"
                r"(?:after|when|once|upon) (?P<cond>[^,]+)), ")
_POS = "|".join(sorted(list(_FAILURE_FORMS) + list(_CONTENT_FORMS), key=len, reverse=True))
_NEG_LEMMAS = "|".join(sorted(set(_FAILURE_LEMMAS) | set(_MISSING_RESPONSE_LEMMAS), key=len, reverse=True))
_STATEMENT = re.compile(rf"^(?:{_COND_PREFIX})?(?P<subj>{_NP}) (?:(?P<neg>{_NEGATION}) (?P<nlemma>{_NEG_LEMMAS})|"
                        rf"(?P<verb>{_POS}))\b(?P<rest>.*)$")
_TIMING = (r"(?: (?:immediately|again|instantly|suddenly|unexpectedly|completely|silently|right away|every time|"
           r"each time|always))?")
_COND_TAIL = r"(?: (?:after|when|once|upon|during|on|at|before) [a-z0-9][\w\-' ]{0,60})?"
_PATIENT_OBJ = rf"(?: {_DET} [a-z0-9][\w-]*(?: [a-z0-9][\w-]*){{0,2}})?"
_STATE_TAIL = re.compile(rf"^{_TIMING}{_COND_TAIL}$")
_PATIENT_TAIL = re.compile(rf"^{_PATIENT_OBJ}{_TIMING}{_COND_TAIL}$")
_LITERAL_OUTPUT = re.compile(r"^(?::\s*\S.*|\s*[\"“'].+[\"”'])$")
_NOUN_FAILURE = re.compile(r"^(?P<subj>[a-z][\w-]*(?: [a-z][\w-]*){0,2}) (?:crash|crashes|failure|freeze|hang)$")
_ERROR_CODE = r"(?=[a-z0-9._\-]*\d)[a-z0-9][\w.\-]*"
_ERROR_OUTPUT = re.compile(rf"^(?:(?:fatal(?: error)?|error|exception|[a-z][\w.]*(?:error|exception))(?: {_ERROR_CODE})?"
                           r": \S.*|traceback \(most recent call last\):?)$")
_VAGUE = [
    re.compile(rf"^{_NP} (?:does not|doesn't|did not|didn't) (?:work|function)"
               r"(?: (?:properly|correctly|right|well|fine|normally|as expected|at all))?$"),
    re.compile(rf"^{_NP} (?:is|was|seems|looks|became) (?:broken|wrong|buggy)$"),
    re.compile(rf"^{_NP} (?:returned|returns|produced|produces|gave|gives|showed|shows|displayed|displays) "
               r"(?:a |an |the |some )?(?:wrong|incorrect|bad|broken) "
               r"(?:result|results|output|outputs|value|values|answer|answers|response|data)$"),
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
_ACT_OBJ = (r"(?:(?:the|a|an|my|its|our|their|this|that|some|no|all) )?[a-z0-9][\w.\-]*"
            r"(?: [a-z0-9][\w.\-]*){0,3}")
_ACT_CLAUSE = (rf"(?:then |also |first |again )?(?:{_ACTION_VERBS})(?: {_ACT_OBJ})?"
               rf"(?: with {_ACT_OBJ}(?: and {_ACT_OBJ})*(?: enabled| disabled)?)?")
_ACTION = re.compile(rf"^(?:i|we) {_ACT_CLAUSE}(?:(?:, and|,| and) {_ACT_CLAUSE})*$")
# An action statement that also mentions an outcome may hide a failure; it is then unknown, not neutral.
_OUTCOME_WORD = re.compile(rf"\b(?:{'|'.join(sorted(list(_FAILURE_FORMS) + list(_CONTENT_FORMS), key=len, reverse=True))}|"
                           r"crash|work|works|worked|error|errors|exception|fatal|broken|wrong|not|n't|never|nothing|"
                           r"happened|happens)\b")
_OUTPUT_ACTION_WITH_OBJECT = re.compile(r"\b(?:exported|saved|printed|downloaded|created) (?!and\b)[a-z0-9]")
_FREQUENCY = re.compile(rf"^(?:it|this) (?:happens|occurs|happened|occurred) (?:every time|each time|always|"
                        rf"consistently|sometimes|often|occasionally|intermittently|reliably)(?: on {_VERSION})?$")
_TOPIC = re.compile(rf"^(?:{_DET} )?[a-z][\w-]*(?: [a-z][\w-]*){{0,3}}$")  # title-only short phrase candidate


@dataclass(frozen=True)
class Statement:
    text: str                  # exact supplied characters, surrounding whitespace removed
    source: str                # "title" or "raw_body"
    line: Optional[int]        # raw_body line (split on LF), None for the title
    kind: str = "unknown"      # failure, non_failure, neutral, topic, heading, reference, unknown
    subject: str = ""          # normalized subject without article ("" when none)
    lemma: str = ""
    negated: bool = False
    condition: Optional[str] = None
    same_attempt: bool = False


@dataclass(frozen=True)
class C1Assessment:
    evaluation_status: str     # "concluded" or "unevaluated"
    rating: Optional[str]      # "P", "M", "U" or None
    explanation: str
    evidence: list
    reason: Optional[str]      # unevaluated reason message (code is unsupported_content)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower().rstrip(".!").strip()


def _strip_article(np: str) -> str:
    return re.sub(rf"^{_DET} ", "", np.strip())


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
    if any(p.match(n) for p in _VAGUE) or any(p.match(n) for p in _EXPECT) or _INTENT.match(n):
        return _with(st, "neutral")
    if _NORMATIVE.search(n):
        return _with(st, "unknown")
    if any(p.match(n) for p in _ENV) or _FREQUENCY.match(n):
        return _with(st, "neutral")
    if re.match(rf"^(?:i|we) (?:then |also |first |again )?(?:{_ACTION_VERBS})\b", n):
        supported = (_ACTION.match(n) and not _OUTPUT_ACTION_WITH_OBJECT.search(n)
                     and not _OUTCOME_WORD.search(n.split(" ", 2)[-1]) and not _CONTRAST.search(n))
        return _with(st, "neutral" if supported else "unknown")
    m = _STATEMENT.match(n)
    if m:
        rest = m.group("rest")
        if _CONTRAST.search(rest) or _INFINITIVE_TAIL.search(rest):
            return _with(st, "unknown")
        negated = bool(m.group("neg"))
        subj = m.group("subj")
        # correction 2: "the editor never closed" / "no longer crashes" negates a failure verb of "the editor"
        if not negated and re.search(r"\b(?:never|no longer|not|hardly|rarely|seldom|barely)$", subj):
            if not re.search(r"\b(?:never|no longer)$", subj) or m.group("verb") not in _FAILURE_FORMS:
                return _with(st, "unknown")
            subj = re.sub(r"\s*\b(?:never|no longer)$", "", subj)
            if not _STATE_TAIL.match(rest):
                return _with(st, "unknown")
            cond = m.group("scond") or m.group("cond")
            return _with(st, "non_failure", subject=_strip_article(subj), lemma=_FAILURE_FORMS[m.group("verb")],
                         negated=True, condition=_strip_article(cond) if cond else None,
                         same_attempt=bool(m.group("same")))
        if negated:
            lemma = m.group("nlemma")
            if not _STATE_TAIL.match(rest):
                return _with(st, "unknown")
            # A negated failure verb states that the failure did not happen; a negated response verb is a failure.
            kind = "non_failure" if lemma in _FAILURE_LEMMAS else "failure"
        else:
            verb = m.group("verb")
            if verb in _CONTENT_FORMS:
                lemma = _CONTENT_FORMS[verb]
                if not _LITERAL_OUTPUT.match(rest) or not _ERROR_OUTPUT.match(_literal_text(rest)):
                    return _with(st, "unknown")  # correction 1: only literal error output is a failure
            else:
                lemma = _FAILURE_FORMS[verb]
                if not (_PATIENT_TAIL if lemma in _PATIENT_LEMMAS else _STATE_TAIL).match(rest):
                    return _with(st, "unknown")
            kind = "failure"
        cond = m.group("scond") or m.group("cond")
        return _with(st, kind, subject=_strip_article(m.group("subj")), lemma=lemma, negated=negated,
                     condition=_strip_article(cond) if cond else None, same_attempt=bool(m.group("same")))
    m = _NOUN_FAILURE.match(n)
    if m:
        return _with(st, "failure", subject=_strip_article(m.group("subj")), lemma="crash")
    if _ERROR_OUTPUT.match(n):
        return _with(st, "failure", subject="", lemma="error-output")
    if st.source == "title" and _TOPIC.match(n):
        head = n.split()[-1]
        if head in _GENERIC_HEADS:
            return _with(st, "neutral")  # generic topic ("Export issue"): names no specific component
        if head in _COMPONENT_HEADS:
            return _with(st, "topic", subject=_strip_article(n))
    return _with(st, "unknown")  # correction 1: propositions/unrecognized phrases are never component names


def _literal_text(rest: str) -> str:
    """The literal output of a content verb, without the leading colon or surrounding quotes."""
    t = rest.strip()
    if t.startswith(":"):
        return t[1:].strip()
    return t.strip("\"“”'").strip()


def _has_component(subject: str) -> bool:
    return bool(subject) and subject not in _PRONOUNS and subject.split()[-1] not in _GENERIC_HEADS


def _quote(st: Statement, explanation: str) -> IEEvidence:
    lines = IELines(start=st.line, end=st.line) if st.source == "raw_body" else None
    return IEEvidence(basis="quotation", source=st.source, section_id=None, lines=lines, quote=st.text,
                      explanation=explanation)


def _where(st: Statement) -> str:
    return "the title" if st.source == "title" else f"raw_body line {st.line}"


def _abstain(why: str) -> C1Assessment:
    reason = f"C1 could not be assessed by the {ENGINE}: {why}"
    return C1Assessment(
        "unevaluated", None,
        f"C1 was not evaluated. {why} No conclusion is drawn about whether the report describes the bug.",
        [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole title and raw_body were read; {why}")],
        reason)


def _assess_statements(record: IEReportRecord) -> C1Assessment:
    statements = [_classify(s) for s in _statements(record)]
    substantive = [s for s in statements if s.kind != "heading"]
    if not substantive:
        return _abstain("the report contains no statements to assess.")
    references = [s for s in substantive if s.kind == "reference"]
    if references:
        return _abstain(f"{len(references)} statement(s) depend on external material that is not available in the "
                        f"report ({_rs.locations(references)}: \"{_rs.first_text(references)}\"), and the remaining "
                        "inline statements did not establish the component and the failure, so the described problem "
                        "cannot be interpreted reliably.")
    unknown = [s for s in substantive if s.kind == "unknown"]
    if unknown:
        return _abstain(f"{len(unknown)} statement(s) are outside the supported English statement patterns "
                        f"({_rs.locations(unknown)}) and may describe the affected component, the failure or a "
                        "conflicting account.")

    # A pronoun subject is bound only to a title that is a bare, non-generic component noun phrase.
    topics = [s for s in substantive if s.kind == "topic" and _has_component(s.subject)]
    antecedent = topics[0] if len(topics) == 1 else None
    resolved = []
    for s in substantive:
        if s.kind in ("failure", "non_failure") and s.subject in _BINDABLE_PRONOUNS and antecedent is not None:
            resolved.append((s, antecedent.subject, antecedent))
        else:
            resolved.append((s, s.subject, None))

    accounts = [(s, subj) for s, subj, _ in resolved if s.kind in ("failure", "non_failure") and _has_component(subj)]
    for i, (a, sa) in enumerate(accounts):
        for b, sb in accounts[i + 1:]:
            if sa != sb or a.lemma != b.lemma or (a.kind == "failure") == (b.kind == "failure"):
                continue
            if a.same_attempt and b.same_attempt and a.condition == b.condition:
                return C1Assessment(
                    "concluded", "U",
                    "The report gives directly contradictory accounts of the same attempt "
                    f'("{a.text}" and "{b.text}"), so the reported problem cannot be determined.',
                    [_quote(a, f"One of two contradictory problem descriptions ({_where(a)})."),
                     _quote(b, f"The other of two contradictory problem descriptions ({_where(b)}).")],
                    None)
            if a.condition is not None and b.condition is not None and a.condition != b.condition:
                continue  # explicit different conditions: separate accounts, not a contradiction
            return _abstain("two statements give opposite accounts for the same component, and the supported rules "
                            "cannot tell whether they describe the same attempt.")

    described = [(s, subj, ante) for s, subj, ante in resolved if s.kind == "failure" and _has_component(subj)]
    if described:
        evidence, seen = [], set()
        for s, subj, ante in described:
            if ante is not None and id(ante) not in seen:
                seen.add(id(ante))
                evidence.append(_quote(ante, f"Affected component named in {_where(ante)}."))
            evidence.append(_quote(s, f"Specific failure of the {subj} stated in {_where(s)}."))
        return C1Assessment(
            "concluded", "P",
            "The report identifies the affected component and the specific failure: "
            + " ".join(f'"{s.text}"' + (f' (component "{ante.text}")' if ante is not None else "")
                       for s, _, ante in described),
            evidence, None)

    nameless = [s for s, subj, _ in resolved if s.kind == "failure"]
    detail = (" A failure is stated without identifying the affected component (" +
              ", ".join(f'"{s.text}"' for s in nameless) + ").") if nameless else ""
    return C1Assessment(
        "concluded", "M",
        "Searched the complete title and raw_body for a statement that identifies both the affected feature or component "
        "and a specific failure. The statements describe the environment, actions, expectations, general terms such as "
        f"'broken', or topics only;{detail} no component-plus-failure description is stated, and none is inferred.",
        [IEEvidence(basis="absence_check", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation="Searched the title and raw_body for an affected component together with a specific "
                                "failure; none found.")],
        None)


# --- WO-028: structured (issue-template) reports ------------------------------------------------------------------
# On a structured report the statement rules above run on the C1 view (template scaffolding, environment/meta answers,
# bare links and code without error output set aside). If they do not conclude, direct support is a sentence in the
# title (after a "[label]:"/"BUG:" prefix) or in an Observed/Description section that names the affected component -
# a code identifier (`tf.math.op`, `Frame.shift`, `name()`) or a subject whose head is one of the closed component
# nouns above - and states a specific failure: a closed-set failure/state verb, or a result verb (returns, raises,
# ignores, loses, logs, takes, ...) followed by a concrete detail. Normative, vague ("does not work"), hedged or
# evaluator-addressed wording never supports P. An opposite/non-reproducing account keeps C1 unevaluated.
_S_ROLES = ("observed", "description", "other")
_S_STATE = (r"(?:crash|crashes|crashed|hangs|hung|freezes|froze|frozen|closes|closed|exits|exited|quits|stops|stopped|"
            r"terminates|terminated|disappears|disappeared|fails|failed)")
_S_VERB = re.compile(
    rf"(?<![\w\-./=`])(?:{_S_STATE}|returns|returned|raises|raised|throws|threw|ignores|ignored|loses|lost|logs|logged|takes|took|"
    r"produces|produced|gives|gave|reads back as|overflows|overflowed|drops|dropped|skips|skipped|leaks|leaked|"
    r"truncates|truncated|violates|violated|blocks|blocked|prints|printed|shows|showed|displays|displayed|"
    r"omits|omitted|leaves out|left out|cuts off|(?:is|are|gets|get|got) cut off|removes|removed|deletes|deleted|"
    r"duplicates|duplicated|resets|corrupts|corrupted|misreports|misreported|"
    r"(?:does not|doesn't|did not|didn't|never) (?:respond|load|open|save|display|show|print|return|start|appear|"
    r"update|render|finish|complete|select|apply))(?![\w\-/=`])", re.I)
_S_BAD = re.compile(r"\b(?:should|shouldn't|expected|expect|expects|must|supposed|ought|would like|want|wants)\b|"
                    r"\b(?:does not|doesn't|did not|didn't|is not|isn't) work(?:ing)?\b|\bnot working\b|"
                    r"\b(?:is|was|seems) (?:broken|wrong|buggy|weird)\b", re.I)
_S_CONFLICT = re.compile(r"\bworks? (?:fine|correctly|as expected|normally)\b|\bworked (?:fine|correctly|as expected)\b|"
                         r"\b(?:cannot|can't|could not|couldn't|unable to) reproduce\b|\bnot reproducible\b|"
                         r"\b(?:does not|doesn't|did not|didn't) happen\b", re.I)
_S_TITLE_PREFIX = re.compile(r"^(?:\[[^\]]{1,40}\]\s*:?\s*|(?:BUG|Bug|bug)\s*:\s*)")
# a failure verb whose object names exactly what is mishandled ("ignores the struct-level validity bitmap")
_S_OBJECT_VERB = re.compile(r"(?:ignores|ignored|drops|dropped|skips|skipped|loses|lost|leaks|leaked|truncates|truncated|"
                            r"violates|violated|blocks|blocked|omits|omitted|leaves out|left out|cuts off|"
                            r"(?:is|are|gets|get|got) cut off|removes|removed|deletes|deleted|duplicates|duplicated|"
                            r"resets|corrupts|corrupted|misreports|misreported)", re.I)
# REAL25 batch: an adverb between the subject and the predicate ("`docker compose logs` silently drops ...") is not part
# of the component name; the head of a noun phrase comes before a relative clause/apposition ("A panel that uses ...").
_S_OUTPUT_VERB = re.compile(r"(?:returns|returned|prints|printed|shows|showed|displays|displayed|logs|logged|gives|gave|"
                            r"produces|produced|takes|took)", re.I)
_S_FAILURE_SIGNAL = re.compile(r"(?:Error|Exception|Traceback|FATAL|panic)\b|\b(?:error|errors|exception|fail\w*|crash\w*|"
                               r"invalid|incorrect\w*|wrong\w*|unexpected\w*|missing|empty|nothing|null|none|nan|inf|"
                               r"infinity|negative|zero|truncated|cut off|garbled|corrupt\w*|duplicate\w*|stale|"
                               r"instead of|rather than|not the|no longer|never|only)\b|\bbut\b", re.I)
_S_ADVERBS = re.compile(r"(?:\s+(?:silently|still|now|incorrectly|wrongly|sometimes|always|also|only|randomly|"
                        r"unexpectedly|immediately|consistently|completely|partially|occasionally|intermittently|"
                        r"repeatedly|quietly|instead|then|actually))+$", re.I)
_S_HEAD_STOP = re.compile(r"\s(?:that|which|who|whose|when|where|while|with|without|in|on|for|from|under|after|"
                          r"before|if)\b|\s?[(,]", re.I)
_S_REFERENCE_SUBJECT = re.compile(r"\b(?:reference|expected|correct|mathematical|theoretical|desired|ideal|exact)\b", re.I)
_S_ERROR_SIGNAL = re.compile(r"(?:Error|Exception|Traceback|FATAL|panic)\b|\b(?:error|crash|fail)", re.I)


def _s_component_failure(sentence: str):
    """(component text, verb) when the sentence names a component and a specific failure, else None."""
    if _S_BAD.search(sentence) or _rs.HEDGE.search(sentence) or _rs.EVALUATOR_TEXT.search(sentence) \
            or _rs.is_question(sentence):  # WO-032: also "...?**"
        return None
    # correction 1: a verb inside inline code or inside a hyphenated/option token ("--crash-reporter-id") is not a predicate
    m = next((x for x in _S_VERB.finditer(_rs.mask_inline_code(sentence))
              if not re.match(r"\s+by\b", sentence[x.end():])), None)
    if not m:  # a passive participle ("the values returned by X") is not the predicate
        return None
    subject = _S_ADVERBS.sub("", sentence[:m.start()].strip())
    if not subject or len(subject.split()) > 30 or re.match(r"^(?:i|we|you|they|it|this|that)\b", subject, re.I) \
            or _S_REFERENCE_SUBJECT.search(subject):
        return None
    words = re.findall(r"[a-z][\w-]*", subject.lower())
    head_np = _S_HEAD_STOP.split(subject, maxsplit=1)[0]
    head_words = re.findall(r"[a-z][\w-]*", _rs.mask_inline_code(head_np).lower())
    code = [c for _, _, c in _rs.inline_code_spans(head_np) if re.search(r"[A-Za-z]", c) and len(c.strip()) >= 2]
    named = (_rs.has_identifier(subject) or (words and words[-1] in _COMPONENT_HEADS) or bool(code)
             or (head_words and head_words[-1] in _COMPONENT_HEADS))
    rest = sentence[m.end():].strip()
    if _S_OUTPUT_VERB.fullmatch(m.group(0)) and not _S_FAILURE_SIGNAL.search(rest):
        return None  # REAL25: an output verb states a failure only with a failure/incorrectness signal ("200 OK" is not)
    specific = (re.fullmatch(_S_STATE, m.group(0), re.I) or _rs.has_concrete_detail(rest)
                or (_S_OBJECT_VERB.fullmatch(m.group(0)) and len(re.findall(r"[a-z][\w-]*", rest.lower())) >= 2))
    return (subject, m.group(0)) if named and specific else None


def _keep(u) -> bool:
    if u.kind in _rs.SCAFFOLDING or u.kind in ("checkbox", "link", "image") or u.role in ("meta", "environment"):
        return False
    if u.kind == "code":  # code is not the narrative description, unless it shows error output (kept, may hide U/P)
        return bool(_S_ERROR_SIGNAL.search(u.text))
    return True


def _support(record, rs):
    cands = []
    title = record.title.strip()
    t = title[_S_TITLE_PREFIX.match(title).end():] if _S_TITLE_PREFIX.match(title) else title
    verbs = []
    if t and _s_component_failure(t) and not _rs.wrong_role(t):  # WO-032 evidence-role guard
        cands.append(("title", None, t, "Affected component and specific failure stated in the title."))
        verbs.append(_s_component_failure(t)[1])
    for u, sent in _rs.content_sentences(rs, _S_ROLES):
        if _rs.wrong_role(sent, rs, u):  # WO-032: never support from a question/control/negated/reference/fragment
            continue
        if _rs.depends_on_external(sent):  # REAL25: only the sentence that needs external material is scoped out
            continue
        found = _s_component_failure(sent)
        if found:
            verbs.append(found[1])
            cands.append(("raw_body", u.line, sent, f"Affected component and specific failure stated in raw_body line "
                                                   f"{u.line} ({u.role} section)."))
    if not cands:
        sd = _rs.static_doc_defect(record, rs)
        if sd is None:
            return None
        items = _rs.static_quotes(sd, "the affected documentation/code location and its incorrect content.")
        return items, None, ("The report identifies the affected documentation/code location and states the incorrect "
                             "content there (static defect): " + " ".join(f'"{i.quote}"' for i in items)
                             + " The location was not accessed; nothing is inferred beyond these statements.")
    texts = [title] + [s for _, s in _rs.content_sentences(rs, _S_ROLES + ("steps", "expected"))]
    conflict = next((x for x in texts if _S_CONFLICT.search(x)), None)
    bases = set()
    for v in verbs:  # a negated account of the same failure verb (e.g. "did not close") is a possible contradiction
        w = v.split()[-1].lower() if v.lower().startswith(("does", "did", "never")) else v.split()[0].lower()
        bases.add(_FAILURE_FORMS.get(w) or _CONTENT_FORMS.get(w) or re.sub(r"(?:es|ed|s)$", "", w))
    if bases and conflict is None:  # one combined pattern: linear in the report size
        neg = re.compile(rf"\b(?:did not|didn't|does not|doesn't|never|no longer)\s+"
                         rf"(?:{'|'.join(map(re.escape, sorted(bases)))})", re.I)
        conflict = next((x for x in texts if neg.search(x)), None)
    if conflict is not None:
        return [], f'The report also contains an opposite or non-reproducing account ("{conflict}").', ""
    items = [_rs.quotation(src, line, line, q, e) for src, line, q, e in cands]
    summary = ("The report identifies the affected component and the specific failure (structured report, WO-028): "
               + " ".join(f'"{q}"' for _, _, q, _ in cands) + " Nothing is inferred beyond these statements.")
    return items, None, summary


def assess(record: IEReportRecord) -> C1Assessment:
    rs = _rs.parse(record.title, record.raw_body)
    if not rs.structured:  # flat text: the WO-021 statement rules first, then the same direct support (REAL25 batch)
        return _rs.apply_flat(record, rs, "C1", "describes the bug", _assess_statements, _support)
    return _rs.apply_structure(record, rs, "C1", "describes the bug", _assess_statements, _keep, _support)
