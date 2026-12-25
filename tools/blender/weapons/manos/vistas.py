"""vistas.py <arma> <carpeta glb> <salida.jpg> [vistas] [lado px]   dibujo rápido por CPU (sin Blender ni gráfica): puntos con z-buffer.
vistas: fp fpz ads izq der del deb det arr izqdel derdel izqdet mano (cargador)   mano=en piel, arma=azul, reloj/manga más oscuros"""
import os, sys, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import arms_hi as H
from PIL import Image
HIP = {'toro_ar': ((.118, -.197, -.26), (1.2, 5., 4.)), 'chispa_smg': ((.12, -.18, -.27), (1.5, -3., 3.)), 'bravo_pistol': ((.072, -.1, -.225), (3, 8, 3)), 'trueno_sg': ((.145, -.19, -.265), (2., -4., 3)), 'halcon_sr': ((.125, -.24, -.28), (2., -3., 3.5))}
V = {'izq': (-.45, 0, .06), 'der': (.45, .02, .03), 'del': (-.06, .45, .02), 'deb': (-.10, -.06, -.45), 'det': (-.16, -.40, -.04), 'arr': (-.10, -.10, .42), 'izqdel': (-.32, .30, .10), 'derdel': (.30, .32, .02), 'izqdet': (-.33, -.30, .10), 'derdeb': (.28, .05, -.33)}
unit = lambda v: v / np.linalg.norm(v)


def rot(eje, g):
    a = math.radians(g); c, s = math.cos(a), math.sin(a); i, j = [(1, 2), (2, 0), (0, 1)][eje]; M = np.eye(3); M[i, i] = M[j, j] = c; M[i, j] = -s; M[j, i] = s; return M


def carga(p, brazos=None):
    """(triángulos, normales, color) en ejes de Blender. brazos={nombre: (V, T)} sustituye mallas"""
    g = H.Glb(p); TT, NN, CC, lh = [], [], [], None
    for nd in g.j['nodes']:
        n = nd.get('name', '')
        if 'mesh' not in nd or n in ('Lens', 'Reticle', 'Arm_R_Bolt'): continue
        t = np.array(nd.get('translation', (0, 0, 0)))
        if n == 'Arm_L': lh = np.array([t[0], -t[2], t[1]])
        for pr in g.j['meshes'][nd['mesh']]['primitives']:
            v = H.acc(g.j, g.B, pr['attributes']['POSITION']).astype(float) + t; N = H.acc(g.j, g.B, pr['attributes']['NORMAL']).astype(float); i = H.acc(g.j, g.B, pr['indices']).reshape(-1, 3)
            bl = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
            TT.append(bl(v)[i]); NN.append(bl(N)[i]); CC.append(np.tile((.78, .56, .42) if n.startswith('Arm') else (.30, .38, .50) if n != 'Mag' else (.34, .46, .40), (len(i), 1)))
    return np.concatenate(TT), np.concatenate(NN), np.concatenate(CC), lh


