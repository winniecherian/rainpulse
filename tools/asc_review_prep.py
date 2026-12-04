"""Prepare App Review items that don't need the owner's personal details.

- Subscription group display name (en-US), so the 4 subscriptions stop showing "Missing metadata"
- App Review screenshot of the upgrade screen for each subscription
- Version 1.0 release set to MANUAL (the owner presses Release)
- Featuring nomination draft: wording that matches the app, and the launch date
Usage: python tools/asc_review_prep.py apply
"""
import hashlib, json, os, sys
import requests
sys.path.insert(0, "tools")
from asc_pricing import call, get_all, BUNDLE

SHOT = "store/review/paywall.png"
LAUNCH = "2026-12-15T00:00:00Z"
NOMINATION = (
    "RainPulse answers the weather question people ask most: when will it rain? Its Rain Clock turns the next "
    "two hours into a dial so anyone can read when rain starts, how heavy it gets and when it stops. It is built "
    "to be honest: every forecast shows how sure it is (four independent weather models compared in plain words), "
    "and a 'Forecast vs reality' score shows how often RainPulse was right at your location, checked against "
    "Rain Truth reports from people nearby. Official government warnings are free for everyone (India's NDMA "
    "SACHET, Apple Weather elsewhere), and flooded-street alerts help monsoon cities. Native SwiftUI with "
    "WeatherKit, WidgetKit, CloudKit and on-device Apple Intelligence. NASA satellite map styles. 11 languages "
    "including Hindi, Tamil, Arabic, Japanese and Vietnamese. No account, no ads, no tracking.")

def ok(r, what):
    print(what, r.status_code, "" if r.status_code < 300 else r.text[:300])
    return r.status_code < 300

app = get_all("/v1/apps", {"filter[bundleId]": BUNDLE})[0]
aid = app["id"]

# 1. Subscription group display name
for grp in get_all(f"/v1/apps/{aid}/subscriptionGroups"):
    locs = get_all(f"/v1/subscriptionGroups/{grp['id']}/subscriptionGroupLocalizations")
    if not any(l["attributes"]["locale"] == "en-US" for l in locs):
        ok(call("POST", "/v1/subscriptionGroupLocalizations", data=json.dumps({"data": {
            "type": "subscriptionGroupLocalizations",
            "attributes": {"locale": "en-US", "name": "RainPulse Premium", "customAppName": "RainPulse"},
            "relationships": {"subscriptionGroup": {"data": {"type": "subscriptionGroups", "id": grp["id"]}}}}})),
           "group localization en-US")
    else:
        print("group localization en-US already present")

    # 2. Review screenshot per subscription
    data = open(SHOT, "rb").read()
    for s in get_all(f"/v1/subscriptionGroups/{grp['id']}/subscriptions"):
        pid = s["attributes"]["productId"]
        have = call("GET", f"/v1/subscriptions/{s['id']}/appStoreReviewScreenshot").json().get("data")
        if have:
            print(pid, "review screenshot already present"); continue
        r = call("POST", "/v1/subscriptionAppStoreReviewScreenshots", data=json.dumps({"data": {
            "type": "subscriptionAppStoreReviewScreenshots",
            "attributes": {"fileName": "paywall.png", "fileSize": len(data)},
            "relationships": {"subscription": {"data": {"type": "subscriptions", "id": s["id"]}}}}}))
        if not ok(r, f"{pid} reserve screenshot"): continue
        res = r.json()["data"]
        for op in res["attributes"]["uploadOperations"]:
            chunk = data[op["offset"]:op["offset"] + op["length"]]
            headers = {h["name"]: h["value"] for h in op.get("requestHeaders", [])}
            up = requests.request(op["method"], op["url"], headers=headers, data=chunk, timeout=60)
            print(pid, "upload part", up.status_code)
        ok(call("PATCH", f"/v1/subscriptionAppStoreReviewScreenshots/{res['id']}", data=json.dumps({"data": {
            "type": "subscriptionAppStoreReviewScreenshots", "id": res["id"],
            "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})),
           f"{pid} commit screenshot")

# 3. Manual release
for v in get_all(f"/v1/apps/{aid}/appStoreVersions"):
    if v["attributes"].get("appStoreState") in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED"):
        ok(call("PATCH", f"/v1/appStoreVersions/{v['id']}", data=json.dumps({"data": {
            "type": "appStoreVersions", "id": v["id"], "attributes": {"releaseType": "MANUAL"}}})),
           f"version {v['attributes']['versionString']} release MANUAL")

# 4. Nomination draft
r = call("GET", "/v1/nominations", params={"filter[relatedApps]": aid, "filter[state]": "DRAFT"})
for n in (r.json().get("data") or []) if r.status_code < 300 else []:
    ok(call("PATCH", f"/v1/nominations/{n['id']}", data=json.dumps({"data": {"type": "nominations", "id": n["id"],
        "attributes": {"submitted": False, "name": "RainPulse launch: the honest rain app", "description": NOMINATION,
                       "publishStartDate": LAUNCH,
                       "supplementalMaterialsUris": ["https://rainpulse-app.web.app/"]}}})),
       "nomination draft updated")
if r.status_code >= 300:
    print("nominations list", r.status_code, r.text[:200])

# Report
for grp in get_all(f"/v1/apps/{aid}/subscriptionGroups"):
    for s in get_all(f"/v1/subscriptionGroups/{grp['id']}/subscriptions"):
        print("STATE", s["attributes"]["productId"], s["attributes"].get("state"))
