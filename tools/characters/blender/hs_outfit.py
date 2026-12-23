# Battle de Barrio - soldado realista: uniforme (camisa de combate, pantalón, guantes) como cáscara holgada
# del cuerpo MakeHuman, y botas por loft de secciones convexas. Malla baja para el juego + campos para hornear.
#
# La tela no sigue la anatomía: por secciones (tronco en cortes horizontales, miembros en cortes a lo largo
# del eje) se toma la envolvente convexa (función soporte) + holgura, y en piernas y mangas la tela "cae"
# desde lo más ancho (máximo acumulado con pendiente). Después se suaviza y se impide que la piel la atraviese.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import char_lib as CL
import hs_fields as HF

HAND = ('hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_')
ARM = ('upperarm_', 'lowerarm_')
LEG = ('thigh_', 'calf_')
FOOT = ('foot_', 'ball_')

HEM_Z = 0.215        # bajo del pantalón (abombado sobre la caña de la bota)
BOOT_TOP = 0.245     # borde superior de la caña de la bota (dentro del pantalón)
SPLIT_DZ = 0.012     # corte cabeza / uniforme: zz > cuello + esto (bajo el cuello alto de la camisa)
GLOVE_T = 0.88       # el guante empieza en este punto del antebrazo (0 codo, 1 muñeca)


# ------------------------------------------------------------------ regiones
def vertex_regions(D, sk):
    """Región por vértice del hm08 + t del antebrazo (para el puño)."""
    co = D.co
    n = len(co)
    wh = D.bone_sum(HAND)
    wa = D.bone_sum(ARM)
    reg = np.full(n, HF.R_SHIRT, dtype=np.int64)
    armish = (wa + wh) > 0.5
    tl = np.zeros(n)
    for side, sgn in (('l', 1), ('r', -1)):
        m = armish & (np.sign(co[:, 0]) == sgn)
        A, E, H, _ = sk.arm[side]
        t, *_ = HF.seg_coords(co[m], E, H)
        tl[m] = t
    reg[armish] = HF.R_SLEEVE
    reg[armish & ((tl > GLOVE_T) | (wh > 0.6))] = HF.R_GLOVE
    low = (~armish) & (co[:, 2] < sk.waist_z)
    reg[low] = HF.R_PANTS
    head = D.zz > D.neck_z + SPLIT_DZ
    reg[head & ~armish] = HF.R_HEAD
    return reg, tl


def face_sets(D, reg):
    fv = D.B.fv
    head, outfit = [], []
    co = D.co
    for fi in D.body_faces:
        vs = fv[fi]
        r = reg[vs]
        if (r == HF.R_HEAD).sum() * 2 > len(vs):
            head.append(fi)
            continue
        if co[vs, 2].max() < HEM_Z - 0.006:
            continue                      # pie / tobillo: lo sustituye la bota
        outfit.append(fi)
    return np.array(head), np.array(outfit)


def face_region(D, reg, faces):
    out = np.zeros(len(faces), dtype=np.int64)
    for k, fi in enumerate(faces):
        r = reg[D.B.fv[fi]]
        r = r[r != HF.R_HEAD]
        out[k] = np.bincount(r).argmax() if len(r) else HF.R_SHIRT
    return out


# ------------------------------------------------------------------ envolventes
def support_env(th_p, r_p, th_q, spread=math.pi / 2):
    """Envolvente convexa aproximada (función soporte) de puntos polares (th_p, r_p) en los ángulos th_q."""
    d = HF.wrap_pi(th_q[:, None] - th_p[None, :])
    c = np.cos(d)
    v = np.where(np.abs(d) < spread, r_p[None, :] * c, 0.0)
    return v.max(axis=1)


def seg_frame(P, a, b, front=(0.0, -1.0, 0.0)):
    a, b = np.asarray(a, float), np.asarray(b, float)
    axn = (b - a) / np.linalg.norm(b - a)
    d = P - a
    s = d @ axn
    rad = d - s[:, None] * axn
    r = np.linalg.norm(rad, axis=1)
    f = np.asarray(front, float)
    f = f - (f @ axn) * axn
    f /= np.linalg.norm(f)
    sd = np.cross(axn, f)
    th = np.arctan2(rad @ sd, rad @ f)
    foot = a + s[:, None] * axn
    radu = rad / np.maximum(r, 1e-9)[:, None]
    return s, r, th, foot, radu, np.linalg.norm(b - a)


