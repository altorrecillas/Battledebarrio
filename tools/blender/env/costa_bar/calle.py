"""Farolas, poste de madera, papelera, bolardo flexible y los trastos que dejó el temporal: triángulo, cubo, bici, pelota, ropa, cajas."""
import numpy as np

from costa_veh.malla import Malla, mr, mt, unit

from . import plan as A
from .formas import Col, E, F, L, azar, caja, hojas, lamina, rejilla, torno, tubo

pi = np.pi


def _K(nivel):
    return lambda d, c, q, r=.008, et='', mat='comun', sin=(): caja(d, c, q, mat=mat, r=r, nivel=nivel if r > .004 else 1, et=et, sin=sin)


def pernos(M, nivel, a, z=.02, r=.012, region='acero'):
    if nivel == 0:
        for sx in (-1, 1):
            for sy in (-1, 1):
                M.suma(tubo([(sx * a, sy * a, z), (sx * a, sy * a, z + .05)], r, 6, L(region), tapa=True, et='menudo'))
                M.suma(tubo([(sx * a, sy * a, z), (sx * a, sy * a, z + .016)], r * 1.8, 6, L(region), tapa=True, et='menudo'))


# ------------------------------------------------------------------------------------------------ farolas
INCL = 7.5                                                       # grados que se ha vencido la farola


def farola_inclinada(nivel):
    """báculo azul gris de 9 m vencido hacia −Y por el viento, con brazo bajo a 4,2 m hacia +Y y el macizo de la base levantado. Brazo alto hacia −Y."""
    M, K = Malla(), _K(nivel)
    seg = (16, 9, 5)[nivel]
    z = np.array([0, .9, .95, 2.5, 4.2, 6.0, 7.8, 8.4]) if nivel < 2 else np.array([0, .95, 4.2, 8.4])
    rr = np.interp(z, [0, .9, .95, 8.4], [.095, .092, .078, .045])
    B = Malla()
    B.suma(tubo(np.c_[0 * z, 0 * z, z + .03], rr, seg, region='azulgris', et='fuste'))
    al = [(0, 0, 8.35), (0, -.10, 8.72), (0, -.45, 9.00), (0, -1.05, 9.10), (0, -1.75, 9.12)]
    B.suma(tubo(al, [.045, .042, .038, .034, .030], (10, 6, 4)[nivel], region='azulgris', et='brazo', arriba=(1, 0, 0)))
    ba = [(0, .05, 4.10), (0, .35, 4.34), (0, .75, 4.42), (0, 1.10, 4.42)]
    B.suma(tubo(ba, .024, (8, 5, 3)[nivel], region='azulgris', et='brazo', arriba=(1, 0, 0)))
    for (y, zz), sg, k in (((-1.98, 9.10), -1, 1.0), ((1.26, 4.38), 1, .80)):                         # luminarias aplanadas
        B.suma(caja((.30 * k, .62 * k, .105 * k), (0, y, zz + .01), F('azulgris', largo=1), r=.045 * k, nivel=nivel, et='luminaria'))
        B.suma(caja((.25 * k, .46 * k, .022), (0, y + sg * .04, zz - .050 * k), L('plast_claro'), r=.008, nivel=nivel, et='cristal'))
        if nivel < 2:
            B.suma(caja((.10, .16, .05), (0, y, zz + .07 * k), L('plast_osc'), r=.012, nivel=nivel, et='luminaria'))
    if nivel < 2:                                                                                # portezuela con pegatinas arrancadas y abrazadera
        B.suma(K((.085, .012, .36), (0, -.095, .55), F('azulgris'), .005, 'puerta'))
        B.suma(torno([(.088, .28), (.088, .32)], seg, L('acero'), et='menudo')).suma(torno([(.060, 4.02), (.066, 4.04), (.066, 4.20), (.058, 4.22)], seg, L('acero'), et='menudo'))
        B.suma(rejilla(lambda u, v: np.stack([.0865 * np.sin((u - .5) * 1.5), -.0865 * np.cos((u - .5) * 1.5), 1.42 + .16 * v], 1), 5, 1, lambda u, v, P: A.uv('cartel', .01 + .98 * u, .01 + .44 * v), fuera=(0, -1, 0), et='menudo'))
    B.suma(K((.34, .34, .022), (0, 0, .012), F('galva'), .004, 'placa'))
    pernos(B, nivel, .125, .02, .012, 'oxido')
    # macizo de hormigón que ha girado con ella y asoma por detrás (+Y)
    B.suma(K((.62, .62, .55), (0, 0, -.275), F('losa', v0=.1, v1=.9), .03, 'macizo'))
    M.suma(B.mueve(mt(0, .05, .09) @ mr('x', INCL)))
    if nivel < 2:                                                                                # grieta: cuñas de acera rotas alrededor
        r = azar('farola')
        for i in range(9 if nivel == 0 else 5):
            a = 2 * pi * i / (9 if nivel == 0 else 5) + r.uniform(-.2, .2)
            w, d = r.uniform(.16, .34), r.uniform(.14, .26)
            M.suma(K((w, d, .05), (0, 0, 0), F('losa', v0=.1, v1=.9), .008, 'cascote').mueve(mt(.47 * np.cos(a), .45 * np.sin(a), .030 + .035 * max(np.sin(a), 0)) @ mr('z', np.degrees(a) + 90) @ mr('x', r.uniform(-9, 9) + (16 if np.sin(a) > .3 else 0))))
    return M


