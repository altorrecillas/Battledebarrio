"""Descarga versiones reducidas (miniaturas oficiales de Commons) de fotos con licencia libre y escribe
un manifest.json con autor, licencia, página de origen y atribución lista para CREDITS.

Uso: python3 -I commons_descargar.py LISTADO_JSON DIR_SALIDA_VACIO [--ancho 1280] [--max-mb 30]
        [--radio 135] [--extra "File:A.jpg" "File:B.jpg" ...]
Prioridad: 1) --extra en el orden dado; 2) fotos con coordenadas dentro de --radio m del centro del
listado, de más cerca a más lejos. Para al llegar a --max-mb. Solo licencias CC BY, CC BY-SA, CC0, PD
y GFDL; nada de Google ni de fuentes con copyright.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = "open-data-client/1.0"
LIBRES = ("CC BY", "CC BY-SA", "CC0", "Public domain", "PD", "GFDL")


def http(url, pausa=2.0):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for intento in range(6):
        time.sleep(pausa)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read(), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            if intento == 5 or e.code not in (429, 503):
                raise
            espera = float(e.headers.get("Retry-After") or 10) + 5 * (intento + 1)
            print(f"HTTP {e.code}: espero {espera:.0f} s", file=sys.stderr)
            time.sleep(espera)


def thumb_urls(titles, ancho):
    out = {}
    for i in range(0, len(titles), 40):
        q = {"action": "query", "titles": "|".join(titles[i:i + 40]), "prop": "imageinfo",
             "iiprop": "url|size|sha1", "iiurlwidth": str(ancho), "format": "json", "formatversion": "2"}
        data, _ = http(API + "?" + urllib.parse.urlencode(q), pausa=3.0)
        for p in json.loads(data)["query"]["pages"]:
            ii = (p.get("imageinfo") or [{}])[0]
            out[p["title"]] = ii
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("listado")
    ap.add_argument("out")
    ap.add_argument("--ancho", type=int, default=1280)
    ap.add_argument("--max-mb", type=float, default=30)
    ap.add_argument("--radio", type=float, default=135)
    ap.add_argument("--extra", nargs="*", default=[])
    a = ap.parse_args()
    with open(a.listado, encoding="utf-8") as f:
        lst = json.load(f)
    by_title = {f["titulo"]: f for f in lst["ficheros"]}
    orden = [t for t in a.extra if t in by_title]
    faltan = [t for t in a.extra if t not in by_title]
    if faltan:
        print("No están en el listado:", faltan, file=sys.stderr)
    cerca = sorted((f for f in lst["ficheros"] if f.get("dist_centro_m") is not None
                    and f["dist_centro_m"] <= a.radio), key=lambda f: f["dist_centro_m"])
    orden += [f["titulo"] for f in cerca if f["titulo"] not in orden]
    orden = [t for t in orden if (by_title[t].get("licencia") or "").startswith(LIBRES)
             and by_title[t].get("mime") in ("image/jpeg", "image/png")]
    os.mkdir(a.out)
    thumbs = thumb_urls(orden, a.ancho)
    manifest = []
    total = 0
    for t in orden:
        meta = by_title[t]
        ii = thumbs.get(t, {})
        url = ii.get("thumburl") or ii.get("url")
        if not url:
            continue
        data, ctype = http(url)
        if not ctype.startswith("image/"):
            print("No es imagen:", t, ctype, file=sys.stderr)
            continue
        if total + len(data) > a.max_mb * 1e6:
            print(f"Presupuesto de {a.max_mb} MB alcanzado; me paro antes de {t}")
            break
        ext = ".png" if ctype == "image/png" else ".jpg"
        name = f"{len(manifest) + 1:03d}_" + "".join(c if c.isalnum() or c in "-_." else "_"
                                                        for c in t[5:].rsplit(".", 1)[0])[:80] + ext
        with open(os.path.join(a.out, name), "wb") as fh:
            fh.write(data)
        total += len(data)
        autor = meta.get("autor") or "autor desconocido"
        manifest.append({
            "archivo": name,
            "titulo_commons": t,
            "pagina": meta.get("pagina"),
            "url_descargada": url,
            "ancho_descargado": ii.get("thumbwidth") or ii.get("width"),
            "alto_descargado": ii.get("thumbheight") or ii.get("height"),
            "ancho_original": meta.get("ancho"), "alto_original": meta.get("alto"),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "autor": autor,
            "licencia": meta.get("licencia"),
            "licencia_url": meta.get("licencia_url"),
            "atribucion": f"«{t[5:]}», {autor}, {meta.get('licencia')}, vía Wikimedia Commons ({meta.get('pagina')})",
            "fecha_foto": meta.get("fecha"),
            "descripcion": meta.get("descripcion"),
            "camara_lat": meta.get("lat"), "camara_lon": meta.get("lon"),
            "camara_utm_25830": meta.get("utm"), "dist_centro_m": meta.get("dist_centro_m"),
            "categorias": meta.get("categorias_recorridas"),
        })
        print(f"{name}  {len(data) / 1e3:.0f} kB  (total {total / 1e6:.1f} MB)", flush=True)
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"fuente": "Wikimedia Commons", "miniatura_ancho_px": a.ancho,
                   "fecha_descarga": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "nota": "Miniaturas oficiales de Commons; la licencia y el autor son los del fichero original.",
                   "total_bytes": total, "fotos": manifest}, fh, ensure_ascii=False, indent=1)
    print(f"{len(manifest)} fotos, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
