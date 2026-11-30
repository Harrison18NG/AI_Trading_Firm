"""Playbook: the common, checkable patterns in the owner's research documents.

  research_docs/*.md|.txt|.pdf   (the owner's files; the SAMPLE notes in research_docs/samples/ when there are none)
        |  extract_playbook(): code, free, deterministic
        v
  research_docs/playbook.json    patterns (rule + threshold + source documents + verbatim quotes), single-document
  research_docs/playbook.md      ideas, and ideas that can't be checked on market data

A pattern is learned only when at least `min_docs` different documents describe the same signal from SIGNALS (the
catalogue of things the firm's data can actually test). Every quote is a sentence copied word for word from its
document. Ideas no signal covers are listed as "not checkable", never guessed. Nothing here calls the AI.
"""
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import config

DOCS_DIR = config.BASE_DIR / "research_docs"
SAMPLES_DIR = DOCS_DIR / "samples"
PLAYBOOK_JSON = DOCS_DIR / "playbook.json"
PLAYBOOK_MD = DOCS_DIR / "playbook.md"
MIN_DOCS = 2
DOC_TYPES = (".md", ".txt", ".pdf")
SKIP_FILES = {"README.md", "playbook.md"}


@dataclass(frozen=True)
class Signal:
    id: str
    label: str              # short, plain: "Above the 200-day average"
    category: str           # trend | momentum | timing | earnings | growth | quality | value | sentiment | risk
    phrases: tuple          # regexes (lower case) that mean a document describes this signal
    op: str                 # gt | ge | lt | le | between | true
    threshold: object       # default threshold (number, or (lo, hi) for between)
    unit: str = ""          # shown after numbers: "%", "" ...
    doc_range: tuple = ()   # a number a document states is used as the threshold if it falls in this range
    rule_text: str = ""     # "{t}" is replaced by the threshold
    direction: str = ""     # "up" | "down" | "range": the way a document must lean to support it ("" = the phrase says it)


SIGNALS = (
    Signal("above_200d", "Above the 200-day average", "trend",
           (r"200-day (moving )?average", r"long-term uptrend"), "gt", 0.0, "%",
           rule_text="price above its 200-day moving average", direction="up"),
    Signal("outperform_spy_3m", "Beating the S&P 500 (3 months)", "momentum",
           (r"outperform(ing|s)? the s&p 500", r"stronger than the market", r"relative strength against the market"),
           "gt", 0.0, " pts", rule_text="3-month return above the S&P 500's"),
    Signal("momentum_6m", "Positive 6-month momentum", "momentum",
           (r"six-month return", r"6-month return", r"six-month momentum"), "gt", 0.0, "%",
           rule_text="6-month return above {t}%", direction="up"),
    Signal("near_52w_high", "Near its 52-week high", "momentum",
           (r"52-week high",), "ge", -10.0, "%", (-25.0, -2.0), rule_text="within {neg}% of the 52-week high"),
    Signal("pullback_50d", "Pulled back to the 50-day average", "timing",
           (r"(pulls|pulled|drifts) back (to|toward)s? the 50-day", r"pullback (to|toward)s? the 50-day"),
           "between", (-6.0, 1.0), "%", rule_text="between {lo}% and +{hi}% from the 50-day average"),
    Signal("rsi_reset", "RSI cooled off", "timing",
           (r"\brsi\b",), "between", (35.0, 55.0), "", rule_text="RSI between {lo} and {hi}", direction="range"),
    Signal("macd_cross", "Fresh MACD crossover", "timing",
           (r"\bmacd\b",), "true", True, rule_text="MACD crossed up in the last 10 days"),
    Signal("earnings_beats", "Beats earnings estimates", "earnings",
           (r"beat rate", r"beat(s|ing)? estimates", r"beating estimates"), "ge", 75.0, "%", (50.0, 100.0),
           rule_text="beat rate of at least {t}%"),
    Signal("revisions_up", "Analysts raising estimates", "earnings",
           (r"estimate revisions", r"raising their numbers", r"analysts raising"), "true", True,
           rule_text="more upward than downward estimate revisions in 30 days", direction="up"),
    Signal("revenue_growth", "Revenue growing fast", "growth",
           (r"revenue growth",), "ge", 10.0, "%", (3.0, 50.0), rule_text="revenue growth of at least {t}%", direction="up"),
    Signal("high_roe", "High return on equity", "quality",
           (r"return on equity",), "ge", 15.0, "%", (5.0, 40.0), rule_text="return on equity of at least {t}%", direction="up"),
    Signal("margins_vs_peers", "Margins above peers", "quality",
           (r"operating margin above (its )?(the )?peer",), "true", True,
           rule_text="operating margin at or above the peer median"),
    Signal("pe_below_peers", "Cheaper than peers (forward P/E)", "value",
           (r"forward p/e below",), "true", True, rule_text="forward P/E below the peer median"),
    Signal("low_debt", "Low debt", "quality",
           (r"debt-to-equity",), "le", 100.0, "%", (25.0, 200.0), rule_text="debt-to-equity of at most {t}%", direction="down"),
    Signal("insider_buying", "Insiders buying", "sentiment",
           (r"insiders? buying", r"insider buying"), "true", True,
           rule_text="insiders net buyers over 6 months"),
    Signal("analyst_buy", "Analysts rate it a buy", "sentiment",
           (r"consensus buy",), "true", True, rule_text="analyst consensus Buy or Strong buy"),
    Signal("moderate_vol", "Moderate volatility", "risk",
           (r"volatility is moderate", r"volatility.{0,40}below about"), "le", 35.0, "%", (15.0, 80.0),
           rule_text="1-year volatility of at most {t}%", direction="down"),
)
BY_ID = {s.id: s for s in SIGNALS}


