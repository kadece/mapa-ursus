#!/usr/bin/env python3
"""Jednorazowy import mapy Google My Maps (KML) do data/obiekty.geojson.

Rozbiera opisy na pola (status, inwestor, tu_bylo, linki, zdjęcia), normalizuje
statusy do jednej skali i przypisuje obiekty do nowych, drobniejszych warstw.
Obiekty, których status albo warstwę trzeba było zgadnąć, trafiają do
dane-zrodlowe/do-sprawdzenia.csv.

Użycie: python3 scripts/import_kml.py dane-zrodlowe/mapa-google.kml
"""
import csv
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"k": "http://www.opengis.net/kml/2.2"}
ROOT = Path(__file__).resolve().parent.parent

# --- statusy -----------------------------------------------------------------
# Kolejność reguł ma znaczenie: pierwsza pasująca wygrywa.
REGULY_STATUSU = [
    (r"odrzucon|odmowa", "odrzucone"),
    (r"wstrzyman|zamrożon", "wstrzymane"),
    (r"^nieznany|^puste", "nieznany"),
    (r"^wniosek o wz", "wniosek_wz"),
    (r"^wydana wz", "wz"),
    (r"^wniosek o (pnb|zrid)|oczekiwanie na pnb", "wniosek_pnb"),
    (r"^(pnb|pozwolenie na budowę)", "pnb"),
    (r"^pozwolenie na rozbiórkę", "przygotowanie"),
    (r"^(w budowie|częściowo (ukończ|gotow)|w większości ukończ)", "w_budowie"),
    (r"^(w przygotowaniu|w projektowaniu|projektowane|przegłosowany w bo)", "przygotowanie"),
    (r"^(remont|budowa w planach)", "przygotowanie"),
    (r"^(istniej|gotow|ukończ|po remoncie|przejezdna|obecnie|nieczynn|zamknięt|częściowo istniej)", "istniejace"),
    (r"^(planowan|zapisan|przewidzian)", "planowane"),
]

# Dla obiektów bez pola "Status:" — wskazówki w całym opisie lub nazwie.
WSKAZOWKI = [
    (r"w budowie", "w_budowie"),
    (r"miejscow\w+ plan\w* zagospodarowania|\bmpzp\b|planie zagospodarowania|przewidzian|planowan", "planowane"),
    (r"przejezdna|obecnie|istniej", "istniejace"),
]


def status_z_tekstu(tekst):
    t = tekst.strip().lower()
    for wzor, klucz in REGULY_STATUSU:
        if re.search(wzor, t):
            return klucz
    return None


# --- warstwy -----------------------------------------------------------------
ETAP = {
    "istniejace": "jest", "w_budowie": "powstaje",
    "planowane": "bedzie", "przygotowanie": "bedzie", "wniosek_wz": "bedzie",
    "wz": "bedzie", "wniosek_pnb": "bedzie", "pnb": "bedzie",
    "wstrzymane": "zablokowane", "odrzucone": "zablokowane", "nieznany": "nieznany",
}


