# Battle de Barrio - campos procedurales (numpy) del uniforme realista: coordenadas de miembro, ruido 3D,
# pliegues de tela, costuras, camuflaje y suciedad. Se evalúan igual por vértice (geometría) que por téxel
# (texturas horneadas desde un G-buffer en espacio UV), así que pliegues y costuras casan en ambos.
import math
import numpy as np

TAU = 2 * math.pi

# regiones del uniforme (id por cara / por téxel)
R_NONE, R_SHIRT, R_SLEEVE, R_GLOVE, R_PANTS, R_BOOT, R_HEAD, R_SOLE = 0, 1, 2, 3, 4, 5, 6, 7


# ------------------------------------------------------------------ ruido
def _hash3(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float64) / float(0xFFFFFF)


def vnoise3(P, freq=1.0, seed=0):
    """Ruido de valor 3D suave (interpolación quíntica) en [-1, 1]."""
    Q = np.asarray(P, dtype=np.float64) * freq
    i0 = np.floor(Q).astype(np.int64)
    f = Q - i0
    u = f * f * f * (f * (f * 6 - 15) + 10)
    out = np.zeros(len(Q))
    for dx in (0, 1):
        wx = u[:, 0] if dx else 1 - u[:, 0]
        for dy in (0, 1):
            wy = u[:, 1] if dy else 1 - u[:, 1]
            for dz in (0, 1):
                wz = u[:, 2] if dz else 1 - u[:, 2]
                out += wx * wy * wz * _hash3(i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz, seed)
    return out * 2 - 1


def fbm3(P, freq=1.0, octaves=4, seed=0, lac=2.03, gain=0.5):
    out = np.zeros(len(P))
    a, f, norm = 1.0, freq, 0.0
    for o in range(octaves):
        out += a * vnoise3(P, f, seed + 101 * o)
        norm += a
        a *= gain
        f *= lac
    return out / norm


def warp3(P, freq, amp, seed=0):
    """Desplaza los puntos con ruido (para romper patrones regulares)."""
    return P + amp * np.stack([fbm3(P, freq, 3, seed + k * 17) for k in range(3)], axis=1)


