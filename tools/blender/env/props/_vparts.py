"""Vehicle parts: wheels (tyre, rim, cover / alloy face, brake, nuts), lamp internals, mirrors, wipers, plates,
handles, antenna. Everything is original, generic geometry (no real model or brand).

Wheel space: axle = X, outer face = +X, centre at the origin.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from lib import core, geo
from props import _vcut as vc
from props import _vshell as vs

TAU = math.tau


# --------------------------------------------------------------------------- generic helpers
def lathe_x(name, prof, segs=48, mat=None, halves=1, u_ref=None, smooth=40.0, uv_off=(0.0, 0.0)):
    """Revolve an (x, r) profile around the X axis. Normals: (-dr, dx) of the profile direction (walk +x for an
    outer skin, walk towards the axis for a face looking at +x). UV: u = angle * u_ref, v = profile length;
    halves > 1 cuts the strip into that many islands stacked in v."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    n = len(prof)
    vl = [0.0]
    for k in range(1, n):
        vl.append(vl[-1] + math.dist(prof[k], prof[k - 1]))
    u_ref = u_ref or max(p[1] for p in prof)
    rings = []
    for (x, r) in prof:
        if r < 1e-6:
            rings.append([bm.verts.new((x, 0, 0))] * segs)
        else:
            rings.append([bm.verts.new((x, r * math.cos(TAU * i / segs), r * math.sin(TAU * i / segs))) for i in range(segs)])
    for k in range(n - 1):
        for i in range(segs):
            j = (i + 1) % segs
            a, b, c, d = rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]
            h = (i * halves) // segs
            a0 = TAU * i / segs - h * TAU / halves
            a1 = a0 + TAU / segs
            vo = h * (vl[-1] + 0.03) + uv_off[1]
            uv = {a: (a0 * u_ref + uv_off[0], vl[k] + vo), b: (a1 * u_ref + uv_off[0], vl[k] + vo),
                  c: (a1 * u_ref + uv_off[0], vl[k + 1] + vo), d: (a0 * u_ref + uv_off[0], vl[k + 1] + vo)}
            if a is b and c is d:
                continue
            if a is b:
                vsq = [a, c, d]
                uv[a] = ((a0 + a1) / 2 * u_ref + uv_off[0], vl[k] + vo)
            elif c is d:
                vsq = [a, b, c]
                uv[c] = ((a0 + a1) / 2 * u_ref + uv_off[0], vl[k + 1] + vo)
            else:
                vsq = [a, b, c, d]
            try:
                f = bm.faces.new(vsq)
            except ValueError:
                continue
            for lp in f.loops:
                lp[uvl].uv = uv[lp.vert]
    ob = core.obj_from_bmesh(name, bm, mat)
    core.smooth(ob, smooth)
    ob["uv_mode"] = "own"
    return ob


def xform(ob, loc=(0, 0, 0), rot=(0, 0, 0), scale=None):
    m = Matrix.Translation(Vector(loc)) @ (Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[0], 4, "X"))
    if scale is not None:
        m = m @ Matrix.Diagonal((*scale, 1.0))
    ob.data.transform(m)
    ob.data.update()
    return ob


def rbox(name, size, r=0.03, mat=None, loc=(0, 0, 0), levels=1, top_r=None, taper=0.0, crown=0.0, sq=2.6):
    """Soft rounded box (subdivided ring stack): size (x, y, z), corner extent r, centred on loc.
    taper > 0 narrows the top; crown bulges the top face."""
    sx, sy, sz = size
    r = min(r, sx * 0.45, sy * 0.45)
    rz = min(top_r if top_r is not None else r, sz * 0.45)
    cols = vs.Cols(nxh=1, nc=2, side=(0.0, 1.0))
    p = vs.L(hw=sx / 2, yf=-sy / 2, yr=sy / 2, axf=r, ayf=r, nf=sq, axr=r, ayr=r, nr=sq)
    pt = p.inset(taper, taper, taper) if taper else p
    k = 0.55
    rings = [vs.ring(p.inset(rz * k, rz * k, rz * k), -sz / 2, uv="bottom"),
             vs.ring(p, -sz / 2 + rz * k),
             vs.ring(pt, sz / 2 - rz * k),
             vs.ring(pt.inset(rz * k, rz * k, rz * k), sz / 2, crown, uv="top")]
    ob = vs.build(name, cols, rings, cap_top={}, cap_bottom={}, levels=levels, mats=[mat] if mat else ())
    ob.data.transform(Matrix.Translation(Vector(loc)))
    return ob


