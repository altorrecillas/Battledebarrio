"""Resumen de una descarga Overpass (JSON con `out body geom`).

Uso: python3 -I osm_resumen.py RAW/osm/overpass_800m/overpass.json --lat 37.2877922 --lon -2.1807015
     [--json salida.json] [--geojson salida.geojson]

Lista calles con nombre (longitud y tipo), edificios, amenities, landuse, agua y fuentes, y los
puntos de interés (iglesia, lavadero, miradores...) con lat/lon, UTM 30N y distancia al centro.
--geojson escribe todos los rasgos con etiquetas en EPSG:25830 (para Blender).
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402

POI_KEYS = ("amenity", "tourism", "historic", "man_made", "leisure", "shop", "office", "craft",
            "natural", "waterway", "water", "emergency", "place", "building", "religion",
            "sport", "public_transport", "highway", "barrier", "landuse", "power")


def length_m(pts):
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


def poly_area(pts):
    a = 0.0
    for i in range(len(pts) - 1):
        a += pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1]
    return abs(a) / 2


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("overpass_json")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--json")
    ap.add_argument("--geojson")
    a = ap.parse_args()
    cx, cy = geo.ll2utm(a.lat, a.lon)
    with open(a.overpass_json, encoding="utf-8") as f:
        d = json.load(f)
    els = d.get("elements", [])

    def utm_pts(geom):
        return [geo.ll2utm(p["lat"], p["lon"]) for p in geom if p]

    streets = defaultdict(lambda: {"tipos": set(), "longitud_m": 0.0, "superficies": set(), "tramos": 0,
                                   "min_dist_m": 1e9})
    unnamed = Counter()
    counts = Counter()
    pois = []
    feats = []
    for e in els:
        t = e.get("tags", {})
        if e["type"] == "node":
            if not t:
                continue
            x, y = geo.ll2utm(e["lat"], e["lon"])
            geom = {"type": "Point", "coordinates": [round(x, 2), round(y, 2)]}
            c = (x, y)
            lat, lon = e["lat"], e["lon"]
        elif e["type"] == "way" and "geometry" in e:
            pts = utm_pts(e["geometry"])
            closed = len(pts) > 3 and e["nodes"][0] == e["nodes"][-1]
            if closed and not t.get("highway"):
                geom = {"type": "Polygon", "coordinates": [[[round(x, 2), round(y, 2)] for x, y in pts]]}
            else:
                geom = {"type": "LineString", "coordinates": [[round(x, 2), round(y, 2)] for x, y in pts]}
            c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            lat, lon = geo.utm2ll(*c)
            if t.get("highway"):
                L = length_m(pts)
                md = min(math.hypot(p[0] - cx, p[1] - cy) for p in pts)
                if t.get("name"):
                    s = streets[t["name"]]
                    s["tipos"].add(t["highway"])
                    s["longitud_m"] += L
                    s["tramos"] += 1
                    s["min_dist_m"] = min(s["min_dist_m"], md)
                    if t.get("surface"):
                        s["superficies"].add(t["surface"])
                else:
                    unnamed[t["highway"]] += 1
        elif e["type"] == "relation":
            if "members" in e and any("geometry" in m for m in e["members"]):
                outers = [utm_pts(m["geometry"]) for m in e["members"]
                          if m.get("role") == "outer" and "geometry" in m]
                if outers:
                    allp = [p for r in outers for p in r]
                    c = (sum(p[0] for p in allp) / len(allp), sum(p[1] for p in allp) / len(allp))
                    lat, lon = geo.utm2ll(*c)
                    geom = {"type": "MultiLineString",
                            "coordinates": [[[round(x, 2), round(y, 2)] for x, y in r] for r in outers]}
                else:
                    continue
            else:
                counts["relacion_" + t.get("type", "?")] += 1
                pois.append({"osm": f"relation/{e['id']}", "tags": t})
                continue
        else:
            continue
        for k in ("building", "amenity", "landuse", "natural", "waterway", "leisure", "man_made",
                  "historic", "tourism", "highway", "barrier", "shop"):
            if k in t:
                counts[f"{k}={t[k]}"] += 1
        feats.append({"type": "Feature", "properties": {"osm": f"{e['type']}/{e['id']}", **t}, "geometry": geom})
        interesting = (t.get("name") and not t.get("highway")) or any(
            k in t for k in ("amenity", "tourism", "historic", "man_made", "leisure", "natural", "waterway",
                             "shop", "office", "religion", "emergency"))
        if interesting and not (e["type"] == "way" and t.get("highway")):
            info = {"osm": f"{e['type']}/{e['id']}",
                    "tags": {k: v for k, v in t.items() if not k.startswith(("source", "note", "fixme"))},
                    "lat": round(lat, 7), "lon": round(lon, 7),
                    "utm": [round(c[0], 1), round(c[1], 1)],
                    "dist_centro_m": round(math.hypot(c[0] - cx, c[1] - cy), 1)}
            if geom["type"] == "Polygon":
                info["area_m2"] = round(poly_area(geom["coordinates"][0]), 1)
            pois.append(info)
    pois.sort(key=lambda p: p.get("dist_centro_m", 1e9))
    out = {
        "fecha_datos_osm": d.get("osm3s", {}).get("timestamp_osm_base"),
        "elementos": Counter(e["type"] for e in els),
        "calles_con_nombre": {k: {"tipos": sorted(v["tipos"]), "longitud_m": round(v["longitud_m"]),
                                  "tramos": v["tramos"], "superficie": sorted(v["superficies"]),
                                  "dist_min_al_centro_m": round(v["min_dist_m"], 1)}
                              for k, v in sorted(streets.items(), key=lambda kv: kv[1]["min_dist_m"])},
        "vias_sin_nombre_por_tipo": dict(unnamed),
        "conteo_etiquetas": dict(counts.most_common()),
        "puntos_de_interes": pois,
    }
    txt = json.dumps(out, ensure_ascii=False, indent=1, default=list)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
    if a.geojson:
        with open(a.geojson, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "name": "osm_albanchez",
                       "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25830"}},
                       "features": feats}, f, ensure_ascii=False, separators=(",", ":"))
    print(txt)


if __name__ == "__main__":
    main()
