"""Decision coach: what are MY habits as a decision-maker, and do they help or hurt? Pure functions, no AI.

Input: the same one-row-per-idea frame as analytics/calibration.py (source, status, conviction, decision_note,
override_rules, req_*, prices, fills, pre5_pct, alpha_<h>). Every finding carries its n and a confidence label,
and says so when the 90% interval includes zero. Coach tips are education, never advice to trade.
"""
import math

import pandas as pd

from analytics import calibration as cal

APPROVED = {"approved", "submitted", "executed", "failed"}   # I said yes (what happened next isn't my decision)
AI_SOURCES = ("research", "analyst", "debate")
HOT_PCT = 5.0              # 'chasing': the stock rose more than this in the 5 trading days before the idea
MIN_SIDE = 5               # each side of a comparison needs this many ideas before we compare
LESSONS = {
    "approval": "m7-04-why-you-approve", "override": "m4-02-position-sizing", "mine_vs_ai": "m6-03-overconfidence",
    "chasing": "m6-01-fomo", "holding": "m6-02-loss-aversion", "sizing": "m4-02-position-sizing",
    "notes": "m6-05-plan-and-journal", "overconfidence": "m6-03-overconfidence",
}


def confidence(n):
    """How much weight a finding can bear, by sample size."""
    return "low" if n < cal.MIN_N else "medium" if n < 60 else "high"


def pair_confidence(na, nb):
    """For a comparison of two groups, the smaller group decides: low < 10, medium < 30, high 30+."""
    m = min(na, nb)
    return "low" if m < 10 else "medium" if m < 30 else "high"


MIN_GAP = 0.5   # pts of alpha: smaller gaps are reported but never turned into a tip


def _alpha(df, h):
    return pd.to_numeric(df[f"alpha_{h}"], errors="coerce") if f"alpha_{h}" in df else pd.Series(dtype=float)


def _vals(s):
    return [float(v) for v in s.dropna()]


def _ci_note(ci):
    lo, hi = ci
    if lo is None or hi is None:
        return ""
    return " The 90% range includes zero, so this could still be luck." if lo <= 0 <= hi else ""


def _pct(v, d=1):
    return "n/a" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:+.{d}f}%"


def _finding(key, title, finding, n, value=None, ci=(None, None), tip=None, strength=0.0, extra=None):
    extra = extra or {}
    conf = pair_confidence(extra["a_n"], extra["b_n"]) if "a_n" in extra and "b_n" in extra else confidence(n)
    return {"key": key, "title": title, "finding": finding, "n": int(n), "value": value, "ci": ci,
            "confidence": conf, "lesson": LESSONS.get(key), "tip": tip, "strength": float(strength),
            **(extra or {})}


def _mean(v):
    return sum(v) / len(v) if v else None


def _decisions(df):
    d = df[df["source"] != "stop_loss"]
    return d[d["status"].isin(APPROVED | {"rejected"})]


# --------------------------------------------------------------------------
# The metrics
# --------------------------------------------------------------------------
def approval_value(df, h):
    d = _decisions(df)
    a = _vals(_alpha(d[d["status"].isin(APPROVED)], h))
    r = _vals(_alpha(d[d["status"] == "rejected"], h))
    n = len(a) + len(r)
    title = "Approval value"
    if len(a) < MIN_SIDE or len(r) < MIN_SIDE:
        return _finding("approval", title, f"Collecting data: {len(a)} approved and {len(r)} rejected ideas are old "
                        f"enough for {h} days (need {MIN_SIDE}+ each).", n)
    ma, mr = _mean(a), _mean(r)
    diff = ma - mr
    ci = cal.bootstrap_diff_ci(a, r)
    tip = None
    if abs(diff) < 0.25:
        text = (f"Your approvals and rejections did about the same: approved {_pct(ma)} (n={len(a)}) vs rejected "
                f"{_pct(mr)} (n={len(r)}) average {h}-day alpha.")
    elif diff > 0:
        text = (f"Your approvals beat your rejections by {diff:.1f} pts of {h}-day alpha. Approved ideas averaged "
                f"{_pct(ma)} (n={len(a)}); the ideas you rejected went on to {_pct(mr)} (n={len(r)}), so your "
                f"rejections avoided {_pct(mr)} average alpha.")
    else:
        text = (f"Your rejections would have beaten your approvals: rejected ideas went on to {_pct(mr)} "
                f"(n={len(r)}) vs {_pct(ma)} for approved ones (n={len(a)}), a gap of {-diff:.1f} pts.")
        tip = (f"Ideas you rejected went on to beat the ones you approved by {-diff:.1f} pts of {h}-day alpha. "
               "Before deciding, write down what would prove you wrong, and review your rejections once a month.")
    return _finding("approval", title, text + _ci_note(ci), n, diff, ci, tip, abs(diff),
                    {"a_mean": ma, "a_n": len(a), "b_mean": mr, "b_n": len(r), "a_label": "Approved",
                     "b_label": "Rejected"})


