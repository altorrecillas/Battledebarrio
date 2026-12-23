"""Vegetation toolkit: CC0 leaf sheets -> twig-cluster atlases, alpha cards with bent normals, wind attributes,
space-colonisation skeletons.

Leaf sheets: ambientCG LeafSet0NN (CC0 1.0), 2K-JPG, downloaded by hand into _cache/acg/<id>/ (only the JPG maps
are read; the .blend/.usdc/.mtlx files of the zip are never opened). Each sheet holds 4-9 scanned leaves; they are
found automatically (connected components of the opacity map) and used as textures on small 3D leaf meshes.

Atlas: 2x2 cells, each one a twig cluster (leaves + twigs [+ fruit / flowers]) built in 3D and rendered top-down
in Cycles in three passes (albedo / tangent normal / AO+roughness). Albedo is dilated into the transparent area
and the alpha is stored as a narrow signed-distance ramp centred on 0.5 (stable silhouettes in the mip chain).

Vertex attributes exported to glTF (export_attributes, read by src/world/foliage.js):
  _wind (vec3) = (main bend weight, branch weight, flutter weight)   ~0..1, scaled at runtime (metres)
  _veg  (vec2) = (phase 0..1, ambient occlusion 0..1)
"""
import json
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

from . import core, geo, mats

ACG = os.path.join(core.CACHE, "acg")
VEG_WORK = os.path.join(core.WORK, "veg")
ATLAS_RES = 1024


# =========================================================================== leaf sheets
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


def _scan(sid):
    """Leaf rectangles (Blender UV space, v up) of a sheet, ordered in rows top->bottom, left->right."""
    os.makedirs(VEG_WORK, exist_ok=True)
    cache = os.path.join(VEG_WORK, f"scan_{sid}.json")
    if os.path.exists(cache):
        return json.load(open(cache))
    a = _np_img(os.path.join(ACG, sid, f"{sid}_2K-JPG_Opacity.jpg"))[..., 0]
    R = 256
    f = a.shape[1] // R
    m = a[:R * f, :R * f].reshape(R, f, R, f).mean(axis=(1, 3)) > 0.35
    lab = np.zeros((R, R), np.int32)
    comps = []
    for y in range(R):
        for x in range(R):
            if m[y, x] and lab[y, x] == 0:
                cid = len(comps) + 1
                stack = [(y, x)]
                lab[y, x] = cid
                pts = []
                while stack:
                    cy, cx = stack.pop()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < R and 0 <= nx < R and m[ny, nx] and lab[ny, nx] == 0:
                            lab[ny, nx] = cid
                            stack.append((ny, nx))
                comps.append(pts)
    leaves = []
    for pts in comps:
        if len(pts) < 40:
            continue
        P = np.array(pts, np.float32)
        y0, x0 = P.min(axis=0)
        y1, x1 = P.max(axis=0)
        leaves.append([float((x0 - 0.5) / R), float((y0 - 0.5) / R), float((x1 + 1.5) / R), float((y1 + 1.5) / R)])
    # rows: top (high v) first
    leaves.sort(key=lambda r: -(r[1] + r[3]))
    rows, cur = [], []
    for r in leaves:
        if cur and abs((cur[0][1] + cur[0][3]) - (r[1] + r[3])) * 0.5 > 0.12:
            rows.append(cur)
            cur = []
        cur.append(r)
    if cur:
        rows.append(cur)
    out = [r for row in rows for r in sorted(row, key=lambda q: q[0])]
    json.dump(out, open(cache, "w"))
    return out


class Sheet:
    """One ambientCG leaf set: images + leaf rects. orient: where the petiole is ('bottom', 'left', 'center')."""

    def __init__(self, sid, orient="bottom"):
        self.sid = sid
        self.orient = orient
        base = os.path.join(ACG, sid, f"{sid}_2K-JPG_")
        self.color = bpy.data.images.load(base + "Color.jpg", check_existing=True)
        self.opacity = bpy.data.images.load(base + "Opacity.jpg", check_existing=True)
        self.normal = bpy.data.images.load(base + "NormalGL.jpg", check_existing=True)
        self.rough = bpy.data.images.load(base + "Roughness.jpg", check_existing=True)
        for im in (self.opacity, self.normal, self.rough):
            im.colorspace_settings.name = "Non-Color"
        self.rects = _scan(sid)


