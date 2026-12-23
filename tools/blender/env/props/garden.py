"""Albanchez, second vegetation batch: church garden, corners full of pots and corner grass (vegetation pass).

Visual reference only (nothing traced, sampled or used as texture): village photos 054 / 057 / 058 (church garden,
rejas with pots on the sill) in tools/world/albanchez/raw/photos/commons_1280px. Shapes and materials are procedural
(own work); the only scans are CC0 ambientCG leaf sets already in the project (LeafSet003 palm leaflets and weed
leaves, LeafSet017 ivy) and the CC0 Poly Haven bark_brown_02 of the palm trunk.

New atlases (each one has its own species name: src/world/foliage.js shares atlas textures per species name):
  garden : 0 palm frond (pinnate, narrowed LeafSet003 leaflets on a rachis), 1 canna leaf, 2 aspidistra leaf
           (procedural blades with parallel veins, own work), 3 ivy trail (LeafSet017)
  tuft   : 0 green grass, 1 dry grass with seed heads, 2 short mixed grass, 3 jaramago (yellow-flowered weed)

Big leaves are multi-segment cards (`_strip`: 4-6 rows, folded along the midrib) instead of the 2-segment kit card,
so a canna or aspidistra leaf still bends smoothly at 1 m.

Props (Blender: z up; pivot "origin" = base centre on the ground / pot base; wall props: wall plane y = 0, plant
toward -y = glTF +Z):
  palm_pot_01        feather palm (pygmy-date-like) in a big terracotta pot
  canna_01           canna (cana de Indias) clump with red flowers, in the ground (garden bed)
  aspidistra_pot_01  aspidistra in a terracotta pot
  agave_pot_01       variegated agave (yellow margins) in a terracotta pot
  reja_ivy_01        window reja (volada) with ivy climbing from a pot on its tray
  pot_cluster_01/02  dense corner of terracotta pots, 1.5 x 0.8 m, back against the wall
  grass_tuft_01/02, grass_joint_01, weed_tuft_01   corner grass (64-110 tris)
"""
import math
import random

import numpy as np
from mathutils import Matrix, Vector

from lib import core, export, geo, kit, mats
from lib import foliage as F
from props import dryland, plants, trees

GOLDEN = math.pi * (3 - math.sqrt(5))
UP = Vector((0, 0, 1))


# =========================================================================== atlas cells
def _blade_mat(name, kind):
    """Procedural big leaf on a unit quad (u across, v along, petiole at v = 0): outline from a width profile, midrib,
    parallel veins (canna: oblique from the midrib to the margin; aspidistra: longitudinal), thin margin line."""
    canna = kind == "canna"

    def coords(nb):
        u, v, _ = nb.sep(nb.uv("UVMap"))
        x = nb.mul(nb.sub(u, 0.5), 2.0)
        return x, nb.math("ABSOLUTE", x), v

    def width(nb, v):
        if canna:       # broad elliptic, acute tip, base narrowing into the sheath
            vv = nb.mr(v, 0.04, 1.0)
            s = nb.math("SINE", nb.mul(nb.math("POWER", vv, 1.2), math.pi))
            tip = nb.sub(1.0, nb.mul(nb.math("POWER", nb.mr(v, 0.6, 1.0), 2.0), 0.35))
            w = nb.mul(nb.mul(nb.math("POWER", nb.maxf(s, 0.0), 0.7), tip), 0.96)
            stub = nb.mul(nb.mr(v, 0.0, 0.08, 1.0, 0.0), 0.1)
        else:           # lanceolate, acuminate tip, long tapering base
            vv = nb.mr(v, 0.06, 1.0)
            s = nb.math("SINE", nb.mul(nb.math("POWER", vv, 1.05), math.pi))
            tip = nb.sub(1.0, nb.mul(nb.math("POWER", nb.mr(v, 0.55, 1.0), 1.5), 0.3))
            w = nb.mul(nb.mul(nb.maxf(s, 0.0), tip), 0.95)
            stub = nb.mul(nb.mr(v, 0.0, 0.12, 1.0, 0.0), 0.09)
        return nb.maxf(w, stub)

    def veins(nb, x, ax, v, w):
        if canna:
            ph = nb.sub(v, nb.mul(ax, 0.42))
            return nb.math("SINE", nb.mul(ph, 2 * math.pi * 46))
        xn = nb.math("DIVIDE", ax, nb.maxf(w, 0.03))
        return nb.math("SINE", nb.mul(xn, math.pi * 13))

    base = (0.065, 0.15, 0.05) if canna else (0.024, 0.068, 0.02)
    rib = (0.17, 0.25, 0.09) if canna else (0.06, 0.12, 0.04)

    def alb(nb):
        x, ax, v = coords(nb)
        w = width(nb, v)
        f = veins(nb, x, ax, v, w)
        nz, _ = nb.noise(scale=7.0, detail=3)
        c = nb.mixc(nb.clamp01(nb.mul(nb.sub(nz, 0.35), 1.4)), base, tuple(k * 0.78 for k in base))
        c = nb.mixc(nb.mul(nb.mr(f, 0.55, 1.0), 0.22), c, tuple(min(1.0, k * 1.35) for k in base))
        c = nb.mixc(nb.mul(nb.mr(ax, 0.04, 0.012), 0.85), c, rib)
        edge = nb.mr(nb.sub(w, ax), 0.022, 0.0)
        if canna:       # thin bronze margin and a lighter base (sheath)
            c = nb.mixc(nb.mul(edge, 0.6), c, (0.2, 0.06, 0.04))
            c = nb.mixc(nb.mul(nb.mr(v, 0.12, 0.0), 0.5), c, (0.16, 0.22, 0.08))
        else:           # a few dry, yellowed tips
            n2, _ = nb.noise(scale=3.0, detail=2)
            c = nb.mixc(nb.mul(nb.mr(v, 0.9, 1.0), nb.mr(n2, 0.48, 0.6)), c, (0.28, 0.2, 0.08))
            c = nb.mixc(nb.mul(edge, 0.35), c, (0.08, 0.13, 0.04))
        return c

    def alpha(nb):
        x, ax, v = coords(nb)
        a = nb.mr(nb.sub(ax, width(nb, v)), 0.012, -0.012)
        return nb.mul(a, nb.mr(v, 1.0, 0.985))

    def normal(nb):
        x, ax, v = coords(nb)
        f = veins(nb, x, ax, v, width(nb, v))
        h = nb.add(nb.mul(nb.mr(f, -1.0, 1.0), 0.25), nb.mul(nb.mr(ax, 0.05, 0.0), 1.0))
        return nb.bump(h, 0.3, 0.0012)

    return F._pass_mat(name, alb, 0.45 if canna else 0.3, alpha, normal, ao_dist=0.03)


def _blade_mesh(cl, mat, origin, S, cup=0.03):
    """Flat leaf quad filling the cell (UV 0..1), slightly convex across so the normal pass gets some shape."""
    bm, uvl, lv, lo = cl._bm(mat)
    rows, cols = 14, 8
    grid = []
    for i in range(rows + 1):
        v = i / rows
        row = []
        for j in range(cols + 1):
            u = j / cols
            x = (u - 0.5) * 2
            co = origin + Vector((x * S * 0.485, v * S * 0.96, S * (cup * (1 - x * x) - 0.01 * v)))
            row.append((bm.verts.new(co), (u, v)))
            lv.append(0.5)
            lo.append(0.0)
        grid.append(row)
    for i in range(rows):
        for j in range(cols):
            q = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
            f = bm.faces.new([x[0] for x in q])
            for lp, x in zip(f.loops, q):
                lp[uvl].uv = x[1]


def cell_blade(cl, rng, origin, S, sp, m):
    _blade_mesh(cl, m[sp["mat"]], origin, S)


def cell_frond(cl, rng, origin, S, sp, m):
    """Feather-palm frond seen from above: rachis bottom -> top, pairs of narrow leaflets angled forward. Drawn wide
    (the card squashes it to ~0.42 of its length), so leaflets fill the cell."""
    sheet = sp["sheet"]
    rach = [origin + Vector((0.012 * S * math.sin(t * 3.0), t * S * 0.965, 0.008 * t)) for t in
            [i / 10 for i in range(11)]]
    cl.twig(m["twig"], rach, 0.0065 * S / 0.5, 0.0018, sides=5)
    n = sp.get("pairs", 28)
    for k in range(n):
        t = 0.1 + 0.88 * (k + rng.uniform(0.0, 0.45)) / n
        fi = t * 10
        i0 = min(int(fi), 9)
        p = rach[i0].lerp(rach[i0 + 1], fi - i0)
        tang = (rach[i0 + 1] - rach[i0]).normalized()
        prof = math.sin(math.pi * min(1.0, 0.1 + 0.9 * (t - 0.1) / 0.9)) ** 0.55
        for sgn in (-1, 1):
            ang = math.radians(rng.uniform(50, 62)) * sgn
            d = Matrix.Rotation(-ang, 3, "Z") @ tang
            L = S * sp.get("leaflet", 0.44) * prof * rng.uniform(0.88, 1.05)
            if abs(d.x) > 1e-3:
                L = min(L, (S * 0.485 - abs(p.x - origin.x)) / abs(d.x))
            if d.y > 1e-3:
                L = min(L, (origin.y + S * 0.975 - p.y) / d.y)
            if L < S * 0.03:
                continue
            old = 1.0 if rng.random() < sp.get("old", 0.04) else 0.0
            cl.leaf(m["leaf"], sheet, F._pick(rng, sp["leaves"]), p + Vector((0, 0, 0.0015 * (k % 3))), d, UP, L,
                    fold=0.3, curl=rng.uniform(0.02, 0.1), lvar=rng.random(), lold=old, width=0.24)


def cell_ivy(cl, rng, origin, S, sp, m):
    F.cell_trail(cl, rng, origin, S, sp, dict(leaf=m["ivy"], twig=m["ivy_twig"]))


