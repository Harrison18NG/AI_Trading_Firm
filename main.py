"""Terminal version of the AI trading firm. (For the app: streamlit run app.py)

    python main.py pulse             # Market Pulse: regime, sectors, macro, breadth
    python main.py research          # Research agent proposes ideas (with the market context)
    python main.py risk              # Risk agent checks and sizes them
    python main.py approve           # YOU approve or reject each trade
    python main.py execute           # send YOUR approved trades to the paper account
    python main.py sync              # check fills and record the actual prices
    python main.py performance       # firm vs SPY + scorecard for every agent and you
    python main.py analyze NVDA      # Analyst deep dive on one ticker (FinRobot-style)
    python main.py research-pack NVDA  # peers, earnings, technicals, ownership summaries (no AI)
    python main.py debate NVDA       # Bull vs Bear debate + judge (add --rounds 2 for a second rebuttal round)
    python main.py ask "question"    # Ask your data: plain-English question -> read-only SQL, table
    python main.py report            # Reporting agent: daily report (--weekly for weekly)
    python main.py daily             # the morning routine: sync, research, risk, report
    python main.py watchlist         # show it; add/remove with: watchlist add AMD / watchlist remove TSLA
    python main.py ideas             # show the latest logged ideas
    python main.py rules             # show the current risk rules

Add --mock to any command for a free test with fake data and no keys.
"""
import argparse
import json
import sys

import config
import services as svc
from agents import risk


def cmd_research(mock):
    print(f"Fetching data for {len(config.watchlist())} tickers and asking the Research agent{' (MOCK)' if mock else ''}...")
    r = svc.run_research(mock)
    print(f"Snapshot as of {r['as_of']}: {r['n_tickers']} tickers, {r['n_headlines']} headlines")
    if r.get("regime"):
        print(f"Market context: {r['regime']['summary']} (score {r['regime']['score']:+d})")
    print(f"\nMarket view: {r['market_view']}\n")
    for i, idea in enumerate(r["ideas"], 1):
        print(f"{i}. {idea['action']} {idea['ticker']}  (conviction {idea['conviction']}/5)")
        print(f"   Thesis:   {idea['thesis']}")
        print(f"   Evidence: {'; '.join(idea['evidence'])}")
        print(f"   Risks:    {idea.get('risks', '')}\n")
    if not r["ideas"]:
        print("No ideas today.\n")
    if r["problems"]:
        print("Rejected by format checks:", *r["problems"], sep="\n  - ")
    if r["usage"]:
        print(f"Tokens: {r['usage']['input_tokens']} in / {r['usage']['output_tokens']} out")
    print(f"Logged as run #{r['run_id']}. Next: python main.py risk{' --mock' if mock else ''}")


def cmd_risk(mock):
    r = svc.run_risk(mock)
    p = r["portfolio"]
    print(f"Portfolio: equity ${p.equity:,.0f}, cash ${p.cash:,.0f}, {len(p.positions)} open positions"
          f"{' (MOCK)' if mock else ''}")
    print(f"Rules: {json.dumps(r['rules'])}\n")
    if not r["decisions"] and not r["stop_sells"]:
        print("Nothing to review: no pending ideas and no stop-losses hit.")
        return
    for d in r["decisions"]:
        mark = "PASS" if d["status"] == "pending_approval" else "REJECT"
        print(f"[{mark}] #{d['idea_id']} {d['action']} {d['ticker']} (conv {d['conviction']}): {d['note']}")
    for s in r["stop_sells"]:
        print(f"[STOP] SELL {s['qty']} {s['ticker']}: {s['note']}")
    passed = sum(d["status"] == "pending_approval" for d in r["decisions"]) + len(r["stop_sells"])
    print(f"\n{passed} trade(s) waiting for your approval. Next: python main.py approve{' --mock' if mock else ''}")


def _ask(prompt):
    try:
        return input(prompt).strip()
    except EOFError:
        return "q"


def cmd_approve(mock):
    rows = svc.ideas_with_status("pending_approval", mock)
    if not rows:
        print("Nothing waiting for approval.")
        return
    print(f"{len(rows)} trade(s) waiting for your decision.\n"
          "For each: a = approve, r = reject, s = skip for now, q = quit\n")
    approved = rejected = 0
    for r in rows:
        print("=" * 70)
        tag = "STOP-LOSS " if r.get("source") == "stop_loss" else ""
        value = (r["qty"] or 0) * (r["risk_price"] or 0)
        print(f"#{r['id']}  {tag}{r['action']} {r['qty']} x {r['ticker']}  (~${value:,.0f})"
              f"   conviction {r['conviction']}/5")
        print(f"Thesis:   {r['thesis']}")
        ev = json.loads(r["evidence"] or "[]")
        if ev:
            print(f"Evidence: {'; '.join(ev)}")
        if r["risks"]:
            print(f"Risks:    {r['risks']}")
        print(f"Risk desk: {r['risk_note']}")
        choice = ""
        while choice not in ("a", "r", "s", "q"):
            choice = _ask("Decision [a/r/s/q]: ").lower()
        if choice == "q":
            break
        if choice == "s":
            continue
        note = _ask("Note (why? optional, Enter to skip): ")
        note = "" if note == "q" else note
        svc.decide(r["id"], choice == "a", note)
        approved += choice == "a"
        rejected += choice == "r"
        print(f"-> {'APPROVED' if choice == 'a' else 'REJECTED'}\n")
    print(f"\nDone: {approved} approved, {rejected} rejected. Next: python main.py execute{' --mock' if mock else ''}")


