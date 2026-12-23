# Battle de Barrio - soldado realista (base MakeHuman CC0). Construcción por etapas:
#
#   blender -b --factory-startup -P tools/characters/blender/build_human.py -- --stage geo  --work DIR
#   blender -b --factory-startup -P tools/characters/blender/build_human.py -- --stage bake --work DIR
#   python3 -I tools/characters/synth_textures.py --work DIR            (texturas de uniforme y caras)
#   blender -b --factory-startup -P tools/characters/blender/build_human.py -- --stage export --work DIR [--preview P]
#
#   geo:    cuerpo + esqueleto + uniforme + botas + cabezas por cara + ojos/cejas/pestañas + equipo, pesos,
#           atlas UV (uniforme, cabeza, equipo) → DIR/geo.blend y DIR/*.npz para la síntesis de texturas
#   bake:   oclusión ambiental (Cycles) de uniforme y caras + atlas del equipo por equipo (color/normal/ORM/alfa)
#   export: GLB (public/assets/characters/soldier.glb) con LOD1/LOD2, manifiesto y texturas JPG/WebP
import bpy, bmesh, sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector
import char_lib as CL
import hs_body as HB
import hs_fields as HF
import hs_outfit as HO
import hs_gear as HG
import hs_tex as HT

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
OUT_CHAR = os.path.join(ROOT, 'public', 'assets', 'characters')


def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        return ARGS[i + 1] if i + 1 < len(ARGS) and not ARGS[i + 1].startswith('--') else True
    return default


# variantes: cara + piezas. Las caras visibles llevan el pelo / barba de su cara.
CORE = ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_Armband', 'G_Collar']
VARIANTS = {
    'lobos_asalto': dict(team='A', face='f1', pieces=CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Radio', 'G_Helmet',
                                                             'G_HeadsetH', 'G_CargoL']),
    'lobos_operador': dict(team='A', face='f4', pieces=CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Cap', 'G_Headset',
                                                               'G_CargoL']),
    'lobos_fusilero': dict(team='A', face='f2', pieces=CORE + ['G_KneePads', 'G_CargoL', 'G_CargoR', 'G_Helmet', 'G_HeadsetH',
                                                               'G_GaiterDown', 'G_Pack']),
    'cuervos_asalto': dict(team='B', face='f5', pieces=CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_CargoL', 'G_Helmet',
                                                               'G_Gaiter', 'G_Glasses', 'G_Pack']),
    'cuervos_operador': dict(team='B', face='f3', pieces=CORE + ['G_KneePads', 'G_CargoL', 'G_CargoR', 'G_Cap', 'G_Headset',
                                                                 'G_GaiterDown', 'G_Radio']),
    'cuervos_fusilero': dict(team='B', face='f6', pieces=CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Helmet',
                                                                 'G_HeadsetH', 'G_Balaclava', 'G_CargoL']),
}
BALACLAVA_FACE = 'f6'
# piezas que tapan pelo (casco / gorra) y piezas que tapan la boca o toda la cara
HAIR_HIDDEN_BY = ('G_Balaclava',)
BEARD_HIDDEN_BY = ('G_Gaiter', 'G_Balaclava')

PALETTE = {
    'shirt': '#59616b', 'pants': '#4b525c', 'gear': '#2e333a', 'hard': '#3d454f', 'poly': '#1b1c1e', 'accent': '#2f6bff',
    'lens': '#101418', 'knit': '#1c1d1f', 'scarf': '#6e6252', 'metal': '#5a5d61', 'velcro': '#3a3f46', 'cap': '#4b525c',
}


