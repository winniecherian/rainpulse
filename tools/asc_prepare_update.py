"""Prepare an app update: create the version, add 'What's New' in every language, attach the
processed build and put it in a draft review submission. Does NOT submit (the owner presses Submit).
Usage: python tools/asc_prepare_update.py <version> <build number>"""
import json, sys, time
sys.path.insert(0, "tools")
from asc_pricing import call, get_all, BUNDLE

# The tools workflow passes everything as one argument ("1.0.1 118"), so split it.
ARGS = " ".join(sys.argv[1:]).split()
VERSION = ARGS[0] if ARGS else "1.0.1"
BUILD = ARGS[1] if len(ARGS) > 1 else None
NOTES = {
    "en": "Faster, more reliable rain map: map images now load through our own cache, so the rain layer stays quick even when lots of people are checking the weather.",
    "es": "Mapa de lluvia más rápido y fiable: las imágenes ahora se cargan a través de nuestra propia caché, para que la capa de lluvia siga siendo rápida aunque mucha gente consulte el tiempo.",
    "pt": "Mapa de chuva mais rápido e confiável: as imagens agora carregam pelo nosso próprio cache, para que a camada de chuva continue rápida mesmo quando muita gente consulta o tempo.",
    "de": "Schnellere, zuverlässigere Regenkarte: Kartenbilder laden jetzt über unseren eigenen Zwischenspeicher, damit die Regenebene auch dann flott bleibt, wenn viele gleichzeitig nach dem Wetter schauen.",
    "fr": "Carte de pluie plus rapide et plus fiable : les images passent désormais par notre propre cache, pour que la couche de pluie reste rapide même quand beaucoup de monde consulte la météo.",
    "hi": "तेज़ और ज़्यादा भरोसेमंद बारिश मैप: मैप की तस्वीरें अब हमारे अपने कैश से लोड होती हैं, ताकि बहुत लोगों के मौसम देखने पर भी बारिश की परत तेज़ रहे।",
    "id": "Peta hujan lebih cepat dan andal: gambar peta kini dimuat melalui cache kami sendiri, sehingga lapisan hujan tetap cepat meski banyak orang mengecek cuaca.",
    "ja": "雨雲マップがより速く、より安定しました。地図画像を独自のキャッシュ経由で読み込むため、多くの人が天気を確認している時でも雨の表示が速いままです。",
    "ar": "خريطة مطر أسرع وأكثر موثوقية: تُحمَّل صور الخريطة الآن عبر ذاكرة التخزين المؤقت الخاصة بنا، لتبقى طبقة المطر سريعة حتى عندما يتفقد كثيرون الطقس.",
    "ta": "வேகமான, நம்பகமான மழை வரைபடம்: வரைபடப் படங்கள் இப்போது எங்கள் சொந்த கேஷ் வழியாக ஏற்றப்படுகின்றன, பலர் வானிலையைப் பார்க்கும்போதும் மழை அடுக்கு வேகமாக இருக்கும்.",
    "vi": "Bản đồ mưa nhanh và ổn định hơn: hình ảnh bản đồ giờ được tải qua bộ nhớ đệm riêng của chúng tôi, nên lớp mưa vẫn nhanh ngay cả khi nhiều người cùng xem thời tiết.",
}
def note(locale): return NOTES.get(locale.split("-")[0], NOTES["en"])
def show(r, what):
    print(what, r.status_code, "" if r.status_code < 300 else r.text[:400]); return r.status_code < 300

app = get_all("/v1/apps", {"filter[bundleId]": BUNDLE})[0]; aid = app["id"]
versions = get_all(f"/v1/apps/{aid}/appStoreVersions")
for v in versions: print("existing", v["attributes"]["versionString"], v["attributes"].get("appStoreState"))
ver = next((v for v in versions if v["attributes"]["versionString"] == VERSION), None)
# Repair a version created with a wrong name (e.g. "1.0.1 118") instead of making a second one.
if not ver:
    bad = next((v for v in versions if v["attributes"]["versionString"].startswith(VERSION + " ")
                and v["attributes"].get("appStoreState") == "PREPARE_FOR_SUBMISSION"), None)
    if bad:
        r = call("PATCH", f"/v1/appStoreVersions/{bad['id']}", data=json.dumps({"data": {"type": "appStoreVersions",
            "id": bad["id"], "attributes": {"versionString": VERSION}}}))
        show(r, f"rename '{bad['attributes']['versionString']}' to {VERSION}")
        if r.status_code < 300: ver = r.json()["data"]
if not ver:
    r = call("POST", "/v1/appStoreVersions", data=json.dumps({"data": {"type": "appStoreVersions",
        "attributes": {"platform": "IOS", "versionString": VERSION, "releaseType": "AFTER_APPROVAL"},
        "relationships": {"app": {"data": {"type": "apps", "id": aid}}}}}))
    if not show(r, f"create {VERSION}"): sys.exit(1)
    ver = r.json()["data"]

for loc in get_all(f"/v1/appStoreVersions/{ver['id']}/appStoreVersionLocalizations"):
    show(call("PATCH", f"/v1/appStoreVersionLocalizations/{loc['id']}", data=json.dumps({"data": {
        "type": "appStoreVersionLocalizations", "id": loc["id"], "attributes": {"whatsNew": note(loc["attributes"]["locale"])}}})),
        f"what's new {loc['attributes']['locale']}")

build = None
for _ in range(50):
    for b in get_all("/v1/builds", {"filter[app]": aid, "filter[preReleaseVersion.version]": VERSION, "sort": "-uploadedDate", "limit": 5}):
        if BUILD and b["attributes"]["version"] != BUILD: continue
        print("build", b["attributes"]["version"], b["attributes"]["processingState"])
        if b["attributes"]["processingState"] == "VALID": build = b
        break
    if build: break
    time.sleep(30)
if not build: sys.exit("build not processed yet")
if build["attributes"].get("usesNonExemptEncryption") is None:
    show(call("PATCH", f"/v1/builds/{build['id']}", data=json.dumps({"data": {"type": "builds", "id": build["id"],
        "attributes": {"usesNonExemptEncryption": False}}})), "export compliance")
show(call("PATCH", f"/v1/appStoreVersions/{ver['id']}/relationships/build",
          data=json.dumps({"data": {"type": "builds", "id": build["id"]}})), "attach build")

# Draft submission (not submitted)
subs = call("GET", "/v1/reviewSubmissions", params={"filter[app]": aid, "filter[state]": "READY_FOR_REVIEW", "filter[platform]": "IOS"}).json().get("data") or []
sub = subs[0] if subs else None
if not sub:
    r = call("POST", "/v1/reviewSubmissions", data=json.dumps({"data": {"type": "reviewSubmissions",
        "attributes": {"platform": "IOS"}, "relationships": {"app": {"data": {"type": "apps", "id": aid}}}}}))
    if not show(r, "create draft submission"): sys.exit(1)
    sub = r.json()["data"]
show(call("POST", "/v1/reviewSubmissionItems", data=json.dumps({"data": {"type": "reviewSubmissionItems",
     "relationships": {"reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub["id"]}},
                       "appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver["id"]}}}}})), "add version to draft")
print("READY: press Submit for Review in App Store Connect")
