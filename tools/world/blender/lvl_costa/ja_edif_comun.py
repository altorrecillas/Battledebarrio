"""Lo que las casas del Barri de Jaén necesitan encima del motor de la plaza (pz_edif_comun y pz_viste, que no se tocan). De importación.

    from . import ja_edif_comun as J
    O = J.Obra(B, ctx)                                                       # igual que pz_edif_comun.Obra: parte, cuerpo, vecino, luego, levanta
    c = O.parte('6112209CF2461S_part1', alto=6.4, n=2, color='#efe7d6', teja='dos', zocalo='piedra', cerradas=.9)
    O.luego(lambda O: J.viste(O, c, clave='209', cable=True))                # lo de pz_viste.fachada con los valores de este barrio
    O.levanta()

Claves que suma `cuerpo` a las de pz_edif_comun.DEF: lejos (True: ventanas y teja baratas, para lo que queda a más de 40 m), cerradas (0 a 1:
parte de las persianas bajadas del todo; es invierno y la mitad de las casas son de verano), zocalo (uno de ZOCALOS: 'pintado', 'piedra',
'aplacado', 'azulejo', 'ladrillo', 'tirolesa', 'gres' o 'lavado'), zocalo_h, zocalo_col, reja_col (reja en los bajos), teja_tinte, sofito (color
del canto y del vientre del alero), marco_p (hondura de las ventanas), teja_fina (bocas con canto: aleros que se ven a menos de 4 m),
teja_ring (planta convexa del tejado cuando la del cuerpo tiene entrantes), edad (cómo ha envejecido la fachada: un nombre de EDADES o un dict con
lo que cambie; solo con mat en PINTADAS), franjas ([(x, z, color)]: en la pared que pasa por ese punto, desde ahí en adelante la casa va de ese
color; los bajos, que cada tienda pintó el suyo).

Paredes pintadas: mat='mp_cal' (cal a brocha), 'mp_raspado' (monocapa raspado) o 'mp_repinte' (pintura que salta), con color y edad propios. Son más claras
que mp_enfoscado, que por debajo de 1 de tinte no llega a más de 0,66: en él todos los cremas y blancos rotos se quedaban en el mismo gris.
Tipos de hueco nuevos en `extra`: 'g' admite {'tipo': 'hojas' | 'basculante' | 'enrollable'}.

Piezas sueltas (fr: marco de la pared, u a la derecha visto desde fuera, v cota sobre el mar, w hacia fuera):
  tejado(B, ring, y, …)                  a dos, a cuatro o a las aguas que se digan, sobre cualquier planta convexa
  faldon, bocateja, caballete            sus piezas: plano de teja, tejas del borde con su boca y cumbrera
  chimenea(B, x, z, y0, alto, tipo)      'capucha', 'ladrillo' o 'tubo'
  balaustrada(B, [(x, y, z), …])         de balaustres torneados, con sus machones
  arcada(B, fr, u0, u1, v0, v1, arcos)   lienzo con arcos; lobulos=n y ladrillo=… para el arco lobulado con rosca
  porche(O, fr, u0, u1, fondo, y, alto)  arcos o pilares por delante y tejadillo
  celosia_hormigon, contadores_tapia, cable_alero, bajante_charco, zocalo, azotea(O, c), hojarasca, regado
Nada de esto choca salvo que lo diga. Los charcos van al mapa de desgaste (B.wear) y salen también con make_wear.py.
"""
import copy
import functools
import json
import math
import os
import sys
from types import SimpleNamespace

import numpy as np

import matlib
from lvl import geo
from lvl.geo import Frame

from . import _LIGEROS
from . import base as b
from . import carpinteria as K
from . import entorno as E
from . import pz_edif_comun as C
from . import pz_paleta as P
from . import pz_viste as V

C.T_TEJA, C.T_CHAPA, C.T_CIERRE = 'mp_teja', 'mp_ondulada', 'mp_persiana'      # en este mapa, directamente las ligeras
_n = sys.modules.get(__package__ + '.level')
if _n and _n.F.id == 'mp_jaen' and not _n.F.cambia:                              # mientras la ficha no lo diga
    _n.F.cambia = _LIGEROS

# fachadas que se repiten en el barrio, zócalos y metales
MUROS = dict(hueso='#ede8dc', arena='#e3d8c2', trigo='#dcc49a', vainilla='#e5c97a', melocoton='#e3b48f', salmon='#d9a98c', ocre='#c99a55', calabaza='#d98a4e', gris='#a6a6a8', cal='#f0ede4')
TEJA = (1.28, 1.16, 1.02, 1.0)                                                  # tinte: la teja mixta es más naranja y limpia que la árabe vieja
E_TEJA = .62                                                                    # escala de la textura: una teja cada 19 cm
GRANATE, TURQUESA, BLANCO = '#6b3a36', '#6fa59d', '#ece9e1'
PROPIAS = dict(lejos=False, cerradas=.72, zocalo=None, zocalo_h=.9, zocalo_col=None, reja_col=None, teja_tinte=None, teja_fina=False, teja_ring=None, sofito='#e9e4d8', marco_p=.15, edad=None, franjas=())


PINTADAS = ('mp_cal', 'mp_raspado', 'mp_repinte')
# cómo envejece cada casa. pie: hasta dónde sube la humedad (m) y pie_k cuánto mancha; sal: salitre encima de la marca; corona: lo que escurre del remate (m) y
# su fuerza; sol: lo que se come la pintura por arriba; manto: manchas anchas y suaves; tapados: pintadas cubiertas a rodillo con otro bote; remiendos: parches
# de cemento; rozas: la regata de un tubo, sin pintar; vierte: churretes bajo los vierteaguas; grietas: las que salen de la esquina de una ventana
_EDAD = dict(pie=.5, pie_k=.5, sal=0.0, corona=.35, corona_k=.3, sol=.05, manto=.05, tapados=0, remiendos=0, rozas=0, vierte=1.0, grietas=.05)
EDADES = dict(cuidada=dict(pie=.34, pie_k=.36, corona=.18, corona_k=.15, vierte=.5, manto=.03, grietas=0), salitre=dict(pie=1.25, pie_k=.75, sal=.25, corona=.25, remiendos=1), lluvia=dict(pie=.42, pie_k=.45, corona=1.35, corona_k=.55, vierte=1.6),
              obra=dict(pie=.5, pie_k=.5, remiendos=3, rozas=2, grietas=.25), repintada=dict(pie=.62, pie_k=.5, tapados=3, remiendos=1), sol=dict(pie=.35, pie_k=.40, sol=.22, corona=.2, manto=.09))
_MEDIAS = {}


def tinta(mat, c, k=1.0, a=1.0):
    """Tinte de COLOR_0 para que `mat` quede, de media, del color c ('#rrggbb'). Vale para cualquier material del proyecto."""
    if not _MEDIAS:
        T = json.load(open(os.path.join(b.RAIZ, 'public', 'assets', 'env', 'textures', 'materials.json')))
        _MEDIAS.update({m: q['avg'] for m, q in T.get('materials', T).items() if isinstance(q, dict) and q.get('avg')})
    m = P.MEDIA.get(mat) or _MEDIAS.get(mat) or matlib.FLAT.get(mat) or (.6, .6, .6)
    return (*(min(2.6, v * k / max(q, .02)) for v, q in zip(b.hexa(c)[:3], m)), a)


def pared(mat, c, k=1.0):
    """Como `tinta`, pero si el color es más claro de lo que da el material baja entero y no canal a canal: un crema sale crema y no gris."""
    t = tinta(mat, c, k)
    m = max(1.0, *t[:3])
    return (t[0] / m, t[1] / m, t[2] / m, 1.0)


def _malla(B, mat, pts, caras, uvs, col, suave=True):
    """base.malla sin recortar el tinte a 1 (la teja lo lleva por encima)."""
    B.bucket(mat, 'vc', geo.cell_of(*(sum(p[j] for p in pts) / len(pts) for j in (0, 2)))).add_shared(pts, caras, [[uvs[i] for i in t] for t in caras], col, suave)
    B.tri_count += sum(len(t) - 2 for t in caras)


# ------------------------------------------------------------------------------------------------ tejado
def faldon(B, p0, p1, s1, s0, tinte=TEJA, modo='lm'):
    """Un agua de teja. p0 → p1: la línea del alero de izquierda a derecha vista desde fuera; s1, s0: los puntos de arriba sobre p1 y p0 (s0 == s1 en
    un triángulo). La hilera corre pendiente arriba."""
    U = np.subtract(p1, p0)
    L = np.linalg.norm(U)
    U = U / L
    H = np.subtract(s0, p0)
    V_ = H - U * H.dot(U)
    V_ = V_ / np.linalg.norm(V_)
    P_ = [p0, p1, s1] + ([s0] if math.dist(s0, s1) > .02 else [])
    T = [(float(np.subtract(p, p0).dot(U)) * E_TEJA, float(np.subtract(p, p0).dot(V_)) * E_TEJA) for p in P_]
    B.quad_uv('mp_teja', [tuple(float(k) for k in p) for p in P_], T, tinte, modo)


def bocateja(B, p0, p1, sube, tinte=TEJA, paso=.205, r=.082, asoma=.05, dentro=.30, clave=0, k0=0.0, k1=0.0, canto=False):
    """Las cobijas de la última hilera, con su boca: lo que da relieve al borde del tejado. p0 → p1: el alero, de izquierda a derecha visto desde fuera.
    sube: pendiente (metros que gana por metro hacia dentro). k0, k1: metros que se deja sin teja en cada punta. canto: el grueso del barro (solo si se ve a menos de 4 m)."""
    L = math.dist(p0, p1)
    U = tuple((q - p) / L for p, q in zip(p0, p1))
    N = (-U[2], 0.0, U[0])                                                        # hacia fuera
    f = math.hypot(1, sube)
    S = (-N[0] / f, sube / f, -N[2] / f)                                          # pendiente arriba
    A = (N[0] * sube / f, 1 / f, N[2] * sube / f)                                 # perpendicular al faldón
    n = max(1, int((L - k0 - k1) / paso))
    rr = b.azar('boca', clave, round(p0[0], 1), round(p0[2], 1))
    seg = 4
    arc = [(math.cos(math.pi * (1 - j / seg)), math.sin(math.pi * (1 - j / seg))) for j in range(seg + 1)]
    bocas = ((.034, .025, .020, .95), (.115, .098, .080, .95), (.15, .13, .105, .95))   # vacía, o tomada con mortero
    for i in range(n):
        u = k0 + (i + .5) * (L - k0 - k1) / n + rr.uniform(-.008, .008)
        k = rr.uniform(.72, 1.12)
        c = (tinte[0] * k, tinte[1] * k * rr.uniform(.94, 1.05), tinte[2] * k, 1)
        a, sal = rr.uniform(.92, 1.06), asoma + rr.uniform(-.012, .014)
        en = lambda x, y, s: tuple(p0[j] + U[j] * (u + x) + A[j] * (y - .012) + S[j] * s for j in range(3))  # noqa: E731, B023
        B0 = [en(x * r * a, y * r * a, -sal) for x, y in arc]
        B1 = [en(x * r * a * .92, y * r * a * .92, dentro) for x, y in arc]
        t0 = rr.uniform(0, 2)
        _malla(B, 'mp_teja', B0 + B1, [(j, j + 1, seg + 2 + j, seg + 1 + j) for j in range(seg)],
                [(t0 + j * .022, 0) for j in range(seg + 1)] + [(t0 + j * .022, .18) for j in range(seg + 1)], c)
        g = .80 if canto else .98
        for j in range(seg if canto else 0):                                     # la boca: hueco oscuro con el canto de barro
            x0, y0, x1, y1 = *arc[j], *arc[j + 1]
            B.quad_uv('mp_teja', [en(x0 * r * a * g, y0 * r * a * g, -sal), en(x1 * r * a * g, y1 * r * a * g, -sal), B0[j + 1], B0[j]], [(0, 0), (.02, 0), (.02, .01), (0, .01)], C.gris(c, 1.05), 'vc')
        B.poly('flat', [en(x * r * a * g, y * r * a * g, -sal + .004) for x, y in arc[::-1]], rr.choice(bocas), 'vc')