def tube(name, pts, radius, sides=8, mat=None, radii=None, caps=True):
    ob = geo.tube(name, pts, radius=radius, sides=sides, mat=mat, caps=caps, radii=radii)
    return ob


# --------------------------------------------------------------------------- wheel
def tyre_profile(W=0.175, R=0.292, Rr=0.178, grooves=3, gw=0.0085, gd=0.0065):
    hw = W / 2
    te = hw * 0.80                     # tread edge
    side = [(hw * 0.80, Rr + 0.002), (hw * 0.86, Rr + 0.010), (hw * 0.99, Rr + 0.030), (hw * 1.065, Rr + (R - Rr) * 0.48),
            (hw * 1.05, R - 0.036), (hw * 0.975, R - 0.017), (hw * 0.89, R - 0.006)]
    pts = [(-x, r) for (x, r) in side]

    def crown(x):
        return R - 0.0035 * (x / te) ** 2
    xs = [-te + 2 * te * (i + 1) / (grooves + 1) for i in range(grooves)]
    pts.append((-te, crown(te)))
    for xg in xs:
        r0 = crown(xg)
        pts += [(xg - gw / 2, r0), (xg - gw / 2 + 0.0012, r0 - gd), (xg + gw / 2 - 0.0012, r0 - gd), (xg + gw / 2, r0)]
    pts.append((te, crown(te)))
    pts += [(x, r) for (x, r) in reversed(side)]
    # v ranges (profile length) of the tread band, for the tread pattern in the material
    vl = [0.0]
    for k in range(1, len(pts)):
        vl.append(vl[-1] + math.dist(pts[k], pts[k - 1]))
    i0 = len(side)
    i1 = len(pts) - len(side) - 1
    return pts, (vl[i0], vl[i1], vl[-1])


def face_disc(name, R, xprof, style, M, segs=96, detail=True):
    """Wheel face (plastic cover or alloy): polar grid on the dome x(r), spokes with real openings.
    style: n spokes, r0 / r1 radial extent of the openings, w = opening width fraction of the sector (0..1),
    slot = True for parallel-sided slots (cover) instead of sectors, rad = corner radius, depth of the walls,
    rib = spoke relief height, mat."""
    n = style.get("n", 8)
    r0, r1 = style.get("r0", 0.085), style.get("r1", R - 0.022)
    radii = sorted(set([0.0, 0.022, 0.04, 0.058, r0 - 0.012, r0, (r0 * 2 + r1) / 3, (r0 + r1 * 2) / 3, r1, r1 + 0.010,
                        R - 0.006, R]))
    xs = vs.Spline(xprof)
    rib = style.get("rib", 0.004)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    kind = bm.faces.layers.int.new("f_kind")

    def relief(r, a):
        # spokes slightly proud of the web, fading at hub and rim
        s = 0.5 + 0.5 * math.cos(a * n)
        return rib * (s ** 2) * vs.smoothstep(r0 - 0.03, r0 + 0.01, r) * (1 - vs.smoothstep(r1 - 0.005, r1 + 0.02, r))
    rings = []
    for r in radii:
        if r < 1e-6:
            rings.append([bm.verts.new((float(xs(0.0)), 0, 0))] * segs)
        else:
            rings.append([bm.verts.new((float(xs(r)) + float(relief(r, TAU * i / segs)), r * math.cos(TAU * i / segs),
                                        r * math.sin(TAU * i / segs))) for i in range(segs)])
    # walk towards the axis -> normals +x
    for k in range(len(radii) - 1, 0, -1):
        for i in range(segs):
            j = (i + 1) % segs
            a, b, c, d = rings[k][i], rings[k][j], rings[k - 1][j], rings[k - 1][i]
            vsq = [a, b, c] if c is d else [a, b, c, d]
            try:
                f = bm.faces.new(vsq)
            except ValueError:
                continue
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co.y, lp.vert.co.z)
    bm.normal_update()
    vc.store_normals(bm)
    sector = TAU / n
    w = style.get("w", 0.6)
    rad = style.get("rad", 0.012)
    off = style.get("phase", 0.5)

    def field(X):
        y, z = X[:, 1], X[:, 2]
        rho = np.hypot(y, z)
        th = np.arctan2(z, y)
        d = (th / sector - off) % 1.0 - 0.5            # -0.5 .. 0.5 across one sector, 0 = opening axis
        if style.get("slot"):
            half = np.full(len(X), w * sector * (r0 + r1) / 4)
        else:
            half = w * sector * rho / 2
        P = np.column_stack([d * sector * rho, rho])
        q = np.abs(P - np.array([0.0, (r0 + r1) / 2])) - np.column_stack([half - rad, np.full(len(X), (r1 - r0) / 2 - rad)])
        return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(np.maximum(q[:, 0], q[:, 1]), 0.0) - rad
    if style.get("open", True):
        vc.refine_near(bm, field, 0.010, 0.016 if detail else 0.03, passes=2)
        fs = vc.cut_region(bm, field)
        be = vc.boundary_edges(fs)
        vc.delete_faces(bm, fs)
        depth = style.get("depth", 0.012)
        be = [e for e in be if e.is_valid and len(e.link_faces) == 1]
        vc.extrude_edges(bm, be, lambda P, N, s: P - np.array([depth, 0.0, 0.0]), 1, 1, kind, 2)
    ob = core.obj_from_bmesh(name, bm)
    ob.data.materials.append(M[style.get("mat", "hubcap")])
    ob.data.materials.append(M["wheel_dark"])
    vc.apply_normals(ob)
    ob["uv_mode"] = "own"
    return ob


