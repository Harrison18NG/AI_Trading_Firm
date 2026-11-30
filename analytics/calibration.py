"""Is the AI's conviction meaningful, or overconfident? Pure functions (numpy + stdlib), no AI, fully reproducible.

Input: one row per idea with `source`, `conviction` (1-5) and `alpha_<h>` (% vs SPY after h trading days;
NaN/None = too young for that horizon, so it is left out, never counted as a miss). A hit = alpha > 0.

Stats: Wilson interval for hit rates, seeded bootstrap for mean alpha (both 90%), Spearman rank correlation
between conviction and alpha, and a Brier score of the implied probabilities vs an 'always 50%' baseline.
Verdicts are only given when a group has at least MIN_N ideas.
"""
import math

import numpy as np
import pandas as pd

MIN_N = 20             # below this, a group is "collecting data"
Z90 = 1.6448536        # two-sided 90% normal quantile
ALPHA_SIG = 0.10       # p-value threshold matching the 90% intervals
BASELINE_BRIER = 0.25  # Brier score of always saying 50%

# Conviction -> the probability of beating SPY that the conviction implies. Keep this the only copy.
IMPLIED = {1: 0.45, 2: 0.50, 3: 0.55, 4: 0.62, 5: 0.70}

# Display name -> ideas.source values. Stop-loss sells are rule-driven (always conviction 5), so excluded.
SOURCES = {
    "All AI": ("research", "analyst", "debate", "playbook"),
    "Research": ("research",),
    "Analyst quick": ("analyst",),
    "Analyst debate": ("debate",),
    "Daily pick": ("playbook",),
    "My ideas": ("manual",),
}


# --------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------
def wilson(k, n, z=Z90):
    """Wilson score interval for k successes out of n. Returns (low, high) as fractions; (None, None) if n == 0."""
    if not n:
        return None, None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def bootstrap_mean_ci(x, seed=7, n_boot=2000, level=0.90):
    """Percentile bootstrap interval for the mean (seeded, so the same data always gives the same interval)."""
    x = np.asarray([v for v in x if v is not None and not _isnan(v)], dtype=float)
    if len(x) == 0:
        return None, None
    if len(x) == 1:
        return float(x[0]), float(x[0])
    rng = np.random.default_rng(seed)
    means = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(axis=1)
    lo, hi = np.quantile(means, [(1 - level) / 2, 1 - (1 - level) / 2])
    return float(lo), float(hi)


def bootstrap_diff_ci(a, b, seed=7, n_boot=2000, level=0.90):
    """Bootstrap interval for mean(a) - mean(b), resampling each group independently."""
    a = np.asarray([v for v in a if v is not None and not _isnan(v)], dtype=float)
    b = np.asarray([v for v in b if v is not None and not _isnan(v)], dtype=float)
    if len(a) == 0 or len(b) == 0:
        return None, None
    rng = np.random.default_rng(seed)
    d = rng.choice(a, size=(n_boot, len(a))).mean(axis=1) - rng.choice(b, size=(n_boot, len(b))).mean(axis=1)
    lo, hi = np.quantile(d, [(1 - level) / 2, 1 - (1 - level) / 2])
    return float(lo), float(hi)


def _isnan(v):
    try:
        return math.isnan(v)
    except TypeError:
        return False


def _betacf(a, b, x, max_iter=300, eps=3e-14):
    """Continued fraction for the incomplete beta function (modified Lentz)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < eps:
            break
    return h


def betainc(a, b, x):
    """Regularised incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def t_two_sided_p(t, df):
    """Two-sided p-value of a Student t statistic."""
    if df <= 0:
        return None
    return betainc(df / 2, 0.5, df / (df + t * t))


def spearman(x, y):
    """Spearman rank correlation (average ranks for ties) with a t-approximation p-value.
    Returns {"rho", "p", "n"}; rho/p are None when n < 3 or a variable is constant."""
    s = pd.DataFrame({"x": list(x), "y": list(y)}).dropna()
    n = len(s)
    out = {"rho": None, "p": None, "n": n}
    if n < 3:
        return out
    rx, ry = s["x"].rank(method="average"), s["y"].rank(method="average")
    if rx.std() == 0 or ry.std() == 0:
        return out
    rho = float(np.corrcoef(rx, ry)[0, 1])
    if abs(rho) >= 1 - 1e-12:
        return {"rho": round(rho, 4), "p": 0.0, "n": n}
    t = rho * math.sqrt((n - 2) / (1 - rho * rho))
    return {"rho": rho, "p": t_two_sided_p(t, n - 2), "n": n}


def brier(probs, hits):
    """Mean squared error of probability forecasts vs 0/1 outcomes, and the skill vs always saying 50%."""
    p = np.asarray(list(probs), dtype=float)
    o = np.asarray(list(hits), dtype=float)
    if len(p) == 0:
        return {"brier": None, "baseline": BASELINE_BRIER, "skill": None}
    b = float(np.mean((p - o) ** 2))
    return {"brier": b, "baseline": BASELINE_BRIER, "skill": 1 - b / BASELINE_BRIER}


