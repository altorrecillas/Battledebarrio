"""Análisis de la zona jugable: calles (anchura fachada a fachada, pendiente, plantas típicas),
hitos (huella y plantas según Catastro, cota) y salidas de equipo (cota, distancias).

Uso: python3 -I zona_jugable.py --area tools/world/albanchez/area.json \
        --osm RAW/osm/overpass_800m/overpass.json --partes DERIVED/catastro_partes.geojson \
        --edificios DERIVED/catastro_edificios.geojson --direcciones DERIVED/catastro_direcciones.geojson \
        --mdt DERIVED/mdt05_1205m.asc [--json salida.json] [--md salida.md]

Método de las calles: se muestrea cada eje de OSM cada 4 m dentro de la caja jugable; desde cada muestra
se lanzan dos rayos perpendiculares (hasta 30 m) contra las partes de edificio del Catastro. La anchura es
la suma de las dos distancias cuando ambos rayos chocan; si uno no choca, el tramo está abierto a un lado
(plaza, carretera, huerta). Las plantas típicas salen de las partes que tocan los rayos (cada parte cuenta
una vez). La pendiente sale del MDT05 por ventanas de 10 m a lo largo del eje. El nombre del Catastro es
el de la dirección catastral más cercana a las muestras (voto por mayoría).
Si una muestra cae dentro de un edificio (el eje de OSM va desplazado), se mueve por la perpendicular al hueco
libre más cercano (hasta 6 m) y se anota ese desplazamiento.
Limitaciones: el MDT05 suaviza escalones y rampas cortas; en plazas y bordes abiertos no hay anchura.
"""
import argparse
import json
import math
import os
import statistics
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402
from mdt import Grid  # noqa: E402

CELL = 10.0
RAY = 30.0
PASO = 4.0
VENTANA = 10.0
RECENTRADO = 6  # m máximos de búsqueda del hueco de calle si el eje OSM cae dentro de un edificio


