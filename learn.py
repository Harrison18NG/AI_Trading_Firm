"""Learning space: lessons, quizzes, glossary, missions and progress.

Content lives in learn/ as plain files you can edit without touching code:
  learn/lessons/<id>.md   front-matter (id, title, level, minutes, module, prerequisites, glossary_terms,
                          optional try_it) + Markdown body + a final ```quiz JSON block
  learn/glossary.json     terms (definition, why it matters, example, good/bad guidance, related lesson)
  learn/missions.json     paper-trading missions, each checked from the database by a known check type

Progress is stored in SQLite (lesson_progress, quiz_attempts, app_settings, note_comments).
Everything here is general education, not financial advice.
"""
import json
import re
from datetime import date, datetime, timedelta, timezone

import config
import db

LEARN_DIR = config.BASE_DIR / "learn"
LESSONS_DIR = LEARN_DIR / "lessons"

MODULES = {
    "M1": "Market basics", "M2": "Reading a stock", "M3": "Reading charts", "M4": "Risk and money management",
    "M5": "The market around you", "M6": "Investor psychology", "M7": "Using this app",
}
REQUIRED = ("id", "title", "level", "minutes", "module", "prerequisites", "glossary_terms")
LEVELS = ("beginner", "intermediate")
PASS_MARK = 0.7   # share of quiz answers needed to pass (and complete the lesson)

DISCLAIMER = ("General information only, not financial advice. Consider your own situation "
              "or speak to a licensed adviser.")

# Shared by the tutor and "Explain this" prompts (tests check it is present in both).
EDU_GUARDRAIL = """EDUCATION ONLY. You explain general concepts to a beginner using a paper-trading (practice) app.
- Never tell the user what they personally should buy, sell or hold, and never say a trade is a good or bad idea for them.
- Never predict prices or promise returns. No guarantees. Be balanced about risk; mention that losses are possible.
- Encourage diversification, position sizing and risk awareness where relevant.
- If asked for personal advice, say you can't give it and suggest a licensed adviser, then explain the general concept.
- Plain English, short sentences, no hype."""


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
def _value(raw):
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        return [x.strip().strip("'\"") for x in inner.split(",") if x.strip()] if inner else []
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    return raw.strip("'\"")


def parse_front_matter(text):
    """'---\\nkey: value\\n---\\nbody' -> (meta dict, body). Lists use [a, b] syntax."""
    text = text.lstrip("﻿")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.strip().startswith("#"):
            k, v = line.split(":", 1)
            meta[k.strip()] = _value(v)
    return meta, m.group(2)


QUIZ_RE = re.compile(r"```quiz\s*\n(.*?)\n```\s*$", re.DOTALL)


def split_quiz(body):
    """Body without the final ```quiz block, and the quiz (list of questions). Bad JSON -> quiz None."""
    m = QUIZ_RE.search(body)
    if not m:
        return body.rstrip(), []
    try:
        quiz = json.loads(m.group(1))
    except json.JSONDecodeError:
        quiz = None
    return body[:m.start()].rstrip(), quiz


def sections(body):
    """[(heading, text)] split on '## ' headings (the intro before the first heading is 'Introduction')."""
    out, head, buf = [], "Introduction", []
    for line in body.splitlines():
        if line.startswith("## "):
            if "".join(buf).strip():
                out.append((head, "\n".join(buf).strip()))
            head, buf = line[3:].strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        out.append((head, "\n".join(buf).strip()))
    return out