def limb_frame(P, a, k, e):
    """Marco de un miembro de dos segmentos a→k→e. s continua (0 en la articulación media k)."""
    s1, r1, t1, f1, u1, L1 = seg_frame(P, a, k)
    s2, r2, t2, f2, u2, L2 = seg_frame(P, k, e)
    lo = s1 > L1
    s = np.where(lo, s2, s1 - L1)
    r = np.where(lo, r2, r1)
    th = np.where(lo, t2, t1)
    foot = np.where(lo[:, None], f2, f1)
    radu = np.where(lo[:, None], u2, u1)
    return s, r, th, foot, radu, L1, L2


def shell_limb(P, a, k, e, slack_fn, core, binw=0.012, drape=0.1, drape_from=None, nsec=36, post_fn=None):
    """Cáscara de un miembro. La envolvente (rejilla corte × sector) sale solo de los vértices `core` del
    miembro (no del tronco), se suaviza a lo largo y, desde `drape_from` (s), la tela cae con pendiente
    `drape`. Cada vértice: radio = max(propio, envolvente) + holgura. Devuelve P nuevo, s, th."""
    s, r, th, foot, radu, L1, L2 = limb_frame(P, a, k, e)
    sc, rc, tc = s[core], r[core], th[core]
    s0 = sc.min()
    nb = int(np.floor((sc.max() - s0) / binw)) + 1
    bc = np.clip(np.floor((sc - s0) / binw).astype(np.int64), 0, nb - 1)
    secs = (np.arange(nsec) + 0.5) / nsec * 2 * math.pi - math.pi
    G = np.zeros((nb, nsec))
    for i in range(nb):
        q = (bc >= i - 1) & (bc <= i + 1)
        if q.sum() < 3:
            continue
        G[i] = support_env(tc[q], rc[q], secs)
    # filas vacías: copiar la vecina
    for i in range(nb):
        if G[i].max() <= 0:
            j = i - 1 if i > 0 and G[i - 1].max() > 0 else min(i + 1, nb - 1)
            G[i] = G[j]
    # suavizado a lo largo (la tela no copia cada bulto) y en el contorno
    for _ in range(3):
        G[1:-1] = np.maximum(G[1:-1], 0.25 * G[:-2] + 0.5 * G[1:-1] + 0.25 * G[2:])
        G = 0.25 * np.roll(G, 1, axis=1) + 0.5 * G + 0.25 * np.roll(G, -1, axis=1)
    if drape is not None:
        i0 = 0 if drape_from is None else int(np.clip((drape_from - s0) / binw, 0, nb - 1))
        for i in range(max(i0, 1), nb):
            G[i] = np.maximum(G[i], G[i - 1] - drape * binw)
    # interpolación bilineal (s, th) → radio de envolvente
    fb = np.clip((s - s0) / binw - 0.5, 0, nb - 1)
    b0 = np.floor(fb).astype(np.int64)
    b1 = np.minimum(b0 + 1, nb - 1)
    tb = fb - b0
    fs = (th + math.pi) / (2 * math.pi) * nsec - 0.5
    s0i = np.floor(fs).astype(np.int64)
    ts = fs - s0i
    j0 = s0i % nsec
    j1 = (s0i + 1) % nsec
    Rg = ((G[b0, j0] * (1 - ts) + G[b0, j1] * ts) * (1 - tb) + (G[b1, j0] * (1 - ts) + G[b1, j1] * ts) * tb)
    Rn = np.maximum(r, Rg) + slack_fn(s, th, L1, L2)
    if post_fn is not None:
        Rn = post_fn(s, th, r, Rn)
    return foot + radu * Rn[:, None], s, th


def shell_torso(P, cy_fn, slack_fn, binw=0.01):
    """Tronco: cortes horizontales alrededor de un eje vertical (x=0, y=cy(z))."""
    z = P[:, 2]
    cy = cy_fn(z)
    dx, dy = P[:, 0], P[:, 1] - cy
    r = np.hypot(dx, dy)
    th = np.arctan2(dx, -dy)
    b = np.floor((z - z.min()) / binw).astype(np.int64)
    Rc = r.copy()
    for i in range(b.max() + 1):
        q = b == i
        if not q.any():
            continue
        nb_ = (b >= i - 1) & (b <= i + 1)
        Rc[q] = np.maximum(r[q], support_env(th[nb_], r[nb_], th[q], spread=math.pi * 0.42))
    Rn = Rc + slack_fn(z, th)
    out = P.copy()
    out[:, 0] = np.sin(th) * Rn
    out[:, 1] = cy - np.cos(th) * Rn
    return out


