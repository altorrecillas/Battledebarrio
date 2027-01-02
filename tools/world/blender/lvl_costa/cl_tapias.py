"""Tapias, muros de contención y de bancal, parterres, arcos, celosías, setos y verjas de las calas: todas las PIEZAS de obra del trazado, con su altura exacta.

La altura manda (decide las líneas de tiro): cada pieza se corona en cota del suelo + `altura`, albardilla incluida, y sigue la cuesta. Lo que cambia de una a otra es la fábrica:

  ESTILO    nº de pieza en PIEZAS → (fábrica, color, remate, …); las largas van partidas en tramos de dueños distintos
  fábricas  blanca (revoco pintado con zócalo), bloque (de hormigón, pintado o sin pintar), piedra (mampostería ocre) y mixta (piedra abajo, revoco arriba)
  remates   losa, teja (caballete), ladrillo (sardinel) y mortero (lomo redondo)

Aquí no va ninguna planta de los parterres (cl_natura) ni los paneles y jardineras del paseo (cl_paseo). Encima no se anda: las paredes invisibles que lo impiden son de cl_juego.
"""
import math

import numpy as np

from . import base as b
from . import carpinteria as K
from . import cl_edif_comun as E
from . import cl_plano as P
from . import cl_terreno as T
from . import pz_paleta as PA
from . import pz_viste as V
from .cl_edif_comun import flat, t

PINT, BLOQ, CANA, PIED = 'mp_pintado', 'mp_bloque_pintado', 'mp_canizo_viejo', 'mp_piedra'
BL, CR, ALB, AMA, GRIS = '#e6e1d5', '#dccdae', '#d3a47a', '#d3bd8a', '#9d998f'      # al sol de la mañana, un blanco más claro se quema
TERRA, GRISC, AZUL, VERDE = '#b0704e', '#aaa294', '#6f93a0', '#7d8f6a'
OCRE = (1.10, 1.03, .93, 1.0)                                       # mampostería al sol: la textura, un punto más clara

# pieza: [(hasta qué fracción, fábrica, color, zócalo, remate, pilastras cada)…]
ESTILO = {
    60: [(1, 'blanca', BL, TERRA, 'teja', 0)], 61: [(1, 'blanca', BL, TERRA, 'teja', 0)], 62: [(1, 'bloque', CR, None, 'losa', 4.0)], 84: [(1, 'blanca', BL, GRISC, 'losa', 0)],
    64: [(1, 'mixta', BL, None, 'losa', 4.4)], 65: [(1, 'mixta', BL, None, 'losa', 3.7)], 66: [(1, 'piedra', None, None, 'mortero', 0)], 67: [(1, 'piedra', None, None, 'mortero', 0)],
    68: [(1, 'blanca', CR, AZUL, 'ladrillo', 0)], 69: [(.48, 'piedra', None, None, 'mortero', 0), (1, 'blanca', BL, TERRA, 'teja', 0)], 70: [(.55, 'blanca', BL, TERRA, 'teja', 0), (1, 'bloque', AMA, None, 'losa', 4.0)],
    71: [(1, 'bloque', AMA, None, 'losa', 0)],
    72: [(1, 'bloque', GRIS, None, 'mortero', 0)], 73: [(1, 'bloque', GRIS, None, 'mortero', 0)], 74: [(1, 'bloque', GRIS, None, 'mortero', 0)], 75: [(1, 'bloque', GRIS, None, 'mortero', 0)],
    76: [(.5, 'bloque', AMA, None, 'losa', 3.7), (1, 'blanca', CR, GRISC, 'ladrillo', 0)], 77: [(.42, 'blanca', CR, GRISC, 'ladrillo', 0), (1, 'bloque', GRIS, None, 'mortero', 0)],
    78: [(1, 'bloque', GRIS, None, 'mortero', 0)], 79: [(1, 'bloque', GRIS, None, 'mortero', 0)], 80: [(1, 'bloque', GRIS, None, 'nada', 0)], 81: [(.6, 'bloque', GRIS, None, 'mortero', 0), (1, 'blanca', ALB, TERRA, 'ladrillo', 0)],
    82: [(.30, 'blanca', BL, TERRA, 'teja', 0), (.52, 'piedra', None, None, 'mortero', 0), (.78, 'blanca', ALB, GRISC, 'losa', 3.9), (1, 'bloque', CR, None, 'losa', 4.0)],
    83: [(1, 'blanca', ALB, TERRA, 'ladrillo', 0)], 85: [(1, 'blanca', BL, AZUL, 'losa', 0)],
    86: [(.5, 'piedra', None, None, 'mortero', 0), (1, 'blanca', BL, GRISC, 'losa', 4.0)], 87: [(1, 'blanca', BL, GRISC, 'losa', 3.3)], 88: [(1, 'piedra', None, None, 'losa', 0)], 89: [(1, 'blanca', CR, TERRA, 'teja', 0)],
    90: [(.55, 'piedra', None, None, 'mortero', 0), (1, 'bloque', CR, None, 'losa', 4.0)], 93: [(1, 'piedra', None, None, 'mortero', 0)], 94: [(1, 'piedra', None, None, 'mortero', 0)], 95: [(1, 'blanca', BL, VERDE, 'ladrillo', 0)],
    143: [(1, 'piedra', None, None, 'losa', 0)],
}
GRUPO = {'tapia': 'tapia', 'murete': 'tapia', 'muro de contención': 'muro', 'muro de bancal': 'muro', 'parterre': 'parterre', 'celosía': 'celosía'}
CANTO = dict(losa=.06, teja=.16, ladrillo=.11, mortero=.07, nada=0.0)   # lo que ocupa cada remate dentro de la altura de la pieza
VERJAS = [((-73.5, 110.0), (-73.5, 114.0), '#3f5a47', 'corredera'), ((-73.57, 96.0), (-73.5, 99.0), '#5b4636', 'hojas')]      # cerradas
DENTRO = [(-60.4, 6.7), (-46.0, 6.7)]                                # portón de obra que cierra la calle del nordeste, de la esquina del bloque a la tapia
# de flor y de hoja contra la tapia: (pieza, metro, cara, id, escala)
TREPA = [(66, 3.2, -1, 'mp_hiedra_01', 1.0), (66, 5.9, -1, 'mp_hiedra_02', 1.0), (66, 8.8, -1, 'mp_hiedra_01', 1.05), (69, 2.4, -1, 'mp_hiedra_02', 1.0), (69, 5.0, -1, 'mp_hiedra_01', 1.0), (69, 12.6, -1, 'mp_buganvilla_01', 1.0),
         (64, 3.0, -1, 'mp_buganvilla_01', 1.0), (82, 7.0, -1, 'mp_buganvilla_01', 1.0), (82, 18.5, -1, 'mp_hiedra_01', 1.0), (82, 21.2, -1, 'mp_hiedra_02', 1.0), (86, 2.4, 1, 'mp_hiedra_01', 1.0), (86, 4.9, 1, 'mp_hiedra_02', 1.0),
         (89, 4.3, 1, 'mp_buganvilla_01', 1.0), (93, 2.2, 1, 'mp_hiedra_02', 1.0), (90, 3.0, -1, 'mp_hiedra_01', 1.0), (90, 5.6, -1, 'mp_hiedra_02', 1.0), (95, 3.6, 1, 'mp_buganvilla_01', .9), (88, 3.4, -1, 'mp_hiedra_01', .95)]


# ------------------------------------------------------------------------------------------------ geometría de una pieza
def _rdp(s, y, tol):
    """Índices de la quebrada que no se aparta más de `tol` del perfil."""
    k, pila = {0, len(s) - 1}, [(0, len(s) - 1)]
    while pila:
        i, j = pila.pop()
        if j - i < 2:
            continue
        r = np.abs(y[i:j + 1] - np.interp(s[i:j + 1], [s[i], s[j]], [y[i], y[j]]))
        m = int(r.argmax())
        if r[m] > tol:
            k.add(i + m)
            pila += [(i, i + m), (i + m, j)]
    return sorted(k)


