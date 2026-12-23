"""Parametric mesh generators (bmesh based).

Conventions (Blender space): Z up, meters. Props face -Y (exports to glTF +Z).
Generators that produce clean UVs themselves tag the object with ob["uv_mode"]="own";
everything else gets Smart-UV-projected in bake.atlas().
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

from . import core

TAU = math.tau


def _uv(bm):
    return bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")


def _finish(name, bm, mat, smooth_angle, uv_own):
    ob = core.obj_from_bmesh(name, bm, mat)
    if smooth_angle is not None:
        core.smooth(ob, smooth_angle)
    ob["uv_mode"] = "own" if uv_own else "smart"
    return ob


# --------------------------------------------------------------------------- 2D helpers
def circle_pts(r, n, start=0.0, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(start + TAU * i / n), cy + r * math.sin(start + TAU * i / n)) for i in range(n)]


def rounded_rect_pts(w, h, r, seg=4, cx=0.0, cy=0.0):
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)]
    for (x, y, a0) in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + x + r * math.cos(a), cy + y + r * math.sin(a)))
    return pts


def arc_pts(cx, cy, r, a0, a1, n):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# --------------------------------------------------------------------------- primitives
def box(name, size, loc=(0, 0, 0), mat=None, bevel=0.0, seg=2, origin="center", bevel_angle=35, smooth_angle=35):
    """Axis aligned box. origin='bottom' puts loc at the bottom face center."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    off = Vector(loc) + (Vector((0, 0, sz / 2)) if origin == "bottom" else Vector())
    for v in bm.verts:
        v.co += off
    ob = _finish(name, bm, mat, None, False)
    if bevel > 0:
        core.bevel(ob, bevel, seg, angle=bevel_angle)
    if smooth_angle is not None:
        core.weighted_normals(ob, smooth_angle)
    return ob


def lathe(name, profile, segs=24, mat=None, cap_bottom=False, cap_top=False, angle=TAU, start=0.0,
          smooth_angle=40, loc=(0, 0, 0), u_scale=None, planar=0.8):
    """Revolve a (r, z) profile (bottom -> top) around Z. r == 0 makes a pole."""
    full = abs(angle - TAU) < 1e-6
    nv = segs if full else segs + 1
    bm = bmesh.new()
    uvl = _uv(bm)
    rings = []
    for (r, z) in profile:
        if r < 1e-6:
            v = bm.verts.new((loc[0], loc[1], loc[2] + z))
            rings.append([v] * nv)
        else:
            rings.append([bm.verts.new((loc[0] + r * math.cos(start + angle * i / segs),
                                        loc[1] + r * math.sin(start + angle * i / segs), loc[2] + z)) for i in range(nv)])
    vco = [0.0]
    for i in range(1, len(profile)):
        vco.append(vco[-1] + math.dist(profile[i], profile[i - 1]))
    rmax = max(p[0] for p in profile)
    circ = u_scale if u_scale else angle * rmax
    for k in range(len(rings) - 1):
        for i in range(segs):
            i2 = (i + 1) % nv if full else i + 1
            a, b, c, d = rings[k][i], rings[k][i2], rings[k + 1][i2], rings[k + 1][i]
            u0, u1 = circ * i / segs, circ * (i + 1) / segs
            uvs = {a: (u0, vco[k]), b: (u1, vco[k]), c: (u1, vco[k + 1]), d: (u0, vco[k + 1])}
            if a is b and c is d:
                continue
            if a is b:
                vs = [a, c, d]
                uvs[a] = ((u0 + u1) / 2, vco[k])
            elif c is d:
                vs = [a, b, c]
                uvs[c] = ((u0 + u1) / 2, vco[k + 1])
            else:
                vs = [a, b, c, d]
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            for lp in f.loops:
                lp[uvl].uv = uvs[lp.vert]
    for cap, ring, flip in ((cap_bottom, rings[0], True), (cap_top, rings[-1], False)):
        if cap and full and ring[0] is not ring[1]:
            f = bm.faces.new(list(reversed(ring)) if flip else ring)
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co.x - loc[0] + circ + 2 * rmax, lp.vert.co.y - loc[1] + rmax)
    bm.normal_update()
    if planar:
        # near-horizontal faces (lids, flanges) get planar UVs instead of distorted radial strips
        for f in bm.faces:
            if abs(f.normal.z) > planar:
                off = circ + 2 * rmax if f.normal.z > 0 else circ + 5 * rmax
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co.x - loc[0] + off, lp.vert.co.y - loc[1] + rmax)
    return _finish(name, bm, mat, smooth_angle, True)


