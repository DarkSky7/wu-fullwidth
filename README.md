# WU Full Width

A one-purpose Chromium extension for Weather Underground
(`*.wunderground.com`): it removes the right-hand **ad / "Go Premium" rail**, so
the forecast grid and charts stretch across the full content width.

## Why it's three small files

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
- `manifest.json` — MV3, one content script, no background worker, no popup,
  no permissions.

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

### What is deliberately NOT hidden

`<premium-tease>` — the blurred **"5 more days with Premium / Go Premium"**
panel. Measured: it is not an overlay. It fills the last 5 of the strip's 15
`--day-width` columns (`--tease-left: calc(10 * var(--day-width))`), and the
charts reserve the same 15-day axis, so the 10 free days plot over 10/15 of the
canvas. Hiding the panel leaves a blank five-column gap in the forecast row.
With the rail gone the 15 columns happen to fit the band exactly, so the strip
now reads as: 10 forecast days + the Premium panel at the right end, no gap.

`scripts/verify.py` asserts this (`strip still fills the band`), because the
obvious "also block the Go Premium panel" tweak is the one that breaks the row.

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
