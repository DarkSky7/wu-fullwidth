"""Prove WU Full Width on the live Weather Underground forecast page.

Loads the real extension into a real Chromium via a persistent profile, opens
the North Las Vegas forecast page twice -- with and without the extension --
and compares what actually renders: the right-hand rail, the Premium panel,
the 10 day columns, the charts (including a canvas pixel scan for where the
temperature line stops), and overflow.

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
  const TAGS = ['forecast-temp-dewpt-feelslike-chart', 'forecast-cloud-precip-humidity-chart',
                'forecast-precip-chart', 'forecast-wind-chart'];
  const vis = (el) => {
    const s = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 1 && r.height > 1;
  };
  const W = (el) => Math.round(el.getBoundingClientRect().width);
  const rail = [...document.querySelectorAll('.location-band-sidebar')];
  const main = document.querySelector('.location-band-main');
  const view = document.querySelector('forecast-ten-day-view');
  const grid = document.querySelector('forecast-ten-day-view .max-width forecast-grid');
  const items = grid ? [...grid.querySelectorAll('forecast-grid-item')] : [];
  const teaser = document.querySelector('premium-tease');
  const scroller = document.querySelector('.ten-day-scroll');
  const chart = document.querySelector('forecast-temp-dewpt-feelslike-chart');

  let scan = null;
  const canvas = chart && chart.querySelector('canvas');
  if (canvas) {
    try {
      const img = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height);
      const d = img.data;
      let maxX = -1;
      for (let y = 0; y < canvas.height; y++) {
        for (let x = 0; x < canvas.width; x++) {
          const i = (y * canvas.width + x) * 4;
          const r = d[i], g = d[i + 1], b = d[i + 2], a = d[i + 3];
          if (a > 120 && r > 120 && r > g + 40 && r > b + 40 && x > maxX) maxX = x;
        }
      }
      scan = { canvasCss: Math.round(canvas.getBoundingClientRect().width),
               fracFilled: +(maxX / canvas.width).toFixed(3) };
    } catch (e) { scan = { err: String(e) }; }
  }

  return {
    htmlClass: document.documentElement.className,
    marker: document.documentElement.getAttribute('data-wu-fullwidth'),
    tailPatched: TAGS.map(function (t) {
      const host = document.querySelector(t);
      const c = host && host.querySelector('canvas');
      const inst = c && window.Chart && window.Chart.getChart ? window.Chart.getChart(c) : null;
      if (!inst || !inst.config) return null;
      const ps = inst.config.plugins || [];
      const lt = ps.filter(p => p && p.id === 'lockedTail');
      if (!lt.length) return true;            // plugin absent = tail cannot draw
      return lt.every(p => p.__wufwNoTail === true);
    }),
    tailColorPct: (function () {
      const host = document.querySelector('forecast-temp-dewpt-feelslike-chart');
      const c = host && host.querySelector('canvas');
      if (!c) return null;
      try {
        const img = c.getContext('2d').getImageData(0, 0, c.width, c.height);
        const d = img.data, W = c.width, H = c.height;
        let color = 0, n = 0;
        for (let y = 0; y < H; y++) for (let x = Math.floor(W * 0.9); x < W; x++) {
          const i = (y * W + x) * 4;
          const mx = Math.max(d[i], d[i + 1], d[i + 2]), mn = Math.min(d[i], d[i + 1], d[i + 2]);
          if (mx - mn > 25 && d[i + 3] > 100) color++;
          n++;
        }
        return +(color / Math.max(n, 1) * 100).toFixed(2);
      } catch (e) { return 'ERR ' + e; }
    })(),
    // How far the axis runs past the last hourly datum, in day-widths. The site's
    // lockedTail plugin only draws its smear when this gap exceeds tailStepPx
    // (3.86px); when the data reaches the axis end there is nothing to smear and
    // the last 10% of the canvas is real data (unauthenticated runs: no gap).
    tailGapDays: (function () {
      const host = document.querySelector('forecast-temp-dewpt-feelslike-chart');
      const c = host && host.querySelector('canvas');
      const inst = c && window.Chart && window.Chart.getChart ? window.Chart.getChart(c) : null;
      if (!inst || !inst.scales || !inst.scales.x || !inst.data) return null;
      const xs = inst.data.datasets[0].data;
      if (!xs || !xs.length) return null;
      const lastX = xs[xs.length - 1].x, max = inst.scales.x.max;
      const dw = parseFloat(getComputedStyle(host).getPropertyValue('--day-width')) || 1;
      return +(((max - lastX) / dw).toFixed(3));
    })(),
    // v1.3.0: the chart's time origin must be the strip's first day column.
    origin: (function () {
      const host = document.querySelector('forecast-temp-dewpt-feelslike-chart');
      const grid = document.querySelector('forecast-ten-day-view forecast-grid');
      if (!host || !grid) return null;
      const el = grid.querySelector('forecast-grid-item .date');
      const m = el ? /(\d{1,2})\s*\/\s*(\d{1,2})/.exec(el.textContent || '') : null;
      const want = m ? Date.UTC(new Date().getFullYear(), +m[1] - 1, +m[2]) : null;
      const got = host.stripStartUtcMs;
      return {gridDate: el ? el.textContent.trim() : null,
              want: want ? new Date(want).toISOString() : null,
              got: got ? new Date(got).toISOString() : null,
              aligned: want !== null && got === want};
    })(),
    rails: rail.length,
    railsVisible: rail.filter(vis).length,
    mainW: main ? W(main) : null,
    mainRight: main ? Math.round(main.getBoundingClientRect().right) : null,
    dayWidth: view ? getComputedStyle(view).getPropertyValue('--day-width').trim() : null,
    nItems: items.length,
    itemW: items.length ? W(items[0]) : null,
    lastItemRight: items.length ? Math.round(items[items.length - 1].getBoundingClientRect().right) : null,
    teaserPresent: !!teaser,
    teaserVisible: teaser ? vis(teaser) : false,
    teaserLocked: teaser ? teaser.getAttribute('data-locked-days') : null,
    chartW: chart ? W(chart) : null,
    chartRight: chart ? Math.round(chart.getBoundingClientRect().right) : null,
    scroller: scroller ? { client: scroller.clientWidth, scroll: scroller.scrollWidth } : null,
    adSlotsVisible: [...document.querySelectorAll('ad-slot')].filter(vis).length,
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
    scan,
    title: document.title,
  };
}
"""


