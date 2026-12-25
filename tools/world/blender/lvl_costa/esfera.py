"""La Esfera: cúpula geodésica de lona tensada, encendida por dentro; dentro, una oficina de turismo inventada.

  gpu.sh blender -P tools/world/blender/build_map.py -- --map mp_corte_noche --level lvl_costa.level --bake none --only esfera --out <carpeta>

Cúpula: icosaedro de frecuencia 4 cortado por el ecuador (160 paños, 250 tubos, 91 nudos) sobre un zócalo de 27 cm. Tubo galvanizado con
los extremos aplastados y atornillados, lona en dos pieles (fuera y dentro), tapajuntas por fuera y dos arcos de paños acristalados.
COLOR_0.a de la lona = luz que le llega por la otra cara (luz_detras): de noche luce por fuera y de día por dentro.
Texturas propias: tools/world/lona_esfera.py (mp_esfera_lona) y tools/world/papel_esfera.py (mp_esfera_papel).
Ángulos en grados alrededor del centro: 0 = +x (este), 90 = +z (sur). Puertas en 0 y 180.
"""
import math

import numpy as np

import lona_esfera
import matlib
import papel_esfera
from lvl import geo
from lvl.geo import Frame, v_add, v_cross, v_dot, v_len, v_lerp, v_mul, v_norm, v_sub

from . import base as b
from . import esfera_piezas as p
from .esfera_piezas import BLANCO

try:
    import fotometria as F
except ImportError:                      # sin ella no hay luces horneadas
    F = None

C = (13.95, -90.30)                      # centro, medido en el relieve LiDAR y la ortofoto
Y0 = 23.66                               # suelo de la plataforma y del interior

# contorno del pavimento (cara de dentro de los muretes): (ángulo en grados, radio); 0 = +x (este), 90 = +z (sur)
_BORDE = [(29.4, 6.72), (16.6, 6.31), (3, 6.16), (-11, 6.15), (-20, 5.95), (-41, 5.78), (-52, 5.72), (-69, 5.55), (-89, 5.35), (-111, 5.35), (-132, 5.45),
          (-151, 5.50), (-169, 5.50), (-185, 5.45), (-201, 5.40), (-215, 5.30), (-230, 5.05), (-245, 4.66), (-260, 4.34)]
_RAMPA_FUERA = [(17.10, -83.52), (18.30, -84.55), (19.25, -85.70)]
_VERTICE = (16.75, -87.25)               # donde la rampa se separa del anillo
_BOCA = [(17.10 - 5.40 * i / 18, -83.52 - 1.18 * i / 18) for i in range(19)]     # borde con el paseo: los mismos puntos en las dos mallas
_RAMPA_DENTRO = [(16.35, -86.30), (15.35, -85.42), (13.90, -84.93), (11.70, -84.76)]


def radio(th):
    th = (th - 29.4) % 360.0 - 360.0 + 29.4 if th > 29.4 or th < -330.6 else th
    for (a, r), (b, s) in zip(_BORDE, _BORDE[1:]):
        if b <= th <= a:
            t = (a - th) / (a - b)
            return r + (s - r) * t
    return _BORDE[-1][1]


def en(th, r):
    a = math.radians(th)
    return C[0] + r * math.cos(a), C[1] + r * math.sin(a)


def _grosor(th):
    return .21 if th > -13 else .46 if th > -171.5 else .72 if th > -188.5 else .21 if th > -255 else .07


def _zona():
    p = [_BOCA[0], (17.32, -83.60), (18.44, -84.40), (19.44, -85.60)]
    th = 29.4
    while th >= -260:
        for t in ((th,) if abs(th + 13) > 1 and abs(th + 171.5) > 1 and abs(th + 188.5) > 1 and abs(th + 258) > 1 else (th,)):
            p.append(en(t, radio(t) + _grosor(t)))
        th -= 4.0
    for t in (-268, -278, -288, -298, -307):
        p.append(en(t, 4.32 + .07))
    p += [(16.80, -87.12), (16.28, -86.21), (15.30, -85.34), (13.88, -84.86)] + _BOCA[:0:-1]
    p = [(round(x, 3), round(z, 3)) for x, z in p]
    a = sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))
    return p if a > 0 else p[::-1]


ZONAS_SUELO = [dict(id='esfera', anillo=_zona())]


# ------------------------------------------------------------------------------------------------ medidas y colores
R, YC = 3.40, Y0 + .27                   # radio de la lona y centro de la esfera (el zócalo mide 27 cm)
HW, HP = .82, 2.24                       # hueco de las puertas: medio ancho por fuera y alto sobre el suelo
F_ESTE, F_OESTE = 3.62, 3.50             # a qué distancia del centro queda el frente de cada portada
R_ZOC = 3.47                             # cara de fuera del zócalo
R_TUBO = R - .046                        # eje de los tubos

ACERO = b.hexa('#a9adae')                # tubo galvanizado
PERFIL = b.hexa('#8d8f8c')               # tapajuntas de aluminio
MARCO = b.hexa('#31424f')                # carpintería azul gris
TORNILLO = (.30, .30, .30, .45)
LATON = (.78, .57, .29, .30)
CLARO = b.hexa('#d6cfc2')
MM = 'mp_metal_pintado'
LISO = 'plastic'                          # laminado y plástico: color liso, COLOR_0.a = rugosidad


def tinte(hexa, mat):
    """Color final de un material neutro del equipo de texturas."""
    return b.hexa(hexa, matlib.FLAT.get(mat, (.6, .6, .6))) if mat not in _SIN_TINTE else BLANCO


_SIN_TINTE = set()


# ------------------------------------------------------------------------------------------------ puertas
class Puerta:
    def __init__(self, th, frente):
        self.th, self.frente = th, frente
        self.fr = p.marco_en(C, th, Y0)

    def dentro(self, q, mas=0.0):
        d = v_sub(q, self.fr.O)
        return abs(v_dot(d, self.fr.U)) < HW + mas and d[1] < HP + mas and v_dot(d, self.fr.W) > .5

    def fondo(self, u, v, r=R):
        """Distancia al centro de la superficie de la cúpula en (u, v): la de los paños planos de verdad, no la de la esfera."""
        if r == R:
            w = self._pano(u, max(v, YC - Y0 + .002))
            if w is not None:
                return w
        return math.sqrt(max(.01, r * r - u * u - max(0.0, v + Y0 - YC) ** 2))

    def _pano(self, u, v):
        if not hasattr(self, '_tris'):
            N, T = p.geodesica(4)
            loc = [(R * v_dot(n, self.fr.U), YC - Y0 + R * n[1], R * v_dot(n, self.fr.W)) for n in N]
            self._tris = [[loc[i] for i in t] for t in T if sum(loc[i][2] for i in t) > 1.0]
        for a, c, d in self._tris:
            den = (c[1] - d[1]) * (a[0] - d[0]) + (d[0] - c[0]) * (a[1] - d[1])
            if abs(den) < 1e-9:
                continue
            x = ((c[1] - d[1]) * (u - d[0]) + (d[0] - c[0]) * (v - d[1])) / den
            y = ((d[1] - a[1]) * (u - d[0]) + (a[0] - d[0]) * (v - d[1])) / den
            if x > -1e-6 and y > -1e-6 and x + y < 1 + 1e-6:
                return x * a[2] + y * c[2] + (1 - x - y) * d[2]
        return None


ESTE, OESTE = Puerta(0.0, F_ESTE), Puerta(180.0, F_OESTE)
PUERTAS = (ESTE, OESTE)


def en_puerta(q, mas=0.0):
    return any(k.dentro(q, mas) for k in PUERTAS)


# ------------------------------------------------------------------------------------------------ luz a través de la lona
LUCES = [((C[0], Y0 + 2.62, C[1]), 3600 / 12.57), ((C[0] + .3, Y0 + 2.5, C[1] - 1.9), 120.0), ((C[0], Y0 + 2.45, C[1] + 2.0), 120.0)]
SOMBRAS = [(1.75, 2.32, -142, -46, 0, 1.06), (2.62, 2.70, 62, 118, .62, 1.92), (2.6, 2.95, 28, 48, 0, 1.65), (2.6, 2.95, 132, 152, 0, 1.65), (2.75, 3.1, -125, -65, 0, 1.02)]
SOL = v_norm((.62, .52, .30))            # sol de la mañana; solo si la ficha no trae el suyo


def luz_detras(q, n, fuera, ctx):
    """COLOR_0.a de la lona: cuánta luz le llega por la otra cara, entre 0 y 1. De noche, 1 = 9,5 unidades de luz del juego (240 lux):
    ajustado mirando el juego para que se vean la lámpara, las costuras y la suciedad sin que la tela se queme."""
    if ctx.noche:
        if not fuera:
            return .012
        e = 1.2
        for P, cd in LUCES:
            d = v_sub(q, P)
            L = max(.5, v_len(d))
            k = max(0.0, v_dot(v_norm(d), n))
            rq, tq = math.hypot(q[0] - C[0], q[2] - C[1]), math.degrees(math.atan2(q[2] - C[1], q[0] - C[0]))
            if math.hypot(P[0] - C[0], P[2] - C[1]) < .1:                       # siluetas del mobiliario
                for r0, r1, a, c, y0, y1 in SOMBRAS:
                    if rq > r0 and min(tq - a, c - tq) > -4:
                        y = P[1] + (q[1] - P[1]) * min(1, r1 / rq) - Y0
                        k *= 1 - .75 * _escalon(-.12, .12, min(y - y0 if y0 else 1, y1 - y)) * _escalon(-4, 4, min(tq - a, c - tq))
            e += cd / 25.0 / (L * L) * k
        return min(1.0, e / 9.5)
    if fuera:
        return .02
    s = getattr(ctx.ficha, 'sol', None) or SOL
    return min(1.0, (6.4 * max(0.0, v_dot(n, s)) + 1.5 * (.55 + .45 * n[1])) / 9.0)


def _escalon(a, c, x):
    t = max(0.0, min(1.0, (x - a) / (c - a)))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------ cúpula
def _es_vidrio(cen):
    """Triángulos acristalados: dos arcos bajos, al norte y al suroeste."""
    th, el = math.degrees(math.atan2(cen[2], cen[0])), math.degrees(math.asin(cen[1]))
    for eje, medio, alto in ((-88, 46, 36), (100, 40, 27)):
        d = abs((th - eje + 180) % 360 - 180)
        if d < medio and el < alto * (1 - .62 * (d / medio) ** 2):
            return True
    return False


