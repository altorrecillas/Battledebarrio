# Battle de Barrio - equipo del soldado realista (portaplacas, cinturón, pernera, rodilleras, casco, gorra,
# cascos de radio, gafas, braga de cuello, pasamontañas...) ajustado al cuerpo MakeHuman y al uniforme.
# Reutiliza las primitivas de soldier_gear.py; las posiciones salen de los puntos de referencia del cuerpo
# nuevo (ojos, orejas, cuello, cintura, rodillas), no de coordenadas fijas.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import soldier_gear as SG
import char_lib as CL


class Marks:
    """Puntos de referencia del cuerpo nuevo (coordenadas Blender)."""

    def __init__(self, D, sk, heads):
        e = np.concatenate([D.faces[f]['prox']['Eyes']['pos'] for f in D.faces])
        self.eye_z = float(e[:, 2].mean())
        self.eye_y = float(e[:, 1].mean())
        self.eye_x = float(np.abs(e[:, 0]).mean())
        H = np.concatenate([CL.get_co(h) for h in heads])
        band = H[np.abs(H[:, 2] - self.eye_z) < 0.012]
        self.head_back_y = float(band[:, 1].max())
        fr = H[np.abs(H[:, 2] - (self.eye_z + 0.03)) < 0.008]
        self.forehead_y = float(fr[:, 1].min())
        self.head_c = Vector((0.0, 0.5 * (self.forehead_y + self.head_back_y) + 0.004, self.eye_z + 0.006))
        self.crown_z = float(H[:, 2].max())
        ear = H[(np.abs(H[:, 0]) > np.abs(H[:, 0]).max() - 0.02) & (np.abs(H[:, 2] - self.eye_z) < 0.04)]
        self.ear_x = float(np.abs(ear[:, 0]).max())
        self.ear_y = float(ear[:, 1].mean())
        self.ear_z = float(ear[:, 2].mean())
        self.neck_a = Vector(D.J['neck_01'][0])
        self.neck_b = Vector(D.J['Head'][0])
        self.waist_z = sk.waist_z
        self.pelvis = Vector(sk.pelvis)
        self.knee = {s: Vector(sk.leg[s][1]) for s in ('l', 'r')}
        self.hip = {s: Vector(sk.leg[s][0]) for s in ('l', 'r')}
        self.shoulder = {s: Vector(sk.arm[s][0]) for s in ('l', 'r')}
        self.elbow = {s: Vector(sk.arm[s][1]) for s in ('l', 'r')}
        self.dz = self.eye_z - 1.700           # desplazamiento respecto al cuerpo antiguo (ojos a 1.700)

    def hz(self, z_old):
        """Altura de cabeza del generador antiguo → cuerpo nuevo (relativa a los ojos)."""
        return z_old + self.dz


def bvh_of(objs, keep_regions=None):
    """BVH de varias mallas; keep_regions: solo caras con ese atributo 'region' (p. ej. tronco sin brazos)."""
    bm = bmesh.new()
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        if keep_regions is not None and 'region' in me.attributes:
            r = np.zeros(len(me.polygons), dtype=np.int32)
            me.attributes['region'].data.foreach_get('value', r)
            tmp = bmesh.new()
            tmp.from_mesh(me)
            tmp.faces.ensure_lookup_table()
            kill = [f for f in tmp.faces if r[f.index] not in keep_regions]
            bmesh.ops.delete(tmp, geom=kill, context='FACES')
            tmp.to_mesh(me)
            tmp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    return BVHTree.FromBMesh(bm), bm


def ray_far(bvh, origin, d, maxd=0.2):
    """Último impacto a lo largo del rayo (desde dentro): atraviesa cavidades (boca) hasta la piel exterior."""
    o = Vector(origin)
    last = None
    travelled = 0.0
    for _ in range(8):
        hit = bvh.ray_cast(o, d, maxd - travelled)
        if hit[0] is None:
            break
        last = hit[0]
        step = (hit[0] - o).length + 1e-4
        travelled += step
        o = hit[0] + d * 1e-4
        if travelled >= maxd:
            break
    return last


def _interp_deg(pts, a):
    d = abs(((a + math.pi) % (2 * math.pi)) - math.pi)
    deg = math.degrees(d)
    for k in range(len(pts) - 1):
        a0, z0 = pts[k]
        a1, z1 = pts[k + 1]
        if a0 <= deg <= a1:
            t = (deg - a0) / (a1 - a0)
            t = t * t * (3 - 2 * t)
            return z0 + (z1 - z0) * t
    return pts[-1][1]


