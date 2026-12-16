/* WU Full Width — content script (wunderground.com only).
 *
 * Mechanism: the site already has an "ad-free" layout mode keyed on
 * html.is-ad-free (see its ad-slot.css: every ad rail and <ad-slot> is
 * display:none !important under that class).  We switch that mode on, and set
 * our own data-wu-fullwidth attribute so wu.css can collapse the rail even if
 * the site's class name changes.
 *
 * The site's own JS may toggle the class (it owns it for subscribers), so the
 * setting is re-asserted if it is ever removed.
 */
(function () {
  'use strict';

  var VERSION = '1.0.0';
  var CLASS = 'is-ad-free';
  var ATTR = 'data-wu-fullwidth';

  function apply() {
    var el = document.documentElement;
    if (!el) return false;
    if (!el.classList.contains(CLASS)) el.classList.add(CLASS);
    if (el.getAttribute(ATTR) !== VERSION) el.setAttribute(ATTR, VERSION);
    watch(el);
    return true;
  }

  var watched = null;
  function watch(el) {
    if (watched === el || typeof MutationObserver === 'undefined') return;
    watched = el;
    new MutationObserver(function () {
      if (!el.classList.contains(CLASS)) el.classList.add(CLASS);
      if (el.getAttribute(ATTR) !== VERSION) el.setAttribute(ATTR, VERSION);
    }).observe(el, { attributes: true, attributeFilter: ['class', ATTR] });
  }

  // Debug hook: lets a probe read the running build off the page instead of
  // grepping the repo.
  try {
    window.__wuFullWidth = { version: VERSION, applied: false };
  } catch (e) {}

  if (!apply()) {
    // documentElement not created yet — retry as soon as it exists.
    var tries = 0;
    var t = setInterval(function () {
      if (apply() || ++tries > 200) clearInterval(t);
    }, 10);
    document.addEventListener('DOMContentLoaded', apply, { once: true });
  }
  if (window.__wuFullWidth) window.__wuFullWidth.applied = true;
})();
