"""Barri de Jaén: el trazado del suelo. Solo datos y cotas (numpy); ja_suelo.py lo convierte en malla.

PLAZA              contorno de la plaza de caucho (x, z), area > 0: dentro dibuja ja_plaza.py; aquí, el hueco exacto
altura(x, z)       cota del suelo terminado de las calles, las aceras y los solares (escalares o arrays)
trazado()          capas, bordillos, marcas, tapas… con el mismo formato que los de datos.py
capa_en(x, z)      índice de la capa que manda en cada punto
en_calzada(x, z)   True donde pisan los coches

Ejes: +x hacia el sureste, +z hacia el suroeste. La calzada es lo que queda entre las manzanas: cada manzana es un anillo de bordillo
cerrado y dentro lleva sus aceras, paseos y solares. Trazado a ojo sobre la ortofoto de 2025 (± medio metro) y apoyado en el LiDAR. Dos
licencias: la costura entre la avenida reformada y el «urbanismo táctico» está 15 m más al noreste que en la realidad, para que las dos
caras se vean desde la zona que se juega, y el asfalto pintado llega hasta ella.
"""
import math
import os
import random
from functools import lru_cache

import numpy as np

from . import datos as D

AMBITO = (-180.0, -190.0, 180.0, 190.0)                   # hasta aquí hay suelo dibujado
DETALLE = (-60.0, -70.0, 70.0, 50.0)                      # la zona que se pisa o se ve de cerca: todo el despiece
REALCE = .12                                              # lo que levanta la acera sobre la calzada
VADO = .012                                               # y lo que queda en los vados
LIMITE = [(-51.5, -66), (-39.5, -66), (-23, -67.5), (-6, -68), (17, -68), (20, -64), (23, -56), (54, -53), (54, -60), (69, -60), (69, -41), (64.6, -41), (64.6, -28.2), (59.4, -27.4), (58.6, -22.4), (48.5, -20.6), (48.5, 11),
          (50.6, 14), (50.6, 19), (54, 19), (60.4, 20.6), (58.6, 37.6), (38, 31.5),
          (24, 31), (11, 33.5), (6, 38.5), (4, 44), (-19, 43.4), (-36, 46), (-46, 48), (-51, 48.4), (-56, 48), (-55, 31), (-52, 24), (-52, 13), (-43.5, 13), (-43.5, -29.5), (-51.5, -29.5)]       # contorno jugable del trazado: solo para saber qué se ve de cerca


