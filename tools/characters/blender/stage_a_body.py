# Battle de Barrio - etapa A del soldado realista: cuerpo humano base (MakeHuman hm08, CC0), esqueleto
# game_engine (MPFB2, CC0, nombres UE) con sus pesos, y cabezas por variante de cara (targets de raza y de cara
# aplicados solo a la cabeza, de modo que cuello, cuerpo y esqueleto son comunes a todas).
#
#   blender -b --factory-startup -P tools/characters/blender/stage_a_body.py -- --out /tmp/bdb_char/stage_a.blend \
#       [--preview /tmp/bdb_char/prev_a]
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector
import mh_data as MD
import char_lib as CL

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        return ARGS[i + 1] if i + 1 < len(ARGS) and not ARGS[i + 1].startswith('--') else True
    return default


SOLE = 0.026           # grosor de la suela de la bota bajo el talón: el cuerpo se sube esto
BODY = dict(muscle=0.66, weight=0.47, height=0.53, proportions=0.68,
            race={'african': 1 / 3, 'asian': 1 / 3, 'caucasian': 1 / 3})


def sym(key, v):
    """Modificador simétrico l/r: 'cheek/{s}-cheek-bones-incr|decr'."""
    return {key.format(s='l'): v, key.format(s='r'): v}


# Caras: raza (solo cabeza), modificadores de MakeHuman, piel (mezcla de texturas CC0), cejas, ojos, vello facial
FACES = {
    'f1': dict(race={'caucasian': 0.72, 'african': 0.1, 'asian': 0.18},
               mods={'head/head-oval': 0.25, 'chin/chin-prominent-incr|decr': 0.35, 'chin/chin-width-incr|decr': 0.3,
                     'nose/nose-hump-incr|decr': 0.45, 'nose/nose-scale-vert-incr|decr': 0.2, 'nose/nose-point-down|up': 0.15,
                     'eyebrows/eyebrows-trans-down|up': 0.25, 'mouth/mouth-scale-horiz-incr|decr': 0.1,
                     **sym('cheek/{s}-cheek-bones-incr|decr', 0.2)},
               skin={'young_caucasian_male2': 0.75, 'young_african_male': 0.25}, brows='eyebrow001', eyes='brown',
               hair='#251c16', beard='short'),
    'f2': dict(race={'african': 0.85, 'caucasian': 0.1, 'asian': 0.05},
               mods={'head/head-round': 0.15, 'nose/nose-flaring-incr|decr': 0.25, 'chin/chin-width-incr|decr': 0.25,
                     'mouth/mouth-lowerlip-volume-incr|decr': 0.15, 'head/head-fat-decr': 0.2, 'neck/neck-scale-horiz-incr|decr': 0.15},
               skin={'young_african_male': 1.0}, brows='eyebrow010', eyes='brown', hair='#120f0e', beard='stubble'),
    'f3': dict(race={'asian': 0.78, 'caucasian': 0.22},
               mods={'head/head-square': 0.25, 'chin/chin-width-incr|decr': 0.15, 'nose/nose-scale-horiz-incr|decr': -0.1,
                     **sym('cheek/{s}-cheek-bones-incr|decr', 0.3), 'eyebrows/eyebrows-angle-up|down': 0.2},
               skin={'young_asian_male': 1.0}, brows='eyebrow012', eyes='brown', hair='#16120f', beard='none'),
    'f4': dict(race={'caucasian': 0.9, 'asian': 0.05, 'african': 0.05},
               mods={'head/head-rectangular': 0.35, 'head/head-age-incr|decr': 0.4, 'chin/chin-cleft-incr|decr': 0.4,
                     'nose/nose-scale-depth-incr|decr': 0.2, 'nose/nose-volume-incr|decr': 0.25, 'forehead/forehead-temple-decr|incr': 0.3,
                     'mouth/mouth-upperlip-volume-decr|incr': 0.2, **sym('cheek/{s}-cheek-volume-decr|incr', 0.25)},
               skin={'middleage_caucasian_male': 1.0}, brows='eyebrow009', eyes='grey', hair='#3a3029', beard='full'),
    'f5': dict(race={'caucasian': 0.6, 'african': 0.25, 'asian': 0.15},
               mods={'nose/nose-hump-incr|decr': 0.65, 'nose/nose-point-down|up': 0.35, 'nose/nose-scale-vert-incr|decr': 0.25,
                     'head/head-oval': 0.4, 'chin/chin-height-incr|decr': 0.2, 'eyebrows/eyebrows-trans-down|up': 0.35},
               skin={'young_caucasian_male': 0.55, 'middleage_african_male': 0.45}, brows='eyebrow005', eyes='brownlight',
               hair='#14100d', beard='short'),
    'f6': dict(race={'caucasian': 0.95, 'asian': 0.05},
               mods={'head/head-oval': 0.2, 'nose/nose-scale-horiz-incr|decr': -0.2, 'nose/nose-point-up|down': 0.15,
                     'mouth/mouth-scale-horiz-incr|decr': -0.1, 'chin/chin-prominent-incr|decr': 0.2, 'neck/neck-scale-horiz-incr|decr': 0.1},
               skin={'young_caucasian_male': 1.0}, brows='eyebrow003', eyes='bluegreen', hair='#4a3826', beard='stubble'),
}

