"""Learning space pages: Learn hub, Lesson (with quiz), Glossary, Ask the tutor, Missions, and the welcome tour.

Display only. Content comes from learn/ (lessons, glossary, missions) via learn.py; AI calls go through
services.py (tutor_answer). Everything here is general education, not financial advice.
"""
import pandas as pd
import streamlit as st

import learn
import services as svc
from ui import common
from ui import theme as T

MODULE_ICON = {"M1": ":material/storefront:", "M2": ":material/receipt_long:", "M3": ":material/candlestick_chart:",
               "M4": ":material/shield:", "M5": ":material/public:", "M6": ":material/psychology:",
               "M7": ":material/smart_toy:"}


def _open_lesson(lesson_id):
    st.session_state["lesson_id"] = lesson_id
    st.switch_page(common.PAGES["Lesson"], query_params={"id": lesson_id})


def _try_it(ti, key):
    """'Try it in the app': open the matching page (and Workspace ticker/tab)."""
    if not ti or ti["page"] not in common.PAGES:
        return
    label = f"Try it in the app: {ti['page']}" + (f" · {ti['ticker']}" if ti.get("ticker") else "") + \
            (f" · {ti['tab']}" if ti.get("tab") else "")
    if st.button(label, icon=":material/play_circle:", key=key, type="primary"):
        if ti["page"] == "Workspace":
            from ui import workspace

            if ti.get("ticker"):
                st.session_state["ws_ticker"] = st.session_state["ws_select"] = ti["ticker"]
            if ti.get("tab") in workspace.TAB_LABELS:
                st.session_state["ws_tabs"] = workspace.TAB_LABELS[ti["tab"]]
        st.switch_page(common.PAGES[ti["page"]])


# --------------------------------------------------------------------------
# Learn hub
# --------------------------------------------------------------------------
def hub():
    T.apply()
    lessons = common.lessons()
    prog = learn.progress()
    common.page_intro("Learn", "A step-by-step course from 'what is a stock?' to reading this app's AI notes. "
                               "Each lesson takes about 5 minutes and ends with a short quiz.", "m1-01-what-is-a-stock")
    T.page_header("Learn", "Trading and investing basics in plain English, then practise with paper money.")
    common.disclaimer()
    problems = learn.validate(lessons, common.glossary(), common.missions())
    if problems:
        with st.expander(f"{len(problems)} content problem(s) found in learn/ (check the files)", icon=":material/warning:"):
            st.write(problems)

    done = sum(1 for x in lessons if (prog.get(x["id"]) or {}).get("completed_at"))
    passed = sum(1 for p in prog.values() if (p.get("best") or 0) >= learn.PASS_MARK)
    ms = learn.mission_status(common.missions(), common.is_mock(), lessons=lessons)
    c = st.columns(4)
    with c[0]:
        T.kpi_card("Lessons completed", f"{done} / {len(lessons)}", sub=f"{done / max(len(lessons), 1) * 100:.0f}% of the path")
    with c[1]:
        T.kpi_card("Quizzes passed", str(passed), sub=f"pass mark {learn.PASS_MARK:.0%}")
    with c[2]:
        s = learn.streak()
        T.kpi_card("Learning streak", f"{s} day{'s' if s != 1 else ''}", sub="days in a row with a lesson or quiz")
    with c[3]:
        T.kpi_card("Missions", f"{sum(m['done'] for m in ms)} / {len(ms)}", sub="practice tasks with paper money")

    cont, nxt = learn.continue_lesson(lessons, prog), learn.next_lesson(lessons, prog)
    row = st.container(horizontal=True)
    if cont and row.button(f"Continue: {cont['title']}", icon=":material/play_arrow:", type="primary", key="hub_continue"):
        _open_lesson(cont["id"])
    if nxt and (not cont or nxt["id"] != cont["id"]) and row.button(
            f"Next lesson: {nxt['title']}", icon=":material/skip_next:", type="secondary" if cont else "primary",
            key="hub_next"):
        _open_lesson(nxt["id"])
    if not nxt:
        st.success("You've completed every lesson. Keep practising with the missions and the tutor.")

    st.markdown("## Your path")
    mods = learn.module_progress(lessons, prog)
    for mod, name in learn.MODULES.items():
        if mod not in mods:
            continue
        d, n = mods[mod]
        with st.container(border=True):
            h, p = st.columns([3, 2], vertical_alignment="center")
            h.markdown(f"#### {MODULE_ICON[mod]} {mod} · {name}")
            p.progress(d / n, text=f"{d} of {n} lessons")
            with st.expander("Lessons", expanded=bool(cont and cont["module"] == mod) or (nxt and nxt["module"] == mod)):
                for x in [x for x in lessons if x["module"] == mod]:
                    pr = prog.get(x["id"]) or {}
                    unlocked = learn.is_unlocked(x, prog)
                    state = "done" if pr.get("completed_at") else ("open" if unlocked else "locked")
                    icon = {"done": "✓", "open": "○", "locked": "·"}[state]
                    score = (f"quiz {pr['best_score']}/{pr['best_total']} · " if pr.get("best_total") else "")
                    a, b = st.columns([5, 1], vertical_alignment="center")
                    a.markdown(f'<div class="lesson-row"><span class="st {state}">{icon}</span><span>{T.esc(x["title"])}'
                               f'</span><span class="meta">{score}{x["minutes"]} min</span></div>', unsafe_allow_html=True)
                    if b.button("Open", key=f"open_{x['id']}", width="stretch",
                                help=None if unlocked else "Tip: the earlier lessons in this module help with this one."):
                        _open_lesson(x["id"])
    st.caption("Lesson files live in learn/lessons/ (Markdown). Content is general education and should be reviewed "
               "before relying on it.")


