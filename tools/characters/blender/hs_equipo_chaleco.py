# Battle de Barrio - equipo táctico: portaplacas (bolsas delantera y trasera, hombreras, faja) y mochila de asalto.
# La placa es rígida: la bolsa tiene SU forma (curva suave de placa balística, esquinas de tirador) y se apoya en el
# pecho con la inclinación que deja menos hueco; nunca copia los bultos del cuerpo.
import math
import numpy as np
from hs_equipo_lib import *


class Placa:
    def __init__(self, cu, lado, zt, H, W0=.140, Wt=.094, ch=.088, Text=.020, Tint=.011, R=.40, hueco=.004):
        """lado −1 = delante, +1 = detrás. zt = altura del borde de arriba, H = alto, W0/Wt = medio ancho abajo/arriba."""
        self.lado, self.H, self.W0, self.Wt, self.ch, self.Text, self.Tint, self.R = lado, H, W0, Wt, ch, Text, Tint, R
        th = np.linspace(-1.15, 1.15, 81) + (0 if lado < 0 else math.pi)
        z = np.arange(zt - H, zt + .001, .01)
        TH, Z = np.meshgrid(th, z, indexing='ij')
        B = cu.tronco.punto(TH, Z).reshape(-1, 3)
        mejor = None
        for g in np.arange(3, 13.1, .5):
            al = math.radians(g)
            X = np.array([-lado, 0, 0], float)
            up = np.array([0, -lado * math.sin(al), math.cos(al)])
            n = np.cross(X, up)
            O = np.array([0, 0, zt]) - up * H
            d = B - O
            a, b = d @ X, d @ up
            m = (np.abs(a) < self.ancho(np.clip(b, 0, H)) - .004) & (b > 0) & (b < H)
            prof = d @ n + R * (1 - np.cos(np.clip(a / R, -1, 1)))
            k = prof[m].max() + Tint + hueco
            peso = .25 + 1.5 * np.clip(b[m] / H, 0, 1)                # cuelga de los hombros: arriba se pega más
            coste = ((k - prof[m]) * peso).mean()
            if mejor is None or coste < mejor[0]:
                mejor = (coste, g, X, up, n, O + n * k)
        _, self.grados, self.X, self.up, self.n, self.O = mejor
        self._asienta(cu)
        self.media = Sup(self._media, eps=.001)
        self.ext = Sup(lambda a, b: self._media(a, b) + self._nor(a, b) * self.h_ext(a, b)[..., None], eps=.0015)
        self.plana = Sup(lambda a, b: self._media(a, b) + self._nor(a, b) * self.Text, eps=.0015)     # para coser encima

    def _asienta(self, cu, ls=.004):
        """La bolsa no es una tabla: se comba a lo alto y a lo ancho hasta apoyar en la camisa. Por fila, D(a) = d0 + c·(a/.13)²
        es lo que se acerca al cuerpo; self.holg guarda lo que aún queda, que lo llena la espuma de dentro."""
        self.bs, self.d0, self.dc = np.array([0, self.H]), np.zeros(2), np.zeros(2)
        bs, as_ = np.linspace(.004, self.H - .004, 36), np.linspace(-1, 1, 25)
        G = np.full((36, 25), np.nan)
        for i, b in enumerate(bs):
            for j, a in enumerate(as_ * (self.ancho(b) + .002)):
                P, N = self._media(np.float64(a), np.float64(b)), self._nor(np.float64(a), np.float64(b))
                h = cu.rayo(P + N * .03, -N, .16, cu.bvh_tronco)
                if h is not None:
                    G[i, j] = np.linalg.norm(h[0] - P - N * .03) - .03 - self.Tint
            m = np.isnan(G[i])
            G[i, m] = np.interp(as_[m], as_[~m], G[i, ~m]) if (~m).any() else .02
        X2 = (as_[None] * self.ancho(bs)[:, None] / .13) ** 2
        cs = np.linspace(-.010, .020, 31)
        d0 = (G[:, None] - cs[None, :, None] * X2[:, None]).min(2) - ls                 # lo más que puede acercarse con cada curvatura
        k = (d0 + cs[None] * .55).argmax(1)
        d0, dc = d0[np.arange(36), k], cs[k]
        gs = lambda v, s: (lambda W: W @ v / W.sum(1))(np.exp(-.5 * ((bs[:, None] - bs[None]) / s) ** 2))
        dc = gs(dc, .030)
        d0 = (G - dc[:, None] * X2).min(1) - ls
        d0 = gs(np.minimum(d0, gs(d0, .02)), .026)
        for _ in range(8):                                                               # como mucho 3 mm metida en la tela (no se ve)
            mal = np.maximum(d0 - ((G - dc[:, None] * X2).min(1) + .003), 0)
            d0 = d0 - (np.exp(-.5 * ((bs[:, None] - bs[None]) / .02) ** 2) * mal[None]).max(1)
        d0 = gs(d0, .012)
        self.bs, self.d0, self.dc, self.as_ = bs, d0, dc, as_
        self.holg = suaviza((G - d0[:, None] - dc[:, None] * X2)[..., None], 2)[..., 0]
        print('   placa %s: se acerca %.0f-%.0f mm; aire que queda en los bordes: med %.0f, máx %.0f mm' % (
            'delantera' if self.lado < 0 else 'trasera', d0.min() * 1e3, (d0 + dc).max() * 1e3, np.median(np.r_[self.holg[:, 0], self.holg[:, -1], self.holg[-1]]) * 1e3,
            np.max(np.r_[self.holg[:, 0], self.holg[:, -1], self.holg[-1]]) * 1e3))

    def _cerca(self, a, b):
        def f(v):
            q = np.interp(b, self.bs, v)
            q = q + np.where(b > self.bs[-1], (b - self.bs[-1]) * (v[-1] - v[-2]) / (self.bs[-1] - self.bs[-2]), 0)
            return q + np.where(b < self.bs[0], (b - self.bs[0]) * (v[1] - v[0]) / (self.bs[1] - self.bs[0]), 0)
        return f(self.d0) + f(self.dc) * (a / .13) ** 2

    def espuma(self, a, b):
        """Grueso del acolchado de dentro: llega a la camisa."""
        x = np.clip((np.clip(a / np.maximum(self.ancho(b), 1e-6), -1, 1) + 1) * 12, 0, 23.999)
        y = np.clip((b - self.bs[0]) / (self.bs[1] - self.bs[0]), 0, 34.999)
        i, j = y.astype(int), x.astype(int)
        u, v = y - i, x - j
        g = self.holg
        q = (g[i, j] * (1 - u) + g[i + 1, j] * u) * (1 - v) + (g[i, j + 1] * (1 - u) + g[i + 1, j + 1] * u) * v
        return self.Tint + np.clip(q - .001, 0, .024)

    def _media(self, a, b):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
        R = self.R
        return self.O + (R * np.sin(a / R))[..., None] * self.X + b[..., None] * self.up - (R * (1 - np.cos(a / R)) + self._cerca(a, b))[..., None] * self.n

    def _nor(self, a, b):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
        e = .004
        return unit(np.cross(self._media(a + e, b) - self._media(a - e, b), self._media(a, b + e) - self._media(a, b - e)))

    def ancho(self, b):
        """Medio ancho de la bolsa a la altura b (esquinas de tirador arriba, redondas abajo)."""
        b = np.asarray(b, float)
        H, r, rt = self.H, .024, .014
        w = self.W0 + (self.Wt - self.W0) * np.clip((b - (H - self.ch)) / self.ch, 0, 1) ** 1.12
        w = w - r * (1 - np.sqrt(np.clip(1 - np.clip(1 - b / r, 0, 1) ** 2, 0, 1)))
        return w - rt * (1 - np.sqrt(np.clip(1 - np.clip(1 - (H - b) / rt, 0, 1) ** 2, 0, 1)))

    def sitio(self, a, b, h=.0008, alto=0.0):
        """Matriz para coser algo encima: x = ancho, y = arriba, z = hacia fuera, sobre la cara plana de la bolsa.
        alto: lo que mide la pieza; si es rígida, se apoya en la cuerda de su tramo y se separa lo justo para no hundirse."""
        a, b = np.float64(a), np.float64(b)
        t = np.linspace(b, b + max(alto, .002), 25)
        t = t[(t > .012) & (t < self.H - .012)] if alto else t
        Q = self._media(np.full(len(t), a), t) + self._nor(np.full(len(t), a), t) * self.Text
        y = unit(Q[-1] - Q[0])
        n = self._nor(a, .5 * (t[0] + t[-1]))
        n = unit(n - (n @ y) * y)
        P = Q[0] + y * (b - t[0])
        return mat4(P + n * (h + (((Q - P) @ n).max() * .75 if alto else 0)), np.cross(y, n), y, n)

    def dist(self, a, b):
        w = self.ancho(b)
        return np.minimum(np.minimum((w - np.abs(a)) * .94, b), self.H - b)

    def h_ext(self, a, b):
        return self.Text * perfil_borde(np.maximum(self.dist(a, b), 0), .020, 2.1)

    def contorno_ab(self, sangra=0.0):
        b = np.concatenate([self.H * .5 * (1 - np.cos(np.linspace(0, math.pi, 160)))])
        w = self.ancho(b) - sangra
        b2 = np.clip(b, sangra, self.H - sangra)
        der = np.stack([w, b2], 1)
        izq = np.stack([-w, b2], 1)[::-1]
        return np.concatenate([der, izq])

    def malla_alta(self, A, semilla=0, dorso='malla3d'):
        s = np.sin(np.linspace(-math.pi / 2, math.pi / 2, 210))
        s = np.sign(s) * (1 - (1 - np.abs(s)) ** 1.0)
        t = .5 * (1 - np.cos(np.linspace(0, math.pi, 230)))
        SS, TT = np.meshgrid(s, t, indexing='ij')
        b = TT * self.H
        a = SS * self.ancho(b)
        d = self.dist(a, b)
        per = np.arctan2(a, b - self.H / 2)
        h = self.h_ext(a, b)
        h = h + .0013 * fbm(a * 20, b * 15, 1, seed=semilla) * sstep(0, .03, d)
        h = h + .0011 * np.exp(-((d - .016) / .007) ** 2) * np.sin(per * 58 + 4 * fbm(a * 30, b * 30, 2, seed=semilla + 1))
        h = h - .0010 * np.exp(-((d - .0125) / .0014) ** 2)
        P = self._media(a, b) + self._nor(a, b) * h[..., None]
        A.rejilla(P, 'cordura', ua=s * self.W0, ub=t * self.H)
        # cara de dentro: malla 3D acolchada con canales verticales
        hi = self.espuma(a, b) * perfil_borde(d, .013, 2.1) * (1 - .22 * np.exp(-((np.abs(((a / .062) + .5) % 1 - .5) - .5) / .07) ** 2))
        A.rejilla(self._media(a, b) - self._nor(a, b) * hi[..., None], dorso, ua=s * self.W0, ub=t * self.H, gira=True)
        # ribete alrededor del canto y dos pespuntes
        P, D, N = contorno(self.media, self.contorno_ab())
        ribete(A, P, D, w=.011, bulto=.0024)
        for g in (.0125, .0205):
            c = self.contorno_ab(g)
            costura(A, self.ext, c, cerrado=True, alto=.0001 if g > .015 else -.0004)

    def malla_baja(self, B, filas=(), nb=(), dens=1.0, amax=.118, w=.0252):
        s = np.array([-1, -.965, -.88, -.45, 0, .45, .88, .965, 1.0])
        H = self.H
        b = lin_filas_([0, .0035, .013, H * .3, H * .5, H - self.ch, H - self.ch * .5, H - .013, H - .0035, H, *nb], filas, w)
        SS, BB = np.meshgrid(s, b, indexing='ij')
        a = SS * (self.ancho(BB) + .0018)
        h = self.h_ext(a * .985, np.clip(BB, .0002, H - .0002)) + .0008
        for y in filas:
            h = np.where((np.abs(BB - y) < w / 2 + 1e-6) & (np.abs(a) < amax), h + .0018, h)
        h[0], h[-1] = 0, 0
        h[:, 0], h[:, -1] = 0, 0
        P = self._media(a, BB) + self._nor(a, BB) * h[..., None]
        P[:, 0] -= self.up * .0018
        P[:, -1] += self.up * .0018
        B.rejilla(P, s * self.W0, b, dens=dens)
        # dorso (casi nunca se ve): menos cortes y menos textura
        s2, b2 = np.array([-1, -.92, 0, .92, 1.0]), [0.0]
        for y in b[1:-1]:                                   # las mismas alturas que por fuera: el canto coincide y no se abre una rendija
            if (y - b2[-1] > .020 or len(b2) == 1 and y > .009) and H - y > .009:
                b2.append(y)
        b2 = np.array(b2 + [H])
        SS, BB = np.meshgrid(s2, b2, indexing='ij')
        a = SS * (self.ancho(BB) + .0018)
        hi = self.espuma(a, BB) * perfil_borde(np.maximum(self.dist(a * .985, np.clip(BB, .0002, H - .0002)), 0), .010, 2.1)
        hi[0], hi[-1], hi[:, 0], hi[:, -1] = 0, 0, 0, 0
        P = self._media(a, BB) - self._nor(a, BB) * hi[..., None]
        P[:, 0] -= self.up * .0018
        P[:, -1] += self.up * .0018
        B.rejilla(P, s2 * self.W0, b2, gira=True, dens=dens * .4)