def cell_tgrass(cl, rng, origin, S, sp, m):
    """Fine grass fanning from the bottom centre (flat thin blades); a share of straw ones; optional seed heads."""
    dry = sp.get("dry", 0.1)
    for k in range(sp.get("blades", 30)):
        a = math.radians(rng.uniform(-30, 30))
        L = S * rng.uniform(*sp.get("len", (0.45, 0.95)))
        curl = rng.uniform(-0.55, 0.55)
        p = origin + Vector((rng.uniform(-0.05, 0.05) * S, 0.0, 0.0008 * k))
        pts = [p.copy()]
        for j in range(1, 7):
            t = j / 6
            ang = a * (1 + 0.6 * t) + curl * t * t
            p = p + Vector((math.sin(ang), math.cos(ang), 0.0)) * (L / 6)
            if not F._inside(p, origin, S, 0.004):
                break
            pts.append(p.copy())
        if len(pts) < 3:
            continue
        u = rng.random()
        mat = m["dry"] if u < dry else m["blade2"] if u < dry + 0.35 else m["blade"]
        r0 = sp.get("blade_r", 0.003) * rng.uniform(0.75, 1.15)
        cl.twig(mat, pts, r0, r0 * 0.3, sides=4)
    for _ in range(sp.get("heads", 0)):       # culm + spikelets (brome-like)
        a = math.radians(rng.uniform(-14, 14))
        L = S * rng.uniform(0.8, 0.95)
        p0 = origin + Vector((rng.uniform(-0.02, 0.02) * S, 0.0, 0.03))
        d = Vector((math.sin(a), math.cos(a), 0.0))
        cl.twig(m["dry"], [p0, p0 + d * L * 0.5, p0 + d * L], 0.0016, 0.001, sides=4)
        for j in range(9):
            t = 0.68 + 0.3 * j / 8
            q = p0 + d * L * t
            sgn = 1 if j % 2 == 0 else -1
            dd = Matrix.Rotation(math.radians(sgn * rng.uniform(18, 34)), 3, "Z") @ d
            ls = S * rng.uniform(0.06, 0.09)
            tip = q + dd * ls
            if F._inside(tip, origin, S, 0.003):
                cl.twig(m["seed"], [q, q + dd * ls * 0.5, tip], 0.0022, 0.0009, sides=4)


def cell_tweed(cl, rng, origin, S, sp, m):
    """Jaramago-like weed: basal leaves + thin branched stems with small 4-petalled yellow flowers and thin pods."""
    sheet = sp["sheet"]
    for k in range(6):
        a = math.radians(-72 + 144 * (k + rng.uniform(0.2, 0.8)) / 6)
        d = Vector((math.sin(a), math.cos(a), 0.0))
        cl.leaf(m["leaf"], sheet, F._pick(rng, sp["leaves"]), origin + Vector((0, S * 0.02, 0.0)), d, UP,
                S * rng.uniform(0.24, 0.36), fold=0.25, curl=0.1, lvar=rng.random(), width=0.55)
    for k in range(sp.get("stems", 4)):
        a = math.radians(-22 + 44 * (k + rng.uniform(0.2, 0.8)) / sp.get("stems", 4))
        L = S * rng.uniform(0.62, 0.92)
        pts = [origin + Vector((math.sin(a * (0.4 + 0.6 * t)) * L * t, math.cos(a * (0.4 + 0.6 * t)) * L * t, 0.01))
               for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        pts = [p for p in pts if F._inside(p, origin, S, 0.01)]
        if len(pts) < 3:
            continue
        cl.twig(m["twig"], pts, 0.0017, 0.0011, sides=4)
        tip = pts[-1]
        d = (pts[-1] - pts[-2]).normalized()
        heads = [tip]
        for j in range(rng.randint(1, 2)):         # short side branchlets with their own flower
            q = pts[-2].lerp(pts[-1], rng.uniform(0.2, 0.7))
            dd = Matrix.Rotation(math.radians(rng.choice((-1, 1)) * rng.uniform(25, 45)), 3, "Z") @ d
            e = q + dd * S * rng.uniform(0.08, 0.14)
            if F._inside(e, origin, S, 0.02):
                cl.twig(m["twig"], [q, e], 0.0012, 0.0009, sides=3)
                heads.append(e)
        for h in heads:
            r = S * 0.045
            a0 = rng.uniform(0, math.tau)
            for j in range(4):
                aa = a0 + math.tau * j / 4
                cl.petal_quad(m["petal"], h + Vector((0, 0, 0.004 + 0.0005 * j)), Vector((math.cos(aa), math.sin(aa), 0)),
                              UP, r, r * 0.8, cup=0.12)
            cl.ball(m["center"], h + Vector((0, 0, 0.006)), r * 0.22, squash=0.8)
        for j in range(3):                          # thin pods (siliques) below the flowers
            t = rng.uniform(0.45, 0.8)
            i0 = min(int(t * (len(pts) - 1)), len(pts) - 2)
            q = pts[i0].lerp(pts[i0 + 1], t * (len(pts) - 1) - i0)
            dd = Matrix.Rotation(math.radians(rng.choice((-1, 1)) * rng.uniform(20, 35)), 3, "Z") @ d
            e = q + dd * S * rng.uniform(0.1, 0.15)
            if F._inside(e, origin, S, 0.01):
                cl.twig(m["pod"], [q, q.lerp(e, 0.5), e], 0.0014, 0.0009, sides=3)


F.CELL_FN.update(g_frond=cell_frond, g_blade=cell_blade, g_ivy=cell_ivy, t_grass=cell_tgrass, t_weed=cell_tweed)


def garden_spec():
    sp_p = F.Sheet("LeafSet003", "bottom")
    sp_i = F.Sheet("LeafSet017", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_garden_palm", sp_p, grade=(0.05, 1.4, 0.64), old_grade=(-0.04, 0.8, 0.8)),
                    twig=F.flat_mat("atl_garden_rachis", (0.17, 0.2, 0.08), rough=0.6, noise=0.12),
                    canna=_blade_mat("atl_garden_canna", "canna"),
                    aspid=_blade_mat("atl_garden_aspid", "aspidistra"),
                    ivy=F.leaf_mat("atl_garden_ivy", sp_i, grade=(0.01, 1.12, 0.44), old_grade=(-0.02, 0.9, 0.66)),
                    ivy_twig=F.flat_mat("atl_garden_ivytwig", (0.15, 0.12, 0.07), rough=0.8))
    return dict(version=3, cell=0.5, seed=611, mats=m,
                cells=[dict(kind="g_frond", sheet=sp_p, leaves=[(0, 1.0), (1, 1.0), (2, 1.0), (3, 1.0)], pairs=28),
                       dict(kind="g_blade", mat="canna"),
                       dict(kind="g_blade", mat="aspid"),
                       dict(kind="g_ivy", sheet=sp_i, leaves=[(0, 1.0), (1, 1.0), (2, 1.0), (3, 1.0)],
                            old_leaves=[(4, 1.0), (5, 1.0)], old=0.05, leaf_len=(0.085, 0.11), n=7)])


def tuft_spec():
    sheet = F.Sheet("LeafSet003", "bottom")

    def m():
        return dict(blade=F.flat_mat("atl_tuft_blade", (0.11, 0.19, 0.045), rough=0.7, noise=0.3, scale=50.0),
                    blade2=F.flat_mat("atl_tuft_blade2", (0.2, 0.25, 0.08), rough=0.75, noise=0.3, scale=50.0),
                    dry=F.flat_mat("atl_tuft_dry", (0.55, 0.46, 0.29), rough=0.85, noise=0.3, scale=40.0),
                    seed=F.flat_mat("atl_tuft_seed", (0.6, 0.5, 0.32), rough=0.85, noise=0.35, scale=70.0),
                    leaf=F.leaf_mat("atl_tuft_leaf", sheet, grade=(0.06, 1.35, 0.55), old_grade=(0.09, 0.8, 0.8)),
                    twig=F.flat_mat("atl_tuft_stem", (0.13, 0.19, 0.06), rough=0.7),
                    pod=F.flat_mat("atl_tuft_pod", (0.2, 0.24, 0.08), rough=0.7),
                    petal=F.petal_mat("atl_tuft_petal", (0.86, 0.66, 0.03), center=(0.75, 0.55, 0.05)),
                    center=F.flat_mat("atl_tuft_center", (0.55, 0.45, 0.05), rough=0.6))
    return dict(version=1, cell=0.25, seed=621, mats=m,
                common=dict(sheet=sheet, leaves=[(1, 1.0), (2, 1.0), (3, 0.6), (0, 0.4)]),
                cells=[dict(kind="t_grass", blades=36, dry=0.06),
                       dict(kind="t_grass", blades=26, dry=0.78, heads=4, len=(0.4, 0.8)),
                       dict(kind="t_grass", blades=42, dry=0.32, len=(0.3, 0.78)),
                       dict(kind="t_weed", stems=4)])


plants.SPECS.update(garden=garden_spec, tuft=tuft_spec)


# =========================================================================== multi-segment cards
def _strip(cb, pts, X, N, width, cell, nfn, afn, cols=2, fold=0.0):
    """Card along `pts` (base -> tip) mapped to one atlas cell (u across, v along by arc length). X[i] across,
    N[i] card normal; cols=2 adds a centre line and `fold` lifts the edges by fold * half-width along N (V section).
    nfn(co, N, t) -> normal; afn(co, t) -> (main, branch, flutter, phase, ao)."""
    u0, v0 = F.cell_uv(cell)
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + (pts[i] - pts[i - 1]).length)
    Lt = max(acc[-1], 1e-6)
    xs = (-0.5, 0.0, 0.5) if cols == 2 else (-0.5, 0.5)
    rows = []
    for i, p in enumerate(pts):
        t = acc[i] / Lt
        row = []
        for xx in xs:
            co = p + X[i] * (width * xx) + N[i] * (fold * width * abs(xx))
            v = cb.bm.verts.new(co)
            cb.vn.append(nfn(co, N[i], t))
            a = afn(co, t)
            cb.wind.append(a[:3])
            cb.veg.append(a[3:5])
            row.append((v, (u0 + (xx + 0.5) * 0.5, v0 + t * 0.5)))
        rows.append(row)
    for i in range(len(pts) - 1):
        for j in range(len(xs) - 1):
            q = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
            f = cb.bm.faces.new([x[0] for x in q])
            for lp, x in zip(f.loops, q):
                lp[cb.uvl].uv = x[1]
    cb.count += 1


