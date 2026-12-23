"""Street orange trees (Citrus x aurantium, the bitter orange of Andalusian streets) in a granite tree pit.

v2 (vegetation pass): real skeleton grown by space colonisation inside a pruned, rounded crown (trunk +
3-4 scaffold limbs + secondary branches as baked bark tubes); leaves are small alpha cards attached to the
twig nodes of the skeleton, textured with a twig-cluster atlas built from scanned CC0 leaves (ambientCG
LeafSet022, see lib/foliage.py). Cards carry crown-bent normals, wind weights (_wind) and crown AO (_veg).
Oranges are real geometry, the trunk is lime-washed (encalado) on 01/03.

The legacy v1 helpers (procedural citrus atlas, ellipsoid crown cards) stay below because
props/dressing.py (planter_concrete_01) still uses them.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils import noise as mnoise

from lib import bake, core, export, geo, kit, mats
from lib import foliage as F

ATLAS_VERSION = 7
ATLAS_DIR = os.path.join(core.WORK, "citrus_atlas")
CELL = 0.6          # metres covered by one atlas cell when rendered
ATLAS_RES = 1024


# =========================================================================== leaf atlas
def _new_attr(me, name, values):
    a = me.attributes.new(name, "FLOAT", "POINT")
    a.data.foreach_set("value", values)


def _leaf(bm, uvl, data, base, d, up, length, width, fold=0.22, curl=0.10, leaf_id=0.0, kind=0.0):
    """One citrus leaf (elliptic, acuminate tip, V-folded along the midrib)."""
    d = d.normalized()
    n = (up - d * up.dot(d)).normalized()
    side = d.cross(n).normalized()
    rows, cols = 9, (-1.0, -0.5, 0.0, 0.5, 1.0)
    pet = 0.010
    grid = []
    for i in range(rows + 1):
        t = i / rows
        w = 0.5 * width * (math.sin(math.pi * min(1.0, t)) ** 0.75) * (1.12 - 0.42 * t)
        row = []
        for c in (cols if i < rows else (0.0,)):
            x = c * w
            z = fold * abs(c) * w * 1.6 - curl * length * (t - 0.4) ** 2
            v = bm.verts.new(base + d * (pet + t * length) + side * x + n * z)
            data.append((leaf_id, kind))
            row.append((v, c, t))
        grid.append(row)
    for i in range(rows):
        a, b = grid[i], grid[i + 1]
        for j in range(len(cols) - 1):
            if len(b) == 1:
                quad = [a[j], a[j + 1], b[0]]
            else:
                quad = [a[j], a[j + 1], b[j + 1], b[j]]
            f = bm.faces.new([q[0] for q in quad])
            for lp, q in zip(f.loops, quad):
                lp[uvl].uv = (q[1], q[2])
    # petiole stub
    return base + d * pet


def _twig(pts, r0, r1, mat):
    return geo.tube("twig", pts, r0, 6, mat=mat, radii=[r0 + (r1 - r0) * i / (len(pts) - 1) for i in range(len(pts))])


def _cluster(rng, origin, kind, m_leaf, m_twig, m_fruit):
    """Twig cluster in the XY plane growing toward +Y from `origin` (bottom-centre of a CELL square)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    data = []
    objs = []
    S = CELL
    zc = 0.0

    def inside(p, m=0.035):
        return abs(p.x - origin.x) < S * 0.5 - m and origin.y + 0.01 < p.y < origin.y + S - m

    # main stem
    bend = rng.uniform(-0.08, 0.08)
    stem = [origin + Vector((bend * math.sin(t * 2.6) * S * 0.5, t * S * 0.86, -0.02 + 0.01 * t)) for t in
            [i / 8 for i in range(9)]]
    objs.append(_twig(stem, 0.0055, 0.0025, m_twig))
    branches = [stem]
    nside = {"A": 7, "B": 6, "C": 8, "D": 6}[kind]
    for k in range(nside):
        t0 = 0.18 + 0.62 * (k + rng.uniform(0.0, 0.6)) / nside
        i0 = int(t0 * 8)
        p0 = stem[i0]
        sgn = 1 if k % 2 == 0 else -1
        ang = math.radians(rng.uniform(42, 78))
        L = S * rng.uniform(0.32, 0.46) * (1.1 if kind == "C" else 1.0)
        dirv = Vector((sgn * math.sin(ang), math.cos(ang), 0.0))
        pts = [p0 + dirv * L * (j / 5) + Vector((0, 0, 0.012 * j / 5)) for j in range(6)]
        pts = [p for p in pts if inside(p, 0.05)] or [p0]
        if len(pts) > 1:
            objs.append(_twig(pts, 0.0035, 0.0018, m_twig))
            branches.append(pts)
    # leaves along every branch
    lid = 0
    for bi, br in enumerate(branches):
        n_leaves = 13 if bi == 0 else 9
        for j in range(n_leaves):
            t = 0.12 + 0.88 * (j + rng.uniform(0, 0.5)) / n_leaves
            fi = t * (len(br) - 1)
            i0 = min(int(fi), len(br) - 2)
            p = br[i0].lerp(br[i0 + 1], fi - i0)
            tang = (br[i0 + 1] - br[i0]).normalized()
            sgn = 1 if (j + bi) % 2 == 0 else -1
            a = math.radians(rng.uniform(30, 70)) * sgn
            d = Matrix.Rotation(a, 3, "Z") @ tang
            d.z += rng.uniform(-0.15, 0.25)
            length = rng.uniform(0.078, 0.104) * (0.8 if t > 0.9 else 1.0)
            width = length * rng.uniform(0.44, 0.52)
            young = 1.0 if (t > 0.85 and kind in "AD" and rng.random() < 0.6) else 0.0
            old = 1.0 if (young == 0 and rng.random() < (0.05 if kind == "C" else 0.025)) else 0.0
            tip = p + d.normalized() * (length + 0.01)
            if not inside(tip, 0.02):
                length *= 0.6
                tip = p + d.normalized() * (length + 0.01)
                if not inside(tip, 0.01):
                    continue
            up = Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 1.0))
            base = p + Vector((0, 0, rng.uniform(-0.012, 0.03)))
            _leaf(bm, uvl, data, base, d, up, length, width, fold=rng.uniform(0.12, 0.3), curl=rng.uniform(0.05, 0.16),
                  leaf_id=rng.random(), kind=2.0 if old else young)
            lid += 1
        # terminal rosette
        if bi == 0:
            for a in (-35, 0, 35):
                d = Matrix.Rotation(math.radians(a + rng.uniform(-10, 10)), 3, "Z") @ (br[-1] - br[-2]).normalized()
                length = rng.uniform(0.055, 0.075)
                tip = br[-1] + d * (length + 0.01)
                if inside(tip, 0.01):
                    _leaf(bm, uvl, data, br[-1] + Vector((0, 0, 0.01)), d, Vector((0, 0, 1)), length, length * 0.48,
                          leaf_id=rng.random(), kind=1.0 if kind in "AD" else 0.0)
    me = bpy.data.meshes.new("leaves")
    bm.to_mesh(me)
    bm.free()
    _new_attr(me, "leafid", [a for a, _ in data])
    _new_attr(me, "leafkind", [b for _, b in data])
    ob = bpy.data.objects.new("leaves", me)
    core.link(ob)
    me.materials.append(m_leaf)
    me.shade_smooth()
    objs.append(ob)
    # fruit
    nf = {"A": 0, "B": 2, "C": 0, "D": 1}[kind]
    for k in range(nf):
        p = origin + Vector(((-0.07 if k == 0 else 0.09) + rng.uniform(-0.02, 0.02), S * (0.40 + 0.18 * k), 0.06))
        o = geo.sphere("fruit", rng.uniform(0.036, 0.042), 20, 14, mat=m_fruit, squash=0.95)
        o.location = p
        objs.append(o)
        # little stalk
        objs.append(_twig([p + Vector((0, 0.03, 0.02)), p + Vector((0.0, 0.07, 0.0))], 0.003, 0.002, m_twig))
    return objs


