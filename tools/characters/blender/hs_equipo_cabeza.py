# Battle de Barrio - equipo táctico: cabeza (casco de corte alto pintado, casco con funda, gorra, chambergo, cascos de
# comunicación, gafas, antiparras, visor nocturno plegado, braga, pasamontañas).
import math
import numpy as np
from hs_equipo_lib import *


class Boveda:
    """Casquete alrededor del cráneo: dirección (az, el) desde c; az = 0 delante, + hacia +X. Coordenadas de tela: polares
    desde la coronilla (una sola carta, sin costuras a la vista)."""

    def __init__(self, c, radio, borde):
        self.c, self.radio, self.borde = np.asarray(c, float), radio, borde

    def dir(self, az, el):
        return np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], -1)

    def p(self, az, el, h=0.0):
        d = self.dir(az, el)
        return self.c + d * (self.radio(az, el) + h)[..., None]

    def el_borde(self, az):
        """elevación del borde para que caiga a la altura z = borde(az)."""
        z = self.borde(az)
        el = np.zeros_like(az)
        for _ in range(12):
            r = self.radio(az, el)
            el = np.arcsin(np.clip((z - self.c[2]) / r, -.98, .98))
        return el

    def ev(self, az, t, h=0.0):
        """t: 0 en el borde … 1 en la coronilla."""
        az, t = np.broadcast_arrays(np.asarray(az, float), np.asarray(t, float))
        e0 = self.el_borde(az)
        el = e0 + (math.pi / 2 - e0) * t
        return self.p(az, el, h)

    def nor(self, az, t):
        e = 2e-3
        t = np.clip(t, 0, .985)
        du = self.ev(az + e, t) - self.ev(az - e, t)
        dv = self.ev(az, t + e) - self.ev(az, t - e)
        return unit(np.cross(du, dv))

    def sup(self, az0, z0, h=0.0):
        """Superficie métrica local alrededor del punto (az0, altura z0): a = derecha del que mira desde fuera, b = arriba."""
        e0 = math.asin(np.clip((z0 - self.c[2]) / float(self.radio(np.float64(az0), np.float64(0))), -.95, .95))
        for _ in range(8):
            e0 = math.asin(np.clip((z0 - self.c[2]) / float(self.radio(np.float64(az0), np.float64(e0))), -.95, .95))
        r = float(self.radio(np.float64(az0), np.float64(e0)))
        return Sup(lambda a, b: self.p(az0 + a / (r * max(math.cos(e0), .25)), np.clip(e0 + b / r, -1.4, 1.52), h), eps=.0012)


def radio_craneo(cu, extra, oreja=True):
    """Envolvente convexa y muy lisa de las seis cabezas (z por encima de los ojos − 5 cm) + holgura, vista desde c."""
    c = np.array([0, cu.cab_c[1], cu.ojo_z + .012])
    V = np.concatenate(list(cu.Vc.values()))
    V = V[V[:, 2] > cu.ojo_z - .03]
    if not oreja:
        V = V[~((np.abs(V[:, 0]) > .070) & (V[:, 2] < cu.ojo_z + .035) & (np.abs(V[:, 1] - cu.oreja[1]) < .035))]
    naz, nel = 72, 34
    az = np.linspace(-math.pi, math.pi, naz, endpoint=False)
    el = np.linspace(-.75, math.pi / 2, nel)
    AZ, EL = np.meshgrid(az, el, indexing='ij')
    D = np.stack([np.sin(AZ) * np.cos(EL), -np.cos(AZ) * np.cos(EL), np.sin(EL)], -1).reshape(-1, 3)
    P = V - c
    H = np.concatenate([(P @ D[i:i + 400].T).max(axis=0) for i in range(0, len(D), 400)])     # función soporte
    C = D @ D.T
    R = np.where(C > .15, H[None] / np.maximum(C, .15), 9).min(axis=1).reshape(naz, nel)
    R = np.concatenate([R[::1]], 0)
    R = .5 * (R + R[(-np.arange(naz)) % naz])                       # simétrico
    R = suaviza(R, 5, cu=True)
    R[:, -1] = R[:, -1].mean()

    def f(a, e):
        i = (np.asarray(a, float) + math.pi) / (2 * math.pi) * naz
        i0 = np.floor(i).astype(int)
        fi = i - i0
        j = np.clip((np.asarray(e, float) - el[0]) / (el[1] - el[0]), 0, nel - 1.001)
        j0 = np.floor(j).astype(int)
        fj = j - j0
        g = lambda x, y: R[x % naz, y]
        return (g(i0, j0) * (1 - fi) + g(i0 + 1, j0) * fi) * (1 - fj) + (g(i0, j0 + 1) * (1 - fi) + g(i0 + 1, j0 + 1) * fi) * fj + extra
    return c, f


def elipsoide(c, R, ex=2.2):
    """Radio de una superelipsoide lisa ajustada a R (forma de casco, sin copiar el cráneo)."""
    at = lambda a, e: float(R(np.float64(a), np.float64(e)))
    lx = max(at(math.pi / 2, .25), at(math.pi / 2, .0))
    lf, lb, lz = at(0, .30) , at(math.pi, .10), at(0, math.pi / 2)

    def f(az, el):
        dx, dy, dz = np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)
        ly = np.where(dy < 0, lf, lb)
        k = .5 + .5 * np.tanh(-dy / .15)
        ly = lb + (lf - lb) * k
        return (np.abs(dx / lx) ** ex + np.abs(dy / ly) ** ex + np.abs(dz / lz) ** ex) ** (-1 / ex)
    # escala para que quede fuera de la holgura en todas partes
    az, el = np.meshgrid(np.linspace(-math.pi, math.pi, 73), np.linspace(-.1, 1.5, 24), indexing='ij')
    k = np.quantile(R(az, el) / f(az, el), .97)
    return lambda a, e: f(a, e) * k


def curva_borde(pares):
    """Altura del borde por ángulo (grados desde el frente, simétrico), con enlaces suaves (PCHIP casero)."""
    g = np.radians([p[0] for p in pares])
    z = np.array([p[1] for p in pares])
    gx = np.linspace(0, math.pi, 361)
    v = np.interp(gx, g, z)
    k = np.ones(25) / 25
    ext = np.concatenate([v[25:0:-1], v, v[-2:-27:-1]])
    for _ in range(3):
        ext = np.convolve(ext, k, 'same')
        ext[:12], ext[-12:] = ext[12], ext[-13]
    v = ext[25:-25]
    return lambda az: np.interp(np.abs((np.asarray(az, float) + math.pi) % (2 * math.pi) - math.pi), gx, v)


def casquete(A, B, V, mat, relieve=None, naz=300, nt=150, grosor=.008, dentro='espuma', lin_az=64, lin_t=(0, .02, .07, .14, .22, .30, .39, .48, .57, .66, .75, .83, .91, 1), dens=1.0, h_baja=.0006):
    """Casquete completo en alta y baja con carta polar desde la coronilla."""
    az = np.linspace(-math.pi, math.pi, naz + 1)
    t = np.linspace(0, 1, nt) ** 1.0
    AZ, T = np.meshgrid(az, t, indexing='ij')
    N = V.nor(AZ, T)
    h = relieve(AZ, T, V) if relieve else 0 * AZ
    P = V.ev(AZ, T) + N * h[..., None]
    P[:, -1] = P[:, -1].mean(axis=0)
    # coordenadas de tejido polares
    s = np.concatenate([np.zeros((naz + 1, 1)), np.cumsum(np.linalg.norm(np.diff(V.ev(AZ, T), axis=1), axis=2), axis=1)], 1)
    rho = s[:, -1:] - s
    U = np.stack([rho * np.sin(AZ), rho * np.cos(AZ)], -1)
    I, J = np.meshgrid(np.arange(naz), np.arange(nt - 1), indexing='ij')
    I, J = I.ravel(), J.ravel()
    idx = lambda i, j: (i % naz) * nt + j
    Q = np.stack([idx(I, J), idx(I + 1, J), idx(I + 1, J + 1), idx(I, J + 1)], 1)
    uq = np.stack([U[I, J], U[I + 1, J], U[I + 1, J + 1], U[I, J + 1]], 1)
    A.mete(P[:-1].reshape(-1, 3), Q=Q, mat=mat, uq=uq)
    Pi = V.ev(AZ, T) - N * grosor
    A.mete(Pi[:-1].reshape(-1, 3), Q=Q[:, ::-1], mat=dentro, uq=uq[:, ::-1])
    # baja: polar
    la = np.linspace(-math.pi, math.pi, lin_az + 1)
    lt = np.array(lin_t, float)
    AZ, T = np.meshgrid(la, lt, indexing='ij')
    N = V.nor(AZ, T)
    h = (relieve(AZ, T, V) if relieve else 0 * AZ)
    h = np.maximum(h, 0) + h_baja
    P = V.ev(AZ, T) + N * h[..., None]
    top = P[:, -1].mean(axis=0)
    fino = np.linspace(0, 1, 60)
    Lr = np.stack([np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(V.ev(np.full(60, a), fino), axis=0), axis=1))]) for a in la])
    rho = np.stack([Lr[i, -1] - np.interp(lt, fino, Lr[i]) for i in range(len(la))])
    U = np.stack([rho * np.sin(AZ), rho * np.cos(AZ)], -1)
    m, n = lin_az, len(lt)
    VV = np.vstack([P[:-1, :-1].reshape(-1, 3), top[None]])
    F, UF = [], []
    for i in range(m):
        i2 = (i + 1) % m
        for j in range(n - 2):
            F.append([i * (n - 1) + j, i2 * (n - 1) + j, i2 * (n - 1) + j + 1, i * (n - 1) + j + 1])
            UF.append([tuple(U[i, j]), tuple(U[i + 1, j]), tuple(U[i + 1, j + 1]), tuple(U[i, j + 1])])
        F.append([i * (n - 1) + n - 2, i2 * (n - 1) + n - 2, m * (n - 1)])
        UF.append([tuple(U[i, n - 2]), tuple(U[i + 1, n - 2]), (0.0, 0.0)])
    B.t.append(dict(V=VV, F=F, U=UF, dens=dens))
    # interior: una banda hacia dentro (se ve desde abajo) y una tapa hueca
    lt2 = np.array([0, .10, .35])
    AZ, T = np.meshgrid(la, lt2, indexing='ij')
    P = V.ev(AZ, T) - V.nor(AZ, T) * (np.array([0, grosor, grosor * 2.2])[None])[..., None]
    P[:, 0] = V.ev(la, np.zeros(m + 1))
    B.rejilla(P[:-1], np.linspace(0, .60, m + 1), np.array([0, .02, .05]), cu=True, gira=True, dens=.5 * dens)
    # techo por dentro: sin él, mirando desde abajo se veía el cielo a través de la copa
    q = m // 4
    lt3 = np.array([.31, .60, .84, 1.0])
    AZ, T = np.meshgrid(la[::4], lt3, indexing='ij')
    P = V.ev(AZ, T) - V.nor(AZ, T) * (grosor * np.array([2.0, 1.4, 1.3, 1.3]))[None, :, None]
    P[:, -1] = P[:, -1].mean(axis=0)
    B.rejilla(P[:-1], np.linspace(0, .40, q + 1), np.array([0, .04, .08, .10]), cu=True, gira=True, dens=.25 * dens)


def ribete_borde(A, B, V, mat='goma', r=.0042, n=360):
    az = np.linspace(-math.pi, math.pi, n + 1)
    C = V.ev(az, np.zeros(n + 1))
    N = V.nor(az, np.full(n + 1, .02))
    D = np.array([0, 0, -1.0]) - N * 0
    ribete(A, C - np.array([0, 0, .001]), np.tile([0, 0, -1.0], (n + 1, 1)), w=.0085, th=.0012, bulto=r * .62, mat=mat, hilo=(mat != 'goma'))
    k = np.linspace(0, n, 61).astype(int)
    sec = np.array([(.0040, .0075), (.0042, -.0015), (0, -.0040), (-.0042, -.0015)])
    P = C[k][:, None] + N[k][:, None] * sec[None, :, 0:1] + np.array([0, 0, 1.0]) * sec[None, :, 1:2]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C[k], axis=0), axis=1))])
    ub = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(sec, axis=0), axis=1))])
    B.rejilla(P[:-1], s, ub, cu=True, gira=True)


# ------------------------------------------------------------------ barboquejo (sobre las caras)
def piel(cu, o, d, h=.003):
    """Punto exterior de las seis caras en la dirección d desde o (la cinta apoya en la más saliente)."""
    best = None
    for bv in list(cu.bvh_c.values()) + getattr(cu, 'sobre', []):
        r = bv.ray_cast(Vector(o + d * .4), Vector(-d), .6)
        if r[0] is not None:
            q = (np.array(r[0]) - o) @ d
            best = q if best is None else max(best, q)
    return o + d * ((best if best is not None else .08) + h)


