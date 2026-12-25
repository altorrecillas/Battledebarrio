"""Árboles y matas de alrededor: el campo `arboles` del mapa (docs/assets/PROPS.md §4d).

Cada planta es la del kit: de cerca su modelo, de lejos su impostor (src/world/impostors.js), dos triángulos que no cuentan en la malla del
mapa. Aquí solo se decide qué planta va en cada sitio:

  * dentro de la zona de juego, las copas del LiDAR (datos.arboles()): donde y como de altas son de verdad;
  * fuera, derived/arbolado_lejano.json (LiDAR y ortofoto), con la especie corregida por paraje: soto del barranco, pinar de la carretera,
    huertas de la vega, almendros y olivos en el secano;
  * esparto, tomillo y romero sembrados por las laderas, a corros y más ralos cuanto más lejos.

La especie sale de lo que se ve en las fotos 013, 016, 017, 018, 040, 052 y 053. La cota no hace falta afinarla: el motor posa cada planta en
la malla que tiene debajo. Solo se dibujan de lejos las plantas de la página «campo» del atlas, así que los cítricos de la vega son el árbol
de copa redonda del kit a su tamaño.
"""
import json
import math
import os
import sys

import numpy as np

from . import base as b

# id: (alto, ancho medio) del modelo, de impostores.json
KIT = {'olive_tree_01': (4.55, 4.98), 'olive_tree_02': (4.08, 3.89), 'almond_tree_01': (4.47, 5.21), 'almond_tree_02': (4.09, 4.24), 'fig_tree_01': (4.42, 6.02),
       'mulberry_tree_01': (5.88, 7.56), 'pine_tree_01': (10.19, 9.6), 'pine_tree_02': (7.97, 7.9), 'plaza_tree_01': (5.30, 4.5), 'plaza_tree_02': (4.61, 3.66),
       'prickly_pear_01': (1.79, 1.52), 'agave_01': (0.98, 2.4), 'agave_02': (5.46, 2.05), 'dry_shrub_01': (0.83, 1.09), 'dry_shrub_02': (0.53, 0.8), 'esparto_01': (0.95, 1.23)}
TOPE = {'pine_tree_01': 1.6, 'pine_tree_02': 1.75, 'mulberry_tree_01': 1.75, 'fig_tree_01': 1.35, 'olive_tree_01': 1.6, 'olive_tree_02': 1.5}
CAUCE = np.array([(-350, -120), (-300, -76), (-253, -55), (-144, -45), (-85, -86), (-44, -118), (2, -150), (56, -191), (111, -232), (200, -300), (400, -440)], float)   # z, x del eje de la rambla
SOTO = [(2, -62), (38, -48), (62, -30), (88, 5), (100, 45), (104, 85), (96, 125), (120, 170)]                  # barranco del este: olmos, ailantos, higueras, zarzas
PINAR = [(-62, -78), (-88, -50), (-97, -15), (-93, 40), (-118, 78), (-150, 118), (-185, 170)]               # pinos de la carretera
COPA = {'pine_tree_01': .42, 'pine_tree_02': .30, 'plaza_tree_01': .42, 'plaza_tree_02': .38, 'mulberry_tree_01': .28}      # a qué parte del alto empieza la copa
# el pinar que tapa el talud entre la Huerta y la carretera de abajo (foto 040): el LiDAR trae sus copas mayores; las demás se siembran a su lado
PINOS = [(-85.5, 7.0), (-81.5, 14.0), (-83.0, 28.0), (-86.0, 42.0), (-91.5, 56.0), (-99.0, 70.0), (-109.0, 74.0), (-113.0, 48.0), (-104.0, 36.0), (-97.0, 22.0), (-90.5, 12.0)]
DURO = ('asfalto', 'acera', 'adoquin_rojo', 'adoquin_gris', 'hormigon', 'losa', 'cemento', 'canto', 'escalera')
VERDES = ('campo', 'barranco', 'bancal', 'tierra')                  # el talud de la Huerta es gunita: ahí no crece nada (fotos 040 y 055)
# aquí no crece nada, se pisa o tapa algo que se tiene que ver: (x, z, radio)
CLAROS = [(7.6, -126.4, 3.6), (8.8, -121.5, 2.2),                                                       # el apartadero de la entrada (L2-004)
          (37.0, -61.2, 6.6), (-7.5, -98.8, 2.6)]                                                                           # el decantador viejo y la señal de velocidad
