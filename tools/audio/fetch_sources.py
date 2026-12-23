#!/usr/bin/env python3
"""Descarga y verifica las fuentes grabadas (CC0) declaradas en sources.py.

  python3 -I tools/audio/fetch_sources.py            # todo lo que falte
  python3 -I tools/audio/fetch_sources.py --check    # solo verifica hashes/licencias ya descargados
  python3 -I tools/audio/fetch_sources.py --only oga_ffsl bsb_1361

Reglas que cumple:
  * cada archivo o zip va a su propio directorio vacío: tools/audio/_cache/<id>/ (los comprimidos se extraen en
    <id>/x/ con 7z/unzip; no se ejecuta nada de lo descargado);
  * solo enlaces públicos sin cuenta: para BigSoundBank se usa el `contentUrl` que la propia página publica en su
    JSON-LD (nunca el formulario de descarga con contador anti-bot);
  * licencia verificada por archivo (página oficial / License.txt del paquete) y guardada en sources.lock.json;
  * educado con los servidores: 1 petición por segundo como máximo.
Ejecutar con `python3 -I` (lee contenido descargado).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "_cache")
LOCK = os.path.join(HERE, "sources.lock.json")
sys.path.insert(0, HERE)
import sources as S  # noqa: E402  (nuestro propio archivo de datos, no algo descargado)

UA = "asset-pipeline/1.0"
_last = [0.0]


def polite():
    dt = time.time() - _last[0]
    if dt < 1.0:
        time.sleep(1.0 - dt)
    _last[0] = time.time()


def get_text(url):
    polite()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def download(url, dst, max_bytes=400_000_000):
    polite()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    tmp = dst + ".part"
    n = 0
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as fh:
        final = r.geturl()
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            n += len(b)
            if n > max_bytes:
                raise RuntimeError("demasiado grande")
            fh.write(b)
    os.replace(tmp, dst)
    return final, n


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fresh_dir(d):
    """El directorio de cada descarga debe existir vacío antes de bajar nada."""
    if os.path.isdir(d) and os.listdir(d):
        raise RuntimeError(f"{d} no está vacío (bórralo a mano si quieres volver a bajarlo)")
    os.makedirs(d, exist_ok=True)


def oga_license(page):
    t = get_text(page)
    t = re.sub(r"<script.*?</script>", "", t, flags=re.S)
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)))
    m = re.search(r"License\(s\):\s+(.*?)\s+(Collections|Favorites|Preview|Attribution|Copyright)", t)
    lic = m.group(1).strip() if m else "?"
    return lic


def extract(archive, outdir):
    os.makedirs(outdir, exist_ok=True)
    if archive.lower().endswith(".zip"):
        subprocess.run(["unzip", "-q", "-o", archive, "-d", outdir], check=True)
    else:
        subprocess.run(["7z", "x", "-y", f"-o{outdir}", archive], check=True, stdout=subprocess.DEVNULL)


def kenney_url(spec):
    hexid = spec["kenney"].encode().hex()
    j = json.loads(get_text(f"https://kenney.nl/download-link/{hexid}"))
    u = j.get("url") or ""
    if not u.startswith("https://kenney.nl/"):
        raise RuntimeError(f"url de Kenney inesperada: {u!r}")
    return u


def fetch_pack(pid, spec, lock, check_only):
    d = os.path.join(CACHE, pid)
    names = spec.get("files") or [spec["file"]]
    # un directorio vacío por archivo: <id>/<archivo> o, en paquetes de varios sueltos, <id>/<nombre>/<archivo>
    rel = {f: (f if spec["kind"] != "files" else os.path.join(os.path.splitext(f)[0], f)) for f in names}
    entry = lock.get(pid, {})
    missing = [f for f in names if not os.path.exists(os.path.join(d, rel[f]))]
    if missing:
        if check_only:
            print(f"FALTA {pid}: {missing}")
            return
        if spec["kind"] != "files":
            fresh_dir(d)
        else:
            os.makedirs(d, exist_ok=True)
        for f in missing:
            if spec.get("resolve") == "kenney":
                url = kenney_url(spec)
            elif spec["kind"] == "files":
                url = spec["url"] + urllib.parse.quote(f)
                fresh_dir(os.path.dirname(os.path.join(d, rel[f])))
            else:
                url = spec["url"]
            final, n = download(url, os.path.join(d, rel[f]))
            print(f"  {pid}/{rel[f]}: {n} B <- {final}")
    files = [rel[f] for f in names]
    hashes = {f: sha256(os.path.join(d, f)) for f in files}
    sizes = {f: os.path.getsize(os.path.join(d, f)) for f in files}
    if entry.get("sha256") and entry["sha256"] != hashes:
        print(f"AVISO {pid}: el hash no coincide con el lock (¿nueva versión en origen?)")
    if spec["kind"] == "archive" and not os.path.isdir(os.path.join(d, "x")):
        extract(os.path.join(d, files[0]), os.path.join(d, "x"))
    # licencia
    lc = spec["license_check"]
    if lc[0] == "oga":
        lic = entry.get("license_seen") if check_only and entry.get("license_seen") else oga_license(lc[1])
        ok = lic.strip() == "CC0"
        seen = lic
    else:
        p = os.path.join(d, lc[1])
        txt = open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""
        ok = lc[2] in txt
        seen = lc[2] if ok else "?"
    lock[pid] = dict(kind=spec["kind"], files=files, sha256=hashes, bytes=sizes, page=spec["page"],
                     url=spec.get("url"), author=spec["author"], license=spec["license"], license_seen=seen,
                     license_ok=ok, checked=time.strftime("%Y-%m-%d"))
    print(f"{'OK ' if ok else 'MAL'} {pid:28s} licencia: {seen}")


def bsb_meta(href):
    page = S.BSB_BASE + href
    h = get_text(page)
    meta = None
    faq_cc0 = False
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        if d.get("@type") == "AudioObject":
            meta = d
        if d.get("@type") == "FAQPage" and "CC0" in json.dumps(d):
            faq_cc0 = True
    if not meta:
        raise RuntimeError("sin JSON-LD AudioObject")
    enc = {e.get("encodingFormat"): e.get("contentUrl") for e in meta.get("encoding", [])}
    urls = []
    for fmt in ("audio/flac", "audio/wav", "audio/aiff", "audio/ogg", "audio/mpeg"):
        u = enc.get(fmt)
        if u and u.startswith(S.BSB_BASE + "/UPLOAD/"):
            urls.append(u)
    lic_ok = meta.get("license") == S.BSB_LICENSE_URL and faq_cc0
    author = (meta.get("author") or {}).get("name", "?")
    return page, urls, lic_ok, author, meta.get("name", "")


def valid_audio(p):
    """Decodifica el archivo entero con las herramientas del sistema (algunos FLAC del servidor están rotos)."""
    ext = p.lower().rsplit(".", 1)[-1]
    if ext == "flac":
        cmd = ["flac", "-t", "-s", p]
    elif ext == "ogg":
        cmd = ["oggdec", "-Q", "-o", "/dev/null", p]
    else:
        cmd = ["sox", p, "-n", "stat"]
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0


def fetch_bsb(sid, href, title, lock, check_only):
    pid = f"bsb_{sid}"
    d = os.path.join(CACHE, pid)
    entry = lock.get(pid, {})
    existing = [f for f in os.listdir(d)] if os.path.isdir(d) else []
    existing = [f for f in existing if not f.endswith(".part")]
    if existing and entry.get("license_ok") and entry.get("decodes"):
        f = existing[0]
        h = sha256(os.path.join(d, f))
        if h != entry.get("sha256"):
            print(f"AVISO {pid}: hash distinto al del lock")
        return
    if existing and entry.get("license_ok") and valid_audio(os.path.join(d, existing[0])):
        entry["decodes"] = True
        return
    if check_only:
        print(f"FALTA {pid}")
        return
    page, urls, lic_ok, author, name = bsb_meta(href)
    if not lic_ok:
        print(f"MAL {pid}: licencia no verificada en {page}; no se descarga")
        lock[pid] = dict(page=page, license_ok=False, checked=time.strftime("%Y-%m-%d"))
        return
    if not urls:
        print(f"MAL {pid}: la página no publica enlace directo")
        return
    for url in urls:
        if os.path.isdir(d):
            shutil.rmtree(d)  # solo nuestro propio directorio de esta fuente
        fresh_dir(d)
        fname = os.path.basename(urllib.parse.urlparse(url).path)
        dst = os.path.join(d, fname)
        final, n = download(url, dst)
        if urllib.parse.urlparse(final).path != urllib.parse.urlparse(url).path:
            os.remove(dst)
            print(f"  {pid}: {fname} redirige ({final}); se prueba otro formato")
            continue
        if not valid_audio(dst):
            os.remove(dst)
            print(f"  {pid}: {fname} no decodifica (archivo roto en origen); se prueba otro formato")
            continue
        lock[pid] = dict(kind="file", files=[fname], sha256=sha256(dst), bytes=n, page=page, url=url,
                         title=title, author=author, license="CC0 1.0 (BigSoundBank: CC0 / WTFPL / dominio público)",
                         license_seen=f"JSON-LD license={S.BSB_LICENSE_URL} + FAQ CC0", license_ok=True, decodes=True,
                         checked=time.strftime("%Y-%m-%d"))
        print(f"OK  {pid:10s} {n:9d} B {fname:10s} {author:14s} {title}")
        return
    print(f"MAL {pid}: ningún formato decodifica")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else {}
    try:
        for pid, spec in S.PACKS.items():
            if a.only and pid not in a.only:
                continue
            try:
                fetch_pack(pid, spec, lock, a.check)
            except Exception as e:
                print(f"ERROR {pid}: {e}")
        for sid, href, title in S.BSB:
            pid = f"bsb_{sid}"
            if a.only and pid not in a.only and "bsb" not in a.only:
                continue
            try:
                fetch_bsb(sid, href, title, lock, a.check)
            except Exception as e:
                print(f"ERROR {pid}: {e}")
    finally:
        with open(LOCK, "w") as fh:
            json.dump(dict(sorted(lock.items())), fh, indent=1, ensure_ascii=False)
    bad = [k for k, v in lock.items() if not v.get("license_ok")]
    tot = sum(sum(v["bytes"].values()) if isinstance(v.get("bytes"), dict) else v.get("bytes", 0) for v in lock.values())
    print(f"{len(lock)} fuentes en el lock, {tot / 1e6:.1f} MB descargados; sin licencia verificada: {bad or 'ninguna'}")


if __name__ == "__main__":
    main()