ALIGN_SIM = r"""
() => {
  // Simulate the site's own off-by-one: origin one day late and every point one
  // column to the left (exactly the live state measured 2026-12-16), then let
  // the extension's own patchCharts() repair it. Proves the correction works on
  // a page that does NOT naturally have the bug (a fresh load is already aligned).
  const host = document.querySelector('forecast-temp-dewpt-feelslike-chart');
  const c = host && host.querySelector('canvas');
  const inst = c && window.Chart ? window.Chart.getChart(c) : null;
  if (!host || !inst) return JSON.stringify({err: 'no chart'});
  const dw = host.DAY_WIDTH_PX;
  const DAY = 86400000;
  host.stripStartCache = host.stripStartUtcMs + DAY;
  for (const ds of inst.data.datasets) for (const p of ds.data) p.x -= dw;
  inst.update('none');
  const gap = () => +((inst.scales.x.max - inst.data.datasets[0].data.slice(-1)[0].x) / dw).toFixed(3);
  const before = gap();
  const api = window.__wuFullWidthTail;
  const n = api && api.patchCharts ? api.patchCharts() : -1;
  const after = gap();
  return JSON.stringify({before: before, after: after, patched: n,
                         originNow: new Date(host.stripStartUtcMs).toISOString()});
}
"""