def cmd_execute(mock):
    rows = svc.ideas_with_status("approved", mock)
    if not rows:
        print("No approved trades to send. Run: python main.py approve")
        return
    is_open, next_open = svc.market_clock(mock)
    print(f"PAPER account. Market is {'OPEN' if is_open else 'CLOSED - orders will wait for the open at ' + next_open}.\n")
    for r in rows:
        print(f"  #{r['id']}  {r['action']} {r['qty']} x {r['ticker']}  (~${r['qty'] * r['risk_price']:,.0f})")
    if _ask(f"\nSend these {len(rows)} market order(s)? [y/n]: ").lower() != "y":
        print("Cancelled. Nothing was sent.")
        return
    for r, ok, msg in svc.execute_approved(mock):
        print(f"  {'SENT  ' if ok else 'FAILED'} #{r['id']} {r['action']} {r['qty']} {r['ticker']}  [{msg}]")
    print("\nCheck fills later with: python main.py sync" + (" --mock" if mock else ""))


def cmd_sync(mock):
    res = svc.sync_orders(mock)
    if not res:
        print("No open orders to check.")
    for r, state, detail in res:
        print(f"  {state.upper():8} #{r['id']} {r['action']} {r['qty']} {r['ticker']} {detail}")


def cmd_performance(mock):
    print(f"Loading prices and account history{' (MOCK)' if mock else ''}...\n")
    out = svc.run_performance(mock)
    port, firm, spy, card = out["portfolio"], out["firm"], out["spy"], out["scorecard"]
    print("=" * 70 + "\n1. FIRM vs S&P 500 (SPY)\n" + "=" * 70)
    print(f"Equity ${port.equity:,.0f} | cash ${port.cash:,.0f} ({port.cash / port.equity * 100:.0f}%) | "
          f"{len(port.positions)} positions")
    if firm.get("days", 0) < 2:
        print("Not enough account history yet (needs 2+ trading days).")
    else:
        for k in ("total_ret_%", "max_drawdown_%", "sharpe"):
            print(f"  {k:16} firm {firm.get(k, 'n/a')!s:>8}   SPY {spy.get(k, 'n/a')!s:>8}")
        if "sharpe" not in firm:
            print(f"  (Sharpe needs 20+ trading days; have {firm['days']})")
    stop = risk.load_rules()["stop_loss_pct"]
    for p in port.positions.values():
        print(f"    {p.ticker:6} {p.qty:>6g} sh  ${p.market_value:>10,.0f}  {p.unrealized_pl_pct:+6.2f}%  (stop at -{stop}%)")

    print("\n" + "=" * 70 + "\n2. SCORECARD: every idea vs SPY since the idea was made\n" + "=" * 70)
    if card.empty or card["scored"].sum() == 0:
        print("No ideas are old enough to score yet (each needs 1+ trading day after it was made).")
    else:
        print(card.fillna("-").to_string())
        print("\n  alpha = idea return minus SPY over the same days; hit rate = % of ideas that beat SPY")
    if not out["slippage"].empty:
        print(f"\n  Execution: {len(out['slippage'])} fills, average slippage {out['slippage'].mean():+.3f}%")
    print(f"\nSaved: {' and '.join(out['saved'])}")


def cmd_ideas(mock):
    df = svc.ideas_log(mock, limit=15)
    if df.empty:
        print("No ideas logged yet.")
    for _, r in df.iterrows():
        qty = f"{int(r['qty'])} sh" if r["qty"] == r["qty"] and r["qty"] else ""
        print(f"#{r['id']:<4} {r['created_at'][:16]}  {r['action']:4} {r['ticker']:6} "
              f"conv {r['conviction']}  {qty:8} [{r['status']}]")


def cmd_rules(_mock):
    print(f"Edit this file to change them (or use the Settings page in the app): {risk.RULES_PATH}\n")
    for k, v in risk.load_rules().items():
        print(f"  {k:28} {v}")