def dibuja(T, N, C, ojo, R, f, W, Hh, cx=None, cy=None, luz=(-.5, .5, .75)):
    """R: filas = derecha, arriba, atrás"""
    cx, cy = W / 2 if cx is None else cx, Hh / 2 if cy is None else cy
    S = 2; W2, H2 = W * S, Hh * S; P = (T - ojo) @ R.T; z = -P[..., 2]; ok = (z > .02).all(1); P, z, n, c = P[ok], z[ok], N[ok], C[ok]
    x = (cx + f * P[..., 0] / z) * S; y = (cy - f * P[..., 1] / z) * S
    a = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    ok = (a < 0) & (x.max(1) > 0) & (x.min(1) < W2) & (y.max(1) > 0) & (y.min(1) < H2); x, y, z, n, c, a = x[ok], y[ok], z[ok], n[ok], c[ok], -a[ok] / 2
    k = np.minimum(np.ceil(a * 1.6 + np.sqrt(a) * 1.5).astype(int) + 2, 200000); t = np.repeat(np.arange(len(a)), k)
    # puntos de baja discrepancia dentro de cada triángulo
    j = np.arange(len(t)) - np.repeat(np.cumsum(k) - k, k); u = (j * .7548776662 + .5) % 1; v = (j * .5698402910 + .5) % 1; m = u + v > 1; u[m], v[m] = 1 - u[m], 1 - v[m]
    b = np.stack([1 - u - v, u, v], 1); iz = (b / z[t]).sum(1); b2 = b / z[t] / iz[:, None]
    px = (b * x[t]).sum(1).astype(int); py = (b * y[t]).sum(1).astype(int); m = (px >= 0) & (px < W2) & (py >= 0) & (py < H2)
    px, py, iz, t, b2 = px[m], py[m], iz[m], t[m], b2[m]; id_ = py * W2 + px; o = np.argsort(iz, kind='stable'); B = np.full(W2 * H2, -1); B[id_[o]] = o
    v_ = B >= 0; q = B[v_]; nn = np.einsum('ij,ijk->ik', b2[q], n[t[q]]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
    L = unit(np.array(luz) @ np.array([R[0], R[1], R[2]])) if False else unit(np.array(luz[0]) * R[0] + luz[1] * R[1] + luz[2] * R[2])
    l = np.clip(nn @ L, 0, 1) * .85 + .22 + .18 * np.clip(nn[:, 2], 0, 1)
    I = np.full((W2 * H2, 3), .20); I[v_] = c[t[q]] * l[:, None]
    # oscurece donde la profundidad salta (contacto y silueta)
    Z = np.full(W2 * H2, 1e-3); Z[v_] = iz[q]; Z = Z.reshape(H2, W2); D = np.zeros_like(Z)
    for d in (2, 5, 9):
        for ax in (0, 1):
            for sg in (1, -1): D += np.clip((1 / Z - 1 / np.maximum(np.roll(Z, sg * d, ax), 1e-3)) / .02, 0, 1) / 12
    I = I.reshape(H2, W2, 3) * (1 - .75 * np.clip(D, 0, 1))[..., None]
    I = I.reshape(Hh, S, W, S, 3).mean((1, 3)); return Image.fromarray((np.clip(I, 0, 1) ** (1 / 1.6) * 255).astype(np.uint8))


def vista(G, wid, v, RES, ads=None):
    T, N, C, lh = G
    if v in ('fp', 'fpz', 'ads'):
        p, r = HIP[wid]; p = np.array((p[0], -p[2], p[1])); M = rot(2, r[1]) @ rot(0, r[0]) @ rot(1, -r[2])
        if v == 'ads': p, M = np.array(ads), np.eye(3)
        ojo = -M.T @ p; R = np.stack([M.T @ (1, 0, 0), M.T @ (0, 0, 1), M.T @ (0, -1, 0)]); f = RES / 2 / math.tan(math.radians(28 if v != 'ads' else 24.5)); W = int(RES * 16 / 9) if v != 'fpz' else RES
        if v == 'fpz': return dibuja(T, N, C, ojo, R, f * 2.1, W, RES, W * .32, RES * -.02)
        return dibuja(T, N, C, ojo, R, f, W, RES)
    off = np.array(V[v]); t = lh + (0, -.03, -.01); ojo = t + off; b = unit(off); d = unit(np.cross((0, 0, 1.), b)); return dibuja(T, N, C, ojo, np.stack([d, np.cross(b, d), b]), RES * 1.58, RES, RES)


def hoja(G, wid, vistas, out, RES=600, ads=None):
    I = [vista(G, wid, v, RES, ads) for v in vistas]; filas = [[]]; Wm = int(os.environ.get("COLS", 3)) * RES + 40
    for i in I:
        if sum(x.width + 4 for x in filas[-1]) + i.width > Wm and filas[-1]: filas.append([])
        filas[-1].append(i)
    o = Image.new('RGB', (max(sum(i.width + 4 for i in f) for f in filas), len(filas) * (RES + 4))); y = 0
    for f in filas:
        x = 0
        for i in f: o.paste(i, (x, y)); x += i.width + 4
        y += RES + 4
    o.save(out, quality=90)


if __name__ == '__main__':
    a = sys.argv[1:]; vi = (a[3] if len(a) > 3 else 'fpz,izq,derdel,del,deb,izqdel').split(','); g = H.Glb(f'{a[1]}/{a[0]}.glb'); A = [n for n in g.j['nodes'] if n.get('name') == 'ADS']
    ads = None
    if A: t = A[0]['translation']; ads = (-t[0], -(-t[2]) + .05, -t[1])
    hoja(carga(f'{a[1]}/{a[0]}.glb'), a[0], vi, a[2], int(a[4]) if len(a) > 4 else 600, ads)