def _atlas_mat(name, kind):
    """Emission material with three switchable outputs (albedo / normal / ao) via node labels."""
    nb = mats.NB(name)
    m = nb.mat
    N, L = nb.N, nb.L
    N.remove(nb.bsdf)
    em = N.new("ShaderNodeEmission")
    em.name = "EMIT"
    L.new(em.outputs[0], nb.out.inputs["Surface"])
    geo_n = nb.geo
    uv = N.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    def att(nm):
        a = N.new("ShaderNodeAttribute")
        a.attribute_name = nm
        return a.outputs["Fac"]

    height = None
    if kind == "leaf":
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(uv.outputs[0], sep.inputs[0])
        u, v = sep.outputs[0], sep.outputs[1]
        au = nb.math("ABSOLUTE", u)
        lid = att("leafid")
        lk = att("leafkind")
        dark = nb.mixc(lid, (0.024, 0.062, 0.016), (0.050, 0.105, 0.026))
        young = nb.mr(lk, 0.5, 0.9)
        old = nb.mr(lk, 1.5, 1.9)
        col = nb.mixc(nb.mul(young, nb.inv(old)), dark, (0.13, 0.23, 0.045))
        col = nb.mixc(old, col, (0.36, 0.30, 0.07))
        # brown spots on old leaves
        vn, _, _ = nb.voronoi(scale=60.0)
        col = nb.mixc(nb.mul(old, nb.mr(vn, 0.12, 0.05)), col, (0.16, 0.08, 0.03))
        mid = nb.mr(au, 0.06, 0.025)
        col = nb.mixc(nb.mul(mid, 0.8), col, (0.16, 0.22, 0.08))
        vein = nb.mr(nb.math("ABSOLUTE", nb.sub(nb.math("FRACT", nb.sub(nb.mul(v, 13.0), nb.mul(au, 2.4))), 0.5)),
                     0.08, 0.02)
        vein = nb.mul(vein, nb.mr(au, 0.05, 0.12))
        col = nb.mixc(nb.mul(vein, 0.22), col, (0.15, 0.21, 0.08))
        col = nb.mixc(nb.mul(nb.mr(au, 0.82, 1.0), 0.25), col, (0.10, 0.12, 0.03))
        height = nb.add(nb.mul(mid, -0.6), nb.mul(vein, -0.25))
    elif kind == "twig":
        col = nb.mixc(nb.noise(scale=80.0)[0], (0.065, 0.085, 0.032), (0.11, 0.10, 0.045))
    else:   # fruit
        vn, _, _ = nb.voronoi(scale=260.0)
        nz, _ = nb.noise(scale=6.0, detail=4)
        col = nb.mixc(nz, (0.78, 0.26, 0.010), (0.86, 0.38, 0.02))
        col = nb.mixc(nb.mr(nb.sep(nb.P())[2], -0.03, -0.045), col, (0.40, 0.40, 0.05))
        height = nb.mul(nb.mr(vn, 0.0, 0.25), 0.3)
    alb = N.new("ShaderNodeMix")
    alb.data_type = "RGBA"
    alb.name = "ALB"
    alb.inputs[0].default_value = 0.0
    nb._set(alb.inputs[6], col)
    # normal: bump -> make camera facing -> encode
    nrm_src = geo_n.outputs["Normal"]
    if height is not None:
        bump = N.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.002
        nb._set(bump.inputs["Height"], height)
        nrm_src = bump.outputs[0]
    nx, ny, nzz = nb.sep(nrm_src)
    sgn = nb.math("SIGN", nzz)
    sgn = nb.add(sgn, nb.mul(nb.math("COMPARE", nzz, 0.0, 0.0001), 1.0))
    enc = nb.comb(nb.add(nb.mul(nb.mul(nx, sgn), 0.5), 0.5), nb.add(nb.mul(nb.mul(ny, sgn), 0.5), 0.5),
                  nb.add(nb.mul(nb.mul(nzz, sgn), 0.5), 0.5))
    nrm = N.new("ShaderNodeMix")
    nrm.data_type = "RGBA"
    nrm.name = "NRM"
    nrm.inputs[0].default_value = 0.0
    nb._set(nrm.inputs[6], enc)
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.05
    _, _, zz = nb.sep(nb.P())
    depth = nb.mr(nb.sep(geo_n.outputs["Position"])[2], -0.04, 0.06, 0.72, 1.0)
    aov = nb.mul(ao.outputs["AO"], depth)
    aon = N.new("ShaderNodeMix")
    aon.data_type = "RGBA"
    aon.name = "AOC"
    aon.inputs[0].default_value = 0.0
    nb._set(aon.inputs[6], nb.comb(aov, aov, aov))
    return m


