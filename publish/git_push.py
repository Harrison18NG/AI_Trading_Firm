"""Commit and push ONLY docs/track-record (the public track record) to GitHub.

Checks first and fails with clear setup steps if git, the repo or a remote is missing. A DEMO build is never pushed.
`run` is injectable so tests never call real git.
"""
import json
import shutil
import subprocess
from pathlib import Path

import config

SITE = "docs/track-record"
SETUP = """To publish on GitHub Pages:
  1. Create an empty repository on github.com (public, for free GitHub Pages).
  2. In this folder:  git remote add origin https://github.com/<you>/<repo>.git
                      git push -u origin master
  3. On GitHub: Settings > Pages > Deploy from a branch > master, folder /docs.
Then run: python main.py publish --push"""


class PushError(Exception):
    pass


def _run(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def check(cwd=None, run=_run, site_dir=None):
    """Raise PushError unless git, the repo, a remote and a non-demo build are all in place. Returns the remote name."""
    cwd = Path(cwd or config.BASE_DIR)
    if run is _run and shutil.which("git") is None:
        raise PushError("git is not installed (or not on PATH). Install Git for Windows, then try again.\n\n" + SETUP)
    r = run(["git", "rev-parse", "--is-inside-work-tree"], cwd)
    if r.returncode != 0 or r.stdout.strip() != "true":
        raise PushError("This folder is not a git repository. Run `git init` first.\n\n" + SETUP)
    remotes = run(["git", "remote"], cwd).stdout.split()
    if not remotes:
        raise PushError("No git remote is set up, so there is nowhere to push.\n\n" + SETUP)
    data = Path(site_dir or cwd / SITE) / "data.json"
    if not data.exists():
        raise PushError(f"{SITE} has not been built yet. Run: python main.py publish")
    if json.loads(data.read_text(encoding="utf-8")).get("meta", {}).get("demo"):
        raise PushError("The current build is DEMO DATA, which is never pushed. Rebuild with: python main.py publish")
    return "origin" if "origin" in remotes else remotes[0]


def stage(cwd=None, run=_run):
    """git add the site folder only; returns `git status --short` lines for it (what would be committed)."""
    cwd = Path(cwd or config.BASE_DIR)
    r = run(["git", "add", "--", SITE], cwd)
    if r.returncode != 0:
        raise PushError(f"git add failed: {r.stderr.strip()}")
    return [ln for ln in run(["git", "status", "--short", "--", SITE], cwd).stdout.splitlines() if ln.strip()]


def commit_and_push(message, cwd=None, run=_run):
    """Commit only the site folder (pathspec) and push the current branch. Returns git's push output."""
    cwd = Path(cwd or config.BASE_DIR)
    r = run(["git", "commit", "-m", message, "--", SITE], cwd)
    if r.returncode != 0 and "nothing to commit" not in (r.stdout + r.stderr):
        raise PushError(f"git commit failed: {(r.stderr or r.stdout).strip()}")
    r = run(["git", "push"], cwd)
    if r.returncode != 0:
        raise PushError(f"git push failed: {(r.stderr or r.stdout).strip()}\n\nIf this is the first push, run: "
                        "git push -u origin master")
    return (r.stdout + r.stderr).strip()
