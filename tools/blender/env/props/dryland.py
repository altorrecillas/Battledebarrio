"""Flora of the second map, `albanchez` (Sierra de los Filabres, Almeria: dry Mediterranean mountain village).

Same pipeline as props/trees.py (space-colonisation skeleton + baked bark + alpha leaf cards from a scanned-leaf
atlas) and props/plants.py (card mounds, pots). Species:

  trees    almond_tree_01/02 (Prunus dulcis, LeafSet003 narrowed), olive_tree_01/02 (Olea europaea, LeafSet003
           very narrow + silver grade), fig_tree_01 (Ficus carica, big lobed LeafSet017 leaves),
           mulberry_tree_01 (Morus, shade tree by the fountain, LeafSet024), plaza_tree_01/02 (round-pruned row
           of the Plaza de Espana, almez-like, LeafSet001), pine_tree_01/02 (Pinus halepensis, pino carrasco of
           the village entrance: procedural needle tufts, no scan)
  dryland  prickly_pear_01/02 (Opuntia ficus-indica: solid pads + tunas), agave_01/02 (Agave americana, "pita";
           02 with the dry flower stalk "quiote"), esparto_01 (Stipa tenacissima tussock: procedural rolled
           blades), dry_shrub_01/02 (rosemary / thyme-like scrub: LeafSet002 as needle leaves)
  facade   bougainvillea_wall_01/02 (flat fan on a wall, magenta bracts), grapevine_wall_01/02 ("parra" fanned
           on a facade, with bunches), grapevine_pergola_01 (emparrado over wires), pot_geraniums_wall_01 /
           pot_gitanilla_wall_01 (pots hung on a wall ring)

Wall plants: the wall is the plane y = 0 (Blender) = glTF z = 0 and the plant grows toward Blender -Y = glTF +Z.
Village trees have no tree pit (they stand on terrain / patio soil): pivot = trunk base on the ground.
"""
import math
import random

import numpy as np
from mathutils import Matrix, Vector

from lib import core, export, geo, kit, mats
from lib import foliage as F
from props import plants, trees

TWIG_GREY = (0.16, 0.14, 0.12)


# =========================================================================== extra atlas cells
def cell_whorl_fruit(cl, rng, origin, S, sp, m):
    """Whorl of big leaves at forked tips (fig) + a few fruits near the base of the whorls."""
    F.cell_whorl(cl, rng, origin, S, sp, m)
    for _ in range(sp.get("fruit", 0)):
        p = origin + Vector((rng.uniform(-0.18, 0.18) * S, rng.uniform(0.22, 0.42) * S, 0.07))
        o = cl.ball(m["fruit"], p, rng.uniform(*sp["fruit_r"]))
        o.scale = (1.0, sp.get("fruit_stretch", 1.0), 1.0)


def cell_vine(cl, rng, origin, S, sp, m):
    """Vine shoot: big lobed leaves on long petioles + curly tendrils."""
    F.cell_whorl(cl, rng, origin, S, sp, m)
    for _ in range(sp.get("tendrils", 2)):
        c = origin + Vector((rng.uniform(-0.25, 0.25) * S, rng.uniform(0.35, 0.6) * S, 0.06))
        R = S * rng.uniform(0.025, 0.04)
        pts = []
        for j in range(14):
            a = j * 0.75
            pts.append(c + Vector((math.cos(a) * R * (1 - j / 20), math.sin(a) * R * (1 - j / 20) + j * 0.004, 0.002 * j)))
        cl.twig(m["twig"], pts, 0.0016, 0.0009, sides=4)


def cell_grapes(cl, rng, origin, S, sp, m):
    """Hanging bunch (seen from the side): peduncle at the cell bottom, berries in a cone toward +Y."""
    top = origin + Vector((0, S * 0.07, 0.02))
    cl.twig(m["twig"], [origin, top], 0.0035, 0.003, sides=5)
    L = S * 0.78
    R0 = S * 0.2
    r = sp.get("berry_r", 0.0085)
    for k in range(sp.get("berries", 48)):
        t = rng.random() ** 0.85
        rad = R0 * (1 - t) ** 0.65 * math.sqrt(rng.random())
        ang = rng.uniform(0, math.tau)
        p = top + Vector((rad * math.cos(ang), t * L + 0.012, 0.02 + rad * (0.5 + 0.5 * math.sin(ang))))
        if F._inside(p, origin, S, 0.012):
            cl.ball(m["fruit"], p, r * rng.uniform(0.85, 1.12), squash=1.0)
    # shoulder (wing) of the bunch
    w0 = top + Vector((S * 0.12, S * 0.1, 0.03))
    for k in range(12):
        p = w0 + Vector((rng.uniform(0, 0.12) * S, rng.uniform(0, 0.16) * S, rng.uniform(0, 0.02)))
        if F._inside(p, origin, S, 0.012):
            cl.ball(m["fruit"], p, r * rng.uniform(0.85, 1.05))


def cell_bracts(cl, rng, origin, S, sp, m):
    """Bougainvillea: short twigs ending in clusters of three papery bracts around a tiny cream flower."""
    sheet = sp["sheet"]
    n = sp.get("groups", 10)
    root = origin + Vector((0, 0, -0.02))
    for k in range(n):
        a = math.radians(-58 + 116 * (k + rng.uniform(0.2, 0.8)) / n)
        reach = S * rng.uniform(0.32, 0.78)
        tip = root + Vector((math.sin(a) * reach, math.cos(a) * reach, 0.03 + 0.003 * k))
        if not F._inside(tip, origin, S, 0.09 * S):
            tip = root.lerp(tip, 0.72)
        mid = root.lerp(tip, 0.5) + Vector((rng.uniform(-0.02, 0.02), 0, 0.01))
        cl.twig(m["twig"], [root, mid, tip], 0.0026, 0.0015, sides=4)
        a0 = rng.uniform(0, math.tau)
        for j in range(3):
            aa = a0 + math.tau * j / 3 + rng.uniform(-0.2, 0.2)
            d = Vector((math.cos(aa), math.sin(aa), 0.4))
            L = S * rng.uniform(0.075, 0.1)
            cl.petal_quad(m["petal"], tip + Vector((0, 0, 0.003 * j)), d, Vector((0, 0, 1)), L, L * 0.9, cup=0.3)
        cl.ball(m["center"], tip + Vector((0, 0, 0.014)), S * 0.009, squash=1.6)
        if rng.random() < sp.get("leafy", 0.5):
            p = root.lerp(tip, rng.uniform(0.3, 0.6))
            d = Matrix.Rotation(math.radians(rng.choice((-1, 1)) * rng.uniform(40, 70)), 3, "Z") @ (tip - root).normalized()
            cl.leaf(m["leaf"], sheet, F._pick(rng, sp["leaves"]), p, d, Vector((0, 0, 1)), rng.uniform(*sp["leaf_len"]),
                    fold=0.2, curl=0.08, lvar=rng.random())


def cell_grass(cl, rng, origin, S, sp, m):
    """Esparto: fan of rolled, wiry blades (thin tubes) from the base; a share of dry straw-coloured ones."""
    n = sp.get("blades", 40)
    for k in range(n):
        a = math.radians(rng.uniform(-34, 34))
        L = S * rng.uniform(0.5, 0.96)
        curl = rng.uniform(-0.6, 0.6)
        p = origin + Vector((rng.uniform(-0.03, 0.03) * S, 0.0, 0.0015 * k))
        pts = [p.copy()]
        seg = L / 8
        for j in range(1, 9):
            t = j / 8
            ang = a * (1 + 0.8 * t) + curl * t * t
            p = p + Vector((math.sin(ang) * seg, math.cos(ang) * seg, 0.0))
            if not F._inside(p, origin, S, 0.006):
                break
            pts.append(p.copy())
        if len(pts) < 3:
            continue
        mat = m["dry"] if rng.random() < sp.get("dry", 0.3) else m["blade"]
        r0 = sp.get("blade_r", 0.0032)
        cl.twig(mat, pts, r0 * rng.uniform(0.8, 1.1), r0 * 0.3, sides=4)
    for _ in range(sp.get("panicles", 0)):     # a few seed heads (long thin panicles)
        a = math.radians(rng.uniform(-12, 12))
        L = S * rng.uniform(0.85, 0.97)
        p0 = origin + Vector((rng.uniform(-0.02, 0.02), 0.0, 0.05))
        p1 = p0 + Vector((math.sin(a) * L, math.cos(a) * L, 0.0))
        if F._inside(p1, origin, S, 0.01):
            cl.twig(m["dry"], [p0, p0.lerp(p1, 0.5), p1], 0.0022, 0.0012, sides=4)


def cell_needles(cl, rng, origin, S, sp, m):
    """Pino carrasco: a grey shoot (and 1-2 side shoots) with slender paired needles (thin tubes) along its distal
    part and a dense brush at each tip; a few brown dead needles. Seen from above like every atlas cell."""
    shoots = []
    bend = rng.uniform(-0.12, 0.12)
    main = [origin + Vector((bend * math.sin(t * 2.4) * S * 0.5, t * S * sp.get("stem", 0.8), 0.0))
            for t in [i / 8 for i in range(9)]]
    shoots.append(main)
    for k in range(sp.get("side", 2)):
        t0 = rng.uniform(0.22, 0.6)
        p0 = main[int(t0 * 8)]
        sgn = 1 if k % 2 == 0 else -1
        ang = math.radians(rng.uniform(25, 50))
        L = S * rng.uniform(0.3, 0.48)
        d = Vector((sgn * math.sin(ang), math.cos(ang), 0.0))
        pts = [p0 + d * L * (j / 6) for j in range(7)]
        pts = [p for p in pts if F._inside(p, origin, S, 0.06)]
        if len(pts) > 2:
            shoots.append(pts)
    r_sh = sp.get("r_shoot", 0.0042)
    for k, sh in enumerate(shoots):
        cl.twig(m["twig"], sh, r_sh * (1.0 if k == 0 else 0.75), r_sh * 0.55, sides=5)
    r_n = sp.get("needle_r", 0.0008)
    L0, L1 = sp["needle_len"]
    for k, sh in enumerate(shoots):
        n = sp.get("per_shoot", 60) if k == 0 else int(sp.get("per_shoot", 60) * 0.7)
        tang_tip = (sh[-1] - sh[-2]).normalized()
        for j in range(n):
            brush = j < n * sp.get("brush", 0.4)
            if brush:           # terminal brush: needles fanning forward from the last few cm
                fi = len(sh) - 1 - rng.uniform(0.0, 0.9)
                ang = math.radians(rng.uniform(-48, 48))
            else:
                fi = rng.uniform(0.2, 0.95) * (len(sh) - 1)
                ang = math.radians(rng.uniform(28, 62)) * (1 if rng.random() < 0.5 else -1)
            i0 = min(int(fi), len(sh) - 2)
            p = sh[i0].lerp(sh[i0 + 1], fi - i0)
            tang = (sh[i0 + 1] - sh[i0]).normalized() if not brush else tang_tip
            d = Matrix.Rotation(ang, 3, "Z") @ tang
            d.z += rng.uniform(-0.35, 0.45)
            d.normalize()
            L = rng.uniform(L0, L1)
            droop = rng.uniform(-0.08, 0.04)
            pts = [p + d * L * t + Vector((0, 0, droop * L * t * t)) for t in (0.0, 0.35, 0.7, 1.0)]
            if not F._inside(pts[-1], origin, S, 0.004):
                pts = pts[:3]
                if not F._inside(pts[-1], origin, S, 0.004):
                    continue
            u = rng.random()
            mat = m["dry"] if u < sp.get("dry", 0.05) else m["needle2"] if u < 0.4 else m["needle"]
            cl.twig(mat, pts, r_n * rng.uniform(0.85, 1.15), r_n * 0.45, sides=3)


