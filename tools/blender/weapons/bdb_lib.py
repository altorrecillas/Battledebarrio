"""
bdb_lib.py - shared toolkit for the Battle de Barrio first-person weapon pipeline.

Run inside Blender 5.3 (headless):
    blender -b --factory-startup -P <weapon_script>.py -- [--quick] [--stage ...]

Sections
  1. paths / scene / cycles setup
  2. geometry helpers (profiles, lathe, sweep, booleans, bevel, join)
  3. node-builder + procedural "smart" surface materials (baked later)
  4. decals (text / logo images rendered with PIL in a subprocess)
  5. UV atlas + two-stage Cycles bake (masks -> channels) + glTF material
  6. hierarchy / export / verification / manifest
  7. preview renders

Conventions (Blender space): barrel along +Y, up +Z, right +X, metres.
The glTF exporter (+Y up) maps Blender +Y -> glTF -Z, so barrels point to -Z
in three.js.
"""
import shutil
import bpy, bmesh, math, os, sys, json, time, random, subprocess, struct
from math import radians, sin, cos, pi, sqrt, atan2
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree

# ----------------------------------------------------------------------------
# 1. paths / scene
# ----------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
BUILD = os.path.join(HERE, '_build')
CACHE = os.path.join(HERE, '_cache')
OUT_DIR = os.path.join(ROOT, 'public', 'assets', 'weapons')
RENDER_DIR = os.path.join(ROOT, 'docs', 'renders', 'weapons')
MANIFEST = os.path.join(OUT_DIR, 'weapons_manifest.json')
BLENDER = bpy.app.binary_path or 'blender'
HDRI_STUDIO = os.path.join(CACHE, 'studio_small_09_2k.hdr')
HDRI_STREET = os.path.join(CACHE, 'urban_street_04_2k.hdr')

for _d in (BUILD, CACHE, OUT_DIR, RENDER_DIR):
    os.makedirs(_d, exist_ok=True)


def log(*a):
    print('[bdb]', *a, flush=True)


def script_args():
    argv = sys.argv
    return argv[argv.index('--') + 1:] if '--' in argv else []


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    random.seed(1234)
    return sc


_DEVICE = {'kind': None}


def _gpu_is_free():
    """The machine is shared: Cycles may use the GPU only when nvidia-smi shows it (almost) idle and with enough
    free memory; otherwise the CPU. BDB_DEVICE=CPU|GPU overrides the check."""
    force = os.environ.get('BDB_DEVICE', '').upper()
    if force in ('CPU', 'GPU'):
        log('device forced by BDB_DEVICE: %s' % force)
        return force == 'GPU'
    if os.path.isdir(os.environ.get('BDB_GPU_TURN', '') or '/nonexistent'):
        # started through the shared turn script (gpu.sh blender -> tools/blender/turno_gpu.py): every bake and
        # render takes the card exclusively for as long as it runs, so "is it idle right now?" is the wrong
        # question (it only shows somebody else's turn)
        log('device: GPU, by turns (BDB_GPU_TURN)')
        return True
    try:
        us, frees = [], []
        for _ in range(4):
            r = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,memory.used,memory.total',
                                '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10)
            u, used, tot = [float(x) for x in r.stdout.strip().splitlines()[0].split(',')]
            us.append(u)
            frees.append(tot - used)
            time.sleep(0.4)
        util, free = sum(us) / len(us), min(frees)
        ok = util <= float(os.environ.get('BDB_GPU_MAX_UTIL', 40)) and \
            free >= float(os.environ.get('BDB_GPU_MIN_FREE', 2500))
        log('gpu check: util %.0f%%, free %.0f MiB -> %s' % (util, free, 'GPU' if ok else 'CPU'))
        return ok
    except Exception as e:
        log('gpu check failed (%s) -> CPU' % e)
        return False


def on_cpu():
    return bpy.context.scene.cycles.device == 'CPU'


def setup_cycles(samples=64, denoise=True):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    # shared machine: never more than 8 render threads
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = int(os.environ.get('BDB_THREADS', 8))
    if _DEVICE['kind'] is None:
        _DEVICE['kind'] = 'GPU' if _gpu_is_free() else 'CPU'
    ok = False
    if _DEVICE['kind'] == 'GPU':
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dt in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = dt
                prefs.refresh_devices()
                gpus = [d for d in prefs.devices if d.type == dt]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dt)
                    ok = True
                    break
            except Exception:
                pass
        if not ok:
            _DEVICE['kind'] = 'CPU'
    sc.cycles.device = 'GPU' if ok else 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = denoise
    if denoise:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
        try:
            sc.cycles.denoising_use_gpu = ok
        except Exception:
            pass
    sc.cycles.seed = 7
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'None'
    return sc


# ----------------------------------------------------------------------------
# 2. geometry helpers
# ----------------------------------------------------------------------------
def V(*a):
    return Vector(a if len(a) > 1 else a[0])


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def obj_from_bm(name, bm, mat=None, coll=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    link(ob, coll)
    if mat is not None:
        me.materials.append(mat)
    return ob


def obj_from_pydata(name, verts, faces, mat=None, recalc=True):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, mat)


def fillet(pts, r, segs=4):
    """Round the corners of a closed 2D polygon. r: scalar or per-vertex list."""
    out = []
    n = len(pts)
    P = [Vector((p[0], p[1])) for p in pts]
    for i in range(n):
        p0, p1, p2 = P[i - 1], P[i], P[(i + 1) % n]
        ri = r[i] if isinstance(r, (list, tuple)) else r
        if ri <= 0:
            out.append(p1.copy())
            continue
        d1 = (p0 - p1)
        d2 = (p2 - p1)
        if d1.length < 1e-9 or d2.length < 1e-9:
            out.append(p1.copy())
            continue
        l1, l2 = d1.length, d2.length
        d1.normalize(); d2.normalize()
        cosang = max(-1.0, min(1.0, d1.dot(d2)))
        ang = math.acos(cosang)
        if ang < 1e-3 or abs(ang - pi) < 1e-3:
            out.append(p1.copy())
            continue
        t = ri / math.tan(ang / 2)
        t = min(t, l1 * 0.5, l2 * 0.5)
        re = t * math.tan(ang / 2)
        a = p1 + d1 * t
        b = p1 + d2 * t
        bis = (d1 + d2).normalized()
        c = p1 + bis * (re / math.sin(ang / 2))
        va, vb = a - c, b - c
        aa, ab = atan2(va.y, va.x), atan2(vb.y, vb.x)
        da = ab - aa
        while da > pi:
            da -= 2 * pi
        while da < -pi:
            da += 2 * pi
        for k in range(segs + 1):
            an = aa + da * k / segs
            out.append(c + re * Vector((cos(an), sin(an))))
    return [(p.x, p.y) for p in out]


def offset_poly(pts, d):
    """Offset a closed 2D polygon by d (negative = inset for CCW polygons)."""
    n = len(pts)
    P = [Vector((p[0], p[1])) for p in pts]
    area = sum(P[i].x * P[(i + 1) % n].y - P[(i + 1) % n].x * P[i].y for i in range(n))
    sgn = 1.0 if area > 0 else -1.0
    out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        e1 = (b - a).normalized()
        e2 = (c - b).normalized()
        n1 = Vector((e1.y, -e1.x)) * sgn
        n2 = Vector((e2.y, -e2.x)) * sgn
        m = (n1 + n2)
        if m.length < 1e-9:
            m = n1
        m.normalize()
        cosh = max(0.2, m.dot(n1))
        q = b + m * (d / cosh)
        out.append((q.x, q.y))
    return out


def rrect(w, h, r, segs=4, cx=0.0, cy=0.0):
    hw, hh = w / 2, h / 2
    pts = [(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)]
    return fillet(pts, r, segs) if r > 0 else pts


def circle2d(r, n=24, cx=0.0, cy=0.0, phase=0.0):
    return [(cx + r * cos(phase + 2 * pi * i / n), cy + r * sin(phase + 2 * pi * i / n)) for i in range(n)]


def _map2d(axis, u, v, w):
    # profile (u,v) + extrusion coordinate w  ->  3D
    if axis == 'X':      # side profile: u=Y, v=Z
        return (w, u, v)
    if axis == 'Z':      # top profile: u=X, v=Y
        return (u, v, w)
    if axis == 'Y':      # front profile: u=X, v=Z
        return (u, w, v)
    raise ValueError(axis)


def extrude(name, pts, a0, a1, axis='X', mat=None):
    """Extrude a closed 2D outline between a0..a1 along axis.
    axis 'X': pts are (y,z) side-profile; 'Z': (x,y) top; 'Y': (x,z) front."""
    bm = bmesh.new()
    lo = [bm.verts.new(_map2d(axis, u, v, a0)) for (u, v) in pts]
    hi = [bm.verts.new(_map2d(axis, u, v, a1)) for (u, v) in pts]
    n = len(pts)
    bm.faces.new(lo)
    bm.faces.new(hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, mat)


def loft(name, sections, closed=True, cap=True, mat=None):
    """Loft through a list of 3D rings (each a list of Vectors, same count)."""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in ring] for ring in sections]
    n = len(sections[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap and closed:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, mat)


def lathe(name, prof, segs=32, axis='Y', mat=None, phase=0.0, center=(0, 0, 0), cap=True, closed=False):
    """Revolve profile [(a, r), ...] around an axis through `center`.
    a = axial coordinate, r = radius. r == 0 endpoints become poles.
    closed=True: the profile is a closed loop (hollow/annular solids), no caps."""
    cx, cy, cz = center
    if closed:
        prof = list(prof) + [prof[0]]
        cap = False
    bm = bmesh.new()
    rings = []
    for (a, r) in prof:
        if r <= 1e-7:
            rings.append([bm.verts.new(_axial(axis, a, 0, 0, cx, cy, cz))])
        else:
            ring = []
            for i in range(segs):
                t = phase + 2 * pi * i / segs
                ring.append(bm.verts.new(_axial(axis, a, r * cos(t), r * sin(t), cx, cy, cz)))
            rings.append(ring)
    for A, B in zip(rings[:-1], rings[1:]):
        if len(A) == 1 and len(B) == 1:
            continue
        if len(A) == 1:
            for i in range(segs):
                bm.faces.new((A[0], B[i], B[(i + 1) % segs]))
        elif len(B) == 1:
            for i in range(segs):
                bm.faces.new((A[i], A[(i + 1) % segs], B[0]))
        else:
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new((A[i], A[j], B[j], B[i]))
    if cap:
        if len(rings[0]) > 1:
            bm.faces.new(rings[0])
        if len(rings[-1]) > 1:
            bm.faces.new(rings[-1])
    if closed:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, mat)


def _axial(axis, a, u, v, cx, cy, cz):
    if axis == 'Y':
        return (cx + u, cy + a, cz + v)
    if axis == 'X':
        return (cx + a, cy + u, cz + v)
    return (cx + u, cy + v, cz + a)


def box(name, size, center=(0, 0, 0), mat=None):
    sx, sy, sz = size
    cx, cy, cz = center
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((cx + v.co.x * sx, cy + v.co.y * sy, cz + v.co.z * sz))
    return obj_from_bm(name, bm, mat)


def cyl(name, r, length, center=(0, 0, 0), axis='Y', segs=24, mat=None, r2=None):
    """Cylinder (or cone if r2) centred at center along axis."""
    a = length / 2
    c = Vector(center)
    off = {'X': 0, 'Y': 1, 'Z': 2}[axis]
    ca = c[off]
    cc = list(c)
    cc[off] = 0
    return lathe(name, [(ca - a, 0), (ca - a, r), (ca + a, r2 if r2 is not None else r), (ca + a, 0)],
                 segs=segs, axis=axis, mat=mat, center=cc)


def sweep(name, path, radius, segs=8, mat=None, closed_path=False, cap=True, radii=None, up=None):
    """Sweep a circle along a polyline path (list of Vectors) with parallel transport."""
    path = [Vector(p) for p in path]
    n = len(path)
    tangents = []
    for i in range(n):
        if closed_path:
            t = (path[(i + 1) % n] - path[i - 1])
        else:
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)])
        tangents.append(t.normalized())
    ref = Vector(up) if up else Vector((0, 0, 1))
    if abs(ref.dot(tangents[0])) > 0.9:
        ref = Vector((1, 0, 0))
    nrm = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    rings = []
    for i in range(n):
        if i > 0:
            # parallel transport
            axis = tangents[i - 1].cross(tangents[i])
            if axis.length > 1e-8:
                ang = tangents[i - 1].angle(tangents[i])
                nrm = Matrix.Rotation(ang, 3, axis.normalized()) @ nrm
        bin_ = tangents[i].cross(nrm)
        r = radii[i] if radii else radius
        rings.append([path[i] + (nrm * cos(2 * pi * k / segs) + bin_ * sin(2 * pi * k / segs)) * r
                      for k in range(segs)])
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    rng = range(n) if closed_path else range(n - 1)
    for i in rng:
        A, B = vr[i], vr[(i + 1) % n]
        for k in range(segs):
            bm.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k]))
    if cap and not closed_path:
        bm.faces.new(vr[0])
        bm.faces.new(vr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, mat)


def torus(name, R, r, center=(0, 0, 0), axis='Z', seg_major=24, seg_minor=8, mat=None):
    pts = []
    for i in range(seg_major + 1):
        t = 2 * pi * i / seg_major
        pts.append(Vector((R * cos(t), R * sin(t), 0)))
    ob = sweep(name, pts[:-1], r, segs=seg_minor, mat=mat, closed_path=True, cap=False)
    rot = {'Z': Matrix.Identity(4), 'X': Matrix.Rotation(pi / 2, 4, 'Y'), 'Y': Matrix.Rotation(pi / 2, 4, 'X')}[axis]
    ob.data.transform(Matrix.Translation(Vector(center)) @ rot)
    return ob


