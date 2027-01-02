"""Autobús urbano inventado: 12,0 × 2,55 × 3,1 m, frente en −Y y puertas en −X. Una variante averiada (sin rueda, calzada y con la puerta abierta) y otra entera."""
import numpy as np

from costa_veh import piezas as Z
from costa_veh.malla import Malla, mr, mt

from . import plan as A
from .formas import Col, E, F, L, azar, caja, de_coches, deforma, hojas, lamina, rejilla, torno, tubo

pi = np.pi
W, YF, YB = 1.275, -6.0, 6.0
EJE_D, EJE_T, RR = -3.25, 2.75, .48
SUELO, CINT, VENT, TECHO = .36, 1.05, 2.40, 2.92
PUERTA = (-5.30, -4.10)
PUERTA2 = (-.55, .75)


def liso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def forma(P):
    x, y, z = P.T
    ancho = 1 - .062 * np.clip((z - 1.6) / 1.25, 0, 1.2) ** 2
    k, kb = liso(-5.25, -5.85, y), liso(5.5, 5.9, y)
    y2 = y + k * .24 * np.clip((z - 1.0) / 1.9, 0, 1.1) ** 1.5 - kb * .06 * np.clip((z - 1.2) / 1.7, 0, 1.1) ** 2
    return np.stack([x * ancho, y2, z], 1)


def frontal(s, r=.24, sg=-1):
    """planta del frente (sg −1) o de la trasera (+1) recorrida por su longitud, s de −S a S. Empieza y acaba en los costados."""
    c, q = W - r, pi / 2 * r
    a = np.clip(np.abs(s) - c, 0, q) / r
    x = np.sign(s) * (np.minimum(np.abs(s), c) + np.sin(a) * r)
    y = 6.0 - (1 - np.cos(a)) * r + (.055 if sg < 0 else .02) * (1 - np.clip(np.abs(s) / c, 0, 1) ** 2)
    return x, sg * (y - (.055 if sg < 0 else .02))


SF, SB = (W - .24) + pi / 2 * .24, (W - .16) + pi / 2 * .16


def uv_chapa(s, z, du=0.0):
    return np.stack([s / 4.0 + du, 1 - np.clip((z - .10) / 2.95, .004, .996)], 1)


def uv_luna(s, z, s0, z0, reg='ahumado', k=.36):
    x, y, w, h = A.GLASS[reg]
    u = ((s - s0) * k * 1024 + (abs(s0) * 377) % 150) / 1024
    v = (y + h - 3 - np.clip((z - z0) * k * 1024, 0, h - 6)) / 1024
    return np.stack([u, v], 1)


def pano(donde, s0, s1, z0, z1, ns, nz, mat='chapa', que=None, du=0., hunde=0., et='', reg='ahumado'):
    """paño curvo de la carrocería. donde: 'f' frente, 'b' trasera, 'i' costado +X, 'd' costado −X (s = y)."""
    def f(u, v):
        s, z = s0 + (s1 - s0) * u, z0 + (z1 - z0) * v
        if donde in 'fb':
            sg = -1 if donde == 'f' else 1
            x, y = frontal(s, .24 if sg < 0 else .16, sg)
            e = 1e-3
            xa, ya = frontal(s - e, .24 if sg < 0 else .16, sg)
            xb, yb = frontal(s + e, .24 if sg < 0 else .16, sg)
            t = np.stack([xb - xa, yb - ya], 1)
            t /= np.linalg.norm(t, axis=1, keepdims=True)
            n = np.stack([-t[:, 1], t[:, 0]], 1) * sg
            return np.stack([x - n[:, 0] * hunde, y - n[:, 1] * hunde, z], 1)
        sg = 1 if donde == 'i' else -1
        return np.stack([np.full(len(s), sg * (W - hunde)), s, z], 1)

    def q(u, v, P):
        s, z = s0 + (s1 - s0) * u, z0 + (z1 - z0) * v
        if que is not None:
            return que(u, v, P)
        return uv_luna(s, z, s0, z0, reg) if mat == 'glass' else uv_chapa(s, z, du)
    return rejilla(f, ns, nz, q, mat=mat, et=et, fuera={'f': (0, -1, 0), 'b': (0, 1, 0), 'i': (1, 0, 0), 'd': (-1, 0, 0)}[donde])


def marco(donde, s0, s1, z0, z1, g=.022, hunde=-.003, que=None, ns=1, nz=3):
    q = que or L('goma')
    M = Malla()
    for a, b, c, d, n, m in ((s0 - g, s1 + g, z0 - g, z0 + g * .6, ns, 1), (s0 - g, s1 + g, z1 - g * .6, z1 + g, ns, 1), (s0 - g, s0 + g * .6, z0, z1, 1, nz), (s1 - g * .6, s1 + g, z0, z1, 1, nz)):
        M.suma(pano(donde, a, b, c, d, n, m, mat='comun', que=lambda u, v, P: q(P, P), hunde=hunde, et='goma'))
    return M


