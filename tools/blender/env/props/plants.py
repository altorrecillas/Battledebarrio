"""Planter shrubs and balcony pot plants (vegetation pass).

Shrubs are *plant only*: they sit on the soil of the map's own planters (src: tools/world/blender/lvl/props.py
planter()), pivot "origin" = centre of the footprint at the soil surface (y = 0). Footprint names are the map's
planter sizes in metres (X by Z, glTF axes): 16x16, 22x12, 24x12, 10x10, 08x08, 05x15 and the 0.45 m patio pots.

Species (all leaves are scanned CC0 ambientCG leaf sets, see lib/foliage.py):
  pittosporum (Pittosporum tobira, LeafSet022 leaves in whorls) - big planters
  boxwood     (Buxus, LeafSet002 sprigs)                       - clipped ball / low hedge
  geranium    (Pelargonium zonale, LeafSet025 + red umbels)    - patio pots, balcony pot
  gitanilla   (Pelargonium peltatum, LeafSet029 + pink umbels) - trailing balcony pot
  basil       (Ocimum basilicum, LeafSet022 small + bright)   - doorstep pot (pot_basil_01), clipped ball
"""
import math
import random

import numpy as np
from mathutils import Matrix, Vector

from lib import core, geo, kit, mats
from lib import foliage as F
from props import trees

TWIG = (0.075, 0.07, 0.04)


# =========================================================================== atlases
def pittosporum_spec():
    sheet = F.Sheet("LeafSet022", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_pitto_leaf", sheet, grade=(0.035, 1.12, 0.42), old_grade=(0.0, 0.9, 0.7)),
                    twig=F.flat_mat("atl_pitto_twig", TWIG, rough=0.8))
    return dict(version=3, cell=0.42, seed=77, mats=m,
                common=dict(sheet=sheet, leaves=[(1, 1), (2, 1), (4, 1), (5, 1)], old_leaves=[(0, 1), (3, 1)],
                            old=0.03, leaf_len=(0.07, 0.1)),
                cells=[dict(kind="whorl", tips=4, whorl=(7, 10)), dict(kind="whorl", tips=3, whorl=(8, 11)),
                       dict(kind="whorl", tips=5, leaf_len=(0.06, 0.085)), dict(kind="whorl", tips=4, whorl=(6, 9))])


def boxwood_spec():
    sheet = F.Sheet("LeafSet002", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_box_leaf", sheet, grade=(0.03, 1.1, 0.5)),
                    twig=F.flat_mat("atl_box_twig", TWIG, rough=0.8))
    allv = [(i, 1.0) for i in range(6)]
    return dict(version=3, cell=0.3, seed=78, mats=m,
                common=dict(sheet=sheet, leaves=allv, leaf_len=(0.17, 0.23)),
                cells=[dict(kind="sprays", n=11), dict(kind="sprays", n=12), dict(kind="sprays", n=10),
                       dict(kind="sprays", n=13, leaf_len=(0.14, 0.2))])


def _umbel_mats(prefix, sheet, petal, grade):
    def m():
        return dict(leaf=F.leaf_mat(prefix + "_leaf", sheet, grade=grade, old_grade=(-0.03, 0.9, 0.7)),
                    twig=F.flat_mat(prefix + "_twig", (0.08, 0.14, 0.04), rough=0.7),
                    petal=F.petal_mat(prefix + "_petal", petal),
                    petal_flat=F.flat_mat(prefix + "_bud", tuple(c * 0.8 for c in petal), rough=0.6, noise=0.1),
                    center=F.flat_mat(prefix + "_center", (0.75, 0.62, 0.25), rough=0.6))
    return m


def geranium_spec():
    sheet = F.Sheet("LeafSet025", "center")
    return dict(version=2, cell=0.34, seed=79,
                mats=_umbel_mats("atl_geranium", sheet, (0.72, 0.012, 0.016), (0.0, 1.0, 0.62)),
                common=dict(sheet=sheet, leaves=[(i, 1.0) for i in range(9)], leaf_len=(0.075, 0.1),
                            florets=15, umbel_r=0.3, petal=0.11, buds=0.12),
                cells=[dict(kind="palmate", n=6), dict(kind="palmate", n=7, leaf_len=(0.065, 0.09)),
                       dict(kind="umbel"), dict(kind="umbel", florets=12, buds=0.35)])