def rule_text(signal, threshold):
    t = threshold
    if signal.op == "between":
        lo, hi = t
        return signal.rule_text.format(lo=_n(lo), hi=_n(hi))
    return signal.rule_text.format(t=_n(t) if isinstance(t, (int, float)) else t,
                                   neg=_n(-t) if isinstance(t, (int, float)) else t)


def _n(x):
    return f"{x:g}" if isinstance(x, (int, float)) else str(x)


# --------------------------------------------------------------------------
# Documents
# --------------------------------------------------------------------------
@dataclass
class Doc:
    name: str        # file name
    title: str       # first heading, or the file name
    text: str
    sample: bool = False


def _read(path):
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return None   # reported as skipped by load_docs
        return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="replace")


def fingerprint(docs):
    """Changes whenever a document is added, removed or edited: the playbook is re-learned then."""
    import hashlib

    h = hashlib.sha256()
    for d in sorted(docs, key=lambda d: d.name):
        h.update(d.name.encode() + b"\0" + d.text.encode("utf-8", "replace") + b"\0")
    return h.hexdigest()[:16]


def load_docs(folder=None, samples=None):
    """The owner's documents in `folder` (not sub-folders); the SAMPLE notes when there are none.
    Returns (docs, skipped) where skipped lists files that could not be read and why."""
    folder, samples = Path(folder or DOCS_DIR), Path(samples or SAMPLES_DIR)
    own = sorted(p for p in folder.glob("*") if p.is_file() and p.suffix.lower() in DOC_TYPES
                 and p.name not in SKIP_FILES) if folder.exists() else []
    use_samples = not own
    paths = sorted(p for p in samples.glob("*") if p.suffix.lower() in DOC_TYPES) if use_samples and samples.exists() else own
    docs, skipped, seen = [], [], {}
    for p in paths:
        text = _read(p)
        if text is None:
            skipped.append({"file": p.name, "why": "PDF needs `pip install pypdf`"})
            continue
        if not text.strip():
            skipped.append({"file": p.name, "why": "no text found"})
            continue
        key = normalize(text).lower()
        if key in seen:   # a copy ("notes (1).md", a .txt export) is not a second document
            skipped.append({"file": p.name, "why": f"same text as {seen[key]}, counted once"})
            continue
        seen[key] = p.name
        m = re.search(r"^#\s+(.+)$", text, flags=re.M)
        docs.append(Doc(p.name, (m.group(1).strip() if m else p.stem.replace("-", " ").title()), text, use_samples))
    return docs, skipped