class Index:
    """Índice de rejilla de aristas y polígonos (partes de edificio)."""

    def __init__(self, feats):
        self.edges = defaultdict(list)
        self.polys = defaultdict(list)
        self.items = []
        for f in feats:
            for poly in f["geometry"]["coordinates"]:
                ring = poly[0]
                k = len(self.items)
                self.items.append((f["properties"], ring))
                xs = [p[0] for p in ring]
                ys = [p[1] for p in ring]
                for cx in range(int(min(xs) // CELL), int(max(xs) // CELL) + 1):
                    for cy in range(int(min(ys) // CELL), int(max(ys) // CELL) + 1):
                        self.polys[(cx, cy)].append(k)
                for i in range(len(ring) - 1):
                    (x0, y0), (x1, y1) = ring[i], ring[i + 1]
                    for cx in range(int(min(x0, x1) // CELL), int(max(x0, x1) // CELL) + 1):
                        for cy in range(int(min(y0, y1) // CELL), int(max(y0, y1) // CELL) + 1):
                            self.edges[(cx, cy)].append((x0, y0, x1, y1, k))

    def inside(self, x, y):
        for k in self.polys.get((int(x // CELL), int(y // CELL)), []):
            if point_in_ring(x, y, self.items[k][1]):
                return k
        return None

    def ray(self, x, y, ux, uy, maxd=RAY):
        best = (None, None)
        seen = set()
        n = int(maxd // CELL) + 1
        cx0, cy0 = int(x // CELL), int(y // CELL)
        for cx in range(cx0 - n, cx0 + n + 1):
            for cy in range(cy0 - n, cy0 + n + 1):
                for e in self.edges.get((cx, cy), []):
                    if e in seen:
                        continue
                    seen.add(e)
                    x0, y0, x1, y1, k = e
                    ex, ey = x1 - x0, y1 - y0
                    den = ux * ey - uy * ex
                    if abs(den) < 1e-12:
                        continue
                    wx, wy = x0 - x, y0 - y
                    t = (wx * ey - wy * ex) / den
                    s = (wx * uy - wy * ux) / den
                    if 0 <= s <= 1 and 0.05 < t <= maxd and (best[0] is None or t < best[0]):
                        best = (t, k)
        return best


def point_in_ring(x, y, ring):
    c = False
    for i in range(len(ring) - 1):
        (x0, y0), (x1, y1) = ring[i], ring[i + 1]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


def densify(pts, step):
    out = []
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(L // step))
        for j in range(n):
            t = j / n
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, (x1 - x0) / L if L else 0, (y1 - y0) / L if L else 0))
    if pts:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        L = math.hypot(x1 - x0, y1 - y0) or 1
        out.append((x1, y1, (x1 - x0) / L, (y1 - y0) / L))
    return out


def pct(v, p):
    v = sorted(v)
    if not v:
        return None
    k = (len(v) - 1) * p
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def r1(v):
    return None if v is None else round(v, 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--area", required=True)
    ap.add_argument("--osm", required=True, help="overpass.json (out body geom)")
    ap.add_argument("--partes", required=True)
    ap.add_argument("--edificios", required=True)
    ap.add_argument("--direcciones", required=True)
    ap.add_argument("--mdt", required=True)
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args()

    with open(a.area, encoding="utf-8") as f:
        area = json.load(f)
    bx = area["zona_jugable"]["bbox_utm_25830"]
    cx, cy = area["centro"]["utm_25830"]
    g = Grid(a.mdt)
    with open(a.partes, encoding="utf-8") as f:
        partes = json.load(f)["features"]
    with open(a.edificios, encoding="utf-8") as f:
        edificios = json.load(f)["features"]
    with open(a.direcciones, encoding="utf-8") as f:
        dirs = [(ft["geometry"]["coordinates"], ft["properties"].get("via"), ft["properties"].get("num"))
                for ft in json.load(f)["features"]]
    with open(a.osm, encoding="utf-8") as f:
        osm = json.load(f)["elements"]
    idx = Index(partes)
    eidx = Index(edificios)

    def inbox(x, y):
        return bx[0] <= x <= bx[2] and bx[1] <= y <= bx[3]

    calles = defaultdict(lambda: {"tipos": Counter(), "osm": [], "muestras": [], "partes": set(),
                                  "via_cat": Counter(), "perfiles": []})
    for e in osm:
        t = e.get("tags", {})
        if e["type"] != "way" or "highway" not in t or "geometry" not in e:
            continue
        if t["highway"] in ("track", "path", "footway", "service") and not t.get("name"):
            continue
        pts = [geo.ll2utm(p["lat"], p["lon"]) for p in e["geometry"]]
        S = densify(pts, PASO)
        S = [s for s in S if inbox(s[0], s[1])]
        if len(S) < 2:
            continue
        name = t.get("name") or f"(sin nombre, {t['highway']}, way/{e['id']})"
        c = calles[name]
        c["tipos"][t["highway"]] += 1
        c["osm"].append(f"way/{e['id']}")
        perfil = []
        for (x, y, ux, uy) in S:
            nx, ny = -uy, ux
            desp = 0.0
            if idx.inside(x, y) is not None:
                # El eje de OSM puede ir desplazado unos metros respecto al Catastro: se busca el hueco
                # libre más cercano en la perpendicular (hasta RECENTRADO m) y se mide desde ahí.
                libre = next((d for d in sorted((k * 0.5 for k in range(-2 * RECENTRADO, 2 * RECENTRADO + 1)),
                                                key=abs)
                              if idx.inside(x + nx * d, y + ny * d) is None), None)
                if libre is None:
                    c["muestras"].append({"dentro_edificio": True})
                    perfil.append((x, y, g.sample(x, y)))
                    continue
                x, y, desp = x + nx * libre, y + ny * libre, abs(libre)
            z = g.sample(x, y)
            perfil.append((x, y, z))
            dl, kl = idx.ray(x, y, nx, ny)
            dr, kr = idx.ray(x, y, -nx, -ny)
            for k in (kl, kr):
                if k is not None:
                    c["partes"].add(k)
            c["muestras"].append({"ancho": (dl + dr) if dl and dr else None,
                                  "abierto": (dl is None) + (dr is None), "desp": desp})
            best = None
            for (px, py), via, num in dirs:
                dd = math.hypot(px - x, py - y)
                if dd <= 20 and via and (best is None or dd < best[0]):
                    best = (dd, via)
            if best:
                c["via_cat"][best[1]] += 1
        c["perfiles"].append(perfil)

    res_calles = []
    todas_pend = []
    for name, c in calles.items():
        anchos = [m["ancho"] for m in c["muestras"] if m.get("ancho")]
        n_ok = sum(1 for m in c["muestras"] if not m.get("dentro_edificio"))
        abiertos = sum(1 for m in c["muestras"] if m.get("abierto"))
        desps = [m["desp"] for m in c["muestras"] if "desp" in m]
        pend = []
        L = 0.0
        zs = []
        for perfil in c["perfiles"]:
            d_acc = [0.0]
            for i in range(1, len(perfil)):
                d_acc.append(d_acc[-1] + math.hypot(perfil[i][0] - perfil[i - 1][0], perfil[i][1] - perfil[i - 1][1]))
            L += d_acc[-1]
            zs += [p[2] for p in perfil if p[2] is not None]
            j = 0
            for i in range(len(perfil)):
                while j < len(perfil) and d_acc[j] - d_acc[i] < VENTANA:
                    j += 1
                if j >= len(perfil):
                    break
                if perfil[i][2] is None or perfil[j][2] is None:
                    continue
                pend.append(abs(perfil[j][2] - perfil[i][2]) / (d_acc[j] - d_acc[i]) * 100)
        todas_pend += pend
        pl = [idx.items[k][0].get("plantas") for k in c["partes"]]
        pl = [p for p in pl if p is not None]
        mids = [(p[len(p) // 2][0], p[len(p) // 2][1]) for p in c["perfiles"]]
        mx = sum(m[0] for m in mids) / len(mids)
        my = sum(m[1] for m in mids) / len(mids)
        res_calles.append({
            "calle_osm": name,
            "calle_catastro": c["via_cat"].most_common(1)[0][0] if c["via_cat"] else None,
            "tipo_osm": dict(c["tipos"]),
            "ways_osm": c["osm"],
            "longitud_en_zona_m": round(L),
            "dist_centro_m": round(min(math.hypot(p[0] - cx, p[1] - cy) for pf in c["perfiles"] for p in pf)),
            "punto_medio_local_m": [round(mx - cx), round(my - cy)],
            "ancho_fachadas_m": {"p10": r1(pct(anchos, .1)), "mediana": r1(pct(anchos, .5)),
                                 "p90": r1(pct(anchos, .9)), "muestras": len(anchos)},
            "muestras_abiertas_a_un_lado_pct": round(100 * abiertos / n_ok) if n_ok else None,
            "desplazamiento_osm_catastro_m": {"mediana": r1(pct(desps, .5)), "max": r1(max(desps)) if desps else None},
            "pendiente_pct": {"media": r1(sum(pend) / len(pend)) if pend else None,
                              "p90": r1(pct(pend, .9)), "max": r1(max(pend)) if pend else None},
            "cota_m": [r1(min(zs)), r1(max(zs))] if zs else None,
            "desnivel_m": r1(max(zs) - min(zs)) if zs else None,
            "plantas_fachada": dict(sorted(Counter(pl).items())),
            "plantas_tipicas": Counter(pl).most_common(1)[0][0] if pl else None,
        })
    res_calles.sort(key=lambda r: -r["longitud_en_zona_m"])

    # Hitos: parte/edificio del Catastro que contiene el punto (o el más cercano a < 8 m).
    res_hitos = []
    for h in area.get("hitos", []):
        x, y = h["utm_25830"]
        k = eidx.inside(x, y)
        dist = 0.0
        if k is None:
            best = None
            for kk, (props, ring) in enumerate(eidx.items):
                for (px, py) in ring:
                    dd = math.hypot(px - x, py - y)
                    if best is None or dd < best[0]:
                        best = (dd, kk)
            if best and best[0] <= 8:
                dist, k = best
        info = {"nombre": h["nombre"], "utm_25830": h["utm_25830"], "cota_suelo_m": r1(g.sample(x, y))}
        if k is not None:
            props, ring = eidx.items[k]
            bid = props.get("id")
            ps = [p for p in partes if p["properties"].get("edificio") == bid]
            info.update({
                "ref_catastral": bid, "dist_al_edificio_m": r1(dist), "uso": props.get("uso"),
                "anio": props.get("anio"), "estado": props.get("estado"),
                "huella_m2": props.get("huella_m2"), "sup_construida_m2": props.get("sup_construida_m2"),
                "plantas_max": props.get("plantas_max"),
                "partes": [{"id": p["properties"]["id"], "plantas": p["properties"].get("plantas"),
                            "huella_m2": p["properties"].get("huella_m2")} for p in ps],
                "altura_estimada_m": None if props.get("plantas_max") is None
                else round(props["plantas_max"] * 3.2 + 0.8, 1),
            })
        else:
            info["nota"] = "sin edificio del Catastro (espacio libre o elemento menor)"
        res_hitos.append(info)

    res_sal = []
    for s in area.get("salidas", []):
        x, y = s["utm_25830"]
        res_sal.append({"id": s["id"], "equipo": s["equipo"], "cota_m": r1(g.sample(x, y)),
                        "local_m": [round(x - cx, 1), round(y - cy, 1)],
                        "dentro_de_edificio": idx.inside(x, y) is not None})

    zs = [g.at(r, c_) for r in range(g.nrows) for c_ in range(g.ncols) if inbox(*g.center(r, c_))]
    pl_zona = Counter(p["properties"].get("plantas") for p in partes
                      if inbox(*_centroid(p["geometry"]["coordinates"][0][0])))
    out = {
        "caja_jugable": bx,
        "cota_centro_m": r1(g.sample(cx, cy)),
        "cota_zona_m": [r1(min(zs)), r1(max(zs))],
        "partes_en_zona_por_plantas": dict(sorted(pl_zona.items(), key=lambda kv: (kv[0] is None, kv[0]))),
        "pendiente_calles_pct_global": {"mediana": r1(pct(todas_pend, .5)), "p90": r1(pct(todas_pend, .9)),
                                        "max": r1(max(todas_pend)) if todas_pend else None,
                                        "ventanas_10m": len(todas_pend)},
        "calles": res_calles, "hitos": res_hitos, "salidas": res_sal,
    }
    txt = json.dumps(out, ensure_ascii=False, indent=1)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write("| Calle (OSM) | Catastro | Long. en zona (m) | Ancho fachadas mediana (p10-p90) m | "
                    "Pendiente media / máx. % | Desnivel m | Plantas típicas (reparto) |\n|---|---|---|---|---|---|---|\n")
            for r in res_calles:
                an = r["ancho_fachadas_m"]
                f.write(f"| {r['calle_osm']} | {r['calle_catastro'] or '—'} | {r['longitud_en_zona_m']} | "
                        f"{an['mediana']} ({an['p10']}-{an['p90']}) | {r['pendiente_pct']['media']} / "
                        f"{r['pendiente_pct']['max']} | {r['desnivel_m']} | {r['plantas_tipicas']} "
                        f"({', '.join(f'{k}:{v}' for k, v in r['plantas_fachada'].items())}) |\n")
    print(txt)


def _centroid(ring):
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return sum(xs) / len(xs), sum(ys) / len(ys)


if __name__ == "__main__":
    main()
