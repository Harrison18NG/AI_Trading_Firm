"""Bull vs Bear debate (TradingAgents-style): two analysts argue from the same facts, code fact-checks
their numbers, and a senior Portfolio Manager judge decides.

  a) FACTS       analyst.gather + analyst.fact_sheet (the same data the quick note uses)
  b) OPENINGS    Bull and Bear cases in parallel (cheap debate model, JSON)
  c) REBUTTALS   1-2 rounds, each side answers the other (JSON)
  d) FACT CHECK  code: every number in the evidence must appear in the fact sheet (rounding allowed)
  e) JUDGE       the judge model writes the note + a trade proposal; unverified claims must not be relied on
  f) RULES       code: a Draw means no trade; then the Analyst's earnings rule

Mock mode is deterministic and free. Nothing here sends or approves trades: a proposal still goes
through Risk and your approval like any other idea.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor

import config
from agents import analyst

MAX_ROUNDS = 2
SIDES = ("bull", "bear")
TOKENS = {"opening": 2500, "rebuttal": 3000, "judge": 4500}   # Haiku is cheap: leave room so JSON isn't cut off


def clamp_rounds(rounds):
    try:
        r = int(config.DEBATE_ROUNDS if rounds is None else rounds)
    except (TypeError, ValueError):
        r = 1
    return max(1, min(MAX_ROUNDS, r))


# --------------------------------------------------------------------------
# Fact check (code, not AI)
# --------------------------------------------------------------------------
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
NUM_RE = re.compile(r"(?<![A-Za-z0-9.])[-+−]?\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?(%|x\b|×|bp\b|[KMBT]\b)?")
SCALE = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def extract_numbers(text):
    """Numbers in text as dicts {raw, value (abs), decimals, suffix}. Dates are returned separately."""
    text = str(text or "")
    dates = DATE_RE.findall(text)
    body = DATE_RE.sub(" ", text)
    out = []
    for m in NUM_RE.finditer(body):
        whole, frac, suffix = m.group(1), m.group(2) or "", (m.group(3) or "").strip()
        value = float(whole.replace(",", "") + frac)
        out.append({"raw": m.group(0).strip(), "value": value, "decimals": max(0, len(frac) - 1),
                    "suffix": suffix.replace("×", "x")})
    return out, dates


def sheet_index(sheet):
    """Every number in the fact sheet (plain and suffix-scaled), plus its dates."""
    nums, dates = extract_numbers(sheet)
    values = []
    for n in nums:
        values.append((n["value"], n["decimals"]))
        if n["suffix"] in SCALE:
            values.append((n["value"] * SCALE[n["suffix"]], n["decimals"]))
    return {"values": values, "dates": set(dates)}


def _variants(n):
    """Ways a cited number may legitimately appear in the sheet: (target, claim tolerance, rescaled?).
    As written; % vs fraction; K/M/B/T as an absolute number or in USD millions."""
    v, unit = n["value"], 0.5 * 10 ** -n["decimals"]
    out = [(v, unit, False), (v / 100, unit / 100, True), (v * 100, unit * 100, True)]
    if n["suffix"] in SCALE:
        s = SCALE[n["suffix"]]
        out += [(v * s, unit * s, True), (v * s / 1e6, unit * s / 1e6, True)]
    return out


def number_in_sheet(n, index):
    """Rounding is allowed both ways when units match (12.3 ~ 12.34, 12.34 ~ 12.3). When the claim is rescaled
    (25% vs 0.25, $215.9B vs 215938 in millions) only the claim's own precision counts, so a coarse
    sheet integer like '1' can't 'confirm' 0.81."""
    for target, tol_c, rescaled in _variants(n):
        for value, dec in index["values"]:
            tol = max(tol_c, abs(value) * 1e-3) if rescaled else max(tol_c, 0.5 * 10 ** -dec, abs(value) * 1e-3)
            if abs(target - value) <= tol + 1e-12:
                return True
    return False


