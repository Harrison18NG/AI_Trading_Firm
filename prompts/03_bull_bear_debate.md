You are working on my project "AI Trading Firm" (Python, Streamlit, SQLite, Alpaca PAPER trading). Read CLAUDE.md first and follow its rules: paper trading only, never auto-approve or send trades, never read or print .env, logic goes in agents/ and services.py (UI only displays), every function needs a mock path and must fail gracefully, follow the theme and chart style in ui/theme.py and ui/charts.py.

Before writing code, read agents/analyst.py (especially gather, fact_sheet, parse_proposal, apply_earnings_rule and run), research_data.py, market_pulse.py, services.py (run_analyst, analyst_notes, send_proposal, challenge_idea), agents/performance.py and ui/workspace.py (the AI Research tab). Then show me a short plan and WAIT for my OK.

TASK: Upgrade the Analyst into a TradingAgents-style debate: a Bull analyst and a Bear analyst argue from the same facts, then a senior Portfolio Manager judge decides. Keep the current quick note as a cheaper option.

1) NEW AGENT: agents/debate.py (reuse analyst.gather and analyst.fact_sheet; do not duplicate data code)
Flow:
a) FACTS: build the fact sheet exactly as the Analyst does today (prices, fundamentals, peers, earnings, technicals, ownership, market regime, headlines, optional user context).
b) OPENING CASES (two independent calls, can run in parallel): a Bull analyst and a Bear analyst each return JSON:
   {"stance": "bull"|"bear", "headline": "...", "arguments": [{"point": "...", "evidence": "...", "strength": 1-5}],
    "biggest_risk_to_my_case": "...", "confidence": 1-5}
   3-5 arguments each. Every argument must cite a specific number or fact from the fact sheet. No invented data.
c) REBUTTALS (configurable rounds, default 1, max 2): each side sees the other's case and returns JSON
   {"rebuttals": [{"against": "<their point>", "response": "...", "evidence": "..."}], "concessions": ["points I accept"]}.
d) FACT CHECK (code, not AI): extract every number cited in the evidence fields and check it appears in the fact sheet
   (allow rounding, e.g. 12.34 vs 12.3, and % vs fraction). Mark each argument verified / unverified. Unverified claims
   are shown to the judge and in the UI.
e) JUDGE (Portfolio Manager, Sonnet): sees facts, both cases, rebuttals, fact-check results, the market regime and, if one
   exists, my previous note on this ticker. Writes a Markdown note with these sections:
   ## Verdict (**View:** Bullish/Neutral/Bearish · **Conviction:** n/5 · **Winner of the debate:** Bull/Bear/Draw)
   ## Strongest bull arguments   ## Strongest bear arguments
   ## Where the debate was decided (the 1-3 points that tipped it, and why)
   ## Scenarios (bull / base / bear: what would have to happen and the signposts to watch; no invented price targets)
   ## Changes since the last note (only if a previous note exists: view, conviction and what new facts moved it)
   ## What would change this view   ## Data limitations
   Then a <proposal>{...}</proposal> in the same format parse_proposal already handles. Unverified claims must not be
   relied on. Use NONE when the debate is close.
f) Apply the existing earnings rule (apply_earnings_rule) after the judge, exactly as the Analyst does.

Models and cost:
- Config in config.py: DEBATE_MODEL (debaters, default claude-haiku-5-5) and JUDGE_MODEL (default claude-sonnet-5-5),
  both overridable in .env. DEBATE_ROUNDS default 1.
- Set max_tokens on every call. Track tokens per step and total estimated cost (Sonnet $2/$10, Haiku $0.10/$0.50 per
  million input/output tokens; keep prices in one dict in config.py). Target under US$0.10 per debate with 1 round.
- Mock mode: deterministic fake bull/bear/judge output so the whole flow is testable for free.

2) SERVICES
- services.run_debate(ticker, context="", rounds=None, mock=False): runs the debate, logs one run with agent="debate"
  and the full transcript in raw_output (facts, cases, rebuttals, fact-check, verdict, note, proposal, usage per step,
  previous_run_id). Returns the result.
- analyst_notes() and send_proposal() must work for both agent="analyst" and agent="debate" runs (add a "mode" field:
  "quick" or "debate").
- challenge_idea(): add a debate option. My thesis becomes the opening case for my side (Bull if I want to BUY, Bear if
  I want to SELL); the AI writes the opposing case and rebuttal; the judge decides whether my idea holds up.
- Scorecard (agents/performance.py): split "Analyst: trade proposals" into "Analyst: quick note" and
  "Analyst: debate" so I can see which mode picks better trades.

3) UI: AI Research tab in ui/workspace.py
- A mode selector: "Quick note (~US$0.04)" | "Bull vs Bear debate (~US$0.08)", plus a rounds selector (1 or 2) for debate.
- Debate result layout:
  - Verdict banner at the top: view, conviction, debate winner, proposal pill, total cost.
  - Two columns, Bull (left) and Bear (right): headline, arguments as cards with a strength meter, the evidence, and a
    verified / unverified badge from the fact check. Use the existing UP/DOWN colours for the two sides consistently.
  - Rebuttals section underneath (expandable), showing who conceded what.
  - The judge's note in full, then "Send to pipeline" (existing behaviour; still goes through Risk and my approval).
  - Expanders for the fact sheet and the per-step token usage.
- Past notes list shows both modes with a small "quick" / "debate" chip.
- The "Ask AI to challenge it first" option in the New trade idea dialog gets a choice: quick review or full debate.

4) CLI
python main.py debate TICKER [--rounds 2] prints both cases, the fact check, the verdict note and the cost (works with --mock).

5) TESTS AND CHECKS
- tests/test_debate.py: fact-check number matching (rounding, %, missing numbers), JSON parsing of malformed model output
  (must degrade gracefully, never crash), rounds capped at 2, mock debate end-to-end, earnings rule still applied,
  challenge_idea debate mode puts my thesis on the correct side.
- Run pytest, python main.py debate NVDA --mock, python main.py analyze NVDA --mock, python main.py daily --mock, and
  confirm the Workspace AI Research tab and the New trade idea dialog work in mock mode.
- Add a "Bull vs Bear debate" section to README.md (how it works, costs, how to read the fact-check badges).

DONE WHEN: a debate runs end-to-end in mock mode and with real keys, unverified numbers are flagged, the judge's note has
all sections, proposals from debates flow through Risk and Approvals like any other idea, the scorecard separates the
two Analyst modes, all tests pass, and nothing else broke. At the end, list the files you changed, the real cost of one
debate if you ran one, and anything you couldn't finish.