def col_farola():
    a = np.radians(INCL)
    d = np.array([0, -np.sin(a), np.cos(a)])
    o = np.array([0, .05, .09])
    C = Col().palo(o, o + d * .95, .088).palo(o + d * .95, o + d * 8.4, .062)
    return C.caja((-.30, -.24, 0), (.30, .34, .09))


def farola_cana(nivel):
    """caña de pescar: dos tramos rectos que se curvan al subir, con cuatro focos cilíndricos a distinta altura. Mira a −Y."""
    M, K = Malla(), _K(nivel)
    seg = (14, 8, 5)[nivel]
    t = np.linspace(0, 1, (18, 9, 4)[nivel])

    def pt(t):
        return np.stack([0 * t, .55 * np.sin(t * pi * .55) - 2.35 * np.clip((t - .42) / .58, 0, 1) ** 2.1 - .0, 9.2 * t - .55 * np.clip((t - .55) / .45, 0, 1) ** 2], 1) + [0, 0, .03]
    P = pt(t)
    M.suma(tubo(P, np.interp(t, [0, .12, .121, 1], [.085, .080, .066, .022]), seg, region='galva', et='fuste', arriba=(1, 0, 0)))
    M.suma(K((.36, .36, .022), (0, 0, .012), F('galva'), .004, 'placa'))
    pernos(M, nivel, .135)
    for i, (u, sx) in enumerate(((.60, 1), (.70, -1), (.80, 1), (.915, -1))):
        q = pt(np.array([u, u + .01]))
        o, d = q[0], unit(q[1] - q[0])
        c = o + np.array([sx * .21, -.05, -.02])
        M.suma(tubo([o, o + [sx * .09, -.01, .01], c + [0, 0, .09]], .014, (6, 4, 3)[nivel], L('plast_gris'), et='brazo'))
        f = torno([(.058, .10), (.072, .08), (.075, -.13), None, (.075, -.13), (.060, -.125), (.050, -.02)], (14, 8, 5)[nivel], L('plast_gris'), et='foco')
        f.suma(torno([(.060, -.115), (.001, -.118)], (12, 7, 5)[nivel], L('blanco'), et='foco', fuera=False))
        M.suma(f.mueve(mt(*c) @ mr('x', -26 - 9 * i) @ mr('y', sx * 16)))
        del d
    if nivel < 2:
        M.suma(K((.09, .012, .34), (0, -.008 - .085 + pt(np.array([.07]))[0, 1], .66), L('plast_gris'), .004, 'puerta'))
        M.suma(torno([(.081, 1.06), (.086, 1.075), (.086, 1.14), (.070, 1.155)], seg, L('acero'), et='menudo').mueve(mt(0, pt(np.array([.12]))[0, 1], 0)))
    return M