def _arc(p0, out, el, droop, L, segs, side_bow=0.0, side=None):
    """Points of a leaf / frond spine leaving p0 toward azimuth `out` at elevation el, bending down by droop."""
    pts = [p0.copy()]
    p = p0.copy()
    for i in range(segs):
        s = (i + 0.5) / segs
        e = el - droop * s ** 1.3
        d = out * math.cos(e) + UP * math.sin(e)
        if side is not None and side_bow:
            d = (d + side * side_bow * (s - 0.5)).normalized()
        p = p + d * (L / segs)
        pts.append(p.copy())
    return pts


def _frames(pts, out, roll=0.0):
    """Across (X) and normal (N) vectors along a spine: X horizontal-ish, twisted by `roll` toward the tip."""
    X0 = UP.cross(out).normalized() if out.length > 1e-6 else Vector((0, 1, 0))
    Xs, Ns = [], []
    for i in range(len(pts)):
        T = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        X = Matrix.Rotation(roll * i / max(1, len(pts) - 1), 3, T) @ X0
        X = (X - T * X.dot(T)).normalized()
        Xs.append(X)
        Ns.append(T.cross(X).normalized())
    return Xs, Ns


def _leaf_nfn(c, up_bias=0.6, k_out=0.35):
    """Bent normal of a big leaf: its own normal turned to the outside of the plant, blended with the radial."""
    def nfn(co, N, t):
        g = co - c
        g = Vector((g.x, g.y, 0.0))
        g = (g.normalized() if g.length > 1e-4 else Vector((1, 0, 0))) + UP * up_bias
        g.normalize()
        zz = N if N.dot(g) >= 0 else -N
        return (zz * (1 - k_out) + g * k_out).normalized()
    return nfn