# ------------------------------------------------------------------------------------------------ curvas
def curva(P, paso=1.2, cerrado=False, quiebro=32.0):
    """Curva suave (Catmull-Rom centrípeta) por los puntos P, a pasos de `paso` m; los quiebros de más de `quiebro` grados siguen vivos."""
    P = [tuple(map(float, p)) for p in P]
    n = len(P)
    ang = []
    for i in range(n):
        if not cerrado and i in (0, n - 1):
            ang.append(999.0)
            continue
        a, c, d = P[i - 1], P[i], P[(i + 1) % n]
        g = abs((math.atan2(d[1] - c[1], d[0] - c[0]) - math.atan2(c[1] - a[1], c[0] - a[0]) + math.pi) % (2 * math.pi) - math.pi)
        ang.append(math.degrees(g))
    out = []
    for i in range(n if cerrado else n - 1):
        p1, p2 = np.array(P[i]), np.array(P[(i + 1) % n])
        p0 = np.array(P[i - 1]) if ang[i] < quiebro else 2 * p1 - p2
        p3 = np.array(P[(i + 2) % n]) if ang[(i + 1) % n] < quiebro else 2 * p2 - p1
        L = float(np.hypot(*(p2 - p1)))
        t0, t1, t2, t3 = 0.0, *np.cumsum([max(1e-3, float(np.hypot(*(b - a))) ** .5) for a, b in ((p0, p1), (p1, p2), (p2, p3))])
        for t in np.linspace(t1, t2, max(1, int(round(L / paso))) + 1)[:-1]:
            a1, a2, a3 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1, (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2, (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1, b2 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2, (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append(tuple(((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2).tolist()))
    if not cerrado:
        out.append(P[-1])
    return [(round(x, 3), round(z, 3)) for x, z in out]


def redondea(P, r, paso=.6):
    """Anillo con las esquinas en arco de radio r (un número, o uno por vértice)."""
    out, n = [], len(P)
    for i in range(n):
        R = r[i] if isinstance(r, (list, tuple)) else r
        a, c, d = (np.array(P[k % n], float) for k in (i - 1, i, i + 1))
        u, v = (a - c) / np.hypot(*(a - c)), (d - c) / np.hypot(*(d - c))
        g = math.acos(max(-1.0, min(1.0, float(u @ v))))
        if R < .05 or g > math.pi - .12:
            out.append(tuple(c))
            continue
        t = min(R / math.tan(g / 2), .45 * np.hypot(*(a - c)), .45 * np.hypot(*(d - c)))
        R = t * math.tan(g / 2)
        m = (u + v) / np.hypot(*(u + v)) * (R / math.sin(g / 2)) + c
        a0, a1 = (math.atan2(*(q - m)[::-1]) for q in (c + u * t, c + v * t))
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        k = max(2, int(abs(da) * R / paso) + 1)
        out += [(m[0] + R * math.cos(a0 + da * i_ / k), m[1] + R * math.sin(a0 + da * i_ / k)) for i_ in range(k + 1)]
    return [(round(float(x), 3), round(float(z), 3)) for x, z in D._rejunta(out, .05)]


def area(P):
    P = np.asarray(P, float)
    q = np.roll(P, -1, 0)
    return float((P[:, 0] * q[:, 1] - q[:, 0] * P[:, 1]).sum() / 2)


def tramo(P, z0, z1):
    """Trozo de una línea que corre a lo largo de z, entre z0 y z1 (del norte al sur)."""
    P = sorted(P, key=lambda p: p[1])
    X, Z = [p[0] for p in P], [p[1] for p in P]
    f = lambda z: (float(np.interp(z, Z, X)), z)  # noqa: E731
    return [f(z0)] + [p for p in P if z0 + .15 < p[1] < z1 - .15] + [f(z1)]


def al_lado(P, d):
    """Paralela a una línea que va del norte al sur, a d metros hacia +x."""
    A = np.array(P, float)
    t = np.gradient(A, axis=0)
    t /= np.hypot(*t.T)[:, None]
    return [tuple(q) for q in (A + np.stack([t[:, 1], -t[:, 0]], 1) * d).tolist()]


# ------------------------------------------------------------------------------------------------ la plaza de caucho (equipo de la plaza)
_PLAZA = [(-35.6, -20.0), (-33.2, -21.1), (-29.5, -21.3), (-26.4, -20.9), (-23.0, -20.4), (-19.6, -19.4), (-16.4, -18.9), (-12.6, -18.5), (-9.6, -18.9), (-7.9, -20.6), (-7.3, -22.9), (-4.6, -22.0), (-2.0, -20.4),
          (.6, -18.8), (3.4, -17.6), (6.6, -17.0), (9.6, -17.2), (12.4, -18.2), (15.2, -19.6), (17.9, -21.4),
          (16.7, -16.0), (15.7, -10.0), (15.0, -4.0), (14.5, 2.0), (14.1, 8.0), (13.7, 14.0), (13.2, 19.0), (12.3, 24.0),
          (11.0, 22.4), (9.2, 20.4), (7.0, 19.3), (3.6, 18.2), (0.0, 16.4), (-2.9, 14.2), (-5.6, 12.5), (-9.0, 11.5), (-12.0, 11.9), (-14.6, 13.0), (-16.6, 14.9), (-19.6, 15.7), (-23.0, 14.9), (-26.0, 13.9),
          (-31.2, 13.7), (-33.2, 11.2), (-35.0, 8.2), (-33.4, 6.6), (-35.2, 3.6), (-38.4, .6), (-41.9, -2.6), (-42.2, -7.0), (-41.8, -11.4), (-41.0, -15.0), (-38.6, -17.8)]
PLAZA = curva(_PLAZA, 1.0, True, 50.0)
CRATER = (-8.3, -2.1, 16.0)                               # el LiDAR trae dentro el cráter de verdad: no cuenta para la cota de las aceras

# ------------------------------------------------------------------------------------------------ bordes de calzada, del norte al sur
AV_O = curva([(23.5, -190), (26.0, -140), (27.5, -120), (28.4, -106), (28.4, -95), (27.5, -84), (27.4, -75), (27.6, -60), (27.9, -46), (28.15, -43.6), (29.5, -42.7), (30.15, -41.2), (30.1, -36), (29.6, -30), (28.9, -24), (28.1, -17),
              (27.3, -11), (26.6, -5.5), (25.9, 0), (25.1, 5), (24.3, 10), (23.5, 15), (22.6, 20), (21.8, 25), (20.9, 30), (19.9, 35), (18.6, 40), (17.2, 45), (15.4, 50), (12.2, 60), (7.8, 75), (3.4, 90), (-2.2, 110), (-7.5, 130), (-22, 190)], 1.5)
AV_E = curva([(30.5, -190), (33.4, -140), (35.2, -120), (36.1, -106), (36.7, -92), (37.1, -80), (37.4, -60), (37.5, -45), (37.5, -36), (37.2, -31), (36.3, -18), (35.3, -14.6), (34.5, -11), (33.6, -6), (32.9, -2.4), (33.5, 0), (34.7, 2.6), (35.1, 5),
              (35.0, 9), (34.6, 13), (34.0, 17), (33.6, 20.5)], 1.5)
AV_E2 = curva([(28.8, 29.8), (27.9, 32), (27.0, 36), (25.7, 41), (24.0, 47), (21.5, 54), (18.5, 62), (13.5, 80), (8.5, 100), (.8, 132), (-15, 190)], 1.5)
CO_E = curva([(-44.0, -190), (-43.0, -140), (-42.0, -104), (-41.7, -90), (-41.9, -75), (-41.9, -56), (-41.5, -52), (-41.4, -40), (-42.5, -36), (-43.6, -30), (-44.2, -24), (-44.9, -15), (-45.4, -8), (-45.6, 0), (-45.2, 8), (-44.5, 13), (-44.5, 20),
              (-45.1, 24), (-46.3, 32), (-47.5, 40), (-48.7, 48), (-50.0, 60), (-50.9, 72), (-51.7, 86), (-52.4, 93)], 1.5)
CO_E2 = [(-65.2, 99.5), (-69.5, 130), (-74.0, 160), (-78.5, 190)]                                                        # pasada la calle del suroeste, Conca sigue 14 m más al oeste
CO_O1 = curva([(-51.5, -190), (-50.9, -140), (-50.0, -104), (-49.6, -90), (-49.3, -75), (-49.0, -50), (-48.7, -40), (-47.7, -36), (-46.8, -32.6), (-46.9, -28), (-47.2, -24), (-47.9, -18), (-48.7, -14), (-50.2, -12), (-53.0, -10.9), (-57, -10.7), (-66, -11.4),
               (-80, -13.5), (-103, -17.5)], 1.5)
CO_O2 = curva([(-103, -9.4), (-80, -6.6), (-66, -5.2), (-57, -4.4), (-53, -3.4), (-50.4, -1.4), (-49.1, 1.5), (-48.7, 6), (-48.6, 13), (-49.3, 20), (-50.8, 25), (-52.4, 31), (-53.3, 36), (-54.1, 43), (-54.8, 50), (-56, 62), (-57.4, 76), (-58.0, 84), (-58.6, 90)], 1.5)
CO_O3 = [(-72.2, 98.0), (-76.0, 130), (-80.5, 160), (-85.0, 190)]
GR_N = curva([(37.35, -29.8), (38.9, -27.3), (41.4, -25.6), (44.5, -25.0), (58, -24.6), (90, -23.2), (180, -19.4)], 1.5)       # calle del este, acera norte
GR_S = curva([(180, -15.8), (90, -19.6), (58, -21.0), (48, -21.5), (42, -21.9), (39.4, -21.5), (37.4, -20.3), (36.3, -18.0)], 1.5)
CA_N = curva([(33.6, 20.5), (34.7, 23.0), (36.7, 24.3), (39.5, 24.8), (45, 26.2), (52, 28.2), (62, 30.4), (88, 36.0), (180, 56)], 1.5)     # calle del CAP
CA_S = curva([(180, 62.5), (88, 42.5), (60, 33.6), (52, 31.6), (45, 30.0), (39, 28.4)], 1.5)
COSTURA = [(21.85, 24.6), (20.9, 25.7), (19.4, 26.1), (15.6, 25.9), (13.2, 25.8), (11.9, 26.6), (11.1, 28.6)]                  # donde la avenida cambia de cara
TACT_O = curva([(11.1, 28.6), (10.6, 33), (9.3, 38), (5.6, 43), (3.0, 50), (0.0, 61), (-6.0, 82), (-9.6, 96)], 1.5)               # acera de la oficina: borde del asfalto pintado
TACT_E = curva([(39, 28.4), (36.9, 28.3), (35.6, 29.6), (35.0, 32), (34.0, 37), (32.4, 45), (30.0, 54), (27.0, 64), (22.5, 82), (17.5, 102), (9.0, 134), (-5, 190)], 1.5)


def _manzanas():
    """Anillos de bordillo (area > 0). La calzada es todo lo que queda fuera."""
    A = AMBITO
    norte = lambda x: -91.6 - .035 * (x + 40)             # calle del noroeste, acera del lado de la plaza  # noqa: E731
    sur = lambda x: 88.6 + .19 * (x + 50)                 # calle del suroeste, ídem  # noqa: E731
    M = {}
    o = [p for p in AV_O if -90 <= p[1] <= 24.2]
    c = [p for p in CO_E if -88 <= p[1] <= 84.6]
    M['plaza'] = [(26.2, norte(26) + .1)] + o + COSTURA + TACT_O[1:] + [(-12.4, sur(-12)), (-49.6, sur(-50)), (-51.2, 87.0)] + c[::-1] + [(-41.2, -89.9), (-39.4, norte(-40))]
    k = next(i for i, p in enumerate(CO_O1) if p[1] > -88)
    M['noroeste'] = [(-51.6, -89.2), (-50.2, -88.9)] + CO_O1[k:] + [(-104.6, -19.4), (-103.4, -60), (-101.8, -85.2), (-100.2, -86.8)]
    M['oeste'] = [(-106, -8.0), (-104.6, -9.5)] + CO_O2[1:next(i for i, p in enumerate(CO_O2) if p[1] > 83)] + [(-58.6, 85.6), (-60.3, 86.4), (-108, 77.6), (-109.6, 75.8)]
    a = [p for p in AV_E if -90 <= p[1] <= -31.5]
    M['este'] = [(38.6, -93.4), (36.9, -91.6)] + a + GR_N + [(A[2] - .5, -88.5)]
    M['cap'] = GR_S + [p for p in AV_E if -17.5 <= p[1] <= 20.0] + CA_N + [(A[2] - .5, 55.0)]
    M['sureste'] = CA_S[:-1] + TACT_E + [(A[2] - .5, 189.5)]
    M['n_plaza'] = [(-40.2, -100.6), (26.6, -103.0), (28.1, -104.6)] + [p for p in AV_O if p[1] < -106][::-1] + [p for p in CO_E if p[1] < -103][0:] + [(-41.9, -102.2)]
    M['n_oeste'] = [(-104, -95.2), (-52.0, -98.9), (-50.2, -100.6)] + [p for p in CO_O1 if p[1] < -102][::-1] + [(A[0] + .5, -189.5), (A[0] + .5, -91.0)]
    M['n_este'] = [(38.2, -101.8), (A[2] - .5, -96.6), (A[2] - .5, -189.5)] + [p for p in AV_E if p[1] < -104] + [(36.5, -103.2)]
    M['s_plaza'] = [(-50.8, 96.4), (-13.0, 103.4), (-11.6, 104.8)] + curva([(-12.0, 107), (-18.4, 130), (-34, 189.5)], 3.0) + CO_E2[::-1] + [(-64.4, 95.0), (-63.0, 94.2)]
    M['s_oeste'] = [(-112, 85.0), (-73.8, 92.0), (-72.0, 94.0)] + CO_O3 + [(A[0] + .5, 189.5), (A[0] + .5, 74.0)]
    M['o_oeste'] = [(A[0] + .5, -30.0), (-113.5, -19.6), (-112.6, -18.4), (-115.0, 2.0), (-118.0, 60.0), (-119.0, 73.0), (-120.6, 74.2), (A[0] + .5, 64.0)]
    M['o_norte'] = [(A[0] + .5, -82.0), (-112.4, -87.0), (-111.0, -85.6), (-112.6, -60), (-113.4, -29.0), (-114.8, -28.0), (A[0] + .5, -38.0)]
    out = {}
    for n, P in M.items():
        P = D._rejunta([(float(x), float(z)) for x, z in P], .25)
        out[n] = P if area(P) > 0 else P[::-1]
    return out


# rumbos (x, z) de los despieces
R_AV = (.1644, -.9864)                                    # avenida frente a la plaza
R_PZ = (1.0, .035)                                        # brazos de la plaza
R_CO = (0.0, 1.0)
VERDE, CELESTE, BLANCA = (.40, .78, .62), (.45, .80, .92), (1.0, 1.0, .97)
AMARILLO, GRANATE_P = (1.0, .62, .10), (.62, .22, .16)
TIERRA = (.7414, .6746, .6712)                            # tinte de mp_tierra_mojada en los solares

# vados: el bordillo baja a ras en radio r (x, z, r)
VADOS = [(28.7, -9.0, .1), (27.0, -9.3, 4.6), (34.2, -9.3, 4.4), (30.0, -34.0, 2.8), (37.4, -33.4, 2.8), (21.5, 24.9, 1.0), (16.5, 25.9, 3.4), (36.3, 28.9, 1.6), (37.8, 24.4, 2.4), (38.6, 28.4, 2.4), (43.6, -25.2, 2.8), (43.6, -21.8, 2.8),
         (-46.9, -30.0, 2.6), (-43.6, -30.0, 2.6), (-48.5, 16.2, 3.2), (-44.5, 16.6, 3.2), (-56.8, -10.7, 2.6), (-57.2, -4.4, 2.6), (-41.5, -43.0, 2.2), (-46.9, 36.4, 2.0), (28.0, -100, 4), (36.5, -98, 5), (-41.6, -90, 3.0), (-50, -90, 3.0), (-51.5, 87, 3), (-58.3, 85, 3)]

SOLARES = {                                               # solares y patios al aire libre: id → (material, anillo)
    'solar_pino': ('mp_tierra_mojada', [(-37.8, -53), (-27, -53), (-27, -31.2), (-37.6, -32.2)]),
    'pinar': ('mp_tierra_mojada', [(-41.9, 24.5), (-38.8, 21.9), (-19, 24), (-22, 42.4), (-34, 41.2), (-34.6, 47.6), (-42.6, 46.8)]),
    'patio_bajos': ('mp_losa', [(54.4, -41.0), (64.0, -41.0), (64.0, -28.3), (57.6, -28.9), (54.4, -31.6)]),
    'patio_oficina': ('mp_panot', [(-18.4, 24), (2, 25), (5.4, 30), (3, 45), (-19.6, 42.4)]),
}
PATIOS = {                                                # suelos de otros: solo si su módulo no está
    'patio_trasero': ('mp_losa', [(-23, -66), (-12, -66), (-12, -58.5), (-23, -58.5)]),
    'callejon': ('mp_losa', [(-14.4, -58.5), (-11, -58.5), (-11, -29), (-14.4, -29)]),
    'porton': ('mp_losa', [(-9.6, -54), (15.6, -54), (15.6, -48.6), (-9.6, -48.6)]),
}

# alcorques de la acera y de la avenida: árbol de sombra desmochado en invierno; los jóvenes llevan tres tutores (x, z, lado, tutores)
ALCORQUES = [(20.3, -66.0, 1.2, 0), (20.1, -56.4, 1.2, 1), (19.6, -49.6, 1.2, 0), (18.9, -38.4, 1.2, 1), (17.2, -27.4, 1.2, 0), (-6.6, -27.6, 1.2, 1), (11.0, -26.5, 1.2, 0), (-29.0, -25.8, 1.2, 1),
             (47.6, -57.0, 1.1, 1), (47.4, -36.4, 1.1, 1), (43.6, -5.0, 1.1, 1), (44.4, 15.6, 1.1, 0), (-22.6, 18.6, 1.2, 1), (-3.0, 19.8, 1.2, 0), (-50.2, -60.0, 1.0, 0), (-50.0, -50.0, 1.0, 1), (-40.5, -62.5, .9, 1), (-52.5, 26.6, 1.0, 1), (-54.3, 40.0, 1.0, 0)]


def corros():
    """Manchas de hierba de invierno en los solares, lejos de la pinaza: (solar, x, z, radio). Tiñen la tierra y juntan las matas."""
    r, out = random.Random(417), []
    for n, (m, P) in SOLARES.items():
        if m != 'mp_tierra_mojada':
            continue
        a, puestos = np.array(P), []
        (x0, z0), (x1, z1) = a.min(0), a.max(0)
        for _ in range(400):
            x, z, R = r.uniform(x0, x1), r.uniform(z0, z1), r.uniform(1.0, 2.5)
            if len(puestos) > 8 or min(math.hypot(x - q[0], z - q[1]) - q[2] for q in SECOS) < R * .6 or any(math.hypot(x - q[0], z - q[1]) < .9 * (R + q[2]) for q in puestos):
                continue
            if not D._dentro(P, np.array([x]), np.array([z]))[0]:
                continue
            puestos.append((x, z, R))
            out.append((n, x, z, R))
    return out


def _circulos():
    """Urbanismo táctico: círculos y anillos (x, z, radio exterior, radio interior, color). Nada repetido: salen de un reparto con rechazo."""
    r = np.random.default_rng(6)
    fijos = [(11.6 + 1.9, 29.6 + .9, 1.55, 1.18, BLANCA), (32.4, 29.4, 1.45, 1.10, CELESTE), (16.6, 30.4, 1.30, 0.0, CELESTE), (14.2, 34.2, .95, 0.0, VERDE), (18.3, 27.9, .62, 0.0, BLANCA), (31.2, 32.6, .80, 0.0, VERDE), (33.6, 33.0, .50, 0.0, BLANCA)]
    out = list(fijos)
    O, E = (curva(q, 3.0) for q in (TACT_O, TACT_E))
    for lado, A, C in (('o', O, AV_O), ('e', AV_E2, E)):
        for _ in range(2600):
            z = float(r.uniform(28.5, 132))
            x0, x1 = (float(np.interp(z, [p[1] for p in q], [p[0] for p in q])) for q in (A, C))
            R = float(r.choice([.45, .65, .9, 1.15, 1.5], p=[.22, .26, .24, .18, .10])) * float(r.uniform(.92, 1.08))
            if x1 - x0 < 2 * R + .9:
                continue
            x = float(r.uniform(x0 + R + .45, x1 - R - .45))
            if min(math.hypot(x - q[0], z - q[1]) - R - q[2] for q in out) < (.28 if r.random() < .5 else .9):
                continue
            c = (VERDE, CELESTE, BLANCA)[int(r.choice(3, p=[.42, .33, .25]))]
            out.append((x, z, R, R * float(r.uniform(.68, .78)) if R > .8 and r.random() < .55 else 0.0, c))
            if len(out) > 110:
                return out
    return out


# por dónde pisan las ruedas: eje de cada carril (las dos huellas van a ± 74 cm)
CARRILES = [curva([(32.1, -140), (32.0, -106), (32.1, -75), (32.2, -44), (31.9, -34), (30.9, -24), (29.9, -14), (28.6, -4), (27.3, 5), (25.8, 15), (24.1, 25), (22.0, 35), (19.6, 45), (15.9, 56), (11.0, 72)], 2.0),
            curva([(34.6, -140), (35.5, -106), (35.7, -75), (35.8, -44), (35.4, -34), (34.1, -22), (32.6, -12), (31.2, -3), (29.8, 6), (28.3, 16), (26.6, 26), (24.6, 36), (22.0, 46), (18.6, 57), (14.0, 74)], 2.0),
            curva([(-46.2, -110), (-45.6, -75), (-45.3, -45), (-45.1, -35), (-45.4, -26), (-46.3, -14), (-47.0, -4), (-46.9, 6), (-46.6, 16), (-47.9, 25), (-49.3, 33), (-50.6, 42), (-52.2, 54), (-54.2, 72)], 2.0),
            curva([(33.9, 9), (33.0, 16), (31.2, 24), (28.0, 31)], 2.0), curva([(37.5, -24.6), (42, -23.6), (58, -22.8), (80, -21.8)], 2.0), curva([(33.0, 26.0), (38, 26.5), (46, 28.2), (60, 32)], 2.0),
            curva([(20.6, 27.4), (15.6, 31.0), (12.4, 37.0), (9.0, 46.0), (4.0, 62.0)], 2.0), curva([(-49.5, -7.6), (-58, -7.6), (-75, -9.8), (-100, -13.6)], 2.0)]
SECOS = [(-39.1, -33.0, 4.6), (-19.4, 13.5, 4.4), (-32.5, -47.0, 4.2), (-35.0, 28.5, 4.6), (-26.0, 31.0, 4.4), (-31.0, 38.5, 4.6), (-38.0, 42.0, 4.4)]      # bajo la copa de los pinos densos (x, z, radio): ni charco ni brillo


def cerca(x, z):
    """Metros que le faltan a cada punto para entrar en la zona jugable (0 dentro)."""
    x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
    return np.where(D._dentro(LIMITE, x, z), 0.0, D.a_linea(x, z, LIMITE, True)[0])


def rodada(x, z):
    """0–1: cuánto pisan ahí las ruedas."""
    x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
    v = np.zeros(x.shape)
    for P in CARRILES:
        d = D.a_linea(x, z, P)[0]
        v = np.maximum(v, np.exp(-((d - .74) / .27) ** 2))
    return v


# ------------------------------------------------------------------------------------------------ trazado
@lru_cache(None)
def trazado():
    """Mismo formato que datos.trazado(): capas de abajo arriba; en cada punto manda la última que lo contiene."""
    T = dict(bordillos=[], capas=[], vados=VADOS, alcorques=[], tapas=[], tapas_acera=[], sumideros=[], baches=[], zanjas=[], cebras=[], rayas=[], flechas=[], triangulos=[], manchas=[], huecos=[], junta=None)

    def capa(id_, tipo, mat, anillo, **k):
        P = [(float(p[0]), float(p[1])) for p in anillo]
        T['capas'].append(dict(id=id_, tipo=tipo, mat=mat, anillo=P if area(P) > 0 else P[::-1], **k))
    x0, z0, x1, z1 = AMBITO
    viejo, nuevo = (1.02, .96, .88), (1.0, .96, .90)
    capa('calzada', 'calzada', 'mp_asfalto_viejo', [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], tinte=viejo, rumbo=R_AV)
    # la avenida se reasfaltó hasta la costura; Conca solo a trozos
    capa('avenida_nueva', 'calzada', 'mp_asfalto_parche', [(p[0] - 3, p[1]) for p in tramo(AV_O, -120, 24.4)] + [(21.0, 26.3), (24.2, 27.9), (28.9, 29.0), (31.0, 27.9)] + [(p[0] + 3.4, p[1]) for p in tramo(AV_E, -120, 20.4)][::-1], tinte=nuevo, rumbo=R_AV)
    capa('aparcamiento', 'calzada', 'mp_asfalto_viejo', [(p[0] - .5, p[1]) for p in tramo(AV_O, -96, -43.9)] + [(30.25, -42.8), (30.3, -60), (30.1, -75), (30.3, -96)], tinte=(1.10, 1.05, .98), rumbo=R_CO)
    capa('darsena', 'calzada', 'mp_asfalto_viejo', [(32.5, -1.6), (36, -1), (36, 20.4), (33.5, 20.4), (30.3, 17.6), (30.6, 14), (31.1, 9.5), (31.7, 4.5)], tinte=(1.16, 1.10, 1.03), rumbo=R_AV)
    for i, (q, t) in enumerate((                           # parches de aglomerado: zanjas de servicio y socavones tapados
            ([(-47.6, -71), (-46.5, -71.1), (-46.2, -52.4), (-47.3, -52.2)], .96), ([(-46.2, -56.3), (-43.0, -56.1), (-42.8, -54.9), (-46.1, -54.8)], .88), ([(-45.9, -47.4), (-43.1, -47.6), (-43.0, -45.3), (-44.4, -45.2), (-44.5, -44.0), (-45.8, -44.1)], 1.0),
            ([(-50.0, 21.6), (-48.9, 21.4), (-51.4, 37.8), (-52.5, 37.6)], .94), ([(-48.9, 27.0), (-47.0, 27.3), (-47.5, 30.6), (-49.5, 30.2)], .86), ([(-51.9, 40.8), (-48.6, 41.5), (-48.8, 42.7), (-52.1, 42.0)], .98),
            ([(15.4, 27.1), (16.5, 27.0), (15.0, 40.0), (13.8, 39.8)], .92), ([(19.0, 31.4), (20.3, 31.6), (20.0, 33.1), (18.7, 32.9)], .9), ([(31.9, 30.3), (33.4, 30.6), (33.1, 31.9), (31.6, 31.6)], 1.0),
            ([(40.6, -24.6), (41.5, -24.7), (41.8, -22.0), (40.9, -22.0)], .95), ([(46.5, 27.6), (49.0, 28.3), (48.7, 29.5), (46.1, 28.8)], .9), ([(-47.6, 3.0), (-46.4, 3.0), (-46.6, 9.0), (-47.8, 9.0)], .9))):
        capa(f'parche{i}', 'calzada', 'mp_asfalto_parche', q, tinte=(t, t * .97, t * .93), dentro=('calzada', 'darsena'), rumbo=R_CO)
        T['zanjas'].append(q)
    M = _manzanas()
    for n, P in M.items():
        capa('acera_' + n, 'acera', 'mp_panot', P, rumbo=R_CO, tinte=(1.03, .97, .87))
    en = lambda *q: tuple('acera_' + n for n in q)  # noqa: E731
    # --- avenida y plaza peatonal: losa grande a junta trabada
    losa = dict(tinte=(1.0, .985, .95))
    capa('losa_avenida', 'acera', 'mp_losa_trabada', [(12.5, -96), (40, -96), (40, 24.8), (11.2, 26.8), (10, 24), (13, -31)], dentro=en('plaza'), rumbo=R_CO, **losa)
    capa('losa_norte', 'acera', 'mp_losa_trabada', [(-47, -31.2), (-36.9, -31.2), (-13, -29.5), (13.5, -28.6), (18, -33), (18, -16), (10, 0), (-47, 0)], dentro=en('plaza'), rumbo=R_PZ, **losa)
    capa('losa_sur', 'acera', 'mp_losa_trabada', [(-47, 0), (10, 0), (14, 24.5), (11.2, 27.0), (10.6, 32), (9.4, 38), (4, 38), (4, 24), (-47, 21.6)], dentro=en('plaza'), rumbo=R_PZ, **losa)
    capa('losa_este', 'acera', 'mp_losa_trabada', [(37, -94), (64, -94), (64, -24), (37, -24)], dentro=en('este'), rumbo=R_CO, **losa)
    capa('losa_cap', 'acera', 'mp_losa_trabada', [(32, -24), (62, -24), (62, 31), (32, 31)], dentro=en('cap'), rumbo=(.08, -.9968), **losa)
    capa('losa_sureste', 'acera', 'mp_losa_trabada', [(20, 27), (46, 27), (40, 60), (20, 60)], dentro=en('sureste'), rumbo=(.2, -.98), **losa)
    sobre = ('losa_avenida', 'losa_norte', 'losa_sur')
    # --- solares: las parcelas del Catastro. Lo que no es casa ni patio pavimentado es tierra
    for i, an in enumerate(D.catastro('mp_jaen')['parcelas']):
        r = [tuple(p) for p in an[0]]
        a = np.array(r)
        c = a.mean(0)
        if a[:, 0].max() < x0 or a[:, 0].min() > x1 or a[:, 1].max() < z0 or a[:, 1].min() > z1 or D._dentro(PLAZA, c[:1], c[1:])[0] or abs(area(r)) < 4:
            continue
        solar = min(math.hypot(c[0] + 30, c[1] + 42), math.hypot(c[0] + 32, c[1] - 39)) < 9      # los dos solares: la misma tierra hasta la linde
        if solar:
            capa(f'parcela{i}', 'parcela', 'mp_tierra_mojada', r, rumbo=(.9962, .0872), tinte=TIERRA)
        elif -72 < c[0] < -50 and -75 < c[1] < 66 and a[:, 0].max() > -60:      # Conca, lado de poniente: las puertas dan a la acera y el panot llega hasta la pared
            capa(f'parcela{i}', 'parcela', 'mp_panot', r, rumbo=R_CO, tinte=(1.03, .97, .87))
        elif abs(c[0]) < 62 and -75 < c[1] < 60:
            capa(f'parcela{i}', 'parcela', 'mp_panot', r, rumbo=(.9962, .0872), tinte=(.92, .86, .76))
        else:
            capa(f'parcela{i}', 'parcela', 'mp_tierra', r, rumbo=(.9962, .0872), tinte=(.80, .71, .62))
    # los bajos del este y la tapia de su patio: la losa de la avenida, hasta la pared y doblando la esquina
    capa('frente_bajos', 'parcela', 'mp_losa_trabada', [(50, -62), (55.2, -62), (55.2, -41.2), (54.4, -41.0), (54.4, -31.6), (57.6, -28.9), (64.0, -28.3), (70, -28.0), (70, -24), (50, -24)], dentro=tuple(c['id'] for c in T['capas'] if c['tipo'] == 'parcela'), rumbo=R_CO, **losa)
    todo = tuple(c['id'] for c in T['capas'] if c['tipo'] in ('acera', 'parcela'))
    for k, (m, P) in SOLARES.items():
        capa(k, 'parcela', m, P, dentro=todo, rumbo=(.9962, .0872), tinte=TIERRA if m == 'mp_tierra_mojada' else (.86, .82, .74))
    for k, (m, P) in PATIOS.items():
        capa(k, 'parcela', m, P, dentro=todo, rumbo=(.9962, .0872), tinte=(.72, .69, .63))
    capa('terraza_bar', 'acera', 'mp_losa_trabada', [(-14.6, -33.4), (12.4, -33.4), (14.5, -30), (14.5, -27.5), (-14.6, -28)], dentro=todo, rumbo=R_PZ, **losa)
    # --- granate: peatones y bicis
    gra = dict(tinte=(1.0, 1.0, 1.0))
    izq = curva([(23.4, -96), (23.2, -75), (23.0, -60), (22.7, -50), (22.2, -42), (21.6, -35), (20.7, -28), (19.4, -23.2), (17.9, -21.4)], .7)
    k = next(i for i, p in enumerate(PLAZA) if math.dist(p, (17.9, -21.4)) < .05)
    j = next(i for i, p in enumerate(PLAZA) if math.dist(p, (12.3, 24.0)) < .05)
    pl = PLAZA[k:j + 1] if j > k else PLAZA[k:] + PLAZA[:j + 1]
    capa('granate_o', 'acera', 'mp_granate', izq + pl[1:] + [(11.9, 26.6), (16, 27.5), (22.4, 25.2), (24, 15), (28, -10), (31, -36), (31, -44), (28.4, -44.2), (28.4, -96)], dentro=sobre, rumbo=R_AV, **gra)
    capa('granate_e', 'acera', 'mp_granate', [(37, -92), (37, -30), (41.5, -24), (44.1, -24.4), (44.4, -28), (44.9, -34), (45.3, -42), (45.5, -50), (45.6, -75), (45.4, -92)], dentro=('losa_este',), rumbo=(0.0, -1.0), **gra)
    gc = curva([(43.3, -22.4), (43.1, -17.5), (42.4, -13), (41.7, -9), (41.5, -4), (41.9, 0), (42.5, 5), (42.3, 9.5), (41.0, 14), (39.4, 18), (38.3, 21), (37.9, 25.5)], .7)
    capa('granate_cap', 'acera', 'mp_granate', [(41.3, -22.4), (41.2, -18.2), (40.2, -15.2), (37.6, -14.1), (34.4, -14.3), (32, -8), (32, 4), (34, 20), (34.5, 25.5)] + gc[::-1], dentro=('losa_cap',), rumbo=R_AV, **gra)
    # franja de botones delante de los pasos
    for i, (q, d) in enumerate((([(22.2, -11.9), (27.4, -12.0), (26.5, -6.6), (21.3, -6.5)], ('granate_o', 'losa_avenida')), ([(34.7, -12.6), (36.2, -12.4), (35.3, -6.2), (33.5, -6.4)], ('granate_cap',)))):
        capa(f'paso{i}', 'acera', 'mp_losa_trabada', q, dentro=d, rumbo=R_AV, tinte=(1.03, .96, .92))
    for i, q in enumerate(([(26.2, -12.0), (27.05, -12.0), (26.2, -6.5), (25.35, -6.5)], [(35.0, -12.5), (35.85, -12.5), (34.9, -6.4), (34.05, -6.4)], [(28.9, -36.0), (29.7, -36.0), (29.4, -32.4), (28.6, -32.4)], [(37.9, -35.2), (38.7, -35.2), (38.6, -31.6), (37.8, -31.6)],
                           [(-44.1, 13.8), (-43.3, 13.8), (-43.3, 19.2), (-44.1, 19.2)], [(-49.8, 13.8), (-49.0, 13.8), (-49.4, 19.2), (-50.2, 19.2)], [(-43.2, -31.6), (-42.4, -31.6), (-42.4, -28.4), (-43.2, -28.4)], [(42.2, -26.2), (46.4, -26.1), (46.4, -25.4), (42.2, -25.5)], [(42.2, -21.5), (46.4, -21.3), (46.4, -20.6), (42.2, -20.8)],
                           [(14.2, 24.5), (18.6, 24.6), (18.6, 25.35), (14.2, 25.25)])):
        a, c = max(zip(q, q[1:] + q[:1]), key=lambda e: math.dist(*e))
        n = math.dist(a, c)
        bot = dict(rumbo=((c[0] - a[0]) / n, (c[1] - a[1]) / n), tinte=(1, 1, 1))
        capa(f'botones{i}', 'acera', 'mp_podotactil', q, dentro=tuple(c['id'] for c in T['capas'] if c['tipo'] == 'acera'), **bot)
        T['capas'][-1]['origen'] = a                       # la baldosa arranca entera en la esquina
    # --- parterres de grava volcánica
    def parterre(id_, P, mat='mp_grava_volcanica', paso=1.0, **k):
        P = curva(P, paso, True, 48.0)
        P = P if area(P) > 0 else P[::-1]
        capa(id_, 'arriate_acera', mat, P, rumbo=R_AV, **k)
        T['parterres'].append(dict(id=id_, anillo=P, mat=mat))
    T['parterres'] = []
    fuera = lambda P, d: [(x + d, z) for x, z in P]  # noqa: E731
    parterre('verde_no', [(25.2, -28.6), (28.9, -29.2)] + fuera(tramo(AV_O, -24, -17.8), -.55)[::2] + [(24.3, -17.4), (24.3, -22.5)])
    parterre('banco', [(21.35, -5.7)] + fuera(tramo(AV_O, -5.2, 22.6), -.55)[::3] + [(21.6, 23.6), (18.9, 23.4), (19.3, 20.0), (20.5, 16.0), (21.5, 12.6), (22.0, 9.0), (21.95, 5.2), (21.5, 1.4), (21.15, -2.2)])
    parterre('verde_ne', fuera(tramo(AV_E, -90, -32), .55)[::4] + [(38.3, -29.6), (39.7, -27.9), (41.5, -27.0), (41.9, -28.8), (40.9, -32), (40.5, -36), (40.6, -40), (40.8, -46), (40.6, -52), (40.0, -58), (40.3, -64), (41.2, -70), (41.1, -76), (40.4, -84), (40.0, -90)], paso=1.6)
    parterre('oval_o', [(36.95, -18.4), (38.1, -20.1), (39.9, -20.9), (40.7, -20.0), (40.6, -17.8), (39.6, -15.9), (37.9, -14.9), (36.3, -14.8), (36.3, -16.4)])
    parterre('oval_e', [(47.8, -19.8), (50.6, -19.7), (53.6, -17.2), (55.0, -14.2), (54.2, -13.5), (51.6, -14.5), (49.0, -16.4)])
    parterre('triangulo', [(50.9, 3.2), (48.4, 5.9), (46.6, 9.4), (44.8, 13.6), (42.6, 19.0), (41.6, 22.6), (42.4, 24.3), (45.4, 24.5), (48.2, 22.2), (49.1, 18.4), (49.1, 12.0), (50.0, 7.4), (51.2, 4.4)])
    parterre('seto_conca', [(-44.5, -17.5), (-42.9, -17.3), (-42.75, -12), (-42.95, -5), (-42.5, 0), (-41.6, 4), (-41.5, 7.4), (-44.2, 7.2), (-44.9, 0), (-44.8, -8)], mat='mp_tierra', tinte=(.62, .52, .44))
    for i, (x, z, l, tut) in enumerate(ALCORQUES):
        h = l / 2
        capa(f'alcorque{i}', 'alcorque', 'mp_tierra', [(x - h, z - h), (x + h, z - h), (x + h, z + h), (x - h, z + h)], tinte=(.66, .56, .46))
        T['alcorques'].append(dict(p=(x, z), lado=l, giro=0.0, arbol=('mp_morera', 0.0, 1.0), tutores=tut))
    for n, P in M.items():
        T['bordillos'].append(dict(id=n, linea=P, cerrado=True, realce=REALCE, amarillo=0.0, rigola=.25 if n in ('plaza', 'noroeste', 'oeste', 'cap', 'este', 'sureste') else 0.0))
    _marcas(T)
    for c in T['capas']:
        a = np.array(c['anillo'])
        c['caja'] = (*a.min(0), *a.max(0))
    T['orden'] = {c['id']: i for i, c in enumerate(T['capas'])}
    T['cajas'] = np.array([c['caja'] for c in T['capas']])
    for c in T['capas']:
        c['sobre'] = np.zeros(len(T['capas']) + 1, bool)
        c['sobre'][[T['orden'][q] for q in c.get('dentro', ()) if q in T['orden']]] = True
    return T


def _marcas(T):
    """Pintura del suelo, tapas, sumideros y baches."""
    # pasos de cebra: esquina, rumbo en que se suceden las barras, n, periodo, ancho, largo de barra, lo que queda de pintura
    u = lambda a: (math.cos(a), math.sin(a))  # noqa: E731
    T['cebras'] = [((27.35, -11.9), (.9903, .139), 7, .98, .50, 5.2, .66), ((30.75, -36.9), (1.0, 0.0), 3, 1.0, .50, 3.4, .60), ((34.0, -35.2), (1.0, 0.0), 4, 1.0, .50, 3.4, .60),
                   ((21.6, 29.2), (.978, .209), 7, .98, .50, 5.4, .46), ((47.2, -24.4), (-.02, 1.0), 4, .86, .48, 3.5, .62), ((40.0, 25.4), (-.25, .968), 4, .86, .48, 3.5, .55),
                   ((-46.4, -31.6), (1.0, 0.0), 3, .98, .50, 3.3, .52), ((-48.15, 13.7), (1.0, 0.0), 4, .98, .50, 5.0, .48), ((-54.6, -10.1), (.02, 1.0), 7, .84, .46, 4.6, .50),
                   ((28.6, -99.0), (1.0, 0.0), 8, .98, .5, 4.0, .6), ((-50.0, -97.0), (1.0, 0.0), 8, .98, .5, 4.0, .5), ((-57.6, 88.0), (1.0, 0.0), 6, .98, .5, 4.0, .5)]
    eje_av = curva([(33.0, -140), (33.6, -106), (33.9, -75), (34.0, -60), (34.0, -45), (33.9, -38.5)], 2.0)
    eje_av2 = curva([(33.1, -30.5), (32.3, -22), (31.6, -17.2)], 2.0)
    eje_av3 = curva([(30.0, -4.6), (29.1, 0), (28.3, 5), (27.5, 10), (26.9, 15), (26.2, 20), (25.4, 25), (24.95, 27.6)], 2.0)
    eje_av4 = curva([(23.1, 36.6), (22.2, 40), (20.5, 46), (18.0, 54), (15.2, 62), (10.6, 78), (6, 95), (-3, 130)], 2.0)

    def discontinua(P, lleno, vacio, an, q, color=BLANCA):
        A = np.array(P)
        S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(A, axis=0).T))))
        s = 0.0
        while s < S[-1] - .5:
            g = np.linspace(s, min(S[-1], s + lleno), 4)
            T['rayas'].append((list(zip(np.interp(g, S, A[:, 0]).tolist(), np.interp(g, S, A[:, 1]).tolist())), an, q, color))
            s += lleno + vacio
    discontinua(eje_av, 2.0, 2.6, .12, .55)
    for P, q in ((eje_av2, .62), (eje_av3, .58), (eje_av4, .34)):
        T['rayas'].append((P, .12, q, BLANCA))
    T['rayas'] += [([(30.25, -96), (30.3, -60), (30.25, -44.2)], .10, .52, BLANCA), ([(28.6, -13.1), (35.0, -12.0)][::1] and [(31.9, -14.2), (35.2, -13.75)], .40, .55, BLANCA), ([(26.1, -3.6), (29.7, -3.05)], .40, .55, BLANCA),
                   ([(34.3, -38.2), (37.2, -38.2)], .40, .5, BLANCA), ([(30.5, -31.2), (33.1, -31.2)], .40, .5, BLANCA)]
    for i in range(10):                                    # plazas en línea
        z = -93 + i * 5.3
        T['rayas'].append(([(28.0, z), (30.25, z)], .10, .5, BLANCA))
    # dársena del bus: línea de borde a trazos y zigzag amarillo
    borde = curva([(32.55, -1.8), (32.0, 2), (31.35, 7), (30.8, 12), (30.35, 17.4), (32.2, 21.0), (34.0, 23.4)], 1.5)
    discontinua(borde[:14], 1.0, 1.0, .12, .55)
    zz = [(33.6, 2.9)]
    for i in range(1, 9):
        z = 2.9 + i * 1.8
        izq, der = np.interp(z, [p[1] for p in borde[:14]], [p[0] for p in borde[:14]]) + .55, np.interp(z, [p[1] for p in AV_E], [p[0] for p in AV_E]) - .55
        zz.append((float(der if i % 2 else izq), z))
    T['rayas'].append((zz, .12, .60, AMARILLO))
    zz = [(-43.9 if i % 2 else -42.25, -54.0 + i * 1.75) for i in range(9)]      # y el de la parada de Conca
    T['rayas'].append((zz, .12, .50, AMARILLO))
    # carril bici sobre el granate: dos líneas, trazos en medio y flechas
    for P, an in ((curva([(42.5, -92), (42.7, -78), (42.6, -72), (41.9, -64), (41.7, -60), (42.0, -54), (42.3, -48), (42.2, -40), (42.5, -33), (42.8, -27.2)], 1.5), 1.05),
                  (curva([(41.5, -14.5), (40.4, -11.0)], 1.0), .95), (curva([(40.3, -.9), (40.8, 3), (41.1, 6), (40.8, 9.5), (39.7, 13.5), (38.1, 17.5), (37.0, 21), (36.6, 23.3)], 1.2), .95),
                  (curva([(34.9, 33), (33.2, 40), (31.0, 48), (28, 58), (23, 76)], 2.0), .0)):
        if an:
            T['rayas'] += [(al_lado(P, an), .10, .60, BLANCA), (al_lado(P, -an), .10, .60, BLANCA)]
            discontinua(P, 1.0, 1.9, .09, .48)
    T['cuadros'] = []                                      # cuadraditos: paso de bicis y dameros (x, z, lado, giro)
    for a, c, n in (((28.6, -16.2), (35.6, -15.2), 9), ((28.2, -13.8), (35.0, -12.9), 9), ((41.6, -25.0), (41.7, -22.2), 4), ((43.5, -25.0), (43.5, -22.2), 4), ((35.0, 24.6), (35.2, 28.0), 5), ((36.8, 24.9), (36.9, 27.9), 4)):
        T['cuadros'] += [(a[0] + (c[0] - a[0]) * i / (n - 1), a[1] + (c[1] - a[1]) * i / (n - 1), .40, math.atan2(c[1] - a[1], c[0] - a[0])) for i in range(n)]
    for bx, bz, nx, nz, gi in ((39.15, -9.6, 5, 17, -.03), (23.45, -33.4, 5, 7, -.10)):
        ca, sa = math.cos(gi), math.sin(gi)
        T['cuadros'] += [(bx + (i * ca - j * sa) * .46, bz + (i * sa + j * ca) * .46, .44, gi) for i in range(nx) for j in range(nz) if (i + j) % 2 == 0]
    T['flechas'] = [((27.2, 13.6), (.17, -1.0), 3.2, .5), ((29.5, 12.0), (.17, -1.0), 3.2, .5), ((32.0, -52.0), (0.0, 1.0), 3.2, .5), ((35.8, -47.0), (0.0, -1.0), 3.2, .52), ((-46.0, -60.5), (0.0, 1.0), 2.8, .42), ((-50.9, 42.0), (.14, -1.0), 2.8, .40), ((24.6, 19.0), (-.17, 1.0), 3.2, .5)]
    T['flechas_bici'] = [((41.6, -57.0), (.06, 1.0)), ((42.8, -45.0), (0.0, -1.0)), ((40.3, 2.4), (.1, 1.0)), ((41.5, 4.8), (-.05, -1.0)), ((38.9, 13.6), (-.35, 1.0))]
    T['circulos'] = _circulos()
    # fundición (x, z, radio) y arquetas de acera (x, z, largo, ancho, giro)
    T['tapas'] = [(33.0, -50.4, .33), (31.7, -24.4, .33), (28.0, 8.4, .33), (24.2, 23.4, .33), (17.4, 33.4, .33), (-45.9, -58.2, .33), (-46.1, -40.6, .33), (-50.2, 33.2, .33), (-46.6, 5.2, .33), (47.6, -23.3, .33), (43.9, 27.6, .33), (30.6, 31.0, .33)]
    T['tapas_acera'] = [(19.3, -62.4, .60, .60, 0.0), (21.6, -46.6, .40, .40, 0.0), (18.4, -34.2, .60, .40, 0.0), (2.6, -25.9, .60, .60, .035), (-17.8, -24.2, .40, .40, .035), (-32.4, -27.2, .60, .60, .035), (-38.6, 11.2, .60, .40, .035), (-12.6, 18.4, .40, .40, .035),
                        (6.8, 22.2, .60, .60, .035), (46.6, -44.2, .60, .60, 0.0), (47.8, -30.4, .40, .40, 0.0), (45.2, 3.4, .60, .60, .08), (43.3, 11.8, .40, .40, .08), (-50.4, -66.4, .40, .40, 0.0), (-50.5, -44.4, .60, .40, 0.0), (-40.6, -56.2, .40, .40, 0.0), (-53.9, 30.2, .40, .40, .14),
                        (-51.2, 9.8, .60, .40, 0.0), (17.9, 9.4, .60, .60, -.16), (18.6, -8.2, .60, .60, -.16), (24.9, -52.2, .60, .60, 0.0), (36.4, -2.0, .60, .60, -.16)]
    # sumideros: punto de la línea de bordillo más cercano a (x, z); ja_suelo los pone en la rigola
    T['sumideros'] = [(27.5, -66), (27.8, -47), (29.8, -32.0), (28.3, -18.6), (25.4, 3.0), (23.1, 17.2), (37.4, -56), (37.5, -39), (35.0, 9.0), (34.0, 16.4), (-41.9, -66), (-41.4, -48), (-49.0, -52), (-45.5, -3), (-47.0, 34), (-46.1, 29), (-53.0, 34), (-49.0, 18.9), (45, -24.95), (46, 26.4), (14.8, 25.95)]
    # baches: x, z, radio, hondo
    T['baches'] = [(-45.3, -50.2, .42, .035), (-47.6, 24.6, .55, .040), (-50.6, 29.6, .36, .030), (-48.4, 38.6, .48, .038), (13.2, 31.6, .46, .034), (17.0, 36.0, .60, .040), (29.6, 32.4, .40, .030), (32.3, 7.4, .34, .022), (-46.9, -43.6, .30, .026), (44.4, 28.9, .40, .030)]
    T['manchas'] = [(29.4, -48.6, 1.1, .22), (29.0, -62.0, 1.3, .20), (33.2, 9.6, 1.6, .25), (33.0, 14.0, 1.2, .22), (-43.0, -60.0, 1.2, .22), (-43.1, -49.0, 1.3, .24), (-46.0, 27.6, 1.2, .2)]