def gitanilla_spec():
    sheet = F.Sheet("LeafSet029", "left")
    return dict(version=2, cell=0.3, seed=80,
                mats=_umbel_mats("atl_gitanilla", sheet, (0.82, 0.16, 0.36), (0.0, 0.95, 0.66)),
                common=dict(sheet=sheet, leaves=[(i, 1.0) for i in range(7)], old_leaves=[(7, 1.0), (8, 1.0)],
                            old=0.04, leaf_len=(0.05, 0.068), florets=9, umbel_r=0.26, petal=0.13, buds=0.1),
                cells=[dict(kind="trail", n=7), dict(kind="trail", n=8, flowers=True),
                       dict(kind="umbel"), dict(kind="umbel", florets=7, buds=0.3)])


def basil_spec():
    """Albahaca de maceta (Ocimum basilicum, the bushy doorstep basil of Andalusian villages): small, bright,
    smooth-edged ovate leaves, slightly cupped, on soft green stems (LeafSet022 - entire-margined elliptic leaves -
    small, widened and brightened)."""
    sheet = F.Sheet("LeafSet022", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_basil_leaf", sheet, grade=(0.01, 1.15, 0.7), old_grade=(-0.02, 1.0, 0.6)),
                    twig=F.flat_mat("atl_basil_twig", (0.12, 0.2, 0.06), rough=0.7))
    return dict(version=2, cell=0.2, seed=81, mats=m,
                common=dict(sheet=sheet, leaves=[(1, 1.0), (2, 1.0), (4, 1.0), (5, 1.0)], old_leaves=[(0, 1.0), (3, 1.0)],
                            old=0.05, leaf_len=(0.026, 0.038), leaf_w=1.15, leaf_ang=(42, 72), r_stem=0.0022,
                            r_side=0.0016, stem=0.9),
                cells=[dict(kind="sprig", side=4, per_main=12, per_side=8),
                       dict(kind="sprig", side=5, per_main=11, per_side=7, tip_cluster=True),
                       dict(kind="sprig", side=3, per_main=14, per_side=9, leaf_len=(0.022, 0.032)),
                       dict(kind="sprig", side=4, per_main=12, per_side=8, tip_cluster=True, old=0.15)])


SPECS = dict(pittosporum=pittosporum_spec, boxwood=boxwood_spec, geranium=geranium_spec, gitanilla=gitanilla_spec,
             basil=basil_spec)


def species_material(name, species):
    atlas = F.atlas(species, SPECS[species]())
    return trees.leaf_material(name + "_leaves", atlas, species)


# =========================================================================== mound of cards (shrubs)
def _axz(d, ax, low):
    return ax.z if d.z >= 0 else low


def _sup(p, c, ax, e, low=None):
    d = p - c
    az = _axz(d, ax, low if low is not None else ax.z)
    return (abs(d.x / ax.x) ** e + abs(d.y / ax.y) ** e + abs(d.z / az) ** e) ** (1.0 / e)


def _grad(p, c, ax, e, low=None):
    d = p - c
    axv = (ax.x, ax.y, _axz(d, ax, low if low is not None else ax.z))
    g = Vector(tuple(math.copysign(abs(d[i] / axv[i]) ** (e - 1) / axv[i], d[i]) for i in range(3)))
    return g.normalized() if g.length > 1e-6 else Vector((0, 0, 1))


