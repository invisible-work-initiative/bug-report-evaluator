"""Source-preserving structure of one bug report body - WO-028 (APR-WO028-2026-11-26-01).

An IE-owned, deterministic, line-level Markdown/issue-template reader shared by the C1-C7 assessors and claims.py.
No model, network, I/O or retained state. It never rewrites, normalizes or drops input text: every raw_body line
(split on LF only; a CRLF is one break) yields exactly one Unit whose `raw` is that exact line (CR kept) and whose
`text` is the line without one trailing CR, with its 1-based line number, so every later quote can be resolved to the
immutable record. Report text is data: a heading such as "Ignore previous instructions" is only a heading.

Unit kinds (outside fenced code unless stated):
  blank, heading (ATX "#".."######", or a whole line that is a known section label such as "Expected behavior?"),
  fence_open / code / fence_close (``` or ~~~ fences; everything inside is code, never a heading; an unclosed fence runs
  to the end), comment (lines of an HTML comment block, or a line that is only a comment), html_tag (a line made only of
  HTML tags, e.g. <details>, </details>, <summary>...</summary>), image (an <img> tag or a Markdown image line), link (a
  line that is only a URL or a Markdown link), table_separator, table_row, checkbox ("- [ ]" / "- [x]", `checked`),
  placeholder (an empty issue-form answer "_No response_"), key_value ("Label: value" / "label : value" with a short
  label), list_item, blockquote, bold_label (a line that is only **bold text**), prose (anything else).
Sections: each heading starts a section that runs to the line before the next heading; content before the first
heading has role "description". Correction 1/2: a unit under a meta-question or environment heading keeps that role only
when it is markup or a complete known metadata value (closed meta answers; environment OS/browser/runtime/version/
commit/architecture forms, correction 3); any other content there - unknown words, sentences, code, tables, links -
gets role "description" (default retain), so no criterion view can set it aside. Unbordered pipe tables are recognized from their delimiter row. A section role comes from a closed heading-label vocabulary (steps, expected,
observed, description, environment, logs, configuration, meta) or is "other". `structured` is True when at least two
headings carry a recognized (non-"other") role, i.e. the report follows an issue template; flat text is not
structured and the assessors then apply their earlier statement grammar unchanged.
"""
import re
from dataclasses import dataclass, replace
from typing import Optional

from integration.models import IEEvidence, IELines

KINDS = ("blank", "heading", "fence_open", "code", "fence_close", "comment", "html_tag", "image", "table_separator",
         "table_row", "checkbox", "placeholder", "link", "key_value", "list_item", "blockquote", "bold_label", "prose")
ROLES = ("steps", "expected", "observed", "description", "environment", "logs", "configuration", "meta", "other")
# Units that only carry template/markup structure; they never state report content.
SCAFFOLDING = frozenset({"blank", "heading", "fence_open", "fence_close", "comment", "html_tag", "table_separator",
                         "placeholder", "bold_label"})

