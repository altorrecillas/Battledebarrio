"""Mirada rápida de una carrocería sin Blender ni gráfica: trazador en numpy con entorno de franjas (líneas de reflejo).

    nice python3 -m costa_veh.mira mp_coche_01 [--modo franjas|barro] [--v 34d,lado,...] [--out carpeta]   (desde tools/blender/env)
"""
import importlib
import os
import sys

import numpy as np

VISTAS = {  # azimut (0 = de frente, 90 = izquierda), alzado, distancia, mira (y, z), focal
    "34d": (38, 9, 7.2, (0, 0, 0.62), 60), "34t": (145, 12, 7.2, (0, 0.0, 0.62), 60), "lado": (90, 3, 9.5, (0, 0, 0.70), 78),
    "frente": (0, 5, 8, (0, -1, 0.66), 95), "cola": (180, 6, 8, (0, 1, 0.70), 95), "alto": (55, 38, 7.5, (0, 0, 0.6), 60),
    "morro": (28, 10, 3.6, (0.35, -1.55, 0.62), 55), "culo": (150, 12, 3.6, (0.35, 1.5, 0.8), 55),
}


def camara(v, W, H):
    az, el, d, m, foc = v
    a, e = np.radians(az), np.radians(el)
    dirc = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    C = np.array(m, float) + dirc * d
    f = -dirc
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    px = (np.arange(W) + 0.5 - W / 2) / W * 36 / foc
    py = -(np.arange(H) + 0.5 - H / 2) / W * 36 / foc
    X, Y = np.meshgrid(px, py)
    D = f + X[..., None] * r + Y[..., None] * u
    D /= np.linalg.norm(D, axis=-1, keepdims=True)
    return C, D.reshape(-1, 3)


def fresnel(c, f0=0.05):
    return f0 + (1 - f0) * (1 - np.clip(c, 0, 1)) ** 5


