"""Prove WU Full Width on the live Weather Underground forecast page.

Loads the real extension into a real (bundled) Chromium via a persistent
profile, opens the North Las Vegas forecast page twice -- once with the
extension, once without -- and compares what the layout actually does:
the right-hand rail's box, the main column's width, and how many <ad-slot>s
are still rendered.

Run:  F:/Documents/GitHub/Meta/.venv/Scripts/python.exe scripts/verify.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "https://www.wunderground.com/forecast/us/nv/north-las-vegas"
EXT = Path(__file__).resolve().parent.parent
TMP = Path("F:/tmp/wu/profiles")
SHOTS = Path("F:/tmp/msi/images")

def chromium_exe() -> str | None:
    """Full Chromium build to use.

    Playwright's own headless shell for this binding version is not installed on
    this box; the full build under D:/Programs/ms-playwright is, and it is the
    one that accepts --load-extension.
    """
    root = Path("D:/Programs/ms-playwright")
    hits = sorted(root.glob("chromium-*/chrome-win64/chrome.exe"))
    return str(hits[-1]) if hits else None


MEASURE = r"""
() => {
  const vis = (el) => {
    const s = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 1 && r.height > 1;
  };
  const w = (el) => Math.round(el.getBoundingClientRect().width);
  const rails = [...document.querySelectorAll('.location-band-sidebar')];
  const mains = [...document.querySelectorAll('.location-band-main')];
  const slots = [...document.querySelectorAll('ad-slot')];
  const grid = document.querySelector('forecast-ten-day-view, forecast-grid');
  return {
    htmlClass: document.documentElement.className,
    marker: document.documentElement.getAttribute('data-wu-fullwidth'),
    rails: rails.length,
    railsVisible: rails.filter(vis).length,
    railWidths: rails.map(w),
    mainWidths: mains.map(w),
    mainVisible: mains.filter(vis).length,
    adSlots: slots.length,
    adSlotsVisible: slots.filter(vis).length,
    forecastWidth: grid ? Math.round(grid.getBoundingClientRect().width) : null,
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
    teaserVisible: [...document.querySelectorAll('premium-tease')].filter(vis).length,
    teaserRight: (() => {
      const t = document.querySelector('premium-tease');
      const m = document.querySelector('.location-band-main');
      if (!t || !m) return null;
      return { teaser: Math.round(t.getBoundingClientRect().right),
               main: Math.round(m.getBoundingClientRect().right) };
    })(),
    premiumCtas: [...document.querySelectorAll('.tease-cta, .premium-button')]
        .filter(vis).map((e) => (e.textContent || '').trim().slice(0, 40)),
  };
}
"""


def run(pw, with_ext: bool) -> dict:
    tag = "with-ext" if with_ext else "without-ext"
    profile = TMP / tag
    if profile.exists():
        shutil.rmtree(profile, ignore_errors=True)
    args = ["--no-first-run", "--no-default-browser-check"]
    if with_ext:
        args += [
            f"--disable-extensions-except={EXT}",
            f"--load-extension={EXT}",
        ]
    exe = chromium_exe()
    ctx = pw.chromium.launch_persistent_context(
        str(profile),
        headless=True,
        executable_path=exe,
        viewport={"width": 1600, "height": 1000},
        args=args,
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=90000)
    try:
        page.wait_for_selector(".location-band-sidebar", timeout=45000)
    except Exception:
        pass
    # the page is a web-component app: let it hydrate and defer its ads
    page.wait_for_timeout(8000)
    data = page.evaluate(MEASURE)
    SHOTS.mkdir(parents=True, exist_ok=True)
    shot = SHOTS / f"wu-{tag}.png"
    page.screenshot(path=str(shot), full_page=False)
    data["screenshot"] = str(shot)
    data["title"] = page.title()
    ctx.close()
    return data


def main() -> int:
    with sync_playwright() as pw:
        off = run(pw, False)
        on = run(pw, True)

    print(json.dumps({"without_ext": off, "with_ext": on}, indent=2))

    checks = [
        ("extension is active on the page",
         on["marker"] == "1.0.0"),
        ("site ad-free mode switched on", "is-ad-free" in on["htmlClass"]),
        ("control run had no extension", off["marker"] is None),
        ("rail visible without extension", off["railsVisible"] > 0),
        ("rail gone with extension", on["railsVisible"] == 0),
        ("main column wider with extension",
         max(on["mainWidths"] or [0]) > max(off["mainWidths"] or [0])),
        ("no ad slots rendered with extension", on["adSlotsVisible"] == 0),
        ("strip still fills the band (10 free days + 5-day teaser)",
         on["teaserVisible"] == 1 and on["teaserRight"] is not None
         and abs(on["teaserRight"]["teaser"] - on["teaserRight"]["main"]) <= 8),
        ("main column fills the band", max(on["mainWidths"] or [0]) >= 1200),
        ("no horizontal overflow", on["scrollWidth"] <= on["clientWidth"] + 1),
        ("page really loaded", "forecast" in (on["title"] or "").lower()
         or on["rails"] > 0),
    ]
    bad = [n for n, ok in checks if not ok]
    print()
    for n, ok in checks:
        print(("PASS " if ok else "FAIL ") + n)
    print(f"\n{len(checks) - len(bad)}/{len(checks)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