# =========================================================================== atlas pass materials
def _pass_mat(name, alb, rough, alpha=None, normal=None, ao_dist=0.04, depth=(-0.05, 0.05)):
    """Emission material with switchable outputs ALB / NRM / AOR (Mix nodes, output [2]).
    alb/rough/alpha: callables nb -> socket (or constants); normal: callable nb -> normal socket or None."""
    nb = mats.NB(name)
    N, L = nb.N, nb.L
    N.remove(nb.bsdf)
    em = N.new("ShaderNodeEmission")
    em.name = "EMIT"
    tr = N.new("ShaderNodeBsdfTransparent")
    mix = N.new("ShaderNodeMixShader")
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], nb.out.inputs["Surface"])
    a = alpha(nb) if callable(alpha) else (alpha if alpha is not None else 1.0)
    nb._set(mix.inputs[0], a)

    def holder(nm, val):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.name = nm
        n.inputs[0].default_value = 0.0
        nb._set(n.inputs[6], val)
        return n

    holder("ALB", alb(nb) if callable(alb) else alb)
    nrm = normal(nb) if callable(normal) else nb.geo.outputs["Normal"]
    nx, ny, nz = nb.sep(nrm)
    sgn = nb.math("SIGN", nz)
    sgn = nb.add(sgn, nb.math("COMPARE", nz, 0.0, 0.0001))
    holder("NRM", nb.comb(nb.add(nb.mul(nb.mul(nx, sgn), 0.5), 0.5), nb.add(nb.mul(nb.mul(ny, sgn), 0.5), 0.5),
                          nb.add(nb.mul(nb.mul(nz, sgn), 0.5), 0.5)))
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = ao_dist
    dz = nb.mr(nb.sep(nb.geo.outputs["Position"])[2], depth[0], depth[1], 0.7, 1.0)
    r = rough(nb) if callable(rough) else rough
    holder("AOR", nb.comb(nb.mul(ao.outputs["AO"], dz), r, 0.0))
    return nb.mat


def _set_pass(materials, which):
    for m in materials:
        nt = m.node_tree
        em = nt.nodes["EMIT"]
        for l in list(em.inputs["Color"].links):
            nt.links.remove(l)
        nt.links.new(nt.nodes[which].outputs[2], em.inputs["Color"])


def leaf_mat(name, sheet, grade, old_grade=None, ao_dist=0.04):
    """Scanned-leaf material. grade = (hue_shift, sat, val); per-leaf variation from point attrs lvar/lold."""
    def alb(nb):
        uv = nb.uv("UVMap")
        col, _ = nb.image(sheet.color, uv, extension="CLIP")
        lvar = nb.node("ShaderNodeAttribute", attribute_name="lvar").outputs["Fac"]
        lold = nb.node("ShaderNodeAttribute", attribute_name="lold").outputs["Fac"]
        h, s, v = grade
        g = nb.hsv(col, h=nb.add(0.5 + h, nb.mul(nb.sub(lvar, 0.5), 0.03)), s=s,
                   v=nb.mul(v, nb.add(0.86, nb.mul(lvar, 0.26))))
        if old_grade:
            ho, so, vo = old_grade
            g2 = nb.hsv(col, h=0.5 + ho, s=so, v=vo)
            g = nb.mixc(lold, g, g2)
        return g

    def rough(nb):
        r, _ = nb.image(sheet.rough, nb.uv("UVMap"), extension="CLIP")
        return nb.bw(r)

    def alpha(nb):
        a, _ = nb.image(sheet.opacity, nb.uv("UVMap"), extension="CLIP")
        return nb.mr(nb.bw(a), 0.4, 0.85)       # slightly eroded: drops the pale rim of the scans

    def normal(nb):
        t, _ = nb.image(sheet.normal, nb.uv("UVMap"), extension="CLIP")
        nm = nb.node("ShaderNodeNormalMap", space="TANGENT", uv_map="UVMap")
        nm.inputs["Strength"].default_value = 1.0
        nb.L.new(t, nm.inputs["Color"])
        return nm.outputs[0]

    return _pass_mat(name, alb, rough, alpha, normal, ao_dist=ao_dist)


def flat_mat(name, color, rough=0.7, noise=0.15, scale=60.0, ao_dist=0.04):
    def alb(nb):
        nz, _ = nb.noise(scale=scale, detail=3)
        return nb.mixc(nb.mul(nz, noise * 2), color, tuple(c * 0.7 for c in color))
    return _pass_mat(name, alb, rough, None, None, ao_dist=ao_dist)


def petal_mat(name, color, center=(0.95, 0.85, 0.4), ao_dist=0.03):
    """Rounded petal on a unit quad (UV 0..1, base at v=0): colour with darker veins/base, alpha from shape."""
    def uvc(nb):
        return nb.sep(nb.uv("UVMap"))

    def alb(nb):
        u, v, _ = uvc(nb)
        du = nb.math("ABSOLUTE", nb.sub(u, 0.5))
        vein = nb.mul(nb.mr(du, 0.0, 0.05, 1.0, 0.0), nb.mr(v, 0.0, 0.6, 1.0, 0.0))
        base = nb.mr(v, 0.0, 0.22, 1.0, 0.0)
        c = nb.mixc(nb.mul(vein, 0.5), color, tuple(x * 0.55 for x in color))
        c = nb.mixc(nb.mul(base, 0.6), c, center)
        nz, _ = nb.noise(scale=30.0, detail=2)
        return nb.mixc(nb.mul(nz, 0.25), c, tuple(min(1.0, x * 1.25) for x in color))

    def alpha(nb):
        u, v, _ = uvc(nb)
        x = nb.mul(nb.sub(u, 0.5), 2.0)
        w = nb.add(0.18, nb.mul(nb.math("SINE", nb.mul(v, 2.6)), 0.82))   # wide rounded blade, narrow claw
        e = nb.sub(1.0, nb.math("ABSOLUTE", nb.math("DIVIDE", x, nb.maxf(w, 0.05))))
        return nb.mul(nb.mr(e, 0.0, 0.08), nb.mr(v, 1.0, 0.94))

    return _pass_mat(name, alb, 0.55, alpha, None, ao_dist=ao_dist)