def overrides(df, h):
    ex = df[df["status"] == "executed"]
    flag = pd.to_numeric(ex.get("override_rules", pd.Series(0, index=ex.index)), errors="coerce").fillna(0) > 0
    o, normal = _vals(_alpha(ex[flag], h)), _vals(_alpha(ex[~flag], h))
    n_trades, n_over = len(ex), int(flag.sum())
    title = "Rule overrides"
    if n_trades == 0:
        return _finding("override", title, "No executed trades yet.", 0)
    if n_over == 0:
        return _finding("override", title, f"You have not overridden the risk rules on any of {n_trades} trades.",
                        n_trades, 0.0)
    share = n_over / n_trades * 100 if n_trades else 0
    if len(o) < MIN_SIDE or len(normal) < MIN_SIDE:
        return _finding("override", title, f"You overrode the risk rules on {n_over} of {n_trades} trades "
                        f"({share:.0f}%). Collecting data: {len(o)} override and {len(normal)} normal trades are old "
                        f"enough for {h} days (need {MIN_SIDE}+ each).", len(o) + len(normal), share)
    mo, mn = _mean(o), _mean(normal)
    ci = cal.bootstrap_diff_ci(o, normal)
    text = (f"You override the risk rules on {share:.0f}% of trades; those trades averaged {_pct(mo)} {h}-day alpha "
            f"(n={len(o)}) vs {_pct(mn)} for normal trades (n={len(normal)}).")
    tip = None
    if mo < mn:
        tip = (f"You override the risk rules on {share:.0f}% of trades; those trades averaged {_pct(mo)} alpha vs "
               f"{_pct(mn)} for the rest. Consider tightening when you override.")
    return _finding("override", title, text + _ci_note(ci), len(o) + len(normal), mo - mn, ci, tip,
                    abs(mo - mn), {"a_mean": mo, "a_n": len(o), "b_mean": mn, "b_n": len(normal),
                                   "a_label": "Override", "b_label": "Normal", "share_%": share})


def mine_vs_ai(df, h):
    al = _alpha(df, h)
    mine, ai = _vals(al[df["source"] == "manual"]), _vals(al[df["source"].isin(AI_SOURCES)])
    n = len(mine) + len(ai)
    title = "My ideas vs AI ideas"
    if len(mine) < MIN_SIDE or len(ai) < MIN_SIDE:
        return _finding("mine_vs_ai", title, f"Collecting data: {len(mine)} of your ideas and {len(ai)} AI ideas are "
                        f"old enough for {h} days (need {MIN_SIDE}+ each).", n)
    mm, ma = _mean(mine), _mean(ai)
    hm, ha = sum(v > 0 for v in mine) / len(mine) * 100, sum(v > 0 for v in ai) / len(ai) * 100
    ci = cal.bootstrap_diff_ci(mine, ai)
    who = "Your ideas beat the AI's" if mm >= ma else "The AI's ideas beat yours"
    text = (f"{who}: your ideas hit {hm:.0f}% with {_pct(mm)} average {h}-day alpha (n={len(mine)}); "
            f"AI ideas hit {ha:.0f}% with {_pct(ma)} (n={len(ai)}).")
    tip = None
    if mm < ma:
        tip = (f"Your own ideas averaged {_pct(mm)} alpha vs {_pct(ma)} for the AI's. Try writing the bear case "
               "before you submit, or use 'Challenge my idea' first.")
    return _finding("mine_vs_ai", title, text + _ci_note(ci), n, mm - ma, ci, tip, abs(mm - ma),
                    {"a_mean": mm, "a_n": len(mine), "b_mean": ma, "b_n": len(ai), "a_label": "Mine",
                     "b_label": "AI", "a_hit_%": hm, "b_hit_%": ha})


