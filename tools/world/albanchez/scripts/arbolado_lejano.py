#!/usr/bin/env python3
"""Árboles de alrededor del pueblo, listos para instanciar: derived/arbolado_lejano.json

    nice -n 10 python3 -I tools/world/albanchez/scripts/arbolado_lejano.py [--lamina <jpg>]

Dos fuentes: las copas del LiDAR (derived/arboles_lidar.json, ±295 m, con altura medida), limpias de casas, tejados, calles y farolas, y las
que se ven en la ortofoto de 0,5 m más allá, hasta 1,2 km (posición y radio de copa; la altura sale del radio y de la especie).
Solo se guardan las que quedan FUERA de la zona jugable y se ven desde algún punto del pueblo. Especie, por este orden:
  pino       copa de más de 6,5 m de alto, o ancha, densa y verde oscura
  olivo      en marco de plantación (hileras) o en bancal, copa densa y agrisada
  almendro   en marco de plantación o en bancal, copa rala y más clara (la foto es de julio)
  matorral   lo demás: lentiscos, retamas, acebuches y chumberas de 1 a 3 m
La especie es una estimación por color, tamaño y alineación: no hay inventario de campo con que contrastarla.
Obra derivada de PNOA 2022 CC-BY 4.0 scne.es · LiDAR de 1 m, Junta de Andalucía (REDIAM), CC BY 4.0 · Catastro · © OpenStreetMap (ODbL).
"""
import json
import os
import site
import sys

sys.path.append(site.getusersitepackages())
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(AQUI, '..', 'texturas')]
from malla_sierra import DERIVADOS, E0, N0, MARCOS, Relieve, vista  # noqa: E402
from sierra import LUMA, borroso, edificios, orto, sm  # noqa: E402

ZONA = (-100.0, -130.0, 100.0, 130.0)                       # jugable: esos árboles los pone el mapa
ALCANCE = 1190.0
ESPECIES = ['almendro', 'olivo', 'pino', 'matorral']
# props del kit y altura (m) de cada uno a escala 1
PROPS = {'almendro': {'almond_tree_01': 4.47, 'almond_tree_02': 4.09}, 'olivo': {'olive_tree_01': 4.41, 'olive_tree_02': 4.17},
         'pino': {'pine_tree_01': 10.25, 'pine_tree_02': 8.11}, 'matorral': {'dry_shrub_01': 0.86, 'dry_shrub_02': 0.54}}


class Vecinos:
    """vecinos por casillas"""

    def __init__(self, x, z, lado):
        self.x, self.z, self.l = x, z, lado
        k = np.stack([np.floor(x / lado), np.floor(z / lado)], 1).astype(int)
        self.k, self.c = k, {}
        for i, (a, b) in enumerate(k.tolist()):
            self.c.setdefault((a, b), []).append(i)

    def de(self, i, radio):
        a, b = self.k[i]
        q = [j for u in (-1, 0, 1) for v in (-1, 0, 1) for j in self.c.get((a + u, b + v), ())]
        q = np.array(q)
        d = np.hypot(self.x[q] - self.x[i], self.z[q] - self.z[i])
        m = (d <= radio) & (q != i)
        return q[m], d[m]


def vias(x0, z0, res, n):
    """Asfalto y caminos de OSM: ahí no hay árboles."""
    ancho = dict(secondary=8, tertiary=7, residential=5, unclassified=5, service=4, track=3, living_street=4)
    im = Image.new('L', (n, n))
    dib = ImageDraw.Draw(im)
    for f in json.load(open(os.path.join(DERIVADOS, 'osm_800m.geojson'), encoding='utf-8'))['features']:
        g, h = f['geometry'], f['properties'].get('highway')
        if h in ancho and 'Line' in g['type']:
            for ln in (g['coordinates'] if g['type'].startswith('Multi') else [g['coordinates']]):
                dib.line([((c[0] - E0 - x0) / res, (N0 - c[1] - z0) / res) for c in ln], fill=255, width=int(ancho[h] / res))
    return np.asarray(im) > 0