def col_cana():
    C = Col().caja((-.18, -.18, 0), (.18, .18, .03))
    t = np.linspace(0, 1, 8)
    P = np.stack([0 * t, .55 * np.sin(t * pi * .55) - 2.35 * np.clip((t - .42) / .58, 0, 1) ** 2.1, 9.2 * t - .55 * np.clip((t - .55) / .45, 0, 1) ** 2], 1)
    for i in range(7):
        C.palo(P[i], P[i + 1], .068 - .006 * i)
    return C


CABEZA = 8.35                                                     # cota (sobre el pie) del herraje de los cables


def poste(nivel):
    """poste de madera de 8,5 m: troncocónico, algo torcido, zanca de hormigón, peldaños, herrajes, aisladores y chapa de aviso. Cruceta a lo largo de X."""
    M, K = Malla(), _K(nivel)
    seg = (14, 8, 5)[nivel]
    z = np.linspace(0, 8.5, (12, 6, 2)[nivel])
    P = np.stack([.035 * np.sin(z * .55), .05 * np.sin(z * .37 + .4) - .02, z], 1)
    P[:, :2] -= P[0, :2]
    M.suma(tubo(P, np.interp(z, [0, 8.5], [.135, .085]), seg, region='madera', et='fuste', v=(.02, .98), tapa=True, arriba=(0, 1, 0)))
    top = P[-1]
    at = lambda h: np.array([np.interp(h, z, P[:, 0]), np.interp(h, z, P[:, 1]), h])                                     # noqa: E731
    for h in (.35, .95):                                                                          # zanca y zunchos
        c = at(h)
        M.suma(torno([(.140 - .006 * h, h - .022), (.140 - .006 * h, h + .022)], seg, L('oxido'), et='zuncho').mueve(mt(c[0], c[1], 0)) if nivel < 2 else Malla())
    M.suma(K((.17, .13, 1.25), (0, .185, .60), F('losa', largo=2, v0=.1, v1=.9), .015, 'zanca'))
    c = at(7.95)
    M.suma(K((1.10, .075, .075), (c[0], c[1] - .12, 7.95), F('galva', largo=0), .006, 'cruceta'))
    for x in (-.48, -.16, .16, .48):
        M.suma(torno([(.012, 0), (.012, .05), None, (.040, .05), (.045, .075), (.028, .09), (.040, .11), (.026, .135), (.001, .14)] if nivel < 2 else [(.035, .03), (.03, .14)], (12, 7, 5)[nivel], L('crema'), et='aislador').mueve(mt(c[0] + x, c[1] - .12, 7.985)))
    M.suma(tubo([at(8.35) + [0, -.10, 0], at(8.35) + [0, -.17, .01]], .016, (6, 4, 3)[nivel], L('acero'), et='herraje', arriba=(1, 0, 0), tapa=True))
    if nivel < 2:
        for i, h in enumerate(np.arange(2.9, 7.4, .42)):                                         # peldaños alternos
            p = at(h)
            sg = 1 if i % 2 else -1
            M.suma(tubo([p + [sg * .09, 0, 0], p + [sg * .25, 0, 0], p + [sg * .255, 0, .035]], .0085, 5 if nivel == 0 else 3, L('acero'), et='menudo', arriba=(0, 1, 0)))
        p = at(1.95)
        M.suma(lamina([(p[0] - .07, p[1] - .140, 1.86), (p[0] + .07, p[1] - .140, 1.86), (p[0] + .07, p[1] - .140, 2.02), (p[0] - .07, p[1] - .140, 2.02)], L('amarillo'), (0, -1, 0), et='menudo'))
        M.suma(lamina([(p[0] - .035, p[1] - .142, 1.89), (p[0] + .035, p[1] - .142, 1.89), (p[0] + .005, p[1] - .142, 1.99)], L('negro'), (0, -1, 0), et='menudo'))
        M.suma(tubo([at(h) + [.06, np.interp(h, [0, 8.5], [.125, .078]), 0] for h in (.0, 1.5, 3.2, 5.0, 6.8, 7.9)], .011, 5 if nivel == 0 else 3, L('plast_osc'), et='bajada', arriba=(1, 0, 0)))
        for h in (1.35, 1.62):                                          # papeles arrancados, con su grapa
            p = at(h)
            rr = np.interp(h, [0, 8.5], [.137, .087])
            M.suma(rejilla(lambda u, v, p=p, rr=rr, h=h: np.stack([p[0] + rr * np.sin((u - .5) * 1.3 + (h - 1.5) * 2), p[1] - rr * np.cos((u - .5) * 1.3 + (h - 1.5) * 2), h + (v - .5) * (.20 + .05 * np.sin(u * 9))], 1), 5, 1, lambda u, v, P: A.uv('cartel', .01 + .98 * u, .01 + .44 * v), fuera=(0, -1, 0), et='menudo'))
    return M