# ------------------------------------------------------------------ uniforme
def build_outfit(D, sk, name='Outfit'):
    reg, tl = vertex_regions(D, sk)
    head_f, outfit_f = face_sets(D, reg)
    B = D.B
    co_b, faces_b, uvs, uvf_b, vmap = CL.submesh(D.co, B.fv, B.ft, B.vt, outfit_f)
    ob = CL.mesh_object(name, co_b, faces_b, uvs, uvf_b, uv_name='mh')
    freg = face_region(D, reg, outfit_f)
    a = ob.data.attributes.new('region', 'INT', 'FACE')
    a.data.foreach_set('value', freg.astype(np.int32))
    vreg = reg[vmap]
    base = co_b.copy()
    E = CL.edges_np(ob)
    bnd = boundary_verts(ob)
    Wv = D.W[vmap]
    wsum = lambda pre: Wv[:, [i for b, i in D.bidx.items() if any(b.startswith(p) for p in pre)]].sum(axis=1)
    z = base[:, 2]
    crotch_z = float(min(sk.leg['l'][0][2], sk.leg['r'][0][2])) - 0.075

    # ---- referencia de colisión: cuerpo con la entrepierna suavizada (la tela no marca el bulto)
    pel = np.array([0.0, sk.pelvis[1] - 0.06, crotch_z + 0.03])
    wcr = np.clip(1.0 - np.linalg.norm(base - pel, axis=1) / 0.11, 0, 1)
    ref = CL.taubin(base, E, wcr, iters=30)

    # ---- tronco (camisa y pantalón por encima de la entrepierna)
    trunk = (vreg == HF.R_SHIRT) | ((vreg == HF.R_PANTS) & (z > crotch_z + 0.02))
    wl = np.clip(wsum(LEG) * 1.2, 0, 1)
    wa = np.clip(wsum(ARM) * 1.3, 0, 1)

    def cy_fn(zz):
        return np.interp(zz, [crotch_z, sk.pelvis[2], sk.spine3[2], sk.neck[2]],
                         [sk.pelvis[1] - 0.01, sk.pelvis[1], sk.spine3[1], sk.neck[1]])

    def torso_slack(zz, th):
        w = sk.waist_z
        sl = 0.006 + 0.005 * HF.band(zz, w + 0.02, w + 0.16, 0.08)          # blusa sobre el cinturón
        sl += 0.004 * HF.band(zz, crotch_z, w - 0.03, 0.05)                 # cadera / asiento
        return sl

    P = base.copy()
    Pt = shell_torso(ref[trunk], cy_fn, torso_slack)
    P[trunk] = Pt

    # ---- piernas (debajo de la entrepierna mandan solas; en la cadera se mezclan con el tronco)
    for side, sgn in (('l', 1), ('r', -1)):
        Hp, K, F, Ball = sk.leg[side]
        m = (vreg == HF.R_PANTS) & (np.sign(base[:, 0]) == sgn) & ((wl > 0.05) | (z < crotch_z + 0.02))

        s_hem = float(K[2] - HEM_Z)                                          # s del bajo (pierna casi vertical)

        def leg_slack(s, th, L1, L2):
            sl = 0.007 + 0.009 * HF.band(s, -L1 * 0.9, 0.12, 0.12)          # muslo y rodilla holgados
            sl += 0.004 * HF.gauss(s, 0.0, 0.07)
            sl += 0.012 * HF.band(s, s_hem - 0.085, s_hem - 0.02, 0.05)     # abombado sobre la bota
            return sl

        def leg_tuck(s, th, r, R):
            # el bajo se recoge sobre la caña (pantalón remetido / con goma)
            t = HF.smoothstep(s_hem - 0.035, s_hem - 0.002, s)
            return R * (1 - t) + (r + 0.0165) * t
        core = wl[m] > 0.6
        Pl, s, th = shell_limb(ref[m], Hp, K, F, leg_slack, core, drape=0.08, drape_from=-0.06, post_fn=leg_tuck)
        zm = z[m]
        w = np.where(zm < crotch_z + 0.02, 1.0, wl[m] * (1 - wt_of(zm, crotch_z)))[:, None]
        P[m] = Pl * w + P[m] * (1 - w)

    # ---- mangas (incluye el hombro de la camisa, mezclado por peso de brazo)
    for side, sgn in (('l', 1), ('r', -1)):
        A, E_, H, _ = sk.arm[side]
        sidem = np.sign(base[:, 0]) == sgn
        m = sidem & ((vreg == HF.R_SLEEVE) | ((vreg == HF.R_GLOVE) & (wsum(HAND) <= 0.4)) | ((vreg == HF.R_SHIRT) & (wa > 0.12)))
        if not m.any():
            continue

        def arm_slack(s, th, L1, L2):
            sl = 0.009 + 0.006 * HF.band(s, -L1 * 0.85, 0.05, 0.08) + 0.004 * HF.gauss(s, 0.0, 0.06)
            sl += 0.003 * np.clip(-np.cos(th), 0, 1)                         # cuelga bajo el brazo
            sl += 0.004 * HF.band(s, L2 * 0.55, L2 * 0.8, 0.05)             # fruncido antes del puño
            cuff = np.clip((s - L2 * 0.8) / (L2 * 0.08), 0, 1)
            return sl * (1 - cuff) + 0.0055 * cuff
        core = (wa[m] > 0.7) & (vreg[m] != HF.R_SHIRT)
        Pa, s, th = shell_limb(ref[m], A, E_, H, arm_slack, core, drape=0.16, drape_from=-0.12)
        w = np.where(vreg[m] == HF.R_SHIRT, HF.smoothstep(0.12, 0.55, wa[m]), 1.0)[:, None]
        P[m] = Pa * w + P[m] * (1 - w)

    # ---- guantes: piel + 2-3 mm (dedos definidos)
    nrm = CL.vnormals(ob)
    g = (vreg == HF.R_GLOVE) & (wsum(HAND) > 0.4)
    tlv = tl[vmap]
    off = 0.0022 + 0.0018 * np.clip((0.97 - tlv) / 0.09, 0, 1)
    P[g] = base[g] + nrm[g] * off[g, None]

    # ---- suavizado final y colisión
    wsm = np.where(vreg == HF.R_GLOVE, 0.0, 1.0)
    wsm[bnd] = 0.0
    body_bvh = BVHTree.FromPolygons([tuple(map(float, c)) for c in ref], [list(f) for f in faces_b])
    minoff = np.where(vreg == HF.R_GLOVE, 0.0015, np.where(vreg == HF.R_SHIRT, 0.003, 0.0045))
    # más suavizado donde se juntan tronco y mangas (hombro / axila)
    wsm = wsm * (1.0 + 2.0 * HF.smoothstep(0.1, 0.4, wa) * (1 - HF.smoothstep(0.6, 0.9, wa)))
    wsm = np.clip(wsm, 0, 1)
    for it in range(3):
        P = CL.taubin(P, E, wsm, iters=4 if it < 2 else 8)
        P = push_out(P, body_bvh, minoff)
    # pliegues grandes en la geometría (silueta)
    Pf = HF.folds(P, vreg, sk, geo=True)
    nrm2 = shell_normals(ob, P)
    P = P + nrm2 * Pf[:, None]
    # bajos del pantalón: anillo a HEM_Z
    hem = bnd & (vreg == HF.R_PANTS) & (base[:, 2] < HEM_Z + 0.06)
    P[hem, 2] = HEM_Z + 0.003 * HF.vnoise3(P[hem], 40.0, 3)
    CL.set_co(ob, P)
    ob['vmap'] = vmap.tolist()
    return ob, reg, head_f, outfit_f, vmap


