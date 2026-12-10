"""Attach a processed build to the editable App Store version.
Usage: python tools/asc_attach_build.py <build number>"""
import json, sys, time
sys.path.insert(0, "tools")
from asc_pricing import call, get_all, BUNDLE
want = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].isdigit() else None
app = get_all("/v1/apps", {"filter[bundleId]": BUNDLE})[0]; aid = app["id"]
build = None
for _ in range(40):
    builds = get_all("/v1/builds", {"filter[app]": aid, "sort": "-uploadedDate", "limit": 10})
    cand = [b for b in builds if (want is None or b["attributes"]["version"] == want)]
    if cand:
        b = cand[0]; st = b["attributes"]["processingState"]
        print("build", b["attributes"]["version"], st, "encryption:", b["attributes"].get("usesNonExemptEncryption"))
        if st == "VALID": build = b; break
        if st in ("FAILED", "INVALID"): sys.exit("build processing failed")
    else:
        print("build", want, "not visible yet")
    time.sleep(30)
if not build: sys.exit("build not processed in time")
if build["attributes"].get("usesNonExemptEncryption") is None:
    r = call("PATCH", f"/v1/builds/{build['id']}", data=json.dumps({"data": {"type": "builds", "id": build["id"],
        "attributes": {"usesNonExemptEncryption": False}}}))
    print("export compliance (standard HTTPS only):", r.status_code, r.text[:200] if r.status_code >= 300 else "")
for v in get_all(f"/v1/apps/{aid}/appStoreVersions"):
    if v["attributes"].get("appStoreState") in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED"):
        r = call("PATCH", f"/v1/appStoreVersions/{v['id']}/relationships/build",
                 data=json.dumps({"data": {"type": "builds", "id": build["id"]}}))
        print("attach to", v["attributes"]["versionString"], r.status_code, r.text[:200] if r.status_code >= 300 else "")