def barboquejo(cu, V, A, B, az_d=50, az_t=128):
    """Cuatro puntos: dos cinchas por lado del borde a la hebilla bajo el pómulo, mentonera acolchada y hebilla."""
    c = np.array([0, cu.cab_c[1] + .004, cu.ojo_z - .045])
    oz, oy = cu.oreja[2], cu.oreja[1]
    # unión bajo la oreja, delante del lóbulo; mentón
    def pt(y, z, h=.0032):
        o = np.array([0, y, z])
        return piel(cu, np.array([0, max(y, c[1] - .02), z]), unit(np.array([1.0, (y - max(y, c[1] - .02)) / .07, 0])), h)
    bar = np.array([0, cu.ojo_y + .020, cu.ojo_z - .118])
    J = pt(oy - .022, oz - .062, .0045)
    izq = []
    p0 = V.ev(np.float64(math.radians(az_d)), np.float64(.04)) - V.nor(np.float64(math.radians(az_d)), np.float64(.04)) * .006
    p1 = V.ev(np.float64(math.radians(az_t)), np.float64(.04)) - V.nor(np.float64(math.radians(az_t)), np.float64(.04)) * .006
    def cara(p, h):
        o = np.array([0, c[1], p[2]])
        d = unit(np.array([p[0], p[1] - c[1], 0]))
        return piel(cu, o, d, h)
    alto_gafas = lambda z_: .0042 * math.exp(-((z_ - cu.ojo_z - .008) / .020) ** 4)          # pasa por encima de la patilla de las gafas

    def tramo(a, b, n=9, h=.0030, libre=.25):
        out = []
        for u in np.linspace(0, 1, n):
            q = a * (1 - u) + b * u
            s = cara(q, h + alto_gafas(q[2]))
            o = np.array([0, c[1], q[2]])
            rq, rs = np.linalg.norm((q - o)[:2]), np.linalg.norm((s - o)[:2])
            out.append(s if rs > rq else o + (q - o) * 1.0)
        return np.array(out)
    caminos = []
    # delantera: del borde a la unión, por delante de la oreja
    t1 = tramo(p0, J)
    t1[0] = p0
    # trasera: del borde por detrás de la oreja hasta la unión
    m = np.array([cu.oreja[0] * .74, oy + .042, oz - .040])
    t2 = np.vstack([tramo(p1, m, 6), tramo(m, J, 6)[1:]])
    t2[0] = p1
    # mentón: de la unión a la barbilla, por debajo del maxilar
    vm = []
    for u in np.linspace(0, 1, 13):
        ang = math.radians(78) * (1 - u)                          # 0 = barbilla
        z = J[2] * (1 - u) + (cu.ojo_z - .112) * u - .006 * math.sin(u * math.pi)
        o = np.array([0, c[1] - .012, z])
        vm.append(piel(cu, o, np.array([math.sin(ang), -math.cos(ang), 0]), .0045))
    t3 = np.array(vm)
    t3 = np.vstack([[J], t3[2:]])
    for sg in (1, -1):
        E = np.array([sg, 1, 1.0])
        for k, (t, w) in enumerate(((t1, .0165), (t2, .0165), (t3, .0185))):
            C = camino(t * E, .0025, suav=5)
            o = np.stack([0 * C[:, 0], np.full(len(C), c[1]), C[:, 2] - (.02 if k == 2 else 0)], 1)
            N = unit(C - o)
            cinta(A, C, N, w, .0018, 'cincha', borde=.0025)
            i = np.linspace(0, len(C) - 1, 8 if k != 2 else 7).astype(int)
            B.cinta(C[i], N[i], w + .0006, .0022)
        # deslizador en la unión
        Jm = J * E
        n = unit(np.array([sg, -.25, -.05]))
        M = mat4(Jm + n * .0016, np.cross([0, 0, 1.0], n), [0, 0, 1.0], n)
        A.une(pasador(.020), M)
        B.bm(bm_caja(.027, .019, .0045, .0014, 1), M @ tras(0, 0, .0016), dens=.8)
    # hebilla a la derecha del mentón y mentonera
    f = np.vstack([t3 * [1, 1, 1], (t3 * [-1, 1, 1])[::-1][1:]])
    C = camino(f, .002, suav=6)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    m0, m1 = np.searchsorted(s, s[-1] / 2 - .029), np.searchsorted(s, s[-1] / 2 + .029)
    Cm = C[m0:m1]
    N = unit(Cm - np.array([0, c[1] + .01, cu.ojo_z - .10]))
    esc = lambda n_: .62 + .38 * (1 - np.abs(np.linspace(-1, 1, n_)) ** 3.2)          # se afina hacia los cabos
    sec = np.array([(-.0125, .000), (-.0132, .0022), (-.0108, .0050), (-.0050, .0062), (0, .0060), (.0050, .0062), (.0108, .0050), (.0132, .0022), (.0125, 0)])
    barrido(A, Cm, N, sec, 'espuma', escala=esc(len(Cm)))
    i = np.linspace(0, len(Cm) - 1, 11).astype(int)
    Tm, Nm, Bm = marcos(Cm[i], N[i])
    sb = np.array([(-.0131, 0), (-.0134, .0022), (-.0090, .0058), (0, .0066), (.0090, .0058), (.0134, .0022), (.0131, 0)])
    e_ = esc(11)
    G = Cm[i][:, None] + Bm[:, None] * (sb[None, :, 0] * e_[:, None])[..., None] + Nm[:, None] * (sb[None, :, 1] * e_[:, None])[..., None]
    d_ = (G[5, 3] - np.array([0, c[1], cu.ojo_z - .10]))
    cara_ = np.cross(G[6, 3] - G[5, 3], G[5, 4] - G[5, 3]) @ d_
    B.rejilla(G, np.linspace(0, .058, 11), np.linspace(0, .030, 7), gira=cara_ < 0)
    j = int(np.searchsorted(s, s[-1] * .5 + .050))
    T = unit(C[j + 1] - C[j - 1])
    Nn = unit(C[j] - np.array([0, c[1], cu.ojo_z - .10]))
    A.une(hebilla_rapida(.0185), mat4(C[j] + Nn * .0014, np.cross(T, Nn), T, Nn) @ tras(0, -.004, 0))
    B.bm(bm_caja(.027, .040, .0074, .0018, 1), mat4(C[j] + Nn * .0014, np.cross(T, Nn), T, Nn) @ tras(0, 0, .0034), dens=.8)


# ------------------------------------------------------------------ casco de corte alto (Lobos)
def carril(A, B, V, zc, az0=58, az1=124, alto=.021):
    """Carril lateral con ranuras en T, guía de goma elástica y tornillos (lado +X); el otro lado se hace por simetría."""
    n = 120
    az = np.radians(np.linspace(az0, az1, n))
    z = zc + .010 * np.cos((np.linspace(-1, 1, n)) * math.pi / 2) - .006
    c = V.c
    def pt(a, zz, h):
        el = np.arcsin(np.clip((zz - c[2]) / V.radio(a, np.full(np.shape(a), .15)), -.9, .9))
        for _ in range(5):
            el = np.arcsin(np.clip((zz - c[2]) / V.radio(a, el), -.9, .9))
        return V.p(a, el, h)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pt(az, z, 0 * az), axis=0), axis=1))])
    L = s[-1]
    S = Sup(lambda a, b: pt(np.interp(a, s, az), np.interp(a, s, z) + b, 0 * a), eps=.0012)
    x = lineas(0, L, .0012, .003, 4)
    y = lineas(-alto / 2, alto / 2, .0010, .002, 4)

    def h(a, b):
        d = np.minimum(np.minimum(a, L - a) * .9, alto / 2 - np.abs(b))
        q = .0088 * perfil_borde(d, .0022, 2.2)
        canal = sstep(.0036, .0028, np.abs(b)) * sstep(.006, .009, np.minimum(a, L - a))
        q = q - .0048 * canal
        for k in range(3):
            q = q - .0040 * sstep(.0068, .0058, np.abs(b)) * sstep(.0062, .0052, np.abs(a - L * (.24 + .26 * k)))
        q = q - .0012 * sstep(.0010, .0005, np.abs(np.abs(b) - .0088)) * sstep(.004, .006, np.minimum(a, L - a))
        return np.maximum(q, 0)
    capa(A, S, x, y, h, 'polimero', base=-.0004)
    for a in (.0075, L - .0075):
        A.une(tornillo(.0038), en_sup(S, a, 0, .0072))
    k = np.linspace(0, L, 8)
    B.sup(S, k, [-alto / 2, -alto / 2 + .0015, alto / 2 - .0015, alto / 2], h=lambda a, b: np.where((np.abs(b) > alto / 2 - .001) | (a <= 0) | (a >= L), -.0005, .0090))
    return S, L


def linterna_casco():
    """Linterna de casco con lente, sobre z = 0; el haz sale hacia +y."""
    A, B = Alta(), Baja()
    A.bm(bm_caja(.020, .044, .017, .0040, 4), 'polimero', tras(0, 0, .0095))
    A.bm(bm_torno([(.0085, 0), (.0090, .001), (.0090, .010), (.0078, .0112), (.0066, .0100), (.0060, .0078)], 28), 'metal', mat4([0, .016, .0105], [1, 0, 0], [0, 0, -1], [0, 1, 0]))
    A.bm(bm_torno([(.0064, .0074), (.004, .0084), (0, .0088)][::1], 24), 'luz', mat4([0, .016, .0105], [1, 0, 0], [0, 0, -1], [0, 1, 0]))
    A.bm(bm_torno([(0, .0030), (.0042, .0030), (.0050, .0022), (.0050, 0)][::-1], 20), 'goma', tras(0, -.008, .0178))
    for k in range(5):
        A.bm(bm_caja(.0206, .0014, .010, .0005, 1), 'goma', tras(0, -.018 + k * .0032, .0100))
    B.bm(bm_caja(.0204, .046, .0178, .0040, 1), tras(0, .001, .0096))
    B.bm(bm_torno([(0, .0085), (.0068, .0105), (.0090, .0095), (.0090, 0)][::-1], 16), mat4([0, .0225, .0105], [1, 0, 0], [0, 0, -1], [0, 1, 0]))
    return A, B


def visor_plegado():
    """Visor nocturno binocular genérico plegado hacia arriba. Origen en la placa frontal; y = arriba, z = fuera."""
    A, B = Alta(), Baja()
    A.bm(bm_caja(.034, .040, .014, .003, 3), 'metal', tras(0, 0, .009))
    B.bm(bm_caja(.0345, .041, .0145, .003, 1), tras(0, 0, .009))
    A.bm(bm_caja(.020, .058, .012, .0032, 3), 'polimero', tras(0, .034, .021) @ rot('X', -12))
    B.bm(bm_caja(.0205, .058, .0125, .0030, 1), tras(0, .034, .021) @ rot('X', -12))
    pu = tras(0, .070, .026) @ rot('X', -14)
    A.bm(bm_caja(.086, .017, .018, .005, 4), 'polimero', pu)
    B.bm(bm_caja(.0865, .0175, .0185, .0045, 1), pu)
    for s in (-1, 1):
        Mt = pu @ tras(s * .033, .006, .002) @ mat4([0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]) @ rot('X', -90)
        perf = [(0, -.034), (.0125, -.034), (.0150, -.032), (.0155, -.020), (.0145, -.018), (.0145, -.006), (.0170, -.004), (.0170, .010), (.0158, .012), (.0158, .030), (.0180, .032), (.0180, .046), (.0168, .048), (.0150, .047), (.0140, .043)]
        A.bm(bm_torno(perf, 32), 'polimero', Mt)
        A.bm(bm_torno([(.0142, .0430), (.008, .0445), (0, .0450)], 28), 'lente', Mt)
        for k in range(16):
            an = k / 16 * 2 * math.pi
            A.bm(bm_caja(.0018, .0018, .011, .0006, 1), 'goma', Mt @ tras(.0181 * math.cos(an), .0181 * math.sin(an), .039))
        B.bm(bm_torno([(0, -.034), (.0140, -.034), (.0156, -.018), (.0156, -.005), (.0182, .031), (.0184, .047), (0, .0452)], 20), Mt)
    return A, B


def caja_trasera():
    """Caja de baterías / contrapeso con velcro y cable."""
    A, B = Alta(), Baja()
    A.bm(bm_caja(.072, .048, .024, .006, 4), 'polimero', tras(0, 0, .012))
    S = plano([0, 0, .0240], [1, 0, 0], [0, 1, 0])
    lazos(A, S, -.028, .028, -.017, .017)
    A.bm(bm_caja(.014, .010, .010, .002, 2), 'goma', tras(.024, .027, .012))
    for s in (-1, 1):
        A.une(tornillo(.0028), tras(s * .031, .019, .0240))
    B.bm(bm_caja(.0725, .0485, .0255, .0055, 1), tras(0, 0, .0125), quita=lambda f: f.normal.z < -.9)
    return A, B


