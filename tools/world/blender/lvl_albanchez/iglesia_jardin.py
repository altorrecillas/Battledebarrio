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
    m = (.93, .895, .82, 1)                                               # mármol viejo sobre el grano de la cal: con color liso parecía de jabón
    B_ = lambda pf, n=26, col=m, g=0, d=0.0: p.torno(B, 'alb_cal', c, [(q, y + h) for q, h in pf], n, col, gallones=g, prof=d, celda=C)  # noqa: E731
    turbia = (.70, .66, .52, 1)                                           # lo que se moja amarillea y cría verdín
    B_([(.20, -.06), (.20, .10), (.20, .10), (.175, .115), (.175, .13), (.13, .15)], 8, (.62, .60, .47, 1))
    B_([(.13, .13), (.10, .17), (.062, .20), (.060, .22), (.074, .235), (.078, .25), (.085, .26), (.095, .33), (.085, .42), (.058, .52), (.050, .56), (.066, .575), (.070, .585), (.066, .60), (.052, .62), (.066, .68), (.072, .72), (.070, .78), (.05, .83)], 24)
    B_([(.05, .80), (.12, .82), (.24, .865), (.325, .915)], 80, turbia, 20, .10)
    B_([(.325, .915), (.368, .960), (.386, .985), (.384, 1.0), (.368, 1.003), (.352, .99)], 80, m, 20, .10)
    B_([(.352, .99), (.30, .935), (.16, .905), (.04, .90)], 60, (.46, .47, .33, 1), 20, .10)
    B.poly('water', [(x + .325 * math.cos(a), y + .965, w + .325 * math.sin(a)) for a in np.linspace(2 * math.pi, 0, 29)[:-1]], (1, 1, 1, 1), 'nb')
    B_([(.05, .90), (.056, .98), (.040, 1.02), (.052, 1.05), (.058, 1.09), (.056, 1.12), (.046, 1.20), (.034, 1.27), (.046, 1.29), (.050, 1.303), (.046, 1.315), (.030, 1.34), (.03, 1.40)], 22)
    B_([(.03, 1.385), (.08, 1.40), (.155, 1.44)], 64, turbia, 16, .11)
    B_([(.155, 1.44), (.205, 1.49), (.226, 1.515), (.224, 1.53), (.208, 1.53)], 64, m, 16, .11)
    B_([(.208, 1.53), (.15, 1.475), (.03, 1.46)], 48, (.50, .50, .36, 1), 16, .11)
    B_([(.045, 1.45), (.05, 1.52), (.026, 1.55), (.044, 1.572), (.055, 1.60), (.058, 1.62), (.044, 1.665), (.018, 1.70), (.004, 1.725)], 20)
    # manchas de cal y óxido por donde rebosa
    for a0 in (.4, 1.9, 3.3, 5.0):
        e = [(x + q * math.cos(a0 + da), y + h, w + q * math.sin(a0 + da)) for q, h, da in ((.334, .912, -.10), (.334, .912, .10), (.255, .864, .06), (.255, .864, -.06))]
        z.quads(B, 'flat', [e], None, (math.cos(a0), -1.0, math.sin(a0)), (.42, .34, .23, .85), 'vc', celda=C)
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


def _maceta(B, x, y, w, R, h, col, C, n=14):
    p.torno(B, 'flat', (x, w), [(R * .72, y), (R * .93, y + h * .84), (R, y + h * .84), (R * 1.02, y + h), (R * .92, y + h), (R * .90, y + h * .86)], n, col, celda=C)
    p.disco(B, 'flat', (x, w), R * .92, y + h * .88, (.045, .03, .02, .95), n, celda=C)


def _macizo(B, ctx, u, v, R, h, col, pid, escala, r, C, dentro=True, hundido=.03):
    """Macetón torneado con una mata del kit (de las que vienen sin tiesto)."""
    x, w = P(u, v)
    y = float(ctx.suelo(x, w)) + (.075 if dentro else -.01)
    _maceta(B, x, y, w, R, h, col, C, 12)
    ctx.prop(pid, x, w, r.uniform(0, 6.28), y=y + h - hundido, escala=escala)
    if R > .17:
        B.collider_obox((x, y, w), (R * 1.7, h + .25, R * 1.7), 0.0, 'brick')


def _reja_con_tiestos(B, ctx, r, C):
    """Lo que hay en la ventana baja de la casa del fondo (058): tiestos chicos de colores en la reja y una maceta en la pared (el azulejo y el indalo los pone casas.py)."""
    from . import casas, vida
    f = next((f for k, c in casas.casas_del_pueblo(ctx).items() if k == '2672503WG7227S_part2' for f in c.fachadas if abs(f.W - 4.62) < .05 and f.huecos), None)
    if f is None:
        return
    fr, W = b.marco(f.arista.a, f.arista.b, 0.0)
    h = min(f.huecos, key=lambda q: q.v0)
    yaw = math.atan2(fr.W[0], fr.W[2])
    n = 8
    for i in range(n):
        u = h.u0 + .10 + (h.u1 - h.u0 - .20) * i / (n - 1) + r.uniform(-.02, .02)
        pid = r.choice(('pot_geraniums_01', 'pot_basil_01', 'pot_basil_01'))
        k = r.uniform(.36, .46)
        q = fr.p(u, h.v0 + .012, .060)
        vida.planta(B, pid, q, r.uniform(0, 6.28), k, C, r.choice(((vida.ANIL, None), (vida.VERDE, None), (vida.ALMAGRA, None), ((.42, .05, .03), None))) if i % 3 != 1 else None)
    B.kitprop('pot_gitanilla_01', fr.p(3.22, 17.05, .17), yaw, .72)
    vida.aro_pared(B, fr, 3.22, 17.18, .17, .095, C)


