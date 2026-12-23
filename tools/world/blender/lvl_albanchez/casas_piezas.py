"""Piezas de fachada de las casas de Albanchez: paños con huecos de canto romo, carpintería, rejas, balcones, puertas,
aleros de teja pieza a pieza, bajantes, cables y contadores.

Todas dibujan en el marco de un muro: `fr` (lvl.geo.Frame) con u hacia la derecha visto desde fuera, v hacia arriba y w hacia
fuera. Los colores son tintes lineales RGBA. `C` es el punto que fija la celda de 48 m: todo lo de una fachada cae en la misma.
"""
import json
import math
import os

import numpy as np

from lvl import geo

from . import base as b

T_TEJA = 0.235                      # paso de las calles de teja y
T_HILADA = 0.3525                   # vuelo visto de cada hilada: los de la textura alb_teja (12 × 8 en 2,82 m)
NEGRO = (0.030, 0.030, 0.032, 1.0)  # hierro de rejas y barandillas
MARMOL = (0.62, 0.61, 0.58, 1.0)


def _norm(v):
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def quads(B, mat, P, UV, hacia, color=(1, 1, 1, 1), modo='vc', N=None, celda=None):
    """Cuadriláteros sueltos en bloque. P (n, 4, 3), UV (n, 4, 2) o None (metros aproximados), hacia (n, 3) o (3,): por dónde se ven
    (los que salen al revés se giran). N (n, 4, 3): normales por esquina, opcionales. color: RGBA, (n, 4) o, por esquina, (n, 4, 4)."""
    P = np.asarray(P, float).reshape(-1, 4, 3)
    n = len(P)
    if not n:
        return
    if UV is None:
        a, c = np.linalg.norm(P[:, 1] - P[:, 0], axis=1), np.linalg.norm(P[:, 3] - P[:, 0], axis=1)
        z = np.zeros(n)
        UV = np.stack([np.stack([z, z], 1), np.stack([a, z], 1), np.stack([a, c], 1), np.stack([z, c], 1)], 1)
    UV = np.asarray(UV, float).reshape(-1, 4, 2)
    g = np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1])
    mal = (g * np.broadcast_to(np.asarray(hacia, float), (n, 3))).sum(1) < 0
    if mal.any():
        P, UV = P.copy(), UV.copy()
        P[mal], UV[mal] = P[mal][:, ::-1], UV[mal][:, ::-1]
        g = np.where(mal[:, None], -g, g)
        if N is not None:
            N = np.array(N, float)
            N[mal] = N[mal][:, ::-1]
    if celda is None:
        c = P.reshape(-1, 3).mean(0)
        celda = geo.cell_of(c[0], c[2])
    k = B.bucket(mat, modo, celda)
    if N is not None and k.nrm is None:
        k.nrm = []
        for q in k.polys:
            k.nrm.extend(geo.poly_normal([tuple(k.verts[i * 3:i * 3 + 3]) for i in q]) * len(q))
    if k.nrm is not None:
        M = np.repeat(_norm(g)[:, None], 4, 1) if N is None else np.asarray(N, float).reshape(-1, 4, 3)
        k.nrm.extend(M.ravel().tolist())
    b0 = len(k.verts) // 3
    k.verts.extend(P.ravel().tolist())
    k.polys.extend([(b0 + i, b0 + i + 1, b0 + i + 2, b0 + i + 3) for i in range(0, 4 * n, 4)])
    k.uv.extend(UV.ravel().tolist())
    col = np.asarray(color, float)
    if col.ndim == 1:
        if len(col) == 3:
            col = np.r_[col, 1.0]
        k.col.extend(col.tolist() * (4 * n))
    else:
        k.col.extend((np.where(mal[:, None, None], col[:, ::-1], col) if col.ndim == 3 else np.repeat(col[:, None], 4, 1)).ravel().tolist())
    k.smooth.extend([N is not None] * n)
    k.npoly += n
    B.tri_count += 2 * n


def caja(B, mat, fr, u0, u1, v0, v1, w0, w1, color, caras='frltb', modo='vc', celda=None):
    """Caja en el marco del muro; caras: f frente, r derecha, l izquierda, t arriba, b abajo, k detrás."""
    p = lambda u, v, w: fr.p(u, v, w)  # noqa: E731
    U, V, W = fr.U, fr.V, fr.W
    m = lambda s: (-s[0], -s[1], -s[2])  # noqa: E731
    todo = {
        'f': ([p(u0, v0, w1), p(u1, v0, w1), p(u1, v1, w1), p(u0, v1, w1)], W, (u0, u1, v0, v1)),
        'k': ([p(u1, v0, w0), p(u0, v0, w0), p(u0, v1, w0), p(u1, v1, w0)], m(W), (u0, u1, v0, v1)),
        'r': ([p(u1, v0, w1), p(u1, v0, w0), p(u1, v1, w0), p(u1, v1, w1)], U, (w0, w1, v0, v1)),
        'l': ([p(u0, v0, w0), p(u0, v0, w1), p(u0, v1, w1), p(u0, v1, w0)], m(U), (w0, w1, v0, v1)),
        't': ([p(u0, v1, w1), p(u1, v1, w1), p(u1, v1, w0), p(u0, v1, w0)], V, (u0, u1, w0, w1)),
        'b': ([p(u0, v0, w0), p(u1, v0, w0), p(u1, v0, w1), p(u0, v0, w1)], m(V), (u0, u1, w0, w1)),
    }
    P, H, T = [], [], []
    for k in caras:
        q, h, (a, c, d, e) = todo[k]
        P.append(q)
        H.append(h)
        T.append([(a, d), (c, d), (c, e), (a, e)])
    quads(B, mat, P, T, H, color, modo, celda=celda)


def tubo(B, mat, linea, radio, seg=5, color=NEGRO, modo='vc', celda=None):
    """Tubo por una polilínea 3D (cables, barrotes curvos, bajantes), con normales suaves."""
    L = np.asarray(linea, float)
    t = np.gradient(L, axis=0) if len(L) > 2 else np.repeat((L[1] - L[0])[None], 2, 0)
    t = _norm(t)
    e1 = np.cross(t, (0.0, 1.0, 0.0))
    flojo = np.linalg.norm(e1, axis=1) < 0.15
    e1[flojo] = np.cross(t[flojo], (1.0, 0.0, 0.0))
    for i in range(1, len(e1)):                       # sin giros bruscos
        q = e1[i - 1] - t[i] * (e1[i - 1] @ t[i])
        if np.linalg.norm(q) > 1e-3:
            e1[i] = q
    e1 = _norm(e1)
    e2 = np.cross(t, e1)
    a = np.arange(seg + 1) * 2 * math.pi / seg
    D = e1[:, None] * np.cos(a)[None, :, None] + e2[:, None] * np.sin(a)[None, :, None]
    P = L[:, None] + D * radio
    s = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))))
    q = lambda X: np.stack([X[:-1, :-1], X[:-1, 1:], X[1:, 1:], X[1:, :-1]], 2).reshape(-1, 4, X.shape[-1])  # noqa: E731
    uv = np.stack(np.broadcast_arrays(a[None] * radio, s[:, None]), -1)
    N = q(D)
    quads(B, mat, q(P), q(uv), N.mean(1), color, modo, N, celda)


# ------------------------------------------------------------------------------------------------ paños
def punto(fr, u, v, w=0.0):
    return fr.p(u, v, w)


def romo(o, c):
    """Hueco agrandado `c` por el contorno: el paño llega hasta ahí y el canto romo cubre lo que falta."""
    return b.Op(o.kind, o.u0 - c, o.v0 - (c if o.p.get('abajo', True) else 0.0), o.u1 + c, o.v1 + c)


def canto_hueco(B, mat, fr, o, c, tinte, celda, w0=0.0):
    """Canto redondeado de un hueco: cuatro bandas a 45° con normales suavizadas entre el paño y el derrame."""
    e = [(o.u0, o.v0), (o.u1, o.v0), (o.u1, o.v1), (o.u0, o.v1)]
    f = [(o.u0 - c, o.v0 - c), (o.u1 + c, o.v0 - c), (o.u1 + c, o.v1 + c), (o.u0 - c, o.v1 + c)]
    dn = [(0, 1), (-1, 0), (0, -1), (1, 0)]                       # hacia dentro del hueco
    W, U = np.array(fr.W), np.array(fr.U)
    P, T, N, H = [], [], [], []
    for i in range(4):
        if i == 0 and not o.p.get('abajo', True):
            continue
        j = (i + 1) % 4
        n = np.array(dn[i][0]) * U + np.array((0.0, dn[i][1], 0.0))
        P.append([fr.p(*f[i], w0), fr.p(*f[j], w0), fr.p(*e[j], w0 - c), fr.p(*e[i], w0 - c)])
        T.append([(fr.u0 + q[0], fr.O[1] + q[1]) for q in (f[i], f[j], e[j], e[i])])
        m = _norm(0.25 * W + n)
        N.append([W, W, m, m])
        H.append(W + n)
    quads(B, mat, P, T, H, tinte, 'vc', N, celda)


def derrame(B, mat, fr, o, fondo, tinte, celda, c=0.0, abajo=True, arriba=True, corte=None):
    """Jambas, dintel y fondo del hueco, desde el canto romo (−c) hasta −fondo. corte = (v, material, tinte, vuelo): por debajo de
    esa altura las jambas son del zócalo, que sobresale `vuelo`."""
    d, w = -fondo, -c
    T = lambda a, v: (a, fr.O[1] + v)  # noqa: E731
    U = np.array(fr.U)
    tramos = [(o.v0, o.v1, mat, tinte, w)]
    if corte and corte[0] > o.v0 + 0.03:
        k = min(corte[0], o.v1)
        tramos = [(o.v0, k, corte[1], corte[2], corte[3])] + ([(k, o.v1, mat, tinte, w)] if k < o.v1 - 0.02 else [])
    for v0, v1, m, t, w0 in tramos:
        quads(B, m, [[fr.p(o.u0, v0, w0), fr.p(o.u0, v0, d), fr.p(o.u0, v1, d), fr.p(o.u0, v1, w0)],
                     [fr.p(o.u1, v0, d), fr.p(o.u1, v0, w0), fr.p(o.u1, v1, w0), fr.p(o.u1, v1, d)]],
              [[T(w0, v0), T(d, v0), T(d, v1), T(w0, v1)], [T(d, v0), T(w0, v0), T(w0, v1), T(d, v1)]], [U, -U], t, 'vc', celda=celda)
    if arriba:
        quads(B, mat, [[fr.p(o.u0, o.v1, d), fr.p(o.u1, o.v1, d), fr.p(o.u1, o.v1, w), fr.p(o.u0, o.v1, w)]],
              [[(o.u0, d), (o.u1, d), (o.u1, w), (o.u0, w)]], (0, -1, 0), tinte, 'vc', celda=celda)
    if abajo:
        quads(B, mat, [[fr.p(o.u0, o.v0, w), fr.p(o.u1, o.v0, w), fr.p(o.u1, o.v0, d), fr.p(o.u0, o.v0, d)]],
              [[(o.u0, w), (o.u1, w), (o.u1, d), (o.u0, d)]], (0, 1, 0), tinte, 'vc', celda=celda)