def cupula(B, ctx):
    N, T = p.geodesica(4)
    P = [v_add((C[0], YC, C[1]), v_mul(n, R)) for n in N]
    usados = {}
    for k, t in enumerate(T):
        cen = v_norm(tuple(sum(N[i][c] for i in t) for c in range(3)))
        # base y punta: el lado más horizontal es la base
        o = sorted(t, key=lambda i: N[i][1])
        arriba = abs(N[o[0]][1] - N[o[1]][1]) <= abs(N[o[1]][1] - N[o[2]][1])
        base, punta = (o[:2], o[2]) if arriba else (o[1:], o[0])
        if abs(cen[1]) > .97:
            der = v_sub(P[base[1]], P[base[0]])
        else:
            der = v_cross((0, 1, 0), cen)
        base = sorted(base, key=lambda i: v_dot(P[i], der))
        esq = (P[base[0]], P[base[1]], P[punta])
        if _es_vidrio(cen) and not any(en_puerta(q, .12) for q in esq):
            _vidrio(B, esq, cen, k)
            continue
        el = math.degrees(math.asin(cen[1]))
        fila = 0 if el > 56 else 1 if el > 34 else 2 if el > 15 else 3
        cols = [0, 2, 4] if arriba else [1, 3, 5]
        r = b.azar('lona', k)
        vecinos = [usados.get(e) for e in ((min(i, j), max(i, j)) for i, j in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))]
        libres = [c for c in cols if (fila, c) not in vecinos] or cols
        col = r.choice(libres)
        for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            usados[min(e), max(e)] = (fila, col)
        tono = r.uniform(.93, 1.0)
        c = (tono, tono * r.uniform(.985, 1.0), tono * r.uniform(.955, 1.0))
        uv = lona_esfera.esquinas(fila, col)
        _pano(B, ctx, esq, uv, cen, c, True)
        _pano(B, ctx, esq, uv, cen, c, False)
    A = p.aristas(T)
    r = b.azar('tubos')
    lados = {}
    for t in T:
        for i, j in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            lados.setdefault((min(i, j), max(i, j)), []).append(t)
    orden = {}
    for i, j in A:
        n = v_norm(v_add(N[i], N[j]))
        a, c = (v_add((C[0], YC, C[1]), v_mul(N[q], R_TUBO)) for q in (i, j))
        bajo = min(a[1], c[1]) < Y0 + 2.15
        L = math.dist(a, c)
        for t0, t1 in p.tramos_fuera(a, c, lambda q: en_puerta(q, -.012)):
            q0, q1 = v_lerp(a, c, t0), v_lerp(a, c, t1)
            f0, f1 = t0 < 1e-6, t1 > 1 - 1e-6
            d0, d1 = ((orden.setdefault(q, 0) % 3 - 1) * .0045 for q in (i, j))
            orden[i] += 1
            orden[j] += 1
            w = .0212
            ini = [(.022, .030, .0045, d0), (.072, .030, .0045, d0), (.118, w, w, 0)] if f0 and bajo else [(.025, .029, .005, d0), (.11, w, w, 0)] if f0 else [(0, w, w, 0)]
            fin = [(-.118, w, w, 0), (-.072, .030, .0045, d1), (-.022, .030, .0045, d1)] if f1 and bajo else [(-.11, w, w, 0), (-.025, .029, .005, d1)] if f1 else [(-1e-9, w, w, 0)]
            if (t1 - t0) * L < .3:
                ini, fin = [(0, w, w, 0)], [(-1e-9, w, w, 0)]
            g = r.uniform(.9, 1.0)
            p.barra(B, MM, q0, q1, ini + fin, 6 if bajo else 5, n, (ACERO[0] * g, ACERO[1] * g, ACERO[2] * g, 1), uv0=r.uniform(0, 3), tapas=False)
        # tapajuntas por fuera
        a, c = P[i], P[j]
        for t0, t1 in p.tramos_fuera(a, c, lambda q: en_puerta(q, .012)):
            q0, q1 = v_lerp(a, c, max(t0, .045 / L)), v_lerp(a, c, min(t1, 1 - .045 / L))
            _junta(B, q0, q1, n, PERFIL if len(lados[i, j]) > 1 else tinte('#b9b4a8', MM))
    for i, n in enumerate(N):
        if en_puerta(P[i], .03):
            continue
        bajo = P[i][1] < Y0 + 2.3
        c = v_add((C[0], YC, C[1]), v_mul(n, R_TUBO))
        dentro = v_mul(n, -1)
        g = i * .7
        m = 8 if bajo else 6
        p.disco(B, MM, v_add(c, v_mul(dentro, .010)), dentro, [(.062, 0), (.060, .010)], m, tinte('#8f9596', MM), g)
        p.disco(B, 'steel', v_add(c, v_mul(dentro, .0195)), dentro, [(.0150, 0), (.0145, .014)], 6 if bajo else 4, TORNILLO, g + .3)
        p.disco(B, MM, v_add(P[i], v_mul(n, .002)), n, [(.064, 0), (.050, .016)], m, PERFIL, g)
        if bajo:
            p.disco(B, 'steel', v_add(P[i], v_mul(n, .018)), n, [(.012, 0), (.012, .007)], 6, TORNILLO, g)
    # respiradero de la cima
    p.disco(B, MM, (C[0] + .02, YC + R + .006, C[1]), (0, 1, 0), [(.13, 0), (.12, .085), (.23, .088), (.215, .112), (.09, .15)], 12, tinte('#c9c6bd', MM))
    # choque: la cúpula entera no se atraviesa andando, pero la lona no para las balas
    tris = []
    for t in T:
        for q in _sin_puertas([(*P[i], 0, 0, 0) for i in t]):
            tris += [[tuple(round(v, 2) for v in q[a][:3]) for a in (0, k, k + 1)] for k in range(1, len(q) - 1)]
    B.collider_tris(tris, surface='fabric', solid=True, shoot=False, tag='esfera')


def _sin_puertas(poly):
    """Quita a un polígono de vértices (x, y, z, …) el hueco de las puertas. Devuelve la lista de trozos."""
    for k in PUERTAS:
        fr = k.fr
        u = lambda q: v_dot(v_sub(q[:3], fr.O), fr.U)  # noqa: E731, B023
        w = sum(v_dot(v_sub(q[:3], fr.O), fr.W) for q in poly) / len(poly)
        if w < .5 or min(q[1] for q in poly) > Y0 + HP or min(u(q) for q in poly) > HW or max(u(q) for q in poly) < -HW:
            continue
        izq = p.corta_poli(poly, lambda q: -HW - u(q))
        der = p.corta_poli(poly, lambda q: u(q) - HW)
        med = p.corta_poli(p.corta_poli(p.corta_poli(poly, lambda q: u(q) + HW) or [], lambda q: HW - u(q)) or [], lambda q: q[1] - Y0 - HP)
        return [q for q in (p.limpia_poli(x) for x in (izq, der, med)) if q]
    return [poly]


def _pano(B, ctx, esq, uv, cen, c, fuera):
    """Un paño de lona: 16 triángulos con la tela algo metida hacia dentro; la piel de dentro va 1 cm detrás."""
    n = 4
    V, idx = [], {}
    for i in range(n + 1):
        for j in range(n + 1 - i):
            a, d, e = (n - i - j) / n, i / n, j / n
            q = v_add(v_add(v_mul(esq[0], a), v_mul(esq[1], d)), v_mul(esq[2], e))
            hondo = .019 * (27 * a * d * e) ** .7 + (0 if fuera else .009)
            q = v_sub(q, v_mul(cen, hondo))
            X, Y = (uv[0][k] * a + uv[1][k] * d + uv[2][k] * e for k in (0, 1))
            idx[i, j] = len(V)
            V.append((*q, X / 4, 1 - Y / 4, luz_detras(q, v_norm(v_sub(q, (C[0], YC, C[1]))), fuera, ctx)))
    F = []
    for i in range(n):
        for j in range(n - i):
            F.append((idx[i, j], idx[i + 1, j], idx[i, j + 1]))
            if i + j < n - 1:
                F.append((idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]))
    a, d, e = (V[k][:3] for k in F[0])
    if (v_dot(v_cross(v_sub(d, a), v_sub(e, a)), cen) > 0) != fuera:
        F = [(q[0], q[2], q[1]) for q in F]
    if any(min(abs(v_dot(v_sub(q, k.fr.O), k.fr.U)) for q in esq) < HW + .05 and v_dot(v_sub(esq[0], k.fr.O), k.fr.W) > .5 and min(q[1] for q in esq) < Y0 + HP for k in PUERTAS) or any(en_puerta(q, .3) for q in esq):
        V2, F2, visto = [], [], {}
        for t in F:
            for q in _sin_puertas([V[i] for i in t]):
                f = []
                for w in q:
                    k = tuple(round(x, 4) for x in w[:3])
                    if k not in visto:
                        visto[k] = len(V2)
                        V2.append(w)
                    f.append(visto[k])
                if len(set(f)) == len(f):
                    F2.append(tuple(f))
        V, F = V2, F2
        if not F:
            return
    k = c if fuera else (c[0] * .97, c[1] * .97, c[2] * .96)
    p.emite(B, 'mp_esfera_lona', [q[:3] for q in V], F, [q[3:5] for q in V], [(*k, q[5]) for q in V], 'vc', True)


def _vidrio(B, esq, cen, k):
    """Paño acristalado: bastidor azul gris por las dos caras y vidrio oscuro."""
    r = b.azar('vidrio', k)
    m = tuple(sum(q[c] for q in esq) / 3 for c in range(3))
    o = list(esq) if v_dot(v_cross(v_sub(esq[1], esq[0]), v_sub(esq[2], esq[0])), cen) > 0 else [esq[0], esq[2], esq[1]]
    n = v_norm(v_cross(v_sub(o[1], o[0]), v_sub(o[2], o[0])))
    met = lambda q, f, h: v_add(v_lerp(q, m, f), v_mul(n, h))  # noqa: E731
    for i in range(3):
        a, d = o[i], o[(i + 1) % 3]
        L = math.dist(a, d)
        A0, D0, A1, D1, A2, D2 = met(a, 0, -.003), met(d, 0, -.003), met(a, .155, .004), met(d, .155, .004), met(a, .175, -.012), met(d, .175, -.012)
        for q, s in (((A0, D0, D1, A1), 1), ((A1, D1, D2, A2), 1)):
            B.quad_uv(MM, q, [(0, 0), (L, 0), (L - .06, .05), (.06, .05)], MARCO, 'vc')
        A0, D0, A1, D1 = met(a, 0, -.018), met(d, 0, -.018), met(a, .175, -.022), met(d, .175, -.022)
        B.quad_uv(MM, (D0, A0, A1, D1), [(0, 0), (L, 0), (L - .06, .05), (.06, .05)], MARCO, 'vc')
        B.quad_uv(MM, (A2, D2, D1, A1), [(0, 0), (L, 0), (L, .01), (0, .01)], MARCO, 'vc')      # canto que mira al vidrio
    v = [met(q, .165, -.014) for q in o]
    g = r.uniform(.85, 1.15)
    B.quad_uv('mp_vidrio', v, [(0, 0), (1, 0), (.5, .87)], (.012 * g, .040 * g, .085 * g, r.uniform(.60, .74)), 'vc')


def _junta(B, a, c, n, color):
    """Tapajuntas: pletina con los cantos matados, atornillada sobre la unión de dos paños."""
    d = v_norm(v_sub(c, a))
    n = v_norm(v_sub(n, v_mul(d, v_dot(n, d))))
    l_ = v_cross(d, n)
    L = math.dist(a, c)
    perf = [(-.030, -.0075), (-.024, .0065), (.024, .0065), (.030, -.0075)]
    pt = lambda q, s: v_add(q, v_add(v_mul(l_, s[0]), v_mul(n, s[1])))  # noqa: E731
    for i in range(3):
        q = [pt(a, perf[i + 1]), pt(a, perf[i]), pt(c, perf[i]), pt(c, perf[i + 1])]
        if v_dot(v_cross(v_sub(q[1], q[0]), v_sub(q[2], q[0])), n) < 0:
            q.reverse()
        B.quad_uv(MM, q, [(0, .02 * i), (0, .02 * i + .02), (L, .02 * i + .02), (L, .02 * i)] if q[0] == pt(a, perf[i + 1]) else [(L, .02 * i), (L, .02 * i + .02), (0, .02 * i + .02), (0, .02 * i)], color, 'vc')


