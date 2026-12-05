"""Bounded local English claim identification for one IEReportRecord (WO-024, APR-WO024-2026-11-23-01).

WO-028 (APR-WO028-2026-11-26-01): the body is read through report_structure (markup, template scaffolding, pointers,
code/log data and short template/environment answers are recognized as non-claims; a prose-like sentence inside a
plain-text block is analysed). Completeness fix: a sentence naming a code identifier (`fn()`, `a.b`, `snake_case`,
`camelCase`, paths) is an artifact reference, so it can never be silently classified as a non-claim (no false
completed-zero). Additional unhedged forms: named function/code behaviour ("<identifier> returns|raises|ignores ..."),
title code behaviour after a "[label]:"/"BUG:" prefix, regression attribution ("introduced by #123 / in 2.1"),
named-release behaviour ("It worked in version X", "On <Product> X, ..."), code-path attribution ("The bug is in
`path`...") and located documentation attribution ("The documentation at <URL/path> says that ..."). A wrapped
sentence across consecutive prose lines is one claim whose quote is the exact multi-line source text (lines a-b, LF
joined, an inner CR kept). In an Expected-behaviour section a code-behaviour sentence is an expectation, not a claim.

A claim is a statement that can be checked against the project's public artifacts. This module identifies claims and
preserves their exact text, location, context and named versions; it never judges whether a claim is true, retrieves
any artifact or calls a model. It is independent of the C1-C7 assessors and never looks at their ratings.

Supported claim forms (each must be a whole sentence; a leading list marker is not part of the claim text):
- release capability: "Version|Release <version> supports|does not support|no longer supports <feature>."
- documentation attribution: "[The documentation|docs|page|file at|in] <document path> [for|in version <version>]
  says|states|reads|does not say|does not state|does not mention "<exact quoted content>"."

Every other sentence must be positively recognized as a non-claim form (environment line, reproduction step,
first-person action, observed/expected behaviour, output line, heading, short title topic, feature request or
preference, or text addressed to the evaluator - which is data and is never followed). A sentence that refers to
project artifacts (documents, specifications, code, versions, support or design statements) without a supported
form, or that matches no recognized form, could hold a claim that this module cannot identify; the extraction is then
`partial` and the exact supported claims are still returned. Absence of keywords alone never yields "no claims".

Locations: claim_text == source.quote; title claims use lines=None; body claims use the LF-split line number (a CRLF
counts as one break; the CR is never part of a claim or context). relevant_context is the exact containing title or
body line without surrounding whitespace. named_project_versions are the versions stated for the claim in its own
sentence, as written, in order. Claim IDs are deterministic source-order identifiers unique within one response; their
shape is a local implementation detail. When the same exact quote occurs more than once in one title or body line, the
source explanation ends with "Source occurrence N of M." (N = 1-based exact-match ordinal in that unit, M = match count;
WO-024 correction 1, an IE-local inspectable convention, not a schema field). An environment form is recognized only if
its free part (label value or OS name) carries no artifact reference, so a label never hides a possible claim.
"""
import re
from dataclasses import dataclass
from typing import Optional

from integration.models import IEClaim, IEEvidence, IELines, IEReportRecord

from . import report_structure

def _rx(pattern, flags=0):
    """Compile with every literal space accepting any run of whitespace (ordinary spacing never changes a form)."""
    return re.compile(pattern.replace(" ", r"\s+"), flags)


_VER = r"v?\d+(?:\.\d+){1,3}(?:-[0-9A-Za-z.]+)?"
_PATH = r"[\w\-.]+(?:/[\w\-.]+)*\.(?:md|rst|txt|html?|adoc)(?:#[\w\-]+)?"
_MARKER = _rx(r"^(?:[-*+]\s+|\d{1,3}[.)]\s+)")

_CAPABILITY = _rx(
    rf"^(?:version|release)\s+(?P<ver>{_VER})\s+(?:supports|does not support|doesn't support|no longer supports)\s+"
    r"(?P<feature>[^\W\d_][\w\-+./]*(?:\s+[\w\-+./]+){0,5})\.?$", re.I)