def flat_mats():
    M = {}
    for k, v in PALETTE.items():
        m = bpy.data.materials.new('M_' + k)
        m.use_nodes = True
        p = m.node_tree.nodes['Principled BSDF']
        c = HT.srgb_to_lin(HT.hex_rgb(v))
        p.inputs['Base Color'].default_value = (*c, 1)
        p.inputs['Roughness'].default_value = {'lens': 0.08, 'poly': 0.45, 'hard': 0.55, 'metal': 0.35}.get(k, 0.86)
        p.inputs['Metallic'].default_value = {'metal': 0.9, 'lens': 0.3}.get(k, 0.0)
        M[k] = m
    return M


# ------------------------------------------------------------------ etapa geo
def head_object(D, fid, head_f, name):
    co_h, f_h, uvs, uvf, vm = CL.submesh(D.faces[fid]['co'], D.B.fv, D.B.ft, D.B.vt, head_f)
    ob = CL.mesh_object(name, co_h, f_h, uvs, uvf, uv_name='mh')
    ob['vmap'] = vm.tolist()
    return ob, vm


def proxy_object(D, fid, kind, name):
    p = D.faces[fid]['prox'][kind]
    keep = list(range(len(p['fv'])))
    if kind == 'Eyes':
        # solo la mitad delantera de cada globo ocular (la de atrás nunca se ve): menos triángulos y atlas
        pos = np.asarray(p['pos'])
        cy = {sgn: pos[np.sign(pos[:, 0]) == sgn, 1].mean() for sgn in (-1.0, 1.0)}
        keep = [i for i, f in enumerate(p['fv'])
                if min(pos[v, 1] - cy[float(np.sign(pos[v, 0]) or 1.0)] for v in f) < 0.004]
    co, faces, uvs, uvf, pm = CL.submesh(p['pos'], p['fv'], p['ft'], p['vt'], keep)
    ob = CL.mesh_object(name, co, faces, uvs, uvf, uv_name='mh')
    ob['tex'] = p['tex']
    return ob, p['W'][pm]


def pack_uv(objs, uv_src, uv_dst, margin=0.004, rotate=True):
    for o in objs:
        me = o.data
        if uv_dst not in me.uv_layers:
            src = me.uv_layers[uv_src]
            dst = me.uv_layers.new(name=uv_dst)
            a = np.empty(len(src.data) * 2, dtype=np.float32)
            src.data.foreach_get('uv', a)
            dst.data.foreach_set('uv', a)
        me.uv_layers.active = me.uv_layers[uv_dst]
    CL.deselect_all()
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    try:
        bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=rotate, margin=margin, shape_method='CONCAVE')
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=rotate, margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')


def copy_uv(src_ob, dst_ob, name):
    s = src_ob.data.uv_layers[name]
    if name not in dst_ob.data.uv_layers:
        dst_ob.data.uv_layers.new(name=name)
    a = np.empty(len(s.data) * 2, dtype=np.float32)
    s.data.foreach_get('uv', a)
    dst_ob.data.uv_layers[name].data.foreach_set('uv', a)


