"""Parked 50 cc city scooter on its centre stand: original generic design, invented badge "TERRAL 50".
Blender: front = -Y, width = X, up = Z (same id, pivot and footprint as the first version of this prop).

Panels are subdivided ring stacks (props/_vshell) plus lathed / tubular parts (props/_vparts), baked into one 2K
atlas: materials scooter_01 (opaque), scooter_01_paint (tintable panels, baked NEUTRAL like the cars: the `color`
of the map instance is the colour of the scooter; without it the scooter is off-white) and scooter_01_glass
(headlamp lens, alpha blend). Both wheels share a 1K set (scooter_01_wheel).
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib import core, export, geo, kit, mats, text2d
from props import _vmat as vm
from props import _vparts as vp
from props import _vpipe
from props import _vshell as vs
from props._vbody import Spec

L = vs.L
R = vs.ring
INK = (0.03, 0.03, 0.035)
R_W, W_W, R_RIM = 0.250, 0.110, 0.152          # 12" wheels
Y_F, Y_R = -0.64, 0.58                           # axles

RENDER = dict(floor="cobble", views=[dict(az=215, elev=12, margin=1.1), dict(suffix="_rear", az=35, elev=14, margin=1.1)])
TINTS = {"teal": [0.05, 0.33, 0.36], "red": [0.55, 0.05, 0.04], "white": [0.95, 0.95, 0.92], "black": [0.04, 0.04, 0.045],
         "cream": [0.90, 0.80, 0.58], "blue": [0.10, 0.27, 0.55], "yellow": [0.85, 0.60, 0.06], "grey": [0.45, 0.46, 0.48]}


def spec(name="scooter_01"):
    return Spec(name=name, tint=TINTS["white"], tyre_size="120/70-12 51P", alloy_color=(0.50, 0.51, 0.52),
                plate=("TR", "4K 82"))


# --------------------------------------------------------------------------- materials
def _speedo(name):
    it = [{"rect": (0, 0, 256, 256), "color": (0.02, 0.02, 0.022)},
          {"circle": (128, 128, 112), "color": (0.75, 0.75, 0.72), "ring": 5}]
    for k in range(9):
        a = math.radians(225 - k * 33.75)
        it.append({"circle": (128 + 92 * math.cos(a), 128 + 92 * math.sin(a), 6), "color": (0.85, 0.85, 0.8)})
    for k, t in enumerate(("0", "20", "40", "60", "80")):
        a = math.radians(225 - k * 67.5)
        it.append({"text": t, "font": "sans_bold", "size": 26, "x": 128 + 66 * math.cos(a), "y": 118 + 66 * math.sin(a),
                   "color": (0.85, 0.85, 0.8)})
    it.append({"poly": [(124, 124), (132, 132), (60, 196), (54, 190)], "color": (0.85, 0.22, 0.08)})
    it.append({"circle": (128, 128, 12), "color": (0.05, 0.05, 0.05)})
    it.append({"text": "km/h", "font": "sans_bold", "size": 22, "x": 128, "y": 62, "color": (0.6, 0.6, 0.58)})
    return text2d.graphic(name, 256, 256, it)


def _plate(name, lines):
    """Invented two-line moped plate (same made-up style as the car plates: white field, green band, sun)."""
    return text2d.graphic(name, 360, 280, [
        {"rect": (0, 0, 360, 280), "color": (0.05, 0.05, 0.05), "radius": 20},
        {"rect": (7, 7, 353, 273), "color": (0.93, 0.93, 0.91), "radius": 15},
        {"rect": (7, 213, 353, 273), "color": (0.03, 0.30, 0.22)},
        {"circle": (60, 243, 15), "color": (0.96, 0.82, 0.18)},
        {"text": "CS", "font": "sans_bold", "size": 40, "x": 300, "y": 228, "color": (0.95, 0.95, 0.95)},
        {"text": lines[0], "font": "sans_bold", "size": 86, "x": 180, "y": 128, "color": INK, "spacing": 1.1},
        {"text": lines[1], "font": "sans_bold", "size": 96, "x": 180, "y": 30, "color": INK, "spacing": 1.05}])


def fall_scratches(amount=0.7):
    """The scooter has been dropped on its right side more than once: scrapes down to the plastic on the bulges."""
    def f(nb, st):
        x, y, z = vm.xyz(nb)
        nx = nb.sep(nb.geo.outputs["Normal"])[0]
        side = nb.mul(nb.mr(x, -0.13, -0.19), nb.mr(nx, -0.55, -0.9))
        n, _ = nb.noise(nb.vscale(nb.P(), (4.0, 4.0, 90.0)), scale=5.0, detail=3, rough=0.6, distortion=0.5)
        line = nb.mr(nb.math("ABSOLUTE", nb.sub(n, 0.5)), 0.05, 0.0)
        n2, _ = nb.noise(scale=5.0, detail=2)
        m = nb.mul(nb.mul(line, side), nb.mul(nb.mr(n2, 0.38, 0.58), amount), clamp=True)
        mats._apply(nb, st, m, (0.20, 0.20, 0.21), 0.65, None, -0.2)
    return f


def vent_slots(y0=0.40, y1=0.60, z0=0.435, z1=0.515):
    """Slanted cooling slots moulded into both side panels (dark, recessed)."""
    def f(nb, st):
        x, y, z = vm.xyz(nb)
        nx = nb.math("ABSOLUTE", nb.sep(nb.geo.outputs["Normal"])[0])
        box = nb.mul(nb.mul(nb.mr(y, y0, y0 + 0.012), nb.mr(y, y1, y1 - 0.012)),
                     nb.mul(nb.mr(z, z0, z0 + 0.008), nb.mr(z, z1, z1 - 0.008)))
        s = vm.stripes(nb, nb.add(y, nb.mul(z, 0.55)), 0.034, 0.42, 0.18)
        m = nb.mul(nb.mul(box, s), nb.mr(nx, 0.45, 0.6))
        mats._apply(nb, st, m, (0.012, 0.012, 0.013), 0.75, 0.0, -1.2)
    return f


def _split(ob, mat, attr, fn):
    """Give `mat` to the faces whose mean cage coordinate `attr` (v_col / v_ring, see _vshell) satisfies fn."""
    me = ob.data
    me.materials.append(mat)
    idx = len(me.materials) - 1
    vals = [d.value for d in me.attributes[attr].data]
    for p in me.polygons:
        v = sum(vals[i] for i in p.vertices) / len(p.vertices)
        if fn(v, p):
            p.material_index = idx
    return ob


def materials(sp):
    n = sp.name
    M = {}
    b = vm.PAINT_BASE
    badge = text2d.graphic(n + "_badge", 512, 128, [{"text": "TERRAL", "font": "sans_bold_italic", "size": 96, "x": 256, "y": 30,
                                                     "color": (0.9, 0.9, 0.9), "spacing": 1.05}])
    b50 = text2d.graphic(n + "_b50", 256, 128, [{"text": "50", "font": "sans_bold_italic", "size": 104, "x": 128, "y": 24,
                                                 "color": (0.9, 0.9, 0.9)}])
    sx = lambda nb: nb.sep(nb.P())[0]
    lay = [
        vm.masked(mats.decal(badge, mats.vec_plane("X", "Z", -0.085, 0.085, 0.715, 0.7575), opacity=1.0, rough=0.2, metal=1.0, dh=0.5,
                             mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -0.30, -0.32))),
        vm.masked(mats.decal(b50, mats.vec_plane("Y", "Z", 0.60, 0.72, 0.555, 0.615), opacity=1.0, rough=0.2, metal=1.0, dh=0.5,
                             mask_fn=lambda nb: nb.mr(sx(nb), 0.08, 0.10))),
        vm.masked(mats.decal(b50, mats.vec_plane("-Y", "Z", -0.72, -0.60, 0.555, 0.615), opacity=1.0, rough=0.2, metal=1.0, dh=0.5,
                             mask_fn=lambda nb: nb.mr(sx(nb), -0.08, -0.10))),
        mats.fade(amount=0.3, lighten=0.05, desat=0.0, z0=0.3, z1=1.0),
        vm.rain_marks(0.75, 0.25),
        vm.masked(vent_slots()),
        vm.masked(vm.stone_chips(0.6)),
        vm.masked(fall_scratches()),
        vm.masked(mats.dirt(amount=0.55, dist=0.02, color=(0.10, 0.085, 0.07), lo=0.25, hi=0.8)),
        vm.masked(mats.grime(height=0.45, amount=0.45, color=(0.30, 0.26, 0.21), scale=5.0), keep=0.25),
        vm.masked(vm.top_dust(0.5), keep=0.5),
        mats.custom(vm.cover_to_emit),
    ]
    M["paint"] = mats.smart(n + "_paint_src", (b, b, b), 0.16, 0.0, var=0.012, var_scale=0.7, micro=0.0, bevel=0.003,
                            group="paint", layers=lay)
    vm.no_glow(M["paint"])
    wear = [vm.sun_fade_plastic(0.5), mats.scratches(color=(0.16, 0.16, 0.165), amount=0.5, rough=0.7, metal=0.0, stretch=(1, 1, 20), scale=4),
            mats.dirt(amount=0.5, dist=0.03), mats.grime(height=0.4, amount=0.5), mats.dust(amount=0.45)]
    M["plastic"] = mats.smart(n + "_plastic", (0.035, 0.035, 0.037), 0.6, 0.0, var=0.08, micro=0.0008, micro_scale=200, layers=wear)
    M["case"] = mats.smart(n + "_case", (0.045, 0.045, 0.048), 0.55, 0.0, var=0.08, micro=0.0012, micro_scale=140, layers=wear)

    def ribs(nb, st):
        x, y, z = vm.xyz(nb)
        s = vm.stripes(nb, y, 0.022, 0.55, 0.2)
        st.h = nb.add(st.h, nb.mul(s, 1.2))
        st.col = nb.mixc(nb.mul(nb.sub(1.0, s), 0.5), st.col, (0.10, 0.09, 0.075))
    M["mat"] = mats.smart(n + "_mat", (0.022, 0.022, 0.023), 0.8, 0.0, var=0.06, bump_dist=0.004, layers=[
        mats.custom(ribs), mats.dirt(amount=0.7, dist=0.03, color=(0.16, 0.13, 0.10)), mats.dust(amount=0.6)])
    M["rubber"] = mats.smart(n + "_rubber", (0.02, 0.02, 0.021), 0.78, 0.0, var=0.06, micro=0.001, micro_scale=260, layers=[
        mats.dust(amount=0.4)])

    def seams(nb, st):
        x, y, z = vm.xyz(nb)
        s = vm.stripes(nb, y, 0.075, 0.08, 0.04)
        st.h = nb.sub(st.h, nb.mul(s, 0.8))
        n1, _ = nb.noise(scale=40, detail=3)
        st.rough = nb.add(st.rough, nb.mul(nb.sub(n1, 0.5), 0.12), clamp=True)
    M["seat"] = mats.smart(n + "_seat", (0.028, 0.027, 0.027), 0.46, 0.0, tex="brown_leather", tex_mode="tint", tex_scale=0.2,
                           bump_tex=0.35, var=0.06, bevel=0.004, layers=[
        mats.custom(seams), mats.edge_wear(color=(0.12, 0.11, 0.10), amount=0.5, metal=0.0, rough=0.7, radius=0.02),
        mats.dust(amount=0.5)])
    M["chrome"] = mats.smart(n + "_chrome", (0.84, 0.84, 0.85), 0.10, 1.0, var=0.04, layers=[
        mats.dirt(amount=0.5, dist=0.02), mats.rust(amount=0.12, scale=22, tex_scale=0.2)])
    M["alloy"] = mats.smart(n + "_alloy", (0.52, 0.53, 0.54), 0.38, 0.9, var=0.05, micro=0.0008, micro_scale=180, layers=[
        mats.dirt(amount=0.6, dist=0.03, color=(0.07, 0.06, 0.05)), mats.dust(amount=0.3)])
    M["engine"] = mats.smart(n + "_engine", (0.36, 0.36, 0.36), 0.55, 0.85, var=0.08, micro=0.002, micro_scale=120, layers=[
        mats.dirt(amount=0.8, dist=0.04, color=(0.035, 0.03, 0.025)), mats.grime(height=0.5, amount=0.7, color=(0.10, 0.08, 0.06)),
        mats.dust(amount=0.4)])
    M["steel"] = mats.smart(n + "_steel", (0.03, 0.03, 0.032), 0.55, 0.3, var=0.1, layers=[
        mats.rust(amount=0.45, scale=12, tex_scale=0.25), mats.grime(height=0.3, amount=0.6)])
    M["exhaust"] = mats.smart(n + "_exhaust", (0.16, 0.15, 0.14), 0.55, 0.7, var=0.1, layers=[
        mats.rust(amount=0.65, scale=9, tex_scale=0.25), mats.dirt(amount=0.6, dist=0.03, color=(0.03, 0.03, 0.03))])
    M["spring"] = mats.smart(n + "_spring", (0.50, 0.05, 0.04), 0.4, 0.3, var=0.05, bump_dist=0.006, layers=[
        mats.custom(lambda nb, st: st.__setitem__("h", nb.add(st.h, nb.mul(vm.stripes(nb, nb.sep(nb.P())[2], 0.021, 0.5, 0.3), 1.5)))),
        mats.dirt(amount=0.7, dist=0.02), mats.rust(amount=0.3, scale=20, tex_scale=0.2)])
    M["mirror"] = mats.smart(n + "_mirrorglass", (0.82, 0.84, 0.85), 0.04, 1.0, var=0.02, bevel=0.0, layers=[
        mats.dirt(amount=0.3, dist=0.02)])
    M["reflector"] = mats.smart(n + "_reflector", (0.93, 0.93, 0.94), 0.68, 0.7, var=0.0, bevel=0.0)   # satin: no SSR
    M["bulb_clear"] = mats.smart(n + "_bulb", (0.85, 0.86, 0.84), 0.08, 0.0, var=0.0, bevel=0.0, spec=1.0)
    for k in ("reflector", "bulb_clear"):
        vm.ao_floor(M[k], 0.75)

    def lens(nb, st):
        x, y, z = vm.xyz(nb)
        fl = vm.stripes(nb, x, 0.008, 0.5, 0.5)
        st.h = nb.add(st.h, nb.mul(fl, 0.5))
        st.alpha = 0.24
    M["lens_clear"] = mats.smart(n + "_lensclear", (0.80, 0.83, 0.85), 0.08, 0.0, var=0.0, bump_dist=0.002, bevel=0.0,
                                 group="glass", spec=1.0, layers=[mats.custom(lens), mats.dust(amount=0.3)])
    M["lens_clear"].surface_render_method = "BLENDED"
    vm.ao_floor(M["lens_clear"], 1.0)

    def cells(nb, st):
        x, y, z = vm.xyz(nb)
        c = nb.maxf(vm.stripes(nb, x, 0.007, 0.25, 0.2), vm.stripes(nb, z, 0.007, 0.25, 0.2))
        st.h = nb.sub(st.h, nb.mul(c, 0.6))
        st.col = nb.mixc(nb.mul(c, 0.4), st.col, (0.12, 0.003, 0.003))
    M["lens_red"] = mats.smart(n + "_lensred", (0.42, 0.012, 0.012), 0.12, 0.0, var=0.03, bump_dist=0.002, bevel=0.003, spec=1.0,
                               layers=[mats.custom(cells), mats.dust(amount=0.4)])
    M["amber"] = mats.smart(n + "_amber", (0.80, 0.33, 0.03), 0.14, 0.0, var=0.03, bump_dist=0.002, bevel=0.003, spec=1.0,
                            layers=[mats.custom(cells), mats.dust(amount=0.4)])
    M["gauges"] = mats.smart(n + "_gauges", (0.012, 0.012, 0.014), 0.2, 0.0, var=0.0, bevel=0.0, layers=[
        mats.decal(_speedo(n + "_speedo"), mats.vec_plane("-X", "-Y", -0.048, 0.048, 0.207, 0.303), opacity=1.0, rough=0.25),
        mats.dust(amount=0.3)])
    M["plate"] = mats.smart(n + "_plate", (0.9, 0.9, 0.88), 0.35, 0.0, var=0.03, bevel=0.0015, layers=[
        mats.decal(_plate(n + "_plateimg", sp.plate), mats.vec_plane("-X", "Z", -0.085, 0.085, sp.plate_z - 0.066, sp.plate_z + 0.066),
                   opacity=1.0, rough=0.4),
        mats.dirt(amount=0.6, dist=0.02), mats.grime(height=0.6, amount=0.4, color=(0.3, 0.27, 0.22)), mats.dust(amount=0.3)])
    return M


# --------------------------------------------------------------------------- parts
def _mudguard(name, mat, cy, cz, r0, half_w, a0, a1, n_a=18, n_x=4, thick=0.005, skirt=0.035):
    """Thick arc over a wheel centred at (cy, cz). Angles in degrees from the rear horizontal (+Y) over the top
    to the front; outer radius r0 on the centre line, `skirt` lower at the edges."""
    bm = bmesh.new()
    xs = [half_w * math.sin(math.pi / 2 * i / n_x) for i in range(-n_x, n_x + 1)]
    rows = []
    for j in range(n_a + 1):
        a = math.radians(a0 + (a1 - a0) * j / n_a)
        row = []
        for x in xs:
            r = r0 - skirt * (abs(x) / half_w) ** 2.6
            row.append(bm.verts.new((x, cy + r * math.cos(a), cz + r * math.sin(a))))
        rows.append(row)
    fs = []
    for j in range(n_a):
        for i in range(len(xs) - 1):
            fs.append(bm.faces.new([rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]]))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    c = Vector((0, cy, cz))
    f0 = fs[len(fs) // 2]
    if f0.normal.dot(f0.calc_center_median() - c) < 0:
        for f in fs:
            f.normal_flip()
    bmesh.ops.solidify(bm, geom=fs, thickness=thick)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = core.obj_from_bmesh(name, bm, mat)
    core.smooth(ob, 50)
    return ob


def _mirror_x(ob, name):
    o = core.duplicate(ob, name)
    o.data.transform(Matrix.Diagonal((-1, 1, 1, 1)))
    o.data.flip_normals()
    return o


def wheel_parts(sp, Mw):
    """One wheel at the origin (axle = X), finished on both sides (a scooter wheel is seen from left and right)."""
    style = dict(kind="alloy", n=5, r0=0.046, r1=0.118, w=0.64, rad=0.012, depth=0.008, rib=0.004, dish=0.008, cap_r=0.022,
                 disc_r=0.098, cal_ang=205)
    parts = vp.wheel(sp.name + "_w", Mw, W_W, R_W, R_RIM, style, True, nuts=0)
    extra = []
    for p in parts:
        if p.name.endswith(("_rim", "_face", "_cap")):
            extra.append(_mirror_x(p, p.name + "_b"))
    return [p for p in parts if not p.name.endswith("_valve")] + extra


def body_parts(sp, M):
    """Everything but the wheels. Returns (parts, hull sources)."""
    n = sp.name
    P = []
    add = P.append
    cols = vs.Cols(nxh=2, nc=2, side=(0.0, 0.5, 1.0))
    # ---- leg shield / front apron (leans back with the steering head, bulges forward over the wheel)
    ap = dict(axf=0.10, ayf=0.07, nf=2.2, axr=0.05, ayr=0.03, nr=2.4)
    apron = vs.build(n + "_apron", cols, [
        R(L(hw=0.150, yf=-0.365, yr=-0.255, bowf=-0.005, bowr=-0.008, **ap), 0.285, uv="bottom"),
        R(L(hw=0.210, yf=-0.385, yr=-0.265, bowf=-0.01, bowr=-0.015, **ap), 0.40),
        R(L(hw=0.235, yf=-0.455, yr=-0.275, bowf=0.04, bowr=-0.025, **ap), 0.58),
        R(L(hw=0.220, yf=-0.435, yr=-0.270, bowf=0.05, bowr=-0.025, **ap), 0.76),
        R(L(hw=0.165, yf=-0.390, yr=-0.255, bowf=0.04, bowr=-0.015, **ap), 0.90),
        R(L(hw=0.108, yf=-0.355, yr=-0.245, bowf=0.03, bowr=-0.008, **ap), 0.975, uv="top"),
    ], cap_top={}, cap_bottom={}, mats=[M["paint"]], levels=2)
    _split(apron, M["plastic"], "v_col", lambda v, p: v > 7.0)           # rider-facing side: moulded black plastic
    _split(apron, M["plastic"], "v_ring", lambda v, p: v < 0.5)
    add(apron)
    add(vp.rbox(n + "_horn", (0.10, 0.014, 0.05), 0.012, M["plastic"], loc=(0, -0.448, 0.47), levels=0))
    for s in (1.0, -1.0):
        add(vp.rbox(n + "_find", (0.07, 0.03, 0.036), 0.012, M["amber"], loc=(s * 0.172, -0.452, 0.66), levels=1))
    key = geo.cylinder(n + "_key", 0.016, 0.014, 12, (0, 0, 0), M["chrome"])
    key.data.transform(Matrix.Translation((0.085, -0.262, 0.80)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    add(key)
    add(vp.tube(n + "_hook", [(0.0, -0.27, 0.70), (0.0, -0.235, 0.695), (0.0, -0.23, 0.72)], 0.005, 6, M["chrome"]))
    # ---- floorboard, rubber mat, belly
    floor = vp.rbox(n + "_floor", (0.37, 0.52, 0.075), 0.028, M["plastic"], loc=(0, -0.02, 0.268), levels=1)
    add(floor)
    add(geo.box(n + "_mat", (0.30, 0.36, 0.008), (0, -0.06, 0.308), M["mat"], bevel=0.002, seg=1))
    belly = vp.rbox(n + "_belly", (0.24, 0.66, 0.11), 0.04, M["plastic"], loc=(0, 0.03, 0.185), levels=1)
    add(belly)
    # ---- rear body: under-seat fairing running into a pointed tail
    rb = dict(axf=0.08, ayf=0.06, nf=2.3, axr=0.13, ayr=0.22, nr=2.0)
    body = vs.build(n + "_rbody", cols, [
        R(L(hw=0.135, yf=0.06, yr=0.66, **rb), [(0, 0.30), (1, 0.345)], uv="bottom"),
        R(L(hw=0.180, yf=0.035, yr=0.80, **rb), [(0, 0.40), (1, 0.47)]),
        R(L(hw=0.195, yf=0.020, yr=0.90, **rb), [(0, 0.54), (1, 0.62)]),
        R(L(hw=0.180, yf=0.020, yr=0.945, **rb), [(0, 0.66), (1, 0.735)]),
        R(L(hw=0.145, yf=0.035, yr=0.930, **rb), [(0, 0.725), (1, 0.775)], 0.008, uv="top"),
    ], cap_top={}, cap_bottom={}, mats=[M["paint"]], levels=2)
    _split(body, M["plastic"], "v_ring", lambda v, p: v < 0.5)           # lower skirt
    add(body)
    seat = vp.rbox(n + "_seat", (0.29, 0.62, 0.095), 0.05, M["seat"], loc=(0, 0.33, 0.797), levels=2, top_r=0.045, crown=0.012)
    add(seat)
    add(vp.rbox(n + "_tail", (0.13, 0.034, 0.055), 0.014, M["lens_red"], loc=(0, 0.948, 0.70), levels=1))
    for s in (1.0, -1.0):
        add(vp.rbox(n + "_rind", (0.045, 0.06, 0.034), 0.012, M["amber"], loc=(s * 0.135, 0.885, 0.672), levels=1))
    # grab rail + rack + top case (lid and base)
    rail = [(-0.125, 0.60, 0.80), (-0.15, 0.80, 0.845), (-0.10, 0.955, 0.855), (0.10, 0.955, 0.855), (0.15, 0.80, 0.845),
            (0.125, 0.60, 0.80)]
    add(vp.tube(n + "_rail", rail, 0.011, 8, M["steel"]))
    add(geo.box(n + "_rack", (0.22, 0.27, 0.012), (0, 0.80, 0.866), M["steel"], bevel=0.003, seg=1))
    cbase = vp.rbox(n + "_cbase", (0.37, 0.36, 0.165), 0.06, M["case"], loc=(0, 0.79, 0.955), levels=1, top_r=0.03)
    clid = vp.rbox(n + "_clid", (0.375, 0.365, 0.12), 0.07, M["case"], loc=(0, 0.79, 1.10), levels=2, top_r=0.055, crown=0.01)
    add(cbase)
    add(clid)
    add(geo.box(n + "_cref", (0.17, 0.006, 0.03), (0, 0.972, 0.965), M["lens_red"], bevel=0.002, seg=1))
    add(geo.box(n + "_clatch", (0.04, 0.012, 0.05), (0, 0.606, 1.03), M["chrome"], bevel=0.003, seg=1))
    # ---- handlebar cowl, instruments, headlamp pod
    cowl = vp.rbox(n + "_cowl", (0.30, 0.19, 0.125), 0.05, M["paint"], loc=(0, -0.30, 1.035), levels=2, top_r=0.05, crown=0.01)
    add(cowl)
    add(vp.rbox(n + "_pod", (0.125, 0.125, 0.03), 0.03, M["plastic"], loc=(0, -0.255, 1.097), levels=1))
    dial = geo.plane(n + "_dial", 0.096, 0.096, (0, -0.255, 1.1135), M["gauges"], plane="XY")
    if dial.data.polygons[0].normal.z < 0:
        dial.data.flip_normals()
    add(dial)
    yb = -0.395
    bez = vp.lathe_x(n + "_bezel", [(0.0, 0.088), (0.034, 0.086), (0.052, 0.080), (0.058, 0.072), (0.054, 0.067)], 28, M["chrome"],
                     smooth=50)
    bez.data.transform(Matrix.Translation((0, yb, 1.035)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"))
    add(bez)
    for p in vp.reflector(n + "_hl", M, 0.067, 0.046, "clear"):
        p.data.transform(Matrix.Translation((0, yb - 0.052, 1.035)))
        add(p)
    lens = vp.lathe_x(n + "_hlens", [(0.012, 0.0), (0.0105, 0.026), (0.006, 0.05), (0.0, 0.069)], 28, M["lens_clear"], smooth=60)
    lens.data.transform(Matrix.Translation((0, yb - 0.054, 1.035)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"))
    add(lens)
    # ---- handlebar: bar, grips, levers, switch blocks, mirrors
    add(vp.tube(n + "_bar", [(-0.32, -0.236, 1.05), (-0.16, -0.27, 1.06), (0.16, -0.27, 1.06), (0.32, -0.236, 1.05)], 0.011, 8, M["steel"]))
    for s in (1.0, -1.0):
        add(vp.tube(n + "_grip", [(s * 0.215, -0.259, 1.056), (s * 0.328, -0.234, 1.05)], 0.017, 10, M["rubber"]))
        add(vp.tube(n + "_lever", [(s * 0.185, -0.30, 1.062), (s * 0.26, -0.305, 1.056), (s * 0.335, -0.285, 1.046)], 0.005, 6, M["alloy"]))
        add(vp.rbox(n + "_switch", (0.05, 0.045, 0.042), 0.014, M["plastic"], loc=(s * 0.185, -0.268, 1.058), levels=0))
        add(vp.tube(n + "_mstalk", [(s * 0.195, -0.272, 1.07), (s * 0.25, -0.29, 1.17), (s * 0.30, -0.286, 1.262)], 0.005, 6, M["chrome"]))
        add(vp.rbox(n + "_mhead", (0.125, 0.03, 0.085), 0.03, M["plastic"], loc=(s * 0.30, -0.286, 1.295), levels=1))
        g = geo.plane(n + "_mglass", 0.105, 0.066, (s * 0.30, -0.2704, 1.295), M["mirror"], plane="XZ")
        if g.data.polygons[0].normal.y < 0:
            g.data.flip_normals()
        add(g)
    # ---- front end: fork, axle, mudguard
    for s in (1.0, -1.0):
        add(vp.tube(n + "_forkl", [(s * 0.078, Y_F, R_W), (s * 0.078, -0.574, 0.402)], 0.019, 10, M["alloy"]))
        add(vp.tube(n + "_forku", [(s * 0.078, -0.574, 0.402), (s * 0.078, -0.50, 0.573)], 0.0135, 10, M["chrome"]))
    add(vp.tube(n + "_faxle", [(-0.092, Y_F, R_W), (0.092, Y_F, R_W)], 0.009, 8, M["steel"]))
    add(_mudguard(n + "_ffender", M["paint"], Y_F, R_W, R_W + 0.034, 0.078, 36, 158))
    # ---- drivetrain: CVT case + air box + kick lever (left), exhaust (right), shock, rear mudguard, plate
    add(vp.rbox(n + "_cvt", (0.085, 0.50, 0.15), 0.045, M["engine"], loc=(0.102, 0.365, 0.262), levels=1))
    add(vp.rbox(n + "_airbox", (0.07, 0.25, 0.10), 0.03, M["plastic"], loc=(0.118, 0.43, 0.392), levels=1))
    add(vp.tube(n + "_kick", [(0.15, 0.30, 0.262), (0.168, 0.21, 0.30), (0.172, 0.12, 0.335)], 0.008, 6, M["steel"]))
    add(vp.tube(n + "_raxle", [(-0.085, Y_R, R_W), (0.15, Y_R, R_W)], 0.011, 8, M["steel"]))
    add(vp.tube(n + "_header", [(-0.05, 0.16, 0.215), (-0.12, 0.25, 0.20), (-0.15, 0.33, 0.235)], 0.014, 8, M["exhaust"]))
    add(vp.tube(n + "_muffler", [(-0.152, 0.33, 0.24), (-0.156, 0.37, 0.247), (-0.166, 0.76, 0.305), (-0.168, 0.80, 0.311)], 0.052, 14,
                M["exhaust"], radii=[0.026, 0.052, 0.052, 0.03]))
    add(vp.rbox(n + "_shield", (0.012, 0.24, 0.075), 0.005, M["chrome"], loc=(-0.218, 0.56, 0.285), levels=0))
    add(vp.tube(n + "_shock", [(0.142, 0.60, 0.30), (0.152, 0.50, 0.62)], 0.011, 8, M["chrome"]))
    add(vp.tube(n + "_spring", [(0.144, 0.58, 0.365), (0.151, 0.51, 0.59)], 0.024, 10, M["spring"], caps=False))
    add(_mudguard(n + "_rfender", M["plastic"], Y_R, R_W, R_W + 0.036, 0.068, -22, 78))
    pz = sp.plate_z
    plate = geo.box(n + "_plate", (0.17, 0.004, 0.132), (0, 0, 0), M["plate"], bevel=0.0012, seg=1)
    plate.data.transform(Matrix.Translation((0, 0.905, pz)))
    add(plate)
    add(geo.box(n + "_plateback", (0.185, 0.012, 0.148), (0, 0.896, pz), M["plastic"], bevel=0.004, seg=1))
    # ---- centre stand
    for s in (1.0, -1.0):
        add(vp.tube(n + "_stand", [(s * 0.085, 0.235, 0.20), (s * 0.15, 0.30, 0.02), (s * 0.17, 0.31, 0.012)], 0.011, 8, M["steel"]))
    add(vp.tube(n + "_standx", [(-0.115, 0.268, 0.11), (0.115, 0.268, 0.11)], 0.010, 8, M["steel"]))
    hull = [apron, floor, belly, body, seat, cbase, clid, cowl]
    return P, hull


def _wheel_positions():
    return [(0.0, Y_F, R_W, 23.0, 0.0), (0.0, Y_R, R_W, 141.0, 0.0)]


@_vpipe.cpu_gfx()
def _collect(sp):
    sp.plate_z = 0.405
    M = materials(sp)
    Mw = vm.wheel_materials(sp, R_W, R_RIM, W_W)
    parts, hull = body_parts(sp, M)
    return M, Mw, parts, hull, wheel_parts(sp, Mw)


def preview():
    """Unbaked look-dev build (procedural materials straight in Cycles)."""
    sp = spec()
    M, Mw, parts, hull, wp = _collect(sp)
    one = core.join(wp, sp.name + "_wheel")
    vp.place_wheels(one, _wheel_positions(), sp.name, as_objects=True)
    core.delete(one)


def build(sp):
    name = sp.name
    M, Mw, parts, hull, wp = _collect(sp)
    hull_src = [core.duplicate(o, o.name + "_h") for o in hull]
    if True:
        wob, _, wtex, _ = _vpipe.bake_set(name + "_wheel", wp, 1024 if not sp.wheel_tex else sp.wheel_tex, ground=False,
                                          margin=0.004, ao_dist=0.10)
        wob.hide_render = True
        occ = vp.place_wheels(wob, _wheel_positions(), name + "_occ")
        for o in occ:
            o.hide_render = False
        bob, _, btex, emats = _vpipe.bake_set(name, parts, sp.body_tex or 2048,
                                              groups={"glass": {"alpha_mode": "BLEND"}},
                                              ground=True, occluders=occ, alpha=True, emission=True, margin=0.003, ao_dist=0.25,
                                              ao_in_base=0.25)
        core.delete(occ)
    if "paint" in emats:
        p = emats["paint"].node_tree.nodes.get("Principled BSDF")
        if p is not None:
            p.inputs["Coat Weight"].default_value = 1.0
            p.inputs["Coat Roughness"].default_value = 0.08
    wheels0 = vp.place_wheels(wob, _wheel_positions(), name)
    # tyres + panels for the collision hull (no mirrors, bars or stand)
    tyres = [geo.cylinder(name + "_ht", R_W, W_W, 12, (0, 0, 0), None) for _ in range(2)]
    for t, (x, y, z, _, _) in zip(tyres, _wheel_positions()):
        t.data.transform(Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    col = export.col_hull(hull_src + tyres, max_faces=64)
    core.delete(hull_src + tyres)
    col.hide_render = True
    # LOD1: collapse-decimated body and wheels
    b1 = _vpipe.decimated(bob, name + "_b1", tris=sp.lod1_body or 4200)
    w1 = _vpipe.decimated(wob, name + "_w1", tris=420)
    wheels1 = vp.place_wheels(w1, _wheel_positions(), name + "_l1")
    core.delete([w1, wob])
    lod1 = core.join([b1] + wheels1, name + "_LOD1tmp")
    for lay in list(lod1.data.uv_layers):
        if lay.name != "UVMap":
            lod1.data.uv_layers.remove(lay)
    extras = {"texture_size": sp.body_tex or 2048, "lod_dist": sp.lod_dist or 10.0}
    root, lod0, lod1, col = export.assemble(name, [bob] + wheels0, "metal", "vehicle", col, None, "bottom", extras, lod1=lod1)
    for o in (lod0, lod1):
        _vpipe.clean_attributes(o)
        if o.data.validate(clean_customdata=False):
            o.data.update()
    print("VEHICLE", name, "tris LOD0", core.tri_count(lod0), "LOD1", core.tri_count(lod1))
    return root


SPECS = {"scooter_01": spec}
BUILD = build


@kit.prop("scooter_01", surface="metal", category="vehicle", render=RENDER)
def scooter_01():
    sp = spec()
    return {"root": build(sp), "collider": "mesh", "quality": 84,
            "tint": {"default": list(sp.tint), "suggested": TINTS},
            "notes": "50 cc city scooter on its centre stand with a top case, ~1.9 x 1.3 x 0.73 m, front toward +Z. Panels = material "
                     "'scooter_01_paint' (baked neutral: instance `color` = scooter colour, off-white without it; "
                     "KHR_materials_clearcoat), headlamp lens = 'scooter_01_glass' (alpha blend), both wheels share "
                     "'scooter_01_wheel'. Invented badge TERRAL 50 and invented plate."}
