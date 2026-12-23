"""Resumen del Catastro INSPIRE (BU, CP, AD) alrededor de un punto.

Lee los GML ya descomprimidos (no descarga nada) y saca solo geometría y atributos físicos:
plantas, año de construcción, uso, estado, superficies y nombres de calle. No hay datos de
titulares en estos conjuntos y el script tampoco los buscaría.

Uso (siempre con -I, porque lee datos descargados):
  python3 -I catastro_resumen.py --bu RAW/catastro/bu --cp RAW/catastro/cp --ad RAW/catastro/ad \
      --lat 37.2877922 --lon -2.1807015 --radio 300 \
      [--json salida.json] [--geojson-dir DIR --geojson-lado 1200]

--radio: radio (m) del resumen; un objeto cuenta si su centroide cae dentro.
--geojson-dir: si se da, escribe GeoJSON (EPSG:25830) recortados a un cuadrado de --geojson-lado m
               centrado en el punto: edificios, partes, otras construcciones, parcelas, manzanas y
               direcciones. Se recorta por centroide; las geometrías van completas.
"""
import argparse
import glob
import json
import math
import os
import statistics
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402

from lxml import etree  # noqa: E402

NS = {
    "gml": "http://www.opengis.net/gml/3.2",
    "xlink": "http://www.w3.org/1999/xlink",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}
GML = "{%s}" % NS["gml"]
XLINK = "{%s}" % NS["xlink"]


def local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def find_local(el, name):
    """Primer descendiente cuyo nombre local sea `name` (ignora espacios de nombres)."""
    for d in el.iter():
        if local(d.tag) == name:
            return d
    return None


def text_local(el, name):
    d = find_local(el, name)
    if d is None or d.text is None:
        return None
    t = d.text.strip()
    return t or None


def rings_of(el):
    """Lista de polígonos; cada uno = [exterior, interiores...] con anillos [(x, y), ...]."""
    polys = []
    for d in el.iter():
        ln = local(d.tag)
        if ln in ("PolygonPatch", "Polygon"):
            poly = []
            for r in d.iter():
                if local(r.tag) in ("exterior", "interior"):
                    pl = find_local(r, "posList")
                    if pl is None or not pl.text:
                        continue
                    v = [float(t) for t in pl.text.split()]
                    ring = list(zip(v[0::2], v[1::2]))
                    if local(r.tag) == "exterior":
                        poly.insert(0, ring)
                    else:
                        poly.append(ring)
            if poly:
                polys.append(poly)
    return polys