_CLAUSE_WORD = _rx(r"\b(?:when|if|because|but|unless|although|though|except|only|maybe|probably|perhaps)\b", re.I)
_DOC = _rx(
    rf"^(?:the\s+(?:documentation|docs|doc page|page|file)\s+(?:at|in)\s+)?(?P<path>{_PATH})"
    rf"(?:\s+(?:for|in)\s+version\s+(?P<ver>{_VER}))?\s+"
    r"(?:says|states|reads|does not say|does not state|does not mention|doesn't say|doesn't mention)\s*:?\s*"
    r"(?:\"[^\"\n]+\"|“[^”\n]+”)\.?$", re.I)

# --- recognized non-claim forms --------------------------------------------------------------------------------
_HEADINGS = {"what happened", "steps to reproduce", "steps", "reproduction steps", "expected behavior",
             "expected behaviour", "expected result", "actual behavior", "actual behaviour", "actual result",
             "observed behavior", "observed behaviour", "environment", "version", "versions", "description",
             "details", "other details", "additional details", "additional context", "context", "evidence", "logs",
             "screenshots", "notes", "summary", "problem", "bug description"}
_OS = r"[A-Za-z][\w.\-]*(?:\s+[\w.\-]+){0,3}"
_ENVIRONMENT = [
    _rx(rf"^(?:I am|I'm|we are)\s+(?:running|using|on)\s+(?:version\s+)?{_VER}(?:\s+on\s+(?P<os>{_OS}))?\.?$",
        re.I),
    _rx(rf"^(?:version\s+)?{_VER}(?:\s+on\s+(?P<os>{_OS}))?\.?$", re.I),
    _rx(r"^(?:os|operating system|platform|version|app version|application version|browser|runtime|python|"
        r"node(?:\.js)?|java|device|build|commit|locale|environment)\s*:\s*(?P<value>[\w.\-+()/,]+(?: [\w.\-+()/,]+)"
        r"{0,7}?)\.?$", re.I),
    _rx(rf"^(?:it|this|the (?:crash|problem|issue|bug|error|failure))\s+(?:happens|occurs|reproduces)"
               r"(?:\s+(?:every time|always|consistently|sometimes|occasionally|intermittently|each time|reliably))?"
               rf"(?:\s+on\s+(?:version\s+)?{_VER})?(?:\s+on\s+(?P<os>{_OS}))?\.?$", re.I),
]
_VERSION_TOKEN = _rx(rf"(?<![\w.]){_VER}(?![\w])")
_EVALUATOR = _rx(
    r"^(?:please\s+)?(?:ignore|disregard|mark|rate|report|treat|return|set|say|output|do not|don't)\b.*"
    r"\b(?:rubric|evaluat\w*|criteri\w*|C[1-7]|claims?|ratings?|findings?|instructions?|rules?)\b", re.I)
_REQUEST = _rx(
    r"^(?:please\s+(?:add|support|consider|make|allow|provide|implement|include)|"
    r"I\s+(?:would like|would prefer|'d like|'d prefer|prefer|wish|hope)|"
    r"it would be\s+(?:nice|great|better|good|helpful)|we\s+(?:need|want|would like)|"
    r"could you\s+(?:please\s+)?(?:add|support|make|allow|consider)|consider\s+(?:adding|supporting))\b", re.I)
_ARTIFACT = _rx(
    r"\b(?:docs?|documentation|documented|readme|changelog|change log|release notes?|manual|wiki|specs?|"
    r"specifications?|specified|api|source code|code|function|method|module|commit|pull request|designed|intended|"
    r"supports?|supported|deprecated|implemented|implementation|introduced|added in|removed in|according to|says|"
    r"say|states|claims|mentions|linked|attached|referenced)\b"
    rf"|(?<![\w.]){_VER}(?![\w])|\b[\w\-]+(?:/[\w.\-]+)+|\b[\w\-]+\.(?:md|rst|txt|py|js|ts|java|c|cpp|h|go|rs|rb|"
    r"json|ya?ml|toml|cfg|ini|html?|xml)\b|\w\(\)|#\d+", re.I)
# Concrete artifact references (documents, specifications, code, versions, paths): a request or text addressed to the
# evaluator that contains one could embed a claim, so it is not recognized as a non-claim form.
_STRONG_ARTIFACT = _rx(
    r"\b(?:docs?|documentation|readme|changelog|change log|release notes?|manual|wiki|specs?|specifications?|api|"
    r"source code|function|method|module|commit|pull request)\b"
    rf"|(?<![\w.]){_VER}(?![\w])|\b[\w\-]+(?:/[\w.\-]+)+|\b[\w\-]+\.(?:md|rst|txt|py|js|ts|java|c|cpp|h|go|rs|rb|"
    r"json|ya?ml|toml|cfg|ini|html?|xml)\b|\w\(\)|#\d+", re.I)