def esquina_viva(B, mat, c, na, nb, y0, y1, r, tinte, rnd, celda, vuelo=0.0, bulto=0.012):
    """Canto de esquina redondeado e irregular: el lomo se mueve 1-2 cm cada metro, como el enlucido hecho a mano."""
    k = 1.0 + na[0] * nb[0] + na[1] * nb[1]
    if y1 - y0 < 0.05 or k < 0.05:
        return
    ox, oz = c[0] - r * (na[0] + nb[0]) / k, c[1] - r * (na[1] + nb[1]) / k
    t0, t1 = math.atan2(na[1], na[0]), math.atan2(nb[1], nb[0])
    d = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
    if d < 0:
        t0, d = t1, -d
    m = max(1, int((y1 - y0) / 1.3 + 0.5))
    ys = [y0 + (y1 - y0) * i / m for i in range(m + 1)]
    seg = 3
    a = [t0 + d * i / seg for i in range(seg + 1)]
    P = np.zeros((m + 1, seg + 1, 3))
    N = np.zeros_like(P)
    T = np.zeros((m + 1, seg + 1, 2))
    for i, y in enumerate(ys):
        e = rnd.uniform(-bulto, bulto * 0.5) if 0 < i < m else 0.0
        for j, t in enumerate(a):
            n = (math.cos(t), math.sin(t))
            R = r + vuelo + (e if 0 < j < seg else 0.0) * math.sin(math.pi * j / seg)
            P[i, j] = (ox + R * n[0], y, oz + R * n[1])
            N[i, j] = (n[0], 0.0, n[1])
            T[i, j] = (-r * d * j / seg, y)
    q = lambda X: np.stack([X[:-1, 1:], X[:-1, :-1], X[1:, :-1], X[1:, 1:]], 2).reshape(-1, 4, X.shape[-1])  # noqa: E731
    Q = q(N)
    quads(B, mat, q(P), q(T), Q.mean(1), tinte, 'vc', Q, celda)


# ------------------------------------------------------------------------------------------------ hierro
def cinta_plana(B, fr, pts, ancho, w, color=NEGRO, celda=None, grueso=0.0):
    """Pletina que sigue una curva en el plano del muro (volutas): pts [(u, v)], de frente; con grueso, también el canto."""
    q = np.asarray(pts, float)
    t = _norm(np.gradient(q, axis=0))
    n = np.stack([-t[:, 1], t[:, 0]], 1) * ancho / 2
    A, C = q + n, q - n
    O, U, V, W = (np.array(k) for k in (fr.O, fr.U, fr.V, fr.W))
    en = lambda s, ww: O + s[:, :1] * U + s[:, 1:] * V + ww * W  # noqa: E731
    P = np.stack([en(C, w)[:-1], en(C, w)[1:], en(A, w)[1:], en(A, w)[:-1]], 1)
    quads(B, 'iron', P, None, W, color, 'vc', celda=celda)
    if grueso:
        for S, s in ((A, 1), (C, -1)):
            P = np.stack([en(S, w)[:-1], en(S, w)[1:], en(S, w - grueso)[1:], en(S, w - grueso)[:-1]], 1)
            h = (n * s)[:-1]
            quads(B, 'iron', P, None, h[:, :1] * U + h[:, 1:] * V, color, 'vc', celda=celda)


def voluta(cu, cv, r, vueltas=1.35, giro=0.0, sentido=1, n=11):
    """Espiral de hierro: arranca fuera y se enrosca hacia el centro."""
    out = []
    for i in range(n):
        t = i / (n - 1)
        a = giro + sentido * 2 * math.pi * vueltas * t
        q = r * (1 - 0.78 * t)
        out.append((cu + q * math.cos(a), cv + q * math.sin(a)))
    return out


def ese(cu, cv, alto, r, sentido=1):
    """Doble voluta en S, vertical."""
    a = voluta(cu, cv + alto / 2 - r, r, 1.1, -math.pi / 2, sentido, 8)[::-1]
    c = voluta(cu, cv - alto / 2 + r, r, 1.1, math.pi / 2, sentido, 8)
    return a + c


def _barra(B, fr, u0, v0, u1, v1, w, g, color, celda, fondo=None):
    """Barra recta de sección g entre dos puntos del plano: dos caras en cuña con normales de media caña (se lee redonda)."""
    du, dv = u1 - u0, v1 - v0
    L = math.hypot(du, dv) or 1e-6
    nu, nv = -dv / L * g / 2, du / L * g / 2
    f = w - (fondo or g * 0.9)
    p = fr.p
    U, V, W = (np.array(k) for k in (fr.U, fr.V, fr.W))
    n = (nu * U + nv * V) * 2 / g
    quads(B, 'iron', [[p(u0, v0, w), p(u1, v1, w), p(u1 + nu, v1 + nv, f), p(u0 + nu, v0 + nv, f)], [p(u1, v1, w), p(u0, v0, w), p(u0 - nu, v0 - nv, f), p(u1 - nu, v1 - nv, f)]],
          None, [W + n, W - n], color, 'vc', [[W, W, n, n], [W, W, -n, -n]], celda)


def _dibujos():
    """Rejas y barandas medidas en las fotos: {'rejas': {id: [dibujo, …]}, 'balcones': …} (derived/estilo.json, «convenio_dibujo»)."""
    out = {'rejas': {}, 'balcones': {}}
    try:
        E = json.load(open(os.path.join(b.DERIVADOS, 'estilo.json'), encoding='utf-8'))['elementos']
        for k in out:
            for v in next(q for q in E[k].values() if isinstance(q, list) and q and isinstance(q[0], dict)):
                d = [q for a, q in v.items() if a.startswith('dibujo') and isinstance(q, dict) and q.get('trazos') and 'iglesia' not in a]
                if d:
                    out[k][v['id']] = d
    except (OSError, ValueError, KeyError, StopIteration, TypeError):
        pass
    return out


DIBUJOS = _dibujos()
SECCION = dict(m=0.021, b=0.013, g=0.016, f=0.009, p=0.024, p2=0.012, t=0.014, k=0.03)


def _afina(q, tol):
    """Douglas-Peucker en el plano."""
    q = np.asarray(q, float)
    if len(q) < 3:
        return q
    d = q[-1] - q[0]
    L = np.hypot(*d)
    e = np.abs(d[0] * (q[:, 1] - q[0, 1]) - d[1] * (q[:, 0] - q[0, 0])) / L if L > 1e-6 else np.hypot(*(q - q[0]).T)
    i = int(e.argmax())
    if e[i] < tol:
        return q[[0, -1]]
    return np.concatenate([_afina(q[:i + 1], tol)[:-1], _afina(q[i:], tol)])


def trazos(B, fr, dib, u0, u1, v0, v1, w, color, celda, tol=0.007, solo=None):
    """Dibuja un croquis de herrería estirado al rectángulo u0..u1 × v0..v1 (los adornos no cambian de tamaño más de lo que cambia el hueco)."""
    ku, kv = (u1 - u0) / float(dib['ancho']), (v1 - v0) / float(dib['alto'])
    T = lambda u, v: (u0 + u * ku, v0 + v * kv)  # noqa: E731
    for t in dib['trazos']:
        k = t[0]
        if solo and k not in solo:
            continue
        g = SECCION.get(t[-1], 0.013) if isinstance(t[-1], str) else 0.013
        if k == 'h':
            _barra(B, fr, *T(t[2], t[1]), *T(t[3], t[1]), w + (0.004 if g > 0.018 else 0), g, color, celda)
        elif k == 'v':
            _barra(B, fr, *T(t[1], t[2]), *T(t[1], t[3]), w, g, color, celda)
        elif k == 'l':
            _barra(B, fr, *T(*t[1:3]), *T(*t[3:5]), w + 0.003, g, color, celda)
        elif k == 'c':
            cinta_plana(B, fr, _afina([T(*q) for q in t[1]], tol), g, w + 0.005, color, celda)
        elif k in 'nj':
            (u, v), d, h = T(t[1], t[2]), float(t[3]), float(t[4]) * kv
            for a, c, e, f in ((v - h / 2, v, 0.25, 1.0), (v, v + h / 2, 1.0, 0.25)):          # rombo de cuatro caras
                e, f = e * d / 2, f * d / 2
                quads(B, 'iron', [[fr.p(u, a, w + e), fr.p(u + e, a, w - d * 0.3), fr.p(u + f, c, w - d * 0.3), fr.p(u, c, w + f)],
                                  [fr.p(u - e, a, w - d * 0.3), fr.p(u, a, w + e), fr.p(u, c, w + f), fr.p(u - f, c, w - d * 0.3)]], None,
                      [np.array(fr.W) + np.array(fr.U), np.array(fr.W) - np.array(fr.U)], color, 'vc', celda=celda)
        elif k in 'fk':
            (u, v), d = T(t[1], t[2]), float(t[3]) / 2
            quads(B, 'iron', [[fr.p(u - d, v, w), fr.p(u, v - d, w + 0.01), fr.p(u + d, v, w), fr.p(u, v + d, w + 0.01)]], None, fr.W, color, 'vc', celda=celda)


def _mas_parecido(ds, W, H):
    return min(ds, key=lambda d: abs(math.log(max(0.1, W) / float(d['ancho']))) + abs(math.log(max(0.1, H) / float(d['alto']))))


