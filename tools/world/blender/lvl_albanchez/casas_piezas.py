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

import atlas_interiores as AI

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


def bloque(B, mat, fr, u0, u1, v0, v1, w0, w1, color, celda=None, bisel=0.006, caras='frltb', modo='vc'):
    """Como caja() pero con los cantos de delante matados: los costados se cierran hacia el frente. Los mismos triángulos y ninguna arista viva."""
    e, P, H, T = bisel, [], [], []
    p, U, V, W = fr.p, np.array(fr.U), np.array(fr.V), np.array(fr.W)
    f = [(u0 + e, v0 + e), (u1 - e, v0 + e), (u1 - e, v1 - e), (u0 + e, v1 - e)]
    a = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if 'f' in caras:
        P.append([p(*q, w1) for q in f])
        H.append(W)
        T.append(f)
    for i, (k, h) in enumerate((('b', -V), ('r', U), ('t', V), ('l', -U))):
        if k in caras:
            j = (i + 1) % 4
            P.append([p(*a[i], w0), p(*a[j], w0), p(*f[j], w1), p(*f[i], w1)])
            H.append(h + W * 0.2)
            L = math.dist(a[i], a[j])
            T.append([(0, w0), (L, w0), (L, w1), (0, w1)])
    quads(B, mat, P, T, H, color, modo, celda=celda)


def aro(B, mat, fr, u0, u1, v0, v1, g, w, color, celda, bisel=0.0, hondo=0.0, lados='brtl', modo='vc', canto=0.0):
    """Marco plano a inglete de ancho g en el plano w; con bisel, el junquillo cae `hondo` hacia el cristal; con canto, también el lomo de fuera."""
    p, U, V, W = fr.p, np.array(fr.U), np.array(fr.V), np.array(fr.W)
    k = {q: g if q in lados else 0.0 for q in 'brtl'}
    j_ = {q: bisel if q in lados else 0.0 for q in 'brtl'}
    e = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    i_ = [(u0 + k['l'], v0 + k['b']), (u1 - k['r'], v0 + k['b']), (u1 - k['r'], v1 - k['t']), (u0 + k['l'], v1 - k['t'])]
    c = [(i_[0][0] + j_['l'], i_[0][1] + j_['b']), (i_[1][0] - j_['r'], i_[1][1] + j_['b']), (i_[2][0] - j_['r'], i_[2][1] - j_['t']), (i_[3][0] + j_['l'], i_[3][1] - j_['t'])]
    P, H = [], []
    for i, (q, n) in enumerate((('b', V), ('r', -U), ('t', -V), ('l', U))):
        if q not in lados:
            continue
        j = (i + 1) % 4
        P.append([p(*e[i], w), p(*e[j], w), p(*i_[j], w), p(*i_[i], w)])
        H.append(W)
        if hondo:
            P.append([p(*i_[i], w), p(*i_[j], w), p(*c[j], w - hondo), p(*c[i], w - hondo)])
            H.append(n + W * bisel / max(hondo, 1e-4))
        if canto:
            P.append([p(*e[i], w - canto), p(*e[j], w - canto), p(*e[j], w), p(*e[i], w)])
            H.append(-n)
    quads(B, mat, P, None, H, color, modo, celda=celda)


def curva(q, r=0.08, n=2):
    """Polilínea con los codos en arco: cada vértice se cambia por n + 1 puntos de una curva que empieza a r metros de él."""
    q = [np.asarray(k, float) for k in q]
    out = [q[0]]
    for a, c, e in zip(q, q[1:], q[2:]):
        la, le = np.linalg.norm(a - c), np.linalg.norm(e - c)
        i, f = c + (a - c) * min(0.45, r / max(la, 1e-6)), c + (e - c) * min(0.45, r / max(le, 1e-6))
        for k in range(n + 1):
            t = k / n
            out.append((1 - t) ** 2 * i + 2 * t * (1 - t) * c + t * t * f)
    return np.array(out + [q[-1]])


def tubo(B, mat, linea, radio, seg=5, color=NEGRO, modo='vc', celda=None, oculto=None):
    """Tubo por una polilínea 3D (cables, barrotes curvos, bajantes), con normales suaves. oculto: dirección hacia la que no se ve (pegado al muro);
    las caras que miran del todo hacia ahí no se dibujan."""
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
    N, P, uv = q(D), q(P), q(uv)
    if oculto is not None:
        ve = N.mean(1) @ np.asarray(oculto, float) < 0.55
        N, P, uv = N[ve], P[ve], uv[ve]
    quads(B, mat, P, uv, N.mean(1), color, modo, N, celda)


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


def esquina_viva(B, mat, c, na, nb, y0, y1, r, tinte, rnd, celda, vuelo=0.0, bulto=0.012, simple=False):
    """Canto de esquina redondeado e irregular: el lomo se mueve 1-2 cm cada metro, como el enlucido hecho a mano."""
    k = 1.0 + na[0] * nb[0] + na[1] * nb[1]
    if y1 - y0 < 0.05 or k < 0.05:
        return
    ox, oz = c[0] - r * (na[0] + nb[0]) / k, c[1] - r * (na[1] + nb[1]) / k
    t0, t1 = math.atan2(na[1], na[0]), math.atan2(nb[1], nb[0])
    d = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
    if d < 0:
        t0, d = t1, -d
    m = 1 if simple else max(1, int((y1 - y0) / 1.3 + 0.5))
    ys = [y0 + (y1 - y0) * i / m for i in range(m + 1)]
    seg = 2 if simple else 3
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


