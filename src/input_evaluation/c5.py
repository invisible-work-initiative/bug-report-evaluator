"""Bounded local C5 (environment and version) assessor - WO-023.

WO-028 (APR-WO028-2026-11-26-01): on a structured issue-template report (report_structure.parse(...).structured)
the WO-028 section at the end of this module applies (criterion view + direct section-role support); flat text
keeps the rules below unchanged.

Deterministic English phrase rules, independent of the other assessors (it neither calls them nor uses their ratings). No
model, network, execution or external data. It reads the complete immutable title and raw_body, splits them into
statements (lines, then sentence ends) and extracts environment facts from each statement.

E4 C5 asks whether the report identifies the affected software version, release or commit and the environment details the
behaviour could depend on. This bounded subset requires, for an ordinary (dynamic) report, a software version or commit
plus the operating system; when the report concerns browser/DOM behaviour it also requires the browser (E4 Report09
calibration: a framework version alone does not cover a browser-dependent issue). It does not demand every imaginable
hardware or configuration field and does not check that a stated version exists.

Facts (case-insensitive; an optional "Case <X>:" label scopes a statement to its own environment):
  * version  - "version|release [:] <n.n...>", a bare dotted number "<n.n[.n...]>" (not part of an OS, browser or runtime
               name), or "commit <hex7-40>". "It worked in/on <version>" names an old release, not the affected one.
  * os       - Ubuntu, Debian, Fedora, Linux, Windows, macOS/Mac OS/OS X, iOS, Android, ChromeOS [+ version], optionally
               labeled "OS:" / "Operating system:" / "Platform:".
  * browser  - Chrome, Chromium, Firefox, Safari, Microsoft Edge, Opera [+ version], optionally labeled "Browser:".
  * runtime  - Python/Node/Java/JDK/JRE/.NET/Ruby/PHP/Go followed by a version.
  * config   - "default configuration|settings", "no extensions|plugins enabled|installed", "<x> plugin|extension enabled".
  * admission - "The <problem> happens only with one particular <thing>; its <detail> is not included/provided/..." or
               "The version|operating system|browser is not stated/...": the report says a relevant detail is missing.
After the recognised phrases are removed, any remaining environment word (version, build, nightly, runtime, platform, environment, configuration, kernel, driver, ...) makes the statement unsupported (a bare
mention of "browser" names the context, not a value, and only triggers the browser requirement). Report text that addresses the
evaluator (rate, rating, rubric, criteria, ignore the ...) is data, never an instruction, and is unsupported.

Decision rules (E4 order N/A, M, U, P; an established contradiction is checked before absent fields, WO-023 correction 1):
  1. Any unsupported statement, or a report of six or more words without a single common English function word ->
     unevaluated (unsupported_content). Markdown headings are skipped.
  2. "Static <defect|typo|error> at|in <file> line <n>." plus its inline content "Inline text at that location: "..."."
     -> N/A quoting both (a static declaration without inline content -> unevaluated).
  3. Two statements in the same (unlabeled or same-labeled) environment giving incompatible affected versions (neither a
     dotted prefix of the other), different operating systems or browsers, or the same OS/browser/runtime with
     incompatible versions -> U quoting both, even if another field is missing. Separately labeled environments,
     different coexisting runtimes and old-versus-new releases are not conflicts.
  4. An admitted missing detail, no version/commit, no operating system, or browser/DOM context without a browser -> M
     with a whole-report absence_check naming what is missing - unless a statement points to external material (URL,
     attachment, link), which could hold the absent details -> unevaluated.
  5. Otherwise P, quoting every statement that supplies an affected version, OS, browser, runtime or configuration fact.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

from integration.models import IEEvidence, IELines, IEReportRecord

from . import report_structure as _rs

ENGINE = "local English C5 rules (WO-023 supported subset)"

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_STEP_NUMBER_ONLY = re.compile(r"^\d{1,2}[.)]$")
_LABEL = re.compile(r"^case (?P<case>[a-z0-9]{1,3}): (?P<body>.+)$")
_INSTRUCTION = re.compile(r"(?<!frame )(?<!bit )(?<!sample )(?<!refresh )\b(?:rate|rated|rating|ratings|rubric|criteria|criterion|evaluator|grade|graded|score|"
                          r"scored)\b|\bignore (?:the|all|any|previous|these|this)\b")
_STATIC_DECL = re.compile(r"^static (?:defect|typo|error|issue|text defect) (?:at|in) [\w./\-]+\.[a-z0-9]{1,6} line \d+$")
_STATIC_INLINE = re.compile(r"^inline (?:text|content) at (?:that|this) location: [\"“'].+[\"”']$")
_ADMISSION = re.compile(
    r"^(?:the )?(?:crash|bug|problem|issue|failure|error) (?:only )?(?:happens|occurs) only (?:with|for|in|on) (?:one|a) "
    r"(?:particular|specific|certain) [a-z][\w-]*(?: [a-z][\w-]*){0,2}; (?:its|their) (?:[a-z][\w-]* ){0,2}"
    r"(?:version|versions|configuration|settings|details?) (?:is|are) not (?:included|supplied|provided|given|stated|known)$"
    r"|^(?:the )?(?:software version|version|operating system|os|browser)(?: version)? (?:is|was) not "
    r"(?:included|supplied|provided|given|stated|known)$")

_NUM = r"\d+(?:\.\d+)*"
_OS = re.compile(rf"\b(?:(?:os|operating system|platform): )?(?P<os>ubuntu|debian|fedora|linux mint|arch linux|linux|"
                 rf"windows|macos|mac os x|mac os|os x|ios|android|chromeos|chrome os|darwin|wsl2?)(?: (?P<ver>{_NUM}))?\b")
# REAL25 batch: a product-labelled version in prose ("In Ollama 0.40.18 on macOS", "Compose v5.6.1"). It identifies an
# affected version but is kept out of the conflict check, because a report may name several products/dependencies.
_PRODUCT_VERSION = re.compile(r"(?<![\w.])(?P<name>[A-Z][\w+\-]*|`[^`\s]{2,40}`)\s+"
                              r"v?(?P<ver>\d+\.\d+(?:\.\d+)*)(?!\w|\.\w)")  # a sentence-final period is allowed
_NOT_PRODUCT = re.compile(r"^(?:figure|fig|section|step|steps|line|lines|table|chapter|page|item|rule|example|issue|"
                          r"pr|pull|version|release|python|node|java|ruby|php|go|windows|macos|ubuntu|debian|fedora|"
                          r"android|ios|chrome|firefox|safari|edge|opera|the|a|an|in|on|at|from|to|with|and|or)$", re.I)
# a closed-choice template answer that names no value ("Other", "N/A", "unknown"): no fact, and nothing unreadable
_NO_VALUE = re.compile(r"^`?(?:other|others|n/?a|none|unknown|not applicable|not sure|-)`?\.?$", re.I)
_SHELL_LINE = re.compile(r"^\s*[$>%]\s+\S")
# closeout: a statement about an earlier/working release names an old version, not the affected one
_OLD_CONTEXT = re.compile(r"\b(?:worked|was working|used to work|works fine|last working|previous(?:ly)?|before "
                          r"upgrading|downgrad\w*|regression from)\b", re.I)
# closeout: bounded OS relevance (E4 C5: environment details "relevant to the behavior")
_OS_RELEVANT = re.compile(r"\b(?:install(?:er|ers|ation|ing)?|uninstall\w*|package manager|drivers?|gpu|cuda|graphics|"
                          r"display scaling|monitor|window manager|title ?bar|fonts?|keyboard|shortcuts?|hotkeys?|"
                          r"clipboard|file ?system|file permissions?|permission denied|path separators?|line endings?|"
                          r"crlf|symlinks?|segfault|segmentation fault|native librar\w*|dll|dylib|system tray|menu ?bar|"
                          r"notifications?|audio|microphone|camera|webcam|bluetooth|usb|printers?|systemd|launchd|"
                          r"registry|desktop shortcut|desktop icon|"
                          # a process-level failure of an application (crash, unexpected close, freeze, hang) commonly
                          # depends on the operating system
                          r"crash\w*|closes (?:when|after|on|immediately|unexpectedly)|closed (?:when|after|"
                          r"immediately|unexpectedly)|freez\w*|froze|hangs?|hung|abort\w*|core dump)\b", re.I)
_OS_IRRELEVANT = re.compile(r"\b(?:every|all|any) (?:platforms?|os|oses|operating systems?)\b|\bplatform[- ]independent\b|"
                            r"\bcross[- ]platform\b|\bregardless of (?:the )?(?:os|platform|operating system)\b|"
                            r"\bon (?:all|every) (?:os|oses|platforms?|operating systems?)\b", re.I)
_BRANCH = re.compile(r"^`?(?P<branch>main|master|develop|development|trunk|dev)`?(?: branch)?$", re.I)
_BROWSER = re.compile(rf"\b(?:browser: )?(?P<browser>google chrome|chrome|chromium|firefox|safari|microsoft edge|opera)"
                      rf"(?: (?P<ver>{_NUM}))?\b")
_RUNTIME = re.compile(rf"\b(?:runtime: )?(?P<rt>python|node\.js|node|java|jdk|jre|\.net|ruby|php|go) (?P<ver>{_NUM})\b")
_OLD = re.compile(rf"\b(?:it |this )?(?:worked|was working|works|worked fine|was fine)(?: fine| correctly| as expected)? "
                  rf"(?:in|on|with|before) (?:version |release |v)?(?P<ver>{_NUM})\b")
_VERSION = re.compile(rf"\b(?:version|release)(?::)? ?v?(?P<ver>{_NUM})\b|\bv(?P<vver>{_NUM})\b"
                      rf"|(?<![\w.])(?P<bare>\d+\.\d+(?:\.\d+)*)(?![\w.])")
_COMMIT = re.compile(r"\bcommit:? (?P<commit>[0-9a-f]{7,40})\b")
_CONFIG = re.compile(r"\bdefault (?:configuration|settings|config)\b|\bno (?:extensions|plugins|add-ons) "
                     r"(?:enabled|installed)\b|\b[a-z][\w-]* (?:plugin|extension) (?:is |was )?(?:enabled|disabled)\b")
_ENV_WORD = re.compile(r"\b(?:version|versions|release|releases|commit|build|builds|nightly|runtime|"
                       r"operating system|os|platform|environment|configuration|config|kernel|firmware|driver|drivers|"
                       r"hardware|gpu|cpu|python|node|jdk|jre)\b")
# Bounded English check (whole report): a title+body of six or more words without a single common English function
# word is outside the supported language.
_ENGLISH = re.compile(r"\b(?:the|a|an|i|it|is|are|was|were|to|of|on|in|and|or|after|when|with|my|this|that|be|not|no|"
                      r"for|from|at|by|we|you|should|does|did|do|has|have|then|every|time|happens)\b")
_REFERENCE = re.compile(r"https?://|www\.|\]\(|\b(?:attached|attachment|attachments|linked|link|url|uploaded|see "
                        r"the|see attached|refer to)\b")
_HEADING = re.compile(r"^#{1,6}\s")
_BROWSER_CONTEXT = re.compile(r"\b(?:browser|browsers|web ?page|website|web app|dom|javascript|html|click event|"
                              r"event listener|chrome|chromium|firefox|safari|microsoft edge)\b")


@dataclass
class _Facts:
    text: str
    source: str
    line: Optional[int]
    case: Optional[str] = None
    versions: list = field(default_factory=list)
    old: list = field(default_factory=list)
    oses: list = field(default_factory=list)
    browsers: list = field(default_factory=list)
    runtimes: list = field(default_factory=list)
    config: bool = False
    product: list = field(default_factory=list)   # REAL25: product-labelled versions (identify, never conflict)
    kind: str = "other"  # other, heading, reference, static_decl, static_inline, admission, instruction, unsupported

    @property
    def supplies(self) -> bool:
        return bool(self.versions or self.oses or self.browsers or self.runtimes or self.config or self.product)


@dataclass(frozen=True)
class C5Assessment:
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


def _facts(text: str, source: str, line: Optional[int], bare: bool = True) -> _Facts:
    f = _Facts(text, source, line)
    n = _norm(text)
    if _HEADING.match(n):
        f.kind = "heading"  # a Markdown heading names a section; its value is read from the following lines
        return f
    if _INSTRUCTION.search(n):
        f.kind = "instruction"
        return f
    if _STATIC_DECL.match(n):
        f.kind = "static_decl"
        return f
    if _STATIC_INLINE.match(n):
        f.kind = "static_inline"
        return f
    if _ADMISSION.match(n):
        f.kind = "admission"
        return f
    lab = _LABEL.match(n)
    if lab:
        f.case, n = lab.group("case"), lab.group("body")
    old_context = bool(_OLD_CONTEXT.search(text))
    for m in _PRODUCT_VERSION.finditer(text):  # original case: a capitalized or code-formatted product name
        name = m.group("name").strip("`")
        if not _NOT_PRODUCT.match(name.split()[0]) and not _NOT_PRODUCT.match(name.split()[-1]):
            if old_context:
                f.old.append(m.group("ver"))  # closeout: "It worked in Fooapp 3.13.0" names an old release
            else:
                f.product.append((name.lower(), m.group("ver")))

    def take(pattern, sink, group, value=None):
        nonlocal n
        for m in pattern.finditer(n):
            sink.append(value(m) if value else m.group(group))
        n = pattern.sub(" ", n)

    if _OS_IRRELEVANT.search(n):  # closeout: "happens on every platform" states that any operating system applies
        f.oses.append(("any", None))
        n = _OS_IRRELEVANT.sub(" ", n)
    take(_OLD, f.old, "ver")
    take(_OS, f.oses, None, lambda m: (m.group("os"), m.group("ver")))
    take(_BROWSER, f.browsers, None, lambda m: (m.group("browser"), m.group("ver")))
    take(_RUNTIME, f.runtimes, None, lambda m: (m.group("rt"), m.group("ver")))
    take(_COMMIT, f.versions, None, lambda m: "commit " + m.group("commit"))
    take(_VERSION, f.versions, None, lambda m: m.group("ver") or (m.group("vver") if (bare or "." in (m.group("vver") or ""))
                                                                 else None) or (m.group("bare") if bare else None))
    f.versions = [v for v in f.versions if v]  # WO-028: outside environment sections a bare decimal is not a version
    labelled = {v for _, v in f.product} | set(f.old)
    f.versions = [v for v in f.versions if v not in labelled]  # closeout: a product-labelled number is counted once
    if _CONFIG.search(n):
        f.config = True
        n = _CONFIG.sub(" ", n)
    if _ENV_WORD.search(_norm(_rs.mask_inline_code(text)) if "`" in text else n):
        # REAL25: an environment word only inside inline code (a command name such as `docker version`) is not a claim
        f.kind = "unsupported"  # an environment statement outside the supported phrases
    elif _REFERENCE.search(n):
        f.kind = "reference"  # external material: it could hold details that are absent from the text
    return f


def _compatible(a: str, b: str) -> bool:
    if a.startswith("commit ") or b.startswith("commit "):
        return a == b
    pa, pb = a.split("."), b.split(".")
    k = min(len(pa), len(pb))
    return pa[:k] == pb[:k]


def _where(f: _Facts) -> str:
    return "the title" if f.source == "title" else f"raw_body line {f.line}"


def _quote(f: _Facts, explanation: str) -> IEEvidence:
    lines = IELines(start=f.line, end=f.line) if f.source == "raw_body" else None
    return IEEvidence(basis="quotation", source=f.source, section_id=None, lines=lines, quote=f.text,
                      explanation=explanation)


def _abstain(why: str) -> C5Assessment:
    reason = f"C5 could not be assessed by the {ENGINE}: {why}"
    return C5Assessment(
        "unevaluated", None,
        f"C5 was not evaluated. {why} No conclusion is drawn about whether the report identifies its version and "
        "environment.",
        [IEEvidence(basis="source_reference", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"The whole title and raw_body were read; {why}")],
        reason)


def _missing(detail: str) -> C5Assessment:
    return C5Assessment(
        "concluded", "M",
        "Searched the complete title and raw_body for the affected software version and the environment details the "
        f"behaviour could depend on. {detail} Nothing missing is invented or inferred.",
        [IEEvidence(basis="absence_check", source="whole_report", section_id=None, lines=None, quote=None,
                    explanation=f"Searched the title and raw_body for version and environment details; {detail}")],
        None)


def _conflict(a: _Facts, b: _Facts, what: str) -> C5Assessment:
    return C5Assessment(
        "concluded", "U",
        f'The report gives mutually exclusive {what} for the same environment ("{a.text}" and "{b.text}"), so the '
        "affected context cannot be determined reliably.",
        [_quote(a, f"One of two conflicting {what} statements ({_where(a)})."),
         _quote(b, f"The other conflicting {what} statement ({_where(b)}).")],
        None)


def _named_conflict(a: list, b: list, disjoint_names: bool) -> bool:
    """(name, version) facts of two statements: different names (when names are exclusive) or the same name with
    incompatible versions."""
    if not a or not b:
        return False
    if disjoint_names and {n for n, _ in a}.isdisjoint({n for n, _ in b}):
        return True
    return any(na == nb and va and vb and not _compatible(va, vb) for na, va in a for nb, vb in b)


def _unattributed(seen: list) -> Optional[str]:
    """An unlabeled version and a product-labelled version that disagree in the same context: it cannot be told which
    product the unlabeled one belongs to."""
    for i, a in enumerate(seen):
        for b in seen:
            if a is b or a.case != b.case:
                continue
            if any(n != "dump" and not _compatible(v, pv) for v in a.versions for n, pv in b.product):
                return (f'an unlabeled version ("{a.text}") and a product-labelled version ("{b.text}") disagree in the '
                        "same context, and the bounded rules cannot attribute the unlabeled version to a product.")
    return None


def _first_conflict(seen: list) -> Optional[C5Assessment]:
    for i, a in enumerate(seen):
        for b in seen[i + 1:]:
            if a.case != b.case:
                continue  # separately labeled environments are not a conflict
            if any(not _compatible(x, y) for x in a.versions for y in b.versions):
                return _conflict(a, b, "software versions")
            if any(na == nb and not _compatible(va, vb) for na, va in a.product for nb, vb in b.product
                   if na != "dump" and nb != "dump"):  # closeout: same affected product, same context
                return _conflict(a, b, "versions of the same product")
            if _named_conflict(a.oses, b.oses, disjoint_names=True):
                return _conflict(a, b, "operating systems")
            if _named_conflict(a.browsers, b.browsers, disjoint_names=True):
                return _conflict(a, b, "browsers")
            if _named_conflict(a.runtimes, b.runtimes, disjoint_names=False):  # several runtimes may coexist
                return _conflict(a, b, "runtime versions")
    return None


def _static_na(sd) -> C5Assessment:
    items = _rs.static_quotes(sd, "a static defect at this location does not depend on a version or runtime environment.")
    return C5Assessment(
        "concluded", "N/A",
        "The report concerns a visible static documentation/code defect at a precise location and states the incorrect "
        "content inline; no running software, version or environment is involved in assessing it (E4 C5 N/A): "
        + " ".join(f'"{i.quote}"' for i in items) + " The location was not accessed.",
        items, None)


def assess(record: IEReportRecord) -> C5Assessment:
    rs = _rs.parse(record.title, record.raw_body)
    sd = _rs.static_doc_defect(record, rs)  # REAL25: E4 decision order - N/A is checked first
    if sd is not None:
        return _static_na(sd)
    if not rs.structured:  # flat text: the WO-023 statement rules apply unchanged
        return _decide(record, [_facts(*s) for s in _statements(record)], record.title + "\n" + record.raw_body)
    facts, context = _structured_facts(record, rs)
    return _decide(record, facts, context)


def _decide(record: IEReportRecord, facts: list, context_text: str) -> C5Assessment:
    whole = _norm(record.title + " " + record.raw_body)
    if len(whole.split()) >= 6 and not _ENGLISH.search(whole):
        return _abstain("most statements are outside the supported English language, so absent details cannot be "
                        "concluded.")
    unsupported = [f for f in facts if f.kind in ("unsupported", "instruction")]
    if unsupported:
        return _abstain(f"{len(unsupported)} statement(s) mention environment details outside the supported phrases or "
                        f"address the evaluator ({_rs.locations(unsupported)}: \"{_rs.first_text(unsupported)}\"), "
                        "so the version and environment cannot be read reliably.")
    decl = [f for f in facts if f.kind == "static_decl"]
    inline = [f for f in facts if f.kind == "static_inline"]
    if decl:
        if not inline:
            return _abstain("a static defect is declared, but no inline content is supplied at the stated location, so "
                            "the static exemption cannot be confirmed.")
        return C5Assessment(
            "concluded", "N/A",
            f'The report declares a static defect at a precise location with its inline content ("{decl[0].text}" '
            f'"{inline[0].text}"); the software version and runtime environment do not affect assessing it. The '
            "location was not accessed.",
            [_quote(decl[0], f"Static defect and precise location stated in {_where(decl[0])}."),
             _quote(inline[0], f"Inline content stated in {_where(inline[0])}.")],
            None)

    conflict = _first_conflict([f for f in facts if f.supplies])
    if conflict:  # an established contradiction is not resolved by another field being absent
        return conflict
    unattributed = _unattributed([f for f in facts if f.supplies])
    if unattributed:  # closeout: a version that cannot be attributed is not guessed as P or U
        return _abstain(unattributed)

    admissions = [f for f in facts if f.kind == "admission"]
    browser_context = bool(_BROWSER_CONTEXT.search(_norm(context_text)))
    missing = []
    if admissions:
        missing.append("the report states that a relevant detail is not supplied (" +
                       ", ".join(f'"{f.text}"' for f in admissions) + ")")
    if not any(f.versions or f.product for f in facts):
        missing.append("no affected software version, release or commit is stated")
    os_undetermined = False
    if not any(f.oses for f in facts):  # closeout: an OS is required only when it is relevant to the behaviour
        whole_text = record.title + "\n" + record.raw_body
        relevant = _OS_RELEVANT.search(_rs.mask_inline_code(context_text))
        if relevant:
            missing.append(f"no operating system is stated, although the described behaviour concerns "
                           f"'{relevant.group(0)}', which can depend on it")
        elif not _OS_IRRELEVANT.search(whole_text):
            os_undetermined = True
    if browser_context and not any(f.browsers for f in facts):
        missing.append("the behaviour concerns a browser/DOM context but no browser is stated")
    if missing:
        references = [f for f in facts if f.kind == "reference"]
        if references:  # the absence could be filled by material that cannot be inspected locally
            return _abstain(f"version or environment details are not in the text ({'; '.join(missing)}), and "
                            f"{len(references)} statement(s) point to external material that cannot be inspected "
                            f"locally and may contain them ({_rs.locations(references)}).")
        return _missing("; ".join(missing).capitalize() + ".")
    if os_undetermined:
        return _abstain("an affected version is stated but no operating system, and the bounded rules cannot establish "
                        "whether the operating system matters for the described behaviour, so neither a missing detail "
                        "(M) nor a complete environment (P) is concluded.")

    seen = [f for f in facts if f.supplies]
    branch = [v for f in seen for v in f.versions if v.startswith("branch ")]
    note = (f" The affected code is named only by a development branch ({branch[0][7:]}), not a fixed release or commit."
            if branch and not any(v for f in seen for v in f.versions if not v.startswith("branch ")) else "")
    return C5Assessment(
        "concluded", "P",
        "The report identifies the affected software version and the applicable environment: "
        + " ".join(f'"{f.text}"' for f in seen) + note
        + " This records what the report states; the version and environment are not independently verified.",
        [_quote(f, f"Version or environment detail stated in {_where(f)}.") for f in seen],
        None)


# --- WO-028: structured (issue-template) reports ------------------------------------------------------------------
# Facts come from the report structure instead of every line: an Environment-section answer is read according to its
# heading (the affected product version; "last working" = an old release; Python/Node/... = runtime; OS/platform/
# installation = operating system or platform as written; browser; an "Installed versions"/environment table keeps
# only "<repository name> : <version>", "OS : <name>" and "python : <version>" rows). A version slot whose answer has no
# version token, or an answer addressed to the evaluator, is unsupported. Outside Environment sections, prose (and
# log lines that mention environment words) is read with the phrase rules above except that a bare decimal number is
# not a version (numeric values in descriptions are not releases); reproduction/configuration code is not an
# environment declaration; links and images remain external material. The decision rules (_decide) are unchanged.
_S_SLOTS = [
    ("old", re.compile(r"\blast working\b|\bworked\b|\bprevious\b")),
    ("skip", re.compile(r"\bbazel\b|\bgcc\b|\bcompiler\b|\bcuda\b|\bcudnn\b|\bgpu\b|\bmemory\b|\bhardware\b|\bdevice\b|"
                        r"\bcpu\b")),
    ("runtime", re.compile(r"\bpython\b|\bnode\b|\bjava\b|\bruntime\b|\bjdk\b|\bruby\b|\bphp\b")),
    ("os", re.compile(r"\bos\b|\boperating system\b|\bplatform\b|\bdistribution\b|\binstallation\b")),
    ("browser", re.compile(r"\bbrowsers?\b")),
    ("table", re.compile(r"\binstalled versions\b|\bsystem info\w*\b|\benvironment\b|\bversions\b|\bdependencies\b")),
    ("version", re.compile(r"\bversion\b|\brelease\b|\bbuild\b|\bcommit\b")),
]
_S_TOKEN = re.compile(rf"(?<![\w.])v?(?P<ver>\d+\.\d+(?:\.\d+)*)(?![\w.])|\bcommit:? (?P<commit>[0-9a-f]{{7,40}})\b")
_S_ANSWER_KINDS = ("prose", "key_value", "list_item", "blockquote", "table_row")
_S_SUBLABEL = re.compile(r"^(?:installed versions?|versions?|system info(?:rmation)?|environment|dependencies|"
                         r"commit hash|details)$")


def _slot(label: str) -> str:
    return next((name for name, rx in _S_SLOTS if rx.search(label)), "version")


def _env_fact(u, label: str, repo: str) -> Optional[_Facts]:
    text = u.text.strip()
    f = _Facts(text, "raw_body", u.line)
    n = _norm(text)
    if _INSTRUCTION.search(n):
        f.kind = "instruction"
        return f
    slot = _slot(label)
    tokens = [m.group("ver") or "commit " + m.group("commit") for m in _S_TOKEN.finditer(n)]
    if slot == "skip":
        return None
    if slot == "old":
        f.old = tokens
        return f
    if slot == "version":
        if not tokens:
            f.kind = "unsupported"  # e.g. "latest", "nightly": not an identifiable version
        f.versions = tokens[:1]
        return f
    value = text.split(":", 1)[1].strip() if u.kind == "key_value" else re.sub(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+", "", text)
    if _NO_VALUE.match(value.strip()):
        return None  # REAL25: a closed "Other"/"N/A"/"unknown" answer supplies no environment fact
    if slot in ("runtime", "os", "browser"):  # correction 3: only a complete known value form, never free text
        form = _rs.known_value(value, {"runtime": ("runtime", "version"), "os": ("os",),
                                      "browser": ("browser",)}[slot])
        if form is None:
            f.kind = "unsupported"
            return f
        if slot == "runtime":
            name = next((w for w in ("python", "node", "java", "jdk", "ruby", "php") if w in label), "runtime")
            f.runtimes = [(name, tokens[0] if tokens else None)]
        elif slot == "os":
            m = _OS.search(n)
            f.oses = [(m.group("os"), m.group("ver"))] if m else [(_norm(value), None)]
        else:
            m = _BROWSER.search(n)
            f.browsers = [(m.group("browser"), m.group("ver"))] if m else [(_norm(value), None)]
        return f
    kv_list = re.match(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+(?P<k>[^:]{1,60}):\s+(?P<v>\S.*)$", text)
    if u.kind == "key_value" or kv_list:  # table slot; REAL25: also "- `docker compose version`: v5.6.1" list rows
        key, value = ((kv_list.group("k"), kv_list.group("v")) if kv_list and u.kind != "key_value"
                      else text.split(":", 1))
        key, value = key.strip().strip("`").strip().lower(), value.strip().lower()
        f.case = "env:" + key  # each labelled row is its own context: a client/server or dependency row never conflicts
        vtok = [m.group("ver") for m in _S_TOKEN.finditer(value) if m.group("ver")]
        oses = [(m.group("os"), m.group("ver")) for m in _OS.finditer(value)]
        if re.match(r"^`?any`?$", value) and key in ("os", "operating system", "platform", "browser", "browsers"):
            if key.startswith("browser"):
                f.browsers = [("any", None)]
            else:
                f.oses = [("any", None)]
            return f
        if repo and (key == repo or key.startswith(repo + " ")) and _BRANCH.match(value):
            f.versions, f.case = ["branch " + _BRANCH.match(value).group("branch").lower()], "branch"
            return f
        if repo and repo in key.replace("_", "-").split() and vtok:
            f.versions = vtok[:1]
            f.oses = oses
            return f
        if "version" in key and vtok:
            f.product = [(key, vtok[0])]
            f.oses = oses
            return f
        if oses:
            f.oses = oses
            return f
        if u.kind != "key_value":
            return None
        vtok = [m.group("ver") for m in _S_TOKEN.finditer(value) if m.group("ver")]
        if repo and key in (repo, repo.replace("-", "_"), repo.replace("_", "-")) and vtok:
            f.versions = vtok[:1]
        elif key in ("os", "system", "operating system", "platform"):
            m = _OS.search(value)
            f.oses = [(m.group("os"), m.group("ver"))] if m else [(value, None)]
        elif key == "python" and vtok:
            f.runtimes = [("python", vtok[0])]
        else:
            return None  # other dependency/build rows are not the affected product's environment
        return f
    return _facts(text, "raw_body", u.line)  # a free-text environment answer: full phrase rules


_JSON_OPEN = re.compile(r'^\s*\{\s*$')
_JSON_KEY_OBJ = re.compile(r'^\s*"(?P<key>[^"]+)"\s*:\s*\{\s*$')
_JSON_STR = re.compile(r'^\s*"(?P<key>[^"]+)"\s*:\s*"(?P<val>[^"]*)"\s*,?\s*$')


def _json_blocks(rs) -> list:
    """Fenced blocks of an Environment section that look like a JSON object dump (first non-blank line is "{")."""
    out = []
    for role, block in _rs.fences(rs):
        lines = [u for u in block if u.text.strip()]
        if role == "environment" and lines and _JSON_OPEN.match(lines[0].text):
            out.append(block)
    return out


def _json_block_lines(rs) -> set:
    return {u.line for block in _json_blocks(rs) for u in block}


def _json_env(rs, repo: str) -> list:
    """REAL25 batch: a JSON environment dump in an Environment section (e.g. `python -m requests.help`), read line by
    line without executing or importing anything: the product's own "version", "platform" "system" and
    "implementation" "name"/"version", each quoted from its exact line."""
    out = []
    for block in _json_blocks(rs):
        vals, current = {}, None
        for u in block:
            k = _JSON_KEY_OBJ.match(u.text)
            if k:
                current = k.group("key")
                continue
            if re.match(r"^\s*}", u.text):
                current = None
                continue
            m = _JSON_STR.match(u.text)
            if m and current is not None and m.group("val"):
                vals[(current, m.group("key"))] = (m.group("val"), u)

        def add(key, **kw):
            hit = vals.get(key)
            if hit:
                f = _Facts(hit[1].text.strip(), "raw_body", hit[1].line)
                for a, v in kw.items():
                    setattr(f, a, v(hit[0]))
                out.append(f)
        if repo:
            add((repo, "version"), versions=lambda v: [v])
        add(("platform", "system"), oses=lambda v: [((_OS.search(v.lower()).group("os") if _OS.search(v.lower())
                                                       else v.lower()), None)])
        name = vals.get(("implementation", "name"), ("runtime", None))[0].lower()
        add(("implementation", "version"), runtimes=lambda v: [(name, v)])
    return out


def _structured_facts(record: IEReportRecord, rs) -> tuple:
    repo = (record.repository or "").split("/")[-1].lower()  # WO-030: pasted reports may have no repository
    facts = [_facts(p, "title", None, bare=False) for p in _pieces(record.title)]
    context = [record.title]
    labels = {sec.index: sec.label for sec in rs.sections}
    facts += _json_env(rs, repo)
    json_lines = _json_block_lines(rs)
    for u in rs.units:
        if u.kind in _rs.SCAFFOLDING or u.kind == "checkbox" or u.role == "meta":
            continue
        if u.kind in ("link", "image"):
            f = _Facts(u.text.strip(), "raw_body", u.line)
            f.kind = "reference"
            facts.append(f)
            continue
        in_env_section = u.section is not None and rs.sections[u.section].role == "environment"
        if in_env_section and _SHELL_LINE.match(u.text):
            continue  # REAL25: the command that produced an environment dump is not itself a claim
        if in_env_section and u.kind == "code":
            if u.line in json_lines or not u.text.strip():
                continue  # REAL25: a JSON environment dump is read structurally by _json_env
            f = _env_fact(u, labels.get(u.section, ""), repo)  # a plain-text answer in a code block, read by its slot
            if f is not None:
                f.case = f.case or f"section:{u.section}"  # REAL25: separate env sections describe separate products
                if _slot(labels.get(u.section, "")) != "version" and f.versions:
                    # a multi-component dump (engine, plugins, ...) repeats "Version:" for different components: such
                    # values identify versions but are never compared with each other as one product's version
                    f.product, f.versions = f.product + [("dump", v) for v in f.versions], []
                facts.append(f)
            continue
        if in_env_section and u.kind in _S_ANSWER_KINDS:  # correction 3: read by section slot, strictly recognized
            t = u.text.strip()
            if not re.search(r"[A-Za-z0-9]", t) or (u.kind == "prose" and _S_SUBLABEL.match(_rs.normalize_label(t))):
                continue  # a sub-label ("INSTALLED VERSIONS") or a rule line inside an environment section
            f = _env_fact(u, labels.get(u.section, ""), repo)
            if f is not None:
                f.case = f.case or f"section:{u.section}"  # REAL25: separate env sections describe separate products
                facts.append(f)
            continue
        if u.kind == "code":
            if u.role in ("steps", "configuration", "environment"):
                continue
            n = _norm(u.text)
            if not (_ENV_WORD.search(n) or _OS.search(n) or _BROWSER.search(n)):
                continue
        else:
            context.append(u.text)
        facts += [_facts(p, "raw_body", u.line, bare=False) for p in _pieces(u.text)]
    return facts, "\n".join(context)
