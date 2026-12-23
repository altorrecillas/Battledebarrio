# Battle de Barrio - G-buffer en espacio UV (numpy): rasteriza los triángulos de una malla en su UV y da, por
# téxel, el triángulo y las baricéntricas. Con eso se interpola cualquier atributo (posición 3D de reposo,
# normal, UV de otra capa...) y se evalúan campos procedurales 3D → texturas sin costuras entre islas.
# Convención de imagen: fila 0 = arriba = v (Blender) 1. Así se guardan los PNG/JPG y así los lee three
# (flipY = false, UV de glTF con v invertida).
import math
import numpy as np


def loop_tris(ob, uv_name):
    """Triángulos de la malla: uv (T,3,2), vértices (T,3), cara (T,)."""
    me = ob.data
    me.calc_loop_triangles()
    lt = me.loop_triangles
    T = len(lt)
    loops = np.empty(T * 3, dtype=np.int64)
    lt.foreach_get('loops', loops)
    verts = np.empty(T * 3, dtype=np.int64)
    lt.foreach_get('vertices', verts)
    poly = np.empty(T, dtype=np.int64)
    lt.foreach_get('polygon_index', poly)
    uvl = me.uv_layers[uv_name].data
    uv = np.empty(len(uvl) * 2)
    uvl.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)[loops].reshape(T, 3, 2)
    return uv, verts.reshape(T, 3), poly


def rasterize(uv, res, box=None):
    """uv (T,3,2) en [0,1] (box = (u0, v0, u1, v1) para rasterizar una subregión). Devuelve
    tid (res,res) int32 (-1 vacío) y bary (res,res,3) float32."""
    if box is not None:
        u0, v0, u1, v1 = box
        uv = (uv - np.array([u0, v0])) / np.array([u1 - u0, v1 - v0])
    tid = np.full((res, res), -1, dtype=np.int32)
    bary = np.zeros((res, res, 3), dtype=np.float32)
    # coordenadas de píxel: x = u*res - 0.5 ; y (fila) = (1 - v)*res - 0.5
    X = uv[:, :, 0] * res - 0.5
    Y = (1.0 - uv[:, :, 1]) * res - 0.5
    x0 = np.clip(np.floor(X.min(axis=1)).astype(np.int64), 0, res - 1)
    x1 = np.clip(np.ceil(X.max(axis=1)).astype(np.int64), 0, res - 1)
    y0 = np.clip(np.floor(Y.min(axis=1)).astype(np.int64), 0, res - 1)
    y1 = np.clip(np.ceil(Y.max(axis=1)).astype(np.int64), 0, res - 1)
    for t in range(len(uv)):
        ax, ay = X[t, 0], Y[t, 0]
        bx, by = X[t, 1], Y[t, 1]
        cx, cy = X[t, 2], Y[t, 2]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        xs = np.arange(x0[t], x1[t] + 1)
        ys = np.arange(y0[t], y1[t] + 1)
        gx, gy = np.meshgrid(xs, ys)
        l0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        l1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
        l2 = 1.0 - l0 - l1
        e = -1e-4
        inside = (l0 >= e) & (l1 >= e) & (l2 >= e)
        if not inside.any():
            continue
        yy, xx = gy[inside], gx[inside]
        tid[yy, xx] = t
        bary[yy, xx, 0] = l0[inside]
        bary[yy, xx, 1] = l1[inside]
        bary[yy, xx, 2] = l2[inside]
    return tid, bary


def conservative_fill(tid, bary, uv, res, box=None, rings=2):
    """Téxeles junto a los bordes de isla que el centro de píxel no cubre: se asignan al triángulo vecino
    con baricéntricas proyectadas (evita costuras de texel en los bordes)."""
    for _ in range(rings):
        empty = tid < 0
        if not empty.any():
            break
        nb_t = np.full(tid.shape, -1, dtype=np.int32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(np.roll(tid, dy, axis=0), dx, axis=1)
            take = empty & (nb_t < 0) & (sh >= 0)
            nb_t[take] = sh[take]
        ys, xs = np.nonzero(empty & (nb_t >= 0))
        if len(ys) == 0:
            break
        t = nb_t[ys, xs]
        U = uv if box is None else (uv - np.array(box[:2])) / np.array([box[2] - box[0], box[3] - box[1]])
        A = U[t]
        X = A[:, :, 0] * res - 0.5
        Y = (1.0 - A[:, :, 1]) * res - 0.5
        ax, ay, bx, by, cx, cy = X[:, 0], Y[:, 0], X[:, 1], Y[:, 1], X[:, 2], Y[:, 2]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        l0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
        l1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
        L = np.clip(np.stack([l0, l1, 1 - l0 - l1], 1), 0, None)
        L /= np.maximum(L.sum(axis=1, keepdims=True), 1e-9)
        tid[ys, xs] = t
        bary[ys, xs] = L
    return tid, bary


def interp(vals, tris, tid, bary):
    """vals: (nverts, C) por vértice; tris (T,3). Devuelve (n_cov, C) para los téxeles cubiertos."""
    m = tid >= 0
    t = tid[m]
    b = bary[m].astype(np.float64)
    V = vals[tris[t]]                       # (n, 3, C)
    return (V * b[:, :, None]).sum(axis=1), m


def interp_corner(cvals, tid, bary):
    """cvals: (T,3,C) por esquina de triángulo (p. ej. UV de otra capa)."""
    m = tid >= 0
    t = tid[m]
    b = bary[m].astype(np.float64)
    return (cvals[t] * b[:, :, None]).sum(axis=1), m


def tri_tangents(P, uv, tris):
    """dP/du y dP/dv por triángulo (T,3) en metros por unidad de UV."""
    p0, p1, p2 = P[tris[:, 0]], P[tris[:, 1]], P[tris[:, 2]]
    u0, u1, u2 = uv[:, 0], uv[:, 1], uv[:, 2]
    e1, e2 = p1 - p0, p2 - p0
    d1, d2 = u1 - u0, u2 - u0
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    r = 1.0 / det
    dPdu = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) * r[:, None]
    dPdv = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) * r[:, None]
    return dPdu, dPdv


