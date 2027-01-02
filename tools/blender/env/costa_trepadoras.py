#!/usr/bin/env python3
"""Trepadoras de tapia para el mapa de las calas: dos hiedras y una buganvilla.

    BDB_BORRADOR=… python3 tools/blender/env/costa_trepadoras.py [ids…]    GLB y fichas (sin Blender)

El plano del muro es z local 0, la planta crece hacia +z (25–40 cm como mucho) y el pivote queda al pie. Hojas y cortezas, las del atlas de costa (mp_costa): no se añade
ninguna textura. Sin colisión: el muro de detrás ya la tiene. Las fichas van a props_manifest.mas.E.json.
Entorno: MP_SALIDA (carpeta de props), MP_OBRA (intermedios de costa_pinos.py).  Todo es de creación propia.
"""
import json
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
if 'MP_SALIDA' not in os.environ and 'BDB_BORRADOR' in os.environ:
    os.environ['MP_SALIDA'] = os.path.join(os.environ['BDB_BORRADOR'], 'assets', 'env', 'props')
import costa_pinos as P  # noqa: E402

u_ = P.unit
FICHA = 'props_manifest.mas.E.json'

CASOS = {
    # ancho, alto, tarjetas, tamaño de la tarjeta, pies (x), celdas con su reparto
    'mp_hiedra_01': dict(semilla=11, W=2.7, H=2.10, n=330, alto=.36, pies=(-.75, .10, .85), celdas=('platano_1', 'chopo_1'), reparto=(1.0, 0.0), fondo=.17, albedo=.62, tone=.85, trans=[1.05, 1.15, .40], k=.5,
                         notas='Hiedra de tapia, 2,8 × 2,2 m, con claros abajo y guías que pasan por encima del remate.'),
    'mp_hiedra_02': dict(semilla=23, W=2.3, H=1.75, n=230, alto=.34, pies=(-.45, .55), celdas=('platano_1', 'chopo_1'), reparto=(1.0, 0.0), fondo=.14, albedo=.70, tone=.8, trans=[1.05, 1.15, .42], k=.55,
                         notas='Hiedra más abierta y baja, 2,4 × 1,9 m: deja ver la pared entre las guías.'),
    'mp_buganvilla_01': dict(semilla=37, W=2.9, H=2.25, n=520, alto=.36, pies=(-.15, .05, .22), celdas=('mata_1', 'flor_1', 'flor_2'), reparto=(.40, .45, .15), fondo=.28, albedo=.90, tone=.5, trans=[1.12, 1.0, .75], k=.8,
                             notas='Buganvilla de tapia, 3,0 × 2,4 m: tronco retorcido, abanico de ramas y flor sobre todo en lo alto.'),
}


