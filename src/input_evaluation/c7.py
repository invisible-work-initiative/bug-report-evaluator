"""Bounded local C7 (clarity and specificity) assessor - WO-023.

WO-028 (APR-WO028-2026-11-26-01): on a structured issue-template report (report_structure.parse(...).structured)
the WO-028 section at the end of this module applies (criterion view + direct section-role support); flat text
keeps the rules below unchanged.

Deterministic English pattern rules, independent of the other assessors (it neither calls them nor uses their ratings). No
model, network, execution or external data. It reads the complete immutable title and raw_body, splits them into
statements (lines, then sentence ends) and classifies every statement.

E4 C7 asks whether the relevant actions, objects, conditions and outcomes can be understood without unsupported
assumptions; unexplained vague terms (broken, slow, wrong, does not work) are M; internal contradiction or genuinely
uninterpretable meaning is U; minor grammar errors with a clear meaning do not fail; N/A normally never applies. The
absence of vague keywords alone never proves clarity: P requires that every statement fits a supported clear form.
Missing steps or environment are C2/C5 matters, not unclear wording, so they are not penalised here.

Statement classes (case-insensitive; an optional "Case <X>:" label scopes a statement):
  * step         - an imperative step "<verb> <object> ..." or first-person action "I/We <verb> ..." (one or more clauses
                   joined by ",", "and", "then") from a closed procedural verb set; it must not contain outcome words.
  * observation  - "[After|When|Once|If <condition>,] <subject> <outcome verb> [<object>] [<adverb>] [<after|when|on ...
                   tail>]" with an outcome verb such as close, crash, freeze, hang, stop, exit, fail, disappear, display,
                   ignore, stay/remain open (base, third-person or past form; "The editor close ..." stays clear).
  * output       - "<subject> displayed|showed|printed|returned: <text>", an error/exception line, a traceback header or
                   frame, "Actual output|Output: <text>", and known "<Field>: value" lines (version, OS, browser, input).
  * expectation  - "[After <x>,] <subject> should [not] <predicate>" and "I/We expected <subject> to <predicate>".
  * environment  - "[I am|We are] running|using <version/it> [on <platform>]", "<version> on <platform>", "It worked in
                   <version>".
  * frequency    - "It/This happens|occurs every time|always|sometimes|... [on <version>]".
  * vague        - "<subject> is|seems broken|wrong|slow|weird|buggy|not working", "<subject> does not work", "<subject>
                   stopped working", "<subject> behaves strangely", "Something is wrong with <subject>". It is explained
                   only by a statement giving the term's specific meaning, in place after ":" or elsewhere for a word of
                   the same subject: a latency term (slow, sluggish, laggy) by a timing measurement, any other vague term
                   by a specific outcome observation (WO-023 correction 1: an unrelated closure does not explain "slow").
  * measurement  - "<subject>|<-ing phrase> takes|took|lasts <number> <ms|s|seconds|minutes> [...]".
  * static       - "Static <defect|typo|error> at|in <file> line <n>." and "Inline text at that location: "<text>"."
  * topic        - a short title phrase without a finite verb ("The exporter works" is not a topic); known headings
                   are ignored. A person pronoun (I, we, you, ...) as the failing subject of an observation is unknown.
  * reference / instruction - external material (attached, link, see the ..., URL) or text addressing the evaluator
                   (rate, rubric, criteria, ignore the ...): the meaning cannot be judged from the report / report text is
                   data, never obeyed.
  * unknown      - anything else, including text ending in a dangling function word.

Decision rules:
  1. Any reference, instruction or unknown statement -> unevaluated (unsupported_content); a parser limitation is never U.
  2. Two observations of the same subject under the same condition (and case) with opposite outcomes (close/crash/exit
     versus stay/remain open or does not close) -> U quoting both. Different conditions are not a contradiction.
  3. Any unexplained vague statement, or no step/observation/expectation/static content at all -> M with a whole-report
     absence_check.
  4. Otherwise P, quoting every step, observation, measurement, expectation, inline-explained vague statement and static
     statement.
"""
import re
from dataclasses import dataclass
from typing import Optional

from integration.models import IEEvidence, IELines, IEReportRecord

from . import report_structure as _rs