def chasing(df, h):
    pre = pd.to_numeric(df.get("pre5_pct", pd.Series(index=df.index, dtype=float)), errors="coerce")
    hot = pre > HOT_PCT
    title = "Chasing recent jumps"
    d = _decisions(df)
    d = d[d["source"].isin(AI_SOURCES) & pre.loc[d.index].notna()]
    dh = hot.loc[d.index]
    appr = d["status"].isin(APPROVED)
    n_hot, n_cold = int(dh.sum()), int((~dh).sum())
    mine = df[(df["source"] == "manual") & pre.notna()]
    ai_all = df[df["source"].isin(AI_SOURCES) & pre.notna()]
    mine_hot = hot.loc[mine.index].mean() * 100 if len(mine) else None
    ai_hot = hot.loc[ai_all.index].mean() * 100 if len(ai_all) else None
    n = n_hot + len(mine)
    if n_hot < MIN_SIDE or n_cold < MIN_SIDE:
        return _finding("chasing", title, f"Collecting data: {n_hot} AI ideas you decided came after a 5-day jump of "
                        f"more than +{HOT_PCT:.0f}% (need {MIN_SIDE}+).", n)
    rate_hot, rate_cold = appr[dh].mean() * 100, appr[~dh].mean() * 100
    al = _alpha(df, h)
    ok = df["status"].isin(APPROVED) | (df["source"] == "manual")
    hot_tr, cold_tr = _vals(al[ok & hot]), _vals(al[ok & ~hot & pre.notna()])
    text = (f"After a 5-day jump of more than +{HOT_PCT:.0f}%, you approved {rate_hot:.0f}% of AI ideas "
            f"(n={n_hot}) vs {rate_cold:.0f}% otherwise (n={n_cold}).")
    if mine_hot is not None and ai_hot is not None:
        text += (f" {mine_hot:.0f}% of your own ideas came right after such a jump, vs {ai_hot:.0f}% of AI ideas.")
    ci, gap, tip = (None, None), None, None
    if len(hot_tr) >= MIN_SIDE and len(cold_tr) >= MIN_SIDE:
        mh, mc = _mean(hot_tr), _mean(cold_tr)
        gap = mh - mc
        ci = cal.bootstrap_diff_ci(hot_tr, cold_tr)
        text += f" Those 'hot' trades averaged {_pct(mh)} {h}-day alpha (n={len(hot_tr)}) vs {_pct(mc)} for the rest."
        text += _ci_note(ci)
        chased = rate_hot > rate_cold + 10 or (mine_hot or 0) > (ai_hot or 0) + 10
        if chased and gap <= -MIN_GAP:
            tip = (f"You say yes more often after a big 5-day jump ({rate_hot:.0f}% vs {rate_cold:.0f}%), and those "
                   f"trades averaged {_pct(mh)} alpha vs {_pct(mc)}. After a jump, wait a day and re-read the thesis.")
    return _finding("chasing", title, text, n, rate_hot - rate_cold, ci, tip,
                    abs(gap) if gap is not None else 0.0,
                    {"rate_hot_%": rate_hot, "rate_cold_%": rate_cold, "alpha_gap": gap, "a_n": n_hot, "b_n": n_cold})