def reja(B, fr, o, tipo, rnd, celda, color=NEGRO, vuelo=0.11):
    """Rejas del pueblo (fotos 025, 026, 028, 032, 036, 045, 047 y L2-002). Vuelan `vuelo` y se agarran al muro en cuatro puntos."""
    m = 0.07 if tipo != 'dentro' else 0.0
    u0, u1, v0, v1 = o.u0 - m, o.u1 + m, o.v0 - m, o.v1 + m
    w, W, H = vuelo, u1 - u0, v1 - v0
    if tipo in DIBUJOS['rejas']:                                          # medida en una foto: su dibujo exacto
        q = _mas_parecido(DIBUJOS['rejas'][tipo], W, H)
        w = {'panza': 0.20, 'vertical_volada': 0.16, 'recta_embutida': -0.03}.get(tipo, vuelo)
        if tipo == 'recta_embutida':
            trazos(B, fr, q, o.u0, o.u1, o.v0, o.v1, w, color, celda)
            return
        trazos(B, fr, q, u0, u1, v0, v1, w, color, celda)
        for u in (u0, u1):
            for v in (v0 + 0.13, v1 - 0.13):
                caja(B, 'iron', fr, u - 0.008, u + 0.008, v - 0.012, v + 0.012, -0.01, w, color, 'lrtb', celda=celda)
        return
    B_ = lambda *a, g=0.014, ww=w: _barra(B, fr, *a, ww, g, color, celda)  # noqa: E731
    if tipo == 'dentro':                                              # a haces, dentro del hueco
        w = -0.05
        n = max(2, int(W / 0.13 + 0.5))
        for i in range(1, n):
            _barra(B, fr, u0 + W * i / n, v0, u0 + W * i / n, v1, w, 0.014, color, celda)
        for k in (0.33, 0.67) if H > 0.9 else (0.5,):
            _barra(B, fr, u0, v0 + H * k, u1, v0 + H * k, w + 0.006, 0.016, color, celda)
        return
    if tipo == 'panza':
        n = max(4, int(W / 0.135 + 0.5))
        zz = v0 + H * 0.42
        pan = min(0.20, H * 0.13)
        P, HH = [], []
        U, V, Wn = (np.array(k) for k in (fr.U, fr.V, fr.W))
        g = 0.013
        per = [(v1, w), (zz + 0.28, w), (zz + 0.12, w + pan * 0.55), (zz - 0.03, w + pan), (zz - 0.13, w + pan * 0.82), (zz - 0.17, w)]
        for i in range(n + 1):
            u = u0 + W * i / n
            for (va, wa), (vb, wb) in zip(per, per[1:]):
                nn = np.array((va - vb) * Wn + (wa - wb) * V * -1.0)
                P.append([fr.p(u - g / 2, vb, wb), fr.p(u + g / 2, vb, wb), fr.p(u + g / 2, va, wa), fr.p(u - g / 2, va, wa)])
                HH.append(nn)
                for s in (-1, 1):
                    P.append([fr.p(u + s * g / 2, vb, wb), fr.p(u + s * g / 2, vb, wb - g), fr.p(u + s * g / 2, va, wa - g), fr.p(u + s * g / 2, va, wa)])
                    HH.append(U * s)
            if i % 2 == 0 or i == n:
                B_(u, v0, u, zz - 0.17)
        quads(B, 'iron', P, None, HH, color, 'vc', celda=celda)
        for v in (v0, zz - 0.17, zz + 0.28, v1):
            B_(u0 - 0.01, v, u1 + 0.01, v, g=0.022)
        r = min(0.075, W * 0.09)
        for s in (-1, 1):
            cinta_plana(B, fr, voluta((u0 + u1) / 2 + s * (r + 0.004), v1 + r * 0.78, r, 1.25, math.pi if s > 0 else 0.0, -s), 0.012, w, color, celda)
            cinta_plana(B, fr, voluta((u0 + u1) / 2 + s * (2.8 * r), v1 + r * 0.60, r * 0.75, 1.2, 0.0 if s > 0 else math.pi, s), 0.012, w, color, celda)
    elif tipo == 'rombo':                                              # marco doble con rombo central y eses a los lados (025)
        for a, c in (((u0, v0), (u1, v0)), ((u0, v1), (u1, v1)), ((u0, v0), (u0, v1)), ((u1, v0), (u1, v1))):
            B_(*a, *c, g=0.02)
        i0, i1, j0, j1 = u0 + 0.11, u1 - 0.11, v0 + 0.13, v1 - 0.13
        for v in (j0, j1):
            B_(u0, v, u1, v)
        cu, cv, ru, rv = (u0 + u1) / 2, (v0 + v1) / 2, W * 0.15, min(H * 0.24, W * 0.2)
        n = max(4, int(W / 0.145))
        for i in range(1, n):
            u = u0 + W * i / n
            if abs(u - cu) < ru * 0.9:
                k = rv * (1 - abs(u - cu) / ru)
                B_(u, v0, u, cv - k, g=0.011)
                B_(u, cv + k, u, v1, g=0.011)
            else:
                B_(u, v0, u, v1, g=0.011)
        for a, c in (((cu - ru, cv), (cu, cv + rv)), ((cu, cv + rv), (cu + ru, cv)), ((cu + ru, cv), (cu, cv - rv)), ((cu, cv - rv), (cu - ru, cv))):
            B_(*a, *c, g=0.016, ww=w + 0.006)
        for s in (-1, 1):
            cinta_plana(B, fr, ese((i0 if s < 0 else i1), cv, min(0.42, H * 0.5), 0.055, s), 0.011, w + 0.008, color, celda)
    elif tipo == 'celosia':                                            # rombos corridos (036, 045)
        for a, c in (((u0, v0), (u1, v0)), ((u0, v1), (u1, v1)), ((u0, v0), (u0, v1)), ((u1, v0), (u1, v1))):
            B_(*a, *c, g=0.022)
        p = 0.19
        nd = int((W + H) / p)
        for i in range(1, nd + 1):
            d = i * p
            a0, a1 = max(0.0, d - H), min(W, d)
            if a1 - a0 > 0.03:
                B_(u0 + a0, v0 + d - a0, u0 + a1, v0 + d - a1, g=0.011)
                B_(u0 + a0, v1 - d + a0, u0 + a1, v1 - d + a1, g=0.011, ww=w - 0.012)
    elif tipo == 'equis':                                              # pletinas verticales, X central con volutas (028, L2-002)
        for v in (v0, v1):
            B_(u0, v, u1, v, g=0.03)
        for v in (v0 + 0.12, v1 - 0.12):
            B_(u0 - 0.03, v, u1 + 0.03, v, g=0.026)
        n = 2 * max(3, int(W / 0.26 + 0.5))
        cu = (u0 + u1) / 2
        for i in range(n + 1):
            u = u0 + W * i / n
            if abs(i - n / 2) < 0.6:
                continue
            B_(u, v0 + 0.12 if 0 < i < n else v0, u, v1 - 0.12 if 0 < i < n else v1, g=0.026 if i in (0, n) else 0.02)
        a = W / n * 0.92
        for s in (-1, 1):
            B_(cu + s * a, v0 + H * 0.3, cu - s * a, v1 - H * 0.3, g=0.012)
            B_(cu, v0, cu + s * a * 1.1, v0 + 0.12, g=0.012)
            B_(cu, v1, cu + s * a * 1.1, v1 - 0.12, g=0.012)
            for vv, g in ((v0 + H * 0.27, math.pi / 2), (v1 - H * 0.27, -math.pi / 2)):
                cinta_plana(B, fr, voluta(cu + s * 0.045, vv, 0.045, 1.2, g, s if g > 0 else -s, 9), 0.011, w, color, celda)
    else:                                                              # barrotes rectos, con uno o dos aros por barrote
        for v in (v0, v1):
            B_(u0, v, u1, v, g=0.024)
        for v in ([v0 + 0.13, v1 - 0.13] + ([(v0 + v1) / 2] if H > 1.15 else [])):
            B_(u0, v, u1, v, g=0.018)
        n = max(3, int(W / 0.135 + 0.5))
        for i in range(n + 1):
            u = u0 + W * i / n
            B_(u, v0, u, v1, g=0.02 if i in (0, n) else 0.014)
            if tipo == 'nudos' and 0 < i < n and i % 2:
                caja(B, 'iron', fr, u - 0.016, u + 0.016, (v0 + v1) / 2 - 0.05, (v0 + v1) / 2 + 0.05, w - 0.014, w + 0.009, color, 'frl', celda=celda)
        if tipo == 'cresta':
            r = min(0.07, W * 0.1)
            for s in (-1, 1):
                cinta_plana(B, fr, voluta((u0 + u1) / 2 + s * (r + 0.004), v1 + r * 0.78, r, 1.25, math.pi if s > 0 else 0.0, -s), 0.012, w, color, celda)
            B_((u0 + u1) / 2, v1, (u0 + u1) / 2, v1 + r * 1.5, g=0.014)
    for u in (u0, u1):                                                  # patillas al muro
        for v in (v0 + 0.13, v1 - 0.13):
            caja(B, 'iron', fr, u - 0.008, u + 0.008, v - 0.012, v + 0.012, -0.01, w, color, 'lrtb', celda=celda)


def balaustrada(B, fr, u0, u1, w0, w1, v, t, color, celda):
    """Balaustrada torneada: zócalo, pasamanos y balaustres de seis caras, por el frente y los costados."""
    g = 0.055
    for a, c, w, x in ((u0 - 0.03, u1 + 0.03, w1 - 2 * g, w1 + 0.01), (u0 - 0.03, u0 - 0.03 + 2 * g, w0, w1 - 2 * g), (u1 + 0.03 - 2 * g, u1 + 0.03, w0, w1 - 2 * g)):
        caja(B, 'paint', fr, a, c, t - 0.075, t, w, x, color, 'frltbk', celda=celda)
        caja(B, 'paint', fr, a, c, v, v + 0.07, w, x, color, 'frltk', celda=celda)
    n = max(3, int((u1 - u0) / 0.17))
    pie = [(u0 + g + (u1 - u0 - 2 * g) * i / n, w1 - g) for i in range(n + 1)]
    m = max(1, int((w1 - w0) / 0.17))
    pie += [(u, w0 + (w1 - w0 - g) * (i + 0.5) / m) for u in (u0 - 0.03 + g, u1 + 0.03 - g) for i in range(m)]
    q = [(0.0, 0.030), (0.12, 0.030), (0.38, 0.050), (0.62, 0.026), (0.88, 0.024), (1.0, 0.036)]
    H = t - 0.075 - (v + 0.07)
    P, D, N = [], [], []
    U, W = np.array(fr.U), np.array(fr.W)
    an = np.arange(7) * math.pi / 3
    d = np.cos(an)[:, None] * U + np.sin(an)[:, None] * W
    for u, w in pie:
        O = np.array(fr.p(u, v + 0.07, w))
        for (h0, r0), (h1, r1) in zip(q, q[1:]):
            a, c = O + np.array((0, h0 * H, 0)) + d * r0, O + np.array((0, h1 * H, 0)) + d * r1
            for i in range(6):
                P.append([a[i], a[i + 1], c[i + 1], c[i]])
                D.append(d[i] + d[i + 1])
                N.append([d[i], d[i + 1], d[i + 1], d[i]])
    quads(B, 'paint', P, None, D, color, 'vc', N, celda)