class Pieza:
    """Una pieza recta: eje a→e, grueso w, normal n (cara +1) y coronación en cada metro."""

    def __init__(s, i, p):
        q = T.A_RAS.get(i, p['poligono'])
        s.i, s.p, s.tipo = i, p, p['tipo']
        s.a, s.e = ((q[0][0] + q[3][0]) / 2, (q[0][1] + q[3][1]) / 2), ((q[1][0] + q[2][0]) / 2, (q[1][1] + q[2][1]) / 2)
        s.L, s.w = math.dist(s.a, s.e), math.dist(q[1], q[2])
        s.d = ((s.e[0] - s.a[0]) / s.L, (s.e[1] - s.a[1]) / s.L)
        s.n = (s.d[1], -s.d[0])
        s.m0 = s.m1 = s.n                                            # ingletes
        s.junta = [False, False]
        s.corre = [(0.0, 0.0), (0.0, 0.0)]                            # lo que la cara se alarga hasta el vecino (el choque se queda como está en el trazado)
        k = max(2, int(s.L / .5) + 1)
        S = np.linspace(0, s.L, k)
        alto = p['altura']
        if 'cota0' in p:
            Y = p['cota0'] + (p['cota1'] - p['cota0']) * S / s.L + alto
        elif s.tipo in ('muro de contención', 'muro de bancal'):
            Y = np.full(k, p['cota'] + alto)
        else:
            Y = np.array([float(P.suelo(s.a[0] + s.d[0] * v, s.a[1] + s.d[1] * v)) for v in S]) + alto
        s.S, s.Y = S, Y
        k = _rdp(S, Y, .025 if 'cota0' in p else .085)                    # la coronación no copia cada bache del suelo: tramos rectos que no se apartan más de 8 cm
        s.nudos = S[k]
        s.Y = np.interp(S, S[k], Y[k])
        s.Y += float(np.mean(Y - s.Y))

    def cima(s, v):
        return float(np.interp(v, s.S, s.Y))

    def pt(s, v, o, choque=False):
        """Punto en planta a v metros del arranque y a o metros del eje hacia la cara +1, con los ingletes de las puntas."""
        m = s.m0 if v < 1e-6 else s.m1 if v > s.L - 1e-6 else s.n
        x, z = (0.0, 0.0) if choque else s.corre[0] if v < 1e-6 else s.corre[1] if v > s.L - 1e-6 else (0.0, 0.0)
        return s.a[0] + x + s.d[0] * v + m[0] * o, s.a[1] + z + s.d[1] * v + m[1] * o

    def pie(s, v, lado, k=None):
        """Cota del suelo más baja al pie de una cara."""
        k = s.w / 2 if k is None else k
        v = min(max(v, .12), s.L - .12)
        return min(float(P.suelo(s.a[0] + s.d[0] * v + s.n[0] * lado * (k + z), s.a[1] + s.d[1] * v + s.n[1] * lado * (k + z))) for z in (.12, .4, .65))

    def zocalo(s, V_, lado):
        """Cota de arranque de una cara en cada metro de V_: nunca por encima del suelo que haya entre ese corte y los de al lado. Mirando solo en los cortes, donde el
        suelo cae entre uno y otro (la cabecera de Sirenes) el muro se quedaba en el aire, con un triángulo negro debajo."""
        M = np.arange(0, s.L + .01, .15)
        y = np.array([s.pie(v, lado) for v in M])
        W = [max(0.0, V_[0] - .3), *V_, min(s.L, V_[-1] + .3)]
        return [min([s.pie(v, lado)] + [float(q) for q in y[(M >= W[i]) & (M <= W[i + 2])]]) - .35 for i, v in enumerate(V_)]

    def testa(s, v):
        """Cota del suelo más baja por delante de una punta."""
        k = -1 if v < s.L / 2 else 1
        c = s.a if k < 0 else s.e
        return min([s.pie(v, 1), s.pie(v, -1)] + [float(P.suelo(c[0] + s.d[0] * k * f + s.n[0] * o, c[1] + s.d[1] * k * f + s.n[1] * o)) for f in (.12, .4, .65) for o in (-s.w / 2, 0, s.w / 2)]) - .35

    def metros(s, v0, v1, paso):
        """Cortes entre v0 y v1: los quiebros de la coronación y, entre ellos, uno cada `paso`."""
        N = [v0] + [float(v) for v in s.nudos if v0 + .35 < v < v1 - .35] + [v1]
        out = [v0]
        for p, q in zip(N, N[1:]):
            k = max(1, int((q - p) / paso + .6))
            out += [p + (q - p) * j / k for j in range(1, k + 1)]
        return out

    def marco(s, lado, o=None):
        """Marco de una cara (u de izquierda a derecha vista desde fuera, v = cota) y función metro → u."""
        o = s.w / 2 if o is None else o
        p, q = ((s.a[0] + s.n[0] * o * lado, s.a[1] + s.n[1] * o * lado), (s.e[0] + s.n[0] * o * lado, s.e[1] + s.n[1] * o * lado))
        fr, W = b.marco(p, q) if lado > 0 else b.marco(q, p)
        return fr, (lambda v: W - v) if lado > 0 else (lambda v: v)


def _ingletes(L):
    for p in L:
        for k, x in ((0, p.a), (1, p.e)):
            for q in L:
                if q is p or GRUPO.get(q.tipo) != GRUPO.get(p.tipo):
                    continue
                for j, y in ((0, q.a), (1, q.e)):
                    if math.dist(x, y) < .4 and not p.junta[k]:
                        # dirección del vecino recorrida en el mismo sentido que p
                        d = q.d if (k == 0) == (j == 1) else (-q.d[0], -q.d[1])
                        n1 = (d[1], -d[0])
                        c = p.n[0] * n1[0] + p.n[1] * n1[1]
                        p.junta[k] = True
                        if math.dist(x, y) > .05:                                # no se tocan: cada una se alarga hasta el cruce de los dos ejes, o hasta medio camino si van seguidas
                            w = (y[0] - x[0], y[1] - x[1])
                            D = p.d[0] * q.d[1] - p.d[1] * q.d[0]
                            t_ = (w[0] * q.d[1] - w[1] * q.d[0]) / D if abs(c) < .9 else None
                            p.corre[k] = (w[0] / 2, w[1] / 2) if t_ is None else (p.d[0] * t_, p.d[1] * t_) if abs(t_) < .5 else (0.0, 0.0)
                        if c > -.35:
                            m = ((p.n[0] + n1[0]) / (1 + c), (p.n[1] + n1[1]) / (1 + c))
                            if k == 0:
                                p.m0 = m
                            else:
                                p.m1 = m


def _caras(B, mat, pts, pol, uv, col, modo):
    """Malla con un color por esquina de polígono."""
    cx, cz = (sum(p[k] for p in pts) / len(pts) for k in (0, 2))
    celda = b.geo.cell_of(cx, cz)
    b.malla(B, mat, pts, pol, uv, (1, 1, 1, 1), modo, celda=celda)
    c = [float(v) for q in pol for i in q for v in col[i]]
    B.bucket(mat, modo, celda).col[-len(c):] = c


def cara(B, z, lado, o, V_, bajo, alto, mat, tin, sucio=(.0, .0), modo='lm', dv=0.0, uk=(1.0, 1.0)):
    """Una cara del muro entre los metros V_, de la cota bajo(v) a alto(v): dos filas, con la salpicadura del pie pintada. sucio: (pie, cima)."""
    r = b.azar('cara', z.i, lado, round(V_[0], 2), mat)
    orden = V_[::-1] if lado > 0 else V_
    pts, uv, col = [], [], []
    filas = [lambda v: bajo(v), lambda v: min(alto(v) - .1, max(z.pie(v, lado), bajo(v)) + .5), alto]
    k = [[sucio[0] * r.uniform(.6, 1.1) for _ in orden], [sucio[0] * r.uniform(.05, .3) for _ in orden], [sucio[1] * r.uniform(.3, 1.2) for _ in orden]]
    fr, u = z.marco(lado, o)
    for f, ks in zip(filas, k):
        for v, q in zip(orden, ks):
            x, zz = z.pt(v, o * lado)
            y = f(v)
            pts.append((x, y, zz))
            uv.append(((fr.u0 + u(v)) * uk[0], (y + dv) * uk[1]))
            col.append(PA.suciedad(tin, min(.95, q)))
    n = len(orden)
    pol = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(2) for i in range(n - 1)]
    _caras(B, mat, pts, pol, uv, col, modo)