F.CELL_FN.update(whorl_fruit=cell_whorl_fruit, vine=cell_vine, grapes=cell_grapes, bracts=cell_bracts,
                 grass=cell_grass, needles=cell_needles)


# =========================================================================== atlases (specs)
def almond_spec():
    sheet = F.Sheet("LeafSet003", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_almond_leaf", sheet, grade=(0.03, 0.95, 0.6), old_grade=(0.07, 0.75, 0.85)),
                    twig=F.flat_mat("atl_almond_twig", (0.13, 0.10, 0.08), rough=0.8),
                    fruit=F.flat_mat("atl_almond_hull", (0.30, 0.37, 0.15), rough=0.9, noise=0.3, scale=30.0))
    return dict(version=1, cell=0.5, seed=501, mats=m,
                common=dict(sheet=sheet, leaves=[(0, 0.6), (1, 1.0), (2, 1.0), (3, 0.5)], leaf_len=(0.075, 0.1),
                            leaf_w=0.62, leaf_ang=(25, 50), r_stem=0.0042, fruit_r=(0.014, 0.017), fruit_stretch=1.45),
                cells=[dict(kind="sprig", side=5, per_main=10, per_side=7),
                       dict(kind="sprig", side=4, per_main=9, per_side=7, fruit=2),
                       dict(kind="sprig", side=6, per_main=11, per_side=7, tip_cluster=True),
                       dict(kind="sprig", side=5, per_main=10, per_side=8, fruit=3)])


def olive_spec():
    sheet = F.Sheet("LeafSet003", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_olive_leaf", sheet, grade=(0.07, 0.42, 0.66), old_grade=(0.1, 0.45, 0.85)),
                    twig=F.flat_mat("atl_olive_twig", (0.22, 0.21, 0.18), rough=0.8),
                    fruit=F.flat_mat("atl_olive_fruit", (0.07, 0.06, 0.06), rough=0.35, noise=0.4, scale=20.0))
    return dict(version=1, cell=0.36, seed=502, mats=m,
                common=dict(sheet=sheet, leaves=[(1, 1.0), (2, 1.0), (3, 0.6), (0, 0.4)], leaf_len=(0.055, 0.072),
                            leaf_w=0.3, leaf_ang=(18, 42), r_stem=0.003, old=0.05, old_leaves=[(0, 1.0)],
                            fruit_r=(0.0075, 0.009), fruit_stretch=1.3),
                cells=[dict(kind="sprig", side=6, per_main=15, per_side=11),
                       dict(kind="sprig", side=7, per_main=14, per_side=11, fruit=4),
                       dict(kind="sprig", side=6, per_main=16, per_side=12, tip_cluster=True),
                       dict(kind="sprig", side=7, per_main=15, per_side=10)])


def fig_spec():
    sheet = F.Sheet("LeafSet017", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_fig_leaf", sheet, grade=(0.0, 1.05, 0.52), old_grade=(0.05, 0.8, 0.85)),
                    twig=F.flat_mat("atl_fig_twig", (0.30, 0.29, 0.25), rough=0.7),
                    fruit=F.flat_mat("atl_fig_fruit", (0.24, 0.27, 0.12), rough=0.6, noise=0.35, scale=12.0))
    return dict(version=1, cell=0.7, seed=503, mats=m,
                common=dict(sheet=sheet, leaves=[(0, 1.0), (1, 1.0), (2, 1.0), (3, 1.0)], old_leaves=[(4, 1.0), (5, 1.0)],
                            old=0.06, leaf_len=(0.17, 0.23), fruit_r=(0.022, 0.026), fruit_stretch=1.25),
                cells=[dict(kind="whorl_fruit", tips=2, whorl=(3, 4), fruit=2),
                       dict(kind="whorl_fruit", tips=3, whorl=(2, 4), fruit=0),
                       dict(kind="whorl_fruit", tips=2, whorl=(3, 5), fruit=1, leaf_len=(0.15, 0.2)),
                       dict(kind="whorl_fruit", tips=3, whorl=(3, 4), fruit=0)])


def vine_spec():
    sheet = F.Sheet("LeafSet017", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_vine_leaf", sheet, grade=(0.03, 1.0, 0.6), old_grade=(0.08, 0.85, 0.85)),
                    twig=F.flat_mat("atl_vine_twig", (0.20, 0.15, 0.10), rough=0.8),
                    fruit=F.flat_mat("atl_grape", (0.42, 0.45, 0.13), rough=0.3, noise=0.25, scale=18.0))
    return dict(version=1, cell=0.5, seed=504, mats=m,
                common=dict(sheet=sheet, leaves=[(0, 1.0), (1, 1.0), (2, 1.0), (3, 1.0)], old_leaves=[(4, 1.0), (5, 1.0)],
                            old=0.05, leaf_len=(0.13, 0.17)),
                cells=[dict(kind="vine", tips=2, whorl=(2, 3)),
                       dict(kind="vine", tips=3, whorl=(2, 3), leaf_len=(0.12, 0.15)),
                       dict(kind="grapes", berries=52),
                       dict(kind="vine", tips=2, whorl=(3, 4), tendrils=3)])


def bougainvillea_spec():
    sheet = F.Sheet("LeafSet024", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_bougain_leaf", sheet, grade=(0.02, 1.05, 0.5), old_grade=(0.05, 0.8, 0.8)),
                    twig=F.flat_mat("atl_bougain_twig", (0.14, 0.11, 0.08), rough=0.8),
                    petal=F.petal_mat("atl_bougain_bract", (0.66, 0.025, 0.31), center=(0.85, 0.45, 0.6)),
                    center=F.flat_mat("atl_bougain_flower", (0.93, 0.9, 0.78), rough=0.6, noise=0.1))
    return dict(version=1, cell=0.34, seed=505, mats=m,
                common=dict(sheet=sheet, leaves=[(i, 1.0) for i in range(6)], old_leaves=[(6, 1), (7, 1), (8, 1)],
                            old=0.04, leaf_len=(0.045, 0.065), leaf_ang=(35, 65)),
                cells=[dict(kind="sprig", side=4, per_main=8, per_side=6),
                       dict(kind="sprig", side=5, per_main=9, per_side=6, leaf_len=(0.04, 0.058)),
                       dict(kind="bracts", groups=11, leafy=0.4),
                       dict(kind="bracts", groups=8, leafy=0.8)])


def esparto_spec():
    def m():
        return dict(blade=F.flat_mat("atl_esparto_blade", (0.33, 0.35, 0.21), rough=0.75, noise=0.25, scale=40.0),
                    dry=F.flat_mat("atl_esparto_dry", (0.58, 0.50, 0.33), rough=0.85, noise=0.25, scale=40.0),
                    twig=F.flat_mat("atl_esparto_base", (0.3, 0.26, 0.18), rough=0.9))
    return dict(version=1, cell=0.7, seed=506, mats=m,
                common=dict(blades=44, dry=0.32, blade_r=0.0032),
                cells=[dict(kind="grass"), dict(kind="grass", blades=52, dry=0.25),
                       dict(kind="grass", blades=36, dry=0.55, panicles=3), dict(kind="grass", blades=40, dry=0.4)])


def scrub_spec():
    sheet = F.Sheet("LeafSet002", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_scrub_leaf", sheet, grade=(0.06, 0.45, 0.5), old_grade=(0.1, 0.55, 0.8)),
                    twig=F.flat_mat("atl_scrub_twig", (0.2, 0.17, 0.13), rough=0.85))
    allv = [(i, 1.0) for i in range(6)]
    return dict(version=1, cell=0.3, seed=507, mats=m,
                common=dict(sheet=sheet, leaves=allv, old_leaves=allv, old=0.16, leaf_len=(0.022, 0.03), leaf_w=0.3,
                            leaf_ang=(20, 50), r_stem=0.0026),
                cells=[dict(kind="sprig", side=6, per_main=18, per_side=12),
                       dict(kind="sprig", side=7, per_main=16, per_side=12),
                       dict(kind="sprig", side=5, per_main=18, per_side=13, tip_cluster=True),
                       dict(kind="sprig", side=6, per_main=12, per_side=8, old=0.7)])


def mulberry_spec():
    """Morus (morera de sombra): big broad-ovate glossy leaves (LeafSet024, holed ones as old/eaten leaves) on long
    arching alternate-leaved shoots."""
    sheet = F.Sheet("LeafSet024", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_mulberry_leaf", sheet, grade=(0.015, 1.08, 0.5), old_grade=(0.07, 0.85, 0.8)),
                    twig=F.flat_mat("atl_mulberry_twig", (0.27, 0.22, 0.17), rough=0.8))
    return dict(version=1, cell=0.62, seed=508, mats=m,
                common=dict(sheet=sheet, leaves=[(i, 1.0) for i in range(6)], old_leaves=[(6, 1.0), (7, 1.0), (8, 1.0)],
                            old=0.07, leaf_len=(0.115, 0.15), leaf_w=1.05, leaf_ang=(38, 68), r_stem=0.0042,
                            stem=0.92),
                cells=[dict(kind="sprig", side=3, per_main=8, per_side=5),
                       dict(kind="sprig", side=4, per_main=7, per_side=5, leaf_len=(0.1, 0.13)),
                       dict(kind="sprig", side=2, per_main=9, per_side=6, tip_cluster=True),
                       dict(kind="sprig", side=3, per_main=7, per_side=5, old=0.25)])


