"""El cráter de la plaza del barrio (mp_jaen): media luna de hormigón blanco de caras planas, abierta al este.

El perfil es el del trazado (elemento «crater»): el borde mide lo que dice alto(ángulo) (2,2 m al suroeste, 1,5 a los lados, 0,35 en la boca);
fondo llano hasta r 3,6, ladera por dentro hasta 7,4, coronación de un metro y ladera por fuera hasta 12,4. Todo se sube andando (28–30°).
  relieve(x, z)     lo que sobresale de la plaza, exacto en las caras (arrays); los peldaños y el tobogán van encima
  HORMIGON          contorno del hormigón: por el sur llega al pie; por el oeste, norte y este la ladera de fuera es la rampa de goma verde
  construir(B, suelo)   suelo(x, z): cota de la plaza sin cráter
Ángulos en planta: 0 = +x, 90 = +z (en grados); D = ángulo menos RUMBO, el del punto más alto.
"""
import math

import numpy as np

from . import base as b

C, RUMBO, ALTO = (-8.3, -2.1), math.degrees(math.atan2(.72, -.45)), 2.2
MAT = 'mp_hormigon_blanco'
BLANCO = (1.0, 1.0, 1.0, 0.0)                     # COLOR_0.a = cuánto lo han pulido
CLARO = .88                                       # el hormigón a pleno sol, mojado y a contraluz se quemaba con 1
# nudos: D, radio del pie de dentro y radio del pie de fuera
NUDOS = [(-180, 3.45, 12.3), (-152, 3.75, 12.4), (-124, 3.40, 12.2), (-104, 3.80, 12.4), (-87, 3.45, 12.1), (-70, 3.75, 12.4), (-52, 3.45, 12.1), (-34, 3.72, 12.4), (-16, 3.50, 12.2),
         (2, 3.78, 12.4), (19, 3.50, 12.15), (37, 3.72, 12.4), (55, 3.45, 12.2), (72, 3.75, 12.4), (88, 3.50, 12.2), (104, 3.78, 12.4), (122, 3.42, 12.2), (150, 3.75, 12.4)]
DURO = (-124, 37)                                 # D entre los que la ladera de fuera es de hormigón; en lo demás, goma verde
R1, R2 = 7.4, 8.4                                 # coronación
ONDAS = lambda x, z: 0.0                          # noqa: E731  las lomas de la plaza, que empiezan a once metros del centro: las pasa ja_plaza


def alto(D):
    """Altura del borde según el ángulo: la fórmula del trazado (plano.py)."""
    return np.interp(np.cos(np.radians(D)), [-1, -.35, .2, .75, 1], [.35, .6, 1.5, ALTO, ALTO])


def pt(D, r):
    a = math.radians(D + RUMBO)
    return C[0] + r * math.cos(a), C[1] + r * math.sin(a)


N = len(NUDOS)
_A = [pt(D, r) + (0.0,) for D, r, _ in NUDOS]
_B = [pt(D, R1) + (float(alto(D)),) for D, _, _ in NUDOS]
_C = [pt(D, R2) + (float(alto(D)) - .03,) for D, _, _ in NUDOS]
_D = [pt(D, r) + (0.0,) for D, _, r in NUDOS]


def duro(j):
    """¿Es de hormigón la cara de fuera entre el nudo j y el siguiente?"""
    return DURO[0] <= NUDOS[j][0] < DURO[1]


def _caras():
    T = []
    for j in range(N):
        k = (j + 1) % N
        T.append((_A[j], _A[k], (*C, 0.0)))
        for p, q in ((_A, _B), (_B, _C), (_C, _D)):
            if j % 2:
                T += [(p[j], q[j], q[k]), (p[j], q[k], p[k])]
            else:
                T += [(p[j], q[j], p[k]), (q[j], q[k], p[k])]
    return np.array(T)


_T = _caras()


