"""Compare an 'Ask your data' answer with the expected result (used by tools/eval_ask.py and the tests).

Answers are compared by VALUES, not column names (the model names columns its own way), with a small
numeric tolerance for rounding. Match modes (per question in tests/eval_ask.jsonl):
  scalar    the single expected value appears in the answer's first row
  set       same rows, any order; every expected column maps to an answer column (extra columns allowed)
  ordered   like set, but row order must match
  top       the answer's first N rows match the N expected rows (the model may return more rows)
  contains  every expected number appears somewhere in the answer (layout-free; for comparisons)
"""
import itertools
import math

import pandas as pd

ABS_TOL, REL_TOL = 0.006, 1e-4


def _norm(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, (bool, int, float)) and not isinstance(v, bool):
        return float(v)
    try:   # numeric text (e.g. '12.5')
        return float(str(v).strip().rstrip("%"))
    except ValueError:
        return str(v).strip().lower()


def same(a, b):
    a, b = _norm(a), _norm(b)
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=REL_TOL, abs_tol=ABS_TOL)
    return a == b


def _key(v):
    v = _norm(v)
    return (0, round(v, 2)) if isinstance(v, float) else (1, str(v))


def _cols(df):
    return [list(df.iloc[:, j]) for j in range(df.shape[1])]


def _rows_equal(exp_rows, act_rows, ordered):
    if len(exp_rows) != len(act_rows):
        return False
    if not ordered:
        exp_rows = sorted(exp_rows, key=lambda r: [_key(v) for v in r])
        act_rows = sorted(act_rows, key=lambda r: [_key(v) for v in r])
    return all(all(same(a, b) for a, b in zip(er, ar)) for er, ar in zip(exp_rows, act_rows))


def _match_columns(expected, actual, ordered):
    """Try every mapping of expected columns to distinct actual columns (small results only)."""
    e_cols, a_cols = _cols(expected), _cols(actual)
    if len(a_cols) < len(e_cols) or len(expected) != len(actual):
        return False
    exp_rows = [list(r) for r in zip(*e_cols)] if e_cols else []
    for combo in itertools.permutations(range(len(a_cols)), len(e_cols)):
        act_rows = [list(r) for r in zip(*[a_cols[j] for j in combo])]
        if _rows_equal(exp_rows, act_rows, ordered):
            return True
    return False


def _numbers(df):
    out = []
    for v in df.to_numpy().ravel().tolist():
        n = _norm(v)
        if isinstance(n, float):
            out.append(n)
    return out


def compare(expected: pd.DataFrame, actual: pd.DataFrame, mode="set"):
    """(ok, reason)."""
    if actual is None or actual.empty:
        return (expected.empty, "no rows returned" if not expected.empty else "")
    if mode == "scalar":
        want = expected.iloc[0, 0]
        ok = any(same(want, v) for v in actual.iloc[0].tolist())
        return ok, "" if ok else f"expected {want!r} in the first row, got {actual.iloc[0].tolist()}"
    if mode == "contains":
        have = _numbers(actual)
        missing = [w for w in _numbers(expected) if not any(same(w, h) for h in have)]
        return not missing, "" if not missing else f"missing values {missing}"
    if mode == "top":
        n = len(expected)
        ok = _match_columns(expected, actual.head(n), ordered=True)
        return ok, "" if ok else f"top {n} row(s) differ: got {actual.head(n).values.tolist()}"
    ordered = mode == "ordered"
    if len(expected) != len(actual):
        return False, f"expected {len(expected)} rows, got {len(actual)}"
    ok = _match_columns(expected, actual, ordered)
    return ok, "" if ok else "values differ"