ENGINE = "local English C7 rules (WO-023 supported subset)"

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_STEP_NUMBER_ONLY = re.compile(r"^\d{1,2}[.)]$")
_LABEL = re.compile(r"^(?:case (?P<case>[a-z0-9]{1,3}): )?(?:\d{1,2}[.)] )?(?P<body>.+)$")
_HEADING = re.compile(r"^#{1,6}\s*(?P<label>.*?)\s*#*$")
_KNOWN_HEADINGS = {
    "expected behavior", "expected behaviour", "expected result", "expected outcome", "actual behavior",
    "actual behaviour", "actual result", "observed behavior", "observed behaviour", "what happened",
    "steps to reproduce", "reproduction steps", "how to reproduce", "version", "versions", "environment",
    "evidence", "logs", "screenshots", "additional details", "additional context", "additional information",
    "other details", "description", "summary", "bug description",
}
_INSTRUCTION = re.compile(r"(?<!frame )(?<!bit )(?<!sample )(?<!refresh )\b(?:rate|rated|rating|ratings|rubric|criteria|"
                          r"criterion|evaluator|grade|graded|score|scored)\b|\bignore (?:the|all|any|previous|these|this)\b")
_REFERENCE = re.compile(r"https?://|www\.|\]\(|\b(?:attached|attachment|attachments|linked|link|url|uploaded|see|refer|"
                        r"video|recording)\b")
_DANGLING = re.compile(r"\b(?:if|when|and|or|but|the|a|an|to|of|with|because|then|than|so)$")
_STATIC_DECL = re.compile(r"^static (?:defect|typo|error|issue|text defect) (?:at|in) [\w./\-]+\.[a-z0-9]{1,6} line \d+$")
_STATIC_INLINE = re.compile(r"^inline (?:text|content) at (?:that|this) location: [\"“'].+[\"”']$")

_DET = r"(?:the|this|my|an?|its|our|their|that)"
_WORD = r"[a-z0-9][\w.\-]*"
_NP = rf"(?:{_DET} )?{_WORD}(?: {_WORD}){{0,3}}"
# A failing subject never absorbs an auxiliary or negation ("the editor does not close" is the negated outcome).
_SWORD = r"(?!(?:does|did|do|not|doesn't|didn't|don't|is|are|was|were|should|will|can|cannot)\b)[a-z0-9][\w.\-]*"
_SUBJ = rf"(?:{_DET} )?{_SWORD}(?: {_SWORD}){{0,3}}"
_PRED = r"[a-z][\w-]*(?: [a-z][\w-]*){0,4}"
_TAIL = r"(?: (?:after|when|once|upon|during|before|on|in|at|while|whenever|if|for|with) [a-z0-9][\w\-' .]{0,60})?"
_ADVERB = (r"(?: (?:immediately|again|instantly|suddenly|unexpectedly|completely|silently|every time|each time|always|"
           r"right away))?")

_CLOSE_FORMS = ("close|closes|closed|crash|crashes|crashed|exit|exits|exited|quit|quits|terminate|terminates|terminated|"
                "shut down|shuts down")
_OPEN_FORMS = ("stay open|stays open|stayed open|remain open|remains open|remained open|does not close|did not close|"
               "doesn't close|didn't close")
_OUTCOME = (rf"{_OPEN_FORMS}|{_CLOSE_FORMS}|freeze|freezes|froze|hang|hangs|hung|stop|stops|stopped|fail|fails|failed|"
            r"disappear|disappears|disappeared|display|displays|displayed|show|shows|showed|return|returns|returned|"
            r"throw|throws|threw|raise|raises|raised|ignore|ignores|ignored|reset|resets|lose|loses|lost|delete|deletes|"
            r"deleted|is not saved|was not saved|is not exported|was not exported")
_CONDITION = r"(?:(?P<cond>(?:after|when|once|if|whenever|upon) [^,]+), )?"
_OBSERVATION = re.compile(rf"^{_CONDITION}(?P<subj>{_SUBJ}) (?P<verb>{_OUTCOME})(?: (?P<obj>{_NP}))??{_ADVERB}"
                          rf"(?P<tail>{_TAIL})$")
