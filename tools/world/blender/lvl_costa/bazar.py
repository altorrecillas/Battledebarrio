"""Bazar de playa «La Medusa», en la esquina norte del edificio del oeste: se entra por dos bocas del soportal y otra del ala norte.

Usa los marcos y cotas de edificio_oeste.py. Todo está abierto y encendido de día y de noche. Marco del local: u = el del paño central,
v = altura sobre el suelo y w = 0 en el escaparate (negativo hacia dentro). El género impreso sale del atlas mp_bazar (signs_mp.py) y lo
demás es malla propia. La tela y los hinchables colgados no tienen colisión; mostrador, góndolas, estantes y neveras, sí.
"""
import math

import numpy as np

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import edificio_oeste as E

FO = E.FO
PI = math.pi
Y = E.Y_SOP
ALTO = 2.95
F0 = E.F_T.sub(0, Y, 0)                                   # marco del local
FNT = E.FN.sub(0, 0, -E.FONDO_S)                          # plano de tiendas del ala norte (cotas de verdad)
U0, U1 = 33.15, E.U_T1
V0, V1 = E.FONDO_S * E.T_N, 5.25                          # del ala norte
FONDO = 7.90
BOCAS = [(33.45, Y, 35.95, Y + 2.50), (39.25, Y, 41.65, Y + 2.50)]
LUNA = (36.25, Y + 0.34, 38.95, Y + 2.50)
BOCA_N = (2.35, Y, 4.75, Y + 2.50)
AZUL, AMARILLO, ROJO, BLANCO, VERDE, ROSA, NARANJA, TURQUESA = '#1c4f9c', '#f3c51f', '#d8302a', '#f1efe9', '#2f9a55', '#ee6d9c', '#ef7d22', '#22a3b5'
VIVOS = (AZUL, AMARILLO, ROJO, VERDE, ROSA, NARANJA, TURQUESA)


def _uw(p):
    return (p[0] - F0.O[0]) * F0.U[0] + (p[2] - F0.O[2]) * F0.U[2], (p[0] - F0.O[0]) * F0.W[0] + (p[2] - F0.O[2]) * F0.W[2]


def _planta():
    """Contorno del local en (u, w): escaparate, esquina, ala norte y los dos fondos."""
    c = _uw(FNT.p(V1, 0, 0))
    n = (-(E.FN.W[0] * F0.U[0] + E.FN.W[2] * F0.U[2]), -(E.FN.W[0] * F0.W[0] + E.FN.W[2] * F0.W[2]))
    k = (-FONDO - c[1]) / n[1]
    return [(U0, 0.0), (U1, 0.0), c, (c[0] + n[0] * k, -FONDO), (U0, -FONDO)]


PLANTA = _planta()
xz = lambda u, w: (F0.p(u, 0, w)[0], F0.p(u, 0, w)[2])  # noqa: E731
ZONA = [xz(*p) for p in PLANTA]


# ------------------------------------------------------------------------------------------------ herramientas
def rej(B, mat, P, C, uv=lambda j, i: (i, j), suave=True):
    K.rejilla(B, mat, P, C, uv, suave)
    B.tri_count += 2 * (len(P) - 1) * (len(P[0]) - 1)


def uvs(nom, parte=(0, 0, 1, 1)):
    a, c, d, e = K.SG.BAZAR.uv(nom, *parte)
    return lambda s, t: (a + (d - a) * s, c + (e - c) * t)


def lis(c, rug=0.5, k=1.0):
    return K.liso(c, rug, k)


def torno(B, f, perfil, n, col, mat='flat', uv=None, ex=1.0, ez=1.0, onda=None):
    """Superficie de revolución alrededor de V. perfil = [(r, y)…] de abajo a arriba por fuera. col(j, i) o color fijo."""
    P = [[f.p(ex * r * math.sin(2 * PI * i / n), y + (onda(j, i) if onda else 0.0), ez * r * math.cos(2 * PI * i / n)) for i in range(n + 1)] for j, (r, y) in enumerate(perfil)]
    C = [[col(j, i) if callable(col) else col for i in range(n + 1)] for j in range(len(perfil))]
    rej(B, mat, P, C, uv or (lambda j, i: (i, j)))


# ------------------------------------------------------------------------------------------------ hinchables
def flotador(B, f, R, r, cols, sectores=6, por=3, m=8, rug=0.24):
    """Rosco de colores a sectores, de frente a +w y con el centro en el origen."""
    for s in range(sectores):
        c = lis(cols[s % len(cols)], rug)
        P, C = [], []
        for j in range(m + 1):
            q = 2 * PI * j / m
            fila, k = [], []
            for i in range(por + 1):
                a = 2 * PI * (s + i / por) / sectores
                h = 1 - 0.05 * (i in (0, por)) * (0.6 + 0.4 * math.cos(q))
                rr = R - r * h * math.cos(q)
                fila.append(f.p(rr * math.sin(a), rr * math.cos(a), r * h * math.sin(q)))
                k.append(K.oscuro(c, 0.80 if math.cos(q) > 0.6 else 1.0))
            P.append(fila)
            C.append(k)
        rej(B, 'flat', P, C)


def flamenc(B, f, R=0.36, cuello=0.62, col='#f27aa6', rug=0.26):
    """Flamenco hinchable tumbado: el rosco descansa en v = 0."""
    g = K.sub(f, 0, R * 0.30, 0, cab=-PI / 2)
    flotador(B, g, R, R * 0.30, (col,), 6, 3, 8, rug)
    c = tuple(lis(col)[:3])
    h = cuello
    P = [(0, 0.20 * R, R * 0.92), (0, 0.42 * h + 0.05, R * 1.18), (0, 0.72 * h + 0.06, R * 1.10), (0, 0.95 * h + 0.06, R * 0.96), (0, 1.09 * h + 0.06, R * 1.04), (0, 1.11 * h + 0.05, R * 1.24), (0, 1.03 * h + 0.05, R * 1.42)]
    K.cuerpo(B, [f.p(*p) for p in P], [0.075, 0.070, 0.062, 0.058, 0.066, 0.072, 0.040], 9, c, rug, umbra=0.85)
    K.cuerpo(B, [f.p(*p) for p in ((0, 1.035 * h + 0.05, R * 1.40), (0, 0.96 * h + 0.05, R * 1.55), (0, 0.86 * h + 0.05, R * 1.60))], [0.041, 0.030, 0.0], 8, lambda t, x, y: (0.02, 0.02, 0.02) if t > 0.4 else (0.85, 0.80, 0.72), rug, umbra=0.9)
    for s in (-1, 1):
        K.cil(B, f, s * 0.052, 1.10 * h + 0.07, R * 1.20, 0.013, 0.012 * s, (0.01, 0.01, 0.01, 0.2), 8, 'u')
        K.cuerpo(B, [f.p(s * R * 0.95, R * 0.55, R * 0.45), f.p(s * R * 1.12, R * 0.70, 0.0), f.p(s * R * 1.0, R * 0.95, -R * 0.65)], [0.02, R * 0.34, 0.0], 8, tuple(x * 0.92 for x in c), rug, 0.35, 1.0, umbra=0.85)


def matalas(B, f, cols, W=0.62, H=1.66, tubos=6, rug=0.24):
    """Colchoneta colgada: el origen es el centro de arriba y mira a +w."""
    for cara in (1, -1):
        for t in range(tubos):
            c = lis(cols[t % len(cols)], rug)
            P, C = [], []
            for v in (0.0, -0.03, -0.30, -0.36, -H * 0.5, -H + 0.03, -H):
                e = 0.25 if v in (0.0, -H) else (0.62 if v in (-0.30, -0.36) else 1.0)
                P.append([f.p(cara * (-W / 2 + W * (t + s) / tubos), v, cara * (0.004 + 0.040 * e * math.sin(PI * s))) for s in (0, 0.25, 0.5, 0.75, 1)])
                C.append([K.oscuro(c, 0.78 if s in (0, 1) else 1.0) for s in range(5)])
            rej(B, 'flat', P[::-1], C[::-1])


def pilota(B, c, R, cols=(ROJO, BLANCO, AZUL, BLANCO, AMARILLO, BLANCO), giro=0.0, cab=0.5, rug=0.22):
    g = K.sub(Frame(c, F0.U, F0.V, F0.W), yaw=giro, cab=cab)
    n, nf = len(cols), 8 if R > 0.05 else 5
    for s in range(n):
        q = lis(cols[s], rug)
        P = [[g.p(R * math.cos(t) * math.sin(2 * PI * (s + i / 2) / n), R * math.sin(t), R * math.cos(t) * math.cos(2 * PI * (s + i / 2) / n)) for i in range(3)] for t in np.linspace(-PI / 2, PI / 2, nf)]
        rej(B, 'flat', P, [[q] * 3] * nf)


def dofi(B, f, L=1.15, col='#3f86c9', rug=0.24):
    """Delfín hinchable: el lomo hacia arriba y el morro hacia +u."""
    c = tuple(lis(col)[:3])
    dos = lambda t, x, y: c if y > -0.25 else (0.80, 0.84, 0.86)  # noqa: E731
    P = [(-0.50, 0.10, 0), (-0.42, 0.02, 0), (-0.25, -0.02, 0), (-0.05, 0.02, 0), (0.15, 0.04, 0), (0.30, 0.01, 0), (0.38, -0.03, 0), (0.48, -0.055, 0), (0.52, -0.06, 0)]
    K.cuerpo(B, [f.p(x * L, y * L, 0) for x, y, _ in P], [0.0, 0.045 * L, 0.095 * L, 0.130 * L, 0.125 * L, 0.095 * L, 0.050 * L, 0.030 * L, 0.0], 12, dos, rug, 1.0, 1.05, umbra=0.8)
    al = lambda a, m, z, r_: K.cuerpo(B, [f.p(*(k * L for k in q)) for q in (a, m, z)], [0.035 * L, r_ * L, 0.0], 8, c, rug, 0.35, 1.0, umbra=0.85)  # noqa: E731
    al((0.0, 0.10, 0), (-0.05, 0.18, 0), (-0.12, 0.24, 0), 0.045)
    for s in (-1, 1):
        K.cuerpo(B, [f.p(0.14 * L, -0.02 * L, s * 0.10 * L), f.p(0.08 * L, -0.08 * L, s * 0.18 * L), f.p(0.0, -0.12 * L, s * 0.25 * L)], [0.03 * L, 0.045 * L, 0.0], 8, c, rug, 1.0, 0.35, umbra=0.85)
        K.cuerpo(B, [f.p(-0.47 * L, 0.09 * L, s * 0.02 * L), f.p(-0.53 * L, 0.13 * L, s * 0.08 * L), f.p(-0.56 * L, 0.14 * L, s * 0.17 * L)], [0.03 * L, 0.050 * L, 0.0], 8, c, rug, 1.0, 0.35, umbra=0.85)
        K.cil(B, f, 0.31 * L, 0.03 * L, s * 0.088 * L, 0.012, 0.010 * s, (0.01, 0.01, 0.012, 0.2), 8, 'w')


# ------------------------------------------------------------------------------------------------ playa
def cubell(B, f, col, pala=True, clave=0, rug=0.34):
    """Cubo de playa con asa, y pala o rastrillo dentro. Marco en el suelo."""
    c = lis(col, rug)
    torno(B, f, [(0.071, 0.0), (0.098, 0.165), (0.106, 0.167), (0.105, 0.180), (0.094, 0.178), (0.0, 0.050)], 12, lambda j, i: K.oscuro(c, 0.45 if j >= 5 else (0.85 if j < 1 else 1.0)))
    a = b.azar('cub', clave).uniform(0, 3)
    B.tube('flat', [f.p(0.102 * math.cos(t) * math.cos(a), 0.165 - 0.10 * math.sin(t) * 0.8, 0.102 * math.cos(t) * math.sin(a) + 0.03 * math.sin(t)) for t in np.linspace(0, PI, 7)], 0.0045, seg=4, color=lis(BLANCO, 0.4))
    if pala:
        pal(B, K.sub(f, 0.03, 0.04, 0.0, yaw=a, cab=-0.28), VIVOS[(clave_n(clave) + 2) % 7], clave_n(clave) % 2)


def clave_n(c):
    return int(b.azar('n', c).random() * 1000)