# Bones del rig game_engine → nombres del runtime (SoldierAvatar espera 'root' y 'Head')
RENAME = {'Root': 'root', 'head': 'Head'}


def shape_only(d, co, mask):
    """Quita a un campo de desplazamiento la parte rígida + escala uniforme de la cabeza (Procrustes): los
    targets de raza cambian la estatura y moverían o escalarían la cabeza entera respecto al cuello común."""
    sel = mask > 0.98
    p0 = co[sel]
    p1 = p0 + d[sel]
    c0, c1 = p0.mean(axis=0), p1.mean(axis=0)
    A, Bm = p0 - c0, p1 - c1
    U, S, Vt = np.linalg.svd(Bm.T @ A)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ D @ Vt                     # rota p1 → p0
    s = np.sqrt((A ** 2).sum() / max((Bm ** 2).sum(), 1e-12))
    p1n = c0 + s * ((co + d - c1) @ R)  # (R aplicado como fila: x @ R == (R.T x)ᵀ)
    return p1n - co


def bone_order(rig):
    order, seen = [], set()

    def visit(n):
        if n in seen:
            return
        p = rig[n].get('parent') or None
        if p:
            visit(p)
        seen.add(n)
        order.append(n)
    for n in rig:
        visit(n)
    return order


def build():
    B = MD.base()
    body_faces = B.groups['body']
    rig = MD.load_rig('game_engine')
    weights = MD.load_weights('game_engine')
    bones_mh = bone_order(rig)
    bones = [RENAME.get(b, b) for b in bones_mh]

    # ---- cuerpo común
    co_common = MD.apply_targets(B.v, MD.macro_targets(**BODY))
    J = MD.rig_joints(rig, co_common, B)
    bl_common = MD.mh_to_blender(co_common)
    body_vi = B.group_verts('body')
    zmin = bl_common[body_vi, 2].min()
    shift = np.array([0.0, 0.0, SOLE - zmin])
    bl_common += shift

    # ---- máscara de cabeza (para raza/cara por variante): 0 en el cuello bajo, 1 en la cabeza
    neck_z = (MD.mh_to_blender(J['neck_01'][0]) + shift)[2]
    head_z = (MD.mh_to_blender(J['head'][0]) + shift)[2]
    z = bl_common[:, 2]
    y = bl_common[:, 1]
    # plano inclinado: más bajo delante (bajo la mandíbula) que detrás
    zz = z + 0.25 * y
    mask = CL.smoothstep(neck_z + 0.03, head_z + 0.01, zz)

    # ---- esqueleto
    bl_bones = []
    for n in bones_mh:
        h, t, roll, parent = J[n]
        bl_bones.append((RENAME.get(n, n), MD.mh_to_blender(h) + shift, MD.mh_to_blender(t) + shift, roll,
                         RENAME.get(parent, parent) if parent else None))
    arm = CL.make_armature('Armature', bl_bones)
    W_all = MD.weight_matrix(weights, len(B.v), bones_mh)

    # ---- malla del cuerpo completa (común): base de uniforme, manos y pies
    co_b, faces_b, uvs, uvf_b, vmap = CL.submesh(bl_common, B.fv, B.ft, B.vt, body_faces)
    body = CL.mesh_object('BodyMH', co_b, faces_b, uvs, uvf_b)
    CL.set_weights(body, bones, W_all[vmap])
    CL.bind(body, arm)
    body['vmap'] = vmap.tolist()

    # ---- cabezas por variante
    info = {'sole': SOLE, 'neck_z': float(neck_z), 'head_z': float(head_z), 'shift': shift.tolist(), 'faces': {}}
    race0 = BODY['race']
    for fid, F in FACES.items():
        # targets de raza: diferencia respecto al cuerpo común, enmascarada a la cabeza; modificadores de cara
        tg = []
        for r in ('african', 'asian', 'caucasian'):
            dw = F['race'].get(r, 0.0) - race0.get(r, 0.0)
            if abs(dw) > 1e-4:
                tg.append((f'macrodetails/{r}-male-young.target', dw))
        d_race = shape_only(MD.apply_targets(np.zeros_like(B.v), tg), co_common, mask)
        d_mods = MD.apply_targets(np.zeros_like(B.v), MD.modifier_targets(F['mods']))
        co_f = co_common + (d_race + d_mods) * mask[:, None]
        bl_f = MD.mh_to_blender(co_f) + shift
        ob = CL.mesh_object(f'HeadFull_{fid}', bl_f[body_vi], faces_b, uvs, uvf_b)
        CL.set_weights(ob, bones, W_all[vmap])
        CL.bind(ob, arm)
        ob.hide_render = True
        # proxies: ojos, cejas, pestañas
        for kind, path in (('Eyes', os.path.join(MD.SYS, 'eyes', 'high-poly', 'high-poly.mhclo')),
                           ('Brows', os.path.join(MD.SYS, 'eyebrows', F['brows'], F['brows'] + '.mhclo')),
                           ('Lashes', os.path.join(MD.SYS, 'eyelashes', 'eyelashes01', 'eyelashes01.mhclo'))):
            clo = MD.Mhclo(path)
            pos = MD.mh_to_blender(clo.fit(co_f)) + shift
            o = clo.obj
            fids = list(range(len(o.fv)))
            if kind == 'Eyes':
                # sin la cáscara de la córnea (en MakeHuman es transparente): el globo ocular ya lleva el iris
                fids = [i for i in fids if not (o.vt[o.ft[i]][:, 0].mean() > 0.85 and o.vt[o.ft[i]][:, 1].mean() < 0.15)]
            pco, pf, _, puvf, pmap = CL.submesh(pos, o.fv, o.ft, o.vt, fids)
            pob = CL.mesh_object(f'{kind}_{fid}', pco, pf, o.vt, puvf)
            CL.set_weights(pob, bones, MD.proxy_weights(clo, W_all)[pmap])
            CL.bind(pob, arm)
            pob['tex'] = (os.path.join(os.path.dirname(path), F['brows'] + '.png') if kind == 'Brows' else
                          os.path.join(os.path.dirname(path), 'eyelashes01.png') if kind == 'Lashes' else
                          os.path.join(MD.SYS, 'eyes', 'materials', F['eyes'] + '_eye.png'))
        info['faces'][fid] = {k: v for k, v in F.items() if k != 'mods'}
    arm['info'] = json.dumps(info)
    return arm, body, info