def cadena(B, fr, u0, u1, v0, v1, lado, color, celda, rnd, hilada=0.066, w=0.016, diente=0.24, grupo=4, mat='alb_cal'):
    """Esquina o pilastra de ladrillo encalado: hiladas en diente de sierra, con su sombra en cada junta. `lado`: qué extremo es recto (0 u0, 1 u1, None los
    dos); por el otro engarza en el muro a dientes, unas hiladas más largas que otras."""
    n = max(1, int((v1 - v0) / hilada + 0.5))
    g = (v1 - v0) / n
    P, H, C = [], [], []
    U, V, W = np.array(fr.U), np.array(fr.V), np.array(fr.W)
    for j in range(n):
        a, c, y = u0, u1, v0 + g * j
        q = (diente if (j // grupo) % 2 else 0.0) + (rnd.uniform(-0.02, 0.035) if lado is not None else 0.0)
        if lado == 0:
            c -= q
        elif lado == 1:
            a += q
        d, k = rnd.uniform(-0.003, 0.004), rnd.uniform(0.90, 1.0)
        P += [[fr.p(a, y, w + d), fr.p(c, y, w + d), fr.p(c, y + g, w * 0.3), fr.p(a, y + g, w * 0.3)], [fr.p(a, y, 0.0), fr.p(c, y, 0.0), fr.p(c, y, w + d), fr.p(a, y, w + d)]]
        H += [W + V * 0.35, -V]
        t = tuple(min(1.0, x * k) for x in color[:3]) + (1.0,)
        C += [t, tuple(x * 0.72 for x in t[:3]) + (1.0,)]
    for c in sorted(set(C)):
        i = [k for k, x in enumerate(C) if x == c]
        quads(B, mat, [P[k] for k in i], None, [H[k] for k in i], c, 'vc', celda=celda)


def arco(B, mat, fr, o, fondo, tinte, celda, rebajado=False, seg=10):
    """Vuelve de arco un hueco rectangular: las enjutas en el plano del muro y el intradós. Lo de dentro sigue siendo recto y queda detrás."""
    R = o.w / 2
    f = min(o.h * 0.45, R if not rebajado else o.w * 0.17)
    r = (R * R + f * f) / (2 * f)
    t = math.asin(min(1.0, R / r))
    q = [(o.uc + r * math.sin(-t + 2 * t * i / seg), o.v1 - r + r * math.cos(-t + 2 * t * i / seg)) for i in range(seg + 1)]
    p, W = fr.p, np.array(fr.W)
    P = []
    for i in range(seg):
        a, c = q[i], q[i + 1]
        P.append([p(*a), p(*c), p(c[0], o.v1), p(a[0], o.v1)])
    quads(B, mat, P, [[(fr.u0 + u, v) for u, v in (q[i], q[i + 1], (q[i + 1][0], o.v1), (q[i][0], o.v1))] for i in range(seg)], W, tinte, 'vc', celda=celda)
    I = [[p(*q[i], -fondo), p(*q[i + 1], -fondo), p(*q[i + 1]), p(*q[i])] for i in range(seg)]
    quads(B, mat, I, None, [(np.array(fr.U) * (o.uc - (q[i][0] + q[i + 1][0]) / 2) + np.array(fr.V) * (o.v1 - r - (q[i][1] + q[i + 1][1]) / 2)) for i in range(seg)], tinte, 'vc', celda=celda)
    return q


def mancha(B, fr, u0, u1, v0, v1, mat, tinte, celda, rnd, w=0.008, ondas=(0, 0, 1, 0), huecos=(), bloques=False):
    """Parche de otro material sobre el paño (cemento donde se cayó la cal, bloque visto): polígono de borde irregular por los lados que digan `ondas` (b, r, t, l)."""
    e = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    A = []
    for i in range(4):
        a, c = np.array(e[i]), np.array(e[(i + 1) % 4])
        L = float(np.hypot(*(c - a)))
        n = max(1, int(L / 0.17)) if ondas[i] else 1
        fa, fb = rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)
        N = np.array((-(c - a)[1], (c - a)[0])) / max(L, 1e-6)
        for k in range(n):
            q = a + (c - a) * k / n
            t = L * k / n
            A.append(tuple(float(x) for x in (q + N * (0.06 + 0.055 * math.sin(t * 1.9 + fa) + 0.028 * math.sin(t * 5.3 + fb) + rnd.uniform(-0.022, 0.022) if ondas[i] and k else 0.0))))
    pts, tris = b.triangula([A] + [[(o.u0, o.v0), (o.u1, o.v0), (o.u1, o.v1), (o.u0, o.v1)] for o in huecos])
    b.malla(B, mat, [fr.p(q[0], q[1], w) for q in pts], tris, [(fr.u0 + q[0], q[1]) for q in pts], tinte, 'vc', celda=celda)
    if bloques:                                                                # llagas y tendeles del bloque de 40 x 20
        P, c = [], tuple(x * 0.62 for x in tinte[:3]) + (1.0,)
        v, j = v0 + 0.2, 0
        fuera = lambda u, y: any(o.u0 - 0.02 < u < o.u1 + 0.02 and o.v0 - 0.02 < y < o.v1 + 0.02 for o in huecos)  # noqa: E731
        while v < v1 + 0.19:
            u, y = u0 + (0.2 if j % 2 else 0.4), v - 0.2
            if v < v1 - 0.05:
                x = u0 + 0.03
                for h in sorted([(o.u0, o.u1) for o in huecos if o.v0 < v < o.v1] + [(u1 - 0.03, u1)]):
                    if h[0] - x > 0.05:
                        P.append([fr.p(x, v - 0.006, w + 0.003), fr.p(h[0], v - 0.006, w + 0.003), fr.p(h[0], v + 0.006, w + 0.003), fr.p(x, v + 0.006, w + 0.003)])
                    x = h[1]
            while u < u1 - 0.05:
                if not fuera(u, y + 0.1) and y + 0.2 < v1:
                    P.append([fr.p(u - 0.006, y, w + 0.003), fr.p(u + 0.006, y, w + 0.003), fr.p(u + 0.006, y + 0.2, w + 0.003), fr.p(u - 0.006, y + 0.2, w + 0.003)])
                u += 0.4
            v, j = v + 0.2, j + 1
        quads(B, 'paint', P, None, fr.W, c, 'vc', celda=celda)


def baranda_real(B, fr, u0, u1, v0, v1, w, tipo, color, celda, paso=0.12):
    """Cierre medido en una foto sobre un pretil bajo: barrotes | rombo | pasamanos | friso | malla | tubo | tablas."""
    if tipo == 'tablas':
        n = max(2, int((v1 - v0) / 0.17 + 0.5))
        for i in range(n):
            y = v0 + 0.05 + (v1 - v0 - 0.05) * i / n
            caja(B, 'paint', fr, u0, u1, y, y + (v1 - v0) / n - 0.045, w - 0.012, w + 0.012, color, 'fktb', celda=celda)
        for u in np.linspace(u0 + 0.05, u1 - 0.05, max(2, int((u1 - u0) / 1.5 + 1.5))):
            caja(B, 'paint', fr, u - 0.025, u + 0.025, v0, v1 - 0.02, w - 0.05, w - 0.012, color, 'lrk', celda=celda)
        return
    g = 0.022
    vs = {'pasamanos': (v0 + 0.09, v1 - 0.17, v1), 'friso': (v0 + 0.08, v1 - 0.16, v1), 'malla': (v0 + 0.05, v1), 'tubo': (v0 + (v1 - v0) * 0.45, v1)}.get(tipo, (v0 + 0.08, v1))
    for v in vs:
        caja(B, 'iron', fr, u0, u1, v - 0.02 if v == v1 else v - 0.010, v if v == v1 else v + 0.010, w - 0.018, w + 0.018, color, 'fktb', celda=celda)
    m = max(1, int((u1 - u0) / 1.6 + 0.5))
    for i in range(m + 1):
        u = min(max(u0 + (u1 - u0) * i / m, u0 + g), u1 - g)
        caja(B, 'iron', fr, u - 0.016, u + 0.016, v0, v1 - 0.02, w - 0.016, w + 0.016, color, 'fklr', celda=celda)
    if tipo == 'tubo':
        return
    if tipo == 'malla':
        P, h, p = [], vs[1] - vs[0], 0.13
        for s in (1, -1):
            u = u0 - h
            while u < u1:
                a, c = max(u0, u), min(u1, u + h)
                if c - a > 0.03:
                    ya, yc = vs[0] + (a - u), vs[0] + (c - u)
                    if s < 0:
                        ya, yc = vs[1] - (a - u), vs[1] - (c - u)
                    d = 0.003
                    P.append([fr.p(a, ya - d, w), fr.p(c, yc - d, w), fr.p(c, yc + d, w), fr.p(a, ya + d, w)])
                u += p
        quads(B, 'iron', P, None, fr.W, (0.32, 0.33, 0.33, 1), 'vc', celda=celda)
        quads(B, 'iron', [q[::-1] for q in P], None, [-x for x in fr.W], (0.32, 0.33, 0.33, 1), 'vc', celda=celda)
        return
    top = vs[-2] if len(vs) > 2 else v1 - 0.02
    n = max(2, int((u1 - u0) / paso + 0.5))
    U, W = np.array(fr.U), np.array(fr.W)
    P, H = [], []
    for i in range(1, n):
        u = u0 + (u1 - u0) * i / n
        a, c, d = (u, w + 0.008), (u + 0.0075, w - 0.006), (u - 0.0075, w - 0.006)
        for (p, q, h) in ((a, c, W + U), (d, a, W - U), (c, d, -W)):
            P.append([fr.p(p[0], v0 + 0.08, p[1]), fr.p(q[0], v0 + 0.08, q[1]), fr.p(q[0], top, q[1]), fr.p(p[0], top, p[1])])
            H.append(h)
        if tipo == 'friso' and i % 2:                                          # aspas del friso
            for s in (1, -1):
                P.append([fr.p(u - paso, (top if s > 0 else v1 - 0.03) - 0.005, w), fr.p(u + paso, (v1 - 0.03 if s > 0 else top) - 0.005, w), fr.p(u + paso, (v1 - 0.03 if s > 0 else top) + 0.005, w), fr.p(u - paso, (top if s > 0 else v1 - 0.03) + 0.005, w)])
                H.append(W)
    quads(B, 'iron', P, None, H, color, 'vc', celda=celda)
    if tipo == 'rombo':
        c, y, k = (u0 + u1) / 2, (v0 + v1) / 2 + 0.03, min(0.21, (v1 - v0) * 0.32)
        q = [(c, y - k), (c + k * 0.8, y), (c, y + k), (c - k * 0.8, y), (c, y - k)]
        for a, d in zip(q, q[1:]):
            _barra(B, fr, *a, *d, w + 0.012, 0.012, color, celda)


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


def _patillas(B, fr, u0, u1, v0, v1, w, color, celda, cerca=False):
    """Las cuatro garras de la reja: barra hasta el muro, su pletina atornillada y, arriba, el remate de los montantes."""
    for u, s in ((u0, -1), (u1, 1)):
        for v in (v0 + 0.13, v1 - 0.13):
            caja(B, 'iron', fr, u - 0.008, u + 0.008, v - 0.012, v + 0.012, -0.01, w, color, 'lrt' if cerca else 'lr', celda=celda)
            if cerca:
                caja(B, 'iron', fr, u - 0.026, u + 0.026, v - 0.034, v + 0.034, 0.0, 0.006, color, 'f' if s < 0 else 'fl', celda=celda)
        if cerca and w > 0.05:                                            # remate: punta de lanza sobre el montante
            n0, n1 = np.array(fr.W) - np.array(fr.U), np.array(fr.W) + np.array(fr.U)
            quads(B, 'iron', [[fr.p(u - 0.008, v1 - 0.03, w - 0.008), fr.p(u, v1 - 0.03, w), fr.p(u, v1 + 0.032, w + 0.006), fr.p(u - 0.016, v1 + 0.032, w - 0.008)],
                              [fr.p(u, v1 - 0.03, w), fr.p(u + 0.008, v1 - 0.03, w - 0.008), fr.p(u + 0.016, v1 + 0.032, w - 0.008), fr.p(u, v1 + 0.032, w + 0.006)],
                              [fr.p(u - 0.016, v1 + 0.032, w - 0.008), fr.p(u, v1 + 0.032, w + 0.006), fr.p(u, v1 + 0.095, w - 0.007), fr.p(u - 0.002, v1 + 0.093, w - 0.009)],
                              [fr.p(u, v1 + 0.032, w + 0.006), fr.p(u + 0.016, v1 + 0.032, w - 0.008), fr.p(u + 0.002, v1 + 0.093, w - 0.009), fr.p(u, v1 + 0.095, w - 0.007)]], None,
                  [n0, n1, n0, n1], color, celda=celda)


def reja(B, fr, o, tipo, rnd, celda, color=NEGRO, vuelo=0.11, cerca=False):
    """Rejas del pueblo (fotos 025, 026, 028, 032, 036, 045, 047 y L2-002). Vuelan `vuelo` y se agarran al muro en cuatro puntos."""
    m = 0.07 if tipo != 'dentro' else 0.0
    u0, u1, v0, v1 = o.u0 - m, o.u1 + m, o.v0 - m, o.v1 + m
    w, W, H = vuelo, u1 - u0, v1 - v0
    tol = 0.0025 if cerca else 0.008                                      # flecha de las volutas: con más, de cerca se cuentan los lados
    if tipo in DIBUJOS['rejas']:                                          # medida en una foto: su dibujo exacto
        q = _mas_parecido(DIBUJOS['rejas'][tipo], W, H)
        w = {'panza': 0.20, 'vertical_volada': 0.16, 'recta_embutida': -0.03}.get(tipo, vuelo)
        if tipo == 'recta_embutida':
            # los hierros entran en la obra: el hueco se abre unos centímetros hacia fuera por el canto romo
            g, W, H = 0.05, o.u1 - o.u0, o.v1 - o.v0
            for t in q['trazos']:
                if t[0] == 'h':
                    y = o.v0 + t[1] * H / float(q['alto'])
                    _barra(B, fr, o.u0 - g, y, o.u1 + g, y, w + 0.004, 0.016, color, celda)
                elif t[0] == 'v':
                    x = o.u0 + t[1] * W / float(q['ancho'])
                    _barra(B, fr, x, o.v0 - g, x, o.v1 + g, w, SECCION['b'], color, celda)
            return
        if q.get('panza_v'):
            p0, kv = float(q['panza_v'][0]), H / float(q['alto'])
            baja = [t for t in q['trazos'] if t[0] == 'v' and t[3] <= p0 + 1e-6 or t[0] == 'n' and t[2] < p0]
            resto = [t for t in q['trazos'] if t not in baja]
            sube = [['v', t[1], 0.0, p0 + 0.012, t[-1]] if t[0] == 'v' else t for t in baja]      # del alféizar al suelo de la jaula, sin cortes
            trazos(B, fr, dict(q, trazos=sube), u0, u1, v0, v1, -0.05, color, celda, tol)
            trazos(B, fr, dict(q, trazos=resto), u0, u1, v0, v1, w, color, celda, tol)
            y, ku = v0 + p0 * kv, W / float(q['ancho'])
            _barra(B, fr, u0, y, u1, y, -0.046, 0.021, color, celda)          # travesaño del que cuelgan los barrotes de abajo
            for t in q['trazos']:                                         # el suelo de la jaula y sus costados vuelven al muro
                if t[0] == 'v' and t not in baja:
                    x = u0 + t[1] * ku
                    quads(B, 'iron', [[fr.p(x - 0.008, y, -0.058), fr.p(x + 0.008, y, -0.058), fr.p(x + 0.008, y, w), fr.p(x - 0.008, y, w)]] * 2, None, [(0, 1, 0), (0, -1, 0)], color, 'vc', celda=celda)
            for x in (u0, u1):
                for i in range(1, 5):
                    yy = y + (v1 - y) * i / 5
                    quads(B, 'iron', [[fr.p(x, yy - 0.007, 0.0), fr.p(x, yy - 0.007, w), fr.p(x, yy + 0.007, w), fr.p(x, yy + 0.007, 0.0)]] * 2, None, [np.array(fr.U), -np.array(fr.U)], color, 'vc', celda=celda)
            _patillas(B, fr, u0, u1, y, v1, w, color, celda, cerca)
            return
        trazos(B, fr, q, u0, u1, v0, v1, w, color, celda, tol)
        _patillas(B, fr, u0, u1, v0, v1, w, color, celda, cerca)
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
                cinta_plana(B, fr, voluta(cu + s * 0.045, vv, 0.045, 1.2, g, s if g > 0 else -s, 13 if cerca else 9), 0.011, w, color, celda)
        caja(B, 'iron', fr, cu - 0.016, cu + 0.016, (v0 + v1) / 2 - 0.022, (v0 + v1) / 2 + 0.022, w - 0.014, w + 0.007, color, 'frltb' if cerca else 'f', celda=celda)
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
    _patillas(B, fr, u0, u1, v0, v1, w, color, celda, cerca)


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


def baranda_balcon(B, fr, u0, u1, w1, v, alto, tipo, rnd, celda, color=NEGRO, w0=0.0, paso=0.135, alta=False):
    """Barandilla de balcón: frente en w1 y costados hasta el muro (alta: se mira desde la calle, sin las caras de arriba). tipo: barrotes | nudos | volutas | panzuda | corazones."""
    t = v + alto
    if tipo == 'balaustrada_de_marmol':
        balaustrada(B, fr, u0, u1, w0, w1, v, t, MARMOL, celda)
        return
    if tipo in DIBUJOS['balcones']:                                      # medida en una foto: frente exacto y costados con sus barrotes
        q = _mas_parecido(DIBUJOS['balcones'][tipo], u1 - u0, alto)
        trazos(B, fr, q, u0, u1, v, t, w1 - 0.006, color, celda, 0.004 if paso < 0.15 else 0.014)
        tipo = {'panzudo': 'panzuda'}.get(tipo, 'costados')
    alta = alta or paso > 0.15
    caja(B, 'iron', fr, u0 - 0.012, u1 + 0.012, t - 0.022, t, w1 - 0.03, w1 + 0.012, color, 'fbk' if alta else 'frltbk', celda=celda)
    ab = v + 0.08
    caja(B, 'iron', fr, u0, u1, ab, ab + 0.02, w1 - 0.018, w1, color, 'fbk' if alta else 'ftbk', celda=celda)
    for u, s in ((u0, -1), (u1, 1)):
        caja(B, 'iron', fr, u - 0.012, u + 0.012, t - 0.022, t, w0, w1, color, 'lrb' if alta else 'lrtb', celda=celda)
        caja(B, 'iron', fr, u - 0.008, u + 0.008, ab, ab + 0.02, w0, w1, color, 'lr' if alta else 'lrt', celda=celda)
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
            if q >= len(lisos) and not alta:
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
                    cinta_plana(B, fw, voluta(c + s * 0.052, ab + 0.11, 0.05, 1.05, 0.0 if s > 0 else math.pi, s, 11), 0.012, 0.0, color, celda)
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
        for (p, q, h) in ((a, c, W + U), (d, a, W - U), (c, d, -W)) if paso < 0.19 else ((d, c, W), (c, d, -W)):
            P.append([fr.p(p[0], v0 + 0.08, p[1]), fr.p(q[0], v0 + 0.08, q[1]), fr.p(q[0], v1 - 0.02, q[1]), fr.p(p[0], v1 - 0.02, p[1])])
            H.append(h)
    quads(B, 'iron', P, None, H, color, 'vc', celda=celda)


def alfeizar(B, fr, o, celda, tipo, fondo, caras='frltb', cerca=False):
    """Repisa: marmol (losa fina que vuela), teja (terracota) u obra (encalada, sin vuelo). De cerca cae hacia fuera y lleva su goterón por debajo."""
    if tipo not in ('marmol', 'teja'):
        return
    g, vu, c = (0.032, 0.045, MARMOL) if tipo == 'marmol' else (0.030, 0.050, (0.42, 0.17, 0.09, 1))
    a, e, v = o.u0 - 0.05, o.u1 + 0.05, o.v0
    if not cerca:
        caja(B, 'paint', fr, a, e, v - g, v, -fondo, vu, c, caras, celda=celda)
        return
    p, U, V, W = fr.p, np.array(fr.U), np.array(fr.V), np.array(fr.W)
    q = [(-fondo, v + 0.008), (vu - 0.007, v - 0.002), (vu, v - 0.009), (vu, v - g), (vu - 0.014, v - g), (vu - 0.017, v - g + 0.009), (vu - 0.026, v - g + 0.009), (vu - 0.029, v - g), (0.0, v - g)]
    n = [V, V + W, W, -V, W, -V, -W, -V]
    P = [[p(a, s[1], s[0]), p(e, s[1], s[0]), p(e, t[1], t[0]), p(a, t[1], t[0])] for s, t in zip(q, q[1:])]
    for u, s in ((a, -U), (e, U)):
        P.append([p(u, v - g, 0.0), p(u, v - g, vu), p(u, v - 0.006, vu), p(u, v + 0.004, 0.0)])
        n.append(s)
    quads(B, 'paint', P, None, n, c, 'vc', celda=celda)


def id_vidrio(rnd, visillo=None, abierto=True):
    """Alfa de «glass»: elige qué pinta el sombreador detrás del cristal (materials.js, windowNode): visillo corrido, a medio abrir o la habitación oscura."""
    if not visillo:
        return rnd.uniform(0.02, 0.38)
    k = rnd.random()
    return rnd.uniform(0.43, 0.52) if k < 0.35 else rnd.uniform(0.58, 0.66) if k < 0.6 or not abierto else rnd.uniform(0.69, 0.78)


def vidrio(B, fr, u0, u1, v0, v1, w, celda, k, claro=False):
    """Un cristal. k: ver id_vidrio; claro: transparente (material shopglass), para los que llevan habitación de verdad detrás."""
    quads(B, 'shopglass' if claro else 'glass', [[fr.p(u0, v0, w), fr.p(u1, v0, w), fr.p(u1, v1, w), fr.p(u0, v1, w)]],
          [[(0, 0), (1, 0), (1, 1), (0, 1)]], fr.W, (1, 1, 1, k), 'nb', celda=celda)


PAREDES = [(0.66, 0.62, 0.53), (0.62, 0.60, 0.56), (0.60, 0.50, 0.36), (0.48, 0.54, 0.50), (0.60, 0.46, 0.38), (0.52, 0.56, 0.60)]
MUEBLES = [(0.16, 0.075, 0.035), (0.10, 0.05, 0.028), (0.28, 0.16, 0.08), (0.40, 0.36, 0.30)]


def lamina(B, nombre, fr, u, v, w, k, celda, ancho=None, rug=0.5, parte=(0, 0, 1, 1)):
    """Una celda del atlas «estancias» (cuadros, libros, calendario… de tools/world/atlas_interiores.py) en el plano w de un interior, con su penumbra k."""
    W, H = AI.medida(nombre)
    W, H = W * (parte[2] - parte[0]), H * (parte[3] - parte[1])
    a = (ancho or W) / 2
    h = a * H / W
    x0, y0, x1, y1 = AI.uv(nombre, *parte)
    quads(B, 'estancias', [[fr.p(u - a, v - h, w), fr.p(u + a, v - h, w), fr.p(u + a, v + h, w), fr.p(u - a, v + h, w)]], [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], fr.W, (k, k, k * 0.96, rug), 'nb', celda=celda)
    return a, h


CUADROS = ('cuadro_marina', 'cuadro_huerta', 'cuadro_bodegon', 'cuadro_pueblo', 'foto_boda', 'cuadro_retrato')


def estancia(B, fr, o, w, fondo, margen, suelo, rnd, celda, clase='salon', tela=None, cinta=None):
    """Lo que se ve por un cristal o por una puerta abierta: paredes, techo, suelo y los muebles justos, en penumbra. No cuesta mallas: va en «flat» sin
    hornear (modo nb), con la luz pintada por vértices (más clara junto al hueco y casi nada al fondo).
    w: plano del que arranca hacia dentro; margen: cuánto se ensancha a cada lado; clase: salon | cocina | alcoba | zaguan."""
    p, U, V, W = fr.p, np.array(fr.U), np.array(fr.V), np.array(fr.W)
    a, c, y0, y1, z0 = o.u0 - margen[0], o.u1 + margen[1], suelo, o.v1 + 0.16, w - fondo
    zag = clase == 'zaguan'
    kc, kf = (0.34, 0.12) if zag else (0.20, 0.060)                        # luz junto al hueco y al fondo
    t = rnd.choice(PAREDES[:3] if zag else PAREDES)
    tono = lambda q, *k: [(q[0] * s, q[1] * s, q[2] * s, 0.85) for s in k]  # noqa: E731
    P = [[p(a, y0, z0), p(c, y0, z0), p(c, y1, z0), p(a, y1, z0)], [p(a, y0, w), p(a, y0, z0), p(a, y1, z0), p(a, y1, w)], [p(c, y0, z0), p(c, y0, w), p(c, y1, w), p(c, y1, z0)],
         [p(a, y1, z0), p(c, y1, z0), p(c, y1, w), p(a, y1, w)]]
    C = [tono(t, kf * 1.2, kf * 1.2, kf * 0.75, kf * 0.75), tono(t, kc, kf * 1.2, kf * 0.75, kc * 0.5), tono(t, kf * 1.2, kc, kc * 0.5, kf * 0.75), tono((0.7, 0.68, 0.64), kf * 0.7, kf * 0.7, kc * 0.6, kc * 0.6)]
    H = [W, U, -U, -V]
    s = rnd.choice([(0.42, 0.24, 0.16), (0.46, 0.42, 0.36), (0.36, 0.33, 0.30)])
    if zag:                                                               # solería a cuadros
        n, m = max(3, int((c - a) / 0.33 + 0.5)), max(3, int(fondo / 0.33 + 0.5))
        s2 = rnd.choice([(0.55, 0.52, 0.46), (0.16, 0.10, 0.08), (0.50, 0.40, 0.26)])
        for i in range(n):
            for j in range(m):
                x0, x1, r0, r1 = a + (c - a) * i / n, a + (c - a) * (i + 1) / n, w - fondo * j / m, w - fondo * (j + 1) / m
                k0, k1 = kc * 1.5 + (kf - kc * 1.5) * j / m, kc * 1.5 + (kf - kc * 1.5) * (j + 1) / m
                P.append([p(x0, y0, r0), p(x1, y0, r0), p(x1, y0, r1), p(x0, y0, r1)])
                C.append([(*q[:3], 0.35) for q in tono(s if (i + j) % 2 else s2, k0, k0, k1, k1)])
                H.append(V)
    else:
        P.append([p(a, y0, w), p(c, y0, w), p(c, y0, z0), p(a, y0, z0)])
        C.append(tono(s, kc * 1.5, kc * 1.5, kf, kf))
        H.append(V)
    quads(B, 'flat', P, None, H, np.array(C), 'nb', celda=celda)

    def caj(u0, u1, v0, v1, w0, w1, q, k, caras='frlt'):
        caja(B, 'flat', fr, u0, u1, v0, v1, w0, w1, (q[0] * k, q[1] * k, q[2] * k, 0.5), caras, 'nb', celda)
    L, mu, x = c - a, rnd.choice(MUEBLES), rnd.random()
    k = kf + (kc - kf) * 0.25
    if zag:                                                               # zócalo de azulejo, puerta interior con vidrio, cuadro
        z1, az = y0 + 1.12, rnd.choice([(0.20, 0.30, 0.38), (0.42, 0.40, 0.33), (0.18, 0.32, 0.24), (0.45, 0.26, 0.14)])
        e = 0.012
        quads(B, 'flat', [[p(a, y0, z0 + e), p(c, y0, z0 + e), p(c, z1, z0 + e), p(a, z1, z0 + e)], [p(a + e, y0, w), p(a + e, y0, z0), p(a + e, z1, z0), p(a + e, z1, w)],
                          [p(c - e, y0, z0), p(c - e, y0, w), p(c - e, z1, w), p(c - e, z1, z0)]], None, [W, U, -U],
              np.array([[(*q[:3], 0.2) for q in r] for r in (tono(az, kf, kf, kf, kf), tono(az, kc, kf, kf, kc), tono(az, kf, kc, kc, kf))]), 'nb', celda=celda)
        m, g = (a + c) / 2 + rnd.uniform(-0.1, 0.1) * L, min(0.42, L * 0.36)
        caj(m - g, m + g, y0, y0 + 2.05, z0, z0 + 0.06, mu, k * 1.6)
        for i in (0, 1):                                                  # sus vidrios: la luz del patio de detrás
            caj(m - g + 0.07, m + g - 0.07, y0 + 0.95 + 0.52 * i, y0 + 1.40 + 0.52 * i, z0 + 0.06, z0 + 0.064, (0.75, 0.78, 0.72), 0.42, 'f')
        caj(m - g + 0.07, m + g - 0.07, y0 + 0.16, y0 + 0.84, z0 + 0.06, z0 + 0.075, mu, k * 2.0, 'frltb')
        s = a if m - g - a > c - m - g else c                             # un cuadro en la pared larga, a la altura de los ojos
        fl = type(fr)(fr.p(s, 0.0, 0.0), tuple(W * (-1 if s == a else 1)), tuple(V), tuple(U * (1 if s == a else -1)))
        q = rnd.choice(('cuadro_huerta', 'cuadro_pueblo', 'cuadro_marina', 'calendario', 'plato_b'))
        x = (-1 if s == a else 1) * (w - fondo * rnd.uniform(0.45, 0.62))
        e, h = AI.medida(q)[0] / 2, AI.medida(q)[1] / 2
        if q.startswith('cuadro'):
            caja(B, 'flat', fl, x - e - 0.035, x + e + 0.035, y0 + 1.62 - h - 0.035, y0 + 1.62 + h + 0.035, 0.0, 0.018, (0.12 * kc, 0.07 * kc, 0.04 * kc, 0.4), 'frlt', 'nb', celda)
        lamina(B, q, fl, x, y0 + 1.62, 0.022 if q.startswith('cuadro') else 0.006, kc * 0.75, celda)
        return
    if clase == 'cocina':                                                 # muebles altos, campana y alicatado
        quads(B, 'flat', [[p(a, y0 + 0.9, z0 + 0.01), p(c, y0 + 0.9, z0 + 0.01), p(c, y0 + 1.5, z0 + 0.01), p(a, y0 + 1.5, z0 + 0.01)]], None, W, (0.62 * k, 0.62 * k, 0.58 * k, 0.15), 'nb', celda=celda)
        for i in range(3):
            caj(a + L * i / 3 + 0.01, a + L * (i + 1) / 3 - 0.01, y0 + 1.5, y0 + 2.12, z0, z0 + 0.33, mu if x < 0.6 else (0.6, 0.58, 0.52), k * 1.3, 'fb')
        caj(a, c, y0 + 0.84, y0 + 0.90, z0, z0 + 0.60, (0.5, 0.48, 0.44), k * 1.6, 'ft')
        caj(a + L * 0.3, a + L * 0.3 + 0.14, y0 + 0.90, y0 + 1.16, z0 + 0.2, z0 + 0.34, (0.55, 0.10, 0.06), k * 1.5)
        lamina(B, 'latas_b' if x < 0.5 else 'botes', fr, a + L * 0.62, y0 + 0.97, z0 + 0.3, k * 1.5, celda, min(0.9, L * 0.5))
        lamina(B, 'calendario', fr, a + L * 0.12, y0 + 1.22, z0 + 0.02, k * 1.5, celda)
    elif clase == 'alcoba':                                               # armario y cabecero
        u = a if x < 0.5 else c - min(1.0, L * 0.45)
        caj(u, u + min(1.0, L * 0.45), y0, y0 + 2.05, z0, z0 + 0.55, mu, k * 1.4)
        caj(u + min(1.0, L * 0.45) / 2 - 0.006, u + min(1.0, L * 0.45) / 2 + 0.006, y0 + 0.1, y0 + 2.0, z0 + 0.55, z0 + 0.553, (0.02, 0.01, 0.01), k, 'f')
    else:                                                                 # aparador con su espejo y estantería
        caj(a + L * 0.15, a + L * 0.62, y0, y0 + 0.95, z0, z0 + 0.42, mu, k * 1.5)
        caj(a + L * 0.68, a + L * 0.95, y0, y0 + 1.9, z0, z0 + 0.32, mu, k * 1.2)
        q = min(0.5, L * 0.25 / 1.1)                                       # los libros de cada balda
        for i in range(3):
            lamina(B, 'libros_b' if (i + int(x * 9)) % 2 else 'libros_a', fr, a + L * 0.815, y0 + 0.86 + 0.36 * i, z0 + 0.324, k * 1.5, celda, L * 0.25, parte=(0.45 * (i % 2), 0, 0.45 * (i % 2) + q, 1))
        if x > 0.6:
            lamina(B, 'tele', fr, a + L * 0.385, y0 + 1.22, z0 + 0.25, k * 0.9, celda, 0.8, 0.15)
            caj(a + L * 0.385 - 0.42, a + L * 0.385 + 0.42, y0 + 0.95, y0 + 1.47, z0 + 0.2, z0 + 0.248, (0.02, 0.02, 0.02), 1.0, 'frlt')
    if clase != 'cocina' and not (clase == 'salon' and x > 0.6):
        q = rnd.choice(CUADROS)
        u, v = a + L * rnd.uniform(0.32, 0.45), y0 + 1.60
        e, h = (d / 2 for d in AI.medida(q))
        caj(u - e - 0.035, u + e + 0.035, v - h - 0.035, v + h + 0.035, z0, z0 + 0.03, (0.35, 0.22, 0.09), k * 1.8, 'frltb')
        lamina(B, q, fr, u, v, z0 + 0.032, k * 2.0, celda)
    if x > 0.45 and fondo > 0.9:                                          # lámpara de techo
        u, z_ = (a + c) / 2 + rnd.uniform(-0.15, 0.15), w - fondo * 0.55
        caj(u - 0.004, u + 0.004, y1 - 0.42, y1, z_ - 0.004, z_ + 0.004, (0.05, 0.05, 0.05), 0.4, 'f')
        g = [i * math.pi / 3 for i in range(7)]                            # tulipa
        quads(B, 'flat', [[p(u + 0.17 * math.cos(i), y1 - 0.58, z_ + 0.17 * math.sin(i)), p(u + 0.17 * math.cos(j), y1 - 0.58, z_ + 0.17 * math.sin(j)),
                           p(u + 0.05 * math.cos(j), y1 - 0.42, z_ + 0.05 * math.sin(j)), p(u + 0.05 * math.cos(i), y1 - 0.42, z_ + 0.05 * math.sin(i))] for i, j in zip(g, g[1:])], None,
              [U * math.cos(i + 0.5) + W * math.sin(i + 0.5) for i in g[:-1]], (0.62 * kc, 0.52 * kc, 0.34 * kc, 0.5), 'nb', celda=celda)
    if tela:                                                              # cortinas recogidas a los lados, con sus pliegues
        P, H, C = [], [], []
        for s, m in ((-1, rnd.uniform(0.18, 0.30)), (1, rnd.uniform(0.18, 0.30))):
            x0 = o.u0 - 0.05 if s < 0 else o.u1 + 0.05
            an, n = (o.u1 - o.u0) * m + 0.05, 5
            for i in range(n):
                u0, u1 = x0 - s * an * i / n, x0 - s * an * (i + 1) / n
                r0, r1 = (w - 0.10, w - 0.055) if i % 2 else (w - 0.055, w - 0.10)
                ab = an * 0.16 * s                                        # por abajo se abre un poco
                P.append([p(u0 + ab * i / n, o.v0 - 0.1, r0), p(u1 + ab * (i + 1) / n, o.v0 - 0.1, r1), p(u1, o.v1 + 0.02, r1), p(u0, o.v1 + 0.02, r0)])
                H.append(W)
                q = 0.36 if i % 2 else 0.27
                C.append([(tela[0] * q * f, tela[1] * q * f, tela[2] * q * f, 0.8) for f in (1.0, 1.0, 0.62, 0.62)])
        quads(B, 'flat', P, None, H, np.array(C), 'nb', celda=celda)
    if cinta:                                                             # la cinta de la persiana, por dentro, junto a la jamba
        u = o.u0 + 0.035 if cinta < 0 else o.u1 - 0.035
        caj(u - 0.011, u + 0.011, o.v0 - 0.1, o.v1, w - 0.03, w - 0.028, (0.55, 0.52, 0.45), 0.35, 'f')


def _ventana(B, fr, o, d, color, persiana, col_pers, rnd, celda, hojas, visillo, peana, mat, sala):
    """La ventana que se ve a un palmo: cerco, hojas con su junquillo achaflanado y tapajuntas, guías de persiana y último listón con sus topes.
    d: plano del fondo; sala: hay una habitación de verdad detrás (estancia), así que el cristal es transparente."""
    u0, u1, v0, v1 = o.u0, o.u1, o.v0, o.v1
    guias = persiana is not None
    ec = persiana or 0.0
    vp = v1 - (v1 - v0) * ec
    if vp > v0 + 0.05:
        lad = 'brl' if ec > 0.03 else 'brtl'
        g, h = 0.040, 0.050
        aro(B, mat, fr, u0, u1, v0, vp, g, d + 0.055, color, celda, 0.0, 0.013, lad)
        a, c, y0, y1 = u0 + g, u1 - g, v0 + g, vp - (g if 't' in lad else 0.0)
        k = id_vidrio(rnd, visillo)
        for i in range(hojas):
            x0, x1 = a + (c - a) * i / hojas, a + (c - a) * (i + 1) / hojas
            aro(B, mat, fr, x0, x1, y0, y1, h, d + 0.042, color, celda, 0.011, 0.018, lad)
            z0, z1 = y0 + h + 0.011, y1 - (h + 0.011 if 't' in lad else 0.0)
            if peana and v0 + peana + 0.12 < z1:                          # tablero ciego de abajo, con su plafón
                zp = v0 + peana
                bloque(B, mat, fr, x0 + h, x1 - h, y0 + h, zp - 0.03, d + 0.024, d + 0.034, color, celda, 0.03)
                caja(B, mat, fr, x0 + h, x1 - h, zp - 0.03, zp + 0.03, d + 0.024, d + 0.042, color, 'ftb', celda=celda)
                z0 = zp + 0.03
            if z1 - z0 > 0.04:
                vidrio(B, fr, x0 + h + 0.011, x1 - h - 0.011, z0, z1, d + 0.024, celda, rnd.uniform(0.1, 0.5) if sala else k, sala)
        for i in range(1, hojas):
            x = a + (c - a) * i / hojas
            caja(B, mat, fr, x - 0.018, x + 0.018, y0, y1, d + 0.042, d + 0.054, color, 'frl', celda=celda)
    if not guias:
        return
    e = d + 0.078
    if ec >= 0.02:
        quads(B, 'louver', [[fr.p(u0 + 0.01, vp, e), fr.p(u1 - 0.01, vp, e), fr.p(u1 - 0.01, v1, e), fr.p(u0 + 0.01, v1, e)]],
              [[(0, 0), (u1 - u0, 0), (u1 - u0, v1 - vp), (0, v1 - vp)]], fr.W, col_pers, 'vc', celda=celda)
        osc = tuple(0.86 * q for q in col_pers[:3]) + (1,)
        bloque(B, 'paint', fr, u0 + 0.012, u1 - 0.012, vp - 0.042, vp + 0.004, d + 0.062, e + 0.008, osc, celda, 0.004, 'ftb')
        for u in (u0 + (u1 - u0) * 0.2, u1 - (u1 - u0) * 0.2):            # topes de goma
            caja(B, 'plastic', fr, u - 0.013, u + 0.013, vp - 0.040, vp - 0.008, e + 0.008, e + 0.022, (0.05, 0.05, 0.05, 1), 'fb', celda=celda)
    for a, c, k in ((u0, u0 + 0.032, 'fr'), (u1 - 0.032, u1, 'fl')):      # guías
        caja(B, 'paint', fr, a, c, v0, v1, d + 0.055, e + 0.018, color, k, celda=celda)





def carpinteria(B, fr, o, fondo, color, persiana, col_pers, rnd, celda, hojas=2, visillo=None, travesano=None, peana=0.0, mat='paint', simple=False,
                cerca=False, guias=False, sala=False):
    """Marco, hojas, cristal, persiana enrollable (fracción echada) y visillo. peana: parte baja ciega (puertas de balcón).
    cerca: la ventana entera de _ventana(); guias: lleva persiana enrollable aunque esté subida; sala: tiene habitación detrás (estancia)."""
    u0, u1, v0, v1 = o.u0, o.u1, o.v0, o.v1
    d, g = -fondo, 0.05
    if cerca:
        _ventana(B, fr, o, d, color, persiana if guias or persiana >= 0.02 else None, col_pers, rnd, celda, hojas, visillo, peana, mat, sala)
        return
    vp = v1 - (v1 - v0) * persiana                                        # borde de abajo de la persiana
    ver = vp > v0 + 0.03
    if simple:                                                            # patios y casas lejanas: cerco plano, hoja partida y cristal o cortina
        quads(B, mat, [[fr.p(u0, v0, d), fr.p(u1, v0, d), fr.p(u1, v1, d), fr.p(u0, v1, d)]], None, fr.W, color, 'vc', celda=celda)
        for i in range(hojas):
            a, c = u0 + (u1 - u0) * i / hojas + 0.05, u0 + (u1 - u0) * (i + 1) / hojas - 0.05
            if vp > v0 + 0.1:
                q = [[fr.p(a, v0 + g, d + 0.004), fr.p(c, v0 + g, d + 0.004), fr.p(c, vp - 0.02, d + 0.004), fr.p(a, vp - 0.02, d + 0.004)]]
                quads(B, 'glass', q, [[(0, 0), (1, 0), (1, 1), (0, 1)]], fr.W, (1, 1, 1, id_vidrio(rnd, visillo)), 'nb', celda=celda)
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
        if c - a > 0.03:                                                  # un cristal por hoja: el sombreador pone el visillo o la habitación
            k = id_vidrio(rnd, visillo)
            for i in range(hojas):
                x0, x1 = u0 + (u1 - u0) * i / hojas + (g if i == 0 else 0.042), u0 + (u1 - u0) * (i + 1) / hojas - (g if i == hojas - 1 else 0.042)
                if x1 - x0 > 0.03:
                    vidrio(B, fr, x0, x1, a, c, d + 0.014, celda, k)
    if persiana >= 0.02:
        e = d + 0.075
        quads(B, 'louver', [[fr.p(u0, vp, e), fr.p(u1, vp, e), fr.p(u1, v1, e), fr.p(u0, v1, e)]],
              [[(0, 0), (u1 - u0, 0), (u1 - u0, v1 - vp), (0, v1 - vp)]], fr.W, col_pers, 'vc', celda=celda)
        if ver:
            caja(B, 'paint', fr, u0, u1, vp - 0.035, vp, d + 0.06, e + 0.006, col_pers, 'ftb', celda=celda)
        for a, c, k in ((u0, u0 + 0.03, 'fr'), (u1 - 0.03, u1, 'fl')):
            caja(B, 'paint', fr, a, c, v0, v1, d + 0.06, e + 0.016, color, k, celda=celda)


def paves(B, fr, o, fondo, celda):
    """Hueco cerrado con bloques de vidrio de 19 cm: cada pieza con su reborde y el mortero entre ellas."""
    d = -fondo
    caja(B, 'paint', fr, o.u0, o.u1, o.v0, o.v1, d - 0.01, d, (0.52, 0.51, 0.48, 1), 'f', celda=celda)
    n, m = max(1, int(o.w / 0.20 + 0.5)), max(1, int(o.h / 0.20 + 0.5))
    a, h = o.w / n, o.h / m
    for i in range(n):
        for j in range(m):
            u, v = o.u0 + a * i, o.v0 + h * j
            aro(B, 'plastic', fr, u + 0.007, u + a - 0.007, v + 0.007, v + h - 0.007, 0.022, d + 0.012, (0.50, 0.58, 0.56, 0.35), celda, 0.012, 0.008)
            caja(B, 'plastic', fr, u + 0.028, u + a - 0.028, v + 0.028, v + h - 0.028, d, d + 0.005, (0.30 + 0.05 * ((i * 3 + j * 5) % 3), 0.40, 0.39, 0.12), 'f', celda=celda)


def contraventana(B, fr, u0, u1, v0, v1, color, celda):
    """Hoja de contraventana abierta contra la pared: bastidor, dos tableros hundidos y sus pernios."""
    bloque(B, 'alb_madera', fr, u0 + 0.004, u1 - 0.004, v0, v1, 0.008, 0.045, color, celda, 0.004)
    osc = tuple(0.66 * c for c in color[:3]) + (1,)
    for k0, k1 in ((0.06, 0.47), (0.53, 0.94)):
        a, c, p, q = u0 + 0.06, u1 - 0.06, v0 + (v1 - v0) * k0, v0 + (v1 - v0) * k1
        if c - a > 0.05:
            caja(B, 'alb_madera', fr, a, c, p, q, 0.045, 0.0455, osc, 'f', celda=celda)
            bloque(B, 'alb_madera', fr, a + 0.012, c - 0.012, p + 0.012, q - 0.012, 0.045, 0.054, color, celda, 0.02)


def canaleta_aire(B, fr, u, v, suelo, celda, rnd, W, ops):
    """Lo que le falta a un aparato de aire: la canaleta de los tubos hasta el muro y el desagüe que gotea."""
    s = 1 if u + 0.95 < W and rnd.random() < 0.5 else -1
    c = (0.62, 0.61, 0.57, 1)
    a = u + s * 0.40
    if 0.05 < a < W - 0.05:
        bloque(B, 'plastic', fr, a - 0.035, a + 0.035, v - 0.02, v + 0.42, 0.0, 0.055, c, celda, 0.008, 'frl')
        lib = max([q.v1 for q in ops if q.u0 - 0.06 < a < q.u1 + 0.06 and q.v1 < v] + [suelo + 0.25])
        if v - lib > 0.5:
            q = curva([fr.p(a, v - 0.01, 0.03), fr.p(a, lib + 0.10, 0.014), fr.p(a + s * 0.02, lib + 0.05, 0.05)], 0.05, 1)
            tubo(B, 'plastic', q, 0.0085, 5, (0.55, 0.54, 0.50, 1), celda=celda, oculto=(-fr.W[0], 0, -fr.W[2]))


def alicantina(B, fr, o, frac, color, rnd, celda, vuelo=0.0, cerca=False, hondo=0.0):
    """Persiana de cordel colgada por fuera del hueco: se abomba al bajar y acaba en el rollo. vuelo: apoyada en la baranda de un balcón;
    hondo: ventana con reja, la persiana cuelga entre las jambas (metros hasta la carpintería)."""
    H = (o.v1 - o.v0) * max(0.25, frac)
    a, c, v1 = o.u0 - 0.03, o.u1 + 0.03, o.v1 + 0.05
    n = 5 if cerca else 2
    f = lambda t: 0.035 + (0.045 + vuelo) * math.sin(t * math.pi * 0.62) ** 1.4  # noqa: E731
    R = 0.035 + 0.05 * (1 - frac)
    w0 = 0.0
    if hondo:
        R = min(R, 0.042)
        a, c, v1, w0 = o.u0 + 0.012, o.u1 - 0.012, o.v1, -min(0.10, hondo - 0.06)
        f = lambda t: w0 + 0.025 + (-w0 - 0.025 - R) * math.sin(t * math.pi * 0.62)  # noqa: E731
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
        quads(B, 'paint', [[fr.p(u, vb, w0), fr.p(u, vb, wb), fr.p(u, va, wa), fr.p(u, va, w0)] for (va, wa), (vb, wb) in zip(pt, pt[1:])], None, np.array(fr.U) * s, dark, 'vc', celda=celda)
    vb, wb = pt[-1]
    if frac < 0.97:
        tubo(B, 'paint', [fr.p(a, vb, wb), fr.p(c, vb, wb)], R, 6 if cerca else 5, tuple(0.8 * k for k in color[:3]) + (1,), celda=celda, oculto=None if cerca else -np.array(fr.W))
    if cerca:                                                                 # listón de arriba, los dos cordeles y el sobrante atado
        bloque(B, 'paint', fr, a, c, v1 - 0.03, v1 + (0.0 if hondo else 0.015), w0, w0 + 0.05, tuple(0.75 * k for k in color[:3]) + (1,), celda, 0.006)
        soga = (0.42, 0.36, 0.24, 1)
        for u in (a + (c - a) * 0.2, c - (c - a) * 0.2):
            quads(B, 'plastic', [[fr.p(u - 0.004, y1, x1 + 0.006), fr.p(u + 0.004, y1, x1 + 0.006), fr.p(u + 0.004, y0, x0 + 0.006), fr.p(u - 0.004, y0, x0 + 0.006)]
                                 for (y0, x0), (y1, x1) in zip(pt, pt[1:])], None, fr.W, soga, celda=celda)
            if frac < 0.97:
                tubo(B, 'plastic', [fr.p(u, vb + 0.02, wb + R + 0.004), fr.p(u, vb - R - 0.02, wb + R * 0.6), fr.p(u + 0.004, vb - R - 0.15, wb + R * 0.5)], 0.004, 3, soga, celda=celda)


def postigos(B, fr, o, fondo, color, celda, rnd, abiertos=False, cerca=False):
    """Contraventanas de madera cerradas dentro del hueco (028, 032): dos hojas con cuarterones. De cerca, con cerco, bisel, pernios y pasador."""
    d, m = -fondo, (o.u0 + o.u1) / 2
    if cerca:
        aro(B, 'alb_madera', fr, o.u0, o.u1, o.v0, o.v1, 0.035, d + 0.050, tuple(0.8 * c for c in color[:3]) + (1,), celda, 0.0, 0.05)
        for a, c in ((o.u0 + 0.037, m - 0.002), (m + 0.002, o.u1 - 0.037)):
            y0, y1 = o.v0 + 0.037, o.v1 - 0.037
            bloque(B, 'alb_madera', fr, a, c, y0, y1, d, d + 0.036, color, celda, 0.003, 'frl')
            for k0, k1 in ((0.06, 0.47), (0.53, 0.94)):
                p, q = y0 + (y1 - y0) * k0, y0 + (y1 - y0) * k1
                caja(B, 'alb_madera', fr, a + 0.055, c - 0.055, p, q, d, d + 0.0368, tuple(0.5 * k for k in color[:3]) + (1,), 'f', celda=celda)
                bloque(B, 'alb_madera', fr, a + 0.063, c - 0.063, p + 0.008, q - 0.008, d + 0.036, d + 0.046, tuple(min(1, 1.1 * k) for k in color[:3]) + (1,), celda, 0.022)
        caja(B, 'alb_madera', fr, m - 0.016, m + 0.016, o.v0 + 0.037, o.v1 - 0.037, d + 0.036, d + 0.046, color, 'frl', celda=celda)
        v = (o.v0 + o.v1) / 2
        bloque(B, 'iron', fr, m + 0.030, m + 0.046, v - 0.05, v + 0.05, d + 0.036, d + 0.052, NEGRO, celda, 0.004)
        return
    if fondo and rnd is not None and o.h < 0.95:                          # ventanuco: dos hojas y su raya
        caja(B, 'alb_madera', fr, o.u0, o.u1, o.v0, o.v1, d, d + 0.03, color, 'f', celda=celda)
        for a, c in ((o.u0 + 0.07, m - 0.05), (m + 0.05, o.u1 - 0.07)):
            caja(B, 'alb_madera', fr, a, c, o.v0 + 0.08, o.v1 - 0.08, d, d + 0.031, tuple(0.62 * k for k in color[:3]) + (1,), 'f', celda=celda)
            caja(B, 'alb_madera', fr, a + 0.02, c - 0.02, o.v0 + 0.10, o.v1 - 0.10, d, d + 0.033, color, 'f', celda=celda)
        caja(B, 'paint', fr, m - 0.004, m + 0.004, o.v0, o.v1, d, d + 0.032, (0.02, 0.015, 0.01, 1), 'f', celda=celda)
        return
    caja(B, 'alb_madera', fr, o.u0, o.u1, o.v0, o.v1, d, d + 0.03, tuple(0.55 * c for c in color[:3]) + (1,), 'f', celda=celda)
    for a, c in ((o.u0 + 0.03, m - 0.004), (m + 0.004, o.u1 - 0.03)):
        caja(B, 'alb_madera', fr, a, c, o.v0 + 0.03, o.v1 - 0.03, d, d + 0.055, color, 'frl', celda=celda)
        h = o.v1 - o.v0 - 0.06
        for k0, k1 in ((0.07, 0.47), (0.53, 0.93)):
            caja(B, 'alb_madera', fr, a + 0.06, c - 0.06, o.v0 + 0.03 + h * k0, o.v0 + 0.03 + h * k1, d + 0.04, d + 0.067, tuple(min(1, 1.12 * q) for q in color[:3]) + (1,),
                 'flt', celda=celda)


def balcon(B, fr, o, vuelo, tipo, canto, rnd, celda, color=NEGRO, mensula='curva', col_losa=(0.72, 0.71, 0.67, 1), ext=0.28, mat='alb_cal', alto=0.98, paso=0.135, losa=None, alta=False):
    """Losa con canto moldurado, ménsulas y barandilla. losa: (u0, u1) medidos. Devuelve (u0, u1) de la losa."""
    a, c = losa or (o.u0 - ext, o.u1 + ext)
    v = o.v0 - 0.03
    g = 0.10
    caja(B, mat, fr, a, c, v - g, v, 0.0, vuelo, col_losa, 'frlb', celda=celda)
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
    baranda_balcon(B, fr, a + 0.025, c - 0.025, vuelo - 0.02, v, alto, tipo, rnd, celda, color, paso=paso, alta=alta)
    return a, c


# ------------------------------------------------------------------------------------------------ puertas
LATON, ACERO = (0.30, 0.24, 0.13, 1), (0.45, 0.45, 0.45, 1)


def _herrajes(B, fr, u, v, w, celda, tono=LATON, cerca=False, zurda=False):
    """Manilla con su escudo. De cerca, manilla redonda con el codo hecho y bombín."""
    if not cerca:
        caja(B, 'iron', fr, u - 0.018, u + 0.018, v - 0.09, v + 0.09, w, w + 0.008, tono, 'frltb', celda=celda)
        caja(B, 'iron', fr, u - 0.09, u + 0.012, v - 0.009, v + 0.009, w + 0.03, w + 0.048, tono, 'frltb', celda=celda)
        caja(B, 'iron', fr, u - 0.008, u + 0.008, v - 0.008, v + 0.008, w, w + 0.035, tono, 'lrtb', celda=celda)
        return
    s = 1 if zurda else -1
    bloque(B, 'iron', fr, u - 0.020, u + 0.020, v - 0.12, v + 0.10, w, w + 0.007, tono, celda, 0.004, 'frl')
    tubo(B, 'iron', curva([fr.p(u, v + 0.035, w), fr.p(u, v + 0.035, w + 0.045), fr.p(u + s * 0.115, v + 0.030, w + 0.040)], 0.016, 1), 0.0085, 4, tono, celda=celda)
    caja(B, 'iron', fr, u - 0.007, u + 0.007, v - 0.075, v - 0.045, w + 0.007, w + 0.010, (0.05, 0.045, 0.035, 1), 'f', celda=celda)


def _pomo(B, fr, u, v, w, r, celda, tono=LATON):
    """Pomo o tirador redondo: roseta y bola de ocho gajos."""
    P, N, H, U, V, W = [], [], [], np.array(fr.U), np.array(fr.V), np.array(fr.W)
    per = [(0.0, r * 1.1), (0.030, r), (0.052, r * 0.55)]
    an = np.arange(9) * math.pi / 4
    d = np.cos(an)[:, None] * U + np.sin(an)[:, None] * V
    O = np.array(fr.p(u, v, w))
    for i, ((h0, r0), (h1, r1)) in enumerate(zip(per, per[1:])):
        for k in range(8):
            P.append([O + W * h0 + d[k] * r0, O + W * h0 + d[k + 1] * r0, O + W * h1 + d[k + 1] * r1, O + W * h1 + d[k] * r1])
            m = d[k] + d[k + 1] + W * (r0 - r1) / max(1e-4, h1 - h0) * 2
            H.append(m)
            f = W * (r0 - r1) / max(1e-4, h1 - h0)
            N.append([_norm(d[k] + f), _norm(d[k + 1] + f), _norm(d[k + 1] + f), _norm(d[k] + f)])
    T = [O + W * per[-1][0] + d[k] * per[-1][1] for k in range(8)]
    P += [[T[0], T[k], T[k + 1], T[k + 2]] for k in (1, 3, 5)]
    H += [W] * 3
    N += [[_norm(d[q] * 0.8 + W) for q in (0, k, k + 1, k + 2)] for k in (1, 3, 5)]
    quads(B, 'iron', P, None, H, tono, 'vc', N, celda)


def bisagras(B, fr, u, v0, v1, w, celda, tono):
    for v in (v0 + 0.24, v1 - 0.24):
        tubo(B, 'iron', [fr.p(u, v - 0.05, w + 0.004), fr.p(u, v + 0.05, w + 0.004)], 0.008, 4, tono, celda=celda, oculto=(-fr.W[0], 0, -fr.W[2]))


def timbre(B, fr, u, v, celda, rnd):
    """Pulsador de la puerta: cajita, botón y a veces el interfono."""
    c = rnd.choice([(0.62, 0.61, 0.57, 1), (0.45, 0.42, 0.34, 1), (0.10, 0.09, 0.08, 1)])
    if rnd.random() < 0.3:                                                # portero automático
        bloque(B, 'plastic', fr, u - 0.05, u + 0.05, v - 0.10, v + 0.09, 0.0, 0.028, (0.42, 0.42, 0.41, 1), celda, 0.005)
        for i in range(4):
            caja(B, 'plastic', fr, u - 0.03, u + 0.03, v + 0.025 + 0.012 * i, v + 0.030 + 0.012 * i, 0.028, 0.0285, (0.05, 0.05, 0.05, 1), 'f', celda=celda)
        bloque(B, 'plastic', fr, u - 0.014, u + 0.014, v - 0.06, v - 0.032, 0.028, 0.034, (0.60, 0.60, 0.58, 1), celda, 0.003)
        return
    bloque(B, 'plastic', fr, u - 0.026, u + 0.026, v - 0.038, v + 0.038, 0.0, 0.018, c, celda, 0.006, 'frlt')
    bloque(B, 'plastic', fr, u - 0.011, u + 0.011, v - 0.012, v + 0.010, 0.018, 0.024, (0.55, 0.50, 0.40, 1) if c[0] < 0.2 else (0.12, 0.05, 0.03, 1), celda, 0.003, 'ft')


def hoja_madera(B, fr, u0, u1, v0, v1, w, color, celda, dibujo, rnd, cerca=False):
    """Una hoja: tablero y su dibujo. dibujo: cuarterones | tablas | plafones | lisa. De cerca, los plafones llevan bisel y las tablas su junta hundida."""
    claro = tuple(min(1, 1.18 * c) for c in color[:3]) + (1,)
    osc = tuple(0.62 * c for c in color[:3]) + (1,)
    L, H = u1 - u0, v1 - v0
    if cerca and dibujo == 'tablas':                                      # tablas sueltas, cada una con su veta y su tono, y sombra en la junta
        n = max(3, int(L / 0.14 + 0.5))
        caja(B, 'alb_madera', fr, u0, u1, v0, v1, w - 0.04, w - 0.007, tuple(0.35 * c for c in color[:3]) + (1,), 'frl', 'vc', celda)
        for i in range(n):
            a, c, k = u0 + L * i / n + 0.003, u0 + L * (i + 1) / n - 0.003, rnd.uniform(0.86, 1.10)
            bloque(B, 'alb_madera', fr, a, c, v0, v1, w - 0.007, w + rnd.uniform(-0.001, 0.002), tuple(min(1, k * q) for q in color[:3]) + (1,), celda, 0.004, 'frl')
        for v in (v0 + 0.22, v1 - 0.28):
            bloque(B, 'alb_madera', fr, u0 + 0.02, u1 - 0.02, v - 0.05, v + 0.05, w, w + 0.022, color, celda, 0.007)
            for i in range(n):                                            # clavos de forja
                x = u0 + L * (i + 0.5) / n
                quads(B, 'iron', [[fr.p(x - 0.009, v, w + 0.023), fr.p(x, v - 0.009, w + 0.023), fr.p(x + 0.009, v, w + 0.023), fr.p(x, v + 0.009, w + 0.023)]], None, fr.W, NEGRO, celda=celda)
        return
    caja(B, 'alb_madera', fr, u0, u1, v0, v1, w - 0.04, w, color, 'frl', 'vc', celda)
    pieza = (lambda *a, k=0.012: bloque(B, 'alb_madera', fr, *a, celda, k)) if cerca else (lambda *a, k=0.0: caja(B, 'alb_madera', fr, *a, 'frltb', celda=celda))  # noqa: E731
    if dibujo == 'tablas':
        n = max(3, int(L / 0.14 + 0.5))
        for i in range(1, n):
            u = u0 + L * i / n
            caja(B, 'alb_madera', fr, u - 0.005, u + 0.005, v0, v1, w, w + 0.002, osc, 'f', celda=celda)
        for v in (v0 + 0.22, v1 - 0.28):                                       # traviesas
            pieza(u0 + 0.02, u1 - 0.02, v - 0.05, v + 0.05, w, w + 0.02, color)
    elif dibujo == 'cuarterones':
        nu = 2 if L > 0.5 else 1
        filas = [(0.03, 0.17), (0.19, 0.37), (0.39, 0.57), (0.59, 0.77), (0.79, 0.97)] if H > 1.9 else [(0.05, 0.33), (0.37, 0.63), (0.67, 0.95)]
        for i in range(nu):
            a, c = u0 + 0.055 + (L - 0.055) * i / nu, u0 + (L - 0.055) * (i + 1) / nu
            for k0, k1 in filas:
                p, q = v0 + H * k0, v0 + H * k1
                caja(B, 'alb_madera', fr, a - 0.012, c + 0.012, p - 0.012, q + 0.012, w, w + 0.001, osc, 'f', celda=celda)
                pieza(a + 0.008, c - 0.008, p + 0.008, q - 0.008, w, w + 0.02, claro, k=0.030)
    elif dibujo == 'plafones':
        a, c = u0 + 0.13, u1 - 0.13
        for k0, k1 in ((0.07, 0.40), (0.47, 0.90)):
            p, q = v0 + H * k0, v0 + H * k1
            pieza(a - 0.03, c + 0.03, p - 0.03, q + 0.03, w, w + 0.012, claro)
            caja(B, 'alb_madera', fr, a, c, p, q, w, w + 0.0125, osc, 'f', celda=celda)
            pieza(a + 0.02, c - 0.02, p + 0.02, q - 0.02, w, w + 0.022, color, k=0.045)


CORTINAS = [(0.30, 0.27, 0.24, 1), (0.42, 0.40, 0.37, 1), (0.20, 0.14, 0.10, 1), (0.06, 0.16, 0.10, 1)]


def cortina(B, fr, u0, u1, v0, v1, w, color, celda, rnd, paso=0.045, brillo=0.38, hilos=False):
    """Cortina de cadenilla, de tiras o de tela: pliegues verticales finos. hilos: la de canutillo vista de cerca, tiras de centímetro y medio con su hueco oscuro."""
    if hilos:
        paso = 0.0155
        otro, ancho = tuple(0.62 * c for c in color[:3]), rnd.choice((4, 6, 10))
        if tuple(color) in CORTINAS:                                      # sin color medido en foto: crema y otro tono
            otro, color = rnd.choice([(0.30, 0.19, 0.11), (0.17, 0.25, 0.19), (0.22, 0.27, 0.36), (0.55, 0.50, 0.41)]), (0.60, 0.55, 0.45)
    n = max(6, int((u1 - u0) / paso))
    P, H, C = [], [], []
    for i in range(n):
        a, c = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        w0, w1 = (w, w + 0.022) if i % 2 else (w + 0.022, w)
        k = rnd.uniform(0.82, 1.08)
        if hilos:
            q = 0.012 + 0.010 * math.sin(i * 0.55 + a * 9.0)
            w0, w1 = w + q, w + q + (0.004 if i % 2 else -0.004)
            k = rnd.uniform(0.90, 1.06) * (1.0 if i % 2 else 0.62)
        P.append([fr.p(a, v0, w0), fr.p(c, v0, w1), fr.p(c, v1, w1), fr.p(a, v1, w0)])
        q = otro if hilos and i // 2 % ancho < ancho // 2 else color
        C.append((min(1, q[0] * k), min(1, q[1] * k), min(1, q[2] * k), brillo))
        H.append(fr.W)
    quads(B, 'flat', P, None, H, np.array(C), 'vc', celda=celda)


def puerta(B, fr, o, clase, color, celda, rnd, fondo=0.28, dibujo='cuarterones', hojas=1, montante=False, cortina_=None, tablon=False, marco=None,
           cerca=False, abierta=False, colgada=False):
    """Puerta de calle en su hueco (sin derrame). clase: madera | aluminio | chapa. cerca: cerco moldurado, bisagras, mirilla, tirador y bocallave;
    abierta: la hoja se abre hacia dentro (el zaguán lo pone estancia); colgada: la cortina es un objeto del kit y aquí solo se deja su sitio."""
    d = -fondo
    vt = o.v1 - 0.42 if montante and o.h > 2.25 else o.v1
    m = marco or tuple(0.8 * c for c in color[:3]) + (1,)
    g = 0.055
    mat = 'alb_madera' if clase == 'madera' else 'paint'
    if cerca:
        aro(B, mat, fr, o.u0, o.u1, o.v0, vt, g, d + 0.045, m, celda, 0.014, 0.040, 'rtl')
        if vt < o.v1:
            caja(B, mat, fr, o.u0, o.u1, vt - 0.01, vt + 0.05, d, d + 0.055, m, 'ftb', celda=celda)
    else:
        caja(B, mat, fr, o.u0, o.u0 + g, o.v0, o.v1, d - 0.02, d + 0.03, m, 'fr', celda=celda)
        caja(B, mat, fr, o.u1 - g, o.u1, o.v0, o.v1, d - 0.02, d + 0.03, m, 'fl', celda=celda)
        caja(B, mat, fr, o.u0 + g, o.u1 - g, vt - g, vt, d - 0.02, d + 0.03, m, 'fb' + ('t' if vt < o.v1 else ''), celda=celda)
    a0, a1, va, vb = o.u0 + g, o.u1 - g, o.v0 + (0.004 if cerca and not abierta else 0.012), vt - g
    metal = LATON if clase == 'madera' else ACERO
    fb = fr
    if abierta:                                                           # la hoja gira sobre su jamba 78-86 grados hacia dentro
        an = math.radians(rnd.uniform(76, 86))
        zurda = rnd.random() < 0.5
        L = (a1 - a0) / hojas
        U, W = np.array(fr.U), np.array(fr.W)
        giro = lambda s: ((U[0] * math.cos(an) - s * W[0] * math.sin(an)), 0.0, (U[2] * math.cos(an) - s * W[2] * math.sin(an)))  # noqa: E731
        nor = lambda s: (s * U * math.sin(an) + W * math.cos(an))  # noqa: E731
        lados = ((1, a0),) if hojas == 1 and zurda else ((-1, a1),) if hojas == 1 else ((1, a0), (-1, a1))
        for s, u in lados:
            V_, n_ = giro(s), nor(s)
            O = np.array(fr.p(u, 0.0, d + 0.005)) - (np.array(V_) * L if s < 0 else 0.0)
            fb = geo.Frame(tuple(O), V_, (0.0, 1.0, 0.0), tuple(n_), 0.0)
            if clase == 'madera':
                hoja_madera(B, fb, 0.0, L, va, vb, 0.0, color, celda, dibujo, rnd, True)
            else:
                caja(B, 'paint', fb, 0.0, L, va, vb, -0.035, 0.0, color, 'frl', celda=celda)
                aro(B, 'paint', fb, 0.06, L - 0.06, va + 0.08, vb - 0.08, 0.02, 0.008, color, celda, 0.004, 0.008)
            _pomo(B, fb, L - 0.07 if s > 0 else 0.07, o.v0 + 1.02, 0.0, 0.024, celda, metal)
    else:
        for i in range(hojas):
            p, q = a0 + (a1 - a0) * i / hojas, a0 + (a1 - a0) * (i + 1) / hojas
            if clase == 'madera':
                hoja_madera(B, fr, p + 0.003, q - 0.003, va, vb, d + 0.012, color, celda, dibujo, rnd, cerca)
            elif clase == 'chapa':                                        # hojas de chapa plegada, pintadas
                m_ = 'alb_chapa' if cerca else 'paint'                    # de cerca, la pintura con sus desconchones; de lejos no se distingue
                caja(B, m_, fr, p + 0.003, q - 0.003, va, vb, d - 0.03, d + 0.006, color, 'frl', celda=celda)
                n = max(2, int((q - p) / 0.16))
                for k in range(1, n):
                    u = p + (q - p) * k / n
                    (bloque(B, m_, fr, u - 0.014, u + 0.014, va + 0.04, vb - 0.04, d + 0.006, d + 0.020, color, celda, 0.006, 'frl') if cerca
                     else caja(B, 'paint', fr, u - 0.012, u + 0.012, va + 0.04, vb - 0.04, d, d + 0.02, color, 'frl', celda=celda))
            else:                                                         # aluminio con vidrio partido
                caja(B, 'paint', fr, p + 0.003, q - 0.003, va, vb, d - 0.03, d + 0.006, color, 'frl', celda=celda)
                H = vb - va
                vis = id_vidrio(rnd, (1, 1, 1), False)
                for k0, k1, v in ((0.05, 0.36, 0), (0.42, 0.95, 1)):
                    x0, x1, y0, y1 = p + 0.09, q - 0.09, va + H * k0, va + H * k1
                    if x1 - x0 < 0.08:
                        x0, x1 = p + 0.05, q - 0.05
                    if v:
                        if cerca:
                            aro(B, 'paint', fr, x0 - 0.02, x1 + 0.02, y0 - 0.02, y1 + 0.02, 0.020, d + 0.020, color, celda, 0.005, 0.010, canto=0.014)
                        for j in range(3):
                            vidrio(B, fr, x0, x1, y0 + (y1 - y0) * j / 3, y0 + (y1 - y0) * (j + 1) / 3, d + 0.009, celda, vis)
                        for k in (0.33, 0.66):
                            caja(B, 'paint', fr, x0, x1, y0 + (y1 - y0) * k - 0.012, y0 + (y1 - y0) * k + 0.012, d, d + 0.02, color, 'ftb', celda=celda)
                    elif cerca:
                        bloque(B, 'paint', fr, x0, x1, y0, y1, d + 0.006, d + 0.020, color, celda, 0.022)
                    else:
                        caja(B, 'paint', fr, x0, x1, y0, y1, d, d + 0.018, color, 'frltb', celda=celda)
        w = d + (0.012 if clase == 'madera' else 0.006)
        u = (a1 - 0.06) if hojas == 1 else (a0 + a1) / 2 + 0.07
        if cerca and clase == 'madera' and rnd.random() < 0.55:           # tirador en medio y cerradura, como en las puertas viejas
            _pomo(B, fr, (a0 + a1) / 2 if hojas == 1 else (a0 + a1) / 2 + 0.16, o.v0 + 1.08, w + (0.02 if dibujo != 'lisa' else 0), 0.030, celda, metal)
            bloque(B, 'iron', fr, u - 0.018, u + 0.018, o.v0 + 1.0, o.v0 + 1.07, w, w + 0.006, metal, celda, 0.004)
            caja(B, 'iron', fr, u - 0.005, u + 0.005, o.v0 + 1.02, o.v0 + 1.05, w + 0.006, w + 0.0065, (0.02, 0.02, 0.02, 1), 'f', celda=celda)
        else:
            _herrajes(B, fr, u, o.v0 + 1.02, w, celda, metal, cerca)
        if cerca:
            if clase == 'madera' and hojas == 1:                          # mirilla y ranura del correo
                x = (a0 + a1) / 2
                bloque(B, 'iron', fr, x - 0.013, x + 0.013, o.v0 + 1.47, o.v0 + 1.496, w + 0.012, w + 0.020, metal, celda, 0.005)
            bisagras(B, fr, a0 + 0.004, va, vb, d + 0.03, celda, tuple(0.8 * c for c in metal[:3]) + (1,))
    if vt < o.v1:
        vidrio(B, fr, a0, a1, vt, o.v1, d + 0.005, celda, 0.5 if not abierta else 0.3, abierta)
        n = max(3, int((a1 - a0) / 0.11))
        for i in range(1, n):
            _barra(B, fr, a0 + (a1 - a0) * i / n, vt, a0 + (a1 - a0) * i / n, o.v1, d + 0.04, 0.012, NEGRO, celda)
    if cortina_ and not colgada:
        w = -0.07
        caja(B, 'paint', fr, o.u0, o.u1, o.v1 - 0.05, o.v1, w - 0.02, w + 0.03, (0.55, 0.55, 0.53, 1), 'fb', celda=celda)
        cortina(B, fr, o.u0 + 0.01, o.u1 - 0.01, o.v0 + (0.62 if tablon else 0.02), o.v1 - 0.05, w, cortina_, celda, rnd, hilos=cerca)
    if tablon:                                                            # tablones contra el agua y los gatos (foto 030)
        for i in range(3):
            bloque(B, 'alb_madera', fr, o.u0 + 0.004, o.u1 - 0.004, o.v0 + 0.2 * i + 0.005, o.v0 + 0.2 * i + 0.197, -0.10, -0.060, (0.55 + 0.08 * i, 0.5 + 0.06 * i, 0.45, 1), celda, 0.005, 'ftb')


def garaje(B, fr, o, clase, color, celda, rnd, fondo=0.24):
    """Portón: ondulada | plegada (dos hojas) | seccional | enrollable."""
    d = -fondo
    u = lambda x: fr.u0 + x  # noqa: E731
    q = [[fr.p(o.u0, o.v0, d), fr.p(o.u1, o.v0, d), fr.p(o.u1, o.v1, d), fr.p(o.u0, o.v1, d)]]
    if clase == 'ondulada':
        quads(B, 'corrugated', q, [[(0, 0), (o.w, 0), (o.w, o.h), (0, o.h)]], fr.W, color, 'vc', celda=celda)
    elif clase == 'enrollable':
        quads(B, 'louver', q, [[(u(o.u0), 0), (u(o.u1), 0), (u(o.u1), o.h), (u(o.u0), o.h)]], fr.W, tuple(min(1, c / 0.66) for c in color[:3]) + (1,), 'vc', celda=celda)
        caja(B, 'paint', fr, o.u0, o.u1, o.v0, o.v0 + 0.08, d, d + 0.03, tuple(0.8 * c for c in color[:3]) + (1,), 'ft', celda=celda)
    elif clase == 'seccional':
        n = 5
        for i in range(n):
            v0, v1 = o.v0 + o.h * i / n, o.v0 + o.h * (i + 1) / n
            caja(B, 'alb_madera' if color[0] > 2 * color[2] else 'paint', fr, o.u0, o.u1, v0 + 0.006, v1 - 0.006, d, d + 0.03, color, 'ftb', celda=celda)
        quads(B, 'paint', q, None, fr.W, (0.02, 0.02, 0.02, 1), 'vc', celda=celda)
    else:
        n = max(6, int(o.w / 0.17))
        quads(B, 'paint', q, None, fr.W, color, 'vc', celda=celda)
        for i in range(n + 1):
            x = o.u0 + o.w * i / n
            bloque(B, 'paint', fr, max(o.u0, x - 0.022), min(o.u1, x + 0.022), o.v0 + 0.03, o.v1, d, d + 0.022, color, celda, 0.009, 'frl')
        c = (o.u0 + o.u1) / 2
        caja(B, 'paint', fr, c - 0.006, c + 0.006, o.v0, o.v1, d, d + 0.024, (0.02, 0.02, 0.02, 1), 'f', celda=celda)
        tubo(B, 'iron', curva([fr.p(c + 0.09, o.v0 + 0.95, d + 0.02), fr.p(c + 0.09, o.v0 + 0.95, d + 0.07), fr.p(c + 0.09, o.v0 + 1.15, d + 0.07), fr.p(c + 0.09, o.v0 + 1.15, d + 0.02)], 0.02, 1),
             0.009, 5, NEGRO, celda=celda)
        bloque(B, 'iron', fr, c + 0.06, c + 0.12, o.v0 + 1.22, o.v0 + 1.30, d + 0.02, d + 0.034, (0.25, 0.25, 0.25, 1), celda, 0.005)
    for a, c, k in ((o.u0, o.u0 + 0.05, 'fr'), (o.u1 - 0.05, o.u1, 'fl')):
        caja(B, 'paint', fr, a, c, o.v0, o.v1, d, d + 0.05, tuple(0.7 * k_ for k_ in color[:3]) + (1,), k, celda=celda)
    caja(B, 'paint', fr, o.u0, o.u1, o.v1 - 0.05, o.v1, d, d + 0.05, tuple(0.7 * k_ for k_ in color[:3]) + (1,), 'fb', celda=celda)


# ------------------------------------------------------------------------------------------------ teja
def hilera(B, P0, U, D, N, n, largo, rnd, celda, blanco=True, seg=3, paso=T_TEJA, canto=(0.72, 0.70, 0.64, 1), tinte=(1, 1, 1, 1), canales=True, relleno=False, hondo=0.0, lejos=False):
    """Fila de tejas con volumen a lo largo de un alero: cobijas (boca abajo) y la boca de los canales (boca arriba), con su canto grueso.
    P0: borde izquierdo de la primera calle, en la línea de las bocas; U a lo largo, D hacia abajo por la pendiente, N hacia arriba.
    seg: caras de media teja. De cerca, 6 (5 con la boca macizada); `lejos` (se mira desde más de una planta), 4 y sin canto; `lejos` > 1, 3. relleno: boca macizada con mortero metido un par de
    centímetros; `blanco`: ese mortero y el canto van encalados, la teja nunca."""
    if n < 1:
        return
    P0, U, D, N = (np.asarray(k, float) for k in (P0, U, D, N))
    seg_c = (3 if lejos > 1 else max(seg, 4)) if lejos else max(seg, 5 if relleno else 6)
    r = np.array([rnd.random() for _ in range(n * 6)]).reshape(n, 6)
    for boca in (1, 0) if canales else (1,):                                    # 1 cobija, 0 canal
        seg = seg_c if boca else 3
        a = np.linspace(0, math.pi, seg + 1)
        k = n if boca else n + 1
        c = np.arange(k) * paso + (0.5 * paso if boca else 0.0)
        rr = np.resize(r, (k, 6))
        c = c + (rr[:, 0] - 0.5) * 0.014
        sal = (rr[:, 1] - 0.5) * 0.045 - (0.0 if boca else 0.02)             # unas asoman más que otras
        gir = (rr[:, 2] - 0.5) * 0.07
        R0, R1 = (0.094, 0.076) if boca else (0.080, 0.094)
        alto, sg = (0.86, 1.0) if boca else (0.66, -1.0)
        z0 = 0.012 if boca else 0.004
        ro = np.stack([np.cos(a), np.sin(a)], 1)                              # de derecha a izquierda
        G = 0.015

        def anillo(t, R, esc=1.0):
            """puntos (k, seg+1, 3) a distancia t hacia arriba de la boca."""
            q = P0 + (c + gir * t)[:, None] * U + (sal - t)[:, None] * D + N * (z0 + 0.05 * t)
            return q[:, None] + (ro[None, :, :1] * U * R + ro[None, :, 1:] * sg * N * R * alto) * esc
        F, T = anillo(0.0, R0), anillo(largo, R1)
        nn = _norm(ro[:, :1] * U * alto + ro[:, 1:] * sg * N)
        nn = np.broadcast_to(nn, (k, seg + 1, 3))
        q = lambda A, C: np.stack([A[:, :-1], A[:, 1:], C[:, 1:], C[:, :-1]], 2).reshape(-1, 4, A.shape[-1])  # noqa: E731
        NN = q(nn, nn)
        barro = lambda f: tuple(f * t for t in tinte[:3]) + (1,)  # noqa: E731
        if boca:
            # cada teja toma el color de una pieza distinta de la textura: cobijas en (c + 1/2)·23,5 cm, pie en f·35 cm
            iu, iv = np.floor(rr[:, 3] * 12), np.floor(rr[:, 4] * 8)
            cu = (iu + 0.5) * T_TEJA
            uv = lambda v: np.stack(np.broadcast_arrays(cu[:, None] + ro[None, :, 0] * 0.07, (iv * T_HILADA + v)[:, None]), -1)  # noqa: E731
            quads(B, 'alb_teja', q(F, T), q(uv(0.02), uv(0.31)), NN.mean(1), tinte, 'vc', NN, celda)
        if relleno and boca:                                                  # boca macizada: abanico sobre el arco, metido hacia dentro
            M_ = anillo(0.010 if lejos else 0.022, R0, 1.0 if lejos else (R0 - G) / R0)
            m = seg // 2
            tapa = [np.stack([M_[:, j], M_[:, j + 1], M_[:, seg - j - 1], M_[:, seg - j]], 1) for j in range(m)]
            sucio = np.repeat(np.tile(0.80 + 0.20 * rr[:, 5], m)[:, None], 4, 1)[..., None] * np.array(canto[:3])
            quads(B, 'alb_cal', np.concatenate(tapa), None, D, np.concatenate([sucio, np.ones((k * m, 4, 1))], -1), 'vc', celda=celda)
            if lejos:                                                         # el canto de la teja no llega a verse
                continue
        I = anillo(0.0, R0, (R0 - G) / R0)
        if not relleno and hondo:                                              # alero bajo: desde la calle se ve la teja por debajo
            if boca:
                J = anillo(hondo, R0 + (R1 - R0) * hondo / largo, (R0 - G) / R0)
                quads(B, 'alb_teja', q(I, J), np.tile([[0.10, 0.1], [0.13, 0.1], [0.13, 0.2], [0.10, 0.2]], (k * seg, 1, 1)), -NN.mean(1), barro(0.60), 'vc', -NN, celda)
                quads(B, 'flat', np.concatenate([np.stack([J[:, j], J[:, j + 1], J[:, seg - j - 1], J[:, seg - j]], 1) for j in range(seg // 2)]), None, D, (0.020, 0.016, 0.012, 0.10), 'vc', celda=celda)
            else:
                J = anillo(hondo * 2.2, R0 + (R1 - R0) * hondo / largo)
                quads(B, 'alb_teja', q(F, J), np.tile([[0.10, 0.1], [0.16, 0.1], [0.16, 0.25], [0.10, 0.25]], (k * seg, 1, 1)), NN.mean(1), barro(0.8), 'vc', NN, celda)
        s_ = q(I, F)
        if blanco and not relleno:                                            # canto de cal, con el barro asomando en alguna
            quads(B, 'alb_cal', s_, None, D, canto, 'vc', celda=celda)
        else:
            quads(B, 'alb_teja', s_, np.tile([[0.10, 0.1], [0.13, 0.1], [0.13, 0.12], [0.10, 0.12]], (len(s_), 1, 1)), D, barro(0.9), 'vc', celda=celda)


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
def bajante(B, fr, u, v0, v1, color, celda, w=0.07, codo=True, cerca=False, zapata=None):
    """Bajante de aguas: tubo de 8 cm con los codos en arco, abrazaderas finas y, de cerca, el tramo bajo de hierro con su manguito (fotos 025, 045 y 047).
    zapata: color del tramo de abajo (por defecto, de hierro pintado algo más oscuro)."""
    W_ = np.array(fr.W)
    r, atras, n = 0.040, -W_, 6 if cerca else 5
    osc = tuple(0.72 * c for c in color[:3]) + (1,)
    arriba = [(v1 + 0.20, 0.17), (v1 + 0.10, 0.165), (v1 - 0.02, w + 0.01), (v1 - 0.16, w)] if codo else [(v1, w)]
    abajo = [(v0 + 0.16, w), (v0 + 0.06, w + 0.015), (v0 + 0.035, w + 0.12)] if codo else [(v0, w)]
    corte = v0 + 1.9 if cerca and v1 - v0 > 3.0 else None
    en = lambda q: [fr.p(u, a, c) for a, c in q]  # noqa: E731
    sube, baja = en(arriba), en(abajo)
    if corte:
        tubo(B, 'paint', sube + [fr.p(u, corte, w)], r, 6, color, celda=celda, oculto=atras)
        c2 = zapata or osc
        tubo(B, 'paint', [fr.p(u, corte + 0.05, w)] + baja, r + 0.006, n, c2, celda=celda, oculto=atras)
        tubo(B, 'paint', [fr.p(u, corte + 0.10, w), fr.p(u, corte - 0.01, w)], r + 0.013, n, c2, celda=celda, oculto=atras)
    else:
        tubo(B, 'paint', sube + baja, r, n, color, celda=celda, oculto=atras)
    v = v0 + 0.75
    while v < v1 - 0.25:                                                  # abrazadera: pletina que rodea el tubo y su taco
        g = r + (0.012 if corte and v < corte else 0.006)
        if cerca and v < v0 + 1.6:
            tubo(B, 'iron', [fr.p(u, v, w), fr.p(u, v + 0.022, w)], g, 6, osc, celda=celda, oculto=atras)
            caja(B, 'iron', fr, u - g - 0.020, u + g + 0.020, v + 0.003, v + 0.019, 0.0, w - 0.018, osc, 'f', celda=celda)
        else:
            caja(B, 'iron', fr, u - g, u + g, v, v + 0.022, 0.0, w + g, osc, 'flr', celda=celda)
        v += 1.9
    B.wear.append(dict(t='pipe', p=fr.p(u, v0, 0.0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), top=fr.O[1] + v1))


def contador(B, fr, u, v, celda, rnd, grande=False):
    """Caja del contador de la luz: armarito con puerta, mirilla, cerradura y los tubos de entrada y salida; grande: armario de la acometida."""
    c = rnd.choice([(0.62, 0.62, 0.59, 1), (0.50, 0.50, 0.47, 1), (0.66, 0.65, 0.60, 1)])
    if grande:
        armario(B, fr, u, v + 0.31, 0.5, 0.62, 0.05, c, celda, rnd)
        return
    w, h, f = 0.21, 0.42, 0.10
    osc, cl = tuple(0.45 * k for k in c[:3]) + (1,), tuple(min(1, 1.07 * k) for k in c[:3]) + (1,)
    bloque(B, 'plastic', fr, u - w / 2, u + w / 2, v, v + h, 0.0, f, c, celda, 0.012)
    y0, y1 = v + 0.02, v + h - 0.02
    aro(B, 'plastic', fr, u - w / 2 + 0.016, u + w / 2 - 0.016, y0, y1, 0.004, f + 0.0006, osc, celda)                          # junta de la puerta
    aro(B, 'plastic', fr, u - 0.055, u + 0.055, v + h * 0.52, v + h * 0.86, 0.010, f + 0.007, cl, celda, 0.006, 0.006, canto=0.006)  # mirilla
    caja(B, 'plastic', fr, u - 0.042, u + 0.042, v + h * 0.52 + 0.012, v + h * 0.86 - 0.012, f, f + 0.0012, (0.045, 0.047, 0.045, 1), 'f', celda=celda)
    caja(B, 'plastic', fr, u - 0.030, u + 0.030, v + h * 0.67, v + h * 0.74, f, f + 0.002, (0.30, 0.30, 0.27, 1), 'f', celda=celda)
    bloque(B, 'iron', fr, u + 0.058, u + 0.076, v + h * 0.30, v + h * 0.30 + 0.018, f, f + 0.006, (0.30, 0.29, 0.26, 1), celda, 0.003)
    atras = (-fr.W[0], 0.0, -fr.W[2])
    sube = rnd.uniform(0.5, 1.0)
    for a, e in ((v + h - 0.01, v + h + sube), (v + 0.01, v - 0.30)):
        tubo(B, 'plastic', [fr.p(u, a, 0.028), fr.p(u, e, 0.018)], 0.0125, 5, c, celda=celda, oculto=atras)
    for a in (v + h + 0.16, v - 0.16):
        caja(B, 'plastic', fr, u - 0.022, u + 0.022, a, a + 0.014, 0.0, 0.040, osc, 'flr', celda=celda)


def armario(B, fr, u, v, w, h, f, c, celda, rnd, hojas=1):
    """Armario de acometida o de contadores, a haces del muro: marco, puerta con su junta, cerradura triangular y rejilla. (u, v) es su centro."""
    u0, u1, v0, v1 = u - w / 2, u + w / 2, v - h / 2, v + h / 2
    osc = tuple(0.40 * k for k in c[:3]) + (1,)
    aro(B, 'plastic', fr, u0, u1, v0, v1, 0.022, f, c, celda, 0.004, 0.012, canto=f)
    caja(B, 'plastic', fr, u0 + 0.02, u1 - 0.02, v0 + 0.02, v1 - 0.02, 0.0, f - 0.012, osc, 'f', celda=celda)
    for i in range(hojas):
        a, e = u0 + 0.03 + (w - 0.06) * i / hojas + 0.002, u0 + 0.03 + (w - 0.06) * (i + 1) / hojas - 0.002
        bloque(B, 'plastic', fr, a, e, v0 + 0.03, v1 - 0.03, f - 0.012, f + 0.002, tuple(min(1, 1.05 * k) for k in c[:3]) + (1,), celda, 0.005)
        bloque(B, 'iron', fr, e - 0.045, e - 0.022, v - 0.012, v + 0.012, f + 0.002, f + 0.008, (0.28, 0.27, 0.25, 1), celda, 0.004)
        if h > 0.45:
            for k in range(4):
                caja(B, 'plastic', fr, a + 0.05, a + 0.05 + min(0.16, (e - a) * 0.4), v0 + 0.07 + 0.016 * k, v0 + 0.076 + 0.016 * k, f + 0.002, f + 0.0026, osc, 'f', celda=celda)
    if h > 0.45:                                                          # triángulo amarillo de riesgo eléctrico
        p = fr.p
        for s, q, k in ((0.040, (0.02, 0.02, 0.02, 1), 0.0026), (0.031, (0.72, 0.50, 0.03, 1), 0.0032)):
            x, y = u0 + 0.03 + (w - 0.06) / hojas * 0.5, v + h * 0.22
            quads(B, 'plastic', [[p(x - s, y - s * 0.6, f + k), p(x + s, y - s * 0.6, f + k), p(x + 0.001, y + s * 1.13, f + k), p(x - 0.001, y + s * 1.13, f + k)]], None, fr.W, q, celda=celda)


def tapa_agua(B, fr, u, v, celda, a=0.19):
    """Portezuela del contador del agua, empotrada en el zócalo: marco, tapa de chapa gris, tres rejas de ventilación y la llave de cuadradillo."""
    g, h = (0.36, 0.37, 0.36, 1), a * 1.35
    aro(B, 'paint', fr, u - a, u + a, v, v + h, 0.018, 0.034, g, celda, 0.0, 0.0, canto=0.034)
    caja(B, 'paint', fr, u - a + 0.018, u + a - 0.018, v + 0.018, v + h - 0.018, 0.02, 0.028, (0.43, 0.44, 0.43, 1), 'f', celda=celda)
    for i in range(3):
        caja(B, 'paint', fr, u - a * 0.5, u + a * 0.5, v + h * 0.70 + 0.016 * i, v + h * 0.70 + 0.007 + 0.016 * i, 0.02, 0.0285, (0.08, 0.08, 0.08, 1), 'f', celda=celda)
    caja(B, 'paint', fr, u + a * 0.62, u + a * 0.62 + 0.016, v + h * 0.45, v + h * 0.45 + 0.016, 0.02, 0.031, (0.12, 0.11, 0.09, 1), 'f', celda=celda)


def buzon(B, fr, u, v, celda, rnd, color=None):
    """Buzón de chapa con la tapa a un agua, ranura con visera, tarjetero y cerradura."""
    c = color or rnd.choice([(0.02, 0.02, 0.022, 1), (0.62, 0.61, 0.58, 1), (0.25, 0.05, 0.03, 1), (0.03, 0.10, 0.05, 1)])
    osc = tuple(0.5 * k for k in c[:3]) + (1,)
    bloque(B, 'paint', fr, u - 0.13, u + 0.13, v, v + 0.27, 0.0, 0.10, c, celda, 0.006, 'frlb')
    U = np.array(fr.U)
    t = [(0.0, 0.345), (0.125, 0.272), (0.130, 0.258), (0.118, 0.258)]
    P = [[fr.p(u - 0.15, v + a[1], a[0]), fr.p(u + 0.15, v + a[1], a[0]), fr.p(u + 0.15, v + e[1], e[0]), fr.p(u - 0.15, v + e[1], e[0])] for a, e in zip(t, t[1:])]
    quads(B, 'paint', P, None, [(0, 1, 0), fr.W, (0, -1, 0)], c, 'vc', celda=celda)
    for s in (-1, 1):
        x = u + s * 0.13
        quads(B, 'paint', [[fr.p(x, v + 0.26, 0.0), fr.p(x, v + 0.26, 0.10), fr.p(x, v + 0.275, 0.10), fr.p(x, v + 0.335, 0.0)]], None, U * s, c, 'vc', celda=celda)
    bloque(B, 'paint', fr, u - 0.095, u + 0.095, v + 0.185, v + 0.225, 0.10, 0.108, c, celda, 0.006)
    caja(B, 'paint', fr, u - 0.080, u + 0.080, v + 0.196, v + 0.208, 0.108, 0.1085, (0.008, 0.008, 0.008, 1), 'f', celda=celda)
    aro(B, 'paint', fr, u - 0.045, u + 0.045, v + 0.115, v + 0.150, 0.005, 0.104, osc, celda, canto=0.004)
    caja(B, 'paint', fr, u - 0.040, u + 0.040, v + 0.120, v + 0.145, 0.10, 0.1015, (0.62, 0.60, 0.53, 1), 'f', celda=celda)
    bloque(B, 'iron', fr, u + 0.07, u + 0.09, v + 0.05, v + 0.07, 0.10, 0.105, ACERO, celda, 0.004)


def placa_portal(B, fr, u, v, celda):
    """Azulejo del número, color crema con filete pardo. Las cifras las pone el atlas alb_rotulos (casas.ROTULOS lleva la lista)."""
    caja(B, 'paint', fr, u - 0.075, u + 0.075, v - 0.095, v + 0.095, 0.0, 0.010, (0.30, 0.13, 0.05, 1), 'frltb', celda=celda)
    caja(B, 'paint', fr, u - 0.063, u + 0.063, v - 0.083, v + 0.083, 0.010, 0.0108, (0.66, 0.58, 0.44, 1), 'f', celda=celda)


def placa_calle(B, fr, u, v, celda):
    caja(B, 'paint', fr, u - 0.27, u + 0.27, v - 0.17, v + 0.17, 0.0, 0.018, (0.67, 0.66, 0.63, 1), 'frltb', celda=celda)
    for s in (-1, 1):
        for t in (-1, 1):
            caja(B, 'iron', fr, u + s * 0.245 - 0.007, u + s * 0.245 + 0.007, v + t * 0.145 - 0.007, v + t * 0.145 + 0.007, 0.018, 0.021, (0.2, 0.2, 0.2, 1), 'f', celda=celda)


def cables(B, fr, linea, celda, rnd, n=None, muro=(1, 1, 1, 1), cerca=False, negro=None):
    """Mazo de cables grapado: linea [(u, v)], de un extremo a otro de la fachada, ya con sus subidas y bajadas.
    Son varios hilos finos (8-11 mm) pegados, cada uno con su lomo redondo: encalados con el muro (fotos 033, 036 y 045) o negros y trenzados
    (025 y 032), con grapas y, de vez en cuando, su caja de empalme. El suelto de encima va aparte."""
    n = min(2, n or rnd.choice([1, 2, 2])) if cerca else 1
    U, V, W = (np.array(k) for k in (fr.U, fr.V, fr.W))
    negro = rnd.random() < 0.38 if negro is None else negro
    q = curva([(a, c) for a, c in linea], 0.13, 1)
    largo = float(np.hypot(*(q[1:] - q[:-1]).T).sum())
    for i in range(n):
        if i == 0:
            h, r = (2, 0.0066) if cerca else (1, 0.013)
            c = (0.028, 0.028, 0.030, 1) if negro else tuple(0.80 * k for k in muro[:3]) + (1,)
        else:
            h, r = 1, 0.0045
            c = rnd.choice([(0.03, 0.03, 0.032, 1), (0.16, 0.16, 0.155, 1), (0.42, 0.41, 0.38, 1)])
        s, p = (0.0, 0.036)[i], []
        for a, e in zip(q, q[1:]):                                        # puntos de grapa cada metro y medio: entre una y otra el mazo cuelga un dedo
            m = max(1, int(np.hypot(*(e - a)) / (2.1 if cerca and i == 0 else 3.6) + 0.5))
            p += [a + (e - a) * k / m + (0.0, s + (rnd.uniform(-0.014, 0.004) if p and m > 1 else 0.0)) for k in range(m)]
        p = np.array(p + [q[-1] + (0.0, s)])
        t = _norm(np.gradient(p, axis=0))
        t = np.stack([-t[:, 1], t[:, 0]], 1)                              # de través, en el plano del muro
        O, d = np.array(fr.O) + p[:, :1] * U + p[:, 1:] * V, t[:, :1] * U + t[:, 1:] * V
        w_ = np.broadcast_to(W, d.shape)
        P, N, C = [], [], []
        for k in range(h):
            x = (k - (h - 1) / 2) * 2 * r
            w = 0.009 + (0.004 if h == 2 and k == 1 else 0.0)
            X = [O + d * (x + r) + W * w, O + d * x + W * (w + r * 1.25), O + d * (x - r) + W * w]
            M = [_norm(d + 0.35 * w_), w_, _norm(0.35 * w_ - d)]
            f = rnd.uniform(0.80, 1.12) if not negro else 1.0
            for j in (0, 1):
                P.append(np.stack([X[j][:-1], X[j][1:], X[j + 1][1:], X[j + 1][:-1]], 1))
                N.append(np.stack([M[j][:-1], M[j][1:], M[j + 1][1:], M[j + 1][:-1]], 1))
                C.append(np.tile([min(1.0, c[0] * f), min(1.0, c[1] * f), min(1.0, c[2] * f), 1.0], (len(P[-1]), 1)))
        N = np.concatenate(N)
        quads(B, 'plastic', np.concatenate(P), None, N.mean(1), np.concatenate(C), 'vc', N, celda)
        if i == 0 and cerca:                                              # grapas
            e = np.flatnonzero(np.hypot(*(p[1:] - p[:-1]).T) > 0.35) + 1
            e = e[:-1] if len(e) > 1 else e[:0]
            if len(e):
                a, m = O[e], h * r + 0.004
                l = np.stack([t[e][:, 1], -t[e][:, 0]], 1)
                l = (l[:, :1] * U + l[:, 1:] * V) * 0.007
                D = d[e] * m
                z0, z1 = W * 0.002, W * (0.013 + r * 1.3)
                F = np.stack([a - l - D + z1 * 0.8, a + l - D + z1 * 0.8, a + l + D + z1, a - l + D + z1], 1)
                quads(B, 'iron', F, None, W, (0.24, 0.24, 0.23, 1) if negro else tuple(0.62 * k for k in muro[:3]) + (1,), 'vc', celda=celda)
    if cerca and largo > 2.5 and rnd.random() < 0.34:                     # caja de empalme colgada del mazo
        k = rnd.uniform(0.25, 0.75) * largo
        s = np.concatenate(([0], np.cumsum(np.hypot(*(q[1:] - q[:-1]).T))))
        u, v = float(np.interp(k, s, q[:, 0])), float(np.interp(k, s, q[:, 1]))
        c = (0.34, 0.34, 0.33, 1) if negro else tuple(0.74 * k_ for k_ in muro[:3]) + (1,)
        bloque(B, 'plastic', fr, u - 0.055, u + 0.055, v - 0.115, v - 0.012, 0.0, 0.048, c, celda, 0.008)
        aro(B, 'plastic', fr, u - 0.045, u + 0.045, v - 0.105, v - 0.022, 0.004, 0.0485, tuple(0.5 * k_ for k_ in c[:3]) + (1,), celda)


def caja_empalme(B, fr, u, v, celda, c=(0.36, 0.36, 0.35, 1)):
    """La caja donde muere o de donde sale un cable: sin ella parecía cortado en mitad de la pared."""
    bloque(B, 'plastic', fr, u - 0.06, u + 0.06, v - 0.085, v + 0.075, 0.0, 0.052, c, celda, 0.008)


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