def casco_alto(cu):
    """Casco de corte alto pintado: velcro, soporte frontal metálico, carriles, orejeras libres, barboquejo, linterna, contrapeso."""
    c, R = radio_craneo(cu, .024, oreja=False)
    R = elipsoide(c, R, 2.25)
    z = cu.ojo_z
    borde = curva_borde([(0, z + .052), (32, z + .051), (58, z + .047), (74, z + .044), (98, z + .042), (116, z + .030), (136, z - .004), (155, z - .022), (180, z - .026)])
    rr = lambda a, e: R(a, e) + .0022 * np.exp(-((np.abs(np.asarray(a)) - 0) / .9) ** 2) * sstep(.55, .2, e)       # ligera ceja delante
    V = Boveda(c, rr, borde)
    A, B = Alta(), Baja()

    def rel(az, t, V):
        # aristas suaves del molde: nervio lateral y rebaje superior
        x = .0016 * sstep(.36, .40, t) * sstep(.95, .8, t) * sstep(.45, .55, np.abs(np.sin(az)))
        return x + .00025 * fbm(az * 9, t * 20, 1, seed=71)
    casquete(A, B, V, 'pintura', rel, grosor=.0085, lin_t=(0, .03, .08, .15, .23, .32, .37, .45, .53, .61, .69, .77, .85, .93, 1), dens=.80)
    ribete_borde(A, B, V, 'goma')
    # soporte frontal
    S0 = V.sup(0, z + .083)
    pol = redondea([(-.026, -.024), (.026, -.024), (.030, -.010), (.022, .024), (-.022, .024), (-.030, -.010)], .004)
    M = en_sup(S0, 0, 0, -.0010)
    A.bm(bm_extruye(pol, .0075, .0014, 3, agujeros=[redondea([(-.013, -.013), (.013, -.013), (.013, .014), (-.013, .014)][::-1], .002)]), 'metal', M)
    A.bm(bm_caja(.025, .026, .0030, .0008, 2), 'metal', M @ tras(0, 0, .0030))
    for x, y in ((-.019, .017), (.019, .017), (-.0215, -.016), (.0215, -.016)):
        A.une(tornillo(.0030), M @ tras(x, y, .0072))
    B.bm(bm_extruye(redondea(pol[::3], 0, n=0) if False else redondea([(-.026, -.024), (.026, -.024), (.030, -.010), (.022, .024), (-.022, .024), (-.030, -.010)], .003, n=1), .0078, .0012, 1, bisel_abajo=False), M, quita=lambda f: f.normal.z < -.9)
    # velcros
    for az, zz, w_, h_ in ((0, z + .148, .070, .036), (math.radians(48), z + .110, .044, .040), (math.radians(-48), z + .110, .044, .040),
                          (math.radians(98), z + .100, .070, .040), (math.radians(-98), z + .100, .070, .040), (math.radians(180), z + .100, .080, .040)):
        S = V.sup(az, zz, .0016)
        lazos(A, S, -w_ / 2, w_ / 2, -h_ / 2, h_ / 2, h=.0014, borde=True)
    for az in (98, -98):
        parche_ = V.sup(math.radians(az), z + .100, .0030)
        capa(A, parche_, lineas(-.026, .026, .003, .001), lineas(-.013, .013, .003, .001), lambda a, b: .0013 + .0002 * np.sin(a * 2600) * np.sin(b * 2600), 'parche', r=.0008)
    # carriles (el derecho es el espejo del izquierdo)
    ca, cb = Alta(), Baja()
    S, L = carril(ca, cb, V, z + .054)
    la, lb = linterna_casco()
    Mx = np.diag([-1, 1, 1, 1.0])
    for m in (None, Mx):
        A.une(ca, m)
        B.une(cb, m)
    # linterna en el carril izquierdo, por delante
    ml = en_sup(S, L * .13, .0035, .0085, giro=math.radians(-90) if en_sup(S, L * .13, 0)[1, 0] < 0 else math.radians(90))
    if ml[1, 1] > 0:
        ml = ml @ rot('Z', 180)
    A.une(la, ml)
    B.une(lb, ml)
    # contrapeso trasero y cable hasta el soporte
    ca, cb = caja_trasera()
    St = V.sup(math.pi, z + .046)
    M = en_sup(St, 0, 0, .0005)
    A.une(ca, M)
    B.une(cb, M)
    tt = np.linspace(0, 1, 40)
    p = [V.p(np.float64(math.radians(180 - 26 * math.sin(u * math.pi))), np.float64(math.asin(min(.9, (z + .075 - c[2]) / .16)) + u * 1.0), .0030) for u in np.linspace(0, .9, 9)]
    q = [V.p(np.float64(math.radians(20 - 14 * u)), np.float64(1.15 - u * .62), .0030) for u in np.linspace(0, 1, 7)]
    C = camino(np.vstack([[ (M @ np.array([.024, .031, .012, 1]))[:3] ], p, q]), .002, suav=8)
    tubo(A, C, .0021, 'goma', seg=10)
    k = np.linspace(0, len(C) - 1, 13).astype(int)
    B.tubo(C[k], .0023, seg=4, dens=.6)
    # gomas elásticas traseras
    for sg in (1, -1):
        C = camino(np.array([V.p(np.float64(sg * math.radians(118)), np.float64(.36), .006), V.p(np.float64(sg * math.radians(140)), np.float64(.30), .004), V.p(np.float64(sg * math.radians(160)), np.float64(.22), .004)]), .002, suav=2)
        tubo(A, C, .0022, 'cordon', seg=16, trenza=.0002)
        B.tubo(C[np.linspace(0, len(C) - 1, 4).astype(int)], .0024, seg=4, dens=.6)
    barboquejo(cu, V, A, B)
    # almohadillas interiores visibles por delante
    for a in (-34, 0, 34):
        S = V.sup(math.radians(a), z + .066, -.017)
        capa(A, S, lineas(-.024, .024, .003, .004), lineas(-.012, .022, .003, .004), .009, 'espuma', r=.006, gira=True)
    return V, A, B


# ------------------------------------------------------------------ casco con funda de tela (Cuervos)
def casco_funda(cu):
    """Casco de corte bajo, más voluminoso, con funda de tela en tres paños, arrugas de tensión, lazos y goma elástica."""
    c, R = radio_craneo(cu, .029, oreja=True)
    R = elipsoide(c, R, 2.12)
    z = cu.ojo_z
    borde = curva_borde([(0, z + .046), (35, z + .044), (56, z + .032), (72, z + .006), (92, z - .010), (118, z - .012), (145, z - .026), (180, z - .034)])
    ala = lambda a, e: .010 * sstep(.38, .06, e) * np.exp(-(((np.abs(np.asarray(a))) - 0) / .62) ** 2) + .006 * sstep(.35, -.10, e) * sstep(.9, 1.3, np.abs(a)) 
    V = Boveda(c, lambda a, e: R(a, e) + ala(a, e), borde)
    A, B = Alta(), Baja()
    cost = lambda az, t: np.abs(np.sin(az)) * V.radio(az, np.zeros_like(az) + .4) * np.cos(t * math.pi / 2 * .92)      # distancia al plano medio

    def rel(az, t, V):
        # fruncido hacia el borde (la funda va remetida), tirantez hacia el soporte frontal y arruga general
        pl = np.exp(-t / .16)
        k = az * 19 + 2.6 * fbm(az * 3, t * 3, 1, seed=81)
        h = .0030 * pl * (np.maximum(np.sin(k), -.35)) * (.55 + .45 * fbm(az * 5, 0, 2, seed=83))
        h = h + .0021 * fbm(az * 5 + t * 2, t * 7, 1, seed=85, oct=4) + .0012 * np.abs(fbm(az * 9, t * 13, 5, seed=88))
        d = np.abs(cost(az, t) - .052)
        lado = sstep(0, .2, np.abs(np.abs(az) - 0)) * 1.0
        h = h - .0016 * np.exp(-(d / .0016) ** 2) + .0010 * np.exp(-((d - .004) / .003) ** 2)
        return h + .0030
    casquete(A, B, V, 'funda', rel, naz=420, nt=230, grosor=.009, lin_t=(0, .03, .08, .15, .23, .31, .39, .47, .55, .63, .71, .79, .87, .94, 1), dens=.85, h_baja=.0012)
    ribete_borde(A, B, V, 'funda', r=.0040)
    # costuras de los paños (dos arcos de delante a atrás)
    for sg in (-1, 1):
        P, T, N = [], [], []
        ys = np.linspace(-.9, .9, 170)
        for off in (-.0036, .0036):
            pts = []
            for u in ys:
                # plano x = ±.052
                th = u * math.pi / 2 * .93
                d0 = np.array([0, -math.sin(th), math.cos(th)])
                r = .13
                for _ in range(6):
                    q = np.array([sg * (.052 + off), d0[1] * r, d0[2] * r])
                    az, el = math.atan2(q[0], -q[1]), math.asin(q[2] / np.linalg.norm(q))
                    r = r * float(V.radio(np.float64(az), np.float64(el))) / np.linalg.norm(q)
                pts.append((az, el))
            az, el = np.array(pts).T
            e0 = V.el_borde(az)
            ok = el > e0 + .06
            t = ((el - e0) / (math.pi / 2 - e0))[ok]
            az = az[ok]
            Pp = V.ev(az, t) + V.nor(az, t) * (rel(az, t, V) + .0003)[..., None]
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Pp, axis=0), axis=1))])
            q = np.arange(.002, s[-1], .0036)
            f = lambda X: np.stack([np.interp(q, s, X[:, i]) for i in range(3)], 1)
            puntadas(A, f(Pp), f(np.gradient(Pp, axis=0)), f(V.nor(az, t)))
    # hueco del soporte frontal con placa
    S0 = V.sup(0, z + .086, .0030)
    M = en_sup(S0, 0, 0, .0006)
    A.bm(bm_extruye(redondea([(-.023, -.020), (.023, -.020), (.020, .022), (-.020, .022)], .004), .0050, .0014, 3, agujeros=[redondea([(-.012, -.012), (.012, -.012), (.012, .013), (-.012, .013)][::-1], .002)]), 'polimero', M)
    A.bm(bm_caja(.024, .025, .002, .0006, 1), 'metal', M @ tras(0, 0, .0012))
    B.bm(bm_extruye(redondea([(-.023, -.020), (.023, -.020), (.020, .022), (-.020, .022)], .003, n=1), .0054, .0010, 1, bisel_abajo=False), M, quita=lambda f: f.normal.z < -.9)
    # goma elástica alrededor, con ondas y dos lazos por lado
    n = 360
    az = np.linspace(-math.pi, math.pi, n + 1)
    zg = z + .052 + .006 * np.cos(az) + .0015 * np.sin(az * 5)
    el = np.arcsin(np.clip((zg - c[2]) / V.radio(az, 0 * az + .3), -.9, .9))
    for _ in range(5):
        el = np.arcsin(np.clip((zg - c[2]) / V.radio(az, el), -.9, .9))
    e0 = V.el_borde(az)
    t = (el - e0) / (math.pi / 2 - e0)
    N = V.nor(az, t)
    # se apoya en lo que más sale de la funda a todo su ancho (arrugas y vuelo del borde): si no, la tela asomaba a manchas por el canto de abajo
    C0 = V.ev(az, t)
    alza = np.full(n + 1, .0032)
    for dz in np.linspace(-.0135, .0135, 9):
        tq = np.clip(t + dz / V.radio(az, el) / (math.pi / 2 - e0), 0, 1)
        alza = np.maximum(alza, ((V.ev(az, tq) + V.nor(az, tq) * rel(az, tq, V)[..., None] - C0) * N).sum(-1))
    print('   goma del casco: se levanta med %.1f máx %.1f mm' % (np.median(alza) * 1e3, alza.max() * 1e3))
    C = C0 + N * (np.minimum(alza, .0095) + .0004)[..., None]
    C = np.vstack([suaviza(C[:-1][:, None], 3, cu=True)[:, 0], [[0, 0, 0]]])
    C[-1] = C[0]
    cinta(A, C, N, .024, .0016, 'elastico', cerrado=True)
    k = np.linspace(0, n, 45).astype(int)
    B.cinta(C[k], N[k], .0245, .0022, cerrado=True)
    for a0 in np.radians([-150, -128, -100, -78, -48, 48, 78, 100, 128, 150]):
        i = int((a0 + math.pi) / (2 * math.pi) * n)
        T_ = unit(C[i + 1] - C[i - 1])
        b = np.cross(N[i], T_)
        w = np.linspace(-.016, .016, 24)
        Q = C[i] + b * w[:, None] + N[i] * (.0024 + .0006 * np.cos(w * 120))[:, None]
        cinta(A, Q, np.tile(N[i], (24, 1)), .0095, .0012, 'cincha')
    return V, A, B, rel


