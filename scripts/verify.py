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
    // v1.4.0: the chart's x mapping must be the SITE's own: every point's x is
    // ((Date.UTC(its local day) - stripStartUtcMs)/DAY + hourFraction) * dayWidth,
    // with stripStartUtcMs anchored on the first FORECAST hour. p.ts is a real
    // epoch, so the local date parts are what the site treats as fake-UTC.
    // The extension must never move this (v1.3.0 did, and shifted every trace a
    // day to the right; reverted).
    anchor: (function () {
      const host = document.querySelector('forecast-temp-dewpt-feelslike-chart');
      const c = host && host.querySelector('canvas');
      const inst = c && window.Chart && window.Chart.getChart ? window.Chart.getChart(c) : null;
      if (!inst || !inst.data || !inst.data.datasets[0]) return null;
      const o = host.stripStartUtcMs, dw = host.DAY_WIDTH_PX, DAY = 86400000;
      if (o === null || !(dw > 0)) return null;
      const pts = inst.data.datasets[0].data || [];
      let worst = 0, seen = 0;
      for (const p of pts) {
        if (typeof p.x !== 'number' || typeof p.ts !== 'number') continue;
        const d = new Date(p.ts);
        const day = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
        const hourFrac = (d.getHours() * 60 + d.getMinutes()) / 1440;
        const want = ((day - o) / DAY + hourFrac) * dw;
        worst = Math.max(worst, Math.abs(p.x - want));
        seen++;
      }
      return {n: pts.length, checked: seen, maxErrPx: +worst.toFixed(3),
              origin: new Date(o).toISOString(),
              firstX: +pts[0].x.toFixed(2),
              lastX: +pts[pts.length - 1].x.toFixed(2),
              axisMax: +inst.scales.x.max.toFixed(2)};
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
  // v1.4.0: the extension must NOT touch the chart's x mapping or its origin.
  // Call patchCharts() again on a live chart and prove nothing moved.
  const host = document.querySelector('forecast-temp-dewpt-feelslike-chart');
  const c = host && host.querySelector('canvas');
  const inst = c && window.Chart ? window.Chart.getChart(c) : null;
  if (!host || !inst) return JSON.stringify({err: 'no chart'});
  const before = inst.data.datasets[0].data.map(p => p.x);
  const originBefore = host.stripStartUtcMs;
  const api = window.__wuFullWidthTail;
  const n = api && api.patchCharts ? api.patchCharts() : -1;
  const after = inst.data.datasets[0].data.map(p => p.x);
  let moved = 0;
  for (let i = 0; i < Math.min(before.length, after.length); i++) {
    moved = Math.max(moved, Math.abs(after[i] - before[i]));
  }
  return JSON.stringify({movedPx: +moved.toFixed(3), patched: n,
    nPts: after.length, originUnchanged: host.stripStartUtcMs === originBefore});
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
        ("extension is active on the page", on["marker"] == "1.4.0"),
        ("chart x mapping is the site's own, anchored on the hourly data",
         bool(on.get("anchor")) and on["anchor"].get("maxErrPx", 9) <= 0.05),
        ("re-running the patch never moves a point (no day shift, no origin poke)",
         bool(on.get("alignSim")) and on["alignSim"].get("movedPx", 9) <= 0.001
         and on["alignSim"].get("originUnchanged") is True),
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