# =========================================================================== solid helpers
def _pot(name, r, h, mat, segs=20):
    """Terracotta pot (plants._pot profile) with a segment count for small pots; returns (pot, soil, soil_z)."""
    k = r / 0.152
    prof = [(0.0, 0.0), (0.10 * k, 0.0), (0.104 * k, 0.01), (0.135 * k, h * 0.833), (0.15 * k, h * 0.854),
            (0.152 * k, h * 0.98), (0.142 * k, h), (0.132 * k, h * 0.896), (0.125 * k, h * 0.896)]
    pot = geo.lathe(name + "_pot", prof, segs=segs, smooth_angle=40)
    soil = geo.cylinder(name + "_soil", 0.127 * k, 0.01, max(8, segs * 2 // 3), loc=(0, 0, h * 0.854))
    core.set_material(pot, mat)
    core.set_material(soil, trees._soil_mat())
    pot["texel_weight"] = 1.0
    soil["texel_weight"] = 0.4
    return pot, soil, h * 0.86


def _place(objs, x, y, z=0.0):
    for o in objs:
        o.location = (o.location.x + x, o.location.y + y, o.location.z + z)
        core.apply_transform(o)
    return objs


def _static(objs, ao=0.6):
    for o in objs:
        plants._attrs_static(o, ao=ao)
    return objs


def _sway(objs, z0, H, amp=0.3):
    for o in objs:
        core.apply_transform(o)

        def fn(co):
            h = np.clip((co[:, 2] - z0) / max(0.05, H), 0, 1)
            w = np.stack([h ** 1.5 * amp, h * 0.3, np.zeros(len(co))], 1).astype(np.float32)
            v = np.stack([np.full(len(co), 0.5), 0.45 + 0.4 * h], 1).astype(np.float32)
            return w, v
        F.set_attrs(o, fn)
    return objs


def _attr_node(nb, name):
    return nb.node("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]


def _fat_leaf(L, W, T, az, el, droop, r0, z0, ring=6, nseg=4):
    """Thick succulent blade (agave / echeveria): returns verts, faces, across value (|cos|) and along value."""
    out = Vector((math.cos(az), math.sin(az), 0))
    side = Vector((-math.sin(az), math.cos(az), 0))
    p = out * r0 + Vector((0, 0, z0))
    spine = []
    for i in range(nseg + 1):
        t = i / nseg
        e_t = el - droop * t * t
        spine.append((p.copy(), e_t))
        p = p + (out * math.cos(e_t) + UP * math.sin(e_t)) * (L / nseg)
    V, Fc, E, A = [], [], [], []
    for i, (sp, e_t) in enumerate(spine):
        t = i / nseg
        fwd = out * math.cos(e_t) + UP * math.sin(e_t)
        up = side.cross(fwd).normalized()
        w = W * (1 - t) ** 0.7 * (0.7 + 0.3 * min(1.0, t * 5)) + 0.002
        th = T * (1 - 0.8 * t) + 0.002
        for j in range(ring):
            a = math.tau * j / ring
            y = math.sin(a) * th if math.sin(a) < 0 else -0.45 * math.sin(a) * th
            V.append(sp + side * (math.cos(a) * w) + up * y)
            E.append(abs(math.cos(a)))
            A.append(t)
    for i in range(nseg):
        for j in range(ring):
            a0 = i * ring + j
            a1 = i * ring + (j + 1) % ring
            Fc.append((a0, a0 + ring, a1 + ring, a1))
    tip_dir = (out * math.cos(el - droop) + UP * math.sin(el - droop)).normalized()
    V.append(spine[-1][0] + tip_dir * 0.006)
    E.append(0.6)
    A.append(1.0)
    last = nseg * ring
    for j in range(ring):
        Fc.append((last + (j + 1) % ring, last + j, len(V) - 1))
    return V, Fc, E, A, V[-1], tip_dir


def _rosette(rng, name, mat, c, n, L, W, T, el=(12, 75), droop=(35, 8), ring=6, nseg=4, r0=0.01, spines=None):
    """Succulent rosette at c (agave in pot / echeveria); attributes 'edge' (margins) and 'lt' (along the leaf)."""
    import bpy
    V, Fc, E, A, extra = [], [], [], [], []
    for k in range(n):
        t = k / max(1, n - 1)
        az = GOLDEN * k + rng.uniform(-0.15, 0.15)
        Lk = L[1] - (L[1] - L[0]) * t ** 1.3
        e = math.radians(el[0] + (el[1] - el[0]) * t ** 0.8 + rng.uniform(-5, 5))
        d = math.radians(droop[0] + (droop[1] - droop[0]) * t + rng.uniform(0, 6))
        vv, ff, ee, aa, tip, tdir = _fat_leaf(Lk, W * (0.8 + 0.2 * (1 - t)), T, az, e, d, r0, 0.004, ring, nseg)
        o = len(V)
        V += [v + c for v in vv]
        Fc += [tuple(i + o for i in f) for f in ff]
        E += ee
        A += aa
        if spines is not None:
            s = geo.cylinder(name + "_spine", 0.004, 0.025, 3, caps=False)
            s.matrix_world = Matrix.Translation(tip + c + tdir * 0.008) @ dryland._orient(
                tdir, UP if abs(tdir.z) < 0.9 else Vector((1, 0, 0))).to_4x4()
            core.set_material(s, spines)
            s["texel_weight"] = 0.1
            extra.append(s)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], Fc)
    me.update()
    for nm, vals in (("edge", E), ("lt", A)):
        at = me.attributes.new(nm, "FLOAT", "POINT")
        at.data.foreach_set("value", vals)
    ob = bpy.data.objects.new(name, me)
    core.link(ob)
    core.set_material(ob, mat)
    for p in me.polygons:
        p.use_smooth = True
    ob["texel_weight"] = 1.0
    return [ob] + extra


def _succulent_mat(name):
    def blush(nb, st):     # echeveria: pinkish leaf tips and margins
        m = nb.mul(nb.mr(_attr_node(nb, "lt"), 0.55, 1.0), 0.75)
        mats._apply(nb, st, nb.maxf(m, nb.mul(nb.mr(_attr_node(nb, "edge"), 0.8, 1.0), 0.4)), (0.5, 0.25, 0.24),
                    0.5, 0.0, 0.0)
    return mats.smart(name + "_succ", (0.3, 0.42, 0.38), 0.45, 0.0, var=0.1, var_scale=12.0, micro=0.0004,
                      micro_scale=80, layers=[mats.custom(blush), mats.dust(amount=0.25)])


def _agave_var_mat(name):
    def margin(nb, st):    # Agave americana 'Marginata': yellow margins, blue-green centre
        m = nb.mr(_attr_node(nb, "edge"), 0.74, 0.9)
        mats._apply(nb, st, m, (0.62, 0.53, 0.2), 0.6, 0.0, 0.0)

    def dryness(nb, st):
        nz, _ = nb.noise(scale=5.0, detail=4)
        m = nb.mul(nb.mr(_attr_node(nb, "lt"), 0.82, 1.0), nb.mr(nz, 0.35, 0.6))
        mats._apply(nb, st, m, (0.4, 0.33, 0.2), 0.85, 0.0, 0.0)
    return mats.smart(name + "_agave", (0.2, 0.3, 0.27), 0.5, 0.0, var=0.12, var_scale=3.0, micro=0.0006,
                      micro_scale=50, layers=[mats.custom(margin), mats.custom(dryness), mats.dust(amount=0.3),
                                              mats.dirt(amount=0.4, dist=0.03)])


def _succulent(rng, name, mat, x, y, z, R=0.07):
    return _place(_rosette(rng, name, mat, Vector((0, 0, 0)), rng.randint(11, 14), (R * 0.45, R * 0.95), R * 0.42,
                           R * 0.15, el=(8, 70), droop=(18, 0), ring=4, nseg=2, r0=0.004), x, y, z)


def _green_mat(name, col=(0.1, 0.17, 0.06), rough=0.6):
    return mats.smart(name, col, rough, 0.0, var=0.15, var_scale=20.0,
                      layers=[mats.dirt(amount=0.4, dist=0.02, color=(0.07, 0.06, 0.04))])


# =========================================================================== plants (shared by the props and clusters)
def _front(az, arc):
    """arc: keep the azimuth in the front half (toward -y Blender, away from the wall at the back)."""
    if not arc:
        return az
    f = (az % math.tau) / math.tau
    return -math.pi / 2 + (f - 0.5) * (math.pi - 0.6)


def _palm_plan(rng, cfg):
    plan = []
    n = cfg["fronds"]
    for k in range(n):
        t = k / max(1, n - 1)          # 0 = young (upright) .. 1 = old (low, drooping)
        plan.append(dict(az=_front(GOLDEN * k * 1.7 + rng.uniform(-0.25, 0.25), cfg.get("arc")),
                         el=math.radians(78 - 60 * t + rng.uniform(-6, 6)),
                         droop=math.radians(18 + 66 * t + rng.uniform(-8, 8)),
                         L=cfg["L"] * (0.55 + 0.45 * t ** 0.5) * rng.uniform(0.9, 1.05),
                         roll=math.radians(rng.uniform(-18, 18)), ph=rng.random(), t=t))
    return plan


def _palm(rng, name, mat, wood, base, cfg, plan, lod=0):
    """Feather palm on a short fibrous trunk standing at `base` (soil surface)."""
    solids = []
    H, r = cfg["trunk"], cfg["trunk_r"]
    if lod == 0:
        pts = [base + Vector((0.01 * math.sin(t * 4), 0.008 * math.cos(t * 3), -0.03 + t * (H + 0.03)))
               for t in (0.0, 0.33, 0.66, 1.0)]
        tr = geo.tube(name + "_trunk", pts, r, 8, mat=wood, radii=[r * 1.15, r, r * 0.95, r * 0.9], caps=True)
        tr["texel_weight"] = 0.8
        solids.append(tr)
    top = base + Vector((0, 0, H))
    cb = F.Cards()
    segs = 6 if lod == 0 else 3
    use = plan if lod == 0 else [p for i, p in enumerate(plan) if i % 3 != 1]
    nfn = _leaf_nfn(top, up_bias=0.9, k_out=0.45)
    Htot = H + cfg["L"]
    for f in use:
        out = Vector((math.cos(f["az"]), math.sin(f["az"]), 0))
        pts = _arc(top + out * r * 0.5 - UP * 0.02 * f["t"], out, f["el"], f["droop"], f["L"], segs)
        X, N = _frames(pts, out, f["roll"])

        def afn(co, t, f=f):
            h = max(0.0, (co.z - base.z) / Htot)
            return (min(1.0, h) ** 1.5 * 0.3, 0.25 + 0.6 * t, 0.3 + 0.7 * t, f["ph"],
                    0.5 + 0.45 * min(1.0, t * 1.4) * (0.75 + 0.25 * (1 - f["t"])))
        _strip(cb, pts, X, N, f["L"] * cfg.get("w", 0.42), 0, nfn, afn, cols=2 if lod == 0 else 1,
               fold=0.38 if lod == 0 else 0.0)
    return solids, cb.to_object(name + ("_fronds" if lod == 0 else "_LOD1_fronds"), mat)


def _aspid_plan(rng, cfg):
    plan = []
    for k in range(cfg["leaves"]):
        t = rng.random()
        a = GOLDEN * k * 2.0 + rng.uniform(-0.3, 0.3)
        rr = cfg["clump"] * math.sqrt(rng.random())
        a = _front(a, cfg.get("arc"))
        plan.append(dict(az=a, off=Vector((math.cos(a + 0.7) * rr, math.sin(a + 0.7) * rr, 0)),
                         el=math.radians(rng.uniform(62, 84)), droop=math.radians(rng.uniform(25, 70) * (0.6 + 0.6 * t)),
                         Lp=cfg["petiole"] * rng.uniform(0.7, 1.15), Lb=cfg["blade"] * rng.uniform(0.8, 1.1),
                         roll=math.radians(rng.uniform(-25, 25)), ph=rng.random()))
    return plan


def _aspidistra(rng, name, mat, m_pet, base, cfg, plan, lod=0):
    """Aspidistra: dark glossy blades on long petioles straight from the soil, arching out."""
    solids = []
    cb = F.Cards()
    nfn = _leaf_nfn(base, up_bias=0.7, k_out=0.3)
    Htot = cfg["petiole"] + cfg["blade"]
    for f in plan:
        out = Vector((math.cos(f["az"]), math.sin(f["az"]), 0))
        p0 = base + f["off"] - UP * 0.015
        e0 = f["el"]
        p1 = p0 + (out * math.cos(e0) + UP * math.sin(e0)) * f["Lp"]
        if lod == 0:
            mid = p0.lerp(p1, 0.5) + out * 0.006
            o = geo.tube(name + "_pet", [p0, mid, p1], 0.0042, 4, mat=m_pet, radii=[0.0048, 0.004, 0.0034], caps=False)
            o["texel_weight"] = 0.2
            solids.append(o)
        pts = _arc(p1, out, e0 - math.radians(6), f["droop"], f["Lb"], 5 if lod == 0 else 2)
        X, N = _frames(pts, out, f["roll"])

        def afn(co, t, f=f):
            h = max(0.0, (co.z - base.z) / Htot)
            return (min(1.0, h) ** 1.5 * 0.2, 0.3 + 0.5 * t, 0.2 + 0.6 * t, f["ph"], 0.5 + 0.45 * min(1.0, h * 1.3))
        _strip(cb, pts, X, N, f["Lb"] * cfg.get("w", 0.26), 2, nfn, afn, cols=2 if lod == 0 else 1,
               fold=0.16 if lod == 0 else 0.0)
    return solids, cb.to_object(name + ("_blades" if lod == 0 else "_LOD1_blades"), mat)


def _canna_plan(rng, cfg):
    stems = []
    n = cfg["stems"]
    for k in range(n):
        a = rng.uniform(0, math.tau)
        rr = cfg["clump"] * math.sqrt(rng.random())
        H = cfg["H"] * rng.uniform(0.62, 1.0) if k else cfg["H"]
        lean = Vector((math.cos(a), math.sin(a), 0)) * math.sin(math.radians(rng.uniform(3, 11)))
        leaves = []
        nl = rng.randint(5, 7)
        az = rng.uniform(0, math.tau)
        for j in range(nl):
            z = 0.04 + 0.8 * (j + rng.uniform(0.0, 0.3)) / nl
            az += math.pi + rng.uniform(-0.6, 0.6)
            leaves.append(dict(z=z, az=_front(az, cfg.get("arc")), el=math.radians(rng.uniform(55, 80)),
                               droop=math.radians(rng.uniform(15, 42)),
                               L=cfg["leaf"] * (1.0 - 0.3 * z) * rng.uniform(0.88, 1.08),
                               roll=math.radians(rng.uniform(-30, 30)), ph=rng.random()))
        stems.append(dict(p=Vector((math.cos(a) * rr, math.sin(a) * rr, 0)), lean=lean, H=H, leaves=leaves,
                          flower=k < cfg["flowers"]))
    return stems


def _canna_petals(rng, name, mat, spikes):
    """Solid red petals (3 broad staminodes + 1 lip per flower) along each spike; attribute 'pv' = base -> tip."""
    import bpy
    V, Fc, P = [], [], []
    for (p0, d) in spikes:
        for f in range(rng.randint(2, 3)):         # a loose head of 2-3 big open flowers at the top
            fa = rng.uniform(0, math.tau)
            c = p0 + d * (0.05 + 0.06 * f) + Vector((math.cos(fa), math.sin(fa), 0)) * 0.035
            a0 = rng.uniform(0, math.tau)
            for j in range(5):
                a = a0 + math.tau * j / 5 + rng.uniform(-0.35, 0.35)
                out = Vector((math.cos(a), math.sin(a), 0))
                # 3 staminodes flare out and up, one sideways, the lip hangs: a ragged open flower, not a fan of flags
                lift = (rng.uniform(0.15, 0.6), rng.uniform(0.15, 0.6), rng.uniform(0.1, 0.45), -0.1, -0.65)[j]
                pd = (out * 0.85 + UP * lift).normalized()
                side = UP.cross(out).normalized()
                L = rng.uniform(0.075, 0.1) * (0.8 if j == 4 else 1.0)
                W = L * rng.uniform(0.5, 0.62)
                nrm = pd.cross(side).normalized()
                ph = rng.uniform(0, math.tau)
                base_i = len(V)
                for i, (t, wk) in enumerate(((0.0, 0.3), (0.35, 0.85), (0.7, 1.0), (1.0, 0.55))):   # obovate, round tip
                    for s in (-1.0, 0.0, 1.0):
                        w = W * wk * 0.5
                        V.append(c + pd * (L * t) + side * (s * w) - UP * (0.18 * L * t * t) +
                                 nrm * (0.3 * W * (s * s) * (0.4 + t) - 0.2 * L * t * t +
                                        0.1 * W * math.sin(6.0 * t + s * 2.5 + ph) * t))
                        P.append(t)
                for i in range(3):
                    for s in range(2):
                        a_ = base_i + i * 3 + s
                        Fc.append((a_, a_ + 1, a_ + 4, a_ + 3))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], Fc)
    me.update()
    at = me.attributes.new("pv", "FLOAT", "POINT")
    at.data.foreach_set("value", P)
    ob = bpy.data.objects.new(name, me)
    core.link(ob)
    core.set_material(ob, mat)
    for p in me.polygons:
        p.use_smooth = True
    ob["texel_weight"] = 0.7
    return ob


