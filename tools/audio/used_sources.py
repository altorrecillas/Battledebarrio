"""Which downloaded sources end up in the bank.

Renders every variant of every sound in the published bank whose module reads recordings (no encoding),
with the source loader instrumented, and writes tools/audio/_build/used_sources.json:
  {source id: {"files": [...], "sounds": [...]}}
Used to keep the source table of docs/assets/AUDIO.md and docs/CREDITS.md honest.
Usage (repo root): tools/audio/.venv/bin/python -I tools/audio/used_sources.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from lib import rec  # noqa: E402
from lib.dsp import rng_for  # noqa: E402
from lib.registry import SOUNDS  # noqa: E402

CACHE = os.path.join(HERE, "_cache")
USED = {}
CURRENT = [None]
_orig = rec._load


def _load(p):
    rel = os.path.relpath(p, CACHE).split(os.sep)
    if CURRENT[0]:
        e = USED.setdefault(rel[0], {"files": set(), "sounds": set()})
        e["files"].add(rel[-1])  # basename only (some archive folders carry product names)
        e["sounds"].add(CURRENT[0])
    return _orig(p)


rec._load = _load

import build  # noqa: E402

build.load_modules()
# any module that reads recordings, not only gen.rec_*: gen.verbena and gen.barrio mix them with synthesis. The loader says which sounds do.
# Only what is really published counts.
BANK = json.load(open(os.path.join(HERE, "..", "..", "public", "assets", "audio", "manifest.json")))["sounds"]
READS = {k: m for k, m in list(sys.modules.items()) if k.startswith("gen.") and (getattr(m, "rec", None) is rec or hasattr(m, "_src"))}
names = sorted(n for n, s in SOUNDS.items() if s["module"] in READS and n in BANK)
caches = [o for m in READS.values() for o in vars(m).values() if callable(getattr(o, "cache_clear", None))]
for n in names:
    CURRENT[0] = n
    for c in caches:  # per-module source caches would hide later users of the same file
        c.cache_clear()
    for v in range(SOUNDS[n]["variants"]):
        SOUNDS[n]["fn"](rng_for(n, v), v)
CURRENT[0] = None

out = {k: {"files": sorted(v["files"]), "sounds": sorted(v["sounds"])} for k, v in sorted(USED.items())}
os.makedirs(os.path.join(HERE, "_build"), exist_ok=True)
with open(os.path.join(HERE, "_build", "used_sources.json"), "w") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
print(f"{len(names)} recorded sounds, {len(out)} sources used")
lock = json.load(open(os.path.join(HERE, "sources.lock.json")))
unused = sorted(set(lock) - set(out))
print("downloaded but unused:", len(unused), " ".join(unused))
