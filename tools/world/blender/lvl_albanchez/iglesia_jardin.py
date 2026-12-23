"""El jardincillo del rincón de la torre (fotos 005, 057 y 058): bordillo y verja curva con nudos, solado de losas irregulares, fuente
de mármol de dos platos gallonados en su pileta de cantos, palmera, cañas de Indias, macetas y manguera. Y los tres cables que cruzan
delante de la fachada (ajustados sobre las fotos 001 y 004)."""
import math

import numpy as np

from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import iglesia_piezas as p
from .iglesia_piezas import P, loc

NEGRO = (0.020, 0.021, 0.024, 0.45)
MARMOL = (0.56, 0.53, 0.485, 0.38)
BARRO = (0.42, 0.145, 0.075, 0.8)
HOJA = (0.045, 0.105, 0.022, 0.55)
# borde exterior medido en 005 (cota del suelo real, 0,2 m por encima del MDT en ese rincón)
BORDE = [(-0.33, 8.35), (-0.82, 7.96), (-1.40, 7.71), (-2.10, 7.55), (-2.90, 7.70), (-3.60, 8.25), (-4.05, 9.05), (-4.27, 10.0), (-4.33, 11.27)]
FUENTE = (-2.40, 8.95)


def _curva(pts, n):
    """Catmull-Rom por los puntos, remuestreada a pasos iguales."""
    q = np.array([pts[0]] + list(pts) + [pts[-1]], float)
    out = []
    for i in range(1, len(q) - 2):
        a, c, d, e = q[i - 1:i + 3]
        for t in np.linspace(0, 1, 12, endpoint=False):
            out.append(0.5 * (2 * c + (d - a) * t + (2 * a - 5 * c + 4 * d - e) * t * t + (3 * c - a - 3 * d + e) * t ** 3))
    out.append(q[-1])
    out = np.array(out)
    s = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(out, axis=0).T))))
    t = np.linspace(0, s[-1], n + 1)
    return np.stack([np.interp(t, s, out[:, 0]), np.interp(t, s, out[:, 1])], 1), s[-1]