# ------------------------------------------------------------------------------------------------ piezas en arco
def arco(B, mat, th0, th1, perfil, n, color=BLANCO, modo='vc', cerrado=True, testas=True, suave=False, y=Y0, c=C, uv=None):
    """Perfil [(radio, alto)] barrido en arco. Cerrado: las caras se orientan solas hacia fuera. Abierto: la cara vista queda a la derecha del
    recorrido del perfil (si sube, mira hacia fuera; si va hacia el centro, mira hacia arriba)."""
    A = [math.radians(th0 + (th1 - th0) * i / n) for i in range(n + 1)]
    pts = [(c[0] + r * math.cos(a), y + v, c[1] + r * math.sin(a)) for a in A for r, v in perfil]
    m = len(perfil)
    area = sum(perfil[i - 1][0] * perfil[i][1] - perfil[i][0] * perfil[i - 1][1] for i in range(m)) if cerrado else 1
    rm = sum(q[0] for q in perfil) / m
    caras, U = [], []
    s = [0.0]
    for i in range(1, m + 1):
        s.append(s[-1] + math.dist(perfil[i - 1], perfil[i % m]))
    for i in range(n):
        for j in range(m if cerrado else m - 1):
            k = (j + 1) % m
            f = [(i * m + j), (i * m + k), ((i + 1) * m + k), ((i + 1) * m + j)]
            a0, a1 = (abs(A[0] - A[q]) * rm for q in (i, i + 1))
            w = [(a0, s[j]), (a0, s[j + 1]), (a1, s[j + 1]), (a1, s[j])]
            if uv:
                w = [uv(i, j), uv(i, j + 1), uv(i + 1, j + 1), uv(i + 1, j)]
            if (area > 0) != (th1 > th0):                       # antihorario y ángulo creciente (de este a sur): ya mira hacia fuera
                f.reverse()
                w.reverse()
            caras.append(tuple(f))
            U.append(w)
    p.emite(B, mat, pts, caras, U, color, modo, suave)
    if cerrado and testas and abs(abs(th1 - th0) - 360) > .1:
        for i, cara in ((0, 0), (n, 1)):
            q = [pts[i * m + j] for j in range(m)]
            w = [(perfil[j][0], perfil[j][1]) for j in range(m)]
            t = (-math.sin(A[i]), 0, math.cos(A[i]))
            hacia = v_mul(t, (1 if cara else -1) * (1 if th1 > th0 else -1))
            if v_dot(geo.poly_normal(q), hacia) < 0:
                q.reverse()
                w.reverse()
            B.quad_uv(mat, q, w, color, 'vc')


def rect(r0, r1, v0, v1, k=.006):
    """Perfil rectangular con los cantos matados."""
    return [(r0 + k, v0), (r1 - k, v0), (r1, v0 + k), (r1, v1 - k), (r1 - k, v1), (r0 + k, v1), (r0, v1 - k), (r0, v0 + k)]


def papel(B, celda, q, rug=.55, k=1.0, modo='vc', sub=(1, 1)):
    """Una celda de los impresos en el cuadrilátero q = (abajo izquierda, abajo derecha, arriba derecha, arriba izquierda) visto de frente."""
    u0, v0, u1, v1 = papel_esfera.uv(celda)
    nu, nv = sub
    for i in range(nu):
        for j in range(nv):
            pt = lambda a, c: v_lerp(v_lerp(q[0], q[1], a), v_lerp(q[3], q[2], a), c)  # noqa: E731
            e = [(i / nu, j / nv), ((i + 1) / nu, j / nv), ((i + 1) / nu, (j + 1) / nv), (i / nu, (j + 1) / nv)]
            B.quad_uv('mp_esfera_papel', [pt(*x) for x in e], [(u0 + (u1 - u0) * a, v0 + (v1 - v0) * c) for a, c in e], (k, k, k, rug), modo)


# ------------------------------------------------------------------------------------------------ zócalo y portadas
def zocalo(B, ctx):
    g = math.degrees(math.asin((HW - .02) / R_ZOC))
    blanco = tinte('#d9d3c6', 'mp_hormigon')
    y1 = YC - Y0 - .004
    for a, c in ((g, 180 - g), (180 + g, 360 - g)):
        n = 28
        arco(B, 'mp_hormigon', a, c, [(R_ZOC, -.30), (R_ZOC, y1 - .016), (R_ZOC - .016, y1)], n, blanco, cerrado=False, suave=False)
        arco(B, 'mp_hormigon', a, c, [(R_ZOC - .016, y1), (3.29, y1)], n, blanco, cerrado=False)
        arco(B, 'mp_hormigon', a, c, [(3.29, y1), (3.29, -.02)], n, blanco, cerrado=False)
        for th, s in ((a, 1), (c, -1)):                                       # testas junto a las puertas
            q = [(*(lambda e: (e[0], Y0 + v, e[1]))(en(th, r_)),) for r_, v in ((3.29, -.05), (R_ZOC, -.05), (R_ZOC, y1 - .016), (R_ZOC - .016, y1), (3.29, y1))]
            t = math.radians(th)
            if v_dot(geo.poly_normal(q), (math.sin(t) * s, 0, -math.cos(t) * s)) < 0:
                q.reverse()
            B.quad_uv('mp_hormigon', q, [(math.dist((x, z), C), y - Y0) for x, y, z in q], blanco, 'vc')
        k = 14
        for i in range(k):                                                    # choque, por cuerdas
            m = a + (c - a) * (i + .5) / k
            e = en(m, 3.38)
            B.collider_obox((e[0], Y0 - .1, e[1]), (.19, .1 + y1, 2 * 3.47 * math.sin(math.radians((c - a) / k / 2)) + .01), -math.radians(m), 'concrete')
    # pletinas de anclaje en los nudos del pie
    for i in range(20):
        th = i * 18.0
        if any(abs((th - q.th + 180) % 360 - 180) < 17 for q in PUERTAS):
            continue
        fr = p.marco_en(C, th, Y0, R_ZOC)
        p.bloque(B, MM, fr, -.05, .05, .10, y1 + .03, -.002, .008, .003, tinte('#8f9596', MM), 'vc', 'k')
        for u in (-.028, .028):
            p.disco(B, 'steel', fr.p(u, .15, .008), fr.W, [(.011, 0), (.011, .008)], 6, TORNILLO, i)


def _aro(B, P, r, color, mat=MM):
    """Aro que remata la lona alrededor de un hueco: sube por un lado, cruza y baja por el otro."""
    k = P
    L = [(-HW, .24 + (HP - .26) * i / 80) for i in range(81)] + [(-HW + .02 + (2 * HW - .04) * i / 80, HP) for i in range(81)]
    L += [(HW, HP - .02 - (HP - .26) * i / 80) for i in range(81)]
    L = [(u, v, k.fondo(u, v) - .016) for u, v in L]

    def afina(q):                                                               # se queda con los quiebros: donde el hueco cruza una junta
        d = [math.dist(x, v_add(q[0], v_mul(v_sub(q[-1], q[0]), v_dot(v_sub(x, q[0]), v_sub(q[-1], q[0])) / max(1e-9, v_dot(v_sub(q[-1], q[0]), v_sub(q[-1], q[0])))))) for x in q]
        i = max(range(len(q)), key=lambda j: d[j])
        return afina(q[:i + 1])[:-1] + afina(q[i:]) if d[i] > .003 and 0 < i < len(q) - 1 else [q[0], q[-1]]
    L = afina(L[:81])[:-1] + afina(L[80:163])[:-1] + afina(L[162:])
    B.tube(mat, [k.fr.p(*q) for q in L], r, 8, color)
    # faldilla de lona soldada al aro
    return L


def portada_este(B, ctx):
    k, fr, W = ESTE, ESTE.fr, F_ESTE
    _aro(B, k, .034, MARCO)
    for s in (-1, 1):
        u0, u1 = sorted((s * HW, s * (HW - .06)))
        p.bloque(B, MM, fr, u0, u1, -.05, HP, W - .06, W, .004, MARCO)
    p.bloque(B, MM, fr, -HW + .06, HW - .06, HP - .07, HP, W - .06, W, .004, MARCO, sin='lr')
    # costados acristalados, con un travesaño
    for s in (-1, 1):
        u = s * (HW - .03)
        vs = [.05, .27, .55, .85, 1.10, 1.10, 1.4, 1.7, 1.95, HP - .06]
        for a, c in zip(vs, vs[1:]):
            if a == c:
                continue
            q = [fr.p(u, a, k.fondo(u, a) - .01), fr.p(u, a, W - .05), fr.p(u, c, W - .05), fr.p(u, c, k.fondo(u, c) - .01)]
            B.quad_uv('mp_vidrio', q if s < 0 else q[::-1], [(0, 0), (1, 0), (1, 1), (0, 1)], (.014, .044, .090, .52), 'vc')
        for v, h in ((-.02, .09), (1.08, .05), (HP - .07, .07)):
            a = k.fondo(u, v + h) - .03
            p.bloque(B, MM, fr, *sorted((s * (HW - .012), s * (HW - .048))), v, v + h, a, W - .05, .003, MARCO, sin='fk')
    # visera: chapa plegada con rótulo en el canto
    A, V, top = HW + .16, W + .50, HP + .16
    us = [-A, -HW, -.41, 0, .41, HW, A]
    alto = [k.fondo(u, HP + .16) - .004 for u in us]
    bajo = [k.fondo(u, HP + .002) - .010 for u in us]
    for i in range(len(us) - 1):
        a, c = us[i], us[i + 1]
        B.poly(MM, [fr.p(a, HP + .125, V - .02), fr.p(c, HP + .125, V - .02), fr.p(c, HP + .16, alto[i + 1]), fr.p(a, HP + .16, alto[i])], MARCO, 'vc', fr)
        B.poly(MM, [fr.p(c, HP + .002, V - .02), fr.p(a, HP + .002, V - .02), fr.p(a, HP + .002, bajo[i]), fr.p(c, HP + .002, bajo[i + 1])], tinte('#cfd3d2', MM), 'vc', fr)
    for s in (-1, 1):
        u0, u1 = sorted((s * A, s * (A - .03)))
        w = max(k.fondo(u, HP - .01) for u in (u0, u1)) + .003
        p.bloque(B, MM, fr, u0, u1, HP - .01, top, w, V, .004, MARCO, sin='f')
        n = 5                                                                   # cuña que sigue la curva de la cúpula
        vs = [HP - .006 + (top - .004 - HP + .006) * i / n for i in range(n + 1)]
        for u, g in ((u0, -1), (u1, 1)):
            q = [fr.p(u, vs[0], w + .01), fr.p(u, vs[-1], w + .01)] + [fr.p(u, v, k.fondo(u, v) - .004) for v in vs[::-1]]
            q = q if v_dot(geo.poly_normal(q), fr.U) * g > 0 else q[::-1]
            B.poly(MM, q, MARCO, 'vc', fr)
        q = [fr.p(u0, top, w + .01), fr.p(u1, top, w + .01), fr.p(u1, top, k.fondo(u1, top) - .004), fr.p(u0, top, k.fondo(u0, top) - .004)]
        B.poly(MM, q if geo.poly_normal(q)[1] > 0 else q[::-1], MARCO, 'vc', fr)
    p.bloque(B, MM, fr, -A, A, HP - .02, top, V - .03, V, .005, MARCO)
    ancho = (top - HP - .012) * 1216 / 108
    papel(B, 'banda', [fr.p(-ancho / 2, HP - .008, V + .001), fr.p(ancho / 2, HP - .008, V + .001), fr.p(ancho / 2, top - .012, V + .001), fr.p(-ancho / 2, top - .012, V + .001)], .4, sub=(6, 1))
    p.bloque(B, MM, fr, -.62, .62, HP - .012, HP + .004, W + .12, W + .17, .003, tinte('#cfd3d2', MM))
    B.quad_uv('emit', [fr.p(-.6, HP - .013, W + .13), fr.p(.6, HP - .013, W + .13), fr.p(.6, HP - .013, W + .16), fr.p(-.6, HP - .013, W + .16)], [(0, 0)] * 4, (1, .80, .55, .16 if ctx.noche else .02), 'vc')
    # dos brazos que alumbran el rótulo
    for u in (-.55, .55):
        B.tube('iron', [fr.p(u, top - .02, V - .06), fr.p(u, top + .16, V + .02), fr.p(u, top + .20, V + .16), fr.p(u, top + .17, V + .22)], .008, 6, (.04, .05, .06, 1))
        e = v_norm(v_sub(fr.p(u, HP + .06, V), fr.p(u, top + .17, V + .22)))
        p.disco(B, MM, v_add(fr.p(u, top + .17, V + .22), v_mul(e, -.03)), e, [(.012, 0), (.03, .015), (.045, .07)], 10, MARCO, suave=True, tapa=False)
        p.disco(B, 'emit', v_add(fr.p(u, top + .17, V + .22), v_mul(e, .035)), e, [(.040, 0), (.040, .001)], 10, (1, .80, .55, .20 if ctx.noche else .01))
    # hojas, abiertas hacia fuera
    for s, ang in ((-1, 97), (1, 82)):
        _hoja(B, fr.p(s * (HW - .065), .02, W + .015), fr, s, math.radians(ang))
    # umbral, felpudo y cartel del horario
    p.bloque(B, 'steel', fr, -HW + .06, HW - .06, -.06, .006, 3.26, W + .02, .004, (.46, .46, .45, .42), sin='b')
    _felpudo(B, fr, 2.45)
    q = HW - .017
    papel(B, 'horario', [fr.p(q, 1.28, W - .30), fr.p(q, 1.28, W - .46), fr.p(q, 1.50, W - .46), fr.p(q, 1.50, W - .30)], .5)
    e = fr.p(0, 0, 0)
    for s in (-1, 1):
        a, d = fr.p(s * (HW - .03), -.05, 3.05), fr.p(s * (HW - .03), -.05, W)
        m = v_lerp(a, d, .5)
        B.collider_obox(m, (.07, HP, W - 3.05), math.atan2(fr.W[0], fr.W[2]), 'glass')
    del e