# --------------------------------------------------------------------------
# Extraction (pure)
# --------------------------------------------------------------------------
def normalize(text):
    """Whitespace collapsed to single spaces: quotes are verbatim against this (line wrapping is not content)."""
    return " ".join(str(text).split())


def sentences(text):
    """Whole sentences and list items. Wrapped lines of one paragraph are joined first, so a quote is never cut at a
    line break; each sentence is a verbatim substring of normalize(text)."""
    out, para = [], []

    def flush():
        if para:
            joined = " ".join(para)
            out.extend(p.strip() for p in re.split(r"(?<=[.!?])\s+", joined) if p.strip())
            para.clear()

    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith(">"):
            flush()
            continue
        m = LIST_RE.match(s)
        if m:
            flush()
            out.append(s[m.end():].strip())
            continue
        para.append(s)
    flush()
    return out


LIST_RE = re.compile(r"(?:[-*]|\d{1,2}[.)])\s+")
# words that turn a mention into a rejection: "the 200-day average is useless", "revenue growth below 5% is a red flag"
NEGATION = re.compile(r"\b(not|never|no|avoid|avoids|ignore|ignores|useless|irrelevant|overrated|don't|do not|"
                      r"doesn't|does not|isn't|is not|red flag|warning sign|beware)\b")


def _bullets(text):
    out = []
    for line in text.splitlines():
        m = LIST_RE.match(line.strip())
        if m:
            out.append(line.strip()[m.end():].strip())
    return out


def _is_bullet(text, sentence):
    return sentence in _bullets(text)


def clauses(sentence):
    """A sentence split where one idea ends and another starts (; : and ", and" ", while" ", so" ", but")."""
    return [c.strip() for c in re.split(r";|:|, and |, while |, so |, but ", sentence) if c.strip()]


def _hit(signal, clause):
    low = clause.lower()
    for ph in signal.phrases:
        m = re.search(ph, low)
        if m:
            return m
    return None


UP = re.compile(r"\b(above|over|at least|more than|higher than|greater than|exceed(s|ing)?|rising|positive|upward|up|"
                r"raising|strong|stronger|high|higher|beat(s|ing)?)\b")
DOWN = re.compile(r"\b(below|under|beneath|at most|less than|lower than|falling|negative|downward|down|cut|cutting|weak|"
                  r"weaker|low|lower|beaten-down|oversold|overbought)\b")
# a judgement that the opposite side is bad ("trading below the 200-day average are weak") agrees with the rule
BAD = re.compile(r"\b(weak|weaker|bad|poor|risky|dangerous|broken|ugly|red flag|warning sign|avoid|sell|trap)\b")
_STOP = re.compile(r"\b(and|or|with|while|but)\b|,")