def mound(rng, name, mat, cfg, cells, n, size, z0=0.0, amp=0.25):
    """Cards over a super-ellipsoid mound (half-axes a, b; top at H above z0; widest at zc above z0, rounded
    underside reaching the soil so the lower leaves stay inside the planter rim) + an inner layer. Bent normals =
    mound gradient; wind: small main sway, branch bob and flutter; AO = depth in the mound."""
    a, b, H = cfg["a"], cfg["b"], cfg["H"]
    e = cfg.get("e", 2.3)
    zc = cfg.get("zc", 0.3 * H)
    c = Vector((0, 0, z0 + zc))
    ax = Vector((a, b, H - zc))
    low = zc + 0.04
    cb = F.Cards()
    golden = math.pi * (3 - math.sqrt(5))
    inner_frac = cfg.get("inner", 0.3)
    zmin = cfg.get("zmin", -0.75)

    def nfn(co, Z):
        g = _grad(co, c, ax, e, low)
        zz = Z if Z.dot(g) >= 0 else -Z
        return (g * 0.8 + zz * 0.2).normalized()

    for k in range(n):
        inner = k >= n * (1 - inner_frac)
        kk = (k - n * (1 - inner_frac)) / max(1, n * inner_frac) if inner else k / max(1, n * (1 - inner_frac))
        zz = 1 - (kk + 0.5 / n) * (1 - zmin)
        rr = math.sqrt(max(0.0, 1 - zz * zz))
        th = golden * k + rng.uniform(-0.3, 0.3)
        d = Vector((rr * math.cos(th), rr * math.sin(th), zz + rng.uniform(-0.04, 0.06)))
        q = Vector((d.x * ax.x, d.y * ax.y, d.z * (ax.z if d.z >= 0 else low)))
        s = _sup(c + q, c, ax, e, low)
        surf = c + q / max(s, 1e-4)
        depth = rng.uniform(0.45, 0.75) if inner else rng.uniform(0.82, 0.97)
        p = c + (surf - c) * depth
        if p.z < z0 + 0.01:
            p.z = z0 + 0.01
        out = _grad(surf, c, ax, e, low)
        upw = 0.35 if zz > 0 else 0.35 + 0.8 * min(1.0, -zz * 2)
        Y = (out * 0.75 + Vector((0, 0, upw)) + Vector((rng.gauss(0, 0.25), rng.gauss(0, 0.25), rng.gauss(0, 0.15)))).normalized()
        Z0 = out - Y * out.dot(Y)
        if Z0.length < 1e-3:
            Z0 = Y.orthogonal()
        Z = Matrix.Rotation(math.radians(rng.uniform(-50, 50)), 3, Y) @ Z0.normalized()
        sz = rng.uniform(*size)
        base = p - Y * sz * 0.35
        ph = rng.random()

        def afn(co, t, ph=ph):
            en = _sup(co, c, ax, e, low)
            ao = 0.3 + 0.7 * float(F.smoothstep(0.25, 1.0, en))
            ao *= 0.7 + 0.3 * float(F.smoothstep(z0, z0 + H * 0.8, co.z))
            main = max(0.0, (co.z - z0) / H) ** 1.5 * amp
            return (main, 0.25 + 0.45 * t, t, ph, ao)

        cb.card(base, Y, Z, sz, rng.choice(cells), nfn, afn, bend=math.radians(rng.uniform(5, 25)),
                curve=rng.uniform(0.05, 0.15))
    return cb.to_object(name, mat)


def stems(rng, mat, n, a, b, H, z0=0.0, r=0.012):
    objs = []
    for k in range(n):
        ang = rng.uniform(0, math.tau)
        rr = rng.uniform(0.0, 0.35)
        p0 = Vector((rr * a * math.cos(ang), rr * b * math.sin(ang), z0 - 0.04))
        d = Vector((math.cos(ang) * rng.uniform(0.2, 0.6), math.sin(ang) * rng.uniform(0.2, 0.6), 1.0)).normalized()
        L = H * rng.uniform(0.45, 0.75)
        pts = [p0 + d * L * t + Vector((0.02 * math.sin(t * 5 + k), 0.02 * math.cos(t * 4 + k), 0)) for t in
               (0, 0.33, 0.66, 1.0)]
        o = geo.tube("stem", pts, r, 5, mat=mat, radii=[r, r * 0.8, r * 0.6, r * 0.4], caps=True)
        o["texel_weight"] = 0.5
        objs.append(o)
    return objs


def _stem_mat(name):
    return mats.smart(name + "_wood", (0.20, 0.16, 0.11), 0.85, 0.0, var=0.2, var_scale=30.0,
                      layers=[mats.dirt(amount=0.6, dist=0.03, color=(0.07, 0.06, 0.04))])


def _attrs_static(o, main=0.0, ao=0.6):
    def fn(co):
        n = len(co)
        w = np.zeros((n, 3), np.float32)
        w[:, 0] = main
        v = np.zeros((n, 2), np.float32)
        v[:, 1] = ao
        return w, v
    core.apply_transform(o)
    F.set_attrs(o, fn)