def _canna_flower_mat(name):
    def throat(nb, st):
        nz, _ = nb.noise(scale=90.0, detail=2)
        m = nb.mul(nb.mr(_attr_node(nb, "pv"), 0.35, 0.0), nb.mr(nz, 0.35, 0.6))
        mats._apply(nb, st, m, (0.85, 0.42, 0.04), 0.5, 0.0, 0.0)
    return mats.smart(name + "_flower", (0.58, 0.03, 0.02), 0.5, 0.0, var=0.12, var_scale=40.0,
                      layers=[mats.custom(throat)])


def _canna(rng, name, mat, m_stem, m_fl, base, cfg, plan, lod=0):
    solids = []
    spikes = []
    cb = F.Cards()
    nfn = _leaf_nfn(base, up_bias=0.5, k_out=0.3)
    for st in plan:
        p0 = base + st["p"] - UP * 0.03
        top = p0 + (UP + st["lean"]).normalized() * (st["H"] + 0.03)
        if lod == 0:
            pts = [p0.lerp(top, t) for t in (0.0, 0.35, 0.7, 1.0)]
            o = geo.tube(name + "_stem", pts, 0.013, 6, mat=m_stem, radii=[0.015, 0.012, 0.01, 0.007], caps=True)
            o["texel_weight"] = 0.4
            solids.append(o)
            if st["flower"]:
                d = (top - p0).normalized()
                spk = [top, top + d * 0.09, top + d * 0.18]
                o2 = geo.tube(name + "_spike", spk, 0.006, 5, mat=m_stem, radii=[0.006, 0.005, 0.003], caps=True)
                o2["texel_weight"] = 0.2
                solids.append(o2)
                spikes.append((top, d))
        for lf in st["leaves"]:
            q = p0.lerp(top, lf["z"])
            out = Vector((math.cos(lf["az"]), math.sin(lf["az"]), 0))
            pts = _arc(q + out * 0.01, out, lf["el"], lf["droop"], lf["L"], 5 if lod == 0 else 2)
            X, N = _frames(pts, out, lf["roll"])

            def afn(co, t, lf=lf, H=st["H"]):
                h = max(0.0, (co.z - base.z) / (H + 0.2))
                return (min(1.0, h) ** 1.5 * 0.35, 0.3 + 0.5 * t, 0.2 + 0.6 * t, lf["ph"],
                        0.45 + 0.5 * min(1.0, h * 1.2))
            _strip(cb, pts, X, N, lf["L"] * cfg.get("w", 0.38), 1, nfn, afn, cols=2 if lod == 0 else 1,
                   fold=0.12 if lod == 0 else 0.0)
    if lod == 0 and spikes:
        solids.append(_canna_petals(rng, name + "_petals", m_fl, spikes))
    return solids, cb.to_object(name + ("_leaves" if lod == 0 else "_LOD1_leaves"), mat)


def _geranium_pot(rng, name, m_leaf, terra, x, y, r=0.15, h=0.24, n=30, heads=5, lod=0):
    """plants.pot_geraniums_01 recipe at (x, y): pot + mound of leaf cards + umbels (geranium atlas)."""
    cfg = dict(a=r * 1.13, b=r * 1.13, H=0.2 * r / 0.15, e=2.2, zc=0.02, inner=0.3, head=0.13)
    zs = h * 0.86
    if lod == 0:
        pot, soil, zs = _pot(name, r, h, terra, segs=18)
        solids = _static(_place([pot, soil], x, y))
        cards = plants.mound(rng, name + "_cards", m_leaf, cfg, [0, 1], n, (0.14, 0.19), z0=zs, amp=0.15)
        fl = plants.flower_heads(rng, name + "_fl", m_leaf, cfg, heads, z0=zs)
        return solids, _place([cards, fl], x, y)
    c2 = plants.mound(rng, name + "_LOD1_cards", m_leaf, cfg, [0, 1], max(8, n * 2 // 5), (0.2, 0.26), z0=zs, amp=0.15)
    f2 = plants.flower_heads(rng, name + "_LOD1_fl", m_leaf, cfg, max(2, heads * 2 // 3), crossed=False, z0=zs)
    return [], _place([c2, f2], x, y)


def _gitanilla_pot(rng, name, m_leaf, terra, x, y, z, r=0.14, h=0.22, lod=0):
    cfg = dict(a=r * 0.93, b=r * 0.93, H=0.12, e=2.2, zc=0.02, inner=0.3, head=0.1)
    zs = h * 0.86
    if lod == 0:
        pot, soil, zs = _pot(name, r, h, terra, segs=18)
        solids = _static(_place([pot, soil], x, y, z))
        top = plants.mound(rng, name + "_cards", m_leaf, cfg, [0, 1], 14, (0.12, 0.16), z0=zs, amp=0.12)
        tr = plants.trailing(rng, name + "_trail", m_leaf, 11, r, zs, front=1.2, length=(0.22, 0.36))
        fl = plants.flower_heads(rng, name + "_fl", m_leaf, cfg, 4, z0=zs)
        return solids, _place([top, tr, fl], x, y, z)
    t2 = plants.trailing(rng, name + "_LOD1_trail", m_leaf, 7, r, zs, front=1.2, card=(0.16, 0.22),
                         length=(0.22, 0.36))
    return [], _place([t2], x, y, z)


# =========================================================================== standalone pot plants
PALM = dict(fronds=18, L=0.9, w=0.5, trunk=0.34, trunk_r=0.055)
ASPID = dict(leaves=20, clump=0.08, petiole=0.2, blade=0.42, w=0.26)
CANNA = dict(stems=6, clump=0.15, H=1.05, leaf=0.56, w=0.42, flowers=4)


def _palm_wood(name):
    return mats.smart(name + "_palmwood", (0.2, 0.15, 0.1), 0.92, 0.0, tex="bark_brown_02", tex_mode="tint",
                      tex_scale=4.0, tex_contrast=1.3, bump_tex=1.0, var=0.2, var_scale=10.0,
                      layers=[mats.dirt(amount=0.5, dist=0.03, color=(0.07, 0.05, 0.03))])


def _standard(*a, **k):
    """kit.standard after a view-layer sync: after the atlas render removes its objects, view_layer.objects can hold
    stale (None) bases until something updates it, and bake.smart_project iterates it."""
    import bpy
    bpy.context.view_layer.update()
    return kit.standard(*a, **k)


def _lod1_solid(baked, name, ratio):
    lo = core.duplicate(baked, name)
    core.decimate(lo, ratio)
    core.apply_modifiers(lo)
    return lo


def _finish_lod1(name, lo, cards):
    from lib import bake as _b
    for c in cards:
        _b.strip_uv(c, keep=("UVMap",))
    return core.join([lo] + list(cards), name + "_LOD1")


@kit.prop("palm_pot_01", surface="concrete", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=14, margin=1.15)]))
def palm_pot_01():
    name = "palm_pot_01"
    rng = random.Random(701)
    m_leaf = plants.species_material(name, "garden")     # first: the atlas render must not see the pot
    terra = plants._terracotta(name)
    pot, soil, zs = _pot(name, 0.22, 0.4, terra, segs=24)
    _static([pot, soil])
    plan = _palm_plan(rng, PALM)
    sol, fronds = _palm(rng, name, m_leaf, _palm_wood(name), Vector((0, 0, zs)), PALM, plan)
    _sway(sol, zs, PALM["trunk"] + 0.4, amp=0.05)
    col = export.col_boxes([((0, 0, 0.2), (0.44, 0.44, 0.4))])

    def lod1(baked, ex):
        _, c2 = _palm(random.Random(1), name, m_leaf, None, Vector((0, 0, zs)), PALM, plan, lod=1)
        return _finish_lod1(name, _lod1_solid(baked, name + "_LOD1_pot", 0.35), [c2])

    root = _standard(name, [pot, soil] + sol, 512, "concrete", "vegetation", col=col, groups={},
                        extra_parts=[fronds], pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=20, wind=1, foliage="garden"), bake_kw=dict(ao_dist=0.1))
    return {"root": root, "collider": "box", "attributes": True,
            "notes": "Small feather palm (pygmy-date-like) in a big terracotta pot (dia 0.44 m, 0.4 m): 18 arching "
                     "fronds of ~0.9 m (multi-segment cards, V-folded) on a short fibrous trunk; ~1.3 m tall, ~1.7 m "
                     "wide. Church garden, patios, pot corners. Pivot = pot base centre. Box collider = the pot."}


@kit.prop("aspidistra_pot_01", surface="concrete", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=16, margin=1.2)]))
def aspidistra_pot_01():
    name = "aspidistra_pot_01"
    rng = random.Random(711)
    m_leaf = plants.species_material(name, "garden")
    terra = plants._terracotta(name)
    pot, soil, zs = _pot(name, 0.19, 0.32, terra, segs=22)
    _static([pot, soil])
    plan = _aspid_plan(rng, ASPID)
    m_pet = _green_mat(name + "_petiole", (0.06, 0.12, 0.035), 0.45)
    sol, blades = _aspidistra(rng, name, m_leaf, m_pet, Vector((0, 0, zs)), ASPID, plan)
    _sway(sol, zs, 0.25, amp=0.1)

    def lod1(baked, ex):
        _, c2 = _aspidistra(random.Random(1), name, m_leaf, m_pet, Vector((0, 0, zs)), ASPID, plan, lod=1)
        return _finish_lod1(name, _lod1_solid(baked, name + "_LOD1_pot", 0.35), [c2])

    root = _standard(name, [pot, soil] + sol, 512, "concrete", "vegetation", col=None, groups={},
                        extra_parts=[blades], pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=16, wind=1, foliage="garden"), bake_kw=dict(ao_dist=0.08))
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Aspidistra (cast-iron plant) in a terracotta pot (dia 0.38 m): 20 dark glossy blades ~0.42 m on "
                     "petioles straight from the soil, arching out; ~0.85 m tall, ~0.8 m wide. Shady corners, church "
                     "garden, doorsteps. Pivot = pot base centre. No collider."}