# --------------------------------------------------------------------------
# One lesson + quiz
# --------------------------------------------------------------------------
def lesson():
    T.apply()
    lessons = common.lessons()
    by_id = learn.lesson_map(lessons)
    lid = st.query_params.get("id") or st.session_state.get("lesson_id")
    if lid not in by_id:
        nxt = learn.next_lesson(lessons, learn.progress()) or (lessons[0] if lessons else None)
        lid = nxt["id"] if nxt else None
    if not lid:
        T.empty_state("No lessons found in learn/lessons/.")
        return
    x = by_id[lid]
    st.session_state["lesson_id"] = lid
    learn.mark_opened(lid)
    prog = learn.progress()
    pr = prog.get(lid) or {}
    idx = [y["id"] for y in lessons].index(lid)

    st.page_link(common.PAGES["Learn"], label="Back to the Learn hub", icon=":material/arrow_back:")
    T.page_header(x["title"], f"{x['module']} · {learn.MODULES.get(x['module'], '')} · {x['minutes']} min read · {x['level']}")
    chips = T.chip("Completed", "up") if pr.get("completed_at") else T.chip("In progress", "info")
    missing = [by_id[p]["title"] for p in x["prerequisites"] if p in by_id and not (prog.get(p) or {}).get("completed_at")]
    if missing:
        chips += T.chip("Suggested first: " + ", ".join(missing), "warn")
    st.markdown(chips, unsafe_allow_html=True)
    st.session_state["tutor_page"], st.session_state["tutor_page_text"] = f"Lesson: {x['title']}", x["body"][:600]

    body = st.container(width=820)   # comfortable reading width
    body.markdown(x["body"])
    if x["glossary_terms"]:
        g = common.glossary()
        st.markdown("**Words in this lesson** (hover for the definition): " + " ".join(
            T.chip(g[t]["term"], title=g[t]["definition"]) for t in x["glossary_terms"] if t in g),
            unsafe_allow_html=True)
    _try_it(x.get("try_it"), key=f"try_{lid}")

    st.markdown("## Quiz")
    quiz = x.get("quiz") or []
    if not quiz:
        st.caption("No quiz for this lesson.")
    else:
        result = st.session_state.get(f"quiz_result_{lid}")
        with st.form(f"quiz_{lid}", border=True):
            answers = []
            for i, q in enumerate(quiz):
                opts = [o["text"] for o in q["options"]]
                a = st.radio(f"{i + 1}. {q['question']}", range(len(opts)), format_func=lambda k, o=opts: o[k],
                             index=None, key=f"q_{lid}_{i}")
                answers.append(a)
            submitted = st.form_submit_button("Check my answers", type="primary", icon=":material/fact_check:")
        if submitted:
            if any(a is None for a in answers):
                st.warning("Answer every question first.")
            else:
                score, total, passed = learn.record_quiz(lid, quiz, answers)
                st.session_state[f"quiz_result_{lid}"] = (answers, score, total, passed)
                common.missions.clear()
                st.rerun()
        if result:
            answers, score, total, passed = result
            (st.success if passed else st.info)(
                f"You scored {score} / {total}." + (" Lesson complete." if passed else
                                                    f" {int(learn.PASS_MARK * 100)}% completes the lesson; read the "
                                                    "explanations and try again."))
            for i, (q, a) in enumerate(zip(quiz, answers)):
                right = q["options"][a].get("correct") is True
                with st.expander(f"{'✓' if right else '✗'} {i + 1}. {q['question']}", expanded=not right):
                    for o in q["options"]:
                        mark = "quiz-right" if o.get("correct") else ""
                        chosen = " (your answer)" if o is q["options"][a] else ""
                        st.markdown(f'<div><span class="{mark}">{"✓ " if o.get("correct") else "· "}{T.esc(o["text"])}'
                                    f'{chosen}</span><div class="muted">{T.esc(o["why"])}</div></div>',
                                    unsafe_allow_html=True)
            if st.button("Try the quiz again", icon=":material/refresh:", key=f"retry_{lid}"):
                st.session_state.pop(f"quiz_result_{lid}", None)
                for i in range(len(quiz)):
                    st.session_state.pop(f"q_{lid}_{i}", None)
                st.rerun()

    st.divider()
    row = st.container(horizontal=True)
    if idx > 0 and row.button(f"Previous: {lessons[idx - 1]['title']}", icon=":material/arrow_back:", key="prev_lesson"):
        _open_lesson(lessons[idx - 1]["id"])
    if not pr.get("completed_at") and row.button("Mark as complete", icon=":material/check:", key="mark_done"):
        learn.mark_completed(lid)
        st.rerun()
    if idx + 1 < len(lessons) and row.button(f"Next: {lessons[idx + 1]['title']}", icon=":material/arrow_forward:",
                                             type="primary", key="next_lesson"):
        _open_lesson(lessons[idx + 1]["id"])
    common.disclaimer()


