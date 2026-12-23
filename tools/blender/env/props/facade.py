"""Facade pieces of a whitewashed village street (Albanchez set): cast-iron wall lantern on a scroll bracket, electricity
meter cabinets, twisted cable bundles with their clips and a junction box, an old yagi antenna, whitewashed chimneys,
a wall mailbox, a bead door curtain and a folding tube chair.

Original designs, no brands. Wall pieces are modelled against the wall plane y = 0 and grow towards -Y (the viewer),
so in the GLB the wall is z = 0 and the piece looks at +Z.
Look-dev without baking: FAC_PV=<id> blender ... -P _cache/veh_dev/pv.py -- <id> <out> fn=props.facade:pv ..."""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib import core, export, geo, kit, mats

TAU = math.tau
IRON = (0.020, 0.020, 0.022)
LAMP_LIGHT = (1.0, 0.72, 0.40)
PARTS = {}          # id -> parts builder (look-dev previews)


# =========================================================================== helpers
def W(w, h, x=0.0):
    """Wall coordinates: w = distance from the wall, h = height, x = along the wall."""
    return Vector((x, -w, h))


def crv(pts, n):
    """Catmull-Rom resample of a polyline (uniform parameter) to n points."""
    P = [Vector(p) for p in pts]
    m = len(P) - 1
    if m < 2:
        return [P[0].lerp(P[-1], k / (n - 1)) for k in range(n)]
    out = []
    for k in range(n):
        t = k / (n - 1) * m
        i = min(int(t), m - 1)
        u = t - i
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, m)]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return out


def taper(n, r0, r1, p=1.0):
    return [r0 + (r1 - r0) * (k / (n - 1)) ** p for k in range(n)]


def volute(cw, ch, r0, r1, a0, turns, n, x=0.0):
    """Spiral in the plane perpendicular to the wall: starts at radius r0 / angle a0 (deg) and winds `turns` times
    (sign = direction) down to radius r1."""
    out = []
    for k in range(n):
        t = k / (n - 1)
        a = math.radians(a0) + turns * TAU * t
        r = r0 + (r1 - r0) * t ** 0.85
        out.append(W(cw + r * math.cos(a), ch + r * math.sin(a), x))
    return out


def rot_x(ob, deg):
    ob.data.transform(Matrix.Rotation(math.radians(deg), 4, "X"))
    return ob


def move(ob, v):
    ob.data.transform(Matrix.Translation(Vector(v)))
    return ob


