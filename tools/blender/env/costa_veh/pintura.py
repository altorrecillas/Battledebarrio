"""Hojas propias de un coche: suciedad de la pintura (cuánta y de qué claridad: ver guarda_sucio) y lunas (color, alfa = lo que
tapan). Cada texel sabe qué punto de la carrocería es, así que el polvo cae donde cae: arriba, detrás de las ruedas, bajo las molduras.
   python3 -m costa_veh.pintura mp_coche_01 <hoja.json> <carpeta>"""
import json
import os
import sys

import numpy as np
from PIL import Image

from . import modelos
from .hoja import LUNAS, PINTURA
from .laminas import des, mezcla, paso, ruido
from .plano import dist

rng = np.random.default_rng(5)


def rasante(s, R, c, k, vista, q=3):
    """Punto y normal de la chapa en cada píxel de un rectángulo de la hoja, calculados a 1/q y ampliados."""
    t = R[c]
    a, b = np.array(t["a"]), np.array(t["b"])
    w, h = (b - a) * k
    W, H = int(np.ceil(w)), int(np.ceil(h))
    nu, nv = max(2, W // q), max(2, H // q)
    u, v = np.meshgrid(a[0] + (np.arange(nu) + 0.5) / nu * (b - a)[0], b[1] - (np.arange(nv) + 0.5) / nv * (b - a)[1])
    uv = np.stack([u.ravel(), v.ravel()], 1)
    sg = np.sign(uv[:, 0]) if t["entera"] else np.ones(len(uv))
    e = uv.copy()
    if t["entera"]:
        e[:, 0] = np.abs(e[:, 0])
    P = vista.a3d(s, e)
    N = s.normal(P)
    P[:, 0] *= sg; N[:, 0] *= sg
    N = np.nan_to_num(N)
    amp = lambda A: np.stack([np.asarray(Image.fromarray(A[:, i].reshape(nv, nu).astype(np.float32)).resize((W, H), Image.BILINEAR)) for i in range(3)], -1)
    uu, vv = np.meshgrid(a[0] + (np.arange(W) + 0.5) / k, b[1] - (np.arange(H) + 0.5) / k)
    return amp(P), amp(N), uu, vv


def pega(hoja, t, A):
    """Coloca un rectángulo (girado si toca) con margen."""
    if t["giro"]:                                              # en la hoja, v va hacia la derecha y u hacia arriba
        A = np.transpose(A, (1, 0, 2))[::-1, ::-1]
    x, y = int(round(t["o"][0])), int(round(t["o"][1]))
    h, w = A.shape[:2]
    h, w = min(h, hoja.shape[0] - y), min(w, hoja.shape[1] - x)
    hoja[y:y + h, x:x + w] = A[:h, :w]


def suciedad(s, P, N, uu, vv, k, nivel=1.0, clave=""):
    """(color, limpio) de la chapa."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    H, W = z.shape
    g, f, m = ruido(H, W, 0.45 * k, 6, 0.65), ruido(H, W, 0.10 * k, 5, 0.7), ruido(H, W, 0.03 * k, 4, 0.7)
    arriba = paso(0.15, 0.95, N[..., 2])
    # polvo posado: un velo casi parejo, algo más cargado en los bordes de capó y techo, donde el agua se remansa al secarse
    d = arriba * (0.050 + 0.030 * (g - 0.5) + 0.030 * (f - 0.5))
    # velo general
    d += 0.016 + 0.010 * g
    # barro fino de la carretera: por abajo y detrás de cada rueda
    al = np.exp(-np.clip(z - 0.20, 0, 2) / 0.13)
    lado = 1 - arriba
    tras = sum(np.exp(-((y - yw - 0.46) / 0.24) ** 2) * np.exp(-((z - 0.34) / 0.20) ** 2) for yw in (s.eje_d, s.eje_t))
    cola = paso(s.eje_t + 0.30, s.eje_t + 0.60, y) * np.exp(-np.clip(z - 0.45, 0, 2) / 0.35)
    ba = np.clip(al * (0.50 + 0.22 * f) + tras * (0.26 + 0.20 * f) + cola * 0.16 * (0.7 + 0.3 * g), 0, 1) * lado
    sal = paso(0.55, 0.95, m) * np.clip(al * 0.8 + tras, 0, 1) * 0.16
    # regueros de la lluvia: apenas un cambio de tono, anchos y desvanecidos, nunca rayas blancas
    ch = np.zeros((H, W))
    if clave in ("sesgo", "cola", "frente"):
        col = ruido(4, W, 0.055 * k, 3, 0.6)[0]
        sel = paso(0.50, 0.90, col)
        largo = 0.25 + 0.5 * ruido(4, W, 0.08 * k, 2)[2]
        ch = sel[None] * paso(0, 0.12, 0.98 - z) * np.exp(-np.clip(0.98 - z, 0, 2) / largo[None]) * 0.030
    k_ = np.clip(nivel * (d + ch), 0, 0.7)
    b_ = np.clip(nivel * (ba * 0.75 + sal), 0, 0.85)
    polvo, barro, blanca = np.array([0.40, 0.335, 0.25]), np.array([0.19, 0.155, 0.115]), np.array([0.46, 0.44, 0.40])
    tot = k_ + b_ + 1e-6
    C = (polvo * (k_ / tot)[..., None] + barro * (b_ / tot)[..., None])
    C = mezcla(C, blanca, np.clip(sal * 1.0, 0, 1))
    limpio = (1 - k_) * (1 - b_)
    return C, limpio, k_


def raya(C, L, H, W, x0, y0, ang, largo, an, c, fu):
    """Roce: haz de rayas finas."""
    yy, xx = np.mgrid[0:H, 0:W]
    ca, sa = np.cos(ang), np.sin(ang)
    a, b = (xx - x0) * ca + (yy - y0) * sa, -(xx - x0) * sa + (yy - y0) * ca
    m = np.exp(-(a / largo) ** 4) * np.exp(-(b / an) ** 2)
    ray = np.interp(b, np.linspace(-3 * an, 3 * an, 64), rng.random(64) ** 2)
    m = np.clip(m * ray * 1.9, 0, 1) * fu * (0.5 + 0.8 * ruido(H, W, 20, 3))
    m = np.clip(m, 0, 1)
    return mezcla(C, np.array(c), m), L * (1 - m)


def pintura(s, h):
    hoja = np.zeros((PINTURA, PINTURA, 4))
    hoja[..., :3], hoja[..., 3] = (0.40, 0.335, 0.25), 0.9
    k = h["k_p"]
    for c, t in h["pintura"].items():
        if c == "sueltas":
            W, H = int((t["b"][0] - t["a"][0]) * k), int((t["b"][1] - t["a"][1]) * k)
            g = ruido(H, W, 30, 5)
            A = np.dstack([np.full((H, W), 0.40), np.full((H, W), 0.335), np.full((H, W), 0.25), 0.94 - 0.14 * g])
            pega(hoja, t, A)
            continue
        P, N, uu, vv = rasante(s, h["pintura"], c, k, s.vistas[c])
        C, L, _ = suciedad(s, P, N, uu, vv, k, s.sucio, c)
        H, W = L.shape
        for vis, u, v, ang, la, an, col, fu in s.roces:
            if vis == c:
                C, L = raya(C, L, H, W, (u - uu[0, 0]) * k, (vv[0, 0] - v) * k, ang, la * k, an * k, col, fu)
        pega(hoja, t, np.dstack([C, L]))
    return hoja


def lunas(s, h):
    W0, H0 = LUNAS, 768
    hoja = np.zeros((H0, W0, 4))
    k = h["k_l"]
    pol = {}
    for r in s.regiones:
        pol.setdefault(r["n"], []).append(r)
    for c, t in h["lunas"].items():
        vista = s.vistas["sesgo" if c == "sesgo" else s.particiones[t["red"]]["vista"]]
        P, N, uu, vv = rasante(s, h["lunas"], c, k, vista, 4)
        H, W = uu.shape
        g, f = ruido(H, W, 0.20 * k, 6, 0.65), ruido(H, W, 0.04 * k, 4, 0.7)
        if c in ("faro", "piloto", "antiniebla"):
            if c == "piloto":
                C, a = np.broadcast_to(np.array([0.36, 0.006, 0.004]), (H, W, 3)).copy(), np.full((H, W), 0.42)
                # franja clara de marcha atrás e intermitente
                fr = paso(0.36, 0.40, (vv - vv.min()) / np.ptp(vv)) * (1 - paso(0.60, 0.64, (vv - vv.min()) / np.ptp(vv)))
                C = mezcla(C, np.array([0.55, 0.50, 0.48]), fr * 0.5); a = a * (1 - 0.45 * fr)
            else:
                C, a = np.broadcast_to(np.array([0.72, 0.72, 0.68]), (H, W, 3)).copy(), np.full((H, W), 0.03)
                a += 0.045 * paso(0.35, 0.9, g) * paso(-0.1, 0.6, N[..., 2])          # policarbonato algo velado por el sol
                q_ = 3                                         # el canto de la lente, más oscuro: es donde pega con la carcasa
                r_ = pol[c][0]
                p_ = r_["p"] if s.vistas[r_["v"]] is vista else vista.uv(s.vistas[r_["v"]].a3d(s, r_["p"]))
                D_ = dist(np.stack([uu[::q_, ::q_].ravel(), vv[::q_, ::q_].ravel()], 1), p_).reshape(uu[::q_, ::q_].shape)
                b_ = -np.asarray(Image.fromarray(D_.astype(np.float32)).resize((W, H), Image.BILINEAR))
                can = (1 - paso(0.0045, 0.0075, b_)) * 0.80
                C, a = mezcla(C, np.array([0.020, 0.020, 0.022]), can), np.maximum(a, can)
            d = 0.012 + 0.022 * f
            C, a = mezcla(C, np.array([0.40, 0.335, 0.25]), d / (d + a)), 1 - (1 - a) * (1 - d)
            pega(hoja, t, np.dstack([C, a]))
            continue
        # distancia al borde de la luna, en metros de vista
        q = 3
        uq, vq = uu[::q, ::q], vv[::q, ::q]
        D = np.full(uq.shape, 9.0)
        reg = tuple(n for n in ("luna_dd", "luna_dt") if n in pol) if c == "sesgo" else (c,)
        for n in reg:
            r = next((r for r in pol[n] if s.vistas[r["v"]] is vista), pol[n][0])
            p = r["p"] if s.vistas[r["v"]] is vista else vista.uv(s.vistas[r["v"]].a3d(s, r["p"]))
            Q = np.stack([np.abs(uq).ravel() if t["entera"] else uq.ravel(), vq.ravel()], 1)
            p2 = p
            if t["entera"]:                                    # el eje no es borde
                p2 = np.vstack([p, (p * [-1, 1])[::-1]])
            D = np.minimum(D, dist(Q, p2).reshape(uq.shape)) if c != "sesgo" else np.where(dist(Q, p2).reshape(uq.shape) < 0, dist(Q, p2).reshape(uq.shape), D)
        D = np.asarray(Image.fromarray(np.where(D > 8, 0.0, D).astype(np.float32)).resize((W, H), Image.BILINEAR))
        b = -D
        tinte = s.tintes[0 if c == "parabrisas" else 1]
        if c == "sesgo":
            tinte = np.where(uu < s.corte_tinte, s.tintes[1], s.tintes[2])
        elif c == "luneta":
            tinte = s.tintes[2]
        C, a = np.broadcast_to(np.array([0.004, 0.006, 0.006]), (H, W, 3)).copy(), np.full((H, W), 1.0) * tinte
        # serigrafía negra con puntos
        an = {"parabrisas": 0.032, "luneta": 0.026}.get(c, 0.007)
        ser = 1 - paso(an - 0.0015, an + 0.0015, b)
        if c in ("parabrisas", "luneta"):
            p = 0.0062
            fx = (uu / p + (np.floor(vv / p) % 2) * 0.5) % 1 - 0.5
            fy = (vv / p) % 1 - 0.5
            rad = 0.46 * np.clip(1 - (b - an) / 0.022, 0, 1)
            ser = np.maximum(ser, (np.hypot(fx, fy) < rad) * 1.0)
        if c == "parabrisas":                                  # zona del sensor tras el retrovisor
            zz = (vv - (vv.max() - 0.02)) / 0.12
            ser = np.maximum(ser, 1 - paso(0.95, 1.02, np.hypot(uu / 0.075, np.minimum(0, vv - (vv.max() - 0.07)) / 0.075)))
        C, a = mezcla(C, np.array([0.006, 0.006, 0.006]), ser), np.maximum(a, ser)
        if c == "luneta":                                      # hilos de la luneta térmica
            hi = np.abs(((vv - vv.min()) / 0.030) % 1 - 0.5) * 0.030
            hi = (1 - paso(0.0004, 0.0016, hi)) * (np.abs(uu) < 0.44) * (b > 0.04)
            C, a = mezcla(C, np.array([0.055, 0.03, 0.015]), hi * 0.8), np.maximum(a, hi * 0.75)
        # polvo, chorretones y lo que barre la goma
        ar = paso(0.0, 0.9, N[..., 2])
        d = s.sucio * (0.010 + 0.030 * g * g + ar * (0.035 + 0.06 * g) + 0.10 * (1 - paso(0.0, 0.04, b)) * f + 0.012 * f)
        col = ruido(4, W, 0.022 * k, 3, 0.8)[0]
        d += s.sucio * paso(0.6, 0.9, col)[None] * 0.030 * (0.4 + f)
        if c == "parabrisas":
            bar = np.zeros((H, W)); filo = np.zeros((H, W))
            for (px, py), ((ax, ay), (bx, by)) in s.limpias:
                r0, r1 = sorted((np.hypot(ax - px, ay - py), np.hypot(bx - px, by - py)))
                r_, an_ = np.hypot(uu - px, vv - py), np.degrees(np.arctan2(vv - py, uu - px))
                ini = np.degrees(np.arctan2(by - py, bx - px)) % 360
                r0 = min(r0, r1 * 0.32)
                m = paso(r0 - 0.005, r0 + 0.005, r_) * (1 - paso(r1 - 0.004, r1 + 0.004, r_)) * paso(ini - 104, ini - 101, an_ % 360) * (1 - paso(ini - 1, ini + 2, an_ % 360))
                bar = np.maximum(bar, m)
                filo = np.maximum(filo, np.exp(-((r_ - r1 - 0.004) / 0.006) ** 2) * paso(ini - 104, ini - 100, an_ % 360) * (1 - paso(ini - 2, ini + 2, an_ % 360)))
                ra = np.interp(r_, np.linspace(0, 1, 512), ruido(1, 512, 5, 3)[0])
                d += m * paso(0.72, 0.9, ra) * 0.05
            d = d * (1 - 0.82 * bar) + filo * (1 - bar) * 0.12 * s.sucio
        d = np.clip(d * 0.65, 0, 0.8)
        C, a = mezcla(C, np.array([0.40, 0.345, 0.265]), d / np.maximum(1 - (1 - a) * (1 - d), 1e-4)), 1 - (1 - a) * (1 - d)
        pega(hoja, t, np.dstack([C, a]))
    return hoja


def guarda_sucio(A, ruta, lado=None):
    """Hoja de la chapa en RGB: R = G = parte limpia, B - G = luz que pone la suciedad (parte sucia × su claridad). Limpia, blanca. Va sin
    pérdida: el juego divide (B - G) entre (1 - G), y la compresión con pérdida dejaba cuadros en los colores oscuros. lado: píxeles de la
    lámina que se guarda (el grano fino lo pone la baldosa de detalle, no hace falta aquí)."""
    L = np.clip(A[..., 3], 0, 1)
    luz = np.clip(A[..., :3], 0, 1) @ np.array([0.30, 0.59, 0.11])
    if lado and lado != len(L):
        red = lambda q: np.asarray(Image.fromarray(q.astype(np.float32)).resize((lado, lado), Image.BOX if len(L) % lado == 0 else Image.LANCZOS))
        luz, L = red(luz * (1 - L)), red(L)
        luz = luz / np.maximum(1 - L, 1e-4)
    tr = lambda v: np.floor(v * 255 + rng.random(v.shape) * 0.999)
    S, B = tr(1 - L), tr((1 - L) * np.clip(luz, 0, 1))
    im = Image.fromarray(np.clip(np.dstack([255 - S, 255 - S, 255 - S + np.minimum(B, S)]), 0, 255).astype(np.uint8))
    im.save(ruta + ".webp", lossless=True, quality=90, method=6)
    im.save(ruta + ".png")
    print(os.path.basename(ruta), im.size, os.path.getsize(ruta + ".webp") // 1024, "KB")


def guarda(A, ruta, q, qa):
    c = np.clip(A[..., :3], 0, 1)
    s = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    im = Image.fromarray((np.dstack([s, np.clip(A[..., 3], 0, 1)]) * 255 + 0.5).astype(np.uint8))
    im.save(ruta + ".webp", quality=q, alpha_quality=qa, method=6, exact=True)
    im.save(ruta + ".png")
    print(os.path.basename(ruta), os.path.getsize(ruta + ".webp") // 1024, "KB")


if __name__ == "__main__":
    cid, hj, sal = sys.argv[1:4]
    s = modelos.COCHES[cid]()
    h = json.load(open(hj))
    guarda_sucio(pintura(s, h), os.path.join(sal, f"{cid}_pintura"), 512)
    guarda(lunas(s, h), os.path.join(sal, f"{cid}_lunas"), 72, 84)