def asiento(nivel, w=.44):
    c = lambda d, r, q: caja(d, (0, 0, 0), q, r=r, nivel=nivel, et='asiento')                        # noqa: E731
    M = c((w, .43, .075), .024, E('asiento', ((-.25, -.25), (.25, .25)), (0, 1)))
    M.suma(c((w, .062, .62), .022, E('asiento', ((-.25, -.34), (.25, .34)), (0, 2))).mueve(mt(0, .225, .33) @ mr('x', -11)))
    if nivel == 0:
        M.suma(c((w + .02, .016, .66), .006, L('plast_gris')).mueve(mt(0, .262, .335) @ mr('x', -11)))
        M.suma(tubo([(-w / 2 + .03, .29, .665), (w / 2 - .03, .29, .665)], .013, 6, L('amarillo'), et='asiento'))
    return M


def buje(nivel):
    """lo que queda al quitar la rueda: campana, disco roñoso y diez espárragos. Eje en X, cara hacia −X."""
    M = torno([(.22, -.16), (.225, -.02), None, (.225, -.02), (.19, 0), None, (.19, 0), (.115, .012), None, (.115, .012), (.108, .085), (.075, .105), (0.001, .107)], (24, 14, 8)[nivel], L('oxido'), et='buje')
    if nivel < 2:
        for i in range(10):
            a = i * pi / 5
            M.suma(tubo([(.152 * np.cos(a), .152 * np.sin(a), 0), (.152 * np.cos(a), .152 * np.sin(a), .055)], .0095, 6, L('acero'), tapa=True, et='menudo'))
        M.suma(torno([(.045, .1), (.045, .125), (.001, .127)], 8, L('masa'), et='menudo'))
    return M.mueve(mr('y', -90))


def rueda(nivel, R=RR, ancho=.275):
    """cara vista hacia +X."""
    from costa_veh import modelos
    return de_coches(Z.rueda(R, ancho, .292, modelos.COCHES['mp_coche_03']().llanta, nivel))