# ------------------------------------------------------------------ gorra
def gorra(cu):
    c, R = radio_craneo(cu, .0065, oreja=False)
    z = cu.ojo_z
    borde = curva_borde([(0, z + .048), (50, z + .042), (90, z + .022), (130, z + .000), (180, z - .010)])
    alza = lambda a, e: .012 * np.exp(-(np.asarray(a) / .75) ** 2) * sstep(.35, .95, e) * sstep(1.5, 1.1, e)       # frontal armado
    V = Boveda(c, lambda a, e: R(a, e) + alza(a, e), borde)
    A, B = Alta(), Baja()

    def rel(az, t, V):
        s = np.abs(np.sin(az * 3 + 0)) / 3 * V.radio(az, 0 * az + .5) * np.cos(t * math.pi / 2)
        cs = np.abs(((az / (math.pi / 3)) + .5) % 1 - .5) * (math.pi / 3) * .10 * np.cos(np.clip(t, 0, .97) * math.pi / 2)
        h = .0012 * fbm(az * 5, t * 6, 1, seed=91, oct=4) + .0006 * fbm(az * 14, t * 18, 1, seed=92)
        h = h - .0013 * np.exp(-(cs / .0011) ** 2) + .0007 * np.exp(-((cs - .0035) / .0022) ** 2)
        h = h + .0013 * sstep(.155, .145, t) - .0009 * np.exp(-((t - .155) / .010) ** 2)                               # badana cosida
        return h + .0010
    casquete(A, B, V, 'gorra', rel, naz=420, nt=200, grosor=.0025, dentro='forro', lin_az=56, lin_t=(0, .07, .155, .24, .33, .42, .51, .60, .69, .78, .86, .93, 1), dens=.85, h_baja=.0004)
    # puntadas a los lados de cada costura y dos vueltas en la badana
    for k in range(6):
        a0 = (k + .5 - .5) * math.pi / 3
        a0 = (k) * math.pi / 3
        t = np.linspace(.02, .95, 90)
        for sg in (-1, 1):
            az = a0 + sg * .0042 / (.10 * np.cos(t * math.pi / 2) + .004)
            az = (az + math.pi) % (2 * math.pi) - math.pi
            P = V.ev(az, t) + V.nor(az, t) * (rel(az, t, V) + .0002)[..., None]
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
            q = np.arange(.002, s[-1], .0036)
            f = lambda X: np.stack([np.interp(q, s, X[:, i]) for i in range(3)], 1)
            puntadas(A, f(P), f(np.gradient(P, axis=0)), f(V.nor(az, t)))
    for t0 in (.03, .135):
        az = np.linspace(-math.pi, math.pi, 200)
        t = np.full(200, t0)
        P = V.ev(az, t) + V.nor(az, t) * (rel(az, t, V) + .0002)[..., None]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        q = np.arange(.002, s[-1], .0036)
        f = lambda X: np.stack([np.interp(q, s, X[:, i]) for i in range(3)], 1)
        puntadas(A, f(P), f(np.gradient(P, axis=0)), f(V.nor(az, t)))
    # botón
    top = V.p(np.float64(0), np.float64(math.pi / 2))
    A.bm(bm_torno([(0, .0055), (.0045, .0050), (.0072, .0030), (.0080, 0)][::-1], 24), 'gorra', tras(*top))
    B.bm(bm_torno([(0, .0055), (.0055, .0045), (.0082, 0)][::-1], 8), tras(*top), dens=.7)
    # ojetes de ventilación
    for k in range(6):
        a = (k + .5) * math.pi / 3
        a = (a + math.pi) % (2 * math.pi) - math.pi
        S = V.sup(a, z + .128, .0016)
        t = np.linspace(0, 2 * math.pi, 40)
        P, N = S.ev(np.cos(t) * .0042, np.sin(t) * .0042)
        puntadas(A, P[:-1] + N[:-1] * .0005, unit(P[:-1] - P[:-1].mean(0)), N[:-1], largo=.0030, r=.0005, mat='gorra')
    # velcro y parche liso delante
    S = V.sup(0, z + .098, .0032)
    lazos(A, S, -.040, .040, -.024, .024, h=.0013)
    capa(A, S, lineas(-.030, .030, .003, .001), lineas(-.016, .016, .003, .001), lambda a, b: .0013 + .0002 * np.sin(a * 2600) * np.sin(b * 2600), 'parche', r=.0008, base=.0013)
    # ---- visera: tabla curva, forrada, con ocho pespuntes y el canto gastado
    na, nb = 220, 90
    amax = math.radians(63)

    def vis(u, v):
        """u ∈ [−1, 1] a lo ancho; v ∈ [0, 1] de la raíz al canto."""
        th = np.sin(u * math.pi / 2) * amax
        p0 = V.ev(th, np.zeros_like(th))
        sal = .070 * np.sqrt(np.clip(1 - np.abs(np.sin(u * math.pi / 2)) ** 2.4, 0, 1)) + .0015
        x = p0[..., 0] * (1 + .10 * v * np.sqrt(np.clip(1 - u ** 2, 0, 1)))
        y = p0[..., 1] - sal * v
        cae = .020 * (np.abs(x) / .075) ** 2 * v + .0125 * v * sal / .070
        return np.stack([x, y, p0[..., 2] + .0012 - cae + .0018 * (1 - v) ** 2], -1)
    u, v = np.linspace(-1, 1, na), np.linspace(0, 1, nb)
    UU, VV = np.meshgrid(u, v, indexing='ij')
    P = vis(UU, VV)
    S = SupRej(P, su=u * .085, sv=v * .070)
    PP, N = S.ev(u[:, None] * .085, v[None] * .070)
    N = np.where(N[..., 2:3] < 0, -N, N)
    vv = VV
    can = perfil_borde((1 - vv) * .070, .0024)
    h = .0021 * can + .0004 * fbm(UU * 7, vv * 5, 1, seed=95) * can
    for k in range(7):
        h = h - .0004 * np.exp(-((vv - (.16 + k * .115)) / .010) ** 2)
    ori = np.sign(np.cross(P[1, 40] - P[0, 40], P[0, 41] - P[0, 40]) @ [0, 0, 1])
    ori = np.sign(np.cross(P[na // 2 + 1, 40] - P[na // 2, 40], P[na // 2, 41] - P[na // 2, 40]) @ [0, 0, 1])
    A.rejilla(P + N * h[..., None], 'gorra', ua=u * .085, ub=v * .070, gira=ori < 0)
    A.rejilla(P - N * h[..., None], 'gorra', ua=u * .085, ub=v * .070, gira=ori > 0)
    for k in range(7):
        w = .16 + k * .115
        uu = np.linspace(-.985, .985, 160)
        Q = vis(uu, np.full(160, w))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
        q = np.arange(.002, s[-1], .0034)
        f = lambda X: np.stack([np.interp(q, s, X[:, i]) for i in range(3)], 1)
        Nq = N[na // 2, int(w * (nb - 1))]
        for sg in (1, -1):
            puntadas(A, f(Q) + sg * Nq * .0020, f(np.gradient(Q, axis=0)), np.tile(Nq * sg, (len(q), 1)))
    ub = np.array([-1, -.95, -.86, -.74, -.58, -.40, -.2, 0, .2, .40, .58, .74, .86, .95, 1])
    vb = np.array([0, .33, .66, .95, 1.0])
    UU, VV = np.meshgrid(ub, vb, indexing='ij')
    P = vis(UU, VV)
    for sg in (1, -1):
        hh = np.array([.0022, .0022, .0022, .0020, 0.0])
        P2 = P + np.array([0, 0, 1.0]) * (sg * hh)[None, :, None]
        B.rejilla(P2, ub * .085, vb * .070, gira=(ori < 0) == (sg > 0), dens=1.0 if sg > 0 else .7)
    return V, A, B


# ------------------------------------------------------------------ chambergo (sombrero de ala)
def chambergo(cu):
    c, R = radio_craneo(cu, .008, oreja=False)
    z = cu.ojo_z
    borde = curva_borde([(0, z + .050), (60, z + .042), (110, z + .026), (180, z + .016)])
    top = z + .158
    # copa: pared casi recta y techo plano blando
    def rad(a, e):
        r = R(a, e)
        techo = (top - c[2]) / np.maximum(np.sin(np.maximum(e, .05)), .05)
        k = 14.0
        s = np.minimum(r * 1.05 + .004, 9)
        return -np.log(np.exp(-k * s / .1) + np.exp(-k * techo / .1)) * .1 / k
    V = Boveda(c, rad, borde)
    A, B = Alta(), Baja()

    def rel(az, t, V):
        h = .0032 * fbm(az * 3.5, t * 5, 1, seed=101, oct=4) + .0011 * fbm(az * 12, t * 16, 1, seed=102)
        h = h + .0016 * np.maximum(np.sin(az * 9 + 3 * fbm(az * 2, seed=104)), 0) * np.exp(-((t - .10) / .10) ** 2)
        h = h - .0014 * np.exp(-((t - .60) / .008) ** 2) + .0012 * np.exp(-((t - .62) / .02) ** 2)
        return h + .0030
    casquete(A, B, V, 'gorra', rel, naz=420, nt=220, grosor=.0025, dentro='forro', lin_az=60, lin_t=(0, .10, .22, .34, .46, .56, .62, .69, .76, .84, .92, 1), dens=.8, h_baja=.0004)
    # cincha con lazos alrededor de la copa
    n = 360
    az = np.linspace(-math.pi, math.pi, n + 1)
    t = np.full(n + 1, .13)
    N = V.nor(az, t)
    C = V.ev(az, t) + N * .0062
    cinta(A, C, N, .022, .0016, 'cincha', cerrado=True, borde=.0025)
    for a0 in np.linspace(-math.pi, math.pi, 13)[:-1]:
        i = int((a0 + math.pi) / (2 * math.pi) * n)
        b = np.array([0, 0, 1.0])
        w = np.linspace(-.0125, .0125, 12)
        cinta(A, C[i] + b * w[:, None] + N[i] * .0017, np.tile(N[i], (12, 1)), .004, .0009, 'hilo')
    k = np.linspace(0, n, 43).astype(int)
    B.cinta(C[k], N[k], .0225, .0020, cerrado=True)
    # ala: anillo ancho con ondas, seis pespuntes y borde ribeteado
    nr = 90
    ancho_ala = lambda az: .060 + .004 * np.cos(az * 2)

    def ala(az, v):
        p0 = V.ev(az, np.zeros_like(az))
        d = unit(np.stack([p0[..., 0], p0[..., 1] - c[1], 0 * az], -1))
        L = ancho_ala(az)
        on = .010 * np.sin(az * 2 + .7) * v + .006 * np.sin(az * 3 + 2.1) * v ** 1.5 + .0030 * np.sin(az * 7 + 1) * v ** 2
        cae = .020 * v + .010 * v ** 2
        lat = .016 * np.abs(np.sin(az)) ** 2 * v ** 1.6                   # los lados suben un poco
        q = p0 + d * (.004 + L * v)[..., None]
        q[..., 2] += on - cae + lat + .003
        return q
    AZ, VV = np.meshgrid(az, np.linspace(0, 1, nr), indexing='ij')
    P = ala(AZ, VV)
    du = np.roll(P[:-1], -1, 0) - np.roll(P[:-1], 1, 0)
    dv = np.gradient(P[:-1], axis=1)
    N = unit(np.cross(du, dv))
    N = np.where(N[..., 2:3] < 0, -N, N)
    vv = VV[:-1]
    h = .0013 * perfil_borde((1 - vv) * .06, .0014) + .0004 * fbm(AZ[:-1] * 6, vv * 4, 1, seed=106)
    for k_ in range(6):
        h = h - .0005 * np.exp(-((vv - (.10 + k_ * .155)) / .012) ** 2)
    su = az * .14
    ori = np.sign(np.cross(du[90, 40], dv[90, 40])[2])
    A.rejilla(P[:-1] + N * h[..., None], 'gorra', ua=su, ub=np.linspace(0, .06, nr), cu=True, gira=ori < 0)
    A.rejilla(P[:-1] - N * h[..., None], 'gorra', ua=su, ub=np.linspace(0, .06, nr), cu=True, gira=ori > 0)
    for k_ in range(6):
        w = .10 + k_ * .155
        Q = ala(az, np.full(n + 1, w))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
        q = np.arange(.002, s[-1], .0036)
        f = lambda X: np.stack([np.interp(q, s, X[:, i]) for i in range(3)], 1)
        Nq = np.vstack([N[:, int(w * (nr - 1))], N[:1, int(w * (nr - 1))]])
        for sg in (1, -1):
            puntadas(A, f(Q) + sg * f(Nq) * .0013, f(np.gradient(Q, axis=0)), f(Nq) * sg)
    Q = ala(az, np.ones(n + 1))
    D = unit(Q - ala(az, np.full(n + 1, .95)))
    ribete(A, Q, D, w=.0065, bulto=.0015)
    la = np.linspace(-math.pi, math.pi, 49)
    vb = np.array([0, .5, .985, 1.02])
    AZ, VV = np.meshgrid(la, vb, indexing='ij')
    P = ala(AZ, VV)
    for sg in (1, -1):
        hh = np.array([.0014, .0016, .0024, 0]) * sg
        P2 = P + np.array([0, 0, 1.0]) * hh[None, :, None]
        # carta anular: polar para no deformar (radio .10 → .16)
        r = .118 + vb * .060
        U = np.stack([r[None] * np.sin(AZ), r[None] * np.cos(AZ)], -1)
        V_ = P2[:-1].reshape(-1, 3)
        F, UF = [], []
        m = len(la) - 1
        for i in range(m):
            i2 = (i + 1) % m
            for j in range(3):
                f = [i * 4 + j, i2 * 4 + j, i2 * 4 + j + 1, i * 4 + j + 1]
                q = [tuple(U[i, j]), tuple(U[i + 1, j]), tuple(U[i + 1, j + 1]), tuple(U[i, j + 1])]
                if (ori < 0) == (sg > 0):
                    f, q = f[::-1], q[::-1]
                F.append(f)
                UF.append(q)
        B.t.append(dict(V=V_, F=F, U=UF, dens=.75 if sg > 0 else .5))
    return V, A, B


def cubrenuca(cu, V, arboles, az0=74.0):
    """Paño de tela que cuelga del borde del casco, de sien a sien por detrás: tapa el cuello y cambia la silueta de la cabeza.
    arboles: lo que tiene debajo (tirantes, braga, caras); no lo atraviesa ni al nacer del casco ni al apoyarse en los hombros."""
    ez = cu.ojo_z
    a0 = math.radians(az0)
    n, m = 240, 90
    az = np.linspace(a0, 2 * math.pi - a0, n)                       # 0 = frente; pasa por la nuca (pi)
    s = np.linspace(0, 1, m)                                        # 0 = abajo … 1 = borde del casco
    eje = _tubo_cuello(cu, None)
    atras = np.clip(-np.cos(az), 0, 1)
    P1 = V.ev(az, np.full(n, .015)) - V.nor(az, np.full(n, .03)) * .0062      # nace por dentro del ribete
    r1 = np.hypot(P1[:, 0], P1[:, 1] - eje(P1[:, 2]))
    arb = [cu.bvh] + list(cu.bvh_c.values()) + list(arboles)
    dirh = np.stack([np.sin(az), -np.cos(az), 0 * az], 1)

    def suelo(r):
        """altura de lo primero que hay debajo a esa distancia del eje del cuello"""
        z = np.full(n, 1.40)
        for i in range(n):
            o = np.array([0, eje(ez - .10), 0]) + dirh[i] * r[i] + [0, 0, ez - .040]
            for t in arb:
                h = t.ray_cast(Vector(o), Vector((0, 0, -1)), .4)
                if h[0] is not None:
                    z[i] = max(z[i], h[0][2])
        return z
    vuelo = .010 + .012 * atras
    r0 = r1 + vuelo
    zb = np.maximum(np.maximum(suelo(r0), suelo(r0 - .018)) + .0065, ez - .158 - .006 * atras)
    zb = np.minimum(zb, P1[:, 2] - .050)
    for _ in range(10):                                             # el bajo es una curva, no copia cada bulto
        zb = np.maximum(suaviza(zb[:, None, None], 3)[:, 0, 0], zb - .003)
    borde = sstep(0, .10, (az - a0) / (2 * math.pi - 2 * a0)) * sstep(1, .90, (az - a0) / (2 * math.pi - 2 * a0))
    zb = zb + .016 * (1 - borde)                                    # las esquinas de delante, redondeadas hacia arriba
    AZ, S = np.meshgrid(az, s, indexing='ij')
    Z = zb[:, None] + (P1[:, 2] - zb)[:, None] * S
    # cae casi recto y se abre un poco al llegar a los hombros; pliegues que nacen del borde y crecen hacia el bajo
    u = 1 - S
    fr = AZ * 9.5 + 1.8 * fbm(AZ * 2.2, 0 * S, 1, seed=141)
    plie = (np.sin(fr) + .45 * np.sin(fr * 1.9 + 1.2)) * (.35 + .65 * fbm(AZ * 1.7, 0 * S, 3, seed=143) + .35)
    Rr = r1[:, None] + (r0 - r1)[:, None] * (.35 * u + .65 * u ** 2.2) + .0062 * plie * u ** .8 + .0016 * fbm(AZ * 7, S * 6, 2, seed=145, oct=4) * u ** .5
    ctr = np.stack([0 * Z, eje(Z), Z], -1)
    dr = np.stack([np.sin(AZ), -np.cos(AZ), 0 * AZ], -1)
    k = eje(P1[:, 2])[:, None] - eje(Z)                              # el eje del cuello va inclinado: el paño cuelga a plomo del casco
    Rr = Rr + k * -np.cos(AZ)
    # fuera de cara, orejas, braga y tirantes
    for i in range(0, n, 2):
        for j in range(0, m - 6, 3):
            o = ctr[i, j]
            d = Vector(dr[i, j])
            q = 0.0
            for t in arb:
                h = t.ray_cast(Vector(o) + d * .150, -d, .150)
                if h[0] is not None:
                    q = max(q, .150 - h[3])
            falta = q + .0055 - Rr[i, j]
            if 0 < falta < .030:
                gi, gj = np.ogrid[max(0, i - 8):i + 9, max(0, j - 9):j + 10]
                gi, gj = gi[gi[:, 0] < n], gj[:, gj[0] < m]
                Rr[gi, gj] = np.maximum(Rr[gi, gj], Rr[gi, gj] + falta * np.exp(-((gi - i) / 5.0) ** 2 - ((gj - j) / 6.0) ** 2) * (gj < m - 2))
    Rr = suaviza(Rr[..., None], 2)[..., 0]
    P = ctr + dr * Rr[..., None]
    P[:, -1] = P1
    A, B = Alta(), Baja()
    la = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, 0], axis=0), axis=1))])
    lb = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(axis=0))])
    S_ = SupRej(P, su=la, sv=lb)
    a, b = np.linspace(0, la[-1], 420), np.linspace(0, lb[-1], 130)
    AA, BB = np.meshgrid(a, b, indexing='ij')
    Q, N = S_.ev(AA, BB)
    Q = suaviza(Q, 2)
    A.rejilla(Q + N * .0008, 'funda', ua=a, ub=b)
    A.rejilla(Q - N * .0008, 'funda', ua=a, ub=b, gira=True)
    # dobladillo de abajo y de los dos cantos, con su pespunte
    n2 = 300
    c = np.concatenate([np.stack([np.full(60, .002), np.linspace(lb[-1] - .004, .010, 60)], 1),
                        np.stack([.002 + .008 * (1 - np.cos(np.linspace(0, math.pi / 2, 10))), .010 - .008 * np.sin(np.linspace(0, math.pi / 2, 10))], 1),
                        np.stack([np.linspace(.012, la[-1] - .012, n2), np.full(n2, .002)], 1),
                        np.stack([la[-1] - .010 + .008 * np.sin(np.linspace(0, math.pi / 2, 10)), .002 + .008 * (1 - np.cos(np.linspace(0, math.pi / 2, 10)))], 1),
                        np.stack([np.full(60, la[-1] - .002), np.linspace(.010, lb[-1] - .004, 60)], 1)])
    C = S_.p(c[:, 0], c[:, 1])
    med = np.array([la[-1] / 2, lb[-1] * .6])
    hac = c + unit(np.stack([np.clip(med[0] - c[:, 0], -.02, .02), np.clip(med[1] - c[:, 1], -.02, .02)], 1)) * .004
    D = unit(C - S_.p(hac[:, 0], hac[:, 1]))
    ribete(A, C, D, w=.0095, th=.0010, bulto=.0012, mat='funda', cerrado=False)
    # tres tiras cosidas que lo sujetan al casco
    for f in (.16, .5, .84):
        q = np.linspace(lb[-1] - .034, lb[-1] - .003, 14)
        P_, N_ = S_.ev(np.full(14, la[-1] * f), q)
        cinta(A, P_ + N_ * .0010, N_, .020, .0014, 'cincha')
    # malla del juego: cara de fuera y vuelta
    xa = np.linspace(0, la[-1], 27)
    xb = np.array([0, .10, .34, .62, .86, 1.0]) * lb[-1]
    AA, BB = np.meshgrid(xa, xb, indexing='ij')
    Q, N = S_.ev(AA, BB)
    B.rejilla(Q + N * .0016, xa, xb, dens=.80)
    B.rejilla(Q - N * .0010, xa, xb, gira=True, dens=.40)
    print('   cubrenuca: alto med %.0f mm, ancho %.0f mm' % (lb[-1] * 1e3, la[-1] * 1e3))
    return A, B