def cylinder(name, r, h, segs=24, loc=(0, 0, 0), mat=None, caps=True, smooth_angle=40, bevel=0.0):
    """Z-up cylinder whose bottom center is at loc. bevel>0 rounds the cap edges."""
    if bevel > 0:
        b = min(bevel, r * 0.45, h * 0.45)
        prof = [(0, 0), (r - b, 0)] + [(r - b + b * math.sin(math.radians(a)), b - b * math.cos(math.radians(a))) for a in (30, 60, 90)]
        prof += [(r, h - b)] + [(r - b + b * math.cos(math.radians(a)), h - b + b * math.sin(math.radians(a))) for a in (30, 60, 90)]
        prof += [(0, h)]
        if not caps:
            prof = prof[1:-1]
        return lathe(name, prof, segs, mat, loc=loc, smooth_angle=smooth_angle)
    prof = [(r, 0), (r, h)]
    if caps:
        prof = [(0, 0)] + prof + [(0, h)]
    return lathe(name, prof, segs, mat, loc=loc, smooth_angle=smooth_angle)


def sphere(name, r, segs=16, rings=10, loc=(0, 0, 0), mat=None, squash=1.0):
    prof = [(r * math.sin(math.pi * i / rings), -r * squash * math.cos(math.pi * i / rings)) for i in range(rings + 1)]
    prof[0] = (0, prof[0][1])
    prof[-1] = (0, prof[-1][1])
    return lathe(name, prof, segs, mat, loc=(loc[0], loc[1], loc[2]), smooth_angle=None if False else 80)


def _frames(pts, up_hint=None):
    """Rotation-minimising frames along a polyline."""
    n = len(pts)
    T = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
        T.append(t.normalized())
    up = Vector(up_hint) if up_hint else (Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0)))
    N = [(up - T[0] * up.dot(T[0])).normalized()]
    for i in range(1, n):
        q = T[i - 1].rotation_difference(T[i])
        N.append((q @ N[-1]).normalized())
    B = [T[i].cross(N[i]) for i in range(n)]
    return T, N, B


