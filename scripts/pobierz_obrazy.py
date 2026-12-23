"""Pobiera obrazy z listy dane-zrodlowe/zdjecia-do-pobrania.txt.

Każda linia: <nazwa pliku UR-xxxx-...jpg> <adres URL>
Plik zapisywany jest jako JPEG (do 1600 px) w zdjecia/ i jako miniatura
(480 px) w zdjecia/male/, a ścieżka dopisywana do zdjec obiektu UR-xxxx.
Pliki, które już są, są pomijane.
"""
import io, json, re, sys, urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LISTA = ROOT / "dane-zrodlowe/zdjecia-do-pobrania.txt"
GEO = ROOT / "data/obiekty.geojson"

def zapisz(img, cel, bok):
    im = img.convert("RGB")
    im.thumbnail((bok, bok))
    cel.parent.mkdir(parents=True, exist_ok=True)
    im.save(cel, "JPEG", quality=85)

dane = json.loads(GEO.read_text(encoding="utf-8"))
obiekty = {f["id"]: f for f in dane["features"]}
nowe = {}
for linia in LISTA.read_text(encoding="utf-8").splitlines():
    linia = linia.strip()
    if not linia or linia.startswith("#"):
        continue
    nazwa, url = linia.split(None, 1)
    m = re.match(r"(UR-\d{4})-", nazwa)
    if not m or m.group(1) not in obiekty:
        print("pomijam (brak obiektu):", nazwa); continue
    sciezka = "zdjecia/" + nazwa
    if not (ROOT / sciezka).exists():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 mapa-ursus"})
            img = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=60).read()))
            zapisz(img, ROOT / sciezka, 1600)
            zapisz(img, ROOT / "zdjecia/male" / nazwa, 480)
            print("pobrano:", nazwa)
        except Exception as e:
            print("BŁĄD", nazwa, e, file=sys.stderr); continue
    nowe.setdefault(m.group(1), []).append(sciezka)

for oid, lista in nowe.items():
    p = obiekty[oid]["properties"]
    stare = p.get("zdjecia") or []
    p["zdjecia"] = lista + [z for z in stare if z not in lista]
GEO.write_text(json.dumps(dane, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
