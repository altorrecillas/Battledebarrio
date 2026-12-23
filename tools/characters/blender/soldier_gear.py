# Battle de Barrio - procedural military gear conformed to the soldier body (rest pose: T-pose,
# character facing -Y, Z up, metres). Every piece is a separate object named G_<piece> so variants
# can pick subsets; skin weights are assigned per piece (rigid bone or transferred from the body).
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HEAD_C = Vector((0.0, 0.006, 1.705))


# ----------------------------------------------------------------------------- utilities
def link_obj(name, me):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bm_to_obj(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    if smooth:
        for f in bm.faces:
            f.smooth = True
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = link_obj(name, me)
    if mat is not None:
        me.materials.append(mat)
    return ob


def body_bvh(body):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.transform(body.matrix_world)
    return BVHTree.FromBMesh(bm), bm


def gauss_smooth2d(a, iters=10, wrap_x=False):
    a = a.copy()
    for _ in range(iters):
        b = a.copy()
        if wrap_x:
            b = 0.25 * np.roll(a, 1, axis=1) + 0.5 * a + 0.25 * np.roll(a, -1, axis=1)
        else:
            b[:, 1:-1] = 0.25 * a[:, :-2] + 0.5 * a[:, 1:-1] + 0.25 * a[:, 2:]
        c = b.copy()
        c[1:-1, :] = 0.25 * b[:-2, :] + 0.5 * b[1:-1, :] + 0.25 * b[2:, :]
        a = c
    return a


def grid_solid(bm, inner, outer, closed_u=False, cap=True, mat_index=0):
    """Builds a closed slab between two grids of points (rows j, cols i): inner/outer (nz, nx, 3)."""
    nz, nx, _ = inner.shape
    vi = [[bm.verts.new(inner[j, i]) for i in range(nx)] for j in range(nz)]
    vo = [[bm.verts.new(outer[j, i]) for i in range(nx)] for j in range(nz)]
    ncol = nx if closed_u else nx - 1
    for j in range(nz - 1):
        for i in range(ncol):
            i2 = (i + 1) % nx
            bm.faces.new((vo[j][i], vo[j][i2], vo[j + 1][i2], vo[j + 1][i]))
            bm.faces.new((vi[j][i], vi[j + 1][i], vi[j + 1][i2], vi[j][i2]))
    # walls
    for i in range(ncol):
        i2 = (i + 1) % nx
        bm.faces.new((vi[0][i], vi[0][i2], vo[0][i2], vo[0][i]))
        bm.faces.new((vo[nz - 1][i], vo[nz - 1][i2], vi[nz - 1][i2], vi[nz - 1][i]))
    if not closed_u:
        for j in range(nz - 1):
            bm.faces.new((vi[j][0], vo[j][0], vo[j + 1][0], vi[j + 1][0]))
            bm.faces.new((vo[j][nx - 1], vi[j][nx - 1], vi[j + 1][nx - 1], vo[j + 1][nx - 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return vi, vo


def bevel_obj(ob, width=0.004, segments=2, angle=40):
    m = ob.modifiers.new('Bevel', 'BEVEL')
    m.width = width
    m.segments = segments
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.harden_normals = False
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(o == ob)
    bpy.ops.object.modifier_apply(modifier=m.name)


def rbox_bm(w, d, h, bevel=0.005, seg=2, taper_top=0.0):
    """Rounded box centred at origin: x=w, y=d (depth, +y = outward), z=h."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        x, y, z = v.co
        k = 1.0 - taper_top * (z + 0.5)
        v.co = Vector((x * w * k, y * d, z * h))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, w * 0.45, d * 0.45, h * 0.45),
                        segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm


def padded_box_bm(w, d, h, r=0.01, bulge=0.004, x_mid=True, z_mid=True):
    """Bolsa de tela con relleno centrada en el origen (x=w, y=d con +y hacia fuera, z=h): cantos redondeados de
    radio r (dos tramos por cuarto de vuelta) y la cara de delante abombada `bulge` en el centro."""
    hx, hy, hz = w * 0.5, d * 0.5, h * 0.5
    r = min(r, 0.45 * min(hx, hy, hz))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * h))
    cuts = [((1, 0, 0), c) for c in (-(hx - r), hx - r) + ((0.0,) if x_mid else ())]
    cuts += [((0, 1, 0), c) for c in (-(hy - r), hy - r)]
    cuts += [((0, 0, 1), c) for c in (-(hz - r), hz - r) + ((0.0,) if z_mid else ())]
    for no, c in cuts:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(no) * c,
                               plane_no=Vector(no))
    lim = Vector((hx - r, hy - r, hz - r))
    for v in bm.verts:
        q = v.co.copy()
        cl = Vector((max(-lim.x, min(lim.x, q.x)), max(-lim.y, min(lim.y, q.y)), max(-lim.z, min(lim.z, q.z))))
        dv = q - cl
        p = cl + dv.normalized() * r if dv.length > 1e-9 else q
        # relleno: la cara de fuera se abomba (cero en los cantos)
        k = max(0.0, min(1.0, (p.y - (hy - r)) / r)) if p.y > 0 else 0.0
        p.y += bulge * k * max(0.0, 1 - (p.x / hx) ** 2) * max(0.0, 1 - (p.z / hz) ** 2)
        v.co = p
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def flap_bm(w, d, h, r=0.01, tf=0.005, drop=0.38, bulge=0.004, overlap=0.002):
    """Tapa de una bolsa padded_box_bm(w, d, h, r, bulge): cubre la parte de arriba, dobla sobre el canto de delante
    y cae `drop`·h por la cara de fuera (solape), con grosor tf y las esquinas de abajo redondeadas."""
    hx, hy, hz = w * 0.5, d * 0.5, h * 0.5
    r = min(r, 0.45 * min(hx, hy, hz))
    xs = np.linspace(-1.0, 1.0, 4)
    # perfil (y, z) sobre la bolsa: atrás → canto redondeado → cara de delante
    prof = [(-hy + 0.002, hz, 0.0)]
    for th in (90.0, 45.0, 0.0):
        t = math.radians(th)
        prof.append((hy - r + r * math.cos(t), hz - r + r * math.sin(t), t))
    zb = hz - drop * h
    prof.append((hy, 0.5 * (hz - r + zb), 0.0))
    prof.append((hy, zb, 0.0))

    def sheet(off):
        g = np.zeros((len(prof), len(xs), 3))
        for j, (y, z, t) in enumerate(prof):
            ny, nz = (math.cos(t), math.sin(t)) if j > 0 else (0.0, 1.0)
            # esquinas de abajo redondeadas: la fila del borde, más estrecha
            sx = 0.86 if j == len(prof) - 1 else (0.97 if j == len(prof) - 2 else 1.0)
            for i, x in enumerate(xs):
                X = x * (hx + overlap) * sx
                b = bulge * max(0.0, 1 - (X / hx) ** 2) * max(0.0, 1 - (z / hz) ** 2) if j >= 3 else 0.0
                g[j, i] = (X, y + b + ny * off, z + nz * off)
        return g
    bm = bmesh.new()
    grid_solid(bm, sheet(-0.0005), sheet(tf))
    return bm


def cyl_bm(r, length, seg=16, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=length)
    if bevel > 0:
        rim = [e for e in bm.edges if len(e.link_faces) == 2 and abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
        bmesh.ops.bevel(bm, geom=rim, offset=bevel, segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm  # axis = Z


def place_bm(bm, M):
    bm.transform(M)
    if M.to_3x3().determinant() < 0:
        # marco zurdo (p. ej. frame_matrix(o, derecha, normal, arriba) en un panel delantero): la transformación
        # refleja la pieza y sus caras quedarían hacia dentro (en el juego, cajas huecas y oclusión 0)
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update()
    return bm


def closed_islands(ob):
    """Islas cerradas (cada arista con dos caras) de un objeto malla: [(caras, volumen con signo en m³)] en el mundo."""
    import numpy as np
    me = ob.data
    mw = np.array(ob.matrix_world)
    co = np.array([v.co for v in me.vertices], dtype=np.float64).reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    par = np.arange(len(co))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for p in me.polygons:
        vs = p.vertices
        r = find(vs[0])
        for v in vs[1:]:
            par[find(v)] = r
    ecount = {}
    for p in me.polygons:
        for ek in p.edge_keys:
            ecount[ek] = ecount.get(ek, 0) + 1
    isl = {}
    for p in me.polygons:
        r = find(p.vertices[0])
        d = isl.setdefault(r, [0, 0.0, True])
        d[0] += 1
        vs = p.vertices
        for k in range(1, len(vs) - 1):
            d[1] += float(np.dot(co[vs[0]], np.cross(co[vs[k]], co[vs[k + 1]]))) / 6.0
        if any(ecount[ek] != 2 for ek in p.edge_keys):
            d[2] = False
    return [(n, v) for n, v, closed in isl.values() if closed]


def check_orientation(objs, strict=True, tol=1e-9):
    """Falla (o avisa) si alguna isla cerrada tiene volumen con signo negativo: caras hacia dentro."""
    bad, n_isl = [], 0
    for ob in objs:
        if ob.type != 'MESH':
            continue
        for nf, vol in closed_islands(ob):
            n_isl += 1
            if vol < -tol:
                bad.append(f'{ob.name} ({nf} caras, {vol * 1e6:+.1f} cm³)')
    msg = f'orientación: {n_isl} islas cerradas en {len(objs)} mallas, {len(bad)} con las caras hacia dentro'
    if bad:
        msg += ': ' + ', '.join(bad[:40])
        if strict:
            raise RuntimeError(msg)
    print(msg)
    return bad


def frame_matrix(origin, x_axis, y_axis, z_axis):
    M = Matrix.Identity(4)
    for r in range(3):
        M[r][0] = x_axis[r]
        M[r][1] = y_axis[r]
        M[r][2] = z_axis[r]
        M[r][3] = origin[r]
    return M


def merge_into(dst_bm, src_bm, mat_index=0):
    """Append src mesh into dst bmesh (with material index)."""
    me = bpy.data.meshes.new('_tmp')
    src_bm.to_mesh(me)
    src_bm.free()
    n0 = len(dst_bm.faces)
    dst_bm.from_mesh(me)
    dst_bm.faces.ensure_lookup_table()
    for f in dst_bm.faces[n0:]:
        f.material_index = mat_index
    bpy.data.meshes.remove(me)


# ----------------------------------------------------------------------------- torso panels
class Panel:
    """A plate-carrier panel conformed to the torso. Gives an (u,v) frame on its outer surface."""

    def __init__(self, bvh, side, xc, x_half, z0, z1, nx=12, nz=14, gap=0.014, thick=0.038,
                 top_cut=0.045, top_cut_h=0.09, smooth=14, flat=0.55):
        self.side = side
        Y = np.zeros((nz + 1, nx + 1))
        X = np.zeros_like(Y)
        Z = np.zeros_like(Y)
        S = np.zeros_like(Y)
        for j in range(nz + 1):
            z = z0 + (z1 - z0) * j / nz
            t = max(0.0, (z - (z1 - top_cut_h)) / top_cut_h)
            xh = x_half - top_cut * t * t
            for i in range(nx + 1):
                x = xc - xh + 2 * xh * i / nx
                o = Vector((x, side * 0.7, z))
                hit = bvh.ray_cast(o, Vector((0, -side, 0)))
                y = hit[0].y if hit[0] is not None else side * 0.12
                X[j, i], Z[j, i], S[j, i] = x, z, y
        # plates are rigid: flatten the curvature toward a fitted smooth surface, keep the gap
        Ys = gauss_smooth2d(S, iters=smooth)
        mean = Ys.mean()
        Ys = Ys * (1 - flat) + (mean + (Ys - mean) * 0.6) * flat
        Ys = gauss_smooth2d(Ys, iters=4)
        need = S + side * gap  # surface + gap outward
        if side < 0:
            Ys = np.minimum(Ys, need)
        else:
            Ys = np.maximum(Ys, need)
        self.inner = np.stack([X, Ys, Z], axis=-1)
        self.outer = np.stack([X, Ys + side * thick, Z], axis=-1)
        self.nx, self.nz = nx, nz

    def build(self, name, mat):
        bm = bmesh.new()
        grid_solid(bm, self.inner, self.outer)
        ob = bm_to_obj(name, bm, mat)
        return ob

    def frame(self, u, v):
        """u in [0,1] across, v in [0,1] bottom->top. Returns (point, outward normal, right, up)."""
        P = self.outer
        fu = u * self.nx
        fv = v * self.nz
        i = min(int(fu), self.nx - 1)
        j = min(int(fv), self.nz - 1)
        tu, tv = fu - i, fv - j
        p = (P[j, i] * (1 - tu) * (1 - tv) + P[j, i + 1] * tu * (1 - tv) + P[j + 1, i] * (1 - tu) * tv + P[j + 1, i + 1] * tu * tv)
        du = (P[j, i + 1] - P[j, i]) + (P[j + 1, i + 1] - P[j + 1, i])
        dv = (P[j + 1, i] - P[j, i]) + (P[j + 1, i + 1] - P[j, i + 1])
        du = Vector(du).normalized()
        dv = Vector(dv).normalized()
        n = du.cross(dv).normalized()
        out = Vector((0, self.side, 0))
        if n.dot(out) < 0:
            n = -n
        right = du if self.side < 0 else -du  # "right" as seen from outside the panel
        up = n.cross(right).normalized() if self.side < 0 else right.cross(n).normalized()
        up = dv - n * dv.dot(n)
        up.normalize()
        right = up.cross(n).normalized() if self.side < 0 else n.cross(up).normalized()
        return Vector(p), n, right, up


def pouch_on(panel, u, v, w, h, d, bevel=0.006, flap=True, mats=None, mag_tops=0, tilt=0.0, dst=None, padded=False,
             drop=0.38):
    """Adds a pouch on a panel; bottom-centre of the pouch at (u,v). padded=True: bolsa de tela con relleno (cantos
    redondeados, cara abombada) y tapa que dobla sobre el canto y cae por delante (solape)."""
    p, n, right, up = panel.frame(u, v)
    M = frame_matrix(p + n * (d * 0.5 - 0.003) + up * (h * 0.5), right, n, up)
    if tilt:
        M = M @ Matrix.Rotation(tilt, 4, 'Y')
    r = min(0.012, 0.44 * min(w, d, h) * 0.5)
    bulge = 0.11 * d
    bm = padded_box_bm(w, d, h, r=r, bulge=bulge, z_mid=h > 0.08) if padded else rbox_bm(w, d, h, bevel=bevel)
    place_bm(bm, M)
    merge_into(dst, bm, 0)
    if flap and padded:
        fb = flap_bm(w, d, h, r=r, tf=min(0.005, 0.15 * d), drop=drop, bulge=bulge)
        place_bm(fb, M)
        merge_into(dst, fb, 0)
    elif flap:
        fb = rbox_bm(w * 1.04, d * 0.35, h * 0.34, bevel=bevel * 0.7)
        Mf = M @ Matrix.Translation(Vector((0, d * 0.36, h * 0.36)))
        place_bm(fb, Mf)
        merge_into(dst, fb, 0)
    for k in range(mag_tops):
        # rifle magazine bases sticking out of an open-top pouch
        mw = w * 0.78 / max(1, mag_tops)
        mb = rbox_bm(mw * 0.92, d * 0.62, 0.045, bevel=0.004)
        x = (k - (mag_tops - 1) / 2) * mw
        Mm = M @ Matrix.Translation(Vector((x, -d * 0.05, h * 0.5 + 0.012)))
        place_bm(mb, Mm)
        merge_into(dst, mb, 1)
    return M


# ----------------------------------------------------------------------------- rings around limbs / torso
def ring_shell(bvh, center_fn, z_or_s_values, n_ang=28, gap=0.01, thick=0.01, axis='Z', ang_range=None, noise=0.0, seed=1,
               inside_out=False, max_r=None):
    """Generic band around an axis. center_fn(s)->(center Vector, axis Vector, ref Vector).
    Returns inner/outer grids (ns, n_ang, 3)."""
    rng = np.random.default_rng(seed)
    ns = len(z_or_s_values)
    closed = ang_range is None
    na = n_ang
    angs = np.linspace(0, 2 * math.pi, na, endpoint=False) if closed else np.linspace(ang_range[0], ang_range[1], na)
    inner = np.zeros((ns, na, 3))
    outer = np.zeros((ns, na, 3))
    R = np.zeros((ns, na))
    dirs = np.zeros((ns, na, 3))
    cents = []
    for j, s in enumerate(z_or_s_values):
        c, ax, ref = center_fn(s)
        u = ax.cross(ref).normalized()
        v = ax.cross(u).normalized()
        cents.append(c)
        for i, a in enumerate(angs):
            d = (u * math.cos(a) + v * math.sin(a)).normalized()
            hit = bvh.ray_cast(c, d) if inside_out else bvh.ray_cast(c + d * 0.4, -d)
            r = (hit[0] - c).length if hit[0] is not None else 0.08
            if max_r is not None:
                r = min(r, max_r)
            R[j, i] = r
            dirs[j, i] = d
    Rs = gauss_smooth2d(R, iters=3, wrap_x=closed)
    Rs = np.maximum(Rs, R)
    if noise > 0:
        Rs = Rs + rng.normal(0, noise, Rs.shape)
        Rs = gauss_smooth2d(Rs, iters=1, wrap_x=closed)
    for j in range(ns):
        c = np.array(cents[j])
        inner[j] = c + dirs[j] * (Rs[j] + gap)[:, None]
        outer[j] = c + dirs[j] * (Rs[j] + gap + thick)[:, None]
    return inner, outer, closed


def band(name, bvh, center_fn, svals, mat, n_ang=28, gap=0.01, thick=0.01, ang_range=None, noise=0.0, seed=1,
         inside_out=False, max_r=None):
    inner, outer, closed = ring_shell(bvh, center_fn, svals, n_ang, gap, thick, ang_range=ang_range, noise=noise, seed=seed,
                                      inside_out=inside_out, max_r=max_r)
    bm = bmesh.new()
    grid_solid(bm, inner, outer, closed_u=closed)
    return bm_to_obj(name, bm, mat)


def make_gaiter(bvh, mat, name='G_Gaiter', up=True, n_ang=40, n_z=16, seed=5):
    """Neck gaiter / shemagh: a tube around the neck; when `up`, pulled over the nose.
    Rays are cast from the neck/head axis outward; the profile is then convexified per ring
    (fabric bridges concavities) and per column (drapes straight from nose/chin downward)."""
    rng = np.random.default_rng(seed)
    angs = np.linspace(0, 2 * math.pi, n_ang, endpoint=False)  # 0 = front (-Y)
    z_bot = 1.495 if up else 1.49

    def top_z(a):
        f = 0.5 + 0.5 * math.cos(a)  # 1 at the front, 0 at the back
        if up:
            return 1.60 + 0.074 * f ** 2.2
        return 1.575 + 0.02 * f

    def center(z):
        t = min(1.0, max(0.0, (z - 1.46) / 0.22))
        return Vector((0.0, 0.025 - 0.02 * t, z))

    T = np.linspace(0, 1, n_z)
    Z = np.zeros((n_z, n_ang))
    R = np.zeros((n_z, n_ang))
    D = np.zeros((n_z, n_ang, 3))
    C = np.zeros((n_z, n_ang, 3))
    for i, a in enumerate(angs):
        d = Vector((math.sin(a), -math.cos(a), 0.0))
        zt = top_z(a)
        for j, t in enumerate(T):
            z = z_bot + (zt - z_bot) * t
            c = center(z)
            hit = bvh.ray_cast(c, d)
            r = (hit[0] - c).length if hit[0] is not None else 0.07
            r = min(r, 0.082 + 0.05 * min(1.0, max(0.0, (z - 1.55) / 0.06)))
            Z[j, i], R[j, i] = z, r
            D[j, i] = d
            C[j, i] = c
    # drape vertically: upper concave envelope of r(z) per column (cloth hangs from nose to chin),
    # then tucked back toward the neck below the chin
    R_raw = gauss_smooth2d(R.copy(), iters=2, wrap_x=True)
    for i in range(n_ang):
        zs, rs = Z[:, i], R[:, i].copy()
        out = rs.copy()
        for j in range(n_z):
            for k in range(j + 1, n_z):
                for m in range(j + 1, k):
                    t = (zs[m] - zs[j]) / max(1e-9, zs[k] - zs[j])
                    out[m] = max(out[m], rs[j] * (1 - t) + rs[k] * t)
        for j in range(n_z):
            w = min(1.0, max(0.0, (zs[j] - 1.545) / 0.05))
            w = w * w * (3 - 2 * w)
            out[j] = (R_raw[j, i] + 0.006) * (1 - w) + out[j] * w
        R[:, i] = out
    # bridge concavities around each ring (radial convexification, light)
    Rs = gauss_smooth2d(R, iters=2, wrap_x=True)
    R = np.maximum(R, Rs)
    # folds: bunching near the bottom, soft vertical ripples
    fold = np.zeros_like(R)
    ph = rng.uniform(0, 2 * math.pi, 3)
    for j, t in enumerate(T):
        bunch = (1 - t) ** 2
        for i, a in enumerate(angs):
            fold[j, i] = (0.006 * bunch * (0.6 + 0.4 * math.sin(7 * a + ph[0] + 9 * t)) +
                          0.0025 * math.sin(11 * a + ph[1] + 4 * t) * (0.4 + 0.6 * bunch) +
                          0.0015 * math.sin(5 * a + ph[2]))
    fold = gauss_smooth2d(fold, iters=1, wrap_x=True)
    gap = 0.005 + (0.007 if up else 0.014) * (1 - T)[:, None] ** 2
    Rin = R + gap + fold
    th = 0.006
    inner = C + D * Rin[..., None]
    outer = C + D * (Rin + th)[..., None]
    bm = bmesh.new()
    grid_solid(bm, inner, outer, closed_u=True)
    return bm_to_obj(name, bm, mat)


def make_boot_soles(body, mat, name='G_BootSoles', reg=None, height=0.030, offset=0.007):
    """Lug soles + welt around each boot: convex outline of the boot bottom, extruded."""
    co = np.array([v.co[:] for v in body.data.vertices])
    bm = bmesh.new()
    for s in (1, -1):
        sel = (co[:, 2] < 0.05) & (co[:, 0] * s > 0.03)
        pts = co[sel][:, :2]
        if len(pts) < 8:
            continue
        # convex hull (monotone chain)
        P = sorted(map(tuple, pts))
        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        lower, upper = [], []
        for p in P:
            while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
                lower.pop()
            lower.append(p)
        for p in reversed(P):
            while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
                upper.pop()
            upper.append(p)
        hull = np.array(lower[:-1] + upper[:-1])
        # resample the outline uniformly by angle around the centroid, then offset outward
        cen = hull.mean(axis=0)
        n = 36
        out = []
        for k in range(n):
            a = 2 * math.pi * k / n
            d = np.array([math.cos(a), math.sin(a)])
            best = 0.0
            for q in range(len(hull)):
                p0, p1 = hull[q], hull[(q + 1) % len(hull)]
                e = p1 - p0
                M = np.array([[d[0], -e[0]], [d[1], -e[1]]])
                if abs(np.linalg.det(M)) < 1e-12:
                    continue
                tt, uu = np.linalg.solve(M, p0 - cen)
                if tt > 0 and -1e-6 <= uu <= 1 + 1e-6:
                    best = max(best, tt)
            out.append(cen + d * (best + offset))
        out = np.array(out)
        # heel step: slightly lower outline, build 3 rings (bottom, mid, top) for a bevelled slab
        rings = []
        for z, shrink in ((0.0, 0.004), (0.004, 0.0), (height - 0.004, 0.0), (height, 0.006)):
            ring = cen + (out - cen) * (1 - shrink / max(1e-6, np.linalg.norm(out - cen, axis=1).mean()))
            rings.append([bm.verts.new((p[0], p[1], z)) for p in ring])
        for a_, b_ in zip(rings[:-1], rings[1:]):
            for k in range(n):
                k2 = (k + 1) % n
                bm.faces.new((a_[k], a_[k2], b_[k2], b_[k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm_to_obj(name, bm, mat, smooth=False)


# ----------------------------------------------------------------------------- head gear
def head_shell(bvh, rim_fn, gap, thick, n_az=40, n_el=12, smooth=6, center=HEAD_C, scale=(1, 1, 1)):
    """Dome over the head following the head surface; rim height per azimuth (0 = front/-Y)."""
    inner = np.zeros((n_el, n_az, 3))
    R = np.zeros((n_el, n_az))
    D = np.zeros((n_el, n_az, 3))
    az = np.linspace(0, 2 * math.pi, n_az, endpoint=False)
    for i, a in enumerate(az):
        dirh = Vector((math.sin(a), -math.cos(a), 0))
        rim_z = rim_fn(a)
        # elevation of the rim seen from the centre
        el0 = math.atan2(rim_z - center.z, 0.105)
        for j in range(n_el):
            t = j / (n_el - 1)
            el = el0 + (math.pi / 2 - 0.02 - el0) * (t ** 0.85)
            d = Vector((dirh.x * math.cos(el), dirh.y * math.cos(el), math.sin(el)))
            d = Vector((d.x * scale[0], d.y * scale[1], d.z * scale[2])).normalized()
            hit = bvh.ray_cast(center + d * 0.5, -d)
            r = (hit[0] - center).length if hit[0] is not None else 0.1
            R[j, i] = r
            D[j, i] = d
    Rs = gauss_smooth2d(R, iters=smooth, wrap_x=True)
    Rs = np.maximum(Rs, R) + gap
    c = np.array(center)
    inner = c + D * Rs[..., None]
    outer = c + D * (Rs + thick)[..., None]
    # set the rim row exactly on the rim height (vertical drop) for a clean edge
    for i, a in enumerate(az):
        rz = rim_fn(a)
        for arr in (inner, outer):
            arr[0, i, 2] = rz
    bm = bmesh.new()
    vi, vo = grid_solid(bm, inner, outer, closed_u=True)
    # close the pole (top) with a fan on both shells
    top_o = bm.verts.new(c + np.array([0, 0, 1.0]) * (Rs[-1].mean() + thick))
    top_i = bm.verts.new(c + np.array([0, 0, 1.0]) * (Rs[-1].mean()))
    n = len(az)
    # remove the cap wall faces created at the last row by grid_solid (they are degenerate rings) - rebuild
    for f in list(bm.faces):
        vs = set(f.verts)
        if vs <= set(vi[-1]) | set(vo[-1]) and len(vs & set(vi[-1])) == 2 and len(vs & set(vo[-1])) == 2:
            bm.faces.remove(f)
    for i in range(n):
        i2 = (i + 1) % n
        bm.faces.new((vo[-1][i], vo[-1][i2], top_o))
        bm.faces.new((vi[-1][i2], vi[-1][i], top_i))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, inner, outer


def helmet_rim(a):
    """Rim height (z) of a high-cut helmet by azimuth a (0 = front)."""
    d = abs(((a + math.pi) % (2 * math.pi)) - math.pi)  # 0..pi
    deg = math.degrees(d)
    pts = [(0, 1.752), (35, 1.750), (62, 1.742), (78, 1.738), (98, 1.736), (118, 1.712), (140, 1.682), (180, 1.668)]
    for k in range(len(pts) - 1):
        a0, z0 = pts[k]
        a1, z1 = pts[k + 1]
        if a0 <= deg <= a1:
            t = (deg - a0) / (a1 - a0)
            t = t * t * (3 - 2 * t)
            return z0 + (z1 - z0) * t
    return pts[-1][1]


def cap_rim(a):
    d = abs(((a + math.pi) % (2 * math.pi)) - math.pi)
    deg = math.degrees(d)
    pts = [(0, 1.742), (50, 1.735), (90, 1.712), (130, 1.690), (180, 1.680)]
    for k in range(len(pts) - 1):
        a0, z0 = pts[k]
        a1, z1 = pts[k + 1]
        if a0 <= deg <= a1:
            t = (deg - a0) / (a1 - a0)
            return z0 + (z1 - z0) * t
    return pts[-1][1]


def make_helmet(bvh, mats, name='G_Helmet'):
    bm, inner, outer = head_shell(bvh, helmet_rim, gap=0.016, thick=0.013, n_az=44, n_el=12, smooth=8)
    for f in bm.faces:
        f.material_index = 0
    # rails (both sides), NVG shroud, rear battery pouch, velcro patches
    c = HEAD_C

    def on_shell(az, el, extra=0.0):
        d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
        hit_r = None
        # approximate radius from outer grid by nearest azimuth/elevation sample
        n_az = outer.shape[1]
        i = int(round((az % (2 * math.pi)) / (2 * math.pi) * n_az)) % n_az
        col = outer[:, i, :]
        rs = np.linalg.norm(col - np.array(c), axis=1)
        els = np.arcsin(np.clip((col[:, 2] - c.z) / np.maximum(rs, 1e-6), -1, 1))
        r = float(np.interp(el, els, rs)) if els[0] < els[-1] else float(rs.mean())
        return c + d * (r + extra), d

    for s in (1, -1):
        # side rail: a curved bar along the side above the rim
        pts = []
        for k in range(7):
            az = s * math.radians(62 + k * 9.5)
            rz = helmet_rim(az) + 0.016
            el = math.atan2(rz - c.z, 0.12)
            p, d = on_shell(az, el, 0.004)
            pts.append((p, d))
        for k in range(len(pts) - 1):
            p0, d0 = pts[k]
            p1, d1 = pts[k + 1]
            mid = (p0 + p1) * 0.5
            tang = (p1 - p0).normalized()
            nrm = ((d0 + d1) * 0.5).normalized()
            up = nrm.cross(tang).normalized()
            bx = rbox_bm((p1 - p0).length + 0.004, 0.009, 0.018, bevel=0.002, seg=1)
            place_bm(bx, frame_matrix(mid + nrm * 0.004, tang, nrm, up))
            merge_into(bm, bx, 1)
    # NVG shroud at the front
    p, d = on_shell(0.0, math.atan2(1.772 - c.z, 0.12), 0.0)
    sh = rbox_bm(0.050, 0.020, 0.032, bevel=0.004)
    place_bm(sh, frame_matrix(p + d * 0.008, Vector((1, 0, 0)), d, Vector((1, 0, 0)).cross(d).normalized() * -1))
    merge_into(bm, sh, 1)
    # rear counterweight / battery pouch
    p, d = on_shell(math.pi, math.radians(18), 0.0)
    rb = rbox_bm(0.085, 0.030, 0.052, bevel=0.008)
    place_bm(rb, frame_matrix(p + d * 0.012, Vector((-1, 0, 0)), d, Vector((-1, 0, 0)).cross(d).normalized() * -1))
    merge_into(bm, rb, 2)
    # velcro patch on top (raised)
    p, d = on_shell(0.0, math.radians(62), 0.0)
    vp = rbox_bm(0.07, 0.004, 0.05, bevel=0.0015, seg=1)
    place_bm(vp, frame_matrix(p + d * 0.001, Vector((1, 0, 0)), d, Vector((1, 0, 0)).cross(d).normalized() * -1))
    merge_into(bm, vp, 3)
    ob = bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_cap(bvh, mats, name='G_Cap', backwards=False):
    bm, inner, outer = head_shell(bvh, cap_rim, gap=0.003, thick=0.005, n_az=36, n_el=10, smooth=4)
    for f in bm.faces:
        f.material_index = 0
    # brim
    c = HEAD_C
    n = 13
    rows = []
    for k in range(n):
        a = math.radians(-62 + 124 * k / (n - 1))
        if backwards:
            a += math.pi
        rz = cap_rim(a)
        dirh = Vector((math.sin(a), -math.cos(a), 0))
        # radius at rim from inner grid
        i = int(round((a % (2 * math.pi)) / (2 * math.pi) * inner.shape[1])) % inner.shape[1]
        r0 = math.hypot(outer[0, i, 0] - c.x, outer[0, i, 1] - c.y)
        L = 0.075 * math.cos(math.radians(-62 + 124 * k / (n - 1))) ** 0.6
        p0 = Vector((c.x, c.y, rz)) + dirh * (r0 - 0.004)
        p1 = Vector((c.x, c.y, rz - 0.012)) + dirh * (r0 + L)
        rows.append((p0, p1))
    inner_b = np.zeros((2, n, 3))
    outer_b = np.zeros((2, n, 3))
    for k, (p0, p1) in enumerate(rows):
        inner_b[0, k] = p0
        inner_b[1, k] = p1
        outer_b[0, k] = p0 + Vector((0, 0, 0.005))
        outer_b[1, k] = p1 + Vector((0, 0, 0.004))
    bb = bmesh.new()
    grid_solid(bb, inner_b, outer_b)
    merge_into(bm, bb, 1)
    # button on top
    p = c + Vector((0, 0, 1)) * (np.linalg.norm(outer[-1] - np.array(c), axis=1).mean())
    bt = cyl_bm(0.008, 0.006, seg=10)
    place_bm(bt, Matrix.Translation(p))
    merge_into(bm, bt, 0)
    ob = bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_headset(mats, name='G_Headset', band=True):
    bm = bmesh.new()
    c = HEAD_C
    for s in (1, -1):
        cup = cyl_bm(0.042, 0.036, seg=20, bevel=0.008)
        M = Matrix.Translation(Vector((s * 0.104, 0.014, 1.684))) @ Matrix.Rotation(math.radians(90), 4, 'Y')
        place_bm(cup, M)
        merge_into(bm, cup, 0)
        pad = cyl_bm(0.036, 0.014, seg=16, bevel=0.004)
        place_bm(pad, Matrix.Translation(Vector((s * 0.083, 0.014, 1.684))) @ Matrix.Rotation(math.radians(90), 4, 'Y'))
        merge_into(bm, pad, 1)
    if band:
        n = 18
        for k in range(n):
            a0 = math.pi * k / n
            a1 = math.pi * (k + 1) / n
            p0 = Vector((math.cos(a0) * 0.106, 0.02, 1.70 + math.sin(a0) * 0.135))
            p1 = Vector((math.cos(a1) * 0.106, 0.02, 1.70 + math.sin(a1) * 0.135))
            tang = (p1 - p0).normalized()
            out = ((p0 + p1) * 0.5 - Vector((0, 0.02, 1.70))).normalized()
            side = tang.cross(out).normalized()
            seg = rbox_bm((p1 - p0).length + 0.003, 0.03, 0.008, bevel=0.002, seg=1)
            place_bm(seg, frame_matrix((p0 + p1) * 0.5, tang, side, out))
            merge_into(bm, seg, 0)
    # mic boom (left side of the face)
    p0 = Vector((0.10, -0.012, 1.668))
    p1 = Vector((0.045, -0.102, 1.632))
    L = (p1 - p0).length
    boom = cyl_bm(0.0035, L, seg=8)
    d = (p1 - p0).normalized()
    q = Vector((0, 0, 1)).rotation_difference(d)
    place_bm(boom, Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4())
    merge_into(bm, boom, 0)
    mic = bmesh.new()
    bmesh.ops.create_uvsphere(mic, u_segments=10, v_segments=6, radius=0.011)
    place_bm(mic, Matrix.Translation(p1))
    merge_into(bm, mic, 1)
    ob = bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_glasses(mats, name='G_Glasses'):
    bm = bmesh.new()
    n = 15
    ax, ay = 0.086, 0.104
    cy = 0.0
    zc = 1.700
    inner = np.zeros((2, n, 3))
    outer = np.zeros((2, n, 3))
    for k in range(n):
        a = math.radians(-72 + 144 * k / (n - 1))
        x = math.sin(a) * ax
        y = cy - math.cos(a) * ay
        h0 = 0.020 - 0.006 * abs(math.sin(a))
        h1 = 0.022 - 0.008 * abs(math.sin(a)) ** 2
        inner[0, k] = (x, y, zc - h0)
        inner[1, k] = (x, y, zc + h1)
        nx_, ny_ = math.sin(a), -math.cos(a)
        outer[0, k] = (x + nx_ * 0.003, y + ny_ * 0.003, zc - h0)
        outer[1, k] = (x + nx_ * 0.003, y + ny_ * 0.003, zc + h1)
    grid_solid(bm, inner, outer)
    for f in bm.faces:
        f.material_index = 0
    # frame top bar
    for k in range(n - 1):
        p0 = Vector(outer[1, k]) + Vector((0, 0, 0.002))
        p1 = Vector(outer[1, k + 1]) + Vector((0, 0, 0.002))
        t = (p1 - p0).normalized()
        o = Vector((t.y, -t.x, 0)).normalized() * -1
        seg = rbox_bm((p1 - p0).length + 0.002, 0.006, 0.006, bevel=0.0015, seg=1)
        place_bm(seg, frame_matrix((p0 + p1) * 0.5, t, o, Vector((0, 0, 1))))
        merge_into(bm, seg, 1)
    # temples
    for s in (1, -1):
        a = math.radians(72) * s
        p0 = Vector((math.sin(a) * ax, cy - math.cos(a) * ay, zc + 0.012))
        p1 = Vector((s * 0.093, 0.045, zc + 0.004))
        L = (p1 - p0).length
        tb = rbox_bm(0.004, L, 0.008, bevel=0.0015, seg=1)
        d = (p1 - p0).normalized()
        xa = d.cross(Vector((0, 0, 1))).normalized()
        place_bm(tb, frame_matrix((p0 + p1) * 0.5, xa, d, xa.cross(d)))
        merge_into(bm, tb, 1)
    ob = bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_head_cover(body, region_fn, name, mat, inflate=0.0035, smooth_iters=3, hole_fn=None, noise=0.0, seed=3, min_gap=0.0):
    """Copies body faces selected by region_fn(centroid) into a shell (balaclava, scarf).
    Keeps the body's vertex groups (skin weights)."""
    ob = body.copy()
    ob.data = body.data.copy()
    ob.name = name
    ob.data.name = name
    bpy.context.scene.collection.objects.link(ob)
    for m in list(ob.modifiers):
        if m.type != 'ARMATURE':
            ob.modifiers.remove(m)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    dele = [f for f in bm.faces if not region_fn(f.calc_center_median())]
    if hole_fn:
        dele += [f for f in bm.faces if hole_fn(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=list(set(dele)), context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.normal_update()
    rng = np.random.default_rng(seed)
    for _ in range(smooth_iters):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:
        extra = inflate + (rng.normal(0, noise) if noise > 0 else 0.0)
        v.co += v.normal * extra
    if min_gap > 0:
        # smoothing pulls the shell inside convex features (nose, lips, chin): keep a minimum clearance
        bmb = bmesh.new()
        bmb.from_mesh(body.data)
        bmb.normal_update()
        tree = BVHTree.FromBMesh(bmb)
        for _ in range(2):
            for v in bm.verts:
                loc, nrm, fi, dist = tree.find_nearest(v.co, 0.05)
                if loc is None:
                    continue
                d = (v.co - loc).dot(nrm)
                if d < min_gap:
                    v.co = loc + nrm * min_gap
            # relax the pushed shell a little (boundary fixed)
            bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.25,
                                  use_axis_x=True, use_axis_y=True, use_axis_z=True)
        for v in bm.verts:
            loc, nrm, fi, dist = tree.find_nearest(v.co, 0.05)
            if loc is not None and (v.co - loc).dot(nrm) < min_gap * 0.8:
                v.co = loc + nrm * min_gap * 0.8
        bmb.free()
        bm.normal_update()
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    bm.to_mesh(ob.data)
    bm.free()
    return ob


# ----------------------------------------------------------------------------- skin weights
def set_rigid_weights(ob, bone):
    ob.vertex_groups.clear()
    vg = ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')


def transfer_weights(ob, body, bvh_body_obj=None, rigidity=0.0, max_dist=0.3):
    """Nearest-surface barycentric weight transfer from the (deformed-rest) body.
    rigidity in [0,1]: blends every vertex toward the piece's average weights (stiffer gear)."""
    me = body.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    names = [vg.name for vg in body.vertex_groups]
    nb = len(names)
    Wb = np.zeros((len(me.vertices), nb), dtype=np.float32)
    for v in me.vertices:
        for g in v.groups:
            Wb[v.index, g.group] = g.weight
    out = np.zeros((len(ob.data.vertices), nb), dtype=np.float32)
    mw = ob.matrix_world
    for v in ob.data.vertices:
        p = mw @ v.co
        loc, nrm, fi, dist = bvh.find_nearest(p, max_dist)
        if fi is None:
            continue
        f = bm.faces[fi]
        vs = [x.co for x in f.verts]
        if len(vs) == 3:
            from mathutils.geometry import barycentric_transform
            # barycentric weights via areas
            a, b, c = vs
            v0, v1, v2 = b - a, c - a, loc - a
            d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
            d20, d21 = v2.dot(v0), v2.dot(v1)
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-12:
                bw = (1 / 3, 1 / 3, 1 / 3)
            else:
                vv = (d11 * d20 - d01 * d21) / den
                ww = (d00 * d21 - d01 * d20) / den
                bw = (1 - vv - ww, vv, ww)
            for k, vert in enumerate(f.verts):
                out[v.index] += Wb[vert.index] * max(0.0, bw[k])
        else:
            for vert in f.verts:
                out[v.index] += Wb[vert.index] / len(f.verts)
    bm.free()
    if rigidity > 0:
        # average per connected island (each pouch / pad stays rigid on its own)
        isl = islands(ob.data)
        for ids in isl:
            avg = out[ids].mean(axis=0, keepdims=True)
            out[ids] = out[ids] * (1 - rigidity) + avg * rigidity
    # normalise, keep 4 largest
    ob.vertex_groups.clear()
    vgs = [ob.vertex_groups.new(name=n) for n in names]
    for i in range(out.shape[0]):
        row = out[i]
        idx = np.argsort(row)[::-1][:4]
        tot = row[idx].sum()
        if tot <= 1e-6:
            continue
        for k in idx:
            w = row[k] / tot
            if w > 0.01:
                vgs[k].add([i], float(w), 'REPLACE')
    # drop empty groups (by name: removing a group re-indexes the following ones)
    used = set()
    for v in ob.data.vertices:
        for g in v.groups:
            used.add(g.group)
    unused = [vg.name for vg in ob.vertex_groups if vg.index not in used]
    for n in unused:
        ob.vertex_groups.remove(ob.vertex_groups[n])


def islands(me):
    parent = list(range(len(me.vertices)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for p in me.polygons:
        vs = p.vertices
        r0 = find(vs[0])
        for v in vs[1:]:
            r = find(v)
            if r != r0:
                parent[r] = r0
    groups = {}
    for i in range(len(me.vertices)):
        groups.setdefault(find(i), []).append(i)
    return [np.array(g) for g in groups.values()]


def weights_by_height(ob, spec):
    """spec: list of (bone, z_center) -> linear blend by z between consecutive entries."""
    ob.vertex_groups.clear()
    vgs = {b: ob.vertex_groups.new(name=b) for b, _ in spec}
    zs = [z for _, z in spec]
    for v in ob.data.vertices:
        z = (ob.matrix_world @ v.co).z
        if z <= zs[0]:
            vgs[spec[0][0]].add([v.index], 1.0, 'REPLACE')
            continue
        if z >= zs[-1]:
            vgs[spec[-1][0]].add([v.index], 1.0, 'REPLACE')
            continue
        for k in range(len(zs) - 1):
            if zs[k] <= z <= zs[k + 1]:
                t = (z - zs[k]) / (zs[k + 1] - zs[k])
                t = t * t * (3 - 2 * t)
                vgs[spec[k][0]].add([v.index], 1 - t, 'ADD')
                vgs[spec[k + 1][0]].add([v.index], t, 'ADD')
                break


def bind_to_armature(ob, arm):
    ob.parent = arm
    ob.matrix_parent_inverse = arm.matrix_world.inverted()
    arms = [m for m in ob.modifiers if m.type == 'ARMATURE']
    if not arms:
        arms = [ob.modifiers.new('Armature', 'ARMATURE')]
    for m in arms:  # imported pieces keep a modifier pointing at their (deleted) source armature
        m.object = arm
    for m in arms[1:]:
        ob.modifiers.remove(m)