def height_to_normal(hfun, P, N, Tu, Tv, eps=0.0004):
    """Normal en espacio tangente (OpenGL: +X = +u, +Y = +v) de un campo de altura 3D hfun(P) evaluado
    por diferencias finitas a lo largo de las direcciones de u y v. Devuelve (n,3) en [-1,1] y la altura."""
    tu = Tu / np.maximum(np.linalg.norm(Tu, axis=1, keepdims=True), 1e-12)
    tv = Tv / np.maximum(np.linalg.norm(Tv, axis=1, keepdims=True), 1e-12)
    h0 = hfun(P)
    hu = (hfun(P + tu * eps) - hfun(P - tu * eps)) / (2 * eps)
    hv = (hfun(P + tv * eps) - hfun(P - tv * eps)) / (2 * eps)
    n = np.stack([-hu, -hv, np.ones_like(hu)], axis=1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    return n, h0


def to_image(vals, mask, res, C=None, fill=0.0):
    C = vals.shape[1] if vals.ndim == 2 else 1
    img = np.full((res, res, C), fill, dtype=np.float32)
    img[mask] = vals.reshape(-1, C)
    return img


def dilate(img, mask, iters=12):
    """Rellena los téxeles vacíos con la media de los vecinos válidos (margen para mipmaps)."""
    img = img.copy()
    m = mask.copy()
    for _ in range(iters):
        acc = np.zeros_like(img)
        cnt = np.zeros(m.shape, dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            sm = np.roll(np.roll(m, dy, axis=0), dx, axis=1)
            si = np.roll(np.roll(img, dy, axis=0), dx, axis=1)
            acc += si * sm[..., None]
            cnt += sm
        grow = (~m) & (cnt > 0)
        img[grow] = acc[grow] / cnt[grow][:, None]
        m = m | grow
        if m.all():
            break
    # lo que quede (lejos de islas): color medio
    if (~m).any():
        img[~m] = img[m].mean(axis=0)
    return img


def blur(img, r=2):
    """Desenfoque de caja separable (para cavidades / paso alto)."""
    out = img.astype(np.float32)
    for axis in (0, 1):
        acc = np.zeros_like(out)
        for d in range(-r, r + 1):
            acc += np.roll(out, d, axis=axis)
        out = acc / (2 * r + 1)
    return out


def save_png(path, img, mode=None):
    from PIL import Image
    a = np.clip(img, 0, 1)
    a = (a * 255 + 0.5).astype(np.uint8)
    if a.ndim == 3 and a.shape[2] == 1:
        a = a[:, :, 0]
    Image.fromarray(a, mode).save(path)


def srgb_to_lin(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def hex_rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def load_image(path):
    """Imagen como float32 (H,W,C) en [0,1], fila 0 arriba."""
    from PIL import Image
    im = Image.open(path)
    im.load()
    a = np.asarray(im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB'), dtype=np.float32) / 255.0
    return a


def sample(img, uv):
    """Muestreo bilineal de una imagen (fila 0 arriba) en UV de Blender (v arriba). uv (n,2)."""
    H, W = img.shape[:2]
    x = uv[:, 0] * W - 0.5
    y = (1.0 - uv[:, 1]) * H - 0.5
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx = (x - x0)[:, None]
    fy = (y - y0)[:, None]
    x0c, x1c = np.clip(x0, 0, W - 1), np.clip(x0 + 1, 0, W - 1)
    y0c, y1c = np.clip(y0, 0, H - 1), np.clip(y0 + 1, 0, H - 1)
    a = img[y0c, x0c] * (1 - fx) + img[y0c, x1c] * fx
    b = img[y1c, x0c] * (1 - fx) + img[y1c, x1c] * fx
    return a * (1 - fy) + b * fy
