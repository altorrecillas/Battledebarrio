"""Plantas del barrio, con el motor de costa_pinos.py y su atlas (mp_costa_hojas, mp_costa_corteza): olivo joven de macetón, pino caído (madera y copa aparte),
morera desmochada y rama caída (los setos altos y la poda están en seto.py). Python del sistema, sin Blender.

    python3 -m costa_bar.verde <salida> [ids]
"""
import json
import math
import os
import sys

import numpy as np

import costa_pinos as P
from costa_veh.salida import funde

u_ = P.unit
pi = math.pi
OLIVO = dict(atlas='mp_costa', wrap=.32, trans=[1.05, 1.06, .70], transK=.6, rough=1.05, normalScale=.45, albedo=1.05, tone=.7)
MATA = dict(atlas='mp_costa', wrap=.34, trans=[1.08, 1.12, .42], transK=.7, rough=.95, normalScale=.5, albedo=1.0, tone=.5)


def quieto(ids_o_n, osc=.8):
    """atributos de madera que no se mueve."""
    return lambda p, r_: (0 * p, np.broadcast_to((.5, osc), (len(p), 2)))


def suelda(cajas):
    """prismas convexos [(P (8, 3))…] con las esquinas (abajo 0-3, arriba 4-7) → una sola malla de colisión."""
    V, T, n = [], [], 0
    for q in cajas:
        q = np.asarray(q, float)
        m = len(q) // 2
        t = [(0, i, i + 1) for i in range(1, m - 1)] + [(m, m + i + 1, m + i) for i in range(1, m - 1)]
        for i in range(m):
            j = (i + 1) % m
            t += [(i, m + j, j), (i, m + i, m + j)]
        t = np.array(t)
        c = q.mean(0)
        g = np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]])
        mal = (g * (q[t].mean(1) - c)).sum(1) < 0
        t[mal] = t[mal][:, ::-1]
        V.append(q); T.append(t + n); n += len(q)                                                    # noqa: E702
    return np.concatenate(V), np.concatenate(T)


def une(cols):
    n, V, T = 0, [], []
    for v, t in cols:
        V.append(np.asarray(v, float)); T.append(np.asarray(t).reshape(-1, 3) + n); n += len(v)      # noqa: E702
    return np.concatenate(V), np.concatenate(T)