def relieve(x, z):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    out, falta = np.zeros(x.shape), np.hypot(x - C[0], z - C[1]) < 12.5
    for a, c, d in _T:
        det = (c[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (c[1] - a[1])
        u = ((x - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (z - a[1])) / det
        v = ((c[0] - a[0]) * (z - a[1]) - (x - a[0]) * (c[1] - a[1])) / det
        m = falta & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        out[m] = (a[2] + u * (c[2] - a[2]) + v * (d[2] - a[2]))[m]
        falta &= ~m
    return np.maximum(out, 0)


def _contorno():
    """Anillo del hormigón visto en planta (area > 0)."""
    out = []
    for j in range(N):
        antes, ahora = duro(j - 1), duro(j)
        if ahora and not antes:
            out += [_C[j][:2], _D[j][:2]]
        elif antes and not ahora:
            out += [_D[j][:2], _C[j][:2]]
        else:
            out.append((_D if ahora else _C)[j][:2])
    return out


HORMIGON = _contorno()


# ------------------------------------------------------------------------------------------------ mallas con color por vértice
def malla_c(B, mat, pts, tris, uvs, cols, modo='lm', suave=False, normales=None, celda=None):
    """Como base.malla, con un color RGBA por vértice."""
    if not tris:
        return
    celda = celda or b.geo.cell_of(sum(p[0] for p in pts) / len(pts), sum(p[2] for p in pts) / len(pts))
    q = B.bucket(mat, modo, celda)
    k = len(q.col)
    b.malla(B, mat, pts, tris, uvs, (1, 1, 1, 1), modo, suave, normales, celda)
    q.col[k:] = [v for t in tris for i in t for v in cols[i]]


def _lerp(p, q, t):
    return tuple(a + (c - a) * t for a, c in zip(p, q))


def _tri(p, q, r, n):
    """Divide un triángulo en n² iguales: ([(x, z, h)…], [índices])."""
    V, ix = [], {}
    for i in range(n + 1):
        for j in range(n + 1 - i):
            ix[i, j] = len(V)
            V.append(tuple(p[k] + (q[k] - p[k]) * i / n + (r[k] - p[k]) * j / n for k in range(3)))
    T = []
    for i in range(n):
        for j in range(n - i):
            T.append((ix[i, j], ix[i + 1, j], ix[i, j + 1]))
            if i + j < n - 1:
                T.append((ix[i + 1, j], ix[i + 1, j + 1], ix[i, j + 1]))
    return V, T


def _pulido(x, z):
    """Dónde lo han pulido: la coronación, los dos lados del tobogán, el pie de las laderas y el paso de la boca."""
    d, a = math.hypot(x - C[0], z - C[1]), math.degrees(math.atan2(z - C[1], x - C[0])) - RUMBO
    a = (a + 180) % 360 - 180
    g = lambda v, m, s: math.exp(-((v - m) / s) ** 2)  # noqa: E731
    boca = g(abs(a), 150, 30) * .30
    return min(.62, .22 * g(d, 7.8, .8) + .50 * g(a, -9, 9) * g(d, 5.4, 2.0) + .34 * g(a, 62, 13) * g(d, 5.6, 1.8) + .20 * g(d, 3.9, .7) + boca * g(d, 7, 3))


def _tono(rn, x, z, h, a_):
    """Sombra de mugre: junto al suelo y, en las laderas, el agua sucia que baja de la coronación a regueros de medio metro."""
    d, a = math.hypot(x - C[0], z - C[1]), math.atan2(z - C[1], x - C[0])
    k = CLARO * (1 - .15 * math.exp(-max(0, h) / .22) * (1 if d > 3.3 else .3))
    if d > R2 or 3.9 < d < R1:
        s = a * 10
        f = math.sin(3.1 * s + 1.5 * math.sin(.7 * s + 1)) * .6 + math.sin(6.3 * s + 2.1 * math.sin(.43 * s)) * .4
        t = (d - R2) / 3.9 if d > R2 else (R1 - d) / 3.6                       # 0 arriba, 1 al pie
        k *= 1 - (.17 if d > R2 else .10) * max(0, f) ** .8 * min(1, .35 + 1.3 * t) - .05 * max(0, -f) * t
        return (a_ * k, a_ * k * (1 - .10 * (CLARO - k)), a_ * k * (1 - .30 * (CLARO - k)))
    return (a_ * k, a_ * k, a_ * k * (.985 if h < .3 else 1.0))


def construir(B, suelo, ondas=None):
    global ONDAS
    ONDAS = ondas or ONDAS
    rn = b.azar('ja_crater')
    S = lambda p: (p[0], float(suelo(p[0], p[1])) + p[2], p[1])  # noqa: E731

    def cara(p, q, r, n, org, ab, tono, modo='lm'):
        """Triángulo del cráter dividido; org: origen de la UV (x, z, h); ab: (dirección a nivel, dirección de ladera) en 3D. Hacia arriba."""
        V, T = _tri(p, q, r, n)
        P = [S(v) for v in V]
        nn = b.geo.poly_normal([P[i] for i in T[0]])
        if nn[1] < 0:
            T = [t[::-1] for t in T]
        o = S(org)
        uv = []
        for w in P:
            e = [w[k] - o[k] for k in range(3)]
            uv.append((sum(e[k] * ab[0][k] for k in range(3)) + ab[2], sum(e[k] * ab[1][k] for k in range(3)) + ab[3]))
        malla_c(B, MAT, P, T, uv, [(*_tono(rn, v[0], v[1], v[2], tono), _pulido(v[0], v[1])) for v in V], modo)

    def ejes(p, q, org, du, dv):
        """Ejes de la UV de un faldón: u a lo largo de p→q (a nivel), v ladera arriba desde su punto `org`."""
        u = b.geo.v_norm((q[0] - p[0], 0.0, q[1] - p[1]))
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        f = (org[0] - m[0], org[2] - m[2] if len(m) > 2 else org[1] - m[1])
        h = (f[0] - u[0] * (f[0] * u[0] + f[1] * u[2]), f[1] - u[2] * (f[0] * u[0] + f[1] * u[2]))
        L = math.hypot(*h)
        inc = (org[2] - (p[2] + q[2]) / 2) / max(L, 1e-6)
        v = b.geo.v_norm((h[0] / L, inc, h[1] / L))
        return (u, v, du, dv)

    for j in range(N):
        k = (j + 1) % N
        t_ = 1 + rn.uniform(-.035, .03)
        du, dv = rn.choice((0.0, .75, 1.5, 2.25)) + rn.uniform(-.05, .05), rn.choice((0.0, 1.0, 2.0))
        cen = (*C, -.02)
        cara(_A[j], _A[k], cen, 4, (*C, 0.0), ((1, 0, 0), (0, 0, -1), 0.4, 0.7), 1.0)
        # ladera de dentro: las dos caras con la misma trama, que cuelga del borde
        ab = ejes(_A[j], _A[k], _lerp(_B[j], _B[k], .5), du, dv)
        for t in ([(_A[j], _B[j], _B[k]), (_A[j], _B[k], _A[k])] if j % 2 else [(_A[j], _B[j], _A[k]), (_B[j], _B[k], _A[k])]):
            cara(*t, 7, _lerp(_B[j], _B[k], .5), ab, t_ * (1 + rn.uniform(-.02, .02)))
        # coronación: con los dos cantos matados a 45°
        for (p, q, r0, r1, baja) in ((_B, _C, .035, .965, 0.0),):
            i0, i1, o0, o1 = (_lerp(p[j], q[j], r0), _lerp(p[k], q[k], r0), _lerp(p[j], q[j], r1), _lerp(p[k], q[k], r1))
            ab2 = ejes(_B[j], _B[k], _lerp(_C[j], _C[k], .5), du, 0.0)
            for t in ((i0, o0, o1), (i0, o1, i1)):
                cara(*(tuple((v[0], v[1], v[2] + .012)) for v in t), 2, _lerp(_B[j], _B[k], .5), ab2, t_ * 1.02)
            up = lambda v: (v[0], v[1], v[2] + .012)  # noqa: E731
            for t in ((_B[j], up(i0), up(i1)), (_B[j], up(i1), _B[k]), (up(o0), _C[j], _C[k]), (up(o0), _C[k], up(o1))):
                cara(*t, 1, _lerp(_B[j], _B[k], .5), ab2, t_ * 1.05, 'vc')
        if duro(j):
            ab = ejes(_D[j], _D[k], _lerp(_C[j], _C[k], .5), du + .3, dv)
            for t in ([(_C[j], _D[j], _D[k]), (_C[j], _D[k], _C[k])] if j % 2 else [(_C[j], _D[j], _C[k]), (_D[j], _D[k], _C[k])]):
                cara(*t, 10, _lerp(_C[j], _C[k], .5), ab, t_ * (1 + rn.uniform(-.05, .03)))
    _juntas(B, S)
    _gradas(B, S, -62, -38, 5)
    _peldanos(B, S, 26, 3.55, R1 + .02, 1.55, True)
    _peldanos(B, S, -44, 12.05, R2 - .02, 1.75, False)
    _tobogan(B, S, -7)
    _presas(B, S, rn)
    _cuerdas(B, S)
    _sumidero(B, S)


def _juntas(B, S):
    """Junta de retracción en cada nudo: tira oscura de 12 mm a 2 mm de la cara. Y las del encofrado, a nivel por media ladera, más la raya
    de mugre donde el hormigón topa con la goma: desde el oeste la ladera se leía como una cuña lisa, sin nada que dijera su tamaño."""
    def raya(p, q, w, c, sube=.0042):
        """tira de ancho w de p a q pegada a la cara, partida cada 30 cm porque la ladera dobla por la diagonal."""
        n = max(1, round(math.dist(p[:2], q[:2]) / .30))
        ux, uz = (q[0] - p[0]) / math.dist(p[:2], q[:2]), (q[1] - p[1]) / math.dist(p[:2], q[:2])
        y = lambda x, z: float(S((x, z, float(relieve(x, z)) + sube))[1]) + max(0.0, float(ONDAS(x, z)) if math.hypot(x - C[0], z - C[1]) > 11 else 0.0)  # noqa: E731
        pts = [(x, y(x, z), z) for x, z in [(p[0] + (q[0] - p[0]) * i / n - uz * w / 2 * s, p[1] + (q[1] - p[1]) * i / n + ux * w / 2 * s) for i in range(n + 1) for s in (1, -1)]]
        t = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]
        if b.geo.poly_normal([pts[i] for i in t[0]])[1] < 0:
            t = [f[::-1] for f in t]
        b.malla(B, 'flat', pts, t, [(0, 0)] * len(pts), c, 'vc')

    for j in range(N):
        k = (j + 1) % N
        if duro(j):
            raya(_lerp(_C[j], _D[j], .52), _lerp(_C[k], _D[k], .52), .026, (.16, .152, .138, .9))
            raya(_D[j], _D[k], .05, (.115, .11, .095, .92))
        else:
            raya(_C[j], _C[k], .035, (.13, .125, .11, .92), .011)              # el canto de la coronación levanta hasta 12 mm
        for m in (j, k) if duro(j) and not (duro(j - 1) and duro(k)) else ():
            if not (duro(j - 1) if m == j else duro(k)):
                raya(_C[m], _D[m], .05, (.115, .11, .095, .92))
        if not -64 < NUDOS[j][0] < 30:                                       # por dentro, donde no hay gradas ni tobogán
            raya(_lerp(_B[j], _A[j], .55), _lerp(_B[k], _A[k], .55), .010, (.20, .19, .175, .9))
    for j in range(N):
        L = [(_A[j], _B[j])] + ([(_C[j], _D[j])] if duro(j) or duro(j - 1) else []) + ([(_lerp((*C, 0), _A[j], .09), _A[j])] if j % 3 == 0 else [])
        for p, q in L:
            d = b.geo.v_norm((q[1] - p[1], 0, -(q[0] - p[0])))
            e = lambda v, s: (v[0] + d[0] * .004 * s, v[1] + d[2] * .004 * s, v[2] + .0042)  # noqa: E731
            pts = [S(e(p, 1)), S(e(p, -1)), S(e(q, -1)), S(e(q, 1))]
            t = [(0, 1, 2, 3)] if b.geo.poly_normal(pts)[1] > 0 else [(3, 2, 1, 0)]
            b.malla(B, 'flat', pts, t, [(0, 0)] * 4, (.17, .165, .152, .9), 'vc')


def _marco(D):
    """Eje radial del ángulo D: función (r, s, h) → (x, z, h), con s hacia la izquierda de quien mira hacia fuera."""
    a = math.radians(D + RUMBO)
    c, s = math.cos(a), math.sin(a)
    return lambda r, w, h: (C[0] + r * c + w * s, C[1] + r * s - w * c, h)


def _caja(B, S, E, mat, pts_sup, abajo, tinte, modo='vc', cantos=True, bisel=.012):
    """Prisma de tapa horizontal: pts_sup [(x, z, h)…] en orden de area() > 0, lados hasta `abajo` (altura por vértice o número)."""
    n = len(pts_sup)
    ab = abajo if isinstance(abajo, (list, tuple)) else [abajo] * n
    if b.area([p[:2] for p in pts_sup]) < 0:
        pts_sup, ab = pts_sup[::-1], list(ab)[::-1]
    cx, cz = sum(p[0] for p in pts_sup) / n, sum(p[1] for p in pts_sup) / n
    met = lambda p: (p[0] + (cx - p[0]) * bisel / max(.05, math.hypot(cx - p[0], cz - p[1])), p[1] + (cz - p[1]) * bisel / max(.05, math.hypot(cx - p[0], cz - p[1])), p[2])  # noqa: E731
    T = [S(met(p)) for p in pts_sup]
    o = T[0]
    u = b.geo.v_norm((T[1][0] - o[0], 0, T[1][2] - o[2]))
    uv = lambda p: ((p[0] - o[0]) * u[0] + (p[2] - o[2]) * u[2] + E[0], (p[0] - o[0]) * u[2] - (p[2] - o[2]) * u[0] + E[1])  # noqa: E731
    B.quad_uv(mat, T[::-1], [uv(p) for p in T[::-1]], tinte, modo)
    for i in range(n):
        k = (i + 1) % n
        p, q = pts_sup[i], pts_sup[k]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < .02:
            continue
        p1, q1 = S((p[0], p[1], p[2] - bisel)), S((q[0], q[1], q[2] - bisel))
        B.quad_uv(mat, [q1, p1, T[i], T[k]], [(0, 0), (L, 0), (L, bisel * 1.4), (0, bisel * 1.4)], (min(1, tinte[0] * 1.08), min(1, tinte[1] * 1.08), min(1, tinte[2] * 1.08), tinte[3]), 'vc')
        p0, q0 = S((p[0], p[1], ab[i])), S((q[0], q[1], ab[k]))
        if p1[1] - p0[1] > .005 or q1[1] - q0[1] > .005:
            B.quad_uv(mat, [q0, p0, p1, q1], [(E[0], q0[1] - q1[1]), (E[0] + L, p0[1] - p1[1]), (E[0] + L, 0), (E[0], 0)], tinte, modo)


def _peldanos(B, S, D, r_pie, r_alto, ancho, dentro):
    """Escalera tallada en la ladera: ocho peldaños de unos 27 cm entre el pie y la coronación."""
    M, H = _marco(D), float(alto(D))
    n = max(3, round(H / .275))
    sg = 1 if r_alto > r_pie else -1
    for i in range(n):
        ra, rb = r_pie + (r_alto - r_pie) * i / n, r_pie + (r_alto - r_pie) * (i + 1) / n
        h = H * (i + 1) / n + (.012 if i == n - 1 else 0)
        w = ancho / 2 + .06 * (i % 2)
        P = [M(ra, -w, h), M(ra, w, h), M(rb, w, h), M(rb, -w, h)]
        ab = [float(relieve(p[0], p[1])) - .05 for p in P]
        _caja(B, S, (i * .37, i * .61), MAT, P, ab, (.97, .97, .96, .30), 'vc')
        t = .028                                                            # banda antideslizante, a dos dedos del canto
        q = [M(ra + sg * .05, -w + .10, h + .0042), M(ra + sg * .05, w - .10, h + .0042), M(ra + sg * (.05 + t), w - .10, h + .0042), M(ra + sg * (.05 + t), -w + .10, h + .0042)]
        q = q if b.area([p[:2] for p in q]) < 0 else q[::-1]
        B.quad_uv('flat', [S(p) for p in q], [(0, 0)] * 4, (.045, .045, .045, .9), 'vc')


def _gradas(B, S, D0, D1, n):
    """Gradas anchas para sentarse, de 37 cm, entre los ángulos D0 y D1."""
    K = 3
    for i in range(n):
        for k in range(K):
            a, c = D0 + (D1 - D0) * k / K, D0 + (D1 - D0) * (k + 1) / K
            P, ab = [], []
            for D, f in ((a, i), (c, i), (c, i + 1), (a, i + 1)):
                r = 3.62 + (R1 - .02 - 3.62) * f / n
                H = float(alto((D0 + D1) / 2))
                x, z = pt(D, r)
                P.append((x, z, H * (i + 1) / n))
                ab.append(float(relieve(x, z)) - .05)
            _caja(B, S, (k * 1.1, i * .8), MAT, P, ab, (.985, .985, .975, .22 if i else .34), 'lm')


def _tobogan(B, S, D):
    """Tobogán amarillo encajado en la ladera más alta: canal de polietileno, labios redondos y arco de agarre arriba."""
    M, H = _marco(D), float(alto(D))
    AM, AM2 = b.hexa('#f2b21c', (.82, .82, .81)), b.hexa('#d9920f', (.82, .82, .81))
    eje = [(8.05, H + .05), (7.55, H + .05), (7.25, H - .07), (6.9, H - .28)]                       # (radio, altura del fondo)
    cara = lambda r: max(float(relieve(*M(r, s, 0)[:2])) for s in (-.37, -.18, 0, .18, .37))  # noqa: E731
    eje = [(r, max(h, cara(r) + .035)) for r, h in eje] + [(r, cara(r) + .035) for r in (6.45, 6.0, 5.5, 5.0, 4.5)] + [(4.15, cara(4.15) + .06), (3.75, .15), (3.35, .09), (2.95, .08)]
    seccion = [(-.37, -.16), (-.37, .135), (-.345, .165), (-.30, .165), (-.275, .135), (-.25, .05), (-.19, .008), (0, 0), (.19, .008), (.25, .05), (.275, .135), (.30, .165), (.345, .165), (.37, .135), (.37, -.16)]
    pts, uv, tris = [], [], []
    L = 0
    for i, (r, h) in enumerate(eje):
        L += math.dist(eje[i - 1], eje[i]) if i else 0
        w = 0
        for j, (s, v) in enumerate(seccion):
            w += math.dist(seccion[j - 1], seccion[j]) if j else 0
            pts.append(S(M(r, s, h + v)))
            uv.append((w, L))
    m = len(seccion)
    for i in range(len(eje) - 1):
        for j in range(m - 1):
            tris.append((i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j))
    if b.geo.poly_normal([pts[i] for i in tris[6]])[1] < 0:
        tris = [t[::-1] for t in tris]
    b.malla(B, 'mp_polietileno', pts, tris, uv, AM, 'vc', True)
    b.col_tris(B, pts, [t for q in tris for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))], 'plastic')
    for i, inv in ((0, False), (len(eje) - 1, True)):                         # testas
        f = [pts[i * m + j] for j in range(m)]
        n = b.geo.poly_normal(f)
        fuera = M(1 if i == 0 else -1, 0, 0)
        d = (fuera[0] - C[0]) * n[0] + (fuera[1] - C[1]) * n[2]
        B.quad_uv('mp_polietileno', f if d > 0 else f[::-1], [(q[0], q[1]) for q in f], AM2, 'vc')
    arco = [S(M(7.62 + .10 * math.sin(t * math.pi), .44 * math.cos(t * math.pi), H - .04 + .98 * min(1, 1.35 * math.sin(t * math.pi)) ** .55)) for t in [i / 14 for i in range(15)]]
    B.tube('flat', arco, .024, 8, (*b.hexa('#c8281e')[:3], .38))
    for s in (-.44, .44):
        B.cylinder('flat', S(M(7.62, s, H + .010)), .06, .014, 10, (.35, .35, .36, .4), 'vc')


