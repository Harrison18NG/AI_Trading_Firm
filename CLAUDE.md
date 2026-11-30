# AI Trading Firm: notes for Claude Code

A simulated trading firm run by AI agents, supervised by a human portfolio manager (Harry).
**Paper trading only** (Alpaca paper account). Python 3.10+, Streamlit app, SQLite log. Windows + VS Code.

## How it works
Daily flow: Research agent (Claude) -> Risk agent (plain code) -> **human approval** -> Execution agent -> Sync fills
-> Performance agent -> Reporting agent (Claude Haiku). The Analyst agent does deep dives on one ticker.

## Layout
- `config.py`: settings and keys from `.env`; `watchlist()` reads `watchlist.json` (always call the function).
- `db.py`: SQLite schema + migrations (`EXTRA_IDEA_COLUMNS` adds columns to an existing `firm.db`; never drop data).
- `market_data.py`: Alpaca daily bars + news (IEX feed), signal snapshot, mock data.
- `company_data.py`: yfinance profile/financials, Alpaca live quote, chart bars, news. Every function has a mock version.
- `market_pulse.py`: indices/sectors (Alpaca), macro (yfinance), watchlist breadth, rule-based `market_regime()`
  (thresholds in `THRESHOLDS`), and the MARKET CONTEXT block fed to Research. Tests: `pytest` (`tests/`).
- `research_data.py`: peers (`peers.json`), earnings, technicals, ownership + compact summaries (`research_pack`);
  parsing in pure `*_from_frames` / `compute_*` functions. `indicators.py`: pure RSI/MACD/Bollinger/ATR/levels.
  Alpaca bars default to RAW; pass `adjusted=True` to `market_data.fetch_bars` for multi-year comparisons.
