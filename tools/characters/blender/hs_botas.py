# Battle de Barrio - botas del soldado: caña, puntera y horma como superficie implícita, y encima una malla de cuadros
# estructurada (anillos del cerco a la boca de la caña), cordones cruzados con volumen y suela con tacos y arco.
#
# Solo numpy. Se modela la izquierda; la derecha es su espejo y comparte UV (y textura) con ella.
# construir(D, sk) -> dict con las piezas (P, F quads, UV en metros por esquina, id de pieza, pesos) de la bota izquierda.
import math
import numpy as np
import hs_tela as T

N_COL, N_FIL = 40, 25          # columnas (0 = centro delantero, N/2 = costura del talón) y filas del corte
N_SUELA = 72                   # columnas del canto de la suela (tacos de 3 en 3)
Z_CERCO = 0.034                # unión corte - suela
Z_BOCA = 0.250                 # boca de la caña (dentro del bajo del pantalón, que acaba en 0,212)

# huella del corte vista desde arriba (x, y), sentido horario desde el talón por fuera; punta hacia -y
HUELLA = np.array([(.2035, .0590), (.2185, .0545), (.2315, .0400), (.2415, .0100), (.2465, -.0300), (.2525, -.0700),
                   (.2605, -.1100), (.2625, -.1350), (.2590, -.1620), (.2500, -.1900), (.2350, -.2140), (.2160, -.2285),
                   (.1960, -.2325), (.1760, -.2245), (.1610, -.2050), (.1535, -.1780), (.1520, -.1480), (.1555, -.1130),
                   (.1635, -.0720), (.1660, -.0300), (.1670, .0100), (.1750, .0390), (.1880, .0540)])


def catmull(P, n):
    m = len(P)
    t = np.arange(n) * m / n
    i = t.astype(int)
    f = (t - i)[:, None]
    p0, p1, p2, p3 = P[(i - 1) % m], P[i % m], P[(i + 1) % m], P[(i + 2) % m]
    return 0.5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3)


CONT = catmull(HUELLA, 2000)
_y = np.linspace(-0.2320, 0.0588, 400)


def _ancho():
    a, b = [], []
    for y in _y:
        s = np.sign(CONT[:, 1] - y)
        k = np.nonzero(s != np.roll(s, -1))[0]
        x = CONT[k, 0]
        a.append(x.min())
        b.append(x.max())
    return np.array(a), np.array(b)


XA, XB = _ancho()
suave = T.suave


def alto(y):
    """Altura del empeine sobre el suelo en cada estación."""
    return np.interp(y, [-.234, -.228, -.216, -.200, -.180, -.155, -.130, -.108, -.088, -.070, -.045, -.01, .02, .06],
                     [.046, .058, .068, .0745, .0785, .083, .090, .100, .115, .128, .126, .105, .082, .060])