def _lean(signal, clause, hit):
    """Which way the words next to the signal lean: "up", "down" or None (nothing said). The nearest direction word
    before the phrase wins, else the first one after it, never across "and"/"or"/a comma (another idea's words)."""
    low = clause.lower()
    before = low[:hit.start()]
    cut = [m.end() for m in _STOP.finditer(before)]
    before = before[cut[-1] if cut else 0:][-30:]
    after = low[hit.end():hit.end() + 30]
    stop = _STOP.search(after)
    after = after[:stop.start()] if stop else after
    if signal.direction == "range":   # RSI: an extreme ("oversold", "above 70") is not a cooled-off reading
        for part in (before, after):
            if re.search(r"oversold|overbought", part):
                return "extreme"
            for m in re.finditer(r"\b(above|over|below|under)\s+(\d+(?:\.\d+)?)", part):
                if float(m.group(2)) <= 30 or float(m.group(2)) >= 70:
                    return "extreme"
        return None
    words = [(m.start(), "up") for m in UP.finditer(before)] + [(m.start(), "down") for m in DOWN.finditer(before)]
    if words:
        return max(words)[1]
    words = [(m.start(), "up") for m in UP.finditer(after)] + [(m.start(), "down") for m in DOWN.finditer(after)]
    return min(words)[1] if words else None


def _negated(clause, hit):
    """A rejection word next to the signal ("ignore the 200-day average", "revenue growth below 5% is a red flag"),
    not anywhere in a long sentence: "..., not just the price" does not reject the revisions it follows."""
    low = re.sub(r"\bnot (just|only)\b", "", clause.lower())
    if low != clause.lower():
        hit = re.search(re.escape(hit.group(0)), low) or hit
    before = low[:hit.start()]
    cut = [m.end() for m in re.finditer(r",|\bwith\b|\bwhile\b|\bbut\b", before)]
    before = before[cut[-1] if cut else 0:]
    after = low[hit.end():]
    stop = re.search(r",|\bwith\b|\bwhile\b|\bbut\b", after)
    after = after[:stop.start()] if stop else after
    return bool(NEGATION.search(before) or NEGATION.search(after[:60]))


def stance(signal, clause):
    """How one clause treats the signal: None (not about it), "negated", "against" (leans the other way: "below the
    200-day average" for an above-the-average rule), "for", or "for+" (for, and says so with a direction word)."""
    hit = _hit(signal, clause)
    if not hit:
        return None
    if signal.direction in ("up", "down"):
        lean = _lean(signal, clause, hit)
        if lean and lean != signal.direction and BAD.search(clause.lower()):
            return "for-inverse"   # support, but its number is about the other side: never used as a threshold
    if _negated(clause, hit):
        return "negated"
    if signal.direction == "range":
        return "against" if _lean(signal, clause, hit) == "extreme" else "for"
    if not signal.direction:
        return "for+" if (UP.search(hit.group(0)) or DOWN.search(hit.group(0))) else "for"
    lean = _lean(signal, clause, hit)
    if lean is None:
        return "for+" if UP.search(hit.group(0)) else "for"
    return "for+" if lean == signal.direction else "against"


def mentions(signal, sentence):
    """True if some clause of the sentence describes the signal the way the rule means it (not negated, not leaning
    the other way)."""
    return any(stance(signal, c) in ("for", "for+", "for-inverse") for c in clauses(sentence))


def against(signal, sentence):
    """True if the sentence talks about the signal only to lean the other way."""
    st = [stance(signal, c) for c in clauses(sentence)]
    return "against" in st and not ({"for", "for+", "for-inverse"} & set(st))


def touches(signal, sentence):
    return any(_hit(signal, c) for c in clauses(sentence))


def stated_threshold(signal, sentence):
    """A number the document states for this signal, if it is inside the signal's allowed range; else None."""
    if signal.op == "between":
        m = re.search(r"between\s+(-?\d+(?:\.\d+)?)\s*%?\s+and\s+(-?\d+(?:\.\d+)?)", sentence.lower())
        if m and mentions(signal, sentence):
            lo, hi = float(m.group(1)), float(m.group(2))
            if signal.id == "rsi_reset" and 10 <= lo < hi <= 90:
                return (lo, hi)
        return None
    if not signal.doc_range:
        return None
    lo, hi = signal.doc_range
    for c in clauses(sentence):          # only the clause that is about this signal, not a neighbour's number
        hit = _hit(signal, c)
        if not hit or stance(signal, c) not in ("for", "for+"):
            continue
        nums = [(m.start(), float(m.group(1))) for m in re.finditer(r"(-?\d+(?:\.\d+)?)\s*%", c)]
        after = [v for pos, v in nums if pos >= hit.end()]
        before = [v for pos, v in nums if pos < hit.start()]
        for v in after[:1] + before[-1:]:  # the first number after the phrase, else the last one before it
            if signal.id == "near_52w_high":
                v = -abs(v)
            if lo <= v <= hi:
                return v
    return None


