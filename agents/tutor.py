"""AI tutor: answers beginner questions from the app's own lessons and glossary.

Retrieval is a small pure-Python TF-IDF over lesson sections and glossary entries (no paid vector
database, no extra packages). The top passages, plus the page the user came from, go to Claude Haiku
with education-only guardrails. Answers cite the lesson and say when something isn't covered.
"""
import math
import re
from collections import Counter

import config
import learn

MAX_TOKENS = 800          # cap on each answer (~200 words asked for; headroom so it isn't cut off)
HISTORY_TURNS = 6         # last N messages kept for context
TOP_K = 5

STOP = set("""a an the and or but if then so of to in on at for from by with about as is are was were be been being
it its this that these those i you he she we they me my your our their what which who whom how why when where do does
did can could should would will shall may might must have has had not no yes than too very just also into over under
more most less least such any some each other there here up down out off all both only own same s t don isn aren
difference between mean means meaning explain explained tell know keep lot lots much many thing things really get gets
please question someone something work works happen happens""".split())

# phrases a beginner might type, mapped to the words the lessons use
SYNONYMS = {
    "p/e": "pe", "p/e ratio": "pe", "price to earnings": "pe", "price-to-earnings": "pe", "price earnings": "pe",
    "s&p": "sp500", "s&p 500": "sp500", "s and p": "sp500", "exchange traded fund": "etf",
    "earnings per share": "eps", "relative strength index": "rsi", "stop loss": "stoploss", "stop-loss": "stoploss",
    "fear gauge": "vix", "fear index": "vix", "10-year": "tenyear", "10 year": "tenyear", "10y": "tenyear",
    "risk-on": "riskon", "risk-off": "riskoff", "risk on": "riskon", "risk off": "riskoff",
    "bull vs bear": "debate", "bull-vs-bear": "debate", "market cap": "marketcap", "market capitalisation": "marketcap",
    "market capitalization": "marketcap", "fear of missing out": "fomo",
    "go up a lot": "fomo", "gone up a lot": "fomo", "after they go up": "fomo", "after it goes up": "fomo",
    "missing out": "fomo",
}


def _normalise(text):
    t = (text or "").lower()
    for phrase in sorted(SYNONYMS, key=len, reverse=True):
        t = t.replace(phrase, f" {SYNONYMS[phrase]} ")
    return t