def f_pie(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    a, b = np.interp(y, _y, XA), np.interp(y, _y, XB)
    # fuera de la horma, la distancia al extremo
    fy = np.maximum(np.maximum(_y[0] - y, y - _y[-1]), 0)
    w = np.maximum(0.5 * (b - a), 0.004)
    cx = 0.5 * (a + b)
    # el centro de la pala va algo hacia dentro (dedo gordo)
    h = alto(y)
    zc = 0.050 - 0.012 * suave(-0.20, -0.232, y)
    v = np.where(z > zc, (z - zc) / np.maximum(h - zc, 0.004), (zc - z) * 0.55 / 0.05)
    u = np.abs(x - cx - 0.006 * np.clip(v, 0, 1) * suave(-0.02, -0.12, y) * -1) / w
    q = (u ** 2.5 + np.abs(v) ** 2.2) ** (1 / 2.35)
    return (q - 1) * np.minimum(w, np.maximum(h - 0.03, 0.01)) + fy


def f_cana(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    zs = [.03, .06, .10, .13, .16, .19, .23, .27, .30]
    det = np.interp(z, zs, [.060, .0600, .0520, .0480, .0470, .0460, .0470, .0480, .049])
    dela = np.interp(z, zs, [-.080, -.080, -.0800, -.0785, -.0710, -.0650, -.0620, -.0610, -.061])
    w = np.interp(z, zs, [.0385, .0405, .0445, .0445, .0425, .0415, .0415, .0420, .043])
    cx = np.interp(z, zs, [.2060, .2060, .2060, .2060, .2055, .2045, .2030, .2010, .200])
    cy, ry = 0.5 * (det + dela), 0.5 * (det - dela)
    q = (np.abs((x - cx) / w) ** 2.25 + np.abs((y - cy) / ry) ** 2.25) ** (1 / 2.25)
    return (q - 1) * np.minimum(w, ry) + np.maximum(0.045 - z, 0) * 0.8


def campo(p):
    a, b = f_pie(p), f_cana(p)
    k = 0.020
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def grad(p, e=4e-4):
    g = np.stack([campo(p + np.eye(3)[k] * e) - campo(p - np.eye(3)[k] * e) for k in range(3)], -1) / (2 * e)
    return g


def proyecta(p, it=4):
    for _ in range(it):
        g = grad(p)
        p = p - (campo(p) / np.maximum((g * g).sum(-1), 0.05))[..., None] * g
    return p


def corte():
    """Rejilla (N_FIL + 1, N_COL) sobre la superficie: cada fila corta la bota por un plano que pasa de horizontal (cerco)
    a inclinado (empeine) y otra vez a horizontal (boca)."""
    xe = 0.2055
    # perfiles delante y detrás en el plano medio
    def busca(o, d, L=0.30):
        t = np.linspace(0, L, 1200)
        p = np.stack([np.full(len(t), xe), o[0] + d[0] * t, o[1] + d[1] * t], 1)
        f = campo(p)
        i = np.argmax(f > 0)
        return p[i, 1:]
    pts = [busca((-.16, .034), (-1, 0))]
    for a in np.linspace(5, 88, 40):
        a = math.radians(a)
        pts.append(busca((-.16, .034), (-math.cos(a), math.sin(a))))
    for y in np.linspace(-.155, -.10, 20):
        pts.append(busca((y, .04), (0, 1)))
    for z in np.linspace(.140, Z_BOCA, 30):
        pts.append(busca((-.01, z), (-1, 0)))
    F = np.array(pts)
    F = F[np.concatenate([[True], np.linalg.norm(np.diff(F, axis=0), axis=1) > 1e-3])]
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(F, axis=0), axis=1))])
    t_ = np.linspace(0, s_[-1], 90)
    F = np.stack([np.interp(t_, s_, F[:, k]) for k in (0, 1)], 1)
    for _ in range(12):
        F[1:-1] = 0.25 * F[:-2] + 0.5 * F[1:-1] + 0.25 * F[2:]
    zs = np.linspace(Z_CERCO, Z_BOCA, 60)
    B = np.array([busca((0.0, z), (1, 0)) for z in zs])

    def rep(C, u):
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        return np.stack([np.interp(u * s[-1], s, C[:, k]) for k in (0, 1)], 1)
    u = np.linspace(0, 1, N_FIL + 1)
    Fr, Bk = rep(F, 0.45 * u + 0.55 * u ** 1.9), rep(B, u ** 1.12)
    X = np.zeros((N_FIL + 1, N_COL, 3))
    for j in range(N_FIL + 1):
        f, b = Fr[j], Bk[j]
        c = np.array([xe, *(0.5 * (f + b))])
        if j == 0:
            c = np.array([xe, -0.09, Z_CERCO])
        ax = np.array([0, *(f - b)])
        L = np.linalg.norm(ax)
        ax /= L
        # reparto angular por longitud de arco del anillo
        th = np.linspace(0, 2 * math.pi, 721)[:-1]
        d = np.cos(th)[:, None] * ax + np.sin(th)[:, None] * np.array([1.0, 0, 0])
        lo, hi = np.zeros(len(th)), np.full(len(th), 0.22)
        t = np.linspace(0.004, 0.22, 200)
        q = campo(c + d[:, None] * t[None, :, None])
        i = np.argmax(q > 0, axis=1)
        hi = t[i]
        lo = np.where(i > 0, t[np.maximum(i - 1, 0)], 0)
        for _ in range(18):
            m = 0.5 * (lo + hi)
            v = campo(c + d * m[:, None]) > 0
            hi, lo = np.where(v, m, hi), np.where(v, lo, m)
        R = c + d * hi[:, None]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(R, -1, 0) - R, axis=1))])
        q = np.concatenate([R, R[:1]])
        # columnas simétricas: mitad de fuera y mitad de dentro por separado (0 = delante, N/2 = detrás)
        half = s[360]
        for k in range(N_COL):
            if k <= N_COL // 2:
                a = half * k / (N_COL / 2)
            else:
                a = half + (s[-1] - half) * (k - N_COL / 2) / (N_COL / 2)
            X[j, k] = [np.interp(a, s, q[:, m]) for m in range(3)]
    # relajación sobre la superficie: iguala el reparto sin mover los bordes ni el plano medio
    for it in range(14):
        L = X.copy()
        L[1:-1] = 0.25 * (X[:-2] + X[2:] + np.roll(X, 1, 1)[1:-1] + np.roll(X, -1, 1)[1:-1])
        d = 0.5 * (L - X)
        X[1:-1] += d[1:-1]
        X[1:-1] = proyecta(X[1:-1], 2)
    return X


