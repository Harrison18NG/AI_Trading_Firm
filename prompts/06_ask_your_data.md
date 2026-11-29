You are working on my project "AI Trading Firm". Read CLAUDE.md first and follow its rules. Before writing code, read db.py (full schema and migrations), services.py, agents/performance.py, ui/common.py, ui/theme.py, ui/charts.py and app.py. Then show me a short plan and WAIT for my OK.

GOAL: "Ask your data". I type a question in plain English about the firm's own history and get a correct answer as a
table and chart, together with the SQL that produced it. This is a text-to-SQL feature for data analyst roles, so
correctness, safety and transparency matter more than flashiness.

1) SEMANTIC LAYER: new file analytics/schema.md (or .yaml)
- Describe every table and column in firm.db in business language (what an "idea", "run", "status", "source",
  "risk_price", "fill_price", "decision_note" mean; allowed status values and the pipeline order).
- Add useful SQL VIEWS created in db.py migrations, e.g. v_ideas (ideas joined to runs, mock flag, mode), v_trades
  (executed ideas with fill price, value, slippage), v_decisions (my approvals/rejections with notes), v_ai_costs
  (tokens and estimated $ per run using the price dict in config.py). Prefer views so the AI writes simpler SQL.
- 15-20 example question -> SQL pairs (few-shot examples), covering counts, sums, group-bys, dates, joins, and
  "AI vs me" comparisons.

2) ENGINE: new module analytics/ask.py
- ask(question, mock=False) -> {sql, rows (DataFrame), chart_spec, explanation, usage}.
- Claude (config.ASK_MODEL, default Haiku, overridable) receives the semantic layer + examples + the question and must
  return JSON {sql, chart: {type: bar|line|table, x, y}, explanation}.
- SAFETY (enforced in code, not just the prompt): open SQLite read-only (URI mode=ro); allow a single SELECT/WITH
  statement only; reject PRAGMA/ATTACH/INSERT/UPDATE/DELETE/DROP/CREATE etc.; add LIMIT 1000 if missing; 5-second timeout.
- Self-repair: if the SQL errors, send the error back once and retry; then fail gracefully with a helpful message.
- Scope: only the firm's own data (firm.db). For market questions ("what's NVDA's P/E?") reply that this feature covers
  the firm's history and point to the Workspace.
- Mock mode: deterministic SQL for a few known questions so it's testable for free.

3) UI: new page "Ask your data" (under Portfolio or Records)
- A question box with 6 clickable example questions (e.g. "Which sector made the most money?", "Do my rejections beat
  the AI's ideas?", "How much have I spent on AI this month?", "Show slippage by ticker", "Which agent had the best hit
  rate in the last 30 days?").
- Answer card: one-sentence explanation, chart (per chart_spec, following ui/charts.py rules), table, and a
  "Show SQL" expander with a copy button. Buttons: "Download CSV" and "Open in Power BI" (download CSV + short how-to).
- History of the last 20 questions (session), and a thumbs up/down on each answer saved to a new table ask_feedback
  (question, sql, rating, created_at) so I can measure accuracy over time.

4) EVALUATION (this is what makes it portfolio-grade)
- tests/eval_ask.jsonl: 25 questions with the expected result computed by hand-written SQL against a seeded test database.
- tools/eval_ask.py runs every question through ask(), compares results with the expected ones (same rows/values,
  order-insensitive where appropriate), and prints accuracy %, failures, average cost and latency. In mock mode it checks
  the harness; with keys it measures the real model. Save results to reports/ask_eval_<date>.md.
- Unit tests: the SQL safety checker (must block every write/DDL/PRAGMA/ATTACH and multi-statement trick), LIMIT
  injection, read-only connection, and graceful failure.

5) CLI: python main.py ask "your question" prints the explanation, SQL and table (works with --mock).

DONE WHEN: I can ask questions in the app and the terminal, see the SQL, charts and tables are correct, no query can write
to the database, the eval script reports an accuracy score, tests pass, README has an "Ask your data" section (include the
latest eval accuracy), and nothing else broke. List changed files, the eval accuracy and cost per question.
