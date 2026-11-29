"""AI Trading Firm - control room.

    streamlit run app.py

Top navigation; a global header (status chips, command bar, settings, ticker tape) on every page.
Pages live in ui/: brief.py (Morning Brief, the home page), workspace.py, market_pulse.py, pages.py.
The firm's logic lives in services.py and agents/, shared with the terminal commands (main.py).
"""
import uuid

import streamlit as st

import config
from ui import brief, common, header, market_pulse, pages, workspace
from ui import theme as T

st.set_page_config(page_title="AI Trading Firm", page_icon=":material/candlestick_chart:", layout="wide",
                   initial_sidebar_state="collapsed")

st.session_state["_run_id"] = uuid.uuid4().hex   # lets theme.apply() inject the stylesheet once per run
if "mock" not in st.session_state:   # ?mock=1 in the URL starts a session in mock mode (demos, screenshots)
    st.session_state["mock"] = bool(config.missing_keys()) or st.query_params.get("mock") == "1"

nav = {
    "Desk": [
        st.Page(brief.page, title="Morning brief", icon=":material/wb_sunny:", url_path="brief", default=True),
        st.Page(market_pulse.page, title="Market pulse", icon=":material/speed:", url_path="pulse"),
        st.Page(pages.today, title="Watchlist", icon=":material/visibility:", url_path="watchlist"),
        st.Page(workspace.page, title="Workspace", icon=":material/candlestick_chart:", url_path="workspace"),
        st.Page(pages.approvals, title="Approvals", icon=":material/task_alt:", url_path="approvals"),
    ],
    "Portfolio": [
        st.Page(pages.portfolio, title="Portfolio", icon=":material/account_balance_wallet:", url_path="portfolio"),
        st.Page(pages.performance, title="Performance", icon=":material/monitoring:", url_path="performance"),
    ],
    "Records": [
        st.Page(pages.reports, title="Reports", icon=":material/description:", url_path="reports"),
        st.Page(pages.ideas_log, title="Ideas log", icon=":material/list_alt:", url_path="ideas"),
    ],
    "Setup": [
        st.Page(pages.settings, title="Settings", icon=":material/tune:", url_path="settings"),
    ],
}
for group in nav.values():
    for p in group:
        common.PAGES[p.title] = p

T.apply()
slots = header.reserve()
current = st.navigation(nav, position="top")
header.handle_command()
current.run()
header.fill(slots, st.session_state["mock"])