def autobus(nivel, averiado=True):
    M, n0 = Malla(), nivel == 0
    ns, nz = (10, 5, 3)[nivel], (4, 2, 1)[nivel]
    K = lambda d, c, q, r=.008, et='', mat='comun', sin=(): caja(d, c, q, mat=mat, r=r, nivel=nivel if r > .004 else 1, et=et, sin=sin)     # noqa: E731
    yf, yb = YF + .24, YB - .16
    # ------------------------------------------------ costados
    for lado in 'id':
        sg = 1 if lado == 'i' else -1
        bajo = [(yf, .30)]
        huecos = [('r', EJE_D), ('r', EJE_T)] if lado == 'i' else [('p', PUERTA), ('r', EJE_D), ('p', PUERTA2), ('r', EJE_T)]
        for t, q in huecos:
            if t == 'p':
                bajo += [(q[0], .30), (q[0], CINT), (q[1], CINT), (q[1], .30)]
            else:
                a0 = np.arcsin((RR - .30) / .60)
                an = np.linspace(pi + a0, -a0, (19, 11, 6)[nivel])
                bajo += [(q + .60 * np.cos(a), RR + .60 * np.sin(a)) for a in an]
        bajo += [(yb, .30), (yb, CINT), (yf, CINT)]
        P = np.array([(sg * W, y, z) for y, z in bajo])
        que = lambda P_, N_, sg=sg: uv_chapa(P_[:, 1], P_[:, 2], .11 if sg > 0 else .57)                 # noqa: E731
        M.suma(lamina(P, que, (sg, 0, 0), mat='chapa', et='costado'))
        for t, q in huecos:                                                                      # pasos de rueda
            if t != 'r':
                continue
            an = np.linspace(pi + .30, -.30, (16, 9, 5)[nivel])
            arco = lambda r, x: np.stack([np.full(len(an), sg * x), q + r * np.cos(an), RR + r * np.sin(an)], 1)    # noqa: E731,B023
            from costa_veh.solidos import cinta
            M.suma(cinta(arco(.60, W - .002), arco(.60, .62), L('negro'), normal=lambda p, q=q: np.array([0, q, RR]) * [0, 1, 1] - p * [0, 1, 1], mat='comun', et='paso'))
            M.suma(lamina(np.concatenate([arco(.60, .62), [[sg * .62, q, RR - .2]]]), L('negro'), (sg, 0, 0), et='paso'))
            if nivel < 2:
                M.suma(cinta(arco(.645, W + .012), arco(.592, W + .012), L('plast_osc'), normal=(sg, 0, 0), mat='comun', et='aleta'))
                M.suma(cinta(arco(.645, W + .012), arco(.645, W - .01), L('plast_osc'), normal=lambda p, q=q: p * [0, 1, 1] - np.array([0, q, RR]), mat='comun', et='aleta'))
        # talón y moldura
        tramos = [(yf, EJE_D - .64), (EJE_D + .64, EJE_T - .64), (EJE_T + .64, yb)] if lado == 'i' else [(PUERTA[1], EJE_D - .64), (EJE_D + .64, PUERTA2[0]), (PUERTA2[1], EJE_T - .64), (EJE_T + .64, yb)]
        for a, b in tramos:
            if b - a < .08:
                continue
            M.suma(K((.030, b - a, .19), (sg * (W + .004), (a + b) / 2, .385), F('azulgris', largo=1, v0=.05, v1=.95), .007, 'talon'))
            M.suma(lamina([(sg * (W + .0025), y, z) for y, z in ((a, .86), (b, .86), (b, .935), (a, .935))], L('granate'), (sg, 0, 0), et='filete'))
            if nivel < 2 and b - a > 1:
                for y in np.arange(a + 1.0, b - .3, 1.05):                                         # juntas de las tapas del costado
                    M.suma(lamina([(sg * (W + .003), y - .004, .48), (sg * (W + .003), y + .004, .48), (sg * (W + .003), y + .004, .855), (sg * (W + .003), y - .004, .855)], L('negro'), (sg, 0, 0), et='menudo'))
        # banda de ventanas
        if lado == 'i':
            cor = [yf + .42, -4.15, -2.95, -1.55, -.15, 1.25, 2.65, 4.05, 5.35]
            lunas = list(zip(cor[:-1], cor[1:]))
        else:
            lunas = [(PUERTA[1] + .12, -2.80), (-2.80, -1.70), (-1.70, PUERTA2[0] - .10), (PUERTA2[1] + .10, 1.95), (1.95, 3.15), (3.15, 4.30), (4.30, 5.35)]
        x0 = yf
        g = .045
        for a, b in lunas:
            if a - g * .5 - x0 > .004:
                M.suma(pano(lado, x0, a, CINT, VENT, 1, nz, du=.3, et='montante'))
            x0 = b
            if lado == 'i' and averiado:
                u0, u1 = (a - cor[0]) / (cor[-1] - cor[0]), (b - cor[0]) / (cor[-1] - cor[0])
                M.suma(pano(lado, a, b, CINT, VENT, 1, nz, mat='comun', que=lambda u, v, P, u0=u0, u1=u1: A.uv('vinilo', u0 + (u1 - u0) * u, v), et='vinilo'))
                if n0:
                    M.suma(pano(lado, a + .02, b - .02, CINT + .02, VENT - .02, 1, 2, mat='glass', hunde=-.004, et='luna', reg='claro'))
            else:
                M.suma(pano(lado, a, b, CINT, VENT, 1, nz, mat='glass', et='luna'))
            if nivel < 2:
                M.suma(marco(lado, a + .004, b - .004, CINT, VENT, nz=nz))
                if n0 and lado == 'd' and b - a > .9:                                              # ventanilla corredera de arriba
                    M.suma(pano(lado, a + .02, b - .02, 2.02, 2.05, 1, 1, mat='comun', que=lambda u, v, P: A.muestra('goma', len(P)), hunde=-.003))
        M.suma(pano(lado, x0, yb, CINT, VENT, 1, nz, du=.3, et='montante'))
        if lado == 'd':                                                                          # encima de las puertas y jamba
            M.tr = [t for t in M.tr if not (t['et'] == 'montante' and t['P'][:, 0].mean() < 0 and ((t['P'][:, 1].mean() > PUERTA[0]) & (t['P'][:, 1].mean() < PUERTA[1]) | (abs(t['P'][:, 1].mean() - .1) < .4)))]
            M.suma(pano(lado, yf, PUERTA[0], CINT, VENT, 1, nz, du=.3))
            M.suma(pano(lado, PUERTA[1], PUERTA[1] + .12, CINT, VENT, 1, nz, du=.3))
            M.suma(pano(lado, PUERTA2[0] - .10, PUERTA2[0], CINT, VENT, 1, nz, du=.3))
            M.suma(pano(lado, PUERTA2[1], PUERTA2[1] + .10, CINT, VENT, 1, nz, du=.3))
        # franja de arriba
        M.suma(pano(lado, yf, yb, VENT, 2.66, 1, (2, 1, 1)[nivel], du=.3, et='cornisa'))
        if nivel < 2:
            M.suma(pano(lado, yf, yb, 2.625, 2.645, 1, 1, mat='comun', que=lambda u, v, P: A.muestra('plast_osc', len(P)), hunde=-.006, et='menudo'))           # vierteaguas
    # ------------------------------------------------ frente
    s1 = SF
    M.suma(pano('f', -s1, s1, .62, CINT, ns * 2, 2 if nivel < 2 else 1, du=.2, et='frente'))
    M.suma(pano('f', -s1, s1, .30, .62, ns * 2, 1, mat='comun', que=lambda u, v, P: np.stack([u * .68, 1 - (1 - .0) * 0 - (3072 - 256 - 160 + 4 + v * 152) / 3072], 1), hunde=-.035, et='paragolpes'))
    M.suma(pano('f', -s1, s1, .62, .6201, ns * 2, 1, mat='comun', que=lambda u, v, P: A.muestra('plast_osc', len(P)), hunde=-.035))
    top = lambda u, v: None                                                                       # noqa: E731,F841
    M.suma(rejilla(lambda u, v: np.stack([*[q * (1 + k_) for q, k_ in zip(frontal(-s1 + 2 * s1 * u), (.028 * (1 - v), .006 * (1 - v)))], np.full(len(u), .62)], 1), ns * 2, 1, L('plast_osc'), fuera=(0, 0, 1), et='paragolpes'))
    M.suma(pano('f', -s1 + .10, s1 - .10, CINT, VENT - .02, ns * 2, nz + 1, mat='glass', et='parabrisas', reg='claro'))
    for sg in (-1, 1):
        M.suma(pano('f', min(sg * s1, sg * (s1 - .10)), max(sg * s1, sg * (s1 - .10)), CINT, VENT - .02, 2 if nivel < 2 else 1, nz, du=.2))
    if nivel < 2:
        M.suma(marco('f', -s1 + .10, s1 - .10, CINT, VENT - .02, .028, ns=ns * 2, nz=nz + 1))
        M.suma(pano('f', -.012, .012, CINT, VENT - .02, 1, nz + 1, mat='comun', que=lambda u, v, P: A.muestra('goma', len(P)), hunde=-.004))
    M.suma(pano('f', -s1, s1, VENT - .02, 2.66, ns * 2, 1, mat='comun', que=lambda u, v, P: A.muestra('negro', len(P)), et='frente'))
    M.suma(pano('f', -.82, .82, 2.425, 2.645, 4 if nivel < 2 else 1, 1, mat='comun', que=lambda u, v, P: A.uv('destino', u, v), hunde=-.005, et='rotulo'))
    # ------------------------------------------------ trasera
    s2 = SB
    M.suma(pano('b', -s2, s2, .62, 1.50, ns, 1, du=.4, et='trasera'))
    M.suma(pano('b', -s2, s2, .30, .62, ns, 1, mat='comun', que=lambda u, v, P: np.stack([.3 + u * .68, 1 - (3072 - 256 - 160 + 4 + v * 152) / 3072], 1), hunde=-.03, et='paragolpes'))
    M.suma(pano('b', -s2, -.98, 1.50, VENT, 2, nz, du=.4))
    M.suma(pano('b', .98, s2, 1.50, VENT, 2, nz, du=.4))
    M.suma(pano('b', -.98, .98, 1.50, VENT, 3 if n0 else 1, nz, mat='glass', et='luna'))
    M.suma(pano('b', -s2, s2, VENT, 2.66, ns, 1, du=.4))
    if nivel < 2:
        M.suma(marco('b', -.98, .98, 1.50, VENT, nz=nz))
    Kt = lambda d, c, q, r=.006, et='menudo': caja(d, c, q, r=r, nivel=nivel if r > .004 else 1, et=et)            # noqa: E731
    yt = YB + .004
    for i in range((9, 5, 0)[nivel]):                                                            # lamas del motor
        z = .78 + i * .62 / (9 if n0 else 5)
        M.suma(Kt((1.30, .030, .034), (.10, yt + .006, z), L('plast_osc'), .008).mueve(np.eye(4)))
    if nivel < 2:
        M.suma(lamina([(-.57, yt + .003, .74), (.77, yt + .003, .74), (.77, yt + .003, 1.42), (-.57, yt + .003, 1.42)], L('negro'), (0, 1, 0), et='menudo'))
    for sg in (-1, 1):
        for z, q in ((.80, 'blanco'), (.93, 'ambar'), (1.06, 'rojo'), (1.19, 'rojo_osc')) if nivel < 2 else ((1.0, 'rojo'),):
            c = torno([(.060, 0), (.060, .018), (.045, .026), (.001, .030)], (16, 8, 6)[nivel], L(q), et='luz')
            M.suma(c.mueve(mt(sg * 1.02, yt - .012, z) @ mr('x', -90)))
        M.suma(Kt((.16, .02, .05), (sg * .92, YB + .035, .46), L('rojo')))
    if nivel < 2:
        M.suma(lamina([(-.86, yt + .004, 1.20), (-.62, yt + .004, 1.20), (-.62, yt + .004, 1.36), (-.86, yt + .004, 1.36)], lambda P, N: A.uv('cartel', .67 + .32 * (1 - (P[:, 0] + .86) / .24), .51 + .47 * (P[:, 2] - 1.20) / .16), (0, 1, 0), et='menudo'))
    # ------------------------------------------------ techo: el contorno se recoge en cuatro pasos y se tapa
    nc = (8, 4, 2)[nivel]

    def anillo(d, z):
        out = []
        for (cx, cy), r, a0 in (((W - .24, YF + .24), .24, -90), ((W - .16, YB - .16), .16, 0), ((-W + .16, YB - .16), .16, 90), ((-W + .24, YF + .24), .24, 180)):
            a = np.radians(np.linspace(a0, a0 + 90, nc + 1))
            rr = max(r - d, .012)
            k = max(d - r + .012, 0)
            out += [(cx - np.sign(cx) * k + rr * np.cos(t), cy - np.sign(cy) * k + rr * np.sin(t), z) for t in a]
        return np.array(out)
    pasos = [(0, 2.66), (.012, 2.74), (.05, 2.81), (.12, 2.865), (.26, 2.90), (.50, TECHO)] if nivel < 2 else [(0, 2.66), (.08, 2.84), (.45, TECHO)]
    An = [anillo(*p) for p in pasos]
    n = len(An[0])
    PP = np.concatenate(An)
    dz = np.gradient(np.array(pasos), axis=0)
    N = []
    for A_, (dd, dh) in zip(An, dz):
        t = np.roll(A_, -1, 0) - np.roll(A_, 1, 0)
        o = np.stack([t[:, 1], -t[:, 0]], 1)
        o /= np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-9)
        q = np.hypot(dd, dh)
        N.append(np.c_[o * dh / q, np.full(n, dd / q)])
    T = []
    for i in range(len(An) - 1):
        for j in range(n):
            k = (j + 1) % n
            T += [(i * n + j, i * n + k, (i + 1) * n + k), (i * n + j, (i + 1) * n + k, (i + 1) * n + j)]
    from costa_veh.solidos import pieza
    N[-1][:] = (0, 0, 1)
    utecho = lambda P, N_: np.stack([P[:, 1] / 4 + .13, 1 - np.clip(.66 + P[:, 0] * .25, .30, .99)], 1)                 # noqa: E731
    M.suma(pieza(PP, np.concatenate(N), T, utecho, mat='chapa', et='techo'))
    M.suma(lamina(An[-1], utecho, (0, 0, 1), mat='chapa', et='techo'))
    # aparato de aire y trampillas
    hv = TECHO + .165
    M.suma(caja((1.66, 2.5, .22), (0, 1.1, TECHO + .09), F('losa', largo=1, v0=.05, v1=.95), r=.055, nivel=nivel, et='aire'))
    if nivel < 2:
        for i in range(10 if n0 else 5):
            M.suma(caja((.05, .11, .012), (.0, 0, 0), L('negro'), r=0, et='menudo').mueve(mt(-.55 + i * (.12 if n0 else .24), .30, TECHO + .2025)))
        for y in (-3.4, 3.5):
            M.suma(caja((.62, .74, .07), (0, y, TECHO + .03), L('plast_gris'), r=.02, nivel=nivel, et='aire'))
    # ------------------------------------------------ bajos y suelo de dentro
    M.suma(lamina([(-W + .02, yf, .315), (W - .02, yf, .315), (W - .02, yb, .315), (-W + .02, yb, .315)], L('negro'), (0, 0, -1), et='bajos'))
    M.suma(rejilla(lambda u, v: np.stack([(u * 2 - 1) * (W - .05), YF + .18 + v * (YB - YF - .36), np.full(len(u), SUELO)], 1), 3, 12 if nivel < 2 else 3, lambda u, v, P: A.uv('suelo', .03 + u * .94, np.abs((v * 12) % 2 - 1)) if nivel < 2 else A.muestra('plast_osc', len(P)), fuera=(0, 0, 1), et='suelo'))
    M.suma(rejilla(lambda u, v: np.stack([(u * 2 - 1) * (W - .10), YF + .30 + v * (YB - YF - .5), 2.52 - .0 * u], 1), 2, 6 if nivel < 2 else 1, lambda u, v, P: A.uv('panel', .2 + .6 * u, .5 + .4 * np.abs((v * 6) % 2 - 1)), fuera=(0, 0, -1), et='cielo'))
    for sg in (-1, 1):                                                                            # forro bajo las ventanas
        r_ = .60
        for a, b in ([(yf, EJE_D - r_), (EJE_D + r_, EJE_T - r_), (EJE_T + r_, yb)] if sg > 0 else [(PUERTA[1], EJE_D - r_), (EJE_D + r_, PUERTA2[0]), (PUERTA2[1], EJE_T - r_), (EJE_T + r_, yb)]):       # deja libres los pasos de rueda
            M.suma(lamina([(sg * (W - .045), a, SUELO), (sg * (W - .045), b, SUELO), (sg * (W - .045), b, CINT), (sg * (W - .045), a, CINT)], F('galva', largo=1) if 0 else E('panel', ((a, SUELO - .05), (b, CINT + .05)), (1, 2)), (-sg, 0, 0), et='forro'))
            M.suma(lamina([(sg * (W - .045), a, CINT), (sg * (W - .045), b, CINT), (sg * W, b, CINT), (sg * W, a, CINT)], L('plast_osc'), (0, 0, 1), et='forro'))
        if averiado and sg > 0:
            M.suma(lamina([(sg * (W - .09), yf, CINT), (sg * (W - .09), yb, CINT), (sg * (W - .17), yb, VENT + .1), (sg * (W - .17), yf, VENT + .1)], L('plast_osc'), (-sg, 0, 0), et='forro'))       # la cara de dentro del vinilo
    M.suma(K((2.36, .05, .95), (0, YB - .30, .82), L('plast_gris'), 0, 'forro'))
    # cajones de las ruedas y tarima de atrás
    if nivel < 2:
        for sg in (-1, 1):
            for y in (EJE_D, EJE_T):                                                            # sin la cara de fuera ni la de abajo: por ahí se ve la rueda
                M.suma(caja((.58, 1.30, .76), (sg * .94, y, SUELO + .38), L('plast_gris'), r=0, et='cajon', sin=('+x' if sg > 0 else '-x', '-z')))
        M.suma(K((2.40, 2.25, .30), (0, 4.62, SUELO + .15), E('suelo', ((-1.2, 3.4), (1.2, 5.9)), (0, 1)), .012, 'tarima'))
        sitios = [(x, y, .0) for y in (-2.20, -1.42, -.64, .14, .92, 1.70) for x in (.98, .52)] + [(x, y, 0) for y in (-2.20, -1.42, 1.30) for x in (-.98, -.52)] + [(x, y, .30) for y in (3.95, 4.72, 5.38) for x in (-.98, -.52, .52, .98)]
        for x, y, dz_ in sitios:
            if averiado and abs(x) < .6 and nivel == 1:
                continue
            M.suma(asiento(nivel).mueve(mt(x, y, SUELO + dz_ + .45)))
            if n0:
                M.suma(caja((.10, .30, .40), (x, y, SUELO + dz_ + .21), L('plast_osc'), r=0, et='asiento'))
        for x, y in ((.30, -2.5), (.30, -.95), (.30, .62), (.30, 2.0), (-.30, -2.5), (-.30, 1.02), (-.30, 2.0), (-.66, -.62), (-.66, .84), (-.62, -4.02), (.12, 3.6), (-.12, 3.6)):
            M.suma(tubo([(x, y, SUELO), (x, y, 2.50)], .0165, 7 if n0 else 4, L('amarillo'), et='barra', arriba=(1, 0, 0)))
        for sg in (-1, 1):
            M.suma(tubo([(sg * .30, -2.5, 2.50), (sg * .30, -2.45, 2.13), (sg * .30, 2.0, 2.13), (sg * .30, 2.05, 2.50)], .016, 7 if n0 else 4, L('amarillo'), et='barra', arriba=(1, 0, 0)))
            if n0:
                for y in np.arange(-2.2, 1.9, .62):                                                  # asideros de correa
                    M.suma(caja((.018, .004, .15), (sg * .30, y, 2.05), L('plast_osc'), r=0, et='menudo'))
                    M.suma(tubo([(sg * .30 + .0, y + .05 * np.cos(a), 1.93 + .05 * np.sin(a)) for a in np.linspace(0, 2 * pi, 7)[:-1]], .006, 4, L('plast_claro'), cierra=True, arriba=(1, 0, 0), et='menudo'))
    # ------------------------------------------------ puesto del conductor
    M.suma(K((1.95, .42, .60), (.10, YF + .42, .70), L('plast_osc'), .05, 'salpicadero'))
    if nivel < 2:
        M.suma(K((.95, .30, .16), (.60, YF + .66, 1.02), L('negro'), .05, 'salpicadero'))
        a = np.linspace(0, 2 * pi, 20 if n0 else 10, endpoint=False)
        V = tubo(np.stack([.225 * np.cos(a), .225 * np.sin(a), 0 * a], 1), .014, 6 if n0 else 4, L('negro'), cierra=True, et='volante')
        for g_ in (90, 210, 330):
            V.suma(caja((.22, .03, .012), (.11, 0, 0), L('plast_osc'), r=0, et='volante').mueve(mr('z', g_)))
        V.suma(tubo([(0, 0, -.35), (0, 0, .01)], .035, 6, L('plast_osc'), tapa=True, arriba=(1, 0, 0), et='volante'))
        M.suma(V.mueve(mt(.60, -5.13, 1.14) @ mr('x', 32)))
        q = asiento(nivel, .50).mueve(mt(.60, -4.68, SUELO + .52))
        M.suma(q).suma(K((.34, .34, .46), (.60, -4.66, SUELO + .24), L('plast_osc'), .02, 'asiento'))
    M.suma(K((1.08, .04, .92), (.69, -4.16, SUELO + .46), E('panel', ((.1, .3), (1.3, 1.4)), (0, 2)), .01, 'mampara'))
    M.suma(K((.04, .84, .78), (.15, -4.58, SUELO + .39), E('panel', ((-5.1, .3), (-4.1, 1.4)), (1, 2)), .01, 'mampara'))
    M.suma(lamina([(.16, -4.16, SUELO + .92), (1.20, -4.16, SUELO + .92), (1.14, -4.16, 2.42), (.16, -4.16, 2.42)], lambda P, N: uv_luna(P[:, 0], P[:, 2], .16, 1.28, 'claro'), (0, 1, 0), mat='glass', et='mampara'))
    # ------------------------------------------------ puertas
    def hoja(w, h):
        q = Malla()
        for d, c in (((w, .035, .09), (0, 0, .045)), ((w, .035, .07), (0, 0, h - .035)), ((.055, .035, h), (-w / 2 + .0275, 0, h / 2)), ((.055, .035, h), (w / 2 - .0275, 0, h / 2)), ((w, .035, .05), (0, 0, .55))):
            q.suma(K(d, c, L('plast_osc'), .006, 'puerta'))
        for z0, z1 in ((.09, .525), (.575, h - .07)):
            q.suma(lamina([(-w / 2 + .05, 0, z0), (w / 2 - .05, 0, z0), (w / 2 - .05, 0, z1), (-w / 2 + .05, 0, z1)], lambda P, N, z0=z0: uv_luna(P[:, 0], P[:, 2], -w / 2, z0, 'claro'), (0, -1, 0), mat='glass', et='puerta'))
        if nivel < 2:
            q.suma(tubo([(-w / 2 + .1, -.05, .75), (-w / 2 + .1, -.06, 1.25)], .013, 6 if n0 else 4, L('amarillo'), et='barra', arriba=(1, 0, 0)))
        return q
    hp = VENT - SUELO - .03
    an_ = (PUERTA[1] - PUERTA[0]) / 2 - .02
    ab = 86 if averiado else 0
    for y, s_ in ((PUERTA[0] + .02, 1), (PUERTA[1] - .02, -1)):
        # bisagra en la jamba; cerrada: la hoja va a lo largo de Y; abierta: hacia dentro (+X)
        M.suma(hoja(an_, hp).mueve(mt(-W + .05, y, SUELO + .01) @ mr('z', 90 * s_ - ab * s_) @ mt(an_ / 2, 0, 0)))
    an2 = (PUERTA2[1] - PUERTA2[0]) / 2 - .02
    for y, s_ in ((PUERTA2[0] + .02, 1), (PUERTA2[1] - .02, -1)):
        M.suma(hoja(an2, hp).mueve(mt(-W + .05, y, SUELO + .01) @ mr('z', 90 * s_ - (26 if averiado else 0) * s_) @ mt(an2 / 2, 0, 0)))
    for a, b in (PUERTA, PUERTA2):                                                               # umbral y dintel
        M.suma(K((.10, b - a, .07), (-W + .05, (a + b) / 2, SUELO - .035), F('damero', largo=1), .006, 'umbral'))
        M.suma(K((.12, b - a, .05), (-W + .10, (a + b) / 2, VENT - .0), L('plast_osc'), .006, 'umbral'))
        for y in (a, b):
            M.suma(lamina([(-W, y, .30), (-W + .09, y, .30), (-W + .15, y, VENT), (-W + .03, y, VENT)], L('plast_osc'), (0, 1 if y == a else -1, 0), et='umbral'))
    if averiado:                                                                                # el pasillo, cerrado con un tablero y cinta
        M.suma(K((1.24, .025, 1.22), (-.50, -3.99, SUELO + .62), F('tablero', largo=2), .006, 'tablero'))
        M.suma(lamina([(-.66, -4.007, 1.12), (-.24, -4.007, 1.12), (-.24, -4.007, 1.44), (-.66, -4.007, 1.44)], lambda P, N: A.uv('cartel', .01 + .60 * (P[:, 0] + .66) / .42, .505 + .49 * (P[:, 2] - 1.12) / .32), (0, -1, 0), et='cartel'))
        for z0, z1 in ((1.86, 1.95), (2.12, 2.03)):
            M.suma(rejilla(lambda u, v: np.stack([-1.13 + 1.27 * u, np.full(len(u), -4.03), z0 + (z1 - z0) * u - .05 * np.sin(u * pi) + (v - .5) * .075], 1), 6 if nivel < 2 else 2, 1, lambda u, v, P: A.uv('rojiblanco', np.abs((u * 4) % 2 - 1), v), fuera=(0, -1, 0), doble=True, et='cinta'))
    # ------------------------------------------------ luces, espejos, limpias
    for sg in (-1, 1):                                                                            # marco negro de los faros
        a_, b_ = sorted((sg * .545, sg * 1.16))
        M.suma(pano('f', a_, b_, .685, .915, 4 if n0 else 2, 1, mat='comun', que=lambda u, v, P: A.muestra('negro', len(P)), hunde=-.006, et='faro'))
    M.suma(pano('f', -.30, .30, .72, .86, 2, 1, mat='comun', que=lambda u, v, P: A.muestra('plast_osc', len(P)), hunde=-.008, et='faro'))
    for sg in (-1, 1):
        for x, r, q in ((.88, .095, 'cromo'), (.66, .080, 'cromo'), (1.05, .050, 'ambar')):
            sx = sg * x
            y = frontal(np.array([sx]))[1][0]
            M.suma(torno([(r * 1.12, -.01), (r * 1.12, .012), (r * .98, .016), None, (r * .98, .016), (r * .55, -.02), (.001, -.045)] if nivel < 2 else [(r, .01), (.001, .02)], (20, 10, 6)[nivel], L(q), et='faro').mueve(mt(sx, y - .004, .80) @ mr('z', -sg * (8 if x < 1 else 20)) @ mr('x', 90)))
            if n0 and q == 'cromo':
                M.suma(torno([(r * .98, .014), (r * .6, .022), (.001, .026)], 16, lambda P, N: uv_luna(P[:, 0], P[:, 1], -.1, -.1, 'claro'), mat='glass', et='faro').mueve(mt(sx, y - .004, .80) @ mr('z', -sg * 8) @ mr('x', 90)))
        # espejo de brazo
        M.suma(tubo([(sg * 1.18, -5.72, 2.52), (sg * 1.30, -6.02, 2.56), (sg * 1.36, -6.14, 2.44), (sg * 1.37, -6.15, 2.25)], .020, (8, 5, 3)[nivel], L('plast_osc'), et='espejo'))
        M.suma(caja((.22, .085, .40), (sg * 1.33, -6.14, 2.06), L('negro'), r=.03, nivel=nivel, et='espejo'))
        if nivel < 2:
            M.suma(lamina([(sg * 1.33 + x, -6.096, 2.06 + z) for x, z in ((-.09, -.18), (.09, -.18), (.09, .18), (-.09, .18))], L('cromo'), (0, 1, 0), et='espejo'))
            M.suma(tubo([(sg * .55 - .1, YF - .012 + .02, 1.02), (sg * .55 + .05, YF + .003, 1.12), (sg * .55 + .32, YF + .07, 1.70)], .009, 5 if n0 else 3, L('negro'), et='limpia', arriba=(0, 1, 0)))
            M.suma(tubo([(sg * .55 + .24, YF + .012, 1.22), (sg * .55 + .36, YF + .12, 2.05)], .008, 4 if n0 else 3, L('goma'), et='limpia', arriba=(0, 1, 0)))
    # ------------------------------------------------ ruedas
    nr = min(2, nivel + (0 if n0 else 1))
    falta = averiado
    for y, xc in ((EJE_D, 1.10), (EJE_T, 1.10)):
        for sg in (1, -1):
            if falta and y == EJE_D and sg < 0:
                continue
            for x, nv in ((xc, nr),) + (((xc - .32, 2),) if y == EJE_T else ()):
                q = rueda(nv).mueve(mr('x', 47 * y + 31 * sg))
                for t in q.tr:
                    t['P'][:, 2] = np.maximum(t['P'][:, 2], -RR + .006)
                if sg < 0:
                    q.mueve(mr('z', 180))
                M.suma(q.mueve(mt(sg * x, y, RR - .006)))
    M.suma(tubo([(-.95, EJE_T, RR), (.95, EJE_T, RR)], .085, 6, L('plast_osc'), et='bajos'))
    M.suma(tubo([(-.92, EJE_D, RR), (.95, EJE_D, RR)], .070, 6, L('plast_osc'), et='bajos'))
    if falta:
        M.suma(buje(nivel).mueve(mt(-.98, EJE_D, RR)))
        r = azar('calzos')
        for i in range(4):                                                                       # tacos cruzados y gato
            d = (.62, .15, .075) if i % 2 == 0 else (.15, .55, .075)
            for s_ in (-1, 1):
                o = s_ * .17
                M.suma(K(d, ((-.80, EJE_D + .28 + o, .038 + i * .0755) if i % 2 == 0 else (-.80 + o, EJE_D + .28, .038 + i * .0755)), F('tablero', largo=0 if i % 2 == 0 else 1), .006, 'calzo').mueve(mt(0, 0, 0)))
        M.suma(torno([(.075, 0), (.075, .03), None, (.055, .03), (.055, .19), None, (.030, .19), (.030, .33), (.048, .33), (.048, .36), (.001, .36)], (14, 8, 5)[nivel], L('rojo_osc'), et='gato').mueve(mt(-.86, EJE_D - .30, .0)))
        if nivel < 2:
            M.suma(tubo([(-.90, EJE_D - .30, .06), (-1.50, EJE_D - .36, .055)], .011, 6 if n0 else 4, L('acero'), tapa=True, et='gato'))
    # ------------------------------------------------ hojas pegadas y deformación
    if nivel < 2:
        def sitio(rr):
            q = rr.random()
            if q < .52:
                x, y = rr.uniform(-1.0, 1.0), rr.uniform(-5.6, 5.7)
                if abs(x) < .84 and -.2 < y < 2.4:
                    return (x * .9, y, hv + .036), (0, 0, 1)
                return (x * .72, y, TECHO + .001), (0, 0, 1)
            if q < .66:
                s = rr.uniform(-1.1, 1.1)
                x, y = frontal(np.array([s]))
                return (x[0], y[0] - .004, rr.uniform(1.08, 1.5) if rr.random() < .6 else rr.uniform(1.3, 2.3)), (s * .15, -1, .05)
            sg = -1 if rr.random() < .55 else 1
            y = rr.uniform(-5.6, 5.6)
            while (PUERTA[0] - .1 < y < PUERTA[1] + .1 or PUERTA2[0] - .1 < y < PUERTA2[1] + .1) and sg < 0 or min(abs(y - EJE_D), abs(y - EJE_T)) < .72:
                y = rr.uniform(-5.6, 5.6)
            return (sg * (W + .004), y, CINT + .03 if rr.random() < .35 else rr.uniform(.5, 2.3)), (sg, 0, 0)
        M.suma(hojas(150 if n0 else 45, sitio, 'bus'))
    deforma(M, forma)
    return M


