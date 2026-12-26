"""Buduje rejestr zmian mapy (data/zmiany.json) z historii git pliku data/obiekty.geojson.

Obejmuje ostatnie DNI dni. Dla każdego commitu zapisuje, które obiekty dodano,
usunięto lub zmieniono (i które pola). Commity zmieniające wyłącznie datę
aktualizacji są pomijane.

Uruchomienie: python3 scripts/rejestr_zmian.py   (wymaga pełnej historii git)
"""
import json, subprocess, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLIK = "data/obiekty.geojson"
DNI = 60
MAX_POZYCJI = 60          # większe commity (np. import) pokazujemy tylko jako liczby
POLA = {"geometry": "obrys", "nazwa": "nazwa", "status": "status", "status_opis": "status",
        "warstwa": "warstwa", "opis": "opis", "inwestor": "inwestor", "zdjecia": "zdjęcia",
        "dzialki": "działki", "terminy": "terminy", "linki": "linki", "tu_bylo": "„tu było”"}


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def wczytaj(rev):
    try:
        d = json.loads(git("show", f"{rev}:{PLIK}"))
    except subprocess.CalledProcessError:
        return {}
    return {f["id"]: f for f in d.get("features", [])}


def porownaj(a, b):
    pola = []
    if a.get("geometry") != b.get("geometry"):
        pola.append("obrys")
    pa, pb = a.get("properties", {}), b.get("properties", {})
    for k, nazwa in POLA.items():
        if k != "geometry" and pa.get(k) != pb.get(k) and nazwa not in pola:
            pola.append(nazwa)
    return pola


od = (datetime.date.today() - datetime.timedelta(days=DNI)).isoformat()
commity = git("log", "--reverse", f"--since={od}", "--format=%H|%aI|%s", "--", PLIK).splitlines()
wpisy = []
for linia in commity:
    sha, data, tytul = linia.split("|", 2)
    przed, po = wczytaj(f"{sha}^"), wczytaj(sha)
    zmiany = []
    for i in po.keys() - przed.keys():
        zmiany.append({"id": i, "nazwa": po[i]["properties"].get("nazwa", ""), "typ": "dodano"})
    for i in przed.keys() - po.keys():
        zmiany.append({"id": i, "nazwa": przed[i]["properties"].get("nazwa", ""), "typ": "usunięto"})
    for i in po.keys() & przed.keys():
        pola = porownaj(przed[i], po[i])
        if pola:
            zmiany.append({"id": i, "nazwa": po[i]["properties"].get("nazwa", ""), "typ": "zmieniono", "pola": pola})
    if not zmiany:
        continue
    zmiany.sort(key=lambda z: ({"dodano": 0, "zmieniono": 1, "usunięto": 2}[z["typ"]], z["id"]))
    wpis = {"data": data[:10], "czas": data, "opis": tytul,
            "liczby": {t: sum(z["typ"] == t for z in zmiany) for t in ("dodano", "zmieniono", "usunięto")}}
    if len(zmiany) <= MAX_POZYCJI:
        wpis["zmiany"] = zmiany
    wpisy.append(wpis)

wpisy.reverse()
(ROOT / "data/zmiany.json").write_text(
    json.dumps({"od": od, "wygenerowano": datetime.datetime.now().isoformat(timespec="minutes"), "wpisy": wpisy},
               ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(wpisy), "wpisów od", od)
