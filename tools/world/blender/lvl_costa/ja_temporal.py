"""Plaza del barrio (mp_jaen), lo que va encima del suelo ya montado: el hoyo del pino caído con la goma rota, la pinaza que arrastró el agua, las olas de goma azul que salen
a la acera por las entradas y las veletas de peces que las señalan. Lo llama ja_plaza.py; los modelos del pino son de tools/blender/env/costa_temporal.py.

  hondo(x, z)                       lo que baja el suelo en el hoyo (arrays). No importa bpy
  BISAGRA                           contorno por donde se partió la goma: dentro, tierra
  suelto(x, z, giro, e)             pinaza suelta sobre cualquier suelo del mapa ya montado (la usa ja_objetos.py). Falso si ahí no hay suelo
  desgaste(B, cota)                 rasgos para el mapa de desgaste
  construir(B, ctx, alcorque)
"""
import math

import numpy as np

from . import base as b
from .base import Frame

PIE = (-22.5, -15.6)                                            # pie del cepellón (el de ja_objetos.CAIDO); el árbol cayó hacia −z y la cara de las raíces mira a +z
HOYO = (-22.5, -14.60, 1.80, 1.25)                              # centro y radios
BORDE_X, BORDE_Z = (HOYO[0] - 4, HOYO[0] + 4), (HOYO[1] - 3.2, HOYO[1] + 3.2)
RASGO = 'mp_caucho_roto'


def _s(a, c, v):
    t = np.clip((v - a) / (c - a), 0, 1)
    return t * t * (3 - 2 * t)


def _e(x, z):
    """1 en el borde del hoyo; contorno irregular."""
    u, v = (x - HOYO[0]) / HOYO[2], (z - HOYO[1]) / HOYO[3]
    a = np.arctan2(v, u)
    return np.hypot(u, v) / (1 + .09 * np.sin(3 * a + .6) + .06 * np.sin(5 * a + 2.1) + .05 * np.sin(9 * a + .4))