def pal(B, f, col, rastrillo=False, L=0.30):
    """Pala o rastrillo de plástico, con la hoja abajo."""
    c = lis(col, 0.34)
    K.tubo(B, f, [(0, 0.09, 0), (0, L, 0)], 0.0085, c, 5)
    K.caja(B, f, -0.032, 0.032, L - 0.005, L + 0.014, -0.008, 0.008, c, 'frltbk')
    if rastrillo:
        K.caja(B, f, -0.055, 0.055, 0.075, 0.095, -0.008, 0.008, c, 'frltbk')
        for i in range(5):
            K.caja(B, f, -0.053 + i * 0.024, -0.043 + i * 0.024, 0.0, 0.078, -0.004, 0.004, c, 'frlkb')
    else:
        P = [[f.p(x * w, y, z + 0.012 * x * x) for x in (-1, 0, 1)] for y, w, z in ((0.0, 0.028, 0.006), (0.03, 0.050, 0.0), (0.095, 0.046, 0.0), (0.115, 0.012, 0.0))]
        rej(B, 'flat', P, [[c] * 3] * 4)
        rej(B, 'flat', [q[::-1] for q in P], [[K.oscuro(c, 0.9)] * 3] * 4)


def malla_joguines(B, f, clave=0):
    """Cubo con palas y moldes en su red, colgado: origen en el gancho."""
    r = b.azar('red', clave)
    g = K.sub(f, 0, -0.46, 0, yaw=r.uniform(-0.8, 0.8))
    c = r.sample(VIVOS, 4)
    cubell(B, g, c[0], True, ('m', clave))
    for i, q in enumerate(((0.075, 0.12, 0.085), (-0.085, 0.08, 0.075))):          # moldes de estrella y de castillo
        m = K.sub(g, *q, yaw=r.uniform(0, 3), cab=0.5)
        if i:
            torno(B, m, [(0.045, 0.0), (0.034, 0.055), (0.0, 0.056)], 6, lis(c[2], 0.34))
        else:
            P = [(0.056 * (1 if k % 2 == 0 else 0.45) * math.sin(PI * k / 5), 0.056 * (1 if k % 2 == 0 else 0.45) * math.cos(PI * k / 5)) for k in range(10)]
            B.poly('flat', [m.p(x, y, 0.012) for x, y in P[::-1]], lis(c[3], 0.34), 'vc')
    for k in range(8):                                                              # la red
        a = 2 * PI * k / 8
        K.tubo(B, f, [(0, 0, 0), (0.030 * math.sin(a), -0.10, 0.030 * math.cos(a)), (0.120 * math.sin(a + 0.25), -0.27, 0.120 * math.cos(a + 0.25)), (0.090 * math.sin(a + 0.5), -0.47, 0.090 * math.cos(a + 0.5))], 0.0014, lis(BLANCO, 0.8), 3)


def penja(B, f, nom, W, H, clave=0, parte=(0, 0, 1, 1), onda=0.012, rug=0.92, pinza=True, col=None):
    """Tela colgada por arriba (toalla, pareo): el origen es el centro del borde de arriba y mira a +w."""
    r = b.azar('tela', clave)
    p0, p1, n, m = r.uniform(0, 6), r.uniform(0, 6), 8, 7
    U = uvs(nom, parte)
    for cara in (1, -1):
        P, C = [], []
        for j in range(m + 1):
            t = j / m
            q = lambda s: onda * (0.35 + t) * (math.sin(s * 9 + p0) + 0.5 * math.sin(s * 17 + p1 + t * 2))  # noqa: E731
            ss = [i / n for i in range(n + 1)]
            ss = ss if cara > 0 else ss[::-1]
            P.append([f.p((s - 0.5) * W * (1 - 0.02 * t), -H * t + 0.004 * math.sin(s * 11 + p1) * t, q(s) + 0.002 * cara) for s in ss])
            C.append([(*(x * min(1.0, 0.86 + 7 * q(s)) for x in (col or (1, 1, 1))), rug) for s in ss])
        g = (lambda j, i, cara=cara: U((i / n) if cara > 0 else 1 - i / n, j / m))
        rej(B, 'mp_bazar', P[::-1], C[::-1], g)
    if pinza:
        for s in (-0.32, 0.32):
            K.caja(B, f, s * W - 0.006, s * W + 0.006, -0.035, 0.03, -0.008, 0.010, lis('#c9a978', 0.8), 'frltk')


def plegada(B, f, nom, W=0.36, H=0.055, D=0.26, clave=0):
    """Toalla doblada en la balda: el origen es el centro de abajo por delante."""
    r = b.azar('plega', clave)
    a = r.uniform(0.0, 0.55)
    U = uvs(nom, (0.02, a, 0.98, a + 0.42))
    e = H / 2
    perf = [(0.0, -0.012), (0.12 * H, 0.006), (e, 0.014), (0.88 * H, 0.006), (H, -0.012), (H * 1.02, -D * 0.55), (H, -D)]
    L = [0.0]
    for p, q in zip(perf, perf[1:]):
        L.append(L[-1] + math.dist(p, q))
    P = [[f.p(-W / 2 + W * s, v, w) for s in (0, 1)] for v, w in perf]
    rej(B, 'mp_bazar', P, [[(1, 1, 1, 0.92)] * 2 if j else [(0.5, 0.5, 0.5, 0.92)] * 2 for j in range(len(perf))], lambda j, i: U(i, L[j] / L[-1]))
    for s in (-1, 1):
        q = [f.p(s * W / 2, 0, -D), f.p(s * W / 2, 0, -0.012), f.p(s * W / 2, e, 0.014), f.p(s * W / 2, H, -0.012), f.p(s * W / 2, H, -D)]
        b.malla(B, 'mp_bazar', q if s < 0 else q[::-1], [(0, 1, 2, 3, 4)], [U(0, 0.2), U(0.2, 0.2), U(0.22, 0.25), U(0.2, 0.3), U(0, 0.3)], (0.72, 0.72, 0.72, 0.92), 'vc', False)


def barret(B, f, R=0.19, copa=0.085, cinta=AZUL, clave=0, vimet=False, tapado=False):
    """Sombrero de paja, con la copa hacia +v. tapado: hay otro encima en la pila y solo asoma el ala."""
    r = b.azar('barret', clave)
    p0 = r.uniform(0, 6)
    U = uvs('vimet' if vimet else 'palla', (0.03, 0.03, 0.97, 0.97))
    per = [(R, 0.0), (R * 0.75, -0.004), (copa * 1.08, 0.002), (copa * 1.04, 0.045), (copa * 0.96, 0.088), (copa * 0.62, 0.108), (0.0, 0.104)]
    d = [0.0, 0.18, 0.40, 0.55, 0.75, 0.90, 1.0]
    k = (1.0, 0.95, 0.70, 0.95, 1.0, 1.0, 0.92)
    on = lambda j, i: 0.012 * math.sin(2 * PI * i / 14 * 2 + p0) * (1.0 if j == 0 else 0.4 if j == 1 else 0.0)  # noqa: E731
    if tapado:
        torno(B, f, [(R * 0.7, -0.006), (R, -0.003), (R, 0.0), (R * 0.7, -0.001)], 14, lambda j, i: ((0.55, 0.52, 0.48, 0.9), (0.8, 0.78, 0.74, 0.9), (1, 1, 1, 0.9), (0.6, 0.58, 0.55, 0.9))[j], 'mp_bazar', lambda j, i: U(i / 14, 0.10 * j), onda=lambda j, i: on(0 if j in (1, 2) else 1, i))
        return
    torno(B, f, per, 14, lambda j, i: (k[j], k[j], k[j], 0.9), 'mp_bazar', lambda j, i: U(i / 14, d[j]), onda=on)
    torno(B, f, [(copa * 1.0, 0.0), (R * 0.75, -0.006), (R, -0.002)], 14, (0.55, 0.52, 0.48, 0.9), 'mp_bazar', lambda j, i: U(i / 14, 0.3 - 0.12 * j), onda=lambda j, i: on(2 - j, i))
    torno(B, f, [(copa * 1.105, 0.004), (copa * 1.075, 0.030)], 14, lis(cinta, 0.85))


def surf(B, f, nom, W=0.48, H=0.96, clave=0):
    """Tabla de corcho: apoyada en v = 0, mira a +w y se comba un poco."""
    U = uvs(nom, (0.02, 0.01, 0.98, 0.99))
    N = [(0.0, 0.40), (0.02, 0.46), (0.10, 0.49), (0.45, 0.50), (0.74, 0.46), (0.88, 0.36), (0.96, 0.20), (1.0, 0.02)]
    cor = lambda t: 0.05 * max(0.0, t - 0.55) ** 2 * 5  # noqa: E731
    P = [[f.p(s * w * W, t * H, 0.025 + cor(t) - (0.012 if abs(s) == 1 else 0)) for s in (-1, -0.86, 0.86, 1)] for t, w in N]
    C = [[(0.8, 0.8, 0.8, 0.45), (1, 1, 1, 0.45), (1, 1, 1, 0.45), (0.8, 0.8, 0.8, 0.45)]] * len(N)
    rej(B, 'mp_bazar', P, C, lambda j, i: U(0.5 + (-1, -0.86, 0.86, 1)[i] * N[j][1], N[j][0]))
    q = lis('#e9e7e0', 0.6)
    P = [[f.p(s * w * W, t * H, z + cor(t)) for s, z in ((-1, 0.013), (-0.9, -0.025), (0.9, -0.025), (1, 0.013))][::-1] for t, w in N]
    rej(B, 'flat', P, [[q] * 4] * len(N))


def xancletes(B, f, col, col2, pie=0.25, clave=0):
    """Un par de chanclas colgado de su percha: el origen es el gancho; suelas planas hacia +w."""
    for s in (-1, 1):
        g = K.sub(f, s * 0.047, -0.03, 0.0, lad=0.05 * s)
        N = [(0.0, 0.020), (0.02, 0.038), (0.09, 0.047), (0.17, 0.040), (0.215, 0.034), (0.245, 0.024), (0.255, 0.008)]
        P = [[g.p(x * w + 0.004 * s * math.sin(t * 9), -t, 0.012 - (0.003 if abs(x) == 1 else 0)) for x in (-1, 0, 1)] for t, w in N]
        rej(B, 'flat', P[::-1], [[lis(col, 0.75)] * 3] * 7)
        P = [[g.p(x * w + 0.004 * s * math.sin(t * 9), -t, z) for x, z in ((1, 0.010), (1, -0.006), (-1, -0.006), (-1, 0.010))] for t, w in N]
        rej(B, 'flat', P[::-1], [[lis(col2, 0.7, 0.8)] * 4] * 7)
        for a in (-1, 1):
            K.tubo(B, g, [(a * 0.036, -0.145, 0.010), (a * 0.022, -0.080, 0.036), (0.0, -0.045, 0.012)], 0.0045, lis(col2, 0.4), 4)
    K.caja(B, f, -0.045, 0.045, -0.060, 0.010, 0.016, 0.0165, lis(BLANCO, 0.5), 'fk')
    K.genero(B, 'preus', f, 0, -0.026, 0.0172, 0.07, 0.034, parte=(0, 0.5, 0.25, 1))


def pales(B, f, col, clave=0):
    """Juego de palas de playa con su pelota, colgado del mango."""
    for i, s in enumerate((-1, 1)):
        g = K.sub(f, 0.035 * s, -0.02, 0.018 * i, lad=0.10 * s)
        m = tuple(x * (0.9 + 0.2 * i) for x in (0.42, 0.24, 0.11))
        K.caja(B, g, -0.014, 0.014, -0.12, 0.0, -0.006, 0.010, lis(col, 0.7), 'frltkb')
        P = [(0.082 * math.sin(2 * PI * k / 14), -0.205 + 0.095 * math.cos(2 * PI * k / 14)) for k in range(14)]
        B.poly('flat', [g.p(x, y, 0.006) for x, y in P[::-1]], (*m, 0.45), 'vc')
        B.poly('flat', [g.p(x, y, -0.004) for x, y in P], (*(q * 0.8 for q in m), 0.45), 'vc')
        rej(B, 'flat', [[g.p(x, y, z) for x, y in P[::-1] + [P[-1]]] for z in (-0.004, 0.006)], [[(*(q * 0.7 for q in m), 0.6)] * 15] * 2)
    K.bola(B, f.p(0, -0.10, 0.045), 0.022, lis(AMARILLO, 0.5)[:3], 8) if hasattr(K, 'bola') else pilota(B, f.p(0, -0.10, 0.045), 0.022, (AMARILLO,) * 4)