def _set_pass(materials, which):
    for m in materials:
        nt = m.node_tree
        src = nt.nodes[which]
        em = nt.nodes["EMIT"]
        for l in list(em.inputs["Color"].links):
            nt.links.remove(l)
        nt.links.new(src.outputs[2], em.inputs["Color"])


def _np_img(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def _save_np(path, arr, alpha=True):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=alpha)
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], axis=2)
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def _dilate(rgb, filled, iters=48):
    rgb = rgb.copy()
    filled = filled.copy()
    for _ in range(iters):
        if filled.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(filled.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            f = np.roll(np.roll(filled, dy, 0), dx, 1)
            acc += np.roll(np.roll(rgb, dy, 0), dx, 1) * f[..., None]
            cnt += f
        new = (~filled) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][:, None]
        filled = filled | new
    if not filled.all():
        rgb[~filled] = rgb[filled].mean(axis=0)
    return rgb


def _sdf_alpha(alpha, width=5):
    """Narrow signed-distance ramp around the 0.5 contour (chessboard metric, sub-pixel from coverage)."""
    inside = alpha >= 0.5
    d_in = np.zeros(alpha.shape, np.float32)
    d_out = np.zeros(alpha.shape, np.float32)
    cur_in, cur_out = inside.copy(), (~inside).copy()
    for k in range(1, width + 1):
        er = cur_in.copy()
        di = cur_out.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            er &= np.roll(np.roll(cur_in, dy, 0), dx, 1)
            di &= np.roll(np.roll(cur_out, dy, 0), dx, 1)
        d_in[cur_in & ~er] = k
        d_out[cur_out & ~di] = k
        cur_in, cur_out = er, di
    d_in[cur_in] = width + 1
    d_out[cur_out] = width + 1
    sd = np.where(inside, d_in - 0.5, -(d_out - 0.5))
    edge = (alpha > 0.02) & (alpha < 0.98)
    sd = np.where(edge, alpha - 0.5, sd)
    return np.clip(0.5 + sd / (2.0 * width), 0.0, 1.0)


def citrus_atlas(force=False):
    """Render (or reuse) the leaf-cluster atlas. Returns dict of loaded bpy images."""
    os.makedirs(ATLAS_DIR, exist_ok=True)
    stamp = os.path.join(ATLAS_DIR, f"v{ATLAS_VERSION}.ok")
    files = {k: os.path.join(ATLAS_DIR, f"citrus_leaves_{k}.png") for k in ("basecolor", "normal", "orm")}
    if force or not os.path.exists(stamp) or not all(os.path.exists(f) for f in files.values()):
        _render_atlas(files)
        open(stamp, "w").write("ok")
    out = {}
    for k, f in files.items():
        img = bpy.data.images.load(f, check_existing=True)
        if k != "basecolor":
            img.colorspace_settings.name = "Non-Color"
        out[k] = img
    return out


