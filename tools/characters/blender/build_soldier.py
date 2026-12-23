# Battle de Barrio - builds the modular soldier (body + gear pieces) on the CC0 Quaternius base
# character and exports public/assets/characters/soldier.glb.
#
#   blender -b --factory-startup -P tools/characters/blender/build_soldier.py -- \
#       --bake --tmp /tmp/bdb_bake --res 2048 [--shots out_prefix] [--variants lobos_a,lobos_b,cuervos_a,cuervos_b] --export
#
#   --bake      bakes the procedural materials (Cycles) into body/gear color, normal and ORM maps (~10 min)
#   --tmp DIR   where the baked PNGs go; --res texture size (2048)
#   --shots P   renders front/back/side/head previews of every variant with the baked textures (P_<variant>_*.png)
#   --export    writes public/assets/characters/soldier.glb (+ _LOD1 decimated copies), soldier_manifest.json
#               and textures/*.jpg
#   --preview P quick flat-shaded preview renders without baking (P_<variant>_*.png); --debugviews adds extra views
#
import bpy, bmesh, math, os, sys, json
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(__file__))
from bdb_common import *  # noqa
import soldier_body as SB
import soldier_gear as SG

ARGS = argv_after_dashes()


def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        if i + 1 < len(ARGS) and not ARGS[i + 1].startswith('--'):
            return ARGS[i + 1]
        return True
    return default


# ----------------------------------------------------------------------------- materials (flat, pre-bake)
PALETTE = {
    'skin': None,
    'shirt': '#59616b', 'pants': '#4b525c', 'boots': '#2b2723', 'gloves': '#232425', 'sole': '#141414',
    'gear': '#2e333a', 'hard': '#3d454f', 'poly': '#1b1c1e', 'accent': '#2f6bff', 'lens': '#101418',
    'knit': '#1c1d1f', 'scarf': '#6e6252', 'metal': '#5a5d61', 'velcro': '#3a3f46', 'cap': '#4b525c',
}


def make_mats():
    M = {}
    for k, v in PALETTE.items():
        if v is None:
            continue
        rough = {'lens': 0.08, 'poly': 0.45, 'hard': 0.55, 'metal': 0.35, 'boots': 0.62, 'sole': 0.9}.get(k, 0.86)
        metal = {'metal': 0.9, 'lens': 0.3}.get(k, 0.0)
        M[k] = principled('M_' + k, hex_lin(v), rough, metal)
    return M


def import_base():
    objs = import_gltf(UBC_MALE)
    for o in objs:
        if o.name.startswith('Icosphere'):
            bpy.data.objects.remove(o)
    arm = bpy.data.objects['Armature']
    body = bpy.data.objects['SuperHero_Male']
    return arm, body


def import_hair(name):
    path = os.path.join(UBC_HAIR, name + '.gltf')
    objs = import_gltf(path)
    meshes = [o for o in objs if o.type == 'MESH']
    arms = [o for o in objs if o.type == 'ARMATURE']
    return meshes, arms