def salabre(B, f, col, L=1.25):
    """Salabre: caña, aro y malla. Marco en el suelo; la malla, arriba."""
    K.tubo(B, f, [(0, 0, 0), (0.004, L * 0.55, 0), (0, L, 0)], 0.007, (0.52, 0.36, 0.13, 0.6), 5)
    A = [(0.085 * math.sin(2 * PI * k / 12), L + 0.085 - 0.085 * math.cos(2 * PI * k / 12), 0.0) for k in range(13)]
    K.tubo(B, f, A, 0.0035, lis(col, 0.4), 4)
    for k in range(0, 12, 2):
        x, y, _ = A[k]
        K.tubo(B, f, [(x, y, 0), (x * 0.6, y - 0.04, -0.10), (0, L + 0.03, -0.19)], 0.0012, lis(col, 0.7), 3)
    for t in (0.35, 0.7):
        K.tubo(B, f, [(x * (1 - 0.55 * t), (y - (L + 0.05)) * (1 - 0.55 * t) + L + 0.05 - 0.02 * t, -0.17 * t) for x, y, _ in A], 0.0012, lis(col, 0.7), 3)


def para_sol(B, f, cols, L=1.45, fino=True):
    """Sombrilla plegada: marco en la punta de abajo."""
    K.tubo(B, f, [(0, 0, 0), (0, L, 0)], 0.011, lis('#dfe0dc', 0.35), 5)
    n = 8
    per = [(0.018, 0.34), (0.052, 0.38), (0.050, 0.75), (0.036, 1.10), (0.013, L - 0.03)]
    torno(B, f, per, n, lambda j, i: K.oscuro(lis(cols[i % 2], 0.85), 0.62 if i % 2 else 1.0))
    K.cil(B, f, 0, 0.70, 0, 0.054, 0.03, lis(cols[1], 0.8), 8, tapas=(False, False))


def estora(B, f, L=0.62, r=0.048, clave=0):
    """Esterilla enrollada, de pie."""
    U = uvs('palla', (0.05, 0.05, 0.95, 0.95))
    torno(B, f, [(r, 0.0), (r, L)], 10, (1, 1, 1, 0.9), 'mp_bazar', lambda j, i: U(j * 1.0, i / 10))
    B.poly('flat', [f.p(r * math.sin(2 * PI * k / 10), L, r * math.cos(2 * PI * k / 10)) for k in range(10)], (0.36, 0.25, 0.12, 0.9), 'vc')
    for v in (0.12, L - 0.12):
        K.cil(B, f, 0, v, 0, r + 0.002, 0.012, lis(('#c23b32', '#1f5fa8', '#e2b52c')[clave_n(clave) % 3], 0.8), 10, tapas=(False, False))


def cistell(B, f, r=0.17, h=0.26, clave=0):
    """Capazo de mimbre ovalado con asas; se llena aparte."""
    U = uvs('vimet', (0.03, 0.03, 0.97, 0.97))
    torno(B, f, [(r * 0.82, 0.0), (r * 0.98, h * 0.5), (r * 1.10, h), (r * 1.04, h + 0.004), (r * 0.90, h * 0.45)], 14, lambda j, i: ((1, 1, 1, 0.9) if j < 4 else (0.35, 0.33, 0.30, 0.9)), 'mp_bazar', lambda j, i: U(i / 14, (0, 0.5, 1, 0.98, 0.4)[j]), ex=1.25)
    for s in (-1, 1):
        B.tube('flat', [f.p(0.09 * math.cos(t), h + 0.13 * math.sin(t), s * r * 1.05) for t in np.linspace(0, PI, 8)], 0.008, seg=5, color=(0.32, 0.17, 0.07, 0.6))


def samarreta(B, f, col, nom, clave=0, W=0.52):
    """Camiseta en percha, de frente a +w: el origen es el gancho."""
    r = b.azar('sam', clave)
    c = K.tela(col)
    K.tubo(B, f, [(0.0, 0.02, 0), (0.012, 0.035, 0), (0, 0.05, 0), (-0.012, 0.035, 0)], 0.002, K.ACERO, 3)
    g = r.uniform(0, 6)
    N = [(-0.055, 0.20, 0.0), (-0.085, 0.40, 0), (-0.13, 0.66, 0), (-0.25, 0.80, 0), (-0.27, 0.56, 0), (-0.45, 0.52, 0), (-0.72, 0.54, 0)]
    for cara in (1, -1):
        P, C = [], []
        for j, (v, a, _) in enumerate(N):
            ss = (-1, -0.6, -0.2, 0.2, 0.6, 1)[::cara]
            P.append([f.p(s * a * W * 0.9, v - 0.03 * abs(s) * (j < 3), cara * 0.022 * math.cos(s * PI / 2) + 0.010 * math.sin(s * 5 + g + j)) for s in ss])
            C.append([K.oscuro(c, 0.88 + 0.12 * math.sin(s * 5 + g + j)) for s in ss])
        rej(B, 'mp_lona', P[::-1], C[::-1], lambda j, i: (i * 0.09, j * 0.1))
    K.genero(B, nom, f, 0, -0.32, 0.034, 0.24, 0.24, 0.85)


def molinet(B, f, cols, r=0.11):
    """Molinillo de viento: palo y cuatro aspas dobladas."""
    K.tubo(B, f, [(0, 0, 0), (0, 0.42, 0)], 0.004, lis(BLANCO, 0.5), 4)
    for k in range(4):
        a = PI / 2 * k + 0.4
        p = lambda q, m, w: f.p(m * math.cos(q), 0.42 + m * math.sin(q), w)  # noqa: E731
        q = [p(a, 0.0, 0.012), p(a - 0.1, r, 0.012), p(a + 0.75, r * 0.72, 0.040), p(a + 0.9, r * 0.10, 0.030)]
        B.poly('flat', q, lis(cols[k % len(cols)], 0.35), 'vc')
        B.poly('flat', q[::-1], lis(cols[k % len(cols)], 0.35, 0.8), 'vc')


def crema(B, f, i, W=0.058, H=0.17):
    """Bote de crema: marco abajo por delante."""
    K.bloque(B, 'flat', f, -W / 2, W / 2, 0.0, H * 0.80, -0.034, 0.0, 0.012, lis((NARANJA, AMARILLO, AZUL, VERDE)[i % 4], 0.35), 'v', 1, tapas=False)
    K.caja(B, f, -W * 0.36, W * 0.36, H * 0.80, H, -0.030, -0.004, lis(BLANCO, 0.4), 'frlt')
    K.genero(B, 'cremes', f, 0, H * 0.40, 0.0006, W * 0.84, H * 0.74, 0.35, parte=((i % 4) / 4 + 0.01, 0.02, (i % 4 + 1) / 4 - 0.01, 0.98))


def capsa(B, f, nom, W, H, D):
    K.genero(B, nom, f, 0, H / 2, 0.0, W, H, 0.55)
    U = K.SG.BAZAR.uv(nom, 0.02, 0.02, 0.98, 0.98)
    for s in (-1, 1):
        g = Frame(f.p(s * W / 2, 0, -D / 2), tuple(-x * s for x in f.W), f.V, tuple(x * s for x in f.U))
        K.lamina(B, 'mp_bazar', g, -D / 2, D / 2, 0, H, 0, (0.86, 0.86, 0.86, 0.55), U)
    K.caja(B, f, -W / 2, W / 2, H - 0.001, H, -D, 0.0, lis('#e5e1d6', 0.6), 't')


def tassa(B, f, col, dib='#1c4f9c'):
    torno(B, f, [(0.038, 0.0), (0.040, 0.092), (0.036, 0.092), (0.0, 0.030)], 9, lambda j, i: K.oscuro(lis(col, 0.2), 0.6 if j > 2 else 1.0))
    B.tube('flat', [f.p(0.038 + 0.026 * math.sin(t), 0.048 + 0.028 * math.cos(t), 0) for t in np.linspace(0, PI, 5)], 0.005, seg=3, color=lis(col, 0.2))
    K.caja(B, f, -0.018, 0.018, 0.030, 0.064, 0.0395, 0.0402, lis(dib, 0.25), 'f')


# ------------------------------------------------------------------------------------------------ muebles
def balda(B, f, W, D, v, col='#e3e2dc'):
    """Balda de chapa con su frente portaprecios (el origen a la izquierda, w = 0 en la pared)."""
    c = lis(col, 0.42)
    K.caja(B, f, 0, W, v - 0.026, v, 0, D, c, 'tblr', trozo=0.8)
    K.caja(B, f, 0, W, v - 0.036, v + 0.004, D, D + 0.006, c, 'ftblrk', trozo=1.4)
    K.caja(B, f, 0.01, W - 0.01, v - 0.028, v - 0.004, D + 0.0065, D + 0.007, lis('#f2f1ec', 0.35), 'f', trozo=0.8)


def preus(B, f, W, D, v, r):
    u = r.uniform(0.10, 0.35)
    while u < W - 0.06:
        i, j = r.randrange(4), r.randrange(2)
        K.genero(B, 'preus', f, u, v - 0.014, D + 0.0085, 0.062, 0.032, parte=(i / 4, j / 2, (i + 1) / 4, (j + 1) / 2))
        u += r.uniform(0.32, 0.62)


def llena(B, f, W, D, v, h, tipo, r, clave):
    """Género de una balda: ancho W, fondo D, hueco h."""
    g = f.sub(0, v, D - 0.02)
    if tipo == 'tovalloles':
        n = max(1, int((W - 0.04) / 0.39))
        for i in range(n):
            nom = f'tovallola_{r.randrange(6)}'
            for k in range(min(int((h - 0.05) / 0.056), r.randint(2, 5))):
                plegada(B, K.sub(g, (i + 0.5) * W / n + r.uniform(-0.01, 0.01), 0.056 * k, r.uniform(-0.012, 0.0), yaw=r.uniform(-0.03, 0.03)), nom, 0.35, 0.056, D * 0.86, (clave, i, k))
    elif tipo == 'cubells':
        u, k = 0.13, r.randrange(7)
        while u < W - 0.10:
            k += r.choice((1, 2, 3))
            cubell(B, g.sub(u, 0, -0.13 - r.uniform(0, 0.03)), VIVOS[k % 7], r.random() < 0.6 and h > 0.36, (clave, u))
            u += r.uniform(0.215, 0.25)
    elif tipo == 'cremes':
        u = 0.05
        while u < W - 0.05:
            i, m = r.randrange(4), r.randint(3, 6)
            for k in range(m):
                if u > W - 0.05:
                    break
                crema(B, g.sub(u, 0, -r.uniform(0.0, 0.012) - (0.05 if r.random() < 0.1 else 0)), i, H=(0.17, 0.15, 0.19, 0.14)[i])
                u += 0.064
            u += r.uniform(0.0, 0.05)
    elif tipo == 'capses':
        u = 0.03
        while u < W - 0.18:
            i = r.randrange(4)
            a, c = ((0.30, 0.24), (0.26, 0.28), (0.22, 0.30), (0.28, 0.20))[i]
            c = min(c, h - 0.04)
            if u + a > W:
                break
            capsa(B, K.sub(g, u + a / 2, 0, -r.uniform(0.0, 0.03), yaw=r.uniform(-0.05, 0.05)), f'capsa_{i}', a, c, D * 0.8)
            u += a + r.uniform(0.008, 0.05)
    elif tipo == 'barrets':
        n = max(1, int(W / 0.40))
        for i in range(n):
            m = r.randint(1, 4)
            for k in range(m):
                barret(B, K.sub(g, (i + 0.5) * W / n + r.uniform(-0.012, 0.012), 0.012 + 0.030 * k, -D * 0.52, yaw=r.uniform(0, 6)), 0.175, 0.080, r.choice((AZUL, ROJO, '#2a2a2c', VERDE)), (clave, i, k), r.random() < 0.3, k < m - 1)
    elif tipo == 'pilotes':
        u = 0.12
        while u < W - 0.10:
            R = r.uniform(0.085, 0.115)
            pilota(B, g.p(u, R, -0.14), R, r.choice(((ROJO, BLANCO, AZUL, BLANCO, AMARILLO, BLANCO), (ROSA, BLANCO, TURQUESA, BLANCO), (VERDE, AMARILLO, VERDE, AMARILLO))), r.uniform(0, 6), r.uniform(-1, 1))
            u += R * 2 + r.uniform(0.01, 0.04)
    elif tipo == 'tasses':
        u = 0.07
        while u < W - 0.06:
            tassa(B, K.sub(g, u, 0, -0.05 - r.uniform(0, 0.02), yaw=r.uniform(-0.5, 0.5)), r.choice((BLANCO, '#e7d9b8', TURQUESA, BLANCO)), r.choice((AZUL, ROJO, VERDE)))
            u += r.uniform(0.105, 0.135)
    elif tipo == 'cistells':
        u = 0.24
        while u < W - 0.20:
            cistell(B, K.sub(g, u, 0, -D * 0.5, yaw=r.uniform(-0.2, 0.2)), 0.125, 0.19, (clave, u))
            u += r.uniform(0.36, 0.42)
    elif tipo == 'estores':
        u = 0.07
        while u < W - 0.05:
            estora(B, K.sub(g, u, 0, -0.08, yaw=r.uniform(0, 6)), min(0.42, h - 0.03), 0.046, (clave, u))
            u += r.uniform(0.10, 0.115)