def wheel(name, M, W=0.175, R=0.292, Rr=0.178, style=None, detail=True, nuts=4, seed=0):
    """One wheel, list of parts. style: see face_disc (+ 'kind': 'cover' | 'alloy')."""
    style = dict(style or {})
    cover = style.get("kind", "cover") == "cover"
    segs = 48 if detail else 24
    parts = []
    prof, tv = tyre_profile(W, R, Rr)
    tyre = lathe_x(name + "_tyre", prof, segs, M["tyre"], halves=2, u_ref=R, smooth=38)
    tyre["tread_v"] = list(tv)
    parts.append(tyre)
    hw = W / 2
    xo = hw * 0.80                                    # outer bead seat
    # rim: outer lip, bead seat, drop barrel (inside view), inner lip
    lip = Rr + 0.013
    rim_prof = [(xo - 0.030, Rr - 0.030), (xo - 0.012, Rr - 0.012), (xo - 0.003, Rr - 0.002), (xo + 0.004, Rr + 0.004),
                (xo + 0.009, lip - 0.003), (xo + 0.0125, lip), (xo + 0.010, lip + 0.003), (xo + 0.004, lip + 0.001),
                (xo, Rr + 0.004)]
    # walk so that the visible (outer / axis-facing) side gets the normals
    rim = lathe_x(name + "_rim", rim_prof[::-1], 36 if detail else 16, M["rim" if cover else style.get("mat", "alloy")],
                  u_ref=Rr, smooth=50)
    parts.append(rim)
    barrel = lathe_x(name + "_barrel", [(-xo, Rr - 0.004), (-xo + 0.02, Rr - 0.022), (xo - 0.03, Rr - 0.030)][::-1],
                     24 if detail else 12, M["wheel_dark"], u_ref=Rr * 0.5, smooth=60)
    barrel["texel_weight"] = 0.4
    parts.append(barrel)
    # face
    xf = xo - 0.012                                   # face plane near the rim
    dish = style.get("dish", 0.012)
    Rf = Rr - (0.004 if cover else 0.014)
    if cover:
        xprof = [(0.0, xf + dish * 0.6), (0.045, xf + dish * 0.7), (0.075, xf + dish), (Rf * 0.8, xf + dish * 0.75),
                 (Rf - 0.012, xf + dish * 0.2), (Rf, xf - 0.004)]
    else:
        xprof = [(0.0, xf - dish * 0.2), (0.04, xf - dish * 0.1), (0.07, xf - dish * 0.6), (Rf * 0.7, xf - dish * 0.35),
                 (Rf - 0.01, xf + 0.002), (Rf, xf + 0.004)]
    style.setdefault("mat", "hubcap" if cover else "alloy")
    face = face_disc(name + "_face", Rf, xprof, style, M, 72 if detail else 32, detail)
    parts.append(face)
    xs = vs.Spline(xprof)
    # steel wheel centre (cover) / hub + brake visible through the openings
    xb = xf - 0.035
    if cover:
        steel = lathe_x(name + "_steel", [(xf - 0.006, Rr - 0.004), (xf - 0.014, Rr * 0.72), (xf - 0.004, Rr * 0.45),
                                          (xf - 0.004, 0.0)], 32 if detail else 12, M["steel"], u_ref=Rr * 0.6, smooth=50)
        steel["texel_weight"] = 0.6
        parts.append(steel)
    rd = style.get("disc_r", Rr * 0.74)
    disc = lathe_x(name + "_disc", [(xb + 0.006, rd), (xb + 0.006, rd * 0.56), (xb + 0.022, rd * 0.50), (xb + 0.024, 0.0)],
                   40 if detail else 14, M["brake"], u_ref=rd, smooth=40)
    parts.append(disc)
    edge = lathe_x(name + "_discedge", [(xb - 0.006, rd), (xb + 0.006, rd)], 40 if detail else 14, M["brake"], u_ref=rd)
    edge["texel_weight"] = 0.5
    parts.append(edge)
    cal = rbox(name + "_caliper", (0.062, 0.115, 0.058), 0.014, M["caliper"], levels=0)
    xform(cal, (xb + 0.004, 0.0, rd - 0.012))
    xform(cal, rot=(math.radians(style.get("cal_ang", 62)), 0, 0))
    parts.append(cal)
    # nuts + centre cap
    pcd = style.get("pcd", 0.050)
    if detail:
        for i in range(nuts):
            a = TAU * (i + 0.5) / nuts
            xn = float(xs(pcd))
            nut = lathe_x(f"{name}_nut{i}", [(xn - 0.002, 0.0088), (xn + 0.009, 0.0088), (xn + 0.011, 0.0062), (xn + 0.011, 0.0)],
                          6, M["nut"], smooth=25)
            xform(nut, (0, pcd * math.cos(a), pcd * math.sin(a)))
            nut["uv_share"] = name + "_nut"
            parts.append(nut)
    cap_r = style.get("cap_r", 0.027)
    xc = float(xs(0.0))
    cap = lathe_x(name + "_cap", [(xc - 0.002, cap_r), (xc + 0.004, cap_r * 0.96), (xc + 0.008, cap_r * 0.7), (xc + 0.009, 0.0)],
                  20 if detail else 8, M["hubcap" if cover else "chrome"], smooth=50)
    parts.append(cap)
    if detail:
        valve = tube(name + "_valve", [(xo - 0.004, 0.0, Rr - 0.010), (xo + 0.012, 0.0, Rr - 0.020), (xo + 0.030, 0.0, Rr - 0.026)],
                     0.0035, 6, M["wheel_dark"])
        xform(valve, rot=(math.radians(40 + 97 * seed), 0, 0))
        parts.append(valve)
    return parts