def _stem_attrs(objs, H, z0=0.0, amp=0.25):
    for o in objs:
        core.apply_transform(o)

        def fn(co):
            n = len(co)
            w = np.zeros((n, 3), np.float32)
            w[:, 0] = np.clip((co[:, 2] - z0) / H, 0, 1) ** 1.5 * amp
            w[:, 1] = np.clip((co[:, 2] - z0) / H, 0, 1) * 0.3
            v = np.zeros((n, 2), np.float32)
            v[:, 0] = 0.5
            v[:, 1] = 0.45
            return w, v
        F.set_attrs(o, fn)


def build_shrub(name, cfg):
    rng = random.Random(cfg["seed"])
    sp = cfg["species"]
    m_leaf = species_material(name, sp)
    m_wood = _stem_mat(name)
    st = stems(rng, m_wood, cfg.get("stems", 6), cfg["a"], cfg["b"], cfg["H"], r=cfg.get("stem_r", 0.012))
    _stem_attrs(st, cfg["H"])
    cards = mound(rng, name + "_cards", m_leaf, cfg, cfg.get("cells", [0, 1, 2, 3]), cfg["n"], cfg["card"])
    extra = [cards]
    if cfg.get("flowers"):
        extra.append(flower_heads(rng, name + "_flowers", m_leaf, cfg, cfg["flowers"]))

    def lod1(baked, ex):
        lo = core.duplicate(baked, name + "_LOD1_wood")
        core.decimate(lo, 0.5)
        core.apply_modifiers(lo)
        c2 = mound(random.Random(cfg["seed"] + 5), name + "_LOD1_cards", m_leaf, cfg, cfg.get("cells", [0, 1, 2, 3]),
                   max(12, int(cfg["n"] * 0.4)), (cfg["card"][0] * 1.45, cfg["card"][1] * 1.45))
        parts = [lo, c2]
        if cfg.get("flowers"):
            parts.append(flower_heads(random.Random(cfg["seed"] + 6), name + "_LOD1_fl", m_leaf, cfg,
                                      max(2, cfg["flowers"] // 2), crossed=False))
        for p in parts[1:]:
            from lib import bake as _b
            _b.strip_uv(p, keep=("UVMap",))
        return core.join(parts, name + "_LOD1")

    root = kit.standard(name, st, 256, "grass", "vegetation", col=None, groups={}, extra_parts=extra,
                        pivot="origin", lod1=lod1, extras=dict(lod_dist=cfg.get("lod_dist", 22), wind=1, foliage=sp),
                        bake_kw=dict(ao_dist=0.1, samples_ao=32))
    return root


def flower_heads(rng, name, mat, cfg, n, crossed=True, z0=0.0):
    """Umbels above a geranium mound: peduncle-free card heads (cells 2/3), 1 flat + 2 crossed cards each."""
    a, b, H = cfg["a"], cfg["b"], cfg["H"]
    cb = F.Cards()
    for k in range(n):
        ang = rng.uniform(0, math.tau)
        rr = rng.uniform(0.0, 0.75)
        x, y = rr * a * math.cos(ang), rr * b * math.sin(ang)
        z = z0 + H * (1.0 - 0.55 * rr * rr) + rng.uniform(0.02, 0.08)
        ctr = Vector((x, y, z))
        s = cfg.get("head", 0.16) * rng.uniform(0.85, 1.15)
        ph = rng.random()

        def nfn(co, Z, ctr=ctr):
            d = co - ctr + Vector((0, 0, s * 0.3))
            return (d.normalized() * 0.7 + Vector((0, 0, 0.3))).normalized()

        def afn(co, t, ph=ph):
            return (max(0.0, (co.z - z0) / (H + 0.1)) ** 1.5 * 0.3, 0.7, 0.4 + 0.6 * t, ph, 0.95)

        cell = rng.choice((2, 3))
        # flat card facing up (umbel seen from above): base at the bottom edge of the cell
        Yf = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z") @ Vector((1, 0, 0))
        cb.card(ctr - Yf * s * 0.5 + Vector((0, 0, -0.01)), Yf, Vector((0, 0, 1)), s, cell, nfn, afn, bend=0.0, curve=-0.12)
        if crossed:
            for j in range(2):
                az = rng.uniform(0, math.pi) + j * math.pi / 2
                Z = Vector((math.cos(az), math.sin(az), 0))
                cb.card(ctr - Vector((0, 0, s * 0.42)), Vector((0, 0, 1)), Z, s * 0.85, cell, nfn, afn, bend=0.0,
                        curve=0.1)
    return cb.to_object(name, mat)


# =========================================================================== pots
def _terracotta(name):
    return mats.smart(name + "_terracotta", (0.55, 0.26, 0.15), 0.85, 0.0, var=0.12, micro=0.0015, micro_scale=90,
                      layers=[mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=8.0, detail=6)[0], 0.55, 0.7),
                                              (0.72, 0.66, 0.58), 0.95, 0.0),
                              mats.streaks(color=(0.3, 0.2, 0.14), amount=0.4, top=0.24, top_fade=0.5),
                              mats.dirt(amount=0.6, dist=0.03), mats.grime(height=0.08, amount=0.6)])