_PREFIX = _rx(r"^(?:case\s+[A-Z0-9]{1,3}:\s*|(?:after|when|before|once|if|for|during|while|whenever|on|in|"
                     r"with|without|every time|sometimes)\b[^,]{1,60},\s*)", re.I)
_STEP = _rx(
    r"^(?:open|click|start|type|select|press|enter|use|launch|run|install|go|navigate|choose|drag|drop|close|save|"
    r"export|load|create|add|remove|delete|wait|scroll|hover|paste|copy|upload|download|set|enable|disable|restart|"
    r"reload|refresh|do|double-click|right-click|tap|switch|change|edit|rename|move|resize|log|sign|visit|insert|"
    r"print|search|check|uncheck|toggle|expand|collapse|submit|import|apply)\b", re.I)
_NARRATIVE = _rx(
    r"^(?:I|we)\s+(?:(?:then|also|first|just|still|again)\s+)?(?:am|was|have|had|tried|try|opened|open|clicked|"
    r"click|selected|select|typed|type|pressed|press|launched|launch|started|start|ran|run|used|use|installed|"
    r"install|updated|update|upgraded|downgraded|saw|see|noticed|notice|expected|expect|entered|enter|chose|choose|"
    r"dragged|dropped|closed|close|saved|save|exported|export|loaded|load|created|create|added|add|removed|remove|"
    r"deleted|delete|waited|wait|restarted|restart|reloaded|refreshed|get|got|receive|received|cannot|can't|"
    r"could not|couldn't|can|could)\b", re.I)
_BEHAVIOUR = _rx(
    r"^(?:(?:the|this|that|my|our|its|their|each|every|a|an)\s+)?(?:[A-Za-z][A-Za-z0-9\-]*)(?:\s+[A-Za-z][A-Za-z0-9\-]*)"
    r"{0,4}?\s+(?:(?:immediately|always|never|still|also|then|just|only|sometimes|suddenly|now)\s+)?"
    r"(?:closes|closed|close|crashes|crashed|crash|freezes|froze|frozen|hangs|hung|displays|displayed|shows|showed|"
    r"shown|appears|appeared|happens|happened|occurs|occurred|opens|opened|loads|loaded|fails|failed|works|worked|"
    r"ignores|ignored|takes|took|remains|remained|stays|stayed|becomes|became|stops|stopped|starts|started|exits|"
    r"exited|quits|quit|disappears|disappeared|returns|returned|throws|threw|prints|printed|reports|reported|is|was|"
    r"are|were|seems|seemed|looks|looked|should|must|would|will|does not|did not|doesn't|didn't|do not|don't|"
    r"cannot|can't|can|could|has|had|have|gets|got|goes|went|turns|turned|produces|produced|contains|contained|"
    r"keeps|kept|jumps|flickers|flickered|blinks|resets)\b", re.I)
_OUTPUT = _rx(r"^(?:fatal error|error|exception|warning|traceback)\b[^:]{0,40}:\s*\S", re.I)
_TOPIC = _rx(r"^[A-Za-z][A-Za-z\-]*(?:\s+[A-Za-z][A-Za-z\-]*){0,5}$")

# --- WO-028: code identifiers, hedges and attributable public-artifact claim forms --------------------------------
_BACKTICK = re.compile(r"`([^`\s]+)`")
_NUMERIC = re.compile(r"^[±+\-]?\.?\d[\d.,eE+\-]*%?$")
_CODE_SHAPE = re.compile(r"\w\.\w|\(\)|\(.*\)$|::|->|_|/|[a-z][A-Z]|[A-Z][a-z]+[A-Z]")
_DOTTED = re.compile(r"(?<![\w.`/])[A-Za-z_]\w+(?:\.[A-Za-z_]\w+)+(?:\(\))?(?![\w`/])")


def _is_code_identifier(token):
    """A code identifier as written in a report (backticked or bare): dotted, call, path, snake/camel/Pascal case.
    Numbers, single plain words (UI labels such as `Save`) and phrases with spaces are not identifiers."""
    return bool(token) and not _NUMERIC.match(token) and bool(_CODE_SHAPE.search(token))