def cinta(puntos, normales, ancho, alto_):
    """Tira de sección semihexagonal (3 caras) que sigue unos puntos apoyada en la superficie."""
    P, F = [], []
    n = len(puntos)
    for i in range(n):
        t = puntos[min(i + 1, n - 1)] - puntos[max(i - 1, 0)]
        t = t / np.linalg.norm(t)
        nn = normales[i] - t * (normales[i] @ t)
        nn /= np.linalg.norm(nn)
        b = np.cross(nn, t)
        c = puntos[i]
        P += [c - b * ancho / 2, c - b * ancho * 0.26 + nn * alto_, c + b * ancho * 0.26 + nn * alto_, c + b * ancho / 2]
    for i in range(n - 1):
        for k in range(3):
            a = i * 4 + k
            F.append((a, a + 1, a + 5, a + 4))
    return np.array(P), np.array(F)


def param_a_punto(X, NX, r, c):
    """Punto y normal de la rejilla en coordenadas (fila, columna) continuas; la columna es cíclica."""
    r = np.clip(r, 0, X.shape[0] - 1.001)
    i, f = int(r), r - int(r)
    c = c % X.shape[1]
    j, g = int(c), c - int(c)
    j1 = (j + 1) % X.shape[1]
    q = lambda Z: (Z[i, j] * (1 - g) + Z[i, j1] * g) * (1 - f) + (Z[i + 1, j] * (1 - g) + Z[i + 1, j1] * g) * f
    n = q(NX)
    return q(X), n / np.linalg.norm(n)


def lateral(X, NX, r, dist):
    """Punto a `dist` metros (con signo: + hacia fuera del pie) del centro delantero por la fila r. Devuelve su columna."""
    c, ac, sg = 0.0, 0.0, 1 if dist >= 0 else -1
    p0 = param_a_punto(X, NX, r, 0)[0]
    while ac < abs(dist):
        c += 0.1 * sg
        p = param_a_punto(X, NX, r, c)[0]
        ac += np.linalg.norm(p - p0)
        p0 = p
    return c