def cmd_analyze(mock, ticker=None):
    if not ticker:
        sys.exit("Which ticker? e.g. python main.py analyze NVDA")
    print(f"Analysing {ticker.upper()}{' (MOCK)' if mock else ''}...\n")
    r = svc.run_analyst(ticker, "", mock)
    print(r["note"])
    p = r["proposal"]
    if p["action"] in ("BUY", "SELL"):
        print(f"\nTrade proposal: {p['action']} {r['ticker']} (conviction {p['conviction']}/5). "
              "Send it to the pipeline from the Analyst page in the app.")
    print(f"\nSaved as run #{r['run_id']}.")


def cmd_pulse(mock):
    import pandas as pd

    print(f"Loading indices, sectors and macro{' (MOCK)' if mock else ''}...\n")
    p = svc.market_pulse(mock)
    r = p["regime"]
    if p.get("error"):
        print(f"!! {p['error']}")
    print("=" * 78 + f"\nMARKET REGIME: {r['label'].upper()}   score {r['score']:+d}   "
          f"({r['n_scored']}/{r['n_signals']} signals, prices as of {p.get('as_of') or 'n/a'})\n" + "=" * 78)
    print(r["summary"] + "\n")
    for s in r["signals"]:
        print(f"  {s['points']:+d}  {s['name']:<32} {s['value'] or 'n/a':>12}   {s['reading']}")

    def table(rows, cols):
        df = pd.DataFrame([{c: row.get(k) for c, k in cols.items()} for row in rows])
        return df.to_string(index=False, na_rep="-") if not df.empty else "  (unavailable)"

    cols = {"Ticker": "ticker", "Name": "name", "Last": "last", "1D %": "chg_1d", "5D %": "chg_5d",
            "1M %": "chg_1m", "3M %": "chg_3m", "vs50D %": "vs_50d", "vs200D %": "vs_200d",
            "20D vs SPY": "rel_20d_vs_spy"}
    print("\nINDICES\n" + table(p["indices"].values(), cols))
    sectors = sorted(p["sectors"].values(), key=lambda s: -(s.get("rel_20d_vs_spy") or -999))
    print("\nSECTORS (sorted by 20-day performance vs SPY)\n" + table(sectors, cols))
    print("\nMACRO\n" + table(p["macro"].values(), {"Symbol": "symbol", "Name": "name", "Last": "last",
                                                    "1D %": "chg_1d", "1M %": "chg_1m", "1M chg": "chg_1m_abs",
                                                    "As of": "as_of"}))
    b = p.get("breadth")
    if b:
        print(f"\nBREADTH (watchlist, {b['n']} tickers): {b['advancers']} up / {b['decliners']} down today; "
              f"{b['pct_above_50d']}% above 50D MA; {b['pct_above_200d'] if b['pct_above_200d'] is not None else 'n/a'}"
              f"% above 200D MA")
    else:
        print("\nBREADTH: unavailable")


def cmd_debate(mock, ticker=None, rounds=None):
    if not ticker:
        sys.exit("Which ticker? e.g. python main.py debate NVDA --rounds 2")
    print(f"Bull vs Bear debate on {ticker.upper()}{' (MOCK)' if mock else ''}...\n")
    r = svc.run_debate(ticker, "", rounds, mock)
    badge = {"verified": "[verified]", "unverified": "[UNVERIFIED]", "no_numbers": "[no number]"}
    for side in ("bull", "bear"):
        c = r["cases"][side]
        print("=" * 78 + f"\n{side.upper()} CASE: {c['headline']}  (confidence {c['confidence']}/5)\n" + "=" * 78)
        for i, a in enumerate(c["arguments"], 1):
            chk = a.get("check", {})
            extra = f" not in fact sheet: {', '.join(chk['unmatched'])}" if chk.get("unmatched") else ""
            print(f"{i}. [{a['strength']}/5] {a['point']}\n   evidence: {a['evidence']}\n"
                  f"   {badge.get(chk.get('status'), '')}{extra}")
        if c.get("biggest_risk_to_my_case"):
            print(f"   Biggest risk to this case: {c['biggest_risk_to_my_case']}")
        print()
    for i, rnd in enumerate(r["rebuttals"], 1):
        print("=" * 78 + f"\nREBUTTALS, ROUND {i}\n" + "=" * 78)
        for side, reb in rnd.items():
            for x in reb["rebuttals"]:
                print(f"{side.upper()} vs '{x['against'][:70]}': {x['response']}")
            for c in reb["concessions"]:
                print(f"{side.upper()} concedes: {c}")
        print()
    fc = r["fact_check"]
    print("=" * 78 + f"\nFACT CHECK: {fc['counts']['verified']} verified, {fc['counts']['unverified']} unverified, "
          f"{fc['counts']['no_numbers']} without numbers\n" + "=" * 78)
    for u in fc["unverified"]:
        print(f"  {u['side'].upper()}: {u['point'][:80]}  -> not in fact sheet: {', '.join(u['numbers'])}")
    print("\n" + "=" * 78 + "\nJUDGE'S NOTE\n" + "=" * 78 + "\n" + r["note"])
    p = r["proposal"]
    print(f"\nProposal: {p['action']}" + (f" (conviction {p['conviction']}/5)" if p["action"] != "NONE" else ""))
    for e in r["errors"]:
        print(f"!! {e}")
    print("\nCost by step:")
    for s in r["steps"]:
        print(f"  {s['step']:18} {s['model']:20} {s['input_tokens']:>6} in {s['output_tokens']:>6} out  ${s['cost']:.4f}")
    u = r["usage"]
    print(f"  {'TOTAL':18} {'':20} {u['input_tokens']:>6} in {u['output_tokens']:>6} out  ${u['cost']:.4f}")
    print(f"\nSaved as run #{r['run_id']}. Send the proposal from the Workspace > AI Research tab.")