def extruye(B, z, V_, perfil, cima, mat, tin, modo='vc', tapas=(True, True), jitter=0.0, uvk=1.0, giro=False):
    """Un perfil [(o, dy)…] cerrado (en sentido antihorario mirando de e hacia a, con o hacia la cara +1) a lo largo de la coronación."""
    n = len(perfil)
    d = [0.0]
    for p, q in zip(perfil, perfil[1:] + perfil[:1]):
        d.append(d[-1] + math.dist(p, q))
    for v0, v1 in zip(V_, V_[1:]):
        for i in range(n):
            (o0, y0), (o1, y1) = perfil[i], perfil[(i + 1) % n]
            A = [(*z.pt(v0, o0), cima(v0) + y0), (*z.pt(v0, o1), cima(v0) + y1), (*z.pt(v1, o1), cima(v1) + y1), (*z.pt(v1, o0), cima(v1) + y0)]
            uv = [(v0 * uvk, d[i] * uvk), (v0 * uvk, d[i + 1] * uvk), (v1 * uvk, d[i + 1] * uvk), (v1 * uvk, d[i] * uvk)]
            B.quad_uv(mat, [(x, y, zz) for x, zz, y in A], [(q, p) for p, q in uv] if giro else uv, tin, modo)
    for v, si, inv in ((V_[0], tapas[0], True), (V_[-1], tapas[1], False)):
        if si:
            q = [(z.pt(v, o)[0], cima(v) + y, z.pt(v, o)[1]) for o, y in perfil]
            B.poly(mat, q[::-1] if inv else q, tin, modo)


# ------------------------------------------------------------------------------------------------ remates
def remate(B, z, v0, v1, tipo, g, col, r, puntas=(True, True)):
    """Coronación entre v0 y v1. g: medio grueso del muro. La cota más alta es la de la pieza, exacta."""
    c = z.cima
    if tipo == 'losa':
        o, tin = g + .035, t('mp_hormigon', col or '#c9bfa9')
        N = [v0] + [v for v in z.nudos if v0 + .3 < v < v1 - .3] + [v1]
        C = [v0]
        for p, q in zip(N, N[1:]):                                             # losas de un metro con su junta
            k = max(1, int((q - p) / 1.0 + .5))
            C += [p + (q - p) * j / k for j in range(1, k + 1)]
        for j, (p, q) in enumerate(zip(C, C[1:])):
            a_, e_ = p + (.004 if j else 0), q - (.004 if j < len(C) - 2 else 0)
            k = r.uniform(.93, 1.05)
            extruye(B, z, [a_, e_], [(o, -.06), (o, -.012), (o - .012, 0), (-o + .012, 0), (-o, -.012), (-o, -.06)], c, 'mp_hormigon', E.osc(tin, k))
    elif tipo == 'ladrillo':
        o = g + .02
        extruye(B, z, z.metros(v0, v1, 3.0), [(o, -.11), (o, -.006), (o - .006, 0), (-o + .006, 0), (-o, -.006), (-o, -.11)], c, 'mp_ladrillo', t('mp_ladrillo', '#b4714e'), tapas=puntas, giro=True)
    elif tipo == 'mortero':
        o = g + .015
        pf = [(o, -.07), (o, -.055), (o * .72, -.018), (o * .30, -.002), (-o * .30, 0), (-o * .74, -.02), (-o, -.052), (-o, -.07)]
        extruye(B, z, z.metros(v0, v1, 2.4), pf, c, 'mp_hormigon', t('mp_hormigon', '#b9ae98'), tapas=puntas)
    elif tipo == 'teja':
        o, R = g + .07, .088
        rasilla, teja = t('mp_rasilla', '#b9714f'), t('mp_teja', '#b5694a')
        VV = z.metros(v0, v1, 3.0)
        extruye(B, z, VV, [(o, -.16), (o, -.135), (-o, -.135), (-o, -.16)], c, 'mp_rasilla', rasilla, tapas=puntas)
        extruye(B, z, VV, [(g * .9, -.136), (.05, -.05), (-.05, -.05), (-g * .9, -.136)], c, 'mp_hormigon', t('mp_hormigon', '#c2b69e'), tapas=puntas)
        k = max(1, int((v1 - v0) / .36 + .5))
        for j in range(k):                                                     # caballete: teja curva de 42 cm, una montada en la otra
            a_, e_ = v0 + (v1 - v0) * j / k - .0, min(v1, v0 + (v1 - v0) * (j + 1) / k + .05)
            tin = E.osc(teja, r.uniform(.78, 1.16))
            A = [[], []]
            for q, (v, R_, baja) in enumerate(((a_, R, .012), (e_, R * .84, 0.0))):
                for h in range(6):
                    an = math.pi * (h / 5)
                    x, zz = z.pt(min(max(v, 1e-4), z.L - 1e-4) if 0 < v < z.L else v, math.cos(an) * R_ * 1.15)
                    A[q].append((x, c(v) - R - .012 + baja * .5 + math.sin(an) * R_ + (.0 if q else .006), zz))
            for h in range(5):
                B.quad_uv('mp_teja', [A[0][h], A[0][h + 1], A[1][h + 1], A[1][h]], [(h * .055 + .07 * (j % 5), a_), ((h + 1) * .055 + .07 * (j % 5), a_), ((h + 1) * .055 + .07 * (j % 5), e_), (h * .055 + .07 * (j % 5), e_)], tin, 'vc')
            B.poly('mp_teja', A[0][::-1], E.osc(tin, .7), 'vc')
            if j == k - 1:
                B.poly('mp_teja', A[1], E.osc(tin, .7), 'vc')


# ------------------------------------------------------------------------------------------------ tapias
def choca(B, z, V_, o, alto=None, bajo=None, sup='concrete'):
    """Prisma de choque de la medida exacta: grueso de la pieza y coronación real, por tramos rectos."""
    alto = alto or z.cima
    for p, q in zip(V_, V_[1:]):
        P3 = []
        for v in (p, q):
            y0 = (min(z.pie(v, 1), z.pie(v, -1)) - .35) if bajo is None else bajo(v)
            for s in (o, -o):
                x, zz = z.pt(v, s, True)
                P3 += [(x, y0, zz), (x, alto(v), zz)]
        # 0 a+ bajo, 1 a+ alto, 2 a− bajo, 3 a− alto, 4 e+ bajo, 5 e+ alto, 6 e− bajo, 7 e− alto
        Q = [(4, 0, 1, 5), (2, 6, 7, 3), (1, 3, 7, 5), (0, 2, 3, 1), (6, 4, 5, 7)]
        cx = [sum(v[i] for v in P3) / 8 for i in range(3)]
        T = []
        for f in Q:
            A = [np.array(P3[i]) for i in f]
            m = np.cross(A[1] - A[0], A[2] - A[0])
            f = f if np.dot(m, sum(A) / 4 - np.array(cx)) > 0 else f[::-1]
            T += [(f[0], f[1], f[2]), (f[0], f[2], f[3])]
        b.col_tris(B, P3, T, sup)


_pilares = []


def pilar(B, z, v, g, mat, tin, cap, vuelo=.05, ancho=.36, alto=None):
    """Pilastra que abraza el muro y asoma `vuelo` por las dos caras, con su piedra de remate (que no pasa de la coronación de la pieza)."""
    alto = alto if alto is not None else z.cima(min(max(v, 0), z.L))
    y0 = min(z.pie(v, 1), z.pie(v, -1)) - .35
    c, o, yaw = z.pt(min(max(v, .001), z.L - .001), 0), g + vuelo, math.atan2(z.d[0], z.d[1])
    x, zz = z.a[0] + z.d[0] * v, z.a[1] + z.d[1] * v
    del c
    if any(math.hypot(x - q[0], zz - q[1]) < .15 and abs(alto - q[2]) < .3 for q in _pilares):   # dos tramos que se encuentran comparten pilastra
        return
    _pilares.append((x, zz, alto))
    B.obox(mat, (x, y0, zz), (2 * o, alto - .07 - y0, ancho), yaw, tin, 'vc', 'frlk')
    B.obox('mp_hormigon', (x, alto - .07, zz), (2 * o + .07, .07, ancho + .07), yaw, t('mp_hormigon', cap), 'vc', 'frlkbt')