def mesh(name, verts, faces, mat=None, smooth=None, uvs=None):
    """Mesh from raw data. uvs: per-face list of per-corner (u, v) in metres (marks the part as own-UV)."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    uvl = bm.loops.layers.uv.new("UVMap") if uvs else None
    for k, f in enumerate(faces):
        try:
            bf = bm.faces.new([vs[i] for i in f])
        except ValueError:
            continue
        if uvs:
            for lp, uv in zip(bf.loops, uvs[k]):
                lp[uvl].uv = uv
    bm.normal_update()
    ob = core.obj_from_bmesh(name, bm, mat)
    if smooth is not None:
        core.smooth(ob, smooth)
    ob["uv_mode"] = "own" if uvs else "smart"
    return ob


def leaves(name, n, radius, z0, height, width, lean, mat, start=0.0, ridge=0.004, belly=1.2):
    """Ring of cast palmettes (pierced crest): pointed leaves standing on a circle, leaning outwards."""
    verts, faces = [], []
    for i in range(n):
        a = start + i * TAU / n
        rad = Vector((math.cos(a), math.sin(a), 0))
        tan = Vector((-math.sin(a), math.cos(a), 0))
        up = (Vector((0, 0, 1)) * math.cos(lean) + rad * math.sin(lean))
        nor = up.cross(tan) * -1.0
        o = rad * radius + Vector((0, 0, z0))
        b = len(verts)
        w = width / 2
        verts += [o - tan * w, o + tan * w, o + tan * w * belly + up * height * 0.45, o + up * height,
                  o - tan * w * belly + up * height * 0.45, o + nor * ridge, o + up * height * 0.5 + nor * ridge * 1.6]
        faces += [(b, b + 5, b + 6, b + 4), (b + 5, b + 1, b + 2, b + 6), (b + 4, b + 6, b + 3), (b + 6, b + 2, b + 3),
                  (b + 1, b, b + 4, b + 3, b + 2)]
    ob = mesh(name, verts, faces, mat, smooth=50)
    core.recalc_normals(ob)
    return ob


def iron_mat(name, rust=0.07, dust=0.14):
    """Black enamelled cast iron seen from close: orange-peel paint, chips to grey primer, rust creeping from the joints."""
    under = (0.17, 0.165, 0.16)
    return mats.smart(name, IRON, 0.40, 0.0, micro=0.07, micro_scale=260.0, var=0.25, var_scale=6.0, layers=[
                          mats.chips(color=under, amount=0.07, metal=0.6, scale=22.0, edge_boost=0.2),
                          mats.edge_wear(color=under, amount=0.05, metal=0.8, radius=0.003),
                          mats.rust(amount=rust, tex="rust_coarse_01", tex_scale=0.35, edge_boost=0.15, scale=9.0,
                                    tint=(0.6, 0.45, 0.38)),
                          mats.streaks(color=(0.16, 0.10, 0.07), amount=0.15),
                          mats.dirt(amount=0.5, dist=0.03),
                          mats.dust(amount=dust, scale=30.0, color=(0.22, 0.205, 0.185))])


def cable_mat(name, color=(0.012, 0.012, 0.013), rough=0.55, dust=0.5):
    """Sun-baked black PVC sheath: chalky grey bloom on top, dust."""
    return mats.smart(name, color, rough, 0.0, var=0.25, var_scale=9.0, micro=0.03, micro_scale=300.0, bevel=0.0, layers=[
        mats.mask_layer(lambda nb, st: nb.mul(nb.up(-0.2, 0.9), nb.mr(nb.noise(scale=25.0, detail=5)[0], 0.3, 0.75)),
                        (0.04, 0.04, 0.043), 0.65),
        mats.dirt(amount=0.4, dist=0.02, color=(0.07, 0.065, 0.055)),
        mats.dust(amount=dust * 0.4, scale=18.0, color=(0.17, 0.155, 0.135))])


# =========================================================================== wall lantern on a cast scroll bracket
def _lantern_parts(name):
    m_iron = iron_mat(name + "_iron")
    m_cable = cable_mat(name + "_cable")
    m_bulb = mats.smart(name + "_bulb", (0.86, 0.84, 0.76), 0.35, 0.0, bevel=0.0, layers=[mats.dust(amount=0.5)])
    m_brass = mats.smart(name + "_socket", (0.30, 0.27, 0.22), 0.5, 0.4, bevel=0.0, layers=[mats.dirt(amount=0.6, dist=0.03)])

    def glass_alpha(nb, st):
        # grime that the rain leaves on the panes: thicker at the bottom and in the corners, vertical runs
        z = nb.sep(nb.P())[2]
        low = nb.mr(z, 0.50, 0.30, smooth=True)
        n1, _ = nb.noise(scale=14.0, detail=6, rough=0.65)
        run, _ = nb.noise(nb.vscale(nb.P(), (60, 60, 4)), scale=1.0, detail=3)
        spots = nb.mr(nb.voronoi(scale=90.0)[0], 0.22, 0.05)
        d = nb.clamp01(nb.add(nb.add(nb.mul(low, 0.6), nb.mul(nb.mr(n1, 0.3, 0.75), 0.55)),
                              nb.add(nb.mul(nb.mr(run, 0.5, 0.8), 0.35), nb.mul(spots, 0.25))))
        edge = nb.mr(nb.ao(0.035, 12), 0.95, 0.55)
        d = nb.clamp01(nb.add(d, nb.mul(edge, 0.6)))
        st.col = nb.mixc(d, st.col, (0.46, 0.42, 0.34))
        st.rough = nb.mixf(d, st.rough, 0.85)
        st.alpha = nb.mixf(d, 0.20, 0.86)
    m_glass = mats.smart(name + "_pane", (0.72, 0.76, 0.72), 0.08, 0.0, var=0.0, bevel=0.0, group="glass",
                         layers=[mats.custom(glass_alpha)])
    m_glass.use_backface_culling = True

    parts = []
    # ---- wall plate with a raised spine and two hex bolts
    plate = geo.extrude("plate", geo.rounded_rect_pts(0.078, 0.62, 0.036, seg=3, cy=-0.02), 0.014, m_iron, plane="XZ",
                        bevel=0.004, seg=1)
    spine = geo.extrude("spine", geo.rounded_rect_pts(0.040, 0.52, 0.02, seg=3, cy=-0.02), 0.022, m_iron, plane="XZ",
                        bevel=0.005, seg=1)
    parts += [plate, spine]
    for h in (0.255, -0.295):
        b = geo.lathe("bolt", [(0.0105, 0.0), (0.0105, 0.006), (0.008, 0.009), (0.0, 0.0095)], segs=6, mat=m_iron,
                      smooth_angle=30)
        parts.append(move(rot_x(b, 90), W(0.014, h)))
    # ---- main arm: leaves the plate high, sweeps down and turns up into the stem that carries the cup
    n = 22
    arm = crv([W(0.014, 0.125), W(0.11, 0.146), (W(0.22, 0.125)), W(0.31, 0.074), W(0.372, 0.022), W(0.418, 0.004),
               W(0.445, 0.034), W(0.44, 0.092)], n)
    parts.append(geo.tube("arm", arm, 0.016, 8, m_iron, radii=taper(n, 0.0175, 0.0135)))
    n = 14
    brace = crv([W(0.014, -0.275), W(0.062, -0.212), W(0.112, -0.122), W(0.182, -0.05), W(0.272, -0.012),
                 W(0.352, 0.0), W(0.41, 0.002)], n)
    parts.append(geo.tube("brace", brace, 0.013, 8, m_iron, radii=taper(n, 0.0145, 0.011)))
    # ---- infill: ring, four volutes and the collars that tie them
    ring = [W(0.205 + 0.056 * math.cos(a), 0.036 + 0.056 * math.sin(a)) for a in [k * TAU / 16 for k in range(16)]]
    parts.append(geo.tube("ring", ring, 0.0085, 6, m_iron, closed=True))
    for cw, ch, r0, a0, turns, nn, r_a, r_b in (
            (0.076, 0.012, 0.066, 100, -1.3, 17, 0.011, 0.0065),        # big scroll in the corner, under the arm
            (0.318, 0.018, 0.036, 150, 1.25, 15, 0.0095, 0.006),        # small scroll after the ring
            (0.052, -0.125, 0.042, -60, 1.25, 15, 0.0095, 0.006),       # between plate and brace
            (0.082, 0.214, 0.054, -95, -1.25, 16, 0.0105, 0.006)):      # crest on top of the arm
        pts = volute(cw, ch, r0, r0 * 0.16, a0, turns, nn)
        parts.append(geo.tube("volute", pts, r_a, 6, m_iron, radii=taper(nn, r_a, r_b)))
    for w, h in ((0.146, 0.036), (0.262, 0.036)):
        c = geo.lathe("collar", [(0.0, -0.012), (0.013, -0.007), (0.013, 0.007), (0.0, 0.012)], segs=6, mat=m_iron)
        parts.append(move(c, W(w, h)))
    drop = geo.lathe("drop", [(0.0, -0.062), (0.007, -0.054), (0.012, -0.038), (0.008, -0.022), (0.011, -0.014),
                              (0.006, -0.006), (0.006, 0.004)], segs=6, mat=m_iron)
    parts.append(move(drop, W(0.418, -0.008)))
    # ---- cup on the stem
    LW, LH = 0.44, 0.092                       # lantern axis / base height
    cup = geo.lathe("cup", [(0.0, -0.004), (0.022, -0.002), (0.054, 0.022), (0.056, 0.03), (0.044, 0.035),
                            (0.024, 0.047), (0.021, 0.06), (0.027, 0.069), (0.019, 0.08)], segs=10, mat=m_iron)
    parts.append(move(cup, W(LW, LH)))
    # ---- lantern (heights from its base z0)
    z0 = LH + 0.075
    y0, y1, r0, r1 = 0.15, 0.44, 0.104, 0.176
    lp = []
    g = math.radians(30)                      # a flat pane looks at the street
    for i in range(6):
        a = g + i * TAU / 6
        d3 = lambda r_, h_: Vector((r_ * math.cos(a), r_ * math.sin(a), h_))  # noqa: E731
        claw = crv([d3(0.016, 0.0), d3(0.05, 0.004), d3(0.092, 0.04), d3(0.112, 0.095), d3(r0 + 0.002, y0 - 0.004)], 8)
        lp.append(geo.tube("claw", claw, 0.007, 4, m_iron, radii=taper(8, 0.0085, 0.0065), smooth_angle=80))
        lp.append(geo.tube("rib", [d3(r0, y0 - 0.004), d3(r1, y1 + 0.004)], 0.0075, 4, m_iron, smooth_angle=30,
                           up_hint=(math.cos(a), math.sin(a), 0.0)))
    lp.append(geo.lathe("lring", [(r0 - 0.013, y0 - 0.009), (r0 + 0.011, y0 - 0.011), (r0 + 0.014, y0 + 0.006),
                                  (r0 - 0.008, y0 + 0.012), (r0 - 0.013, y0 - 0.009)], segs=6, start=g, mat=m_iron,
                        smooth_angle=30))
    gv, gf, guv = [], [], []
    for i in range(6):
        a, c = g + i * TAU / 6, g + (i + 1) * TAU / 6
        b = len(gv)
        gv += [(math.cos(a) * (r0 - 0.004), math.sin(a) * (r0 - 0.004), y0 + 0.006),
               (math.cos(c) * (r0 - 0.004), math.sin(c) * (r0 - 0.004), y0 + 0.006),
               (math.cos(c) * (r1 - 0.004), math.sin(c) * (r1 - 0.004), y1), (math.cos(a) * (r1 - 0.004), math.sin(a) * (r1 - 0.004), y1)]
        gf.append((b, b + 1, b + 2, b + 3))
    pane = mesh("pane", gv, gf, m_glass, smooth=10)
    core.recalc_normals(pane)
    lp.append(pane)
    lp.append(geo.lathe("tring", [(r1 - 0.024, y1 - 0.01), (r1 + 0.012, y1 - 0.012), (r1 + 0.021, y1 - 0.002),
                                  (r1 + 0.021, y1 + 0.008), (r1 + 0.012, y1 + 0.017),
                                  (r1 + 0.004, y1 + 0.03)], segs=24, mat=m_iron))
    lp.append(leaves("gallery", 18, r1 + 0.016, y1 + 0.014, 0.066, 0.046, math.radians(18), m_iron,
                     start=TAU / 36, belly=1.12))
    lp.append(geo.lathe("dome", [(r1 + 0.004, y1 + 0.026), (r1 - 0.014, y1 + 0.05), (r1 - 0.046, y1 + 0.084),
                                 (0.09, y1 + 0.118), (0.056, y1 + 0.138), (0.045, y1 + 0.158),
                                 (0.059, y1 + 0.174), (0.05, y1 + 0.19),
                                 (0.0, y1 + 0.196)], segs=24, mat=m_iron))
    rc = (r1 - 0.02) / math.cos(TAU / 24)
    ceil = mesh("ceiling", [(rc * math.cos(k * TAU / 12), rc * math.sin(k * TAU / 12), y1 - 0.004) for k in range(12)],
                [tuple(range(11, -1, -1))], m_iron, smooth=30)
    lp.append(ceil)
    lp.append(leaves("crown", 8, 0.05, y1 + 0.186, 0.05, 0.03, math.radians(20), m_iron, ridge=0.003))
    lp.append(geo.lathe("knob", [(0.01, y1 + 0.19), (0.009, y1 + 0.212), (0.019, y1 + 0.226),
                                 (0.019, y1 + 0.236), (0.008, y1 + 0.25), (0.0, y1 + 0.262)], segs=6, mat=m_iron))
    # lamp holder hanging from the dome with an opal bulb
    lp.append(geo.lathe("socket", [(0.0, y1 + 0.1), (0.02, y1 + 0.1), (0.022, y1 + 0.01), (0.018, y1 - 0.03),
                                   (0.0, y1 - 0.03)][::-1], segs=6, mat=m_brass))
    lp.append(geo.lathe("bulb", [(0.0, y1 - 0.15), (0.014, y1 - 0.146), (0.026, y1 - 0.132), (0.031, y1 - 0.112),
                                 (0.028, y1 - 0.085), (0.018, y1 - 0.055), (0.015, y1 - 0.03)], segs=10, mat=m_bulb,
                        smooth_angle=80))
    for p in lp:
        move(p, W(LW, z0))
    parts += lp
    # ---- feed cable: out of the wall above the plate, down to the arm, along it and up into the cup
    xs = 0.013
    top = [W(0.004, 0.318, 0.058), W(0.02, 0.312, 0.058), W(0.026, 0.27, 0.054), W(0.02, 0.2, 0.046),
           W(0.026, 0.158, 0.03)]
    along = [p + Vector((xs, 0, 0)) + Vector((0, 0.004, 0.0185)) for p in arm[1:17]]
    # on the rising stem the cable moves to the wall side of the arm and enters the cup from below
    tail = [W(0.412, 0.03, xs * 0.6), W(0.418, 0.07, 0.006), W(0.424, 0.098, 0.004)]
    cable = crv(top, 8) + along + crv([along[-1]] + tail, 6)[1:]
    parts.append(geo.tube("feed", cable, 0.0045, 4, m_cable, smooth_angle=88))
    for k in (4, 13):
        c = arm[k] + Vector((xs * 0.35, 0, 0.006))
        t = (arm[k + 1] - arm[k - 1]).normalized()
        nrm = Vector((1, 0, 0))
        bb = t.cross(nrm)
        tie = [c + (nrm * math.cos(a) * 0.024 + bb * math.sin(a) * 0.026) for a in [j * TAU / 7 for j in range(7)]]
        parts.append(geo.tube("tie", tie, 0.003, 3, m_cable, closed=True))
    gland = geo.lathe("gland", [(0.0, 0.0), (0.013, 0.0), (0.013, 0.008), (0.009, 0.012), (0.009, 0.02), (0.0, 0.02)],
                      segs=6, mat=m_cable)
    parts.append(move(rot_x(gland, 90), W(0.0, 0.318, 0.058)))
    for p in parts:
        p["texel_weight"] = 1.0
    pane["texel_weight"] = 0.8
    return parts, (LW, z0 + 0.30)


@kit.prop("wall_lantern_forja_01", surface="metal", category="building",
          render=dict(floor="cobble", kind="wall", lift=2.4,
                      views=[dict(az=222, elev=4, margin=1.15),
                             dict(suffix="_cerca", az=235, elev=2, target=(0, -0.42, 2.95), dist=1.0)]))
def wall_lantern_forja_01():
    name = "wall_lantern_forja_01"
    parts, (lw, lz) = _lantern_parts(name)
    col = export.col_boxes([((0, -0.44, 0.52), (0.40, 0.40, 0.72)), ((0, -0.21, -0.02), (0.08, 0.42, 0.62))])
    root = kit.standard(name, parts, 1024, "metal", "building", col=col, lod1_ratio=0.3, pivot="origin",
                        groups={"glass": dict(alpha_mode="BLEND")},
                        bake_kw=dict(ao_dist=0.12, ground=False, alpha=True))
    return {"root": root, "collider": "mesh",
            "lights": [{"type": "point", "pos": [0.0, round(lz, 3), round(lw, 3)], "color": list(LAMP_LIGHT),
                        "intensity": 12.0, "distance": 8.0}],
            "notes": "Farol fernandino de fundicion negra sobre brazo de roleos (vuelo 0.64 m, alto 1.23 m): placa con "
                     "nervio y tornillos, brazo en cuello de cisne, anillo y cuatro volutas, linterna hexagonal de "
                     "vidrios sucios (material _glass, BLEND), galeria calada de 18 palmetas, cupulin y corona, cable "
                     "de alimentacion que sale del muro y baja por el brazo. Pivot = centro de la placa en el plano "
                     "del muro (z=0 glTF), mira a +Z; misma convencion que wall_lantern_01 (la placa va de -0.33 a "
                     "+0.29 m). El punto de luz propuesto esta en el manifiesto (lights)."}


PARTS["wall_lantern_forja_01"] = lambda: _lantern_parts("wall_lantern_forja_01")[0]


# =========================================================================== shared materials for the boxes
def runs(points, width=0.007, length=0.13, color=(0.40, 0.21, 0.09), amount=0.8):
    """Rust tears hanging from the given (x, z) points (screws, hinges) on the faces that look at the street."""
    def f(nb, st):
        x, _, z = nb.sep(nb.P())
        n, _ = nb.noise(nb.vscale(nb.P(), (120, 120, 5)), scale=1.0, detail=3)
        tot = None
        for (x0, z0) in points:
            dx = nb.math("ABSOLUTE", nb.sub(x, x0))
            m = nb.mul(nb.mr(dx, width, width * 0.15),
                       nb.mul(nb.mr(z, z0 - length, z0 - 0.004, smooth=True), nb.mr(z, z0 + 0.003, z0)))
            tot = m if tot is None else nb.maxf(tot, m)
        m = nb.mul(nb.mul(tot, nb.mr(n, 0.2, 0.7, 0.3, 1.0)), amount, clamp=True)
        st.col = nb.mixc(m, st.col, tuple(color))
        st.rough = nb.mixf(m, st.rough, 0.85)
    return f


def sticker(cx, cz, s=0.05):
    """Sun-eaten hazard sticker (yellow square, black triangle outline) on a front face."""
    def f(nb, st):
        x, _, z = nb.sep(nb.P())
        ny = nb.sep(nb.geo.outputs["Normal"])[1]
        front = nb.mr(ny, -0.7, -0.95)
        u = nb.math("ABSOLUTE", nb.sub(x, cx))
        v = nb.sub(z, cz)
        rect = nb.mul(nb.mr(u, s * 0.5, s * 0.5 - 0.0012), nb.mr(nb.math("ABSOLUTE", v), s * 0.5, s * 0.5 - 0.0012))

        def tri(k):
            h = nb.sub(0.34 * s * k, v)
            return nb.mul(nb.mr(nb.sub(nb.mul(h, 0.6), u), 0.0, 0.0012), nb.mr(v, -0.30 * s * k - 0.0012, -0.30 * s * k))
        ring = nb.mul(tri(1.0), nb.sub(1.0, tri(0.62)))
        n, _ = nb.noise(scale=45.0, detail=5, rough=0.7)
        m = nb.mul(nb.mul(rect, front), nb.mr(n, 0.36, 0.5))
        st.col = nb.mixc(nb.mul(m, 0.9), st.col, (0.74, 0.60, 0.20))
        st.col = nb.mixc(nb.mul(nb.mul(m, ring), 0.85), st.col, (0.07, 0.07, 0.07))
        st.rough = nb.mixf(m, st.rough, 0.5)
    return f


def plastic_mat(name, color=(0.80, 0.79, 0.74), sun=0.45, rust_pts=(), grime_z=None, extra=()):
    """Glass-fibre polyester of an outdoor cabinet: off-white, yellowed by the sun, chalky, with rust tears."""
    def yellowing(nb, st):
        n, _ = nb.noise(scale=4.0, detail=5, rough=0.6)
        n2, _ = nb.noise(scale=70.0, detail=3)
        up = nb.up(-0.7, 0.8)
        m = nb.clamp01(nb.mul(nb.add(nb.mul(up, 0.55), nb.mul(nb.mr(n, 0.3, 0.75), 0.75)), sun))
        st.col = nb.mixc(m, st.col, (0.76, 0.64, 0.40))
        st.rough = nb.mixf(m, st.rough, 0.82)
        st.col = nb.mixc(nb.mul(nb.mr(n2, 0.6, 0.8), 0.22), st.col, (0.9, 0.88, 0.82))
    layers = [mats.custom(yellowing)]
    if rust_pts:
        layers.append(runs(rust_pts))
    layers += [mats.streaks(color=(0.24, 0.22, 0.19), amount=0.4), *extra, mats.dirt(amount=0.8, dist=0.025)]
    if grime_z is not None:
        layers.append(mats.grime(height=0.09, amount=0.55, z0=grime_z, color=(0.22, 0.19, 0.15)))
    layers.append(mats.dust(amount=0.6, scale=12.0))
    return mats.smart(name, color, 0.5, 0.0, var=0.05, micro=0.05, micro_scale=180.0, bevel=0.003, layers=layers)


def window_mat(name, cx, cz, w, h):
    """Yellowed inspection window of a meter cabinet with the meter face guessed behind it (opaque bake)."""
    def f(nb, st):
        x, _, z = nb.sep(nb.P())
        u = nb.math("ABSOLUTE", nb.sub(x, cx))
        v = nb.sub(z, cz)
        face = nb.mul(nb.mr(u, w * 0.37, w * 0.34), nb.mul(nb.mr(v, h * 0.36, h * 0.33), nb.mr(v, -h * 0.44, -h * 0.41)))
        lcd = nb.mul(nb.mr(u, w * 0.24, w * 0.22), nb.mul(nb.mr(v, h * 0.24, h * 0.22), nb.mr(v, h * 0.06, h * 0.08)))
        label = nb.mul(nb.mr(u, w * 0.27, w * 0.25), nb.mul(nb.mr(v, -h * 0.12, -h * 0.14), nb.mr(v, -h * 0.34, -h * 0.32)))
        col = nb.mixc(face, (0.035, 0.035, 0.035), (0.50, 0.50, 0.47))
        col = nb.mixc(lcd, col, (0.13, 0.19, 0.13))
        col = nb.mixc(nb.mul(label, 0.8), col, (0.74, 0.74, 0.70))
        n, _ = nb.noise(scale=9.0, detail=5, rough=0.65)
        n2, _ = nb.noise(nb.vscale(nb.P(), (160, 1, 8)), scale=1.0, detail=2)
        haze = nb.clamp01(nb.add(nb.mr(n, 0.3, 0.8, 0.25, 0.7), nb.mul(nb.mr(n2, 0.6, 0.8), 0.2)))
        col = nb.cmul(col, (1.0, 0.86, 0.56))
        st.col = nb.mixc(haze, col, (0.62, 0.53, 0.33))
        st.rough = nb.mixf(haze, 0.10, 0.55)
    return mats.smart(name, (0.5, 0.5, 0.5), 0.12, 0.0, var=0.0, bevel=0.0, layers=[mats.custom(f), mats.dirt(amount=0.7, dist=0.012)])


def corrugated_mat(name, color=(0.30, 0.30, 0.31), pitch=0.0075):
    """Corrugated conduit: the rings are a bump along the tube length (dUV v is metric)."""
    def f(nb, st):
        v = nb.sep(nb.uv("dUV"))[1]
        s = nb.math("SINE", nb.mul(v, TAU / pitch))
        st.h = nb.add(st.h, nb.mul(nb.add(s, 1.0), 0.24))
        st.col = nb.mixc(nb.mr(s, 0.1, -0.9), st.col, tuple(c * 0.4 for c in color))
    return mats.smart(name, color, 0.62, 0.0, var=0.12, bevel=0.0, layers=[
        mats.custom(f), mats.dirt(amount=0.5, dist=0.02), mats.dust(amount=0.55, scale=20.0, color=(0.5, 0.47, 0.4))])


def galv(name, rust=0.35):
    return mats.smart(name, mats.GALV, 0.5, 1.0, tex="metal_plate", tex_mode="tint", tex_scale=1.5, var=0.1, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=6.0, detail=6)[0], 0.45, 0.65), (0.45, 0.46, 0.45), 0.7, 0.8),
        mats.rust(amount=rust, scale=5, tex="rust_coarse_01", tex_scale=0.5, edge_boost=0.6, tint=(0.8, 0.65, 0.55)),
        mats.streaks(color=(0.3, 0.16, 0.08), amount=0.4), mats.dirt(amount=0.6, dist=0.05), mats.dust(amount=0.4)])


def whitewash(name, soot_top=None, rust_from=None, rough=0.9):
    """Lime wash over hand-trowelled render: slightly warm white, grey rain marks; optional soot near soot_top and
    rust wash below rust_from (heights)."""
    layers = [mats.streaks(color=(0.50, 0.46, 0.40), amount=0.45),
              mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=2.2, detail=5, rough=0.6)[0], 0.52, 0.75), (0.74, 0.70, 0.62), 0.92)]
    if rust_from is not None:
        layers.append(mats.streaks(color=(0.45, 0.25, 0.11), amount=0.75, top=rust_from, top_fade=0.45))
    if soot_top is not None:
        layers.append(mats.mask_layer(
            lambda nb, st: nb.mul(nb.mr(nb.sep(nb.P())[2], soot_top - 0.32, soot_top - 0.02, smooth=True),
                                  nb.mr(nb.noise(scale=5.0, detail=5)[0], 0.3, 0.7, 0.25, 0.9)), (0.10, 0.09, 0.08), 0.95))
    layers += [mats.dirt(amount=0.7, dist=0.08, color=(0.30, 0.27, 0.22)), mats.dust(amount=0.35, color=(0.55, 0.50, 0.42))]
    return mats.smart(name, (0.86, 0.855, 0.82), rough, 0.0, tex="white_stucco", tex_mode="tint", bump_tex=0.6, var=0.04,
                      micro=0.08, micro_scale=90.0, bevel=0.012, layers=layers)


def screw(mat, loc, r=0.006):
    s = geo.lathe("screw", [(r, 0.0), (r, 0.002), (r * 0.6, 0.0045), (0.0, 0.005)], segs=6, mat=mat, smooth_angle=50)
    return move(rot_x(s, 90), loc)


def lock(m_body, m_metal, loc, r=0.014):
    """Utility lock: boss with a triangular pin in a round recess, looking at -Y."""
    boss = geo.lathe("lock", [(r * 1.3, 0.0), (r * 1.22, 0.005), (r, 0.008), (r * 0.64, 0.008), (r * 0.6, 0.003),
                              (0.0, 0.003)], segs=12, mat=m_body)
    pin = geo.lathe("lockpin", [(r * 0.44, 0.003), (r * 0.38, 0.0075), (0.0, 0.0075)], segs=3, mat=m_metal,
                    smooth_angle=20)
    return [move(rot_x(boss, 90), loc), move(rot_x(pin, 90), loc)]


def gland(mat, loc, up=1.0, r=0.0155, segs=8):
    g = geo.lathe("gland", [(r, 0.0), (r, 0.012), (r * 0.8, 0.016), (r * 0.8, 0.026), (r * 0.66, 0.028)], segs=segs, mat=mat)
    if up < 0:
        g.data.transform(Matrix.Rotation(math.pi, 4, "X"))
    return move(g, loc)


def bezel(name, cx, cz, w, h, y, mat, r=0.014, seg=2, simple=False):
    pts = [Vector((px, y, pz)) for px, pz in geo.rounded_rect_pts(w, h, r, seg=seg, cx=cx, cy=cz)]
    prof = [(-0.9, -1.0), (0.9, -0.8), (0.9, 0.7), (-0.9, 1.0)] if simple else \
        [(-0.9, -1.0), (0.6, -1.0), (0.9, -0.55), (0.9, 0.7), (0.2, 1.0), (-0.9, 1.0)]
    return geo.tube(name, pts, 0.006, mat=mat, closed=True, up_hint=(0, -1, 0), smooth_angle=45, profile=prof)


# =========================================================================== electricity meter cabinets
def _meter01_parts(name):
    Wd, H, D = 0.215, 0.50, 0.115
    lw, lh = Wd - 0.024, H - 0.034
    scr = [(sx * (lw / 2 - 0.014), sz * (lh / 2 - 0.014)) for sx in (-1, 1) for sz in (-1, 1)]
    hz = (0.16, -0.17)
    hx = -lw / 2 - 0.004
    m_body = plastic_mat(name + "_body", sun=0.5, grime_z=-H / 2,
                         rust_pts=scr + [(hx, hz[0] - 0.02), (hx, hz[1] - 0.02), (0.0, -0.165)],
                         extra=[sticker(0.0, -0.035, 0.058)])
    m_metal = galv(name + "_metal", rust=0.8)
    m_win = window_mat(name + "_window", 0.0, 0.125, 0.1, 0.14)
    m_corr = corrugated_mat(name + "_conduit")
    yf = -D
    parts = [geo.box("body", (Wd, D, H), (0, -D / 2, 0), m_body, bevel=0.016, seg=3),
             geo.box("lid", (lw, 0.013, lh), (0, yf - 0.003, 0), m_body, bevel=0.0065, seg=2),
             geo.box("visor", (Wd + 0.014, D + 0.016, 0.011), (0, -(D + 0.016) / 2, H / 2 + 0.003), m_body, bevel=0.004, seg=1),
             bezel("bezel", 0.0, 0.125, 0.118, 0.158, yf - 0.011, m_body)]
    win = geo.plane("window", 0.104, 0.144, (0.0, yf - 0.0102, 0.125), m_win, plane="XZ")
    parts.append(win)
    parts += lock(m_body, m_metal, (0.0, yf - 0.0095, -0.165))
    for z in hz:
        parts.append(geo.cylinder("hinge", 0.0065, 0.044, 8, loc=(hx, yf - 0.004, z - 0.022), mat=m_body))
    for x, z in scr:
        parts.append(screw(m_metal, (x, yf - 0.0095, z)))
    # conduits: up to the facade wiring and down into the wall
    up = crv([(-0.045, -0.05, H / 2 + 0.02), (-0.047, -0.05, H / 2 + 0.14), (-0.04, -0.047, H / 2 + 0.25),
              (-0.03, -0.03, H / 2 + 0.315), (-0.026, 0.004, H / 2 + 0.335)], 10)
    dn = crv([(0.04, -0.05, -H / 2 - 0.02), (0.043, -0.05, -H / 2 - 0.1), (0.04, -0.04, -H / 2 - 0.165),
              (0.036, 0.004, -H / 2 - 0.19)], 7)
    for nm, pts in (("conduit", up), ("conduit", dn)):
        t = geo.tube(nm, pts, 0.0105, 8, m_corr, smooth_angle=80)
        t["texel_weight"] = 2.2
        parts.append(t)
    parts += [gland(m_body, (-0.045, -0.05, H / 2 + 0.006)), gland(m_body, (0.04, -0.05, -H / 2), up=-1.0)]
    return parts


def _meter02_parts(name):
    Wd, H, D = 0.285, 0.385, 0.15
    lw, lh = Wd - 0.028, H - 0.034
    sx0, sz0, sw, sh, sd = 0.238, 0.082, 0.135, 0.20, 0.088       # side fuse box
    fast = [(lw / 2 - 0.016, 0.115), (lw / 2 - 0.016, -0.115)]
    hx = -lw / 2 - 0.004
    scr2 = [(sx0 + a * (sw / 2 - 0.014), sz0 + a * (sh / 2 - 0.014)) for a in (-1, 1)]
    m_body = plastic_mat(name + "_body", color=(0.77, 0.77, 0.73), sun=0.75, grime_z=-H / 2,
                         rust_pts=fast + [(hx, 0.09), (hx, -0.15)] + scr2 + [(-0.07, -H / 2 + 0.004)],
                         extra=[sticker(0.05, -0.105, 0.052)])
    m_metal = galv(name + "_metal", rust=0.85)
    m_win = window_mat(name + "_window", -0.04, 0.07, 0.125, 0.135)
    m_corr = corrugated_mat(name + "_conduit", color=(0.27, 0.27, 0.28))
    m_pvc = mats.smart(name + "_pvc", (0.42, 0.43, 0.44), 0.55, 0.0, var=0.08, layers=[
        mats.fade(amount=0.2, z0=-0.6, z1=-0.1), mats.streaks(color=(0.2, 0.18, 0.15), amount=0.4),
        mats.dirt(amount=0.6, dist=0.03), mats.dust(amount=0.5)])
    m_dark = mats.smart(name + "_smoke", (0.05, 0.05, 0.055), 0.2, 0.0, var=0.0, bevel=0.0, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=12.0, detail=5)[0], 0.3, 0.8, 0.2, 0.75), (0.36, 0.33, 0.27), 0.6),
        mats.dirt(amount=0.6, dist=0.012)])
    m_cable = cable_mat(name + "_cable")
    yf = -D
    parts = [geo.box("body", (Wd, D, H), (0, -D / 2, 0), m_body, bevel=0.018, seg=3),
             geo.box("lid", (lw, 0.014, lh), (0, yf - 0.003, 0), m_body, bevel=0.007, seg=2),
             geo.box("visor", (Wd + 0.016, D + 0.018, 0.012), (0, -(D + 0.018) / 2, H / 2 + 0.003), m_body, bevel=0.004, seg=1),
             bezel("bezel", -0.04, 0.07, 0.14, 0.15, yf - 0.012, m_body),
             geo.plane("window", 0.126, 0.136, (-0.04, yf - 0.0108, 0.07), m_win, plane="XZ")]
    for x, z in fast:                       # quarter-turn fasteners
        f = geo.lathe("fastener", [(0.015, 0.0), (0.014, 0.005), (0.011, 0.008), (0.006, 0.008), (0.0055, 0.004), (0.0, 0.004)],
                      segs=6, mat=m_metal)
        parts.append(move(rot_x(f, 90), (x, yf - 0.01, z)))
    for z in (0.11, -0.13):
        parts.append(geo.cylinder("hinge", 0.007, 0.05, 6, loc=(hx, yf - 0.004, z - 0.025), mat=m_body))
    # side box with a smoked flap
    ys = -sd
    parts += [geo.box("sbody", (sw, sd, sh), (sx0, -sd / 2, sz0), m_body, bevel=0.012, seg=2),
              geo.box("slid", (sw - 0.018, 0.01, sh - 0.022), (sx0, ys - 0.002, sz0), m_body, bevel=0.004, seg=1),
              bezel("sbezel", sx0, sz0 + 0.02, 0.088, 0.078, ys - 0.008, m_body, r=0.008, seg=1, simple=True),
              geo.plane("sflap", 0.076, 0.066, (sx0, ys - 0.0074, sz0 + 0.02), m_dark, plane="XZ")]
    for x, z in scr2:
        parts.append(screw(m_metal, (x, ys - 0.007, z), r=0.005))
    # link between the boxes, rigid conduit down, corrugated up from the side box, old feed cable up from the cabinet
    link = geo.tube("conduit", [(Wd / 2 - 0.004, -0.05, 0.03), (sx0 - sw / 2 + 0.004, -0.045, 0.03)], 0.0105, 8, m_corr)
    link["texel_weight"] = 2.2
    parts.append(link)
    pipe = geo.tube("pipe", crv([(-0.07, -0.055, -H / 2 - 0.004), (-0.07, -0.055, -H / 2 - 0.2), (-0.07, -0.055, -H / 2 - 0.37),
                                 (-0.07, -0.04, -H / 2 - 0.435), (-0.07, 0.004, -H / 2 - 0.46)], 7), 0.016, 8, m_pvc)
    parts.append(pipe)
    cl = [Vector((-0.07 + math.cos(a) * 0.019, -0.055 + math.sin(a) * 0.019, -H / 2 - 0.2))
          for a in [math.radians(d) for d in (90, 135, 180, 225, 270, 315, 360, 405, 450)]]
    parts.append(geo.tube("saddle", [Vector((-0.089, 0.0, -H / 2 - 0.2))] + [c for c in cl[2:7]] + [Vector((-0.051, 0.0, -H / 2 - 0.2))],
                          0.009, mat=m_metal, up_hint=(0, 0, 1), smooth_angle=50,
                          profile=[(-1, -0.14), (1, -0.14), (1, 0.14), (-1, 0.14)]))
    up = geo.tube("conduit", crv([(sx0, -0.045, sz0 + sh / 2 + 0.02), (sx0 + 0.004, -0.045, sz0 + sh / 2 + 0.13),
                                  (sx0 + 0.012, -0.03, sz0 + sh / 2 + 0.21), (sx0 + 0.016, 0.004, sz0 + sh / 2 + 0.235)], 7),
                  0.0105, 8, m_corr, smooth_angle=80)
    up["texel_weight"] = 2.2
    parts.append(up)
    feed = crv([(-0.08, -0.05, H / 2 + 0.02), (-0.084, -0.045, H / 2 + 0.1), (-0.075, -0.02, H / 2 + 0.2),
                (-0.088, -0.012, H / 2 + 0.31), (-0.08, -0.01, H / 2 + 0.4), (-0.083, 0.004, H / 2 + 0.43)], 8)
    parts.append(geo.tube("feed", feed, 0.0065, 5, m_cable, smooth_angle=80))
    parts += [gland(m_body, (-0.08, -0.05, H / 2 + 0.006), r=0.012, segs=6), gland(m_body, (sx0, -0.045, sz0 + sh / 2 - 0.002), segs=6),
              gland(m_body, (-0.07, -0.055, -H / 2), up=-1.0, r=0.02, segs=6)]
    return parts


def _meter_kit(name, parts, boxes, notes):
    col = export.col_boxes(boxes)
    root = kit.standard(name, parts, 512, "plastic", "building", col=col, lod1_ratio=0.3, pivot="origin",
                        bake_kw=dict(ao_dist=0.08, ground=False))
    return {"root": root, "collider": "box" if len(boxes) == 1 else "mesh", "notes": notes}


@kit.prop("meter_box_01", surface="plastic", category="building",
          render=dict(floor="cobble", kind="wall", lift=1.35, views=[dict(az=235, elev=4, margin=1.3)]))
def meter_box_01():
    name = "meter_box_01"
    return _meter_kit(name, _meter01_parts(name), [((0, -0.06, 0.0), (0.225, 0.125, 0.51))],
                      "Armario de contador estrecho de poliester blanco roto (0.215 x 0.50 x 0.115 m): tapa con mirilla "
                      "amarillenta, cerradura de triangulo, bisagras, pegatina de riesgo comida por el sol, churretes de "
                      "oxido de los tornillos, tubo corrugado que sube (0.33 m) y otro que baja (0.19 m) hasta el muro. "
                      "Pivot = centro de la cara trasera del armario en el plano del muro; mira a +Z.")


@kit.prop("meter_box_02", surface="plastic", category="building",
          render=dict(floor="cobble", kind="wall", lift=1.45, views=[dict(az=238, elev=4, margin=1.25)]))
def meter_box_02():
    name = "meter_box_02"
    return _meter_kit(name, _meter02_parts(name), [((0, -0.08, 0.0), (0.295, 0.16, 0.395)), ((0.238, -0.047, 0.082), (0.14, 0.095, 0.205))],
                      "Armario de contador ancho y mas castigado (0.285 x 0.385 x 0.15 m) con caja de fusibles lateral de "
                      "tapa ahumada (a la derecha, +X), cierres de cuarto de vuelta, tubo rigido gris que baja 0.46 m con "
                      "abrazadera, corrugado que sube de la caja pequena y acometida negra vieja por arriba (0.43 m). "
                      "Pivot = centro de la cara trasera del armario grande en el plano del muro; mira a +Z.")


PARTS["meter_box_01"] = lambda: _meter01_parts("meter_box_01")
PARTS["meter_box_02"] = lambda: _meter02_parts("meter_box_02")


# =========================================================================== twisted cable bundles
BW0 = 0.034            # bundle axis: distance from the wall
PITCH = 0.6            # lay length of the twisted bundle (every piece is a whole number of thirds of a turn)
THIN = Vector((0.0, -0.007, -0.022))   # where the loose thin cable sits (relative to the bundle axis) at piece ends


def _lobes(a=0.0074, n=12, k=3):
    """Outline radius of k touching strands of radius a, sampled at n angles (tip, flank, valley, flank, ...)."""
    c = a / math.sin(math.pi / k)
    out = []
    for i in range(n):
        ph = (i * TAU / n + math.pi / k) % (TAU / k) - math.pi / k
        out.append(max(c * math.cos(ph) + math.sqrt(max(a * a - (c * math.sin(ph)) ** 2, 0.0)), a * 0.98))
    return out


def _axis(L, clips, seed, sag=0.011):
    """Bundle centre line: held at every clip and at the ends, sagging a little in between."""
    rnd = random.Random(seed)
    sup = sorted(set([0.0] + [float(c) for c in clips] + [float(L)]))
    spans = []
    for i in range(len(sup) - 1):
        a, b = sup[i], sup[i + 1]
        spans.append((a, b, sag * (0.55 + 0.9 * rnd.random()) * ((b - a) / 0.7) ** 1.5, rnd.uniform(-1, 1)))

    def f(x):
        for a, b, d, lat in spans:
            if x <= b + 1e-9:
                s = min(max((x - a) / (b - a), 0.0), 1.0)
                k = 4 * s * (1 - s)
                return Vector((x, -(BW0 + 0.004 * lat * k), -d * k))
        return Vector((L, -BW0, 0.0))
    return f


def bundle(name, axis, x0, x1, nseg, mat, cut=0.5, a=0.0074, caps=(True, True)):
    """Twisted three-strand bundle as one lobed tube whose ring turns with the lay (edges follow the helices).
    The UV strip is cut every `cut` metres so a long run keeps its texel density."""
    prof = _lobes(a)
    n = len(prof)
    ring0 = [(prof[i] * math.cos(i * TAU / n), prof[i] * math.sin(i * TAU / n)) for i in range(n)]
    per = sum(math.dist(ring0[i], ring0[(i + 1) % n]) for i in range(n))
    xs = [x0 + (x1 - x0) * j / nseg for j in range(nseg + 1)]
    # the edges are chords of the strand helices: push the rings out so chord and arc straddle the true surface
    comp = 1.0 + 0.5 * (1.0 - math.cos(0.5 * TAU * (x1 - x0) / nseg / PITCH))
    verts, faces, uvs, sharp = [], [], [], set()
    for j, x in enumerate(xs):
        c = axis(x)
        t = (axis(x + 0.005) - axis(x - 0.005)).normalized()
        up = Vector((0, 0, 1))
        nn = (up - t * up.dot(t)).normalized()
        bb = t.cross(nn)
        ph = TAU * x / PITCH
        for i in range(n):
            th = ph + i * TAU / n
            verts.append(c + (nn * math.cos(th) + bb * math.sin(th)) * (prof[i] * comp))
    for j in range(nseg):
        isl = int((xs[j] - x0) / cut + 1e-6)
        uo = isl * (per + 0.03)
        va, vb = xs[j] - x0 - isl * cut, xs[j + 1] - x0 - isl * cut
        for i in range(n):
            i2 = (i + 1) % n
            faces.append((j * n + i, j * n + i2, (j + 1) * n + i2, (j + 1) * n + i))
            u0, u1 = uo + per * i / n, uo + per * (i + 1) / n
            uvs.append([(u0, va), (u1, va), (u1, vb), (u0, vb)])
            if i % 4 == 2:
                sharp.add((j * n + i, (j + 1) * n + i))
    for end, on in ((0, caps[0]), (nseg, caps[1])):
        if on:
            idx = [end * n + i for i in range(n)]
            faces.append(tuple(idx[::-1]) if end == 0 else tuple(idx))
            uvs.append([(-0.05 - ring0[i][0], 0.05 * (1 + end) + ring0[i][1]) for i in (range(n - 1, -1, -1) if end == 0 else range(n))])
    ob = mesh(name, verts, faces, mat, smooth=None, uvs=uvs)
    core.recalc_normals(ob)
    core.smooth(ob, 88)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    for e in bm.edges:
        k = tuple(sorted((e.verts[0].index, e.verts[1].index)))
        if k in sharp:
            e.smooth = False
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def _clip(c, mat, r=0.0195):
    """Saddle clip: strap round the bundle and a stand-off block to the wall."""
    n, w = 12, 0.0075
    verts, faces = [], []
    for k in range(n):
        a = k * TAU / n
        e = Vector((0, math.cos(a), math.sin(a)))
        verts += [c + e * (r + 0.0013) - Vector((w, 0, 0)), c + e * (r + 0.0013) + Vector((w, 0, 0)), c + e * (r - 0.0045)]
    for k in range(n):
        i, j = 3 * k, 3 * ((k + 1) % n)
        faces += [(i, i + 1, j + 1, j), (i + 1, i + 2, j + 2, j + 1), (i + 2, i, j, j + 2)]
    strap = mesh("strap", verts, faces, mat)
    core.recalc_normals(strap)
    core.smooth(strap, 50)
    d = -c.y - r * 0.8
    base = geo.box("clipbase", (0.02, d, 0.017), (c.x, -d / 2, c.z), mat)
    return [strap, base]


def cut_uv(ob, cut=0.5, width=0.03):
    """Cut the UV strip of a geo.tube every `cut` metres of length, so one long cable does not set the texel
    density of the whole atlas (the packer scales every island alike)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        isl = int(min(lp[uvl].uv.y for lp in f.loops) / cut + 1e-6)
        if isl:
            for lp in f.loops:
                lp[uvl].uv = (lp[uvl].uv.x + isl * width, lp[uvl].uv.y - isl * cut)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def thin_tube(pts, mat, r=0.0035):
    """Thin round cable: three-sided tube shaded as a cylinder."""
    return cut_uv(geo.tube("thin", pts, r, 3, mat, smooth_angle=150), 0.5, 2 * TAU * r + 0.02)


