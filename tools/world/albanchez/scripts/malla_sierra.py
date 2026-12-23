#!/usr/bin/env python3
"""Relieve de los alrededores de Albanchez y su malla, con más triángulos cuanto más cerca y más se nota cada loma.

    from malla_sierra import Relieve, malla_sierra            # numpy, sin Blender: vale dentro y fuera de él
    R = Relieve()
    y = R.altura(x, z)                                         # metros del juego: x este, z sur, y sobre el centro del mapa
    M = malla_sierra(R, hueco=(-260, -270, 260, 270))
        M['V'] (n, 3)   M['N'] (n, 3)   M['T'] (m, 3), hacia arriba   M['UV'] {'alb_sierra_cerca': (n, 2), 'alb_sierra_lejos': (n, 2)}
        M['cerca'] (m,) True si el triángulo va con alb_sierra_cerca     M['borde'] (k, 3) contorno del hueco, en orden

    python3 -I tools/world/albanchez/scripts/malla_sierra.py [--error 0.0009] [--glb salida.glb]     malla suelta de prueba

Fuentes (derived/): LiDAR de 1 m en 600 m, MDT05 en 5 km y MDT25 en 20 km, fundidos sin escalón. CC BY 4.0 scne.es y REDIAM.

La malla es un árbol de triángulos rectángulos (RTIN) sobre una rejilla de 5 m: un triángulo se parte mientras su error de altura,
visto desde el pueblo, pase de `error` radianes (0,0009 = 1,3 píxeles a 1080p con 75° de campo). No tiene grietas ni uniones en T.
Se quita lo que las lomas esconden desde cualquier sitio donde pueda estar un jugador.
"""
import json
import os
import struct
import sys

if __name__ == '__main__':
    import site
    sys.path.append(site.getusersitepackages())
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
DERIVADOS = os.path.normpath(os.path.join(AQUI, '..', 'derived'))
E0, N0, COTA = 572622.96, 4127113.45, 470.54                # centro del mapa en UTM 30N y su cota
# cuadro de terreno que cubre cada imagen: x, z de la esquina noroeste y lado (los mismos que matlib_alb_sierra.py)
MARCOS = {'alb_sierra_cerca': (-1200.46, -1199.05, 2400.0), 'alb_sierra_lejos': (-8700.46, -4750.05, 13600.0)}
# montones del LiDAR de 1 m que no son terreno (árboles y casetas sin filtrar, de 7 a 9 m de alto): x, z, radio
MONTONES = [(-101, -175, 9), (-119, -171, 9), (-115, -148, 14), (-103, -142, 11)]
# por dónde puede asomarse un jugador: todo el pueblo, de la calle a la azotea más alta
OJOS = [(x, z, h) for x in (-95, -50, 0, 50, 95) for z in (-125, -75, -25, 25, 75, 125) for h in (1.7, 11.0)] + [(-30, 100, 24.0)]