def tapia(B, ctx, z):
    r = b.azar('tapia', z.i)
    g = z.w / 2 - .01
    v0 = 0.0
    trozos = ESTILO.get(z.i, [(1, 'piedra', None, None, 'mortero', 0)])
    for k, (fin, fab, col, zoc, rem, pil) in enumerate(trozos):
        v1 = z.L * fin
        V_ = z.metros(v0, v1, 2.2)
        cima = lambda v: z.cima(v) - CANTO[rem] + (.004 if rem != 'nada' else 0)  # noqa: E731
        pies = {l: (lambda v, l=l: z.pie(v, l) - .3) for l in (1, -1)}  # noqa: E741
        puntas = (k > 0 or not z.junta[0], k < len(trozos) - 1 or not z.junta[1])
        for lado in (1, -1):
            if fab == 'piedra':
                cara(B, z, lado, g, V_, pies[lado], cima, PIED, OCRE, (.45, .2))
            elif fab == 'bloque':
                lim = col != GRIS
                cara(B, z, lado, g, V_, pies[lado], cima, BLOQ, t(BLOQ, col), (.55 if lim else .7, .30))
            else:
                zh = .95 if fab == 'mixta' else .42
                corte = lambda v, l=lado, h=zh: z.pie(v, l) + h  # noqa: E731, E741
                tin = t(PINT, col)
                if fab == 'mixta':
                    cara(B, z, lado, g + .03, V_, pies[lado], corte, PIED, OCRE, (.45, .1))
                    extruye(B, z, V_, [(lado * (g + .03), 0), (lado * (g + .03), .03), (lado * g, .03)][::lado], lambda v, c=corte: c(v) - .005, 'mp_hormigon', t('mp_hormigon', '#b9ae98'), tapas=(False, False))
                elif zoc:
                    cara(B, z, lado, g + .008, V_, pies[lado], corte, PINT, t(PINT, zoc), (.7, .25))
                cara(B, z, lado, g, V_, corte if zoc or fab == 'mixta' else pies[lado], cima, PINT, tin, (.10 if zoc or fab == 'mixta' else .6, .30))
        mat, tin = {'piedra': (PIED, OCRE), 'bloque': (BLOQ, t(BLOQ, col or GRIS))}.get(fab, (PINT, t(PINT, col or BL)))
        for v, si, inv in ((v0, puntas[0], True), (v1, puntas[1], False)):                       # testeros
            if si:
                y0 = min(z.pie(v, 1), z.pie(v, -1)) - .3
                q = [(*z.pt(v, g), y0), (*z.pt(v, g), cima(v)), (*z.pt(v, -g), cima(v)), (*z.pt(v, -g), y0)]
                B.quad_uv(mat, [(x, y, zz) for x, zz, y in (q[::-1] if inv else q)], [(0, y0), (0, cima(v)), (2 * g, cima(v)), (2 * g, y0)][::-1 if inv else 1], tin, 'vc')
        if rem == 'nada':                                                       # murete a medio hacer: se ve el hueco del bloque por arriba
            extruye(B, z, z.metros(v0, v1, 3), [(g, -.002), (g, 0), (-g, 0), (-g, -.002)], z.cima, BLOQ, t(BLOQ, '#97938a'))
            for j in range(int((v1 - v0) / .2)):
                v = v0 + .1 + .2 * j
                x, zz = z.pt(v, 0)
                y = z.cima(v) + .0025
                d, n = z.d, z.n
                for s in (-.5, .5):
                    c = (x + n[0] * s * .23, zz + n[1] * s * .23)
                    q = [(c[0] + d[0] * i * .065 + n[0] * j_ * .075, y, c[1] + d[1] * i * .065 + n[1] * j_ * .075) for i, j_ in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
                    m = np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0]))
                    B.quad_uv('flat', q if m[1] > 0 else q[::-1], [(0, 0), (1, 0), (1, 1), (0, 1)], flat('#2e2b27', .95), 'vc')
        else:
            remate(B, z, v0, v1, rem, g, None, r, puntas)
        if pil and v1 - v0 > pil * 1.3:
            m = max(1, int((v1 - v0) / pil + .5))
            for j in range(0 if puntas[0] else 1, m + (1 if puntas[1] else 0)):
                pilar(B, z, min(max(v0 + (v1 - v0) * j / m, .18), z.L - .18), g, *((BLOQ, t(BLOQ, E.C.viva(col, 1.0) if False else col)) if fab == 'bloque' else (PINT, t(PINT, col))), '#c9bfa9')
        elif k and not pil:                                                     # dos dueños: un pilar en el encuentro
            pilar(B, z, v0, g, PINT, t(PINT, BL if col != BL else CR), '#c9bfa9', .04)
        vida(B, ctx, z, v0, v1, fab, col, r, CANTO[rem])
        v0 = v1
    choca(B, z, z.metros(0, z.L, 9.0), z.w / 2)


def vida(B, ctx, z, v0, v1, fab, col, r, canto=.07):
    """Lo que el tiempo y los vecinos dejan en un muro: humedades, churretes, parches, una reja de respiradero, un cable."""
    for lado in (1, -1):
        fr, u = z.marco(lado)
        L = v1 - v0
        for j in range(int(L / 2.3 + r.random())):
            v = v0 + r.uniform(.8, max(.9, L - .8))
            y, c = z.pie(v, lado), z.cima(v)
            n, an, al, dv = r.choice((('humitat', 2.0, .55, .28), ('esquitx', 1.7, .5, .24), ('xorro_a', 1.1, .9, None), ('xorro_b', 1.0, 1.0, None), ('fregat', 1.3, .55, .9)))
            if fab == 'piedra' and n in ('fregat',):
                continue
            K.calca(B, n, fr, u(v), y + dv if dv else c - canto + .01 - al / 2, .034 if fab == 'mixta' and dv else .012, an * r.uniform(.8, 1.15), al, r.uniform(.55, .95) if dv else r.uniform(.8, 1.0), trozo=0)      # el churrete nace del remate
        if fab in ('blanca', 'mixta') and L > 2.5:                              # grietas finas y pintura saltada, sobre todo cerca del pie
            s = b.azar('pintura', z.i, lado, round(v0, 1))
            for j in range(int(L / 3.1 + s.random())):
                v, pie = v0 + s.uniform(.7, max(.8, L - .7)), .95 if fab == 'mixta' else .42
                n, an, al = s.choice((('esquerda_a', .9, .75), ('escrostonat', .55, .5), ('escrostonat', .7, .6), ('xorro_b', .8, .8)))
                y = z.cima(v) - canto + .01 - al / 2 if n == 'xorro_b' else z.pie(v, lado) + pie + .04 + al / 2 + s.random() ** 2 * .5
                if y + al / 2 < z.cima(v) - canto + .02:
                    K.calca(B, n, fr, u(v), y, .010, an, al, s.uniform(.55, .95), trozo=0, espejo=s.random() < .5)
        if fab in ('blanca', 'bloque') and L > 4 and r.random() < .7:
            for q in range(r.choice((1, 1, 2))):
                v = v0 + r.uniform(.9, L - .9)
                base_ = col or BL
                if fab == 'bloque':                                             # una pintada tapada a rodillo: el mismo bloque, de otra mano de pintura
                    E.parche(B, fr, u(v), z.pie(v, lado) + r.uniform(.9, 1.4), r.uniform(.9, 1.7), r.uniform(.45, .8), _otro(base_, r), ('tp', z.i, lado, q), .004, BLOQ, halo=False)
                    continue
                E.parche(B, fr, u(v), z.pie(v, lado) + r.uniform(.5, 1.5), r.uniform(.35, .8), r.uniform(.25, .5), '#b9b2a4' if r.random() < .4 else _otro(base_, r), ('tp', z.i, lado, q), .004, PINT)