def check_text(text, index):
    """{status: verified|unverified|no_numbers, matched: [...], unmatched: [...]}"""
    nums, dates = extract_numbers(text)
    matched, unmatched = [], []
    for d in dates:
        (matched if d in index["dates"] else unmatched).append(d)
    for n in nums:
        (matched if number_in_sheet(n, index) else unmatched).append(n["raw"])
    status = "no_numbers" if not (matched or unmatched) else "unverified" if unmatched else "verified"
    return {"status": status, "matched": matched, "unmatched": unmatched}


def fact_check(cases, rebuttals, sheet):
    """Adds a 'check' to every argument and rebuttal (in place) and returns a summary."""
    index = sheet_index(sheet)
    unverified, counts = [], {"verified": 0, "unverified": 0, "no_numbers": 0}
    for side, case in cases.items():
        for a in case.get("arguments", []):
            a["check"] = check_text(f"{a.get('evidence', '')} {a.get('point', '')}", index) \
                if case.get("author") == "you" else check_text(a.get("evidence", ""), index)
            counts[a["check"]["status"]] += 1
            if a["check"]["status"] == "unverified":
                unverified.append({"side": side, "point": a.get("point", ""), "numbers": a["check"]["unmatched"]})
    for rnd in rebuttals:
        for side, reb in rnd.items():
            for r in reb.get("rebuttals", []):
                r["check"] = check_text(r.get("evidence", ""), index)
                if r["check"]["status"] == "unverified":
                    unverified.append({"side": side, "point": f"rebuttal: {r.get('response', '')[:120]}",
                                       "numbers": r["check"]["unmatched"]})
    return {"counts": counts, "unverified": unverified}


# --------------------------------------------------------------------------
# Robust JSON parsing (models sometimes add prose, truncate, or use wrong types)
# --------------------------------------------------------------------------
def _loads(text):
    text = str(text or "")
    start = text.find("{")
    if start < 0:
        return None
    end = text.rfind("}")
    while end > start:   # try the widest {...}, then shrink from the right
        try:
            v = json.loads(text[start:end + 1])
            return v if isinstance(v, dict) else None
        except json.JSONDecodeError:
            end = text.rfind("}", start, end)
    return None


def _int(x, lo=1, hi=5, default=3):
    try:
        return max(lo, min(hi, int(round(float(x)))))
    except (TypeError, ValueError):
        return default


def _salvage_objects(text, first_key):
    """Complete {...} objects starting with first_key from a cut-off reply (e.g. JSON truncated mid-array)."""
    dec, out = json.JSONDecoder(), []
    for m in re.finditer(r'\{\s*"%s"' % re.escape(first_key), str(text or "")):
        try:
            obj, _ = dec.raw_decode(text[m.start():])
            if isinstance(obj, dict):
                out.append(obj)
        except json.JSONDecodeError:
            continue
    return out


def _salvage_field(text, key):
    m = re.search(r'"%s"\s*:\s*"((?:[^"\\]|\\.)*)"' % re.escape(key), str(text or ""))
    if not m:
        return None
    try:
        return json.loads(f'"{m.group(1)}"')
    except json.JSONDecodeError:
        return m.group(1)


def parse_case(text, side):
    d = _loads(text)
    if not d:   # cut off or wrapped in prose: keep whatever complete arguments came through
        args = _salvage_objects(text, "point")
        if args:
            d = {"headline": _salvage_field(text, "headline"), "arguments": args,
                 "confidence": _salvage_field(text, "confidence")}
    if not d:
        return {"stance": side, "headline": "(the model's reply could not be read)", "arguments": [],
                "biggest_risk_to_my_case": "", "confidence": 1, "parse_error": True,
                "raw": str(text or "")[:4000]}
    raw_args = d.get("arguments")
    args = []
    for a in raw_args if isinstance(raw_args, list) else []:
        if isinstance(a, dict) and str(a.get("point", "")).strip():
            args.append({"point": str(a["point"]).strip(), "evidence": str(a.get("evidence", "")).strip(),
                         "strength": _int(a.get("strength"))})
        elif isinstance(a, str) and a.strip():
            args.append({"point": a.strip(), "evidence": "", "strength": 2})
    return {"stance": side, "headline": str(d.get("headline") or "").strip() or f"The {side} case",
            "arguments": args[:5], "biggest_risk_to_my_case": str(d.get("biggest_risk_to_my_case") or ""),
            "confidence": _int(d.get("confidence")), "parse_error": not args}