def plaza_spec():
    """Round-pruned plaza tree (almez / Celtis-like): small serrated elliptic leaves (LeafSet001, narrowed) in dense
    sprigs - the clipped crowns of the Plaza de Espana row."""
    sheet = F.Sheet("LeafSet001", "bottom")

    def m():
        return dict(leaf=F.leaf_mat("atl_plaza_leaf", sheet, grade=(0.02, 1.0, 0.56), old_grade=(0.07, 0.8, 0.82)),
                    twig=F.flat_mat("atl_plaza_twig", (0.3, 0.29, 0.26), rough=0.75))
    return dict(version=1, cell=0.42, seed=509, mats=m,
                common=dict(sheet=sheet, leaves=[(i, 1.0) for i in range(6)], old_leaves=[(1, 1.0), (4, 1.0)],
                            old=0.04, leaf_len=(0.06, 0.08), leaf_w=0.82, leaf_ang=(30, 58), r_stem=0.0034),
                cells=[dict(kind="sprig", side=5, per_main=12, per_side=8),
                       dict(kind="sprig", side=6, per_main=11, per_side=8, tip_cluster=True),
                       dict(kind="sprig", side=4, per_main=13, per_side=9),
                       dict(kind="sprig", side=6, per_main=12, per_side=7, old=0.2)])


def pine_spec():
    """Pinus halepensis (pino carrasco): slender light yellow-green needles 6-10 cm in pairs, crowded in brushes at
    the shoot tips; grey-brown shoots. Fully procedural (no CC0 needle scan): needles are thin tubes rendered into
    the atlas, 2048 px and 2.4 mm thick so a needle stays ~6 px wide and the tufts keep their coverage in the
    mip chain (thin needles vanish at 20+ m otherwise)."""
    def m():
        return dict(needle=F.flat_mat("atl_pine_needle", (0.085, 0.12, 0.042), rough=0.62, noise=0.28, scale=180.0),
                    needle2=F.flat_mat("atl_pine_needle2", (0.125, 0.16, 0.058), rough=0.6, noise=0.25, scale=180.0),
                    dry=F.flat_mat("atl_pine_dry", (0.36, 0.24, 0.12), rough=0.8, noise=0.2, scale=120.0),
                    twig=F.flat_mat("atl_pine_twig", (0.12, 0.1, 0.08), rough=0.85))
    return dict(version=3, cell=0.4, seed=510, res=2048, mats=m,
                common=dict(needle_len=(0.06, 0.095), needle_r=0.0012, per_shoot=200, brush=0.5, dry=0.05,
                            r_shoot=0.0032, stem=0.8, side=3),
                cells=[dict(kind="needles"), dict(kind="needles", side=2, per_shoot=220, brush=0.55),
                       dict(kind="needles", side=3, per_shoot=180, needle_len=(0.055, 0.085)),
                       dict(kind="needles", side=1, per_shoot=240, brush=0.6, dry=0.1)])


plants.SPECS.update(almond=almond_spec, olive=olive_spec, fig=fig_spec, vine=vine_spec,
                    bougainvillea=bougainvillea_spec, esparto=esparto_spec, scrub=scrub_spec,
                    mulberry=mulberry_spec, plaza=plaza_spec, pine=pine_spec)


# =========================================================================== materials
def _bark(kind):
    common = [mats.dirt(amount=0.6, dist=0.08, color=(0.08, 0.07, 0.05)),
              mats.grime(height=0.4, amount=0.7, color=(0.24, 0.2, 0.15), scale=5), mats.dust(amount=0.35)]
    if kind == "almond":
        return mats.smart("bark_almond", (0.22, 0.2, 0.18), 0.9, 0.0, tex="bark_brown_01", tex_mode="color",
                          tex_scale=1.6, bump_tex=0.9, var=0.15, layers=common)
    if kind == "olive":
        lichen = mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=9.0, detail=8)[0], 0.62, 0.7),
                                 (0.52, 0.53, 0.42), 0.9, 0.0)
        return mats.smart("bark_olive", (0.38, 0.36, 0.32), 0.9, 0.0, tex="bark_willow", tex_mode="color",
                          tex_scale=1.1, bump_tex=1.1, var=0.18, layers=[lichen] + common)
    if kind == "fig":
        # smooth but not plastic: warm light grey, faint wrinkles (bark_willow luminance only, low contrast)
        return mats.smart("bark_fig", (0.29, 0.265, 0.23), 0.62, 0.0, tex="bark_willow", tex_mode="tint",
                          tex_scale=0.8, tex_contrast=0.45, bump_tex=0.3, var=0.2, var_scale=4.0, micro=0.0012,
                          micro_scale=60.0, layers=common)
    if kind == "mulberry":      # old pollarded mulberry: furrowed grey-brown, orange in the fissures
        fis = mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=14.0, detail=6)[0], 0.6, 0.7),
                              (0.24, 0.15, 0.085), 0.95, 0.0)
        return mats.smart("bark_mulberry", (0.33, 0.29, 0.25), 0.9, 0.0, tex="bark_brown_01", tex_mode="color",
                          tex_scale=1.3, bump_tex=1.2, var=0.16, layers=[fis] + common)
    if kind == "plaza":         # plaza row (reference photos): warm grey-brown, finely cracked bark, not smooth
        fis = mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=16.0, detail=6)[0], 0.6, 0.7),
                              (0.1, 0.075, 0.055), 0.95, 0.0)
        return mats.smart("bark_plaza", (0.24, 0.195, 0.15), 0.88, 0.0, tex="bark_brown_02", tex_mode="tint",
                          tex_scale=1.5, tex_contrast=1.25, bump_tex=1.0, var=0.16, var_scale=3.0,
                          layers=[fis] + common)
    if kind == "pine":          # pino carrasco: grey-brown plates, reddish in the deep fissures
        fis = mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=11.0, detail=6)[0], 0.58, 0.68),
                              (0.2, 0.11, 0.065), 0.95, 0.0)
        return mats.smart("bark_pine", (0.27, 0.24, 0.21), 0.9, 0.0, tex="bark_brown_01", tex_mode="color",
                          tex_scale=1.0, bump_tex=1.3, var=0.14, layers=[fis] + common)
    return mats.smart("bark_vine", (0.26, 0.2, 0.15), 0.9, 0.0, tex="bark_brown_02", tex_mode="color",
                      tex_scale=2.6, bump_tex=0.8, var=0.15, layers=common)


# =========================================================================== trees
def _skeleton(rng, cfg):
    """Like trees._skeleton but with 1-3 (gnarled) trunks from the root and wider, irregular crowns."""
    sk = F.Skeleton()
    c, cr = Vector(cfg["crown_c"]), Vector(cfg["crown_r"])
    base = sk.add(Vector((0, 0, 0)), grow=False)
    tops = []
    wob = cfg.get("wobble", 0.03)
    for az, tilt, H in cfg["trunks"]:
        a, t_ = math.radians(az), math.radians(tilt)
        d = Vector((math.cos(a) * math.sin(t_), math.sin(a) * math.sin(t_), math.cos(t_)))
        ph = rng.uniform(0, 6)
        pts = []
        for i in range(1, 9):
            t = i / 8
            w = Vector((math.sin(t * 6.0 + ph), math.cos(t * 4.7 + ph * 1.3), 0)) * wob * min(1.0, t * 3)
            pts.append(d * H * t + w)
        tops.append(sk.chain(pts, parent=base, grow=False))
    n = cfg["scaffolds"]
    az0 = rng.uniform(0, math.tau)
    for k in range(n):
        ch = tops[k % len(tops)]
        start = ch[-1 - (k // len(tops)) % 3]
        p0 = sk.pos[start]
        az = az0 + math.tau * k / n + rng.uniform(-0.35, 0.35)
        el = math.radians(rng.uniform(*cfg.get("scaffold_el", (30, 50))))
        L = rng.uniform(*cfg["scaffold_len"])
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        pts = []
        for j in range(1, 7):
            t = j / 6
            dd = d.copy()
            dd.z += cfg.get("scaffold_rise", 0.3) * t
            pts.append(p0 + dd.normalized() * L * t + Vector((rng.gauss(0, 0.02), rng.gauss(0, 0.02), rng.gauss(0, 0.01))))
        sk.chain(pts, parent=start, grow=True)
    from mathutils import noise as _mn
    seed = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    att = []
    clumps = []
    if cfg.get("clumps"):       # crown in irregular flat tiers (pino carrasco): attractors only inside the clumps
        n_cl, R, (z0, z1), (ra, rb), (rz0, rz1) = cfg["clumps"]
        for k in range(n_cl):
            az = az0 + math.tau * (k + rng.uniform(0.0, 0.7)) / n_cl
            rad = R * (rng.uniform(0.15, 0.45) if k % 4 == 0 else rng.uniform(0.55, 1.0))
            zc = z0 + (z1 - z0) * (rng.uniform(0.6, 1.0) if k % 4 == 0 else rng.uniform(0.0, 0.85))
            clumps.append((Vector((c.x + math.cos(az) * rad, c.y + math.sin(az) * rad, zc)),
                           Vector((rng.uniform(ra, rb), rng.uniform(ra, rb), rng.uniform(rz0, rz1)))))
    while len(att) < cfg["attractors"]:
        x, y, z = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)
        r2 = x * x + y * y + z * z
        if clumps:
            if r2 > 1.0 or rng.random() > 0.3 + 0.7 * math.sqrt(r2):
                continue
            cc, rr = clumps[rng.randrange(len(clumps))]
            att.append(cc + Vector((x * rr.x, y * rr.y, z * rr.z)))
            continue
        if r2 > 1.0 or rng.random() > cfg.get("shell", 0.25) + (1 - cfg.get("shell", 0.25)) * math.sqrt(r2):
            continue
        lump = 1.0 + cfg["lumps"] * _mn.noise(Vector((x, y, z)) * cfg.get("lump_freq", 1.6) + seed)
        p = c + Vector((x * cr.x, y * cr.y, z * cr.z)) * lump
        if p.z < cfg["crown_floor"] or p.y > cfg.get("y_max", 1e9):
            continue
        att.append(p)
    sk.colonize(att, di=cfg.get("di", 0.7), dk=0.16, D=0.1, iters=130, rng=rng, tropism=(0, 0, cfg.get("tropism", 0.1)))
    sk.finalize(r_tip=0.0048, exp=2.35, smooth=2)
    sk.r *= cfg["trunk_r"] / max(1e-4, sk.r[base])
    # thick-trunked trees (olive, fig): the pipe model leaves 1.5-2 cm "twigs". Remap the thin end so the tips are
    # ~5 mm again while trunk and scaffolds (>= r_keep) keep their radius.
    tip = float(sk.r.min())
    if tip > cfg.get("r_twig", 0.013) * 0.85:
        rk = cfg.get("r_keep", 0.08)
        g = math.log(0.005 / rk) / math.log(tip / rk)
        thin = sk.r < rk
        sk.r[thin] = rk * (sk.r[thin] / rk) ** g
    sk.r[base] *= cfg.get("flare", 1.35)
    for ch in tops:
        sk.r[ch[0]] *= 1.12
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


def _fruits(rng, cfg, sk, mat, n, r, stretch=1.0, segs=6, rings=4):
    c, cr = Vector(cfg["crown_c"]), Vector(cfg["crown_r"])
    cand = []
    for i in range(len(sk.pos)):
        if sk.r[i] > 0.012 or sk.parent[i] < 0:
            continue
        d = sk.pos[i] - c
        e = Vector((d.x / cr.x, d.y / cr.y, d.z / cr.z))
        if 0.7 < e.length < 1.1 and e.z < 0.5:
            cand.append(i)
    rng.shuffle(cand)
    out = []
    for i in cand[:n]:
        o = geo.sphere("fruit", rng.uniform(*r), segs, rings, mat=mat)
        o.scale = (1.0, 1.0, stretch)
        o.location = sk.pos[i] + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), -0.04))
        o["uv_share"] = "fruit"
        o["texel_weight"] = 0.4
        out.append(o)
    return out