# ------------------------------------------------------------------ cascos de comunicación
def copa_auricular():
    """Copa de auricular: z = fuera, y = arriba, x = delante. Apoyo de la almohadilla en z = 0."""
    A, B = Alta(), Baja()
    alm = redondea([(-.030, -.040), (.030, -.040), (.031, .034), (-.031, .034)], .022, n=10)
    # almohadilla: toro de espuma con costura
    c = camino(np.c_[alm * .84, np.full(len(alm), .0085)], .0015, cerrado=True, suav=3)
    tubo(A, c, .0092, 'cuero', seg=20, cerrado=True, N=(0, 0, 1))
    # copa
    cop = redondea([(-.028, -.037), (.024, -.039), (.031, -.020), (.031, .020), (.022, .036), (-.024, .036), (-.031, .018), (-.031, -.022)], .010, n=6)
    A.bm(bm_extruye(cop, .0165, .0055, 6), 'polimero', tras(0, 0, .0150))
    A.bm(bm_extruye(redondea([(-.021, -.028), (.017, -.029), (.023, -.014), (.023, .014), (.016, .027), (-.018, .027), (-.023, .013), (-.023, -.016)], .007, n=5), .0060, .0016, 3), 'polimero', tras(0, 0, .0290))
    A.bm(bm_extruye(redondea([(-.013, -.004), (.013, -.004), (.013, .013), (-.013, .013)], .003), .0070, .0008, 2), 'polimero', tras(0, .004, .0290))
    for k in range(4):
        A.bm(bm_caja(.017, .0014, .0016, .0005, 1), 'goma', tras(0, .0045 + k * .0032, .0362))
    # micrófonos ambiente, tapa de pilas, botones
    for x, y in ((.0265, .017), (.0275, -.012)):
        A.bm(bm_torno([(0, .0040), (.0032, .0040), (.0042, .0030), (.0044, 0)][::-1], 18), 'espuma', tras(x, y, .0275))
    A.bm(bm_torno([(0, .0060), (.0070, .0060), (.0078, .0050), (.0078, 0)][::-1], 26), 'polimero', tras(-.008, -.0185, .0325))
    A.bm(bm_caja(.0095, .0016, .0012, .0004, 1), 'polimero', tras(-.008, -.0185, .0390))
    for k in (0, 1):
        A.bm(bm_caja(.0065, .0048, .0030, .0013, 2), 'goma', tras(.0095, -.0145 - k * .0070, .0350))
    # baja
    k = np.linspace(0, len(c) - 1, 15).astype(int)
    m = 24
    s = np.linspace(0, len(alm), m, endpoint=False).astype(int)
    an = alm[s]
    lay = [(.86, -.0004), (1.0, .0055), (1.0, .0125), (.95, .0160), (1.00, .0175), (1.00, .0265), (.86, .0318)]
    G = np.stack([np.c_[an * r, np.full(m, zz)] for r, zz in lay], 1)
    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([an, an[:1]]), axis=0), axis=1))])
    ub = np.concatenate([[0], np.cumsum([math.hypot((lay[i + 1][0] - lay[i][0]) * .03, lay[i + 1][1] - lay[i][1]) for i in range(len(lay) - 1)])])
    B.rejilla(G, per, ub, cu=True, gira=False)
    f = list(range(m))
    B.t.append(dict(V=G[:, -1], F=[f], U=[[tuple(p) for p in an * .86]], dens=1.0))
    B.bm(bm_extruye(redondea([(-.021, -.028), (.017, -.029), (.023, -.014), (.023, .014), (.016, .027), (-.018, .027), (-.023, .013), (-.023, -.016)], 0, n=0), .0085, .0014, 1), tras(0, 0, .0285), quita=lambda f: f.normal.z < -.9)
    return A, B