- `portfolio.py`: paper account cash, equity and positions.
- `learn.py` + `learn/`: learning space. Lessons are Markdown in `learn/lessons/` (front-matter + final ```quiz JSON),
  `learn/glossary.json`, `learn/missions.json`; `learn.validate()` checks them (pytest too). Progress tables:
  lesson_progress, quiz_attempts, app_settings, note_comments. `agents/tutor.py` (pure-Python TF-IDF + Haiku) and
  `agents/explainer.py` ("Explain this", cached by tile+data in services.explain). Both prompts start with
  `learn.EDU_GUARDRAIL`: education only, never personal advice or price predictions. UI: `ui/learn.py`;
  tooltips via `common.term_help(key)` / `term_label`; Beginner mode via `common.beginner()` / `show_advanced()`.
- Haiku 5.5 thinks by default (hidden) and can spend all of max_tokens before writing text: pass
  `**config.plain_call_options(model)` on short plain-English calls, and never cache an empty or cut-off reply.
- `agents/`: `research.py`, `risk.py` (rules from `risk_rules.json`), `execution.py`, `performance.py`, `reporting.py`, `analyst.py`,
  `debate.py` (Bull vs Bear + judge; reuses `analyst.gather`/`fact_sheet`; code fact check; runs logged as agent='debate',
  proposals get ideas.source='debate'). Model prices for cost estimates: `config.MODEL_PRICES`.
- `analytics/`: "Ask your data" text-to-SQL. Views `v_ideas/v_trades/v_decisions/v_idea_results/v_ai_costs` live in
  `db.py` (rebuilt when `VIEWS_VERSION` or prices change); `schema.md` is the prompt's data dictionary; `ask.py` checks
  SQL in code (single SELECT/WITH, read-only `mode=ro` + authorizer, LIMIT 1000, 5 s timeout) and never writes.
  Eval: `tests/eval_ask.jsonl` + `tools/eval_ask.py` (seeded DB). Bump `VIEWS_VERSION` when changing a view.
- Insights (no AI): `performance.horizon_outcomes` -> table `idea_outcomes` (5/20/60 trading days, NULL = too young,
  never a miss) + view `v_idea_horizons`. `analytics/calibration.py` (Wilson, bootstrap, Spearman, Brier; `IMPLIED`
  map; verdicts only at n >= `MIN_N`=20), `analytics/coach.py` (my habits + tips, each with n and confidence),
  `analytics/demo.py` (seeded SYNTHETIC DEMO DATA, in memory only, used in mock mode). UI `ui/insights.py`;
  services `insights` / `compute_outcomes` / `export_insights`. numpy only (no scipy).
- `publish/`: public track record for GitHub Pages. `track_record.py` builds docs/track-record (index.html, data.json,
  share.png, weekly_post.md) from `services.track_record_inputs`; every public field is allow-listed in `facts()`:
  never keys, IDs, raw AI output, $ amounts, or my notes/own theses unless PUBLISH_SHOW_NOTES. Mock is refused
  (`PublishRefused`) unless --demo (synthetic `demo.track_record_inputs`, watermarked). `git_push.py` commits/pushes
  ONLY docs/track-record, never a demo build.
- Model lab: prompts are versioned files `prompts/agents/<name>_<version>.md` loaded via `prompts_lib.load`; the active
  model/prompt per agent is `config.agent_model(agent[, "judge_model"])` / `config.prompt_version(agent)`
  (model_settings.json via promote/rollback > .env > default; never write .env). Every Research/Analyst/debate run
  freezes its input (`services.freeze_input` -> eval_inputs, sha256; PM context stripped). `analytics/frozen.py`,
  `analytics/eval_sets.py` (evals/sets/*.json, only demo.json tracked), `analytics/tournament.py` (contestants from
  evals/contestants.yaml, runners reusing agent parsers, MockLLM, estimate/cap, scoring, report). Real tournaments
  cost money: always --dry-run first and get the user's OK. UI `ui/model_lab.py` never runs a tournament.
- Daily pick: `agents/playbook.py` (SIGNALS catalogue; extract_playbook from research_docs/ or samples: pattern =
  >= 2 docs, verbatim quotes, untestable ideas listed), `agents/playbook_ai.py` (optional Claude read, code-validated,
  cost first), `agents/daily_pick.py` (values/check/score/choose/compose; pure), `delivery.py` (outbox always; Telegram/
  SMTP only if send and configured and not mock; injectable transport). services.run_daily_pick (one per Perth day,
  idea only on BUY as pending_risk, source 'playbook'). UI `ui/daily_pick.py`. research_docs/* is git-ignored
  except samples/ + README. Tests: tests/test_daily_pick.py.
- Demo / live demo: `python main.py demo-seed [--reset]` (services.demo_seed) writes ~6 months of labelled MOCK data
  (`analytics/demo.seed_ideas` + mock agent runs); paper data (mock=0) is never touched. `config.demo_locked()` (no keys
  or DEMO_MODE=1) locks the app in mock mode with a banner and auto-seeds (Streamlit Cloud: docs/DEPLOY.md).
- Repo hygiene: README.md is the recruiter overview; feature docs live in docs/DEVELOPER.md (update it with new
  features), plus CHANGELOG.md. Runtime deps pinned in requirements.txt, dev tools in requirements-dev.txt; ruff config
  in pyproject.toml; CI in .github/workflows/tests.yml (ruff + pytest, no keys). Keep `ruff check .` clean.
- `services.py`: **the single workflow layer.** The CLI (`main.py`) and the app (`app.py` + `ui/`) both call it.
- `ui/`: `theme.py` (design system: light/dark TOKENS -> CSS variables, formatters fmt_price/fmt_pct/fmt_big/fmt_delta,
  components page_header/kpi_card/section_card/chip/empty_state/data_unavailable/skeleton), `charts.py` (theme-aware Plotly,
  PLOT_CONFIG, HEIGHT), `common.py` (caching with "updated" stamps, guard/quiet, navigation, COLS table formats, table()),
  `header.py` (global header + ticker tape), `brief.py` (Morning brief, home), `pages.py`, `workspace.py`, `market_pulse.py`, `insights.py`,
  `dialogs.py`. `app.py` wires pages with `st.navigation(position="top")`, reserves the header, runs the page, then fills it.
- Mock mode lives in `st.session_state["mock"]` (a plain key; the ⚙ toggle mirrors it). `?mock=1` starts a session in mock.

## Commands
- App: `python -m streamlit run app.py`
- CLI: `python main.py pulse|research-pack TICKER|debate TICKER [--rounds 2]|ask "question"|insights [--horizon 20]|publish [--demo|--push]|tournament --set X [--dry-run|--mock] [--max-cost 1]|leaderboard|demo-seed [--reset]|playbook [--ai]|daily-pick [--send|--test]|telegram-chat-id|research|risk|approve|execute|sync|performance|analyze TICKER|report|daily|watchlist|ideas|rules`
- Add `--mock` to any command for fake data, no AI, no keys, no cost. **Use mock mode to test.**
- Quick regression check: `python main.py daily --mock`, `pytest`, and open every app page in mock mode (light and dark).

## Rules (do not break)
1. Paper trading only: `paper=True` stays hard-coded. Never place real-money orders.
2. Nothing may approve or send trades automatically. Approval is always the human's.
3. Never read, print, log or commit `.env` or API keys.
4. New logic goes in `services.py` / `agents/` / data modules; UI files only display. Keep CLI and app consistent.
5. Every data function needs a mock path and must fail gracefully (return None/empty, show "unavailable"; never crash a page).
6. Charts follow `ui/charts.py` style: one y-scale per panel (no dual axes), colours from `ui/theme.palette()` for the
   active theme (series blue/orange/aqua; up/down: dark #0aac23/#eb6263, light #0a7d1e/#c23434), recessive grid,
   unified hover, legend for 2+ series, `config=charts.PLOT_CONFIG`. In HTML use the CSS variables (`T.UP` = var(--up)).
   Never show a move by colour alone (use T.fmt_delta's ▲/▼). Keep `.streamlit/config.toml` [theme.light]/[theme.dark] in
   sync with `TOKENS`; tests/test_theme.py checks 4.5:1 contrast. Use page_header / kpi_card / empty_state / COLS.
7. Cache network calls in `ui/common.py` with `st.cache_data(ttl=...)`.
8. Keep AI costs low: code computes facts, Claude only interprets; prefer Haiku for summaries.
9. Update `docs/DEVELOPER.md` (and the README feature list if it's headline-worthy) when adding a feature or command.