# --------------------------------------------------------------------------
# Glossary
# --------------------------------------------------------------------------
def glossary_page():
    T.apply()
    g = common.glossary()
    common.page_intro("Glossary", "Every term the app uses, in plain English. The same definitions appear when you "
                                  "hover an ⓘ next to a number.", "m1-01-what-is-a-stock")
    T.page_header("Glossary", f"{len(g)} terms, each with why it matters, an example and an honest 'good or bad?'.")
    q = st.text_input("Search", placeholder="e.g. P/E, drawdown, VIX, dividend", key="gloss_q",
                      label_visibility="collapsed")
    hits = learn.search_glossary(g, q)
    st.caption(f"{len(hits)} term{'s' if len(hits) != 1 else ''}")
    if not hits:
        T.empty_state("No matching term. Try a shorter word, or ask the tutor.")
    titles = learn.lesson_map(common.lessons())
    for key, e in hits:
        with st.expander(f"**{e['term']}** · {e['plain']}", expanded=bool(q) and len(hits) <= 3):
            st.markdown(f"{e['definition']}\n\n**Why it matters.** {e['why']}\n\n**Example.** {e['example']}\n\n"
                        f"**Good or bad?** {e['good_bad']}")
            if e.get("lesson") in titles:
                common.lesson_link(e["lesson"])
    common.disclaimer()


# --------------------------------------------------------------------------
# AI tutor
# --------------------------------------------------------------------------
SAMPLES = ["What's the difference between an ETF and a stock?", "Is a high P/E bad?",
           "Why did the Analyst lower conviction because of earnings?", "What does risk-off mean?"]


def tutor_page():
    T.apply()
    mock = common.is_mock()
    T.page_header("Ask the tutor", "Questions about investing basics or this app, answered from the lessons.")
    st.info(learn.DISCLAIMER + " The tutor explains concepts; it never tells you what to buy or sell.",
            icon=":material/school:")
    chat = st.session_state.setdefault("tutor_chat", [])
    cost = st.session_state.setdefault("tutor_cost", 0.0)
    page = st.session_state.get("tutor_page")
    use_ctx = False
    a, b = st.columns([3, 1], vertical_alignment="center")
    with a:
        if page and page not in ("Ask the tutor",):
            use_ctx = st.checkbox(f"Include what's on '{page}' as context", value=False, key="tutor_ctx",
                                  help="Adds a short description of the page you came from, so you can ask about it.")
    with b.container(horizontal=True, horizontal_alignment="right"):
        if st.button("Clear chat", icon=":material/delete_sweep:", key="tutor_clear", disabled=not chat):
            st.session_state["tutor_chat"], st.session_state["tutor_cost"] = [], 0.0
            st.rerun()

    if not chat:
        st.caption("Try one of these:")
        row = st.container(horizontal=True)
        for i, s in enumerate(SAMPLES):
            if row.button(s, key=f"sample_{i}", type="tertiary"):
                st.session_state["tutor_pending"] = s
                st.rerun()

    titles = learn.lesson_map(common.lessons())
    for m in chat:
        with st.chat_message(m["role"], avatar=":material/school:" if m["role"] == "assistant" else ":material/person:"):
            st.markdown(m["content"])
            if m.get("lesson_id") in titles:
                common.lesson_link(m["lesson_id"], label=f"Read: {titles[m['lesson_id']]['title']}")

    prompt = st.chat_input("Ask about investing or this app...", key="tutor_input") or \
        st.session_state.pop("tutor_pending", None)
    if prompt:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(prompt)
        ctx = f"{page}: {st.session_state.get('tutor_page_text', '')}" if use_ctx and page else None
        history = [{"role": m["role"], "content": m["content"]} for m in chat]
        with st.chat_message("assistant", avatar=":material/school:"):
            with st.spinner("Looking through the lessons..."):
                r = common.guard(svc.tutor_answer, prompt, history, ctx, mock)
            if r:
                st.markdown(r["text"])
                chat += [{"role": "user", "content": prompt},
                         {"role": "assistant", "content": r["text"], "lesson_id": r.get("lesson_id")}]
                st.session_state["tutor_cost"] = cost + (r["usage"].get("cost") or 0)
                st.rerun()
    st.caption(f"Session cost: US${st.session_state['tutor_cost']:.4f} · answers are capped at about 200 words and use "
               "the last 6 messages for context.")


