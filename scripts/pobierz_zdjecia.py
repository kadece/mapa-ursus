#!/usr/bin/env python3
"""Pobiera zdjęcia hostowane przez Google My Maps do katalogu zdjecia/
i podmienia adresy w data/obiekty.geojson na lokalne. Zdjęcia Google nie
wyświetlają się poza mapami Google, więc trzymamy kopie u siebie."""
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEOJSON = ROOT / "data" / "obiekty.geojson"
KATALOG = ROOT / "zdjecia"
ROZMIAR = 1600
NAGLOWKI = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
    "Referer": "https://www.google.com/maps/d/",
}
ROZSZ = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}


def pobierz(url):
    url = url.split("?")[0] + f"?fife=s{ROZMIAR}"
    req = urllib.request.Request(url, headers=NAGLOWKI)
    with urllib.request.urlopen(req, timeout=60) as r:
        typ = r.headers.get_content_type()
        return r.read(), ROZSZ.get(typ, ".jpg"), typ


def main():
    dane = json.loads(GEOJSON.read_text(encoding="utf-8"))
    KATALOG.mkdir(exist_ok=True)
    ok = bledy = 0
    for f in dane["features"]:
        p = f["properties"]
        nowe = []
        for i, url in enumerate(p.get("zdjecia", []), 1):
            if "usercontent.google.com" not in url and "googleusercontent.com" not in url:
                nowe.append(url)
                continue
            try:
                tresc, rozsz, typ = pobierz(url)
                if not typ.startswith("image/"):
                    raise ValueError(f"to nie obraz ({typ})")
                nazwa = f"{p['id']}-{i}{rozsz}"
                (KATALOG / nazwa).write_bytes(tresc)
                nowe.append(f"zdjecia/{nazwa}")
                ok += 1
            except Exception as e:  # noqa: BLE001
                print(f"BŁĄD {p['id']} {i}: {e}", file=sys.stderr)
                nowe.append(url)
                bledy += 1
            time.sleep(0.3)
        if nowe:
            p["zdjecia"] = nowe
    GEOJSON.write_text(json.dumps(dane, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"pobrane: {ok}, błędy: {bledy}")


if __name__ == "__main__":
    main()