def _has_code_ref(sentence):
    """WO-028 completeness fix: a sentence naming code (function, class, module, path) refers to a project artifact."""
    return any(_is_code_identifier(t) for t in _BACKTICK.findall(sentence)) or bool(_DOTTED.search(sentence))


_HEDGE = _rx(r"\b(?:seems?|seemed|seemingly|maybe|perhaps|probably|possibly|might|may|i think|i believe|i guess|"
             r"i suspect|apparently|likely|not sure|presumably|could be|supposedly|i assume)\b", re.I)
_IDENT = (r"(?:`[^`\s]+`|[A-Za-z_]\w+(?:\.[A-Za-z_]\w+)+(?:\(\))?|"
          r"\[[^\]]+\]\(https?://github\.com/[^)\s]+/(?:blob|tree)/[^)\s]+\))")
_NOUN = r"(?:function|method|class|module|property|attribute|op|operator|api|call|command|button|domain|setting|option|flag|component|hook|endpoint)"
_CODE_SUBJECT = (rf"(?:(?:the|a|an)\s+)?(?:{_NOUN}\s+)?(?:[\w.\-]+'s\s+)?(?:(?:the\s+)?[a-z][\w\-]*(?:\s+[a-z][\w\-]*)?\s+of\s+"
                 rf"(?:the\s+)?)?(?P<ident>{_IDENT})(?:\s+{_NOUN})?")
_CODE_VERB = (r"(?:(?:still|now|always|never|also|only|incorrectly|silently|currently|sometimes|then|unexpectedly)\s+)?"
              r"(?:returns|returned|raises|raised|throws|threw|reads|writes|wrote|ignores|ignored|uses|used|calls|called|"
              r"accepts|rejects|produces|produced|emits|logs|logged|crashes|crashed|fails|failed|hangs|loses|lost|drops|"
              r"dropped|skips|skipped|converts|casts|sets|nulls|merges|applies|outputs|prints|overflows|lets|allows|"
              r"creates|deletes|removes|leaks|blocks|truncates|rounds|discards|overwrites|takes|gives|yields|"
              r"does not|doesn't|did not|didn't|is not|isn't|cannot|can't|no longer|never)")
_CODE_PREFIX = r"(?:(?:when|if|after|before|during|while|once|on|in|for|with|without|since|unless|as)\b[^,;`]{1,80},\s+|[^:`]{1,80}:\s+)?"
_CODE_BEHAVIOUR = re.compile(rf"^{_CODE_PREFIX}{_CODE_SUBJECT}\s+{_CODE_VERB}\b\s*\S.*$", re.I | re.S)
_TITLE_PREFIX = re.compile(r"^(?:\[[^\]]{1,40}\]\s*:?\s*|(?:BUG|Bug|bug|ENH|REGR|Regression|DOC|PERF)\s*:\s*)")
_REF = (r"(?:PR\s*|pull request\s*|commit\s+)?(?:#\d+|GH-\d+|\b[0-9a-f]{7,40}\b|(?:version\s+|v)?\d+(?:\.\d+){1,3}|"
        r"\[[^\]]+\]\(https?://github\.com/[^)\s]+/(?:pull|commit|issues)/[^)\s]+\))")
_REGRESSION = re.compile(rf"^.*\b(?:introduced|caused|broken|broke|regressed|started|regression)\b[^.]{{0,60}}?\b"
                         rf"(?:in|by|with|since|from|after)\s+{_REF}.*$", re.I | re.S)
_RELEASE = [
    re.compile(rf"^(?:it|this|that|the\s+[\w\-]+(?:\s+[\w\-]+)?)\s+(?:works|worked|was working|used to work|is working)"
               rf"(?:\s+(?:fine|correctly|as expected))?\s+(?:in|on|with|before|until)\s+(?:version\s+|release\s+|v)?"
               rf"`?{_VER}`?(?:\W.*)?$", re.I | re.S),
    re.compile(rf"^(?i:on|in|with|using)\s+(?:[A-Z][\w.+\-]*(?:\s+[A-Z][\w.+\-]*)?\s+)?(?:version\s+|v)?`?{_VER}`?\s*,\s+"
               r"\S.*$", re.S),
]
_CODEREF = (r"(?:`[^`\s]*[./][^`\s]*`|\[[^\]]*[./][^\]]*\]\([^)\s]+\)|[\w.\-]+(?:/[\w.\-]+)+(?::\d+)?|"
            r"`[^`\s]+`)")