def baranda_balcon(B, fr, u0, u1, w1, v, alto, tipo, rnd, celda, color=NEGRO, w0=0.0, paso=0.135):
    """Barandilla de balcón: frente en w1 y costados hasta el muro. tipo: barrotes | nudos | volutas | panzuda | corazones."""
    t = v + alto
    if tipo == 'balaustrada_de_marmol':
        balaustrada(B, fr, u0, u1, w0, w1, v, t, MARMOL, celda)
        return
    if tipo in DIBUJOS['balcones']:                                      # medida en una foto: frente exacto y costados con sus barrotes
        q = _mas_parecido(DIBUJOS['balcones'][tipo], u1 - u0, alto)
        trazos(B, fr, q, u0, u1, v, t, w1 - 0.006, color, celda, 0.010)
        tipo = {'panzudo': 'panzuda'}.get(tipo, 'costados')
    caja(B, 'iron', fr, u0 - 0.012, u1 + 0.012, t - 0.022, t, w1 - 0.03, w1 + 0.012, color, 'frltbk', celda=celda)
    ab = v + 0.08
    caja(B, 'iron', fr, u0, u1, ab, ab + 0.02, w1 - 0.018, w1, color, 'ftbk', celda=celda)
    for u, s in ((u0, -1), (u1, 1)):
        caja(B, 'iron', fr, u - 0.012, u + 0.012, t - 0.022, t, w0, w1, color, 'lrtb', celda=celda)
        caja(B, 'iron', fr, u - 0.008, u + 0.008, ab, ab + 0.02, w0, w1, color, 'lrt', celda=celda)
        _barra(B, fr, u, v, u, t, w1, 0.026, color, celda)
    g = 0.013
    U, V, W = (np.array(k) for k in (fr.U, fr.V, fr.W))
    n = max(3, int((u1 - u0) / paso + 0.5))
    m = max(2, int((w1 - w0) / (paso + 0.015) + 0.5))
    alto2 = t - 0.022
    lisos = [(u0 + (u1 - u0) * i / n, w1 - 0.009, W, U) for i in range(1, n)]
    if tipo == 'costados':
        lisos = []
    lados = [(u, w0 + (w1 - w0) * i / m, U * s, W) for u, s in ((u0, -1.0), (u1, 1.0)) for i in range(1, m)]
    P, H = [], []
    per = [(ab, 0.0), (alto2, 0.0)]
    if tipo == 'panzuda':
        h = alto2 - ab
        per = [(ab, 0.0), (ab + h * 0.11, 0.085), (ab + h * 0.30, 0.115), (ab + h * 0.60, 0.02), (alto2, 0.0)]
    M = []
    for q, (u, w, n_, lat) in enumerate(lisos + lados):
        c0 = np.array(fr.p(u, 0.0, w))
        for (va, oa), (vb, ob) in zip(per, per[1:]):
            A, C = c0 + V * va + n_ * oa, c0 + V * vb + n_ * ob
            e, f = lat * g / 2, n_ * g / 2
            P += [[A + f, C + f, C + e - f, A + e - f], [C + f, A + f, A - e - f, C - e - f]]
            H += [n_ + lat, n_ - lat]
            M += [[n_, n_, lat, lat], [n_, n_, -lat, -lat]]
            if q >= len(lisos):
                P.append([A + e - f, A - e - f, C - e - f, C + e - f])
                H.append(-n_)
                M.append([-n_] * 4)
    quads(B, 'iron', P, None, H, color, 'vc', np.array(M), celda)
    if tipo == 'nudos' or tipo == 'volutas' and paso > 0.15:              # en los pisos altos el friso no se distingue
        for i, (u, w, n_, lat) in enumerate(lisos):
            if i % 2:
                caja(B, 'iron', fr, u - 0.015, u + 0.015, v + alto * 0.5, v + alto * 0.5 + 0.06, w - 0.015, w + 0.015, color, 'frl', celda=celda)
    elif tipo in ('volutas', 'corazones'):
        fw = fr.sub(0.0, 0.0, w1 + 0.002)
        if tipo == 'volutas':                                         # friso bajo de eses, como en la 025 y la 023
            k = max(2, int((u1 - u0) / 0.26 + 0.5))
            v2 = ab + 0.2
            caja(B, 'iron', fr, u0, u1, v2, v2 + 0.014, w1 - 0.016, w1, color, 'ftbk', celda=celda)
            for i in range(k):
                c = u0 + (u1 - u0) * (i + 0.5) / k
                for s in (-1, 1):
                    cinta_plana(B, fw, voluta(c + s * 0.052, ab + 0.11, 0.05, 1.05, 0.0 if s > 0 else math.pi, s, 6), 0.012, 0.0, color, celda)
        else:
            c = (u0 + u1) / 2
            for s in (-1, 1):
                q = [(c, v + 0.32), (c + s * 0.09, v + 0.46), (c + s * 0.12, v + 0.58), (c + s * 0.07, v + 0.65), (c + s * 0.015, v + 0.58)]
                cinta_plana(B, fw, q, 0.014, 0.0, color, celda)


# ------------------------------------------------------------------------------------------------ ventanas y balcones
def baranda_azotea(B, fr, u0, u1, v0, v1, w, color, celda, paso=0.2):
    """Barandilla recta sobre un antepecho: pasamanos, pletina baja y barrotes de tres caras (se ve por los dos lados)."""
    caja(B, 'iron', fr, u0, u1, v1 - 0.025, v1, w - 0.02, w + 0.02, color, 'fktb', celda=celda)
    caja(B, 'iron', fr, u0, u1, v0 + 0.07, v0 + 0.09, w - 0.012, w + 0.012, color, 'fkt', celda=celda)
    n = max(2, int((u1 - u0) / paso + 0.5))
    U, W = np.array(fr.U), np.array(fr.W)
    P, H, N = [], [], []
    for i in range(n + 1):
        u = u0 + (u1 - u0) * i / n
        a, c, d = (u, w + 0.008), (u + 0.0075, w - 0.006), (u - 0.0075, w - 0.006)
        for (p, q, h) in ((a, c, W + U), (d, a, W - U), (c, d, -W)):
            P.append([fr.p(p[0], v0 + 0.08, p[1]), fr.p(q[0], v0 + 0.08, q[1]), fr.p(q[0], v1 - 0.02, q[1]), fr.p(p[0], v1 - 0.02, p[1])])
            H.append(h)
    quads(B, 'iron', P, None, H, color, 'vc', celda=celda)


def alfeizar(B, fr, o, celda, tipo, fondo, caras='frltb'):
    """Repisa: marmol (losa fina que vuela), teja (terracota) u obra (encalada, sin vuelo)."""
    if tipo == 'marmol':
        caja(B, 'paint', fr, o.u0 - 0.05, o.u1 + 0.05, o.v0 - 0.032, o.v0, -fondo, 0.045, MARMOL, caras, celda=celda)
    elif tipo == 'teja':
        caja(B, 'paint', fr, o.u0 - 0.05, o.u1 + 0.05, o.v0 - 0.03, o.v0, -fondo, 0.05, (0.42, 0.17, 0.09, 1), caras, celda=celda)


def _visillo(B, fr, u0, u1, v0, v1, d, rnd, celda, color):
    """Cortina pegada al cristal, con sus pliegues (material flat: el alfa es la rugosidad, y así conserva el reflejo del vidrio)."""
    n = max(4, int((u1 - u0) / 0.08))
    P, C = [], []
    for i in range(n):
        a, c = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        k = 0.72 + 0.28 * abs(math.sin(i * 1.9 + rnd.random()))
        P.append([fr.p(a, v0, d), fr.p(c, v0, d), fr.p(c, v1, d), fr.p(a, v1, d)])
        C.append((color[0] * k, color[1] * k, color[2] * k, 0.10))
    quads(B, 'flat', P, None, fr.W, np.array(C), 'vc', celda=celda)