@kit.prop("canna_01", surface="grass", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=12, margin=1.15)]))
def canna_01():
    name = "canna_01"
    rng = random.Random(721)
    m_leaf = plants.species_material(name, "garden")
    m_stem = _green_mat(name + "_stem", (0.09, 0.15, 0.05), 0.55)
    m_fl = _canna_flower_mat(name)
    plan = _canna_plan(rng, CANNA)
    sol, leaves = _canna(rng, name, m_leaf, m_stem, m_fl, Vector((0, 0, 0)), CANNA, plan)
    _sway(sol, 0.0, CANNA["H"] + 0.2, amp=0.35)
    mound = geo.sphere(name + "_soil", 1.0, 10, 4, mat=trees._soil_mat(), squash=1.0)
    mound.scale = (0.24, 0.24, 0.035)
    mound["texel_weight"] = 0.5
    _static([mound], ao=0.5)

    def lod1(baked, ex):
        _, c2 = _canna(random.Random(1), name, m_leaf, m_stem, m_fl, Vector((0, 0, 0)), CANNA, plan, lod=1)
        return _finish_lod1(name, _lod1_solid(baked, name + "_LOD1_stems", 0.3), [c2])

    root = _standard(name, sol + [mound], 512, "grass", "vegetation", col=None, groups={},
                        extra_parts=[leaves], pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=20, wind=1, foliage="garden"), bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Canna (cana de Indias) clump in the ground: 6 stems ~1.05 m (~1.3 m with the flowers), "
                     "big paddle leaves (multi-segment cards), 4 spikes of red flowers (solid petals); ~0.9 m wide. "
                     "Garden beds (church garden, railing edges). Pivot = clump centre on the soil. No collider."}


@kit.prop("agave_pot_01", surface="concrete", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=18, margin=1.2)]))
def agave_pot_01():
    name = "agave_pot_01"
    rng = random.Random(731)
    terra = plants._terracotta(name)
    pot, soil, zs = _pot(name, 0.2, 0.34, terra, segs=24)
    _static([pot, soil])
    spine = mats.smart(name + "_spine", (0.12, 0.08, 0.05), 0.5, 0.0, var=0.1)
    ros = _rosette(rng, name + "_rosette", _agave_var_mat(name), Vector((0, 0, zs)), 19, (0.18, 0.46), 0.075, 0.03,
                   el=(14, 78), droop=(38, 6), ring=6, nseg=5, r0=0.02, spines=spine)
    _static(ros, ao=0.8)
    col = export.col_boxes([((0, 0, 0.17), (0.4, 0.4, 0.34))])
    root = _standard(name, [pot, soil] + ros, 512, "concrete", "vegetation", col=col, groups={},
                        pivot="origin", lod1_ratio=0.35, extras=dict(lod_dist=16, wind=0),
                        bake_kw=dict(ao_dist=0.1))
    return {"root": root, "collider": "box", "attributes": True,
            "notes": "Variegated agave (yellow-margined Agave americana) in a terracotta pot (dia 0.4 m, 0.34 m): "
                     "rigid solid rosette ~0.9 m wide, ~0.57 m tall in all, with terminal spines. Church garden, "
                     "doorsteps, pot corners. Pivot = pot base centre. Box collider = the pot."}


# =========================================================================== reja with ivy
REJA = dict(W=1.04, H=1.34, d=0.13)


def _reja(name):
    W, H, d = REJA["W"], REJA["H"], REJA["d"]
    # black paint on wrought iron (painted_metal's edge wear / rust masks cover a 14 mm bar entirely: it came out
    # rust-tan); thin dirt and dust only
    iron = mats.smart(name + "_iron", (0.03, 0.03, 0.032), 0.42, 0.0, var=0.12, var_scale=8.0, micro=0.0003,
                      micro_scale=120.0, layers=[mats.dirt(amount=0.35, dist=0.02, color=(0.09, 0.08, 0.07)),
                                                 mats.dust(amount=0.15)])
    y = -d
    P = []

    def bx(size, loc):
        o = geo.box(name + "_bar", size, loc=loc, mat=iron)
        o["texel_weight"] = 0.6
        P.append(o)
    for z in (0.015, H - 0.015):                                    # frame (flat bar, faces the street)
        bx((W, 0.008, 0.03), (0, y, z))
    for x in (-W / 2 + 0.015, W / 2 - 0.015):
        bx((0.03, 0.008, H), (x, y, H / 2))
    for z in (H * 0.36, H * 0.71):                                  # two flat cross bars
        bx((W, 0.006, 0.026), (0, y, z))
    nv = 7
    for i in range(1, nv + 1):                                      # square vertical bars
        bx((0.014, 0.014, H - 0.02), (-W / 2 + W * i / (nv + 1), y, H / 2))
    for x in (-W / 2 + 0.015, W / 2 - 0.015):                       # arms to the wall (4 anchors)
        for z in (0.015, H - 0.015):
            bx((0.02, d, 0.008), (x, -d / 2, z))
    for x in (-W / 4, 0.0, W / 4):                                  # tray for the pots
        bx((0.02, d, 0.006), (x, -d / 2, 0.006))
    bx((W, 0.02, 0.006), (0, -d * 0.45, 0.006))
    return P


def _ivy_paths(rng):
    """Ivy strands from the pot on the tray: up the bars, along the cross bars, over the top and hanging."""
    W, H, d = REJA["W"], REJA["H"], REJA["d"]
    y = -d
    x0 = -0.3
    zs = 0.13
    paths = [
        [(x0, -0.07, zs), (x0 + 0.03, y, 0.3), (x0 + 0.06, y, H * 0.36), (0.05, y, H * 0.37), (0.36, y, H * 0.35)],
        [(x0, -0.07, zs), (x0 - 0.03, y, 0.5), (x0 - 0.02, y, H * 0.71), (x0 + 0.1, y, H - 0.04), (0.2, y, H - 0.02),
         (0.42, y, H - 0.03), (0.47, y - 0.05, H - 0.2)],
        [(x0, -0.07, zs), (x0 - 0.06, y, 0.6), (-0.46, y, H * 0.71), (-0.5, y - 0.03, H * 0.6), (-0.52, y - 0.05, 0.55)],
        [(x0, -0.07, zs), (x0 + 0.04, y - 0.04, zs + 0.05), (x0 + 0.08, y - 0.06, 0.0), (x0 + 0.1, y - 0.07, -0.28)],
        [(x0, -0.07, zs), (x0 + 0.02, y, H * 0.5), (x0 + 0.12, y, H * 0.71), (0.15, y, H * 0.72), (0.3, y, 0.92)],
    ]
    out = []
    for path in paths:
        pts = []
        cps = [Vector(p) for p in path]
        for a, b in zip(cps, cps[1:]):
            n = max(2, int((b - a).length / 0.06))
            for i in range(n):
                t = i / n
                q = a.lerp(b, t)
                pts.append(q)
        pts.append(cps[-1])
        res = []
        for i, q in enumerate(pts):          # weave in front of / behind the bars, small noise
            if abs(q.y - y) < 0.02:
                q = q + Vector((0, 0.013 * math.sin(q.x * math.pi / 0.13 + q.z * 9.0), 0))
            res.append(q + Vector((rng.gauss(0, 0.006), rng.gauss(0, 0.003), rng.gauss(0, 0.006))))
        out.append(res)
    return out


@kit.prop("reja_ivy_01", surface="metal", category="vegetation",
          render=dict(kind="wall", floor="cobble", views=[dict(az=235, elev=10, margin=1.25)]))