def _presas(B, S, rn):
    """Presas de trepa atornilladas: cuatro formas de resina de colores, repartidas por dos caras como una vía."""
    COL = [b.hexa(c) for c in ('#e0532a', '#f0b323', '#2f7fc4', '#8a2f3c', '#3f9b6b', '#e8e4da')]

    def presa(D, r, s, tam, col):
        x, z = pt(D, r)
        x, z = x + s * .0, z + s * .0
        e = .05
        h = lambda x_, z_: float(relieve(x_, z_)) + float(S((x_, z_, 0))[1])  # noqa: E731
        y = h(x, z)
        n = b.geo.v_norm((-(h(x + e, z) - h(x - e, z)) / (2 * e), 1.0, -(h(x, z + e) - h(x, z - e)) / (2 * e)))
        u = b.geo.v_norm(b.geo.v_cross(n, (math.cos(rn.uniform(0, 6.28)), 0, math.sin(rn.uniform(0, 6.28)))))
        v = b.geo.v_cross(n, u)
        m, est, giro = 9, rn.uniform(.62, 1.0), rn.uniform(0, 6)
        capas = [(1.0, 0.0), (1.04, .22), (.86, .62), (.50, .92), (0, 1.0)]
        al = tam * rn.uniform(.55, .85)
        R = [1 + .16 * math.sin(3 * (i / m * 6.283) + giro) + rn.uniform(-.06, .06) for i in range(m)]
        P, T = [], []
        for k, (f, q) in enumerate(capas):
            for i in range(m if f else 1):
                a = i / m * 2 * math.pi
                c1, c2 = f * tam * R[i] * math.cos(a), f * tam * est * R[i] * math.sin(a)
                ca = tam * .22 * q
                P.append(tuple((x, y, z)[w] + u[w] * (c1 + ca) + v[w] * c2 + n[w] * (q * al - .004) for w in range(3)))
        for k in range(3):
            T += [(k * m + i, k * m + (i + 1) % m, (k + 1) * m + (i + 1) % m, (k + 1) * m + i) for i in range(m)]
        T += [(3 * m + i, 3 * m + (i + 1) % m, 4 * m) for i in range(m)]
        fn = b.geo.poly_normal([P[i] for i in T[-1]])
        if sum(fn[w] * n[w] for w in range(3)) < 0:
            T = [t[::-1] for t in T]
        b.malla(B, 'mp_polietileno', P, T, [(p[0] * 3, p[2] * 3 + p[1]) for p in P], (*[min(1, c * 1.15) for c in col[:3]], 1), 'vc', True)
        t = b.geo.v_add((x, y, z), b.geo.v_add(b.geo.v_mul(u, tam * .22), b.geo.v_mul(n, al - .006)))
        B.cylinder('flat', t, .009, .006, 6, (.20, .20, .21, .35), 'vc', axis=n)
    for D0, D1, r0, r1, n in ((40, 52, 3.95, 7.1, 17), (-96, -76, 8.9, 11.8, 15)):
        for i in range(n):
            f = (i + .5) / n
            presa(D0 + (D1 - D0) * ((i * .618) % 1), r0 + (r1 - r0) * f, 0, rn.uniform(.055, .105), COL[(i * 7 + (1 if D0 > 0 else 3)) % 6])