def _thin(axis, L, clips, seed, mat, r=0.0035, step=None):
    """Loose telephone cable tied under the bundle: follows it at the clips, droops smoothly in between."""
    rnd = random.Random(seed * 7 + 1)
    step = step or (0.085 if L <= 2.01 else 0.11)
    sup = sorted(set([0.0] + [float(c) for c in clips] + [float(L)]))
    pts = []
    for i in range(len(sup) - 1):
        a, b = sup[i], sup[i + 1]
        droop = rnd.uniform(0.004, 0.03) * min((b - a) / 0.7, 1.2)
        out = rnd.uniform(-0.004, 0.006)
        skew = rnd.uniform(-0.25, 0.25)
        n = max(5, round((b - a) / step), math.ceil(227.0 * droop / (b - a)))    # bends of 5 degrees at most
        for k in range(n):
            s = k / n
            g = math.sin(math.pi * s) ** 2 * (1.0 + skew * math.cos(math.pi * s))
            pts.append(axis(a + (b - a) * s) + THIN + Vector((0, -out * g, -droop * g)))
    pts.append(axis(L) + THIN)
    return thin_tube(pts, mat, r)


def _bundle_parts(name, L, clips, nseg, seed):
    m_cable = cable_mat(name + "_cable")
    m_thin = cable_mat(name + "_thin", color=(0.02, 0.02, 0.022), rough=0.45, dust=0.35)
    m_clip = mats.smart(name + "_clip", (0.03, 0.03, 0.033), 0.45, 0.0, var=0.1, bevel=0.002, layers=[
        mats.dirt(amount=0.4, dist=0.02), mats.dust(amount=0.3, scale=20.0)])
    axis = _axis(L, clips, seed)
    parts = [bundle("bundle", axis, 0.0, L, nseg, m_cable), _thin(axis, L, clips, seed, m_thin)]
    for c in clips:
        parts += _clip(axis(c), m_clip)
    return parts


