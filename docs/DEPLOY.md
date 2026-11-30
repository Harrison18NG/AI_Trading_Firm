# Deploying the live demo (Streamlit Community Cloud)

The live demo runs the app **with no secrets at all**. With no API keys, the app locks itself into mock mode
(`config.demo_locked()`): fake prices, no AI calls, no broker connection, no cost. On the first visit it loads
six months of labelled demo data and shows the banner *"Live demo with synthetic data. Run locally with your own
keys for live paper trading."*

**Never add your Anthropic or Alpaca keys to the Cloud app.** The demo doesn't need them, and a public app with keys
could spend your money.

## Before you start
1. The code is on GitHub: see "Publishing the repository" below.
2. CI is green: the **Actions** tab on GitHub shows a passing `tests` run.

## Steps (about 5 minutes)
1. Go to **https://share.streamlit.io** and sign in with GitHub. Allow Streamlit to see your repositories.
2. Click **Create app**, then **Deploy a public app from GitHub**.
3. Fill in:
   - **Repository:** `Harrison18NG/AI_Trading_Firm`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL:** choose a name, e.g. `ai-trading-firm-demo` (the address becomes `https://ai-trading-firm-demo.streamlit.app`).
4. Open **Advanced settings**:
   - **Python version:** `3.12`
   - **Secrets:** leave empty. Optionally add `DEMO_MODE = "1"`, which keeps the app in demo mode even if keys
     are ever added by mistake.
5. Click **Deploy**. The first build installs `requirements.txt` and takes 2–4 minutes.
6. Open the app. You should see the blue "Live demo" banner, and a full Morning brief within a few seconds.
7. Put the app URL into the README (the "Live demo" badge and the "Try the live demo" link). The live demo is
   https://aitradingfirm-demo.streamlit.app

## Good to know
- **Sleeping:** free apps go to sleep after a few days without visitors. The first visitor then clicks "Yes, get
  this app back up" and waits about a minute. Visit the demo before an interview.
- **Storage is temporary:** the demo database lives on the app's disk and resets whenever the app restarts. That's
  fine, because the demo data is recreated automatically.
- **Shared by visitors:** all visitors share one demo database. Approving a demo trade, for example, is visible to
  others until the next restart. It is all mock data.
- **Updating:** every push to `main` redeploys automatically.
- **If the build fails:** open **Manage app › Logs**. The usual cause is a package version that isn't available
  for the selected Python. Pick Python 3.12 (CI tests on 3.12), or relax the version pin in `requirements.txt`.

## Publishing the repository (one time)

1. **Commit author email (privacy).** The existing commits carry the email in your local git config. To use
   GitHub's private address instead:
   - On github.com, go to **Settings › Emails** and tick *Keep my email addresses private*. Copy the
     `…@users.noreply.github.com` address.
   - For future commits, in this folder: `git config user.email "<id>+<user>@users.noreply.github.com"`
   - Optionally, rewrite the existing commits **before the first push**. This rewrites history, so only do it
     while nothing is pushed:
     ```
     git -c core.editor=true rebase -r --root --exec "git commit --amend --no-edit --reset-author"
     ```
2. Create an **empty public repository** on GitHub (no README or licence, to avoid conflicts).
3. In this folder:
   ```
   git remote add origin https://github.com/Harrison18NG/AI_Trading_Firm.git
   git push -u origin main
   ```
4. **Track record:** in the repository's **Settings › Pages**, choose Deploy from a branch: `main`, folder
   `/docs`. Then add `PUBLISH_REPO_URL=https://github.com/Harrison18NG/AI_Trading_Firm` to your local `.env`.
5. Replace the `Harrison18NG/AI_Trading_Firm` placeholders in `README.md` (badges and links), then commit and push.