def lin_filas_(bordes, filas, w=.0252):
    b = list(bordes)
    for y in filas:
        b = [x for x in b if not (y - w / 2 - .003 < x < y + w / 2 + .003)] + [y - w / 2 - .0009, y - w / 2, y + w / 2, y + w / 2 + .0009]
    return np.array(sorted(set(b)))


def parche(A, S, a0, a1, b0, b1, semilla=0, base=.0015):
    """Parche liso de tela con canto bordado (sin dibujo ni texto)."""
    capa(A, S, lineas(a0, a1, .003, .001), lineas(b0, b1, .003, .001),
         lambda a, b: .0014 + .0002 * np.sin(a * 2600) * np.sin(b * 2600) + .0005 * fbm(a * 40, b * 40, 1, seed=semilla), 'parche', r=.0008, base=base)
    m = .0015
    costura(A, S, [(a0 + m, b0 + m), (a1 - m, b0 + m), (a1 - m, b1 - m), (a0 + m, b1 - m)], cerrado=True, alto=base + .0015, paso=.0016, largo=.0024, r=.00055, mat='parche')


def cincha_x(A, S, a, b0, b1, w=.025, base=.0009):
    """Cincha vertical cosida con caja y aspa."""
    capa(A, S, a + w / 2 * np.array([-1, -.97, -.93, -.85, -.5, 0, .5, .85, .93, .97, 1]), lineas(b0, b1, .004, .001), .0015, 'cincha', r=.0007, base=base)
    x, y0, y1 = w / 2 - .003, b0 + .003, min(b1 - .003, b0 + .028)
    for c in ([(a - x, y0), (a + x, y0), (a + x, y1), (a - x, y1), (a - x, y0)], [(a - x, y0), (a + x, y1)], [(a + x, y0), (a - x, y1)]):
        costura(A, S, c, alto=base + .0016)