# ------------------------------------------------------------------------------------------------ olivo joven
def olivo(pid):
    """olivo de 1,35 m para el macetón: pivote al pie, tronco retorcido que se abre en cuatro y copa redonda, clara y gris."""
    rng = np.random.default_rng(83)
    E = P.Esq()
    tr = E.cadena(P.tuerce(P.bezier([(0, -.10, 0), (.05, .18, .02), (-.05, .36, -.03), (.02, .55, .01)], 12), rng, .016, 2.2))
    masas = []
    for a, y, R in ((.3, .98, .33), (1.9, 1.08, .33), (3.3, .94, .34), (4.7, 1.04, .32), (0, 1.32, .29), (2.6, .74, .25), (5.6, .72, .25)):
        q = .42 if y < 1.3 else .05
        masas.append((np.array((q * math.cos(a), y, q * math.sin(a))), np.array((R, R * .82, R))))
    for k in range(5):
        d = masas[k][0] - E.p[tr[-1]]
        q = P.bezier([E.p[tr[-1 - k % 3]], E.p[tr[-1]] + d * .35 + (0, .06, 0), masas[k][0] - (0, .06, 0)], 7)
        E.cadena(P.tuerce(q, rng, .02, 2)[1:], tr[-1 - k % 3])
    fijos = len(E.p)
    A, M = [], []
    for k, (c, r) in enumerate(masas):
        n = 46
        A.append(c + u_(rng.normal(size=(n, 3))) * (rng.random(n) ** .45)[:, None] * r)
        M += [k] * n
    P.coloniza(E, np.concatenate(A), np.array(M), rng, di=.55, dk=.07, paso=.055, tropismo=(0, .12, 0), desde=len(tr) - 3)
    E.cierra(r_punta=.0022, r_tronco=.050, suaviza=2, fijos=len(tr))
    H, centro = 1.5, np.array((0, 1.0, 0))
    fase = {k: v for k, v in zip(np.unique(E.rama), rng.random(len(np.unique(E.rama))))}
    pu = np.array([i for i in range(fijos, len(E.P)) if E.largo[i] < .16])
    ns = 760
    el = rng.choice(pu, ns, replace=len(pu) < ns)
    mc, mr, ms = np.array([m[0] for m in masas]), np.array([m[1] for m in masas]), np.maximum(np.array(E.m), 0)
    fuera = u_((E.P[el] - mc[ms[el]]) / mr[ms[el]])
    Y = u_(E.dir[el] * .7 + fuera * .5 + (0, .35, 0) + rng.normal(0, .45, (ns, 3)))
    Z = u_(fuera * .6 + (0, .6, 0) + rng.normal(0, .7, (ns, 3)))
    al = .215 * rng.uniform(.8, 1.2, ns)                                                       # la adelfa a menos de la mitad de su talla: hoja de 6 cm
    B = E.P[el] - Y * (al * .12)[:, None]
    copa = P.Copa(B + Y * (al * .5)[:, None], .22 * al ** 2, .12, .55)
    Ar = P.Arbol(E, masas, copa, H, centro, fase, aleteo=.6, r_rama=.02)
    jit, cual = rng.random(ns), rng.integers(1, 3, ns)
    lote = lambda ids, k: P.junta([P.tarjetas(f'adelfa_{c}', B[q], Y[q], Z[q], al[q] * k, nu=1, nv=1, cae=.08, comba=0, atrib=Ar.atr(el[q], jit[q]), normales=Ar.nor(el[q], Y[q])) for c in (1, 2) for q in [ids[cual[ids] == c]]])     # noqa: E731
    lad = lambda r: 9 if r > .035 else 6 if r > .012 else 4 if r > .006 else 3                  # noqa: E731
    c0 = P.ramas(E, Ar.nudo, .0026, lad, 'chopo', 'ramita_clara', tol=lambda r: .12 * r + .004, corte=.018)
    c1 = P.ramas(E, Ar.nudo, .010, lambda r: 5 if r > .03 else 3, 'chopo', 'ramita_clara', tol=lambda r: .3 * r + .01, corte=.018)
    ids = np.arange(ns)
    e = P.escribe(pid, [dict(hojas=lote(ids, 1.0), corteza=c0), dict(hojas=lote(ids[::4], 1.95), corteza=c1)], None, dict(surface='grass', wind=1, lod_dist=20, foliage='mp_costa'),
                  dict(OLIVO, cob=P.cob_media(['adelfa_1', 'adelfa_2'])), carpeta=SAL)
    e['notes'] = 'Olivo joven para mp_maceton_olivo (a 1,20 m de su pie). Color de instancia [0.95, 0.98, 1.15] para el gris de la hoja. Sin colisión.'
    return e


# ------------------------------------------------------------------------------------------------ pino caído
# El pivote es el pie del cepellón; el árbol cae hacia +z. Medidas del trazado (copa de x −5,2 a 2,4 y z de 8,2 a 15,6, hasta 2,7 m de alto; tronco de 8 m)
ROTO = 5.6


def eje_pino():
    a = P.bezier([(0, .62, -.25), (.02, .60, 1.5), (-.04, .50, 3.6), (-.02, .40, ROTO)], 22)
    b = P.bezier([(.10, .46, ROTO + .05), (-.05, .40, 7.2), (-.45, .55, 9.2), (-1.0, .95, 11.4), (-1.3, 1.25, 12.6)], 24)
    return a, b


_PINO = {}