def wt_of(z, crotch_z):
    """Peso del tronco frente a la pierna en la zona de la cadera."""
    return np.clip((z - crotch_z - 0.02) / 0.10, 0, 1)


def boundary_verts(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    out = np.zeros(len(bm.verts), dtype=bool)
    for e in bm.edges:
        if e.is_boundary:
            out[e.verts[0].index] = True
            out[e.verts[1].index] = True
    bm.free()
    return out


def shell_normals(ob, P):
    CL.set_co(ob, P)
    return CL.vnormals(ob)


def push_out(P, bvh, minoff):
    """Garantiza que cada punto quede fuera de la piel al menos minoff (por la normal del punto más cercano)."""
    out = P.copy()
    for i in range(len(P)):
        loc, nrm, idx, dist = bvh.find_nearest(Vector(P[i]))
        if loc is None:
            continue
        d = (Vector(P[i]) - loc).dot(nrm)
        if d < minoff[i]:
            out[i] = np.array(loc + nrm * float(minoff[i]))
    return out


# ------------------------------------------------------------------ botas: loft de secciones convexas
def _hull2d(pts):
    pts = sorted(set(map(tuple, np.round(pts, 6))))
    if len(pts) < 3:
        return np.array(pts)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return np.array(lo[:-1] + up[:-1])


def slice_points(V, T, z0):
    """Puntos de corte del plano z = z0 con los triángulos T (índices en V)."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    out = []
    for p, q in ((a, b), (b, c), (c, a)):
        cr = (p[:, 2] - z0) * (q[:, 2] - z0) < 0
        t = (z0 - p[cr, 2]) / (q[cr, 2] - p[cr, 2])
        out.append(p[cr] + (q[cr] - p[cr]) * t[:, None])
    return np.concatenate(out)[:, :2] if out else np.zeros((0, 2))


def offset_poly(poly, d):
    """Desplaza un polígono convexo (CCW) hacia fuera d (por las normales de vértice)."""
    n = len(poly)
    prv = np.roll(poly, 1, axis=0)
    nxt = np.roll(poly, -1, axis=0)
    e1 = poly - prv
    e2 = nxt - poly
    n1 = np.stack([e1[:, 1], -e1[:, 0]], 1)
    n2 = np.stack([e2[:, 1], -e2[:, 0]], 1)
    n1 /= np.maximum(np.linalg.norm(n1, axis=1, keepdims=True), 1e-12)
    n2 /= np.maximum(np.linalg.norm(n2, axis=1, keepdims=True), 1e-12)
    nv = n1 + n2
    nv /= np.maximum(np.linalg.norm(nv, axis=1, keepdims=True), 1e-12)
    return poly + nv * d


def resample_ring(poly, n, start_dir):
    """Remuestrea un polígono cerrado a n puntos equiespaciados por longitud, empezando en el punto más
    alineado con start_dir desde el centroide (para que los anillos del loft se correspondan)."""
    c = poly.mean(axis=0)
    k0 = int(np.argmax((poly - c) @ start_dir))
    poly = np.roll(poly, -k0, axis=0)
    seg = np.linalg.norm(np.roll(poly, -1, axis=0) - poly, axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1]
    tq = np.linspace(0, L, n, endpoint=False)
    pts = np.concatenate([poly, poly[:1]])
    x = np.interp(tq, cum, pts[:, 0])
    y = np.interp(tq, cum, pts[:, 1])
    return np.stack([x, y], 1)


def build_boots(D, sk, name='Boots', n_ang=40):
    from hs_body import SOLE
    B = D.B
    co = D.co
    legw = D.bone_sum(LEG + FOOT)
    verts, faces, uvs = [], [], []
    vreg = []
    for side, sgn in (('l', 1), ('r', -1)):
        Hp, K, F, Ball = sk.leg[side]
        sel = [fi for fi in D.body_faces if co[B.fv[fi], 2].min() < BOOT_TOP + 0.03 and
               np.sign(co[B.fv[fi], 0].mean()) == sgn and legw[B.fv[fi]].mean() > 0.5]
        tris = []
        for fi in sel:
            f = B.fv[fi]
            for k in range(1, len(f) - 1):
                tris.append((f[0], f[k], f[k + 1]))
        T = np.array(tris)
        ankle_z = float(F[2])
        # alturas de los anillos: densas abajo (puntera, suela) y más espaciadas en la caña
        zs = np.concatenate([np.linspace(SOLE + 0.003, SOLE + 0.03, 6), np.linspace(SOLE + 0.036, ankle_z + 0.02, 8)[0:],
                             np.linspace(ankle_z + 0.035, BOOT_TOP, 6)])
        rings = []
        prev = None
        for zi in zs[::-1]:                          # de arriba abajo: la caña no se estrecha al bajar
            pts = slice_points(co, T, zi)
            if len(pts) < 3:
                continue
            hull = _hull2d(pts)
            if prev is not None and zi > ankle_z - 0.01:
                c = prev.mean(axis=0)
                shr = c + (prev - c) * 0.97
                hull = _hull2d(np.concatenate([hull, shr]))
            prev = hull
            rings.append((zi, hull))
        rings = rings[::-1]
        ring_pts = []
        for zi, hull in rings:
            th = 0.0075 if zi < ankle_z + 0.03 else 0.0085
            if abs(zi - (ankle_z + 0.035)) < 0.03:
                th += 0.003                             # acolchado del tobillo
            pol = offset_poly(hull, th)
            pol = resample_ring(pol, n_ang, np.array([0.0, 1.0]))   # empieza detrás (talón, +Y)
            ring_pts.append(np.column_stack([pol, np.full(n_ang, zi)]))
        R = np.array(ring_pts)                          # (nr, n_ang, 3)
        # suavizar los anillos en vertical y en el contorno
        for _ in range(2):
            R[1:-1] = 0.25 * R[:-2] + 0.5 * R[1:-1] + 0.25 * R[2:]
            R[:, :, :2] = 0.25 * np.roll(R[:, :, :2], 1, axis=1) + 0.5 * R[:, :, :2] + 0.25 * np.roll(R[:, :, :2], -1, axis=1)
        nr = len(R)
        base_i = len(verts)
        # UV: u alrededor (0 detrás), v por altura; isla por bota en [0,1] (se reempaqueta después)
        for j in range(nr):
            for i in range(n_ang + 1):
                verts.append(R[j, i % n_ang])
                uvs.append((i / n_ang, (R[j, 0, 2] - SOLE) / (BOOT_TOP - SOLE)))
                vreg.append(HF.R_BOOT)
        for j in range(nr - 1):
            for i in range(n_ang):
                a = base_i + j * (n_ang + 1) + i
                faces.append((a, a + 1, a + n_ang + 2, a + n_ang + 1))
        # planta (tapa inferior del upper): abanico desde el centro
        c0 = R[0].mean(axis=0)
        ci = len(verts)
        verts.append(c0)
        uvs.append((0.5, 0.0))
        vreg.append(HF.R_BOOT)
        for i in range(n_ang):
            faces.append((ci, base_i + i + 1, base_i + i))
        # suela: huella de los anillos bajos + margen, con canto biselado
        low = R[R[:, 0, 2] < SOLE + 0.032][:, :, :2].reshape(-1, 2)
        foot = resample_ring(_hull2d(low), n_ang, np.array([0.0, 1.0]))
        cc = foot.mean(axis=0)
        sole_rings = []
        for zz, off in ((0.0, 0.0045), (0.004, 0.0085), (SOLE + 0.004, 0.0085), (SOLE + 0.009, 0.0045)):
            sole_rings.append(np.column_stack([offset_poly(foot, off), np.full(n_ang, zz)]))
        si = len(verts)
        for j, rr in enumerate(sole_rings):
            for i in range(n_ang + 1):
                verts.append(rr[i % n_ang])
                uvs.append((i / n_ang, j / 3.0))
                vreg.append(HF.R_BOOT + 100)          # suela
        for j in range(3):
            for i in range(n_ang):
                a = si + j * (n_ang + 1) + i
                faces.append((a, a + 1, a + n_ang + 2, a + n_ang + 1))
        # base de la suela
        cb = len(verts)
        verts.append(np.array([cc[0], cc[1], 0.0]))
        uvs.append((0.5, 0.5))
        vreg.append(HF.R_BOOT + 100)
        for i in range(n_ang):
            faces.append((cb, si + i + 1, si + i))
    V = np.array(verts)
    ob = CL.mesh_object(name, V, faces)
    # UV propia (cilíndrica) por cara
    uvl = ob.data.uv_layers.new(name='mh')
    flat = []
    for p in ob.data.polygons:
        for vi in p.vertices:
            flat.extend(uvs[vi])
    uvl.data.foreach_set('uv', np.array(flat, dtype=np.float32))
    reg_v = np.array(vreg)
    a = ob.data.attributes.new('region', 'INT', 'FACE')
    fr = np.array([HF.R_BOOT if reg_v[list(p.vertices)].max() < 100 else HF.R_SOLE for p in ob.data.polygons], dtype=np.int32)
    a.data.foreach_set('value', fr)
    # costura trasera: misma posición, UV distinta → fusionar vértices (sin arista dura)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(ob.data)
    bm.free()
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob
