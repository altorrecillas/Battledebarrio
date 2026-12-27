"""El verde y lo que ensucia el suelo de la plaza entera, fuera del trozo del corte: hierba en los céspedes, en las juntas y al pie de las tapias, hojarasca
en las cunetas, grasa y frenazos en las calles, y lo que deja la gente alrededor de los puestos.

Todo son piezas sueltas de menos de un metro (el motor deja de dibujarlas a 70 m) o calcas pegadas al suelo: nada choca, nada tapa. Al cargarse cambia
dos piezas de pz_juego (cañas y barca) por las de pz_monte: mismo choque y mismas coberturas. Va delante de pz_juego en __init__._PLAZA.
"""
import math

import numpy as np

from . import base as b
from . import carpinteria as K
from . import datos as D
from . import pz_juego, pz_monte
from . import pz_trazado as PZ

pz_juego.HACE.update(canas=pz_monte.canas, barca=pz_monte.barca)

FIRME, PISO = ('calzada',), ('acera', 'parcela', 'paseo')


# ------------------------------------------------------------------------------------------------ útiles
def calca(B, ctx, nombre, x, z, giro=0.0, esc=1.0, fuerza=1.0, parte=(0, 0, 1, 1), w=.007, tipos=None, espejo=False, largo=1.0, tinte=(1, 1, 1), empina=False):
    """Como suciedad.pega, pero con los trozos justos para seguir el suelo a menos de 9 mm: en la calle suele bastar uno."""
    W, H = K.SG.CALCAS.medida(nombre)
    W, H = W * esc * (parte[2] - parte[0]) * largo, H * esc * (parte[3] - parte[1])
    c, d = math.cos(giro), math.sin(giro)

    def malla(n, m):
        s, t = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1))
        u, v = (s - .5) * W, (t - .5) * H
        return s, t, x + u * c - v * d, z - u * d - v * c
    N = 6
    s, t, X, Z = malla(N, N)
    k = D.capa_en(X.ravel(), Z.ravel())
    if (k < 0).any():
        return False
    capas = D.trazado()['capas']
    q = {capas[i]['tipo'] for i in np.unique(k)}
    if tipos and not q <= set(tipos) or 'calzada' in q and len(q) > 1:
        return False
    Y = np.asarray(ctx.cota(X.ravel(), Z.ravel()), float).reshape(X.shape)
    if not empina and (np.ptp(Y - np.median(Y)) > .30 or np.abs(np.diff(Y, axis=0)).max() > .10 or np.abs(np.diff(Y, axis=1)).max() > .10):
        return False
    bajo, alto = (.0065, .012) if 'isla' not in q else (.015, .028)
    w = w if 'isla' not in q else max(w, .016)              # entre la hierba no se nota un centímetro
    for n in ((1, 3) if empina else (1, 2, 3)):       # el despiece más basto que no se separa del suelo
        p = N // n
        G = Y[::p, ::p]
        i, f = np.minimum(np.arange(N + 1) // p, n - 1), None
        f = np.arange(N + 1) / p - i
        Q = G[i][:, i] * (1 - f)[:, None] * (1 - f)[None] + G[i + 1][:, i] * f[:, None] * (1 - f)[None] + G[i][:, i + 1] * (1 - f)[:, None] * f[None] + G[i + 1][:, i + 1] * f[:, None] * f[None]
        if (Y - Q).max() < bajo and (Q - Y).max() < alto:
            break
    s, t, X, Z = malla(n, n)
    u0, v0, u1, v1 = K.SG.CALCAS.uv(nombre, *parte)
    if espejo:
        u0, u1 = u1, u0
    for i in range(n):
        for j in range(n):
            e = ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
            B.quad_uv('mp_calcas', [(float(X[g]), float(G[g]) + w, float(Z[g])) for g in e], [(u0 + (u1 - u0) * s[g], v0 + (v1 - v0) * t[g]) for g in e], (*tinte, fuerza), 'vc')
    return True


class Sitio:
    """Dónde se puede plantar: qué capa hay y si cae dentro de una pieza del juego o de un edificio."""

    def __init__(self, ctx):
        self.capas = D.trazado()['capas']
        self.piezas = []
        for q in list(pz_juego.PIEZAS) + list(pz_juego.CIERRES):
            L, _, f = pz_juego.CLASES.get(q[0], (2.0, 2.0, 2.0))
            L = q[4] if len(q) > 4 and q[4] else L
            a = math.radians(q[3])
            self.piezas.append((q[1], q[2], math.cos(a), math.sin(a), (L or 2.0) / 2, f / 2))
        self.piezas = np.array(self.piezas)
        self.casas = [(p['anillos'][0], *np.min(np.array(p['anillos'][0])[:, :2], 0), *np.max(np.array(p['anillos'][0])[:, :2], 0)) for p in D.catastro('mp_plaza')['partes']]
        self.caja = ctx.ficha.caja

    def capa(self, x, z):
        k = int(D.capa_en(x, z)[0])
        return self.capas[k] if k >= 0 else None

    def libre(self, x, z, m=.12):
        dx, dz = x - self.piezas[:, 0], z - self.piezas[:, 1]
        c, s = self.piezas[:, 2], self.piezas[:, 3]
        u, w = dx * c - dz * s, dx * s + dz * c
        if ((np.abs(u) < self.piezas[:, 4] + m) & (np.abs(w) < self.piezas[:, 5] + m)).any():
            return False
        return not any(a - m < x < e + m and c_ - m < z < g + m and b.dentro((x, z), an) for an, a, c_, e, g in self.casas)


# ------------------------------------------------------------------------------------------------ céspedes
def cesped(B, ctx, S, pon):
    """Matas en los céspedes: más espesas en los bordes y a rodales, ralas y secas donde se pisa."""
    x0, z0, x1, z1 = ctx.ficha.caja
    for c in S.capas:
        if c['mat'] != 'mp_cesped' or c['tipo'] == 'barranco':
            continue
        a, e, g, h = c['caja']
        a, e, g, h = max(a, x0), max(e, z0), min(g, x1), min(h, z1)
        if a >= g or e >= h:
            continue
        r = b.azar('cesped', c['id'])
        denso = {'isla_se': 1.0, 'cesped_no': 1.0, 'verde_super': .8}.get(c['id'], .55 if c['id'].startswith('rala') else .35)
        paso = .80
        G = [(a + (i + r.random()) * paso, e + (j + r.random()) * paso) for i in range(int((g - a) / paso) + 1) for j in range(int((h - e) / paso) + 1)]
        A = np.array(G)
        k = D.capa_en(A[:, 0], A[:, 1])
        A = A[k >= 0]
        A = A[[S.capas[i] is c for i in k[k >= 0]]]
        if not len(A):
            continue
        borde = D.a_linea(A[:, 0], A[:, 1], c['anillo'], True)[0]
        for q in S.capas:                                   # las calvas y los paseos también tienen borde
            if q['tipo'] in ('isla', 'paseo', 'arriate') and q is not c:
                borde = np.minimum(borde, D.a_linea(A[:, 0], A[:, 1], q['anillo'], True)[0])
        n1, n2 = D.ruido(A[:, 0], A[:, 1], 4.2, 71), D.ruido(A[:, 0], A[:, 1], 1.6, 72)
        p = denso * np.clip(.30 + .42 * n1 + .22 * n2 + .55 * np.exp(-borde / .45), .04, .95)
        for (x, z), q, v in zip(A.tolist(), p, n1 + .5 * n2):
            if r.random() < q and S.libre(x, z, .05):
                pon('mp_hierba_01' if v + r.uniform(-.35, .35) > (-.32 if not c['id'].startswith('rala') else .5) else 'mp_hierba_02', x, z, r.uniform(0, 6.28), r.uniform(.85, 1.4), apoyo=(.6, .6))


def cantos(B, ctx, S, pon):
    """La hierba que se echa encima del canto de un paseo o de una acera: sin ella el césped acaba a cuchillo. Se miran los bordes de todas las capas
    llanas, no solo los del césped: los paseos van recortados encima de él."""
    x0, z0, x1, z1 = ctx.ficha.caja
    r = b.azar('cantos')
    verde = lambda c: c is not None and c['mat'] == 'mp_cesped' and c['tipo'] != 'barranco' and not c['id'].startswith('rala')  # noqa: E731
    puestos = {}
    for c in S.capas:
        if c['tipo'] in ('barranco', 'via', 'calzada') or c['id'].startswith(('rala', 'calva')):
            continue
        P = c['anillo']
        for p, q in zip(P, P[1:] + P[:1]):
            L = math.dist(p, q)
            paseo = c['tipo'] == 'paseo'                     # los dos paseos de la feria, que es donde más se mira
            m = L / (.27 if paseo else .40)
            for _ in range(int(m) + (r.random() < m % 1)):
                t = r.random()
                x, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                if not (x0 < x < x1 and z0 < z < z1) or r.random() > (.80 if paseo else .52) + .40 * float(D.ruido(x, z, 2.4, 78)):
                    continue
                n = (-(q[1] - p[1]) / max(L, 1e-6), (q[0] - p[0]) / max(L, 1e-6))
                lado = [verde(S.capa(x + n[0] * w, z + n[1] * w)) for w in (.12, -.12)]
                if lado[0] == lado[1]:                       # tiene que haber césped a un lado y otra cosa al otro
                    continue
                w = r.uniform(.0, .16) * (1 if lado[0] else -1)
                x, z = x + n[0] * w, z + n[1] * w
                k = (round(x / .2), round(z / .2))
                if k in puestos or not S.libre(x, z, .0):
                    continue
                puestos[k] = 1
                pon('mp_hierba_01' if r.random() < .7 else 'mp_hierba_02', x, z, r.uniform(0, 6.28), r.uniform(.55, 1.0) if paseo else r.uniform(.42, .78), dy=-.004, apoyo=(.4, .4))


def calvas(B, ctx, S, pon):
    """El borde de las calvas de tierra, deshecho con matas; dentro, colillas y papeles."""
    r = b.azar('calvas')
    for c in S.capas:
        if not c['id'].startswith('calva'):
            continue
        P = c['anillo']
        for p, q in zip(P, P[1:] + P[:1]):
            L = math.dist(p, q)
            for k in range(max(1, int(L / .5))):
                t = (k + r.random()) / max(1, int(L / .5))
                x, z = p[0] + (q[0] - p[0]) * t + r.gauss(0, .10), p[1] + (q[1] - p[1]) * t + r.gauss(0, .10)
                if r.random() < .62 and S.libre(x, z, .05):
                    pon(r.choice(('mp_hierba_02', 'mp_hierba_02', 'mp_hierba_01')), x, z, r.uniform(0, 6.28), r.uniform(.6, 1.0), apoyo=(.6, .6))


# ------------------------------------------------------------------------------------------------ juntas, tapias y bordillos
def juntas(B, ctx, S, pon):
    """Hierba al pie de las tapias y en la junta del bordillo; hojas secas arrinconadas."""
    x0, z0, x1, z1 = ctx.ficha.caja
    r = b.azar('juntas')
    dx0, dz0, dx1, dz1 = ctx.ficha.detalle
    vistos = []
    for c in S.capas:
        if c['tipo'] != 'parcela':
            continue
        P = c['anillo']
        s = 1 if b.area(P) > 0 else -1
        for p, q in zip(P, P[1:] + P[:1]):
            L = math.dist(p, q)
            if L < .6:
                continue
            n = ((q[1] - p[1]) / L * s, -(q[0] - p[0]) / L * s)
            for k in range(int(L / .9) + 1):
                t = min(1.0, (k + r.random()) * .9 / L)
                x, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                if not (x0 < x < x1 and z0 < z < z1) or dx0 < x < dx1 and dz0 < z < dz1:
                    continue
                y = S.capa(x + n[0] * .45, z + n[1] * .45)
                if y is None or y['tipo'] != 'acera' or D.ruido(x, z, 5.0, 73) + r.uniform(-.5, .5) < -.16:
                    continue
                m = r.uniform(.13, .20)
                u = r.random()
                if not S.libre(x + n[0] * m, z + n[1] * m, -.02) or any(math.dist((x, z), v) < .5 for v in vistos[-40:]):
                    continue
                vistos.append((x, z))
                if u < .16:
                    pon('mp_hojas_caidas_rincon' if u < .10 else 'mp_pinaza_rincon', x + n[0] * .10, z + n[1] * .10, math.atan2(n[0], n[1]), r.uniform(.8, 1.1), dy=.004)
                else:
                    pon('mp_pasto_seco' if u < .42 else 'mp_hierba_02' if u < .75 else 'mp_hierba_01', x + n[0] * m, z + n[1] * m, r.uniform(0, 6.28), r.uniform(.32, .62) if u < .42 else r.uniform(.5, .95))
    for q in D.trazado()['bordillos']:                      # la junta de detrás del bordillo
        P = q['linea'] + (q['linea'][:1] if q['cerrado'] else [])
        for p, e in zip(P, P[1:]):
            L = math.dist(p, e)
            if L < .3:
                continue
            for k in range(int(L / 1.3) + 1):
                t = (k + r.random()) * 1.3 / L
                x, z = p[0] + (e[0] - p[0]) * t, p[1] + (e[1] - p[1]) * t
                if t > 1 or not (x0 < x < x1 and z0 < z < z1) or dx0 < x < dx1 and dz0 < z < dz1 or D.ruido(x, z, 6.0, 74) + r.uniform(-.6, .6) < .24:
                    continue
                n = ((e[1] - p[1]) / L, -(e[0] - p[0]) / L)       # hacia la acera: la calzada queda a la derecha de la línea
                m = .19
                if S.libre(x + n[0] * m, z + n[1] * m, -.02):
                    pon(r.choice(('mp_hierba_02', 'mp_hierba_01')), x + n[0] * m, z + n[1] * m, r.uniform(0, 6.28), r.uniform(.25, .50))


# ------------------------------------------------------------------------------------------------ calles
def calles(B, ctx, S, echa):
    """Grasa donde se aparca, hojas en la rigola bajo los árboles, rodadas antes de los pasos y manchas viejas."""
    r = b.azar('calles')
    giro = lambda: r.uniform(0, 6.28)  # noqa: E731
    dx0, dz0, dx1, dz1 = ctx.ficha.detalle
    x0, z0, x1, z1 = ctx.ficha.caja
    for nom, peso in (('mar', 1.9), ('tortosa', 1.7), ('espenyals_sur', 1.2), ('passeig', .6), ('marina', .5), ('barcelona_so', .6), ('barcelona_ne', .5), ('espenyals_norte', .5)):
        c = PZ.calle(nom)
        a = c['calzada'] / 2
        s = 1.5
        while s < c['largo'] - 1:
            x, z, d = PZ.en_calle(nom, s, 0)
            s += r.uniform(1.6, 3.2) / peso
            g = math.atan2(-d[1], d[0])
            t = r.choice((-1, 1)) * (a - r.uniform(1.1, 1.8) if a > 5 and r.random() < .6 else r.uniform(.6, a * .55))
            u, w = x - d[1] * t, z + d[0] * t
            if not (x0 < u < x1 and z0 < w < z1) or dx0 < u < dx1 and dz0 < w < dz1:
                continue
            q = r.random()
            if r.random() < .34:                               # lo que arrastra el aire desde la feria
                echa(r.choice(('fulles', 'papers', 'confeti', 'fulles')), u, w, giro(), r.uniform(.8, 1.15), r.uniform(.7, 1.0), espejo=r.random() < .5, tipos=FIRME)
            elif q < .55:
                echa('greix_a' if q < .36 else 'greix_b', u, w, giro(), r.uniform(.9, 2.1), r.uniform(.5, .95), tipos=FIRME)
            elif q < .75:
                echa('taca', u, w, giro(), r.uniform(.7, 1.3), r.uniform(.35, .7), tipos=FIRME)
            elif q < .87:
                echa('rodada', u, w, g + r.uniform(-.06, .06) + (math.pi if r.random() < .5 else 0), 1.0, r.uniform(.45, .8), largo=r.uniform(1.0, 1.9), tipos=FIRME)
            else:
                echa('papers', u, w, giro(), 1.0, r.uniform(.6, 1.0), tipos=FIRME, parte=r.choice(((0, 0, .5, .5), (.5, .5, 1, 1), (0, .5, .5, 1))))
    arboles = [(q['p'], q['arbol'][0].startswith('mp_pino')) for q in D.trazado()['alcorques'] if not (dx0 < q['p'][0] < dx1 and dz0 < q['p'][1] < dz1)]
    for q in D.trazado()['bordillos']:                      # la rigola: tiras largas y estrechas, más juntas bajo las copas
        P = q['linea'] + (q['linea'][:1] if q['cerrado'] else [])
        for p, e in zip(P, P[1:]):
            L = math.dist(p, e)
            d = ((e[0] - p[0]) / max(L, 1e-6), (e[1] - p[1]) / max(L, 1e-6))
            for k in range(int(L / 1.15)):
                x, z = p[0] + d[0] * (k + .5) * 1.15, p[1] + d[1] * (k + .5) * 1.15
                if not (x0 < x < x1 and z0 < z < z1) or dx0 < x < dx1 and dz0 < z < dz1:
                    continue
                m = min(((math.dist((x, z), o), pino) for o, pino in arboles), default=(99, False))
                if r.random() > .10 + .85 * max(0.0, 1 - m[0] / 6.5):
                    continue
                t = r.uniform(.22, .38)
                y0 = r.choice((.25, .40, .52))
                echa('agulles' if m[1] else 'fulles', x - d[1] * t, z + d[0] * t, math.atan2(-d[1], d[0]) + r.choice((0, math.pi)), r.uniform(.85, 1.1), r.uniform(.6, 1.0), parte=(.04, y0, .96, y0 + .26), tipos=FIRME)


def registros(B, ctx, S):
    """Tapas de alcantarilla en la calzada, arquetas en las aceras y rejas de imbornal en la rigola, por todas las calles fuera del trozo del corte.
    Van a seis milímetros del suelo y siguen su caída; sin letras ni escudos."""
    r = b.azar('registros')
    dx0, dz0, dx1, dz1 = ctx.ficha.detalle
    x0, z0, x1, z1 = ctx.ficha.caja
    hierro, hueco, canto = (.088, .080, .070, 1), (.016, .015, .014, 1), (.13, .12, .105, 1)
    n = [0, 0, 0]

    def cabe(P, tipo):
        A = np.array(P)
        if not ((A[:, 0] > x0) & (A[:, 0] < x1) & (A[:, 1] > z0) & (A[:, 1] < z1)).all() or ((A[:, 0] > dx0) & (A[:, 0] < dx1) & (A[:, 1] > dz0) & (A[:, 1] < dz1)).any():
            return False
        k = D.capa_en(A[:, 0], A[:, 1])
        return (k >= 0).all() and {S.capas[i]['tipo'] for i in k} == {tipo} and all(S.libre(x, z, .05) for x, z in P)

    def llano(P, h, col, uv=1.0):                            # polígono pegado al suelo
        Y = ctx.cota(np.array([p[0] for p in P]), np.array([p[1] for p in P]))
        Q = [(p[0], float(y) + h, p[1]) for p, y in zip(P, Y)]
        a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(P, P[1:] + P[:1]))
        Q, P = (Q[::-1], P[::-1]) if a > 0 else (Q, P)
        B.quad_uv('iron', Q, [(p[0] * uv, p[1] * uv) for p in P], col, 'vc')

    def redonda(x, z, R, g):
        if not cabe([(x + 1.25 * R * math.cos(t), z + 1.25 * R * math.sin(t)) for t in (0, .8, 1.6, 2.4, 3.1, 3.9, 4.7, 5.5)], 'calzada'):
            return
        C = lambda q, m=16: [(x + q * math.cos(g + 2 * math.pi * k / m), z + q * math.sin(g + 2 * math.pi * k / m)) for k in range(m)]  # noqa: E731
        a, e, i = C(R + .055), C(R + .006), C(R - .008)
        for k in range(16):
            llano([a[k], a[k - 1], e[k - 1], e[k]], .006, canto)
        for k in range(1, 15):                               # el hueco de la junta es un disco negro debajo del de hierro
            llano([e[0], e[k], e[k + 1]], .0035, hueco)
            llano([i[0], i[k], i[k + 1]], .006, hierro)
        c, d = math.cos(g), math.sin(g)
        for u in range(-3, 4):                               # nervios en cruz
            for v in range(-3, 4):
                if (u + v) % 2 or (u * v) % 2 or math.hypot(u, v) * .085 > R - .05:
                    continue
                L, A = (.030, .010) if u % 2 else (.010, .030)
                p = [(u * .085 + s_ * L, v * .085 + t_ * A) for s_, t_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                llano([(x + q[0] * c - q[1] * d, z + q[0] * d + q[1] * c) for q in p], .009, canto)
        n[0] += 1

    def cuadro(x, z, d, a, h, tipo, reja=False):
        e = (-d[1], d[0])
        R = lambda u0, u1, w0, w1: [(x + d[0] * u + e[0] * w, z + d[1] * u + e[1] * w) for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))]  # noqa: E731
        if not cabe(R(-a / 2 - .02, a / 2 + .02, -h / 2 - .02, h / 2 + .02), tipo):
            return
        for q in ((-a / 2, a / 2, -h / 2, -h / 2 + .035), (-a / 2, a / 2, h / 2 - .035, h / 2), (-a / 2, -a / 2 + .035, -h / 2 + .035, h / 2 - .035), (a / 2 - .035, a / 2, -h / 2 + .035, h / 2 - .035)):
            llano(R(*q), .006, canto)
        a, h = a - .07, h - .07
        llano(R(-a / 2, a / 2, -h / 2, h / 2), .0035, hueco)
        if reja:
            m = int(a / .052)
            for k in range(m):
                u = -a / 2 + a * (k + .5) / m
                llano(R(u - .013, u + .013, -h / 2, h / 2), .006, hierro)
        else:
            llano(R(-a / 2 + .008, a / 2 - .008, -h / 2 + .008, h / 2 - .008), .006, hierro, 2.0)
            for s_ in (-1, 1):
                llano(R(s_ * a * .30 - .025, s_ * a * .30 + .025, -.010, .010), .0075, hueco)
        n[2 if reja else 1] += 1
    for nom in ('mar', 'tortosa', 'espenyals_sur', 'passeig', 'marina', 'barcelona_so', 'barcelona_ne', 'espenyals_norte'):
        c = PZ.calle(nom)
        a = c['calzada'] / 2
        s = r.uniform(3, 9)
        while s < c['largo'] - 2:
            x, z, d = PZ.en_calle(nom, s, 0)
            t = r.uniform(.5, 1.3) * r.choice((-1, 1))
            redonda(x - d[1] * t, z + d[0] * t, .31, r.uniform(0, 1.5))
            s += r.uniform(19, 27)
        for lado in (1, -1):
            s = r.uniform(2, 7)
            while s < c['largo'] - 2:
                x, z, d = PZ.en_calle(nom, s, 0)
                t = lado * (a + r.uniform(.75, 1.25))
                m = r.choice((.42, .42, .62))
                cuadro(x - d[1] * t, z + d[0] * t, d, m, r.choice((m, m, .32)), 'acera')
                if r.random() < .45:                        # pegada, la del contador del agua
                    x, z, d = PZ.en_calle(nom, s + r.uniform(.8, 1.5), 0)
                    cuadro(x - d[1] * t, z + d[0] * t, d, .22, .22, 'acera')
                s += r.uniform(8, 15)
            s = r.uniform(8, 16)
            while s < c['largo'] - 2:
                x, z, d = PZ.en_calle(nom, s, 0)
                for t in (a - .20, a - .30, a - .42):          # el primero que quede entero en la calzada
                    k0 = n[2]
                    cuadro(x - d[1] * lado * t, z + d[0] * lado * t, d, .56, .30, 'calzada', True)
                    if n[2] > k0:
                        break
                s += r.uniform(22, 32)
    print(f'[verde] {n[0]} tapas de alcantarilla, {n[1]} arquetas y {n[2]} imbornales')


def fiesta(B, ctx, S, echa):
    """Lo que hay en el suelo una noche de verbena: papeles, confeti, colillas y lo derramado delante de cada mostrador y entre las mesas."""
    r = b.azar('fiesta')
    giro = lambda: r.uniform(0, 6.28)  # noqa: E731
    for q in pz_juego.PIEZAS:
        k = dict(caseta=5, doble=8, remolque=5, barra=6, mesas=4, furgon=1, hoguera=0, telon=0).get(q[0], 0)
        L, _, f = pz_juego.CLASES[q[0]]
        L = q[4] if len(q) > 4 and q[4] else L
        a = math.radians(q[3])
        for _ in range(k):
            u, w = r.uniform(-L / 2 - .4, L / 2 + .4), f / 2 + r.uniform(.25, 2.0)
            if q[0] == 'mesas':
                u, w = r.uniform(-1.8, 1.8), r.uniform(-1.8, 1.8)
            x, z = q[1] + u * math.cos(a) + w * math.sin(a), q[2] - u * math.sin(a) + w * math.cos(a)
            n = r.choice(('papers', 'papers', 'confeti', 'burilles', 'taca', 'xiclets'))
            echa(n, x, z, giro(), r.uniform(.7, 1.05), r.uniform(.55, 1.0), espejo=r.random() < .5, parte=(0, 0, 1, 1) if r.random() < .5 else r.choice(((0, 0, .55, .6), (.4, .3, 1, 1))))
    for x, z, R, n in ((19.6, -35.6, 5.0, 34), (18.9, 39.2, 4.6, 22), (20.0, -44.0, 9.0, 30), (19.6, 20.0, 5.0, 14)):      # escenario, hoguera, corro y avenida
        for _ in range(n):
            a, q = giro(), R * r.random() ** .6
            echa(r.choice(('confeti', 'confeti', 'papers', 'burilles')), x + q * math.cos(a) * 1.4, z + q * math.sin(a), giro(), r.uniform(.8, 1.15), r.uniform(.6, 1.0), espejo=r.random() < .5)


def hojarasca(B, ctx, S, echa):
    """Pinocha y hojas secas en las laderas del barranco: esteras a la redonda de cada pino, corridas ladera abajo, y más ralas en el resto."""
    r = b.azar('hojarasca')
    A = np.array([p for c in S.capas if c['id'] == 'barranco' for p in c['anillo']], float)
    if not len(A):
        return
    x0, z0, x1, z1 = max(A[:, 0].min(), ctx.ficha.caja[0]), A[:, 1].min(), A[:, 0].max(), A[:, 1].max()
    pinos = [(q['pos'][0], q['pos'][2]) for q in ctx.props if q.get('kind') == 'kit' and q['id'].startswith('mp_pino') and x0 < q['pos'][0] < x1 and z0 < q['pos'][2] < z1]
    n = 0
    for _ in range(900):
        if n >= 190:
            break
        if pinos and r.random() < .7:
            p = r.choice(pinos)
            a, q = r.uniform(0, 6.28), .5 + 2.6 * r.random()
            x, z = p[0] + q * math.cos(a), p[1] + q * math.sin(a)
        else:
            x, z = r.uniform(x0, x1), r.uniform(z0, z1)
            if D.ruido(x, z, 7.0, 77) < .05:
                continue
        c = S.capa(x, z)
        if c is None or c['tipo'] != 'barranco':
            continue
        gx, gz = float(ctx.suelo(x + .4, z)) - float(ctx.suelo(x - .4, z)), float(ctx.suelo(x, z + .4)) - float(ctx.suelo(x, z - .4))
        giro = math.atan2(-gx, -gz) + math.pi / 2 if math.hypot(gx, gz) > .12 else r.uniform(0, 6.28)       # a lo largo de la curva de nivel
        k = r.choice(('pinassa', 'pinassa', 'pinassa', 'agulles', 'fulles'))
        n += bool(echa(k, x, z, giro + r.uniform(-.5, .5), r.uniform(1.1, 1.9) if k == 'pinassa' else r.uniform(1.0, 1.4), r.uniform(.7, 1.0), w=.022, espejo=r.random() < .5, tipos=('barranco',), empina=True))