def build_tree(name, cfg):
    rng = random.Random(cfg["seed"])
    sp = cfg["species"]
    m_leaf = plants.species_material(name, sp)
    m_bark = _bark(cfg.get("bark", sp))
    sk = _skeleton(rng, cfg)
    kdt = F.kd(sk.pos)
    fields = trees._veg_fields(cfg, sk, kdt)
    parts = F.tubes(sk, m_bark, r_min=cfg.get("r_tube", 0.016),
                    sides_fn=lambda r: 12 if r > 0.1 else 9 if r > 0.05 else 6 if r > 0.026 else 4)
    for p in parts:
        p["texel_weight"] = 1.0
    fruit = []
    if cfg.get("n_fruit"):
        fm = mats.smart(name + "_fruit", cfg["fruit_col"], 0.5, 0.0, var=0.25, var_scale=6.0,
                        layers=[mats.dirt(amount=0.4, dist=0.02), mats.dust(amount=0.2)])
        fruit = _fruits(rng, cfg, sk, fm, cfg["n_fruit"], cfg["fruit_r"], cfg.get("fruit_stretch", 1.0))
    for o in parts + fruit:
        core.apply_transform(o)
        F.set_attrs(o, fields)
    st_cards = rng.getstate()
    leaves = trees._cards(rng, cfg, sk, name + "_cards", m_leaf, cfg["n_cards"], cfg["card"], cfg.get("cells", [0, 1, 2, 3]))
    src = geo.cylinder("colsrc", cfg["trunk_r"] * 1.5, cfg["col_h"], 10)
    col = export.col_hull(src, max_faces=40)
    core.delete(src)

    def lod1(baked, extra):
        lo = core.duplicate(baked, name + "_LOD1_trunk")
        core.decimate(lo, cfg.get("lod1_ratio", 0.22))
        core.apply_modifiers(lo)
        cards = trees.lod1_cards(st_cards, cfg, sk, name + "_LOD1_cards", m_leaf, cfg.get("cells", [0, 1, 2, 3]))
        from lib import bake as _b
        _b.strip_uv(cards, keep=("UVMap",))
        return core.join([lo, cards], name + "_LOD1")

    return kit.standard(name, parts + fruit, cfg.get("tex", 1024), "wood", "vegetation", col=col, groups={},
                        extra_parts=[leaves], pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=cfg.get("lod_dist", 32), wind=1, foliage=sp),
                        bake_kw=dict(ao_dist=0.35, samples_ao=48), margin=0.004)


TREES = {
    "almond_tree_01": dict(seed=201, species="almond", trunks=[(0, 8, 1.15)], trunk_r=0.13, wobble=0.05, scaffolds=4,
                           scaffold_len=(0.9, 1.3), scaffold_el=(25, 45), crown_c=(0.0, 0.0, 2.75),
                           crown_r=(2.3, 2.1, 1.45), crown_floor=1.5, lumps=0.32, attractors=900, card=(0.42, 0.56),
                           n_cards=380, col_h=1.4, desc="Almond tree (~4.2 m, crown ~4.4 m), open irregular crown, "
                                                        "summer leaves with a few green almonds"),
    "almond_tree_02": dict(seed=202, species="almond", trunks=[(40, 18, 1.0)], trunk_r=0.1, wobble=0.06, scaffolds=3,
                           scaffold_len=(0.8, 1.15), scaffold_el=(22, 42), crown_c=(0.45, 0.2, 2.4),
                           crown_r=(1.9, 1.7, 1.2), crown_floor=1.3, lumps=0.34, attractors=700, card=(0.42, 0.56),
                           n_cards=300, col_h=1.2, desc="Smaller leaning almond tree (~3.6 m) of a dry terrace"),
    "olive_tree_01": dict(seed=211, species="olive", trunks=[(0, 14, 0.95), (155, 24, 0.85)], trunk_r=0.24,
                          wobble=0.09, flare=1.5, scaffolds=5, scaffold_len=(0.8, 1.2), scaffold_el=(28, 48),
                          crown_c=(0.0, 0.0, 2.55), crown_r=(2.3, 2.2, 1.45), crown_floor=1.25, lumps=0.25,
                          attractors=1300, card=(0.38, 0.5), n_cards=540, col_h=1.2, n_fruit=0,
                          desc="Old olive tree (~4.0 m, crown ~4.6 m): twin gnarled trunk, dense silvery crown"),
    "olive_tree_02": dict(seed=212, species="olive", trunks=[(0, 6, 1.1)], trunk_r=0.16, wobble=0.07, flare=1.4,
                          scaffolds=4, scaffold_len=(0.7, 1.0), scaffold_el=(30, 50), crown_c=(0.0, 0.0, 2.45),
                          crown_r=(1.7, 1.6, 1.25), crown_floor=1.3, lumps=0.24, attractors=950, card=(0.38, 0.5),
                          n_cards=400, col_h=1.3, desc="Medium olive tree (~3.7 m, crown ~3.4 m)"),
    "fig_tree_01": dict(seed=221, species="fig", trunks=[(0, 26, 0.55), (120, 32, 0.5), (240, 28, 0.6)], trunk_r=0.17,
                        wobble=0.03, flare=1.25, scaffolds=6, scaffold_len=(1.0, 1.5), scaffold_el=(22, 42),
                        crown_c=(0.0, 0.0, 2.25), crown_r=(2.7, 2.5, 1.45), crown_floor=0.95, lumps=0.22,
                        attractors=900, card=(0.6, 0.8), n_cards=250, col_h=0.9, bark="fig",
                        desc="Fig tree (~3.7 m, crown ~5.2 m): low multi-stem, smooth grey bark, big lobed leaves"),
    "mulberry_tree_01": dict(seed=231, species="mulberry", trunks=[(0, 7, 1.9)], trunk_r=0.22, wobble=0.06,
                             flare=1.45, scaffolds=6, scaffold_len=(1.2, 1.8), scaffold_el=(18, 40), scaffold_rise=0.15,
                             crown_c=(0.0, 0.0, 3.25), crown_r=(3.3, 3.1, 2.05), crown_floor=1.3, lumps=0.2,
                             attractors=1500, tropism=-0.04, card=(0.58, 0.76), n_cards=560, col_h=1.8, lod_dist=36,
                             r_keep=0.07, desc="Old shade mulberry (~5.3 m, crown ~6.6 m): short pollarded trunk, wide low "
                                               "crown of big glossy leaves hanging to ~1.3 m (by the fountain)"),
    "plaza_tree_01": dict(seed=241, species="plaza", bark="plaza", trunks=[(0, 4, 2.0)], trunk_r=0.12, wobble=0.035,
                          flare=1.25, scaffolds=5, scaffold_len=(0.85, 1.15), scaffold_el=(36, 58), scaffold_rise=0.3,
                          crown_c=(0.0, 0.0, 3.6), crown_r=(2.0, 2.0, 1.3), crown_floor=2.65, lumps=0.08, shell=0.06,
                          attractors=1700, card=(0.36, 0.47), n_cards=640, col_h=2.0,
                          desc="Round-pruned plaza tree (~4.9 m, crown ~4 m): clear trunk 2 m, 5 thick scaffold "
                               "limbs visible up to ~2.7 m, rounded crown; warm grey-brown cracked bark"),
    "plaza_tree_02": dict(seed=242, species="plaza", bark="plaza", trunks=[(30, 6, 1.9)], trunk_r=0.1, wobble=0.04,
                          flare=1.2, scaffolds=4, scaffold_len=(0.7, 0.95), scaffold_el=(38, 60), scaffold_rise=0.3,
                          crown_c=(0.1, 0.0, 3.25), crown_r=(1.6, 1.55, 1.05), crown_floor=2.45, lumps=0.1, shell=0.08,
                          attractors=1200, card=(0.36, 0.47), n_cards=450, col_h=1.9,
                          desc="Younger round-pruned plaza tree (~4.3 m, crown ~3.2 m), limbs visible below the crown, "
                               "for the same row"),
    "pine_tree_01": dict(seed=271, species="pine", trunks=[(20, 11, 4.4)], trunk_r=0.27, wobble=0.12, flare=1.3,
                         scaffolds=7, scaffold_len=(2.0, 3.2), scaffold_el=(18, 44), scaffold_rise=0.2,
                         crown_c=(0.6, 0.1, 7.4), crown_r=(5.2, 5.0, 2.6), crown_floor=4.6, lumps=0.3,
                         clumps=(10, 4.0, (5.4, 9.2), (1.2, 2.1), (0.5, 0.85)), attractors=2300, di=0.9,
                         tropism=0.05, card=(0.6, 0.85), n_cards=1350, col_h=3.0, lod_dist=44, r_keep=0.09,
                         tex=1024,
                         desc="Adult Aleppo pine (pino carrasco, ~10 m, crown ~10 m): leaning trunk, wide irregular "
                              "crown in flat tiers with gaps (village entrance, road edges, slopes)"),
    "pine_tree_02": dict(seed=272, species="pine", trunks=[(200, 8, 3.0)], trunk_r=0.18, wobble=0.1, flare=1.25,
                         scaffolds=6, scaffold_len=(1.4, 2.4), scaffold_el=(18, 46), scaffold_rise=0.25,
                         crown_c=(0.0, 0.0, 5.3), crown_r=(3.9, 3.8, 2.2), crown_floor=3.0, lumps=0.3,
                         clumps=(8, 2.9, (3.8, 6.8), (1.0, 1.7), (0.45, 0.8)), attractors=1700, di=0.85,
                         tropism=0.06, card=(0.55, 0.8), n_cards=1000, col_h=2.0, lod_dist=40, r_keep=0.08,
                         desc="Younger Aleppo pine (~7.5 m, crown ~7 m): irregular tiered crown with gaps"),
}


def _make_tree(pid, cfg):
    @kit.prop(pid, surface="wood", category="vegetation", render=trees.REND)
    def _fn():
        root = build_tree(pid, cfg)
        return {"root": root, "collider": "mesh", "attributes": True,
                "notes": cfg["desc"] + ". Pivot = trunk base on the ground (no tree pit). COL = trunk(s) only. "
                         "Leaf cards: alpha atlas of scanned CC0 leaves, bent normals, _wind/_veg (foliage.js)."}
    _fn.__name__ = pid
    return _fn


