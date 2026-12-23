"""Parametric car kit: lofted lower body (with real cabin opening), lofted greenhouse with
classified glass / pillars / roof + inset rubber seals, boolean wheel wells, lathe wheels,
lights, bumpers, plates, mirrors, interior.

Blender space: front of the car at -Y (exports to glTF +Z), X = width, Z up, ground z=0.
Driver sits on the left (Spain, LHD) -> +X side when facing -Y.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib import core, geo, mats, text2d

# material slot indices used while building the shells
M_PAINT, M_TRIM, M_GLASS, M_INT, M_UNDER, M_ARCH, M_HEADLINER = range(7)


# --------------------------------------------------------------------------- curves
class Curve:
    """Monotone cubic (Fritsch-Carlson) interpolation through (x, y) points."""

    def __init__(self, pts):
        pts = sorted(pts)
        self.x = [p[0] for p in pts]
        self.y = [p[1] for p in pts]
        n = len(pts)
        if n == 1:
            self.m = [0.0]
            return
        d = [(self.y[i + 1] - self.y[i]) / (self.x[i + 1] - self.x[i]) for i in range(n - 1)]
        m = [d[0]] + [((d[i - 1] + d[i]) / 2 if d[i - 1] * d[i] > 0 else 0.0) for i in range(1, n - 1)] + [d[-1]]
        for i in range(n - 1):
            if d[i] == 0:
                m[i] = m[i + 1] = 0.0
            else:
                a, b = m[i] / d[i], m[i + 1] / d[i]
                s = a * a + b * b
                if s > 9:
                    t = 3 / math.sqrt(s)
                    m[i], m[i + 1] = t * a * d[i], t * b * d[i]
        self.m = m

    def __call__(self, x):
        xs = self.x
        if len(xs) == 1:
            return self.y[0]
        if x <= xs[0]:
            return self.y[0]
        if x >= xs[-1]:
            return self.y[-1]
        i = 0
        while xs[i + 1] < x:
            i += 1
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * self.y[i] + (t3 - 2 * t2 + t) * h * self.m[i] +
                (-2 * t3 + 3 * t2) * self.y[i + 1] + (t3 - t2) * h * self.m[i + 1])


class Spec(dict):
    __getattr__ = dict.get

    def c(self, key, y):
        cv = self.setdefault("_cv", {})
        if key not in cv:
            cv[key] = Curve(self[key])
        return cv[key](y)


# --------------------------------------------------------------------------- lower body
NLOW = 20          # points per half section
TOP0 = 13          # first segment index of the 'top' part (sill / hood / cabin interior)


def low_half(sp, y, kind):
    hw, zb, zs = sp.c("hw", y), sp.c("zb", y), sp.c("zs", y)
    rb, rs = sp.rb, sp.rs
    tumble, bulge, sh_in = sp.tumble, sp.bulge, sp.shoulder_in
    pts = []
    xb = hw - tumble - rb
    pts += [(0.0, zb), (xb * 0.5, zb), (xb, zb)]
    for a in (35, 70):
        pts.append((xb + rb * math.sin(math.radians(a)), zb + rb - rb * math.cos(math.radians(a))))
    z0, z1 = zb + rb, zs - rs
    ct, ca = sp.crease or (0.78, 0.0)
    for t in sorted((0.0, 0.3, 0.58, ct, 1.0) if ct not in (0.0, 0.3, 0.58, 1.0) else (0.0, 0.3, 0.45, 0.7, 1.0)):
        x = hw - tumble * (1 - t) ** 2 - sh_in * t ** 2 + bulge * math.sin(math.pi * t)
        if abs(t - ct) < 1e-6:
            x += ca
        pts.append((x, z0 + (z1 - z0) * t))
    xs_top = hw - sh_in - rs
    for a in (35, 65, 90):
        pts.append((xs_top + rs * math.cos(math.radians(a)), zs - rs + rs * math.sin(math.radians(a))))
    if kind == "top":
        zt = sp.c("zt", y)
        for j in range(1, 8):
            u = j / 7
            pts.append((xs_top * (1 - u), zs + (zt - zs) * (1 - (1 - u) ** 2)))
    else:
        zf = sp.z_floor
        wall = 0.075
        pts += [(xs_top - 0.04, zs + 0.003), (xs_top - wall, zs - 0.01), (xs_top - wall - 0.01, zs - 0.12),
                (xs_top - wall - 0.02, zf + 0.12), (xs_top - wall - 0.05, zf), (xs_top * 0.45, zf), (0.0, zf)]
    assert len(pts) == NLOW, len(pts)
    return pts


def _ring(half):
    """Full closed ring (x mirrored) from a half section running bottom-centre -> top-centre."""
    return half + [(-x, z) for (x, z) in reversed(half[1:-1])]


def lower_body(sp, mats_list):
    """Closed manifold lower shell. Stations: sp.low_stations [(y, kind)]."""
    bm = bmesh.new()
    rings = []
    for (y, kind) in sp.low_stations:
        ring = [bm.verts.new((x, y, z)) for (x, z) in _ring(low_half(sp, y, kind))]
        rings.append((ring, kind))
    n = len(rings[0][0])
    half_n = NLOW - 1                      # segments per half

    def seg_class(i, k_kind_a, k_kind_b):
        # i: segment index in full ring (0..n-1); map to half index
        hi = i if i < half_n else (n - 1 - i)
        if hi <= 2:
            return M_UNDER
        if hi < TOP0:
            return M_PAINT
        if hi == TOP0 and ("cabin" in (k_kind_a, k_kind_b)):
            return M_TRIM
        if "cabin" in (k_kind_a, k_kind_b):
            return M_INT
        return M_PAINT

    for k in range(len(rings) - 1):
        ra, ka = rings[k]
        rb_, kb = rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new([ra[i], ra[j], rb_[j], rb_[i]])
            except ValueError:
                continue
            f.material_index = seg_class(i, ka, kb)
    for ring, flip in ((rings[0][0], True), (rings[-1][0], False)):
        f = bm.faces.new(list(reversed(ring)) if flip else ring)
        f.material_index = M_PAINT
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = core.obj_from_bmesh(sp.name + "_lower", bm)
    for m in mats_list:
        ob.data.materials.append(m)
    return ob


def cut_wheel_wells(sp, body, arch_mat):
    R = sp.arch_r
    for yw in (sp.wheel_yf, sp.wheel_yr):
        for side in (1, -1):
            x_in = sp.c("hw", yw) - sp.well_depth
            length = 0.6
            cut = geo.cylinder("__cut", R, length, 40, loc=(0, 0, 0))
            cut.data.transform(Matrix.Rotation(math.radians(90), 4, "Y"))     # axis -> X
            x0 = x_in if side > 0 else -(x_in + length)
            cut.data.transform(Matrix.Translation((x0, yw, sp.wheel_zc + sp.arch_dz)))
            core.set_material(cut, arch_mat)
            m = body.modifiers.new("Bool", "BOOLEAN")
            m.operation = "DIFFERENCE"
            m.object = cut
            m.solver = "EXACT"
            m.material_mode = "TRANSFER"
            core.apply_modifiers(body)
            core.delete(cut)
    return body


# --------------------------------------------------------------------------- greenhouse
GS, GR, GF = 4, 3, 4          # side / rail / roof segments per half


def gh_half(sp, y):
    zb = sp.c("zs", y) - 0.004
    zr = sp.c("zr", y)
    h = max(zr - zb, 0.0)
    gb, gt = sp.c("gw_b", y), sp.c("gw_t", y)
    rr = min(sp.rail_r, h * 0.45)
    pts = []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = gb + (gt - gb) * t - sp.gh_curve * math.sin(math.pi * t) * min(1.0, h / 0.3)
        pts.append((x, zb + (h - rr) * t))
    for a in (30, 60, 90):
        pts.append((gt - rr + rr * math.cos(math.radians(a)), zb + h - rr + rr * math.sin(math.radians(a))))
    xr = gt - rr
    crown = sp.crown * min(1.0, h / 0.25)
    for j in range(1, 5):
        u = j / 4
        pts.append((xr * (1 - u), zb + h + crown * (1 - (1 - u) ** 2)))
    return pts


def greenhouse(sp, mats_list, glass_mat):
    """Returns (shell_object, glass_object, headliner_object)."""
    bm = bmesh.new()
    stations = sp.gh_stations
    rows = []
    for y in stations:
        half = gh_half(sp, y)
        full = [(-x, z) for (x, z) in half] + [(x, z) for (x, z) in reversed(half[:-1])]
        rows.append([bm.verts.new((x, y, z)) for (x, z) in full])
    n = len(rows[0])
    hn = GS + GR + GF          # segments per half
    tags = {}
    for k in range(len(rows) - 1):
        yc = (stations[k] + stations[k + 1]) / 2
        for i in range(n - 1):
            try:
                f = bm.faces.new([rows[k][i], rows[k][i + 1], rows[k + 1][i + 1], rows[k + 1][i]])
            except ValueError:
                continue
            hi = i if i < hn else (n - 2 - i)
            side = -1 if i < hn else 1
            tag = "paint"
            if hi >= GS + GR:                                   # roof band
                if sp.ws[0] < yc < sp.ws[1]:
                    tag = "ws"
                elif sp.rw and sp.rw[0] < yc < sp.rw[1]:
                    tag = "rw"
            elif hi < GS:                                        # side band
                for wi, (y0, y1) in enumerate(sp.side_windows):
                    if y0 < yc < y1:
                        tag = f"side{wi}_{side}"
                if tag == "paint" and sp.black_bpillar:
                    for (y0, y1) in sp.black_bpillar:
                        if y0 < yc < y1:
                            tag = "trim"
            f.material_index = M_TRIM if tag == "trim" else M_PAINT
            if tag not in ("paint", "trim"):
                tags.setdefault(tag, []).append(f)
    # optional vertical rear cap (vans)
    if sp.gh_rear_cap:
        ring = rows[-1]
        f = bm.faces.new(ring)
        f.material_index = M_PAINT
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    # outward normals: the roof centre face must point up
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    if top.normal.z < 0:
        for f in bm.faces:
            f.normal_flip()
    glass_faces = []
    for tag, faces in tags.items():
        faces = [f for f in faces if f.is_valid]
        if not faces:
            continue
        res = bmesh.ops.inset_region(bm, faces=faces, thickness=sp.seal_w, depth=-0.007, use_even_offset=True,
                                     use_boundary=True)
        for f in res["faces"]:
            f.material_index = M_TRIM
        glass_faces += faces
    for f in glass_faces:
        f.material_index = M_GLASS
    ob = core.obj_from_bmesh(sp.name + "_gh", bm)
    for m in mats_list:
        ob.data.materials.append(m)
    # split glass out
    glass = split_material(ob, M_GLASS, sp.name + "_glass")
    core.set_material(glass, glass_mat)
    # headliner / pillar trims seen from inside: inward offset copy of the shell
    head = core.duplicate(ob, sp.name + "_headliner")
    bmh = bmesh.new()
    bmh.from_mesh(head.data)
    bmh.normal_update()
    offs = {v: -v.normal * 0.022 for v in bmh.verts}
    for v, d in offs.items():
        v.co += d
    for f in bmh.faces:
        f.normal_flip()
        f.material_index = 0
    bmh.to_mesh(head.data)
    bmh.free()
    head.data.materials.clear()
    head.data.materials.append(mats_list[M_HEADLINER])
    return ob, glass, head


def split_material(ob, idx, name):
    """Move faces with material index idx into a new object (returned)."""
    new = core.duplicate(ob, name)
    for o, keep in ((ob, False), (new, True)):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        dead = [f for f in bm.faces if (f.material_index == idx) != keep]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    return new


def split_by_material(ob):
    """{slot_index: object} - separates a multi-material shell (for texel weights)."""
    out = {}
    used = sorted({p.material_index for p in ob.data.polygons})
    for i in used[1:]:
        out[i] = split_material(ob, i, f"{ob.name}_m{i}")
    out[used[0]] = ob
    return out


# --------------------------------------------------------------------------- front / rear outline helpers
def y_front(sp, x):
    """Front surface y at half-width |x| (inverse of hw near the nose)."""
    x = abs(x)
    y = sp.y_f
    if x <= sp.c("hw", y):
        return y
    lo, hi = sp.y_f, sp.y_f + 0.8
    for _ in range(40):
        mid = (lo + hi) / 2
        if sp.c("hw", mid) < x:
            lo = mid
        else:
            hi = mid
    return hi


def y_rear(sp, x):
    x = abs(x)
    y = sp.y_r
    if x <= sp.c("hw", y):
        return y
    lo, hi = sp.y_r - 0.8, sp.y_r
    for _ in range(40):
        mid = (lo + hi) / 2
        if sp.c("hw", mid) < x:
            hi = mid
        else:
            lo = mid
    return lo


def place_on_end(ob, sp, x_c, width, end="front", proud=0.004):
    """Rotate/translate an object modelled facing -Y (centred on x=0, front face at y=0) onto the
    front or rear surface at x_c, following the corner curvature (pushed out by the sagitta)."""
    f = y_front if end == "front" else y_rear
    xa, xb = x_c - width / 2, x_c + width / 2
    ya, yb = f(sp, xa), f(sp, xb)
    dx, dy = xb - xa, yb - ya
    ang = math.atan2(dy, dx)
    ln = math.hypot(dx, dy)
    # outward normal of the chord
    nx, ny = (dy / ln, -dx / ln) if end == "front" else (-dy / ln, dx / ln)
    sag = 0.0
    for i in range(1, 12):
        x = xa + dx * i / 12
        y = f(sp, x)
        d = (x - xa) * nx + (y - ya) * ny
        sag = max(sag, d)
    if end == "rear":
        ob.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
    ob.data.transform(Matrix.Rotation(ang, 4, "Z"))
    cx, cy = (xa + xb) / 2 + nx * (sag + proud), (ya + yb) / 2 + ny * (sag + proud)
    ob.data.transform(Matrix.Translation((cx, cy, 0)))
    return ob


# --------------------------------------------------------------------------- bumpers
def bumper(sp, end, z_c, height, depth, mat, wrap=0.42, out=0.03, name="bumper", r=0.03):
    f = y_front if end == "front" else y_rear
    pts = []
    hwm = max(sp.c("hw", y) for y in (sp.y_f + 0.5, sp.y_r - 0.5))
    # side wrap (left, going toward the end), across, right side back
    sgn = -1 if end == "front" else 1
    yend = sp.y_f if end == "front" else sp.y_r
    ys = [yend - sgn * wrap * t for t in (1.0, 0.75, 0.5, 0.3, 0.16, 0.07)]
    off = out - depth / 2
    for y in ys:
        pts.append(Vector((-(sp.c("hw", y) + off * 0.8), y, z_c)))
    xs = [-hwm * a for a in (0.93, 0.85, 0.7, 0.45, 0.2, 0.0, -0.2, -0.45, -0.7, -0.85, -0.93)]
    for x in xs:
        pts.append(Vector((x, f(sp, x) + sgn * off, z_c)))
    for y in reversed(ys):
        pts.append(Vector(((sp.c("hw", y) + off * 0.8), y, z_c)))
    prof = geo.rounded_rect_pts(height, depth, r, 3)
    radii = [1.0] * len(pts)
    for i, k in enumerate((0.45, 0.75, 0.93)):
        radii[i] = k
        radii[-1 - i] = k
    ob = geo.tube(name, pts, 1.0, mat=mat, profile=prof, caps=True, up_hint=(0, 0, 1), smooth_angle=50, radii=radii)
    # orient: the profile y axis (B) must point outwards; check the middle section
    return ob


# --------------------------------------------------------------------------- wheels
def tire_profile(R, Rr, w):
    return [(Rr + 0.004, -w * 0.40), (Rr + 0.02, -w * 0.47), (Rr + 0.05, -w * 0.51), (R - 0.045, -w * 0.53),
            (R - 0.018, -w * 0.50), (R - 0.004, -w * 0.43), (R, -w * 0.34), (R, -w * 0.12), (R, w * 0.12),
            (R, w * 0.34), (R - 0.004, w * 0.43), (R - 0.018, w * 0.50), (R - 0.045, w * 0.53),
            (Rr + 0.05, w * 0.51), (Rr + 0.02, w * 0.47), (Rr + 0.004, w * 0.40)]


def wheel(sp, mats_w, style="hubcap", burned=False):
    """One wheel at the origin, axle along X, outer face toward +X. Returns list of parts."""
    R, Rr, w = sp.tire_R, sp.rim_R, sp.tire_w
    parts = []

    def to_axle(o):
        o.data.transform(Matrix.Rotation(math.radians(90), 4, "Y"))
        return o

    if not burned:
        tp = tire_profile(R, Rr, w)
        tire = geo.lathe("tire", tp, segs=40, smooth_angle=50, planar=0)
        core.set_material(tire, mats_w["tire"])
        parts.append(to_axle(tire))
    # steel rim
    rim_p = [(Rr + 0.010, w * 0.43), (Rr + 0.013, w * 0.40), (Rr + 0.004, w * 0.37), (Rr - 0.006, w * 0.33),
             (Rr - 0.01, w * 0.05), (Rr * 0.93, w * 0.02), (Rr * 0.80, w * 0.10), (Rr * 0.55, w * 0.16),
             (0.085, w * 0.17), (0.07, w * 0.22), (0.035, w * 0.24), (0.0, w * 0.24)]
    if burned:
        rim_p = [(Rr - 0.006, -w * 0.42), (Rr + 0.012, -w * 0.45)] + rim_p
    elif style == "hubcap":
        rim_p = rim_p[:5] + [(Rr * 0.8, w * 0.10), (0.0, w * 0.12)]      # dish hidden under the hubcap
    rim = geo.lathe("rim", rim_p, segs=32 if style == "hubcap" else 40, smooth_angle=45)
    core.set_material(rim, mats_w["rim"])
    parts.append(to_axle(rim))
    if style == "hubcap" and not burned:
        cap = geo.lathe("hubcap", [(Rr + 0.006, w * 0.44), (Rr + 0.002, w * 0.47), (Rr * 0.9, w * 0.50),
                                   (Rr * 0.6, w * 0.53), (0.07, w * 0.56), (0.05, w * 0.575), (0.0, w * 0.578)],
                        segs=40, smooth_angle=40)
        core.set_material(cap, mats_w["hubcap"])
        parts.append(to_axle(cap))
    else:
        for i in range(4 if style != "van" else 5):
            n_ = 4 if style != "van" else 5
            a = math.tau * i / n_
            nut = geo.cylinder("nut", 0.011, 0.018, 6, loc=(0.055 * math.cos(a), 0.055 * math.sin(a), w * 0.23),
                               bevel=0.002)
            core.set_material(nut, mats_w["rim"])
            parts.append(to_axle(nut))
    if burned:
        disc = geo.lathe("disc", [(0.06, -w * 0.15), (0.125, -w * 0.15), (0.13, -w * 0.12), (0.13, w * 0.0),
                                  (0.06, w * 0.0)], segs=32)
        core.set_material(disc, mats_w["rim"])
        parts.append(to_axle(disc))
    return parts


def place_wheels(sp, parts_proto, drop=0.0):
    """Instantiate the 4 wheels (shared UV island group)."""
    out = []
    for (yw, side) in ((sp.wheel_yf, 1), (sp.wheel_yf, -1), (sp.wheel_yr, 1), (sp.wheel_yr, -1)):
        for p in parts_proto:
            o = core.duplicate(p, f"{p.name}_{len(out)}")
            if side < 0:
                o.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
            o.data.transform(Matrix.Translation((side * sp.wheel_x, yw, sp.wheel_zc - drop)))
            o["uv_share"] = "wheel_" + p.name
            o["uv_mode"] = p.get("uv_mode", "own")
            if "texel_weight" in p:
                o["texel_weight"] = p["texel_weight"]
            out.append(o)
    core.delete(parts_proto)
    return out


# --------------------------------------------------------------------------- interior
def interior(sp, m_seat, m_dash, burned=False):
    parts = []
    zf = sp.z_floor
    for (yc, xs, wid) in sp.seats:
        for x in xs:
            if burned:
                # springs / frame only
                frame = geo.tube("seatframe", [(x - wid / 2, yc - 0.22, zf + 0.30), (x + wid / 2, yc - 0.22, zf + 0.30),
                                               (x + wid / 2, yc + 0.22, zf + 0.30), (x - wid / 2, yc + 0.22, zf + 0.30)],
                                 0.012, 6, closed=True, mat=m_seat)
                back = geo.tube("seatback", [(x - wid / 2, yc + 0.22, zf + 0.30), (x - wid / 2, yc + 0.34, zf + 0.85),
                                             (x + wid / 2, yc + 0.34, zf + 0.85), (x + wid / 2, yc + 0.22, zf + 0.30)],
                                0.012, 6, mat=m_seat, caps=False)
                parts += [frame, back]
                for i in range(5):
                    xx = x - wid / 2 + wid * (i + 0.5) / 5
                    sp_ = geo.tube("spring", [(xx, yc - 0.2, zf + 0.30 + 0.02 * math.sin(t * 9)) if False else
                                              (xx, yc - 0.2 + 0.4 * t, zf + 0.29 + 0.015 * math.sin(t * 25)) for t in [j / 12 for j in range(13)]],
                                   0.004, 4, mat=m_seat, caps=False)
                    parts.append(sp_)
                continue
            cush = geo.box("cushion", (wid, 0.50, 0.13), (x, yc, zf + 0.22), m_seat, bevel=0.035, seg=3)
            bk = geo.box("backrest", (wid, 0.12, 0.58), (0, 0, 0), m_seat, bevel=0.035, seg=3)
            bk.data.transform(Matrix.Rotation(math.radians(-14), 4, "X"))
            bk.data.transform(Matrix.Translation((x, yc + 0.27, zf + 0.54)))
            parts += [cush, bk]
            if wid < 0.7:
                hr = geo.box("headrest", (wid * 0.55, 0.09, 0.17), (0, 0, 0), m_seat, bevel=0.03, seg=2)
                hr.data.transform(Matrix.Rotation(math.radians(-14), 4, "X"))
                hr.data.transform(Matrix.Translation((x, yc + 0.35, zf + 0.92)))
                parts.append(hr)
    # dashboard
    yd = sp.dash_y
    zb = sp.c("zs", yd)
    hw = sp.c("hw", yd) - 0.1
    dash = geo.box("dash", (hw * 2, 0.40, 0.26), (0, yd + 0.05, zb - 0.10), m_dash, bevel=0.04, seg=3)
    parts.append(dash)
    if not burned:
        xs_ = 0.37
        ring = geo.tube("steer", [(0.18 * math.cos(a), 0, 0.18 * math.sin(a)) for a in [math.tau * i / 24 for i in range(24)]],
                        0.016, 8, closed=True, mat=m_dash)
        ring.data.transform(Matrix.Rotation(math.radians(-25), 4, "X"))
        ring.data.transform(Matrix.Translation((xs_, yd + 0.42, zb + 0.02)))
        col = geo.tube("column", [(xs_, yd + 0.42, zb + 0.02), (xs_, yd + 0.15, zb - 0.1)], 0.03, 8, mat=m_dash)
        parts += [ring, col]
    return parts


# --------------------------------------------------------------------------- lights & small parts
def round_poly(pts, r=0.05, n=4):
    """Fillet every corner of a closed polygon with a quadratic arc of radius ~r (clamped per edge)."""
    out = []
    m = len(pts)
    for i in range(m):
        a, p, b = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % m])
        da, db = (a - p), (b - p)
        ra = min(r, da.length * 0.45)
        rb = min(r, db.length * 0.45)
        p0 = p + da.normalized() * ra
        p1 = p + db.normalized() * rb
        for j in range(n + 1):
            t = j / n
            q = p0 * (1 - t) ** 2 + p * 2 * t * (1 - t) + p1 * t * t
            out.append((q.x, q.y))
    return out


def chaikin(pts, it=2, closed=True):
    for _ in range(it):
        out = []
        n = len(pts)
        for i in range(n if closed else n - 1):
            a, b = pts[i], pts[(i + 1) % n]
            out.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
            out.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))
        pts = out
    return pts


def lens(name, w, h, depth, r, mat, bevel=0.006, poly=None, mirror=False):
    """Light / grille body. poly: list of (u, v) in -0.5..0.5 units (scaled by w, h), rounded by chaikin."""
    if poly:
        pts = [(u * w * (-1 if mirror else 1), v * h) for (u, v) in poly]
        if mirror:
            pts.reverse()
        pts = chaikin(pts, 3)
    else:
        pts = geo.rounded_rect_pts(w, h, r, 4)
    ob = geo.extrude(name, pts, depth, mat, plane="XZ", bevel=bevel, seg=2)
    # extruded toward -Y from y=0: front face at y=-depth; shift so the front face is at y=0
    ob.data.transform(Matrix.Translation((0, depth, 0)))
    return ob


def plate_graphic(text, name):
    """Fictional plate: white field, blue band with a flower emblem + 'LF', black characters."""
    return text2d.graphic(name, 1040, 220, [
        {"rect": (0, 0, 1040, 220), "color": (0.92, 0.92, 0.9), "radius": 18},
        {"rect": (8, 8, 1032, 212), "color": (0.06, 0.06, 0.06), "radius": 14},
        {"rect": (14, 14, 1026, 206), "color": (0.93, 0.93, 0.91), "radius": 11},
        {"rect": (14, 14, 120, 206), "color": (0.05, 0.18, 0.55)},
        {"circle": (67, 140, 30), "color": (0.95, 0.8, 0.15), "ring": 7},
        {"circle": (67, 140, 9), "color": (0.95, 0.8, 0.15)},
        {"text": "LF", "font": "sans_bold", "size": 64, "x": 67, "y": 30, "color": (0.95, 0.95, 0.95)},
        {"text": text, "font": "narrow_bold", "size": 168, "x": 578, "y": 46, "color": (0.04, 0.04, 0.04),
         "spacing": 1.12, "scale_x": 1.12},
    ])


def plate(name, mat):
    ob = geo.box(name, (0.52, 0.008, 0.112), (0, 0, 0), mat, bevel=0.002, seg=1)
    return ob


# --------------------------------------------------------------------------- projected patches
def project_patch(target, poly, name, mat, axis="Y", sign=1, offset=0.003, res=0.02, skirt=0.012, bulge=0.0):
    """Build a thin shell following `target`'s surface inside a 2D outline.
    axis='Y': poly is (x, z); rays travel along sign*Y (sign=+1 -> front surface, -1 -> rear).
    axis='X': poly is (y, z); rays travel along sign*X (sign=+1 hits the -X side)."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(target, dg)
    from mathutils.geometry import delaunay_2d_cdt
    # resample the outline at ~res spacing, add a jittered interior grid, constrained Delaunay
    outline = []
    n = len(poly)
    for i in range(n):
        a, b = Vector(poly[i]), Vector(poly[(i + 1) % n])
        k = max(1, int((b - a).length / res + 0.5))
        for j in range(k):
            outline.append(a.lerp(b, j / k))
    us = [p.x for p in outline]
    vs_ = [p.y for p in outline]
    pts = [p.to_2d() for p in outline]
    gap = res * 1.15
    row = 0
    v = min(vs_) + gap * 0.5
    from mathutils.geometry import intersect_point_line

    def inside(p):
        c = False
        for i in range(len(outline)):
            a, b = outline[i], outline[(i + 1) % len(outline)]
            if (a.y > p.y) != (b.y > p.y):
                x = a.x + (p.y - a.y) / (b.y - a.y) * (b.x - a.x)
                if p.x < x:
                    c = not c
        return c

    while v < max(vs_):
        u = min(us) + gap * (0.5 + 0.5 * (row % 2))
        while u < max(us):
            q = Vector((u, v))
            if inside(q) and min((q - o.to_2d()).length for o in outline) > res * 0.55:
                pts.append(q)
            u += gap
        v += gap * 0.866
        row += 1
    nb_ = len(outline)
    edges = [(i, (i + 1) % nb_) for i in range(nb_)]
    res_cdt = delaunay_2d_cdt(pts, edges, [list(range(nb_))], 1, 1e-6)
    out_verts, out_edges, out_faces = res_cdt[0], res_cdt[1], res_cdt[2]
    bm = bmesh.new()
    if axis == "Y":
        bv = [bm.verts.new((p.x, 0.0, p.y)) for p in out_verts]
    else:
        bv = [bm.verts.new((0.0, p.x, p.y)) for p in out_verts]
    for fc in out_faces:
        try:
            bm.faces.new([bv[i] for i in fc])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    d = Vector((0, sign, 0)) if axis == "Y" else Vector((sign, 0, 0))
    boundary = {v for e in bm.edges if e.is_boundary for v in e.verts}
    # distance to boundary for the bulge
    bpts = [v.co.copy() for v in boundary]
    nrm = {}
    for v in bm.verts:
        o = v.co - d * 10.0
        hit = bvh.ray_cast(o, d)
        if hit[0] is None:
            continue
        loc, n = hit[0], hit[1]
        if n.dot(d) > 0:
            n = -n
        b = 0.0
        if bulge > 0 and bpts:
            dm = min((v.co - p).length for p in bpts)
            b = bulge * min(1.0, dm / 0.05)
        v.co = loc + n * (offset + b)
        nrm[v] = n
    bm.normal_update()
    for fc in bm.faces:
        avg = sum((nrm.get(v, -d) for v in fc.verts), Vector())
        if fc.normal.dot(avg) < 0:
            fc.normal_flip()
    if skirt > 0:
        edges = [e for e in bm.edges if e.is_boundary]
        res_ = bmesh.ops.extrude_edge_only(bm, edges=edges)
        for v in [g for g in res_["geom"] if isinstance(g, bmesh.types.BMVert)]:
            v.co += d * skirt
    ob = core.obj_from_bmesh(name, bm, mat)
    core.smooth(ob, 50)
    ob["uv_mode"] = "smart"
    return ob


def mirror_housing(name, mat, w=0.17, d=0.085, h=0.105):
    """Aerodynamic mirror shell: bevelled box tapered toward the front (-Y), flat glass side at +Y."""
    ob = geo.box(name, (w, d, h), (0, 0, 0), mat, bevel=min(0.03, w * 0.18, h * 0.18), seg=4, smooth_angle=60)
    for v in ob.data.vertices:
        t = (v.co.y + d / 2) / d          # 0 front .. 1 back
        k = 0.72 + 0.28 * t
        v.co.x *= 1.0 if v.co.x > 0 else 1.0
        v.co.z *= k
        if v.co.x > 0:
            v.co.x *= 0.85 + 0.15 * t
    ob["uv_mode"] = "smart"
    return ob