def place_wheels(parts_one, positions, name, as_objects=False):
    """Duplicate a finished (baked, joined) wheel object to every position: (x, y, z, spin_deg, steer_deg).
    x > 0 = left side (outer face +X); the right side is the same wheel turned around. The contact patch is
    flattened on the ground. as_objects: keep the mesh at the origin and move the object instead (look-dev
    previews, where the procedural materials need the wheel's own coordinates)."""
    out = []
    for k, (x, y, z, spin, steer) in enumerate(positions):
        o = core.duplicate(parts_one, f"{name}_wheel{k}")
        m = Matrix.Rotation(math.radians(spin), 4, "X")
        if x < 0:
            m = Matrix.Rotation(math.pi, 4, "Z") @ m
        m = Matrix.Translation(Vector((x, y, z))) @ Matrix.Rotation(math.radians(steer), 4, "Z") @ m
        if as_objects:
            o.matrix_world = m
            out.append(o)
            continue
        o.data.transform(m)
        n = len(o.data.vertices)
        co = np.empty(n * 3)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        low = co[:, 2] < 0.0005
        if low.any():
            co[low, 2] = 0.0005
            o.data.vertices.foreach_set("co", co.ravel())
        o.data.update()
        out.append(o)
    return out


# --------------------------------------------------------------------------- lamps
def reflector(name, M, r=0.07, depth=0.045, bulb="clear", segs=28, mat="reflector"):
    """Parabolic bowl looking at -Y (front lamp); rotate for the rear. Returns parts."""
    prof = []
    n = 6
    for i in range(n + 1):
        t = i / n
        rr = r * (1 - t)
        prof.append((depth * (1 - (rr / r) ** 2), max(rr, 0.0)))      # x = depth at the axis, 0 at the rim
    bowl = lathe_x(name + "_bowl", prof[::-1], segs, M[mat], smooth=60)     # axis -> rim: the concave side gets the normals
    parts = [bowl]
    if bulb:
        b = lathe_x(name + "_bulb", [(depth * 0.05, 0.0), (depth * 0.12, 0.007), (depth * 0.3, 0.011), (depth * 0.55, 0.0105),
                                     (depth * 0.9, 0.006), (depth * 0.95, 0.0)], 10, M["bulb_" + bulb], smooth=60)
        parts.append(b)
    # bowl axis X (opening towards -x) -> opening towards -Y
    for p in parts:
        xform(p, rot=(0, 0, math.radians(90)))
    return parts