def round_trips(df):
    """Pair executed BUYs with later executed SELLs of the same ticker, first in first out.
    Returns rows of ticker, days held (calendar), return % (sell fill vs buy fill)."""
    ex = df[(df["status"] == "executed") & df["fill_price"].notna() & df["filled_at"].notna()].copy()
    if ex.empty:
        return pd.DataFrame(columns=["ticker", "days_held", "ret_%"])
    ex["t"] = pd.to_datetime(ex["filled_at"], utc=True, format="ISO8601")
    trips = []
    for tk, g in ex.sort_values("t").groupby("ticker"):
        open_buys = []
        for r in g.itertuples():
            if r.action == "BUY":
                open_buys.append(r)
            elif r.action == "SELL" and open_buys:
                b = open_buys.pop(0)
                trips.append({"ticker": tk, "days_held": (r.t - b.t).total_seconds() / 86400,
                              "ret_%": (r.fill_price / b.fill_price - 1) * 100})
    return pd.DataFrame(trips, columns=["ticker", "days_held", "ret_%"])


def holding(df, h=None):
    t = round_trips(df)
    title = "Holding winners vs losers"
    if t.empty:
        return _finding("holding", title, "No closed trades yet (a buy followed by a sell), so holding behaviour "
                                          "can't be measured.", 0)
    w, lo = t[t["ret_%"] > 0], t[t["ret_%"] <= 0]
    n = len(t)
    if len(w) < 3 or len(lo) < 3:
        return _finding("holding", title, f"Collecting data: {len(w)} winning and {len(lo)} losing closed trades "
                        "(need 3+ each).", n)
    dw, dl = w["days_held"].mean(), lo["days_held"].mean()
    text = (f"You held winners {dw:.0f} days on average ({_pct(w['ret_%'].mean())}, n={len(w)}) and losers "
            f"{dl:.0f} days ({_pct(lo['ret_%'].mean())}, n={len(lo)}).")
    ci = cal.bootstrap_diff_ci(lo["days_held"].tolist(), w["days_held"].tolist())
    tip = None
    disposition = dl > dw * 1.25
    if disposition:
        text += (" That is the disposition-effect pattern: selling winners early and holding losers too long.")
        tip = (f"You hold losing trades about {dl / max(dw, 0.1):.1f}x as long as winners ({dl:.0f} vs {dw:.0f} days). "
               "Decide your exit before you buy, and let the stop-loss rule do its job.")
    text += _ci_note(ci) if disposition else ""
    return _finding("holding", title, text, n, dl - dw, ci, tip, (dl - dw) / max(dw, 1.0),
                    {"days_win": dw, "days_loss": dl, "disposition": disposition, "a_n": len(w), "b_n": len(lo)})


def requested_size_pct(df, equity_now=None):
    """Requested position size of my own ideas as % of equity (req_pct, or value / equity at the Risk run)."""
    m = df[df["source"] == "manual"]
    out = []
    for r in m.to_dict("records"):
        eq = r.get("equity_at_idea") or equity_now
        price = r.get("risk_price") or r.get("entry_price")
        pct = None
        if _num(r.get("req_pct")):
            pct = float(r["req_pct"])
        elif _num(r.get("req_value")) and _num(eq):
            pct = float(r["req_value"]) / float(eq) * 100
        elif _num(r.get("req_qty")) and _num(price) and _num(eq):
            pct = float(r["req_qty"]) * float(price) / float(eq) * 100
        if pct is not None:
            out.append({"conviction": int(r["conviction"]), "size_%": pct})
    return pd.DataFrame(out, columns=["conviction", "size_%"])


def _num(v):
    return v is not None and not _isnan(v) and v != 0


def _isnan(v):
    try:
        return math.isnan(v)
    except TypeError:
        return False