def sm(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Malla:
    """Un MDT en ASCII Grid, en metros del juego."""

    def __init__(self, nombre):
        with open(os.path.join(DERIVADOS, f'{nombre}.asc'), encoding='ascii') as f:
            cab = {k.lower(): float(v) for k, v in (f.readline().split() for _ in range(6))}
            V = np.array(f.read().split(), np.float32)
        self.nc, self.nf, self.paso = int(cab['ncols']), int(cab['nrows']), cab['cellsize']
        self.x0 = cab['xllcorner'] + self.paso / 2 - E0
        self.z0 = N0 - (cab['yllcorner'] + (self.nf - 0.5) * self.paso)
        self.V = V.reshape(self.nf, self.nc) - np.float32(COTA)

    def _eje(self, t, o, n):
        u = np.clip((np.asarray(t, float) - o) / self.paso, 0, n - 1)
        i = np.floor(u).astype(int)
        a = u - i
        w = ((1 - a) ** 3 / 6, (3 * a ** 3 - 6 * a ** 2 + 4) / 6, (-3 * a ** 3 + 3 * a ** 2 + 3 * a + 1) / 6, a ** 3 / 6)
        return [(np.clip(i + k - 1, 0, n - 1), w[k].astype(np.float32)) for k in range(4)]

    def puntos(self, x, z):
        """B-spline cúbico en puntos sueltos."""
        ex, ez = self._eje(x, self.x0, self.nc), self._eje(z, self.z0, self.nf)
        return sum(b * sum(a * self.V[j, i] for i, a in ex) for j, b in ez)

    def rejilla(self, x, z):
        """Lo mismo en el producto x × z (ejes): devuelve (len(z), len(x)). Separable, mucho más rápido."""
        A = sum(a[None, :] * self.V[:, i] for i, a in self._eje(x, self.x0, self.nc))
        return sum(b[:, None] * A[j] for j, b in self._eje(z, self.z0, self.nf))

    def borde(self, x, z):
        x1, z1 = self.x0 + (self.nc - 1) * self.paso, self.z0 + (self.nf - 1) * self.paso
        return np.minimum(np.minimum(x - self.x0, x1 - x), np.minimum(z - self.z0, z1 - z))


class Relieve:
    """LiDAR de 1 m hasta ±295 m, MDT05 hasta ±2,3 km y MDT25 hasta 10 km."""

    def __init__(self):
        medio = 'mdt05_5005m' if os.path.exists(os.path.join(DERIVADOS, 'mdt05_5005m.asc')) else 'mdt05_1205m'
        self.capas = [(Malla('mdt25_20km'), 0, 1), (Malla(medio), 5.0, 160.0), (Malla('mdt01_600m'), 2.0, 30.0)]
        g = self.capas[2][0]
        for x, z, r in MONTONES:                                                        # se tapan con lo que los rodea
            i, j = int(round((x - g.x0) / g.paso)), int(round((z - g.z0) / g.paso))
            a = np.arange(48) * np.pi / 24
            bi, bj = i + np.round((r + 1.5) * np.cos(a)).astype(int), j + np.round((r + 1.5) * np.sin(a)).astype(int)
            y = np.minimum(g.V[bj, bi], np.percentile(g.V[bj, bi], 70))
            J, I = np.mgrid[j - r:j + r + 1, i - r:i + r + 1]
            w = 1 / ((I[..., None] - bi) ** 2 + (J[..., None] - bj) ** 2 + 1.0) ** 1.5
            q = np.hypot(I - i, J - j)
            k = np.clip(r + 0.5 - q, 0, 1)
            g.V[J, I] += ((w * y).sum(-1) / w.sum(-1) - g.V[J, I]) * k

    def _mezcla(self, x, z, f, xx, zz):
        h = None
        for g, a, b in self.capas:
            if h is None:
                h = f(g, x, z).astype(np.float32)
            else:
                w = sm(a, b, g.borde(xx, zz)).astype(np.float32)
                if w.max() > 0:
                    h = h + (f(g, x, z) - h) * w
        return h

    def altura(self, x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        return self._mezcla(x, z, Malla.puntos, x, z)

    def rejilla(self, x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        return self._mezcla(x, z, Malla.rejilla, x[None, :], z[:, None])


def vista(R, ojos=OJOS, rumbos=1440, alcance=9900.0, margen=3.0):
    """Qué terreno se ve desde el pueblo. Devuelve f(x, z) → True si un punto a `margen` metros del suelo asoma por encima de las lomas
    para alguno de los ojos (x, z, metros sobre el suelo). Horizonte por rumbos, con paso que crece con la distancia."""
    r = 6.0 * 1.018 ** np.arange(0, 420)
    r = r[r < alcance]
    a = np.arange(rumbos) * 2 * np.pi / rumbos
    dx, dz = np.sin(a), -np.cos(a)
    H = []
    for ox, oz, alto in ojos:
        oy = float(R.altura(ox, oz)) + alto
        y = R.altura(ox + r[:, None] * dx, oz + r[:, None] * dz)
        t = (y - oy) / r[:, None]
        H.append((ox, oz, oy, np.maximum.accumulate(t, 0).astype(np.float32)))

    def f(x, z, y=None):
        x, z = np.asarray(x, float), np.asarray(z, float)
        y = R.altura(x, z) if y is None else y
        out = np.zeros(x.shape, bool)
        for ox, oz, oy, h in H:
            ex, ez = x - ox, z - oz
            d = np.maximum(np.hypot(ex, ez), 1.0)
            k = np.clip(np.log(d * 0.985 / 6.0) / np.log(1.018), 0, len(r) - 1).astype(int)      # el horizonte justo antes del punto
            q = np.round(np.arctan2(ex, -ez) / (2 * np.pi) * rumbos).astype(int)
            t = (y + margen - oy) / d
            for m in (-1, 0, 1):
                out |= t > h[k, (q + m) % rumbos]
        return out
    return f


def _rtin(H, err, tope):
    """Triángulos de un RTIN sobre la rejilla cuadrada H (2^k + 1). err: error ya en las unidades de `tope`, por vértice."""
    n = H.shape[0] - 1
    # dos raíces: hipotenusa A-B de (0,0) a (n,n) y ángulo recto C en (n,0) y en (0,n)
    A = np.array([[0, 0], [n, n]])
    B = np.array([[n, n], [0, 0]])
    C = np.array([[n, 0], [0, n]])
    out = []
    while len(A):
        M = (A + B) // 2
        hoja = np.abs(A - B).max(1) <= 1                                                # sin punto medio entero
        parte = ~hoja & (err[M[:, 1], M[:, 0]] > tope)
        q = ~parte
        out.append(np.stack([A[q], B[q], C[q]], 1))
        A, B, C, M = A[parte], B[parte], C[parte], M[parte]
        A, B, C = np.concatenate([C, B]), np.concatenate([A, C]), np.concatenate([M, M])
    return np.concatenate(out)


def _errores(H, peso, forzar):
    """Error angular de cada vértice (el de quitarlo) subido por la jerarquía: ningún padre tiene menos que sus hijos."""
    n = H.shape[0] - 1
    err = np.zeros_like(H)
    s = 1
    while s < n:                                                                        # de lo fino a lo grueso, dos tandas por nivel
        # (1) puntos medios de lados de celda 2s: hipotenusas horizontales y verticales
        d = 2 * s
        e = np.abs(H[0::d, s::d] - 0.5 * (H[0::d, 0:-1:d] + H[0::d, d::d])) * peso[0::d, s::d]
        f = np.abs(H[s::d, 0::d] - 0.5 * (H[0:-1:d, 0::d] + H[d::d, 0::d])) * peso[s::d, 0::d]
        if s > 1:                                                                       # hijos: centros de las celdas de lado s
            k = s // 2
            c = err[k::s, k::s]                                                         # (2m, 2m) centros
            m = c.shape[0] // 2
            for dy in (0, -1):                                                          # la hipotenusa horizontal toca las celdas de arriba y abajo
                fila = np.arange(0, 2 * m + 1, 2) + dy
                ok = (fila >= 0) & (fila < 2 * m)
                e[ok] = np.maximum(e[ok], np.maximum(c[fila[ok]][:, 0::2], c[fila[ok]][:, 1::2]))
                f[:, ok] = np.maximum(f[:, ok], np.maximum(c[0::2][:, fila[ok]], c[1::2][:, fila[ok]]))
        err[0::d, s::d] = np.maximum(e, forzar[0::d, s::d])
        err[s::d, 0::d] = np.maximum(f, forzar[s::d, 0::d])
        # (2) centros de las celdas de lado 2s: hipotenusa diagonal (alterna), hijos = los cuatro lados
        m = n // d
        a, b = H[0:-1:d, 0:-1:d], H[d::d, d::d]
        g, h = H[0:-1:d, d::d], H[d::d, 0:-1:d]
        alt = (np.add.outer(np.arange(m), np.arange(m)) % 2) == 0
        q = np.abs(H[s::d, s::d] - 0.5 * np.where(alt, a + b, g + h)) * peso[s::d, s::d]
        if d == n:
            q = np.abs(H[s::d, s::d] - 0.5 * (a + b)) * peso[s::d, s::d]
        q = np.maximum(q, np.maximum(np.maximum(err[0:-1:d, s::d], err[d::d, s::d]), np.maximum(err[s::d, 0:-1:d], err[s::d, d::d])))
        err[s::d, s::d] = np.maximum(q, forzar[s::d, s::d])
        s = d
    return err


def malla_sierra(R=None, error=0.0009, hueco=(-260.0, -270.0, 260.0, 270.0), solape=0.0, paso=5.0, nivel=11, ojos=OJOS, oculto=True, faldon=1.5):
    """hueco: rectángulo (x0, z0, x1, z1) que ya dibuja otro, a múltiplos de `paso` desde su esquina; None = sin hueco. En su contorno la
    malla baja a la rejilla de 5 m, para coser vértice con vértice (M['borde']); `solape` metros de más por debajo. paso · 2^nivel = radio.
    faldon: tira vertical hacia abajo en el contorno del hueco. oculto=False deja también lo que no se ve desde el pueblo."""
    R = R or Relieve()
    n = 2 ** (nivel + 1)
    ox, oz = (hueco[0], hueco[1]) if hueco else (0.0, 0.0)
    x = ox + (np.arange(n + 1) - n // 2) * paso                                         # las líneas de la rejilla pasan por el hueco
    z = oz + (np.arange(n + 1) - n // 2) * paso
    H = R.rejilla(np.clip(x, -9990, 9990), np.clip(z, -9990, 9990))
    cx, cz = 100.0, 130.0                                                               # zona jugable: distancia al jugador más cercano
    d = np.hypot(np.maximum(np.abs(x)[None, :] - cx, 0), np.maximum(np.abs(z)[:, None] - cz, 0)).astype(np.float32)
    peso = 1.0 / np.maximum(d, 25.0)
    forzar = np.zeros_like(H)
    if hueco:
        i0, i1 = n // 2, n // 2 + int(round((hueco[2] - hueco[0]) / paso))
        j0, j1 = n // 2, n // 2 + int(round((hueco[3] - hueco[1]) / paso))
        forzar[[j0, j1], i0:i1 + 1] = 9.0
        forzar[j0:j1 + 1, [i0, i1]] = 9.0
    err = _errores(H, peso, forzar)
    P = _rtin(H, err, error)                                                            # (m, 3, 2) índices i, j
    c = P.mean(1)
    quita = np.hypot(x[0] + c[:, 0] * paso, z[0] + c[:, 1] * paso) > 9950
    if hueco:
        k = solape / paso
        quita |= (c[:, 0] > i0 + k) & (c[:, 0] < i1 - k) & (c[:, 1] > j0 + k) & (c[:, 1] < j1 - k)
    P = P[~quita]
    cod = P[..., 1].astype(np.int64) * (n + 1) + P[..., 0]
    u, inv = np.unique(cod, return_inverse=True)
    T = inv.reshape(-1, 3)
    i, j = u % (n + 1), u // (n + 1)
    V = np.stack([x[i], H[j, i], z[j]], 1).astype(np.float32)
    if oculto:                                                                          # fuera lo que no asoma desde el pueblo
        f = vista(R, ojos)
        ve = f(V[:, 0], V[:, 2], V[:, 1])
        m = V[T].mean(1)
        tri = ve[T].any(1) | f(m[:, 0], m[:, 2])
        for _ in range(1):                                                              # y un anillo de vecinos, por si acaso
            w = np.zeros(len(V), bool)
            w[T[tri]] = True
            tri |= w[T].any(1)
        T = T[tri]
        u, inv = np.unique(T, return_inverse=True)
        T, V = inv.reshape(-1, 3), V[u]
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    baja = np.cross(b - a, c - a)[:, 1] < 0
    T[baja] = T[baja][:, ::-1]
    e = np.maximum(2.0, np.hypot(V[:, 0], V[:, 2]) * 0.01)
    gx = (R.altura(V[:, 0] + e, V[:, 2]) - R.altura(V[:, 0] - e, V[:, 2])) / (2 * e)
    gz = (R.altura(V[:, 0], V[:, 2] + e) - R.altura(V[:, 0], V[:, 2] - e)) / (2 * e)
    N = np.stack([-gx, np.ones_like(gx), -gz], 1)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    borde = None
    if hueco:
        x0, z0, x1, z1 = hueco
        nx, nz = int(round((x1 - x0) / paso)), int(round((z1 - z0) / paso))
        bx = np.concatenate([x0 + np.arange(nx) * paso, np.full(nz, x1), x1 - np.arange(nx) * paso, np.full(nz, x0)])
        bz = np.concatenate([np.full(nx, z0), z0 + np.arange(nz) * paso, np.full(nx, z1), z1 - np.arange(nz) * paso])
        borde = np.stack([bx, R.altura(bx, bz), bz], 1).astype(np.float32)
        if faldon and not solape:                                                       # tira vertical, a dos caras, que tapa rendijas
            m, k = len(borde), len(V)
            V = np.concatenate([V, borde, borde - np.float32([0, faldon, 0])])
            nb = np.stack([np.zeros(m), np.ones(m), np.zeros(m)], 1)
            N = np.concatenate([N, nb, nb]).astype(np.float32)
            q = np.arange(m)
            r = (q + 1) % m
            t = np.concatenate([np.stack([q, r, m + q], 1), np.stack([r, m + r, m + q], 1)]) + k
            T = np.concatenate([T, t, t[:, ::-1]])
    o = MARCOS['alb_sierra_cerca']
    m = 6.0
    en = (V[:, 0] > o[0] + m) & (V[:, 0] < o[0] + o[2] - m) & (V[:, 2] > o[1] + m) & (V[:, 2] < o[1] + o[2] - m)
    UV = {k: (V[:, [0, 2]] - np.float32([q[0], q[1]])).astype(np.float32) for k, q in MARCOS.items()}
    return dict(V=V.astype(np.float32), N=N.astype(np.float32), T=T.astype(np.uint32), UV=UV, cerca=en[T].all(1), borde=borde)


def glb(M, ruta):
    """GLB de prueba: una malla por material (alb_sierra_cerca.nb y alb_sierra_lejos.nb), con UV0 en metros y color blanco."""
    bufs, vistas, acc, mallas, nodos, mats = [], [], [], [], [], []

    def mete(a, tipo, ct, destino, minmax=False):
        b = a.tobytes()
        vistas.append(dict(buffer=0, byteOffset=sum(map(len, bufs)), byteLength=len(b), target=destino))
        bufs.append(b + b'\0' * (-len(b) % 4))
        q = dict(bufferView=len(vistas) - 1, componentType=ct, count=len(a), type=tipo)
        if minmax:
            q.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        acc.append(q)
        return len(acc) - 1
    for mat, sel in (('alb_sierra_cerca', M['cerca']), ('alb_sierra_lejos', ~M['cerca'])):
        t = M['T'][sel]
        if not len(t):
            continue
        u, inv = np.unique(t, return_inverse=True)
        a = dict(POSITION=mete(M['V'][u], 'VEC3', 5126, 34962, True), NORMAL=mete(M['N'][u], 'VEC3', 5126, 34962),
                 TEXCOORD_0=mete(M['UV'][mat][u], 'VEC2', 5126, 34962), COLOR_0=mete(np.ones((len(u), 4), np.float32), 'VEC4', 5126, 34962))
        mats.append(dict(name=mat + '.nb'))
        mallas.append(dict(primitives=[dict(attributes=a, indices=mete(inv.reshape(-1).astype(np.uint32), 'SCALAR', 5125, 34963), material=len(mats) - 1)]))
        nodos.append(dict(mesh=len(mallas) - 1, name=mat, extras=dict(mat=mat, mode='nb', backdrop=True)))
    bin_ = b''.join(bufs)
    j = json.dumps(dict(asset=dict(version='2.0', generator='malla_sierra.py'), scene=0, scenes=[dict(nodes=list(range(len(nodos))))], nodes=nodos,
                        meshes=mallas, materials=mats, accessors=acc, bufferViews=vistas, buffers=[dict(byteLength=len(bin_))])).encode()
    j += b' ' * (-len(j) % 4)
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    with open(ruta, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(bin_)) + struct.pack('<I4s', len(j), b'JSON') + j
                + struct.pack('<I4s', len(bin_), b'BIN\0') + bin_)


if __name__ == '__main__':
    import argparse
    import time
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--error', type=float, default=0.0009)
    ap.add_argument('--todo', action='store_true', help='sin quitar lo oculto')
    ap.add_argument('--hueco', type=float, nargs=4, default=(-260.0, -270.0, 260.0, 270.0))
    ap.add_argument('--glb', default=os.path.join(AQUI, '..', '..', '_cache', 'build', 'albanchez', 'sierra', 'sierra.glb'))
    q = ap.parse_args()
    t0 = time.time()
    M = malla_sierra(error=q.error, hueco=tuple(q.hueco), oculto=not q.todo)
    glb(M, q.glb)
    d = np.hypot(*M['V'][M['T']].mean(1)[:, [0, 2]].T)
    print(f"{len(M['T'])} triángulos ({int(M['cerca'].sum())} cerca), {len(M['V'])} vértices, {time.time() - t0:.0f} s, {os.path.getsize(q.glb) / 1e6:.1f} MB")
    print('por distancia:', {f'<{b}': int(((d < b) & (d >= a)).sum()) for a, b in ((0, 600), (600, 1200), (1200, 2400), (2400, 5000), (5000, 10000))})
