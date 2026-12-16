#!/usr/bin/env python3
"""Dodaje i aktualizuje obiekty mapy na podstawie tabeli nowe-obiekty.csv.

Każdy wiersz z wypełnioną kolumną `dzialki` dostaje geometrię złożoną z granic
tych działek, pobranych z usługi ULDK (GUGiK). Wiersz bez `id` tworzy nowy
obiekt; wiersz z `id` aktualizuje istniejący (puste komórki nie nadpisują
danych). Po przetworzeniu skrypt wpisuje do tabeli nadane `id` i datę
w kolumnie `przetworzono`; takie wiersze są pomijane przy kolejnym uruchomieniu.

Działki można podawać jako „2-11-06 15” (obręb i numer) albo pełne ID
„146512_8.1106.15”, rozdzielone średnikami.

Użycie: python3 scripts/dodaj_z_tabeli.py [nowe-obiekty.csv] [--proba]
  --proba  nic nie zapisuje, tylko pokazuje, co by zrobił
"""
import csv
import datetime as dt
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely import wkt as shp_wkt
from shapely.geometry import mapping, shape
from shapely.ops import unary_union
from shapely import set_precision

ROOT = Path(__file__).resolve().parent.parent
GEOJSON = ROOT / "data" / "obiekty.geojson"
WARSTWY = ROOT / "data" / "warstwy.json"
TERYT_URSUS = "146512_8"
ULDK = "https://uldk.gugik.gov.pl/"
KOLUMNY = ["id", "nazwa", "warstwa", "status", "dzialki", "inwestor", "opis", "tu_bylo",
           "linki", "data", "podsumowanie", "przetworzono", "blad"]


def lista_dzialek(tekst):
    """„2-11-06 15, 16, 17; 2-11-07 3/1” → pełne identyfikatory ULDK.
    Sam numer bez obrębu dostaje obręb z poprzedniej pozycji."""
    wynik, obreb = [], None
    for t in [x.strip() for x in re.split(r"[;,\n]+", tekst) if x.strip()]:
        if re.match(r"^\d{6}_\d\.\d{4}\.\S+$", t):
            wynik.append(t)
            obreb = t.split(".")[1]
            continue
        m = re.match(r"^(\d)-(\d{2})-(\d{2})\s+(\S+)$", t)
        if m:
            obreb = m.group(2) + m.group(3)
            wynik.append(f"{TERYT_URSUS}.{obreb}.{m.group(4)}")
        elif obreb and re.match(r"^\d+(/\d+)?$", t):
            wynik.append(f"{TERYT_URSUS}.{obreb}.{t}")
        else:
            raise ValueError(f"nie rozumiem zapisu działki „{t}” (wpisz np. 2-11-06 15, 16)")
    return wynik


def pobierz_dzialke(pelne_id):
    q = urllib.parse.urlencode({"request": "GetParcelById", "id": pelne_id,
                                "result": "geom_wkt,id,parcel,region", "srid": "4326"})
    for proba in range(3):
        try:
            with urllib.request.urlopen(ULDK + "?" + q, timeout=30) as r:
                tekst = r.read().decode("utf-8").strip()
            break
        except Exception:
            if proba == 2:
                raise
            time.sleep(2 + 3 * proba)
    linie = tekst.splitlines()
    if not linie or linie[0].strip() != "0" or len(linie) < 2:
        raise ValueError(f"ULDK nie zna działki {pelne_id}")
    wkt_txt = linie[1].split("|")[0]
    geom = shp_wkt.loads(re.sub(r"^SRID=\d+;", "", wkt_txt))
    x, y = geom.representative_point().coords[0]
    if x > 40 and y < 40:                       # gdyby ULDK podał lat/lon
        from shapely.ops import transform
        geom = transform(lambda a, b, z=None: (b, a), geom)
    return geom


def nastepne_id(cechy):
    nr = max([int(f["properties"]["id"].split("-")[1]) for f in cechy if f["properties"]["id"].startswith("UR-")] + [0])
    return f"UR-{nr + 1:04d}"


def wczytaj_tabele(zrodlo):
    if re.match(r"^https?://", str(zrodlo)):
        with urllib.request.urlopen(str(zrodlo), timeout=30) as r:
            tekst = r.read().decode("utf-8-sig")
    else:
        tekst = Path(zrodlo).read_text(encoding="utf-8-sig")
    probka = tekst[:2000]
    sep = ";" if probka.count(";") > probka.count(",") else ","
    return list(csv.DictReader(io.StringIO(tekst), delimiter=sep)), sep