def cmd_ask(mock, question=None):
    if not question:
        sys.exit('Ask a question, e.g. python main.py ask "Which agent had the best hit rate in the last 30 days?"')
    r = svc.ask_data(question, mock)
    if r["error"] and r["rows"].empty:
        print(f"!! {r['error']}")
    if not r["answerable"]:
        print(r["explanation"])
        return
    print(f"{r['explanation']}{' (MOCK: no AI was called)' if mock else ''}\n")
    print("SQL:\n" + "\n".join("  " + ln for ln in r["sql"].splitlines()) + "\n")
    if r["rows"].empty:
        print("(no rows)")
    else:
        print(r["rows"].head(50).to_string(index=False))
        if len(r["rows"]) > 50:
            print(f"... {len(r['rows'])} rows in total")
    u = r["usage"] or {}
    if u.get("cost"):
        print(f"\nCost ~US${u['cost']:.5f} · {u.get('calls', 1)} AI call(s) · {r['latency_s']}s"
              + (" · self-repaired" if r.get("repaired") else ""))


def cmd_insights(mock, horizon=20, recalc=False, demo=False):
    """Is the AI's conviction meaningful? What are my habits? Plain statistics, no AI, free."""
    use_demo = mock or demo
    if recalc and not use_demo:
        print(f"Recomputing 5/20/60-day outcomes from prices... {svc.compute_outcomes(mock)} ideas.\n")
    ins = svc.insights(mock, demo=use_demo)
    if ins["demo"]:
        print("*" * 78 + "\n*  SYNTHETIC DEMO DATA: made-up history to show how this works. Not real results.\n" + "*" * 78)
    elif ins["outcomes_at"] is None:
        print("No stored outcomes yet. Run `python main.py performance` (or add --recalc) first.\n")
    elif ins["n_with_outcomes"] == 0:
        print("Outcomes are stored, but no idea is 5+ trading days old yet, so everything is 'collecting data'.\n")
    print(f"{ins['n_ideas']} ideas, {ins['n_with_outcomes']} old enough for 5 days. Horizon: {horizon} trading days.\n")
    print("=" * 78 + "\nCALIBRATION: is conviction meaningful?\n" + "=" * 78)
    for src, res in ins["calibration"][horizon].items():
        print(f"{src:15} {res['summary']['verdict']}")
    c = ins["calibration"][horizon]["All AI"]["levels"]
    print("\nAll AI ideas by conviction (90% intervals):")
    for r in c.to_dict("records"):
        if r["n"]:
            print(f"  {r['conviction']}/5  n={r['n']:>3}  hit {r['hit_rate_%']:5.1f}% "
                  f"[{r['hit_lo_%']:.0f}-{r['hit_hi_%']:.0f}] vs {r['implied_%']:.0f}% implied   "
                  f"alpha {r['avg_alpha_%']:+.2f}% [{r['alpha_lo_%']:+.2f} to {r['alpha_hi_%']:+.2f}]")
        else:
            print(f"  {r['conviction']}/5  n=  0")
    print("\n" + "=" * 78 + "\nDECISION COACH: your habits\n" + "=" * 78)
    for f in ins["coach"][horizon]["findings"]:
        print(f"[{f['confidence']:>6}] {f['title']}: {f['finding']}")
    tips = ins["coach"][horizon]["tips"]
    print("\nCoach tips (education, not advice):" if tips else "\nNo coach tips yet: not enough data.")
    for k, t in enumerate(tips, 1):
        print(f"  {k}. {t['tip']}  (lesson: {t['lesson']})")
    print(f"\nSaved {svc.export_insights(ins).relative_to(config.BASE_DIR)} (for Power BI)")


