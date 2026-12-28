#!/usr/bin/env python3
"""
Baut das Dashboard: eine einzelne HTML-Seite (site/index.html) mit allen
aktuellen Reisen und ihrem Preisverlauf. Wird nach jedem Sammellauf
aufgerufen und über GitHub Pages veröffentlicht.

Nutzung:
  python dashboard_bauen.py            # liest preise.db, schreibt site/index.html
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import date
from pathlib import Path

from mein_schiff_tracker import SCRIPT_DIR, open_db

TEMPLATE = SCRIPT_DIR / "dashboard_vorlage.html"
SETTINGS = SCRIPT_DIR / "einstellungen.json"
OUT_DIR = SCRIPT_DIR / "site"

# Einheitliche Regionen für beide Reedereien.
# Mein Schiff liefert Regionscodes, AIDA Routencodes (erste zwei Buchstaben).
REGIONS = {
    "Mein Schiff": {
        "MM": "Mittelmeer", "KN": "Kanaren & Madeira", "KA": "Karibik & Mittelamerika",
        "NL": "Norwegen & Nordeuropa", "WE": "Westeuropa & Atlantik", "OB": "Ostsee",
        "SA": "Afrika & Indischer Ozean", "AS": "Asien", "NA": "Nordamerika",
    },
    "AIDA": {
        "WM": "Mittelmeer", "EM": "Mittelmeer", "AD": "Mittelmeer", "AY": "Mittelmeer",
        "CF": "Mittelmeer", "CV": "Mittelmeer", "ML": "Mittelmeer",
        "CA": "Kanaren & Madeira", "LP": "Kanaren & Madeira", "SC": "Kanaren & Madeira",
        "CB": "Karibik & Mittelamerika", "MB": "Karibik & Mittelamerika",
        "NO": "Norwegen & Nordeuropa", "KE": "Norwegen & Nordeuropa",
        "BA": "Ostsee", "WA": "Ostsee",
        "PM": "Westeuropa & Atlantik", "HA": "Westeuropa & Atlantik", "BC": "Westeuropa & Atlantik",
        "LI": "Westeuropa & Atlantik", "FU": "Westeuropa & Atlantik",
        "IO": "Afrika & Indischer Ozean", "AF": "Afrika & Indischer Ozean",
        "CP": "Afrika & Indischer Ozean", "PL": "Afrika & Indischer Ozean",
        "AS": "Asien", "YO": "Asien", "SI": "Asien", "TY": "Asien",
        "US": "Nordamerika", "NY": "Nordamerika",
        "LR": "Transreisen", "BG": "Transreisen", "WC": "Transreisen", "MI": "Transreisen",
        "SA": "Südamerika",
    },
}
REGION_ORDER = [
    "Mittelmeer", "Kanaren & Madeira", "Norwegen & Nordeuropa", "Ostsee",
    "Westeuropa & Atlantik", "Karibik & Mittelamerika", "Nordamerika", "Südamerika",
    "Afrika & Indischer Ozean", "Asien", "Transreisen", "Sonstige",
]

TARIFF_NAMES = {"IND": "Tarif PREMIUM", "INDAI": "Tarif PREMIUM ALL IN", "CLA": "Tarif CLASSIC",
                "CLAAI": "Tarif CLASSIC ALL IN", "COMAI": "Tarif COMFORT ALL IN", "LIG": "Tarif LIGHT",
                "PAU": "Pauschaltarif", "SEL": "AIDAselection", "SPE": "AIDAspecials"}

AIDA_LINK = "https://aida.de/finden/{code}/PREMIUM?pax[adults]=2&pax[juveniles]=0&pax[children]=0&pax[babies]=0"


def region_of(brand: str, code: str | None) -> str:
    if not code:
        return "Sonstige"
    return REGIONS.get(brand, {}).get(code, "Sonstige")


def build_data(con, today: date) -> dict:
    days = [r[0] for r in con.execute("SELECT DISTINCT snapshot_date FROM prices ORDER BY 1")]
    day_idx = {d: i for i, d in enumerate(days)}

    trips = {}
    for (code, brand, headline, ship, d_from, d_to, nights, region, route, ports, url,
         first_seen) in con.execute(
            """SELECT trip_code, brand, headline, ship, date_from, date_to, nights, region,
                      route_name, ports, detail_url, first_seen
               FROM trips WHERE date_from >= ? ORDER BY date_from""", (today.isoformat(),)):
        title = headline or ""
        # "8 Nächte - Italiens Sonnenseiten - ab/bis Palma" -> Titel ohne Nächte-Präfix
        if " - " in title and title.split(" - ", 1)[0].endswith("Nächte"):
            title = title.split(" - ", 1)[1]
        reg = region_of(brand, region)
        if brand == "Mein Schiff" and "Transozean" in title:
            reg = "Transreisen"
        if not url and brand == "AIDA":
            url = AIDA_LINK.format(code=code)
        trips[code] = {
            "c": code, "b": brand, "h": title, "s": ship, "f": d_from, "t": d_to,
            "n": nights, "r": reg, "p": ports or "", "u": url, "_rc": region,
            "pp": [None] * len(days), "pf": [None] * len(days),
            "po": [None] * len(days), "pb": [None] * len(days),
            "kc": [None] * len(days),   # günstigste Kabine (Mein Schiff) bzw. Tarif (AIDA) je Tag
            "o": None, "k": None, "so": 0,
        }

    for code, day, pp, pf, offers, cabin, sold_out, po, pb, cname, tariff in con.execute(
            "SELECT trip_code, snapshot_date, price_pp, price_pp_with_flight, offers, "
            "cabin_type, sold_out, price_pp_outside, price_pp_balcony, cabin_name, tariff "
            "FROM prices ORDER BY snapshot_date"):
        t = trips.get(code)
        if t is None:
            continue
        i = day_idx[day]
        if t["b"] == "Mein Schiff" and pp is not None and pp == pf:
            pp = None   # Mein Schiff: Ab-Preis = Flugpreis heißt "nur mit Flug buchbar"
        t["pp"][i] = pp
        t["pf"][i] = pf
        # Kabinenpreis unter dem Ab-Preis ist nicht vergleichbar (Mein Schiff liefert dann
        # z. B. den Ab-Preis inkl. Flug und den Kabinenpreis ohne) -> nicht anzeigen
        base = pp if pp is not None else pf
        t["po"][i] = None if (po is not None and base is not None and po < base) else po
        t["pb"][i] = None if (pb is not None and base is not None and pb < base) else pb
        if pp is not None or pf is not None:
            key = cabin if t["b"] == "Mein Schiff" else (tariff or "")
            label = cname or TARIFF_NAMES.get(tariff or "", tariff or "")
            t["kc"][i] = (key or "", label or "")
        if pp is not None or pf is not None:  # Angaben vom neuesten Tag mit Preis
            t["o"], t["k"], t["so"] = offers, cabin, sold_out or 0

    # Letzter Sammeltag je Reederei (fällt eine Reederei einen Tag aus,
    # bleiben ihre Reisen mit dem letzten bekannten Stand sichtbar)
    def has_price(t, i):
        return t["pp"][i] is not None or t["pf"][i] is not None
    brand_last = {}
    for t in trips.values():
        for i in range(len(days) - 1, -1, -1):
            if has_price(t, i):
                brand_last[t["b"]] = max(brand_last.get(t["b"], -1), i)
                break
    current = []
    for t in trips.values():
        last = brand_last.get(t["b"], -1)
        if last >= 0 and has_price(t, last):
            for key in ("pp", "pf", "po", "pb", "kc"):
                t[key] = t[key][:last + 1]
            if t["pp"][-1] is None:   # heute nur mit Flug buchbar -> durchgehend Flugpreise zeigen
                t["pp"] = [None] * len(t["pp"])
            current.append(t)

    # AIDA-Kabinenpreise werden reihum nur alle 3 Tage abgefragt:
    # letzten Wert bis zu 2 Sammeltage weiterführen (höchstens 3 Tage alt)
    for t in current:
        if t["b"] != "AIDA":
            continue
        for key in ("po", "pb"):
            arr, last_v, age = t[key], None, 99
            for i in range(len(arr)):
                if arr[i] is not None:
                    last_v, age = arr[i], 0
                else:
                    age += 1
                    base = t["pp"][i] if t["pp"][i] is not None else t["pf"][i]
                    if last_v is not None and age <= 2 and base is not None and last_v >= base:
                        arr[i] = last_v

    # Preis-Arrays am Anfang kürzen: nur ab erstem Auftauchen speichern
    for t in current:
        first = next(i for i in range(len(days))
                     if t["pp"][i] is not None or t["pf"][i] is not None)
        t["d0"] = first
        t["pp"] = t["pp"][first:]
        # Kabine/Tarif nur bei Wechsel speichern: [[Tagesindex, Schlüssel, Bezeichnung], ...]
        kc, prev = [], None
        for i, v in enumerate(t["kc"][first:]):
            if v is not None and v != prev:
                kc.append([i, v[0], v[1]])
                prev = v
        if len(kc) > 1:
            t["kc"] = kc
        else:
            del t["kc"]
        for key in ("pf", "po", "pb"):
            t[key] = t[key][first:]
            if all(v is None for v in t[key]):
                del t[key]
        if all(v is None for v in t["pp"]):
            del t["pp"]
        for k in ("o", "k"):
            if not t[k]:
                del t[k]
        if not t["so"]:
            del t["so"]

    present = {t["r"] for t in current}
    unknown = sorted({f"{t['b']}:{t.pop('_rc', '')}" for t in current if t["r"] == "Sonstige"})
    if unknown:
        msg = "Unbekannte Regionscodes (bitte in REGIONS ergänzen): " + ", ".join(unknown)
        print(f"::warning::{msg}" if os.environ.get("GITHUB_ACTIONS") else msg)
    for t in current:
        t.pop("_rc", None)
    settings = {}
    if SETTINGS.exists():
        settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    return {
        "gruss": settings.get("gruss"),
        "merkliste": settings.get("merkliste") or [],
        "wunsch": settings.get("wunsch"),
        "stand": days[-1] if days else today.isoformat(),
        "stand_je_reederei": {b: days[i] for b, i in brand_last.items()},
        "days": days,
        "regions": [r for r in REGION_ORDER if r in present],
        "trips": current,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Dashboard bauen")
    ap.add_argument("--db", default=str(SCRIPT_DIR / "preise.db"))
    ap.add_argument("--out", default=str(OUT_DIR))
    args = ap.parse_args(argv)

    con = open_db(Path(args.db))
    data = build_data(con, date.today())
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/")  # sicher innerhalb von <script>
    html = TEMPLATE.read_text(encoding="utf-8").replace("__DATEN__", payload)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    # App-Symbole und Manifest (für "Zum Startbildschirm hinzufügen")
    for f in (SCRIPT_DIR / "app").glob("*"):
        if f.is_file():
            shutil.copy2(f, out / f.name)
    print(f"Dashboard: {len(data['trips'])} Reisen, {len(data['days'])} Tage "
          f"-> {out / 'index.html'} ({len(html) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