def reja_ivy_01():
    name = "reja_ivy_01"
    rng = random.Random(741)
    m_leaf = plants.species_material(name, "garden")
    iron = _reja(name)
    _static(iron, ao=0.7)
    terra = plants._terracotta(name)
    pot, soil, zs = _pot(name, 0.075, 0.13, terra, segs=14)
    pots = _static(_place([pot, soil], -0.3, -0.07, 0.012))
    pot2, soil2, zs2 = _pot(name + "_b", 0.07, 0.12, terra, segs=14)
    pots += _static(_place([pot2, soil2], 0.3, -0.07, 0.012))
    succ = _static(_succulent(rng, name + "_succ", _succulent_mat(name), 0.3, -0.07, 0.012 + zs2, R=0.07), ao=0.8)
    m_stem = mats.smart(name + "_ivystem", (0.14, 0.11, 0.07), 0.8, 0.0, var=0.2, var_scale=30.0)
    paths = _ivy_paths(rng)
    stems = []
    for k, pts in enumerate(paths):
        n = len(pts)
        o = geo.tube(name + "_ivy", pts, 0.003, 3, mat=m_stem, radii=[0.0032 - 0.0016 * i / (n - 1) for i in range(n)],
                     caps=False)
        o["texel_weight"] = 0.1
        stems.append(o)
    for o in stems:
        core.apply_transform(o)
        F.set_attrs(o, lambda co: (np.stack([np.full(len(co), 0.03), np.clip(-co[:, 1] - 0.1, 0, 0.3),
                                             np.zeros(len(co))], 1).astype(np.float32),
                                   np.stack([np.full(len(co), 0.5), np.full(len(co), 0.6)], 1).astype(np.float32)))

    def cards(rr, n_skip, size):
        cb = F.Cards()
        for k, pts in enumerate(paths):
            acc = 0.0
            ph = rr.random()
            for j in range(1, len(pts)):
                seg = pts[j] - pts[j - 1]
                acc += seg.length
                if acc < size[0] * 0.55 * n_skip:
                    continue
                acc = 0.0
                Y = seg.normalized()
                Y = (Matrix.Rotation(math.radians(rr.uniform(-28, 28)), 3, Vector((0, 1, 0))) @ Y).normalized()
                Z = Vector((0, -1, 0))
                Z = (Z - Y * Z.dot(Y))
                Z = Z.normalized() if Z.length > 1e-3 else Y.orthogonal().normalized()
                Z = Matrix.Rotation(math.radians(rr.uniform(-38, 38)), 3, Y) @ Z
                s = rr.uniform(*size)
                tj = j / (len(pts) - 1)

                def nfn(co, Zc):
                    g = Vector((0, -0.85, 0.45)).normalized()
                    zz = Zc if Zc.dot(g) >= 0 else -Zc
                    return (g * 0.6 + zz * 0.4).normalized()

                def afn(co, t, tj=tj, ph=ph):
                    return (0.03, 0.15 + 0.35 * tj, 0.3 + 0.6 * t, ph, 0.55 + 0.4 * min(1.0, tj * 1.5))
                cb.card(pts[j - 1] + Vector((0, -0.012, 0)), Y, Z, s, 3, nfn, afn, bend=math.radians(rr.uniform(-5, 20)),
                        curve=0.08)
        return cb

    leaves = cards(rng, 1, (0.22, 0.3)).to_object(name + "_leaves", m_leaf)
    W, H, d = REJA["W"], REJA["H"], REJA["d"]
    col = export.col_boxes([((0, -d / 2, H / 2), (W, d, H))])

    def lod1(baked, ex):
        c2 = cards(random.Random(5), 2, (0.3, 0.4)).to_object(name + "_LOD1_leaves", m_leaf)
        return _finish_lod1(name, _lod1_solid(baked, name + "_LOD1_iron", 0.55), [c2])

    root = _standard(name, iron + pots + succ + stems, 512, "metal", "vegetation", col=col, groups={},
                        extra_parts=[leaves], pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=18, wind=1, foliage="garden"), bake_kw=dict(ao_dist=0.08))
    return {"root": root, "collider": "box", "attributes": True,
            "notes": "Black wrought-iron window reja (volada: 1.04 x 1.34 m, 0.13 m off the wall, 4 wall anchors, "
                     "pot tray) with ivy climbing from a small terracotta pot on the tray, along the cross bars and "
                     "over the top (one strand hangs ~0.3 m below the tray), plus a pot with a succulent. For a "
                     "0.9 x 1.2 m window hole. Pivot = bottom centre of the reja on the wall plane (wall = local z 0, "
                     "reja toward +Z): put it at the sill height of the window. Box collider."}


# =========================================================================== pot clusters (1.5 x 0.8 m corner)
def _cluster(name, seed, layout):
    """Builds every pot of `layout` (list of dicts kind/x/y[/z/r/h]) in a 1.5 x 0.8 m footprint against the wall
    (back y = 0, front y = -0.8 Blender = glTF +Z)."""
    rng = random.Random(seed)
    kinds = {e["kind"] for e in layout}
    m_gar = plants.species_material(name + "_g", "garden") if kinds & {"aspid", "palm", "canna"} else None
    m_ger = plants.species_material(name + "_ger", "geranium") if "geranium" in kinds else None
    m_git = plants.species_material(name + "_git", "gitanilla") if "gitanilla" in kinds else None
    terra = [plants._terracotta(name + "_t1"),
             mats.smart(name + "_t2", (0.6, 0.31, 0.19), 0.85, 0.0, var=0.14, micro=0.0015, micro_scale=90,
                        layers=[mats.streaks(color=(0.32, 0.22, 0.15), amount=0.45, top=0.24, top_fade=0.5),
                                mats.dirt(amount=0.7, dist=0.03), mats.grime(height=0.1, amount=0.7)])]
    blue = dryland._blue_pot(name)
    m_succ = _succulent_mat(name)
    m_agv = _agave_var_mat(name)
    m_pet = _green_mat(name + "_petiole", (0.06, 0.12, 0.035), 0.45)
    m_stem = _green_mat(name + "_cstem", (0.09, 0.15, 0.05), 0.55)
    m_fl = _canna_flower_mat(name)
    wood = _palm_wood(name)
    solids, cards, later = [], [], []
    for i, e in enumerate(layout):
        k, x, y, z = e["kind"], e["x"], e["y"], e.get("z", 0.0)
        nm = f"{name}_{i}"
        mat = blue if e.get("blue") else terra[i % 2]
        r, h = e.get("r", 0.15), e.get("h", 0.24)
        if k == "geranium":
            s, c = _geranium_pot(rng, nm, m_ger, mat, x, y, r, h, n=e.get("n", 28), heads=e.get("heads", 5))
            for o in c:
                o.location.z += z
                core.apply_transform(o)
            _place(s, 0, 0, z)
            solids += s
            cards += c
            later.append((k, e, nm))
            continue
        if k == "gitanilla":
            s, c = _gitanilla_pot(rng, nm, m_git, mat, x, y, z, r, h)
            solids += s
            cards += c
            later.append((k, e, nm))
            continue
        if k == "stand":            # upturned pot used as a stand
            pot, soil, _ = _pot(nm, r, h, mat, segs=16)
            core.delete(soil)
            pot.rotation_euler = (math.pi, 0, 0)
            pot.location = (0, 0, h)
            core.apply_transform(pot)
            solids += _static(_place([pot], x, y, z), ao=0.5)
            continue
        pot, soil, zs = _pot(nm, r, h, mat, segs=e.get("segs", 18))
        solids += _static(_place([pot, soil], x, y, z))
        b = Vector((x, y, z + zs))
        if k == "succ":
            solids += _static(_succulent(rng, nm + "_succ", m_succ, x, y, z + zs, R=r * 0.95), ao=0.8)
        elif k == "agave":
            ros = _rosette(rng, nm + "_agave", m_agv, b, e.get("n", 15), (r * 0.9, r * 2.1), r * 0.36, r * 0.14,
                           el=(14, 78), droop=(36, 6), ring=6, nseg=3, r0=0.012)
            solids += _static(ros, ao=0.8)
        elif k == "aspid":
            cfg = dict(ASPID, leaves=e.get("n", 12), blade=e.get("blade", 0.36), petiole=e.get("pet", 0.16),
                       arc=y > -0.32)
            plan = _aspid_plan(rng, cfg)
            s, c = _aspidistra(rng, nm, m_gar, m_pet, b, cfg, plan)
            solids += _sway(s, b.z, 0.2, amp=0.08)
            cards.append(c)
            later.append((k, dict(e, cfg=cfg, plan=plan, b=b), nm))
        elif k == "palm":
            cfg = dict(PALM, fronds=e.get("n", 9), L=e.get("L", 0.6), trunk=0.12, trunk_r=0.04, arc=y > -0.32)
            plan = _palm_plan(rng, cfg)
            s, c = _palm(rng, nm, m_gar, wood, b, cfg, plan)
            solids += _sway(s, b.z, 0.5, amp=0.04)
            cards.append(c)
            later.append((k, dict(e, cfg=cfg, plan=plan, b=b), nm))
        elif k == "canna":
            cfg = dict(CANNA, stems=e.get("n", 4), H=e.get("H", 0.9), leaf=0.36, clump=r * 0.5, flowers=3,
                       arc=y > -0.32)
            plan = _canna_plan(rng, cfg)
            s, c = _canna(rng, nm, m_gar, m_stem, m_fl, b, cfg, plan)
            solids += _sway(s, b.z, cfg["H"] + 0.2, amp=0.3)
            cards.append(c)
            later.append((k, dict(e, cfg=cfg, plan=plan, b=b), nm))
        # "empty": pot with soil only
    return dict(solids=solids, cards=cards, later=later, m_gar=m_gar, m_ger=m_ger, m_git=m_git,
                m_pet=m_pet, m_stem=m_stem, m_fl=m_fl)


def _cluster_lod1(name, st):
    rr = random.Random(9)
    out = []
    for k, e, nm in st["later"]:
        if k == "geranium":
            _, c = _geranium_pot(rr, nm, st["m_ger"], None, e["x"], e["y"], e.get("r", 0.15), e.get("h", 0.24),
                                 n=e.get("n", 28), heads=e.get("heads", 5), lod=1)
            for o in c:
                o.location.z += e.get("z", 0.0)
                core.apply_transform(o)
            out += c
        elif k == "gitanilla":
            out += _gitanilla_pot(rr, nm, st["m_git"], None, e["x"], e["y"], e.get("z", 0.0), e.get("r", 0.14),
                                  e.get("h", 0.22), lod=1)[1]
        elif k == "aspid":
            out.append(_aspidistra(rr, nm, st["m_gar"], st["m_pet"], e["b"], e["cfg"], e["plan"], lod=1)[1])
        elif k == "palm":
            out.append(_palm(rr, nm, st["m_gar"], None, e["b"], e["cfg"], e["plan"], lod=1)[1])
        elif k == "canna":
            out.append(_canna(rr, nm, st["m_gar"], st["m_stem"], st["m_fl"], e["b"], e["cfg"], e["plan"], lod=1)[1])
    return out