def _otro(c, r):
    """El mismo color, de otro bote de pintura."""
    k = r.uniform(.90, 1.04)
    v = [min(255, int(int(c[i:i + 2], 16) * k * r.uniform(.985, 1.015))) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(v)


# ------------------------------------------------------------------------------------------------ contención y bancales
BAJO_ARCO = {17: ((0, .33), (.33, 1.27), (1.27, 1.6)), 18: ((0, .33), (.33, 1.27), (1.27, 1.6))}   # estos dos muros se meten debajo del arco entre bancales: dentro no llevan losa (asomaba 4 cm, sin luz, como una tira negra)


def contencion(B, ctx, z):
    """Mampostería con contrafuertes por la cara que cae, mechinales con su reguero y losa de coronación."""
    r = b.azar('conten', z.i)
    g = z.w / 2 - .01
    V_ = z.metros(0, z.L, 2.2)
    cima = lambda v: z.cima(v) - .065  # noqa: E731
    for lado in (1, -1):
        Y0 = z.zocalo(V_, lado)
        cara(B, z, lado, g, V_, lambda v, Y=Y0: float(np.interp(v, V_, Y)), cima, PIED, OCRE, (.5, .25))
    for v, si, inv in ((0.0, not z.junta[0], True), (z.L, not z.junta[1], False)):
        if si:
            y0 = z.testa(v)
            q = [(*z.pt(v, g), y0), (*z.pt(v, g), cima(v)), (*z.pt(v, -g), cima(v)), (*z.pt(v, -g), y0)]
            B.quad_uv(PIED, [(x, y, zz) for x, zz, y in (q[::-1] if inv else q)], [(0, y0), (0, cima(v)), (2 * g, cima(v)), (2 * g, y0)][::-1 if inv else 1], OCRE, 'vc')
    for v0, v1 in BAJO_ARCO.get(z.i, ((0, z.L),)):
        remate(B, z, v0, v1, 'losa', g, '#c4b394', r)
    for lado in (1, -1):
        h = [z.cima(v) - z.pie(v, lado) for v in V_]
        if max(h) < 3.4:
            continue
        fr, u = z.marco(lado)
        k = int(z.L / 2.1)
        for j in range(k):
            v = z.L * (j + .5) / k
            y = z.pie(v, lado)
            if z.cima(v) - y < 3.2:
                continue
            c = fr.p(u(v), y + .75 + .1 * (j % 2), .002)
            B.cylinder('flat', c, .035, .012, 8, flat('#15120e', .9), 'vc', (False, True), axis=fr.W)
            K.calca(B, 'xorro_a' if j % 2 else 'xorro_b', fr, u(v), y + .38, .012, .5, .8, .8, trozo=0)
    choca(B, z, z.metros(0, z.L, 9.0), z.w / 2)


def machon(B, x, z, a, c, y1, mat=PIED, tin=OCRE, losa='#c4b394'):
    y0 = min(float(P.suelo(x + i * (a / 2 + .15), z + j * (c / 2 + .15))) for i in (-1, 0, 1) for j in (-1, 0, 1)) - .45
    B.obox(mat, (x, y0, z), (a, y1 - .08 - y0, c), 0.0, tin, 'lm', 'frlk')
    B.obox('mp_hormigon', (x, y1 - .08, z), (a + .08, .08, c + .08), 0.0, t('mp_hormigon', losa), 'vc', 'frlktb')
    B.collider_obox((round(x, 3), round(y0, 3), round(z, 3)), (a, round(y1 - y0, 3), c), 0.0, 'stone')
    q = [(x - a / 2, z - c / 2), (x + a / 2, z - c / 2), (x + a / 2, z + c / 2), (x - a / 2, z + c / 2)]
    for p_, e_ in zip(q, q[1:] + q[:1]):
        fr, W = b.marco(p_, e_)
        if fr.W[0] * (fr.p(W / 2, 0, 0)[0] - x) + fr.W[2] * (fr.p(W / 2, 0, 0)[2] - z) < 0:
            fr, W = b.marco(e_, p_)
        K.calca(B, 'xorro_a', fr, W * .5, y1 - .55, .012, .8, .9, .7, trozo=0)
        mancha(B, fr, W, 0.0, ('machon', x, z))


def mancha(B, fr, W, y, clave, k=1.0):
    """Salpicadura, humedad y polvo al pie de un paño, al mapa de desgaste."""
    r = b.azar('desgaste', *clave) if isinstance(clave, tuple) else b.azar('desgaste', clave)
    U, N, p0 = (fr.U[0], fr.U[2]), (fr.W[0], fr.W[2]), fr.p(0.0, y, 0.0)
    for q in (dict(t='splash', h=(.14, .55), k=.85 * k), dict(t='foot', d=.5, k=.75 * k), dict(t='damp', h=(.35, 1.1), k=.8 * k)):
        B.wear.append(dict(q, p0=p0, U=U, W=N, len=W, s=r.randrange(1 << 20)))


def desgasta(B, z):
    """Lo que el agua y el polvo dejan en las dos caras de una pieza de obra: el pie salpicado y húmedo, y churretes que caen de la albardilla."""
    r = b.azar('churretes', z.i)
    for lado in (1, -1):
        fr, u = z.marco(lado)
        mancha(B, fr, z.L, 0.0, ('pieza', z.i, lado))
        for j in range(int(z.L / 1.5 + r.random())):
            v = r.uniform(.3, max(.31, z.L - .3))
            alto = z.cima(v) - z.pie(v, lado)
            if alto > .7:
                B.wear.append(dict(t='drip', p=fr.p(u(v), z.cima(v) - .07, 0.0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), w=r.uniform(.12, .9), L=min(alto * .8, r.uniform(.5, 1.7)), k=r.uniform(.35, .8), s=r.randrange(1 << 20)))


# ------------------------------------------------------------------------------------------------ parterres
TIERRA = 1.32


def parterre(B, ctx, z):
    """Jardinera corrida de mampostería: dos muros de 25 cm, tierra a 1,32 y losa clara que vuela 3 cm, con la coronación a 1,40 exactos."""
    r = b.azar('parterre', z.i)
    g, mu = z.w / 2 - .01, .25
    V_ = z.metros(0, z.L, 2.2)
    cima = lambda v: z.cima(v) - .065  # noqa: E731
    tierra = lambda v: z.cima(v) - 1.40 + TIERRA  # noqa: E731
    for lado in (1, -1):
        Y0 = z.zocalo(V_, lado)
        cara(B, z, lado, g, V_, lambda v, Y=Y0: float(np.interp(v, V_, Y)), cima, PIED, OCRE, (.45, .1))
        o0, o1 = lado * (g - mu), lado * (g + .03)
        C = [0.0]
        N = [0.0] + [float(v) for v in z.nudos if .3 < v < z.L - .3] + [z.L]
        for p, q in zip(N, N[1:]):
            k = max(1, int((q - p) / .9 + .5))
            C += [p + (q - p) * j / k for j in range(1, k + 1)]
        tin = t('mp_hormigon', '#d2c4a6')
        for j, (p, q) in enumerate(zip(C, C[1:])):
            a_, e_ = p + (.004 if j else 0 if z.junta[0] else -.035), q - (.004 if j < len(C) - 2 else 0 if z.junta[1] else -.035)      # en la punta vuela lo mismo que la losa del testero
            pf = [(o1, -.07), (o1, -.014), (o1 - lado * .014, 0), (o0 + lado * .012, 0), (o0, -.012), (o0, -.11)]
            extruye(B, z, [a_, e_], pf[::lado], z.cima, 'mp_hormigon', E.osc(tin, r.uniform(.92, 1.06)), tapas=(j == 0 and not z.junta[0], j == len(C) - 2 and not z.junta[1]))
    # tierra: cuatro franjas algo abombadas
    O = [g - mu, .55, 0.0, -.55, -(g - mu)]
    VV = z.metros(0, z.L, 1.1)
    M = {}
    for v in VV:
        for j, o in enumerate(O):
            x, zz = z.pt(v, o)
            M[v, j] = (x, tierra(v) + (0 if j in (0, 4) else .035 + .03 * math.sin(x * 2.1 + zz * 1.7) * math.cos(zz * 2.9 - x)) - (.0 if 0 < v < z.L else .0), zz)
    mat, tin = 'mp_tierra', t('mp_tierra', '#b08a5c')
    for p, q in zip(VV, VV[1:]):
        for j in range(4):
            Q = [M[p, j], M[p, j + 1], M[q, j + 1], M[q, j]]
            B.quad_uv(mat, Q, [(c[0], -c[2]) for c in Q], E.osc(tin, r.uniform(.94, 1.05)), 'vc')
    for v, si, inv in ((0.0, not z.junta[0], True), (z.L, not z.junta[1], False)):                # testero con su losa
        if not si:
            continue
        y0 = z.testa(v)
        q = [(*z.pt(v, g), y0), (*z.pt(v, g), cima(v)), (*z.pt(v, -g), cima(v)), (*z.pt(v, -g), y0)]
        B.quad_uv(PIED, [(x, y, zz) for x, zz, y in (q[::-1] if inv else q)], [(0, y0), (0, cima(v)), (2 * g, cima(v)), (2 * g, y0)][::-1 if inv else 1], OCRE, 'lm')
        s = 1 if inv else -1
        c, yaw = (z.a if inv else z.e), math.atan2(z.d[0], z.d[1])
        m = (c[0] + z.d[0] * s * (mu / 2 - .02), c[1] + z.d[1] * s * (mu / 2 - .02))
        B.obox('mp_hormigon', (m[0], z.cima(v) - .1, m[1]), (2 * g - .5, .1, mu + .02), yaw, t('mp_hormigon', '#d2c4a6'), 'vc', 'frlkt')
    for lado in (1, -1):
        fr, u = z.marco(lado)
        for j in range(int(z.L / 5 + r.random())):
            v = r.uniform(.7, z.L - .7) if z.L > 1.6 else z.L / 2
            K.calca(B, r.choice(('humitat', 'xorro_a')), fr, u(v), z.pie(v, lado) + .4, .012, 1.3, .6, r.uniform(.35, .65), trozo=0)
    choca(B, z, z.metros(0, z.L, 9.0), z.w / 2)


# ------------------------------------------------------------------------------------------------ celosías de cañizo
def celosia(B, ctx, z):
    """Paños de cañizo viejo de 2,40 cosidos a postes de madera: la altura es la del trazado; el borde de arriba, el de las cañas, baja de ahí."""
    r = b.azar('celosia', z.i)
    suelta = z.w < .8                                                        # la de junto a la escalera arranca de una jardinera baja de obra
    pos = [z.L * j / max(1, int(z.L / 2.4 + .5)) for j in range(max(1, int(z.L / 2.4 + .5)) + 1)]
    suelo = lambda v: z.cima(v) - z.p['altura'] + (.42 if suelta else TIERRA - .03)  # noqa: E731
    mad = t('mp_madera', '#8d7558')
    yaw = math.atan2(z.d[0], z.d[1])
    if suelta:
        base = lambda v: z.cima(v) - z.p['altura'] + .45  # noqa: E731
        V_ = z.metros(0, z.L, 2.5)
        for lado in (1, -1):
            cara(B, z, lado, .29, V_, lambda v, l=lado: z.pie(v, l) - .35, lambda v: base(v) - .05, PIED, OCRE, (.45, .1))  # noqa: E741
        for v, inv in ((0.0, True), (z.L, False)):
            y0 = min(z.pie(v, 1), z.pie(v, -1)) - .35
            q = [(*z.pt(v, .29), y0), (*z.pt(v, .29), base(v) - .05), (*z.pt(v, -.29), base(v) - .05), (*z.pt(v, -.29), y0)]
            B.quad_uv(PIED, [(x, y, zz) for x, zz, y in (q[::-1] if inv else q)], [(0, y0), (0, base(v)), (.58, base(v)), (.58, y0)][::-1 if inv else 1], OCRE, 'vc')
        extruye(B, z, V_, [(.32, -.06), (.32, 0), (-.32, 0), (-.32, -.06)], base, 'mp_hormigon', t('mp_hormigon', '#d2c4a6'))
        choca(B, z, z.metros(0, z.L, 9.0), z.w / 2, base)
    for j, v in enumerate(pos):
        x, zz = z.a[0] + z.d[0] * v, z.a[1] + z.d[1] * v
        for s in ((0,),) if not suelta else ((0,),):
            y0, y1 = suelo(v) - .15, z.cima(v) - .035
            B.cylinder('mp_madera', (x, y0, zz), .042, y1 - y0, 7, E.osc(mad, r.uniform(.85, 1.1)), 'vc', (False, True))
    for p, q in zip(pos, pos[1:]):
        edad = r.random()
        tin = E.osc((1.22 - .28 * edad, 1.16 - .14 * edad, 1.06 + .24 * edad, 1), r.uniform(.86, 1.08))
        k = max(4, int((q - p) / .2 + .5))
        com, du, cae = r.uniform(-.02, .03), r.uniform(0, 2.4), r.uniform(.0, .05) if r.random() < .6 else r.uniform(.08, .16)
        bor = [r.uniform(.0, .035) + cae * (i / k if edad > .5 else 1 - i / k) for i in range(k + 1)]
        bor[r.randrange(k + 1)] = 0.0                                          # al menos una caña llega a la altura exacta
        for s in (1, -1):
            fr, u = z.marco(s, .05)
            F = [(p + (q - p) * i / k, math.sin(math.pi * i / k) * com + s * .012 + .05 * 1) for i in range(k + 1)]
            pts, uv = [], []
            for (v, o), h in zip(F, bor):
                x, zz = z.a[0] + z.d[0] * v + z.n[0] * o, z.a[1] + z.d[1] * v + z.n[1] * o
                y0, y1 = suelo(v) + .02, z.cima(v) - h
                pts += [(x, y0, zz), (x, y1, zz)]
                uv += [(du + v * s, 0.0), (du + v * s, y1 - y0)]
            pol = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) if s < 0 else (2 * i + 2, 2 * i, 2 * i + 1, 2 * i + 3) for i in range(k)]
            b.malla(B, CANA, pts, pol, uv, tin if s > 0 else E.osc(tin, .94), 'vc')
        for h in (.28, .86) if not suelta else (.35, 1.1, 1.75):                   # largueros, por detrás
            y = [suelo(v) + h * (z.cima(v) - suelo(v)) / (1.1 if not suelta else 1.98) for v in (p, q)]
            m = ((p + q) / 2)
            x, zz = z.a[0] + z.d[0] * m - z.n[0] * .02, z.a[1] + z.d[1] * m - z.n[1] * .02
            B.tube('mp_madera', [(x - z.d[0] * (q - p) / 2, y[0], zz - z.d[1] * (q - p) / 2), (x + z.d[0] * (q - p) / 2, y[1], zz + z.d[1] * (q - p) / 2)], .022, 4, mad)
    choca(B, z, [0.0, *[float(v) for v in z.nudos if .5 < v < z.L - .5], z.L], .09, bajo=lambda v: suelo(v) - .1, sup='wood')


