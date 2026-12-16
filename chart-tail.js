/* WU Full Width — chart-tail.js  (MAIN world)   v1.3.0
 *
 * Why this file exists: the site's charts are Chart.js instances living in the
 * PAGE's JS world. A content script runs in an isolated world, so it cannot see
 * window.Chart or the chart instance. This file is registered as a second
 * content script with "world": "MAIN" (Chrome 111+, Firefox 128+) so it can.
 *
 * What it does
 *   1. Neutre the site's `lockedTail` Chart.js plugin. That plugin draws a flat,
 *      multi-pass smear from each dataset's last point out to the axis end. Once
 *      WU Full Width halves the track to the 10 free days, the hourly datasets
 *      (which can stop ~1 day short of the axis) leave that smear covering the
 *      whole tenth day -- the "blur across the charts in the tenth day".
 *      Measured 2026-12-16 (Brave 159, logged in): datasets ended at x=829 on a
 *      925px track; neutering the plugin dropped the coloured-pixel share of the
 *      last 10% of the canvas from ~6.5% to ~0.5%.
 *
 *   2. Align the chart's time origin with the strip's first day column (v1.3.0).
 *      Why it is needed: the site sets the origin (`stripStartUtcMs`) from the
 *      day of its FIRST FORECAST hourly point, while the day strip comes from the
 *      daily model. Those disagree by a day whenever the daily grid leads with
 *      yesterday's column -- measured live: grid starts "Tue 12/15", hourly
 *      starts "2026-12-16T06:00", so the axis began at 12/16 00:00 and the curve
 *      stopped a whole column short of the right edge even with the smear gone.
 *      Fix: point `stripStartCache` at the grid's first date and shift every
 *      dataset's x by the whole-day difference (+ also clears the cached sun
 *      transitions so the night bands and the "now" line follow). Measured after:
 *      firstX 84.8 -> lastX 921.6 on a 925.45px axis, gap 0.042 day (1 hour, the
 *      last hourly point is 23:00), now-line at 115.4px = column 2, sunrise band
 *      at 26px = column 1 06:44.
 *
 * The site re-creates charts on re-render and on resize, so this re-runs on a
 * slow interval; a patched plugin is flagged and never re-updated (no redraw
 * loop), and the origin fix is a no-op once applied.
 */
(function () {
  'use strict';

  var VERSION = '1.3.0';
  var TAGS = [
    'forecast-temp-dewpt-feelslike-chart',
    'forecast-cloud-precip-humidity-chart',
    'forecast-precip-chart',
    'forecast-wind-chart'
  ];
  var DAY_MS = 86400000;

  function noop() {}

  // The strip's first day column as a fake-UTC ms stamp (the site's own
  // convention: Date.UTC(year, month-1, day) of the local date string).
  function gridStartUtcMs() {
    var grid = document.querySelector('forecast-ten-day-view forecast-grid');
    if (!grid) return null;
    var el = grid.querySelector('forecast-grid-item .date');
    if (!el) return null;
    var m = /(\d{1,2})\s*\/\s*(\d{1,2})/.exec(el.textContent || '');
    if (!m) return null;
    var y = new Date().getFullYear();
    var t = Date.UTC(y, +m[1] - 1, +m[2]);
    // a January column seen in December belongs to next year
    if (t - Date.now() < -180 * DAY_MS) t = Date.UTC(y + 1, +m[1] - 1, +m[2]);
    return t;
  }

  function alignOrigin(host, inst) {
    var want = gridStartUtcMs();
    if (want === null) return 0;
    var old;
    try { old = host.stripStartUtcMs; } catch (e) { return 0; }
    if (!old || old === want) return 0;
    var shiftDays = (old - want) / DAY_MS;
    // only a whole-day disagreement is this bug; ignore rounding / clock noise
    if (Math.abs(shiftDays) < 0.5 || Math.abs(shiftDays) > 3) return 0;
    var dw = host.DAY_WIDTH_PX || parseFloat(getComputedStyle(host).getPropertyValue('--day-width')) || 0;
    if (!(dw > 0)) return 0;
    host.stripStartCache = want;
    try { host.sunTransitionsCache = undefined; } catch (e) {}
    var datasets = inst.data && inst.data.datasets ? inst.data.datasets : [];
    for (var i = 0; i < datasets.length; i++) {
      var pts = datasets[i].data || [];
      for (var j = 0; j < pts.length; j++) {
        if (pts[j] && typeof pts[j].x === 'number') pts[j].x += shiftDays * dw;
      }
    }
    return shiftDays * dw;
  }

  function patchCharts() {
    var Chart = window.Chart;
    if (!Chart || typeof Chart.getChart !== 'function') return 0;
    var patched = 0;
    for (var k = 0; k < TAGS.length; k++) {
      var host = document.querySelector(TAGS[k]);
      if (!host) continue;
      var canvas = host.querySelector('canvas');
      if (!canvas) continue;
      var inst = null;
      try { inst = Chart.getChart(canvas); } catch (e) { continue; }
      if (!inst || !inst.config) continue;
      var dirty = false;

      if (alignOrigin(host, inst) !== 0) dirty = true;

      var plugins = inst.config.plugins || [];
      for (var i = 0; i < plugins.length; i++) {
        var p = plugins[i];
        if (p && p.id === 'lockedTail' && !p.__wufwNoTail) {
          p.afterDatasetsDraw = noop;
          p.__wufwNoTail = true;
          dirty = true;
        }
      }
      if (dirty) {
        patched++;
        try { inst.update('none'); } catch (e) {}
      }
    }
    return patched;
  }

  function tick() {
    try { patchCharts(); } catch (e) {}
  }

  tick();
  setInterval(tick, 800);
  window.addEventListener('load', tick);
  window.addEventListener('resize', function () { setTimeout(tick, 250); }, { passive: true });
  try { window.__wuFullWidthTail = { version: VERSION, patchCharts: patchCharts }; } catch (e) {}
})();
