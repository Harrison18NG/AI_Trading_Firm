"""Optional: Claude reads the research documents and proposes the playbook (`python main.py playbook --ai`).

Claude is better than phrase matching at prose ("the stock has been stronger than the index" = beats the S&P 500).
It may only use the signals in agents/playbook.SIGNALS, so every pattern stays checkable on market data, and code
validates everything it returns: unknown signals are dropped, every quote must be a sentence copied word for word
from that document (checked against the text), and a threshold outside the signal's allowed range falls back to the
default. The cost is estimated before the call (estimate()) and the call is refused above a cap. Mock mode returns
the free code extraction instead.
"""
import json
import re

import config
from agents import playbook as pbk

MAX_DOC_CHARS = 60_000          # total research text sent (about 15k tokens); longer sets are cut and say so
OUT_TOKENS = 2_500

SYSTEM = """You read an investor's research notes and find the patterns they share. You may ONLY use the signals in
the catalogue below (each can be tested on market data). For every signal that a document describes, give the
document's file name and ONE sentence copied word for word from that document as the quote (do not paraphrase,
do not join sentences). If the document states a number for the signal (e.g. "at least 12%"), give it as
"threshold" (for RSI: [low, high]). List ideas in the documents that none of the signals can test as
"not_checkable" (short phrases, with the file name).

Signals (id: meaning):
{catalogue}

Reply with ONLY a JSON object:
{{"signals": [{{"id": "<signal id>", "docs": [{{"doc": "<file name>", "quote": "<exact sentence>",
                                       "threshold": <number or [lo, hi] or null>}}]}}],
  "not_checkable": [{{"doc": "<file name>", "idea": "<short phrase>"}}]}}"""


def catalogue_text():
    return "\n".join(f"- {s.id}: {s.label} ({pbk.rule_text(s, s.threshold)})" for s in pbk.SIGNALS)


def documents_text(docs, limit=MAX_DOC_CHARS):
    parts, used, cut = [], 0, False
    for d in docs:
        room = limit - used
        if room <= 0:
            cut = True
            break
        body = d.text if len(d.text) <= room else d.text[:room]
        cut = cut or len(body) < len(d.text)
        parts.append(f"=== FILE: {d.name} ===\n{body}")
        used += len(body)
    return "\n\n".join(parts), cut


def estimate(docs, model=None):
    """Estimated US$ for one refinement call (about 4 characters per token), plus what will be sent."""
    model = model or config.agent_model("research")
    text, cut = documents_text(docs)
    tin = (len(SYSTEM) + len(catalogue_text()) + len(text)) // 4
    return {"model": model, "input_tokens": tin, "output_tokens": OUT_TOKENS, "truncated": cut,
            "cost": round(config.estimate_cost(model, tin, OUT_TOKENS), 4)}


def parse(text):
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        raise ValueError("The AI did not return JSON.")
    return json.loads(m.group(0))


def validate(raw, docs, min_docs=pbk.MIN_DOCS):
    """Turn the AI's answer into a playbook in the same shape as extract_playbook(), keeping only what code can
    confirm. Returns (playbook, report) where report counts what was dropped and why."""
    by_name = {d.name: d for d in docs}
    norm = {d.name: pbk.normalize(d.text) for d in docs}
    report = {"unknown_signal": 0, "unknown_doc": 0, "quote_not_found": 0, "quote_off_topic": 0, "threshold_reset": 0}
    patterns, single = [], []
    for item in raw.get("signals") or []:
        sig = pbk.BY_ID.get(str(item.get("id")))
        if not sig:
            report["unknown_signal"] += 1
            continue
        sources, stated, seen = [], [], set()
        for ref in item.get("docs") or []:
            d = by_name.get(str(ref.get("doc")))
            if not d:
                report["unknown_doc"] += 1
                continue
            quote = pbk.normalize(ref.get("quote") or "")
            if not quote or quote not in norm[d.name]:
                report["quote_not_found"] += 1
                continue
            if len(quote) < 20 or not pbk.mentions(sig, quote):   # a real sentence, but not about this signal
                report["quote_off_topic"] += 1
                continue
            if d.name in seen:
                continue
            seen.add(d.name)
            sources.append({"doc": d.name, "title": d.title, "quote": quote})
            t = ref.get("threshold")
            if t is not None:
                ok = _threshold_ok(sig, t)
                if ok is None:
                    report["threshold_reset"] += 1
                else:
                    stated.append(ok)
        if not sources:
            continue
        threshold = sig.threshold
        if stated:
            threshold = sorted(stated)[len(stated) // 2]
        p = pbk.Pattern(sig.id, sig.label, sig.category, sig.op, threshold, pbk.rule_text(sig, threshold),
                        len(sources), sources)
        (patterns if len(sources) >= min_docs else single).append(p)
    patterns.sort(key=lambda p: (-p.weight, p.id))
    not_checkable = [{"doc": str(n.get("doc")), "title": by_name[str(n.get("doc"))].title, "idea": str(n.get("idea"))[:160]}
                     for n in raw.get("not_checkable") or [] if str(n.get("doc")) in by_name and n.get("idea")
                     and pbk.normalize(n["idea"]).lower() in norm[str(n.get("doc"))].lower()]   # only what the doc says
    pb = {"min_docs": min_docs, "docs": [{"doc": d.name, "title": d.title, "sample": d.sample} for d in docs],
          "patterns": [p.__dict__ for p in patterns], "single_doc": [p.__dict__ for p in single],
          "not_checkable": not_checkable, "method": "ai"}
    return pb, report


def _threshold_ok(sig, t):
    """A stated threshold if it is inside the signal's allowed range, else None (the default is kept)."""
    try:
        if sig.op == "between":
            lo, hi = float(t[0]), float(t[1])
            return (lo, hi) if sig.id == "rsi_reset" and 10 <= lo < hi <= 90 else None
        v = float(t)
    except (TypeError, ValueError, IndexError):
        return None
    if sig.id == "near_52w_high":
        v = -abs(v)
    if sig.doc_range and sig.doc_range[0] <= v <= sig.doc_range[1]:
        return v
    return None


def refine(docs, mock=False, call=None):
    """Ask the AI for the playbook and validate it. Mock: the free code extraction (no call).
    call(model, system, user, max_tokens) -> (text, usage) is injectable for tests."""
    if mock:
        pb = pbk.extract_playbook(docs)
        return {**pb, "method": "code (mock)"}, {"mock": True}, {}
    model = config.agent_model("research")
    text, cut = documents_text(docs)
    if call is None:
        call = _call
    reply, usage = call(model, SYSTEM.format(catalogue=catalogue_text()), text, OUT_TOKENS)
    pb, report = validate(parse(reply), docs)
    report["truncated"] = cut
    return pb, report, usage


def _call(model, system, user, max_tokens):
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    # plain_call_options: hidden thinking must not spend the whole budget before the JSON is written
    resp = client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                  messages=[{"role": "user", "content": user}], **config.plain_call_options(model))
    text = "".join(b.text for b in resp.content if b.type == "text")
    if not text.strip() or resp.stop_reason == "max_tokens":
        raise ValueError(f"The AI reply was {'empty' if not text.strip() else 'cut off'} (stop: {resp.stop_reason}); "
                         "nothing was saved. The cost is logged in AI spend.")
    return text, {"model": model, "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
