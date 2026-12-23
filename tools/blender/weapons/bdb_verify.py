"""
bdb_verify.py - verify an exported weapon GLB in a *fresh* Blender session, update the
manifest and render the preview images from the re-imported file.

    blender -b --factory-startup -P bdb_verify.py -- <weapon_id> [--views side,34,fp,ads,arms] [--quick]

Checks (from the raw glTF JSON and from the re-import):
  * root node named <id>, required child nodes present (Muzzle, ADS, Eject, LeftHand, ...)
  * axes: Muzzle.z < ADS.z (barrel toward -Z), Muzzle.y > Mag.y, Eject on +X, etc.
  * triangle counts (weapon / arms), file size, texture formats (expects image/webp)
  * sight alignment: reticle / front-sight centre vs the ADS ray (mm)
Writes: public/assets/weapons/weapons_manifest.json (entry <id>) and docs/renders/weapons/<id>_*.png
"""
import bpy, sys, os, json, math
from math import radians, degrees
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L

args = L.script_args()
WID = args[0]
VIEWS = []
if '--views' in args:
    v = args[args.index('--views') + 1]
    VIEWS = [x for x in v.split(',') if x]
QUICK = '--quick' in args

GLB = os.path.join(L.OUT_DIR, WID + '.glb')
META = os.path.join(L.BUILD, WID, 'meta.json')
meta = json.load(open(META)) if os.path.exists(META) else {}

L.reset_scene()

# ---------------------------------------------------------------- raw glTF checks
js = L.read_glb_json(GLB)
nodes = js['nodes']
names = [n.get('name', '') for n in nodes]
scene_roots = js['scenes'][js.get('scene', 0)]['nodes']
problems = []
root_ids = [i for i in scene_roots]
if len(root_ids) != 1 or nodes[root_ids[0]].get('name') != WID:
    problems.append('scene root must be single node named %s (got %s)' % (WID, [names[i] for i in root_ids]))
root = nodes[root_ids[0]]
for k in ('translation', 'rotation', 'scale'):
    if k in root:
        val = root[k]
        ident = {'translation': [0, 0, 0], 'rotation': [0, 0, 0, 1], 'scale': [1, 1, 1]}[k]
        if max(abs(a - b) for a, b in zip(val, ident)) > 1e-5:
            problems.append('root %s not identity: %s' % (k, val))


def world_pos(idx):
    """Compose node translations/rotations from root down (glTF space)."""
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get('children', []):
            parent[c] = i
    chain = []
    j = idx
    while j is not None:
        chain.append(j)
        j = parent.get(j)
    M = Matrix.Identity(4)
    for j in reversed(chain):
        n = nodes[j]
        t = Vector(n.get('translation', [0, 0, 0]))
        q = n.get('rotation', [0, 0, 0, 1])
        from mathutils import Quaternion
        R = Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()
        s = n.get('scale', [1, 1, 1])
        M = M @ Matrix.Translation(t) @ R @ Matrix.Diagonal((*s, 1))
    return M


pos = {}
mats = {}
for i, n in enumerate(nodes):
    M = world_pos(i)
    pos[n.get('name')] = [round(x, 5) for x in M.translation]
    mats[n.get('name')] = M

required = meta.get('required_nodes', ['Muzzle', 'ADS', 'Eject', 'LeftHand', 'Body', 'Arms', 'Arm_R', 'Arm_L'])
for r in required:
    if r not in names:
        problems.append('missing node ' + r)

# axes sanity (glTF space: forward -Z, up +Y, right +X)
if 'Muzzle' in pos and 'ADS' in pos:
    if not pos['Muzzle'][2] < pos['ADS'][2]:
        problems.append('Muzzle should be at more negative Z than ADS')
    if not pos['ADS'][1] > 0:
        problems.append('ADS should be above the grip origin (+Y)')
if 'Eject' in pos:
    if not pos['Eject'][0] > 0:
        problems.append('Eject should be on +X side')
    ex = mats['Eject'].to_3x3() @ Vector((1, 0, 0))
    if ex.x < 0.7:
        problems.append('Eject local +X should point to +X (got %s)' % list(ex))