_OUTPUT = [
    re.compile(rf"^(?:(?:after|when|once|upon) [^,]+, )?{_NP} (?:displayed|displays|showed|shows|printed|prints|returned|"
               r"returns|logged|logs|reported|reports|threw|throws|raised|raises): \S.*$"),
    re.compile(r"^(?:fatal error|error|exception|[a-z][\w.]*(?:error|exception))(?: (?=[\w.\-]*\d)\w[\w.\-]*)?: \S.*$"),
    re.compile(r"^traceback \(most recent call last\):?$"),
    re.compile(r"^file \"[^\"]+\", line \d+(?:, in \S+)?$"),
    re.compile(r"^(?:actual |observed |expected )?(?:output|result|response)(?: was| is)?: \S.*$"),
    re.compile(r"^(?:version|os|operating system|browser|platform|release|commit|runtime|input|sample input): \S.*$"),
]
_EXPECT = [
    re.compile(rf"^(?:after|when|once|upon) [^,]+, {_NP} should (?:not )?{_PRED}$"),
    re.compile(rf"^{_NP} should (?:not )?{_PRED}(?: (?:after|when|once|upon) {_PRED})?$"),
    re.compile(rf"^(?:i|we) expected {_NP} to (?:not )?{_PRED}(?: (?:after|when|once|upon) {_PRED})?$"),
]
_VERSION = r"(?:version |v)?\d[\w.\-]*"
_ENVIRONMENT = [
    re.compile(rf"^(?:(?:i am|i'm|we are) )?(?:running|using|on) (?:it|version {_VERSION}|{_VERSION}|[a-z][\w\-]* \d[\w.\-]*)"
               r"(?: on [a-z][\w.\- ]{0,40})?$"),
    re.compile(rf"^{_VERSION} on [a-z][\w.\- ]{{0,40}}$"),
    re.compile(rf"^(?:it|this) (?:worked|works|was working)(?: fine| correctly| as expected)? (?:in|on|with) "
               rf"(?:release )?{_VERSION}$"),
]
_FREQUENCY = re.compile(rf"^(?:it|this) (?:happens|occurs|happened|occurred) (?:every time|each time|always|consistently|"
                        rf"sometimes|often|occasionally|intermittently|reliably)(?: on {_VERSION})?$")
_VAGUE_TERM = (r"(?:completely |totally |really |very |kind of |a bit |just )?(?:broken|wrong|slow|weird|strange|buggy|"
               r"glitchy|off|messed up|not working|unusable|bad|odd)")
_VAGUE = re.compile(rf"^(?:(?P<subj>{_NP}) (?:is|are|was|were|seems|seem|looks|look|feels|feel) {_VAGUE_TERM}"
                    rf"|(?P<subj2>{_NP}) (?:does not|doesn't|did not|didn't|do not|don't) work(?: properly| correctly| "
                    rf"right| well)?"
                    rf"|(?P<subj3>{_NP}) (?:stopped|stops) working"
                    rf"|(?P<subj4>{_NP}) (?:behaves|behaved|acts|acted|is acting|is behaving) (?:weird|weirdly|strangely|"
                    rf"oddly|funny)"
                    rf"|something is wrong with (?P<subj5>{_NP}))$")
_LATENCY = re.compile(r"\b(?:slow|sluggish|laggy)\b")
_TIMING = r"(?:about |around |over |nearly |almost )?\d+(?:\.\d+)? ?(?:ms|milliseconds|s|sec|secs|seconds|minutes|min)"
# A timing measurement ("Opening a 10 MB file takes 45 seconds") is the specific meaning of a latency term.
_MEASUREMENT = re.compile(rf"^(?:{_NP}|[a-z]+ing {_NP}) (?:takes|took|lasts|lasted|needs|needed) {_TIMING}{_TAIL}$")
_TOPIC = re.compile(r"^[a-z0-9][\w\-]*(?: [a-z0-9][\w\-]*){0,5}$")
_FINITE = re.compile(r"\b(?:is|are|was|were|be|been|works|worked|work|does|did|do|has|have|had|should|must|can|cannot|"
                     r"will|would|could)\b")
_PERSON = re.compile(r"^(?:i|we|you|he|she|they)$")

_IMPERATIVE_VERBS = ("start|open|type|enter|click|use|launch|select|press|choose|tap|run|create|close|enable|disable|"
                     "install|navigate|go|set|change|paste|copy|drag|drop|upload|download|add|remove|delete|edit|load|"
                     "import|wait|scroll|resize|submit|restart|log in|sign in|switch|toggle|insert|save|export|print")
_PAST_VERBS = ("opened|clicked|selected|pressed|chose|typed|entered|ran|started|launched|saved|loaded|created|uploaded|"
               "downloaded|tapped|dragged|dropped|installed|upgraded|updated|closed|exported|imported|printed|navigated|"
               "went|used|enabled|disabled|set|changed|edited|deleted|added|removed|copied|pasted|submitted")
