"""Suelo de los mapas de la costa: convierte en malla el trazado de datos.py.

Una sola triangulación con todos los bordes dentro (capas, bordillos, huecos de los demás módulos); cada triángulo toma el material de la
capa que manda en su centro. Encima, en malla propia: bordillo por piezas, rigola, juntas de betún, marcas viales, tapas, sumideros,
lenguas de tierra que muerden el pavimento y piedras sueltas. Sin trazado (calas, Jaén) queda el relieve en rejilla.
"""
import math
import os

import numpy as np

from . import base as b
from . import datos as D
from . import poli

HIERRO = (.055, .050, .046, 1.0)
BETUN = (.30, .30, .31, 1.0)
FUERA_LM = 14.0                             # a más distancia de la caja, luz por vértice: no gasta mapa de luz
CERCA = 9.0                                 # metros fuera de la caja de detalle que siguen llevando todo el despiece
PASO_LEJOS = 3.0                            # largo de las piezas de bordillo fuera de la caja de detalle
SUAVES = ({'acera', 'parcela', 'barranco', 'via'}, {'isla', 'paseo'}, {'calzada'}, {'arriate', 'arriate_acera'}, {'alcorque'}, {'mediana'}, {'terraza'})


# ------------------------------------------------------------------------------------------------ utilidades
def _remuestrea(P, paso, cerrado=False, quiebro=14.0):
    """Polilínea a pasos casi iguales que conserva las esquinas de más de `quiebro` grados."""
    P = [tuple(map(float, p)) for p in P]
    n = len(P)
    esq = []
    for i in range(n):
        if not cerrado and i in (0, n - 1):
            esq.append(i)
            continue
        a, c, d = P[i - 1], P[i], P[(i + 1) % n]
        g = abs((math.atan2(d[1] - c[1], d[0] - c[0]) - math.atan2(c[1] - a[1], c[0] - a[0]) + math.pi) % (2 * math.pi) - math.pi)
        if math.degrees(g) > quiebro:
            esq.append(i)
    if cerrado and not esq:
        esq = [0]
    tramos = list(zip(esq, esq[1:])) + ([(esq[-1], esq[0] + n)] if cerrado else [])
    out = []
    for i, j in tramos:
        Q = np.array([P[k % n] for k in range(i, j + 1)])
        S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(Q, axis=0).T))))
        m = max(1, round(S[-1] / paso))
        q = np.linspace(0, S[-1], m + 1)[:-1]
        out += list(zip(np.interp(q, S, Q[:, 0]).tolist(), np.interp(q, S, Q[:, 1]).tolist()))
    return out if cerrado else out + [P[-1]]


def _pinta(B, mat, pts, tris, uv, col, modo='lm', suave=True, normales=None, celda=None):
    """Como base.malla, pero con color por vértice (RGBA) y troceada por celdas."""
    if not len(tris):
        return
    from lvl import geo
    pts, tris, uv, col = np.asarray(pts, float), [tuple(t) for t in tris], np.asarray(uv, float), np.asarray(col, float)
    grupos = {}
    for t in tris:
        c = pts[list(t)].mean(0)
        grupos.setdefault(celda or geo.cell_of(c[0], c[2]), []).append(t)
    for cel, T in grupos.items():
        us = sorted({i for t in T for i in t})
        re = {i: k for k, i in enumerate(us)}
        T2 = [tuple(re[i] for i in t) for t in T]
        q = B.bucket(mat, modo, cel)
        n0 = len(q.col)
        b.malla(B, mat, pts[us].tolist(), T2, uv[us].tolist(), (1, 1, 1, 1), modo, suave, normales[us].tolist() if normales is not None else None, cel)
        q.col[n0:] = np.clip(np.array([col[i] for t in T for i in t]), 0, 1).ravel().tolist()


def _orienta(pts, tris):
    """Triángulos en planta (x, z) → cara hacia arriba."""
    P = np.asarray(pts, float)
    T = np.asarray(tris, int)
    a, e, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    s = (e[:, 0] - a[:, 0]) * (c[:, -1] - a[:, -1]) - (e[:, -1] - a[:, -1]) * (c[:, 0] - a[:, 0])
    T[s > 0] = T[s > 0][:, ::-1]
    return T


def _uv(x, z, rumbo=(1.0, 0.0)):
    n = math.hypot(*rumbo)
    dx, dz = rumbo[0] / n, rumbo[1] / n
    return np.stack([x * dx + z * dz, x * dz - z * dx], -1)


