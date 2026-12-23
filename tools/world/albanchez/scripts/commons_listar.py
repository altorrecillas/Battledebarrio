"""Lista los ficheros de una categoría de Wikimedia Commons (y sus subcategorías) con licencia, autor,
descripción, tamaño y coordenadas de cámara. No descarga imágenes.

Uso: python3 -I commons_listar.py DIR_SALIDA_VACIO "Category:Albanchez" [--profundidad 2]
     [--lat 37.2877922 --lon -2.1807015]
Escribe DIR/listado_commons.json. La API de Commons es pública; User-Agent genérico sin datos personales.
"""
import argparse
import html
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402

API = "https://commons.wikimedia.org/w/api.php"
UA = "open-data-client/1.0"
META = ("LicenseShortName|LicenseUrl|Artist|Credit|ImageDescription|DateTimeOriginal|ObjectName|"
        "AttributionRequired|UsageTerms|Copyrighted|Restrictions")


PAUSA = 3.0  # s entre peticiones: la API limita a los clientes anónimos (HTTP 429)


def api(params):
    params = {**params, "format": "json", "formatversion": "2"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": UA})
    for intento in range(6):
        time.sleep(PAUSA)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if intento == 5 or e.code not in (429, 503):
                raise
            espera = float(e.headers.get("Retry-After") or 10) + 5 * (intento + 1)
            print(f"HTTP {e.code}: espero {espera:.0f} s", file=sys.stderr)
            time.sleep(espera)


def strip_html(s):
    if not s:
        return None
    s = re.sub(r"<[^>]+>", "", s)
    return " ".join(html.unescape(s).split()) or None


def subcats(cat):
    out = []
    cont = {}
    while True:
        d = api({"action": "query", "list": "categorymembers", "cmtitle": cat, "cmtype": "subcat",
                 "cmlimit": "500", **cont})
        out += [m["title"] for m in d["query"]["categorymembers"]]
        if "continue" not in d:
            return out
        cont = d["continue"]


def files_in(cat):
    out = {}
    cont = {}
    while True:
        d = api({"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file",
                 "gcmlimit": "100", "prop": "imageinfo|coordinates", "iiprop": "url|size|mime|extmetadata",
                 "iiextmetadatafilter": META, "coprop": "type|name|dim", "coprimary": "all", **cont})
        # Con extmetadata la API reparte imageinfo entre varias respuestas de continuación que repiten
        # las mismas páginas: se fusiona sin pisar lo ya recibido.
        for p in d.get("query", {}).get("pages", []):
            prev = out.setdefault(p["title"], {})
            for k, v in p.items():
                if v or k not in prev:
                    prev[k] = v
        if "continue" not in d:
            return out
        cont = d["continue"]
        time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("categoria")
    ap.add_argument("--profundidad", type=int, default=2)
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    a = ap.parse_args()
    os.mkdir(a.out)
    c0 = geo.ll2utm(a.lat, a.lon) if a.lat is not None else None
    seen = set()
    queue = [(a.categoria, 0)]
    cats = []
    while queue:
        cat, depth = queue.pop(0)
        if cat in seen:
            continue
        seen.add(cat)
        cats.append(cat)
        if depth < a.profundidad:
            queue += [(s, depth + 1) for s in subcats(cat)]
        time.sleep(0.3)
    files = {}
    for cat in cats:
        for title, p in files_in(cat).items():
            f = files.setdefault(title, {"titulo": title, "categorias_recorridas": []})
            f["categorias_recorridas"].append(cat)
            ii = (p.get("imageinfo") or [{}])[0]
            em = ii.get("extmetadata", {})
            f.update({
                "pageid": p.get("pageid"),
                "pagina": ii.get("descriptionurl"),
                "url_original": ii.get("url"),
                "mime": ii.get("mime"),
                "ancho": ii.get("width"), "alto": ii.get("height"), "bytes": ii.get("size"),
                "licencia": (em.get("LicenseShortName") or {}).get("value"),
                "licencia_url": (em.get("LicenseUrl") or {}).get("value"),
                "autor": strip_html((em.get("Artist") or {}).get("value")),
                "credito": strip_html((em.get("Credit") or {}).get("value")),
                "descripcion": strip_html((em.get("ImageDescription") or {}).get("value")),
                "fecha": strip_html((em.get("DateTimeOriginal") or {}).get("value")),
                "atribucion_requerida": (em.get("AttributionRequired") or {}).get("value"),
                "restricciones": (em.get("Restrictions") or {}).get("value"),
            })
            co = p.get("coordinates") or []
            cam = next((c for c in co if c.get("type") == "camera"), co[0] if co else None)
            if cam:
                f["lat"], f["lon"] = cam["lat"], cam["lon"]
                if c0:
                    x, y = geo.ll2utm(cam["lat"], cam["lon"])
                    f["utm"] = [round(x, 1), round(y, 1)]
                    f["dist_centro_m"] = round(math.hypot(x - c0[0], y - c0[1]), 1)
        time.sleep(0.3)
    res = {"categoria_raiz": a.categoria, "categorias": cats, "n_ficheros": len(files),
           "fecha_consulta": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "ficheros": sorted(files.values(), key=lambda f: f["titulo"])}
    with open(os.path.join(a.out, "listado_commons.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(f"{len(cats)} categorías, {len(files)} ficheros")


if __name__ == "__main__":
    main()
