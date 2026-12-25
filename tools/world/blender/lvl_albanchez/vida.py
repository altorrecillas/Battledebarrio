"""Lo que la gente deja en la puerta de casa: macetas pintadas en paredes y escalones, geranios, buganvillas, sillas de enea, escobas,
cubos, garrafas, bombonas, leña y felpudos.

Se reparte por casas (casas_plan.py) y no al azar por el mapa: más en las calles de vecinos, casi nada en las de paso. Todo se apoya en el
suelo terminado o en el paño, no pisa huecos, contadores ni cables, y deja 1,7 m libres hasta la pared de enfrente.
Lo llama juego.py después de aparcar los coches y antes de buscar salidas y coberturas; suelto: `--only terreno,casas,vida`.
"""
import math

import numpy as np

from . import base as b
from . import casas_piezas as z
from . import plaza_piezas as pp

RESERVA = set()
ZONAS_SUELO = []

PASO = 1.72                                                      # metros que quedan siempre libres delante de lo que se pone
# cuánta vida hay en cada calle (1 = calle de vecinos)
CALLE = dict(garcia=1, parba=1, virgen=1, san_fernando=1, san_gil=1, san_juan=1, centro=1, sin_salida=1, naranjo=1, juan_franco=.9, molina=.9, era=.8, andalucia=.8,
             puerta_vera=.7, real=.7, cuesta=.65, norte=.6, piedra=.6, rambla=.4, central=.4, plaza=.25, huerta=.1)

# pintura de las macetas (reflectancia lineal) y la franja que a veces llevan
ANIL, CELESTE, CAL, ALMAGRA, OCRE, VERDE = (.022, .075, .27), (.14, .33, .50), (.72, .71, .66), (.27, .045, .022), (.52, .30, .055), (.025, .12, .05)
PINTURAS = [(ANIL, CAL), (ANIL, None), (CELESTE, CAL), (CAL, ANIL), (CAL, ALMAGRA), (CAL, None), (ALMAGRA, CAL), (OCRE, None), (VERDE, CAL), (VERDE, None)]
PLANTAS = {'pot_geraniums_01': (.152, .24), 'pot_basil_01': (.132, .20), 'pot_gitanilla_01': (.142, .22), 'aspidistra_pot_01': (.19, .30), 'agave_pot_01': (.20, .34), 'palm_pot_01': (.22, .40)}     # radio del borde y alto del tiesto
CENTRO = {'pot_geraniums_01': (.0324, .0089), 'pot_basil_01': (.0292, -.0057), 'pot_gitanilla_01': (0, 0)}       # el eje del tiesto no está en el origen de la pieza
SURTIDO = ['pot_geraniums_01', 'pot_basil_01', 'pot_basil_01', 'aspidistra_pot_01', 'aspidistra_pot_01', 'agave_pot_01']      # lo que hay a la puerta de una casa: el geranio, uno de cada seis
MADERA_LENA = ((.31, .205, .125), (.39, .27, .165), (.23, .16, .105), (.27, .215, .165))


def c4(c, k=1.0):
    return (min(1.0, c[0] * k), min(1.0, c[1] * k), min(1.0, c[2] * k), 1.0)


# ------------------------------------------------------------------------------------------------ piezas
def planta(B, pid, p, yaw, k, celda, pintura=None, alto=False):
    """Planta del kit con el eje de su tiesto en p, y la capa de pintura si la lleva."""
    c, s, (x, zz), k = math.cos(yaw), math.sin(yaw), CENTRO.get(pid, (0, 0)), round(k, 3)
    B.kitprop(pid, (p[0] - (x * c + zz * s) * k, p[1], p[2] - (-x * s + zz * c) * k), yaw, k)
    if pintura and pid in CENTRO:                                  # los tiestos grandes van siempre en barro
        tiesto_pintado(B, p, pid, k, pintura, celda, alto)


def tiesto_pintado(B, p, pid, k, pintura, celda, alto=False):
    """Capa de pintura de un tiesto del kit: cuerpo y borde, medio centímetro por fuera del barro."""
    (r, h), (col, franja) = PLANTAS[pid], pintura
    r, h = r * k, h * k
    cu, bo = c4(col), c4(franja or col)
    pp.torno(B, 'paint', p, [(r * .69, .001), (r * .95, h * .85)], 12, cu, celda)               # con menos caras asoma el barro
    pp.torno(B, 'paint', p, [(r + .008, h * .835), (r + .008, h * 1.005), (r * .92, h * 1.01)][:2 if alto else 3], 12, bo, celda)         # colgado por encima de los ojos no se le ve la boca


def aro_pared(B, fr, u, v, w, r, celda):
    """Aro de hierro con su brazo, para colgar un tiesto; (u, v, w): centro del aro."""
    a = np.linspace(0, 2 * math.pi, 11)
    e = lambda t, q, y: fr.p(u + q * math.cos(t), v + y, w + q * math.sin(t))  # noqa: E731
    U, W = np.array(fr.U), np.array(fr.W)
    P, H = [], []
    for t0, t1 in zip(a, a[1:]):
        n = U * math.cos((t0 + t1) / 2) + W * math.sin((t0 + t1) / 2)
        P.append([e(t0, r, -.009), e(t1, r, -.009), e(t1, r, .009), e(t0, r, .009)])
        H.append(n)
    z.quads(B, 'iron', P, None, H, z.NEGRO, 'vc', celda=celda)
    z.caja(B, 'iron', fr, u - .012, u + .012, v - .008, v + .008, 0, w - r + .004, z.NEGRO, 'lrb', celda=celda)
    z.caja(B, 'iron', fr, u - .012, u + .012, v - .10, v + .03, 0, .006, z.NEGRO, 'f', celda=celda)


