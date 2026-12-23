# Battle de Barrio - ropa del soldado con patrón y simulación de tela (camisa de combate y pantalón cargo).
#
# La prenda es una malla de cuadros estructurada (tubos con bocamangas y entrepierna bien resueltas). Cada cuadro sabe a
# qué pieza del patrón pertenece y su UV son las coordenadas del patrón: la densa que se simula y la baja del juego comparten
# parámetro, así que normales, desplazamientos y pesos se pasan de una a otra sin proyectar rayos.
#
# Aquí: topología, membrana inicial alrededor del cuerpo, forma de reposo (medidas de la ropa), subdivisión y utilidades.
# La simulación está en hs_tela_sim.py y el resultado listo para el juego en hs_outfit.py.
import os, sys, math, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hs_fields as HF

# ------------------------------------------------------------------ medidas (m)
CINTURA_Z = 1.072          # borde de arriba de la pretina
HEM_Z = 0.212              # goma del bajo, sobre la caña de la bota
N_PIERNA, Q_TIRO = 40, 8   # columnas del tubo de la pierna; las Q del tiro son comunes a las dos perneras
FILAS_CADERA, FILAS_PIERNA = 16, 48
T_TRONCO, FILAS_TRONCO = 56, 28
SISA_A, SISA_B = 8, 8      # la bocamanga es un hueco de A columnas x B filas en la rejilla del tronco
FILA_SISA = 4              # fila del tronco (desde el cuello) donde empieza el hueco
FILAS_MANGA = 40
FILAS_CUELLO = 4
COL_MANGA = 4              # la manga es de dos piezas: inferior (columnas ±4 desde la axila) y superior
CAMISA_Z = 1.005           # bajo de la camisa, por dentro de la pretina
PUNO_T = 0.955             # el puño acaba en este punto del antebrazo

# piezas del patrón (id de isla)
PIEZAS = ['pant_del_l', 'pant_tra_l', 'pant_del_r', 'pant_tra_r', 'manga_sup_l', 'manga_inf_l', 'manga_sup_r', 'manga_inf_r',
          'camisa_del', 'camisa_tra', 'cuello', 'pretina']