def main():
    argumenty = [a for a in sys.argv[1:] if not a.startswith("--")]
    proba = "--proba" in sys.argv
    zrodlo = argumenty[0] if argumenty else ROOT / "nowe-obiekty.csv"
    wiersze, sep = wczytaj_tabele(zrodlo)
    dane = json.loads(GEOJSON.read_text(encoding="utf-8"))
    cfg = json.loads(WARSTWY.read_text(encoding="utf-8"))
    znane_warstwy = {w["id"] for g in cfg["grupy"] for w in g["warstwy"]}
    znane_statusy = set(cfg["statusy"])
    po_id = {f["properties"]["id"]: f for f in dane["features"]}
    dzis = dt.date.today().isoformat()
    zmiany = 0

    for i, surowy in enumerate(wiersze):
        w = {k: (surowy.get(k) or "").strip() for k in KOLUMNY}
        wiersze[i] = w
        wiersz_oryg = w
        if w["przetworzono"] or not any(w[k] for k in ("nazwa", "dzialki", "status", "opis")):
            continue
        try:
            if w["warstwa"] and w["warstwa"] not in znane_warstwy:
                raise ValueError(f"nieznana warstwa „{w['warstwa']}”")
            if w["status"] and w["status"] not in znane_statusy:
                raise ValueError(f"nieznany status „{w['status']}”")
            geom = None
            ids = []
            if w["dzialki"]:
                ids = lista_dzialek(w["dzialki"])
                geomy = [pobierz_dzialke(i) for i in ids]
                geom = set_precision(unary_union(geomy).buffer(0), 1e-6)

            if w["id"]:
                f = po_id.get(w["id"])
                if not f:
                    raise ValueError(f"nie ma obiektu {w['id']}")
            else:
                if geom is None:
                    raise ValueError("nowy obiekt musi mieć działki")
                if not w["nazwa"] or not w["warstwa"]:
                    raise ValueError("nowy obiekt musi mieć nazwę i warstwę")
                nid = nastepne_id(dane["features"])
                f = {"type": "Feature", "id": nid,
                     "properties": {"id": nid, "nazwa": "", "warstwa": "", "status": w["status"] or "planowane",
                                    "dzialki": [], "zrodlo": "tabela"},
                     "geometry": None}
                dane["features"].append(f)
                po_id[nid] = f
            p = f["properties"]
            stary_status = p.get("status")
            for k in ("nazwa", "warstwa", "status", "inwestor", "opis", "tu_bylo"):
                if w[k]:
                    p[k] = w[k]
            if w["linki"]:
                p["linki"] = list(dict.fromkeys(p.get("linki", []) + re.split(r"[\s;]+", w["linki"])))
            if geom is not None:
                f["geometry"] = mapping(geom)
                p["dzialki"] = ids
            if w["podsumowanie"] or w["data"] or (w["status"] and w["status"] != stary_status and w["id"]):
                wpis = {"data": w["data"] or dzis,
                        "tekst": cfg["statusy"].get(p.get("status"), {}).get("nazwa", p.get("status", ""))}
                if w["podsumowanie"]:
                    wpis["link"] = w["podsumowanie"]
                p.setdefault("historia", []).append(wpis)
            p["aktualizacja"] = dzis
            wiersz_oryg["id"] = p["id"]
            wiersz_oryg["przetworzono"] = dzis
            wiersz_oryg["blad"] = ""
            zmiany += 1
            print(f"OK  {p['id']}  {p.get('nazwa')}  działki: {len(ids)}")
        except Exception as e:  # noqa: BLE001 — błąd trafia do tabeli
            wiersz_oryg["blad"] = str(e)
            print(f"BŁĄD  {w.get('nazwa') or w.get('id')}: {e}")

    if proba:
        print(f"(próba) zmienionych obiektów: {zmiany}")
        return
    if zmiany:
        GEOJSON.write_text(json.dumps(dane, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if not re.match(r"^https?://", str(zrodlo)):
        # zapis tabeli z nadanymi ID i ewentualnymi błędami
        wyj = io.StringIO()
        wr = csv.DictWriter(wyj, fieldnames=KOLUMNY, delimiter=sep, extrasaction="ignore", lineterminator="\n")
        wr.writeheader()
        for w in wiersze:
            wr.writerow({k: (w.get(k) or "") for k in KOLUMNY})
        Path(zrodlo).write_text(wyj.getvalue(), encoding="utf-8")
    print(f"Zmienionych obiektów: {zmiany}")


if __name__ == "__main__":
    main()
