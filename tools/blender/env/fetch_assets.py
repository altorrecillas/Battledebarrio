#!/usr/bin/env python3
"""Download the CC0 source textures / HDRIs used by the environment-kit bakes.

Run with the system python (no Blender needed):
    python3 -I tools/blender/env/fetch_assets.py

Everything comes from Poly Haven (https://polyhaven.com, CC0). Files are cached
under tools/blender/env/_cache/ and never re-downloaded if present. A small
info.json per asset stores the real-world tile size (mm) used to scale the
box projections in lib/mats.py, plus the attribution data used in PROPS.md.
"""
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "_cache")
UA = {"User-Agent": "asset-pipeline/1.0"}

# id -> resolution
TEXTURES = {
    # metals
    "rusty_metal_02": "1k", "rust_coarse_01": "1k", "green_metal_rust": "1k",
    "rusty_painted_metal": "1k", "painted_metal_shutter": "1k", "rusted_shutter": "1k",
    "worn_shutter": "1k", "metal_plate": "1k", "rusty_metal_sheet": "1k",
    "blue_metal_plate": "1k", "metal_grate_rusty": "1k",
    # wood
    "weathered_planks": "1k", "old_planks_02": "1k", "wood_planks": "1k", "rough_wood": "1k",
    "wood_shutter": "1k", "plywood": "1k", "wood_table_worn": "1k", "brown_planks_03": "1k",
    # concrete / stone / plaster
    "concrete_floor_worn_001": "1k", "rough_concrete": "1k", "dirty_concrete": "1k",
    "painted_concrete": "1k", "concrete_wall_003": "1k", "large_sandstone_blocks": "2k",
    "old_sandstone_02": "1k", "seaworn_sandstone_brick": "1k", "worn_rock_natural_01": "1k",
    "white_stucco": "1k", "beige_wall_001": "1k", "granite_tile_03": "1k", "terrazzo_tiles": "1k",
    # ground (render stage only)
    "cobblestone_floor_04": "2k", "worn_asphalt": "2k", "asphalt_02": "2k",
    # bark
    "bark_brown_02": "1k", "bark_brown_01": "1k", "bark_willow": "1k",
    # fabric / leather
    "hessian_230": "1k", "rough_linen": "1k", "cotton_jersey": "1k", "denim_fabric": "1k",
    "gingham_check": "1k", "terry_cloth": "1k", "fabric_pattern_05": "1k",
    "fabric_pattern_07": "1k", "waffle_pique_cotton": "1k", "brown_leather": "1k",
}
MAPS = {"Diffuse": "diff", "Rough": "rough", "Displacement": "disp", "nor_gl": "nor_gl"}
HDRIS = {"venice_sunset": "2k", "quattro_canti": "2k"}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def download(url, dst):
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return False
    tmp = dst + ".part"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dst)
    return True


def main():
    os.makedirs(os.path.join(CACHE, "tex"), exist_ok=True)
    os.makedirs(os.path.join(CACHE, "hdri"), exist_ok=True)
    allinfo = get_json("https://api.polyhaven.com/assets?t=all")
    for tid, res in TEXTURES.items():
        d = os.path.join(CACHE, "tex", tid)
        os.makedirs(d, exist_ok=True)
        info_path = os.path.join(d, "info.json")
        files = get_json(f"https://api.polyhaven.com/files/{tid}")
        for key, short in MAPS.items():
            ent = files.get(key, {}).get(res, {}).get("jpg")
            if not ent:
                print("  (no", key, "for", tid, ")")
                continue
            dst = os.path.join(d, f"{tid}_{short}_{res}.jpg")
            if download(ent["url"], dst):
                print("downloaded", dst)
        meta = allinfo.get(tid, {})
        info = {"id": tid, "res": res, "dimensions_mm": meta.get("dimensions"),
                "authors": meta.get("authors"), "license": "CC0",
                "source": f"https://polyhaven.com/a/{tid}"}
        with open(info_path, "w") as f:
            json.dump(info, f, indent=1)
    for hid, res in HDRIS.items():
        files = get_json(f"https://api.polyhaven.com/files/{hid}")
        ent = files["hdri"][res]["hdr"]
        dst = os.path.join(CACHE, "hdri", f"{hid}_{res}.hdr")
        if download(ent["url"], dst):
            print("downloaded", dst)
        meta = allinfo.get(hid, {})
        with open(os.path.join(CACHE, "hdri", f"{hid}.json"), "w") as f:
            json.dump({"id": hid, "authors": meta.get("authors"), "license": "CC0",
                       "source": f"https://polyhaven.com/a/{hid}"}, f, indent=1)
    print("done")


if __name__ == "__main__":
    sys.exit(main())