def cubo(B, p, r, color, celda, yaw=0.0, agua=False):
    k = r.uniform(.92, 1.06)
    pp.torno(B, 'plastic', p, [(.098 * k, 0), (.128 * k, .235 * k), (.140 * k, .237 * k), (.140 * k, .252 * k), (.126 * k, .250 * k), (.103 * k, .07 * k), (.001, .07 * k)], 10, color, celda)
    if agua:
        pp.torno(B, 'plastic', (p[0], p[1] + .16 * k, p[2]), [(.115 * k, 0), (.001, .001)], 9, (.10, .11, .11, 1), celda)
    c, s = math.cos(yaw), math.sin(yaw)                            # asa caída hacia un lado
    L = []
    for i in range(7):
        t = math.pi * i / 6
        x, y = math.cos(t) * .137 * k, math.sin(t) * .15 * k
        L.append((p[0] + x * c + y * .93 * s, p[1] + .238 * k + y * .22, p[2] - x * s + y * .93 * c))
    z.tubo(B, 'iron', L, .0032, 3, (.45, .45, .44, 1), celda=celda)


def garrafa(B, p, r, celda, k=1.0):
    """Garrafa de agua de ocho litros, de las que se ponen en la esquina para que no orinen los perros."""
    agua = r.choice([(.36, .43, .45), (.40, .46, .46), (.33, .40, .43)])
    lleno = r.uniform(.55, .95)
    y = .235 * lleno * k
    f = lambda q: [(a * k, h * k) for a, h in q]  # noqa: E731
    pp.torno(B, 'plastic', p, f([(.077, 0), (.082, .10), (.078, .108), (.082, .116), (.082, .235 * lleno)]), 8, c4(agua), celda)
    pp.torno(B, 'plastic', p, [(.082 * k, y), (.082 * k, .235 * k), (.052 * k, .285 * k), (.022 * k, .306 * k)], 8, (.62, .66, .67, 1), celda)
    pp.torno(B, 'plastic', p, f([(.026, .306), (.026, .332), (.001, .333)]), 6, r.choice([(.02, .10, .42, 1), (.60, .60, .58, 1), (.03, .28, .12, 1)]), celda)


def escoba(B, fr, u, y, r, celda, palma=False):
    """Escoba de pie contra la pared, con el palo apoyado."""
    lado = r.choice((-1, 1)) * r.uniform(.05, .16)
    pie, alto = .20, r.uniform(1.16, 1.28)
    w1 = .035
    q = lambda t: (u + lado * t, y + .13 + (alto - .13) * t, pie + (w1 - pie) * t)  # noqa: E731
    pal = r.choice([(.50, .36, .20), (.50, .36, .20), (.05, .16, .42), (.45, .04, .03), (.60, .60, .57)])
    z.tubo(B, 'plastic', [fr.p(*q(0)), fr.p(*q(1))], .0115, 5, c4(pal), celda=celda)
    U, W = np.array(fr.U), np.array(fr.W)
    if palma:                                                      # de palma: abanico atado
        c = (.42, .31, .14)
        for (a0, h0), (a1, h1), k in (((.145, 0), (.10, .20), 1.0), ((.10, .20), (.022, .36), .8)):
            for s in (1, -1):
                z.quads(B, 'plastic', [[fr.p(u - a0, y + h0, pie + s * .035), fr.p(u + a0, y + h0, pie + s * .035), fr.p(u + a1 + lado * .15, y + h1, pie - .02 + s * .02), fr.p(u - a1 + lado * .15, y + h1, pie - .02 + s * .02)]],
                        None, W * s, c4(c, k), 'vc', celda=celda)
                z.quads(B, 'plastic', [[fr.p(u + s * a0, y + h0, pie + .035), fr.p(u + s * a0, y + h0, pie - .035), fr.p(u + s * a1 + lado * .15, y + h1, pie - .04), fr.p(u + s * a1 + lado * .15, y + h1, pie)]],
                        None, U * s, c4(c, .8 * k), 'vc', celda=celda)
        z.caja(B, 'plastic', fr, u - .06, u + .06, y + .215, y + .235, pie - .055, pie + .032, (.40, .05, .03, 1), 'frlt', celda=celda)
        return
    c = r.choice([(.55, .40, .04), (.04, .22, .38), (.42, .05, .05), (.05, .25, .10)])
    z.caja(B, 'plastic', fr, u - .135, u + .135, y + .085, y + .125, pie - .028, pie + .028, c4(c, .8), 'frltb', celda=celda)
    for s in (1, -1):                                              # cerdas, abiertas hacia abajo
        z.quads(B, 'plastic', [[fr.p(u - .155, y, pie + s * .045), fr.p(u + .155, y, pie + s * .045), fr.p(u + .130, y + .088, pie + s * .024), fr.p(u - .130, y + .088, pie + s * .024)]], None, W * s, c4(c, 1.15), 'vc', celda=celda)
        z.quads(B, 'plastic', [[fr.p(u + s * .155, y, pie + .045), fr.p(u + s * .155, y, pie - .045), fr.p(u + s * .130, y + .088, pie - .024), fr.p(u + s * .130, y + .088, pie + .024)]], None, U * s, c4(c, .95), 'vc', celda=celda)


def fregona(B, fr, u, y, r, celda):
    """Cubo con su escurridor y la fregona dentro, el palo contra la pared."""
    w, col = .20, r.choice([(.40, .04, .04, 1), (.03, .12, .38, 1), (.05, .26, .22, 1), (.55, .55, .52, 1)])
    p = fr.p(u, y, w)
    cubo(B, p, r, col, celda, math.atan2(fr.W[0], fr.W[2]))
    pp.torno(B, 'plastic', (p[0], p[1] + .20, p[2]), [(.03, 0), (.085, .06), (.10, .062)], 9, c4(col, .75), celda)
    a, c = fr.p(u, y + .17, w), fr.p(u + r.choice((-1, 1)) * .14, y + 1.27, .03)
    z.tubo(B, 'plastic', [a, c], .011, 5, r.choice([(.55, .55, .53, 1), (.05, .16, .42, 1), (.45, .33, .19, 1)]), celda=celda)
    pp.torno(B, 'plastic', a, [(.050, .02), (.062, .06), (.034, .115), (.013, .16)], 7, (.52, .50, .45, 1), celda)


