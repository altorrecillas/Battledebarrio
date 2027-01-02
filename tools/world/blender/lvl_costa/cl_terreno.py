"""El suelo de las calas: calles, paseo, tarima, bancales, escaleras, arena y lecho del mar, y la roca de cl_roca vestida y con su colisión.

Una sola hoja triangulada con todos los bordes dentro (calzada, losa, tarima, escaleras, orilla de la arena), pegada a cl_plano.suelo donde se pisa. Cada
triángulo tiene un material (CAPAS: manda el último que lo cubre) y un grupo de cota: terreno, calzada o una de las rampas y llanos de cl_plano.EXACTAS. Donde
dos grupos se tocan a distinta altura sale el paramento que los une. Bajo la roca la hoja se hunde; la roca se hunde en la hoja.

  BORDE            contorno cerrado [(x, y, z)…] del rectángulo que dibuja este módulo, con los vértices exactos de su malla (para cl_fondo)
  cima(x, z)       (cota, normal, 'roca' | 'suelo') de lo primero que hay bajo el cielo: para plantar encima
Ejes y cotas, en cl_plano.
"""
import math
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from . import base as b
from . import cl_plano as P
from . import cl_roca as K
from . import datos as D
from .terreno import Cota, _normales, _pinta

ruido, sm = D.ruido, D._sm
X0, Z0, X1, Z1 = K.CAJA
CAL, TAR = 100, 101                                         # grupos de cota: −1 terreno, CAL calzada, TAR tarima de madera, 0… pieza de EXACTAS

# ------------------------------------------------------------------------------------------------ planta
_FUERA = [(-35.5, -12), (-35.5, 20), (-35.5, 44), (-35.9, 48), (-37.4, 52), (-38.4, 57), (-39.6, 62.8), (-41.4, 68.8), (-44.4, 73.6), (-49.2, 77.2), (-55.2, 79), (-60, 78.8), (-64.8, 76.6),
          (-69.6, 73), (-78, 65.2), (-86.4, 58), (-92.4, 54.4), (-97, 53)]                                         # borde de la calzada por el lado del mar
_DENTRO = [(-41.5, -12), (-41.5, 20), (-41.5, 52), (-41.8, 58.5), (-43.3, 64), (-47.0, 69.2), (-51.6, 72.9), (-57, 74.1), (-62, 72.7), (-66.6, 69.3), (-72, 64.2), (-80.4, 56.2), (-90, 46.6), (-97, 41)]
_CARRIL = [(-41.5, 58), (-42.2, 64), (-45.6, 70), (-50.4, 74.2), (-56.4, 75.8), (-61.8, 74.8), (-66, 71.8), (-72, 66.4), (-80.4, 58), (-90, 48.4)]   # raya del carril: entre ella y _DENTRO va el cebreado
_TARIMA = [(-24.3, 64.9), (-30.5, 67.2), (-36.5, 70.7), (-41.5, 74.1), (-45.8, 75.6), (-49.4, 78.0), (-51.3, 81.8), (-52.9, 87.2), (-53.8, 92.8), (-53.9, 98), (-53.4, 102.2)]
_SUR_MAR = [(-51.5, 117.6), (-47, 121), (-40, 123.6), (-30, 124.7), (-19.2, 125.2), (-9, 127.6), (0, 131.2), (6, 136), (9.6, 141), (12, 151), (8, 161), (3, 172)]
_SUR_TIERRA = [(-58, 134.5), (-46, 132.9), (-37.2, 131.8), (-20.4, 133), (-6, 134.6), (1.0, 139), (4.4, 144.5), (5.8, 151.6), (1, 161), (-5, 172)]
_NORTE = [(-23.5, 58), (-8, 56.5), (8, 53.8), (24, 48.5), (37, 40), (48, 28.5), (57.5, 14.5), (65, 0), (70, -12)]

SAULO = (1.0, .93, .80)
LOSA = (.98, .97, .96)


def cruz(a, c):
    return a[0] * c[1] - a[1] * c[0]


def curva(Q, paso=1.0):
    """Curva suave por los puntos (Catmull-Rom), con un vértice cada `paso` o menos."""
    Q = [np.array(q[:2], float) for q in Q]
    Q = [2 * Q[0] - Q[1]] + Q + [2 * Q[-1] - Q[-2]]
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1:i + 3]
        L = math.dist(p1, p2)
        t0, t1, t2 = (max(1e-6, math.dist(a, c)) ** .5 for a, c in ((p0, p1), (p1, p2), (p2, p3)))
        m1, m2 = (p2 - p1) + t1 * ((p1 - p0) / t0 - (p2 - p0) / (t0 + t1)), (p2 - p1) + t1 * ((p3 - p2) / t2 - (p3 - p1) / (t1 + t2))
        recto = abs(cruz(p1 - p0, p2 - p1)) + abs(cruz(p2 - p1, p3 - p2)) < 1e-6 * L
        for s in np.arange(0, 1, 1 / max(1, math.ceil(L / (max(paso, 2.0) if recto else paso)))):
            h = (p1 * (2 * s ** 3 - 3 * s ** 2 + 1) + m1 * (s ** 3 - 2 * s ** 2 + s) + p2 * (3 * s ** 2 - 2 * s ** 3) + m2 * (s ** 3 - s ** 2))
            out.append((float(h[0]), float(h[1])))
    return out + [tuple(map(float, Q[-2]))]


def franja(L, r, arco=7):
    """Contorno de los puntos a menos de r de la polilínea: extremos redondos y codos redondos por fuera."""
    L = [tuple(p[:2]) for p in L]

    def lado(Q):
        out = []
        for i in range(len(Q)):
            ang = []
            for a, c in ((Q[i - 1], Q[i]) if i else (None, None), (Q[i], Q[i + 1]) if i < len(Q) - 1 else (None, None)):
                if a is not None:
                    ang.append(math.atan2(-(c[0] - a[0]), c[1] - a[1]))         # normal izquierda (dz, −dx)
            if len(ang) == 1:
                out.append((Q[i][0] + r * math.cos(ang[0]), Q[i][1] + r * math.sin(ang[0])))
                continue
            g = (ang[1] - ang[0] + math.pi) % (2 * math.pi) - math.pi
            if g > .01:                                                        # por fuera del codo
                n = max(2, int(abs(g) / .25) + 1)
                out += [(Q[i][0] + r * math.cos(ang[0] + g * k / n), Q[i][1] + r * math.sin(ang[0] + g * k / n)) for k in range(n + 1)]
            else:
                k = r / math.cos(g / 2)
                out.append((Q[i][0] + k * math.cos(ang[0] + g / 2), Q[i][1] + k * math.sin(ang[0] + g / 2)))
        return out

    def punta(a, c):                                                           # media vuelta en c viniendo de a
        h = math.atan2(-(c[0] - a[0]), c[1] - a[1])
        return [(c[0] + r * math.cos(h + math.pi * k / arco), c[1] + r * math.sin(h + math.pi * k / arco)) for k in range(1, arco)]
    return lado(L) + punta(L[-2], L[-1]) + lado(L[::-1]) + punta(L[1], L[0])


def contorno(e):
    return franja(e['linea'], e['ancho'] / 2) if 'linea' in e else list(e['poligono'])


def tramos(e):
    """Los tramos con cuesta de una escalera: (i, d0, i0, i1, d1) con las esquinas en inglete, c0 y c1."""
    L = e['linea']
    r = e['ancho'] / 2
    iz, de = b.desplaza([q[:2] for q in L], r), b.desplaza([q[:2] for q in L], -r)
    return [SimpleNamespace(k=k, iz=(iz[k], iz[k + 1]), de=(de[k], de[k + 1]), c0=L[k][2], c1=L[k + 1][2], largo=math.dist(L[k][:2], L[k + 1][:2]), anillo=[iz[k], iz[k + 1], de[k + 1], de[k]])
            for k in range(len(L) - 1) if abs(L[k][2] - L[k + 1][2]) > .05]


# los dos muros de la escalera del sur quedaban de 4 a 10 cm por detrás del canto de los peldaños: se dibujan a ras (en el trazado no cambian)
A_RAS = {41: [(25.43, 142.365), (36.43, 145.573), (36.60, 145.00), (25.60, 141.792)], 42: [(36.62, 145.645), (44.62, 149.281), (44.86, 148.73), (36.86, 145.095)]}
# machones de mampostería que cierran un muro del terreno donde la ladera baja de golpe: (x, z, ancho en x, ancho en z, cota de arriba). Sin ellos el muro acababa en triángulo. Los levanta cl_tapias
MACHONES = [(-42.80, 92.68, 1.00, 1.76, 15.02), (-42.28, 99.30, .96, .96, 15.02)]
SOLERAS = [[(-66, 51), (-56, 51), (-56, 66), (-66, 66)], [(-31, 40.4), (-13.5, 40.4), (-13.5, 51.8), (-31, 51.8)]]        # las pone cl_edificios: aquí, 3 cm más abajo


def _panos(L, giro=math.radians(13)):
    """La polilínea L partida en tramos que giran poco: [(primer punto, último, rumbo de las tablas: atravesadas a la cuerda)…]."""
    A = np.array(L)
    u = np.diff(A, axis=0)
    r = np.unwrap(np.arctan2(u[:, 1], u[:, 0]))
    out, i = [], 0
    for j in range(1, len(r) + 1):
        if j == len(r) or np.ptp(r[i:j + 1]) > giro:
            d = A[j] - A[i]
            d = d / np.hypot(*d)
            out.append((i, j, (float(-d[1]), float(d[0]))))
            i = j
    return out


