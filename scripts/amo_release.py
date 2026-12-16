#!/usr/bin/env python
"""AMO (addons.mozilla.org) release helper for WU Full Width.

Modelled on DarkMode's scripts/amo-release.py (same JWT scheme, same credential file,
same two-step upload -> create-version flow), trimmed to this add-on.

    python scripts/amo_release.py package   # dist/wu-fullwidth-<ver>.zip
    python scripts/amo_release.py auth      # read-only: does the key work
    python scripts/amo_release.py upload    # upload + create version (listed)
    python scripts/amo_release.py check     # what AMO has for this GUID

Credentials: same AMO API key pair as DarkMode, in
`C:/Users/Mike2/.ssh/amo-darkmode.env` (AMO_JWT_ISSUER / AMO_JWT_SECRET; account-wide).
`AMO_CHANNEL` defaults to "listed".
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://addons.mozilla.org/api/v5"
GUID = "wu-fullwidth@landis.cc"
SLUG = "wu-fullwidth"
ENV_PATH = os.environ.get("AMO_ENV") or "C:/Users/Mike2/.ssh/amo-darkmode.env"
DIST = os.path.join(ROOT, "dist")

_CRLF = chr(13) + chr(10)
_FILES = ("manifest.json", "content.js", "wu.css")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def jwt(issuer: str, secret: str) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"},
                                separators=(",", ":")).encode())
    now = int(time.time())
    payload = _b64url(json.dumps({"iss": issuer, "jti": uuid.uuid4().hex,
                                  "iat": now, "exp": now + 300},
                                 separators=(",", ":")).encode())
    signing_input = (header + "." + payload).encode()
    sig = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    return header + "." + payload + "." + _b64url(sig)


def load_env() -> dict:
    env = {}
    if os.path.exists(ENV_PATH):
        for line in open(ENV_PATH, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def _creds():
    env = load_env()
    issuer = env.get("AMO_JWT_ISSUER") or env.get("AMO_JWT_ISSUE") or env.get("AMO_API_KEY")
    secret = env.get("AMO_JWT_SECRET") or env.get("AMO_API_SECRET")
    return issuer, secret, env


def http(url, data=None, headers=None, method=None):
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def post(url, data, headers):
    for _ in range(3):
        status, raw = http(url, data=data, headers=headers, method="POST")
        if status in (200, 201, 202) or status < 500:
            return status, raw
        time.sleep(4)
    return status, raw


def cmd_package():
    manifest = json.load(open(os.path.join(ROOT, "manifest.json"), encoding="utf-8"))
    ver = manifest["version"]
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, "wu-fullwidth-%s.zip" % ver)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in _FILES:
            z.write(os.path.join(ROOT, f), f)
    print("wrote %s (%d bytes)" % (out, os.path.getsize(out)))
    return out, ver


def cmd_auth():
    issuer, secret, _ = _creds()
    if not issuer or not secret:
        print("no credentials in %s" % ENV_PATH)
        return 2
    status, raw = http(API + "/addons/addon/?lang=en-US",
                       headers={"Authorization": "JWT " + jwt(issuer, secret)})
    print("authenticated GET /addons/addon/ -> http %s" % status)
    if status != 200:
        print(raw[:300].decode("utf-8", "replace"))
        return 1
    data = json.loads(raw)
    print("add-ons this key can publish to: %s" % data.get("count"))
    for a in data.get("results", []):
        print("  %-32s %-32s %s" % (a.get("slug"), a.get("guid"), a.get("status")))
    return 0


def cmd_upload():
    issuer, secret, env = _creds()
    if not issuer or not secret:
        print("no credentials at %s" % ENV_PATH)
        return 2
    path, ver = cmd_package()
    channel = env.get("AMO_CHANNEL", "listed")
    auth = {"Authorization": "JWT " + jwt(issuer, secret)}

    # 1. upload the file
    boundary = "----wu" + uuid.uuid4().hex
    blob = open(path, "rb").read()
    kind = "Content-Disposition: form-data; name="
    body = ((("--" + boundary + _CRLF + kind + '"channel"' + _CRLF + _CRLF
              + channel + _CRLF).encode())
            + ((("--" + boundary + _CRLF + kind + '"upload"; filename="'
                 + os.path.basename(path) + '"' + _CRLF
                 + "Content-Type: application/octet-stream" + _CRLF + _CRLF).encode()))
            + blob + (_CRLF + "--" + boundary + "--" + _CRLF).encode())
    headers = dict(auth)
    headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
    status, raw = post(API + "/addons/upload/", body, headers)
    if status not in (200, 201, 202):
        print("upload failed: http %s %s" % (status, raw[:500].decode("utf-8", "replace")))
        return 1
    up = json.loads(raw)
    uid = up.get("uuid")
    print("uploaded %s uuid=%s" % (os.path.basename(path), uid))

    # 2. wait for server-side validation
    info = up
    for _ in range(40):
        status, raw = http("%s/addons/upload/%s/" % (API, uid), headers=auth)
        if status == 200:
            info = json.loads(raw)
            if info.get("processed"):
                break
        time.sleep(2)
    if not info.get("valid"):
        print("AMO rejected the file:")
        print(json.dumps(info.get("validation", {}), indent=2)[:2000])
        return 1
    print("validation: passed")

    # 3a. add-on already exists? then create the version on it.
    status, raw = http("%s/addons/addon/%s/" % (API, GUID), headers=auth)
    exists = (status == 200)
    h2 = dict(auth)
    h2["Content-Type"] = "application/json"
    if exists:
        url = "%s/addons/addon/%s/versions/" % (API, GUID)
        payload = json.dumps({"upload": uid}).encode()
    else:
        url = API + "/addons/addon/"
        manifest = json.load(open(os.path.join(ROOT, "manifest.json"), encoding="utf-8"))
        name = manifest.get("name", "WU Full Width")
        payload = json.dumps({
            "upload": uid,
            "slug": SLUG,
            "version": {
                "upload": uid,
                "license": "MIT",
                "release_notes": {"en-US": (
                    "1.1.0 - removes the right-hand ad rail and the '5 more days with "
                    "Premium' panel, and stretches the 10-day forecast and charts to "
                    "full width.")},
            },
            "name": {"en-US": name},
            "summary": {"en-US": manifest.get("description", "")[:250]},
            "description": {"en-US": (
                "Weather Underground lays its 10-day forecast out beside a right-hand "
                "ad rail (and, on narrow windows, clips the '5 more days with Premium' "
                "panel). This extension hides that rail and the Premium panel, then "
                "sizes the ten free days so the forecast columns and every chart fill "
                "the content width. No permissions, no background worker, no data "
                "collected; the code is one small content script you can read.")},
            "homepage": {"en-US": "https://github.com/DarkSky7/wu-fullwidth"},
            "categories": {"firefox": ["appearance"]},
            "is_experimental": False,
            "requires_payment": False,
        }).encode()
    status, raw = post(url, payload, h2)
    print("create -> http %s %s" % (status, raw[:400].decode("utf-8", "replace")))
    if status in (200, 201, 202):
        print("submitted version %s (%s)" % (ver, channel))
        return 0
    return 1


def cmd_check():
    issuer, secret, _ = _creds()
    auth = {"Authorization": "JWT " + jwt(issuer, secret)} if issuer and secret else {}
    for url in ("%s/addons/addon/%s/" % (API, GUID),
                "%s/addons/addon/%s/versions/?page_size=10" % (API, GUID)):
        status, raw = http(url, headers=auth)
        print("GET %s -> %s" % (url, status))
        try:
            d = json.loads(raw)
        except Exception:
            print(raw[:200].decode("utf-8", "replace"))
            continue
        if "versions" in url and isinstance(d, dict) and "results" in d:
            for v in d["results"]:
                print("  %-8s %-9s %s" % (v["version"], v.get("channel"),
                                          v.get("file", {}).get("status")))
        else:
            print("  ", json.dumps({k: d.get(k) for k in
                                    ("name", "slug", "guid", "status", "listed")})[:300])
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    fn = {"package": cmd_package, "auth": cmd_auth, "upload": cmd_upload,
          "check": cmd_check}.get(cmd)
    if not fn:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(fn() or 0)