def lena(B, fr, u0, u1, y, r, celda, alto=.75, fondo=.40):
    """Leña de almendro y olivo apilada contra la pared: rollizos y rajas a testa, con el hueco negro detrás. y: cota, o función de u."""
    en = y if callable(y) else (lambda u: y)
    U, V, W = np.array(fr.U), np.array((0, 1.0, 0)), np.array(fr.W)
    P, Tp, H, M, C, E, Te, F = [], [], [], [], [], [], [], []
    puestos = []                                                   # (u, v, radio): cada uno descansa en los de abajo
    ancho = u1 - u0
    for _ in range(420):
        q = .034 + .062 * r.random() ** 1.6                        # muchos delgados y pocos gordos
        mejor = None
        for _ in range(16):
            u = r.uniform(q, ancho - q)
            v = q * .92
            for a, h, k in puestos:                                # cota a la que toca el que tenga debajo
                d = abs(a - u)
                if d < k + q:
                    v = max(v, h + math.sqrt((k + q) ** 2 - d * d) * .97)
            borde = min(u, ancho - u)
            if v + q > alto * min(1.0, .45 + borde / .32):         # la pila se cierra en las puntas
                continue
            if mejor is None or v < mejor[1]:
                mejor = (u, v)
        if mejor:
            puestos.append((*mejor, q))
    for cu, cv, q in puestos:
        g, w1, n = r.uniform(0, 6.28), fondo + r.uniform(-.055, .055), 8 if q > .055 else 6
        base = en(u0 + cu) + cv
        raja = q > .06 and r.random() < .45                        # la gorda, rajada por la mitad con el hacha
        e = []
        for i in range(n):
            t = g + 2 * math.pi * i / n
            k = q * r.uniform(.90, 1.05)
            if raja and math.cos(t - g) > .35:
                k = q * .35 / math.cos(t - g) * r.uniform(.95, 1.05)
            e.append((cu + k * math.cos(t), cv + k * math.sin(t)))
        cor = c4(r.choice([(.62, .50, .41), (.74, .62, .52), (.50, .42, .36), (.60, .55, .50)]), r.uniform(.85, 1.15))
        punta = cu < .16 or cu > ancho - .16 or cv + q > alto - .13
        hondo = w1 - .02 if punta else .10
        su = r.uniform(0, 3)
        y_ = lambda b: en(u0 + cu) + b  # noqa: E731
        for i in range(n):
            (a0, b0), (a1, b1) = e[i], e[(i + 1) % n]
            if (b0 + b1) / 2 < cv - (.75 if punta else -.1) * q:                       # por debajo no se ve
                continue
            P.append([fr.p(u0 + a0, y_(b0), w1), fr.p(u0 + a1, y_(b1), w1), fr.p(u0 + a1, y_(b1), w1 - hondo), fr.p(u0 + a0, y_(b0), w1 - hondo)])
            L = 2 * math.pi * q / n
            Tp.append([(su, i * L), (su, (i + 1) * L), (su + hondo, (i + 1) * L), (su + hondo, i * L)])
            N0, N1 = U * (a0 - cu) + V * (b0 - cv), U * (a1 - cu) + V * (b1 - cv)
            N0, N1 = N0 / np.linalg.norm(N0), N1 / np.linalg.norm(N1)
            H.append(N0 + N1)
            M.append([N0, N1, N1, N0])
            C.append(cor)
        gris = r.uniform(.1, .7)
        tono = r.choice(MADERA_LENA)
        tono = tuple(min(1.0, (x * (1 - gris) + .27 * gris) * r.uniform(2.2, 2.7)) for x in tono) + (1.0,)      # la que lleva tiempo al sol se pone gris
        tu, tv = r.uniform(0, 4), r.uniform(0, 4)
        for k0, k1, dw, c0 in ((1.0, .84, 0.0, c4(cor, .72)), (.84, .50, .001, tono), (.50, 0.0, .002, c4(tono, .82))) if q > .072 else ((1.0, .82, 0.0, c4(cor, .72)), (.82, 0.0, .001, tono)):      # testa: cerco de corteza, albura y corazón más oscuro
            f0, f1 = ([(cu + (a - cu) * k, cv + (c - cv) * k) for a, c in e] for k in (k0, k1))
            for i in range(0, n, 1 if k1 else 2):
                j, m = (i + 1) % n, (i + 2) % n
                Q = [f0[i], f0[j], f1[j], f1[i]] if k1 else [f0[i], f0[j], f0[m] if m != i else f0[j], (cu, cv)]
                E.append([fr.p(u0 + a, y_(c), w1 + dw) for a, c in Q])
                Te.append([(tu + (a - cu) * .7, tv + (c - cv) * .7) for a, c in Q])
                F.append(c0)
    z.quads(B, 'alb_madera', P, Tp, H, np.array(C), 'vc', np.array(M), celda)
    z.quads(B, 'alb_madera', E, Te, W, np.array(F), 'vc', celda=celda)
    m = min(en(u0), en(u1))
    z.quads(B, 'flat', [[fr.p(u0 + .10, en(u0) - .05, fondo - .12), fr.p(u1 - .10, en(u1) - .05, fondo - .12), fr.p(u1 - .24, en(u1) + alto - .12, fondo - .12), fr.p(u0 + .24, en(u0) + alto - .12, fondo - .12)]], None, W, (.012, .010, .008, .95), 'vc', celda=celda)
    for u, s in ((u0 + .10, 1), (u1 - .10, -1)):                   # los costados: entre rollizo y rollizo se veía la cal de detrás
        a, c = (fr.p(u, en(u) - .05, w) for w in ((.01, fondo - .12) if s > 0 else (fondo - .12, .01)))
        e, f = (fr.p(u + s * .14, en(u) + alto - .12, w) for w in ((fondo - .12, .01) if s > 0 else (.01, fondo - .12)))
        z.quads(B, 'flat', [[a, c, e, f]], None, -s * U, (.014, .012, .010, .95), 'vc', celda=celda)
    B.collider_obox(fr.p((u0 + u1) / 2, m - .05, fondo / 2), (u1 - u0, alto + max(en(u0), en(u1)) - m + .05, fondo), math.atan2(fr.W[0], fr.W[2]), 'wood')


