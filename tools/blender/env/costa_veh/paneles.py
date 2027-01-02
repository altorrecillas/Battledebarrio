"""De la superficie implícita a paneles de chapa: partición plana, bordes exactos, juntas con canto rodado y mallado adaptable.

Cada panel es un trozo recortado de la superficie, como en una carrocería de verdad. La malla lleva la normal exacta de la
superficie en cada vértice, así que con pocos triángulos el reflejo sigue limpio.
"""
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from .malla import unit
from .plano import area, dist

# tolerancias por nivel: flecha de los bordes (m), lado máximo de borde, casilla mayor y menor, giro admitido (grados), canto de la junta
NIVEL = [
    dict(flecha=0.0011, tramo=0.22, casilla=0.20, minima=0.044, giro=10.0, canto=0.0016, fondo=0.004, cinta=True, pared=0.018),
    dict(flecha=0.0050, tramo=0.60, casilla=0.42, minima=0.100, giro=25.0, canto=0.0, fondo=0.004, cinta=True, pared=0.018),
    dict(flecha=0.0120, tramo=0.90, casilla=0.60, minima=0.220, giro=36.0, canto=0.0, fondo=0.0, cinta=False, pared=0.0),
]
JUNTA = 0.0034          # luz entre paneles


def niv(forma, nivel):
    """Las tolerancias de un nivel para un coche: de cerca, forma.basto las abre (la normal es exacta y el reflejo no lo nota)."""
    n = dict(NIVEL[nivel])
    if nivel == 0:
        n["giro"] *= forma.basto
        n["flecha"] *= forma.basto
    return n


# --------------------------------------------------------------------------- partición plana
def particion(poligonos, clase):
    """poligonos: {nombre: (n, 2)}; clase(conjunto de nombres que cubren un punto) -> región o None.
    Devuelve (V, {región: [lazos de índices]}): lazos con el interior a la izquierda; las regiones vecinas comparten índices."""
    vs, fs, noms = [], [], []
    for n, p in poligonos.items():
        p = np.asarray(p, float)
        if area(p) < 0:
            p = p[::-1]
        fs.append(list(range(len(vs), len(vs) + len(p))))
        vs += [Vector(q) for q in p]
        noms.append(n)
    V, _, F, _, _, orig = delaunay_2d_cdt(vs, [], fs, 1, 1e-6, True)
    V = np.array([v[:] for v in V])
    reg = {}
    for f, o in zip(F, orig):
        c = clase({noms[i] for i in o})
        if c is not None:
            reg.setdefault(c, []).append(f)
    out = {}
    for c, caras in reg.items():
        dirg = set()
        for f in caras:
            a = (V[f[1]] - V[f[0]])
            b = (V[f[2]] - V[f[0]])
            if a[0] * b[1] - a[1] * b[0] < 0:
                f = f[::-1]
            for i in range(3):
                dirg.add((f[i], f[(i + 1) % 3]))
        borde = [(a, b) for (a, b) in dirg if (b, a) not in dirg]
        sig = {}
        for a, b in borde:
            sig.setdefault(a, []).append(b)
        lazos = []
        while sig:
            a0 = next(iter(sig))
            lazo, a = [a0], a0
            while True:
                bs = sig[a]
                if len(bs) > 1 and len(lazo) > 1:                       # vértice compartido por dos lazos: gira lo más a la izquierda
                    d0 = V[a] - V[lazo[-2]]
                    g = [np.arctan2(d0[0] * e[1] - d0[1] * e[0], d0 @ e) for e in (V[b] - V[a] for b in bs)]
                    b = bs.pop(int(np.argmin(g)))
                else:
                    b = bs.pop()
                if not bs:
                    del sig[a]
                if b == a0:
                    break
                lazo.append(b)
                a = b
            if len(lazo) > 2 and abs(area(V[lazo])) > 1e-6:
                lazos.append(lazo)
        out[c] = lazos
    return V, out


def _dp(P, tol, tramo):
    """Douglas-Peucker en 3D sobre una cadena abierta, con largo máximo de tramo. Índices que se quedan."""
    n = len(P)
    queda = np.zeros(n, bool)
    queda[0] = queda[-1] = True
    pila = [(0, n - 1)]
    while pila:
        i, j = pila.pop()
        if j <= i + 1:
            continue
        a, b = P[i], P[j]
        e = b - a
        w = P[i + 1:j] - a
        t = np.clip(w @ e / max(e @ e, 1e-18), 0, 1)
        d = np.linalg.norm(w - t[:, None] * e, axis=1)
        k = int(np.argmax(d)) + i + 1
        if d[k - i - 1] > tol:
            pass
        elif np.sqrt(e @ e) > tramo:
            L = np.linalg.norm(P[i + 1:j] - a, axis=1)
            k = int(np.argmin(np.abs(L - np.sqrt(e @ e) / 2))) + i + 1
        else:
            continue
        queda[k] = True
        pila += [(i, k), (k, j)]
    return np.nonzero(queda)[0]