def lee(a, x, z, x0, z0, s):
    i = np.clip(((x - x0) / s).astype(int), 0, a.shape[1] - 1)
    j = np.clip(((z - z0) / s).astype(int), 0, a.shape[0] - 1)
    return a[j, i]


def copas_foto(I, s, tapado):
    """Manchas oscuras, redondas y verdes: máximos en el espacio y en el tamaño de una diferencia de gaussianas."""
    L = I @ LUMA
    m = borroso(L, 12 / s)
    suelo = borroso(np.maximum(L, m), 12 / s)
    osc = np.clip(1 - L / np.maximum(suelo, 1e-3), 0, 1)
    verde = (I[..., 1] - 0.5 * (I[..., 0] + I[..., 2])) / np.maximum(I.sum(-1), 1e-3)
    azul = I[..., 2] / np.maximum(I[..., 1], 1e-3)          # la sombra que echa la copa es azul; la copa, no
    q = osc * (0.6 + 0.4 * sm(-0.03, 0.05, verde)) * (1 - 0.7 * sm(0.75, 1.05, azul))
    q[tapado] = 0
    R = []
    radios = [1.0, 1.4, 2.0, 2.8, 3.9]                      # metros
    for r in radios:
        g = r / 1.45 / s
        R.append(borroso(q, g) - borroso(q, g * 1.7))
    R = np.stack(R)
    k = R.argmax(0)
    v = R.max(0)
    p = np.pad(v, 1)
    pico = v > 0.10
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if a or b:
                pico &= v >= p[1 + a:p.shape[0] - 1 + a, 1 + b:p.shape[1] - 1 + b]
    j, i = np.nonzero(pico)
    return i, j, np.array(radios)[k[j, i]], v[j, i], osc, verde