def col_poste():
    return Col().cilindro((0, 0), .138, 0, 4.2, 8, .112).cilindro((.03, .02), .112, 4.2, 8.5, 8, .088).caja((-.09, .11, 0), (.09, .255, 1.23))


# ------------------------------------------------------------------------------------------------ papelera y bolardo
def papelera(nivel):
    """cilindro de chapa perforada Ø 0,45 × 0,9 m sobre pletinas, con bolsa asomando y una cubierta abombada."""
    M, K = Malla(), _K(nivel)
    seg = (26, 14, 8)[nivel]
    M.suma(torno([(.222, .11), (.222, .80)], seg, region='perforada', vueltas=3.0, et='cuerpo'))
    M.suma(torno([(.214, .80), (.214, .12)], seg, L('negro'), et='cuerpo'))
    for z in (.10, .81):
        M.suma(torno([(.226, z - .018), (.231, z), (.226, z + .018)], seg, region='azulgris', v=(.4, .6), et='aro'))
    M.suma(torno([(.222, .10), (.001, .10)], seg, L('plast_osc'), et='cuerpo', fuera=False))
    for sg in (-1, 1):                                                                            # pletinas y tapa
        M.suma(K((.012, .05, 1.0), (sg * .236, 0, .52), F('azulgris', largo=2), .004, 'pletina'))
        M.suma(K((.10, .07, .010), (sg * .255, 0, .006), F('galva'), 0, 'pletina'))
    M.suma(torno([(.245, .995), (.245, 1.005), (.20, 1.045), (.10, 1.075), (.001, 1.083)], seg, region='azulgris', v=(.1, .9), et='tapa')).suma(torno([(.245, .995), (.001, 1.02)], seg, L('negro'), et='tapa', fuera=False))
    if nivel < 2:
        r = azar('bolsa')
        ph = r.uniform(0, 6, 3)
        M.suma(rejilla(lambda u, v: np.stack([(.205 + .030 * np.sin(v * pi * .9) + .008 * np.sin(u * 2 * pi * 9 + ph[0])) * np.cos(u * 2 * pi), (.205 + .030 * np.sin(v * pi * .9) + .008 * np.sin(u * 2 * pi * 9 + ph[0])) * np.sin(u * 2 * pi), .84 - .10 * v + .02 * np.sin(u * 2 * pi * 4 + ph[1])], 1), 40 if nivel == 0 else 18, 3, L('negro'), fuera=None, et='bolsa', doble=True))
        M.suma(rejilla(lambda u, v: np.stack([.19 * v * np.cos(u * 2 * pi), .19 * v * np.sin(u * 2 * pi), .80 + .04 * np.sin(u * 2 * pi * 2) * v + .03 * (1 - v)], 1), 12, 2, L('plast_gris'), fuera=(0, 0, 1), et='basura'))
        for i in range(4 if nivel == 0 else 2):                                                  # lo que rebosa
            M.suma(tubo([(0, 0, 0), (0, 0, .16)], .031, 9 if nivel == 0 else 6, L(('rojo', 'celeste', 'papel', 'aluminio')[i]), tapa=True, et='basura').mueve(mt(.10 * np.cos(i * 1.9), .10 * np.sin(i * 1.9), .81) @ mr('z', i * 70) @ mr('x', 62)))
    return M