def weight_source(objs, name='_wsrc'):
    """Copia unida de varias mallas con grupos de vértices (para transferir pesos al equipo)."""
    cps = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        CL.link(c)
        for m in list(c.modifiers):
            c.modifiers.remove(m)
        c.parent = None
        cps.append(c)
    CL.activate(cps[0])
    for c in cps:
        c.select_set(True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    return ob


def stage_geo(work):
    import soldier_gear as SG
    t0 = time.time()
    D = HB.Data()
    sk = HF.Skel(D.J)
    arm = HB.make_rig(D)
    bones = D.bones
    # uniforme
    outfit, reg, head_f, outfit_f, vmap = HO.build_outfit(D, sk)
    CL.set_weights(outfit, bones, D.W[vmap])
    CL.bind(outfit, arm)
    # botas
    boots = HO.build_boots(D, sk)
    legv = D.body_vi[D.co[D.body_vi, 2] < 0.45]
    CL.set_weights(boots, bones, CL.transfer_weights_nearest(boots, D.co[legv], D.W[legv], k=6))
    CL.bind(boots, arm)
    print('uniforme', CL.tri_count(outfit), 'botas', CL.tri_count(boots), round(time.time() - t0, 1))
    # cabezas y proxies por cara
    # la cabeza baja un poco más que el uniforme: el borde dentado queda dentro del cuello de la camisa
    head_f = [fi for fi in D.body_faces if D.zz[D.B.fv[fi]].min() > D.neck_z - 0.012]
    heads = {}
    for fid in D.faces:
        h, vm = head_object(D, fid, head_f, f'Head_{fid}')
        CL.set_weights(h, bones, D.W[vm])
        CL.bind(h, arm)
        heads[fid] = h
        for kind in ('Eyes', 'Brows', 'Lashes'):
            p, W = proxy_object(D, fid, kind, f'{kind}_{fid}')
            CL.set_weights(p, bones, W)
            CL.bind(p, arm)
    print('cabeza', CL.tri_count(heads['f1']), round(time.time() - t0, 1))
    # equipo
    L = HG.Marks(D, sk, list(heads.values()))
    M = flat_mats()
    pieces = HG.build(D, sk, L, outfit, list(heads.values()), M, heads[BALACLAVA_FACE])
    wsrc = weight_source([outfit, heads[BALACLAVA_FACE]])
    for k in ('G_Helmet', 'G_Cap', 'G_Headset', 'G_HeadsetH', 'G_Glasses'):
        SG.set_rigid_weights(pieces[k], 'Head')
    for k, rig in (('G_PlateFront', 0.55), ('G_PlateBack', 0.55), ('G_Cummerbund', 0.25), ('G_Straps', 0.1),
                   ('G_Belt', 0.5), ('G_Holster', 0.95), ('G_LegStraps', 0.2), ('G_KneePads', 0.6),
                   ('G_Collar', 0.0), ('G_Armband', 0.3), ('G_Radio', 0.9), ('G_Pack', 0.9),
                   ('G_Gaiter', 0.0), ('G_GaiterDown', 0.0), ('G_CargoL', 0.85), ('G_CargoR', 0.85),
                   ('G_Balaclava', 0.0)):
        SG.transfer_weights(pieces[k], wsrc, rigidity=rig)
    # tela y equipo no parpadean: el peso de ojos/párpados copiado de la cara pasa a Head
    face_bones = [b[0] for b in HB.Data.FACE_BONES]
    for o in pieces.values():
        vgs = [o.vertex_groups.get(n) for n in face_bones]
        vgs = [g for g in vgs if g is not None]
        if not vgs:
            continue
        hg = o.vertex_groups.get('Head') or o.vertex_groups.new(name='Head')
        for v in o.data.vertices:
            add = 0.0
            for g in v.groups:
                if o.vertex_groups[g.group].name in face_bones:
                    add += g.weight
            if add > 0:
                hg.add([v.index], add, 'ADD')
        for g in vgs:
            o.vertex_groups.remove(g)
    # el pasamontañas sale de la cabeza: conserva sus grupos; quitar modificadores copiados
    for o in pieces.values():
        for m in list(o.modifiers):
            o.modifiers.remove(m)
        CL.bind(o, arm)
    bpy.data.objects.remove(wsrc)
    print('equipo', {k: CL.tri_count(o) for k, o in pieces.items()}, round(time.time() - t0, 1))
    # ---- atlas UV
    pack_uv([outfit, boots], 'mh', 'atlas', margin=0.003)
    pack_uv([heads['f1']], 'mh', 'atlas', margin=0.004)
    for fid, h in heads.items():
        if fid != 'f1':
            copy_uv(heads['f1'], h, 'atlas')
    # metadatos
    info = dict(sole=HB.SOLE, neck_z=D.neck_z, head_z=D.head_z, waist_z=sk.waist_z,
                marks=dict(eye_z=L.eye_z, eye_y=L.eye_y, eye_x=L.eye_x, head_c=list(L.head_c), crown_z=L.crown_z,
                           ear=[L.ear_x, L.ear_y, L.ear_z]),
                faces={f: {k: v for k, v in D.faces[f]['spec'].items() if k != 'mods'} for f in D.faces},
                variants=VARIANTS)
    arm['info'] = json.dumps(info)
    os.makedirs(work, exist_ok=True)
    export_synth_data(work, D, sk, outfit, boots, heads, info)
    # ninguna isla cerrada con las caras hacia dentro (equipo, uniforme, botas, cabezas, ojos…): falla si vuelve a pasar
    SG.check_orientation([o for o in bpy.data.objects if o.type == 'MESH'], strict=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, 'geo.blend'))
    print('GEO OK', round(time.time() - t0, 1))