# ------------------------------------------------------------------ cabeza
def make_helmet(L, bvh, mats, name='G_Helmet'):
    c = L.head_c
    ez = L.eye_z
    rim = lambda a: _interp_deg([(0, ez + 0.050), (35, ez + 0.049), (62, ez + 0.042), (78, ez + 0.037), (98, ez + 0.034),
                                 (118, ez + 0.012), (140, ez - 0.016), (180, ez - 0.028)], a)
    bm, inner, outer = SG.head_shell(bvh, rim, gap=0.017, thick=0.012, n_az=44, n_el=12, smooth=8, center=c)
    for f in bm.faces:
        f.material_index = 0

    def on_shell(az, el, extra=0.0):
        d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
        n_az = outer.shape[1]
        i = int(round((az % (2 * math.pi)) / (2 * math.pi) * n_az)) % n_az
        col = outer[:, i, :]
        rs = np.linalg.norm(col - np.array(c), axis=1)
        els = np.arcsin(np.clip((col[:, 2] - c.z) / np.maximum(rs, 1e-6), -1, 1))
        r = float(np.interp(el, els, rs)) if els[0] < els[-1] else float(rs.mean())
        return c + d * (r + extra), d

    for s in (1, -1):
        pts = []
        for k in range(7):
            az = s * math.radians(62 + k * 9.5)
            rz = rim(az) + 0.016
            el = math.atan2(rz - c.z, 0.12)
            pts.append(on_shell(az, el, 0.004))
        for k in range(len(pts) - 1):
            p0, d0 = pts[k]
            p1, d1 = pts[k + 1]
            mid = (p0 + p1) * 0.5
            tang = (p1 - p0).normalized()
            nrm = ((d0 + d1) * 0.5).normalized()
            up = nrm.cross(tang).normalized()
            bx = SG.rbox_bm((p1 - p0).length + 0.004, 0.009, 0.018, bevel=0.002, seg=1)
            SG.place_bm(bx, SG.frame_matrix(mid + nrm * 0.004, tang, nrm, up))
            SG.merge_into(bm, bx, 1)
    p, d = on_shell(0.0, math.atan2(ez + 0.072 - c.z, 0.12), 0.0)
    sh = SG.rbox_bm(0.050, 0.020, 0.032, bevel=0.004)
    SG.place_bm(sh, SG.frame_matrix(p + d * 0.008, Vector((1, 0, 0)), d, Vector((1, 0, 0)).cross(d).normalized() * -1))
    SG.merge_into(bm, sh, 1)
    p, d = on_shell(math.pi, math.radians(18), 0.0)
    rb = SG.rbox_bm(0.085, 0.030, 0.052, bevel=0.008)
    SG.place_bm(rb, SG.frame_matrix(p + d * 0.012, Vector((-1, 0, 0)), d, Vector((-1, 0, 0)).cross(d).normalized() * -1))
    SG.merge_into(bm, rb, 2)
    p, d = on_shell(0.0, math.radians(62), 0.0)
    vp = SG.rbox_bm(0.07, 0.004, 0.05, bevel=0.0015, seg=1)
    SG.place_bm(vp, SG.frame_matrix(p + d * 0.001, Vector((1, 0, 0)), d, Vector((1, 0, 0)).cross(d).normalized() * -1))
    SG.merge_into(bm, vp, 3)
    ob = SG.bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_cap(L, bvh, mats, name='G_Cap'):
    c = L.head_c
    ez = L.eye_z
    rim = lambda a: _interp_deg([(0, ez + 0.044), (50, ez + 0.037), (90, ez + 0.016), (130, ez - 0.006), (180, ez - 0.016)], a)
    bm, inner, outer = SG.head_shell(bvh, rim, gap=0.004, thick=0.005, n_az=36, n_el=10, smooth=4, center=c)
    for f in bm.faces:
        f.material_index = 0
    n = 15
    rows = []
    for k in range(n):
        t = math.sin(math.pi / 2 * (-1 + 2 * k / (n - 1)))  # más filas cerca de los extremos, donde el contorno gira
        a = math.radians(62 * t)
        rz = rim(a)
        dirh = Vector((math.sin(a), -math.cos(a), 0))
        i = int(round((a % (2 * math.pi)) / (2 * math.pi) * inner.shape[1])) % inner.shape[1]
        r0 = math.hypot(outer[0, i, 0] - c.x, outer[0, i, 1] - c.y)
        # visera de gorra: contorno elíptico (7 cm al frente, nada en los extremos) y curvada hacia abajo en los lados.
        # Sale hacia delante (-Y), no en radial: en radial los lados se abrían como el ala de un sombrero de pescador.
        Lb = 0.004 + 0.068 * max(0.0, 1 - t * t) ** 0.5
        droop = (0.008 + 0.014 * t * t) * (Lb / 0.072)
        p0 = Vector((c.x, c.y, rz)) + dirh * (r0 - 0.004)
        p1 = Vector((c.x, c.y, rz - droop)) + dirh * (r0 + 0.002) + Vector((0, -1, 0)) * Lb
        rows.append((p0, p1))
    inner_b = np.zeros((2, n, 3))
    outer_b = np.zeros((2, n, 3))
    for k, (p0, p1) in enumerate(rows):
        inner_b[0, k] = p0
        inner_b[1, k] = p1
        outer_b[0, k] = p0 + Vector((0, 0, 0.004))
        outer_b[1, k] = p1 + Vector((0, 0, 0.0035))
    bb = bmesh.new()
    SG.grid_solid(bb, inner_b, outer_b)
    SG.merge_into(bm, bb, 1)
    p = c + Vector((0, 0, 1)) * (np.linalg.norm(outer[-1] - np.array(c), axis=1).mean())
    bt = SG.cyl_bm(0.008, 0.006, seg=10)
    SG.place_bm(bt, Matrix.Translation(p))
    SG.merge_into(bm, bt, 0)
    ob = SG.bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_headset(L, mats, name='G_Headset', band=True):
    bm = bmesh.new()
    c = L.head_c
    ex = L.ear_x + 0.004
    ey, ez = L.ear_y, L.ear_z
    for s in (1, -1):
        cup = SG.cyl_bm(0.042, 0.036, seg=20, bevel=0.008)
        SG.place_bm(cup, Matrix.Translation(Vector((s * (ex + 0.028), ey, ez))) @ Matrix.Rotation(math.radians(90), 4, 'Y'))
        SG.merge_into(bm, cup, 0)
        pad = SG.cyl_bm(0.036, 0.014, seg=16, bevel=0.004)
        SG.place_bm(pad, Matrix.Translation(Vector((s * (ex + 0.006), ey, ez))) @ Matrix.Rotation(math.radians(90), 4, 'Y'))
        SG.merge_into(bm, pad, 1)
    if band:
        n = 18
        ax_ = ex + 0.03
        az_ = (L.crown_z + 0.012) - (ez + 0.016)
        cz = ez + 0.016
        for k in range(n):
            a0 = math.pi * k / n
            a1 = math.pi * (k + 1) / n
            p0 = Vector((math.cos(a0) * ax_, ey + 0.006, cz + math.sin(a0) * az_))
            p1 = Vector((math.cos(a1) * ax_, ey + 0.006, cz + math.sin(a1) * az_))
            tang = (p1 - p0).normalized()
            out = ((p0 + p1) * 0.5 - Vector((0, ey + 0.006, cz))).normalized()
            side = tang.cross(out).normalized()
            seg = SG.rbox_bm((p1 - p0).length + 0.003, 0.03, 0.008, bevel=0.002, seg=1)
            SG.place_bm(seg, SG.frame_matrix((p0 + p1) * 0.5, tang, side, out))
            SG.merge_into(bm, seg, 0)
    # micro (lado izquierdo de la cara)
    p0 = Vector((ex + 0.012, ey - 0.026, ez - 0.016))
    p1 = Vector((0.045, L.eye_y - 0.005, L.eye_z - 0.068))
    Lm = (p1 - p0).length
    boom = SG.cyl_bm(0.0035, Lm, seg=8)
    d = (p1 - p0).normalized()
    q = Vector((0, 0, 1)).rotation_difference(d)
    SG.place_bm(boom, Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4())
    SG.merge_into(bm, boom, 0)
    mic = bmesh.new()
    bmesh.ops.create_uvsphere(mic, u_segments=10, v_segments=6, radius=0.011)
    SG.place_bm(mic, Matrix.Translation(p1))
    SG.merge_into(bm, mic, 1)
    ob = SG.bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_glasses(L, bvh, mats, name='G_Glasses'):
    """Gafas balísticas envolventes: arco de lente a 13 mm de la cara más saliente de las seis."""
    bm = bmesh.new()
    n = 15
    zc = L.eye_z + 0.004
    cy = L.head_c.y
    rr = []
    angs = [math.radians(-64 + 128 * k / (n - 1)) for k in range(n)]
    for a in angs:
        d = Vector((math.sin(a), -math.cos(a), 0.0))
        best = 0.0
        for dz in (-0.004, 0.0, 0.006, 0.012):
            o = Vector((0.0, cy, zc + dz))
            hit = bvh.ray_cast(o + d * 0.3, -d)
            if hit[0] is not None:
                best = max(best, (hit[0] - o).length)
        rr.append(best)
    rr = np.array(rr)
    # la nariz no cuenta (las gafas apoyan en el puente): se interpola sobre el sector central
    ang = np.degrees(np.array(angs))
    nose = np.abs(ang) < 17
    rr[nose] = np.interp(ang[nose], ang[~nose], rr[~nose])
    for _ in range(3):
        rr[1:-1] = np.maximum(rr[1:-1], 0.5 * (rr[:-2] + rr[2:]))
    rr = rr + 0.008
    inner = np.zeros((2, n, 3))
    outer = np.zeros((2, n, 3))
    for k, a in enumerate(angs):
        x = math.sin(a) * rr[k]
        y = cy - math.cos(a) * rr[k]
        ad = abs(math.degrees(a))
        h0 = 0.007 + 0.015 * min(1.0, ad / 16.0) ** 1.5 - 0.008 * max(0.0, (ad - 40) / 24.0)    # hueco de la nariz
        h1 = 0.017 - 0.004 * max(0.0, (ad - 30) / 34.0) - 0.002 * max(0.0, 1 - ad / 10.0)
        inner[0, k] = (x, y, zc - h0)
        inner[1, k] = (x, y, zc + h1)
        nx_, ny_ = math.sin(a), -math.cos(a)
        outer[0, k] = (x + nx_ * 0.003, y + ny_ * 0.003, zc - h0)
        outer[1, k] = (x + nx_ * 0.003, y + ny_ * 0.003, zc + h1)
    SG.grid_solid(bm, inner, outer)
    for f in bm.faces:
        f.material_index = 0
    for k in range(n - 1):
        p0 = Vector(outer[1, k]) + Vector((0, 0, 0.002))
        p1 = Vector(outer[1, k + 1]) + Vector((0, 0, 0.002))
        t = (p1 - p0).normalized()
        o = Vector((t.y, -t.x, 0)).normalized() * -1
        seg = SG.rbox_bm((p1 - p0).length + 0.002, 0.006, 0.006, bevel=0.0015, seg=1)
        SG.place_bm(seg, SG.frame_matrix((p0 + p1) * 0.5, t, o, Vector((0, 0, 1))))
        SG.merge_into(bm, seg, 1)
    for s, k in ((1, n - 1), (-1, 0)):
        p0 = Vector(outer[1, k]) + Vector((0, 0, -0.006))
        p1 = Vector((s * (L.ear_x + 0.002), L.ear_y - 0.005, zc + 0.002))
        Lt = (p1 - p0).length
        tb = SG.rbox_bm(0.004, Lt, 0.008, bevel=0.0015, seg=1)
        d = (p1 - p0).normalized()
        xa = d.cross(Vector((0, 0, 1))).normalized()
        SG.place_bm(tb, SG.frame_matrix((p0 + p1) * 0.5, xa, d, xa.cross(d)))
        SG.merge_into(bm, tb, 1)
    ob = SG.bm_to_obj(name, bm, None)
    for m in mats:
        ob.data.materials.append(m)
    return ob