def criba(x, z, r, v):
    """De mejor a peor, fuera las que se pisan."""
    o = np.argsort(-v)
    c, deja = {}, []
    for i in o.tolist():
        a, b = int(x[i] // 8), int(z[i] // 8)
        if all(np.hypot(x[i] - x[j], z[i] - z[j]) > 0.85 * (r[i] + r[j]) for u in (-1, 0, 1) for w in (-1, 0, 1) for j in c.get((a + u, b + w), ())):
            c.setdefault((a, b), []).append(i)
            deja.append(i)
    return np.array(sorted(deja))


def marco(x, z):
    """0-1: qué parte de los árboles de alrededor va en hilera (vecinos a un lado y a otro, en línea y a la misma distancia). En los
    bancales las hileras siguen la curva del terreno, así que no se pide que se crucen a 90°. Monte ≈ 0,3; plantación > 0,5."""
    V = Vecinos(x, z, 28.0)
    N, h = [], np.zeros(len(x))
    for i in range(len(x)):
        q, d = V.de(i, 28.0)
        N.append(q)
        if len(q) < 4:
            continue
        m = d < min(10.5, d.min() * 2.2)
        u = np.stack([x[q[m]] - x[i], z[q[m]] - z[i]], 1) / d[m][:, None]
        par = np.minimum(d[m][:, None], d[m][None]) / np.maximum(d[m][:, None], d[m][None])
        h[i] = ((u @ u.T < -0.955) & (par > 0.76)).any()
    return np.array([h[np.append(q, i)].mean() if len(q) > 5 else 0 for i, q in enumerate(N)])


def main():
    R = Relieve()
    ve = vista(R)                                            # cuenta con 3 m de copa
    x0, z0, lado = MARCOS['alb_sierra_cerca']
    I = orto('pnoa_050m_2400m', 'pnoa_0.50m')
    n = I.shape[0]
    s = lado / n
    casa, via = edificios(x0, z0, s, n, 0.8), vias(x0, z0, s, n)
    i, j, r, v, osc, verde = copas_foto(I, s, casa | via)
    x, z = x0 + (i + 0.5) * s, z0 + (j + 0.5) * s
    print(len(x), 'manchas en la foto')
    k = criba(x, z, r, v)
    x, z, r, v = x[k], z[k], r[k], v[k]
    k = np.maximum(np.abs(x), np.abs(z)) < ALCANCE
    k &= ve(x, z)
    x, z, r, v = x[k], z[k], r[k], v[k]
    print(len(x), 'sin pisarse y a la vista')

    # LiDAR: el alto y el radio son medidos; la foto dice si aquello es verde
    c = json.load(open(os.path.join(DERIVADOS, 'arboles_lidar.json'), encoding='utf-8'))['copas']
    lx, lz = np.array([q['E'] for q in c]) - E0, N0 - np.array([q['N'] for q in c])
    lh, lr = np.array([q['alto'] for q in c]), np.array([q['radio'] for q in c])
    ov, vv = borroso(osc, 1.2 / s), borroso(verde, 1.2 / s)
    malo = lee(casa, lx, lz, x0, z0, s) | lee(via, lx, lz, x0, z0, s)
    poste = (lr <= 0.6) & (lh > 4.0)
    seco = (lee(ov, lx, lz, x0, z0, s) < 0.10) & (lee(vv, lx, lz, x0, z0, s) < 0.0)
    ok = ~(malo | poste | seco)
    print('LiDAR:', len(lx), '· en casa o vía', int(malo.sum()), '· postes', int((poste & ~malo).sum()), '· ni oscuro ni verde', int((seco & ~malo & ~poste).sum()), '· quedan', int(ok.sum()))
    lx, lz, lh, lr = lx[ok], lz[ok], lh[ok], np.clip(lr[ok], 0.28 * lh[ok], 0.75 * lh[ok])
    # la foto pone lo que está más allá del LiDAR y, dentro, los frutales jóvenes que no llegan a los 2 m de su umbral
    V = Vecinos(np.append(lx, x), np.append(lz, z), 8.0)
    f = np.ones(len(x), bool)
    for i in np.flatnonzero(np.maximum(np.abs(x), np.abs(z)) < 300):
        q, d = V.de(i + len(lx), 8.0)
        d = d[q < len(lx)]
        q = q[q < len(lx)]
        f[i] = not (d < lr[q] + 0.8 * r[i]).any()
    X, Z = np.concatenate([lx, x[f]]), np.concatenate([lz, z[f]])
    rad = np.concatenate([lr, r[f]])
    alto = np.concatenate([lh, np.zeros(f.sum())])
    foto = np.concatenate([np.zeros(len(lx), bool), np.ones(f.sum(), bool)])

    # rasgos
    s1 = 1.0 / s
    col = lee(np.stack([borroso(I[..., q], s1) for q in range(3)], -1), X, Z, x0, z0, s)
    L = col @ LUMA
    dens = lee(borroso(osc, s1), X, Z, x0, z0, s)
    gris = (col[:, 1] - 0.5 * (col[:, 0] + col[:, 2])) / col.sum(1)
    e = 4.0
    pend = np.degrees(np.arctan(np.hypot(R.altura(X + e, Z) - R.altura(X - e, Z), R.altura(X, Z + e) - R.altura(X, Z - e)) / (2 * e)))
    M = marco(X, Z)
    V = Vecinos(X, Z, 30.0)
    # el cultivo se decide por hoja: media de color de los vecinos en 25 m
    cl = np.array([np.median(dens[np.append(V.de(i, 25.0)[0], i)]) for i in range(len(X))])
    np.savez(os.environ['ARB'], X=X, Z=Z, M=M, dens=dens, gris=gris, rad=rad, alto=alto, foto=foto, pend=pend, L=L, col=col) if os.environ.get('ARB') else None
    print('marco p50/p75/p90', np.percentile(M, [50, 75, 90]).round(3), '· densidad', np.percentile(dens, [10, 50, 90]).round(3), '· verde', np.percentile(gris, [10, 50, 90]).round(3))
    cult = (M > 0.50) & (pend < 26)
    pino = (alto > 6.5) | (foto & (rad >= 3.4) & (dens > 0.55) & (gris > 0.01) & ~cult)
    grande = ~foto & (alto > 3.0)
    olivo = (cult | grande) & ~pino & (np.where(cult, cl, dens) > 0.47)
    almen = (cult | grande) & ~pino & ~olivo
    esp = np.where(pino, 2, np.where(olivo, 1, np.where(almen, 0, 3)))
    rz = np.random.default_rng(1207)
    az = rz.uniform(0.88, 1.14, len(X))
    alto = np.where(foto, np.select([esp == 2, esp == 1, esp == 0], [np.clip(rad * 2.3, 5, 11), np.clip(rad * 1.55, 2.2, 4.8), np.clip(rad * 1.6, 2.0, 4.6)], np.clip(rad * 0.95, 0.8, 2.6)) * az, alto)

    fuera = (X < ZONA[0]) | (X > ZONA[2]) | (Z < ZONA[1]) | (Z > ZONA[3])
    dist = np.hypot(X, Z)
    y = R.altura(X, Z)
    q = fuera & ve(X, Z, y + np.maximum(alto - 3.0, 0)) & (np.maximum(np.abs(X), np.abs(Z)) < ALCANCE)
    q &= (esp != 3) | ~foto | ((rad >= np.where(dist < 600, 1.4, 2.0)) & (dens > 0.40))   # las matas menudas ya van en el color del suelo
    print('fuera de la zona', int(fuera.sum()), '· a la vista', int(q.sum()))
    o = np.flatnonzero(q)
    o = o[np.argsort(dist[o])]
    for a, b in ((0, 300), (300, 600), (600, 900), (900, 1700)):
        t = o[(dist[o] >= a) & (dist[o] < b)]
        print(f'{a}-{b} m:', len(t), {ESPECIES[k]: int((esp[t] == k).sum()) for k in range(4)})
    fila = lambda i: [round(float(X[i]), 1), round(float(y[i]), 2), round(float(Z[i]), 1), round(float(alto[i]), 1), round(float(rad[i]), 1), int(esp[i]), int(foto[i])]  # noqa: E731
    D = dict(
        fuente='LiDAR de 1 m 2020-21, Junta de Andalucía (REDIAM), CC BY 4.0 · obra derivada de PNOA 2022 CC-BY 4.0 scne.es · Catastro · © OpenStreetMap',
        nota='Metros del juego (x este, y arriba, z sur). Fuera de la zona jugable y a la vista desde el pueblo, de cerca a lejos. y es el terreno de '
             'malla_sierra.Relieve. La especie es una estimación por color, tamaño y alineación.',
        campos=['x', 'y', 'z', 'alto', 'radio', 'especie', 'de_la_foto'], especies=ESPECIES, props=PROPS, zona=ZONA, arboles=[fila(i) for i in o])
    t = json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('"arboles":[', '"arboles":[\n').replace('],[', '],\n[')
    with open(os.path.join(DERIVADOS, 'arbolado_lejano.json'), 'w', encoding='utf-8') as fd:
        fd.write(t + '\n')
    print(len(o), 'árboles,', round(len(t) / 1024), 'KB')

    if '--lamina' in sys.argv:
        im = Image.fromarray((np.clip(I * 1.6, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
        dib = ImageDraw.Draw(im)
        C = [(255, 120, 200), (120, 220, 255), (60, 255, 60), (255, 220, 60)]
        for i in o:
            u, w, g = (X[i] - x0) / s, (Z[i] - z0) / s, rad[i] / s
            dib.ellipse([u - g, w - g, u + g, w + g], outline=C[esp[i]])
        im.save(sys.argv[sys.argv.index('--lamina') + 1], quality=92)


if __name__ == '__main__':
    main()