# ------------------------------------------------------------------------------------------------ en qué capa se está
def capa_en(x, z):
    """Índice de la capa que manda en cada punto (−1 fuera). x, z: arrays."""
    T = trazado()
    x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
    k = np.full(x.shape, -1)
    todas = range(len(T['capas']))
    if x.size <= 64:
        C, X, Z = T['cajas'], x.reshape(-1, 1), z.reshape(-1, 1)
        todas = np.nonzero(((X >= C[:, 0]) & (X <= C[:, 2]) & (Z >= C[:, 1]) & (Z <= C[:, 3])).any(0))[0].tolist()
    for i in todas:
        c = T['capas'][i]
        a, b_, e, g = c['caja']
        m = (x >= a) & (x <= e) & (z >= b_) & (z <= g)
        if c.get('dentro'):
            m &= c['sobre'][k]
        if m.any():
            m[m] = D._dentro(c['anillo'], x[m], z[m])
            k[m] = i
    return k


def en_calzada(x, z):
    return np.array([c['tipo'] == 'calzada' for c in trazado()['capas']] + [False])[capa_en(x, z)]


# ------------------------------------------------------------------------------------------------ cotas
CELDA = .25


with open(os.path.abspath(__file__).replace('.pyc', '.py'), 'rb') as _f:      # la huella es la del código cargado, aunque alguien edite el archivo a media compilación
    _CODIGO = _f.read()