def _pot(name, r=0.15, h=0.24):
    k = r / 0.152
    prof = [(0.0, 0.0), (0.10 * k, 0.0), (0.104 * k, 0.01), (0.135 * k, h * 0.833), (0.15 * k, h * 0.854),
            (0.152 * k, h * 0.98), (0.142 * k, h), (0.132 * k, h * 0.896), (0.125 * k, h * 0.896)]
    pot = geo.lathe("pot", prof, segs=24, smooth_angle=40)
    soil = geo.cylinder("soil", 0.127 * k, 0.01, 16, loc=(0, 0, h * 0.854))
    core.set_material(pot, _terracotta(name))
    core.set_material(soil, trees._soil_mat())
    pot["texel_weight"] = 1.0
    soil["texel_weight"] = 0.4
    return pot, soil, h * 0.86


def trailing(rng, name, mat, n, r_pot, z_rim, front=1.6, length=(0.35, 0.6), card=(0.12, 0.16)):
    """Gitanilla strands: up and over the rim, then hanging; cards along each strand (trail cells 0/1) and a few
    umbels (cells 2/3). Front (+Y Blender = -Z glTF... we bias toward -Y Blender = +Z glTF, the street side)."""
    cb = F.Cards()
    for k in range(n):
        ang = rng.uniform(0, math.tau)
        # bias toward the front (glTF +Z = Blender -Y)
        if rng.random() < 0.6:
            ang = -math.pi / 2 + rng.uniform(-1.2, 1.2)
        out = Vector((math.cos(ang), math.sin(ang), 0))
        L = rng.uniform(*length) * (front if out.y < -0.5 else 1.0)
        p0 = out * r_pot * 0.4 + Vector((0, 0, z_rim + 0.02))
        pts = [p0]
        for j in range(1, 14):
            t = j / 13
            horiz = r_pot * 0.4 + min(t * L, r_pot * 0.9 + 0.08)
            drop = max(0.0, t * L - (r_pot * 0.9 + 0.08))
            z = z_rim + 0.06 * math.sin(min(1.0, t * L / 0.2) * math.pi * 0.5) - drop
            pts.append(out * (horiz + 0.03 * drop) + Vector((0, 0, z)) +
                       Vector((rng.gauss(0, 0.01), rng.gauss(0, 0.01), 0)))
        ph = rng.random()
        acc = 0.0
        for j in range(1, len(pts)):
            seg = pts[j] - pts[j - 1]
            acc += seg.length
            if acc < card[0] * 0.75:
                continue
            acc = 0.0
            Y = seg.normalized()
            Z = (out - Y * out.dot(Y))
            Z = Z.normalized() if Z.length > 1e-3 else Y.orthogonal().normalized()
            Z = Matrix.Rotation(math.radians(rng.uniform(-35, 35)), 3, Y) @ Z
            s = rng.uniform(*card)
            tj = j / (len(pts) - 1)
            cell = rng.choice((0, 1)) if rng.random() > 0.18 else rng.choice((2, 3))

            def nfn(co, Zc, out=out):
                g = Vector((co.x, co.y, max(0.0, co.z - z_rim) * 0.5)).normalized()
                zz = Zc if Zc.dot(g) >= 0 else -Zc
                return (g * 0.7 + zz * 0.3).normalized()

            def afn(co, t, tj=tj, ph=ph):
                return (0.15 * tj, 0.3 + 0.7 * tj, t, ph, 0.55 + 0.45 * min(1.0, tj * 2))

            cb.card(pts[j - 1] - Y * s * 0.1, Y, Z, s, cell, nfn, afn, bend=math.radians(rng.uniform(-10, 25)),
                    curve=0.1)
    return cb.to_object(name, mat)


