"""Model tournament: run contestants (model + prompt version + mode) on the SAME frozen inputs and score them.

  contestants  evals/contestants.yaml          (load_contestants)
  inputs       evals/sets/<name>.json           (analytics/eval_sets.py; payloads from analytics/frozen.py)
  runners      research / analyst / debate      reuse the agents' prompts (prompts_lib) and parsers
  calls        injectable `call(model, system, user, max_tokens) -> (text, usage)`:
               anthropic_call for real runs, MockLLM (deterministic, free) for --mock and tests
  cost         estimate() before running (dry run); a hard cap stops before any job that would cross it
  scoring      format %, fact-check pass % (the debate fact checker), evidence, consistency (2 runs on 5 inputs),
               outcomes (5/20-day alpha after each input's as_of), cost per idea, latency -> leaderboard()

Nothing here places, approves or sends a trade: outputs are only stored and scored.
"""
import hashlib
import json
import random
import re
import time
from pathlib import Path

import pandas as pd

import config
import prompts_lib
from agents import analyst, debate, research
from analytics import calibration as cal
from analytics import frozen

ROOT = Path(__file__).resolve().parents[1]
CONTESTANTS_PATH = ROOT / "evals" / "contestants.yaml"
SETS_DIR = ROOT / "evals" / "sets"
CONFIRM_ABOVE = 2.00          # US$: ask before running a tournament estimated above this
DEFAULT_MAX_COST = 1.00       # US$: hard cap per tournament unless --max-cost says otherwise
CONSISTENCY_INPUTS = 5        # each contestant runs twice on the first N inputs of its kind
CHARS_PER_TOKEN = 4
# Production token budgets per step (same as the agents) and typical output sizes (for the cost estimate)
MAX_TOKENS = {"research": 2000, "interpret": 3000, "thesis": 5000, "opening": debate.TOKENS["opening"],
              "rebuttal": debate.TOKENS["rebuttal"], "judge": debate.TOKENS["judge"]}
TYPICAL_OUT = {"research": 900, "interpret": 700, "thesis": 1500, "opening": 700, "rebuttal": 500, "judge": 1500}
WEIGHTS = {"fact_check": 0.4, "format": 0.3, "consistency": 0.3}
KIND = {"research": "research", "analyst": "analyst", "debate": "analyst"}   # contestant agent -> input kind
LIMITS = [
    "Small samples: a handful of inputs per contestant; differences of a few points can be noise.",
    "Overlapping market periods: inputs close in time share the same market moves, so they are not independent.",
    "Look-ahead risk: a model may have seen information from after an input's as_of date in its training data. "
    "Inputs captured live (on their as_of date) are clean; historical or demo inputs are not.",
    "The fact check only verifies that cited numbers appear in the input; it cannot judge whether the reasoning is good.",
    "Outcome columns (alpha, hit rate) need 20+ scored decisions per contestant before they mean anything; "
    "until then they are shown but not used for the rank.",
]


# --------------------------------------------------------------------------
# Contestants
# --------------------------------------------------------------------------
def _scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return {"true": True, "false": False}.get(v.lower(), v)


def parse_simple_yaml(text):
    """The subset contestants.yaml uses: one top-level key holding a list of flat `key: value` mappings."""
    out, key, cur = {}, None, None
    for raw in text.splitlines():
        line = raw.split(" #")[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        if not raw.startswith((" ", "-")) and line.endswith(":"):
            key = line[:-1].strip()
            out[key] = []
            continue
        s = line.strip()
        if s.startswith("- "):
            cur = {}
            out[key].append(cur)
            s = s[2:]
        k, _, v = s.partition(":")
        cur[k.strip()] = _scalar(v)
    return out


def load_contestants(path=CONTESTANTS_PATH):
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml
        data = yaml.safe_load(text)
    except ImportError:
        data = parse_simple_yaml(text)
    items = data.get("contestants") or []
    for c in items:
        if c.get("agent") not in KIND:
            raise ValueError(f"Contestant {c.get('name')}: unknown agent {c.get('agent')!r}")
        c.setdefault("prompt", "v1")
        c["prompt"] = str(c["prompt"])
    names = [c["name"] for c in items]
    if len(names) != len(set(names)):
        raise ValueError("Contestant names must be unique.")
    return items


# --------------------------------------------------------------------------
# Model calls
# --------------------------------------------------------------------------
def anthropic_call(model, system, user, max_tokens):
    """One real call, with the same settings the production agents use."""
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    t0 = time.perf_counter()
    resp = client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                  messages=[{"role": "user", "content": user}])
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, {"model": model, "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
                  "truncated": resp.stop_reason == "max_tokens", "latency_s": time.perf_counter() - t0}


