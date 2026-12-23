"""Bordes y tinte del suelo de tierra: que ninguna ladera acabe en una línea recta ni sea de un solo color.

  * bordes(): recorre los límites de todo lo que es tierra (contra calles, aceras, muros, bancales y casas) y el coronamiento y el pie de los
    muros de piedra, y siembra piedras medio enterradas, hierba seca, esparto, matas que cuelgan y alguna chumbera o pita;
  * huertos(): los patios que en la ortofoto son tierra con árboles dejan de ser una losa de cemento;
  * grietas(): las juntas y grietas de los paños de gunita de la calle Huerta (055);
  * tinte(): recolorea por vértice las mallas de `alb_tierra` que ya hizo terreno.py: pasto seco, tierra parda, pedriza y regueros cuesta
    abajo; oscurece al pie de los muros y bajo las copas, y mancha de tierra lo alto de las paredes de bancal.

Las piedras van en `alb_esquisto` por vértice, material y malla que ya existen. No llevan colisión: ninguna pasa de 35 cm sobre el suelo.
"""
import math

import numpy as np

from lvl import geo

from . import base as b

TIERRA = ('campo', 'barranco', 'talud', 'bancal', 'tierra')
PIEDRA = ('alb_bancal', 'alb_esquisto', 'alb_mamposteria_cal')
CARAS = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]