# triangle counts per mesh
def prim_tris(p):
    if 'indices' in p:
        return js['accessors'][p['indices']]['count'] // 3
    return js['accessors'][p['attributes']['POSITION']]['count'] // 3


mesh_tris = {}
for i, n in enumerate(nodes):
    if 'mesh' in n:
        m = js['meshes'][n['mesh']]
        mesh_tris[n['name']] = sum(prim_tris(p) for p in m['primitives'])
VARIANTS = set(meta.get('arm_variants', []))          # alternative arm meshes shown instead of one arm (Arm_R_Bolt)
arm_names = [k for k in mesh_tris if k.startswith('Arm_') and k not in VARIANTS]
var_names = [k for k in mesh_tris if k in VARIANTS]
tris_arms = sum(mesh_tris[k] for k in arm_names)
tris_var = sum(mesh_tris[k] for k in var_names)
tris_total = sum(mesh_tris.values())
tris_weapon = tris_total - tris_arms - tris_var

images = [(im.get('name'), im.get('mimeType')) for im in js.get('images', [])]
for nm, mt in images:
    if mt != 'image/webp':
        problems.append('image %s is %s (expected webp)' % (nm, mt))
size_kb = os.path.getsize(GLB) / 1024.0

mat_info = []
for m in js.get('materials', []):
    mat_info.append({'name': m.get('name'), 'alphaMode': m.get('alphaMode', 'OPAQUE'),
                     'emissive': m.get('emissiveFactor'),
                     'ext': list(m.get('extensions', {}).keys())})

# ---------------------------------------------------------------- re-import
bpy.ops.import_scene.gltf(filepath=GLB)
objs = {o.name: o for o in bpy.data.objects}
for r in required:
    if r not in objs:
        problems.append('re-import: object %s missing' % r)
# Blender-space checks after re-import (barrel +Y)
if 'Muzzle' in objs and 'ADS' in objs:
    mz = objs['Muzzle'].matrix_world.translation
    ad = objs['ADS'].matrix_world.translation
    if not mz.y > ad.y:
        problems.append('re-import: muzzle not along +Y in Blender space')

# sight alignment: reticle / sight centre relative to ADS ray (+Y in Blender)
align = {}
if 'ADS' in objs:
    ad = objs['ADS'].matrix_world.translation
    for key in meta.get('sight_objects', ['Reticle']):
        if key in objs and objs[key].type == 'MESH':
            o = objs[key]
            cs = [o.matrix_world @ v.co for v in o.data.vertices]
            c = sum(cs, Vector()) / len(cs)
            mn = Vector((min(v.x for v in cs), min(v.y for v in cs), min(v.z for v in cs)))
            mxv = Vector((max(v.x for v in cs), max(v.y for v in cs), max(v.z for v in cs)))
            cc = (mn + mxv) / 2
            align[key] = {'dx_mm': round((cc.x - ad.x) * 1000, 3), 'dz_mm': round((cc.z - ad.z) * 1000, 3),
                          'dist_mm': round((cc.y - ad.y) * 1000, 1)}
    for key, tgt in meta.get('sight_points', {}).items():
        p = Vector(tgt)
        align[key] = {'dx_mm': round((p.x - ad.x) * 1000, 3), 'dz_mm': round((p.z - ad.z) * 1000, 3)}

L.log('nodes:', names)
L.log('positions (glTF space):', json.dumps({k: pos[k] for k in pos if k in
                                               ('Muzzle', 'ADS', 'Eject', 'LeftHand', 'Mag', 'Bolt', 'Trigger',
                                                'Pump', 'Arm_L', 'Arm_R')}))
L.log('tris total %d weapon %d arms %d%s  size %.1f KB' % (
    tris_total, tris_weapon, tris_arms, ('  arm variants %d %s' % (tris_var, var_names)) if var_names else '', size_kb))
L.log('mesh tris:', mesh_tris)
L.log('images:', images)
L.log('materials:', mat_info)
L.log('sight alignment:', align)
if problems:
    L.log('PROBLEMS:', problems)
else:
    L.log('all checks passed')

