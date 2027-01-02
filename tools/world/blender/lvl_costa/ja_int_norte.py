"""Interiores de la manzana del bar (Barri de Jaén): casa baja cerrada por vacaciones, taller y bar turquesa.

Las plantas y los huecos salen de ja_edif_norte (SALAS, HUECOS, ALTAS): aquí se forran por dentro, se tapan los derrames y se amuebla. Lo que el trazado
pide (mostrador, mesa y pila del bar; coche, torno y estante del taller) va en su sitio y con su medida; el resto se pega a las paredes y no deja ningún
paso de menos de 1,8 m. Sillas y mesas son piezas sueltas del catálogo; lo demás, fijo y con su colisión.
"""
import math

import numpy as np

import fotometria as F
from lvl import props as PR
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_paleta as P
from . import pz_viste as V
from . import ja_edif_comun as J
from . import ja_edif_norte as N

ACERO, CROMO, NEGRO = (.50, .50, .51, .34), (.78, .78, .80, .16), K.liso('#1d1e20', .5)
MADERA, CLARA = (.62, .50, .42, 1), (1.5, 1.35, 1.2, 1)
LISAS = ('mp_lisa', 'mp_gotele', 'mp_cal')                                         # las paredes pintadas de dentro
BARRO = (.64, .97, 1.0, 1)                                                        # la rasilla del catálogo sale granate a la sombra: menos rojo


# ------------------------------------------------------------------------------------------------ ayudas
def suelto(x, z, y, yaw=0.0):
    """Marco de un mueble: origen en el suelo, u a su derecha, v arriba y w hacia su frente (yaw 0: mira a +z)."""
    c, s = math.cos(yaw), math.sin(yaw)
    return Frame((x, y, z), (c, 0.0, -s), (0, 1, 0), (s, 0.0, c))


def bulto(B, ctx, fr, u0, u1, v0, v1, w0, w1, sup='wood', cubre=''):
    """Solo la colisión (y las coberturas) de un mueble."""
    c = fr.p((u0 + u1) / 2, v0, (w0 + w1) / 2)
    B.collider_obox([round(q, 3) for q in c], [round(u1 - u0, 3), round(v1 - v0, 3), round(w1 - w0, 3)], round(math.atan2(-fr.U[2], fr.U[0]), 5), sup)
    for k in cubre:
        n = dict(f=fr.W, k=tuple(-q for q in fr.W), r=fr.U, l=tuple(-q for q in fr.U))[k]
        L = (u1 - u0) if k in 'fk' else (w1 - w0)
        m = max(1, int(L / 1.6))
        for i in range(m):
            t = (i + .5) / m
            q = fr.p(u0 + (u1 - u0) * t, v0, w1 if k == 'f' else w0) if k in 'fk' else fr.p(u1 if k == 'r' else u0, v0, w0 + (w1 - w0) * t)
            ctx.cover.append(dict(p=[round(q[0] + n[0] * .45, 2), round(q[1], 2), round(q[2] + n[2] * .45, 2)], n=[round(n[0], 3), 0.0, round(n[2], 3)], h=round(v1 - v0, 2)))


def cj(B, fr, u0, u1, v0, v1, w0, w1, col, caras='frlt', mat='flat', modo='vc'):
    B.box_frame(mat, fr, u0, u1, v0, v1, w0, w1, col, modo, caras)


def cj_luz(B, fr, u0, u1, v0, v1, w0, w1, col, caras='frlt', mat='flat', en_w=0.0, en_v=.06):
    """Caja alta y estrecha partida cerca de sus extremos. La luz de los detalles se hornea en las esquinas de cada cara: con las cuatro metidas en el
    suelo, el muro o la viga, el costado entero salía negro. en_w > 0 parte también a esa distancia de los dos bordes de w."""
    V_ = [v0, v0 + en_v, v0 + (v1 - v0) * .3, v0 + (v1 - v0) * .7, v1 - en_v, v1]
    W_ = [w0, w0 + en_w, w1 - en_w, w1] if en_w else [w0, w1]
    for a, e in zip(V_, V_[1:]):
        for p, q in zip(W_, W_[1:]):
            B.box_frame(mat, fr, u0, u1, a, e, p, q, col, 'vc', caras)


def poli_luz(B, mat, P, col, k=.3):
    """Polígono con otro más pequeño dentro, por lo mismo: los bordes tocan otras piezas y el centro no."""
    m = [sum(p[i] for p in P) / len(P) for i in range(3)]
    D = [tuple(p[i] + (m[i] - p[i]) * k for i in range(3)) for p in P]
    B.poly(mat, D, col, 'vc')
    for i in range(len(P)):
        j = (i + 1) % len(P)
        B.poly(mat, [P[i], P[j], D[j], D[i]], col, 'vc')


def corta(us, vs, H):
    """Rectángulos del paño us × vs que quedan libres de los huecos H = [(u0, v0, u1, v1)]."""
    X = sorted({us[0], us[1]} | {min(max(x, us[0]), us[1]) for h in H for x in (h[0], h[2])})
    out = []
    for a, e in zip(X, X[1:]):
        if e - a < .005:
            continue
        m, v = (a + e) / 2, vs[0]
        for h in sorted((h for h in H if h[0] < m < h[2]), key=lambda h: h[1]):
            if h[1] > v + .004:
                out.append((a, e, v, min(h[1], vs[1])))
            v = max(v, h[3])
        if vs[1] > v + .004:
            out.append((a, e, v, vs[1]))
    return [q for q in out if q[3] - q[2] > .004]


def lisa(c, k=1.0, mat='mp_lisa'):
    return J.pared(mat, c, k)


class Sala:
    """Forro de un local: bandas = [(v0, v1, material, tinte)] sobre el piso; cada arista queda con su marco interior en .caras (u de izquierda a
    derecha visto desde dentro, v sobre el piso). cercos = [(x, z, v, ancho, alto)]: donde colgó un cuadro y la pintura no se ha comido;
    acentos = [((x, z), tinte)]: la pared más cercana a ese punto va de otro color."""

    def __init__(self, B, ctx, nombre, y, alto, bandas, suelo, cielo, ajustes=(), cercos=(), acentos=()):
        self.B, self.ctx, self.y, self.alto = B, ctx, y, alto
        R = N.SALAS[nombre]
        R = self.ring = R if b.area(R) > 0 else R[::-1]
        O, cu = N.obra(B, ctx), N.obra(B, ctx).cuerpos_ja
        donde = dict(bar=('bar_o', 'bar_s', 'bar_n'), taller=('taller',), casa=('casa',), este=('bajos',))[nombre]
        n = len(R)
        huecos = {i: [] for i in range(n)}
        lista = [(p, an, al, alf, True) for p, an, al, alf in N.HUECOS[nombre]] + ([(p, an, h, alf, False) for p, an, h, alf in N.ALTAS] if nombre == 'taller' else [])
        lista += [(p, an, h, alf, False) for p, an, h, alf in N.__dict__.get('LUCES', {}).get(nombre, ())]
        self.huecos = []
        for p, an, al, alf, paso in lista:
            o = min((J.pano(O, cu[k], p) for k in donde), key=lambda q: math.hypot(q.fr.p(q.u, 0, 0)[0] - p[0], q.fr.p(q.u, 0, 0)[2] - p[1]))
            A, D = (o.fr.p(o.u + s * an / 2, 0, -.25) for s in (-1, 1))
            A0, D0 = (o.fr.p(o.u + s * an / 2, 0, 0) for s in (-1, 1))
            I = (-o.fr.W[0], -o.fr.W[2])
            # arista del forro que corta el eje del hueco
            mejor = None
            for i in range(n):
                fr, W = b.marco(R[i], R[(i + 1) % n])
                den = I[0] * fr.W[0] + I[1] * fr.W[2]
                if den > -.5:
                    continue
                cor = []
                for q in (A, D):
                    t = ((fr.O[0] - q[0]) * fr.W[0] + (fr.O[2] - q[2]) * fr.W[2]) / den
                    x, z = q[0] + I[0] * t, q[2] + I[1] * t
                    cor.append(((x - fr.O[0]) * fr.U[0] + (z - fr.O[2]) * fr.U[2], t, x, z))
                if min(c[0] for c in cor) > -.05 and max(c[0] for c in cor) < W + .05 and (mejor is None or cor[0][1] < mejor[1][0][1]):
                    mejor = (i, cor, W)
            assert mejor, (nombre, p)
            i, cor, W = mejor
            u0, u1 = sorted((W - cor[0][0], W - cor[1][0]))
            huecos[i].append((u0, alf, u1, alf + al))
            self._derrame(A, D, A0, D0, cor, alf, al, bandas, suelo, cielo, paso)
            self.huecos.append((i, (u0 + u1) / 2, an, al, alf))
        b.tapa(B, suelo[0], [R], y, suelo[1], 'lm', giro=suelo[2] if len(suelo) > 2 else 0.0, colision=None if suelo[0] in b.SUELOS else 'tile')
        if cielo:
            b.tapa(B, cielo[0], [R], y + alto, cielo[1], 'lm', abajo=True, colision='plaster')
        self.caras = []
        for i in range(n):
            fr, W = b.marco(R[i], R[(i + 1) % n], y)
            f = C.reves(fr, W, 0.0)
            self.caras.append((f, W))
            en = lambda x, z: ((x - f.O[0]) * f.U[0] + (z - f.O[2]) * f.U[2], abs((x - f.O[0]) * f.W[0] + (z - f.O[2]) * f.W[2]))  # noqa: E731, B023
            otro = next((t for (x, z), t in acentos if en(x, z)[1] < .4 and -.1 < en(x, z)[0] < W + .1), None)
            claros = [(en(x, z)[0] - a / 2, v - h / 2, en(x, z)[0] + a / 2, v + h / 2) for x, z, v, a, h in cercos if en(x, z)[1] < .4 and 0 < en(x, z)[0] < W]
            for v0, v1, mat, col in bandas:
                col = otro if otro and mat in LISAS else col
                for a, e, v, w in corta((0.0, W), (v0, v1), huecos[i] + (claros if mat in LISAS else [])):
                    m = max(1, int((e - a) / (1.7 if mat in LISAS else 3.4)))
                    for k in range(m):
                        x0, x1 = a + (e - a) * k / m, a + (e - a) * (k + 1) / m
                        q = [(x0, v), (x1, v), (x1, w), (x0, w)]
                        if mat in LISAS:                                       # usada: más sucia abajo, ahumada arriba y nunca igual de un metro a otro
                            P.degradado(B, mat, [f.p(*t, 0) for t in q], q, [C.gris(col, self._uso(f, *t)) for t in q], 'lm')
                        else:
                            B.quad_uv(mat, [f.p(*t, 0) for t in q], q, col, 'lm')
                for h in claros if mat in LISAS else ():
                    v, w = max(h[1], v0), min(h[3], v1)
                    if w - v > .02:
                        q = [(h[0], v), (h[2], v), (h[2], w), (h[0], w)]
                        B.quad_uv(mat, [f.p(*t, 0) for t in q], q, tuple(min(1.0, v * 1.10) for v in col[:3]) + (1.0,), 'lm')
            for h in claros:                                                   # el clavo, y el polvo que se posó en el canto de arriba
                cj(B, f, (h[0] + h[2]) / 2 - .004, (h[0] + h[2]) / 2 + .004, h[3] - .05, h[3] - .042, 0, .03, K.liso('#4a4844', .4), 'frltb')
                K.calca(B, 'aire_negre', f, (h[0] + h[2]) / 2, h[3] + .05, .003, (h[2] - h[0]) * 1.05, .22, .22, trozo=0)
            C.col_muro(B, f, W, [(0, -.05), (W, -.05), (W, alto), (0, alto)], huecos[i])
        self.hue = huecos
        xs, zs = [p[0] for p in R], [p[1] for p in R]
        ctx.audio['indoor'].append(dict(min=[round(min(xs), 2), round(y - .1, 2), round(min(zs), 2)], max=[round(max(xs), 2), round(y + alto, 2), round(max(zs), 2)]))

    def _uso(self, f, u, v):
        q = f.p(u, v, 0)
        n = J.ruido2((q[0] + .8 * q[2]) / 1.9, v / 1.3, 11)
        return (1.0 - .10 * n) * (.86 if v < .05 else 1.0) * (.95 if v > self.alto - .05 else 1.0)

    def roces(self, clave, lo=.70, hi=.96, cada=1.5, fuerza=.55, manos=.3):
        """Lo que dejan los respaldos de las sillas, los codos y las manos: marcas a media altura en las paredes pintadas."""
        for i, ((f, W), H) in enumerate(zip(self.caras, self.hue.values())):
            r = b.azar('roces', clave, i)
            u = r.uniform(.2, .9)
            while u < W - .5:
                a = r.uniform(.55, 1.15)
                if u + a < W - .1 and all(u + a < h[0] - .05 or u > h[2] + .05 for h in H) and r.random() < .75:
                    K.calca(self.B, 'fregat', f, u + a / 2, r.uniform(lo, hi), .003, a, a * r.uniform(.16, .30), fuerza * r.uniform(.5, 1.1), trozo=0, espejo=r.random() < .5)
                    if r.random() < manos:
                        K.calca(self.B, 'aire_negre', f, u + a * r.random(), r.uniform(1.05, 1.35), .0032, .34, .36, fuerza * .45, trozo=0)
                u += a + r.expovariate(1 / cada)
            for h in H:                                                        # junto a las puertas, la mugre de las manos
                if h[1] < .1 and h[0] > .4:
                    K.calca(self.B, 'aire_negre', f, h[0] - .16, 1.12, .0032, .30, .46, fuerza * .7, trozo=0)

    def _derrame(self, A, D, A0, D0, cor, alf, al, bandas, suelo, cielo, paso):
        """Los costados, el techo y el piso entre el muro de fuera y el forro."""
        B, y = self.B, self.y
        A1, D1 = (cor[0][2], 0, cor[0][3]), (cor[1][2], 0, cor[1][3])
        P = lambda q, v: (q[0], y + v, q[2])  # noqa: E731
        fondo = math.dist(A, A1)
        for q0, q1, s in ((A, A1, 1), (D1, D, 1)):
            L = math.dist(q0, q1)
            if L < .02:
                continue
            for v0, v1, mat, col in bandas:
                a, e = max(v0, alf), min(v1, alf + al)
                if e - a < .02:
                    continue
                B.quad_uv(mat, [P(q0, a), P(q1, a), P(q1, e), P(q0, e)], [(0, a), (L, a), (L, e), (0, e)], col, 'lm')
            if L > .05:
                C.col_quad(B, [P(q0, alf - .05), P(q1, alf - .05), P(q1, alf + al), P(q0, alf + al)], 'plaster')
        W = math.dist(A, D)
        mat, col = bandas[-1][2:]
        B.quad_uv(mat, [P(A, alf + al), P(A1, alf + al), P(D1, alf + al), P(D, alf + al)], [(0, 0), (0, fondo), (W, fondo), (W, 0)], C.gris(col, .95), 'lm')
        C.col_quad(B, [P(A, alf + al), P(A1, alf + al), P(D1, alf + al), P(D, alf + al)], 'plaster')
        if alf < .05:
            Q = [P(A0, 0), P(D0, 0), P(D1, 0), P(A1, 0)]
            B.quad_uv(suelo[0], Q, [(q[0], q[2]) for q in Q], suelo[1], 'lm')
            C.col_quad(B, Q, 'tile')
        else:
            B.quad_uv('mp_terrazo', [P(A, alf), P(D, alf), P(D1, alf), P(A1, alf)], [(0, 0), (W, 0), (W, fondo), (0, fondo)], (1.5, 1.5, 1.5, 1), 'vc')
            C.col_quad(B, [P(A, alf), P(D, alf), P(D1, alf), P(A1, alf)], 'tile')
        if not paso:                                                               # la luna para las balas en su sitio, no en el forro
            C.col_quad(B, [P(D, alf), P(A, alf), P(A, alf + al), P(D, alf + al)], 'glass')

    def zocalillo(self, alto=.08, mat='mp_terrazo', col=(.7, .62, .55, 1)):
        for (f, W), H in zip(self.caras, self.hue.values()):
            for a, e, v, w in corta((0, W), (0, alto), H):
                cj(self.B, f, a, e, v, w, 0, .014, col, 'ft', mat)

    def pared(self, x, z):
        """(marco, u) de la pared más cercana a (x, z); v sobre el piso."""
        mejor = None
        for f, W in self.caras:
            u = (x - f.O[0]) * f.U[0] + (z - f.O[2]) * f.U[2]
            d = abs((x - f.O[0]) * f.W[0] + (z - f.O[2]) * f.W[2]) + max(0, -u, u - W) * 2
            if mejor is None or d < mejor[0]:
                mejor = (d, f, min(W, max(0, u)))
        return mejor[1], mejor[2]


def _ss(a, e, x):
    t = min(1.0, max(0.0, (x - a) / (e - a)))
    return t * t * (3 - 2 * t)


def _pliegue(x, f, k=1.0):
    """Pliegues de tela a lo largo de x (m): crestas estrechas y valles anchos, nunca dos iguales. De −1 (valle) a 1 (cresta)."""
    a = x * 23.0 / k + f + 1.6 * math.sin(x * 4.1 + f * 1.7)
    q = .62 * (1 - 2 * abs(math.sin(a / 2)) ** .75) + .38 * math.sin(x * 9.3 / k + f * 2.3)
    return max(-1.0, min(1.0, q))