def panell(B, f, W, v0, v1, col='#e6e2d6'):
    """Panel de lama ranurada, de los de colgar género."""
    c = lis(col, 0.5)
    K.caja(B, f, 0, W, v0, v1, 0, 0.018, c, 'ftlr', trozo=0.8)
    n = int((v1 - v0) / 0.12)
    for i in range(1, n):
        v = v0 + (v1 - v0) * i / n
        K.caja(B, f, 0.0, W, v - 0.006, v + 0.004, 0.0182, 0.0186, (0.10, 0.09, 0.08, 0.8), 'f', trozo=0.8)
        K.caja(B, f, 0.0, W, v + 0.004, v + 0.010, 0.0182, 0.024, K.oscuro(c, 0.92), 'ft', trozo=1.6)


def ganxo(B, f, u, v, L=0.18):
    K.tubo(B, f, [(u, v, 0.018), (u, v, L), (u, v + 0.018, L + 0.008)], 0.0032, K.ACERO, 4, 'steel')


def estanteria(B, f, W, D, tipos, r, clave, v0=0.12, alto=2.05):
    """Estantería mural: tipos = género de cada balda, de abajo a arriba."""
    c = lis('#e3e2dc', 0.42)
    K.caja(B, f, 0, W, 0, alto, 0, 0.012, lis('#dcdad2', 0.5), 'f', trozo=0.8)
    for u in (0.0, W - 0.03):
        K.caja(B, f, u, u + 0.03, 0, alto, 0.0, 0.05, c, 'frl', trozo=0.8)
        for i in range(len(tipos)):
            v = v0 + (alto - v0) * i / len(tipos)
            q = [f.p(u + 0.015, v - 0.10, 0.05), f.p(u + 0.015, v - 0.01, 0.05), f.p(u + 0.015, v - 0.01, D)]
            B.poly('flat', q, c, 'vc')
            B.poly('flat', q[::-1], c, 'vc')
    K.caja(B, f, 0, W, 0.0, v0 - 0.03, 0.0, D - 0.02, K.oscuro(c, 0.8), 'frl')
    h = (alto - v0) / len(tipos)
    for i, t in enumerate(tipos):
        v = v0 + h * i
        balda(B, f, W, D, v)
        preus(B, f, W, D, v, r)
        llena(B, f.sub(0.02), W - 0.04, D, v, h - 0.03, t, r, (clave, i))


def _col(B, fr, u0, u1, v0, v1, w0, w1, sup):
    B.collider_obox(fr.p((u0 + u1) / 2, v0, (w0 + w1) / 2), (u1 - u0, v1 - v0, w1 - w0), math.atan2(fr.W[0], fr.W[2]), sup)


def gondola(B, ctx, f, W, tipos_a, tipos_b, r, clave, alto=1.42, D=0.40):
    """Góndola central: dos caras de baldas y las cabeceras. El origen, en el centro del suelo."""
    c = lis('#e3e2dc', 0.42)
    K.caja(B, f, -W / 2, W / 2, 0.0, alto, -0.012, 0.012, lis('#dcdad2', 0.5), 'fkrlt', trozo=0.8)
    K.caja(B, f, -W / 2, W / 2, 0.0, 0.10, -D + 0.02, D - 0.02, K.oscuro(c, 0.8), 'fkrl')
    for s, tipos in ((1, tipos_a), (-1, tipos_b)):
        g = Frame(f.p(-s * W / 2, 0, 0), tuple(x * s for x in f.U), f.V, tuple(x * s for x in f.W))
        h = (alto - 0.13) / len(tipos)
        for i, t in enumerate(tipos):
            v = 0.13 + h * i
            balda(B, g, W, D, v)
            preus(B, g, W, D, v, r)
            llena(B, g.sub(0.02), W - 0.04, D, v, h - 0.03 if i < len(tipos) - 1 else 0.40, t, r, (clave, s, i))
    for u in (-W / 2, W / 2 - 0.03):
        K.caja(B, f, u, u + 0.03, 0, alto + 0.03, -0.03, 0.03, c, 'frlkt', trozo=0.8)
    _col(B, f, -W / 2, W / 2, 0, alto, -D, D, 'metal')