def run(pw, with_ext: bool) -> dict:
    tag = "with-ext" if with_ext else "without-ext"
    profile = TMP / tag
    if profile.exists():
        shutil.rmtree(profile, ignore_errors=True)
    args = ["--no-first-run", "--no-default-browser-check"]
    if with_ext:
        args += [f"--disable-extensions-except={EXT}", f"--load-extension={EXT}"]
    ctx = pw.chromium.launch_persistent_context(
        str(profile),
        headless=True,
        executable_path=chromium_exe(),
        viewport={"width": 1600, "height": 1000},
        args=args,
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=90000)
    try:
        page.wait_for_selector(".location-band-sidebar", timeout=45000)
    except Exception:
        pass
    # the page is a web-component app: let it hydrate, build its charts, and
    # let the extension's re-sync (which re-mounts the charts) settle
    page.wait_for_timeout(12000)
    data = page.evaluate(MEASURE)
    if with_ext:
        try:
            data["alignSim"] = json.loads(page.evaluate(ALIGN_SIM))
        except Exception as exc:                        # noqa: BLE001
            data["alignSim"] = {"err": str(exc)}
    SHOTS.mkdir(parents=True, exist_ok=True)
    shot = SHOTS / f"wu-{tag}.png"
    page.screenshot(path=str(shot), full_page=False)
    data["screenshot"] = str(shot)
    ctx.close()
    return data


def main() -> int:
    with sync_playwright() as pw:
        off = run(pw, False)
        on = run(pw, True)

    print(json.dumps({"without_ext": off, "with_ext": on}, indent=2))

    dw = float(str(on["dayWidth"]).replace("px", "") or 0)
    checks = [
        ("extension is active on the page", on["marker"] == "1.3.0"),
        ("chart origin == the strip's first day column",
         bool(on.get("origin")) and on["origin"].get("aligned") is True),
        ("a simulated one-day origin drift is repaired by the extension",
         bool(on.get("alignSim")) and on["alignSim"].get("before", 0) >= 0.9
         and on["alignSim"].get("after", 9) <= 0.2),
        ("chart data reaches the end of the 10-day axis",
         isinstance(on.get("tailGapDays"), (int, float)) and on["tailGapDays"] <= 0.2),
        ("every chart's lockedTail plugin is neutered",
         bool(on.get("tailPatched")) and all(x is True for x in on["tailPatched"])),
        ("no locked-tail smear in the last day of the temp chart",
         (lambda: (on.get("tailGapDays") is not None and on["tailGapDays"] <= 0.05)
                  or (isinstance(on.get("tailColorPct"), (int, float)) and on["tailColorPct"] <= 2.0))()),
        ("site ad-free mode switched on", "is-ad-free" in on["htmlClass"]),
        ("control run had no extension", off["marker"] is None),
        ("rail visible without extension", off["railsVisible"] > 0),
        ("rail gone with extension", on["railsVisible"] == 0),
        ("main column wider than control", (on["mainW"] or 0) > (off["mainW"] or 0)),
        ("Premium panel hidden with extension",
         on["teaserVisible"] is False and off["teaserVisible"] is True),
        ("locked-day count pinned to 0", on["teaserLocked"] == "0"),
        ("10 day columns present", on["nItems"] == 10),
        ("10 day columns fill the band", on["lastItemRight"] is not None
         and abs(on["lastItemRight"] - (on["mainRight"] - 44)) <= 6),
        ("chart width == 10 x day width",
         on["chartW"] is not None and abs(on["chartW"] - 10 * dw) <= 4),
        ("chart sits inside the band", on["chartRight"] is not None
         and on["chartRight"] <= on["mainRight"] + 2),
        ("chart data fills the canvas",
         bool(on["scan"]) and on["scan"].get("fracFilled", 0) >= 0.95),
        ("no strip overflow", bool(on["scroller"])
         and on["scroller"]["scroll"] <= on["scroller"]["client"] + 2),
        ("no page horizontal overflow", on["scrollWidth"] <= on["clientWidth"] + 1),
        ("page really loaded", "forecast" in (on["title"] or "").lower()),
    ]
    bad = [n for n, ok in checks if not ok]
    print()
    for n, ok in checks:
        print(("PASS " if ok else "FAIL ") + n)
    print(f"\n{len(checks) - len(bad)}/{len(checks)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