# =========================================================================== cluster geometry (atlas cells)
class Cluster:
    """Accumulates leaf / petal meshes (per material) + twig / fruit objects for one atlas render."""

    def __init__(self):
        self.parts = {}     # material -> (bm, uvl, lvar list, lold list)
        self.objs = []

    def _bm(self, mat):
        if mat not in self.parts:
            bm = bmesh.new()
            self.parts[mat] = (bm, bm.loops.layers.uv.new("UVMap"), [], [])
        return self.parts[mat]

    def leaf(self, mat, sheet, idx, base, d, up, L, fold=0.2, curl=0.1, lvar=0.5, lold=0.0, cup=0.0, width=1.0):
        """Scanned leaf `idx` of `sheet`; base = petiole point (or blade centre for 'center' sheets)."""
        bm, uvl, lv, lo = self._bm(mat)
        u0, v0, u1, v1 = sheet.rects[idx]
        d = d.normalized()
        n = (up - d * up.dot(d)).normalized()
        side = d.cross(n).normalized()
        o = sheet.orient
        if o == "left":
            aspect = (v1 - v0) / max(1e-4, u1 - u0)
        else:
            aspect = (u1 - u0) / max(1e-4, v1 - v0)
        W = L * aspect * width          # width < 1: narrower leaf from the same scan (olive, rosemary...)
        rows, cols = 6, 4
        grid = []
        for i in range(rows + 1):
            t = i / rows
            row = []
            for j in range(cols + 1):
                s = j / cols * 2 - 1
                if o == "center":
                    co = base + d * ((t - 0.5) * L) + side * (s * W * 0.5) + n * (cup * (s * s + (2 * t - 1) ** 2) * L * 0.12)
                else:
                    co = base + d * (t * L) + side * (s * W * 0.5) + n * (fold * abs(s) * W * 0.5 - curl * L * (t - 0.35) ** 2)
                if o == "left":
                    uv = (u0 + t * (u1 - u0), v0 + (j / cols) * (v1 - v0))
                else:
                    uv = (u0 + (j / cols) * (u1 - u0), v0 + t * (v1 - v0))
                row.append((bm.verts.new(co), uv))
                lv.append(lvar)
                lo.append(lold)
            grid.append(row)
        for i in range(rows):
            for j in range(cols):
                q = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
                f = bm.faces.new([x[0] for x in q])
                for lp, x in zip(f.loops, q):
                    lp[uvl].uv = x[1]

    def petal_quad(self, mat, base, d, up, L, W, cup=0.2):
        bm, uvl, lv, lo = self._bm(mat)
        d = d.normalized()
        n = (up - d * up.dot(d)).normalized()
        side = d.cross(n).normalized()
        grid = []
        for i in range(3):
            t = i / 2
            row = []
            for j in range(3):
                s = j / 2 * 2 - 1
                co = base + d * (t * L) + side * (s * W * 0.5) + n * (cup * t * t * L + 0.15 * abs(s) * W * 0.3)
                row.append((bm.verts.new(co), (j / 2, t)))
                lv.append(0.5)
                lo.append(0.0)
            grid.append(row)
        for i in range(2):
            for j in range(2):
                q = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
                f = bm.faces.new([x[0] for x in q])
                for lp, x in zip(f.loops, q):
                    lp[uvl].uv = x[1]

    def twig(self, mat, pts, r0, r1, sides=6):
        n = len(pts)
        o = geo.tube("twig", pts, r0, sides, mat=mat, radii=[r0 + (r1 - r0) * i / max(1, n - 1) for i in range(n)])
        self.objs.append(o)
        return o

    def ball(self, mat, p, r, squash=0.95):
        o = geo.sphere("fruit", r, 20, 14, mat=mat, squash=squash)
        o.location = p
        self.objs.append(o)
        return o

    def finish(self):
        out = list(self.objs)
        for mat, (bm, uvl, lv, lo) in self.parts.items():
            me = bpy.data.meshes.new("cl_" + mat.name)
            bm.to_mesh(me)
            bm.free()
            for nm, vals in (("lvar", lv), ("lold", lo)):
                a = me.attributes.new(nm, "FLOAT", "POINT")
                a.data.foreach_set("value", vals)
            ob = bpy.data.objects.new(me.name, me)
            core.link(ob)
            me.materials.append(mat)
            me.shade_smooth()
            out.append(ob)
        self.parts = {}
        return out


def _inside(p, origin, S, m=0.02):
    return abs(p.x - origin.x) < S * 0.5 - m and origin.y + 0.005 < p.y < origin.y + S - m


def _pick(rng, sheet_leaves):
    """sheet_leaves: list of (idx, weight)."""
    tot = sum(w for _, w in sheet_leaves)
    x = rng.uniform(0, tot)
    for i, w in sheet_leaves:
        x -= w
        if x <= 0:
            return i
    return sheet_leaves[-1][0]