def densifica(poli, paso=0.012):
    """Añade puntos a los lados largos: al subirlos a la chapa la curva entre medias también cuenta."""
    P = np.asarray(poli, float)
    out = []
    for a, b in zip(P, np.roll(P, -1, axis=0)):
        n = max(1, int(np.ceil(np.hypot(*(b - a)) / paso)))
        out += [a + (b - a) * k / n for k in range(n)]
    return np.array(out)


class Red:
    """Partición subida a la chapa. Las cadenas entre nudos se simplifican UNA vez, para que dos paneles vecinos tengan el mismo
    borde. lazos[región] = [[(índice, vecino del lado que empieza ahí), ...], ...], con el interior a la izquierda visto de fuera."""

    def __init__(self, forma, vista, poligonos, clase, nivel, aristas=()):
        self.f, self.v, self.nv, self.nivel = forma, vista, niv(forma, nivel), nivel
        V, reg = particion(poligonos, clase)
        self.V = V
        if vista.mano < 0:
            reg = {r: [l[::-1] for l in ls] for r, ls in reg.items()}
        usados = sorted({i for ls in reg.values() for l in ls for i in l})
        self.P = np.full((len(V), 3), np.nan)
        self.P[usados] = vista.a3d(forma, V[usados])
        self.vec = {}
        for r, ls in reg.items():
            for l in ls:
                for a, b in zip(l, l[1:] + l[:1]):
                    self.vec[(a, b)] = r
        lados = {}
        for (a, b), r in self.vec.items():
            lados.setdefault(a, set()).add(b)
            lados.setdefault(b, set()).add(a)
        nudo = set()
        for a, bs in lados.items():
            if len(bs) != 2:
                nudo.add(a)
                continue
            p, q = bs
            d0, d1 = unit(self.P[a] - self.P[p]), unit(self.P[q] - self.P[a])
            pares = [{self.vec.get((x, a)), self.vec.get((a, x))} for x in (p, q)]
            if d0 @ d1 < 0.82 or pares[0] != pares[1]:
                nudo.add(a)
        self.cache = {}
        # donde una arista de la chapa cruza un borde tiene que haber un vértice: si no, el reflejo se quiebra al llegar a la junta
        self.fijos = set()
        ids = np.array(usados)
        for g in aristas:
            d = np.full(len(ids), 9.0)
            cerca = np.nonzero(((V[ids] > np.min(g, 0) - 0.02) & (V[ids] < np.max(g, 0) + 0.02)).all(1))[0]
            if len(cerca):
                d[cerca] = dist(V[ids[cerca]], g, cerrado=False)
            for r, ls in reg.items():
                for l in ls:
                    dl = d[np.searchsorted(ids, l)]
                    m = (dl < 0.005) & (dl <= np.roll(dl, 1)) & (dl <= np.roll(dl, -1))
                    self.fijos |= {l[i] for i in np.nonzero(m)[0]}
        self.lazos = {r: [self._simplifica(l, nudo) for l in ls] for r, ls in reg.items()}

    def _simplifica(self, l, nudo):
        k = [i for i, a in enumerate(l) if a in nudo]
        if len(k) < 2:                                               # lazo sin nudos: se corta por dos sitios fijos
            i0 = k[0] if k else int(np.argmin(l))
            l = l[i0:] + l[:i0]
            m = len(l)
            j = min(range(max(1, m // 3), max(2, m - m // 3)), key=lambda q: l[q])
            k = [0, j]
        out = []
        for i, a in enumerate(k):
            b = k[(i + 1) % len(k)]
            c = l[a:b + 1] if b > a else l[a:] + l[:b + 1]
            inv = c[0] > c[-1]
            c2 = c[::-1] if inv else c
            cl = (c2[0], c2[1], c2[-1], len(c2))
            if cl not in self.cache:
                eje = np.abs(self.P[c2][:, 0]).max() < 3e-4             # en el eje no hay junta que lo disimule: más fino
                self.cache[cl] = self._trozos(c2, self.nv["flecha"] * (0.25 if eje and self.nivel == 0 else 1), self.nv["tramo"] * (0.5 if eje and self.nivel == 0 else 1))
            sm = self.cache[cl]
            vecino = self.vec.get((c[1], c[0]))
            out += [(q, vecino) for q in (sm[::-1] if inv else sm)[:-1]]
        return out

    def _trozos(self, c, flecha, tramo):
        k = [0] + [i for i in range(1, len(c) - 1) if c[i] in self.fijos] + [len(c) - 1]
        out = []
        for a, b in zip(k, k[1:]):
            t = c[a:b + 1]
            out += [t[q] for q in _dp(self.P[t], flecha, tramo)][:-1]
        return out + [c[-1]]

    def cadenas(self, region):
        """Tramos de borde con chapa vecina: [(puntos 3D, vecino)], para las cintas oscuras del fondo de las juntas."""
        for l in self.lazos.get(region, []):
            i0 = next((i for i in range(len(l)) if l[i][1] != l[i - 1][1]), 0)
            l = l[i0:] + l[:i0]
            i = 0
            while i < len(l):
                j = i
                while j + 1 < len(l) and l[j + 1][1] == l[i][1]:
                    j += 1
                ids = [q for q, _ in l[i:j + 1]] + [l[(j + 1) % len(l)][0]]
                yield ids, l[i][1]
                i = j + 1


# --------------------------------------------------------------------------- mallado
def encoge(forma, vista, P, N, d):
    """Mete un borde (lazo 3D con el interior a la izquierda) hacia dentro por la chapa: d[i] metros en el lado i → i+1.
    Devuelve (P2, b, k): b = dirección saliente en cada vértice y k = lo que hay que alargarla para guardar la distancia."""
    d = np.broadcast_to(np.asarray(d, float), (len(P),))
    t1 = unit(np.roll(P, -1, axis=0) - P)
    t0 = np.roll(t1, 1, axis=0)
    b0, b1 = unit(np.cross(t0, N)), unit(np.cross(t1, N))
    b = unit(b0 + b1)
    c = np.einsum("ij,ij->i", b0, b1)
    k = 1 / np.clip(np.einsum("ij,ij->i", b, b1), 0.45, 1)
    if not np.any(d):
        return P, b, k
    d0, d1 = np.roll(d, 1), d
    # desplazamiento que deja la distancia d0 al lado anterior y d1 al siguiente
    s2 = np.maximum(1 - c * c, 1e-9)
    A, B = (d0 - c * d1) / s2, (d1 - c * d0) / s2
    M = -(b0 * A[:, None] + b1 * B[:, None])
    recto = s2 < 0.02
    M[recto] = -(b * ((d0 + d1) / 2 * k)[:, None])[recto]
    m = np.linalg.norm(M, axis=1)
    lim = 2.2 * np.maximum(np.abs(d0), np.abs(d1))
    M *= np.minimum(1, lim / np.maximum(m, 1e-12))[:, None]
    uv = vista.uv(P + M)
    P2 = vista.a3d(forma, uv)
    quieto = (d0 == 0) & (d1 == 0)
    P2[quieto] = P[quieto]
    return P2, b, k


def puntos_dentro(forma, vista, lazos_uv, nv, guias=(), forma_suave=None):
    """Puntos interiores en un árbol de casillas que se parte donde la normal gira más de lo admitido; las guías (aristas) aparte."""
    fs = forma_suave or forma
    todo = np.concatenate(lazos_uv)
    lo, hi = todo.min(0), todo.max(0)
    h = nv["casilla"]
    # casillas de partida centradas en el panel
    n = np.maximum(np.ceil((hi - lo) / h).astype(int), 1)
    ex = (n * h - (hi - lo)) / 2
    o = lo - ex

    def dd(Q):
        d = np.full(len(Q), -1e9)
        dentro = np.zeros(len(Q), bool)
        dm = np.full(len(Q), 1e9)
        for l in lazos_uv:
            e = dist(Q, l)
            dm = np.minimum(dm, np.abs(e))
            dentro ^= e < 0
        return np.where(dentro, -dm, dm)
    cel = [(o[0] + i * h, o[1] + j * h, h) for i in range(n[0]) for j in range(n[1])]
    pts = {}
    while cel:
        C = np.array(cel)
        cen = C[:, :2] + C[:, 2:] / 2
        d = dd(cen)
        viva = d < C[:, 2] * 0.75
        C, cen, d = C[viva], cen[viva], d[viva]
        if not len(C):
            break
        lado = C[:, 2]
        # nueve muestras de normal por casilla
        g = np.array([[0, 0], [1, 0], [0, 1], [1, 1], [0.5, 0.5], [0.5, 0], [0, 0.5], [1, 0.5], [0.5, 1]])
        Q = (C[:, None, :2] + g[None] * C[:, None, 2:]).reshape(-1, 2)
        O, D = vista.rayos(Q)
        P, ok = fs.rayo(O, D, tmax=vista.tmax, pasos=120, afina=12)
        N = fs.normal(P)
        N[~ok] = np.nan
        dq = dd(Q) < 0.02
        N[~dq] = np.nan
        N = N.reshape(len(C), 9, 3)
        with np.errstate(invalid="ignore"):
            m = np.nanmean(N, axis=1)
            m = unit(m)
            giro = np.degrees(np.arccos(np.clip(np.nanmin(np.einsum("ijk,ik->ij", N, m), axis=1), -1, 1)))
        giro = np.nan_to_num(giro) * 2
        parte = (giro > nv["giro"]) & (lado > nv["minima"] * 1.9)
        cel = []
        for (x, y, s), p in zip(C, parte):
            if p:
                cel += [(x + a * s / 2, y + b * s / 2, s / 2) for a in (0, 1) for b in (0, 1)]
            else:
                for a in (0, 1):
                    for b in (0, 1):
                        k = (round((x + a * s) * 1e5), round((y + b * s) * 1e5))
                        pts[k] = min(pts.get(k, 9), s)
    out = np.zeros((0, 2))
    if pts:
        Q = np.array(list(pts)) / 1e5
        s = np.array(list(pts.values()))
        bien = dd(Q) < -0.42 * s
        for gl in guias:
            bien &= dist(Q, gl, cerrado=False) > 0.40 * s
        out = Q[bien]
    gs = []
    for gl in guias:
        d = dd(gl)
        ok = d < -0.008
        # tramos seguidos dentro del panel
        i = 0
        while i < len(gl):
            if not ok[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(gl) and ok[j + 1]:
                j += 1
            t = gl[i:j + 1]
            # la arista llega hasta casi tocar el borde, donde la espera su vértice fijo
            for p, q, pon in ((i, i - 1, 0), (j, j + 1, len(t))):
                if 0 <= q < len(gl):
                    e = gl[p] + (gl[q] - gl[p]) * np.linspace(0, 1, 41)[:, None]
                    k = int(np.argmax(dd(e) > -0.009)) - 1
                    if k > 1:
                        t = np.insert(t, pon if pon == 0 else len(t), e[k], axis=0)
            if len(t) > 1:
                gs.append(t)
            i = j + 1
    return out, gs


def tesela(forma, vista, lazos3d, nivel, guias=(), forma_suave=None, metros=None):
    """Malla el interior de un panel cuyos bordes (3D, sobre la chapa) son lazos3d. Devuelve (P, N, uv, T): los primeros vértices son
    los de los bordes, en orden."""
    nv = niv(forma, nivel)
    lu = [vista.uv(l) for l in lazos3d]
    dentro, gs = puntos_dentro(forma, vista, lu, nv, guias, forma_suave)
    vs, ed = [], []
    for l in lu:
        i0 = len(vs)
        vs += list(l)
        ed += [(i0 + i, i0 + (i + 1) % len(l)) for i in range(len(l))]
    nb = len(vs)
    for g in gs:
        i0 = len(vs)
        vs += list(g)
        ed += [(i0 + i, i0 + i + 1) for i in range(len(g) - 1)]
    vs += list(dentro)
    V, _, F, ov, _, _ = delaunay_2d_cdt([Vector(q) for q in vs], ed, [], 0, 1e-7, True)
    V = np.array([v[:] for v in V])
    # fuera las caras que no están dentro (centro contra los lazos)
    F = np.array([f for f in F if len(f) == 3], int)
    c = V[F].mean(1)
    den = np.zeros(len(c), bool)
    for l in lu:
        den ^= dist(c, l) < 0
    F = F[den]
    a, b = V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
    neg = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0] < 0
    F[neg] = F[neg][:, ::-1]
    # posiciones: las de los bordes tal cual; las demás, con su rayo
    P = np.zeros((len(V), 3))
    fijo = np.zeros(len(V), bool)
    B = np.concatenate(lazos3d)
    idx = np.full(nb, -1)
    for i, os_ in enumerate(ov):
        for o in os_:
            if o < nb:
                P[i] = B[o]
                fijo[i] = True
                idx[o] = i
    if (~fijo).any():
        P[~fijo] = vista.a3d(forma, V[~fijo])
    N = forma.normal(P)
    # orientación: hacia fuera
    g = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if np.sum(np.einsum("ij,ij->i", g, N[F].sum(1))) < 0:
        F = F[:, ::-1]
    return P, N, V, F, idx
