# Store listing text — WU Full Width 1.1.0

Paste-ready. Same words for AMO and Greasy Fork; trim per field cap. The Chrome Web Store
channel was dropped (the $5 developer registration was declined), so its questionnaire
below is reference only.

## Name
WU Full Width

## Short summary (≤132 chars for Chrome; AMO ≤250)
Removes Weather Underground's right-hand ad rail and "5 more days with Premium" panel; forecasts and charts fill the width.

## Full description
Weather Underground lays its 10-day forecast out beside a right-hand ad rail, and on
narrower windows the "5 more days with Premium" panel is clipped mid-word because the
strip is a 15-column track (10 free days + 5 locked) that no longer fits the page.

WU Full Width does two things:

- switches on the site's own ad-free layout, which collapses the right-hand rail;
- hides the "5 more days with Premium / Go Premium" panel and resizes the ten free days
  so the forecast columns and every chart below them span the full content width.

What it is not: no background service, no popup, no permissions, no analytics, no remote
code. It is one content script (content.js) and one stylesheet (wu.css), both small
enough to read in a couple of minutes.

If Weather Underground changes its layout the extension simply stops having an effect;
nothing breaks and nothing else is injected.

## Category
- Chrome Web Store: Tools
- AMO: Appearance (already set)

## Language
English (en-US)

## Website / support
https://github.com/DarkSky7/wu-fullwidth

## Privacy practices (reference — Chrome Web Store channel dropped; useful for AMO review)
- Single purpose: restyle wunderground.com forecast pages to full width and hide the ad
  rail / Premium panel.
- Does it collect user data? **No** — nothing is transmitted or stored; the script reads
  only the page it runs on.
- Permissions requested: **none** (content script on `https://*.wunderground.com/*` only).
- Remote code: no.

## Assets
- icon: `store/icon-128.png` (128×128) — also `store/icon-48.png`, `store/icon-16.png`
- screenshot: `store/screenshot-1-1280x800.png` (1280×800, extension enabled)
- package for Chrome Web Store: `dist/wu-fullwidth-1.1.0-chrome.zip`
- package for AMO: `dist/wu-fullwidth-1.1.0.zip` (already uploaded — add-on id 3169279,
  slug `wu-fullwidth`, status `nominated`, version file `unreviewed`)

## AMO
Already submitted through the API on 2026-12-15 (`scripts/amo_release.py upload`);
https://addons.mozilla.org/en-US/firefox/addon/wu-fullwidth/ shows the review state.

## Greasy Fork
After the GitHub repo is public, submit the generated userscript:
https://raw.githubusercontent.com/DarkSky7/wu-fullwidth/main/userscript/wu-fullwidth.user.js

Greasy Fork asks for: script name (above), description (short summary above), category
(same as AMO), and it reads @version / @match from the header. Leave the "additional
info" blank; license MIT.