def armazon():
    if _PINO:
        return _PINO
    rng = np.random.default_rng(47)
    a, b = eje_pino()
    E = P.Esq()
    t1 = E.cadena(P.tuerce(a, rng, .03, 1.2))
    t2 = E.cadena(P.tuerce(b, rng, .05, 1.2), t1[-1])
    # masas de copa aplastadas contra el suelo, en el hueco del trazado
    hueco = np.array([(-4.9, 8.9), (-4.4, 14.9), (-1.4, 15.3), (1.1, 14.5), (1.4, 9.6), (-1.6, 8.5)])      # a +X va la tapia del callejón
    masas, k = [], 0
    while len(masas) < 44 and k < 30000:
        k += 1
        p = np.array((rng.uniform(-5, 2.3), 0, rng.uniform(8.4, 15.4)))
        ruedo = len(masas) < 20                                                              # las ramas que han quedado debajo, aplastadas contra el suelo
        if not P_dentro(hueco, p[0], p[2], .55):
            continue
        borde = min(1.0, dist_borde(hueco, p[0], p[2]) / 1.6)
        r = np.array((rng.uniform(.75, 1.15), rng.uniform(.38, .58), rng.uniform(.75, 1.15)))
        p[1] = rng.uniform(.16, .34) if ruedo else rng.uniform(.5, .6 + 1.6 * borde)
        if all(np.linalg.norm((p - o[0]) / (1.0, .62, 1.0)) > (.44 if ruedo else .50) * (r[0] + o[1][0]) for o in masas):
            masas.append((p, r))
    for i, (p, r) in enumerate(sorted(masas, key=lambda m: -m[0][1])[:9]):                    # ramas madre hacia las masas altas
        j = t2[min(int(np.interp(p[2], [7.5, 14.5], [6, 23])), len(t2) - 1)]
        d = p - E.p[j]
        q = P.bezier([E.p[j], E.p[j] + d * .4 + (0, .25, 0), p - (0, r[1] * .4, 0)], max(5, int(np.linalg.norm(d) / .2)))
        E.cadena(P.tuerce(q, rng, .07, 1.5)[1:], j)
    fijos = len(E.p)
    A, M = P.atractores(rng, masas, 56)
    A[:, 1] = np.maximum(A[:, 1], .07)
    P.coloniza(E, A, M, rng, di=1.0, dk=.2, paso=.17, tropismo=(0, .06, .05), desde=len(t1) + 5)
    E.cierra(r_punta=.0042, r_tronco=.30, suaviza=2, fijos=len(t1) + len(t2))
    E.P[:, 1] = np.maximum(E.P[:, 1], .05)
    it = np.array(t1 + t2)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(E.P[it], axis=0), axis=1))])
    E.r[it] = np.interp(s, [0, 1.0, 6, 9, s[-1]], [.33, .28, .235, .17, .05])
    _PINO.update(E=E, masas=masas, t1=t1, t2=t2, fijos=fijos, rng=rng)
    return _PINO


def P_dentro(poli, x, z, margen=0.0):
    n, d = len(poli), False
    j = n - 1
    for i in range(n):
        (x0, z0), (x1, z1) = poli[i], poli[j]
        if (z0 > z) != (z1 > z) and x < (x1 - x0) * (z - z0) / (z1 - z0) + x0:
            d = not d
        j = i
    return d and dist_borde(poli, x, z) > margen


def dist_borde(poli, x, z):
    p, m = np.array((x, z)), 9e9
    for i in range(len(poli)):
        a, b = poli[i], poli[(i + 1) % len(poli)]
        t = np.clip(np.dot(p - a, b - a) / np.dot(b - a, b - a), 0, 1)
        m = min(m, np.linalg.norm(p - a - t * (b - a)))
    return m


def astillas(p, d, r, rng, n=11, largo=.55):
    """madera abierta en la rotura: cuñas claras que salen del tronco."""
    out = []
    a = u_(np.cross(d, (0, 1, 0)))
    b = np.cross(d, a)
    for i in range(n):
        g = 2 * pi * i / n + rng.uniform(-.2, .2)
        o = p + (a * math.cos(g) + b * math.sin(g)) * r * rng.uniform(.35, .88)
        l_ = largo * rng.uniform(.35, 1.0)
        q = o + d * l_ + (a * math.cos(g) + b * math.sin(g)) * l_ * rng.uniform(-.05, .22)
        out.append(P.tubo([o - d * .12, (o + q) / 2 + rng.normal(0, .012, 3), q], [r * .26, r * .17, .004], 'ramita_clara', 4, quieto(0, .85), v0=rng.random()))
    return out