def caballete(B, p, q, tinte=TEJA, r=.115, paso=.36, clave=0):
    """Tejas de cumbrera o de limatesa, de p (abajo) a q, montadas unas sobre otras."""
    L = math.dist(p, q)
    if L < .4:
        return
    D = tuple((e - a) / L for a, e in zip(p, q))
    h = math.hypot(D[0], D[2])
    X = (-D[2] / h, 0.0, D[0] / h)
    Y = (X[1] * D[2] - X[2] * D[1], X[2] * D[0] - X[0] * D[2], X[0] * D[1] - X[1] * D[0])
    if Y[1] < 0:
        X, Y = tuple(-k for k in X), tuple(-k for k in Y)
    n, seg = max(1, int(L / paso + .5)), 4
    rr = b.azar('cumbre', clave, round(p[0], 1), round(p[2], 1))
    for i in range(n):
        s0, s1 = L * i / n - .03, L * (i + 1) / n + .02
        k = rr.uniform(.75, 1.10)
        c = (tinte[0] * k, tinte[1] * k, tinte[2] * k, 1)
        en = lambda s, j, rad, dy: tuple(p[m] + D[m] * s + X[m] * math.cos(math.pi * j / seg) * rad + Y[m] * (math.sin(math.pi * j / seg) * rad + dy) for m in range(3))  # noqa: E731
        A, Z = [en(s0, j, r * 1.06, -.035) for j in range(seg + 1)], [en(s1, j, r * .92, -.045) for j in range(seg + 1)]
        C0 = math.dist(A[0], Z[0])
        t0 = rr.uniform(0, 2)
        cara = [(j, j + 1, seg + 2 + j, seg + 1 + j) for j in range(seg)]
        # el sentido de giro depende de hacia dónde va la cumbre: se comprueba con la primera cara
        n0 = np.cross(np.subtract(A[2], A[1]), np.subtract(Z[2], A[1]))
        if n0[1] < 0:
            cara = [f[::-1] for f in cara]
        _malla(B, 'mp_teja', A + Z, cara, [(t0 + j * .05, 0) for j in range(seg + 1)] + [(t0 + j * .05, C0 * E_TEJA) for j in range(seg + 1)], c)
        if i in (0, n - 1):
            Q = (A if i == 0 else Z)
            m = np.cross(np.subtract(Q[1], Q[0]), np.subtract(Q[2], Q[0]))
            fuera = -np.array(D) if i == 0 else np.array(D)
            B.poly('flat', Q if m.dot(fuera) > 0 else Q[::-1], (.30, .27, .23, .9), 'vc')


# ------------------------------------------------------------------------------------------------ el motor, con lo del barrio
class Obra(C.Obra):
    def cuerpo(self, nombre, ring, **k):
        mias = {q: k.pop(q) for q in list(k) if q in PROPIAS}
        mias = {**PROPIAS, **mias}
        k.setdefault('luces', 0.0)
        k.setdefault('zoc', None)
        k.setdefault('sucio', .7)
        k.setdefault('tinte_cub', (1.05, .78, .62, 1))
        c = super().cuerpo(nombre, ring, **k)
        c.__dict__.update(mias)
        if c.mat == 'mp_enfoscado':
            c.tinte = K.enf(c.color)                                              # el color tal cual: de día no hace falta avivarlo como en la plaza de noche
        if c.mat in PINTADAS:
            c.tinte = pared(c.mat, c.color)
            e = c.edad if isinstance(c.edad, dict) else dict(base=c.edad)
            if c.teja:                                                            # bajo un alero la lluvia no toca el remate
                e = {**e, 'corona_k': min(.10, e.get('corona_k', .1)), 'corona': .2}
            c.edad = SimpleNamespace(**{**_EDAD, **EDADES.get(e.get('base'), {}), **{q: v for q, v in e.items() if q != 'base'}})
        return c

    def _macizo(self, c):
        """El de pz_edif_comun para casas a las que no se entra por él (c.interior va aparte), con la pared envejecida de `muro_vivido`."""
        if c.mat not in PINTADAS or c.lejos or c.interior:
            return super()._macizo(c)
        B, n = self.B, len(c.ring)
        c.visto, mano = [], {}
        for k, h in enumerate(c.extra):
            if isinstance(h[0], tuple):
                i, u = self.cerca(c, h[0])
                h = (i, u, *h[1:])
            mano.setdefault(self.arista(c, h[0]), []).append((k, h))
        for j, q in enumerate(c.puerta if isinstance(c.puerta, list) else [c.puerta] if c.puerta else []):
            i, u = self.cerca(c, q) if isinstance(q, tuple) else (self.arista(c, q), 'c')
            mano.setdefault(i, []).append((100 + j, (i, u, 'p', 1.0, None, None)))
        for i in range(n):
            p, q = c.ring[i], c.ring[(i + 1) % n]
            if math.dist(p, q) < .05:
                continue
            fr, W = b.marco(p, q)
            H = self._huecos(c, i, fr, W, mano.get(i, ()))
            tr = [] if i in c.quita else self.tramos(c, fr, W)
            c.visto.append((i, fr, W, tr))
            for u0, u1, base in tr:
                if u1 - u0 < .04:
                    continue
                m = max(1, int((u1 - u0) / 3.0))
                us = [u0 + (u1 - u0) * k / m for k in range(m + 1)] if base is None else [u0, u1]
                S = [self.suelo(*[fr.p(u, 0, .25)[k] for k in (0, 2)]) if base is None else base for u in us]
                abajo = [(u, s - (b.ENTERRADO + .1 if base is None else .1)) for u, s in zip(us, S)]
                sv = lambda u: float(np.interp(u, us, S))  # noqa: E731, B023
                hs = [h for h in H if h.u0 > u0 + .06 and h.u1 < u1 - .06 and h.v1 < c.cima - .1 and (h.v0 > max(sv(h.u0), sv(h.u1)) + (.35 if h.auto and h.tipo == 'v' else -.6))]
                cortes = [u0] + [u for u, _ in self._franjas(c, fr, W) if u0 + .3 < u < u1 - .3 and not any(h.u0 - .1 < u < h.u1 + .1 for h in hs)] + [u1]
                en = lambda u: float(np.interp(u, *zip(*abajo)))  # noqa: E731, B023
                for a, e in zip(cortes, cortes[1:]):
                    ab = [(a, en(a))] + [q for q in abajo if a + .01 < q[0] < e - .01] + [(e, en(e))]
                    muro_vivido(B, self._de_color(c, fr, W, (a + e) / 2), fr, ab, c.cima, [h for h in hs if a < (h.u0 + h.u1) / 2 < e], a, e, list(zip(us, S)) if base is None else None, (c.id, i, round(a, 1)))
                if c.choca:
                    ar = c.cima if c.azotea else c.cima + c.topa
                    pol = [(u0, abajo[0][1])] + abajo[1:-1] + [(u1, abajo[-1][1]), (u1, ar), (u0, ar)]
                    C.col_muro(B, fr, W, pol, [(h.u0, h.v0, h.u1, h.v1) for h in hs if h.tipo == 'x'])
                for h in hs:
                    self._hueco(self._de_color(c, fr, W, (h.u0 + h.u1) / 2), fr, W, h, 0.0)
        if c.cubierta:
            self._cubierta(c)

    @staticmethod
    def _franjas(c, fr, W):
        out = []
        for x, z, col in c.franjas:
            dx, dz = x - fr.O[0], z - fr.O[2]
            u, w = dx * fr.U[0] + dz * fr.U[2], dx * fr.W[0] + dz * fr.W[2]
            if abs(w) < .6 and -.5 < u < W + .5:
                out.append((u, col))
        return sorted(out)

    def _de_color(self, c, fr, W, u):
        col = [k for v, k in self._franjas(c, fr, W) if v <= u]
        if not col:
            return c
        c = copy.copy(c)
        c.color, c.tinte = col[-1], pared(c.mat, col[-1])
        return c

    def _jambas(self, fr, h, p, col, alf=True, mat='mp_enfoscado'):
        c = self.__dict__.get('_de')
        if c is not None and c.mat in PINTADAS and mat == 'mp_enfoscado':
            mat, col = c.mat, C.gris(c.tinte, .94)
        super()._jambas(fr, h, p, col, alf, mat)

    # ---------------------------------------------------------------- huecos
    def _hueco(self, c, fr, W, h, grueso):
        self._de = c
        if h.tipo in 'vb':
            return self._ventana(c, fr, h)
        if h.tipo == 'g' and h.o.get('tipo'):
            return porton(self.B, fr, h, h.o['tipo'], h.o.get('color', '#8d9193'), C.gris(c.tinte, .92), clave=(c.id, round(h.u0, 1)), mat=c.mat if c.mat in PINTADAS else 'mp_enfoscado')
        return super()._hueco(c, fr, W, h, grueso)

    def _ventana(self, c, fr, h):
        """Ventana con fondo: cerco, vidrio, persiana de lamas a la altura que toque y vierteaguas. Lejos, lo mismo en plano."""
        B, r = self.B, b.azar('ventana_ja', c.id, round(fr.u0 + h.u0, 2), round(h.v0, 2), fr.O[0])
        p, W, H = c.marco_p, h.u1 - h.u0, h.v1 - h.v0
        liso_ = C.gris(c.tinte, .93) if c.mat == 'mp_enfoscado' else (.80, .79, .76, 1)
        carp = h.o.get('carp', c.carp)
        baja = h.o.get('baja')
        if baja is None:
            baja = 1.0 if r.random() < c.cerradas else r.choice((0.0, .25, .45, .7, .9))
        if not c.persiana:
            baja = 0.0
        self._jambas(fr, h, p, liso_, h.tipo == 'v')
        k, m, f = K.liso(carp, .45), 2 if W > .85 else 1, .052
        if c.lejos:
            C.quad(B, 'flat', fr, h.u0, h.v0, h.u1, h.v1, -p, k)
            if baja < .95:
                top = h.v1 - H * baja
                for j in range(m):
                    a, e = h.u0 + W * j / m + f, h.u0 + W * (j + 1) / m - f
                    B.quad_uv('glass', [fr.p(a, h.v0 + f, -p + .02), fr.p(e, h.v0 + f, -p + .02), fr.p(e, top, -p + .02), fr.p(a, top, -p + .02)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, r.choice(C.VIDRIOS)), 'nb')
            if baja:
                C.quad(B, 'mp_persiana', fr, h.u0 + .01, h.v1 - H * baja + (.02 if baja > .98 else 0), h.u1 - .01, h.v1, -p + .05, tinta('mp_persiana', c.persiana, r.uniform(.9, 1.0)))
        else:
            z = -p
            if baja < .97:
                for a, e, v0, v1 in ((h.u0, h.u1, h.v0, h.v0 + f), (h.u0, h.u1, h.v1 - f, h.v1)):
                    B.box_frame('flat', fr, a, e, v0, v1, z - .02, z + .028, k, 'vc', 'ftb')
                for j in range(m + 1):
                    u = h.u0 + W * j / m
                    a, e = max(h.u0, u - f / (1 if j in (0, m) else 1.3)), min(h.u1, u + f / (1 if j in (0, m) else 1.3))
                    B.box_frame('flat', fr, a, e, h.v0 + f, h.v1 - f, z - .02, z + (.028 if j != 1 or m == 1 else .034), k, 'vc', 'frl')
                B.quad_uv('glass', [fr.p(h.u0 + f, h.v0 + f, z + .008), fr.p(h.u1 - f, h.v0 + f, z + .008), fr.p(h.u1 - f, h.v1 - f, z + .008), fr.p(h.u0 + f, h.v1 - f, z + .008)],
                          [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, r.choice(C.VIDRIOS)), 'nb')
            if baja > .02:
                K.persiana_ventana(B, fr.sub(h.u0 + .006, h.v0 + .012), W - .012, H - .012, baja, c.persiana, (c.id, round(h.u0, 2), round(h.v0, 1)), z + .052)
                if baja > .6:                                                     # las lamas son «flat», que no para balas: sin esto el disparo desaparecía sin dejar marca
                    L = (H - .012) * baja
                    q = fr.p((h.u0 + h.u1) / 2, h.v1 - L, z + .050)
                    B.collider_obox([round(w, 3) for w in q], [round(W - .02, 3), round(L, 3), .02], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'plastic', False, True)
        if h.tipo == 'v':
            if c.lejos:
                B.box_frame('mp_hormigon', fr, h.u0 - .04, h.u1 + .04, h.v0 - .05, h.v0 + .006, -.02, .045, (1.5, 1.46, 1.4, 1), 'vc', 'ft')
            else:                                                                 # piedra artificial con goterón y algo de caída
                a, e, y = h.u0 - .045, h.u1 + .045, h.v0 + .004
                s = (1.45, 1.40, 1.32, 1)
                Q = lambda *q: [fr.p(*t) for t in q]  # noqa: E731
                B.quad_uv('mp_hormigon', Q((h.u0, y - .008, .055), (h.u1, y - .008, .055), (h.u1, y + .012, -p + .02), (h.u0, y + .012, -p + .02)), [(0, 0), (W, 0), (W, .2), (0, .2)], s, 'vc')
                B.box_frame('mp_hormigon', fr, a, e, y - .052, y - .008, 0, .055, s, 'vc', 'ftblr')

    # ---------------------------------------------------------------- tejado a dos o a cuatro aguas
    def _cubierta(self, c):
        if c.teja == 'alero':
            c.teja = None
            super()._cubierta(c)
            c.teja = 'alero'
            return self._alero(c)
        return super()._cubierta(c)

    def _alero(self, c):
        """Faldón corto de teja por delante de un muro con azotea detrás. El peto sobresale por encima."""
        v, y = c.vuelo, c.cima - .34
        con = {i for i, fr, W, tr in c.visto if tr and W >= .3 and tr[0][2] is None and (not c.caras or self.rumbo(fr) in c.caras or i in tuple(c.caras))}
        for i, fr, W, tr in c.visto:
            if i in con:
                o = next(q for q in V.panos(self, c) if q.i == i)
                tejadillo(self.B, fr, 0, W, y, v, c.pend, c.teja_tinte or TEJA, c.sofito, k0=o.k0 if (i + 1) % len(c.ring) in con else None, k1=o.k1 if (i - 1) % len(c.ring) in con else None, detalle=not c.lejos, clave=(c.id, i))

    def _teja(self, c):
        ring = c.teja_ring or c.ring
        k = b.azar('teja', c.id).uniform(.90, 1.06)
        t = c.teja_tinte or TEJA
        c.cumbre = tejado(self.B, ring, c.alero, c.vuelo, c.pend, c.teja, (t[0] * k, t[1] * k, t[2] * k, 1), (c.mat, c.tinte), c.sofito, lejos=c.lejos, fina=c.teja_fina, clave=c.id, choca=c.choca, pie=max(.004, c.alero - c.cima + .004))
        if c.teja_ring:
            b.tapa(self.B, C.MAT_CUB, [c.ring], c.alero - .02, c.tinte_cub, 'lm')