def jardin(B, ctx):
    r = b.azar('jardincillo')
    N = 24
    cv, L = _curva(BORDE, N)
    ej = [P(*q) for q in cv]                                     # de la torre a la casa
    y = lambda x, zz: float(ctx.suelo(x, zz))  # noqa: E731
    C = geo.cell_of(*P(-2.4, 9.5))
    alto = [y(*q) for q in ej]
    # el bordillo va seguido, sin copiar los baches
    alto = [sum(alto[max(0, i - 3):i + 4]) / len(alto[max(0, i - 3):i + 4]) for i in range(N + 1)]
    den = b.desplaza(ej, 0.15)
    s_ = 1 if math.dist(den[4], P(*FUENTE)) < math.dist(ej[4], P(*FUENTE)) else -1
    den = b.desplaza(ej, 0.15 * s_)
    eje = b.desplaza(ej, 0.075 * s_)
    cem = (0.86, 0.80, 0.72, 1)
    Q, H_, T = [], [], []
    s = 0.0
    for i in range(N):
        a, c, a2, c2, ya, yc = ej[i], ej[i + 1], den[i], den[i + 1], alto[i] + .13, alto[i + 1] + .13
        d = math.dist(a, c)
        fu = np.array((a2[0] - a[0], 0, a2[1] - a[1])) * -1
        Q += [[(a[0], ya - .5, a[1]), (c[0], yc - .5, c[1]), (c[0], yc - .015, c[1]), (a[0], ya - .015, a[1])],
              [(a[0], ya - .015, a[1]), (c[0], yc - .015, c[1]), (c[0] + (c2[0] - c[0]) * .1, yc, c[1] + (c2[1] - c[1]) * .1), (a[0] + (a2[0] - a[0]) * .1, ya, a[1] + (a2[1] - a[1]) * .1)],
              [(a[0] + (a2[0] - a[0]) * .1, ya, a[1] + (a2[1] - a[1]) * .1), (c[0] + (c2[0] - c[0]) * .1, yc, c[1] + (c2[1] - c[1]) * .1), (c2[0], yc, c2[1]), (a2[0], ya, a2[1])],
              [(a2[0], ya - .15, a2[1]), (c2[0], yc - .15, c2[1]), (c2[0], yc, c2[1]), (a2[0], ya, a2[1])]]
        H_ += [fu, fu + (0, .15, 0), (0, 1, 0), -fu]
        T += [[(s, 0), (s + d, 0), (s + d, .48), (s, .48)], [(s, .48), (s + d, .48), (s + d, .5), (s, .5)], [(s, .5), (s + d, .5), (s + d, .64), (s, .64)], [(s, .5), (s + d, .5), (s + d, .65), (s, .65)]]
        s += d
    z.quads(B, 'alb_cal_vieja', Q, T, H_, cem, 'vc', celda=C)
    # solado: losas irregulares, siete centímetros sobre la calle
    cas = [P(-4.33, 11.30), P(-.52, 11.62), P(-.36, 9.98)]
    an = [tuple(q) for q in den] + cas
    an = an if b.area(an) > 0 else an[::-1]
    pil = [(P(*FUENTE)[0] + .60 * math.cos(t), P(*FUENTE)[1] + .60 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 21)[:-1]]
    b.tapa(B, 'alb_cemento', [an, pil], lambda x, zz: ctx.suelo(x, zz) + .070, tinte=(.62, .56, .50, 1), paso=1.2, celda=C)
    _solado(B, ctx, an, r, C)
    # verja
    of = [(q[0], a) for q, a in zip(zip(eje), alto)]
    pt = lambda i, h: (of[i][0][0], of[i][1] + h, of[i][0][1])  # noqa: E731
    for h, rr in ((1.02, .020), (.84, .012), (.24, .012)):
        z.tubo(B, 'iron', [pt(i, h) for i in range(N + 1)], rr, 6 if h > 1 else 4, NEGRO, celda=C)
    for i in range(0, N + 1, 6):
        x, yy, w = pt(i, .10)
        z.tubo(B, 'iron', [(x, yy, w), (x, yy + .97, w)], .022, 4, NEGRO, celda=C)
    nb = int(L / .125)
    ii = np.linspace(0, N, nb + 1)
    f = np.array([(q[0], a, q[1]) for q, a in zip(eje, alto)])
    for k, t in enumerate(ii[1:-1]):
        i = min(N - 1, int(t))
        o = f[i] + (f[i + 1] - f[i]) * (t - i)
        z.tubo(B, 'iron', [tuple(o + (0, .24, 0)), tuple(o + (0, .84, 0))], .0072, 4, NEGRO, celda=C)
        for h in ((.42, .52) if k % 2 else (.56, .66)):
            p.torno(B, 'iron', (o[0], o[2]), [(.007, o[1] + h - .024), (.0185, o[1] + h), (.007, o[1] + h + .024)], 5, NEGRO, celda=C)
    for a, c, ya in zip(ej[::3], ej[3::3], alto[::3]):
        p.colision(B, a, c, ya - .3, ya + 1.0, 'metal')
    _fuente(B, ctx, r, C)
    _plantas(B, ctx, r, C)


def _corta(q, o, n):
    """Lo que queda de un polígono convexo al lado de la recta (o, n) al que apunta -n."""
    out = []
    for a, c in zip(q, q[1:] + q[:1]):
        da, dc = (a - o) @ n, (c - o) @ n
        if da <= 0:
            out.append(a)
        if (da < 0) != (dc < 0) and abs(da - dc) > 1e-9:
            out.append(a + (c - a) * (da / (da - dc)))
    return out