# ------------------------------------------------------------------------------------------------ setos
def seto(B, ctx, z):
    """Dos hileras del tramo de seto del kit, una sobre otra, y dentro un macizo oscuro: no se ve a través."""
    r = b.azar('seto', z.i)
    k = z.p['altura'] / 1.79
    n = max(1, int(z.L / (1.0 * k) + .5))
    yaw = math.atan2(-z.d[1], z.d[0])                                          # el largo del tramo va en X
    for fila, dy in enumerate((0.0, .46 * k, .90 * k)):
        for j in range(n + (fila % 2)):
            v = z.L * (j + (.5 if fila % 2 == 0 else 0)) / n
            v = min(max(v, .46 * k), z.L - .46 * k)
            x, zz = z.a[0] + z.d[0] * v, z.a[1] + z.d[1] * v
            ctx.prop('mp_seto_1m', x, zz, yaw + (math.pi if r.random() < .5 else 0), dy=dy - .03 - (.05 if fila else 0), escala=k * r.uniform(.98, 1.02) * (.985 if fila == 1 else 1))
    V_ = z.metros(0, z.L, 3.0)
    w = z.w / 2 - .22
    for p, q in zip(V_, V_[1:]):
        m, yaw2 = (p + q) / 2, math.atan2(z.d[0], z.d[1])
        y = min(z.cima(p), z.cima(q)) - z.p['altura']
        B.obox('flat', (z.a[0] + z.d[0] * m, y + .10, z.a[1] + z.d[1] * m), (2 * w, z.p['altura'] - .42, q - p + .001 if q < z.L - .1 and p > .1 else q - p - .3), yaw2, flat('#26321a', .97), 'vc', 'frlkt')
    choca(B, z, z.metros(0, z.L, 9.0), z.w / 2 - .1, sup='grass')


# ------------------------------------------------------------------------------------------------ arcos
# nº de pieza → eje del paso (a, e), medio ancho del hueco y medio ancho de la obra si no es el del trazado
ARCOS = {21: ((-30.4, 87.6), (-24.6, 87.6), 1.72, 2.33, 9.95), 33: ((-47.6, 109.72), (-43.6, 110.36), 1.72, 2.36), 43: ((-5.7, 112.4), (3.1, 108.4), 1.78, None)}