for _pid, _cfg in TREES.items():
    _make_tree(_pid, _cfg)


# =========================================================================== prickly pear (chumbera)
def _orient(d, face):
    Z = d.normalized()
    X = face.cross(Z)
    if X.length < 1e-4:
        X = Z.orthogonal()
    X.normalize()
    Y = Z.cross(X)
    return Matrix((X, Y, Z)).transposed()


def build_prickly(name, cfg):
    rng = random.Random(cfg["seed"])

    def areoles(nb, st):
        v, _, _ = nb.voronoi(scale=26.0)
        mats._apply(nb, st, nb.mr(v, 0.13, 0.08), (0.66, 0.56, 0.34), 0.85, 0.0, 0.9)
        v2, _, _ = nb.voronoi(scale=26.0)
        mats._apply(nb, st, nb.mr(v2, 0.2, 0.13), (0.13, 0.2, 0.08), 0.7, 0.0, -0.2)   # dark halo / pit

    def cork(nb, st):
        _, _, z = nb.sep(nb.P())
        nz, _ = nb.noise(scale=6.0, detail=6)
        m = nb.mul(nb.mr(z, 0.75, 0.15), nb.mr(nz, 0.35, 0.6))
        mats._apply(nb, st, m, (0.45, 0.39, 0.27), 0.85, 0.0, 0.3)

    # dull grey-olive green of a dusty Almeria nopal (the saturated lime green read as plastic in game)
    m_pad = mats.smart(name + "_pad", (0.105, 0.15, 0.075), 0.8, 0.0, var=0.32, var_scale=2.5, micro=0.0012,
                       micro_scale=40, layers=[mats.custom(cork), mats.custom(areoles),
                                               mats.dust(amount=0.3, color=(0.4, 0.39, 0.33)),
                                               mats.dirt(amount=0.55, dist=0.03)])
    m_fruit = mats.smart(name + "_tuna", (0.72, 0.22, 0.09), 0.55, 0.0, var=0.35, var_scale=5.0,
                         layers=[mats.custom(areoles), mats.dust(amount=0.2)])
    pads, fruits = [], []
    queue = []
    for k in range(cfg["n_base"]):
        a = math.tau * k / cfg["n_base"] + rng.uniform(-0.4, 0.4)
        out = Vector((math.cos(a), math.sin(a), 0))
        p = out * rng.uniform(0.05, 0.25) * cfg["spread"]
        d = (Vector((0, 0, 1)) + out * rng.uniform(0.1, 0.5)).normalized()
        queue.append((p, d, out, 0))
    while queue and len(pads) < cfg["max_pads"]:
        p, d, face, depth = queue.pop(0)
        h = rng.uniform(0.17, 0.22) * (1.1 if depth == 0 else 1.0)
        w = h * rng.uniform(0.62, 0.75)
        t = rng.uniform(0.013, 0.018) * (1.5 if depth == 0 else 1.0)     # 2.6-3.6 cm thick pads
        R = _orient(d, face)
        ctr = p + d * h * 0.92
        o = geo.sphere("pad", 1.0, 12, 8, mat=m_pad)
        for v in o.data.vertices:          # flat faces + rounded rim (superellipsoid across the thickness)
            x, y, z = v.co.x, v.co.y, v.co.z
            v.co.y = math.copysign(max(0.0, 1.0 - x * x - z * z) ** 0.3, y) if abs(y) > 1e-6 else 0.0
            v.co.x *= 1.0 + 0.12 * z          # obovate: wider toward the top
        o.matrix_world = Matrix.Translation(ctr) @ R.to_4x4() @ Matrix.Diagonal((w, t, h, 1.0))
        o["texel_weight"] = 1.0
        pads.append(o)
        X = Vector(R.col[0])
        top = ctr + d * h * 0.9
        if top.z > cfg["hmax"] or depth >= cfg["depth"]:
            if rng.random() < cfg.get("fruit_p", 0.4):           # tunas on the rim of terminal pads
                for j in range(rng.randint(3, 6)):
                    ph = math.radians(rng.uniform(-70, 70))
                    q = ctr + d * h * math.cos(ph) * 0.97 + X * w * math.sin(ph) * 0.97
                    dirf = (d * math.cos(ph) + X * math.sin(ph)).normalized()
                    f = geo.sphere("tuna", 1.0, 6, 4, mat=m_fruit)
                    f.matrix_world = Matrix.Translation(q + dirf * 0.03) @ _orient(dirf, Vector(R.col[1])).to_4x4() @ \
                        Matrix.Diagonal((0.024, 0.024, 0.038, 1.0))
                    f["texel_weight"] = 0.3
                    fruits.append(f)
            continue
        for _ in range(rng.choice(cfg["children"])):
            ph = math.radians(rng.uniform(-55, 55))
            q = ctr + d * h * math.cos(ph) * 0.85 + X * w * math.sin(ph) * 0.85
            nd = (d * math.cos(ph) + X * math.sin(ph) + Vector((0, 0, cfg.get("rise", 0.35)))).normalized()
            twist = Matrix.Rotation(math.radians(rng.uniform(-60, 60)), 3, nd)
            queue.append((q, nd, twist @ Vector(R.col[1]), depth + 1))
    for o in pads + fruits:
        core.apply_transform(o)
    src = geo.cylinder("colsrc", cfg["spread"] * 0.75, cfg["hmax"] * 0.9, 10)
    col = export.col_hull(src, max_faces=40)
    core.delete(src)
    return kit.standard(name, pads + fruits, cfg.get("tex", 1024), "grass", "vegetation", col=col, groups={},
                        pivot="origin", lod1_ratio=0.3, extras=dict(lod_dist=28, wind=0),
                        bake_kw=dict(ao_dist=0.25, samples_ao=48))


PRICKLY = {
    "prickly_pear_01": dict(seed=251, tex=2048, n_base=5, max_pads=70, hmax=2.2, depth=7, spread=1.25, children=(1, 2, 2, 3),
                            desc="Large prickly-pear clump (chumbera, ~2.6 x 2.1 m), corky old pads at the base, "
                                 "red-orange fruits (tunas)"),
    "prickly_pear_02": dict(seed=252, n_base=3, max_pads=20, hmax=1.2, depth=3, spread=0.7, children=(1, 2, 2),
                            fruit_p=0.3, desc="Small prickly-pear clump (~1.4 x 1.2 m)"),
}


def _make_prickly(pid, cfg):
    @kit.prop(pid, surface="grass", category="vegetation",
              render=dict(floor="cobble", views=[dict(az=215, elev=12, margin=1.15)]))
    def _fn():
        root = build_prickly(pid, cfg)
        return {"root": root, "collider": "mesh", "attributes": False,
                "notes": cfg["desc"] + ". Solid pads (no alpha), rigid (no wind). Pivot = clump centre on the ground. "
                         "COL = coarse hull (a thorny obstacle)."}
    _fn.__name__ = pid
    return _fn


for _pid, _cfg in PRICKLY.items():
    _make_prickly(_pid, _cfg)


# =========================================================================== agave (pita)
def _agave_leaf(rng, L, W, T, az, el, droop, ring=6, nseg=8):
    """Thick tapering blade with a concave (channelled) face; returns (verts, faces, tip, tip_dir)."""
    out = Vector((math.cos(az), math.sin(az), 0))
    side = Vector((-math.sin(az), math.cos(az), 0))
    verts, faces = [], []
    p = out * 0.05 + Vector((0, 0, 0.04))
    e = el
    spine = []
    for i in range(nseg + 1):
        t = i / nseg
        spine.append((p.copy(), e))
        e_t = el - droop * t * t
        p = p + (out * math.cos(e_t) + Vector((0, 0, math.sin(e_t)))) * (L / nseg)
    for i, (sp, e_t) in enumerate(spine):
        t = i / nseg
        fwd = out * math.cos(e_t) + Vector((0, 0, math.sin(e_t)))
        up = side.cross(fwd).normalized()
        w = W * (1 - t) ** 0.75 * (0.75 + 0.25 * min(1.0, t * 6)) + 0.004
        th = T * (1 - 0.85 * t) + 0.003
        for j in range(ring):
            a = math.tau * j / ring
            x = math.cos(a) * w
            y = math.sin(a) * th if math.sin(a) < 0 else -0.45 * math.sin(a) * th
            verts.append(sp + side * x + up * y)
    for i in range(nseg):
        for j in range(ring):
            a0 = i * ring + j
            a1 = i * ring + (j + 1) % ring
            faces.append((a0, a0 + ring, a1 + ring, a1))      # outward winding
    tip_i = len(verts)
    tip_dir = (out * math.cos(el - droop) + Vector((0, 0, math.sin(el - droop)))).normalized()
    verts.append(spine[-1][0] + tip_dir * 0.01)
    last = nseg * ring
    for j in range(ring):
        faces.append((last + (j + 1) % ring, last + j, tip_i))
    return verts, faces, verts[tip_i], tip_dir