# ------------------------------------------------------------------------------------------------ dos sitios concretos
def parterres(B, ctx, S, pon, echa):
    """El parterre de la avenida de Barcelona (un hueco de tierra con el canto al aire): bordillo de hormigón y plantas. Y el borde del arriate
    largo de la plaza, donde la tierra desbordada se cortaba en escalones: pinocha y hierba encima."""
    r = b.azar('parterres')
    for c in S.capas:
        if c['id'] not in ('parterre_n', 'parterre_s', 'parterre_so'):
            continue
        P = [p for p in c['anillo']]
        if max(p[0] for p in P) < ctx.ficha.caja[0]:
            continue
        for p, q in zip(P, P[1:] + P[:1]):
            L = math.dist(p, q)
            m = max(1, int(L / 3.0))
            for k in range(m):
                a, e = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in (k / m, (k + 1) / m)]
                y = max(float(ctx.suelo(*a)), float(ctx.suelo(*e)), float(ctx.suelo((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)))
                B.obox('mp_hormigon', ((a[0] + e[0]) / 2, y - .10, (a[1] + e[1]) / 2), (math.dist(a, e) - .012, .20, .12), math.atan2(-(e[1] - a[1]), e[0] - a[0]), (.92, .90, .85, 1), 'vc', 'frlkt')
        A, B0, C = np.array(P[0]), np.array(P[1]), np.array(P[3])
        U, W = B0 - A, C - A
        nu, nw = max(2, int(np.hypot(*U) / .62)), max(1, int(np.hypot(*W) / .62))
        for i in range(nu):
            for j in range(nw):
                p = A + U * (i + .5 + r.uniform(-.2, .2)) / nu + W * (j + .5 + r.uniform(-.2, .2)) / nw
                v = D.ruido(p[0], p[1], 2.6, 75) + r.uniform(-.3, .3)
                pid, e = ('mp_planta_baja_flor', 1.0) if v > .25 else ('mp_planta_baja', 1.05) if v > -.25 else ('mp_hierba_01', 1.1) if v > -.5 else ('mp_pasto_seco', .6)
                pon(pid, float(p[0]), float(p[1]), r.uniform(0, 6.28), e * r.uniform(.85, 1.15))
    s = -29.0
    while s < 32.8:                                         # el arriate largo: datos.eje, t = 10,85
        x, z = D.eje(s, 10.85 + r.uniform(.05, .20))
        d = np.subtract(D.eje(s + 1, 10.85), D.eje(s, 10.85))
        g = math.atan2(-d[1], d[0])
        echa('pinassa', x, z, g + r.choice((0, math.pi)) + r.uniform(-.06, .06), r.uniform(.8, 1.1), 1.0, w=.021, espejo=r.random() < .5)
        for _ in range(2):
            q = D.eje(s + r.uniform(0, .8), 10.85 + r.uniform(-.06, .30))
            pon(r.choice(('mp_hierba_02', 'mp_hierba_02', 'mp_hierba_01', 'mp_pasto_seco')), q[0], q[1], r.uniform(0, 6.28), r.uniform(.40, .75))
        s += r.uniform(.6, .95)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    n, t0 = {}, B.tri_count
    S = Sitio(ctx)

    def pon(pid, x, z, giro, esc, dy=-.012, **k):
        n[pid] = n.get(pid, 0) + bool(ctx.prop(pid, x, z, giro, escala=round(esc, 3), dy=dy, **k))

    azar = b.azar('trozos')

    def echa(nombre, x, z, *a, **k):
        if nombre == 'papers':                               # el dibujo tiene cuatro o cinco papeles: a trozos, para que no se repita el corro
            k['parte'] = azar.choice(((0, 0, .5, .5), (.5, .5, 1, 1), (0, .5, .5, 1), (.5, 0, 1, .5), (.2, .2, .8, .8), (0, 0, 1, .55)))
        if S.libre(x, z, -.3) and calca(B, ctx, nombre, x, z, *a, **k):
            n[nombre] = n.get(nombre, 0) + 1
            return True
        return False
    cesped(B, ctx, S, pon)
    cantos(B, ctx, S, pon)
    calvas(B, ctx, S, pon)
    juntas(B, ctx, S, pon)
    calles(B, ctx, S, echa)
    registros(B, ctx, S)
    fiesta(B, ctx, S, echa)
    hojarasca(B, ctx, S, echa)
    parterres(B, ctx, S, pon, echa)
    print('[verde] ' + ', '.join(f'{k} {v}' for k, v in sorted(n.items())) + f'; {B.tri_count - t0} triángulos')