def corte_uv(X):
    """Patrón del corte en dos piezas, como una bota de verdad: pala (puntera y empeine) y caña (abierta por el talón).
    El talón lleva su contrafuerte aparte. Devuelve por cuadro (fila j, columna k contada desde el talón): UV de sus cuatro
    esquinas y pieza (0 pala, 1 caña, 2 contrafuerte)."""
    n, m = N_COL, len(X)
    col = [(n // 2 + k) % n for k in range(n + 1)]
    G = np.arange(m * (n + 1)).reshape(m, n + 1)
    V = X[:, col].reshape(-1, 3)
    q = np.array([(G[j + 1, k], G[j, k], G[j, k + 1], G[j + 1, k + 1]) for j in range(m - 1) for k in range(n)])
    c = V[q].mean(1)
    pala = c[:, 1] + 0.35 * (c[:, 2] - 0.035) < -0.083
    contra = ~pala & (c[:, 2] < 0.074 + 0.10 * np.clip(c[:, 1] + 0.02, 0, 1))
    cual = np.where(pala, 0, np.where(contra, 2, 1))
    UV, inf = np.zeros((len(q), 4, 2)), []
    for es in range(3):
        i = np.nonzero(cual == es)[0]
        qi = q[i]
        if es == 2:                                            # el contrafuerte no se abre por detrás: cose las columnas 0 y N
            qi = np.where(qi % (n + 1) == n, qi - n, qi)
        vs, inv = np.unique(qi, return_inverse=True)
        qq = inv.reshape(-1, 4)
        ini = int(np.argmin(np.abs(i - (np.median(i)))))
        # empieza por el centro delantero
        cc = V[q[i]].mean(1)
        ini = int(np.argmin(np.abs(cc[:, 0] - 0.2055) + np.abs(cc[:, 2] - np.median(cc[:, 2])) + (cc[:, 1] > 0) * (1 if es < 2 else -1)))
        uv, f = T.desplegar(V[vs], qq, 4000, ini=ini)
        UV[i] = uv[qq]
        inf.append(f)
    return UV, cual, inf


def construir(D=None, sk=None):
    """Bota izquierda completa. Devuelve dict: P, F (quads), UV (por esquina, metros), pz (id de pieza por cara), W (pesos
    calf/foot/ball), ojales (3D), y piezas = nombres."""
    X = corte()
    n = N_COL
    P, F, UV, pz = [], [], [], []
    piezas = ['bota_pala', 'bota_canto', 'bota_planta', 'bota_cordon', 'bota_cana', 'bota_talon']
    ini = 0
    # ---- corte
    g = np.arange((N_FIL + 1) * n).reshape(N_FIL + 1, n)
    V = X.reshape(-1, 3)
    uvq_, es_cana, inf = corte_uv(X)
    for j in range(N_FIL):
        for k in range(n):
            c0 = (n // 2 + k) % n
            c1 = (c0 + 1) % n
            F.append((g[j + 1, c0], g[j, c0], g[j, c1], g[j + 1, c1]))
            UV.append(uvq_[j * n + k])
            pz.append((0, 4, 5)[es_cana[j * n + k]])
    P.append(V)
    NV = T.normales(V, np.array(F))
    s = np.sign(np.einsum('ij,ij->i', NV, grad(V)).mean())
    assert s > 0, 'corte vuelto del revés'
    NX = (NV * s).reshape(X.shape)
    ini = len(V)
    # ---- suela: canto (cinco aros) y planta
    m = N_SUELA
    C = catmull(HUELLA, m)[:, :2][::-1]                          # antihorario visto desde arriba
    fin = catmull(HUELLA, 1440)[::-1]
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(fin, -1, 0) - fin, axis=1))])
    q = np.concatenate([fin, fin[:1]])
    C = np.stack([np.interp(np.arange(m) * s_[-1] / m, s_, q[:, k]) for k in (0, 1)], 1)
    tg = np.roll(C, -1, 0) - np.roll(C, 1, 0)
    nr = np.stack([tg[:, 1], -tg[:, 0]], 1)
    nr /= np.linalg.norm(nr, axis=1, keepdims=True)
    per = s_[-1]
    y = C[:, 1]
    punta = 0.007 * suave(-.165, -.236, y)                       # la punta se levanta un poco
    arco = 0.007 * suave(-.075, -.050, y) * suave(.000, -.022, y)   # hueco delante del tacón
    taco = (np.arange(m) % 3 == 0) * (1 - suave(-.075, -.055, y) * suave(.005, -.015, y))
    #       z (sobre el suelo), saliente, si el taco lo mete
    aros = [(Z_CERCO + 0.0035, 0.0003, 0), (Z_CERCO + 0.0022, 0.0042, 0), (Z_CERCO - 0.0060, 0.0048, 0), (0.0125, 0.0050, 0.30),
            (0.0015, 0.0042, 1.0)]
    A = []
    for z, sal, me in aros:
        o = sal - 0.0045 * me * taco
        zz = np.full(m, z) + punta * (1 - z / 0.06) + arco * (z < 0.02) * (1 if z < 0.01 else 0.4) + 0.0022 * me * taco
        A.append(np.column_stack([C + nr * o[:, None], zz]))
    A.append(np.column_stack([C - nr * 0.016, A[-1][:, 2] + 0.0004]))
    A = np.array(A)
    gs = ini + np.arange(len(aros) * m).reshape(len(aros), m)
    P.append(A[:len(aros)].reshape(-1, 3))
    ini += len(aros) * m
    alt = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(A[:len(aros)], axis=0), axis=2).mean(1))])
    for j in range(len(aros) - 1):
        for k in range(m):
            k1 = (k + 1) % m
            F.append((gs[j, k], gs[j + 1, k], gs[j + 1, k1], gs[j, k1]))
            u0, u1 = per * k / m, per * (k + 1) / m
            UV.append(((u0, -alt[j]), (u0, -alt[j + 1]), (u1, -alt[j + 1]), (u1, -alt[j])))
            pz.append(1)
    # planta: aro del canto (repetido para la arista viva), aro interior y tira central
    pl0 = ini
    P.append(A[-2:].reshape(-1, 3))
    ini += 2 * m
    uvp = lambda v: (-(v[0] - .2055), v[1])
    VP = A[-2:].reshape(-1, 3)
    for k in range(m):
        k1 = (k + 1) % m
        f = (k, m + k, m + k1, k1)
        F.append(tuple(pl0 + i for i in f))
        UV.append([uvp(VP[i]) for i in f])
        pz.append(2)
    k0 = int(np.argmin(C[:, 1]))                                # tira: cose el lado de fuera con el de dentro desde la punta
    for i in range(m // 2):
        a, b, c, d = (k0 + i) % m, (k0 + i + 1) % m, (k0 - i - 1) % m, (k0 - i) % m
        if len({a, b, c, d}) < 3:
            continue
        f = (m + d, m + c, m + b, m + a)
        F.append(tuple(pl0 + i_ for i_ in f))
        UV.append([uvp(VP[i_]) for i_ in f])
        pz.append(2)
    # ---- cordones: ojales a ±17 mm y cruces
    cen = X[:, 0]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(cen, axis=0), axis=1))])
    fila = lambda d: float(np.interp(d, s, np.arange(len(s))))
    s0 = float(np.interp(0.140, -cen[::-1, 1], s[::-1])) if False else float(s[np.argmin(np.abs(cen[:12, 1] + 0.142))])
    paso, nf = 0.0222, 8
    oj = []
    for i in range(nf):
        r = fila(s0 + 0.006 + paso * i)
        fila_o = []
        for sg in (1, -1):
            c = lateral(X, NX, r, sg * (0.0165 + 0.002 * (i == 0)))
            fila_o.append((r, c))
        oj.append(fila_o)
    oj3 = np.array([[param_a_punto(X, NX, *q)[0] for q in f] for f in oj])

    def tramo(a, b, alto_, arq, nseg=6):
        ps, ns = [], []
        for t in np.linspace(0, 1, nseg + 1):
            c0, c1 = a[1], b[1]
            p, nn = param_a_punto(X, NX, a[0] * (1 - t) + b[0] * t, c0 * (1 - t) + c1 * t)
            ps.append(p + nn * (alto_ + arq * math.sin(math.pi * t) - 0.0012 * (abs(t - .5) > .49)))
            ns.append(nn)
        return cinta(np.array(ps), np.array(ns), 0.0058, 0.0024)
    tramos = [tramo(oj[0][0], oj[0][1], 0.0004, 0.0012)]
    for i in range(nf - 1):
        tramos.append(tramo(oj[i][0], oj[i + 1][1], 0.0003, 0.0014))
        tramos.append(tramo(oj[i][1], oj[i + 1][0], 0.0006, 0.0040))
    for V_, F_ in tramos:
        l = np.linalg.norm(V_[4] - V_[0])
        for f in F_:
            F.append(tuple(ini + f))
            uvq = []
            for v in f:
                i, k = divmod(int(v), 4)
                uvq.append((i / 6 * 0.050, (0, .0024, .0052, .0076)[k]))
            UV.append(uvq)
            pz.append(3)
        P.append(V_)
        ini += len(V_)
    P, F, UV, pz = np.concatenate(P), np.array(F), np.array(UV, dtype=float), np.array(pz)
    # orientación: los cuadros de cada pieza miran hacia fuera y la UV no queda vuelta
    q = P[F]
    nf_ = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    ref = np.where(np.isin(pz, (0, 4, 5))[:, None], grad(q.mean(1)), 0)
    ref[pz == 1] = np.c_[(q.mean(1)[pz == 1][:, :2] - np.array([.2055, -.09])), np.zeros((pz == 1).sum())]
    ref[pz == 2] = (0, 0, -1)
    ref[pz == 3] = grad(q.mean(1)[pz == 3])
    mal = np.einsum('ij,ij->i', nf_, ref) < 0
    for p_ in (1, 2, 3):
        if mal[pz == p_].mean() > 0.5:
            F[pz == p_] = F[pz == p_][:, ::-1]
            UV[pz == p_] = UV[pz == p_][:, ::-1]
    d1, d2 = UV[:, 2] - UV[:, 0], UV[:, 3] - UV[:, 1]
    ar = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    for p_ in range(6):
        if np.median(ar[pz == p_]) < 0:
            UV[pz == p_, :, 0] *= -1
    # ---- pesos: caña con la pantorrilla, puntera con la bola del pie
    yb = -0.125 if sk is None else float(sk.leg['l'][3][1])
    wc = suave(0.105, 0.195, P[:, 2])
    wb = suave(yb + 0.022, yb - 0.026, P[:, 1]) * (1 - wc)
    W = np.stack([wc, 1 - wc - wb, wb], 1)
    return dict(P=P, F=F, UV=UV, pz=pz, W=W, ojales=oj3, piezas=piezas, inf=inf, centro=cen, X=X)


