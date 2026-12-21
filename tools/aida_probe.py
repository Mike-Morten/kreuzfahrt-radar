"""Einmalige Erkundung, Runde 4: Kabinenpreise einer Reise abrufen."""
import pathlib, json
from curl_cffi import requests
out = pathlib.Path("probe"); out.mkdir(exist_ok=True)
s = requests.Session(impersonate="firefox"); s.headers.update({"Accept-Language": "de"})
B = "https://aida.de/content/aida-search-and-booking/requests/detail.cruise.json"
log = []
for code in ["PR07261223", "BE03270429", "CO07270612"]:
    u = f"{B}/language=de/adults=2/juveniles=0/children=0/babies=0/JourneyIdentifier={code}.json"
    r = s.get(u, timeout=60)
    log.append(f"{code}: {r.status_code} len {len(r.text)}")
    (out / f"detail_{code}.json").write_text(r.text, encoding="utf-8")
(out / "log4.txt").write_text("\n".join(log), encoding="utf-8")
