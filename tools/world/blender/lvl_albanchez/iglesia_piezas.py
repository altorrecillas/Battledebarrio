"""Piezas de fábrica para la iglesia: muros con paños rehundidos, hiladas de ladrillo con bulto en las esquinas, dovelas,
verdugadas, sillares, molduras, faldones de teja y calcas.

Cotas: `H(h)` pasa de metros sobre la esquina NO (cota 15,49) a cota del juego ajustada a la hilada de 7 cm, para que todos los
cortes caigan en la llaga de la textura `alb_ladrillo`; `A(h)` pasa sin ajustar. Planta: `P(u, v)`, con el origen en la esquina
NO, u a lo largo del muro norte (hacia el este) y v hacia el sur.
"""
import math

import numpy as np

import decals_albanchez as calcas
from lvl import geo

from . import base as b
from . import casas_piezas as z

HIL = 0.07
_G = (-40.80, 93.38)
_L = math.hypot(8.57, 3.43)
_E = (8.57 / _L, 3.43 / _L)

M_CAL, M_LAD, M_ESQ, M_TEJA, M_MAD = (.73, .72, .69), (.51, .35, .24), (.30, .25, .19), (.21, .15, .11), (.21, .11, .06)
LAD = (1.0, 0.90, 0.78, 1.0)                               # ladrillo de la fachada (tono medido en 001 frente al enlucido)
LAD_P = (0.80, 0.56, 0.44, 1.0)                            # portada e impostas: más rojo y con la junta teñida
LAD_R = (0.86, 0.50, 0.36, 1.0)                            # terracota vista por debajo (aleros)
MORTERO = b.hexa('#e2d2be', M_CAL)
PANO = (1.0, 0.90, 0.755, 1.0)                             # crema rosado
ZOCALO = (1.0, 0.95, 0.85, 1.0)
GOLA = b.hexa('#cfb68e', M_CAL)
BLANCA = (1.0, 0.96, 0.87, 1.0)
PIEDRA = (1.0, 0.91, 0.77, 1.0)
PIEDRA_T = (1.0, 0.88, 0.70, 1.0)                          # la de la torre, más cálida y con más mortero
TEJA = (1.0, 0.90, 0.76, 1.0)
TEJA_C = (0.96, 0.82, 0.68, 1.0)
SILLAR = (1.0, 0.70, 0.47, 1.0)                              # toba parda y porosa (foto 065), sobre `alb_zocalo`: grano de medio centímetro, sin regueros
MORTERO_P = b.hexa('#b98c6d', M_CAL)


def P(u, v):
    return (_G[0] + _E[0] * u - _E[1] * v, _G[1] + _E[1] * u + _E[0] * v)


def loc(x, zz):
    dx, dz = x - _G[0], zz - _G[1]
    return dx * _E[0] + dz * _E[1], -dx * _E[1] + dz * _E[0]


def H(h):
    return round((h + 15.49) / HIL) * HIL


def A(h):
    return 15.49 + h


def P3(u, v, h):
    x, zz = P(u, v)
    return (x, 15.49 + h, zz)


def hexa_(s):
    """Tinte que lleva `alb_cal` a ese color."""
    return b.hexa(s, M_CAL)


def var(c, k):
    return (min(1.0, c[0] * k), min(1.0, c[1] * k), min(1.0, c[2] * k), c[3] if len(c) > 3 else 1.0)


def rect(u0, u1, y0, y1):
    return [(min(u0, u1), y0), (max(u0, u1), y0), (max(u0, u1), y1), (min(u0, u1), y1)]


def _ccw(q):
    s = sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(q, q[1:] + q[:1]))
    return list(q) if s > 0 else list(q)[::-1]