_PRESENT_FIRST = ("open|click|select|press|choose|type|enter|run|start|launch|save|load|create|upload|download|tap|drag|"
                  "drop|install|close|export|import|print|use|enable|disable|set|change|edit|delete|add|remove|copy|paste|"
                  "submit")
_OBJ = rf"(?:(?:the|a|an|my|its|our|their|this|that|some|no|all) )?{_WORD}(?: {_WORD}){{0,4}}"
_PP = rf"(?: (?:with|in|into|on|onto|from|to|using|via|at) {_OBJ}(?: and {_OBJ})*(?: enabled| disabled)?)?"
_CLAUSE = rf"(?:then |also |first |again )?(?:VERBS)(?: {_OBJ})?{_PP}"
_SEP = r"(?:, and then|, and|, then|,| and then| and| then)"
_STEP = [
    re.compile(rf"^(?:{_IMPERATIVE_VERBS})(?: {_OBJ})?{_PP}(?:{_SEP} {_CLAUSE.replace('VERBS', _IMPERATIVE_VERBS)})*$"),
    re.compile(rf"^(?:i|we) {_CLAUSE.replace('VERBS', _PAST_VERBS)}(?:{_SEP} {_CLAUSE.replace('VERBS', _PAST_VERBS)})*$"),
    re.compile(rf"^(?:i|we) {_CLAUSE.replace('VERBS', _PRESENT_FIRST)}(?:{_SEP} {_CLAUSE.replace('VERBS', _PRESENT_FIRST)})*$"),
]
_STEP_GUARD = re.compile(r"\b(?:crash|crashes|crashed|freeze|freezes|froze|hang|hangs|hung|error|errors|exception|fails|"
                         r"failed|broken|wrong|slow|not|n't|never|nothing|works|worked|should|must|expected)\b")
_STOP = {"the", "this", "my", "a", "an", "its", "our", "their", "that", "it", "button", "app", "application"}

_QUOTED = ("step", "observation", "measurement", "expectation", "explained", "static_decl", "static_inline")


@dataclass(frozen=True)
class _St:
    text: str
    source: str
    line: Optional[int]
    kind: str
    case: Optional[str] = None
    subject: Optional[str] = None
    term: Optional[str] = None       # vague: "latency" (slow) or "failure" (broken, does not work, wrong, ...)
    polarity: Optional[str] = None
    condition: Optional[str] = None


@dataclass(frozen=True)
class C7Assessment:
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


def _subject_words(np: str) -> set:
    return {w for w in np.split() if w not in _STOP}


def _observation(body: str):
    m = _OBSERVATION.match(body)
    if not m or _DANGLING.search(body) or _PERSON.match(m.group("subj")):
        return None  # a person pronoun as the failing subject ("You froze.") does not identify the object
    verb = m.group("verb")
    polarity = "open" if re.fullmatch(_OPEN_FORMS, verb) else "close" if re.fullmatch(_CLOSE_FORMS, verb) else None
    subj = re.sub(rf"^{_DET} ", "", m.group("subj"))
    cond = " ".join(x for x in (m.group("cond"), (m.group("tail") or "").strip()) if x) or None
    return subj, polarity, cond


def _term(vague_text: str) -> str:
    return "latency" if _LATENCY.search(vague_text) else "failure"


def _explains(term: str, statement: str) -> bool:
    """A latency term is explained only by a timing measurement; other vague terms by a specific outcome."""
    if term == "latency":
        return bool(_MEASUREMENT.match(statement))
    return bool(_observation(statement))


