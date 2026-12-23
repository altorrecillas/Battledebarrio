"""Lectura de un ASCII Grid del MDT (también el que devuelve el WCS del IGN dentro de un MIME multipart)
y utilidades de muestreo. Python puro.

Uso como script (resumen del recorte):
  python3 -I mdt.py RAW/mdt/mdt05_wcs_1205m/Elevacion25830_5.asc --lat 37.2877922 --lon -2.1807015
      [--asc-limpio salida.asc]   # guarda el grid sin el envoltorio MIME, con su .prj
      [--caja XMIN YMIN XMAX YMAX]  # estadísticas también dentro de esta caja (p. ej. la zona jugable)
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402

PRJ_25830 = ('PROJCS["ETRS89 / UTM zone 30N",GEOGCS["ETRS89",DATUM["European_Terrestrial_Reference_System_1989",'
             'SPHEROID["GRS 1980",6378137,298.257222101]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],'
             'PROJECTION["Transverse_Mercator"],PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",-3],'
             'PARAMETER["scale_factor",0.9996],PARAMETER["false_easting",500000],PARAMETER["false_northing",0],'
             'UNIT["metre",1]]')


class Grid:
    def __init__(self, path):
        with open(path, "r", encoding="latin-1") as f:
            lines = f.read().splitlines()
        i = next(k for k, ln in enumerate(lines) if ln.strip().lower().startswith("ncols"))
        hdr = {}
        while True:
            parts = lines[i].split()
            if len(parts) == 2 and parts[0].replace("_", "").isalpha():
                hdr[parts[0].lower()] = float(parts[1])
                i += 1
            else:
                break
        self.ncols = int(hdr["ncols"])
        self.nrows = int(hdr["nrows"])
        self.cell = hdr["cellsize"]
        if "xllcorner" in hdr:
            self.x0 = hdr["xllcorner"]
            self.y0 = hdr["yllcorner"]
        else:
            self.x0 = hdr["xllcenter"] - self.cell / 2
            self.y0 = hdr["yllcenter"] - self.cell / 2
        self.nodata = hdr.get("nodata_value", -9999.0)
        vals = []
        while len(vals) < self.ncols * self.nrows:
            ln = lines[i]
            i += 1
            if ln.startswith("--"):
                break
            vals.extend(float(v) for v in ln.split())
        if len(vals) != self.ncols * self.nrows:
            raise ValueError(f"Esperaba {self.ncols * self.nrows} valores y hay {len(vals)}")
        self.z = vals  # fila 0 = norte
        self.ytop = self.y0 + self.nrows * self.cell

    def at(self, r, c):
        v = self.z[r * self.ncols + c]
        return None if v == self.nodata else v

    def sample(self, x, y):
        """Interpolación bilineal entre centros de celda; None fuera del grid."""
        fc = (x - self.x0) / self.cell - 0.5
        fr = (self.ytop - y) / self.cell - 0.5
        c0 = math.floor(fc)
        r0 = math.floor(fr)
        if c0 < 0 or r0 < 0 or c0 + 1 >= self.ncols or r0 + 1 >= self.nrows:
            return None
        tx = fc - c0
        ty = fr - r0
        v = [self.at(r0, c0), self.at(r0, c0 + 1), self.at(r0 + 1, c0), self.at(r0 + 1, c0 + 1)]
        if any(t is None for t in v):
            return None
        return (v[0] * (1 - tx) + v[1] * tx) * (1 - ty) + (v[2] * (1 - tx) + v[3] * tx) * ty

    def center(self, r, c):
        return self.x0 + (c + 0.5) * self.cell, self.ytop - (r + 0.5) * self.cell

    def slope_deg(self, r, c):
        """Pendiente (grados) por diferencias centrales; None en el borde."""
        if r < 1 or c < 1 or r >= self.nrows - 1 or c >= self.ncols - 1:
            return None
        zx1, zx0 = self.at(r, c + 1), self.at(r, c - 1)
        zy1, zy0 = self.at(r - 1, c), self.at(r + 1, c)
        if None in (zx1, zx0, zy1, zy0):
            return None
        dzdx = (zx1 - zx0) / (2 * self.cell)
        dzdy = (zy1 - zy0) / (2 * self.cell)
        return math.degrees(math.atan(math.hypot(dzdx, dzdy)))

    def write_asc(self, path):
        with open(path, "w") as f:
            f.write(f"ncols {self.ncols}\nnrows {self.nrows}\nxllcorner {self.x0}\nyllcorner {self.y0}\n"
                    f"cellsize {self.cell}\nNODATA_value {self.nodata}\n")
            for r in range(self.nrows):
                f.write(" ".join(f"{v:.3f}" for v in self.z[r * self.ncols:(r + 1) * self.ncols]) + "\n")
        with open(os.path.splitext(path)[0] + ".prj", "w") as f:
            f.write(PRJ_25830)


def pct(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p
    f = math.floor(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def stats(g, box=None):
    zs, ss = [], []
    for r in range(g.nrows):
        for c in range(g.ncols):
            x, y = g.center(r, c)
            if box and not (box[0] <= x <= box[2] and box[1] <= y <= box[3]):
                continue
            z = g.at(r, c)
            if z is None:
                continue
            zs.append(z)
            s = g.slope_deg(r, c)
            if s is not None:
                ss.append(s)
    zs.sort()
    ss.sort()
    return {
        "celdas": len(zs),
        "cota_min_m": round(zs[0], 2), "cota_max_m": round(zs[-1], 2),
        "cota_media_m": round(sum(zs) / len(zs), 2), "desnivel_m": round(zs[-1] - zs[0], 2),
        "pendiente_terreno_grados": {"p10": round(pct(ss, .1), 1), "mediana": round(pct(ss, .5), 1),
                                     "p90": round(pct(ss, .9), 1), "max": round(ss[-1], 1)},
        "pendiente_terreno_pct_mediana": round(100 * math.tan(math.radians(pct(ss, .5))), 1),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("asc")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--asc-limpio")
    ap.add_argument("--caja", type=float, nargs=4)
    a = ap.parse_args()
    g = Grid(a.asc)
    import json
    out = {"ncols": g.ncols, "nrows": g.nrows, "celda_m": g.cell,
           "extension_utm": [g.x0, g.y0, g.x0 + g.ncols * g.cell, g.ytop], "total": stats(g)}
    if a.caja:
        out["caja"] = {"utm": a.caja, **stats(g, a.caja)}
    if a.lat is not None:
        x, y = geo.ll2utm(a.lat, a.lon)
        out["centro"] = {"utm": [round(x, 2), round(y, 2)], "cota_m": round(g.sample(x, y), 2)}
    if a.asc_limpio:
        g.write_asc(a.asc_limpio)
        out["asc_limpio"] = a.asc_limpio
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