entry = {
    'file': WID + '.glb',
    'name': meta.get('display_name', WID),
    'tris': tris_total,
    'trisWeapon': tris_weapon,
    'trisArms': tris_arms,
    **({'trisArmVariants': {k: mesh_tris[k] for k in var_names}} if var_names else {}),
    'sizeKB': round(size_kb, 1),
    'nodes': [n for n in names if n],
    'points': {k: pos[k] for k in ('Muzzle', 'ADS', 'Eject', 'LeftHand', 'Tip') if k in pos},
    'animParts': [k for k in ('Mag', 'Bolt', 'Trigger', 'Pump', 'Blade', 'Pin', 'Spoon') if k in names],
    'materials': [m['name'] for m in mat_info],
    'textures': meta.get('textures', {}),
    'checks': 'ok' if not problems else problems,
    'notes': meta.get('notes', ''),
}
for k, v in meta.get('manifest_extra', {}).items():
    entry[k] = v
L.update_manifest(WID, entry)

# ---------------------------------------------------------------- renders
if not VIEWS:
    sys.exit(0)

# The weapon files carry an untextured M_arms (the 4K set ships once, in arms.glb, and the game swaps it in):
# for the renders the baked textures go back on the arms.
_am = os.path.join(L.BUILD, 'arms', 'arms_meta.json')
if os.path.exists(_am):
    _tex = json.load(open(_am)).get('tex') or {}
    if _tex and all(os.path.exists(q) for q in _tex.values()):
        _mt = None
        for o in bpy.data.objects:
            if o.type != 'MESH':
                continue
            for sl in o.material_slots:
                m = sl.material
                if m is None or m.name.split('.')[0] != 'M_arms':
                    continue
                if any(nd.type == 'TEX_IMAGE' for nd in m.node_tree.nodes):
                    continue                      # an old file with the textures embedded
                _mt = _mt or L.make_gltf_material('M_arms_tex', _tex)
                sl.material = _mt
        if _mt is not None:
            L.log('arms: textures from', os.path.dirname(_tex['base']))

sc = L.setup_cycles(samples=32 if QUICK else int(os.environ.get('BDB_RENDER_SPP', 96)), denoise=True)
sc.render.resolution_x = 800 if QUICK else 1600
sc.render.resolution_y = 450 if QUICK else 900
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.cycles.max_bounces = 8
sc.cycles.transparent_max_bounces = 16
sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass

mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
arm_objs = [o for o in mesh_objs if o.name.startswith('Arm_')]
weapon_objs = [o for o in mesh_objs if o not in arm_objs]
var_objs = [o for o in arm_objs if o.name in VARIANTS]     # hidden everywhere except the 'bolt' view
arm_objs = [o for o in arm_objs if o.name not in VARIANTS]
for o in var_objs:
    o.hide_render = True


bbox = L.bbox_objs
world = L.make_world
camera = L.make_camera
frame_dist = L.frame_dist


def render(path):
    sc.render.filepath = path
    L.gpu_retry(lambda: bpy.ops.render.render(write_still=True), 'render')
    L.log('render ->', path)


rs = meta.get('render', {})
# optional 'product_rot' (3x3, Blender space): items posed at an angle in their root frame (knife) are turned
# back to their own axes for the product shots (side, 34, arms, detail*); fp/ads always use the file's frame
ROOT = objs.get(WID)
PROD = Matrix(rs['product_rot']).to_4x4() if (rs.get('product_rot') and ROOT is not None) else None


def product_pose(on):
    if ROOT is None or PROD is None:
        return
    ROOT.matrix_world = PROD if on else Matrix.Identity(4)
    bpy.context.view_layer.update()


product_pose(True)
mn, mx = bbox(weapon_objs)
ctr = (mn + mx) / 2

