"""Einmalige Erkundung, Runde 3: Skript der Buchungsstrecke sichern."""
import re, pathlib
from curl_cffi import requests
out = pathlib.Path("probe"); out.mkdir(exist_ok=True)
s = requests.Session(impersonate="firefox"); s.headers.update({"Accept-Language": "de"})
B = "https://aida.de"; code = "PR07261223"
rd = s.get(f"{B}/finden/{code}/PREMIUM?pax[adults]=2&pax[juveniles]=0&pax[children]=0&pax[babies]=0", timeout=60)
for js in sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', rd.text))):
    if "search-and-booking" in js:
        u = js if js.startswith("http") else B + js
        (out / "sab.js").write_text(s.get(u, timeout=60).text, encoding="utf-8")
m = re.search(r'cmp-subu-data-fetcher[^>]*>', rd.text)
(out / "fetcher_tag.txt").write_text(m.group(0) if m else "nicht gefunden", encoding="utf-8")