# ------------------------------------------------------------------------------------------------ paredes que han vivido
@functools.lru_cache(maxsize=None)
def _nudo(s, i, j):
    return b.azar('manto', s, i, j).random()


def ruido2(x, y, s=0):
    """Ruido suave de 0 a 1, repetible. Una celda por unidad."""
    i, j = math.floor(x), math.floor(y)
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    return (_nudo(s, i, j) * (1 - f) + _nudo(s, i + 1, j) * f) * (1 - g) + (_nudo(s, i, j + 1) * (1 - f) + _nudo(s, i + 1, j + 1) * f) * g


def _rodillo(r, u, v, w, h):
    """Contorno de una pintada tapada a rodillo: pasadas de 23 cm que no acaban a la misma altura."""
    n = max(3, int(w / .23 + .5))
    lo, hi = [v - h / 2 + r.uniform(-.06, .05) for _ in range(n)], [v + h / 2 + r.uniform(-.05, .07) for _ in range(n)]
    X = [u - w / 2 + w * i / n + (r.uniform(-.015, .015) if 0 < i < n else 0) for i in range(n + 1)]
    P_ = []
    for i in range(n):
        P_ += [(X[i] + .004, lo[i]), (X[i + 1] - .004, lo[i] + r.uniform(-.008, .008))]
    for i in reversed(range(n)):
        P_ += [(X[i + 1] - .004, hi[i]), (X[i] + .004, hi[i] + r.uniform(-.008, .008))]
    return P_


def _pegote(r, u, v, rx, ry, n=30):
    """Contorno de un parche de mortero dado con la llana: ni redondo ni cuadrado."""
    f1, f2, g = r.uniform(0, 6.3), r.uniform(0, 6.3), r.uniform(-.25, .25)
    P_ = []
    for i in range(n):
        a = 2 * math.pi * (i + r.uniform(-.28, .28)) / n
        q = 1 + .20 * math.sin(2 * a + f1) + .15 * math.sin(3 * a + f2) + .07 * math.sin(7 * a + f1 * 2) + r.uniform(-.055, .055)
        x, y = (math.copysign(abs(t) ** .80, t) for t in (math.cos(a), math.sin(a)))
        P_.append((u + rx * q * (x + g * y), v + ry * q * y))
    P_ = [tuple(.25 * P_[i - 1][j] + .5 * P_[i][j] + .25 * P_[(i + 1) % n][j] for j in (0, 1)) for i in range(n)]
    out = []                                                    # con treinta puntos el borde salía a tramos rectos: se redondea entre punto y punto y se le da el temblor de la llana
    for i in range(n):
        a, p, q, e = (P_[(i + k) % n] for k in (-1, 0, 1, 2))
        for t in (0, 1 / 3, 2 / 3):
            m = [(2 * p[j] + (q[j] - a[j]) * t + (2 * a[j] - 5 * p[j] + 4 * q[j] - e[j]) * t * t + (3 * p[j] - a[j] - 3 * q[j] + e[j]) * t ** 3) / 2 for j in (0, 1)]
            k = .0045 * math.sin((i + t) * 1.9 + f1) + .003 * math.sin((i + t) * 3.7 + f2)
            d = math.hypot(m[0] - u, m[1] - v) or 1
            out.append((m[0] + (m[0] - u) / d * k, m[1] + (m[1] - v) / d * k))
    return out


def _parches(c, r, u0, u1, hs, sv, top):
    """[(contorno, material, tinte)] de lo que se ha ido tapando en un paño: nunca sobre un hueco, el zócalo, el remate u otro parche."""
    e, out, cajas, alto = c.edad, [], [(h.u0, h.v0, h.u1, h.v1) for h in hs], (c.zocalo_h if c.zocalo else 0.0) + .10
    cajas += [(u0, c.y + c.pb + k * c.piso - .06, u1, c.y + c.pb + k * c.piso + .14) for k in range(c.n - 1)]     # la imposta
    for h in hs:                                                # a los lados de una puerta van el timbre y el buzón: ahí no se tapa nada
        if h.v1 - h.v0 > 1.7:
            cajas += [(h.u0 - .42, h.v0 + 1.0, h.u0, h.v0 + 1.7), (h.u1, h.v0 + 1.0, h.u1 + .42, h.v0 + 1.7)]
    L = u1 - u0

    def cabe(P_, aire=.10):
        k = (min(p[0] for p in P_), min(p[1] for p in P_), max(p[0] for p in P_), max(p[1] for p in P_))
        if k[0] < u0 + .12 or k[2] > u1 - .12 or k[1] < max(sv(k[0]), sv(k[2])) + alto or k[3] > top - .22:
            return False
        if any(k[0] < q[2] + aire and k[2] > q[0] - aire and k[1] < q[3] + aire and k[3] > q[1] - aire for q in cajas):
            return False
        cajas.append(k)
        return True
    veces = lambda n: int(n * min(1.0, L / 9) + r.random())  # noqa: E731
    def gris_():
        """Mortero con un resto de la pintura de la casa: el parche nuevo es gris, el de hace años ya ha cogido color."""
        g, k = pared('mp_enfoscado', r.choice(('#b3ab9b', '#beb5a4', '#a8a294'))), r.uniform(.15, .6)
        m = sum(c.tinte[:3]) / 3
        return (*(min(1.0, a * (1 - k) + a * k * (v / m) ** .8 * 1.05) for a, v in zip(g, c.tinte[:3])), 1.0)
    if L < 1.6:
        return out
    for _ in range(veces(e.rozas)):                                              # la regata del tubo: sube recta y a veces dobla hacia una caja
        for _ in range(14):
            u, w, v0 = r.uniform(u0 + .3, u1 - .3), r.uniform(.08, .13), 0
            v0 = sv(u) + alto + r.uniform(.02, .5)
            v1 = min(top - .30, v0 + r.uniform(1.2, 2.6))
            if v1 - v0 < .8:
                continue
            # los dos cantos ondulan despacio, como los deja la paleta, y los cabos van redondeados
            f, m = [r.uniform(0, 99) for _ in range(4)], max(6, int((v1 - v0) / .09))
            z = lambda q, t: .030 * (ruido2(t * 3.1 + f[q], f[q], 21) - .5) + .012 * (ruido2(t * 11 + f[q], f[q], 22) - .5)  # noqa: E731, B023
            V_ = [v0 + (v1 - v0) * i / m for i in range(m + 1)]
            izq, der = [(u - w / 2 + z(0, v), v) for v in V_], [(u + w / 2 + z(1, v), v) for v in V_]
            izq[0], der[0] = (izq[0][0] + .022, v0 - .012), (der[0][0] - .022, v0 - .015)
            if r.random() < .6:                                                  # dobla hacia una caja
                d, a = r.choice((-1, 1)), r.uniform(.5, 1.4)
                k = max(4, int(a / .09))
                A_ = [w / 2 + a * i / k for i in range(1, k + 1)]
                arriba, abajo = [(u + d * t, v1 + z(2, t)) for t in A_], [(u + d * t, v1 - w + z(3, t)) for t in A_]
                if d > 0:
                    P_ = izq[::-1][1:] + [q for q in der if q[1] < v1 - w - .03] + abajo + arriba[::-1] + [(u - w / 2 + .02, v1)]
                else:
                    P_ = der[:-1] + [(u + w / 2 - .02, v1)] + arriba + abajo[::-1] + [q for q in izq[::-1] if q[1] < v1 - w - .03]
            else:
                P_ = izq[::-1] + der
            if cabe(P_, .07):
                out.append((P_, 'mp_enfoscado', gris_()))
                break
    for _ in range(veces(e.tapados)):
        for _ in range(14):
            w, h = r.uniform(.9, 2.3), r.uniform(.45, 1.0)
            u = r.uniform(u0 + .2 + w / 2, u1 - .2 - w / 2) if L > w + .5 else 0
            P_ = _rodillo(r, u, sv(u) + r.uniform(1.0, 1.75), w, h) if u else None
            if P_ and cabe(P_):
                k, d = r.choice((.84, .90, 1.06, .94)), r.uniform(.03, .22)        # el mismo color «a ojo»
                g = sum(c.tinte[:3]) / 3
                out.append((P_, c.mat, (*(min(1.0, (v * (1 - d) + g * d) * k) for v in c.tinte[:3]), 1.0)))
                break
    for _ in range(veces(e.remiendos)):
        for _ in range(14):
            rx, ry = r.uniform(.10, .32), r.uniform(.09, .24)
            if r.random() < .5 and hs:                                            # los parches salen junto a los huecos y al pie
                h = r.choice(hs)
                u, v = r.choice((h.u0 - rx - .14, h.u1 + rx + .14)), r.uniform(h.v0, h.v1)
            else:
                u = r.uniform(u0 + rx, u1 - rx)
                v = sv(u) + alto + ry * 1.3 + abs(r.gauss(0, .9))
            P_ = _pegote(r, u, v, rx, ry)
            if cabe(P_):
                out.append((P_, 'mp_enfoscado', gris_()))
                break
    return out