def make_gaiter(L, bvh, mat, name='G_Gaiter', up=True, n_ang=64, n_z=18, seed=5, floor_bvh=None):
    """Braga de cuello: tubo alrededor del cuello; `up` = subida sobre la nariz."""
    rng = np.random.default_rng(seed)
    angs = np.linspace(0, 2 * math.pi, n_ang, endpoint=False)
    ez = L.eye_z
    na, nb = L.neck_a, L.neck_b
    z_bot = na.z - 0.025

    def top_z(a):
        f = 0.5 + 0.5 * math.cos(a)
        if up:
            return ez - 0.098 + 0.074 * f ** 2.2
        return ez - 0.125 + 0.02 * f

    def center(z):
        t = min(1.0, max(0.0, (z - na.z) / max(1e-6, (nb.z - na.z))))
        y = na.y + (nb.y - na.y) * t
        return Vector((0.0, y + 0.012, z))

    T = np.linspace(0, 1, n_z)
    Z = np.zeros((n_z, n_ang))
    R = np.zeros((n_z, n_ang))
    Dd = np.zeros((n_z, n_ang, 3))
    C = np.zeros((n_z, n_ang, 3))
    zlim = ez - 0.15
    for i, a in enumerate(angs):
        d = Vector((math.sin(a), -math.cos(a), 0.0))
        zt = top_z(a)
        for j, t in enumerate(T):
            z = z_bot + (zt - z_bot) * t
            c = center(z)
            hp = ray_far(bvh, c, d, 0.17)
            r = (hp - c).length if hp is not None else 0.0
            if floor_bvh is not None:
                hf = ray_far(floor_bvh, c, d, 0.17)
                if hf is not None:
                    r = max(r, (hf - c).length)
            if r <= 0.0:
                r = 0.07
            Z[j, i], R[j, i] = z, r
            Dd[j, i] = d
            C[j, i] = c
    R_raw = SG.gauss_smooth2d(R.copy(), iters=2, wrap_x=True)
    for i in range(n_ang):
        zs, rs = Z[:, i], R[:, i].copy()
        out = rs.copy()
        for j in range(n_z):
            for k in range(j + 1, n_z):
                for m in range(j + 1, k):
                    t = (zs[m] - zs[j]) / max(1e-9, zs[k] - zs[j])
                    out[m] = max(out[m], rs[j] * (1 - t) + rs[k] * t)
        if not up:
            for j in range(n_z):
                w = min(1.0, max(0.0, (zs[j] - (ez - 0.155)) / 0.05))
                w = w * w * (3 - 2 * w)
                out[j] = (R_raw[j, i] + 0.006) * (1 - w) + out[j] * w
        R[:, i] = out
    # la tela salva las concavidades del contorno (nariz → mejillas): envolvente convexa por anillo
    import hs_outfit as HO
    for j in range(n_z):
        R[j] = np.maximum(R[j], HO.support_env(angs, R[j], angs, spread=math.pi * 0.45))
    Rs = SG.gauss_smooth2d(R, iters=2, wrap_x=True)
    R = np.maximum(R, Rs)
    fold = np.zeros_like(R)
    ph = rng.uniform(0, 2 * math.pi, 3)
    for j, t in enumerate(T):
        bunch = (1 - t) ** 2
        for i, a in enumerate(angs):
            fold[j, i] = (0.006 * bunch * (0.6 + 0.4 * math.sin(7 * a + ph[0] + 9 * t)) +
                          0.0025 * math.sin(11 * a + ph[1] + 4 * t) * (0.4 + 0.6 * bunch) +
                          0.0015 * math.sin(5 * a + ph[2]))
    fold = SG.gauss_smooth2d(fold, iters=1, wrap_x=True)
    gap = 0.008 + (0.007 if up else 0.016) * (1 - T)[:, None] ** 2
    Rin = R + gap + fold
    th = 0.006
    inner = C + Dd * Rin[..., None]
    outer = C + Dd * (Rin + th)[..., None]
    bm = bmesh.new()
    SG.grid_solid(bm, inner, outer, closed_u=True)
    return SG.bm_to_obj(name, bm, mat)