def placa_delantera(cu, zt=1.436, H=.350):
    p = Placa(cu, -1, zt, H)
    A, B = Alta(), Baja()
    p.malla_alta(A, semilla=2)
    S = p.plana
    filas = [.034, .0848, .1356, .1864]
    for y in filas:
        molle(A, S, -.1143, .1143, y)
    lazos(A, S, -.100, .100, H - .128, H - .052)
    parche(A, S, -.088, -.020, H - .116, H - .072, 4, base=.0024)
    parche(A, S, .018, .086, H - .102, H - .078, 5, base=.0024)
    for s in (-1, 1):
        cincha_x(A, S, s * .070, H - .049, H - .019, w=.036)
    p.malla_baja(B, filas=filas, nb=(H - .128, H - .052))
    return p, A, B


def placa_trasera(cu, zt=1.455, H=.362):
    p = Placa(cu, +1, zt, H, W0=.142, Wt=.098, ch=.080)
    A, B = Alta(), Baja()
    p.malla_alta(A, semilla=7)
    S = p.plana
    filas = [.034 + .0508 * k for k in range(5)]
    for y in filas:
        molle(A, S, -.1143, .1143, y)
    lazos(A, S, -.090, .090, H - .104, H - .046)
    parche(A, S, -.046, .046, H - .092, H - .058, 14, base=.0024)
    for s in (-1, 1):
        cincha_x(A, S, s * .072, H - .045, H - .019, w=.036)
    # asa de arrastre: cincha doble en arco, cosida con aspas
    P0 = [S.ev(np.float64(a), np.float64(b)) for a, b in ((-.044, H - .030), (-.040, H - .018), (-.026, H - .010), (0, H - .007), (.026, H - .010), (.040, H - .018), (.044, H - .030))]
    al = [.002, .005, .011, .014, .011, .005, .002]
    c = camino(np.array([q + n * h for (q, n), h in zip(P0, al)]), .002, suav=3)
    N = np.array([S.ev(np.float64(0), np.float64(H - .02))[1]] * len(c)) + np.stack([c[:, 0] * -8, 0 * c[:, 0], 0 * c[:, 0]], 1)
    cinta(A, c, N, .030, .0032, 'cincha', borde=.004)
    k = np.linspace(0, len(c) - 1, 9).astype(int)
    p.malla_baja(B, filas=filas, nb=(H - .104, H - .046))
    B.cinta(c[k], N[k], .0305, .0036, dorso=True)
    return p, A, B


