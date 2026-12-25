"""Vistas y dominios planos de la carrocería, y curvas y polígonos 2D para dibujar juntas, lunas, faros...

Una vista es una familia de rayos: a cada (u, v) le toca un punto de la chapa (`a3d`) y a cada punto su (u, v) (`uv`). Se
dibuja en la vista cómoda (alzado, planta, frontal desarrollado) y se malla en el dominio que menos deforma.
"""
import numpy as np


# --------------------------------------------------------------------------- vistas
class Vista:
    mano = 1            # +1 si (u, v) se ve al derecho desde fuera
    def rayos(self, uv):
        raise NotImplementedError

    def uv(self, P):
        raise NotImplementedError

    def a3d(self, forma, uv):
        uv = np.asarray(uv, float).reshape(-1, 2)
        O, D = self.rayos(uv)
        P, ok = forma.rayo(O, D, tmax=self.tmax, pasos=160)
        self.fallos = ~ok
        if not ok.all():                       # fuera de la silueta: el punto del rayo que pasa más cerca de la chapa
            O, D = O[~ok], D[~ok]
            t = np.linspace(0, self.tmax, 161)
            Q = O[:, None] + D[:, None] * t[None, :, None]
            f = forma.F(*Q.reshape(-1, 3).T).reshape(len(O), -1)
            P[~ok] = Q[np.arange(len(O)), np.argmax(f < f.min(axis=1)[:, None] + 0.006, axis=1)]
        return P


class Lado(Vista):
    """Alzado izquierdo (y, z); con inclina > 0 los rayos bajan desde arriba: v = z·cos - x·sin."""
    tmax = 3.0

    def __init__(self, inclina=0.0):
        a = np.radians(inclina)
        self.c, self.s = np.cos(a), np.sin(a)

    def rayos(self, uv):
        y, v = uv[:, 0], uv[:, 1]
        d = 1.6
        O = np.stack([d * self.c - v * self.s, y, v * self.c + d * self.s], 1)
        return O, np.broadcast_to(np.array([-self.c, 0, -self.s]), O.shape)

    def uv(self, P):
        return np.stack([P[:, 1], P[:, 2] * self.c - np.abs(P[:, 0]) * self.s], 1)


class Alto(Vista):
    """Planta (x, y)."""
    tmax = 2.5

    def rayos(self, uv):
        O = np.stack([uv[:, 0], uv[:, 1], np.full(len(uv), 2.3)], 1)
        return O, np.broadcast_to(np.array([0, 0, -1.0]), O.shape)

    def uv(self, P):
        return P[:, :2].copy()


class Aro(Vista):
    """Frontal (sentido = -1) o trasera (+1) desarrollada: u recorre el frente, dobla la esquina y sigue por el costado; v = z."""
    tmax = 3.0

    def __init__(self, yc, a, r, sentido):
        self.yc, self.a, self.r, self.s = yc, a, r, sentido
        self.mano = -sentido

    def rayos(self, uv):
        u, z = uv[:, 0], uv[:, 1]
        au, sg = np.abs(u), np.where(u < 0, -1.0, 1.0)
        fi = np.clip((au - self.a) / self.r, 0, np.pi / 2)
        extra = np.maximum(au - self.a - self.r * np.pi / 2, 0)
        cx = np.minimum(au, self.a)
        dx, dy = np.sin(fi), np.cos(fi)
        R = 1.7
        O = np.stack([sg * (cx + dx * R), self.yc + self.s * (dy * R) - self.s * extra, z], 1)
        D = np.stack([-sg * dx, -self.s * dy, np.zeros(len(u))], 1)
        return O, D

    def uv(self, P):
        ax, sg = np.abs(P[:, 0]), np.where(P[:, 0] < 0, -1.0, 1.0)
        dy = (P[:, 1] - self.yc) * self.s
        fi = np.arctan2(np.maximum(ax - self.a, 0), np.maximum(dy, 0))
        u = np.where(ax < self.a, ax, self.a + self.r * fi)
        u = np.where(dy < 0, self.a + self.r * np.pi / 2 - dy, u)
        return np.stack([sg * u, P[:, 2]], 1)


class Plancha(Vista):
    """Proyección perpendicular a un plano que contiene el eje x: (x, s), s hacia arriba por la luna. C = punto (y, z), ang = de la normal."""
    tmax = 3.0

    def __init__(self, y, z, ang):
        a = np.radians(ang)
        self.C = np.array([0, y, z], float)
        self.N = np.array([0, np.cos(a), np.sin(a)])
        t = np.array([0, -self.N[2], self.N[1]])
        self.T = t if t[2] > 0 else -t
        self.mano = 1 if self.N[1] < 0 else -1

    def rayos(self, uv):
        O = self.C + uv[:, :1] * np.array([1.0, 0, 0]) + uv[:, 1:2] * self.T + self.N * 1.2
        return O, np.broadcast_to(-self.N, O.shape)

    def uv(self, P):
        return np.stack([P[:, 0], (P - self.C) @ self.T], 1)