CLUSTERS = {
    "pot_cluster_01": (761, "geranium", [
        dict(kind="aspid", x=-0.48, y=-0.22, r=0.19, h=0.32, n=12),
        dict(kind="palm", x=0.38, y=-0.26, r=0.18, h=0.32, n=10, L=0.56, segs=20),
        dict(kind="geranium", x=-0.02, y=-0.17, r=0.14, h=0.4, n=26, heads=5),
        dict(kind="geranium", x=-0.17, y=-0.47, r=0.15, h=0.24, n=28, heads=5),
        dict(kind="geranium", x=0.2, y=-0.5, r=0.13, h=0.22, n=22, heads=4),
        dict(kind="succ", x=-0.58, y=-0.6, r=0.08, h=0.13, segs=14),
        dict(kind="succ", x=-0.4, y=-0.68, r=0.07, h=0.12, segs=14, blue=True),
        dict(kind="succ", x=0.5, y=-0.62, r=0.085, h=0.14, segs=14),
        dict(kind="empty", x=0.64, y=-0.7, r=0.07, h=0.12, segs=12),
        dict(kind="agave", x=0.0, y=-0.7, r=0.1, h=0.16, n=13, segs=16),
    ]),
    "pot_cluster_02": (771, "gitanilla", [
        dict(kind="canna", x=-0.44, y=-0.25, r=0.23, h=0.38, n=4, H=0.95, segs=22),
        dict(kind="aspid", x=0.42, y=-0.22, r=0.18, h=0.3, n=11),
        dict(kind="stand", x=0.02, y=-0.24, r=0.12, h=0.2, segs=16),
        dict(kind="gitanilla", x=0.02, y=-0.24, z=0.2, r=0.13, h=0.2),
        dict(kind="agave", x=0.36, y=-0.6, r=0.13, h=0.2, n=15, segs=18),
        dict(kind="succ", x=-0.12, y=-0.6, r=0.08, h=0.13, segs=14, blue=True),
        dict(kind="succ", x=0.07, y=-0.66, r=0.07, h=0.12, segs=14),
        dict(kind="succ", x=-0.6, y=-0.64, r=0.075, h=0.12, segs=14),
        dict(kind="empty", x=0.62, y=-0.66, r=0.08, h=0.13, segs=12),
        dict(kind="succ", x=-0.33, y=-0.7, r=0.065, h=0.11, segs=12),
    ]),
}


def _make_cluster(pid, seed, primary, layout):
    @kit.prop(pid, surface="concrete", category="vegetation",
              render=dict(kind="wall", floor="cobble", views=[dict(az=215, elev=20, margin=1.2)]))
    def _fn():
        st = _cluster(pid, seed, layout)
        col = export.col_boxes([((0, -0.4, 0.17), (1.5, 0.8, 0.34))])

        def lod1(baked, ex):
            return _finish_lod1(pid, _lod1_solid(baked, pid + "_LOD1_pots", 0.3), _cluster_lod1(pid, st))

        root = _standard(pid, st["solids"], 1024, "concrete", "vegetation", col=col, groups={},
                            extra_parts=st["cards"], pivot="origin", lod1=lod1,
                            extras=dict(lod_dist=18, wind=1, foliage="garden"), bake_kw=dict(ao_dist=0.1))
        kinds = ", ".join(sorted({e["kind"] for e in layout}))
        return {"root": root, "collider": "box", "attributes": True,
                "notes": f"Dense corner of {len(layout)} terracotta (and one blue) pots, 1.5 x 0.8 m ({kinds}): reuses "
                         f"the kit's {primary} pot plants and the garden atlas (aspidistra / palm / canna) plus solid "
                         f"succulents and small variegated agaves. Pivot = back centre on the ground, wall plane = "
                         f"local z 0, pots toward +Z (same yaw rule as the wall climbers). Box collider 1.5 x 0.8 x "
                         f"0.34 m."}
    _fn.__name__ = pid
    return _fn


for _pid, (_seed, _prim, _lay) in CLUSTERS.items():
    _make_cluster(_pid, _seed, _prim, _lay)


# =========================================================================== corner grass
TUFTS = {
    "grass_tuft_01": dict(seed=781, n=8, R=0.16, card=(0.1, 0.14), cells=[0, 0, 2], tilt=(5, 38),
                          desc="Green grass tuft ~0.15 m tall, ~0.23 m wide (wall feet, step edges, damp corners)"),
    "grass_tuft_02": dict(seed=782, n=13, R=0.24, card=(0.17, 0.26), cells=[1, 1, 2, 0], tilt=(4, 32),
                          desc="Dry grass tuft with seed heads ~0.26 m tall, ~0.32 m wide (sunny wall feet, verges)"),
    "grass_joint_01": dict(seed=783, n=9, R=0.06, line=0.4, card=(0.05, 0.085), cells=[2, 2, 0, 1], tilt=(10, 45),
                           desc="Line of short mixed grass ~0.08 m tall along 0.4 m (cobble joints, step and wall "
                                "edges; long axis X)"),
    "weed_tuft_01": dict(seed=784, n=9, R=0.15, card=(0.12, 0.2), cells=[3, 3, 3, 0], tilt=(4, 30),
                         desc="Jaramago-like weed with small yellow flowers ~0.2 m tall (wall feet, cracks, "
                              "abandoned corners)"),
}


def _disc(name, rx, ry, mat):
    """Six-triangle soil fan under the foot of the blades, just below the ground (the bake needs one solid part;
    it must not read as a slab on the paving)."""
    import bpy
    V = [(0.0, 0.0, -0.002)] + [(math.cos(a) * rx, math.sin(a) * ry, -0.005) for a in
                              [math.tau * i / 6 + 0.3 for i in range(6)]]
    Fc = [(0, 1 + i, 1 + (i + 1) % 6) for i in range(6)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], Fc)
    me.update()
    ob = bpy.data.objects.new(name, me)
    core.link(ob)
    core.set_material(ob, mat)
    ob["texel_weight"] = 1.0
    return ob


def build_tuft(name, cfg):
    rng = random.Random(cfg["seed"])
    m_leaf = plants.species_material(name, "tuft")
    R = cfg["R"]
    H = cfg["card"][1]
    line = cfg.get("line")

    def make(rr, n, scale, nm):
        cb = F.Cards()
        c = Vector((0, 0, -0.3 * H))
        for k in range(n):
            if line:
                x = (k + rr.uniform(0.15, 0.85)) / n * line - line / 2
                side = 1 if k % 2 == 0 else -1
                out = Vector((rr.uniform(-0.35, 0.35), side, 0)).normalized()
                base = Vector((x, rr.uniform(-0.01, 0.01), -0.004))
            else:
                a = GOLDEN * k + rr.uniform(-0.3, 0.3)
                out = Vector((math.cos(a), math.sin(a), 0))
                base = out * rr.uniform(0.0, R * 0.3) + Vector((0, 0, -0.004))
            tilt = math.radians(rr.uniform(*cfg["tilt"]))
            Y = (UP * math.cos(tilt) + out * math.sin(tilt)).normalized()
            Z0 = out - Y * out.dot(Y)
            Z0 = Z0.normalized() if Z0.length > 1e-3 else Y.orthogonal().normalized()
            Z = Matrix.Rotation(math.radians(rr.uniform(-65, 65)), 3, Y) @ Z0
            s = rr.uniform(*cfg["card"]) * scale
            ph = rr.random()

            # rounded-tuft normals from a centre under the tuft; along a joint each card gets its own centre
            # (one centre for a 40 cm line turned every normal sideways: the cards went black in the engine)
            cc = Vector((base.x, 0.0, c.z)) if line else c

            def nfn(co, Zc, c=cc):
                g = co - c
                g = Vector((g.x / max(R, 0.05), g.y / max(R, 0.05), g.z / H))
                g = g.normalized() if g.length > 1e-4 else UP
                zz = Zc if Zc.dot(g) >= 0 else -Zc
                return (g * 0.65 + zz * 0.35).normalized()

            def afn(co, t, ph=ph):
                h = max(0.0, co.z / H)
                return (min(1.0, h) ** 1.5 * 0.4, 0.25 + 0.5 * t, 0.5 * t, ph, 0.45 + 0.55 * min(1.0, h * 1.3))
            cb.card(base, Y, Z, s, rr.choice(cfg["cells"]), nfn, afn, bend=math.radians(rr.uniform(8, 32)),
                    curve=0.08)
        return cb.to_object(nm, m_leaf)

    cards = make(rng, cfg["n"], 1.0, name + "_cards")
    soil = mats.smart(name + "_dirt", (0.16, 0.135, 0.1), 0.97, 0.0, var=0.3, var_scale=30.0,
                      layers=[mats.dirt(amount=0.5, dist=0.02, color=(0.07, 0.06, 0.04))])
    disc = _disc(name + "_soil", (line / 2 - 0.03) if line else R * 0.2, 0.012 if line else R * 0.2, soil)
    _static([disc], ao=0.5)

    def lod1(baked, ex):
        c2 = make(random.Random(cfg["seed"] + 7), max(2, cfg["n"] // 2), 1.25, name + "_LOD1_cards")
        lo = core.duplicate(baked, name + "_LOD1_soil")
        return _finish_lod1(name, lo, [c2])

    return _standard(name, [disc], 256, "grass", "vegetation", col=None, groups={}, extra_parts=[cards],
                        pivot="origin", lod1=lod1, extras=dict(lod_dist=10, wind=1, foliage="tuft"),
                        bake_kw=dict(ao_dist=0.04, samples_ao=24))


def _make_tuft(pid, cfg):
    @kit.prop(pid, surface="grass", category="vegetation",
              render=dict(floor="cobble", views=[dict(az=215, elev=22, margin=1.5)]))
    def _fn():
        root = build_tuft(pid, cfg)
        return {"root": root, "collider": None, "attributes": True,
                "notes": f"{cfg['desc']}. {cfg['n']} alpha cards (tuft atlas) + a 6-tri dirt fan hidden under the blades; meant to be "
                         f"scattered by the hundred (instanced, LOD1 at 10 m, culled at 70 m by props.js TINY_CULL). "
                         f"Pivot = centre on the ground. No collider."}
    _fn.__name__ = pid
    return _fn


for _pid, _cfg in TUFTS.items():
    _make_tuft(_pid, _cfg)
