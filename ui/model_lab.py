"""Model lab: tournament leaderboard, cost-vs-quality, side-by-side outputs, and Promote / Rollback.
Display only: the tournament logic is analytics/tournament.py (via services). This page never spends money:
tournaments run from the terminal (python main.py tournament ...), which shows the estimated cost first."""
import json

import pandas as pd
import streamlit as st

import config
import services as svc
from analytics import eval_sets
from ui import charts, common
from ui import theme as T

C = common.COLS
AGENTS = {"All agents": None, "Research": "research", "Analyst quick": "analyst", "Debate": "debate"}
HOW = """**How to read this.** Each *contestant* is a model + prompt version + mode. All of them got the **same frozen
inputs** (the exact data a past Research or Analyst run saw), so differences come from the model and prompt.

- **Fact-check %**: share of numbers cited as evidence that really are in the input. Low = it invents numbers.
- **Format %**: replies that could be read with no rule problems (not cut off, valid JSON / proposal).
- **Consistency**: run twice on the same input, how often it decides the same (1.0 = always).
- **Quality** = 40% fact check + 30% format + 30% consistency. This is the rank. Ties: cheaper wins.
- **Alpha / hit rate**: how the decisions did vs SPY after the input's date. Shown with their *n*, **not ranked**
  until a contestant has 20+ scored decisions. Inputs from the past may be in a model's training data (look-ahead)."""


def _pct(v, d=0):
    return "—" if v is None or pd.isna(v) else f"{v:.{d}f}%"


