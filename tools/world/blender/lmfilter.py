"""Per-island lightmap filtering (pure numpy, also usable outside Blender).

Interiors lit only by bounce light get very few useful paths per texel (a ray from an interior wall has to
leave through a door or hit the sun patch on the floor), so their Cycles bake is sparse salt-and-pepper
noise that OIDN keeps as "detail". Every lmpack island is one plane, so a blur restricted to the island's
packing cell and to its baked texels is a world-space blur that cannot leak between surfaces. The radius
is chosen per island from its measured noise: exterior islands keep their detail (radius 0-1), interior
islands get up to ~0.5 m of smoothing, which bounce light tolerates.
"""
import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float64)


def box(a, r):
    """Box sum of radius r over the first two axes (zero outside)."""
    if r <= 0:
        return a.astype(np.float64)
    h, w = a.shape[:2]
    pad = ((r + 1, r), (r + 1, r)) + ((0, 0),) * (a.ndim - 2)
    c = np.pad(a.astype(np.float64), pad).cumsum(0).cumsum(1)
    k = 2 * r + 1
    return c[k:k + h, k:k + w] - c[0:h, k:k + w] - c[k:k + h, 0:w] + c[0:h, 0:w]


def tent_norm(sub, wgt, r):
    """Normalised tent filter (two box passes) of sub weighted by wgt."""
    num = box(box(sub * wgt[..., None], r), r)
    den = box(box(wgt, r), r)
    return num / np.maximum(den, 1e-12)[..., None]


def island_noise(sub, wgt):
    """Mean |L - local 3x3 mean| / mean L over the weighted texels (~0.8 x per-texel relative std)."""
    L = sub @ LUMA
    n = wgt.sum()
    mean = float((L * wgt).sum() / n)
    if mean <= 1e-9:
        return 0.0, mean
    m1 = box(L * wgt, 1) / np.maximum(box(wgt, 1), 1e-12)
    return float((np.abs(L - m1) * wgt).sum() / n / mean), mean


def radius_for(rel, target=0.03, max_r=12):
    # a tent of two radius-r boxes averages ~ (1.22 (2r + 1))^2 texels of white noise
    std = rel / 0.8
    r = int(np.ceil((std / target / 1.22 - 1.0) / 2.0))
    return max(0, min(max_r, r))


def island_filter(img, valid, cells, target=0.03, max_r=12):
    """img: (H, W, 3) float, valid: (H, W) bool, cells: [(x, y, w, h)] packing cells (texels, margins included).
    Returns (filtered copy, radii per cell)."""
    out = img.copy()
    radii = np.zeros(len(cells), np.int32)
    for k, (x, y, w, h) in enumerate(cells):
        sub = img[y:y + h, x:x + w].astype(np.float64)
        wgt = valid[y:y + h, x:x + w].astype(np.float64)
        if wgt.sum() < 4:
            continue
        rel, mean = island_noise(sub, wgt)
        r = radius_for(rel, target, max_r)
        radii[k] = r
        if r == 0:
            continue
        res = tent_norm(sub, wgt, r)
        out[y:y + h, x:x + w] = np.where(wgt[..., None] > 0, res, sub).astype(out.dtype)
    return out, radii


def niveles(img, valid, cells):
    """Nivel medio de cada isla, (H, W). Dividir por él antes de OIDN y multiplicar después evita que una fachada al sol
    (E ~1) tiña la isla vecina del atlas cuando es una pared interior (E ~0,002): el filtro corre ~2 % del brillo de un
    lado al otro, y eso en la oscura eran manchas azuladas diez veces más claras que la pared."""
    lum = np.maximum((img @ LUMA.astype(img.dtype)), 0.0)
    g = np.ones(lum.shape, np.float32)
    for x, y, w, h in cells:
        v = valid[y:y + h, x:x + w]
        if v.any():
            g[y:y + h, x:x + w] = max(float(lum[y:y + h, x:x + w][v].mean()), 1e-5)
    return g


def suaviza_vertices(e, pos, nor, ini, tot, lado=0.35, k=0.6, vueltas=2):
    """Luz por vértice sin manchas. e, pos, nor: (n, 3) por esquina de cara; ini, tot: primera esquina y nº de esquinas de cada cara.
    Las esquinas que comparten sitio y normal son el mismo punto y reciben la misma luz: se promedian. Y dentro de una cara pequeña
    (perímetro menor que 4 x lado) la luz casi no cambia: cada esquina se acerca a la media de su cara."""
    n = len(e)
    if n == 0:
        return e
    clave = np.concatenate([np.round(pos * 1000.0), np.round(nor * 8.0)], 1).astype(np.int64)
    h = np.zeros(n, np.uint64)
    for c in range(6):
        h = (h ^ clave[:, c].astype(np.uint64)) * np.uint64(1099511628211) + np.uint64(c * 7919)
    _, g = np.unique(h, return_inverse=True)
    m = int(g.max()) + 1
    cnt = np.bincount(g, minlength=m)

    def suelda(v):
        return np.stack([(np.bincount(g, v[:, c], m) / cnt)[g] for c in range(3)], 1)

    cara = np.repeat(np.arange(len(ini)), tot)
    sig = np.arange(n) + 1
    sig[ini + tot - 1] = ini
    perim = np.bincount(cara, np.linalg.norm(pos[sig] - pos, axis=1), len(ini))
    peso = np.where(perim < 4 * lado, k, 0.0)[cara][:, None]
    v = suelda(e.astype(np.float64))
    for _ in range(vueltas):
        media = np.stack([(np.bincount(cara, v[:, c], len(ini)) / tot)[cara] for c in range(3)], 1)
        v = suelda(v + (media - v) * peso)
    return v.astype(e.dtype)