def tube(name, pts, radius=0.02, sides=8, mat=None, caps=True, closed=False, smooth_angle=60, radii=None,
         up_hint=None, profile=None):
    """Sweep a circle (or a custom 2D `profile`) along a polyline of points."""
    pts = [Vector(p) for p in pts]
    if closed:
        pts = pts + [pts[0], pts[1]]
    T, N, B = _frames(pts, up_hint)
    if closed:
        pts, T, N, B = pts[:-1], T[:-1], N[:-1], B[:-1]
        T[0] = T[-1] = (T[0] + T[-1]).normalized()
    if profile is None:
        profile = circle_pts(1.0, sides)
    sides = len(profile)
    bm = bmesh.new()
    uvl = _uv(bm)
    rings = []
    for i, p in enumerate(pts):
        r = radii[i] if radii else radius
        # keep the section size constant at mitered joints
        ring = [bm.verts.new(p + (N[i] * x + B[i] * y) * r) for (x, y) in profile]
        rings.append(ring)
    vco = [0.0]
    for i in range(1, len(pts)):
        vco.append(vco[-1] + (pts[i] - pts[i - 1]).length)
    per = 0.0
    for i in range(sides):
        per += math.dist(profile[i], profile[(i + 1) % sides])
    rr = (radii[0] if radii else radius)
    for k in range(len(rings) - 1):
        for i in range(sides):
            i2 = (i + 1) % sides
            f = bm.faces.new([rings[k][i], rings[k][i2], rings[k + 1][i2], rings[k + 1][i]])
            u0 = per * rr * i / sides
            u1 = per * rr * (i + 1) / sides
            for lp, uv in zip(f.loops, [(u0, vco[k]), (u1, vco[k]), (u1, vco[k + 1]), (u0, vco[k + 1])]):
                lp[uvl].uv = uv
    if caps and not closed:
        ext = max(max(abs(x), abs(y)) for x, y in profile) * rr
        for ci, (ring, flip) in enumerate(((rings[0], True), (rings[-1], False))):
            f = bm.faces.new(list(reversed(ring)) if flip else ring)
            c = sum((v.co for v in ring), Vector()) / len(ring)
            nn, bb = (N[0], B[0]) if flip else (N[-1], B[-1])
            u0 = per * rr + 0.05 + ext + ci * (2 * ext + 0.05)
            for lp in f.loops:
                d = lp.vert.co - c
                lp[uvl].uv = (u0 + d.dot(nn), ext + d.dot(bb))
    if closed:
        # stitch last ring to first
        k = len(rings) - 1
        for i in range(sides):
            i2 = (i + 1) % sides
            f = bm.faces.new([rings[k][i], rings[k][i2], rings[0][i2], rings[0][i]])
            for lp in f.loops:
                lp[uvl].uv = (0, 0)
    bm.normal_update()
    ob = _finish(name, bm, mat, smooth_angle, True)
    # make sure normals point outwards
    return ob


def loft(name, rings, mat=None, closed=True, cap_start=False, cap_end=False, smooth_angle=40, flip=False):
    """Skin a list of point rings (same vertex count). closed=True wraps each ring."""
    bm = bmesh.new()
    uvl = _uv(bm)
    R = [[bm.verts.new(Vector(p)) for p in ring] for ring in rings]
    n = len(rings[0])
    # u: cumulative length along the first ring scaled per ring to its own perimeter average
    ucoords = []
    for ring in rings:
        acc = [0.0]
        for i in range(1, n + (1 if closed else 0)):
            acc.append(acc[-1] + (Vector(ring[i % n]) - Vector(ring[i - 1])).length)
        ucoords.append(acc)
    vco = [0.0]
    for k in range(1, len(rings)):
        d = sum((Vector(rings[k][i]) - Vector(rings[k - 1][i])).length for i in range(n)) / n
        vco.append(vco[-1] + d)
    m = n if closed else n - 1
    for k in range(len(R) - 1):
        for i in range(m):
            i2 = (i + 1) % n
            vs = [R[k][i], R[k][i2], R[k + 1][i2], R[k + 1][i]]
            if flip:
                vs.reverse()
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            ua = (ucoords[k][i] + ucoords[k + 1][i]) / 2
            ub = (ucoords[k][i + 1] + ucoords[k + 1][i + 1]) / 2
            uvmap = {R[k][i]: (ua, vco[k]), R[k][i2]: (ub, vco[k]), R[k + 1][i2]: (ub, vco[k + 1]), R[k + 1][i]: (ua, vco[k + 1])}
            for lp in f.loops:
                lp[uvl].uv = uvmap[lp.vert]
    umax = max(max(u) for u in ucoords)
    for ci, (cap, ring, fl) in enumerate(((cap_start, R[0], True), (cap_end, R[-1], False))):
        if cap:
            vs = list(reversed(ring)) if (fl ^ flip) else list(ring)
            f = bm.faces.new(vs)
            # planar projection on the cap's best-fit plane
            f.normal_update()
            nrm = f.normal
            ax = Vector((1, 0, 0)) if abs(nrm.x) < 0.9 else Vector((0, 1, 0))
            t1 = nrm.cross(ax).normalized()
            t2 = nrm.cross(t1)
            c = f.calc_center_median()
            for lp in f.loops:
                d = lp.vert.co - c
                lp[uvl].uv = (umax + 1.0 + ci * 10.0 + d.dot(t1), vco[-1] + 1.0 + d.dot(t2))
    bm.normal_update()
    return _finish(name, bm, mat, smooth_angle, True)