for v in VIEWS:
    for o in arm_objs:
        o.hide_render = v in ('side', '34')
    product_pose(v not in ('fp', 'ads'))
    if v == 'side':
        world('studio', rot_z=rs.get('studio_rot', 30), strength=rs.get('studio_strength', 1.0))
        lens = 135
        d = Vector((1, 0, 0))
        dist = frame_dist(mn, mx, -d, lens, margin=1.08)
        camera('CamSide', ctr + d * dist, ctr, lens=lens)
        render(os.path.join(L.RENDER_DIR, WID + '_side.png'))
    elif v == '34':
        world('studio', rot_z=rs.get('studio_rot34', 140), strength=rs.get('studio_strength', 1.0))
        lens = 70
        d = Vector(rs.get('dir34', (-1.0, 0.85, 0.55))).normalized()
        dist = frame_dist(mn, mx, -d, lens, margin=1.0)
        camera('Cam34', ctr + d * dist, ctr + Vector(rs.get('target34_off', (0, 0, 0))), lens=lens)
        render(os.path.join(L.RENDER_DIR, WID + '_34.png'))
    elif v == 'arms':
        for o in arm_objs:
            o.hide_render = False
        world('studio', rot_z=rs.get('studio_rot', 30), strength=rs.get('studio_strength', 1.0))
        a_mn, a_mx = bbox(mesh_objs)
        lens = 85
        d = Vector(rs.get('dir_arms', (0.9, -0.25, 0.45))).normalized()
        dist = frame_dist(mn, mx, -d, lens, margin=1.15)
        camera('CamArms', ctr + d * dist, ctr, lens=lens)
        render(os.path.join(L.RENDER_DIR, WID + '_arms.png'))
    elif v == 'fp':
        fp = rs.get('fp', {})
        world('street', rot_z=fp.get('env_rot', 0), strength=fp.get('env_strength', 1.0), show_env=True)
        root = objs[WID]
        off = fp.get('offset', [0.12, -0.17, 0.32])   # (right, up, forward) of grip in camera space
        rot = fp.get('rot', [0, 0, 0])                 # weapon pitch, roll, yaw (deg)
        root.location = (off[0], off[2], off[1])
        root.rotation_euler = Euler((radians(rot[0]), radians(rot[1]), radians(rot[2])), 'XYZ')
        cam = camera('CamFP', (0, 0, 0), (0, 1, 0), fov_v=fp.get('fov', 55))
        cam.rotation_euler = Euler((radians(90 + fp.get('cam_pitch', 0)), 0, 0), 'XYZ')
        render(os.path.join(L.RENDER_DIR, WID + '_fp.png'))
        root.location = (0, 0, 0)
        root.rotation_euler = (0, 0, 0)
        bpy.context.view_layer.update()       # children's matrix_world must follow before later views
    elif v in ('detail', 'detail_r'):
        dt = rs.get(v, {})
        world('studio', rot_z=dt.get('studio_rot', 60), strength=rs.get('studio_strength', 1.0))
        tgt = Vector(dt.get('target', list(ctr)))
        camera('Cam_' + v, tgt + Vector(dt.get('offset', (-0.30, -0.05, 0.16))), tgt, lens=dt.get('lens', 50))
        for o in arm_objs:
            o.hide_render = not dt.get('arms', False)
        render(os.path.join(L.BUILD, WID, WID + '_' + v + '.png'))
    elif v == 'bolt':
        # arm variant as the game places it in the bolt cycle (Viewmodel._handToKnob + _poseArm): Bolt lifted and
        # pulled, variant palm at knob + grip, arm turned about the palm as the game turns Arm_R (elbow follow and
        # anchor, gun rolled by boltPose when render.bolt.game is given), viewmodel composed like the game
        bc = rs.get('bolt', {})
        bolt, var, arm_r = objs['Bolt'], objs[bc.get('variant', 'Arm_R_Bolt')], objs['Arm_R']
        M0b, M0v = bolt.matrix_local.copy(), var.matrix_local.copy()
        vs = [q.co.copy() for q in bolt.data.vertices]
        mxx = max(q.x for q in vs)
        sel = [q for q in vs if q.x >= mxx - 0.012]
        kb_l = sum(sel, Vector()) / len(sel)
        Mb = (Matrix.Translation(M0b.translation + Vector((0, -bc.get('travel', 0.095), 0))) @
              Matrix.Rotation(radians(-bc.get('lift', 65.0)), 4, 'Y'))
        bolt.matrix_local = Mb
        kb = Mb @ kb_l          # not bolt.matrix_local: its getter is stale until the depsgraph updates
        hand = arm_r.matrix_local.translation.copy()
        pts = [arm_r.matrix_local @ q.co for q in arm_r.data.vertices]
        ds = [(q - hand).length for q in pts]
        far = [q for q, dd in zip(pts, ds) if dd >= 0.9 * max(ds)]
        elbow = sum(far, Vector()) / len(far)
        off = kb + Vector(bc['grip']) - hand
        t_hand = hand + off
        gm = bc.get('game')
        if gm:      # the game's turn, with the elbow anchor of the rolled gun (Viewmodel._poseArm/_elbowAnchors)
            import bdb_arms
            qa, _te = bdb_arms.game_arm_rot(elbow - hand, off, gm['hip_rot'], gm['gun_rot'], gm['gun_pos'],
                                            bc.get('follow', 0.6), bc.get('anchor', 0.4))
        else:
            t_elbow = elbow + off * bc.get('follow', 0.6)
            qa = (hand - elbow).normalized().rotation_difference((t_hand - t_elbow).normalized())
        L.log('bolt view: arm turn %.1f deg about the palm (knob %s, palm offset %s, Arm_R elbow %s)' % (
            degrees(qa.angle), tuple(round(c, 4) for c in kb), tuple(round(c, 4) for c in off),
            tuple(round(c, 4) for c in elbow - hand)))
        var.matrix_local = Matrix.Translation(t_hand) @ qa.to_matrix().to_4x4()
        var.hide_render, arm_r.hide_render = False, True
        bpy.context.view_layer.update()
        fp = rs.get('fp', {})
        world('street', rot_z=fp.get('env_rot', 0), strength=fp.get('env_strength', 1.0), show_env=True)
        root = objs[WID]
        if gm:      # viewmodel as the game composes it mid-cycle: hip pose + boltPose (three.js Euler YXZ, glTF axes)
            pg = [h + g for h, g in zip(gm['hip_pos'], gm['gun_pos'])]
            rg = Euler([radians(h + g) for h, g in zip(gm['hip_rot'], gm['gun_rot'])], 'ZXY').to_matrix()
            C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))
            root.matrix_world = Matrix.Translation((pg[0], -pg[2], pg[1])) @ (C.transposed() @ rg @ C).to_4x4()
            cam = camera('CamBolt', (0, 0, 0), (0, 1, 0), fov_v=gm.get('fov', fp.get('fov', 55)))
        else:
            off_fp, rot = fp.get('offset', [0.12, -0.17, 0.32]), fp.get('rot', [0, 0, 0])
            root.location = (off_fp[0], off_fp[2], off_fp[1])
            root.rotation_euler = Euler((radians(rot[0]), radians(rot[1]), radians(rot[2])), 'XYZ')
            cam = camera('CamBolt', (0, 0, 0), (0, 1, 0), fov_v=fp.get('fov', 55))
        cam.rotation_euler = Euler((radians(90 + fp.get('cam_pitch', 0)), 0, 0), 'XYZ')
        render(os.path.join(L.RENDER_DIR, WID + '_bolt.png'))
        root.matrix_world = Matrix.Identity(4)
        bpy.context.view_layer.update()
        world('studio', rot_z=60, strength=rs.get('studio_strength', 1.0))
        kw = root.matrix_world @ kb
        camera('CamBoltD', kw + Vector(bc.get('detail_offset', (0.17, -0.22, 0.12))), kw, lens=50)
        render(os.path.join(L.BUILD, WID, WID + '_bolt_detail.png'))
        bolt.matrix_local, var.matrix_local = M0b, M0v
        var.hide_render, arm_r.hide_render = True, False
        bpy.context.view_layer.update()
    elif v == 'ads':
        world('street', rot_z=0, strength=1.0, show_env=True)
        bpy.context.view_layer.update()
        ad = objs['ADS'].matrix_world.translation.copy()
        cam = camera('CamADS', ad, ad + Vector((0, 1, 0)), fov_v=rs.get('ads_fov', 30))
        sc.render.resolution_x = 600
        sc.render.resolution_y = 600
        render(os.path.join(L.BUILD, WID, WID + '_ads.png'))
        sc.render.resolution_x = 800 if QUICK else 1600
        sc.render.resolution_y = 450 if QUICK else 900
L.log('verify done')