def arco(B, ctx, i, p):
    """Bóveda de mampostería por encima de una escalera: por abajo sigue la cuesta a la luz del trazado, por arriba es plana. Rosca de ladrillo y losa de coronación."""
    a, e, h, W_, *pisa = ARCOS[i]                                               # pisa: cota de la albardilla en la que se apoya el lado que vuela
    q = p['poligono']
    L = math.dist(a, e)
    d = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
    n = (d[1], -d[0])
    W = W_ or max(abs((x - a[0]) * n[0] + (z - a[1]) * n[1]) for x, z in q)
    T0, T1, S = P.rejilla('techo0'), P.rejilla('techo1'), P.rejilla('suelo')
    pt = lambda v, o: (a[0] + d[0] * v + n[0] * o, a[1] + d[1] * v + n[1] * o)  # noqa: E731
    lee = lambda R, v, o: float(R[P.casilla(*pt(v, o))])  # noqa: E731
    v = np.linspace(.35, L - .35, 9)
    m, c = np.polyfit(v, [lee(T0, k, 0) for k in v], 1)
    y1 = max(lee(T1, k, 0) for k in v)
    luz = lambda k: m * k + c + .03  # noqa: E731
    fl = .55                                                                   # flecha: la bóveda sube por encima de la luz pedida
    N = 12
    curva = lambda k: [(h * math.cos(math.pi * j / N), luz(k) + fl * math.sin(math.pi * j / N)) for j in range(N + 1)]  # noqa: E731
    lados = {}
    for s in (1, -1):                                                           # por fuera del hueco: o llega al suelo, o vuela sobre el bancal
        o = (h + W) / 2 * s
        su = [lee(S, k, o) for k in v]
        vuela = [lee(T0, k, W * .97 * s) for k in v if lee(T0, k, W * .97 * s) < 900]
        libre = min(luz(0), luz(L)) - .8 > max(su)
        lados[s] = (min([min(vuela) + .02] + pisa) if libre and vuela else None, min(su) - .4)
    ladr, tin = t('mp_ladrillo', '#a5684b'), OCRE
    X = lambda k, o, y: (pt(k, o)[0], y, pt(k, o)[1])  # noqa: E731
    Vs, Ts = [], []

    def quad(mat, Q, uv, col, modo='vc', mira=None, col_=True):
        A = [np.array(w) for w in Q]
        nn = np.cross(A[1] - A[0], A[2] - A[0])
        if np.dot(nn, np.array(mira)) < 0:
            Q, uv = Q[::-1], uv[::-1]
        B.quad_uv(mat, Q, uv, col, modo)
        if col_:
            k = len(Vs)
            Vs.extend(Q)
            Ts.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)])
    D, NN = (d[0], 0, d[1]), (n[0], 0, n[1])
    # bóveda
    pasos = np.linspace(0, L, max(2, int(L / 2 + .5)) + 1)
    for k0, k1 in zip(pasos, pasos[1:]):
        A, C = curva(k0), curva(k1)
        for j in range(N):
            an = math.pi * (j + .5) / N
            Q = [X(k0, *A[j]), X(k0, *A[j + 1]), X(k1, *C[j + 1]), X(k1, *C[j])]
            s0, s1 = (math.pi * h * .6 * w / N for w in (j, j + 1))
            quad('mp_ladrillo', Q, [(k0, s0), (k0, s1), (k1, s1), (k1, s0)], E.osc(ladr, .92), 'vc', tuple(-math.cos(an) * w for w in NN[:1]) + (-math.sin(an),) + (-math.cos(an) * NN[2],))
    # frentes: por encima del arco y a los lados
    yc = y1 - .09
    for k, s in ((0.0, -1), (L, 1)):
        mira = (D[0] * s, 0, D[2] * s)
        A = curva(k)
        for j in range(N):
            Q = [X(k, *A[j]), X(k, *A[j + 1]), X(k, A[j + 1][0], yc), X(k, A[j][0], yc)]
            quad(PIED, Q, [(A[j][0], A[j][1]), (A[j + 1][0], A[j + 1][1]), (A[j + 1][0], yc), (A[j][0], yc)], tin, 'lm', mira)
        for w in (1, -1):
            vol, sol = lados[w]
            y0 = vol if vol is not None else sol
            Q = [X(k, w * h, y0), X(k, w * W, y0), X(k, w * W, yc), X(k, w * h, yc)]
            quad(PIED, Q, [(w * h, y0), (w * W, y0), (w * W, yc), (w * h, yc)], tin, 'lm', mira)      # en el mapa de luz: por vértice, un solo vértice metido en un arbusto teñía de verde el paño entero
        for j in range(2 * N):                                                  # rosca: dovelas de ladrillo que asoman 3 cm
            a0, a1 = math.pi * (j + .06) / (2 * N), math.pi * (j + .94) / (2 * N)
            f = lambda an, g: (math.cos(an) * (h + g), luz(k) + math.sin(an) * (fl + g))  # noqa: E731, B023
            q = [f(a0, 0), f(a0, .24), f(a1, .24), f(a1, 0)]
            co = E.osc(ladr, b.azar('rosca', i, k, j).uniform(.82, 1.15))
            quad('mp_ladrillo', [X(k + s * .03, *w) for w in q], [(0, .0625 * j), (.24, .0625 * j), (.24, .0625 * j + .06), (0, .0625 * j + .06)], co, 'vc', mira, False)
            for u0, u1 in ((0, 1), (1, 2), (2, 3), (3, 0)):
                x0, x1 = q[u0], q[u1]
                me = sum(w[0] for w in q) / 4, sum(w[1] for w in q) / 4
                mi = ((x0[0] + x1[0]) / 2 - me[0], (x0[1] + x1[1]) / 2 - me[1])
                quad('mp_ladrillo', [X(k, *x0), X(k, *x1), X(k + s * .03, *x1), X(k + s * .03, *x0)], [(0, 0), (.1, 0), (.1, .03), (0, .03)], E.osc(co, .8), 'vc', (mi[0] * n[0], mi[1], mi[0] * n[1]), False)
    # costados, bajos volados y coronación
    for w in (1, -1):
        vol, sol = lados[w]
        y0 = vol if vol is not None else sol
        K_ = np.linspace(0, L, max(1, int(L / 3 + .5)) + 1)
        for k0, k1 in zip(K_, K_[1:]):
            quad(PIED, [X(k0, w * W, y0), X(k1, w * W, y0), X(k1, w * W, yc), X(k0, w * W, yc)], [(k0, y0), (k1, y0), (k1, yc), (k0, yc)], tin, 'lm', (n[0] * w, 0, n[1] * w))
        quad(PIED, [X(0, w * h, y0), X(L, w * h, y0), X(L, w * h, luz(L)), X(0, w * h, luz(0))], [(0, y0), (L, y0), (L, luz(L)), (0, luz(0))], tin, 'lm', (-n[0] * w, 0, -n[1] * w))
        pie_ = [min(lee(S, k, w * (h - r_)) for r_ in (.15, .45)) - .35 for k in (.1, L - .1)]
        if vol is None and min(pie_) < y0 - .02:                                # donde la ladera de fuera queda más alta que los peldaños, el paño se alarga hasta ellos (detrás hay muro: el choque no cambia)
            ya, yb, he = *(min(q_, y0) for q_ in pie_), w * (h + .012)           # 12 mm por detrás: donde ya hay muro del terreno en ese plano, queda tapado y no parpadea
            quad(PIED, [X(0, he, ya), X(L, he, yb), X(L, he, y0), X(0, he, y0)], [(0, ya), (L, yb), (L, y0), (0, y0)], tin, 'lm', (-n[0] * w, 0, -n[1] * w), False)
        if vol is not None:
            quad('mp_hormigon', [X(0, w * h, y0), X(L, w * h, y0), X(L, w * W, y0), X(0, w * W, y0)], [(0, 0), (L, 0), (L, W - h), (0, W - h)], t('mp_hormigon', '#b9ae98'), 'vc', (0, -1, 0))
    for k in range(int(L / 1.1 + .5)):                                           # losas de coronación, con vuelo y junta
        k0, k1 = (L * (k + w) / int(L / 1.1 + .5) for w in (0, 1))
        k0, k1 = (k0 - .05 if k == 0 else k0 + .004), (k1 + .05 if k == int(L / 1.1 + .5) - 1 else k1 - .004)
        c = pt((k0 + k1) / 2, 0)
        B.obox('mp_hormigon', (c[0], y1 - .09, c[1]), (2 * W + .1, .09, k1 - k0), math.atan2(d[0], d[1]), t('mp_hormigon', E.C.gris and '#c4b394'), 'vc', 'frlktb')
    quad(PIED, [X(0, -W, y1), X(L, -W, y1), X(L, W, y1), X(0, W, y1)], [(0, 0), (.1, 0), (.1, .1), (0, .1)], tin, 'vc', (0, 1, 0)) if False else None
    k = len(Vs)
    Vs.extend([X(0, -W, y1), X(L, -W, y1), X(L, W, y1), X(0, W, y1)])
    A = np.cross(np.subtract(Vs[k + 1], Vs[k]), np.subtract(Vs[k + 2], Vs[k]))
    Ts.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)] if A[1] > 0 else [(k + 2, k + 1, k), (k + 3, k + 2, k)])
    b.col_tris(B, Vs, Ts, 'concrete')
    for s, k in ((-1, 0.0), (1, L)):
        fr, WW = b.marco(pt(k, -W * s), pt(k, W * s)) if True else None
        if fr.W[0] * d[0] * s + fr.W[2] * d[1] * s < 0:
            fr, WW = b.marco(pt(k, W * s), pt(k, -W * s))
        K.calca(B, 'xorro_a', fr, WW * .28, y1 - .75, .012, 1.4, 1.3, .7, trozo=0)
        K.calca(B, 'xorro_b', fr, WW * .74, y1 - .70, .012, 1.2, 1.2, .6, trozo=0)