def suave(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


class Malla:
    """Malla de cuadros con id de pieza por cara y coordenadas de rejilla por esquina."""

    def __init__(self):
        self.P = []            # posiciones
        self.F = []            # cuadros (4 índices)
        self.pieza = []        # id de pieza por cuadro
        self.tag = []          # parte ('cadera', 'pierna_l'...) por vértice
        self.g = {}            # rejillas de índices con nombre

    def v(self, p, tag):
        self.P.append(np.asarray(p, float))
        self.tag.append(tag)
        return len(self.P) - 1

    def q(self, a, b, c, d, pieza, flip=False):
        self.F.append((a, d, c, b) if flip else (a, b, c, d))
        self.pieza.append(PIEZAS.index(pieza))

    def fin(self):
        self.P = np.array(self.P)
        self.F = np.array(self.F, dtype=np.int64)
        self.pieza = np.array(self.pieza, dtype=np.int64)
        self.tag = np.array(self.tag)
        return self


# ------------------------------------------------------------------ topología + posiciones de partida (holgadas)
def pantalon(sk):
    M = Malla()
    O = N_PIERNA - Q_TIRO
    R = FILAS_CADERA
    cy = sk.pelvis[1] - 0.012
    crz = float(sk.leg['l'][0][2]) - 0.135                    # altura del tiro
    cad = np.zeros((R + 1, 2 * O), dtype=np.int64)
    for r in range(R + 1):
        t = r / R
        z = CINTURA_Z + (crz + 0.035 - CINTURA_Z) * t
        ax, ay = 0.165 + 0.055 * suave(0, 0.6, t), 0.125 + 0.03 * suave(0, 0.6, t)
        for c in range(2 * O):
            th = math.pi * c / O
            cad[r, c] = M.v((math.sin(th) * ax, cy - math.cos(th) * ay, z), 'cadera')
    F, B = cad[R, 0], cad[R, O]
    tiro = []                                                  # de atrás hacia delante, por debajo
    for j in range(1, Q_TIRO):
        t = j / Q_TIRO
        y = (1 - t) * (cy + 0.14) + t * (cy - 0.14)
        tiro.append(M.v((0, y, crz - 0.01 - 0.02 * math.sin(math.pi * t)), 'tiro'))
    M.g['cadera'], M.g['tiro'] = cad, np.array(tiro)
    for lado, sgn in (('l', 1), ('r', -1)):
        Hp, K, A, _ = [np.array(p) for p in sk.leg[lado]]
        g = np.zeros((FILAS_PIERNA + 1, N_PIERNA), dtype=np.int64)
        g[0, :O + 1] = [cad[R, (sgn * k) % (2 * O)] for k in range(O + 1)]
        g[0, O + 1:] = tiro
        top = np.array([0.105 * sgn, cy, crz])
        for r in range(1, FILAS_PIERNA + 1):
            t = r / FILAS_PIERNA
            z = crz + (HEM_Z - crz) * t
            u = np.interp(z, [A[2], K[2], crz], [0, 1, 2])
            c0 = A + (K - A) * u if u < 1 else K + (top - K) * (u - 1)
            rad = np.interp(z, [HEM_Z, 0.35, K[2], crz], [0.07, 0.085, 0.09, 0.125])
            for k in range(N_PIERNA):
                # k = 0 delante-dentro (F), O atrás-dentro (B); la cara interna ocupa Q columnas
                a = np.interp(k, [0, O / 2, O, N_PIERNA], [math.radians(-32), math.radians(90), math.radians(212), math.radians(328)])
                x = c0[0] + sgn * math.sin(a) * rad
                x = sgn * max(sgn * x, 0.002)
                g[r, k] = M.v((x, c0[1] - math.cos(a) * rad, z), 'pierna_' + lado)
        M.g['pierna_' + lado] = g
        for r in range(FILAS_PIERNA):
            for k in range(N_PIERNA):
                k1 = (k + 1) % N_PIERNA
                pz = ('pant_del_' if (k < O // 2 or k >= O + Q_TIRO // 2) else 'pant_tra_') + lado
                M.q(g[r, k], g[r + 1, k], g[r + 1, k1], g[r, k1], pz, flip=sgn < 0)
    for r in range(R):
        for c in range(2 * O):
            c1 = (c + 1) % (2 * O)
            m = c if c < O else 2 * O - 1 - c
            pz = ('pant_del_' if m < O // 2 else 'pant_tra_') + ('l' if c < O else 'r')
            if r < 4:
                pz = 'pretina'
            M.q(cad[r, c], cad[r + 1, c], cad[r + 1, c1], cad[r, c1], pz)
    M.bordes = dict(cintura=cad[0], bajo_l=M.g['pierna_l'][-1], bajo_r=M.g['pierna_r'][-1])
    return M.fin()


def camisa(sk, neck_z):
    M = Malla()
    T, Rn = T_TRONCO, FILAS_TRONCO
    cyp, cys, cyn = sk.pelvis[1], sk.spine3[1], sk.neck[1]
    A = np.array(sk.arm['l'][0])
    g = np.zeros((Rn + 1, T), dtype=np.int64)
    for r in range(Rn + 1):
        for c in range(T):
            th = 2 * math.pi * c / T
            if r <= FILA_SISA:                                 # del cuello al hombro
                t = r / FILA_SISA
                ax, ay = 0.066 + (0.195 - 0.066) * t, 0.072 + (0.105 - 0.072) * t
                z = neck_z + 0.012 - 0.02 * math.cos(th) + (A[2] + 0.055 - neck_z - 0.01) * t ** 1.3
                cy = cyn + (cys - 0.01 - cyn) * t
            else:
                t = (r - FILA_SISA) / (Rn - FILA_SISA)
                ax, ay = 0.215 - 0.03 * t, 0.15 - 0.015 * t
                z = A[2] + 0.045 + (CAMISA_Z - A[2] - 0.045) * t
                cy = cys + (cyp - cys) * t - 0.01
            g[r, c] = M.v((math.sin(th) * ax, cy - math.cos(th) * ay, z), 'tronco')
    M.g['tronco'] = g
    muertos = set()
    r0, r1 = FILA_SISA, FILA_SISA + SISA_B
    for lado, sgn in (('l', 1), ('r', -1)):
        cl = T // 4 if sgn > 0 else 3 * T // 4
        c0, c1 = cl - SISA_A // 2, cl + SISA_A // 2
        for r in range(r0 + 1, r1):
            for c in range(c0 + 1, c1):
                muertos.add(int(g[r, c]))
        # anillo de la sisa: desde la axila (abajo, centro), por delante hacia arriba y por detrás hacia abajo
        fr, bk = (c0, c1) if sgn > 0 else (c1, c0)
        stp = 1 if bk > fr else -1
        an = [(r1, c) for c in range(cl, fr, -stp)] + [(r, fr) for r in range(r1, r0, -1)] + \
             [(r0, c) for c in range(fr, bk, stp)] + [(r, bk) for r in range(r0, r1)] + [(r1, c) for c in range(bk, cl, -stp)]
        anillo = [int(g[p]) for p in an]
        N = len(anillo)
        Up, E, H, _ = [np.array(p) for p in sk.arm[lado]]
        S = FILAS_MANGA
        m = np.zeros((S + 1, N), dtype=np.int64)
        m[0] = anillo
        dU, dL = E - Up, H - E
        Lu, Ll = np.linalg.norm(dU), np.linalg.norm(dL)
        fin = Lu + Ll * PUNO_T
        # posiciones de la sisa: aro alrededor del hombro
        arriba0 = np.array([0, 0, 1.0])
        for k in range(N):
            a = 2 * math.pi * k / N                             # 0 abajo, 90° delante, 180° arriba
            ax = dU / Lu
            up = arriba0 - ax * ax[2]
            up /= np.linalg.norm(up)
            fw = np.array([0, -1.0, 0]) - ax * (-ax[1])
            fw -= up * (fw @ up)
            fw /= np.linalg.norm(fw)
            c = Up + ax * 0.01 + np.array([-0.012 * sgn, 0.0, -0.012])
            M.P[m[0, k]] = c + (-math.cos(a) * up * 0.088 + math.sin(a) * fw * 0.08)
        for j in range(1, S + 1):
            s = 0.02 + (fin - 0.02) * j / S
            if s < Lu:
                c, ax = Up + dU * s / Lu, dU / Lu
            else:
                c, ax = E + dL * (s - Lu) / Ll, dL / Ll
            w = suave(Lu - 0.05, Lu + 0.05, s)                  # gira el marco poco a poco en el codo
            ax = dU / Lu * (1 - w) + dL / Ll * w
            ax /= np.linalg.norm(ax)
            up = arriba0 - ax * ax[2]
            up /= np.linalg.norm(up)
            fw = np.array([0, -1.0, 0]) + ax * ax[1]
            fw -= up * (fw @ up)
            fw /= np.linalg.norm(fw)
            rad = np.interp(s, [0, 0.06, Lu, Lu + 0.1, fin], [0.088, 0.085, 0.066, 0.062, 0.042])
            for k in range(N):
                a = 2 * math.pi * k / N
                m[j, k] = M.v(c + (-math.cos(a) * up + math.sin(a) * fw) * rad, 'manga_' + lado)
        M.g['manga_' + lado] = m
        for j in range(S):
            for k in range(N):
                k1 = (k + 1) % N
                pz = ('manga_inf_' if (k < COL_MANGA or k >= N - COL_MANGA) else 'manga_sup_') + lado
                M.q(m[j, k], m[j + 1, k], m[j + 1, k1], m[j, k1], pz, flip=sgn < 0)
    huecos = {}
    for lado, sgn in (('l', 1), ('r', -1)):
        cl = T // 4 if sgn > 0 else 3 * T // 4
        huecos[lado] = (cl - SISA_A // 2, cl + SISA_A // 2)
    for r in range(Rn):
        for c in range(T):
            if any(r0 <= r < r1 and a <= c < b for a, b in huecos.values()):
                continue
            c1 = (c + 1) % T
            pz = 'camisa_del' if (c < T // 4 or c >= 3 * T // 4) else 'camisa_tra'
            M.q(g[r, c], g[r + 1, c], g[r + 1, c1], g[r, c1], pz)
    # cuello alto: sale de la fila 0
    cu = np.zeros((FILAS_CUELLO + 1, T), dtype=np.int64)
    cu[0] = g[0]
    for r in range(1, FILAS_CUELLO + 1):
        for c in range(T):
            th = 2 * math.pi * c / T
            t = r / FILAS_CUELLO
            cu[r, c] = M.v((math.sin(th) * 0.066, cyn - 0.012 * t - math.cos(th) * 0.072,
                            neck_z + 0.012 - 0.02 * math.cos(th) + 0.046 * t), 'cuello')
    M.g['cuello'] = cu
    for r in range(FILAS_CUELLO):
        for c in range(T):
            c1 = (c + 1) % T
            M.q(cu[r + 1, c], cu[r, c], cu[r, c1], cu[r + 1, c1], 'cuello')
    M.fin()
    # quitar los vértices interiores de los huecos
    vivos = np.array([i not in muertos for i in range(len(M.P))])
    nuevo = np.cumsum(vivos) - 1
    M.P, M.tag = M.P[vivos], M.tag[vivos]
    M.F = nuevo[M.F]
    M.g = {k: np.where(vivos[v], nuevo[v], -1) for k, v in M.g.items()}
    M.bordes = dict(bajo=M.g['tronco'][-1], puno_l=M.g['manga_l'][-1], puno_r=M.g['manga_r'][-1], cuello=M.g['cuello'][-1])
    return M


# ------------------------------------------------------------------ operaciones sobre la malla
def aristas(F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]])
    e.sort(axis=1)
    return np.unique(e, axis=0)


def laplaciano(P, E, grado=None):
    acc = np.zeros_like(P)
    np.add.at(acc, E[:, 0], P[E[:, 1]])
    np.add.at(acc, E[:, 1], P[E[:, 0]])
    if grado is None:
        grado = np.bincount(E.ravel(), minlength=len(P))
    return acc / np.maximum(grado, 1)[:, None]


def normales(P, F):
    """Normales de vértice (media de las normales de cuadro ponderadas por área)."""
    d1, d2 = P[F[:, 2]] - P[F[:, 0]], P[F[:, 3]] - P[F[:, 1]]
    n = np.cross(d1, d2)
    N = np.zeros_like(P)
    for k in range(4):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def subdividir(F, nv, k):
    """Subdivide cada cuadro en k x k. Devuelve (F_densa, (idx, w)): cada vértice denso = combinación bilineal de 4 bajos;
    los nv primeros vértices densos son los bajos. Además cara baja y (s, t) de cada cuadro denso (esquina 0)."""
    clave = {}
    idx = [[i, i, i, i] for i in range(nv)]
    w = [[1.0, 0, 0, 0] for _ in range(nv)]
    FD = []
    for q in F:
        a, b, c, d = map(int, q)
        loc = np.zeros((k + 1, k + 1), dtype=np.int64)
        for i in range(k + 1):                # i: a→b ; j: a→d
            for j in range(k + 1):
                s, t = i / k, j / k
                if i in (0, k) and j in (0, k):
                    loc[i, j] = {(0, 0): a, (k, 0): b, (k, k): c, (0, k): d}[(i, j)]
                    continue
                if j == 0:
                    key = (a, b, i) if a < b else (b, a, k - i)
                elif j == k:
                    key = (d, c, i) if d < c else (c, d, k - i)
                elif i == 0:
                    key = (a, d, j) if a < d else (d, a, k - j)
                elif i == k:
                    key = (b, c, j) if b < c else (c, b, k - j)
                else:
                    key = None
                if key is not None and key in clave:
                    loc[i, j] = clave[key]
                    continue
                n = len(idx)
                idx.append([a, b, c, d])
                w.append([(1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t])
                loc[i, j] = n
                if key is not None:
                    clave[key] = n
        for i in range(k):
            for j in range(k):
                FD.append((loc[i, j], loc[i + 1, j], loc[i + 1, j + 1], loc[i, j + 1]))
    return np.array(FD, dtype=np.int64), (np.array(idx, dtype=np.int64), np.array(w))


def subir(V, mapa):
    idx, w = mapa
    return (V[idx] * (w if V.ndim == 1 else w[..., None])).sum(axis=1)


def suavizar_cc(P, F, pasos=1):
    """Un suavizado tipo Catmull-Clark sobre la malla ya subdividida (quita las facetas de la interpolación bilineal)."""
    E = aristas(F)
    for _ in range(pasos):
        P = P + 0.5 * (laplaciano(P, E) - P)
        P = P - 0.52 * (laplaciano(P, E) - P)
    return P


def densa(F0, nv, k):
    """Malla anidada: k = 1, 2, 4 (mitades sucesivas); los vértices de cada nivel son los primeros del siguiente.
    Devuelve (F, mapa a la baja, [(F del nivel, nv del nivel, mapa desde el anterior)])."""
    F, n = F0, nv
    niveles = []
    idx = np.repeat(np.arange(nv)[:, None], 4, 1)
    w = np.zeros((nv, 4))
    w[:, 0] = 1
    total = [(idx, w)]
    c = 1
    while c < k:
        F, m = subdividir(F, n, 2)
        niveles.append((F, len(m[0]), m))
        n = len(m[0])
        c *= 2
    return F, niveles


def subir_niveles(V, niveles, suaviza=True):
    for F, n, m in niveles:
        V = subir(V, m)
        if suaviza:
            V = suavizar_cc(V, F, 1)
    return V


def lineas(g, cerrada):
    """Filas y columnas de una rejilla de índices como listas de vértices consecutivos (cerrada: anillos)."""
    out = []
    for r in range(len(g)):
        out.append((g[r], cerrada))
    for c in range(g.shape[1]):
        out.append((g[:, c], False))
    return out


# ------------------------------------------------------------------ patrón plano
def desplegar(X, qq, pasos=1500, ini=None, gira=True):
    """Extiende en el plano una pieza de cuadros: la despliega cuadro a cuadro desde `ini` y la relaja hasta respetar los
    largos. Los cuadros van (a, b, c, d) con a→b hacia abajo (hilo) y a→d hacia la derecha. Devuelve UV (m) e informe."""
    uv = np.zeros((len(X), 2))
    hecho = np.zeros(len(X), bool)
    ve = {}
    for i, f in enumerate(qq):
        for k in range(4):
            ve.setdefault(tuple(sorted((f[k], f[(k + 1) % 4]))), []).append(i)
    ini = len(qq) // 2 if ini is None else ini
    visto, cola = {ini}, [ini]

    def moldes(h):
        l1 = 0.5 * (np.linalg.norm(X[h[1]] - X[h[0]]) + np.linalg.norm(X[h[2]] - X[h[3]]))
        l2 = 0.5 * (np.linalg.norm(X[h[3]] - X[h[0]]) + np.linalg.norm(X[h[2]] - X[h[1]]))
        return np.array([(0, 0), (0, -l1), (l2, -l1), (l2, 0)])
    uv[qq[ini]] = moldes(qq[ini])
    hecho[qq[ini]] = True
    while cola:
        i = cola.pop(0)
        f = qq[i]
        for k in range(4):
            for j in ve[tuple(sorted((f[k], f[(k + 1) % 4])))]:
                if j in visto:
                    continue
                visto.add(j)
                cola.append(j)
                h = qq[j]
                m = moldes(h)
                ks = [c for c in range(4) if hecho[h[c]]]
                # giro local: el molde se orienta con las esquinas ya puestas
                if gira and len(ks) >= 2:
                    a, b = uv[h[ks]], m[ks]
                    a0, b0 = a - a.mean(0), b - b.mean(0)
                    an = math.atan2((b0[:, 0] * a0[:, 1] - b0[:, 1] * a0[:, 0]).sum(), (b0 * a0).sum())
                    c, s = math.cos(an), math.sin(an)
                    m = m @ np.array([[c, s], [-s, c]])
                base = np.mean([uv[h[c]] - m[c] for c in ks], axis=0)
                for c in range(4):
                    if not hecho[h[c]]:
                        uv[h[c]] = base + m[c]
                        hecho[h[c]] = True
    e = np.concatenate([qq[:, [0, 1]], qq[:, [1, 2]], qq[:, [2, 3]], qq[:, [3, 0]], qq[:, [0, 2]], qq[:, [1, 3]]])
    e.sort(axis=1)
    e = np.unique(e, axis=0)
    L = np.linalg.norm(X[e[:, 0]] - X[e[:, 1]], axis=1)
    gr = np.bincount(e.ravel(), minlength=len(X))[:, None]

    def relaja(uv, pasos, w=1.6):
        for _ in range(pasos):
            d = uv[e[:, 0]] - uv[e[:, 1]]
            l = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
            c = d * (0.5 * (l - L) / l)[:, None]
            ac = np.stack([np.bincount(e[:, 1], c[:, k], len(X)) - np.bincount(e[:, 0], c[:, k], len(X)) for k in (0, 1)], 1)
            uv = uv + w * ac / gr
        return uv

    def vueltos(uv):
        q = uv[qq]
        s1 = [(q[:, (k + 1) % 4, 0] - q[:, k, 0]) * (q[:, k - 1, 1] - q[:, k, 1]) - (q[:, (k + 1) % 4, 1] - q[:, k, 1]) * (q[:, k - 1, 0] - q[:, k, 0]) for k in range(4)]
        s1 = np.array(s1)
        return (s1 * np.sign(np.median(s1)) <= 0).any(0)
    uv = relaja(uv, pasos)
    # cuadros doblados: se alisa su vecindad (media de los vecinos) y se vuelve a relajar
    ar_ = np.concatenate([qq[:, [0, 1]], qq[:, [1, 2]], qq[:, [2, 3]], qq[:, [3, 0]]])
    ar_.sort(axis=1)
    ar_, cu = np.unique(ar_, axis=0, return_counts=True)
    borde = np.zeros(len(X), bool)
    borde[ar_[cu == 1].ravel()] = True
    gl = np.bincount(ar_.ravel(), minlength=len(X))
    for vuelta in range(8):
        mal = vueltos(uv)
        if not mal.any():
            break
        z = np.zeros(len(X), bool)
        z[qq[mal].ravel()] = True
        for _ in range(4 + vuelta):
            t = z[ar_].any(1)
            z[ar_[t].ravel()] = True
        z &= ~borde
        for _ in range(250):
            m = np.stack([np.bincount(ar_[:, 0], uv[ar_[:, 1], k], len(X)) + np.bincount(ar_[:, 1], uv[ar_[:, 0], k], len(X)) for k in (0, 1)], 1) / gl[:, None]
            uv[z] = m[z]
        uv = relaja(uv, 900, 0.8)
    d = np.linalg.norm(uv[e[:, 0]] - uv[e[:, 1]], axis=1) / L
    m = (uv[qq[:, 1]] - uv[qq[:, 0]]).mean(0)                      # las columnas (hilo) apuntan hacia -v
    an = -math.pi / 2 - math.atan2(m[1], m[0])
    c, s = math.cos(an), math.sin(an)
    uv = uv @ np.array([[c, s], [-s, c]])
    x1, x2 = uv[qq[:, 1]] - uv[qq[:, 0]], uv[qq[:, 3]] - uv[qq[:, 0]]
    sg = x1[:, 0] * x2[:, 1] - x1[:, 1] * x2[:, 0]
    return uv, (float(np.quantile(d, 0.02)), float(np.quantile(d, 0.98)), int((sg < 0).sum()))