def _solado(B, ctx, an, r, C):
    """Losas irregulares de medio metro con su junta de mortero (foto 058): reparto de Voronoi recortado al contorno."""
    A = [np.array(q) for q in an]
    ce = sum(A) / len(A)
    lo, hi = np.min(A, 0), np.max(A, 0)
    sem = []
    for _ in range(900):
        q = np.array((r.uniform(lo[0], hi[0]), r.uniform(lo[1], hi[1])))
        if all(np.linalg.norm(q - k) > .43 for k in sem):
            sem.append(q)
    f = P(*FUENTE)
    for i, o in enumerate(sem):
        q = [o + np.array(k) for k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k, w in enumerate(sem):
            if k != i and np.linalg.norm(w - o) < 1.6:
                n = (w - o) / np.linalg.norm(w - o)
                q = _corta(q, (o + w) / 2 - n * .011, n)
        for a, c in zip(A, A[1:] + A[:1]):
            n = np.array((c[1] - a[1], a[0] - c[0]))
            n = n / max(1e-9, np.linalg.norm(n))
            n = n if n @ (ce - a) < 0 else -n
            if len(q) > 2:
                q = _corta(q, a - n * .012, n)
        if len(q) < 3 or max(np.linalg.norm(k - f) for k in q) < .60 or abs(b.area([tuple(k) for k in q])) < .012:
            continue
        m = sum(q) / len(q)
        n = []
        for a, c, d in zip(q[-1:] + q[:-1], q, q[1:] + q[:1]):          # esquinas matadas
            n += [c + (a - c) * min(.3, .05 / max(.05, np.linalg.norm(a - c))), c + (d - c) * min(.3, .05 / max(.05, np.linalg.norm(d - c)))]
        n = n if b.area([tuple(k) for k in n]) > 0 else n[::-1]
        t = r.choice(((1, .86, .78), (.95, .84, .76), (.88, .72, .64), (1, .92, .84), (.84, .76, .70)))
        g = r.uniform(0, 6.28)
        y = lambda k: float(ctx.suelo(k[0], k[1])) + .078  # noqa: E731
        uv = [((k - m)[0] * math.cos(g) - (k - m)[1] * math.sin(g) + i * .37, (k - m)[0] * math.sin(g) + (k - m)[1] * math.cos(g) + i * .61) for k in n]
        b.malla(B, 'alb_cal_vieja', [(k[0], y(k), k[1]) for k in n], [tuple(range(len(n)))[::-1]], uv, (*[c * r.uniform(.80, .92) for c in t], 1), 'vc', celda=C)


def _fuente(B, ctx, r, C):
    x, w = P(*FUENTE)
    y = float(ctx.suelo(x, w)) + .075
    c = (x, w)
    # pileta: brocal bajo de obra con cantos encima y dos dedos de agua
    p.torno(B, 'alb_cemento', c, [(.70, y - .15), (.69, y + .06), (.665, y + .085), (.56, y + .085), (.545, y + .06), (.54, y - .10)], 24, (.62, .55, .47, 1), celda=C)
    B.poly('water', [(x + .55 * math.cos(a), y + .035, w + .55 * math.sin(a)) for a in np.linspace(2 * math.pi, 0, 25)[:-1]], (1, 1, 1, 1), 'nb')
    p.disco(B, 'alb_cemento', c, .56, y - .06, (.34, .31, .24, 1), 20, celda=C)
    for i in range(19):
        a = 2 * math.pi * (i + r.uniform(-.25, .25)) / 19
        q = r.choice(((.55, .50, .44), (.62, .58, .52), (.42, .36, .30), (.50, .40, .33), (.34, .33, .33)))
        _canto(B, (x + .615 * math.cos(a), y + .10, w + .615 * math.sin(a)), r.uniform(.050, .085), r.uniform(.045, .065), r.uniform(.030, .05), a + r.uniform(-.5, 2), (*p.var(q, r.uniform(.42, .62))[:3], .75), C)
    m = MARMOL
    B_ = lambda pf, n=16, col=m, g=0, d=0.0: p.torno(B, 'flat', c, [(q, y + h) for q, h in pf], n, col, gallones=g, prof=d, celda=C)  # noqa: E731
    B_([(.20, -.06), (.20, .10), (.175, .115), (.175, .13), (.13, .15)], 8)
    B_([(.13, .13), (.10, .17), (.062, .20), (.060, .22), (.085, .26), (.095, .33), (.085, .42), (.058, .52), (.050, .56), (.066, .585), (.066, .60), (.052, .62), (.072, .72), (.070, .78), (.05, .83)], 14)
    B_([(.05, .80), (.12, .82), (.24, .865), (.325, .915), (.368, .965), (.375, .985), (.352, .985), (.30, .935), (.16, .905), (.04, .90)], 48, m, 16, .10)
    B.poly('water', [(x + .325 * math.cos(a), y + .955, w + .325 * math.sin(a)) for a in np.linspace(2 * math.pi, 0, 21)[:-1]], (1, 1, 1, 1), 'nb')
    B_([(.05, .90), (.056, .98), (.040, 1.02), (.052, 1.05), (.056, 1.12), (.046, 1.20), (.034, 1.27), (.046, 1.30), (.046, 1.315), (.030, 1.34), (.03, 1.40)], 12)
    B_([(.03, 1.385), (.08, 1.40), (.155, 1.44), (.205, 1.49), (.22, 1.52), (.205, 1.52), (.15, 1.475), (.03, 1.46)], 42, m, 14, .10)
    B_([(.045, 1.45), (.05, 1.52), (.026, 1.55), (.05, 1.585), (.058, 1.62), (.044, 1.665), (.018, 1.70), (.004, 1.725)], 12)
    # manchas de cal y óxido por donde rebosa
    for a0 in (.4, 1.9, 3.3, 5.0):
        e = [(x + q * math.cos(a0 + da), y + h, w + q * math.sin(a0 + da)) for q, h, da in ((.334, .912, -.10), (.334, .912, .10), (.255, .864, .06), (.255, .864, -.06))]
        z.quads(B, 'flat', [e], None, (math.cos(a0), -1.0, math.sin(a0)), (.52, .37, .22, .6), 'vc', celda=C)
    p.colision(B, *[(x + .2 * math.cos(a), w + .2 * math.sin(a)) for a in (0, 2.1)], y, y + 1.6, 'tile')


def _canto(B, o, a, c, h, giro, col, C):
    """Canto rodado: elipsoide de pocas caras, medio hundido."""
    n = 6
    t = [giro + 2 * math.pi * i / n for i in range(n)]
    e1, e2 = np.array((math.cos(giro), 0, math.sin(giro))), np.array((-math.sin(giro), 0, math.cos(giro)))
    an = lambda k, y: [np.array(o) + (e1 * a * math.cos(q - giro) + e2 * c * math.sin(q - giro)) * k + (0, y, 0) for q in t]  # noqa: E731
    R = [an(.8, -h * .8), an(1.0, 0.0), an(.72, h * .7)]
    Q = [[R[j][i], R[j][(i + 1) % n], R[j + 1][(i + 1) % n], R[j + 1][i]] for j in range(2) for i in range(n)]
    nn = [[(np.array(k) - o) / (a, h, c) for k in q] for q in Q]
    nn = np.array(nn)
    nn /= np.linalg.norm(nn, axis=2, keepdims=True)
    z.quads(B, 'flat', Q, None, nn.mean(1), col, 'vc', nn, C)
    top = [tuple(k) for k in R[2]]
    b.malla(B, 'flat', top, [tuple(range(n))[::-1]], [(0, 0)] * n, col, 'vc', True, celda=C)


def _hojas(B, Q, N, K, C):
    """Hojas por las dos caras, con la normal hacia arriba para que las de sombra no queden negras."""
    Q, N, K = np.array(Q), np.array(N, float), np.array(K)
    M = N + (0, .9, 0)
    M /= np.linalg.norm(M, axis=1, keepdims=True)
    M = np.repeat(M[:, None], 4, 1)
    z.quads(B, 'flat', np.concatenate([Q, Q]), None, np.concatenate([N, -N]), np.concatenate([K, K * (.8, .85, .8, 1)]), 'nb', np.concatenate([M, M]), C)


def _maceta(B, x, y, w, R, h, col, C, n=14):
    p.torno(B, 'flat', (x, w), [(R * .72, y), (R * .93, y + h * .84), (R, y + h * .84), (R * 1.02, y + h), (R * .92, y + h), (R * .90, y + h * .86)], n, col, celda=C)
    p.disco(B, 'flat', (x, w), R * .92, y + h * .88, (.045, .03, .02, .95), n, celda=C)


def _plantas(B, ctx, r, C):
    sue = lambda x, w: float(ctx.suelo(x, w))  # noqa: E731
    # palmera joven en su macetón
    x, w = P(-1.45, 10.30)
    y = sue(x, w) + .075
    _maceta(B, x, y, w, .24, .36, BARRO, C)
    p.torno(B, 'flat', (x, w), [(.07, y + .3), (.085, y + .42), (.07, y + .55), (.03, y + .62)], 8, (.11, .075, .045, .95), celda=C)
    Q, N, K = [], [], []
    tor = np.array(P(-.35, 10.3)) - (x, w)
    cas = np.array(P(-1.45, 11.55)) - (x, w)
    tor, cas = tor / np.linalg.norm(tor), cas / np.linalg.norm(cas)
    for i in range(15):
        a = i * 2.39996 + r.uniform(-.2, .2)
        d = np.array((math.cos(a), math.sin(a)))
        L = r.uniform(1.35, 1.95)
        ab = r.uniform(.45, 1.0) if i > 4 else r.uniform(.15, .4)               # las de dentro, más tiesas
        ab = min(ab, 1.15 / L if max(d @ tor, d @ cas) > .35 else 2)
        t = np.linspace(0, 1, 13)
        rx = L * (t * ab * .85 + .10 * t * t)
        ry = L * (t * math.sqrt(max(.1, 1 - (ab * .8) ** 2)) - .62 * ab * t ** 2.4)
        R = np.stack([x + d[0] * rx, y + .55 + ry, w + d[1] * rx], 1)
        z.tubo(B, 'flat', R[::3], .009, 3, (.10, .13, .04, .6), 'nb', C)
        lat = np.array((-d[1], 0, d[0]))
        tg = np.gradient(R, axis=0)
        tg /= np.linalg.norm(tg, axis=1, keepdims=True)
        for j in np.linspace(1.6, 11.8, 17):
            k = int(j)
            o = R[k] + (R[min(12, k + 1)] - R[k]) * (j - k)
            u = j / 12
            l = L * .24 * math.sin(math.pi * min(1, .18 + .80 * u)) + .05
            up = np.cross(lat, tg[k])
            up = up if up[1] > 0 else -up
            for s in (1, -1):
                e = lat * s * .80 + tg[k] * .62 + up * .20
                e = e / np.linalg.norm(e) * l * r.uniform(.9, 1.1) + (0, -.05 * l, 0)
                g = tg[k] * .011
                Q.append([o - g, o + g, o + e * .55 + g * .9, o + e])
                n = np.cross(e, g)
                N.append((n if n[1] > 0 else -n) / np.linalg.norm(n))
                f = r.uniform(.75, 1.2)
                K.append((.065 * f, .125 * f, .030 * f, .55))
    _hojas(B, Q, N, K, C)
    # cañas de Indias contra la torre: hojas anchas y flor roja
    Q, N, K = [], [], []
    for i in range(11):
        x, w = P(-.95 + r.uniform(-.30, .30), 8.95 + r.uniform(-.38, .38))
        y, h = sue(x, w) + .06, r.uniform(1.0, 1.55)
        z.tubo(B, 'flat', [(x, y, w), (x + r.uniform(-.05, .05), y + h, w + r.uniform(-.05, .05))], .012, 4, (.05, .09, .025, .6), 'nb', C)
        for j in range(5):
            a = r.uniform(0, 6.28)
            d = np.array((math.cos(a), 0, math.sin(a)))
            if d @ np.array((*[(P(1, 0)[0] - P(0, 0)[0])], 0, P(1, 0)[1] - P(0, 0)[1])) > .5:
                d = -d
            lat = np.array((-d[2], 0, d[0]))
            l, an = r.uniform(.34, .52), r.uniform(.055, .085)
            o = np.array((x, y + h * (.12 + .17 * j), w))
            e0, e1, e2, e3 = o + d * .02, o + d * l * .38 + (0, l * .42, 0), o + d * l * .78 + (0, l * .58, 0), o + d * l * 1.05 + (0, l * .45, 0)
            f = r.uniform(.7, 1.25)
            col = (.050 * f, .13 * f, .028 * f, .42)
            for s in (1, -1):
                q = [(e0, e0 + lat * s * an * .3, e1 + lat * s * an + (0, .025, 0), e1), (e1, e1 + lat * s * an + (0, .025, 0), e2 + lat * s * an * .8 + (0, .02, 0), e2), (e2, e2 + lat * s * an * .8 + (0, .02, 0), e3 + lat * s * .003, e3)]
                for k in q:
                    n = np.cross(k[1] - k[0], k[2] - k[1])
                    Q.append(list(k)); N.append((n if n[1] > 0 else -n) / max(1e-9, np.linalg.norm(n))); K.append(col)
        if i % 3 != 2:                                          # espiga de flor
            for j in range(5):
                a = j * 2.4
                d = np.array((math.cos(a), 0, math.sin(a)))
                o = np.array((x, y + h + .02 + .035 * j, w))
                lat = np.array((-d[2], 0, d[0])) * .032
                Q.append([o - lat * .3, o + lat * .3, o + d * .075 + lat + (0, .05, 0), o + d * .075 - lat + (0, .05, 0)])
                N.append(d * .4 + (0, 1.0, 0)); K.append((.50, .010, .008, .8))
    _hojas(B, Q, N, K, C)
    # macetas de la calle y de dentro (situadas en 005)
    def kit(pid, u, v, e, dy=0.0, dentro=False):
        x, w = P(u, v)
        ctx.prop(pid, x, w, r.uniform(0, 6.28), dy=dy + (.075 if dentro else 0), escala=e)
    kit('shrub_pot_045', -.66, 7.10, 1.25)
    kit('shrub_pot_045', -3.62, 7.35, 1.30)
    kit('pot_basil_01', -4.02, 7.98, 1.25)
    kit('pot_geraniums_01', -4.40, 8.70, 1.15)
    kit('shrub_pot_045', -4.62, 9.55, 1.45)
    kit('pot_basil_01', -4.66, 10.35, 1.35)
    kit('shrub_pot_045', -4.72, 11.05, 1.2)
    kit('pot_geraniums_01', -1.95, 7.98, .62, dentro=True)
    kit('pot_basil_01', -2.45, 7.92, .60, dentro=True)
    kit('pot_geraniums_01', -3.35, 10.85, 1.0, dentro=True)
    kit('shrub_pot_045', -3.85, 10.55, 1.1, dentro=True)
    x, w = P(-2.35, 11.05)
    a, c = P(-4.33, 11.27), P(-.52, 11.6)
    ctx.prop('shrub_planter_05x15', x, w, math.atan2(-(c[1] - a[1]), c[0] - a[0]) + math.pi / 2, dy=.075, escala=.60)
    # pita en su tiesto, fuera, junto a las piedras
    x, w = P(-3.02, 7.18)
    y = sue(x, w)
    _maceta(B, x, y - .01, w, .15, .26, BARRO, C)
    ctx.prop('agave_01', x, w, .7, y=y + .22, escala=.27)
    for q in ((-3.25, 7.02), (-3.40, 7.08), (-3.75, 7.06), (-.42, 6.95), (-.90, 6.94)):
        x, w = P(*q)
        _canto(B, (x, sue(x, w) + .03, w), r.uniform(.09, .14), r.uniform(.07, .10), .055, r.uniform(0, 3), (.27 * r.uniform(.8, 1.1), .245, .21, .85), C)
    # manguera verde enroscada
    x, w = P(-1.35, 8.28)
    y = sue(x, w) + .09
    t = np.linspace(0, 2 * math.pi * 3.3, 46)
    R = .21 + .035 * np.sin(t * 1.31) + .02 * np.cos(t * .43)
    h = [(x + q * math.cos(k), y + .016 * k / 6.28, w + q * .85 * math.sin(k)) for q, k in zip(R, t)]
    h += [(x + .35, y, w + .28), (x + .52, y, w + .62), P(-.45, 9.55)[:1] + (y + .02,) + P(-.45, 9.55)[1:]]
    z.tubo(B, 'plastic', h, .011, 5, (.02, .36, .13, .4), celda=C)


def cables(B, ctx):
    """Haz grueso trenzado, cable de reparto y acometida: de la casa de enfrente (2672405) a la de la avenida (2672604)."""
    for (u0, v0, h0), (u1, v1, h1), f, rr, n in (((.80, -7.1, 4.84), (-7.56, 2.40, 7.33), .41, .021, 4), ((.86, -7.7, 3.05), (-7.59, 2.61, 5.29), .21, .010, 1), ((.96, -8.7, 3.38), (-7.84, 4.51, 8.18), 1.20, .007, 1)):
        A, D = np.array(p.P3(u0, v0, h0)), np.array(p.P3(u1, v1, h1))
        m = max(8, int(np.linalg.norm(D - A) / .28)) if n > 1 else 14
        t = np.linspace(0, 1, m + 1)
        X = A + (D - A) * t[:, None]
        X[:, 1] -= 4 * f * t * (1 - t)
        d = (D - A) / np.linalg.norm(D - A)
        e1 = np.cross(d, (0, 1.0, 0))
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(e1, d)
        C = geo.cell_of(*((A + D) / 2)[[0, 2]])
        for i in range(n):
            fa = 2 * math.pi * i / n + t * 9.0
            k = X + (np.cos(fa)[:, None] * e1 + np.sin(fa)[:, None] * e2) * (rr * 1.15 if n > 1 else 0)
            z.tubo(B, 'plastic', k, rr, 5 if n > 1 else 4, (.016, .016, .018, .55), celda=C)
        if n > 1:                                               # bridas
            for j in range(2, m, 3):
                z.tubo(B, 'plastic', [X[j] - d * .012, X[j] + d * .012], rr * 2.6, 6, (.012, .012, .013, .5), celda=C)
        for q, s in ((A, -1), (D, 1)):                          # argolla en la fachada
            z.tubo(B, 'iron', [q, q + d * .16 * s], .012, 4, (.10, .10, .10, .6), celda=C)