def mesh_arrays(ob, uv_name):
    uv, tris, poly = HT.loop_tris(ob, uv_name)
    co = CL.get_co(ob)
    nrm = CL.vnormals(ob)
    reg = None
    if 'region' in ob.data.attributes:
        r = np.zeros(len(ob.data.polygons), dtype=np.int32)
        ob.data.attributes['region'].data.foreach_get('value', r)
        reg = r[poly]
    return uv, tris, co, nrm, reg


def export_synth_data(work, D, sk, outfit, boots, heads, info):
    # uniforme: uniforme + botas en un solo conjunto
    parts = [mesh_arrays(outfit, 'atlas'), mesh_arrays(boots, 'atlas')]
    uvs, tris, cos, nrms, regs = [], [], [], [], []
    off = 0
    for uv, tr, co, nr, rg in parts:
        uvs.append(uv)
        tris.append(tr + off)
        cos.append(co)
        nrms.append(nr)
        regs.append(rg)
        off += len(co)
    J = {k: np.concatenate([np.asarray(v[0]), np.asarray(v[1])]) for k, v in D.J.items()}
    np.savez_compressed(os.path.join(work, 'uniform.npz'), uv=np.concatenate(uvs), tris=np.concatenate(tris),
                        co=np.concatenate(cos), nrm=np.concatenate(nrms), reg=np.concatenate(regs),
                        jnames=np.array(list(J.keys())), jvals=np.array(list(J.values())))
    # cabezas: misma topología; UV del atlas y UV de MakeHuman por esquina
    h0 = heads['f1']
    uv, tris, poly = HT.loop_tris(h0, 'atlas')
    uvmh, _, _ = HT.loop_tris(h0, 'mh')
    d = dict(uv=uv, uvmh=uvmh, tris=tris)
    for fid, h in heads.items():
        d['co_' + fid] = CL.get_co(h)
        d['nrm_' + fid] = CL.vnormals(h)
    # puntos de referencia de MakeHuman (cubos de articulación) en cada cara
    for g in ('joint-mouth', 'joint-jaw', 'joint-l-eye', 'joint-r-eye', 'joint-head-2', 'joint-head', 'joint-neck'):
        vi = D.B.group_verts(g)
        for fid in heads:
            d[f'mk_{g}_{fid}'] = D.faces[fid]['co'][vi].mean(axis=0)
    np.savez_compressed(os.path.join(work, 'heads.npz'), **d)
    with open(os.path.join(work, 'info.json'), 'w') as f:
        json.dump(info, f, indent=1)


# ------------------------------------------------------------------ etapa bake
TEAM_KEY = {'A': 'lobos', 'B': 'cuervos'}
PROXY = ('Eyes', 'Brows', 'Lashes')
UV_BOOST = {'Eyes': 4.0, 'Brows': 3.5, 'Lashes': 3.0}        # más resolución de atlas para ojos y cejas


def is_gear(o):
    return o.type == 'MESH' and (o.name.startswith('G_') or o.name.split('_')[0] in PROXY)