def _hoja(B, o, fr, s, ang):
    """Hoja de vidrio con bastidor. o: bisagra; s: lado (−1 izquierda visto desde fuera); ang: cuánto está abierta."""
    # cerrada iría hacia el centro (−s·U); abierta gira hacia +W
    U = v_add(v_mul(fr.U, -s * math.cos(ang)), v_mul(fr.W, math.sin(ang)))
    W = v_cross(U, (0, 1, 0))
    f = Frame(o, U, (0, 1, 0), W)
    a, h = HW - .072, HP - .10
    for u0, u1, v0, v1, sin in ((0, .05, 0, h, ''), (a - .05, a, 0, h, ''), (.05, a - .05, 0, .10, 'lr'), (.05, a - .05, h - .06, h, 'lr')):
        p.bloque(B, MM, f, u0, u1, v0, v1, -.02, .02, .003, MARCO, sin=sin)
    B.quad_uv('mp_vidrio', [f.p(.045, .09, 0), f.p(a - .045, .09, 0), f.p(a - .045, h - .05, 0), f.p(.045, h - .05, 0)], [(0, 0), (1, 0), (1, 1), (0, 1)], (.020, .040, .055, .20), 'vc')
    for w, g in ((.004, 1), (-.004, -1)):                                       # cenefa en el vidrio, a la altura de los ojos
        x0, y0, x1, y1 = papel_esfera.uv('vinilo')
        x1 = x0 + (x1 - x0) * .55
        q = [f.p(.05, 1.28, w), f.p(a - .05, 1.28, w), f.p(a - .05, 1.352, w), f.p(.05, 1.352, w)]
        uv = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        B.quad_uv('mp_esfera_papel', q if g > 0 else q[::-1], uv if g > 0 else uv[::-1], (1, 1, 1, .3), 'vc')
    for w in (.05, -.05):
        B.tube('steel', [f.p(a - .075, .80, w * .45), f.p(a - .075, .82, w), f.p(a - .075, 1.18, w), f.p(a - .075, 1.20, w * .45)], .011, 8, (.55, .55, .54, .28))
    m = f.p(a / 2, 0, 0)
    B.collider_obox((m[0], Y0, m[2]), (.05, HP - .06, a), math.atan2(U[0], U[2]), 'glass')


def _felpudo(B, fr, w):
    p.bloque(B, 'mp_madera', fr, -.61, .61, -.02, .012, w - .36, w + .36, .004, (.09, .08, .07, 1), sin='bt')
    papel(B, 'felpudo', [fr.p(.61, .012, w - .36), fr.p(-.61, .012, w - .36), fr.p(-.61, .012, w + .36), fr.p(.61, .012, w + .36)], .95)


def portada_oeste(B, ctx):
    """Puerta de atrás: bastidor de tubo, costados y techo de lona, y la hoja de lona enrollada con sus correas."""
    k, fr, W = OESTE, OESTE.fr, F_OESTE
    _aro(B, k, .034, ACERO)
    y = HP - .03
    B.tube(MM, [fr.p(-HW, -.02, W), fr.p(-HW, y - .06, W), fr.p(-HW + .06, y, W), fr.p(HW - .06, y, W), fr.p(HW, y - .06, W), fr.p(HW, -.02, W)], .024, 10, ACERO)
    for s in (-1, 1):
        for v in (.10, 1.12, y - .02):
            p.tubo(B, MM, fr.p(s * HW, v, k.fondo(HW, v) - .02), fr.p(s * HW, v, W), .017, 6, ACERO, False)
        p.disco(B, MM, fr.p(s * HW, 0, W), (0, 1, 0), [(.06, 0), (.06, .008), (.03, .012), (.028, .05)], 10, ACERO, tapa=False)
        vs = [.10, .35, .7, 1.05, 1.4, 1.75, y - .02]
        for d, cara in ((.016, 1), (-.006, -1)):                                # lona de los costados, dos pieles
            V, F, uv, col = [], [], [], []
            for i, v in enumerate(vs):
                for t in (0, .5, 1):
                    w = k.fondo(HW, v) - .01 + (W + .012 - k.fondo(HW, v)) * t
                    hondo = .012 * math.sin(math.pi * t) * math.sin(math.pi * i / 6)
                    q = fr.p(s * (HW + d - hondo), v, w)
                    V.append(q)
                    uv.append((w, v))
                    n = v_mul(fr.U, s)
                    a = luz_detras(q, n, True, ctx) * .55 if cara > 0 else luz_detras(q, n, False, ctx)
                    col.append((.93, .86, .72, a))
            for i in range(len(vs) - 1):
                for j in range(2):
                    q = (i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3)
                    F.append(q if (s < 0) == (cara > 0) else q[::-1])
            p.emite(B, 'mp_lona', V, F, uv, col, 'vc', True)
    # techo con caída y faldón recortado en ondas
    us = [-HW - .03, -.41, 0, .41, HW + .03]
    for cara in (1, -1):
        V, uv, col = [], [], []
        for u in us:
            for t in (0, .5, 1):
                a = k.fondo(u, HP + .035) - .008
                w = a + (W + .10 - a) * t
                q = fr.p(u, HP + .035 - .055 * t - .015 * math.sin(math.pi * t) + (.0 if cara > 0 else -.006), w)
                V.append(q)
                uv.append((u, w))
                col.append((.93, .86, .72, luz_detras(q, (0, 1, 0), cara > 0, ctx) * (.6 if cara > 0 else 1)))
        F = [(i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3) for i in range(4) for j in range(2)]
        F = [q[::-1] for q in F] if (geo.poly_normal([V[i] for i in F[0]])[1] > 0) != (cara > 0) else F
        p.emite(B, 'mp_lona', V, F, uv, col, 'vc', True)
    n = 12
    for i in range(n):                                                          # faldón
        a, c = -HW - .03 + (2 * HW + .06) * i / n, -HW - .03 + (2 * HW + .06) * (i + 1) / n
        for g in (1, -1):
            q = [fr.p(a, HP - .02, W + .10), fr.p(a, HP - .115, W + .115), fr.p((a + c) / 2, HP - .15, W + .122), fr.p(c, HP - .115, W + .115), fr.p(c, HP - .02, W + .10)]
            uv = [(a, 0), (a, .1), ((a + c) / 2, .13), (c, .1), (c, 0)]
            col = b.hexa('#2f6076') if i % 2 else (.93, .86, .72, 1)
            B.quad_uv('mp_lona', q if g > 0 else q[::-1], uv if g > 0 else uv[::-1], (*col[:3], .10 if ctx.noche else .25), 'vc')
    # hoja enrollada, por dentro del bastidor
    c0, L = HP - .20, HW - .06
    V, F, uv = [], [], []
    m = 9
    for i in range(m):
        u = -L + 2 * L * i / (m - 1)
        r = .082 + .007 * math.sin(i * 2.1) - (.014 if i in (2, 4, 6) else 0)
        for j in range(12):
            g = 2 * math.pi * j / 12
            V.append(fr.p(u, c0 + r * math.sin(g) * .96 - .010 * math.sin(math.pi * i / (m - 1)), W - .13 + r * math.cos(g)))
            uv.append((u, .52 * j / 12))
    for i in range(m - 1):
        for j in range(12):
            F.append((i * 12 + j, i * 12 + (j + 1) % 12, (i + 1) * 12 + (j + 1) % 12, (i + 1) * 12 + j))
    uvc = [[(uv[a][0], uv[a][1] if not (a % 12 == 0 and b_ % 12 == 11 or a % 12 == 0 and f[0] % 12 == 11) else .52) for a, b_ in zip(f, f[1:] + f[:1])] for f in F]
    if v_dot(geo.poly_normal([V[i] for i in F[0]]), v_sub(V[0], fr.p(-L, c0, W - .13))) < 0:
        F, uvc = [f[::-1] for f in F], [u[::-1] for u in uvc]
    p.emite(B, 'mp_lona', V, F, uvc, (.90, .82, .68, .05), 'vc', True)
    for s in (0, 1):                                                            # espiral de las puntas
        e = v_mul(fr.U, 1 if s else -1)
        p.disco(B, 'mp_lona', fr.p(L if s else -L, c0, W - .13), e, [(.082, 0), (.055, .006), (.05, -.004), (.025, .004), (.0, -.002)], 12, (.80, .72, .58, .04), tapa=False)
    for u in (-.38, 0, .38):                                                    # correas
        P = [fr.p(u, y - .02, W - .02), fr.p(u, c0 + .03, W - .035), fr.p(u, c0 - .05, W - .055), fr.p(u, c0 - .085, W - .13), fr.p(u, c0 - .05, W - .215), fr.p(u, c0 + .05, W - .205), fr.p(u, y - .02, W - .03)]
        for a, c in zip(P, P[1:]):
            q = [v_add(a, v_mul(fr.U, -.0125)), v_add(c, v_mul(fr.U, -.0125)), v_add(c, v_mul(fr.U, .0125)), v_add(a, v_mul(fr.U, .0125))]
            for g in (q, q[::-1]):
                B.quad_uv('mp_lona', g, [(0, 0), (0, .08), (.025, .08), (.025, 0)], (.10, .16, .20, 0), 'vc')
    p.bloque(B, 'steel', fr, -HW + .04, HW - .04, -.06, .006, 3.26, W + .02, .004, (.46, .46, .45, .42), sin='b')
    _felpudo(B, fr, 2.45)
    for s in (-1, 1):
        m = fr.p(s * HW, -.05, (3.05 + W) / 2)
        B.collider_obox(m, (.06, HP, W - 3.05), math.atan2(fr.W[0], fr.W[2]), 'fabric')