def _normales(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, T[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


class Cota:
    """Altura de la malla ya hecha (no de la fórmula): lo que se pinta encima no se hunde ni flota."""

    def __init__(self, P, T):
        self.arbol = None
        try:
            from mathutils.bvhtree import BVHTree
            self.arbol = BVHTree.FromPolygons(P.tolist(), T.tolist())
        except ImportError:
            pass

    def __call__(self, x, z):
        if self.arbol is None:
            return D.altura(x, z)
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        out = np.empty(x.shape)
        for i, (a, c) in enumerate(zip(x.ravel(), z.ravel())):
            h = self.arbol.ray_cast((a, 80.0, c), (0, -1, 0))[0]
            out.flat[i] = h[1] if h is not None else D.altura(float(a), float(c))
        return out if out.shape else float(out)


# ------------------------------------------------------------------------------------------------ reparto de arena
def arena(ctx, tipo, x, z):
    """COLOR_0.a de los pavimentos: 1 limpio, menos = arena que trae el viento y sacan los pies de la medialuna."""
    r, T = ctx.ficha.region, D.trazado()
    a = np.zeros(np.shape(x))
    n1, n2 = .5 + .5 * D.ruido(x, z, 1.4, 51), .5 + .5 * D.ruido(x, z, .42, 52)
    if tipo == 'paseo':
        t = (x - D.ANILLO[0]) * D.ROSADO[1] - (z - D.ANILLO[1]) * D.ROSADO[0]
        for t0, k in ((15.25, .85), (10.85, .55), (-12.5, .8)):
            a = np.maximum(a, k * np.exp(-np.abs(t - t0) / (.16 + .55 * n1)))
        a = np.maximum(a, .50 * np.clip(n1 * 1.5 - .62, 0, 1) * (.4 + .6 * n2))
    elif tipo == 'calzada':
        d = np.full(np.shape(x), 9.0)
        for q in T['bordillos']:
            c = D._cerca(x, z, q['linea'], q['cerrado'], 1.0)
            if c.any():
                d[c] = np.minimum(d[c], D.a_linea(x[c], z[c], q['linea'], q['cerrado'])[0])
        a = .62 * np.exp(-d / (.10 + .30 * n1)) * (.35 + .65 * n2)
        if ctx.ficha.detalle != ctx.ficha.caja:            # con vértices cada tres metros la cuneta de arena se comería la calle
            a = np.where(_fuera_de(ctx.ficha.detalle, x, z) > CERCA, .05, a)
    elif tipo in ('acera', 'parcela'):
        for q in T['alcorques']:
            d = np.maximum(np.hypot(x - q['p'][0], z - q['p'][1]) - q['lado'] * .5, 0)
            a = np.maximum(a, .75 * np.exp(-d / (.12 + .35 * n1)))
        a = np.maximum(a, .38 * np.clip(n1 * 1.5 - .70, 0, 1))
    return 1 - np.clip(a, 0, 1)


def _mancha(tipo, mat, x, z):
    """Variación de tono de cada vértice (multiplica al color de la capa)."""
    v = 1 + .055 * D.ruido(x, z, 5.5, 61) + .045 * D.ruido(x, z, 1.9, 62)
    if tipo == 'barranco':
        from . import pz_barranco
        return v * pz_barranco.tono(x, z, D)
    if tipo == 'calzada':
        T = D.trazado()
        R = np.hypot(x - D.ANILLO[0], z - D.ANILLO[1])
        for r in (37.2, 38.9, 41.4, 43.1):                 # roderas: el árido pulido clarea un poco
            v = v + .05 * np.exp(-((R - r) / .28) ** 2)
        for mx, mz, mr, k in T.get('manchas', ()):
            d = np.hypot(x - mx, z - mz) / mr + .25 * D.ruido(x, z, mr * .6, 63)
            v = v * (1 - k * (1 - D._sm(.45, 1.1, d)))
    return v


# ------------------------------------------------------------------------------------------------ la malla del suelo
def _fuera_de(caja, x, z):
    """Metros que le faltan a cada punto para entrar en la caja (negativo dentro)."""
    x0, z0, x1, z1 = caja
    return np.maximum.reduce([x0 - x, x - x1, z0 - z, z - z1])


def _puntos(ctx, T, lineas, vistas=None):
    """Vértices sueltos: densos en la zona que se pisa, muy densos en los baches, ralos lejos; nunca pegados a una línea."""
    ax0, az0, ax1, az1 = D.ambito()
    capas = []
    entera = ctx.ficha.detalle != ctx.ficha.caja            # mapa entero: el despiece fino solo en su caja de detalle
    for paso, (m0, m1) in ((.75, (-99, CERCA)), (3.0 if entera else 2.6, (CERCA, 30)), (6.0, (30, 999))) + (((1.5, (0, 0)),) if entera else ()):
        X, Z = np.meshgrid(np.arange(ax0 + .3, ax1, paso), np.arange(az0 + .3, az1, paso))
        X[1::2] += paso / 2
        X, Z = X.ravel(), Z.ravel()
        d = _fuera_de(ctx.ficha.detalle, X, Z)
        if entera:
            ladera = D._dentro(D.trazado()['capas'][T['orden']['barranco']]['anillo'], X, Z)
            c = _fuera_de(ctx.ficha.caja, X, Z)
            k = {.75: d <= CERCA, 3.0: (d > CERCA) & (c <= 10) & ~ladera, 6.0: (c > 10) & ~ladera, 1.5: ladera}[paso] & (X < ax1 - .2)
        else:
            k = (d > m0) & (d <= m1) & (X < ax1 - .2)
        capas.append((X[k], Z[k], paso * .38))
    for bx, bz, r, _ in T['baches']:
        q = np.arange(-r * 1.5, r * 1.5, .055)
        X, Z = np.meshgrid(bx + q, bz + q)
        X[1::2] += .027
        k = np.hypot(X - bx, Z - bz) < r * 1.45
        capas.append((X[k], Z[k], .018))
    for mx, mz, r, _ in T.get('manchas', ()):
        q = np.arange(-r * 1.2, r * 1.2, r * .4)
        X, Z = np.meshgrid(mx + q, mz + q)
        k = np.hypot(X - mx, Z - mz) < r * 1.2
        capas.append((X[k], Z[k], .06))
    for fx, fz, r, paso in T.get('finos', ()):
        q = np.arange(-r, r, paso)
        X, Z = np.meshgrid(fx + q, fz + q)
        X[1::2] += paso / 2
        k = np.hypot(X - fx, Z - fz) < r
        capas.append((X[k], Z[k], paso * .38))
    out = []
    if vistas is not None:                                 # mapa entero: distancia a los bordes que se ven, por muestras cada 25 cm
        from mathutils import Vector
        from mathutils.kdtree import KDTree
        M = np.concatenate([np.linspace(a, c, int(math.dist(a, c) / .25) + 2) for a, c in vistas])
        arbol = KDTree(len(M))
        for i, (x, z) in enumerate(M.tolist()):
            arbol.insert(Vector((x, z, 0)), i)
        arbol.balance()
    for X, Z, aire in capas:
        ok = np.ones(len(X), bool)
        if vistas is not None and aire > .2:
            out += [(x, z) for x, z in zip(X.tolist(), Z.tolist()) if arbol.find(Vector((x, z, 0)))[2] > aire]
            continue
        for P, cerr in lineas:
            c = ok & D._cerca(X, Z, P, cerr, max(.5, aire))
            if c.any():
                ok[c] = D.a_linea(X[c], Z[c], P, cerr)[0] > aire
        out += list(zip(X[ok].tolist(), Z[ok].tolist()))
    return out


def _suelo(B, ctx, T, kerbs):
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    huecos = [h['anillo'] for h in ctx.zonas_suelo] + T['huecos']
    lineas = [(c['anillo'], True) for c in T['capas']] + [(h, True) for h in huecos]
    de_capa = len(lineas)
    for k in kerbs:
        lineas += [(k['P'], k['cerrado']), (k['tras'], k['cerrado'])] + ([(k['rig'], k['cerrado']), (k['rig2'], k['cerrado'])] if k['rigola'] else [])
    pts, ed, vistas = [], [], [] if ctx.ficha.detalle != ctx.ficha.caja else None
    if vistas is not None:
        lineas += [(g, False) for g in T.get('guias', ())]
    bordes = {tuple(np.round(p, 3)) for k in T['bordillos'] for p in k['linea']}
    trozos = []
    for j, (P, cerr) in enumerate(lineas):
        P = [tuple(map(float, p[:2])) for p in P]
        for i in range(len(P) - (0 if cerr else 1)):
            a, c = P[i], P[(i + 1) % len(P)]
            if j < de_capa and tuple(np.round(a, 3)) in bordes and tuple(np.round(c, 3)) in bordes:
                continue                                   # borde que ya entra remuestreado con su bordillo
            if vistas is not None and j < len(T['capas']) and max(_fuera_de(ctx.ficha.detalle, np.array([a[0], c[0]]), np.array([a[1], c[1]]))) > 0:
                n = max(1, int(math.dist(a, c) / 2.0 + .5))   # lejos del detalle: a trozos que siguen el relieve, y solo donde el borde se ve
                q = np.linspace(a, c, n + 1)
                u = np.array([c[1] - a[1], a[0] - c[0]]) / max(math.dist(a, c), 1e-9) * .02
                trozos += [(*q[i_], *q[i_ + 1], *u) for i_ in range(n)]
                continue
            ed.append((len(pts), len(pts) + 1))
            pts += [a, c]
            if vistas is not None:
                vistas.append([a, c])
    if trozos:
        q = np.array(trozos)
        m = (q[:, :2] + q[:, 2:4]) / 2
        for a0, a1, c0, c1 in q[D.capa_en(*(m + q[:, 4:]).T) != D.capa_en(*(m - q[:, 4:]).T)][:, :4].tolist():
            ed.append((len(pts), len(pts) + 1))
            pts += [(a0, a1), (c0, c1)]
            vistas.append(pts[-2:])
    pts += _puntos(ctx, T, lineas, vistas)
    cx, cz = D.ANILLO[:2]
    V, _, F, _, _, _ = delaunay_2d_cdt([Vector((x - cx, z - cz)) for x, z in pts], ed, [], 0, 2e-4, False)
    P2 = np.array([(v.x + cx, v.y + cz) for v in V])
    F = np.array([tuple(f) for f in F], int)
    c = P2[F].mean(1)
    e1, e2 = P2[F[:, 1]] - P2[F[:, 0]], P2[F[:, 2]] - P2[F[:, 0]]
    ar = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    k = D.capa_en(c[:, 0], c[:, 1])
    ok = (k >= 0) & (np.abs(ar) > 2e-7)
    for h in huecos:
        ok &= ~D._dentro(h, c[:, 0], c[:, 1])
    for q in kerbs:
        ok &= ~q['franja'](c[:, 0], c[:, 1])
    F, k, ar = F[ok], k[ok], ar[ok]
    F[ar > 0] = F[ar > 0][:, ::-1]                          # cara hacia arriba
    # cotas: una por vértice y grupo de tipos; dentro del grupo manda el pavimento
    capas = T['capas']
    grupo = np.array([next(i for i, g in enumerate(SUAVES) if q['tipo'] in g) for q in capas])[k]
    vid, inv = np.unique(np.stack([F.ravel(), np.repeat(grupo, 3)], 1), axis=0, return_inverse=True)
    inv = inv.ravel()
    x, z = P2[vid[:, 0]].T
    y, tipo_v = np.full(len(vid), np.nan), np.zeros(len(vid), int)
    ktri = np.repeat(k, 3)
    for t in ('via', 'barranco', 'parcela', 'isla', 'acera', 'paseo', 'calzada', 'arriate', 'arriate_acera', 'alcorque', 'mediana', 'terraza'):      # el último pisa al anterior
        m = np.zeros(len(vid), bool)
        m[inv[np.isin(ktri, [i for i, q in enumerate(capas) if q['tipo'] == t])]] = True
        if m.any():
            y[m] = D.altura_tipo(t, x[m], z[m])
    if any(q['rigola'] for q in kerbs):                     # la rigola va en piezas aparte: el asfalto se esconde debajo
        cal = vid[:, 1] == 2
        for q in kerbs:
            if q['rigola']:
                c_ = cal & D._cerca(x, z, q['P'], q['cerrado'], 1.0)
                i = np.where(c_)[0]
                i = i[D.a_linea(x[i], z[i], q['P'], q['cerrado'])[0] < q['rigola'] - .008]
                y[i] -= .014
    P3 = np.stack([x, y, z], 1)
    Fv = inv.reshape(-1, 3)
    N = _normales(P3, Fv)
    x0, z0, x1, z1 = ctx.ficha.caja
    C = P3[Fv].mean(1)
    fuera = np.maximum.reduce([x0 - C[:, 0], C[:, 0] - x1, z0 - C[:, 2], C[:, 2] - z1]) > FUERA_LM
    for i, q, m, modo in [(i, q, (k == i) & (fuera == f), 'vc' if f else 'lm') for i, q in enumerate(capas) for f in (False, True)]:
        if not m.any():
            continue
        us, r = np.unique(Fv[m], return_inverse=True)
        X, Z = P3[us, 0], P3[us, 2]
        tin = np.array(q.get('tinte', (1, 1, 1)), float) * _mancha(q['tipo'], q['mat'], X, Z)[:, None]
        al = arena(ctx, q['tipo'], X, Z) if q['mat'] not in ('mp_tierra', 'mp_cesped', 'gravel') else np.ones(len(us))
        _pinta(B, q['mat'], P3[us], r.reshape(-1, 3), _uv(X, Z, q.get('rumbo', (1.0, 0.0))), np.column_stack([tin, al]), modo, True, N[us])
    _escalones(B, P3, Fv, vid, k, capas)
    ctx.cota = Cota(P3, Fv)
    return P3, Fv


def _escalones(B, P3, Fv, vid, k, capas):
    """Donde dos clases de suelo se tocan a distinta cota (arriate, alcorque) hace falta el cantito vertical."""
    lados = {}
    for t, (f, kk) in enumerate(zip(Fv, k)):
        for i in range(3):
            a, c = int(f[i]), int(f[(i + 1) % 3])
            lados.setdefault((min(vid[a, 0], vid[c, 0]), max(vid[a, 0], vid[c, 0])), []).append((a, c, kk))
    pts, tris, uv = {}, {}, {}
    for L in lados.values():
        if len(L) != 2 or vid[L[0][0], 1] == vid[L[1][0], 1]:
            continue
        (a, c, k1), (c2, a2, k2) = L
        if P3[a, 1] + P3[c, 1] < P3[a2, 1] + P3[c2, 1]:
            (a, c, k1), (c2, a2, k2) = (c2, a2, k2), (a, c, k1)
        if max(P3[a, 1] - P3[a2, 1], P3[c, 1] - P3[c2, 1]) < .002:
            continue
        canto = capas[k1].get('canto') or capas[k2].get('canto')       # andén viejo de la vía: donde el salto es grande, murete de hormigón
        canto = canto if max(P3[a, 1] - P3[a2, 1], P3[c, 1] - P3[c2, 1]) > .22 else None
        muro = capas[k1]['tipo'] == 'terraza' or capas[k2]['tipo'] == 'terraza' or bool(canto)      # el frente de un suelo en alto es un muro de verdad
        m = canto or (capas[k1].get('muro', 'mp_piedra') if muro else capas[k1]['mat'])
        m = (m, muro)
        p, t, u = pts.setdefault(m, []), tris.setdefault(m, []), uv.setdefault(m, [])
        n = len(p)
        p += [P3[a], P3[c], P3[c2], P3[a2]]
        L_ = math.dist(P3[a], P3[c])
        s = P3[a, 0] * .97 + P3[a, 2] * .22
        u += [(s, P3[a, 1]), (s + L_, P3[c, 1]), (s + L_, P3[c2, 1]), (s, P3[a2, 1])] if muro else [(s, 0), (s + L_, 0), (s + L_, .05), (s, .05)]
        t.append((n, n + 3, n + 2, n + 1))
    for m in pts:
        c = (1.0, 1.0, 1.0, 1.0) if m[1] else (.62, .60, .57, 1.0)
        _pinta(B, m[0], pts[m], tris[m], uv[m], np.tile(c, (len(pts[m]), 1)), 'lm' if m[1] else 'vc', False)
        if m[1] and m[0] not in b.SUELOS:
            b.col_tris(B, [tuple(q) for q in np.asarray(pts[m], float)], [f for q in tris[m] for f in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))], 'concrete')


