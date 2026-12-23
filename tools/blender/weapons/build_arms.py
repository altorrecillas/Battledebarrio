"""
build_arms.py - builds the shared first-person arms asset (rigged rest pose + textures) and puts it in the weapons.

    bash gpu.sh blender -P tools/blender/weapons/build_arms.py -- [--quick] [--preview] [--sim] [--bake]
                                                                  [--swap [wid,wid...]] [--no-publish] [--to folder]

Output: _build/arms/arms.blend (+ tex/arms_base|b_base|normal|orm.png and hi/, the simulation and its poses),
public/assets/weapons/arms.glb and arms_b.glb. The cloth simulation and the bake of the hardware (watch, buckle) are reused
if they exist; --sim and --bake redo them. --swap replaces ONLY the arm meshes of the weapon GLBs (all of them if no ids
are given) with the stored poses (hi/poses.json): the weapon bodies are not baked again and keep their bytes.
Weapon scripts append the asset through bdb_arms.attach_arms(), which bakes the pose of that weapon and stores it.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L
import bdb_arms as A

ARGS = L.script_args()


def value(k, d=None):
    i = ARGS.index(k) + 1
    return ARGS[i] if i < len(ARGS) and not ARGS[i].startswith('--') else d


if __name__ == '__main__':
    swap = None if '--swap' not in ARGS else value('--swap').split(',') if value('--swap') else []
    A.build_arms_asset(quick='--quick' in ARGS, preview='--preview' in ARGS, sim='--sim' in ARGS, bake='--bake' in ARGS,
                       swap=swap, publish='--no-publish' not in ARGS, out=value('--to') if '--to' in ARGS else None)