def _render_atlas(files):
    rng = random.Random(4242)
    sc = bpy.context.scene
    prev = [o for o in sc.objects]
    m_leaf, m_twig, m_fruit = _atlas_mat("atl_leaf", "leaf"), _atlas_mat("atl_twig", "twig"), _atlas_mat("atl_fruit", "fruit")
    objs = []
    for k, kind in enumerate("ABCD"):
        x0 = -CELL + (k % 2) * CELL
        y0 = -CELL + (k // 2) * CELL
        objs += _cluster(rng, Vector((x0 + CELL * 0.5, y0 + 0.012, 0.0)), kind, m_leaf, m_twig, m_fruit)
    cam = bpy.data.objects.new("atl_cam", bpy.data.cameras.new("atl_cam"))
    core.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2 * CELL
    cam.location = (0, 0, 3.0)
    cam.data.clip_end = 10
    sc.camera = cam
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x = r.resolution_y = ATLAS_RES
    r.resolution_percentage = 100
    r.film_transparent = True
    r.filter_size = 1.0
    sc.cycles.samples = 48
    sc.cycles.use_denoising = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "8"
    raw = {}
    for which, vt in (("ALB", "Standard"), ("NRM", "Raw"), ("AOC", "Raw")):
        _set_pass([m_leaf, m_twig, m_fruit], which)
        sc.view_settings.view_transform = vt
        sc.view_settings.look = "None"
        path = os.path.join(ATLAS_DIR, f"_pass_{which}.png")
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        raw[which] = _np_img(path)
    alb, nrm, aoc = raw["ALB"], raw["NRM"], raw["AOC"]
    alpha = alb[..., 3]
    filled = alpha > 0.5
    base = _dilate(alb[..., :3], filled)
    n3 = _dilate(nrm[..., :3], filled)
    ao = _dilate(aoc[..., :3], filled)[..., 0]
    a2 = _sdf_alpha(alpha)
    _save_np(files["basecolor"], np.concatenate([base, a2[..., None]], axis=2))
    _save_np(files["normal"], n3, alpha=False)
    rough = np.full(ao.shape, 0.5, np.float32)
    orm = np.stack([0.45 + 0.55 * ao, rough, np.zeros_like(ao)], axis=2)
    _save_np(files["orm"], orm, alpha=False)
    # clean up
    for o in objs + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    sc.view_settings.view_transform = "AgX"
    r.film_transparent = False


# =========================================================================== tree geometry
def _bark_mat(whitewash):
    layers = []
    if whitewash:
        def ww(nb, st):
            _, _, z = nb.sep(nb.P())
            nz, _ = nb.noise(scale=7.0, detail=6)
            h = nb.add(z, nb.mul(nb.sub(nz, 0.5), 0.16))
            m = nb.mr(h, whitewash + 0.02, whitewash - 0.02)
            worn, _ = nb.noise(scale=18.0, detail=8, rough=0.7)
            m = nb.mul(m, nb.mr(worn, 0.30, 0.40))
            mats._apply(nb, st, m, (0.70, 0.69, 0.64), 0.93, 0.0, 0.25)
        layers.append(mats.custom(ww))
    layers += [mats.dirt(amount=0.6, dist=0.08, color=(0.08, 0.07, 0.05)),
               mats.grime(height=0.35, amount=0.85, color=(0.22, 0.18, 0.13), scale=5),
               mats.streaks(color=(0.25, 0.22, 0.17), amount=0.3, top=1.0, top_fade=0.6),
               mats.dust(amount=0.3)]
    return mats.smart("bark", (0.36, 0.34, 0.29), 0.85, 0.0, tex="bark_brown_02", tex_mode="color", tex_scale=2.2,
                      bump_tex=0.7, var=0.12, layers=layers)


def _fruit_mat():
    def peel(nb, st):
        v, _, _ = nb.voronoi(scale=140.0)
        st.h = nb.add(st.h, nb.mul(nb.mr(v, 0.0, 0.3), 0.35))
    return mats.smart("orange", (0.80, 0.30, 0.012), 0.38, 0.0, var=0.25, var_scale=6.0, bump_dist=0.0015, spec=0.5,
                      layers=[mats.custom(peel), mats.dirt(amount=0.4, dist=0.02), mats.dust(amount=0.2)])


def _soil_mat():
    def soil(nb, st):
        v, c, _ = nb.voronoi(scale=34.0)
        peb = nb.mr(v, 0.16, 0.10)
        mats._apply(nb, st, peb, (0.33, 0.31, 0.28), 0.8, 0.0, 0.6)
        v2, c2, _ = nb.voronoi(scale=11.0)
        r, g, b = nb.sep(c2)
        leaf = nb.mul(nb.mr(v2, 0.11, 0.08), nb.mr(r, 0.62, 0.66))
        mats._apply(nb, st, leaf, (0.34, 0.24, 0.08), 0.75, 0.0, 0.3)
        leaf2 = nb.mul(nb.mr(v2, 0.10, 0.07), nb.mr(g, 0.80, 0.84))
        mats._apply(nb, st, leaf2, (0.05, 0.09, 0.025), 0.6, 0.0, 0.3)
    return mats.smart("soil", (0.085, 0.062, 0.042), 0.95, 0.0, var=0.3, var_scale=9.0, micro=0.002,
                      micro_scale=80.0, layers=[mats.custom(soil), mats.dust(amount=0.35, color=(0.36, 0.31, 0.25))])


def _granite_mat():
    return mats.smart("granite", (0.52, 0.50, 0.47), 0.7, 0.0, tex="granite_tile_03", tex_mode="color", tex_scale=1.0,
                      bump_tex=0.3, layers=[mats.dirt(amount=0.7, dist=0.05, color=(0.12, 0.10, 0.08)),
                                            mats.grime(height=0.03, amount=0.6, color=(0.2, 0.17, 0.13), scale=8),
                                            mats.dust(amount=0.4)])


def _crown_cards(rng, cfg, name, m_leaf, n_out, n_in, size_mul=1.0):
    """Alpha cards on/inside a lumpy ellipsoid crown with outward-blended custom normals."""
    c = Vector(cfg["crown_c"])
    rx, ry, rz = cfg["crown_r"]
    z_floor = cfg["crown_floor"]
    seed = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    normals = []
    golden = math.pi * (3 - math.sqrt(5))
    cells = cfg.get("cells") or ([0, 0, 1, 2, 2, 3] if cfg.get("fruity") else [0, 0, 2, 2, 1, 3])
    for i in range(n_out + n_in):
        inner = i >= n_out
        k = i - n_out if inner else i
        N = n_in if inner else n_out
        zz = 1 - 2 * (k + 0.5) / N
        rr = math.sqrt(max(0.0, 1 - zz * zz))
        th = golden * k + rng.uniform(-0.25, 0.25)
        d = Vector((rr * math.cos(th), rr * math.sin(th), zz))
        d = (d + Vector((rng.gauss(0, 0.1), rng.gauss(0, 0.1), rng.gauss(0, 0.1)))).normalized()
        lump = 1.0 + cfg["lumps"] * mnoise.noise(d * 1.7 + seed)
        ps = c + Vector((d.x * rx, d.y * ry, d.z * rz)) * lump
        depth = rng.uniform(0.36, 0.75) if inner else rng.uniform(0.84, 1.05)
        p = c + (ps - c) * depth
        if p.z < z_floor:
            p.z = z_floor + rng.uniform(0.0, 0.10)
        out = Vector((d.x / rx, d.y / ry, d.z / rz)).normalized()
        if p.z < z_floor + 0.12 and not inner:
            out = (out + Vector((0, 0, -0.8))).normalized()
        rnd = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        t = out.cross(rnd)
        if t.length < 1e-3:
            t = out.orthogonal()
        t.normalize()
        a = math.radians(rng.uniform(30, 62))
        Y = (t * math.cos(a) + out * math.sin(a)).normalized()
        Z = (out - Y * out.dot(Y)).normalized()
        X = Y.cross(Z)
        S = rng.uniform(*cfg["card"]) * size_mul
        base = p - Y * S * 0.38
        cell = rng.choice(cells)
        u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
        bend = math.radians(rng.uniform(8, 28))
        rows = []
        for j, yy in enumerate((0.0, 0.5, 1.0)):
            yoff = Y * (S * yy)
            if j == 2:
                yoff = Y * (S * 0.5) + (Y * math.cos(bend) - Z * math.sin(bend)) * (S * 0.5)
            row = []
            for xx in (-0.5, 0.5):
                co = base + X * (S * xx) + yoff
                v = bm.verts.new(co)
                row.append((v, (u0 + (xx + 0.5) * 0.5, v0 + yy * 0.5)))
            rows.append(row)
        for j in range(2):
            quad = [rows[j][0], rows[j][1], rows[j + 1][1], rows[j + 1][0]]
            f = bm.faces.new([q[0] for q in quad])
            if f.normal.dot(Z) < 0:
                f.normal_flip()
            uvmap = {q[0]: q[1] for q in quad}
            for lp in f.loops:
                lp[uvl].uv = uvmap[lp.vert]
                co = lp.vert.co
                vo = Vector(((co.x - c.x) / rx, (co.y - c.y) / ry, (co.z - c.z) / rz))
                if vo.length < 1e-4:
                    vo = Z.copy()
                normals.append((Z * 0.35 + vo.normalized() * 0.65).normalized())
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.normals_split_custom_set(normals)
    ob = bpy.data.objects.new(name, me)
    core.link(ob)
    me.materials.append(m_leaf)
    ob["keep_uv"] = True
    return ob


def _pit(rng, m_granite, m_soil, m_fruit, fallen=2):
    objs = []
    W, w, h = 1.20, 0.10, 0.045
    for (cx, cy, sx, sy) in ((0, (W - w) / 2, W, w), (0, -(W - w) / 2, W, w),
                             ((W - w) / 2, 0, w, W - 2 * w), (-(W - w) / 2, 0, w, W - 2 * w)):
        o = geo.box("curb", (sx, sy, h), (cx, cy, 0), m_granite, bevel=0.008, seg=2, origin="bottom")
        objs.append(o)
    s = W - 2 * w + 0.01
    soil = geo.plane("soil", s, s, (0, 0, 0.012), m_soil, nx=8, ny=8)
    for v in soil.data.vertices:
        r = math.hypot(v.co.x, v.co.y)
        v.co.z += 0.022 * max(0.0, 1 - r / 0.45) + 0.004 * mnoise.noise(v.co * 6.0)
    objs.append(soil)
    for k in range(fallen):
        a = rng.uniform(0, math.tau)
        rr = rng.uniform(0.22, 0.4)
        o = geo.sphere("orange", 0.04, 8, 6, mat=m_fruit, squash=0.9)
        o.location = (rr * math.cos(a), rr * math.sin(a), 0.022)
        o["uv_share"] = "orange"
        objs.append(o)
    return objs




# =========================================================================== v2: citrus atlas from scanned leaves
def citrus_spec():
    sheet = F.Sheet("LeafSet022", "bottom")

    def m():
        # old leaves: yellowed and paler (hue toward yellow), ~1 in 10 - breaks the even tone of the crown
        return dict(leaf=F.leaf_mat("atl_citrus_leaf", sheet, grade=(0.02, 1.12, 0.42), old_grade=(-0.035, 0.9, 0.64)),
                    twig=F.flat_mat("atl_citrus_twig", (0.075, 0.09, 0.035), rough=0.75),
                    fruit=F.flat_mat("atl_orange", (0.78, 0.30, 0.012), rough=0.4, noise=0.25, scale=9.0))
    good = [(1, 1.0), (2, 1.0), (4, 1.0), (5, 1.0)]
    return dict(version=6, cell=0.6, seed=4242, mats=m,
                common=dict(sheet=sheet, leaves=good, old_leaves=[(0, 1.0), (3, 1.0)], old=0.1,
                            leaf_len=(0.085, 0.112), r_stem=0.0055),
                cells=[dict(kind="sprig", side=7, per_main=13, per_side=9),
                       dict(kind="sprig", side=6, per_main=11, per_side=8, fruit=2),
                       dict(kind="sprig", side=8, per_main=13, per_side=10, leaf_len=(0.09, 0.12)),
                       dict(kind="sprig", side=6, per_main=12, per_side=9, fruit=1)])


def citrus_atlas_v2():
    return F.atlas("citrus", citrus_spec())


def leaf_material(name, atlas, species):
    m = bake.export_material(name, atlas, alpha_mode="MASK", double_sided=True)
    m["foliage"] = species          # -> glTF material extras -> src/world/foliage.js
    return m


# =========================================================================== v2: tree
def _ellipsoid(cfg):
    c = Vector(cfg["crown_c"])
    r = Vector(cfg["crown_r"])
    return c, r


def _skeleton(rng, cfg):
    sk = F.Skeleton()
    H = cfg["trunk_h"]
    lean = Vector((rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), 0))
    tp = [lean * (t ** 1.6) + Vector((0.016 * math.sin(t * 7.0 + 1.0), 0.012 * math.cos(t * 5.0), t * H))
          for t in [i / 9 for i in range(10)]]
    trunk = sk.chain(tp, grow=False)
    n = cfg["scaffolds"]
    az0 = rng.uniform(0, math.tau)
    c, cr = _ellipsoid(cfg)
    for k in range(n):
        az = az0 + math.tau * k / n + rng.uniform(-0.3, 0.3)
        el = math.radians(rng.uniform(36, 54))
        L = rng.uniform(*cfg["scaffold_len"])
        start = trunk[-1 - (k % 2)]
        p0 = sk.pos[start]
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        pts = []
        for j in range(1, 7):
            t = j / 6
            dd = d.copy()
            dd.z += 0.35 * t
            pts.append(p0 + dd.normalized() * L * t + Vector((rng.gauss(0, 0.01), rng.gauss(0, 0.01), 0)))
        sk.chain(pts, parent=start, grow=True)
    from mathutils import noise as _mn
    seed = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    att = []
    while len(att) < cfg["attractors"]:
        x, y, z = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)
        r2 = x * x + y * y + z * z
        if r2 > 1.0 or rng.random() > 0.25 + 0.75 * math.sqrt(r2):
            continue
        lump = 1.0 + cfg["lumps"] * _mn.noise(Vector((x, y, z)) * 1.6 + seed)
        p = c + Vector((x * cr.x, y * cr.y, z * cr.z)) * lump
        if p.z < cfg["crown_floor"]:
            continue
        att.append(p)
    sk.colonize(att, di=0.7, dk=0.16, D=0.1, iters=120, rng=rng, tropism=(0, 0, 0.1))
    sk.finalize(r_tip=0.0048, exp=2.35, smooth=2)
    s = cfg["trunk_r"] / max(1e-4, sk.r[0])
    sk.r *= s
    sk.r[trunk[0]] *= 1.45
    sk.r[trunk[1]] *= 1.15
    # limb id per node (for wind phase): first ancestor thicker than 3 cm
    nn = len(sk.pos)
    limb = list(range(nn))
    for i in range(nn):
        j = i
        while sk.parent[j] >= 0 and sk.r[j] < 0.03:
            j = sk.parent[j]
        limb[i] = j
    sk.limb = limb
    sk.maxdepth = float(max(sk.depth.max(), 1e-3))
    return sk


