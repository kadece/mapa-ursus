"""Zbiera z ULDK działki leżące pod wskazanymi obiektami mapy.

Lista identyfikatorów: dane-zrodlowe/dzialki-pod/lista.txt (po jednym UR-xxxx w linii).
Wynik: dane-zrodlowe/dzialki-pod/wynik.json
  {"P": {id_dzialki: WKT}, "C": {UR-xxxx: [id_dzialki, ...]}}
Obiekt jest próbkowany siatką punktów co ok. 20 m; punkty wewnątrz już znanych
działek są pomijane.
"""
import json, re, time, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from shapely.geometry import shape, Point
from shapely import wkt as W

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "dane-zrodlowe/dzialki-pod"
ids = [l.strip() for l in (DIR / "lista.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
obiekty = {f["id"]: shape(f["geometry"]) for f in json.loads((ROOT / "data/obiekty.geojson").read_text())["features"]}

def uldk(x, y):
    url = f"https://uldk.gugik.gov.pl/?request=GetParcelByXY&xy={x},{y},4326&result=geom_wkt,id&srid=4326"
    for t in range(4):
        try:
            r = urllib.request.urlopen(url, timeout=30).read().decode().strip().split("\n")
            if r[0].strip() == "0":
                w, i = r[1].split("|")
                return i, re.sub(r"(\d+\.\d{7})\d+", r"\1", w.replace("SRID=4326;", ""))
            return None
        except Exception:
            time.sleep(1 + t)
    return None

P, Pg, C = {}, {}, {}
dx, dy = 0.00029, 0.00018
for oid in ids:
    g = obiekty[oid]
    C[oid] = set()
    x0, y0, x1, y1 = g.bounds
    pts = [g.representative_point()]
    x = x0 + dx / 3
    while x < x1:
        y = y0 + dy / 3
        while y < y1:
            p = Point(x, y)
            if g.contains(p):
                pts.append(p)
            y += dy
        x += dx
    todo = []
    for p in pts:
        hit = next((i for i, pg in Pg.items() if pg.contains(p)), None)
        if hit:
            C[oid].add(hit)
        else:
            todo.append(p)
    # najpierw próbujemy partiami, żeby wykorzystać już znalezione działki
    while todo:
        batch, todo = todo[:12], todo[12:]
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda p: uldk(p.x, p.y), batch))
        for r in res:
            if r:
                i, w = r
                C[oid].add(i)
                if i not in P:
                    P[i] = w
                    Pg[i] = W.loads(w)
        todo = [p for p in todo if not any(pg.contains(p) for pg in Pg.values()) or C[oid].add(next(i for i, pg in Pg.items() if pg.contains(p)))]
    print(oid, len(C[oid]), "działek", flush=True)

(DIR / "wynik.json").write_text(json.dumps({"P": P, "C": {k: sorted(v) for k, v in C.items()}}, ensure_ascii=False))