# ------------------------------------------------------------------------------------------------ bordillo y rigola
def _aligera(P, caja, cerrado):
    """Quita puntos de una polilínea a pasos de un metro: fuera de la caja (y sus 9 m) quedan los quiebros y uno cada tres metros."""
    A = np.array(P)
    n = len(A)
    fuera = _fuera_de(caja, A[:, 0], A[:, 1]) > CERCA
    out, ini = [0], 0
    for i in range(1, n):
        a, c, d = A[out[-1]], A[i], A[(i + 1) % n] if (i + 1 < n or cerrado) else A[i]
        g = abs((math.atan2(d[1] - c[1], d[0] - c[0]) - math.atan2(c[1] - a[1], c[0] - a[0]) + math.pi) % (2 * math.pi) - math.pi) if i + 1 < n or cerrado else 9.0
        if not fuera[i] or g > math.radians(7) or math.dist(c, a) + math.dist(d, c) > PASO_LEJOS + .5 or (i + 1 < n and not fuera[i + 1]):
            out.append(i)
    return [tuple(A[i].tolist()) for i in out]


def _prepara_bordillos(ctx, T):
    out = []
    for q in T['bordillos']:
        P = _remuestrea(q['linea'], 1.0, q['cerrado'])
        if ctx.ficha.detalle != ctx.ficha.caja:            # lejos de la zona de detalle, piezas largas
            P = _aligera(P, ctx.ficha.detalle, q['cerrado'])
        lado = -1 if q['cerrado'] else 1                   # la acera queda a la izquierda del recorrido; la isla, a la derecha
        tras = b.desplaza(P, D.TIPO_ANCHO * lado, q['cerrado'])
        k = dict(q, P=P, tras=tras, lado=lado)
        if q['rigola']:
            k['rig'], k['rig2'] = b.desplaza(P, -q['rigola'] * lado, q['cerrado']), b.desplaza(P, -(q['rigola'] - .015) * lado, q['cerrado'])
        if q['cerrado']:
            k['franja'] = lambda x, z, P=P, R=tras: D._dentro(P, x, z) & ~D._dentro(R, x, z)
        else:
            k['franja'] = lambda x, z, Q=P + tras[::-1]: D._dentro(Q, x, z)
        out.append(k)
    return out