# ------------------------------------------------------------------------------------------------ interior
def interior(B, ctx):
    madera, oscuro = tinte('#b98a57', 'mp_madera'), tinte('#4a3626', 'mp_madera')
    azul, crema = (*b.hexa('#234a61')[:3], .55), (*b.hexa('#d9cdb6')[:3], .6)
    # suelo de terrazo con rosa de los vientos embutida
    c36 = lambda r_, n=40: [en(i * 360 / n, r_) for i in range(n)]  # noqa: E731
    norte = math.radians(56.3 - 90)
    e = [(C[0] + r_ * math.cos(norte + math.pi * i / 8), C[1] + r_ * math.sin(norte + math.pi * i / 8)) for i, r_ in enumerate([1.17, .30, .80, .30] * 4)]
    t = lambda h: tinte(h, 'mp_terrazo')  # noqa: E731
    base_, borde = t('#cfc4b2'), t('#4e6673')
    b.tapa(B, 'mp_terrazo', [c36(3.34), c36(1.42)], Y0, base_)
    b.tapa(B, 'mp_terrazo', [c36(1.42), c36(1.33)], Y0, borde)
    b.tapa(B, 'mp_terrazo', [c36(1.33), e], Y0, base_)
    for i in range(16):
        q = [C, e[i], e[(i + 1) % 16]]
        q = q if b.area(q) > 0 else q[::-1]
        b.tapa(B, 'mp_terrazo', [q], Y0, t('#33505f') if i % 2 else t('#b86f55') if i in (0, 14) and False else t('#d9a77e') if i % 4 == 2 else t('#e6dcc9'))
    # mostrador
    a0, a1 = -142, -46
    arco(B, 'mp_madera', a0 - 1.2, a1 + 1.2, rect(1.72, 2.34, 1.020, 1.062, .008), 14, madera)
    arco(B, LISO, a0, a1, rect(1.80, 2.28, .10, 1.02, .003), 14, azul)
    arco(B, LISO, a0 + 1, a1 - 1, rect(1.86, 2.24, 0, .10, .002), 14, (.02, .023, .027, .5))
    n = 40
    for i in range(n):                                                        # listones del frente
        th = a0 + .8 + (a1 - a0 - 1.6) * i / (n - 1)
        f = p.marco_en(C, th + 180, Y0, 0)                                    # mira al centro
        q = [f.p(u, v, w) for u, w in ((-.017, -1.80), (-.013, -1.775), (.013, -1.775), (.017, -1.80)) for v in (.12, .985)]
        for j in range(3):
            B.quad_uv('mp_madera', [q[2 * j], q[2 * j + 2], q[2 * j + 3], q[2 * j + 1]], [(.12, i * .11 + j * .02), (.12, i * .11 + j * .02 + .02), (.985, i * .11 + j * .02 + .02), (.985, i * .11 + j * .02)], madera, 'vc')
    arco(B, 'emit', a0 + 1, a1 - 1, [(1.758, 1.018), (1.772, 1.018)], 14, (1, .78, .52, .10 if ctx.noche else .02), cerrado=False)
    for i in range(6):
        th = a0 + (a1 - a0) * (i + .5) / 6
        q = en(th, 2.03)
        B.collider_obox((q[0], Y0, q[1]), (.60, 1.06, .60), -math.radians(th), 'wood')
    # encima: pantalla y teclado, folletos, timbre, plano y papeles
    f = p.marco_en(C, -118, Y0 + 1.062, 2.06)                                 # W hacia fuera: la pantalla mira a quien atiende
    p.bloque(B, 'plastic', f, -.12, .12, 0, .012, -.10, .08, .004, (.03, .03, .035, .5))
    p.bloque(B, 'plastic', f, -.02, .02, .01, .20, -.05, -.03, .004, (.03, .03, .035, .5))
    p.bloque(B, 'plastic', f, -.26, .26, .12, .44, -.035, -.008, .006, (.03, .03, .035, .45))
    papel(B, 'pantalla', [f.p(-.245, .137, -.0075), f.p(.245, .137, -.0075), f.p(.245, .425, -.0075), f.p(-.245, .425, -.0075)], .15)
    p.bloque(B, 'plastic', f, -.20, .20, 0, .016, .10, .235, .004, (.03, .03, .035, .5))
    papel(B, 'teclado', [f.p(-.195, .0165, .23), f.p(.195, .0165, .23), f.p(.195, .0165, .105), f.p(-.195, .0165, .105)], .5)
    for th, cel in ((-96, (0, 5, 9)), (-60, (13, 16, 3))):
        f = p.marco_en(C, th + 180, Y0 + 1.062, -1.88)
        p.bloque(B, 'mp_madera', f, -.19, .19, 0, .018, -.05, .05, .004, oscuro)
        for i, k in enumerate(cel):
            _folletos(B, f.sub(-.122 + .122 * i, .018, .02), k, .10, .20, 10, 14, True)
    p.disco(B, 'steel', (*(lambda q: (q[0], Y0 + 1.062, q[1]))(en(-78, 1.92)),), (0, 1, 0), [(.040, 0), (.042, .006), (.036, .012), (.036, .016), (.030, .032), (.014, .042), (.006, .044), (.006, .054)], 12, LATON, suave=True)
    f = p.marco_en(C, -108 + 180, Y0 + 1.062, -1.96)
    _plano_plegado(B, f)
    f = p.marco_en(C, -86 + 178, Y0 + 1.062, -2.05)
    p.bloque(B, LISO, f, -.105, .105, 0, .034, -.148, .148, .002, (.80, .77, .70, .8), sin='bt')
    papel(B, 'papel', [f.p(-.105, .034, .148), f.p(.105, .034, .148), f.p(.105, .034, -.148), f.p(-.105, .034, -.148)], .8)
    p.barra(B, 'plastic', f.p(-.05, .040, .06), f.p(.045, .040, -.05), [(0, .002, .002, 0), (.012, .0045, .0045, 0), (-1e-9, .0045, .0045, 0)], 6, (0, 1, 0), (.03, .09, .16, .4))
    # aparador de atrás con archivadores
    a0, a1 = -126, -62
    arco(B, LISO, a0, a1, rect(2.78, 3.14, .07, .72, .004), 9, crema)
    arco(B, 'mp_madera', a0 - .6, a1 + .6, rect(2.755, 3.16, .72, .748, .005), 9, madera)
    arco(B, LISO, a0 + 1, a1 - 1, rect(2.83, 3.10, 0, .07, .002), 9, (.02, .023, .027, .5))
    for i in range(1, 6):                                                     # juntas y tiradores de las puertas
        f = p.marco_en(C, a0 + (a1 - a0) * i / 6 + 180, Y0, -2.7795)
        p.bloque(B, 'plastic', f, -.002, .002, .09, .71, 0, .002, .0005, (.02, .02, .02, .8), sin='k')
        p.bloque(B, 'steel', f, .03, .042, .50, .62, 0, .018, .003, LATON, sin='k')
    r = b.azar('lomos')
    th, k = -123.0, 0
    while th < -99:
        g = r.uniform(.036, .060)
        h = r.uniform(.25, .31)
        cae = 0.0 if th < -103 else .16
        f = p.marco_en(C, th + 180, Y0 + .748, -2.86)
        f = Frame(f.O, v_norm(v_add(f.U, (0, cae, 0))), v_norm(v_add((0, 1, 0), v_mul(f.U, -cae))), f.W) if cae else f
        col = r.choice([b.hexa(x) for x in ('#1f4e6b', '#c9826a', '#f3e8d2', '#e0a13c', '#5c7a4d', '#24333c')])
        p.bloque(B, LISO, f, 0, g, 0, h, -.20, 0, .003, (*col[:3], .6), sin='bf')
        papel(B, f'lomo{k % 20}', [f.p(0, 0, 0), f.p(g, 0, 0), f.p(g, h, 0), f.p(0, h, 0)], .6)
        th += math.degrees((g + .002) / 2.86)
        k += 1
    for th in (-92, -84, -76):                                                 # cajas de folletos
        f = p.marco_en(C, th + 180, Y0 + .748, -2.95)
        p.bloque(B, 'mp_madera', f, -.13, .13, 0, .13, -.15, .15, .003, tinte('#c49a6c', 'mp_madera'), sin='b')
    for i in range(5):
        q = en(a0 + (a1 - a0) * (i + .5) / 5, 2.96)
        B.collider_obox((q[0], Y0, q[1]), (.40, .75, .68), -math.radians(a0 + (a1 - a0) * (i + .5) / 5), 'wood')
    # taburete
    for th, r_ in ((-101, 2.52),):
        q = en(th, r_)
        p.disco(B, 'mp_madera', (q[0], Y0 + .66, q[1]), (0, 1, 0), [(.15, 0), (.172, .010), (.172, .030), (.160, .040)], 16, madera, suave=False)
        for i in range(4):
            g = i * math.pi / 2 + .4
            p.tubo(B, 'iron', (q[0] + .20 * math.cos(g), Y0, q[1] + .20 * math.sin(g)), (q[0] + .11 * math.cos(g), Y0 + .665, q[1] + .11 * math.sin(g)), .011, 6, (.03, .035, .04, 1))
        B.tube('iron', [(q[0] + .165 * math.cos(g), Y0 + .25, q[1] + .165 * math.sin(g)) for g in (2 * math.pi * i / 12 for i in range(13))], .007, 5, (.03, .035, .04, 1))
    # el plano, en un panel curvo
    a0, a1, r0 = 62, 118, 2.63
    v0, v1 = .62, .62 + math.radians(a1 - a0) * r0 / 2
    m = 14
    x0, y0, x1, y1 = papel_esfera.uv('plano')
    # visto desde dentro, la izquierda es el ángulo menor (este) … el recorrido va de derecha a izquierda
    V, F, U = [], [], []
    for i in range(m + 1):
        t_ = i / m
        q = en(a0 + (a1 - a0) * t_, r0)
        for j in range(5):
            V.append((q[0], Y0 + v0 + (v1 - v0) * j / 4, q[1]))
            U.append((x0 + (x1 - x0) * t_, y0 + (y1 - y0) * j / 4))
    for i in range(m):
        for j in range(4):
            F.append((i * 5 + j, i * 5 + 5 + j, i * 5 + 6 + j, i * 5 + 1 + j))
    if v_dot(geo.poly_normal([V[i] for i in F[0]]), v_sub((C[0], V[0][1], C[1]), V[0])) < 0:
        F = [q[::-1] for q in F]
    p.emite(B, 'mp_esfera_papel', V, F, U, (1, 1, 1, .38), 'vc', True)
    for v in (v0 - .035, v1):
        arco(B, 'mp_madera', a0 - .8, a1 + .8, rect(r0 - .02, r0 + .045, v, v + .035, .005), m, madera)
    arco(B, LISO, a0, a1, [(r0 + .025, v0 - .01), (r0 + .025, v1 + .01)], m, crema, cerrado=False)
    for i in range(8):                                                          # dorso: el rótulo, que se lee desde el paseo a través del vidrio
        x0, y0, x1, y1 = papel_esfera.uv('banda')
        t0, t1 = a0 + 5 + (a1 - a0 - 10) * i / 8, a0 + 5 + (a1 - a0 - 10) * (i + 1) / 8
        q, w = en(t0, r0 + .0275), en(t1, r0 + .0275)
        c0, c1 = .5 * (v0 + v1) - .10, .5 * (v0 + v1) + .10
        g = [(w[0], Y0 + c0, w[1]), (q[0], Y0 + c0, q[1]), (q[0], Y0 + c1, q[1]), (w[0], Y0 + c1, w[1])]
        e0, e1 = x1 - (x1 - x0) * (i + 1) / 8, x1 - (x1 - x0) * i / 8
        B.quad_uv('mp_esfera_papel', g, [(e0, y0), (e1, y0), (e1, y1), (e0, y1)], (1, 1, 1, .4), 'vc')
    for th in (a0 - .4, 90, a1 + .4):
        f = p.marco_en(C, th + 180, Y0, -r0)
        p.bloque(B, 'mp_madera', f, -.02, .02, 0, v1 + .08, -.075, -.03 if th == 90 else .012, .005, madera, sin='b')
        p.bloque(B, 'mp_madera', f, -.028, .028, 0, .035, -.30, .20, .006, oscuro, sin='b')
    arco(B, LISO, a0 + 8, a1 - 8, rect(r0 - .30, r0 - .25, v1 + .12, v1 + .15, .006), 9, (.02, .023, .027, .5))
    arco(B, 'emit', a0 + 9, a1 - 9, [(r0 - .29, v1 + .1195), (r0 - .26, v1 + .1195)], 9, (1, .82, .60, .16 if ctx.noche else .02), cerrado=False)
    for th in (a0 + 12, a1 - 12):
        q, w = en(th, r0 + .02), en(th, r0 - .27)
        B.tube('iron', [(q[0], Y0 + v1 + .03, q[1]), (q[0], Y0 + v1 + .14, q[1]), (w[0], Y0 + v1 + .145, w[1])], .008, 6, (.03, .035, .04, 1))
    for i in range(4):
        th = a0 + (a1 - a0) * (i + .5) / 4
        q = en(th, r0 + .01)
        B.collider_obox((q[0], Y0 + v0 - .03, q[1]), (.07, v1 - v0 + .08, .66), -math.radians(th), 'wood')
    # expositores de folletos
    for th, sem in ((38, 1), (142, 2)):
        _expositor(B, p.marco_en(C, th + 180, Y0, -2.86), sem, madera, oscuro, crema)
        q = en(th, 2.76)
        B.collider_obox((q[0], Y0, q[1]), (.34, 2.30, .66), -math.radians(th), 'wood')      # hasta la lona: encima no se puede quedar nadie
    # carteles colgados de la estructura
    for k, (th, v) in enumerate(((-112, 1.08), (-94, 1.12), (-76, 1.08), (-28, 1.05), (-157, 1.05), (158, 1.05))):
        _cartel(B, th, v, k)
    _lampara(B, ctx)
    _focos(B, ctx)
    # cuadro de luz y cable que sube al tubo
    f = p.marco_en(C, 199 + 180, Y0, -3.285)
    p.bloque(B, 'plastic', f, -.10, .10, .36, .66, 0, .075, .01, (.72, .72, .69, .45), sin='k')
    p.bloque(B, 'plastic', f, -.075, .075, .42, .60, .07, .078, .004, (.05, .06, .07, .15), sin='k')
    piel = Puerta(199, 0)
    B.tube('plastic', [f.p(.01 * i, v, 3.285 - piel.fondo(-.01 * i, v) + (.05 if v < .7 else .032)) for i, v in enumerate((.66, .78, .9, 1.02, 1.15, 1.28, 1.4, 1.52, 1.65, 1.76, 1.86))], .009, 6, (.05, .05, .05, .5))
    q = en(-24, 2.72)
    ctx.prop('aspidistra_pot_01', q[0], q[1], 1.1, y=Y0)
    q = en(-168, 2.95)
    ctx.prop('mp_papelera', q[0], q[1], .5, y=Y0)
    q = en(-68, 2.95)
    ctx.prop('pot_basil_01', q[0], q[1], 2.0, y=Y0 + .748, escala=.72)