def cell_sprig(cl, rng, origin, S, sp, m):
    """Twig with alternate leaves growing toward +Y from origin (bottom-centre of the cell)."""
    sheet = sp["sheet"]
    n_side = sp.get("side", 6)
    stem_len = sp.get("stem", 0.86)
    bend = rng.uniform(-0.1, 0.1)
    stem = [origin + Vector((bend * math.sin(t * 2.6) * S * 0.5, t * S * stem_len, -0.02 + 0.012 * t))
            for t in [i / 8 for i in range(9)]]
    cl.twig(m["twig"], stem, sp.get("r_stem", 0.005), sp.get("r_stem", 0.005) * 0.45)
    branches = [stem]
    for k in range(n_side):
        t0 = 0.16 + 0.64 * (k + rng.uniform(0.0, 0.6)) / n_side
        p0 = stem[int(t0 * 8)]
        sgn = 1 if k % 2 == 0 else -1
        ang = math.radians(rng.uniform(40, 75))
        Ls = S * rng.uniform(0.30, 0.46)
        dirv = Vector((sgn * math.sin(ang), math.cos(ang), 0.0))
        pts = [p0 + dirv * Ls * (j / 5) + Vector((0, 0, 0.012 * j / 5)) for j in range(6)]
        pts = [p for p in pts if _inside(p, origin, S, 0.05)] or [p0]
        if len(pts) > 1:
            cl.twig(m["twig"], pts, sp.get("r_side", 0.0032), 0.0016)
            branches.append(pts)
    L0, L1 = sp["leaf_len"]
    tips = sp.get("tip_cluster", False)
    for bi, br in enumerate(branches):
        n_leaves = sp.get("per_main", 12) if bi == 0 else sp.get("per_side", 8)
        for j in range(n_leaves):
            t = 0.1 + 0.9 * (j + rng.uniform(0, 0.5)) / n_leaves
            if tips:
                t = 1.0 - (1.0 - t) ** 2.2
            fi = t * (len(br) - 1)
            i0 = min(int(fi), len(br) - 2)
            p = br[i0].lerp(br[i0 + 1], fi - i0)
            tang = (br[i0 + 1] - br[i0]).normalized()
            sgn = 1 if (j + bi) % 2 == 0 else -1
            a = math.radians(rng.uniform(*sp.get("leaf_ang", (30, 70)))) * sgn
            d = Matrix.Rotation(a, 3, "Z") @ tang
            d.z += rng.uniform(-0.12, 0.25)
            L = rng.uniform(L0, L1) * (0.78 if t > 0.9 else 1.0)
            tip = p + d.normalized() * (L + 0.01)
            if not _inside(tip, origin, S, 0.015):
                L *= 0.62
                tip = p + d.normalized() * (L + 0.01)
                if not _inside(tip, origin, S, 0.01):
                    continue
            old = 1.0 if rng.random() < sp.get("old", 0.0) else 0.0
            idx = _pick(rng, sp["old_leaves"] if (old and sp.get("old_leaves")) else sp["leaves"])
            up = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 1.0))
            cl.leaf(m["leaf"], sheet, idx, p + Vector((0, 0, rng.uniform(-0.01, 0.03))), d, up, L,
                    fold=rng.uniform(0.1, 0.3), curl=rng.uniform(0.04, 0.16), lvar=rng.random(), lold=old,
                    width=sp.get("leaf_w", 1.0))
    for k in range(sp.get("fruit", 0)):
        p = origin + Vector(((-0.08 if k % 2 == 0 else 0.09) * S / 0.6 + rng.uniform(-0.02, 0.02),
                             S * (0.38 + 0.2 * (k % 3)), 0.06))
        o = cl.ball(m["fruit"], p, rng.uniform(*sp.get("fruit_r", (0.036, 0.042))))
        o.scale = (1.0, sp.get("fruit_stretch", 1.0), 1.0)
        cl.twig(m["twig"], [p + Vector((0, 0.03, 0.02)), p + Vector((0.0, 0.07, 0.0))], 0.003, 0.002, sides=5)


def cell_whorl(cl, rng, origin, S, sp, m):
    """Pittosporum-like: forked stems ending in whorls (rosettes) of obovate leaves seen from above."""
    sheet = sp["sheet"]
    L0, L1 = sp["leaf_len"]
    n_tips = sp.get("tips", 3)
    root = origin + Vector((0, 0, -0.02))
    tips = []
    for k in range(n_tips):
        a = math.radians(-35 + 70 * (k + 0.5) / n_tips + rng.uniform(-8, 8))
        ln = S * rng.uniform(0.5, 0.68)
        tip = root + Vector((math.sin(a) * ln, math.cos(a) * ln, 0.03 + 0.01 * k))
        mid = root.lerp(tip, 0.5) + Vector((rng.uniform(-0.02, 0.02), 0, 0.01))
        cl.twig(m["twig"], [root, mid, tip], 0.0045, 0.003)
        tips.append(tip)
        # a few leaves along the stem
        for j in range(3):
            t = 0.35 + 0.2 * j
            p = root.lerp(tip, t)
            d = Matrix.Rotation(math.radians(rng.choice((-1, 1)) * rng.uniform(40, 70)), 3, "Z") @ (tip - root).normalized()
            cl.leaf(m["leaf"], sheet, _pick(rng, sp["leaves"]), p, d, Vector((0, 0, 1)), rng.uniform(L0, L1) * 0.8,
                    fold=0.25, curl=0.08, lvar=rng.random(), width=sp.get("leaf_w", 1.0))
    for tip in tips:
        nl = rng.randint(*sp.get("whorl", (6, 9)))
        a0 = rng.uniform(0, math.tau)
        for j in range(nl):
            a = a0 + math.tau * j / nl + rng.uniform(-0.2, 0.2)
            d = Vector((math.cos(a), math.sin(a), rng.uniform(0.25, 0.6)))
            L = rng.uniform(L0, L1)
            p = tip + Vector((0, 0, 0.004 * j))
            end = p + Vector((d.x, d.y, 0)).normalized() * L
            if not _inside(end, origin, S, 0.01):
                L *= 0.6
            cl.leaf(m["leaf"], sheet, _pick(rng, sp["leaves"]), p, d, Vector((0, 0, 1)), L, fold=rng.uniform(0.2, 0.35),
                    curl=rng.uniform(0.05, 0.12), lvar=rng.random(), lold=1.0 if rng.random() < sp.get("old", 0) else 0.0,
                    width=sp.get("leaf_w", 1.0))


