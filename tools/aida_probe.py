"""Einmalige Erkundung, Runde 2: Aufbau von detail.cruise.json finden."""
import re, pathlib
from curl_cffi import requests
out = pathlib.Path("probe"); out.mkdir(exist_ok=True)
s = requests.Session(impersonate="firefox"); s.headers.update({"Accept-Language": "de"})
B = "https://aida.de"; code = "PR07261223"
log = []
rd = s.get(f"{B}/finden/{code}/PREMIUM?pax[adults]=2&pax[juveniles]=0&pax[children]=0&pax[babies]=0", timeout=60)
for js in sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', rd.text)))[:40]:
    u = js if js.startswith("http") else B + js
    t = s.get(u, timeout=60).text
    for key in ("detail.cruise.json", "search.filter.json", "cabinCode", "cabinCategory"):
        for m in list(re.finditer(re.escape(key), t))[:4]:
            log.append(f"== {key} in {u.split('/')[-1][:50]}: " + t[max(0, m.start()-600):m.end()+500])
P = "/content/aida-search-and-booking/requests/"
pax = "pax[adults]=2/pax[juveniles]=0/pax[children]=0/pax[babies]=0"
for path in [f"detail.cruise.json/journeyIdentifier={code}/{pax}.json",
             f"detail.cruise.json/journeyIdentifier={code}/tariffType=PREMIUM/{pax}.json",
             f"detail.cruise.json/journeyIdentifier={code}.json",
             f"detail.cruise.json/{code}.json",
             f"search.filter.json/{pax}.json",
             f"search.singleCruise.json/journeyIdentifier={code}/{pax}.json"]:
    r = s.get(B + P + path, timeout=60)
    (out / (path.split("/")[0] + "_" + str(len(log)) + ".txt")).write_text(r.text[:400000], encoding="utf-8")
    log.append(f"TRY {path}: {r.status_code} len {len(r.text)} {r.text[:300]!r}")
(out / "log2.txt").write_text("\n\n".join(log), encoding="utf-8")