def _folletos(B, f, k, a, h, grosor, inclina=12, dorso=False):
    """Taco de folletos en su bandeja: f, marco en la base; a, h: ancho y alto; grosor en milímetros; inclina en grados hacia atrás."""
    g = math.radians(inclina)
    V = (0, math.cos(g), 0)
    V = v_add(V, v_mul(f.W, -math.sin(g)))
    W = v_cross(f.U, V)
    q = Frame(f.O, f.U, V, W)
    e = grosor / 1000.0
    x0, y0, x1, y1 = papel_esfera.uv('taco')
    for pts in ([(-a / 2, h, e), (a / 2, h, e), (a / 2, h, 0), (-a / 2, h, 0)], [(a / 2, 0, e), (a / 2, 0, 0), (a / 2, h, 0), (a / 2, h, e)], [(-a / 2, 0, 0), (-a / 2, 0, e), (-a / 2, h, e), (-a / 2, h, 0)]):
        B.quad_uv('mp_esfera_papel', [q.p(*t) for t in pts], [(x0, y0), (x0 + .1, y0), (x0 + .1, y0 + .01), (x0, y0 + .01)], (1, 1, 1, .8), 'vc')
    if dorso:                                                                # los del mostrador también se ven por detrás
        papel(B, 'papel', [q.p(a / 2, 0, 0), q.p(-a / 2, 0, 0), q.p(-a / 2, h, 0), q.p(a / 2, h, 0)], .7)
    papel(B, f'folleto{k % 24}', [q.p(-a / 2, 0, e), q.p(a / 2, 0, e), q.p(a / 2, h, e), q.p(-a / 2, h, e)], .35)


def _expositor(B, f, sem, madera, oscuro, crema):
    """Mueble de folletos: dos costados, cuatro bandejas inclinadas y dieciséis tacos distintos. f mira hacia quien lo usa; el fondo queda en w = 0."""
    r = b.azar('expositor', sem)
    for s in (-1, 1):
        q = [(s * .30, 0, .24), (s * .30, 0, 0), (s * .30, 1.62, 0), (s * .30, 1.62, .07)]
        p.bloque(B, 'mp_madera', f, *sorted((s * .30, s * .325)), 0, 1.62, 0, .07, .004, madera)
        p.bloque(B, 'mp_madera', f, *sorted((s * .30, s * .325)), 0, .10, .07, .30, .004, madera)
        a = [f.p(s * .3125, .10, .295), f.p(s * .3125, 1.60, .075)]
        p.barra(B, 'mp_madera', a[0], a[1], [(0, .0125, .012, 0), (-1e-9, .0125, .012, 0)], 4, f.W, madera)
        del q
    p.bloque(B, LISO, f, -.30, .30, .06, 1.60, .004, .020, .002, crema, sin='lr')
    p.bloque(B, 'mp_madera', f, -.30, .30, 1.60, 1.635, 0, .085, .005, madera, sin='')
    q = r.sample(range(24), 16)
    for i in range(4):
        v, w = .18 + .345 * i, .235 - .050 * i
        p.bloque(B, 'mp_madera', f, -.30, .30, v - .018, v, .02, w + .03, .003, madera)
        p.bloque(B, LISO, f, -.30, .30, v, v + .055, w + .022, w + .028, .002, (*b.hexa('#234a61')[:3], .5))
        for j in range(4):
            _folletos(B, f.sub(-.2175 + .145 * j + r.uniform(-.008, .008), v + .001, w - .010), q[i * 4 + j], .105, .225, r.choice((4, 9, 16, 20)), r.uniform(15, 20), True)


def _plano_plegado(B, f):
    """Un plano desdoblado sobre el mostrador, con sus dobleces levantados."""
    x0, y0, x1, y1 = papel_esfera.uv('plano')
    n = 6
    P = [f.p(-.21 + .42 * i / n, .0015 + (.007 if i % 2 else 0), w) for i in range(n + 1) for w in (.105, -.105)]
    for i in range(n):
        q = [P[2 * i], P[2 * i + 2], P[2 * i + 3], P[2 * i + 1]]
        a, c = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        B.quad_uv('mp_esfera_papel', q, [(a, y0), (c, y0), (c, y1), (a, y1)], (1, 1, 1, .6), 'vc')


def _cartel(B, th, v, k):
    """Cartel en marco fino, pegado a la curva de la cúpula y colgado de dos cables."""
    a, h = .50, .705
    fondo = lambda y: math.sqrt((R - .12) ** 2 - max(0.0, y + Y0 - YC) ** 2)  # noqa: E731
    w0, w1 = fondo(v) - .03, fondo(v + h) - .03
    f = p.marco_en(C, th + 180, Y0, 0)
    o, up = f.p(0, v, -w0), v_norm(v_sub(f.p(0, v + h, -w1), f.p(0, v, -w0)))
    q = Frame(o, f.U, up, v_cross(f.U, up))
    p.bloque(B, 'mp_madera', q, -a / 2 - .014, a / 2 + .014, -.014, h + .014, -.012, .004, .003, tinte('#3a3f42', 'mp_madera'))
    papel(B, f'cartel{k % 6}', [q.p(-a / 2, 0, .0048), q.p(a / 2, 0, .0048), q.p(a / 2, h, .0048), q.p(-a / 2, h, .0048)], .28, sub=(2, 2))
    for s in (-1, 1):
        B.tube('iron', [q.p(s * a * .36, h + .012, -.004), q.p(s * a * .30, h + .22, -.03)], .0018, 3, (.1, .1, .1, 1))


def _lampara(B, ctx):
    """La lámpara: otra geodésica, de varilla de latón, con un globo de vidrio opal dentro."""
    c = LUCES[0][0]
    N, T = p.geodesica(2, False)
    r = .335
    P = [v_add(c, v_mul(n, r)) for n in N]
    for i, j in p.aristas(T):
        n = v_norm(v_add(N[i], N[j]))
        p.barra(B, 'steel', P[i], P[j], [(0, .0052, .0052, 0), (-1e-9, .0052, .0052, 0)], 4, n, LATON, tapas=False)
    for i, n in enumerate(N):
        p.disco(B, 'steel', v_add(P[i], v_mul(n, -.006)), n, [(.012, 0), (.012, .012)], 5, LATON)
    N, T = p.geodesica(2, False)                                                # globo
    G = [v_add(c, v_mul(n, .165)) for n in N]
    p.emite(B, 'emit', G, T, [(0, 0)] * len(G), (1, .80, .54, .16 if ctx.noche else .035), 'vc', True)
    cima = (C[0], YC + R_TUBO - .02, C[1])
    B.tube('iron', [v_add(c, (0, .15, 0)), cima], .005, 6, (.03, .03, .03, 1))
    p.disco(B, 'steel', v_add(c, (0, .14, 0)), (0, 1, 0), [(.055, 0), (.050, .03), (.018, .05), (.014, .12)], 10, LATON, suave=True)
    p.disco(B, 'steel', v_add(cima, (0, -.03, 0)), (0, -1, 0), [(.05, -.03), (.05, .01), (.02, .03)], 10, LATON, suave=True)


