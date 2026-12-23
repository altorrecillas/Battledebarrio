"""Terreno y arbolado reales de Albanchez a partir del LiDAR de la Junta (1 m, vuelo 2020-21, CC BY 4.0).

Entrada: una tesela COG de 2 x 2 km del MDT y otra del MDS (REDIAM, V226_el) y las partes de edificio
del Catastro (derived/catastro_partes.geojson). Solo usa Pillow para descomprimir el TIFF.

OJO: el MDS de REDIAM V226 es suelo + vegetación, SIN edificios (comprobado: sobre las casas la diferencia
con el MDT es 0). Sirve para los árboles, no para los tejados. --tejados solo tiene sentido con un MDS que
sí incluya la edificación (por ejemplo el MDS50cm del CNIG remuestreado a 1 m).

  python3 -I lidar_alturas.py ../raw/lidar/572-4128_mdt_cog.tif ../raw/lidar/572-4128_mds_cog.tif --out ../derived

Salida:
  mdt01_600m.asc / mds01_600m.asc   recortes de 600 x 600 m a 1 m, mismo formato que mdt05_1205m.asc
  alturas_partes.json               solo con --tejados: suelo, alero, cumbrera, tipo y planos de cada cubierta
  arboles_lidar.json                copas de más de 2 m fuera de los edificios: posición, altura y radio
"""
import argparse
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdt as mdtmod  # noqa: E402  (PRJ_25830)

from PIL import Image  # noqa: E402

Image.MAX_IMAGE_PIXELS = None


# ---------------------------------------------------------------- rasters

class Raster:
    """Tesela de 1 m. Fila 0 = norte. (x0, ytop) es la esquina noroeste."""

    def __init__(self, w, h, x0, ytop, z, nodata=-9999.0):
        self.w, self.h, self.x0, self.ytop, self.z, self.nodata = w, h, x0, ytop, z, nodata

    @classmethod
    def tif(cls, path):
        im = Image.open(path)
        tags = im.tag_v2
        sx, sy = tags[33550][0], tags[33550][1]
        if (sx, sy) != (1.0, 1.0):
            raise ValueError(f"{path}: esperaba píxel de 1 m y es {sx} x {sy}")
        tie = tags[33922]
        nodata = float(tags.get(42113, "-9999"))
        if im.mode != "F":
            raise ValueError(f"{path}: modo {im.mode}, esperaba float32")
        return cls(im.width, im.height, tie[3], tie[4], list(im.getdata()), nodata)

    def crop(self, xmin, ymin, w, h):
        c0 = int(round(xmin - self.x0))
        r0 = int(round(self.ytop - (ymin + h)))
        if c0 < 0 or r0 < 0 or c0 + w > self.w or r0 + h > self.h:
            raise ValueError("el recorte se sale de la tesela")
        z = []
        for r in range(r0, r0 + h):
            z.extend(self.z[r * self.w + c0: r * self.w + c0 + w])
        bad = sum(1 for v in z if v == self.nodata or v < -1000)
        if bad:
            print(f"  aviso: {bad} celdas sin dato en el recorte")
        return Raster(w, h, self.x0 + c0, self.ytop - r0, z, self.nodata)

    def cell(self, r, c):
        return self.z[r * self.w + c]

    def center(self, r, c):
        return self.x0 + c + 0.5, self.ytop - r - 0.5

    def at(self, x, y):
        """Interpolación bilineal entre centros de celda."""
        fc = min(max(x - self.x0 - 0.5, 0.0), self.w - 1.001)
        fr = min(max(self.ytop - y - 0.5, 0.0), self.h - 1.001)
        c, r = int(fc), int(fr)
        u, v = fc - c, fr - r
        z = self.z
        i = r * self.w + c
        return (z[i] * (1 - u) + z[i + 1] * u) * (1 - v) + (z[i + self.w] * (1 - u) + z[i + self.w + 1] * u) * v

    def asc(self, path):
        with open(path, "w", encoding="latin-1") as f:
            f.write(f"ncols {self.w}\nnrows {self.h}\nxllcorner {self.x0}\nyllcorner {self.ytop - self.h}\n"
                    f"cellsize 1.0\nNODATA_value -9999.0\n")
            for r in range(self.h):
                f.write(" ".join(f"{v:.2f}" for v in self.z[r * self.w:(r + 1) * self.w]) + "\n")
        with open(os.path.splitext(path)[0] + ".prj", "w", encoding="ascii") as f:
            f.write(mdtmod.PRJ_25830)