# ------------------------------------------------------------------ hombreras
def hombrera(cu, pd, pt, s):
    """Tirante acolchado del borde de arriba de la placa delantera al de la trasera, tenso sobre el trapecio. s = ±1 (lado +X)."""
    xa, xt = .073, .108
    d0, d1 = pd.media.ev(np.float64(s * xa), np.float64(pd.H - .030)), pt.media.ev(np.float64(-s * (xa + .001)), np.float64(pt.H - .030))
    a0, a1 = pd.media.ev(np.float64(s * xa), np.float64(pd.H + .001)), pt.media.ev(np.float64(-s * (xa + .001)), np.float64(pt.H + .001))
    p0, p1 = a0[0], a1[0]
    # perfil del hombro en el plano del tirante: rayos hacia el cuerpo desde fuera
    c = np.array([0, .5 * (p0[1] + p1[1]), cu.cruce_z - .16])
    pts, alt = [], []
    for ph in np.linspace(-80, 80, 49):
        r = math.radians(ph)
        d = np.array([0, math.sin(r), math.cos(r)])
        fila = []
        for dx in (-.026, 0, .026):
            x = xa + (xt - xa) * math.cos(r) ** .6
            h = cu.rayo(np.array([s * (x + dx), 0, 0]) + c * [0, 1, 1] + d * .5, -d, 1.0)
            fila.append((h[0] - c) @ d if h is not None else .1)
        pts.append((r, fila))
    r = np.array([q[0] for q in pts])
    F = np.array([q[1] for q in pts])
    F = suaviza(F[:, :, None], 3)[:, :, 0]
    med = F.max(axis=1) * .5 + F[:, 1] * .5 + .0085
    yz = np.stack([c[1] + np.sin(r) * med, c[2] + np.cos(r) * med], 1)
    m = (yz[:, 1] > min(p0[2], p1[2]) + .012)
    todo = np.vstack([[p0[1], p0[2]], yz[m], [p1[1], p1[2]]])
    h = goma2d(todo)
    # cadena superior: de p0 (delante) a p1 (detrás)
    i0 = np.argmin(np.hypot(h[:, 0] - p0[1], h[:, 1] - p0[2]))
    i1 = np.argmin(np.hypot(h[:, 0] - p1[1], h[:, 1] - p1[2]))
    sec = np.arange(len(h))
    cad = np.roll(h, -i1, axis=0)[:((i0 - i1) % len(h)) + 1][::-1]
    if cad[:, 1].max() < h[:, 1].max() - 1e-6:
        cad = np.roll(h, -i0, axis=0)[:((i1 - i0) % len(h)) + 1]
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(cad, axis=0), axis=1))])
    q = np.linspace(0, t[-1], 90)
    cad = np.stack([np.interp(q, t, cad[:, 0]), np.interp(q, t, cad[:, 1])], 1)
    u = q / t[-1]
    x = s * (xa + (xt - xa) * np.sin(u * math.pi) ** .7)
    C = np.column_stack([x, cad])
    for _ in range(14):
        C[1:-1] = .25 * C[:-2] + .5 * C[1:-1] + .25 * C[2:]
    # inclinación lateral: la del trapecio bajo el tirante
    ang = np.arctan2(C[:, 1] - c[1], C[:, 2] - c[2])
    pen = np.interp(ang, r, (F[:, 2] - F[:, 0]) / .052)               # subida por metro hacia fuera (negativa: cae)
    pen = suaviza(np.clip(pen, -.75, .1)[:, None, None], 8)[:, 0, 0] * np.sin(u * math.pi) ** .5
    rad = unit(np.column_stack([np.zeros(90), C[:, 1] - c[1], C[:, 2] - c[2]]))
    N = unit(rad - np.column_stack([s * pen, np.zeros(90), np.zeros(90)]))
    N[0], N[-1] = a0[1], a1[1]
    N = unit(suaviza(N[:, None], 6)[:, 0])
    # cabos metidos en la bolsa: rectos hacia abajo por el plano medio de la placa
    C[0], C[-1] = p0, p1
    C = np.vstack([d0[0], .5 * (d0[0] + p0), C[0:], .5 * (d1[0] + p1), d1[0]])
    N = np.vstack([a0[1], a0[1], N, a1[1], a1[1]])
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    q = np.linspace(0, s_[-1], 90)
    C = np.stack([np.interp(q, s_, C[:, k]) for k in range(3)], 1)
    N = unit(np.stack([np.interp(q, s_, N[:, k]) for k in range(3)], 1))
    for _ in range(2):
        C[1:-1] = .25 * C[:-2] + .5 * C[1:-1] + .25 * C[2:]
    N = unit(suaviza(N[:, None], 3)[:, 0])
    return C, N, q / s_[-1]