def _focos(B, ctx):
    """Cuatro proyectores pequeños sujetos a los tubos."""
    y = 2.52
    for th, r_, hacia in ((-118, 2.20, (-104, 1.95, 1.0)), (-66, 2.20, (-72, 1.95, 1.0)), (72, 2.18, (76, 2.63, 1.25)), (108, 2.18, (104, 2.63, 1.25))):
        q = en(th, r_)
        o = (q[0], Y0 + y, q[1])
        g = en(hacia[0], hacia[1])
        e = v_norm(v_sub((g[0], Y0 + hacia[2], g[1]), o))
        n = v_norm(v_sub(o, (C[0], YC, C[1])))
        t = v_add((C[0], YC, C[1]), v_mul(n, R_TUBO - .02))
        B.tube('iron', [t, v_lerp(t, o, .55), o], .008, 6, (.03, .035, .04, 1))
        p.disco(B, LISO, v_add(o, v_mul(e, -.075)), e, [(.022, 0), (.046, .018), (.046, .150), (.040, .152), (.036, .120)], 12, (.02, .023, .027, .5), suave=False, tapa=False)
        p.disco(B, 'emit', v_add(o, v_mul(e, .046)), e, [(.037, 0), (.037, .001)], 12, (1, .82, .60, .55 if ctx.noche else .05))
        if ctx.noche and F:
            F.foco(ctx, v_add(o, v_mul(e, .10)), e, lumenes=520 if th < 0 else 230, K=3000, angulo=62)


# ------------------------------------------------------------------------------------------------ plataforma, rampa y muretes
def _suelo_dentro(X, Z):
    return b.dentro_anillos([ZONAS_SUELO[0]['anillo']], X, Z)


def _cota(ctx):
    """Cota del pavimento: Y0 en el anillo, y hacia el paseo baja hasta casar con el suelo de fuera."""
    a, c = (11.70, -84.70), (17.10, -83.52)
    d = ((c[0] - a[0]), (c[1] - a[1]))
    L = math.hypot(*d)
    n = (d[1] / L, -d[0] / L)                                                  # hacia la Esfera
    lejos = lambda X, Z: (X - a[0]) * n[0] + (Z - a[1]) * n[1]  # noqa: E731
    s = 1 if lejos(C[0], C[1]) > 0 else -1

    def th(X, Z):
        return np.degrees(np.arctan2(Z - C[1], X - C[0]))
    t = p.reparto(_suelo_dentro, lambda X, Z: s * lejos(X, Z) < .12, lambda X, Z: ((np.hypot(X - C[0], Z - C[1]) < 6.9) & (th(X, Z) < 14)) | ((np.hypot(X - C[0], Z - C[1]) < 4.45 + .012 * (th(X, Z) - 104)) & (th(X, Z) > 104)), 10.0, -94.0, 21.4, -83.0)

    def cota(x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        k = np.where((z > -94.0) & (x > 10.0), t(np.clip(x, 10, 21.4), np.clip(z, -94, -83)), 1.0)
        q = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / L / L, 0, 1)
        abajo = ctx.suelo(a[0] + d[0] * q, a[1] + d[1] * q)
        r_ = np.hypot(x - C[0], z - C[1])
        arriba = Y0 - .004 - .009 * np.clip(r_ - 3.5, 0, 3)                       # el agua se va hacia fuera
        return abajo + (arriba - abajo) * k
    return cota


JUNTA = 22.0                             # ángulo de la junta entre la rampa y el anillo


def _limite(th):
    """Hasta dónde llega el pavimento del anillo en cada ángulo (JUNTA − 360 … JUNTA)."""
    if th > JUNTA - 360 + .01 and th < -258:                                    # cola del sur, contra la tierra y contra la rampa
        t = min(1.0, max(0.0, (th + 313) / -25.0))
        return 4.35 - .06 * t
    return radio(th) + .03


def plataforma(B, ctx):
    cota = _cota(ctx)
    # anillo de losas radiales: 13 repeticiones justas de la textura (2,4 m) en la vuelta entera, medidas a 4,97 m del centro
    n, m, rr_ = 72, 5, 13 * 2.4 / (2 * math.pi)
    losa = tinte('#ddd6c8', 'mp_losa')
    V, F, U = [], [], []
    for i in range(n + 1):
        th = JUNTA - 360.0 * i / n
        r1 = _limite(max(th, JUNTA - 360 + .02))
        for j in range(m + 1):
            r_ = 3.40 + (r1 - 3.40) * j / m
            q = en(th, r_)
            V.append((q[0], float(cota(*q)), q[1]))
            U.append((math.radians(-th) * rr_, r_ - 3.40))
    for i in range(n):
        for j in range(m):
            a = i * (m + 1) + j
            F.append((a, a + 1, a + m + 2, a + m + 1))
    if geo.poly_normal([V[k] for k in F[0]])[1] < 0:
        F = [f[::-1] for f in F]
    p.emite(B, 'mp_losa', V, F, U, losa, 'lm', True)
    # rampa de hormigón peinado, con cortes de sierra
    z = [en(JUNTA - k * 1.5, 4.29) for k in range(-16, 1)] + [en(t, radio(t) + .03) for t in (22, 25, 29.4)] + [(19.36, -85.62), (18.40, -84.47), (17.30, -83.62), (17.10, -83.52)]
    z += _BOCA[1:] + [(13.90, -84.89), (15.33, -85.38), (16.31, -86.26), (16.78, -87.20)]
    z = z if b.area(z) > 0 else z[::-1]
    gris = tinte('#cfcabf', 'mp_hormigon')
    b.tapa(B, 'mp_hormigon', [z], cota, gris, giro=.62, origen=_VERTICE, paso=.8, colision='concrete')
    for a, c in ((en(JUNTA, 4.30), en(JUNTA, 6.5)), ((16.62, -86.98), (19.52, -86.42)), ((15.95, -85.94), (18.15, -84.45)), ((14.15, -84.96), (14.62, -84.10))):
        d = v_norm((c[0] - a[0], 0, c[1] - a[1]))
        l_ = (-d[2] * .0045, 0, d[0] * .0045)
        largo = [t for t in np.arange(-1.5, 5, .02) if bool(b.dentro_anillos([z], a[0] + d[0] * t, a[1] + d[2] * t))]
        t0, t1, k = min(largo), max(largo), 8
        P = [(a[0] + d[0] * t, a[1] + d[2] * t) for t in np.linspace(t0, t1, k + 1)]
        P = [(x, float(cota(x, y)) + .0025, y) for x, y in P]
        for q0, q1 in zip(P, P[1:]):
            q = [v_sub(q0, l_), v_add(q0, l_), v_add(q1, l_), v_sub(q1, l_)]
            B.poly('plastic', q if geo.poly_normal(q)[1] > 0 else q[::-1], (.09, .085, .08, .9), 'vc')
    # canaleta de acero contra el zócalo
    for a, c in ((15, 165), (195, 345)):
        arco(B, 'steel', a, c, [(R_ZOC + .055, -.03), (R_ZOC + .055, .003), (R_ZOC + .047, .003), (R_ZOC + .047, -.03)], 30, (.30, .30, .29, .5), cerrado=False)
    return cota


def _murete(B, cota, L, alto, ctx, mat='mp_enfoscado', color=None, ancho=.25, fin=(True, True)):
    """Murete blanco con albardilla redondeada. L: polilínea de la cara de dentro (la del camino), con lo de fuera a su izquierda."""
    color = color or tinte('#ece7da', mat)
    n = len(L)
    nor = []
    for i in range(n):
        a, c = L[max(0, i - 1)], L[min(n - 1, i + 1)]
        d = math.dist(a, c)
        nor.append(((c[1] - a[1]) / d, -(c[0] - a[0]) / d))
    h = [float(cota(*q)) + alto for q in L]
    # perfil (hacia fuera, alto desde la coronación): de la cara de dentro a la de fuera
    k = .018
    cara = [(0, None), (0, -.07)]
    tapa_ = [(-k, -.07), (-k, -.012), (-k + .012, 0), (ancho + k - .012, 0), (ancho + k, -.012), (ancho + k, -.07)]
    s = [0.0]
    for a, c in zip(L, L[1:]):
        s.append(s[-1] + math.dist(a, c))
    pt = lambda i, o, v: (L[i][0] + nor[i][0] * o, v, L[i][1] + nor[i][1] * o)  # noqa: E731
    pie = [min(float(cota(*q)), float(ctx.suelo(*pt(i, ancho, 0)[::2]))) - .35 for i, q in enumerate(L)]
    abajo, arriba = [pt(i, 0, pie[i]) for i in range(n)], [pt(i, 0, h[i] - .07) for i in range(n)]
    f = b.cinta
    f(B, mat, abajo, arriba, color, 'lm', True)
    f(B, mat, [pt(i, ancho, pie[i]) for i in range(n)][::-1], [pt(i, ancho, h[i] - .07) for i in range(n)][::-1], color, 'lm', True)
    ct = tinte('#e4dfd3', 'mp_hormigon')
    for (o0, v0), (o1, v1) in zip(tapa_, tapa_[1:]):
        f(B, 'mp_hormigon', [pt(i, o0, h[i] + v0) for i in range(n)], [pt(i, o1, h[i] + v1) for i in range(n)], ct, 'vc', False)
    for o0, o1 in ((0, -k), (ancho + k, ancho)):
        f(B, 'mp_hormigon', [pt(i, o0, h[i] - .07) for i in range(n)], [pt(i, o1, h[i] - .07) for i in range(n)], ct, 'vc', False)
    for i, si in ((0, fin[0]), (n - 1, fin[1])):
        if not si:
            continue
        q = [pt(i, 0, pie[i]), pt(i, ancho, pie[i]), pt(i, ancho, h[i] - .07), pt(i, 0, h[i] - .07)]
        w = [pt(i, o, h[i] + v) for o, v in tapa_]
        d = v_norm(v_sub(pt(1, 0, 0), pt(0, 0, 0)) if i else v_sub(pt(0, 0, 0), pt(1, 0, 0)))
        d = v_norm(v_sub(pt(n - 1, 0, 0), pt(n - 2, 0, 0))) if i else d
        for poly, m, co in ((q, mat, color), (w, 'mp_hormigon', ct)):
            if v_dot(geo.poly_normal(poly), d) < 0:
                poly = poly[::-1]
            B.poly(m, poly, co, 'vc')
    for i in range(n - 1):
        a, c = L[i], L[i + 1]
        m = ((a[0] + c[0]) / 2 + nor[i][0] * ancho / 2, (a[1] + c[1]) / 2 + nor[i][1] * ancho / 2)
        y = min(pie[i], pie[i + 1])
        B.collider_obox((m[0], y, m[1]), (math.dist(a, c) + .06, max(h[i], h[i + 1]) - y, ancho + .03), math.atan2(-(c[1] - a[1]), c[0] - a[0]), 'concrete')
    return h