def carpinteria(B, fr, o, fondo, color, persiana, col_pers, rnd, celda, hojas=2, visillo=None, travesano=None, peana=0.0, mat='paint', simple=False):
    """Marco, hojas, cristal, persiana enrollable (fracción echada) y visillo. peana: parte baja ciega (puertas de balcón)."""
    u0, u1, v0, v1 = o.u0, o.u1, o.v0, o.v1
    d, g = -fondo, 0.05
    vp = v1 - (v1 - v0) * persiana                                        # borde de abajo de la persiana
    ver = vp > v0 + 0.03
    if simple:                                                            # patios y casas lejanas: cerco plano, hoja partida y cristal o cortina
        quads(B, mat, [[fr.p(u0, v0, d), fr.p(u1, v0, d), fr.p(u1, v1, d), fr.p(u0, v1, d)]], None, fr.W, color, 'vc', celda=celda)
        for i in range(hojas):
            a, c = u0 + (u1 - u0) * i / hojas + 0.05, u0 + (u1 - u0) * (i + 1) / hojas - 0.05
            if vp > v0 + 0.1:
                q = [[fr.p(a, v0 + g, d + 0.004), fr.p(c, v0 + g, d + 0.004), fr.p(c, vp - 0.02, d + 0.004), fr.p(a, vp - 0.02, d + 0.004)]]
                if visillo and i % 2 == 0:
                    quads(B, 'flat', q, None, fr.W, (*visillo[:3], 0.10), 'vc', celda=celda)
                else:
                    quads(B, 'glass', q, [[(0, 0), (1, 0), (1, 1), (0, 1)]], fr.W, (1, 1, 1, rnd.random()), 'nb', celda=celda)
        if persiana >= 0.02:
            quads(B, 'louver', [[fr.p(u0, vp, d + 0.03), fr.p(u1, vp, d + 0.03), fr.p(u1, v1, d + 0.03), fr.p(u0, v1, d + 0.03)]],
                  [[(0, 0), (u1 - u0, 0), (u1 - u0, v1 - vp), (0, v1 - vp)]], fr.W, col_pers, 'vc', celda=celda)
        return
    if ver:
        # cerco y hojas: lo que tapa la persiana no se dibuja
        caja(B, mat, fr, u0, u0 + g, v0, vp, d, d + 0.06, color, 'fr', celda=celda)
        caja(B, mat, fr, u1 - g, u1, v0, vp, d, d + 0.06, color, 'fl', celda=celda)
        caja(B, mat, fr, u0 + g, u1 - g, v0, v0 + g + 0.01, d, d + 0.06, color, 'ft', celda=celda)
        if persiana < 0.02:
            caja(B, mat, fr, u0 + g, u1 - g, v1 - g, v1, d, d + 0.06, color, 'fb', celda=celda)
        for i in range(1, hojas):
            c = u0 + (u1 - u0) * i / hojas
            caja(B, mat, fr, c - 0.042, c + 0.042, v0 + g, vp if persiana >= 0.02 else v1 - g, d, d + 0.05, color, 'frl', celda=celda)
        if travesano and v0 + travesano < vp - 0.1:
            caja(B, mat, fr, u0 + g, u1 - g, v0 + travesano - 0.03, v0 + travesano + 0.03, d, d + 0.045, color, 'ftb', celda=celda)
        a, c = v0 + g, vp
        if peana:
            caja(B, mat, fr, u0 + g, u1 - g, v0 + g, min(vp, v0 + peana), d, d + 0.03, color, 'ft', celda=celda)
            a = min(vp, v0 + peana)
        if c - a > 0.03:
            k = rnd.random()
            if visillo and rnd.random() < 0.6:                            # cortinas recogidas a los lados
                m = (u1 - u0) * rnd.uniform(0.2, 0.34)
                _visillo(B, fr, u0 + g, u0 + g + m, a, c, d + 0.014, rnd, celda, visillo)
                _visillo(B, fr, u1 - g - m, u1 - g, a, c, d + 0.014, rnd, celda, visillo)
                x0, x1 = u0 + g + m, u1 - g - m
            elif visillo:
                _visillo(B, fr, u0 + g, u1 - g, a, c, d + 0.014, rnd, celda, visillo)
                x0 = x1 = 0.0
            else:
                x0, x1 = u0 + g, u1 - g
            if x1 > x0:
                quads(B, 'glass', [[fr.p(x0, a, d + 0.014), fr.p(x1, a, d + 0.014), fr.p(x1, c, d + 0.014), fr.p(x0, c, d + 0.014)]],
                      [[(0, 0), (1, 0), (1, 1), (0, 1)]], fr.W, (1, 1, 1, k), 'nb', celda=celda)
    if persiana >= 0.02:
        e = d + 0.075
        quads(B, 'louver', [[fr.p(u0, vp, e), fr.p(u1, vp, e), fr.p(u1, v1, e), fr.p(u0, v1, e)]],
              [[(0, 0), (u1 - u0, 0), (u1 - u0, v1 - vp), (0, v1 - vp)]], fr.W, col_pers, 'vc', celda=celda)
        if ver:
            caja(B, 'paint', fr, u0, u1, vp - 0.035, vp, d + 0.06, e + 0.006, col_pers, 'ftb', celda=celda)
        for a, c, k in ((u0, u0 + 0.03, 'fr'), (u1 - 0.03, u1, 'fl')):
            caja(B, 'paint', fr, a, c, v0, v1, d + 0.06, e + 0.016, color, k, celda=celda)


def alicantina(B, fr, o, frac, color, rnd, celda, vuelo=0.0):
    """Persiana de cordel colgada por fuera del hueco: se abomba al bajar y acaba en el rollo. vuelo: apoyada en la baranda de un balcón."""
    H = (o.v1 - o.v0) * max(0.25, frac)
    a, c, v1 = o.u0 - 0.03, o.u1 + 0.03, o.v1 + 0.05
    n = 5
    f = lambda t: 0.035 + (0.045 + vuelo) * math.sin(t * math.pi * 0.62) ** 1.4  # noqa: E731
    pt = [(v1 - H * i / n, f(i / n)) for i in range(n + 1)]
    P, T, Hc, S = [], [], [], 0.0
    for (va, wa), (vb, wb) in zip(pt, pt[1:]):
        P.append([fr.p(a, vb, wb), fr.p(c, vb, wb), fr.p(c, va, wa), fr.p(a, va, wa)])
        k = math.hypot(va - vb, wa - wb)
        T.append([(0, -S - k), (c - a, -S - k), (c - a, -S), (0, -S)])
        S += k
    quads(B, 'louver', P, T, fr.W, color, 'vc', celda=celda)
    dark = tuple(0.55 * k for k in color[:3]) + (1,)
    for u, s in ((a, -1), (c, 1)):                                            # canto: tapa la rendija con el muro
        quads(B, 'paint', [[fr.p(u, vb, 0.0), fr.p(u, vb, wb), fr.p(u, va, wa), fr.p(u, va, 0.0)] for (va, wa), (vb, wb) in zip(pt, pt[1:])], None, np.array(fr.U) * s, dark, 'vc', celda=celda)
    if frac < 0.97:
        vb, wb = pt[-1]
        tubo(B, 'paint', [fr.p(a, vb, wb), fr.p(c, vb, wb)], 0.035 + 0.05 * (1 - frac), 6, tuple(0.8 * k for k in color[:3]) + (1,), celda=celda)


def postigos(B, fr, o, fondo, color, celda, rnd, abiertos=False):
    """Contraventanas de madera cerradas dentro del hueco (028, 032): dos hojas con cuarterones."""
    d, m = -fondo, (o.u0 + o.u1) / 2
    caja(B, 'alb_madera', fr, o.u0, o.u1, o.v0, o.v1, d, d + 0.03, tuple(0.55 * c for c in color[:3]) + (1,), 'f', celda=celda)
    for a, c in ((o.u0 + 0.03, m - 0.004), (m + 0.004, o.u1 - 0.03)):
        caja(B, 'alb_madera', fr, a, c, o.v0 + 0.03, o.v1 - 0.03, d, d + 0.055, color, 'frl', celda=celda)
        h = o.v1 - o.v0 - 0.06
        for k0, k1 in ((0.07, 0.47), (0.53, 0.93)):
            caja(B, 'alb_madera', fr, a + 0.06, c - 0.06, o.v0 + 0.03 + h * k0, o.v0 + 0.03 + h * k1, d + 0.04, d + 0.067, tuple(min(1, 1.12 * q) for q in color[:3]) + (1,),
                 'flt', celda=celda)


def balcon(B, fr, o, vuelo, tipo, canto, rnd, celda, color=NEGRO, mensula='curva', col_losa=(0.72, 0.71, 0.67, 1), ext=0.28, mat='alb_cal', alto=0.98, paso=0.135, losa=None):
    """Losa con canto moldurado, ménsulas y barandilla. losa: (u0, u1) medidos. Devuelve (u0, u1) de la losa."""
    a, c = losa or (o.u0 - ext, o.u1 + ext)
    v = o.v0 - 0.03
    g = 0.10
    caja(B, mat, fr, a, c, v - g, v, 0.0, vuelo, col_losa, 'frltb', celda=celda)
    caja(B, 'paint' if canto == 'marmol' else mat, fr, a - 0.025, c + 0.025, v - 0.03, v + 0.004, 0.0, vuelo + 0.025, MARMOL if canto == 'marmol' else col_losa, 'frltb', celda=celda)
    if canto == 'azulejo':
        caja(B, 'paint', fr, a, c, v - g, v - 0.03, vuelo, vuelo + 0.004, (0.50, 0.55, 0.52, 1), 'f', celda=celda)
    if mensula:
        for u in ((a + 0.16, c - 0.16) if c - a > 1.2 else ((a + c) / 2,)):
            q = [(0.0, v - g), (vuelo * 0.82, v - g), (vuelo * 0.78, v - g - 0.05), (vuelo * 0.45, v - g - 0.12), (vuelo * 0.2, v - g - 0.24), (0.0, v - g - 0.3)] \
                if mensula == 'curva' else [(0.0, v - g), (vuelo * 0.7, v - g), (vuelo * 0.7, v - g - 0.05), (0.0, v - g - 0.2)]
            P, H = [], []
            for s in (-0.055, 0.055):
                for (w0, v0), (w1, v1) in zip(q[1:], q[2:]):
                    if w0 == w1:
                        continue
                    P.append([fr.p(u + s, v - g, w0), fr.p(u + s, v0, w0), fr.p(u + s, v1, w1), fr.p(u + s, v - g, w1)])
                    H.append(np.array(fr.U) * s)
            for (w0, v0), (w1, v1) in zip(q[1:], q[2:]):
                P.append([fr.p(u - 0.055, v0, w0), fr.p(u + 0.055, v0, w0), fr.p(u + 0.055, v1, w1), fr.p(u - 0.055, v1, w1)])
                H.append(np.array(fr.W) * abs(v1 - v0) - np.array((0, 1.0, 0)) * abs(w1 - w0))
            quads(B, mat, P, None, H, col_losa, 'vc', celda=celda)
    baranda_balcon(B, fr, a + 0.025, c - 0.025, vuelo - 0.02, v, alto, tipo, rnd, celda, color, paso=paso)
    return a, c


# ------------------------------------------------------------------------------------------------ puertas
def _herrajes(B, fr, u, v, w, celda, tono=(0.30, 0.24, 0.13, 1)):
    caja(B, 'iron', fr, u - 0.018, u + 0.018, v - 0.09, v + 0.09, w, w + 0.008, tono, 'frltb', celda=celda)
    caja(B, 'iron', fr, u - 0.09, u + 0.012, v - 0.009, v + 0.009, w + 0.03, w + 0.048, tono, 'frltb', celda=celda)
    caja(B, 'iron', fr, u - 0.008, u + 0.008, v - 0.008, v + 0.008, w, w + 0.035, tono, 'lrtb', celda=celda)