def parse_rebuttal(text):
    d = _loads(text)
    if not d:
        rebs = _salvage_objects(text, "against")
        d = {"rebuttals": rebs, "concessions": []} if rebs else None
    if not d:
        return {"rebuttals": [], "concessions": [], "parse_error": True, "raw": str(text or "")[:4000]}
    raw_r, raw_c = d.get("rebuttals"), d.get("concessions")
    rebs = [{"against": str(r.get("against", "")), "response": str(r.get("response", "")),
             "evidence": str(r.get("evidence", ""))}
            for r in (raw_r if isinstance(raw_r, list) else []) if isinstance(r, dict) and r.get("response")]
    conc = [str(c) for c in (raw_c if isinstance(raw_c, list) else [])
            if isinstance(c, (str, int, float)) and str(c).strip()]
    return {"rebuttals": rebs[:4], "concessions": conc[:4], "parse_error": False}


def parse_verdict(note):
    view = re.search(r"\*\*View:\*\*\s*(Bullish|Neutral|Bearish)", note, re.I)
    conv = re.search(r"\*\*Conviction:\*\*\s*(\d)\s*/\s*5", note)
    win = re.search(r"\*\*Winner of the debate:\*\*\s*(Bull|Bear|Draw)", note, re.I)
    return {"view": view.group(1).title() if view else None, "conviction": int(conv.group(1)) if conv else None,
            "winner": win.group(1).title() if win else None}


# --------------------------------------------------------------------------
# Prompts
# --------------------------------------------------------------------------
JSON_CASE = ('{"stance": "%s", "headline": "...", "arguments": [{"point": "...", "evidence": "...", '
             '"strength": 1-5}], "biggest_risk_to_my_case": "...", "confidence": 1-5}')

OPENING_PROMPT = """You are the {title} analyst at a small paper-trading firm, in a structured debate about {ticker}.
Argue the {title} case as strongly as the facts honestly allow.
Rules:
- Use ONLY the fact sheet. No invented prices, earnings, news or price targets.
- Give 3-5 arguments. Each "evidence" must quote specific numbers or facts from the fact sheet, copied exactly as
  written there (do not recompute, re-round or convert them).
- Be brief: "point" under 15 words, "evidence" under 30 words, "headline" one sentence.
- strength: 1 (weak) to 5 (decisive). confidence: how strong your whole case is, 1-5. Be honest.
Reply with ONLY the JSON object, no preamble, no markdown fences: {schema}"""

REBUTTAL_PROMPT = """You are the {title} analyst in a structured debate about {ticker}. You have seen the opposing
{other} case{extra}. Rebut its strongest points using ONLY the fact sheet, quoting numbers exactly as written there.
Concede points that are simply true: honesty wins debates here. 2-4 rebuttals, each "response" under 40 words.
Reply with ONLY the JSON object, no preamble, no markdown fences:
{{"rebuttals": [{{"against": "<their point>", "response": "...", "evidence": "..."}}], "concessions": ["points I accept"]}}"""