def pino_madera(pid):
    """tronco partido, tocones y ramas gordas: lo que para las balas."""
    q = armazon()
    E, t1, t2 = q['E'], q['t1'], q['t2']
    rng = np.random.default_rng(5)
    AT = lambda ids: (np.zeros((len(ids), 3)), np.stack([0 * E.r[ids] + .5, np.clip(.45 + E.P[ids][:, 1] * .5, .45, .95)], 1))               # noqa: E731

    def tronco(ids, lados, paso, rel):
        ids = np.array(ids)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(E.P[ids], axis=0), axis=1))])
        ss = np.linspace(0, s[-1], max(3, int(s[-1] / paso)))
        X = np.stack([np.interp(ss, s, E.P[ids][:, k]) for k in range(3)], 1)
        R = np.interp(ss, s, E.r[ids])
        return P.tubo(X, R, 'pino', lados, lambda p, r_: (0 * p, np.stack([0 * p[:, 0] + .5, np.full(len(p), .8)], 1)), vueltas_u=2 if R.max() > .15 else 1, relieve_=rel, v0=.2)
    lad = lambda r: 10 if r > .1 else 7 if r > .06 else 5                                       # noqa: E731
    gord = .030
    roto = []
    d = u_(E.P[t1[-1]] - E.P[t1[-3]])
    roto += astillas(E.P[t1[-1]], d, E.r[t1[-1]], rng, 12, .50) + astillas(E.P[t2[0]] + (0, 0, .0), -u_(E.P[t2[2]] - E.P[t2[0]]), E.r[t2[0]], rng, 9, .34)
    toc = []
    for z, g, l_, r in ((2.1, .7, .42, .055), (3.3, 2.4, .30, .045), (4.4, -.3, .55, .050), (6.6, .9, .35, .045), (7.6, 2.3, .50, .05)):      # tocones de ramas que se han partido
        i = min(t1 + t2, key=lambda k: abs(E.P[k][2] - z))
        o = E.P[i]
        v = np.array((math.cos(g), math.sin(g), .55))
        v /= np.linalg.norm(v)
        toc.append(P.tubo([o + v * E.r[i] * .6, o + v * (E.r[i] + l_ * .6), o + v * (E.r[i] + l_)], [r * 1.25, r, r * .9], 'pino', 7, quieto(0, .8), v0=z % 1))
        toc += astillas(o + v * (E.r[i] + l_ - .03), v, r * .9, rng, 5, .12)
    c0 = P.junta([tronco(t1, 26, .10, 1.2), tronco(t2, 18, .16, .8), P.ramas(E, AT, gord, lad, 'pino', 'ramita_pino', salta=t1 + t2, tol=lambda r: .14 * r + .012)] + roto + toc)
    c1 = P.junta([tronco(t1, 10, .5, .6), tronco(t2, 8, .8, 0), P.ramas(E, AT, .045, lambda r: 5 if r > .08 else 4, 'pino', 'ramita_pino', salta=t1 + t2, tol=lambda r: .4 * r + .03)] + roto[::3])
    i1, i2 = [t1[k] for k in (0, 6, 13, 21)], [t2[k] for k in (0, 7, 14, 22)]
    col = une([tubo_col(E.P[i1], E.r[i1] * 1.02, 8), tubo_col(E.P[i2], E.r[i2] * 1.02, 6)])
    e = P.escribe(pid, [dict(corteza=c0), dict(corteza=c1)], col, dict(surface='wood', wind=0, lod_dist=34, foliage='mp_costa'), P.FOLLAJE_PINO, carpeta=SAL)
    e['notes'] = 'Pino caído: tronco partido a 5,6 m y ramas gordas. Cae hacia +z desde el pie del cepellón (mp_cepellon, mismo sitio y giro). COL = tronco. La copa, en mp_pino_caido_copa.'
    return e