def _veg_fields(cfg, sk, tree_kd):
    """Returns fn(coords Nx3) -> (wind, veg) for bark / fruit vertices (nearest skeleton node)."""
    c, cr = _ellipsoid(cfg)
    top = c.z + cr.z

    def fn(co):
        n = len(co)
        wind = np.zeros((n, 3), np.float32)
        veg = np.zeros((n, 2), np.float32)
        for k in range(n):
            p = Vector(co[k])
            _, i, _ = tree_kd.find(p)
            wind[k, 0] = max(0.0, (p.z - 0.2) / (top - 0.2)) ** 2
            wind[k, 1] = (sk.depth[i] / sk.maxdepth) ** 1.6 * (0.0 if sk.r[i] > 0.05 else 1.0)
            veg[k, 0] = (hash((sk.limb[i], 7)) % 997) / 997.0
            e = ((p - c) / 1.0)
            e = Vector((e.x / cr.x, e.y / cr.y, e.z / cr.z)).length
            veg[k, 1] = 0.35 + 0.65 * float(F.smoothstep(0.1, 1.0, e)) if p.z > cfg["crown_floor"] - 0.3 else 1.0
        return wind, veg
    return fn


def _cards(rng, cfg, sk, name, mat, n_cards, size, cells, rng_pick=None, lod=0):
    c, cr = _ellipsoid(cfg)
    top = c.z + cr.z
    cand = [i for i in range(len(sk.pos)) if sk.r[i] < cfg.get("r_twig", 0.013) and sk.parent[i] >= 0]
    if not cand:    # very thick skeleton: fall back to its thinnest third
        cand = sorted((i for i in range(len(sk.pos)) if sk.parent[i] >= 0), key=lambda i: sk.r[i])
        cand = cand[: max(32, len(cand) // 3)]

    def ell(p):
        d = p - c
        return Vector((d.x / cr.x, d.y / cr.y, d.z / cr.z))

    w = []
    for i in cand:
        e = ell(sk.pos[i]).length
        w.append(0.15 + min(1.2, e) ** 3)
    chosen = []
    tot = sum(w)
    picks = set()
    tries = 0
    while len(chosen) < n_cards and tries < n_cards * 30:
        tries += 1
        x = rng.uniform(0, tot)
        for i, wi in zip(cand, w):
            x -= wi
            if x <= 0:
                break
        if i in picks and rng.random() < 0.7:
            continue
        picks.add(i)
        chosen.append(i)
    cb = F.Cards()

    def nfn(co, Z):
        e = ell(co)
        g = Vector((e.x / cr.x, e.y / cr.y, e.z / cr.z))
        out = g.normalized() if g.length > 1e-5 else Z
        zz = Z if Z.dot(out) >= 0 else -Z
        return (out * 0.78 + zz * 0.22).normalized()

    for i in chosen:
        p = sk.pos[i]
        par = sk.parent[i]
        grow = (p - sk.pos[par]).normalized() if par >= 0 else Vector((0, 0, 1))
        e = ell(p)
        out = Vector((e.x / cr.x, e.y / cr.y, e.z / cr.z))
        out = out.normalized() if out.length > 1e-5 else Vector((0, 0, 1))
        co_ = cfg.get("card_out", 0.5)     # climbers: cards lie along the wall / pergola (low), trees 0.5
        jit = cfg.get("card_jitter", 1.0)
        Y = (grow * (1 - co_) + out * co_ + Vector((0, 0, 0.15)) + Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), rng.gauss(0, 0.2))) * jit).normalized()
        Z0 = out - Y * out.dot(Y)
        if Z0.length < 1e-3:
            Z0 = Y.orthogonal()
        Z0.normalize()
        roll = cfg.get("card_roll", 55)
        Z = Matrix.Rotation(math.radians(rng.uniform(-roll, roll)), 3, Y) @ Z0
        s = rng.uniform(*size)
        base = p - Y * (s * 0.08)
        bw = (sk.depth[i] / sk.maxdepth) ** 1.6
        ph = (hash((sk.limb[i], 7)) % 997) / 997.0
        ph2 = (ph + rng.uniform(0, 0.12)) % 1.0

        def afn(co, t, bw=bw, ph2=ph2):
            ee = ell(co).length
            ao = 0.32 + 0.68 * float(F.smoothstep(0.15, 1.02, ee))
            zr = (co.z - c.z) / cr.z
            ao *= 0.74 + 0.26 * float(F.smoothstep(-1.0, 0.5, zr))
            main = max(0.0, (co.z - 0.2) / (top - 0.2)) ** 2
            return (main, min(1.0, bw + 0.25 * t), t, ph2, ao)

        cb.card(base, Y, Z, s, rng.choice(cells), nfn, afn, bend=math.radians(rng.uniform(10, 30)),
                curve=rng.uniform(0.05, 0.14))
    return cb.to_object(name, mat)