def muro_vivido(B, c, fr, abajo, cima, hs, u0, u1, suelo, clave):
    """Un paño con su vejez dentro, en colores por vértice y en piezas encajadas a hueso (nada pegado delante): la humedad que sube del suelo con su marca,
    lo que escurre del remate, la pintura comida por el sol, las pintadas tapadas y los parches de cemento. suelo: [(u, cota)] de la acera, o None si el
    paño arranca del tejado del vecino."""
    e, r = c.edad, b.azar('edad', clave)
    sv = (lambda u: float(np.interp(u, *zip(*suelo)))) if suelo else (lambda u: -1e9)
    en = lambda u: float(np.interp(u, *zip(*abajo)))  # noqa: E731
    piel = _parches(c, r, u0, u1, hs, sv, cima) if suelo else []
    s_ = lambda u: fr.p(u, 0, 0)[0] + fr.p(u, 0, 0)[2] * .83  # noqa: E731
    sube = lambda u: max(.08, e.pie * (.40 + 1.2 * ruido2(s_(u) / 1.25, 0, 1)))  # noqa: E731
    cae = lambda u: max(.10, e.corona * (.25 + 1.5 * ruido2(s_(u) / .85, 0, 2)))  # noqa: E731

    def vejez(p):
        """(multiplicador rgb, salitre 0–1) en un punto del paño."""
        u, v = p
        s = s_(u)
        k = [1 + e.manto * (2 * ruido2(s / 2.3, v / 1.7, 3) - 1)] * 3
        mete = lambda q, t: [a * (1 - t + o * t) for a, o in zip(k, q)]  # noqa: E731, B023
        t = (cima - v) / cae(u)
        if t < 1:
            k = mete((.58, .575, .545), float(np.interp(t, (0, .25, 1), (1, .75, 0))) * e.corona_k * (.35 + 1.0 * ruido2(s / .5, 0, 4)))
        sal = 0.0
        if suelo:
            a = v - sv(u)
            if e.sol:
                f = min(1.0, max(0.0, a / max(.5, cima - sv(u)))) * min(1.0, (cima - v) / .5 + .25)
                k = [q * (1 + .5 * e.sol * f) for q in k]
            t = a / sube(u)
            if t < 1.15:
                k = mete((.60, .565, .50), float(np.interp(t, (0, .4, .85, 1.0, 1.15), (1, .88, .66, .30, 0))) * e.pie_k)
            if a < .30:
                k = mete((.58, .50, .41), .5 * (1 - max(0, a) / .30))              # lo que salpica la lluvia en la acera
            sal = e.sal * float(np.interp(t, (.75, 1.05, 1.5), (0, 1, 0))) * (.25 + .6 * ruido2(s / .45, v / .3, 5))
        return k, sal

    def color(base, p):
        k, sal = vejez(p)
        g = sum(base[:3]) / 3
        m = e.sol * min(1.0, max(0.0, (p[1] - sv(p[0])) / 5)) if suelo else 0.0
        return [min(1.0, ((v * (1 - m) + g * m) * q) * (1 - sal * .55) + .93 * sal * .55) for v, q in zip(base[:3], k)] + [1.0]

    # contorno con vértices donde la mancha cambia: si no, el degradado de una esquina se estira de punta a punta
    def filas(u):
        out = [cima - .05, cima - cae(u) * .45, cima - cae(u) * 1.05] if e.corona_k > .2 else [cima - .5]
        if suelo:
            h, g = sube(u), sv(u)
            out += [g + .03, g + h * .42, g + h * .88, g + h * 1.16] + ([g + h * 1.5] if e.sal else [])
        return sorted(out)
    n = max(1, int(round((u1 - u0) / .95)))
    X = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
    lado = lambda u: [(u, v) for v in filas(u) if en(u) + .05 < v < cima - .03]  # noqa: E731
    borde = [(x, en(x)) for x in X] + lado(u1) + [(x, cima) for x in X[::-1]] + lado(u0)[::-1]
    R = []
    for h in hs:
        q = [v for v in filas(h.u0) if h.v0 + .05 < v < h.v1 - .05 and suelo and v < sv(h.u0) + sube(h.u0) * 1.6]
        R.append([(h.u0, h.v0), (h.u1, h.v0)] + [(h.u1, v) for v in q] + [(h.u1, h.v1), (h.u0, h.v1)] + [(h.u0, v) for v in q[::-1]])
    cajas = [(h.u0 - .07, h.v0 - .07, h.u1 + .07, h.v1 + .07) for h in hs]
    pts = []
    for i, x in enumerate(X[1:-1]):
        F_ = filas(x)
        lo, hi = (sv(x) + sube(x) * 1.2 if suelo else en(x)), cima - (cae(x) if e.corona_k > .2 else .5)
        m = max(0, int((hi - lo) / 1.35))
        for v in F_ + [lo + (hi - lo) * (k + (.35 if i % 2 else .7)) / m for k in range(m)]:
            if en(x) + .05 < v < cima - .04 and not any(q[0] < x < q[2] and q[1] < v < q[3] for q in cajas):
                pts.append((x, v))
    for P_, _, _ in piel:
        if pts:
            A = np.array(pts)
            d = b.dentro_anillos([P_], A[:, 0], A[:, 1])
            lejos_ = np.min([np.hypot(A[:, 0] - q[0], A[:, 1] - q[1]) for q in P_], 0) > .06
            pts = [p for p, a, l_ in zip(pts, d, lejos_) if not a and l_]
    celda = geo.cell_of(*(sum(fr.p(u, 0, 0)[j] for u in (u0, u1)) / 2 for j in (0, 2)))

    def pinta(mat, anillos, sueltos, base):
        p2, tris = b.triangula(anillos, sueltos)
        if not tris:
            return
        b.malla(B, mat, [fr.p(*p) for p in p2], tris, [(fr.u0 + p[0], fr.O[1] + p[1]) for p in p2], base, 'lm', celda=celda)
        col = [color(base, p) for p in p2]
        B.bucket(mat, 'lm', celda).col[-12 * len(tris):] = [float(v) for t in tris for i in t for v in col[i]]
    pinta(c.mat, [borde] + R + [P_ for P_, _, _ in piel], pts, c.tinte)
    for P_, mat, t in piel:
        pinta(mat, [P_ if b.area(P_) > 0 else P_[::-1]], [], t)


def _recorta(Q, f):
    """La parte del polígono convexo Q donde f(p) ≥ 0 (f lineal)."""
    out = []
    for p, q in zip(Q, Q[1:] + Q[:1]):
        a, e = f(p), f(q)
        if a >= -1e-9:
            out.append(p)
        if (a > 1e-9 and e < -1e-9) or (a < -1e-9 and e > 1e-9):
            t = a / (a - e)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def tejado(B, ring, y, vuelo=.4, pend=.32, tipo='cuatro', tinte=TEJA, muro=('mp_enfoscado', (.9, .88, .84, 1)), sofito='#e9e4d8', lejos=False, fina=False, clave=0, choca=True, aguas=None, pie=.14):
    """Tejado sobre cualquier planta convexa: cada arista con agua sube `pend` y las aguas se cortan donde se encuentran. tipo 'cuatro': todas las aristas;
    'dos': solo las que van a lo largo (las demás quedan de hastial); aguas: índices a mano. y: la cota del alero. pie: cuánto baja el hastial por debajo del alero. Devuelve la cota de la cumbrera."""
    R = b.limpia([tuple(map(float, p)) for p in ring], .05)
    R = R if b.area(R) > 0 else R[::-1]
    n = len(R)
    D_ = [((R[(i + 1) % n][0] - R[i][0]), (R[(i + 1) % n][1] - R[i][1])) for i in range(n)]
    D_ = [(x / math.hypot(x, z), z / math.hypot(x, z)) for x, z in D_]
    N = [(dz, -dx) for dx, dz in D_]
    if aguas is None:
        d = E._obb(R)[1]
        aguas = list(range(n)) if tipo == 'cuatro' else [i for i in range(n) if abs(D_[i][0] * d[0] + D_[i][1] * d[1]) > .75]
    S = set(aguas)
    vu = [vuelo if i in S else min(vuelo, .16) for i in range(n)]
    of = [N[i][0] * R[i][0] + N[i][1] * R[i][1] + vu[i] for i in range(n)]
    O_ = []
    for i in range(n):                                                           # vértice i: corte de las aristas i − 1 e i, ya voladas
        (a, c), (e, g) = N[i - 1], N[i]
        k = a * g - c * e
        O_.append(((of[i - 1] * g - c * of[i]) / k, (a * of[i] - of[i - 1] * e) / k) if abs(k) > .02 else (R[i][0] + N[i][0] * vu[i], R[i][1] + N[i][1] * vu[i]))
    d_ = lambda i, p: of[i] - N[i][0] * p[0] - N[i][1] * p[1]  # noqa: E731
    alza = lambda p: pend * min(d_(i, p) for i in S)  # noqa: E731
    f3 = lambda p, dy=0.0: (p[0], y + alza(p) + dy, p[1])  # noqa: E731
    can, sof, cima, tris, pts = K.enf(sofito, .92), K.enf(sofito), y, [], []
    for i in sorted(S):
        Q = O_[:]
        for j in S - {i}:
            Q = _recorta(Q, lambda p, j=j: d_(j, p) - d_(i, p))  # noqa: B023
            if len(Q) < 3:
                break
        if len(Q) < 3 or abs(b.area(Q)) < .05:
            continue
        o, U, f = O_[(i + 1) % n], (-D_[i][0], -D_[i][1]), math.hypot(1, pend)
        P3 = [(p[0], y + pend * d_(i, p), p[1]) for p in Q]
        T = [(((p[0] - o[0]) * U[0] + (p[1] - o[1]) * U[1]) * E_TEJA, d_(i, p) * f * E_TEJA) for p in Q]
        cima = max([cima] + [p[1] for p in P3])
        if np.cross(np.subtract(P3[1], P3[0]), np.subtract(P3[2], P3[0]))[1] < 0:
            P3, T = P3[::-1], T[::-1]
        B.quad_uv('mp_teja', P3, T, tinte, 'lm')
        tris += [(len(pts), len(pts) + k, len(pts) + k + 1) for k in range(1, len(P3) - 1)]
        pts += P3
        p0, p1 = O_[(i + 1) % n], O_[i]
        L = math.dist(p0, p1)
        B.quad_uv('mp_enfoscado', [(p0[0], y - .12, p0[1]), (p1[0], y - .12, p1[1]), (p1[0], y, p1[1]), (p0[0], y, p0[1])], [(0, 0), (L, 0), (L, .12), (0, .12)], can, 'vc')
        if lejos:
            continue
        bocateja(B, (p0[0], y, p0[1]), (p1[0], y, p1[1]), pend, tinte, clave=(clave, i), canto=fina)
        for p, q in zip(Q, Q[1:] + Q[:1]):                                       # cumbrera y limatesas
            for j in S:
                if j > i and abs(d_(i, p) - d_(j, p)) < 1e-3 and abs(d_(i, q) - d_(j, q)) < 1e-3 and math.dist(p, q) > .4:
                    a, e = sorted((p, q), key=lambda t: d_(i, t))
                    caballete(B, (a[0], y + pend * d_(i, a) + .03, a[1]), (e[0], y + pend * d_(i, e) + .03, e[1]), tinte, clave=(clave, i, j))
    E._cara(B, 'mp_enfoscado', [(p[0], y - .12, p[1]) for p in O_], O_, sof, 'vc', arriba=False)
    for k in range(n):                                                           # hastiales
        if k in S:
            continue
        for (a, e), fuera in (((R[(k + 1) % n], R[k]), False), ((O_[(k + 1) % n], O_[k]), True)):
            s = {0.0, 1.0}
            for i in S:
                for j in S:
                    if i < j:
                        g0, g1 = d_(i, a) - d_(j, a), d_(i, e) - d_(j, e)
                        if g0 * g1 < 0:
                            s.add(g0 / (g0 - g1))
            M = [(a[0] + (e[0] - a[0]) * t, a[1] + (e[1] - a[1]) * t) for t in sorted(s)]
            L = [math.dist(a, p) for p in M]
            if not fuera:
                W = L[-1]
                B.quad_uv(muro[0], [(a[0], y - pie, a[1]), (e[0], y - pie, e[1])] + [f3(p, -.02) for p in M[::-1]], [(0, 0), (W, 0)] + [(u, pie + alza(p)) for u, p in zip(L[::-1], M[::-1])], muro[1], 'lm')
                continue
            for p, q, u, w in zip(M, M[1:], L, L[1:]):
                B.quad_uv('mp_enfoscado', [f3(p, -.12), f3(q, -.12), f3(q), f3(p)], [(u, 0), (w, 0), (w, .12), (u, .12)], can, 'vc')
                i0, i1 = ((x[0] - N[k][0] * vu[k], x[1] - N[k][1] * vu[k]) for x in (p, q))
                B.quad_uv('mp_enfoscado', [f3(i0, -.12), f3(i1, -.12), f3(q, -.12), f3(p, -.12)], [(u, 0), (w, 0), (w, .16), (u, .16)], sof, 'vc')
                if not lejos:
                    g = .06
                    a3, e3 = sorted((f3((x[0] - N[k][0] * g, x[1] - N[k][1] * g), .02) for x in (p, q)), key=lambda t: t[1])
                    caballete(B, a3, e3, tinte, .085, .34, (clave, k, round(u, 1)))
    if choca and tris:
        b.col_tris(B, pts, tris, 'tile')
    return cima