def pino_copa(pid):
    """la copa tumbada: ramillas y hojas. COL = su volumen (colocar con noshoot: corta el paso, no las balas)."""
    q = armazon()
    E, masas, t1, t2, fijos = q['E'], q['masas'], q['t1'], q['t2'], q['fijos']
    rng = np.random.default_rng(6)
    H, centro = 6.0, np.array((-1.4, .2, 12.0))
    fase = {k: v for k, v in zip(np.unique(E.rama), rng.random(len(np.unique(E.rama))))}
    pu = np.array([i for i in range(fijos, len(E.P)) if E.r[i] < .0125 and E.largo[i] < .42])
    ns = 2200
    el = rng.choice(pu, ns, replace=len(pu) < ns)
    mc, mr, ms = np.array([m[0] for m in masas]), np.array([m[1] for m in masas]), np.maximum(np.array(E.m), 0)
    fuera = u_((E.P[el] - mc[ms[el]]) / mr[ms[el]])
    Y = u_(E.dir[el] * .75 + fuera * .5 + (0, .10, .35) + rng.normal(0, .36, (ns, 3)))           # las ramillas siguen mirando a donde crecían: hacia +z
    Y[:, 1] = np.where(E.P[el][:, 1] < .5, np.abs(Y[:, 1]) * .6, Y[:, 1])
    Z = u_(fuera * .6 + (0, .8, 0) + rng.normal(0, .6, (ns, 3)))
    al = .66 * rng.uniform(.84, 1.14, ns)
    B = E.P[el] - Y * (al * .1)[:, None]
    B[:, 1] = np.maximum(B[:, 1], .05)
    Y[:, 1] = np.maximum(Y[:, 1], (.04 - B[:, 1]) / al)
    Y = u_(Y)
    copa = P.Copa(B + Y * (al * .5)[:, None], .22 * al ** 2 * 1.2, .32, .9)
    Ar = P.Arbol(E, masas, copa, H, centro, fase, aleteo=.5)
    jit, cual = rng.random(ns), rng.integers(0, 4, ns)

    def lote(ids, k):
        return [P.tarjetas(f'pino_{c + 1}', B[q_], Y[q_], Z[q_], al[q_] * k, nu=1, nv=1, cae=.06, comba=0, atrib=Ar.atr(el[q_], jit[q_]), normales=Ar.nor(el[q_], Y[q_])) for c in range(4) for q_ in [ids[cual[ids] == c]]]
    ids = np.arange(ns)
    lad = lambda r: 5 if r > .02 else 3                                                       # noqa: E731
    fino = [i for i in range(len(E.P)) if E.r[i] >= .030]
    c0 = P.ramas(E, Ar.nudo, .0084, lad, 'pino', 'ramita_pino', salta=t1 + t2 + fino, tol=lambda r: .16 * r + .03)
    c1 = P.ramas(E, Ar.nudo, .020, lambda r: 3, 'pino', 'ramita_pino', salta=t1 + t2 + fino, tol=lambda r: .4 * r + .05)
    pinas = []
    gr = np.array([i for i in range(fijos, len(E.P)) if .006 < E.r[i] < .02])
    for i in rng.choice(gr, 16, replace=False):
        v = u_(np.array((rng.normal(), rng.uniform(-.3, .8), rng.normal())))
        pinas.append(P.pina(E.P[i] + v * .02, v, rng.uniform(.075, .10), 6, 3, Ar.atr(np.array([i]), np.array([.5]))))
    poli = [(-5.1, 9.3), (-4.6, 15.2), (-1.4, 15.6), (1.7, 15.0), (1.9, 9.6), (-1.7, 8.3)]
    c = np.mean(poli, 0)
    an = lambda k, y: [(c[0] + (x - c[0]) * k, y, c[1] + (z - c[1]) * k) for x, z in poli]       # noqa: E731
    col = suelda([an(.96, .0) + an(.93, 1.25), an(.80, 1.25) + an(.52, 2.35)])
    k1 = rng.permutation(ns)[:int(ns * .42)]
    e = P.escribe(pid, [dict(hojas=P.junta(lote(ids, 1.0) + pinas), corteza=c0), dict(hojas=P.junta(lote(k1, 1.42)), corteza=c1)], col, dict(surface='grass', wind=1, lod_dist=34, foliage='mp_costa'),
                  dict(P.FOLLAJE_PINO, cob=P.cob_media(['pino_1', 'pino_2', 'pino_3', 'pino_4'])), carpeta=SAL)
    e['notes'] = 'Copa tumbada del pino caído; mismo sitio y giro que mp_pino_caido. Colocar con noshoot: corta el paso y la vista, no las balas.'
    return e


# ------------------------------------------------------------------------------------------------ morera desmochada
def _piel(p, anillos, r, col='chopo', vueltas=1, v0=0.0):
    """Repasa un tubo de costa_pinos con bultos: las normales, de la forma de verdad (las suyas son las de un tubo liso: cada bulto salía facetado), y la corteza medida
    sobre la superficie y no sobre el eje (donde el radio cambia deprisa se estiraba en zigzag)."""
    X, T, I = np.array(p['P'], float), np.array(p['T'], float), np.asarray(p['I'])
    na = len(X) // anillos                                      # si lleva tapa, el último vértice es suyo
    if anillos > 2:
        R = X[:anillos * na].reshape(anillos, na, 3)
        paso = np.linalg.norm(np.diff(R, axis=0), axis=2).mean(1)
        k = (P.COLUMNA[col][1] / P.LADO) / (2 * pi * np.median(r) / vueltas)
        v = np.concatenate([[0], np.cumsum(paso * k)])
        v0 = min(.66, max(v0, v[-1] + .01))                     # todo dentro de la parte lisa de la columna: de .68 para abajo trae las grietas del pie y salían a rayas de cebra
        T[:anillos * na, 1] = np.repeat(v0 - v * min(1, (v0 - .01) / v[-1]), na)
    _, a = np.unique(np.round(X * 4000).astype(np.int64), axis=0, return_inverse=True)
    a = a.ravel()
    n = np.cross(X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]])
    S = np.zeros((a.max() + 1, 3))
    for j in range(3):
        np.add.at(S, a[I[:, j]], n)
    N = S[a]
    L = np.linalg.norm(N, axis=1, keepdims=True)
    p['P'], p['N'], p['T'] = (q.astype(np.float32) for q in (X, np.where(L > 1e-12, N / np.maximum(L, 1e-12), p['N']), T))     # el GLB se escribe con el tipo que traigan
    return p