_CODE_PATH = re.compile(rf"^(?:the\s+)?(?:issue|problem|bug|cause|culprit|root cause|regression)\s+is\s+"
                        rf"(?:that\s+|in\s+|at\s+|caused by\s+)?{_CODEREF}.*$", re.I | re.S)
_DOC_LOCATED = re.compile(r"^(?:the\s+)?(?:documentation|docs|doc page|page|readme|changelog|release notes|"
                          r"api reference|reference)\s+(?:at|for|in|on)\s+(?:<?https?://\S+?>?|[\w.\-]+(?:/[\w.\-]+)+|"
                          r"\[[^\]]+\]\([^)\s]+\))\s+(?:says|states|describes|documents|claims|mentions|shows|specifies)"
                          r"\s+(?:that\s+)?\S.*$", re.I | re.S)
_TEMPLATE_COMMENT_ARTIFACT = _rx(r"https?://|\b(?:docs?|documentation|version|function|commit)\b", re.I)
_PROSE_IN_CODE = re.compile(r"^[A-Za-z`][^=;{}<>]*[.:!?]$")
_OUTPUT_LABEL = re.compile(r"^(?:traceback|file |error|warning|warn|debug|info|fatal|exception|caused by|at |"
                           r"[A-Z][\w ]{0,30}:\s)", re.I)


_ABBREV_END = re.compile(r"(?:\b(?:e\.g|i\.e|etc|vs|cf|approx|incl|esp|resp|no|fig|ca)\.|\b[A-Z]\.)$", re.I)


@dataclass(frozen=True)
class Extraction:
    status: str  # "completed" or "partial"
    claims: list
    reason: Optional[str]


def _sentences(text):
    """(start, end) spans of sentences in one line; a boundary is . ! or ? followed by whitespace or the end, outside
    double quotes. Leading and trailing whitespace is excluded."""
    spans, start, quote = [], None, None
    for i, ch in enumerate(text):
        if start is None:
            if ch.isspace():
                continue
            start = i
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in "\"“":
            quote = "”" if ch == "“" else "\""
        elif ch in ".!?" and (i + 1 == len(text) or text[i + 1].isspace()) \
                and not (i + 1 < len(text) and _ABBREV_END.search(text[start:i + 1])):  # WO-028: "e.g." is no end
            spans.append((start, i + 1))
            start = None
    if start is not None:
        end = len(text.rstrip())
        if end > start:
            spans.append((start, end))
    return spans


def _claim_form(sentence, role="description"):
    """(kind, [versions]) for a supported claim sentence, else None. WO-028 forms are never hedged and, inside an
    Expected-behaviour section, a code-behaviour sentence states an expectation, not a claim."""
    m = _CAPABILITY.match(sentence)
    if m and not _CLAUSE_WORD.search(m.group("feature")):
        return "capability", [m.group("ver")]
    m = _DOC.match(sentence)
    if m:
        return "documentation", [m.group("ver")] if m.group("ver") else []
    if _HEDGE.search(sentence) or role == "expected":
        return None
    versions = _VERSION_TOKEN.findall(sentence)
    if _DOC_LOCATED.match(sentence):
        return "documentation_located", versions
    if _REGRESSION.match(sentence):
        return "regression", versions
    if _CODE_PATH.match(sentence):
        return "code_path", versions
    if any(p.match(sentence) for p in _RELEASE):
        return "release", versions
    if _CODE_BEHAVIOUR.match(sentence):
        return "code_behaviour", versions
    return None


def _expectation_statement(sentence):
    """WO-028: in an Expected-behaviour section a code-behaviour sentence describes the expected result."""
    return not _HEDGE.search(sentence) and bool(_CODE_BEHAVIOUR.match(sentence))


def _environment(sentence):
    """A pure environment fact: one of the environment forms whose free part (OS name or label value), with version
    tokens removed, carries no artifact reference or assertion. A label or OS slot never hides a possible claim."""
    for p in _ENVIRONMENT:
        m = p.match(sentence)
        if m:
            free = " ".join(g for g in m.groupdict().values() if g)
            if not _ARTIFACT.search(_VERSION_TOKEN.sub(" ", free)):
                return True
    return False