def trepadora(pid):
    c = CASOS[pid]
    r = np.random.default_rng(c['semilla'])
    W, H, bug = c['W'], c['H'], pid.startswith('mp_bug')
    # guías: salen de los pies, se abren en abanico y trepan pegadas al muro
    guias = []
    for i, x in enumerate(c['pies']):
        m = 7 if bug else 6
        for j in range(m):
            fx = np.clip(x * (.4 if bug else 1) + (j - (m - 1) / 2) * W / (m * (1.05 if bug else len(c['pies']) * .95)) + r.normal(0, .10), -W / 2 + .1, W / 2 - .1)
            al = H * (1 - .30 * (abs(fx) / (W / 2)) ** 2.2) * r.uniform(.72, 1.0)
            b = np.array([(x, -.04, .03), (x + (fx - x) * .18, al * .34, .035), (x + (fx - x) * .75, al * .62, .03), (fx, al, .05)])
            guias.append(P.tuerce(P.bezier(b, 11), r, .035) * (1, 1, 0) + (0, 0, .022))
    # cada tarjeta nace en una guía, a una altura al azar, y tira hacia arriba y hacia fuera
    n = c['n']
    g = r.integers(0, len(guias), n)
    t = np.clip(r.beta(1.9 if bug else 1.35, 1.0, n), .06 if not bug else .22, 1)
    X = np.array([[np.interp(tt, np.linspace(0, 1, 11), guias[k][:, e]) for e in range(3)] for k, tt in zip(g, t)])
    X[:, 0] += r.normal(0, .085, n)
    X[:, 1] = np.maximum(X[:, 1] + r.normal(0, .06, n), .05)
    alza = X[:, 1] / H
    hinch = c['fondo'] * (.35 + .65 * np.sin(np.clip(alza, 0, 1) * math.pi * .62) ** 1.1)
    X[:, 2] = .012 + hinch * r.random(n) ** (1.5 if not bug else 1.1)
    lado = np.sign(r.random(n) - .5) * r.uniform(.1, 1.0, n)
    Y = np.stack([lado * .8 + X[:, 0] * .25, .62 - 1.1 * (alza > .9) * r.random(n), .18 + .5 * r.random(n) * (1.5 if bug else .6)], 1)
    Z = np.array((0, .22, 1.0)) + r.normal(0, .24 if not bug else .38, (n, 3))
    al = c['alto'] * r.uniform(.72, 1.2, n)
    f = r.random(n)
    cel = r.choice(len(c['celdas']), n, p=c['reparto'])
    if bug:                                                # la flor, arriba y por fuera; las hojas, más adentro
        flor = (X[:, 2] / hinch > .30) & (r.random(n) < .25 + .75 * alza)
        cel = np.where(flor, np.where(r.random(n) < .75, 1, 2), 0)
        al = np.where(flor, al * .40, al * .85)

    def at(i):
        def fn(p, t_):
            w, v = np.zeros(p.shape), np.zeros(p.shape[:2] + (2,))
            w[..., 1], w[..., 2] = .06 + .5 * np.clip(p[..., 2], 0, .5), .35 * t_
            v[..., 0] = f[i][:, None]
            v[..., 1] = np.clip(.34 + 2.3 * p[..., 2] / max(c['fondo'], .2) * .30 + .16 * p[..., 1] / H, .30, 1) * np.clip(.6 + p[..., 1] / .5, .6, 1)
            return w, v
        return fn

    def nor(p, z, t_):
        return u_(np.array((0, .30, .95)) + .55 * z[:, None] + .12 * p * (1, 0, 0))

    def capa(ids, esc, nv):
        h = P.junta([P.tarjetas(q, X[i], Y[i], Z[i], al[i] * esc, nu=1, nv=nv, cae=.16 if nv > 1 else 0, comba=0.0, pie=.35, atrib=at(i), normales=nor) for k, q in enumerate(c['celdas']) for i in [ids[cel[ids] == k]] if len(i)])
        z = h['P'][:, 2]                                   # nada atraviesa el muro (asomaría por la otra cara) ni sale más de 42 cm al paso
        h['P'][:, 2] = np.where(z < .05, .006 + .044 * np.exp((z - .05) / .05), np.where(z > .30, .30 + .12 * (1 - np.exp(-(z - .30) / .12)), z))
        return h

    def troncos(lados, paso, cuantas):
        av = lambda p, _r: (np.zeros((len(p), 3)), np.stack([0 * p[:, 0] + .5, np.clip(.45 + .3 * p[:, 1] / H, 0, 1)], 1))  # noqa: E731
        out = []
        for k, b in enumerate(guias[:: 1 if cuantas is None else cuantas]):
            q = b[::paso]
            r0 = (.022 if bug else .011) * (1.0 if k % 3 else 1.35)
            out.append(P.tubo(q, np.linspace(r0, .004, len(q)), 'ramita_pino', lados, av))
        if bug:                                            # el pie, leñoso y retorcido
            for k, x in enumerate(c['pies']):
                q = P.tuerce(P.bezier(np.array([(x, -.06, .06), (x + .05, .25, .09), (x - .04, .55, .05), (x + .03, .95, .05)]), 7), r, .03)
                out.append(P.tubo(q[:: 1 if paso == 1 else 2], np.linspace(.040 - .006 * k, .018, 7)[:: 1 if paso == 1 else 2], 'ramita_pino', lados + 1, av))
        return P.junta(out)
    todo = np.arange(n)
    fo = dict(atlas='mp_costa', wrap=.34, trans=c['trans'], transK=c['k'], rough=.92, normalScale=.6, albedo=c['albedo'], tone=c['tone'], cob=P.cob_media(['mata_1'] if bug else ['platano_1']))
    e = P.escribe(pid, [dict(hojas=capa(todo, 1, 2), corteza=troncos(4, 1, None)), dict(hojas=capa(todo[::3], 1.62, 1), corteza=troncos(3, 3, 2)), dict(hojas=capa(todo[::9], 2.5, 1))], None,
                  dict(surface='grass', wind=1, lod_dist=14, lod2_dist=38, foliage='mp_costa'), fo)
    e['notes'] = c['notas'] + ' Plano del muro = z local 0, crece hacia +Z; pivote al pie. Sin colisión.'
    return e


if __name__ == '__main__':
    fichas = [trepadora(i) for i in (sys.argv[1:] or CASOS)]
    ruta = os.path.join(P.SALIDA, FICHA)
    d = json.load(open(ruta)) if os.path.exists(ruta) else {'props': {}}
    d['props'].update({e['id']: e for e in fichas})
    d['props'] = dict(sorted(d['props'].items()))
    with open(ruta + '.tmp~', 'w') as s:
        json.dump(d, s, indent=1, ensure_ascii=False)
    os.replace(ruta + '.tmp~', ruta)