def ao_bake(objs, occluders, path, res=1024, samples=64, dist=0.2):
    sc = bpy.context.scene
    sc.cycles.samples = samples
    if sc.world is None:
        sc.world = bpy.data.worlds.new('W')
    sc.world.light_settings.distance = dist
    img = bpy.data.images.new(os.path.basename(path), res, res, alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    mat = bpy.data.materials.new('BakeTarget')
    mat.use_nodes = True
    nd = mat.node_tree.nodes.new('ShaderNodeTexImage')
    nd.image = img
    mat.node_tree.nodes.active = nd
    keep = set(objs) | set(occluders)
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.hide_render = o not in keep
    saved = {}
    for o in objs:
        saved[o.name] = list(o.data.materials)
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.data.uv_layers.active = o.data.uv_layers['atlas']
    CL.deselect_all()
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type='AO', margin=16, use_clear=True, target='IMAGE_TEXTURES')
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    for o in objs:
        o.data.materials.clear()
        for m in saved[o.name]:
            o.data.materials.append(m)
    for o in bpy.data.objects:
        o.hide_render = False


def uv_density(o, layer):
    me = o.data
    uvl = me.uv_layers[layer].data
    a3 = auv = 0.0
    for p in me.polygons:
        a3 += p.area
        u = [uvl[i].uv for i in p.loop_indices]
        for k in range(1, len(u) - 1):
            auv += abs((u[k][0] - u[0][0]) * (u[k + 1][1] - u[0][1]) - (u[k + 1][0] - u[0][0]) * (u[k][1] - u[0][1])) * 0.5
    return math.sqrt(auv / max(a3, 1e-12))


def gear_atlas_uv(gobjs, margin=0.003):
    for o in gobjs:
        me = o.data
        if len(me.uv_layers) and me.uv_layers[0].name != 'atlas':
            me.uv_layers[0].name = 'orig'
        if 'atlas' not in me.uv_layers:
            me.uv_layers.new(name='atlas')
        me.uv_layers.active = me.uv_layers['atlas']
    CL.deselect_all()
    for o in gobjs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = gobjs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0035, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    ref = uv_density(next(o for o in gobjs if o.name == 'G_PlateFront'), 'atlas')
    for o in gobjs:
        k = o.name.split('_')[0]
        if k not in PROXY:
            continue
        me = o.data
        uvl = me.uv_layers['atlas'].data
        f = ref * UV_BOOST[k]
        if k == 'Eyes':
            # proyección frontal: un disco por ojo, el iris sin costuras
            for p in me.polygons:
                for li in p.loop_indices:
                    c = me.vertices[me.loops[li].vertex_index].co
                    uvl[li].uv = (c.x * f, c.z * f)
        else:
            d = uv_density(o, 'atlas')
            for l in uvl:
                l.uv = l.uv * (f / d)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    try:
        bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=True, margin=margin, shape_method='CONCAVE')
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')