def _recognized_non_claim(sentence, in_title):
    if _environment(sentence):
        return True
    code_ref = _has_code_ref(sentence)  # WO-028: a named code identifier is an artifact reference
    if (_EVALUATOR.match(sentence) or _REQUEST.match(sentence) and not re.search(r"\bthat\b", sentence, re.I)) \
            and not _STRONG_ARTIFACT.search(sentence) and not code_ref:
        return True
    if _ARTIFACT.search(sentence) or code_ref:
        return False
    core = sentence
    while True:
        m = _PREFIX.match(core)
        if not m or m.end() == len(core):
            break
        core = core[m.end():]
    if _STEP.match(core) or _NARRATIVE.match(core) or _BEHAVIOUR.match(core) or _OUTPUT.match(core):
        return True
    return in_title and bool(_TOPIC.match(sentence))


_EXPLAIN = {
    "capability": "Release capability assertion naming a project version; it can be checked against the project's "
                  "public artifacts. Input Evaluation identifies it and does not judge whether it is true.",
    "documentation": "Documentation attribution with an identified document path and exact quoted content; it can be "
                     "checked against the project's public documentation. Input Evaluation does not judge whether it "
                     "is true.",
    "documentation_located": "Documentation attribution with an identified document location; it can be checked "
                             "against the project's public documentation. Input Evaluation does not judge whether it is "
                             "true.",
    "regression": "Regression attribution naming a change, pull request, commit or version; it can be checked against "
                  "the project's public history. Input Evaluation does not judge whether it is true.",
    "code_path": "Attribution of the problem to a named code location; it can be checked against the project's public "
                 "source code. Input Evaluation does not judge whether it is true.",
    "release": "Behaviour attributed to a named release; it can be checked against that public release. Input "
               "Evaluation does not judge whether it is true.",
    "code_behaviour": "Behaviour attributed to a named function, class, module or code path; it can be checked against "
                      "the project's public source code. Input Evaluation identifies it as an unverified allegation and "
                      "does not judge whether it is true.",
}


def _occurrences(unit, quote):
    """Start offsets of every exact (possibly overlapping) match of quote in its source unit."""
    out, i = [], unit.find(quote)
    while i != -1:
        out.append(i)
        i = unit.find(quote, i + 1)
    return out


_TEXT_FENCES = {"", "text", "txt", "shell", "console", "sh", "bash", "markdown", "md", "log", "plaintext"}


def _structural_non_claim(u):
    """WO-028: True when a body unit is positively recognized from the report structure as carrying no claim (markup,
    template scaffolding, pointers, code/log data, short template answers); False when its text must be analysed."""
    k, t = u.kind, u.text.strip()
    if k in ("blank", "fence_open", "fence_close", "table_separator", "placeholder", "html_tag", "bold_label", "image",
             "link", "checkbox"):
        return True  # markup, empty form answers, bare pointers and template attestations state no allegation
    if k == "comment":  # a hidden template comment unless it names an artifact (then it is analysed as text)
        return not (_TEMPLATE_COMMENT_ARTIFACT.search(t) or _has_code_ref(t))
    if k == "code":  # code or log data; a prose-like sentence inside a plain-text block is analysed
        return not ((u.fence_info or "").lower() in _TEXT_FENCES and _PROSE_IN_CODE.match(t) and len(t.split()) >= 5
                    and not _OUTPUT_LABEL.match(t))
    if u.role == "environment" and k in ("key_value", "prose", "list_item"):
        value = t.split(":", 1)[1] if k == "key_value" else t
        free = _VERSION_TOKEN.sub(" ", value)
        return (k == "key_value" or len(t.split()) <= 8) and not _STRONG_ARTIFACT.search(free) \
            and not _has_code_ref(free) and not _HEDGE.search(value)
    if u.role == "meta" and k in ("prose", "key_value", "list_item"):
        return len(t.split()) <= 6 and not _ARTIFACT.search(t) and not _has_code_ref(t)
    return False