# ------------------------------------------------------------------ previsualización (piel MakeHuman tal cual)
def skin_mat(name, skin):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes['Principled BSDF']
    imgs = []
    col = None
    for k, w in skin.items():
        d = os.path.join(MD.SYS, 'skins', k)
        f = [x for x in os.listdir(d) if x.endswith('.png')][0]
        img = bpy.data.images.load(os.path.join(d, f), check_existing=True)
        n = t.nodes.new('ShaderNodeTexImage')
        n.image = img
        if col is None:
            col = n.outputs['Color']
            acc = w
        else:
            mx = t.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.inputs[0].default_value = w / (acc + w)
            t.links.new(col, mx.inputs[6])
            t.links.new(n.outputs['Color'], mx.inputs[7])
            col = mx.outputs[2]
            acc += w
    t.links.new(col, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.5
    p.inputs['Subsurface Weight'].default_value = 0.25
    p.inputs['Subsurface Radius'].default_value = (0.012, 0.005, 0.003)
    p.inputs['Subsurface Scale'].default_value = 1.0
    return m


def tex_mat(name, path, rough=0.5, alpha=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes['Principled BSDF']
    n = t.nodes.new('ShaderNodeTexImage')
    n.image = bpy.data.images.load(path, check_existing=True)
    t.links.new(n.outputs['Color'], p.inputs['Base Color'])
    if alpha:
        t.links.new(n.outputs['Alpha'], p.inputs['Alpha'])
    p.inputs['Roughness'].default_value = rough
    return m


def preview(prefix, info):
    CL.setup_render(samples=40, res=(900, 1200))
    CL.studio(sun_energy=3.0)
    cam = CL.camera((1.2, -3.4, 1.1), (0, 0, 0.92), 55)
    body = bpy.data.objects['BodyMH']
    for fid, F in FACES.items():
        mat = skin_mat(f'Skin_{fid}', F['skin'])
        h = bpy.data.objects[f'HeadFull_{fid}']
        h.data.materials.append(mat)
        for k in ('Eyes', 'Brows', 'Lashes'):
            o = bpy.data.objects[f'{k}_{fid}']
            o.data.materials.append(tex_mat(f'M_{k}_{fid}', o['tex'], 0.08 if k == 'Eyes' else 0.6, k != 'Eyes'))
    body.hide_render = True
    for fid in FACES:
        for o in bpy.data.objects:
            if o.name.endswith('_' + fid):
                o.hide_render = False
            elif any(o.name.startswith(p) for p in ('HeadFull_', 'Eyes_', 'Brows_', 'Lashes_')):
                o.hide_render = True
        if fid == 'f1':
            CL.aim(cam, (1.0, -3.6, 1.05), (0, 0, 0.92), 50)
            CL.render(f'{prefix}_body_front.jpg')
            CL.aim(cam, (-1.6, 3.0, 1.2), (0, 0, 0.92), 50)
            CL.render(f'{prefix}_body_back.jpg')
        hz = info['head_z']
        CL.aim(cam, (0.28, -0.62, hz + 0.1), (0, 0, hz + 0.08), 70)
        CL.render(f'{prefix}_face_{fid}.jpg')


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm, body, info = build()
    print('INFO', json.dumps({k: v for k, v in info.items() if k != 'faces'}))
    for o in bpy.data.objects:
        if o.type == 'MESH':
            print('MESH', o.name, len(o.data.vertices), CL.tri_count(o))
    out = arg('--out')
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=out)
    pv = arg('--preview')
    if pv:
        preview(pv, info)