def lod1_cards(st_cards, cfg, sk, name, mat, cells):
    """LOD1 crown = the first 55 % of the LOD0 card picks (same rng state, so the same clumps and silhouette) at
    1.25x size: ~0.86 of the LOD0 leaf coverage with leaves only 25 % bigger, so the switch does not thin, darken or
    reshape the crown (the old 36 % at 1.55x from another seed did)."""
    r1 = random.Random()
    r1.setstate(st_cards)
    k, sc = cfg.get("lod1_cards", 0.55), cfg.get("lod1_scale", 1.25)
    return _cards(r1, cfg, sk, name, mat, int(cfg["n_cards"] * k), (cfg["card"][0] * sc, cfg["card"][1] * sc), cells)


def _oranges(rng, cfg, sk, mat, n, segs=8, rings=5):
    c, cr = _ellipsoid(cfg)
    cand = []
    for i in range(len(sk.pos)):
        if sk.r[i] > 0.012 or sk.parent[i] < 0:
            continue
        d = sk.pos[i] - c
        e = Vector((d.x / cr.x, d.y / cr.y, d.z / cr.z))
        if 0.72 < e.length < 1.1 and e.z < 0.55:
            cand.append(i)
    rng.shuffle(cand)
    objs = []
    for i in cand[:n]:
        r = rng.uniform(0.038, 0.046)
        o = geo.sphere("orange", r, segs, rings, mat=mat, squash=0.93)
        o.location = sk.pos[i] + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), -0.05))
        o["uv_share"] = "orange"
        o["texel_weight"] = 0.6
        objs.append(o)
    return objs