def hondo(x, z):
    """Hoyo de 38 cm al pie del cepellón: cuesta arriba se sale andando (34° como mucho)."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    e = _e(x, z)
    h = -.38 * _s(1.0, .30, e)
    return np.where(e < 1, h * (1 + .10 * np.sin(x * 6.1 + 1) * np.sin(z * 7.3)) - .02 * _s(1, .8, e) * np.sin(x * 11 + 2 * np.sin(z * 5)), 0)


def _bisagra():
    """Vértices de la rotura: un polígono de tramos casi rectos, como parte una losa."""
    r, out = b.azar('bisagra', 3), []
    n = 15
    for i in range(n):
        a = 2 * math.pi * (i + r.uniform(-.24, .24)) / n
        k = r.uniform(1.20, 1.48) if math.sin(a) > -.5 else r.uniform(1.22, 1.36)
        out.append((HOYO[0] + HOYO[2] * k * math.cos(a), HOYO[1] + HOYO[3] * k * math.sin(a)))
    return out


ESQUINAS = _bisagra()


def _rasgada():
    """La bisagra con el canto deshecho: un vértice cada 13 cm, algo movido."""
    r, out = b.azar('rasgada'), []
    for p, q in zip(ESQUINAS, ESQUINAS[1:] + ESQUINAS[:1]):
        m = max(2, round(math.dist(p, q) / .13))
        nx, nz = (q[1] - p[1]) / math.dist(p, q), -(q[0] - p[0]) / math.dist(p, q)
        for i in range(m):
            d = r.uniform(-.014, .014) if i else 0
            out.append((p[0] + (q[0] - p[0]) * i / m + nx * d, p[1] + (q[1] - p[1]) * i / m + nz * d))
    return out


BISAGRA = _rasgada()


# ------------------------------------------------------------------------------------------------ suelo ya montado
class Manto:
    """Triángulos de suelo que miran hacia arriba: lo que se tiende encima se corta con ellos y ni flota ni se hunde."""

    def __init__(s, B):
        T = []
        for (mat, _, _), q in B.buckets.items():
            if mat not in b.SUELOS or not q.polys:
                continue
            P = np.asarray(q.verts, float).reshape(-1, 3)
            ix = np.array([(f[0], f[k], f[k + 1]) for f in q.polys for k in range(1, len(f) - 1)], int)
            T.append(P[ix])
        T = np.concatenate(T)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        k = np.linalg.norm(n, axis=1)
        m = (k > 1e-7) & (n[:, 1] > .55 * k)
        s.T, s.N = T[m], n[m] / k[m][:, None]
        s.lo, s.hi, s.orden = s.T[:, :, [0, 2]].min(1), s.T[:, :, [0, 2]].max(1), np.argsort(-s.T[:, :, 1].mean(1))

    def cerca(s, x0, z0, x1, z1):
        return np.nonzero((s.lo[:, 0] < x1) & (s.hi[:, 0] > x0) & (s.lo[:, 1] < z1) & (s.hi[:, 1] > z0))[0]

    def cota(s, x, z, ref=None, holgura=.5):
        """Cota más alta del suelo en el punto (con ref, la más alta que no se aleje de ella)."""
        y = None
        for i in s.cerca(x - 1e-6, z - 1e-6, x + 1e-6, z + 1e-6):
            t, n = s.T[i], s.N[i]
            d = [(t[(k + 1) % 3][0] - t[k][0]) * (z - t[k][2]) - (t[(k + 1) % 3][2] - t[k][2]) * (x - t[k][0]) for k in range(3)]
            if min(d) >= -1e-7 or max(d) <= 1e-7:
                v = float(t[0][1] - (n[0] * (x - t[0][0]) + n[2] * (z - t[0][2])) / n[1])
                if (ref is None or abs(v - ref) < holgura) and (y is None or v > y):
                    y = v
        return y

    def tiende(s, q, ref, holgura=.35):
        """Corta el polígono convexo q [(x, z)…] con cada triángulo de debajo: [(i, [(x, y, z)…])…]."""
        xs, zs = [p[0] for p in q], [p[1] for p in q]
        out = []
        for i in s.cerca(min(xs), min(zs), max(xs), max(zs)):
            t, n = s.T[i], s.N[i]
            if abs(t[:, 1].mean() - ref) > holgura + 1.5 * (t[:, 1].max() - t[:, 1].min()):
                continue
            tri = [(t[k][0], t[k][2]) for k in range(3)]
            if b.area(tri) < 0:
                tri = tri[::-1]
            f = list(q)
            for a, c in zip(tri, tri[1:] + tri[:1]):
                if not f:
                    break
                lado = [(c[0] - a[0]) * (p[1] - a[1]) - (c[1] - a[1]) * (p[0] - a[0]) for p in f]
                g = []
                for k in range(len(f)):
                    p, r, u, v = f[k], f[(k + 1) % len(f)], lado[k], lado[(k + 1) % len(f)]
                    if u >= -1e-9:
                        g.append(p)
                    if (u > 1e-9 and v < -1e-9) or (u < -1e-9 and v > 1e-9):
                        w = u / (u - v)
                        g.append((p[0] + (r[0] - p[0]) * w, p[1] + (r[1] - p[1]) * w))
                f = g
            f = [p for k, p in enumerate(f) if math.dist(p, f[k - 1]) > 2e-4]
            if len(f) > 2 and abs(b.area(f)) > 2e-5:
                out.append((i, [(p[0], float(t[0][1] - (n[0] * (p[0] - t[0][0]) + n[2] * (p[1] - t[0][2])) / n[1]), p[1]) for p in f]))
        return out


_MANTO = [None, None]


def manto(B, nuevo=False):
    if nuevo or _MANTO[0] is not B:
        _MANTO[:] = [B, Manto(B)]
    return _MANTO[1]


# ------------------------------------------------------------------------------------------------ pinaza
# celdas del atlas mp_pinaza (tools/world/miami_platja/texturas/pinaza.py): u0, v0, u1, v1, largo y ancho en metros
CELDAS = {'veta_a': (0, 1 - 392 / 1024, 1, 1, 2.194, .56), 'veta_b': (0, 1 - 784 / 1024, 1, 1 - 392 / 1024, 2.194, .56), 'rincon': (0, 0, .5, 1 - 784 / 1024, 1.097, .343), 'suelta': (.5, 0, 1, 1 - 784 / 1024, 1.097, .343)}


def pinaza(B, x, z, g, clave, e=1.0, fuerza=1.0, ref=None, espejo=False, ancho=1.0, luz=1.0):
    """Una calca de pinaza centrada en (x, z), a lo largo del rumbo g, pegada al suelo. En «rincon», el canto queda a (sen g, cos g) del centro."""
    M = manto(B)
    y = M.cota(x, z, ref)
    if y is None:
        return 0
    u0, v0, u1, v1, L, A = CELDAS[clave]
    if espejo:
        u0, u1 = u1, u0
    L, A = L * e, A * e * ancho
    a, c = (math.cos(g), -math.sin(g)), (math.sin(g), math.cos(g))
    q = [(x + a[0] * i * L / 2 + c[0] * j * A / 2, z + a[1] * i * L / 2 + c[1] * j * A / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    P, T, U, N = [], [], [], []
    for i, f in M.tiende(q, y, .22):
        k = len(P)
        P += [(p[0], p[1] + .004, p[2]) for p in f]
        U += [(u0 + (u1 - u0) * (((p[0] - x) * a[0] + (p[2] - z) * a[1]) / L + .5), v0 + (v1 - v0) * (((p[0] - x) * c[0] + (p[2] - z) * c[1]) / A + .5)) for p in f]
        N += [tuple(map(float, M.N[i]))] * len(f)
        o = list(range(k, k + len(f)))
        T.append(tuple(o if b.geo.poly_normal([P[v] for v in o])[1] > 0 else o[::-1]))
    b.malla(B, 'mp_pinaza', P, T, U, (luz, luz, luz, fuerza), 'vc', True, N, b.geo.cell_of(x, z))
    return 1


def cordon(B, linea, clave, ancho, fuerza=1.0, luz=1.0, u=(0.0, 1.0), lado=0.0, ref=None):
    """La misma calca doblada por una línea [(x, z)…]: los tramos casan en la bisectriz. lado: −½ … ½, qué parte del ancho queda a la izquierda."""
    M = manto(B)
    u0, v0, u1, v1, _, _ = CELDAS[clave]
    u0, u1 = u0 + (u1 - u0) * u[0], u0 + (u1 - u0) * u[1]
    n = len(linea)
    dirs = [((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)) for p, q in zip(linea, linea[1:])]
    nor = []
    for i in range(n):
        a, c = dirs[max(0, i - 1)], dirs[min(n - 2, i)]
        m = (a[0] + c[0], a[1] + c[1])
        k = math.hypot(*m) or 1
        m = (m[0] / k, m[1] / k)
        nor.append((m, 1 / max(.5, m[0] * c[0] + m[1] * c[1])))   # bisectriz y lo que se alarga en ella
    s, L = [0.0], 0.0
    for p, q in zip(linea, linea[1:]):
        L += math.dist(p, q)
        s.append(L)
    P, T, U, N = [], [], [], []
    for i in range(n - 1):
        p, q = linea[i], linea[i + 1]
        (ma, ka), (mb, kb) = nor[i], nor[i + 1]
        d = dirs[i]
        iz = (d[1], -d[0])
        esq = [(c[0] + m[1] * k * w, c[1] - m[0] * k * w) for c, m, k, w in ((p, ma, ka, ancho * (lado - .5)), (q, mb, kb, ancho * (lado - .5)), (q, mb, kb, ancho * (lado + .5)), (p, ma, ka, ancho * (lado + .5)))]
        x, z = sum(v[0] for v in esq) / 4, sum(v[1] for v in esq) / 4
        y = M.cota(x, z) if ref is None else M.cota(x, z, ref(x, z), .2)   # ref: cota del suelo, para no subirse a un banco
        if y is None:
            continue
        for j, f in M.tiende(esq, y, .22):
            k = len(P)
            for v in f:
                da, db = (v[0] - p[0]) * ma[0] + (v[2] - p[1]) * ma[1], (q[0] - v[0]) * mb[0] + (q[1] - v[2]) * mb[1]
                t = (s[i] + (s[i + 1] - s[i]) * da / max(1e-6, da + db)) / L
                w = ((v[0] - p[0]) * iz[0] + (v[2] - p[1]) * iz[1]) / ancho - lado + .5
                P.append((v[0], v[1] + .004, v[2]))
                U.append((u0 + (u1 - u0) * t, v0 + (v1 - v0) * min(1, max(0, w))))
                N.append(tuple(map(float, M.N[j])))
            o = list(range(k, k + len(f)))
            T.append(tuple(o if b.geo.poly_normal([P[v] for v in o])[1] > 0 else o[::-1]))
    b.malla(B, 'mp_pinaza', P, T, U, (luz, luz, luz, fuerza), 'vc', True, N, b.geo.cell_of(*linea[n // 2]))
    return 1


def suelto(x, z, g=0.0, e=1.0):
    B = _MANTO[0]
    if B is None:                                               # ja_plaza no se ha montado: que quien llame use el objeto de siempre
        return False
    r = b.azar('suelto', round(x, 2), round(z, 2))
    return pinaza(B, x, z, g, r.choice(('suelta', 'veta_a', 'veta_b', 'suelta')), e * r.uniform(.75, 1.05), r.uniform(.8, 1), espejo=r.random() < .5, ancho=r.uniform(.9, 1.3), luz=r.uniform(.8, 1.1))


def _arrastre(B, PL, CR, alcorque):
    """El agua la ha dejado donde se paró: contra las pletinas de los parterres, al pie del cráter y de los bancos, en cordones alrededor de los charcos y a lo largo de las juntas."""
    r = b.azar('arrastre')
    n = 0
    dentro = lambda x, z: bool(b.dentro_anillos([PL.PLAZA], x, z))  # noqa: E731

    def canto(linea, fuera, p, cerrada=True, sep=.008, ref=None):
        """Contra un canto, a tramos y doblada con él: `fuera` dice si un punto está en la goma."""
        m, k, N_ = 0, r.randrange(3), len(linea)
        fin = N_ if cerrada else N_ - 1
        while k < fin - 2:
            h = r.randint(3, 5)                                 # puntos que abarca, a unos 30 cm
            if r.random() > p:
                k += h
                continue
            t = [linea[(k + i) % N_] for i in range(h + 1)] if cerrada else linea[k:k + h + 1]
            k += h + r.choice((0, 0, 1, 2))
            a, c = t[len(t) // 2 - 1], t[len(t) // 2]
            L = math.dist(a, c)
            if len(t) < 3 or L < 1e-3:
                continue
            x, z, iz = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2, ((c[1] - a[1]) / L, -(c[0] - a[0]) / L)
            if fuera(x + iz[0] * .15, z + iz[1] * .15):           # el canto (v = 1) queda a la izquierda de la línea; la goma, a la derecha
                t = t[::-1]
                iz = (-iz[0], -iz[1])
            if not all(dentro(q[0] - iz[0] * .15, q[1] - iz[1] * .15) for q in t) or not fuera(x - iz[0] * .15, z - iz[1] * .15):
                continue
            t = [(q[0] - iz[0] * sep, q[1] - iz[1] * sep) for q in t]
            m += cordon(B, t, 'rincon', r.uniform(.20, .38), r.uniform(.85, 1), r.uniform(.8, 1.1), r.choice(((0, 1), (1, 0))), -.5, ref)
        return m
    for q in PL.PARTERRES.values():
        n += canto(PL.curva(q, .3), lambda x, z, q=q: not b.dentro_anillos([q], x, z), .62)
    n += canto(PL.curva(alcorque[::2], .3), lambda x, z: not b.dentro_anillos([alcorque], x, z), .95)
    pie = [(p[0] + (q[0] - p[0]) * i / 12, p[1] + (q[1] - p[1]) * i / 12) for p, q in zip(CR.HORMIGON, CR.HORMIGON[1:] + CR.HORMIGON[:1]) for i in range(12)]
    n += canto(pie, lambda x, z: not b.dentro_anillos([CR.HORMIGON], x, z) and float(CR.relieve(x, z)) < .35, .55)      # arriba del talud no para
    for e in PL.BANCOS:
        eje = PL.curva(e, .3, False)
        for s in (-1, 1):
            n += canto(b.desplaza(eje, s * .175), lambda x, z, eje=eje: float(PL._dist(eje, x, z, False)) > .17, .7, False, .0, lambda x, z: float(PL.altura(x, z)))
    for x, z, rx, rz, g, _ in PL.CUENCOS:                        # cordón a sotavento de cada charco
        a, c, s, falta = r.uniform(0, 6.28), math.cos(g), math.sin(g), r.uniform(2.6, 4.6)
        while falta > .5:                                       # dos o tres medias lunas, cada una a su altura
            largo, k, lin = r.uniform(1.1, 2.3), r.uniform(1.0, 1.25), []
            for _ in range(9):
                lin.append((x + rx * k * math.cos(a) * c + rz * k * math.sin(a) * s, z - rx * k * math.cos(a) * s + rz * k * math.sin(a) * c))
                a += largo / 8 / max(.3, k * math.hypot(rx * math.sin(a), rz * math.cos(a)))
                k += r.uniform(-.012, .012)
            a += r.uniform(.05, .7)
            falta -= largo
            if all(dentro(*q) for q in lin):
                n += cordon(B, lin, r.choice(('veta_a', 'veta_b')), r.uniform(.34, .56), r.uniform(.85, 1), r.uniform(.8, 1.05), r.choice(((0, 1), (1, 0))))
    libre = lambda x, z: dentro(x, z) and not any(b.dentro_anillos([q], x, z) for q in (*PL.PARTERRES.values(), alcorque, BISAGRA)) and math.hypot(x - CR.C[0], z - CR.C[1]) > 12.8  # noqa: E731
    for cx, cz, R, m, v in ((*PL.PINO, 4.6, 34, .9), (-22.4, -18.6, 3.4, 20, .2), (-22.0, -12.0, 4.0, 11, .6), (-8.0, -17.5, 6.5, 8, .1), (-31, 1, 8, 8, 1.4), (11.5, 3, 7, 7, 1.3)):
        for _ in range(m):                                      # desperdigada, tendida casi toda hacia donde corrió el agua
            a, d = r.uniform(0, 6.28), R * math.sqrt(r.random())
            x, z = cx + d * math.cos(a), cz + d * math.sin(a)
            if libre(x, z):
                t = r.random()
                n += pinaza(B, x, z, v + r.gauss(0, .5) if t < .45 else r.uniform(0, 6.28), 'suelta' if t > .45 else r.choice(('veta_a', 'veta_b')), r.uniform(.5, .95), r.uniform(.85, 1), espejo=r.random() < .5, ancho=r.uniform(.85, 1.4) if t > .45 else r.uniform(.8, 1.15), luz=r.uniform(.8, 1.1))
    return n


# ------------------------------------------------------------------------------------------------ losetas de goma rota
ARRIBA = (0.0, 1.0, 0.0)
NEGRO = (.050, .050, .053, .92)                                  # base de granza negra de la goma


def _v(a, k, c, h=0.0, d=ARRIBA):
    return tuple(p + k * q + h * u for p, q, u in zip(a, c, d))


def _dentado(p, r, paso=.08, mueve=.010):
    """Contorno (u, w) partido a mano: vértices cada `paso` metros, algo movidos."""
    out = []
    for a, c in zip(p, p[1:] + p[:1]):
        L = math.dist(a, c)
        m = max(1, round(L / paso))
        for i in range(m):
            t = i / m
            d = r.gauss(0, mueve) if i else r.gauss(0, mueve * .4)
            out.append((a[0] + (c[0] - a[0]) * t + (c[1] - a[1]) / max(L, 1e-6) * d, a[1] + (c[1] - a[1]) * t - (c[0] - a[0]) / max(L, 1e-6) * d))
    return out if b.area(out) > 0 else out[::-1]


def _losa(B, cont, O, U, W, tinte, dobla=None, grueso=.045, capa=.013, pega=None, paso=.15, reves=(.060, .050, .042, .5)):
    """Trozo de goma de dos capas (color arriba, granza negra debajo). cont: contorno (u, w); la cara buena mira a U × W. dobla(u, w) → (u, w, alza); pega(u, w): canto que
    sigue unido al suelo y no se ve."""
    N = b.geo.v_norm(tuple(np.cross(U, W)))
    us, ws = [p[0] for p in cont], [p[1] for p in cont]
    den = [(u, w) for u in np.arange(min(us) + paso / 2, max(us), paso) for w in np.arange(min(ws) + paso / 2, max(ws), paso) if b.dentro_anillos([cont], u, w) and min(math.dist((u, w), p) for p in cont) > paso * .5]
    P2, T = b.triangula([cont], den)
    f = dobla or (lambda u, w: (u, w, 0.0))
    pon = lambda p: _v(_v(O, f(*p)[0], U), f(*p)[1], W, f(*p)[2], N)  # noqa: E731
    P = [pon(p) for p in P2]
    V = np.array(P)
    n = np.zeros_like(V)
    t = np.array(T)
    c = np.cross(V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], c)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    if (n @ np.array(N)).mean() < 0:
        T, n = [q[::-1] for q in T], -n
    uv = [(O[0] + p[0], O[2] + p[1]) for p in P2]
    b.malla(B, RASGO, P, T, uv, tinte, 'vc', True, [tuple(map(float, q)) for q in n])
    D_ = [tuple(map(float, q)) for q in V - n * grueso]
    b.malla(B, RASGO, D_, [q[::-1] for q in T], uv, reves, 'vc', True, [tuple(map(float, -q)) for q in n])
    # canto: cada punto del contorno con la normal del vértice más próximo de la malla
    A2 = np.array(P2)
    s = 0.0
    for a, d in zip(cont, cont[1:] + cont[:1]):
        L = math.dist(a, d)
        s += L
        if L < 1e-5 or (pega and pega(*a) and pega(*d)):
            continue
        ia, id_ = (int(np.argmin(np.hypot(A2[:, 0] - q[0], A2[:, 1] - q[1]))) for q in (a, d))
        if ia == id_:
            continue
        fuera = _v(_v((0, 0, 0), (d[1] - a[1]) / L, U), -(d[0] - a[0]) / L, W)
        for h0, h1, col in ((0, capa, tuple(v * .86 for v in tinte[:3]) + (.9,)), (capa, grueso, NEGRO)):
            q = [tuple(map(float, V[i] - n[i] * h)) for i, h in ((ia, h0), (ia, h1), (id_, h1), (id_, h0))]
            w = [(s - L, -h0), (s - L, -h1), (s, -h1), (s, -h0)]
            m = b.geo.poly_normal(q)
            if sum(x * y for x, y in zip(m, fuera)) < 0:
                q, w = q[::-1], w[::-1]
            B.quad_uv(RASGO, q, w, col, 'vc')


def _doblez(g0, g1, L, tuerce=0.0, ancho=1.0, quiebro=None):
    """Perfil de una loseta levantada: el ángulo va de g0 en la bisagra a g1 en la punta (o salta en `quiebro`, si se ha tronchado)."""
    s = np.linspace(0, L * 1.3, 40)
    a = g0 + (g1 - g0) * (np.clip(s / L, 0, 1) ** .8 if quiebro is None else _s(quiebro - .03, quiebro + .03, s / L))
    x, y = (np.concatenate([[0], np.cumsum((f(a[1:]) + f(a[:-1])) / 2 * np.diff(s))]) for f in (np.cos, np.sin))
    return lambda u, w: (u, float(np.interp(w, s, x)) if w > 0 else w, (float(np.interp(w, s, y)) if w > 0 else 0.0) + tuerce * (u / ancho - .5) * max(0, w))


def _goma_rota(B, PL):
    r = b.azar('losetas', 5)
    AZ = lambda: tuple(v * k for v, k in zip(PL.AZUL, (r.uniform(.86, 1.04),) * 3)) + (r.uniform(.55, .95),)  # noqa: E731
    n = len(ESQUINAS)
    for i in range(n):
        p, q = ESQUINAS[i], ESQUINAS[(i + 1) % n]
        L = math.dist(p, q)
        mx, mz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        nx, nz = (q[1] - p[1]) / L, -(q[0] - p[0]) / L
        if nx * (HOYO[0] - mx) + nz * (HOYO[1] - mz) < 0:
            nx, nz = -nx, -nz
        norte = mz < PIE[1] - .25 and abs(mx - PIE[0]) < 1.55    # detrás de la torta: lo que no subió con ella quedó hundido y partido
        if norte and r.random() < .35:
            continue
        # la bisagra, de izquierda a derecha vista desde fuera: U × arriba... U = W × arriba
        W = (nx, 0.0, nz)
        U = b.geo.v_norm(tuple(np.cross(W, ARRIBA)))
        o = p if (q[0] - p[0]) * U[0] + (q[1] - p[1]) * U[2] > 0 else q
        e = q if o is p else p
        ya, yb = float(PL.altura(*o)), float(PL.altura(*e))
        U = b.geo.v_norm((e[0] - o[0], yb - ya, e[1] - o[1]))
        l = (r.uniform(.16, .28) if norte else r.uniform(.30, .60)) * min(1, .55 + L / 1.6)
        g1 = r.uniform(-.25, .12) if norte else min(math.asin(min(1, .30 / l)), r.choice((.20, .40, .62, .85)) * r.uniform(.8, 1.2))
        hu = (r.uniform(.006, .035), r.uniform(.006, .035))
        m = max(3, round(L / .22))
        fondo = [(hu[0] * 1.6 + (L - hu[0] * 1.6 - hu[1] * 1.6) * k / m, l * (1 + r.uniform(-.24, .16)) * (1 if 0 < k < m else r.uniform(.55, .9))) for k in range(m + 1)]
        c = _dentado([(hu[0], 0.0), (L - hu[1], 0.0)] + fondo[::-1], r)
        c = [(u, -.024 if w < .03 else w) for u, w in c]         # monta un par de centímetros sobre la goma entera: la rotura no deja raya
        quiebro = r.uniform(.4, .6) if r.random() < .4 and not norte else None
        _losa(B, c, (o[0], ya + .0035, o[1]), U, W, AZ(), _doblez(.02, g1, l, r.uniform(-.14, .14), L, quiebro), pega=lambda u, w: w < .012)
        if not norte and r.random() < .55:                       # el trozo de delante se soltó y resbaló hacia el hoyo
            a = r.uniform(.14, .24)
            k = l + r.uniform(.10, .22)
            _caida(B, PL, r, mx + nx * k, mz + nz * k, a * r.uniform(1.0, 1.7), a, AZ(), r.uniform(.05, .35))
    for x, z, a, a2, vuelta in ((-20.35, -12.45, .30, .22, False), (-24.9, -12.95, .24, .20, True), (-22.9, -12.1, .17, .13, False), (-25.3, -15.3, .20, .15, False), (-19.75, -14.1, .26, .17, True), (-21.6, -14.0, .23, .17, True), (-23.3, -13.75, .20, .17, False)):
        _caida(B, PL, r, x, z, a, a2, AZ(), r.uniform(.03, .14), vuelta)
    for _ in range(16):                                         # cascotes de goma
        a, k = r.uniform(-.2, math.pi + .2), r.uniform(.5, 2.2)
        t = r.uniform(.025, .07)
        _caida(B, PL, r, HOYO[0] + HOYO[2] * k * math.cos(a), HOYO[1] + HOYO[3] * k * math.sin(a), t * 1.3, t, AZ(), r.uniform(0, .3), r.random() < .5, .03)
    # lo que se fue con el árbol: la cara de atrás de la torta era el suelo de la plaza y aún lleva la goma pegada
    y0 = float(PL.suelo(*PIE))
    rumbo = lambda a: (math.cos(a), math.sin(a))  # noqa: E731
    sitios = [(d * math.cos(a), d * math.sin(a) * .95) for d, a in ((1.30, .18), (.95, .62), (1.42, .86), (1.02, 1.28), (1.46, 1.52), (.78, 1.95), (1.33, 2.12), (1.18, 2.62), (.70, 2.72), (1.38, 3.05), (.52, .30), (1.32, 3.60), (1.34, -.42), (.55, 1.50), (0, 0))]
    falta = {2, 5, 8, 10, 11, 12, 13, 14}                         # los que se desprendieron: asoma la tierra
    lleno = [(R_ * math.cos(t), R_ * .96 * math.sin(t)) for t, R_ in ((2 * math.pi * i / 40, 1.52 + .07 * math.sin(i * 1.9) + .05 * math.sin(i * .7)) for i in range(40))]
    for i, (sx, sy) in enumerate(sitios):
        if i in falta:
            continue
        c = lleno
        for j, (qx, qy) in enumerate(sitios):                   # celda del mosaico: la losa se partió en trozos irregulares
            if j == i or not c:
                continue
            nx, ny = qx - sx, qy - sy
            L = math.hypot(nx, ny)
            k = ((qx * qx + qy * qy) - (sx * sx + sy * sy)) / 2 - L * r.uniform(.008, .030)
            g = []
            for p, q in zip(c, c[1:] + c[:1]):
                u, v = nx * p[0] + ny * p[1] - k, nx * q[0] + ny * q[1] - k
                if u <= 0:
                    g.append(p)
                if u * v < 0:
                    g.append((p[0] + (q[0] - p[0]) * u / (u - v), p[1] + (q[1] - p[1]) * u / (u - v)))
            c = g
        if len(c) < 3 or abs(b.area(c)) < .03:
            continue
        cx, cy = sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
        d, am = math.hypot(cx, cy), math.atan2(cy, cx)
        c = _dentado([(u - cx, v - cy) for u, v in c], r)
        g, t, m = r.uniform(-.10, .16), r.uniform(-.09, .09), rumbo(am)
        dob = lambda u, v, g=g, t=t, m=m: (u, v, g * (u * m[0] + v * m[1]) + t * (v * m[0] - u * m[1]) + .5 * max(0, u * m[0] + v * m[1] - .20) ** 2)  # noqa: E731
        _losa(B, c, (PIE[0] - cx, y0 + .70 + cy, PIE[1] - .150 - r.uniform(0, .035)), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), AZ(), dob)


def _caida(B, PL, r, x, z, a, c, tinte, ladea=.1, vuelta=False, grueso=.045):
    """Trozo suelto apoyado en el suelo, algo ladeado; vuelta: con la granza hacia arriba."""
    y = float(PL.altura(x, z))
    d = .12
    gx, gz = (float(PL.altura(x + d, z)) - float(PL.altura(x - d, z))) / (2 * d), (float(PL.altura(x, z + d)) - float(PL.altura(x, z - d))) / (2 * d)
    t = r.uniform(0, 6.28)
    N = b.geo.v_norm((-gx + ladea * math.cos(t), 1.0, -gz + ladea * math.sin(t)))
    U = b.geo.v_norm(tuple(np.cross(N, (math.sin(t * 1.7), 0, math.cos(t * 1.7)))))
    W = tuple(np.cross(N, U))
    k = r.choice((4, 5, 5, 6))
    p = [(a * r.uniform(.75, 1.12) * math.cos(2 * math.pi * (i + r.uniform(-.2, .2)) / k), c * r.uniform(.75, 1.12) * math.sin(2 * math.pi * (i + r.uniform(-.2, .2)) / k)) for i in range(k)]
    p = _dentado(p, r, .08 if a > .1 else .05, .008 if a > .1 else .003)
    alza = ladea * min(a, c) * .55
    if vuelta:                                                  # la cara buena mira abajo; encima, la granza con tierra
        O = _v((x, y + alza + .002, z), 0, ARRIBA)
        _losa(B, p, O, U, tuple(-v for v in W), tinte, None, grueso, paso=.14, reves=(.085, .074, .064, .6))
    else:
        _losa(B, p, (x, y + alza + grueso * .85, z), U, W, tinte, None, grueso, paso=.14)


def _grietas(B, PL):
    """Rajas que salen de las esquinas de la rotura."""
    r = b.azar('grietas')
    for x, z in ESQUINAS:
        g = math.atan2(z - HOYO[1], x - HOYO[0]) + r.uniform(-.4, .4)
        n = r.choice((4, 6, 9, 12))
        L = [(x, z)]
        for _ in range(n):
            g += r.uniform(-.55, .55)
            L.append((L[-1][0] + math.cos(g) * .12, L[-1][1] + math.sin(g) * .12))
        k = max(2, n // 2)
        PL._tira(B, L[:k + 1], .013, .0032, 'flat', (.030, .032, .035, .95))
        PL._tira(B, L[k:], .006, .0032, 'flat', (.045, .05, .055, .95))


# ------------------------------------------------------------------------------------------------ olas de goma que salen a la acera
OLAS = [                                                        # contorno de la ola y rizos de encima (eje, ancho, color)
    ([(14.9, -10.3), (16.4, -9.75), (18.2, -9.2), (20.2, -9.9), (22.4, -11.3), (24.4, -12.05), (25.3, -11.2), (25.1, -9.4), (24.7, -7.6), (23.4, -6.9), (21.4, -7.3), (19.4, -6.6), (17.4, -4.9), (14.6, -4.0)],
     [([(15.3, -7.6), (17.6, -7.4), (19.8, -8.3), (22.2, -9.6), (24.3, -10.1)], .85, 'HONDO'), ([(17.0, -6.2), (19.4, -7.4), (21.8, -8.4), (23.9, -8.5)], .42, 'CLARO')]),
    ([(14.3, -2.9), (16.4, -3.0), (18.4, -2.3), (20.3, -2.5), (20.85, -1.6), (20.2, -.7), (18.3, -.35), (16.2, -.6), (14.1, .6)], [([(14.6, -1.4), (16.8, -1.6), (18.8, -1.3), (20.1, -1.6)], .45, 'HONDO')]),
    ([(16.2, -18.7), (18.8, -18.3), (21.4, -17.5), (23.9, -16.6), (26.0, -16.4), (26.5, -15.3), (25.2, -14.3), (23.0, -14.6), (20.8, -16.1), (18.7, -16.7), (16.3, -16.4)],
     [([(16.6, -17.6), (19.4, -17.4), (22.2, -16.2), (24.8, -15.5)], .55, 'HONDO')]),
]
GOTAS = [(23.3, -13.0, .42, 'AZUL'), (25.0, -13.1, .27, 'CLARO'), (22.2, -13.35, .20, 'HONDO'), (24.2, -13.75, .14, 'AZUL'), (20.1, -12.0, .30, 'AZUL'), (20.6, -12.9, .17, 'CLARO'), (26.6, -13.6, .20, 'HONDO'),
         (20.35, .55, .28, 'AZUL'), (20.75, 1.45, .18, 'HONDO'), (20.4, 2.2, .12, 'CLARO'), (16.0, -12.6, .26, 'HONDO'), (15.9, -13.5, .16, 'AZUL'), (19.7, -4.6, .30, 'AZUL'), (19.1, -3.9, .16, 'CLARO')]


def desgaste(B, cota):
    """Pisadas y polvo sobre las olas de la acera, como en la plaza (mapa de desgaste)."""
    r = b.azar('olas', 'mugre')
    for cont, _ in OLAS:
        for _ in range(7):
            x, z = r.choice(cont)
            x, z = x + r.uniform(-1, 1), z + r.uniform(-.8, .8)
            B.wear.append(dict(t='dirt', p=(x, z), r=(r.uniform(.5, 1.4), r.uniform(.25, .6)), yaw=r.uniform(-.5, .5), k=r.uniform(.35, .7), s=r.randrange(1 << 20), y=float(cota(x, z))))


def _olas(B, PL):
    """Goma vertida en capa fina sobre la acera: el azul de la plaza se ve desde la avenida por las tres entradas."""
    M, n = manto(B), 0
    capas = [(PL.curva(c, .4), [(PL.franja(e, lambda t, w=w: w * (.15 + .85 * math.sin(math.pi * min(1, max(0, t))) ** .6), .4), getattr(PL, k)) for e, w, k in z], PL.AZUL) for c, z in OLAS]
    capas += [([(x + q * math.cos(2 * math.pi * i / 36), z + q * math.sin(2 * math.pi * i / 36)) for i in range(36)], [], getattr(PL, k)) for x, z, q, k in GOTAS]
    for cont, rizos, color in capas:
        if b.area(cont) < 0:
            cont = cont[::-1]
        ar = [(p, q) for f, _ in rizos for p, q in zip(f, f[1:] + f[:1])]
        xs, zs = [p[0] for p in cont], [p[1] for p in cont]
        g = [(x, z) for x in np.arange(min(xs) + .6, max(xs), 1.3) for z in np.arange(min(zs) + .6, max(zs), 1.3) if b.dentro_anillos([cont], x, z) and float(PL._dist(cont, x, z)) > .3]
        g = [p for p in g if all(float(PL._dist(f, *p)) > .25 for f, _ in rizos)]
        P, T = b.triangula([cont], g, ar)
        ref = float(np.median([y for y in (M.cota(*p) for p in cont[::6]) if y is not None]))
        ix, V, F, C, Nn = {}, [], [], [], {}
        for t in T:
            tri = [P[i] for i in t]
            c = (sum(p[0] for p in tri) / 3, sum(p[1] for p in tri) / 3)
            col = color
            for f, k in rizos:
                if b.dentro_anillos([f], *c):
                    col = k
            if b.area(tri) < 0:
                tri = tri[::-1]
            for i, f in M.tiende(tri, ref, .6):
                o = []
                for p in f:
                    k = (round(p[0], 3), round(p[2], 3), col)
                    if k not in ix:
                        ix[k] = len(V)
                        V.append((p[0], p[1] + .011, p[2]))
                        Nn[ix[k]] = np.zeros(3)
                        C.append(PL.tono(col, p[0], p[2]))
                    if not o or o[-1] != ix[k]:
                        o.append(ix[k])
                if len(o) > 1 and o[0] == o[-1]:
                    o.pop()
                if len(set(o)) < 3:
                    continue
                o = o if b.geo.poly_normal([V[v] for v in o])[1] > 0 else o[::-1]
                for v in o:
                    Nn[v] += M.N[i]
                F.append(tuple(o))
        if not F:
            print('[ja_temporal] una ola de goma se ha quedado sin suelo debajo:', cont[0])
            continue
        N = [tuple(map(float, Nn[i] / max(1e-9, np.linalg.norm(Nn[i])))) for i in range(len(V))]
        from . import ja_crater as CR
        for celda in {b.geo.cell_of(V[f[0]][0], V[f[0]][2]) for f in F}:
            CR.malla_c(B, 'mp_caucho', V, [f for f in F if b.geo.cell_of(V[f[0]][0], V[f[0]][2]) == celda], [(p[0], -p[2]) for p in V], C, 'lm', True, N, celda)
        # canto: lo que solo es de un polígono, en planta
        pl = lambda i: (round(V[i][0], 3), round(V[i][2], 3))  # noqa: E731, B023
        veces = {}
        for f in F:
            for p, q in zip(f, f[1:] + f[:1]):
                k = tuple(sorted((pl(p), pl(q))))
                veces.setdefault(k, []).append((p, q))
        for v in veces.values():
            if len(v) != 1:
                continue
            p, q = V[v[0][0]], V[v[0][1]]
            m = ((p[0] + q[0]) / 2, (p[2] + q[2]) / 2)
            if float(PL._dist(cont, *m)) > .012 or math.dist(p, q) < 1e-4:
                continue
            L = math.hypot(q[0] - p[0], q[2] - p[2])
            o = ((q[2] - p[2]) / L, -(q[0] - p[0]) / L)
            if b.dentro_anillos([cont], m[0] + o[0] * .02, m[1] + o[1] * .02):
                o = (-o[0], -o[1])
            d = lambda w: (w[0] + o[0] * .016, w[1] - .014, w[2] + o[1] * .016)  # noqa: E731, B023
            f = [p, q, d(q), d(p)]
            f = f if b.geo.poly_normal(f)[1] > 0 else f[::-1]
            B.quad_uv('mp_caucho', f, [(w[0], -w[2]) for w in f], tuple(v_ * .8 for v_ in C[v[0][0]][:3]) + (.6,), 'vc')
        n += len(F)
    return n


# ------------------------------------------------------------------------------------------------ veletas de peces
VELETAS = [(16.55, -9.62, 4.95, 0), (20.55, -2.75, 4.55, 1), (16.75, -16.35, 4.75, 2)]                # x, z, alto, tanda


def _veletas(B, PL):
    """Mástil fino con tres peces recortados, a más de tres metros: señala las entradas y asoma por encima de los setos. No para balas."""
    from . import ja_torre as T
    for x, z, h, k in VELETAS:
        y = manto(B).cota(x, z)
        y = float(PL.altura(x, z)) if y is None else y
        B.cylinder('flat', (x, y - .05, z), .038, h + .05, 12, T.GRIS, 'vc', (False, False))
        B.cylinder('flat', (x, y + h, z), .038, .05, 12, T.GRIS2, 'vc', (False, True), .012)
        B.cylinder('flat', (x, y, z), .115, .014, 16, T.GRIS2, 'vc', (False, True))
        B.cylinder('flat', (x, y + .014, z), .050, .05, 12, T.GRIS2, 'vc', (False, True), .039)
        for i in range(4):
            a = .78 + i * math.pi / 2
            B.cylinder('flat', (x + .085 * math.cos(a), y + .014, z + .085 * math.sin(a)), .010, .014, 6, T.INOX, 'vc')
        for i, (v, e, g, col, raya, alto) in enumerate((((-.48, 1.10, .35, T.NARANJA, T.BLANCO, False), (-1.02, .88, -.55, T.CELESTE, T.AZUL, True), (-1.52, .74, 1.1, T.AMA, T.NARANJA, False)),
                                                        ((-.46, .96, -.35, T.AMA, T.NARANJA, True), (-.98, 1.00, .75, T.NARANJA, T.AMA, False), (-1.48, .66, -.2, T.CELESTE, T.AZUL, False)),
                                                        ((-.47, 1.04, .10, T.CELESTE, T.AZUL, False), (-1.00, .84, -.9, T.NARANJA, T.BLANCO, True), (-1.50, .74, .6, T.AMA, T.NARANJA, False)))[k]):
            g += math.pi / 2 + .12                              # de cara a la avenida y a la plaza
            c, s = math.cos(g), math.sin(g)
            yy = y + h + v
            B.cylinder('flat', (x, yy - .035, z), .046, .07, 12, T.GRIS2, 'vc', (True, True))
            lado = 1 if i % 2 == 0 else -1                      # el pez sale a un lado y otro del mástil
            u0 = lado * .60 * e
            for cara in (1, -1):
                fr = Frame((x, yy, z), (c * cara, 0, -s * cara), (0, 1, 0), (s * cara, 0, c * cara))
                T.pez(B, fr, u0 * cara, 0, .012, e, .0, col, raya, alto, espejo=(lado * cara < 0), mat='flat')
            B.tube('flat', [(x, yy, z), (x + c * lado * .30 * e, yy, z - s * lado * .30 * e)], .012, 6, T.GRIS2)
        B.collider_obox((x, y, z), (.09, h, .09), 0, 'metal', shoot=False)


# ------------------------------------------------------------------------------------------------ todo
def construir(B, ctx, alcorque):
    from . import ja_crater as CR
    from . import ja_plaza as PL
    t0 = B.tri_count
    _MANTO[:] = [None, None]
    cuenta = {}

    def mide(nombre, f, *a):
        t = B.tri_count
        v = f(*a)
        cuenta[nombre] = B.tri_count - t
        return v
    mide('goma rota', _goma_rota, B, PL)
    mide('grietas', _grietas, B, PL)
    r = b.azar('terrones')
    for a, k, e in ((.35, .62, 1.0), (1.25, .55, 1.1), (2.3, .60, 1.0), (2.95, .78, .9), (1.75, 1.22, .8), (.95, 1.35, .62), (2.7, 1.5, .55)):
        x, z = HOYO[0] + HOYO[2] * k * math.cos(a), HOYO[1] + HOYO[3] * k * math.sin(a)
        d = .3
        gx, gz = (float(PL.altura(x + d, z)) - float(PL.altura(x - d, z))) / (2 * d), (float(PL.altura(x, z + d)) - float(PL.altura(x, z - d))) / (2 * d)
        ctx.prop('mp_terrones', x, z, r.uniform(0, 6.28), y=float(PL.altura(x, z)), dy=-.01, escala=e, up=[round(v, 4) for v in b.geo.v_norm((-gx, 1.0, -gz))], nocol=True)
    manto(B, True)
    mide('olas', _olas, B, PL)
    manto(B, True)
    mide('veletas', _veletas, B, PL)
    n = mide('pinaza', _arrastre, B, PL, CR, alcorque)
    print(f'[ja_temporal] {n} calcas de pinaza; triángulos: {cuenta}, {B.tri_count - t0} en total')