def page():
    T.apply()
    mock = common.is_mock()
    common.page_intro("Model lab", "Compare AI models and prompt versions on the same inputs: quality, accuracy and "
                                   "cost. Promote the winner.", "m7-03-judging-ai-output")
    T.page_header("Model lab", "A tournament of models and prompts on the same frozen inputs, ranked on quality, "
                               "accuracy and cost.")
    runs = common.guard(svc.tournament_runs, mock)
    if runs is None or runs.empty:
        T.empty_state("No tournament yet in this mode. In a terminal: python main.py tournament --set demo --mock "
                      "(free), or --dry-run on your own set to see the cost first.")
        _active_models()
        return

    a, b, c, d = st.columns([2, 3, 2, 2], vertical_alignment="bottom")
    sets = list(dict.fromkeys(runs["set_name"]))
    set_name = a.selectbox("Eval set", sets, key="ml_set")
    rs = runs[runs["set_name"] == set_name]
    labels = {int(r.id): f"#{r.id} · {str(r.created_at)[:16].replace('T', ' ')} · {r.status}" for r in rs.itertuples()}
    run_id = b.selectbox("Run", list(labels), format_func=labels.get, key="ml_run")
    agent = AGENTS[c.selectbox("Agent", list(AGENTS), key="ml_agent")]
    horizon = d.segmented_control("Horizon", [5, 20], default=20, format_func=lambda h: f"{h} days", key="ml_h") or 20

    lb = common.guard(common.tournament_leaderboard, run_id, horizon, agent)
    if not lb or lb["run"] is None:
        T.data_unavailable("Leaderboard")
        return
    run, board, outs = lb["run"], lb["board"], lb["outputs"]
    if run["mock"]:
        st.warning("**MOCK TOURNAMENT**: deterministic fake models, no AI was called. It shows how the lab works; "
                   "the numbers say nothing about real models.", icon=":material/science:")
    with st.expander("How to read this", icon=":material/lightbulb:", expanded=common.beginner()):
        st.markdown(HOW)

    k = st.columns(4)
    with k[0]:
        T.kpi_card("Contestants", str(len(board)), sub=f"{len(outs)} outputs", neutral=True)
    with k[1]:
        T.kpi_card("Spent", f"US${(run['spent'] or 0):.4f}", sub=f"cap US${(run['max_cost'] or 0):.2f} · "
                   f"estimate US${(run['est_cost'] or 0):.2f}", neutral=True)
    with k[2]:
        T.kpi_card("Status", str(run["status"]).replace("_", " "), sub=f"eval set {run['set_name']}", neutral=True)
    with k[3]:
        top = board.iloc[0] if not board.empty else None
        T.kpi_card("Leader", top["contestant"] if top is not None else "—",
                   sub=f"quality {top['quality']:.1f}" if top is not None and pd.notna(top["quality"]) else None,
                   neutral=True)
    if board.empty:
        T.empty_state("No outputs for this filter.")
        return

    st.markdown("## Leaderboard")
    show = board[["rank", "contestant", "agent", "quality", "fact_check_%", "format_%", "consistency", "alpha_%",
                  "hit_%", "n_outcomes", "cost_per_idea", "latency_s", "n", "errors"]]
    common.table(show, key="ml_board", column_config={
        "rank": C.int("Rank"), "contestant": "Contestant", "agent": "Agent",
        "quality": st.column_config.ProgressColumn("Quality", format="%.1f", min_value=0, max_value=100),
        "fact_check_%": C.pct_plain("Fact-check", help="Share of cited numbers found in the input"),
        "format_%": C.pct_plain("Format", help="Readable replies with no rule problems"),
        "consistency": C.num("Consistency", 2, help="Same decision when run twice on the same input (0-1)"),
        "alpha_%": C.pct(f"Alpha {horizon}d", help=common.term_help("alpha")),
        "hit_%": C.pct_plain("Hit rate", help=common.term_help("hit_rate")),
        "n_outcomes": C.int("n scored", help="Decisions old enough to score; outcomes count only with 20+"),
        "cost_per_idea": st.column_config.NumberColumn("Cost / idea", format="$%.4f"),
        "latency_s": C.num("Latency s", 1), "n": C.int("Inputs"), "errors": C.int("Errors")})
    st.caption("Rank = quality score. Outcome columns are shown with their n and are not ranked until 20+ decisions "
               "per contestant. Costs at list prices (config.MODEL_PRICES).")

    st.markdown("## Cost vs quality")
    st.plotly_chart(charts.cost_quality_scatter(board), width="stretch", config=charts.PLOT_CONFIG, key="ml_scatter")
    st.caption("Up and to the left is better: higher quality for less money per idea.")

    _side_by_side(run, outs, board)
    _promote(board)
    _active_models()
    st.caption(f"Run a tournament: python main.py tournament --set {run['set_name']} --dry-run  (then without "
               "--dry-run; hard cap --max-cost, asks above US$2). Report: reports/tournament_<date>.md")


def _input_labels(run, outs):
    try:
        s = eval_sets.load_set(run["set_name"])
        info = {i["hash"]: i for i in s["inputs"]}
    except Exception:
        info = {}
    labels = {}
    for h in dict.fromkeys(outs["input_hash"]):
        i = info.get(h, {})
        labels[h] = (f"{i.get('kind', '?')} · {i.get('as_of', '?')} · {', '.join((i.get('tickers') or [])[:3])}"
                     f"{'…' if len(i.get('tickers') or []) > 3 else ''}" if i else h[:12])
    return labels, info