def cmd_publish(mock, demo=False, push=False, auto=False, yes=False):
    """Build the public track record (docs/track-record). Optional: commit + push only that folder."""
    from publish import git_push
    from publish.track_record import PublishRefused

    try:
        out = svc.publish_track_record(mock, demo)
    except PublishRefused as e:
        sys.exit(f"!! {e}")
    print(("DEMO DATA build (watermarked, never pushed). " if out["demo"] else "")
          + f"Built {out['dir'].relative_to(config.BASE_DIR)}: {', '.join(out['files'])}")
    print(f"Since {out['since']} · {out['trades']} trades · {out['scored_ideas']} scored ideas. "
          f"Notes {'INCLUDED (PUBLISH_SHOW_NOTES=true)' if config.PUBLISH_SHOW_NOTES else 'kept private'}.")
    print(f"Open {out['dir'] / 'index.html'} to check it. LinkedIn draft: weekly_post.md; card: share.png")
    if auto:
        push = push or config.PUBLISH_AUTO_PUSH
        yes = True
        if not push:
            print("Not pushing (PUBLISH_AUTO_PUSH is off).")
    if not push:
        return
    try:
        remote = git_push.check()
        files = git_push.stage()
        if not files:
            print("Nothing changed in docs/track-record: nothing to push.")
            return
        print(f"\nThese files will be committed and pushed to '{remote}' (only {git_push.SITE}):")
        print("\n".join("  " + f for f in files))
        if not yes and input("Push them? [y/N] ").strip().lower() != "y":
            print("Not pushed. (They stay staged; nothing else was touched.)")
            return
        print(git_push.commit_and_push(f"Track record {out['since']} to {svc.db.now_utc()[:10]}") or "Pushed.")
        print("Pushed. GitHub Pages updates in a minute or two.")
    except git_push.PushError as e:
        sys.exit(f"!! Could not push.\n{e}")


def cmd_playbook(mock=False, ai=False, dry_run=False, yes=False):
    """Learn the playbook from research_docs/ (or the SAMPLE notes). Free: code, no AI.
    --ai: Claude reads the documents instead (code still checks every quote); shows the cost first."""
    from agents.daily_pick import excerpt

    if ai:
        est = svc.playbook_ai_estimate()
        print(f"AI refinement: {est['docs']} documents, about {est['input_tokens']:,} tokens in, "
              f"~US${est['cost']:.3f} on {est['model']}" + (" (MOCK: free, code extraction)" if mock else ""))
        if est["truncated"]:
            print("  ! Your documents are longer than the limit; the end of the set is cut.")
        if dry_run:
            print("Dry run: nothing was called or spent.")
            return
        if not mock and not yes and input("Run it? [y/N] ").strip().lower() != "y":
            print("Not run.")
            return
        try:
            pb = svc.learn_playbook_ai(mock)
        except ValueError as e:
            sys.exit(str(e))
        r = pb["report"]
        if not r.get("mock"):
            print(f"Spent ~US${pb['cost']:.4f}. Dropped by the checks: {r['quote_not_found']} quotes not found word "
                  f"for word, {r['unknown_signal']} unknown signals, {r['threshold_reset']} thresholds out of range.")
    else:
        pb = svc.learn_playbook()
    docs = pb["docs"]
    sample = " (SAMPLE notes: add your own to research_docs/)" if any(d["sample"] for d in docs) else ""
    print(f"Learned from {len(docs)} document(s){sample}:")
    for d in docs:
        print(f"  - {d['title']}")
    for s in pb.get("skipped", []):
        print(f"  ! skipped {s['file']}: {s['why']}")
    print(f"\n{len(pb['patterns'])} patterns (each in at least {pb['min_docs']} documents), checked every day:")
    for p in pb["patterns"]:
        print(f"  [{'on ' if p.get('enabled', True) else 'off'}] {p['label']:36} {p['rule']}  ({p['weight']} docs)")
        print(f"        \"{excerpt(p['id'], p['sources'][0]['quote'], 110)}\" ({p['sources'][0]['title'][:40]})")
    if pb["single_doc"]:
        print("\nMentioned by only one document (not used): " + ", ".join(p["label"] for p in pb["single_doc"]))
    for c in pb.get("conflicting") or []:
        print(f"  ! {c['title'][:40]} leans the other way on \"{c['label']}\" (not counted): \"{c['quote'][:90]}\"")
    if pb.get("notice"):
        print(f"\n! {pb['notice']}")
    if pb["not_checkable"]:
        print("Can't be checked on market data: " + "; ".join(f"\"{n['idea']}\"" for n in pb["not_checkable"]))
    print("\nSaved research_docs/playbook.json and playbook.md (edit, or switch patterns off in the app).")


