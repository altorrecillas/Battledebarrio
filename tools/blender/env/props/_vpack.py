#!/usr/bin/env python3
"""Pack the geometry of published vehicle GLBs and refresh the size of their manifest entries (system python + node,
no Blender):

    python3 -I tools/blender/env/props/_vpack.py car_hatch_01 [more ids...]

Run it AFTER build.py has exported and rendered the prop: the kit preview render re-imports the GLB in Blender and
should read the plain file. Packing = EXT_meshopt_compression on every mesh (see _vpack.mjs; the game loader and the
map GLB already use that extension); textures stay embedded WebP, node names / extras / materials do not change.
Packing a file twice is a no-op. Only the entries of the ids given are touched, under the kit's manifest lock.
"""
import fcntl
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(ENV, "..", "..", ".."))
PROPS = os.path.join(ROOT, "public", "assets", "env", "props")
MANIFEST = os.path.join(PROPS, "props_manifest.json")
NODE = shutil.which("node") or "/media/alejandro/WDBLACK4T/GavaNite/tools/node/bin/node"


def pack(pid):
    path = os.path.join(PROPS, pid + ".glb")
    if not os.path.exists(path):
        raise SystemExit("no such prop: " + pid)
    r = subprocess.run([NODE, os.path.join(HERE, "_vpack.mjs"), path, path], capture_output=True, text=True, cwd=ROOT)
    sys.stdout.write(r.stdout)
    if r.returncode:
        sys.stderr.write(r.stderr)
        raise SystemExit("pack failed: " + pid)
    return int(round(os.path.getsize(path) / 1024))


def set_size(sizes):
    lock = os.path.join(ENV, "_work", "manifest.lock")
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    with open(lock, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        data = json.load(open(MANIFEST))
        for pid, kb in sizes.items():
            e = data["props"].get(pid)
            if e is None:
                print("WARN no manifest entry for", pid)
                continue
            e["sizeKB"] = kb
            e["meshopt"] = True
        tmp = MANIFEST + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, MANIFEST)
        fcntl.flock(lf, fcntl.LOCK_UN)


if __name__ == "__main__":
    ids = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not ids:
        raise SystemExit(__doc__)
    set_size({pid: pack(pid) for pid in ids})