def hombreras(cu, pd, pt):
    """Almohadilla fina (6 mm) y blanda sobre la cincha: se estrecha hacia los cabos, donde muere contra la cincha, y cae por el lado de fuera
    hasta tocar la camisa, como un paño apoyado en el trapecio y no como un taco recto."""
    C, N, u = hombrera(cu, pd, pt, 1)
    T, NN, Bn = marcos(C, N)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    ini, fin = .235, .775
    fuera = 1.0 if Bn[45][0] > 0 else -1.0                              # signo de b del lado de fuera (hacia el brazo)
    tau = lambda t: np.clip((t - ini) / (fin - ini), 0, 1)
    # ancho: 40 mm en los cabos (la cincha es de 38) y 68 mm sobre el hombro, con 9 mm más por fuera que por dentro
    lleno = lambda t: sstep(0, .34, tau(t)) * sstep(1, .66, tau(t))
    wm = lambda t: (.0205 + .0135 * lleno(t)) * np.sqrt(np.clip(1 - np.clip((np.abs(2 * tau(t) - 1) - .925) / .075, 0, 1) ** 2 * .62, 0, 1))
    wd = lambda t: .0045 * lleno(t)
    lat = lambda t, b: b * wm(t) + fuera * wd(t) * b * b                  # metros desde el eje de la cincha

    # cuánto baja cada punto hasta apoyar en la camisa: rayos a lo largo de la normal, a 21 anchuras
    nk, nb_ = 34, 21
    ks, bs = np.linspace(0, 1, nk), np.linspace(-1, 1, nb_)
    hue = np.zeros((nk, nb_))
    for i, t_ in enumerate(ks):
        j = min(int(t_ * 89), 89)
        for q, b_ in enumerate(bs):
            p = C[j] + Bn[j] * float(lat(np.float64(t_), np.float64(b_)))
            h = cu.rayo(p + NN[j] * .012, -NN[j], .09)
            hue[i, q] = .030 if h is None else (p - h[0]) @ NN[j]
    hue = suaviza(hue[..., None], 2)[..., 0]
    borde = np.abs(bs)[None]
    cabo = (sstep(ini - .03, ini + .10, ks) * sstep(fin + .03, fin - .10, ks))[:, None]
    # el centro va tenso con la cincha; hacia los bordes el paño se rinde y se tumba: del todo por fuera, a medias por dentro
    ext = (bs * fuera > 0)[None]
    caida = np.clip(hue - .0042, 0, .040) * np.where(ext, sstep(.18, .96, borde), .70 * sstep(.30, 1.0, borde)) * (.35 + .65 * cabo)
    caida = suaviza(caida[..., None], 2)[..., 0]
    hol = np.clip(suaviza((hue - caida)[..., None], 1)[..., 0] - .0012, .0010, .0060) * (.30 + .70 * cabo)      # espuma de debajo

    def cede(a, b, M=caida):
        x, y = np.clip(a / L[-1], 0, 1) * (nk - 1), (np.clip(b, -1, 1) + 1) * (nb_ - 1) / 2
        i, j = np.clip(np.floor(x).astype(int), 0, nk - 2), np.clip(np.floor(y).astype(int), 0, nb_ - 2)
        u_, v_ = x - i, y - j
        return (M[i, j] * (1 - u_) + M[i + 1, j] * u_) * (1 - v_) + (M[i, j + 1] * (1 - u_) + M[i + 1, j + 1] * u_) * v_

    def fn(a, b):
        k = np.clip(a / L[-1], 0, 1) * 89
        i = np.clip(np.floor(k).astype(int), 0, 88)
        g = (k - i)[..., None]
        P = C[i] * (1 - g) + C[i + 1] * g + (a - np.clip(a, 0, L[-1]))[..., None] * T[i]
        n = NN[i] * (1 - g) + NN[i + 1] * g
        bb = Bn[i] * (1 - g) + Bn[i + 1] * g
        y = lat(a / L[-1], b)
        return P + bb * y[..., None] - n * (1.6 * y ** 2 + cede(a, b))[..., None]
    S = Sup(fn, eps=.0012)
    A, B = Alta(), Baja()
    la = lineas(ini * L[-1], fin * L[-1], .0020, .008, 7)
    lb = np.sin(np.linspace(-math.pi / 2, math.pi / 2, 72))
    AA, BB = np.meshgrid(la, lb, indexing='ij')
    W_ = wm(AA / L[-1])
    ds = lambda a, b: np.minimum(np.minimum(a - la[0], la[-1] - a), (1 - np.abs(b)) * wm(a / L[-1]))
    d = ds(AA, BB)
    P, Nn = S.ev(AA, BB)
    ori = np.sign((Nn[len(la) // 2, 36] @ NN[45]))
    ti = tau(AA / L[-1])

    def grueso(a, b):
        """6 mm en el centro, 1,8 en el canto: malla rellena que se afina, con un respiro cosido a cada lado de la cincha."""
        d_, y = ds(a, b), np.abs(b) * wm(a / L[-1])
        t_ = tau(a / L[-1])
        cab = .45 + .55 * sstep(0, .22, t_) * sstep(1, .78, t_)
        return .0018 * perfil_borde(d_, .0022, 2.0) + .0046 * cab * sstep(.0015, .015, d_) - .0011 * np.exp(-((y - .0215) / .0016) ** 2) * sstep(.006, .012, d_)
    doblez = np.exp(-((ti - .5) / .22) ** 2)                               # la curva del hombro la arruga de lado a lado
    arr = (.00075 * fbm(AA * 95, BB * 1.6, 2, seed=5) + .0005 * fbm(AA * 210, BB * 3, 1, seed=8)) * (.35 + .65 * doblez) * sstep(.001, .008, d)
    # abscisas de tejido: longitud de verdad, también en la parte que cae (con el ancho plano, la trama de fuera salía estirada el doble)
    def largos(P):
        m = slice(P.shape[0] // 4, -(P.shape[0] // 4))
        return (np.concatenate([[0], np.cumsum(np.quantile(np.linalg.norm(np.diff(P, axis=0), axis=2), .7, axis=1))]),
                np.concatenate([[0], np.cumsum(np.quantile(np.linalg.norm(np.diff(P[m], axis=1), axis=2), .7, axis=0))]))
    ua_, ub_ = largos(P)
    A.rejilla(P + Nn * ori * (grueso(AA, BB) + arr)[..., None], 'cordura', ua=ua_, ub=ub_, gira=ori < 0)
    A.rejilla(P - Nn * ori * (cede(AA, BB, hol) * perfil_borde(d, .009, 2))[..., None], 'malla3d', ua=ua_, ub=ub_, gira=ori > 0)
    # ribete fino del canto
    poli = np.array([(la[0] + .0006, y) for y in np.linspace(1, -1, 24)] + [(x, -1) for x in np.linspace(la[0], la[-1], 80)][1:]
                    + [(la[-1] - .0006, y) for y in np.linspace(-1, 1, 24)][1:] + [(x, 1) for x in np.linspace(la[-1], la[0], 80)][1:])
    Pp, Dd, Np = contorno(S, poli)
    if ((Pp - Pp.mean(0)) * Dd).sum() < 0:
        Dd = -Dd
    ribete(A, Pp + Np * ori * .0009, Dd, w=.0070, bulto=.0010)
    Se = Sup(lambda a, y: (lambda q: q[0] + q[1] * ori * grueso(a, np.clip(y / wm(a / L[-1]), -1, 1))[..., None])(S.ev(a, y / wm(a / L[-1]))), eps=.0012)
    if ori < 0:                                                              # que la normal salga hacia fuera también para lo cosido encima
        Sd, Se = Se, Sup(lambda a, y: Sd.fn(a, -y), eps=.0012)
    for y in (-.0215, .0215):                                               # solo donde la almohadilla es más ancha que la cincha
        m = (la > la[0] + .16 * (la[-1] - la[0])) & (la < la[-1] - .16 * (la[-1] - la[0]))
        costura(A, Se, [(x, y) for x in la[m][::4]], alto=.0002)
    # cincha central con lazadas para cables y MOLLE corto
    molle(A, Se, la[0] + .040, la[-1] - .040, 0.0, paso=.0285)
    # cincha portante por debajo, de placa a placa, con hebilla delante
    cinta(A, C, NN, .038, .0022, 'cincha', borde=.004)
    H = hebilla_rapida(.0375)
    i = int(.170 * 89)
    M = mat4(C[i] + NN[i] * .002, np.cross(T[i], NN[i]), T[i], NN[i])
    A.une(H, M)
    B.cinta(C[np.array([3, 6, 9, 13, 18, 23])], NN[np.array([3, 6, 9, 13, 18, 23])], .0385, .0026)
    B.cinta(C[np.array([67, 71, 76, 81, 85])], NN[np.array([67, 71, 76, 81, 85])], .0385, .0026)
    B.bm(bm_caja(.047, .044, .0088, .0022, 1), M @ tras(0, .0045, .0042))
    # malla del juego: 17 tramos a lo largo y 9 a lo ancho, más juntos donde cae el borde de fuera
    q = np.linspace(0, 1, 18)
    k = la[0] + (la[-1] - la[0]) * np.concatenate([[0, .012], q[1:-1], [.988, 1]])
    b5 = np.array([-1.03, -.90, -.66, -.42, 0, .42, .66, .90, 1.03])
    AA, BB = np.meshgrid(k, b5, indexing='ij')
    P, Nn = S.ev(AA, np.clip(BB, -1, 1))
    h = grueso(AA, np.clip(BB, -.97, .97)) + .0003
    h = np.where((np.abs(BB) > 1) | (AA <= k[0]) | (AA >= k[-1]), .0002, h)
    h = np.where((np.abs(BB) < .3) & (AA > la[0] + .03) & (AA < la[-1] - .03), h + .0013, h)
    B.rejilla(P + Nn * ori * h[..., None], *largos(P), gira=ori < 0)
    b3 = np.array([-1.03, -.72, 0, .72, 1.03])
    k3 = k[[0, 4, 7, 10, 13, 16, -1]]
    AA, BB = np.meshgrid(k3, b3, indexing='ij')
    P, Nn = S.ev(AA, np.clip(BB, -1, 1))
    h = np.where((np.abs(BB) > 1) | (AA <= k3[0]) | (AA >= k3[-1]), -.0002, cede(AA, np.clip(BB, -1, 1), hol))
    B.rejilla(P - Nn * ori * h[..., None], *largos(P), gira=ori > 0, dens=.4)
    print('   hombrera: largo', round((fin - ini) * L[-1] * 1000), 'mm, caída por fuera (máx, mm)', round(float(caida.max() * 1000), 1))
    return A, B, (C, NN, T)


# ------------------------------------------------------------------ faja
def faja(cu, pd, pt, z0=None, alto=.148, lado=1):
    """Panel lateral con tres filas MOLLE, tenso entre las dos bolsas (envolvente de tronco + placas)."""
    z0 = pd.O[2] + .018 if z0 is None else z0
    zs = np.linspace(z0, z0 + alto, 13)
    th = np.linspace(-math.pi, math.pi, 721)
    R = np.zeros((721, 13))
    for j, z in enumerate(zs):
        anillo = cu.tronco.anillo(z, .0075, 240)[:, :2]
        ex = []
        for p in (pd, pt):
            b = (z - p.O[2]) / p.up[2]
            b = np.clip(b, .012, p.H)
            for s in (-1, 1):
                q = p.media.p(np.float64(s * (p.W0 - .016)), np.float64(b)) + p.n * .002
                ex.append(q[:2])
        h = goma2d(np.vstack([anillo, ex]))
        c0 = np.array([0, cu.tronco.cy(z)])
        # radio del casco convexo por ángulo
        q = np.vstack([h, h[:1]])
        ang = np.arctan2(q[:, 0], -(q[:, 1] - c0[1]))
        n = 4000
        t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        u = np.linspace(0, t[-1], n)
        X, Y = np.interp(u, t, q[:, 0]), np.interp(u, t, q[:, 1]) - c0[1]
        aa, rr = np.arctan2(X, -Y), np.hypot(X, Y)
        o = np.argsort(aa)
        R[:, j] = np.interp(th, aa[o], rr[o], period=2 * math.pi)
    R = suaviza(R, 2, cu=False)
    R = np.repeat(R.mean(axis=1, keepdims=True), 13, 1) * .55 + R * .45 + 0          # una faja no copia la cintura: casi recta
    R = np.maximum(R, np.stack([np.interp(th, cu.tronco.th, np.hypot(*(cu.tronco.punto(cu.tronco.th, z)[:, :2] - [0, cu.tronco.cy(z)]).T), period=2 * math.pi) + .0055 for z in zs], 1))
    # tramo: de debajo de la bolsa delantera a debajo de la trasera
    f0 = .60
    f1 = math.pi - .56
    m = (th > f0) & (th < f1) if lado > 0 else (th < -f0) & (th > -f1)
    TH, Z = np.meshgrid(th[m], zs, indexing='ij')
    r = R[m]
    P = np.stack([np.sin(TH) * r, cu.tronco.cy(Z) - np.cos(TH) * r, Z], -1)
    S = SupRej(P, sv=zs - z0)
    L = S.su[-1]
    A, B = Alta(), Baja()
    T = .0062
    la, lb = lineas(0, L, .0024, .004, 4), lineas(0, alto, .0022, .006, 6)
    AA, BB = np.meshgrid(la, lb, indexing='ij')
    d = np.minimum(np.minimum(BB, alto - BB), np.minimum(AA, L - AA))
    h = T * perfil_borde(np.minimum(BB, alto - BB), .007, 2) + .0010 * fbm(AA * 28, BB * 20, 1, seed=21 + lado) * sstep(0, .02, d) - .0008 * np.exp(-((np.minimum(BB, alto - BB) - .0095) / .0013) ** 2)
    P, N = S.ev(AA, BB)
    A.rejilla(P + N * h[..., None], 'cordura', ua=la, ub=lb)
    A.rejilla(P - N * .0012, 'malla3d', ua=la, ub=lb, gira=True)
    for y, sg in ((0, -1), (alto, 1)):
        a = np.linspace(0, L, 200)
        P, N = S.ev(a, np.full(200, y))
        up = np.tile([0, 0, float(sg)], (200, 1))
        ribete(A, P + N * .0015, up, w=.0095, cerrado=False, bulto=.002)
    Se = desplaza(S, T)
    filas = [.027, .076, .125]
    for y in filas:
        molle(A, Se, .008, L - .008, y)
    # panel baja
    n = 9
    a = np.linspace(0, L, n)
    b = lin_filas_([0, .004, alto - .004, alto], filas)
    H = lambda aa, bb: np.where((bb < 1e-6) | (bb > alto - 1e-6), .0005, T + .0007) + sum(np.where(np.abs(bb - y) < .0126, .0019, 0) for y in filas)
    B.sup(S, a, b, h=H)
    B.sup(S, a[[0, 2, 4, 6, 8]], [0, alto], h=-.0012, gira=True, dens=.35)
    return S, Se, A, B, dict(L=L, filas=filas, alto=alto)


# ------------------------------------------------------------------ mochila de asalto
def mochila(semilla=31, w=.262, h=.400, d=.118):
    """Mochila compacta (marco local: x ancho, y alto, z hacia fuera): cuerpo relleno, bolsillo frontal, cremalleras,
    cinchas de compresión, MOLLE, goma elástica cruzada y asa."""
    A = Alta()
    C = CajaTela(w, h, d, paso=.0056, rc=.040)
    C.infla(presion=5.5, encoge=.05, frames=28, flex=.6, semilla=semilla, arrugas=.0055, rigidez=.16)
    F = C.frente()
    q = w / 2
    bd = lambda x: sstep(0, .012, x)
    aa, bb = np.linspace(F.su[0], F.su[-1], 400), np.linspace(0, h, 300)
    capa(A, F, aa, bb, lambda x, y: bd(np.minimum(y, h - y)) * (.0016 * fbm(x * 34, y * 26, 1.7, seed=semilla) + .0009 * fbm(x * 110, y * 90, 4, seed=semilla + 3)), 'cordura')
    for nom in ('abajo', 'arriba'):
        T = C.tapa(nom)
        capa(A, T, np.linspace(T.su[0], T.su[-1], 180), np.linspace(T.sv[0], T.sv[-1], 90), lambda x, y: bd(np.minimum(w / 2 - np.abs(x), T.sv[-1] - y)) * .0016 * fbm(x * 40, y * 40, 7.7, seed=semilla + 5), 'cordura')
    FL = F.liso(14)
    # ribetes de los cantos del frente
    for s in (-1, 1):
        b = np.linspace(.004, h - .004, 200)
        P, N = F.ev(np.full(200, s * (q + .002)), b)
        ribete(A, P, N, w=.009, cerrado=False)
    # cremallera principal en U
    zs = q + d * .46
    for s in (-1, 1):
        cremallera(A, FL, .09, h - .008, s * zs, vertical=True, tirador=(s > 0), base=.0022)
    T = C.tapa('arriba')
    cremallera(A, T.liso(10), -q + .012, q - .012, d * .55, tirador=False, base=.0022)
    # bolsillo frontal: caja cosida encima
    cb = Alta()
    C2 = CajaTela(w * .80, h * .47, .034, paso=.0044, rc=.016)
    C2.infla(presion=4.5, encoge=.055, frames=24, flex=.6, semilla=semilla + 1, arrugas=.0035, rigidez=.18)
    F2 = C2.frente()
    zf = float(FL.p(np.float64(0), np.float64(h * .28))[2])
    M = tras(0, .030, zf - .010)
    q2 = C2.w / 2
    capa(cb, F2, np.linspace(F2.su[0], F2.su[-1], 260), np.linspace(0, C2.h, 170), lambda x, y: bd(np.minimum(y, C2.h - y)) * (.0013 * fbm(x * 40, y * 30, 2.7, seed=semilla + 9) + .0006 * fbm(x * 130, y * 110, 4, seed=semilla + 3)), 'cordura')
    for nom in ('abajo', 'arriba'):
        T2 = C2.tapa(nom)
        capa(cb, T2, np.linspace(T2.su[0], T2.su[-1], 120), np.linspace(0, T2.sv[-1], 24), 0.0, 'cordura')
    filas2 = [.036, .0868, .1376]
    F2L = F2.liso(6)
    for y in filas2:
        molle(cb, F2L, -.0952, .0952, y, base=.0014)
    cremallera(cb, F2L, -q2 + .004, q2 - .004, C2.h - .012, w=.018, base=.0012)
    A.une(cb, M)
    # velcro para parche arriba y parche liso
    lazos(A, FL, -.062, .062, h * .66, h * .66 + .050)
    parche(A, FL, -.040, .040, h * .66 + .008, h * .66 + .042, 3, base=.0030)
    # cinchas de compresión laterales con hebilla
    B = Baja()
    for y in (h * .30, h * .74):
        for s in (-1, 1):
            a = np.linspace(s * (q + d * .95), s * (q - .052), 80)
            P, N = FL.ev(a, np.full(80, y))
            z2 = np.interp(np.abs(a), [q - .06, q - .02], [.036 if y < h * .5 else 0, 0])
            P = suaviza((P + N * (.003 + (z2 if y < h * .5 else 0 * z2))[:, None])[:, None], 6)[:, 0]
            N = unit(suaviza(N[:, None], 6)[:, 0])
            cinta(A, P, N, .0195, .0015, borde=None)
            k = np.linspace(0, 79, 7).astype(int)
            B.cinta(P[k], N[k], .020, .0018)
            H = hebilla_rapida(.0195)
            j = 44
            T_ = unit(P[j + 1] - P[j - 1])
            Mh = mat4(P[j] + N[j] * .0014, np.cross(T_, N[j]), T_, N[j])
            A.une(H, Mh)
            B.bm(bm_caja(.0285, .040, .0080, .002, 1), Mh @ tras(0, .004, .0036), dens=.8)
    # goma elástica en zigzag con tanca
    zz = [(-.070, .575), (.070, .615), (-.070, .655), (.070, .695)]
    # asa
    TP = lambda t, z: T.p(np.float64(-t), np.float64(z))
    c = camino(np.array([TP(-.050, .020) + [0, .001, 0], TP(-.044, .020) + [0, .007, 0], TP(-.018, .020) + [0, .026, 0], TP(.018, .020) + [0, .026, 0], TP(.044, .020) + [0, .007, 0], TP(.050, .020) + [0, .001, 0]]), .002, suav=4)
    Na = np.stack([c[:, 0] * 12, np.ones(len(c)), 0 * c[:, 0]], 1)
    cinta(A, c, Na, .025, .0030, borde=.004)
    k = np.linspace(0, len(c) - 1, 8).astype(int)
    B.cinta(c[k], Na[k], .0255, .0034, dorso=True)
    # baja
    e, rc = C.L / 2, C.rc
    arc = math.pi / 2 * rc
    qq = q - rc
    a = [0, qq * .55, qq, qq + arc * .33, qq + arc * .67, qq + arc, qq + arc + (e - qq - arc) * .5, e]
    a = np.array(sorted({-x for x in a} | set(a)))
    b = np.array([0, .006, .03, h * .14, h * .30, h * .46, h * .62, h * .78, h * .92, h - .006, h])
    B.sup(F, a, b, h=.0018)
    B.tapa_caja(C.tapa('arriba'), np.linspace(-q, q, 8), np.linspace(0, C.tapa('arriba').sv[-1], 6), .0018)
    B.tapa_caja(C.tapa('abajo'), np.linspace(-q, q, 6), np.linspace(0, C.tapa('abajo').sv[-1], 4), .0014, dens=.5)
    E = plano([0, 0, .0004], [-1, 0, 0], [0, 1, 0])
    la, lb = lineas(-q + .003, q - .003, .004, .010, 4), lineas(.004, h - .004, .004, .010, 4)
    capa(A, E, la, lb, lambda x, y: .0016 + .0016 * sstep(.018, .026, np.abs(((y - .02) % .09) - .045)) * sstep(.010, .020, np.abs(x)), 'cordura', r=.004)
    B.sup(E, np.linspace(-q - .0019, q + .0019, 4), np.linspace(0, h, 5), h=.0014, dens=.35)
    b2 = Baja()
    a2 = [0, (q2 - C2.rc) * .5, q2 - C2.rc, q2 - C2.rc + math.pi / 4 * C2.rc, q2 - C2.rc + math.pi / 2 * C2.rc, C2.L / 2]
    a2 = np.array(sorted({-x for x in a2} | set(a2)))
    from hs_equipo_bolsas import h_filas, espalda
    espalda(A, B, C2, M=M)
    b2.sup(F2, a2, lin_filas_([0, .004, C2.h - .020, C2.h - .004, C2.h], filas2), h=h_filas(filas2, a_max=.097))
    for nom, dn in (('arriba', 1.0), ('abajo', .5)):
        T2 = C2.tapa(nom)
        b2.tapa_caja(T2, np.linspace(-q2, q2, 5), np.linspace(0, T2.sv[-1], 3), .0010, dens=dn)
    B.une(b2, M)
    return A, B, C


def tirantes_mochila(cu, pt, semilla=0):
    """Los dos tirantes de la mochila sobre las hombreras: se resuelven al colocarla (cinta plana)."""
    return None