def cmd_daily_pick(mock=False, send=False, force=False, auto=False, test=False):
    """Today's ONE pick: screen, analyse, compose, deliver. --send sends to Telegram/email (set up in .env);
    --auto sends only if DAILY_PICK_SEND=true (for run_daily.bat). Mock never sends."""
    if test:
        try:
            out = svc.send_test(mock)
        except ValueError as e:
            sys.exit(str(e))
        print(f"Test message sent to: {', '.join(out['sent']) or 'nothing'}"
              + (f" ({out['skipped']})" if out.get("skipped") else ""))
        for e in out["errors"]:
            print(f"  ! {e}")
        return
    if auto:
        send = svc.delivery_status()["auto_send"]
    try:
        r = svc.run_daily_pick(mock, send=send, force=force, progress=lambda m: print("  " + m))
    except ValueError as e:
        sys.exit(str(e))
    pay = r["payload"]
    if r["status"] == "failed":   # a data outage: nothing saved or sent, the next run tries again
        sys.exit(pay["error"])
    if r.get("reused"):
        print(f"Today's pick already exists (daily pick #{r['id']}). Use --force to pick again.")
    if r["status"] == "skipped":
        print(f"\nNo pick today: {pay.get('skip_reason')} The last pick stands; nothing was sent.")
        return
    if r["status"] == "no_pick":
        print("\nNo pick today: nothing fits your research well enough. Closest: "
              + ", ".join(f"{x['ticker']} {x['score']:.0%} ({x.get('why_not')})" for x in pay["ranked"][:3]))
    else:
        pick, prop = pay["pick"], pay.get("proposal") or {}
        print(f"\nTODAY'S PICK: {pick['ticker']}  fits {pick['n_matched']} of {pick['n_checked']} patterns "
              f"({pick['score']:.0%}){' · MOCK' if mock else ''}")
        for row in pick["rows"]:
            mark = "x" if row["matched"] else (" " if row["matched"] is False else "?")
            print(f"  [{mark}] {row['label']:36} {row['shown']:>10}   ({row['rule']})")
        print(f"\nAnalyst: {prop.get('action', 'NONE')} · conviction {prop.get('conviction', '?')}/5\n  {prop.get('thesis', '')}")
        if r.get("idea_id"):
            print(f"Idea #{r['idea_id']} is waiting for Risk and your approval (nothing trades until you approve).")
        print("Runners-up: " + ", ".join(f"{x['ticker']} {x['score']:.0%}" for x in pay["ranked"][1:5]))
    d = r["delivered"] or {}
    print(f"\nDelivery: sent to {', '.join(d['sent'])}" if d.get("sent") else f"\nDelivery: {d.get('skipped') or 'not sent'}")
    for e in d.get("errors") or []:
        print(f"  ! {e}")
    if d.get("outbox"):
        print(f"Outbox: {d['outbox'][0]}")


def cmd_demo_seed(mock=True, reset=False):
    """Fill mock mode with ~6 months of labelled demo data (no AI, no keys, free). Paper data is never touched."""
    r = svc.demo_seed(reset=reset, progress=lambda m: print("  " + m))
    if not r["seeded"]:
        print(f"Not seeded: {r['reason']}.  Run: python main.py demo-seed --reset")
        return
    print(f"Demo data ready: {r['ideas']} ideas plus notes, a debate, reports, questions and a tournament "
          "(mock mode). Open the app: python -m streamlit run app.py, then switch on Mock mode (⚙).")


def _print_estimate(est, max_cost):
    print(f"{'Contestant':28} {'agent':9} {'jobs':>5} {'est. US$':>9}")
    for name, b in est["by_contestant"].items():
        print(f"{name:28} {b['agent']:9} {b['jobs']:>5} {b['cost']:>9.4f}")
    print(f"{'TOTAL (estimate)':44} {est['total']:>9.4f}   cap US${max_cost:.2f}"
          + ("  -> will stop at the cap" if est["total"] > max_cost else ""))


def cmd_tournament(mock, set_name=None, dry_run=False, max_cost=None, only=None):
    """Model lab: run contestants on a frozen eval set, capped. --dry-run spends nothing."""
    from analytics import tournament as tn

    if not set_name:
        sys.exit("Which eval set? e.g. python main.py tournament --set demo --dry-run "
                 "(build one with python tools/build_eval_set.py --name <name>)")
    max_cost = tn.DEFAULT_MAX_COST if max_cost is None else max_cost
    est = svc.tournament_estimate(set_name, only)
    print(f"Eval set '{set_name}'{' (MOCK: deterministic fake models, no AI, free)' if mock else ''}\n")
    _print_estimate(est, max_cost)
    if dry_run:
        print("\nDry run: nothing was called or spent.")
        return

    def confirm(e):
        return input(f"\nEstimated US${e['total']:.2f} is above US${tn.CONFIRM_ABOVE:.2f}. Run it? [y/N] ").strip().lower() == "y"

    r = svc.run_tournament(set_name, mock, max_cost, only, confirm)
    if r["status"] == "cancelled":
        print("Cancelled: nothing was spent.")
        return
    print(f"\nRun #{r['run_id']}: {r['status']} · {r['done']} outputs · spent US${r['spent']:.4f}"
          + (f" · {r['skipped']} jobs skipped at the cap" if r["skipped"] else ""))
    cmd_leaderboard(mock, run_id=r["run_id"])
    print(f"\nReport: {r['report'].relative_to(config.BASE_DIR)}")