def circulo(u, y, r, n=20):
    return [(u + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


class Muro:
    """Muro sobre la arista a→c (planta con área positiva): junta paños y huecos y al final se cierra. u desde la izquierda visto desde
    fuera, y en cota del juego. Los paños van rehundidos `fondo` (o resaltados, si es negativo), con su canto de fábrica."""

    def __init__(s, B, a, c, mat='alb_ladrillo', tinte=LAD):
        s.B, s.mat, s.tinte, s.hu = B, mat, tinte, []
        s.a, s.c = a, c
        s.fr, s.W = b.marco(a, c, 0.0)
        m = s.fr.p(s.W / 2, 0, 0)
        s.C = geo.cell_of(m[0], m[2])
        s.n = (s.fr.W[0], s.fr.W[2])

    def p(s, u, y, w=0.0):
        return s.fr.p(u, y, w)

    def hueco(s, pts):
        s.hu.append(pts)

    def pano(s, pts, mat='alb_cal', tinte=PANO, fondo=0.018, huecos=(), canto=None, du=0.0):
        pts = _ccw(pts)
        s.hu.append(pts)
        q, tr = b.triangula([pts] + [list(h) for h in huecos])
        ar = abs(sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(pts, pts[1:] + pts[:1]))) / 2
        b.malla(s.B, mat, [s.p(u, y, -fondo) for u, y in q], tr, [(s.fr.u0 + u + du, y) for u, y in q], tinte, 'lm' if ar > 0.45 else 'vc', celda=s.C)
        if abs(fondo) < 0.004:
            return
        U, V = np.array(s.fr.U), np.array((0.0, 1.0, 0.0))
        Q, T, N = [], [], []
        g = math.copysign(1.0, fondo)
        for (u0, y0), (u1, y1) in zip(pts, pts[1:] + pts[:1]):
            L = math.hypot(u1 - u0, y1 - y0)
            if L < 1e-3:
                continue
            Q.append([s.p(u0, y0), s.p(u1, y1), s.p(u1, y1, -fondo), s.p(u0, y0, -fondo)])
            N.append((U * (y0 - y1) + V * (u1 - u0)) / L * g)
            if abs(u1 - u0) > abs(y1 - y0):
                T.append([(u0, 0.02), (u1, 0.02), (u1, 0.05), (u0, 0.05)])
            else:
                T.append([(0.0, y0), (0.0, y1), (0.02, y1), (0.02, y0)])
        m, t = canto or (('alb_ladrillo', LAD) if fondo > 0 else (mat, tinte))
        z.quads(s.B, m, Q, T, N, t, 'vc', celda=s.C)

    def mancha(s, u0, u1, y0, y1, clave, mat='alb_esquisto', tinte=PIEDRA_T, fondo=0.006, quiebro=0.09, huecos=()):
        """Paño de mampostería entre ladrillo, con los costados a saltos de unas hiladas, como se fue remendando."""
        r = b.azar('mancha', clave, round(u0, 2), round(y0, 2))
        u0, u1 = min(u0, u1), max(u0, u1)

        def lado(u, s_):
            q, y = [], y0
            while y < y1 - 1e-6:
                e = min(y1, y + HIL * r.randint(2, 5))
                if y1 - e < 2.5 * HIL:
                    e = y1
                x = u + s_ * r.uniform(-quiebro, quiebro * 0.35)
                q += [(x, y), (x, e)]
                y = e
            return q
        s.pano(lado(u1, 1) + lado(u0, -1)[::-1], mat, tinte, fondo, huecos)

    def cierra(s, abajo, arriba, modo='lm', u=(0.0, None)):
        b.muro(s.B, s.mat, s.fr, s.W, abajo, arriba, s.hu, s.tinte, modo, None, u, s.C)

    def caja(s, u0, u1, y0, y1, w0, w1, mat='alb_ladrillo', color=LAD, caras='frltb'):
        z.caja(s.B, mat, s.fr, min(u0, u1), max(u0, u1), y0, y1, w0, w1, color, caras, 'vc', s.C)

    def verdugada(s, u0, u1, y, rnd, n=2, vuelo=0.012, tinte=LAD, base=0.0):
        """Dos hiladas de ladrillo un poco salidas, a trozos: cada pieza asoma lo suyo."""
        u0, u1 = min(u0, u1), max(u0, u1)
        u = u0
        while u < u1 - 0.05:
            e = min(u1, u + rnd.uniform(1.0, 2.4))
            if u1 - e < 0.45:
                e = u1
            d = rnd.uniform(-0.007, 0.007)
            s.caja(u, e, y + d, y + d + HIL * n, base - 0.01, base + vuelo + rnd.uniform(-0.004, 0.006), 'alb_ladrillo', var(tinte, rnd.uniform(0.9, 1.0)), 'ftblr')
            u = e + rnd.uniform(0.0, 0.004)

    def hiladas(s, u0, u1, y0, y1, w, clave, tinte=LAD, caras=True, pieza=0.28, fino=0.008, mortero=MORTERO):
        """Fábrica con bulto entre u0 y u1: cada ladrillo es una caja que asoma `fino` de una caja de mortero (pilastrillas, machones)."""
        r = b.azar('hiladas', clave)
        s.caja(u0, u1, y0, y1, 0.0, w - fino, 'alb_cal', mortero, 'frlt' if caras else 'ft')
        n = int(round((y1 - y0) / HIL))
        k = max(1, int(round((u1 - u0) / pieza)))
        for i in range(n):
            y = y0 + HIL * i
            m = max(1, k + (i % 2 if k > 1 else (1 if i % 2 else 0)))
            e = [0.0] + sorted(r.uniform(-0.03, 0.03) + j / m for j in range(1, m)) + [1.0]
            f = r.randrange(36) * HIL
            for j in range(m):
                a, c = u0 + (u1 - u0) * e[j], u0 + (u1 - u0) * e[j + 1]
                a, c = a + (0.004 if j else -0.003), c - (0.004 if j < m - 1 else -0.003)
                t = w + r.uniform(-0.003, 0.004)
                cr = 'f' + ('l' if j == 0 and caras else '') + ('r' if j == m - 1 and caras else '') + 'tb'
                _ladrillo(s.B, s.fr, a, c, y + 0.0135 + r.uniform(-.001, .001), y + 0.0565 + r.uniform(-.001, .001), w - 0.02 if not caras else 0.0, t, f, r.uniform(0, 2.4), var(tinte, r.uniform(0.84, 1.04)), cr, s.C)

    def abanico(s, cu, y0, y1, m0, m1, n, clave, tinte=LAD, w=0.010, techo=None, base=0.0):
        """Dintel de dovelas de ladrillo: de medio ancho m0 abajo a m1 arriba. techo(u) da la altura de cada pieza."""
        r = b.azar('abanico', clave)
        W, U = np.array(s.fr.W), np.array(s.fr.U)
        Q, T, N, C = [], [], [], []
        for i in range(n):
            t0, t1 = -1 + 2 * (i + 0.16) / n, -1 + 2 * (i + 0.84) / n
            yy = techo(cu + (m0 + m1) / 2 * (t0 + t1) / 2) if techo else y1
            k = (yy - y0) / (y1 - y0)
            mt = m0 + (m1 - m0) * k
            g = w + r.uniform(-0.004, 0.004)
            a, c, d, e = (cu + m0 * t0, y0 + 0.004), (cu + m0 * t1, y0 + 0.004), (cu + mt * t1, yy - 0.01), (cu + mt * t0, yy - 0.01)
            v = r.randrange(36) * HIL + 0.0145
            x = r.uniform(0, 2)
            q = [s.p(*k_, base + g) for k_ in (a, c, d, e)]
            p_ = [s.p(*k_, base - 0.004) for k_ in (a, c, d, e)]
            L = yy - y0
            Q.append(q); T.append([(x, v), (x, v + .041), (x + L, v + .041), (x + L, v)]); N.append(W)
            for j, h in ((0, (0, -1.0, 0)), (1, U), (3, -U)):
                j2 = (j + 1) % 4
                Q.append([q[j], q[j2], p_[j2], p_[j]]); N.append(np.array(h)); T.append([(x, v), (x + .03, v), (x + .03, v + .01), (x, v + .01)])
            C += [var(tinte, r.uniform(0.80, 1.04))] * 4
        z.quads(s.B, 'alb_ladrillo', Q, T, N, np.array(C), 'vc', celda=s.C)

    def rosca(s, cu, cy, r0, r1, a0, a1, n, clave, tinte=LAD, w=0.012, base=0.0):
        """Arco de ladrillos a sardinel entre los ángulos a0 y a1 (radianes, 0 = derecha)."""
        r = b.azar('rosca', clave)
        W = np.array(s.fr.W)
        Q, T, N, C = [], [], [], []
        for i in range(n):
            t0, t1 = a0 + (a1 - a0) * (i + 0.14) / n, a0 + (a1 - a0) * (i + 0.86) / n
            g = w + r.uniform(-0.004, 0.004)
            e = lambda t, R: (cu + R * math.cos(t), cy + R * math.sin(t))  # noqa: E731
            k = [e(t0, r0), e(t0, r1), e(t1, r1), e(t1, r0)]
            q, p_ = [s.p(*a, base + g) for a in k], [s.p(*a, base - 0.004) for a in k]
            v, x = r.randrange(36) * HIL + 0.0145, r.uniform(0, 2)
            Q.append(q); N.append(W); T.append([(x, v), (x + r1 - r0, v), (x + r1 - r0, v + .041), (x, v + .041)])
            m = np.array(s.p(*e((t0 + t1) / 2, (r0 + r1) / 2)))
            for j in (0, 2, 1):
                j2 = (j + 1) % 4
                Q.append([q[j], q[j2], p_[j2], p_[j]])
                N.append((np.array(q[j]) + np.array(q[j2])) / 2 - m - W * g)
                T.append([(x, v), (x + .03, v), (x + .03, v + .01), (x, v + .01)])
            C += [var(tinte, r.uniform(0.80, 1.04))] * 4
        z.quads(s.B, 'alb_ladrillo', Q, T, N, np.array(C), 'vc', celda=s.C)

    def rejunta(s, pts, tinte=MORTERO):
        """Lecho de mortero a ras, para poner encima dovelas con bulto."""
        s.pano(pts, 'alb_cal', tinte, 0.0)

    def sillar(s, u0, u1, y0, y1, w, rnd, tinte=SILLAR):
        """Piedra de travertino comida por el tiempo: contorno irregular, cara abombada y aristas matadas. El canto que da a la esquina
        del edificio (u0 < 0 o u1 > W) queda recto, para que case con el de la otra cara."""
        n, m = max(3, int((u1 - u0) / 0.16)), max(3, int((y1 - y0) / 0.16))
        g = lambda a: rnd.uniform(-a, a)  # noqa: E731
        G = {}
        for j in range(m + 1):
            for i in range(n + 1):
                bu, bv = i in (0, n), j in (0, m)
                viva = (i == 0 and u0 < 0) or (i == n and u1 > s.W)
                esq = bu and bv and not viva
                u = u0 + (u1 - u0) * i / n + (0 if viva else (g(.016) + ((.022 if i == 0 else -.022) if esq else 0)))
                y = y0 + (y1 - y0) * j / m + (g(.004) if viva else g(.012) + ((.016 if j == 0 else -.016) if esq else 0))
                x = w - (.016 if (bu or bv) and not viva else 0) + (0 if viva else g(.007))
                G[i, j] = (u, y, x)
        du, dv, k = rnd.uniform(0, 3), rnd.uniform(0, 3), var(tinte, rnd.uniform(0.78, 1.12))
        U, V, W = np.array(s.fr.U), np.array((0, 1.0, 0)), np.array(s.fr.W)
        P3_ = {q: np.array(s.p(*v)) for q, v in G.items()}
        nr = {}
        for (i, j), v in P3_.items():
            a = P3_[min(n, i + 1), j] - P3_[max(0, i - 1), j]
            c = P3_[i, min(m, j + 1)] - P3_[i, max(0, j - 1)]
            q = np.cross(a, c)
            q = q / np.linalg.norm(q)
            q = q if q @ W > 0 else -q
            q = q + (U * ((i == n) - (i == 0)) * (0 if (i == 0 and u0 < 0) or (i == n and u1 > s.W) else .7) + V * ((j == m) - (j == 0)) * .7)
            nr[i, j] = q / np.linalg.norm(q)
        Q, N, T = [], [], []
        for j in range(m):
            for i in range(n):
                c = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                Q.append([P3_[q] for q in c]); N.append([nr[q] for q in c]); T.append([(G[q][0] + du, G[q][1] + dv) for q in c])
        z.quads(s.B, 'alb_zocalo', Q, T, W, k, 'vc', N, s.C)
        bo = [(i, 0) for i in range(n)] + [(n, j) for j in range(m)] + [(i, m) for i in range(n, 0, -1)] + [(0, j) for j in range(m, 0, -1)]
        Q, N, T = [], [], []
        for a, c in zip(bo, bo[1:] + bo[:1]):
            h = -V if a[1] == c[1] == 0 else V if a[1] == c[1] == m else U if a[0] == c[0] == n else -U
            Q.append([P3_[a], P3_[c], s.p(G[c][0], G[c][1], .001), s.p(G[a][0], G[a][1], .001)]); N.append(h)      # hasta la cara del muro: más adentro el canto se horneaba negro
            T.append([(du, dv), (du + .16, dv), (du + .16, dv + .06), (du, dv + .06)])
        z.quads(s.B, 'alb_zocalo', Q, T, N, k, 'vc', celda=s.C)

    def calca(s, nombre, u0, u1, y0, y1, color=(1, 1, 1, 1), w=0.004, gira=False):
        r = calcas.rect_uv(nombre)
        t = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
        if gira:
            t = [t[1], t[0], t[3], t[2]]
        z.quads(s.B, 'alb_calcas', [[s.p(u0, y0, w), s.p(u1, y0, w), s.p(u1, y1, w), s.p(u0, y1, w)]], [t], s.fr.W, color, 'vc', celda=s.C)

    def calca_corrida(s, nombres, u0, u1, y0, y1, ancho, color=(1, 1, 1, 1), w=0.004, clave=0, fundido=0.45):
        """Calcas periódicas una tras otra. y0/y1: número o función de u. fundido: metros en que se desvanecen por cada punta (una mancha de
        humedad no se corta a plomo donde acaba el paño)."""
        r = b.azar('corrida', clave)
        f0, f1 = (y if callable(y) else (lambda u, y=y: y) for y in (y0, y1))
        n = max(1, int((u1 - u0) / ancho + 0.5))
        for i in range(n):
            a, c = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            q = calcas.rect_uv(r.choice(nombres))
            d = min(fundido, (u1 - u0) / 2.5)
            cor = sorted({a, c} | {k for k in (u0 + d, u1 - d) if d > 0 and a + .02 < k < c - .02})
            P, T, C = [], [], []
            for e, g in zip(cor, cor[1:]):
                te, tg = (q[0] + (q[2] - q[0]) * (k - a) / (c - a) for k in (e, g))
                P.append([s.p(e, f0(e), w), s.p(g, f0(g), w), s.p(g, f1(g), w), s.p(e, f1(e), w)])
                T.append([(te, q[1]), (tg, q[1]), (tg, q[3]), (te, q[3])])
                ae, ag = (color[3] * (min(1.0, (k - u0) / d, (u1 - k) / d) if d > 0 else 1.0) for k in (e, g))
                C.append([(*color[:3], max(0.0, k)) for k in (ae, ag, ag, ae)])
            z.quads(s.B, 'alb_calcas', P, T, s.fr.W, np.array(C), 'vc', celda=s.C)


def _ladrillo(B, fr, u0, u1, y0, y1, w0, w1, fila, x, color, caras, celda):
    """Un ladrillo; la textura se toma dentro de una hilada (`fila`), sin su llaga."""
    q = {'f': [(u0, y0, w1), (u1, y0, w1), (u1, y1, w1), (u0, y1, w1)], 'l': [(u0, y0, w0), (u0, y0, w1), (u0, y1, w1), (u0, y1, w0)],
         'r': [(u1, y0, w1), (u1, y0, w0), (u1, y1, w0), (u1, y1, w1)], 't': [(u0, y1, w1), (u1, y1, w1), (u1, y1, w1 - .02), (u0, y1, w1 - .02)],
         'b': [(u0, y0, w1), (u1, y0, w1), (u1, y0, w1 - .02), (u0, y0, w1 - .02)]}
    U = np.array(fr.U)
    n = dict(f=fr.W, l=-U, r=U, t=(0, 1, 0), b=(0, -1, 0))
    v0, v1 = fila + 0.0145, fila + 0.0555
    Q, N, T = [], [], []
    for k in caras:
        Q.append([fr.p(*a) for a in q[k]])
        N.append(n[k])
        L = (u1 - u0) if k in 'ftb' else (w1 - w0)
        T.append([(x, v0), (x + L, v0), (x + L, v1 if k in 'flr' else v0 + .01), (x, v1 if k in 'flr' else v0 + .01)])
    z.quads(B, 'alb_ladrillo', Q, T, N, color, 'vc', celda=celda)


def esquina(B, a, c, d, y0, y1, clave, tinte=LAD, largos=(0.14, 0.28), bulto=(0.003, 0.012)):
    """Esquina de ladrillo con bulto de verdad entre las aristas a→c y c→d: el perfil se ve dentado contra el cielo.
    y0 en múltiplos de hilada. Lo que queda detrás es la textura de los dos paños."""
    n = int(round((y1 - y0) / HIL))
    if n < 1:
        return
    R = np.random.default_rng(b.azar('esquina', clave).randrange(1 << 31))
    A_, C, D = (np.array((q[0], q[1]), float) for q in (a, c, d))
    da, db = (A_ - C) / np.linalg.norm(A_ - C), (D - C) / np.linalg.norm(D - C)
    na, nb = np.array((-da[1], da[0])), np.array((db[1], -db[0]))
    e = (na + nb) / (1 + na @ nb)
    i = np.arange(n)
    t = R.uniform(*bulto, n)[:, None]
    lo, hi = y0 + HIL * i + 0.0135 + R.normal(0, .0012, n), y0 + HIL * i + 0.0565 + R.normal(0, .0012, n)
    imp = i % 2 == 1
    la = (np.where(imp, largos[1], largos[0]) + R.uniform(-.025, .025, n))[:, None]
    lb = (np.where(imp, largos[0], largos[1]) + R.uniform(-.025, .025, n))[:, None]
    esq, fa, fb = C + e * t, C + da * la + na * t, C + db * lb + nb * t
    g0, ga, gb = np.broadcast_to(C - e * .004, (n, 2)), C + da * la - na * .004, C + db * lb - nb * .004
    q3 = lambda p, y: np.stack([p[:, 0], y, p[:, 1]], 1)  # noqa: E731
    cara = lambda p, q: np.stack([q3(p, lo), q3(q, lo), q3(q, hi), q3(p, hi)], 1)  # noqa: E731
    cama = lambda p, q, r, s, y: np.stack([q3(p, y), q3(q, y), q3(r, y), q3(s, y)], 1)  # noqa: E731
    v = R.integers(0, 36, n) * HIL + .0145
    x = R.uniform(0, 2, n)
    o = np.zeros(n)
    f_uv = lambda L: np.stack([np.stack([x, v], 1), np.stack([x + L, v], 1), np.stack([x + L, v + .041], 1), np.stack([x, v + .041], 1)], 1)  # noqa: E731
    c_uv = np.stack([np.stack([x, v], 1), np.stack([x + .2, v], 1), np.stack([x + .2, v + .008], 1), np.stack([x, v + .008], 1)], 1)
    n3 = lambda k: np.broadcast_to(np.array((k[0], 0.0, k[1])), (n, 3))  # noqa: E731
    arr, aba = np.broadcast_to((0, 1.0, 0), (n, 3)), np.broadcast_to((0, -1.0, 0), (n, 3))
    Q = [cara(fa, esq), cara(esq, fb), cama(fa, esq, g0, ga, hi), cama(esq, fb, gb, g0, hi), cama(fa, esq, g0, ga, lo), cama(esq, fb, gb, g0, lo), cara(ga, fa), cara(fb, gb)]
    T = [f_uv(la[:, 0]), f_uv(lb[:, 0]), c_uv, c_uv, c_uv, c_uv, c_uv, c_uv]
    N = [n3(na), n3(nb), arr, arr, aba, aba, n3(da), n3(db)]
    k = R.uniform(0.84, 1.04, n)
    col = np.minimum(1.0, np.stack([k * tinte[0], k * tinte[1], k * tinte[2], o + 1], 1))
    # la cara de arriba no se ve por encima de los ojos, y a más de ocho metros un canto de un centímetro no llega al píxel
    alto, lejos = lo > 17.9, lo > 25.0
    canto = lo < 23.0
    ve = [o == 0, o == 0, ~alto, ~alto, ~lejos, ~lejos, canto, canto]
    Q, T, N, K = (np.concatenate([q[m] for q, m in zip(L, ve)]) for L in (Q, T, N, [col] * 8))
    z.quads(B, 'alb_ladrillo', Q, T, N, K, 'vc', celda=geo.cell_of(c[0], c[1]))


def moldura(B, linea, perfil, cerrado=False, tapas=(False, False), largo=2.6, u0=0.0, solo=None):
    """Moldura corrida a lo largo de una línea en planta (en el sentido del contorno, con el muro a su derecha). perfil: [(w, y, mat, tinte), …]
    de abajo arriba y de dentro afuera; el material de cada tramo es el de su punto de arranque. Con ingletes en las esquinas."""
    ej = [tuple(q) for q in linea]
    sg = list(zip(ej, ej[1:] + ([ej[0]] if cerrado else [])))
    ws = sorted({q[0] for q in perfil})
    of = {w: b.desplaza(ej, w, cerrado) if abs(w) > 1e-6 else ej for w in ws}
    n = len(ej)
    g = {}
    for i, (a, c) in enumerate(sg):
        L = math.dist(a, c)
        if solo is not None and i not in solo:
            u0 += L
            continue
        d = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        nr = np.array((d[1], 0.0, -d[0]))
        m = max(1, int(L / largo + 0.5))
        for (w0, y0, mat, tin), (w1, y1, _, _) in zip(perfil, perfil[1:]):
            A0, C0, A1, C1 = of[w0][i], of[w0][(i + 1) % n], of[w1][i], of[w1][(i + 1) % n]
            h = nr * (y1 - y0) - np.array((0, 1.0, 0)) * (w1 - w0)
            k = g.setdefault((mat, tin), ([], [], []))
            for j in range(m):
                s0, s1 = j / m, (j + 1) / m
                e = lambda p, q, s: (p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s)  # noqa: E731
                p0, p1, p2, p3 = e(A0, C0, s0), e(A0, C0, s1), e(A1, C1, s1), e(A1, C1, s0)
                k[0].append([(p0[0], y0, p0[1]), (p1[0], y0, p1[1]), (p2[0], y1, p2[1]), (p3[0], y1, p3[1])])
                x0, x1 = -(u0 + L * s0), -(u0 + L * s1)
                v0, v1 = (y0, y1) if abs(y1 - y0) > 0.4 * abs(w1 - w0) else (w0 + .014, w1 + .014)
                k[1].append([(x0, v0), (x1, v0), (x1, v1), (x0, v1)])
                k[2].append(h)
        u0 += L
    for (mat, tin), (Q, T, N) in g.items():
        z.quads(B, mat, Q, T, N, tin, 'vc')
    for k, lado in ((0, tapas[0]), (-1, tapas[1])):               # testa del perfil
        if not lado:
            continue
        a, c = sg[k]
        L = math.dist(a, c)
        d = ((a[0] - c[0]) / L, (a[1] - c[1]) / L) if k == 0 else ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        q = [(w, y) for w, y, *_ in perfil]
        q = q + [(min(w for w, _ in q) - 0.02, q[-1][1]), (min(w for w, _ in q) - 0.02, q[0][1])]
        pp, tr = b.triangula([_ccw(q)])
        nr = ((c[1] - a[1]) / L, -(c[0] - a[0]) / L)
        o = ej[k]
        pts = [(o[0] + nr[0] * w, y, o[1] + nr[1] * w) for w, y in pp]
        nn = np.cross(np.array(pts[tr[0][1]]) - pts[tr[0][0]], np.array(pts[tr[0][2]]) - pts[tr[0][0]])
        if nn[0] * d[0] + nn[2] * d[1] < 0:
            tr = [t[::-1] for t in tr]
        b.malla(B, perfil[0][2], pts, tr, pp, perfil[0][3], 'vc')


class Faldon:
    """Faldón de teja. q0, q1: extremos de la línea de bocas en planta, izquierda y derecha vistas desde fuera; y: su cota (o dos); cae: tangente."""

    def __init__(s, q0, q1, y, cae):
        y0, y1 = y if isinstance(y, (tuple, list)) else (y, y)
        s.P0, s.P1 = np.array((q0[0], y0, q0[1])), np.array((q1[0], y1, q1[1]))
        d = s.P1 - s.P0
        s.L = float(np.linalg.norm(d))
        s.U = d / s.L
        n = np.array((-d[2], 0.0, d[0])) / math.hypot(d[0], d[2])          # hacia fuera
        s.n = n
        c = math.cos(math.atan(cae))
        D = np.array((n[0] * c, -cae * c, n[2] * c))
        D -= s.U * (D @ s.U)
        s.D = D / np.linalg.norm(D)
        s.N = np.cross(s.D, s.U)
        if s.N[1] < 0:
            s.N = -s.N
        s.cae = cae

    def y(s, x, zz):
        """Cota del plano de asiento en (x, z)."""
        k = s.P0
        return k[1] - (s.N[0] * (x - k[0]) + s.N[2] * (zz - k[2])) / s.N[1]

    def tejas(s, B, rnd, seg=4, largo=0.46, tinte=TEJA, relleno=True, canales=True, t0=0.0, t1=0.0, vuelo=0.42):
        L = s.L - t0 - t1
        n = max(1, int(round(L / z.T_TEJA)))
        m = s.P0 + s.U * (t0 + L / 2)
        z.hilera(B, s.P0 + s.U * t0, s.U, s.D, s.N, n, largo, rnd, geo.cell_of(m[0], m[2]), False, seg, L / n, tuple(c * 0.92 for c in MORTERO[:3]) + (1,), tinte, canales, relleno)
        if vuelo:                                               # envés del vuelo: sin él se ve el cielo entre las tejas
            a, c = s.P0 + s.U * t0 - s.D * 0.03, s.P0 + s.U * (s.L - t1) - s.D * 0.03
            e = -s.D * (vuelo - 0.03)
            k = max(1, int(L / 3))
            q = [[a + (c - a) * i / k, a + (c - a) * (i + 1) / k, a + (c - a) * (i + 1) / k + e, a + (c - a) * i / k + e] for i in range(k)]
            z.quads(B, 'alb_teja', q, [[(L * i / k, 0), (L * (i + 1) / k, 0), (L * (i + 1) / k, vuelo), (L * i / k, vuelo)] for i in range(k)], -s.N, var(tinte, 0.8), 'vc', celda=geo.cell_of(m[0], m[2]))
            # tabica que cierra entre la cornisa y las tejas: de lejos la vista entra más tendida que la pendiente y se colaba el cielo
            t = [[p_[3], p_[2], np.array((p_[2][0], c[1] - 0.06, p_[2][2])), np.array((p_[3][0], a[1] - 0.06, p_[3][2]))] for p_ in q] if abs(a[1] - c[1]) < 1e-3 else []
            z.quads(B, 'alb_cal', t, None, s.n, tuple(k_ * 0.55 for k_ in MORTERO[:3]) + (1,), 'vc', celda=geo.cell_of(m[0], m[2]))

    def agua(s, B, planta, tinte=TEJA, alza=0.045, desde=0.30, modo='lm'):
        """Cubre el polígono en planta con la textura de teja, con las calles alineadas con las bocas."""
        pts = [(x, s.y(x, zz) + alza, zz) for x, zz in planta]
        n = max(1, int(round(s.L / z.T_TEJA)))
        k = n * z.T_TEJA / s.L
        uv = [(float((np.array(p) - s.P0) @ s.U) * k, -float((np.array(p) - s.P0) @ s.D)) for p in pts]
        p2, tr = b.triangula([[(p[0], p[2]) for p in pts]])
        if len(p2) != len(pts):
            pts = [(x, s.y(x, w) + alza, w) for x, w in p2]
        else:
            pts = [(x, s.y(x, w) + alza, w) for x, w in p2]
        uv = [(float((np.array(p) - s.P0) @ s.U) * k, -float((np.array(p) - s.P0) @ s.D)) for p in pts]
        b.malla(B, 'alb_teja', pts, [t[::-1] for t in tr], uv, tinte, modo)


def lima(B, A_, C, rnd, r=0.105, tinte=TEJA, seg=4, paso=0.36):
    m = ((A_[0] + C[0]) / 2, (A_[2] + C[2]) / 2)
    z.media_cana(B, A_, C, (0, 1, 0), rnd, geo.cell_of(*m), r, False, tinte, seg, paso)


def disco(B, mat, c, r, y, color, n=16, arriba=True, celda=None):
    pts = [(c[0], y, c[1])] + [(c[0] + r * math.cos(2 * math.pi * i / n), y, c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    tr = [(0, 1 + (i + 1) % n, 1 + i) if arriba else (0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    b.malla(B, mat, pts, tr, [(p[0], p[2]) for p in pts], color, 'vc', celda=celda)


def torno(B, mat, c, perfil, n=16, color=(1, 1, 1, 1), modo='vc', gallones=0, prof=0.0, celda=None):
    """Pieza de revolución vertical en c = (x, z): perfil [(radio, cota), …] de abajo arriba por fuera, con normales suaves.
    gallones: ondula el radio (platos de fuente)."""
    pf = np.array(perfil, float)
    a = np.linspace(0, 2 * math.pi, n + 1)
    g = 1 + (prof * (np.abs(np.cos(a * gallones / 2)) - 0.5) if gallones else 0.0 * a)
    k = np.where((pf[:, 0] > 0.02), 1.0, 0.0)[:, None]
    R = pf[:, :1] * (1 + (g[None] - 1) * k)
    Q = np.stack([c[0] + R * np.cos(a), np.broadcast_to(pf[:, 1:], R.shape), c[1] + R * np.sin(a)], -1)
    t = np.gradient(pf, axis=0)
    # aristas vivas: puntos repetidos en el perfil
    nr = np.stack([t[:, 1], -t[:, 0]], 1)
    nr /= np.maximum(1e-9, np.linalg.norm(nr, axis=1, keepdims=True))
    M = np.stack([nr[:, :1] * np.cos(a), np.broadcast_to(nr[:, 1:], R.shape), nr[:, :1] * np.sin(a)], -1)
    s = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(pf, axis=0).T))))
    uv = np.stack(np.broadcast_arrays(a[None] * max(0.05, pf[:, 0].max()), s[:, None]), -1)
    q = lambda X: np.stack([X[:-1, :-1], X[:-1, 1:], X[1:, 1:], X[1:, :-1]], 2).reshape(-1, 4, X.shape[-1])  # noqa: E731
    qp, qn, qu = q(Q), q(M), q(uv)
    ar = np.linalg.norm(np.cross(qp[:, 2] - qp[:, 0], qp[:, 3] - qp[:, 1]), axis=1) > 1e-7
    z.quads(B, mat, qp[ar], qu[ar], qn[ar].mean(1), color, modo, qn[ar], celda or geo.cell_of(*c))


def colision(B, a, c, y0, y1, superficie='brick'):
    v = [(a[0], y0, a[1]), (c[0], y0, c[1]), (c[0], y1, c[1]), (a[0], y1, a[1])]
    b.col_tris(B, v, [(0, 2, 1), (0, 3, 2)], superficie)
