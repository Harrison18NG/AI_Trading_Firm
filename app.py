"""AI Trading Firm - control room.

    streamlit run app.py

Top navigation; a global header (status chips, command bar, settings, ticker tape) on every page.
Pages live in ui/: brief.py (Morning Brief, the home page), workspace.py, market_pulse.py, pages.py.
The firm's logic lives in services.py and agents/, shared with the terminal commands (main.py).
"""
import uuid

import streamlit as st

import config
import learn
from ui import ask as ask_ui
from ui import brief, common, header, market_pulse, model_lab, pages, workspace
from ui import daily_pick as daily_pick_ui
from ui import insights as insights_ui
from ui import learn as learn_ui
from ui import theme as T

st.set_page_config(page_title="AI Trading Firm", page_icon=":material/candlestick_chart:", layout="wide",
                   initial_sidebar_state="collapsed")

st.session_state["_run_id"] = uuid.uuid4().hex   # lets theme.apply() inject the stylesheet once per run
if "mock" not in st.session_state:   # ?mock=1 in the URL starts a session in mock mode (demos, screenshots)
    st.session_state["mock"] = bool(config.missing_keys()) or st.query_params.get("mock") == "1"
DEMO_LOCKED = config.demo_locked()   # no keys (e.g. the Streamlit Cloud live demo): always mock, with demo data
if DEMO_LOCKED:
    st.session_state["mock"] = True

nav = {
    "Desk": [
        st.Page(brief.page, title="Morning brief", icon=":material/wb_sunny:", url_path="brief", default=True),
        st.Page(daily_pick_ui.page, title="Daily pick", icon=":material/target:", url_path="daily-pick"),
        st.Page(market_pulse.page, title="Market pulse", icon=":material/speed:", url_path="pulse"),
        st.Page(pages.today, title="Watchlist", icon=":material/visibility:", url_path="watchlist"),
        st.Page(workspace.page, title="Workspace", icon=":material/candlestick_chart:", url_path="workspace"),
        st.Page(pages.approvals, title="Approvals", icon=":material/task_alt:", url_path="approvals"),
    ],
    "Portfolio": [
        st.Page(pages.portfolio, title="Portfolio", icon=":material/account_balance_wallet:", url_path="portfolio"),
        st.Page(pages.performance, title="Performance", icon=":material/monitoring:", url_path="performance"),
        st.Page(insights_ui.page, title="Insights", icon=":material/psychology:", url_path="insights"),
    ],
    "Records": [
        st.Page(pages.reports, title="Reports", icon=":material/description:", url_path="reports"),
        st.Page(pages.ideas_log, title="Ideas log", icon=":material/list_alt:", url_path="ideas"),
        st.Page(ask_ui.page, title="Ask your data", icon=":material/query_stats:", url_path="ask"),
    ],
    "Learn": [
        st.Page(learn_ui.hub, title="Learn", icon=":material/school:", url_path="learn"),
        st.Page(learn_ui.lesson, title="Lesson", icon=":material/menu_book:", url_path="lesson", visibility="hidden"),
        st.Page(learn_ui.glossary_page, title="Glossary", icon=":material/dictionary:", url_path="glossary"),
        st.Page(learn_ui.tutor_page, title="Ask the tutor", icon=":material/forum:", url_path="tutor"),
        st.Page(learn_ui.missions_page, title="Missions", icon=":material/flag:", url_path="missions"),
    ],
    "Setup": [
        st.Page(pages.settings, title="Settings", icon=":material/tune:", url_path="settings"),
        st.Page(model_lab.page, title="Model lab", icon=":material/science:", url_path="model-lab"),
    ],
}
for group in nav.values():
    for p in group:
        common.PAGES[p.title] = p

common.beginner()   # loads the saved Beginner-mode setting (on by default for new users)
T.apply()
slots = header.reserve()
current = st.navigation(nav, position="top")
header.handle_command()
if DEMO_LOCKED:
    st.info(common.DEMO_BANNER, icon=":material/science:")
common.demo_data_gate(DEMO_LOCKED)
# Guided first run: a short welcome tour, once (remembered in app_settings).
if learn.get_setting("tour_done") is None and not st.session_state.get("_tour_shown") \
        and st.query_params.get("tour") != "0":
    st.session_state["_tour_shown"] = True
    learn_ui.welcome_tour()
current.run()
header.fill(slots, st.session_state["mock"])
