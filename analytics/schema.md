# Semantic layer: the AI Trading Firm database (firm.db)

This document explains the firm's own data in business language. "Ask your data" sends it to the model,
which writes **one read-only SQLite SELECT** to answer a question. It is also a data dictionary for
Power BI or any SQL tool.

## The business in one paragraph

A simulated (paper-trading) firm. AI agents propose **ideas** (trade proposals: BUY or SELL a US ticker).
The **Risk agent** (plain code) sizes or rejects each idea. Ideas that pass wait for **me, the portfolio
manager**, to approve or reject them, with a note. Approved trades are sent to a paper account and later
**fill** at an actual price. The **Performance agent** scores every idea against SPY (the S&P 500 ETF) over
the same days. Every agent run is logged in **runs**, including its AI token usage.

## Rules for writing SQL here

- SQLite dialect. One statement: `SELECT ...` or `WITH ... SELECT ...`. Never write, create or change anything.
- **Prefer the views** (`v_ideas`, `v_trades`, `v_decisions`, `v_idea_results`, `v_idea_horizons`, `v_ai_costs`): they already join
  and name things in business terms. Use raw tables only when a view lacks what you need.
- Data is automatically limited to the current mode (paper or mock); **do not filter on `mock`** yourself.
- Timestamps are ISO-8601 text in UTC (e.g. `2026-11-14T06:31:05+00:00`).
  Day: `date(col)`. Month: `substr(col, 1, 7)` (e.g. `2026-11`). This month: `substr(col, 1, 7) = strftime('%Y-%m', 'now')`.
  Last N days: `col >= datetime('now', '-N days')` (works on ISO text because it sorts correctly).
- Percent columns (`*_pct`) are already in percent (2.5 means 2.5%). `beat_spy` is 1/0: hit rate % = `AVG(beat_spy) * 100`.
- Round money to 2 decimals and percentages to 2 decimals with `ROUND(x, 2)`.
- Give every computed column a short, readable alias (`ideas`, `avg_alpha_pct`, `total_cost_usd`).
- For "top/most/best" questions, `ORDER BY` the measure and return the top rows (use `LIMIT` when the question
  asks for one or a few). Break ties alphabetically for stable results.
- Leave out rows whose measure is NULL when averaging returns (`WHERE ret_pct IS NOT NULL`): unscored ideas have no return yet.

## Glossary of business terms

