# Changelog

The firm was built in steps on top of a working core: Research, Risk, human approval, Execution, Performance and
Reporting, plus the Streamlit control room. Each step had a written spec, a plan I approved, mock-mode tests and a
regression check.

## 11. Daily pick
- A playbook learned from your research documents. Patterns need 2 or more documents, quotes are verbatim, and
  ideas that can't be checked are listed. An optional AI refinement shows its cost first.
- One stock a day: it screens about 40 stocks, gives no forced pick, and writes a full analysis. The pick becomes
  a `pending_risk` idea that still needs approval.
- Delivery by Telegram and/or email, with an outbox copy, a test message and a short or full style. Nothing is
  sent unless you ask, a channel is set up, and it isn't mock mode.
- New page, CLI commands and a morning batch step. Picks are scored like every other idea.

## 10. GitHub-ready
- A secrets scan of the repo and its history (clean). The `.gitignore` is tightened.
- `python main.py demo-seed` and "Load demo data": six months of labelled demo data.
- Keyless live demo for Streamlit Community Cloud: mock mode is locked and a banner explains it.
- Recruiter README, plus `docs/DEVELOPER.md`, `docs/DEPLOY.md` and `docs/CASE_STUDY.md`.
- Pinned dependencies, ruff, a GitHub Actions CI workflow, the MIT license and issue templates.

## 9. Model lab (model tournament)
- Every Research, Analyst and debate run freezes its exact input. Eval sets are spread across dates and regimes.
- Prompts are versioned as files. The contestants are models × prompt versions × modes.
- A capped runner with a dry run. Scoring covers format, fact-check, consistency, outcomes and cost per idea.
- Leaderboard, a cost-vs-quality chart, side-by-side outputs, promote/rollback, and a methods-and-limits report.

## 8. Public track record
- A static GitHub Pages site: firm vs S&P 500, the scorecard, every trade and every scored idea.
- A privacy allow-list (no keys, IDs or $ amounts; notes only if I opt in). Mock data is refused unless it is a
  watermarked demo.
- A share card and a weekly post draft. Pushes only the site folder, and only when I opt in.

## 7. Calibration coach (Insights)
- Outcomes at fixed horizons (5, 20 and 60 trading days). Young ideas are never counted as misses.
- Calibration by source and conviction: Wilson and bootstrap intervals, Spearman correlation, Brier score, and
  honest sample-size gates.
- A decision coach for my own habits: approval value, overrides, chasing, disposition effect, sizing and notes.

## 6. Ask your data
- Text-to-SQL over business-friendly views. Read-only: the SQL is checked in code, the connection is read-only, and
  queries are capped at 1,000 rows and 5 seconds.
- 25-question evaluation set (100%). Each answer has thumbs-up/down feedback and a CSV / Power BI export.

## 5. Learning space
- 36 lessons with quizzes, a glossary with tooltips, an education-only AI tutor, missions, Beginner mode and
  "Explain this simply".

## 4. Professional theme
- A design system with light and dark tokens (contrast tested), a global header, ticker tape, command bar, a
  Morning brief home page and consistent charts.

## 3. Bull vs Bear debate
- Two debaters, rebuttals, a code fact check of every cited number, and a judge. A debate can turn into a
  proposal that still needs approval.

## 2. Deep research
- Peers, earnings, technicals and ownership in Workspace tabs, plus a compact research pack for the Analyst.

## 1. Market pulse
- Indices, sectors, macro and breadth, plus a rule-based market regime that feeds Research.
