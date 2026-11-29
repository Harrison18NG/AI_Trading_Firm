You are working on my project "AI Trading Firm" (Python, Streamlit, SQLite, Alpaca PAPER trading). Read CLAUDE.md first and follow its rules. Before writing code, read app.py, ui/theme.py, ui/common.py, ui/workspace.py, ui/market_pulse.py, ui/pages.py (Morning Brief/Today, Approvals), services.py and db.py. Then show me a short plan, the lesson outline (titles only) and WAIT for my OK.

GOAL: Make the app usable and educational for complete beginners: people who are not technical and have never heard of P/E, RSI or diversification. They should be able to learn trading and investing basics inside the app, understand every number they see, and practise safely with paper money.

IMPORTANT, EDUCATION NOT ADVICE: everything here is general education. Never tell a user what they personally should buy or sell. Show a short, friendly disclaimer in the Learn area and on the AI tutor ("General information only, not financial advice. Consider your own situation or speak to a licensed adviser."). Keep content accurate, balanced about risk, and free of hype.

1) LEARN HUB: new "Learn" section in the navigation
- Lessons stored as Markdown files in learn/lessons/ (one file per lesson, front-matter: id, title, level, minutes, module,
  prerequisites, glossary_terms). The app renders them; I can edit content without touching code.
- Beginner learning path, in modules (draft the lessons, 5-8 minute reads, plain English, short paragraphs, everyday analogies,
  one worked example using a real-looking stock, and a "Key takeaways" box):
  M1 Market basics: what a stock is; how the stock market works; ETFs and index funds; how prices move; bull vs bear markets.
  M2 Reading a stock: market cap; revenue, profit and margins; P/E and forward P/E; EPS; dividends; debt; growth.
  M3 Reading charts: candlesticks; volume; moving averages; trends, support and resistance; RSI and MACD (what they can and can't tell you).
  M4 Risk and money management: diversification; position sizing; stop-losses; volatility and drawdown; why the firm keeps cash.
  M5 The market around you: sectors; interest rates and the 10Y yield; VIX and fear; risk-on vs risk-off; earnings season.
  M6 Investor psychology: FOMO, loss aversion, overconfidence, chasing headlines; how to make a plan and keep a journal.
  M7 Using this app: how the agents work; how to read an Analyst note and a bull-vs-bear debate; how to judge AI output;
  why every trade needs your approval.
- Each lesson ends with a 3-5 question quiz (multiple choice, with an explanation for every answer). Quizzes live in the
  lesson file or a matching YAML/JSON file.
- Progress tracking in SQLite (new tables: lesson_progress, quiz_attempts): completed lessons, quiz scores, current streak.
  Learn home shows the path, progress bars per module, "continue where you left off", and suggested next lesson.
- A "Try it in the app" button on relevant lessons that opens the matching page (e.g. the RSI lesson opens the Workspace
  Technicals tab for SPY; the diversification lesson opens Portfolio).

2) GLOSSARY AND "WHAT DOES THIS MEAN?" EVERYWHERE
- learn/glossary.json: 80+ terms (P/E, EPS, market cap, beta, RSI, MACD, drawdown, Sharpe ratio, alpha, slippage, ETF, VIX,
  yield, margin, free cash flow, etc.). Each term: plain-English definition (1-2 sentences), why it matters, a simple example,
  "good/bad?" guidance where honest (e.g. "a high P/E isn't automatically bad"), and the related lesson.
- A searchable Glossary page.
- Tooltips: every metric label in Key statistics, Peers, Earnings, Technicals, Market Pulse, Portfolio, Performance and the
  scorecard gets a help icon showing the glossary definition (use Streamlit's help= or a small popover). One helper in
  ui/common.py, e.g. term_help("pe_ttm"), so it's consistent.

3) "EXPLAIN THIS" AI BUTTON (cheap, Haiku)
- On the Workspace (quote, chart, each tab), Market Pulse and Analyst/debate notes: a small "Explain this simply" button.
  It sends ONLY the numbers shown on that tile plus the relevant glossary entries to Claude Haiku (config.REPORT_MODEL)
  and returns a plain-English explanation for a beginner (max ~150 words): what the numbers say, what they don't say,
  and one question the user could ask themselves. Never a buy/sell recommendation. Cache by tile + data; show cost.
- Mock mode returns canned explanations.

4) AI TUTOR CHAT
- A chat page ("Ask the tutor") for questions like "What's the difference between an ETF and a stock?" or "Why did the
  Analyst lower conviction because of earnings?".
- Grounded answers: retrieve the most relevant lesson sections and glossary entries (simple keyword/TF-IDF search is
  fine; no paid vector database) and pass them to Haiku with instructions to answer from them, cite the lesson, and say
  when something isn't covered. Can also see the current page context if the user opened it from a page.
- Guardrails in the system prompt: education only, no personal advice, no guarantees, encourage diversification and
  risk awareness, decline to predict prices.
- Limit cost: max tokens per answer, keep the last ~6 turns, show the running cost of the session.

5) BEGINNER MODE
- A "Beginner mode" switch (header settings popover), ON by default for new users, stored in session/settings.
- When on: plain-English labels next to jargon (e.g. "P/E (price vs profit)"), help icons always visible, advanced tabs
  (Ownership, MACD details, debate rebuttals) collapsed behind "Show advanced", and a one-line "what am I looking at?"
  intro at the top of each page linking to the matching lesson.
- Guided first run: a short welcome tour (3-5 steps) explaining the Morning Brief, Workspace, Approvals and Learn,
  plus a "Start with lesson 1" button.

6) LEARN BY DOING (paper-trading missions)
- learn/missions.json: 6-10 practical missions tied to lessons, checked automatically from the database where possible,
  e.g. "Add 3 stocks from different sectors to your watchlist", "Read one Analyst note and write a note on whether you
  agree", "Submit your own idea with a position size of 2% or less", "Reject a trade and explain why", "Run a bull-vs-bear
  debate and check its fact-check badges", "Review your first weekly report". Show progress and simple badges.
- Missions only use the paper account and never place or approve trades automatically.

7) TESTS AND CHECKS
- Tests: lesson and glossary files load and validate (required fields, every quiz has one correct answer, every
  glossary_terms entry exists), progress tracking, mission completion checks with mock data, tutor retrieval returns the
  right lesson for sample questions, and the Explain/tutor prompts contain the education-only guardrail.
- Run pytest and python main.py daily --mock; open the Learn hub, a lesson, a quiz, the glossary, the tutor and every
  page with Beginner mode on and off, in mock mode.
- README: a "Learning space" section, and a note that lesson content is general education and should be reviewed.

DONE WHEN: a beginner can follow the path, pass quizzes, hover any metric to understand it, ask the tutor, use "Explain this"
on real data, and complete missions with paper money; Beginner mode simplifies the app; nothing else broke; tests pass.
At the end, list the files you changed, the lesson list, the cost of a typical Explain and tutor answer, and anything you
couldn't finish.