@dataclass
class Pattern:
    id: str
    label: str
    category: str
    op: str
    threshold: object
    rule: str
    weight: int                       # number of documents that describe it
    sources: list = field(default_factory=list)   # [{"doc", "title", "quote", "stated"}]
    enabled: bool = True


def extract_playbook(docs, min_docs=MIN_DOCS):
    """{"patterns": [...] (>= min_docs documents), "single_doc": [...] (fewer), "not_checkable": [...], "docs": [...]}.
    Pure: the same documents always give the same playbook."""
    patterns, single, conflicting = [], [], []
    for sig in SIGNALS:
        sources, stated = [], []
        for d in docs:
            sents = sentences(d.text)
            hits = [s for s in sents if mentions(sig, s)]
            if not hits:   # a document that only leans the other way is shown as a conflict, never as support
                conflicting += [{"signal": sig.id, "label": sig.label, "doc": d.name, "title": d.title, "quote": s}
                                for s in sents if against(sig, s)][:1]
                continue
            # the quote: a prose sentence (with a number first) that says which way it leans and is about this
            # signal alone; a checklist line only when the document has nothing else (it repeats the rule)
            with_num = [s for s in hits if stated_threshold(sig, s) is not None]

            def rank(i_s, d=d, with_num=with_num, sig=sig):
                i, s = i_s
                plus = any(stance(sig, c) == "for+" for c in clauses(s))
                others = sum(1 for o in SIGNALS if o.id != sig.id and touches(o, s))
                return (_is_bullet(d.text, s), s not in with_num, not plus, others, i)

            quote = min(enumerate(hits), key=rank)[1]
            said = stated_threshold(sig, with_num[0]) if with_num else None
            sources.append({"doc": d.name, "title": d.title, "quote": quote, "stated": said})
            if said is not None:
                stated.append(said)
        if not sources:
            continue
        threshold = sig.threshold
        if stated:   # the documents' own numbers win: the median of what they state
            if sig.op == "between":
                threshold = tuple(sorted(stated)[len(stated) // 2])
            else:
                vals = sorted(stated)
                threshold = vals[len(vals) // 2]
        rule = rule_text(sig, threshold)
        if len(set(map(str, stated))) > 1 and sig.op != "between":   # say what each document asked for
            lo_s, hi_s = min(stated), max(stated)
            rule += f" (your documents say {_n(lo_s)}{sig.unit.strip()} to {_n(hi_s)}{sig.unit.strip()}; the middle is used)"
        p = Pattern(sig.id, sig.label, sig.category, sig.op, threshold, rule, len(sources), sources)
        (patterns if len(sources) >= min_docs else single).append(p)
    patterns.sort(key=lambda p: (-p.weight, p.id))
    not_checkable = []
    for d in docs:
        for b in _bullets(d.text):
            if not any(touches(s, b) for s in SIGNALS) and not _is_guard(b):
                not_checkable.append({"doc": d.name, "title": d.title, "idea": b})
    return {"min_docs": min_docs, "docs": [{"doc": d.name, "title": d.title, "sample": d.sample} for d in docs],
            "patterns": [p.__dict__ for p in patterns], "single_doc": [p.__dict__ for p in single],
            "not_checkable": not_checkable, "conflicting": conflicting}


GUARD_PHRASES = (r"before earnings", r"no earnings", r"week before earnings")


def _is_guard(text):
    """Rules the firm always applies anyway (no new buys just before earnings): not reported as 'not checkable'."""
    return any(re.search(p, text.lower()) for p in GUARD_PHRASES)


# --------------------------------------------------------------------------
# Persistence (the playbook the owner can read, edit and switch patterns on/off in)
# --------------------------------------------------------------------------
def save(playbook, json_path=None, md_path=None, learned_at=None):
    json_path, md_path = json_path or PLAYBOOK_JSON, md_path or PLAYBOOK_MD
    playbook = {**playbook, "learned_at": learned_at}
    Path(json_path).parent.mkdir(parents=True, exist_ok=True)
    _write(json_path, json.dumps(playbook, indent=1, ensure_ascii=False, default=list))
    _write(md_path, to_markdown(playbook))
    return playbook


def _write(path, text):
    """Write to a temporary file, then swap it in: a crash mid-write never leaves a half-written playbook."""
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


LOAD_ERROR = None   # why the last load() could not read playbook.json (shown by services.learn_playbook)


def load(json_path=None):
    """The saved playbook, or None. A file that can't be read (a bad hand edit) is moved aside to
    playbook.json.broken, so the playbook is simply learned again instead of every command crashing."""
    global LOAD_ERROR
    p = Path(json_path or PLAYBOOK_JSON)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        for pat in data["patterns"]:
            if not (pat["id"] and pat["label"] and isinstance(pat["sources"], list)):
                raise ValueError("a pattern is missing its id, label or sources")
            if pat["op"] == "between" and isinstance(pat["threshold"], list):   # JSON turns (lo, hi) into a list
                pat["threshold"] = tuple(pat["threshold"])
        return data
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
        LOAD_ERROR = (f"{p.name} could not be read ({type(e).__name__}: {str(e)[:80]}); it was moved to "
                      f"{p.name}.broken and the playbook was learned again. Switch patterns off again if you had.")
        try:
            os.replace(p, Path(str(p) + ".broken"))
        except OSError:
            pass
        return None


def set_enabled(playbook, pattern_id, enabled):
    """Switch one pattern on/off (the owner's edit). Returns the updated playbook (not saved)."""
    out = json.loads(json.dumps(playbook, default=list))
    for p in out["patterns"]:
        if p["id"] == pattern_id:
            p["enabled"] = bool(enabled)
            if p["op"] == "between":
                p["threshold"] = tuple(p["threshold"])
            return out
    raise KeyError(pattern_id)


def active(playbook):
    return [p for p in (playbook or {}).get("patterns", []) if p.get("enabled", True)]


def to_markdown(pb):
    lines = ["# Playbook", "",
             f"Learned from {len(pb['docs'])} document(s){' (SAMPLE notes)' if any(d['sample'] for d in pb['docs']) else ''}"
             f" on {str(pb.get('learned_at') or '')[:16].replace('T', ' ')}. A pattern needs at least {pb['min_docs']} documents.",
             "", "## Patterns (checked every day)", ""]
    for p in pb["patterns"]:
        lines.append(f"- **{p['label']}** ({p['rule']}) · {p['weight']} documents{'' if p.get('enabled', True) else ' · OFF'}")
        for s in p["sources"]:
            lines.append(f"  - *{s['title']}*: \"{s['quote']}\"")
    lines += ["", "## Mentioned by only one document (not used)", ""]
    lines += [f"- {p['label']}: *{p['sources'][0]['title']}*" for p in pb["single_doc"]] or ["- none"]
    if pb.get("conflicting"):
        lines += ["", "## Documents that lean the other way (not counted as support)", ""]
        lines += [f"- {c['label']}: *{c['title']}*: \"{c['quote']}\"" for c in pb["conflicting"]]
    lines += ["", "## Ideas the agent can't check on market data", ""]
    lines += [f"- \"{n['idea']}\" (*{n['title']}*)" for n in pb["not_checkable"]] or ["- none"]
    return "\n".join(lines) + "\n"
