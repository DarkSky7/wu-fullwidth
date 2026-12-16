# WU Full Width

A one-purpose Chromium extension for Weather Underground
(`*.wunderground.com`): it removes the right-hand **ad / "Go Premium" rail**, so
the forecast grid and charts stretch across the full content width.

## Why it's three small files (four since v1.2.0)

The site already ships an ad-free layout mode. In
`wu-static/css/ad-slot.7ab1ec0f.css`:

```css
html.is-ad-free .band-leader,
html.is-ad-free .location-band-sidebar,
html.is-ad-free ad-slot { display: none !important }
```

and `location-bands.*.css` has

```css
.location-band      { display: flex }
.location-band-main { flex: 1; min-width: 0; container-type: inline-size }
```

So adding the class to `<html>` collapses the rail and the main column — a
`flex:1` sibling — widens to fill the band, with the charts' container queries
re-laying out to the new width. No element surgery, nothing to keep in sync with
the site's markup.

- `content.js` — adds `is-ad-free` to `<html>` at `document_start` (before first
  paint, so no flash of the rail), plus our own `data-wu-fullwidth` attribute.
  A `MutationObserver` re-asserts both if the site's script removes them.
- `wu.css` — fallback rules keyed on `html[data-wu-fullwidth]` that hide the
  rail and the reserved `ad-slot.medium-rectangle` box even if the site renames
  `is-ad-free`.
- `manifest.json` — MV3, two content scripts (isolated + one MAIN-world for the
  chart plugin), no background worker, no popup, no permissions.
- `chart-tail.js` (v1.2.0) — MAIN-world script that neuters the site's
  `lockedTail` Chart.js plugin, the source of the smear over the tenth day.

## Measured effect (2026-12-15, 1600 px viewport, North Las Vegas 10-day page)

| | without | with |
|---|---|---|
| main column | 896–916 px | **1248 px** |
| right rail (`.location-band-sidebar`) | 332–352 px, visible | **0 px, hidden** |
| visible `<ad-slot>`s | 9 | **0** |
| `forecast-ten-day-view` | 896 px | **1248 px** |
| horizontal overflow | none | none |

1248 px is the whole band: the site caps its container at `max-width: 1280px`
(176 px outer margin each side at 1600), which is the site's own design and is
left alone.

### v1.1.0 — the Premium panel goes too (measured in Brave, 1075px viewport)

At v1.0.0 the panel was kept because it filled the last 5 of a 15-column track.
In Brave at 1075px the band is 1028px, so that 15-column track (1200px) overflows
and the panel showed as a clipped sliver — "thinner but still there".

What the site actually does (from its own `ten-day.js` / chart base view):

- the strip is a horizontal scroller with a 15-column track: 10 free days +
  `<premium-tease>` (5 blurred locked days + the "5 more days with Premium /
  Go Premium" panel);
- the charts draw the same track: `trackWidth = dayCount * DAY_WIDTH_PX`, where
  `dayCount = forecast-grid items (10) + premium-tease[data-locked-days]` and
  `DAY_WIDTH_PX = parseFloat(getComputedStyle(el).getPropertyValue('--day-width'))`.

v1.1.0 halves the track to the 10 free days in three parts:

1. `wu.css` hides `<premium-tease>`, registers `--day-width` as an `@property`
   `<length>` (so the computed value is a resolved px number — an unregistered
   `calc()` string parses to NaN and the chart falls back to 120), and sets
   `--day-width: calc((100cqw - 2 * var(--chart-gutter)) / 10)`.
2. `content.js` pins `data-locked-days="0"` on the panel so `measureDayCount()`
   returns 10.
3. the chart elements cache `DAY_WIDTH_PX` and `dayCount` at connect time, so
   the script re-mounts them (remove + re-insert in place, resetting the two
   instance caches first) whenever they disagree with the current day width or
   with 10 days. Same on `resize`, because the day width comes from `100cqw`.

Measured after (Brave, live, extension reloaded over CDP): 10 columns × 94 px
ending at the band's inner right edge, chart 940 px = 10 × day width, temperature
line fills **99.6%** of the canvas, strip has no overflow. Playwright run at
1600 px: **16/16 checks**, same invariants.

### v1.2.0 — the smear over the tenth day (measured in Brave, 2026-12-16)

Once the track was halved, the last day of every chart looked blurred. It is not
CSS: no element in the page carries a `blur()` filter or a `mask-image` over the
charts (the only `blur(5px)` in the DOM is `tease-days`, already hidden), and it
is not `ctx.filter`. It is the site's own **Chart.js plugin `lockedTail`**
(`views/charts/forecast-chart-base-view`): it takes each dataset's last point and
draws a flat, multi-pass smear from there to the axis end.

The hourly datasets stop ~1 day short of the axis — measured live: last `x` = 829
of a 925 px track (218 hourly points, day 9 23:00), `tailStepPx` = 3.86 — so the
smear covered exactly the tenth day once the axis was 10 days wide (before, it
covered the 5 locked days and nobody noticed).

v1.2.0 adds `chart-tail.js`, a second content script registered with
`"world": "MAIN"` — the charts live in the page's JS world and an isolated-world
content script cannot see `window.Chart`. It finds each chart via
`Chart.getChart(canvas)`, sets `lockedTail.afterDatasetsDraw` to a no-op, flags the
plugin `__wufwNoTail` so it is never re-updated, and calls `chart.update('none')`.
Re-applied on an 800 ms interval because the site re-creates charts.

Measured on the live authed page: coloured-pixel share of the last 10 % of the
temperature canvas **6.5 % → 0.5 %** (background only), and the plugin list on all
four charts reads `forecastNightBands, fixedDaySeparators, lockedTail,
forecastNowLine` with `lockedTail` neutered. Playwright: **18/18 checks** (two new
ones: plugin neutered on every chart; no smear in the last day).

Note the honest trade: the tenth day's *hourly* data is not in the page (the site
does not ship it for the free tier); the fix removes the smear rather than
inventing the missing points, so the chart lines end at day 9 23:00 *(this was
wrong; see v1.4.0 — the data does cover day 10 on a freshly loaded page)*.