def build_orange(name, cfg):
    rng = random.Random(cfg["seed"])
    atlas = citrus_atlas_v2()
    m_leaf = leaf_material(name + "_leaves", atlas, "citrus")
    m_bark = _bark_mat(cfg.get("whitewash"))
    m_fruit = _fruit_mat()
    sk = _skeleton(rng, cfg)
    kdt = F.kd(sk.pos)
    fields = _veg_fields(cfg, sk, kdt)
    parts = F.tubes(sk, m_bark, r_min=cfg.get("r_tube", 0.016),
                    sides_fn=lambda r: 11 if r > 0.06 else 7 if r > 0.03 else 5 if r > 0.022 else 4)
    for p in parts:
        p["texel_weight"] = 1.0
    fruit = _oranges(rng, cfg, sk, m_fruit, cfg["n_fruit"])
    pit = _pit(rng, _granite_mat(), _soil_mat(), m_fruit)
    for p in pit:
        p["texel_weight"] = 0.5 if p.name.startswith("curb") else 0.6
    for o in parts + fruit + pit:
        core.apply_transform(o)
        F.set_attrs(o, fields)
    for o in pit:
        F.set_attrs(o, lambda co: (np.zeros((len(co), 3), np.float32), np.tile(np.array([0.0, 1.0], np.float32), (len(co), 1))))
    st_cards = rng.getstate()
    leaves = _cards(rng, cfg, sk, name + "_cards", m_leaf, cfg["n_cards"], cfg["card"], [0, 1, 2, 3])
    src = geo.cylinder("colsrc", cfg["trunk_r"] * 1.6, cfg["trunk_h"] + 0.25, 10)
    col = export.col_hull(src, max_faces=40)
    core.delete(src)

    def lod1(baked, extra):
        lo = core.duplicate(baked, name + "_LOD1_trunk")
        core.decimate(lo, cfg.get("lod1_ratio", 0.22))
        core.apply_modifiers(lo)
        cards = lod1_cards(st_cards, cfg, sk, name + "_LOD1_cards", m_leaf, [0, 1, 2, 3])
        bake.strip_uv(cards, keep=("UVMap",))
        return core.join([lo, cards], name + "_LOD1")

    root = kit.standard(name, parts + fruit + pit, cfg.get("tex", 1024), "wood", "vegetation", col=col, groups={},
                        extra_parts=[leaves], pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=cfg.get("lod_dist", 30), wind=1, foliage="citrus"),
                        bake_kw=dict(ao_dist=0.35, samples_ao=64), margin=0.004)
    return root