def muretes(B, ctx, cota):
    # 1 · blanco, de la boca de la rampa al este
    L = [(17.10, -83.52), (17.72, -83.98), (18.30, -84.55), (18.82, -85.15), (19.25, -85.80), (19.57, -86.45)] + [en(t, radio(t)) for t in (29.4, 23, 16.6, 10, 3, -4, -12.4)]
    _murete(B, cota, L[::-1], .42, ctx)
    # 2 · blanco, del oeste al sur; muere en punta
    L = [en(t, radio(t)) for t in (-189, -195, -201, -208, -215, -222, -230, -238, -245, -251, -257)]
    _murete(B, cota, L[::-1], .42, ctx)
    # 3 · gavión, por el norte: módulos del kit si existen; su núcleo cierra el talud
    n = 16
    for k in range(n):
        m = -13.2 - 158.4 * (k + .5) / n
        r_ = min(radio(m - 4.5), radio(m), radio(m + 4.5))
        q = en(m, r_ + .25)
        g = math.radians(m)
        yaw = math.atan2(-math.cos(g), -math.sin(g))                             # su frente mira al centro
        ok = ctx.prop('mp_gavion_01' if k % 2 else 'mp_gavion_02', q[0], q[1], yaw + (math.pi if k % 3 == 0 else 0), y=Y0 - .04)
        if not ok:
            B.obox('mp_piedra', (q[0], Y0 - .2, q[1]), (1.0, .74, .5), yaw, tinte('#b9ab93', 'mp_piedra'), 'lm', 'frlkt')
    # 4 · cubos blancos
    for i, (t, r_, g, h) in enumerate(((-22.5, 5.32, .22, .46), (-30.5, 5.20, -.35, .46), (-38.0, 5.28, .10, .46), (-45.5, 5.02, .6, .46))):
        q = en(t, r_)
        a = math.radians(t) + g
        f = Frame.facade(math.cos(a), math.sin(a), (q[0], float(cota(*q)), q[1]))
        p.bloque(B, 'mp_enfoscado', f, -.24, .24, -.05, h, -.24, .24, .022, tinte('#ebe7dc', 'mp_enfoscado'), 'vc', 'b', origen=(i * .7, i * .3))
        B.collider_obox((q[0], f.O[1] - .05, q[1]), (.48, h + .05, .48), math.atan2(math.cos(a), math.sin(a)), 'concrete')
    # 5 · bordillos bajos: del anillo contra la tierra del sur, y de la rampa
    L = [en(-253.5, 4.44), en(-257, 4.37)] + [en(t, 4.32) for t in (-260, -268, -278, -288, -298, -306)] + [(16.72, -87.22)]
    _bordillo(B, ctx, cota, L[::-1])
    _bordillo(B, ctx, cota, ([(16.75, -87.25)] + _RAMPA_DENTRO))
    c = (16.80, -87.17)                                                         # hito donde se juntan los dos bordillos
    p.disco(B, 'mp_enfoscado', (c[0], float(cota(*c)) - .1, c[1]), (0, 1, 0), [(.105, 0), (.105, .52), (.095, .545), (.07, .558)], 16, tinte('#ece7da', 'mp_enfoscado'))
    B.collider_obox((c[0], float(cota(*c)) - .1, c[1]), (.19, .65, .19), 0.0, 'concrete')
    # 6 · dos peldaños que salvan el caballón frente a la puerta de atrás
    arriba = float(np.mean(ctx.suelo(*np.array([en(t, 6.25) for t in (174, 180, 186)]).T)))
    alto = arriba - Y0
    if alto > .06:
        n = 2 if alto > .17 else 1
        for i in range(n):
            f = p.marco_en(C, 180, Y0, 0)
            r0 = 5.42 + .36 * i
            p.bloque(B, 'mp_hormigon', f, -.93, .93, -.25, alto * (i + 1) / n, r0, 6.22 if i == n - 1 else r0 + .42, .014, tinte('#d9d3c6', 'mp_hormigon'), 'vc', 'b')
            q = f.p(0, -.25, (r0 + (6.22 if i == n - 1 else r0 + .42)) / 2)
            B.collider_obox(q, ((6.22 if i == n - 1 else r0 + .42) - r0, .25 + alto * (i + 1) / n, 1.86), 0.0, 'concrete')
    B.markers.append(dict(t='esfera', p=[C[0], Y0, C[1]], r=R))


def _bordillo(B, ctx, cota, L):
    """Bordillo de canto: 7 cm de ancho, 4 por encima de lo más alto de los dos lados."""
    n = len(L)
    nor = []
    for i in range(n):
        a, c = L[max(0, i - 1)], L[min(n - 1, i + 1)]
        d = math.dist(a, c)
        nor.append(((c[1] - a[1]) / d, -(c[0] - a[0]) / d))
    pt = lambda i, o, v: (L[i][0] + nor[i][0] * o, v, L[i][1] + nor[i][1] * o)  # noqa: E731
    col = tinte('#dcd6c9', 'mp_hormigon')
    y = [max(float(cota(*L[i])), float(ctx.suelo(*pt(i, .10, 0)[::2]))) + .035 for i in range(n)]
    bajo = [min(float(cota(*L[i])), float(ctx.suelo(*pt(i, .10, 0)[::2]))) - .25 for i in range(n)]
    perf = [(-.005, None), (-.005, -.010), (.005, 0), (.070, 0), (.080, -.010), (.080, None)]
    for (o0, v0), (o1, v1) in zip(perf, perf[1:]):
        b.cinta(B, 'mp_hormigon', [pt(i, o0, bajo[i] if v0 is None else y[i] + v0) for i in range(n)], [pt(i, o1, bajo[i] if v1 is None else y[i] + v1) for i in range(n)], col, 'vc', False)
    for i in (0, n - 1):
        q = [pt(i, -.005, bajo[i]), pt(i, .08, bajo[i]), pt(i, .08, y[i] - .01), pt(i, .07, y[i]), pt(i, .005, y[i]), pt(i, -.005, y[i] - .01)]
        d = v_sub(pt(n - 1, 0, 0), pt(n - 2, 0, 0)) if i else v_sub(pt(0, 0, 0), pt(1, 0, 0))
        B.poly('mp_hormigon', q if v_dot(geo.poly_normal(q), d) > 0 else q[::-1], col, 'vc')
    for i in range(n - 1):
        a, c = L[i], L[i + 1]
        m = ((a[0] + c[0]) / 2 + nor[i][0] * .037, (a[1] + c[1]) / 2 + nor[i][1] * .037)
        B.collider_obox((m[0], min(bajo[i], bajo[i + 1]), m[1]), (math.dist(a, c), min(y[i], y[i + 1]) - min(bajo[i], bajo[i + 1]), .085), math.atan2(-(c[1] - a[1]), c[0] - a[0]), 'concrete')


def alrededor(B, ctx, cota):
    """Tótem de información junto a la rampa, bancos y papelera."""
    q = (13.55, -85.35)
    y = float(ctx.suelo(*q))
    f = Frame.facade(math.sin(.35), math.cos(.35), (q[0], y, q[1]))
    p.bloque(B, 'mp_hormigon', f, -.30, .30, -.30, .05, -.14, .14, .012, tinte('#cfc9bd', 'mp_hormigon'), 'vc', 'b')
    for s in (-1, 1):
        p.bloque(B, MM, f, *sorted((s * .27, s * .23)), .04, 2.06, -.03, .03, .004, MARCO, 'vc', 'b')
    p.bloque(B, MM, f, -.23, .23, .92, 1.90, -.018, .018, .003, MARCO, 'vc', 'lr')
    p.bloque(B, MM, f, -.30, .30, 2.06, 2.10, -.10, .16, .006, MARCO)
    for g in (1, -1):
        u = .32
        for celda, v0, v1, uu in (('panel', .94, .94 + 2 * .215 * 1.5 * (540 / 540), .215),):
            v1 = v0 + 2 * uu * 540 / 360
            papel(B, celda, [f.p(-uu * g, v0, .0185 * g), f.p(uu * g, v0, .0185 * g), f.p(uu * g, v1, .0185 * g), f.p(-uu * g, v1, .0185 * g)], .35, sub=(1, 2))
        papel(B, 'i', [f.p(-.13 * g, 1.615, .0185 * g), f.p(.13 * g, 1.615, .0185 * g), f.p(.13 * g, 1.875, .0185 * g), f.p(-.13 * g, 1.875, .0185 * g)], .35)
        del u
    B.quad_uv('emit', [f.p(.2, 2.059, .10), f.p(-.2, 2.059, .10), f.p(-.2, 2.059, .13), f.p(.2, 2.059, .13)], [(0, 0)] * 4, (1, .85, .62, .16 if ctx.noche else .01), 'vc')
    B.collider_obox((q[0], y, q[1]), (.60, 2.1, .12), math.atan2(f.W[0], f.W[2]), 'metal')
    if ctx.noche and F:
        F.foco(ctx, f.p(0, 2.0, .13), (f.W[0] * -.1, -1, f.W[2] * -.1), lumenes=260, K=3000, angulo=95)
    t = 6
    q = en(t, radio(t) - .32)
    ctx.prop('mp_banco_listones', q[0], q[1], math.atan2(-math.cos(math.radians(t)), -math.sin(math.radians(t))), y=float(cota(*q)))
    t = -105
    q = en(t, radio(t) - .36)
    ctx.prop('mp_banco_hormigon', q[0], q[1], math.atan2(-math.cos(math.radians(t)), -math.sin(math.radians(t))), y=float(cota(*q)))
    q = en(-72, radio(-72) - .30)
    ctx.prop('mp_papelera', q[0], q[1], .4, y=float(cota(*q)))
    for th, r_ in ((18, 5.8), (-95, 4.9)):
        q = en(th, r_)
        ctx.cobertura(q[0], q[1], math.cos(math.radians(th)), math.sin(math.radians(th)), .45)


def luces(B, ctx):
    if ctx.noche and F:
        F.interior(ctx, LUCES[0][0], 'esfera')
        fr = ESTE.fr
        F.foco(ctx, fr.p(0, HP - .05, F_ESTE + .15), (0, -1, 0), lumenes=520, K=2700, angulo=115)
        for u in (-.55, .55):
            F.foco(ctx, fr.p(u, HP + .33, F_ESTE + .74), v_sub(fr.p(u, HP + .05, F_ESTE + .5), fr.p(u, HP + .33, F_ESTE + .74)), lumenes=140, K=3000, angulo=90)
        F.halo(ctx, LUCES[0][0], F.color(2700), 286, .165)
    B.probes.append((C[0], Y0 + 1.6, C[1]))
    ctx.audio['indoor'].append(dict(min=[C[0] - 2.4, Y0, C[1] - 2.4], max=[C[0] + 2.4, Y0 + 3.4, C[1] + 2.4]))


def construir(B, ctx):
    cupula(B, ctx)
    zocalo(B, ctx)
    portada_este(B, ctx)
    portada_oeste(B, ctx)
    interior(B, ctx)
    cota = plataforma(B, ctx)
    muretes(B, ctx, cota)
    alrededor(B, ctx, cota)
    luces(B, ctx)
    try:
        from . import esfera_verbena
    except ImportError:
        return
    esfera_verbena.construir(B, ctx)