# bultos que hacen de cobertura en las calles estrechas (los reparte juego.py): medidas (hacia la calle, alto, a lo largo de la pared)
BULTOS = dict(cajas=(.36, 1.09, 1.06), lena=(.46, .92, 1.55), maceton=(.64, 1.25, .64), bidones=(.60, .88, 1.24))


def bulto(B, ctx, tipo, x, zz, pared, y, r):
    """Pone uno de los BULTOS con su centro en (x, zz). pared: dirección (en planta) hacia el muro; y: cota del suelo (x, z)."""
    px, pz = pared
    f, alto, largo = BULTOS[tipo]
    celda = b.geo.cell_of(x, zz)
    yaw = math.atan2(-px, -pz)                                     # el frente mira a la calle
    en = lambda a, w: (x - pz * a + px * w, zz + px * a + pz * w)  # noqa: E731
    if tipo == 'cajas':                                            # cajas de fruta vacías, en dos pilas y descolocadas
        for i, (a, n) in enumerate(((-.27, 4), (.27, r.choice((3, 4))))):
            g0 = min(y(*en(a + k, w)) for k in (-.22, .22) for w in (-.13, .13))
            for k in range(n):
                q = en(a + r.uniform(-.03, .03), r.uniform(-.03, .03))
                ctx.prop('crate_fruit_02', *q, yaw + r.uniform(-.13, .13) + math.pi * r.randrange(2), y=round(g0 + .268 * k, 3))
    elif tipo == 'lena':
        A, C = en(largo / 2, f / 2), en(-largo / 2, f / 2)
        fr, W = b.marco((*A,), (*C,), 0.0)
        if fr.W[0] * px + fr.W[2] * pz > 0:
            fr, W = b.marco((*C,), (*A,), 0.0)
        lena(B, fr, 0.0, W, lambda u: y(*fr.p(u, 0, .2)[::2]), r, celda, alto, f - .04)
    elif tipo == 'maceton':                                        # tinaja o macetón de barro con un boj redondo
        g0 = min(y(x + a, zz + c) for a, c in ((-.2, 0), (.2, 0), (0, -.2), (0, .2)))
        col, bor = r.choice([((.36, .14, .065), None), ((.40, .17, .085), None), (CAL, ANIL), ((.33, .12, .055), CAL)])
        pp.torno(B, 'paint', (x, g0, zz), [(.19, .0), (.255, .20), (.285, .42)], 14, c4(col), celda)
        pp.torno(B, 'paint', (x, g0, zz), [(.285, .42), (.315, .425), (.318, .49), (.285, .50), (.275, .44), (.001, .44)], 14, c4(bor or col, 1.06), celda)
        pp.torno(B, 'flat', (x, g0, zz), [(.278, .455), (.001, .47)], 10, (.055, .038, .026, .97), celda)
        B.kitprop('shrub_planter_08x08', (x, g0 + .45, zz), r.uniform(0, 6.28), round(r.uniform(.72, .8), 3))
        B.collider_obox((x, g0, zz), (.52, 1.1, .52), yaw, 'brick')
    elif tipo == 'bidones':
        for a in (-.31, .31):
            q = en(a, r.uniform(-.02, .02))
            ctx.prop('barrel_oil_01', *q, r.uniform(0, 6.28), y=round(min(y(q[0] + k, q[1] + w) for k in (-.2, .2) for w in (-.2, .2)), 3))


def felpudo(B, fr, u, y, r, celda, w0=.06):
    a, f = r.uniform(.28, .34), r.uniform(.34, .40)
    c = r.choice([(.12, .075, .04), (.16, .11, .06), (.05, .05, .05), (.10, .035, .03)])
    z.caja(B, 'flat', fr, u - a, u + a, y - .01, y + .014, w0, w0 + f, (*c, .97), 'frlt', celda=celda)
    z.caja(B, 'flat', fr, u - a + .035, u + a - .035, y + .008, y + .0165, w0 + .035, w0 + f - .035, (*[v * 1.5 for v in c], .97), 't', celda=celda)


