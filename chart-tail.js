/* WU Full Width — chart-tail.js  (MAIN world)   v1.4.0
 *
 * Why this file exists: the site's charts are Chart.js instances living in the
 * PAGE's JS world. A content script runs in an isolated world, so it cannot see
 * window.Chart or the chart instance. This file is registered as a second
 * content script with "world": "MAIN" (Chrome 111+, Firefox 128+) so it can.
 *
 * What it does — ONE thing: neuter the site's `lockedTail` Chart.js plugin.
 *   1. That plugin draws a flat, multi-pass smear from each dataset's LAST point
 *      out to the axis end (ForecastChartBaseView.drawLockedTail). Once WU Full
 *      Width halves the track to the 10 free days, the hourly datasets (which can
 *      stop short of the axis end) leave that smear covering the last day --
 *      the "blur across the charts in the tenth day".
 *      Measured 2026-12-16 (Brave 159, logged in): datasets ended at x=829 on a
 *      925px track; neutering the plugin dropped the coloured-pixel share of the
 *      last 10% of the canvas from ~6.5% to ~0.5%.
 *
 * v1.3.0 ALSO moved the chart's time origin (stripStartCache) to the day strip's
 * first column and shifted every point's x to match. That was WRONG and is
 * reverted here as v1.4.0. What it got wrong:
 *   - xForTimestamp() maps a point as ((Date.UTC(its day) - stripStartUtcMs)/DAY
 *     + hourFraction) * dayWidth, and the site derives stripStartUtcMs from the
 *     FIRST FORECAST HOUR (measureStripStart -> forecastHourlyCollection
 *     .validTimeLocals[0]). So the site's axis is anchored to the DATA.
 *   - The day strip is separate markup (forecast-grid) rendered at page load. If
 *     the page has been open across midnight the strip still leads with
 *     yesterday's column while the hourly fetch has rolled to today, so the
 *     strip's labels and the axis disagree by a day.
 *   - Pointing the origin at the strip's stale label and shifting x by a day made
 *     every trace sit one day to the RIGHT of its real date and left the first
 *     column empty -- exactly the "chart has shifted right by one day" report.
 *     The origin must therefore stay the site's own.
 *   - The earlier symptom ("the chart stops at day 9") was not a mapping bug at
 *     all: the datasets are built once per chart build from the hourly fetch that
 *     happened at page load. A page loaded at 06:00 has 218 points ending 12/25
 *     07:00 with an axis that runs 10 days from 12/16, so the last column is
 *     mostly empty until the page is reloaded (a fresh load at 00:00 has 240
 *     points and fills all ten columns). Nothing to patch; reload the page.
 *
 * The site re-creates charts on re-render and on resize, so this re-runs on a
 * slow interval; a patched plugin is flagged and never re-updated (no redraw
 * loop). It never touches the chart's data or scale.
 */
(function () {
  'use strict';

  var VERSION = '1.4.0';
  var TAGS = [
    'forecast-temp-dewpt-feelslike-chart',
    'forecast-cloud-precip-humidity-chart',
    'forecast-precip-chart',
    'forecast-wind-chart'
  ];

  function noop() {}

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
