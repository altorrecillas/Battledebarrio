"""Rewrites the source list of docs/assets/AUDIO.md (between the SOURCES markers).

Reads sources.py (what was requested and why), sources.lock.json (what was downloaded, sha256, licence proof) and
_build/used_sources.json (which sounds of the bank use each source; run used_sources.py first).
Usage (repo root): tools/audio/.venv/bin/python -I tools/audio/sources_table.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sources as S  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DOC = os.path.join(ROOT, "docs", "assets", "AUDIO.md")
LOCK = json.load(open(os.path.join(HERE, "sources.lock.json")))
USED = json.load(open(os.path.join(HERE, "_build", "used_sources.json")))


def sounds(names, cap=4):
    """Compact list of game sound names: families with many members collapse to `family.*`."""
    fam = {}
    for n in names:
        fam.setdefault(n.split(".")[0], []).append(n)
    out = []
    for f, ns in sorted(fam.items()):
        out += [f"`{f}.*` ({len(ns)})"] if len(ns) > cap else [f"`{n}`" for n in sorted(ns)]
    return ", ".join(out)


def table():
    dates = sorted({v.get("checked") for v in LOCK.values() if v.get("checked")})
    nbytes = sum(sum(v["bytes"].values()) if isinstance(v.get("bytes"), dict) else v.get("bytes", 0) for v in LOCK.values())
    ok = all(v.get("license_ok") for v in LOCK.values())
    out = [
        f"{len(LOCK)} fuentes descargadas ({nbytes / 1e6:.0f} MB, solo en `tools/audio/_cache/`, no se distribuyen); "
        f"**{len(USED)} usadas** en el banco. Licencia comprobada archivo por archivo al descargar "
        f"({', '.join(dates)}): {'todas CC0 1.0' if ok else 'HAY FUENTES SIN VERIFICAR'}. "
        "Huella sha256, tamaño y prueba de licencia de cada una: `tools/audio/sources.lock.json`.",
        "",
        "#### Paquetes y archivos sueltos",
        "",
        "| fuente | autor | licencia y prueba | uso en el banco |",
        "|---|---|---|---|",
    ]
    for pid, p in S.PACKS.items():
        lk = LOCK.get(pid, {})
        u = USED.get(pid)
        use = (p.get("use", "") + " — " + sounds(u["sounds"])) if u else "descargado, **no usado**"
        ev = "; ".join(p.get("evidence", []))
        out.append(f"| [{p['title']}]({p['page']}) | {p['author']} | {lk.get('license', p['license'])}: {ev} | {use} |")
    out += [
        "",
        "#### BigSoundBank — Joseph Sardin",
        "",
        f"Licencia CC0 1.0 ({S.BSB_LICENSE_URL}; el JSON-LD de cada página enlaza esa licencia y la FAQ la declara "
        "«CC0, equivalente a dominio público»). Se bajó el archivo sin pérdidas que publica cada página (FLAC; si el "
        "FLAC del servidor estaba roto, el WAV de la misma página).",
        "",
        "| id | título original | sonidos del juego |",
        "|---|---|---|",
    ]
    unused = []
    for sid, path, title in sorted(S.BSB):
        pid = f"bsb_{sid}"
        u = USED.get(pid)
        if not u:
            unused.append(sid)
            continue
        out.append(f"| [{sid}]({S.BSB_BASE}{path}) | {title} | {sounds(u['sounds'])} |")
    out += ["", f"Descargados y no usados (BigSoundBank): {', '.join(unused) if unused else 'ninguno'}.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    doc = open(DOC).read()
    a, b = "<!-- SOURCES:BEGIN -->", "<!-- SOURCES:END -->"
    i, j = doc.index(a) + len(a), doc.index(b)
    open(DOC, "w").write(doc[:i] + "\n" + table() + "\n" + doc[j:])
    print("updated", DOC)