def _lisa(p):
    """Lo mismo para los tubos de lejos, que no pasan por _piel: la corteza, dentro de la parte lisa de la columna."""
    T = np.array(p['T'], float)
    x = T[:, 1].max() - T[:, 1]
    v0 = min(.66, max(T[:, 1].max(), x.max() + .01))
    T[:, 1] = v0 - x * min(1, (v0 - .01) / x.max())
    p['T'] = T.astype(np.float32)
    return p


def morera(pid):
    """morera de calle en invierno: tronco de 26 cm con bultos, cinco brazos cortos acabados en puños y unas pocas varas que se dejó el podador."""
    sem = dict(mp_morera_invierno=12, mp_morera_invierno_b=57)[pid]
    rng = np.random.default_rng(sem)
    alto = 2.25 if sem == 12 else 2.05
    eje = P.tuerce(P.bezier([(0, -.15, 0), (.03, .7, .02), (-.07, 1.5, .05), (.02, alto, 0)], 22), rng, .025, 1.6)
    s = eje[:, 1]
    R = np.interp(s, [-.15, .12, .9, 1.7, alto], [.155, .140, .122, .128, .165])
    pie = P.base_tronco(rng, .14, .28, 5, .42)
    bul = rng.uniform(0, 6.28, 6)
    forma = lambda ang, i: pie(s[i])(ang) * (1 + .07 * np.sin(ang * 2 + s[i] * 3.1 + bul[0]) + .05 * np.sin(ang * 3 - s[i] * 5 + bul[1]) + .05 * np.sin(s[i] * 9 + bul[2] + ang))    # noqa: E731
    gr0, gr1 = [_piel(P.tubo(eje, R, 'chopo', 22, quieto(0, .9), vueltas_u=1, relieve_=1.0, forma=forma, v0=.66), 22, R, v0=.66)], [_lisa(P.tubo(eje[[0, 3, 8, 15, 21]], R[[0, 3, 8, 15, 21]], 'chopo', 7, quieto(0, .9), vueltas_u=1, v0=.66))]
    col = [P.prisma([(0, 0, 0), tuple(eje[11]), tuple(eje[-1])], [.155, .125, .155], 8)]
    n = 5
    a0 = rng.uniform(0, 6.28)
    cab = eje[-1]

    def puno(c, r, k):
        """nudo de muchas podas: una bola con cinco o seis verrugas, cada una donde hubo una vara, y la corteza arrugada entre ellas."""
        m, lados = (13, 18) if k == 0 else (6, 7)
        t = np.linspace(0, 1, m)
        pr = r * np.sin(np.clip(t * .90 + .09, 0, 1) * pi) ** .62
        pr[-1] = r * .10
        ej = c[0][None] + c[1][None] * ((t - .35) * r * 2.0)[:, None]
        ver = [(rng.uniform(0, 2 * pi), rng.uniform(.25, .92), rng.uniform(.20, .38), rng.uniform(.38, .62)) for _ in range(6)]
        f = rng.uniform(0, 6.28, 2)

        def fo(ang, i):
            q = 1 + .06 * np.sin(ang * 2 + f[0]) + .05 * np.sin(ang * 3 + f[1] + t[i] * 4)
            for a_, t_, alto_, an in ver:
                d = np.abs((ang - a_ + pi) % (2 * pi) - pi)
                q = q + alto_ * np.exp(-(d / an) ** 2 - ((t[i] - t_) / (an * .42)) ** 2)
            return q
        v = .2 + .4 * rng.random()                            # solo la parte lisa de la columna: de .68 para abajo trae las grietas del pie, que en una rama salían a rayas de cebra
        q = P.tubo(ej, pr, 'chopo', lados, quieto(0, .85), vueltas_u=1, forma=fo, relieve_=.5 if k == 0 else 0.0, v0=v)
        return _piel(q, m, pr, v0=v)
    for i in range(n):
        a = a0 + 2 * pi * i / n + rng.uniform(-.25, .25)
        l_, sube = rng.uniform(.62, 1.05), rng.uniform(.55, 1.1)
        d = np.array((math.cos(a), sube, math.sin(a)))
        d /= np.linalg.norm(d)
        p0 = cab - (0, .10, 0) + d * .05
        fin = p0 + d * l_ + (0, .10, 0)
        q = P.tuerce(P.bezier([p0, p0 + np.array((d[0], .35, d[2])) * l_ * .45, fin], 9), rng, .03, 2)
        r = np.linspace(.092, .062, 9) * rng.uniform(.88, 1.1)
        v = .54 + .08 * rng.random()
        gr0.append(_piel(P.tubo(q, r, 'chopo', 14, quieto(0, .9), vueltas_u=1, relieve_=.6, forma=lambda ang, i, h=i: 1 + .05 * np.sin(ang * 2 + i * .9 + h) + .04 * np.sin(ang * 3 - i * 1.3), v0=v), 9, r, v0=v))
        gr1.append(_lisa(P.tubo(q[[0, 4, 8]], r[[0, 4, 8]], 'chopo', 5, quieto(0, .9), vueltas_u=1, v0=v)))
        col.append(P.prisma([tuple(q[1]), tuple(q[-1])], [.085, .075], 5))
        nu = [(q[-1], u_(q[-1] - q[-3]), rng.uniform(.115, .15))]
        if rng.random() < .75:                                                                # otro puño a media rama
            m = q[5]
            v = u_(u_(q[6] - q[4]) * .4 + rng.normal(0, .5, 3) + (0, .6, 0))
            nu.append((m + v * .11, v, rng.uniform(.075, .10)))
        for c, v, rr in nu:
            gr0.append(puno((c, v), rr, 0))
            gr1.append(puno((c, v), rr, 1))
            for _ in range(rng.integers(5, 9)):                                               # muñones de varas cortadas y alguna que queda
                w = u_(v * .7 + rng.normal(0, .55, 3) + (0, .35, 0))
                o = c + w * rr * .75
                largo = rng.uniform(.04, .10) if rng.random() < .90 else rng.uniform(.25, .55)
                b = rng.uniform(.008, .015)
                if largo < .1:
                    gr0.append(P.tubo([o, o + w * largo], [b, b * .92], 'ramita_clara', 7, quieto(0, .95), v0=rng.random(), tapa=True))
                else:
                    gr0.append(P.tubo([o, o + w * largo * .5 + (0, .03, 0), o + w * largo + (0, .10, 0)], [b * .8, b * .55, .0045], 'ramita_clara', 4, quieto(0, .95), v0=rng.random()))
    e = P.escribe(pid, [dict(corteza=P.junta(gr0)), dict(corteza=P.junta(gr1))], une(col), dict(surface='wood', wind=0, lod_dist=22, foliage='mp_costa'), P.FOLLAJE_PINO, carpeta=SAL)
    e['notes'] = 'Morera desmochada, sin hoja: puños y muñones de poda. Pivote: centro del tronco a cota de tierra (baja 15 cm). COL = tronco y brazos.'
    return e