JUDGE_PROMPT = """You are the senior Portfolio Manager of a small paper-trading firm, judging a Bull vs Bear debate
about {ticker}. Decide on the evidence, not on rhetoric. Use ONLY the fact sheet and the debate.
- A fact-check (done by code) marks claims whose numbers do not appear in the fact sheet as UNVERIFIED.
  Do not rely on unverified claims; you may note them.
- Valuation multiples being lower or higher than peers is not automatically good or bad.
- No price targets of your own. Scenarios describe what would have to happen, with signposts to watch.
- If the fact sheet says earnings are due within 3 trading days, say so in the Verdict. Give the conviction you
  would have WITHOUT that event: the firm's code lowers it by 1 automatically.
- If the debate is close, call it a Draw and propose NONE.
{challenge}Keep the note under about 900 words. Always finish with the <proposal> block.

Markdown with exactly these sections:
## Verdict  (2-3 sentences, then a line: **View:** Bullish/Neutral/Bearish · **Conviction:** n/5 · **Winner of the debate:** Bull/Bear/Draw)
## Strongest bull arguments
## Strongest bear arguments
## Where the debate was decided  (the 1-3 points that tipped it, and why)
## Scenarios  (bull / base / bear: what would have to happen and the signposts to watch)
{changes}## What would change this view
## Data limitations

Then, on its own line, a trade proposal as JSON inside <proposal></proposal> tags:
<proposal>{{"action": "BUY" | "SELL" | "NONE", "conviction": 1-5, "thesis": "1-2 sentences",
"evidence": ["number-based point", "number-based point"], "risks": "..."}}</proposal>
SELL only makes sense for a stock the firm might hold."""


def _title(side):
    return "Bull" if side == "bull" else "Bear"


def _other(side):
    return "bear" if side == "bull" else "bull"


def _case_text(case):
    lines = [f"[{_title(case['stance'])} case{' (written by the portfolio manager)' if case.get('author') == 'you' else ''}] "
             f"{case['headline']} (confidence {case['confidence']}/5)"]
    for i, a in enumerate(case["arguments"], 1):
        chk = a.get("check", {})
        tag = {"verified": "VERIFIED", "unverified": f"UNVERIFIED {chk.get('unmatched')}",
               "no_numbers": "no numbers cited"}.get(chk.get("status"), "")
        lines.append(f"{i}. {a['point']} | evidence: {a['evidence']} | strength {a['strength']}/5"
                     + (f" | fact-check: {tag}" if tag else ""))
    if case.get("biggest_risk_to_my_case"):
        lines.append(f"Biggest risk to this case: {case['biggest_risk_to_my_case']}")
    return "\n".join(lines)


def _rebuttal_text(rebuttals):
    lines = []
    for i, rnd in enumerate(rebuttals, 1):
        for side, reb in rnd.items():
            lines.append(f"Round {i}, {_title(side)} rebuttals:")
            for r in reb["rebuttals"]:
                tag = (r.get("check") or {}).get("status", "")
                lines.append(f"- against '{r['against']}': {r['response']} | evidence: {r['evidence']}"
                             + (f" | fact-check: {tag.upper()}" if tag else ""))
            if reb["concessions"]:
                lines.append(f"  {_title(side)} concedes: " + "; ".join(reb["concessions"]))
    return "\n".join(lines) or "(no rebuttals)"


# --------------------------------------------------------------------------
# Model calls
# --------------------------------------------------------------------------
def _call(model, system, user, max_tokens):
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                  messages=[{"role": "user", "content": user}])
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, {"model": model, "input_tokens": resp.usage.input_tokens,
                  "output_tokens": resp.usage.output_tokens, "truncated": resp.stop_reason == "max_tokens"}


def _step(name, usage):
    u = usage or {}
    return {"step": name, "model": u.get("model"), "input_tokens": u.get("input_tokens", 0),
            "output_tokens": u.get("output_tokens", 0), "truncated": bool(u.get("truncated")),
            "cost": round(config.estimate_cost(u.get("model"), u.get("input_tokens"), u.get("output_tokens")), 5)}