# =========================================================================== registrations
SHRUBS = {
    "shrub_planter_16x16": dict(seed=101, species="pittosporum", a=0.8, b=0.8, H=0.66, e=2.3, zc=0.24, n=170, card=(0.34, 0.46),
                                stems=8, desc="1.6 x 1.6 m planter (plaza)"),
    "shrub_planter_22x12": dict(seed=102, species="pittosporum", a=1.1, b=0.6, H=0.58, e=2.4, zc=0.22, n=185, card=(0.32, 0.44),
                                stems=8, desc="2.2 x 1.2 m planter (long axis X)"),
    "shrub_planter_24x12": dict(seed=103, species="pittosporum", a=1.2, b=0.6, H=0.6, e=2.4, zc=0.22, n=195, card=(0.32, 0.44),
                                stems=9, desc="2.4 x 1.2 m planter (long axis X; rotate 90 deg for 1.2 x 2.4)"),
    "shrub_planter_10x10": dict(seed=104, species="pittosporum", a=0.5, b=0.5, H=0.55, e=2.2, zc=0.2, n=92, card=(0.3, 0.4),
                                stems=5, desc="1.0 x 1.0 m planter (patio)"),
    "shrub_planter_08x08": dict(seed=105, species="boxwood", a=0.38, b=0.38, H=0.58, e=2.1, zc=0.26, n=160,
                                card=(0.2, 0.27), stems=3, stem_r=0.01, inner=0.25,
                                desc="0.8 x 0.8 m planter: clipped boxwood ball"),
    "shrub_planter_05x15": dict(seed=106, species="boxwood", a=0.25, b=0.75, H=0.46, e=4.0, zc=0.18, n=210,
                                card=(0.18, 0.25), stems=5, stem_r=0.009, inner=0.2,
                                desc="0.5 x 1.5 m terrace planter: low clipped boxwood hedge (long axis Z)"),
    "shrub_pot_045": dict(seed=107, species="geranium", a=0.21, b=0.21, H=0.3, e=2.2, n=46, card=(0.17, 0.23),
                          cells=[0, 1], flowers=7, head=0.15, stems=3, stem_r=0.006, lod_dist=18,
                          desc="0.45 m square patio pot: geraniums in flower (red)"),
}


def _make_shrub(pid, cfg):
    @kit.prop(pid, surface="grass", category="vegetation",
              render=dict(floor="cobble", views=[dict(az=215, elev=22, margin=1.25)]))
    def _fn():
        root = build_shrub(pid, cfg)
        return {"root": root, "collider": None, "attributes": True,
                "notes": f"{cfg['desc']}. Plant only: place it on the planter soil (pivot = footprint centre at the "
                         f"soil surface), same yaw as the planter. Alpha cards with bent normals + _wind/_veg "
                         f"attributes (src/world/foliage.js). No collider (the planter has one)."}
    _fn.__name__ = pid
    return _fn


for _pid, _cfg in SHRUBS.items():
    _make_shrub(_pid, _cfg)


@kit.prop("pot_geraniums_01", surface="concrete", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=20, margin=1.25)]))
def pot_geraniums_01():
    name = "pot_geraniums_01"
    rng = random.Random(31)
    pot, soil, zs = _pot(name, 0.15, 0.24)
    m_leaf = species_material(name, "geranium")
    cfg = dict(a=0.17, b=0.17, H=0.2, e=2.2, zc=0.02, inner=0.3, head=0.13)
    cards = mound(rng, name + "_cards", m_leaf, cfg, [0, 1], 34, (0.14, 0.19), z0=zs, amp=0.15)
    fl = flower_heads(rng, name + "_flowers", m_leaf, cfg, 6, z0=zs)
    for o in (pot, soil):
        _attrs_static(o)

    def lod1(baked, ex):
        lo = core.duplicate(baked, name + "_LOD1_pot")
        core.decimate(lo, 0.35)
        core.apply_modifiers(lo)
        c2 = mound(random.Random(5), name + "_LOD1_cards", m_leaf, cfg, [0, 1], 14, (0.2, 0.26), z0=zs, amp=0.15)
        f2 = flower_heads(random.Random(6), name + "_LOD1_fl", m_leaf, cfg, 4, crossed=False, z0=zs)
        from lib import bake as _b
        for p in (c2, f2):
            _b.strip_uv(p, keep=("UVMap",))
        return core.join([lo, c2, f2], name + "_LOD1")

    root = kit.standard(name, [pot, soil], 512, "concrete", "vegetation", col=None, groups={}, extra_parts=[cards, fl],
                        pivot="bottom", lod1=lod1, extras=dict(lod_dist=16, wind=1, foliage="geranium"),
                        bake_kw=dict(ao_dist=0.08))
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Terracotta pot (dia 0.3 m) with red geraniums in flower, ~0.5 m tall. Balconies / window sills / "
                     "patios. Pivot = pot base. Leaves and umbels = alpha cards (foliage.js). No collider."}