def _bordillos(B, ctx, T, kerbs):
    """Piezas de un metro: cara con poca inclinación, canto romo, tapa, junta hundida entre piezas, asientos desiguales y desportillados."""
    cx0, cz0, cx1, cz1 = ctx.ficha.detalle
    entero = ctx.ficha.detalle != ctx.ficha.caja
    for q in kerbs:
        P, n, lado = q['P'], len(q['P']), q['lado']
        A = np.array(P)
        frente_y = D.calzada(A[:, 0], A[:, 1], False)
        alto = D.realce(q, A[:, 0], A[:, 1])
        dentro_ = np.array(b.desplaza(P, lado, q['cerrado'])) - A       # hacia la acera; con el alargue del inglete
        u = 0.0
        pts, tris, uv, col = [], [], [], []
        for i in range(n if q['cerrado'] else n - 1):
            j = (i + 1) % n
            a, c = A[i], A[j]
            L = math.dist(a, c)
            m = (a + c) / 2
            lejos = max(cx0 - m[0], m[0] - cx1, cz0 - m[1], m[1] - cz1)
            r = b.azar('bordillo', q['id'], i)
            fina = lejos < 2.5
            asiento, sale = (r.gauss(0, .0022), r.gauss(0, .0016)) if fina else (0.0, 0.0)
            romo = .016 + r.random() * .010
            if fina:
                g = .0035 / L
                cortes = [(0.0, 1.0), (g, 0.0), (1 - g, 0.0), (1.0, 1.0)]
                if r.random() < .42 and L > .5:               # desportillado: entrante corto en la arista
                    s0, w = r.uniform(.12, .85), r.uniform(.025, .09) / L
                    h = r.uniform(.35, 1.0)
                    cortes += [(s0 - w, 0.0), (s0 - w * .25, -h), (s0 + w * .5, -h * .7), (s0 + w * 1.1, 0.0)]
                elif L > .7:
                    cortes += [(.5, 0.0)]
                cortes = sorted((s, f) for s, f in cortes if 0 <= s <= 1)
            else:
                cortes = [(0.0, 0.0), (1.0, 0.0)]
            banda = r.randrange(6) / 3.0 if fina else 0.0
            pint = q['amarillo']
            if pint:
                pint = min(.95, max(.0, r.gauss(.50, .17)))
                if r.random() < .10:
                    pint = r.uniform(0, .12)
            tono = r.gauss(1.0, .055)
            pf = (5 if fina else 3)
            base0 = len(pts)
            for s, f in cortes:
                p = a + (c - a) * s
                nn = dentro_[i] + (dentro_[j] - dentro_[i]) * s
                y0 = frente_y[i] + (frente_y[j] - frente_y[i]) * s
                h = alto[i] + (alto[j] - alto[i]) * s + (asiento if f <= 0 or fina else 0)
                junta, roto = max(0.0, f), max(0.0, -f)
                e = sale + .004 * junta
                ro = min(romo, h * .6) + .022 * roto
                hd = h - .004 * junta
                if fina:
                    sec = [(e, -.07, -.042), (e + .010, hd - ro, .15 - min(.145, ro)), (e + .010 + ro * .32, hd - ro * .30, .15 - ro * .3), (e + .010 + ro, hd - .004 * roto, .15 + ro * .4),
                           (D.TIPO_ANCHO + .004, h - asiento - .001, .32)]
                elif entero:                               # a ras: canto tendido, para que no salga una raya de sombra donde no hay escalón
                    k_ = min(1.0, max(0.0, (h - .02) / .06))
                    sec = [(e, -.002 - .048 * k_, 0.0), (e + .060 - .048 * k_, hd - .001 - .007 * k_, .14), (D.TIPO_ANCHO + .003, h, .32)]
                else:
                    sec = [(e, -.05, 0.0), (e + .012, hd - .008, .14), (D.TIPO_ANCHO + .003, h, .32)]
                for k_, (w, v, tv) in enumerate(sec):
                    pts.append((p[0] + nn[0] * w, y0 + v, p[1] + nn[1] * w))
                    uv.append((u + L * s, banda + tv))
                    o = (.62 if junta else 1.0) * tono * (.80 if k_ == 0 else 1.0) * (1.10 if roto and k_ in (1, 2, 3) else 1.0)
                    pa = pint * (1.0 if k_ > 1 else .85) * (0.0 if roto and k_ in (1, 2, 3) else 1.0)
                    col.append((o, o * .985, o * .955, pa))
            for s in range(len(cortes) - 1):
                for k_ in range(pf - 1):
                    v0 = base0 + s * pf + k_
                    f = (v0, v0 + pf, v0 + pf + 1, v0 + 1)
                    tris += [(f[0], f[1], f[2]), (f[0], f[2], f[3])] if lado > 0 else [(f[0], f[2], f[1]), (f[0], f[3], f[2])]
            u += L
        # el orden de giro sale del lado: cara vista hacia la calzada y hacia arriba
        X = np.array(pts)
        t0 = np.array(tris[:200])
        ny = np.cross(X[t0[:, 1]] - X[t0[:, 0]], X[t0[:, 2]] - X[t0[:, 0]])[:, 1].sum()
        if ny < 0:
            tris = [t[::-1] for t in tris]
        _pinta(B, 'mp_bordillo', pts, tris, uv, col, 'vc', True)
        if q['rigola']:
            _rigola(B, ctx, q, A, dentro_)


def _rigola(B, ctx, q, A, dentro_):
    cx0, cz0, cx1, cz1 = ctx.ficha.detalle
    pts, tris, uv, col = [], [], [], []
    if q['cerrado']:                                       # manzana entera: el último tramo cierra la vuelta
        A, dentro_ = np.concatenate([A, A[:1]]), np.concatenate([dentro_, dentro_[:1]])
    n = len(A)
    W = q['rigola']
    u = 0.0
    rejas = [D.a_linea([h[0]], [h[1]], [tuple(p) for p in A])[1][0] for h in q.get('sumi', ())]      # abscisa de cada sumidero
    for i in range(n - 1):
        a, c = A[i], A[i + 1]
        L = math.dist(a, c)
        m = (a + c) / 2
        cerca = max(cx0 - m[0], m[0] - cx1, cz0 - m[1], m[1] - cz1) < CERCA
        k = 2 if cerca else 1
        for j in range(k):
            r = b.azar('rigola', q['id'], i, j)
            g = .0025 / L if cerca else 0.0
            s0, s1 = j / k + g, (j + 1) / k - g
            banda, tono, asi = r.randrange(6) / 3.0, r.gauss(.93, .06), r.gauss(0, .0012) if cerca else 0.0
            for h in rejas:                                # la pieza se corta contra la reja
                a0, a1 = (h - .305 - u) / L, (h + .305 - u) / L
                if a0 < s1 and a1 > s0:
                    s0, s1 = (s0, a0) if a0 - s0 > s1 - a1 else (a1, s1)
            if (s1 - s0) * L < .03:
                continue
            e = len(pts)
            for s in (s0, s1):
                p, nn = a + (c - a) * s, dentro_[i] + (dentro_[i + 1] - dentro_[i]) * s
                for w, tv in ((-.004, .02), (-W * .5, .16), (-W + .003, .30)):
                    x, z = p + nn * w
                    pts.append((x, asi, z))
                    uv.append((u + L * s, banda + tv))
                    so = tono * (.78 if tv < .1 else 1.0)
                    col.append((so, so * .98, so * .95, 0.0))
            tris += [(e, e + 3, e + 4), (e, e + 4, e + 1), (e + 1, e + 4, e + 5), (e + 1, e + 5, e + 2)]
        u += L
    P = np.array(pts)
    P[:, 1] += D.calzada(P[:, 0], P[:, 2], False) + .001
    _pinta(B, 'mp_bordillo', P, _orienta(P, tris), uv, col, 'lm', False)