def hoja_madera(B, fr, u0, u1, v0, v1, w, color, celda, dibujo, rnd):
    """Una hoja: tablero y su dibujo. dibujo: cuarterones | tablas | plafones | lisa."""
    claro = tuple(min(1, 1.18 * c) for c in color[:3]) + (1,)
    osc = tuple(0.62 * c for c in color[:3]) + (1,)
    L, H = u1 - u0, v1 - v0
    caja(B, 'alb_madera', fr, u0, u1, v0, v1, w - 0.04, w, color, 'frl', 'vc', celda)
    if dibujo == 'tablas':
        n = max(3, int(L / 0.14 + 0.5))
        for i in range(1, n):
            u = u0 + L * i / n
            caja(B, 'alb_madera', fr, u - 0.005, u + 0.005, v0, v1, w, w + 0.002, osc, 'f', celda=celda)
        for v in (v0 + 0.22, v1 - 0.28):                                       # traviesas
            caja(B, 'alb_madera', fr, u0 + 0.02, u1 - 0.02, v - 0.05, v + 0.05, w, w + 0.02, color, 'frltb', celda=celda)
    elif dibujo == 'cuarterones':
        nu = 2 if L > 0.5 else 1
        filas = [(0.03, 0.17), (0.19, 0.37), (0.39, 0.57), (0.59, 0.77), (0.79, 0.97)] if H > 1.9 else [(0.05, 0.33), (0.37, 0.63), (0.67, 0.95)]
        for i in range(nu):
            a, c = u0 + 0.055 + (L - 0.055) * i / nu, u0 + (L - 0.055) * (i + 1) / nu
            for k0, k1 in filas:
                p, q = v0 + H * k0, v0 + H * k1
                caja(B, 'alb_madera', fr, a - 0.012, c + 0.012, p - 0.012, q + 0.012, w, w + 0.001, osc, 'f', celda=celda)
                caja(B, 'alb_madera', fr, a + 0.012, c - 0.012, p + 0.012, q - 0.012, w, w + 0.02, claro, 'frltb', celda=celda)
    elif dibujo == 'plafones':
        a, c = u0 + 0.13, u1 - 0.13
        for k0, k1 in ((0.07, 0.40), (0.47, 0.90)):
            p, q = v0 + H * k0, v0 + H * k1
            caja(B, 'alb_madera', fr, a - 0.03, c + 0.03, p - 0.03, q + 0.03, w, w + 0.012, claro, 'frltb', celda=celda)
            caja(B, 'alb_madera', fr, a, c, p, q, w, w + 0.0125, osc, 'f', celda=celda)
            caja(B, 'alb_madera', fr, a + 0.03, c - 0.03, p + 0.03, q - 0.03, w, w + 0.022, color, 'frltb', celda=celda)


def cortina(B, fr, u0, u1, v0, v1, w, color, celda, rnd, paso=0.045, brillo=0.38):
    """Cortina de cadenilla, de tiras o de tela: pliegues verticales finos."""
    n = max(6, int((u1 - u0) / paso))
    P, H, C = [], [], []
    for i in range(n):
        a, c = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        w0, w1 = (w, w + 0.022) if i % 2 else (w + 0.022, w)
        P.append([fr.p(a, v0, w0), fr.p(c, v0, w1), fr.p(c, v1, w1), fr.p(a, v1, w0)])
        k = rnd.uniform(0.82, 1.08)
        C.append((min(1, color[0] * k), min(1, color[1] * k), min(1, color[2] * k), brillo))
        H.append(fr.W)
    quads(B, 'flat', P, None, H, np.array(C), 'vc', celda=celda)


def puerta(B, fr, o, clase, color, celda, rnd, fondo=0.28, dibujo='cuarterones', hojas=1, montante=False, cortina_=None, tablon=False, marco=None):
    """Puerta de calle en su hueco (sin derrame). clase: madera | aluminio | chapa."""
    d = -fondo
    vt = o.v1 - 0.42 if montante and o.h > 2.25 else o.v1
    m = marco or tuple(0.8 * c for c in color[:3]) + (1,)
    g = 0.055
    mat = 'alb_madera' if clase == 'madera' else 'paint'
    caja(B, mat, fr, o.u0, o.u0 + g, o.v0, o.v1, d - 0.02, d + 0.03, m, 'fr', celda=celda)
    caja(B, mat, fr, o.u1 - g, o.u1, o.v0, o.v1, d - 0.02, d + 0.03, m, 'fl', celda=celda)
    caja(B, mat, fr, o.u0 + g, o.u1 - g, vt - g, vt, d - 0.02, d + 0.03, m, 'fb' + ('t' if vt < o.v1 else ''), celda=celda)
    a0, a1, va, vb = o.u0 + g, o.u1 - g, o.v0 + 0.012, vt - g
    for i in range(hojas):
        p, q = a0 + (a1 - a0) * i / hojas, a0 + (a1 - a0) * (i + 1) / hojas
        if clase == 'madera':
            hoja_madera(B, fr, p + 0.003, q - 0.003, va, vb, d + 0.012, color, celda, dibujo, rnd)
        elif clase == 'chapa':                                            # hojas de chapa plegada, pintadas
            caja(B, 'metal_paint' if rnd.random() < 0.4 else 'paint', fr, p + 0.003, q - 0.003, va, vb, d - 0.03, d + 0.006, color, 'frl', celda=celda)
            n = max(2, int((q - p) / 0.16))
            for k in range(1, n):
                u = p + (q - p) * k / n
                caja(B, 'paint', fr, u - 0.012, u + 0.012, va + 0.04, vb - 0.04, d, d + 0.02, color, 'frl', celda=celda)
        else:                                                             # aluminio con vidrio partido
            caja(B, 'paint', fr, p + 0.003, q - 0.003, va, vb, d - 0.03, d + 0.006, color, 'frl', celda=celda)
            H = vb - va
            for k0, k1, v in ((0.05, 0.36, 0), (0.42, 0.95, 1)):
                x0, x1, y0, y1 = p + 0.09, q - 0.09, va + H * k0, va + H * k1
                if x1 - x0 < 0.08:
                    x0, x1 = p + 0.05, q - 0.05
                if v:
                    quads(B, 'glass', [[fr.p(x0, y0, d + 0.009), fr.p(x1, y0, d + 0.009), fr.p(x1, y1, d + 0.009), fr.p(x0, y1, d + 0.009)]],
                          [[(0, 0), (1, 0), (1, 1), (0, 1)]], fr.W, (1, 1, 1, 0.8), 'nb', celda=celda)
                    for k in (0.33, 0.66):
                        caja(B, 'paint', fr, x0, x1, y0 + (y1 - y0) * k - 0.012, y0 + (y1 - y0) * k + 0.012, d, d + 0.02, color, 'ftb', celda=celda)
                else:
                    caja(B, 'paint', fr, x0, x1, y0, y1, d, d + 0.018, color, 'frltb', celda=celda)
    _herrajes(B, fr, (a1 - 0.06) if hojas == 1 else (a0 + a1) / 2 + 0.07, o.v0 + 1.02, d + 0.012, celda,
              (0.30, 0.24, 0.13, 1) if clase == 'madera' else (0.45, 0.45, 0.45, 1))
    if vt < o.v1:
        quads(B, 'glass', [[fr.p(a0, vt, d + 0.005), fr.p(a1, vt, d + 0.005), fr.p(a1, o.v1, d + 0.005), fr.p(a0, o.v1, d + 0.005)]],
              [[(0, 0), (1, 0), (1, 1), (0, 1)]], fr.W, (1, 1, 1, 0.5), 'nb', celda=celda)
        n = max(3, int((a1 - a0) / 0.11))
        for i in range(1, n):
            _barra(B, fr, a0 + (a1 - a0) * i / n, vt, a0 + (a1 - a0) * i / n, o.v1, d + 0.04, 0.012, NEGRO, celda)
    if cortina_:
        w = -0.07
        caja(B, 'paint', fr, o.u0, o.u1, o.v1 - 0.05, o.v1, w - 0.02, w + 0.03, (0.55, 0.55, 0.53, 1), 'fb', celda=celda)
        cortina(B, fr, o.u0 + 0.01, o.u1 - 0.01, o.v0 + (0.62 if tablon else 0.02), o.v1 - 0.05, w, cortina_, celda, rnd)
    if tablon:                                                            # tablones contra el agua y los gatos (foto 030)
        for i in range(3):
            caja(B, 'alb_madera', fr, o.u0 + 0.004, o.u1 - 0.004, o.v0 + 0.2 * i + 0.005, o.v0 + 0.2 * i + 0.197, -0.10, -0.065, (0.55 + 0.08 * i, 0.5 + 0.06 * i, 0.45, 1), 'ft', celda=celda)


def garaje(B, fr, o, clase, color, celda, rnd, fondo=0.24):
    """Portón: ondulada | plegada (dos hojas) | seccional | enrollable."""
    d = -fondo
    u = lambda x: fr.u0 + x  # noqa: E731
    q = [[fr.p(o.u0, o.v0, d), fr.p(o.u1, o.v0, d), fr.p(o.u1, o.v1, d), fr.p(o.u0, o.v1, d)]]
    if clase == 'ondulada':
        quads(B, 'corrugated', q, [[(0, 0), (o.w, 0), (o.w, o.h), (0, o.h)]], fr.W, color, 'vc', celda=celda)
    elif clase == 'enrollable':
        quads(B, 'shutter_metal', q, [[(u(o.u0), 0), (u(o.u1), 0), (u(o.u1), o.h), (u(o.u0), o.h)]], fr.W, color, 'vc', celda=celda)
        caja(B, 'paint', fr, o.u0, o.u1, o.v0, o.v0 + 0.08, d, d + 0.03, tuple(0.8 * c for c in color[:3]) + (1,), 'ft', celda=celda)
    elif clase == 'seccional':
        n = 5
        for i in range(n):
            v0, v1 = o.v0 + o.h * i / n, o.v0 + o.h * (i + 1) / n
            caja(B, 'alb_madera' if color[0] > 2 * color[2] else 'paint', fr, o.u0, o.u1, v0 + 0.006, v1 - 0.006, d, d + 0.03, color, 'ftb', celda=celda)
        quads(B, 'paint', q, None, fr.W, (0.02, 0.02, 0.02, 1), 'vc', celda=celda)
    else:
        n = max(6, int(o.w / 0.17))
        quads(B, 'metal_paint', q, [[(0, 0), (o.w, 0), (o.w, o.h), (0, o.h)]], fr.W, color, 'vc', celda=celda)
        for i in range(n + 1):
            x = o.u0 + o.w * i / n
            caja(B, 'paint', fr, max(o.u0, x - 0.018), min(o.u1, x + 0.018), o.v0 + 0.03, o.v1, d, d + 0.022, color, 'frl', celda=celda)
        c = (o.u0 + o.u1) / 2
        caja(B, 'paint', fr, c - 0.006, c + 0.006, o.v0, o.v1, d, d + 0.024, (0.02, 0.02, 0.02, 1), 'f', celda=celda)
        caja(B, 'iron', fr, c + 0.05, c + 0.17, o.v0 + 1.0, o.v0 + 1.05, d + 0.02, d + 0.06, NEGRO, 'frltb', celda=celda)
    for a, c, k in ((o.u0, o.u0 + 0.05, 'fr'), (o.u1 - 0.05, o.u1, 'fl')):
        caja(B, 'paint', fr, a, c, o.v0, o.v1, d, d + 0.05, tuple(0.7 * k_ for k_ in color[:3]) + (1,), k, celda=celda)
    caja(B, 'paint', fr, o.u0, o.u1, o.v1 - 0.05, o.v1, d, d + 0.05, tuple(0.7 * k_ for k_ in color[:3]) + (1,), 'fb', celda=celda)


