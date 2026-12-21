"""Einmalige Erkundung: welche Kabinenpreise liefert AIDA? Ergebnis in probe/."""
import json, re, pathlib
from curl_cffi import requests
out = pathlib.Path("probe"); out.mkdir(exist_ok=True)
s = requests.Session(impersonate="firefox")
s.headers.update({"Accept-Language": "de"})
B = "https://aida.de"
api = B + "/content/aida-search-and-booking/requests/search.cruise.json/size=3/p=1/sortCriteria=DepartureDate/sortDirection=Asc/pax[adults]=2/pax[juveniles]=0/pax[children]=0/pax[babies]=0.json"
log = []
r = s.get(api, timeout=60); (out / "search.json").write_text(r.text, encoding="utf-8")
data = r.json()
v = data["cruiseItems"][0]["cruiseItemVariant"][0]
code = v["journeyIdentifier"]
log += [f"search {r.status_code}, variant keys: {sorted(v)}", f"code {code}"]
for extra in ["cabinType=BALCONY", "cabinTypes=BALKON", "cabinCategory=B"]:
    u = api.replace("/p=1/", f"/p=1/{extra}/")
    rr = s.get(u, timeout=60)
    log.append(f"{extra}: {rr.status_code} {rr.text[:200]!r}")
detail = f"{B}/finden/{code}/PREMIUM?pax[adults]=2&pax[juveniles]=0&pax[children]=0&pax[babies]=0"
rd = s.get(detail, timeout=60); (out / "detail.html").write_text(rd.text, encoding="utf-8")
log.append(f"detail {rd.status_code} len {len(rd.text)}")
urls = sorted(set(re.findall(r'["\'](/[^"\'\s]*(?:requests|api|\.json)[^"\'\s]*)["\']', rd.text)))
log += ["URLs im HTML:"] + urls[:80]
n = 0
for m in re.finditer(r"(?i)balkon|meerblick|cabinCategor", rd.text):
    log.append("CTX: " + rd.text[max(0, m.start()-150):m.end()+150].replace("\n", " "))
    n += 1
    if n > 60: break
for js in sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', rd.text)))[:25]:
    u = js if js.startswith("http") else B + js
    try:
        t = s.get(u, timeout=60).text
    except Exception as e:
        log.append(f"JS {u} {e}"); continue
    for m in set(re.findall(r'["\'`](/content/aida-search-and-booking/[^"\'`]{3,160})', t)):
        log.append(f"JS-EP {m}")
    for m in set(re.findall(r'["\'`](/[a-z\-/]*(?:cabin|kabine|price|preis)[^"\'`]{0,120})', t, re.I)):
        log.append(f"JS-CAB {m}")
(out / "log.txt").write_text("\n".join(log), encoding="utf-8")
print("\n".join(log[:60]))