def warstwa_dla(folder, nazwa, etap, opis):
    n = nazwa.lower()
    tekst = (nazwa + " " + opis).lower()
    if folder == "BUDYNKI WIELORODZINNE":
        return {"jest": "osiedla-istniejace", "powstaje": "osiedla-budowane",
                "bedzie": "osiedla-planowane", "zablokowane": "osiedla-zablokowane"}.get(etap, "osiedla-istniejace"), False
    if folder == "BUDYNKI JEDNORODZINNE" or "zabudowa jednorodzinna" == n.strip():
        return "jednorodzinne", False
    if folder == "DROGI ROWEROWE":
        return "rowery", False
    if folder == "INFRASTRUKTURA - DROGI, KOLEJ, TRANSPORT":
        if re.search(r"pkp|metro|stp |stacja|^linia ", n):
            return "kolej-metro", False
        if re.search(r"parking|pętla", n):
            return "parkingi", False
        return "drogi", False
    if folder == "PLACE, SKWERY, PARKI":
        if re.search(r"park|ziele|teren zielon|teren zieleni", n):
            return "parki", False
        return "skwery-place", False
    if folder == "ZDROWIE":
        return "zdrowie", False
    if folder == "EDUKACJA, SPORT, KULTURA":
        if re.search(r"pływalnia|boisk|osir|skatepark|basen|stadion|hala sport", n):
            return "sport", False
        if re.search(r"kultur|acherówka|biblioteka|portiernia|arsus", n):
            return "kultura", False
        return "edukacja", False
    # Foldery mieszane: USŁUGI I HANDEL, INNE ISTNIEJĄCE, POZOSTAŁE
    if re.search(r"klinika|przychodnia|zdrowot", n):
        return "zdrowie", True
    if re.search(r"basen|pływalnia", n):
        return "sport", True
    if re.search(r"szkoła|montessori|przedszkole|żłobek", n):
        return "edukacja", True
    if re.search(r"kości|sanktuarium|cmentarz", n):
        return "religia", True
    if re.search(r"urząd|osp |caritas", n + " "):
        return "urzedy", True
    if re.search(r"teren zielony", n):
        return "parki", True
    if re.search(r"parking", n):
        return "parkingi", True
    if re.search(r"mcdonald|stacja paliw|myjnia|factory ursus|outlet", n):
        return "handel-uslugi", True
    if re.search(r"zabytk|dawn|kamienica|dwór|studnia|gospodarstwo|okrąglak|modelar|lipsk", tekst):
        return "historia", True
    if re.search(r"business park|zakład|fabryka|firma|biur|arburg|ciepłownia|elektrociepłownia|"
                 r"energetyczn|przepompownia|baza |stacja paliw|myjnia|garaż|remat", n + " "):
        return "biura-przemysl", True
    if folder == "USŁUGI I HANDEL" or re.search(r"usług|handel|sklep|salon|mcdonald|bistro|plażówka", n):
        return "handel-uslugi", folder != "USŁUGI I HANDEL"
    return "pozostale", True


# --- parsowanie opisu ---------------------------------------------------------
POLA = {
    "status": "status", "stan": "status",
    "deweloper": "inwestor", "inwestor": "inwestor",
    "tu stało": "tu_bylo", "tu był": "tu_bylo", "tu była": "tu_bylo",
    "tu stała": "tu_bylo", "tu stoi": "tu_bylo",
    "więcej": "link", "www": "link", "źródło": "link",
    "terminy": "terminy",
}
URL_RE = re.compile(r"https?://[^\s<>\"']+")


def rozbierz_opis(surowy):
    surowy = surowy or ""
    obrazy = re.findall(r'<img[^>]+src="([^"]+)"', surowy)
    bez_img = re.sub(r"<img[^>]*>", "", surowy)
    # linki w <a href>
    hrefy = re.findall(r'href="([^"]+)"', bez_img)
    linie = [html.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ").strip()
             for x in re.split(r"<br\s*/?>", bez_img)]
    pola, opis = {}, []
    for linia in linie:
        if not linia:
            if opis and opis[-1] != "":
                opis.append("")
            continue
        m = re.match(r"^([A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż ]{2,20}):\s*(.*)$", linia)
        klucz = POLA.get(m.group(1).strip().lower()) if m else None
        if klucz == "link":
            pola.setdefault("linki", []).extend(URL_RE.findall(m.group(2)) or [m.group(2)])
        elif klucz and klucz not in pola:
            pola[klucz] = m.group(2).strip().rstrip(".") if klucz == "status" else m.group(2).strip()
        else:
            opis.append(linia)
    while opis and opis[-1] == "":
        opis.pop()
    tekst = "\n".join(opis).strip()
    linki = pola.get("linki", []) + hrefy + URL_RE.findall(tekst)
    pola["linki"] = list(dict.fromkeys(l.rstrip(".,)") for l in linki))
    pola["opis"] = tekst
    pola["obrazy"] = obrazy
    return pola


def wspolrzedne(tekst):
    pkt = []
    for para in tekst.split():
        x, y = para.split(",")[:2]
        pkt.append([round(float(x), 6), round(float(y), 6)])
    return pkt