def _bundle_kit(name, L, clips, nseg, seed):
    parts = _bundle_parts(name, L, clips, nseg, seed)
    root = kit.standard(name, parts, 512, "plastic", "building", col=None, lod1_ratio=0.22, pivot="origin",
                        bake_kw=dict(ao_dist=0.05, ground=False))
    return {"root": root, "collider": None,
            "notes": "Tramo recto de %g m de mazo trenzado negro (tres conductores, 3.2 cm de grueso, paso 0.6 m) con cable "
                     "fino de telefono colgando debajo y %d grapas de collar. Pivot = punto del muro donde EMPIEZA el tramo, "
                     "a la altura del eje del mazo; corre hacia +X local %g m y el eje va a 3.4 cm del muro (+Z). Los "
                     "extremos casan entre tramos (misma fase de trenzado, una grapa en x=0 de cada tramo). En vertical o "
                     "en cuesta: `up` = normal al cable dentro del plano del muro. Sin colision." % (L, len(clips), L)}


BUNDLES = {"cable_bundle_1m_01": (1.0, (0.0, 0.52), 30, 11), "cable_bundle_2m_01": (2.0, (0.0, 0.68, 1.37), 42, 23),
           "cable_bundle_4m_01": (4.0, (0.0, 1.02, 2.0, 3.04), 38, 37)}