def col_papelera():
    return Col().cilindro((0, 0), .24, .0, 1.08, 10)


def flexible(nivel, torcido=True):
    """baliza flexible de 0,75 m con dos bandas; la torcida se ha quedado doblada hacia −Y."""
    M = Malla()
    seg = (14, 8, 5)[nivel]
    z = np.linspace(.03, .75, (13, 7, 4)[nivel])
    k = np.clip((z - .10) / .65, 0, 1)
    an = np.cumsum(np.gradient(k)) * np.radians(38 if torcido else 2)
    ds = np.gradient(z)
    P = np.stack([0 * z, -np.cumsum(np.sin(an) * ds), .03 + np.cumsum(np.cos(an) * ds)], 1)
    M.suma(tubo(P, np.interp(z, [.03, .10, .70, .75], [.045, .040, .040, .030]), seg, F('plastico', largo=2, v0=.35, v1=.95), mat='obra', et='cuerpo', tapa=True, arriba=(1, 0, 0)))
    for a, b in ((.46, .54), (.60, .68)):
        zz = np.linspace(a, b, 3)
        M.suma(tubo(np.stack([np.interp(zz, z, P[:, i]) for i in range(3)], 1), .0415, seg, L('blanco'), et='banda', arriba=(1, 0, 0)))
    M.suma(torno([(.10, 0), (.10, .022), (.085, .030), (.045, .040)], seg, L('goma'), et='base'))
    pernos(M, nivel, .058, .024, .007)
    return M


def col_flexible():
    return Col().caja((-.045, -.06, 0), (.045, .045, .45)).caja((-.045, -.26, .40), (.045, .0, .72))


# ------------------------------------------------------------------------------------------------ lo que dejó el temporal
def triangulo(nivel):
    M = Malla()
    h, b = .41, .235
    V = np.array([(-b, .035), (b, .035), (0, .035 + h)])
    c = V.mean(0)
    for k0, k1, q, dy in ((1.0, .80, 'rojo', 0), (.79, .62, 'ambar', -.003)):
        for i in range(3):
            p, q_ = V[i], V[(i + 1) % 3]
            Q = [c + (p - c) * k0, c + (q_ - c) * k0, c + (q_ - c) * k1, c + (p - c) * k1]
            for s in (-1, 1):
                M.suma(lamina([(a[0], s * .006 + dy * (s > 0) * 0, a[1]) for a in Q], L(q), (0, s, 0), et='aspa'))
    for sg in (-1, 1):
        M.suma(caja((.018, .30, .012), (sg * .10, 0, .012), L('acero'), r=0, et='pata').mueve(mt(0, 0, 0)))
        M.suma(caja((.016, .008, .05), (sg * .10, 0, .035), L('acero'), r=0, et='pata'))
    return M