def cell_sprays(cl, rng, origin, S, sp, m):
    """Boxwood-like: several scanned leafy sprigs (whole shoots) fanned out from the bottom centre."""
    sheet = sp["sheet"]
    n = sp.get("n", 7)
    L0, L1 = sp["leaf_len"]
    for k in range(n):
        a = math.radians(-50 + 100 * (k + rng.uniform(0.2, 0.8)) / n)
        d = Vector((math.sin(a), math.cos(a), rng.uniform(0.05, 0.3)))
        L = rng.uniform(L0, L1)
        p = origin + Vector((rng.uniform(-0.02, 0.02), rng.uniform(0.0, 0.12) * S, 0.004 * k))
        end = p + Vector((d.x, d.y, 0)).normalized() * L
        if not _inside(end, origin, S, 0.01):
            L *= 0.7
        cl.leaf(m["leaf"], sheet, _pick(rng, sp["leaves"]), p, d, Vector((0, 0, 1)), L, fold=0.05, curl=0.05,
                lvar=rng.random())


def cell_palmate(cl, rng, origin, S, sp, m):
    """Geranium-like: round palmate blades on petioles radiating from a crown near the bottom of the cell."""
    sheet = sp["sheet"]
    L0, L1 = sp["leaf_len"]
    c = origin + Vector((0, S * 0.12, -0.03))
    n = sp.get("n", 6)
    for k in range(n):
        a = math.radians(-60 + 120 * (k + rng.uniform(0.2, 0.8)) / n)
        reach = S * rng.uniform(0.32, 0.55)
        L = rng.uniform(L0, L1)
        ctr = c + Vector((math.sin(a) * reach, math.cos(a) * reach, 0.02 + 0.01 * k))
        if not _inside(ctr + Vector((0, L * 0.45, 0)), origin, S, 0.0):
            ctr = c + (ctr - c) * 0.75
        mid = c.lerp(ctr, 0.5) + Vector((0, 0, 0.03))
        cl.twig(m["twig"], [c, mid, ctr], 0.0035, 0.0025, sides=5)
        d = Vector((math.sin(a + rng.uniform(-0.4, 0.4)), math.cos(a + rng.uniform(-0.4, 0.4)), 0.0))
        cl.leaf(m["leaf"], sheet, _pick(rng, sp["leaves"]), ctr, d, Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 1)),
                L, cup=rng.uniform(0.2, 0.5), lvar=rng.random())


def cell_trail(cl, rng, origin, S, sp, m):
    """Gitanilla / ivy: one long stem with alternate leaves on short petioles, blades facing up."""
    sheet = sp["sheet"]
    L0, L1 = sp["leaf_len"]
    pts = [origin + Vector((0.06 * S * math.sin(t * 5.0 + rng.uniform(0, 1)), t * S * 0.92, 0.0)) for t in
           [i / 10 for i in range(11)]]
    cl.twig(m["twig"], pts, 0.004, 0.0025, sides=5)
    n = sp.get("n", 7)
    for k in range(n):
        t = 0.08 + 0.9 * k / n
        i0 = min(int(t * 10), 9)
        p = pts[i0].lerp(pts[i0 + 1], t * 10 - i0)
        sgn = 1 if k % 2 == 0 else -1
        d = Vector((sgn * rng.uniform(0.6, 1.0), rng.uniform(0.2, 0.7), 0.0)).normalized()
        L = rng.uniform(L0, L1) * (0.75 if t > 0.85 else 1.0)
        q = p + d * S * 0.05
        if not _inside(q + d * L, origin, S, 0.0):
            L *= 0.7
        cl.twig(m["twig"], [p, q], 0.002, 0.0018, sides=4)
        cl.leaf(m["leaf"], sheet, _pick(rng, sp["leaves"]), q, d, Vector((0, 0, 1)), L, fold=0.12, curl=0.05,
                lvar=rng.random(), lold=1.0 if rng.random() < sp.get("old", 0) else 0.0)
    if sp.get("flowers"):
        cell_umbel(cl, rng, origin + Vector((rng.uniform(-0.1, 0.1) * S, S * 0.25, 0)), S * 0.55, sp, m, stalk=False)