def tejadillo(B, fr, u0, u1, v, vuelo, pend=.34, tinte=TEJA, sofito='#e9e4d8', k0=None, k1=None, detalle=True, clave=0, canto=.10, fina=False):
    """Tejadillo adosado: arranca a la cota v en la pared y baja hacia fuera `vuelo` metros. k0, k1: inglete de las esquinas (None: acabado a escuadra)."""
    ca = vuelo * pend
    a0, a1 = u0 - (vuelo * k0 if k0 else 0), u1 + (vuelo * k1 if k1 else 0)
    p0, p1 = fr.p(a0, v - ca, vuelo), fr.p(a1, v - ca, vuelo)
    faldon(B, p0, p1, fr.p(u1, v, 0), fr.p(u0, v, 0), tinte)
    col, W = K.enf(sofito, .94), a1 - a0
    B.quad_uv('mp_enfoscado', [fr.p(a0, v - ca - canto, vuelo), fr.p(a1, v - ca - canto, vuelo), p1, p0], [(0, 0), (W, 0), (W, canto), (0, canto)], col, 'vc')
    B.quad_uv('mp_enfoscado', [fr.p(u0, v - ca - canto, 0), fr.p(u1, v - ca - canto, 0), fr.p(a1, v - ca - canto, vuelo), fr.p(a0, v - ca - canto, vuelo)], [(0, 0), (W, 0), (W, vuelo), (0, vuelo)], col, 'vc')
    for k, u, s in ((k0, u0, 0), (k1, u1, 1)):
        if k is None:
            T = [fr.p(u, v - ca - canto, 0), fr.p(u, v - ca - canto, vuelo), fr.p(u, v - ca, vuelo), fr.p(u, v, 0)]
            B.quad_uv('mp_enfoscado', T if s else T[::-1], [(0, 0), (vuelo, 0), (vuelo, canto), (0, ca + canto)][::1 if s else -1], col, 'vc')
    if detalle:
        bocateja(B, p0, p1, pend, tinte, clave=clave, canto=fina)


# ------------------------------------------------------------------------------------------------ puertas grandes
def porton(B, fr, h, tipo, color='#8d9193', jamba=(.8, .79, .76, 1), p=.16, clave=0, mat='mp_enfoscado'):
    """Portón de garaje o de nave en el hueco h. tipo: 'hojas' (dos de chapa con nervios y su puertecilla), 'basculante' (paneles) o 'enrollable'."""
    for a, e in (((h.u0, h.v0), (h.u0, h.v1)), ((h.u0, h.v1), (h.u1, h.v1)), ((h.u1, h.v1), (h.u1, h.v0))):
        B.quad_uv(mat, [fr.p(*a, 0), fr.p(*a, -p), fr.p(*e, -p), fr.p(*e, 0)], [(0, a[1]), (p, a[1]), (p, e[1] + .01), (0, e[1] + .01)], jamba, 'vc')
    B.box_frame('mp_hormigon', fr, h.u0, h.u1, h.v0 - .05, h.v0, -p - .08, .005, (1.1, 1.06, 1.0, 1), 'vc', 'ft')         # umbral: sin él se veía el hueco del muro entre la acera y el cierre
    W, H, f = h.u1 - h.u0, h.v1 - h.v0, fr.sub(h.u0, h.v0, -p)
    c, osc = K.pint(color), K.pint(color, .72)
    if tipo == 'enrollable':
        K.persiana_enrollable(B, f, W, H, 1.0, 'lamas', color, clave=clave)
        return
    B.quad_uv('mp_metal_pintado', [f.p(0, 0, 0), f.p(W, 0, 0), f.p(W, H, 0), f.p(0, H, 0)], [(0, 0), (W, 0), (W, H), (0, H)], c, 'lm')
    r = b.azar('porton', clave)
    if tipo == 'basculante':
        n = max(2, int(H / .52))
        for i in range(n):
            a, e = H * i / n, H * (i + 1) / n
            B.box_frame('mp_metal_pintado', f, .06, W - .06, a + .012, e - .012, 0, .022, C.gris(c, r.uniform(.95, 1.03)), 'vc', 'ftb')
    else:
        m = max(2, 2 * int(W / 1.9 + .5)) if W > 2.2 else 2
        for i in range(m):                                                       # cada hoja: bastidor, travesaño y chapa nervada
            a, e = W * i / m + .012, W * (i + 1) / m - .012
            for u0, u1, v0, v1 in ((a, a + .05, .04, H - .03), (e - .05, e, .04, H - .03), (a + .05, e - .05, .04, .10), (a + .05, e - .05, H - .09, H - .03), (a + .05, e - .05, H * .52, H * .52 + .06)):
                B.box_frame('mp_metal_pintado', f, u0, u1, v0, v1, 0, .035, osc, 'vc', 'frltb')
            x = a + .05 + .09
            while x < e - .10:
                B.box_frame('mp_metal_pintado', f, x, x + .035, .10, H - .09, 0, .016, c, 'vc', 'frl')
                x += .135
        u = W / 2 + .10
        B.box_frame('flat', f, u, u + .035, 1.0, 1.16, .035, .045, K.ACERO, 'vc', 'frltb')
        B.tube('flat', [f.p(u + .018, 1.12, .045), f.p(u + .018, 1.12, .085), f.p(u + .12, 1.12, .085)], .010, seg=5, color=K.ACERO)
        for i in (0, m):
            for v in (.28, H - .35):
                x = W * i / m
                B.cylinder('flat', f.p(min(max(x, .02), W - .02), v, .03), .018, .12, 6, K.liso('#4a4c4e', .5), 'vc', (True, True))


# ------------------------------------------------------------------------------------------------ zócalos
ZOCALOS = dict(
    pintado=('mp_enfoscado', lambda c: K.enf(c or '#8f5a4c'), .022, None), piedra=('mp_piedra', lambda c: C.gris((1.0, .96, .90, 1), 1.0) if not c else tinta('mp_piedra', c), .06, None),
    aplacado=('mp_terrazo', lambda c: tinta('mp_terrazo', c or '#b9ada0'), .03, None), azulejo=('mp_azulejo', lambda c: tinta('mp_azulejo', c or TURQUESA), .018, '#d8d2c4'),
    ladrillo=('mp_ladrillo', lambda c: (1.25, 1.08, .95, 1) if not c else tinta('mp_ladrillo', c), .05, '#b9a68f'), tirolesa=('mp_hormigon', lambda c: tinta('mp_hormigon', c or '#9a968c'), .03, None),
    gres=('mp_rasilla', lambda c: tinta('mp_rasilla', c or '#9c6a52'), .020, None), lavado=('mp_grava', lambda c: tinta('mp_grava', c or '#a99c88'), .028, '#cfc8b8'))


def zocalo(B, o, tipo='pintado', alto=.9, col=None, u=None, v=None):
    """Uno de los ocho acabados de ZOCALOS por delante del paño o (de pz_viste.pano), cortado en puertas y ventanas."""
    mat, tinte, w, remate = ZOCALOS[tipo]
    V.faja(B, o, alto, tinte(col), mat, w, u, v, remate, hondo=.30)


# ------------------------------------------------------------------------------------------------ cables y agua
def cable_alero(B, o, v, n=2, clave=0, cae=(), w=.016, caja=True):
    """Haz de n cables grapados bajo el alero a la cota v, con sus cocas, una caja de derivación y las bajadas de `cae` = [(u, hasta v)]."""
    r = b.azar('cable_ja', clave, o.i)
    T = V.tramos_en(o, v, .10)
    for (_, a), (e, _) in zip(T, T[1:]):                                           # el haz no se corta en un hueco: pasa por encima del cajón de la persiana, si cabe
        H_ = [h.v1 for h in o.H if h.u0 > a - .03 and h.u1 < e + .03 and h.v1 < v + .2]
        vt = max([v] + [t + .13 for t in H_])
        if H_ and vt <= v + .21:
            for k in range(n):
                q = -.028 * k
                B.tube('plastic', [o.fr.p(*c) for c in ((a - .05, v + q, w), (a + .04, vt + q * .6, w), ((a + e) / 2, vt + q * .6 - .012, w), (e - .04, vt + q * .6, w), (e + .05, v + q, w))], .007, seg=3, color=V.CABLE, mode='vc')
    for u0, u1 in T:
        if u1 - u0 < .6:
            continue
        for k in range(n):
            V.cable(B, o.fr, [(u0 + .03, v - .028 * k, w), (u1 - .03, v - .028 * k + r.uniform(-.03, .03), w)], r.choice((.006, .008, .010)), comba=r.uniform(.015, .06), grapa=r.uniform(1.1, 1.9))
        if caja and u1 - u0 > 2:
            u = r.uniform(u0 + .5, u1 - .5)
            B.box_frame('flat', o.fr, u - .075, u + .075, v - .15, v + .02, 0, .055, K.liso('#b9b6ad', .5), 'vc', 'frltb')
            R = .11                                                              # la coca que siempre sobra
            B.tube('plastic', [o.fr.p(u + .20 + R * math.sin(a), v - .16 + R * math.cos(a), w + .004 * i) for i, a in enumerate(np.linspace(.3, 5.9, 17))], .007, seg=4, color=V.CABLE, mode='vc')
    for u, v1 in cae:
        V.cable(B, o.fr, [(u, v, w), (u, v1, w)], .007)
        B.box_frame('flat', o.fr, u - .05, u + .05, v1 - .08, v1 + .02, 0, .04, K.liso('#c9c6bc', .5), 'vc', 'frltb')


def charco(B, x, z, y, rx=.8, rz=.5, giro=0.0, k=.95, s=0):
    """Agua quieta: al mapa de desgaste."""
    B.wear.append(dict(t='wet', p=(float(x), float(z)), y=float(y), r=(rx, rz), yaw=giro, k=k, s=s or b.azar('charco', round(x, 1), round(z, 1)).randrange(1 << 20)))


def bajante_charco(O, o, u, v1, col='#cfc6b4', clave=0, charca=True):
    """Bajante desde la cota v1 hasta la acera, con codo, chorretón y el charco que dejó el temporal."""
    fr, g = o.fr, o.suelo(u)
    V.bajante(O.B, fr, u, g, v1, col, clave=clave, mancha=False)
    a, e = min(.55, u - .01), min(.55, o.W - u - .01)                              # salpicaduras y humedad al pie, cortadas en la esquina: si no, flotan
    if a + e > .1:
        for cel, v, w, alto, k in (('esquitx', .14, .004, .26, .9), ('humitat', .24, .0045, .56, .7)):
            K.calca(O.B, cel, fr, u + (e - a) / 2, g + v, w, a + e, alto, k, parte=(.5 - a / 1.1, 0, .5 + e / 1.1, 1), trozo=0)
    if charca:
        q = fr.p(u, 0, .55)
        charco(O.B, q[0], q[2], g, .9, .55, math.atan2(-fr.U[2], fr.U[0]))


def hojarasca(O, pts, clave=0):
    """Montones de hojas y pinocha que dejó el viento: [(x, z, 'pared' o 'rincon' o 'suelta', yaw)]. Piezas del catálogo."""
    r = b.azar('hojas', clave)
    for x, z, q, yaw in pts:
        O.ctx.prop({'pared': 'mp_hojas_caidas_01', 'rincon': 'mp_hojas_caidas_rincon', 'suelta': 'mp_pinaza_01'}[q], x, z, yaw + r.uniform(-.15, .15), escala=r.uniform(.8, 1.1))