# --------------------------------------------------------------------------
# Calibration tables
# --------------------------------------------------------------------------
def outcomes(df, sources, horizon):
    """Ideas from these sources that are old enough for the horizon: columns conviction, alpha, hit, implied."""
    col = f"alpha_{horizon}"
    if df is None or df.empty or col not in df:
        return pd.DataFrame(columns=["conviction", "alpha", "hit", "implied"])
    s = df[df["source"].isin(sources)]
    s = s[pd.to_numeric(s[col], errors="coerce").notna() & s["conviction"].isin(list(IMPLIED))]
    out = pd.DataFrame({"conviction": s["conviction"].astype(int).values,
                        "alpha": pd.to_numeric(s[col]).astype(float).values})
    out["hit"] = (out["alpha"] > 0).astype(int)
    out["implied"] = out["conviction"].map(IMPLIED)
    return out


def by_conviction(o, seed=7):
    """One row per conviction level 1-5: n, hit rate + Wilson 90% CI, mean alpha + bootstrap 90% CI, implied."""
    rows = []
    for c, implied in IMPLIED.items():
        g = o[o["conviction"] == c] if not o.empty else o
        n, k = len(g), int(g["hit"].sum()) if len(g) else 0
        lo, hi = wilson(k, n)
        alo, ahi = bootstrap_mean_ci(g["alpha"].tolist(), seed=seed + c) if n else (None, None)
        rows.append({"conviction": c, "n": n, "implied_%": implied * 100,
                     "hit_rate_%": k / n * 100 if n else None,
                     "hit_lo_%": None if lo is None else lo * 100, "hit_hi_%": None if hi is None else hi * 100,
                     "avg_alpha_%": float(g["alpha"].mean()) if n else None, "alpha_lo_%": alo, "alpha_hi_%": ahi})
    return pd.DataFrame(rows)


def summary(o, levels=None):
    """Spearman, Brier and a plain-English verdict for one group (source x horizon)."""
    n = len(o)
    sp = spearman(o["conviction"], o["alpha"]) if n else {"rho": None, "p": None, "n": 0}
    br = brier(o["implied"], o["hit"]) if n else brier([], [])
    hit = float(o["hit"].mean()) if n else None
    implied = float(o["implied"].mean()) if n else None
    out = {"n": n, "rho": sp["rho"], "p": sp["p"], **br, "hit_rate_%": None if hit is None else hit * 100,
           "implied_%": None if implied is None else implied * 100}
    out.update(verdict(o, sp, br, levels))
    return out


def verdict(o, sp, br, levels=None):
    """{"kind", "verdict"}: kind is collecting / informative / inverse / uninformative, plus overconfident flags."""
    n = len(o)
    if n < MIN_N:
        return {"kind": "collecting", "overconfident": False, "verdict": f"Collecting data ({n}/{MIN_N})."}
    rho, p = sp["rho"], sp["p"]
    rtxt = "n/a" if rho is None else f"{rho:.2f}"
    ptxt = "" if p is None else f", p {p:.2f}"
    if rho is not None and p is not None and p < ALPHA_SIG and rho > 0:
        kind, part1 = "informative", f"Higher conviction does beat lower conviction (rho {rtxt}{ptxt}, n={n})."
    elif rho is not None and p is not None and p < ALPHA_SIG and rho < 0:
        kind, part1 = "inverse", f"Higher conviction did WORSE than lower conviction (rho {rtxt}{ptxt}, n={n})."
    elif n < 50:
        kind, part1 = "uninformative", f"Conviction is not yet informative (rho {rtxt}, n={n}, too few to tell)."
    else:
        kind, part1 = "uninformative", f"Conviction is not informative so far (rho {rtxt}{ptxt}, n={n})."

    if levels is None:
        levels = by_conviction(o)
    top = levels[levels["conviction"] == 5].iloc[0]
    over, part2 = False, ""
    if top["n"] >= MIN_N and top["hit_hi_%"] is not None and top["hit_hi_%"] < IMPLIED[5] * 100:
        over = True
        part2 = (f" Overconfident: 5/5 ideas hit {top['hit_rate_%']:.0f}% vs {IMPLIED[5] * 100:.0f}% implied "
                 f"(n={int(top['n'])}).")
    elif br["skill"] is not None and br["skill"] < 0:
        over = (o["implied"].mean() > o["hit"].mean())
        part2 = (f" {'Overconfident overall' if over else 'Poorly calibrated'}: Brier {br['brier']:.3f} is worse than "
                 f"always saying 50% ({BASELINE_BRIER:.2f}).")
    elif br["skill"] is not None:
        part2 = f" Calibration beats always saying 50% (Brier {br['brier']:.3f} vs {BASELINE_BRIER:.2f})."
    return {"kind": kind, "overconfident": bool(over), "verdict": part1 + part2}


def calibrate(df, horizons=(5, 20, 60), sources=None, seed=7):
    """{horizon: {source label: {"levels": DataFrame, "summary": dict}}} for every source and horizon."""
    out = {}
    for h in horizons:
        out[h] = {}
        for label, srcs in (sources or SOURCES).items():
            o = outcomes(df, srcs, h)
            levels = by_conviction(o, seed=seed)
            out[h][label] = {"levels": levels, "summary": summary(o, levels)}
    return out