ORANGE_01 = dict(seed=11, trunk_h=1.62, trunk_r=0.1, scaffolds=4, scaffold_len=(0.62, 0.85), whitewash=0.9,
                 crown_c=(0.0, 0.0, 2.82), crown_r=(1.55, 1.5, 1.2), crown_floor=1.78, lumps=0.16, attractors=1100,
                 card=(0.5, 0.66), n_cards=430, n_fruit=48)
ORANGE_02 = dict(seed=23, trunk_h=1.88, trunk_r=0.105, scaffolds=3, scaffold_len=(0.7, 0.95), whitewash=None,
                 crown_c=(0.1, -0.05, 3.12), crown_r=(1.45, 1.4, 1.4), crown_floor=1.98, lumps=0.15, attractors=1150,
                 card=(0.5, 0.68), n_cards=450, n_fruit=36)
ORANGE_03 = dict(seed=37, trunk_h=1.45, trunk_r=0.078, scaffolds=3, scaffold_len=(0.5, 0.7), whitewash=0.8,
                 crown_c=(0.05, 0.0, 2.36), crown_r=(1.15, 1.1, 0.95), crown_floor=1.55, lumps=0.14, attractors=760,
                 card=(0.46, 0.6), n_cards=300, n_fruit=24, tex=1024)

REND = dict(floor="cobble", views=[dict(az=215, elev=8, margin=1.06), dict(suffix="_low", az=40, elev=-2,
                                                                            margin=1.06)])
NOTE = ("Leaves = alpha cards (material *_leaves, MASK 0.5, double-sided, extras.foliage) with crown-bent normals; "
        "vertex attributes _wind (main, branch, flutter) and _veg (phase, AO) drive wind/AO in src/world/foliage.js. "
        "COL = trunk only (crown not solid). Pivot = trunk base = centre of the 1.2 m granite pit (pit included: "
        "remove the map's own tree pit).")


@kit.prop("orange_tree_01", surface="wood", category="vegetation", render=REND)
def orange_tree_01():
    root = build_orange("orange_tree_01", ORANGE_01)
    return {"root": root, "collider": "mesh", "attributes": True,
            "notes": "Pruned street orange tree (~4.0 m, crown 3.1 m), lime-washed trunk, ~48 oranges. " + NOTE}


@kit.prop("orange_tree_02", surface="wood", category="vegetation", render=REND)
def orange_tree_02():
    root = build_orange("orange_tree_02", ORANGE_02)
    return {"root": root, "collider": "mesh", "attributes": True,
            "notes": "Taller orange tree (~4.5 m), bare trunk, fewer oranges. " + NOTE}


@kit.prop("orange_tree_03", surface="wood", category="vegetation", render=REND)
def orange_tree_03():
    root = build_orange("orange_tree_03", ORANGE_03)
    return {"root": root, "collider": "mesh", "attributes": True,
            "notes": "Young / small orange tree (~3.3 m, crown 2.3 m), lime-washed trunk. " + NOTE}
