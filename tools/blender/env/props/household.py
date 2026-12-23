"""Household / building dressing: wall clothes line with laundry, rooftop solar water heater, downpipe,
abandoned sofa."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils import noise as mnoise

from lib import core, export, geo, kit, mats, text2d
from props.dressing import galv_mat

INK = (0.06, 0.06, 0.07)


def _cloth(name, outline, seed, res=0.045, sag=0.0, wave=0.015, fold=0.02, thick=0.004):
    """Hanging garment from a 2-D outline in the XZ plane (z up, top edge at z=0). Returns a thin closed mesh."""
    bm = bmesh.new()
    # resample outline
    pts = []
    n = len(outline)
    for i in range(n):
        a, b = Vector(outline[i]), Vector(outline[(i + 1) % n])
        k = max(1, int((b - a).length / res))
        for j in range(k):
            pts.append(a.lerp(b, j / k))
    vs = [bm.verts.new((p.x, 0.0, p.y)) for p in pts]
    edges = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    # interior grid points
    xs = [p.x for p in pts]
    zs = [p.y for p in pts]
    inside = []
    x = min(xs) + res
    while x < max(xs) - res * 0.5:
        z = min(zs) + res
        while z < max(zs) - res * 0.5:
            # point-in-polygon
            c = False
            for i in range(len(pts)):
                p1, p2 = pts[i], pts[(i + 1) % len(pts)]
                if (p1.y > z) != (p2.y > z) and x < (p2.x - p1.x) * (z - p1.y) / (p2.y - p1.y + 1e-12) + p1.x:
                    c = not c
            if c:
                d = min((Vector((x, z)) - p).length for p in pts)
                if d > res * 0.55:
                    inside.append(bm.verts.new((x, 0.0, z)))
            z += res
        x += res
    # triangulate (constrained delaunay in the XZ plane)
    import mathutils.geometry as mg
    co2 = [(v.co.x, v.co.z) for v in bm.verts]
    cons = [(i, (i + 1) % len(pts)) for i in range(len(pts))]
    out = mg.delaunay_2d_cdt([Vector(c) for c in co2], cons, [list(range(len(pts)))], 1, 1e-6)
    verts_out, _, faces_out = out[0], out[1], out[2]
    bm.free()
    bm = bmesh.new()
    vv = [bm.verts.new((p[0], 0.0, p[1])) for p in verts_out]
    for f in faces_out:
        try:
            bm.faces.new([vv[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = core.obj_from_bmesh(name, bm)
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.7))
    zmin = min(zs)
    for v in ob.data.vertices:
        t = (0.0 - v.co.z) / max(1e-3, -zmin)          # 0 at the line, 1 at the bottom
        v.co.y += wave * math.sin(v.co.x * 9.0 + seed) * min(1.0, t * 2) + fold * mnoise.noise(v.co * 6.0 + off) * t
        v.co.y += sag * t * t
        v.co.x += 0.01 * mnoise.noise(v.co * 4.0 + off) * t
    core.solidify(ob, thick, offset=0)
    return ob


def _over_line(name, w, h_front, h_back, seed, res=0.05):
    """Towel / sheet folded over a line along X at (y=0, z=0)."""
    bm = bmesh.new()
    nx = max(2, int(w / res))
    prof = []
    nfz = max(2, int(h_front / res))
    for j in range(nfz, -1, -1):
        prof.append((-0.012, -h_front * j / nfz))
    for a in (0.6, 1.2, 1.9, 2.5):
        prof.append((-0.012 * math.cos(a), 0.012 * math.sin(a)))
    nbz = max(2, int(h_back / res))
    for j in range(0, nbz + 1):
        prof.append((0.012, -h_back * j / nbz))
    grid = []
    for i in range(nx + 1):
        x = -w / 2 + w * i / nx
        grid.append([bm.verts.new((x, y, z)) for (y, z) in prof])
    for i in range(nx):
        for j in range(len(prof) - 1):
            bm.faces.new([grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]])
    ob = core.obj_from_bmesh(name, bm)
    off = Vector((seed * 2.3, seed, 0))
    for v in ob.data.vertices:
        t = max(0.0, -v.co.z) / max(h_front, h_back)
        v.co.y += math.copysign(1, v.co.y) * 0.03 * t * (0.5 + 0.5 * mnoise.noise(v.co * 3.0 + off))
        v.co.y += 0.012 * math.sin(v.co.x * 14.0 + seed) * t
    core.solidify(ob, 0.004, offset=0)
    return ob


def fabric(name, color, tex, scale=2.0, rough=0.9, layers=()):
    return mats.smart(name, color, rough, 0.0, tex=tex, tex_mode="tint", tex_scale=scale, bump_tex=0.5, var=0.08,
                      var_scale=3.0, bevel=0.0, layers=list(layers) + [
                          mats.fade(amount=0.35, lighten=0.15, desat=0.3, z0=-1.0, z1=0.2),
                          mats.dirt(amount=0.25, dist=0.03)])


@kit.prop("laundry_line_01", surface="fabric", category="building",
          render=dict(floor="cobble", kind="wall", lift=1.6, views=[dict(az=235, elev=8, margin=1.12)]))
def laundry_line_01():
    name = "laundry_line_01"
    rng = random.Random(21)
    m_frame = galv_mat(name + "_frame", rust=0.55)
    m_line = mats.smart(name + "_cord", (0.85, 0.85, 0.82), 0.6, 0.0, layers=[mats.dirt(amount=0.5)])
    parts = []
    X = 0.82
    ys = [-0.12, -0.23, -0.34, -0.45, -0.56]
    for s in (-1, 1):
        x = s * X
        parts.append(geo.tube("arm", [(x, 0.0, 0.0), (x, -0.60, 0.0)], 0.011, 6, mat=m_frame))
        parts.append(geo.tube("brace", [(x, 0.0, -0.32), (x, -0.42, -0.01)], 0.009, 6, mat=m_frame))
        parts.append(geo.box("plate", (0.06, 0.008, 0.42), (x, -0.004, -0.16), m_frame, bevel=0.002, seg=1))
        for y in ys:
            parts.append(geo.box("eye", (0.016, 0.016, 0.016), (x, y, 0.012), m_frame))
    sag = {}
    for k, y in enumerate(ys):
        pts = [(-X + 2 * X * i / 16, y, 0.012 - 0.03 * (1 - ((-X + 2 * X * i / 16) / X) ** 2)) for i in range(17)]
        sag[y] = lambda x, y=y: 0.012 - 0.03 * (1 - (x / X) ** 2)
        parts.append(geo.tube("cord", pts, 0.0025, 4, mat=m_line))
    # garments
    m_tee = fabric(name + "_tee", (0.86, 0.62, 0.10), "cotton_jersey", 3.0)
    m_tee2 = fabric(name + "_tee2", (0.85, 0.85, 0.83), "cotton_jersey", 3.0)
    m_towel = fabric(name + "_towel", (0.16, 0.36, 0.62), "terry_cloth", 2.0)
    m_towel2 = fabric(name + "_towel2", (0.80, 0.35, 0.45), "terry_cloth", 2.0)
    m_jeans = fabric(name + "_jeans", (0.55, 0.62, 0.75), "denim_fabric", 2.0, rough=0.85)
    m_sheet = fabric(name + "_sheet", (0.92, 0.92, 0.9), "gingham_check", 1.0)
    m_peg = mats.smart(name + "_pegs", (0.2, 0.55, 0.25), 0.5, 0.0, var=0.4, var_scale=40.0, bevel=0.0)
    clothes = []

    def hang(ob, x, y, rot=0.0):
        z0 = sag[y](x)
        ob.data.transform(Matrix.Translation((x, y, z0 - 0.004)) @ Matrix.Rotation(rot, 4, "Z"))
        return ob

    tee = [(-0.24, 0.0), (0.24, 0.0), (0.36, -0.06), (0.30, -0.20), (0.22, -0.16), (0.22, -0.62), (-0.22, -0.62),
           (-0.22, -0.16), (-0.30, -0.20), (-0.36, -0.06)]
    jeans = [(-0.21, 0.0), (0.21, 0.0), (0.22, -0.92), (0.04, -0.92), (0.0, -0.30), (-0.04, -0.92), (-0.22, -0.92)]
    sock = [(-0.045, 0.0), (0.045, 0.0), (0.045, -0.24), (0.10, -0.30), (0.10, -0.34), (-0.02, -0.34),
            (-0.045, -0.29)]
    clothes.append((hang(_cloth("tee", tee, 1, fold=0.035, wave=0.02), -0.42, ys[4]), m_tee))
    clothes.append((hang(_cloth("tee", [(x * 0.9, z * 0.95) for (x, z) in tee], 2, fold=0.035, wave=0.02), 0.30,
                         ys[4]), m_tee2))
    clothes.append((hang(_cloth("jeans", jeans, 3, res=0.05, fold=0.03, wave=0.02), 0.12, ys[2]), m_jeans))
    clothes.append((hang(_over_line("towel", 0.48, 0.42, 0.38, 4), -0.45, ys[2]), m_towel))
    clothes.append((hang(_over_line("towel", 0.40, 0.36, 0.30, 5), 0.58, ys[2]), m_towel2))
    clothes.append((hang(_over_line("sheet", 0.95, 0.58, 0.50, 6, res=0.06), -0.10, ys[0]), m_sheet))
    for k, x in enumerate((0.52, 0.64)):
        clothes.append((hang(_cloth("sock", sock if k == 0 else [(-a, b) for (a, b) in sock], 7 + k, res=0.03,
                                    fold=0.01, wave=0.005), x, ys[3]), m_tee2 if k else m_towel))
    pegs = []
    peg_spots = [(-0.64, ys[4]), (-0.20, ys[4]), (0.10, ys[4]), (0.50, ys[4]), (-0.06, ys[2]), (0.30, ys[2]),
                 (-0.65, ys[2]), (-0.25, ys[2]), (0.42, ys[2]), (0.74, ys[2]), (-0.55, ys[0]), (-0.1, ys[0]),
                 (0.35, ys[0]), (0.52, ys[3]), (0.64, ys[3])]
    for (x, y) in peg_spots:
        p = geo.box("peg", (0.012, 0.016, 0.07), (x, y, sag[y](x) - 0.02), m_peg, bevel=0.003, seg=1)
        p["uv_share"] = "peg"
        pegs.append(p)
    for ob, m in clothes:
        core.set_material(ob, m)
        ob["texel_weight"] = 1.0
    allp = parts + [o for o, _ in clothes] + pegs
    root = kit.standard(name, allp, 1024, "fabric", "building", col=None, lod1_ratio=0.4, pivot="wall",
                        bake_kw=dict(ao_dist=0.12, ground=False))
    return {"root": root, "collider": None,
            "notes": "Wall-mounted clothes line (5 cords, 1.64 m wide, 0.6 m deep) with laundry: T-shirts, jeans, "
                     "towels, a gingham sheet, socks, pegs. Pivot 'wall': back at z=0; the cords are at y=0 "
                     "(clothes hang ~0.95 m below). Mount under a window/balcony. No collider."}


# =========================================================================== solar water heater (thermosiphon)
@kit.prop("solar_heater_01", surface="metal", category="building",
          render=dict(floor="concrete", views=[dict(az=215, elev=18, margin=1.1)]))
def solar_heater_01():
    name = "solar_heater_01"
    tilt = math.radians(38)
    W, Lp = 1.04, 2.0
    # collector panel: box rotated about X, lower edge at the front (-Y)
    y0, z0 = -0.85, 0.30
    dirv = Vector((0, math.cos(tilt), math.sin(tilt)))
    nrm = Vector((0, -math.sin(tilt), math.cos(tilt)))
    centre = Vector((0, y0, z0)) + dirv * (Lp / 2) + nrm * 0.04
    M = Matrix.Translation(centre) @ Matrix.Rotation(tilt, 4, "X")
    frame = geo.box("panelframe", (W, Lp, 0.08), (0, 0, 0), None, bevel=0.008, seg=1)
    glass = geo.box("panelglass", (W - 0.05, Lp - 0.05, 0.006), (0, 0, 0.038), None)
    for o in (frame, glass):
        o.data.transform(M)
    top = Vector((0, y0, z0)) + dirv * Lp
    # tank behind the top edge
    tank_c = top + Vector((0, 0.32, 0.12))
    tank = geo.lathe("tank", [(0.0, -0.62), (0.20, -0.62), (0.24, -0.60), (0.25, -0.57), (0.25, 0.57), (0.24, 0.60),
                              (0.20, 0.62), (0.0, 0.62)], segs=28, smooth_angle=40)
    tank.data.transform(Matrix.Translation(tank_c) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    bands = []
    for x in (-0.42, 0.42):
        b = geo.tube("band", [(x, tank_c.y + 0.258 * math.cos(a), tank_c.z + 0.258 * math.sin(a))
                              for a in [i * math.tau / 24 for i in range(24)]], 0.008, 4, closed=True)
        bands.append(b)
    # support frame (aluminium angles)
    legs = []
    for x in (-W / 2 + 0.03, W / 2 - 0.03):
        legs.append(geo.tube("rail", [(x, y0, 0.0), (x, y0, z0), (x, top.y, top.z)], 0.018, 4))
        legs.append(geo.tube("rear", [(x, top.y + 0.05, 0.0), (x, top.y + 0.05, top.z - 0.02)], 0.018, 4))
        legs.append(geo.tube("diag", [(x, y0, 0.02), (x, top.y + 0.05, top.z * 0.55)], 0.014, 4))
        legs.append(geo.tube("tankleg", [(x * 0.8, top.y + 0.05, top.z - 0.02), (x * 0.8, tank_c.y, tank_c.z - 0.25),
                                         (x * 0.8, tank_c.y + 0.32, 0.0)], 0.016, 4))
        legs.append(geo.tube("base", [(x, y0 - 0.05, 0.015), (x, tank_c.y + 0.36, 0.015)], 0.02, 4))
    legs.append(geo.tube("cross", [(-W / 2, top.y + 0.05, 0.3), (W / 2, top.y + 0.05, 0.3)], 0.014, 4))
    blocks = [geo.box("block", (0.22, 0.22, 0.10), (x, y, 0.0), None, bevel=0.01, seg=1, origin="bottom")
              for x in (-W / 2 + 0.03, W / 2 - 0.03) for y in (y0, tank_c.y + 0.3)]
    pipes = [geo.tube("pipe", [(W / 2 - 0.02, top.y - 0.05, top.z - 0.05), (W / 2 + 0.06, top.y, top.z),
                               (W / 2 + 0.06, tank_c.y, tank_c.z - 0.12), (0.62, tank_c.y, tank_c.z - 0.1)], 0.014, 8),
             geo.tube("pipe", [(-W / 2 + 0.02, y0 + 0.1, z0 + 0.1), (-W / 2 - 0.06, y0 + 0.1, z0 + 0.1),
                               (-W / 2 - 0.06, tank_c.y, tank_c.z - 0.15), (-0.62, tank_c.y, tank_c.z - 0.15)], 0.014, 8),
             geo.tube("pipe", [(0.3, tank_c.y + 0.2, tank_c.z - 0.1), (0.3, tank_c.y + 0.3, tank_c.z - 0.3),
                               (0.3, tank_c.y + 0.3, 0.03), (0.3, tank_c.y + 0.45, 0.03)], 0.012, 8)]
    label = text2d.graphic(name + "_label", 512, 128, [
        {"rect": (0, 0, 512, 128), "color": (0.85, 0.85, 0.83)},
        {"text": "HELIOSUR  200 L", "font": "dejavu_cond_bold", "size": 64, "x": 256, "y": 34, "color": (0.8, 0.35, 0.05)}])

    def absorber(nb, st):
        # glass over dark-blue absorber with vertical riser tubes
        x, y, z = nb.sep(nb.P())
        g = nb.mr(nb.math("ABSOLUTE", nb.math("SINE", nb.mul(x, 32.0))), 0.15, 0.05)
        mats._apply(nb, st, 1.0, (0.02, 0.035, 0.06), 0.12, 0.3)
        mats._apply(nb, st, g, (0.12, 0.13, 0.14), 0.3, 0.9, -0.3)
    m_glass = mats.smart(name + "_collector", (0.02, 0.035, 0.06), 0.1, 0.0, bevel=0.0, layers=[
        mats.custom(absorber), mats.dust(amount=0.35, color=(0.5, 0.47, 0.42), lo=0.3, scale=25.0),
        mats.streaks(color=(0.35, 0.33, 0.3), amount=0.3)])
    m_alu = mats.smart(name + "_alu", (0.70, 0.71, 0.72), 0.4, 1.0, var=0.08, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=8.0, detail=6)[0], 0.5, 0.65), (0.55, 0.56, 0.55), 0.7, 0.9),
        mats.dirt(amount=0.6, dist=0.05), mats.grime(height=0.3, amount=0.7), mats.dust(amount=0.5)])
    m_tank = mats.smart(name + "_tank", (0.80, 0.80, 0.78), 0.45, 0.0, var=0.05, layers=[
        mats.decal(label, mats.vec_plane("X", "Z", -0.22, 0.22, tank_c.z + 0.02, tank_c.z + 0.13), opacity=0.92,
                   wear=0.3, wear_scale=30, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], tank_c.y - 0.1, tank_c.y - 0.2)),
        mats.rust(amount=0.3, scale=5, tex="rust_coarse_01", tex_scale=0.5, edge_boost=0.3, tint=(0.8, 0.62, 0.5)),
        mats.streaks(color=(0.38, 0.22, 0.12), amount=0.7),
        mats.dirt(amount=0.6, dist=0.05), mats.dust(amount=0.5)])
    m_pipe = mats.smart(name + "_pipes", (0.02, 0.02, 0.02), 0.75, 0.0, layers=[mats.dust(amount=0.6)])
    m_block = mats.smart(name + "_block", (0.5, 0.48, 0.45), 0.92, 0.0, tex="rough_concrete", tex_mode="color",
                         bump_tex=0.5, layers=[mats.dirt(amount=0.7)])
    core.set_material(frame, m_alu)
    core.set_material(glass, m_glass)
    core.set_material(tank, m_tank)
    for o in bands + legs:
        core.set_material(o, m_alu)
    for o in pipes:
        core.set_material(o, m_pipe)
    for o in blocks:
        core.set_material(o, m_block)
    glass["texel_weight"] = 1.5
    tank["texel_weight"] = 1.2
    allp = [frame, glass, tank] + bands + legs + pipes + blocks
    col = export.col_hull([frame, tank] + blocks, max_faces=40)
    root = kit.standard(name, allp, 1024, "metal", "building", col=col, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "mesh",
            "notes": "Rooftop thermosiphon solar water heater: 1.0 x 2.0 m collector tilted 38 deg toward +Z (south), "
                     "200 l tank behind, aluminium frame on concrete blocks. Fictional brand HELIOSUR."}


# =========================================================================== downpipe (wall)
@kit.prop("downpipe_01", surface="metal", category="building",
          render=dict(floor="cobble", kind="wall", views=[dict(az=235, elev=8, margin=1.05)]))
def downpipe_01():
    name = "downpipe_01"
    yc, r = -0.075, 0.05
    pipe = geo.tube("pipe", [(0.0, yc, 0.20), (0.0, yc, 2.80)], r, 16, caps=False)
    shoe = geo.tube("shoe", [(0.0, yc, 0.24), (0.0, yc, 0.10), (0.0, yc - 0.03, 0.06), (0.0, yc - 0.12, 0.03)], r, 16)
    neck = geo.tube("neck", [(0.0, yc, 2.78), (0.0, yc, 2.86), (0.0, yc - 0.06, 2.95), (0.0, yc - 0.14, 3.02),
                             (0.0, yc - 0.14, 3.10)], r * 0.92, 16)
    hopper = geo.lathe("hopper", [(0.045, 3.08), (0.06, 3.10), (0.14, 3.24), (0.15, 3.30), (0.14, 3.30), (0.13, 3.27),
                                  (0.05, 3.14)], segs=4, start=math.pi / 4, smooth_angle=20)
    hopper.data.transform(Matrix.Translation((0, yc - 0.14, 0)))
    clamps = []
    for z in (0.55, 1.55, 2.55):
        clamps.append(geo.tube("clamp", [(r * 1.08 * math.cos(a), yc + r * 1.08 * math.sin(a), z)
                                         for a in [i * math.tau / 16 for i in range(16)]], 0.007, 4, closed=True))
        clamps.append(geo.box("clampbar", (0.03, 0.03, 0.025), (0, -0.012, z), None, bevel=0.003, seg=1))
    joints = [geo.cylinder("socket", r * 1.07, 0.07, 16, loc=(0, yc, z)) for z in (1.0, 2.0)]
    m = mats.painted_metal(name + "_paint", (0.30, 0.31, 0.32), rough=0.5, wear=0.4, rust_amt=0.45, streak_amt=0.6,
                           grime_h=0.8, tex=None)
    for o in [pipe, shoe, neck, hopper] + clamps + joints:
        core.set_material(o, m)
    pipe["texel_weight"] = 1.0
    col = export.col_boxes([((0, yc, 1.6), (0.11, 0.11, 3.2))])
    root = kit.standard(name, [pipe, shoe, neck, hopper] + clamps + joints, 512, "metal", "building", col=col,
                        lod1_ratio=0.4, pivot="wall", bake_kw=dict(ao_dist=0.1, ground=False))
    return {"root": root, "collider": "box",
            "notes": "Painted zinc downpipe with hopper head, swan neck, sockets, wall clamps and a shoe; 3.3 m tall "
                     "(one storey + eaves). Pivot 'wall' (back at z=0, base at y=0)."}


# =========================================================================== abandoned sofa (broken furniture)
@kit.prop("sofa_old_01", surface="fabric", category="combat",
          render=dict(floor="asphalt", views=[dict(az=215, elev=16, margin=1.12)]))
def sofa_old_01():
    name = "sofa_old_01"
    rng = random.Random(14)
    W, D = 1.90, 0.86

    def cushion(nm, size, loc, seed, sag=0.03, rot=(0, 0, 0)):
        c = geo.box(nm, size, (0, 0, 0), None, bevel=min(size) * 0.3, seg=3)
        bm = bmesh.new()
        bm.from_mesh(c.data)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.12], cuts=2,
                                  use_grid_fill=True)
        bm.to_mesh(c.data)
        bm.free()
        off = Vector((seed * 2.7, seed * 1.3, 0))
        sx, sy, sz = size
        for v in c.data.vertices:
            fx = max(0.0, 1 - (2 * v.co.x / sx) ** 2)
            fy = max(0.0, 1 - (2 * v.co.y / sy) ** 2)
            if v.co.z > 0:
                v.co.z -= sag * fx * fy
            v.co += mnoise.noise_vector(v.co * 5.0 + off) * 0.012
        c.data.transform(Matrix.Translation(loc) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y")
                         @ Matrix.Rotation(rot[0], 4, "X"))
        return c

    base = cushion("base", (W, D, 0.26), (0, 0, 0.27), 1, sag=0.0)
    back = cushion("back", (W, 0.20, 0.50), (0, D / 2 - 0.10, 0.62), 2, sag=0.0, rot=(-0.12, 0, 0))
    arms = [cushion("arm", (0.20, D, 0.30), (s * (W / 2 - 0.10), 0.0, 0.55), 3 + k, sag=0.0)
            for k, s in enumerate((-1, 1))]
    seats = [cushion("seat", (0.50, 0.62, 0.16), (-0.50, -0.07, 0.48), 5, sag=0.05),
             cushion("seat", (0.50, 0.62, 0.16), (0.02, -0.07, 0.47), 6, sag=0.07, rot=(0.0, 0.08, 0.05))]
    fallen = cushion("seat", (0.50, 0.62, 0.16), (0.45, -0.62, 0.33), 7, sag=0.02, rot=(1.2, 0.0, 0.15))
    backs = [cushion("bcush", (0.52, 0.16, 0.40), (x, D / 2 - 0.22, 0.75), 8 + k, sag=0.0, rot=(-0.25, 0, rng.uniform(-0.05, 0.05)))
             for k, x in enumerate((-0.55, 0.0, 0.55))]
    hole = geo.sphere("stuffing", 0.12, 10, 7, squash=0.45)
    geo.displace_noise(hole, 0.03, 12.0, seed=3)
    hole.location = (0.52, -0.05, 0.42)
    legs = [geo.lathe("leg", [(0.0, 0.0), (0.025, 0.0), (0.035, 0.08), (0.03, 0.14), (0.0, 0.14)], segs=10,
                      loc=(x, y, 0.0)) for x in (-W / 2 + 0.08, W / 2 - 0.08) for y in (-D / 2 + 0.08, D / 2 - 0.08)]
    # the right front leg is broken: sofa sits lower on that corner
    legs[2].data.transform(Matrix.Scale(0.55, 4, (0, 0, 1)))
    tilt = Matrix.Translation((W / 2, -D / 2, 0.08)) @ Matrix.Rotation(0.035, 4, "Y") @ \
        Matrix.Rotation(0.02, 4, "X") @ Matrix.Translation((-W / 2, D / 2, -0.14))
    body = [base, back] + arms + seats + backs + [hole]
    for o in body:
        o.data.transform(tilt)

    def tears(nb, st):
        n, _ = nb.noise(scale=3.0, detail=6, rough=0.6)
        v, _, _ = nb.voronoi(scale=6.0)
        m = nb.mul(nb.mr(n, 0.58, 0.61), nb.mr(v, 0.32, 0.16))
        mats._apply(nb, st, m, (0.80, 0.70, 0.42), 0.95, 0.0, 0.3)         # exposed foam
    m_fab = mats.smart(name + "_fabric", (0.30, 0.25, 0.14), 0.92, 0.0, tex="rough_linen", tex_mode="tint",
                       tex_scale=3.0, bump_tex=0.6, var=0.15, var_scale=2.0, bevel=0.0, layers=[
                           mats.custom(tears),
                           mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=2.5, detail=8)[0], 0.54, 0.6),
                                           (0.12, 0.10, 0.07), 0.95, 0.0),                  # stains
                           mats.mask_layer(lambda nb, st: nb.mul(nb.up(0.5, 0.9),
                                                                 nb.mr(nb.noise(scale=6.0, detail=6)[0], 0.55, 0.62)),
                                           (0.20, 0.22, 0.12), 0.95, 0.0),                  # mould on top faces
                           mats.fade(amount=0.4, lighten=0.12, desat=0.4, z0=0.2, z1=1.0),
                           mats.dirt(amount=0.8, dist=0.08), mats.grime(height=0.35, amount=0.8),
                           mats.dust(amount=0.5)])
    m_foam = mats.smart(name + "_foam", (0.82, 0.72, 0.42), 0.95, 0.0, var=0.2, var_scale=15.0, bevel=0.0,
                        layers=[mats.dirt(amount=0.6, dist=0.05)])
    m_wood = mats.smart(name + "_legs", (0.25, 0.15, 0.08), 0.6, 0.0, layers=[mats.edge_wear(color=(0.45, 0.33, 0.2),
                                                                                             rough=0.8, metal=0.0),
                                                                              mats.dirt(amount=0.7)])
    for o in body + [fallen]:
        core.set_material(o, m_fab)
        o["texel_weight"] = 1.0
    core.set_material(hole, m_foam)
    for o in legs:
        core.set_material(o, m_wood)
    col = export.col_boxes([((0, 0, 0.33), (W, D, 0.66)), ((0, D / 2 - 0.12, 0.75), (W, 0.24, 0.30))])
    root = kit.standard(name, body + [fallen] + legs, 1024, "fabric", "combat", col=col, lod1_ratio=0.35,
                        bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Abandoned, torn 3-seat sofa (1.9 x 0.86 x 0.9 m): stained fabric, exposed foam, one seat cushion "
                     "on the ground, broken leg. Soft cover (does not stop bullets)."}