@lru_cache(None)
def planta():
    fuera, dentro_ = curva(_FUERA), curva(_DENTRO)
    tar = curva(_TARIMA)
    t_in, t_out = b.desplaza(tar, -2.05), b.desplaza(tar, 2.3)
    if P.dentro(P.LIMITE, *map(float, t_out[len(t_out) // 2])) and not P.dentro(P.LIMITE, *map(float, t_in[len(t_in) // 2])):
        t_in, t_out = t_out, t_in
    mar, tierra = curva(_SUR_MAR), curva(_SUR_TIERRA)
    nor = curva(_NORTE, 1.5)
    n_a, n_b = b.desplaza(nor, 3.4), b.desplaza(nor, -3.4)
    capas = []

    def capa(n, anillo, mat, tinte=(1, 1, 1), rumbo=(1.0, 0.0), grupo=-1, **k):
        capas.append(SimpleNamespace(n=n, anillo=anillo, mat=mat, tinte=tinte, rumbo=rumbo, grupo=grupo, **k))
    capa('solar', [(-72.2, 38), (-47.4, 38), (-47.4, 66), (-55, 71.5), (-60, 71.5), (-69.8, 65), (-72.2, 60)], 'mp_tierra', (.86, .80, .72))
    capa('parking_norte', [(-12, 18), (20, 18), (20, 40), (-12, 47)], 'mp_asfalto_viejo')
    capa('aparcamiento', [(-72, -12), (-46.6, -12), (-46.6, 37.9), (-72, 37.9)], 'mp_asfalto_viejo', (.96, .95, .93))
    capa('acera_este', [(-35.6, -12), (-31, -12), (-31, 47), (-35.9, 47)], 'mp_panot', rumbo=(0, 1))
    capa('acera_oeste', [(-46.6, -12), (-41.4, -12), (-41.4, 66), (-47.4, 66), (-47.4, 38), (-46.6, 38)], 'mp_panot', rumbo=(0, 1))
    capa('acera_solar', [(-41.4, 60), (-47.4, 65.9), (-55, 71.4), (-60, 71.4), (-69.8, 64.9), (-72.2, 59.9), (-72.2, 38), (-94, 38), (-94, 60), (-60, 77), (-41.4, 77)], 'mp_panot', rumbo=(1, 0))
    capa('paseo', [(-84, 62)] + [p for p in fuera[::-1] if -84 < p[0] and p[1] > 46.9] + [(-31, 46.9), (-31, 51.9), (-23.4, 51.9)] + [(-23.4, 62)] + t_in
         + [(-51.4, 102.3), (-51.5, 113.5)] + [p for p in mar if p[1] < 124] + [(-37.2, 131.8), (-45, 132.8), (-57.4, 134.3), (-57.4, 172), (-84, 172)], 'alb_losa', LOSA, rumbo=(0.0, 1.0))
    capa('paseo_sur', [p for p in mar if p[1] >= 123.5] + [p for p in tierra[::-1] if p[0] > -37.3], 'alb_losa', LOSA, rumbo=(1.0, .06))
    capa('paseo_norte', n_a + n_b[::-1], 'alb_losa', LOSA, rumbo=(.96, -.28))
    capa('mediana', [(-58.1, 80.3), (-56.7, 80.3), (-56.7, 117.2), (-58.1, 117.2)], 'mp_tierra', (.80, .70, .56))
    # las tablas van atravesadas y rectas: el paseo se parte en paños, cada uno con su rumbo, que se encuentran en una junta a inglete (siguiendo la curva, cada tabla salía quebrada)
    panos = _panos(tar)
    for i, j, ru in panos:
        capa('tarima', t_in[i:j + 1] + t_out[i:j + 1][::-1], 'mp_tarima', rumbo=ru, grupo=TAR)
    for L in ([(-52.4, 97.4), (-47.55, 97.4), (-47.55, 100.45), (-52.4, 102.3)], [(-45.7, 75.9), (-42.3, 75.9), (-42.3, 79.85), (-45.7, 79.85)]):       # los rellanos siguen las tablas del paño que tienen al lado
        m_ = np.mean(L, 0)
        k = min(range(len(tar)), key=lambda q: math.dist(tar[q], m_))
        capa('tarima', L, 'mp_tarima', rumbo=next(ru for i, j, ru in panos if i <= k <= j), grupo=TAR)
    capa('passeig', [(-106, -13), (-96.6, -13), (-96.6, 173), (-106, 173)], 'mp_asfalto_viejo', grupo=CAL)
    capa('fondo_saco', [(-97, 135), (-66, 133.4), (-62.9, 136), (-62.9, 140.6), (-66, 142.6), (-97, 143.5)], 'mp_rojo', (.82, .9, .95), rumbo=(1, 0))
    capa('calzada', fuera + dentro_[::-1], 'mp_asfalto_viejo', rumbo=(0, 1), grupo=CAL)
    bordillos = [dict(linea=fuera[:-1], lado=1), dict(linea=dentro_[:-1], lado=-1), dict(linea=[(-96.6, -12), (-96.6, 40.6)], lado=1), dict(linea=[(-96.6, 53.4), (-96.6, 134.8)], lado=1),
                 dict(linea=[(-96.6, 143.7), (-96.6, 172)], lado=1)]
    corten = [[p for p in mar if p[0] > -51.4], n_a if n_a[len(n_a) // 2][0] > n_b[len(n_b) // 2][0] else n_b, [(-58.1, 80.3), (-58.1, 117.2)], [(-56.7, 117.2), (-56.7, 80.3)], t_in[2:-2]]
    return SimpleNamespace(capas=capas, bordillos=bordillos, corten=corten, tarima=tar)


# ------------------------------------------------------------------------------------------------ cotas
@lru_cache(None)
def campos():
    """Las cotas del suelo en la rejilla de cl_roca: T terreno (relleno por dentro de lo tallado), C calzada, s arena (> 0) y a (1 seca … 0 empapada)."""
    R = K.relieve()
    X, Z = R.X, R.Z
    zona = np.full(X.shape, 99.0)
    for e in P.EXACTAS:
        zona = np.minimum(zona, K._linde(e, X, Z)[0])
    # sin las rugosidades del vuelo láser donde se pisa (nunca más de 2 cm)
    liso = K.gauss(R.Y, .55)
    Y = np.where((R.W < .02) & (zona > .6), R.Y + np.clip(liso - R.Y, -.02, .02), R.Y)
    fuera = zona > .06
    Y = Y.ravel()[K.cercano(fuera, X, Z)[1]].reshape(Y.shape)
    for e in P.EXACTAS:                                     # la salida a la cala es un camino de arena: cae en talud a los lados, sin escalón
        if e.get('nombre') == 'salida del bancal a la cala':
            d, h = K._linde(e, X, Z)
            Y = np.where(d < 3.5, np.clip(Y, h - 1.3 * np.maximum(d, 0), h + .60 * np.maximum(d, 0)), Y)
    for e in P.EXACTAS:                                     # donde el suelo llega casi a ras de una pieza, a ras del todo
        d, h = K._linde(e, X, Z)
        Y = Y + (h - Y) * (1 - sm(.1, 1.5, d)) * (1 - sm(.14, .30, np.abs(h - Y)))
    pl = planta()
    cal = np.zeros(X.shape, bool)
    for c in pl.capas:
        if c.grupo == CAL:
            cal |= P.dentro(c.anillo, X, Z)
    dc = np.where(cal, -K.cercano(~cal, X, Z)[0], K.cercano(cal, X, Z)[0])

    def cara(m):                                            # el escalón del bordillo viene difuminado del vuelo: cada lado, desde un metro más allá
        q = Y.ravel()[K.cercano(m, X, Z)[1]].reshape(Y.shape)
        q = np.where(np.abs(dc) < 1.6, K.gauss(q, .6), q)
        k = sm(.9, 1.6, np.abs(dc))
        return q * (1 - k) + Y * k
    C = cara(dc < -.9)
    T = np.where(dc < 2.2, cara(dc > .9), Y)
    # arena
    pend = np.hypot(*np.gradient(K.gauss(R.S, 1.0), K.G))
    s = np.minimum((3.95 + .45 * ruido(X, Z, 5.0, 501) + .25 * ruido(X, Z, 1.9, 502) - T) * 1.1, (.40 - pend) * 5)
    s = np.minimum(s, (X + 24 + 4 * ruido(X, Z, 6.0, 503)) * .25)
    s = np.where(T < .6, 1.5, s)
    s = np.where((R.banco < 2.6) & (T < 2.3) & (zona > -.1), np.maximum(s, .8), s)      # lo que se amontona contra la repisa y el paso es arena, no tierra
    s = K.gauss(s, .7)
    s = s + np.clip(np.hypot(*np.gradient(s, K.G)), .05, 1.2) * (.42 * ruido(X, Z, 1.5, 506) + .22 * ruido(X, Z, .62, 507)) * sm(.02, .25, np.abs(R.banco))
    hum = T + .55 * (R.banco < 1.2) + .10 * ruido(X, Z, 7.0, 504) + .05 * ruido(X, Z, 2.2, 505)
    a = np.interp(hum, [.18, .42, .62, .85, 1.25, 1.55], [0, .12, .38, .5, .62, 1.0])
    return SimpleNamespace(T=T, C=C, s=s, a=a, dc=dc, R=R, pend=pend, zona=zona, Q=np.where(zona < 0, R.S, T))


def _hoyos():
    """Pisadas que se ven de verdad en la malla: al pie de las escaleras y en los caminos hacia la orilla."""
    az = np.random.default_rng(12)
    H = []
    for (x0, z0), (x1, z1), n, w in (((-12, 94), (6, 88), 90, 1.7), ((6, 107), (20, 101), 90, 1.8), ((46, 151.5), (55, 150.5), 50, 1.3), ((20, 101), (62, 92), 70, 1.6), ((60, 76), (50, 84), 40, 1.5)):
        t = az.random(n)
        u = np.array([x1 - x0, z1 - z0]) / math.hypot(x1 - x0, z1 - z0)
        g = az.normal(0, w * .55, n)
        H.append(np.stack([x0 + (x1 - x0) * t - u[1] * g, z0 + (z1 - z0) * t + u[0] * g, az.uniform(.13, .20, n), az.uniform(.025, .055, n)], 1))
    return np.concatenate(H)


HOYOS = _hoyos()
RODADAS = [[(28, 44), (24, 62), (22, 80), (25, 96), (33, 110)], [(30.4, 44), (26.4, 62), (24.4, 80), (27.4, 96), (35.4, 110)], [(40, 48), (37, 64), (36, 82), (38, 100), (43, 116)], [(42.4, 48), (39.4, 64), (38.4, 82), (40.4, 100), (45.4, 116)]]   # cordones que deja el rastrillo


def _arena(x, z, s, y):
    """Lo que la arena se aparta de la cota: ondas, hoyos de pisadas y cordones del rastrillo."""
    seca = sm(.9, 1.5, y) * sm(.2, 1.2, s)
    o = .020 * ruido(x, z, 4.2, 511) + .012 * ruido(x, z, 1.5, 512)
    o = o + .014 * ruido(x + .6 * z, (z - .3 * x) * 3, 2.6, 513)
    for L in RODADAS:
        d = P.a_linea(x, z, L)[0]
        o = o + .030 * np.exp(-(d / .11) ** 2) * (.6 + .4 * ruido(x, z, .8, 514))
    h = np.zeros(np.shape(x))
    m = np.nonzero((x > -14) & (x < 64) & (z > 74) & (z < 154))[0]
    for q in range(0, len(m), 4000):
        i = m[q:q + 4000]
        d = np.hypot(x[i, None] - HOYOS[:, 0], z[i, None] - HOYOS[:, 1]) / HOYOS[:, 2]
        h[i] = (-HOYOS[:, 3] * np.exp(-d ** 2) + HOYOS[:, 3] * .30 * np.exp(-((d - 1.55) / .45) ** 2)).sum(1)
    return (o + np.clip(h, -.07, .03)) * seca


def _hunde(x, z):
    """En la repisa y el paso la hoja va bajo la roca y solo sale donde la arena la tapa: la orilla la dibuja el corte de las dos, no un polígono."""
    return .30 - .302 * sm(.15, .75, K.bil(campos().R.invade, x, z, campos().R))


RELLANOS = [(-45.7, 75.9, -42.3, 79.85, 18.3), (-52.4, 97.4, -47.5, 102.3, 18.3)]      # x0, z0, x1, z1, cota: las tarimas de las dos bocas de escalera, a nivel


@lru_cache(None)
def _tablero():
    """La tarima es obra, no terreno: a lo largo del paseo, cota y caída de lado a lado de un plano que se ajusta a la ladera y cambia despacio."""
    E = np.array(planta().tarima)
    u = np.diff(E, axis=0)
    L = np.hypot(*u.T)
    S = np.concatenate([[0], np.cumsum(L)])
    s = np.arange(0, S[-1] + .01, .25)
    i = np.clip(np.searchsorted(S, s, 'right') - 1, 0, len(L) - 1)
    p = E[i] + u[i] * ((s - S[i]) / L[i])[:, None]
    n = np.stack([-u[i, 1], u[i, 0]], 1) / L[i][:, None]
    o = np.arange(-1.75, 1.76, .25)
    c = campos()
    Y = np.stack([K.bil(c.T, *(p + n * k).T, c.R) for k in o], 1)
    a, q = np.median(Y, 1), (Y * o).sum(1) / (o ** 2).sum()
    suave = lambda v, r: np.convolve(np.pad(v, 40, 'edge'), (lambda g: g / g.sum())(np.exp(-.5 * (np.arange(-40, 41) * .25 / r) ** 2)), 'valid')      # noqa: E731
    return S, s, suave(a, 2.2), np.clip(suave(q, 2.6), -.03, .03)


def tablero(x, z):
    """Cota de la tarima en cada punto."""
    S, s, a, q = _tablero()
    E = np.array(planta().tarima)
    d, n, t = P.a_linea(x, z, [tuple(e) for e in E])
    dd = E[n + 1] - E[n]
    L = np.hypot(*dd.T)
    l = S[n] + t * L
    w = (dd[:, 0] * (z - E[n, 1]) - dd[:, 1] * (x - E[n, 0])) / L
    y = np.interp(l, s, a) + np.interp(l, s, q) * np.clip(w, -2.4, 2.4)
    for x0, z0, x1, z1, h in RELLANOS:                      # llega a nivel a los rellanos de las escaleras
        f = np.hypot(np.maximum(0, np.maximum(x0 - x, x - x1)), np.maximum(0, np.maximum(z0 - z, z - z1)))
        y = h + (y - h) * sm(.05, 3.2, f)
    return y


def cota_de(grupo, x, z):
    """Cota de cada vértice según su grupo."""
    c = campos()
    R = c.R
    y = K.bil(c.T, x, z, R)
    s = K.bil(c.s, x, z, R)
    y = np.where(grupo == -1, y + _arena(x, z, s, y) * (K.bil(R.W, x, z, R) < .05), y)
    m = grupo == CAL
    y[m] = K.bil(c.C, x[m], z[m], R)
    m = grupo == TAR
    if m.any():
        y[m] = tablero(x[m], z[m])
    for k, e in enumerate(P.EXACTAS):
        if e['tipo'] in ('senda', 'bancal', 'repisa', 'paso'):      # en el borde mismo de una pieza, a ras de ella: sin rendijas de dos dedos
            d, h = K._linde(e, x, z)
            m = (grupo == -1) & (np.abs(d) < .04) & (np.abs(h - y) < (.5 if e.get('nombre') == 'salida del bancal a la cala' else .14))
            y[m] = h[m] - (_hunde(x[m], z[m]) if e['tipo'] in ('repisa', 'paso') else 0)
        m = grupo == k
        if m.any():
            y[m] = P._exacta(e, x[m], z[m])[1]
            if e['tipo'] in ('interior', 'puerta'):
                y[m] -= .03 * (x[m] > -30.99) if e['tipo'] == 'puerta' else .03
            elif e['tipo'] in ('repisa', 'paso'):
                y[m] -= _hunde(x[m], z[m])
    return y


def grupo_en(x, z):
    """Pieza de EXACTAS que manda en cada punto (la última que lo contiene; las escaleras mandan sobre las sendas que desembocan en ellas)."""
    g = np.full(np.shape(x), -1)
    for k in sorted(range(len(P.EXACTAS)), key=lambda k: {7: 9.5, 5: 3.5}.get(k, k)):
        a, d, c, f = P._CAJAS[k]
        m = (x >= a) & (x <= c) & (z >= d) & (z <= f)
        i = np.nonzero(m)[0]
        g[i[P._exacta(P.EXACTAS[k], x[i], z[i])[0]]] = k
    return g


# ------------------------------------------------------------------------------------------------ la hoja
def _segmentos(P_, cerrado, paso):
    Q = list(P_) + ([P_[0]] if cerrado else [])
    out = []
    for a, c in zip(Q, Q[1:]):
        L = math.dist(a, c)
        if L < 1e-4:
            continue
        n = max(1, math.ceil(L / paso - .05))
        q = np.linspace(a, c, n + 1)
        out += [(*q[i], *q[i + 1]) for i in range(n)]
    return out


def _isolinea(F, X, Z, nivel=0.0):
    """Segmentos de la curva de nivel (marcha por cuadrados)."""
    A, B_, C, D_ = F[:-1, :-1] - nivel, F[:-1, 1:] - nivel, F[1:, 1:] - nivel, F[1:, :-1] - nivel
    out = []
    j, i = np.nonzero((np.sign(A) != np.sign(B_)) | (np.sign(B_) != np.sign(C)) | (np.sign(C) != np.sign(D_)))
    for j_, i_ in zip(j, i):
        v = (A[j_, i_], B_[j_, i_], C[j_, i_], D_[j_, i_])
        q = ((X[j_, i_], Z[j_, i_]), (X[j_, i_ + 1], Z[j_, i_ + 1]), (X[j_ + 1, i_ + 1], Z[j_ + 1, i_ + 1]), (X[j_ + 1, i_], Z[j_ + 1, i_]))
        p = []
        for k in range(4):
            a, c = v[k], v[(k + 1) % 4]
            if (a > 0) != (c > 0):
                t = a / (a - c)
                p.append((q[k][0] + (q[(k + 1) % 4][0] - q[k][0]) * t, q[k][1] + (q[(k + 1) % 4][1] - q[k][1]) * t))
        for k in range(0, len(p) - 1, 2):
            out.append((*p[k], *p[k + 1]))
    return out


def _malla_puntos(f, tol, grande, chico):
    """Puntos de un árbol de cuadrados que se parte donde la cota no es plana. tol, grande y chico: funciones de (x, z)."""
    out = []
    L = 4.0
    x, z = np.meshgrid(np.arange(X0, X1 - .01, L), np.arange(Z0, Z1 - .01, L))
    x, z = x.ravel(), z.ravel()
    while len(x):
        e = np.zeros(len(x))
        q = {(a, c): f(x + a * L, z + c * L) for a in (0, .25, .5, .75, 1) for c in (0, .25, .5, .75, 1)}
        for (a, c), v in q.items():
            e = np.maximum(e, np.abs(v - ((q[0, 0] * (1 - a) + q[1, 0] * a) * (1 - c) + (q[0, 1] * (1 - a) + q[1, 1] * a) * c)))
        mx, mz = x + L / 2, z + L / 2
        parte = ((e > tol(mx, mz)) | (L > grande(mx, mz) * 1.01)) & (L / 2 > chico(mx, mz) * .99)
        h = ~parte
        for a, c in ((0, 0), (1, 0), (0, 1), (1, 1), (.5, .5)):
            out.append(np.stack([x[h] + a * L, z[h] + c * L], 1))
        x, z = x[parte], z[parte]
        L /= 2
        x, z = np.concatenate([x, x + L, x, x + L]), np.concatenate([z, z, z + L, z + L])
    Q = np.concatenate(out)
    return np.unique(np.round(Q, 4), axis=0)


@lru_cache(None)
def hoja():
    """La triangulación y sus cotas: V vértices (uno por punto y grupo), T triángulos hacia arriba, g grupo, m capa (−1 tierra, −2 arena) y los pares de borde."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    c, pl = campos(), planta()
    R = c.R
    seg = []
    for q in pl.capas:
        seg += _segmentos(q.anillo, True, 1.0 if q.n not in ('parking_norte', 'paseo_norte', 'passeig') else 2.0)
    for e in P.EXACTAS:
        seg += _segmentos(contorno(e), True, .6)
        if e['tipo'] == 'escalera':
            for t in tramos(e):
                for a, d in ((t.iz[0], t.de[0]), (t.iz[1], t.de[1])):
                    seg += _segmentos([a, d], False, .9)
    for s in SOLERAS:
        seg += _segmentos(s, True, 2.0)
    for L in RODADAS:
        for w in (-.16, 0, .16):
            seg += _segmentos(b.desplaza(curva(L, 1.0), w), False, 1.0)
    iso = _isolinea(c.s[::2, ::2], R.X[::2, ::2], R.Z[::2, ::2])
    seg += [q for q in iso if X0 < min(q[0], q[2]) and max(q[0], q[2]) < X1 and Z0 < min(q[1], q[3]) and max(q[1], q[3]) < Z1]
    seg = np.array(seg, float)
    # recorte al rectángulo
    lo, hi = np.array([X0, Z0]), np.array([X1, Z1])
    p0, p1 = seg[:, :2], seg[:, 2:]
    t0, t1 = np.zeros(len(seg)), np.ones(len(seg))
    d = p1 - p0
    for k in (0, 1):
        for lim, sg in ((lo[k], 1), (hi[k], -1)):
            den = d[:, k] * sg
            num = (lim - p0[:, k]) * sg
            with np.errstate(divide='ignore', invalid='ignore'):
                r = np.where(den != 0, num / den, np.where(num > 0, np.inf, -np.inf))
            t0 = np.where(den > 0, np.maximum(t0, r), t0)
            t1 = np.where(den < 0, np.minimum(t1, r), t1)
            t1 = np.where((den == 0) & (num > 0), -1, t1)
    ok = t1 - t0 > 1e-6
    seg = np.concatenate([p0 + d * t0[:, None], p0 + d * t1[:, None]], 1)[ok]
    seg = seg[np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1]) > .004]
    # el borde del rectángulo: 50 cm donde hay relieve, 2 m en llano
    bor = []
    for a, d_ in (((X0, Z0), (X1, Z0)), ((X1, Z0), (X1, Z1)), ((X1, Z1), (X0, Z1)), ((X0, Z1), (X0, Z0))):
        q = np.linspace(a, d_, int(round(math.dist(a, d_) * 2)) + 1)
        y = K.bil(c.T, q[:, 0], q[:, 1], R)
        i = 0
        while i < len(q) - 1:
            n = next((n for n in (4, 3, 2) if i + n < len(q) and np.abs(y[i:i + n + 1] - np.linspace(y[i], y[i + n], n + 1)).max() < .03), 1)
            bor.append((*q[i], *q[i + n]))
            i += n
    # puntos sueltos
    zona_ = lambda x, z: K.bil(c.zona, x, z, R)                                                                   # noqa: E731
    cota = lambda x, z: K.bil(c.Q, x, z, R) + (zona_(x, z) > 0) * _arena(x, z, K.bil(c.s, x, z, R), K.bil(c.T, x, z, R)) * .6          # noqa: E731
    lee = lambda A: (lambda x, z: K.bil(A, x, z, R))                                                              # noqa: E731
    da, pend, W = lee(R.da), lee(c.pend), lee(R.W)
    Gs = np.where(c.s > 0, 1.0, 0.0)
    cuerda = np.minimum.reduce([np.hypot(R.X[::2, ::2] - h[0], R.Z[::2, ::2] - h[1]) for h in HOYOS])
    cuerda = np.repeat(np.repeat(cuerda, 2, 0), 2, 1)[:R.X.shape[0], :R.X.shape[1]]
    arena_, hoyo = lee(Gs), lee(cuerda)
    junto = lee(np.where((R.da < 1.5) & (R.banco < 2.6), 1.0, -1.0))         # alrededor de la repisa y del paso, y donde la arena entra en la roca
    cota_ = cota
    cota = lambda x, z: cota_(x, z) + .9 * K.bil(R.invade, x, z, R)                                                # noqa: E731
    tol = lambda x, z: np.where((np.abs(zona_(x, z)) < .7) & (junto(x, z) < 0), 9.0, np.where(hoyo(x, z) < .4, .014, np.where(da(x, z) < 1, .022, np.where(da(x, z) < 12, .075, .18))))      # noqa: E731
    grande = lambda x, z: np.where((arena_(x, z) > .5) & (da(x, z) < 2) & (zona_(x, z) > 0), 1.0, np.where(da(x, z) < 2, 2.0, 4.0))       # noqa: E731
    chico = lambda x, z: np.where(hoyo(x, z) < .7, .25, np.where(junto(x, z) > 0, .5, np.where(W(x, z) > .8, 1.0, np.where(da(x, z) < 15, .5, 1.0))))       # noqa: E731
    pts = _malla_puntos(cota, tol, grande, chico)
    # lejos de las líneas
    marca = np.zeros(R.X.shape, bool)
    todo = np.concatenate([seg, np.array(bor)])
    for t in np.linspace(0, 1, 9):
        q = todo[:, :2] * (1 - t) + todo[:, 2:] * t
        marca[np.clip(np.round((q[:, 1] - R.z0) / K.G).astype(int), 0, marca.shape[0] - 1), np.clip(np.round((q[:, 0] - R.x0) / K.G).astype(int), 0, marca.shape[1] - 1)] = True
    lin = K.cercano(marca, R.X, R.Z)[0]
    pts = pts[K.bil(lin, pts[:, 0], pts[:, 1], R) > np.where(hoyo(pts[:, 0], pts[:, 1]) < .7, .12, .24)]
    pts = pts[(pts[:, 0] > X0 + .2) & (pts[:, 0] < X1 - .2) & (pts[:, 1] > Z0 + .2) & (pts[:, 1] < Z1 - .2)]
    ed = [(2 * i, 2 * i + 1) for i in range(len(todo))]
    A = np.concatenate([todo.reshape(-1, 2), pts])
    cx, cz = 2.0, 80.0
    V, _, F, _, _, _ = delaunay_2d_cdt([Vector((x - cx, z - cz)) for x, z in A.tolist()], ed, [], 0, 5e-4, False)
    Q = np.array([(v.x + cx, v.y + cz) for v in V])
    F = np.array([tuple(f) for f in F], int)
    e1, e2 = Q[F[:, 1]] - Q[F[:, 0]], Q[F[:, 2]] - Q[F[:, 0]]
    ar = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    F, ar = F[np.abs(ar) > 1e-6], ar[np.abs(ar) > 1e-6]
    F[ar > 0] = F[ar > 0][:, ::-1]                                          # cara hacia arriba
    m = Q[F].mean(1)
    capa, g = np.full(len(F), -1), np.full(len(F), -1)
    capa[K.bil(c.s, m[:, 0], m[:, 1], R) > 0] = -2
    for k, q in enumerate(pl.capas):
        d_ = P.dentro(q.anillo, m[:, 0], m[:, 1])
        capa[d_], g[d_] = k, q.grupo
    z_ = grupo_en(m[:, 0], m[:, 1])
    g = np.where(z_ >= 0, z_, g)
    vid, inv = np.unique(np.stack([F.ravel(), np.repeat(g, 3)], 1), axis=0, return_inverse=True)
    T = inv.reshape(-1, 3)
    x, z = Q[vid[:, 0]].T
    y = cota_de(vid[:, 1], x, z)
    rocoso = np.isin(vid[:, 1], [-1] + [k for k, e in enumerate(P.EXACTAS) if e['tipo'] in ('repisa', 'paso')])     # un escalón de un dedo entre arena y roca se ve como una raya negra: a la misma cota
    hi, lo = np.full(len(Q), -np.inf), np.full(len(Q), np.inf)
    np.maximum.at(hi, vid[rocoso, 0], y[rocoso])
    np.minimum.at(lo, vid[rocoso, 0], y[rocoso])
    junta = rocoso & (hi[vid[:, 0]] - lo[vid[:, 0]] < .03)
    y[junta] = (hi[vid[junta, 0]] + lo[vid[junta, 0]]) / 2
    return SimpleNamespace(V=np.stack([x, y, z], 1), T=T, g=g, capa=capa, vid=vid, centro=m)


def _borde():
    h = hoja()
    V = h.V
    e = .002
    m = (np.abs(V[:, 0] - X0) < e) | (np.abs(V[:, 0] - X1) < e) | (np.abs(V[:, 2] - Z0) < e) | (np.abs(V[:, 2] - Z1) < e)
    q = {}
    for x, y, z in V[m].tolist():
        k = (round(x, 3), round(z, 3))
        q[k] = max(q.get(k, -99), y)
    s = (X1 - X0, Z1 - Z0)

    def rec(k):
        x, z = k
        return (x - X0) if abs(z - Z0) < e else s[0] + z - Z0 if abs(x - X1) < e else s[0] + s[1] + X1 - x if abs(z - Z1) < e else 2 * s[0] + s[1] + Z1 - z
    return [(k[0], q[k], k[1]) for k in sorted(q, key=rec)]


def __getattr__(n):                                         # BORDE se calcula la primera vez que alguien lo pide
    if n == 'BORDE':
        globals()['BORDE'] = _borde()
        return globals()['BORDE']
    raise AttributeError(n)


# ------------------------------------------------------------------------------------------------ paramentos y escaleras
def _suelto(pts, caras, uv, col=None):
    """Cuadros sueltos → arrays para _pinta."""
    T = [t for q in caras for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
    return np.array(pts, float), T, np.array(uv, float), np.array(col, float)


class Cuadros:
    """Junta cuadros de un material, cada uno con sus cuatro esquinas, y los saca de una vez por celdas."""

    def __init__(self, mat, modo='vc', choca=None):
        self.mat, self.modo, self.choca, self.p, self.u, self.c, self.n = mat, modo, choca, [], [], [], []

    def mas(self, q, uv, col):
        self.p.append(q)
        self.u.append(uv)
        self.c.append(col if hasattr(col[0], '__len__') else [col] * 4)

    def saca(self, B):
        if not self.p:
            return
        p, n = np.array(self.p, float), len(self.p)
        T = (np.arange(n)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])).reshape(-1, 3)
        _pinta(B, self.mat, p.reshape(-1, 3), T, np.array(self.u, float).reshape(-1, 2), np.array(self.c, float).reshape(-1, 4), self.modo, False)
        if self.choca:
            b.col_tris(B, p.reshape(-1, 3).tolist(), T.tolist(), self.choca)


def _paramentos(B, ctx, h):
    """Donde dos grupos de cota se tocan a distinta altura: muro de mampostería, con albardilla si se ve su coronación."""
    muro, tapa, roca = Cuadros('mp_piedra', 'vc', 'stone'), Cuadros('mp_hormigon', 'vc'), Cuadros('mp_conglomerado', 'vc', 'stone')
    pretil, arena = Cuadros('mp_hormigon', 'vc', 'concrete'), Cuadros('mp_arena', 'vc')
    oculto, cabos = ([], []), {}
    salida = [k for k, e in enumerate(P.EXACTAS) if e.get('nombre') == 'salida del bancal a la cala']
    obra = lambda *t_: [A_RAS.get(i, p['poligono']) for i, p in enumerate(P.PIEZAS) if p['tipo'] in t_]      # noqa: E731
    ajenos = obra('muro de contención', 'muro de bancal', 'parterre', 'tapia', 'murete')      # ya tienen su muro y su albardilla en cl_tapias
    pisa = campos().R.pisa.astype(float)
    lados = {}
    frontera = np.nonzero(h.g[:, None] >= -1)[0]
    vd = h.vid
    lista = h.T.tolist()
    gr = h.g.tolist()
    pid = vd[:, 0].tolist()
    for t in frontera.tolist():
        f = lista[t]
        for i in range(3):
            a, c = f[i], f[(i + 1) % 3]
            k = (pid[a], pid[c]) if pid[a] < pid[c] else (pid[c], pid[a])
            lados.setdefault(k, []).append((a, c, gr[t], f[(i + 2) % 3]))
    V = h.V
    tipo = lambda k: 'terreno' if k == -1 else 'calzada' if k == CAL else 'tarima' if k == TAR else P.EXACTAS[k]['tipo']      # noqa: E731
    canto = Cuadros('mp_madera', 'vc')
    bocas = obra('techo') + [[(x + i * a_ / 2, z + j * c_ / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, z, a_, c_, _ in MACHONES]     # debajo de un arco, el muro ya tiene su jamba: sin albardilla
    de_obra = obra('muro de contención', 'muro de bancal', 'parterre')
    lejos = lambda A_, x, z: min(float(K.a_poligono(a_, np.array([x]), np.array([z]))[0]) for a_ in A_)      # noqa: E731
    for L in lados.values():
        if len(L) != 2 or L[0][2] == L[1][2]:
            continue
        (a, c, g1, o1), (c2, a2, g2, o2) = L
        if {tipo(g1), tipo(g2)} <= {'terreno', 'calzada'}:
            continue
        d = V[[a, c], 1] - V[[a2, c2], 1]
        if np.abs(d).max() < .006:
            continue
        if TAR in (g1, g2) and np.abs(d).max() < .30:       # el canto de la tarima: una tabla de testa
            hi = g1 == TAR if d.mean() > 0 else g2 == TAR
            A, C, lo = V[a], V[c], np.minimum(V[[a, c], 1], V[[a2, c2], 1]) - .05
            ar = np.maximum(V[[a, c], 1], V[[a2, c2], 1])
            o = V[o1 if g1 != TAR else o2] if hi else V[o1 if g1 == TAR else o2]
            n = np.array([C[2] - A[2], A[0] - C[0]])
            n = n / max(np.hypot(*n), 1e-9)
            n = n if n @ (o[[0, 2]] - A[[0, 2]]) > 0 else -n     # mira hacia el lado bajo
            l = math.dist(A[[0, 2]], C[[0, 2]])
            _mas(canto, [(A[0], lo[0], A[2]), (A[0], ar[0], A[2]), (C[0], ar[1], C[2]), (C[0], lo[1], C[2])], [(0, 0), (0, ar[0] - lo[0]), (l, ar[1] - lo[1]), (l, 0)], (.50, .42, .34, 1), (n[0], 0, n[1]))
            continue
        if d.mean() < 0:
            (a, c, g1, o1), (c2, a2, g2, o2) = (c2, a2, g2, o2), (a, c, g1, o1)
        A, C, A2, C2 = V[a], V[c], V[a2], V[c2]
        t1, t2 = tipo(g1), tipo(g2)
        hondo = .36 if t2 == 'escalera' else .05 if t2 != 'terreno' else .30
        ya, yc = max(A[1], A2[1]), max(C[1], C2[1])
        u = np.array([C[0] - A[0], C[2] - A[2]])
        u /= max(np.hypot(*u), 1e-9)
        g_ = round(math.atan2(u[1], u[0]) / (math.pi / 4)) * (math.pi / 4)      # el despliegue, por octavos: en un codo suave la piedra sigue sin corte
        ua, uc = (Q[0] * math.cos(g_) + Q[2] * math.sin(g_) for Q in (A, C))
        tono = .86 + .14 * ruido((A[0] + C[0]) / 2, (A[2] + C[2]) / 2, 2.3, 521)
        cuadro = [(A[0], min(A[1], A2[1]) - hondo, A[2]), (A[0], ya, A[2]), (C[0], yc, C[2]), (C[0], min(C[1], C2[1]) - hondo, C[2])]
        uv = [(ua, -cuadro[0][1]), (ua, -ya), (uc, -yc), (uc, -cuadro[3][1])]
        q = roca if 'repisa' in (t1, t2) or 'paso' in (t1, t2) else arena if {g1, g2} & set(salida) and {t1, t2} & {'terreno'} and np.abs(d).max() < .5 else muro
        col = [(tono * .72, tono * .70, tono * .66, 1), (tono, tono * .98, tono * .94, 1), (tono, tono * .98, tono * .94, 1), (tono * .72, tono * .70, tono * .66, 1)]
        n = np.array([u[1], -u[0]])                         # hacia el lado alto
        n = n if n @ (V[o1][[0, 2]] - A[[0, 2]]) > 0 else -n
        if q is muro and all(-.5 < lejos(de_obra, *p_) < .045 for p_ in (A[[0, 2]], C[[0, 2]], (A[[0, 2]] + C[[0, 2]]) / 2)):       # la cara de una pieza de obra ya baja hasta aquí: el muro del terreno, detrás, solo choca
            k_ = len(oculto[0])
            oculto[0].extend(cuadro)
            oculto[1].extend([(k_, k_ + 1, k_ + 2), (k_, k_ + 2, k_ + 3)])
            continue
        _mas(q, cuadro, uv, col, (-n[0], 0, -n[1]))
        cuna = lejos(ajenos, *((A[[0, 2]] + C[[0, 2]]) / 2))     # lo que queda libre hasta la pieza de obra de al lado: la albardilla lo cubre entero y se mete un dedo por debajo
        if (q is muro and g1 == -1 and t2 in ('escalera', 'senda', 'bancal') and np.abs(d).mean() > (.12 if t2 == 'escalera' else .45) and cuna > .03 and abs(ya - yc) < .8 * math.dist(A[[0, 2]], C[[0, 2]])
                and lejos(bocas, *((A[[0, 2]] + C[[0, 2]]) / 2)) > .02):       # albardilla: 24 cm hacia dentro, 3 de vuelo
            m_ = (A[[0, 2]] + C[[0, 2]]) / 2 + n * .5
            alto = np.abs(d).min() > 2.0 and K.bil(pisa, m_[:1], m_[1:], campos().R)[0] > .5      # desde la acera no se ve venir la caída: pretil bajo
            w0, w1, e = -n * .035, n * min(.24, cuna + .02), .22 if alto else .065
            p = lambda Q, w, y: (Q[0] + w[0], y, Q[2] + w[1])                                       # noqa: E731
            cl = (.98, .95, .88, 1)
            caras = ([p(A, w0, ya + e), p(C, w0, yc + e), p(C, w1, yc + e), p(A, w1, ya + e)], [p(A, w0, ya - .02), p(C, w0, yc - .02), p(C, w0, yc + e), p(A, w0, ya + e)],
                     [p(A, w1, ya + e), p(C, w1, yc + e), p(C, w1, yc - .3), p(A, w1, ya - .3)])
            destino = pretil if alto else tapa
            for Q, o_, y in ((A, C, ya), (C, A, yc)):
                cabos.setdefault((round(Q[0], 3), round(Q[2], 3)), []).append((destino, [p(Q, w0, y - .02), p(Q, w0, y + e), p(Q, w1, y + e), p(Q, w1, y - .3)], e, (Q[0] - o_[0], 0, Q[2] - o_[2]), cl))
            for k, f in enumerate(caras):
                f2 = np.array(f)
                no = np.cross(f2[1] - f2[0], f2[2] - f2[0])
                mira = (0, 1, 0) if k == 0 else (-n[0], 0, -n[1]) if k == 1 else (n[0], 0, n[1])
                v0 = (0, .275) if k == 0 else (.3, .32 + e) if k == 1 else (.5, .8 + e)
                uvs = [(ua, v0[0]), (uc, v0[0]), (uc, v0[1]), (ua, v0[1])]
                if no @ np.array(mira) < 0:
                    f, uvs = f[::-1], uvs[::-1]
                destino.mas(f, uvs, cl)
    for L in cabos.values():                                # donde la albardilla empieza o acaba, su testa: si no, se ve hueca
        if len(L) == 1:
            destino, q, e, mira, cl = L[0]
            _mas(destino, q, [(0, .3), (0, .32 + e), (.27, .32 + e), (.27, 0)], cl, mira)
    for q in (muro, tapa, pretil, roca, arena, canto):
        q.saca(B)
    if oculto[1]:
        b.col_tris(B, *oculto, 'stone')


def _escaleras(B, ctx):
    """Peldaños a la vista; se sube por una rampa a la cota exacta de cl_plano, que es la línea de sus cantos."""
    piedra, cemento, tabica = Cuadros('mp_piedra'), Cuadros('mp_enfoscado'), Cuadros('mp_piedra')
    for k, e in enumerate(P.EXACTAS):
        if e['tipo'] != 'escalera':
            continue
        sirenes = True                                     # todas con el mamperlán claro: sin él, bajando no se veía dónde acaba cada peldaño
        az = b.azar('escalera', k)
        for t in tramos(e):
            alto = abs(t.c0 - t.c1)
            s = alto / t.largo
            tendida = s < .32
            cae = .035 if tendida else 0.0                 # las huellas largas vierten un poco
            n = max(2, round(alto * (1 - cae / s) / .168))
            r = alto * (1 - cae / s) / n
            L = t.largo / n
            sube, baja = (r / 2, r / 2) if tendida else (0.0, r)
            iz, de = np.array(t.iz), np.array(t.de)
            cota = lambda q: t.c0 + (t.c1 - t.c0) * q      # noqa: E731
            nw = 4
            ancho = math.dist(iz[0], de[0])
            filo = [[0.0] * (nw + 1)]
            for i in range(n):                             # lo que cada canto se aparta de la recta, en metros a lo largo
                j_ = .012 if sirenes else .03
                filo.append([az.uniform(-j_, j_) for _ in range(nw + 1)] if i < n - 1 else [0.0] * (nw + 1))
            bande = .085 if sirenes else .0

            def punto(q, w, extra=0.0):
                q = q + extra / t.largo
                a = iz[0] + (iz[1] - iz[0]) * q
                c = de[0] + (de[1] - de[0]) * q
                return a + (c - a) * w
            o, ab = punto(0, 0) - punto(.1 / t.largo, 0), (.72, .70, .66, 1)      # la tabica de arriba del todo, 5 mm por detrás por si el tramo anterior ya trae la suya
            a0, a1, h0, h1 = punto(0, 0, -.005), punto(0, 1, -.005), t.c0 - baja - .05, t.c0 - .002
            _mas(tabica, [(a0[0], h1, a0[1]), (a1[0], h1, a1[1]), (a1[0], h0, a1[1]), (a0[0], h0, a0[1])], [(0, 0), (ancho, 0), (ancho, h1 - h0), (0, h1 - h0)], ab, (-o[0], 0, -o[1]))
            for i in range(n):
                q0, q1 = i / n, (i + 1) / n
                h0, h1 = cota(q0) - baja, cota(q1) + sube
                hs = cota((i + 2) / n) if i + 1 < n else None
                des = az.gauss(0, .004)
                tono = .84 + az.random() * .16
                giro = az.random() * 7
                for j in range(nw):
                    w0, w1 = j / nw, (j + 1) / nw
                    a0, a1 = punto(q0, w0, filo[i][j]), punto(q0, w1, filo[i][j + 1])
                    c0, c1 = punto(q1, w0, filo[i + 1][j] - bande), punto(q1, w1, filo[i + 1][j + 1] - bande)
                    f0, f1 = punto(q1, w0, filo[i + 1][j]), punto(q1, w1, filo[i + 1][j + 1])
                    hb = h1 + cae * bande
                    u = lambda p: (p[0] + giro, p[1] - giro * .6)                                     # noqa: E731
                    atras = (tono * .78, tono * .76, tono * .72, 1)
                    fr = (tono, tono * .98, tono * .95, 1)
                    _mas(piedra, [(a0[0], h0, a0[1]), (a1[0], h0, a1[1]), (c1[0], hb, c1[1]), (c0[0], hb, c0[1])], [u(a0), u(a1), u(c1), u(c0)], [atras, atras, fr, fr], (0, 1, 0))
                    bajo = cota(q1) - baja - .02 if i + 1 < n else cota(1.0) - .04
                    fuera = f0 - c0 if bande else punto(q1, w0, .1) - punto(q1, w0)
                    mira = (fuera[0], 0, fuera[1])
                    if sirenes:
                        g = .54 + .15 * az.random()
                        cl = (g, g * .965, g * .89, 1)
                        ww0, ww1 = w0 * ancho + giro, w1 * ancho + giro
                        _mas(cemento, [(c0[0], hb, c0[1]), (c1[0], hb, c1[1]), (f1[0], h1, f1[1]), (f0[0], h1, f0[1])], [(ww0, 0), (ww1, 0), (ww1, bande), (ww0, bande)], cl, (0, 1, 0))
                        hm = h1 - .065
                        _mas(cemento, [(f0[0], h1, f0[1]), (f1[0], h1, f1[1]), (f1[0], hm, f1[1]), (f0[0], hm, f0[1])], [(ww0, .2), (ww1, .2), (ww1, .265), (ww0, .265)], cl, mira)
                        _mas(tabica, [(f0[0], hm, f0[1]), (f1[0], hm, f1[1]), (f1[0], bajo, f1[1]), (f0[0], bajo, f0[1])], [(ww0, 0), (ww1, 0), (ww1, hm - bajo), (ww0, hm - bajo)], [fr, fr, atras, atras], mira)
                    else:
                        ww0, ww1 = w0 * ancho + giro, w1 * ancho + giro
                        _mas(tabica, [(f0[0], h1, f0[1]), (f1[0], h1, f1[1]), (f1[0], bajo, f1[1]), (f0[0], bajo, f0[1])], [(ww0, 0), (ww1, 0), (ww1, h1 - bajo), (ww0, h1 - bajo)],
                             [fr, fr, atras, atras], mira)
                _ = hs, des
    for q in (piedra, cemento, tabica):
        q.saca(B)


def _mas(Q, q, uv, col, mira):
    """Cuadro con la cara hacia `mira`."""
    v = np.array(q, float)
    n = np.cross(v[1] - v[0], v[2] - v[0]) + np.cross(v[2] - v[0], v[3] - v[0])
    col = col if hasattr(col[0], '__len__') else [col] * 4
    if n @ np.array(mira, float) < 0:
        q, uv, col = q[::-1], uv[::-1], col[::-1]
    Q.mas(q, uv, col)


# ------------------------------------------------------------------------------------------------ bordillo, corten y pintura
def _bordillos(B, ctx):
    c = campos()
    R = c.R
    pts, tris, uv, col = [], [], [], []
    for n_, q in enumerate(planta().bordillos):
        L = [p for p in q['linea'] if X0 < p[0] < X1 and Z0 <= p[1] <= Z1]
        L = [L[0]] + [p for s in _segmentos(L, False, 1.0) for p in [s[2:]]]
        A = np.array(L, float)
        lado = np.array(b.desplaza(L, q['lado'] * 1.0)) - A
        yc = K.bil(c.C, A[:, 0], A[:, 1], R)
        ya = K.bil(c.T, *(A + lado * .14).T, R)
        h = np.clip(ya - yc, .035, .16)
        pos = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(A, axis=0).T))])
        for i in range(len(A) - 1):
            r = b.azar('bordillo', n_, i)
            tono, banda, asiento = r.gauss(1.0, .06), r.randrange(6) / 3.0, r.gauss(0, .003)
            k0 = len(pts)
            ro = .018
            for j, f in ((i, 0.0), (i + 1, 1.0)):
                H = h[j] + asiento + .006
                sec = [(-.255, .004, -.52, .80), (-.02, -.004, -.04, .74), (0, -.05, -.02, .70), (.008, H - ro, .135, .9), (.008 + ro * .4, H - ro * .25, .148, 1.0), (.012 + ro, H, .165, 1.02), (.15, H - .002, .32, 1.0), (.155, H - .05, .33, .8)]
                for w, v, tv, o in sec:
                    p = A[j] + lado[j] * w
                    yb = yc[j] if w < .05 or True else ya[j]
                    pts.append((p[0], yb + v, p[1]))
                    uv.append((pos[j] + (.004 if f == 0 else -.004), banda + tv))
                    col.append((o * tono, o * tono * .985, o * tono * .955, 0.0))
            m = 8
            for s in range(m - 1):
                a = k0 + s
                f = [(a, a + m, a + m + 1), (a, a + m + 1, a + 1)]
                tris += f if q['lado'] > 0 else [t[::-1] for t in f]
    V, T = np.array(pts), np.array(tris)
    ny = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 1]
    if ny.sum() < 0:
        T = T[:, ::-1]
    _pinta(B, 'mp_bordillo', V, T, uv, np.clip(col, 0, 1), 'vc', True)


def _corten(B, ctx):
    """La pletina de acero que separa la losa del sauló: 12 mm de canto, 2 cm vista."""
    Q = Cuadros('rust')
    calz = next(c.anillo for c in planta().capas if c.n == 'calzada')
    for L in planta().corten:
        S = [s for s in _segmentos(L, False, 1.0) if not P.dentro(calz, (s[0] + s[2]) / 2, (s[1] + s[3]) / 2)]
        for i in range(1, len(S)):                          # si la calzada la corta, se queda con el trozo más largo
            if math.dist(S[i - 1][2:], S[i][:2]) > .01:
                S = S[i:] if i < len(S) / 2 else S[:i]
                break
        A = np.array([s[:2] for s in S] + [S[-1][2:]])
        y = ctx.cota(A[:, 0], A[:, 1]) + .018
        d = np.array(b.desplaza([tuple(p) for p in A], 1.0)) - A
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(A, axis=0).T))])
        for i in range(len(A) - 1):
            tn = .55 + .2 * ruido(A[i, 0], A[i, 1], 2.0, 531)
            cl = (tn, tn * .80, tn * .72, 1)
            e = [[(A[j, 0] + d[j, 0] * w, y[j] + v, A[j, 1] + d[j, 1] * w) for j in (i, i + 1)] for w, v in ((-.006, -.06), (-.006, 0), (.006, 0), (.006, -.06))]
            n = d[i]
            for k, mira in ((0, (-n[0], 0, -n[1])), (1, (0, 1, 0)), (2, (n[0], 0, n[1]))):
                _mas(Q, [e[k][0], e[k][1], e[k + 1][1], e[k + 1][0]], [(s[i], k * .1), (s[i + 1], k * .1), (s[i + 1], k * .1 + .06), (s[i], k * .1 + .06)], cl, mira)
    Q.saca(B)


def _marcas(B, ctx):
    """Cebreado de la curva, raya del carril, plazas del aparcamiento y paso de peatones."""
    from . import terreno
    ctx2 = SimpleNamespace(**{**vars(ctx), 'redondos': []})
    raya = lambda a, w, q=.55, s=0: terreno._raya(B, ctx2, a, w, q, semilla=s, paso=.8)                    # noqa: E731
    carril = curva(_CARRIL, .8)
    raya([p for p in carril if p[0] > -80], .14, .5, 1)
    dentro_ = curva(_DENTRO, .5)
    calz = next(c for c in planta().capas if c.n == 'calzada')
    largo = 0.0
    for i, p in enumerate(carril[2:-2]):
        largo += math.dist(p, carril[i + 1])
        if largo < 1.9 or p[0] < -69:
            continue
        largo = 0.0
        c = min(dentro_, key=lambda q: math.dist(q, p))
        if math.dist(c, p) < .9:
            continue
        u = np.array(c) - p
        t = np.array([-u[1], u[0]]) * .55
        fin = np.array(p) + u * .86 + t
        if P.dentro(calz.anillo, float(fin[0]), float(fin[1])):
            raya([tuple(np.array(p) + u * .06), tuple(fin)], .34, .5, i)
    for k, z in enumerate(np.arange(8.2, 34.5, 2.55)):
        raya([(-57.9, z), (-53.4, z)], .11, .5, k)
        raya([(-46.9, z), (-50.2, z)], .11, .5, k + 40)
    raya([(-41.3, 52.5), (-38.6, 53.2)], .42, .55, 77)     # ceda al entrar en la curva


# ------------------------------------------------------------------------------------------------ pintar la hoja
def _viste_hoja(B, ctx, h):
    c, pl = campos(), planta()
    R = c.R
    V, T = h.V, h.T
    N = _normales(V, T)
    x, z = V[:, 0], V[:, 2]
    M = h.centro
    quita = np.zeros(len(T), bool)
    for k, e in enumerate(P.EXACTAS):
        if e['tipo'] == 'escalera':
            for t in tramos(e):
                quita |= (h.g == k) & P.dentro(t.anillo, M[:, 0], M[:, 1])
    for q in ctx.zonas_suelo:
        quita |= P.dentro(q['anillo'], M[:, 0], M[:, 1])
    if quita.any():                                         # la rampa por la que se sube
        b.col_tris(B, *_sub(V, T[quita & (h.g >= 0)]), 'stone')
    # bajo la roca maciza la hoja no se ve
    maciza = np.where(R.W > .97, R.H, -99.0)                # la roca más baja a 1,2 m a la redonda: lo que puede comerse una oquedad
    n_ = int(1.2 / K.G)
    for eje in (0, 1):
        q = np.pad(maciza, [(n_, n_) if e == eje else (0, 0) for e in (0, 1)], 'edge')
        maciza = np.min([np.take(q, range(i, i + maciza.shape[eje]), eje) for i in range(2 * n_ + 1)], 0)
    tapada = h.g == -1
    for k0, k1, k2 in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (1 / 3, 1 / 3, 1 / 3), (.66, .17, .17), (.17, .66, .17), (.17, .17, .66)):      # en todo el triángulo, no solo en sus picos
        p = V[T[:, 0]] * k0 + V[T[:, 1]] * k1 + V[T[:, 2]] * k2
        tapada &= K.bil(maciza, p[:, 0], p[:, 2], R) - p[:, 1] > .7
    borde = np.minimum.reduce([M[:, 0] - X0, X1 - M[:, 0], M[:, 1] - Z0, Z1 - M[:, 1]])
    tapada &= K.bil(R.tal, M[:, 0], M[:, 1], R) > 1.6        # entre la albardilla y la roca se ve el fondo de la junta
    quita |= tapada & (borde > 3.5)
    b.col_tris(B, *_sub(V, T[tapada & (borde > 3.5) & ((K.bil(R.da, M[:, 0], M[:, 1], R) < 6) | (K.a_poligono(P.LIMITE, M[:, 0], M[:, 1]) < 4))]), 'stone', disparo=False)      # no se dibuja, pero sigue haciendo de suelo
    mat = np.array([{'-1': 'mp_tierra', '-2': 'mp_arena'}.get(str(k)) or pl.capas[k].mat for k in h.capa], object)
    clave = h.capa.copy()
    for k, e in enumerate(P.EXACTAS):
        m = h.g == k
        t = e['tipo']
        arriba = np.isin(h.capa, [i for i, q in enumerate(pl.capas) if q.n in ('tarima', 'paseo')])
        if t == 'escalera':
            m &= ~arriba
            mat[m], clave[m] = 'mp_piedra', -3
        elif t == 'bancal' or (t == 'senda' and e['nombre'] == 'senda del barranco'):
            mat[m], clave[m] = 'mp_tierra', -4
        elif t in ('repisa', 'paso'):
            mat[m], clave[m] = 'mp_arena', -2
            firme = V.copy()                                 # se pisa a la cota del trazado, se vea roca o arena
            firme[:, 1] = P._exacta(e, x, z)[1]
            b.col_tris(B, *_sub(firme, T[m]), 'stone')
        elif t in ('interior', 'puerta'):
            mat[m], clave[m] = 'mp_hormigon', -5
    cx0, cz0, cx1, cz1 = ctx.ficha.caja
    cerca = (K.bil(R.da, M[:, 0], M[:, 1], R) < 4) & (M[:, 0] > cx0) & (M[:, 0] < cx1) & (M[:, 1] > cz0) & (M[:, 1] < cz1) & (V[T][:, :, 1].mean(1) > -.9)
    gran, medio, fino = ruido(x, z, 9.0, 541), ruido(x, z, 2.7, 542), ruido(x, z, .8, 543)
    s, dc = K.bil(c.s, x, z, R), np.abs(K.bil(c.dc, x, z, R))
    pend = K.bil(c.pend, x, z, R)
    a_ar = K.bil(c.a, x, z, R)
    # tierra y arena empinadas: desplegadas de cara a la ladera, por octavos de rumbo; en planta se estiraban
    nm = N[T].mean(1)
    nm /= np.maximum(np.linalg.norm(nm, axis=1, keepdims=True), 1e-9)
    plano = np.where((clave < 0) & (clave > -5) & (clave != -3) & (nm[:, 1] < .74), np.round(np.arctan2(nm[:, 2], nm[:, 0]) / (math.pi / 4)).astype(int) % 8, 8)
    for (q, m_, cer) in sorted({(int(a), str(d), bool(e)) for a, d, e in zip(clave[~quita], mat[~quita], cerca[~quita])}):
        sel = (clave == q) & (mat == m_) & (cerca == cer) & ~quita
        us, r = np.unique(T[sel] * 9 + plano[sel][:, None], return_inverse=True)
        us, cara = us // 9, us % 9
        xx, zz = x[us], z[us]
        uno = np.ones(len(us))
        tn, al, rumbo = np.stack([uno] * 3, 1), uno.copy(), (1.0, 0.0)
        g, md, f = gran[us], medio[us], fino[us]
        uv = None
        if q == -2:
            al = a_ar[us]
            k = np.clip(1 + .05 * g + .04 * md, .85, 1)
            tn = np.stack([k, k * .985, k * .96], 1)
            sucia = (1 - sm(0, 1.6, s[us]))[:, None]
            tn *= 1 - sucia * np.array([.10, .15, .22])
        elif q in (-1, -4):
            ladera = sm(.18, .55, pend[us])
            k = 1 + .07 * g + .06 * md + .04 * f
            clara, parda = np.array([1.0, .90, .74]), np.array([.80, .60, .42])
            tn = (clara * (1 - ladera[:, None]) + parda * ladera[:, None]) * k[:, None]
            jardin = sm(-.1, .4, g + .5 * md) * (np.abs(K.bil(R.da, xx, zz, R)) > 2)
            tn = tn * (1 - jardin[:, None] * np.array([.22, .16, .30]))
            al = np.where(V[us, 1] < 6, .25 + .75 * sm(0, 1.3, -s[us]), 1.0)
        elif q in (-3, -5):
            tn = np.stack([.90 + .08 * md] * 3, 1) * np.array([1, .98, .95])
        else:
            cp = pl.capas[q]
            rumbo = cp.rumbo
            k = np.clip(1 + .035 * g + .05 * md + .03 * f, .8, 1.06)
            tn = np.array(cp.tinte) * k[:, None]
            if cp.mat == 'mp_tarima':
                al = np.clip(.95 - .25 * sm(.2, .7, md), 0, 1)
            elif cp.mat in ('mp_asfalto_viejo', 'mp_rojo'):
                al = np.clip(1 - .55 * sm(1.1, 0, dc[us]) * (.5 + .5 * f), .2, 1)
            elif cp.mat == 'mp_tierra':
                pass
            else:
                al = np.clip(.97 - .30 * sm(.15, .8, md + .4 * f), .3, 1)
        if uv is None:
            n_ = math.hypot(*rumbo)
            dx, dz = rumbo[0] / n_, rumbo[1] / n_
            uv = np.stack([xx * dx + zz * dz, xx * dz - zz * dx], 1)
            c_, s_ = np.cos(cara * math.pi / 4), np.sin(cara * math.pi / 4)
            uv = np.where((cara < 8)[:, None], np.stack([-s_ * xx + c_ * zz, -V[us, 1]], 1), uv)
        _pinta(B, m_, V[us], r.reshape(-1, 3), uv, np.clip(np.column_stack([tn, al]), 0, 1), 'lm' if cer else 'vc', True, N[us], None if cer else _grande(M[sel]))
        if m_ not in b.SUELOS:
            b.col_tris(B, V[us].tolist(), r.reshape(-1, 3).tolist(), 'stone')
    return V, T


def _grande(m):
    """Lo de fuera va en una sola celda por material: cuatro llamadas de dibujo menos."""
    return None


def _sub(V, T):
    u, r = np.unique(T, return_inverse=True)
    return V[u].tolist(), r.reshape(-1, 3).tolist()


# ------------------------------------------------------------------------------------------------ derrubio
def _ico():
    t = (1 + 5 ** .5) / 2
    v = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float)
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    V, F, m = v.tolist(), [], {}

    def med(a, c):
        k = (min(a, c), max(a, c))
        if k not in m:
            q = (np.array(V[a]) + V[c]) / 2
            m[k] = len(V)
            V.append((q / np.linalg.norm(q)).tolist())
        return m[k]
    for a, c, d in f:
        x, y, z = med(a, c), med(c, d), med(d, a)
        F += [(a, x, z), (c, y, x), (d, z, y), (x, y, z)]
    return np.array(V), np.array(F)


def sitios_de_derrubio():
    """[(x, z, tamaño, es_costra)] al pie de la pared: los grandes, donde no se pasa."""
    R = K.relieve()
    az = np.random.default_rng(91)
    x, z = np.meshgrid(np.arange(X0 + 4, X1 - 4, 1.15), np.arange(Z0 + 4, Z1 - 4, 1.15))
    x, z = (x + az.uniform(-.5, .5, x.shape)).ravel(), (z + az.uniform(-.5, .5, z.shape)).ravel()
    W, dl, y, ps = (K.bil(A, x, z, R) for A in (R.W, R.dl, R.Y, R.pend))
    d_r = K.bil(K.cercano(R.W > .7, R.X, R.Z)[0], x, z, R)
    zona = K.bil(campos().zona, x, z, R)
    m = (W < .5) & (d_r < 3.2) & (y > .25) & (y < 11) & (ps < .62) & (zona > .5) & (R.X.min() < x) & (az.random(len(x)) < .55 * np.exp(-d_r / 1.6))
    out = []
    for a, c, l in zip(x[m], z[m], dl[m]):
        t = float(np.exp(az.normal(-1.15, .5)))
        t = min(t, 1.0, max(.16, (l - .25) * .8))
        out.append((float(a), float(c), t, bool(az.random() < .45)))
    return out


def _derrubio(B, ctx):
    V0, F0 = _ico()
    c = campos()
    for i, (x, z, t, costra) in enumerate(sitios_de_derrubio()):
        az = np.random.default_rng(500 + i)
        v = V0.copy()
        for _ in range(7):                                     # caras planas: cortes con planos al azar
            n = az.normal(size=3)
            n /= np.linalg.norm(n)
            d = az.uniform(.55, .82)
            v -= np.maximum(v @ n - d, 0)[:, None] * n
        g = az.uniform(0, 6.3)
        v *= np.array([1, .34 if costra else .68, az.uniform(.6, .95)]) * t
        v = v @ np.array([[math.cos(g), 0, math.sin(g)], [0, 1, 0], [-math.sin(g), 0, math.cos(g)]])
        in_ = az.uniform(-.35, .35)
        v = v @ np.array([[math.cos(in_), math.sin(in_), 0], [-math.sin(in_), math.cos(in_), 0], [0, 0, 1]])
        v += (x, float(K.bil(c.T, np.array([x]), np.array([z]), c.R)[0]) + t * (.08 if costra else .22), z)
        nn, u = K.normales_partidas(v, F0, 38)
        ej = np.abs(u).argmax(1)
        P_, T_, U_, C_, N_ = [], [], [], [], []
        tono = az.uniform(.72, 1.0)
        for q, f in enumerate(F0):
            if v[f][:, 1].max() < v[:, 1].mean() - t * .3:
                continue
            p = v[f]
            uv = p[:, [0, 2]] if ej[q] == 1 else np.stack([p[:, 2 if ej[q] == 0 else 0], -p[:, 1]], 1)
            T_.append((len(P_), len(P_) + 1, len(P_) + 2))
            P_ += p.tolist()
            U_ += uv.tolist()
            N_ += nn[q].tolist()
            C_ += [(tono, tono * .9, tono * .8, .85)] * 3
        _pinta(B, 'mp_costra' if costra else 'mp_conglomerado', P_, T_, U_, C_, 'vc', True, np.array(N_), _celda(x, z))
        if t > .38:
            b.col_tris(B, *_sub(v, F0), 'stone')


# ------------------------------------------------------------------------------------------------ roca
def _roca(B, ctx):
    R = K.relieve()
    q = K.pared()
    for mat, p, t, uv, col, n in K.viste(q['V'], q['T'], R):
        c = p[t].mean(1)
        pisa = (K.bil(R.banco, c[:, 0], c[:, 2], R) < .15) & (np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])[:, 1] > 0) & (n[t][:, :, 1].mean(1) > .8)
        for m, modo in ((pisa, 'lm'), (~pisa, 'vc')):
            for celda in sorted({_celda(*v) for v in c[m][:, [0, 2]].tolist()}):
                k = m & np.array([_celda(a, d) == celda for a, d in c[:, [0, 2]].tolist()])
                u, r = np.unique(t[k], return_inverse=True)
                _pinta(B, mat, p[u], r.reshape(-1, 3), uv[u], col[u], modo, True, n[u], celda)
    V, T = q['CV'].astype(float), q['CT']
    m = V[T].mean(1)
    banco, sobre = K.bil(R.banco, m[:, 0], m[:, 2], R), m[:, 1] - K.bil(R.hb, m[:, 0], m[:, 2], R)
    b.col_tris(B, *_sub(V, T[~((banco < 1.5) & (sobre < .7))]), 'stone')
    V, T = q['V'].astype(float), q['T']                     # en la repisa y el paso se pisa justo lo que se ve: el labio roto hacia el mar y el pie de la pared
    m = V[T].mean(1)
    banco, sobre = K.bil(R.banco, m[:, 0], m[:, 2], R), m[:, 1] - K.bil(R.hb, m[:, 0], m[:, 2], R)
    b.col_tris(B, *_sub(V, T[(banco < 1.9) & (sobre < 1.0) & (sobre > -2.6)]), 'stone')
    i, j = np.nonzero((R.banco[::2, ::2] > -.4) & (R.banco[::2, ::2] < 2.0) & (R.N[::2, ::2] > R.hb[::2, ::2] - .1))      # suelo de seguridad, dentro de la roca, al pie de la pared
    x, z, y = R.X[::2, ::2][i, j], R.Z[::2, ::2][i, j], R.hb[::2, ::2][i, j] - .06
    q4 = np.stack([np.stack([x + a, y, z + c], 1) for a, c in ((-.25, -.25), (-.25, .25), (.25, .25), (.25, -.25))], 1).reshape(-1, 3)
    o = np.arange(len(x))[:, None] * 4
    b.col_tris(B, q4, np.concatenate([o + [0, 1, 2], o + [0, 2, 3]]), 'stone', disparo=False)
    return q


def _celda(x, z):
    """Cinco trozos de acantilado: menos mallas que con la cuadrícula normal, y cada uno se descarta entero cuando no se ve."""
    return (0, 2) if z > 104 and x < 48 else (2, 3) if z > 104 else (0, 1) if x < 20 else (1, 1) if x < 56 else (2, 1)


_cima = {}


def cima(x, z):
    """(cota, normal, 'roca' | 'suelo') de lo más alto en (x, z); None fuera de la zona."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    if not _cima:
        h, q = hoja(), K.pared()
        _cima['suelo'] = BVHTree.FromPolygons(h.V.tolist(), h.T.tolist())
        _cima['roca'] = BVHTree.FromPolygons(q['V'].tolist(), q['T'].tolist())
    mejor = None
    for k, a in _cima.items():
        p, n, _, _ = a.ray_cast(Vector((x, 60, z)), Vector((0, -1, 0)), 80)
        if p is not None and (mejor is None or p.y > mejor[0]):
            mejor = (p.y, tuple(n), k)
    return mejor


# ------------------------------------------------------------------------------------------------
def _desgaste(B):
    """Suciedad con motivo en los suelos de arriba, al mapa de desgaste: tierra fina en la cuneta, polvo y pinaza deshecha contra el corten y a los lados del paseo, y corros donde
    gotean los coches, se riega una maceta o se queda la arena que sube en los pies."""
    c, pl = campos(), planta()
    az = b.azar('suelos sucios')
    F = B.wear.append
    y = lambda x, z: float(K.bil(c.T, np.array([x]), np.array([z]), c.R)[0])      # noqa: E731
    s = lambda: az.randrange(1 << 20)                                             # noqa: E731
    cerca = lambda x, z: float(K.a_poligono(P.LIMITE, np.array([x]), np.array([z]))[0]) < 6 and y(x, z) > 14      # noqa: E731
    for lineas, w, k in (([q['linea'] for q in pl.bordillos], .42, .70), (pl.corten, .30, .55)):
        for L in lineas:
            for x0, z0, x1, z1 in _segmentos(L, False, 1.6):
                m = ((x0 + x1) / 2, (z0 + z1) / 2)
                if cerca(*m) and az.random() < .85:
                    F(dict(t='band', a=(x0, z0), b=(x1, z1), y=y(*m) - .05, w=w * az.uniform(.7, 1.6), ch='R', k=k * az.uniform(.6, 1.15), s=s()))
    suelos = [q for q in pl.capas if q.n in ('paseo', 'paseo_sur', 'acera_este', 'acera_oeste', 'acera_solar', 'calzada', 'aparcamiento', 'tarima', 'fondo_saco')]
    for _ in range(1500):
        x, z = az.uniform(-88, 26), az.uniform(-8, 168)
        q = next((q for q in suelos[::-1] if P.dentro(q.anillo, x, z)), None)
        if q is None or not cerca(x, z):
            continue
        calle = q.mat in ('mp_asfalto_viejo', 'mp_rojo')
        a = az.uniform(.35, 1.9) * (1.3 if calle else 1)
        F(dict(t='dirt', p=(x, z), y=y(x, z), r=(a, a * az.uniform(.35, .9)), yaw=az.uniform(0, 3.1), k=az.uniform(.22, .62), s=s()))


def construir(B, ctx):
    _desgaste(B)
    if getattr(ctx, 'solo_desgaste', False):
        return
    h = hoja()
    V = h.V.copy()
    for k, e in enumerate(P.EXACTAS):
        if e['tipo'] in ('repisa', 'paso'):
            V[h.vid[:, 1] == k, 1] += .032
    ctx.cota = Cota(V, h.T)
    _viste_hoja(B, ctx, h)
    _paramentos(B, ctx, h)
    _escaleras(B, ctx)
    _bordillos(B, ctx)
    _corten(B, ctx)
    _marcas(B, ctx)
    _roca(B, ctx)
    _derrubio(B, ctx)