def cell_umbel(cl, rng, origin, S, sp, m, stalk=True):
    """Pelargonium umbel: 10-18 five-petalled florets on a dome, seen from above, on a peduncle from the cell base."""
    c = origin + Vector((0, S * 0.58, 0.05))
    if stalk:
        cl.twig(m["twig"], [origin, origin.lerp(c, 0.5) + Vector((0.01, 0, 0)), c + Vector((0, 0, -0.02))], 0.003, 0.0025, sides=5)
    nf = sp.get("florets", 14)
    R = S * sp.get("umbel_r", 0.3)
    golden = math.pi * (3 - math.sqrt(5))
    for k in range(nf):
        z = 1 - (k + 0.5) / nf
        r = math.sqrt(max(0.0, 1 - z * z))
        th = golden * k
        nrm = Vector((r * math.cos(th), r * math.sin(th), z * 1.2)).normalized()
        fc = c + Vector((nrm.x * R, nrm.y * R, nrm.z * R * 0.5))
        cl.twig(m["twig"], [c, fc], 0.0012, 0.001, sides=4)
        pl = S * sp.get("petal", 0.11) * rng.uniform(0.85, 1.1)
        a0 = rng.uniform(0, math.tau)
        t1 = nrm.orthogonal().normalized()
        t2 = nrm.cross(t1)
        bud = rng.random() < sp.get("buds", 0.15)
        for j in range(5 if not bud else 0):
            a = a0 + math.tau * j / 5
            d = (t1 * math.cos(a) + t2 * math.sin(a))
            # zygomorphic pelargonium: the two upper petals a bit longer
            Lp = pl * (1.15 if j < 2 else 0.95)
            cl.petal_quad(m["petal"], fc + nrm * 0.002 * j, d + nrm * 0.25, nrm, Lp, Lp * 0.85, cup=0.15)
        if bud:
            cl.ball(m["petal_flat"], fc, pl * 0.35, squash=1.4)
        else:
            cl.ball(m["center"], fc + nrm * 0.004, pl * 0.12, squash=0.8)


CELL_FN = dict(sprig=cell_sprig, whorl=cell_whorl, sprays=cell_sprays, palmate=cell_palmate, trail=cell_trail,
               umbel=cell_umbel)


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
        rgb[~filled] = _blur_fill(rgb, filled)[~filled]
    return rgb


def _box(a, r):
    """Box blur (radius r) along both axes with cumulative sums, wrap-free (edge clamped)."""
    for ax in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[ax] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax)
        n = a.shape[ax]
        a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, np.arange(0, n), axis=ax)) / (2 * r + 1)
    return a


def _blur_fill(rgb, filled):
    """Regional mean colour of the opaque texels (premultiplied box blur at two radii): the transparent area keeps
    the cluster's average tone, so distant mips do not drift toward the bright leaf rims."""
    w = filled.astype(np.float32)
    out = np.zeros_like(rgb)
    have = np.zeros(filled.shape, bool)
    for r in (24, 96):
        num = _box(rgb * w[..., None], r)
        den = _box(w, r)
        ok = (den > 0.02) & ~have
        out[ok] = num[ok] / den[ok][:, None]
        have |= ok
    out[~have] = rgb[filled].mean(axis=0) if filled.any() else 0.0
    return out


def _sdf_alpha(alpha, width=4):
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


def atlas(key, spec, force=False):
    """Render (or reuse) the 2x2 atlas `key`. spec: dict(version, cell (m), cells=[dict(kind, ...)], mats=...).
    Returns dict(basecolor, normal, orm) of bpy images (orm: R=AO, G=roughness, B=0)."""
    d = os.path.join(VEG_WORK, key)
    os.makedirs(d, exist_ok=True)
    stamp = os.path.join(d, f"v{spec['version']}.ok")
    files = {k: os.path.join(d, f"{key}_{k}.png") for k in ("basecolor", "normal", "orm")}
    if force or os.environ.get("VEG_ATLAS_FORCE") == "1" or not os.path.exists(stamp) or \
            not all(os.path.exists(f) for f in files.values()):
        _render_atlas(key, spec, files, d)
        for f in os.listdir(d):
            if f.endswith(".ok"):
                os.remove(os.path.join(d, f))
        open(stamp, "w").write("ok")
    out = {}
    for k, f in files.items():
        img = bpy.data.images.load(f, check_existing=True)
        if k != "basecolor":
            img.colorspace_settings.name = "Non-Color"
        out[k] = img
    return out