# ------------------------------------------------------------------------------------------------ piezas de casa
def chimenea(B, x, z, y0, alto=1.3, tipo='capucha', lado=.52, yaw=0.0, col='#ede8dc'):
    """Chimenea sobre el tejado. y0: la cota donde asoma (se hunde 60 cm)."""
    fr = Frame((x, y0, z), (math.cos(yaw), 0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0, math.cos(yaw)))
    if tipo == 'tubo':
        K.cil(B, fr, 0, -.3, 0, .095, alto + .3, K.liso('#8f9294', .35), 10)
        K.cil(B, fr, 0, alto + .10, 0, .17, .12, K.liso('#8f9294', .35), 10, rt=.03, tapas=(True, True))
        for k in range(3):
            a = 2 * math.pi * k / 3
            B.tube('flat', [fr.p(.09 * math.cos(a), alto - .03, .09 * math.sin(a)), fr.p(.14 * math.cos(a), alto + .11, .14 * math.sin(a))], .006, seg=3, color=K.liso('#77797b', .4))
        B.tube('flat', [fr.p(0, alto * .8, 0), fr.p(.9, -.1, .5)], .004, seg=3, color=K.liso('#77797b', .4))
        return
    h, mat, c = lado / 2, ('mp_ladrillo', (1.3, 1.1, .95, 1)) if tipo == 'ladrillo' else ('mp_enfoscado', K.enf(col)), None
    mat, c = mat
    B.box_frame(mat, fr, -h, h, -.6, alto, -h, h, c, 'lm', 'frlk')
    B.box_frame(mat, fr, -h - .05, h + .05, alto, alto + .07, -h - .05, h + .05, C.gris(c, 1.05), 'vc', 'frlktb')
    B.box_frame('flat', fr, -h + .07, h - .07, alto + .07, alto + .075, -h + .07, h - .07, (.010, .009, .008, .95), 'vc', 't')
    g = .055
    for a in (-h + .01, h - .01 - 2 * g):
        for e in (-h + .01, h - .01 - 2 * g):
            B.box_frame(mat, fr, a, a + 2 * g, alto + .07, alto + .30, e, e + 2 * g, c, 'vc', 'frlk')
    w, v = h + .10, alto + .30                                                   # cuatro aguas de teja encima
    Q = [(-w, -w), (w, -w), (w, w), (-w, w)]
    for i in range(4):
        p, q = Q[i], Q[(i + 1) % 4]
        P_ = [fr.p(q[0], v, q[1]), fr.p(p[0], v, p[1]), fr.p(0, v + .22, 0)]
        B.quad_uv('mp_teja', P_, [(0, 0), (2 * w * E_TEJA, 0), (w * E_TEJA, .4)], TEJA, 'vc')
        B.quad_uv(mat, [fr.p(q[0], v - .04, q[1]), fr.p(p[0], v - .04, p[1]), fr.p(p[0], v, p[1]), fr.p(q[0], v, q[1])], [(0, 0), (1, 0), (1, .04), (0, .04)], c, 'vc')
    B.quad_uv(mat, [fr.p(-w, v - .04, -w), fr.p(w, v - .04, -w), fr.p(w, v - .04, w), fr.p(-w, v - .04, w)], [(0, 0), (1, 0), (1, 1), (0, 1)], C.gris(c, .6), 'vc')


PERFIL_BALAUSTRE = ((0, .050), (.06, .050), (.09, .032), (.20, .026), (.34, .050), (.46, .058), (.58, .034), (.70, .024), (.78, .036), (.82, .050), (.90, .050))


def balaustrada(B, linea, alto=.95, paso=.19, col='#efece4', machon=2.6, seg=5, choca=True, tope=2.0, basta=False):
    """Balaustrada de balaustres torneados por una polilínea 3D (cota del piso): zócalo, pasamanos moldurado, machones cada `machon` metros."""
    c = K.liso(col, .75)
    perf = PERFIL_BALAUSTRE[::2] if basta else PERFIL_BALAUSTRE
    h = alto - .13 - .10
    for p, q in zip(linea, linea[1:]):
        L = math.hypot(q[0] - p[0], q[2] - p[2])
        fr = C.marco_xz((p[0], p[2]), (q[0] - p[0], q[2] - p[2]), p[1])
        B.box_frame('mp_enfoscado', fr, 0, L, 0, .10, -.09, .09, K.enf(col), 'vc', 'fkt')
        V.moldura(B, fr, 0, L, alto, [(-.13, .06), (-.10, .10), (-.03, .11), (0, .09), (0, -.09), (-.03, -.11), (-.10, -.10), (-.13, -.06)], K.enf(col), k0=0.0, k1=0.0)
        n = max(1, int(L / machon + .5))
        for i in range(n + 1):
            u = min(L - .11, max(.11, L * i / n))
            B.box_frame('mp_enfoscado', fr, u - .11, u + .11, 0, alto + .03, -.11, .11, K.enf(col), 'vc', 'frlkt')
            if i < n:
                u1 = min(L - .11, max(.11, L * (i + 1) / n))
                m = max(1, int((u1 - u - .22) / paso))
                for j in range(m):
                    x = u + .11 + (u1 - u - .22) * (j + .5) / m
                    pts = [fr.p(x + rr * math.cos(2 * math.pi * s / seg), .10 + h * t / .90, rr * math.sin(2 * math.pi * s / seg)) for t, rr in perf for s in range(seg)]
                    car = [(k * seg + s, (k + 1) * seg + s, (k + 1) * seg + (s + 1) % seg, k * seg + (s + 1) % seg) for k in range(len(perf) - 1) for s in range(seg)]
                    b.malla(B, 'flat', pts, car, [(s * .05, t) for t, _ in perf for s in range(seg)], c, 'vc', True)
        if choca:
            C.col_quad(B, [fr.p(0, -.05, 0), fr.p(L, -.05, 0), fr.p(L, alto + tope, 0), fr.p(0, alto + tope, 0)], 'concrete')


def curva_arco(a, e, v, flecha=None, n=14, lobulos=0, hondo=.10):
    """Intradós de un arco entre u = a y u = e que arranca en v: lista de (u, v) de izquierda a derecha. flecha None: medio punto."""
    m, r = (a + e) / 2, (e - a) / 2
    f = r if flecha is None else flecha
    if lobulos:
        n = lobulos * 5
    P_ = []
    for i in range(n + 1):
        t = math.pi * (1 - i / n)
        k = 1 + (hondo * abs(math.sin(t * lobulos)) - hondo * .35 if lobulos else 0)
        P_.append((m + r * k * math.cos(t), v + f * k * math.sin(t)))
    P_[0], P_[-1] = (a, v), (e, v)
    return P_


def arcada(B, fr, v0, v1, u0, u1, arcos, arranque, g=.28, tinte=None, mat='mp_enfoscado', flecha=None, lobulos=0, rosca=None, rosca_g=.24, dorso=True, pie=None, n=12, choca=False):
    """Lienzo de v0 a v1 con arcos [(a, e)] abiertos hasta abajo. rosca: color del ladrillo del arco (None: sin rosca). pie: cota del suelo en u."""
    tinte = tinte or K.enf(BLANCO)
    P_, cur = [(u0, v0)], []
    for a, e in arcos:
        C_ = curva_arco(a, e, arranque, flecha, n, lobulos)
        cur.append(C_)
        P_ += [(a, v0)] + C_ + [(e, v0)]
    P_ += [(u1, v0), (u1, v1), (u0, v1)]
    pts, tri = b.triangula([P_])
    for w, s in ((0.0, 1),) + (((-g, -1),) if dorso else ()):
        b.malla(B, mat, [fr.p(*p, w) for p in pts], [t[::s] for t in tri], [(fr.u0 + p[0], p[1]) for p in pts], tinte, 'lm')
    B.box_frame(mat, fr, u0, u1, v1 - .002, v1, -g, 0, tinte, 'vc', 't')
    for (a, e), C_ in zip(arcos, cur):                                           # intradós
        Q = [(a, v0)] + C_ + [(e, v0)]
        ladr = rosca is not None
        s = 0.0
        for p, q in zip(Q, Q[1:]):
            d = math.dist(p, q)
            B.quad_uv('mp_ladrillo' if ladr else mat, [fr.p(*p, 0), fr.p(*p, -g), fr.p(*q, -g), fr.p(*q, 0)], [(0, s), (g, s), (g, s + d), (0, s + d)], (tinta('mp_ladrillo', rosca) if ladr else C.gris(tinte, .95)), 'vc')
            s += d
        if ladr:                                                                 # rosca de ladrillo a sardinel, un dedo por delante
            m, s, w, ct = ((a + e) / 2, arranque), 0.0, .018, tinta('mp_ladrillo', rosca)
            for p, q in zip(C_, C_[1:]):
                R = (e - a) / 2 + rosca_g
                f = lambda t: (m[0] + R * math.cos(t), m[1] + R * (1 if flecha is None else (flecha + rosca_g) / R) * math.sin(t))  # noqa: E731, B023
                t0, t1 = (math.atan2(max(0, x[1] - m[1]), x[0] - m[0]) for x in (p, q))
                o0, o1, d = f(t0), f(t1), abs(t1 - t0) * (e - a) / 2
                B.quad_uv('mp_ladrillo', [fr.p(*p, w), fr.p(*q, w), fr.p(*o1, w), fr.p(*o0, w)], [(0, s), (0, s + d), (rosca_g, s + d), (rosca_g, s)], ct, 'vc')
                B.quad_uv('mp_ladrillo', [fr.p(*o0, w), fr.p(*o1, w), fr.p(*o1, 0), fr.p(*o0, 0)], [(0, s), (d, s), (d, w), (0, w)], ct, 'vc')
                s += d
    if choca:
        x = u0
        for a, e in list(arcos) + [(u1, u1)]:
            if a - x > .05:
                c = fr.p((x + a) / 2, v0, -g / 2)
                B.collider_obox([round(k, 3) for k in c], [round(a - x, 3), round(v1 - v0, 3), g], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'plaster')
            x = e


def porche(O, fr, u0, u1, fondo, y, alto=2.7, arcos=2, tinte=None, teja=True, pend=.28, rosca=None, lobulos=0, flecha=None, machon=.34, detalle=True, clave=0, suelo=True, mat='mp_enfoscado'):
    """Porche adosado a la pared fr entre u0 y u1, `fondo` metros hacia fuera, con piso en y: arcos delante y a los lados, tejadillo y solería."""
    B = O.B
    tinte = tinte or K.enf(BLANCO)
    g, W = .26, u1 - u0
    n = arcos
    luz = (W - machon * (n + 1)) / n
    f = Frame(fr.p(u0, 0, fondo), fr.U, fr.V, fr.W)
    A = [(machon + i * (luz + machon), machon + i * (luz + machon) + luz) for i in range(n)]
    sube = min(luz / 2, alto * .34) if flecha is None else flecha
    arr = y + alto - .32 - sube
    arcada(B, f, y - .5, y + alto, 0, W, A, arr, g, tinte, mat, flecha=sube, rosca=rosca, lobulos=lobulos, choca=True)
    for lado in (0, 1):                                                          # costados
        q = fr.p(u0 if lado == 0 else u1, 0, 0 if lado == 0 else fondo)
        h = Frame(q, tuple((fr.W[k] if lado == 0 else -fr.W[k]) for k in range(3)), fr.V, tuple((-fr.U[k] if lado == 0 else fr.U[k]) for k in range(3)))
        L = fondo
        s2 = min((L - 2 * machon) / 2, sube) if L > 1.5 else None
        arcada(B, h, y - .5, y + alto, 0, L, [(machon * (.6 if lado == 0 else 1), L - machon * (1 if lado == 0 else .6))] if s2 else [], y + alto - .32 - (s2 or 0), g, tinte, mat, flecha=s2, rosca=rosca)
    if suelo:
        B.box_frame('mp_rasilla', fr, u0 + .02, u1 - .02, y - .4, y, 0, fondo - .02, (1.0, .96, .92, 1), 'lm', 'ft')
    B.box_frame('mp_enfoscado', fr, u0, u1, y + alto - .02, y + alto, 0, fondo, K.enf(BLANCO, .9), 'vc', 'b')
    if teja:
        tejadillo(B, fr, u0 - .14, u1 + .14, y + alto + (fondo + .25) * pend + .13, fondo + .25, pend, detalle=detalle, clave=clave)
    else:
        B.box_frame('mp_rasilla', fr, u0, u1, y + alto, y + alto + .02, 0, fondo, (1, .96, .92, 1), 'lm', 't')