def _plantas(B, ctx, r, C):
    """Jardín apretado, como en 057 y 058: palmera y cañas contra la torre, matas grandes en el rincón de la casa y tiestos por todas partes."""
    from . import vida
    sue = lambda x, w: float(ctx.suelo(x, w))  # noqa: E731

    def kit(pid, u, v, e, dy=0.0, dentro=False, giro=None, **kw):
        x, w = P(u, v)
        ctx.prop(pid, x, w, r.uniform(0, 6.28) if giro is None else giro, dy=dy + (.075 if dentro else 0), escala=e, **kw)
    kit('palm_pot_01', -1.40, 10.35, 1.62, dentro=True, giro=1.1)
    for u, v, e in ((-.95, 8.62, 1.28), (-.82, 9.22, 1.42), (-1.18, 9.02, 1.10), (-.86, 9.80, 1.25)):               # cañas de Indias contra la torre
        kit('canna_01', u, v, e, -.02, True)
    kit('aspidistra_pot_01', -2.18, 10.92, .95, dentro=True)
    kit('aspidistra_pot_01', -3.02, 8.02, .92, dentro=True)
    kit('aspidistra_pot_01', -2.52, 7.86, .78, dentro=True)
    kit('agave_pot_01', -1.62, 7.86, .62, dentro=True)
    TEJA_, PLAST, NEG = (.30, .085, .045, .6), (.23, .055, .035, .45), (.030, .030, .032, .5)
    _macizo(B, ctx, -3.05, 10.92, .20, .40, PLAST, 'shrub_planter_08x08', .78, r, C)
    _macizo(B, ctx, -3.62, 10.78, .21, .44, PLAST, 'shrub_planter_10x10', .74, r, C)
    _macizo(B, ctx, -3.88, 10.15, .19, .36, TEJA_, 'shrub_planter_10x10', .62, r, C)
    _macizo(B, ctx, -3.72, 9.45, .17, .30, TEJA_, 'shrub_planter_08x08', .55, r, C)
    # jardinera de barro, larga, bajo la ventana, y la garrafa al lado
    x, w = P(-2.62, 11.12)
    y = sue(x, w) + .075
    fr, _ = b.marco(P(-2.10, 11.38), P(-3.10, 11.30), 0.0)
    if fr.W[0] * (P(0, 0)[0] - P(0, 1)[0]) + fr.W[2] * (P(0, 0)[1] - P(0, 1)[1]) < 0:
        fr, _ = b.marco(P(-3.10, 11.30), P(-2.10, 11.38), 0.0)
    z.caja(B, 'flat', fr, .25, .97, y, y + .26, .02, .25, (.40, .19, .115, .85), 'frlt', celda=C)
    z.caja(B, 'flat', fr, .23, .99, y + .225, y + .27, .00, .27, (.43, .21, .13, .85), 'frltb', celda=C)
    z.caja(B, 'flat', fr, .27, .95, y + .24, y + .272, .03, .24, (.05, .035, .024, .95), 't', celda=C)
    for u in (.42, .78):
        B.kitprop('shrub_pot_045', fr.p(u, y + .25, .135), r.uniform(0, 6.28), .72)
    vida.garrafa(B, fr.p(1.16, y, .14), r, C)
    # por fuera de la verja, en el bordillo
    kit('shrub_pot_045', -.66, 7.10, 1.25)
    kit('pot_basil_01', -1.05, 6.98, 1.0)
    kit('agave_pot_01', -3.02, 7.12, 1.12, giro=.7)
    kit('pot_basil_01', -4.08, 7.92, 1.20)
    _macizo(B, ctx, -4.52, 8.62, .25, .34, NEG, 'shrub_planter_10x10', .80, r, C, False)
    kit('agave_pot_01', -4.62, 9.25, .98, giro=2.4)
    _macizo(B, ctx, -4.72, 9.95, .20, .34, TEJA_, 'shrub_planter_08x08', .80, r, C, False)
    _macizo(B, ctx, -4.78, 10.62, .22, .36, PLAST, 'shrub_planter_10x10', .72, r, C, False)
    kit('pot_geraniums_01', -4.62, 11.12, 1.1)
    kit('pot_geraniums_01', -1.98, 7.92, .62, dentro=True)
    for q in ((-3.42, 6.98), (-3.55, 7.06), (-.42, 6.95), (-.90, 6.72), (-4.22, 8.34)):
        x, w = P(*q)
        _canto(B, (x, sue(x, w) + .03, w), r.uniform(.09, .14), r.uniform(.07, .10), .055, r.uniform(0, 3), (.27 * r.uniform(.8, 1.1), .245, .21, .85), C)
    _reja_con_tiestos(B, ctx, r, C)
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
        m = max(8, int(np.linalg.norm(D - A) / .50)) if n > 1 else 12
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
            z.tubo(B, 'plastic', k, rr, 4, (.016, .016, .018, .55), celda=C)
        if n > 1:                                               # bridas
            for j in range(1, m, 2):
                z.tubo(B, 'plastic', [X[j] - d * .012, X[j] + d * .012], rr * 2.6, 5, (.012, .012, .013, .5), celda=C)
        for q, s in ((A, -1), (D, 1)):                          # argolla en la fachada
            z.tubo(B, 'iron', [q, q + d * .16 * s], .012, 4, (.10, .10, .10, .6), celda=C)