def make_balaclava(L, head, mat, name='G_Balaclava', n_az=76, n_el=46):
    """Pasamontañas de punto como tela tensa sobre la cabeza: superficie estrellada desde el centro del
    cráneo (último impacto exterior de cada rayo), suavizada con un máximo envolvente (la tela salva boca,
    surcos y aletas de la nariz), abertura ovalada para los ojos y borde inferior dentro del cuello."""
    ez, ey = L.eye_z, L.eye_y
    na = L.neck_a
    c0 = Vector((0.0, L.head_c[1] + 0.012, ez - 0.012))
    # el último impacto de cada rayo ya es la piel exterior (boca y cuencas quedan dentro)
    ext = bmesh.new()
    ext.from_mesh(head.data)
    tree = BVHTree.FromBMesh(ext)
    ext.free()
    az = np.linspace(-math.pi, math.pi, n_az, endpoint=False)          # 0 = delante (-Y)
    el = np.radians(np.linspace(-72, 88, n_el))
    R = np.zeros((n_el, n_az))
    for j, e in enumerate(el):
        for i, a in enumerate(az):
            d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
            hp = ray_far(tree, c0, d, 0.2)
            R[j, i] = (hp - c0).length if hp is not None else np.nan
    # filas sin impacto (debajo de la cabeza): continuar la última fila válida
    for j in range(n_el - 2, -1, -1):
        bad = np.isnan(R[j])
        R[j, bad] = R[j + 1, bad]
    R = np.nan_to_num(R, nan=np.nanmean(R))
    # tela: envolvente suave (sin entrar en concavidades) + holgura del punto
    for _ in range(5):
        Rs = SG.gauss_smooth2d(R, iters=2, wrap_x=True)
        R = np.maximum(R, Rs)
    R = SG.gauss_smooth2d(R, iters=1, wrap_x=True) + 0.0045
    bm = bmesh.new()
    vv = []
    for j, e in enumerate(el):
        row = []
        for i, a in enumerate(az):
            d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
            row.append(bm.verts.new(c0 + d * float(R[j, i])))
        vv.append(row)
    top = bm.verts.new(c0 + Vector((0, 0, float(R[-1].mean()))))
    for j in range(n_el - 1):
        for i in range(n_az):
            i2 = (i + 1) % n_az
            bm.faces.new((vv[j][i], vv[j][i2], vv[j + 1][i2], vv[j + 1][i]))
    for i in range(n_az):
        bm.faces.new((vv[-1][i], vv[-1][(i + 1) % n_az], top))
    bm.normal_update()

    def hole(c):
        return c.y < ey + 0.04 and ((c.x / 0.071) ** 2 + ((c.z - (ez + 0.003)) / 0.03) ** 2) < 1.0

    def below_collar(c):
        yb = 0.5 + 0.5 * math.cos(math.atan2(c.x, -(c.y - na.y)))      # 1 delante, 0 detrás
        return c.z < na.z + 0.012 - 0.018 * yb + 0.015 * (1 - yb)
    dele = [f for f in bm.faces if hole(f.calc_center_median()) or below_collar(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=dele, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    # borde de los ojos: relajado a lo largo del borde y metido hacia la piel (dobladillo)
    for _ in range(10):
        newp = {}
        for v in bm.verts:
            if not v.is_boundary or v.co.z < ez - 0.06:
                continue
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2:
                newp[v] = v.co * 0.4 + (nb[0].co + nb[1].co) * 0.3
        for v, p in newp.items():
            v.co = p
    for v in bm.verts:
        if v.is_boundary and v.co.z > ez - 0.06:
            loc, nrm, fi, dist = tree.find_nearest(v.co, 0.05)
            if loc is not None:
                v.co = v.co.lerp(loc + nrm * 0.0025, 0.6)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    CL.link(ob)
    me.materials.append(mat)
    return ob


def build(D, sk, L, outfit, heads, M, balaclava_head):
    """Crea todas las piezas G_*. outfit: malla del uniforme (para apoyar el equipo encima)."""
    pieces = {}
    import hs_fields as HF
    bvh, bmb = bvh_of([outfit])
    tbvh, tbm = bvh_of([outfit], keep_regions=(HF.R_SHIRT, HF.R_PANTS))   # tronco y piernas, sin brazos
    hbvh, hbm = bvh_of(heads)
    wz = L.waist_z
    # ---- portaplacas: paneles delantero / trasero con bolsillos
    chest_top = L.neck_a.z - 0.075
    front = SG.Panel(bvh, -1, 0.0, 0.158, wz + 0.03, chest_top, gap=0.010, thick=0.036)
    back = SG.Panel(bvh, +1, 0.0, 0.165, wz + 0.02, chest_top + 0.006, gap=0.010, thick=0.032)
    fbm = bmesh.new()
    SG.grid_solid(fbm, front.inner, front.outer)
    for u in (0.2, 0.5, 0.8):
        # portacargadores de tela con relleno y tapa con solape (los cargadores quedan dentro)
        SG.pouch_on(front, u, 0.04, 0.082, 0.135, 0.045, flap=True, padded=True, drop=0.36, dst=fbm)
    SG.pouch_on(front, 0.5, 0.46, 0.20, 0.105, 0.03, flap=True, padded=True, drop=0.42, dst=fbm)
    pieces['G_PlateFront'] = SG.bm_to_obj('G_PlateFront', fbm, None)
    for m in (M['gear'], M['poly']):
        pieces['G_PlateFront'].data.materials.append(m)
    bbm = bmesh.new()
    SG.grid_solid(bbm, back.inner, back.outer)
    SG.pouch_on(back, 0.5, 0.20, 0.20, 0.22, 0.035, flap=False, padded=True, dst=bbm)
    pieces['G_PlateBack'] = SG.bm_to_obj('G_PlateBack', bbm, None)
    for m in (M['gear'], M['poly']):
        pieces['G_PlateBack'].data.materials.append(m)
    # faja lateral (cummerbund)
    cfn = lambda z: (Vector((0.0, 0.0, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    pieces['G_Cummerbund'] = SG.band('G_Cummerbund', tbvh, cfn, [wz + 0.04, wz + 0.09, wz + 0.14, wz + 0.185], M['gear'],
                                     n_ang=32, gap=0.006, thick=0.012)
    # hombreras
    sbm = bmesh.new()
    for s in (1, -1):
        C = Vector((s * 0.112, -0.02, chest_top - 0.06))
        n_phi = 14
        inner = np.zeros((n_phi, 2, 3))
        outer = np.zeros((n_phi, 2, 3))
        for k in range(n_phi):
            phi = math.radians(-96 + 192 * k / (n_phi - 1))
            o = Vector((0, math.sin(phi), math.cos(phi)))
            for w, dx in enumerate((-0.032, 0.032)):
                c2 = C + Vector((dx, 0, 0))
                hit = bvh.ray_cast(c2 + o * 0.5, -o)
                p = hit[0] if hit[0] is not None else c2 + o * 0.12
                inner[k, w] = p + o * 0.006
                outer[k, w] = p + o * 0.020
        SG.grid_solid(sbm, inner, outer)
    pieces['G_Straps'] = SG.bm_to_obj('G_Straps', sbm, M['gear'])
    # cinturón + hebilla + bolsas
    blt = bmesh.new()
    bfn = lambda z: (Vector((0.0, 0.0, z)), Vector((0, 0, 1)), Vector((0, -1, 0)))
    inner, outer, closed = SG.ring_shell(tbvh, bfn, [wz - 0.032, wz - 0.002, wz + 0.03], n_ang=36, gap=0.006, thick=0.014)
    SG.grid_solid(blt, inner, outer, closed_u=True)
    buckle = SG.rbox_bm(0.06, 0.012, 0.045, bevel=0.003)
    hit = bvh.ray_cast(Vector((0, -0.6, wz - 0.001)), Vector((0, 1, 0)))
    yb = hit[0].y - 0.024 if hit[0] else -0.15
    SG.place_bm(buckle, Matrix.Translation(Vector((0, yb, wz - 0.001))))
    SG.merge_into(blt, buckle, 1)
    for (xx, w, h, d, rz) in ((0.105, 0.11, 0.13, 0.05, 0.5), (-0.115, 0.08, 0.09, 0.045, -0.5)):
        hit = bvh.ray_cast(Vector((xx, 0.6, wz - 0.06)), Vector((0, -1, 0)))
        yy = hit[0].y + d * 0.5 + 0.01 if hit[0] else 0.14
        pb = SG.rbox_bm(w, d, h, bevel=0.01)
        SG.place_bm(pb, Matrix.Translation(Vector((xx, yy, wz - 0.07))) @ Matrix.Rotation(rz, 4, 'Z'))
        SG.merge_into(blt, pb, 0)
    pieces['G_Belt'] = SG.bm_to_obj('G_Belt', blt, None)
    for m in (M['gear'], M['poly']):
        pieces['G_Belt'].data.materials.append(m)
    # funda de pistola en el muslo derecho (−X)
    hz = L.hip['r'].z - 0.17
    hol = bmesh.new()
    hb = SG.rbox_bm(0.045, 0.11, 0.19, bevel=0.012)
    hit = bvh.ray_cast(Vector((-0.6, L.hip['r'].y + 0.01, hz)), Vector((1, 0, 0)))
    hx = hit[0].x - 0.026 if hit[0] else -0.26
    SG.place_bm(hb, Matrix.Translation(Vector((hx, L.hip['r'].y + 0.005, hz))) @ Matrix.Rotation(math.radians(-8), 4, 'X'))
    SG.merge_into(hol, hb, 0)
    grip = SG.rbox_bm(0.032, 0.035, 0.075, bevel=0.008)
    SG.place_bm(grip, Matrix.Translation(Vector((hx, L.hip['r'].y + 0.035, hz + 0.125))) @ Matrix.Rotation(math.radians(-18), 4, 'X'))
    SG.merge_into(hol, grip, 1)
    pieces['G_Holster'] = SG.bm_to_obj('G_Holster', hol, None)
    for m in (M['gear'], M['poly']):
        pieces['G_Holster'].data.materials.append(m)
    hp, kn = L.hip['r'], L.knee['r']

    def tfn(t):
        p = hp + (kn - hp) * t
        return (Vector((p.x, p.y, p.z)), (kn - hp).normalized(), Vector((0, -1, 0)))
    pieces['G_LegStraps'] = SG.band('G_LegStraps', bvh, tfn, [0.47, 0.51], M['gear'], n_ang=22, gap=0.004, thick=0.006)
    b2 = SG.band('G_LegStraps2', bvh, tfn, [0.66, 0.70], M['gear'], n_ang=22, gap=0.004, thick=0.006)
    CL.activate(pieces['G_LegStraps'])
    b2.select_set(True)
    bpy.ops.object.join()
    # rodilleras
    kbm = bmesh.new()
    for s in ('l', 'r'):
        k = L.knee[s]
        kp = SG.Panel(bvh, -1, k.x, 0.056, k.z - 0.065, k.z + 0.07, nx=6, nz=8, gap=0.005, thick=0.022,
                      top_cut=0.015, top_cut_h=0.04, smooth=2, flat=0.2)
        SG.grid_solid(kbm, kp.inner, kp.outer)
    pieces['G_KneePads'] = SG.bm_to_obj('G_KneePads', kbm, M['poly'])
    SG.bevel_obj(pieces['G_KneePads'], width=0.006, segments=2, angle=50)
    # cuello alto de la camisa (tapa la unión cabeza / uniforme): anillos inclinados (más bajos delante)
    pieces['G_Collar'] = make_collar(L, hbvh, bvh, M['shirt'])
    # brazalete (brazo izquierdo, color de equipo)
    sh, el = L.shoulder['l'], L.elbow['l']

    def afn(t):
        p = sh + (el - sh) * t
        return (p, (el - sh).normalized(), Vector((0, -1, 0)))
    pieces['G_Armband'] = SG.band('G_Armband', bvh, afn, [0.30, 0.40], M['accent'], n_ang=24, gap=0.002, thick=0.004)
    # radio a la espalda (izquierda) con antena
    rad = bmesh.new()
    rb = SG.rbox_bm(0.065, 0.04, 0.14, bevel=0.008)
    p, n, right, up = back.frame(0.88, 0.55)
    SG.place_bm(rb, SG.frame_matrix(p + n * 0.022, right, n, up))
    SG.merge_into(rad, rb, 0)
    ant = SG.cyl_bm(0.0035, 0.30, seg=6)
    SG.place_bm(ant, Matrix.Translation(p + n * 0.03 + up * 0.20 + right * 0.015) @ Matrix.Rotation(math.radians(8), 4, 'Y'))
    SG.merge_into(rad, ant, 1)
    pieces['G_Radio'] = SG.bm_to_obj('G_Radio', rad, None)
    for m in (M['gear'], M['poly']):
        pieces['G_Radio'].data.materials.append(m)
    # mochila de asalto
    pk = bmesh.new()
    pb = SG.rbox_bm(0.27, 0.12, 0.36, bevel=0.03, seg=3, taper_top=0.15)
    p, n, right, up = back.frame(0.5, 0.45)
    SG.place_bm(pb, SG.frame_matrix(p + n * 0.062, right, n, up))
    SG.merge_into(pk, pb, 0)
    lid = SG.rbox_bm(0.22, 0.05, 0.12, bevel=0.02, seg=2)
    SG.place_bm(lid, SG.frame_matrix(p + n * 0.13 + up * 0.06, right, n, up))
    SG.merge_into(pk, lid, 0)
    pieces['G_Pack'] = SG.bm_to_obj('G_Pack', pk, M['gear'])
    # bolsillos de pernera (muslo exterior)
    for s, nm in (('l', 'G_CargoL'), ('r', 'G_CargoR')):
        sg = 1 if s == 'l' else -1
        zc = L.hip[s].z - 0.24
        cb = bmesh.new()
        hit = bvh.ray_cast(Vector((sg * 0.6, L.hip[s].y + 0.025, zc)), Vector((-sg, 0, 0)))
        p = hit[0] if hit[0] is not None else Vector((sg * 0.2, 0.03, zc))
        nn = Vector((sg, 0, 0))
        if hit[1] is not None:
            nn = Vector((hit[1].x, hit[1].y * 0.5, 0.0)).normalized()
        up = Vector((0, 0, 1))
        fwd = up.cross(nn).normalized()
        pkb = SG.rbox_bm(0.15, 0.03, 0.17, bevel=0.012, seg=2)
        SG.place_bm(pkb, SG.frame_matrix(p + nn * 0.010 - up * 0.01, fwd, nn, up))
        SG.merge_into(cb, pkb, 0)
        fl = SG.rbox_bm(0.158, 0.012, 0.055, bevel=0.006, seg=2)
        SG.place_bm(fl, SG.frame_matrix(p + nn * 0.022 + up * 0.066, fwd, nn, up))
        SG.merge_into(cb, fl, 0)
        pieces[nm] = SG.bm_to_obj(nm, cb, M['pants'])
    # ---- cabeza
    pieces['G_Helmet'] = make_helmet(L, hbvh, [M['hard'], M['poly'], M['gear'], M['velcro']])
    pieces['G_Cap'] = make_cap(L, hbvh, [M['cap'], M['cap']])
    pieces['G_Headset'] = make_headset(L, [M['poly'], M['knit']], 'G_Headset', band=True)
    pieces['G_HeadsetH'] = make_headset(L, [M['poly'], M['knit']], 'G_HeadsetH', band=False)
    pieces['G_Glasses'] = make_glasses(L, hbvh, [M['lens'], M['poly']])
    cbvh, cbm = bvh_of([pieces['G_Collar']])
    pieces['G_Gaiter'] = make_gaiter(L, hbvh, M['scarf'], 'G_Gaiter', up=True, floor_bvh=cbvh)
    pieces['G_GaiterDown'] = make_gaiter(L, hbvh, M['scarf'], 'G_GaiterDown', up=False, seed=9, floor_bvh=cbvh)
    cbm.free()
    pieces['G_Balaclava'] = make_balaclava(L, balaclava_head, M['knit'])
    bmb.free()
    hbm.free()
    tbm.free()
    return pieces


def make_collar(L, hbvh, bvh, mat, n_ang=32, name='G_Collar'):
    """Cuello alto (mock neck) de la camisa de combate: del escote al medio cuello, inclinado como el corte."""
    na, nb = L.neck_a, L.neck_b
    rows = [(-0.026, 0.004), (-0.004, 0.0045), (0.016, 0.0045), (0.030, 0.0035)]
    inner = np.zeros((len(rows), n_ang, 3))
    outer = np.zeros((len(rows), n_ang, 3))
    angs = np.linspace(0, 2 * math.pi, n_ang, endpoint=False)
    for j, (dz, gap) in enumerate(rows):
        for i, a in enumerate(angs):
            d = Vector((math.sin(a), -math.cos(a), 0.0))
            yb = 0.5 + 0.5 * math.cos(a)            # 1 delante
            z = na.z + 0.012 + 0.3 * (-0.06 * yb + 0.05 * (1 - yb)) + dz + 0.012
            t = min(1.0, max(0.0, (z - na.z) / (nb.z - na.z)))
            c = Vector((0.0, na.y + (nb.y - na.y) * t + 0.01, z))
            best = 0.0
            for tree in (hbvh, bvh):
                hit = tree.ray_cast(c, d, 0.2)
                if hit[0] is not None:
                    best = max(best, (hit[0] - c).length)
            r = best if best > 0 else 0.06
            inner[j, i] = np.array(c + d * (r + gap))
            outer[j, i] = np.array(c + d * (r + gap + 0.004))
    # suavizado en el contorno
    for arr in (inner, outer):
        for j in range(len(rows)):
            arr[j] = 0.25 * np.roll(arr[j], 1, axis=0) + 0.5 * arr[j] + 0.25 * np.roll(arr[j], -1, axis=0)
    bm = bmesh.new()
    SG.grid_solid(bm, inner, outer, closed_u=True)
    return SG.bm_to_obj(name, bm, mat)