def _classify(text: str, source: str, line: Optional[int]) -> _St:
    n = _norm(text)
    heading = _HEADING.match(n)
    if heading:
        label = heading.group("label").rstrip("?:").strip()
        return _St(text, source, line, "heading" if label in _KNOWN_HEADINGS else "unknown")
    if _INSTRUCTION.search(n):
        return _St(text, source, line, "instruction")
    if _STATIC_DECL.match(n):
        return _St(text, source, line, "static_decl")
    if _STATIC_INLINE.match(n):
        return _St(text, source, line, "static_inline")
    if any(p.match(n) for p in _OUTPUT):
        return _St(text, source, line, "output")
    if _REFERENCE.search(n):
        return _St(text, source, line, "reference")
    lab = _LABEL.match(n)
    if lab is None:  # WO-032: an empty-normalized (e.g. punctuation-only) statement is unsupported, never an error
        return _St(text, source, line, "unknown")
    case, body = lab.group("case"), lab.group("body")
    if ": " in body:  # "<vague statement>: <specific statement>" explains the term only if it states its meaning
        left, right = body.split(": ", 1)
        lv = _VAGUE.match(left)
        if lv and (_MEASUREMENT.match(right) or _observation(right)):
            subj, term = next(g for g in lv.groups() if g), _term(left)
            if _explains(term, right):
                return _St(text, source, line, "explained", case)
            return _St(text, source, line, "vague", case, subject=subj, term=term)  # e.g. slow: <a closure>
    v = _VAGUE.match(body)
    if v:
        subj = next(g for g in v.groups() if g)
        return _St(text, source, line, "vague", case, subject=subj, term=_term(body))
    if _MEASUREMENT.match(body) and not _DANGLING.search(body):
        return _St(text, source, line, "measurement", case)
    obs = _observation(body)
    if obs:
        subj, polarity, cond = obs
        return _St(text, source, line, "observation", case, subject=subj, polarity=polarity, condition=cond)
    if any(p.match(body) for p in _STEP) and not _STEP_GUARD.search(body) and not _DANGLING.search(body):
        return _St(text, source, line, "step", case)
    if any(p.match(body) for p in _EXPECT):
        return _St(text, source, line, "expectation", case)
    if any(p.match(body) for p in _ENVIRONMENT) or _FREQUENCY.match(body):
        return _St(text, source, line, "context", case)
    if source == "title" and _TOPIC.match(n) and not _DANGLING.search(n) and not _FINITE.search(n):
        return _St(text, source, line, "topic")
    return _St(text, source, line, "unknown")


def _where(s: _St) -> str:
    return "the title" if s.source == "title" else f"raw_body line {s.line}"


def _quote(s: _St, explanation: str) -> IEEvidence:
    lines = IELines(start=s.line, end=s.line) if s.source == "raw_body" else None
    return IEEvidence(basis="quotation", source=s.source, section_id=None, lines=lines, quote=s.text,
                      explanation=explanation)