def transform(ob, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), pivot=(0, 0, 0)):
    """Bake a transform into mesh data (rotation in degrees, XYZ euler, about pivot)."""
    p = Vector(pivot)
    M = (Matrix.Translation(Vector(loc) + p) @ Euler([radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()
         @ Matrix.Diagonal((*scale, 1)) @ Matrix.Translation(-p))
    ob.data.transform(M)
    ob.data.update()
    return ob


def mirror_x(ob, name=None):
    """Return a mirrored (x -> -x) copy with flipped normals."""
    me = ob.data.copy()
    cp = bpy.data.objects.new(name or ob.name + '_mx', me)
    link(cp)
    me.transform(Matrix.Diagonal((-1, 1, 1, 1)))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return cp


def duplicate(ob, name=None):
    cp = ob.copy()
    cp.data = ob.data.copy()
    cp.name = name or ob.name + '_dup'
    link(cp)
    return cp


def delete(obs):
    if not isinstance(obs, (list, tuple)):
        obs = [obs]
    for ob in obs:
        me = ob.data if ob.type == 'MESH' else None
        bpy.data.objects.remove(ob, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)


def apply_all(ob):
    """Apply the whole modifier stack (no operators)."""
    if not ob.modifiers:
        return ob
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    oname = old.name
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    me.name = oname
    return ob


def boolean(target, cutters, op='DIFFERENCE', solver='EXACT', keep=False):
    """Boolean `target` with one or more cutters (applied immediately)."""
    if not isinstance(cutters, (list, tuple)):
        cutters = [cutters]
    cutters = [c for c in cutters if c is not None]
    if not cutters:
        return target
    if len(cutters) > 1:
        cutter = join(cutters, target.name + '_cutters', finish=False)
    else:
        cutter = cutters[0]
    cutter.hide_render = True
    m = target.modifiers.new('bool', 'BOOLEAN')
    m.object = cutter
    m.operation = op
    m.solver = solver
    try:
        m.material_mode = 'INDEX'
    except Exception:
        pass
    if solver == 'EXACT':
        m.use_self = False
        m.use_hole_tolerant = False
    apply_all(target)
    clean_slots(target)
    if not keep:
        delete(cutter)
    return target


def clean_slots(ob):
    """Remove empty / unused material slots and remap face indices."""
    me = ob.data
    mats = list(me.materials)
    used = sorted(set(p.material_index for p in me.polygons))
    keep = [i for i in used if i < len(mats) and mats[i] is not None]
    if keep == list(range(len(mats))):
        return ob
    remap = {old: new for new, old in enumerate(keep)}
    idx = [remap.get(p.material_index, 0) for p in me.polygons]
    new_mats = [mats[i] for i in keep]
    me.materials.clear()
    for m in new_mats:
        me.materials.append(m)
    for p, i in zip(me.polygons, idx):
        p.material_index = i
    return ob


def join(objs, name=None, finish=True):
    objs = [o for o in objs if o is not None]
    if len(objs) == 1:
        if name:
            objs[0].name = name
            objs[0].data.name = name
        return objs[0]
    for o in objs:
        apply_all(o)
        if finish:
            round_flat(o)
    act = objs[0]
    with bpy.context.temp_override(active_object=act, object=act, selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.object.join()
    clean_slots(act)
    if name:
        act.name = name
        act.data.name = name
    return act


def round_flat(ob, angle=32.0):
    """Parts nobody finished (raw lathe / cyl / sweep, or cut with a boolean but not bevelled) come out faceted: give
    them smooth shading with sharp edges by angle. Parts that already carry smooth faces are left alone."""
    if ob.type == 'MESH' and len(ob.data.polygons) and not any(p.use_smooth for p in ob.data.polygons):
        smooth_sharp(ob, angle)
    return ob


def face_mat(ob, mat, test):
    """Give `mat` to the faces where test(centre, normal) is true. Returns how many."""
    me = ob.data
    me.materials.append(mat)
    k = len(me.materials) - 1
    n = 0
    for p in me.polygons:
        if test(p.center, p.normal):
            p.material_index = k
            n += 1
    clean_slots(ob)
    return n


def smooth_sharp(ob, angle=30.0):
    me = ob.data
    me.shade_smooth()
    me.set_sharp_from_angle(angle=radians(angle))
    return ob


def bevel(ob, width=0.0008, segs=2, angle=30.0, profile=0.5, harden=True, clamp=True, apply=True,
          limit='ANGLE', vgroup=None):
    """Hard-surface finishing: smooth + sharp-by-angle + angle-limited bevel with hardened normals."""
    smooth_sharp(ob, angle)
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = width
    m.segments = segs
    m.limit_method = limit
    if limit == 'ANGLE':
        m.angle_limit = radians(angle)
    if vgroup:
        m.limit_method = 'VGROUP'
        m.vertex_group = vgroup
    m.profile = profile
    m.use_clamp_overlap = clamp
    m.harden_normals = harden
    m.miter_outer = 'MITER_ARC'
    if apply:
        apply_all(ob)
    return ob


def weighted_normals(ob, apply=True):
    m = ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
    m.keep_sharp = True
    m.mode = 'FACE_AREA'
    if apply:
        apply_all(ob)
    return ob


def array_obj(ob, count, offset, merge=False):
    m = ob.modifiers.new('arr', 'ARRAY')
    m.count = count
    m.use_relative_offset = False
    m.use_constant_offset = True
    m.constant_offset_displace = offset
    m.use_merge_vertices = merge
    apply_all(ob)
    return ob


def subsurf(ob, levels=1, apply=True):
    m = ob.modifiers.new('sub', 'SUBSURF')
    m.levels = levels
    m.render_levels = levels
    if apply:
        apply_all(ob)
    return ob


def tri_count(ob):
    me = ob.data
    return sum(len(p.vertices) - 2 for p in me.polygons)


def set_origin(ob, point):
    """Move object origin to `point` (world) without moving geometry."""
    p = Vector(point)
    mw = ob.matrix_world.copy()
    local = mw.inverted() @ p
    ob.data.transform(Matrix.Translation(-local))
    ob.matrix_world = mw @ Matrix.Translation(local)
    return ob


def bounds(ob):
    cs = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
    mx = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs)))
    return mn, mx


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), size=0.02, parent=None, etype='PLAIN_AXES'):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = etype
    e.empty_display_size = size
    e.location = loc
    e.rotation_euler = [radians(a) for a in rot]
    link(e)
    if parent is not None:
        e.parent = parent
    return e


