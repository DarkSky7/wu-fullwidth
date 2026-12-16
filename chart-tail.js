/* WU Full Width — chart-tail.js  (MAIN world)
 *
 * Why this file exists: the site's charts are Chart.js instances living in the
 * PAGE's JS world. A content script runs in an isolated world, so it cannot see
 * window.Chart or the chart instance. This file is registered as a second
 * content script with "world": "MAIN" (Chrome 111+, Firefox 128+) so it can.
 *
 * What it does: neuter the site's `lockedTail` Chart.js plugin. That plugin
 * draws a flat, multi-pass smear from each dataset's last point out to the axis
 * end. Once WU Full Width halves the track to the 10 free days, the hourly
 * datasets (which stop ~1 day short of the axis) leave that smear covering the
 * entire 10th day — the "blur across the charts in the tenth day".
 *
 * Measured 2026-12-16 (Brave 159, logged in): datasets end at x=829 on a 925px
 * track; legend ids were forecastNightBands, fixedDaySeparators, lockedTail,
 * freezingLine, forecastNowLine. Setting lockedTail.afterDatasetsDraw to a no-op
 * and calling chart.update('none') drops the coloured-pixel share of the last
 * 10% of the canvas from ~6.5% to ~0.5% (background only).
 *
 * The site re-creates charts on re-render and on resize, so this re-runs on a
 * slow interval; a patched plugin is flagged and never re-updated (no redraw
 * loop).
 */
(function () {
  'use strict';

  var VERSION = '1.2.0';
  var TAGS = [
    'forecast-temp-dewpt-feelslike-chart',
    'forecast-cloud-precip-humidity-chart',
    'forecast-precip-chart',
    'forecast-wind-chart'
  ];

  function noop() {}

  function killTails() {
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
      var plugins = inst.config.plugins || [];
      var hit = false;
      for (var i = 0; i < plugins.length; i++) {
        var p = plugins[i];
        if (p && p.id === 'lockedTail' && !p.__wufwNoTail) {
          p.afterDatasetsDraw = noop;
          p.__wufwNoTail = true;
          hit = true;
        }
      }
      if (hit) {
        patched++;
        try { inst.update('none'); } catch (e) {}
      }
    }
    return patched;
  }

  function tick() {
    try { killTails(); } catch (e) {}
  }

  tick();
  setInterval(tick, 800);
  window.addEventListener('load', tick);
  window.addEventListener('resize', function () { setTimeout(tick, 250); }, { passive: true });
  try { window.__wuFullWidthTail = { version: VERSION, killTails: killTails }; } catch (e) {}
})();