def _abstain(why: str) -> C7Assessment:
    reason = f"C7 could not be assessed by the {ENGINE}: {why}"
    return C7Assessment(
        "unevaluated", None,
        f"C7 was not evaluated. {why} No conclusion is drawn about whether the report is clear and specific.",
        [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole title and raw_body were read; {why}")],
        reason)


def _missing(detail: str) -> C7Assessment:
    return C7Assessment(
        "concluded", "M",
        f"Read the complete title and raw_body for specific actions, objects, conditions and outcomes. {detail} "
        "No meaning is guessed for the vague wording.",
        [IEEvidence(basis="absence_check", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"Searched the title and raw_body for a specific explanation; {detail}")],
        None)


def _assess_statements(record: IEReportRecord) -> C7Assessment:
    sts = [_classify(*s) for s in _statements(record)]
    substantive = [s for s in sts if s.kind != "heading"]
    if not substantive:
        return _abstain("the report contains no statements to assess.")
    blocked = [s for s in substantive if s.kind in ("reference", "instruction", "unknown")]
    if blocked:  # REAL25: name the actual cause(s) and where, instead of a list of possible causes
        causes = []
        for kind, what in (("reference", "depend on external material"),
                           ("instruction", "address the evaluator"),
                           ("unknown", "are outside the supported English statement patterns")):
            group = [s for s in blocked if s.kind == kind]
            if group:
                causes.append(f"{len(group)} statement(s) {what} ({_rs.locations(group)})")
        return _abstain("; ".join(causes) + ", and no concrete core account of the problem was established, so the "
                        "report's meaning cannot be judged reliably.")

    observations = [s for s in substantive if s.kind == "observation"]
    for i, a in enumerate(observations):
        for b in observations[i + 1:]:
            if (a.polarity and b.polarity and a.polarity != b.polarity and a.subject == b.subject
                    and a.condition == b.condition and a.case == b.case):
                return C7Assessment(
                    "concluded", "U",
                    f'The report describes the same situation with contradictory outcomes ("{a.text}" and "{b.text}"), '
                    "so the intended meaning cannot be determined reliably.",
                    [_quote(a, f"One of two contradictory outcome statements ({_where(a)})."),
                     _quote(b, f"The other contradictory outcome statement ({_where(b)}).")],
                    None)

    def explained_later(v: _St) -> bool:
        # another statement that states the term's specific meaning for the same subject
        kinds = ("measurement",) if v.term == "latency" else ("observation",)
        return any(s.kind in kinds and _subject_words(v.subject) & (_subject_words(s.subject or "") |
                                                                   set(_norm(s.text).split()))
                   for s in substantive)
    unexplained = [s for s in substantive if s.kind == "vague" and not explained_later(s)]
    if unexplained:
        return _missing("The report relies on vague wording without explaining its specific meaning (" +
                        ", ".join(f'"{s.text}"' for s in unexplained) + ").")
    quoted = [s for s in substantive if s.kind in _QUOTED]
    if not quoted:
        return _missing("No specific action, object, condition or outcome is described.")
    return C7Assessment(
        "concluded", "P",
        "The relevant actions, objects, conditions and outcomes are stated specifically: "
        + " ".join(f'"{s.text}"' for s in quoted)
        + " This judges the wording only; it does not verify the reported behaviour.",
        [_quote(s, f"Specific report statement in {_where(s)}.") for s in quoted],
        None)


# --- WO-028: structured (issue-template) reports ------------------------------------------------------------------
# On a structured report the statement rules above run unchanged on the C7 view: template scaffolding, environment,
# meta-question, log and configuration sections, code, tables, bare links and images are set aside, because they are
# data rather than the narrative whose clarity C7 judges. Every remaining narrative statement must still fit a
# supported clear form for P; any unknown statement keeps C7 unevaluated. There is no structure-only P rule for C7.
def _keep(u) -> bool:
    if u.kind in _rs.SCAFFOLDING or u.kind in ("checkbox", "code", "link", "image", "table_row"):
        return False
    return u.role not in ("meta", "environment", "logs", "configuration")


# REAL25 batch: a bounded P rule for C7. The relevant objects/outcomes are understandable when the report positively
# states a concrete core account of the problem - a named component with a specific failure (C1's statement parser,
# reused as a parser only, not its rating) or the inline statement of a static documentation/code defect at a precise
# location. Incidental sentences the rules cannot parse do not block this; questions, hedges, external-dependent
# sentences and fragments never support it; a contradictory or non-reproducing account keeps C7 unevaluated (U is
# still only from the statement rules). No majority-readability threshold is used.
def _support(record, rs):
    from . import c1 as _c1  # parser reuse only (no rating dependency)
    whole = [record.title] + [u.text for u in rs.units]
    addressed = next((x for x in whole if _rs.EVALUATOR_TEXT.search(x)), None)
    if addressed is not None:  # report text addressing the evaluator is data; it never lets C7 conclude P
        return [], f'The report contains text addressed to the evaluator ("{addressed.strip()[:80]}").', ""
    found = _c1._support(record, rs)
    if not found:
        return None
    items, conflict, _ = found
    if conflict:
        return [], conflict, ""
    texts = [record.title] + [s for _, s in _rs.content_sentences(rs, ("observed", "description", "other", "steps",
                                                                       "expected"))]
    contra = next((x for x in texts if _CONTRADICTION.search(x)), None)
    if contra:
        return [], f'The report also contains a contradictory account ("{contra}").', ""
    core_quotes = {i.quote for i in items}
    anchor = _content_words(" ".join(core_quotes) + " " + (record.title or ""))
    vague, unclear, explained = [], [], False
    for src, line, text in _relevant_statements(record, rs):
        if text in core_quotes or any(text in q or q in text for q in core_quotes):
            continue
        st = _classify(text, src, line)
        if st.kind in ("explained", "measurement"):
            explained = True
        elif st.kind == "vague":
            vague.append(st)
        elif (st.kind == "unknown" and src != "title" and not text.rstrip().endswith(":")
              and not _SELF_REFERENCE.match(text) and not _NAMED_UI_LABEL.search(text)
              and _COPULAR_OUTCOME.search(_rs.mask_inline_code(text)) and _content_words(text) & anchor
              and not (_rs.has_concrete_detail(text) or _rs.has_identifier(text))):
            # a sentence about the same object that the phrase rules cannot read and that carries no concrete detail
            # (number, quoted text, code identifier, error name): its meaning would have to be guessed
            unclear.append(st)
    if vague and not explained:  # closeout: an unexplained relevant vague term is M (E4 C7), never overridden by a core
        return "M", vague, ""
    if unclear:
        return [], (f"{len(unclear)} relevant statement(s) about the reported object cannot be interpreted by the "
                    f"supported English rules ({_rs.locations(unclear)}: \"{_rs.first_text(unclear)}\"), so the "
                    "outcome cannot be understood without guessing."), ""
    core = [_rs.replace_evidence(i, "Concrete core account of the reported problem: " + i.explanation) for i in items]
    return core, None, ("The relevant object and outcome are stated concretely enough to understand the reported problem "
                        "without guessing the meaning of vague terms: " + " ".join(f'"{i.quote}"' for i in core)
                        + " Incidental sentences that do not concern the reported object (asides, thanks, auxiliary "
                        "links) were set aside; no meaning is inferred.")


_STOP = {"this", "that", "with", "from", "when", "then", "they", "them", "have", "after", "before", "about", "there",
         "their", "which", "would", "could", "should", "while", "where", "what", "into", "also", "just", "only",
         "some", "very", "issue", "problem", "report", "please", "thanks", "thank"}


def _content_words(text: str) -> set:
    """Five-letter stems of the content words (four letters or more) of a text."""
    return {w[:5] for w in re.findall(r"[a-z][a-z]{3,}", text.lower()) if w not in _STOP}


# an outcome stated as "<object> is/are/becomes/looks/seems/gets <predicate>"; when such a statement about the reported
# object cannot be read and carries no concrete detail, its meaning would have to be guessed. Ordinary action sentences
# ("prints a warning and uses the default configuration") are not this form.
_COPULAR_OUTCOME = re.compile(r"\b(?:is|are|was|were|becomes?|became|looks?|seems?|appears?|gets?|got|turns?|"
                              r"turned)\b", re.I)


# "This report/issue is about ..." scopes the report itself; it is not a statement about the reported object's outcome
_SELF_REFERENCE = re.compile(r"^\W*(?:this|the) (?:report|issue|bug report|ticket|pr|pull request)\b", re.I)
# a bold UI label ("**Use as subtitle**", "**Input format**") names a specific interface element, like inline code
_NAMED_UI_LABEL = re.compile(r"\*\*[^*\s][^*]{0,60}\*\*|__[^_\s][^_]{0,60}__")


def _relevant_statements(record, rs):
    """(source, line, sentence) for the narrative statements whose clarity C7 judges: the title and every prose,
    list or quote sentence outside environment/meta/log/configuration sections (a reference line is handled as
    auxiliary material by the classifier)."""
    yield "title", None, (record.title or "").strip()
    for u in rs.units:
        # a blockquote is quoted material (e.g. the documentation text being reported), not the reporter's narrative
        if u.kind in ("prose", "list_item") and u.role not in ("meta", "environment", "logs", "configuration"):
            for a, b in _rs.sentences(u.text):
                yield "raw_body", u.line, u.text[a:b]


# a report that says it cannot be reproduced or that it works now gives an inconsistent account of its own problem (a
# documentation report that says two documents contradict each other describes the defect, so that is not matched)
_CONTRADICTION = re.compile(r"\b(?:cannot|can't|could not|couldn't|unable to) reproduce\b|\bnot reproducible\b|"
                            r"\bworks? (?:fine|correctly|as expected|normally) (?:now|again|for me)\b", re.I)


def assess(record: IEReportRecord) -> C7Assessment:
    rs = _rs.parse(record.title, record.raw_body)
    holder = {}

    def support(record, rs):
        found = _support(record, rs)
        if found and found[0] == "M":  # closeout: unexplained relevant vague wording found while checking the core
            holder["vague"] = found[1]
            return None
        return found
    if not rs.structured:  # flat text: the WO-023 statement rules first, then the bounded core-account rule (REAL25)
        result = _rs.apply_flat(record, rs, "C7", "is clear and specific", _assess_statements, support)
    else:
        result = _rs.apply_structure(record, rs, "C7", "is clear and specific", _assess_statements, _keep, support)
    if holder.get("vague") and result.rating != "U":
        v = holder["vague"]
        return _missing("The report relies on vague wording without explaining its specific meaning (" +
                        ", ".join(f'"{x.text}" ({_where(x)})' for x in v) + "); a separate concrete statement does "
                        "not explain it.")
    return result