def celosia_hormigon(B, fr, W, H, tipo='ojo', color='#dcd6c8', pieza=.25, choca=True):
    """Celosía de bloque de mortero con su colisión (de las que se ven en patios y cajas de escalera)."""
    K.celosia(B, fr, W, H, tipo, color, pieza)
    if choca:
        C.col_quad(B, [fr.p(0, 0, 0), fr.p(W, 0, 0), fr.p(W, H, 0), fr.p(0, H, 0)], 'concrete')


def marquito(B, mat, fr, u0, u1, v0, v1, w, g, col):
    """La cara de una caja con una tapa encima, sin lo que la tapa oculta: entera, sus esquinas toman la luz debajo de la tapa y el borde que asoma sale negro."""
    B_ = ((u0, u1, v0, v0 + g), (u0, u1, v1 - g, v1), (u0, u0 + g, v0 + g, v1 - g), (u1 - g, u1, v0 + g, v1 - g))
    for a, e, b0, b1 in B_:
        B.quad_uv(mat, [fr.p(a, b0, w), fr.p(e, b0, w), fr.p(e, b1, w), fr.p(a, b1, w)], [(a, b0), (e, b0), (e, b1), (a, b1)], col, 'vc')


def contadores(B, fr, u, v, n=2, clave=0, tubo_=1.2):
    """Armarios de contador empotrados y su canaleta (los de pz_viste, con las mismas medidas y los mismos dados)."""
    r, x = b.azar('contador', clave), u
    for i in range(n):
        W, H = r.choice(((.42, .58), (.36, .50), (.50, .66)))
        c = r.choice(('#c9c6bc', '#b9b6ad', '#dedbd0'))
        B.box_frame('flat', fr, x, x + W, v, v + H, 0, .045, K.liso(c, .5), 'vc', 'rltb')
        marquito(B, 'flat', fr, x, x + W, v, v + H, .045, .016, K.liso(c, .5))
        B.box_frame('flat', fr, x + .015, x + W - .015, v + .015, v + H - .015, .045, .049, K.liso(c, .5, .88), 'vc', 'f')
        B.box_frame('flat', fr, x + W * .3, x + W * .7, v + H * .55, v + H * .80, .052, .0575, (.05, .06, .065, .15), 'vc', 'f')
        B.box_frame('flat', fr, x + W - .07, x + W - .05, v + H * .35, v + H * .45, .052, .062, K.ACERO, 'vc', 'frlt')
        if i == 0:
            K.rotulo(B, 'risc', fr, x + W * .5, v + H * .25, .056, .11, .10, dorso=False)
        if tubo_:
            B.box_frame('flat', fr, x + W / 2 - .02, x + W / 2 + .02, v + H, v + H + tubo_ * r.uniform(.7, 1.1), 0, .025, K.liso('#b9b6ad', .5), 'vc', 'frl')
        x += W + .06
    return x


def contadores_tapia(B, fr, u, v, n=2, clave=0, w=0.0):
    """Armario de hormigón prefabricado para contadores, a ras de la tapia, con sus puertas de poliéster y el tubo del suelo."""
    r = b.azar('tapia', clave)
    W, H = n * .55 + .16, 1.15
    f = fr.sub(u, v, w)
    c = (1.5, 1.46, 1.38, 1)
    for a, e, v0, v1 in ((0, W, 0, .22), (0, W, H - .10, H), (0, .08, .22, H - .10), (W - .08, W, .22, H - .10)):
        B.box_frame('mp_hormigon', f, a, e, v0, v1, 0, .11, c, 'vc', 'frltb')
    for i in range(n):
        a = .08 + .55 * i
        k = K.liso(r.choice(('#c9c6bc', '#b5b2a8', '#d8d5ca')), .45)
        marquito(B, 'flat', f, a + .002, a + .548, .222, H - .102, .075, .062, k)
        B.box_frame('flat', f, a + .05, a + .50, .28, H - .16, .075, .083, C.gris(k, .93), 'vc', 'frltb')
        B.box_frame('flat', f, a + .18, a + .37, .62, .80, .083, .0885, (.05, .06, .065, .15), 'vc', 'f')
        B.cylinder('flat', f.p(a + .46, .52, .083), .014, .012, 6, K.ACERO, 'vc', (False, True), axis=f.W)
    K.rotulo(B, 'risc', f, .08 + .27, .48, .088, .11, .10, dorso=False)
    K.calca(B, 'esquitx', f, W / 2, .12, .114, W, .24, .9, trozo=0)
    return W


def azotea(O, c, clave=0, antena=True, deposito=True, ropa=True, solar=False, caseta=None):
    """Lo que se ve de una azotea desde la calle: antena, depósito, tendedero entre postes, placa y caseta de escalera (x, z, ancho, fondo, alto)."""
    B, r, y = O.B, b.azar('azotea', clave, c.id), c.alero
    ce, d, a, h, _ = E._obb(c.ring)
    en = lambda s, t: (float(ce[0] + d[0] * s - d[1] * t), float(ce[1] + d[1] * s + d[0] * t))  # noqa: E731
    yaw = math.atan2(-d[1], d[0])
    if antena:
        x, z = en(a * r.uniform(-.7, .7), h * r.uniform(-.5, .5))
        V.antena(B, x, y, z, r.uniform(2.2, 3.1), (clave, c.id))
    if deposito:
        x, z = en(a * r.choice((-.65, .65)), h * .45)
        O.ctx.prop('water_tank_roof_01', x, z, yaw, y=y)
    if solar:
        x, z = en(a * .1, -h * .3)
        O.ctx.prop('solar_heater_01', x, z, 0.0, y=y)
    if ropa and a > 2.5:
        x, z = en(-a * .15, h * .2)
        O.ctx.prop('laundry_line_01', x, z, yaw, y=y)
    if caseta:
        x, z, w, f, al = caseta
        fr = Frame((x, y, z), (math.cos(yaw), 0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0, math.cos(yaw)))
        B.box_frame('mp_enfoscado', fr, -w / 2, w / 2, 0, al, -f / 2, f / 2, c.tinte, 'lm', 'frlk')
        B.box_frame('mp_hormigon', fr, -w / 2 - .12, w / 2 + .12, al, al + .12, -f / 2 - .12, f / 2 + .12, (1.4, 1.1, .9, 1), 'vc', 'frlktb')
        B.box_frame('mp_metal_pintado', fr, -.42, .42, 0, 2.02, f / 2, f / 2 + .02, K.pint('#8d9193'), 'vc', 'frlt')


def pano(O, c, p):
    """pz_viste.pano, pero en copia: su `u` no cambia cuando se pide después otro punto de la misma cara."""
    return copy.copy(V.pano(O, c, p))


def rampa_dentro(B, ctx, fr, u0, u1, y, col=(.95, .92, .86, 1), w=0.0):
    """Rampa de mortero que baja de la acera al piso de un local (y), más bajo: costados macizos, cantonera de acero y bandas antideslizantes.
    Mide lo mismo que la de pz_edif_comun.umbral, que deja los costados mirando hacia dentro (la losa parecía flotar)."""
    um = (u0 + u1) / 2
    dh = float(ctx.suelo(*[fr.p(um, 0, w + .12)[k] for k in (0, 2)])) - y
    if dh < .02:
        return
    L = max(.6, dh / .13)
    fin, pend = w - .25 - L, (dh - .005) / (L + .27)
    v = lambda q: y + .005 + (q - fin) * pend  # noqa: E731
    P = [fr.p(u0, v(w + .02), w + .02), fr.p(u1, v(w + .02), w + .02), fr.p(u1, v(fin), fin), fr.p(u0, v(fin), fin)]
    B.quad_uv('mp_hormigon', P, [(u0, 0), (u1, 0), (u1, L), (u0, L)], col, 'lm')
    C.col_quad(B, P)
    ac = K.liso('#8b8f90', .42)
    for s, u in ((-1, u0), (1, u1)):
        q = [fr.p(u, v(w), w), fr.p(u, y - .01, w), fr.p(u, y - .01, fin), fr.p(u, v(fin), fin)]
        uv = [(w, v(w) - y), (w, 0), (fin, 0), (fin, .005)]
        B.quad_uv('mp_hormigon', q if s > 0 else q[::-1], uv if s > 0 else uv[::-1], C.gris(col, .9), 'vc')
        a, e, n = (u - .035, u + .003, .004) if s > 0 else (u - .003, u + .035, .004)                     # cantonera: ala de arriba y canto
        B.quad_uv('flat', [fr.p(a, v(w) + n, w), fr.p(e, v(w) + n, w), fr.p(e, v(fin) + n, fin), fr.p(a, v(fin) + n, fin)], [(0, 0), (1, 0), (1, 1), (0, 1)], ac, 'vc')
        x = e if s > 0 else a
        q = [fr.p(x, v(w) + n, w), fr.p(x, v(w) - .035, w), fr.p(x, v(fin) - .004, fin), fr.p(x, v(fin) + n, fin)]
        B.quad_uv('flat', q if s > 0 else q[::-1], [(0, 1), (0, 0), (1, 0), (1, 1)][::s], C.gris(ac, .8), 'vc')
    for k in range(int((L - .15) / .27)):
        q = fin + .16 + .27 * k
        B.quad_uv('flat', [fr.p(u0 + .10, v(q + .05) + .003, q + .05), fr.p(u1 - .10, v(q + .05) + .003, q + .05), fr.p(u1 - .10, v(q) + .003, q), fr.p(u0 + .10, v(q) + .003, q)],
                  [(0, 0), (1, 0), (1, 1), (0, 1)], K.liso('#333230', .95), 'vc')


def escalon(B, ctx, fr, u0, u1, y, col=(1.25, 1.18, 1.08, 1), w=0.0):
    """Salva la diferencia entre el piso de un local y la acera: una losa de umbral y los peldaños que hagan falta. Se pisa como una rampa suave.
    Si la acera queda más alta, baja por dentro: rampa_dentro."""
    um = (u0 + u1) / 2
    h = lambda s: float(ctx.suelo(*[fr.p(um, 0, w + s)[k] for k in (0, 2)]))  # noqa: E731
    dh = y - h(.45)
    if dh < -.05:
        return rampa_dentro(B, ctx, fr, u0, u1, y, (.95, .92, .86, 1), w)
    if dh > .66:
        return C.umbral(B, ctx, fr, u0, u1, y, col, w=w)
    if dh < .035:
        return
    n = max(1, int(math.ceil(dh / .165)))
    a, c, L0, L = u0 - .12, u1 + .12, .22, .34
    fin = L0 + L * (n - 1)
    dh = y - min(h(fin + .1), h(.3))
    for k in range(n):
        w1, v1 = w + L0 + L * k, y - dh * k / n
        B.box_frame('mp_terrazo', fr, a - .0 * k, c, y - dh - .12, v1 - .03, w + (w1 - w - L - .01 if k else 0), w1 - .02, C.gris(col, .84), 'vc', 'frl')
        B.box_frame('mp_terrazo', fr, a - .015, c + .015, v1 - .03, v1, w + (w1 - w - L - .02 if k else 0), w1, col, 'vc', 'frltb')
    P = [fr.p(a, y - dh - .01, w + fin + .42), fr.p(c, y - dh - .01, w + fin + .42), fr.p(c, y, w + .02), fr.p(a, y, w + .02)]
    C.col_quad(B, P, 'tile')


