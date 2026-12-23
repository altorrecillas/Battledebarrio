"""Ajusta puntos de diseño (salidas, hitos) al eje de calle de OSM más cercano que no caiga dentro de un
edificio del Catastro, y devuelve UTM, lat/lon, coordenadas locales y cota MDT05.

Uso: python3 -I ajustar_puntos.py --centro E N --osm RAW/osm/.../overpass.json \
        --partes DERIVED/catastro_partes.geojson --mdt DERIVED/mdt05_1205m.asc \
        [--sin-ajuste ID1,ID2] ID:x,y [ID:x,y ...]
x,y en metros locales (x = E - E0, y = N - N0). Con --sin-ajuste solo se comprueba el punto tal cual.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402
from mdt import Grid  # noqa: E402
from zona_jugable import Index, densify  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--centro", type=float, nargs=2, required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--partes", required=True)
    ap.add_argument("--mdt", required=True)
    ap.add_argument("--sin-ajuste", default="", help="IDs separados por comas")
    ap.add_argument("puntos", nargs="+")
    a = ap.parse_args()
    cx, cy = a.centro
    g = Grid(a.mdt)
    with open(a.partes, encoding="utf-8") as f:
        idx = Index(json.load(f)["features"])
    with open(a.osm, encoding="utf-8") as f:
        els = json.load(f)["elements"]
    samples = []
    for e in els:
        t = e.get("tags", {})
        if e["type"] != "way" or "highway" not in t or "geometry" not in e:
            continue
        if t["highway"] in ("track", "path"):
            continue
        pts = [geo.ll2utm(p["lat"], p["lon"]) for p in e["geometry"]]
        if min(math.hypot(x - cx, y - cy) for x, y in pts) > 400:
            continue
        for (x, y, _, _) in densify(pts, 1.0):
            if idx.inside(x, y) is None:
                samples.append((x, y, t.get("name") or f"({t['highway']} sin nombre)"))
    out = []
    for p in a.puntos:
        pid, xy = p.split(":")
        lx, ly = (float(v) for v in xy.split(","))
        x, y = cx + lx, cy + ly
        via = None
        if pid not in a.sin_ajuste.split(","):
            best = min(samples, key=lambda s: (s[0] - x) ** 2 + (s[1] - y) ** 2)
            x, y, via = best
        lat, lon = geo.utm2ll(x, y)
        out.append({"id": pid, "local_m": [round(x - cx, 1), round(y - cy, 1)],
                    "utm_25830": [round(x, 2), round(y, 2)], "latlon": [round(lat, 7), round(lon, 7)],
                    "cota_m": round(g.sample(x, y), 1), "calle_osm": via,
                    "dentro_de_edificio": idx.inside(x, y) is not None,
                    "desplazamiento_m": round(math.hypot(x - cx - lx, y - cy - ly), 1)})
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