def build_agave(name, cfg):
    import bpy
    rng = random.Random(cfg["seed"])
    dry = cfg.get("dry", 0.15)

    def dryness(nb, st):
        x, y, z = nb.sep(nb.P())
        r = nb.math("SQRT", nb.add(nb.mul(x, x), nb.mul(y, y)))
        nz, _ = nb.noise(scale=4.0, detail=5)
        m = nb.mul(nb.mr(r, 0.45 + 0.4 * (1 - dry), 0.75 + 0.35 * (1 - dry)), nb.mr(nz, 0.3, 0.55))
        mats._apply(nb, st, m, (0.47, 0.4, 0.27), 0.85, 0.0, 0.0)

    def bands(nb, st):      # bud imprints / waxy bloom variation along the blades
        v, _ = nb.noise(scale=11.0, detail=3)
        mats._apply(nb, st, nb.mr(v, 0.55, 0.75), (0.46, 0.53, 0.5), 0.6, 0.0, 0.0)

    m_leaf = mats.smart(name + "_leaf", (0.25, 0.33, 0.315), 0.55, 0.0, var=0.14, var_scale=2.0, micro=0.0008,
                        micro_scale=50, layers=[mats.custom(bands), mats.custom(dryness), mats.dust(amount=0.3),
                                                mats.dirt(amount=0.5, dist=0.04)])
    m_spine = mats.smart(name + "_spine", (0.12, 0.08, 0.05), 0.5, 0.0, var=0.1)
    V, Fc, spines = [], [], []
    n = cfg["n_leaves"]
    golden = math.pi * (3 - math.sqrt(5))
    for k in range(n):
        t = k / max(1, n - 1)                       # 0 = outer (old) .. 1 = inner (young)
        az = golden * k + rng.uniform(-0.15, 0.15)
        L = cfg["L"][1] - (cfg["L"][1] - cfg["L"][0]) * t ** 1.4
        el = math.radians(12 + 70 * t ** 0.8 + rng.uniform(-6, 6))
        droop = math.radians((40 if t < 0.3 else 18) * (1 - t) + rng.uniform(0, 12))
        if t < 0.25 and rng.random() < dry:
            droop += math.radians(rng.uniform(25, 50))          # broken / collapsed old leaves
        vv, ff, tip, tdir = _agave_leaf(rng, L, cfg["W"] * (0.8 + 0.2 * (1 - t)), cfg["T"], az, el, droop)
        o = len(V)
        V += vv
        Fc += [tuple(i + o for i in f) for f in ff]
        s = geo.cylinder("spine", 0.006, 0.04, 4, caps=True)
        s.matrix_world = Matrix.Translation(tip + tdir * 0.015) @ _orient(tdir, Vector((0, 0, 1)) if abs(tdir.z) < 0.9
                                                                          else Vector((1, 0, 0))).to_4x4()
        core.set_material(s, m_spine)
        s["texel_weight"] = 0.1
        spines.append(s)
    me = bpy.data.meshes.new(name + "_rosette")
    me.from_pydata([tuple(v) for v in V], [], Fc)
    me.update()
    ros = bpy.data.objects.new(name + "_rosette", me)
    core.link(ros)
    core.set_material(ros, m_leaf)
    for p in me.polygons:
        p.use_smooth = True
    ros["texel_weight"] = 1.0
    parts = [ros] + spines
    if cfg.get("stalk"):
        m_st = mats.smart(name + "_stalk", (0.42, 0.35, 0.25), 0.85, 0.0, var=0.2, var_scale=8.0,
                          layers=[mats.dirt(amount=0.5, dist=0.03), mats.dust(amount=0.3)])
        H = cfg["stalk"]
        lean = Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0))
        pts = [Vector((0, 0, 0.3)) + lean * (t ** 2) + Vector((0, 0, t * (H - 0.3))) for t in [i / 10 for i in range(11)]]
        stalk = geo.tube("stalk", pts, 0.065, 7, mat=m_st, radii=[0.065 - 0.045 * (i / 10) for i in range(11)], caps=True)
        stalk["texel_weight"] = 0.8
        parts.append(stalk)
        for b in range(cfg.get("branches", 9)):
            tt = 0.62 + 0.36 * b / cfg.get("branches", 9)
            i0 = min(9, int(tt * 10))
            p0 = pts[i0].lerp(pts[i0 + 1], tt * 10 - i0)
            a = golden * b * 2.3
            d = Vector((math.cos(a), math.sin(a), 0.9)).normalized()
            Lb = 0.55 * (1 - 0.6 * (tt - 0.62) / 0.36)
            bp = [p0, p0 + d * Lb * 0.5 + Vector((0, 0, 0.05)), p0 + d * Lb + Vector((0, 0, 0.12))]
            br = geo.tube("br", bp, 0.016, 5, mat=m_st, radii=[0.016, 0.012, 0.008], caps=True)
            br["texel_weight"] = 0.4
            parts.append(br)
            for _ in range(4):                       # dry seed capsules
                c = bp[-1] + Vector((rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07), rng.uniform(-0.04, 0.06)))
                cap = geo.sphere("cap", rng.uniform(0.022, 0.03), 6, 4, mat=m_st, squash=1.3)
                cap.location = c
                cap["texel_weight"] = 0.2
                parts.append(cap)
    top = (cfg["stalk"] if cfg.get("stalk") else 1.3)
    for o in parts:
        core.apply_transform(o)
        F.set_attrs(o, lambda co, top=top: (
            np.stack([np.clip((co[:, 2] - 1.2) / max(0.1, top - 1.2), 0, 1) ** 2 * (0.6 if cfg.get("stalk") else 0.0),
                      np.zeros(len(co)), np.zeros(len(co))], 1).astype(np.float32),
            np.stack([np.full(len(co), 0.3), np.full(len(co), 0.8)], 1).astype(np.float32)))
    src = geo.cylinder("colsrc", cfg["L"][1] * 0.55, 0.9, 10)
    col = export.col_hull(src, max_faces=40)
    core.delete(src)
    return kit.standard(name, parts, cfg.get("tex", 1024), "grass", "vegetation", col=col, groups={},
                        pivot="origin", lod1_ratio=0.35, extras=dict(lod_dist=28, wind=1 if cfg.get("stalk") else 0),
                        bake_kw=dict(ao_dist=0.2, samples_ao=48))


AGAVES = {
    "agave_01": dict(seed=261, n_leaves=26, L=(0.5, 1.25), W=0.13, T=0.05, dry=0.15,
                     desc="Agave americana (pita) rosette ~2.2 m wide, 1.1 m tall, blue-grey, a few dry outer leaves"),
    "agave_02": dict(seed=262, n_leaves=22, L=(0.45, 1.1), W=0.12, T=0.045, dry=0.5, stalk=5.2, branches=9,
                     desc="Agave americana that has flowered: drying rosette + dry 5.2 m flower stalk (quiote)"),
}


def _make_agave(pid, cfg):
    @kit.prop(pid, surface="grass", category="vegetation",
              render=dict(floor="cobble", views=[dict(az=215, elev=14, margin=1.12)]))
    def _fn():
        root = build_agave(pid, cfg)
        return {"root": root, "collider": "mesh", "attributes": True,
                "notes": cfg["desc"] + ". Solid geometry (no alpha). Pivot = rosette centre on the ground. "
                         "COL = coarse hull of the rosette."}
    _fn.__name__ = pid
    return _fn


for _pid, _cfg in AGAVES.items():
    _make_agave(_pid, _cfg)


# =========================================================================== esparto tussock
def build_esparto(name, cfg):
    rng = random.Random(cfg["seed"])
    m_leaf = plants.species_material(name, "esparto")
    R, H = cfg["R"], cfg["H"]
    cb = F.Cards()
    c = Vector((0, 0, 0.08))
    for k in range(cfg["n"]):
        inner = k >= cfg["n"] * 0.7
        a = math.tau * k / cfg["n"] * 2.618 + rng.uniform(-0.3, 0.3)
        out = Vector((math.cos(a), math.sin(a), 0))
        base = out * (rng.uniform(0.0, 0.06) if inner else rng.uniform(0.05, R * 0.45)) + Vector((0, 0, 0.02))
        tilt = math.radians(rng.uniform(0, 15) if inner else rng.uniform(15, 42))
        Y = (Vector((0, 0, 1)) * math.cos(tilt) + out * math.sin(tilt)).normalized()
        Z0 = out - Y * out.dot(Y)
        Z0 = Z0.normalized() if Z0.length > 1e-3 else Y.orthogonal().normalized()
        Z = Matrix.Rotation(math.radians(rng.uniform(-70, 70)), 3, Y) @ Z0
        s = rng.uniform(*cfg["card"])
        ph = rng.random()

        def nfn(co, Zc):
            g = (co - c)
            g = Vector((g.x / R, g.y / R, g.z / H)).normalized() if g.length > 1e-4 else Vector((0, 0, 1))
            zz = Zc if Zc.dot(g) >= 0 else -Zc
            return (g * 0.7 + zz * 0.3).normalized()

        def afn(co, t, ph=ph):
            h = max(0.0, co.z / H)
            return (min(1.0, h) ** 1.5 * 0.5, 0.3 + 0.5 * t, 0.6 * t, ph, 0.45 + 0.55 * min(1.0, h * 1.4))

        cb.card(base, Y, Z, s, rng.choice((0, 1, 2, 3)), nfn, afn, bend=math.radians(rng.uniform(10, 35)), curve=0.1)
    cards = cb.to_object(name + "_cards", m_leaf)
    # dead thatch at the base (solid, baked)
    thatch = geo.sphere("thatch", 1.0, 10, 5, mat=mats.smart(name + "_thatch", (0.42, 0.36, 0.25), 0.9, 0.0, var=0.3,
                                                              var_scale=20.0, layers=[mats.dirt(amount=0.6, dist=0.03)]))
    thatch.scale = (R * 0.55, R * 0.55, 0.09)
    thatch.location = (0, 0, 0.0)
    thatch["texel_weight"] = 1.0
    plants._attrs_static(thatch, ao=0.5)

    def lod1(baked, ex):
        lo = core.duplicate(baked, name + "_LOD1_base")
        core.decimate(lo, 0.5)
        core.apply_modifiers(lo)
        cb2 = F.Cards()
        r2 = random.Random(cfg["seed"] + 3)
        for k in range(max(6, cfg["n"] // 3)):
            a = math.tau * k / max(6, cfg["n"] // 3)
            out = Vector((math.cos(a), math.sin(a), 0))
            Y = (Vector((0, 0, 1)) * 0.9 + out * 0.4).normalized()
            Z = (out - Y * out.dot(Y)).normalized()
            cb2.card(out * 0.08, Y, Z, cfg["card"][1] * 1.2, r2.choice((0, 1, 2, 3)),
                     lambda co, Zc: (co - c).normalized() if (co - c).length > 1e-4 else Zc,
                     lambda co, t: (0.3 * t, 0.5 * t, 0.5 * t, 0.5, 0.7), bend=0.4, curve=0.1)
        c2 = cb2.to_object(name + "_LOD1_cards", m_leaf)
        from lib import bake as _b
        _b.strip_uv(c2, keep=("UVMap",))
        return core.join([lo, c2], name + "_LOD1")

    return kit.standard(name, [thatch], 256, "grass", "vegetation", col=None, groups={}, extra_parts=[cards],
                        pivot="origin", lod1=lod1, extras=dict(lod_dist=18, wind=1, foliage="esparto"),
                        bake_kw=dict(ao_dist=0.08, samples_ao=32))


@kit.prop("esparto_01", surface="grass", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=16, margin=1.25)]))
def esparto_01():
    root = build_esparto("esparto_01", dict(seed=271, n=24, R=0.42, H=0.72, card=(0.55, 0.72)))
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Esparto tussock (Stipa tenacissima, ~0.9 m wide, 0.7 m tall): cards with rolled wiry blades "
                     "(procedural atlas), a third dry/straw, a few seed heads. Pivot = centre on the ground. No collider."}


# =========================================================================== dry scrub (romero / tomillo)
SCRUBS = {
    "dry_shrub_01": dict(seed=281, species="scrub", a=0.46, b=0.42, H=0.62, e=2.0, zc=0.22, n=130, card=(0.22, 0.3),
                         stems=7, stem_r=0.01, lod_dist=20,
                         desc="Rosemary-like dry scrub (~0.95 x 0.85 m, 0.65 m tall), dusty grey-green needle leaves"),
    "dry_shrub_02": dict(seed=282, species="scrub", a=0.3, b=0.28, H=0.34, e=2.2, zc=0.12, n=70, card=(0.18, 0.24),
                         stems=4, stem_r=0.007, lod_dist=16, desc="Low thyme / albaida-like cushion (~0.6 m, 0.35 m tall)"),
}