# ------------------------------------------------------------------------------------------------ juntas, marcas y piezas de la calzada
def _tira(ctx, P, ancho, alza, paso, cortes=(0.0, 1.0), azar_=None):
    """Tira pegada al suelo a lo largo de P. ancho: número o función del índice. Devuelve pts, tris, s y w de cada vértice."""
    P = np.array(P, float)
    S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))))
    m = max(1, int(round(S[-1] / paso)))
    q = np.linspace(0, S[-1], m + 1)
    C = np.stack([np.interp(q, S, P[:, 0]), np.interp(q, S, P[:, 1])], 1)
    d = np.gradient(C, axis=0) if m > 1 else np.repeat(C[1:] - C[:1], 2, 0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    nn = np.stack([d[:, 1], -d[:, 0]], 1)
    an = np.array([ancho(i) for i in range(m + 1)]) if callable(ancho) else np.full(m + 1, float(ancho))
    X = np.concatenate([C + nn * ((c - .5) * an)[:, None] for c in cortes])
    y = ctx.cota(X[:, 0], X[:, 1]) + alza
    K = len(cortes)
    T = []
    for k in range(K - 1):
        for i in range(m):
            v0, v1 = k * (m + 1) + i, (k + 1) * (m + 1) + i
            T += [(v0, v0 + 1, v1 + 1), (v0, v1 + 1, v1)]
    pts = np.stack([X[:, 0], y, X[:, 1]], 1)
    return pts, _orienta(pts[:, [0, 2]], T), np.tile(q, K), np.repeat([c for c in cortes], m + 1) * np.tile(an, K)


def _juntas(B, ctx, T):
    """Cordón de betún que sella el corte entre los dos asfaltos y alrededor de las zanjas: irregular, a ratos levantado."""
    x0, z0, x1, z1 = ctx.ficha.detalle
    dentro = lambda p, m=1.0: x0 - m < p[0] < x1 + m and z0 - m < p[1] < z1 + m  # noqa: E731
    lineas = []
    J = T['junta'] + T['junta'][:1]
    act = []
    for p in J:
        if dentro(p) and D.capa_en(p[0], p[1])[0] in (T['orden']['anillo_dentro'], T['orden']['calzada']):
            act.append(p)
        elif len(act) > 1:
            lineas.append(act)
            act = []
        else:
            act = []
    if len(act) > 1:
        lineas.append(act)
    lineas += [Q + Q[:1] for Q in T['zanjas'] if dentro(Q[0])]
    for i, P in enumerate(lineas):
        g = np.random.default_rng(90 + i)
        S = sum(math.dist(p, q) for p, q in zip(P, P[1:]))
        m = int(round(S / .22)) + 2
        an = .030 + .016 * np.convolve(g.normal(0, 1, m + 6), np.ones(4) / 2, 'same')[:m]
        falta = np.convolve(g.random(m + 6), np.ones(6) / 6, 'same')[:m] < .37
        an = np.where(falta, .004, np.clip(an, .010, .065))
        pts, tris, s, w = _tira(ctx, P, lambda k: an[min(k, m - 1)], .0012, .22, (0.0, .28, .72, 1.0))
        K = len(pts) // 4
        pts[K:3 * K, 1] += .0022
        c = np.tile(BETUN, (len(pts), 1))
        _pinta(B, 'mp_asfalto_parche', pts, tris, _uv(pts[:, 0], pts[:, 2]), c, 'vc', True)


def _raya(B, ctx, P, ancho, queda=.6, color=(1.0, 1.0, .98), paso=.35, semilla=0):
    n = 2 if ancho > .3 else 1
    x0, z0, x1, z1 = ctx.ficha.detalle
    if not (x0 - 1 < P[0][0] < x1 + 1 and z0 - 1 < P[0][1] < z1 + 1):
        n, paso = 1, 1.1
    pts, tris, s, w = _tira(ctx, P, ancho, .0036, paso, [i / n for i in range(n + 1)])
    m = pts[tris].mean(1)
    for q in ctx.redondos:                                 # las tapas se cambiaron después de pintar
        tris = tris[~D._dentro(q, m[:, 0], m[:, 2])]
        m = pts[tris].mean(1)
    if not len(tris):
        return
    x, z = pts[:, 0], pts[:, 2]
    a = queda + .22 * D.ruido(x, z, 1.3, 71) + .12 * D.ruido(x, z, .4, 72)
    R = np.hypot(x - D.ANILLO[0], z - D.ANILLO[1])
    for r in (37.2, 38.9, 41.4, 43.1):                     # por donde pisan las ruedas queda menos
        a = a - .22 * np.exp(-((R - r) / .32) ** 2)
    k = (semilla * .37) % 2.0
    _pinta(B, 'mp_pintura', pts, tris, np.stack([s + semilla * .61, w + k], 1), np.column_stack([np.tile(color, (len(x), 1)), np.clip(a, .04, 1)]), 'vc', True)


def _poligono(B, ctx, Q, queda=.6, color=(1.0, 1.0, .98)):
    """Figura pintada (flecha, triángulo de ceda): polígono en planta."""
    pts, tris = b.triangula([Q if b.area(Q) > 0 else Q[::-1]])
    P = np.array(pts)
    y = ctx.cota(P[:, 0], P[:, 1]) + .0042
    p3 = np.stack([P[:, 0], y, P[:, 1]], 1)
    a = np.clip(queda + .25 * D.ruido(P[:, 0], P[:, 1], .8, 73), .05, 1)
    _pinta(B, 'mp_pintura', p3, _orienta(P, tris), _uv(P[:, 0], P[:, 1]), np.column_stack([np.tile(color, (len(P), 1)), a]), 'vc', True)


def _marcas(B, ctx, T):
    en = lambda c, d, s, w: (c[0] + d[0] * s - d[1] * w, c[1] + d[1] * s + d[0] * w)  # noqa: E731
    k = 0
    # pasos de peatones
    for c, d, n, per, an, L, q in T['cebras']:
        for i in range(n):
            o = (c[0] + d[0] * per * i, c[1] + d[1] * per * i)
            _raya(B, ctx, [en(o, d, an / 2, 0), en(o, d, an / 2, L)], an, q, semilla=k)
            k += 1
    for P, an, q in T['rayas']:
        _raya(B, ctx, P, an, q, semilla=k)
        k += 1
    for (c, d, L, q) in T['flechas']:                      # flecha de frente, alargada como las de calzada
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n)
        _poligono(B, ctx, [en(c, d, s * L, w) for s, w in ((0, -.075), (.60, -.075), (.60, -.30), (1.0, 0), (.60, .30), (.60, .075), (0, .075))], q)
    for (c, d, an, L, q) in T['triangulos']:
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n)
        _poligono(B, ctx, [en(c, d, 0, -an / 2), en(c, d, L, 0), en(c, d, 0, an / 2)], q)


def _registro(B, ctx, x, z, r, giro=0.0):
    """Tapa redonda de fundición con su cerco y resaltes; sin letras ni escudos."""
    N, pts, tris, col = 28, [], [], []

    def anillo(R, h, c):
        i0 = len(pts)
        for i in range(N):
            a = 2 * math.pi * i / N + giro
            pts.append([x + R * math.cos(a), h, z + R * math.sin(a)])
            col.append(c)
        return i0

    def une(i0, i1):
        for i in range(N):
            j = (i + 1) % N
            tris.extend([(i0 + i, i1 + i, i1 + j), (i0 + i, i1 + j, i0 + j)])
    H, S = (.085, .076, .068, 1), (.02, .018, .017, 1)
    i = [anillo(R, h, c) for R, h, c in ((r + .055, -.02, S), (r + .052, .004, H), (r + .008, .004, H), (r + .004, -.010, S), (r - .002, -.010, S), (r - .006, .001, H))]
    for p, q in zip(i, i[1:]):
        une(p, q)
    c0 = len(pts)
    pts.append([x, .001, z])
    col.append(H)
    tris += [(i[-1] + a, c0, i[-1] + (a + 1) % N) for a in range(N)]
    q, paso = [], .075                                     # taqueado
    m = int(r / paso) + 1
    ca, sa = math.cos(giro), math.sin(giro)
    for a in range(-m, m + 1):
        for c in range(-m, m + 1):
            u, v = a * paso, c * paso
            if math.hypot(u, v) > r - .045 or (a + c) % 2:
                continue
            for du, dv in ((-.021, -.009), (.021, -.009), (.021, .009), (-.021, .009)):
                if (a - c) % 4 == 0:
                    du, dv = dv, -du
                q.append((x + (u + du) * ca - (v + dv) * sa, z + (u + du) * sa + (v + dv) * ca))
    e = r + .075                                           # plano de la calzada alrededor: la tapa se inclina con ella
    c4 = np.asarray(ctx.cota(np.array([x + e, x - e, x, x]), np.array([z, z, z + e, z - e])), float)
    y0, gx, gz = float(c4.mean()), (c4[0] - c4[1]) / (2 * e), (c4[2] - c4[3]) / (2 * e)
    for i0 in range(0, len(q), 4):
        e = len(pts)
        cu = q[i0:i0 + 4]
        mx, mz = sum(p[0] for p in cu) / 4, sum(p[1] for p in cu) / 4
        for h, f, c in ((.001, 1.0, S), (.0045, .82, (.13, .118, .105, 1))):
            for p in cu:
                pts.append([mx + (p[0] - mx) * f, h, mz + (p[1] - mz) * f])
                col.append(c)
        for j in range(4):
            l_ = (j + 1) % 4
            tris += [(e + j, e + l_, e + 4 + l_), (e + j, e + 4 + l_, e + 4 + j)]
        tris += [(e + 4, e + 5, e + 6), (e + 4, e + 6, e + 7)]
    P = np.array(pts)
    P[:, 1] += y0 + gx * (P[:, 0] - x) + gz * (P[:, 2] - z)
    T_ = _hacia_fuera(P, tris, (x, y0 - .5, z))
    _pinta(B, 'mp_metal_pintado', P, T_, _uv(P[:, 0], P[:, 2]), col, 'vc', False)
    if ctx.ficha.trazado:                                  # la tapa se pisa: sin esto queda un pozo de 76 cm por el que cabe un jugador
        R = r + .10
        C = [(x + R * math.cos(k * math.pi / 5), y0 + gx * R * math.cos(k * math.pi / 5) + gz * R * math.sin(k * math.pi / 5) - .004, z + R * math.sin(k * math.pi / 5)) for k in range(10)]
        b.col_tris(B, C, [(0, k + 1, k) for k in range(1, 9)], 'metal')


