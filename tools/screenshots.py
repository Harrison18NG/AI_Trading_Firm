"""Regenerate docs/screenshots (needs: pip install playwright && python -m playwright install chromium).

Start the app first:  python -m streamlit run app.py --server.port 8765 --server.headless true
Then:                 python tools/screenshots.py

Screenshots (light + dark) of the Morning Brief, Workspace and Approvals, plus layout checks:
no horizontal overflow at 1366 and 1920 px, and a static ticker tape under prefers-reduced-motion."""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765"
OUT = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
PAGES = {"morning-brief": "/?mock=1", "workspace": "/workspace?mock=1", "approvals": "/approvals?mock=1",
         "market-pulse": "/pulse?mock=1"}
WAIT = {"morning-brief": "Morning brief", "workspace": "AI research", "approvals": "Send approved trades",
        "market-pulse": "Sector heatmap"}


def settle(page, text):
    page.wait_for_selector(f"text={text}", timeout=90_000)
    page.wait_for_selector(".tape-item, .tape-empty", timeout=90_000)
    # wait until Streamlit stops showing its running indicator, then a beat for charts to draw
    for _ in range(60):
        if not page.query_selector('[data-testid="stStatusWidget"]'):
            break
        time.sleep(0.5)
    time.sleep(2.5)


with sync_playwright() as p:
    browser = p.chromium.launch()
    for scheme in ("dark", "light"):
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme=scheme, device_scale_factor=1)
        page = ctx.new_page()
        for name, path in PAGES.items():
            page.goto(BASE + path)
            settle(page, WAIT[name])
            bg = page.evaluate("getComputedStyle(document.querySelector('.stApp')).backgroundColor")
            f = OUT / f"{name}-{scheme}.png"
            page.screenshot(path=str(f), full_page=name != "workspace")
            print(f"{scheme:5} {name:14} bg={bg:22} -> {f.name}")
        ctx.close()

    # layout: no horizontal overflow at laptop and desktop widths
    for width in (1366, 1920):
        ctx = browser.new_context(viewport={"width": width, "height": 900}, color_scheme="dark")
        page = ctx.new_page()
        for name, path in PAGES.items():
            page.goto(BASE + path)
            settle(page, WAIT[name])
            over = page.evaluate("""() => {
                const main = document.querySelector('[data-testid="stMain"]') || document.body;
                const wide = [...document.querySelectorAll('.block-container *')].filter(
                    e => e.getBoundingClientRect().right > window.innerWidth + 1 && !e.closest('.tape'));
                return {doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                        main: main.scrollWidth - main.clientWidth, offenders: wide.slice(0, 3).map(e => e.className.toString().slice(0, 60))};
            }""")
            print(f"{width}px {name:14} overflow doc={over['doc']}px main={over['main']}px offenders={over['offenders']}")
        ctx.close()

    # reduced motion: the tape must not animate
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, reduced_motion="reduce")
    page = ctx.new_page()
    page.goto(BASE + "/?mock=1")
    settle(page, "Morning brief")
    anim = page.evaluate("getComputedStyle(document.querySelector('.tape-track')).animationName")
    dup = page.evaluate("getComputedStyle(document.querySelector('.tape-dup')).display")
    print(f"reduced motion: tape animation={anim!r}, duplicate strip display={dup!r}")
    ctx.close()
    browser.close()
sys.exit(0)