# --------------------------------------------------------------------------- small exterior parts
def plate(name, M, mat, w=0.52, h=0.112, frame=True):
    """Number plate modelled around the origin, facing -Y. Its front face keeps planar UVs for the decal."""
    ob = geo.box(name, (w, 0.004, h), (0, -0.002, 0), M[mat], bevel=0.0012, seg=1)
    parts = [ob]
    if frame:
        fr = geo.box(name + "_frame", (w + 0.022, 0.012, h + 0.022), (0, 0.004, 0), M["trim"], bevel=0.004, seg=1)
        parts.append(fr)
    return parts


def mirror(name, M, side=1.0, body_mat="trim"):
    """Door mirror modelled for the left side (x > 0), attached at the origin: stalk + housing + mirror glass
    (looking back, +Y). side = -1 mirrors it."""
    house = rbox(name + "_house", (0.19, 0.085, 0.125), 0.035, M[body_mat], loc=(0.135, 0.0, 0.03), levels=1, top_r=0.04)
    stalk = rbox(name + "_stalk", (0.075, 0.06, 0.05), 0.016, M["trim"], loc=(0.025, 0.005, 0.0), levels=1)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    w, h, r = 0.158, 0.094, 0.022
    pts = geo.rounded_rect_pts(w, h, r, seg=4)
    vsl = [bm.verts.new((0.135 + px, 0.0425 + 0.0008, 0.03 + pz)) for (px, pz) in pts]
    f = bm.faces.new(vsl)
    for lp in f.loops:
        lp[uvl].uv = (lp.vert.co.x, lp.vert.co.z)
    bm.normal_update()
    if f.normal.y < 0:
        f.normal_flip()
    glass = core.obj_from_bmesh(name + "_glass", bm, M["mirror"])
    glass["uv_mode"] = "own"
    parts = [house, stalk, glass]
    if side < 0:
        for p in parts:
            p.data.transform(Matrix.Diagonal((-1, 1, 1, 1)))
            p.data.flip_normals()
    return parts