# los que salen en las fotos y el LiDAR no sitúa bien: (id, x, z, escala, giro)
FIJOS = [('pine_tree_01', 3.4, -120.2, 1.34, 2.2), ('pine_tree_02', 1.0, -124.6, 1.62, .6),                 # el pino de la entrada (L2-004)
         ('fig_tree_01', -10.5, -58.5, 1.0, .3), ('fig_tree_01', -15.5, -63.5, .85, 2.0), ('mulberry_tree_01', -4.0, -56.5, .62, 1.0),
         ('mulberry_tree_01', -20.5, -66.0, .55, 4.0), ('plaza_tree_01', -13.0, -67.5, .70, 0.0), ('fig_tree_01', -1.5, -62.0, .72, 5.0)]
CESPED = [(-181.3, 61.3), (-210.0, 109.4), (-183.1, 125.6), (-154.4, 77.5)], [(-162.0, 34.0), (-176.0, 50.0), (-153.0, 77.0), (-138.0, 44.0)], [(-125.0, 9.0), (-138.0, 27.0), (-130.0, 31.0), (-119.0, 13.0)]


def _dist_linea(x, z, L):
    from .terreno import dist_segmentos
    P = np.array(L, float)
    return dist_segmentos(np.asarray(x, float), np.asarray(z, float), np.concatenate([P[:-1], P[1:]], 1))