def extrude(name, poly, depth, mat=None, plane="XZ", offset=0.0, bevel=0.0, seg=2, smooth_angle=35, center_depth=False):
    """Extrude a 2D polygon. plane='XZ' -> polygon in X/Z, extruded along -Y (toward the viewer/front).
    plane='XY' -> polygon in X/Y extruded along +Z. offset shifts along the extrusion axis start."""
    bm = bmesh.new()
    if plane == "XZ":
        vs = [bm.verts.new((x, offset, y)) for (x, y) in poly]
        dvec = Vector((0, -depth, 0))
    elif plane == "YZ":
        vs = [bm.verts.new((offset, x, y)) for (x, y) in poly]
        dvec = Vector((depth, 0, 0))
    else:
        vs = [bm.verts.new((x, y, offset)) for (x, y) in poly]
        dvec = Vector((0, 0, depth))
    f = bm.faces.new(vs)
    bm.normal_update()
    # make the base face point against the extrusion
    if f.normal.dot(dvec) > 0:
        f.normal_flip()
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=nv, vec=dvec)
    if center_depth:
        bmesh.ops.translate(bm, verts=bm.verts, vec=-dvec / 2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _finish(name, bm, mat, None, False)
    if bevel > 0:
        core.bevel(ob, bevel, seg)
    if smooth_angle is not None:
        core.weighted_normals(ob, smooth_angle)
    return ob


def plane(name, w, h, loc=(0, 0, 0), mat=None, plane="XY", nx=1, ny=1):
    bm = bmesh.new()
    uvl = _uv(bm)
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            a = -w / 2 + w * i / nx
            b = -h / 2 + h * j / ny
            if plane == "XY":
                co = (a, b, 0)
            elif plane == "XZ":
                co = (a, 0, b)
            else:
                co = (0, a, b)
            row.append(bm.verts.new(Vector(co) + Vector(loc)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new([grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]])
            for lp, (ii, jj) in zip(f.loops, [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]):
                lp[uvl].uv = (w * ii / nx, h * jj / ny)
    if plane == "XZ":
        for f in bm.faces:
            f.normal_flip()
    bm.normal_update()
    return _finish(name, bm, mat, None, True)


def text_mesh(name, text, font_path=None, size=0.1, extrude=0.0, bevel=0.0, align="CENTER", mat=None,
              resolution=4, spacing=1.0):
    """Text converted to a mesh lying in the XZ plane (reading along +X, facing -Y)."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    if font_path:
        cu.font = bpy.data.fonts.load(font_path, check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.resolution_u = resolution
    cu.align_x = align
    cu.align_y = "BOTTOM"
    cu.space_character = spacing
    ob = bpy.data.objects.new(name, cu)
    core.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    ob = bpy.data.objects.new(name, me)
    core.link(ob)
    # rotate from XY (curve plane) to XZ facing -Y
    me.transform(Matrix.Rotation(math.radians(90), 4, "X"))
    if mat:
        core.set_material(ob, mat)
    ob["uv_mode"] = "smart"
    return ob


def bm_from_obj(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    return bm


def displace_noise(ob, strength=0.01, scale=1.0, seed=0, axis=None):
    """Cheap deterministic vertex jitter using mathutils.noise."""
    from mathutils import noise
    off = Vector((seed * 13.17, seed * 7.31, seed * 3.77))
    for v in ob.data.vertices:
        p = v.co * scale + off
        n = noise.noise_vector(p)
        if axis is not None:
            d = Vector(axis) * n.x
        else:
            d = n
        v.co += d * strength
    return ob
