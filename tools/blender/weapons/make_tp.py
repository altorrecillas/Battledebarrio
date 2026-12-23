"""
make_tp.py - third-person LOD generated from a weapon's first-person GLB.

    blender -b --factory-startup -P make_tp.py -- <wid> [--tris 5000] [--res 1024] [--norender]

1. imports public/assets/weapons/<wid>.glb (the FP model), drops the arms, Lens and Reticle
2. joins every remaining part (world space = weapon space, so origin/axes are unchanged)
3. culls faces that cannot be seen from outside (ray visibility from 64 directions)
4. drops tiny loose parts (pins, screws) and decimates (collapse) to the triangle budget
5. unwraps ONE atlas and bakes base colour, ORM and tangent normals from the FP model
   (Cycles selected-to-active), exports public/assets/weapons/tp/<wid>_tp.glb:
       <wid>_tp (root, identity) -> TP (single mesh, single material M_<wid>_tp)
                                 -> Muzzle, LeftHand, Eject (empties, same positions as FP)
6. re-imports the file, checks it and stores a "tp" entry in weapons_manifest.json,
   renders docs/renders/weapons/<wid>_tp.png
"""
import os
import sys
import math
import time
import json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import bmesh
from math import radians, sqrt, pi, cos, sin
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import bdb_lib as L

ARGS = L.script_args()
WID = ARGS[0]
TRIS = int(ARGS[ARGS.index('--tris') + 1]) if '--tris' in ARGS else 5000
RES = int(ARGS[ARGS.index('--res') + 1]) if '--res' in ARGS else 1024
NORENDER = '--norender' in ARGS
TP_DIR = os.path.join(L.OUT_DIR, 'tp')
BUILD = os.path.join(L.BUILD, WID, 'tp')