@lru_cache(None)
def _campos():
    """Calzada (rejilla de 50 cm) y aceras ya fundidas con la coronación de su bordillo (de 25 cm), en el ámbito entero. Se guarda en
    ~/.cache con la huella de este archivo, de datos.py y del relieve: la primera vez tarda medio minuto."""
    import hashlib
    h = hashlib.sha1()
    for f in (os.path.abspath(__file__).replace('.pyc', '.py'), os.path.join(D.DERIVADOS, 'mp_jaen_relieve.npz'), os.path.join(D.DERIVADOS, 'mp_jaen_catastro.json')):
        h.update(_CODIGO if f.endswith('.py') else open(f, 'rb').read())
    d = os.path.join(os.path.expanduser('~'), '.cache', 'battledebarrio', 'costa')
    ruta = os.path.join(d, f'mp_jaen_calles_{h.hexdigest()[:12]}.npz')
    if os.path.exists(ruta):
        with np.load(ruta) as q:
            return {k: q[k].astype(float) for k in q.files}
    M, _, x0, z0 = D._relieve('mp_jaen')
    T = trazado()
    X, Z = np.meshgrid(x0 + np.arange(M.shape[1]) * D.PASO, z0 + np.arange(M.shape[0]) * D.PASO)
    k = capa_en(X.ravel(), Z.ravel()).reshape(X.shape)
    tipo = np.array([c['tipo'] for c in T['capas']] + [''])[k]
    borde = np.full(X.shape, 9.0)
    for q in T['bordillos']:
        c = D._cerca(X, Z, q['linea'], True)
        borde[c] = np.minimum(borde[c], D.a_linea(X[c], Z[c], q['linea'], True)[0])
    casas = np.zeros(X.shape, bool)
    for p in D.catastro('mp_jaen')['partes']:
        casas |= D._dentro(p['anillos'][0], X, Z)
    nada = casas | (np.hypot(X - CRATER[0], Z - CRATER[1]) < CRATER[2]) & D._dentro(PLAZA, X, Z)
    lejos = borde > .8
    calz = D._suaviza(M, (tipo == 'calzada') & lejos, 2.0)
    acera = D._suaviza(M, (tipo != 'calzada') & (tipo != 'parcela') & (tipo != '') & lejos & ~nada, 1.5)
    parc = D._suaviza(M, (tipo == 'parcela') & ~nada, 2.0)
    a0, b0, a1, b1 = AMBITO
    X, Z = np.meshgrid(np.arange(a0, a1 + .01, CELDA), np.arange(b0, b1 + .01, CELDA))
    x, z = X.ravel(), Z.ravel()
    lee = lambda F: D._bilineal(F, (x - x0) / D.PASO, (z - z0) / D.PASO)  # noqa: E731
    ya, yp = lee(acera), lee(parc)
    mejor, top = np.full(x.shape, 1e9), np.zeros(x.shape)
    for q in T['bordillos']:
        P = np.array(q['linea'] + q['linea'][:1])
        c = np.nonzero(D._cerca(x, z, P, False, 3.0))[0]
        dist, s = D.a_linea(x[c], z[c], P)
        m = dist < mejor[c]
        c, dist, s = c[m], dist[m], s[m]
        S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))))
        px, pz = np.interp(s, S, P[:, 0]), np.interp(s, S, P[:, 1])
        top[c] = D._bilineal(calz, (px - x0) / D.PASO, (pz - z0) / D.PASO) + realce(px, pz)
        mejor[c] = dist
    f = 1 - D._sm(.15, 2.4, mejor)
    ya = ya * (1 - f) + top * f
    tp = np.array([c['tipo'] == 'parcela' for c in T['capas']] + [False])[capa_en(x, z)].reshape(X.shape)
    w = np.clip(2 * D._difumina(~tp, 2.2), 0, 1)                # el solar llega al borde de la acera a su cota
    w = (w * w * (3 - 2 * w)).ravel()
    lomo = np.zeros(x.shape)                                     # parterres: la grava sube hacia el centro
    for q in T['parterres']:
        c = np.nonzero(D._dentro(q['anillo'], x, z))[0]
        lomo[c] = D._sm(0.0, 1.3, D.a_linea(x[c], z[c], q['anillo'], True)[0])
    v = dict(lomo=lomo.reshape(X.shape).astype(np.float32), calzada=calz.astype(np.float32), acera=ya.reshape(X.shape).astype(np.float32), parcela=(yp * (1 - w) + ya * w).reshape(X.shape).astype(np.float32), borde=np.minimum(mejor, 9).reshape(X.shape).astype(np.float32))
    os.makedirs(d, exist_ok=True)
    tmp = f'{ruta}.{os.getpid()}.tmp.npz'
    np.savez(tmp, **v)
    os.replace(tmp, ruta)
    for f_ in os.listdir(d):
        p = os.path.join(d, f_)
        if f_.startswith('mp_jaen_calles_') and p != ruta and os.path.getmtime(p) < os.path.getmtime(ruta) - 1800:
            os.remove(p)
    return {k_: q.astype(float) for k_, q in v.items()}