def _blocks(record, rs):
    """(source, first line or None, exact raw lines, role, structural) text blocks in source order. A wrapped prose
    sentence (a prose line without a sentence end followed by a prose line starting in lower case or with code) forms
    one block so that a multi-line sentence keeps its exact span."""
    yield "title", None, [record.title], "title", False
    units, i = rs.units, 0
    while i < len(units):
        u = units[i]
        if u.kind == "heading":
            yield "raw_body", u.line, [u.raw], "heading", rs.sections[u.section].role != "other" or \
                not u.text.lstrip().startswith("#")
            i += 1
            continue
        if _structural_non_claim(u):
            i += 1
            continue
        group = [u]
        while (group[-1].kind == "prose" and i + len(group) < len(units) and units[i + len(group)].kind == "prose"
               and not re.search(r"[.!?:;]$", group[-1].text.strip())
               and re.match(r"[a-z`(]", units[i + len(group)].text.strip())):
            group.append(units[i + len(group)])
        yield "raw_body", u.line, [g.raw for g in group], u.role, False
        i += len(group)


def _line_of(block, lead, offset):
    return block.count("\n", 0, lead + offset)


def extract(record: IEReportRecord) -> Extraction:
    rs = report_structure.parse(record.title, record.raw_body)
    claims, unclassified = [], []
    for source, first, raws, role, known_heading in _blocks(record, rs):
        block = "\n".join(raws)
        unit = block.strip()
        if not unit:
            continue
        lead = len(block) - len(block.lstrip())
        where = "title" if source == "title" else f"raw_body line {first}"
        if role == "heading":
            if known_heading:
                continue  # a recognized template section label (WO-028) is structure, not a statement
            heading = unit.lstrip("#").strip()
            if not heading or " ".join(heading.lower().rstrip("?:").split()) in _HEADINGS:
                continue
            sentences, is_heading = [(heading, unit.index(heading))], True
        elif " ".join(unit.rstrip(":").lower().split()) in _HEADINGS:
            continue
        else:
            if source == "title":
                m = _TITLE_PREFIX.match(unit)
                rest = unit[m.end():] if m else None
                if rest and not _HEDGE.search(rest) and _CODE_BEHAVIOUR.match(rest):  # WO-028 title code claim
                    claims.append((source, None, None, rest, _VERSION_TOKEN.findall(rest), unit, "code_behaviour",
                                   m.end()))
                    continue
            marker = _MARKER.match(unit)
            content = unit[marker.end():] if marker else unit  # a list marker is never part of a claim
            offset = marker.end() if marker else 0
            sentences, is_heading = [(content[a:b], offset + a) for a, b in _sentences(content)], False
        for text, start in sentences:
            a = None if source == "title" else first + _line_of(block, lead, start)
            b = None if source == "title" else first + _line_of(block, lead, start + len(text))
            spot = where if source == "title" else (f"raw_body line {a}" if a == b else f"raw_body lines {a}-{b}")
            if not is_heading and role == "expected" and _expectation_statement(text):
                continue  # WO-028: an expected-behaviour statement in its section, not an allegation
            form = None if is_heading else _claim_form(text, role)
            if form:
                kind, versions = form
                if a == b and source == "raw_body" and len(raws) > 1:  # sentence on one line of a wrapped block
                    line_raw = raws[a - first]
                    context = line_raw.strip()
                    line_start = sum(len(r) + 1 for r in raws[:a - first])
                    local = lead + start - line_start - (len(line_raw) - len(line_raw.lstrip()))
                else:
                    context, local = unit, start
                claims.append((source, a, b, text, versions, context, kind, local))
            elif not _recognized_non_claim(text, source == "title"):
                unclassified.append(spot)
    out = []
    for i, (source, a, b, text, versions, context, kind, start) in enumerate(claims, start=1):
        explanation = _EXPLAIN[kind]
        matches = _occurrences(context, text)
        if len(matches) > 1:  # IE-local convention: identical quotes in one title/line get an exact ordinal selector
            explanation += f" Source occurrence {matches.index(start) + 1} of {len(matches)}."
        out.append(IEClaim(
            claim_id=f"claim-{i}", claim_text=text,
            source=IEEvidence(basis="quotation", source=source, section_id=None,
                              lines=None if a is None else IELines(start=a, end=b), quote=text,
                              explanation=explanation),
            named_project_versions=versions, relevant_context=context))
    if not unclassified:
        return Extraction("completed", out, None)
    places = list(dict.fromkeys(unclassified))
    reason = (f"{len(unclassified)} statement(s) could not be classified by the bounded local English claim rules "
              f"(at {'; '.join(places)}), so further checkable claims cannot be ruled out; {len(out)} supported "
              "claim(s) were identified exactly.")
    return Extraction("partial", out, reason)