def _stem(w):
    for suf in ("ies", "ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def tokenize(text):
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", _normalise(text)) if w not in STOP and len(w) > 1]


def build_corpus(lessons, glossary):
    """Passages: one per lesson section (title repeated to weight it) and one per glossary term."""
    docs = []
    for lesson in lessons:
        for head, text in lesson["sections"]:
            docs.append({"kind": "lesson", "lesson_id": lesson["id"], "title": lesson["title"], "heading": head,
                         "text": text, "tokens": tokenize(f"{lesson['title']} {lesson['title']} {head} {text}")})
    for key, g in glossary.items():
        body = f"{g['term']} ({g['plain']}). {g['definition']} Why it matters: {g['why']} Example: {g['example']} " \
               f"Good or bad? {g['good_bad']}"
        docs.append({"kind": "glossary", "lesson_id": g.get("lesson"), "title": g["term"], "heading": "Glossary",
                     "key": key, "text": body,
                     "tokens": tokenize(f"{g['term']} {g['term']} {' '.join(g.get('aliases', []))} {key} {body}")})
    return docs


class Index:
    """Tiny TF-IDF index with cosine similarity."""

    def __init__(self, docs):
        self.docs = docs
        n = len(docs)
        df = Counter()
        for d in docs:
            df.update(set(d["tokens"]))
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
        self.vecs = [self._vec(d["tokens"]) for d in docs]

    def _vec(self, tokens):
        tf = Counter(tokens)
        v = {w: (1 + math.log(c)) * self.idf.get(w, 0) for w, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1
        return {w: x / norm for w, x in v.items()}

    def search(self, query, k=TOP_K):
        q = self._vec(tokenize(query))
        scored = [(sum(q.get(w, 0) * x for w, x in v.items()), i) for i, v in enumerate(self.vecs)]
        scored = sorted((s for s in scored if s[0] > 0), reverse=True)[:k]
        return [{**self.docs[i], "score": round(s, 3)} for s, i in scored]


def best_lesson(results):
    """The lesson id the top results point to most strongly."""
    weight = Counter()
    for r in results:
        if r.get("lesson_id"):
            weight[r["lesson_id"]] += r["score"]
    return weight.most_common(1)[0][0] if weight else None


SYSTEM = learn.EDU_GUARDRAIL + """

You are the friendly tutor inside a paper-trading learning app. Answer the beginner's question using the
PASSAGES from the app's lessons and glossary as your main source.
- Keep answers under about 200 words. Short paragraphs or a few bullets. Explain any jargon you use.
- Cite the lesson you drew on like this: (Lesson: <lesson title>).
- If the passages don't cover the question, say "That isn't covered in the lessons yet" and give only a brief,
  general, clearly-hedged explanation, or suggest a related lesson.
- If the question is about something on the user's current page, you may use the PAGE CONTEXT numbers, but don't
  turn them into advice.
- Never recommend a specific trade, never predict prices, never promise returns.
- Finish with one short question the user could think about, when it helps learning."""


def _passages_text(results):
    return "\n\n".join(f"[{i}] {r['title']} > {r['heading']} (lesson id {r.get('lesson_id')})\n{r['text'][:1200]}"
                       for i, r in enumerate(results, 1)) or "(no relevant passages found)"


def mock_answer(question, results, lessons_by_id):
    if not results:
        return ("MOCK tutor: That isn't covered in the lessons yet. Try the Glossary, or browse the Learn hub. "
                "No AI was called.")
    top = results[0]
    first = re.split(r"(?<=[.!?])\s", top["text"].strip())[0]
    lid = best_lesson(results)
    title = lessons_by_id[lid]["title"] if lid in lessons_by_id else top["title"]
    return f"MOCK tutor: {first} (Lesson: {title}). No AI was called; this is a canned answer for testing."


def answer(question, history, index, lessons_by_id, page_context=None, mock=False):
    """Returns {text, usage, sources: [{lesson_id, title, heading, score}], lesson_id}."""
    results = index.search(question)
    sources = [{k: r.get(k) for k in ("kind", "lesson_id", "title", "heading", "score", "key")} for r in results]
    lid = best_lesson(results)
    if mock:
        return {"text": mock_answer(question, results, lessons_by_id), "usage": {}, "sources": sources, "lesson_id": lid}

    import anthropic

    ctx = f"PAGE CONTEXT (what the user is looking at):\n{page_context}\n\n" if page_context else ""
    user = f"{ctx}PASSAGES:\n{_passages_text(results)}\n\nQUESTION: {question}"
    msgs = [{"role": m["role"], "content": m["content"]} for m in (history or [])[-HISTORY_TURNS:]]
    msgs.append({"role": "user", "content": user})
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(model=config.REPORT_MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, messages=msgs,
                                  **config.plain_call_options(config.REPORT_MODEL))
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    if resp.stop_reason == "refusal" or not text:
        text = ("Sorry, I couldn't answer that one. Try rephrasing, or browse the lessons and glossary. "
                "(General information only, not financial advice.)")
    elif resp.stop_reason == "max_tokens":
        text += "\n\n_(Answer cut short; ask me to continue.)_"
    usage = {"model": config.REPORT_MODEL, "input_tokens": resp.usage.input_tokens,
             "output_tokens": resp.usage.output_tokens, "stop_reason": resp.stop_reason}
    usage["cost"] = round(config.estimate_cost(config.REPORT_MODEL, usage["input_tokens"], usage["output_tokens"]), 6)
    return {"text": text, "usage": usage, "sources": sources, "lesson_id": lid}