def paraje(x, z):
    """0 secano, 1 vega, 2 soto, 3 pinar (arrays)."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    out = np.zeros(len(x), int)
    out[(x < np.interp(z, CAUCE[:, 0], CAUCE[:, 1]) - 8) & (np.abs(z - 20) < 400) & (x > -480)] = 1
    out[_dist_linea(x, z, PINAR) < 24] = 3
    out[_dist_linea(x, z, SOTO) < 26] = 2
    return out


def especie(p, e, h, R, r):
    """(id, escala) para una copa medida: p paraje; e 0 almendro, 1 olivo, 2 pino, 3 mata, -1 sin clasificar; h alto; R radio."""
    k = r.random()
    if p == 3 and h > 4.5 or e == 2 and h > 5:
        c = 'pine_tree_01' if h > 9 and k < .7 or k < .3 else 'pine_tree_02'
        if p == 3 and k > .8:
            c = 'mulberry_tree_01'
    elif p == 2:
        c = ('pine_tree_02' if k < .16 else 'mulberry_tree_01') if h > 7 else \
            ('mulberry_tree_01' if k < .40 else 'fig_tree_01' if k < .68 else 'plaza_tree_01' if k < .84 else 'olive_tree_01') if h > 3 else ('fig_tree_01' if k < .5 else 'plaza_tree_02' if k < .7 else 'olive_tree_02')
    elif p == 1:
        if h > 6.5:
            c = 'mulberry_tree_01' if k < .75 else 'pine_tree_02'
        elif e == 1 or k < .30:
            c = 'olive_tree_01' if R > 1.9 or k < .1 else 'olive_tree_02'
        else:
            c = 'plaza_tree_02' if k < .62 else 'plaza_tree_01' if k < .72 else 'fig_tree_01' if k < .80 else 'almond_tree_01' if k < .9 else 'almond_tree_02'
    elif h > 7:
        c = 'pine_tree_01' if k < .45 else 'pine_tree_02' if k < .8 else 'mulberry_tree_01'
    elif R > 3.2 and h > 3.2:                                                # algarrobo: copa ancha, baja y muy verde
        c = 'mulberry_tree_01' if k < .45 else 'olive_tree_01' if k < .8 else 'fig_tree_01'
    elif e == 1:
        c = 'olive_tree_01' if k < .55 else 'olive_tree_02'
    elif e == 0:
        c = 'almond_tree_01' if k < .5 else 'almond_tree_02' if k < .92 else 'olive_tree_02'
    else:
        c = r.choice(['olive_tree_01', 'olive_tree_02', 'almond_tree_01', 'almond_tree_02', 'almond_tree_02', 'fig_tree_01'])
    H, W = KIT[c]
    s = (h / H) ** .72 * (max(.8, 2 * R) / W) ** .28 * r.uniform(.9, 1.1)
    return c, min(TOPE.get(c, 1.5), max(.42, s))


def mata(p, h, r, pend=0.3):
    """(id, escala) para un matorral de alto h."""
    k = r.random()
    if h > 1.9 and k < .5:
        return ('olive_tree_02', max(.42, h / 4.4)) if k < .3 else ('almond_tree_02', max(.42, h / 4.4))
    c = 'dry_shrub_01' if k < .56 else 'esparto_01' if k < .84 else 'dry_shrub_02' if k < .93 else 'prickly_pear_01' if k < .965 else 'agave_01'
    return c, min(2.3, max(.7, h / KIT[c][0])) if c != 'agave_01' else r.uniform(.6, 1.1)


class Sitio:
    """Qué hay en cada punto: zona de suelo, casas y calles."""

    def __init__(self, ctx):
        D = self.D = ctx.datos
        self.Z = [(q, np.array([p[:2] for p in q.anillos[0]])) for q in D.zonas_suelo(campo=True) if q.tipo != 'muro']
        self.caja = np.array([(*r.min(0), *r.max(0)) for _, r in self.Z])
        self.partes = [(p, np.array(p.anillos[0])) for p in D.partes()]
        self.caj = np.array([(*q.min(0), *q.max(0)) for _, q in self.partes])
        S = [(*a[:2], *c[:2]) for _, q in self.partes for a, c in zip(q, np.roll(q, -1, 0))]
        self.muros = np.array(S, float)
        self.eje = np.array([(*a[:2], *c[:2]) for t in D.tramos().values() for a, c in zip(t.eje, t.eje[1:])], float)
        from .terreno import MATERIAL
        self.tipo = ['tierra' if q.tipo in DURO and MATERIAL.get(q.id) == 'alb_tierra' else q.tipo for q, _ in self.Z]
        D_ = [(*p[:2], *c[:2]) for (q, _), t in zip(self.Z, self.tipo) if t in DURO for an in q.anillos for p, c in zip(an, an[1:] + an[:1])]
        self.duro = np.array(D_, float)
        V = json.load(open(os.path.join(b.DERIVADOS, 'verdor.json'), encoding='utf-8'))
        self.V, self.vm, self.vp = np.array([list(f) for f in V['filas']]), V['medio'], V['paso']
        r = np.random.default_rng(3)
        for i, (q, a) in enumerate(self.Z):                                  # patios que en la ortofoto son huerto o tierra con árboles
            if q.tipo == 'patio' and q.area > 55:
                x, z = r.uniform(a[:, 0].min(), a[:, 0].max(), 3000), r.uniform(a[:, 1].min(), a[:, 1].max(), 3000)
                m = b.dentro_anillos(q.anillos, x, z)
                if q.solar and q.area > 120 or (self.verdor(x[m], z[m]) != '.').mean() > .25:      # un solar grande ya es de tierra en terreno.py
                    self.tipo[i] = 'tierra'
        self.huertos = [q for i, (q, _) in enumerate(self.Z) if q.tipo == 'patio' and self.tipo[i] == 'tierra']
        self.ajenas = [q['anillo'] for q in ctx.zonas_suelo if q.get('modulo') not in ('terreno', 'entorno')]

    def pie_huerta(self, x, z):
        from .fuente import PASEO, PIE_HUERTA
        from .terreno import dist_segmentos
        s = lambda P: np.array([(*a, *c) for a, c in zip(P, P[1:])], float)  # noqa: E731
        return b.dentro_anillos([PASEO + PIE_HUERTA], x, z) & (dist_segmentos(x, z, s(PASEO)) > 2.2) & (dist_segmentos(x, z, s(PIE_HUERTA)) > .3)

    def zona(self, x, z):
        """tipo de zona en cada punto ('' fuera de todas) y su índice."""
        t, k = np.full(len(x), '', object), np.full(len(x), -1)
        for i, (q, r) in enumerate(self.Z):
            c = self.caja[i]
            m = np.flatnonzero((x >= c[0]) & (x <= c[2]) & (z >= c[1]) & (z <= c[3]) & (k < 0))
            if len(m):
                m = m[b.dentro_anillos(q.anillos, x[m], z[m])]
                t[m], k[m] = self.tipo[i], i
        for an in self.ajenas:
            a = np.array(an, float)
            m = np.flatnonzero((x >= a[:, 0].min()) & (x <= a[:, 0].max()) & (z >= a[:, 1].min()) & (z <= a[:, 1].max()))
            if len(m):
                m = m[b.dentro_anillos([an], x[m], z[m])]
                t[m], k[m] = 'ajena', -2
        return t, k

    def verdor(self, x, z):
        """'.' pelado, ',' hierba, 'o' matorral, 'O' cerrado; '' fuera de la imagen."""
        x, z = np.asarray(x, float), np.asarray(z, float)
        n = len(self.V)
        i, j = ((z + self.vm) / self.vp).astype(int), ((x + self.vm) / self.vp).astype(int)
        ok = (np.abs(x) < self.vm) & (np.abs(z) < self.vm)
        return np.where(ok, self.V[np.clip(i, 0, n - 1), np.clip(j, 0, n - 1)], '')

    def claro(self, x, z):
        o = np.zeros(len(x), bool)
        for a, c, r in CLAROS:
            o |= np.hypot(x - a, z - c) < r
        return o

    def en_casa(self, x, z):
        o = np.zeros(len(x), bool)
        for (p, q), c in zip(self.partes, self.caj):
            m = np.flatnonzero((x >= c[0]) & (x <= c[2]) & (z >= c[1]) & (z <= c[3]) & ~o)
            if len(m):
                o[m] = b.dentro_anillos(p.anillos, x[m], z[m])
        return o

    def a_casa(self, x, z):
        from .terreno import dist_segmentos
        return dist_segmentos(x, z, self.muros)

    def a_duro(self, x, z):
        """distancia al borde de lo que se pisa (calzadas, aceras, plazas)."""
        from .terreno import dist_segmentos
        x, z = np.asarray(x, float), np.asarray(z, float)
        out = np.full(len(x), 99.0)
        c = (self.duro[:, [0, 1]] + self.duro[:, [2, 3]]) / 2
        for i in range(0, len(x), 400):
            a, e = x[i:i + 400], z[i:i + 400]
            m = (c[:, 0] > a.min() - 14) & (c[:, 0] < a.max() + 14) & (c[:, 1] > e.min() - 14) & (c[:, 1] < e.max() + 14)
            if m.any():
                out[i:i + 400] = np.minimum(99, dist_segmentos(a, e, self.duro[m]))
        return out

    def a_calle(self, x, z):
        from .terreno import dist_segmentos
        return dist_segmentos(x, z, self.eje)


def _fuera(c, x, z):
    return np.hypot(np.maximum(np.maximum(c[0] - x, x - c[2]), 0), np.maximum(np.maximum(c[1] - z, z - c[3]), 0))


def cabe(c, s, duro):
    """escala con la que la copa no estorba en la calle: por debajo de 2,6 m no puede volar más de medio metro sobre lo que se pisa. None: no cabe."""
    H, W = KIT[c]
    lim = duro + (99 if H * s * COPA.get(c, .15) > 2.6 else .5)
    if W / 2 * s > lim:
        s = lim / (W / 2)
    return s if s >= .42 else None


class Siembra:
    def __init__(self, ctx, S):
        self.ctx, self.S, self.out, self.n = ctx, S, {}, 0
        self.copas = np.zeros((520, 520), bool)                              # suelo tapado por alguna copa, casillas de 1 m en ±260

    def tapa(self, x, z, r):
        i0, i1, j0, j1 = int(z - r + 260), int(z + r + 261), int(x - r + 260), int(x + r + 261)
        if i0 < 0 or j0 < 0 or i1 > 520 or j1 > 520:
            return
        Z, X = np.mgrid[i0:i1, j0:j1]
        self.copas[i0:i1, j0:j1] |= np.hypot(X - 259.5 - x, Z - 259.5 - z) < r

    def pon(self, c, x, z, r, s, y=None, giro=None):
        y = float(self.ctx.datos.altura(x, z)) if y is None else y
        self.out.setdefault(c, []).extend((round(float(x), 2), round(float(y), 2), round(float(z), 2), round(r.uniform(0, 6.283) if giro is None else giro, 2), round(float(s), 2)))
        self.n += 1
        if KIT[c][0] > 2:
            self.tapa(float(x), float(z), KIT[c][1] / 2 * s * .92)


def arboles(ctx, S, siembra):
    """Copas de verdad. Las que quedan donde se anda van como objetos (paran las balas); las demás, en `arboles`."""
    D = ctx.datos
    J = json.load(open(os.path.join(b.DERIVADOS, 'arbolado_lejano.json'), encoding='utf-8'))
    L = np.array(J['arboles'], float)
    T = np.array([(a['x'], a['y'], a['z'], a['alto'], a['radio'], -1, 0) for a in D.arboles()], float)
    T = T[_fuera(D.ZONA, T[:, 0], T[:, 2]) == 0]
    A = np.concatenate([T, L])
    d = _fuera(D.ZONA, A[:, 0], A[:, 2])
    cerca = np.flatnonzero(d < 170)
    lejos = np.flatnonzero(d >= 170)
    x, z, h, R = A[cerca, 0].copy(), A[cerca, 2].copy(), A[cerca, 3], A[cerca, 4]
    casa, via = S.a_casa(x, z), S.a_calle(x, z)
    dentro = S.en_casa(x, z)
    tipo, _ = S.zona(x, z)
    ya = [(p['pos'][0], p['pos'][2], KIT[p['id']][1] / 2 * p.get('scale', 1)) for p in ctx.props if p.get('id') in KIT and KIT[p['id']][0] > 2]
    n = nk = 0
    for c, px, pz, s, g in FIJOS:
        ya.append((px, pz, KIT[c][1] / 2 * s * (1.25 if 'pine' in c else 1)))
        siembra.tapa(px, pz, KIT[c][1] / 2 * s)
        if ctx.prop(c, px, pz, g, y=float(D.altura(px, pz)), escala=s) is not False:
            nk += 1
    r, puestos = b.azar('pinar'), []
    for _ in range(1400):
        px, pz = r.uniform(-113, -81), r.uniform(7, 74)
        if len(puestos) >= 27 or not b.dentro_anillos([PINOS], np.array([px]), np.array([pz]))[0] or any(math.dist((px, pz), q) < 4.4 for q in puestos):
            continue
        t, _ = S.zona(np.array([px]), np.array([pz]))
        va = float(S.a_calle(np.array([px]), np.array([pz]))[0])
        if t[0] not in VERDES or va < 3.2 or float(S.a_duro([px], [pz])[0]) < 1.9 or math.dist((px, pz), (-83.0, 33.0)) < 7.5 or float(S.a_casa(np.array([px]), np.array([pz]))[0]) < 5:
            continue
        c = 'pine_tree_01' if r.random() < .55 else 'pine_tree_02'
        s = r.uniform(.85, 1.3) if c == 'pine_tree_01' else r.uniform(1.0, 1.5)
        puestos.append((px, pz))
        ya.append((px, pz, KIT[c][1] / 2 * s))
        if px > -99.5 and va < 12 and ctx.prop(c, px, pz, r.uniform(0, 6.28), escala=round(s, 2)) is not False:
            siembra.tapa(px, pz, KIT[c][1] / 2 * s * .9)
            nk += 1
        else:
            siembra.pon(c, px, pz, r, s)
            n += 1
    print(f'[entorno] pinar de la carretera: {len(puestos)} pinos')
    orden = np.argsort(np.minimum(via, 60) - .5 * np.minimum(h, 12), kind='stable')
    mat = A[cerca, 5] == 3
    for i in orden:
        r = b.azar('arbol', round(float(x[i]), 1), round(float(z[i]), 1))
        px, pz = float(x[i]), float(z[i])
        hondo = max(1.0, .75 * min(R[i], .45 * h[i]))                        # lo que necesita la copa hasta la pared o el eje de la calle
        malo = dentro[i] or tipo[i] not in VERDES and tipo[i] != 'patio' or casa[i] < (.8 if h[i] < 3 else 1.5) or via[i] < 3.4 and d[cerca[i]] < 60
        if malo:                                                             # la copa asoma por encima de la calle o del tejado: el pie, en la tierra de al lado
            if mat[i] or d[cerca[i]] > 60:
                continue
            q = [(px + t * math.cos(a), pz + t * math.sin(a)) for t in (1.5, 2.5, 3.5, 4.5) for a in np.arange(0, 6.28, .524)]
            X, Z = np.array(q).T
            t, _ = S.zona(X, Z)
            ok = np.isin(t, VERDES) & (S.a_casa(X, Z) > min(2.2, hondo)) & (S.a_calle(X, Z) > 3.6) & ~S.en_casa(X, Z)
            if not ok.any():
                continue
            px, pz = float(X[ok.argmax()]), float(Z[ok.argmax()])
        c, s = mata(0, h[i], r) if mat[i] else especie(int(paraje([px], [pz])[0]), int(A[cerca[i], 5]), h[i], R[i], r)
        anc = KIT[c][1] / 2 * s
        if not mat[i] and any(math.hypot(px - q[0], pz - q[1]) < .62 * (anc + q[2]) for q in ya):
            continue
        va = float(S.a_calle(np.array([px]), np.array([pz]))[0])
        ca = float(S.a_casa(np.array([px]), np.array([pz]))[0])
        s = min(s, max(.42, s * 1.25 * min(ca / max(.1, anc), 1.0))) if ca < anc else s
        if va < anc + 1.6 and h[i] < 7 and d[cerca[i]] < 20:                 # copa a la altura de los ojos encima de la calzada
            s = max(.42, s * (va - 1.4) / anc)
        if d[cerca[i]] < 30:
            s = cabe(c, s, float(S.a_duro([px], [pz])[0]))
            if s is None or any(math.hypot(px - a, pz - e) < q + (0 if 'pine' in c else .8 * KIT[c][1] / 2 * s) for a, e, q in CLAROS):
                continue
        if not mat[i]:
            ya.append((px, pz, KIT[c][1] / 2 * s))
        if d[cerca[i]] < 6 and va < 26 and not mat[i]:
            if ctx.prop(c, px, pz, r.uniform(0, 6.28), escala=round(s, 2)) is not False:
                nk += 1
                siembra.tapa(px, pz, KIT[c][1] / 2 * s * .92)
                continue
        siembra.pon(c, px, pz, r, s)
        n += 1
    P = paraje(A[lejos, 0], A[lejos, 2])
    for i, p in zip(lejos, P):
        r = b.azar('arbol', round(float(A[i, 0]), 1), round(float(A[i, 2]), 1))
        c, s = mata(p, A[i, 3], r) if A[i, 5] == 3 else especie(int(p), int(A[i, 5]), A[i, 3], A[i, 4], r)
        siembra.pon(c, A[i, 0], A[i, 2], r, s, float(A[i, 1]))
        n += 1
    return n, nk


def espesura(ctx, S, siembra):
    """Donde la ortofoto está cerrada de verde y ninguna copa medida lo cubre: zarzas, higueras bravas, ailantos y retamas de 1 a 4 m."""
    D = ctx.datos
    n = 0
    J, I = np.meshgrid(np.arange(-248.5, 249), np.arange(-248.5, 249))
    x, z = J.ravel(), I.ravel()
    v = S.verdor(x, z)
    m = np.isin(v, ('O', 'o'))
    x, z, v = x[m], z[m], v[m]
    t, _ = S.zona(x, z)
    m = np.isin(t, VERDES) & ~S.en_casa(x, z)
    for an in CESPED:
        m &= ~b.dentro_anillos([an], x, z)
    x, z, v, t = x[m], z[m], v[m], t[m]
    r0 = np.random.default_rng(b.azar('espesura').randrange(1 << 30))
    o = r0.permutation(len(x))
    x, z, v = x[o] + r0.uniform(-.45, .45, len(o)), z[o] + r0.uniform(-.45, .45, len(o)), v[o]
    ca, via, p, d = S.a_casa(x, z), S.a_calle(x, z), paraje(x, z), _fuera(D.ZONA, x, z)
    duro = np.full(len(x), 99.0)
    duro[d < 30] = S.a_duro(x[d < 30], z[d < 30])
    for i in range(len(x)):
        if siembra.copas[int(z[i] + 260), int(x[i] + 260)]:
            continue
        r = b.azar('espesura', round(float(x[i]), 1), round(float(z[i]), 1))
        k = r.random()
        if v[i] == 'o':
            if k > (.5 if d[i] < 15 else .3):
                continue
            c, s = ('dry_shrub_01', r.uniform(1.2, 2.2)) if r.random() < .8 else ('olive_tree_02', r.uniform(.42, .6))
        elif p[i] == 1:
            c = 'plaza_tree_02' if k < .40 else 'olive_tree_01' if k < .58 else 'fig_tree_01' if k < .72 else 'almond_tree_02' if k < .82 else 'dry_shrub_01'
            s = r.uniform(.5, .8)
        elif p[i] == 3:
            c = 'pine_tree_02' if k < .34 else 'mulberry_tree_01' if k < .46 else 'olive_tree_02' if k < .66 else 'dry_shrub_01'
            s = r.uniform(.5, .85)
        else:
            c = 'mulberry_tree_01' if k < .26 else 'fig_tree_01' if k < .52 else 'plaza_tree_01' if k < .66 else 'olive_tree_01' if k < .76 else 'dry_shrub_01'
            s = r.uniform(.42, .68) if c == 'mulberry_tree_01' else r.uniform(.45, .85)
        if d[i] > 15 and KIT[c][0] > 2:
            s *= 1.25
        if c == 'dry_shrub_01':
            s = max(s, r.uniform(1.6, 2.6))
        R = KIT[c][1] / 2 * s
        if any(math.hypot(x[i] - a, z[i] - e) < q + R * .8 for a, e, q in CLAROS):
            continue
        lim = min(ca[i] / .8, (via[i] - 1.7) if d[i] < 30 else 99, duro[i] + .3)
        if lim < .5:
            continue
        if R > lim:
            s, R = s * lim / R, lim
            if s < .42 and KIT[c][0] > 2:
                c, s = 'dry_shrub_01', min(2.0, 2 * lim / 1.09)
                R = .55 * s
        siembra.pon(c, x[i], z[i], r, s)
        siembra.tapa(float(x[i]), float(z[i]), R * (1.1 if d[i] < 15 else 1.45))
        n += 1
    return n


def matorral(ctx, S, siembra):
    """Matas bajas. Punto a punto según ruido a tres escalas: corros cerrados, calvas y sendas; en lo muy pendiente, menos esparto."""
    from .terreno import ruido
    D = ctx.datos
    n = 0
    for nombre, caja, m2, borde in (('cuneta', (-104, -134, 104, 134), .45, .3), ('cerca', (-118, -148, 118, 148), 3.6, .35), ('media', (-165, -195, 165, 195), 9.0, .5), ('lejos', (-250, -262, 250, 262), 26.0, .8)):
        r = np.random.default_rng(b.azar('matorral', nombre).randrange(1 << 30))
        k = int((caja[2] - caja[0]) * (caja[3] - caja[1]) / m2)
        x, z = r.uniform(caja[0], caja[2], k), r.uniform(caja[1], caja[3], k)
        if nombre in ('media', 'lejos'):                                                # el anillo que queda fuera del anterior
            c0 = (-118, -148, 118, 148) if nombre == 'media' else (-165, -195, 165, 195)
            m = _fuera(c0, x, z) > 0
            x, z = x[m], z[m]
        w = ruido(x, z, 3.2, 31) * .35 + ruido(x, z, 11.0, 21) * .45 + ruido(x, z, 38.0, 22) * .5
        m = r.random(len(x)) < np.clip((w - .42) * 1.9, .05, 1) if nombre != 'cuneta' else r.random(len(x)) < np.clip((w - .25) * 1.6, .3, 1)
        x, z = x[m], z[m]
        t, _ = S.zona(x, z)
        m = np.isin(t, VERDES) & ~S.en_casa(x, z)
        if nombre == 'cuneta':                  # entre el bordillo y el muro encalado (foto 055): lo dibuja fuente.py
            m |= S.pie_huerta(x, z)
        x, z, t = x[m], z[m], t[m]
        m = (S.a_casa(x, z) > borde) & (S.a_calle(x, z) > 1.9)
        x, z, t = x[m], z[m], t[m]
        m = ~siembra.copas[np.clip((z + 260).astype(int), 0, 519), np.clip((x + 260).astype(int), 0, 519)] | (r.random(len(x)) < .15)
        for an in CESPED:
            m &= ~b.dentro_anillos([an], x, z)
        m &= ~S.claro(x, z)
        x, z, t = x[m], z[m], t[m]
        if nombre == 'cuneta':                                               # hierba seca y baja a la vera de lo que se pisa
            q = S.a_duro(x, z)
            m = (q > .15) & (r.random(len(x)) < np.clip(1.25 - q / 6.5, 0, 1))
            x, z, t = x[m], z[m], t[m]
        e = .5
        gx, gz = (D.altura(x + e, z) - D.altura(x - e, z)) / (2 * e), (D.altura(x, z + e) - D.altura(x, z - e)) / (2 * e)
        pe = np.hypot(gx, gz)
        # cauce de grava: ralo; escalón entre dos suelos: fuera
        m = (pe < 1.9) & (r.random(len(x)) < np.where(t == 'barranco', .5, 1.0))
        x, z, pe = x[m], z[m], pe[m]
        p, y = paraje(x, z), D.altura(x, z)
        for i in range(len(x)):
            q = b.azar('mata', round(float(x[i]), 1), round(float(z[i]), 1))
            k = q.random()
            verde = p[i] in (1, 2)
            if pe[i] > .75:
                c = 'dry_shrub_01' if k < .5 else 'dry_shrub_02' if k < .9 else 'esparto_01'
            elif verde:
                c = 'dry_shrub_01' if k < .62 else 'dry_shrub_02' if k < .8 else 'esparto_01'
            else:
                c = 'esparto_01' if k < .60 else 'dry_shrub_02' if k < .82 else 'dry_shrub_01' if k < .992 else 'prickly_pear_01'
            if nombre == 'cuneta':
                c = 'esparto_01' if k < .74 else 'dry_shrub_02'
                siembra.pon(c, x[i], z[i], q, q.uniform(.17, .36) * (1.35 if q.random() < .15 else 1) if c == 'esparto_01' else q.uniform(.35, .75), float(y[i]) - .02)
                n += 1
                continue
            s = q.uniform(.5, 1.0) ** (1.3 if q.random() < .7 else .3) * (1.25 if c != 'esparto_01' else 1.0)
            siembra.pon(c, x[i], z[i], q, max(.42, s), float(y[i]))
            n += 1
    return n


def escribe_campo(ctx, out):
    """Deja el campo en ctx.arboles y se asegura de que llega al JSON. Si build_map.py ya lo escribe, no hace nada más."""
    ctx.arboles = out
    m = sys.modules.get('__main__')
    f = getattr(m, 'gameplay_json', None)
    if f is None or getattr(f, 'con_arboles', False) or 'arboles' in f.__code__.co_consts:
        return

    def gameplay_json(B, c, lots, path, *a, **k):
        f(B, c, lots, path, *a, **k)
        L = getattr(c, 'arboles', None)
        if L:
            d = json.load(open(path))
            d['arboles'] = L
            with open(path + '.tmp~', 'w') as g:
                json.dump(d, g, separators=(',', ':'))
            os.replace(path + '.tmp~', path)
            print(f'[paisaje] arboles: {sum(map(len, L.values())) // 5} plantas, {len(json.dumps(L, separators=(",", ":"))) / 1e6:.2f} MB de JSON')
    gameplay_json.con_arboles = True
    m.gameplay_json = gameplay_json