def build_all(team='lobos'):
    arm, body = import_base()
    skin_mat = body.data.materials[0]
    M = make_mats()
    reg, co_rest = SB.shape_garments(body, sleeves='long')
    SB.assign_materials(body, reg, [skin_mat, M['shirt'], M['pants'], M['boots'], M['gloves'], M['sole']], co_rest, 'long')
    body.name = 'Body_Long'
    bvh, bmb = SG.body_bvh(body)
    pieces = {}

    # --- plate carrier: front/back panels with pouches ---
    front = SG.Panel(bvh, -1, 0.0, 0.158, 1.085, 1.470, gap=0.016, thick=0.036)
    back = SG.Panel(bvh, +1, 0.0, 0.165, 1.075, 1.475, gap=0.016, thick=0.032)
    fbm = bmesh.new()
    SG.grid_solid(fbm, front.inner, front.outer)
    # pouches: 3 mag pouches (open top, mags visible), admin pouch, small utility pouch
    for k, u in enumerate((0.2, 0.5, 0.8)):
        SG.pouch_on(front, u, 0.04, 0.082, 0.045, 0.135, bevel=0.007, flap=False, mag_tops=1, dst=fbm)
    SG.pouch_on(front, 0.5, 0.46, 0.20, 0.026, 0.105, bevel=0.006, flap=True, dst=fbm)
    pieces['G_PlateFront'] = SG.bm_to_obj('G_PlateFront', fbm, None)
    for m in (M['gear'], M['poly']):
        pieces['G_PlateFront'].data.materials.append(m)
    bbm = bmesh.new()
    SG.grid_solid(bbm, back.inner, back.outer)
    # hydration / utility pouch on the back
    SG.pouch_on(back, 0.5, 0.20, 0.20, 0.035, 0.22, bevel=0.01, flap=False, dst=bbm)
    pieces['G_PlateBack'] = SG.bm_to_obj('G_PlateBack', bbm, None)
    for m in (M['gear'], M['poly']):
        pieces['G_PlateBack'].data.materials.append(m)

    # cummerbund around the waist (under the panels' edges)
    cfn = lambda z: (Vector((0.0, 0.02, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    pieces['G_Cummerbund'] = SG.band('G_Cummerbund', bvh, cfn, [1.09, 1.14, 1.19, 1.235], M['gear'], n_ang=32, gap=0.008, thick=0.012)

    # shoulder straps
    sbm = bmesh.new()
    for s in (1, -1):
        C = Vector((s * 0.118, 0.012, 1.395))
        n_phi = 14
        inner = np.zeros((n_phi, 2, 3))
        outer = np.zeros((n_phi, 2, 3))
        for k in range(n_phi):
            phi = math.radians(-96 + 192 * k / (n_phi - 1))
            o = Vector((0, math.sin(phi), math.cos(phi)))
            for w, dx in enumerate((-0.032, 0.032)):
                c2 = C + Vector((dx, 0, 0))
                hit = bvh.ray_cast(c2 + o * 0.5, -o)
                p = hit[0] if hit[0] is not None else c2 + o * 0.12
                inner[k, w] = p + o * 0.010
                outer[k, w] = p + o * 0.024
        SG.grid_solid(sbm, inner, outer)
    pieces['G_Straps'] = SG.bm_to_obj('G_Straps', sbm, M['gear'])

    # battle belt + buckle + side pouches
    blt = bmesh.new()
    bfn = lambda z: (Vector((0.0, 0.015, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    inner, outer, closed = SG.ring_shell(bvh, bfn, [0.985, 1.015, 1.048], n_ang=36, gap=0.012, thick=0.014)
    SG.grid_solid(blt, inner, outer, closed_u=True)
    buckle = SG.rbox_bm(0.06, 0.012, 0.045, bevel=0.003)
    hit = bvh.ray_cast(Vector((0, -0.6, 1.016)), Vector((0, 1, 0)))
    yb = hit[0].y - 0.03 if hit[0] else -0.13
    SG.place_bm(buckle, Matrix.Translation(Vector((0, yb, 1.016))))
    SG.merge_into(blt, buckle, 1)
    # dump pouch (back-left) and a small pouch (back-right)
    for (xx, yy, w, h, d, rz) in ((0.10, 0.13, 0.11, 0.13, 0.05, 0.5), (-0.11, 0.12, 0.08, 0.09, 0.045, -0.5)):
        pb = SG.rbox_bm(w, d, h, bevel=0.01)
        SG.place_bm(pb, Matrix.Translation(Vector((xx, yy + 0.03, 0.96))) @ Matrix.Rotation(rz, 4, 'Z'))
        SG.merge_into(blt, pb, 0)
    pieces['G_Belt'] = SG.bm_to_obj('G_Belt', blt, None)
    for m in (M['gear'], M['poly']):
        pieces['G_Belt'].data.materials.append(m)

    # drop-leg holster on the right thigh (character's right = -X)
    hol = bmesh.new()
    hb = SG.rbox_bm(0.045, 0.11, 0.19, bevel=0.012)
    hit = bvh.ray_cast(Vector((-0.6, 0.02, 0.80)), Vector((1, 0, 0)))
    hx = hit[0].x - 0.028 if hit[0] else -0.24
    SG.place_bm(hb, Matrix.Translation(Vector((hx, 0.015, 0.80))) @ Matrix.Rotation(math.radians(-8), 4, 'X'))
    SG.merge_into(hol, hb, 0)
    grip = SG.rbox_bm(0.032, 0.035, 0.075, bevel=0.008)
    SG.place_bm(grip, Matrix.Translation(Vector((hx, 0.045, 0.925))) @ Matrix.Rotation(math.radians(-18), 4, 'X'))
    SG.merge_into(hol, grip, 1)
    pieces['G_Holster'] = SG.bm_to_obj('G_Holster', hol, None)
    for m in (M['gear'], M['poly']):
        pieces['G_Holster'].data.materials.append(m)
    tfn = lambda z: (Vector((-0.112, 0.03, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    pieces['G_LegStraps'] = SG.band('G_LegStraps', bvh, tfn, [0.735, 0.765], M['gear'], n_ang=22, gap=0.006, thick=0.006)
    tfn2 = lambda z: (Vector((-0.112, 0.03, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    b2 = SG.band('G_LegStraps2', bvh, tfn2, [0.665, 0.69], M['gear'], n_ang=22, gap=0.006, thick=0.006)
    join_objects(pieces['G_LegStraps'], [b2])

    # knee pads
    kbm = bmesh.new()
    for s in (1, -1):
        kp = SG.Panel(bvh, -1, s * 0.114, 0.056, 0.47, 0.60, nx=6, nz=8, gap=0.006, thick=0.022,
                      top_cut=0.015, top_cut_h=0.04, smooth=2, flat=0.2)
        SG.grid_solid(kbm, kp.inner, kp.outer)
    pieces['G_KneePads'] = SG.bm_to_obj('G_KneePads', kbm, M['poly'])
    SG.bevel_obj(pieces['G_KneePads'], width=0.006, segments=2, angle=50)

    # shirt collar (mock neck)
    nfn = lambda z: (Vector((0.0, 0.03, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    nfn = lambda z: (Vector((0.0, 0.015, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    pieces['G_Collar'] = SG.band('G_Collar', bvh, nfn, [1.48, 1.51, 1.54, 1.565], M['shirt'], n_ang=32, gap=0.005, thick=0.007,
                                 inside_out=True, max_r=0.12)

    # armband on the left upper arm (team colour)
    afn = lambda x: (Vector((x, 0.068, 1.456)), Vector((1, 0, 0)), Vector((0, 0, 1)))
    pieces['G_Armband'] = SG.band('G_Armband', bvh, afn, [0.30, 0.345], M['accent'], n_ang=24, gap=0.003, thick=0.004)

    # radio on the back-left with antenna
    rad = bmesh.new()
    rb = SG.rbox_bm(0.065, 0.04, 0.14, bevel=0.008)
    p, n, right, up = back.frame(0.88, 0.55)
    SG.place_bm(rb, SG.frame_matrix(p + n * 0.022, right, n, up))
    SG.merge_into(rad, rb, 0)
    ant = SG.cyl_bm(0.0035, 0.30, seg=6)
    SG.place_bm(ant, Matrix.Translation(p + n * 0.03 + up * 0.20 + right * 0.015) @ Matrix.Rotation(math.radians(8), 4, 'Y'))
    SG.merge_into(rad, ant, 1)
    pieces['G_Radio'] = SG.bm_to_obj('G_Radio', rad, None)
    for m in (M['gear'], M['poly']):
        pieces['G_Radio'].data.materials.append(m)

    # assault pack
    pk = bmesh.new()
    pb = SG.rbox_bm(0.27, 0.12, 0.36, bevel=0.03, seg=3, taper_top=0.15)
    p, n, right, up = back.frame(0.5, 0.45)
    SG.place_bm(pb, SG.frame_matrix(p + n * 0.062, right, n, up))
    SG.merge_into(pk, pb, 0)
    lid = SG.rbox_bm(0.22, 0.05, 0.12, bevel=0.02, seg=2)
    SG.place_bm(lid, SG.frame_matrix(p + n * 0.13 + up * 0.06, right, n, up))
    SG.merge_into(pk, lid, 0)
    pieces['G_Pack'] = SG.bm_to_obj('G_Pack', pk, M['gear'])

    # --- head gear ---
    hbvh = bvh
    pieces['G_Helmet'] = SG.make_helmet(hbvh, [M['hard'], M['poly'], M['gear'], M['velcro']])
    pieces['G_Cap'] = SG.make_cap(hbvh, [M['cap'], M['cap']])
    pieces['G_Headset'] = SG.make_headset([M['poly'], M['knit']], 'G_Headset', band=True)
    pieces['G_HeadsetH'] = SG.make_headset([M['poly'], M['knit']], 'G_HeadsetH', band=False)
    pieces['G_Glasses'] = SG.make_glasses([M['lens'], M['poly']])

    def head_region(c):
        return c.z > 1.535 or (c.z > 1.50 and abs(c.x) < 0.11)

    def eye_hole(c):
        return c.y < -0.02 and ((c.x / 0.066) ** 2 + ((c.z - 1.699) / 0.027) ** 2) < 1.0

    pieces['G_Balaclava'] = SG.make_head_cover(body, head_region, 'G_Balaclava', M['knit'], inflate=0.0045, smooth_iters=4, hole_fn=eye_hole, min_gap=0.0055)

    pieces['G_Gaiter'] = SG.make_gaiter(bvh, M['scarf'], 'G_Gaiter', up=True)
    pieces['G_GaiterDown'] = SG.make_gaiter(bvh, M['scarf'], 'G_GaiterDown', up=False, seed=9)

    # boots: lug soles / welts
    pieces['G_BootSoles'] = SG.make_boot_soles(body, M['sole'], 'G_BootSoles')

    # cargo pockets on the outer thighs (flap + bellows pocket)
    for s, nm in ((1, 'G_CargoL'), (-1, 'G_CargoR')):
        cb = bmesh.new()
        hit = bvh.ray_cast(Vector((s * 0.6, 0.035, 0.70)), Vector((-s, 0, 0)))
        p = hit[0] if hit[0] is not None else Vector((s * 0.2, 0.035, 0.70))
        n = Vector((s, 0, 0))
        if hit[1] is not None:
            n = (Vector((hit[1].x, hit[1].y * 0.5, 0.0))).normalized()
        up = Vector((0, 0, 1))
        fwd = up.cross(n).normalized()
        pk = SG.rbox_bm(0.15, 0.034, 0.17, bevel=0.012, seg=2)
        SG.place_bm(pk, SG.frame_matrix(p + n * 0.012 - up * 0.01, fwd, n, up))
        SG.merge_into(cb, pk, 0)
        fl = SG.rbox_bm(0.158, 0.014, 0.055, bevel=0.006, seg=2)
        SG.place_bm(fl, SG.frame_matrix(p + n * 0.026 + up * 0.066, fwd, n, up))
        SG.merge_into(cb, fl, 0)
        pieces[nm] = SG.bm_to_obj(nm, cb, M['pants'])

    # hair / beard from the base kit (rigged to the head bone)
    extra = {}
    for hname in ('Hair_Buzzed', 'Hair_Beard'):
        meshes, arms = import_hair(hname)
        for o in meshes:
            o.name = 'H_' + hname.split('_')[1]
            extra[o.name] = o
        for a in arms:
            for c in list(a.children):
                c.parent = None
            bpy.data.objects.remove(a)
    eyebrows = bpy.data.objects.get('Eyebrows')
    eyes = bpy.data.objects.get('Eyes')

    # --- skin weights ---
    rigid_head = ['G_Helmet', 'G_Cap', 'G_Headset', 'G_HeadsetH', 'G_Glasses']
    for k in rigid_head:
        SG.set_rigid_weights(pieces[k], 'Head')
    for k, rig in (('G_PlateFront', 0.55), ('G_PlateBack', 0.55), ('G_Cummerbund', 0.25), ('G_Straps', 0.1),
                   ('G_Belt', 0.5), ('G_Holster', 0.95), ('G_LegStraps', 0.2), ('G_KneePads', 0.6),
                   ('G_Collar', 0.0), ('G_Armband', 0.3), ('G_Radio', 0.9), ('G_Pack', 0.9),
                   ('G_Gaiter', 0.0), ('G_GaiterDown', 0.0), ('G_BootSoles', 0.35), ('G_CargoL', 0.85), ('G_CargoR', 0.85)):
        SG.transfer_weights(pieces[k], body, rigidity=rig)
    for o in extra.values():
        o.vertex_groups.clear()
        SG.set_rigid_weights(o, 'Head')
    for k, o in list(pieces.items()) + list(extra.items()):
        SG.bind_to_armature(o, arm)
    bmb.free()
    return arm, body, pieces, extra, M


def join_objects(dst, others):
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    dst.select_set(True)
    for o in others:
        o.select_set(True)
    bpy.context.view_layer.objects.active = dst
    bpy.ops.object.join()


VARIANTS = {
    # name: pieces shown (body always)
    'lobos_a': ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_Holster', 'G_LegStraps', 'G_KneePads',
                'G_Collar', 'G_Armband', 'G_Radio', 'G_Helmet', 'G_HeadsetH', 'G_Glasses', 'G_Balaclava', 'G_BootSoles', 'G_CargoL'],
    'lobos_b': ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_Holster', 'G_LegStraps', 'G_KneePads',
                'G_Collar', 'G_Armband', 'G_Cap', 'G_Headset', 'G_Glasses', 'H_Buzzed', 'H_Beard', 'Eyebrows'],
    'cuervos_a': ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_LegStraps', 'G_Holster', 'G_KneePads',
                  'G_Armband', 'G_Helmet', 'G_Gaiter', 'G_Glasses', 'G_Pack', 'G_CargoL', 'G_BootSoles'],
    'cuervos_b': ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_KneePads', 'G_CargoL', 'G_CargoR',
                  'G_Armband', 'G_Cap', 'G_Headset', 'G_GaiterDown', 'H_Beard', 'H_Buzzed', 'Eyebrows', 'G_BootSoles', 'G_Radio'],
}


def show_variant(objs, names):
    for n, o in objs.items():
        o.hide_render = n not in names
        o.hide_viewport = n not in names


# ----------------------------------------------------------------------------- baking + final materials + export
UBC_DIR = os.path.dirname(UBC_MALE)
OUT_CHAR = os.path.join(ROOT, 'public', 'assets', 'characters')
OUT_TEX = os.path.join(OUT_CHAR, 'textures')
BODY_REGIONS = ['skin', 'shirt', 'pants', 'boots', 'gloves', 'sole']


def load_img(path, noncolor=False):
    img = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    return img


def gltf_output_group():
    g = bpy.data.node_groups.get('glTF Material Output')
    if g is None:
        g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        g.interface.new_socket('Thickness', in_out='INPUT', socket_type='NodeSocketFloat')
    return g


def pbr_material(name, col_img, nrm_img, orm_img, uv_name=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    out = t.nodes.new('ShaderNodeOutputMaterial')
    bsdf = t.nodes.new('ShaderNodeBsdfPrincipled')
    t.links.new(bsdf.outputs[0], out.inputs['Surface'])

    def tex(img):
        n = t.nodes.new('ShaderNodeTexImage')
        n.image = img
        if uv_name:
            u = t.nodes.new('ShaderNodeUVMap')
            u.uv_map = uv_name
            t.links.new(u.outputs[0], n.inputs['Vector'])
        return n
    c = tex(col_img)
    t.links.new(c.outputs['Color'], bsdf.inputs['Base Color'])
    nimg = tex(nrm_img)
    nm = t.nodes.new('ShaderNodeNormalMap')
    if uv_name:
        nm.uv_map = uv_name
    t.links.new(nimg.outputs['Color'], nm.inputs['Color'])
    t.links.new(nm.outputs[0], bsdf.inputs['Normal'])
    o = tex(orm_img)
    sep = t.nodes.new('ShaderNodeSeparateColor')
    t.links.new(o.outputs['Color'], sep.inputs[0])
    t.links.new(sep.outputs[1], bsdf.inputs['Roughness'])
    t.links.new(sep.outputs[2], bsdf.inputs['Metallic'])
    grp = t.nodes.new('ShaderNodeGroup')
    grp.node_tree = gltf_output_group()
    t.links.new(sep.outputs[0], grp.inputs['Occlusion'])
    return m, c


def gear_objects(pieces, extra):
    objs = list(pieces.values()) + list(extra.values())
    for n in ('Eyebrows', 'Eyes'):
        o = bpy.data.objects.get(n)
        if o is not None and o not in objs:
            objs.append(o)
    return objs


def bake_textures(arm, body, pieces, extra, M, tmp_dir, res=2048, teams=('lobos', 'cuervos'), tones=('a', 'b')):
    import soldier_bake as BK
    os.makedirs(tmp_dir, exist_ok=True)
    gobjs = gear_objects(pieces, extra)
    imgs = {'hair': load_img(os.path.join(UBC_HAIR, 'T_Hair_1_BaseColor.png')),
            'eyes': load_img(os.path.join(UBC_DIR, 'T_Eye_Brown.png'))}
    M['hair'] = bpy.data.materials.new('M_hair')
    M['eyes'] = bpy.data.materials.new('M_eyes')
    for o in gobjs:
        if o.name.startswith('H_') or o.name == 'Eyebrows':
            o.data.materials.clear()
            o.data.materials.append(M['hair'])
        elif o.name == 'Eyes':
            o.data.materials.clear()
            o.data.materials.append(M['eyes'])
    BK.ensure_atlas_uv(gobjs)
    # body region materials (own materials, never shared with gear)
    skin_imgs = (load_img(os.path.join(UBC_DIR, 'T_Superhero_Male_Dark.png')),
                 load_img(os.path.join(UBC_DIR, 'T_Superhero_Male_Normal.png'), True),
                 load_img(os.path.join(UBC_DIR, 'T_Superhero_Male_Roughness.png'), True))
    gear_mats = sorted({m for o in gobjs for m in o.data.materials if m is not None}, key=lambda m: m.name)
    kind_of = {}
    for k, m in M.items():
        kind_of[m.name] = k
    out = {}

    def build_gear(team):
        for m in gear_mats:
            BK.gear_material(m, kind_of.get(m.name, 'gear'), team, imgs)

    def build_body(team, tone):
        mats = [BK.body_material(f'BK_body_{r}', r, team, tone, skin_imgs) for r in BODY_REGIONS]
        me = body.data
        # NOTE: never materials.clear() here - it resets every face's material_index to 0
        while len(me.materials) < len(mats):
            me.materials.append(mats[len(me.materials)])
        for i, m in enumerate(mats):
            me.materials[i] = m
        return mats

    # --- gear: shared normal + ORM, colour per team
    build_gear(teams[0])
    img = BK.new_image('gear_normal', res, noncolor=True)
    BK.bake(gobjs, gear_mats, 'normal', img, samples=4)
    BK.save_image(img, os.path.join(tmp_dir, 'gear_normal.png')); out['gear_normal'] = img
    img = BK.new_image('gear_orm', res, noncolor=True)
    BK.bake(gobjs, gear_mats, 'orm', img, samples=24)
    BK.save_image(img, os.path.join(tmp_dir, 'gear_orm.png')); out['gear_orm'] = img
    for team in teams:
        build_gear(team)
        img = BK.new_image(f'gear_{team}', res)
        BK.bake(gobjs, gear_mats, 'color', img, samples=24)
        BK.save_image(img, os.path.join(tmp_dir, f'gear_{team}.png')); out[f'gear_{team}'] = img
    # --- body
    mats = build_body(teams[0], tones[0])
    img = BK.new_image('body_normal', res, noncolor=True)
    BK.bake([body], mats, 'normal', img, samples=4)
    BK.save_image(img, os.path.join(tmp_dir, 'body_normal.png')); out['body_normal'] = img
    img = BK.new_image('body_orm', res, noncolor=True)
    BK.bake([body], mats, 'orm', img, samples=24)
    BK.save_image(img, os.path.join(tmp_dir, 'body_orm.png')); out['body_orm'] = img
    for team in teams:
        for tone in tones:
            mats = build_body(team, tone)
            img = BK.new_image(f'body_{team}_{tone}', res)
            BK.bake([body], mats, 'color', img, samples=24)
            BK.save_image(img, os.path.join(tmp_dir, f'body_{team}_{tone}.png')); out[f'body_{team}_{tone}'] = img
    return out


def apply_final_materials(body, pieces, extra, imgs, team='lobos', tone='a'):
    mb, cb = pbr_material('M_Body', imgs[f'body_{team}_{tone}'], imgs['body_normal'], imgs['body_orm'])
    mg, cg = pbr_material('M_Gear', imgs[f'gear_{team}'], imgs['gear_normal'], imgs['gear_orm'], uv_name='atlas')
    body.data.materials.clear()
    body.data.materials.append(mb)
    for p in body.data.polygons:
        p.material_index = 0
    for o in gear_objects(pieces, extra):
        o.data.materials.clear()
        o.data.materials.append(mg)
        for p in o.data.polygons:
            p.material_index = 0
    return (mb, cb), (mg, cg)


def strip_uvs_for_export(objs):
    for o in objs:
        me = o.data
        if 'atlas' in me.uv_layers:
            for uv in list(me.uv_layers):
                if uv.name != 'atlas':
                    me.uv_layers.remove(uv)
            me.uv_layers['atlas'].active = True
            me.uv_layers['atlas'].active_render = True


def export_glb(arm, objs, path):
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    arm.select_set(True)
    for o in objs:
        o.hide_set(False)
        o.hide_render = False
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=False,
                              export_skins=True, export_animations=False, export_morph=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_tangents=False,
                              export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=88,
                              export_vertex_color='NONE', export_extras=True)


def make_lod_copies(objs, body):
    """LOD1 copies (suffix _LOD1) decimated with collapse: UVs and skin weights are interpolated, the
    armature modifier and parent are kept, so they export as skinned meshes sharing the skeleton."""
    out = []
    vl = bpy.context.view_layer.objects
    for o in objs:
        # only objects the exporter will actually write (pieces in excluded collections are skipped by it)
        if o is None or vl.get(o.name) is None:
            continue
        ntri = sum(len(p.vertices) - 2 for p in o.data.polygons)
        if o is body:
            ratio = 0.30
        elif ntri < 300:
            ratio = 1.0
        elif ntri < 900:
            ratio = 0.55
        else:
            ratio = 0.35
        c = o.copy()
        c.data = o.data.copy()
        c.name = o.name.replace('.', '_') + '_LOD1'
        bpy.context.scene.collection.objects.link(c)
        if ratio < 1.0:
            m = c.modifiers.new('LODDecimate', 'DECIMATE')
            m.decimate_type = 'COLLAPSE'
            m.ratio = ratio
            m.use_collapse_triangulate = True
            for o2 in bpy.context.scene.objects:
                o2.select_set(False)
            c.select_set(True)
            bpy.context.view_layer.objects.active = c
            bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
            bpy.ops.object.modifier_apply(modifier=m.name)
        out.append(c)
    return out


def png_to_jpg(src, dst, size=None, quality=88):
    """Convert with Blender's image API (no PIL inside Blender)."""
    img = bpy.data.images.load(src)
    if size and (img.size[0] != size):
        img.scale(size, size)
    scn = bpy.context.scene
    scn.render.image_settings.file_format = 'JPEG'
    scn.render.image_settings.quality = quality
    scn.render.image_settings.color_mode = 'RGB'
    img.save_render(dst, scene=scn)
    bpy.data.images.remove(img)


if __name__ == '__main__':
    reset_scene()
    arm, body, pieces, extra, M = build_all()
    allobjs = dict(pieces)
    allobjs.update(extra)
    for n in ('Eyebrows',):
        if bpy.data.objects.get(n):
            allobjs[n] = bpy.data.objects[n]
    tris = {}
    for n, o in list(allobjs.items()) + [('Body_Long', body)]:
        me = o.data
        me.calc_loop_triangles()
        tris[n] = len(me.loop_triangles)
    print('TRIS', json.dumps(tris))
    prev = arg('--preview')
    if prev:
        setup_cycles(samples=48, res=(1100, 1000))
        setup_studio(sun_energy=3.4)
        cam = add_camera((0, -4.3, 1.0), (0, 0, 0.95), lens=50)
        for vname in (arg('--variants') or 'lobos_a,lobos_b,cuervos_a').split(','):
            show_variant(allobjs, VARIANTS[vname])
            views = [('front', (1.2, -3.6, 1.25), (0, 0, 1.0), 55), ('back', (-1.4, 3.5, 1.3), (0, 0, 1.0), 55),
                     ('head', (0.45, -0.95, 1.68), (0, 0, 1.6), 70)]
            if arg('--debugviews'):
                views = [('side', (2.2, 0.0, 1.35), (0, 0.0, 1.3), 60), ('top', (0.0, -0.4, 3.0), (0, 0, 1.3), 50),
                         ('front2', (0.0, -2.2, 1.35), (0, 0, 1.3), 60)]
            for view, loc, tgt, lens in views:
                aim_camera(cam, loc, tgt)
                cam.data.lens = lens
                render_to(f'{prev}_{vname}_{view}.png')
    if arg('--bake'):
        tmp = arg('--tmp') or '/tmp/bdb_bake'
        res = int(arg('--res') or 2048)
        imgs = bake_textures(arm, body, pieces, extra, M, tmp, res=res)
        (mb, cb), (mg, cg) = apply_final_materials(body, pieces, extra, imgs)
        allobjs['Eyes'] = bpy.data.objects.get('Eyes')
        shots = arg('--shots')
        if shots:
            setup_cycles(samples=64, res=(900, 1200))
            setup_studio(sun_energy=3.4)
            cam = add_camera((0, -4.3, 1.0), (0, 0, 0.95), lens=50)
            for vname in (arg('--variants') or 'lobos_a,lobos_b,cuervos_a,cuervos_b').split(','):
                team = 'cuervos' if vname.startswith('cuervos') else 'lobos'
                tone = 'b' if vname.endswith('_b') else 'a'
                cb.image = imgs[f'body_{team}_{tone}']
                cg.image = imgs[f'gear_{team}']
                show_variant(allobjs, VARIANTS[vname] + ['Eyes'])
                for view, loc, tgt, lens in [('front', (1.0, -3.3, 1.3), (0, 0, 0.98), 52), ('back', (-1.3, 3.2, 1.35), (0, 0, 0.98), 52),
                                             ('head', (0.42, -0.9, 1.66), (0, 0, 1.6), 75)]:
                    aim_camera(cam, loc, tgt)
                    cam.data.lens = lens
                    render_to(f'{shots}_{vname}_{view}.png')
        if arg('--export'):
            os.makedirs(OUT_TEX, exist_ok=True)
            for k in imgs:
                if k.startswith('body_') or k.startswith('gear_'):
                    size = 1024 if k.endswith('_orm') else None
                    png_to_jpg(os.path.join(tmp, k + '.png'), os.path.join(OUT_TEX, k + '.jpg'), size=size,
                               quality=92 if k.endswith('normal') else 88)
            cb.image = imgs['body_lobos_a']
            cg.image = imgs['gear_lobos']
            objs = [body] + gear_objects(pieces, extra)
            strip_uvs_for_export(gear_objects(pieces, extra))
            # body: keep only the UV map the bake used (active) -> TEXCOORD_0
            bl = body.data.uv_layers
            keep = bl.active.name
            for uv in list(bl):
                if uv.name != keep:
                    bl.remove(uv)
            bl[keep].active = True
            bl[keep].active_render = True
            # no colour attributes on any exported mesh
            for o in objs:
                for ca in list(o.data.color_attributes):
                    o.data.color_attributes.remove(ca)
            lods = make_lod_copies(objs, body)
            for c in lods:
                tris[c.name] = sum(len(p.vertices) - 2 for p in c.data.polygons)
            export_glb(arm, objs + lods, os.path.join(OUT_CHAR, 'soldier.glb'))
            man = {'version': 1, 'body': 'Body_Long', 'pieces': sorted(o.name for o in objs if o is not body),
                   'variants': {k: {'team': 'A' if k.startswith('lobos') else 'B', 'pieces': v + ['Eyes'],
                                    'tone': 'b' if k.endswith('_b') else 'a'} for k, v in VARIANTS.items()},
                   'textures': {'body': {f'{t}_{s}': f'textures/body_{t}_{s}.jpg' for t in ('lobos', 'cuervos') for s in ('a', 'b')},
                                'gear': {t: f'textures/gear_{t}.jpg' for t in ('lobos', 'cuervos')}},
                   'tris': tris}
            with open(os.path.join(OUT_CHAR, 'soldier_manifest.json'), 'w') as f:
                json.dump(man, f, indent=1)
            print('EXPORTED', os.path.join(OUT_CHAR, 'soldier.glb'))