# ------------------------------------------------------------------ geometría de miembros
def _norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def seg_coords(P, a, b, front=(0.0, -1.0, 0.0)):
    """Coordenadas respecto al segmento a→b: t (0..1 sin recortar), s (m desde a), r (radio), th (ángulo,
    0 = delante, +90° = hacia +X del eje), y la dirección radial unitaria."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = b - a
    L = np.linalg.norm(ax)
    axn = ax / L
    d = P - a
    s = d @ axn
    rad = d - s[:, None] * axn
    r = np.linalg.norm(rad, axis=1)
    f = np.asarray(front, float)
    f = f - (f @ axn) * axn
    f /= np.linalg.norm(f)
    side = np.cross(axn, f)
    th = np.arctan2(rad @ side, rad @ f)
    return s / L, s, r, th, _norm(rad), L


class Skel:
    """Puntos de articulación (coordenadas Blender) para los campos."""

    def __init__(self, J):
        g = lambda n, t=False: np.array(J[n][1 if t else 0], dtype=np.float64)
        self.J = J
        self.pelvis = g('pelvis')
        self.spine3 = g('spine_03')
        self.neck = g('neck_01')
        self.head = g('Head')
        self.arm = {}
        self.leg = {}
        for s in ('l', 'r'):
            self.arm[s] = (g(f'upperarm_{s}'), g(f'lowerarm_{s}'), g(f'hand_{s}'), g(f'middle_01_{s}'))
            self.leg[s] = (g(f'thigh_{s}'), g(f'calf_{s}'), g(f'foot_{s}'), g(f'ball_{s}'))
        self.waist_z = float(self.pelvis[2] + 0.075)   # cintura del pantalón (línea del cinturón)
        self.hem_z = 0.215                               # bajo del pantalón (= hs_outfit.HEM_Z)

    def arm_coords(self, P, side):
        A, E, H, _ = self.arm[side]
        tu, su, ru, thu, _, Lu = seg_coords(P, A, E)
        tl, sl, rl, thl, _, Ll = seg_coords(P, E, H)
        # coordenada continua: s < 0 en el brazo (desde el codo), s > 0 en el antebrazo
        use_lo = tu > 1.0 - 0.0
        s = np.where(use_lo, sl, su - Lu)
        th = np.where(use_lo, thl, thu)
        r = np.where(use_lo, rl, ru)
        sgn = 1.0 if side == 'l' else -1.0
        return dict(s=s, th=th * sgn, r=r, tu=tu, tl=tl, Lu=Lu, Ll=Ll)

    def leg_coords(self, P, side):
        Hp, K, F, _ = self.leg[side]
        tu, su, ru, thu, _, Lu = seg_coords(P, Hp, K)
        tl, sl, rl, thl, _, Ll = seg_coords(P, K, F)
        use_lo = tu > 1.0
        s = np.where(use_lo, sl, su - Lu)
        th = np.where(use_lo, thl, thu)
        r = np.where(use_lo, rl, ru)
        sgn = 1.0 if side == 'l' else -1.0
        # th: 0 delante, +90° lateral (hacia fuera), -90° medial (entrepierna), ±180° detrás
        return dict(s=s, th=th * sgn, r=r, tu=tu, tl=tl, Lu=Lu, Ll=Ll)

    def torso_coords(self, P):
        c = np.array([0.0, self.spine3[1] * 0.5 + self.pelvis[1] * 0.5])
        th = np.arctan2(P[:, 0], -(P[:, 1] - c[1]))   # 0 delante (-Y), +90° = +X (izquierda del personaje)
        return dict(z=P[:, 2], th=th)


def side_of(P):
    return np.where(P[:, 0] >= 0, 'l', 'r')


def wrap_pi(a):
    return (a + math.pi) % TAU - math.pi


# ------------------------------------------------------------------ perfiles de pliegue
def fold_profile(phi, sharp=0.55):
    """Pliegue de tela: crestas redondeadas y valles en V (periodo 2π). Media ~0."""
    v = np.abs(np.sin(phi * 0.5)) ** sharp
    return v - 0.72


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def gauss(x, mu, sig):
    return np.exp(-0.5 * ((x - mu) / sig) ** 2)


def band(x, a, b, soft):
    """1 dentro de [a, b] con bordes suaves."""
    return np.clip((x - a) / soft + 0.5, 0, 1) * np.clip((b - x) / soft + 0.5, 0, 1)


def ang_band(th, center, half, soft):
    d = np.abs(wrap_pi(th - center))
    return np.clip((half - d) / soft + 0.5, 0, 1)


# ------------------------------------------------------------------ pliegues del uniforme
def folds(P, region, sk, seed=7, geo=False):
    """Altura de pliegues (m, + hacia fuera). geo=True: solo la parte de baja frecuencia (para la malla)."""
    n = len(P)
    h = np.zeros(n)
    if n == 0:
        return h
    WN = fbm3(P, 9.0, 3, seed)            # ruido lento para romper la regularidad
    WN2 = fbm3(P, 23.0, 3, seed + 5)
    # ---------------- mangas
    for side in ('l', 'r'):
        m = (region == R_SLEEVE) & (side_of(P) == side)
        if not m.any():
            continue
        c = sk.arm_coords(P[m], side)
        s, th = c['s'], c['th']
        wn, wn2 = WN[m], WN2[m]
        hh = np.zeros(m.sum())
        # codo: pliegues en V hacia el codo, sobre todo en la cara interna (delante)
        inner = 0.35 + 0.65 * (0.5 + 0.5 * np.cos(th))
        env = gauss(s, 0.0, 0.065) * inner
        chev = np.abs(wrap_pi(th)) * 0.016
        for k, lam in enumerate((0.034, 0.047)):
            phi = TAU * (np.abs(s) + chev + 0.006 * wn) / lam + k * 1.7
            hh += env * (0.0026 if k == 0 else 0.0016) * fold_profile(phi)
        # antebrazo: fruncido cerca del puño (anillos irregulares)
        Ll = c['Ll']
        cuff = band(s, Ll * 0.45, Ll * 0.9, 0.05)
        phi = TAU * (s + 0.010 * np.sin(2 * th + 3 * wn) + 0.004 * wn2) / 0.027
        hh += cuff * 0.0021 * fold_profile(phi, 0.5)
        # brazo: pliegues diagonales largos desde el hombro hacia la axila
        up = band(s, -c['Lu'] * 0.95, -c['Lu'] * 0.15, 0.06)
        under = 0.4 + 0.6 * (0.5 + 0.5 * np.cos(th - math.pi))   # más bajo el brazo
        phi = TAU * (s * 0.55 + th * 0.020 + 0.006 * wn) / 0.045
        hh += up * under * 0.0016 * fold_profile(phi, 0.7)
        # arrugas finas generales
        if not geo:
            hh += 0.0005 * fbm3(P[m] * np.array([1, 1, 1]), 60.0, 3, seed + 11)
        h[m] += hh
    # ---------------- pantalón
    for side in ('l', 'r'):
        m = (region == R_PANTS) & (side_of(P) == side)
        if not m.any():
            continue
        c = sk.leg_coords(P[m], side)
        s, th = c['s'], c['th']
        Pm = P[m]
        wn, wn2 = WN[m], WN2[m]
        hh = np.zeros(m.sum())
        # rodilla: pliegues de compresión detrás (corva) y suaves delante, por encima de la rodilla
        back = 0.5 + 0.5 * np.cos(th - math.pi)
        env = gauss(s, 0.0, 0.06)
        chev = np.abs(wrap_pi(th - math.pi)) * 0.012
        phi = TAU * (s + chev + 0.006 * wn) / 0.03
        hh += env * (0.0012 + 0.0022 * back) * fold_profile(phi)
        front = band(s, -0.16, -0.03, 0.04) * (0.5 + 0.5 * np.cos(th))
        phi = TAU * (s + 0.01 * np.sin(th * 2 + wn)) / 0.045
        hh += front * 0.0015 * fold_profile(phi, 0.7)
        # tobillo: pantalón abombado sobre la bota (anillos apilados, irregulares)
        Ll = c['Ll']
        s_hem = float(sk.leg[side][1][2] - sk.hem_z)
        stack = band(s, s_hem - 0.13, s_hem - 0.005, 0.04)
        phi = TAU * (s + 0.013 * np.sin(2 * th + 2.5 * wn) + 0.005 * wn2) / 0.032
        hh += stack * (0.0075 if geo else 0.0036) * fold_profile(phi, 0.5)
        # muslo: caída vertical desde la cadera (pliegues largos)
        thigh = band(s, -c['Lu'] * 0.9, -c['Lu'] * 0.2, 0.08)
        phi = TAU * (th * 0.12 + 0.004 * wn) / 0.05 * 6.0
        hh += thigh * 0.0012 * fold_profile(phi, 0.7) * (0.6 + 0.4 * np.abs(np.sin(th)))
        # entrepierna: pliegues radiales ("sonrisa") en la cara interna alta del muslo
        crotch = band(s, -c['Lu'] * 1.05, -c['Lu'] * 0.6, 0.05) * ang_band(th, -math.pi / 2, 1.2, 0.6)
        phi = TAU * (s * 0.8 - th * 0.03 + 0.004 * wn) / 0.035
        hh += crotch * 0.0018 * fold_profile(phi, 0.6)
        if not geo:
            hh += 0.0005 * fbm3(Pm, 55.0, 3, seed + 21)
        h[m] += hh
    # ---------------- camisa (torso): fruncido sobre el cinturón y arrugas suaves
    m = region == R_SHIRT
    if m.any():
        Pm = P[m]
        z = Pm[:, 2]
        tc = sk.torso_coords(Pm)
        wn = WN[m]
        hh = np.zeros(m.sum())
        tuck = band(z, sk.waist_z - 0.02, sk.waist_z + 0.08, 0.04)
        phi = TAU * (tc['th'] * 0.09 + 0.004 * wn) / 0.035 * 2.5
        hh += tuck * 0.0016 * fold_profile(phi, 0.6)
        if not geo:
            hh += 0.0005 * fbm3(Pm, 45.0, 3, seed + 31)
        h[m] += hh
    if geo:
        return h * 0.55
    return h


# ------------------------------------------------------------------ costuras (para la textura)
def seam_lines(P, region, sk):
    """Distancia (m) a las costuras principales; devuelve (dist, tipo) por punto. tipo 1 = costura doble."""
    n = len(P)
    dist = np.full(n, 1.0)
    for side in ('l', 'r'):
        m = (region == R_SLEEVE) & (side_of(P) == side)
        if m.any():
            c = sk.arm_coords(P[m], side)
            d = np.full(m.sum(), 1.0)
            # costura de debajo de la manga (cara interna/posterior) y de la sisa (hombro)
            d = np.minimum(d, np.abs(wrap_pi(c['th'] - math.pi * 0.85)) * c['r'])
            d = np.minimum(d, np.abs(c['s'] + c['Lu'] * 0.97))
            # dobladillo del puño
            d = np.minimum(d, np.abs(c['s'] - c['Ll'] * 0.86))
            dist[m] = np.minimum(dist[m], d)
        m = (region == R_PANTS) & (side_of(P) == side)
        if m.any():
            c = sk.leg_coords(P[m], side)
            d = np.full(m.sum(), 1.0)
            d = np.minimum(d, np.abs(wrap_pi(c['th'] - math.pi / 2)) * c['r'])      # costura exterior
            d = np.minimum(d, np.abs(wrap_pi(c['th'] + math.pi / 2)) * c['r'])      # costura interior
            # refuerzo articulado de rodilla: costuras arriba y abajo de la rodilla, solo delante
            fr = np.abs(wrap_pi(c['th'])) < 1.3
            d = np.where(fr, np.minimum(d, np.minimum(np.abs(c['s'] + 0.085), np.abs(c['s'] - 0.07))), d)
            dist[m] = np.minimum(dist[m], d)
    m = region == R_PANTS
    if m.any():
        z = P[m, 2]
        d = np.abs(z - (sk.waist_z + 0.035))          # pretina
        d = np.minimum(d, np.abs(z - (sk.waist_z - 0.005)))
        x = P[m, 0]
        front = P[m, 1] < sk.pelvis[1]
        fly = front & (z > sk.pelvis[2] - 0.1) & (z < sk.waist_z + 0.03)
        d = np.where(fly, np.minimum(d, np.abs(x - 0.018)), d)
        dist[m] = np.minimum(dist[m], d)
    m = region == R_SHIRT
    if m.any():
        x = P[m, 0]
        tc = sk.torso_coords(P[m])
        d = np.abs(np.abs(tc['th']) - math.pi / 2) * 0.16        # costuras laterales
        dist[m] = np.minimum(dist[m], d)
    return dist


# ------------------------------------------------------------------ camuflaje
def camo_index(P, seed=3, scale=1.0):
    """Índice de mancha 0..3 (fondo, 3 manchas) de un camuflaje orgánico continuo en 3D."""
    Q = warp3(P, 4.0 * scale, 0.035, seed)
    a = fbm3(Q, 6.5 * scale, 4, seed + 1)
    b = fbm3(Q, 9.0 * scale, 4, seed + 2)
    c = fbm3(Q, 14.0 * scale, 3, seed + 3)
    idx = np.zeros(len(P), dtype=np.int64)
    idx[a > 0.10] = 1
    idx[(b > 0.18) & (a < 0.35)] = 2
    idx[c > 0.30] = 3
    return idx
