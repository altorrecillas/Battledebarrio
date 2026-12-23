"""Textured rest-pose close-ups of the baked arms (look-dev check of the M_arms texture set).

    blender -b --factory-startup -P arms_texview.py -- [--views hand_d,hand_p,fing,cuff,sleeve,weave] [--samples 24]
                                                       [--team B]

Reads _build/arms/arms.blend (run build_arms.py first) and writes _build/arms/tex_<view>.png; with --team B it
swaps in the base colour of that colourway (arms_meta.json 'variants') and writes tex_b_<view>.png."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L
import bdb_arms as A
import bpy
from math import radians
from mathutils import Vector, Euler

args = L.script_args()


def opt(k, d):
    return args[args.index(k) + 1] if k in args else d


views = opt('--views', 'hand_d,hand_p,fing,cuff,sleeve').split(',')
samples = int(opt('--samples', 24))
L.reset_scene()
with bpy.data.libraries.load(A.ARMS_BLEND) as (src, dst):
    dst.objects = [n for n in src.objects if n in ('ArmR_rest',)]
for o in dst.objects:
    L.link(o)
team = opt('--team', '')
if team:
    import json
    meta = json.load(open(os.path.join(A.ARMS_DIR, 'arms_meta.json')))
    base = meta['variants'][team]['tex']['base'] if 'variants' in meta else meta['tex_variants'][team]['base']
    img = bpy.data.images.load(base)
    img.colorspace_settings.name = 'sRGB'
    for o in dst.objects:
        for sl in o.material_slots:
            for nd in sl.material.node_tree.nodes:
                if nd.type == 'TEX_IMAGE' and nd.image is not None and nd.image.colorspace_settings.name == 'sRGB':
                    nd.image = img
L.setup_cycles(samples=samples, denoise=True)
sun = bpy.data.objects.new('Key', bpy.data.lights.new('Key', 'SUN'))
sun.data.energy = 3.0
sun.data.angle = radians(3.0)
L.link(sun)
L.make_world('studio', rot_z=60, strength=0.8)
V = {
    'hand_d': ((0, 0.085, 0.0), (-0.05, -0.04, 0.19), 60),
    'hand_p': ((0, 0.080, -0.02), (0.05, -0.03, -0.19), 60),
    'fing': ((0.0, 0.135, 0.0), (-0.10, 0.07, 0.07), 70),
    'cuff': ((0, -0.080, 0.0), (-0.20, 0.06, 0.17), 60),
    'sleeve': ((0, -0.23, 0.0), (-0.30, 0.08, 0.24), 55),
    'weave': ((-0.03, -0.20, 0.03), (-0.07, 0.02, 0.06), 70),
}
for nm in views:
    tgt, off, lens = V[nm]
    sun.rotation_euler = Euler((radians(140 if nm == 'hand_p' else 50), radians(8), radians(-125)), 'XYZ')
    L.make_camera('Cam_' + nm, Vector(tgt) + Vector(off), tgt, lens=lens)
    L.render_still(os.path.join(A.ARMS_DIR, 'tex_%s%s.png' % (team.lower() + '_' if team else '', nm)), res=(1280, 720),
                   samples=samples)
