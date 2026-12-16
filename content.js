/* WU Full Width — v1.2.0
 *
 * v1.2.0 — disable the site's `lockedTail` Chart.js plugin.
 *   Measured 2026-12-16 on the live page (Brave, logged in, dpr 2.6): the hourly
 *   datasets stop at ~day 9 (last x 829 of a 925px track) while the axis runs to
 *   the end of day 10, and the chart's `lockedTail` plugin draws a flat, multi-pass
 *   smear of the last value from there to the axis end — that smear is the "blur
 *   across the charts in the tenth day". It is NOT a CSS filter (no element in the
 *   page carries filter/mask-image: blur beyond `tease-days`, which wu.css hides)
 *   and it is not a canvas ctx.filter. Once the track is halved to 10 days the
 *   smear covers exactly the whole tenth day, which is why it became visible.
 *   The plugin lives in the chart's `config.plugins` (id "lockedTail"); neutering
 *   its afterDatasetsDraw and calling update('none') removes it. Verified by
 *   pixel scan: coloured-pixel share of the last 10% of the canvas went 6.5% -> 0.5%.
 *   Charts are re-created by the site, so this is re-applied on every schedule().
 *
 * What the site does (measured 2026-12-15 in Brave, 1075px viewport):
 *   - the 10-day strip is a horizontal scroller containing a 15-column track:
 *     10 free days + <premium-tease> (5 blurred locked days + the "5 more days
 *     with Premium / Go Premium" panel) — and the charts reserve the same
 *     15-day track, drawn at --day-width px per day.
 *   - <premium-tease> reads data-locked-days="5" and the chart base view's
 *     measureDayCount() = forecast-grid items (10) + that locked count.
 *
 * So hiding the panel alone leaves a 5-column hole. This does the three-part
 * fix that halves the track to the 10 free days:
 *   1. wu.css hides <premium-tease>, registers --day-width as a <length> so the
 *      computed value is a real px number (the chart does
 *      parseFloat(getComputedStyle(...).getPropertyValue('--day-width')) — a
 *      raw calc() string would parse to NaN and fall back to 120), and sets
 *      --day-width = (container - 2 gutters) / 10.
 *   2. this script pins data-locked-days="0" so measureDayCount() returns 10.
 *   3. the chart elements cache DAY_WIDTH_PX and dayCount at connect time, so
 *      they are re-mounted (remove + re-insert in place) whenever the cached
 *      values disagree with the current day width / 10 days. Re-inserting the
 *      same element does NOT re-run the constructor, hence the cache reset on
 *      the instance first — without it dayCount stays at the stale 15.
 */
(function () {
  'use strict';

  var VERSION = '1.3.0';
  var CLASS = 'is-ad-free';
  var ATTR = 'data-wu-fullwidth';
  var TAGS = [
    'forecast-temp-dewpt-feelslike-chart',
    'forecast-cloud-precip-humidity-chart',
    'forecast-precip-chart',
    'forecast-wind-chart'
  ];
  var FREE_DAYS = 10;

  function root() {
    return document.documentElement;
  }

  function stamp() {
    var el = root();
    if (!el) return;
    if (!el.classList.contains(CLASS)) el.classList.add(CLASS);
    if (el.getAttribute(ATTR) !== VERSION) el.setAttribute(ATTR, VERSION);
  }

  function killTeaser() {
    var list = document.querySelectorAll('premium-tease');
    for (var i = 0; i < list.length; i++) {
      if (list[i].getAttribute('data-locked-days') !== '0') {
        list[i].setAttribute('data-locked-days', '0');
      }
    }
  }

  function syncCharts() {
    for (var k = 0; k < TAGS.length; k++) {
      var c = document.querySelector(TAGS[k]);
      if (!c || !c.isConnected) continue;
      var want = parseFloat(getComputedStyle(c).getPropertyValue('--day-width'));
      if (!(want > 0)) continue;
      var have = c.DAY_WIDTH_PX || 0;
      var days = c.dayCountCache;
      if (Math.abs(have - want) > 0.5 || days !== FREE_DAYS) {
        c.dayCountCache = 0;   // force measureDayCount() to re-read the DOM
        c.DAY_WIDTH_PX = 0;
        var p = c.parentElement, next = c.nextSibling;
        c.remove();
        p.insertBefore(c, next);  // triggers connectedCallback -> re-measure
      }
    }
  }

  var timer = null;
  function schedule(ms) {
    if (timer) clearTimeout(timer);
    timer = setTimeout(function () {
      timer = null;
      stamp();
      killTeaser();
      syncCharts();
    }, ms || 80);
  }

  var watchedRoot = null, observer = null;
  function watch() {
    var el = root();
    if (!el || watchedRoot === el || typeof MutationObserver === 'undefined') return;
    watchedRoot = el;
    observer = new MutationObserver(function (muts) {
      for (var i = 0; i < muts.length; i++) {
        var m = muts[i];
        if (m.type === 'attributes' && m.attributeName === 'class') {
          stamp();
        } else {
          schedule();
        }
      }
    });
    observer.observe(el, { attributes: true, attributeFilter: ['class'] });
    observer.observe(el, { childList: true, subtree: true });
    observer.observe(document, { childList: true, subtree: true });
  }

  // The site reads --day-width once at connect time and caches the day count, so
  // a viewport resize needs the same re-sync.
  var rTimer = null;
  window.addEventListener('resize', function () {
    if (rTimer) clearTimeout(rTimer);
    rTimer = setTimeout(function () { rTimer = null; killTeaser(); syncCharts(); }, 220);
  }, { passive: true });

  function init() {
    stamp();
    watch();
    schedule(0);
    setTimeout(function () { schedule(0); }, 400);
    setTimeout(function () { schedule(0); }, 1500);
    setTimeout(function () { schedule(0); }, 4000);
  }

  if (!root()) {
    var tries = 0;
    var t = setInterval(function () {
      if (root()) { clearInterval(t); init(); }
      else if (++tries > 200) clearInterval(t);
    }, 10);
  } else {
    init();
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { schedule(0); }, { once: true });
  }
  window.addEventListener('load', function () { schedule(0); }, { once: true });

  try {
    window.__wuFullWidth = { version: VERSION, applied: true };
  } catch (e) {}
})();