def wiper(name, M, pivot, tip, body, blade_len=0.48, side_dir=1.0):
    """Wiper resting on the glass: arm from the pivot to the blade centre, blade tangent to the surface.
    pivot / tip: points above the body; they are dropped on the clean surface along -normal."""
    def drop(p):
        loc, nrm = body.ray((p[0], p[1], p[2] + 0.4), (0, 0.15, -1))
        return (loc, nrm.normalized()) if loc is not None else (Vector(p), Vector((0, 0, 1)))
    p0, n0 = drop(pivot)
    p1, n1 = drop(tip)
    parts = []
    lift = 0.016
    a = p0 + n0 * 0.02
    b = p1 + n1 * lift
    mid = a.lerp(b, 0.55) + (n0 + n1) * 0.012
    parts.append(tube(name + "_arm", [a, mid, b], 0.0045, 6, M["trim"], radii=[0.006, 0.0045, 0.0035]))
    parts.append(lathe_x(name + "_pivot", [(0.0, 0.016), (0.012, 0.014), (0.02, 0.008), (0.02, 0.0)], 12, M["trim"], smooth=50))
    m = Matrix.Translation(p0) @ n0.to_track_quat("X", "Z").to_matrix().to_4x4()
    parts[-1].data.transform(m)
    # blade: perpendicular to the arm, following the glass
    arm = (b - a)
    t = arm - n1 * arm.dot(n1)          # the blade lies along the arm, on the glass
    if t.length < 1e-6:
        t = Vector((1, 0, 0))
    t.normalize()
    pts = []
    for i in range(7):
        s = (i / 6 - 0.5) * blade_len
        q = p1 + t * s
        loc, nrm = body.ray(q + n1 * 0.3, -n1)
        pts.append((loc + nrm.normalized() * 0.007) if loc is not None else q + n1 * 0.007)
    parts.append(tube(name + "_blade", pts, 0.0055, 5, M["rubber"]))
    spine = [p + n1 * 0.007 for p in pts[1:-1]]
    parts.append(tube(name + "_spine", spine, 0.003, 4, M["trim"]))
    return parts


def antenna(name, M, base, length=0.34, lean=0.35):
    b = Vector(base)
    tip = b + Vector((0, math.sin(lean) * length, math.cos(lean) * length))
    rod = tube(name + "_rod", [b, tip], 0.0022, 5, M["trim"], radii=[0.0028, 0.0014])
    foot = rbox(name + "_foot", (0.03, 0.055, 0.016), 0.009, M["trim"], loc=(b.x, b.y + 0.008, b.z + 0.004), levels=0)
    return [rod, foot]


def handle_unit(name, M, mat="trim", w=0.135, h=0.044, t=0.010):
    """Pull handle of a 90s door as one black plastic unit: rounded bezel standing a few mm proud of the skin, the flap
    in its upper half and the dark finger cup under it. Modelled around the origin facing -Y (placed with
    _vbody.place_on); being its own geometry, its outline does not depend on the resolution of the body cage."""
    bez = rbox(name + "_bezel", (w, h, t), 0.013, M[mat], levels=1, top_r=0.003)
    bez.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))          # plan (x, y) -> (x, z); top face -> outwards
    flap = geo.box(name + "_flap", (w * 0.84, 0.009, h * 0.40), (0, -t / 2 - 0.003, h * 0.19), M[mat], bevel=0.0035, seg=2)
    cup = geo.box(name + "_cup", (w * 0.80, 0.0016, h * 0.30), (0, -t / 2 - 0.0003, -h * 0.21), M["gap"], bevel=0.0, seg=1)
    return [bez, flap, cup]


def fuel_flap(name, M, w=0.15, h=0.14, r=0.045, t=0.008):
    """Fuel filler flap as its own part: a painted rounded plate a couple of mm proud of the wing, on a slightly
    bigger dark plate that reads as the gap around it. (A 15 cm circle carved in the 11 cm cells of a rear wing
    comes out as a black polygon.) Modelled around the origin facing -Y (placed with _vbody.place_on)."""
    rot = Matrix.Rotation(math.radians(90), 4, "X")
    back = rbox(name + "_gap", (w + 0.008, h + 0.008, t * 0.6), r + 0.004, M["gap"], levels=1, top_r=0.001)
    flap = rbox(name + "_flap", (w, h, t), r, M["paint"], levels=1, top_r=0.0025)
    for o in (back, flap):
        o.data.transform(rot)
    return [back, flap]


def handle_bar(name, M, mat="trim", w=0.105, h=0.022, t=0.012):
    """Flap of a pull handle, modelled around the origin facing -Y (placed with _vbody.place_on)."""
    return geo.box(name, (w, t, h), (0, 0, 0), M[mat], bevel=0.004, seg=2)
