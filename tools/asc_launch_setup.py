"""Launch setup the owner confirmed on 10 Dec 2026:
- App price: Free (income is from subscriptions)
- Availability: every territory except the 27 EU countries (owner's choice: no EU trader contact page)
- Content rights: uses third-party content (owner confirmed they have the rights)
- Age rating: None / No to every question
Usage: python tools/asc_launch_setup.py apply
"""
import json, sys
sys.path.insert(0, "tools")
from asc_pricing import call, get_all, BUNDLE

EU = {"AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN", "IRL",
      "ITA", "LVA", "LTU", "LUX", "MLT", "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE"}

def show(r, what):
    print(what, r.status_code, "" if r.status_code < 300 else r.text[:600])
    return r.status_code < 300

app = get_all("/v1/apps", {"filter[bundleId]": BUNDLE})[0]
aid = app["id"]

# 1. Free price
points = get_all(f"/v1/apps/{aid}/appPricePoints", {"filter[territory]": "USA"})
free = next(p for p in points if float(p["attributes"]["customerPrice"]) == 0)
show(call("POST", "/v1/appPriceSchedules", data=json.dumps({
    "data": {"type": "appPriceSchedules", "relationships": {
        "app": {"data": {"type": "apps", "id": aid}},
        "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
        "manualPrices": {"data": [{"type": "appPrices", "id": "${free}"}]}}},
    "included": [{"type": "appPrices", "id": "${free}", "attributes": {"startDate": None},
                  "relationships": {"appPricePoint": {"data": {"type": "appPricePoints", "id": free["id"]}}}}]})),
     "price: Free")

# 2. Availability (all but EU)
territories = [t["id"] for t in get_all("/v1/territories")]
included = [{"type": "territoryAvailabilities", "id": f"${{{t}}}", "attributes": {"available": t not in EU},
             "relationships": {"territory": {"data": {"type": "territories", "id": t}}}} for t in territories]
show(call("POST", "/v2/appAvailabilities", data=json.dumps({
    "data": {"type": "appAvailabilities", "attributes": {"availableInNewTerritories": False},
             "relationships": {"app": {"data": {"type": "apps", "id": aid}},
                               "territoryAvailabilities": {"data": [{"type": "territoryAvailabilities", "id": i["id"]} for i in included]}}},
    "included": included})),
     f"availability: {len([t for t in territories if t not in EU])} of {len(territories)} territories")

# 3. Content rights
show(call("PATCH", f"/v1/apps/{aid}", data=json.dumps({"data": {"type": "apps", "id": aid,
     "attributes": {"contentRightsDeclaration": "USES_THIRD_PARTY_CONTENT"}}})), "content rights")

# 4. Age rating: None / No everywhere
for info in get_all(f"/v1/apps/{aid}/appInfos"):
    if info["attributes"].get("appStoreState") not in (None, "PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED"):
        if info["attributes"].get("state") not in (None, "PREPARE_FOR_SUBMISSION"):
            continue
    decl = call("GET", f"/v1/appInfos/{info['id']}/ageRatingDeclaration").json().get("data")
    if not decl:
        print("no age rating declaration on", info["id"]); continue
    attrs = {}
    for k, v in decl["attributes"].items():
        if k in ("kidsAgeBand", "ageRatingOverride", "koreaAgeRatingOverride", "ageRatingOverrideV2", "developerAgeRatingInfoUrl"):
            continue
        if isinstance(v, bool) or k in ("gambling", "unrestrictedWebAccess", "lootBox", "seventeenPlus", "advertising",
                                         "ageAssurance", "healthOrWellnessTopics", "messagingAndChat",
                                         "parentalControls", "userGeneratedContent"):
            attrs[k] = False
        else:
            attrs[k] = "NONE"
    print("age rating fields:", ", ".join(sorted(attrs)))
    show(call("PATCH", f"/v1/ageRatingDeclarations/{decl['id']}", data=json.dumps({"data": {
        "type": "ageRatingDeclarations", "id": decl["id"], "attributes": attrs}})), "age rating")
    break

for i in get_all(f"/v1/apps/{aid}/appInfos"):
    print("APPINFO rating now:", i["attributes"].get("appStoreAgeRating"))