def cubo(nivel):
    """cubo de obra negro, tumbado, con el asa fuera."""
    M, seg = Malla(), (20, 10, 6)[nivel]
    M.suma(torno([(.110, 0), (.115, .012), (.148, .27), (.156, .275), (.156, .295)], seg, L('plast_osc'), et='cubo')).suma(torno([(.150, .295), (.142, .27), (.108, .014), (.001, .014)], seg, L('negro'), et='cubo', fuera=False if 0 else True))
    M.suma(torno([(.110, 0), (.001, 0)], seg, L('plast_osc'), et='cubo', fuera=False))
    if nivel < 2:
        a = np.linspace(0, pi, 9)
        M.suma(tubo(np.stack([.158 * np.cos(a), -.17 * np.sin(a), .285 + .02 * np.sin(a)], 1), .004, 5 if nivel == 0 else 3, L('acero'), et='menudo', arriba=(0, 0, 1)))
        M.suma(rejilla(lambda u, v: np.stack([.13 * v * np.cos(u * 2 * pi), .13 * v * np.sin(u * 2 * pi), .10 + .05 * np.sin(u * 2 * pi) * v], 1), 10, 1, L('masa'), fuera=(0, 0, 1), et='masa'))
    return M.mueve(mt(0, 0, .135) @ mr('x', 97) @ mt(0, 0, -.15))