def _reg_bundle(pid):
    L, clips, nseg, seed = BUNDLES[pid]

    @kit.prop(pid, surface="plastic", category="building",
              render=dict(floor="cobble", kind="wall", lift=1.6,
                          views=[dict(az=250, elev=6, margin=1.12),
                                 dict(suffix="_cerca", az=240, elev=8, target=(0.3, -0.03, 1.59), dist=0.75)]))
    def fn():
        return _bundle_kit(pid, L, clips, nseg, seed)
    fn.__module__ = __name__
    PARTS[pid] = lambda: _bundle_parts(pid, L, clips, nseg, seed)
    return fn


for _pid in BUNDLES:
    _reg_bundle(_pid)


def _junction_parts(name):
    L = 0.6
    m_cable = cable_mat(name + "_cable")
    m_thin = cable_mat(name + "_thin", color=(0.02, 0.02, 0.022), rough=0.45, dust=0.35)
    m_clip = mats.smart(name + "_clip", (0.03, 0.03, 0.033), 0.45, 0.0, var=0.1, bevel=0.002, layers=[
        mats.dirt(amount=0.4, dist=0.02), mats.dust(amount=0.3, scale=20.0)])
    m_box = mats.smart(name + "_box", (0.33, 0.34, 0.35), 0.55, 0.0, var=0.08, micro=0.04, micro_scale=160.0, bevel=0.003, layers=[
        mats.fade(amount=0.6, z0=-0.06, z1=0.06), runs([(0.234, 0.043), (0.366, 0.043), (0.234, -0.043), (0.366, -0.043)], length=0.045, amount=0.4),
        mats.streaks(color=(0.16, 0.15, 0.13), amount=0.4), mats.dirt(amount=0.7, dist=0.02), mats.dust(amount=0.6, scale=14.0)])
    m_metal = galv(name + "_metal", rust=0.8)
    axis = lambda x: Vector((x, -BW0, 0.0))  # noqa: E731
    bx0, bx1, bh, bd = 0.222, 0.378, 0.11, 0.068
    parts = [bundle("bundle", axis, 0.0, bx0 - 0.02, 5, m_cable, caps=(True, False)),
             bundle("bundle", axis, bx1 + 0.02, L, 5, m_cable, caps=(False, True))]
    parts += _clip(axis(0.0), m_clip)
    parts += [geo.box("jbox", (bx1 - bx0, bd, bh), ((bx0 + bx1) / 2, -bd / 2, 0.0), m_box, bevel=0.01, seg=2),
              geo.box("jlid", (bx1 - bx0 + 0.008, 0.012, bh + 0.008), ((bx0 + bx1) / 2, -bd - 0.002, 0.0), m_box, bevel=0.005, seg=1)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            sc = geo.lathe("screw", [(0.005, 0.0), (0.0038, 0.0035), (0.0, 0.0045)], segs=6, mat=m_metal, smooth_angle=50)
            parts.append(move(rot_x(sc, 90), (0.3 + sx * 0.066, -bd - 0.008, sz * 0.043)))
    for x, s in ((bx0, -1), (bx1, 1)):       # big side glands that swallow the bundle
        g = geo.lathe("jgland", [(0.024, 0.0), (0.024, 0.014), (0.02, 0.018), (0.02, 0.032)], segs=8, mat=m_box)
        g.data.transform(Matrix.Rotation(s * math.pi / 2, 4, "Y"))
        parts.append(move(g, (x, -BW0, 0.0)))
    for x in (0.262, 0.338):                 # small glands underneath
        parts.append(gland(m_box, (x, -0.036, -bh / 2), up=-1.0, r=0.0095))
    # thin cable: arrives with the bundle and goes into the box; the spare length hangs coiled from a nail and leaves again
    a_in = crv([axis(0.0) + THIN, Vector((0.1, -0.041, -0.026)), Vector((0.19, -0.04, -0.05)), Vector((0.245, -0.038, -0.098)),
                Vector((0.262, -0.036, -0.092)), Vector((0.262, -0.036, -0.06))], 13)
    parts.append(thin_tube(a_in, m_thin))
    cx, cz, rx, rz = 0.43, -0.225, 0.098, 0.128
    coil = [Vector((0.338, -0.036, -0.06)), Vector((0.339, -0.034, -0.1)), Vector((0.336, -0.028, -0.15))]
    n = 68
    for k in range(n + 1):
        ang = math.radians(150 + 960 * k / n)
        turn = k / n * 2.67
        f = 1.0 + 0.05 * math.sin(turn * 2.1 + 0.4)
        coil.append(Vector((cx + rx * f * math.cos(ang) + 0.006 * math.sin(turn * 3.0), -(0.014 + 0.006 * turn + 0.004 * math.sin(ang * 2)),
                            cz + rz * f * math.sin(ang) - 0.008 * turn)))
    coil += [Vector((0.548, -0.034, -0.11)), Vector((0.572, -0.04, -0.05)), axis(L) + THIN]
    parts.append(thin_tube(crv(coil[:4], 7)[:-1] + coil[3:-3] + crv(coil[-4:], 9)[1:], m_thin))
    for ang in (205, 335):                   # ties that keep the coil together
        a = math.radians(ang)
        c = Vector((cx + rx * math.cos(a), -0.022, cz + rz * math.sin(a) - 0.012))
        rad = Vector((math.cos(a), 0, math.sin(a)))
        tie = [c + rad * (0.012 * math.cos(b)) + Vector((0, 0.015 * math.sin(b), 0)) for b in [j * TAU / 6 for j in range(6)]]
        parts.append(geo.tube("tie", tie, 0.0028, 3, m_clip, closed=True))
    nail = geo.tube("nail", [Vector((cx - 0.004, 0.0, cz + rz + 0.012)), Vector((cx - 0.004, -0.03, cz + rz + 0.012)),
                             Vector((cx - 0.004, -0.036, cz + rz + 0.022))], 0.0032, 5, m_metal)
    parts.append(nail)
    return parts


@kit.prop("cable_bundle_junction_01", surface="plastic", category="building",
          render=dict(floor="cobble", kind="wall", lift=1.7, views=[dict(az=255, elev=5, margin=1.25)]))
def cable_bundle_junction_01():
    name = "cable_bundle_junction_01"
    root = kit.standard(name, _junction_parts(name), 512, "plastic", "building", col=None, lod1_ratio=0.3, pivot="origin",
                        bake_kw=dict(ao_dist=0.06, ground=False))
    return {"root": root, "collider": None,
            "notes": "Caja de empalme gris (15.6 x 11 x 7 cm) intercalada en el mazo: tramo de 0.6 m con los mismos extremos que "
                     "cable_bundle_*, prensaestopas, cable fino que entra por abajo y tres vueltas de cable sobrante colgadas de "
                     "una alcayata (cuelgan hasta 0.38 m por debajo del eje). Pivot = punto del muro donde empieza el tramo, a la "
                     "altura del eje del mazo; corre hacia +X local 0.6 m; mira a +Z. Sin colision."}


PARTS["cable_bundle_junction_01"] = lambda: _junction_parts("cable_bundle_junction_01")


# =========================================================================== old yagi antenna on a leaning mast
def xf(obs, M):
    for o in obs:
        o.data.transform(M)
    return obs


def _antenna02_parts(name):
    m_alu = mats.smart(name + "_alu", (0.60, 0.61, 0.60), 0.5, 1.0, var=0.12, bevel=0.0, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=40.0, detail=5)[0], 0.4, 0.7), (0.50, 0.50, 0.48), 0.8, 0.3),
        mats.dirt(amount=0.5, dist=0.02), mats.dust(amount=0.4, scale=20.0)])
    m_mast = galv(name + "_mast", rust=0.8)
    m_wash = whitewash(name + "_stub", rust_from=0.58)
    m_box = mats.smart(name + "_box", (0.55, 0.55, 0.52), 0.6, 0.0, layers=[
        mats.fade(amount=0.5, z0=2.0, z1=3.0), mats.dirt(amount=0.6, dist=0.02), mats.dust(amount=0.5)])
    m_cable = cable_mat(name + "_cable")
    # whitewashed stub the mast is strapped to: it goes 0.3 m below the pivot so it can sit on a sloping roof
    parts = [geo.box("stub", (0.26, 0.26, 0.86), (0, 0, -0.30), m_wash, bevel=0.03, seg=2, origin="bottom"),
             geo.box("stubcap", (0.285, 0.285, 0.05), (0, 0, 0.555), m_wash, bevel=0.018, seg=2, origin="bottom")]
    lean = Vector((math.sin(math.radians(3.5)), -math.sin(math.radians(1.6)), 1.0)).normalized()
    m0 = Vector((0.0, -0.166, 0.03))
    HM = 2.78
    mc = lambda z: m0 + lean * ((z - m0.z) / lean.z)  # noqa: E731
    parts += [geo.tube("mast", [m0, mc(1.5)], 0.021, 8, m_mast), geo.tube("mast2", [mc(1.38), mc(HM)], 0.016, 8, m_mast),
              geo.tube("collar", [mc(1.47), mc(1.52)], 0.025, 8, m_mast)]
    for z in (0.14, 0.44):
        c = mc(z)
        parts.append(geo.box("bracket", (0.13, 0.008, 0.045), (c.x, -0.134, z), m_mast, bevel=0.003, seg=1))
        ub = [Vector((c.x + 0.027 * math.cos(a), max(c.y + 0.027 * math.sin(a), -0.2) if False else c.y + 0.027 * math.sin(a), z))
              for a in [math.radians(d) for d in (180, 215, 250, 290, 325, 360)]]
        parts.append(geo.tube("ubolt", [Vector((c.x - 0.027, -0.136, z))] + ub + [Vector((c.x + 0.027, -0.136, z))], 0.004, 4, m_mast))
    # ---- UHF yagi, modelled along +X then knocked out of true
    rnd = random.Random(5)
    zb = lambda x: 0.0 if x < 0.3 else -0.05 * ((x - 0.3) / 0.92) ** 1.6  # noqa: E731
    yg = [geo.tube("boom", [(-0.52, 0, 0), (0.3, 0, 0), (0.8, 0, zb(0.8)), (1.22, 0, zb(1.22))], 0.009, 6, m_alu)]
    for k in range(16):
        x = -0.02 + k * 0.08
        if k in (6, 12):
            continue                                    # elements lost long ago
        Ld = 0.27 - 0.0045 * k
        z = zb(x) + 0.011
        if k in (3, 9, 14):
            sd = -1 if k == 9 else 1
            pts = [(x, -sd * Ld / 2, z), (x, sd * Ld * 0.12, z),
                   (x + rnd.uniform(-0.03, 0.03), sd * Ld * 0.42, z - rnd.uniform(0.03, 0.08))]
        else:
            tw = rnd.uniform(-0.008, 0.008)
            pts = [(x - tw, -Ld / 2, z), (x + tw, Ld / 2, z + rnd.uniform(-0.006, 0.006))]
        yg.append(geo.tube("dir", pts, 0.003, 4, m_alu))
    xd = -0.14
    yg.append(geo.tube("dipole", [(xd, -0.15, 0.012), (xd, -0.166, 0.02), (xd, -0.166, 0.036), (xd, -0.15, 0.044),
                                  (xd, 0.15, 0.044), (xd, 0.166, 0.036), (xd, 0.166, 0.02), (xd, 0.15, 0.012)], 0.0035, 4,
                       m_alu, closed=True, up_hint=(1, 0, 0)))
    yg.append(geo.box("dipolebox", (0.05, 0.07, 0.06), (xd, 0, -0.012), m_box, bevel=0.008, seg=1))
    xr = -0.30
    for sgn, ang in ((1, 52), (-1, 80)):                # the lower grid has dropped
        d = Vector((math.cos(math.radians(ang)), 0, sgn * math.sin(math.radians(ang))))
        o = Vector((xr, 0, sgn * 0.012))
        for sdist in (0.06, 0.13, 0.20, 0.27, 0.34):
            q = o + d * sdist
            yg.append(geo.tube("refl", [q + Vector((0, -0.21, 0)), q + Vector((0, 0.21, 0))], 0.003, 4, m_alu))
        for y in (-0.13, 0.13):
            yg.append(geo.tube("reflbar", [o + Vector((0, y, 0)), o + d * 0.36 + Vector((0, y, 0))], 0.005, 4, m_alu))
    yg.append(geo.box("reflhub", (0.03, 0.30, 0.035), (xr, 0, 0), m_alu, bevel=0.004, seg=1))
    yg.append(geo.box("clamp", (0.06, 0.05, 0.07), (0.16, 0, -0.03), m_mast, bevel=0.006, seg=1))
    top = mc(HM - 0.12)
    M = (Matrix.Translation(top) @ Matrix.Rotation(math.radians(24), 4, "Z") @ Matrix.Rotation(math.radians(10), 4, "Y")
         @ Matrix.Rotation(math.radians(8), 4, "X") @ Matrix.Translation((-0.16, -0.03, 0.03)))
    parts += xf(yg, M)
    # ---- older VHF aerial lower down, slipped round its clamp
    vh = [geo.tube("vboom", [(-0.27, 0, 0), (0.58, 0, 0)], 0.009, 6, m_alu),
          geo.box("vclamp", (0.05, 0.05, 0.06), (0.0, 0, -0.025), m_mast, bevel=0.005, seg=1)]
    for x, Lv, bent in ((-0.22, 1.0, 0), (0.04, 0.92, 0), (0.3, 0.84, 1), (0.54, 0.78, 0)):
        if bent:
            pts = [(x, -Lv / 2, 0.012), (x, Lv * 0.1, 0.012), (x + 0.03, Lv * 0.42, -0.2)]
        else:
            pts = [(x, -Lv / 2, 0.012), (x, Lv / 2, 0.012)]
        vh.append(geo.tube("velem", pts, 0.005, 5, m_alu))
    M2 = (Matrix.Translation(mc(1.95)) @ Matrix.Rotation(math.radians(-52), 4, "Z") @ Matrix.Rotation(math.radians(-5), 4, "Y")
          @ Matrix.Rotation(math.radians(15), 4, "X") @ Matrix.Translation((0.0, -0.03, 0.025)))
    parts += xf(vh, M2)
    # ---- coax: from the dipole box along the boom, down the mast in lazy turns, over the stub and into the roof
    co = [M @ Vector(q) for q in ((xd, 0.0, -0.045), (-0.05, 0.012, -0.03), (0.1, 0.014, -0.026))]
    for t in range(12):
        z = HM - 0.22 - t * (HM - 0.9) / 11
        rr = 0.03 + (0.05 if t in (5, 6) else 0.0)
        co.append(mc(z) + Vector((rr * math.cos(t * 1.15), rr * math.sin(t * 1.15), 0)))
    co += [mc(0.6) + Vector((0.03, -0.012, 0)), mc(0.3) + Vector((0.034, -0.004, 0)), Vector((0.07, -0.19, 0.06)),
           Vector((0.13, -0.24, -0.04))]
    parts.append(geo.tube("coax", crv(co, 24), 0.0038, 4, m_cable, smooth_angle=88))
    return parts


