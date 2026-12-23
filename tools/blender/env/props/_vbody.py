"""Vehicle body builder: one subdivided shell (see _vshell) carved with scalar fields (see _vcut).

A design (Spec) lists rings, wheel arches, windows, lamps, regions (bumpers, mouldings, grille...), panel gaps.
Body.run() turns it into: body mesh (custom normals, real panel gaps, arch lips, window seals, lamp buckets),
glass and lens meshes, wheel-well liners. The same design builds the lower LOD (detail=False: one subdivision
level less, no grooves / buckets) with identical UVs, so both LODs share one baked atlas.

Blender space: front = -Y, left (driver, LHD) = +X, Z up, ground z = 0.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from lib import core
from props import _vcut as vc
from props import _vshell as vs

K_SURF, K_RIM, K_WALL = 0, 1, 2
COL, RING = vc.COL, vc.RING


class Spec(dict):
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


# --------------------------------------------------------------------------- masks / field helpers
def sym(f):
    """Mirror a field defined for x > 0 to both sides."""
    def g(X):
        Y = X.copy()
        Y[:, 0] = np.abs(Y[:, 0])
        return f(Y)
    return g


def m_side(xmin=0.3, nx=0.3, zmax=None, zmin=None):
    def m(X, N):
        ok = (np.abs(X[:, 0]) > xmin) & (N[:, 0] * np.sign(X[:, 0]) > nx)
        if zmax is not None:
            ok &= X[:, 2] < zmax
        if zmin is not None:
            ok &= X[:, 2] > zmin
        return ok
    return m


def m_box(xmin=None, xmax=None, ymin=None, ymax=None, zmin=None, zmax=None, nx=None, ny=None, nz=None,
          rmin=None, rmax=None, cmin=None, cmax=None, absx=True):
    """Generic mask: coordinate ranges (x is |x| unless absx=False), normal component thresholds
    (nx: n.x * sign(x) > nx; ny > 0: n.y > ny, ny < 0: n.y < ny; same for nz), ring / column ranges."""
    def m(X, N):
        x = np.abs(X[:, 0]) if absx else X[:, 0]
        ok = np.ones(len(X), bool)
        for v, lo, hi in ((x, xmin, xmax), (X[:, 1], ymin, ymax), (X[:, 2], zmin, zmax),
                          (X[:, RING], rmin, rmax), (X[:, COL], cmin, cmax)):
            if lo is not None:
                ok &= v >= lo
            if hi is not None:
                ok &= v <= hi
        if nx is not None:
            ok &= N[:, 0] * np.sign(X[:, 0]) > nx
        if ny is not None:
            ok &= (N[:, 1] > ny) if ny > 0 else (N[:, 1] < ny)
        if nz is not None:
            ok &= (N[:, 2] > nz) if nz > 0 else (N[:, 2] < nz)
        return ok
    return m


def f_param(c0, c1, r0, r1, sc=0.12, sr=0.25, rad=0.03):
    """Rounded rectangle in cage coordinates (columns c0..c1, rings r0..r1); sc / sr = metres per column / ring
    (only used to make the corner radius `rad` roughly metric)."""
    def f(X):
        P = np.column_stack([X[:, COL] * sc, X[:, RING] * sr])
        return vc.sdf_rrect(P, (c0 + c1) / 2 * sc, (r0 + r1) / 2 * sr, (c1 - c0) * sc, (r1 - r0) * sr, rad)
    return f


def f_and(*fs, k=0.02):
    def f(X):
        v = fs[0](X)
        for g in fs[1:]:
            v = vc.smax(v, g(X), k) if k > 0 else np.maximum(v, g(X))
        return v
    return f


def f_plane(axis, value, sign=1.0):
    """Half-space field: negative where sign * (coord - value) < 0. axis: 0 x(|x| if wrapped in sym), 1 y, 2 z,
    3 column, 4 ring."""
    return lambda X: sign * (X[:, axis] - value)


# --------------------------------------------------------------------------- body
class Body:
    def __init__(self, sp, M, level=2, detail=True, tag=""):
        self.sp, self.M, self.detail = sp, M, detail
        self.cols = vs.Cols(nxh=sp.nxh or 4, nc=sp.nc or 4, side=sp.side or tuple(np.linspace(0, 1, 9)))
        ob = vs.build(sp.name + "_body" + tag, self.cols, sp.rings, cap_top={}, cap_bottom={}, levels=level,
                      bottom_uv=0.4)
        self.ob = ob
        self.bm = bmesh.new()
        self.bm.from_mesh(ob.data)
        self.kind = self.bm.faces.layers.int.new("f_kind")
        self.uvnew = self.bm.faces.layers.int.new("f_uvnew")
        self.slots = {}
        self.slot("paint")
        self.out = {"glass": [], "lens": [], "parts": []}
        self.bvh = None
        self.tag = tag

    # ---- materials
    def slot(self, name):
        if name not in self.slots:
            self.slots[name] = len(self.slots)
        return self.slots[name]

    def set_mat(self, faces, name):
        i = self.slot(name)
        for f in faces:
            if f.is_valid:
                f.material_index = i

    # ---- clean-surface queries (valid after run() stored the BVH)
    def ray(self, origin, direction, dist=10.0):
        loc, nrm, _, _ = self.bvh.ray_cast(Vector(origin), Vector(direction).normalized(), dist)
        return loc, nrm

    def side_x(self, y, z, s=1.0):
        """|x| of the clean body side at (y, z)."""
        loc, _ = self.ray((s * 3.0, y, z), (-s, 0, 0))
        return abs(loc.x) if loc is not None else self.sp.hw

    # ---- steps
    def run(self):
        sp, bm, d = self.sp, self.bm, self.detail
        hw = sp.hw
        S = vc.face_samples(bm)
        self.set_mat(vc.faces_where(bm, lambda X: X[:, RING] - (sp.under_ring or 1.0), samples=S), "under")
        # ---------------- wheel arches: refine, flare
        arches = []
        for (yw, ra) in sp.arches or []:
            fa = vc.f_circle((yw, sp.wheel_z), ra)
            ma = m_box(xmin=hw - (sp.arch_depth or 0.36), zmax=sp.wheel_z + ra + 0.12, ymin=yw - ra - 0.12,
                       ymax=yw + ra + 0.12)
            arches.append((yw, ra, fa, ma))
            vc.refine_near(bm, fa, 0.085, 0.036 if d else 0.075, ma, passes=3)
        if sp.flare:
            amp, wid = sp.flare

            def flare(X, N):
                out = np.zeros((len(X), 3))
                for (yw, ra, fa, ma) in arches:
                    f = fa(X)
                    w = np.where(ma(X, N) & (np.abs(N[:, 0]) > 0.45), 1.0, 0.0)
                    k = amp * (1.0 - vs.smoothstep(0.0, wid, f)) * w * vs.smoothstep(sp.wheel_z - 0.16, sp.wheel_z + 0.02, X[:, 2])
                    out[:, 0] += np.sign(X[:, 0]) * k
                return out
            vc.displace(bm, flare)
        for fn in sp.sculpt or []:          # free-form displacements: fn(X, N) -> offsets
            vc.displace(bm, fn)
        vc.store_normals(bm)
        self.bvh = BVHTree.FromBMesh(bm)
        # ---------------- all the cuts
        for (yw, ra, fa, ma) in arches:
            vc.iso_cut(bm, fa, ma)
        for w in sp.windows or []:
            vc.iso_cut(bm, w["f"], w.get("m"))
            g = w.get("gasket", 0.012)
            if g:
                vc.iso_cut(bm, (lambda f, g: (lambda X: f(X) - g))(w["f"], g), w.get("m"))
        for l in sp.lamps or []:
            vc.iso_cut(bm, l["f"], l.get("m"))
        for r in sp.regions or []:
            vc.iso_cut(bm, r["f"], r.get("m"))
        if d:
            for g in sp.gaps or []:
                vc.cut_band(bm, g["f"], g.get("w", 0.0022), g.get("m"))
        bm.normal_update()
        # ---------------- classify (priority: arch, glass, lens, gap, region)
        S = vc.face_samples(bm)
        taken = set()

        def take(faces):
            fs = [f for f in faces if f not in taken]
            taken.update(fs)
            return fs
        arch_sets = [take(vc.faces_where(bm, fa, mask=ma, samples=S)) for (yw, ra, fa, ma) in arches]
        win_sets = [take(vc.faces_where(bm, w["f"], mask=w.get("m"), samples=S)) for w in sp.windows or []]
        lamp_sets = [take(vc.faces_where(bm, l["f"], mask=l.get("m"), samples=S)) for l in sp.lamps or []]
        gask_sets = []
        for w in sp.windows or []:
            g = w.get("gasket", 0.012)
            gask_sets.append(take(vc.faces_where(bm, w["f"], hi=g, mask=w.get("m"), samples=S)) if g else [])
        gap_sets = []
        if d:
            for g in sp.gaps or []:
                gap_sets.append((g, take(vc.band_faces(bm, g["f"], g.get("w", 0.0022), g.get("m"), samples=S))))
        reg_sets = [(r, take(vc.faces_where(bm, r["f"], mask=r.get("m"), samples=S))) for r in sp.regions or []]
        # ---------------- materials
        for w, fs in zip(sp.windows or [], gask_sets):
            self.set_mat(fs, w.get("gasket_mat", "rubber"))
        for r, fs in reg_sets:
            if r.get("mat"):
                self.set_mat(fs, r["mat"])
        # ---------------- arches: open + lip + liner
        for (yw, ra, fa, ma), fs in zip(arches, arch_sets):
            be = vc.boundary_edges(fs)
            vc.delete_faces(bm, fs)
            self._arch_lip(yw, ra, [e for e in be if e.is_valid])
            self._liner(yw, ra)
        # ---------------- glass
        bm.normal_update()
        for w, fs in zip(sp.windows or [], win_sets):
            if not fs:
                print("WARN empty window", w.get("name"))
                continue
            be = vc.boundary_edges(fs)
            self.out["glass"].append(self._panel(fs, w, w.get("mat", "glass"), -(w.get("inset", 0.003))))
            be = [e for e in be if e.is_valid and len(e.link_faces) == 1]
            t1, t2 = w.get("seal", (0.004, 0.028))
            hang = [f for e in be for f in e.link_faces]
            fs1, last = vc.extrude_edges(bm, be, lambda P, N, s: P - N * t1, self.slot(w.get("gasket_mat", "rubber")),
                                         1, self.kind, K_WALL)
            vc.uv_side(bm, fs1, hang, 0.004)                 # the seal reads the rubber, not the rubber / glass seam
            fs2, _ = vc.extrude_edges(bm, last, lambda P, N, s: P - N * t2, self.slot(w.get("gasket_mat", "rubber")), 1,
                                      self.kind, K_WALL)
            vc.uv_side(bm, fs2, fs1, 0.0, copy=True)
        # ---------------- lamps
        for l, fs in zip(sp.lamps or [], lamp_sets):
            if not fs:
                print("WARN empty lamp", l.get("name"))
                continue
            if not d:
                self.set_mat(fs, l.get("lod_mat", "lens_lod"))     # opaque lens colour at distance
                continue
            be = vc.boundary_edges(fs)
            self.out["lens"].append(self._panel(fs, l, l.get("mat", "lens_clear"), 0.0))
            self._bucket(l, [e for e in be if e.is_valid and len(e.link_faces) == 1])
        # ---------------- regions: emboss (mouldings up, grille / pockets down)
        if d:
            for r, fs in reg_sets:
                e = r.get("emboss")
                if e:
                    vc.emboss(bm, fs, e[0], e[1] if len(e) > 1 else 0.0015, mat=self.slot(r.get("wall_mat", r.get("mat", "paint"))),
                              kind_layer=self.kind, kind=K_RIM, floor_kind=K_SURF)
            # ---------------- panel gaps: every band of the same depth in one go (clean junctions)
            groups = {}
            for g, fs in gap_sets:
                groups.setdefault((g.get("depth", 0.010), g.get("mat", "gap")), []).extend(fs)
            for (depth, mat), fs in groups.items():
                vc.emboss(bm, fs, -depth, sp.gap_chamfer or 0.0011, mat=self.slot(mat), kind_layer=self.kind,
                          kind=K_RIM)
        return self.finish()

    def _panel(self, faces, spec, mat, offset):
        """Split a face set into its own object (glass / lens)."""
        bm2 = vc.split_off(self.bm, faces)
        ln = bm2.verts.layers.float_vector.get("v_n0")
        le = bm2.verts.layers.float.new("v_edge")
        X, _ = vc.arrays(bm2)
        fv = np.asarray(spec["f"](X), float)
        for i, v in enumerate(bm2.verts):
            v[le] = max(0.0, -fv[i])
            if offset:
                v.co = v.co + Vector(v[ln]) * offset
        for f in bm2.faces:
            f.material_index = 0
        ob = core.obj_from_bmesh(f"{self.sp.name}_{spec.get('name', 'panel')}{self.tag}", bm2, self.M[mat])
        vc.apply_normals(ob)
        ob["uv_mode"] = "own"
        return ob

    def _arch_lip(self, yw, ra, edges):
        sp, bm = self.sp, self.bm
        zc = sp.wheel_z
        edges = [e for e in edges if all(v.co.z > (sp.sill_z or 0.2) + 0.012 and abs(v.co.x) > sp.hw - 0.2 for v in e.verts)
                 and len(e.link_faces) == 1]
        if not edges:
            return

        def roll(P, N, s):
            Q = P.copy()
            sx = np.sign(P[:, 0])
            dy, dz = yw - P[:, 1], zc - P[:, 2]
            dl = np.maximum(np.hypot(dy, dz), 1e-6)
            Q[:, 0] -= sx * 0.006
            Q[:, 1] += dy / dl * 0.007
            Q[:, 2] += dz / dl * 0.007
            return Q

        def back(P, N, s):
            Q = P.copy()
            Q[:, 0] -= np.sign(P[:, 0]) * 0.028
            return Q
        hang = [f for e in edges for f in e.link_faces]
        fs1, last = vc.extrude_edges(bm, edges, roll, None, 1, self.kind, K_WALL)
        vc.uv_side(bm, fs1, hang, 0.003)                     # the lip reads the paint next to the arch
        fs2, _ = vc.extrude_edges(bm, last, back, self.slot("arch"), 1, self.kind, K_WALL)
        vc.uv_side(bm, fs2, fs1, 0.0, copy=True)

    def _liner(self, yw, ra):
        """Wheel-well: half tunnel + inner wall (both sides)."""
        sp = self.sp
        zc = sp.wheel_z
        n = 18 if self.detail else 10
        r = ra + 0.012
        drop = min(0.999, max(0.0, (zc - (sp.sill_z or 0.2) - 0.012) / r))
        a0 = -math.asin(drop)
        a1 = math.pi - a0
        for s in (1.0, -1.0):
            xo = self.side_x(yw, zc + ra * 0.55, s) - 0.012
            xi = sp.hw - (sp.arch_depth or 0.36) - 0.02
            bm = bmesh.new()
            uvl = bm.loops.layers.uv.new("UVMap")
            ring_o, ring_i = [], []
            for i in range(n + 1):
                a = a0 + (a1 - a0) * i / n
                y, z = yw + r * math.cos(a), zc + r * math.sin(a)
                ring_o.append(bm.verts.new((s * xo, y, z)))
                ring_i.append(bm.verts.new((s * xi, y, z)))
            c = bm.verts.new((s * xi, yw, zc))
            for i in range(n):
                u0, u1 = r * (a1 - a0) * i / n, r * (a1 - a0) * (i + 1) / n
                f = bm.faces.new([ring_o[i], ring_o[i + 1], ring_i[i + 1], ring_i[i]])
                for lp, uv in zip(f.loops, ((u0, 0), (u1, 0), (u1, xo - xi), (u0, xo - xi))):
                    lp[uvl].uv = uv
                f = bm.faces.new([ring_i[i], ring_i[i + 1], c])
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co.y - yw + 3.0, lp.vert.co.z)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            # normals must look at the wheel (towards the axle / outwards)
            f0 = bm.faces[0]
            cen = f0.calc_center_median()
            if f0.normal.dot(Vector((0, yw - cen.y, zc - cen.z))) < 0:
                for f in bm.faces:
                    f.normal_flip()
            ob = core.obj_from_bmesh(f"{sp.name}_liner{self.tag}", bm, self.M["arch"], smooth=True)
            ob["uv_mode"] = "own"
            ob["texel_weight"] = 0.45
            self.out["parts"].append(ob)

    def _bucket(self, l, edges):
        """Lamp housing behind a lens: lip, tapered walls, back plate."""
        bm = self.bm
        if not edges:
            return
        depth = l.get("depth", 0.07)
        shrink = l.get("shrink", 0.18)
        ax = np.array(l.get("axis", (0, -1, 0)), float)
        P0 = np.array([v.co[:] for e in edges for v in e.verts])
        house = self.slot(l.get("house", "lamp_house"))

        def lip(P, N, s):
            return P - N * 0.004

        def wall(P, N, s):
            sx = np.sign(P[:, 0])
            c = P0.copy()
            c[:, 0] = np.abs(c[:, 0])
            c = c.mean(axis=0)
            C = np.column_stack([sx * c[0], np.full(len(P), c[1]), np.full(len(P), c[2])])
            return P - ax * depth + (C - P) * shrink
        hang = [f for e in edges for f in e.link_faces]
        fs1, last = vc.extrude_edges(bm, edges, lip, None, 1, self.kind, K_WALL)     # body-colour edge of the opening:
        vc.uv_side(bm, fs1, hang, 0.003)                                             # too thin for texels of its own
        fs2, last = vc.extrude_edges(bm, last, wall, house, 1, self.kind, K_WALL)
        # one loop per side -> fill each separately
        left = [e for e in last if e.verts[0].co.x > 0]
        right = [e for e in last if e.verts[0].co.x <= 0]
        fs3 = []
        for grp in (left, right):
            fs3 += vc.fill(bm, grp, self.slot(l.get("back", "lamp_back")), self.kind, 3)
        for f in fs2 + fs3:
            if f.is_valid:
                f[self.uvnew] = 1

    def _cleanup(self):
        """Drop duplicate faces and thin out the underside (nobody looks at it; it only has to close the body)."""
        bm = self.bm
        bm.verts.index_update()
        seen, dup = set(), []
        for f in bm.faces:
            k = frozenset(v.index for v in f.verts)
            if k in seen:
                dup.append(f)
            seen.add(k)
        if dup:
            bmesh.ops.delete(bm, geom=dup, context="FACES_ONLY")
        ui = self.slots.get("under")
        if ui is None:
            return
        under = [f for f in bm.faces if f.material_index == ui]
        vs_ = [v for v in {v for f in under for v in f.verts} if all(g.material_index == ui for g in v.link_faces)]
        es_ = [e for e in {e for f in under for e in f.edges} if len(e.link_faces) == 2 and
               all(g.material_index == ui for g in e.link_faces)]
        if vs_ and es_:
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(self.sp.under_angle or 14.0), verts=vs_, edges=es_,
                                     delimit={"MATERIAL"})
            ng = [f for f in bm.faces if f.is_valid and f.material_index == ui and len(f.verts) > 4]
            if ng:
                bmesh.ops.triangulate(bm, faces=ng)

    def finish(self):
        ob, bm = self.ob, self.bm
        self._cleanup()
        bm.normal_update()
        ob.data.materials.clear()               # (clearing resets every material index: do it before to_mesh)
        for name, i in sorted(self.slots.items(), key=lambda kv: kv[1]):
            ob.data.materials.append(self.M[name])
        bm.to_mesh(ob.data)
        bm.free()
        vc.apply_normals(ob)
        unwrap_flagged(ob)
        ob["uv_mode"] = "own"
        self.out["body"] = ob
        return self.out


def unwrap_flagged(ob, flag="f_uvnew", offset=(60.0, 60.0)):
    """Faces created by extrusions / fills that need their own texels: smart-project just those, metric scale."""
    me = ob.data
    a = me.attributes.get(flag)
    if a is None:
        return
    fl = np.zeros(len(me.polygons), dtype=np.int32)
    a.data.foreach_get("value", fl)
    if not fl.any():
        return
    core.select_only(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(me)
    lay = bm.faces.layers.int.get(flag)
    for v in bm.verts:
        v.select = False
    for e in bm.edges:
        e.select = False
    for f in bm.faces:
        f.select = bool(f[lay])
    bm.select_flush_mode()
    bmesh.update_edit_mesh(me)
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.03, area_weight=0.0, correct_aspect=True,
                             scale_to_bounds=False)
    bm = bmesh.from_edit_mesh(me)
    lay = bm.faces.layers.int.get(flag)
    uvl = bm.loops.layers.uv.active
    a3 = auv = 0.0
    sel = [f for f in bm.faces if f[lay]]
    for f in sel:
        a3 += f.calc_area()
        uv = [lp[uvl].uv for lp in f.loops]
        auv += abs(sum(uv[i].x * uv[(i + 1) % len(uv)].y - uv[(i + 1) % len(uv)].x * uv[i].y for i in range(len(uv)))) / 2
    k = math.sqrt(a3 / auv) if auv > 1e-12 else 1.0
    for f in sel:
        for lp in f.loops:
            lp[uvl].uv = (lp[uvl].uv.x * k + offset[0], lp[uvl].uv.y * k + offset[1])
    bmesh.update_edit_mesh(me)
    bpy.ops.object.mode_set(mode="OBJECT")


# --------------------------------------------------------------------------- placing things on the body
def frame_on(body, origin, direction, up=(0, 0, 1)):
    """Hit point + orthonormal frame (right, up, normal) of the clean surface along a ray."""
    loc, nrm = body.ray(origin, direction)
    if loc is None:
        return None
    n = nrm.normalized()
    u = Vector(up)
    r = u.cross(n)
    if r.length < 1e-6:
        r = Vector((1, 0, 0))
    r.normalize()
    u = n.cross(r).normalized()
    return loc, r, u, n


def place_on(ob, body, origin, direction, up=(0, 0, 1), lift=0.0):
    """Move an object modelled around the origin (X right, Z up, -Y = outwards) onto the body surface."""
    fr = frame_on(body, origin, direction, up)
    if fr is None:
        return ob
    loc, r, u, n = fr
    m = Matrix((r, -n, u)).transposed().to_4x4()
    m.translation = loc + n * lift
    ob.data.transform(m)
    return ob