def cascos_radio(cu, diadema=True, V=None):
    """Par de copas + micrófono de brazo; con diadema acolchada o con brazos al carril del casco (V)."""
    A, B = Alta(), Baja()
    ex, ey, ez = cu.oreja
    ca, cb = copa_auricular()
    M = {}
    for sg in (1, -1):
        n = unit(np.array([sg, -.06, .05]))
        y = unit(np.array([0, .10, 1.0]) - n * (np.array([0, .10, 1.0]) @ n))
        x = np.cross(y, n)
        if sg < 0:                                                      # la copa derecha es la imagen especular
            Mc = mat4([sg * (ex - .0060), ey - .001, ez - .001], -x, y, n)
        else:
            Mc = mat4([sg * (ex - .0060), ey - .001, ez - .001], x, y, n)
        M[sg] = Mc
        A.une(ca, Mc)
        B.une(cb, Mc)
    delante = M[1][:3, 0] if M[1][1, 0] < 0 else -M[1][:3, 0]
    if diadema:
        z0 = ez + .030
        top = cu.coronilla + .0145
        ax = ex + .0140
        t = np.linspace(0, math.pi, 120)
        p = 2.2
        C = np.stack([np.sign(np.cos(t)) * np.abs(np.cos(t)) ** (2 / p) * ax, np.full(120, ey + .008), z0 + np.abs(np.sin(t)) ** (2 / p) * (top - z0)], 1)
        if V is not None:                                               # apoya de verdad: por arriba sigue el contorno de la gorra
            az, tt = np.meshgrid(np.linspace(-math.pi, math.pi, 361), np.linspace(0, .97, 90))
            Q = V.ev(az.ravel(), tt.ravel())
            Q = Q[np.abs(Q[:, 1] - ey - .008) < .012]
            ang = np.arctan2(Q[:, 2] - z0, Q[:, 0])
            rr = np.hypot(Q[:, 2] - z0, Q[:, 0])
            gr = np.radians(np.arange(0, 181, 5.0))
            cont = np.array([np.max(rr[np.abs(ang - g) < math.radians(5)], initial=0) for g in gr])
            a = np.arctan2(C[:, 2] - z0, C[:, 0])
            r = np.hypot(C[:, 2] - z0, C[:, 0])
            w = sstep(math.radians(22), math.radians(62), np.minimum(a, math.pi - a))
            r = r * (1 - w) + (np.interp(a, gr, cont) + .0082) * w
            r = np.convolve(np.pad(r, 8, 'edge'), np.ones(17) / 17, 'valid')
            C[:, 0], C[:, 2] = np.cos(a) * r, z0 + np.sin(a) * r
            print('   diadema sobre la gorra: hueco de antes arriba (mm)', round(float(top - z0 - np.interp(math.pi / 2, gr, cont)) * 1000, 1))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        q = np.linspace(0, s[-1], 160)
        C = np.stack([np.interp(q, s, C[:, k]) for k in range(3)], 1)
        ctr = np.array([0, ey + .008, z0 + .02])
        N = unit(C - ctr)
        # alma de acero y funda acolchada con segmentos cosidos
        i0, i1 = 22, 138
        barrido(A, C, N, seccion_cinta(.014, .0024, orillo=0), 'metal')
        u = np.linspace(0, 1, i1 - i0)
        Cc, Nc = C[i0:i1], N[i0:i1]
        la = np.linspace(-1, 1, 40)
        T, NN, Bn = marcos(Cc, Nc)
        seg = np.abs(np.sin(u * math.pi * 7))
        hh = (.0058 * (.72 + .28 * seg ** .5) * perfil_borde(np.minimum(u, 1 - u) * .24, .008))[:, None] * perfil_borde((1 - np.abs(la)) * .019, .012, 2)[None]
        P = Cc[:, None] + Bn[:, None] * (la * .019)[None, :, None] + NN[:, None] * (.0012 + hh)[..., None]
        A.rejilla(P, 'cordura', gira=True)
        P = Cc[:, None] + Bn[:, None] * (la * .019)[None, :, None] - NN[:, None] * (.0002 + hh * .9)[..., None]
        A.rejilla(P, 'malla3d', gira=False)
        k = np.linspace(0, len(Cc) - 1, 24).astype(int)
        lb = np.array([-1.0, -.55, .55, 1.0])
        ht = np.array([0, .0062, .0062, 0])
        P = Cc[k][:, None] + Bn[k][:, None] * (lb * .0195)[None, :, None] + NN[k][:, None] * ht[None, :, None]
        sk = q[i0:i1][k]
        B.rejilla(P, sk, lb * .0195, gira=True)
        P = Cc[k][:, None] + Bn[k][:, None] * (lb * .0195)[None, :, None] - NN[k][:, None] * ht[None, :, None] * .9
        B.rejilla(P, sk, lb * .0195, gira=False, dens=.45)
        for a, b in ((0, i0 + 3), (i1 - 3, 159)):
            k = np.linspace(a, b, 5).astype(int)
            B.cinta(C[k], N[k], .0144, .0028, dorso=True, dens=.8)
        # horquillas de alambre a cada copa
        for sg in (1, -1):
            Mc = M[sg]
            pts = [C[0 if sg > 0 else -1] + [0, 0, .004], (Mc @ np.array([0, .046, .026, 1]))[:3], (Mc @ np.array([0, .030, .0315, 1]))[:3], (Mc @ np.array([0, .012, .0325, 1]))[:3]]
            tubo(A, camino(np.array(pts), .002, suav=2), .0021, 'metal', seg=10)
    else:
        # brazo articulado al carril
        for sg in (1, -1):
            Mc = M[sg]
            pr = V.p(np.float64(sg * math.radians(94)), np.float64(math.asin((cu.ojo_z + .056 - V.c[2]) / .125)), .0095)
            pts = [pr, pr + np.array([sg * .007, .002, -.012]), (Mc @ np.array([0, .043, .030, 1]))[:3], (Mc @ np.array([0, .022, .0335, 1]))[:3]]
            C = camino(np.array(pts), .002, suav=3)
            barrido(A, C, np.array([sg, 0, 0.0]), seccion_cinta(.0125, .0045, orillo=0), 'polimero')
            k = np.linspace(0, len(C) - 1, 5).astype(int)
            B.cinta(C[k], np.tile([sg, 0, 0.0], (5, 1)), .0129, .0050, dens=.8)
            q = mat4(pr, [0, 1, 0], [0, 0, 1], [sg, 0, 0]) if sg > 0 else mat4(pr, [0, -1, 0], [0, 0, 1], [sg, 0, 0])
            A.bm(bm_caja(.021, .013, .010, .002, 2), 'polimero', q)
            B.bm(bm_caja(.0212, .0132, .0102, .002, 1), q, dens=.8)
    # micrófono: brazo de alambre forrado y espuma
    Mc = M[1]
    p0 = (Mc @ np.array([.026 if Mc[1, 0] < 0 else -.026, -.026, .020, 1]))[:3]
    p1 = np.array([.047, cu.ojo_y + .004, cu.ojo_z - .064])
    pm = p0 * .5 + p1 * .5 + np.array([.010, -.004, -.010])
    C = camino(np.array([(Mc @ np.array([.012 if Mc[1, 0] < 0 else -.012, -.030, .024, 1]))[:3], p0, p0 * .75 + pm * .25 + [.003, 0, -.004], pm, p1 + [.008, .014, -.002], p1]), .0015, suav=6)
    tubo(A, C, .0019, 'goma', seg=12)
    B.tubo(C[np.linspace(0, len(C) - 1, 8).astype(int)], .0021, seg=5, dens=.8)
    T = unit(p1 - C[-6])
    Me = mat4(p1, np.cross([0, 0, 1.0], T), np.cross(T, np.cross([0, 0, 1.0], T)), T)
    perf = [(0, .0150), (.0045, .0142), (.0078, .0110), (.0090, .0050), (.0088, -.0030), (.0066, -.0090), (.0030, -.0110)][::-1]
    A.bm(bm_torno(perf, 26), 'espuma', Me)
    B.bm(bm_torno([(0, .0152), (.0082, .0110), (.0092, .0020), (.0040, -.0110)][::-1], 9), Me)
    # cable que baja de la copa izquierda
    pc = [(Mc @ np.array([-.016 if Mc[1, 0] < 0 else .016, -.036, .020, 1]))[:3]]
    pc += [pc[0] + np.array([.004, .010, -.030]), np.array([.088, cu.cuello[1] + .030, cu.cuello[2] + .018]), np.array([.092, cu.cuello[1] + .055, cu.cuello[2] - .030])]
    C = camino(np.array(pc), .002, suav=5)
    tubo(A, C, .0020, 'goma', seg=12, trenza=.00012)
    B.tubo(C[np.linspace(0, len(C) - 1, 7).astype(int)], .0022, seg=4, dens=.6)
    return A, B


# ------------------------------------------------------------------ gafas y antiparras
def _arco_cara(cu, z, margen, g=66, n=81, dzs=(-.006, 0, .008)):
    """Arco de lente alrededor de los ojos, a `margen` de la cara más saliente (la nariz no cuenta)."""
    an = np.radians(np.linspace(-g, g, n))
    cy = cu.cab_c[1]
    r = np.zeros(n)
    for i, a in enumerate(an):
        d = np.array([math.sin(a), -math.cos(a), 0])
        for dz in dzs:
            p = piel(cu, np.array([0, cy, z + dz]), d, 0)
            r[i] = max(r[i], (p - np.array([0, cy, z + dz])) @ d)
    gr = np.abs(np.degrees(an))
    r[gr < 17] = np.interp(np.degrees(an)[gr < 17], np.degrees(an)[gr >= 17], r[gr >= 17])
    r = .5 * (r + r[::-1])
    for _ in range(6):
        r[1:-1] = np.maximum(r[1:-1], .5 * (r[:-2] + r[2:]))
    r = suaviza(r[:, None, None], 8)[:, 0, 0] + margen
    return an, r, cy