def sabana(B, fr, W, D, alto, bajo=.06, clave=0, col='#d9d5c9', nu=9, nw=6, faldon=True, arruga=1.0):
    """Sábana echada sobre un mueble de W × D: alto = función (u, w) → metros, o un número. Por arriba, arrugas finas que tiran de los cantos; por los lados cae
    a pliegues estrechos que se abren hacia abajo y se doblan en el suelo. El fondo de cada pliegue va más oscuro. nu, nw: el mínimo de cuadros."""
    r = b.azar('sabana', clave)
    f = [r.uniform(0, 6.3) for _ in range(6)]
    h = alto if callable(alto) else (lambda u, w: alto)
    nu, nw = max(nu, int(W / .062 + .5)), max(nw, int(D / .062 + .5))
    U = [-W / 2 + W * i / nu for i in range(nu + 1)]
    Z = [-D / 2 + D * j / nw for j in range(nw + 1)]

    def ar(u, w):
        """(altura, hondura) de las arrugas de encima: dos familias cruzadas, la que tira de los cantos y la que dejó el doblado."""
        a, e = f[0] * .2 + .5, 1 - .6 * math.exp(-(min(W / 2 - abs(u), D / 2 - abs(w)) / .10) ** 2)
        p = _pliegue(u * math.cos(a) + w * math.sin(a) + .05 * math.sin(6 * w + f[1]), f[2], 1.7)
        q = _pliegue(w * math.cos(a) - u * math.sin(a) + .06 * math.sin(5 * u + f[3]), f[4], 2.3)
        m = .5 + .5 * math.sin(3.1 * u + f[5]) * math.sin(3.7 * w + f[1])       # a ratos lisa, a ratos arrugada
        v = (.60 * p + .40 * q) * (.35 + .65 * m) * e
        doblez = min(abs((u + W * .5) % .62 - .31), abs((w + D * .5) % .58 - .29))      # las marcas de haber estado doblada en el armario
        return arruga * (.011 * v + .004 * math.exp(-(doblez / .012) ** 2)), v
    pts, uv, osc = [], [], []
    for w in Z:
        for u in U:
            a, v = ar(u, w)
            pts.append(fr.p(u, h(u, w) + .022 + a, w))
            uv.append((u, w))
            osc.append(1 - .20 * max(0.0, -v))
    idx = lambda i, j: j * (nu + 1) + i  # noqa: E731
    car = [(idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j), idx(i, j)) for j in range(nw) for i in range(nu)]
    per = [(i, nw) for i in range(nu)] + [(nu, j) for j in range(nw, 0, -1)] + [(i, 0) for i in range(nu, 0, -1)] + [(0, j) for j in range(nw)]
    ant = [idx(*p) for p in per]
    m, s = len(per), 0.0
    S = [0.0]
    for p, q in zip(per, per[1:] + per[:1]):
        s += math.hypot(U[p[0]] - U[q[0]], Z[p[1]] - Z[q[1]])
        S.append(s)
    for t in (.07, .22, .45, .72, .93, 1.0):
        fila = []
        for k, (i, j) in enumerate(per):
            u, w = U[i], Z[j]
            nx, nz = (1 if i == nu else -1 if i == 0 else 0), (1 if j == nw else -1 if j == 0 else 0)
            L = math.hypot(nx, nz)
            pl = _pliegue(S[k] + .025 * t * math.sin(S[k] * 3 + f[5]), f[0], 1.15) * (.60 + .40 * math.sin(S[k] * 2.1 + f[3]))      # de arriba abajo, el mismo pliegue, que se abre
            sal = .014 + .030 * t + arruga * .034 * pl * t ** .7 + (.030 * (.5 + .5 * math.sin(S[k] * 5 + f[4])) if t == 1 else 0)       # en el suelo, la tela sobrante se dobla hacia fuera
            sal += .05 * t if nx and nz else 0
            top = h(u, w) + .022
            y = top + (bajo - top) * t + (.022 * math.sin(S[k] * 2.3 + f[2]) * t if bajo > .03 else 0)
            fila.append(len(pts))
            pts.append(fr.p(u + nx / L * sal, max(.012, y), w + nz / L * sal))
            uv.append((S[k], 1.5 + t * max(.3, top - bajo)))
            osc.append((1 - .34 * max(0.0, -pl) * min(1, t * 2.5)) * (1 - .10 * t))
        car += [(fila[k], fila[(k + 1) % m], ant[(k + 1) % m], ant[k]) for k in range(m)]
        ant = fila
        if not faldon:
            break
    c = J.tinta('mp_lona', col, r.uniform(.94, 1.03), 0.0)
    B_ = B.bucket('mp_lona', 'vc', b.geo.cell_of(*(sum(p[j] for p in pts) / len(pts) for j in (0, 2))))
    i0 = len(B_.col)
    J._malla(B, 'mp_lona', pts, car, uv, c)
    B_.col[i0:] = [v for q in car for k in q for v in (c[0] * osc[k], c[1] * osc[k], c[2] * osc[k] ** 1.05, c[3])]


def carton(B, fr, u0, u1, v0, v1, w0, w1, r, cinta=True):
    """Caja de cartón cerrada con cinta: celda de cartón del atlas de género, una por cara, con su tono."""
    k = r.uniform(.86, 1.05)
    t = (k, k * r.uniform(.96, 1.0), k * r.uniform(.90, 1.0))
    U, H, D = u1 - u0, v1 - v0, w1 - w0
    um, wm = (u0 + u1) / 2, (w0 + w1) / 2
    c = fr.sub(um, v0, wm)
    for f, L, d in ((Frame(c.p(0, 0, D / 2), c.U, c.V, c.W), U, 0), (Frame(c.p(0, 0, -D / 2), tuple(-q for q in c.U), c.V, tuple(-q for q in c.W)), U, 0),
                    (Frame(c.p(U / 2, 0, 0), tuple(-q for q in c.W), c.V, c.U), D, 1), (Frame(c.p(-U / 2, 0, 0), c.W, c.V, tuple(-q for q in c.U)), D, 1)):
        x = r.uniform(0, .3)
        K.genero(B, 'carto', f, 0, H / 2, 0, L, H, .85, tuple(q * (.93 if d else 1) for q in t), parte=(x, r.uniform(0, .3), x + .6, 1))
        if cinta and d:
            B.box_frame('flat', f, -.028, .028, H - .07, H, 0, .0035, K.liso('#b79a66', .35), 'vc', 'f')
    top = Frame(c.p(0, H, 0), c.U, tuple(-q for q in c.W), c.V)
    K.genero(B, 'carto', top, 0, 0, 0, U, D, .85, t, parte=(.1, .1, .8, .9))
    if cinta:
        B.box_frame('flat', top, -U / 2, U / 2, -.028, .028, 0, .0035, K.liso('#b79a66', .35), 'vc', 'f')
        B.box_frame('flat', top, -U / 2 + .01, U / 2 - .01, -.0015, .0015, .0035, .0042, K.liso('#6b5636', .8), 'vc', 'f')


def botella(B, p, r, clase=None):
    c, h, R = clase or r.choice((((.020, .060, .022, .10), .30, .036), ((.10, .045, .012, .10), .29, .038), ((.55, .58, .56, .08), .31, .037), ((.16, .020, .012, .12), .28, .040), ((.45, .33, .10, .10), .27, .042)))
    B.cylinder('flat', p, R, h * .62, 7, c, 'vc', (False, False))
    B.cylinder('flat', (p[0], p[1] + h * .62, p[2]), R, h * .16, 7, c, 'vc', (False, False), radius_top=.013)
    B.cylinder('flat', (p[0], p[1] + h * .78, p[2]), .013, h * .22, 6, r.choice(((.6, .1, .08, .4), (.05, .05, .05, .4), (.65, .5, .2, .3), c)), 'vc', (False, True))
    B.cylinder('flat', (p[0], p[1] + h * .16, p[2]), R + .004, h * .30, 7, r.choice(((.75, .72, .62, .7), (.55, .12, .08, .7), (.12, .16, .28, .7), (.68, .55, .25, .7))), 'vc', (False, False))


def cuadro(B, f, u, v, a, h, cel, marco='#4a3526', atlas='genero', parte=(0, 0, 1, 1)):
    """Lámina enmarcada con una celda de los atlas de la costa."""
    c = K.liso(marco, .5)
    for p in ((u - a / 2, u + a / 2, v - h / 2, v - h / 2 + .03), (u - a / 2, u + a / 2, v + h / 2 - .03, v + h / 2), (u - a / 2, u - a / 2 + .03, v - h / 2, v + h / 2), (u + a / 2 - .03, u + a / 2, v - h / 2, v + h / 2)):
        cj(B, f, *p, 0, .025, c, 'frltb')
    if atlas == 'genero':
        K.genero(B, cel, f, u, v, .012, a - .05, h - .05, .5, parte=parte)
    else:
        K.rotulo(B, cel, f, u, v, .012, a - .05, h - .05, dorso=False)


def tubo_luz(B, ctx, x, y, z, eje=(1, 0), largo=1.25, on=True, lumenes=3200, K_=4300):
    """Regleta de fluorescente colgada del techo, encendida o apagada, con su luz horneada."""
    a = math.atan2(-eje[1], eje[0])
    f = Frame((x, y, z), (math.cos(a), 0, -math.sin(a)), (0, 1, 0), (math.sin(a), 0, math.cos(a)))
    cj(B, f, -largo / 2, largo / 2, -.055, 0, -.055, .055, K.liso('#cfcdc4', .5), 'frlkb')
    B.tube('emit' if on else 'flat', [f.p(-largo / 2 + .04, -.085, 0), f.p(largo / 2 - .04, -.085, 0)], .016, 8, (.90, .97, 1.0, .55) if on else (.72, .74, .74, .2), 'nb' if on else 'vc')
    for u in (-largo / 2 + .03, largo / 2 - .03):
        cj(B, f, u - .015, u + .015, -.11, -.055, -.022, .022, K.liso('#e4e2da', .5), 'frlkb')
    if on:
        F.interior(ctx, (x, y - .25, z), 'local', lumenes, K_)


def falso_techo(B, ctx, ring, yt, a, h, r, falta=None, luces=(), encendidas=(), lum=2600):
    """Techo de placas sobre perfil en T, recortado a la planta (convexa). falta(x, z) → la placa no está; luces: pantallas empotradas, encendidas o no."""
    x0, z0 = min(p[0] for p in ring), min(p[1] for p in ring)
    nx, nz = int((max(p[0] for p in ring) - x0) / a) + 1, int((max(p[1] for p in ring) - z0) / h) + 1
    R = ring if b.area(ring) > 0 else ring[::-1]

    def corta_(Q):
        for p, q in zip(R, R[1:] + R[:1]):
            Q = J._recorta(Q, lambda c: (q[0] - p[0]) * (c[1] - p[1]) - (q[1] - p[1]) * (c[0] - p[0])) if Q else Q
        return Q
    if not corta_([(sum(p[0] for p in R) / len(R) + d[0], sum(p[1] for p in R) / len(R) + d[1]) for d in ((0, 0), (.1, 0), (.1, .1))]):
        R = R[::-1]
    dentro = lambda x, z: bool(corta_([(x - .01, z - .01), (x + .01, z - .01), (x + .01, z + .01)]))  # noqa: E731
    per = K.liso('#dddcd4', .5)
    for i in range(nx + 1):
        for j in range(nz):
            x, za = x0 + i * a, z0 + j * h
            if dentro(x + .01, za + h / 2) or dentro(x - .01, za + h / 2):
                cj(B, Frame((x, yt, za), (0, 0, 1), (0, 1, 0), (-1, 0, 0)), 0, h, 0, .012, -.012, .012, per, 'b')
    for j in range(nz + 1):
        for i in range(nx):
            xa, z = x0 + i * a, z0 + j * h
            if dentro(xa + a / 2, z + .01) or dentro(xa + a / 2, z - .01):
                cj(B, Frame((xa, yt, z), (1, 0, 0), (0, 1, 0), (0, 0, 1)), 0, a, 0, .012, -.012, .012, per, 'b')
    L = {(int((x - x0) / a), int((z - z0) / h)): any(math.dist((x, z), q) < .01 for q in encendidas) for x, z in luces}
    for i in range(nx):
        for j in range(nz):
            x, z = x0 + i * a, z0 + j * h
            # placas a hueso y en el mapa de luz: todas juntas son una sola isla. Con luz por esquina, cada placa llevaba su ruido y el techo salía a manchas
            xe, ze = x0 + (i + 1) * a, z0 + (j + 1) * h
            Q = corta_([(x, z), (xe, z), (xe, ze), (x, ze)])
            if len(Q) < 3:
                continue
            if (i, j) in L and len(Q) == 4:
                on = L[(i, j)]
                B.poly('emit' if on else 'flat', [(p[0], yt + .008, p[1]) for p in Q], (.9, .96, 1, .45) if on else (.60, .61, .60, .25), 'nb' if on else 'lm')
                if on:
                    F.interior(ctx, (x + a / 2, yt - .15, z + h / 2), 'local', lum, 4300)
                continue
            if falta and falta(x + a / 2, z + h / 2):
                continue
            mancha = r.random() < .035
            k = r.uniform(.93, 1.0)
            B.poly('flat', [(p[0], yt + .008, p[1]) for p in Q], (.74 * k, .73 * k, .69 * k, .92) if not mancha else (.69, .645, .56, .92), 'lm')
            if mancha:
                cx, cz = sum(p[0] for p in Q) / len(Q), sum(p[1] for p in Q) / len(Q)
                if len(Q) == 4:
                    K.calca(B, 'taca', Frame((cx, yt + .006, cz), (1, 0, 0), (0, 0, 1), (0, -1, 0)), 0, 0, 0, .46, .46, .55)
    b.col_tris(B, [(p[0], yt, p[1]) for p in R], [(0, k, k + 1) for k in range(1, len(R) - 1)], 'plaster')