class Piedras:
    """Piedras de cinco caras (la de abajo va enterrada), todas a la vez."""

    def __init__(self):
        self.P, self.C, self.N, self.S = [], [], [], []

    def pon(self, x, y, zz, t, r):
        """t: media anchura."""
        a, w, h = t * r.uniform(.75, 1.25), t * r.uniform(.5, .95), t * r.uniform(.45, .95)
        g = r.uniform(0, 6.283)
        c, s = math.cos(g), math.sin(g)
        k, tor = r.uniform(.42, .70), r.uniform(-.45, .45)                  # la cara de arriba, menor y girada: no queda en cajón
        q = []
        for j, (dx, dz) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            for f, up in ((1.0, 0), (k, 1)):
                X, Z = dx * f * r.uniform(.70, 1.12), dz * f * r.uniform(.70, 1.12)
                if up:
                    X, Z = X * math.cos(tor) - Z * math.sin(tor), X * math.sin(tor) + Z * math.cos(tor)
                X, Z = X * a, Z * w
                q.append((up * 4 + j, (x + X * c - Z * s, y + (h * r.uniform(.60, 1.1) if up else -.50 * h), zz + X * s + Z * c)))
        q = [p for _, p in sorted(q, key=lambda v: v[0])]
        f = r.uniform(.62, 1.0)
        tono = r.choice(((1.0, .93, .82), (.86, .86, .86), (1.0, .82, .62), (.74, .74, .76), (.95, .90, .84)))
        m = np.array((x, y, zz))
        for i in CARAS:
            v = np.array([q[j] for j in i])
            self.P.append(v)
            self.N.append(v.mean(0) - m)
            g = np.cross(v[2] - v[0], v[3] - v[1])
            g = g / max(1e-9, np.linalg.norm(g)) * (1 if g @ (v.mean(0) - m) > 0 else -1)
            o = (v - (m - (0, .35 * h, 0))) / np.array((a * a, h * h, w * w))[[0, 1, 2]] * min(a, h, w)     # canto matado: media normal de la cara y media de bola
            o /= np.maximum(1e-9, np.linalg.norm(o, axis=1, keepdims=True))
            o = o * .55 + g * .45
            self.S.append(o / np.linalg.norm(o, axis=1, keepdims=True))
            pie = np.array([.55 if j < 4 else 1.0 for j in i])[:, None]
            self.C.append(np.concatenate([np.minimum(1, np.array(tono) * f * r.uniform(.88, 1.08) * pie), np.ones((4, 1))], 1))

    def emite(self, B, celda, S):
        from . import casas_piezas as z
        if not self.P:
            return 0
        P, N, C, O = np.array(self.P), np.array(self.N), np.array(self.C), np.array(self.S)
        c = P.reshape(-1, 20, 3).mean(1)                                     # ninguna en la calle, encima de un murete ni dentro de una casa
        m = np.isin(S.zona(c[:, 0], c[:, 2])[0], TIERRA) & (S.a_duro(c[:, 0], c[:, 2]) > .12) & (S.a_casa(c[:, 0], c[:, 2]) > .1)
        m = np.repeat(m, 5)
        P, N, C, O = P[m], N[m], C[m], O[m]
        g = np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1])
        e = np.argmax(np.abs(g), 1)
        U = np.stack([np.where(e[:, None] == 0, P[..., 2], P[..., 0]), np.where(e[:, None] == 1, P[..., 2], P[..., 1])], 2) + np.repeat(np.arange(len(P) // 5) * 1.37, 5)[:, None, None]
        cel = np.array([celda(*p) for p in P[::5].mean(1)[:, [0, 2]]])
        cel = np.repeat(cel, 5, 0)
        for c in np.unique(cel, axis=0):
            m = (cel == c).all(1)
            z.quads(B, 'alb_esquisto', P[m], U[m], N[m], C[m], 'vc', N=O[m], celda=tuple(int(v) for v in c))
        return 2 * len(P)


def picos(B, D):
    """Fuera de datos.REJILLA altura_zona() prolonga la rejilla en línea recta y se dispara: los patios que salen por el sur (z > 190) dejaban
    muros de 20 m en el aire. Aquí lo ya puesto por otros módulos vuelve al relieve; donde está bien no cambia nada."""
    x0, z0, x1, z1 = D.REJILLA
    n = 0
    for (mat, _, _), q in B.buckets.items():
        if not mat.startswith('alb_') and mat not in ('concrete', 'dirt', 'curb', 'plaster') or not q.verts:
            continue
        V = np.array(q.verts, float).reshape(-1, 3)
        f = (V[:, 0] < x0) | (V[:, 0] > x1) | (V[:, 2] < z0) | (V[:, 2] > z1)
        if not f.any():
            continue
        i = np.flatnonzero(f)
        h = D.altura_horizonte(V[i, 0], V[i, 2])
        s = V[i, 1] - h
        m = (s > 2.6) | (s < -1.5)
        if m.any():
            V[i[m], 1] = h[m] + np.where(s[m] > 0, .12, -.25)
            q.verts = V.ravel().tolist()
            n += int(m.sum())
    return n


def ribazo(B, ctx):
    """Al pie del muro de la calle de la Huerta, al sur de donde acaba fuente.paseo(), el LiDAR mezcla la calle de arriba con el campo de
    abajo y la tierra subía por el muro en picos de 4 m. En la foto 055 el campo llega llano hasta el muro. Baja la tierra, y con ella el pie
    del muro (malla y colisión), lo que hay encima y los sitios de cobertura."""
    from .terreno import dist_segmentos, ruido
    D = ctx.datos
    m = next((m for m in D.muros() if m.id.startswith('contencion_campo_04004A00300078_huerta') and any(-84 < p[0] < -80 and 18 < p[1] < 22 for p in m.pie)), None)
    if m is None:
        return 0
    A = np.array([p[:3] for p in m.pie], float)
    A = A[(A[:, 1] > 0) & (A[:, 1] < 40)]
    A = A[np.argsort(A[:, 1])]
    seg = np.concatenate([A[:-1, :2], A[1:, :2]], 1)
    pie = lambda z: np.interp(z, A[:, 1], A[:, 2])  # noqa: E731
    muro = lambda z: np.interp(z, A[:, 1], A[:, 0])  # noqa: E731

    def caja(x, z):
        return (z > 3) & (z < 35) & (x > muro(z) - 9) & (x < muro(z) + .9)

    def suelo(x, z, y):
        """cota nueva de un punto que estaba a la cota y."""
        d = dist_segmentos(x, z, seg)
        t = -10.86 + .50 * np.exp(-d / 1.1) + .16 * (ruido(x, z, 2.2, 88) - .4) + .035 * np.clip(z - 22, 0, 20)
        w = np.clip((z - 4) / 4, 0, 1) * np.clip((34 - z) / 7, 0, 1) * np.clip((9 - d) / 3, 0, 1)
        w = w * w * (3 - 2 * w)
        return y + (np.minimum(y, t) - y) * w

    def baja(x, z):
        y = np.minimum(np.asarray(D.altura(x, z), float), pie(z) + .3)
        return y - suelo(x, z, y)

    n = 0
    for (mat, modo, ce), q in B.buckets.items():
        if not q.verts:
            continue
        V = np.array(q.verts, float).reshape(-1, 3)
        i = np.flatnonzero(caja(V[:, 0], V[:, 2]))
        if not len(i):
            continue
        x, y, z = V[i].T
        if mat == 'alb_tierra':
            y1 = suelo(x, z, y)
        elif mat == 'alb_esquisto' or mat.startswith('alb_calcas') or mat == 'decals':
            y1 = np.where(y < np.minimum(np.asarray(D.altura(x, z), float), pie(z) + .3) + .6, y - baja(x, z), y)
        else:                                                                # muros: solo los vértices de abajo
            b_ = (y < pie(z) + .12) & (x > muro(z) - .9)
            y1 = np.where(b_, np.minimum(y, suelo(x, z, pie(z)) - .35), y)
        c = np.abs(y1 - y) > .004
        if not c.any():
            continue
        V[i, 1] = y1
        dy = np.zeros(len(V))
        dy[i] = y1 - y
        q.verts = V.ravel().tolist()
        E = np.array([k for p in q.polys for k in p])
        if mat == 'alb_tierra':
            if q.nrm is not None and len(q.nrm):
                N = np.array(q.nrm, float).reshape(-1, 3)
                k = np.flatnonzero(np.abs(dy[E]) > .004)
                a, w, e = V[E[k], 0], V[E[k], 2], .35
                g = lambda a, w: suelo(a, w, np.minimum(np.asarray(D.altura(a, w), float), pie(w) + .3))  # noqa: E731
                M = np.stack([g(a - e, w) - g(a + e, w), np.full(len(k), 2 * e), g(a, w - e) - g(a, w + e)], 1)
                N[k] = M / np.linalg.norm(M, axis=1, keepdims=True)
                q.nrm = N.ravel().tolist()
        elif len(q.uv) == 2 * len(E):
            U = np.array(q.uv, float).reshape(-1, 2)
            ln = np.array([len(p) for p in q.polys])
            o = np.repeat(np.arange(len(ln)), ln)
            t = np.zeros(len(ln), bool)
            t[o[np.abs(dy[E]) > .004]] = True
            t = t[o]                                                         # la v contaba desde el pie: con el pie en dientes de sierra, los desconchones salían torcidos
            U[t, 1] = V[E[t], 1] + 12
            q.uv = U.ravel().tolist()
        n += int(c.sum())
    for c in B.colliders:
        if c.get('kind') != 'tris':
            continue
        T = np.array(c['tris'], float).reshape(-1, 3)
        i = np.flatnonzero(caja(T[:, 0], T[:, 2]))
        if not len(i):
            continue
        x, y, z = T[i].T
        k = (y < pie(z) + .12) & (x > muro(z) - .9)
        if k.any():
            T[i[k], 1] = np.minimum(y[k], suelo(x[k], z[k], pie(z[k])) - .35)
            c['tris'] = T.round(2).reshape(-1, 3, 3).tolist()
    for L in (ctx.props, ctx.cover):
        for p in L:
            r = p['pos'] if 'pos' in p else p['p']
            x, z = np.array([r[0]], float), np.array([r[2]], float)
            if caja(x, z)[0] and x[0] < muro(z)[0] - .1 and r[1] < float(D.altura(x, z)[0]) + .4:
                r[1] = round(r[1] - float(baja(x, z)[0]), 3)
    return n


def _limites(D, S):
    """puntos cada 45 cm en el borde de las zonas de tierra: x, z, normal hacia fuera, tipo propio, tipo de fuera, salto, distancia a la calle."""
    X, T = [], []
    for (q, _), tipo in zip(S.Z, S.tipo):
        if tipo not in TIERRA:
            continue
        for an in q.anillos:
            p = np.array([v[:2] for v in an], float)
            e = np.roll(p, -1, 0) - p
            for a, d in zip(p, e):
                l = math.hypot(*d)  # noqa: E741
                if l < .05:
                    continue
                m = max(1, int(l / .45))
                n = np.array((d[1], -d[0])) / l
                for k in range(m):
                    X.append((*(a + d * (k + .5) / m), *n))
                    T.append(tipo)
    X, T = np.array(X), np.array(T, object)
    from .entorno_arboles import _fuera
    m = _fuera((-103, -133, 103, 133), X[:, 0], X[:, 1]) == 0
    X, T = X[m], T[m]
    o, i = X[:, :2] + X[:, 2:] * .4, X[:, :2] - X[:, 2:] * .4
    to, _ = S.zona(o[:, 0], o[:, 1])
    ti, _ = S.zona(i[:, 0], i[:, 1])
    s = ti == T                                                              # el anillo mira al revés en los huecos
    return X[s], T[s], to[s], (D.altura(o[:, 0], o[:, 1]) - D.altura(i[:, 0], i[:, 1]))[s], S.a_calle(X[s, 0], X[s, 1])


def _coronas(B):
    """borde alto y bajo de cada paño de muro de piedra: (x, z, normal, y alta, y baja, ancho)."""
    out = []
    for k, q in B.buckets.items():
        if k[0] not in PIEDRA or not q.polys:
            continue
        V = np.array(q.verts).reshape(-1, 3)
        for p in q.polys:
            v = V[list(p)]
            g = np.cross(v[1] - v[0], v[2] - v[0])
            l = np.linalg.norm(g)  # noqa: E741
            if l < .22 or abs(g[1]) > .25 * l:
                continue
            y0, y1 = v[:, 1].min(), v[:, 1].max()
            if y1 - y0 < .35:
                continue
            m = v.mean(0)
            out.append((m[0], m[2], g[0] / l, g[2] / l, float(np.sort(v[:, 1])[-2:].mean()), float(np.sort(v[:, 1])[:2].mean()), float(np.hypot(*np.ptp(v[:, [0, 2]], 0)))))
    return np.array(out).reshape(-1, 7)


_ORTO = []


def tono(x, w, todo=False):
    """Tinte de `alb_tierra` con el que el suelo coge el tono que tiene ese sitio en la imagen de la sierra (la ortofoto sin casas ni sombras). El
    tinte solo oscurece: lo muy claro se queda en 1 sin cambiar de color."""
    import json
    import os
    import matlib
    if not _ORTO:
        import bpy
        ruta = os.path.join(b.DERIVADOS, '..', '..', '..', '..', 'public', 'assets', 'env', 'textures', 'alb_sierra_cerca', 'albedo.webp')
        J = json.load(open(os.path.join(os.path.dirname(ruta), '..', 'materials.json'), encoding='utf-8'))
        im = bpy.data.images.load(ruta)
        n = 1200                                                             # 2 m por píxel
        im.scale(n, n)
        A = np.empty(n * n * 4, np.float32)
        im.pixels.foreach_get(A)
        bpy.data.images.remove(im)
        A = A.reshape(n, n, 4)[::-1, :, :3].astype(float)
        A = np.where(A <= .04045, A / 12.92, ((A + .055) / 1.055) ** 2.4)
        q = matlib.MATERIALS['alb_sierra_cerca']
        _ORTO.extend((A, q['origen'], q['tile'], np.array(J.get('materials', J)['alb_tierra']['avg'])))
    A, (ox, oz), lado, avg = _ORTO
    n = len(A)
    u, v = (np.asarray(x) - ox) / lado * n - .5, (np.asarray(w) - oz) / lado * n - .5
    i, j = np.clip(np.floor(u).astype(int), 0, n - 2), np.clip(np.floor(v).astype(int), 0, n - 2)
    a, e = np.clip(u - i, 0, 1)[:, None], np.clip(v - j, 0, 1)[:, None]
    c = (A[j, i] * (1 - a) + A[j, i + 1] * a) * (1 - e) + (A[j + 1, i] * (1 - a) + A[j + 1, i + 1] * a) * e
    t = .78 * c / avg
    t = np.maximum(.16, t / np.maximum(1, t.max(1, keepdims=True)))
    return (t, avg, c) if todo else t


def a_sierra(B, S, marco, lejos=30.0):
    """El campo de terreno.py que queda a más de `lejos` metros de cualquier calle pasa al material de las laderas (alb_sierra_cerca, sin
    horneado): lleva el dibujo de verdad de cada parcela y no hay raya donde acaba la caja de terreno.py. Va en modo 'vc' porque el suelo
    colisiona con su propia malla: el juego solo trata como horizonte las mallas 'nb' de ese material."""
    D = S.D
    n = 0
    for (mat, modo, ce), q in list(B.buckets.items()):
        if mat != 'alb_tierra' or not q.polys:
            continue
        V = np.array(q.verts).reshape(-1, 3)
        P3 = np.array([p[:3] for p in q.polys])
        c = V[P3].mean(1)
        g = np.cross(V[P3[:, 1]] - V[P3[:, 0]], V[P3[:, 2]] - V[P3[:, 0]])
        t = S.zona(c[:, 0], c[:, 2])[0]
        m = (S.a_calle(c[:, 0], c[:, 2]) > lejos) & np.isin(t, ('campo', 'barranco', 'patio', 'tierra')) & (g[:, 1] > 1e-5)
        if not m.any():
            continue
        d = B.bucket('alb_sierra_cerca', 'vc', ce)                           # en 'nb' sería horizonte: sin colisión ni navmesh
        if d.nrm is None:
            d.nrm = geo.corner_normals(d.verts, d.polys, d.smooth) if d.polys else []
        E = np.array([i for p, v in zip(q.polys, m) if v for i in p])
        W = V[E]
        e = 1.0
        gx, gz = (D.altura(W[:, 0] + e, W[:, 2]) - D.altura(W[:, 0] - e, W[:, 2])) / (2 * e), (D.altura(W[:, 0], W[:, 2] + e) - D.altura(W[:, 0], W[:, 2] - e)) / (2 * e)
        N = np.stack([-gx, np.ones(len(W)), -gz], 1)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        T, avg, A = tono(W[:, 0], W[:, 2], True)
        w = np.clip((lejos + 18 - S.a_calle(W[:, 0], W[:, 2])) / 16, 0, 1)[:, None]                              # junto a alb_tierra, su mismo tono
        K = np.clip(1 + (T * avg / np.maximum(A, .02) - 1) * w, .2, 1)
        k0 = len(d.verts) // 3
        d.verts.extend(W.ravel().tolist())
        ln = np.array([len(p) for p in q.polys])
        o = 0
        for l in ln[m]:  # noqa: E741
            d.polys.append(tuple(range(k0 + o, k0 + o + l)))
            o += l
        d.uv.extend(np.stack([W[:, 0] - marco[0], 1.0 - (W[:, 2] - marco[1])], 1).ravel().tolist())
        d.col.extend(np.concatenate([K, np.ones((len(K), 1))], 1).ravel().tolist())
        d.nrm.extend(N.ravel().tolist())
        d.smooth.extend([True] * int(m.sum()))
        d.npoly = len(d.polys)
        es = np.repeat(~m, ln)
        q.uv = np.array(q.uv).reshape(-1, 2)[es].ravel().tolist()
        q.col = np.array(q.col).reshape(-1, 4)[es].ravel().tolist()
        if q.nrm is not None and len(q.nrm):
            q.nrm = np.array(q.nrm, float).reshape(-1, 3)[es].ravel().tolist()
        q.smooth = [s for s, v in zip(q.smooth, m) if not v]
        if q.isl is not None:
            q.isl = [s for s, v in zip(q.isl, m) if not v]
        q.polys = [p for p, v in zip(q.polys, m) if not v]
        q.npoly = len(q.polys)
        n += int(m.sum())
    return n


def huertos(B, S):
    """Pasa a `alb_tierra` el suelo de los patios de tierra (S.huertos), salvo el metro largo pegado a la casa."""
    n = 0
    for (mat, modo, ce), q in list(B.buckets.items()):
        if mat != 'alb_cemento' or not q.polys or not S.huertos:
            continue
        V = np.array(q.verts).reshape(-1, 3)
        c = np.array([V[list(p)].mean(0) for p in q.polys])
        m = np.zeros(len(c), bool)
        for z in S.huertos:
            m |= b.dentro_anillos(z.anillos, c[:, 0], c[:, 2])
        i = np.flatnonzero(m)
        if len(i):
            g = np.array([np.abs(np.cross(V[q.polys[j][1]] - V[q.polys[j][0]], V[q.polys[j][2]] - V[q.polys[j][0]])[1]) for j in i])
            i = i[(S.a_casa(c[i, 0], c[i, 2]) > 1.3) & (g > 1e-4)]
        if not len(i):
            continue
        d = B.bucket('alb_tierra', modo, ce)
        pasan = set(i.tolist())
        esq = np.cumsum([0] + [len(p) for p in q.polys])
        queda = {k: [] for k in ('polys', 'uv', 'col', 'nrm', 'smooth', 'isl')}
        nq = q.nrm if q.nrm is not None else geo.corner_normals(q.verts, q.polys, q.smooth) if d.nrm is not None else None
        for j, p in enumerate(q.polys):
            a, e = esq[j], esq[j + 1]
            if j in pasan:
                k0 = len(d.verts) // 3
                for v in p:
                    d.verts.extend(q.verts[v * 3:v * 3 + 3])
                if d.nrm is not None:
                    N = nq[a:e]
                    d.nrm.extend([x for w in N for x in w] if len(N) and hasattr(N[0], '__len__') else nq[a * 3:e * 3])
                d.polys.append(tuple(range(k0, k0 + len(p))))
                d.uv.extend(q.uv[a * 2:e * 2])
                d.col.extend((.86, .80, .68, 1.0) * len(p))
                d.smooth.append(q.smooth[j])
                if d.isl is not None:
                    d.isl.append(0)
                d.npoly += 1
                n += 1
            else:
                queda['polys'].append(p)
                queda['uv'].extend(q.uv[a * 2:e * 2])
                queda['col'].extend(q.col[a * 4:e * 4])
                queda['smooth'].append(q.smooth[j])
                if q.nrm is not None:
                    queda['nrm'].extend(q.nrm[a * 3:e * 3])
                if q.isl is not None:
                    queda['isl'].append(q.isl[j])
        q.polys, q.uv, q.col, q.smooth, q.npoly = queda['polys'], queda['uv'], queda['col'], queda['smooth'], len(queda['polys'])
        q.nrm = queda['nrm'] if q.nrm is not None else None
        q.isl = queda['isl'] if q.isl is not None else None
    return n


def grietas(B, ctx, S):
    """Juntas de los paños de gunita: líneas oscuras de 4 a 9 cm que bajan torcidas por el talud, y alguna que lo cruza."""
    from . import casas_piezas as z
    D = ctx.datos
    q = next((q for (q, _) in S.Z if q.tipo == 'talud'), None)
    if q is None:
        return
    an = np.array([p[:2] for p in q.anillos[0]])
    r = b.azar('grietas')
    Q, N, C = [], [], []
    alt = lambda p: float(D.altura(p[0], p[1]))  # noqa: E731
    for w0 in np.arange(an[:, 1].min() + 4, an[:, 1].max() - 2, 6.5):
        w0 = w0 + r.uniform(-1.8, 1.8)
        x = np.arange(an[:, 0].min(), an[:, 0].max(), .5)
        m = b.dentro_anillos(q.anillos, x, np.full(len(x), w0))
        if m.sum() < 6:
            continue
        p = np.array((x[m].min() + .4, w0))                                  # pie del talud (al oeste); la ladera sube al este
        pts = [p]
        rumbo = r.uniform(-.25, .25)
        for _ in range(60):
            g = np.array([alt(p + (.4, 0)) - alt(p - (.4, 0)), alt(p + (0, .4)) - alt(p - (0, .4))])
            g = g / max(1e-6, np.linalg.norm(g))
            rumbo = rumbo * .8 + r.uniform(-.35, .35)
            p = p + .8 * np.array((g[0] * math.cos(rumbo) - g[1] * math.sin(rumbo), g[0] * math.sin(rumbo) + g[1] * math.cos(rumbo)))
            if not b.dentro_anillos(q.anillos, p[0], p[1]):
                break
            pts.append(p)
        if len(pts) < 5:
            continue
        k = r.randrange(0, 3)
        pts = pts[k:]
        e = np.gradient(np.array(pts), axis=0)
        l = np.stack([-e[:, 1], e[:, 0]], 1) / np.maximum(1e-6, np.linalg.norm(e, axis=1))[:, None]  # noqa: E741
        an_ = [r.uniform(.016, .042) * min(1, .35 + .3 * min(i, len(pts) - 1 - i)) for i in range(len(pts))]
        A, Z = [pts[i] - l[i] * an_[i] for i in range(len(pts))], [pts[i] + l[i] * an_[i] for i in range(len(pts))]
        P3 = lambda p: (p[0], alt(p) + .035, p[1])  # noqa: E731
        for i in range(len(pts) - 1):
            Q.append([P3(A[i]), P3(Z[i]), P3(Z[i + 1]), P3(A[i + 1])])
            N.append((0, 1, 0))
            C.append((*(np.array((.40, .33, .25)) * r.uniform(.7, 1.2)), 1))
    if Q:
        z.quads(B, 'alb_cemento', Q, None, N, np.array(C), 'vc')


def gunita(x, w, D):
    """Tinte de la gunita vieja: gris pardo, lavados ocres y anaranjados, corros claros y chorreones negros (040 y 055)."""
    from .terreno import ruido
    e = .6
    gx, gz = (D.altura(x + e, w) - D.altura(x - e, w)) / (2 * e), (D.altura(x, w + e) - D.altura(x, w - e)) / (2 * e)
    pe = np.hypot(gx, gz)
    dx, dz = gx / np.maximum(pe, .05), gz / np.maximum(pe, .05)
    a, l = -x * dz + w * dx, x * dx + w * dz  # noqa: E741
    n1, n2, n3 = ruido(x, w, 3.0, 71), ruido(x, w, 9.0, 72), ruido(a, l * .12, 1.7, 73)
    oc, cl = np.clip(n2 * 2.4 - .85 + .5 * (n1 - .5), 0, 1), np.clip(ruido(x, w, 5.0, 74) * 3 - 1.9, 0, 1)
    ch = np.clip(n3 * 3.0 - 1.85, 0, 1) * np.clip(ruido(a, l * .05, 6.0, 75) * 2 - .5, 0, 1)
    c = np.array([.66, .53, .38]) * (1 - oc[:, None]) + np.array([.95, .60, .28]) * oc[:, None]
    c = c + (np.array([1.0, .84, .60]) - c) * .55 * cl[:, None]
    c = c * (.80 + .30 * n1)[:, None]
    return np.clip(c * (1 - .62 * ch[:, None]), 0, 1)


def bordes(B, ctx, S, siembra, celda):
    """Piedras (malla) y plantas (campo `arboles`) en las juntas. Devuelve lo puesto y los puntos de junta para tinte()."""
    D = ctx.datos
    X, T, F, dy, via = _limites(D, S)
    pi = Piedras()
    n = 0
    y = D.altura(X[:, 0] - X[:, 2] * .4, X[:, 1] - X[:, 3] * .4)
    for i in range(len(X)):
        x, w, nx, nz = X[i]
        r = b.azar('borde', round(x, 2), round(w, 2))
        f, v = F[i], via[i]
        mismo = f in TIERRA
        if mismo and abs(dy[i]) < .3 and T[i] == f or v > 45:
            continue
        cerca = 1.0 if v < 16 else .55 if v < 28 else .25
        salto = abs(dy[i]) > .3
        duro = f in ('asfalto', 'hormigon', 'adoquin_rojo', 'adoquin_gris', 'cemento', 'acera')
        pp, ph = (.34, .50) if mismo and salto else (.16, .30) if mismo else (.17, .46) if duro else (.08, .26)
        if T[i] == 'talud':                                                  # gunita: nada en la ladera, y al pie lo que cae y lo que brota en la rendija
            pp, ph = (.10, .40) if duro and dy[i] < -.2 or duro else (0, .05)
        if r.random() < pp * cerca:                                          # piedra, o un corro que rueda cuesta abajo
            for k in range(1 + (r.random() < .3) + (r.random() < .15)):
                t = r.uniform(.05, .13) if duro or k else r.uniform(.08, .27) ** (1.0 if r.random() < .8 else .7)
                a, c = r.uniform(-.1, .75) + .3 * k, r.uniform(-.4, .4)
                px, pz = x - nx * a - nz * c, w - nz * a + nx * c
                pi.pon(px, float(D.altura(px, pz)), pz, min(t, .36), r)
        if r.random() < ph * cerca:
            a, c = r.uniform(.12, .7), r.uniform(-.3, .3)
            px, pz = x - nx * a - nz * c, w - nz * a + nx * c
            k = r.random()
            if duro or not (salto or mismo):
                e, s = ('esparto_01', r.uniform(.28, .62)) if k < .72 else ('dry_shrub_02', r.uniform(.5, .95))
            else:
                e, s = ('esparto_01', r.uniform(.45, 1.05)) if k < .50 else ('dry_shrub_01', r.uniform(.6, 1.35)) if k < .80 else ('dry_shrub_02', r.uniform(.7, 1.3)) if k < .955 else \
                    ('prickly_pear_01', r.uniform(.5, .95)) if k < .985 else ('agave_01', r.uniform(.45, .8))
            siembra.pon(e, px, pz, r, s, float(y[i]) - .03)
            n += 1
    # coronación y pie de los muros de piedra
    Q = _coronas(B)
    J = [X[(np.abs(dy) > .3), :2]]
    if len(Q):
        from .entorno_arboles import _fuera
        Q = Q[_fuera((-103, -133, 103, 133), Q[:, 0], Q[:, 1]) == 0]
        at, ab = Q[:, :2] - Q[:, 2:4] * .75, Q[:, :2] + Q[:, 2:4] * .45
        ya, yb = D.altura(at[:, 0], at[:, 1]), D.altura(ab[:, 0], ab[:, 1])
        ta, tb = S.zona(at[:, 0], at[:, 1])[0], S.zona(ab[:, 0], ab[:, 1])[0]
        arr, aba = np.isin(ta, TIERRA) & (np.abs(ya - Q[:, 4]) < .55), np.isin(tb, TIERRA) & (np.abs(yb - Q[:, 5]) < .8)
        J += [at[arr], ab[aba]]
        for i in np.flatnonzero(arr | aba):
            x, w, nx, nz, y1, y0, an = Q[i]
            r = b.azar('corona', round(x, 2), round(w, 2), round(y1, 1))
            c = r.uniform(-.5, .5) * an
            if arr[i] and r.random() < .42 * an:                             # asoma por encima del borde y cuelga un poco
                a = r.uniform(.12, .55)
                px, pz = x - nx * a - nz * c, w - nz * a + nx * c
                k = r.random()
                e, s = ('dry_shrub_01', r.uniform(.6, 1.45)) if k < .42 else ('esparto_01', r.uniform(.45, 1.0)) if k < .8 else ('dry_shrub_02', r.uniform(.7, 1.3)) if k < .96 else ('prickly_pear_01', r.uniform(.5, .9))
                siembra.pon(e, px, pz, r, s, y1 - .05)
                n += 1
            if arr[i] and r.random() < .30 * an:
                a = r.uniform(.1, .8)
                px, pz = x - nx * a - nz * c, w - nz * a + nx * c
                pi.pon(px, float(D.altura(px, pz)), pz, r.uniform(.07, .22), r)
            if aba[i] and r.random() < .5 * an:
                a = r.uniform(.12, .9)
                px, pz = x + nx * a - nz * c, w + nz * a + nx * c
                if r.random() < .5:
                    pi.pon(px, float(D.altura(px, pz)), pz, r.uniform(.06, .24), r)
                else:
                    siembra.pon('esparto_01' if r.random() < .6 else 'dry_shrub_02', px, pz, r, r.uniform(.4, .95), float(D.altura(px, pz)) - .03)
                    n += 1
    # pedriza suelta por la ladera que se ve de cerca
    r0 = np.random.default_rng(b.azar('pedriza').randrange(1 << 30))
    from .terreno import ruido
    P = np.stack([r0.uniform(-103, 103, 9000), r0.uniform(-133, 133, 9000)], 1)
    t, _ = S.zona(P[:, 0], P[:, 1])
    v = S.a_calle(P[:, 0], P[:, 1])
    m = np.isin(t, TIERRA) & (v > 2.0) & (v < 22) & (S.a_casa(P[:, 0], P[:, 1]) > .4)
    m &= r0.random(len(P)) < np.clip((ruido(P[:, 0], P[:, 1], 5.0, 77) - .45) * 2.2, .02, .6) * np.clip(1.25 - v / 22, .2, 1)
    for x, w in P[m]:
        r = b.azar('pedriza', round(x, 2), round(w, 2))
        for k in range(1 + (r.random() < .45) + (r.random() < .2)):
            px, pz = x + r.uniform(-.5, .5) * (k > 0), w + r.uniform(-.5, .5) * (k > 0)
            pi.pon(px, float(D.altura(px, pz)), pz, r.uniform(.06, .16) if k else r.uniform(.09, .33), r)
    tri = pi.emite(B, celda, S)
    return n, tri // 10, np.concatenate(J)


def tinte(B, ctx, S, junta, siembra):
    from .terreno import dist_segmentos, ruido  # noqa: F401
    D = ctx.datos
    # copas grandes: hojarasca y sombra vieja debajo
    from .entorno_arboles import KIT
    C = [(v[k], v[k + 2], .42 * KIT[c][1] * v[k + 4]) for c, v in siembra.out.items() if KIT[c][0] > 2 for k in range(0, len(v), 5) if abs(v[k]) < 115 and abs(v[k + 2]) < 145]
    C += [(p['pos'][0], p['pos'][2], .42 * KIT[p['id']][1] * p.get('scale', 1)) for p in ctx.props if p.get('id') in KIT and KIT[p['id']][0] > 2]
    C = np.array(C).reshape(-1, 3)
    tot = 0
    for k, q in B.buckets.items():
        if k[0] not in ('alb_tierra', 'alb_bancal', 'alb_cemento') or not q.polys:
            continue
        if k[0] == 'alb_cemento':                                            # solo el talud de gunita
            tz = next((t for t, _ in S.Z if t.tipo == 'talud'), None)
            V = np.array(q.verts).reshape(-1, 3)
            P1 = np.array([p[0] for p in q.polys])
            c = np.array([V[list(p)].mean(0) for p in q.polys]) if tz else V[P1]
            m = b.dentro_anillos(tz.anillos, c[:, 0], c[:, 2]) if tz else np.zeros(len(P1), bool)
            if m.any():
                ln = np.array([len(p) for p in q.polys])
                E = np.array([i for p in q.polys for i in p])
                es = np.repeat(m, ln)
                col = np.array(q.col, float).reshape(-1, 4)
                os_ = es & (col[:, 0] > .485)                                 # las grietas ya traen su tono
                col[os_, :3] = gunita(V[E[os_], 0], V[E[os_], 2], D)
                q.col = col.ravel().tolist()
            continue
        V = np.array(q.verts).reshape(-1, 3)
        E = np.array([i for p in q.polys for i in p])
        col = np.array(q.col, float).reshape(-1, 4)
        x, w = V[:, 0], V[:, 2]
        if k[0] == 'alb_bancal':                                             # lo alto de la pared, manchado de tierra que cae
            n1 = ruido(x + V[:, 1], w, 1.3, 61)
            f = (.70 + .34 * n1)[:, None] * (np.array([1.0, .90, .74]) * n1[:, None] + np.array([.86, .88, .90]) * (1 - n1[:, None]))
            col[:, :3] = np.clip(col[:, :3] * f[E], 0, 1)
            q.col = col.ravel().tolist()
            continue
        e = .6
        gx, gz = (D.altura(x + e, w) - D.altura(x - e, w)) / (2 * e), (D.altura(x, w + e) - D.altura(x, w - e)) / (2 * e)
        pe = np.minimum(1.6, np.hypot(gx, gz))
        n1, n2, n3 = ruido(x, w, 2.4, 51), ruido(x, w, 8.0, 52), ruido(x, w, 30.0, 53)
        # reguero: ruido fino a lo ancho de la ladera y muy largo cuesta abajo
        dx, dz = gx / np.maximum(pe, .05), gz / np.maximum(pe, .05)
        a, l = -x * dz + w * dx, x * dx + w * dz  # noqa: E741
        rg = np.clip(ruido(a, l * .16, 1.9, 54) * 2.6 - 1.45, 0, 1) * np.clip((pe - .22) * 2.2, 0, 1)
        pasto = np.clip(n2 * 1.5 + n1 * .7 + n3 * .5 - .95, 0, 1) * np.clip(1.25 - pe * .8, .15, 1)
        pedr = np.clip(n3 * 1.2 + (1 - n1) * .8 - 1.0 + pe * .35, 0, 1)
        parda = np.clip((1 - n2) * 1.7 + n1 * .5 - 1.05, 0, 1)
        f = np.ones((len(V), 3))
        vera = np.clip(1.2 - S.a_duro(x, w) / 6.0, 0, 1) * np.clip(1.2 - pe * 1.6, 0, 1) * np.clip(n1 * 1.3 + n2 * .6 - .35, 0, 1)      # la vera de la calle, de pasto seco (foto 055)
        vd = S.verdor(x, w)
        cerr, hier = (vd == 'O') * .45 + (vd == 'o') * .25, (vd == ',') * .5
        f = f * (1 - cerr[:, None]) + np.array([.55, .54, .38]) * cerr[:, None]                                  # mantillo y sombra bajo lo cerrado
        f = f * (1 - .5 * hier[:, None]) + f * np.array([.80, .86, .50]) * .5 * hier[:, None]
        corte = np.clip((pe - .55) * 1.8, 0, 1) * np.clip((17 - S.a_calle(x, w)) / 6, 0, 1) * ~((x > -93) & (x < -78) & (w > 3) & (w < 36))
        capa = ruido(V[:, 1] * 2.6, l * .22, 1.0, 57)                        # desmonte de la carretera: tierra ocre a la vista, en capas (foto 004)
        f = f * (1 - corte[:, None]) + (np.array([1.0, .82, .57]) * (.74 + .34 * capa)[:, None]) * corte[:, None]
        for m, t in ((pedr, (.93, .95, .98)), (parda, (.80, .70, .60)), (pasto, (1.0, .885, .60)), (rg, (.66, .62, .56))):
            f = f * (1 - m[:, None]) + f * np.array(t) * m[:, None]
        if len(junta):
            d = np.full(len(V), 9.0)
            for i in range(0, len(junta), 500):
                d = np.minimum(d, np.hypot(x[:, None] - junta[None, i:i + 500, 0], w[:, None] - junta[None, i:i + 500, 1]).min(1))
            f *= (1 - np.clip(1.25 - d, 0, 1) * (.22 + .22 * n1))[:, None]
        if len(C):
            s = np.zeros(len(V))
            for i in range(0, len(C), 400):
                c = C[i:i + 400]
                s = np.maximum(s, np.clip(1.25 - np.hypot(x[:, None] - c[None, :, 0], w[:, None] - c[None, :, 1]) / c[None, :, 2], 0, 1).max(1))
            f *= 1 - s[:, None] * np.array([.30, .34, .40])
        en = S.zona(x, w)[0]
        f = np.where(np.isin(en, ('jardin',))[:, None], 1.0, f)
        g = np.where(np.isin(en, ('jardin', 'bancal'))[:, None], 0.0, .85)
        base = tono(x, w)
        col[:, :3] = np.clip((col[:, :3] * (1 - g[E]) + base[E] * 1.12 * g[E]) * f[E], 0, 1)
        p = (.72 * vera * (en != 'jardin'))[E][:, None]
        col[:, :3] = col[:, :3] * (1 - p) + np.array([1.0, .89, .62]) * p                    # rastrojo claro
        q.col = col.ravel().tolist()
        tot += len(V)
    return tot