def col(averiado=True):
    C = Col()
    a = .96
    C.caja((-W, PUERTA[1] if averiado else YF + .1, .30), (W, YB, 1.05))                            # cuerpo hasta la cintura
    C.caja((-W * .99, PUERTA[1] if averiado else YF + .1, 1.05), (W * .99, YB - .02, 2.0))
    C.caja((-W * a, PUERTA[1] if averiado else YF + .2, 2.0), (W * a, YB - .06, 2.90))
    if averiado:                                                                                # delante: conductor, frente y hueco de la puerta
        C.caja((.13, PUERTA[0] - .1, .30), (W, PUERTA[1], 2.0))
        C.caja((.13, PUERTA[0] - .1, 2.0), (W * a, PUERTA[1], 2.90))
        C.caja((-W, PUERTA[0], .30), (.13, PUERTA[1], SUELO))
        C.caja((-W * a, PUERTA[0], VENT), (.13, PUERTA[1], 2.90))
        pl = [(-W, PUERTA[0]), (-W, YF + .24), (-W + .24, YF), (W - .24, YF), (W, YF + .24), (W, PUERTA[0])]
        C.prisma(pl, .30, 1.3)
        C.prisma([(x * .985, max(y, YF + .07)) for x, y in pl], 1.3, 2.1)
        C.prisma([(x * .96, max(y, YF + .20)) for x, y in pl], 2.1, 2.85)
    C.caja((-.83, -.15, 2.88), (.83, 2.35, TECHO + .20))
    for y in (EJE_D, EJE_T):                                                                     # ruedas
        for sg in (-1, 1):
            if averiado and y == EJE_D and sg < 0:
                C.caja((-1.12, y - .05, 0), (-.5, y + .56, .31))
                continue
            x = sorted((sg * 1.24, sg * (.96 if y == EJE_D else .62)))
            C.caja((x[0], y - .42, 0), (x[1], y + .42, .32))
    return C


def rueda_suelta(nivel):
    """la rueda que le falta al autobús, tumbada en el suelo con la cara vista hacia arriba."""
    M = rueda(nivel).mueve(mt(0, 0, .1375) @ mr('y', -90))
    if nivel == 0:
        M.suma(hojas(5, lambda r: ((r.uniform(-.3, .3), r.uniform(-.3, .3), .268), (0, 0, 1)), 'rueda'))
    return M


def col_rueda():
    return Col().cilindro((0, 0), .47, 0, .275, 12)