def _cuerdas(B, S):
    """Dos maromas con nudos para subir la ladera, atadas a una argolla de la coronación."""
    for D, c in ((60, '#22558f'), (68, '#22558f')):
        M, H = _marco(D), float(alto(D))
        rn = b.azar('cuerda', D)
        x, z, _ = M(7.72, 0, 0)
        B.cylinder('flat', S(M(7.72, 0, H)), .07, .016, 10, (.42, .42, .43, .32), 'vc')
        B.tube('flat', [S(M(7.72 + .035 * math.cos(t), 0, H + .045 + .035 * math.sin(t))) for t in [i * math.pi / 5 for i in range(11)]], .008, 6, (.42, .42, .43, .32))
        P, r = [S(M(7.70, 0, H + .05))], 7.5
        while r > 4.05:
            w = .05 * math.sin((7.5 - r) * 2.3 + D) + rn.uniform(-.008, .008)
            q = M(r, w, 0)
            P.append(S((q[0], q[1], float(relieve(q[0], q[1])) + .022)))
            r -= .17
        for k in range(1, 9):                                                # lo que sobra queda enroscado en el fondo
            q = M(3.9 - .22 * math.sin(k * .8), .30 * math.sin(k * .55) + .1, 0)
            P.append(S((q[0], q[1], float(relieve(q[0], q[1])) + .022)))
        col = (*b.hexa(c)[:3], .85)
        B.tube('flat', P, .016, 6, col)
        for k in range(4, len(P) - 9, 3):
            p, d = P[k], b.geo.v_norm(b.geo.v_sub(P[k + 1], P[k - 1]))
            e = lambda t, f: tuple(p[w] + d[w] * t for w in range(3))  # noqa: E731, B023
            B.tube('flat', [e(-.040, 0), e(-.030, 0)], .020, 7, col)
            for t0, t1, ra, rb in ((-.034, -.012, .017, .034), (-.012, .012, .034, .034), (.012, .034, .034, .017)):
                B.cylinder('flat', e(t0, 0), ra, t1 - t0, 7, col, 'vc', (False, False), rb, d)


def _sumidero(B, S):
    """Rejilla de fundición en lo más bajo del fondo."""
    x, z = C[0] + .15, C[1] - .1
    y = S((x, z, 0))[1] - .014
    B.cylinder('flat', (x, y, z), .225, .010, 20, (.05, .05, .052, .55), 'vc')
    ring = [(x + .215 * math.cos(t), y + .012, z + .215 * math.sin(t)) for t in [i * 2 * math.pi / 20 for i in range(21)]]
    B.tube('flat', ring, .012, 5, (.085, .083, .08, .5))
    for i in range(-4, 5):
        w = math.sqrt(.205 ** 2 - (i * .045) ** 2)
        B.obox('flat', (x + i * .045, y + .004, z), (.018, .012, 2 * w), 0, (.085, .083, .08, .5), 'vc', 'frlt')
