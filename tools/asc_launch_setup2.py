"""Second pass: update existing availability (all but EU); fill any unanswered age-rating questions."""
import json, sys
sys.path.insert(0, "tools")
from asc_pricing import call, get_all, BUNDLE
EU = {"AUT","BEL","BGR","HRV","CYP","CZE","DNK","EST","FIN","FRA","DEU","GRC","HUN","IRL","ITA","LVA","LTU",
      "LUX","MLT","NLD","POL","PRT","ROU","SVK","SVN","ESP","SWE"}
app = get_all("/v1/apps", {"filter[bundleId]": BUNDLE})[0]; aid = app["id"]
av = call("GET", f"/v1/apps/{aid}/appAvailabilityV2").json()["data"]
print("availability id", av["id"], av["attributes"])
tas = get_all(f"/v2/appAvailabilities/{av['id']}/territoryAvailabilities", {"include": "territory", "limit": 200})
changed = 0; on = 0
for ta in tas:
    terr = ta["relationships"]["territory"]["data"]["id"]
    want = terr not in EU
    on += want
    if ta["attributes"].get("available") != want:
        r = call("PATCH", f"/v1/territoryAvailabilities/{ta['id']}", data=json.dumps({"data": {
            "type": "territoryAvailabilities", "id": ta["id"], "attributes": {"available": want}}}))
        changed += 1
        if r.status_code >= 300: print("  ", terr, r.status_code, r.text[:200])
print(f"availability: {on} of {len(tas)} territories on, {changed} changed")
if av["attributes"].get("availableInNewTerritories"):
    r = call("PATCH", f"/v2/appAvailabilities/{av['id']}", data=json.dumps({"data": {"type": "appAvailabilities",
        "id": av["id"], "attributes": {"availableInNewTerritories": False}}}))
    print("new territories off", r.status_code)

for info in get_all(f"/v1/apps/{aid}/appInfos"):
    decl = call("GET", f"/v1/appInfos/{info['id']}/ageRatingDeclaration").json().get("data")
    if not decl: continue
    a = decl["attributes"]
    print("age answers:", json.dumps(a))
    missing = {k: v for k, v in a.items() if v is None and k not in (
        "kidsAgeBand", "ageRatingOverride", "koreaAgeRatingOverride", "ageRatingOverrideV2",
        "developerAgeRatingInfoUrl", "gracRatingClassificationNumber")}
    if missing:
        bools = {k for k, v in a.items() if isinstance(v, bool)} | {"gambling", "unrestrictedWebAccess", "lootBox",
                "advertising", "ageAssurance", "healthOrWellnessTopics", "messagingAndChat", "parentalControls",
                "userGeneratedContent", "sharedLocation", "socialMedia", "socialMediaAgeRestricted"}
        fix = {k: (False if k in bools else "NONE") for k in missing}
        r = call("PATCH", f"/v1/ageRatingDeclarations/{decl['id']}", data=json.dumps({"data": {
            "type": "ageRatingDeclarations", "id": decl["id"], "attributes": fix}}))
        print("filled", sorted(fix), r.status_code, r.text[:300] if r.status_code >= 300 else "")
    print("rating:", info["attributes"].get("appStoreAgeRating"))
    break