def _render_atlas(key, spec, files, d):
    rng = random.Random(spec.get("seed", 1234))
    sc = bpy.context.scene
    S = spec["cell"]
    m = spec["mats"]()          # dict: leaf, twig, fruit, petal, petal_flat, center
    allm = [x for x in m.values() if x is not None]
    objs = []
    for k, cell in enumerate(spec["cells"]):
        x0 = -S + (k % 2) * S
        y0 = -S + (k // 2) * S
        cl = Cluster()
        sp = dict(spec.get("common", {}))
        sp.update(cell)
        if sp["kind"] == "umbel":
            CELL_FN["umbel"](cl, rng, Vector((x0 + S * 0.5, y0 + 0.01, 0.0)), S, sp, m)
        else:
            CELL_FN[sp["kind"]](cl, rng, Vector((x0 + S * 0.5, y0 + 0.012, 0.0)), S, sp, m)
        objs += cl.finish()
    cam = bpy.data.objects.new("atl_cam", bpy.data.cameras.new("atl_cam"))
    core.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2 * S
    cam.location = (0, 0, 3.0)
    cam.data.clip_end = 10
    sc.camera = cam
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x = r.resolution_y = spec.get("res", ATLAS_RES)
    r.resolution_percentage = 100
    r.film_transparent = True
    r.filter_size = 1.0
    sc.cycles.samples = spec.get("samples", 40)
    sc.cycles.use_denoising = False
    sc.cycles.transparent_max_bounces = 32
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "8"
    raw = {}
    for which, vt in (("ALB", "Standard"), ("NRM", "Raw"), ("AOR", "Raw")):
        _set_pass(allm, which)
        sc.view_settings.view_transform = vt
        sc.view_settings.look = "None"
        path = os.path.join(d, f"_pass_{which}.png")
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        raw[which] = _np_img(path)
    alb, nrm, aor = raw["ALB"], raw["NRM"], raw["AOR"]
    alpha = alb[..., 3]
    filled = alpha > 0.93          # seeds for the colour dilation: leaf interiors only (no pale rims)
    # un-premultiply the edge pixels (film transparent stores premultiplied colour in partial pixels)
    a3 = np.clip(alpha, 1e-3, 1.0)[..., None]
    base = np.where(alpha[..., None] > 0.02, np.clip(alb[..., :3] / a3, 0, 1), alb[..., :3])
    base = _dilate(base, filled, iters=5)
    n3 = np.where(alpha[..., None] > 0.02, nrm[..., :3] / a3, nrm[..., :3])
    n3 = _dilate(np.clip(n3, 0, 1), filled, iters=5)
    ar = np.where(alpha[..., None] > 0.02, aor[..., :3] / a3, aor[..., :3])
    ar = _dilate(np.clip(ar, 0, 1), filled, iters=5)
    a2 = _sdf_alpha(alpha)
    _save_np(files["basecolor"], np.concatenate([base, a2[..., None]], axis=2))
    _save_np(files["normal"], n3, alpha=False)
    ao = 0.4 + 0.6 * ar[..., 0]
    rough = np.clip(ar[..., 1] * spec.get("rough_mul", 1.0) + spec.get("rough_add", 0.0), 0.2, 1.0)
    _save_np(files["orm"], np.stack([ao, rough, np.zeros_like(ao)], axis=2), alpha=False)
    for o in objs + [cam]:
        me = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    sc.view_settings.view_transform = "AgX"
    r.film_transparent = False


def cell_uv(cell):
    return (cell % 2) * 0.5, (cell // 2) * 0.5


# =========================================================================== cards (runtime geometry)
class Cards:
    """Alpha cards: 2-segment bent quads mapped to one atlas cell, custom (bent) normals, wind/AO attributes."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uvl = self.bm.loops.layers.uv.new("UVMap")
        self.vn = []        # per vertex normal
        self.wind = []      # per vertex (main, branch, flutter)
        self.veg = []       # per vertex (phase, ao)
        self.count = 0

    def card(self, base, Y, Z, size, cell, normal_fn, attr_fn, bend=0.3, width=1.0, curve=0.0):
        """base = attach point (bottom-centre of the cell), Y = growth direction, Z = card normal.
        normal_fn(co, Z) -> Vector; attr_fn(co, t) -> (main, branch, flutter, phase, ao); t = 0 at base, 1 at tip."""
        Y = Y.normalized()
        Z = (Z - Y * Z.dot(Y)).normalized()
        X = Y.cross(Z)
        u0, v0 = cell_uv(cell)
        rows = []
        for j, t in enumerate((0.0, 0.5, 1.0)):
            if j < 2:
                off = Y * (size * t)
            else:
                off = Y * (size * 0.5) + (Y * math.cos(bend) - Z * math.sin(bend)) * (size * 0.5)
            row = []
            for xx in (-0.5, 0.0, 0.5):
                co = base + off + X * (size * width * xx) - Z * (curve * size * (xx * xx))
                v = self.bm.verts.new(co)
                self.vn.append(normal_fn(co, Z))
                a = attr_fn(co, t)
                self.wind.append(a[:3])
                self.veg.append(a[3:5])
                row.append((v, (u0 + (xx + 0.5) * 0.5, v0 + t * 0.5)))
            rows.append(row)
        for j in range(2):
            for i in range(2):
                q = [rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]]
                f = self.bm.faces.new([x[0] for x in q])
                for lp, x in zip(f.loops, q):
                    lp[self.uvl].uv = x[1]
        self.count += 1

    def to_object(self, name, mat):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.normals_split_custom_set_from_vertices([tuple(n) for n in self.vn])
        write_attrs(me, np.array(self.wind, np.float32), np.array(self.veg, np.float32))
        ob = bpy.data.objects.new(name, me)
        core.link(ob)
        me.materials.append(mat)
        ob["keep_uv"] = True
        return ob


def write_attrs(me, wind, veg):
    for nm in ("_wind", "_veg"):
        if nm in me.attributes:
            me.attributes.remove(me.attributes[nm])
    a = me.attributes.new("_wind", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.ascontiguousarray(wind, np.float32).ravel())
    b = me.attributes.new("_veg", "FLOAT2", "POINT")
    b.data.foreach_set("vector", np.ascontiguousarray(veg, np.float32).ravel())


def set_attrs(ob, fn):
    """fn(coords Nx3 world) -> (wind Nx3, veg Nx2). Writes the attributes on the object's mesh (world coords)."""
    me = ob.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    mw = np.array(ob.matrix_world, np.float32)
    cw = co @ mw[:3, :3].T + mw[:3, 3]
    w, v = fn(cw)
    write_attrs(me, w, v)


# =========================================================================== skeleton (space colonisation)
class Skeleton:
    def __init__(self):
        self.pos = []
        self.parent = []
        self.grow = []          # node may sprout new branches
        self.r = None
        self.children = None

    def add(self, p, parent=-1, grow=True):
        self.pos.append(Vector(p))
        self.parent.append(parent)
        self.grow.append(grow)
        return len(self.pos) - 1

    def chain(self, pts, parent=-1, grow=True):
        idx = parent
        out = []
        for p in pts:
            idx = self.add(p, idx, grow)
            out.append(idx)
        return out

    def colonize(self, attractors, di=0.6, dk=0.17, D=0.11, iters=90, tropism=(0, 0, 0.12), max_nodes=4000,
                 rng=None):
        A = np.array(attractors, np.float64)
        alive = np.ones(len(A), bool)
        trop = np.array(tropism)
        for it in range(iters):
            if not alive.any() or len(self.pos) > max_nodes:
                break
            Nn = np.array([tuple(p) for p in self.pos])
            g = np.array(self.grow)
            Ai = np.where(alive)[0]
            Aa = A[Ai]
            dd = np.linalg.norm(Aa[:, None, :] - Nn[None, :, :], axis=2)
            dd[:, ~g] = 1e9
            near = dd.argmin(axis=1)
            dmin = dd[np.arange(len(Aa)), near]
            sel = dmin < di
            if not sel.any():
                break
            vec = Aa[sel] - Nn[near[sel]]
            vec /= np.linalg.norm(vec, axis=1, keepdims=True) + 1e-9
            acc = np.zeros_like(Nn)
            np.add.at(acc, near[sel], vec)
            grown = np.where(np.linalg.norm(acc, axis=1) > 1e-6)[0]
            new = []
            for n in grown:
                v = acc[n] / (np.linalg.norm(acc[n]) + 1e-9) + trop
                if rng is not None:
                    v = v + np.array([rng.gauss(0, 0.12), rng.gauss(0, 0.12), rng.gauss(0, 0.08)])
                v /= np.linalg.norm(v) + 1e-9
                p = Nn[n] + v * D
                new.append(self.add(Vector(p), int(n), True))
            if not new:
                break
            NP = np.array([tuple(self.pos[i]) for i in new])
            dk2 = np.linalg.norm(A[Ai][:, None, :] - NP[None, :, :], axis=2).min(axis=1)
            alive[Ai[dk2 < dk]] = False
        return self

    def finalize(self, r_tip=0.006, exp=2.4, smooth=2):
        n = len(self.pos)
        self.children = [[] for _ in range(n)]
        for i, p in enumerate(self.parent):
            if p >= 0:
                self.children[p].append(i)
        r = np.zeros(n)
        for i in range(n - 1, -1, -1):        # children always have larger indices than parents
            ch = self.children[i]
            r[i] = r_tip if not ch else sum(r[c] ** exp for c in ch) ** (1.0 / exp)
        self.r = r
        # depth from root along the path (for branch weights) and level-1 branch id (for phase)
        self.depth = np.zeros(n)
        for i in range(n):
            p = self.parent[i]
            if p >= 0:
                self.depth[i] = self.depth[p] + (self.pos[i] - self.pos[p]).length
        for _ in range(smooth):
            newp = list(self.pos)
            for i in range(n):
                p = self.parent[i]
                ch = self.children[i]
                if p >= 0 and len(ch) == 1:
                    newp[i] = self.pos[i] * 0.5 + (self.pos[p] + self.pos[ch[0]]) * 0.25
            self.pos = newp
        return self

    def chains(self, r_min):
        """Polylines (list of node indices) following the thickest child; thinner children start new chains."""
        out = []
        roots = [i for i, p in enumerate(self.parent) if p < 0]
        stack = [(i, None) for i in roots]
        while stack:
            start, from_ = stack.pop()
            ch = [start] if from_ is None else [from_, start]
            cur = start
            while True:
                kids = sorted(self.children[cur], key=lambda c: -self.r[c])
                kids = [k for k in kids if self.r[k] >= r_min]
                if not kids:
                    break
                for k in kids[1:]:
                    stack.append((k, cur))
                cur = kids[0]
                ch.append(cur)
            if len(ch) >= 2:
                out.append(ch)
        return out


def tubes(sk, mat, r_min=0.01, r_scale=1.0, sides_fn=None, name="branch"):
    objs = []
    for ch in sk.chains(r_min):
        pts = [sk.pos[i] for i in ch]
        rad = [max(sk.r[i] * r_scale, 0.0025) for i in ch]
        sides = sides_fn(rad[0]) if sides_fn else (10 if rad[0] > 0.05 else 7 if rad[0] > 0.022 else 5)
        o = geo.tube(name, pts, rad[0], sides, mat=mat, radii=rad, caps=True)
        objs.append(o)
    return objs


def kd(points):
    t = kdtree.KDTree(len(points))
    for i, p in enumerate(points):
        t.insert(p, i)
    t.balance()
    return t


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)