def pinta(s, vista, modo="franjas", W=960, H=540, color=(0.28, 0.30, 0.33), region=None):
    C, D = camara(VISTAS[vista] if isinstance(vista, str) else vista, W, H)
    O = np.broadcast_to(C, D.shape)
    # caja del coche para arrancar cerca
    inv = 1 / np.where(np.abs(D) < 1e-9, 1e-9, D)
    lo, hi = np.array([-1.05, -2.35, 0.1]), np.array([1.05, 2.35, 2.0])
    a, b = (lo - O) * inv, (hi - O) * inv
    t0, t1 = np.minimum(a, b).max(1), np.maximum(a, b).min(1)
    i = np.nonzero(t1 > np.maximum(t0, 0))[0]
    img = np.zeros((len(D), 3))
    suelo = D[:, 2] < 0
    img[:] = 0.55
    tg = -C[2] / np.where(suelo, D[:, 2], -1)
    G = C + D * tg[:, None]
    img[suelo] = 0.20 + 0.03 * ((np.floor(G[suelo, 0]) + np.floor(G[suelo, 1])) % 2)[:, None]
    # sombra de contacto falsa
    q = np.exp(-(np.maximum(np.abs(G[:, 0]) - 0.75, 0) ** 2 + np.maximum(np.abs(G[:, 1]) - 1.85, 0) ** 2) / 0.03)
    img[suelo] *= (1 - 0.8 * q[suelo])[:, None]
    # primero uno de cada 6 × 6 píxeles; los finos arrancan a la distancia de sus vecinos
    q6 = 6
    ys, xs = np.arange(q6 // 2, H, q6), np.arange(q6 // 2, W, q6)
    ig = (ys[:, None] * W + xs[None]).ravel()
    dentro = t1[ig] > np.maximum(t0[ig], 0)
    ic = ig[dentro]
    s0 = np.maximum(t0[ic], 0)
    Pg, okg = s.rayo(O[ic] + D[ic] * s0[:, None], D[ic], tmax=5, pasos=120, afina=2)
    tc = np.full(len(ig), 1e9)
    k = np.nonzero(dentro)[0][okg]
    tc[k] = np.linalg.norm(Pg[okg] - C, axis=1)
    tc = np.pad(tc.reshape(len(ys), len(xs)), 1, constant_values=1e9)
    tm = np.min([tc[1 + a:tc.shape[0] - 1 + a, 1 + b:tc.shape[1] - 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1)], axis=0)
    fino = tm.repeat(q6, 0).repeat(q6, 1)[:H, :W]
    fino = np.pad(fino, ((0, H - fino.shape[0]), (0, W - fino.shape[1])), mode="edge").ravel()
    i = i[fino[i] < 1e8]
    ini = np.maximum(np.maximum(t0[i], 0), fino[i] - 0.10)
    P, ok = s.rayo(O[i] + D[i] * ini[:, None], D[i], tmax=2.5, pasos=45, afina=10)
    j = i[ok]
    P = P[ok]
    N = s.normal(P)
    V = -D[j]
    c = np.einsum("ij,ij->i", N, V)
    R = 2 * c[:, None] * N - V
    fr = fresnel(c)
    if modo == "franjas":
        el = np.arctan2(R[:, 2], np.hypot(R[:, 0], R[:, 1]))
        f = np.sin(el * 46)
        e = np.where(R[:, 2] < -0.02, 0.10, 0.5 + 0.5 * np.clip(f * 6, -1, 1))
        col = 0.10 + 0.75 * e[:, None] * np.array([1, 1, 1])
    else:
        # estudio: cielo degradado, horizonte claro, dos ventanas de luz
        z = R[:, 2]
        cielo = 0.35 + 0.55 * np.exp(-np.maximum(z, 0) * 3.0)
        e = np.where(z > 0, cielo, 0.10 + 0.10 * np.exp(z * 6))
        caja = paso_(0.62, 0.70, z) * paso_(0.62, 0.55, np.abs(R[:, 0]))
        e = e + 1.6 * caja
        L = np.array([0.45, -0.5, 0.75])
        L = L / np.linalg.norm(L)
        dif = np.clip(N @ L, 0, 1) * 0.9 + 0.35 * (0.5 + 0.5 * N[:, 2])
        base = np.broadcast_to(np.array(color), P.shape).copy()
        esp = np.ones(len(P))
        if region is not None:
            base, esp = region(P, N, base)
        col = base * dif[:, None] + (fr * 1.0 * e * esp)[:, None]
    img[j] = col
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    return (img.reshape(H, W, 3) * 255).astype(np.uint8)


def paso_(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


COLOR = {"vidrio": ((0.015, 0.02, 0.02), 1.0), "negro": ((0.012, 0.012, 0.013), 0.35), "optica": ((0.30, 0.31, 0.33), 1.0), "placa": ((0.75, 0.75, 0.72), 0.3),
         "rojo": ((0.35, 0.01, 0.01), 1.0), "pintura": (None, 1.0), "junta": (None, 1.0), "hueco": ((0.004, 0.004, 0.004), 0.0)}


def regiones(s):
    from .plano import dist

    def f(P, N, base):
        esp = np.ones(len(P))
        libre = np.ones(len(P), bool)
        linea = np.zeros(len(P), bool)
        for r in s.regiones:
            v = s.vistas[r["v"]]
            uv = v.uv(P)
            _, D = v.rayos(uv)
            cara = -np.einsum("ij,ij->i", N, D) > 0.12
            if r["v"] in ("luna", "frente"):
                cara &= P[:, 1] < 0
            if r["v"] in ("luneta", "cola"):
                cara &= P[:, 1] > 0
            if r["v"] != "lado":
                uv[:, 0] = np.abs(uv[:, 0])
            dd = dist(uv, r["p"])
            c, e = COLOR[r["c"]]
            m = cara & (dd < 0) & libre
            linea |= cara & (np.abs(dd) < 0.0025) & libre & ((np.abs(P[:, 0]) > 0.01) | (np.abs(N[:, 0]) > 0.3))
            if c is not None:
                base[m] = c
                esp[m] = e
            libre &= ~m
        for yw in (s.eje_d, s.eje_t):
            r = np.hypot(P[:, 1] - yw, P[:, 2] - s.rueda_r)
            for rad, col in ((s.paso_rueda, 0.004), (s.rueda_r, 0.02)):
                m = (r < rad) & (np.abs(P[:, 0]) > 0.55)
                base[m], esp[m] = col, 0
            m = (r < s.rueda_r * 0.68) & (np.abs(P[:, 0]) > 0.55)
            base[m] = np.where((np.sin(np.arctan2(P[m, 2] - s.rueda_r, P[m, 1] - yw) * 5) > -0.2)[:, None], 0.35, 0.02)
        base[linea] = 0.0
        esp[linea] = 0.0
        return base, esp
    return f


if __name__ == "__main__":
    from PIL import Image
    a = sys.argv[1:]
    op = {"--modo": "barro", "--v": "34d,lado,34t,frente", "--out": ".", "--w": "960"}
    ids = []
    while a:
        k = a.pop(0)
        if k in op:
            op[k] = a.pop(0)
        else:
            ids.append(k)
    from . import modelos
    W = int(op["--w"])
    for cid in ids:
        s = modelos.COCHES[cid]()
        vs = op["--v"].split(",")
        for modo in op["--modo"].split(","):
            ims = [pinta(s, v, modo, W, W * 9 // 16, region=regiones(s) if modo == 'barro' else None) for v in vs]
            n = 2 if len(ims) > 1 else 1
            H = W * 9 // 16
            hoja = Image.new("RGB", (W * n, H * ((len(ims) + n - 1) // n)))
            for k, im in enumerate(ims):
                hoja.paste(Image.fromarray(im), ((k % n) * W, (k // n) * H))
            f = os.path.join(op["--out"], f"{cid}_{modo}.png")
            hoja.save(f)
            print(f)