def gafas(cu, caras=('Head_f1', 'Head_f5')):
    """Gafas balísticas envolventes de lente única con montura superior, puente y patillas."""
    A, B = Alta(), Baja()
    zc = cu.ojo_z + .003
    an, r, cy = _arco_cara(cu, zc, .0070, 51.5)
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(np.sin(an) * r), np.diff(np.cos(an) * r)))])
    s -= s[-1] / 2
    fn = lambda a, b: np.stack([np.sin(np.interp(a, s, an)) * (np.interp(a, s, r) - .0028 * (b / .02) ** 2), cy - np.cos(np.interp(a, s, an)) * (np.interp(a, s, r) - .0028 * (b / .02) ** 2), zc + b], -1)
    S = Sup(fn, eps=.0012)
    L = s[-1]
    arriba = lambda a: .0190 - .0040 * (np.abs(a) / L) ** 3 - .0060 * sstep(.90, 1.0, np.abs(a) / L) ** 2
    abajo = lambda a: -(.0060 + .0165 * sstep(.004, .020, np.abs(a)) - .0150 * sstep(L * .60, L, np.abs(a)))
    # hueco de la nariz: el borde de abajo sube hasta librar 1,5 mm la nariz de las caras que las llevan
    ax = np.linspace(-.034, .034, 69)
    toca = np.full(69, -.03)
    for i, x in enumerate(ax):
        for b_ in np.arange(.012, -.0235, -.0007):
            q, m = (np.asarray(v).reshape(-1) for v in S.ev(np.float64(x), np.float64(b_)))
            for c in caras:
                h = cu.bvh_c[c].ray_cast(Vector(q + m * .05), Vector(-m), .0515)
                if h[0] is not None:
                    toca[i] = max(toca[i], b_)
            if toca[i] > -.03:
                break
    toca = np.maximum(toca, toca[::-1])
    toca = np.array([toca[max(0, i - 2):i + 3].max() for i in range(69)]) + .0012
    print('   gafas: puente de la nariz hasta %.1f mm, medio ancho %.1f mm' % (toca.max() * 1e3, np.abs(ax[toca > -.0225]).max() * 1e3 if (toca > -.0225).any() else 0))
    base_ = abajo
    abajo = lambda a: np.maximum(base_(a), np.interp(a, ax, suaviza(toca[:, None, None], 1)[:, 0, 0], left=-1, right=-1))
    a = np.unique(np.concatenate([np.linspace(-L, L, 160), np.linspace(-.03, .03, 90)]))
    t = np.linspace(0, 1, 40)
    AA, TT = np.meshgrid(a, t, indexing='ij')
    BB = abajo(AA) + (arriba(AA) - abajo(AA)) * TT
    P, N = S.ev(AA, BB)
    A.rejilla(P + N * .0022, 'lente', ua=a, ub=t * .036)
    A.rejilla(P, 'lente', ua=a, ub=t * .036, gira=True)
    for bf, j in ((abajo, 0), (arriba, 1)):
        P, N = S.ev(a, bf(a))
        A.rejilla(np.stack([P, P + N * .0022], 1), 'lente', gira=(j == 1))
    # montura superior
    P, N = S.ev(a, arriba(a) + .0010)
    sec = np.array([(-.0036, -.0012), (-.0036, .0042), (-.0020, .0052), (.0022, .0048), (.0036, .0034), (.0036, -.0012)])
    barrido(A, P, N, sec, 'polimero')
    # almohadilla de nariz
    for sg in (-1, 1):
        xn = .0105
        q = S.p(np.float64(sg * xn), np.float64(float(abajo(np.float64(sg * xn))) + .004))
        A.bm(bm_caja(.0035, .010, .015, .0015, 2), 'goma', mat4(q + [0, .0045, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]) @ rot('Y', sg * 20))
    ak = np.unique(np.round(np.concatenate([np.linspace(-L, L, 15), [-L * .97, -L * .93, L * .93, L * .97], np.linspace(-.024, .024, 13)]), 5))
    TT2 = np.array([0, 1.0])
    AA, TT = np.meshgrid(ak, TT2, indexing='ij')
    BB = abajo(AA) + (arriba(AA) - abajo(AA)) * TT
    P, N = S.ev(AA, BB)
    B.rejilla(P + N * .0024, ak, np.array([0, .036]))
    B.rejilla(P - N * .0002, ak, np.array([0, .036]), gira=True, dens=.5)
    P, N = S.ev(ak, arriba(ak) + .0010)
    B.cinta(P - N * .001, N, .0074, .0060)
    # patillas
    for sg in (1, -1):
        e = S.p(np.float64(sg * L), np.float64(.012))
        pts = np.array([e, e + np.array([sg * .0035, .016, .001]), np.array([sg * (cu.oreja[0] - .0070), cu.oreja[1] - .030, zc + .0125]), np.array([sg * (cu.oreja[0] - .010), cu.oreja[1] + .002, zc + .011]), np.array([sg * (cu.oreja[0] - .014), cu.oreja[1] + .020, zc + .001])])
        for i in range(1, 4):
            o = np.array([0, pts[i][1], pts[i][2]])
            q = piel(cu, o, np.array([sg, 0, 0.0]), .0022)
            if abs(q[0]) > abs(pts[i][0]) and i < 3:
                pts[i][0] = q[0]
        C = camino(pts, .002, suav=5)
        N = np.tile([sg, 0, 0.0], (len(C), 1))
        w = np.interp(np.linspace(0, 1, len(C)), [0, .15, .7, 1], [1.25, 1, .8, .9])
        barrido(A, C, N, seccion_cinta(.0085, .0032, orillo=0), 'polimero', escala=w)
        i = np.linspace(0, len(C) - 1, 5).astype(int)
        B.cinta(C[i], N[i], .0085, .0034, dorso=True, dens=.8)
    return A, B


def antiparras(cu, V, z0=None, h=.0045):
    """Antiparras de lente única subidas sobre el frente del casco, con espuma, montura y cinta elástica alrededor."""
    A, B = Alta(), Baja()
    z = cu.ojo_z
    S = V.sup(0, z + .094 if z0 is None else z0, h)
    W, H = .083, .040
    con = lambda k: redondea(np.array([(-W, -.018), (-W * .72, -H), (-.020, -H * .92), (0, -H * .55), (.020, -H * .92), (W * .72, -H), (W, -.018), (W * .97, .024), (W * .55, H), (-W * .55, H), (-W * .97, .024)]) * k, [.012, .018, .012, .010, .012, .018, .012, .016, .020, .020, .016], n=6)
    # la antiparra es más plana que el casco: superficie propia de radio mayor
    P0, T0, B0, N0 = (np.asarray(q).reshape(-1) for q in S.marco(np.float64(0), np.float64(0)))
    G = plano(P0 + N0 * .004, T0, B0, curva_x=6.2, curva_y=2.2)
    # montura: banda entre dos contornos con volumen, espuma detrás y lente delante
    c1, c0 = con(1.0), con(.80)
    n = 220
    def rem(c):
        q = np.vstack([c, c[:1]])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        u = np.linspace(0, s[-1], n + 1)
        return np.stack([np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])], 1)
    c1, c0 = rem(c1), rem(c0)
    perf = [(0.0, .000), (-.02, .012), (.04, .0185), (.30, .0215), (.75, .0205), (1.0, .0170), (1.04, .0120)]
    fil = np.stack([G.p(c1[:, 0] * (1 - f) + c0[:, 0] * f, c1[:, 1] * (1 - f) + c0[:, 1] * f) + G.ev(c1[:, 0] * (1 - f) + c0[:, 0] * f, c1[:, 1] * (1 - f) + c0[:, 1] * f)[1] * hh for f, hh in perf], 1)
    A.rejilla(fil[:-1, 1:], 'polimero', cu=True)
    A.rejilla(fil[:-1, :2], 'espuma', cu=True)
    # lente
    m = 40
    r = np.linspace(0, 1, m)
    L_ = np.stack([G.p(c0[:, 0] * k, c0[:, 1] * k - (1 - k) * .000) + G.ev(c0[:, 0] * k, c0[:, 1] * k)[1] * (.0150 + .0025 * (1 - k ** 2)) for k in r[::-1]], 1)
    A.rejilla(L_[:-1], 'lente', cu=True)
    # baja
    k = np.linspace(0, n, 45).astype(int)
    fb = fil[k][:, [0, 1, 3, 5, 6]]
    sk = np.linspace(0, .40, 45)
    B.rejilla(fb[:-1], sk, np.array([0, .012, .026, .040, .046]), cu=True)
    q = L_[k][:-1, 0] + (L_[k][:-1, 0] - L_[k][:-1, 1]) * 1.0
    cen = G.p(np.float64(0), np.float64(0)) + N0 * .0178
    F = [[i, (i + 1) % 44, 44] for i in range(44)]
    uv = np.vstack([c0[k][:-1], [[0, 0]]])
    B.t.append(dict(V=np.vstack([q, cen]), F=F, U=[[tuple(uv[i]) for i in f] for f in F], dens=.8))
    # cinta elástica alrededor del casco
    N_ = 200
    az = np.linspace(math.radians(31), math.radians(329), N_)
    zz = np.interp(np.degrees(az), [31, 60, 100, 180, 260, 300, 329], [z + .094, z + .086, z + .076, z + .060, z + .076, z + .086, z + .094])
    a2 = (az + math.pi) % (2 * math.pi) - math.pi
    el = np.arcsin(np.clip((zz - V.c[2]) / V.radio(a2, 0 * a2 + .3), -.9, .9))
    for _ in range(5):
        el = np.arcsin(np.clip((zz - V.c[2]) / V.radio(a2, el), -.9, .9))
    C = V.p(a2, el, np.full(N_, h + .0022))
    e0, e1 = G.ev(np.float64(W * .985), np.float64(.002)), G.ev(np.float64(-W * .985), np.float64(.002))
    C[0], C[-1] = e0[0] + e0[1] * .008, e1[0] + e1[1] * .008
    C[1:-1] = suaviza(C[:, None], 5)[1:-1, 0]
    t = np.clip((el - V.el_borde(a2)) / (math.pi / 2 - V.el_borde(a2)), 0, .98)
    N = V.nor(a2, t)
    cinta(A, C, N, .036, .0020, 'elastico', borde=.004)
    k = np.linspace(0, N_ - 1, 33).astype(int)
    B.cinta(C[k], N[k], .0365, .0024)
    return A, B


# ------------------------------------------------------------------ braga y pasamontañas
def _tubo_cuello(cu, zf, n=132):
    """Radio exterior de caras + cuello + hombros por ángulo y altura, desde el eje del cuello."""
    na, nb = cu.J['neck_01']
    def eje(z):
        t = np.clip((z - na[2]) / (nb[2] - na[2]), -.3, 1.6)
        return na[1] + (nb[1] - na[1]) * t + .010
    return eje


def _radios(cu, eje, th, z, extra_bvh=(), maxd=.17):
    """último impacto (piel exterior de la más saliente) en cada dirección horizontal."""
    R = np.zeros((len(th), len(z)))
    arb = list(cu.bvh_c.values()) + list(extra_bvh)
    for j, zz in enumerate(z):
        o = np.array([0, eje(zz), zz])
        for i, a in enumerate(th):
            d = Vector((math.sin(a), -math.cos(a), 0))
            for bv in arb:
                h = bv.ray_cast(Vector(o) + d * maxd, -d, maxd)
                if h[0] is not None:
                    R[i, j] = max(R[i, j], maxd - h[3])
    return R


def braga(cu, subida=True, semilla=5):
    """Braga de cuello de punto fino. Tela real: tubo más largo que el hueco, arrugado por simulación entre los dos bordes."""
    n, m = 150, 92
    th = np.linspace(-math.pi, math.pi, n, endpoint=False)
    eje = _tubo_cuello(cu, None)
    ez = cu.ojo_z
    zb = cu.cuello[2] - .020
    f = .5 + .5 * np.cos(th)
    top = ez - .098 + .076 * f ** 2.2 if subida else ez - .128 + .024 * f
    zz = np.linspace(zb - .01, ez - .010, 46)
    nth = 72
    t72 = np.linspace(-math.pi, math.pi, nth, endpoint=False)
    R = _radios(cu, eje, t72, zz, (cu.bvh,))
    tope = np.interp(zz, [cu.cuello[2] - .02, cu.cuello[2] + .045, ez - .10], [.082, .086, .13])
    R = np.where((R < .035) | (R > tope[None] * 1.6), np.nan, np.minimum(R, tope[None]))
    for j in range(len(zz)):
        v = R[:, j]
        ok = ~np.isnan(v)
        R[:, j] = np.interp(t72, t72[ok], v[ok], period=2 * math.pi) if ok.any() else .07
    # convexa por anillos: la tela salva surcos y boca
    c = np.cos(t72[:, None] - t72[None])
    for j in range(len(zz)):
        sop = (R[:, j][None] * np.where(c > 0, c, 0)).max(axis=1)
        R[:, j] = np.maximum(R[:, j], np.where(c > .3, sop[None] / np.maximum(c, .3), 9).min(axis=1))
    R = suaviza(R, 2, cu=True)
    lim = np.linspace(0, 1, m)
    rq = lambda th_, z_: _bil(R, t72, zz, th_, z_)
    TH = np.repeat(th[:, None], m, 1)
    Z = zb + (top[:, None] - zb) * lim[None]
    Rr = rq(TH, Z)
    # la barbilla manda: por debajo de ella la tela cae recta y se amontona en el cuello
    for i in range(n):
        for j in range(m - 2, -1, -1):
            Rr[i, j] = max(Rr[i, j], Rr[i, j + 1] - (.0011 if subida else .0006) * (1 + 1.5 * (1 - lim[j])))
    Rr = suaviza(Rr, 3, cu=True) + .0048
    if subida:                                                     # la punta de la nariz levanta la tela
        Rr = np.maximum(Rr, rq(TH, Z) + .0055) + .0045 * np.exp(-(TH / .22) ** 2) * sstep(.72, .98, lim)[None]
    if not subida:
        Rr = Rr + .012 * np.exp(-((lim - .35) / .30) ** 2)[None]
    dr = np.stack([np.sin(TH), -np.cos(TH), 0 * TH], -1)
    ctr = np.stack([0 * Z, eje(Z), Z], -1)
    P = ctr + dr * Rr[..., None]
    # arrugas: pliegues horizontales inclinados que se bifurcan (tela que sobra a lo alto), más hondos abajo
    env = (sstep(1.0, .55, lim) if subida else sstep(1.02, .80, lim))[None] * sstep(-.02, .10, lim)[None]
    w1 = fbm(np.cos(TH) * 1.6 + 5, np.sin(TH) * 1.6, lim[None] * 1.2, seed=semilla, oct=3)
    w2 = fbm(np.cos(TH) * 3.1, np.sin(TH) * 3.1 + 7, lim[None] * 2.4, seed=semilla + 4, oct=3)
    s_alto = (Z - zb)
    fase = s_alto / .021 * 2 * math.pi + 5.5 * w1 + 2.2 * w2 + 1.4 * np.sin(TH + 1)
    cres = np.sin(fase)
    pliegue = np.sign(cres) * np.abs(cres) ** .8
    amp = .0070 * (.55 + .55 * fbm(np.cos(TH) * 2.2, np.sin(TH) * 2.2 + 3, lim[None] * 3, seed=semilla + 9)) * env
    P = P + dr * (amp * (pliegue + .55) + .0014 * fbm(TH * 5, lim[None] * 30, 3, seed=semilla + 2) * (.3 + env))[..., None]
    P[..., 2] += -.0042 * np.cos(fase) * env * (amp / .007)
    # simulación corta para que la tela encuentre su sitio (sin atravesar cara, cuello ni camisa)
    I, J = np.meshgrid(np.arange(n), np.arange(m - 1), indexing='ij')
    I, J = I.ravel(), J.ravel()
    idx = lambda i, j: (i % n) * m + j
    Q = np.stack([idx(I, J), idx(I + 1, J), idx(I + 1, J + 1), idx(I, J + 1)], 1)
    fijo = np.zeros((n, m))
    fijo[:, 0] = 1
    fijo[:, -1] = 1
    fijo[:, 1:-1] = .10
    G = P
    G = suaviza(G, 1, cu=True)
    A, B = Alta(), Baja()
    ua = np.linspace(-math.pi, math.pi, n + 1) * .085
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2).mean(axis=0))])
    # más densa para el horneado (Catmull por SupRej lineal + suavizado)
    Gc = np.concatenate([G, G[:1]], 0)
    S = SupRej(Gc, su=ua, sv=L, cu=True)
    a, b = np.linspace(ua[0], ua[-1], 421)[:-1], np.linspace(0, L[-1], 220)
    AA, BB = np.meshgrid(a, b, indexing='ij')
    Pp = suaviza(S.p(AA, BB), 2, cu=True)
    A.rejilla(Pp, 'braga', ua=np.append(a, ua[-1]), ub=b, cu=True)
    dd = Pp - np.stack([0 * Pp[..., 0], eje(Pp[..., 2]), Pp[..., 2]], -1)
    A.rejilla(Pp - unit(dd) * .0016, 'braga', ua=np.append(a, ua[-1]), ub=b, cu=True, gira=True)
    # dobladillos cosidos arriba y abajo
    for y, y2 in ((L[-1], L[-1] - .010), (0, .010)):
        P0 = S.p(np.append(a, ua[-1]), np.full(421, y))
        up = unit(P0 - S.p(np.append(a, ua[-1]), np.full(421, y + (-.003 if y > 0 else .003))))
        ribete(A, P0, up, w=.0075, th=.0009, bulto=.0012, mat='braga')
    lin_a = np.linspace(ua[0], ua[-1], 57 if subida else 49)
    lin_b = np.concatenate([[0], np.linspace(.004, L[-1] - .004, 21 if subida else 15), [L[-1]]])
    AA, BB = np.meshgrid(lin_a[:-1], lin_b, indexing='ij')
    P1 = S.p(AA, BB)
    d1 = unit(P1 - np.stack([0 * P1[..., 0], eje(P1[..., 2]), P1[..., 2]], -1))
    B.rejilla(P1 + d1 * .0008, lin_a, lin_b, cu=True, dens=.9)
    B.rejilla(np.stack([P1[:, -1] + d1[:, -1] * .0008, P1[:, -1] - d1[:, -1] * .0030 - [0, 0, .010]], 1), lin_a, np.array([0, .010]), cu=True, dens=.5)
    B.rejilla(np.stack([P1[:, 0] - d1[:, 0] * .0030 + [0, 0, .010], P1[:, 0] + d1[:, 0] * .0008], 1), lin_a, np.array([0, .010]), cu=True, dens=.4)
    return A, B


