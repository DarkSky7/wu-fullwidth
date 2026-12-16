"""Prove the Greasy Fork userscript on the live page (no extension loaded).

Playwright Chromium, persistent profile WITHOUT --load-extension, the generated
userscript injected with add_init_script (the same hook Tampermonkey uses), then
the identical measurements scripts/verify.py makes for the extension.

    F:/Documents/GitHub/Meta/.venv/Scripts/python.exe scripts/verify_userscript.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify as V  # noqa: E402  (MEASURE, URL, chromium_exe, TMP, SHOTS)

US = Path(__file__).resolve().parent.parent / "userscript" / "wu-fullwidth.user.js"


def main() -> int:
    src = US.read_text(encoding="utf-8")
    profile = V.TMP / "userscript"
    if profile.exists():
        shutil.rmtree(profile, ignore_errors=True)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(profile), headless=True, executable_path=V.chromium_exe(),
            viewport={"width": 1600, "height": 1000},
            args=["--no-first-run", "--no-default-browser-check"])
        ctx.add_init_script(src)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(V.URL, wait_until="domcontentloaded", timeout=90000)
        try:
            page.wait_for_selector(".location-band-sidebar", timeout=45000)
        except Exception:
            pass
        page.wait_for_timeout(12000)
        on = page.evaluate(V.MEASURE)
        try:
            on["alignSim"] = json.loads(page.evaluate(V.ALIGN_SIM))
        except Exception as exc:                        # noqa: BLE001
            on["alignSim"] = {"err": str(exc)}
        V.SHOTS.mkdir(parents=True, exist_ok=True)
        shot = V.SHOTS / "wu-userscript.png"
        page.screenshot(path=str(shot))
        on["screenshot"] = str(shot)
        ctx.close()

    print(json.dumps(on, indent=2))
    dw = float(str(on["dayWidth"]).replace("px", "") or 0)
    checks = [
        ("userscript active on the page", on["marker"] == "1.4.0"),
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
         (on.get("tailGapDays") is not None and on["tailGapDays"] <= 0.05)
         or (isinstance(on.get("tailColorPct"), (int, float)) and on["tailColorPct"] <= 2.0)),
        ("site ad-free mode switched on", "is-ad-free" in on["htmlClass"]),
        ("rail gone", on["railsVisible"] == 0),
        ("Premium panel hidden", on["teaserVisible"] is False),
        ("locked-day count pinned to 0", on["teaserLocked"] == "0"),
        ("10 day columns present", on["nItems"] == 10),
        ("10 day columns fill the band", on["lastItemRight"] is not None
         and abs(on["lastItemRight"] - (on["mainRight"] - 44)) <= 6),
        ("chart width == 10 x day width",
         on["chartW"] is not None and abs(on["chartW"] - 10 * dw) <= 4),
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
    raise SystemExit(main())