def _make_scrub(pid, cfg):
    @kit.prop(pid, surface="grass", category="vegetation",
              render=dict(floor="cobble", views=[dict(az=215, elev=22, margin=1.25)]))
    def _fn():
        root = plants.build_shrub(pid, cfg)
        return {"root": root, "collider": None, "attributes": True,
                "notes": cfg["desc"] + ". Pivot = centre on the ground. Alpha cards (foliage.js). No collider."}
    _fn.__name__ = pid
    return _fn


for _pid, _cfg in SCRUBS.items():
    _make_scrub(_pid, _cfg)


# =========================================================================== wall climbers
# preview renders of wall plants: whitewashed wall behind (Blender y = 0), cameras on the -Y (street) side
WALL_REND = dict(kind="wall", floor="cobble", views=[dict(az=235, elev=10, margin=1.1),
                                                      dict(suffix="_low", az=300, elev=3, margin=1.1)])


def _metal(name):
    return mats.smart(name + "_steel", (0.5, 0.5, 0.49), 0.55, 1.0, var=0.2, layers=[mats.dirt(amount=0.5, dist=0.02),
                                                                                    mats.dust(amount=0.3)])


def _climber_skeleton(rng, cfg):
    """Wall climber (mode "fan"): several twisted woody stems from the wall foot, pressed to the wall, fanning out
    irregularly (cfg width x height, depth 15-45 cm) with gaps where the wall shows and shoots hanging from the top.
    Mode "pergola": twisted trunk(s) up the wall to the wires, arms running away from the wall along them and a flat
    leaf canopy over the wires. Blender: wall = plane y = 0, plant toward -y."""
    from mathutils import noise as _mn
    sk = F.Skeleton()
    root = sk.add(Vector((0.0, -0.07, 0.0)), grow=False)
    seed = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    W, Ht, depth = cfg["width"], cfg["height"], cfg["depth"]
    tops = []
    n = cfg.get("stems", 3)
    for k in range(n):
        x0 = rng.uniform(-0.1, 0.1)
        tx = ((k - (n - 1) / 2) / max(1, (n - 1) / 2)) * W * rng.uniform(0.18, 0.32) if n > 1 else 0.0
        hk = cfg["stem_h"] * rng.uniform(0.75, 1.1)
        ph = rng.uniform(0, 6)
        pts = []
        for i in range(1, 13):
            t = i / 12
            pts.append(Vector((x0 + tx * t ** 1.3 + 0.05 * math.sin(t * 9 + ph) * (0.4 + t),
                               -0.045 - 0.03 * (0.5 + 0.5 * math.sin(t * 6 + ph * 1.7)), t * hk)))
        low = sk.chain(pts[:5], parent=root, grow=False)          # old wood: no new shoots
        up = sk.chain(pts[5:], parent=low[-1], grow=True)
        tops.append(up[-1])
    if cfg.get("cordon"):                       # parra en cordón: brazos horizontales pegados a la pared
        cz, cr = cfg["cordon"]
        for tp in tops:
            p0 = sk.pos[tp].copy()
            for sgn in (-1, 1):
                xe = sgn * W * cr * rng.uniform(0.8, 1.0)
                arm = [Vector((p0.x + (xe - p0.x) * j / 9, -0.05 - 0.02 * math.sin(j * 1.9 + sgn),
                               p0.z + (cz - p0.z) * min(1.0, j / 3) + 0.06 * math.sin(j * 1.3 + sgn)))
                       for j in range(1, 10)]
                sk.chain(arm, parent=tp, grow=True)
    if cfg.get("mode") == "pergola":
        zw, L = cfg["wire_z"], cfg["reach"]
        for xa in cfg["arms_x"]:
            tp = tops[rng.randrange(len(tops))]
            p0 = sk.pos[tp]
            arm = [p0.lerp(Vector((xa, -0.3, zw)), j / 3) for j in range(1, 4)]
            arm += [Vector((xa + 0.05 * math.sin(j * 1.7), -0.3 - L * j / 8, zw + 0.03 * math.sin(j * 2.3)))
                    for j in range(1, 9)]
            sk.chain(arm, parent=tp, grow=True)
    att = []
    gap = cfg.get("gaps", 0.25)
    while len(att) < cfg["attractors"]:
        if cfg.get("mode") == "pergola":
            x = rng.uniform(-cfg["half_x"], cfg["half_x"])
            y = rng.uniform(-cfg["reach"] - 0.25, -0.15)
            hang = rng.random() < 0.12
            z = rng.uniform(cfg["wire_z"] - 0.65, cfg["wire_z"] - 0.1) if hang else \
                rng.uniform(cfg["wire_z"] - 0.05, cfg["wire_z"] + cfg.get("canopy", 0.4))
            q = Vector((x * 0.9, y * 0.9, 0.0))
        else:
            z = rng.uniform(cfg["floor"], Ht)
            tz = (z - cfg["floor"]) / max(0.1, Ht - cfg["floor"])
            f0 = cfg.get("fan0", 0.3)
            half = 0.5 * W * (f0 + (1 - f0) * min(1.0, tz * 1.5)) * (1.0 + 0.22 * _mn.noise(Vector((z * 0.9, 0, 0)) + seed))
            x = rng.uniform(-half, half)
            y = -rng.uniform(0.05, depth)
            gf = cfg.get("gap_freq", 1.1)
            q = Vector((x * gf, 0.0, z * gf))
        p = Vector((x, y, z))
        if _mn.noise(q + seed) < gap - 0.5:      # holes in the foliage (~gap of the area: the wall / sky shows)
            continue
        att.append(p)
    if cfg.get("mode") != "pergola":                                 # shoots hanging over the top edge
        for k in range(cfg.get("hang", 5)):
            x = rng.uniform(-0.42, 0.42) * W
            zt = Ht - rng.uniform(0.0, 0.5)
            L = rng.uniform(0.6, 1.3)
            for j in range(10):
                att.append(Vector((x + rng.gauss(0, 0.08), -rng.uniform(0.12, depth + 0.1), zt - L * j / 9)))
    sk.colonize(att, di=0.5, dk=0.13, D=0.08, iters=150, rng=rng, tropism=(0, 0, cfg.get("tropism", 0.02)))
    sk.finalize(r_tip=0.0045, exp=2.35, smooth=2)
    sk.r *= cfg["trunk_r"] / max(1e-4, sk.r[root])
    nn = len(sk.pos)
    limb = list(range(nn))
    for i in range(nn):
        j = i
        while sk.parent[j] >= 0 and sk.r[j] < 0.02:
            j = sk.parent[j]
        limb[i] = j
    sk.limb = limb
    sk.maxdepth = float(max(sk.depth.max(), 1e-3))
    return sk


def build_climber(name, cfg):
    rng = random.Random(cfg["seed"])
    sp = cfg["species"]
    m_leaf = plants.species_material(name, sp)
    m_bark = _bark("vine" if sp == "vine" else "almond")
    sk = _climber_skeleton(rng, cfg)
    nn = len(sk.pos)
    if cfg.get("mode") == "pergola":
        hx, R, zw = cfg["half_x"], cfg["reach"], cfg["wire_z"]
        tcfg = dict(crown_c=(0.0, -R / 2 - 0.1, zw + 0.1), crown_r=(hx + 0.3, R / 2 + 0.35, 0.55),
                    crown_floor=zw - 0.7, r_twig=0.012, card_out=0.15, card_roll=30)
    else:
        W, Ht, dp = cfg["width"], cfg["height"], cfg["depth"]
        tcfg = dict(crown_c=(0.0, -dp * 0.5, (cfg["floor"] + Ht) / 2), crown_r=(W / 2 + 0.25, dp * 0.6 + 0.06,
                    (Ht - cfg["floor"]) / 2 + 0.35), crown_floor=cfg["floor"], r_twig=0.012, card_out=0.12,
                    card_roll=35, card_jitter=0.35)
    kdt = F.kd(sk.pos)
    fields = trees._veg_fields(tcfg, sk, kdt)
    parts = F.tubes(sk, m_bark, r_min=0.011, sides_fn=lambda r: 8 if r > 0.04 else 5 if r > 0.02 else 4)
    if cfg.get("mode") == "pergola":                 # galvanised posts + wires (the "emparrado")
        m_st = _metal(name)
        for sx in (-1, 1):
            parts.append(geo.tube("post", [Vector((sx * (hx + 0.1), -R - 0.1, z)) for z in (0.0, zw * 0.5, zw + 0.05)],
                                  0.03, 8, mat=m_st))
        for xw in [(-hx + 2 * hx * i / 4) for i in range(5)]:
            parts.append(geo.tube("wire", [Vector((xw, -0.02, zw)), Vector((xw, -R / 2, zw - 0.02)),
                                           Vector((xw, -R - 0.1, zw))], 0.004, 4, mat=m_st))
        parts.append(geo.tube("wire", [Vector((-hx - 0.1, -R - 0.1, zw)), Vector((hx + 0.1, -R - 0.1, zw))], 0.005, 4,
                              mat=m_st))
    for p in parts:
        core.apply_transform(p)
        F.set_attrs(p, fields)
        p["texel_weight"] = 1.0
    st_cards = rng.getstate()
    leaves = trees._cards(rng, tcfg, sk, name + "_cards", m_leaf, cfg["n_cards"], cfg["card"], cfg["cells"])

    def flatten(ob):
        # a wall climber stays pressed to the wall: cards that stick out past depth + 8 cm are squashed back (x0.3)
        # and none goes into the wall (y > -2 cm)
        if cfg.get("mode") == "pergola":
            return ob
        lim = cfg["depth"] + 0.08
        for v in ob.data.vertices:
            y = v.co.y
            if y < -lim:
                y = -lim - (-lim - y) * 0.3
            v.co.y = min(y, -0.02)
        return ob
    flatten(leaves)
    extra = [leaves]
    if cfg.get("bunches"):                         # grape bunches: 2 crossed hanging cards (atlas cell 2)
        cb = F.Cards()
        zmax = (cfg["wire_z"] if cfg.get("mode") == "pergola" else cfg["height"] - 0.3)
        cand = [i for i in range(nn) if sk.r[i] < 0.012 and sk.pos[i].z < zmax and sk.pos[i].y < -0.1]
        rng.shuffle(cand)
        for i in cand[:cfg["bunches"]]:
            p = sk.pos[i]
            s = rng.uniform(0.2, 0.26)
            ph = rng.random()
            for kk in range(2):
                Zb = Matrix.Rotation(math.radians(90 * kk + rng.uniform(-20, 20)), 3, "Z") @ Vector((0, -1, 0))
                cb.card(p, Vector((0, 0, -1)), Zb, s, 2, lambda co, Zc: Vector((0, -0.6, -0.8)).normalized(),
                        lambda co, t, ph=ph: (0.1, 0.4 + 0.3 * t, 0.15 * t, ph, 0.7), bend=0.0, curve=0.0)
        extra.append(cb.to_object(name + "_bunches", m_leaf))

    def lod1(baked, ex):
        lo = core.duplicate(baked, name + "_LOD1_wood")
        core.decimate(lo, 0.3)
        core.apply_modifiers(lo)
        cards = flatten(trees.lod1_cards(st_cards, dict(tcfg, n_cards=cfg["n_cards"], card=cfg["card"]), sk,
                                         name + "_LOD1_cards", m_leaf, cfg["cells"]))
        from lib import bake as _b
        _b.strip_uv(cards, keep=("UVMap",))
        return core.join([lo, cards], name + "_LOD1")

    return kit.standard(name, parts, 512, "wood", "vegetation", col=None, groups={}, extra_parts=extra,
                        pivot="origin", lod1=lod1, extras=dict(lod_dist=cfg.get("lod_dist", 26), wind=1, foliage=sp),
                        bake_kw=dict(ao_dist=0.2, samples_ao=32))