| Term | Meaning in SQL |
|---|---|
| idea / proposal / trade idea | a row in `v_ideas` |
| AI ideas | `origin = 'ai'` (sources research, analyst, debate) |
| my ideas / your ideas / ideas I submitted | `origin = 'you'` (source manual) |
| stop-loss sells | `source = 'stop_loss'` (`origin = 'rule'`) |
| agent / who proposed it | `source`: research = Research agent, analyst = Analyst quick note, debate = Bull vs Bear debate, manual = me, stop_loss = Risk agent's stop-loss rule |
| my decisions, approved / rejected by me | `v_decisions.my_decision` ('approved' or 'rejected') |
| rejected by Risk | `status = 'rejected_by_risk'` (Risk's decision, not mine) |
| waiting for me / pending approval | `status = 'pending_approval'` |
| trades, executed, filled | `v_trades` (status = 'executed') |
| return, performance | `ret_pct` (idea's % return since it was made; SELL ideas count as positive when the price fell) |
| beat the market / beat SPY | `beat_spy = 1`; alpha = `alpha_pct` = ret_pct - spy_pct |
| hit rate | `AVG(beat_spy) * 100` over scored ideas |
| money made / profit / P&L | `est_pnl_usd` = fill value x return (executed trades only; estimated, marked to market) |
| AI spend / cost | `v_ai_costs.cost_usd` (estimated US$) |
| sector | `sector` (from the tickers table; may be NULL for ETFs or unknown tickers) |

## Pipeline: `ideas.status` values, in order

1. `pending_risk`: proposed, not yet checked by the Risk agent.
2. `rejected_by_risk`: the Risk agent's rules rejected it (end).
3. `pending_approval`: passed Risk, waiting for my decision.
4. `rejected`: I rejected it (end).
5. `approved`: I approved it; not yet sent.
6. `submitted`: order sent to the paper account, waiting to fill.
7. `executed`: order filled (has `fill_price`, `filled_at`).
8. `failed`: the order failed or was cancelled.

My approvals are statuses `approved`, `submitted`, `executed`, `failed` (I approved; what happened next isn't my decision).

## Views (use these first)

### v_ideas: one row per idea, everything joined
| column | meaning |
|---|---|
| idea_id | idea number |
| run_id, run_agent | the run that created it and that run's agent |
| created_at, created_date, created_month | when the idea was made (UTC; date; YYYY-MM) |
| ticker, company, sector | the stock or ETF; company name and sector from the tickers table |
| action | BUY or SELL |
| conviction | 1 (weak) to 5 (strong) confidence of the proposer |
| status | pipeline status (see above) |
| source | research, analyst, debate, manual, stop_loss |
| origin | ai, you, rule (grouped source) |
| entry_price | last close when the idea was made |
| qty | shares sized by the Risk agent |
| target_pct | target position size, % of portfolio |
| risk_price | price the Risk agent sized the trade at (the planned price) |
| planned_value | qty x risk_price, US$ |
| fill_price, fill_value, filled_at | actual fill price, qty x fill_price, fill time (executed only) |
| decided_at, decision_note | when I approved/rejected and my note on why |
| my_decision | 'approved', 'rejected' or NULL (not decided by me) |
| risk_note | the Risk agent's explanation |
| thesis | the reasoning behind the idea |
| days_held | trading days since the idea, at scoring time |
| ret_pct, spy_pct, alpha_pct, beat_spy | latest score vs SPY (NULL until scored) |
| est_pnl_usd | estimated profit/loss in US$ for executed trades (fill_value x ret_pct / 100) |

### v_trades: executed trades only
idea_id, ticker, company, sector, action, conviction, source, origin, qty, planned_price, fill_price, fill_value,
filled_at, filled_date, filled_month, **slippage_pct** (how much worse than planned the fill was, %;
positive = paid more on a BUY or received less on a SELL), days_held, ret_pct, spy_pct, alpha_pct, beat_spy, est_pnl_usd.

### v_decisions: ideas I approved or rejected
idea_id, ticker, sector, action, conviction, source, origin, status, my_decision ('approved'/'rejected'),
decided_at, decided_date, decision_note, ret_pct, spy_pct, alpha_pct, beat_spy.

### v_idea_results: scored ideas only
Same columns as v_ideas, only rows with a score (ret_pct not NULL).

### v_idea_horizons: results at fixed horizons (5, 20 and 60 trading days after the idea)
One row per idea and horizon that is old enough (too-young ideas are left out, never counted as misses).
idea_id, created_date, ticker, sector, action, conviction, source, origin, status, my_decision, entry_date,
**pre5_pct** (the stock's 5-day return before the idea), **horizon_days** (5, 20 or 60), ret_pct, spy_pct, alpha_pct,
**hit** (1 if alpha_pct > 0). Use this for "after 20 days" or calibration questions: always filter on one horizon_days.

### v_ai_costs: one row per run that used AI tokens
run_id, agent (research, analyst, debate, reporting, market_read, explain, tutor, ask...), model, started_at,
run_date, run_month (YYYY-MM), input_tokens, output_tokens, **cost_usd** (estimated US$).

## Raw tables (only if the views lack something)

- **runs**: every agent run. id, agent, started_at, model, input_tokens, output_tokens, raw_output (JSON text; avoid).
- **ideas**: the ideas (as in v_ideas but raw; source can be NULL for old research ideas). Also req_qty, req_value,
  req_pct (the size I asked for on my own ideas) and override_rules (1 if I let it exceed my risk rules).
- **idea_scores**: idea_id, scored_at, days_held, ret_pct, spy_pct, alpha_pct, beat_spy.
- **idea_outcomes**: one row per idea: entry_date, pre5_pct, ret_5/spy_5/alpha_5, ret_20/..., ret_60/... (wide form of v_idea_horizons).
- **tickers**: ticker, name, sector, industry, updated_at.
- **daily_picks**: one row per day the Daily pick ran: pick_date, status ('picked' or 'no_pick'), ticker, score (0..1 fit to the research playbook), n_matched, n_checked, idea_id (its idea in v_ideas, source 'playbook'). "Daily pick ideas" = `v_ideas WHERE source = 'playbook'`.
- **model_prices**: model, input_per_m, output_per_m (US$ per million tokens).
- **ask_feedback**: created_at, question, sql, rating (1 good, -1 bad) for this feature.

## Out of scope

Live or market data (prices, P/E, news, "what will NVDA do") is not in this database. For those, the answer is:
not answerable here; use the Workspace page.

## Examples

Q: How many ideas has the firm had?
```sql
SELECT COUNT(*) AS ideas FROM v_ideas;
```

Q: How many ideas are waiting for my approval?
```sql
SELECT COUNT(*) AS waiting FROM v_ideas WHERE status = 'pending_approval';
```

Q: How many ideas came from each agent?
```sql
SELECT source, COUNT(*) AS ideas FROM v_ideas GROUP BY source ORDER BY ideas DESC, source;
```

Q: Which tickers get the most ideas?
```sql
SELECT ticker, COUNT(*) AS ideas FROM v_ideas GROUP BY ticker ORDER BY ideas DESC, ticker LIMIT 10;
```

Q: Show my approvals and rejections by month.
```sql
SELECT substr(decided_at, 1, 7) AS month, my_decision, COUNT(*) AS decisions
FROM v_decisions GROUP BY month, my_decision ORDER BY month, my_decision;
```

Q: What share of the ideas I decided on did I approve?
```sql
SELECT ROUND(100.0 * SUM(my_decision = 'approved') / COUNT(*), 2) AS approval_rate_pct FROM v_decisions;
```

Q: Do my rejections beat the AI's ideas?
```sql
SELECT 'rejected by me' AS grp, ROUND(AVG(alpha_pct), 2) AS avg_alpha_pct, COUNT(*) AS scored_ideas
FROM v_ideas WHERE my_decision = 'rejected' AND alpha_pct IS NOT NULL
UNION ALL
SELECT 'all AI ideas', ROUND(AVG(alpha_pct), 2), COUNT(*)
FROM v_ideas WHERE origin = 'ai' AND alpha_pct IS NOT NULL;
```

Q: Are my own ideas better than the AI's?
```sql
SELECT origin, COUNT(*) AS scored_ideas, ROUND(AVG(ret_pct), 2) AS avg_return_pct,
       ROUND(AVG(alpha_pct), 2) AS avg_alpha_pct, ROUND(AVG(beat_spy) * 100, 2) AS hit_rate_pct
FROM v_idea_results WHERE origin IN ('ai', 'you') GROUP BY origin ORDER BY origin;
```

Q: Which agent had the best hit rate in the last 30 days?
```sql
SELECT source, COUNT(*) AS scored_ideas, ROUND(AVG(beat_spy) * 100, 2) AS hit_rate_pct
FROM v_idea_results WHERE created_at >= datetime('now', '-30 days')
GROUP BY source ORDER BY hit_rate_pct DESC, source;
```

Q: Does higher conviction mean better results?
```sql
SELECT conviction, COUNT(*) AS scored_ideas, ROUND(AVG(alpha_pct), 2) AS avg_alpha_pct
FROM v_idea_results GROUP BY conviction ORDER BY conviction;
```

Q: Which sector made the most money?
```sql
SELECT COALESCE(sector, 'Unknown') AS sector, ROUND(SUM(est_pnl_usd), 2) AS est_pnl_usd, COUNT(*) AS trades
FROM v_trades WHERE est_pnl_usd IS NOT NULL
GROUP BY COALESCE(sector, 'Unknown') ORDER BY est_pnl_usd DESC;
```

Q: Show slippage by ticker.
```sql
SELECT ticker, COUNT(*) AS trades, ROUND(AVG(slippage_pct), 3) AS avg_slippage_pct
FROM v_trades WHERE slippage_pct IS NOT NULL GROUP BY ticker ORDER BY avg_slippage_pct DESC, ticker;
```

Q: How much money went into trades each month?
```sql
SELECT filled_month AS month, ROUND(SUM(fill_value), 2) AS traded_usd, COUNT(*) AS trades
FROM v_trades GROUP BY filled_month ORDER BY filled_month;
```

Q: How much have I spent on AI this month?
```sql
SELECT ROUND(SUM(cost_usd), 4) AS ai_cost_usd FROM v_ai_costs WHERE run_month = strftime('%Y-%m', 'now');
```

Q: AI spend by agent.
```sql
SELECT agent, COUNT(*) AS runs, ROUND(SUM(cost_usd), 4) AS cost_usd
FROM v_ai_costs GROUP BY agent ORDER BY cost_usd DESC, agent;
```

Q: Daily AI cost over the last 14 days.
```sql
SELECT run_date, ROUND(SUM(cost_usd), 4) AS cost_usd
FROM v_ai_costs WHERE started_at >= datetime('now', '-14 days') GROUP BY run_date ORDER BY run_date;
```

Q: Which rejected ideas would have made money?
```sql
SELECT idea_id, ticker, action, ROUND(ret_pct, 2) AS ret_pct, decision_note
FROM v_decisions WHERE my_decision = 'rejected' AND ret_pct > 0 ORDER BY ret_pct DESC;
```

Q: List the trades where I wrote a note mentioning "earnings".
```sql
SELECT idea_id, ticker, my_decision, decision_note
FROM v_decisions WHERE decision_note LIKE '%earnings%' ORDER BY idea_id;
```