def ring_area_centroid(ring):
    a = cx = cy = 0.0
    n = len(ring)
    for i in range(n - 1 if ring[0] == ring[-1] else n):
        x0, y0 = ring[i]
        x1, y1 = ring[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    a *= 0.5
    if abs(a) < 1e-9:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        return 0.0, (sum(xs) / len(xs), sum(ys) / len(ys))
    return a, (cx / (6 * a), cy / (6 * a))


def area_centroid(polys):
    """Área (m2, exteriores menos huecos) y centroide ponderado de un multipolígono."""
    tot = sx = sy = 0.0
    for poly in polys:
        for k, ring in enumerate(poly):
            a, (cx, cy) = ring_area_centroid(ring)
            a = abs(a) * (1 if k == 0 else -1)
            tot += a
            sx += a * cx
            sy += a * cy
    if abs(tot) < 1e-9:
        pts = [p for poly in polys for ring in poly for p in ring]
        if not pts:
            return 0.0, None
        return 0.0, (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return tot, (sx / tot, sy / tot)


def is_nil(el, name):
    d = find_local(el, name)
    return d is None or d.get("{%s}nil" % NS["xsi"]) == "true"


def int_or_none(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def iter_features(path, names):
    """Itera (nombre_local, elemento) de los rasgos pedidos, liberando memoria al avanzar."""
    ctx = etree.iterparse(path, events=("end",), resolve_entities=False, no_network=True,
                          huge_tree=False, recover=False)
    for _, el in ctx:
        ln = local(el.tag)
        if ln in names:
            yield ln, el
            el.clear()
            while el.getprevious() is not None:
                del el.getparent()[0]


def one(pattern):
    m = sorted(glob.glob(pattern))
    if not m:
        raise SystemExit(f"No encuentro {pattern}")
    return m[0]


def year_of(el):
    b = text_local(el, "beginning")
    if b and len(b) >= 4 and b[:4].isdigit():
        return int(b[:4])
    return None


def parse_bu(bu_dir):
    blds, parts, others = [], [], []
    for _, el in iter_features(one(os.path.join(bu_dir, "*.building.gml")), {"Building"}):
        polys = rings_of(find_local(el, "geometry"))
        area, c = area_centroid(polys)
        oa = find_local(el, "OfficialArea")
        blds.append({
            "id": text_local(el, "localId"),
            "estado": text_local(el, "conditionOfConstruction"),
            "anio": year_of(el),
            "uso": text_local(el, "currentUse"),
            "unidades": int_or_none(text_local(el, "numberOfBuildingUnits")),
            "viviendas": int_or_none(text_local(el, "numberOfDwellings")),
            "plantas": None if is_nil(el, "numberOfFloorsAboveGround")
            else int_or_none(text_local(el, "numberOfFloorsAboveGround")),
            "sup_construida_m2": int_or_none(text_local(oa, "value")) if oa is not None else None,
            "huella_m2": round(area, 1),
            "c": c,
            "polys": polys,
        })
    for _, el in iter_features(one(os.path.join(bu_dir, "*.buildingpart.gml")), {"BuildingPart"}):
        polys = rings_of(find_local(el, "geometry"))
        area, c = area_centroid(polys)
        lid = text_local(el, "localId")
        parts.append({
            "id": lid,
            "edificio": lid.split("_")[0] if lid else None,
            "plantas": None if is_nil(el, "numberOfFloorsAboveGround")
            else int_or_none(text_local(el, "numberOfFloorsAboveGround")),
            "sotanos": None if is_nil(el, "numberOfFloorsBelowGround")
            else int_or_none(text_local(el, "numberOfFloorsBelowGround")),
            "huella_m2": round(area, 1),
            "c": c,
            "polys": polys,
        })
    oc = glob.glob(os.path.join(bu_dir, "*.otherconstruction.gml"))
    if oc:
        for _, el in iter_features(oc[0], {"OtherConstruction"}):
            polys = rings_of(find_local(el, "geometry"))
            area, c = area_centroid(polys)
            others.append({
                "id": text_local(el, "localId"),
                "tipo": text_local(el, "constructionNature"),
                "huella_m2": round(area, 1),
                "c": c,
                "polys": polys,
            })
    return blds, parts, others


def parse_cp(cp_dir):
    parcels, zones = [], []
    for _, el in iter_features(one(os.path.join(cp_dir, "*.cadastralparcel.gml")), {"CadastralParcel"}):
        polys = rings_of(find_local(el, "geometry"))
        area, c = area_centroid(polys)
        parcels.append({
            "ref": text_local(el, "nationalCadastralReference"),
            "sup_m2": int_or_none(text_local(el, "areaValue")),
            "huella_m2": round(area, 1),
            "c": c,
            "polys": polys,
        })
    zf = glob.glob(os.path.join(cp_dir, "*.cadastralzoning.gml"))
    if zf:
        for _, el in iter_features(zf[0], {"CadastralZoning"}):
            polys = rings_of(find_local(el, "geometry"))
            area, c = area_centroid(polys)
            nivel = text_local(el, "LocalisedCharacterString")
            zones.append({
                "ref": text_local(el, "nationalCadastalZoningReference"),
                "nivel": nivel.strip() if nivel else None,
                "huella_m2": round(area, 1),
                "c": c,
                "polys": polys,
            })
    return parcels, zones


def parse_ad(ad_dir):
    path = one(os.path.join(ad_dir, "A.ES.SDGC.AD.*[0-9].gml"))
    names = {}
    addrs = []
    for ln, el in iter_features(path, {"Address", "ThoroughfareName"}):
        if ln == "ThoroughfareName":
            gid = el.get(GML + "id")
            t = text_local(el, "text")
            if gid and t:
                names["#" + gid] = " ".join(t.split())
        else:
            pos = find_local(el, "pos")
            if pos is None or not pos.text:
                continue
            x, y = (float(v) for v in pos.text.split()[:2])
            num = None
            loc = find_local(el, "LocatorDesignator")
            if loc is not None:
                num = text_local(loc, "designator")
            comps = [c.get(XLINK + "href") for c in el if local(c.tag) == "component"]
            addrs.append({"c": (x, y), "num": num, "comps": comps})
    for a in addrs:
        a["via"] = next((names[c] for c in a.pop("comps") if c in names), None)
    return addrs


def dist(c, cx, cy):
    return math.hypot(c[0] - cx, c[1] - cy) if c else float("inf")


def hist(values):
    return dict(sorted(Counter(values).items(), key=lambda kv: (kv[0] is None, kv[0])))


def resumen(blds, parts, others, parcels, zones, addrs, cx, cy, r):
    B = [b for b in blds if dist(b["c"], cx, cy) <= r]
    P = [p for p in parts if dist(p["c"], cx, cy) <= r]
    O = [o for o in others if dist(o["c"], cx, cy) <= r]
    CP = [p for p in parcels if dist(p["c"], cx, cy) <= r]
    Z = [z for z in zones if dist(z["c"], cx, cy) <= r]
    A = [a for a in addrs if dist(a["c"], cx, cy) <= r]
    years = sorted(b["anio"] for b in B if b["anio"])
    dec = Counter((y // 10) * 10 for y in years)
    # Plantas por edificio = máximo de sus partes (más útil que el atributo del edificio, casi siempre vacío).
    max_by_b = defaultdict(int)
    for p in parts:
        if p["plantas"] is not None:
            max_by_b[p["edificio"]] = max(max_by_b[p["edificio"]], p["plantas"])
    hp = [p["huella_m2"] for p in P if p["plantas"]]
    vias = Counter(a["via"] for a in A if a["via"])
    out = {
        "centro_utm": [round(cx, 2), round(cy, 2)],
        "radio_m": r,
        "criterio": "centroide dentro del radio",
        "edificios": len(B),
        "partes_de_edificio": len(P),
        "otras_construcciones": len(O),
        "otras_construcciones_por_tipo": hist(o["tipo"] for o in O),
        "parcelas": len(CP),
        "manzanas": sum(1 for z in Z if z["nivel"] and z["nivel"].startswith("MANZANA")),
        "direcciones": len(A),
        "uso_edificios": hist(b["uso"] for b in B),
        "estado_edificios": hist(b["estado"] for b in B),
        "plantas_sobre_rasante_partes": hist(p["plantas"] for p in P),
        "plantas_bajo_rasante_partes": hist(p["sotanos"] for p in P),
        "plantas_max_por_edificio": hist(max_by_b.get(b["id"]) for b in B),
        "plantas_atributo_edificio": hist(b["plantas"] for b in B),
        "anio_construccion": {
            "con_dato": len(years),
            "sin_dato": len(B) - len(years),
            "min": years[0] if years else None,
            "max": years[-1] if years else None,
            "mediana": statistics.median(years) if years else None,
            "por_decada": {str(k): v for k, v in sorted(dec.items())},
        },
        "viviendas_total": sum(b["viviendas"] or 0 for b in B),
        "huella_edificios_m2": {
            "total": round(sum(b["huella_m2"] for b in B)),
            "mediana": round(statistics.median([b["huella_m2"] for b in B]), 1) if B else None,
        },
        "huella_partes_con_plantas_m2_mediana": round(statistics.median(hp), 1) if hp else None,
        "superficie_parcelas_m2_mediana": statistics.median([p["sup_m2"] for p in CP if p["sup_m2"]]) if CP else None,
        "calles_catastro_(n_direcciones)": dict(vias.most_common()),
    }
    near = sorted(B, key=lambda b: dist(b["c"], cx, cy))[:5]
    out["edificios_mas_cercanos"] = [{
        "ref": b["id"], "dist_m": round(dist(b["c"], cx, cy), 1), "uso": b["uso"], "anio": b["anio"],
        "plantas_max": max_by_b.get(b["id"]), "estado": b["estado"]} for b in near]
    na = sorted(A, key=lambda a: dist(a["c"], cx, cy))[:8]
    out["direcciones_mas_cercanas"] = [
        {"via": a["via"], "num": a["num"], "dist_m": round(dist(a["c"], cx, cy), 1)} for a in na]
    return out, max_by_b


def to_geojson(items, props, half, cx, cy, path):
    feats = []
    for it in items:
        c = it["c"]
        if not c or abs(c[0] - cx) > half or abs(c[1] - cy) > half:
            continue
        polys = it.get("polys")
        if polys:
            g = {"type": "MultiPolygon",
                 "coordinates": [[[[round(x, 3), round(y, 3)] for x, y in ring] for ring in poly] for poly in polys]}
        else:
            g = {"type": "Point", "coordinates": [round(c[0], 3), round(c[1], 3)]}
        feats.append({"type": "Feature", "properties": {k: it.get(k) for k in props}, "geometry": g})
    fc = {"type": "FeatureCollection", "name": os.path.basename(path).rsplit(".", 1)[0],
          "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25830"}},
          "features": feats}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fc, f, ensure_ascii=False, separators=(",", ":"))
    return len(feats)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bu", required=True)
    ap.add_argument("--cp", required=True)
    ap.add_argument("--ad", required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--radio", type=float, default=300)
    ap.add_argument("--radios-extra", type=float, nargs="*", default=[])
    ap.add_argument("--json")
    ap.add_argument("--geojson-dir")
    ap.add_argument("--geojson-lado", type=float, default=1200)
    a = ap.parse_args()

    cx, cy = geo.ll2utm(a.lat, a.lon)
    blds, parts, others = parse_bu(a.bu)
    parcels, zones = parse_cp(a.cp)
    addrs = parse_ad(a.ad)
    res, max_by_b = resumen(blds, parts, others, parcels, zones, addrs, cx, cy, a.radio)
    res["municipio"] = {
        "edificios": len(blds), "partes": len(parts), "otras_construcciones": len(others),
        "parcelas": len(parcels), "zonas": len(zones), "direcciones": len(addrs)}
    extra = {}
    for r in a.radios_extra:
        e, _ = resumen(blds, parts, others, parcels, zones, addrs, cx, cy, r)
        for k in ("edificios_mas_cercanos", "direcciones_mas_cercanas", "calles_catastro_(n_direcciones)"):
            e.pop(k, None)
        extra[str(int(r))] = e
    if extra:
        res["otros_radios"] = extra

    if a.geojson_dir:
        os.makedirs(a.geojson_dir, exist_ok=True)
        half = a.geojson_lado / 2
        for b in blds:
            b["plantas_max"] = max_by_b.get(b["id"])
        n = {
            "edificios": to_geojson(blds, ["id", "uso", "estado", "anio", "plantas_max", "viviendas",
                                           "sup_construida_m2", "huella_m2"], half, cx, cy,
                                    os.path.join(a.geojson_dir, "catastro_edificios.geojson")),
            "partes": to_geojson(parts, ["id", "edificio", "plantas", "sotanos", "huella_m2"], half, cx, cy,
                                 os.path.join(a.geojson_dir, "catastro_partes.geojson")),
            "otras": to_geojson(others, ["id", "tipo", "huella_m2"], half, cx, cy,
                                os.path.join(a.geojson_dir, "catastro_otras_construcciones.geojson")),
            "parcelas": to_geojson(parcels, ["ref", "sup_m2"], half, cx, cy,
                                   os.path.join(a.geojson_dir, "catastro_parcelas.geojson")),
            "zonas": to_geojson(zones, ["ref", "nivel"], half, cx, cy,
                                os.path.join(a.geojson_dir, "catastro_manzanas_poligonos.geojson")),
            "direcciones": to_geojson(addrs, ["via", "num"], half, cx, cy,
                                      os.path.join(a.geojson_dir, "catastro_direcciones.geojson")),
        }
        res["geojson"] = {"dir": a.geojson_dir, "lado_m": a.geojson_lado, "rasgos": n}

    txt = json.dumps(res, ensure_ascii=False, indent=1)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