WALL_NOTE = (" Wall plane = local z 0 (glTF), the plant grows toward +Z, flat against the wall; pivot = foot of the "
             "stems at the wall. No collider.")
CLIMBERS = {
    "bougainvillea_wall_01": (dict(seed=231, species="bougainvillea", width=3.3, height=3.7, depth=0.38, stems=4,
                                   stem_h=2.3, floor=0.55, trunk_r=0.05, attractors=1000, hang=7, gaps=0.3,
                                   n_cards=600, card=(0.3, 0.4), cells=[0, 1, 2, 3, 2, 3]),
                              "Bougainvillea on a whitewashed facade: 4 twisted stems from the wall foot fanning to "
                              "~3.3 m x 3.7 m, 15-40 cm deep, magenta bracts, shoots hanging from the top, gaps."),
    "bougainvillea_wall_02": (dict(seed=232, species="bougainvillea", width=2.4, height=2.9, depth=0.3, stems=3,
                                   stem_h=1.8, floor=0.4, trunk_r=0.04, attractors=760, hang=5, gaps=0.36,
                                   n_cards=440, card=(0.3, 0.4), cells=[0, 1, 2, 3, 2, 3]),
                              "Smaller bougainvillea (~2.4 m x 2.9 m, 30 cm deep), 3 stems, more open."),
    "grapevine_wall_01": (dict(seed=241, species="vine", width=4.0, height=3.3, depth=0.42, stems=2, stem_h=2.2,
                               floor=1.0, trunk_r=0.065, attractors=900, hang=6, gaps=0.3, n_cards=420,
                               card=(0.42, 0.56), cells=[0, 1, 3], bunches=10, tropism=0.0),
                          "Grapevine (parra) trained on a facade: 2 twisted trunks from the wall foot fanning to "
                          "~4 m x 3.3 m, 40 cm deep, 10 hanging bunches, canes hanging over the top."),
    "grapevine_wall_02": (dict(seed=242, species="vine", width=3.2, height=2.9, depth=0.32, stems=1, stem_h=1.75,
                               floor=1.15, trunk_r=0.06, attractors=760, hang=6, gaps=0.3, gap_freq=1.9, fan0=0.8,
                               cordon=(1.95, 0.46), n_cards=330, card=(0.42, 0.56), cells=[0, 1, 3], bunches=7,
                               tropism=0.0),
                          "Grapevine trained as a T on a facade (parra en cordón, typical over a door): one twisted "
                          "trunk to ~1.9 m, two horizontal cordons along the wall, leafy band ~3.2 m x 1.7 m, "
                          "30 cm deep, canes hanging, 7 bunches."),
}


def _make_climber(pid, cfg, desc):
    @kit.prop(pid, surface="wood", category="vegetation", render=WALL_REND)
    def _fn():
        root = build_climber(pid, cfg)
        return {"root": root, "collider": None, "attributes": True, "notes": desc + WALL_NOTE}
    _fn.__name__ = pid
    return _fn


for _pid, (_cfg, _desc) in CLIMBERS.items():
    _make_climber(_pid, _cfg, _desc)


@kit.prop("grapevine_pergola_01", surface="wood", category="vegetation",
          render=dict(floor="cobble", views=[dict(az=215, elev=14, margin=1.1), dict(suffix="_low", az=170, elev=-4,
                                                                                      margin=1.1)]))
def grapevine_pergola_01():
    root = build_climber("grapevine_pergola_01", dict(
        seed=245, species="vine", mode="pergola", width=3.4, height=2.6, depth=0.4, stems=2, stem_h=2.3,
        wire_z=2.45, reach=3.0, half_x=1.6, arms_x=(-1.2, -0.4, 0.4, 1.2), canopy=0.4, trunk_r=0.07,
        attractors=1400, gaps=0.28, n_cards=700, card=(0.42, 0.56), cells=[0, 1, 3], bunches=18, tropism=0.0,
        lod_dist=30))
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Emparrado: grapevine trained over horizontal wires (2.45 m) on two galvanised posts, ~3.4 m "
                     "wide x 3.1 m out from the wall; flat leaf canopy with gaps (dappled shade), 18 hanging bunches. "
                     "Wall plane = local z 0 (glTF), the pergola extends toward +Z; pivot = trunk foot at the wall. "
                     "No collider (posts 6 cm)."}


def _wall_ring(name, r_ring, y_c, z):
    iron = mats.painted_metal(name + "_iron", (0.05, 0.05, 0.05), rough=0.55, wear=0.3, rust_amt=0.35)
    pts = [Vector((math.cos(a) * r_ring, y_c + math.sin(a) * r_ring, z)) for a in
           [math.tau * i / 20 for i in range(20)]]
    ring = geo.tube("ring", pts, 0.006, 5, mat=iron, closed=True, caps=False)
    bar = geo.tube("bar", [Vector((0, 0.0, z)), Vector((0, y_c + r_ring, z))], 0.007, 5, mat=iron, caps=True)
    plate = geo.box("plate", (0.05, 0.008, 0.08), loc=(0, -0.004, z), mat=iron)
    for o in (ring, bar, plate):
        o["texel_weight"] = 0.3
    return [ring, bar, plate]


def _blue_pot(name):
    terr = (0.55, 0.26, 0.15)
    return mats.smart(name + "_bluepot", (0.07, 0.2, 0.52), 0.5, 0.0, var=0.1,
                      layers=[mats.chips(color=terr, rough=0.85, metal=0.0, amount=0.3, scale=6.0, dh=-0.1),
                              mats.streaks(color=(0.3, 0.25, 0.2), amount=0.3, top=0.24, top_fade=0.5),
                              mats.dirt(amount=0.5, dist=0.03)])


def build_wall_pot(name, species, blue, seed):
    rng = random.Random(seed)
    r_pot, h_pot = 0.12, 0.2
    pot, soil, zs = plants._pot(name, r_pot, h_pot)
    if blue:
        core.set_material(pot, _blue_pot(name))
    yc = -(r_pot + 0.035)
    for o in (pot, soil):
        o.location = (0, yc, -h_pot * 0.86)
    iron = _wall_ring(name, r_pot * 0.97, yc, 0.0)
    for o in [pot, soil] + iron:
        plants._attrs_static(o)
    m_leaf = plants.species_material(name, species)
    cfg = dict(a=0.14, b=0.14, H=0.17 if species == "geranium" else 0.1, e=2.2, zc=0.02, inner=0.3, head=0.12)
    extra = []
    off = Vector((0, yc, 0))
    cards = plants.mound(rng, name + "_cards", m_leaf, cfg, [0, 1], 28 if species == "geranium" else 14,
                         (0.13, 0.18) if species == "geranium" else (0.11, 0.15), z0=0.0, amp=0.12)
    cards.location = off
    extra.append(cards)
    fl = plants.flower_heads(rng, name + "_flowers", m_leaf, cfg, 5 if species == "geranium" else 3, z0=0.0)
    fl.location = off
    extra.append(fl)
    if species == "gitanilla":
        tr = plants.trailing(rng, name + "_trail", m_leaf, 10, r_pot, 0.0, length=(0.3, 0.55))
        tr.location = off
        extra.append(tr)
    for o in extra:
        core.apply_transform(o)

    def lod1(baked, ex):
        lo = core.duplicate(baked, name + "_LOD1_pot")
        core.decimate(lo, 0.35)
        core.apply_modifiers(lo)
        c2 = plants.mound(random.Random(seed + 5), name + "_LOD1_cards", m_leaf, cfg, [0, 1], 12, (0.18, 0.24), z0=0.0,
                          amp=0.12)
        f2 = plants.flower_heads(random.Random(seed + 6), name + "_LOD1_fl", m_leaf, cfg, 3, crossed=False, z0=0.0)
        parts = [c2, f2]
        if species == "gitanilla":
            parts.append(plants.trailing(random.Random(seed + 7), name + "_LOD1_tr", m_leaf, 5, r_pot, 0.0,
                                         length=(0.3, 0.5), card=(0.16, 0.2)))
        from lib import bake as _b
        for p in parts:
            p.location = off
            core.apply_transform(p)
            _b.strip_uv(p, keep=("UVMap",))
        return core.join([lo] + parts, name + "_LOD1")

    return kit.standard(name, [pot, soil] + iron, 512, "concrete", "vegetation", col=None, groups={},
                        extra_parts=extra, pivot="origin", lod1=lod1,
                        extras=dict(lod_dist=16, wind=1, foliage=species), bake_kw=dict(ao_dist=0.08))


@kit.prop("pot_geraniums_wall_01", surface="concrete", category="vegetation",
          render=dict(kind="wall", floor="cobble", views=[dict(az=235, elev=14, margin=1.3)]))
def pot_geraniums_wall_01():
    root = build_wall_pot("pot_geraniums_wall_01", "geranium", True, 61)
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Blue-painted pot with red geraniums hung on a wall ring (patios / whitewashed facades). Pivot = "
                     "wall anchor of the iron bar (wall plane = local z 0, pot toward +Z, rim at the anchor height). "
                     "No collider."}


@kit.prop("pot_gitanilla_wall_01", surface="concrete", category="vegetation",
          render=dict(kind="wall", floor="cobble", views=[dict(az=235, elev=12, margin=1.3)]))
def pot_gitanilla_wall_01():
    root = build_wall_pot("pot_gitanilla_wall_01", "gitanilla", False, 71)
    return {"root": root, "collider": None, "attributes": True,
            "notes": "Terracotta pot with trailing pink gitanillas hung on a wall ring. Pivot = wall anchor (wall plane = "
                     "local z 0, pot toward +Z, strands hang ~0.5 m below the rim). No collider."}