# ------------------------------------------------------------------------------------------------ teja
def hilera(B, P0, U, D, N, n, largo, rnd, celda, blanco=True, seg=3, paso=T_TEJA, canto=(0.72, 0.70, 0.64, 1), tinte=(1, 1, 1, 1), canales=True, relleno=False, hondo=0.0):
    """Fila de tejas con volumen a lo largo de un alero: cobijas (boca abajo) y la boca de los canales (boca arriba), con su canto grueso.
    P0: borde izquierdo de la primera calle, en la línea de las bocas; U a lo largo, D hacia abajo por la pendiente, N hacia arriba."""
    if n < 1:
        return
    P0, U, D, N = (np.asarray(k, float) for k in (P0, U, D, N))
    seg_c = seg
    r = np.array([rnd.random() for _ in range(n * 6)]).reshape(n, 6)
    for boca in (1, 0) if canales else (1,):                                    # 1 cobija, 0 canal
        seg = seg_c if boca else 2
        a = np.linspace(0, math.pi, seg + 1)
        k = n if boca else n + 1
        c = np.arange(k) * paso + (0.5 * paso if boca else 0.0)
        rr = np.resize(r, (k, 6))
        c = c + (rr[:, 0] - 0.5) * 0.014
        sal = (rr[:, 1] - 0.5) * 0.045 - (0.0 if boca else 0.02)             # unas asoman más que otras
        gir = (rr[:, 2] - 0.5) * 0.07
        R0, R1 = (0.094, 0.076) if boca else (0.080, 0.094)
        alto, sg = (0.80, 1.0) if boca else (0.66, -1.0)
        z0 = 0.012 if boca else 0.004
        ro = np.stack([np.cos(a), np.sin(a)], 1)                              # de derecha a izquierda
        G = 0.015

        def anillo(t, R, esc=1.0):
            """puntos (k, seg+1, 3) a distancia t hacia arriba de la boca."""
            q = P0 + (c + gir * t)[:, None] * U + (sal - t)[:, None] * D + N * (z0 + (0.05 * t if boca else 0.05 * t))
            return q[:, None] + (ro[None, :, :1] * U * R + ro[None, :, 1:] * sg * N * R * alto) * esc
        F, T = anillo(0.0, R0), anillo(largo, R1)
        I = anillo(0.0, R0, (R0 - G) / R0)
        nn = _norm(ro[:, :1] * U * alto + ro[:, 1:] * sg * N)
        nn = np.broadcast_to(nn, (k, seg + 1, 3))
        q = lambda A, C: np.stack([A[:, :-1], A[:, 1:], C[:, 1:], C[:, :-1]], 2).reshape(-1, 4, A.shape[-1])  # noqa: E731
        NN = q(nn, nn)
        if boca:
            # cada teja toma el color de una pieza distinta de la textura: cobijas en (c + 1/2)·23,5 cm, pie en f·35 cm
            iu, iv = np.floor(rr[:, 3] * 12), np.floor(rr[:, 4] * 8)
            cu = (iu + (0.5 if boca else 0.0)) * T_TEJA
            uv = lambda v: np.stack(np.broadcast_arrays(cu[:, None] + ro[None, :, 0] * 0.07, (iv * T_HILADA + v)[:, None]), -1)  # noqa: E731
            quads(B, 'alb_teja', q(F, T), q(uv(0.02), uv(0.31)), NN.mean(1), tinte, 'vc', NN, celda)
        if relleno and boca:                                                  # boca macizada con mortero encalado
            if seg == 3:                                                      # de lejos: a ras, un solo trapecio, sin canto de teja
                quads(B, 'alb_cal', F, None, D, canto, 'vc', celda=celda)
                continue
            M_ = anillo(0.02, R0, (R0 - G) / R0)
            h = M_.shape[1] // 2
            tapa = [np.stack([M_[:, 0], M_[:, h - 1], M_[:, -h], M_[:, -1]], 1), np.stack([M_[:, h - 1], M_[:, h], M_[:, -h], (M_[:, h - 1] + M_[:, -h]) / 2], 1)]
            quads(B, 'alb_cal', np.concatenate(tapa), None, D, canto, 'vc', celda=celda)
        if not relleno and hondo:                                              # alero bajo: desde la calle se ve la teja por debajo
            if boca:
                J = anillo(hondo, R0 + (R1 - R0) * hondo / largo, (R0 - G) / R0)
                quads(B, 'alb_teja', q(I, J), np.tile([[0.10, 0.1], [0.13, 0.1], [0.13, 0.2], [0.10, 0.2]], (k * seg, 1, 1)), -NN.mean(1), tuple(0.60 * t for t in tinte[:3]) + (1,), 'vc', -NN, celda)
                m_ = seg // 2
                quads(B, 'flat', np.stack([J[:, 0], J[:, m_], J[:, seg - m_], J[:, -1]], 1), None, D, (0.020, 0.016, 0.012, 0.10), 'vc', celda=celda)
            else:
                J = anillo(hondo * 2.2, R0 + (R1 - R0) * hondo / largo)
                quads(B, 'alb_teja', q(F, J), np.tile([[0.10, 0.1], [0.16, 0.1], [0.16, 0.25], [0.10, 0.25]], (k * seg, 1, 1)), NN.mean(1), tuple(0.8 * t for t in tinte[:3]) + (1,), 'vc', NN, celda)
        if blanco:
            quads(B, 'alb_cal', q(I, F), None, D, canto, 'vc', celda=celda)
        else:
            s_ = q(I, F)
            quads(B, 'alb_teja', s_, np.tile([[0.10, 0.1], [0.13, 0.1], [0.13, 0.12], [0.10, 0.12]], (len(s_), 1, 1)), D, tuple(0.9 * t for t in tinte[:3]) + (1,), 'vc', celda=celda)


def media_cana(B, A, C, N, rnd, celda, r=0.10, blanco=False, tinte=(1, 1, 1, 1), seg=2, paso=0.42, canto=(0.72, 0.70, 0.64, 1)):
    """Hilera de tejas en caballete por una línea (cumbreras, limas y remates de hastial): cada pieza monta sobre la siguiente."""
    A, C, N = (np.asarray(k, float) for k in (A, C, N))
    L = float(np.linalg.norm(C - A))
    if L < 0.15:
        return
    k = max(1, int(L / paso + 0.5))
    e = (C - A) / L
    S = _norm(np.cross(e, N))
    N = np.cross(S, e)
    a = np.linspace(-0.12, math.pi + 0.12, seg + 1)
    ro = np.stack([np.cos(a), np.sin(a)], 1)
    P, T, M = [], [], []
    for i in range(k):
        s0, s1 = L * i / k, L * (i + 1) / k
        z = (rnd.random() - 0.5) * 0.014
        d = (rnd.random() - 0.5) * 0.02
        A0 = A + e * s0 + S * d + N * (z + 0.002)
        A1 = A + e * s1 + S * d + N * (z - 0.018)
        X = A0 + ro[:, :1] * S * r * 1.04 + ro[:, 1:] * N * r * 0.82
        Y = A1 + ro[:, :1] * S * r * 0.86 + ro[:, 1:] * N * r * 0.68
        n = _norm(ro[:, :1] * S * 0.82 + ro[:, 1:] * N)
        cu, cv = (rnd.randrange(12) + 0.5) * T_TEJA, rnd.randrange(8) * T_HILADA
        P += [[X[j], X[j + 1], Y[j + 1], Y[j]] for j in range(seg)]
        M += [[n[j], n[j + 1], n[j + 1], n[j]] for j in range(seg)]
        T += [[(cu + ro[j, 0] * 0.07, cv + 0.02), (cu + ro[j + 1, 0] * 0.07, cv + 0.02), (cu + ro[j + 1, 0] * 0.07, cv + 0.31), (cu + ro[j, 0] * 0.07, cv + 0.31)]
              for j in range(seg)]
    M = np.array(M)
    quads(B, 'alb_cal' if blanco else 'alb_teja', P, T, M.mean(1), canto if blanco else tinte, 'vc', M, celda)


def tejadillo(B, fr, u0, u1, v, rnd, celda, vuelo=0.55, blanco=False):
    """Tejadillo de teja sobre la puerta, con tablero y dos cartelas de hierro (fotos 025 y 029)."""
    cae = 0.50
    D = np.array(fr.W) * math.cos(cae) - np.array((0, 1.0, 0)) * math.sin(cae)
    N = np.array(fr.W) * math.sin(cae) + np.array((0, 1.0, 0)) * math.cos(cae)
    n = max(3, int((u1 - u0) / 0.2 + 0.5))
    paso = (u1 - u0) / n
    L = vuelo / math.cos(cae)
    boca = np.array(fr.p(u0, v, 0.0)) + D * L
    for i, (t, l) in enumerate(((0.0, L * 0.52), (L * 0.46, L * 0.54))):
        hilera(B, boca - D * t + N * (0.012 * i), fr.U, D, N, n, l, rnd, celda, blanco=False, seg=4, paso=paso, tinte=(1.0, 0.86, 0.74, 1), relleno=i == 0, canales=False)
    e = lambda t, h: np.array(fr.p(0, v, 0.0)) + D * t + N * h  # noqa: E731
    U = np.array(fr.U)
    A, C = e(0.0, -0.055), e(L - 0.05, -0.055)
    t0, t1 = N * 0.045, D * 0.05
    quads(B, 'alb_cal', [[A + U * u0, A + U * u1, C + U * u1, C + U * u0]], None, [-N], (0.93, 0.92, 0.89, 1), 'vc', celda=celda)      # tablero pintado por debajo
    quads(B, 'alb_teja', [[A + t0 + U * u0, A + t0 + U * u1, C + t0 + t1 + U * u1, C + t0 + t1 + U * u0]], None, [N], (0.8, 0.7, 0.6, 1), 'vc', celda=celda)          # asiento entre cobijas
    quads(B, 'iron', [[C + U * u0, C + U * u1, C + U * u1 + t0, C + U * u0 + t0], [A + U * u0, C + U * u0, C + U * u0 + t0, A + U * u0 + t0],
                      [A + U * u1, C + U * u1, C + U * u1 + t0, A + U * u1 + t0]], None, [D, -U, U], NEGRO, 'vc', celda=celda)
    for u in (u0 + 0.05, u1 - 0.05):
        fs = fr.sub(u, v)
        for a, c in (((0.0, -0.09), (vuelo * 0.92, -vuelo * 0.92 * math.tan(cae) - 0.075)), ((0.0, -0.46), (vuelo * 0.80, -vuelo * 0.8 * math.tan(cae) - 0.09)), ((0.0, -0.05), (0.0, -0.52))):
            tubo(B, 'iron', [fs.p(0, a[1], a[0] + 0.012), fs.p(0, c[1], c[0] + 0.012)], 0.012, 4, celda=celda)