def _bil(R, a, b, x, y):
    n, m = R.shape
    i = (x - a[0]) / (a[1] - a[0])
    i0 = np.floor(i).astype(int)
    fi = i - i0
    j = np.clip((y - b[0]) / (b[1] - b[0]), 0, m - 1.001)
    j0 = np.floor(j).astype(int)
    fj = j - j0
    g = lambda p, q: R[p % n, q]
    return (g(i0, j0) * (1 - fi) + g(i0 + 1, j0) * fi) * (1 - fj) + (g(i0, j0 + 1) * (1 - fi) + g(i0 + 1, j0 + 1) * fi) * fj


def pasamontanas(cu, cara='Head_f6'):
    """Pasamontañas de punto acanalado ceñido a una cara: abertura de ojos con doble costura y arrugas en el cuello."""
    cab = [o for o in cu.cabezas if o.name == cara][0]
    bv = cu.bvh_c[cara]
    ez, ey = cu.ojo_z, cu.ojo_y
    c0 = np.array([0, cu.cab_c[1] + .012, ez - .014])
    n, m = 200, 150
    az = np.linspace(-math.pi, math.pi, n, endpoint=False)
    el = np.radians(np.linspace(-66, 90, m))
    AZ, EL = np.meshgrid(az, el, indexing='ij')
    D = np.stack([np.sin(AZ) * np.cos(EL), -np.cos(AZ) * np.cos(EL), np.sin(EL)], -1)
    # malla gruesa de radios, relleno y afinado
    na, me_ = 96, 66
    a2, e2 = np.linspace(-math.pi, math.pi, na, endpoint=False), np.radians(np.linspace(-66, 90, me_))
    R = np.full((na, me_), np.nan)
    for i, a in enumerate(a2):
        for j, e in enumerate(e2):
            d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
            h = bv.ray_cast(Vector(c0) + d * .3, -d, .3)
            if h[0] is not None:
                R[i, j] = .3 - h[3]
    for j in range(me_ - 2, -1, -1):
        bad = np.isnan(R[:, j]) | (R[:, j] < .03)
        R[bad, j] = R[bad, j + 1]
    R[:, -1] = np.nanmean(R[:, -2])
    R0 = R.copy()
    for _ in range(6):
        R = np.maximum(R, suaviza(R, 2, cu=True))
    R = np.maximum(R0 + .0022, suaviza(R, 2, cu=True) + .0035)
    ge = np.radians(np.linspace(-66, 90, me_))
    Rf = _bil(R, a2, ge, AZ, EL)
    Rf[:, -1] = Rf[:, -1].mean()
    # contorno de la abertura: superelipse alrededor de los ojos (en x, z)
    P = c0 + D * Rf[..., None]
    x, zr = P[..., 0], P[..., 2] - (ez + .002)
    s = ((np.abs(x) / .066) ** 2.6 + (np.abs(zr + .10 * x ** 2 / .066) / np.where(zr > 0, .0215, .0235)) ** 2.6) ** (1 / 2.6)
    s = np.where(P[..., 1] < ey + .055, s, 9)
    dist = (s - 1) * .024
    # arrugas: tirantes desde las esquinas de la abertura y amontonado bajo la mandíbula
    aba = sstep(ez - .075, ez - .125, P[..., 2])
    w = fbm(np.cos(AZ) * 2, np.sin(AZ) * 2, P[..., 2] * 9, seed=111)
    h = .0030 * aba * np.sin(P[..., 2] / .017 * 2 * math.pi + 5 * w) + .0010 * fbm(AZ * 4, P[..., 2] * 40, 2, seed=112)
    ang = np.arctan2(np.abs(zr), np.abs(np.abs(x) - .060))
    h = h + .0013 * np.sin(ang * 9 + 3 * w) * np.exp(-(np.clip(dist, 0, 9) / .020) ** 1.5) * sstep(.035, .055, np.abs(x))
    h = h + .0016 * np.exp(-((dist - .0055) / .0045) ** 2)                                   # dobladillo grueso
    h = h - .0011 * np.exp(-((dist - .0118) / .0011) ** 2)
    P = P + D * h[..., None]
    # la abertura se recorta: los puntos de dentro se llevan al borde y hacia la piel
    dentro = dist < 0
    A, B = Alta(), Baja()
    I, J = np.meshgrid(np.arange(n), np.arange(m - 1), indexing='ij')
    I, J = I.ravel(), J.ravel()
    I2 = (I + 1) % n
    quita = dentro[I, J] & dentro[I2, J] & dentro[I2, J + 1] & dentro[I, J + 1]
    corte = lambda i, j: P[i, j, 2] < cu.cuello[2] + .010 - .018 * (.5 + .5 * np.cos(az[i]))
    bajo = corte(I, J) & corte(I2, J)
    ok = ~(quita | bajo)
    # ajusta los vértices interiores que quedan en el borde: proyecta radialmente sobre s = 1
    P2 = P.copy()
    sc = np.where(dentro, 1 / np.maximum(s, .2), 1)
    xn, zn = x * sc, (zr * sc)
    tgt = np.stack([xn, P[..., 1], zn + ez + .002], -1)
    d2 = unit(tgt - c0)
    a3, e3 = np.arctan2(d2[..., 0], -d2[..., 1]), np.arcsin(np.clip(d2[..., 2], -1, 1))
    P2 = np.where(dentro[..., None], c0 + d2 * (_bil(R, a2, ge, a3, e3) - .0008)[..., None], P2)
    idx = lambda i, j: i * m + j
    Q = np.stack([idx(I, J), idx(I2, J), idx(I2, J + 1), idx(I, J + 1)], 1)[ok]
    rad = .085
    u = lambda i, j: np.stack([(np.where(i == n, math.pi, az[i % n])) * rad, el[j] * .11], 1)
    uq = np.stack([u(I, J), u(I + 1, J), u(I + 1, J + 1), u(I, J + 1)], 1)[ok]
    A.mete(P2.reshape(-1, 3), Q=Q, mat='punto', uq=uq)
    # puntadas alrededor de la abertura
    t = np.linspace(0, 2 * math.pi, 400)
    for k_ in (.0040, .0078):
        kk = 1 + k_ / .024
        ex = lambda q: np.sign(q) * np.abs(q) ** (2 / 2.6)
        xo = ex(np.cos(t)) * .066 * kk
        zo = ex(np.sin(t)) * np.where(np.sin(t) > 0, .0215, .0235) * kk - .10 * xo ** 2 / .066 + ez + .002
        yo = np.interp(xo, [-.08, 0, .08], [ey + .03, ey - .02, ey + .03])
        d2 = unit(np.stack([xo, yo, zo], 1) - c0)
        for _ in range(4):
            a3, e3 = np.arctan2(d2[:, 0], -d2[:, 1]), np.arcsin(d2[:, 2])
            r = _bil(R, a2, ge, a3, e3)
            yo = (c0 + d2 * r[:, None])[:, 1]
            d2 = unit(np.stack([xo, yo, zo], 1) - c0)
        C = c0 + d2 * (r + .0020)[:, None]
        sL = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        q = np.arange(0, sL[-1], .0030)
        f = lambda X: np.stack([np.interp(q, sL, X[:, i]) for i in range(3)], 1)
        puntadas(A, f(C), f(np.gradient(C, axis=0)), f(d2), largo=.0023)
    # ---- baja: rejilla en (az, el) con el contorno de la abertura metido a mano
    lin_az = np.radians(np.array([-180, -160, -140, -120, -102, -86, -72, -60, -48, -36, -24, -12, 0, 12, 24, 36, 48, 60, 72, 86, 102, 120, 140, 160, 180.0]))
    lin_el = np.radians(np.array([-60, -52, -44, -36, -28, -21, -14, -7.5, -1, 5.5, 12, 19, 28, 40, 54, 70, 90]))
    AZ, EL = np.meshgrid(lin_az, lin_el, indexing='ij')
    ii, jj = (AZ + math.pi) / (2 * math.pi) * n, (EL - el[0]) / (el[1] - el[0])
    f = lambda X: _bil(X, az, el, AZ, EL)
    Pb = np.stack([f(P2[..., k]) for k in range(3)], -1)
    db = f(np.clip(dist, -.05, .2))
    dd = unit(Pb - c0)
    zb = Pb[..., 2]
    Pb = Pb + dd * .0010
    F, UF = [], []
    na_, ne_ = len(lin_az) - 1, len(lin_el)
    # lleva al borde los vértices más cercanos a la abertura
    den = db < 0
    ids = {}
    for i in range(na_):
        for j in range(ne_ - 1):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(den[a, b] for a, b in q):
                continue
            if all(zb[a, b] < cu.cuello[2] + .006 - .018 * (.5 + .5 * math.cos(lin_az[a])) for a, b in q):
                continue
            f_ = [(a % na_) * ne_ + b for a, b in q]
            uv = [(lin_az[a] * rad, lin_el[b] * .11) for a, b in q]
            if j == ne_ - 2:
                f_, uv = f_[:3], uv[:3]
                f_[2] = na_ * ne_
            F.append(f_)
            UF.append(uv)
    VV = np.vstack([Pb[:-1].reshape(-1, 3), Pb[:, -1].mean(axis=0)[None]])
    B.t.append(dict(V=VV, F=F, U=UF, dens=.85))
    return A, B