# ------------------------------------------------------------------------------------------------ verjas y portones
def verja(B, ctx, a, e, color, tipo):
    """Puerta de hierro cerrada, de 2,10: bastidor, chapa por abajo y barrotes arriba."""
    fr, W = b.marco(a, e)
    y0 = max(float(P.suelo(*a)), float(P.suelo(*e))) + .05
    c, H = flat(color, .45), 2.1
    partes = [(.06, W - .06)] if tipo == 'corredera' else [(.06, W / 2 - .01), (W / 2 + .01, W - .06)]
    for u0, u1 in partes:
        for x0, x1, v0, v1 in ((u0, u0 + .06, 0, H), (u1 - .06, u1, 0, H), (u0, u1, 0, .07), (u0, u1, H - .06, H), (u0, u1, .92, .97)):
            B.box_frame('flat', fr, x0, x1, y0 + v0, y0 + v1, -.025, .025, c, 'vc')
        B.box_frame('mp_chapa', fr, u0 + .06, u1 - .06, y0 + .07, y0 + .92, -.004, .004, t('mp_chapa', color), 'vc', 'fk')
        k = int((u1 - u0 - .12) / .115)
        for j in range(1, k):
            u = u0 + .06 + (u1 - u0 - .12) * j / k
            B.box_frame('flat', fr, u - .008, u + .008, y0 + .97, y0 + H - .06, -.008, .008, c, 'vc', 'fkrl')
    for u in (W / 2 - .16, W / 2 + .16) if tipo == 'hojas' else (W - .2,):
        B.box_frame('flat', fr, u - .035, u + .035, y0 + 1.0, y0 + 1.16, .025, .05, flat('#8d8f8e', .4), 'vc', 'frlt')
    for u in (0.0, W):                                                          # machones
        B.box_frame(PINT, fr, u - .20, u + .20, y0 - .5, y0 + H + .05, -.20, .20, t(PINT, BL), 'vc', 'frlk')
        B.box_frame('mp_hormigon', fr, u - .24, u + .24, y0 + H + .05, y0 + H + .12, -.24, .24, t('mp_hormigon', '#c9bfa9'), 'vc')
        B.collider_obox(tuple(round(q, 3) for q in fr.p(u, y0 - .5, 0)), (.4, H + .62, .4), 0.0, 'concrete')
    Q = [fr.p(0, y0 - .2, 0), fr.p(W, y0 - .2, 0), fr.p(W, y0 + H, 0), fr.p(0, y0 + H, 0)]
    b.col_tris(B, Q, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'metal')


def porton_obra(B, ctx, a, e):
    """Chapa galvanizada en bastidores de tres metros, apoyada en tacos de hormigón: la calle está cortada por la obra."""
    fr, W = b.marco(a, e)
    k = int(W / 3 + .5)
    r = b.azar('porton')
    for j in range(k):
        u0, u1 = W * j / k + .02, W * (j + 1) / k - .02
        y = float(P.suelo(*[fr.p((u0 + u1) / 2, 0, 0)[q] for q in (0, 2)])) + .06
        w = r.uniform(-.03, .03)
        for lado in 'f', 'k':
            B.box_frame('mp_ondulada', fr, u0 + .03, u1 - .03, y + .04, y + 2.12, w - .012, w + .012, t('mp_ondulada', ('#b8bcbc', '#aeb3b4', '#c2c4c1')[j % 3]), 'lm', lado)
        for x0, x1, v0, v1 in ((u0, u0 + .045, 0, 2.2), (u1 - .045, u1, 0, 2.2), (u0, u1, 2.12, 2.17), (u0, u1, 0, .05)):
            B.box_frame('flat', fr, x0, x1, y + v0, y + v1, w - .03, w + .03, flat('#8f9596', .45), 'vc')
        for u in (u0,):
            B.box_frame('mp_hormigon', fr, u - .35, u + .30, y - .2, y + .10, -.14, .14, t('mp_hormigon', '#a7a195'), 'vc', 'fkrlt')
        B.tube('flat', [fr.p(u0 + .02, y + 1.6, w), fr.p(u0 + .02, y - .03, -.75)], .022, 5, flat('#8f9596', .45))
    Q = [fr.p(u, y_, 0) for u, y_ in ((0, y - .6), (W, y - .6), (W, y + 2.2), (0, y + 2.2))]
    b.col_tris(B, Q, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'metal')


# vallas de obra por fuera del límite, a 0,8 m: cierran las bocas de calle por las que el suelo sigue y no se puede seguir andando. (de, a, hacia dónde queda la zona jugable)
VALLAS = [((-82.3, 147.35), (-57.6, 147.35), (0, -1)),                                 # la calle de las villas
          ((-74.35, 83.10), (-74.35, 65.45), (1, 0)), ((-74.35, 65.45), (-72.6, 58.6), (1, 0)),  # el paseo y la calle del oeste
          ((-55.85, 37.30), (-55.85, 30.20), (1, 0)),                                 # la calle del patio, del cañizo a la esquina del bloque
          ((-.30, 160.72), (13.80, 160.72), (0, -1))]                                 # el paseo por el sur
VALLA = 3.53                                                                          # de eje a eje


def obras_fuera(ctx):
    """Lo de la obra que se ve sin poder llegar: las calles cortadas con vallas y la hormigonera tras el portón."""
    r = b.azar('obras')
    y = lambda x, z: float(P.suelo(x, z))  # noqa: E731
    for a, e, dentro in VALLAS:
        L = math.hypot(e[0] - a[0], e[1] - a[1])
        n = max(1, round(L / VALLA))
        u = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
        q = (-u[1], u[0]) if -u[1] * dentro[0] + u[0] * dentro[1] > 0 else (u[1], -u[0])  # la cara de la valla, hacia dentro
        giro = math.atan2(*q) % (2 * math.pi)
        for k in range(n):
            s, f = L * (k + .5) / n, -.10 * (k % 2)
            x, z = a[0] + u[0] * s + q[0] * f, a[1] + u[1] * s + q[1] * f
            ctx.prop('mp_valla_obra', x, z, giro + r.uniform(-.03, .03), y=min(y(x - 1.7 * u[0], z - 1.7 * u[1]), y(x + 1.7 * u[0], z + 1.7 * u[1])))
    ctx.prop('mp_hormigonera_camion', -51.6, 3.6, r.uniform(-.06, .06), y=y(-51.6, 3.6))


def trepadoras(B, ctx, piezas):
    for i, v, lado, pid, k in TREPA:
        z = piezas[i]
        x, zz = z.pt(min(v, z.L - 1.0), lado * (z.w / 2 + .005))
        ctx.prop(pid, x, zz, math.atan2(z.n[0] * lado, z.n[1] * lado), y=z.pie(v, lado, z.w / 2), escala=k)


def construir(B, ctx):
    piezas = {i: Pieza(i, p) for i, p in enumerate(P.PIEZAS) if p['tipo'] in GRUPO or p['tipo'] == 'seto'}
    _ingletes(list(piezas.values()))
    _pilares.clear()
    cuenta = {}
    hace = {'tapia': tapia, 'murete': tapia, 'muro de contención': contencion, 'muro de bancal': contencion, 'parterre': parterre, 'celosía': celosia, 'seto': seto}
    for z in piezas.values():
        n = B.tri_count
        hace[z.tipo](B, ctx, z)
        if z.tipo not in ('celosía', 'seto'):
            desgasta(B, z)
        cuenta[z.tipo] = cuenta.get(z.tipo, 0) + B.tri_count - n
    n = B.tri_count
    for i, p in enumerate(P.PIEZAS):
        if p['tipo'] == 'techo':
            arco(B, ctx, i, p)
    cuenta['arcos'] = B.tri_count - n
    n = B.tri_count
    for q in VERJAS:
        verja(B, ctx, *q)
    porton_obra(B, ctx, *DENTRO)
    porton_obra(B, ctx, (-60.4, 9.4), (-60.4, 6.75))                                # la vuelta hasta la esquina del bloque
    cuenta['verjas'] = B.tri_count - n
    for q in T.MACHONES:
        machon(B, *q)
    machon(B, -47.66, 65.97, .64, .70, float(P.suelo(-47.66, 65.97)) + 2.27, BLOQ, t(BLOQ, GRIS), '#b9b2a4')      # entre la tapia de bloque y la naranja quedaba una rendija negra
    trepadoras(B, ctx, piezas)
    obras_fuera(ctx)
    print('[cl_tapias] ' + ', '.join(f'{k} {v}' for k, v in cuenta.items()))