### v1.3.0 — align the time origin (2026-12-16) — **REVERTED in v1.4.0**

> Superseded. Kept here because the misdiagnosis is instructive: this version
> moved the chart's time origin to the day strip's first column and shifted
> every point a day to the right, which left the first column empty. See the
> v1.4.0 entry below for what was actually happening.

With the smear gone the chart visibly ended a whole day column early. Cause is the
site's, not the extension's: it sets the chart's time origin
(`stripStartUtcMs`, cached from `measureStripStart()`) from the day of its FIRST
**forecast** hourly point, while the day strip comes from the daily model. Those
disagree by a day whenever the daily grid leads with yesterday's column —
measured live: grid `Tue 12/15`, hourly starts `2026-12-16T06:00`, so the axis
began 12/16 00:00, the data (12/15 22:00 → 12/24 23:00) ended at x=829 of 925 px,
and the tenth column was empty.

`chart-tail.js` now points `stripStartCache` at the strip's first day column and
shifts every dataset's x by the whole-day difference, clearing the cached sun
transitions so the night bands and the "now" line follow. Measured after on the
live page: firstX **84.8** → lastX **921.6** on a 925.45 px axis (gap 0.042 day =
the last hourly point at 23:00), now-line at 115.4 px = column 2, sunrise band at
26 px = column 1's 06:44. Idempotent: a fresh page whose origin already matches
the grid is left alone (gap 0.04 day).

Verification at the time: Playwright **21/21** (extension) and **17/17** (userscript).

### v1.4.0 — revert the origin move; the site's own anchor was right (2026-12-16)

Reported symptom after v1.3.0: *"the chart has shifted to the right by one day,
leaving the first day without traces."* Correct, and caused by v1.3.0.

Why v1.3.0 was wrong, from the site's own code
(`forecast-chart-base-view.*.js`):

- `xForTimestamp(t)` maps a point as
  `((Date.UTC(its day) − stripStartUtcMs) / DAY + hourFraction) × DAY_WIDTH_PX`,
  and `stripStartUtcMs` (§`measureStripStart` in the page source) is the day of the
  **first forecast hourly point**. So the axis is anchored to the **data**.
- The day strip is separate markup (`forecast-grid`), rendered at page load. A page
  left open across midnight keeps yesterday's first column while the hourly fetch
  has rolled over to today, so the strip's labels and the axis disagree by a day.
- v1.3.0 pinned the origin to that stale label and shifted every `x` by one day
  column, putting every trace one day to the RIGHT of its real date — the empty
  first column.

What the original "chart stops at day 9" was: the datasets are built **once per
chart build** from the hourly fetch that happened at page load. A page loaded at
06:00 had 218 points ending 12/25 07:00 under an axis that runs 10 days from 12/16,
so the last column was mostly empty. A fresh load at 00:00 has 240 points
(12/16 00:00 → 12/25 23:00) and fills all ten columns. Nothing to patch — **reload
the page**.

Chart-tail.js is now back to one job (neuter `lockedTail`); it never touches the
chart's data, x values or origin. Structural checks instead of the old alignment
ones:

- `anchor`: recomputes every point's expected `x` from its own `ts` and the host's
  own `stripStartUtcMs`, and requires **max error ≤ 0.05 px** — catches any day
  shift in either direction.
- `ALIGN_SIM`: re-runs `patchCharts()` on a live chart and requires **0 px moved**
  and an unchanged origin — catches a re-introduction of the v1.3.0 poke.

Measured live in Brave after a reload (2026-12-16 07:30 PST): grid `Wed 12/16` …
`Fri 12/25` (10 columns), hourly `12/16 00:00 → 12/25 23:00` (240 pts),
firstX **0** → lastX **921.6** on a 925.45 px axis (gap 0.042 day = the 23:00 last
point), no smear. Playwright: extension **21/21**, userscript **17/17**.