# ---------------------------------------------------------------- geometría

def polys(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else list(geom["coordinates"])


def in_ring(x, y, ring):
    ins = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def in_poly(x, y, poly):
    return in_ring(x, y, poly[0]) and not any(in_ring(x, y, h) for h in poly[1:])


def edge_dist(x, y, poly):
    best = 1e9
    for ring in poly:
        for a, b in zip(ring, ring[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / L2))
            best = min(best, math.hypot(x - a[0] - t * dx, y - a[1] - t * dy))
    return best


def pct(v, p):
    v = sorted(v)
    if not v:
        return None
    f = (len(v) - 1) * p
    i = int(f)
    return v[i] if i + 1 >= len(v) else v[i] * (1 - f + i) + v[i + 1] * (f - i)


# ---------------------------------------------------------------- planos de cubierta

def lsq_plane(pts):
    """z = a x + b y + c por mínimos cuadrados, centrado. None si es degenerado."""
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    mz = sum(p[2] for p in pts) / n
    sxx = sxy = syy = sxz = syz = 0.0
    for x, y, z in pts:
        dx, dy, dz = x - mx, y - my, z - mz
        sxx += dx * dx
        sxy += dx * dy
        syy += dy * dy
        sxz += dx * dz
        syz += dy * dz
    det = sxx * syy - sxy * sxy
    if det < 1e-6 * max(1.0, sxx * syy):
        return None
    a = (sxz * syy - syz * sxy) / det
    b = (syz * sxx - sxz * sxy) / det
    return a, b, mz - a * mx - b * my


def ransac(pts, tol, rng, iters=220):
    best = []
    n = len(pts)
    if n < 5:
        return None, []
    for _ in range(iters):
        p = lsq_plane(rng.sample(pts, 3))
        if not p or math.hypot(p[0], p[1]) > 1.0:  # más de 45 grados no es una cubierta
            continue
        inl = [q for q in pts if abs(p[0] * q[0] + p[1] * q[1] + p[2] - q[2]) <= tol]
        if len(inl) > len(best):
            best = inl
    if len(best) < 5:
        return None, []
    for _ in range(3):
        p = lsq_plane(best)
        if not p:
            return None, []
        best2 = [q for q in pts if abs(p[0] * q[0] + p[1] * q[1] + p[2] - q[2]) <= tol]
        if len(best2) < 5 or len(best2) == len(best):
            break
        best = best2
    return p, best


def describe(p, inl, x0, y0):
    a, b, c = p
    s = math.degrees(math.atan(math.hypot(a, b)))
    # hacia dónde cae el agua, en grados desde el norte y en sentido horario
    az = math.degrees(math.atan2(-a, -b)) % 360
    zs = [a * q[0] + b * q[1] + c for q in inl]
    rms = math.sqrt(sum((a * q[0] + b * q[1] + c - q[2]) ** 2 for q in inl) / len(inl))
    return {"a": round(a, 4), "b": round(b, 4), "z0": round(a * x0 + b * y0 + c, 2), "pendiente": round(s, 1),
            "cae_hacia": round(az), "celdas": len(inl), "rms": round(rms, 3),
            "zmin": round(min(zs), 2), "zmax": round(max(zs), 2)}


def roof(pts, x0, y0, rng):
    """Clasifica la cubierta con los puntos (x, y, z) relativos al centro de la parte."""
    if len(pts) < 6:
        return {"tipo": "sin_datos", "planos": []}
    n = len(pts)
    planes = []
    rest = pts
    for _ in range(3):
        p, inl = ransac(rest, 0.22, rng)
        if not p or len(inl) < max(5, 0.12 * n):
            break
        planes.append((p, inl))
        ids = set(map(id, inl))
        rest = [q for q in rest if id(q) not in ids]
    if not planes:
        return {"tipo": "irregular", "planos": [], "explicado": 0.0}
    D = [describe(p, inl, x0, y0) for p, inl in planes]
    cover = sum(d["celdas"] for d in D) / n
    d0 = D[0]
    f0 = d0["celdas"] / n
    kind = "irregular"
    if d0["pendiente"] < 6 and f0 >= 0.7:
        kind = "plana"
    elif d0["pendiente"] >= 6 and f0 >= 0.72:
        kind = "un_agua"
    elif len(D) > 1:
        d1 = D[1]
        dz = abs((d0["cae_hacia"] - d1["cae_hacia"] + 180) % 360 - 180)
        if d0["pendiente"] >= 6 and d1["pendiente"] >= 6 and dz >= 130 and cover >= 0.6:
            kind = "dos_aguas"
        elif d0["pendiente"] < 6 and d1["pendiente"] < 6 and cover >= 0.6:
            kind = "plana_escalonada"
        elif cover >= 0.6:
            kind = "mixta"
    return {"tipo": kind, "planos": D, "explicado": round(cover, 2)}


# ---------------------------------------------------------------- programa

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mdt")
    ap.add_argument("mds")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lado", type=int, default=600)
    ap.add_argument("--tejados", action="store_true", help="el MDS incluye edificios: medir cubiertas")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    area = json.load(open(os.path.join(here, "..", "area.json"), encoding="utf-8"))
    ce, cn = area["centro"]["utm_25830"]
    x0, y0 = round(ce - a.lado / 2), round(cn - a.lado / 2)
    T = Raster.tif(a.mdt).crop(x0, y0, a.lado, a.lado)
    S = Raster.tif(a.mds).crop(x0, y0, a.lado, a.lado)
    T.asc(os.path.join(a.out, "mdt01_600m.asc"))
    S.asc(os.path.join(a.out, "mds01_600m.asc"))
    print(f"terreno {min(T.z):.2f}..{max(T.z):.2f} m   superficie {min(S.z):.2f}..{max(S.z):.2f} m")

    parts = json.load(open(os.path.join(here, "..", "derived", "catastro_partes.geojson"), encoding="utf-8"))["features"]
    rng = random.Random(7)
    covered = bytearray(a.lado * a.lado)
    out = {}
    skipped = 0
    for f in parts:
        P = polys(f["geometry"])
        xs = [p[0] for poly in P for p in poly[0]]
        ys = [p[1] for poly in P for p in poly[0]]
        if min(xs) < x0 + 3 or max(xs) > x0 + a.lado - 3 or min(ys) < y0 + 3 or max(ys) > y0 + a.lado - 3:
            skipped += 1
            continue
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        inside = []
        ring = []
        for r in range(max(0, int(T.ytop - max(ys)) - 2), min(T.h, int(T.ytop - min(ys)) + 3)):
            for c in range(max(0, int(min(xs) - T.x0) - 2), min(T.w, int(max(xs) - T.x0) + 3)):
                x, y = T.center(r, c)
                poly = next((q for q in P if in_poly(x, y, q)), None)
                d = min(edge_dist(x, y, q) for q in P)
                if poly:
                    covered[r * T.w + c] = 1
                    inside.append((d, x - cx, y - cy, S.cell(r, c)))
                elif d <= 1.6:
                    ring.append(T.cell(r, c))
                    if d <= 0.8:
                        covered[r * T.w + c] = 1
        if not inside or not a.tejados:
            skipped += 1
            continue
        for margin in (0.75, 0.5, 0.25, 0.0):
            pts = [(x, y, z) for d, x, y, z in inside if d >= margin]
            if len(pts) >= max(8, 0.35 * len(inside)):
                break
        ground = [T.at(x, y) for poly in P for x, y in ((p[0], p[1]) for p in poly[0])] + ring
        zs = [p[2] for p in pts]
        g = {"suelo_min": pct(ground, 0.02), "suelo_med": pct(ground, 0.5), "suelo_max": pct(ground, 0.98)}
        z = {"p10": pct(zs, 0.1), "p50": pct(zs, 0.5), "p90": pct(zs, 0.9), "max": max(zs)}
        R = roof(pts, 0.0, 0.0, rng)
        pr = f["properties"]
        out[pr["id"]] = {
            "edificio": pr["edificio"], "plantas": pr["plantas"], "huella_m2": pr["huella_m2"],
            "centro": [round(cx, 2), round(cy, 2)], "celdas": len(pts),
            **{k: round(v, 2) for k, v in g.items()},
            "cubierta": {k: round(v, 2) for k, v in z.items()},
            "alto_sobre_calle": round(z["p50"] - g["suelo_min"], 2),
            **R,
        }
    if a.tejados:
        json.dump({
            "fuente": os.path.basename(a.mds),
            "nota": "Cotas ortométricas en metros. planos: z = a*(E - centro[0]) + b*(N - centro[1]) + z0. "
                    "cae_hacia en grados desde el norte, sentido horario.",
            "partes": out}, open(os.path.join(a.out, "alturas_partes.json"), "w", encoding="utf-8"),
            ensure_ascii=False, indent=0)

    # copas de árbol: máximos locales de altura fuera de los edificios
    trees = []
    H = [s - t for s, t in zip(S.z, T.z)]
    for r in range(4, T.h - 4):
        for c in range(4, T.w - 4):
            i = r * T.w + c
            h = H[i]
            if h < 2.0 or h > 25 or covered[i]:
                continue
            nb = [H[(r + dr) * T.w + c + dc] for dr in range(-2, 3) for dc in range(-2, 3)]
            if h < max(nb):
                continue
            near = [covered[(r + dr) * T.w + c + dc] for dr in range(-1, 2) for dc in range(-1, 2)]
            if sum(near) > 3:
                continue
            rad = 0
            for k in range(1, 5):
                ring = [H[(r + int(round(k * math.sin(t)))) * T.w + c + int(round(k * math.cos(t)))]
                        for t in (j * math.pi / 6 for j in range(12))]
                if sum(v > h * 0.45 for v in ring) >= 8:
                    rad = k
                else:
                    break
            x, y = T.center(r, c)
            if any(math.hypot(x - q["E"], y - q["N"]) < 1.8 for q in trees[-60:]):
                continue
            trees.append({"E": x, "N": y, "suelo": round(T.cell(r, c), 2), "alto": round(h, 2), "radio": rad + 0.5})
    json.dump({"fuente": "MDT y MDS de 1 m, LiDAR PNOA 2020-21, Junta de Andalucía (REDIAM), CC BY 4.0",
               "nota": "Máximos locales del MDS menos el MDT fuera de las huellas del Catastro. Pueden colarse toldos, "
                       "farolas o coches altos: contrastar con la ortofoto.",
               "copas": trees}, open(os.path.join(a.out, "arboles_lidar.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)

    # resumen
    if not a.tejados:
        print(f"copas {len(trees)}")
        return
    kinds = {}
    for v in out.values():
        kinds[v["tipo"]] = kinds.get(v["tipo"], 0) + 1
    print(f"partes medidas {len(out)} (fuera del recorte {skipped}); cubiertas {kinds}")
    per = {}
    for v in out.values():
        if v["plantas"] and v["celdas"] >= 12:
            per.setdefault(v["plantas"], []).append(v["cubierta"]["p50"] - v["suelo_med"])
    for k in sorted(per):
        print(f"  {k} plantas: n={len(per[k])} altura mediana {pct(per[k], .5):.2f} m  (p10 {pct(per[k], .1):.2f}, p90 {pct(per[k], .9):.2f})")
    print(f"copas {len(trees)}")


if __name__ == "__main__":
    main()