# ------------------------------------------------------------------------------------------------ instalaciones
def bajante(B, fr, u, v0, v1, color, celda, w=0.07, codo=True):
    q = [fr.p(u, v1, w), fr.p(u, v0 + 0.2, w)]
    if codo:
        q = [fr.p(u, v1 + 0.18, 0.16), fr.p(u, v1 + 0.02, 0.12), *q, fr.p(u, v0 + 0.09, w + 0.05), fr.p(u, v0 + 0.05, w + 0.13)]
    tubo(B, 'paint', q, 0.045, 5, color, celda=celda)
    v = v0 + 0.8
    while v < v1 - 0.2:
        caja(B, 'paint', fr, u - 0.056, u + 0.056, v, v + 0.03, 0.0, w + 0.052, tuple(0.8 * c for c in color[:3]) + (1,), 'ftlr', celda=celda)
        v += 2.3
    B.wear.append(dict(t='pipe', p=fr.p(u, v0, 0.0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), top=fr.O[1] + v1))


def contador(B, fr, u, v, celda, rnd, grande=False):
    c = rnd.choice([(0.62, 0.62, 0.59, 1), (0.50, 0.50, 0.47, 1), (0.66, 0.65, 0.60, 1)])
    w, h, f = (0.5, 0.62, 0.05) if grande else (0.21, 0.52, 0.10)
    caja(B, 'plastic', fr, u - w / 2, u + w / 2, v, v + h, 0.0, f, c, 'frltb', celda=celda)
    caja(B, 'plastic', fr, u - w / 2 + 0.02, u + w / 2 - 0.02, v + 0.02, v + h - 0.02, f, f + 0.006, tuple(1.08 * k for k in c[:3]) + (1,), 'frltb', celda=celda)
    if not grande:
        caja(B, 'plastic', fr, u - 0.05, u + 0.05, v + h * 0.55, v + h * 0.8, f + 0.006, f + 0.008, (0.09, 0.09, 0.08, 1), 'f', celda=celda)
        tubo(B, 'plastic', [fr.p(u, v + h, 0.02), fr.p(u, v + h + rnd.uniform(0.5, 1.0), 0.02)], 0.011, 4, c, celda=celda)


def tapa_agua(B, fr, u, v, celda):
    """Portezuela de fundición del contador del agua, empotrada en el zócalo."""
    caja(B, 'iron', fr, u - 0.275, u + 0.275, v, v + 0.35, 0.0, 0.034, (0.10, 0.115, 0.12, 1), 'frltb', celda=celda)
    caja(B, 'iron', fr, u - 0.245, u + 0.245, v + 0.03, v + 0.32, 0.034, 0.038, (0.13, 0.145, 0.15, 1), 'f', celda=celda)
    for s in (-1, 1):
        quads(B, 'iron', [[fr.p(u + s * 0.12 - 0.09, v + 0.175, 0.039), fr.p(u + s * 0.12, v + 0.085, 0.042), fr.p(u + s * 0.12 + 0.09, v + 0.175, 0.039), fr.p(u + s * 0.12, v + 0.265, 0.042)]],
              None, fr.W, (0.085, 0.095, 0.10, 1), 'vc', celda=celda)


def buzon(B, fr, u, v, celda, rnd, color=None):
    c = color or rnd.choice([(0.02, 0.02, 0.022, 1), (0.62, 0.61, 0.58, 1), (0.25, 0.05, 0.03, 1), (0.03, 0.10, 0.05, 1)])
    caja(B, 'paint', fr, u - 0.13, u + 0.13, v, v + 0.27, 0.0, 0.10, c, 'frlb', celda=celda)
    U = np.array(fr.U)
    P = [[fr.p(u - 0.15, v + 0.265, 0.13), fr.p(u + 0.15, v + 0.265, 0.13), fr.p(u + 0.15, v + 0.345, 0.0), fr.p(u - 0.15, v + 0.345, 0.0)]]
    quads(B, 'paint', P, None, (0, 1, 0), c, 'vc', celda=celda)
    for s in (-1, 1):
        x = u + s * 0.13
        quads(B, 'paint', [[fr.p(x, v + 0.26, 0.0), fr.p(x, v + 0.26, 0.10), fr.p(x, v + 0.275, 0.10), fr.p(x, v + 0.335, 0.0)]], None, U * s, c, 'vc', celda=celda)
    caja(B, 'paint', fr, u - 0.08, u + 0.08, v + 0.2, v + 0.212, 0.10, 0.101, (0.01, 0.01, 0.01, 1), 'f', celda=celda)


def placa_portal(B, fr, u, v, celda):
    """Azulejo del número, color crema con filete pardo. Las cifras las pone el atlas alb_rotulos (casas.ROTULOS lleva la lista)."""
    caja(B, 'paint', fr, u - 0.075, u + 0.075, v - 0.095, v + 0.095, 0.0, 0.010, (0.30, 0.13, 0.05, 1), 'frltb', celda=celda)
    caja(B, 'paint', fr, u - 0.063, u + 0.063, v - 0.083, v + 0.083, 0.010, 0.0108, (0.66, 0.58, 0.44, 1), 'f', celda=celda)


def placa_calle(B, fr, u, v, celda):
    caja(B, 'paint', fr, u - 0.27, u + 0.27, v - 0.17, v + 0.17, 0.0, 0.018, (0.67, 0.66, 0.63, 1), 'frltb', celda=celda)
    for s in (-1, 1):
        for t in (-1, 1):
            caja(B, 'iron', fr, u + s * 0.245 - 0.007, u + s * 0.245 + 0.007, v + t * 0.145 - 0.007, v + t * 0.145 + 0.007, 0.018, 0.021, (0.2, 0.2, 0.2, 1), 'f', celda=celda)


def cables(B, fr, linea, celda, rnd, n=None, muro=(1, 1, 1, 1)):
    """Mazo de cables grapado: linea [(u, v)], de un extremo a otro de la fachada, ya con sus subidas y bajadas. Media caña de dos caras.
    El mazo gordo suele estar encalado con el muro (fotos 033, 036 y 045); el suelto de encima es negro o gris."""
    n = min(2, n or rnd.choice([1, 2, 2]))
    U, V, W = (np.array(k) for k in (fr.U, fr.V, fr.W))
    for i in range(n):
        if i == 0:
            c = tuple(0.70 * k for k in muro[:3]) + (1,) if rnd.random() < 0.65 else (0.20, 0.20, 0.19, 1)
            r = rnd.uniform(0.012, 0.019)
        else:
            c = rnd.choice([(0.03, 0.03, 0.032, 1), (0.16, 0.16, 0.155, 1), (0.42, 0.41, 0.38, 1)])
            r = rnd.uniform(0.005, 0.008)
        baja = (0.0, 0.045, -0.030)[i]
        q = []
        for (ua, va), (ub, vb) in zip(linea, linea[1:]):
            m = max(1, int(abs(ub - ua) / 2.8 + 0.5))
            q += [(ua + (ub - ua) * k / m, va + (vb - va) * k / m + baja + (rnd.uniform(-0.025, 0.008) if q else 0.0)) for k in range(m)]
        q.append((linea[-1][0], linea[-1][1] + baja))
        q = np.array(q)
        t = _norm(np.gradient(q, axis=0))
        t = np.stack([-t[:, 1], t[:, 0]], 1)                                  # de través, en el plano del muro
        O, d = np.array(fr.O) + q[:, :1] * U + q[:, 1:] * V, t[:, :1] * U + t[:, 1:] * V
        w = 0.012 + 0.008 * (i % 2)
        F, A, C = O + W * (w + 2 * r), O + d * r + W * w, O - d * r + W * w
        k = lambda X: (X[:-1], X[1:])  # noqa: E731
        (f0, f1), (a0, a1), (c0, c1), (d0, d1) = k(F), k(A), k(C), k(d)
        w_ = np.broadcast_to(W, d0.shape)
        quads(B, 'plastic', np.concatenate([np.stack([f0, f1, a1, a0], 1), np.stack([f1, f0, c0, c1], 1)]), None, np.concatenate([w_ + d0, w_ - d0]), c, 'vc',
              np.concatenate([np.stack([w_, w_, d1, d0], 1), np.stack([w_, w_, -d0, -d1], 1)]), celda)


def cable_aereo(B, A, C, flecha, r, celda, color=(0.022, 0.022, 0.024, 1), seg=4):
    A, C = np.asarray(A, float), np.asarray(C, float)
    n = max(4, int(np.linalg.norm(C - A) / 0.9))
    t = np.linspace(0, 1, n + 1)[:, None]
    P = A + (C - A) * t
    P[:, 1] -= (4 * flecha * t * (1 - t))[:, 0]
    tubo(B, 'plastic', P, r, seg, color, celda=celda)


def gargola(B, fr, u, v, celda, rnd):
    L = rnd.uniform(0.28, 0.5)
    tubo(B, 'plastic', [fr.p(u, v, -0.02), fr.p(u, v - 0.03, L)], 0.035, 6, (0.42, 0.41, 0.38, 1), celda=celda)