@kit.prop("tv_antenna_02", surface="metal", category="building",
          render=dict(floor="concrete", views=[dict(az=205, elev=8, margin=1.08),
                                               dict(suffix="_cerca", az=215, elev=-6, target=(0.25, -0.2, 2.6), dist=2.2)]))
def tv_antenna_02():
    name = "tv_antenna_02"
    col = export.col_boxes([((0, 0, 0.15), (0.27, 0.27, 0.92)), ((0.06, -0.19, 1.7), (0.08, 0.08, 2.2))])
    root = kit.standard(name, _antenna02_parts(name), 512, "metal", "building", col=col, lod1_ratio=0.35, pivot="origin",
                        bake_kw=dict(ao_dist=0.15, ground=False))
    return {"root": root, "collider": "mesh",
            "notes": "Antena yagi vieja y torcida: mastil galvanizado oxidado de 2.75 m, inclinado, abrazado con dos garras a "
                     "un murete encalado (0.26 x 0.26 x 0.6 m sobre el pivot, y 0.3 m mas por debajo para apoyar en tejados en "
                     "pendiente); yagi UHF de 1.7 m caida de morro, con elementos doblados y perdidos y el reflector de abajo "
                     "descolgado; antena VHF mas baja, girada, con un elemento doblado; coaxial que baja por el mastil. "
                     "Pivot = centro del murete a ras de tejado; la yagi apunta a +X girada 24 grados."}


PARTS["tv_antenna_02"] = lambda: _antenna02_parts("tv_antenna_02")


# =========================================================================== whitewashed chimneys
def tile_mat(name):
    return mats.smart(name, (0.50, 0.24, 0.125), 0.85, 0.0, var=0.3, var_scale=7.0, micro=0.15, micro_scale=120.0, bevel=0.004, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=26.0, detail=5)[0], 0.55, 0.75), (0.60, 0.47, 0.30), 0.92),
        mats.mask_layer(lambda nb, st: nb.mr(nb.voronoi(scale=42.0)[0], 0.13, 0.04), (0.13, 0.12, 0.10), 0.92),
        mats.mask_layer(lambda nb, st: nb.mul(nb.up(0.3, 0.9), nb.mr(nb.noise(scale=9.0, detail=4)[0], 0.5, 0.72)), (0.72, 0.70, 0.64), 0.9),
        mats.dirt(amount=0.7, dist=0.05, color=(0.15, 0.12, 0.10)), mats.dust(amount=0.3)])


def _tile(name, L, r0, r1, mat, m_plug=None, n=6, th=0.013, far=False):
    """Arabic tile, convex up, lying along +Y from the wide end (y = 0) to the narrow one; mortar plug in the mouth."""
    arc = [math.pi * i / n for i in range(n + 1)]
    verts = [(r0 * math.cos(a), 0.0, r0 * math.sin(a)) for a in arc] + [(r1 * math.cos(a), L, r1 * math.sin(a)) for a in arc]
    faces = [(i, n + 1 + i, n + 2 + i, i + 1) for i in range(n)]
    b = len(verts)
    verts += [((r0 - th) * math.cos(a), 0.0, (r0 - th) * math.sin(a)) for a in arc]
    faces += [(i + 1, b + i + 1, b + i, i) for i in range(n)]
    out = [mesh(name, verts, faces, mat, smooth=60)]
    if m_plug is not None:
        pv_ = [((r0 - th) * math.cos(a), 0.012, (r0 - th) * math.sin(a)) for a in arc]
        fs = [tuple(range(n + 1))]
        if far:
            pv_ += [(r1 * math.cos(a), L - 0.004, r1 * math.sin(a)) for a in arc]
            fs.append(tuple(range(2 * n + 1, n, -1)))
        out.append(mesh(name + "_plug", pv_, fs, m_plug, smooth=30))
    return out