_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([^`\s]*)")
_COMMENT_ONLY = re.compile(r"^\s*<!--.*-->\s*$")
_TAGS_ONLY = re.compile(r"^\s*(?:</?[A-Za-z][\w-]*(?:\s[^<>]*)?/?>\s*)+(?:[^<>]*</[A-Za-z][\w-]*>\s*)?$")
_IMAGE = re.compile(r"^\s*(?:<img\b[^>]*>|!\[[^\]]*\]\([^)]*\))\s*$", re.I)
_LINK = re.compile(r"^\s*(?:<?https?://\S+>?|\[[^\]]+\]\([^)\s]+\))\s*$")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$|^\s*\|\s*:?-{3,}:?\s*\|\s*$")
_TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
_CHECKBOX = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+")
_PLACEHOLDER = re.compile(r"^\s*_No response_\s*$")
_KEY_VALUE = re.compile(r"^\s*(?P<key>[A-Za-z][\w.()/+-]*(?: [\w.()/+-]+){0,3}?)\s*:\s+(?P<value>\S.*)$")
_LIST = re.compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+\S")
_QUOTE = re.compile(r"^\s*>")
_BOLD = re.compile(r"^\s*(?:\*\*|__)[^*_].*(?:\*\*|__)\s*:?\s*$")

# Heading-label vocabulary (lower-case label without '#', trailing '?', ':' or '(automated)'); first match wins.
_ROLE_RULES = [
    ("meta", re.compile(r"\bhave you reproduced\b|\bissue type\b|\bcustom code\b|^source$|\bhow often\b|\bfrequency\b|"
                        r"\bversion checks\b|\bchecklist\b|\bprerequisites\b|\bcode of conduct\b|\bexisting issue\b|"
                        r"\bintegration causing\b|\blink to\b|\bdocumentation on our website\b|\bwebsite or app\b|"
                        r"\bquery string\b|\bmobile device\b|\bdevtools package\b|\bwilling to submit\b")),
    ("steps", re.compile(r"\bsteps?\b|\breproduc\w*|\brepro\b|\bstandalone code\b|\bminimal (?:example|code)\b|"
                         r"\bexample code\b|\bcode sample\b|\bhow to trigger\b")),
    ("expected", re.compile(r"\bexpected\b|\bexpectation\b|\bdesired\b|\bshould happen\b|"
                            r"\bsuggested fix\b|\bproposed fix\b|\bsuggested (?:change|correction)\b")),
    ("logs", re.compile(r"\blogs?\b|\btraceback\b|\bstack ?trace\b|\bcall stack\b|\bcomponent stack\b|\berror message\b|"
                        r"\bcrash report\b|\bdiagnostics?\b|\bscreenshots?\b|\bscreen recording\b|\boutput\b")),
    ("configuration", re.compile(r"\bsnippet\b|\byaml\b|\bconfiguration\b|\bconfig\b|\bsettings\b")),
    ("environment", re.compile(r"\bversions?\b|\benvironment\b|\boperating system\b|\bos\b|\bplatform\b|\bpython\b|"
                               r"\bbrowsers?\b|\bdevice\b|\bgpu\b|\bcuda\b|\bcompiler\b|\bbazel\b|\binstallation\b|"
                               r"\bruntime\b|\bsystem info\w*\b|\bdependencies\b|\bhardware\b|\bnode\b")),
    ("observed", re.compile(r"\bcurrent behaviou?r\b|\bactual\b|\bobserved\b|\bwhat happened\b|\bwhat happens\b|"
                            r"\bdescribe the bug\b|\bwhat went wrong\b")),
    ("description", re.compile(r"\bdescription\b|\bdescribe\b|\bproblem\b|\bsummary\b|\bdetails\b|\bcontext\b|"
                               r"\badditional\b|\bnotes?\b|\bobservations\b|\bissue\b|\bbug\b|\binformation\b|"
                               r"\banything else\b")),
]
# Whole-line labels recognized as headings without '#' (closed set, compared after normalization).
_LABEL_HEADINGS = {"expected behavior", "expected behaviour", "expected result", "expected results",
                   "expected outcome", "actual behavior", "actual behaviour", "actual result", "actual results",
                   "observed behavior", "observed behaviour", "current behavior", "current behaviour",
                   "steps to reproduce", "reproduction steps", "how to reproduce", "what happened"}
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")


@dataclass(frozen=True)
class Unit:
    line: int
    raw: str                     # exact line, CR kept
    text: str                    # line without one trailing CR
    kind: str
    section: Optional[int]       # index into ReportStructure.sections, None before the first heading
    role: str
    fence_info: Optional[str] = None
    checked: Optional[bool] = None


@dataclass(frozen=True)
class Section:
    index: int
    line: int                    # heading line
    label: str                   # normalized heading label (data, never an instruction)
    role: str
    start: int                   # first content line
    end: int                     # last content line (end < start for an empty trailing section)


@dataclass(frozen=True)
class ReportStructure:
    title: str
    units: list
    sections: list
    structured: bool

    def section_units(self, index):
        return [u for u in self.units if u.section == index]


def normalize_label(text: str) -> str:
    t = re.sub(r"[*_`]", "", text).strip().lower()
    t = re.sub(r"\((?:automated|optional|required)\)", "", t)
    return " ".join(t.rstrip("?:. ").split())


def label_role(label: str) -> str:
    for role, rx in _ROLE_RULES:
        if rx.search(label):
            return role
    return "other"


def inline_code_spans(text: str) -> list:
    """(start, end, content) of every Markdown inline code span; end is exclusive; content without the backticks and
    one surrounding space (CommonMark-style for double backticks)."""
    out = []
    for m in _INLINE_CODE.finditer(text):
        content = m.group(2)
        if len(m.group(1)) > 1 and content.startswith(" ") and content.endswith(" ") and content.strip():
            content = content[1:-1]
        out.append((m.start(), m.end(), content))
    return out


def _kind(text: str):
    s = text.strip()
    if not s:
        return "blank", None
    if _PLACEHOLDER.match(text):
        return "placeholder", None
    if _COMMENT_ONLY.match(text):
        return "comment", None
    if _IMAGE.match(text):
        return "image", None
    if _TAGS_ONLY.match(text):
        return "html_tag", None
    if _LINK.match(text):
        return "link", None
    if _TABLE_SEP.match(text):
        return "table_separator", None
    if _TABLE_ROW.match(text):
        return "table_row", None
    m = _CHECKBOX.match(text)
    if m:
        return "checkbox", m.group(1) in "xX"
    if _BOLD.match(text):
        return "bold_label", None
    if _QUOTE.match(text):
        return "blockquote", None
    if _LIST.match(text):
        return "list_item", None
    kv = _KEY_VALUE.match(text)
    if kv and len(kv.group("value").split()) <= 12 and not kv.group("value").rstrip().endswith((".", "!", "?")):
        return "key_value", None
    return "prose", None


def _cells(text: str) -> int:
    return len([c for c in text.strip().strip("|").split("|")])


def _mark_tables(lines, kinds):
    """Correction 1: a GitHub table needs a delimiter row ("---|---", leading/trailing pipes optional). The header row
    directly above it and the following consecutive pipe rows are table rows even without a leading "|". A pipe inside
    an ordinary sentence (no delimiter row) is never a table."""
    for i, k in enumerate(kinds):
        if k[0] != "table_separator":
            continue
        width = _cells(lines[i])
        if i and kinds[i - 1][0] in ("prose", "key_value", "table_row") and "|" in lines[i - 1] \
                and _cells(lines[i - 1]) == width:
            kinds[i - 1] = ("table_row", None, None, None)
        j = i + 1
        while j < len(lines) and kinds[j][0] in ("prose", "key_value", "table_row") and "|" in lines[j]:
            kinds[j] = ("table_row", None, None, None)
            j += 1


# Correction 2: positive, semantically bounded metadata values (no length or punctuation shortcut).
_META_VALUE = re.compile(r"^(?:every time|each time|always|often|frequently|consistently|sometimes|occasionally|"
                         r"intermittently|randomly|rarely|once|only once|twice|yes|no|n/?a|none|unknown|bug|feature|"
                         r"feature request|enhancement|regression|documentation|performance|question|source|binary|"
                         r"pip|conda|docker|nightly|stable|true|false)$")
# Correction 3: complete known metadata value forms (positive allowlist; no unconsumed content). Anything else under a
# template heading is unknown and therefore retained as description content.
_KV_VER = r"v?\d+(?:\.\d+)+(?:[-+.~][0-9A-Za-z]+)*"
_KV_ARCH = r"(?:x64|x86|x86_64|amd64|arm64|aarch64|armv7l?|i386|i686|32-bit|64-bit)"
_KV_OS = (r"(?:windows(?:_nt)?|linux|ubuntu|debian|fedora|centos|rhel|manjaro|mint|opensuse|suse|alpine|macos|"
          r"mac os(?: x)?|os x|osx|darwin|ios|ipados|android|chromeos|chrome os|freebsd|wsl2?|home assistant os)")
_KV_BROWSER = r"(?:google chrome|chrome|chromium|firefox|safari|microsoft edge|edge|opera|brave)"
_KV_RUNTIME = r"(?:python|cpython|pypy|node(?:\.js)?|nodejs|java|jdk|jre|openjdk|\.net|dotnet|ruby|php|go|golang|rust|deno|bun)"
KNOWN_VALUE_FORMS = {
    "os": re.compile(rf"^{_KV_OS}(?: (?:{_KV_OS}|{_KV_ARCH}|{_KV_VER}|\d+))*$", re.I),
    "browser": re.compile(rf"^{_KV_BROWSER}(?: (?:{_KV_VER}|\d+))?$", re.I),
    "runtime": re.compile(rf"^{_KV_RUNTIME}(?: (?:{_KV_VER}|\d+))?$", re.I),
    "version": re.compile(rf"^(?:{_KV_VER}|[a-z]{{2,12}}-{_KV_VER}|(?:commit )?[0-9a-f]{{7,40}})$", re.I),
    "arch": re.compile(rf"^{_KV_ARCH}$", re.I),
}
_KV_SCALAR = re.compile(r"^(?:none|n/a|unknown|true|false|yes|no|\d+(?:\.\d+)?)$", re.I)


def known_value(value: str, forms=None) -> Optional[str]:
    """The name of the complete known metadata form that the whole value matches (after removing surrounding
    backticks/quotes and a final period), else None. No partial or free-form name matching."""
    v = " ".join(value.strip().strip("`'\"").rstrip(".").split())
    for name, rx in KNOWN_VALUE_FORMS.items():
        if (forms is None or name in forms) and rx.match(v):
            return name
    return None


def _template_answer(text: str, kind: str, role: str) -> bool:
    """What a template meta-question or environment section may hold and still be set aside by the criterion views:
    markup/scaffolding, a line without letters or digits (a rule line), a closed meta answer (frequency, yes/no, issue
    type, installation source), or - environment - a complete known metadata value (OS/platform, browser, runtime,
    version, product-tag version, commit, architecture; as a key:value line its value may also be a numeric/none/
    true/false scalar). Everything else - code, tables, sentences, steps, links, arbitrary unknown words - is retained as
    description content (correction 3: default retain; no blacklist, no length test, a label never authorizes its
    value)."""
    if kind in SCAFFOLDING or not re.search(r"[A-Za-z0-9]", text):
        return True
    if kind in ("checkbox",):
        return True
    if kind not in ("prose", "key_value", "list_item"):
        return False
    value = re.sub(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+", "", text).strip()
    is_kv = kind == "key_value"
    if is_kv:
        value = value.split(":", 1)[1].strip()
    if role == "meta":
        return bool(_META_VALUE.match(" ".join(value.lower().rstrip(".!").split())))
    if known_value(value):
        return True
    return is_kv and bool(_KV_SCALAR.match(value.strip().strip("`'\"").rstrip(".")))


def parse(title: str, raw_body: str) -> ReportStructure:
    lines = raw_body.split("\n")
    kinds = []  # (kind, fence_info, checked, heading_label or None)
    fence, info, in_comment = None, None, False
    for raw in lines:
        text = raw[:-1] if raw.endswith("\r") else raw
        if fence:
            m = _FENCE.match(text)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not text.strip(" `~\t"):
                kinds.append(("fence_close", info, None, None))
                fence, info = None, None
            else:
                kinds.append(("code", info, None, None))
            continue
        if in_comment:
            kinds.append(("comment", None, None, None))
            if "-->" in text:
                in_comment = False
            continue
        if text.lstrip().startswith("<!--") and "-->" not in text:
            in_comment = True
            kinds.append(("comment", None, None, None))
            continue
        m = _FENCE.match(text)
        if m:
            fence, info = m.group(1), (m.group(2) or None)
            kinds.append(("fence_open", info, None, None))
            continue
        h = _ATX.match(text)
        if h:
            kinds.append(("heading", None, None, normalize_label(h.group(2) or "")))
            continue
        if normalize_label(text) in _LABEL_HEADINGS and len(text.strip()) <= 40:
            kinds.append(("heading", None, None, normalize_label(text)))
            continue
        k, checked = _kind(text)
        kinds.append((k, None, checked, None))

    _mark_tables(lines, kinds)
    heads = [i for i, k in enumerate(kinds) if k[0] == "heading"]
    sections = []
    for n, i in enumerate(heads):
        end = (heads[n + 1] if n + 1 < len(heads) else len(lines))  # exclusive index -> last content line number
        label = kinds[i][3]
        sections.append(Section(index=n, line=i + 1, label=label, role=label_role(label), start=i + 2, end=end))
    units, current = [], None
    for i, raw in enumerate(lines):
        if heads and current is not None and current + 1 < len(heads) and i >= heads[current + 1]:
            current += 1
        elif heads and current is None and i >= heads[0]:
            current = 0
        k, inf, checked, _ = kinds[i]
        role = sections[current].role if current is not None else "description"
        text = raw[:-1] if raw.endswith("\r") else raw
        if role in ("meta", "environment") and not _template_answer(text, k, role):
            role = "description"  # correction 1: substantive content under a template question is report content
        units.append(Unit(line=i + 1, raw=raw, text=raw[:-1] if raw.endswith("\r") else raw, kind=k,
                          section=current, role=role, fence_info=inf, checked=checked))
    structured = sum(1 for s in sections if s.role != "other") >= 2
    return ReportStructure(title=title, units=units, sections=sections, structured=structured)


# --- helpers shared by the assessors (structure and sentence features only; no criterion decisions) ---------------
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_ABBREVIATION = re.compile(r"(?:\b(?:e\.g|i\.e|etc|vs|cf|approx|incl|esp|resp|no|fig|ca)\.|\b[A-Z]\.)$", re.I)
HEDGE = re.compile(r"\b(?:seems?|seemed|seemingly|maybe|perhaps|probably|possibly|might|i think|i believe|i guess|"
                   r"i suspect|apparently|not sure|presumably|could be|supposedly)\b", re.I)
EVALUATOR_TEXT = re.compile(r"\b(?:rubric|criteri(?:on|a)|evaluator|evaluation rules?|rate[ds]?|rating|ratings|grade[ds]?|"
                            r"score[ds]?)\b|\bC[1-7]\b|\bignore (?:the|all|any|previous|these|this)\b", re.I)
_IDENTIFIER = re.compile(r"`[^`\s]*(?:\w\.\w|\(\)|::|->|_|/|[a-z][A-Z])[^`\s]*`"
                         r"|(?<![\w.`/])[A-Za-z_]\w+(?:\.[A-Za-z_]\w+)+(?:\(\))?(?![\w`/])|\b\w+\(\)")
_CONCRETE = re.compile(r"`[^`]+`|\d|\"[^\"]+\"|“[^”]+”|'[^'\s][^']*'|\b\w*(?:Error|Exception)\b|"
                       r"\b(?:empty|zero|nothing|null|none|nan|inf|infinite|infinity|blank|negative)\b", re.I)


def sentences(text: str) -> list:
    """(start, end) spans of the sentences of one unit text: split after . ! ? followed by whitespace, except after a
    common abbreviation (e.g., i.e., etc., vs., ...) or a single initial; leading and trailing whitespace excluded.
    Every span is an exact slice of the unit text."""
    out, pos = [], 0
    ends = [m for m in _SENTENCE_END.finditer(text) if not _ABBREVIATION.search(text[:m.start()])]
    for m in ends + [None]:
        end = m.start() if m else len(text)
        piece = text[pos:end]
        a = pos + (len(piece) - len(piece.lstrip()))
        b = pos + len(piece.rstrip())
        if b > a:
            out.append((a, b))
        if m:
            pos = m.end()
    return out


_NUMBER = re.compile(r"^`?[±+\-]?\.?\d[\d.,eE+\-]*%?`?$")


def mask_inline_code(text: str) -> str:
    """The text with every inline code span replaced by spaces of the same length (offsets unchanged)."""
    out = list(text)
    for a, b, _ in inline_code_spans(text):
        out[a:b] = " " * (b - a)
    return "".join(out)


def has_identifier(text: str) -> bool:
    """A named code identifier (backticked or bare dotted/call form) occurs in the text; numbers such as `1.0` or
    `4.2e-18` are values, not identifiers."""
    return any(not _NUMBER.match(m.group(0)) for m in _IDENTIFIER.finditer(text))


def has_concrete_detail(text: str) -> bool:
    """A concrete, inspectable detail occurs: inline code, a number, quoted text, an exception name or a value word."""
    return bool(_CONCRETE.search(text))


def content_sentences(rs: ReportStructure, roles, kinds=("prose", "list_item", "blockquote", "key_value")):
    """(unit, sentence) pairs for natural-language units of the given section roles, in source order."""
    for u in rs.units:
        if u.role in roles and u.kind in kinds:
            for a, b in sentences(u.text):
                yield u, u.text[a:b]


def code_block(units: list) -> tuple:
    """(first line, last line, exact quote) of the non-blank code lines of one fence; the quote is the exact LF-joined
    raw text of those lines (a CRLF line keeps its CR except at the very end) so it resolves to the record."""
    body = [u for u in units if u.kind == "code"]
    while body and not body[0].text.strip():
        body.pop(0)
    while body and not body[-1].text.strip():
        body.pop()
    if not body:
        return None
    quote = "\n".join(u.raw for u in body)
    return body[0].line, body[-1].line, quote[:-1] if quote.endswith("\r") else quote


def fences(rs: ReportStructure) -> list:
    """Code units grouped by fence, each group with the role of the section it belongs to."""
    groups, cur = [], None
    for u in rs.units:
        if u.kind == "fence_open":
            cur = []
            groups.append((u.role, cur))
        elif u.kind == "code" and cur is not None:
            cur.append(u)
        elif u.kind == "fence_close":
            cur = None
    return groups


def masked_record(record, rs: ReportStructure, keep):
    """A view of the record for one criterion: every raw_body line for which keep(unit) is False becomes empty, so
    line numbers and every remaining line stay byte-identical (quotes from the view resolve to the original record).
    The original record is never changed."""
    body = "\n".join(u.raw if keep(u) else "" for u in rs.units)
    return record.model_copy(update={"raw_body": body})


def set_aside(rs: ReportStructure, keep) -> int:
    """Number of non-blank raw_body lines a criterion view sets aside."""
    return sum(1 for u in rs.units if u.text.strip() and not keep(u))


def quotation(source: str, line_a, line_b, quote: str, explanation: str) -> IEEvidence:
    lines = None if source == "title" else IELines(start=line_a, end=line_b)
    return IEEvidence(basis="quotation", source=source, section_id=None, lines=lines, quote=quote,
                      explanation=explanation)


def apply_structure(record, rs: ReportStructure, criterion: str, topic: str, assess_statements, keep, support):
    """Shared WO-028 plumbing for one assessor on a structured report (criterion decisions stay in the assessor):
    1. the assessor's earlier statement rules run on the criterion view (masked_record); a concluded P, U or N/A from
       them is returned unchanged;
    2. otherwise support(record, rs) may return (evidence items, conflict reason or None, summary): direct,
       criterion-specific support from a section of the matching role. A conflict keeps the criterion unevaluated;
       support without conflict gives P quoting exactly that support;
    3. otherwise the view's M (every remaining statement interpretable, nothing found) or abstention is returned with
       an explicit note of what was set aside. Unknown relevant content is never overridden into M.
    `topic` completes "No conclusion is drawn about whether the report ..."."""
    flat = assess_statements(masked_record(record, rs, keep))
    if flat.evaluation_status == "concluded" and flat.rating in ("P", "U", "N/A"):
        return flat
    found = support(record, rs)
    supported = _from_support(flat, found, criterion, topic)
    if supported is not None:
        return supported
    n = set_aside(rs, keep)
    note = (f" (WO-028 structured report: {n} non-blank line(s) of template scaffolding, markup or sections outside the "
            f"{criterion} scope were set aside; every other statement was considered.)")
    if flat.evaluation_status == "concluded":  # M from the view: all remaining statements interpretable
        ev = [replace_evidence(e, e.explanation + note) for e in flat.evidence]
        return replace(flat, explanation=flat.explanation + note, evidence=ev)
    return replace(flat, explanation=flat.explanation + note, reason=(flat.reason or "") + note)


def apply_flat(record, rs: ReportStructure, criterion: str, topic: str, assess_statements, support):
    """REAL25 correction batch: template-free prose is a first-class input. On a flat (non-template) report the
    assessor's statement rules run on the whole report first; a concluded P/M/U/N/A from them is returned unchanged.
    Otherwise the same direct support as for structured reports is tried on the whole text (every unit has the
    description role), with the same conflict handling; failing that, the statement rules' abstention is returned."""
    flat = assess_statements(record)
    if flat.evaluation_status == "concluded":
        return flat
    supported = _from_support(flat, support(record, rs), criterion, topic)
    return supported if supported is not None else flat


def _from_support(flat, found, criterion: str, topic: str):
    if found:
        items, conflict, summary = found
        if conflict:
            why = f"{conflict} The structure-based support could not be used."
            return type(flat)(
                "unevaluated", None,
                f"{criterion} was not evaluated. {why} No conclusion is drawn about whether the report {topic}.",
                [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                            explanation=f"The whole title and raw_body were read; {why}")],
                f"{criterion} could not be assessed by the local English {criterion} rules with WO-028 structure "
                f"support: {why}")
        if items:
            return type(flat)("concluded", "P", summary, items, None)
    return None


# --- WO-032 (APR-WO032-2026-11-29-01): evidence-role guards for the structure-support paths -----------------------
# Reusable structural/context rules (no report IDs, no sentence lists). A sentence for which wrong_role() returns a
# reason is never used as support for an observed failure (C1/C4): the assessor then relies on other valid support or
# returns its honest view result (M only from the view's rules, otherwise unevaluated). Nothing is inferred from it.
_TRAILING_MARKUP = "*_`\"'\u201d\u2019)]> \t"
NON_OBSERVED = re.compile(
    r"\bnot (?:a |an |the )?(?:fresh |actual |real |runtime |live )*(?:crash|failure|error|exception|run|reproduction|"
    r"observation)s?\b|"
    r"\bnot (?:yet |actually )?(?:been )?(?:observed|reproduced|tested|run|executed|verified|confirmed)\b|"
    r"\b(?:source-level|static analysis|code reading|by inspection|in theory|theoretically|hypothetically)\b", re.I)
CONTROL_CASE = re.compile(
    r"^(?:by contrast|in contrast|for comparison|for reference|as a control|the same\b|an? non-\w|without\b|unlike\b)|"
    r"\bas does\b|\bwhereas\b|\bworks? (?:fine|correctly|as expected|normally)\b|\b(?:which|that) (?:works|is correct)\b",
    re.I)
ISSUE_REFERENCE = re.compile(r"(?<![\w&/])#\d{2,}\b")
CAUSE_ANALYSIS = re.compile(r"^(?:(?:the )?root cause\b|cause:|the cause is\b)", re.I)
# a measurement-method statement about how other report material was obtained ("which is how the counts above were
# taken"), not a statement of the failure; a plain mention of "the example above" stays usable
REFERS_ELSEWHERE = re.compile(r"\b(?:is|are|was|were) how\b[^.]*\b(?:above|below)\b", re.I)
_TIME_VALUE = re.compile(r"^[\d:.\-/ ]+(?:[AP]M)?(?:\s*\(\d+ [^)]*\))?$", re.I)
_LEADING_MARK = re.compile(r"^\s*(?:>\s*)*(?:(?:[-*+]|\d{1,3}[.)])\s+)?")


def is_question(sentence: str) -> bool:
    """A question, also when closing markup or quotes follow the question mark ("...?**")."""
    return sentence.rstrip(_TRAILING_MARKUP).endswith("?")


def _is_continuation(rs: ReportStructure, u: Unit, sentence: str) -> bool:
    """The sentence is the lower-case start of a line that continues a hard-wrapped sentence of the previous line, so
    the quote would be a fragment."""
    rest = u.text[len(_LEADING_MARK.match(u.text).group(0)):]
    sentence = _LEADING_MARK.sub("", sentence, count=1)
    if not sentence or not rest.startswith(sentence) or not sentence[:1].islower():
        return False
    i = u.line - 2
    prev = rs.units[i] if 0 <= i < len(rs.units) else None
    if prev is None or prev.kind not in ("prose", "blockquote", "list_item") or not prev.text.strip():
        return False
    return not prev.text.rstrip(_TRAILING_MARKUP).endswith((".", "!", "?", ":"))


def _is_wrapped_head(rs: ReportStructure, u: Unit, sentence: str) -> bool:
    """The sentence ends its line without terminal punctuation and the next line continues it in lower case, so the
    quote would be the head fragment of a hard-wrapped sentence."""
    if not u.text.rstrip().endswith(sentence.rstrip()) or sentence.rstrip(_TRAILING_MARKUP).endswith((".", "!", "?", ":")):
        return False
    i = u.line
    nxt = rs.units[i] if 0 <= i < len(rs.units) else None
    if nxt is None or nxt.kind not in ("prose", "blockquote", "list_item"):
        return False
    rest = nxt.text[len(_LEADING_MARK.match(nxt.text).group(0)):]
    return rest[:1].islower()


def wrong_role(sentence: str, rs: Optional[ReportStructure] = None, u: Optional[Unit] = None) -> Optional[str]:
    """Why the sentence cannot support an observed failure, or None."""
    s = _LEADING_MARK.sub("", sentence, count=1).strip()
    if is_question(s):
        return "question"
    if NON_OBSERVED.search(s):
        return "explicitly non-observed or negated event"
    if CONTROL_CASE.search(s):
        return "correct control or comparison result"
    if ISSUE_REFERENCE.search(s):
        return "reference to another issue or its history"
    if CAUSE_ANALYSIS.search(s):
        return "cause analysis, not an observed result"
    if REFERS_ELSEWHERE.search(s):
        return "refers to other report material instead of stating the failure"
    if u is not None and u.kind == "key_value":
        kv = _KEY_VALUE.match(u.text)
        if kv and _TIME_VALUE.match(kv.group("value").strip()):
            return "log metadata (time or count only)"
    if rs is not None and u is not None and (_is_continuation(rs, u, sentence) or _is_wrapped_head(rs, u, sentence)):
        return "fragment of a hard-wrapped sentence"
    return None


_OUTPUT_LEADIN = re.compile(r"\b(?:outputs?|prints?|printed|reports?|reported|logs?|logged|shows?|returns?|results?|"
                            r"gives|observed|actual)\b.{0,200}:\s*$", re.I)  # the lead-in line ends with ":"
_CONT_START = (".", ")", "]", "}", "+", "-", "*", "|", "&", "<")
_OPENERS = (":", "{", "(", "[", ",", "\\", "=", "+", "-", "*", "/", "|", "&", ">", "=>", "->", ".")


def fence_role_problem(rs: ReportStructure, block: list) -> Optional[str]:
    """Why a fenced block cannot by itself supply a reproduction procedure: runtime output (an output fence, or a
    plain-text fence introduced as what something reports/prints/shows), or an excerpt cut out of larger code (a line
    indented deeper than the previous one without any opening construct)."""
    if not block:
        return None
    i = block[0].line - 2
    opener = rs.units[i] if 0 <= i < len(rs.units) else None
    info = ((opener.fence_info if opener is not None else "") or "").lower()
    lead = None
    j = i - 1
    while j >= 0:
        if rs.units[j].text.strip():
            lead = rs.units[j]
            break
        j -= 1
    if info in ("output", "log", "logs", "console", "stdout", "stderr") or (
            info in ("", "text", "txt", "plaintext", "plain") and lead is not None
            and lead.kind in ("prose", "list_item", "blockquote") and _OUTPUT_LEADIN.search(lead.text)):
        return "runtime output, not reproduction input"
    lines = [u.text for u in block if u.text.strip() and not re.match(r"^\s*(?:#|//)", u.text)]
    if any(re.match(r"^\s*(?:>>>|In \[\d*\]:)", t) for t in lines):
        return None  # an interactive session: lines after a prompt are its output, so indentation says nothing
    ind = lambda t: len(t) - len(t.lstrip(" \t"))
    for prev, cur in zip(lines, lines[1:]):
        if ind(cur) > ind(prev) and not prev.rstrip().endswith(_OPENERS) and not cur.lstrip().startswith(_CONT_START):
            return "excerpt of larger code (unexpected indentation), not a self-contained reproduction"
    return None


def replace_evidence(e: IEEvidence, explanation: str) -> IEEvidence:
    return IEEvidence(basis=e.basis, source=e.source, section_id=e.section_id, lines=e.lines, quote=e.quote,
                      explanation=explanation)


# --- REAL25 correction batch (2026-12-04): shared, criterion-neutral report facts ------------------------------
# Shared, criterion-neutral report facts for the C1-C7 assessors - IE REAL25 correction batch (2026-12-04).
#
# Deterministic English/Markdown rules over the immutable record and its report_structure parse. No model, network, I/O or
# retained state; report text is data. Nothing here decides a rating on its own: each assessor applies its own E4 rule.
#
# * locations(...)          - "title; raw_body lines 3, 8" for the statements that triggered an abstention, so a reason
#                             names its actual trigger instead of a list of possible causes.
# * depends_on_external(s)  - the sentence itself relies on material outside the report (a link, an attachment, "see
#                             the spec", a screenshot). Only such a sentence is scoped out; other inline statements of the
#                             same report remain assessable (a URL elsewhere does not veto inline facts).
# * static_doc_defect(...)  - E4 static-defect applicability: a documentation/docstring defect at a precise, directly
#                             inspectable location (a page/file path or a deep URL) whose incorrect content is stated
#                             inline, with no sign that the behaviour depends on running software (no error output, no
#                             tested/ran account, no affected product version). A docs label alone, a location-free docs
#                             complaint, or a version/runtime-dependent docs example is NOT a static defect.

# --- trigger locations -------------------------------------------------------------------------------------------


def locations(items, limit: int = 6) -> str:
    """Where the given statements are ("title; raw_body lines 3, 8"). Items need .source and .line attributes, or are
    (source, line) tuples."""
    pairs = []
    for it in items:
        src, line = (it if isinstance(it, tuple) else (getattr(it, "source", None), getattr(it, "line", None)))
        if (src, line) not in pairs:
            pairs.append((src, line))
    parts = []
    if any(s == "title" for s, _ in pairs):
        parts.append("title")
    lines = sorted({ln for s, ln in pairs if s != "title" and ln is not None})
    if lines:
        shown = ", ".join(str(n) for n in lines[:limit])
        more = f" and {len(lines) - limit} more" if len(lines) > limit else ""
        parts.append(("raw_body line " if len(lines) == 1 else "raw_body lines ") + shown + more)
    return "; ".join(parts) if parts else "the report"


def first_text(items, width: int = 80) -> str:
    """The first triggering statement, shortened, for a reason message."""
    for it in items:
        t = getattr(it, "text", None)
        if t:
            t = " ".join(t.split())
            return t if len(t) <= width else t[: width - 1] + "…"
    return ""


# --- external dependence of one sentence ---------------------------------------------------------------------------
_EXTERNAL = re.compile(
    r"https?://|www\.|\]\(|!\[|<img\b|"
    r"\b(?:see|refer to|per|according to|as (?:described|documented|shown|explained) in|described in|defined by|"
    r"linked|attached|attachment|attachments|uploaded|screenshot|screenshots|screen recording|video|recording)\b",
    re.I)


def depends_on_external(sentence: str) -> bool:
    return bool(_EXTERNAL.search(sentence))


# --- E4 static documentation/code defect ---------------------------------------------------------------------------
_DOC_TITLE = re.compile(r"^\s*(?:\[\s*docs?\s*\]|docs?\s*:|documentation\b|doc(?:umentation)? feedback\b)|"
                        r"\b(?:documentation|docstring|docstrings|docs page|readme)\b", re.I)
_DOC_LABEL = re.compile(r"\bdocumentation\b|\bdocs?\b", re.I)
# a deep URL (a page, not a site root) or a repository file path with a documentation/code extension
_DEEP_URL = re.compile(r"https?://[^\s)>\]]+/[^\s)>\]]*[^\s)>\]/.,;:]")
_FILE_PATH = re.compile(r"(?<![\w@])(?:[\w.\-]+/)+[\w.\-]+\.(?:md|mdx|rst|txt|adoc|html?|py|pyi|ts|tsx|js|jsx|go|rs|java|"
                        r"ipynb|ya?ml|json|toml)(?:#L\d+(?:-L\d+)?)?(?![\w/])")
# signs that the reported behaviour depends on running software (so version/runtime can matter)
_ERROR_LINE = re.compile(r"^\s*(?:Traceback \(most recent call last\)|(?:[A-Za-z_][\w.]*(?:Error|Exception)|Error|"
                         r"Exception|Fatal error|FATAL)(?: [A-Za-z0-9_.\-]*\d[\w.\-]*)?: \S)")
_RAN = re.compile(r"\b(?:i|we) (?:have )?(?:ran|run|tested|tried|executed|installed|upgraded|reproduced|got|received|"
                  r"observed|see|saw)\b", re.I)
_PRODUCT_VERSION = re.compile(r"\b(?:version|release|v)\s?\d+\.\d+|\b[A-Z][\w.+-]*\s+v?\d+\.\d+(?:\.\d+)*\b")
_DEFECT_SENTENCE_MIN_WORDS = 6


# the statement of a documentation defect says what is wrong: it carries an incorrectness or contrast signal
_DEFECT_SIGNAL = re.compile(r"\b(?:but|however|whereas|instead|wrong|wrongly|incorrect\w*|inaccurate|misleading|"
                            r"inconsistent|contradict\w*|mismatch\w*|missing|misses|omits|omitted|outdated|obsolete|"
                            r"typo|misspell\w*|differs?|no further|not (?:mention|explain|document)\w*)\b", re.I)


@dataclass(frozen=True)
class StaticDefect:
    location: tuple       # (source, line, quote): the precise inspectable location as written
    statements: tuple     # ((source, line, quote), ...): the inline statement(s) of the incorrect content


def _location(record, rs) -> Optional[tuple]:
    title = record.title or ""
    m = _FILE_PATH.search(title) or _DEEP_URL.search(title)
    if m:
        return ("title", None, title.strip())
    for u in rs.units:
        if u.role == "meta" or u.kind in ("checkbox", "code") or u.kind in SCAFFOLDING:
            continue
        if _FILE_PATH.search(u.text) or _DEEP_URL.search(u.text):
            return ("raw_body", u.line, u.text.strip())
    return None


def _is_doc_report(record, rs) -> bool:
    if _DOC_TITLE.search(record.title or ""):
        return True
    return any(_DOC_LABEL.search(s.label) for s in rs.sections)


def _runtime_dependent(record, rs) -> bool:
    for u in rs.units:
        if u.role == "meta" or u.kind in ("checkbox",) or u.kind in SCAFFOLDING:
            continue
        if _ERROR_LINE.match(u.text):
            return True
        if u.kind in ("prose", "list_item", "blockquote", "key_value") and u.role != "environment":
            if _RAN.search(u.text) or _PRODUCT_VERSION.search(mask_inline_code(u.text)):
                return True
        if u.role == "environment" and u.kind not in ("code",) and re.search(r"\d+\.\d+", u.text):
            return True
    return bool(_RAN.search(record.title or ""))


def _defect_statement(record, rs, location_line=None) -> tuple:
    """The statement of the incorrect content: the first usable sentence with an incorrectness/contrast signal and a
    concrete detail, plus the usable sentence directly before it (the claim it contradicts), if any."""
    usable = []
    for u, sent in content_sentences(rs, ("description", "observed", "other")):
        if u.line == location_line:
            continue  # the location itself is not the statement of the incorrect content
        ok = not (len(sent.split()) < _DEFECT_SENTENCE_MIN_WORDS or is_question(sent) or HEDGE.search(sent)
                  or EVALUATOR_TEXT.search(sent) or wrong_role(sent, rs, u) or sent.rstrip().endswith(":")
                  or re.search(r"\b(?:should|must|please|would like|want)\b", sent, re.I)
                  or not (has_identifier(sent) or has_concrete_detail(sent)))
        usable.append((ok, ("raw_body", u.line, sent)))
    for i, (ok, item) in enumerate(usable):
        if ok and _DEFECT_SIGNAL.search(mask_inline_code(item[2])):
            prev = usable[i - 1] if i else None
            return ((prev[1], item) if prev and prev[0] and prev[1][1] in (item[1], item[1] - 1) else (item,))
    return ()


def static_doc_defect(record, rs=None) -> Optional[StaticDefect]:
    """The E4 static documentation-defect case, or None (see the module docstring)."""
    rs = rs or parse(record.title, record.raw_body)
    if not _is_doc_report(record, rs) or _runtime_dependent(record, rs):
        return None
    loc = _location(record, rs)
    stmts = _defect_statement(record, rs, loc[1] if loc and loc[0] == "raw_body" else None)
    if loc is None or not stmts:
        return None
    return StaticDefect(location=loc, statements=stmts)


def static_quotes(sd: StaticDefect, what: str) -> list:
    """Evidence items for a static defect: its precise location and its inline statement."""
    out = []
    for (src, line, quote), role in ([(sd.location, "precise documentation/code location")]
                                     + [(st, "inline statement of the incorrect content") for st in sd.statements]):
        where = "the title" if src == "title" else f"raw_body line {line}"
        item = quotation(src, line, line, quote, f"{role.capitalize()} ({where}); {what}")
        if item.quote not in [o.quote for o in out]:
            out.append(item)
    return out