@kit.prop("pot_gitanilla_01", surface="concrete", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=200, elev=12, margin=1.3)]))
def pot_gitanilla_01():
    name = "pot_gitanilla_01"
    rng = random.Random(41)
    pot, soil, zs = _pot(name, 0.14, 0.22)
    m_leaf = species_material(name, "gitanilla")
    cfg = dict(a=0.13, b=0.13, H=0.12, e=2.2, zc=0.02, inner=0.3, head=0.1)
    top = mound(rng, name + "_cards", m_leaf, cfg, [0, 1], 16, (0.12, 0.16), z0=zs, amp=0.12)
    trail = trailing(rng, name + "_trail", m_leaf, 12, 0.14, zs)
    fl = flower_heads(rng, name + "_flowers", m_leaf, cfg, 4, z0=zs)
    for o in (pot, soil):
        _attrs_static(o)

    def lod1(baked, ex):
        lo = core.duplicate(baked, name + "_LOD1_pot")
        core.decimate(lo, 0.35)
        core.apply_modifiers(lo)
        t2 = trailing(random.Random(7), name + "_LOD1_trail", m_leaf, 7, 0.14, zs, card=(0.16, 0.22))
        from lib import bake as _b
        _b.strip_uv(t2, keep=("UVMap",))
        return core.join([lo, t2], name + "_LOD1")

    root = kit.standard(name, [pot, soil], 512, "concrete", "vegetation", col=None, groups={},
                        extra_parts=[top, trail, fl], pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=16, wind=1, foliage="gitanilla"), bake_kw=dict(ao_dist=0.08))
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Terracotta pot (dia 0.28 m) with a trailing ivy-leaved geranium (gitanilla), pink flowers; the "
                     "strands hang ~0.5 m, mostly toward +Z (front). Pivot = pot base centre (strands go below y=0). "
                     "For balcony edges / railings. No collider."}


@kit.prop("pot_basil_01", surface="concrete", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=18, margin=1.25)]))
def pot_basil_01():
    """Maceta de albahaca: the clipped basil ball (~0.36 m) in a terracotta pot set by doorsteps and on window
    sills in Albanchez (alongside the geranium pots)."""
    name = "pot_basil_01"
    rng = random.Random(51)
    m_leaf = species_material(name, "basil")    # first: the atlas render must not see the pot (camera on the origin)
    pot, soil, zs = _pot(name, 0.13, 0.2)
    cfg = dict(a=0.18, b=0.18, H=0.3, e=2.05, zc=0.13, inner=0.32)
    cards = mound(rng, name + "_cards", m_leaf, cfg, [0, 1, 2, 3], 64, (0.11, 0.15), z0=zs, amp=0.12)
    for o in (pot, soil):
        _attrs_static(o)

    def lod1(baked, ex):
        lo = core.duplicate(baked, name + "_LOD1_pot")
        core.decimate(lo, 0.35)
        core.apply_modifiers(lo)
        c2 = mound(random.Random(8), name + "_LOD1_cards", m_leaf, cfg, [0, 1, 2, 3], 24, (0.16, 0.21), z0=zs,
                   amp=0.12)
        from lib import bake as _b
        _b.strip_uv(c2, keep=("UVMap",))
        return core.join([lo, c2], name + "_LOD1")

    root = kit.standard(name, [pot, soil], 512, "concrete", "vegetation", col=None, groups={}, extra_parts=[cards],
                        pivot="bottom", lod1=lod1, extras=dict(lod_dist=16, wind=1, foliage="basil"),
                        bake_kw=dict(ao_dist=0.08))
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Terracotta pot (dia 0.26 m) with a clipped ball of bushy basil (albahaca), ~0.5 m tall in all. "
                     "Doorsteps, window sills, patios (pair it with pot_geraniums_01). Pivot = pot base. Leaves = "
                     "alpha cards (foliage.js). No collider."}
