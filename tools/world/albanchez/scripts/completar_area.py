"""Completa area.json a partir de sus campos de diseño: recalcula UTM, lat/lon y cota MDT05 del centro,
de las cajas, de los hitos y de las salidas.

Campos que se editan a mano en area.json:
  centro.latlon                      [lat, lon] (ETRS89)
  zona_jugable.lado_m                [ancho E-O, alto N-S] centrado en el centro
  cajas_datos.<nombre>.bbox_utm_25830  (se recalcula su lat/lon)
  hitos[].local_m, salidas[].local_m [x, y] en metros (x = E - E0, y = N - N0)

Uso: python3 -I completar_area.py AREA_JSON --mdt DERIVED/mdt05_1205m.asc [--partes DERIVED/catastro_partes.geojson]
Reescribe AREA_JSON en su sitio (solo campos calculados).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402
from mdt import Grid  # noqa: E402


def ll_box(b):
    s, w, n, e = geo.bbox_ll(b)
    return [round(s, 7), round(w, 7), round(n, 7), round(e, 7)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area")
    ap.add_argument("--mdt", required=True)
    ap.add_argument("--partes")
    a = ap.parse_args()
    with open(a.area, encoding="utf-8") as f:
        area = json.load(f)
    g = Grid(a.mdt)
    idx = None
    if a.partes:
        from zona_jugable import Index
        with open(a.partes, encoding="utf-8") as f:
            idx = Index(json.load(f)["features"])

    lat, lon = area["centro"]["latlon"]
    cx, cy = geo.ll2utm(lat, lon)
    area["centro"]["utm_25830"] = [round(cx, 2), round(cy, 2)]
    area["centro"]["cota_m"] = round(g.sample(cx, cy), 2)

    w, h = area["zona_jugable"]["lado_m"]
    bj = [round(cx - w / 2, 2), round(cy - h / 2, 2), round(cx + w / 2, 2), round(cy + h / 2, 2)]
    area["zona_jugable"]["bbox_utm_25830"] = bj
    area["zona_jugable"]["bbox_latlon_swne"] = ll_box(bj)
    zs = [g.at(r, c) for r in range(g.nrows) for c in range(g.ncols)
          if bj[0] <= g.center(r, c)[0] <= bj[2] and bj[1] <= g.center(r, c)[1] <= bj[3]]
    area["zona_jugable"]["cota_min_max_m"] = [round(min(zs), 1), round(max(zs), 1)]

    for k, caja in area.get("cajas_datos", {}).items():
        caja["bbox_latlon_swne"] = ll_box(caja["bbox_utm_25830"])

    for lista in ("hitos", "salidas"):
        for p in area.get(lista, []):
            x, y = cx + p["local_m"][0], cy + p["local_m"][1]
            la, lo = geo.utm2ll(x, y)
            p["utm_25830"] = [round(x, 2), round(y, 2)]
            p["latlon"] = [round(la, 7), round(lo, 7)]
            p["cota_m"] = round(g.sample(x, y), 1)
            if idx is not None and lista == "salidas":
                p["dentro_de_edificio"] = idx.inside(x, y) is not None

    with open(a.area, "w", encoding="utf-8") as f:
        json.dump(area, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{a.area}: centro {area['centro']['utm_25830']} cota {area['centro']['cota_m']} m; "
          f"zona {bj} cotas {area['zona_jugable']['cota_min_max_m']}")


if __name__ == "__main__":
    main()