def realce(x, z, alto=REALCE):
    """Altura de la coronación del bordillo sobre la calzada: la acera entera, o un dedo en los vados."""
    f = np.ones(np.shape(x))
    for vx, vz, r in VADOS:
        f = np.minimum(f, D._sm(r, r + 1.1, np.hypot(x - vx, z - vz)))
    return VADO + (alto - VADO) * f


def _fina(n, x, z):
    return D._bilineal(_campos()[n], (np.asarray(x, float) - AMBITO[0]) / CELDA, (np.asarray(z, float) - AMBITO[1]) / CELDA)


def borde(x, z):
    """Metros hasta el bordillo más cercano (9 como mucho)."""
    return _fina('borde', x, z)


def calzada(x, z, detalle=True):
    """Cota de la calzada: la medida, cae 2 cm hacia la rigola y, con detalle, baches y zanjas hundidas."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    y = D._bilineal(_campos()['calzada'], (x - _X0[0]) / D.PASO, (z - _X0[1]) / D.PASO)
    y = y - .022 * (1 - D._sm(0.0, 1.9, borde(x, z)))
    if detalle:
        T = trazado()
        y = y + .0035 * D.ruido(x, z, 1.7, 3)
        for bx, bz, r, h in T['baches']:
            d = np.hypot(x - bx, z - bz) / r
            if np.any(d < 1.7):
                e = d + .22 * D.ruido(x + bx, z - bz, r * .8, 7) + .10 * D.ruido(x, z, r * .25, 8)
                y = y - h * (1 - D._sm(.70, 1.0, e)) - .006 * (1 - D._sm(1.0, 1.6, e))
        for Q in T['zanjas']:
            a = np.array(Q)
            m = (x > a[:, 0].min()) & (x < a[:, 0].max()) & (z > a[:, 1].min()) & (z < a[:, 1].max())
            if np.any(m):
                y = y - np.where(m & D._dentro(Q, x, z), .008, 0.0)
        for tx, tz, r in T['tapas']:
            y = y - .008 * (1 - D._sm(r * 1.05, r * 2.6, np.hypot(x - tx, z - tz)))
    return y


_X0 = (-190.0, -205.0)                                    # origen de la rejilla del relieve (REGIONES['mp_jaen']['datos'])


def altura_tipo(t, x, z):
    """Cota que tendría en (x, z) un suelo del tipo t, aunque ahí mande otra capa: así casan los dos lados de cada borde."""
    if t == 'calzada':
        return calzada(x, z)
    if t == 'parcela':
        return _fina('parcela', x, z) + .010 * D.ruido(x, z, 2.3, 33)
    y = _fina('acera', x, z)
    if t == 'alcorque':
        return y - .045 + .02 * D.ruido(x, z, .28, 41)
    if t == 'arriate_acera':                              # la grava, sujeta por el fleje de acero y en lomo
        return y + .018 + (.055 + .018 * D.ruido(x, z, 1.1, 31)) * _fina('lomo', x, z)
    return y + .0025 * D.ruido(x, z, 2.1, 35)


def altura(x, z):
    """Cota del suelo terminado. Escalares o arrays. Fuera del ámbito, el relieve tal cual."""
    esc = np.ndim(x) == 0 and np.ndim(z) == 0
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    f, x, z = x.shape, x.ravel(), z.ravel()
    k = capa_en(x, z)
    y = np.array(np.atleast_1d(D.terreno(x, z)), float)
    tipos = np.array([c['tipo'] for c in trazado()['capas']] + [''])[k]
    for t in set(tipos.tolist()) - {''}:
        m = tipos == t
        y[m] = altura_tipo(t, x[m], z[m])
    return float(y[0]) if esc else y.reshape(f)


# ------------------------------------------------------------------------------------------------ enganche con datos.py
def engancha():
    """Mientras datos.py no llame aquí por su cuenta (como ya hace con las calas), con --map mp_jaen el trazado y las cotas del esqueleto son
    estos: ctx.suelo, D.altura, D.capa_en y D.trazado(). En los demás mapas no toca nada."""
    from . import ficha
    if ficha().region != 'mp_jaen' or getattr(D, '_jaen', False):
        return
    D._jaen = True
    D.altura, D.altura_tipo, D.calzada, D.capa_en, D.trazado = altura, altura_tipo, calzada, capa_en, lambda region=None: trazado()
    D.ambito = lambda: AMBITO
    D.realce = lambda q, x, z: realce(x, z, q['realce'])


engancha()