def _chimney01_parts(name):
    m_wash = whitewash(name + "_wash", soot_top=1.05)
    m_tile = tile_mat(name + "_tile")
    m_soot = mats.smart(name + "_soot", (0.018, 0.017, 0.016), 0.95, 0.0, var=0.2, bevel=0.0)
    parts = [geo.box("shaft", (0.46, 0.46, 1.14), (0, 0, -0.40), m_wash, bevel=0.035, seg=3, origin="bottom"),
             geo.box("cornice", (0.55, 0.55, 0.065), (0, 0, 0.735), m_wash, bevel=0.02, seg=2, origin="bottom"),
             geo.box("core", (0.36, 0.36, 0.21), (0, 0, 0.795), m_soot, origin="bottom"),
             geo.box("slab", (0.57, 0.57, 0.05), (0, 0, 0.995), m_wash, bevel=0.014, seg=1, origin="bottom")]
    geo.displace_noise(parts[0], 0.004, 5.0, seed=4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(geo.box("post", (0.10, 0.10, 0.20), (sx * 0.17, sy * 0.17, 0.8), m_wash, bevel=0.012, seg=1, origin="bottom"))
    for k in range(4):
        a = k * math.pi / 2
        parts.append(geo.box("mid", (0.07, 0.07, 0.20), (0.185 * math.cos(a), 0.185 * math.sin(a), 0.8), m_wash, origin="bottom"))
    z0, half, s = 1.045, 0.27, math.radians(27)
    parts.append(geo.extrude("gable", [(-half, z0 - 0.002), (half, z0 - 0.002), (0.0, z0 + half * math.tan(s))], 0.50, m_wash,
                             plane="YZ", center_depth=True))
    u = Vector((0, math.cos(s), math.sin(s)))
    nr = Vector((0, -math.sin(s), math.cos(s)))
    slope = []
    for x in (-0.187, 0.0, 0.187):
        e = Vector((x, -0.335, z0 - 0.065 * math.tan(s) + 0.012))
        M = Matrix(((1, u.x, nr.x, e.x), (0, u.y, nr.y, e.y), (0, u.z, nr.z, e.z), (0, 0, 0, 1)))
        slope += xf(_tile("cover", 0.365, 0.09, 0.072, m_tile, m_wash, n=8), M)
    e = Vector((0.0, -0.335, z0 - 0.065 * math.tan(s)))
    p0, p1 = e + nr * 0.014, e + u * 0.365 + nr * 0.014
    slope.append(mesh("canal", [p0 + Vector((-0.285, 0, 0)), p0 + Vector((0.285, 0, 0)), p1 + Vector((0.285, 0, 0)),
                                p1 + Vector((-0.285, 0, 0))], [(0, 1, 2, 3)], m_tile))
    parts += slope
    for o in slope:                                    # the other slope: same tiles turned round
        d = core.duplicate(o, o.name + "_b")
        d.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
        parts.append(d)
    ridge = _tile("ridge", 0.64, 0.1, 0.088, m_tile, m_wash, n=8, far=True)
    parts += xf(ridge, Matrix.Translation((-0.32, 0, z0 + half * math.tan(s) + 0.008)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"))
    return parts


def _chimney02_parts(name):
    m_wash = whitewash(name + "_wash", soot_top=1.0, rust_from=0.99)
    m_galv = galv(name + "_cowl", rust=0.75)
    m_soot = mats.smart(name + "_soot", (0.018, 0.017, 0.016), 0.95, 0.0, var=0.2, bevel=0.0)
    q = math.sqrt(2) / 2
    parts = [geo.box("shaft", (0.38, 0.38, 1.32), (0, 0, -0.40), m_wash, bevel=0.032, seg=3, origin="bottom"),
             geo.box("crown", (0.47, 0.47, 0.06), (0, 0, 0.915), m_wash, bevel=0.018, seg=2, origin="bottom"),
             geo.lathe("flaunch", [(0.215 / q, 0.972), (0.19 / q, 0.99), (0.115 / q, 1.03), (0.0, 1.032)], segs=4,
                       start=math.pi / 4, mat=m_wash, smooth_angle=50)]
    geo.displace_noise(parts[0], 0.004, 5.0, seed=9)
    parts.append(geo.lathe("pipe", [(0.086, 1.0), (0.086, 1.06), (0.092, 1.066), (0.092, 1.078), (0.086, 1.084), (0.086, 1.25),
                                    (0.093, 1.256), (0.093, 1.268), (0.08, 1.272), (0.078, 1.2)], segs=20, mat=m_galv))
    parts.append(mesh("soot", [(0.079 * math.cos(k * TAU / 12), 0.079 * math.sin(k * TAU / 12), 1.21) for k in range(12)],
                      [tuple(range(12))], m_soot))
    for k in range(3):
        st = geo.box("strap", (0.004, 0.024, 0.13), (0.094, 0, 1.305), m_galv)
        st.data.transform(Matrix.Rotation(math.radians(30 + 120 * k), 4, "Z"))
        parts.append(st)
    cap = geo.lathe("cap", [(0.0, 1.41), (0.19, 1.345), (0.207, 1.334), (0.203, 1.35), (0.0, 1.47)], segs=20, mat=m_galv,
                    smooth_angle=50)
    core.recalc_normals(cap)
    parts.append(cap)
    parts.append(geo.lathe("capknob", [(0.012, 1.462), (0.016, 1.475), (0.009, 1.49), (0.0, 1.494)], segs=8, mat=m_galv))
    return parts


def _chimney_kit(name, parts, box, notes):
    col = export.col_boxes([box])
    root = kit.standard(name, parts, 512, "concrete", "building", col=col, lod1_ratio=0.4, pivot="origin",
                        bake_kw=dict(ao_dist=0.25, ground=False))
    return {"root": root, "collider": "box", "notes": notes}


@kit.prop("chimney_01", surface="concrete", category="building",
          render=dict(floor="concrete", views=[dict(az=215, elev=10, margin=1.15)]))
def chimney_01():
    name = "chimney_01"
    return _chimney_kit(name, _chimney01_parts(name), ((0, 0, 0.42), (0.57, 0.57, 1.64)),
                        "Chimenea encalada de obra (fuste 0.46 x 0.46 m, 1.25 m sobre el pivot) con cornisa, cabeza de ocho "
                        "machones con bocas de humo tiznadas y sombrerete a dos aguas de teja arabe (tres cobijas por agua, "
                        "caballete y bocas tomadas con mortero). Pivot = centro del fuste a ras de tejado; el fuste baja 0.4 m "
                        "mas para apoyar en tejados en pendiente. Caballete a lo largo de X.")


@kit.prop("chimney_02", surface="concrete", category="building",
          render=dict(floor="concrete", views=[dict(az=215, elev=10, margin=1.15)]))
def chimney_02():
    name = "chimney_02"
    return _chimney_kit(name, _chimney02_parts(name), ((0, 0, 0.55), (0.47, 0.47, 1.9)),
                        "Chimenea encalada esbelta (fuste 0.38 x 0.38 m, 1.5 m sobre el pivot) con corona, tubo de chapa "
                        "galvanizada oxidada y sombrerete conico de chapa sobre tres pletinas; churretes de oxido y hollin en "
                        "el encalado. Pivot = centro del fuste a ras de tejado; el fuste baja 0.4 m mas.")


PARTS["chimney_01"] = lambda: _chimney01_parts("chimney_01")
PARTS["chimney_02"] = lambda: _chimney02_parts("chimney_02")


# =========================================================================== wall mailbox
def _mailbox_parts(name):
    Wd, H, D = 0.26, 0.34, 0.10
    under = (0.30, 0.29, 0.28)
    m_paint = mats.smart(name + "_paint", (0.028, 0.105, 0.06), 0.38, 0.0, var=0.1, micro=0.05, micro_scale=240.0, layers=[
                             mats.fade(amount=0.55, z0=-0.1, z1=0.2),
                             mats.chips(color=under, amount=0.2, metal=0.6, scale=16.0),
                             mats.edge_wear(color=under, amount=0.28, metal=0.8, radius=0.004),
                             mats.rust(amount=0.26, scale=7.0, tex="rust_coarse_01", tex_scale=0.4, edge_boost=0.5,
                                       tint=(0.8, 0.62, 0.5)),
                             runs([(0.072, -0.075), (-0.105, 0.1), (0.105, 0.1)], length=0.09, amount=0.6),
                             mats.dirt(amount=0.6, dist=0.03), mats.dust(amount=0.5, scale=14.0)])
    m_metal = galv(name + "_metal", rust=0.6)
    m_dark = mats.smart(name + "_slot", (0.012, 0.012, 0.012), 0.9, 0.0, var=0.0, bevel=0.0)
    m_card = mats.smart(name + "_card", (0.74, 0.70, 0.58), 0.7, 0.0, var=0.1, bevel=0.0, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=30.0, detail=4)[0], 0.45, 0.7), (0.55, 0.47, 0.33), 0.8),
        mats.dirt(amount=0.8, dist=0.01)])
    yf = -D
    parts = [geo.box("body", (Wd, D, H), (0, -D / 2, 0), m_paint, bevel=0.012, seg=2),
             geo.box("lid", (Wd + 0.014, D + 0.024, 0.052), (0, -(D + 0.024) / 2, H / 2 - 0.008), m_paint, bevel=0.018, seg=3),
             geo.box("flap", (Wd - 0.03, 0.007, 0.05), (0, yf - 0.0045, H / 2 - 0.066), m_paint, bevel=0.003, seg=1),
             geo.box("slot", (Wd - 0.05, 0.004, 0.009), (0, yf - 0.0005, H / 2 - 0.097), m_dark),
             geo.box("door", (Wd - 0.04, 0.006, 0.16), (0, yf - 0.002, -0.075), m_paint, bevel=0.003, seg=1),
             bezel("cardframe", 0.0, 0.03, 0.10, 0.04, yf - 0.006, m_metal, r=0.004, seg=1, simple=True),
             geo.plane("card", 0.09, 0.03, (0.0, yf - 0.0036, 0.03), m_card, plane="XZ")]
    parts += lock(m_paint, m_metal, (0.072, yf - 0.005, -0.075), r=0.009)
    hinge = geo.cylinder("hinge", 0.006, Wd - 0.02, 8, mat=m_metal)
    hinge.data.transform(Matrix.Translation((-(Wd - 0.02) / 2, -0.004, H / 2 + 0.02)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    parts.append(hinge)
    for sx in (-1, 1):                                  # newspaper rack: two wire hooks and a front bar
        x = sx * 0.095
        w = crv([(x, -0.02, -H / 2 + 0.004), (x, -0.022, -H / 2 - 0.05), (x, -0.05, -H / 2 - 0.086), (x, -0.1, -H / 2 - 0.086),
                 (x, -0.126, -H / 2 - 0.06), (x, -0.128, -H / 2 - 0.018)], 9)
        parts.append(geo.tube("wire", w, 0.003, 4, m_metal, smooth_angle=88))
    parts.append(geo.tube("wirebar", [(-0.105, -0.128, -H / 2 - 0.02), (0.105, -0.128, -H / 2 - 0.02)], 0.003, 4, m_metal))
    return parts


@kit.prop("mailbox_wall_01", surface="metal", category="building",
          render=dict(floor="cobble", kind="wall", lift=1.4, views=[dict(az=238, elev=5, margin=1.35)]))
def mailbox_wall_01():
    name = "mailbox_wall_01"
    col = export.col_boxes([((0, -0.06, 0.005), (0.275, 0.125, 0.36))])
    root = kit.standard(name, _mailbox_parts(name), 512, "metal", "building", col=col, lod1_ratio=0.3, pivot="origin",
                        bake_kw=dict(ao_dist=0.08, ground=False))
    return {"root": root, "collider": "box",
            "notes": "Buzon de pared de chapa verde oscuro comido por el sol (0.26 x 0.34 x 0.10 m): tapa almohadillada con "
                     "bisagra, trampilla y ranura, tarjetero con cartulina en blanco, puerta con cerradura y portaperiodicos de "
                     "varilla debajo (cuelga 9 cm). Sin marcas ni emblemas. Pivot = centro de la cara trasera del cuerpo en el "
                     "plano del muro; mira a +Z."}


PARTS["mailbox_wall_01"] = lambda: _mailbox_parts("mailbox_wall_01")


# =========================================================================== bead door curtain
CUR_W, CUR_N, CUR_NM, CUR_LM, CUR_BW = 0.88, 118, 5, 0.42, 0.0085
CUR_RAIL = 0.036


def _curtain_parts(name):
    pitch = CUR_LM / 14

    def beads(nb, st):
        # everything here is a function of the strand UV only: all strands and all their modules share the same texels
        u, v, _ = nb.sep(nb.uv("dUV"))
        var = nb.math("FLOOR", nb.mul(u, 1.0 / 0.05))
        across = nb.math("ABSOLUTE", nb.sub(nb.mul(nb.sub(u, nb.mul(var, 0.05)), 2.0 / CUR_BW), 1.0))     # 0 axis .. 1 edge
        s = nb.add(nb.mul(v, 1.0 / pitch), nb.mul(var, 1.0 / 3.0))
        t = nb.math("ABSOLUTE", nb.sub(nb.math("FRACT", s), 0.5))
        gap = nb.mr(t, 0.40, 0.47)
        rnd_ = nb.math("FRACT", nb.mul(nb.add(nb.math("FLOOR", s), nb.mul(var, 3.0)), 2.0 / 7.0))
        col = nb.ramp(rnd_, [(0.0, (0.145, 0.095, 0.062)), (0.4, (0.19, 0.128, 0.085)), (0.7, (0.11, 0.072, 0.048)),
                             (0.86, (0.24, 0.175, 0.12))], "CONSTANT")
        col = nb.mixc(nb.mul(nb.mr(t, 0.24, 0.40), 0.35), col, (0.07, 0.045, 0.03))
        st.col = nb.mixc(gap, col, (0.045, 0.034, 0.026))
        st.rough = nb.mixf(gap, 0.32, 0.85)
        # tube section: round across the ribbon, pinched at the knots
        rnd_h = nb.math("SQRT", nb.clamp01(nb.sub(1.0, nb.mul(across, across))))
        neck = nb.sub(1.0, nb.mul(nb.mr(t, 0.32, 0.47, smooth=True), 0.55))
        st.h = nb.add(st.h, nb.mul(nb.mul(rnd_h, neck), 1.0))
    m_bead = mats.smart(name + "_beads", (0.2, 0.11, 0.06), 0.32, 0.0, var=0.0, bevel=0.0, bump_dist=0.0042,
                        layers=[mats.custom(beads)])
    m_rail = mats.smart(name + "_rail", (0.15, 0.085, 0.045), 0.45, 0.0, var=0.12, micro=0.03, micro_scale=200.0, bevel=0.003, layers=[
        mats.fade(amount=0.4, z0=-0.04, z1=0.0), mats.chips(color=(0.5, 0.5, 0.48), amount=0.12, metal=0.9, scale=20.0),
        mats.dirt(amount=0.6, dist=0.02), mats.dust(amount=0.6, scale=18.0)])
    rail = geo.box("rail", (CUR_W + 0.03, 0.022, CUR_RAIL), (0, -0.011, -CUR_RAIL / 2), m_rail, bevel=0.004, seg=1)
    rnd = random.Random(8)
    verts, faces, uvs = [], [], []
    for i in range(CUR_N):
        row = i % 2                                   # two rows, one a few millimetres behind the other
        x = -CUR_W / 2 + (i + 0.5) * CUR_W / CUR_N + rnd.uniform(-0.001, 0.001)
        yaw = rnd.uniform(-0.75, 0.75)
        ztop = -0.008 - rnd.uniform(0.0, 0.022)
        gust = 0.5 + 0.5 * math.sin(i * 0.085 + 1.0)
        lean = rnd.uniform(-0.01, 0.01) if rnd.random() < 0.9 else rnd.uniform(-0.045, 0.045)
        var = i % 3
        b = len(verts)
        dx = dy = 0.0
        for j in range(CUR_NM + 1):
            f = j / CUR_NM
            if j:
                dx += lean / CUR_NM + rnd.uniform(-0.002, 0.002)
                dy += rnd.uniform(-0.0025, 0.0025)
                yaw += rnd.uniform(-0.25, 0.25)
            c = Vector((x + dx, -0.008 - row * 0.007 + dy - 0.02 * gust * f * f, ztop - j * CUR_LM))
            w = Vector((math.cos(yaw), math.sin(yaw), 0)) * (CUR_BW / 2)
            verts += [c - w, c + w]
        for j in range(CUR_NM):
            t0, t1, b0, b1 = b + j * 2, b + j * 2 + 1, b + j * 2 + 2, b + j * 2 + 3
            faces.append((t0, b0, b1, t1))
            u0 = var * 0.05
            uvs.append([(u0, CUR_LM), (u0, 0.0), (u0 + CUR_BW, 0.0), (u0 + CUR_BW, CUR_LM)])
    strands = mesh("strands", verts, faces, m_bead, smooth=180, uvs=uvs)
    strands["texel_weight"] = 2.0
    return [rail, strands]


def _curtain_lod1(ob, name):
    """Far version: every second strand, twice as wide."""
    lod = core.duplicate(ob, name + "_LOD1")
    bm = bmesh.new()
    bm.from_mesh(lod.data)
    bm.verts.ensure_lookup_table()
    seen, isles = set(), []
    for v in bm.verts:
        if v.index in seen or v.co.z > -CUR_RAIL * 0.5 and len(v.link_faces) > 2:
            continue
        stack, isle = [v], []
        seen.add(v.index)
        while stack:
            q = stack.pop()
            isle.append(q)
            for e in q.link_edges:
                o = e.other_vert(q)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        if min(q.co.z for q in isle) < -1.0 and len(isle) <= (CUR_NM + 1) * 4:
            isles.append(isle)
    isles.sort(key=lambda il: sum(q.co.x for q in il) / len(il))
    kill = []
    for k, isle in enumerate(isles):
        if k % 2:
            kill += isle
            continue
        cx = sum(q.co.x for q in isle) / len(isle)
        cy = sum(q.co.y for q in isle) / len(isle)
        rows = {}
        for q in isle:
            rows.setdefault(round(q.co.z, 3), []).append(q)
        for r in rows.values():
            mx = sum(q.co.x for q in r) / len(r)
            my = sum(q.co.y for q in r) / len(r)
            for q in r:
                q.co.x = mx + (q.co.x - mx) * 2.0
                q.co.y = my + (q.co.y - my) * 2.0
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(lod.data)
    bm.free()
    return lod


@kit.prop("door_curtain_01", surface="fabric", category="building",
          render=dict(floor="cobble", kind="wall", lift=2.14,
                      views=[dict(az=245, elev=3, margin=1.1),
                             dict(suffix="_cerca", az=250, elev=0, target=(0.1, -0.02, 1.2), dist=0.9)]))
def door_curtain_01():
    name = "door_curtain_01"
    root = kit.standard(name, _curtain_parts(name), 512, "fabric", "building", col=None, pivot="origin",
                        groups={"main": dict(double_sided=True)},
                        lod1=lambda ob, extra: _curtain_lod1(ob, name),
                        bake_kw=dict(ao_dist=0.02, ground=False, ao_strength=0.3, ao_in_base=0.1))
    return {"root": root, "collider": None,
            "notes": "Cortina de canutillo marron de puerta: liston de 0.91 m y 118 ristras en dos filas (canutillos de 3 cm, "
                     "cuatro tonos de marron y nudo entre ellos; cada ristra es una cinta de 8.5 mm con la seccion redonda "
                     "horneada) que cuelgan 2.10 a 2.13 m, algo movidas por el aire y con alguna cruzada. Ancho util 0.88 m. "
                     "Material a dos caras. Pivot = centro del canto superior trasero del liston (se cuelga bajo el dintel, "
                     "con la trasera en el plano z=0 del prop); cuelga hacia -Y y mira a +Z. Sin colision (se atraviesa). El "
                     "LOD1 deja una ristra de cada dos, el doble de ancha."}


PARTS["door_curtain_01"] = lambda: _curtain_parts("door_curtain_01")


# =========================================================================== folding tube chair
def fillet(pts, r, n=4):
    """Polyline with every inner corner rounded (quadratic arcs of n segments)."""
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        d1, d2 = (a - b).normalized(), (c - b).normalized()
        t = min(r / max(math.tan(d1.angle(d2) / 2), 1e-3), (a - b).length * 0.45, (c - b).length * 0.45)
        p1, p2 = b + d1 * t, b + d2 * t
        for k in range(n + 1):
            u = k / n
            out.append(p1 * (1 - u) ** 2 + b * (2 * u * (1 - u)) + p2 * (u * u))
    out.append(P[-1])
    return out


def _sling(name, cols, rows, fn, mat, th=0.003):
    """Fabric panel: fn(ci, ri) -> point. Solid (both sides) so it needs no double-sided material."""
    verts = [fn(ci, ri) for ri in range(rows) for ci in range(cols)]
    faces = [(ri * cols + ci, ri * cols + ci + 1, (ri + 1) * cols + ci + 1, (ri + 1) * cols + ci)
             for ri in range(rows - 1) for ci in range(cols - 1)]
    ob = mesh(name, verts, faces, mat, smooth=70)
    core.solidify(ob, th, offset=0.0)
    core.smooth(ob, 70)
    return ob


def _chair_parts(name):
    under = (0.5, 0.5, 0.49)
    m_tube = mats.smart(name + "_tube", (0.80, 0.80, 0.78), 0.4, 0.0, var=0.05, micro=0.03, micro_scale=200.0, bevel=0.002, layers=[
        mats.chips(color=under, amount=0.2, metal=0.9, scale=24.0),
        mats.rust(amount=0.2, scale=9.0, tex="rust_coarse_01", tex_scale=0.4, edge_boost=0.3, tint=(0.8, 0.62, 0.5)),
        mats.streaks(color=(0.3, 0.2, 0.12), amount=0.3), mats.dirt(amount=0.7, dist=0.03),
        mats.grime(height=0.14, amount=0.6), mats.dust(amount=0.5, scale=16.0)])
    m_arm = mats.smart(name + "_arm", (0.70, 0.69, 0.64), 0.55, 0.0, var=0.06, bevel=0.003, layers=[
        mats.fade(amount=0.4, z0=0.5, z1=0.66), mats.scratches(color=(0.8, 0.8, 0.78), amount=0.4, metal=0.0, rough=0.7),
        mats.dirt(amount=0.7, dist=0.02), mats.dust(amount=0.5)])

    def stripes(nb, st):
        x = nb.sep(nb.P())[0]
        t = nb.math("FRACT", nb.add(nb.mul(x, 1.0 / 0.235), 0.5))
        col = nb.ramp(t, [(0.0, (0.78, 0.74, 0.62)), (0.12, (0.07, 0.25, 0.30)), (0.30, (0.78, 0.74, 0.62)),
                          (0.38, (0.62, 0.20, 0.09)), (0.44, (0.78, 0.74, 0.62)), (0.56, (0.80, 0.56, 0.14)),
                          (0.62, (0.78, 0.74, 0.62)), (0.70, (0.07, 0.25, 0.30)), (0.88, (0.78, 0.74, 0.62))], "CONSTANT")
        st.col = nb.cmul(st.col, col)
    m_fab = mats.smart(name + "_fabric", (1.0, 1.0, 1.0), 0.92, 0.0, tex="rough_linen", tex_mode="tint", tex_scale=0.5,
                       bump_tex=0.4, var=0.06, bevel=0.0, layers=[
                           mats.custom(stripes), mats.fade(amount=0.6, z0=0.3, z1=0.9),
                           mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=7.0, detail=5)[0], 0.55, 0.8), (0.45, 0.40, 0.32), 0.95),
                           mats.dirt(amount=0.6, dist=0.03, color=(0.25, 0.21, 0.17)), mats.dust(amount=0.35)])
    R, xs, xi = 0.011, 0.262, 0.236
    parts = []
    tube = lambda nm, pts, rr=0.05: parts.append(geo.tube(nm, fillet(pts, rr), R, 8, m_tube, smooth_angle=80))  # noqa: E731
    tube("front", [(-xs, -0.205, 0.622), (-xs, -0.252, R), (xs, -0.252, R), (xs, -0.205, 0.622)])
    tube("rear", [(-xs, 0.152, 0.622), (-xs, 0.305, R), (xs, 0.305, R), (xs, 0.152, 0.622)])
    seat_z = lambda y: 0.386 + (0.20 - y) * 0.06  # noqa: E731
    tube("seat", [(-xi, 0.205, seat_z(0.205)), (-xi, -0.215, seat_z(-0.215)), (xi, -0.215, seat_z(-0.215)), (xi, 0.205, seat_z(0.205))], 0.045)
    b0, b1 = Vector((xi, 0.215, 0.30)), Vector((xi, 0.345, 0.885))
    tube("back", [(-b0.x, b0.y, b0.z), (-b1.x, b1.y, b1.z), (b1.x, b1.y, b1.z), (b0.x, b0.y, b0.z)], 0.06)
    for sx in (-1, 1):
        arm = geo.box("arm", (0.046, 0.53, 0.016), (sx * (xs + 0.002), 0.03, 0.638), m_arm, bevel=0.006, seg=1)
        parts.append(arm)
        for y, z, x in ((-0.2, 0.628, xs), (0.16, 0.628, xs), (-0.214, 0.41, (xs + xi) / 2), (0.224, 0.32, (xs + xi) / 2)):
            rv = geo.lathe("rivet", [(0.0085, 0.0), (0.0085, 0.003), (0.004, 0.006), (0.0, 0.006)], segs=6, mat=m_tube)
            rv.data.transform(Matrix.Translation((sx * (x + R * (1.0 if x == xs else 1.25)), y, z)) @ Matrix.Rotation(sx * math.pi / 2, 4, "Y"))
            parts.append(rv)
    cols = [-0.25, -0.238, -0.16, -0.08, 0.0, 0.08, 0.16, 0.238, 0.25]

    def seat(ci, ri):
        x = cols[ci]
        y = -0.215 + 0.42 * ri / 4
        edge = abs(x) > 0.245
        sag = 0.03 * (1 - (x / 0.238) ** 2) * math.sin(math.pi * (ri + 0.6) / 5.2) ** 0.8 if abs(x) < 0.23 else 0.0
        return Vector((x, y, seat_z(y) + (0.001 if edge else R + 0.002) - sag))
    parts.append(_sling("seatcloth", 9, 5, seat, m_fab))
    d = (b1 - b0).normalized()
    nb_ = Vector((0, d.z, -d.y))            # points to the back of the chair

    def back(ci, ri):
        x = cols[ci] * (xi / 0.238)
        s = 0.2 + 0.4 * ri / 3
        edge = abs(cols[ci]) > 0.245
        bulge = 0.028 * (1 - (cols[ci] / 0.238) ** 2) if abs(cols[ci]) < 0.23 else 0.0
        c = Vector((0, b0.y, b0.z)) + d * s
        return Vector((x, c.y, c.z)) - nb_ * (0.001 if edge else R + 0.002) + nb_ * (bulge + R + 0.002)
    parts.append(_sling("backcloth", 9, 4, back, m_fab))
    return parts


