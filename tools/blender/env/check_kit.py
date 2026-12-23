#!/usr/bin/env python3
"""Consistency check of public/assets/env/props (system python, no Blender):

    python3 -I tools/blender/env/check_kit.py

* every GLB has a manifest entry and vice versa, sizes match
* GLB structure: root node == id, <id>_LOD0 present, COL present iff collider, WebP images only
* no ENV_FAST leftovers (texture_size < 512, or < 2048 for vehicles; >= 256 for plants with a leaf atlas)
* preview render exists in docs/renders/env/
Exit code 1 on any error.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PROPS = os.path.join(ROOT, "public", "assets", "env", "props")
RENDERS = os.path.join(ROOT, "docs", "renders", "env")
BIG = ("car_", "van_")          # 2048 atlases (trees: 1024 trunk atlas + 1024 leaf atlas)


def glb_images(path):
    """name -> PIL image of the embedded textures (needs Pillow with WebP)."""
    import io
    from PIL import Image
    b = open(path, "rb").read()
    clen = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + clen])
    off = 20 + clen
    blen = struct.unpack("<I", b[off:off + 4])[0]
    data = b[off + 8:off + 8 + blen]
    out = {}
    for im in j.get("images", []):
        bv = j["bufferViews"][im["bufferView"]]
        o = bv.get("byteOffset", 0)
        out[im.get("name", "?")] = Image.open(io.BytesIO(data[o:o + bv["byteLength"]])).convert("RGB")
    return out


def glb_json(path):
    with open(path, "rb") as f:
        head = f.read(20)
        magic, ver, length = struct.unpack("<III", head[:12])
        clen, ctype = struct.unpack("<II", head[12:20])
        if magic != 0x46546C67 or ctype != 0x4E4F534A:
            raise ValueError("not a GLB")
        if os.path.getsize(path) != length:
            raise ValueError("truncated GLB (%d != %d)" % (os.path.getsize(path), length))
        return json.loads(f.read(clen))


def main():
    man = json.load(open(os.path.join(PROPS, "props_manifest.json")))["props"]
    errs, warns = [], []
    files = sorted(f for f in os.listdir(PROPS) if f.endswith(".glb"))
    for f in files:
        pid = f[:-4]
        if pid not in man:
            errs.append("%s: no manifest entry" % f)
    for pid, e in man.items():
        path = os.path.join(PROPS, e.get("file", pid + ".glb"))
        if not os.path.exists(path):
            errs.append("%s: GLB missing" % pid)
            continue
        kb = round(os.path.getsize(path) / 1024)
        if abs(kb - e.get("sizeKB", -999)) > 2:
            warns.append("%s: sizeKB manifest %s vs file %s" % (pid, e.get("sizeKB"), kb))
        try:
            j = glb_json(path)
        except Exception as ex:  # noqa
            errs.append("%s: %s" % (pid, ex))
            continue
        names = [n.get("name") for n in j.get("nodes", [])]
        if pid not in names:
            errs.append("%s: root node missing" % pid)
        if pid + "_LOD0" not in names:
            errs.append("%s: LOD0 missing" % pid)
        if bool(e.get("collider")) != ("COL" in names):
            errs.append("%s: collider=%s but COL node %s" % (pid, e.get("collider"), "COL" in names))
        mimes = {i.get("mimeType") for i in j.get("images", [])}
        if mimes - {"image/webp"}:
            errs.append("%s: non-WebP images %s" % (pid, mimes))
        root = j["nodes"][names.index(pid)] if pid in names else {}
        ts = (root.get("extras") or {}).get("texture_size", 0)
        need = 2048 if pid.startswith(BIG) else 512
        if (root.get("extras") or {}).get("foliage"):
            need = 256      # plants: the look is the shared 1024 leaf atlas; the own bake is only stems/soil/pot
        if ts < need:
            errs.append("%s: texture_size %s < %s (ENV_FAST leftover?)" % (pid, ts, need))
        try:
            for iname, im in glb_images(path).items():
                if iname.endswith("_orm"):
                    px = list(im.resize((64, 64)).getdata())
                    ao = sum(p[0] for p in px) / len(px)
                    rough = sum(p[1] for p in px) / len(px)
                    if ao < 40 or rough < 15:
                        errs.append("%s: ORM looks like a failed bake (AO %.0f, rough %.0f /255)" % (pid, ao, rough))
        except ImportError:
            warns.append("Pillow not available: texture checks skipped")
        if not os.path.exists(os.path.join(RENDERS, pid + ".png")):
            warns.append("%s: no preview render" % pid)
    print("%d GLBs, %d manifest entries" % (len(files), len(man)))
    for w in warns:
        print("WARN", w)
    for e in errs:
        print("ERROR", e)
    print("OK" if not errs else "FAILED (%d errors)" % len(errs))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