def _side_by_side(run, outs, board):
    st.markdown("## Side by side")
    labels, info = _input_labels(run, outs)
    a, b, c = st.columns([3, 2, 2])
    h = a.selectbox("Input", list(labels), format_func=labels.get, key="ml_input")
    on_input = outs[(outs["input_hash"] == h) & (outs["rep"] == 1)]
    names = list(dict.fromkeys(on_input["contestant"]))
    if len(names) < 1:
        T.empty_state("No outputs on this input.")
        return
    left = b.selectbox("Contestant A", names, index=0, key="ml_a")
    right = c.selectbox("Contestant B", names, index=min(1, len(names) - 1), key="ml_b")
    cols = st.columns(2)
    for col, name in zip(cols, (left, right)):
        r = on_input[on_input["contestant"] == name].iloc[0]
        with col, st.container(border=True):
            st.markdown(f"**{name}**")
            checked, unv = int(r["claims_checked"] or 0), int(r["claims_unverified"] or 0)
            st.caption(f"Format {'✓ OK' if r['format_ok'] else '✗ problem'} · fact check "
                       f"{checked - unv}/{checked} numbers found · US${(r['cost'] or 0):.4f} · {r['latency_s']:.1f}s")
            if r["error"]:
                st.warning(str(r["error"]))
            dec = pd.DataFrame(r["decisions"])
            if dec.empty:
                T.empty_state("No ideas proposed.")
            else:
                common.table(dec, key=f"ml_dec_{name}")
            with st.expander("Full reply", icon=":material/description:"):
                raw = r["raw"] or ""
                if raw.lstrip().startswith("{"):
                    st.code(raw, language="json")
                else:
                    st.markdown(raw)
    i = info.get(h)
    if i:
        with st.expander("The frozen input both saw", icon=":material/lock:"):
            st.caption(f"Captured live: {'yes' if i.get('live') else 'no (look-ahead risk)'} · regime {i.get('regime')} "
                       f"· hash {h[:16]}…")
            p = i["payload"]
            st.code(p.get("fact_sheet") or json.dumps(p.get("snapshot"), indent=1)[:6000])


@st.dialog("Promote contestant")
def _confirm_promote(name, agent, model, prompt, judge):
    cur = f"{config.agent_model(agent)} · prompt {config.prompt_version(agent)}"
    new = f"{model}{' (judge ' + judge + ')' if judge else ''} · prompt {prompt}"
    st.markdown(f"Make **{name}** the default **{agent}** agent?\n\n- Now: {cur}\n- New: {new}")
    st.caption("Saved in model_settings.json (not .env). You can roll back below at any time. The next real "
               f"{agent} run will use it and cost accordingly.")
    if st.button("Yes, promote", type="primary", key="ml_yes"):
        res = common.guard(svc.promote_contestant, name)
        if res:
            st.session_state["ml_toast"] = f"{name} promoted for {agent}."
        st.rerun()


def _promote(board):
    st.markdown("## Promote a winner")
    if t := st.session_state.pop("ml_toast", None):
        st.toast(t)
    cs = {c["name"]: c for c in (common.guard(svc.tournament_contestants) or [])}
    names = [n for n in board["contestant"] if n in cs]
    if not names:
        return
    a, b = st.columns([3, 1], vertical_alignment="bottom")
    pick = a.selectbox("Contestant", names, key="ml_promote_pick",
                       help="Ranked order: the first is the current leader for this filter.")
    if b.button("Promote…", icon=":material/upgrade:", key="ml_promote", width="stretch"):
        c = cs[pick]
        _confirm_promote(pick, c["agent"], c["model"], c["prompt"], c.get("judge_model"))
    st.caption("Promoting changes which model and prompt production uses. Small samples can mislead: check n first.")


def _active_models():
    st.markdown("## Active models")
    ms = config.model_settings()
    rows = []
    for agent in config.AGENT_DEFAULTS:
        act = ms["active"].get(agent) or {}
        rows.append({"Agent": agent, "Model": config.agent_model(agent),
                     "Judge": config.agent_model(agent, "judge_model") if agent == "debate" else "",
                     "Prompt": config.prompt_version(agent), "From": act.get("contestant") or "default (.env)",
                     "Since": (act.get("at") or "")[:16].replace("T", " ")})
    common.table(pd.DataFrame(rows), key="ml_active")
    promoted = [a for a in config.AGENT_DEFAULTS if any(h["agent"] == a for h in ms["history"])]
    if promoted:
        row = st.container(horizontal=True)
        for agent in promoted:
            if row.button(f"Roll back {agent}", icon=":material/undo:", key=f"ml_rb_{agent}"):
                common.guard(svc.rollback_agent, agent)
                st.toast(f"{agent}: rolled back.")
                st.rerun()