# --------------------------------------------------------------------------- curvas
def suave(pts, n=24, cierra=False):
    """Curva C2 por los puntos (spline natural por longitud de cuerda), muestreada en n puntos."""
    from .forma import Curva
    P = np.asarray(pts, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    x, y = Curva(*zip(t, P[:, 0])), Curva(*zip(t, P[:, 1]))
    s = np.linspace(0, t[-1], n)
    return np.stack([x(s), y(s)], 1)


def une(*trozos):
    """Une trozos de curva (listas de puntos) quitando puntos repetidos."""
    out = []
    for t in trozos:
        for p in np.asarray(t, float).reshape(-1, 2):
            if not out or np.hypot(*(p - out[-1])) > 1e-5:
                out.append(p)
    if np.hypot(*(out[0] - out[-1])) < 1e-5:
        out.pop()
    return np.array(out)


def redondea(pts, r=0.02, n=6, ang_min=18):
    """Redondea las esquinas de un polígono cerrado. r: uno para todas o {índice de punto: radio} (el resto, sin tocar). Los lados
    pueden ser curvas de muchos puntos: el arranque del arco se busca andando por el contorno."""
    P = np.asarray(pts, float)
    m = len(P)
    L = np.hypot(*(np.roll(P, -1, axis=0) - P).T)
    esq = []
    for i in range(m):
        ri = r.get(i, 0) if isinstance(r, dict) else r
        if ri <= 0:
            continue
        da, db = P[i - 1] - P[i], P[(i + 1) % m] - P[i]
        ang = np.arccos(np.clip(da @ db / max(np.hypot(*da) * np.hypot(*db), 1e-12), -1, 1))
        if np.degrees(np.pi - ang) >= ang_min:
            esq.append((i, ri / np.tan(ang / 2)))
    if not esq:
        return P
    S = np.concatenate([[0], np.cumsum(L)])
    tot = S[-1]

    def en(t):
        t = t % tot
        k = min(int(np.searchsorted(S, t, side="right")) - 1, m - 1)
        return P[k] + (P[(k + 1) % m] - P[k]) * ((t - S[k]) / max(L[k], 1e-12))
    pos = [S[i] for i, _ in esq]
    q = len(esq)
    # dos esquinas vecinas no se pisan
    t = [min(ti, 0.48 * ((pos[(k + 1) % q] - pos[k]) % tot or tot), 0.48 * ((pos[k] - pos[k - 1]) % tot or tot)) for k, (_, ti) in enumerate(esq)]
    out = []
    for k, (i, _) in enumerate(esq):
        p0, p1 = en(pos[k] - t[k]), en(pos[k] + t[k])
        for a in np.linspace(0, 1, n + 1):
            out.append(p0 * (1 - a) ** 2 + P[i] * 2 * a * (1 - a) + p1 * a * a)
        fin, sig = pos[k] + t[k], pos[(k + 1) % q] - t[(k + 1) % q]
        if sig <= fin:
            sig += tot
        for v in range(2 * m):
            sv = S[v % m] + (tot if v >= m else 0)
            if fin + 1e-7 < sv < sig - 1e-7:
                out.append(P[v % m])
    return np.array(out)


def area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def dist(Q, poli, cerrado=True):
    """Distancia con signo (negativa dentro) de los puntos Q al polígono; sin signo si es una línea abierta."""
    Q = np.asarray(Q, float)
    V = np.asarray(poli, float)
    B = np.roll(V, -1, axis=0) if cerrado else V[1:]
    A = V if cerrado else V[:-1]
    d2 = np.full(len(Q), 1e18)
    dentro = np.zeros(len(Q), bool)
    for a, b in zip(A, B):
        e, w = b - a, Q - a
        t = np.clip((w @ e) / max(float(e @ e), 1e-18), 0, 1)
        dx = w - t[:, None] * e
        d2 = np.minimum(d2, dx[:, 0] ** 2 + dx[:, 1] ** 2)
        if cerrado:
            c = (a[1] <= Q[:, 1]) != (b[1] <= Q[:, 1])
            den = b[1] - a[1]
            dentro ^= c & (Q[:, 0] < a[0] + (Q[:, 1] - a[1]) / (den if abs(den) > 1e-18 else 1e-18) * e[0])
    d = np.sqrt(d2)
    return np.where(dentro, -d, d) if cerrado else d
