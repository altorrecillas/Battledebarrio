"""Plano de trabajo de la zona jugable: ortofoto PNOA atenuada, partes de edificio del Catastro
coloreadas por plantas, ejes de calle de OSM con nombre, hitos, salidas de equipo y la caja jugable.

Uso: python3 -I plano_zona.py --area tools/world/albanchez/area.json \
        --pnoa-dir RAW/pnoa/pnoa_025m_500m --partes DERIVED/catastro_partes.geojson \
        --osm DERIVED/osm_800m.geojson --salida docs/maps/albanchez/plano_zona_jugable.png [--lado 300] [--px-m 4]
        [--rejilla 25]
Todo en EPSG:25830. Norte arriba.
"""
import argparse
import glob
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402

COL_PLANTAS = {0: (200, 200, 200), 1: (255, 236, 179), 2: (255, 183, 77), 3: (230, 81, 0), 4: (120, 30, 0)}
EQUIPO = {"A": (21, 101, 192), "B": (198, 40, 40), "FFA": (46, 125, 50)}


def load_font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--area", required=True)
    ap.add_argument("--pnoa-dir", required=True)
    ap.add_argument("--partes", required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--lado", type=float, default=300)
    ap.add_argument("--px-m", type=float, default=4.0, help="píxeles por metro")
    ap.add_argument("--rejilla", type=float, default=0, help="paso (m) de la rejilla local; 0 = sin rejilla")
    a = ap.parse_args()
    with open(a.area, encoding="utf-8") as f:
        area = json.load(f)
    cx, cy = area["centro"]["utm_25830"]
    half = a.lado / 2
    x0, y1 = cx - half, cy + half
    W = H = int(a.lado * a.px_m)

    def px(x, y):
        return ((x - x0) * a.px_m, (y1 - y) * a.px_m)

    # Fondo: ortofoto (teselas con world file), atenuada y desaturada.
    img = Image.new("RGB", (W, H), (235, 235, 235))
    for wf in sorted(glob.glob(os.path.join(a.pnoa_dir, "*.pgw")) + glob.glob(os.path.join(a.pnoa_dir, "*.jgw"))):
        with open(wf) as f:
            v = [float(t) for t in f.read().split()]
        res, tx, ty = v[0], v[4] - v[0] / 2, v[5] - v[3] / 2
        imf = os.path.splitext(wf)[0] + (".png" if wf.endswith(".pgw") else ".jpg")
        tile = Image.open(imf).convert("RGB")
        scale = a.px_m * res
        tile = tile.resize((max(1, round(tile.width * scale)), max(1, round(tile.height * scale))), Image.LANCZOS)
        img.paste(tile, (round((tx - x0) * a.px_m), round((y1 - ty) * a.px_m)))
    img = ImageEnhance.Color(img).enhance(0.35)
    img = Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), 0.45)
    d = ImageDraw.Draw(img, "RGBA")

    with open(a.partes, encoding="utf-8") as f:
        partes = json.load(f)["features"]
    for ft in partes:
        n = ft["properties"].get("plantas")
        col = COL_PLANTAS.get(n if n is not None else 0, (90, 0, 0))
        for poly in ft["geometry"]["coordinates"]:
            ring = [px(x, y) for x, y in poly[0]]
            d.polygon(ring, fill=col + (200,), outline=(60, 60, 60, 255))

    f_small = load_font(max(11, int(3.2 * a.px_m)))
    f_mid = load_font(max(13, int(4.2 * a.px_m)))
    with open(a.osm, encoding="utf-8") as f:
        osm = json.load(f)["features"]
    labels = []
    for ft in osm:
        p = ft["properties"]
        g = ft["geometry"]
        if "highway" in p and g["type"] == "LineString":
            pts = [px(x, y) for x, y in g["coordinates"]]
            w = 3 if p["highway"] in ("residential", "pedestrian", "living_street", "steps") else 5
            d.line(pts, fill=(30, 30, 30, 170), width=w)
            if p.get("name"):
                L = len(pts)
                labels.append((pts[L // 2], p["name"]))
    for (x, y), name in labels:
        if 0 <= x < W and 0 <= y < H:
            d.text((x + 4, y - 8), name, fill=(0, 0, 0, 255), font=f_small, stroke_width=2,
                   stroke_fill=(255, 255, 255, 255))

    # Rejilla local (m respecto al centro del área).
    if a.rejilla:
        k0 = -int(half // a.rejilla)
        for k in range(k0, -k0 + 1):
            v = k * a.rejilla
            xa, _ = px(cx + v, cy)
            _, ya = px(cx, cy + v)
            d.line([(xa, 0), (xa, H)], fill=(0, 90, 160, 70), width=1)
            d.line([(0, ya), (W, ya)], fill=(0, 90, 160, 70), width=1)
            d.text((xa + 2, H - 18), f"{v:+.0f}", fill=(0, 60, 120, 255), font=f_small)
            d.text((W - 44, ya - 16), f"{v:+.0f}", fill=(0, 60, 120, 255), font=f_small)
    # Caja jugable.
    bj = area["zona_jugable"]["bbox_utm_25830"]
    d.rectangle([px(bj[0], bj[3]), px(bj[2], bj[1])], outline=(0, 0, 0, 255), width=4)
    # Hitos y salidas.
    for h in area.get("hitos", []):
        x, y = px(*h["utm_25830"])
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(103, 58, 183, 230), outline=(255, 255, 255, 255), width=2)
        d.text((x + 11, y - 9), f'{h["id"]} {h.get("etiqueta") or ""}'.strip(), fill=(60, 20, 120, 255),
               font=f_mid, stroke_width=3, stroke_fill=(255, 255, 255, 255))
    grupos = {}
    for s in area.get("salidas", []):
        grupos.setdefault(tuple(s["utm_25830"]), []).append(s)
    for pos, ss in grupos.items():
        x, y = px(*pos)
        col = EQUIPO.get(ss[0]["equipo"], (0, 0, 0))
        d.rectangle([x - 11, y - 11, x + 11, y + 11], fill=col + (235,), outline=(255, 255, 255, 255), width=2)
        lab = "/".join(s["id"] for s in ss)
        d.text((x - 14 - d.textlength(lab, font=f_mid), y - 9), lab, fill=col + (255,), font=f_mid, stroke_width=3,
               stroke_fill=(255, 255, 255, 255))
    # Centro del mapa, con la vista hacia la iglesia.
    pe = area["vista_centro"]
    px0, py0 = px(*(pe.get("utm_25830") or geo.ll2utm(*pe["latlon"])))
    hd = math.radians(area["vista_centro"].get("rumbo_camara_grados", 0))
    d.line([(px0, py0), (px0 + 60 * math.sin(hd), py0 - 60 * math.cos(hd))], fill=(0, 0, 0, 255), width=4)
    d.ellipse([px0 - 8, py0 - 8, px0 + 8, py0 + 8], fill=(255, 235, 59, 255), outline=(0, 0, 0, 255), width=3)

    # Escala, norte y leyenda.
    d.rectangle([16, H - 46, 16 + 50 * a.px_m, H - 38], fill=(0, 0, 0, 255))
    d.text((16, H - 34), "50 m", fill=(0, 0, 0, 255), font=f_mid)
    d.text((W - 40, 12), "N", fill=(0, 0, 0, 255), font=f_mid)
    d.line([(W - 32, 70), (W - 32, 36)], fill=(0, 0, 0, 255), width=4)
    ly = 12
    for k in (1, 2, 3, 4):
        d.rectangle([12, ly, 34, ly + 16], fill=COL_PLANTAS[k] + (255,), outline=(60, 60, 60, 255))
        d.text((40, ly), f"{k} planta{'s' if k > 1 else ''} (Catastro)", fill=(0, 0, 0, 255), font=f_small,
               stroke_width=2, stroke_fill=(255, 255, 255, 255))
        ly += 22
    d.text((12, ly + 4), "Fondo: PNOA 2022 CC-BY 4.0 scne.es · Edificios: D.G. del Catastro · Calles: © OpenStreetMap (ODbL)",
           fill=(0, 0, 0, 255), font=f_small, stroke_width=2, stroke_fill=(255, 255, 255, 255))
    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    img.save(a.salida, optimize=True, **({"quality": 88} if a.salida.lower().endswith((".jpg", ".jpeg")) else {}))
    print(a.salida, img.size)


if __name__ == "__main__":
    sys.exit(main())