def _hacia_fuera(P, tris, c):
    T = np.array(tris, int)
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    m = P[T].mean(1) - np.array(c)
    k = (n * m).sum(1) < 0
    T[k] = T[k][:, ::-1]
    return T


def _arqueta(B, ctx, x, z, lx, lz, giro):
    """Tapa cuadrada de acera: cerco de hierro y losa rehundida con taqueado."""
    ca, sa = math.cos(giro), math.sin(giro)
    p = lambda u, v, h: (x + u * ca - v * sa, h, z + u * sa + v * ca)  # noqa: E731
    y0 = float(np.mean([ctx.cota(*p(u, v, 0)[::2]) for u, v in ((lx / 2, 0), (-lx / 2, 0), (0, lz / 2), (0, -lz / 2))]))
    pts, tris, col = [], [], []

    def losa(u0, v0, u1, v1, h0, h1, c, bisel=.0):
        e = len(pts)
        for h, f in ((h0, 0.0), (h1, bisel)):
            pts.extend([p(u0 + f, v0 + f, y0 + h), p(u1 - f, v0 + f, y0 + h), p(u1 - f, v1 - f, y0 + h), p(u0 + f, v1 - f, y0 + h)])
            col.extend([c] * 4)
        for j in range(4):
            l_ = (j + 1) % 4
            tris.extend([(e + j, e + l_, e + 4 + l_), (e + j, e + 4 + l_, e + 4 + j)])
        tris.extend([(e + 4, e + 5, e + 6), (e + 4, e + 6, e + 7)])
    H, a, c = (.10, .09, .08, 1), lx / 2, lz / 2
    for u0, v0, u1, v1 in ((-a, -c, a, -c + .03), (-a, c - .03, a, c), (-a, -c + .03, -a + .03, c - .03), (a - .03, -c + .03, a, c - .03)):
        losa(u0, v0, u1, v1, -.03, .004, H, .003)
    losa(-a + .034, -c + .034, a - .034, c - .034, -.02, .001, (.075, .068, .062, 1), .004)
    n = int((lx - .10) / .07)
    for i in range(n):
        for j in range(int((lz - .10) / .07)):
            u, v = -a + .075 + i * .07, -c + .075 + j * .07
            d = (.022, .008) if (i + j) % 2 else (.008, .022)
            losa(u - d[0], v - d[1], u + d[0], v + d[1], .001, .0045, (.13, .118, .105, 1), .003)
    P = np.array(pts)
    _pinta(B, 'mp_metal_pintado', P, _hacia_fuera(P, tris, (x, y0 - .6, z)), _uv(P[:, 0], P[:, 2]), col, 'vc', False)


def _sumidero(B, ctx, ang):
    """Reja de fundición en la rigola, sobre su foso oscuro. El hueco del suelo lo abre T['huecos']."""
    c = D.polar(ang, D.ANILLO[3] - .155)
    d = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
    e = (d[1], -d[0])                                        # hacia fuera del anillo
    y0 = float(D.calzada(np.array([c[0]]), np.array([c[1]]), False)[0])
    p = lambda s, w, h: (c[0] + d[0] * s + e[0] * w, y0 + h, c[1] + d[1] * s + e[1] * w)  # noqa: E731
    pts, tris, col = [], [], []

    def barra(s0, w0, s1, w1, h0, h1, k):
        i = len(pts)
        pts.extend([p(s0, w0, h0), p(s1, w0, h0), p(s1, w1, h0), p(s0, w1, h0), p(s0, w0, h1), p(s1, w0, h1), p(s1, w1, h1), p(s0, w1, h1)])
        col.extend([(.05, .045, .04, 1)] * 4 + [k] * 4)
        for j in range(4):
            l_ = (j + 1) % 4
            tris.extend([(i + j, i + l_, i + 4 + l_), (i + j, i + 4 + l_, i + 4 + j)])
        tris.extend([(i + 4, i + 5, i + 6), (i + 4, i + 6, i + 7)])
    H = (.095, .086, .077, 1)
    for s0, w0, s1, w1 in ((-.30, -.145, .30, -.115), (-.30, .115, .30, .145), (-.30, -.115, -.27, .115), (.27, -.115, .30, .115)):
        barra(s0, w0, s1, w1, -.05, -.004, H)
    for i in range(11):
        s = -.27 + .54 * (i + .5) / 11
        barra(s - .011, -.115, s + .011, .115, -.045, -.007, H)
    P = np.array(pts)
    T_ = np.array(tris)
    for i0 in range(0, len(pts), 8):                       # cada barra, hacia fuera de su propio centro
        m = (T_[:, 0] >= i0) & (T_[:, 0] < i0 + 8)
        T_[m] = _hacia_fuera(P, T_[m], P[i0:i0 + 8].mean(0))
    _pinta(B, 'mp_metal_pintado', P, T_, _uv(P[:, 0], P[:, 2]), col, 'vc', False)
    foso = np.array([p(s, w, h) for h in (-.012, -.32) for s, w in ((-.30, -.145), (.30, -.145), (.30, .145), (-.30, .145))])
    F = [t for j in range(4) for t in ((j, (j + 1) % 4, 4 + (j + 1) % 4), (j, 4 + (j + 1) % 4, 4 + j))] + [(4, 5, 6), (4, 6, 7)]
    F = _hacia_fuera(foso, F, foso.mean(0))[:, ::-1]
    _pinta(B, 'mp_hormigon', foso, F, [(q[0] + q[1], q[2] + q[1]) for q in foso], [(.30, .28, .26, 1)] * 4 + [(.07, .065, .06, 1)] * 4, 'vc', False)