# ------------------------------------------------------------------------------------------------ seto alto
def tubo_col(pts, r, lados=8):
    """colisión de un tronco tumbado: tubo cerrado con los anillos perpendiculares al eje (P.prisma los hace horizontales: solo vale de pie)."""
    pts = np.asarray(pts, float)
    T_ = u_(np.gradient(pts, axis=0))
    V = []
    for p, t, q in zip(pts, T_, r):
        a = np.cross((0, 1, 0) if abs(t[1]) < .8 else (1, 0, 0), t)
        a = a / np.linalg.norm(a)
        c = np.cross(t, a)
        w = np.arange(lados) * 2 * np.pi / lados
        V.append(p + np.outer(np.cos(w), a) * q + np.outer(np.sin(w), c) * q)
    I = []
    for i in range(len(pts) - 1):
        for j in range(lados):
            k = (j + 1) % lados
            A, B, C, D = i * lados + j, i * lados + k, (i + 1) * lados + k, (i + 1) * lados + j
            I += [(A, B, C), (A, C, D)]
    f = (len(pts) - 1) * lados
    I += [(0, k + 1, k) for k in range(1, lados - 1)] + [(f, f + k, f + k + 1) for k in range(1, lados - 1)]
    return np.concatenate(V), np.array(I)


def rama(pid):
    """rama de pino arrancada por el viento, tirada en el suelo: 1,7 m. No estorba."""
    rng = np.random.default_rng(dict(mp_rama_caida=21, mp_rama_caida_b=34)[pid])
    E = P.Esq()
    L_ = 1.7 if pid[-1] != 'b' else 1.25
    t = E.cadena(P.tuerce(P.bezier([(0, .035, -L_ / 2), (.08, .05, -L_ * .1), (-.05, .09, L_ * .35)], 12), rng, .03, 2))
    for i in range(6):
        j = t[3 + int(i * 1.5)]
        sg = 1 if i % 2 else -1
        d = np.array((sg * rng.uniform(.5, 1), rng.uniform(.05, .35), rng.uniform(.5, 1.1)))
        q = E.p[j] + np.linspace(0, 1, 6)[:, None] * d * rng.uniform(.38, .62)
        q[:, 1] = np.maximum(q[:, 1] - np.linspace(0, .06, 6), .03)
        E.cadena(q[1:], j)
    E.cierra(r_punta=.004, r_tronco=.030, suaviza=1, fijos=len(t))
    pu = np.array([i for i in range(len(t) - 3, len(E.P)) if E.largo[i] < .34])
    ns = 74
    el = rng.choice(pu, ns)
    Y = u_(E.dir[el] * .9 + rng.normal(0, .42, (ns, 3)) * (1, .45, 1) + (0, .06, 0))
    Z = u_(np.array((0, 1.0, 0)) + rng.normal(0, .45, (ns, 3)))
    al = .46 * rng.uniform(.8, 1.15, ns)
    B = E.P[el] - Y * (al * .1)[:, None]
    B[:, 1] = np.maximum(B[:, 1], .035)
    Y[:, 1] = np.maximum(Y[:, 1], (.015 - B[:, 1]) / al)
    Y = u_(Y)
    jit, cual = rng.random(ns), rng.integers(1, 5, ns)
    at = lambda i: (lambda p, t_: (np.stack([0 * p[..., 0], 0 * p[..., 0], .05 * t_ + 0 * p[..., 0]], -1), np.stack([np.broadcast_to(jit[i][:, None], p.shape[:2]), np.clip(.5 + p[..., 1] * 2.2, .4, 1)], -1)))        # noqa: E731
    nor = lambda p, z, t_: u_(np.array((0, .9, 0)) + z[:, None] * .3 + 0 * p)                    # noqa: E731
    lote = lambda ids, k: P.junta([P.tarjetas(f'pino_{c}', B[i], Y[i], Z[i], al[i] * k, nu=1, nv=1, cae=.05, comba=0, atrib=at(i), normales=nor) for c in range(1, 5) for i in [ids[cual[ids] == c]]])        # noqa: E731
    AT = lambda ids: (np.zeros((len(ids), 3)), np.broadcast_to((.5, .75), (len(ids), 2)))         # noqa: E731
    c0 = P.junta([P.ramas(E, AT, .004, lambda r: 7 if r > .02 else 4, 'pino', 'ramita_pino', tol=lambda r: .15 * r + .01)] + astillas(E.P[t[0]], np.array((0, .1, -1.0)), .028, rng, 7, .16))
    e = P.escribe(pid, [dict(hojas=lote(np.arange(ns), 1.0), corteza=c0), dict(hojas=lote(np.arange(0, ns, 3), 1.5), corteza=P.ramas(E, AT, .012, lambda r: 3, 'pino', 'ramita_pino', tol=lambda r: .3 * r + .03))], None,
                  dict(surface='grass', wind=0, lod_dist=18, foliage='mp_costa'), dict(P.FOLLAJE_PINO, cob=P.cob_media(['pino_1', 'pino_2', 'pino_3', 'pino_4'])), carpeta=SAL)
    e['notes'] = 'Rama de pino arrancada, tumbada a lo largo de z. Sin colisión.'
    return e


HACE = {'mp_olivo_joven': olivo, 'mp_pino_caido': pino_madera, 'mp_pino_caido_copa': pino_copa, 'mp_morera_invierno': morera, 'mp_morera_invierno_b': morera, 'mp_rama_caida': rama, 'mp_rama_caida_b': rama}
SAL = ''
if __name__ == '__main__':
    SAL = sys.argv[1]
    os.makedirs(SAL, exist_ok=True)
    out = {}
    for pid in (sys.argv[2].split(',') if len(sys.argv) > 2 else HACE):
        out[pid] = HACE[pid](pid)
    funde(os.path.join(SAL, 'props_manifest.mas.5.json'), 'props', json.loads(json.dumps(out, default=float)))
