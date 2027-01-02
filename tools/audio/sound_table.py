"""Rewrites the sound list of docs/assets/AUDIO.md (between the SOUNDS markers) from manifest.json."""
import json
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOC = os.path.join(ROOT, "docs", "assets", "AUDIO.md")
MAN = os.path.join(ROOT, "public", "assets", "audio", "manifest.json")
ORDER = ["weapons", "mechanics", "footsteps", "impacts", "explosions", "ui", "player", "music", "ambience"]
TITLES = {
    "weapons": "Disparos", "mechanics": "Mecánica de armas, casquillos, granada, cuchillo", "footsteps": "Movimiento",
    "impacts": "Impactos y balas", "explosions": "Explosiones y rachas", "ui": "Interfaz, feedback y rachas",
    "player": "Jugador", "music": "Música", "ambience": "Ambiente",
}
FALLBACK = {
    "casing.rifle": "rifle brass bouncing on concrete (fallback sequence)", "casing.sniper": "big brass bouncing",
    "halcon_sr.bolt_close": "bolt forward + lock", "halcon_sr.bolt_open": "bolt lift + pull back",
    "ui.back": "menu back", "ui.click": "menu click", "ui.close": "panel close", "ui.confirm": "confirm / play",
    "ui.countdown": "last-10-seconds tick", "ui.countdown_final": "last-3-seconds tick", "ui.error": "not allowed",
    "ui.hover": "button hover", "ui.open": "panel open", "ui.slider": "slider step", "ui.toggle": "checkbox toggle",
}


def origins():
    """name -> 'rec' (built from CC0 recordings, gen/rec_*.py) | 'syn' (synthesis). Needs the build venv."""
    try:
        import sys

        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import build
        from lib.registry import SOUNDS

        build.load_modules()
        used = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build", "used_sources.json")  # used_sources.py
        rec = {n for u in json.load(open(used)).values() for n in u["sounds"]} if os.path.exists(used) else set()
        return {k: ("rec" if v["module"].startswith("gen.rec_") or k in rec else "syn") for k, v in SOUNDS.items()}
    except Exception as e:  # plain python without numpy: no origin column
        print("origin column skipped:", e)
        return {}


def table():
    m = json.load(open(MAN))
    S = m["sounds"]
    O = origins()
    nrec = sum(1 for k in S if O.get(k) == "rec")
    cats = {}
    for k, v in S.items():
        cats.setdefault(v["cat"], []).append(k)
    files = sum(len(v["files"]) for v in S.values())
    out = [f"{len(S)} sonidos, {files} archivos OGG Vorbis (48 kHz), {m['totalBytes'] / 1048576:.2f} MiB en total"
           + (f"; {nrec} hechos a partir de grabaciones CC0 (origen **grab.**), el resto síntesis propia (**sint.**)."
              if O else "."), ""]
    for c in ORDER + [c for c in cats if c not in ORDER]:
        if c not in cats:
            continue
        out += [f"### {TITLES.get(c, c)} (`public/assets/audio/{c}/`)", "",
                "| nombre | origen | var. | duración | canales | descripción / alias |", "|---|---|---|---|---|---|"]
        for k in sorted(cats[c]):
            v = S[k]
            d = v["dur"]
            dur = f"{min(d):.2f} s" if min(d) == max(d) else f"{min(d):.2f}–{max(d):.2f} s"
            if v["loop"]:
                dur += " (bucle)"
            al = ", ".join(f"`{a}`" for a in v.get("aliases", []))
            desc = v.get("desc") or FALLBACK.get(k, "")
            org = {"rec": "grab.", "syn": "sint."}.get(O.get(k), "")
            out.append(f"| `{k}` | {org} | {len(v['files'])} | {dur} | {'estéreo' if v['ch'] == 2 else 'mono'} | {desc}{(' — alias ' + al) if al else ''} |")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    doc = open(DOC).read()
    a, b = "<!-- SOUNDS:BEGIN -->", "<!-- SOUNDS:END -->"
    i, j = doc.index(a) + len(a), doc.index(b)
    open(DOC, "w").write(doc[:i] + "\n" + table() + "\n" + doc[j:])
    print("updated", DOC)