# ------------------------------------------------------------------------------------------------ dónde cabe
class Pared:
    """Una fachada con lo que ya tiene puesto."""

    def __init__(s, S, casa, f, puertas):
        a = f.arista
        s.S, s.casa, s.f, s.puertas = S, casa, f, puertas
        s.fr, s.W = b.marco(a.a, a.b, 0.0)
        s.n, s.yaw = a.normal, math.atan2(a.normal[0], a.normal[1])
        s.calle = a.calle
        m = s.fr.p(s.W / 2, 0, 0)
        s.celda = b.geo.cell_of(m[0], m[2])
        zo = f.zocalo
        s.w0 = (zo[5] if zo and len(zo) > 5 else .02 if zo else 0.0) + .012
        s.suelo, s.muro = [], []
        for h in f.huecos:
            d, bajo = h.d, h.v0 - f.suelo_en(h.uc) < .8
            if bajo:
                s.suelo.append((h.u0 - .10, h.u1 + .10))
            m, ab, ar = .13, .15, .15
            if h.tipo == 'balcon':
                m, ab = .48, .35
                if d.get('losa'):
                    s.muro.append((d['losa']['u'][0] - .1, d['losa']['u'][1] + .1, h.v0 - .35, h.v0 + 1.1))
            if d.get('contraventanas'):
                m = .75
            if d.get('tejadillo'):
                m, ar = .4, .8
            s.muro.append((h.u0 - m, h.u1 + m, h.v0 - ab, h.v1 + ar))
        for e in f.extras:
            t, u, v, d = e.tipo, e.u, e.v, e.d
            if t in ('cables', 'cables_altos'):
                vs = [v, d.get('ini', v), d.get('fin', v)]
                s.muro.append((-1, s.W + 1, min(vs) - .22, max(vs) + .16))
            elif t == 'bajante':
                s.suelo.append((u - .1, u + .1))
                s.muro.append((u - .1, u + .1, -99, 99))
            elif t == 'toldo':
                w = float(d.get('ancho') or 1.6) / 2
                s.muro.append((u - w - .1, u + w + .1, v - .95, v + .1))
            elif t == 'dintel_madera':
                continue
            else:
                w, h = dict(farol=(.25, .5), contador=(.26, .36), caja=(.4, .45), agua=(.22, .25), buzon=(.24, .28), portal=(.13, .15), placa=(.36, .26), aire=(.55, .75),
                            antena=(.5, .6), maceta=(.3, .5), gargola=(.12, .12)).get(t, (.3, .3))
                if d.get('ancho') and t == 'caja':
                    w, h = float(d['ancho']) / 2 + .08, float(d.get('alto') or .5) / 2 + .08
                s.muro.append((u - w, u + w, v - h, v + h))

    def xz(s, u, w):
        p = s.fr.p(u, 0, w)
        return p[0], p[2]

    def cabe_muro(s, u0, u1, v0, v1):
        if u0 < .12 or u1 > s.W - .12 or v1 > min(s.f.tope_en(u0), s.f.tope_en(u1)) - .35:
            return False
        return all(u1 < q[0] or u0 > q[1] or v1 < q[2] or v0 > q[3] for q in s.muro)

    def cabe_suelo(s, u0, u1, fondo, desnivel=.05, paso=PASO, margen=.02):
        """Cota de apoyo si hay sitio para algo de u0 a u1 y `fondo` de vuelo; None si estorba."""
        S = s.S
        if u0 < .05 or u1 > s.W - .05 or any(u1 > q[0] and u0 < q[1] for q in s.suelo):
            return None
        fondo += s.w0
        n, m = max(2, int((u1 - u0) / .18) + 1), max(2, int(fondo / .16) + 1)
        H = []
        for u in np.linspace(u0, u1, n):
            for w in np.linspace(min(.10, fondo), fondo, m):
                x, zz = s.xz(u, w)
                if not S.pisable(x, zz) or S.holgura(x, zz, None, .3) < min(.06, w - margen):
                    return None
                H.append(S.y(x, zz))
        if max(H) - min(H) > desnivel + .22 * (u1 - u0):
            return None
        for p in s.puertas:                                        # ni delante de la puerta de la casa de la esquina
            for u in (u0, u1):
                x, zz = s.xz(u, fondo / 2)
                if math.dist((x, zz), (p['x'], p['z'])) < p['ancho'] / 2 + .10 and abs((x - p['x']) * p['normal'][0] + (zz - p['z']) * p['normal'][1]) < 1.0:
                    return None
        for u in np.linspace(u0 - .35, u1 + .35, max(4, int((u1 - u0) / .3) + 3)):
            x, zz = s.xz(u, fondo + .06)
            if S.libre(x, zz, *s.n, 3.0, (.25, 1.7)) < paso:
                return None
        return min(H), max(H)

    def ocupa(s, u0, u1, fondo, y, alto):
        s.suelo.append((u0 - .02, u1 + .02))
        if alto > .25:                                             # estorba al buscar sitio para lo siguiente, enfrente o al lado
            (x0, z0), (x1, z1) = s.xz((u0 + u1) / 2, 0), s.xz((u0 + u1) / 2, fondo + s.w0)
            s.S.caja((x0 + x1) / 2, (z0 + z1) / 2, u1 - u0, fondo + s.w0, 0.0, y - .1, y + max(alto, .5), normal=s.n)