@kit.prop("chair_folding_01", surface="metal", category="street",
          render=dict(floor="cobble", views=[dict(az=225, elev=12, margin=1.2), dict(suffix="_rear", az=45, elev=10, margin=1.2)]))
def chair_folding_01():
    name = "chair_folding_01"
    col = export.col_boxes([((0, 0.03, 0.32), (0.57, 0.6, 0.64))])
    root = kit.standard(name, _chair_parts(name), 512, "metal", "street", col=col, lod1_ratio=0.35,
                        bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": "box",
            "notes": "Silla plegable de tubo esmaltado en blanco con asiento y respaldo de lona a rayas descolorida (crema, "
                     "verde azulado, teja y ocre) y apoyabrazos de plastico: 0.57 x 0.60 x 0.90 m, asiento a 0.40 m. Pivot = "
                     "centro de la huella en el suelo; el asiento mira a +Z (la espalda queda en -Z)."}


PARTS["chair_folding_01"] = lambda: _chair_parts("chair_folding_01")


# =========================================================================== look-dev entry
def pv():
    """FAC_PV=id[,id...] (several ids are laid out along X, FAC_GAP metres apart); FAC_LIFT raises them on a wall."""
    from lib import bake
    ids = os.environ["FAC_PV"].split(",")
    lift = float(os.environ.get("FAC_LIFT", "0"))
    gap = float(os.environ.get("FAC_GAP", "1.0"))
    for k, pid in enumerate(ids):
        parts = PARTS[pid]()
        tris = 0
        for p in parts:
            bake.prepare_part(p)
            p.location = ((k - (len(ids) - 1) / 2) * gap, 0, lift)      # object move: object-space masks stay put
            tris += core.tri_count(p)
        bpy.context.view_layer.update()
        print("PV", pid, "tris", tris, "parts", len(parts))
    if os.environ.get("FAC_WALL", "1") == "1" and lift:
        m = mats.smart("pv_wall", (0.86, 0.85, 0.82), 0.9, 0.0, tex="white_stucco", tex_mode="tint", bump_tex=0.3)
        geo.box("pv_wall", (6.0, 0.2, 5.0), (0, 0.1, 2.5), m)