## Install

**Chromium** — loaded straight from this repo: the Chromium desktop shortcut's
`--load-extension` list ends with `F:\Documents\GitHub\wu-fullwidth` (added
2026-12-15).

**Brave** — same mechanism, added 2026-12-15. All four taskbar / Quick-Launch
Brave shortcuts now point at the live install
(`C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe`, 159.x) and
pass:

```
--force-color-profile=display-p3-d65 --remote-debugging-port=9223
--load-extension=F:\Documents\GitHub\yt-vp9-preference,F:\Documents\GitHub\wu-fullwidth
```

Two things that were wrong before this and are worth knowing:

- `D:\Programs\Brave\Application\brave.exe` is a **stale 155.1.97.59** copy; the
  profile (`%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data`, last used by
  159) is current. A pin pointing at the old binary is the likely reason Brave
  looked "down".
- `C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Brave.lnk` needs admin
  to edit and still carries no flags. Launching from a taskbar pin (or from an
  already-running Brave) loads the extension; only a cold start from that Start
  Menu entry would miss it.

No copy lives in `D:\Programs\Chromium\local-ext` or anywhere else, so there is
no second build to drift.

Manual equivalent: `brave://extensions` (or `chrome://extensions`) → Developer
mode → **Load unpacked** → `F:\Documents\GitHub\wu-fullwidth`.

Note `chrome.management`-style dev flags are not needed: `--load-extension` is
what already loads `yt-vp9-preference` in Brave, and `Extensions.loadUnpacked`
over CDP re-registers the same way (location 8 — session, re-supplied by the
shortcut flags each launch).

## Firefox / Zen

The same files load via `about:debugging` → This Firefox → Load Temporary
Add-on → `manifest.json` (temporary until restart). A permanent install needs
AMO signing (unlisted is auto-approved) — same route as the DarkMode add-on.

## Verification

`F:/Documents/GitHub/Meta/.venv/Scripts/python.exe scripts/verify.py`

Loads the real extension into a real Chromium via a persistent profile, opens
the North Las Vegas forecast page twice — with and without the extension — and
asserts 11 checks: the extension is active (`data-wu-fullwidth` on `<html>`),
`is-ad-free` is on, the control run was clean, the rail was visible without it
and gone with it, the main column widened and fills the band, zero ad slots
remain, the strip still fills the band, no horizontal overflow.

Screenshots: `F:/tmp/msi/images/wu-without-ext.png` / `wu-with-ext.png`.

Notes for anyone re-running it:

- Playwright's headless shell for the installed binding is not on this box, so
  the script points `executable_path` at the full build in
  `D:/Programs/ms-playwright/chromium-*/chrome-win64/chrome.exe`. A content
  script runs in an isolated world, so `window.__wuFullWidth` is NOT visible to
  page JS — the proof is the `data-wu-fullwidth` attribute and the class on
  `<html>`, which the content script's world does share.
- A probe script must set `EXT` to this repo explicitly if it lives outside it
  (`Path(__file__).parent.parent` silently pointed at `F:/tmp` once and
  "proved" the extension did nothing).

## Debug hook

`window.__wuFullWidth.version` — in the content script's world only; see above.


## Distribution channels

| channel | artifact | state |
|---|---|---|
| Chromium (this machine) | repo loaded via `--load-extension` | live, v1.4.0 (reload the tab; reload the ext if the badge is older) |
| Brave (this machine) | same path, taskbar shortcuts | live, v1.4.0 (reload the tab; Brave's unpacked copy predates chart-tail.js until the ext is reloaded at `brave://extensions`) |
| Firefox / Zen — AMO listed | `dist/wu-fullwidth-1.1.0.zip` | **submitted** via API 2026-12-15: add-on id 3169279, slug `wu-fullwidth`, status `nominated`, version `unreviewed`; 1.2.0 not yet uploaded |
| Greasy Fork userscript | `userscript/wu-fullwidth.user.js` (generated by `scripts/build_userscript.py`, verified by `scripts/verify_userscript.py` 17/17) | posted 2026-12-16; regenerated for v1.4.0 (chart-tail: lockedTail off only — origin move reverted) |
| Chrome Web Store | `dist/wu-fullwidth-1.1.0-chrome.zip` (manifest without the gecko id) + `store/icon-128.png` + `store/screenshot-1-1280x800.png` | **dropped** — Mike declined the $5 developer registration (2026-12-15); package kept in case he changes his mind |
| GitHub | `https://github.com/DarkSky7/wu-fullwidth` | **live**, branch `main`, pushed 2026-12-15; public. Raw userscript: `https://raw.githubusercontent.com/DarkSky7/wu-fullwidth/main/userscript/wu-fullwidth.user.js` |

Listing text for every channel: `store/listing.md`.
AMO helper: `scripts/amo_release.py {package|auth|upload|check}` (same key pair as DarkMode,
`C:/Users/Mike2/.ssh/amo-darkmode.env`; GUID `wu-fullwidth@landis.cc`).