def stage_bake(work, res=2048, samples=12):
    import soldier_bake as BK
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    CL.use_device(sc)
    tex = os.path.join(work, 'tex')
    os.makedirs(tex, exist_ok=True)
    t0 = time.time()
    ob = bpy.data.objects
    core = [ob[k] for k in CORE + ['G_KneePads']]
    ao_bake([ob['Outfit'], ob['Boots']], core + [ob['Head_f1']], os.path.join(work, 'ao_uniform.png'))
    ao_bake([ob['Head_f1']], [ob['G_Collar'], ob['Outfit'], ob['Eyes_f1']], os.path.join(work, 'ao_head.png'))
    print('AO', round(time.time() - t0, 1))
    gobjs = sorted([o for o in ob if is_gear(o)], key=lambda o: o.name)
    info = json.loads(ob['Armature']['info'])
    extra = {}                                  # datos por material de proxy: centro de los ojos, tinte del pelo
    for o in gobjs:
        k = o.name.split('_')[0]
        if k in PROXY:
            m = bpy.data.materials.new('MI_' + o.name)
            m['img'] = o['tex']
            m['img_kind'] = k.lower()
            o.data.materials.clear()
            o.data.materials.append(m)
            fid = o.name.split('_')[1]
            if k == 'Eyes':
                co = CL.get_co(o)
                cs, rs = [], []
                for sgn in (1.0, -1.0):         # izquierdo (+X), derecho
                    q = co[np.sign(co[:, 0]) == sgn]
                    A = np.c_[2 * q, np.ones(len(q))]
                    sol = np.linalg.lstsq(A, (q ** 2).sum(1), rcond=None)[0]   # esfera por mínimos cuadrados
                    c = sol[:3]
                    cs.append(tuple(float(v) for v in c))
                    rs.append(float(np.sqrt(sol[3] + (c ** 2).sum())))
                extra[m.name] = {'eye_c': (tuple(cs), float(np.mean(rs)))}
            else:
                hc = HT.srgb_to_lin(HT.hex_rgb(info['faces'][fid]['hair']))
                kk = 0.55 if k == 'Lashes' else 1.0
                extra[m.name] = {'tint': tuple(float(v) * kk for v in hc)}
    print('ojos', {k: v['eye_c'] for k, v in extra.items() if 'eye_c' in v})
    gear_atlas_uv(gobjs)
    mats = sorted({m for o in gobjs for m in o.data.materials if m is not None}, key=lambda m: m.name)
    cache = {}

    def build(team):
        for m in mats:
            if m.name.startswith('MI_'):
                if m['img'] not in cache:
                    cache[m['img']] = bpy.data.images.load(m['img'])
                BK.gear_material(m, 'img', TEAM_KEY[team], {'img': cache[m['img']], 'img_kind': m['img_kind'],
                                                             **extra.get(m.name, {})})
            else:
                BK.gear_material(m, m.name[2:], TEAM_KEY[team])
    build('A')
    for pas, smp in (('normal', 4), ('orm', samples), ('alpha', 4)):
        img = BK.new_image('gear_' + pas, res, noncolor=True)
        BK.bake(gobjs, mats, pas, img, samples=smp, margin=8)
        BK.save_image(img, os.path.join(tex, f'gear_{pas}.png'))
        print('gear', pas, round(time.time() - t0, 1))
    for team in ('A', 'B'):
        build(team)
        img = BK.new_image('gear_color_' + team, res)
        BK.bake(gobjs, mats, 'color', img, samples=samples, margin=8)
        BK.save_image(img, os.path.join(tex, f'gear_{team}_color.png'))
        print('gear color', team, round(time.time() - t0, 1))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, 'bake.blend'))
    print('BAKE OK', round(time.time() - t0, 1))


# ------------------------------------------------------------------ etapa export
def lod_ratio(name, ntri, lod):
    k = name.split('_')[0]
    if k == 'Lashes':
        return None
    if k == 'Brows':
        return 1.0 if lod == 1 else None
    table = {'Outfit': (0.21, 0.055), 'Boots': (0.24, 0.06), 'Head': (0.25, 0.07), 'Eyes': (0.3, 0.1)}
    if k in table:
        return table[k][lod - 1]
    if name in ('G_Balaclava', 'G_Gaiter', 'G_GaiterDown'):
        return (0.24, 0.06)[lod - 1]
    if ntri < 300:
        return (0.8, 0.4)[lod - 1]
    if ntri < 900:
        return (0.45, 0.15)[lod - 1]
    return (0.28, 0.08)[lod - 1]


def make_lods(meshes):
    out = []
    for o in meshes:
        ntri = CL.tri_count(o)
        for lod in (1, 2):
            r = lod_ratio(o.name, ntri, lod)
            if r is None:
                continue
            c = o.copy()
            c.data = o.data.copy()
            c.name = f'{o.name}_LOD{lod}'
            CL.link(c)
            if r < 1.0:
                m = c.modifiers.new('LODDecimate', 'DECIMATE')
                m.decimate_type = 'COLLAPSE'
                m.ratio = r
                m.use_collapse_triangulate = True
                while c.modifiers[0].name != 'LODDecimate':
                    c.modifiers.move(len(c.modifiers) - 1, 0)
                CL.activate(c)
                bpy.ops.object.modifier_apply(modifier='LODDecimate')
            out.append(c)
    return out


