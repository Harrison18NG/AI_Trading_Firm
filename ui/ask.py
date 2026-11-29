"""'Ask your data' page: plain-English questions about the firm's own history -> chart, table and the SQL.
Display only: the engine is analytics/ask.py (via services.ask_data); every query is read-only."""
import uuid

import streamlit as st

import services as svc
from ui import charts, common
from ui import theme as T

EXAMPLES = [
    "Which sector made the most money?",
    "Do my rejections beat the AI's ideas?",
    "How much have I spent on AI this month?",
    "Show slippage by ticker",
    "Which agent had the best hit rate in the last 30 days?",
    "Show my approvals and rejections by month",
]
HISTORY = 20
POWER_BI = """1. Download the CSV below.
2. In Power BI Desktop: **Home › Get data › Text/CSV**, pick the file, then **Load**.
3. Build a visual from the columns (they keep the names shown here).
4. For a live connection instead, point Power BI at `firm.db` with an SQLite ODBC driver and use the same
   `v_*` views (documented in `analytics/schema.md`)."""


def _queue(q):
    if q and q.strip():
        st.session_state["ask_pending"] = q.strip()


def _on_example():
    _queue(st.session_state.get("ask_example"))
    st.session_state["ask_example"] = None


def _on_submit():
    _queue(st.session_state.get("ask_q"))


def _save_feedback(item_id):
    item = next((h for h in st.session_state.get("ask_history", []) if h["id"] == item_id), None)
    val = st.session_state.get(f"fb_{item_id}")
    if item is None or val is None or item.get("rated"):
        return
    svc.save_ask_feedback(item["question"], item["sql"], 1 if val == 1 else -1)
    item["rated"] = True
    st.toast("Thanks: feedback saved to measure accuracy over time.")


def _answer(item, expanded_sql=False):
    with st.container(border=True):
        st.markdown(f"**{T.esc(item['question'])}**")
        if not item["answerable"]:
            st.info(item["explanation"], icon=":material/travel_explore:")
            return
        if item["error"] and item["rows"].empty:
            st.warning(item["error"] + " Try rephrasing, or ask about ideas, decisions, trades, returns or AI costs.",
                       icon=":material/error:")
        if item["explanation"]:
            st.markdown(item["explanation"])
        df = item["rows"]
        if not df.empty:
            fig = charts.ask_chart(df, item["chart"])
            if fig is not None:
                st.plotly_chart(fig, width="stretch", config=charts.PLOT_CONFIG, key=f"chart_{item['id']}")
            common.table(df, key=f"tbl_{item['id']}")
        elif not item["error"]:
            T.empty_state("The query ran but returned no rows. There may be no data for this yet.")
        u = item["usage"] or {}
        bits = [f"{len(df)} row{'s' if len(df) != 1 else ''}", f"{item['latency_s']}s"]
        bits.append(f"~US${u['cost']:.5f}" if u.get("cost") else "free (mock)")
        if item.get("repaired"):
            bits.append("self-repaired once")
        st.caption(" · ".join(bits))
        if item["sql"]:
            with st.expander("Show SQL", icon=":material/code:", expanded=expanded_sql):
                st.code(item["sql"], language="sql")   # has a copy button
                st.caption("Read-only: checked in code, run on a read-only connection, limited to 1,000 rows and 5 seconds.")
        row = st.container(horizontal=True, vertical_alignment="center")
        if not df.empty:
            csv = df.to_csv(index=False)
            row.download_button("Download CSV", csv, file_name="ask_your_data.csv", mime="text/csv",
                                icon=":material/download:", key=f"csv_{item['id']}")
            with row.popover("Open in Power BI", icon=":material/insert_chart:"):
                st.markdown(POWER_BI)
                st.download_button("Download CSV", csv, file_name="ask_your_data.csv", mime="text/csv",
                                   icon=":material/download:", key=f"csv_pbi_{item['id']}")
        with row:
            st.caption("Was this right?")
            st.feedback("thumbs", key=f"fb_{item['id']}", on_change=_save_feedback, args=(item["id"],),
                        disabled=bool(item.get("rated")))


def page():
    T.apply()
    mock = common.is_mock()
    common.page_intro("Ask your data", "Ask about the firm's own history in plain English. You get a chart, a table "
                                       "and the exact SQL, so you can check the answer.", "m7-03-judging-ai-output")
    actions = T.page_header("Ask your data", "Plain-English questions about the firm's ideas, decisions, trades, "
                                             "returns and AI costs, answered with read-only SQL.")
    if actions.button("Refresh sectors", icon=":material/sync:", key="ask_refresh",
                      help="Look up the sector of every ticker the firm has traded (Yahoo Finance)."):
        with st.spinner("Updating sectors..."):
            n = common.guard(svc.refresh_tickers, None, mock)
        st.toast(f"Sectors updated for {n or 0} ticker(s).")

    with st.form("ask_form", border=False):
        a, b = st.columns([5, 1], vertical_alignment="bottom")
        a.text_input("Your question", key="ask_q", placeholder="e.g. Which ticker did I approve most often?",
                     label_visibility="collapsed")
        b.form_submit_button("Ask", type="primary", icon=":material/search:", on_click=_on_submit, width="stretch")
    st.pills("Examples", EXAMPLES, key="ask_example", on_change=_on_example, label_visibility="collapsed")
    fb = svc.ask_feedback_summary()
    st.caption(f"Covers the firm's own data only ({'mock' if mock else 'paper'} mode). Answers rated so far: "
               f"{fb['answers_rated']} ({fb['thumbs_up']} correct). Data dictionary: analytics/schema.md.")

    history = st.session_state.setdefault("ask_history", [])
    q = st.session_state.pop("ask_pending", None)
    if q:
        with st.spinner("Writing and running the query..."):
            r = common.guard(svc.ask_data, q, mock)
        if r:
            history.insert(0, {"id": uuid.uuid4().hex[:8], "question": q, "answerable": r["answerable"],
                               "sql": r["sql"], "rows": r["rows"], "chart": r["chart_spec"],
                               "explanation": r["explanation"], "error": r["error"], "usage": r["usage"],
                               "latency_s": r["latency_s"], "repaired": r.get("repaired"), "rated": False})
            del history[HISTORY:]

    if not history:
        T.empty_state("Ask a question above, or click an example.")
        return
    _answer(history[0])
    if len(history) > 1:
        st.markdown("## Earlier questions")
        st.caption(f"The last {HISTORY} questions in this session.")
        for item in history[1:]:
            with st.expander(item["question"], icon=":material/history:"):
                _answer(item)