# ------------------------------------------------------------------------------------------------ el bar
def bar(B, ctx):
    y, H, r = N.Y_BAR, 2.9, b.azar('int_bar')
    az, rev = J.tinta('mp_azulejo', '#a9c6c0'), lisa('#e3d9bf')
    S = Sala(B, ctx, 'bar', y, H, [(-.02, 1.30, 'mp_azulejo', az), (1.30, H, 'mp_lisa', rev)], ('mp_terrazo', (.98, .95, .90, 1)), ('mp_lisa', lisa('#ebe5d3')),
             cercos=[(-9.4, -37.2, 2.02, .62, .46), (-9.55, -46.2, 1.95, .50, .68), (10.1, -33.37, 2.0, .44, .60), (13.85, -41.1, 1.95, .52, .40), (-2.0, -33.37, 2.05, .70, .50)])
    for (f, W), Hs in zip(S.caras, S.hue.values()):                                # listelo del alicatado y escocia
        for a, e, v, w in corta((0, W), (1.28, 1.34), Hs):
            cj(B, f, a, e, v, w, 0, .016, J.tinta('mp_azulejo', '#4f8a83'), 'ftb', 'mp_azulejo')
        V.moldura(B, f, 0, W, H, [(-.09, 0), (-.085, .03), (-.03, .07), (0, .08)], K.enf('#efeadd'), k0=0.0, k1=0.0)
    S.zocalillo(.09, 'mp_terrazo', (.55, .50, .45, 1))
    # tabique entre salas con su paso de 2,5 m y los dos forros
    g, x = .20, 2.5
    z0, z1, p0, p1 = -47.35, -34.35, -42.35, -39.85
    for a, e in ((z0, p0), (p1, z1)):
        fr = Frame((x, y, a), (0, 0, 1), (0, 1, 0), (-1, 0, 0))
        L = e - a
        for s, f in ((1, fr), (-1, C.reves(fr, L, 0))):
            q = f.sub(0, 0, g / 2)
            cj(B, q, 0, L, 0, 1.30, -.001, 0, az, 'f', 'mp_azulejo', 'lm')
            cj(B, q, 0, L, 1.30, H, -.001, 0, rev, 'f', 'mp_lisa', 'lm')
            cj(B, q, 0, L, 1.28, 1.34, 0, .016, J.tinta('mp_azulejo', '#4f8a83'), 'ftb', 'mp_azulejo')
            cj(B, q, 0, L, 0, .09, 0, .014, (.55, .50, .45, 1), 'ft', 'mp_terrazo')
        bulto(B, ctx, fr, 0, L, -.05, H, -g / 2, g / 2, 'plaster')
        cj(B, fr, 0, L, 0, H, -g / 2, g / 2, rev, 'l' if a == z0 else 'r', 'mp_lisa')
        cj(B, fr, 0, L, 0, H, -g / 2, g / 2, rev, 'r' if a == z0 else 'l', 'mp_lisa')
    fr = Frame((x, y, p0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))
    cj(B, fr, 0, p1 - p0, 2.35, H, -g / 2, g / 2, rev, 'fkb', 'mp_lisa', 'lm')
    bulto(B, ctx, fr, 0, p1 - p0, 2.35, H, -g / 2, g / 2, 'plaster')
    for a, e, v0, v1 in ((-.02, .09, 0, 2.35), (p1 - p0 - .09, p1 - p0 + .02, 0, 2.35), (-.02, p1 - p0 + .02, 2.26, 2.40)):
        cj(B, fr, a, e, v0, v1, -g / 2 - .025, g / 2 + .025, MADERA, 'fkrlbt', 'mp_madera')
    # vigas del comedor
    for i in range(6):
        z = -46.2 + i * 2.35
        f = suelto(-3.45, z, y)
        cj(B, f, -6.0, 5.85, H - .20, H, -.08, .08, MADERA, 'fkb', 'mp_madera', 'lm')
    # ---- mostrador de 6 × 0,8 × 1,1
    f = suelto(8.5, -44.5, y)
    cj(B, f, -2.96, 2.96, .12, 1.04, -.28, .30, J.tinta('mp_azulejo', '#5f9a92'), 'frl', 'mp_azulejo', 'lm')
    cj(B, f, -2.92, 2.92, 0, .12, -.28, .24, NEGRO, 'frl')
    cj(B, f, -3.0, 3.0, 1.04, 1.10, -.38, .42, (1.35, 1.28, 1.18, 1), 'frlktb', 'mp_terrazo', 'lm')
    cj(B, f, -2.96, 2.96, .97, 1.04, .30, .335, MADERA, 'ftb', 'mp_madera')
    B.tube('steel', [f.p(-2.9, .22, .42), f.p(2.9, .22, .42)], .019, 8, CROMO)
    for i in range(6):
        u = -2.8 + 5.6 * i / 5
        B.tube('steel', [f.p(u, .22, .42), f.p(u, .22, .30)], .012, 6, CROMO)
    cj(B, f, -2.96, 2.96, .0, 1.0, -.30, -.28, ACERO, 'k', 'steel', 'lm')
    for i in range(6):                                                           # puertas de las cámaras, por el lado del camarero
        a = -2.85 + i * .95
        cj(B, f, a, a + .90, .14, .94, -.325, -.30, (.58, .58, .59, .30), 'krltb', 'steel')
        cj(B, f, a + .10, a + .80, .84, .87, -.345, -.325, CROMO, 'krltb', 'steel')
    bulto(B, ctx, f, -3.0, 3.0, 0, 1.10, -.38, .42, 'tile', 'fk')
    PR.espresso_machine(B, f.p(1.75, 1.10, -.05), math.pi, r)
    for a, e, v0, v1, w1, c in ((1.40, 2.10, 1.22, 1.45, .212, (.42, .035, .03, .22)), (1.40, 2.10, 1.325, 1.345, .215, CROMO)):     # su trasera, la que ve el cliente
        cj(B, f, a, e, v0, v1, .20, w1, c, 'frltb', 'steel' if c is CROMO else 'flat')
    for i in range(7):
        cj(B, f, 1.45 + .09 * i, 1.51 + .09 * i, 1.165, 1.195, .2005, .202, NEGRO, 'f')
    PR.coffee_grinder(B, f.p(1.12, 1.10, -.10), math.pi, r)
    PR.beer_tower(B, f.p(-.15, 1.10, .05), math.pi, r, taps=3)
    PR.cash_register(B, f.p(-2.35, 1.10, -.05), math.pi, r)
    for i in range(5):
        PR.cup_on_saucer(B, f.p(2.45 + .15 * (i % 2), 1.10, -.22 + .11 * i), r, False)
    q = f.sub(-1.25, 1.10, .0)                                                   # vitrina de tapas, vacía
    cj(B, q, -.62, .62, 0, .05, -.18, .20, ACERO, 'frltk', 'steel')
    for v, w0, w1 in ((.05, .195, .20), (.05, -.18, -.175)):
        B.quad_uv('shopglass', [q.p(-.6, v, w1), q.p(.6, v, w1), q.p(.6, .33, w1), q.p(-.6, .33, w1)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .15), 'nb')
        del w0
    cj(B, q, -.62, .62, .33, .345, -.19, .21, K.liso('#cfd6d6', .1), 'frltkb')
    for u in (-.61, .61):
        cj(B, q, u - .01, u + .01, .05, .33, -.19, .21, K.liso('#b9bcbd', .3), 'rlf')
    for i in range(4):
        cj(B, q, -.55 + i * .29, -.55 + i * .29 + .25, .05, .085, -.13, .15, CROMO, 'frltk', 'steel')
    for u in (-2.85, .55, 2.75):                                                 # taburetes subidos del revés
        _taburete(B, f.p(u, 1.10, .12), r.uniform(0, 1.5))
    for u in (.35, -2.0):                                                        # servilleteros
        cj(B, f, u - .05, u + .05, 1.10, 1.20, .22, .30, CROMO, 'frltk', 'steel')
    # ---- trasbarra
    f, u = S.pared(10.3, -47.7)
    a, e = u - 2.75, u + 2.75
    cj(B, f, a, e, .10, .88, .02, .56, (.60, .60, .61, .32), 'frl', 'steel', 'lm')
    cj(B, f, a + .03, e - .03, 0, .10, .02, .50, NEGRO, 'f')
    cj(B, f, a - .02, e + .02, .88, .92, 0, .60, ACERO, 'frltb', 'steel', 'lm')
    for i in range(6):
        u0 = a + (e - a) * i / 6
        cj(B, f, u0 + .02, u0 + (e - a) / 6 - .02, .14, .84, .56, .58, (.64, .64, .65, .28), 'frltb', 'steel')
        cj(B, f, u0 + .10, u0 + .70, .77, .80, .58, .60, CROMO, 'frltb', 'steel')
    cj(B, f, a + .5, a + 1.05, .921, .925, .12, .50, (.16, .16, .17, .4), 't')         # fregadero y su grifo
    B.tube('steel', [f.p(a + .78, .92, .08), f.p(a + .78, 1.20, .08), f.p(a + .78, 1.24, .18), f.p(a + .78, 1.17, .24)], .012, 8, CROMO)
    bulto(B, ctx, f, a - .02, e + .02, 0, .92, 0, .60, 'metal', 'f')
    cj(B, f, a, e, 1.34, 2.30, 0, .012, (.38, .44, .45, .06), 'f')                 # espejo viejo detrás de las botellas
    for v in (1.38, 1.72, 2.06):
        cj(B, f, a, e, v, v + .025, 0, .24, MADERA, 'ftbrl', 'mp_madera')
        x_ = a + .08
        while x_ < e - .08:
            if r.random() < (.82 if v < 2 else .55):
                botella(B, f.p(x_, v + .025, .09 + r.uniform(-.02, .03)), r)
            x_ += r.uniform(.088, .15)
    for u0 in (a - .03, (a + e) / 2 - .015, e):
        cj(B, f, u0, u0 + .03, 1.34, 2.36, 0, .25, MADERA, 'frl', 'mp_madera')
    cj(B, f, a - .06, e + .06, 2.36, 2.43, 0, .30, MADERA, 'frltb', 'mp_madera')
    m = (a + e) / 2                                                              # tablilla de pie en el canto del estante: pintado en la pared, el estante tapaba media palabra
    cj(B, f, m - .34, m + .34, 2.43, 2.605, .262, .284, (.40, .31, .25, 1), 'frltkb', 'mp_madera')
    V.letras(B, 'BAR', f.sub(m - .135, 2.455, .284), .125, color='#eadfc4', w=.003, res=8)
    # cámara de botellas de pie junto a la puerta del este
    f, u = S.pared(13.9, -45.6)
    _nevera(B, ctx, f, u, r)
    f, u = S.pared(13.8, -39.9)
    cuadro(B, f, u, 1.95, .55, .78, 'menu', atlas='rotulo')
    # tragaperras genérica y arcón de helados
    f, u = S.pared(12.3, -35.0)
    _tragaperras(B, ctx, f, u + .55)
    cuadro(B, f, u - .75, 1.95, .8, .56, 'postals')
    f, u = S.pared(4.4, -33.5)
    _arcon(B, ctx, f, u)
    f, u = S.pared(9.0, -33.5)
    _banco(B, ctx, f, u - 1.35, u + 1.35)
    cuadro(B, f, u - .6, 1.95, .5, .5, 'imants')
    cuadro(B, f, u + .3, 1.92, .46, .62, 'revistes')
    # ---- mostrador bajo de la ventana, que separa las dos salas junto al muro sur
    f = suelto(1.55, -33.85, y)
    cj(B, f, -1.75, 1.85, 0, .96, -.45, .44, K.liso('#6f9690', .5), 'rl')
    _friso(B, C.reves(f, 0, -.45), -1.85, 1.75, 0, .96, 0)
    cj(B, f, -1.80, 1.90, .96, 1.0, -.52, .46, (1.4, 1.36, 1.3, 1), 'krltb', 'mp_terrazo', 'lm')
    bulto(B, ctx, f, -1.80, 1.90, 0, 1.0, -.52, .48, 'wood', 'k')
    # cortavientos de las dos puertas del sur
    for xa, xb in ((-4.62, -2.38), (5.38, 7.62)):
        for x_ in (xa, xb):
            f = Frame((x_, y, -33.40), (0, 0, -1), (0, 1, 0), (1, 0, 0))
            _mampara(B, ctx, f, .92)
    # ---- comedor
    f, u = S.pared(-7.0, -33.5)
    _banco(B, ctx, f, u - 2.2, u + 2.2)
    cuadro(B, f, u + 1.5, 2.0, .9, .34, 'surf_0')
    f, u = S.pared(-1.35, -33.5)
    _banco(B, ctx, f, u - .85, u + .85)
    f, u = S.pared(-9.4, -41.0)
    for du, c, a, h in ((-4.2, 'postals', .9, .62), (-1.5, 'pareo_1', .7, .95), (2.6, 'imants', .6, .6), (4.6, 'palla', .7, .5)):
        cuadro(B, f, u + du, 2.0, a, h, c)
    cj(B, f, u - 3.6, u + 3.4, .42, .47, 0, .46, MADERA, 'frltb', 'mp_madera')          # banco corrido de obra con respaldo
    cj(B, f, u - 3.6, u + 3.4, 0, .42, 0, .40, J.tinta('mp_azulejo', '#5f9a92'), 'frl', 'mp_azulejo', 'lm')
    cj(B, f, u - 3.6, u + 3.4, .62, .98, .016, .05, MADERA, 'frltb', 'mp_madera')
    bulto(B, ctx, f, u - 3.6, u + 3.4, 0, .47, 0, .46, 'wood')
    # servicios: dos puertas cerradas en el muro del norte y el pasillo de la cocina
    f, u = S.pared(-5.5, -47.0)
    for du, t in ((-1.6, '#5a918a'), (-.2, '#5a918a'), (2.9, '#b9b6ad')):
        _hoja(B, f, u + du, .82, 2.05, t, S)
    for du, t in ((-1.19, 'WC'), (.21, 'WC')):
        V.letras(B, t, f.sub(u + du - .11, 1.58, .05), .11, color='#e9e4d6', w=.004, res=6)
    cuadro(B, f, u + 4.9, 1.9, .55, .8, 'pissarra', atlas='rotulo')
    V_ = f.sub(u + 1.9, 2.42, 0)                                                  # televisor plano, apagado
    cj(B, V_, -.48, .48, -.28, .28, .06, .10, K.liso('#121316', .2), 'frltb')
    cj(B, V_, -.45, .45, -.25, .25, .10, .102, (.010, .011, .014, .05), 'f')
    cj(B, V_, -.06, .06, -.06, .06, 0, .06, NEGRO, 'rltb')
    # mesa grande con sillas encima (la del trazado) y la pila de cajas y mesas plegadas
    f = suelto(-4.0, -37.5, y)
    cj(B, f, -.80, .80, .74, .78, -.50, .50, CLARA, 'frltkb', 'mp_madera')
    for u0 in (-.72, .72):
        for w0 in (-.42, .42):
            cj(B, f, u0 - .03, u0 + .03, 0, .74, w0 - .03, w0 + .03, MADERA, 'frlk', 'mp_madera')
    cj(B, f, -.72, .72, .64, .74, -.44, .44, MADERA, 'frlk', 'mp_madera')
    bulto(B, ctx, f, -.80, .80, 0, .80, -.50, .50, 'wood', 'fk')
    carton(B, f, -.66, -.24, .78, 1.06, -.30, .06, r)                               # encima: vasos en su caja, un cubo de cubiertos y manteles doblados
    for k in range(6):
        cj(B, f, .18, .62, .78 + .012 * k, .79 + .012 * k, -.18, .16, K.liso(('#c9d2cf', '#dcd8cc')[k % 2], .9), 'frltk')
    for k in range(9):
        B.cylinder('flat', f.p(-.08 + .075 * (k % 3), .78, .12 + .075 * (k // 3)), .026, .11, 8, (.62, .68, .68, .08), 'vc', (False, False), radius_top=.032)
    for u0, w0, a in ((-1.15, .05, 1.5), (.2, .85, math.pi)):
        q = f.p(u0, 0, w0)
        ctx.prop('chair_folding_01', q[0], q[2], a, y=y)
    _pila(B, ctx, suelto(-5.0, -43.0, y, math.pi / 2), r)
    # mesas del comedor recogidas contra el tabique, con sus sillas vueltas encima
    M = [(1.75, -46.2, 0), (1.75, -44.9, .03), (1.75, -37.9, 0), (1.75, -36.4, -.03), (-8.45, -45.9, 0), (-.1, -46.55, 1.57),
         (-8.35, -43.3, 1.57), (-8.35, -41.6, 1.6), (-8.35, -39.9, 1.55), (-8.35, -38.2, 1.57), (-8.3, -34.55, 0), (-6.7, -34.55, .02), (-5.4, -34.6, 0), (-1.25, -34.6, 0)]
    for k, (x_, z_, a) in enumerate(M):                                           # en unas la silla de encima; en otras, servilletero y cenicero
        ctx.prop('mp_mesa_terraza', x_, z_, a, y=y)
        if k not in (7, 10, 12):
            _silla_boca_abajo(ctx, x_, z_, y, a + r.choice((0, math.pi)), r)
        else:
            f = suelto(x_, z_, y + .742, a)
            cj(B, f, -.05, .05, 0, .10, -.04, .04, CROMO, 'frltk', 'steel')
            B.cylinder('flat', f.p(.18, 0, .1), .055, .03, 12, (.16, .05, .03, .15), 'vc', (False, True), radius_top=.06)
    for x_, z_, a in ((3.15, -37.9, 1.57), (3.15, -36.3, 1.6), (12.85, -37.5, .05), (12.9, -40.35, .1), (9.0, -34.5, 0.0)):
        ctx.prop('mp_mesa_terraza', x_, z_, a, y=y)
    ctx.prop('mp_silla_terraza', 12.15, -40.2, -1.3, y=y)
    for x_, z_, a in ((3.15, -37.9, 0), (3.15, -36.3, math.pi), (12.85, -37.5, .1)):
        _silla_boca_abajo(ctx, x_, z_, y, a, r)
    for i in range(4):
        ctx.prop('mp_silla_terraza', 3.1 + .035 * i, -35.1, math.pi / 2, y=y, dy=.085 * i)
    _futbolin(B, ctx, suelto(8.9, -38.6, y, .06), r)
    # jamones en su barra, sobre la punta del mostrador, y la diana del tabique
    B.tube('steel', [(5.7, y + 2.44, -44.72), (7.1, y + 2.44, -44.72)], .012, 6, CROMO)
    for x_ in (5.75, 7.05):
        B.tube('steel', [(x_, y + 2.44, -44.72), (x_, y + 2.62, -44.72)], .008, 5, CROMO)
    for i in range(4):
        _jamon(B, 5.95 + .31 * i, y + 2.43, -44.72, r)
    f = Frame((2.5 + g / 2, y, -44.6), (0, 0, -1), (0, 1, 0), (1, 0, 0))
    cj(B, f, -.42, .42, 1.30, 2.14, 0, .02, K.liso('#2a2522', .9), 'frltb')
    for j, (R, c) in enumerate(((.225, '#16181a'), (.17, '#d9cfae'), (.165, '#16181a'), (.105, '#8a2a22'), (.10, '#d9cfae'), (.02, '#2f6b46'))):
        B.cylinder('flat', f.p(0, 1.72, .02), R, .014 + .0032 * j, 20, K.liso(c, .9), 'vc', (False, True), axis=f.W)
    for k in range(10):
        a = math.pi * (k + .5) / 5
        B.tube('steel', [f.p(.02 * math.cos(a), 1.72 + .02 * math.sin(a), .043), f.p(.17 * math.cos(a), 1.72 + .17 * math.sin(a), .041)], .0016, 3, CROMO)
    # techo: ventiladores, lámparas y plafones; encendidas la luz de la barra y la del comedor
    for x_, z_ in ((-3.4, -38.0), (-3.4, -43.6)):
        _ventilador(B, x_, y + H - .2, z_, r.uniform(0, 1))
    for x_, z_ in ((-7.0, -42.7), (-.9, -40.3), (-6.6, -38.0)):                     # fluorescentes entre viga y viga: la sala del fondo no tiene casi ventanas
        tubo_luz(B, ctx, x_, y + H, z_, (1, 0), 1.25, True, 3000, 4000)
    yt = y + 2.62
    sala = [(2.6, -33.37), (10.65, -33.37), (13.72, -36.6), (13.95, -47.9), (2.6, -47.43)]
    falso_techo(B, ctx, sala, yt, .6, .6, r, lambda x_, z_: (x_ - 11.9) ** 2 + (z_ + 35.9) ** 2 < .25,
                [(x_, z_) for x_ in (4.7, 8.3, 11.9) for z_ in (-46.9, -41.5, -36.7)], [(8.3, -46.9), (11.9, -46.9), (4.7, -41.5)], 1500)
    for i in range(4):
        _lampara(B, ctx, 7.6 + i * 1.1, yt, -44.35, .62, True)
    ctx.prop('extinguisher_01', 2.85, -39.2, math.pi / 2, y=y + .9)
    for x_, z_, c, s in ((-3.5, -34.8, 'taca', 1.0), (6.4, -35.2, 'papers', .8), (8.0, -42.9, 'burilles', .8), (4.0, -43.5, 'taca', .9), (-6.5, -39.4, 'papers', .7)):
        K.calca_suelo(B, c, x_, y, z_, r.uniform(0, 3), .004, s * .7)
    B.wear.append(dict(t='wet', p=(-3.5, -34.2), y=y, r=(.9, .7), yaw=0.0, k=.5, s=91))
    B.wear.append(dict(t='dirt', p=(6.5, -34.4), y=y, r=(1.1, 1.0), yaw=0.0, k=.6, s=92))
    B.probes += [(-4.2, y + 1.55, -40.0), (8.3, y + 1.55, -39.0), (9.5, y + 1.55, -46.0)]


def _jamon(B, x, y, z, r):
    """Jamón curado, colgado de su cuerda: pezuña, caña fina con el corvejón, maza aplanada con la cara del corte y el cacillo de la grasa."""
    k, e = r.uniform(.90, 1.10), r.uniform(.94, 1.05)
    f = suelto(x, z, y, r.uniform(-.5, .5) + (math.pi if r.random() < .4 else 0))
    B.tube('flat', [f.p(0, 0, 0), f.p(0, -.10, 0)], .004, 4, K.liso('#d9cba6', .8))
    # (altura, medio ancho, medio grueso, corrimiento)
    N = [(-.085, .010, .009, .002), (-.10, .019, .015, .001), (-.135, .025, .020, 0), (-.150, .020, .017, 0), (-.20, .019, .017, -.002), (-.255, .027, .022, -.006), (-.285, .030, .024, -.008), (-.33, .029, .025, -.002),
         (-.38, .041, .033, .010), (-.44, .064, .045, .024), (-.50, .088, .056, .038), (-.56, .104, .062, .050), (-.62, .108, .063, .059), (-.67, .098, .057, .064), (-.71, .076, .045, .066), (-.74, .046, .028, .066), (-.755, .016, .010, .066)]
    n, corte = 24, -.030
    V = sorted({round(a + (c - a) * q / 3, 5) for (a, *_), (c, *_) in zip(N, N[1:]) for q in range(4)}, reverse=True)
    R = lambda v, k: float(np.interp(-v, [-q[0] for q in N], [q[k] for q in N]))  # noqa: E731
    P, uv = [], []
    for v in V:
        for i in range(n + 1):
            t = 2 * math.pi * i / n
            P.append(f.p(R(v, 3) + R(v, 1) * e * math.cos(t), v * e, max(R(v, 2) * math.sin(t), corte)))
            uv.append((i * .05, v))
    for c, v0, v1, rug in (('#1c1714', 1, -.150, .55), ('#5f4431', -.150, -.34, .62), ('#553726', -.34, -9, .50)):               # la pezuña, la caña y la corteza, parda y apagada
        F = [(o + n + 2, o + n + 1, o, o + 1) for q in range(len(V) - 1) if v1 - 1e-6 <= (V[q] + V[q + 1]) / 2 < v0 for i in range(n) for o in (q * (n + 1) + i,)]
        s = {a: m for m, a in enumerate(sorted({a for q in F for a in q}))}
        J._malla(B, 'flat', [P[a] for a in s], [tuple(s[a] for a in q) for q in F], [uv[a] for a in s], K.liso(c, rug, k))
    ancho = lambda v: R(v, 1) * e * math.sqrt(max(0, 1 - (corte / max(R(v, 2), 1e-3)) ** 2))  # noqa: E731
    Z = [v for v in V if ancho(v) > .002]                          # la cara del corte: el tocino por el borde y el magro dentro, con su veta
    for c, m, w in (('#a98d62', 0, .0012), ('#63281f', .012, .0022), ('#8a5a45', None, .0030)):
        q = [(R(v, 3) + .25 * ancho(v) * math.sin(v * 9) + s_ * .004, v) for s_ in (-1, 1) for v in Z[3:-4]] if m is None else [(R(v, 3) + s_ * (ancho(v) - m), v) for s_ in (-1, 1) for v in Z if ancho(v) > m + .004]
        h, q = len(q) // 2, [f.p(x_, v * e, corte - w) for x_, v in q]
        F = [(i, i + 1, h + i + 1, h + i) for i in range(h - 1)]
        m, d = b.geo.poly_normal([q[a] for a in F[0]]), [a - o for a, o in zip(f.p(0, 0, -1), f.p(0, 0, 0))]
        J._malla(B, 'flat', q, F if sum(a * o for a, o in zip(m, d)) > 0 else [a[::-1] for a in F], [(0, 0)] * len(q), K.liso(c, .42, k), False)
    B.tube('flat', [f.p(.023 * math.cos(t), -.152 * e, .020 * math.sin(t)) for t in [2 * math.pi * i / 10 for i in range(11)]], .0035, 4, K.liso('#d9cba6', .8))       # la lazada
    B.cylinder('flat', f.p(.064, -.80 * e, 0), .010, .045, 12, K.liso('#e6e3d8', .4), 'vc', (True, False), radius_top=.038)


def _futbolin(B, ctx, f, r):
    """Futbolín de madera con barras de acero: 1,5 × 0,8 m, patas torneadas, marcador y dos equipos sin escudo."""
    W, D, v0, v1 = 1.46, .78, .62, .90
    m, c = (.95, .72, .55, 1), (1.3, 1.05, .82, 1)
    for a, e, p, q in ((-W / 2, W / 2, D / 2 - .035, D / 2), (-W / 2, W / 2, -D / 2, -D / 2 + .035), (-W / 2, -W / 2 + .04, -D / 2 + .035, D / 2 - .035), (W / 2 - .04, W / 2, -D / 2 + .035, D / 2 - .035)):
        cj(B, f, a, e, v0, v1, p, q, m, 'fkrltb', 'mp_madera')
        cj(B, f, a - .015, e + .015, v1, v1 + .02, p - .012, q + .012, c, 'fkrltb', 'mp_madera')
    cj(B, f, -W / 2 + .04, W / 2 - .04, .74, .75, -D / 2 + .035, D / 2 - .035, K.liso('#3c6b4a', .6), 't')
    cj(B, f, -W / 2 + .02, W / 2 - .02, v0, v0 + .01, -D / 2 + .02, D / 2 - .02, m, 'b', 'mp_madera')
    bl = K.liso('#dcd9cc', .5)
    cj(B, f, -.004, .004, .75, .752, -D / 2 + .035, D / 2 - .035, bl, 't')
    for s in (-1, 1):
        cj(B, f, s * .55 - .004, s * .55 + .004, .75, .752, -.2, .2, bl, 't')
        cj(B, f, s * (W / 2 - .041) - .001, s * (W / 2 - .041) + .001, .75, .84, -.11, .11, NEGRO, 'rl')
        for w in (-1, 1):
            p = f.p(s * (W / 2 - .09), 0, w * (D / 2 - .09))
            B.cylinder('mp_madera', p, .035, v0, 8, m, 'vc', (False, False), radius_top=.052)
    for k in range(8):
        u = -W / 2 + .13 + (W - .26) * k / 7
        eq, s = k in (0, 1, 3, 5), 1 if k in (0, 1, 3, 5) else -1
        n, z = ((1, 2, 3, 3, 3, 3, 2, 1)[k], r.uniform(-.06, .06))
        B.tube('steel', [f.p(u, .85, -s * (D / 2 + .10) + z), f.p(u, .85, s * (D / 2 + .20) + z)], .008, 6, CROMO)
        B.tube('flat', [f.p(u, .85, s * (D / 2 + .19) + z), f.p(u, .85, s * (D / 2 + .31) + z)], .017, 7, K.liso('#1c1c1d', .5))
        a = r.uniform(-.5, .5)
        col = K.liso('#8a2a22' if eq else '#2f4f78', .5)
        for i in range(n):
            w = ((i + .5) / n - .5) * .60 + z
            g = Frame(f.p(u, .85, w), *(lambda C_, S_: (tuple(f.U[q] * C_ + f.V[q] * S_ for q in range(3)), tuple(f.V[q] * C_ - f.U[q] * S_ for q in range(3))))(math.cos(a), math.sin(a)), f.W)
            cj(B, g, -.016, .016, -.085, .03, -.018, .018, col, 'fkrlb')
            cj(B, g, -.013, .013, .03, .062, -.013, .013, K.liso('#c99a74', .5), 'fkrlt')
    bulto(B, ctx, f, -W / 2, W / 2, 0, v1 + .02, -D / 2, D / 2, 'wood', 'fkrl')


def _lamas(B, f, u0, u1, v0, v1, r, col='#dcd7c9'):
    """Panel de lamas de tienda: tableros con su ranura oscura para colgar ganchos."""
    cj(B, f, u0, u1, v0, v1, 0, .004, (.05, .047, .043, .9), 'frltb')
    n = int((v1 - v0) / .10)
    for i in range(n):
        v = v0 + (v1 - v0) * i / n
        cj(B, f, u0, u1, v, v + .088, .004, .020, K.liso(col, .42, r.uniform(.94, 1.0)), 'frltb')


def _silla_boca_abajo(ctx, x, z, y, a, r):
    """Silla de terraza del revés sobre una mesa: el asiento apoya en el tablero y el respaldo cuelga por fuera."""
    a += r.uniform(-.06, .06)
    ctx.prop('mp_silla_terraza', x + .15 * math.sin(a), z + .15 * math.cos(a), a, y=y + .742 + .455, up=[round(.01 * math.sin(a), 6), -.99995, round(.01 * math.cos(a), 6)])


def _taburete(B, p, a):
    """Del revés sobre la barra: el asiento abajo y las patas al aire."""
    B.cylinder('flat', (p[0], p[1], p[2]), .165, .045, 12, K.liso('#5d2a26', .5), 'vc', (True, True))
    f = suelto(p[0], p[2], p[1], a)
    for s in range(4):
        t = math.pi / 4 + s * math.pi / 2
        B.tube('steel', [f.p(.10 * math.cos(t), .04, .10 * math.sin(t)), f.p(.19 * math.cos(t), .70, .19 * math.sin(t))], .011, 5, CROMO)
    for v, q in ((.30, .137), (.48, .161)):
        P = [f.p(q * math.cos(math.pi / 4 + s * math.pi / 2), v, q * math.sin(math.pi / 4 + s * math.pi / 2)) for s in (0, 1, 2, 3, 0)]
        B.tube('steel', P, .007, 4, CROMO)


def _mampara(B, ctx, f, L):
    """Cortavientos de madera y vidrio opaco junto a una puerta. u hacia dentro del local."""
    c = J.tinta('mp_metal_pintado', '#5a918a')
    cj(B, f, 0, L, 0, .95, -.02, .02, K.liso('#6f9690', .5), 'r')
    _friso(B, f, 0, L, 0, .95, .018)
    _friso(B, C.reves(f, L, -.018), 0, L, 0, .95, 0)
    for a, e, v0, v1 in ((0, .05, .95, 2.1), (L - .05, L, 0, 2.1), (.05, L - .05, .95, 1.0), (.05, L - .05, 2.05, 2.1), (.05, L - .05, 1.5, 1.53)):
        cj(B, f, a, e, v0, v1, -.028, .028, c, 'fkrltb', 'mp_metal_pintado')
    for v0, v1 in ((1.0, 1.5), (1.53, 2.05)):                                       # vidrio catedral: no deja ver lo que tampoco deja pasar
        cj(B, f, .05, L - .05, v0, v1, -.006, .006, K.liso('#a9bba6', .28), 'fk')
    bulto(B, ctx, f, 0, L, 0, 2.1, -.028, .028, 'wood')


def _friso(B, f, a, e, v0, v1, w, col='#6f9690', r=None):
    """Friso de tablillas pintadas: una a una, con su junta oscura, su rodapié y su tono."""
    r = r or b.azar('friso', round(f.p(a, 0, 0)[0], 2), round(f.p(a, 0, 0)[2], 2))
    q = f.sub(0, 0, w)
    cj(B, q, a, e, v0, v1, -.012, 0, (.035, .05, .048, .85), 'f')
    n = max(1, int(round((e - a) / .118)))
    d = (e - a) / n
    for i in range(n):
        cj(B, q, a + d * i + .003, a + d * (i + 1) - .003, v0, v1, 0, .008, K.liso(col, .5, r.uniform(.9, 1.05)), 'f')
    cj(B, q, a, e, v0, v0 + .09, .008, .020, K.liso('#3c4644', .6), 'ft')


def _banco(B, ctx, f, a, e):
    """Banco corrido tapizado contra la pared."""
    c = K.liso('#6d2f2a', .55)
    cj(B, f, a, e, 0, .38, 0, .41, K.liso('#6f9690', .5), 'rl')
    _friso(B, f, a, e, 0, .38, .41)
    n = max(1, int((e - a) / .9))
    for i in range(n):
        u0, u1 = a + (e - a) * i / n, a + (e - a) * (i + 1) / n
        K.bloque(B, 'flat', f, u0 + .008, u1 - .008, .38, .47, .02, .47, .03, c)
        K.bloque(B, 'flat', f, u0 + .008, u1 - .008, .52, .96, .01, .09, .03, c)
    bulto(B, ctx, f, a, e, 0, .47, 0, .47, 'wood')


def _hoja(B, f, u, W, H, col, S=None):
    """Puerta interior cerrada con su tapajuntas."""
    c, o = K.pint(col), K.pint(col, .8)
    cj(B, f, u, u + W, 0, H, .004, .03, c, 'frlt', 'mp_metal_pintado')
    for a, e, v0, v1 in ((u - .08, u, 0, H + .08), (u + W, u + W + .08, 0, H + .08), (u, u + W, H, H + .08)):
        cj(B, f, a, e, v0, v1, 0, .045, o, 'frlt', 'mp_metal_pintado')
    for v0, v1 in ((.14, .92), (1.06, H - .14)):
        for a, e, p, q in ((u + .12, u + W - .12, v0, v0 + .02), (u + .12, u + W - .12, v1 - .02, v1), (u + .12, u + .14, v0, v1), (u + W - .14, u + W - .12, v0, v1)):
            cj(B, f, a, e, p, q, .03, .042, o, 'frltb', 'mp_metal_pintado')
    B.tube('steel', [f.p(u + W - .07, 1.02, .03), f.p(u + W - .07, 1.02, .08), f.p(u + W - .18, 1.02, .08)], .010, 6, CROMO)
    del S


def _nevera(B, ctx, f, u, r):
    """Armario frigorífico de puerta de cristal con botellas y latas."""
    W, H, D = .95, 1.95, .62
    c = K.liso('#e2e1dc', .35)
    a = u - W / 2
    cj(B, f, a, a + .05, 0, H, .03, D, c, 'frl')
    cj(B, f, a + W - .05, a + W, 0, H, .03, D, c, 'frl')
    cj(B, f, a, a + W, H - .22, H, .03, D, c, 'ftb')
    cj(B, f, a, a + W, 0, .16, .03, D, NEGRO, 'ft')
    cj(B, f, a + .05, a + W - .05, .16, H - .22, .05, .06, K.liso('#b9bcbc', .5), 'f')
    K.rotulo(B, 'nevera_capcal', f, u, H - .11, D + .003, W - .08, .17, dorso=False)
    for k in range(5):
        v = .18 + k * .32
        cj(B, f, a + .05, a + W - .05, v - .012, v, .06, D - .06, CROMO, 'ft', 'steel')
        for i in range(8):
            if r.random() < .75:
                p = f.p(a + .12 + i * .10, v, D - .16)
                if k % 2:
                    B.cylinder('flat', p, .033, .115, 8, r.choice(((.55, .06, .05, .25), (.07, .16, .42, .25), (.7, .7, .7, .2), (.62, .42, .06, .25))), 'vc', (False, True))
                else:
                    botella(B, p, r)
    for x0, x1, v0, v1 in ((a + .05, a + .10, .16, H - .22), (a + W - .10, a + W - .05, .16, H - .22), (a + .10, a + W - .10, .16, .21), (a + .10, a + W - .10, H - .27, H - .22)):
        cj(B, f, x0, x1, v0, v1, D - .03, D, K.liso('#8f9294', .3), 'frltb')
    B.quad_uv('shopglass', [f.p(a + .10, .21, D - .015), f.p(a + W - .10, .21, D - .015), f.p(a + W - .10, H - .27, D - .015), f.p(a + .10, H - .27, D - .015)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .1), 'nb')
    B.tube('steel', [f.p(a + .14, .8, D), f.p(a + .14, .8, D + .04), f.p(a + .14, 1.25, D + .04), f.p(a + .14, 1.25, D)], .010, 6, CROMO)
    bulto(B, ctx, f, a, a + W, 0, H, 0, D, 'metal')


def _tragaperras(B, ctx, f, u):
    """Máquina recreativa sin marca: mueble, tres rodillos, botonera y bandeja."""
    a, d = .31, .52
    g, rojo, oro = K.liso('#1c2530', .3), K.liso('#7a1f1c', .3), (.72, .50, .16, .25)
    cj(B, f, u - a, u + a, 0, 1.72, .02, d - .10, g, 'rlt')
    cj(B, f, u - a, u + a, 0, .80, .02, d, g, 'frlt')
    cj(B, f, u - a + .05, u + a - .05, .10, .55, d, d + .012, rojo, 'frltb')
    cj(B, f, u - .20, u + .20, .40, .50, d + .012, d + .07, CROMO, 'frltb', 'steel')
    cj(B, f, u - a, u + a, .80, 1.72, d - .12, d - .10, g, 'f')
    P = [f.p(u - a, .80, d + .06), f.p(u + a, .80, d + .06), f.p(u + a, .92, d - .10), f.p(u - a, .92, d - .10)]
    B.quad_uv('flat', P, [(0, 0), (1, 0), (1, 1), (0, 1)], K.liso('#3a4250', .3), 'vc')
    cj(B, f, u - a, u + a, .74, .80, d, d + .06, oro, 'frltb')
    for i, c in enumerate((oro, (.6, .06, .04, .3), (.08, .32, .10, .3), (.6, .06, .04, .3), oro)):
        q = f.p(u - .20 + .10 * i, .835, d + .016)
        B.cylinder('flat', q, .025, .02, 8, c, 'vc', (False, True))
    cj(B, f, u - a + .04, u + a - .04, 1.0, 1.28, d - .10, d - .095, K.liso('#0f1216', .2), 'f')
    for i in range(3):
        x = u - .17 + .17 * i
        cj(B, f, x - .07, x + .07, 1.04, 1.24, d - .095, d - .085, K.liso('#e8e4d6', .4), 'frltb')
        for k, (c, t) in enumerate((((.65, .08, .05, .4), .045), ((.75, .52, .06, .4), .038), ((.10, .35, .10, .4), .040))):
            B.cylinder('flat', f.p(x, 1.075 + .065 * ((k + i) % 3), d - .085), t * .62, .002, 9, c, 'vc', (False, True), axis=f.W)
    for s in (-1, 1):
        cj(B, f, u + s * (a - .012) - .012, u + s * (a - .012) + .012, .92, 1.70, d - .10, d - .07, oro, 'frlt')
    V.letras(B, 'PREMI', f.sub(u - .215, 1.42, d - .098), .115, color='#d9a441', w=.003, res=6)
    cj(B, f, u - a + .04, u + a - .04, 1.36, 1.64, d - .101, d - .099, rojo, 'f')
    bulto(B, ctx, f, u - a, u + a, 0, 1.72, 0, d + .04, 'metal')


def _arcon(B, ctx, f, u):
    a, d, h = .62, .66, .88
    c = K.liso('#e4e3de', .35)
    cj(B, f, u - a, u + a, .06, h, .03, d, c, 'frl')
    cj(B, f, u - a + .03, u + a - .03, 0, .06, .05, d - .04, NEGRO, 'frl')
    K.rotulo(B, 'congelador', f, u, .46, d + .008, 1.16, .565, dorso=False)
    cj(B, f, u - a - .01, u + a + .01, h, h + .045, .02, d + .012, K.liso('#8f9496', .35), 'frltk')
    for s in (-1, 1):
        cj(B, f, u + s * .29 - .26, u + s * .29 + .26, h + .045, h + .052, .09, d - .07, (.30, .34, .36, .06), 'ftrl')
    bulto(B, ctx, f, u - a, u + a, 0, h + .05, 0, d, 'metal', 'f')


def _pila(B, ctx, f, r):
    """2,4 × 1,2 × 1,22: por un lado, cajas de botellines de cuatro en fondo; por el otro, los tableros de las mesas plegadas de canto; cartones al final.
    Tapa a un jugador agachado por las dos caras largas, que es lo que pide el trazado."""
    col = ((.42, .05, .04, .5), (.05, .17, .10, .5), (.50, .30, .05, .5), (.06, .12, .30, .5))
    for i in range(3):
        n = (4, 3, 4)[i]
        for k in range(n):
            g = f.sub(-.86 + i * .64 + r.uniform(-.014, .014), .33 * k, .30 + r.uniform(-.014, .014))
            PR.beer_crate(B, g, col[(i * 2 + k) % 4], r, top=k == n - 1)
    carton(B, f, -.50, .06, .99, 1.25, .08, .52, r)                                # sobre la columna baja, una caja de vasos
    for j, (u0, n) in enumerate(((-1.18, 4), (-.34, 3))):                           # tableros de 80 × 120 de pie, uno contra otro, con el canto y su pletina
        for i in range(n):
            w, x = -.05 - .062 * i, u0 + .022 * i * (1 if j else -1) + r.uniform(-.008, .008)
            cj(B, f, x, x + .80, .01, 1.21 - .012 * i, w - .026, w, CLARA if (i + j) % 2 else MADERA, 'frltk', 'mp_madera', 'lm' if i in (0, n - 1) else 'vc')
            cj(B, f, x + .006, x + .794, .016, 1.204 - .012 * i, w - .032, w - .026, K.liso('#c9bfa6' if (i + j) % 2 else '#a9b3ae', .4), 'k')
            for v in (.16, 1.0):                                                   # las patas, plegadas contra el revés
                B.tube('flat', [f.p(x + .07, v, w - .043), f.p(x + .73, v, w - .043)], .011, 5, K.liso('#77797b', .4))
    for u0, u1, v0, v1, w0, w1 in ((.64, 1.19, 0, .44, -.44, .0), (.68, 1.16, .44, .84, -.42, -.03), (.66, 1.13, .84, 1.20, -.40, -.05), (.62, 1.17, 0, .40, .06, .52), (.66, 1.14, .40, .80, .08, .49), (.70, 1.12, .80, 1.17, .10, .47)):
        carton(B, f, u0, u1, v0, v1, w0, w1, r)
    B.tube('flat', [f.p(-1.21, .78, .0), f.p(-1.215, .78, -.27), f.p(.52, .80, -.27), f.p(.53, .80, .0)], .008, 4, K.liso('#b5562f', .7))       # la cincha que los sujeta
    bulto(B, ctx, f, -1.2, 1.2, 0, 1.2, -.45, .55, 'plastic', 'fkrl')


def _ventilador(B, x, y, z, a0):
    c = K.liso('#d9d2c0', .4)
    B.cylinder('flat', (x, y - .18, z), .014, .18, 6, c, 'vc', (False, False))
    B.cylinder('flat', (x, y - .30, z), .085, .12, 12, c, 'vc', (True, True))
    for i in range(4):
        f = suelto(x, z, y - .25, a0 + i * math.pi / 2)
        B.box_frame('mp_madera', f, -.06, .06, -.006, .006, .15, .62, (.9, .75, .62, 1), 'vc', 'fkrltb')
        cj(B, f, -.015, .015, -.004, .010, .08, .18, c, 'rltb')


def _lampara(B, ctx, x, y, z, cae, on):
    """Lámpara de chapa esmaltada colgada sobre la barra."""
    B.tube('flat', [(x, y, z), (x, y - cae + .18, z)], .004, 4, NEGRO)
    B.cylinder('flat', (x, y - cae, z), .15, .13, 14, K.liso('#5a918a', .35), 'vc', (False, False), radius_top=.05)
    B.cylinder('flat', (x, y - cae + .13, z), .05, .05, 10, K.liso('#5a918a', .35), 'vc', (False, True), radius_top=.02)
    B.cylinder('flat', (x, y - cae + .002, z), .145, .125, 14, K.liso('#ddd8c8', .5), 'nb', (False, False), radius_top=.045, inner=True)
    B.cylinder('emit' if on else 'flat', (x, y - cae + .02, z), .03, .06, 8, (1.0, .80, .52, .9) if on else (.7, .7, .68, .2), 'nb' if on else 'vc', (True, True))
    if on:
        F.interior(ctx, (x, y - cae - .05, z), 'local', 620, 2800)


# ------------------------------------------------------------------------------------------------ el taller
def taller(B, ctx):
    y, H, r = N.Y_TALLER, 4.2, b.azar('int_taller')
    bajo, alto_ = lisa('#74979a'), lisa('#ebe3cf')
    S = Sala(B, ctx, 'taller', y, H, [(-.02, 1.45, 'mp_lisa', bajo), (1.45, H + .30, 'mp_lisa', alto_)], ('mp_hormigon', (.95, .95, .93, 1)), None)
    for (f, W), Hs in zip(S.caras, S.hue.values()):                                # la raya amarilla que separa los dos colores
        for a, e, v, w in corta((0, W), (1.43, 1.49), Hs):
            cj(B, f, a, e, v, w, 0, .004, K.liso('#d9a02c', .55), 'f')
    S.roces('taller', .62, 1.15, 1.2, .8, .6)
    x0, x1 = -7.95, 15.9
    # cubierta: chapa ondulada sobre correas y cerchas de perfil, con tres claraboyas
    yt = y + H
    cl = ((-3.9, -2.1, -60.6, -59.4), (4.6, 6.4, -62.1, -60.9), (10.9, 12.7, -59.1, -57.9))
    zs = [-64.9 + i * 1.05 for i in range(11)]
    for z0, z1 in zip(zs, zs[1:]):
        u = x0
        for q in sorted(c for c in cl if c[2] < (z0 + z1) / 2 < c[3]) + [(x1, x1, 0, 0)]:
            if q[0] - u > .05:
                P = [(u, yt + .22, z1), (u, yt + .22, z0), (q[0], yt + .22, z0), (q[0], yt + .22, z1)]
                B.quad_uv('mp_ondulada', P, [(0, 0), (z1 - z0, 0), (z1 - z0, q[0] - u), (0, q[0] - u)], J.tinta('mp_ondulada', '#b5b4ad', r.uniform(.92, 1.04)), 'lm')
            u = q[1]
    for a, e, z0, z1 in cl:
        z0, z1 = min(z for z in zs if z > z0 - .9), max(z for z in zs if z < z1 + .9)
        f = Frame((a, yt + .22, z0), (1, 0, 0), (0, 0, 1), (0, -1, 0))
        B.quad_uv('emit', [f.p(0, 0, -.02), f.p(e - a, 0, -.02), f.p(e - a, z1 - z0, -.02), f.p(0, z1 - z0, -.02)], [(0, 0), (1, 0), (1, 1), (0, 1)], (.80, .90, 1.0, .9), 'nb')
        F.interior(ctx, ((a + e) / 2, yt - .1, (z0 + z1) / 2), 'local', 9000, 6200)
    b.col_tris(B, [(x0, yt + .1, -65), (x1, yt + .1, -65), (x1, yt + .1, -54.2), (x0, yt + .1, -54.2)], [(0, 1, 2), (0, 2, 3)], 'metal')
    hi = K.liso('#6d7a80', .55)
    for x in (-5.75, -1.75, 2.9, 7.75, 11.75):                                    # pórticos en doble T con sus cartelas y pilares, entre puertas y ventanas
        zn, zs_ = -63.6 - 1.1 * (x + 7.9) / 23.5, -54.55 - 1.0 * (x + 7.6) / 23.45      # los dos muros, que no son paralelos
        f = suelto(x, zn, y)
        L = zs_ - zn
        for a, e, v0, v1 in ((-.08, .08, H - .02, H), (-.08, .08, H - .28, H - .26), (-.008, .008, H - .26, H - .02)):
            B.box_frame('flat', f, a, e, v0, v1, 0, L, hi, 'lm', 'rltb')
        for w, s in ((.02, -1), (L - .02, 1)):
            p, q = sorted((w, w - s * .18))
            cj_luz(B, f, -.008, .008, 0, H - .28, p, q, hi, 'rl', en_w=.04)
            for t in (p, q - .012):
                cj_luz(B, f, -.08, .08, 0, H - .28, t, t + .012, hi, 'fkrl')
            B.box_frame('flat', f, -.13, .13, 0, .02, p - .01, q + .06 if s < 0 else q, hi, 'vc', 'fkrlt')
            bulto(B, ctx, f, -.08, .08, 0, H - .28, p, q, 'metal')
            w = w - s * .18
            poli_luz(B, 'flat', [f.p(.008, H - .28, w), f.p(.008, H - .28, w - s * .5), f.p(.008, H - .75, w)][::-1 if s > 0 else 1], hi)
            poli_luz(B, 'flat', [f.p(-.008, H - .28, w), f.p(-.008, H - .28, w - s * .5), f.p(-.008, H - .75, w)][::1 if s > 0 else -1], hi)
    for z in (-64.0, -62.1, -60.2, -58.3, -56.4, -54.9):
        xs = [x0, x0 + .3, -3.75, .6, 5.3, 9.75, x1 - .3, x1]                      # partidas entre pórtico y pórtico, para que cojan luz
        for a, e in zip(xs, xs[1:]):
            B.box_frame('flat', Frame((a, y, z), (1, 0, 0), (0, 1, 0), (0, 0, 1)), 0, e - a, H, H + .18, -.035, .035, K.liso('#7d868a', .55), 'vc', 'fkb')
    for x, z, on in ((-1.5, -59.5, True), (3.4, -59.5, True), (8.2, -60.6, True), (13.2, -58.9, False)):
        for s in (-.5, .5):
            B.tube('flat', [(x, yt + .2, z + s), (x, yt - .55, z + s)], .004, 3, NEGRO)
        tubo_luz(B, ctx, x, yt - .55, z, (0, 1), 1.5, on, 3800, 4600)
    # ---- coche en el elevador de dos columnas (trazado: 4,4 × 1,8 en (2, −59,5), a lo largo de z)
    am, hz = K.pint('#b8892f'), K.pint('#4d5960')
    lift = .34
    for s in (-1, 1):
        f = suelto(2.0 + s * 1.42, -59.5, y, -s * math.pi / 2)
        cj(B, f, -.17, .17, 0, 2.75, -.14, -.02, am, 'frlkt', 'mp_metal_pintado', 'lm')
        for a in (-.17, .09):
            cj(B, f, a, a + .08, 0, 2.75, -.02, .06, am, 'frlkt', 'mp_metal_pintado')
        cj(B, f, -.30, .30, 0, .025, -.30, .22, hz, 'frlkt', 'mp_metal_pintado')
        cj(B, f, -.10, .10, .22, .62, -.02, .10, hz, 'frltb', 'mp_metal_pintado')
        for t in (-1, 1):                                                        # brazos hasta los apoyos del coche
            B.tube('flat', [f.p(t * .06, lift - .07, .05), f.p(t * .62, lift - .07, .62)], .045, 4, K.liso('#4d5960', .5))
            B.cylinder('flat', f.p(t * .62, lift - .05, .62), .055, .08, 10, NEGRO, 'vc', (False, True))
        bulto(B, ctx, f, -.17, .17, 0, 2.75, -.14, .06, 'metal')
        if s > 0:
            cj(B, f, -.12, .12, 1.35, 1.75, -.26, -.14, K.liso('#c9cccd', .4), 'rlktb')
            for i, c in enumerate(((.05, .35, .08, .4), (.55, .05, .04, .4))):
                B.cylinder('flat', f.p(0, 1.62 - .12 * i, -.26), .022, .02, 8, c, 'vc', (False, True), axis=tuple(-k for k in f.W))
    cj(B, suelto(2.0, -59.5, y), -1.5, 1.5, 2.75, 2.87, -.12, .12, am, 'fkrltb', 'mp_metal_pintado')
    ctx.prop('mp_coche_02', 2.0, -59.5, math.pi, y=y + lift)
    for z, k in ((-61.4, 'fk'), (-57.6, 'fk')):                                   # el hueco de debajo no se cruza a gatas; y los bots se cubren
        del z, k
    bulto(B, ctx, suelto(2.0, -59.5, y), -.90, .90, 0, .55, -2.1, 2.1, 'metal', 'rl')
    # ---- torno con su banco (2 × 2 × 1,1)
    _torno(B, ctx, suelto(8.8, -61.0, y), r)
    # ---- estante metálico de 3 × 0,8 × 2,2
    _estante(B, ctx, suelto(-2.6, -62.2, y), 3.0, .8, 2.2, r)
    # ---- muro norte: estantería de ruedas, bidones, compresor y oficina cerrada en el rincón
    f, u = S.pared(5.33, -64.3)
    _ruedas(B, ctx, f, u - 2.15, 4.3, r)
    for x, z, k in ((-7.3, -63.1, 'barrel_oil_01'), (-6.65, -63.25, 'barrel_oil_02'), (-7.35, -62.45, 'barrel_oil_03')):
        ctx.prop(k, x, z, r.uniform(0, 6), y=y)
    _compresor(B, ctx, suelto(-5.4, -63.15, y), r)
    _oficina(B, ctx, S, r)
    f, u = S.pared(9.7, -64.3)                                                     # línea de aire sujeta a los pilares, con dos bajantes de manguera en espiral
    u9 = u - 9.7
    B.tube('flat', [f.p(u9 - 5.0, 1.1, .20), f.p(u9 - 5.0, 2.42, .20), f.p(u9 + 11.6, 2.42, .20)], .016, 6, K.liso('#7f8a92', .35))
    for x in (8.05, 11.45):
        B.tube('flat', [f.p(u9 + x, 2.42, .20), f.p(u9 + x, 2.30, .05), f.p(u9 + x, 1.72, .05)], .011, 5, K.liso('#7f8a92', .35))
        cj(B, f, u9 + x - .035, u9 + x + .035, 1.62, 1.74, .0, .09, K.liso('#9a3b32', .4), 'frltb')
        n = 30
        B.tube('flat', [f.p(u9 + x + (.05 + .02 * math.sin(k * .3)) * math.cos(k * 1.35), 1.62 - .78 * k / n, .10 + .05 * math.sin(k * 1.35)) for k in range(n + 1)], .008, 3, K.liso('#c08a2c', .45))
    for x, R_, c in ((8.9, .21, '#232325'), (9.22, .16, '#2b2b2d'), (9.5, .24, '#1d1e20')):                                # correas colgadas de su clavo
        B.tube('flat', [f.p(u9 + x + .42 * R_ * math.sin(a), 1.95 - R_ + R_ * math.cos(a) * 1.05, .03) for a in [math.pi * k / 6 for k in range(13)]], .008, 4, K.liso(c, .8))
        cj(B, f, u9 + x - .012, u9 + x + .012, 1.955, 1.98, 0, .06, CROMO, 'frltb', 'steel')
    cuadro(B, f, u9 + 10.35, 1.85, .60, .82, 'cartell_oficina_b', '#8b8f91', 'rotulo')
    K.rotulo(B, 'risc', f, u9 + 11.0, 2.0, .006, .22, .20, dorso=False)
    # ---- muro sur: banco con panel de herramientas a la izquierda y armarios a la derecha
    f, u = S.pared(-2.6, -54.6)
    _banco_trabajo(B, ctx, f, u - 2.6, u + 2.6, r)
    f, u = S.pared(10.6, -54.9)
    for i in range(3):
        _taquilla(B, ctx, f, u - .5 + i * .5 + 1.4, ('#55707c', '#5b7682', '#8a5a4c')[i], r)
    f2, u2 = S.pared(8.3, -54.9)
    K.rotulo(B, 'calendari', f2, u2 + .1, 1.75, .006, .34, .47, dorso=False)           # calendario sin marca
    cuadro(B, f2, u2 - .55, 1.8, .42, .58, 'cartell_oficina_a', '#8b8f91', 'rotulo')
    K.rotulo(B, 'extintor', f2, u2 + .55, 1.95, .006, .17, .17, dorso=False)
    p = f2.p(u2 + .55, 1.05, .0)
    ctx.prop('extinguisher_01', p[0], p[2], math.pi, y=p[1])
    for k, (x, z) in enumerate(((13.9, -55.9), (14.7, -56.0))):
        ctx.prop('tire_stack_01', x, z, .5 * k, y=y)
        J.alma_neumaticos(B, x, y, z, .5 * k)
    ctx.prop('hand_truck_01', -7.3, -57.2, math.pi / 2, y=y)
    ctx.prop('toolbox_01', 4.15, -57.75, .4, y=y)
    ctx.prop('cardboard_boxes_01', -7.1, -56.0, 1.4, y=y)
    # grúa de taller plegada junto al muro
    f, u = S.pared(-7.9, -56.9)
    _mueble_manguera(B, f, u - 1.9)
    for x, z, c, a, e in ((2.0, -57.0, 'greix_a', 1.8, .9), (1.6, -60.4, 'greix_b', 1.6, .9), (7.4, -58.6, 'taca', 1.5, .7), (11.5, -59.6, 'rodada', 3.4, .8), (-4.0, -59.0, 'greix_a', 1.5, .6), (8.8, -59.4, 'greix_b', 1.3, .8), (4.8, -56.6, 'taca', 1.2, .6)):
        W_, H_ = K.SG.CALCAS.medida(c)
        K.calca_suelo(B, c, x, y, z, r.uniform(-.2, .2) + (math.pi / 2 if c == 'rodada' else 0), .004, e, ancho=a, alto=a * H_ / W_)
    for a0, e0, z in ((-7.8, 15.7, -62.95),):                                     # raya amarilla de zona de trabajo, comida
        for i in range(12):
            if r.random() < .8:
                x = a0 + (e0 - a0) * i / 12
                cj(B, suelto(x, z, y), 0, 1.7, .0, .009, -.05, .05, K.liso('#b08c2c', .7), 't')
    B.wear.append(dict(t='wet', p=(14.3, -59.6), y=y, r=(1.3, 1.1), yaw=0.0, k=.6, s=191))
    B.wear.append(dict(t='dirt', p=(2.0, -59.5), y=y, r=(2.0, 2.8), yaw=0.0, k=.7, s=192))
    B.probes += [(-5.2, y + 1.6, -59.7), (5.6, y + 1.6, -58.0), (12.6, y + 1.6, -60.2)]


def _torno(B, ctx, f, r):
    """Torno paralelo de verdad en el frente y, espalda con espalda, el banco con el taladro de columna."""
    v, osc, ac = K.pint('#5d7a6c'), K.pint('#3f544b'), (.27, .27, .28, .42)
    for a, e in ((-.98, -.52), (.50, .86)):                                       # patas de fundición y bandeja
        cj(B, f, a, e, 0, .62, .18, .78, v, 'fkrlt', 'mp_metal_pintado')
    cj(B, f, -.98, .96, .62, .68, .08, .88, osc, 'fkrltb', 'mp_metal_pintado')
    cj(B, f, -.40, .94, .72, .88, .34, .62, ac, 'fkrlt', 'steel')                   # bancada con sus dos guías
    for w in (.36, .58):
        cj(B, f, -.40, .94, .88, .905, w, w + .03, (.66, .66, .68, .2), 'fkrt', 'steel')
    cj(B, f, -.98, -.44, .68, 1.10, .22, .72, v, 'fkrlt', 'mp_metal_pintado', 'lm')  # cabezal, plato de garras y palancas
    B.cylinder('steel', f.p(-.44, 1.0, .48), .115, .07, 16, (.6, .6, .61, .22), 'vc', (False, True), axis=f.U)
    for i in range(3):
        a = i * 2.094
        g = Frame(f.p(-.37, 1.0, .48), f.U, tuple(f.V[k] * math.cos(a) + f.W[k] * math.sin(a) for k in range(3)), tuple(f.W[k] * math.cos(a) - f.V[k] * math.sin(a) for k in range(3)))
        cj(B, g, 0, .045, .025, .09, -.016, .016, ac, 'fkrlt', 'steel')
    B.cylinder('steel', f.p(-.37, 1.0, .48), .022, .62, 10, (.72, .70, .66, .2), 'vc', (False, True), axis=f.U)     # la pieza montada
    for u, w in ((-.84, .735), (-.66, .735)):
        B.cylinder('flat', f.p(u, .96, .72), .035, .03, 10, NEGRO, 'vc', (False, True), axis=f.W)
        B.tube('steel', [f.p(u, .96, w + .02), f.p(u + .05, 1.05, w + .05)], .008, 5, CROMO)
    cj(B, f, .0, .24, .80, .90, .26, .80, v, 'fkrlt', 'mp_metal_pintado')                # carro con su torreta y volantes
    cj(B, f, .06, .18, .90, 1.02, .42, .56, ac, 'fkrlt', 'steel')
    for u, v0, R in ((.12, .84, .07), (.06, .76, .09)):
        B.tube('steel', [f.p(u + R * math.cos(a), v0 + R * math.sin(a), .835) for a in [2 * math.pi * k / 14 for k in range(15)]], .008, 5, (.42, .42, .43, .3))
        for k in range(3):
            a = 2.094 * k + .4
            B.tube('steel', [f.p(u, v0, .835), f.p(u + R * math.cos(a), v0 + R * math.sin(a), .835)], .006, 4, (.42, .42, .43, .3))
        B.cylinder('steel', f.p(u, v0, .80), .018, .05, 8, (.42, .42, .43, .3), 'vc', (False, True), axis=f.W)
        B.cylinder('flat', f.p(u + R * .9, v0, .835), .010, .05, 6, NEGRO, 'vc', (False, True), axis=f.W)
    cj(B, f, .62, .88, .90, 1.06, .38, .58, v, 'fkrlt', 'mp_metal_pintado')              # contrapunto
    B.cylinder('steel', f.p(.25 + .25, 1.0, .48), .018, .14, 8, CROMO, 'vc', (True, True), axis=f.U, radius_top=.03)
    cj(B, f, -.9, .9, .681, .695, .12, .84, K.liso('#4a4238', .9), 't')                  # viruta y taladrina
    # espalda: banco de chapa con cajones, mordaza y taladro
    cj(B, f, -1.0, 1.0, .82, .88, -.98, -.10, K.liso('#5b4636', .8), 'fkrltb')
    cj(B, f, -.96, -.36, .06, .82, -.94, -.14, K.pint('#4c6672'), 'fkrl', 'mp_metal_pintado')
    for i in range(4):
        cj(B, f, -.93, -.39, .10 + .18 * i, .25 + .18 * i, -.96, -.94, K.pint('#58737f'), 'krltb', 'mp_metal_pintado')
        cj(B, f, -.76, -.56, .19 + .18 * i, .205 + .18 * i, -.975, -.96, CROMO, 'krltb', 'steel')
    for u in (.90,):
        for w in (-.92, -.18):
            cj(B, f, u - .035, u + .035, 0, .82, w - .035, w + .035, osc, 'fkrl', 'mp_metal_pintado')
    cj(B, f, -.36, .96, .18, .21, -.94, -.14, K.liso('#7b7468', .8), 'ftk')
    for i in range(4):
        q = f.sub(-.20 + .28 * i, .21, -.55)
        cj(B, q, -.11, .11, 0, r.uniform(.16, .30), -.16, .16, K.liso(r.choice(('#8a6a42', '#7b2f2a', '#3c5a48', '#5b646a')), .7), 'fkrlt')
    g = f.sub(.58, .88, -.52)                                                      # taladro de columna
    cj(B, g, -.14, .14, 0, .04, -.20, .20, osc, 'fkrlt', 'mp_metal_pintado')
    B.cylinder('steel', g.p(0, .04, .10), .030, .78, 10, CROMO, 'vc', (False, True))
    cj(B, g, -.09, .09, .52, .80, -.22, .16, v, 'fkrltb', 'mp_metal_pintado')
    B.cylinder('steel', g.p(0, .36, -.14), .018, .16, 8, CROMO, 'vc', (True, False))
    for i in range(3):
        a = i * 2.094 + .5
        B.tube('steel', [g.p(.09, .62, -.08), g.p(.13, .62 + .16 * math.sin(a), -.08 + .16 * math.cos(a))], .008, 5, CROMO)
    q = f.sub(-.55, .88, -.72)                                                     # tornillo de banco
    cj(B, q, -.06, .06, 0, .10, -.10, .12, K.pint('#44606e'), 'fkrlt', 'mp_metal_pintado')
    cj(B, q, -.09, .09, .10, .16, -.10, -.05, ac, 'fkrlt', 'steel')
    cj(B, q, -.09, .09, .10, .16, .0, .05, ac, 'fkrlt', 'steel')
    B.tube('steel', [q.p(-.10, .06, -.16), q.p(.10, .06, -.16)], .007, 5, CROMO)
    # trasera del banco: chapa de canto a canto hasta 1,18 m, para que no caiga nada al pasillo. Por detrás cuelgan el mono y las llantas
    cj(B, f, -1.02, 1.02, .05, 1.18, -1.045, -1.0, K.pint('#c0902f'), 'fkrltb', 'mp_metal_pintado', 'lm')
    for u in (-1.0, -.33, .34, 1.0):
        cj(B, f, u - .025, u + .025, 0, 1.21, -1.075, -1.045, osc, 'krlt', 'mp_metal_pintado')
    for v in (.30, .96):
        cj(B, f, -1.0, 1.0, v, v + .05, -1.068, -1.045, osc, 'kbt', 'mp_metal_pintado')
    for k in range(5):                                                             # llaves de vaso en su regleta, por delante
        cj(B, f, -.20 + .11 * k, -.17 + .11 * k, .95, 1.13 - .012 * k, -1.0, -.985, CROMO, 'frltb', 'steel')
    K.rotulo(B, 'risc', C.reves(f, 0, -1.045), -.66, .70, .004, .24, .22, dorso=False)
    bulto(B, ctx, f, -1.0, 1.0, 0, 1.0, -1.0, .90, 'metal', 'frl')
    bulto(B, ctx, f, -1.02, 1.02, 0, 1.2, -1.07, -.97, 'metal', 'k')
    bulto(B, ctx, f.sub(0, 1.0, 0), -.98, -.44, 0, .12, .22, .72, 'metal')


def _estante(B, ctx, f, W, D, H, r):
    """Estantería de perfil ranurado cargada de cajas, latas y piezas."""
    g = K.liso('#77838a', .5)
    for u in (-W / 2, -W / 6, W / 6, W / 2 - .04):
        for w in (-D / 2, D / 2 - .04):
            cj(B, f, u, u + .04, 0, H, w, w + .04, g, 'fkrl')
    for k, v in enumerate((.12, .66, 1.20, 1.74)):
        cj(B, f, -W / 2, W / 2, v - .03, v, -D / 2, D / 2, g, 'fkrltb', 'flat', 'lm')
        x = -W / 2 + .10
        while x < W / 2 - .30:
            t = r.random()
            if t < .48:
                a, h, d = r.uniform(.24, .42), r.uniform(.16, .36), r.uniform(.30, .55)
                w = r.uniform(-.05, .05)
                c = r.choice(('#9c7a50', '#a88558', '#8d6f49', '#c9c4b6', '#55707c', '#7b2f2a'))
                if c in ('#9c7a50', '#a88558', '#8d6f49'):
                    carton(B, f, x, x + a, v, v + h, w - d / 2, w + d / 2, r)
                else:
                    cj(B, f, x, x + a, v, v + h, w - d / 2, w + d / 2, K.liso(c, .5), 'fkrlt')
                    cj(B, f, x - .006, x + a + .006, v + h - .03, v + h, w - d / 2 - .006, w + d / 2 + .006, K.liso(c, .6), 'fkrltb')
                if r.random() < .6:
                    cj(B, f, x + .03, x + a * .6, v + h * .3, v + h * .7, w + d / 2, w + d / 2 + .002, K.liso('#d9d4c4', .8), 'f')
                x += a + .04
            elif t < .75:
                for j in range(2):
                    R, h = r.uniform(.05, .09), r.uniform(.14, .26)
                    B.cylinder('flat', f.p(x + R, v, -.16 + .30 * j), R, h, 10, K.liso(r.choice(('#3f5a77', '#8a3a2e', '#c0a13a', '#6f7477', '#2f4a3a')), .4), 'vc', (False, True))
                x += .22
            elif t < .9:
                B.cylinder('flat', f.p(x + .17, v, 0), .16, .15, 14, K.liso('#232425', .8), 'vc', (False, True))
                B.cylinder('flat', f.p(x + .17, v + .15, 0), .09, .012, 12, ACERO, 'vc', (False, True))
                x += .40
            else:
                x += .22
    bulto(B, ctx, f, -W / 2, W / 2, 0, H, -D / 2, D / 2, 'metal', 'fk')


def _rueda(B, f, u, v, w, R=.31, g=.19, llanta=True, eje=None):
    """Neumático de pie: eje a lo largo de u."""
    ax = eje or f.U
    c = K.liso('#1b1b1c', .85)
    P = ((R * .62, 0), (R * .93, .012), (R, .05), (R, g - .05), (R * .93, g - .012), (R * .62, g))
    o = f.p(u, v, w)
    for (r0, d0), (r1, d1) in zip(P, P[1:]):
        if abs(d1 - d0) < 1e-6:
            continue
        B.cylinder('flat', tuple(o[k] + ax[k] * d0 for k in range(3)), r0, d1 - d0, 16, c, 'vc', (False, False), axis=ax, radius_top=r1)
    if llanta:
        B.cylinder('flat', tuple(o[k] + ax[k] * .04 for k in range(3)), R * .62, g - .08, 12, K.liso('#8b9092', .35), 'vc', (True, True), axis=ax)
    else:
        B.cylinder('flat', tuple(o[k] + ax[k] * .07 for k in range(3)), R * .63, g - .14, 12, (.012, .012, .012, .9), 'vc', (True, True), axis=ax)


def _ruedas(B, ctx, f, a, W, r):
    """Estantería de neumáticos en dos alturas contra la pared."""
    g = K.liso('#8a5a3c', .6)
    for v in (.16, .98):
        for w in (.12, .52):
            B.tube('flat', [f.p(a, v, w), f.p(a + W, v, w)], .022, 6, g)
    for u in (a, a + W / 2, a + W):
        for w in (.06, .58):
            B.tube('flat', [f.p(u, 0, w), f.p(u, 1.72, w)], .022, 6, g)
        B.tube('flat', [f.p(u, 1.72, .06), f.p(u, 1.72, .58)], .022, 6, g)
    for v in (.16, .98):
        u = a + .05
        while u < a + W - .26:
            if abs(u - a - W / 2) < .22:
                u = a + W / 2 + .04
            R = r.uniform(.285, .325)
            _rueda(B, f, u, v + math.sqrt(max(.01, (R + .02) ** 2 - .04)), .32, R, .18, r.random() < .25)
            u += r.uniform(.195, .225)
    bulto(B, ctx, f, a - .02, a + W + .02, 0, 1.72, 0, .64, 'metal')


def _compresor(B, ctx, f, r):
    c = K.pint('#8a3a2e')
    B.cylinder('mp_metal_pintado', f.p(-.62, .42, 0), .23, 1.24, 16, c, 'vc', (True, True), axis=f.U)
    for u in (-.45, .45):
        for w in (-.16, .16):
            B.tube('flat', [f.p(u, .24, w * .8), f.p(u, .02, w)], .018, 5, NEGRO)
    cj(B, f, -.40, -.02, .64, .95, -.15, .15, K.liso('#3a3d40', .5), 'fkrlt')
    for i in range(5):
        cj(B, f, -.41, -.01, .68 + .05 * i, .70 + .05 * i, -.17, .17, K.liso('#55595c', .5), 'fkrlt')
    B.cylinder('flat', f.p(.10, .76, 0), .12, .30, 12, K.liso('#4f6f86', .45), 'vc', (True, True), axis=f.U)
    B.cylinder('flat', f.p(.05, .78, .17), .15, .03, 14, NEGRO, 'vc', (True, True), axis=f.W)
    P = [f.p(.55, .55, .18)] + [f.p(.72 + .16 * math.cos(a * .7), .06 + .012 * a, .25 + .16 * math.sin(a * .7)) for a in range(22)]
    B.tube('flat', P, .010, 4, K.liso('#b0862f', .5))
    bulto(B, ctx, f, -.65, .65, 0, .95, -.25, .25, 'metal')


def _oficina(B, ctx, S, r):
    """Despacho de chapa y vidrio en el rincón noreste: se ve dentro, no se entra."""
    y = S.y
    x0, x1, z0, z1 = 11.9, 15.72, -64.45, -63.15
    f = Frame((x0, y, z1), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    g = Frame((x0, y, z0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))
    c, mc = J.tinta('mp_tabla', '#8fa0a0'), K.pint('#c9c7bd')
    for q, L in ((f, x1 - x0), (g, z1 - z0)):
        cj(B, q, 0, L, 0, 1.0, -.03, 0, c, 'f', 'mp_tabla', 'lm')
        cj(B, q, 0, L, 2.25, 2.455, -.05, .01, mc, 'ftb', 'mp_metal_pintado')
        cj(B, q, 0, L, 1.0, 1.05, -.05, .02, mc, 'ftb', 'mp_metal_pintado')
        n = max(1, int(L / 1.0))
        for i in range(n + 1):
            u = min(L - .03, max(.03, L * i / n))
            cj(B, q, u - .03, u + .03, 1.05, 2.25, -.05, .01, mc, 'frl', 'mp_metal_pintado')
        B.quad_uv('shopglass', [q.p(0, 1.05, -.02), q.p(L, 1.05, -.02), q.p(L, 2.25, -.02), q.p(0, 2.25, -.02)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .55), 'nb')
    B.quad_uv('mp_tabla', [(x0, y + 2.45, z1), (x1, y + 2.45, z1), (x1, y + 2.45, z0), (x0, y + 2.45, z0)], [(0, 0), (x1 - x0, 0), (x1 - x0, 1.3), (0, 1.3)], c, 'lm')
    q = suelto(14.2, -64.05, y)                                                     # mesa con papeles, flexo y archivador
    cj(B, q, -.75, .75, .70, .74, -.30, .30, CLARA, 'ftrl', 'mp_madera')
    cj(B, q, -.72, -.30, 0, .70, -.28, .28, K.liso('#8b9294', .5), 'frl')
    for i in range(5):
        cj(B, q, -.2 + .16 * i, -.06 + .16 * i, .74, .745 + .012 * i, -.15, .07, K.liso(r.choice(('#d9d4c4', '#c9b184', '#b9c2c4')), .8), 'frlt')
    cj(B, suelto(12.55, -64.15, y), -.25, .25, 0, 1.32, -.22, .22, K.liso('#6d7a72', .5), 'frlt')
    _hoja(B, f, .35, .80, 2.02, '#9aa6a5')
    bulto(B, ctx, f, 0, x1 - x0, 0, 2.45, z0 - z1, 0, 'wood')


def _banco_trabajo(B, ctx, f, a, e, r):
    """Banco largo de tablero con panel perforado y silueta de herramientas."""
    cj(B, f, a, e, .86, .92, .0, .68, (.85, .72, .62, 1), 'frltb', 'mp_madera', 'lm')
    for u in (a + .04, (a + e) / 2, e - .10):
        for w in (.06, .58):
            cj(B, f, u, u + .07, 0, .86, w, w + .07, K.liso('#4d5960', .5), 'frl')
    cj(B, f, a, e, .20, .23, .05, .62, K.liso('#6b6457', .85), 'ft')
    for i in range(7):
        x = a + .2 + i * (e - a - .5) / 7
        if r.random() < .85:
            h = r.uniform(.18, .42)
            cj(B, f, x, x + r.uniform(.28, .5), .23, .23 + h, .12, .52, K.liso(r.choice(('#9c7a50', '#55707c', '#7b2f2a', '#3a3d40', '#a88558')), .8), 'frlt')
    cj(B, f, a + .1, e - .1, 1.10, 2.05, .005, .025, J.tinta('mp_tabla', '#a9967a'), 'frltb', 'mp_tabla', 'lm')
    u = a + .25
    while u < e - .4:                                                             # llaves, martillos, destornilladores, sierra
        t, v = r.randrange(5), r.choice((1.28, 1.72))
        q = f.sub(u, v, .03)
        if t == 0:
            for k in range(6):
                L = .26 - .025 * k
                cj(B, q, k * .05, k * .05 + .014, -L / 2, L / 2, 0, .008, CROMO, 'frltb', 'steel')
                cj(B, q, k * .05 - .008, k * .05 + .022, L / 2 - .03, L / 2, 0, .009, CROMO, 'frltb', 'steel')
            u += .38
        elif t == 1:
            cj(B, q, .0, .025, -.16, .12, 0, .022, (.9, .72, .5, 1), 'frltb', 'mp_madera')
            cj(B, q, -.05, .08, .10, .15, 0, .03, ACERO, 'frltb', 'steel')
            u += .24
        elif t == 2:
            for k in range(5):
                B.cylinder('flat', q.p(k * .055, .02, .018), .013, .09, 7, K.liso(('#8a3a2e', '#c0a13a', '#2f4a3a')[k % 3], .4), 'vc', (True, True))
                B.cylinder('steel', q.p(k * .055, -.12, .018), .004, .14, 5, CROMO, 'vc', (True, False))
            u += .36
        elif t == 3:
            cj(B, q, 0, .34, -.01, .012, 0, .006, ACERO, 'frltb', 'steel')
            B.tube('flat', [q.p(0, 0, .01), q.p(0, .10, .01), q.p(.34, .10, .01), q.p(.34, 0, .01)], .008, 5, K.liso('#8a3a2e', .4))
            u += .46
        else:
            B.tube('flat', [q.p(.10 + (.06 + .004 * k) * math.cos(k * .8), (.10 + .004 * k) * math.sin(k * .8), .02) for k in range(20)], .007, 4, K.liso('#26282a', .6))
            u += .32
    q = f.sub(a + .6, .92, .45)
    cj(B, q, -.07, .07, 0, .12, -.12, .14, K.pint('#44606e'), 'fkrlt', 'mp_metal_pintado')
    cj(B, q, -.10, .10, .12, .18, .05, .11, ACERO, 'fkrlt', 'steel')
    for i in range(9):
        x = a + 1.3 + i * (e - a - 1.6) / 9 + r.uniform(-.1, .1)
        if r.random() < .5:
            B.cylinder('flat', f.p(x, .92, r.uniform(.15, .5)), .045, r.uniform(.10, .24), 9, K.liso(r.choice(('#3f5a77', '#8a3a2e', '#c0a13a', '#d9d4c4')), .4), 'vc', (False, True))
        else:
            g = suelto(*[f.p(x, 0, .35)[k] for k in (0, 2)], f.O[1] + .92, r.uniform(0, 3))
            cj(B, g, -.14, .14, 0, r.uniform(.03, .12), -.10, .10, K.liso(r.choice(('#6f7477', '#9c7a50', '#2f3133')), .6), 'fkrlt')
    bulto(B, ctx, f, a, e, 0, .92, 0, .68, 'wood', 'f')


def _taquilla(B, ctx, f, u, col, r):
    c = K.pint(col, r.uniform(.95, 1.03))
    cj(B, f, u, u + .48, .08, 1.85, .02, .50, c, 'frlt', 'mp_metal_pintado')
    cj(B, f, u + .02, u + .46, .11, 1.82, .50, .512, C.gris(c, 1.04), 'frltb', 'mp_metal_pintado')
    for v in (1.55, 1.60, 1.65, .28, .33, .38):
        cj(B, f, u + .12, u + .36, v, v + .012, .512, .516, NEGRO, 'f')
    cj(B, f, u + .38, u + .41, .95, 1.08, .512, .53, CROMO, 'frltb', 'steel')
    cj(B, f, u + .02, u + .46, 0, .08, .05, .46, NEGRO, 'frl')
    bulto(B, ctx, f, u, u + .48, 0, 1.85, 0, .52, 'metal')


def _mueble_manguera(B, f, u):
    """Manguera de aire enrollada en la pared y el cuadro eléctrico."""
    P = [f.p(u + .24 * math.cos(a * .36), 1.55 + .24 * math.sin(a * .36), .06 + .0028 * a) for a in range(53)] + [f.p(u + .2, .9, .08), f.p(u + .3, .5, .07)]
    B.tube('flat', P, .011, 4, K.liso('#8a3a2e', .5))
    cj(B, f, u - .03, u + .03, 1.5, 1.6, 0, .14, ACERO, 'frltb', 'steel')
    q = u + .75
    cj(B, f, q, q + .46, 1.25, 1.85, 0, .14, K.liso('#b9bcb8', .5), 'frltb')
    cj(B, f, q + .05, q + .41, 1.32, 1.78, .14, .15, K.liso('#a9adaa', .5), 'frltb')
    K.rotulo(B, 'risc', f, q + .23, 1.60, .153, .12, .11, dorso=False)
    for k in range(3):
        B.tube('flat', [f.p(q + .12 + .1 * k, 1.85, .03), f.p(q + .12 + .1 * k, 4.1, .03)], .012, 5, K.liso('#b5b2a8', .5))


# ------------------------------------------------------------------------------------------------ la casa baja, cerrada hasta el verano
def casa(B, ctx):
    y, H, r = N.Y_CASA, 2.8, b.azar('int_casa_ja')
    bajo, alto_ = lisa('#b8a38c', mat='mp_gotele'), lisa('#e7dfca', mat='mp_gotele')
    S = Sala(B, ctx, 'casa', y, H, [(-.02, .95, 'mp_gotele', bajo), (.95, H, 'mp_gotele', alto_)], ('mp_rasilla', BARRO), ('mp_lisa', lisa('#e6e0d2')),
             cercos=[(-33.2, -57.55, 1.72, .44, .58), (-36.1, -62.3, 1.66, .74, .50), (-24.45, -63.5, 1.70, .40, .52), (-28.5, -64.75, 1.80, .38, .46)])
    S.roces('casa', .74, .90, 1.4, .6, .15)
    S.zocalillo(.10, 'mp_rasilla', C.gris(BARRO, .88))
    for (f, W), Hs in zip(S.caras, S.hue.values()):
        for a, e, v, w in corta((0, W), (.93, .97), Hs):
            cj(B, f, a, e, v, w, 0, .010, K.enf('#8a6a4f'), 'ftb', 'mp_enfoscado')
    for i in range(7):                                                            # vigas de madera
        x = -35.2 + i * 1.72
        cj(B, suelto(x, -61.1, y), -.07, .07, H - .17, H, -3.66, 3.3, (.72, .58, .48, 1), 'rlb', 'mp_madera', 'lm')
    # hojas de las dos puertas, abiertas contra la pared del zaguán
    for i, u, an, al, alf in S.huecos[:2]:
        f, W = S.caras[i]
        for s in (-1, 1):
            q = f.sub(u + s * an / 2, 0, 0)
            L = .95
            g = Frame(q.p(-s * .065, .02, -1.05), f.W, f.V, tuple(-k * s for k in f.U))
            c = K.pint('#5d2f2b')
            caras = 'fkrltb'
            cj(B, g, 0, L, 0, al - .05, -.02, .02, c, caras, 'mp_metal_pintado')
            for v0, v1 in ((.14, .92), (1.08, al - .20)):
                cj(B, g, .13, L - .13, v0, v1, .02, .032, K.pint('#5d2f2b', .85), 'frltb', 'mp_metal_pintado')
                cj(B, g, .13, L - .13, v0, v1, -.032, -.02, K.pint('#5d2f2b', .85), 'krltb', 'mp_metal_pintado')
    # ---- chimenea en el muro del sur
    f, u = S.pared(-32.6, -57.7)
    br = (1.25, 1.05, .90, 1)
    for a, e in ((u - .78, u - .48), (u + .48, u + .78)):
        cj(B, f, a, e, 0, 1.05, 0, .52, br, 'frl', 'mp_ladrillo', 'lm')
    cj(B, f, u - .78, u + .78, .78, 1.05, 0, .52, br, 'fb', 'mp_ladrillo', 'lm')
    cj(B, f, u - .48, u + .48, .0, .78, .02, .03, (.035, .030, .027, .95), 'f')
    for s in (-1, 1):
        cj(B, f, u + s * .48 - .005, u + s * .48 + .005, 0, .78, .02, .50, (.06, .05, .045, .95), 'r' if s < 0 else 'l')
    cj(B, f, u - .48, u + .48, 0, .09, 0, .62, br, 'ft', 'mp_ladrillo')
    cj(B, f, u - .92, u + .92, 1.05, 1.13, 0, .60, MADERA, 'frltb', 'mp_madera')
    Ca = [(u - .74, 1.13), (u + .74, 1.13), (u + .42, H), (u - .42, H)]
    B.quad_uv('mp_gotele', [f.p(Ca[0][0], Ca[0][1], .50), f.p(Ca[1][0], Ca[1][1], .50), f.p(Ca[2][0], Ca[2][1], .30), f.p(Ca[3][0], Ca[3][1], .30)], Ca, alto_, 'lm')
    for s, (p0, p1) in ((-1, (Ca[0], Ca[3])), (1, (Ca[1], Ca[2]))):
        Q = [f.p(p0[0], p0[1], 0), f.p(p0[0], p0[1], .50), f.p(p1[0], p1[1], .30), f.p(p1[0], p1[1], 0)]
        B.quad_uv('mp_gotele', Q if s < 0 else Q[::-1], [(0, p0[1]), (.5, p0[1]), (.3, p1[1]), (0, p1[1])][::1 if s < 0 else -1], alto_, 'lm')
    K.calca(B, 'aire_negre', f, u, 1.45, .505, .9, .5, .6, trozo=0)
    for i in range(6):                                                            # leña quemada y la pila de al lado
        B.cylinder('flat', f.p(u - .30 + .05 * i, .10 + .05 * (i % 2), .14 + .05 * i), .035, .42, 7, K.liso(('#3a2d24', '#1f1a17')[i % 2], .95), 'vc', (True, True), axis=tuple(f.U[k] * .95 + f.W[k] * .3 * (-1) ** i for k in range(3)))
    for i in range(11):
        B.cylinder('mp_madera', f.p(u - 1.55 + .125 * (i % 5) + .06 * (i // 5 % 2), .06 + .11 * (i // 5), .04), .055, .40, 8, (1.1, .95, .85, 1), 'vc', (False, True), axis=f.W)
    for du, h in ((-.6, .20), (-.35, .28), (.55, .24)):
        B.cylinder('flat', f.p(u + du, 1.13, .28), .05, h, 9, K.liso(('#8a5a3c', '#5a7a86', '#b9a68f')[int(h * 100) % 3], .5), 'vc', (False, True), radius_top=.03)
    bulto(B, ctx, f, u - .80, u + .80, 0, 1.13, 0, .58, 'brick')
    bulto(B, ctx, f, u - 1.62, u - .92, 0, .40, 0, .44, 'wood')
    # ---- muebles con sábanas (en la mitad norte y contra las paredes; el eje de puerta a puerta queda libre)
    sofa = lambda W, D: (lambda u_, w_: .44 + .40 * (1 - _ss(-D / 2 + .16, -D / 2 + .34, w_)) + .17 * max(_ss(W / 2 - .28, W / 2 - .18, abs(u_)) * _ss(-D / 2 + .1, -D / 2 + .3, w_), 0))  # noqa: E731
    f = suelto(-29.6, -64.15, y)
    sabana(B, f, 2.10, .92, sofa(2.10, .92), .05, 'sofa', '#bcb7a9', 14, 8)
    bulto(B, ctx, f, -1.05, 1.05, 0, .50, -.46, .46, 'fabric', 'f')
    bulto(B, ctx, f, -1.05, 1.05, .50, .84, -.46, -.18, 'fabric')
    f = suelto(-26.35, -63.6, y, -.5)
    sabana(B, f, .92, .86, sofa(.92, .86), .05, 'butaca', '#b1ab9b', 8, 7)
    bulto(B, ctx, f, -.46, .46, 0, .55, -.43, .43, 'fabric')
    f = suelto(-29.5, -62.95, y, .03)                                              # mesa baja
    sabana(B, f, 1.05, .55, .40, .09, 'baja', '#b9b4a8', 7, 5)
    bulto(B, ctx, f, -.53, .53, 0, .42, -.28, .28, 'wood')
    f = suelto(-27.0, -58.75, y, .02)                                              # mesa de comedor con las sillas vueltas debajo de la sábana
    al = lambda u_, w_: .76 + .30 * math.exp(-((u_ + .35) ** 2 + (w_) ** 2) / .045) + .26 * math.exp(-((u_ - .42) ** 2 + (w_ + .1) ** 2) / .05)  # noqa: E731
    sabana(B, f, 1.55, .95, al, .05, 'mesa', '#bdb7a8', 14, 9)
    bulto(B, ctx, f, -.78, .78, 0, .80, -.48, .48, 'wood', 'k')
    f, u = S.pared(-35.9, -58.8)
    g = suelto(*[f.p(u, 0, .32)[k] for k in (0, 2)], y, math.pi / 2)
    sabana(B, g, 1.35, .50, .88, .07, 'aparador', '#aeb3ad', 10, 5)
    bulto(B, ctx, g, -.68, .68, 0, .90, -.27, .27, 'wood')
    f = suelto(-25.95, -58.12, y)                                            # lámpara de pie con su pantalla bajo un trapo
    B.cylinder('flat', f.p(0, 0, 0), .15, .03, 12, K.liso('#4a3526', .5), 'vc', (False, True))
    B.tube('flat', [f.p(0, .03, 0), f.p(0, 1.35, 0)], .012, 6, K.liso('#b08a3c', .35))
    sabana(B, f, .36, .36, lambda u_, w_: 1.62 - .25 * math.hypot(u_, w_), 1.05, 'lampara', '#b9b4a6', 5, 5)
    bulto(B, ctx, f, -.16, .16, 0, 1.6, -.16, .16, 'wood')
    # ---- cocina de obra en el rincón noroeste, con la nevera abierta y vacía
    f, u = S.pared(-33.6, -64.7)
    a, e = u - 1.55, u + 1.35
    cj(B, f, a, e, .84, .90, 0, .62, (1.3, 1.25, 1.18, 1), 'frltb', 'mp_terrazo', 'lm')
    cj(B, f, a, e, .0, .84, 0, .56, J.tinta('mp_azulejo', '#d9d2bf'), 'rl', 'mp_azulejo')
    cj(B, f, a, e, .90, 1.50, 0, .012, J.tinta('mp_azulejo', '#e0d8c2'), 'frlt', 'mp_azulejo', 'lm')
    cj(B, f, a + .01, e - .01, .10, .84, 0, .535, (.62, .52, .44, 1), 'frl', 'mp_madera')
    for i in range(4):
        u0 = a + (e - a) * i / 4
        _panel_cocina(B, f, u0 + .02, u0 + (e - a) / 4 - .02, .10, .82, .56)
        if i != 1:
            _panel_cocina(B, f, u0 + .02, u0 + (e - a) / 4 - .02, 1.62, 2.26, .32, caja=True)
    cj(B, f, a + .04, e - .04, 0, .10, 0, .50, NEGRO, 'f')
    cj(B, f, a + .85, a + 1.35, .90, .915, .08, .54, K.liso('#2a2b2d', .3), 'frlt')        # fogones
    for i in range(4):
        B.cylinder('flat', f.p(a + .97 + .26 * (i % 2), .915, .20 + .22 * (i // 2)), .075, .018, 10, NEGRO, 'vc', (False, True))
    cj(B, f, a + 2.0, a + 2.5, .901, .904, .10, .50, (.42, .43, .44, .25), 't', 'steel')
    B.tube('steel', [f.p(a + 2.25, .90, .07), f.p(a + 2.25, 1.14, .07), f.p(a + 2.25, 1.16, .20)], .012, 6, CROMO)
    bulto(B, ctx, f, a, e, 0, .92, 0, .62, 'wood')
    bulto(B, ctx, f, a, e, 1.62, 2.26, 0, .34, 'wood')
    p = f.p(e + .42, 0, .36)
    ctx.prop('fridge_old_01', p[0], p[2], 0.0, y=y)
    # ---- resto: cajas, alfombra enrollada, cuadros, llaves y humedad
    ctx.prop('cardboard_boxes_01', -35.35, -62.75 - .9, 1.5, y=y)
    ctx.prop('tv_old_01', -25.05, -64.35, 0.0, y=y + .46)
    g = suelto(-25.05, -64.35, y)
    cj(B, g, -.42, .42, .40, .46, -.27, .27, MADERA, 'frltb', 'mp_madera')
    for s in (-.38, .38):
        cj(B, g, s - .03, s + .03, 0, .40, -.25, .25, MADERA, 'frl', 'mp_madera')
    bulto(B, ctx, g, -.42, .42, 0, .46, -.27, .27, 'wood')
    f, u = S.pared(-27.85, -64.7)
    for q, rr, col in ((-.6, .088, '#7a3a30'), (-.603, .060, '#a98d76'), (-.606, .034, '#5b2a24')):          # canto enrollado en espiral de dos tonos
        B.cylinder('flat', f.p(u + q, .10, .12), rr, 1.9 - 2 * (q + .6), 18, K.liso(col, .95), 'vc', (True, True), axis=f.U)
    for q in (.0, .75):
        B.cylinder('flat', f.p(u + q, .10, .12), .091, .012, 18, K.liso('#d8cfb8', .8), 'vc', (False, False), axis=f.U)
    bulto(B, ctx, f, u - .6, u + 1.3, 0, .2, .02, .22, 'fabric')
    for (px, pz), du, v, w, h, c in (((-29.6, -64.7), 0, 1.75, 1.0, .68, 'postals'), ((-26.35, -57.9), 0, 1.72, .50, .66, 'revistes'), ((-36.1, -63.4), 0, 1.7, .52, .52, 'palla'), ((-29.9, -57.9), 0, 1.65, .5, .36, 'imants')):
        f, u = S.pared(px, pz)
        cuadro(B, f, u + du, v, w, h, c, '#6b4a30')
    f, u = S.pared(-28.3, -57.7)                                                   # las dos ventanas del sur, con la persiana bajada del todo
    _ventana_bajada(B, f, u, 1.0, 1.5, 1.2)
    f, u = S.pared(-24.95, -57.9)
    _ventana_bajada(B, f, u, 1.35, .7, .7, cortina=False)
    f = suelto(-31.2, -63.72, y)                                                   # medio muro que separa la cocina del salón, con su encimera
    cj(B, f, -.15, .15, 0, .95, -1.03, 1.03, bajo, 'frl', 'mp_gotele', 'lm')
    cj(B, f, -.155, .155, .93, .97, -1.035, 1.035, K.enf('#8a6a4f'), 'frlb', 'mp_enfoscado')
    cj(B, f, -.15, .15, .97, 1.05, -1.03, 1.03, alto_, 'frl', 'mp_gotele', 'lm')
    cj(B, f, -.20, .20, 1.05, 1.10, -1.03, 1.08, (1.3, 1.25, 1.18, 1), 'frltb', 'mp_terrazo', 'lm')
    for s in (-1, 1):
        cj(B, f, *sorted((s * .15, s * .164)), 0, .10, -1.03, 1.044, C.gris(BARRO, .88), 'frlt', 'mp_rasilla')
    bulto(B, ctx, f, -.20, .20, 0, 1.10, -1.03, 1.08, 'brick', 'rl')
    for w, q in ((.35, .0), (.47, .06), (-.62, .03)):
        botella(B, f.p(q, 1.10, w), r)
    ctx.prop('wardrobe_old_01', -24.80, -58.75, -math.pi / 2, y=y)                  # armario y lo que se guarda para el verano
    ctx.prop('mp_bici_nino', -30.25, -58.12, math.pi / 2, y=y)
    ctx.prop('suitcase_old_01', -27.95, -64.28, .06, y=y)
    f, u = S.pared(-27.2, -64.7)
    K.calca(B, 'humitat', f, u, .55, .004, 2.0, .8, .6, trozo=0)
    for x, z, c, s in ((-25.6, -61.3, 'fulles', .9), (-35.0, -61.0, 'fulles', .9), (-30.4, -60.3, 'taca', .5), (-26.2, -60.8, 'papers', .7)):
        K.calca_suelo(B, c, x, y, z, r.uniform(0, 3), .004, s)
    _bombilla(B, -30.0, y + H - .17, -61.2, ctx)                                   # alguien ha entrado y se ha dejado la luz dada: la bombilla del salón y el tubo de la cocina
    tubo_luz(B, ctx, -32.62, y + H, -62.9, (0, 1), 1.25, True, 2600, 4000)
    B.wear.append(dict(t='wet', p=(-25.1, -61.5), y=y, r=(1.0, .9), yaw=0.0, k=.6, s=291))
    B.wear.append(dict(t='dirt', p=(-35.6, -61.0), y=y, r=(1.2, 1.0), yaw=0.0, k=.7, s=292))
    B.probes += [(-33.0, y + 1.5, -61.0), (-27.2, y + 1.5, -61.2)]


def _ventana_bajada(B, f, u, v, W, H, cortina=True):
    """Ventana vista por dentro con la persiana bajada: cerco, dos hojas, lamas con sus rendijas de luz y, si cabe, la cortina recogida."""
    c, h = K.liso('#d9d3c4', .45), W / 2
    B.quad_uv('mp_persiana', [f.p(u - h, v, .006), f.p(u + h, v, .006), f.p(u + h, v + H, .006), f.p(u - h, v + H, .006)], [(0, 0), (W, 0), (W, H), (0, H)], J.tinta('mp_persiana', '#6b4a3c'), 'vc')
    for i, k in enumerate((.10, .31, .36, .58, .83)):                              # por donde no cierra del todo
        a = u - h + .08 + (.17 * i) % (W * .3)
        cj(B, f, a, a + W * (.55, .4, .6, .35, .5)[i], v + H * k, v + H * k + .006, .007, .009, (1.0, .95, .84, .30), 'f', 'emit', 'nb')
    for a, e, v0, v1, w in ((u - h - .07, u - h, v - .05, v + H + .07, .035), (u + h, u + h + .07, v - .05, v + H + .07, .035), (u - h, u + h, v + H, v + H + .07, .035), (u - h, u + h, v - .05, v, .035),
                            (u - h, u - h + .05, v, v + H, .025), (u + h - .05, u + h, v, v + H, .025), (u - .05, u + .05, v, v + H, .028), (u - h + .05, u + h - .05, v, v + .05, .024), (u - h + .05, u + h - .05, v + H - .05, v + H, .024)):
        cj(B, f, a, e, v0, v1, 0, w, c, 'frltb')
    cj(B, f, u - h - .10, u + h + .10, v - .08, v - .05, 0, .10, (1.25, 1.2, 1.1, 1), 'frltb', 'mp_terrazo')
    if cortina:
        y1 = v + H + .16
        B.tube('flat', [f.p(u - h - .28, y1, .09), f.p(u + h + .28, y1, .09)], .012, 6, K.liso('#6b4a30', .45))
        t = J.tinta('mp_lona', '#9a8f78', 1, 0.0)
        for s in (-1, 1):                                                          # la tela, en acordeón contra el cerco
            n, a = 7, u + s * (h + .24)
            P = [f.p(a - s * .045 * i, q, .09 + (.028 if i % 2 else -.028)) for q in (v - .62, y1) for i in range(n + 1)]
            U = [(.06 * i, q) for q in (0, y1 - v + .62) for i in range(n + 1)]
            C_ = [(i, i + 1, i + n + 2, i + n + 1)[::s] for i in range(n)]
            J._malla(B, 'mp_lona', P + P, C_ + [tuple(k + len(P) for k in q[::-1]) for q in C_], U + U, t)


def _panel_cocina(B, f, a, e, v0, v1, w, caja=False):
    c, o = (1.3, 1.1, .92, 1), (1.05, .88, .74, 1)
    if caja:
        cj(B, f, a - .02, e + .02, v0, v1, 0, w - .02, o, 'rltb', 'mp_madera')
    cj(B, f, a, e, v0, v1, w - .02, w, c, 'frltb', 'mp_madera')
    for p, q, r0, r1 in ((a + .05, e - .05, v0 + .05, v0 + .065), (a + .05, e - .05, v1 - .065, v1 - .05), (a + .05, a + .065, v0 + .05, v1 - .05), (e - .065, e - .05, v0 + .05, v1 - .05)):
        cj(B, f, p, q, r0, r1, w, w + .008, o, 'frltb', 'mp_madera')
    B.cylinder('flat', f.p(e - .09, (v0 + .12) if caja else (v1 - .12), w), .014, .025, 8, (.6, .42, .16, .3), 'vc', (False, True), axis=f.W)


def _bombilla(B, x, y, z, ctx=None):
    B.tube('flat', [(x, y, z), (x + .01, y - .55, z)], .004, 4, NEGRO)
    B.cylinder('flat', (x + .01, y - .62, z), .018, .07, 8, NEGRO, 'vc', (True, True))
    B.cylinder('emit' if ctx else 'flat', (x + .01, y - .72, z), .030, .10, 10, (1.0, .84, .60, .8) if ctx else (.72, .72, .68, .1), 'nb' if ctx else 'vc', (True, False), radius_top=.016)
    if ctx:
        F.interior(ctx, (x + .01, y - .78, z), 'local', 1500, 3600)


# ------------------------------------------------------------------------------------------------ bajo del este, en traspaso
def este(B, ctx):
    """Tienda desmontada: escaparates con su tarima, falso techo al que le faltan placas, paneles de lamas, mostrador a medio quitar y obra parada."""
    y, H, r = N.Y_ESTE, 3.2, b.azar('int_este')
    S = Sala(B, ctx, 'este', y, H, [(-.02, H, 'mp_lisa', lisa('#e6dfcc'))], ('mp_terrazo', (1.02, 1.0, .96, 1)), ('mp_lisa', lisa('#b9b6ac')),
             cercos=[(54.05, -57.2, 1.75, .60, .44), (60.0, -58.6, 1.7, .9, .62), (63.6, -49.4, 1.62, .5, .7)], acentos=[((63.6, -52.0), lisa('#deb060')), ((58.5, -58.6), lisa('#deb060'))])
    S.roces('este', .55, 1.0, 1.1, .6, .25)
    S.zocalillo(.08, 'mp_terrazo', (.62, .60, .57, 1))
    yt = y + 2.78
    falta = lambda x, z: (x - 58.4) ** 2 + (z + 54.5) ** 2 < 2.2 or (x - 61.6) ** 2 + (z + 48.4) ** 2 < 1.6 or r.random() < .09  # noqa: E731
    falso_techo(B, ctx, S.ring, yt, 1.2, .6, r, falta, [(57.0, -56.5), (61.0, -56.5), (57.0, -51.0), (61.0, -51.0), (57.0, -46.3), (61.0, -46.3)], [(61.0, -46.3), (57.0, -51.0), (61.0, -56.5), (57.0, -56.5)], 3000)
    for x, z, n in ((57.9, -54.3, 4), (61.4, -48.4, 3)):                           # cables y tubo flexible que asoman
        for k in range(n):
            a = r.uniform(0, 6.3)
            B.tube('flat', [(x + .08 * k, y + H, z), (x + .08 * k + .05 * math.cos(a), yt - .1, z + .05), (x + .08 * k + .2 * math.cos(a), yt - r.uniform(.3, .9), z + .2 * math.sin(a))], .006, 4, K.liso(('#2b2b2c', '#8a6a3c', '#3f5a77', '#c9c6bc')[k % 4], .5))
        B.tube('steel', [(x - .8, y + H - .1, z - 1.2), (x - .3, yt + .12, z - .4), (x - .1, yt - .25, z - .1)], .09, 8, (.62, .62, .62, .5))
    # tarimas de los dos escaparates, con lo que quedó dentro
    for (px, pz), an, _, _ in N.LUCES['este']:
        f, u = S.pared(px + .4, pz)
        cj(B, f, u - an / 2 - .2, u + an / 2 + .2, 0, .36, 0, 1.05, (1.15, 1.0, .88, 1), 'frl', 'mp_madera', 'lm')
        cj(B, f, u - an / 2 - .2, u + an / 2 + .2, .36, .40, 0, 1.08, (1.45, 1.28, 1.12, 1), 'frlt', 'mp_madera', 'lm')
        bulto(B, ctx, f, u - an / 2 - .2, u + an / 2 + .2, 0, .40, 0, 1.08, 'wood')
        g = f.sub(u + an * .22, .40, .55)
        for k in range(3):                                                         # cubos de exposición vacíos
            a, h = -.5 + .46 * k, (.55, .32, .75)[k]
            cj(B, g, a, a + .38, 0, h, -.19, .19, K.liso('#bfbab0', .6, r.uniform(.92, 1.04)), 'fkrlt')
            cj(B, g, a - .004, a + .384, 0, .03, -.194, .194, K.liso('#6f6a60', .7), 'fkrlt')
    for (px, pz), cel in zip((N.LUCES['este'][0][0], N.LUCES['este'][1][0]), ('traspas', 'lloguer')):
        o = J.pano(N.obra(B, ctx), N.obra(B, ctx).cuerpos_ja['bajos'], (px, pz))
        K.rotulo(B, cel, o.fr, o.u - .75, y + 1.65, -.117, .80, .56, dorso=True)
    # tabique de media tienda (trazado: x 56,55…60,45, z −50,6)
    f = suelto(58.5, -50.6, y)
    cj(B, f, -1.95, 1.95, 0, 2.6, -.036, .036, K.liso('#c9c4b6', .5), 'frlkt', 'flat', 'lm')
    for q in (f.sub(0, 0, .036), C.reves(f, 0, -.036)):
        _lamas(B, q, -1.93, 1.93, .22, 2.56, r)
        cj(B, q, -1.95, 1.95, 0, .22, 0, .012, K.liso('#8f8a7d', .5), 'ft')
    bulto(B, ctx, f, -1.95, 1.95, 0, 2.6, -.056, .056, 'wood', 'fk')
    for u0, v, w in ((-1.4, 1.7, .06), (-.6, 1.3, .06), (.5, 1.9, .06), (1.5, 1.5, .06), (-.3, 1.5, -.06), (1.1, 1.9, -.06)):    # ganchos que nadie quitó
        B.tube('steel', [f.p(u0, v, w), f.p(u0, v, w * 4.5), f.p(u0, v + .03, w * 4.8)], .004, 4, CROMO)
    # paredes: panel de lamas al este con baldas, alicatado a medio picar al norte, probador al fondo
    f, u = S.pared(63.5, -53.5)
    _lamas(B, f, u - 3.6, u + 2.4, .30, 2.10, r, '#3f8389')
    for a, v, L in ((-3.3, 1.0, 1.2), (-3.3, 1.45, 1.2), (-1.3, 1.15, 1.2), (.4, 1.58, 1.2)):
        cj(B, f, u + a, u + a + L, v, v + .02, .03, .36, K.liso('#d9d6cc', .4), 'frltb')
    f, u = S.pared(61.9, -58.5)
    cj(B, f, u - 1.6, u + 1.2, 0, 1.9, 0, .020, J.tinta('mp_azulejo', '#c9d2cf'), 'frlt', 'mp_azulejo', 'lm')
    _hoja(B, f, u - 2.9, .80, 2.03, '#c9c7bd')
    K.calca(B, 'escrostonat', f, u - .2, 1.6, .024, 1.3, 1.1, .9, trozo=0)
    f, u = S.pared(57.0, -58.5)
    for k in range(3):                                                             # somieres de estantería apoyados
        cj(B, f.sub(0, 0, .05 + .05 * k), u - .9 + .12 * k, u + .15 + .12 * k, .01, 2.05, 0, .03, K.liso(('#b9bcbc', '#a9adad', '#c9cbcb')[k], .45), 'frlt')
    bulto(B, ctx, f, u - .9, u + .45, 0, 2.0, 0, .2, 'metal')
    K.calca(B, 'humitat', f, u + 1.6, .5, .004, 1.8, .8, .7, trozo=0)
    # mostrador arrancado, con la caja vacía y los cables fuera
    f = suelto(61.6, -46.4, y, .25)
    cj(B, f, -1.1, 1.1, 0, .98, -.28, .28, K.liso('#8fa0a2', .4), 'fkrl', 'flat', 'lm')
    for u0 in (-.37, .37):
        cj(B, f, u0 - .004, u0 + .004, .04, .96, -.283, .283, NEGRO, 'fk')
    cj(B, f, -1.11, 1.11, 0, .09, -.285, .285, K.liso('#3b3d3f', .5), 'fkrl')
    cj(B, f, -1.16, 1.16, .98, 1.02, -.34, .34, (1.35, 1.18, 1.0, 1), 'fkrltb', 'mp_madera', 'lm')
    cj(B, f, .25, .85, .12, .86, .281, .286, NEGRO, 'f')
    bulto(B, ctx, f, -1.16, 1.16, 0, 1.02, -.34, .34, 'wood', 'fk')
    B.colliders[-1]['shoot'] = True                                                # está girado y ja_juego.paran no lo reconocía: las balas lo cruzaban
    # el muro del sur, a medio trasdosar: perfiles, lana, tubo corrugado y las dos primeras placas
    f, u = S.pared(61.0, -44.7)
    _trasdosado(B, f, u - 2.50, u + 2.45, 2.76, r)
    f = suelto(61.15, -57.72, y, .03)                                              # mesa de obra sobre borriquetas
    cj(B, f, -1.05, 1.05, .78, .80, -.36, .36, (1.5, 1.3, 1.05, 1), 'fkrltb', 'mp_madera', 'lm')
    for s_ in (-.72, .72):
        cj(B, f, s_ - .035, s_ + .035, .71, .78, -.34, .34, CLARA, 'fkrlb', 'mp_madera')
        for w0 in (-.30, .30):
            for q in (-.20, .20):
                B.tube('mp_madera', [f.p(s_ + q, 0, w0 * 1.08), f.p(s_ + q * .1, .74, w0)], .024, 4, CLARA)
    bulto(B, ctx, f, -1.05, 1.05, 0, .80, -.36, .36, 'wood', 'f')
    for u0, w0, R, h, c in ((-.80, -.10, .085, .19, '#c9c6ba'), (-.60, .08, .085, .19, '#5f8f94'), (-.83, .16, .065, .12, '#b5683f')):        # botes de pintura
        B.cylinder('flat', f.p(u0, .80, w0), R, h, 12, K.liso(c, .4), 'vc', (False, False))
        B.cylinder('flat', f.p(u0, .80 + h - .006, w0), R + .004, .006, 12, K.liso('#a9adae', .35), 'vc', (False, True))
    cj(B, f.sub(.62, .80, .10), -.02, .40, 0, .045, -.03, .03, K.liso('#c9a22e', .4), 'fkrlt')                             # nivel, rollos y espátula
    for u0, c in ((-.28, '#d9d6cc'), (-.14, '#d9d6cc'), (-.21, '#4d6f86')):
        B.cylinder('flat', f.p(u0, .80 + (.05 if c[1] == '4' else 0), -.16), .065, .05, 12, K.liso(c, .6), 'vc', (False, True))
    p = f.p(.30, .80, -.12)
    ctx.prop('toolbox_01', p[0], p[2], .25, y=p[1])
    p = f.p(.82, .80, -.16)
    ctx.prop('radio_old_01', p[0], p[2], -.3, y=p[1])
    ctx.prop('cement_sacks_01', 54.72, -57.95, .06, y=y)
    ctx.prop('hand_truck_01', 54.55, -45.05, math.pi, y=y)
    ctx.prop('shelf_metal_01', 63.27, -47.28, -math.pi / 2, y=y)
    for v, z, a, h in ((.43, -47.45, .36, .24), (.92, -47.05, .30, .20), (1.41, -47.36, .42, .26)):
        carton(B, suelto(63.27, z, y + v, -math.pi / 2 + .1 * a), -a / 2, a / 2, 0, h, -.17, .17, r)
    f, u = S.pared(53.8, -48.42)                                                   # cuadro eléctrico abierto junto a la puerta, con su canaleta
    cj(B, f, u - .17, u + .17, 1.35, 1.85, 0, .09, K.liso('#d6d3ca', .45), 'frltb')
    cj(B, f, u - .14, u + .14, 1.39, 1.81, .09, .092, K.liso('#3a3c3e', .6), 'f')
    for i in range(8):
        cj(B, f, u - .12 + .06 * (i % 4), u - .07 + .06 * (i % 4), 1.45 + .18 * (i // 4), 1.55 + .18 * (i // 4), .092, .115, K.liso('#e2dfd6' if i != 5 else '#a8423a', .4), 'frltb')
    cj(B, f, u - .03, u + .03, 1.85, 2.78, 0, .03, K.liso('#dedbd2', .45), 'frl')
    for (x, z), c, v, a, h in (((63.6, -50.3), 'mapa_costa', 1.62, 1.05, .75), ((55.1, -44.6), 'platja_avis', 1.65, .42, .56)):       # lo que dejó la tienda en las paredes
        f, u = S.pared(x, z)
        K.rotulo(B, c, f, u, v, .005, a, h, dorso=False, tinte=(.85, .83, .78))
    # obra parada: escalera, cubos, sacos, placas en el suelo y plástico
    f = suelto(62.75, -54.6, y, .5)
    al = K.liso('#c2c5c6', .35)
    for s_ in (-1, 1):
        for u0 in (-.24, .24):
            B.tube('steel', [f.p(u0, 0, s_ * .48), f.p(u0 * .7, 1.72, s_ * .05)], .018, 4, al)
        for k in range(1, 6):
            t = k / 6
            cj(B, f, -.24 + .07 * t, .24 - .07 * t, 1.72 * t - .012, 1.72 * t + .012, s_ * (.48 - .43 * t) - .035, s_ * (.48 - .43 * t) + .035, al, 'fkrltb', 'steel')
    cj(B, f, -.2, .2, 1.71, 1.74, -.11, .11, al, 'fkrltb', 'steel')
    bulto(B, ctx, f, -.26, .26, 0, 1.7, -.48, .48, 'metal')
    for x, z, c, h in ((62.9, -50.4, '#d9d6cc', .30), (63.1, -50.9, '#b9bdbd', .30)):                                     # dos cubos de pasta, tapados
        B.cylinder('flat', (x, y, z), .13, h, 14, K.liso(c, .5), 'vc', (False, False), radius_top=.15)
        B.cylinder('flat', (x, y + h - .03, z), .158, .035, 14, K.liso('#e6e3d8', .4), 'vc', (False, True))
        B.tube('steel', [(x - .16 * math.cos(a), y + h - .04 - .11 * math.sin(a), z + .02 - .16) for a in [math.pi * k / 6 for k in range(7)]], .003, 3, CROMO)
    ctx.prop('mp_cubo_obra', 62.5, -49.9, .8, y=y)
    from lvl import int_casa as IC
    for i, (x, z, a) in enumerate(((62.9, -57.4, .1), (62.85, -57.35, .2), (62.95, -56.75, 1.5))):
        IC.blando(B, 'flat', suelto(x, z, y + (.15 if i == 1 else 0), a), .62, .15, .40, .05, K.liso('#b5ab98', .9), 2, .02)
    bulto(B, ctx, suelto(62.9, -57.1, y), -.35, .35, 0, .3, -.6, .6, 'fabric')
    for i in range(7):
        x, z = 57.9 + r.uniform(-.9, .9), -54.4 + r.uniform(-.8, .8)
        g = suelto(x, z, y, r.uniform(0, 3))
        L = r.uniform(.25, .6)
        cj(B, g, -L, L * r.uniform(.3, 1), .002, .016, -.3, r.uniform(-.1, .3), K.enf('#dedbd0'), 'fkrlt', 'mp_enfoscado')
    ctx.prop('cardboard_boxes_01', 62.7, -48.3, 1.5, y=y)
    ctx.prop('mp_palet', 56.1, -57.4, .1, y=y)
    for i in range(3):
        g = suelto(56.1, -57.4, y + .145 + .30 * i, .1 + .05 * i)
        carton(B, g, -.5 + .1 * i, .45, 0, .295, -.34, .34 - .05 * i, r)
    bulto(B, ctx, suelto(56.1, -57.4, y, .1), -.6, .6, 0, 1.0, -.4, .4, 'wood', 'f')
    # pasillo de servicio: conducciones, cuadro y carteles viejos
    g = Frame((56.2, y, -41.7), (0, 0, -1), (0, 1, 0), (1, 0, 0))
    for v, c, rr in ((2.05, '#c9c6bc', .022), (1.98, '#b3713f', .011), (1.93, '#b3713f', .011)):
        B.tube('flat', [g.p(-.1, v, .03), g.p(2.6, v, .03)], rr, 6, K.liso(c, .4))
    cj(B, g, .9, 1.4, 1.25, 1.80, 0, .09, K.liso('#d2d0c8', .5), 'frltb')
    K.rotulo(B, 'risc', g, 1.15, 1.52, .093, .12, .11, dorso=False)
    K.calca(B, 'xorro_a', g, 2.1, 1.5, .004, .5, 1.3, .7, trozo=0)
    for x, z, c, s_ in ((55.9, -47.6, 'papers', 1.2), (59.6, -53.9, 'papers', .9), (60.4, -49.6, 'taca', .9), (57.2, -43.0, 'fulles', .9), (56.6, -52.5, 'burilles', .7), (59.3, -46.9, 'taca', .7)):
        K.calca_suelo(B, c, x, y, z, r.uniform(0, 3), .004, s_)
    B.wear.append(dict(t='wet', p=(54.9, -47.0), y=y, r=(1.0, .9), yaw=0.0, k=.6, s=391))
    B.wear.append(dict(t='dirt', p=(58.0, -54.2), y=y, r=(1.7, 1.5), yaw=0.0, k=.8, s=392))
    B.probes += [(58.4, y + 1.5, -48.2), (59.0, y + 1.5, -55.6), (57.2, y + 1.5, -43.0)]


def _trasdosado(B, f, a, e, H, r):
    """Pared a medio forrar con placa de yeso: raíles, montantes cada 60 cm, lana a la vista en dos huecos, tubo corrugado con sus cajas y dos placas puestas."""
    gal, pl = K.liso('#a7acae', .38), K.liso('#9dab9c', .92)
    for v0 in (0, H - .04):
        cj(B, f, a, e, v0, v0 + .04, 0, .05, gal, 'ftb')
    n = int(round((e - a) / .6))
    U = [a + .02 + (e - a - .04) * i / n for i in range(n + 1)]
    for u in U[4:] + U[:1]:
        cj(B, f, u - .018, u + .018, .04, H - .04, .0, .047, gal, 'frl')
        cj(B, f, u + .010, u + .018, .04, H - .04, .047, .048, C.gris(gal, .6), 'f')
    for k in (0, 1):                                                              # placas con su junta encintada y la pasta
        u0, u1 = U[2 * k], U[2 * k + 2]
        cj(B, f, u0 + .002, u1 - .002, .012, 2.60, .048, .061, pl, 'frlt', 'flat', 'lm')
        for u in (u1, (u0 + u1) / 2):
            cj(B, f, u - (.055 if u == u1 else .02), u + (.055 if u == u1 and k == 0 else .0 if u == u1 else .02), .05, 2.56, .061, .0645, K.enf('#ece8dc'), 'f', 'mp_enfoscado')
    for i in (5, 6):                                                              # rollos de lana entre montantes
        if i + 1 < len(U):
            t = 2.55 if i == 5 else 1.35
            cj(B, f, U[i] + .02, U[i + 1] - .02, .04, t, 0, .04, K.enf('#a8925e'), 'ft', 'mp_enfoscado')
            for v in (.62, 1.24, 1.9):
                if v < t:
                    cj(B, f, U[i] + .02, U[i + 1] - .02, v, v + .012, .04, .041, K.liso('#7d6636', 1.0), 'f')
    for u, v1, c in ((U[4] + .18, .38, '#3c3f42'), (U[4] + .30, 1.18, '#8c8f8e'), (U[-1] - .22, 1.18, '#3c3f42')):
        B.tube('flat', [f.p(u + .03, H + .25, .03), f.p(u + .02 * r.uniform(-1, 1), H * .7, .034), f.p(u + .03, v1 + .3, .03), f.p(u, v1 + .06, .03)], .011, 5, K.liso(c, .7))
        cj(B, f, u - .045, u + .045, v1 - .03, v1 + .06, 0, .05, K.liso('#b5562f', .5), 'frltb')
        cj(B, f, u - .035, u + .035, v1 - .02, v1 + .05, .0502, .051, NEGRO, 'f')


def construir(B, ctx):
    N.obra(B, ctx)                                                                 # las fachadas, declaradas: de ellas salen los huecos
    for fn in (bar, taller, casa, este):
        t = B.tri_count
        fn(B, ctx)
        print(f'[interiores] {fn.__name__}: {B.tri_count - t} triángulos')