# --------------------------------------------------------------------------
# Missions
# --------------------------------------------------------------------------
def missions_page():
    T.apply()
    mock = common.is_mock()
    common.page_intro("Missions", "Practical tasks that use the real app with paper money. Each one is checked "
                                  "automatically from your activity.", "m7-04-why-you-approve")
    T.page_header("Missions", "Learn by doing. Missions only read your activity; they never place or approve trades.")
    ms = learn.mission_status(common.missions(), mock, lessons=common.lessons())
    done = [m for m in ms if m["done"]]
    st.progress(len(done) / max(len(ms), 1), text=f"{len(done)} of {len(ms)} missions complete")
    if done:
        st.markdown("**Badges earned:** " + "".join(T.chip(m["badge"], "up") for m in done), unsafe_allow_html=True)
    cols = st.columns(2)
    for i, m in enumerate(ms):
        with cols[i % 2].container(border=True):
            st.markdown(f"#### {'✓' if m['done'] else '○'} {m['title']}")
            st.markdown(T.chip(f"Badge: {m['badge']}", "up" if m["done"] else ""), unsafe_allow_html=True)
            st.write(m["description"])
            st.progress(min(m.get("progress", 0) / max(m.get("target", 1), 1), 1.0),
                        text=f"{m.get('progress', 0)} / {m.get('target', 1)}" + (f" · {m['detail']}" if m.get("detail") else ""))
            st.caption(f"How: {m['how']}")
            common.lesson_link(m.get("lesson"))
    st.caption("Missions are checked in the current data mode (" + ("mock" if mock else "paper account") + ").")


# --------------------------------------------------------------------------
# Welcome tour (first run)
# --------------------------------------------------------------------------
TOUR = [
    ("Welcome to your practice trading firm",
     "AI agents research the market and suggest trades; you are the portfolio manager who decides. Everything uses "
     "**paper (pretend) money**, so you can learn safely."),
    ("Morning brief", "Your home page: the market's mood, anything that needs your attention, your portfolio and "
                      "the agents' latest thoughts. Hover any ⓘ to see what a number means."),
    ("Workspace", "Everything about one stock: chart, key statistics, peers, earnings, technicals and AI research. "
                  "Use **Explain this simply** on any tile for a plain-English explanation."),
    ("Approvals", "Every trade waits here for **your** decision. Nothing is ever bought or sold automatically. "
                  "Write a short note on why you approve or reject: it's how you learn."),
    ("Learn", "36 short lessons with quizzes, a glossary, an AI tutor and practice missions. Beginner mode (⚙ menu) "
              "adds plain-English labels and hides advanced detail until you want it."),
]


@st.dialog("Welcome", width="medium")
def welcome_tour():
    step = st.session_state.setdefault("tour_step", 0)
    title, text = TOUR[step]
    st.markdown(f"### {title}")
    st.markdown(text)
    st.progress((step + 1) / len(TOUR), text=f"Step {step + 1} of {len(TOUR)}")
    st.caption(learn.DISCLAIMER)
    row = st.container(horizontal=True)
    if step > 0 and row.button("Back", key="tour_back"):
        st.session_state["tour_step"] = step - 1
        st.rerun(scope="fragment")
    if step + 1 < len(TOUR):
        if row.button("Next", type="primary", key="tour_next"):
            st.session_state["tour_step"] = step + 1
            st.rerun(scope="fragment")
        if row.button("Skip tour", type="tertiary", key="tour_skip"):
            learn.set_setting("tour_done", "1")
            st.rerun()
    else:
        if row.button("Start with lesson 1", type="primary", icon=":material/school:", key="tour_lesson1"):
            learn.set_setting("tour_done", "1")
            _open_lesson("m1-01-what-is-a-stock")
        if row.button("Explore the app", key="tour_done"):
            learn.set_setting("tour_done", "1")
            st.rerun()