class MockLLM:
    """Deterministic, free stand-in for a model, for --mock and tests. Not real AI.

    Its 'personality' depends on the contestant: cheap (Haiku-like) models invent a number more often and sometimes
    break the format; prompt v2 caps conviction at 4. Seeded by contestant + input, so the same input always gives the
    same decisions, except for a small, seeded chance of change on the consistency re-run (rep 2)."""

    def __init__(self, contestant, payload, rep=1):
        seed = int(hashlib.sha256(f"{contestant['name']}|{frozen.payload_hash(payload)}".encode()).hexdigest()[:12], 16)
        self.rng = random.Random(seed)
        self.rep_rng = random.Random(seed + 7919 * rep)
        self.rep = rep
        self.payload = payload
        cheap = "haiku" in str(contestant.get("model", ""))
        self.invent_p = (0.30 if cheap else 0.08) * (0.6 if contestant.get("prompt") == "v2" else 1.0)
        self.broken_p = 0.08 if cheap else 0.0
        self.flip_p = 0.3 if cheap else 0.12
        self.cap = 4 if contestant.get("prompt") == "v2" else 5

    # -- helpers --
    def _numbers(self, text, k=2):
        nums = [n["raw"] for n in debate.extract_numbers(text)[0] if any(ch.isdigit() for ch in n["raw"])]
        picks = self.rng.sample(nums, min(k, len(nums))) if nums else []
        return [self._maybe_invent(p) for p in picks]

    def _maybe_invent(self, raw):
        if self.rng.random() < self.invent_p:
            return f"{self.rng.uniform(1, 97):.2f}%"          # a number that is not in the input
        return raw

    def _conv(self):
        return min(self.cap, self.rng.choice([2, 3, 3, 4, 5]))

    def _usage(self, model, system, user, text):
        out = max(1, len(text) // CHARS_PER_TOKEN)
        speed = 180 if "haiku" in model else 70
        return {"model": model, "input_tokens": (len(system) + len(user)) // CHARS_PER_TOKEN, "output_tokens": out,
                "truncated": False, "latency_s": round(0.4 + out / speed, 2)}

    def _proposal_note(self, ticker, sheet):
        action = self.rng.choice(["BUY", "BUY", "NONE", "SELL"])
        if self.rep > 1 and self.rep_rng.random() < self.flip_p:
            action = {"BUY": "NONE", "NONE": "BUY", "SELL": "NONE"}[action]
        conv = self._conv()
        ev = [f"metric {n}" for n in self._numbers(sheet, 2)]
        view = {"BUY": "Bullish", "SELL": "Bearish", "NONE": "Neutral"}[action]
        note = (f"## Summary\nMOCK note for {ticker} (no AI was called).\n\n**View:** {view} · **Conviction:** {conv}/5\n\n"
                "## Bull case\n- mock\n\n## Bear case\n- mock\n\n## Data limitations\n- Mock output.")
        prop = {"action": action, "conviction": conv, "thesis": f"MOCK view on {ticker}.", "evidence": ev,
                "risks": "MOCK"}
        return f"{note}\n<proposal>{json.dumps(prop)}</proposal>"

    def __call__(self, model, system, user, max_tokens):
        if self.rng.random() < self.broken_p:
            text = '{"market_view": "cut off", "ideas": [{"ticker"'           # a broken, cut-off reply
        elif "Research Analyst" in system:
            text = self._research(user)
        elif "buy-side equity analyst" in system:
            text = json.dumps({"trend": "MOCK " + " ".join(self._numbers(user, 1)), "momentum": "MOCK",
                               "missing_information": ["mock"]})
        elif "structured debate" in system and "Rebut" not in system:
            side = "bull" if "Bull" in system.split("analyst")[0] else "bear"
            args = [{"point": f"MOCK {side} point {i}", "evidence": " ".join(self._numbers(user, 1)),
                     "strength": self.rng.randint(2, 4)} for i in range(3)]
            text = json.dumps({"stance": side, "headline": f"MOCK {side} case", "arguments": args,
                               "biggest_risk_to_my_case": "mock", "confidence": self.rng.randint(2, 4)})
        elif "Rebut" in system:
            text = json.dumps({"rebuttals": [{"against": "their point", "response": "MOCK response",
                                              "evidence": " ".join(self._numbers(user, 1))}], "concessions": []})
        else:   # thesis or judge: a note with a <proposal> block
            text = self._proposal_note(self.payload.get("ticker", "?"), self.payload.get("fact_sheet", user))
        return text, self._usage(model, system, user, text)

    def _research(self, user):
        tickers = list(self.payload["snapshot"]["index"])
        lines = {ln.split()[0]: ln for ln in user.splitlines() if ln.split() and ln.split()[0] in tickers}
        k = self.rng.choice([1, 2, 2, 3])
        picks = self.rng.sample(tickers, min(k, len(tickers)))
        if self.rep > 1 and self.rep_rng.random() < self.flip_p and len(tickers) > k:
            picks[-1] = self.rep_rng.choice([t for t in tickers if t not in picks])
        ideas = []
        for t in picks:
            ev = [f"{t} figure {n}" for n in self._numbers(lines.get(t, user), 2)]
            ideas.append({"ticker": t, "action": "SELL" if self.rng.random() < 0.2 else "BUY",
                          "conviction": self._conv(), "thesis": f"MOCK idea on {t}.", "evidence": ev, "risks": "MOCK"})
        return json.dumps({"market_view": "MOCK run: no AI was called.", "ideas": ideas})


# --------------------------------------------------------------------------
# Contestant runners (same prompts and parsers as production)
# --------------------------------------------------------------------------
def _claims(text, index):
    """(numbers checked, numbers not found in the input) for one piece of cited evidence."""
    chk = debate.check_text(text, index)
    return len(chk["matched"]) + len(chk["unmatched"]), len(chk["unmatched"])


class _Meter:
    """Adds up tokens, cost and latency over a contestant's calls."""

    def __init__(self, call):
        self.call, self.inp, self.out, self.cost, self.latency, self.truncated = call, 0, 0, 0.0, 0.0, False

    def __call__(self, model, system, user, max_tokens):
        t0 = time.perf_counter()
        text, u = self.call(model, system, user, max_tokens)
        self.inp += u.get("input_tokens") or 0
        self.out += u.get("output_tokens") or 0
        self.cost += config.estimate_cost(model, u.get("input_tokens"), u.get("output_tokens"))
        self.latency += u.get("latency_s", time.perf_counter() - t0)
        self.truncated = self.truncated or bool(u.get("truncated"))
        return text

    def usage(self):
        return {"input_tokens": self.inp, "output_tokens": self.out, "cost": round(self.cost, 6),
                "latency_s": round(self.latency, 2)}


def run_research(c, payload, call):
    m = _Meter(call)
    system = prompts_lib.load("research", c["prompt"]).format(max_ideas=payload.get("max_ideas", config.MAX_IDEAS))
    user = research.build_user_message(frozen.snapshot_frame(payload), payload["headlines"], payload["as_of"],
                                       payload.get("market"))
    text = m(c["model"], system, user, MAX_TOKENS["research"])
    out = {"raw": text, **m.usage()}
    try:
        _, ideas, problems = research.parse_ideas(text, set(payload["snapshot"]["index"]))
    except (ValueError, json.JSONDecodeError) as e:
        return {**out, "parsed_ok": 0, "format_ok": 0, "n_ideas": 0, "decisions": [], "evidence_count": 0,
                "claims_checked": 0, "claims_unverified": 0, "error": f"unreadable reply: {e}"[:200]}
    index = debate.sheet_index(user)
    checked = unverified = 0
    for i in ideas:
        a, b = _claims(" ".join(map(str, i.get("evidence", []))), index)
        checked, unverified = checked + a, unverified + b
    return {**out, "parsed_ok": 1, "format_ok": int(not problems and not m.truncated), "n_ideas": len(ideas),
            "decisions": [{"ticker": i["ticker"], "action": i["action"], "conviction": i["conviction"]} for i in ideas],
            "evidence_count": sum(len(i.get("evidence", [])) for i in ideas), "claims_checked": checked,
            "claims_unverified": unverified, "error": "; ".join(problems)[:300] or None}


def _proposal_result(c, payload, text, m, extra_checked=0, extra_unverified=0, index=None):
    note, prop = analyst.parse_proposal(text)
    note, prop = analyst.apply_earnings_rule(note, prop, payload.get("earnings_soon"))
    has_block = "<proposal>" in text and "</proposal>" in text
    index = index or debate.sheet_index(payload["fact_sheet"])
    a, b = _claims(" ".join(map(str, prop.get("evidence", []))) + " " + str(prop.get("thesis", "")), index)
    decision = {"ticker": payload["ticker"], "action": prop["action"], "conviction": prop["conviction"]}
    return {"raw": text, **m.usage(), "parsed_ok": int(has_block), "format_ok": int(has_block and not m.truncated
                                                                                  and "##" in note),
            "n_ideas": int(prop["action"] != "NONE"), "decisions": [decision],
            "evidence_count": len(prop.get("evidence", []) or []), "claims_checked": a + extra_checked,
            "claims_unverified": b + extra_unverified, "error": None if has_block else "no <proposal> block"}


def run_analyst(c, payload, call):
    m = _Meter(call)
    sheet = payload["fact_sheet"]
    obs = analyst._json(m(c["model"], prompts_lib.load("analyst_interpret", c["prompt"]), sheet, MAX_TOKENS["interpret"]))
    text = m(c["model"], prompts_lib.load("analyst_thesis", c["prompt"]),
             f"FACT SHEET\n{sheet}\n\nJUNIOR ANALYST INTERPRETATION\n{json.dumps(obs, indent=1)}", MAX_TOKENS["thesis"])
    return _proposal_result(c, payload, text, m)


def run_debate(c, payload, call):
    m = _Meter(call)
    sheet, ticker = payload["fact_sheet"], payload["ticker"]
    debater, judge = c["model"], c.get("judge_model") or c["model"]
    v = c["prompt"]
    schema = prompts_lib.load("debate_case_schema", v)
    cases = {}
    for s in debate.SIDES:
        system = prompts_lib.load("debate_opening", v).format(title=debate._title(s), ticker=ticker, schema=schema % s)
        cases[s] = debate.parse_case(m(debater, system, f"FACT SHEET\n{sheet}", MAX_TOKENS["opening"]), s)
    rebuttals = []
    for _ in range(int(c.get("rounds", 1))):
        this = {}
        for s in debate.SIDES:
            o = debate._other(s)
            system = prompts_lib.load("debate_rebuttal", v).format(title=debate._title(s), other=debate._title(o),
                                                                    ticker=ticker, extra="")
            user = f"FACT SHEET\n{sheet}\n\nYOUR CASE\n{debate._case_text(cases[s])}\n\nTHE OPPOSING CASE\n{debate._case_text(cases[o])}"
            this[s] = debate.parse_rebuttal(m(debater, system, user, MAX_TOKENS["rebuttal"]))
        rebuttals.append(this)
    check = debate.fact_check(cases, rebuttals, sheet)
    checked = unverified = 0
    for case in cases.values():
        for a in case["arguments"]:
            checked += len(a["check"]["matched"]) + len(a["check"]["unmatched"])
            unverified += len(a["check"]["unmatched"])
    unv = "\n".join(f"- {debate._title(u['side'])}: {u['point']} (numbers not in the fact sheet: {', '.join(u['numbers'])})"
                    for u in check["unverified"]) or "- none"
    system = prompts_lib.load("debate_judge", v).format(ticker=ticker, challenge="", changes="")
    user = (f"FACT SHEET\n{sheet}\n\nMARKET REGIME: {payload.get('regime') or 'unavailable'}\n\n"
            f"BULL CASE\n{debate._case_text(cases['bull'])}\n\nBEAR CASE\n{debate._case_text(cases['bear'])}\n\n"
            f"REBUTTALS\n{debate._rebuttal_text(rebuttals)}\n\nFACT-CHECK: UNVERIFIED CLAIMS\n{unv}")
    text = m(judge, system, user, MAX_TOKENS["judge"])
    out = _proposal_result(c, payload, text, m, checked, unverified)
    out["format_ok"] = int(out["format_ok"] and not any(cs.get("parse_error") for cs in cases.values()))
    return out


RUNNERS = {"research": run_research, "analyst": run_analyst, "debate": run_debate}


def run_one(c, payload, call):
    """One contestant on one input. Never raises: a failure becomes an output with error set."""
    try:
        return RUNNERS[c["agent"]](c, payload, call)
    except Exception as e:   # network, rate limit, parsing...
        return {"raw": "", "parsed_ok": 0, "format_ok": 0, "n_ideas": 0, "decisions": [], "evidence_count": 0,
                "claims_checked": 0, "claims_unverified": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0,
                "latency_s": 0.0, "error": f"{type(e).__name__}: {e}"[:300]}


# --------------------------------------------------------------------------
# Cost estimate (dry run) and the plan of jobs
# --------------------------------------------------------------------------
def _tok(*texts):
    return sum(len(t) for t in texts) // CHARS_PER_TOKEN


def estimate_job(c, payload):
    """Estimated US$ for one contestant on one input, from the exact frozen prompt text + typical output sizes."""
    est = config.estimate_cost
    if c["agent"] == "research":
        system = prompts_lib.load("research", c["prompt"])
        user = research.build_user_message(frozen.snapshot_frame(payload), payload["headlines"], payload["as_of"],
                                           payload.get("market"))
        return est(c["model"], _tok(system, user), TYPICAL_OUT["research"])
    sheet = _tok(payload["fact_sheet"])
    if c["agent"] == "analyst":
        p = _tok(prompts_lib.load("analyst_interpret", c["prompt"]), prompts_lib.load("analyst_thesis", c["prompt"]))
        return (est(c["model"], sheet + p // 2, TYPICAL_OUT["interpret"])
                + est(c["model"], sheet + p // 2 + TYPICAL_OUT["interpret"], TYPICAL_OUT["thesis"]))
    debater, judge = c["model"], c.get("judge_model") or c["model"]
    rounds = int(c.get("rounds", 1))
    opening = 2 * est(debater, sheet + 250, TYPICAL_OUT["opening"])
    rebut = rounds * 2 * est(debater, sheet + 2 * TYPICAL_OUT["opening"] + 150, TYPICAL_OUT["rebuttal"])
    judge_in = sheet + 2 * TYPICAL_OUT["opening"] + rounds * 2 * TYPICAL_OUT["rebuttal"] + 450
    return opening + rebut + est(judge, judge_in, TYPICAL_OUT["judge"])


def plan_jobs(contestants, inputs, consistency_n=CONSISTENCY_INPUTS):
    """[(contestant, input, rep)]: every contestant on every input of its kind, then a re-run on the first N.
    Interleaved input by input, so a run stopped at the cost cap still compares all contestants on the same inputs."""
    jobs = []
    by_kind = {k: [i for i in inputs if i["payload"]["kind"] == k] for k in set(KIND.values())}
    for rep in (1, 2):
        longest = max((len(v) for v in by_kind.values()), default=0)
        for k in range(min(longest, consistency_n) if rep == 2 else longest):
            for c in contestants:
                mine = by_kind[KIND[c["agent"]]]
                if k < len(mine):
                    jobs.append((c, mine[k], rep))
    return jobs


def estimate(contestants, inputs, consistency_n=CONSISTENCY_INPUTS):
    """Dry run: {total, by_contestant: {name: {jobs, cost}}}. Nothing is called."""
    by = {}
    for c, inp, _ in plan_jobs(contestants, inputs, consistency_n):
        b = by.setdefault(c["name"], {"jobs": 0, "cost": 0.0, "agent": c["agent"]})
        b["jobs"] += 1
        b["cost"] += estimate_job(c, inp["payload"])
    return {"total": round(sum(b["cost"] for b in by.values()), 4),
            "by_contestant": {k: {**v, "cost": round(v["cost"], 4)} for k, v in by.items()}}


def run(contestants, inputs, call_for, max_cost=DEFAULT_MAX_COST, on_output=None, consistency_n=CONSISTENCY_INPUTS):
    """Run every job until done or until the next job's estimate would cross max_cost.
    call_for(contestant, payload, rep) -> call function. on_output(contestant, input, rep, output) stores results.
    Returns {status, spent, done, skipped}."""
    spent, done, jobs = 0.0, 0, plan_jobs(contestants, inputs, consistency_n)
    for n, (c, inp, rep) in enumerate(jobs):
        if spent + estimate_job(c, inp["payload"]) > max_cost:
            return {"status": "stopped_at_cap", "spent": round(spent, 6), "done": done, "skipped": len(jobs) - n}
        out = run_one(c, inp["payload"], call_for(c, inp["payload"], rep))
        spent += out.get("cost") or 0.0
        done += 1
        if on_output:
            on_output(c, inp, rep, out)
    return {"status": "done", "spent": round(spent, 6), "done": done, "skipped": 0}


# --------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------
def _decision_set(decisions):
    return {(d["ticker"], d["action"]) for d in decisions if d.get("action") in ("BUY", "SELL")}


def consistency(outputs):
    """Per contestant: agreement between rep 1 and rep 2 on the same input (0-1), and mean conviction gap.
    Research: Jaccard overlap of the (ticker, action) sets (both empty = 1). Analyst/debate: same action (1/0)."""
    if outputs.empty:
        return pd.DataFrame(columns=["contestant", "consistency", "conv_gap", "pairs"])
    rows = []
    for name, g in outputs.groupby("contestant"):
        r1 = {r["input_hash"]: r for r in g[g["rep"] == 1].to_dict("records")}
        scores, gaps = [], []
        for r2 in g[g["rep"] == 2].to_dict("records"):
            r1_ = r1.get(r2["input_hash"])
            if r1_ is None:
                continue
            d1, d2 = r1_["decisions"], r2["decisions"]
            if r2["agent"] == "research":
                a, b = _decision_set(d1), _decision_set(d2)
                scores.append(1.0 if not a and not b else len(a & b) / len(a | b))
                c1 = {(d["ticker"], d["action"]): d["conviction"] for d in d1}
                gaps += [abs(c1[(d["ticker"], d["action"])] - d["conviction"]) for d in d2
                         if (d["ticker"], d["action"]) in c1]
            else:
                a1 = d1[0]["action"] if d1 else "NONE"
                a2 = d2[0]["action"] if d2 else "NONE"
                scores.append(1.0 if a1 == a2 else 0.0)
                if d1 and d2:
                    gaps.append(abs(d1[0]["conviction"] - d2[0]["conviction"]))
        rows.append({"contestant": name, "consistency": sum(scores) / len(scores) if scores else None,
                     "conv_gap": sum(gaps) / len(gaps) if gaps else None, "pairs": len(scores)})
    return pd.DataFrame(rows)


def decision_outcomes(outputs, bars, horizons=(5, 20)):
    """Alpha after each BUY/SELL decision (rep 1), entry = the close on the input's as_of date."""
    from agents import performance

    rows, ideas = [], []
    for r in outputs[outputs["rep"] == 1].to_dict("records"):
        for k, d in enumerate(r["decisions"]):
            if d.get("action") not in ("BUY", "SELL") or not r.get("as_of"):
                continue
            key = f"{r['id']}-{k}"
            ideas.append({"id": key, "ticker": d["ticker"], "action": d["action"],
                          "created_at": (pd.Timestamp(r["as_of"]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")})
            rows.append({"key": key, "contestant": r["contestant"], "conviction": d["conviction"]})
    if not ideas:
        return pd.DataFrame(columns=["contestant", "conviction"] + [f"alpha_{h}" for h in horizons])
    out = performance.horizon_outcomes(ideas, bars, horizons).rename(columns={"idea_id": "key"})
    return pd.DataFrame(rows).merge(out[["key"] + [f"alpha_{h}" for h in horizons]], on="key", how="left")


def leaderboard(outputs, outcomes=None, horizon=20):
    """One row per contestant, ranked by quality score (fact check 40%, format 30%, consistency 30%; weights of
    missing parts are shared out), ties broken by cheaper cost per idea. Outcome columns are shown with their n and
    don't count towards the rank."""
    if outputs is None or outputs.empty:
        return pd.DataFrame()
    cons = consistency(outputs).set_index("contestant")
    rows = []
    for name, g in outputs.groupby("contestant"):
        g1 = g[g["rep"] == 1]
        checked, unverified = g["claims_checked"].sum(), g["claims_unverified"].sum()
        ideas = int(g["n_ideas"].sum())
        row = {"contestant": name, "agent": g["agent"].iloc[0], "n": len(g1),
               "format_%": g1["format_ok"].mean() * 100 if len(g1) else None,
               "fact_check_%": (1 - unverified / checked) * 100 if checked else None,
               "evidence_per_idea": g["evidence_count"].sum() / ideas if ideas else None,
               "consistency": cons.loc[name, "consistency"] if name in cons.index else None,
               "conv_gap": cons.loc[name, "conv_gap"] if name in cons.index else None,
               "ideas": ideas, "cost": g["cost"].sum(), "cost_per_idea": g["cost"].sum() / ideas if ideas else None,
               "latency_s": g["latency_s"].mean(), "errors": int(g["error"].notna().sum()) if "error" in g else 0}
        o = outcomes[outcomes["contestant"] == name] if outcomes is not None and not outcomes.empty else None
        col = f"alpha_{horizon}"
        if o is not None and col in o:
            a = pd.to_numeric(o[col], errors="coerce").dropna()
            row.update({"alpha_%": a.mean() if len(a) else None, "hit_%": (a > 0).mean() * 100 if len(a) else None,
                        "n_outcomes": len(a),
                        "rho": cal.spearman(o.loc[a.index, "conviction"], a)["rho"] if len(a) >= 3 else None})
        else:
            row.update({"alpha_%": None, "hit_%": None, "n_outcomes": 0, "rho": None})
        parts = {"fact_check": row["fact_check_%"], "format": row["format_%"],
                 "consistency": None if row["consistency"] is None or pd.isna(row["consistency"])
                 else row["consistency"] * 100}
        have = {k: v for k, v in parts.items() if v is not None and not pd.isna(v)}
        w = sum(WEIGHTS[k] for k in have)
        row["quality"] = sum(WEIGHTS[k] * v for k, v in have.items()) / w if w else None
        rows.append(row)
    board = pd.DataFrame(rows)
    board["_cpi"] = board["cost_per_idea"].fillna(float("inf"))
    board["_q"] = board["quality"].fillna(-1)
    board = board.sort_values(["_q", "_cpi", "contestant"], ascending=[False, True, True]).drop(columns=["_cpi", "_q"])
    board.insert(0, "rank", range(1, len(board) + 1))
    return board.reset_index(drop=True)


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------
def _f(v, spec, dash="—"):
    return dash if v is None or (isinstance(v, float) and pd.isna(v)) else format(v, spec)


def report_md(run_row, board, est, horizon=20, mock=False, live_share=None):
    """Methods-and-limits report (Markdown), e.g. for a blog post."""
    lines = [f"# Model tournament · {str(run_row['created_at'])[:10]}", ""]
    if mock:
        lines += ["> **MOCK RUN**: deterministic fake models, no AI was called. The numbers only show how the harness "
                  "works; they say nothing about real models.", ""]
    lines += [f"Eval set **{run_row['set_name']}** · status **{run_row['status']}** · estimated US${est:.4f}, "
              f"spent US${(run_row['spent'] or 0):.4f} (cap US${(run_row['max_cost'] or 0):.2f}).", ""]
    if live_share is not None:
        lines += [f"Inputs captured live (no look-ahead): {live_share:.0f}%.", ""]
    lines += ["## Leaderboard", "",
              f"| Rank | Contestant | Agent | Quality | Fact-check % | Format % | Consistency | Alpha {horizon}d | Hit % | "
              "n outcomes | Cost/idea | Latency s | n |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in board.to_dict("records"):
        lines.append(f"| {r['rank']} | {r['contestant']} | {r['agent']} | {_f(r['quality'], '.1f')} | "
                     f"{_f(r['fact_check_%'], '.1f')} | {_f(r['format_%'], '.0f')} | {_f(r['consistency'], '.2f')} | "
                     f"{_f(r['alpha_%'], '+.2f')} | {_f(r['hit_%'], '.0f')} | {r['n_outcomes']} | "
                     f"{'$' + _f(r['cost_per_idea'], '.4f') if r['cost_per_idea'] is not None and not pd.isna(r['cost_per_idea']) else '—'} | "
                     f"{_f(r['latency_s'], '.1f')} | {r['n']} |")
    lines += ["", "## Method", "",
              "- Every contestant (model + prompt version + mode) gets the **same frozen inputs**: the exact snapshot or "
              "fact sheet a production run used (table `eval_inputs`, set file `evals/sets/<name>.json`).",
              "- The prompts and parsers are the production ones (`prompts/agents/<agent>_<version>.md`).",
              "- **Format %**: replies that parse with no rule problems and were not cut off.",
              "- **Fact-check %**: share of numbers cited as evidence that appear in the input (the debate fact checker; "
              "rounding allowed).",
              f"- **Consistency**: each contestant runs twice on the first {CONSISTENCY_INPUTS} inputs; Research = overlap "
              "of (ticker, action) sets, Analyst/debate = same action.",
              f"- **Quality score** = {int(WEIGHTS['fact_check'] * 100)}% fact check + {int(WEIGHTS['format'] * 100)}% "
              f"format + {int(WEIGHTS['consistency'] * 100)}% consistency. Ties: cheaper cost per idea wins.",
              f"- **Outcomes**: alpha vs SPY {horizon} trading days after each input's as_of date (entry = that close), "
              "hit = alpha > 0, Spearman rho between conviction and alpha. Not used for the rank yet.",
              "- Costs use the list prices in `config.MODEL_PRICES`.", "", "## Limits", ""]
    lines += [f"- {x}" for x in LIMITS]
    return "\n".join(lines) + "\n"