def parse_try_it(value):
    """'Workspace|SPY|Technicals' -> {"page": "Workspace", "ticker": "SPY", "tab": "Technicals"}; '' -> None."""
    if not value:
        return None
    parts = [p.strip() for p in str(value).split("|")]
    return {"page": parts[0], "ticker": (parts[1] or None) if len(parts) > 1 else None,
            "tab": (parts[2] or None) if len(parts) > 2 else None}


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def load_lessons(directory=None):
    """All lessons, in path order (module, then the number in the id)."""
    out = []
    for path in sorted((directory or LESSONS_DIR).glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        body, quiz = split_quiz(body)
        out.append({**meta, "body": body, "quiz": quiz, "sections": sections(body), "file": path.name,
                    "try_it": parse_try_it(meta.get("try_it")),
                    "prerequisites": meta.get("prerequisites") or [],
                    "glossary_terms": meta.get("glossary_terms") or []})
    return out


def lesson_map(lessons):
    return {lesson["id"]: lesson for lesson in lessons}


def load_glossary(path=None):
    try:
        data = json.loads((path or LEARN_DIR / "glossary.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load_missions(path=None):
    try:
        data = json.loads((path or LEARN_DIR / "missions.json").read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


# --------------------------------------------------------------------------
# Validation (used by tests; the app shows problems on the Learn hub instead of crashing)
# --------------------------------------------------------------------------
GLOSSARY_FIELDS = ("term", "plain", "definition", "why", "example", "good_bad", "lesson")
MISSION_FIELDS = ("id", "title", "description", "lesson", "check", "badge")
TRY_IT_PAGES = ("Morning brief", "Market pulse", "Watchlist", "Workspace", "Approvals", "Portfolio", "Performance",
                "Reports", "Ideas log", "Settings", "Glossary", "Ask the tutor", "Missions")


def validate(lessons, glossary, missions):
    problems = []
    ids = [lesson.get("id") for lesson in lessons]
    known = set(ids)
    for lesson in lessons:
        name = lesson.get("id") or lesson["file"]
        for f in REQUIRED:
            if f not in lesson or lesson[f] in (None, ""):
                problems.append(f"{name}: missing '{f}'")
        if lesson.get("module") not in MODULES:
            problems.append(f"{name}: unknown module {lesson.get('module')!r}")
        if lesson.get("level") not in LEVELS:
            problems.append(f"{name}: level must be one of {LEVELS}")
        if not isinstance(lesson.get("minutes"), int) or not 2 <= lesson["minutes"] <= 15:
            problems.append(f"{name}: minutes should be a number between 2 and 15")
        if lesson.get("file") and name and not lesson["file"].startswith(str(name)):
            problems.append(f"{name}: file name should start with the id")
        for p in lesson.get("prerequisites", []):
            if p not in known:
                problems.append(f"{name}: prerequisite {p!r} doesn't exist")
        for t in lesson.get("glossary_terms", []):
            if t not in glossary:
                problems.append(f"{name}: glossary term {t!r} isn't in glossary.json")
        if "Key takeaways" not in lesson.get("body", ""):
            problems.append(f"{name}: no 'Key takeaways' section")
        ti = lesson.get("try_it")
        if ti and ti["page"] not in TRY_IT_PAGES:
            problems.append(f"{name}: try_it page {ti['page']!r} isn't a page")
        quiz = lesson.get("quiz")
        if quiz is None:
            problems.append(f"{name}: quiz block is not valid JSON")
            continue
        if not 3 <= len(quiz) <= 5:
            problems.append(f"{name}: quiz should have 3-5 questions (has {len(quiz)})")
        for i, q in enumerate(quiz, 1):
            opts = q.get("options") or []
            correct = [o for o in opts if o.get("correct") is True]
            if not q.get("question"):
                problems.append(f"{name} Q{i}: no question text")
            if len(opts) < 2:
                problems.append(f"{name} Q{i}: needs 2+ options")
            if len(correct) != 1:
                problems.append(f"{name} Q{i}: needs exactly one correct answer (has {len(correct)})")
            for o in opts:
                if not o.get("text") or not o.get("why"):
                    problems.append(f"{name} Q{i}: every option needs 'text' and an explanation 'why'")
    if len(ids) != len(known):
        problems.append("duplicate lesson ids")
    for key, g in glossary.items():
        for f in GLOSSARY_FIELDS:
            if not g.get(f):
                problems.append(f"glossary {key}: missing '{f}'")
        if g.get("lesson") and g["lesson"] not in known:
            problems.append(f"glossary {key}: lesson {g['lesson']!r} doesn't exist")
    for m in missions:
        for f in MISSION_FIELDS:
            if not m.get(f):
                problems.append(f"mission {m.get('id')}: missing '{f}'")
        if m.get("lesson") and m["lesson"] not in known:
            problems.append(f"mission {m.get('id')}: lesson {m['lesson']!r} doesn't exist")
        if (m.get("check") or {}).get("type") not in CHECKS:
            problems.append(f"mission {m.get('id')}: unknown check type")
    return problems


# --------------------------------------------------------------------------
# Glossary helpers
# --------------------------------------------------------------------------
def term_text(entry, short=False):
    """Tooltip text for a glossary entry."""
    if not entry:
        return None
    if short:
        return entry["definition"]
    return f"{entry['definition']}\n\nWhy it matters: {entry['why']}\n\nGood or bad? {entry['good_bad']}"


def search_glossary(glossary, query):
    q = (query or "").lower().strip()
    if not q:
        return sorted(glossary.items(), key=lambda kv: kv[1]["term"].lower())
    hits = []
    for k, g in glossary.items():
        hay = " ".join([g["term"], g.get("plain", ""), " ".join(g.get("aliases", [])), g["definition"]]).lower()
        if q in hay:
            score = 0 if q in g["term"].lower() or q in " ".join(g.get("aliases", [])).lower() else 1
            hits.append((score, g["term"].lower(), k, g))
    return [(k, g) for _, _, k, g in sorted(hits)]


# --------------------------------------------------------------------------
# Progress (SQLite)
# --------------------------------------------------------------------------
def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_setting(key, default=None):
    row = db.connect().execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
    return default if row is None else row["value"]


def set_setting(key, value):
    conn = db.connect()
    conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (key, None if value is None else str(value)))
    conn.commit()


def mark_opened(lesson_id):
    conn = db.connect()
    now = _now()
    conn.execute("INSERT INTO lesson_progress (lesson_id, opened_at, last_seen_at) VALUES (?, ?, ?) "
                 "ON CONFLICT(lesson_id) DO UPDATE SET last_seen_at=excluded.last_seen_at", (lesson_id, now, now))
    conn.commit()


def mark_completed(lesson_id):
    conn = db.connect()
    now = _now()
    conn.execute("INSERT INTO lesson_progress (lesson_id, opened_at, last_seen_at, completed_at) VALUES (?, ?, ?, ?) "
                 "ON CONFLICT(lesson_id) DO UPDATE SET last_seen_at=excluded.last_seen_at, "
                 "completed_at=COALESCE(lesson_progress.completed_at, excluded.completed_at)", (lesson_id, now, now, now))
    conn.commit()


def score_quiz(quiz, answers):
    """answers: chosen option index per question (None = unanswered). Returns (score, total)."""
    score = 0
    for q, a in zip(quiz, answers):
        opts = q.get("options") or []
        if a is not None and 0 <= a < len(opts) and opts[a].get("correct") is True:
            score += 1
    return score, len(quiz)


def record_quiz(lesson_id, quiz, answers):
    """Save an attempt; a pass (>= PASS_MARK) completes the lesson. Returns (score, total, passed)."""
    score, total = score_quiz(quiz, answers)
    conn = db.connect()
    conn.execute("INSERT INTO quiz_attempts (lesson_id, taken_at, score, total, answers) VALUES (?, ?, ?, ?, ?)",
                 (lesson_id, _now(), score, total, json.dumps(answers)))
    conn.commit()
    passed = total > 0 and score / total >= PASS_MARK
    if passed:
        mark_completed(lesson_id)
    return score, total, passed


def progress():
    """{lesson_id: {opened_at, last_seen_at, completed_at, best_score, best_total, attempts}}"""
    conn = db.connect()
    out = {r["lesson_id"]: dict(r) for r in conn.execute("SELECT * FROM lesson_progress")}
    for r in conn.execute("SELECT lesson_id, MAX(CAST(score AS REAL) / total) AS best, COUNT(*) AS n, "
                          "MAX(score) AS best_score, MAX(total) AS best_total FROM quiz_attempts GROUP BY lesson_id"):
        out.setdefault(r["lesson_id"], {"lesson_id": r["lesson_id"]})
        out[r["lesson_id"]].update(best=r["best"], attempts=r["n"], best_score=r["best_score"], best_total=r["best_total"])
    return out


def activity_days():
    conn = db.connect()
    days = set()
    for col, table in (("last_seen_at", "lesson_progress"), ("completed_at", "lesson_progress"),
                       ("opened_at", "lesson_progress"), ("taken_at", "quiz_attempts")):
        for r in conn.execute(f"SELECT {col} AS t FROM {table} WHERE {col} IS NOT NULL"):
            days.add(r["t"][:10])
    return days


def streak(days=None, today=None):
    """Consecutive days with learning activity, ending today (or yesterday, so it isn't lost before you start)."""
    days = activity_days() if days is None else set(days)
    d = today or date.today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    n = 0
    while d.isoformat() in days:
        n += 1
        d -= timedelta(days=1)
    return n


def module_progress(lessons, prog):
    """{module: (completed, total)} in MODULES order."""
    out = {m: [0, 0] for m in MODULES}
    for lesson in lessons:
        if lesson.get("module") in out:
            out[lesson["module"]][1] += 1
            if (prog.get(lesson["id"]) or {}).get("completed_at"):
                out[lesson["module"]][0] += 1
    return {m: tuple(v) for m, v in out.items() if v[1]}


def is_unlocked(lesson, prog):
    return all((prog.get(p) or {}).get("completed_at") for p in lesson.get("prerequisites", []))


def next_lesson(lessons, prog):
    """First lesson in path order that isn't completed and whose prerequisites are done (else the first not done)."""
    todo = [lesson for lesson in lessons if not (prog.get(lesson["id"]) or {}).get("completed_at")]
    for lesson in todo:
        if is_unlocked(lesson, prog):
            return lesson
    return todo[0] if todo else None


def continue_lesson(lessons, prog):
    """The most recently opened lesson that isn't finished yet (None if nothing in progress)."""
    by_id = lesson_map(lessons)
    open_ = [p for lid, p in prog.items() if lid in by_id and p.get("last_seen_at") and not p.get("completed_at")]
    if not open_:
        return None
    return by_id[max(open_, key=lambda p: p["last_seen_at"])["lesson_id"]]


def save_note_comment(run_id, comment):
    if not (comment or "").strip():
        raise ValueError("Write a sentence or two first.")
    conn = db.connect()
    conn.execute("INSERT INTO note_comments (run_id, created_at, comment) VALUES (?, ?, ?)",
                 (run_id, _now(), comment.strip()))
    conn.commit()


def note_comments(run_id):
    return [dict(r) for r in db.connect().execute(
        "SELECT * FROM note_comments WHERE run_id=? ORDER BY id", (run_id,))]


# --------------------------------------------------------------------------
# Missions: each check type reads the database (never places or approves anything)
# --------------------------------------------------------------------------
def _count(sql, params=()):
    return db.connect().execute(sql, params).fetchone()[0] or 0


def _check_watchlist_sectors(chk, mock, profile_fn=None, watchlist=None, **_):
    import company_data

    profile_fn = profile_fn or (lambda t: company_data.get_profile(t, mock))
    sectors = set()
    for t in (config.watchlist() if watchlist is None else watchlist):
        try:
            s = (profile_fn(t) or {}).get("sector")
        except Exception:
            s = None
        if s:
            sectors.add(s)
    need = chk.get("min", 3)
    return {"done": len(sectors) >= need, "progress": min(len(sectors), need), "target": need,
            "detail": ", ".join(sorted(sectors)) or "no sectors found"}


def _check_note_comment(chk, mock, **_):
    n = _count("SELECT COUNT(*) FROM note_comments c JOIN runs r ON r.id=c.run_id "
               "WHERE r.agent IN ('analyst', 'debate') AND r.mock=?", (int(mock),))
    return {"done": n >= 1, "progress": min(n, 1), "target": 1}


def _check_small_own_idea(chk, mock, **_):
    lim = chk.get("max_pct", 2)
    n = _count("SELECT COUNT(*) FROM ideas i JOIN runs r ON r.id=i.run_id WHERE i.source='manual' AND r.mock=? "
               "AND ((i.req_pct IS NOT NULL AND i.req_pct <= ?) OR (i.target_pct IS NOT NULL AND i.target_pct > 0 "
               "AND i.target_pct <= ?))", (int(mock), lim, lim))
    return {"done": n >= 1, "progress": min(n, 1), "target": 1}


def _check_decision_with_note(chk, mock, **_):
    status = chk.get("status", "rejected")
    statuses = ("approved", "submitted", "executed", "failed") if status == "approved" else ("rejected",)
    marks = ",".join("?" * len(statuses))
    n = _count(f"SELECT COUNT(*) FROM ideas i JOIN runs r ON r.id=i.run_id WHERE r.mock=? AND i.status IN ({marks}) "
               "AND TRIM(COALESCE(i.decision_note, '')) != ''", (int(mock), *statuses))
    return {"done": n >= 1, "progress": min(n, 1), "target": 1}


def _check_agent_run(chk, mock, **_):
    agent = chk.get("agent", "debate")
    sql = "SELECT COUNT(*) FROM runs WHERE agent=? AND mock=?"
    params = [agent, int(mock)]
    if chk.get("period"):
        sql += " AND json_extract(raw_output, '$.period') = ?"
        params.append(chk["period"])
    n = _count(sql, params)
    return {"done": n >= 1, "progress": min(n, 1), "target": 1}


def _check_quizzes_passed(chk, mock, **_):
    need = chk.get("min", 3)
    n = _count("SELECT COUNT(DISTINCT lesson_id) FROM quiz_attempts WHERE CAST(score AS REAL) / total >= ?",
               (PASS_MARK,))
    return {"done": n >= need, "progress": min(n, need), "target": need}


def _check_module_complete(chk, mock, lessons=None, **_):
    lessons = lessons if lessons is not None else load_lessons()
    ids = [lesson["id"] for lesson in lessons if lesson.get("module") == chk.get("module", "M1")]
    prog = progress()
    done = sum(1 for i in ids if (prog.get(i) or {}).get("completed_at"))
    return {"done": bool(ids) and done == len(ids), "progress": done, "target": len(ids)}


CHECKS = {
    "watchlist_sectors": _check_watchlist_sectors, "note_comment": _check_note_comment,
    "small_own_idea": _check_small_own_idea, "decision_with_note": _check_decision_with_note,
    "agent_run": _check_agent_run, "quizzes_passed": _check_quizzes_passed, "module_complete": _check_module_complete,
}


def mission_status(missions, mock=False, **kwargs):
    """Each mission with {done, progress, target, detail}. A failing check shows as not done, never an error."""
    out = []
    for m in missions:
        fn = CHECKS.get((m.get("check") or {}).get("type"))
        try:
            st = fn(m["check"], mock, **kwargs) if fn else {"done": False, "progress": 0, "target": 1}
        except Exception as e:   # e.g. profiles unavailable
            st = {"done": False, "progress": 0, "target": 1, "detail": f"couldn't check ({type(e).__name__})"}
        out.append({**m, **st})
    return out