def fib_dirs(n):
    out = []
    ga = pi * (3 - sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = sqrt(max(0.0, 1 - z * z))
        out.append(Vector((r * cos(ga * i), r * sin(ga * i), z)))
    return out


def cull_hidden(ob, ndirs=64):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    dirs = fib_dirs(ndirs)
    kill = []
    for f in bm.faces:
        n = f.normal
        if f.calc_area() < 1e-12:
            kill.append(f)
            continue
        c = f.calc_center_median()
        o = c + n * 2e-5
        vis = False
        for d in dirs:
            if d.dot(n) < 0.08:
                continue
            hit = bvh.ray_cast(o + d * 2e-5, d, 2.0)
            if hit[0] is None:
                vis = True
                break
        if not vis:
            kill.append(f)
    n0 = len(bm.faces)
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(me)
    bm.free()
    L.log('tp: culled %d / %d hidden faces' % (len(kill), n0))


def drop_small_parts(ob, min_diag=0.009):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen = set()
    kill = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        comp = []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            comp.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    stack.append(y)
        xs = [p.co for p in comp]
        mn = Vector((min(p.x for p in xs), min(p.y for p in xs), min(p.z for p in xs)))
        mx = Vector((max(p.x for p in xs), max(p.y for p in xs), max(p.z for p in xs)))
        if (mx - mn).length < min_diag:
            kill += comp
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(me)
    bm.free()
    L.log('tp: dropped %d verts of small loose parts' % len(kill))


def decimate_to(ob, target):
    for it in range(4):
        cur = L.tri_count(ob)
        if cur <= target * 1.02:
            break
        m = ob.modifiers.new('dec', 'DECIMATE')
        m.decimate_type = 'COLLAPSE'
        m.ratio = max(0.01, min(1.0, target / cur * (0.995 if it == 0 else 0.98)))
        m.use_collapse_triangulate = True
        L.apply_all(ob)
    L.log('tp: decimated to %d tris (target %d)' % (L.tri_count(ob), target))


def find_tex(mat):
    """(base_image_node, orm_image_node) of an imported glTF material."""
    base = orm = None
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return None, None, None
    for l in nt.links:
        if l.to_node == bsdf and l.to_socket.name == 'Base Color' and l.from_node.type == 'TEX_IMAGE':
            base = l.from_node
        if l.to_node == bsdf and l.to_socket.name in ('Roughness', 'Metallic'):
            fn = l.from_node
            if fn.type in ('SEPARATE_COLOR', 'SEPRGB', 'SEPARATE_RGB'):
                for l2 in nt.links:
                    if l2.to_node == fn and l2.from_node.type == 'TEX_IMAGE':
                        orm = l2.from_node
    return bsdf, base, orm


def main():
    t0 = time.time()
    L.reset_scene()
    src = os.path.join(L.OUT_DIR, WID + '.glb')
    bpy.ops.import_scene.gltf(filepath=src)
    bpy.context.view_layer.update()
    pts = {n: bpy.data.objects[n].matrix_world.translation.copy() for n in ('Muzzle', 'LeftHand', 'Eject', 'Tip')
           if n in bpy.data.objects}
    high = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('Arm')
            and o.name not in ('Lens', 'Reticle')]
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o not in high:
            bpy.data.objects.remove(o, do_unlink=True)
    n_high = sum(L.tri_count(o) for o in high)
    # ---- low poly
    parts = []
    for o in high:
        c = o.copy()
        c.data = o.data.copy()
        L.link(c)
        c.parent = None
        c.matrix_world = o.matrix_world.copy()
        c.data.transform(c.matrix_world)
        c.matrix_world = Matrix.Identity(4)
        parts.append(c)
    low = L.join(parts, 'TP')
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bm.to_mesh(low.data)
    bm.free()
    if low.data.has_custom_normals:
        with bpy.context.temp_override(object=low, active_object=low):
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
    cull_hidden(low)
    drop_small_parts(low)
    decimate_to(low, TRIS)
    low.data.shade_smooth()
    low.data.set_sharp_from_angle(angle=radians(38))
    for uv in list(low.data.uv_layers):
        low.data.uv_layers.remove(uv)
    low.data.materials.clear()
    bake_mat = bpy.data.materials.new('TP_BAKE')
    bake_mat.use_nodes = True
    tnode = bake_mat.node_tree.nodes.new('ShaderNodeTexImage')
    bake_mat.node_tree.nodes.active = tnode
    low.data.materials.append(bake_mat)
    L.uv_atlas([low], res=RES, margin_frac=6.0 / RES)
    # ---- bake high -> low
    L.setup_cycles(samples=4, denoise=False)
    sc = bpy.context.scene
    imgs = {'base': L.new_image(WID + '_tp_base', RES, 'sRGB'),
            'orm': L.new_image(WID + '_tp_orm', RES, 'Non-Color'),
            'normal': L.new_image(WID + '_tp_normal', RES, 'Non-Color')}
    mats = L.objs_materials(high)
    info = {}
    for m in mats:
        bsdf, base, orm = find_tex(m)
        nt = m.node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        em = nt.nodes.new('ShaderNodeEmission')
        info[m.name] = (bsdf, base, orm, out, em)
    for key in ('base', 'orm', 'normal'):
        for m in mats:
            bsdf, base, orm, out, em = info[m.name]
            nt = m.node_tree
            if key == 'normal':
                nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
                continue
            srcn = base if key == 'base' else orm
            if srcn is not None:
                nt.links.new(srcn.outputs['Color'], em.inputs['Color'])
            else:
                em.inputs['Color'].default_value = (0.05, 0.05, 0.05, 1) if key == 'base' else (1, 0.6, 0, 1)
            nt.links.new(em.outputs[0], out.inputs['Surface'])
        tnode.image = imgs[key]
        L.select_only(high + [low], active=low)
        t = time.time()
        L.gpu_retry(lambda: bpy.ops.object.bake(
            type='EMIT' if key != 'normal' else 'NORMAL', use_selected_to_active=True,
            cage_extrusion=0.0035, max_ray_distance=0.02, margin=6, margin_type='EXTEND',
            use_clear=True, normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y',
            normal_b='POS_Z', target='IMAGE_TEXTURES'), 'tp bake')
        L.log('tp: bake %s %.1fs' % (key, time.time() - t))
    os.makedirs(BUILD, exist_ok=True)
    paths = {k: L.save_png(img, os.path.join(BUILD, '%s_tp_%s.png' % (WID, k))) for k, img in imgs.items()}
    for o in high:
        bpy.data.objects.remove(o, do_unlink=True)
    mat = L.make_gltf_material('M_%s_tp' % WID, paths)
    L.assign_mat(low, mat)
    # ---- hierarchy + export
    for o in list(bpy.data.objects):
        if o != low:
            bpy.data.objects.remove(o, do_unlink=True)
    root = L.empty(WID + '_tp')
    L.parent_keep(low, root)
    for k, p in pts.items():
        e = L.empty(k, p, size=0.01)
        L.parent_keep(e, root)
    os.makedirs(TP_DIR, exist_ok=True)
    path = os.path.join(TP_DIR, WID + '_tp.glb')
    L.export_glb(root, path, quality=85)
    # ---- verify (JSON + fresh import)
    js = L.read_glb_json(path)
    names = [n.get('name') for n in js['nodes']]
    meshes = js.get('meshes', [])
    tris = 0
    for me in meshes:
        for pr in me['primitives']:
            acc = js['accessors'][pr['indices']]
            tris += acc['count'] // 3
    problems = []
    if len(meshes) != 1:
        problems.append('expected 1 mesh, got %d' % len(meshes))
    if len(js.get('materials', [])) != 1:
        problems.append('expected 1 material, got %d' % len(js.get('materials', [])))
    if js['scenes'][0]['nodes'] and names[js['scenes'][0]['nodes'][0]] != WID + '_tp':
        problems.append('root node name')
    L.reset_scene()
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    imp = {o.name: o for o in bpy.data.objects}
    for k, p in pts.items():
        if k not in imp or (imp[k].matrix_world.translation - p).length > 1e-4:
            problems.append('point %s moved' % k)
    size_kb = os.path.getsize(path) / 1024
    L.log('tp: %s  tris %d  size %.1f KB  nodes %s  %s' % (path, tris, size_kb, names,
                                                          'OK' if not problems else problems))
    data = json.load(open(L.MANIFEST)) if os.path.exists(L.MANIFEST) else {}
    entry = data.get(WID, {'file': WID + '.glb'})
    entry['tp'] = {'file': 'tp/%s_tp.glb' % WID, 'tris': tris, 'sizeKB': round(size_kb, 1),
                   'nodes': [n for n in names if n], 'texture': '%d base/normal/ORM (webp), 1 material' % RES,
                   'checks': 'ok' if not problems else problems}
    L.update_manifest(WID, entry)
    if not NORENDER:
        sc = L.setup_cycles(samples=64, denoise=True)
        mesh = imp['TP']
        mn, mx = L.bbox_objs([mesh])
        ctr = (mn + mx) / 2
        L.make_world('studio', rot_z=140)
        d = Vector((-1.0, 0.85, 0.55)).normalized()
        dist = L.frame_dist(mn, mx, -d, 70, margin=1.0)
        L.make_camera('CamTP', ctr + d * dist, ctr, lens=70)
        sc.view_settings.view_transform = 'AgX'
        L.render_still(os.path.join(L.RENDER_DIR, WID + '_tp.png'), res=(1200, 675), samples=64)
    L.log('tp done in %.1fs (FP %d tris -> TP %d tris)' % (time.time() - t0, n_high, tris))


if __name__ == '__main__':
    main()