def pelota(nivel):
    """pelota de playa de 23 cm con gajos."""
    M = Malla()
    nu, nv = ((18, 11), (12, 6), (8, 4))[nivel]
    R_ = .115
    for i in range(6):
        q = ('plast', 'rojo', 'plast', 'azul', 'plast', 'verde')[i]
        f = lambda u, v, i=i: np.stack([R_ * np.sin(v * pi) * np.cos((i + u) * pi / 3), R_ * np.sin(v * pi) * np.sin((i + u) * pi / 3), R_ * np.cos(v * pi) + R_], 1)           # noqa: E731
        M.suma(rejilla(f, nu // 6, nv, (lambda u, v, P: np.stack([P[:, 0] + .3, (1280 + P[:, 2] * 614) / A.TAM['obra'][1]], 1)) if q == 'plast' else L(q), mat='obra' if q == 'plast' else 'comun', fuera=None, et='pelota'))
    for t in M.tr:                                                                               # la normal, la de la esfera
        t['N'] = unit(t['P'] - [0, 0, R_])
        g = np.cross(t['P'][t['T'][:, 1]] - t['P'][t['T'][:, 0]], t['P'][t['T'][:, 2]] - t['P'][t['T'][:, 0]])
        m = (g * t['N'][t['T'][:, 0]]).sum(1) < 0
        t['T'][m] = t['T'][m][:, ::-1]
    return M


def bici(nivel):
    """bici de niño de 16 pulgadas, tumbada sobre el costado a 62 grados para apoyarla en el gavión (que queda en −Y). A lo largo de X."""
    M, n0 = Malla(), nivel == 0
    R_, xa, xb = .195, -.33, .36
    s8 = (8, 5, 3)[nivel]
    rod = (26, 12, 7)[nivel]

    def rueda(x):
        a = np.linspace(0, 2 * pi, rod, endpoint=False)
        c = lambda r: np.stack([x + r * np.cos(a), 0 * a, R_ + r * np.sin(a)], 1)                                        # noqa: E731
        M.suma(tubo(c(R_ - .022), .021, s8 - 1 if n0 else 4, L('goma'), cierra=True, arriba=(0, 1, 0), et='cubierta'))
        M.suma(tubo(c(R_ - .046), .009, 4, L('aluminio'), cierra=True, arriba=(0, 1, 0), et='llanta'))
        M.suma(tubo([(x, -.045, R_), (x, .045, R_)], .017, 7 if n0 else 4, L('aluminio'), tapa=True, et='buje'))
        for i in range((20, 8, 0)[nivel]):
            b = 2 * pi * i / (20 if n0 else 8)
            M.suma(tubo([(x + .016 * np.cos(b + .6 * (-1) ** i), .022 * (-1) ** i, R_ + .016 * np.sin(b + .6 * (-1) ** i)), (x + (R_ - .05) * np.cos(b), 0, R_ + (R_ - .05) * np.sin(b))], .0016, 3, L('acero'), et='menudo'))
    rueda(xa), rueda(xb)
    pin = lambda P, N: np.stack([P[:, 0] / 4 + .2, .22 + P[:, 2] * .1], 1)                                                # noqa: E731
    def t(p, q, r):
        M.suma(tubo([p, q], r, s8, pin, mat='chapa', et='cuadro'))
    bb, st, hd, hb = (-.02, 0, .20), (-.10, 0, .44), (.215, 0, .50), (.235, 0, .42)
    t(bb, hb, .018), t(st, hd, .015), t(bb, st, .015), t(hb, hd, .019)
    for sg in (-1, 1):
        t((bb[0], sg * .02, bb[2]), (xa, sg * .05, R_), .009), t((st[0], sg * .015, st[2]), (xa, sg * .05, R_), .008)
        M.suma(tubo([(.240, sg * .03, .41), (.27, sg * .045, .36), (xb, sg * .045, R_)], .011, s8, pin, mat='chapa', et='horquilla'))
    M.suma(tubo([st, (-.125, 0, .535)], .0125, s8, L('aluminio'), et='tija'))
    M.suma(caja((.21, .13, .055), (-.135, 0, .56), L('negro'), r=.024, nivel=nivel, et='sillin'))
    M.suma(tubo([(.212, 0, .50), (.195, 0, .60)], .012, s8, L('aluminio'), et='potencia'))
    M.suma(tubo([(.13, -.235, .66), (.165, -.16, .665), (.195, -.07, .605), (.195, .07, .605), (.165, .16, .665), (.13, .235, .66)], .0105, s8, L('aluminio'), et='manillar', arriba=(0, 0, 1)))
    for sg in (-1, 1):
        M.suma(tubo([(.145, sg * .195, .664), (.118, sg * .265, .657)], .016, 7 if n0 else 4, L('rojo'), tapa=True, et='puño'))
        M.suma(tubo([(bb[0], sg * .05, bb[2]), (bb[0] + sg * .075, sg * .06, bb[2] - .055)], .008, 5 if n0 else 3, L('acero'), et='biela'))
        M.suma(caja((.075, .055, .018), (bb[0] + sg * .078, sg * .095, bb[2] - .06), L('negro'), r=0, et='pedal'))
        for a in (0,):                                                                          # ruedines
            M.suma(tubo([(xa, sg * .05, R_), (xa - .01, sg * .135, R_ - .09)], .006, 4, L('acero'), et='ruedin'))
            M.suma(torno([(.001, -.011), (.055, -.011), None, (.055, -.011), (.058, 0), (.055, .011), None, (.055, .011), (.001, .011)] if n0 else [(.055, -.011), (.055, .011)], 14 if n0 else 7, L('goma'), et='ruedin').mueve(mt(xa - .01, sg * .15, .058) @ mr('x', 90)))
    if nivel < 2:
        a = np.linspace(0, 2 * pi, 17)
        M.suma(torno([(.001, -.003), (.058, -.003), None, (.058, -.003), (.058, .003), None, (.058, .003), (.001, .003)], 18 if n0 else 9, L('acero'), et='plato').mueve(mt(bb[0], -.045, bb[2]) @ mr('x', 90)))
        M.suma(tubo([(bb[0], -.045, bb[2] + .056), (xa, -.045, R_ + .03), (xa - .03, -.045, R_), (xa, -.045, R_ - .03), (bb[0], -.045, bb[2] - .056), (bb[0] + .05, -.045, bb[2])], .004, 4, L('plast_osc'), cierra=True, arriba=(0, 1, 0), et='cadena'))
        M.suma(caja((.14, .10, .10), (.27, 0, .585), F('rojo'), r=.02, nivel=nivel, et='cesta'))
    return M.mueve(mr('x', 19))


def ropa(nivel):
    """tres prendas empapadas, tiradas en el suelo: una toalla, una camisa y un trapo."""
    M = Malla()
    r = azar('ropa')
    for k, (x, y, g, w, l_, u0, u1) in enumerate(((0, 0, 12, .78, .48, .02, .32), (.55, .30, -40, .56, .46, .36, .65), (-.52, .36, 70, .42, .34, .69, .98))):
        ph = r.uniform(0, 6, 6)

        def f(u, v, w=w, l_=l_, ph=ph, k=k):
            a, b = (u - .5) * 2, (v - .5) * 2
            bo = .10 * np.sin(b * 3 + ph[0]) + .06 * np.sin(b * 8 + ph[1])
            X = (a + bo * np.abs(a)) * w / 2 * (1 - .18 * b * b * (k == 1))
            Y = (b + .10 * np.sin(a * 4 + ph[2]) * np.abs(b)) * l_ / 2
            arr = np.sin((a * 1.3 + b * .7) * 5 + ph[3]) * .5 + np.sin((a * .5 - b * 1.4) * 8 + ph[4]) * .35 + np.sin(a * 13 + ph[5]) * .2
            b_ = np.clip(1 - np.maximum(np.abs(a), np.abs(b)) ** 6, 0, 1)
            return np.stack([X, Y, .006 + (.030 + .030 * np.clip(arr, -.8, 1.2)) * b_ * (.55 + .45 * np.cos(a * 1.2))], 1)
        nu, nv = ((20, 13), (9, 6), (3, 2))[nivel]
        M.suma(rejilla(f, nu, nv, lambda u, v, P, u0=u0, u1=u1: A.uv('tela', u0 + (u1 - u0) * u, .04 + .92 * v), fuera=(0, 0, 1), et='ropa').mueve(mt(x, y, 0) @ mr('z', g)))
    return M


def cajas(nivel):
    """dos cajas de fruta de madera encajadas, la de arriba con una tabla rota: una sola pila de 50 × 30 × 49 cm, que se empuja y se vuelca entera."""
    M = Malla()
    K = _K(nivel)
    ta = lambda e, i: F('tablero', largo=e, v0=.02 + .25 * (i % 4), v1=.22 + .25 * (i % 4))                              # noqa: E731

    def cajon(rota=0):
        C = Malla()
        w, d, h = .50, .30, .24
        for sx in (-1, 1):
            for sy in (-1, 1):
                C.suma(K((.032, .032, h), (sx * (w / 2 - .02), sy * (d / 2 - .02), h / 2), ta(2, 2), 0))
            for i in range(3):
                if not (rota and sx > 0 and i == 1):
                    C.suma(K((.008, d, .058), (sx * (w / 2), 0, .035 + .082 * i), ta(1, 0 if i != 1 else 2), 0))
        for sy in (-1, 1):
            for i in range(3):
                if not (rota and sy < 0 and i == 2):
                    C.suma(K((w, .008, .058), (0, sy * (d / 2), .035 + .082 * i), ta(0, 2), 0))
        for i in range(4):
            C.suma(K((w, .060, .007), (0, -.112 + .075 * i, .006), ta(0, 0), 0))
        return C
    M.suma(cajon().mueve(mt(0, 0, 0))).suma(cajon(1).mueve(mt(.012, .010, .247) @ mr('z', -5)))
    if nivel < 2:                                                                          # en la de arriba quedan cuatro naranjas que nadie quiso
        for x, y, r in ((-.17, -.07, .036), (-.10, -.09, .034), (-.175, .01, .035), (.12, .08, .033)):
            M.suma(torno([(r * np.sin(a), r - r * np.cos(a)) for a in np.linspace(.05, pi - .05, 7 if nivel == 0 else 4)], 9 if nivel == 0 else 5, L('naranja'), et='naranja').mueve(mt(x, y, .262)))
    return M