def assign_mat(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.material_index = 0
    return ob


# ----------------------------------------------------------------------------
# 3. node builder
# ----------------------------------------------------------------------------
class NB:
    """Small helper to write node graphs compactly. Inputs may be sockets or constants."""

    def __init__(self, tree):
        self.t = tree
        self.N = tree.nodes
        self.L = tree.links

    def n(self, typ, **kw):
        nd = self.N.new(typ)
        for k, v in kw.items():
            setattr(nd, k, v)
        return nd

    def set(self, sock, val):
        if val is None:
            return
        if isinstance(val, bpy.types.NodeSocket):
            self.L.new(val, sock)
        else:
            if sock.type == 'RGBA':
                if isinstance(val, (int, float)):
                    val = (val, val, val, 1.0)
                elif len(val) == 3:
                    val = (*val, 1.0)
            elif sock.type == 'VECTOR' and isinstance(val, (int, float)):
                val = (val, val, val)
            sock.default_value = val

    def inp(self, nd, key, val):
        self.set(nd.inputs[key], val)

    # constants -------------------------------------------------------------
    def value(self, v):
        nd = self.n('ShaderNodeValue')
        nd.outputs[0].default_value = v
        return nd.outputs[0]

    def rgb(self, c):
        nd = self.n('ShaderNodeRGB')
        nd.outputs[0].default_value = (*c[:3], 1.0)
        return nd.outputs[0]

    # math ------------------------------------------------------------------
    def math(self, op, a, b=0.0, c=None, clamp=False):
        nd = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        if c is not None:
            self.set(nd.inputs[2], c)
        return nd.outputs[0]

    def add(self, a, b, clamp=False): return self.math('ADD', a, b, clamp=clamp)
    def sub(self, a, b, clamp=False): return self.math('SUBTRACT', a, b, clamp=clamp)
    def mul(self, a, b, clamp=False): return self.math('MULTIPLY', a, b, clamp=clamp)
    def div(self, a, b): return self.math('DIVIDE', a, b)
    def mx(self, a, b): return self.math('MAXIMUM', a, b)
    def mn(self, a, b): return self.math('MINIMUM', a, b)
    def pw(self, a, b): return self.math('POWER', a, b)
    def absf(self, a): return self.math('ABSOLUTE', a)
    def inv(self, a): return self.math('SUBTRACT', 1.0, a, clamp=True)
    def clamp01(self, a): return self.math('ADD', a, 0.0, clamp=True)
    def madd(self, a, b, c): return self.math('MULTIPLY_ADD', a, b, c)

    def smooth(self, e0, e1, x):
        nd = self.n('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP', clamp=True)
        self.set(nd.inputs[0], x)
        self.set(nd.inputs[1], e0)
        self.set(nd.inputs[2], e1)
        nd.inputs[3].default_value = 0.0
        nd.inputs[4].default_value = 1.0
        return nd.outputs[0]

    def remap(self, x, a, b, c, d, clamp=True):
        nd = self.n('ShaderNodeMapRange', interpolation_type='LINEAR', clamp=clamp)
        self.set(nd.inputs[0], x)
        self.set(nd.inputs[1], a)
        self.set(nd.inputs[2], b)
        self.set(nd.inputs[3], c)
        self.set(nd.inputs[4], d)
        return nd.outputs[0]

    def mixf(self, fac, a, b):
        nd = self.n('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        self.set(nd.inputs[0], fac)
        self.set(nd.inputs[2], a)
        self.set(nd.inputs[3], b)
        return nd.outputs[0]

    def mixc(self, fac, a, b, blend='MIX'):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True)
        self.set(nd.inputs[0], fac)
        self.set(nd.inputs[6], a)
        self.set(nd.inputs[7], b)
        return nd.outputs[2]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.n('ShaderNodeVectorMath', operation=op)
        self.set(nd.inputs[0], a)
        if b is not None:
            self.set(nd.inputs[1], b)
        if scale is not None:
            self.set(nd.inputs[3], scale)
        if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE'):
            return nd.outputs[1]
        return nd.outputs[0]

    def sep(self, v):
        nd = self.n('ShaderNodeSeparateXYZ')
        self.set(nd.inputs[0], v)
        return nd.outputs[0], nd.outputs[1], nd.outputs[2]

    def comb(self, x, y, z):
        nd = self.n('ShaderNodeCombineXYZ')
        self.set(nd.inputs[0], x)
        self.set(nd.inputs[1], y)
        self.set(nd.inputs[2], z)
        return nd.outputs[0]

    def sepc(self, c):
        nd = self.n('ShaderNodeSeparateColor')
        self.set(nd.inputs[0], c)
        return nd.outputs[0], nd.outputs[1], nd.outputs[2]

    def combc(self, r, g, b):
        nd = self.n('ShaderNodeCombineColor')
        self.set(nd.inputs[0], r)
        self.set(nd.inputs[1], g)
        self.set(nd.inputs[2], b)
        return nd.outputs[0]

    def mapping(self, vec, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
        nd = self.n('ShaderNodeMapping', vector_type='POINT')
        self.set(nd.inputs[0], vec)
        self.set(nd.inputs[1], loc)
        self.set(nd.inputs[2], [radians(a) for a in rot] if not isinstance(rot, bpy.types.NodeSocket) else rot)
        self.set(nd.inputs[3], scale)
        return nd.outputs[0]

    # textures --------------------------------------------------------------
    def noise(self, vec, scale, detail=2.0, rough=0.5, lac=2.0, dist=0.0, out='Fac', ntype='FBM'):
        nd = self.n('ShaderNodeTexNoise', noise_dimensions='3D', noise_type=ntype)
        self.set(nd.inputs['Vector'], vec)
        self.set(nd.inputs['Scale'], scale)
        self.set(nd.inputs['Detail'], detail)
        self.set(nd.inputs['Roughness'], rough)
        self.set(nd.inputs['Lacunarity'], lac)
        self.set(nd.inputs['Distortion'], dist)
        return nd.outputs[out]

    def voronoi(self, vec, scale, feature='F1', metric='EUCLIDEAN', rand=1.0, out='Distance'):
        nd = self.n('ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature=feature, distance=metric)
        self.set(nd.inputs['Vector'], vec)
        self.set(nd.inputs['Scale'], scale)
        self.set(nd.inputs['Randomness'], rand)
        return nd.outputs[out]

    def wave(self, vec, scale, wtype='BANDS', direction='X', profile='SIN', dist=0.0, detail=0.0,
             dscale=1.0, phase=0.0, out='Fac', rings_dir='SPHERICAL'):
        nd = self.n('ShaderNodeTexWave', wave_type=wtype, wave_profile=profile)
        if wtype == 'BANDS':
            nd.bands_direction = direction
        else:
            nd.rings_direction = rings_dir
        self.set(nd.inputs['Vector'], vec)
        self.set(nd.inputs['Scale'], scale)
        self.set(nd.inputs['Distortion'], dist)
        self.set(nd.inputs['Detail'], detail)
        self.set(nd.inputs['Detail Scale'], dscale)
        self.set(nd.inputs['Phase Offset'], phase)
        return nd.outputs[out]

    def image(self, img, vec=None, interp='Linear', ext='REPEAT'):
        nd = self.n('ShaderNodeTexImage', interpolation=interp, extension=ext)
        nd.image = img
        if vec is not None:
            self.set(nd.inputs[0], vec)
        return nd

    def coords(self, obj=None):
        nd = self.n('ShaderNodeTexCoord')
        if obj is not None:
            nd.object = obj
        return nd

    def geom(self):
        return self.n('ShaderNodeNewGeometry')

    def ao(self, dist, inside=False, samples=16, local=False):
        nd = self.n('ShaderNodeAmbientOcclusion', inside=inside, samples=samples, only_local=local)
        nd.inputs['Distance'].default_value = dist
        return nd.outputs['AO']

    def bevel_n(self, radius, samples=8):
        nd = self.n('ShaderNodeBevel', samples=samples)
        nd.inputs['Radius'].default_value = radius
        return nd.outputs[0]

    def lin(self, c):
        """sRGB tuple -> linear tuple"""
        return srgb_to_lin(c)


def srgb_to_lin(c):
    def f(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return tuple(f(x) for x in c[:3])


def hexcol(h):
    h = h.lstrip('#')
    return srgb_to_lin(tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)))


# ----------------------------------------------------------------------------
# 3b. procedural surface library (evaluated at bake time only)
# ----------------------------------------------------------------------------
# Every bakeable material is built by make_surface(name, params). It produces:
#   * a Principled BSDF fed with the bump normal (used by the NORMAL bake)
#   * an Emission node 'BAKE_EMIT' whose colour is re-linked per channel pass
#   * an Image node 'BAKE_TARGET' (active) that receives the bake
# Channel sockets are kept in CHAN[mat.name] = {'color','rough','metal','height'}
# Stage-A masks (edge convexity, cavity, occlusion, curvature) are baked first
# into MASK_A / MASK_B images and read back through the atlas UV, so stage-B
# passes are noise-free and cheap.

CHAN = {}
MASKS = {'A': None, 'B': None}
DECALS = []           # list of decal dicts (see add_decal)

SURF_DEFAULT = dict(
    base=(0.04, 0.04, 0.04), base_var=0.10, hue_var=0.0, var_scale=4.0,
    mottle=0.05, mottle_scale=55.0,
    rough=0.5, rough_var=0.08, rough_scale=18.0,
    metal=0.0,
    wear=0.4, wear_col=(0.6, 0.6, 0.6), wear_metal=1.0, wear_rough=0.3, wear_depth=0.000012,
    edge_lighten=0.0,              # for polymers: polished/lighter edges instead of metal
    edge_sheen=0.35,               # handling polish along every exposed edge (lighter + smoother), 0 = off
    brushed=None,                  # machining streaks in the roughness (default: only on metals)
    grain_rough=0.07,              # micro-roughness speckle that follows the surface grain
    scratch=0.35, scratch_scale=9.0,
    grime=0.45, grime_col=(0.035, 0.03, 0.024), grime_rough=0.75,
    dust=0.25, dust_col=(0.135, 0.125, 0.105),
    smudge=0.25,
    grain_scale=900.0, grain_h=0.000012, grain_detail=2.0,
    pattern=None, pattern_scale=1.0, pattern_h=0.0002, pattern_region=None,
    clearcoat=0.0,
    fill_col=(0.8, 0.8, 0.78),     # paint infill colour for engraved markings
)


def surf(**kw):
    d = dict(SURF_DEFAULT)
    d.update(kw)
    return d


# A palette of reusable finishes (linear colours) -------------------------------------------------
FINISH = {
    # hard-anodised aluminium, graphite black
    'anod_black': surf(base=hexcol('#25262b'), base_var=0.08, mottle=0.06, rough=0.42, rough_var=0.10,
                       metal=0.0, brushed=True, edge_sheen=0.5, wear=0.55, wear_col=hexcol('#b4b6b8'), wear_metal=1.0,
                       wear_rough=0.26, scratch=0.6, grime=0.55, dust=0.35, smudge=0.55, grain_scale=1150,
                       grain_h=0.000016, grain_detail=3.0),
    # anodised in flat dark earth (for variety)
    'anod_fde': surf(base=hexcol('#8a7556'), base_var=0.08, mottle=0.05, rough=0.46, metal=0.0, brushed=True,
                     wear=0.5, wear_col=hexcol('#c8c8c6'), wear_metal=1.0, wear_rough=0.3, scratch=0.5,
                     grime=0.55, dust=0.3, smudge=0.45, grain_scale=1150, grain_h=0.000014),
    # polymer furniture
    'poly_black': surf(base=hexcol('#1b1b1d'), base_var=0.08, mottle=0.06, rough=0.60, rough_var=0.08,
                       metal=0.0, wear=0.35, wear_col=hexcol('#3b3a3c'), wear_metal=0.0, wear_rough=0.42,
                       edge_lighten=1.0, scratch=0.35, grime=0.55, dust=0.35, smudge=0.45,
                       grain_scale=1300, grain_h=0.000022, grain_detail=3.0, grain_rough=0.09),
    'poly_fde': surf(base=hexcol('#6c5c46'), base_var=0.08, mottle=0.08, rough=0.62, rough_var=0.07,
                     metal=0.0, wear=0.35, wear_col=hexcol('#93805f'), wear_metal=0.0, wear_rough=0.46,
                     edge_lighten=1.0, scratch=0.35, grime=0.6, grime_col=(0.05, 0.04, 0.03), dust=0.35,
                     smudge=0.45, grain_scale=1300, grain_h=0.000022, grain_detail=3.0, grain_rough=0.09),
    'poly_od': surf(base=hexcol('#4a4a3a'), base_var=0.07, mottle=0.06, rough=0.62, metal=0.0, wear=0.35,
                    wear_col=hexcol('#6b6a58'), wear_metal=0.0, wear_rough=0.46, edge_lighten=1.0, scratch=0.35,
                    grime=0.6, dust=0.35, smudge=0.4, grain_scale=1300, grain_h=0.000022, grain_detail=3.0,
                    grain_rough=0.09),
    'poly_gray': surf(base=hexcol('#3a3c3e'), base_var=0.07, mottle=0.06, rough=0.6, metal=0.0, wear=0.35,
                      wear_col=hexcol('#585a5c'), wear_metal=0.0, wear_rough=0.46, edge_lighten=1.0,
                      scratch=0.35, grime=0.55, dust=0.3, smudge=0.4, grain_scale=1300, grain_h=0.000022,
                      grain_rough=0.09),
    # parkerised / nitrided steel
    'steel_park': surf(base=hexcol('#2e2f2d'), base_var=0.10, mottle=0.10, mottle_scale=90, rough=0.68,
                       rough_var=0.10, metal=0.15, brushed=False, wear=0.5, wear_col=hexcol('#a9aaa8'),
                       wear_metal=1.0, wear_rough=0.3, scratch=0.5, grime=0.55, dust=0.3, smudge=0.25,
                       grain_scale=1500, grain_h=0.000016, grain_detail=4.0, grain_rough=0.10),
    'steel_nitride': surf(base=hexcol('#4a4e58'), base_var=0.08, mottle=0.06, rough=0.34, rough_var=0.10,
                          metal=1.0, wear=0.5, wear_col=hexcol('#c0c2c4'), wear_metal=1.0, wear_rough=0.22,
                          scratch=0.55, grime=0.55, dust=0.2, smudge=0.5, grain_scale=1500, grain_h=0.000005,
                          grain_rough=0.04),
    'steel_bare': surf(base=hexcol('#8e8f90'), base_var=0.06, mottle=0.05, rough=0.3, rough_var=0.1,
                       metal=1.0, wear=0.3, wear_col=hexcol('#c4c5c6'), wear_metal=1.0, wear_rough=0.18,
                       scratch=0.45, grime=0.7, grime_col=(0.02, 0.018, 0.015), dust=0.15, smudge=0.3,
                       grain_scale=1500, grain_h=0.000004),
    'steel_carbon': surf(base=hexcol('#4a4a48'), base_var=0.10, mottle=0.12, rough=0.45, metal=0.9,
                         wear=0.4, wear_col=hexcol('#9c9c98'), wear_rough=0.25, scratch=0.4, grime=0.75,
                         grime_col=(0.012, 0.011, 0.01), dust=0.1, smudge=0.2),
    'rubber': surf(base=hexcol('#171718'), base_var=0.06, mottle=0.05, rough=0.80, rough_var=0.06,
                   metal=0.0, wear=0.2, wear_col=hexcol('#2b2b2a'), wear_metal=0.0, wear_rough=0.66,
                   edge_lighten=1.0, edge_sheen=0.2, scratch=0.15, grime=0.5, dust=0.5, smudge=0.1,
                   grain_scale=1000, grain_h=0.000022, grain_detail=4.0, grain_rough=0.06),
    # inside of a sight: matt baffle paint that kills the glare when the sun is ahead
    'antiglare': surf(base=hexcol('#0b0b0c'), base_var=0.05, mottle=0.04, rough=0.94, rough_var=0.03,
                      metal=0.0, wear=0.0, wear_col=hexcol('#1c1c1c'), wear_metal=0.0, wear_rough=0.8,
                      edge_lighten=1.0, edge_sheen=0.0, scratch=0.05, grime=0.2, dust=0.10, smudge=0.0,
                      grain_scale=1200, grain_h=0.000018, grain_detail=4.0, grain_rough=0.03),
    'brass': surf(base=hexcol('#b08a48'), base_var=0.10, mottle=0.08, rough=0.32, rough_var=0.12,
                  metal=1.0, wear=0.3, wear_col=hexcol('#d8b673'), wear_metal=1.0, wear_rough=0.2,
                  scratch=0.3, grime=0.5, grime_col=(0.05, 0.035, 0.015), dust=0.1, smudge=0.4),
    'copper': surf(base=hexcol('#a8643c'), base_var=0.10, rough=0.35, metal=1.0, wear=0.2,
                   wear_col=hexcol('#d08a5a'), scratch=0.2, grime=0.4, dust=0.1),
    'wood_walnut': surf(base=hexcol('#5a3820'), base_var=0.12, rough=0.48, rough_var=0.12, metal=0.0,
                        wear=0.35, wear_col=hexcol('#8a6038'), wear_metal=0.0, wear_rough=0.55,
                        edge_lighten=1.0, scratch=0.3, grime=0.55, dust=0.25, smudge=0.25,
                        pattern='wood', grain_scale=900, grain_h=0.000010),
    'cerakote_fde': surf(base=hexcol('#9a8462'), base_var=0.07, mottle=0.06, rough=0.5, rough_var=0.08,
                         metal=0.0, wear=0.55, wear_col=hexcol('#3a3b3c'), wear_metal=0.7, wear_rough=0.35,
                         wear_depth=0.00002, scratch=0.5, grime=0.6, dust=0.35, smudge=0.35),
    'cerakote_od': surf(base=hexcol('#565a44'), base_var=0.07, mottle=0.06, rough=0.5, metal=0.0, wear=0.55,
                        wear_col=hexcol('#3a3b3c'), wear_metal=0.7, wear_rough=0.35, wear_depth=0.00002,
                        scratch=0.5, grime=0.6, dust=0.35, smudge=0.35),
    'cerakote_gray': surf(base=hexcol('#5d6064'), base_var=0.07, mottle=0.06, rough=0.48, metal=0.0,
                          wear=0.55, wear_col=hexcol('#2b2c2d'), wear_metal=0.8, wear_rough=0.35,
                          wear_depth=0.00002, scratch=0.5, grime=0.6, dust=0.3, smudge=0.35),
    'optic_black': surf(base=hexcol('#232428'), base_var=0.06, mottle=0.05, rough=0.48, rough_var=0.08,
                        metal=0.0, brushed=False, wear=0.45, wear_col=hexcol('#bfc0c1'), wear_metal=1.0,
                        wear_rough=0.3, scratch=0.5, grime=0.45, dust=0.3, smudge=0.5, grain_scale=1400,
                        grain_h=0.000014, grain_rough=0.08),
    'paint_red': surf(base=hexcol('#9c1d18'), base_var=0.06, rough=0.4, metal=0.0, wear=0.4,
                      wear_col=hexcol('#3a3a3a'), wear_metal=0.6, scratch=0.3, grime=0.4, dust=0.2),
    'emissive_dummy': surf(base=(0.0, 0.0, 0.0), rough=0.5),
}


def _decal_network(nb, P_world_n):
    """Returns sockets: (engrave, fill_mask, fill_col, paint_mask, paint_col, stk_mask, stk_col)
    accumulated over all registered decals."""
    engrave = 0.0
    fill_m = 0.0
    fill_c = (0.8, 0.8, 0.8)
    paint_m = 0.0
    paint_c = (0.8, 0.8, 0.8)
    stk_m = 0.0
    stk_c = (0.5, 0.5, 0.5)
    for d in DECALS:
        tc = nb.coords(d['empty']).outputs['Object']
        x, y, z = nb.sep(tc)
        u = nb.add(nb.div(x, d['w']), 0.5)
        v = nb.add(nb.div(y, d['h']), 0.5)
        inside = nb.math('LESS_THAN', nb.absf(z), d['depth'])
        facing = nb.smooth(0.25, 0.45, nb.vmath('DOT_PRODUCT', P_world_n, d['axis']))
        img = nb.image(d['image'], nb.comb(u, v, 0.0), interp='Linear', ext='CLIP')
        a = nb.mul(nb.mul(img.outputs['Alpha'], inside), facing)
        if d['kind'] == 'engrave':
            engrave = nb.mx(engrave, a) if not isinstance(engrave, float) else a
            if d.get('fill') is not None:
                fm = nb.mul(a, d.get('fill_amt', 1.0))
                fill_c = nb.mixc(fm, fill_c, d['fill'])
                fill_m = nb.mx(fill_m, fm) if not isinstance(fill_m, float) else fm
        elif d['kind'] == 'paint':
            col = d.get('color')
            c = img.outputs['Color'] if col is None else col
            paint_c = nb.mixc(a, paint_c, c)
            paint_m = nb.mx(paint_m, a) if not isinstance(paint_m, float) else a
        elif d['kind'] == 'sticker':
            stk_c = nb.mixc(a, stk_c, img.outputs['Color'])
            stk_m = nb.mx(stk_m, a) if not isinstance(stk_m, float) else a
    return engrave, fill_m, fill_c, paint_m, paint_c, stk_m, stk_c


def make_surface(name, S, extra=None):
    """Create a bakeable procedural material from a finish dict S (see FINISH)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    tc = nb.coords()
    P = tc.outputs['Object']
    UV = tc.outputs['UV']
    g = nb.geom()
    Nw = g.outputs['Normal']

    # ---- masks from stage A (or neutral constants if not baked yet)
    if MASKS['A'] is not None:
        ma = nb.image(MASKS['A'], UV, interp='Linear', ext='EXTEND')
        mb = nb.image(MASKS['B'], UV, interp='Linear', ext='EXTEND')
        convex, cavity, occl = nb.sepc(ma.outputs['Color'])
        curv, _, _ = nb.sepc(mb.outputs['Color'])
    else:
        convex, cavity, occl, curv = 0.0, 0.0, 1.0, 0.0

    # ---- base colour with low/mid frequency variation
    n_lo = nb.noise(P, S['var_scale'], detail=3.0, rough=0.55)
    n_mid = nb.noise(P, S['mottle_scale'], detail=4.0, rough=0.6)
    val = nb.add(1.0, nb.add(nb.mul(nb.sub(n_lo, 0.5), 2 * S['base_var']),
                             nb.mul(nb.sub(n_mid, 0.5), 2 * S['mottle'])))
    base = nb.mixc(1.0, S['base'], nb.combc(val, val, val), blend='MULTIPLY')
    if S['hue_var'] > 0:
        hs = nb.n('ShaderNodeHueSaturation')
        nb.inp(hs, 'Hue', nb.add(0.5, nb.mul(nb.sub(n_lo, 0.5), S['hue_var'])))
        nb.inp(hs, 'Color', base)
        base = hs.outputs[0]

    rough = nb.add(S['rough'], nb.mul(nb.sub(nb.noise(P, S['rough_scale'], 3.0, 0.6), 0.5), 2 * S['rough_var']))
    if S['brushed'] if S['brushed'] is not None else S['metal'] > 0.3:
        brushed = nb.noise(nb.mapping(P, scale=(900.0, 25.0, 900.0)), 1.0, detail=3.0, rough=0.6)
        rough = nb.add(rough, nb.mul(nb.sub(brushed, 0.5), 0.09))
    metal = S['metal']

    # ---- surface grain: micro relief (normal map) and the matching speckle in the roughness
    grain = nb.sub(nb.noise(P, S['grain_scale'], S['grain_detail'], 0.6), 0.5)
    height = nb.mul(grain, S['grain_h'] * 2)
    if S['grain_rough'] > 0:
        rough = nb.add(rough, nb.mul(grain, 2 * S['grain_rough']))

    # ---- pattern layers (wood grain etc.)
    if S['pattern'] == 'wood':
        # walnut: stretched rings along Y with distortion
        wp = nb.mapping(P, scale=(105.0, 5.0, 105.0))
        rings = nb.wave(wp, 1.0, wtype='RINGS', rings_dir='Y', dist=9.0, detail=3.0, dscale=1.2, out='Fac')
        fib = nb.noise(nb.mapping(P, scale=(600.0, 25.0, 600.0)), 1.0, 4.0, 0.6)
        wood = nb.mul(rings, nb.add(0.6, nb.mul(fib, 0.6)))
        dark = tuple(c * 0.60 for c in S['base'])
        base = nb.mixc(nb.mul(nb.smooth(0.30, 0.95, wood), 0.85), dark, base)
        rough = nb.add(rough, nb.mul(nb.sub(fib, 0.5), 0.15))
        height = nb.add(height, nb.mul(nb.sub(fib, 0.5), 0.00003))

    # ---- edge wear: sparse chips on exposed convex edges, regionally modulated
    E = nb.mul(nb.smooth(0.08, 0.30, convex), nb.smooth(0.025, 0.12, curv))
    chip = nb.noise(P, 170.0, detail=10.0, rough=0.72)
    chip2 = nb.noise(P, 55.0, detail=6.0, rough=0.6)
    region = nb.smooth(0.38, 0.78, nb.noise(P, 6.5, detail=2.0, rough=0.5))
    amount = nb.mul(S['wear'], nb.add(0.50, nb.mul(region, 0.60)))
    v = nb.add(nb.mul(E, amount), nb.mul(nb.sub(nb.add(nb.mul(chip, 0.6), nb.mul(chip2, 0.4)), 0.5), 0.85))
    wear_m = nb.smooth(0.50, 0.56, v) if S['wear'] > 0 else 0.0
    # soft halo around chips: slightly polished/burnished, lowers roughness only
    halo = nb.mul(nb.smooth(0.36, 0.52, v), 0.5) if S['wear'] > 0 else 0.0

    # ---- scratches: random straight segments seeded per Voronoi cell (3 layers)
    def seg_layer(scale, width, length, density, offset):
        vor = nb.n('ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='F1', distance='EUCLIDEAN')
        Pv = nb.vmath('ADD', P, offset)
        nb.set(vor.inputs['Vector'], Pv)
        vor.inputs['Scale'].default_value = scale
        vor.inputs['Randomness'].default_value = 1.0
        cr, cg, cb = nb.sepc(vor.outputs['Color'])
        dvec = nb.vmath('SUBTRACT', Pv, vor.outputs['Position'])
        tdir = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', nb.vmath('SCALE', nb.comb(cr, cg, cb), scale=2.0), (1.0, 1.0, 1.0)))
        along = nb.vmath('DOT_PRODUCT', dvec, tdir)
        perp = nb.vmath('LENGTH', nb.vmath('SUBTRACT', dvec, nb.vmath('SCALE', tdir, scale=along)))
        ln = nb.mul(length, nb.add(0.5, cg))
        seg = nb.mul(nb.inv(nb.smooth(width * 0.25, width, perp)),
                     nb.inv(nb.smooth(nb.mul(ln, 0.55), ln, nb.absf(along))))
        gate = nb.math('FRACT', nb.add(nb.mul(cr, 7.31), nb.mul(cb, 3.17)))
        return nb.mul(seg, nb.smooth(1.0 - density, 1.0 - density + 0.02, gate))
    sA = seg_layer(28.0, 0.00028, 0.016, 0.45, (0.0, 0.0, 0.0))
    sB = seg_layer(75.0, 0.00020, 0.006, 0.40, (0.31, 0.17, 0.53))
    sC = seg_layer(140.0, 0.00016, 0.0035, 0.35, (0.71, 0.43, 0.29))
    cluster = nb.smooth(0.40, 0.70, nb.noise(P, 6.0, 2.0, 0.5, dist=0.3))
    scratch_m = nb.mul(nb.mul(nb.mx(nb.mx(sA, sB), sC), nb.add(0.25, nb.mul(cluster, 0.75))), S['scratch'])
    scratch_m = nb.clamp01(nb.mul(scratch_m, 1.4))

    # ---- grime in cavities, dust on top-facing surfaces
    gnoise = nb.noise(P, 40.0, detail=5.0, rough=0.65)
    grime_m = nb.mul(nb.mul(nb.smooth(0.10, 0.55, cavity), nb.add(0.35, gnoise)), S['grime'])
    _, _, nz = nb.sep(Nw)
    top = nb.smooth(0.2, 0.9, nz)
    dnoise = nb.noise(P, 22.0, detail=6.0, rough=0.7)
    dust_m = nb.mul(nb.mul(nb.mul(top, nb.smooth(0.50, 0.80, dnoise)), nb.add(0.15, nb.mul(cavity, 1.2))),
                    S['dust'] * 0.8)
    dust_m = nb.clamp01(dust_m)

    # ---- smudges / fingerprints (roughness only)
    blob = nb.smooth(0.55, 0.75, nb.noise(P, 9.0, 3.0, 0.55, dist=0.4))
    fp = nb.wave(nb.mapping(P, scale=(1, 1, 1)), 950.0, wtype='RINGS', rings_dir='SPHERICAL',
                 dist=6.0, detail=2.0, dscale=1.0)
    smudge_r = nb.mul(nb.mul(blob, nb.add(0.5, nb.mul(fp, 0.5))), S['smudge'])

    # ---- compose
    col = base
    wear_col = S['wear_col']
    if S['edge_lighten'] > 0:
        # polymer: lighter, smoother edges (no metal)
        col = nb.mixc(nb.mul(wear_m, 0.8), col, wear_col)
    else:
        col = nb.mixc(wear_m, col, wear_col)
        metal = nb.mixf(wear_m, metal, S['wear_metal'])
    rough = nb.mixf(wear_m, rough, S['wear_rough'])
    if not isinstance(halo, float):
        rough = nb.sub(rough, nb.mul(halo, 0.10))
    if S['edge_sheen'] > 0 and not isinstance(convex, float):
        # every exposed edge is a little burnished by handling: lighter and smoother, broken up by noise
        sheen = nb.mul(nb.mul(nb.smooth(0.10, 0.50, convex), nb.add(0.45, nb.mul(chip2, 0.9))), S['edge_sheen'])
        sheen = nb.clamp01(sheen)
        lite = tuple(min(1.0, c * 2.4 + 0.02) for c in S['base'][:3])
        col = nb.mixc(nb.mul(sheen, 0.55), col, lite)
        rough = nb.sub(rough, nb.mul(sheen, 0.14))
    # scratches: visible but thin; clear roughness signature
    col = nb.mixc(nb.mul(scratch_m, 0.45), col, wear_col)
    rough = nb.mixf(nb.mul(scratch_m, 0.7), rough, S['wear_rough'])
    if S['edge_lighten'] == 0:
        metal = nb.mixf(nb.mul(scratch_m, 0.3), metal, S['wear_metal'])
    # smudges lower roughness a bit
    rough = nb.sub(rough, nb.mul(smudge_r, 0.18))

    # ---- decals
    eng, fill_m, fill_c, paint_m, paint_c, stk_m, stk_c = _decal_network(nb, Nw)
    if not isinstance(eng, float):
        col = nb.mixc(nb.mul(eng, 0.35), col, (0.02, 0.02, 0.02))
        rough = nb.mixf(eng, rough, nb.add(rough, 0.08))
        if not isinstance(fill_m, float):
            col = nb.mixc(nb.mul(fill_m, 0.92), col, fill_c)
            rough = nb.mixf(fill_m, rough, 0.6)
            metal = nb.mixf(fill_m, metal, 0.0)
    if not isinstance(paint_m, float):
        pm = nb.mul(paint_m, nb.inv(nb.mul(wear_m, 0.8)))
        col = nb.mixc(pm, col, paint_c)
        rough = nb.mixf(pm, rough, 0.55)
        metal = nb.mixf(pm, metal, 0.0)
    if not isinstance(stk_m, float):
        # vinyl sticker: glossy, slightly worn at its border
        sm = nb.mul(stk_m, nb.inv(nb.mul(scratch_m, 0.7)))
        col = nb.mixc(sm, col, stk_c)
        rough = nb.mixf(sm, rough, 0.32)
        metal = nb.mixf(sm, metal, 0.0)

    # grime & dust on top
    col = nb.mixc(grime_m, col, S['grime_col'])
    rough = nb.mixf(grime_m, rough, S['grime_rough'])
    col = nb.mixc(dust_m, col, S['dust_col'])
    rough = nb.mixf(dust_m, rough, 0.85)
    metal = nb.mixf(nb.mx(grime_m, dust_m), metal, 0.0)
    rough = nb.clamp01(rough)

    # ---- height
    height = nb.sub(height, nb.mul(wear_m, S['wear_depth']))
    height = nb.sub(height, nb.mul(scratch_m, 0.000008))
    if not isinstance(eng, float):
        height = nb.sub(height, nb.mul(eng, 0.00012))
    if not isinstance(stk_m, float):
        height = nb.add(height, nb.mul(stk_m, 0.00005))
    if extra is not None:
        # hook: extra(nb, P, Nw, dict) may modify channels (patterns, special masks)
        ch = dict(col=col, rough=rough, metal=metal, height=height, P=P, N=Nw, convex=convex,
                  cavity=cavity, wear=wear_m, UV=UV)
        extra(nb, ch)
        col, rough, metal, height = ch['col'], ch['rough'], ch['metal'], ch['height']

    _finish_bake_nodes(mat, nb, col, rough, metal, height)
    return mat


def _finish_bake_nodes(mat, nb, col, rough, metal, height, alpha=None):
    bump = nb.n('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 1.0
    nb.set(bump.inputs['Height'], height)
    bsdf = nb.n('ShaderNodeBsdfPrincipled')
    nb.set(bsdf.inputs['Base Color'], col)
    nb.set(bsdf.inputs['Roughness'], rough)
    nb.set(bsdf.inputs['Metallic'], metal)
    nb.L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    emit = nb.n('ShaderNodeEmission', name='BAKE_EMIT')
    emit.name = 'BAKE_EMIT'
    out = nb.n('ShaderNodeOutputMaterial')
    out.name = 'BAKE_OUT'
    nb.L.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    tgt = nb.n('ShaderNodeTexImage')
    tgt.name = 'BAKE_TARGET'
    nb.t.nodes.active = tgt
    CHAN[mat.name] = dict(color=col, rough=rough, metal=metal, height=height, bsdf=bsdf, emit=emit,
                          out=out, target=tgt)


def make_mask_material(k=1.0):
    """Stage-A material: emits (convexity, cavity, occlusion) or (curvature,0,0).
    k scales the per-shading-point ray counts (the CPU path uses fewer rays per sample)."""
    mat = bpy.data.materials.new('BDB_MASK')
    nt = mat.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    g = nb.geom()
    N = g.outputs['Normal']
    q = lambda n: max(2, int(round(n * k)))
    convex = nb.inv(nb.ao(0.0012, inside=True, samples=q(32)))
    cavity = nb.inv(nb.ao(0.012, samples=q(24)))
    occl = nb.ao(0.045, samples=q(24))
    bn = nb.bevel_n(0.0013, samples=q(16))
    curv = nb.mul(nb.sub(1.0, nb.vmath('DOT_PRODUCT', N, bn)), 4.0)
    emit = nb.n('ShaderNodeEmission')
    emit.name = 'BAKE_EMIT'
    out = nb.n('ShaderNodeOutputMaterial')
    nb.L.new(emit.outputs[0], out.inputs['Surface'])
    tgt = nb.n('ShaderNodeTexImage')
    tgt.name = 'BAKE_TARGET'
    nt.nodes.active = tgt
    CHAN[mat.name] = dict(A=nb.combc(convex, cavity, occl), B=nb.combc(nb.clamp01(curv), 0.0, 0.0),
                          emit=emit, target=tgt)
    return mat


# ----------------------------------------------------------------------------
# 4. decals (PIL rasterised in a subprocess with the system python3)
# ----------------------------------------------------------------------------
DECAL_SCRIPT = os.path.join(HERE, 'bdb_decals.py')
FONT_DIR = '/usr/share/fonts/truetype'
FONTS = {
    'sans_bold': '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
    'sans': '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf',
    'mono_bold': '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf',
    'mono': '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
    'serif_bold': '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf',
}


def render_decal_images(specs, out_dir):
    """specs: list of dicts {name, w, h, items:[...]} -> PNG paths (see bdb_decals.py)."""
    os.makedirs(out_dir, exist_ok=True)
    spec_path = os.path.join(out_dir, 'decals_spec.json')
    for s in specs:
        s['out'] = os.path.join(out_dir, s['name'] + '.png')
    with open(spec_path, 'w') as f:
        json.dump({'fonts': FONTS, 'decals': specs}, f, indent=1)
    r = subprocess.run(['python3', '-I', DECAL_SCRIPT, spec_path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('decal render failed: ' + r.stderr)
    return {s['name']: s['out'] for s in specs}


def add_decal(name, img_path, center, normal, up, w, h, kind='engrave', depth=0.004, fill=None,
              color=None, fill_amt=1.0):
    """Register a projected decal. normal: outward surface direction; up: image up direction."""
    n = Vector(normal).normalized()
    u = Vector(up)
    u = (u - n * u.dot(n)).normalized()
    r = u.cross(n)
    M = Matrix((r, u, n)).transposed().to_4x4()
    M.translation = Vector(center)
    e = bpy.data.objects.new('DECAL_' + name, None)
    e.empty_display_type = 'IMAGE' if False else 'PLAIN_AXES'
    e.matrix_world = M
    link(e)
    img = bpy.data.images.load(img_path, check_existing=True)
    img.colorspace_settings.name = 'sRGB'
    d = dict(name=name, empty=e, image=img, w=w, h=h, depth=depth, axis=tuple(n), kind=kind, fill=fill,
             color=color, fill_amt=fill_amt)
    DECALS.append(d)
    return d


# ----------------------------------------------------------------------------
# 5. finishes (placeholders during modelling), UV atlas, baking, glTF material
# ----------------------------------------------------------------------------
import numpy as np

FIN_REG = {}
_PREVIEW_RGB = {}


def F(key, **over):
    """Placeholder material for finish `key` (+ overrides). Replaced by a procedural
    surface at bake time (build_surfaces)."""
    suffix = ''
    if over:
        suffix = '_' + str(abs(hash(json.dumps(over, sort_keys=True, default=str))) % 100000)
    name = 'F_' + key + suffix
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    p = dict(FINISH[key])
    p.update(over)
    FIN_REG[name] = p
    b = p['base']
    m.diffuse_color = (b[0], b[1], b[2], 1.0)
    return m


def objs_materials(objs):
    seen = []
    for o in objs:
        for s in o.material_slots:
            if s.material and s.material not in seen:
                seen.append(s.material)
    return seen


def select_only(objs, active=None):
    for o in list(bpy.context.view_layer.objects):
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def uv_atlas(objs, res=2048, margin_px=8, angle=60.0, weights=None, island_weight=None, margin_frac=None,
             keep=()):
    """Smart-project all objects into one shared atlas.
    * uniform texel density (average_islands_scale), then
    * per-object density weights and/or a per-island weight function
      island_weight(centroid_world, normal_world, enclosed_fraction) -> scale factor
      (used to give the parts close to the first-person camera more texels and
       hidden/enclosed faces fewer), then
    * packed with a fixed pixel margin.
    Objects named in `keep` already carry authored islands in their 'UVMap' layer (e.g. a sleeve unwrapped as a
    flat cloth panel): they are not re-projected, only rescaled and packed with the rest. Extra UV layers
    (anything not called 'UVMap', e.g. 'cloth' = panel coordinates in metres) are left untouched."""
    from bpy_extras import bmesh_utils
    stash = {}
    for o in objs:
        me = o.data
        if o.name in keep and 'UVMap' in me.uv_layers:
            buf = np.empty(len(me.loops) * 2, np.float32)
            me.uv_layers['UVMap'].data.foreach_get('uv', buf)
            stash[o.name] = buf
        for lay in [l for l in me.uv_layers if l.name == 'UVMap']:
            me.uv_layers.remove(lay)
        lay = me.uv_layers.new(name='UVMap')
        me.uv_layers.active = lay
        lay.active_render = True
    select_only(objs)
    ts = bpy.context.scene.tool_settings
    ts.use_uv_select_sync = True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=radians(angle), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in objs:
        if o.name in stash:
            o.data.uv_layers['UVMap'].data.foreach_set('uv', stash[o.name])
            o.data.update()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    bvh = None
    if island_weight is not None:
        dg = bpy.context.evaluated_depsgraph_get()
        allv, allf = [], []
        for o in objs:
            off = len(allv)
            mw = o.matrix_world
            allv += [mw @ v.co for v in o.data.vertices]
            allf += [[off + i for i in p.vertices] for p in o.data.polygons]
        bvh = BVHTree.FromPolygons(allv, allf)
    n_isl = 0
    for o in objs:
        k_obj = (weights or {}).get(o.name, 1.0)
        if island_weight is None and abs(k_obj - 1.0) < 1e-6:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        uvl = bm.loops.layers.uv.active
        mw = o.matrix_world
        nmat = mw.to_3x3().inverted().transposed()
        for isl in bmesh_utils.bmesh_linked_uv_islands(bm, uvl):
            n_isl += 1
            k = k_obj
            if island_weight is not None:
                a_tot = 0.0
                c = Vector()
                nrm = Vector()
                for f in isl:
                    a = f.calc_area()
                    a_tot += a
                    c += (mw @ f.calc_center_median()) * a
                    nrm += (nmat @ f.normal) * a
                if a_tot > 0:
                    c /= a_tot
                nrm = nrm.normalized() if nrm.length > 0 else Vector((0, 0, 1))
                # enclosed test: rays along face normals from up to 6 faces
                step = max(1, len(isl) // 6)
                hits = 0
                tests = 0
                for f in isl[::step][:6]:
                    fc = mw @ f.calc_center_median()
                    fn = (nmat @ f.normal).normalized()
                    hit = bvh.ray_cast(fc + fn * 2e-4, fn, 0.025)
                    tests += 1
                    if hit[0] is not None:
                        hits += 1
                k *= island_weight(c, nrm, hits / max(1, tests))
            if abs(k - 1.0) < 1e-6:
                continue
            uc = Vector((0.0, 0.0))
            cnt = 0
            for f in isl:
                for l in f.loops:
                    uc += l[uvl].uv
                    cnt += 1
            uc /= max(1, cnt)
            for f in isl:
                for l in f.loops:
                    l[uvl].uv = uc + (l[uvl].uv - uc) * k
        bm.to_mesh(o.data)
        bm.free()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION',
                            margin=margin_frac if margin_frac is not None else margin_px / res,
                            shape_method='CONCAVE', scale=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    log('uv atlas: %d islands weighted' % n_isl)
    for o in objs:
        log('texel density %-14s %5.0f px/m @%d' % (o.name, texel_density(o, res), res))


def fp_island_weight(eye, behind_k=0.55, near=0.16, lo=0.55, hi=1.7, enclosed_k=0.35):
    """Island weight favouring surfaces near the first-person eye point (Blender coords)."""
    eye = Vector(eye)

    def fn(c, n, enclosed):
        if c.y < eye.y - 0.01:
            k = behind_k
        else:
            d = max(0.03, (c - eye).length)
            k = max(lo, min(hi, (near / d) ** 0.65))
        if enclosed > 0.6:
            k *= enclosed_k
        return k
    return fn


def texel_density(ob, res):
    me = ob.data
    uvl = me.uv_layers.active.data
    a3 = 0.0
    a2 = 0.0
    for p in me.polygons:
        a3 += p.area
        lo = list(p.loop_indices)
        uv = [uvl[i].uv for i in lo]
        s = 0.0
        for i in range(1, len(uv) - 1):
            e1 = uv[i] - uv[0]
            e2 = uv[i + 1] - uv[0]
            s += abs(e1.x * e2.y - e1.y * e2.x) / 2
        a2 += s
    if a3 <= 0:
        return 0
    return sqrt(a2 / a3) * res


def new_image(name, res, colorspace='sRGB', alpha=False):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, res, res, alpha=alpha, float_buffer=False)
    img.colorspace_settings.name = colorspace
    return img


def img_np(img):
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def np_img(arr, name, colorspace='Non-Color'):
    h, w = arr.shape[:2]
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], axis=2)
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    return img


def save_png(img, path):
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    return path


def do_bake(objs, btype, samples, margin=0):
    """Bake all objs into the active image-texture targets. margin stays 0: Blender extends the margin object by
    object, so with several objects in one atlas the margin of one object overwrites the texels of its
    neighbours (visible as shards of the wrong material near island borders). fill_margin() dilates afterwards
    from the coverage of the WHOLE atlas instead."""
    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.margin = margin
    sc.render.bake.margin_type = 'EXTEND'
    sc.render.bake.use_clear = True
    select_only(objs)
    t = time.time()
    gpu_retry(lambda: bpy.ops.object.bake(type=btype, margin=margin, margin_type='EXTEND', use_clear=True,
                                          normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y',
                                          normal_b='POS_Z', target='IMAGE_TEXTURES',
                                          use_selected_to_active=False), 'bake ' + btype)
    log('bake %s (%d spp) %.1fs' % (btype, samples, time.time() - t))


def np_resize(a, res):
    """Bilinear resize of a square HxW[xC] float array to res x res."""
    h = a.shape[0]
    if h == res:
        return a
    x = (np.arange(res, dtype=np.float32) + 0.5) * (h / res) - 0.5
    x0 = np.clip(np.floor(x).astype(np.int32), 0, h - 1)
    x1 = np.clip(x0 + 1, 0, h - 1)
    f = np.clip(x - x0, 0.0, 1.0).astype(np.float32)
    fy = f.reshape(res, 1) if a.ndim == 2 else f.reshape(res, 1, 1)
    rows = a[x0] * (1 - fy) + a[x1] * fy
    fx = f.reshape(1, res) if a.ndim == 2 else f.reshape(1, res, 1)
    return rows[:, x0] * (1 - fx) + rows[:, x1] * fx


def _blur3(a):
    """Separable [1 2 1]/4 blur (removes the sampling noise of the mask bakes)."""
    b = a.copy()
    b[1:-1] = (a[:-2] + 2 * a[1:-1] + a[2:]) * 0.25
    c = b.copy()
    c[:, 1:-1] = (b[:, :-2] + 2 * b[:, 1:-1] + b[:, 2:]) * 0.25
    return c


_FILL = {}


def _fill_index(cov, iters):
    """For every texel the flat index of the nearest covered texel (-1 where none within iters)."""
    h, w = cov.shape
    idx = np.where(cov, np.arange(h * w, dtype=np.int32).reshape(h, w), np.int32(-1))
    for it in range(iters):
        if not (idx < 0).any():
            break
        new = idx.copy()
        nb = ((0, 1), (0, -1), (1, 0), (-1, 0)) if it % 2 else \
             ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))
        for dy, dx in nb:
            sh = np.roll(idx, (dy, dx), axis=(0, 1))
            m = (new < 0) & (sh >= 0)
            new[m] = sh[m]
        idx = new
    return idx


def fill_margin(img, key, kind='color', iters=None):
    """Dilate the baked islands of `img` (baked with margin 0 into an RGBA image: alpha = coverage) into the
    empty atlas space and return the result as an HxWx4 float array with alpha 1. The coverage and the
    nearest-texel map are computed once per `key` (all the bakes of one atlas at one resolution share them).
    Texels farther than the dilation get the mean colour ('color') or a flat normal ('normal') so that the low
    mips do not darken toward the island borders."""
    a = img_np(img)
    h, w = a.shape[:2]
    if key not in _FILL:
        cov = a[:, :, 3] > 0.5
        frac = float(cov.mean())
        if frac > 0.985 or frac < 0.02:
            raise RuntimeError('fill_margin: coverage %.3f is not usable (image without alpha?)' % frac)
        t = time.time()
        n = iters if iters is not None else max(6, w // 128)
        _FILL[key] = (cov, _fill_index(cov, n))
        log('atlas %s: coverage %.1f%%, margin fill %d px (%.1fs)' % (key, 100 * frac, n, time.time() - t))
    cov, idx = _FILL[key]
    flat = a.reshape(-1, 4)
    out = flat[np.clip(idx, 0, None).ravel()].reshape(h, w, 4)
    far = idx < 0
    if far.any():
        if kind == 'normal':
            out[far] = (0.5, 0.5, 1.0, 1.0)
        else:
            out[far] = np.append(a[cov][:, :3].mean(axis=0), 1.0)
    out[:, :, 3] = 1.0
    return out


def bake_masks(objs, res, samples=96, hide=()):
    cpu = on_cpu()
    if cpu:          # ray-heavy pass: fewer rays per pixel on the CPU, then a light blur
        mask = make_mask_material(0.34)
        samples = max(12, int(samples * 0.19))
    else:
        mask = make_mask_material()
    info = CHAN[mask.name]
    imgA = new_image('MASK_A', res, 'Non-Color', alpha=True)
    imgB = new_image('MASK_B', res, 'Non-Color', alpha=True)
    _FILL.pop('mask', None)
    saved = []
    for o in objs:
        saved.append([s.material for s in o.material_slots])
        for s in o.material_slots:
            s.material = mask
    hidden = []
    for o in hide:
        if not o.hide_render:
            o.hide_render = True
            hidden.append(o)
    nt = mask.node_tree
    for img, key in ((imgA, 'A'), (imgB, 'B')):
        info['target'].image = img
        nt.links.new(info[key], info['emit'].inputs['Color'])
        do_bake(objs, 'EMIT', samples)
    for o, mats in zip(objs, saved):
        for s, m in zip(o.material_slots, mats):
            s.material = m
    for o in hidden:
        o.hide_render = False
    out = []
    for img, nm in ((imgA, 'MASK_A'), (imgB, 'MASK_B')):
        a = fill_margin(img, 'mask')
        if cpu:
            a[:, :, :3] = _blur3(a[:, :, :3])
        out.append(np_img(a, nm, 'Non-Color'))
    imgA, imgB = out
    MASKS['A'] = imgA
    MASKS['B'] = imgB
    return imgA, imgB


def build_surfaces(objs, extra_fns=None):
    """Replace placeholder finish materials with procedural bakeable surfaces."""
    made = {}
    for o in objs:
        for s in o.material_slots:
            m = s.material
            if m is None:
                continue
            if m.name in FIN_REG:
                if m.name not in made:
                    ex = (extra_fns or {}).get(m.name)
                    made[m.name] = make_surface('S' + m.name[1:], FIN_REG[m.name], extra=ex)
                s.material = made[m.name]
    return list(made.values())


def bake_channels(objs, res, out_dir, prefix, samples=6, hide=()):
    mats = objs_materials(objs)
    for m in mats:
        if m.name not in CHAN:
            raise RuntimeError('material %s is not bakeable' % m.name)
    imgs = {
        'color': new_image(prefix + '_base', res, 'sRGB', alpha=True),
        'rough': new_image(prefix + '_rough', res, 'Non-Color', alpha=True),
        'metal': new_image(prefix + '_metal', res, 'Non-Color', alpha=True),
    }
    _FILL.pop('chan', None)
    hidden = []
    for o in hide:
        if not o.hide_render:
            o.hide_render = True
            hidden.append(o)
    for ch, img in imgs.items():
        for m in mats:
            info = CHAN[m.name]
            nt = m.node_tree
            nt.links.new(info[ch] if isinstance(info[ch], bpy.types.NodeSocket) else _const(nt, info[ch]),
                         info['emit'].inputs['Color'])
            nt.links.new(info['emit'].outputs[0], info['out'].inputs['Surface'])
            info['target'].image = img
            nt.nodes.active = info['target']
        do_bake(objs, 'EMIT', samples)
    nimg = new_image(prefix + '_normal', res, 'Non-Color', alpha=True)
    for m in mats:
        info = CHAN[m.name]
        nt = m.node_tree
        nt.links.new(info['bsdf'].outputs[0], info['out'].inputs['Surface'])
        info['target'].image = nimg
        nt.nodes.active = info['target']
    do_bake(objs, 'NORMAL', max(4, samples))
    for o in hidden:
        o.hide_render = False
    # margins: dilate every map from the coverage of the whole atlas (see do_bake)
    filled = {k: fill_margin(img, 'chan') for k, img in imgs.items()}
    nfill = fill_margin(nimg, 'chan', kind='normal')
    imgs['color'] = np_img(filled['color'], prefix + '_base', 'sRGB')
    nimg = np_img(nfill, prefix + '_normal', 'Non-Color')
    _FILL.pop('chan', None)
    # pack ORM
    occ = np_resize(img_np(MASKS['A'])[:, :, 2], res)
    rough = filled['rough'][:, :, 0]
    metal = filled['metal'][:, :, 0]
    occ = 0.25 + 0.75 * occ           # keep AO gentle (three.js multiplies indirect light only)
    orm = np.stack([occ, rough, metal], axis=2)
    orm_img = np_img(orm, prefix + '_orm', 'Non-Color')
    os.makedirs(out_dir, exist_ok=True)
    paths = {
        'base': save_png(imgs['color'], os.path.join(out_dir, prefix + '_base.png')),
        'normal': save_png(nimg, os.path.join(out_dir, prefix + '_normal.png')),
        'orm': save_png(orm_img, os.path.join(out_dir, prefix + '_orm.png')),
    }
    save_png(MASKS['A'], os.path.join(out_dir, prefix + '_maskA.png'))
    save_png(MASKS['B'], os.path.join(out_dir, prefix + '_maskB.png'))
    return paths


def bake_color(objs, res, out_dir, prefix, samples=6):
    """Base colour only: another colourway of objects whose full set was baked with bake_channels (same UVs,
    surfaces rebuilt with other colours). Returns the PNG path."""
    mats = objs_materials(objs)
    for m in mats:
        if m.name not in CHAN:
            raise RuntimeError('material %s is not bakeable' % m.name)
    img = new_image(prefix + '_base', res, 'sRGB', alpha=True)
    for m in mats:
        info = CHAN[m.name]
        nt = m.node_tree
        nt.links.new(info['color'] if isinstance(info['color'], bpy.types.NodeSocket) else _const(nt, info['color']),
                     info['emit'].inputs['Color'])
        nt.links.new(info['emit'].outputs[0], info['out'].inputs['Surface'])
        info['target'].image = img
        nt.nodes.active = info['target']
    do_bake(objs, 'EMIT', samples)
    _FILL.pop('chan', None)
    filled = fill_margin(img, 'chan')
    _FILL.pop('chan', None)
    os.makedirs(out_dir, exist_ok=True)
    return save_png(np_img(filled, prefix + '_base', 'sRGB'), os.path.join(out_dir, prefix + '_base.png'))


# ----------------------------------------------------------------------------
# 5b. finish map: what the game's shader needs to know and the glTF textures do not say
#     (src/weapons/weaponMaterials.js; public/assets/weapons/mat/<id>.webp, same UVs as the atlas)
# ----------------------------------------------------------------------------
# R = finish class / 7. Neighbouring classes look alike, so the texel that filters between two of them does not show.
# G = where the coating rubs through to the metal: exposed edges x how much that zone is handled or knocked
# B = 0.5 neutral; above, burnished and oiled by the hand; below, dust and grime held in the corners
FINISH_CLASS = {'poly': 0, 'g10': 0, 'shell': 0, 'rubber': 1, 'antiglare': 1, 'wood': 2, 'cerakote': 3, 'paint': 3, 'optic': 4,
                'anod': 4, 'steel_park': 5, 'steel_carbon': 5, 'blade_coat': 5, 'steel_nitride': 6,
                'steel_black': 6, 'blued': 6, 'steel_bare': 7, 'blade_edge': 7, 'brass': 7, 'copper': 7,
                'tin': 7, 'zinc': 7}
# per object: (wear, hand polish), 0..1; everything else (0.30, 0.15)
PART_USE = {'Bolt': (0.90, 0.45), 'ChargingHandle': (1.0, 0.8), 'Mag': (0.65, 0.35), 'Trigger': (0.8, 1.0),
            'Optic': (0.50, 0.25), 'Pump': (0.6, 0.8), 'Blade': (1.0, 0.1), 'Spoon': (0.85, 0.35), 'Pin': (0.5, 0.5),
            'Shell': (0.4, 0.4)}


def finish_class(key):
    best = max((k for k in FINISH_CLASS if key.startswith(k)), key=len, default=None)
    if best is None:
        raise RuntimeError('finish without class for the game shader: ' + key)
    return FINISH_CLASS[best]


def _class_material(name, key, zones):
    """Emission material of the finish map for one finish. zones: [(centre, radius, wear, polish)] in weapon space."""
    mat = bpy.data.materials.new('C_' + name)
    nt = mat.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    g = nb.geom()
    P, Nw = g.outputs['Position'], g.outputs['Normal']
    UV = nb.coords().outputs['UV']
    convex, cavity, occl = nb.sepc(nb.image(MASKS['A'], UV, ext='EXTEND').outputs['Color'])
    curv, _, _ = nb.sepc(nb.image(MASKS['B'], UV, ext='EXTEND').outputs['Color'])
    use = nb.n('ShaderNodeObjectInfo').outputs['Color']
    wear, polish, _ = nb.sepc(use)
    for c, r, w, p in zones:
        d = nb.vmath('LENGTH', nb.vmath('SUBTRACT', P, tuple(c)))
        k = nb.inv(nb.smooth(r * 0.45, r, d))
        wear = nb.mx(wear, nb.mul(k, w))
        polish = nb.mx(polish, nb.mul(k, p))
    # wear envelope: the edge itself plus a fainter scuffed band around it, uneven along the part. The shader breaks
    # it into chips with its fine noise (a map this size cannot hold a crisp chip)
    edge = nb.mul(nb.smooth(0.05, 0.42, convex), nb.smooth(0.01, 0.14, curv))
    run = nb.noise(P, 34.0, detail=4.0, rough=0.62)
    region = nb.noise(P, 9.0, detail=2.0, rough=0.5)
    uneven = nb.clamp01(nb.add(0.25, nb.mul(nb.smooth(0.34, 0.66, nb.add(nb.mul(run, 0.6), nb.mul(region, 0.4))), 0.95)))
    scuff = nb.mul(nb.mul(nb.smooth(0.52, 0.72, nb.noise(P, 60.0, detail=5.0, rough=0.7)), nb.smooth(0.55, 0.9, wear)), 0.30)
    open_ = nb.inv(nb.smooth(0.10, 0.45, cavity))
    G = nb.mul(nb.mx(nb.mul(edge, nb.mul(wear, uneven)), nb.mul(scuff, wear)), open_)
    # hand: smooth blotches on the exposed faces; dirt: corners first, more on what faces up, in flecks
    _, _, nz = nb.sep(Nw)
    blot = nb.smooth(0.36, 0.66, nb.noise(P, 26.0, detail=3.0, rough=0.55, dist=0.4))
    hand = nb.mul(nb.mul(polish, nb.add(0.35, nb.mul(blot, 0.65))), open_)
    up = nb.add(0.45, nb.mul(nb.smooth(-0.2, 0.9, nz), 0.55))
    fleck = nb.smooth(0.30, 0.70, nb.noise(P, 120.0, detail=6.0, rough=0.7))
    crud = nb.mul(nb.mul(nb.smooth(0.14, 0.62, cavity), up), nb.add(0.35, nb.mul(fleck, 0.65)))
    film = nb.mul(nb.mul(nb.smooth(0.55, 0.95, nz), nb.smooth(0.45, 0.75, nb.noise(P, 45.0, 6.0, 0.7))), 0.28)
    dirt = nb.mul(nb.mx(crud, film), nb.sub(1.0, nb.mul(hand, 0.8)))
    B = nb.clamp01(nb.add(0.5, nb.sub(nb.mul(hand, 0.5), nb.mul(dirt, 0.5))))
    # markings (paint in the engraving, print, stickers) are paint whatever is underneath, and do not wear or collect dust here
    R = finish_class(key) / 7.0
    _, fill_m, _, paint_m, _, stk_m, _ = _decal_network(nb, Nw)
    ink = None
    for m in (fill_m, paint_m, stk_m):
        if not isinstance(m, float):
            ink = m if ink is None else nb.mx(ink, m)
    if ink is not None:
        ink = nb.smooth(0.10, 0.45, ink)
        R = nb.mixf(ink, R, FINISH_CLASS['paint'] / 7.0)
        G = nb.mul(G, nb.inv(ink))
        B = nb.mixf(nb.mul(ink, 0.7), B, 0.5)
    emit = nb.n('ShaderNodeEmission')
    nb.set(emit.inputs['Color'], nb.combc(R, G, B))
    out = nb.n('ShaderNodeOutputMaterial')
    nt.links.new(emit.outputs[0], out.inputs['Surface'])
    tgt = nb.n('ShaderNodeTexImage')
    tgt.name = 'BAKE_TARGET'
    nt.nodes.active = tgt
    return mat, tgt


FINISH_MAPS = {}          # weapon id -> finish map baked in this run, waiting for its GLB


def bake_class_map(objs, wid, res=2048, hide=(), zones=None, out=None):
    """Bake the finish map of a weapon (needs the atlas UVs, stage-A masks and the F_* placeholder finishes).
    zones default to the manifest points: muzzle, ejection port, both hands."""
    if zones is None:
        zones = [((0.0, 0.0, 0.0), 0.075, 0.35, 1.0)]
        pts = {}
        if os.path.exists(MANIFEST):
            with open(MANIFEST) as f:
                pts = json.load(f).get(wid, {}).get('points', {})
        b = {k: (v[0], -v[2], v[1]) for k, v in pts.items()}
        for k, r, w, p in (('Muzzle', 0.055, 1.0, 0.0), ('Eject', 0.055, 0.75, 0.25), ('LeftHand', 0.085, 0.45, 1.0)):
            if k in b and wid not in ('knife', 'frag'):
                zones.append((b[k], r, w, p))
    saved = [[s.material for s in o.material_slots] for o in objs]
    made = {}
    img = new_image(wid + '_mat', res, 'Non-Color', alpha=True)
    for o in objs:
        o.color = (*PART_USE.get(o.name, (0.30, 0.15)), 0.0, 1.0)
        for s in o.material_slots:
            m = s.material
            key = m.name[2:]                       # F_<finish>[_<hash>] or S_<finish>[_<hash>]
            if m.name not in made:
                made[m.name] = _class_material(m.name, key, zones)
                made[m.name][1].image = img
            s.material = made[m.name][0]
    hidden = [o for o in hide if not o.hide_render]
    for o in hidden:
        o.hide_render = True
    do_bake(objs, 'EMIT', 4)
    for o in hidden:
        o.hide_render = False
    for o, mats in zip(objs, saved):
        for s, m in zip(o.material_slots, mats):
            s.material = m
    _FILL.pop('mat', None)
    a = fill_margin(img, 'mat')
    _FILL.pop('mat', None)
    if out is None:                           # published together with its GLB (export_glb): their UVs must match
        out = os.path.join(BUILD, wid, 'tex', wid + '_mat.webp')
        FINISH_MAPS[wid] = out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    png = os.path.join(BUILD, wid, 'tex', wid + '_mat.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    save_png(np_img(a, wid + '_mat', 'Non-Color'), png)
    # lossless (lossy WebP halves the chroma, and here every channel is data), with G and B in 32 and 48 steps
    code = ('import sys; from PIL import Image; im = Image.open(sys.argv[1]).convert("RGB"); r, g, b = im.split(); '
            'q = lambda n: [round(round(i * n / 255) * 255 / n) for i in range(256)]; '
            'im = Image.merge("RGB", (r.point(q(56)), g.point(q(32)), b.point(q(48)))); '
            'im.save(sys.argv[2], lossless=True, quality=100, method=6)')
    subprocess.run(['python3', '-I', '-c', code, png, out], check=True)
    log('finish map -> %s (%.0f KB)' % (out, os.path.getsize(out) / 1024))
    return out


def check_uvs(objs, glb):
    """Largest distance (in texels of 2048) from a UV of `objs` to the nearest one in the published GLB: 0 = same atlas."""
    from mathutils.kdtree import KDTree
    with open(glb, 'rb') as f:
        data = f.read()
    jl = int.from_bytes(data[12:16], 'little')
    j = json.loads(data[20:20 + jl])
    base = 20 + jl + 8
    worst = 0.0
    for o in objs:
        nd = next((n for n in j['nodes'] if n.get('name') == o.name and 'mesh' in n), None)
        if nd is None:
            log('uv check: no node', o.name)
            worst = 1e9
            continue
        uv = []
        for pr in j['meshes'][nd['mesh']]['primitives']:
            ac = j['accessors'][pr['attributes']['TEXCOORD_0']]
            bv = j['bufferViews'][ac['bufferView']]
            off = base + bv.get('byteOffset', 0) + ac.get('byteOffset', 0)
            if bv.get('byteStride', 8) != 8 or ac['componentType'] != 5126:
                raise RuntimeError('uv check: unexpected layout')
            uv.append(np.frombuffer(data, np.float32, ac['count'] * 2, off).reshape(-1, 2))
        uv = np.concatenate(uv)
        kd = KDTree(len(uv))
        for i, (u, v) in enumerate(uv):
            kd.insert((u, 1.0 - v, 0.0), i)
        kd.balance()
        lay = o.data.uv_layers.active.data
        buf = np.empty(len(lay) * 2, np.float32)
        lay.foreach_get('uv', buf)
        buf = np.unique(np.round(buf.reshape(-1, 2), 6), axis=0)
        d = max(kd.find((u, v, 0.0))[2] for u, v in buf) * 2048
        log('uv check %-14s %.3f texels' % (o.name, d))
        worst = max(worst, d)
    return worst


def _const(nt, v):
    nd = nt.nodes.new('ShaderNodeValue')
    nd.outputs[0].default_value = float(v)
    return nd.outputs[0]


def gltf_output_group():
    name = 'glTF Material Output'
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    ng = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    ng.interface.new_socket('Thickness', in_out='INPUT', socket_type='NodeSocketFloat')
    ng.nodes.new('NodeGroupInput')
    return ng


def load_image(path, colorspace):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = colorspace
    return img


def make_gltf_material(name, paths, alpha_blend=False):
    mat = bpy.data.materials.new(name)
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    bsdf = nb.n('ShaderNodeBsdfPrincipled')
    out = nb.n('ShaderNodeOutputMaterial')
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    tb = nb.image(load_image(paths['base'], 'sRGB'))
    nt.links.new(tb.outputs['Color'], bsdf.inputs['Base Color'])
    to = nb.image(load_image(paths['orm'], 'Non-Color'))
    r, g, b = nb.sepc(to.outputs['Color'])
    nt.links.new(g, bsdf.inputs['Roughness'])
    nt.links.new(b, bsdf.inputs['Metallic'])
    grp = nb.n('ShaderNodeGroup')
    grp.node_tree = gltf_output_group()
    nt.links.new(r, grp.inputs['Occlusion'])
    tn = nb.image(load_image(paths['normal'], 'Non-Color'))
    nm = nb.n('ShaderNodeNormalMap', space='TANGENT')
    nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_lens_material(name='M_Lens', tint=(0.55, 0.78, 0.72), alpha=0.22, rough=0.04):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF') or nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (*tint, 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = 0.0
    bsdf.inputs['Alpha'].default_value = alpha
    bsdf.inputs['Specular IOR Level'].default_value = 0.8
    mat.surface_render_method = 'BLENDED'
    try:
        mat.blend_method = 'BLEND'
    except Exception:
        pass
    mat.use_backface_culling = False
    return mat


def lens_texture(path, res=512, tint=(0.10, 0.17, 0.16), clear=0.055, seed=7, round_=False):
    """RGBA glass map for the eye-side window of an optic (sRGB values; alpha = how much the glass covers the scene):
    almost clear in the middle, a soft dark rim where the housing shades the edge of the pane, a faint slanted
    sky glare, a few wipe smears and dust specks. Written as straight-alpha PNG."""
    rng = np.random.default_rng(seed)
    v, u = np.mgrid[0:res, 0:res].astype(np.float32)
    u = (u + 0.5) / res
    v = (v + 0.5) / res
    if round_:
        d_edge = 0.5 - np.sqrt((u - 0.5) ** 2 + (v - 0.5) ** 2)
    else:
        d_edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    rim = np.clip(1.0 - d_edge / 0.085, 0.0, 1.0) ** 2.2
    col = np.empty((res, res, 3), np.float32)
    col[:] = tint
    a = np.full((res, res), clear, np.float32) + rim * 0.34
    # slanted glare bands (a window reflection): light, low coverage
    t = u * 0.94 + v * 0.34
    for c, w, k in ((0.52, 0.060, 0.050), (0.66, 0.022, 0.035)):
        g = np.exp(-((t - c) / w) ** 2) * k
        col += (np.array((0.62, 0.74, 0.80), np.float32) - col) * (g / (a + g + 1e-6))[:, :, None]
        a += g
    # wipe smears: long soft arcs
    for _ in range(3):
        cx, cy, r = rng.uniform(-0.4, 1.4), rng.uniform(-1.2, -0.3), rng.uniform(0.9, 1.9)
        d = np.abs(np.sqrt((u - cx) ** 2 + (v - cy) ** 2) - r)
        g = np.exp(-(d / rng.uniform(0.012, 0.03)) ** 2) * rng.uniform(0.012, 0.022)
        col += (np.array((0.45, 0.47, 0.46), np.float32) - col) * (g / (a + g + 1e-6))[:, :, None]
        a += g
    # dust specks, denser toward the rim
    for _ in range(90):
        cx, cy = rng.uniform(0.02, 0.98, 2)
        de = min(cx, 1 - cx, cy, 1 - cy)
        if rng.uniform() < 0.55 and de > 0.16:
            continue
        r = rng.uniform(0.6, 1.9) / res
        g = np.clip(1.0 - np.sqrt((u - cx) ** 2 + (v - cy) ** 2) / r, 0.0, 1.0) * rng.uniform(0.18, 0.42)
        col += (np.array((0.70, 0.67, 0.60), np.float32) - col) * (g / (a + g + 1e-6))[:, :, None]
        a += g
    rgba = np.concatenate([np.clip(col, 0, 1), np.clip(a, 0, 1)[:, :, None]], axis=2)
    name = os.path.basename(path)
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, res, res, alpha=True, float_buffer=False)
    img.colorspace_settings.name = 'sRGB'
    img.alpha_mode = 'STRAIGHT'
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    save_png(img, path)
    return path


def make_lens_materials(wid, coat=(0.62, 0.30, 0.10), tint=(0.10, 0.17, 0.16), clear=0.055, coat_alpha=0.62,
                        round_=False, seed=7):
    """Glass of an optic, two single-sided materials (see split_lens):
      M_Lens      eye side: a nearly clear pane; alpha/colour from a small RGBA map (rim shading, glare, dust)
      M_LensCoat  front side: the reflective coating seen from outside (metallic, coloured, mostly opaque)
    One layer of glass in front of the eye instead of the four stacked faces of a double-sided box."""
    path = lens_texture(os.path.join(BUILD, wid, 'tex', wid + '_lens.png'), tint=tint, clear=clear, seed=seed,
                        round_=round_)
    mats = []
    for nm in ('M_Lens', 'M_LensCoat'):
        mat = bpy.data.materials.new(nm)
        nt = mat.node_tree
        bsdf = nt.nodes.get('Principled BSDF') or nt.nodes.new('ShaderNodeBsdfPrincipled')
        if nm == 'M_Lens':
            tex = nt.nodes.new('ShaderNodeTexImage')
            tex.image = load_image(path, 'sRGB')
            tex.image.alpha_mode = 'STRAIGHT'
            nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
            nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
            bsdf.inputs['Roughness'].default_value = 0.06
            bsdf.inputs['Metallic'].default_value = 0.0
        else:
            bsdf.inputs['Base Color'].default_value = (*coat, 1)
            bsdf.inputs['Roughness'].default_value = 0.07
            bsdf.inputs['Metallic'].default_value = 1.0
            bsdf.inputs['Alpha'].default_value = coat_alpha
        mat.surface_render_method = 'BLENDED'
        try:
            mat.blend_method = 'BLEND'
        except Exception:
            pass
        mat.use_backface_culling = True
        mats.append(mat)
    return mats


def split_lens(ob, mats):
    """Reduce a lens object (thin boxes / discs along Y) to its two outer glass faces: the rear-most face looking
    at the eye (-Y, material 0 = M_Lens, UVs 0..1 across the pane) and the front-most face looking forward
    (+Y, material 1 = M_LensCoat). Everything else (rims, inner faces) is removed."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    rear = [f for f in bm.faces if f.normal.y < -0.9]
    front = [f for f in bm.faces if f.normal.y > 0.9]
    if not rear or not front:
        bm.free()
        raise RuntimeError('split_lens: %s has no faces across Y' % ob.name)
    y0 = min(f.calc_center_median().y for f in rear)
    y1 = max(f.calc_center_median().y for f in front)
    keep_r = [f for f in rear if f.calc_center_median().y < y0 + 2e-4]
    keep_f = [f for f in front if f.calc_center_median().y > y1 - 2e-4]
    keep = set(keep_r) | set(keep_f)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context='FACES')
    uvl = bm.loops.layers.uv.verify()
    for grp, mi in ((keep_r, 0), (keep_f, 1)):
        grp = [f for f in grp if f.is_valid]
        xs = [v.co.x for f in grp for v in f.verts]
        zs = [v.co.z for f in grp for v in f.verts]
        x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
        for f in grp:
            f.material_index = mi
            f.smooth = False
            for l in f.loops:
                l[uvl].uv = ((l.vert.co.x - x0) / max(1e-9, x1 - x0), (l.vert.co.z - z0) / max(1e-9, z1 - z0))
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    return ob


def make_emissive_material(name='M_Reticle', color=(1.0, 0.04, 0.02), strength=6.0):
    mat = bpy.data.materials.new(name)
    mat.use_backface_culling = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF') or nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.05, 0.0, 0.0, 1)
    bsdf.inputs['Roughness'].default_value = 0.5
    bsdf.inputs['Emission Color'].default_value = (*color, 1)
    bsdf.inputs['Emission Strength'].default_value = strength
    return mat


def make_flat_material(name, color, rough=0.5, metal=0.0, emit=None, emit_strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_backface_culling = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF') or nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if emit:
        bsdf.inputs['Emission Color'].default_value = (*emit, 1)
        bsdf.inputs['Emission Strength'].default_value = emit_strength
    return mat


def bake_weapon_textures(objs, wid, res=2048, quick=False, hide=(), weights=None, extra_fns=None,
                         margin_px=8, island_weight=None, mask_res=None, keep=()):
    """Full texturing: UV atlas -> masks -> procedural surfaces -> channel bakes -> glTF material.
    The masks (AO-like, low frequency) are baked at mask_res (default: at most 2048) and read back through the
    atlas UVs, so a 4096 set only pays for 4096 in the cheap emission/normal passes."""
    if quick:
        res = min(res, 1024)
    mask_res = min(res, mask_res or 2048)
    out_dir = os.path.join(BUILD, wid, 'tex')
    t0 = time.time()
    uv_atlas(objs, res=res, weights=weights, island_weight=island_weight, margin_frac=margin_px / 2048.0,
             keep=keep)
    setup_cycles(samples=16, denoise=False)
    solo = os.environ.get('BDB_ONLY_CLASSES')      # a folder: write only the finish map of the published GLB there
    if solo:
        off = check_uvs(objs, os.path.join(OUT_DIR, wid + '.glb'))
        if off > 0.5:
            raise RuntimeError('the atlas no longer matches the published GLB (%.2f texels): do a full build' % off)
    bake_masks(objs, mask_res, samples=48 if quick else 128, hide=hide)
    if solo:
        bake_class_map(objs, wid, hide=hide, out=os.path.join(solo, wid + '.webp'))
        log('only the finish map was asked for (BDB_ONLY_CLASSES)')
        sys.stdout.flush()
        os._exit(0)
    if not quick:
        bake_class_map(objs, wid, hide=hide)
    build_surfaces(objs, extra_fns=extra_fns)
    spp = 4 if quick else (8 if res <= 2048 else 4)
    if on_cpu():
        spp = max(2, spp // 2)
    paths = bake_channels(objs, res, out_dir, wid, samples=spp, hide=hide)
    mat = make_gltf_material('M_' + wid, paths)
    for o in objs:
        assign_mat(o, mat)
    log('textures baked in %.1fs -> %s' % (time.time() - t0, out_dir))
    return mat, paths


# ----------------------------------------------------------------------------
# 6. hierarchy / export / verification / manifest
# ----------------------------------------------------------------------------
def parent_keep(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw


def descendants(ob):
    out = [ob]
    for c in ob.children:
        out += descendants(c)
    return out


def export_glb(root, path, quality=88):
    objs = descendants(root)
    select_only(objs, root)
    for o in objs:
        o.hide_set(False)
        o.hide_render = False
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_yup=True,
              export_image_format='WEBP', export_image_quality=quality, export_texcoords=True,
              export_normals=True, export_tangents=False, export_materials='EXPORT', export_cameras=False,
              export_lights=False, export_animations=False, export_skins=False, export_morph=False,
              export_extras=False, export_attributes=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color='NONE')
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    log('exported', path, '%.1f KB' % (os.path.getsize(path) / 1024))
    wid = os.path.splitext(os.path.basename(path))[0]
    if wid in FINISH_MAPS:
        dst = os.path.join(os.path.dirname(path), 'mat', wid + '.webp')
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(FINISH_MAPS.pop(wid), dst + '.tmp')
        os.replace(dst + '.tmp', dst)
        log('finish map published', dst)
    return path


def read_glb_json(path):
    with open(path, 'rb') as f:
        data = f.read()
    magic, ver, length = struct.unpack('<III', data[:12])
    assert magic == 0x46546C67, 'not a GLB'
    clen, ctype = struct.unpack('<II', data[12:20])
    js = json.loads(data[20:20 + clen].decode('utf-8'))
    return js


def update_manifest(wid, entry):
    data = {}
    if os.path.exists(MANIFEST):
        try:
            data = json.load(open(MANIFEST))
        except Exception:
            data = {}
    old = data.get(wid, {})
    if isinstance(old, dict) and 'tp' in old and 'tp' not in entry:
        entry['tp'] = old['tp']          # keep the third-person LOD record across FP re-exports
    data[wid] = entry
    order = ['toro_ar', 'bravo_pistol', 'chispa_smg', 'trueno_sg', 'halcon_sr', 'frag_grenade', 'combat_knife']
    out = {k: data[k] for k in order if k in data}
    for k in data:
        if k not in out:
            out[k] = data[k]
    with open(MANIFEST, 'w') as f:
        json.dump(out, f, indent=2)
    log('manifest updated', wid)


def run_verify(wid, render=True, quick=False, views='side,34,fp'):
    """Spawn a fresh Blender to re-import the GLB, verify it, update the manifest and render."""
    if os.path.exists(os.path.join(BUILD, 'arms', 'hi', 'rest.npz')) and '"Arm_R' in json.dumps(
            read_glb_json(os.path.join(OUT_DIR, wid + '.glb'))['nodes']):
        import arms_hi                        # last step of the arms: current rest mesh, glove pushed out of the grip
        arms_hi.swap([wid])
    cmd = [BLENDER, '-b', '--factory-startup']
    turn = os.path.normpath(os.path.join(HERE, '..', 'turno_gpu.py'))
    if os.environ.get('BDB_GPU_TURN') and os.path.exists(turn):
        cmd += ['-P', turn]                  # the child takes its own GPU turns (one per render)
    cmd += ['-P', os.path.join(HERE, 'bdb_verify.py'), '--', wid, '--views', views if render else '']
    if quick:
        cmd.append('--quick')
    log('verify:', ' '.join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = r.stdout + r.stderr
    keep = [l for l in out.splitlines() if l.startswith('[bdb]') or 'Error' in l or 'Traceback' in l
            or l.startswith('  File') or 'rror:' in l]
    print('\n'.join(keep))
    if r.returncode != 0:
        raise RuntimeError('verify failed')


# ----------------------------------------------------------------------------
# 2b. reusable firearm part generators
# ----------------------------------------------------------------------------
PIC_PROFILE = [  # Picatinny-like cross-section (x, z) relative to rail base, mirrored
    (0.0081, 0.0), (0.0081, 0.0030), (0.0106, 0.0056), (0.0106, 0.0066), (0.0078, 0.0094),
]


def pic_rail(name, y0, y1, z0, mat, pitch=0.01, slot_w=0.0053, first=None, width_scale=1.0, base_w=None):
    """Picatinny-style rail along Y from y0..y1 with its base at z0. Returns the object."""
    half = [(x * width_scale, z) for x, z in PIC_PROFILE]
    if base_w:
        half[0] = (base_w / 2, half[0][1])
        half[1] = (base_w / 2, half[1][1])
    prof = [(x, z0 + z) for x, z in half] + [(-x, z0 + z) for x, z in reversed(half)]
    prof = fillet(prof, [0, 0.0004, 0.0003, 0.0003, 0.0006, 0.0006, 0.0003, 0.0003, 0.0004, 0], 2)
    rail = extrude(name, prof, y0, y1, axis='Y', mat=mat)
    cutters = []
    y = (first if first is not None else y0 + pitch * 0.75)
    while y + slot_w / 2 < y1 - 0.002:
        cutters.append(box(name + '_slot', (0.03, slot_w, 0.0042), (0, y, z0 + 0.0094 + 0.0005)))
        y += pitch
    boolean(rail, cutters, solver='MANIFOLD')
    return rail


def hex_screw(name, center, axis, r=0.0028, h=0.0016, mat=None, socket=True, segs=16):
    """Socket-head (hex) screw head sitting on a surface; axis = outward normal."""
    ax = Vector(axis).normalized()
    ob = lathe(name, [(0, 0), (0, r), (h * 0.8, r), (h, r * 0.85), (h, 0)], segs=segs, axis='Z', mat=mat)
    if socket:
        hx = extrude(name + '_hex', circle2d(r * 0.45, 6), h * 0.35, h * 1.5, axis='Z')
        boolean(ob, hx, solver='MANIFOLD')
    _orient(ob, center, ax)
    return ob


def _orient(ob, center, ax):
    q = Vector((0, 0, 1)).rotation_difference(ax)
    ob.data.transform(Matrix.Translation(Vector(center)) @ q.to_matrix().to_4x4())
    ob.data.update()
    return ob


def pin_head(name, center, axis, r=0.0022, h=0.0008, mat=None, segs=14):
    ob = lathe(name, [(-0.002, 0), (-0.002, r), (h * 0.5, r), (h, r * 0.8), (h, 0)], segs=segs, axis='Z', mat=mat)
    _orient(ob, center, Vector(axis).normalized())
    return ob


def qd_socket(name, center, axis, r=0.0075, h=0.0045, mat=None, segs=24):
    """Flush-cup style QD sling socket boss with centre hole."""
    ob = lathe(name, [(-0.003, 0), (-0.003, r), (h * 0.7, r), (h, r * 0.86), (h, 0)], segs=segs, axis='Z', mat=mat)
    hole = cyl(name + '_h', r * 0.48, h * 2.2, (0, 0, h), axis='Z', segs=segs)
    ring = lathe(name + '_r', [(h * 0.55, 0), (h * 0.55, r * 0.72), (h * 1.5, r * 0.72), (h * 1.5, 0)], segs=segs,
                 axis='Z')
    boolean(ob, [hole], solver='MANIFOLD')
    boolean(ob, [ring], solver='MANIFOLD')
    _orient(ob, center, Vector(axis).normalized())
    return ob


def slot_cutter(name, center, normal, along, length, width, depth=0.02, segs=4):
    """Rounded-slot prism cutter: lies on a surface with outward `normal`, long axis `along`."""
    n = Vector(normal).normalized()
    a = Vector(along).normalized()
    a = (a - n * a.dot(n)).normalized()
    b = n.cross(a)
    prof = rrect(length, width, width / 2 * 0.999, segs)
    ob = extrude(name, prof, -depth / 2, depth / 2, axis='Z')
    M = Matrix((a, b, n)).transposed().to_4x4()
    M.translation = Vector(center)
    ob.data.transform(M)
    return ob


def superellipse(a, b, n=2.5, segs=32, front_bulge=None):
    """Closed superellipse ring (u along a, v along b)."""
    pts = []
    for i in range(segs):
        t = 2 * pi * i / segs
        c, s = cos(t), sin(t)
        u = a * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
        v = b * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
        pts.append((u, v))
    return pts


def loft_along(name, centers, frames, rings2d, mat=None, cap=True):
    """Loft 2D rings (u,v) placed at centers with frames (U, V axes) -> closed solid."""
    sections = []
    for c, (U, Vv), ring in zip(centers, frames, rings2d):
        sections.append([Vector(c) + U * u + Vv * v for (u, v) in ring])
    return loft(name, sections, closed=True, cap=cap, mat=mat)


def knurl_cyl(name, r, length, center, axis='Y', segs=48, mat=None, depth=0.0004, rows=None):
    """Cylinder with axial ridges (coin-edge knurl)."""
    prof = []
    n = segs
    for i in range(n):
        t = 2 * pi * i / n
        rr = r - (depth if i % 2 else 0.0)
        prof.append((rr * cos(t), rr * sin(t)))
    a0 = -length / 2
    a1 = length / 2
    ob = extrude(name, prof, a0, a1, axis='Z', mat=mat)
    rot = {'Z': Matrix.Identity(4), 'Y': Matrix.Rotation(-pi / 2, 4, 'X'), 'X': Matrix.Rotation(pi / 2, 4, 'Y')}[axis]
    ob.data.transform(Matrix.Translation(Vector(center)) @ rot)
    return ob


# ----------------------------------------------------------------------------
# 7. preview rendering helpers
# ----------------------------------------------------------------------------
def bbox_objs(objs):
    bpy.context.view_layer.update()
    pts = []
    for o in objs:
        pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def make_world(kind='studio', rot_z=0.0, strength=1.0, bg_top=(0.16, 0.165, 0.17),
               bg_bot=(0.035, 0.036, 0.038), show_env=False):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('W_' + kind)
    sc.world = w
    nt = w.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    tc = nb.coords()
    mp = nb.mapping(tc.outputs['Generated'], rot=(0, 0, rot_z))
    env = nb.n('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(HDRI_STUDIO if kind == 'studio' else HDRI_STREET, check_existing=True)
    nt.links.new(mp, env.inputs['Vector'])
    bg = nb.n('ShaderNodeBackground')
    nt.links.new(env.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = strength
    out = nb.n('ShaderNodeOutputWorld')
    if show_env:
        nt.links.new(bg.outputs[0], out.inputs['Surface'])
        return w
    _, _, dz = nb.sep(tc.outputs['Generated'])
    grad = nb.smooth(-0.35, 0.45, dz)
    col = nb.mixc(grad, bg_bot, bg_top)
    bg2 = nb.n('ShaderNodeBackground')
    nb.set(bg2.inputs['Color'], col)
    lp = nb.n('ShaderNodeLightPath')
    mix = nb.n('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(bg2.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return w


def make_camera(name, loc, target, lens=None, fov_v=None):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(cam)
    cam.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cd.clip_start = 0.005
    cd.clip_end = 100
    if lens:
        cd.lens = lens
    if fov_v:
        cd.sensor_fit = 'VERTICAL'
        cd.angle_y = radians(fov_v)
    sc.camera = cam
    return cam


def frame_dist(mn, mx, view_dir, lens, aspect=16 / 9, margin=1.12):
    sensor = 36.0
    fov_h = 2 * math.atan(sensor / 2 / lens)
    fov_v = 2 * math.atan(math.tan(fov_h / 2) / aspect)
    d = view_dir.normalized()
    right = d.cross(Vector((0, 0, 1)))
    if right.length < 1e-6:
        right = Vector((1, 0, 0))
    right.normalize()
    upv = right.cross(d).normalized()
    corners = [Vector((x, y, z)) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
    c = (mn + mx) / 2
    w = max(abs((p - c).dot(right)) for p in corners)
    h = max(abs((p - c).dot(upv)) for p in corners)
    dd = max(w / math.tan(fov_h / 2), h / math.tan(fov_v / 2)) * margin
    depth = max(abs((p - c).dot(d)) for p in corners)
    return dd + depth * 0.5


def gpu_retry(fn, what=''):
    """Run a Cycles operation; the GPU is shared with other jobs, so on out-of-memory wait, retry,
    then fall back to the CPU (8 threads) - results are identical, only slower."""
    sc = bpy.context.scene
    for attempt in range(3):
        try:
            return fn()
        except RuntimeError as e:
            msg = str(e)
            if 'memory' not in msg.lower() and 'cuda' not in msg.lower() and 'denoiser' not in msg.lower():
                raise
            log('cycles %s failed on %s (%s) - retry %d' % (what, sc.cycles.device, msg.strip()[:60], attempt))
            if attempt == 0:
                time.sleep(20)
            else:
                sc.cycles.device = 'CPU'
                _DEVICE['kind'] = 'CPU'
                try:
                    sc.cycles.denoising_use_gpu = False
                except Exception:
                    pass
    return fn()


def render_still(path, res=(1600, 900), samples=128):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.cycles.samples = samples
    sc.render.filepath = path
    gpu_retry(lambda: bpy.ops.render.render(write_still=True), 'render')
    log('render ->', path)


def standard_views(objs, prefix, views=('side', '34'), res=(1600, 900), samples=128, rs=None):
    """Product-style views used by both the clay preview and the verify step."""
    rs = rs or {}
    mn, mx = bbox_objs(objs)
    ctr = (mn + mx) / 2
    out = []
    for v in views:
        if v == 'side':
            make_world('studio', rot_z=rs.get('studio_rot', 30), strength=rs.get('studio_strength', 1.0))
            lens = 135
            d = Vector(rs.get('dir_side', (1, 0, 0))).normalized()
            dist = frame_dist(mn, mx, -d, lens, margin=1.08)
            make_camera('CamSide', ctr + d * dist, ctr, lens=lens)
        elif v == '34':
            make_world('studio', rot_z=rs.get('studio_rot34', 140), strength=rs.get('studio_strength', 1.0))
            lens = 70
            d = Vector(rs.get('dir34', (-1.0, 0.85, 0.55))).normalized()
            dist = frame_dist(mn, mx, -d, lens, margin=1.0)
            make_camera('Cam34', ctr + d * dist, ctr + Vector(rs.get('target34_off', (0, 0, 0))), lens=lens)
        elif v == 'top':
            make_world('studio', rot_z=30, strength=1.0)
            lens = 100
            d = Vector((0.001, 0, 1)).normalized()
            dist = frame_dist(mn, mx, -d, lens, margin=1.08)
            make_camera('CamTop', ctr + d * dist, ctr, lens=lens)
        elif v == 'front':
            make_world('studio', rot_z=30, strength=1.0)
            lens = 100
            d = Vector((0.0, 1.0, 0.0001)).normalized()
            dist = frame_dist(mn, mx, -d, lens, margin=1.3)
            make_camera('CamFront', ctr + d * dist, ctr, lens=lens)
        else:
            continue
        p = prefix + '_' + v + '.png'
        render_still(p, res=res, samples=samples)
        out.append(p)
    return out


def clay_preview(objs, prefix, views=('side', '34'), res=(1200, 675), samples=48):
    """Fast look-dev render with the placeholder finish colours (no bake)."""
    setup_cycles(samples=samples, denoise=True)
    for m in bpy.data.materials:
        if m.name.startswith('F_') and m.name in FIN_REG:
            p = FIN_REG[m.name]
            nt = m.node_tree
            bsdf = nt.nodes.get('Principled BSDF')
            if bsdf is None:
                nt.nodes.clear()
                bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
                out = nt.nodes.new('ShaderNodeOutputMaterial')
                nt.links.new(bsdf.outputs[0], out.inputs[0])
            bsdf.inputs['Base Color'].default_value = (*p['base'], 1)
            bsdf.inputs['Roughness'].default_value = p['rough']
            bsdf.inputs['Metallic'].default_value = p['metal']
    return standard_views(objs, prefix, views, res=res, samples=samples)


# ----------------------------------------------------------------------------
# shared original artwork (used for markings on every BdB weapon)
# ----------------------------------------------------------------------------
def bull_logo_items(ox, oy, k):
    """Original stylised bull head (polygon set) in a 100x100 box scaled by k at offset."""
    def P(pts):
        return [[ox + x * k, oy + y * k] for (x, y) in pts]
    W = [255, 255, 255, 255]
    T = [0, 0, 0, 0]
    horn_l = [(34, 40), (22, 37), (12, 30), (6, 19), (7, 8), (12, 17), (19, 25), (29, 30), (38, 33)]
    horn_r = [(100 - x, y) for (x, y) in horn_l]
    head = [(30, 32), (70, 32), (75, 44), (68, 66), (60, 86), (40, 86), (32, 66), (25, 44)]
    ear_l = [(27, 42), (13, 46), (26, 53)]
    ear_r = [(100 - x, y) for (x, y) in ear_l]
    eye_l = [(36, 52), (46, 55), (45, 59), (37, 56)]
    eye_r = [(100 - x, y) for (x, y) in eye_l]
    return [{'t': 'poly', 'pts': P(horn_l), 'fill': W}, {'t': 'poly', 'pts': P(horn_r), 'fill': W},
            {'t': 'poly', 'pts': P(ear_l), 'fill': W}, {'t': 'poly', 'pts': P(ear_r), 'fill': W},
            {'t': 'poly', 'pts': P(head), 'fill': W},
            {'t': 'poly', 'pts': P(eye_l), 'fill': T}, {'t': 'poly', 'pts': P(eye_r), 'fill': T},
            {'t': 'ellipse', 'box': [ox + 42 * k, oy + 76 * k, ox + 47 * k, oy + 81 * k], 'fill': T},
            {'t': 'ellipse', 'box': [ox + 53 * k, oy + 76 * k, ox + 58 * k, oy + 81 * k], 'fill': T}]


def sticker_items(text='BARRIO', disc=(196, 32, 30, 255)):
    """Round vinyl sticker: coloured disc, cream ring, black bull, short text."""
    R = list(disc)
    Wt = [240, 236, 226, 255]
    K = [22, 22, 22, 255]
    items = [{'t': 'ellipse', 'box': [8, 8, 504, 504], 'fill': Wt},
             {'t': 'ellipse', 'box': [26, 26, 486, 486], 'fill': R},
             {'t': 'ellipse', 'box': [60, 60, 452, 452], 'outline': Wt, 'width': 6}]
    for it in bull_logo_items(106, 70, 3.0):
        it = dict(it)
        if it.get('fill') == [255, 255, 255, 255]:
            it['fill'] = K
        elif it.get('fill') == [0, 0, 0, 0]:
            it['fill'] = R
        items.append(it)
    items.append({'t': 'text', 'text': text, 'font': 'sans_bold', 'size': 74, 'xy': [256, 420], 'fill': Wt,
                  'spacing': 4})
    return items


def reticle_mesh(name, c, r_in=0.00205, r_out=0.00245, dot=0.00032, ticks=True, ring=True):
    """Flat emissive reticle (ring + dot [+ ticks]) in the XZ plane at c, faces toward -Y (the eye)."""
    bm = bmesh.new()
    cx, cy, cz = c
    n = 48
    if ring:
        outer = [bm.verts.new((cx + r_out * cos(2 * pi * i / n), cy, cz + r_out * sin(2 * pi * i / n)))
                 for i in range(n)]
        inner = [bm.verts.new((cx + r_in * cos(2 * pi * i / n), cy, cz + r_in * sin(2 * pi * i / n)))
                 for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((outer[i], outer[j], inner[j], inner[i]))
    m = 16
    ctr = bm.verts.new((cx, cy, cz))
    dv = [bm.verts.new((cx + dot * cos(2 * pi * i / m), cy, cz + dot * sin(2 * pi * i / m))) for i in range(m)]
    for i in range(m):
        bm.faces.new((ctr, dv[i], dv[(i + 1) % m]))
    if ticks:
        for k in range(4):
            a = pi / 2 * k
            d = Vector((cos(a), 0, sin(a)))
            t = Vector((-sin(a), 0, cos(a)))
            p0 = Vector(c) + d * (r_in - 0.0007)
            p1 = Vector(c) + d * (r_in + 0.00005)
            w = 0.00014
            vs = [bm.verts.new(p0 - t * w), bm.verts.new(p1 - t * w), bm.verts.new(p1 + t * w),
                  bm.verts.new(p0 + t * w)]
            bm.faces.new(vs)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    return obj_from_bm(name, bm)


def spark_logo_items(ox, oy, k, fill=(255, 255, 255, 255)):
    """Original 'chispa' spark mark: 8-point star burst with a lightning notch, 100x100 box."""
    pts = []
    for i in range(16):
        a = pi / 2 - i * pi / 8
        r = 48 if i % 2 == 0 else (17 if i % 4 == 1 else 22)
        pts.append([ox + (50 + r * cos(a)) * k, oy + (50 - r * sin(a)) * k])
    bolt = [(55, 22), (38, 54), (50, 54), (44, 80), (64, 44), (52, 44), (60, 22)]
    return [{'t': 'poly', 'pts': pts, 'fill': list(fill)},
            {'t': 'poly', 'pts': [[ox + x * k, oy + y * k] for (x, y) in bolt], 'fill': [0, 0, 0, 0]}]