def sizing(df, h=None, equity_now=None):
    s = requested_size_pct(df, equity_now)
    n = len(s)
    title = "Sizing discipline"
    if n < 5:
        return _finding("sizing", title, f"Collecting data: {n} of your ideas had a size you chose (need 5+).", n)
    sp = cal.spearman(s["conviction"], s["size_%"])
    avg = s.groupby("conviction")["size_%"].mean()
    by = ", ".join(f"{int(c)}: {v:.1f}%" for c, v in avg.items())
    rho = sp["rho"]
    tip = None
    if rho is not None and sp["p"] is not None and sp["p"] < cal.ALPHA_SIG and rho > 0:
        text = f"Yes: your requested size rises with your conviction (rho {rho:.2f}, n={n})."
    else:
        rtxt = "n/a" if rho is None else f"{rho:.2f}"
        text = f"No clear link between your conviction and the size you ask for (rho {rtxt}, n={n})."
        if n >= cal.MIN_N:
            tip = ("Your requested size doesn't rise with your conviction. Decide size by conviction and risk "
                   "(for example a fixed % per conviction level), not by feel on the day.")
    text += f" Average size by conviction: {by}."
    return _finding("sizing", title, text, n, rho, (None, None), tip, 0.5 if tip else 0.0)


def notes(df, h):
    d = _decisions(df)
    n = len(d)
    title = "Decision notes"
    if n == 0:
        return _finding("notes", title, "No decisions yet.", 0)
    has = d["decision_note"].fillna("").astype(str).str.strip() != ""
    share = has.mean() * 100
    al = _alpha(d, h)
    a, b = _vals(al[has]), _vals(al[~has])
    text = f"You wrote a note on {share:.0f}% of decisions (n={n})."
    ci, gap = (None, None), None
    if len(a) >= MIN_SIDE and len(b) >= MIN_SIDE:
        gap = _mean(a) - _mean(b)
        ci = cal.bootstrap_diff_ci(a, b)
        text += (f" Decisions with a note averaged {_pct(_mean(a))} {h}-day alpha (n={len(a)}) vs "
                 f"{_pct(_mean(b))} without (n={len(b)})." + _ci_note(ci))
    tip = None
    if share < 80 and n >= cal.MIN_N:
        tip = (f"You wrote a reason on {share:.0f}% of decisions. A one-line note on every decision is what lets "
               "you learn from them later.")
    return _finding("notes", title, text, n, share, ci, tip, (100 - share) / 100 + (abs(gap) if gap else 0) / 10)


def findings(df, h=20, equity_now=None):
    """Every coach finding for one horizon, in display order."""
    if df is None or df.empty:
        return []
    return [approval_value(df, h), overrides(df, h), mine_vs_ai(df, h), chasing(df, h), holding(df, h),
            sizing(df, h, equity_now), notes(df, h)]


_CONF_RANK = {"low": 0, "medium": 1, "high": 2}


def tips(items, calibration=None, k=3):
    """The k strongest findings (enough data, with a tip) as coach tips. Education, not advice.
    `calibration` = {source label: {"summary": ...}} for one horizon: adds an overconfidence tip on MY ideas."""
    cands = [f for f in items if f.get("tip") and f["confidence"] != "low"
             and not (f["key"] in ("approval", "override", "mine_vs_ai") and abs(f.get("value") or 0) < MIN_GAP)]
    if calibration:
        s = calibration.get("My ideas", {}).get("summary", {})
        lv = calibration.get("My ideas", {}).get("levels")
        if s.get("overconfident") and lv is not None:
            top = lv[lv["conviction"] == 5].iloc[0]
            if top["n"] >= cal.MIN_N:
                cands.append({"key": "overconfidence", "confidence": confidence(int(top["n"])),
                              "lesson": LESSONS["overconfidence"], "strength": 1.0, "n": int(top["n"]),
                              "tip": (f"Your own 5/5 ideas hit {top['hit_rate_%']:.0f}% vs the "
                                      f"{cal.IMPLIED[5] * 100:.0f}% that conviction implies. Treat a 5 as a 4 "
                                      "until your record says otherwise.")})
    cands.sort(key=lambda f: (_CONF_RANK[f["confidence"]], f.get("strength", 0)), reverse=True)
    return [{"key": f["key"], "tip": f["tip"], "lesson": f.get("lesson"), "confidence": f["confidence"], "n": f["n"]}
            for f in cands[:k]]