class Vida:
    def __init__(s, B, ctx, S):
        from . import casas
        s.B, s.ctx, s.S = B, ctx, S
        s.puertas = casas.puertas(ctx)
        s.paredes = []
        for c in casas.casas_del_pueblo(ctx).values():
            for f in c.fachadas:
                if f.detalle == 2 and f.arista.tipo == 'calle' and f.W > .7:
                    s.paredes.append(Pared(S, c, f, s.puertas))
        s.n = {}
        s.puestos, s._losas, s.sitios = [], None, []

    def cuenta(s, k, P=None, u=0.0):
        s.n[k] = s.n.get(k, 0) + 1
        if P is not None:                                          # dónde ha caído cada cosa, para ir a mirarla
            s.sitios.append((k, *P.xz(u, 0), *P.n))

    # -------- piezas ya colocadas en su pared
    def maceta(s, P, u, r, k=None, y=None, w=None, pintada=None, pid=None):
        pid = pid or r.choice(SURTIDO)
        k = k or (r.uniform(.82, 1.2) if pid in CENTRO else r.uniform(.72, .98))
        R = PLANTAS[pid][0] * k + .01
        if y is None:
            q = P.cabe_suelo(u - R, u + R, 2 * R + .02)
            if not q:
                return False
            y = q[0]
            P.ocupa(u - R, u + R, 2 * R, y, .5 * k)
        w = P.w0 + R + .015 if w is None else w
        p = P.fr.p(u, y, w)
        pin = r.choice(PINTURAS) if (pintada if pintada is not None else r.random() < .55) else None
        planta(s.B, pid, p, r.uniform(0, 6.28) if pid != 'pot_gitanilla_01' else P.yaw + r.uniform(-.5, .5), k, P.celda, pin)
        if pin:
            s.cuenta('macetas pintadas')
        s.cuenta('macetas', P, u)
        return True

    def silla(s, P, u, r):
        q = P.cabe_suelo(u - .27, u + .27, .56, .05)
        if not q or q[1] - q[0] > .075:
            return False
        x, zz = P.xz(u, P.w0 + .29)
        yaw = P.yaw + r.uniform(-.22, .22)
        s.ctx.prop('chair_rush_01', x, zz, yaw, y=s.S.y(x, zz), apoyo=(.38, .38), suelo=s.S.y)
        P.ocupa(u - .27, u + .27, .56, q[0], .95)
        s.cuenta('sillas de enea', P, u)
        return True

    def bombona(s, P, u, r):
        q = P.cabe_suelo(u - .17, u + .17, .34, .03)
        if not q:
            return False
        s.ctx.prop('butane_bottle_01', *P.xz(u, P.w0 + .17), r.uniform(0, 6.28), y=q[0])
        P.ocupa(u - .17, u + .17, .34, q[0], .6)
        s.cuenta('bombonas', P, u)
        return True

    def agua(s, P, u, r):
        q = P.cabe_suelo(u - .10, u + .10, .20, .03)
        if not q:
            return False
        garrafa(s.B, P.fr.p(u, q[0], P.w0 + .10), r, P.celda, r.uniform(.9, 1.05))
        P.ocupa(u - .09, u + .09, .20, q[0], .3)
        s.cuenta('garrafas', P, u)
        return True

    def limpieza(s, P, u, r):
        q = P.cabe_suelo(u - .17, u + .17, .28, .04)
        if not q or not P.cabe_muro(max(.13, u - .10), u + .10, q[0] + .7, q[0] + 1.25):
            return False
        t = r.random()
        if t < .42:
            fregona(s.B, P.fr, u, q[0], r, P.celda)
            s.cuenta('fregonas', P, u)
        else:
            escoba(s.B, P.fr, u, q[0], r, P.celda, t > .72)
            s.cuenta('escobas', P, u)
        P.ocupa(u - .19, u + .19, .32, q[0], 1.2)
        return True

    def balde(s, P, u, r):
        q = P.cabe_suelo(u - .15, u + .15, .30, .03)
        if not q:
            return False
        cubo(s.B, P.fr.p(u, q[0], P.w0 + .15), r, r.choice([(.40, .04, .04, 1), (.03, .12, .38, 1), (.05, .26, .22, 1), (.02, .02, .022, 1), (.45, .46, .45, 1)]), P.celda, r.uniform(0, 6.28), r.random() < .4)
        P.ocupa(u - .15, u + .15, .30, q[0], .3)
        s.cuenta('cubos', P, u)
        return True

    # -------- escenas
    def puerta(s, P, h, r):
        """Lo que hay a los lados de una puerta."""
        guion = r.choices([('maceta',) * 3, ('maceta',) * 2, ('silla', 'maceta'), ('limpieza', 'balde'), ('maceta', 'limpieza'), ('bombona', 'maceta'), ('agua', 'maceta', 'maceta'), ('silla', 'limpieza'),
                           ('agua', 'agua'), ('bombona', 'bombona', 'limpieza')], [5, 5, 4, 3, 3, 2, 3, 2, 2, 1])[0]
        lado = r.choice((-1, 1))
        ancho = dict(maceta=.36, silla=.62, limpieza=.42, bombona=.38, agua=.21, balde=.34)
        n = 0
        for sg in (lado, -lado):
            u = (h.u1 if sg > 0 else h.u0) + sg * r.uniform(.13, .22)
            for q in guion if sg == lado else ('maceta',) * r.choice((0, 0, 1, 1, 2)):
                u1 = u
                for _ in range(3):                                 # si no cabe aquí, un poco más allá
                    if getattr(s, q)(P, u + sg * ancho[q] / 2, r):
                        n += 1
                        u += sg * (ancho[q] + r.uniform(.0, .09))
                        break
                    u += sg * .22
                else:
                    u = u1                                         # no ha cabido: a ver lo siguiente, que será más chico
        return n

    def escalon(s, m, r):
        """Tiestos en las puntas del rellano de una puerta, y el felpudo."""
        p = min(s.puertas, key=lambda q: math.dist((q['x'], q['z']), (m['x'], m['z'])))
        nx, nz = m['normal']
        x, zz = m['x'], m['z']
        # la losa no va centrada en la puerta (se alarga cuesta arriba): sus puntas se miden en lo que ya hay dibujado
        L = [((q[0] - x) * nz - (q[2] - zz) * nx) for q in s.losas(x, zz, m['y']) if -.05 < (q[0] - x) * nx + (q[2] - zz) * nz < m['fondo'] + .05]
        if not L:
            return
        fr, W = b.marco((x + nz * 2, zz - nx * 2), (x - nz * 2, zz + nx * 2), 0.0)
        if fr.W[0] * nx + fr.W[2] * nz < 0:
            fr, W = b.marco((x - nz * 2, zz + nx * 2), (x + nz * 2, zz - nx * 2), 0.0)
        sg0 = 1 if fr.U[0] * nz - fr.U[2] * nx > 0 else -1
        a, c = min(sg0 * min(L), sg0 * max(L)), max(sg0 * min(L), sg0 * max(L))        # extremos de la losa, en u desde la puerta
        celda = b.geo.cell_of(x, zz)
        med = p['ancho'] / 2
        if m['fondo'] > .52 and p['tipo'] == 'puerta' and r.random() < .5 and abs(p['y'] - m['y']) < .06:
            felpudo(s.B, fr, W / 2, m['y'], r, celda, .05)
            s.cuenta('felpudos')
        for sg, sitio in ((-1, -a - med), (1, c - med)):
            k = min(1.1, (sitio - .03) / .31, (m['fondo'] - .05) / .31)
            u = W / 2 + sg * (med + .02)
            while k >= .6 and r.random() < .6:                    # del lado de la puerta hacia la punta, hasta llenar
                k = min(k, r.uniform(.75, 1.1))
                R = .158 * k
                pid = r.choice(['pot_geraniums_01', 'pot_basil_01', 'pot_basil_01'])
                q = fr.p(u + sg * R, m['y'], R + .02)
                pin = r.choice(PINTURAS) if r.random() < .6 else None
                planta(s.B, pid, q, r.uniform(0, 6.28), k, celda, pin)
                if pin:
                    s.cuenta('macetas pintadas')
                s.cuenta('macetas en escalón')
                u += sg * (2 * R + .03)
                sitio -= 2 * R + .03
                k = min(1.1, (sitio - .03) / .31, (m['fondo'] - .05) / .31)

    def losas(s, x, zz, y):
        if s._losas is None:
            L = [np.asarray(q.verts, float).reshape(-1, 3) for k, q in s.B.buckets.items() if k[0] == 'alb_cemento']
            s._losas = np.concatenate(L) if L else np.array([(1e9, 0, 0)])
        T = s._losas
        return T[(np.abs(T[:, 0] - x) < 4) & (np.abs(T[:, 2] - zz) < 4) & (np.abs(T[:, 1] - y) < .003)]

    def pano(s, P, r, ancho=1.5):
        """Tiestos colgados en un paño libre, en una o dos filas."""
        g = lambda u: P.f.suelo_en(u)  # noqa: E731
        us = np.arange(.35, P.W - .35, .1)
        if not len(us):
            return 0
        filas = [r.uniform(1.50, 1.68), r.uniform(2.06, 2.22)]
        sep = r.uniform(.46, .60)
        libre = [[u for u in us if P.cabe_muro(u - .24, u + .24, g(u) + v - .30, g(u) + v + .42)] for v in filas]
        n, pin = 0, r.sample(PINTURAS, 2)
        tope, azul = r.choice((3, 4, 5, 6, 7)), r.random() < .62       # casa de tiestos azules iguales, o cada uno de un padre
        for j, (v, L) in enumerate(zip(filas, libre)):
            u = -9.0
            for q in L:
                if q - u < sep or n >= tope or (j and r.random() < .15):
                    continue
                u = q
                y = g(u) + v + r.uniform(-.02, .02)
                if azul:
                    s.B.kitprop('pot_geraniums_wall_01', P.fr.p(u, y, 0), P.yaw, round(r.uniform(.85, 1.0), 3))
                    s.cuenta('macetas de pared', P, u)
                else:
                    pid = r.choice(['pot_geraniums_01', 'pot_gitanilla_01', 'pot_gitanilla_01', 'pot_basil_01'])
                    k = r.uniform(.72, .9)
                    R, h = PLANTAS[pid][0] * k, PLANTAS[pid][1] * k
                    aro_pared(s.B, P.fr, u, y, R + .045, R * .93, P.celda)
                    c = P.fr.p(u, y - h * .80, R + .045)
                    planta(s.B, pid, c, P.yaw + r.uniform(-.6, .6), k, P.celda, pin[n % 2], v > 1.9)
                    s.cuenta('macetas de pared', P, u)
                P.muro.append((u - .26, u + .26, y - .5, y + .45))
                s.B.wear.append(dict(t='drip', p=P.fr.p(u, y - .22, 0.0), U=(P.fr.U[0], P.fr.U[2]), W=P.n, w=.22, L=r.uniform(.4, .9), k=r.uniform(.3, .6), s=r.randrange(1 << 20)))
                n += 1
        return n

    def buganvillas(s, r, cuantas=6):
        """Trepadora en los paños ciegos más grandes, separadas entre sí."""
        L = []
        for P in s.paredes:
            q = CALLE.get(P.calle, 0)
            if q < .25 or P.W < 2.4:
                continue
            for u in np.arange(1.0, P.W - 1.0, .25):
                for k in (1.0, .85, .7):
                    g = P.f.suelo_en(u)
                    pie = P.cabe_suelo(u - .22, u + .22, .16, .06)
                    if pie and P.cabe_muro(u - 1.5 * k, u + 1.5 * k, g + .1, g + 3.05 * k):      # 2,9 m de copa: no solapa ningún hueco
                        L.append((k * (1.0 + .25 * q) + r.uniform(0, .1), P, u, k, pie[1]))
                        break
        L.sort(key=lambda q: -q[0])
        for _, P, u, k, y in L:
            x, zz = P.xz(u, 0)
            if s.n.get('buganvillas', 0) >= cuantas or any(math.dist((x, zz), q) < 24 for q in s.puestos):
                continue
            s.B.kitprop('bougainvillea_wall_02', (x, y + .02, zz), P.yaw, k)
            s.puestos.append((x, zz))
            P.ocupa(u - .25, u + .25, .2, y, .3)
            P.muro.append((u - 1.3 * k, u + 1.3 * k, -99, y + 3.2 * k))
            s.cuenta('buganvillas', P, u)
            z.caja(s.B, 'alb_cal', P.fr, u - .30, u + .30, y - .25, y + .10, P.w0 - .01, .24, (.80, .79, .75, 1), 'frl', celda=P.celda)      # alcorque de obra con su tierra
            z.caja(s.B, 'flat', P.fr, u - .28, u + .28, y - .1, y + .075, P.w0 - .01, .22, (.075, .05, .032, 1), 't', celda=P.celda)

    def tendederos(s, r, cuantas=7):
        """Tendederos con ropa bajo una ventana o un balcón, por encima de las cabezas y separados entre sí."""
        L = []
        for P in s.paredes:
            if CALLE.get(P.calle, 0) < .4 or P.W < 2.2:
                continue
            for h in P.f.huecos:
                v = h.v0 - (.42 if h.tipo == 'balcon' else .19)
                if v - 1.0 - P.f.suelo_en(h.uc) < 2.3:
                    continue
                for du in (0, .3, -.3, .6, -.6):
                    if P.cabe_muro(h.uc + du - .92, h.uc + du + .92, v - 1.0, v + .02):
                        L.append((r.random() - .5 * CALLE.get(P.calle, 0), P, h.uc + du, v))
                        break
        hechos = []
        for _, P, u, v in sorted(L, key=lambda q: q[0]):
            x, zz = P.xz(u, 0)
            if len(hechos) >= cuantas or any(math.dist((x, zz), q) < 17 for q in hechos):
                continue
            s.B.kitprop('laundry_line_01', P.fr.p(u, v, .005), P.yaw, 1.0)
            P.muro.append((u - 1.0, u + 1.0, v - 1.05, v + .1))
            hechos.append((x, zz))
            s.cuenta('tendederos', P, u)

    def lenas(s, r, cuantas=4):
        L = [P for P in s.paredes if CALLE.get(P.calle, 0) >= .4 and P.W > 1.6]
        r.shuffle(L)
        hechas = []
        for P in L:
            if len(hechas) >= cuantas:
                break
            an, al = r.uniform(1.0, 1.4), r.uniform(.6, .85)
            for u in np.arange(.1, P.W - an, .3):
                m = P.xz(u + an / 2, 0)
                if any(math.dist(m, q) < 28 for q in hechas):
                    break
                q = P.cabe_suelo(u, u + an, .42, .10, 1.8)
                if q and P.cabe_muro(max(.13, u), min(P.W - .13, u + an), q[0] + .1, q[1] + al + .05):
                    lena(s.B, P.fr, u, u + an, lambda k: s.S.y(*P.xz(k, .2)), r, P.celda, al)
                    P.ocupa(u, u + an, .42, q[0], al)
                    hechas.append(m)
                    s.cuenta('pilas de leña', P, u + an / 2)
                    break

    def escalinata(s, r):
        """Tiestos en los peldaños de la escalinata, arrimados al muro de cada lado."""
        for e in s.ctx.datos.escaleras():
            for i, p in enumerate(e.peldanos):
                if i % 4 != 2:
                    continue
                m = ((p.izq0[0] + p.izq1[0]) / 2, (p.izq0[1] + p.izq1[1]) / 2)
                o = ((p.der0[0] + p.der1[0]) / 2, (p.der0[1] + p.der1[1]) / 2)
                L, h = math.dist(m, o), math.dist(p.izq0, p.izq1)
                if L < 2.6 or h < .28:
                    continue
                for a, c in ((m, o), (o, m)):
                    if r.random() < .72:
                        continue
                    k = r.uniform(.75, .98)
                    d = .155 * k + .05
                    q = (a[0] + (c[0] - a[0]) * d / L, p.y + .002, a[1] + (c[1] - a[1]) * d / L)
                    if s.S.holgura(q[0], q[2], p.y, .5) > .5 or s.S.holgura(q[0], q[2], p.y, .5) < .05:      # sin muro al lado estorba; dentro de él, no se ve
                        continue
                    pid = r.choice(['pot_geraniums_01', 'pot_basil_01', 'pot_basil_01'])
                    planta(s.B, pid, q, r.uniform(0, 6.28), k, b.geo.cell_of(q[0], q[2]), r.choice(PINTURAS) if r.random() < .6 else None)
                    s.cuenta('macetas en la escalinata')

    def todo(s):
        r0 = b.azar('vida de calle')
        for m in getattr(s.S.terreno, 'mesetas', ()):
            r = b.azar('escalon', round(m['x'], 1), round(m['z'], 1))
            if r.random() < .34:
                s.escalon(m, r)
        s.escalinata(r0)
        s.buganvillas(r0)
        s.tendederos(r0)
        s.lenas(r0, 1)
        for P in s.paredes:
            q = CALLE.get(P.calle, 0)
            r = b.azar('vida', P.casa.parte.id, P.f.i)
            if P.casa.estilo.vieja > .9:                          # casa cerrada: nadie riega
                q *= .3
            for h in P.f.huecos:
                if h.tipo == 'puerta' and not h.d.get('secundaria') and r.random() < .52 * q:
                    s.puerta(P, h, r)
            if r.random() < .075 * q and P.W > 1.6 and s.n.get('macetas de pared', 0) < 60:
                s.pano(P, r)
            if r.random() < .10 * q:                               # y algo suelto en la esquina
                u = r.choice((.35, P.W - .35))
                r.choice((s.agua, s.maceta, s.balde))(P, u, r)
        print('[vida] ' + ', '.join(f'{v} {k}' for k, v in sorted(s.n.items(), key=lambda q: -q[1])))


def construir(B, ctx, S=None):
    if getattr(ctx, 'vida_hecha', False):
        return
    ctx.vida_hecha = True
    if S is None:
        from . import juego
        S = juego.Sitio(B, ctx)
    v = Vida(B, ctx, S)
    v.todo()
    ctx.vida_sitios = v.sitios