# ------------------------------------------------------------------------------------------------ tierra que muerde el pavimento
def _lengua(B, ctx, mat, P, dentro, fuera, alza, semilla, paso=.10, tinte=(1, 1, 1)):
    """Manto de `mat` que nace en la línea P (a su izquierda, ya en su terreno) y se mete en el suelo de al lado hasta un borde comido por
    el ruido. La malla se ajusta a ese borde: sube del terreno propio, hace lomo y muere a ras del pavimento."""
    P = np.array(_remuestrea(P, paso))
    x0, z0, x1, z1 = ctx.ficha.detalle
    d = np.gradient(P, axis=0)
    d /= np.hypot(*d.T)[:, None]
    nn = np.stack([d[:, 1], -d[:, 0]], 1)
    m = len(P)
    rd = D.ruido(*P.T, 1.7, semilla) * .50 + D.ruido(*P.T, .55, semilla + 1) * .30 + D.ruido(*P.T, .21, semilla + 2) * .20
    borde = fuera * np.clip(.42 + .75 * rd, .04, 1.0)
    X, h = [], []
    for f, a in ((0, -.006), (.38, .55), (.72, 1.0), (.92, .45), (1.0, -.0012)):
        w = -dentro + (borde + dentro) * f
        X.append(P - nn * w[:, None])
        h.append(np.full(m, a) if a < 0 else alza * a * (.75 + .5 * D.ruido(*X[-1].T, .4, semilla + 3)))
    K = len(X)
    X, h = np.concatenate(X), np.concatenate(h)
    x, z = X.T
    y = ctx.cota(x, z) + h
    T = [t for k in range(K - 1) for i in range(m - 1) for v0, v1 in ((k * m + i, (k + 1) * m + i),) for t in ((v0, v0 + 1, v1 + 1), (v0, v1 + 1, v1))]
    T = _orienta(X, T)
    c = X[T].mean(1)
    lejos = np.maximum.reduce([x0 - c[:, 0], c[:, 0] - x1, z0 - c[:, 1], c[:, 1] - z1])
    T = T[lejos < CERCA]
    for q in ctx.zonas_suelo:                              # ni encima de lo que ponen los demás
        if len(T):
            T = T[~D._dentro(q['anillo'], *X[T].mean(1).T)]
    if not len(T):
        return
    us, r = np.unique(T, return_inverse=True)
    pts = np.stack([x, y, z], 1)
    v = _mancha('isla', mat, x, z)[:, None] * np.array(tinte) * np.array(D.TINTES.get(mat, (1, 1, 1)))
    _pinta(B, mat, pts[us], r.reshape(-1, 3), _uv(x[us], z[us]), np.column_stack([v[us], np.ones(len(us))]), 'lm', True, _normales(pts, T)[us])


def _piedras(B, ctx, sitios, clave, r0=.006, r1=.022, tintes=((.75, .66, .52), (.55, .52, .48), (.85, .78, .66)), mat='mp_piedra'):
    """Guijarros sueltos (8 caras), medio hundidos."""
    g = b.azar('piedras', clave)
    pts, tris, col = [], [], []
    xs = np.array([s[0] for s in sitios])
    zs = np.array([s[1] for s in sitios])
    ys = ctx.cota(xs, zs)
    for x, y, z in zip(xs, ys, zs):
        r = r0 + (r1 - r0) * g.random() ** 2.6
        a0, k = g.random() * 6.28, g.uniform(.45, .8)
        e = len(pts)
        for i in range(5):
            a = a0 + i * 1.2566 + g.uniform(-.25, .25)
            q = r * g.uniform(.75, 1.2)
            pts.append((x + q * math.cos(a), y + r * .10, z + q * math.sin(a)))
        a = g.random() * 6.28
        pts.append((x + r * .25 * math.cos(a), y + r * k, z + r * .25 * math.sin(a)))
        t = g.choice(tintes)
        v = g.uniform(.75, 1.15)
        col += [(t[0] * v * .8, t[1] * v * .8, t[2] * v * .8, 1)] * 5 + [(t[0] * v, t[1] * v, t[2] * v, 1)]
        tris += [(e + i, e + 5, e + (i + 1) % 5) for i in range(5)]
    P = np.array(pts)
    _pinta(B, mat, P, _orienta(P, tris), _uv(P[:, 0], P[:, 2]) * 3, col, 'vc', False)


def _alcorques(B, ctx, T):
    """Marco del alcorque: cuatro piezas de bordillo a ras, una que otra levantada por las raíces."""
    for i, q in enumerate(T['alcorques']):
        g = b.azar('alcorque', i)
        lejos = ctx.ficha.detalle != ctx.ficha.caja and _fuera_de(ctx.ficha.detalle, *q['p']) > CERCA
        ca, sa = math.cos(q['giro']), math.sin(q['giro'])
        h = q['lado'] / 2
        for j in range(4):
            a = q['giro'] + j * math.pi / 2
            u, w = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
            L0, L1 = -h - .055, h - .055 - .004                # se traban en molinillo
            y = lambda s, d: float(ctx.cota(q['p'][0] + u[0] * s + w[0] * d, q['p'][1] + u[1] * s + w[1] * d))  # noqa: E731
            ya, yc = g.uniform(.002, .007), g.uniform(.002, .010)
            sec = [(h - .035, -.09, .0), (h - .031, -.006, .13), (h - .025, .0, .15), (h + .050, .0, .28), (h + .055, -.006, .30), (h + .057, -.05, .32)]
            pts, uv, col = [], [], []
            ban, to = g.randrange(6) / 3, g.uniform(.85, 1.05)
            if lejos:
                sec = [sec[0], sec[2], sec[3], sec[5]]
            pasos = (0.0, 1.0) if lejos else (0.0, .25, .5, .75, 1.0)
            for f in pasos:
                s = L0 + (L1 - L0) * f
                yy = y(s, h + .10) + ya + (yc - ya) * f
                for d, v, tv in sec:
                    pts.append((q['p'][0] + u[0] * s + w[0] * d, yy + v, q['p'][1] + u[1] * s + w[1] * d))
                    uv.append((s + i * 1.7, ban + tv))
                    col.append((to, to * .98, to * .95, 0.0))
            n = len(sec)
            tris = [t for e in range(len(pasos) - 1) for k in range(e * n, e * n + n - 1) for t in ((k, k + n, k + n + 1), (k, k + n + 1, k + 1))]
            P = np.array(pts)
            m = P.mean(0) - np.array([0, .3, 0])
            _pinta(B, 'mp_bordillo', P, _hacia_fuera(P, tris, m), uv, col, 'vc', False)
        if q['arbol'][0].startswith('mp_pino') and not lejos:
            _losas(B, ctx, T, q, i)


def _losas(B, ctx, T, q, i):
    """Losas levantadas por las raíces alrededor de un pino, solo donde el pavimento es de losa."""
    import importlib.util
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'blender', 'env', 'costa_pinos.py')
    try:
        sp = importlib.util.spec_from_file_location('costa_pinos', ruta)
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        losas = m.losas_levantadas(ctx.cota, *q['p'], lado=q['lado'], giro=q['giro'], marco=.062, semilla=i)
    except Exception as e:
        print('[terreno] sin losas levantadas:', e)
        return
    g = b.azar('losas', i)
    for pts, tris, uvs, nor in losas:
        c = np.mean(pts, 0)
        k = int(D.capa_en(np.array([c[0]]), np.array([c[2]]))[0])
        if k < len(T['capas']) and T['capas'][k]['mat'] == 'mp_losa':
            t = g.uniform(.88, 1.04)
            b.malla(B, 'mp_losa', pts, tris, uvs, tinte=(t, t * .985, t * .96, 1), modo='vc', normales=nor)