def cmd_leaderboard(mock, set_name=None, run_id=None, horizon=20):
    lb = svc.tournament_leaderboard(run_id, set_name, mock, horizon)
    if lb["run"] is None:
        sys.exit("No tournament yet. Try: python main.py tournament --set demo --mock")
    run, b = lb["run"], lb["board"]
    print(f"\nLeaderboard · run #{run['id']} on '{run['set_name']}' ({str(run['created_at'])[:16]}, {run['status']})"
          + (" · MOCK" if run["mock"] else ""))
    if b.empty:
        print("(no outputs)")
        return
    cols = ["rank", "contestant", "quality", "fact_check_%", "format_%", "consistency", "alpha_%", "hit_%",
            "n_outcomes", "cost_per_idea", "latency_s", "n"]
    print(b[cols].rename(columns={"alpha_%": f"alpha_{horizon}d_%"}).to_string(index=False, float_format=lambda v: f"{v:,.3f}",
                                                                            na_rep="-"))
    print("Rank = quality score (fact check 40%, format 30%, consistency 30%); outcomes shown, not ranked (need n>=20).")


def cmd_research_pack(mock, ticker=None):
    if not ticker:
        sys.exit("Which ticker? e.g. python main.py research-pack NVDA")
    print(f"Building the research pack for {ticker.upper()}{' (MOCK)' if mock else ''}...\n")
    p = svc.research_pack(ticker, mock)
    for title, key in (("PEERS", "peers"), ("EARNINGS", "earnings"), ("TECHNICALS", "technicals"),
                       ("OWNERSHIP", "ownership")):
        print("=" * 78 + f"\n{title}\n" + "=" * 78)
        print("\n".join(p["summary"][key]) + "\n")
    tab = (p["peers"] or {}).get("table")
    if tab:
        import pandas as pd

        cols = ["ticker", "price", "ret_1m", "ret_3m", "ret_1y", "pe_ttm", "pe_fwd", "ev_ebitda", "rev_growth",
                "op_margin", "net_margin", "roe"]
        df = pd.DataFrame(tab["rows"])[cols]
        df.loc[len(df)] = ["MEDIAN"] + [tab["median"].get(c) for c in cols[1:]]
        print("Peer table (returns, growth, margins, ROE in %):\n" + df.round(2).to_string(index=False, na_rep="-"))


def cmd_report(mock, weekly=False):
    r = svc.run_report("weekly" if weekly else "daily", mock)
    print(r["text"])
    print(f"\nSaved to reports/{r['path'].name}")


def cmd_daily(mock):
    """The morning routine. Safe to schedule: it never approves or sends trades."""
    steps = [("Checking fills", lambda: cmd_sync(mock)), ("Research", lambda: cmd_research(mock)),
             ("Risk", lambda: cmd_risk(mock)), ("Report", lambda: cmd_report(mock))]
    for name, fn in steps:
        print(f"\n{'#' * 70}\n# {name}\n{'#' * 70}")
        try:
            fn()
        except Exception as e:  # keep going so one failure does not block the rest
            print(f"!! {name} failed: {e}")
    print("\nDone. Open the app to approve today's trades: streamlit run app.py")


def cmd_watchlist(mock, op=None, ticker=None):
    if op == "add" and ticker:
        ok, msg = svc.add_to_watchlist(ticker, mock)
        print(msg)
    elif op == "remove" and ticker:
        ok, msg = svc.remove_from_watchlist(ticker)
        print(msg)
    elif op == "reset":
        config.reset_watchlist()
        print("Reset to the default list.")
    elif op:
        sys.exit("Usage: python main.py watchlist [add TICKER | remove TICKER | reset]")
    wl = config.watchlist()
    print(f"Watchlist ({len(wl)}): {', '.join(wl)}")


def cmd_telegram_chat_id(mock=False):
    """Find your Telegram chat id: lists the chats that have messaged your bot (send it any message first)."""
    try:
        chats = svc.telegram_chat_ids(mock)
    except ValueError as e:
        sys.exit(str(e))
    if not chats:
        sys.exit("Your bot has no messages yet. Open your bot in Telegram, press Start or send it 'hi', then run this again.")
    print("Chats that messaged your bot (newest first):")
    for c in chats:
        print(f"  {c['id']:>14}  {c['name'] or '(no name)'}  [{c['kind']}]")
    print(f"\nAdd this line to .env:  TELEGRAM_CHAT_ID={chats[0]['id']}\n"
          "Then check it with:  python main.py daily-pick --test")