def _parallel(jobs):
    """jobs: {key: callable} -> {key: (result, error)}; one failure does not stop the other."""
    out = {}
    with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as pool:
        futs = {k: pool.submit(fn) for k, fn in jobs.items()}
        for k, f in futs.items():
            try:
                out[k] = (f.result(), None)
            except Exception as e:   # network, rate limit...
                out[k] = (None, f"{type(e).__name__}: {e}"[:200])
    return out


# --------------------------------------------------------------------------
# Mock (deterministic, free)
# --------------------------------------------------------------------------
FAKE_NUMBER = "4321.98"   # deliberately not in any fact sheet, so mock mode shows an UNVERIFIED badge


def _mock_case(side, data):
    s, spy = data["stock"], data["spy"]
    pack = data.get("research") or {}
    tech = pack.get("technicals") or {}
    earn = pack.get("earnings") or {}
    if side == "bull":
        args = [{"point": "Momentum versus the market", "strength": 3,
                 "evidence": f"3-month return {s['ret_3m_%']}% vs SPY {spy['ret_3m_%']}%"},
                {"point": "Earnings track record", "strength": 3,
                 "evidence": f"beat rate {earn.get('beat_rate')}%, average surprise {earn.get('avg_surprise')}%"},
                {"point": "Room to the 52-week high", "strength": 2,
                 "evidence": f"{s['from_52w_high_%']}% from the 52-week high"}]
        return {"stance": "bull", "headline": "MOCK: the trend and earnings record favour the long side",
                "arguments": args, "biggest_risk_to_my_case": "MOCK: market regime", "confidence": 3}
    args = [{"point": "Volatility is high", "strength": 3, "evidence": f"1-year volatility {s['vol_1y_ann_%']}%"},
            {"point": "Drawdown risk", "strength": 2, "evidence": f"max 1-year drawdown {s['max_drawdown_1y_%']}%"},
            {"point": "Momentum is fading (MOCK invented number)", "strength": 3,
             "evidence": f"RSI {tech.get('rsi')} and analysts see {FAKE_NUMBER}% downside"}]
    return {"stance": "bear", "headline": "MOCK: risk is under-priced", "arguments": args,
            "biggest_risk_to_my_case": "MOCK: strong earnings", "confidence": 3}


def _mock_rebuttal(side, other_case):
    pts = other_case.get("arguments", [])[:2]
    return {"rebuttals": [{"against": p["point"], "response": f"MOCK {side} rebuttal of '{p['point']}'.",
                           "evidence": p.get("evidence", "")} for p in pts],
            "concessions": [f"MOCK: {pts[0]['point']} is a fair point"] if pts else [], "parse_error": False}


def _mock_judge(ticker, cases, previous, user_side=None):
    def score(side):
        return sum(a["strength"] for a in cases[side]["arguments"] if (a.get("check") or {}).get("status") != "unverified")
    b, r = score("bull"), score("bear")
    winner = "Bull" if b > r + 1 else "Bear" if r > b + 1 else "Draw"
    view = {"Bull": "Bullish", "Bear": "Bearish", "Draw": "Neutral"}[winner]
    action = {"Bull": "BUY", "Bear": "SELL", "Draw": "NONE"}[winner]
    changes = ""
    if previous:
        changes = (f"## Changes since the last note\n- Previous note (run #{previous['run_id']}, {previous['mode']}): "
                   f"view {previous.get('view') or 'n/a'}, conviction {previous.get('conviction') or 'n/a'}/5. "
                   "MOCK: no new facts compared.\n\n")
    yours = f" The {user_side} case was yours." if user_side else ""
    note = (f"## Verdict\nMOCK verdict for {ticker}: no AI was called. Verified bull strength {b} vs bear {r}.{yours}\n\n"
            f"**View:** {view} · **Conviction:** 3/5 · **Winner of the debate:** {winner}\n\n"
            "## Strongest bull arguments\n" + "".join(f"- {a['point']}\n" for a in cases["bull"]["arguments"][:2]) +
            "\n## Strongest bear arguments\n" + "".join(f"- {a['point']}\n" for a in cases["bear"]["arguments"][:2]) +
            "\n## Where the debate was decided\n- MOCK: unverified claims were ignored.\n\n"
            "## Scenarios\n- Bull: MOCK\n- Base: MOCK\n- Bear: MOCK\n\n" + changes +
            "## What would change this view\n- MOCK\n\n## Data limitations\n- Mock data only.")
    first = cases["bull" if action == "BUY" else "bear"]["arguments"]
    prop = {"action": action, "conviction": 3, "thesis": f"MOCK debate proposal for {ticker}.",
            "evidence": [a["evidence"] for a in first[:2]] or ["MOCK", "MOCK"], "risks": "MOCK"}
    return note + f"\n\n<proposal>{json.dumps(prop)}</proposal>"