def geometria(pm):
    poly = pm.find(".//k:Polygon", NS)
    if poly is not None:
        pierscienie = [wspolrzedne(poly.findtext("k:outerBoundaryIs/k:LinearRing/k:coordinates", namespaces=NS))]
        for inner in poly.findall("k:innerBoundaryIs/k:LinearRing/k:coordinates", NS):
            pierscienie.append(wspolrzedne(inner.text))
        return {"type": "Polygon", "coordinates": pierscienie}
    line = pm.find(".//k:LineString", NS)
    if line is not None:
        return {"type": "LineString", "coordinates": wspolrzedne(line.findtext("k:coordinates", namespaces=NS))}
    pt = pm.find(".//k:Point", NS)
    if pt is not None:
        return {"type": "Point", "coordinates": wspolrzedne(pt.findtext("k:coordinates", namespaces=NS))[0]}
    return None


def main(sciezka_kml):
    doc = ET.parse(sciezka_kml).getroot().find("k:Document", NS)
    cechy, do_sprawdzenia = [], []
    nr = 0
    for folder in doc.findall("k:Folder", NS):
        fnazwa = folder.findtext("k:name", namespaces=NS).strip()
        for pm in folder.findall("k:Placemark", NS):
            nr += 1
            oid = f"UR-{nr:04d}"
            nazwa = re.sub(r"\s+", " ", pm.findtext("k:name", default="", namespaces=NS)).strip()
            pola = rozbierz_opis(pm.findtext("k:description", default="", namespaces=NS))
            media = []
            for d in pm.findall(".//k:Data", NS):
                if d.get("name") == "gx_media_links":
                    media += (d.findtext("k:value", default="", namespaces=NS) or "").split()
            zdjecia = list(dict.fromkeys(media + pola["obrazy"]))

            status_opis = pola.get("status", "")
            status = status_z_tekstu(status_opis) if status_opis else None
            zgadniety = False
            if status is None:
                tekst = (nazwa + " " + pola["opis"]).lower()
                for wzor, klucz in WSKAZOWKI:
                    if re.search(wzor, tekst):
                        status = klucz
                        break
                if status is None:
                    status = "istniejace"
                zgadniety = True
            etap = ETAP[status]
            warstwa, warstwa_zgadnieta = warstwa_dla(fnazwa, nazwa, etap, pola["opis"])

            # nazwy techniczne z Google ("Wielokąt 12") — zostawiamy pustą nazwę
            nazwa_wysw = "" if re.match(r"^Wielokąt \d+$", nazwa) else nazwa

            props = {
                "id": oid,
                "nazwa": nazwa_wysw,
                "warstwa": warstwa,
                "status": status,
                "status_opis": status_opis,
                "inwestor": pola.get("inwestor", ""),
                "tu_bylo": pola.get("tu_bylo", ""),
                "terminy": pola.get("terminy", ""),
                "opis": pola["opis"],
                "linki": pola["linki"],
                "zdjecia": zdjecia,
                "dzialki": [],
                "zrodlo": "google-my-maps",
                "warstwa_google": fnazwa,
            }
            props = {k: v for k, v in props.items() if v not in ("", [], None) or k in ("dzialki", "nazwa")}
            geom = geometria(pm)
            if geom is None:
                continue
            cechy.append({"type": "Feature", "id": oid, "properties": props, "geometry": geom})
            if zgadniety or warstwa_zgadnieta or not nazwa_wysw:
                do_sprawdzenia.append({
                    "id": oid, "nazwa": nazwa, "warstwa_google": fnazwa, "nowa_warstwa": warstwa,
                    "status": status, "status_zgadniety": "tak" if zgadniety else "",
                    "warstwa_zgadnieta": "tak" if warstwa_zgadnieta else "",
                    "bez_nazwy": "tak" if not nazwa_wysw else "",
                })

    wynik = {"type": "FeatureCollection", "features": cechy}
    (ROOT / "data" / "obiekty.geojson").write_text(
        json.dumps(wynik, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with open(ROOT / "dane-zrodlowe" / "do-sprawdzenia.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(do_sprawdzenia[0].keys()))
        w.writeheader()
        w.writerows(do_sprawdzenia)
    print(f"{len(cechy)} obiektów, {len(do_sprawdzenia)} do sprawdzenia")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dane-zrodlowe" / "mapa-google.kml")