COMMANDS = {
    "research": cmd_research, "risk": cmd_risk, "approve": cmd_approve, "execute": cmd_execute,
    "sync": cmd_sync, "performance": cmd_performance, "analyze": cmd_analyze, "report": cmd_report,
    "daily": cmd_daily, "watchlist": cmd_watchlist, "ideas": cmd_ideas, "rules": cmd_rules, "pulse": cmd_pulse,
    "research-pack": cmd_research_pack, "debate": cmd_debate, "ask": cmd_ask, "insights": cmd_insights,
    "publish": cmd_publish, "tournament": cmd_tournament, "leaderboard": cmd_leaderboard,
    "demo-seed": cmd_demo_seed, "playbook": cmd_playbook, "daily-pick": cmd_daily_pick,
    "telegram-chat-id": cmd_telegram_chat_id,
}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="AI trading firm")
    p.add_argument("command", choices=list(COMMANDS))
    p.add_argument("ticker", nargs="?", help="for analyze: the ticker; for watchlist: add/remove/reset")
    p.add_argument("extra", nargs="?", help="for watchlist add/remove: the ticker")
    p.add_argument("--mock", action="store_true", help="fake data, no AI, no keys (free)")
    p.add_argument("--weekly", action="store_true", help="for report: weekly instead of daily")
    p.add_argument("--rounds", type=int, choices=[1, 2], default=None, help="for debate: rebuttal rounds (default 1)")
    p.add_argument("--horizon", type=int, choices=[5, 20, 60], default=20, help="for insights: trading days")
    p.add_argument("--recalc", action="store_true", help="for insights: recompute outcomes from prices first")
    p.add_argument("--demo", action="store_true", help="for insights/publish: synthetic or mock DEMO data")
    p.add_argument("--push", action="store_true", help="for publish: commit + git push docs/track-record only")
    p.add_argument("--auto", action="store_true", help="for publish: push only if PUBLISH_AUTO_PUSH=true (no prompt)")
    p.add_argument("--yes", action="store_true", help="for publish --push: don't ask before pushing")
    p.add_argument("--set", dest="set_name", help="for tournament/leaderboard: the eval set name")
    p.add_argument("--dry-run", action="store_true", help="for tournament: show the estimated cost only")
    p.add_argument("--max-cost", type=float, default=None, help="for tournament: hard cap in US$ (default 1.00)")
    p.add_argument("--only", help="for tournament: comma-separated contestant names or agents")
    p.add_argument("--reset", action="store_true", help="for demo-seed: clear all mock-mode data first")
    p.add_argument("--send", action="store_true", help="for daily-pick: send to Telegram/email (set up in .env)")
    p.add_argument("--force", action="store_true", help="for daily-pick: pick again even if today has one")
    p.add_argument("--test", action="store_true", help="for daily-pick: send a short test message to check the setup")
    p.add_argument("--ai", action="store_true", help="for playbook: let Claude read the research (shows the cost first)")
    args = p.parse_args()
    try:
        if args.command == "watchlist":
            cmd_watchlist(args.mock, args.ticker, args.extra)
        elif args.command == "analyze":
            cmd_analyze(args.mock, args.ticker)
        elif args.command == "research-pack":
            cmd_research_pack(args.mock, args.ticker)
        elif args.command == "debate":
            cmd_debate(args.mock, args.ticker, args.rounds)
        elif args.command == "ask":
            cmd_ask(args.mock, " ".join(x for x in (args.ticker, args.extra) if x))
        elif args.command == "report":
            cmd_report(args.mock, args.weekly)
        elif args.command == "playbook":
            cmd_playbook(args.mock, args.ai, args.dry_run, args.yes)
        elif args.command == "daily-pick":
            cmd_daily_pick(args.mock, args.send, args.force, args.auto, args.test)
        elif args.command == "telegram-chat-id":
            cmd_telegram_chat_id(args.mock)
        elif args.command == "demo-seed":
            cmd_demo_seed(True, args.reset)
        elif args.command == "tournament":
            cmd_tournament(args.mock, args.set_name, args.dry_run, args.max_cost, args.only)
        elif args.command == "leaderboard":
            cmd_leaderboard(args.mock, args.set_name, horizon=args.horizon)
        elif args.command == "publish":
            cmd_publish(args.mock, args.demo, args.push, args.auto, args.yes)
        elif args.command == "insights":
            cmd_insights(args.mock, args.horizon, args.recalc, args.demo)
        else:
            COMMANDS[args.command](args.mock)
    except svc.MissingKeys as e:
        sys.exit(str(e))
