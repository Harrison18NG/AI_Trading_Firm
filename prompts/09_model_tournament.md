You are working on my project "AI Trading Firm". Read CLAUDE.md first and follow its rules. Before writing code, read agents/research.py, agents/analyst.py, agents/debate.py, services.py, db.py, agents/performance.py, analytics/ (calibration) and config.py. Then show me a short plan and WAIT for my OK. Keep costs visible and capped.

GOAL: An AI evaluation harness that compares models and prompt versions on the SAME inputs and ranks them on quality,
accuracy and cost: a "model tournament". It should be reproducible and honest about its limits.

1) FROZEN INPUTS
- From now on, save the exact fact sheet / snapshot each Research and Analyst run used (new table eval_inputs: id,
  created_at, kind research|analyst, ticker(s), as_of date, payload JSON, hash). This makes every future decision replayable.
- tools/build_eval_set.py: create an evaluation set from saved inputs (choose N research snapshots and M analyst fact
  sheets, spread across dates and market regimes); save as evals/sets/<name>.json.

2) CONTESTANTS: evals/contestants.yaml
- Each contestant = model + prompt version + mode, e.g. research_haiku_v1, research_sonnet_v1, research_sonnet_v2
  (prompt variant), analyst_quick_sonnet, debate_haiku_judge_sonnet.
- Prompt versions live in prompts/agents/<agent>_<version>.md so prompts are versioned like code; current prompts become v1.

3) RUNNER: tools/tournament.py
- Runs every contestant on every input in an eval set (with a --max-cost USD cap and a dry-run that prints the estimated
  cost first; ask for confirmation above US$2).
- Records per output: parsed OK?, number of ideas, conviction, actions, unverified-claim count (reuse the debate fact
  checker), tokens, cost, latency. Save everything to new tables tournament_runs / tournament_outputs.
- Scoring:
  - Immediate quality: format validity, fact-check pass rate, evidence count, consistency (run each contestant twice on 5
    inputs; same input -> similar decisions?).
  - Outcome quality, once forward data exists: alpha and hit rate at 5/20 trading days after each input's as_of date
    (reuse performance/calibration code), conviction-vs-alpha correlation.
  - Efficiency: cost per idea, latency.
- Limits to state clearly in the report: small samples, overlapping market periods, and that models may have seen
  post-as_of information in training (look-ahead risk for historical inputs; inputs captured live are clean).

4) LEADERBOARD
- New "Model lab" page (Setup section): leaderboard table (rank, contestant, fact-check pass %, format %, consistency,
  alpha, hit rate, cost per idea, n), filters by agent/eval set/horizon, a cost-vs-quality scatter (one point per contestant,
  labelled), and drill-down to compare two contestants' outputs side by side on the same input.
- "Promote" button: sets a contestant as the default in config (writes to a settings file, not .env), with a confirmation.
- python main.py tournament --set <name> [--dry-run] [--max-cost 1.00] and python main.py leaderboard.
- Report: reports/tournament_<date>.md with the leaderboard, method and limits (good material for a blog post).

5) TESTS
- Mock contestants with deterministic outputs; tests for the cost cap and dry-run, scoring functions, consistency metric,
  frozen-input hashing, leaderboard ordering, and promote/rollback.
- Run pytest, python main.py tournament --set demo --mock, and open Model lab in mock mode.

DONE WHEN: I can freeze inputs, run a capped tournament, see a leaderboard and side-by-side outputs, promote a winner,
and read a methods-and-limits report; tests pass; README has a "Model lab" section; nothing else broke. List changed
files, the cost of a typical tournament and anything you couldn't finish.
