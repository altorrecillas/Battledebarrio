"""
arms_preview.py - fast pose look-dev for the first-person arms.

    blender -b --factory-startup -P arms_preview.py -- <wid> [--samples 24] [--views fp,rl,rr,lh,top]

Imports public/assets/weapons/<wid>.glb (weapon only or with arms - existing arms are discarded),
poses the arms with <wid>.py's ARM_POSE through bdb_arms.attach_arms() and renders quick views
to _build/<wid>/pose_<view>.png. Nothing is exported.
"""
import os
import sys
import importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from math import radians
from mathutils import Vector, Euler
import bdb_lib as L
import bdb_arms as A

ARGS = L.script_args()
WID = ARGS[0]
SAMPLES = int(ARGS[ARGS.index('--samples') + 1]) if '--samples' in ARGS else 24
VIEWS = (ARGS[ARGS.index('--views') + 1] if '--views' in ARGS else 'fp,rl,rr,lh,top').split(',')

mod = importlib.import_module(WID)
pose = mod.arm_pose() if hasattr(mod, 'arm_pose') else mod.ARM_POSE
L.reset_scene()
bpy.ops.import_scene.gltf(filepath=os.path.join(L.OUT_DIR, WID + '.glb'))
for n in ('Arm_R', 'Arm_L', 'Arms'):
    if n in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
objs = {o.name: o for o in bpy.data.objects if o.type == 'MESH'}
pts = {n: bpy.data.objects[n].matrix_world.translation.copy() for n in ('Muzzle', 'ADS', 'Eject', 'LeftHand')
       if n in bpy.data.objects}
arms = A.attach_arms(WID, objs, pts, pose, flat=False)
root = bpy.data.objects[WID]
L.parent_keep(arms, root)
sc = L.setup_cycles(samples=SAMPLES, denoise=True)
sc.render.resolution_x, sc.render.resolution_y = 960, 540
out = os.path.join(L.BUILD, WID)
os.makedirs(out, exist_ok=True)
meta = {}
mp = os.path.join(out, 'meta.json')
if os.path.exists(mp):
    import json
    meta = json.load(open(mp))
fp = meta.get('render', {}).get('fp', {'offset': [0.105, -0.135, 0.255], 'rot': [1.5, -2.0, -3.0], 'fov': 55,
                                       'env_rot': 200})
if '--fp' in ARGS:
    v = [float(x) for x in ARGS[ARGS.index('--fp') + 1].split(',')]
    fp = dict(fp, offset=v[:3], rot=v[3:6])
lh = pts.get('LeftHand', Vector((0, 0.3, 0.07)))
views = {
    'rl': (Vector((0.0, 0.035, 0.020)), Vector((-0.24, 0.02, 0.06)), 50),
    'rr': (Vector((0.0, 0.020, 0.000)), Vector((0.22, -0.16, 0.06)), 50),
    'lh': (lh + Vector((0, 0, -0.02)), Vector((-0.24, -0.10, -0.07)), 50),
    'lhr': (lh + Vector((0, 0, -0.02)), Vector((0.22, -0.05, -0.08)), 50),
    'top': (Vector((0.0, 0.16, 0.03)), Vector((-0.10, -0.25, 0.42)), 35),
    'rt': (Vector((0.0, 0.010, 0.030)), Vector((-0.17, -0.15, 0.13)), 50),
    'lb': (lh + Vector((0, 0, -0.03)), Vector((-0.13, -0.17, -0.19)), 50),
}
for v in VIEWS:
    if v == 'fp':
        L.make_world('street', rot_z=fp.get('env_rot', 0), strength=fp.get('env_strength', 1.0), show_env=True)
        off = fp['offset']
        rot = fp['rot']
        root.location = (off[0], off[2], off[1])
        root.rotation_euler = Euler([radians(a) for a in rot], 'XYZ')
        cam = L.make_camera('CamFP', (0, 0, 0), (0, 1, 0), fov_v=fp.get('fov', 55))
        cam.rotation_euler = Euler((radians(90 + fp.get('cam_pitch', 0)), 0, 0), 'XYZ')
        L.render_still(os.path.join(out, 'pose_fp.png'), res=(960, 540), samples=SAMPLES)
        root.location = (0, 0, 0)
        root.rotation_euler = (0, 0, 0)
    elif v in views:
        tgt, offv, lens = views[v]
        L.make_world('studio', rot_z=60)
        L.make_camera('Cam_' + v, tgt + offv, tgt, lens=lens)
        L.render_still(os.path.join(out, 'pose_%s.png' % v), res=(960, 540), samples=SAMPLES)