def normales_bota(bo):
    """Normales suaves del corte y de los cordones; el canto y la planta de la suela, con su propia arista."""
    return T.normales(bo['P'], bo['F'])


def reducida(bo, uvc, n):
    """Bota lejana sin grietas: n puntos repartidos por la superficie, cada vértice va al suyo y quedan los triángulos con tres distintos.
    Los cordones se quedan en la textura. Devuelve triángulos, UV por esquina y pieza."""
    ve = bo['pz'] != 3
    Fq, uq, pq = bo['F'][ve], uvc[ve], bo['pz'][ve]
    F = np.concatenate([Fq[:, [0, 1, 2]], Fq[:, [0, 2, 3]]])
    U = np.concatenate([uq[:, [0, 1, 2]], uq[:, [0, 2, 3]]])
    Z = np.concatenate([pq, pq])
    P = bo['P']
    vs = np.unique(F)
    # vértices en el mismo sitio (canto y planta, costura del talón): uno solo, con la normal media, para que no se abran grietas
    ce = np.unique(np.round(P[vs] / 0.0012).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
    N = normales_bota(bo)[vs]
    g = np.bincount(ce)
    med = lambda A: (np.stack([np.bincount(ce, A[:, k]) for k in range(3)], 1) / g[:, None])[ce]
    X = np.c_[med(P[vs]), med(N) * 0.010]                          # caras opuestas no se juntan
    el = [int(np.argmin(X[:, 1])), int(np.argmax(X[:, 1])), int(np.argmax(X[:, 2]))]
    d = np.min([((X - X[i]) ** 2).sum(1) for i in el], 0)
    while len(el) < n:                                             # muestreo por el punto más lejano
        el.append(int(d.argmax()))
        d = np.minimum(d, ((X - X[el[-1]]) ** 2).sum(1))
    el = np.array(el)
    cerca = ((X[:, None] - X[el][None]) ** 2).sum(2).argmin(1)
    de = np.zeros(len(P), np.int64)
    de[vs] = vs[el[cerca]]
    G = de[F]
    ok = (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])
    G, U, Z = G[ok], U[ok], Z[ok]
    clave = np.sort(G, 1)
    ar = np.linalg.norm(np.cross(P[F[ok][:, 1]] - P[F[ok][:, 0]], P[F[ok][:, 2]] - P[F[ok][:, 0]]), axis=1)
    _, ini = np.unique(clave[np.argsort(-ar, kind='stable')], axis=0, return_index=True)
    i = np.argsort(-ar, kind='stable')[ini]
    G, U, Z = G[i], U[i], Z[i]
    # UV de cada esquina: la del punto elegido dentro de esa pieza; si el punto es de otra, la del vértice más cercano de la pieza
    tab = {}
    for z in np.unique(pq):
        f, u = Fq[pq == z].ravel(), uq[pq == z].reshape(-1, 2)
        tab[z] = (f, u, P[f])
    V = np.empty_like(U)
    for t in range(len(G)):
        f, u, pp = tab[Z[t]]
        for c in range(3):
            q = ((pp - P[G[t, c]]) ** 2).sum(1)
            m = q <= q.min() + 1e-10
            cu = u[m]
            V[t, c] = cu[((cu - U[t, c]) ** 2).sum(1).argmin()]
    return G, V, Z


if __name__ == '__main__':
    import time
    t = time.time()
    b = construir()
    print('bota', b['P'].shape, len(b['F']) * 2, 'tris', np.bincount(b['pz']) * 2, round(time.time() - t, 1), 's', b['inf'])
