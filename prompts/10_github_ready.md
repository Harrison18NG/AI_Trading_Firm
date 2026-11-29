You are working on my project "AI Trading Firm". Read CLAUDE.md first and follow its rules. Read the whole repository structure, README.md, requirements.txt, .gitignore, tests/ and docs/. Then show me a short plan (including a draft README outline) and WAIT for my OK.

GOAL: Make the repository recruiter-ready: within 30 seconds a recruiter understands what this is and why it's impressive,
and within 2 minutes they can try it live without any keys.

1) SAFETY FIRST
- Scan the repo and git history for secrets (API keys, .env content, tokens) and personal data; list anything found and
  stop for my decision before changing history. Confirm .gitignore covers .env, firm.db, *.db backups, reports/, logs/,
  .pytest_cache/, __pycache__/, .idea/, .vscode/ (keep docs/ and prompts/).
- Remove firm_backup_before_risk.db from the repo folder (move to a backups/ folder that is ignored).

2) DEMO MODE THAT LOOKS REAL
- A seeded demo dataset (clearly labelled "Demo data") with ~6 months of synthetic ideas, decisions, trades, reports,
  analyst notes, a debate, Ask-your-data history and Insights, so every page looks full in mock mode.
- python main.py demo-seed creates it; the app offers "Load demo data" when the database is empty in mock mode.

3) LIVE DEMO
- Make the app deployable to Streamlit Community Cloud in mock/demo mode with no secrets: a requirements file that installs
  cleanly on Linux, an entry point, a config that forces mock mode when keys are absent, and a banner "Live demo with
  synthetic data. Run locally with your own keys for live paper trading."
- Step-by-step deployment instructions in docs/DEPLOY.md (I will click the buttons).

4) README FOR RECRUITERS (rewrite README.md; move developer details to docs/DEVELOPER.md)
- Title + one-line pitch: "A simulated trading firm run by 7 AI agents, with a human portfolio manager approving every trade,
  and a scorecard that measures whether the AI actually beats the market (and me)."
- Badges: tests passing (GitHub Actions), Python version, licence, live demo link, track record link.
- A 20-30 second GIF or 3-4 screenshots (Morning Brief, Workspace, debate, Insights) in docs/screenshots/.
- "Why I built this" (3 sentences), Key features (short bullets grouped: AI agents, analytics, safety & governance, learning),
  Architecture diagram (Mermaid: data sources -> agents -> human approval -> paper broker -> performance/insights),
  Tech stack, "Try it in 2 commands" (mock mode), Results so far (link to the track record and Ask-your-data eval accuracy),
  What I learned (5 bullets: technical and analytical), Roadmap, Disclaimer (paper trading, education, not advice).
- Honest note: "Built with AI-assisted development (Claude Code); I designed the system, wrote the specs, reviewed and
  tested every change."

5) ENGINEERING SIGNALS
- GitHub Actions workflow: on push/PR, set up Python, install requirements, run pytest in mock mode; add the badge.
- Pin dependency versions (requirements.txt) and add a pyproject or setup notes if helpful.
- Lint/format with ruff (add config; fix issues without changing behaviour).
- MIT LICENSE, a short CHANGELOG.md listing the updates (1-9), and issue templates are optional.

6) CASE STUDY
- docs/CASE_STUDY.md draft (800-1,200 words) for LinkedIn/Medium: problem, design, the human-in-the-loop decision,
  how I measure the AI (scorecard, calibration, model tournament), results so far with honest caveats, what surprised me,
  what's next. Leave [placeholders] where I need to add real numbers or personal reflections.

DONE WHEN: no secrets are in the repo or its history, the demo looks full, the app deploys in demo mode, the README is
recruiter-friendly with screenshots and badges, CI passes on GitHub, and the case study draft exists. List changed files
and the exact steps I need to do on GitHub and Streamlit Cloud.