def stage_export(work, out_dir=OUT_CHAR, name='soldier_hr'):
    t0 = time.time()
    arm = bpy.data.objects['Armature']
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and (is_gear(o) or o.name in ('Outfit', 'Boots')
                                                                     or o.name.startswith('Head_'))]
    for o in meshes:
        me = o.data
        for l in [l for l in me.uv_layers if l.name != 'atlas']:
            me.uv_layers.remove(l)
        if o.name.startswith('Head_'):
            uvl = me.uv_layers['atlas'].data
            a = np.empty(len(uvl) * 2, dtype=np.float32)
            uvl.foreach_get('uv', a)
            a[0::2] += 1.0                      # la cabeza usa u en [1,2]: el shader elige el atlas de cara
            uvl.foreach_set('uv', a)
        me.materials.clear()
        for k in [k for k in o.keys() if k not in ('_RNA_UI',)]:
            del o[k]
    lods = make_lods(meshes)
    import soldier_gear as SG
    SG.check_orientation(meshes, strict=True)          # LOD0: lo mismo que en geo
    SG.check_orientation(lods, strict=False)           # el diezmado puede abrir o deformar islas pequeñas: solo aviso
    allm = meshes + lods
    tris = {o.name: CL.tri_count(o) for o in allm}
    CL.deselect_all()
    arm.select_set(True)
    for o in allm:
        o.hide_set(False)
        o.hide_render = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    path = os.path.join(out_dir, name + '.glb')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=False,
                              export_skins=True, export_animations=False, export_morph=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_tangents=False,
                              export_materials='NONE', export_vertex_color='NONE', export_extras=False)
    info = json.loads(arm['info'])
    man = dict(version=2, model=name + '.glb', bones=[b.name for b in arm.data.bones], tris=tris,
               marks=info['marks'], sole=info['sole'], faces=info['faces'], variants=info['variants'],
               textures=dict(uniform='tex/uniform_{team}_color.webp', uniform_normal='tex/uniform_normal.webp',
                             uniform_orm='tex/uniform_orm.webp', head='tex/head_{face}_color.webp',
                             head_normal='tex/head_normal.webp', head_orm='tex/head_orm.webp',
                             # uniforme (mitad izquierda) + cabeza (mitad derecha) en una sola textura: el sombreador
                             # del cuerpo lee 4 texturas propias en vez de 6 (WebGPU admite 16 por sombreador)
                             body_normal='tex/body_normal.webp', body_orm='tex/body_orm.webp',
                             gear='tex/gear_{team}_color.webp', gear_normal='tex/gear_normal.webp',
                             gear_orm='tex/gear_orm.webp'))
    with open(os.path.join(out_dir, name + '_manifest.json'), 'w') as f:
        json.dump(man, f, indent=1)
    print('EXPORT OK', path, os.path.getsize(path) // 1024, 'KB', round(time.time() - t0, 1))


if __name__ == '__main__':
    stage = arg('--stage', 'geo')
    work = arg('--work', '/tmp/bdb_human')
    if stage == 'geo':
        bpy.ops.wm.read_factory_settings(use_empty=True)
        stage_geo(work)
    elif stage == 'bake':
        bpy.ops.wm.open_mainfile(filepath=os.path.join(work, 'geo.blend'))
        stage_bake(work)
    elif stage == 'export':
        bpy.ops.wm.open_mainfile(filepath=os.path.join(work, 'bake.blend'))
        out = arg('--out', OUT_CHAR)  # --out <carpeta>: exportar aparte y publicar luego todo junto (GLB + texturas)
        os.makedirs(out, exist_ok=True)
        stage_export(work, out_dir=out)
