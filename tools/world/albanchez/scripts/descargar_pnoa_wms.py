"""Descarga de ortofoto PNOA (máxima actualidad) por WMS del IGN, en teselas georreferenciadas.

Servicio: https://www.ign.es/wms-inspire/pnoa-ma (capa OI.OrthoimageCoverage).
Capabilities: Fees "No se aplican condiciones"; AccessConstraints "CC BY 4.0 scne.es".

Uso: python3 -I descargar_pnoa_wms.py DIR_SALIDA_VACIO XMIN YMIN XMAX YMAX
         [--res 0.25] [--tesela 1000] [--formato png|jpeg]
Coordenadas en EPSG:25830. Cada tesela va con su world file (.pgw/.jgw) y un .prj.
También guarda la respuesta de GetFeatureInfo de OI.MosaicElement (fecha y resolución del vuelo)
en el centro del bbox.
"""
import argparse
import os
import sys
import time
import urllib.parse
import urllib.request

EP = "https://www.ign.es/wms-inspire/pnoa-ma"
UA = "open-data-client/1.0"
PRJ_25830 = ('PROJCS["ETRS89 / UTM zone 30N",GEOGCS["ETRS89",DATUM["European_Terrestrial_Reference_System_1989",'
             'SPHEROID["GRS 1980",6378137,298.257222101]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],'
             'PROJECTION["Transverse_Mercator"],PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",-3],'
             'PARAMETER["scale_factor",0.9996],PARAMETER["false_easting",500000],PARAMETER["false_northing",0],'
             'UNIT["metre",1]]')


def get(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=180) as r:
        ctype = r.headers.get("Content-Type", "")
        data = r.read()
    if not ctype.startswith(("image/", "text/plain")):
        raise SystemExit(f"Respuesta inesperada ({ctype}) para {url}:\n{data[:500]!r}")
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("xmin", type=float)
    ap.add_argument("ymin", type=float)
    ap.add_argument("xmax", type=float)
    ap.add_argument("ymax", type=float)
    ap.add_argument("--res", type=float, default=0.25, help="m/píxel")
    ap.add_argument("--tesela", type=int, default=1000, help="lado máximo de tesela en píxeles (<= 4096)")
    ap.add_argument("--formato", choices=["png", "jpeg"], default="png")
    a = ap.parse_args()
    os.mkdir(a.out)  # falla si ya existe: cada descarga en una carpeta nueva y vacía
    W = round((a.xmax - a.xmin) / a.res)
    H = round((a.ymax - a.ymin) / a.res)
    ext = "png" if a.formato == "png" else "jpg"
    wext = "pgw" if a.formato == "png" else "jgw"
    total = 0
    nx = -(-W // a.tesela)
    ny = -(-H // a.tesela)
    for j in range(ny):
        for i in range(nx):
            px0 = i * a.tesela
            py0 = j * a.tesela
            w = min(a.tesela, W - px0)
            h = min(a.tesela, H - py0)
            x0 = a.xmin + px0 * a.res
            y1 = a.ymax - py0 * a.res
            x1 = x0 + w * a.res
            y0 = y1 - h * a.res
            q = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": "OI.OrthoimageCoverage",
                 "STYLES": "", "CRS": "EPSG:25830", "BBOX": f"{x0},{y0},{x1},{y1}", "WIDTH": w, "HEIGHT": h,
                 "FORMAT": f"image/{a.formato}"}
            url = EP + "?" + urllib.parse.urlencode(q)
            name = f"pnoa_{a.res:.2f}m_r{j}_c{i}"
            n = get(url, os.path.join(a.out, f"{name}.{ext}"))
            total += n
            # World file: tamaño de píxel y centro del píxel superior izquierdo.
            with open(os.path.join(a.out, f"{name}.{wext}"), "w") as f:
                f.write(f"{a.res}\n0\n0\n{-a.res}\n{x0 + a.res / 2}\n{y1 - a.res / 2}\n")
            with open(os.path.join(a.out, f"{name}.prj"), "w") as f:
                f.write(PRJ_25830)
            print(f"{name}.{ext}: {w}x{h} px, bbox {x0},{y0},{x1},{y1}, {n} bytes", flush=True)
            time.sleep(1)
    cx = (a.xmin + a.xmax) / 2
    cy = (a.ymin + a.ymax) / 2
    q = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetFeatureInfo", "LAYERS": "OI.MosaicElement",
         "QUERY_LAYERS": "OI.MosaicElement", "STYLES": "", "CRS": "EPSG:25830",
         "BBOX": f"{cx - 50},{cy - 50},{cx + 50},{cy + 50}", "WIDTH": 101, "HEIGHT": 101, "I": 50, "J": 50,
         "INFO_FORMAT": "text/plain"}
    get(EP + "?" + urllib.parse.urlencode(q), os.path.join(a.out, "vuelo_GetFeatureInfo.txt"))
    with open(os.path.join(a.out, "fecha_descarga.txt"), "w") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n" + EP + "\n")
    print(f"Total: {total} bytes")


if __name__ == "__main__":
    sys.exit(main())