# ------------------------------------------------------------------------------------------------
def _desgaste(B, ctx, T):
    """Suciedad con motivo, para el mapa de desgaste: lo que arrastra el agua a la cuneta, lo que gotean los coches, lo que se pisa."""
    from . import juego
    g = b.azar('desgaste')
    x0, z0, x1, z1 = ctx.ficha.caja
    cerca = lambda x, z, m=6.0: x0 - m < x < x1 + m and z0 - m < z < z1 + m  # noqa: E731
    y = lambda x, z: float(D.altura(x, z))  # noqa: E731
    s = lambda: g.randrange(1 << 20)  # noqa: E731
    F = B.wear.append

    def banda(P, w, k, ch='R'):
        ini = P[0]
        for i, p in enumerate(P[1:], 1):
            if math.dist(ini, p) < 1.6 and i < len(P) - 1:
                continue
            m = ((ini[0] + p[0]) / 2, (ini[1] + p[1]) / 2)
            if cerca(*m) and math.dist(ini, p) > .05:
                F(dict(t='band', a=tuple(map(float, ini)), b=tuple(map(float, p)), y=y(*m), w=w * g.uniform(.8, 1.25), ch=ch, k=k * g.uniform(.75, 1.1), s=s()))
            ini = p
    for q in T['bordillos']:                               # cuneta: tierra fina y hojas deshechas
        P = [tuple(p) for p in q['linea']]
        banda(P + P[:1] if q['cerrado'] else P, .55 if q['rigola'] else .38, .72 if q['rigola'] else .55)
    if T['junta'] is not None and len(T['junta']) > 1:
        banda([tuple(p) for p in T['junta']], .22, .45)
    for a in T['alcorques']:
        x, z = a['p']
        if cerca(x, z):
            F(dict(t='dirt', p=(x, z), y=y(x + a['lado'] * .8, z), r=(a['lado'] * 1.15, a['lado'] * 1.0), yaw=a['giro'], k=.55, s=s()))
    for _, _, x, z, d in juego.COCHES:                     # aceite bajo el motor y goteo del aire acondicionado
        if cerca(x, z):
            n = math.hypot(*d)
            mx, mz = x + d[0] / n * 1.25, z + d[1] / n * 1.25
            F(dict(t='dirt', p=(mx, mz), y=y(mx, mz), r=(.75, .60), yaw=g.uniform(0, 3), k=.85, s=s()))
            F(dict(t='wet', p=(mx + .25, mz + .15), y=y(mx, mz), r=(.20, .16), yaw=0.0, k=.42, s=s()))
    for x, z in juego.CONTENEDORES:
        F(dict(t='dirt', p=(x, z), y=y(x, z), r=(1.3, 1.2), yaw=0.0, k=.9, s=s()))
        F(dict(t='wet', p=(x + .7, z + .3), y=y(x, z), r=(.55, .22), yaw=.3, k=.50, s=s()))
    for a in T['sumideros']:
        x, z = D.polar(a, D.ANILLO[3] - .45)
        F(dict(t='dirt', p=(x, z), y=y(x, z), r=(1.0, .55), yaw=-math.radians(a), k=.7, s=s()))
    for bx, bz, r_, _ in T['baches']:
        F(dict(t='dirt', p=(bx, bz), y=y(bx, bz), r=(r_ * 1.5, r_ * 1.3), yaw=0.0, k=.6, s=s()))


def construir(B, ctx):
    T = D.trazado()
    if T is not None:
        _desgaste(B, ctx, T)
    if T is None or ctx.solo_desgaste:
        ctx.cota = D.altura
        if T is None:
            _rejilla(B, ctx)
        return
    T = dict(T)
    T['huecos'] = []
    for a in T['sumideros']:
        R0, R1, da = D.ANILLO[3] - .30, D.ANILLO[3] - .012, math.degrees(.30 / 45.35)
        T['huecos'].append([D.polar(a - da, R1), D.polar(a + da, R1), D.polar(a + da, R0), D.polar(a - da, R0)])
    T['redondos'] = [[(x + (r_ + .050) * math.cos(i * math.pi / 14), z + (r_ + .050) * math.sin(i * math.pi / 14)) for i in range(28)] for x, z, r_ in T['tapas']]
    T['huecos'] += T['redondos']
    if ctx.ficha.trazado:
        b.SUELOS.add('gravel')
        T['huecos'] += _casas(ctx)
    ctx.redondos = T['redondos']
    kerbs = _prepara_bordillos(ctx, T)
    for q in kerbs:
        if q['id'] == 'oeste':
            q['sumi'] = [D.polar(a, D.ANILLO[3]) for a in T['sumideros']]
    _suelo(B, ctx, T, kerbs)
    _bordillos(B, ctx, T, kerbs)
    _juntas(B, ctx, T)
    _marcas(B, ctx, T)
    for i, (x, z, r) in enumerate(T['tapas']):
        _registro(B, ctx, x, z, r, i * .7)
    for q in T['tapas_acera']:
        _arqueta(B, ctx, *q)
    for a in T['sumideros']:
        _sumidero(B, ctx, a)
    _alcorques(B, ctx, T)
    e = D.eje
    _lengua(B, ctx, 'mp_tierra', [e(-30, 15.25), e(-13.7, 15.25)], .30, .95, .020, 81)      # hasta el bordillo del camino de la Esfera
    _lengua(B, ctx, 'mp_tierra', [e(1.7, 15.25), e(8.6, 15.25)], .30, .80, .018, 84)
    _lengua(B, ctx, 'mp_cesped', [e(8.6, 15.25), e(34, 15.25)], .20, .35, .020, 87)
    _lengua(B, ctx, 'mp_tierra', [e(-29.4, 10.85), e(33, 10.85)][::-1], .12, .42, .012, 90, .16)
    ces = next(c['anillo'] for c in T['capas'] if c['id'] == 'cesped_no')
    _lengua(B, ctx, 'mp_cesped', ces[1:9][::-1], .30, 1.1, .022, 93, .12)
    # guijarros: por la tierra, en los baches y arrimados al bordillo de la isla
    g = b.azar('guijarros')
    s = []
    x0, z0, x1, z1 = ctx.ficha.detalle
    tierra = T['orden']['isla_no']
    cand = np.array([(g.uniform(x0, x1), g.uniform(z0, z1)) for _ in range(4200)])
    cand = cand[D.capa_en(*cand.T) == tierra]
    for q in ctx.zonas_suelo:
        cand = cand[~D._dentro(q['anillo'], *cand.T)]
    dens = .5 + .5 * D.ruido(cand[:, 0], cand[:, 1], 1.6, 95)
    cand = cand[np.array([g.random() for _ in cand]) < dens ** 2]
    if len(cand):
        _piedras(B, ctx, cand.tolist(), 'tierra')
    s = [(bx + r * 1.25 * g.gauss(0, .55), bz + r * 1.25 * g.gauss(0, .55)) for bx, bz, r, _ in T['baches'] for _ in range(34)]
    _piedras(B, ctx, s, 'baches', .004, .015, ((.75, .73, .70), (1.0, .96, .90), (.50, .50, .50)), 'mp_hormigon')
    s = [D.polar(g.uniform(-50, 12), 35.4 + abs(g.gauss(0, .10)) + .02) for _ in range(150)]
    _piedras(B, ctx, s, 'cuneta', .003, .011, ((.9, .85, .75), (1.0, .95, .85), (.6, .58, .55)), 'mp_hormigon')
    n = {}
    for (m, modo, _), q in B.buckets.items():
        n[m + '.' + modo] = n.get(m + '.' + modo, 0) + sum(len(p) - 2 for p in q.polys)
    print('[terreno] triángulos:', ', '.join(f'{k} {v}' for k, v in sorted(n.items(), key=lambda t: -t[1])))


def _casas(ctx):
    """Huellas del Catastro sin suelo debajo: nadie las pisa y gastarían mapa de luz. Las que ya tienen la zona de otro módulo encima no hacen
    falta. Lejos de la caja se dejan: allí no se nota y las casas se dibujan a bulto."""
    zonas = [z['anillo'] for z in ctx.zonas_suelo]
    out = []
    for p in D.catastro()['partes']:
        r = b.limpia([tuple(q) for q in p['anillos'][0]], .05)
        if len(r) < 3 or abs(b.area(r)) < 6 or not p['alto'] or p['alto'][1] < 1.8:
            continue
        c = np.mean(r, 0)
        if _fuera_de(ctx.ficha.caja, *c) > 12 or any(D._dentro(z, np.array([c[0]]), np.array([c[1]]))[0] for z in zonas):
            continue
        out.append(r)
    return out


def _rejilla(B, ctx):
    x0, z0, x1, z1 = ctx.ficha.caja
    X, Z = np.meshgrid(np.arange(x0 - 60, x1 + 60.1, 2.0), np.arange(z0 - 60, z1 + 60.1, 2.0))
    Y, w = ctx.suelo(X, Z), X.shape[1]
    P = np.stack([X, Y, Z], -1).reshape(-1, 3).tolist()
    T = [(r * w + c, r * w + w + c, r * w + w + c + 1, r * w + c + 1) for r in range(X.shape[0] - 1) for c in range(w - 1)]
    b.malla(B, 'mp_asfalto_viejo', P, T, [(p[0], -p[2]) for p in P], suave=True)