# --------------------------------------------------------------------------
# The debate
# --------------------------------------------------------------------------
def case_from_thesis(side, thesis, conviction=3):
    """Your own thesis as the opening case for your side (challenge mode)."""
    return {"stance": side, "headline": thesis.strip()[:160], "author": "you",
            "arguments": [{"point": thesis.strip(), "evidence": thesis.strip(), "strength": _int(conviction)}],
            "biggest_risk_to_my_case": "", "confidence": _int(conviction), "parse_error": False}


def _previous_text(previous):
    if not previous:
        return "PREVIOUS NOTE: none on this ticker."
    return (f"PREVIOUS NOTE (run #{previous['run_id']}, {previous['mode']}, {previous['started_at'][:10]}): "
            f"view {previous.get('view') or 'n/a'}, conviction {previous.get('conviction') or 'n/a'}/5\n"
            f"{previous.get('excerpt', '')}")


def run(ticker, context="", rounds=None, mock=False, previous=None, user_case=None):
    """previous: {run_id, mode, started_at, view, conviction, excerpt} of your last note on this ticker.
    user_case: {"side": "bull"|"bear", "thesis": str, "conviction": int} to defend your own idea."""
    rounds = clamp_rounds(rounds)
    data = analyst.gather(ticker, mock)
    sheet = analyst.fact_sheet(data, context)
    ticker = data["ticker"]
    steps, errors = [], []
    user_side = user_case["side"] if user_case else None
    cases = {}
    if user_side:
        cases[user_side] = case_from_thesis(user_side, user_case["thesis"], user_case.get("conviction", 3))
    ai_sides = [s for s in SIDES if s != user_side]

    # b) opening cases
    if mock:
        for s in ai_sides:
            cases[s] = _mock_case(s, data)
    else:
        jobs = {}
        for s in ai_sides:
            extra = ""
            if user_side:
                extra = f"\n\nTHE OPPOSING CASE YOU MUST ANSWER\n{_case_text(cases[user_side])}"
            system = OPENING_PROMPT.format(title=_title(s), ticker=ticker, schema=JSON_CASE % s)
            jobs[s] = (lambda sy=system, ex=extra: _call(config.DEBATE_MODEL, sy, f"FACT SHEET\n{sheet}{ex}",
                                                         TOKENS["opening"]))
        for s, (res, err) in _parallel(jobs).items():
            if err:
                errors.append(f"{_title(s)} opening failed: {err}")
                cases[s] = parse_case("", s)
                continue
            text, usage = res
            cases[s] = parse_case(text, s)
            steps.append(_step(f"{_title(s)} opening", usage))

    # c) rebuttals (only AI sides rebut; in challenge mode your side is your own words)
    rebuttals = []
    for rnd in range(1, rounds + 1):
        this = {}
        if mock:
            for s in ai_sides:
                this[s] = _mock_rebuttal(s, cases[_other(s)])
        else:
            jobs = {}
            for s in ai_sides:
                earlier = "\n".join(_rebuttal_text([{_other(s): r[_other(s)]}]) for r in rebuttals if _other(s) in r)
                extra = " and their earlier rebuttals" if earlier else ""
                system = REBUTTAL_PROMPT.format(title=_title(s), other=_title(_other(s)), ticker=ticker, extra=extra)
                user = (f"FACT SHEET\n{sheet}\n\nYOUR CASE\n{_case_text(cases[s])}\n\n"
                        f"THE OPPOSING CASE\n{_case_text(cases[_other(s)])}"
                        + (f"\n\nTHEIR EARLIER REBUTTALS\n{earlier}" if earlier else ""))
                jobs[s] = (lambda sy=system, u=user: _call(config.DEBATE_MODEL, sy, u, TOKENS["rebuttal"]))
            for s, (res, err) in _parallel(jobs).items():
                if err:
                    errors.append(f"{_title(s)} rebuttal {rnd} failed: {err}")
                    this[s] = {"rebuttals": [], "concessions": [], "parse_error": True}
                    continue
                text, usage = res
                this[s] = parse_rebuttal(text)
                steps.append(_step(f"{_title(s)} rebuttal {rnd}", usage))
        rebuttals.append(this)

    # d) fact check
    check = fact_check(cases, rebuttals, sheet)

    # e) judge
    challenge = ""
    if user_side:
        challenge = (f"- The {_title(user_side)} case was written by the portfolio manager, who wants to "
                     f"{'BUY' if user_side == 'bull' else 'SELL'}. Judge plainly whether their idea holds up.\n")
    system = JUDGE_PROMPT.format(ticker=ticker, challenge=challenge,
                                 changes="## Changes since the last note  (view, conviction and what new facts moved it)\n"
                                 if previous else "")
    unv = "\n".join(f"- {_title(u['side'])}: {u['point']} (numbers not in the fact sheet: {', '.join(u['numbers'])})"
                    for u in check["unverified"]) or "- none"
    regime = (data.get("regime") or {}).get("summary", "unavailable")
    judge_user = (f"FACT SHEET\n{sheet}\n\nMARKET REGIME: {regime}\n\nBULL CASE\n{_case_text(cases['bull'])}\n\n"
                  f"BEAR CASE\n{_case_text(cases['bear'])}\n\nREBUTTALS\n{_rebuttal_text(rebuttals)}\n\n"
                  f"FACT-CHECK: UNVERIFIED CLAIMS\n{unv}\n\n{_previous_text(previous)}")
    if mock:
        judge_text = _mock_judge(ticker, cases, previous, user_side)
    else:
        judge_text, usage = _call(config.JUDGE_MODEL, system, judge_user, TOKENS["judge"])
        steps.append(_step("Judge", usage))
    note, proposal = analyst.parse_proposal(judge_text)
    cut = [s["step"] for s in steps if s["truncated"]]
    if cut:
        note += (f"\n\n> ⚠️ These AI replies hit their length limit and were cut short: {', '.join(cut)}"
                 f"{'; the trade proposal was lost' if '<proposal>' not in judge_text else ''}.")
    verdict = parse_verdict(note)

    # f) code rules: a Draw means no trade; then the earnings rule
    if verdict["winner"] == "Draw" and proposal["action"] != "NONE":
        proposal = {**proposal, "action": "NONE", "draw_rule": "debate was a draw: no trade"}
    note, proposal = analyst.apply_earnings_rule(note, proposal, analyst.earnings_soon(data))
    verdict = parse_verdict(note)

    total = {"input_tokens": sum(s["input_tokens"] for s in steps),
             "output_tokens": sum(s["output_tokens"] for s in steps),
             "cost": round(sum(s["cost"] for s in steps), 4)}
    return {"ticker": ticker, "as_of": data["as_of"], "data": data, "fact_sheet": sheet, "context": context,
            "rounds": rounds, "cases": cases, "rebuttals": rebuttals, "fact_check": check, "verdict": verdict,
            "note": note, "proposal": proposal, "steps": steps, "usage": total, "errors": errors,
            "previous_run_id": (previous or {}).get("run_id"), "user_side": user_side,
            "last_close": data["stock"]["last_close"]}