def nevera(B, f, e, n):
    """Armario de refrescos: de cara a +w, el origen es el centro del suelo por detrás. e: brillo del rótulo."""
    bl = lis('#e9ebea', 0.32)
    K.caja(B, f, -0.33, 0.33, 0.0, 2.0, 0.0, 0.62, bl, 'lrt', trozo=0.7)
    K.caja(B, f, -0.33, 0.33, 1.785, 2.0, 0.615, 0.62, bl, 'f')
    bi = lis('#dfe3e4', 0.4)                                                         # por dentro: costados, techo y solera
    K.caja(B, f, -0.302, -0.300, 0.16, 1.785, 0.05, 0.62, bi, 'r', trozo=0.6)
    K.caja(B, f, 0.300, 0.302, 0.16, 1.785, 0.05, 0.62, bi, 'l', trozo=0.6)
    K.caja(B, f, -0.30, 0.30, 1.783, 1.785, 0.05, 0.62, bi, 'b')
    K.caja(B, f, -0.30, 0.30, 0.158, 0.16, 0.05, 0.62, bi, 't')
    K.caja(B, f, -0.335, 0.335, 0.0, 0.14, 0.05, 0.625, lis('#2a2b2d', 0.5), 'frl')
    K.rotulo(B, 'nevera_capcal', f, 0, 1.885, 0.6215, 0.63, 0.19, e, dorso=False)
    K.caja(B, f, -0.30, 0.30, 0.18, 1.76, 0.05, 0.06, (0.90, 0.97, 1.0, 0.05 if n else 0.018), 'f', 'emit', trozo=0.6)
    K.cerco(B, f, -0.325, 0.325, 0.16, 1.785, 0.62, 0.655, 0.045, K.pint('#23262a'), junta=False)
    K.vidrio(B, f, -0.28, 0.28, 0.205, 1.74, 0.640, 0.12)
    K.tubo(B, f, [(0.265, 0.78, 0.655), (0.265, 0.78, 0.69), (0.265, 1.22, 0.69), (0.265, 1.22, 0.655)], 0.010, K.ACERO, 6, 'steel')
    r = b.azar('nev')
    for k, v in enumerate((0.20, 0.51, 0.82, 1.13, 1.44)):
        K.caja(B, f, -0.29, 0.29, v - 0.010, v, 0.06, 0.55, lis('#cdd0d1', 0.35), 'ft')
        lata = k in (1, 3)
        for i in range(8 if lata else 7):
            u = -0.25 + 0.5 * i / (7 if lata else 6)
            j = (i // 2 + k * 3) % 8
            H, R = (0.122, 0.032) if lata else (0.235, 0.034)
            if r.random() < 0.08:
                continue
            q = f.sub(u, v, 0.50)
            if lata:
                U = uvs('llaunes', (j / 8 + 0.005, 0, (j + 1) / 8 - 0.005, 1))
                torno(B, q, [(R * 0.86, 0.0), (R, 0.012), (R, H - 0.012), (R * 0.84, H), (0.0, H - 0.004)], 9, lambda a, i_: (1, 1, 1, 0.25), 'mp_bazar', lambda a, i_: U((i_ * 2 / 9 + 0.0) % 1.0001 if i_ < 9 else 1.0, (0.0, 0.05, 0.95, 1.0, 1.0)[a]))
            else:
                U = uvs('ampolles', (j / 8 + 0.005, 0, (j + 1) / 8 - 0.005, 1))
                tin = lis(('#bfe4f2', '#9fd3ee', '#f0932c', '#f2c6b8', '#e8dc5a', '#ef8f97', '#3c62a8', '#f0a04a')[j], 0.12)
                torno(B, q, [(R * 0.9, 0.0), (R, 0.02), (R, 0.075), (R, 0.15), (R * 0.9, 0.175), (0.013, 0.205), (0.013, 0.215)], 8, tin)
                torno(B, q, [(R + 0.0006, 0.075), (R + 0.0006, 0.15)], 8, (1, 1, 1, 0.3), 'mp_bazar', lambda a, i_: U(i_ / 8, a))
                K.cil(B, q, 0, 0.212, 0, 0.015, 0.018, lis((AZUL, BLANCO, NARANJA, ROJO)[j % 4], 0.4), 8)
    _col(B, f, -0.33, 0.33, 0, 2.0, 0.0, 0.66, 'metal')


def congelador(B, f, e, n):
    """Arcón de helados con las tapas de vidrio correderas. El origen es el centro del suelo por detrás; el frente mira a +w."""
    W, D, H = 1.30, 0.66, 0.90
    bl = lis('#eceeed', 0.30)
    K.bloque(B, 'flat', f, -W / 2, W / 2, 0.06, H - 0.03, 0.0, D, 0.035, bl, 'v', 3, tapas=False)
    K.caja(B, f, -W / 2 + 0.03, W / 2 - 0.03, 0.0, 0.07, 0.03, D - 0.03, lis('#26272a', 0.6), 'frlk')
    K.rotulo(B, 'congelador', f, 0, 0.46, D + 0.0015, 1.18, 0.57, e * 0.25, dorso=False, trozo=0.4)
    for i in range(7):
        K.caja(B, f, -W / 2 - 0.001, -W / 2, 0.12 + i * 0.025, 0.13 + i * 0.025, 0.18, D - 0.18, (0.03, 0.03, 0.03, 0.8), 'l')
    for q in ((-W / 2, W / 2, 0.0, 0.055), (-W / 2, W / 2, D - 0.055, D), (-W / 2, -W / 2 + 0.055, 0.055, D - 0.055), (W / 2 - 0.055, W / 2, 0.055, D - 0.055)):
        K.caja(B, f, q[0], q[1], H - 0.045, H, q[2], q[3], lis('#c9cdce', 0.35), 'frlktb')
    fd = lis('#dfe6e8', 0.5)                                                         # cuba, escarcha y separadores
    u0, u1, w0, w1, vb = -W / 2 + 0.055, W / 2 - 0.055, 0.055, D - 0.055, 0.52
    B.poly('flat', [f.p(u0, vb, w1), f.p(u1, vb, w1), f.p(u1, vb, w0), f.p(u0, vb, w0)], fd, 'vc')
    g = Frame(f.p(0, 0, 0), tuple(-x for x in f.U), f.V, tuple(-x for x in f.W))
    K.caja(B, g, -u1, -u0, vb, H - 0.04, -w1 - 0.002, -w1, fd, 'f', trozo=0.6)
    K.caja(B, f, u0, u1, vb, H - 0.04, w0 - 0.002, w0, fd, 'f', trozo=0.6)
    K.caja(B, f, u1, u1 + 0.002, vb, H - 0.04, w0, w1, fd, 'l')
    K.caja(B, f, u0 - 0.002, u0, vb, H - 0.04, w0, w1, fd, 'r')
    for i in range(1, 6):
        K.caja(B, f, u0 + (u1 - u0) * i / 6 - 0.002, u0 + (u1 - u0) * i / 6 + 0.002, vb, H - 0.10, w0, w1, K.GALVA, 'rlt', 'steel')
    r = b.azar('gelats')
    a = (u1 - u0) / 6
    for i in range(6):                                                               # helados de canto, cada casilla de lo suyo
        for k in range(r.randint(4, 6)):
            q = K.sub(f, u0 + a * (i + 0.5) + r.uniform(-0.006, 0.006), vb + 0.06 + r.uniform(0, 0.05), w1 - 0.06 - k * 0.085, cab=-1.05 + r.uniform(-0.15, 0.15), lad=r.uniform(-0.12, 0.12))
            K.genero(B, 'gelats_paper', q, 0, 0, 0.0, 0.094, 0.185, 0.25, parte=(i / 6, 0, (i + 1) / 6, 1))
    for i, (a0, a1, v) in enumerate(((u0, 0.03, H - 0.012), (-0.03, u1, H + 0.004))):
        q = [f.p(a0, v, w1), f.p(a1, v, w1), f.p(a1, v, w0), f.p(a0, v, w0)]
        B.quad_uv('shopglass', q, [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.14), 'vc')
        K.caja(B, f, (a0 + a1) / 2 - 0.07, (a0 + a1) / 2 + 0.07, v, v + 0.014, w1 - 0.05, w1 - 0.02, lis('#2d3f66', 0.4), 'frltk')
    _col(B, f, -W / 2, W / 2, 0, H, 0, D, 'metal')


def postals(B, f, e):
    """Expositor giratorio de postales: cuatro caras con repisas de alambre; el origen, en el suelo."""
    K.cil(B, f, 0, 0, 0, 0.23, 0.02, lis('#2b2c2e', 0.5), 18)
    K.tubo(B, f, [(0, 0.02, 0), (0, 1.72, 0)], 0.014, K.ACERO, 8, 'steel')
    U = K.SG.BAZAR
    for k in range(4):
        g = K.sub(f, 0, 0, 0, yaw=PI / 2 * k)
        K.caja(B, g, -0.17, 0.17, 0.52, 1.62, 0.118, 0.120, lis('#cfd1d0', 0.5), 'f', trozo=0.6)
        for i in range(6):
            v = 0.55 + i * 0.178
            for j in range(2):
                c, l_ = (j + k * 2 + i) % 4, (i + k) % 4
                q = K.sub(g, -0.082 + j * 0.164, v, 0.150, cab=-0.16)
                for m in range(2):                                                    # el taco de postales iguales
                    K.lamina(B, 'mp_bazar', q, -0.077, 0.077, 0.0 + 0.006 * m, 0.108 + 0.006 * m, -0.010 * m, (1, 1, 1, 0.35), U.uv('postals', c / 4 + 0.004, l_ / 4 + 0.006, (c + 1) / 4 - 0.004, (l_ + 1) / 4 - 0.006))
            for z in (0.165, 0.125):
                K.tubo(B, g, [(-0.17, v + (0.03 if z > 0.15 else 0.0), z), (0.17, v + (0.03 if z > 0.15 else 0.0), z)], 0.0018, K.ACERO, 3, 'steel')
    for s in (1, -1):
        g = f if s > 0 else K.sub(f, yaw=PI)
        K.lamina(B, 'mp_rotulos', g, -0.17, 0.17, 1.68, 1.86, 0.004, (1, 1, 1, 0.0), K.SG.ROTULOS.uv('platja_avis', 0, 0.5, 1, 1))


def ulleres(B, f, r):
    """Expositor de gafas de sol: dos caras, con el espejito y su cartel."""
    K.cil(B, f, 0, 0, 0, 0.21, 0.022, lis(BLANCO, 0.4), 16)
    K.tubo(B, f, [(0, 0.02, 0), (0, 0.62, 0)], 0.018, K.ACERO, 8, 'steel')
    for s in (0, 1):
        g = K.sub(f, 0, 0.60, 0, yaw=PI * s)
        K.caja(B, g, -0.21, 0.21, 0.0, 0.92, 0.0, 0.045, lis('#f0efe9', 0.35), 'frlt', trozo=0.6)
        K.genero(B, 'ulleres', g, 0, 1.06, 0.022, 0.42, 0.28, 0.4, parte=(0, 0.45, 1, 1))
        for i in range(6):
            for j in range(2):
                if r.random() < 0.10:
                    continue
                q = K.sub(g, -0.10 + j * 0.20, 0.075 + i * 0.145, 0.062, lad=r.uniform(-0.04, 0.04), cab=-0.12)
                m = lis(r.choice(('#18181a', '#5a2f1a', ROJO, AZUL, ROSA, BLANCO, VERDE)), 0.25)
                le = (*r.choice(((0.012, 0.012, 0.015), (0.05, 0.022, 0.008), (0.012, 0.03, 0.05))), 0.06)
                for x in (-1, 1):
                    P = [(x * 0.034 + 0.028 * math.sin(2 * PI * h / 8 + PI / 8), 0.021 * math.cos(2 * PI * h / 8 + PI / 8)) for h in range(8)]
                    B.poly('flat', [q.p(a, c, 0.012) for a, c in P[::-1]], m, 'vc')
                    B.poly('flat', [q.p(x * 0.034 + (a - x * 0.034) * 0.82, c * 0.82, 0.0125) for a, c in P[::-1]], le, 'vc')
                    K.caja(B, q, x * 0.062 - 0.003, x * 0.062 + 0.003, 0.002, 0.012, -0.055, 0.012, m, 'frltb')
                K.caja(B, q, -0.008, 0.008, 0.003, 0.010, 0.005, 0.013, m, 'ftb')


def mostrador(B, ctx, n):
    """Mostrador en ángulo con su caja, y lo que hay encima y detrás."""
    a0, a1, w0, w1 = 33.16, 35.60, -6.28, -5.62
    fr = lis('#1f6fb0', 0.45)
    K.caja(B, F0, a0, a1, 0.08, 0.94, w0, w1, fr, 'fr', trozo=0.8)
    K.caja(B, F0, a0, a1, 0.0, 0.08, w0 + 0.02, w1 - 0.04, lis('#2a2b2d', 0.6), 'fr')
    for i in range(4):                                                                # tapajuntas y zócalo
        u = a0 + (a1 - a0) * i / 3
        K.caja(B, F0, max(a0, u - 0.012), min(a1, u + 0.012), 0.08, 0.94, w1, w1 + 0.004, lis('#d9dbdb', 0.35), 'frl')
    K.bloque(B, 'flat', F0, a0, a1 + 0.03, 0.94, 0.98, w0 - 0.02, w1 + 0.04, 0.012, lis('#ddd2bc', 0.32), 'u', 2, trozo=0.7)
    k = Frame(F0.p(0, 0, w0), tuple(-x for x in F0.U), F0.V, tuple(-x for x in F0.W))
    K.caja(B, k, -a1, -a0, 0.0, 0.94, -0.001, 0.0, lis('#c9c6bc', 0.6), 'f', trozo=0.8)
    f = F0.sub(0, 0.98, 0)
    # caja: pantalla táctil, cajón y datáfono
    q = K.sub(f, 34.35, 0, -6.0, yaw=PI + 0.12)
    K.bloque(B, 'flat', q, -0.20, 0.20, 0.0, 0.10, -0.20, 0.20, 0.008, lis('#26272a', 0.45), 'u', 1)
    K.caja(B, q, -0.03, 0.03, 0.10, 0.22, -0.02, 0.02, lis('#26272a', 0.45), 'frlk')
    p = K.sub(q, 0, 0.20, 0.03, cab=-0.35)
    K.bloque(B, 'flat', p, -0.17, 0.17, 0.0, 0.24, -0.022, 0.0, 0.008, lis('#1c1d1f', 0.35), 'u', 1)
    K.rotulo(B, 'pantalla_a', p, 0, 0.12, 0.001, 0.30, 0.20, 0.12 if n else 0.02, dorso=False, trozo=0)
    p = K.sub(f, 34.72, 0, -5.80, yaw=0.3)
    K.bloque(B, 'flat', p, -0.035, 0.035, 0.0, 0.035, -0.08, 0.08, 0.008, lis('#2e3135', 0.4), 'w', 1)
    K.caja(B, p, -0.026, 0.026, 0.035, 0.036, -0.07, -0.02, lis('#9fc7b2', 0.2), 't')
    # expositor de pulseras, bote de propinas, calendario, bolígrafo
    q = K.sub(f, 33.62, 0, -5.80, yaw=0.12)
    K.caja(B, q, -0.16, 0.16, 0.0, 0.02, -0.08, 0.08, lis(BLANCO, 0.4), 'frltk')
    p = K.sub(q, 0, 0.02, 0.02, cab=-0.22)
    K.caja(B, p, -0.15, 0.15, 0.0, 0.42, -0.012, 0.0, lis('#e8e4d8', 0.5), 'rltk')
    K.genero(B, 'polseres', p, 0, 0.21, 0.001, 0.30, 0.42, 0.7)
    for i in range(9):
        K.cil(B, p, -0.10 + (i % 3) * 0.10, 0.07 + (i // 3) * 0.11, 0.004, 0.028, 0.010, lis(VIVOS[i % 7], 0.6), 9, 'w', tapas=(False, False))
    torno(B, f.sub(35.15, 0, -5.86), [(0.045, 0.0), (0.048, 0.10), (0.040, 0.115), (0.036, 0.115), (0.036, 0.02), (0.0, 0.02)], 12, lis('#a9c7cf', 0.08))
    for i in range(5):
        K.cil(B, f, 35.15 + 0.018 * math.cos(i * 2.2), 0.022 + 0.004 * i, -5.86 + 0.018 * math.sin(i * 2.2), 0.012, 0.003, (0.62, 0.45, 0.20, 0.3), 8, 'v', 'steel')
    r = b.azar('taulell')
    for i in range(3):                                                                # piruletas y bolsas junto a la caja
        capsa(B, K.sub(f, 35.36, 0.0 + 0.0 * i, -5.68 - 0.17 * i, yaw=0.08), f'capsa_{(i + 1) % 4}', 0.17, 0.10, 0.13)
        for j in range(6):
            u, w = 35.30 + 0.028 * j, -5.73 - 0.17 * i - r.uniform(0, 0.05)
            K.tubo(B, f, [(u, 0.05, w), (u + r.uniform(-0.01, 0.01), 0.16, w)], 0.002, lis(BLANCO, 0.6), 3)
            pilota(B, f.p(u, 0.172, w), 0.014, (r.choice(VIVOS),) * 3, 0, 0)
    # frente: carteles y cestas de oferta
    K.rotulo(B, 'oferta_1', F0, 33.75, 0.62, w1 + 0.006, dorso=False)
    K.rotulo(B, 'oferta_4', F0, 35.05, 0.58, w1 + 0.006, dorso=False)
    _col(B, F0, a0, a1, 0, 0.98, w0, w1, 'wood')
    # detrás: taburete, estante de tabaco no: cremas y gafas; puerta del almacén
    g = F0.sub(U0 + 0.05, 0, -FONDO)
    K.puerta_chapa(B, F0.sub(35.02, 0, -FONDO + 0.02), 0.82, 2.05, '#c9c6bb', 'magatzem')
    for i, t in enumerate(('capses', 'cremes', 'cremes', 'tasses')):
        v = 0.55 + 0.40 * i
        balda(B, g, 1.72, 0.26, v)
        preus(B, g, 1.72, 0.26, v, r)
        llena(B, g.sub(0.02), 1.68, 0.26, v, 0.36, t, r, ('dar', i))
    K.caja(B, g, 0, 1.72, 0.50, 2.15, 0.0, 0.012, lis('#dcdad2', 0.5), 'f', trozo=0.8)
    q = F0.sub(34.2, 0, -6.85)
    K.cil(B, q, 0, 0.60, 0, 0.17, 0.06, lis('#7d2a2c', 0.7), 14)
    for i in range(4):
        a = PI / 4 + PI / 2 * i
        K.tubo(B, q, [(0.10 * math.cos(a), 0.60, 0.10 * math.sin(a)), (0.17 * math.cos(a), 0.0, 0.17 * math.sin(a))], 0.011, K.ACERO, 5, 'steel')


# ------------------------------------------------------------------------------------------------ el local
def _caja(B, ctx):
    p = [xz(*q) for q in PLANTA]
    uv = lambda x, z: (E.uw(x, z)[0], E.uw(x, z)[1] + E.FONDO_S)  # noqa: E731
    b.tapa(B, 'mp_terrazo', [p], Y, b.rgba((0.95, 0.94, 0.92)), uv=uv)
    b.tapa(B, 'plaster', [p], Y + ALTO, K.yeso('#e2dfd5'), abajo=True, uv=uv)
    cx, cz = sum(q[0] for q in p) / 5, sum(q[1] for q in p) / 5
    muros = {}
    for i, (a, c) in enumerate(((p[2], p[3]), (p[3], p[4]), (p[4], p[0]))):
        fr, W = b.marco(a, c, Y)
        if (cx - fr.O[0]) * fr.W[0] + (cz - fr.O[2]) * fr.W[2] < 0:
            fr, W = b.marco(c, a, Y)
        b.muro(B, 'plaster', fr, W, 0.0, ALTO, [], K.yeso(('#dfe6e3', '#e6e1d4', '#e6e1d4')[i]), 'lm', 'plaster')
        K.barra(B, 'mp_terrazo', fr, 'u', 0, W, [(0.0, -0.005), (0.0, 0.012), (0.076, 0.012), (0.08, 0.008), (0.08, -0.005)], b.rgba((0.78, 0.76, 0.74)), False, False, 1.4)
        muros[i] = (fr, W)
    # frente: cara de fuera, derrames y cara de dentro
    for fr, u0, u1, hs in ((E.F_T, 33.0, U1, [BOCAS[0], LUNA, BOCAS[1]]), (FNT, V0, 5.4, [BOCA_N])):
        E._muro_t(B, u0, u1, hs, '#e8dfca', fr=fr)
        fi = Frame(fr.p(u1, 0, -0.14), tuple(-x for x in fr.U), fr.V, tuple(-x for x in fr.W))
        b.muro(B, 'plaster', fi, u1 - u0, Y, Y + ALTO, [(u1 - d, c, u1 - a, e) for a, c, d, e in hs], K.yeso('#e6e1d4'), 'lm', None)
        x = [u0] + [q for h in hs for q in (h[0], h[2])] + [u1]
        ang = math.atan2(fr.W[0], fr.W[2])
        for a, c in zip(x[::2], x[1::2]):
            B.collider_obox(fr.p((a + c) / 2, Y - 0.05, -0.07), (c - a, 3.15, 0.14), ang, 'plaster')
        for h in hs:
            B.collider_obox(fr.p((h[0] + h[2]) / 2, h[3], -0.07), (h[2] - h[0], E.Y_TECHO - h[3], 0.14), ang, 'plaster')
    a, c, d, e = LUNA
    E.luna(B, E.F_T, a, d, c, e, '#8f9498', 2, 0.3)
    K.caja(B, E.F_T, a - 0.05, d + 0.05, c - 0.035, c, -0.16, 0.045, b.rgba((0.95, 0.92, 0.88)), 'frltb', 'mp_terrazo')
    B.collider_obox(E.F_T.p((a + d) / 2, Y, -0.07), (d - a, c - Y, 0.14), math.atan2(E.FR.W[0], E.FR.W[2]), 'plaster')
    B.collider_obox(E.F_T.p((a + d) / 2, c, -0.07), (d - a, e - c, 0.04), math.atan2(E.FR.W[0], E.FR.W[2]), 'glass')
    for (a, _, d, _), fr in ((BOCAS[0], E.F_T), (BOCAS[1], E.F_T), (BOCA_N, FNT)):     # persianas subidas: guías y zócalo asomando
        K.persiana_enrollable(B, fr.sub(a, Y, -0.075), d - a, 2.50, 0.035, 'lamas', '#8f9396', clave=('baz', a), tirador=True)
        K.caja(B, fr, a + 0.01, d - 0.01, Y + 2.40, Y + 2.50, -0.092, -0.088, K.pint('#8f9396', 0.7), 'kb', 'mp_metal_pintado')
        K.caja(B, fr, a, d, Y + 0.0005, Y + 0.006, -0.13, -0.02, (0.40, 0.41, 0.42, 0.4), 'ftk', 'steel')
    return muros


def _rotulos(B, ctx, n):
    e = 0.62 if n else E.SONDEO                                                      # con look.luz.emision = 0,3; más arriba el amarillo se queda pálido
    v = Y + 2.795
    for u, w_ in ((34.08, 2.04), (41.16, 2.04)):
        K.cajon_rotulo(B, 'llum_groga', E.F_T, u, v, 0.15, e, '#c9a51c', w_, 0.56)
    K.cajon_rotulo(B, 'medusa', E.F_T, 37.62, v, 0.17, e, '#c9a51c', 4.98, 0.60)
    K.cajon_rotulo(B, 'medusa_b', FNT, 3.55, v, 0.15, e, '#c9a51c', 3.40, 0.48)
    f = E.F_T.sub(39.10, Y + 2.62, 1.55)                                              # banderola de doble cara colgada del techo del soportal
    g = Frame(f.O, f.W, f.V, tuple(-x for x in f.U))
    K.bloque(B, 'flat', g, -0.33, 0.33, -0.31, 0.31, -0.06, 0.06, 0.02, lis('#c9a51c', 0.4), 'w', 2, tapas=False)
    for s in (1, -1):
        q = Frame(g.O, tuple(x * s for x in g.U), g.V, tuple(x * s for x in g.W))
        K.rotulo(B, 'medusa_canto', q, 0, 0, 0.061, 0.66, 0.62, e * 0.40, dorso=False)
    for u in (-0.2, 0.2):
        K.tubo(B, g, [(u, 0.31, 0), (u, 0.49, 0)], 0.008, K.ACERO, 5)
    if FO and n:
        am = (1.0, 0.80, 0.22)
        FO.rotulo(ctx, E.F_T.p(37.6, v, 0.19), E.FR.W, 9.0, 0.58, am, luminancia=170.0)
        FO.rotulo(ctx, FNT.p(3.55, v, 0.17), E.FN.W, 3.4, 0.46, am, luminancia=150.0)


def _luces(B, ctx, n):
    """Fluorescentes: de noche, los de verdad; de día se dan fuertes a propósito, o el local saldría negro junto a la plaza al sol."""
    T = [(34.7, -1.9), (37.6, -1.9), (40.6, -1.9), (34.7, -4.6), (37.6, -4.6), (40.4, -4.0), (34.4, -7.0)]
    for i, (u, w) in enumerate(T):
        K.tubo_techo(B, F0.sub(u, ALTO, w), 1.50, 1.0 if n else 0.35, (0.86, 0.95, 1.0), 2, i % 2 == 1)
        p = F0.p(u, ALTO - 0.13, w)
        if n and FO:
            FO.tubo(ctx, p, F0.U, 1.5, 1900, 4800, brillo=i < 3)
        else:
            ctx.luz(*p, color=(1.0, 0.97, 0.90), intensidad=0.42, radio=9.0, solo_noche=False, forma='tubo', eje=[round(x, 4) for x in F0.U], largo=1.5, n='bazar_dia')
    for u in (34.7, 40.45):                                                            # y dos en el soportal, para el género de fuera
        K.tubo_techo(B, E.F_T.sub(u, E.Y_TECHO, 1.05), 1.24, 1.0 if n else 0.0, (0.86, 0.95, 1.0), 1)
        if n and FO:
            FO.tubo(ctx, E.F_T.p(u, E.Y_TECHO - 0.12, 1.05), F0.U, 1.2, 1900, 5200, brillo=False)
    if n and FO:                                                                       # el charco de luz que sale por las bocas
        FO.escaparate(ctx, E.F_T.p(34.7, Y + 1.3, 0.0), E.FR.W, 2.4, 2.4, 5200, 60.0)
        FO.escaparate(ctx, E.F_T.p(40.4, Y + 1.3, 0.0), E.FR.W, 2.3, 2.4, 5200, 60.0)
        FO.escaparate(ctx, FNT.p(3.55, Y + 1.3, 0.0), E.FN.W, 2.3, 2.4, 5200, 60.0)


def _dentro(B, ctx, muros, n):
    r = b.azar('bazar')
    e = 1.0 if n else 0.25
    # pared larga: tres estanterías y el panel de camisetas
    fr, W = muros[0]
    x0 = 0.12 if math.dist((fr.O[0], fr.O[2]), ZONA[2]) < math.dist((fr.O[0], fr.O[2]), ZONA[3]) else W - 0.12
    dentro = 1 if x0 < W / 2 else -1
    pos = lambda a, L: x0 + a if dentro > 0 else x0 - a - L  # noqa: E731
    for i, tipos in enumerate((('cistells', 'tovalloles', 'tovalloles', 'barrets', 'capses'), ('capses', 'cubells', 'pilotes', 'tasses', 'barrets'), ('capses', 'tovalloles', 'cremes', 'tasses', 'capses'))):
        estanteria(B, fr.sub(pos(2.12 * i, 2.08)), 2.08, 0.38, tipos, r, ('mur', i))
    _col(B, fr, min(pos(0, 0), pos(6.36, 0)), max(pos(0, 0), pos(6.36, 0)), 0, 2.05, 0, 0.40, 'metal')
    f = fr.sub(pos(6.45, 2.1), 0, 0)
    panell(B, f, 2.1, 0.30, 2.30)
    for i in range(4):
        ganxo(B, f, 0.32 + i * 0.50, 2.02, 0.10)
        samarreta(B, f.sub(0.32 + i * 0.50, 1.96, 0.095), (BLANCO, '#1c3a6e', AMARILLO, '#e6e1d4')[i], f'samarreta_{(0, 3, 2, 1)[i]}', ('s', i), 0.50)
    for i in range(6):
        ganxo(B, f, 0.20 + i * 0.34, 1.10, 0.14)
        if i % 3 == 2:
            pales(B, f.sub(0.20 + i * 0.34, 1.08, 0.12), VIVOS[i], i)
        else:
            xancletes(B, f.sub(0.20 + i * 0.34, 1.10, 0.11), VIVOS[i], VIVOS[(i + 3) % 7], clave=i)
    for i in range(5):
        for k in range(2):
            K.genero(B, 'bosses', K.sub(f, 0.24 + i * 0.40, 0.62, 0.085 - 0.03 * k, cab=0.06), 0, 0, 0, 0.18, 0.30, 0.18, parte=(i / 5, 0, (i + 1) / 5, 1))
        ganxo(B, f, 0.24 + i * 0.40, 0.76, 0.10)
    # góndolas
    gondola(B, ctx, F0.sub(38.15, 0, -2.45), 2.5, ('cubells', 'capses', 'pilotes'), ('tovalloles', 'tovalloles', 'cistells'), r, 'g1')
    gondola(B, ctx, F0.sub(37.0, 0, -4.62), 2.2, ('capses', 'cremes', 'barrets'), ('estores', 'capses', 'cubells'), r, 'g2')
    for s, w in ((0, -2.45), (1, -4.62)):                                             # cabeceras con cartel
        for x, k in ((1.27, 1), (-1.27, -1)):
            if s == 1:
                x = x * 1.12 / 1.27
            u = (38.15, 37.0)[s] + x
            g = Frame(F0.p(u, 0, w), tuple(-y * k for y in F0.W), F0.V, tuple(y * k for y in F0.U))
            K.rotulo(B, f'oferta_{(s * 2 + (k > 0)) % 6}', g, 0, 1.20, 0.035, 0.28, 0.20)
            for i in range(3):
                ganxo(B, g, -0.22 + 0.22 * i, 0.95, 0.10)
                xancletes(B, g.sub(-0.22 + 0.22 * i, 0.95, 0.075), VIVOS[(i + s * 2) % 7], VIVOS[(i + 4) % 7], clave=(s, k, i))
    # pared del sur: tablas, hinchables, nevera, imanes
    fr, W = muros[2]
    d0 = W if math.dist((fr.O[0], fr.O[2]), ZONA[4]) < 0.6 else 0.0                    # u de la esquina del escaparate
    en = lambda a: d0 - a if d0 else a  # noqa: E731
    for i in range(3):
        surf(B, K.sub(fr, en(0.55 + 0.47 * i), 0.02, 0.20 - 0.02 * i, cab=0.17), f'surf_{i}', 0.46, 0.94 + 0.06 * (i % 2), i)
    f = fr.sub(en(1.0) - 0.9, 0, 0)
    panell(B, f, 1.8, 1.18, 2.42)
    flotador(B, f.sub(0.36, 1.95, 0.10), 0.26, 0.082, (ROJO, BLANCO), 8, 2, 8)
    flotador(B, f.sub(0.98, 2.02, 0.10), 0.22, 0.072, (TURQUESA, BLANCO), 6, 3, 8)
    flotador(B, f.sub(1.48, 1.90, 0.10), 0.24, 0.078, (AMARILLO, NARANJA), 6, 3, 8)
    for i in range(4):
        ganxo(B, f, 0.25 + i * 0.44, 1.52, 0.12)
        K.genero(B, f'cartela_{i}', f, 0.25 + i * 0.44, 1.41, 0.10, 0.19, 0.25, 0.4)
        K.genero(B, f'cartela_{i}', f, 0.25 + i * 0.44, 1.41, 0.07, 0.19, 0.25, 0.4)
    q = fr.sub(en(2.75), 0, 0.02)
    nevera(B, q, e * (1.0 if n else 0.1), n)
    for u in (-0.27, 0.27):                                                         # los tubos de los montantes, por dentro de la puerta
        p = q.p(u, 0.97, 0.590)
        if n and FO:
            FO.tubo(ctx, p, q.V, 1.45, 420, 6000, brillo=False)
        else:
            ctx.luz(*p, color=(0.92, 0.97, 1.0), intensidad=0.05, radio=1.5, solo_noche=False, forma='tubo', eje=[round(x, 4) for x in q.V], largo=1.45, n='nevera')
    f = fr.sub(en(4.3) - 0.75, 0, 0)
    K.caja(B, f, 0.10, 0.74, 0.95, 1.80, 0.0, 0.03, lis('#d8dbde', 0.4), 'frltb')
    K.genero(B, 'imants', f, 0.42, 1.375, 0.031, 0.62, 0.82, 0.35)
    r2 = b.azar('imants')
    for i in range(10):                                                               # algunos con bulto
        K.caja(B, f, 0.17 + (i % 5) * 0.112, 0.21 + (i % 5) * 0.112, 1.05 + 0.40 * (i // 5) + r2.uniform(0, 0.02), 1.085 + 0.40 * (i // 5), 0.031, 0.037, lis(r2.choice(VIVOS), 0.3), 'frltb')
    for i in range(3):                                                                # revistas en su mueble
        v = 0.52 + 0.33 * i
        K.caja(B, f, 0.86, 1.72, v - 0.02, v, 0.0, 0.10 + 0.0 * i, lis('#c9c6bb', 0.5), 'flrtb')
        K.caja(B, f, 0.86, 1.72, v, v + 0.05, 0.095, 0.10, lis('#c9c6bb', 0.5), 'fktlr')
        K.genero(B, 'revistes', K.sub(f, 1.29, v + 0.145, 0.055, cab=-0.12), 0, 0, 0, 0.84, 0.28, 0.35, parte=(0, 0, 1, 1))
    mostrador(B, ctx, n)
    # perchero redondo de pareos y vestidos, y cubos con sombrillas
    q = F0.sub(41.35, 0, -2.35)
    K.tubo(B, q, [(0, 0.02, 0), (0, 1.46, 0)], 0.016, K.ACERO, 7, 'steel')
    B.tube('steel', [q.p(0.42 * math.cos(t), 1.46, 0.42 * math.sin(t)) for t in np.linspace(0, 2 * PI, 21)], 0.011, seg=6, color=K.ACERO)
    for i in range(4):
        a = PI / 2 * i
        K.tubo(B, q, [(0, 1.44, 0), (0.42 * math.cos(a), 1.46, 0.42 * math.sin(a))], 0.008, K.ACERO, 5, 'steel')
        K.tubo(B, q, [(0, 0.10, 0), (0.30 * math.cos(a), 0.015, 0.30 * math.sin(a))], 0.011, K.ACERO, 5, 'steel')
    for i in range(11):
        a = 2 * PI * i / 11 + r.uniform(-0.1, 0.1)
        g = K.sub(q, 0.42 * math.sin(a), 1.43, 0.42 * math.cos(a), yaw=a + PI / 2 + r.uniform(-0.15, 0.15))
        K.tubo(B, g, [(-0.17, -0.04, 0), (0, 0.0, 0), (0.17, -0.04, 0)], 0.005, lis(BLANCO, 0.4), 4)
        penja(B, g.sub(0, -0.035, 0), f'pareo_{i % 3}', 0.36, r.uniform(0.95, 1.12), ('p', i), (0.0, 0.0, 0.6, 1.0), 0.020, pinza=False, col=((1, 1, 1), (0.85, 1.0, 0.9), (1.0, 0.8, 0.8))[i % 3])
    _col(B, q, -0.42, 0.42, 0, 1.45, -0.42, 0.42, 'fabric')
    # del techo: pelotas en red, un delfín, un flamenco y roscos
    dofi(B, K.sub(F0, 39.4, 2.36, -4.05, yaw=0.5, lad=0.12), 1.05)
    flamenc(B, K.sub(F0, 35.2, 2.10, -3.35, yaw=-0.7), 0.27, 0.42)
    for i, (u, w, R, c) in enumerate(((36.3, -3.5, 0.25, (ROSA, BLANCO)), (36.95, -3.55, 0.20, (VERDE, AMARILLO)), (40.9, -3.55, 0.24, (AZUL, BLANCO)))):
        flotador(B, K.sub(F0, u, 2.45 - R * 0.2, w, yaw=0.4 * i - 0.3, cab=0.25), R, R * 0.31, c, 6, 3, 8)
        K.tubo(B, F0, [(u, 2.45 + R, w), (u, ALTO, w)], 0.0016, lis(BLANCO, 0.8), 3)
    for u, w, dy in ((39.4 - 0.3, -4.05 - 0.16, 0.12), (39.4 + 0.3, -4.05 + 0.16, 0.12)):
        K.tubo(B, F0, [(u, 2.40 + dy, w), (u, ALTO, w)], 0.0016, lis(BLANCO, 0.8), 3)
    xarxa_pilotes(B, F0.sub(38.75, 2.62, -3.55), r)
    # cosas de local: extintor, cámara, espejo de vigilancia
    fr, W = muros[1]
    q = F0.sub(U0 + 0.02, 0, -5.45)
    g = Frame(q.O, tuple(-x for x in F0.W), F0.V, F0.U)
    torno(B, g.sub(0, 0.45, 0.10), [(0.0, 0.0), (0.055, 0.002), (0.058, 0.02), (0.058, 0.34), (0.045, 0.385), (0.018, 0.40), (0.018, 0.43)], 12, lis('#b81f1c', 0.3))
    K.caja(B, g, -0.03, 0.03, 0.87, 0.905, 0.06, 0.15, lis('#1c1c1e', 0.4), 'frltbk')
    K.rotulo(B, 'extintor', g, 0, 1.45, 0.006, dorso=False)
    q = K.sub(F0, U0 + 0.30, 2.62, -7.55, yaw=0.72, cab=0.45)
    P, C = [], []
    for j in range(5):
        t = j / 4
        P.append([q.p(0.23 * t * math.sin(2 * PI * i / 18), 0.23 * t * math.cos(2 * PI * i / 18), 0.075 * (1 - t * t)) for i in range(19)])
        C.append([(0.80, 0.82, 0.84, 0.04)] * 19)
    rej(B, 'steel', P, C)
    B.tube('flat', [q.p(0.232 * math.sin(2 * PI * i / 18), 0.232 * math.cos(2 * PI * i / 18), 0.0) for i in range(19)], 0.007, seg=4, color=lis('#2a2b2d', 0.5))
    # techo: ventilador de aspas, su tubo y el aparato de aire
    q = F0.sub(36.1, ALTO, -3.30)
    K.cil(B, q, 0, -0.05, 0, 0.055, 0.05, lis(BLANCO, 0.4), 12, tapas=(True, False))
    K.tubo(B, q, [(0, -0.05, 0), (0, -0.24, 0)], 0.012, lis(BLANCO, 0.4), 6)
    K.cil(B, q, 0, -0.34, 0, 0.085, 0.10, lis(BLANCO, 0.4), 14, tapas=(True, True))
    for i in range(3):
        g = K.sub(q, 0, -0.29, 0, yaw=2 * PI * i / 3 + 0.4)
        h = K.sub(g, 0.36, 0, 0, cab=0.16)
        K.caja(B, h, -0.27, 0.27, -0.004, 0.004, -0.055, 0.055, lis('#d9cdb4', 0.5), 'frltkb')
        K.caja(B, g, 0.07, 0.12, -0.006, 0.004, -0.02, 0.02, lis(BLANCO, 0.4), 'ftkb')
    for w in (-1.9, -4.6):
        K.tubo_electrico(B, F0, [(33.3, ALTO - 0.012, w + 0.09), (40.4, ALTO - 0.012, w + 0.09)], 0.010, '#dedbd0', 1.2)
    K.tubo_electrico(B, F0, [(33.3, ALTO - 0.012, -1.81), (33.3, ALTO - 0.012, -7.8)], 0.010, '#dedbd0', 1.2)
    g = muros[2][0].sub(en(6.75), 2.28, 0)
    K.bloque(B, 'flat', g, -0.42, 0.42, 0.0, 0.28, 0.0, 0.21, 0.03, lis('#eceae3', 0.4), 'u', 2, trozo=0.45)
    K.caja(B, g, -0.36, 0.36, 0.018, 0.060, 0.2095, 0.2115, (0.03, 0.03, 0.03, 0.7), 'f')
    for i in range(3):
        K.caja(B, g, -0.36, 0.36, 0.026 + 0.012 * i, 0.029 + 0.012 * i, 0.2115, 0.216, lis('#d9d7cf', 0.5), 'ftb')
    # suelo: felpudos y mugre
    for u, w, a, c, y in ((34.7, -0.62, 1.5, 0.75, 0.0), (40.45, -0.62, 1.5, 0.75, 0.0)):
        K.bloque(B, 'flat', F0, u - a / 2, u + a / 2, 0.0, 0.010, w - c / 2, w + c / 2, 0.004, lis('#2c2d30', 0.95), 'u', 1, trozo=0.75)
        for i in range(12):
            K.caja(B, F0, u - a / 2 + 0.04 + i * (a - 0.08) / 12, u - a / 2 + 0.06 + i * (a - 0.08) / 12, 0.010, 0.0125, w - c / 2 + 0.03, w + c / 2 - 0.03, lis('#3c3e42', 0.95), 'frlt')
    ang = math.atan2(-F0.U[2], F0.U[0])
    for i in range(9):
        u, w = r.uniform(34.0, 40.5), r.choice((-1.5, -3.55, -3.4, -5.4)) + r.uniform(-0.3, 0.3)
        if w < -5.5 and u < 36 or u > 39.5 and w < -4:
            continue
        x, z = xz(u, w)
        K.calca_suelo(B, r.choice(('xiclets', 'greix_a', 'greix_b')), x, Y + 0.001, z, ang + r.uniform(0, 6), 0.002, r.uniform(0.25, 0.5), trozo=0)
    # escaparate
    q = F0.sub((LUNA[0] + LUNA[2]) / 2, 0, -0.16)
    K.caja(B, q, -1.32, 1.32, 0.0, 0.34, -0.80, 0.0, lis('#d9b98a', 0.95), 'tklr', trozo=0.7)
    flamenc(B, K.sub(q, -0.62, 0.34, -0.40, yaw=0.35), 0.30, 0.60)
    pilota(B, q.p(0.10, 0.34 + 0.16, -0.30), 0.16, giro=0.6)
    for i, (u, w) in enumerate(((0.42, -0.24), (0.62, -0.46))):
        cubell(B, q.sub(u, 0.34, w), (ROJO, AZUL)[i], True, ('esc', i))
    penja(B, K.sub(q, 0.90, 2.0, -0.55, yaw=-0.1), 'tovallola_4', 0.72, 1.46, 'esc')
    barret(B, K.sub(q, 0.98, 0.36, -0.25, yaw=0.4), 0.19, 0.085, ROJO, 'esc')
    K.genero(B, 'capsa_3', K.sub(q, -0.10, 0.34, -0.62, yaw=0.15), 0, 0.17, 0, 0.32, 0.34, 0.5)


def xarxa_pilotes(B, f, r, n=7, R=0.105):
    """Red de pelotas colgada: el origen, arriba."""
    C = []
    for i in range(n):
        a = i * 2.4
        k = (i % 3) / 3
        C.append((0.11 * math.cos(a) * (1.1 - 0.3 * k), -0.62 + 0.115 * (i // 1) * 0.62, 0.11 * math.sin(a) * (1.1 - 0.3 * k)))
        pilota(B, f.p(*C[-1]), R, r.choice(((ROJO, BLANCO, AZUL, BLANCO, AMARILLO, BLANCO), (ROSA, BLANCO, TURQUESA, BLANCO), (VERDE, BLANCO, VERDE, BLANCO))), r.uniform(0, 6), r.uniform(-1, 1))
    for k in range(9):
        a = 2 * PI * k / 9
        P = [(0, 0.32, 0), (0.05 * math.sin(a), 0.14, 0.05 * math.cos(a)), (0.215 * math.sin(a + 0.2), -0.12, 0.215 * math.cos(a + 0.2)), (0.225 * math.sin(a + 0.4), -0.46, 0.225 * math.cos(a + 0.4)), (0.10 * math.sin(a + 0.6), -0.72, 0.10 * math.cos(a + 0.6)), (0, -0.76, 0)]
        K.tubo(B, f, P, 0.0018, lis('#e9e6da', 0.8), 3)


def _fuera(B, ctx, n):
    """El género del soportal: colgado del frente hasta el suelo, y los expositores que sacan por la mañana."""
    r = b.azar('fora')
    f = F0.sub(0, 0, 0.0)
    e = 1.0 if n else 0.1
    # barra de la que cuelga, bajo el rótulo
    for a, c in ((33.05, 33.42), (35.98, 39.22), (41.68, 42.16)):
        K.tubo(B, f, [(a, 2.44, 0.16), (c, 2.44, 0.16)], 0.010, K.GALVA, 5, 'steel')
        for u in (a + 0.02, c - 0.02):
            K.tubo(B, f, [(u, 2.50, 0.0), (u, 2.44, 0.16)], 0.006, K.GALVA, 4, 'steel')
    # machón de la izquierda: colchoneta y roscos hasta el suelo
    matalas(B, f.sub(33.24, 2.40, 0.13), (AZUL, BLANCO, ROJO), 0.42, 1.55, 5)
    flotador(B, K.sub(f, 33.25, 0.36, 0.15, cab=-0.18), 0.23, 0.078, (AMARILLO, BLANCO), 6, 3, 8)
    # entre la boca y la luna: toallas y red de juguetes
    penja(B, f.sub(36.10, 2.43, 0.15), 'tovallola_5', 0.42, 1.52, 'f1', (0.0, 0.0, 0.56, 1.0))
    malla_joguines(B, f.sub(36.10, 0.90, 0.15), 'f1')
    K.tubo(B, f, [(36.10, 0.92, 0.0), (36.10, 0.90, 0.15)], 0.004, K.GALVA, 4, 'steel')
    # sobre la luna: fila de roscos, pelotas en red y juguetes
    for i, (u, R, c) in enumerate(((36.60, 0.235, (ROJO, BLANCO)), (37.10, 0.20, (TURQUESA, ROSA)), (38.62, 0.225, (AZUL, AMARILLO)))):
        flotador(B, K.sub(f, u, 2.40 - R - 0.07, 0.16, yaw=r.uniform(-0.15, 0.15), cab=0.05), R, R * 0.33, c, 6, 3, 8)
        K.tubo(B, f, [(u, 2.40, 0.16), (u, 2.45, 0.16)], 0.002, lis(BLANCO, 0.8), 3)
    malla_joguines(B, f.sub(37.50, 2.43, 0.17), 'f2')
    malla_joguines(B, f.sub(37.88, 2.43, 0.16), 'f3')
    malla_joguines(B, f.sub(38.24, 2.43, 0.17), 'f4')
    # machón entre la luna y la segunda boca: toallas y sombreros en columna
    penja(B, f.sub(39.10, 2.43, 0.15), 'tovallola_1', 0.40, 1.50, 'f5', (0.0, 0.0, 0.55, 1.0))
    for i in range(3):
        barret(B, K.sub(f, 39.10, 0.80 - i * 0.24, 0.075, cab=1.35, yaw=0.0), 0.165, 0.076, (ROJO, AZUL, VERDE)[i], ('f', i), i == 1)
        ganxo(B, f, 39.10, 0.88 - i * 0.24, 0.05)
    # machón de la derecha hasta la esquina: chanclas en tres filas, y un flotador gigante
    panell(B, f.sub(41.72, 0, 0.0), 0.44, 0.42, 2.38)
    for i in range(5):
        for j in range(2):
            ganxo(B, f, 41.83 + 0.22 * j, 2.24 - 0.36 * i, 0.10)
            xancletes(B, f.sub(41.83 + 0.22 * j, 2.24 - 0.36 * i, 0.085), VIVOS[(i + j * 3) % 7], VIVOS[(i * 2 + j + 1) % 7], clave=('fx', i, j))
    # ala norte
    q = Frame(FNT.p(0, Y, 0), FNT.U, FNT.V, FNT.W)
    K.tubo(B, q, [(1.86, 2.44, 0.14), (2.32, 2.44, 0.14)], 0.010, K.GALVA, 5, 'steel')
    K.tubo(B, q, [(4.78, 2.44, 0.14), (5.36, 2.44, 0.14)], 0.010, K.GALVA, 5, 'steel')
    matalas(B, q.sub(5.08, 2.40, 0.11), (ROSA, BLANCO, TURQUESA), 0.50, 1.62, 6)
    penja(B, q.sub(2.09, 2.43, 0.13), 'tovallola_2', 0.42, 1.52, 'n1', (0.0, 0.0, 0.56, 1.0))
    surf(B, K.sub(q, 5.06, 0.02, 0.26, cab=0.10), 'surf_1', 0.44, 0.92, 'n')
    # expositores
    congelador(B, f.sub(37.72, 0, 0.30), e, n)
    K.rotulo(B, 'gelats', K.sub(f, 38.62, 0, 0.62, cab=-0.12), 0, 0.46, 0, 0.56, 0.80)
    postals(B, K.sub(f, 36.36, 0, 0.78, yaw=0.35), e)
    ulleres(B, K.sub(f, 42.02, 0, 0.72, yaw=-0.25), r)
    _col(B, f, 36.18, 36.54, 0, 1.75, 0.60, 0.96, 'metal')
    _col(B, f, 41.82, 42.22, 0, 1.55, 0.55, 0.89, 'metal')
    # cubos de sombrillas, esterillas y salabres
    for i, (u, w) in enumerate(((33.02, 0.62), (39.12, 0.52))):
        g = f.sub(u, 0, w)
        torno(B, g, [(0.155, 0.0), (0.165, 0.42), (0.172, 0.42), (0.172, 0.44), (0.158, 0.44), (0.145, 0.06), (0.0, 0.06)], 14, lambda j, i_, i=i: K.oscuro(lis(('#5b6670', '#8a4a2e')[i], 0.55), 0.45 if j >= 5 else 1.0))
        for k in range(5 if i == 0 else 4):
            a = k * 1.3
            h = K.sub(g, 0.07 * math.cos(a), 0.07, 0.07 * math.sin(a), yaw=a, cab=0.07 * math.sin(a) + 0.03, lad=-0.08 * math.cos(a))
            if i == 0 and k < 3:
                para_sol(B, h, ((ROJO, BLANCO), (AZUL, BLANCO), (VERDE, AMARILLO))[k])
            elif i == 0:
                salabre(B, h, (ROSA, VERDE)[k - 3], 1.10)
            else:
                molinet(B, K.sub(h, 0, 0.28 + 0.05 * k, 0), (VIVOS[k], VIVOS[k + 2]), 0.10)
        _col(B, g, -0.16, 0.16, 0, 0.9, -0.16, 0.16, 'metal')
    cj = K.sub(f, 35.98, 0, 0.36, yaw=0.0)                                             # esterillas en una caja de cartón
    for i in range(6):
        estora(B, K.sub(cj, -0.10 + 0.10 * (i % 3), 0.02, -0.06 + 0.11 * (i // 3), yaw=i * 1.0, cab=0.06), 0.60, 0.045, ('fe', i))
    for (a, c, d, g_) in ((-0.17, 0.17, 0.135, 0.14), (-0.17, 0.17, -0.14, -0.135), (-0.17, -0.165, -0.135, 0.135), (0.165, 0.17, -0.135, 0.135)):
        K.caja(B, cj, a, c, 0, 0.27, d, g_, lis('#a9814f', 0.95), 'frlkt')
    K.genero(B, 'carto', cj, 0, 0.135, 0.1405, 0.33, 0.26, 0.95)
    g = f.sub(36.86, 0, 0.62)                                                          # jaula de pelotas junto al arcón
    for v in (0.02, 0.26, 0.50, 0.74):
        K.tubo(B, g, [(0.20, v, 0.20), (-0.20, v, 0.20), (-0.20, v, -0.20), (0.20, v, -0.20), (0.20, v, 0.20)], 0.004, K.GALVA, 4, 'steel')
    for i in range(5):
        for s in (-1, 1):
            K.tubo(B, g, [(-0.20 + 0.1 * i, 0.0, 0.20 * s), (-0.20 + 0.1 * i, 0.74, 0.20 * s)], 0.0024, K.GALVA, 3, 'steel')
            K.tubo(B, g, [(0.20 * s, 0.0, -0.20 + 0.1 * i), (0.20 * s, 0.74, -0.20 + 0.1 * i)], 0.0024, K.GALVA, 3, 'steel')
    for i, (u, v, w) in enumerate(((-0.10, 0.12, 0.09), (0.09, 0.12, -0.08), (-0.08, 0.31, -0.09), (0.10, 0.30, 0.08), (-0.10, 0.50, 0.08), (0.08, 0.50, -0.07), (0.0, 0.68, 0.02), (0.10, 0.70, 0.13))):
        pilota(B, g.p(u, v, w), 0.098, ((ROJO, BLANCO, AZUL, BLANCO, AMARILLO, BLANCO), (ROSA, BLANCO, TURQUESA, BLANCO), (VERDE, BLANCO, NARANJA, BLANCO))[i % 3], i * 1.7, i * 0.9 - 2)
    _col(B, g, -0.21, 0.21, 0, 0.76, -0.21, 0.21, 'metal')
    surf(B, K.sub(f, 41.93, 0.02, 0.24, cab=0.17), 'surf_2', 0.40, 0.84, 'fs')
    # ofertas pegadas y un cartel
    for i, (nom, u, v) in enumerate((('oferta_0', 36.62, 0.62), ('oferta_3', 38.50, 0.95), ('oferta_5', 36.52, 1.05))):
        K.rotulo(B, nom, K.sub(E.F_T, u, Y + v, -0.066 if v > 0.5 else 0.004, lad=(0.06, -0.05, 0.03)[i]), 0, 0, 0)
    K.rotulo(B, 'obert_led', E.F_T.sub(38.45, Y + 2.10, -0.09), 0, 0, 0, 0.50, 0.22, 1.0 if n else 0.12)


def construir(B, ctx):
    n = ctx.noche
    muros = _caja(B, ctx)
    _rotulos(B, ctx, n)
    _luces(B, ctx, n)
    _dentro(B, ctx, muros, n)
    _fuera(B, ctx, n)
    for u, w in ((35.2, -2.6), (39.9, -1.4), (38.2, -5.8), (34.3, -4.4)):
        p = F0.p(u, 1.55, w)
        B.probes.append((round(p[0], 2), round(p[1], 2), round(p[2], 2)))
    x = [q[0] for q in ZONA]
    z = [q[1] for q in ZONA]
    ctx.audio['indoor'].append(dict(min=[round(min(x), 2), Y, round(min(z), 2)], max=[round(max(x), 2), Y + ALTO, round(max(z), 2)]))
    for (u, w, nu, nw, h) in ((34.4, -5.10, 0, -1, 0.98), (38.15, -1.75, 0, -1, 1.42), (38.15, -3.15, 0, 1, 1.42), (37.0, -3.92, 0, -1, 1.42), (37.0, -5.32, 0, 1, 1.42), (33.75, -0.45, -1, 0, 2.4), (39.0, -0.45, 1, 0, 2.4), (41.95, -0.5, 1, 0, 2.4)):
        q = F0.p(u, 0, w)
        m = [F0.U[i] * nu + F0.W[i] * nw for i in range(3)]
        ctx.cover.append(dict(p=[round(q[0], 2), Y, round(q[2], 2)], n=[round(m[0], 3), 0.0, round(m[2], 3)], h=h))