def alma_neumaticos(B, x, y, z, yaw):
    """El hueco de una pila de neumáticos por dentro: la pieza común solo trae la cara de fuera y, mirada desde arriba, se veía el suelo a través de la goma."""
    c, s, n, c0 = math.cos(yaw), math.sin(yaw), 20, (-.005, -.085)
    p = lambda r, a, v: (x + (c0[0] + r * math.cos(a)) * c + (c0[1] + r * math.sin(a)) * s, y + v, z - (c0[0] + r * math.cos(a)) * s + (c0[1] + r * math.sin(a)) * c)  # noqa: E731
    N = [(.205, .735), (.178, .715), (.178, .60), (.20, .585), (.178, .57), (.178, .41), (.20, .395), (.178, .38), (.178, .22), (.20, .205), (.178, .19), (.178, .03)]
    P = [p(r, 2 * math.pi * i / n, v) for r, v in N for i in range(n + 1)]
    F = [(k * (n + 1) + i, k * (n + 1) + i + 1, (k + 1) * (n + 1) + i + 1, (k + 1) * (n + 1) + i) for k in range(len(N) - 1) for i in range(n)]
    f = [P[i] for i in F[0]]
    m, e = b.geo.poly_normal(f), p(0, 0, 0)
    if (e[0] - f[0][0]) * m[0] + (e[2] - f[0][2]) * m[2] < 0:                     # hacia dentro
        F = [q[::-1] for q in F]
    _malla(B, 'flat', P, F, [(0, 0)] * len(P), (.030, .029, .028, .85), True)


def sombrilla_cerrada(O, x, z, y, col='#e4dcc8', alto=2.55, clave=0):
    """Sombrilla de terraza plegada y atada, con su peana de hormigón."""
    B, r = O.B, b.azar('sombrilla', clave, round(x, 1))
    f = Frame((x, y, z), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    B.cylinder('mp_hormigon', f.p(0, 0, 0), .26, .09, 14, (1.1, 1.06, 1.0, 1), 'vc', (False, True), radius_top=.23)
    B.cylinder('flat', f.p(0, .09, 0), .032, .16, 8, K.liso('#77797b', .4), 'vc', (False, True))
    B.cylinder('flat', f.p(0, .25, 0), .021, alto - .25, 12, K.liso('#c9cbcb', .35), 'vc', (False, True))
    c, n = tinta('mp_lona', col, r.uniform(.92, 1.04), 0.0), 32                    # ocho paños: un pliegue hacia fuera y otro hacia dentro en cada uno, con dos puntos entre medias
    N = [(1.02, .118), (1.06, .132), (1.15, .136), (1.28, .122), (1.40, .098), (1.47, .070), (1.50, .060), (1.53, .068), (1.60, .092), (1.75, .100), (1.95, .090), (2.14, .074), (2.32, .053), (alto - .08, .034), (alto - .03, .022)]
    a0, P, uv, car = r.uniform(0, 6.3), [], [], []
    for k, (v, R) in enumerate(N):
        for i in range(n + 1):
            a = 2 * math.pi * i / n
            q = R * (1 + .24 * math.cos(8 * a + .5 * math.sin(a0 + k * .35)) * (1 - .75 * k / len(N)) * (.35 if 5 <= k <= 7 else 1)) * (1 + .08 * math.sin(3 * a + a0))
            P.append(f.p(q * math.cos(a + .022 * k), v + ((.030 * math.sin(2 * a + a0) + .028 * math.cos(8 * a)) * max(0, 1 - k / 2)), q * math.sin(a + .022 * k)))
            uv.append((i * .07, v))
    for k in range(len(N) - 1):
        for i in range(n):
            a = k * (n + 1) + i
            car.append((a + 1, a, a + n + 1, a + n + 2))
    _malla(B, 'mp_lona', P, car, uv, c)
    B.cylinder('flat', f.p(0, 1.49, 0), .070, .022, 10, K.liso('#3f4446', .6), 'vc', (False, False))
    B.collider_obox([round(x, 3), round(y, 3), round(z, 3)], [.34, alto, .34], 0.0, 'metal')


def balcon_invierno(O, fr, u0, u1, y, w, clave=0):
    """Lo que queda en un balcón cuando la casa se cierra hasta el verano: macetas secas, una silla plegada, un cubo y la persiana de esparto enrollada."""
    B, r = O.B, b.azar('balcon_inv', clave)
    L = u1 - u0
    for t in ((.12, .17, .80) if L > 3 else (.2,)):
        p = fr.p(u0 + L * t, y, w * .62)
        V.maceta(O, p[0], p[1], p[2], (clave, t), r.choice((.30, .36)))
    u = u0 + L * .46                                                              # silla plegada contra la pared
    q = fr.sub(u, y, .05)
    for a in (0, .40):
        B.tube('flat', [q.p(a, 0, .13), q.p(a, .84, .02)], .011, 5, K.liso('#d9d8d2', .4))
    for v in (.06, .44, .82):
        B.tube('flat', [q.p(0, v, .13 - .13 * v), q.p(.40, v, .13 - .13 * v)], .010, 5, K.liso('#d9d8d2', .4))
    B.box_frame('mp_lona', q, .02, .38, .46, .80, .030, .050, tinta('mp_lona', r.choice(('#5f7f8c', '#8a5a4c', '#7f8f6c')), 1, 0.0), 'vc', 'frltb')
    if L > 3:
        p = fr.p(u0 + L * .62, y, w * .3)
        B.cylinder('flat', p, .12, .25, 12, K.liso('#5f86a0', .45), 'vc', (False, True), radius_top=.15)
        B.tube('mp_madera', [(p[0], p[1] + .1, p[2]), fr.p(u0 + L * .62 + .12, y + 1.35, .03)], .012, 5, (1.2, 1.05, .9, 1))
    B.tube('flat', [fr.p(u0 + .1, y + 2.28, .10), fr.p(u0 + min(L, 1.7), y + 2.28, .10)], .055, 7, K.liso('#a98f5f', .9))


# ------------------------------------------------------------------------------------------------ vestir
def _chorretones(O, c, clave, manchas, baja):
    """Los churretes de la coronación de un muro sin cornisa, que nacen pegados al remate (`baja` metros por debajo de la cima) y no a media pared."""
    r = b.azar('chorro_ja', clave, c.id)
    for o in V.panos(O, c):
        for u0, u1, base in o.tr:
            L = u1 - u0
            if L < 1.2:
                continue
            for _ in range(int(L / 3.4 * manchas + r.random())):
                a = r.uniform(.8, 1.6)
                u = r.uniform(u0 + a, u1 - a) if L > 2 * a + .1 else (u0 + u1) / 2
                if c.cima - .25 - (base or o.suelo(u)) > 1.4:
                    K.calca(O.B, r.choice(('xorro_a', 'xorro_b')), o.fr, u, c.cima - baja - .45, .003, min(2 * a, L - .1), .9, r.uniform(.45, .85), trozo=0, espejo=r.random() < .5)


def _escurre(O, c, clave, k=1.0):
    """Bajo cada vierteaguas, el agua cae por las dos puntas de la piedra y deja un velo en medio; en las esquinas de algunos huecos sale una grieta, y de las rejas, óxido."""
    e = c.edad
    for o in V.panos(O, c):
        r = b.azar('escurre', clave, c.id, o.i)
        for u0, u1, base in o.tr if e.sal else ():                                 # el salitre: la marca de la humedad, con su orla blanca, a trozos
            u = u0 + r.uniform(.1, .8)
            while base is None and u < u1 - .7:
                an = min(u1 - .05 - u, r.uniform(1.3, 2.3))
                v = min(o.suelo(u), o.suelo(u + an)) + (c.zocalo_h - .05 if c.zocalo else 0)     # el borde de abajo, detrás del zócalo aunque la calle suba
                al = r.uniform(.50, .85) + abs(o.suelo(u) - o.suelo(u + an))
                if an > 1.1 and all(u + an < h.u0 or u > h.u1 or h.v0 > v + al for h in o.H):
                    K.calca(O.B, 'humitat', o.fr, u + an / 2, v + al / 2, .0038, an, al, r.uniform(.55, .95), trozo=0, espejo=r.random() < .5)
                u += an * r.uniform(.8, 1.9)
        for h in o.H:
            if h.tipo not in 'vb':
                continue
            m, an = (h.u0 + h.u1) / 2, h.u1 - h.u0
            nace = next((t[2] for t in o.tr if t[2] is not None and t[0] <= m <= t[1]), None)
            pie = max([(o.suelo(m) + (c.zocalo_h if c.zocalo else 0) if nace is None else nace) + .02] + [q.v1 + .12 for q in o.H if q is not h and q.v1 <= h.v0 and q.u1 > h.u0 - .1 and q.u0 < h.u1 + .1])
            hay = h.v0 - .055 - pie
            if h.tipo == 'v' and hay > .25:
                f = e.vierte * k
                al = min(hay, r.uniform(.45, .75))
                if r.random() < .55 + .3 * f:
                    K.calca(O.B, 'xorro_ampit', o.fr, m, h.v0 - .055 - al / 2, .004, an * 1.10, al, min(1.0, r.uniform(.30, .60) * f), trozo=0, espejo=r.random() < .5)
                for u in (h.u0 - .02, h.u1 + .02):
                    al = min(hay, r.uniform(.5, 1.5) * (.6 + .4 * f))
                    if r.random() < .35 + .45 * f and al > .3:
                        K.calca(O.B, 'xorro_baixant', o.fr, u, h.v0 - .05 - al / 2, .0042, r.uniform(.07, .15), al, min(1.0, r.uniform(.30, .65) * f), trozo=0, espejo=r.random() < .5)
                if c.reja_col and h.v0 - o.suelo(m) < 2.2 and r.random() < .5:
                    K.calca(O.B, r.choice(('ovell_a', 'ovell_b')), o.fr, r.choice((h.u0 - .03, h.u1 + .03)), h.v0 - .05 - min(hay, .42) / 2, .0044, .16, min(hay, .42), r.uniform(.35, .8), trozo=0)
            if r.random() < e.grietas and h.v1 + .9 < c.cima:
                s = r.choice((-1, 1))
                K.calca(O.B, 'esquerda_a', o.fr, (h.u1 if s > 0 else h.u0) + s * .34, h.v1 + .30, .0045, .95, .30, r.uniform(.5, .8), giro=s * r.uniform(.5, .9), trozo=0, espejo=s < 0)


def viste(O, c, clave=0, zocalo_=True, alero_cable=True, bajantes=(), **k):
    """pz_viste.fachada con los valores de este barrio, más el zócalo del cuerpo, el haz de cables bajo el alero y las bajantes [(x, z)] con charco."""
    k.setdefault('cable', False)
    k.setdefault('bajantes', 0 if bajantes else .5)
    k.setdefault('toldos', .04)
    k.setdefault('tendederos', .03)
    k.setdefault('macetas', .05)
    k.setdefault('aires', .08)
    k.setdefault('reja', c.reja_col)
    if c.teja:
        k.setdefault('cornisa', 0)
    corona, propia = k.pop('corona', None), c.tinte
    if c.mat in PINTADAS and not c.lejos:
        m = k.pop('manchas', 1.0)
        if c.edad.corona_k > .2:
            _chorretones(O, c, clave, m * c.edad.corona_k * 2, corona if corona is not None else .02 if c.teja in ('cuatro', 'dos') or not k.get('cornisa', 1) else .03 - min(v for v, _ in V.CORNISA[k.get('cornisa', 1)]))
        _escurre(O, c, clave, m)
        k['manchas'], c.tinte = 0, pared('mp_enfoscado', c.color, 1.0)            # las molduras de fachada() son de enfoscado: el mismo color con su base
    elif corona is not None:
        _chorretones(O, c, clave, k.pop('manchas', 1.0), corona)
        k['manchas'] = 0
    V.fachada(O, c, clave=clave, **k)
    c.tinte = propia
    P_ = V.panos(O, c)
    if k.get('solo'):
        s = {O.cerca(c, p)[0] for p in k['solo']}
        P_ = [o for o in P_ if o.i in s]
    for o in P_:
        if not o.tr or o.W < .5:
            continue
        if c.zocalo and zocalo_:
            zocalo(O.B, o, c.zocalo, c.zocalo_h, c.zocalo_col)
        if alero_cable and not c.lejos and o.W > 2 and any(t[2] is None for t in o.tr):
            cable_alero(O.B, o, c.alero - .30 if c.teja in ('cuatro', 'dos') else c.y + (c.pb - .22 if c.n > 1 else c.alto - .35), clave=(clave, c.id))
    for p in bajantes:
        o = pano(O, c, p)
        bajante_charco(O, o, min(o.W - .15, max(.15, o.u)), c.alero - .12 if c.teja else c.cima - .28, clave=(clave, p))
