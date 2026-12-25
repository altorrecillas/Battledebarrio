#!/usr/bin/env python3
"""Plantas de la costa que no son pinos: chopo plateado, palmera canaria, adelfa, planta baja de parterre y hojas caídas.

    bash gpu.sh blender -P tools/blender/env/costa_plantas.py -- hojas [celdas…]   # celdas del atlas (sin nombres: todas, también las de pino)
    python3 tools/blender/env/costa_plantas.py atlas                              # junta el atlas de hojas
    python3 tools/blender/env/costa_plantas.py modelos [ids…]                     # GLB + manifiesto (también los pinos)

La base común (atlas, esqueletos, tubos, tarjetas, GLB) está en costa_pinos.py.
"""
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)
import costa_pinos as P  # noqa: E402

# ------------------------------------------------------------------------------------------------------------------ celdas de hojas
CHOPO_HAZ = np.array(((0.082, 0.128, 0.040), (0.105, 0.155, 0.048), (0.068, 0.108, 0.038)))
CHOPO_ENVES = np.array((0.46, 0.475, 0.40))                         # fieltro blanco
ADELFA = np.array(((0.066, 0.112, 0.042), (0.085, 0.138, 0.050), (0.056, 0.094, 0.038)))


def f_chopo(lob):
    """hoja de chopo blanco: ovalada y dentada en gajos (lob 0-1)."""
    def f(t):
        t = np.clip(t, 0, 1)
        b = np.sin(np.pi * t ** 0.62) ** 0.75
        return b * (1 - lob * 0.33 * (0.5 + 0.5 * np.cos(t * 2 * np.pi * 3.2 + 0.6))) + 0.012
    return f


def f_lanza(t):
    t = np.clip(t, 0, 1)
    return np.sin(np.pi * t ** 0.85) ** 0.85 * (1 - 0.15 * t) + 0.02


def f_oval(t):
    return np.sin(np.pi * np.clip(t, 0, 1) ** 0.8) ** 0.7 + 0.03


def celda_chopo(m, W, H, var):
    """ramita con hojas de rabillo largo, cada una mirando a un sitio: unas enseñan el haz verde y otras el envés blanco."""
    rng = m.rng
    plata = (0.16, 0.40)[var]
    madre = P.curva(rng, (0, -0.01, 0), rng.uniform(-0.12, 0.12), H * 0.84, 12, 0.2, 0, 0.22)
    m.rama(madre, 0.0042, 0.0017, (0.30, 0.285, 0.22), 6)
    ramas = [madre]
    for j in range(7):
        i = int(12 * (0.10 + 0.70 * j / 7))
        a = (1 if (j + var) % 2 else -1) * math.radians(rng.uniform(38, 62))
        q = P.curva(rng, madre[i], a, H * rng.uniform(0.26, 0.40) * (1.15 - 0.4 * j / 7), 8, 0.3, rng.uniform(-0.15, 0.25), 0.2)
        q = q[np.abs(q[:, 0]) < W / 2 - 0.04]
        if len(q) > 3:
            m.rama(q, 0.0026, 0.0012, (0.33, 0.31, 0.24), 5)
            ramas.append(q)
    n = 0
    for q in ramas:
        k = 12 if q is madre else 11
        for j in range(k):
            t = 0.16 + 0.84 * (j + rng.uniform(0, 0.6)) / k
            i = min(int(t * (len(q) - 1)), len(q) - 1)
            a = math.atan2(q[min(i + 1, len(q) - 1)][0] - q[max(i - 1, 0)][0], q[min(i + 1, len(q) - 1)][1] - q[max(i - 1, 0)][1]) + (1 if j % 2 else -1) * math.radians(rng.uniform(25, 80))
            z = rng.uniform(-0.05, 0.06)
            pec = rng.uniform(0.018, 0.034)
            d = np.array((math.sin(a), math.cos(a), rng.uniform(-0.5, 0.5)))
            b = q[i] + d * pec + (0, 0, z)
            L = rng.uniform(0.040, 0.064) * (0.8 if t > 0.92 else 1)
            fin = b + d * L
            if abs(fin[0]) > W / 2 - 0.008 or abs(b[0]) > W / 2 - 0.01 or fin[1] > H - 0.008 or fin[1] < 0.004 or b[1] < 0.004:
                continue
            m.rama([q[i], q[i] + d * pec * 0.5 + (0, 0, z * 0.6), b], 0.0008, 0.0007, (0.42, 0.44, 0.24), 4)
            up = np.array((rng.normal(0, 0.55), rng.normal(0, 0.55), 1.0))
            if rng.random() < plata:
                up = -up
            lob = rng.uniform(0.2, 1.0)
            m.hoja(b, d, up, L, L * rng.uniform(0.74, 0.95), f_chopo(lob), CHOPO_HAZ[rng.integers(0, 3)] * rng.uniform(0.85, 1.2), CHOPO_ENVES * rng.uniform(0.82, 1.05),
                   pliegue=rng.uniform(0.05, 0.3), curva=rng.uniform(-0.05, 0.22), nervio=(0.32, 0.36, 0.16), nervios=5, abre=0.8, nt=22, ns=5, rug=0.38, onda=0.03)
            n += 1


def celda_adelfa(m, W, H, var):
    """tallos de adelfa: verticilos de tres hojas de lanza, correosas y con el nervio claro."""
    rng = m.rng
    tallos = [(0.0, 0.0, 0.80), (-0.02, -0.42, 0.62), (0.02, 0.45, 0.60)] if var == 0 else [(0.0, 0.05, 0.72), (0.015, 0.38, 0.62), (-0.015, -0.36, 0.66), (0, -0.7, 0.4)]
    for x, a, L in tallos:
        q = P.curva(rng, (x, -0.01, rng.uniform(-0.02, 0.02)), a, H * L, 12, 0.35, rng.uniform(-0.05, 0.1), 0.12)
        q = q[np.abs(q[:, 0]) < W / 2 - 0.05]
        m.rama(q, 0.0040, 0.0024, (0.24, 0.26, 0.13), 6)
        nv = int(9 * L / 0.7)
        for v in range(nv):
            t = 0.20 + 0.80 * v / (nv - 1)
            fi = t * (len(q) - 1)
            i = min(int(fi), len(q) - 2)
            p = q[i] + (q[i + 1] - q[i]) * (fi - i)
            tg = q[i + 1] - q[i]
            tg = tg / np.linalg.norm(tg)
            s1 = np.cross(tg, (0, 0, 1.0))
            s1 /= np.linalg.norm(s1)
            s2 = np.cross(s1, tg)
            az = v * 1.05 + rng.uniform(0, 6)
            abre = math.radians(rng.uniform(42, 66) * (1.0 - 0.55 * t ** 3))
            for j in range(3):
                b = az + j * 2.094 + rng.normal(0, 0.15)
                lado = math.cos(b) * s1 + math.sin(b) * s2
                d = math.cos(abre) * tg + math.sin(abre) * lado
                Lh = rng.uniform(0.105, 0.145) * (1 - 0.35 * max(0, t - 0.75) / 0.25)
                fin = p + d * Lh
                if abs(fin[0]) > W / 2 - 0.006 or fin[1] > H - 0.006 or fin[1] < 0.004:
                    Lh *= 0.7
                    fin = p + d * Lh
                    if abs(fin[0]) > W / 2 - 0.004 or fin[1] > H - 0.004 or fin[1] < 0.004:
                        continue
                up = tg * 1.0 - lado * 0.35 + rng.normal(0, 0.12, 3)
                if up[2] < 0 and rng.random() < 0.6:
                    up = up * (1, 1, -1)
                c = ADELFA[rng.integers(0, 3)] * rng.uniform(0.85, 1.2) * (1.0 + 0.3 * (t > 0.9))
                if rng.random() < 0.03:
                    c = np.array((0.34, 0.27, 0.06))
                m.hoja(p, d, up, Lh, Lh * rng.uniform(0.155, 0.20), f_lanza, c, c * 1.45 + 0.03, pliegue=0.25, curva=rng.uniform(0.0, 0.16), nervio=(0.30, 0.34, 0.13), nervios=16, abre=0.25, nt=20, ns=4, rug=0.36)


def flor5(m, c, n, r, col, garganta):
    """flor de adelfa: cinco pétalos en molinillo."""
    rng = m.rng
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, (0.3, 1.0, 0.2))
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    g = rng.uniform(0, 6)
    tono = rng.uniform(0.85, 1.12)
    for j in range(5):
        an = g + j * 2 * np.pi / 5
        d = math.cos(an) * a + math.sin(an) * b
        lado = np.cross(n, d)
        nt, nx = 8, 7
        t, x = np.linspace(0, 1, nt)[:, None], np.linspace(-1, 1, nx)[None]
        w = r * 0.62 * (0.24 + 0.86 * t ** 0.9) * np.where(t > 0.86, np.sqrt(np.clip(1 - ((t - 0.86) / 0.17) ** 2, 0, 1)), 1)
        asim = 0.30 * r * t ** 1.4                                    # el pétalo se tuerce: molinillo
        V = np.asarray(c) + (t * r)[..., None] * d + (x * w + asim)[..., None] * lado + ((0.30 * r * t * (1 - t) + 0.10 * r * (x + 0.4) * t) + 0.07 * r * np.sin(6 * t + j))[..., None] * n
        k = np.clip(1 - t / 0.30, 0, 1) + 0 * x
        cc = np.asarray(col) * tono * (0.86 + 0.22 * t + 0.05 * np.cos(x * 9))[..., None] * (1 - k[..., None]) + np.asarray(garganta) * k[..., None]
        q = np.arange(nt * nx).reshape(nt, nx)
        A, B, C, D = q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]
        m.pon(V, np.concatenate([np.stack([A, B, C], -1).reshape(-1, 3), np.stack([A, C, D], -1).reshape(-1, 3)]), np.clip(cc, 0, 1).reshape(-1, 3), r=0.6)


def celda_flor(m, W, H, var):
    """ramo de adelfa: corimbo de flores y capullos sobre unas hojas."""
    rng = m.rng
    m.rama(P.curva(rng, (0, -0.01, -0.03), 0.02, H * 0.6, 7, 0, 0.1, 0.1), 0.0030, 0.002, (0.24, 0.26, 0.13))
    for j in range(7):
        a = rng.uniform(-1.9, 1.9)
        c = ADELFA[rng.integers(0, 3)] * rng.uniform(0.9, 1.2)
        L = rng.uniform(0.085, 0.115)
        d = np.array((math.sin(a), math.cos(a), -0.1))
        p = np.array((0, H * rng.uniform(0.18, 0.42), -0.03))
        if abs((p + d * L)[0]) < W / 2 - 0.004 and 0.004 < (p + d * L)[1] < H:
            m.hoja(p, d, (0, 0, 1), L, L * 0.19, f_lanza, c, nervio=(0.30, 0.34, 0.13), nervios=16, abre=0.25, rug=0.36)
    rosa, garg = ((0.70, 0.155, 0.265), (0.80, 0.42, 0.33)) if var == 0 else ((0.76, 0.27, 0.36), (0.85, 0.55, 0.42))
    c0 = np.array((0, H * 0.60, 0.0))
    for j in range(15):
        z = 1 - (j + 0.5) / 15 * 0.95
        r = math.sqrt(max(0, 1 - z * z))
        a = j * 2.39996 + var
        n = np.array((r * math.cos(a), r * math.sin(a), z))
        c = c0 + n * np.array((0.070, 0.062, 0.045)) * rng.uniform(0.85, 1.1)
        m.rama([c0 - (0, 0.03, 0.04), c], 0.0012, 0.001, (0.30, 0.25, 0.13), 4)
        flor5(m, c, n + rng.normal(0, 0.22, 3) + (0, 0, 0.25), rng.uniform(0.021, 0.026), rosa, garg)
    for j in range(9):                                                # capullos
        a = rng.uniform(0, 6.28)
        c = c0 + (math.cos(a) * rng.uniform(0.02, 0.08), math.sin(a) * 0.055 + 0.02, 0.045)
        d = np.array((math.cos(a) * 0.4, math.sin(a) * 0.5 + 0.5, 0.35))
        q = c + np.linspace(0, 1, 6)[:, None] * d * 0.022
        q[:, 0] = np.clip(q[:, 0], -W / 2 + 0.006, W / 2 - 0.006)
        m.rama(q, 0.0024, 0.0008, np.array(rosa) * 0.8, 6, 0.5)


def celda_fronda(m, W, H, var):
    """hoja de palmera canaria (crece hacia +x): raquis amarillento, folíolos en varios planos; la seca, parda, cerrada y rota."""
    rng = m.rng
    seca = var == 1
    L, y0 = W * (0.90 if not seca else 0.93), H / 2
    s = np.linspace(0, 1, 60)
    raq = np.stack([s * L, y0 + 0.02 * np.sin(s * 5 + 1), 0 * s], 1)
    m.rama(raq, 0.026, 0.004, (0.40, 0.29, 0.16) if seca else (0.33, 0.34, 0.12), 8, 0.6)
    n = 96 if not seca else 88
    for lado in (-1, 1):
        for j in range(n):
            t = 0.06 + 0.93 * (j + rng.uniform(-0.2, 0.2)) / n
            pinche = t < 0.15                                         # abajo, espinas
            perfil = (0.10 + 0.9 * min(1, max(0, (t - 0.12)) / 0.22)) * (1 - 0.62 * max(0, t - 0.45) / 0.55)
            Lh = 0.66 * perfil * rng.uniform(0.9, 1.08) if not pinche else rng.uniform(0.05, 0.12)
            if seca:
                Lh *= rng.uniform(0.55, 1.0)
                if rng.random() < 0.10:
                    continue
            ang = math.radians((66 - 38 * t) if not seca else rng.uniform(10, 34)) * rng.uniform(0.88, 1.12)
            z = rng.choice((-0.42, -0.1, 0.25, 0.5)) * rng.uniform(0.7, 1.2)
            d = np.array((math.cos(ang), lado * math.sin(ang), z))
            d /= np.linalg.norm(d)
            k = 9
            u = np.linspace(0, 1, k)[:, None]
            p0 = np.array((t * L, y0 + 0.02 * math.sin(t * 5 + 1), 0.0))
            cae = rng.uniform(0.0, 0.10) + (0.12 if seca else 0)
            eje = p0 + u * Lh * d + (u ** 2) * Lh * np.array((cae, 0, -0.18)) + (0 if not seca else 1) * np.sin(u * 4 + rng.uniform(0, 6)) * 0.02 * np.array((0, 1, 0))
            w = (0.0135 if not seca else 0.0095) * np.where(u < 0.12, 0.55 + 3.75 * u, 1 - (np.maximum(u - 0.12, 0) / 0.9) ** 2.2) * (0.6 if pinche else 1)
            sd = np.cross(d, (0, 0, 1.0))
            sd /= np.linalg.norm(sd)
            nn = np.cross(sd, d)
            V = np.stack([eje - w * sd + 0.45 * w * nn, eje, eje + w * sd + 0.45 * w * nn], 1)
            if np.abs(V[..., 1] - y0).max() > H / 2 - 0.012 or V[..., 0].max() > W - 0.01:
                f = min((H / 2 - 0.014) / max(np.abs(V[..., 1] - y0).max(), 1e-6), 1)
                V[..., 1] = y0 + (V[..., 1] - y0) * f
                V[..., 0] = np.minimum(V[..., 0], W - 0.012)
            q = np.arange(k * 3).reshape(k, 3)
            A, B, C, D = q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]
            if seca:
                c = np.array(((0.41, 0.30, 0.175), (0.33, 0.235, 0.135), (0.27, 0.205, 0.14)))[rng.integers(0, 3)] * rng.uniform(0.75, 1.15)
                c = c[None, None] * (0.85 + 0.25 * u)[..., None]
            else:
                c = np.array(((0.085, 0.128, 0.044), (0.105, 0.148, 0.050), (0.074, 0.112, 0.043)))[rng.integers(0, 3)] * rng.uniform(0.85, 1.18)
                pt = np.clip((u - 0.86) / 0.14, 0, 1) * (rng.random() < 0.5)
                c = (c * (1 - pt) + np.array((0.34, 0.26, 0.14)) * pt)[:, None]
            c = np.repeat(c, 3, 1) if c.shape[1] == 1 else c
            c = c.reshape(k, -1, 3) * np.array((1.0, 1.35, 1.0))[None, :, None]
            m.pon(V, np.concatenate([np.stack([A, B, C], -1).reshape(-1, 3), np.stack([A, C, D], -1).reshape(-1, 3)]), np.clip(c, 0.01, 1).reshape(-1, 3), r=0.5 if not seca else 0.8)


def celda_datiles(m, W, H, var):
    """racimo de dátiles colgante (crece hacia arriba en la celda): varillas naranjas con frutos."""
    rng = m.rng
    m.rama(P.curva(rng, (0, -0.01, 0), 0.0, H * 0.35, 6, 0, 0, 0.1), 0.012, 0.008, (0.55, 0.30, 0.07))
    for j in range(46):
        a = rng.uniform(-1.35, 1.35)
        q = P.curva(rng, (0, H * rng.uniform(0.12, 0.34), rng.uniform(-0.03, 0.03)), a, H * rng.uniform(0.4, 0.78), 9, 0.45, rng.uniform(-0.1, 0.2), 0.2)
        q = q[(np.abs(q[:, 0]) < W / 2 - 0.012) & (q[:, 1] < H - 0.012)]
        if len(q) < 4:
            continue
        m.rama(q, 0.0026, 0.0018, (0.60, 0.34, 0.08), 4)
        for i in range(2, len(q)):
            for _ in range(2):
                c = q[i] + rng.normal(0, 0.008, 3)
                r = rng.uniform(0.006, 0.0085)
                m.rama([c - (0, r * 1.3, 0), c - (0, r * 0.7, 0), c, c + (0, r * 0.7, 0), c + (0, r * 1.3, 0)], r, r * 0.8, np.array((0.62, 0.30, 0.05)) * rng.uniform(0.6, 1.1), 6, 0.45)


def celda_mata(m, W, H, var):
    """planta baja de parterre: tallos con hojitas opuestas; la 2, con cabezuelas de flor roja."""
    rng = m.rng
    vd = np.array(((0.105, 0.145, 0.058), (0.135, 0.175, 0.072), (0.085, 0.120, 0.052)))
    n = 13 if var == 0 else 11
    for j in range(n):
        a = -1.05 + 2.1 * (j + rng.uniform(0.1, 0.9)) / n
        L = H * rng.uniform(0.6, 0.92) * (1 - 0.25 * abs(a))
        q = P.curva(rng, (rng.uniform(-0.015, 0.015), -0.005, rng.uniform(-0.03, 0.03)), a, L, 10, 0.45, rng.uniform(-0.12, 0.2), 0.16)
        q = q[(np.abs(q[:, 0]) < W / 2 - 0.02)]
        if len(q) < 5:
            continue
        m.rama(q, 0.0021, 0.0011, (0.24, 0.23, 0.12), 5)
        nh = 11 if var == 0 else 8
        for i in range(nh):
            t = 0.12 + (0.88 if var == 0 else 0.7) * i / nh
            fi = t * (len(q) - 1)
            k = min(int(fi), len(q) - 2)
            p = q[k] + (q[k + 1] - q[k]) * (fi - k)
            tg = q[k + 1] - q[k]
            tg = tg / np.linalg.norm(tg)
            s1 = np.cross(tg, (0, 0, 1.0))
            s2 = np.cross(s1, tg)
            az = i * 1.57 + rng.uniform(-0.3, 0.3)
            for sg in (1, -1):
                lado = sg * (math.cos(az) * s1 + math.sin(az) * s2)
                d = tg * 0.62 + lado * 0.8
                Lh = rng.uniform(0.022, 0.034)
                f = p + d * Lh
                if abs(f[0]) > W / 2 - 0.004 or f[1] > H - 0.004 or f[1] < 0.003:
                    continue
                c = vd[rng.integers(0, 3)] * rng.uniform(0.85, 1.2) * (0.85 + 0.35 * t)
                m.hoja(p, d, tg - lado * 0.3 + rng.normal(0, 0.2, 3), Lh, Lh * 0.46, f_oval, c, c * 1.5 + 0.02, pliegue=0.25, curva=0.1, nt=7, ns=2, nervios=4, rug=0.55)
        if var == 1:
            p, tg = q[-1], q[-1] - q[-2]
            for i in range(26):                                       # cabezuela: florecillas de cinco lóbulos
                z = 1 - (i + 0.5) / 26 * 0.9
                r = math.sqrt(1 - z * z)
                an = i * 2.4
                nr = np.array((r * math.cos(an), 0.25 + r * math.sin(an) * 0.8, z))
                c = p + nr * 0.017
                if abs(c[0]) > W / 2 - 0.008 or c[1] > H - 0.008:
                    continue
                flor5(m, c, nr, 0.0062, np.array((0.62, 0.035, 0.030)) * rng.uniform(0.8, 1.1), (0.72, 0.22, 0.05))


def celda_hojarasca(m, W, H, var):
    """hojas de chopo caídas y secas, sueltas, con algunas agujas."""
    rng = m.rng
    cols = np.array(((0.40, 0.29, 0.10), (0.30, 0.20, 0.095), (0.22, 0.145, 0.08), (0.44, 0.36, 0.12)))
    for j in range(110):
        r, a = abs(rng.normal(0, 0.17)), rng.uniform(0, 6.283)
        p = np.array((r * math.cos(a), H / 2 + r * math.sin(a), 0.004 + 0.0006 * j))
        g = rng.uniform(0, 6.283)
        d = np.array((math.cos(g), math.sin(g), rng.uniform(-0.05, 0.2)))
        L = rng.uniform(0.045, 0.075)
        f = p + d * L
        if max(abs(p[0]), abs(f[0])) > W / 2 - 0.045 or min(p[1], f[1]) < 0.045 or max(p[1], f[1]) > H - 0.045:
            continue
        up = np.array((rng.normal(0, 0.3), rng.normal(0, 0.3), 1.0)) * (1 if rng.random() < 0.55 else -1)
        c = cols[rng.integers(0, 4)] * rng.uniform(0.75, 1.15)
        m.rama([p - d * 0.028, p - d * 0.012 + (0, 0, 0.004), p], 0.0008, 0.0008, (0.30, 0.22, 0.12), 4)
        m.hoja(p, d, up, L, L * rng.uniform(0.7, 0.92), f_chopo(rng.uniform(0.2, 1)), c, np.array((0.42, 0.37, 0.27)) * rng.uniform(0.8, 1.1), pliegue=rng.uniform(0.1, 0.7), curva=rng.uniform(-0.25, 0.35),
               nervio=c * 1.3, nervios=5, abre=0.8, nt=18, ns=5, rug=0.7, onda=0.06)
    n = 120
    p = rng.normal(0, 0.15, (n, 2)) + (0, H / 2)
    a = rng.uniform(0, 6.28, n)
    s = np.linspace(-0.5, 0.5, 5) * 0.08
    Q = np.zeros((n, 5, 3))
    Q[..., 0], Q[..., 1], Q[..., 2] = p[:, :1] + s * np.cos(a)[:, None], p[:, 1:] + s * np.sin(a)[:, None], 0.003 + s ** 2
    ok = (np.abs(Q[..., 0]).max(1) < W / 2 - 0.01) & (Q[..., 1].min(1) > 0.01) & (Q[..., 1].max(1) < H - 0.01)
    m.hebras(Q[ok], P.PARDO_PINO[rng.integers(0, 3, ok.sum())], 0.0009, 0.6, rug=0.8)


def f_platano(lob):
    """medio ancho de la hoja del plátano de sombra: tres lóbulos agudos por lado."""
    def f(t):
        t = np.asarray(t, float)
        base = np.interp(t, [0, 0.06, 0.20, 0.27, 0.36, 0.50, 0.57, 0.68, 0.80, 1.0], [0.02, 0.34, 0.80, 0.62, 0.62, 1.0, 0.66, 0.40, 0.34, 0.0])
        return base * (1 + 0.05 * np.sin(t * 40 + lob * 6))
    return f


def celda_platano(m, W, H, var):
    """ramita de plátano de sombra joven: hojas palmeadas de 9 a 14 cm, alternas, en dos o tres planos."""
    rng = m.rng
    madre = P.curva(rng, (0, -0.01, 0), 0.05, H * 0.80, 12, 0.22, 0, 0.2)
    m.rama(madre, 0.0048, 0.0018, (0.24, 0.20, 0.13), 6)
    ramas = [madre]
    for j in range(5):
        i = int(12 * (0.12 + 0.62 * j / 5))
        q = P.curva(rng, madre[i], (1 if j % 2 else -1) * math.radians(rng.uniform(38, 60)), H * rng.uniform(0.28, 0.40) * (1.15 - 0.4 * j / 5), 8, 0.3, 0.05, 0.2)
        q = q[np.abs(q[:, 0]) < W / 2 - 0.06]
        if len(q) > 3:
            m.rama(q, 0.0028, 0.0013, (0.26, 0.23, 0.14), 5)
            ramas.append(q)
    for q in ramas:
        k = 9 if q is madre else 6
        for j in range(k):
            t = 0.2 + 0.8 * (j + rng.uniform(0, 0.6)) / k
            i = min(int(t * (len(q) - 1)), len(q) - 1)
            a = math.atan2(q[min(i + 1, len(q) - 1)][0] - q[max(i - 1, 0)][0], q[min(i + 1, len(q) - 1)][1] - q[max(i - 1, 0)][1]) + (1 if j % 2 else -1) * math.radians(rng.uniform(20, 75))
            d = np.array((math.sin(a), math.cos(a), rng.uniform(-0.4, 0.4)))
            z = rng.uniform(-0.05, 0.07)
            b = q[i] + d * rng.uniform(0.02, 0.045) + (0, 0, z)
            L = rng.uniform(0.075, 0.118)
            fin = b + d * L
            if abs(fin[0]) > W / 2 - 0.02 or abs(b[0]) > W / 2 - 0.05 or fin[1] > H - 0.012 or min(fin[1], b[1]) < 0.03:
                continue
            m.rama([q[i], (q[i] + b) / 2 + (0, 0, z * 0.2), b], 0.0011, 0.0009, (0.30, 0.30, 0.13), 4)
            up = np.array((rng.normal(0, 0.45), rng.normal(0, 0.45), 1.0)) * (-1 if rng.random() < 0.14 else 1)
            c = np.array(((0.098, 0.150, 0.045), (0.120, 0.172, 0.052), (0.082, 0.128, 0.042)))[rng.integers(0, 3)] * rng.uniform(0.85, 1.18)
            m.hoja(b, d, up, L, L * rng.uniform(1.0, 1.15), f_platano(rng.uniform(0, 1)), c, (0.19, 0.235, 0.115), pliegue=rng.uniform(0.05, 0.3), curva=rng.uniform(-0.05, 0.25),
                   nervio=(0.27, 0.31, 0.12), nervios=4, abre=0.9, nt=30, ns=5, rug=0.5, onda=0.03)


P.HACE.update({'chopo_1': (celda_chopo, 0), 'chopo_2': (celda_chopo, 1), 'platano_1': (celda_platano, 0), 'adelfa_1': (celda_adelfa, 0), 'adelfa_2': (celda_adelfa, 1),
               'flor_1': (celda_flor, 0), 'flor_2': (celda_flor, 1), 'fronda': (celda_fronda, 0), 'fronda_seca': (celda_fronda, 1), 'datiles': (celda_datiles, 0),
               'mata_1': (celda_mata, 0), 'mata_2': (celda_mata, 1), 'hojarasca': (celda_hojarasca, 0)})


# ------------------------------------------------------------------------------------------------------------------------ modelos
u_ = P.unit


def esqueleto(c, rng):
    """tronco, ramas madre hacia cada masa y ramas finas. c: ver FRONDOSOS."""
    E = P.Esq()
    pts = P.tuerce(P.bezier(c['tronco'], c['n']), rng, c['sinuoso'], 1.2)
    pts = np.concatenate([[pts[0] - (0, 0.28, 0)], pts])
    tr = E.cadena(pts)
    y = np.array([p[1] for p in E.p])
    masas = c['masas'](rng)
    for k, (m, r) in enumerate(sorted(masas, key=lambda q: -np.hypot(q[0][0], q[0][2]))):
        if k > c['madres'] * len(masas):
            break
        a = min(max(c['cruz'], m[1] - np.hypot(m[0], m[2]) * c['sube'] - 0.2), pts[-1][1] - 0.3)
        i = tr[int(np.argmin(np.abs(y[:len(tr)] - a)))]
        p0, d = E.p[i], m - E.p[i]
        L = np.linalg.norm(d)
        plano = d * (1, 0, 1)
        q = P.bezier([p0, p0 + plano * 0.22 + (0, d[1] * 0.10, 0), p0 + plano * 0.72 + (0, d[1] * 0.50, 0), m - (0, r[1] * 0.4, 0)], max(5, int(L / 0.2)))
        E.cadena(P.tuerce(q, rng, c['sinuoso'] + 0.03, 1.6)[1:], i)
    masas = P.tiende(E, masas, rng, len(tr), int(np.argmin(np.abs(y[:len(tr)] - c['cruz']))), di=0.7)
    A, M = P.atractores(rng, masas, c['por'], 0.9)
    P.coloniza(E, A, M, rng, di=0.9, dk=0.20, paso=0.17, tropismo=(0, c['trop'], 0), desde=int(np.argmin(np.abs(y - c['cruz']))))
    E.cierra(r_punta=0.0040, r_tronco=c['r'], suaviza=2, fijos=len(tr))
    it = np.array(tr)
    Y = np.cumsum(np.concatenate([[0], np.linalg.norm(np.diff(E.P[it], axis=0), axis=1)]))
    q = E.r[it]
    w = np.exp(-0.5 * ((Y[:, None] - Y[None]) / 0.6) ** 2)
    q = (w * q[None]).sum(1) / w.sum(1)
    E.r[it] = np.minimum.accumulate(q / q[0] * c['r'] * (1 - 0.08 * Y / Y[-1]))
    return E, tr, masas, Y


def frondoso(pid):
    """chopo y plátano joven: mismo procedimiento que los pinos, con otra forma de copa y otras hojas."""
    c = FRONDOSOS[pid]
    rng = np.random.default_rng(c['semilla'])
    E, tr, masas, Y = esqueleto(c, rng)
    it, H, centro = np.array(tr), c['h'], np.array(c['centro'], float)
    ramas_ = np.unique(E.rama)
    fase = dict(zip(ramas_, np.random.default_rng(5).random(len(ramas_))))
    pu = np.array([i for i in range(len(tr), len(E.P)) if E.r[i] < 0.0125 and E.largo[i] < 0.45])
    pes = np.where(E.largo[pu] == 0, 2.5, 1.0)
    ns = c['sprays']
    el = rng.choice(pu, ns, replace=len(pu) < ns, p=pes / pes.sum())
    mc, mr, ms = np.array([m[0] for m in masas]), np.array([m[1] for m in masas]), np.array(E.m)
    fuera = u_((E.P[el] - mc[ms[el]]) / mr[ms[el]])
    Y_ = u_(E.dir[el] * 0.7 + fuera * 0.5 + np.array((0, c['alza'], 0)) + rng.normal(0, 0.36, (ns, 3)))
    Z = u_(fuera * 0.7 + np.array((0, 0.5, 0)) + rng.normal(0, 0.6, (ns, 3)))
    nombre, alto0 = c['celdas'], c['alto']
    alto = alto0 * rng.uniform(0.84, 1.14, ns)
    B = E.P[el] - Y_ * (alto * 0.08)[:, None] + rng.normal(0, 0.05, (ns, 3))
    copa = P.Copa(B + Y_ * (alto * 0.5)[:, None], 0.30 * alto ** 2, 0.32, 0.8)
    A = P.Arbol(E, masas, copa, H, centro, fase, aleteo=c['aleteo'])
    cual = rng.choice(len(nombre), ns, p=c['reparto'])
    jit = rng.random(ns)
    hojas = [P.tarjetas(n_, B[m], Y_[m], Z[m], alto[m], nu=1, nv=1 if c.get('plana') else 2, cae=rng.uniform(0.0, 0.18 if c.get('plana') else 0.32, m.sum()), comba=0.0, atrib=A.atr(el[m], jit[m]), normales=A.nor(el[m], Y_[m]))
             for k, n_ in enumerate(nombre) for m in [cual == k]]
    pie = P.base_tronco(rng, c['r'], alto=c['pie'][0], n=5, k=c['pie'][1])
    s_ = Y - 0.28

    def tronco(paso, lados, rel):
        s = np.concatenate([np.arange(-0.28, 2.4, paso), np.arange(2.4, s_[-1] - 0.1, paso * c['paso_alto']), [s_[-1]]])
        X = np.stack([np.interp(s, s_, E.P[it][:, k]) for k in range(3)], 1)
        R = np.interp(s, s_, E.r[it])
        vi = np.interp(s, s_, A.nudo(it)[1][:, 1])[:, None] * np.clip(0.5 + s / 0.5, 0.45, 1)[:, None]
        return P.tubo(X, R, c['corteza'][0], lados, lambda P_, r_: (np.stack([np.clip(P_[:, 1] / H, 0, 1) ** 1.7, 0 * s, 0 * s], 1), np.concatenate([np.full((len(s), 1), 0.5), vi], 1)),
                      vueltas_u=c['vueltas'], relieve_=rel, forma=lambda ang, i: pie(s[i])(ang), v0=0.97, salto=(0.14, 0.5))
    lad = lambda r: 8 if r > 0.09 else 6 if r > 0.05 else 4 if r > 0.026 else 3
    t0 = tronco(c['paso'], c['lados'], 1.0)
    cort0 = P.junta([t0, P.ramas(E, A.nudo, c['rmin'], lad, *c['corteza'], salta=tr, tol=lambda r: 0.16 * r + (0.016 if r > 0.02 else 0.034), corte=0.035)])
    k1 = rng.permutation(ns)[:int(ns * c['queda'])]
    h1 = [P.tarjetas(n_, B[q], Y_[q], Z[q], alto[q] * 1.55, nu=1, nv=1, cae=0.08, comba=0.0, atrib=A.atr(el[q], jit[q]), normales=A.nor(el[q], Y_[q])) for k, n_ in enumerate(nombre) for q in [k1[cual[k1] == k]]]
    cort1 = P.junta([tronco(0.5, 10, 0.6), P.ramas(E, A.nudo, 0.024, lambda r: 5 if r > 0.08 else 3, *c['corteza'], salta=tr, tol=lambda r: 0.35 * r + 0.04, corte=0.035)])
    q = np.linspace(0, len(tr) - 1, 7).astype(int)[:6]
    col = P.prisma(E.P[it][q], np.maximum(E.r[it][q], 0.04) * np.array((1.2, 1, 1, 1, 1, 1)), 7)
    fo = dict(c['follaje'], atlas='mp_costa', cob=P.cob_media(nombre))
    e = P.escribe(pid, [dict(hojas=P.junta(hojas), corteza=cort0), dict(hojas=P.junta(h1), corteza=cort1)], col, dict(surface='wood', wind=1, lod_dist=c['lod'], foliage='mp_costa'), fo)
    e['notes'] = c['notas']
    print(f'    tronco {len(t0["I"])}, ramas {len(cort0["I"]) - len(t0["I"])}, follaje {sum(len(x["I"]) for x in hojas if x)}; nudos {len(E.P)}')
    return e


def masas_huso(n, r0, y0, y1, ancho, rx, ry, sep=0.42):
    """masas de copa en forma de huso: ancho(t) da el radio de la copa a cada altura."""
    def f(rng):
        out, k = [], 0
        while len(out) < n and k < 9000:
            k += 1
            t = rng.random() ** 0.9
            a, R = rng.uniform(0, 6.283), r0 * ancho(t) * rng.uniform(0.35, 1.0) ** 0.6
            p = np.array((math.cos(a) * R, y0 + (y1 - y0) * t, math.sin(a) * R))
            e = 1.12 - 0.45 * t
            r = np.array((rng.uniform(*rx) * e, rng.uniform(*ry) * e, rng.uniform(*rx) * e))
            if all(np.linalg.norm((p - o) / (1, 1.15, 1)) > sep * (r[0] + q[0]) for o, q in out):
                out.append((p, r))
        return out
    return f


FRONDOSOS = {
    'mp_chopo_01': dict(semilla=7, tronco=[(0, 0, 0), (0.18, 4.5, -0.10), (-0.22, 9.5, 0.18), (0.10, 15.1, 0.0)], n=74, sinuoso=0.05, r=0.235, h=16.0, centro=(0, 8.6, 0),
                        masas=masas_huso(52, 2.9, 3.7, 14.9, lambda t: math.sin(math.pi * (0.16 + 0.80 * t) ** 0.85) ** 0.75, (0.78, 1.25), (0.70, 1.05), 0.36), cruz=2.7, sube=0.95, madres=0.42, por=58, trop=0.16,
                        sprays=2850, plana=True, alza=0.42, celdas=['chopo_1', 'chopo_2'], reparto=[0.62, 0.38], alto=0.60, aleteo=1.0, corteza=('chopo', 'ramita_clara'), vueltas=2, pie=(0.45, 0.30), paso=0.17,
                        paso_alto=2.2, lados=20, rmin=0.0115, queda=0.36, lod=44, follaje=dict(wrap=0.38, trans=[1.05, 1.12, 0.45], transK=1.0, rough=1.0, normalScale=0.55, albedo=1.0, tone=0.7),
                        notas='Chopo blanco de 16 m, copa en huso; hoja verde por el haz y blanquecina por el envés. Pivote en el centro del tronco a cota de suelo.'),
    'mp_platano_joven': dict(semilla=23, tronco=[(0, 0, 0), (0.05, 1.6, 0.03), (-0.05, 3.4, -0.04), (0.04, 5.6, 0.02)], n=32, sinuoso=0.02, r=0.085, h=6.5, centro=(0, 4.3, 0),
                             masas=masas_huso(18, 1.35, 2.7, 5.9, lambda t: math.sin(math.pi * (0.20 + 0.76 * t)) ** 0.6, (0.55, 0.85), (0.46, 0.66), 0.38), cruz=2.15, sube=0.75, madres=0.5, por=60, trop=0.10,
                             sprays=1250, plana=True, alza=0.25, celdas=['platano_1'], reparto=[1.0], alto=0.60, aleteo=0.9, corteza=('chopo', 'ramita_clara'), vueltas=1, pie=(0.18, 0.28), paso=0.13, paso_alto=1.8,
                             lados=14, rmin=0.0065, queda=0.36, lod=36, follaje=dict(wrap=0.36, trans=[1.08, 1.12, 0.40], transK=1.05, rough=1.0, normalScale=0.55, albedo=1.0, tone=0.7),
                             notas='Plátano de sombra joven de acera, 6,5 m. Pivote en el centro del tronco a cota de suelo.'),
}


def palmera(pid='mp_palmera_canaria'):
    rng = np.random.default_rng(3)
    H, yc = 10.2, 6.95                                                 # yc: arranque de las hojas
    s = np.arange(-0.3, 6.66, 0.095)
    X = np.stack([0.10 * np.sin(s * 0.45), s, 0.07 * np.sin(s * 0.33 + 1)], 1)
    X[:, [0, 2]] -= X[np.argmin(np.abs(s)), [0, 2]]
    R = 0.345 + 0.10 * np.exp(-np.maximum(s, 0) / 0.42) + 0.03 * np.sin(s * 0.9 + 1) + 0.15 * P.suave(5.7, 6.6, s)
    C = np.array((np.interp(yc, X[:, 1], X[:, 0]), yc, np.interp(yc, X[:, 1], X[:, 2])))
    puntas, frondas = [], []
    # ---- hojas verdes: espiral, de la vertical a colgar por debajo de la horizontal
    n = 92
    for k in range(n):
        q = (k + 0.5) / n
        a = k * 2.399963 + rng.normal(0, 0.10)
        el = math.radians(84 - 122 * q ** 0.86 + rng.normal(0, 4))
        L = rng.uniform(3.1, 3.75) * (0.80 + 0.20 * min(1, q * 3))
        frondas.append((q, a, el, L, 0))
    for k in range(34):                                                # faldón: hojas secas pegadas al tronco
        a = k * 2.399963 + rng.normal(0, 0.2)
        frondas.append((1 + k / 34, a, math.radians(rng.uniform(-72, -50)), rng.uniform(2.1, 3.0), 1))
    copa = P.Copa(np.array([C + np.array((math.cos(a) * math.cos(e), math.sin(e) - 0.18, math.sin(a) * math.cos(e))) * L * t for _, a, e, L, _ in frondas for t in (0.25, 0.45, 0.65, 0.85)]), 0.33, 0.35, 0.55)

    def fronda(q, a, el, L, seca, ns, nw, jit):
        """tira arqueada en V a lo largo del raquis."""
        rad = np.array((math.cos(a), 0, math.sin(a)))
        lat = np.array((-math.sin(a), 0, math.cos(a)))
        t = np.linspace(0, 1, ns + 1)
        cae = (math.radians(74) * max(0.35, math.cos(el)) if not seca else math.radians(14)) * jit[0]
        ang = el - cae * t ** 1.35
        ang = np.maximum(ang, math.radians(-86))
        d = np.cos(ang)[:, None] * rad + np.sin(ang)[:, None] * np.array((0, 1.0, 0)) + (jit[1] * 0.22 * t ** 1.5)[:, None] * lat
        d = u_(d)
        base = C + rad * (0.30 if not seca else 0.46) * math.cos(el * 0.6) + np.array((0, 0.30 * math.sin(el) - (0.10 + 0.35 * (q - 1) if seca else 0), 0))
        dl = np.concatenate([[0], np.diff(t)]) * L
        Q = base + np.cumsum(d * dl[:, None], 0)
        gi = (jit[2] * (0.35 + 0.9 * t))[:, None]                      # la hoja se tuerce sobre su eje
        up0 = u_(np.cross(np.broadcast_to(lat, d.shape), d))
        up0 = np.where(up0[:, 1:2] < 0, -up0, up0)
        ladoW = u_(lat * np.cos(gi) + up0 * np.sin(gi))
        N = u_(np.cross(ladoW, d))
        N = np.where((N * up0).sum(1, keepdims=True) < 0, -N, N)
        x, y, w, h, m = P.CELDA['fronda_seca' if seca else 'fronda']
        medio = 0.5 * m * h / w * (L / m) * (1.12 if not seca else 1.0)
        v = np.linspace(-1, 1, nw + 1)
        abre = (0.42 * (1 - 0.5 * t) if not seca else 0.15 + 0 * t)     # los folíolos salen en V
        PP = Q[:, None] + ladoW[:, None] * (v[None, :, None] * medio * np.cos(abre)[:, None, None]) + N[:, None] * ((np.abs(v)[None] * np.sin(abre)[:, None] - 0.10 * t[:, None] * np.abs(v)[None]) * medio)[..., None]
        T = P.uv_celda('fronda_seca' if seca else 'fronda', np.repeat(t[:, None], nw + 1, 1), np.repeat(((v + 1) / 2)[None], ns + 1, 0))
        g = u_(PP - C + (0, 0.7, 0))
        Ns = u_(N[:, None] * 0.75 + g * 0.45 + ladoW[:, None] * (-v[None, :, None] * 0.28))
        W = np.zeros(PP.shape)
        W[..., 0] = np.clip(PP[..., 1] / H, 0, 1) ** 1.7
        W[..., 1] = (t[:, None] ** 1.2) * (1.0 if not seca else 0.35)
        W[..., 2] = 0.55 * t[:, None] * np.abs(v)[None]
        V = np.zeros(PP.shape[:2] + (2,))
        V[..., 0] = jit[3]
        V[..., 1] = copa.oclusion(PP.reshape(-1, 3), None, 0.28).reshape(PP.shape[:2]) * (0.62 + 0.38 * P.suave(0.0, 0.22, t))[:, None]
        i = np.arange((ns + 1) * (nw + 1)).reshape(ns + 1, nw + 1)
        I = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
        return P.parte(PP, Ns, T, W, V, I)

    jits = [(rng.uniform(0.75, 1.2), rng.normal(0, 0.8), rng.normal(0, 0.42), rng.random()) for _ in frondas]
    hojas = [fronda(*f, 9 if not f[4] else 5, 2, j) for f, j in zip(frondas, jits)]
    # ---- racimos de dátiles, colgando entre las hojas bajas
    cen = []
    for k in range(7):
        a = k * 0.9 + rng.uniform(0, 0.4)
        rad = np.array((math.cos(a), 0, math.sin(a)))
        b = C + rad * 0.45 + (0, -0.05, 0)
        fin = C + rad * rng.uniform(0.95, 1.25) + (0, rng.uniform(-0.55, -0.25), 0)
        cen.append(P.tubo(P.bezier([b, (b + fin) / 2 + (0, 0.35, 0), fin], 5), np.linspace(0.016, 0.010, 5), 'ramita_clara', 4, lambda p, r: (np.repeat([[0.55, 0.15, 0]], len(p), 0), np.repeat([[0.5, 0.7]], len(p), 0))))
        for g in range(2):
            z = np.array((math.cos(a + 1.57 * g), 0, math.sin(a + 1.57 * g)))
            hojas.append(P.tarjetas('datiles', [fin - (0, -0.02, 0)], [rad * 0.35 + (0, -1.0, 0)], [z], 0.52, ancho=1.0, nu=1, nv=2, cae=0.0, comba=0.0,
                                    atrib=lambda p, t: (np.broadcast_to((0.55, 0.3, 0.1), p.shape), np.broadcast_to((0.6, 0.72), p.shape[:2] + (2,))), normales=lambda p, z_, t: np.broadcast_to(u_(rad + (0, 0.5, 0)), p.shape)))
    # ---- estípite y la «piña» de vainas cortadas bajo la copa
    def viento(p):
        w = np.zeros((len(p), 3))
        w[:, 0] = np.clip(p[:, 1] / H, 0, 1) ** 1.7
        return w

    def tronco(sel, lados, rel):
        x, r = X[sel], R[sel]
        vi = np.clip(0.5 + s[sel] / 0.5, 0.45, 1) * (1 - 0.55 * P.suave(5.0, 6.5, s[sel]))
        return P.tubo(x, r, 'palma', lados, lambda p, r_: (viento(p), np.stack([0 * vi + 0.5, vi], 1)), vueltas_u=4, relieve_=rel)
    vainas = []
    for k in range(78):
        q = k / 78
        a, y = k * 2.399963, 5.75 + 1.05 * q + rng.normal(0, 0.03)
        rad = np.array((math.cos(a), 0, math.sin(a)))
        r0 = np.interp(y, s, R) - 0.03 if y < 6.6 else 0.45 - 0.5 * (y - 6.6)
        b = np.array((np.interp(y, s, X[:, 0]), y, np.interp(y, s, X[:, 2]))) + rad * r0
        L = rng.uniform(0.13, 0.22) * (0.8 + 0.7 * q)
        d = u_(rad * 0.55 + (0, 1.0, 0))
        vi = 0.45 - 0.2 * q
        vainas.append(P.tubo([b - d * 0.05, b + d * L * 0.6, b + d * L], [0.072, 0.056, 0.040], 'ramita_clara', 5, lambda p, r, vi=vi, k=k: (viento(p), np.stack([[k * 0.37 % 1] * len(p), [vi, vi + 0.2, vi + 0.4]], 1)), v0=k * 0.13, tapa=True))
    cort0 = P.junta([tronco(slice(None), 40, 1.0)] + vainas + cen)
    s1 = [0, 3, 6, 12, 24, 36, 48, 60, 66, len(s) - 1]
    s1 = sorted(set(min(k, len(s) - 1) for k in s1))
    m1 = [i for i, f in enumerate(frondas) if f[4] == 0 or i % 2 == 0]
    h1 = P.junta([fronda(*frondas[i], 6 if not frondas[i][4] else 3, 2, jits[i]) for i in m1])
    cort1 = P.junta([tronco(np.array(s1), 14, 0.6)] + vainas[::9])
    fo = dict(atlas='mp_costa', wrap=0.34, trans=[1.08, 1.12, 0.40], transK=0.75, rough=0.9, normalScale=0.6, albedo=1.0, tone=0.45, cob=P.cob_media(['fronda']))
    col = P.prisma(X[[0, 6, 24, 48, 66, len(s) - 1]], R[[0, 6, 24, 48, 66, len(s) - 1]], 9)
    e = P.escribe(pid, [dict(hojas=P.junta(hojas), corteza=cort0), dict(hojas=h1, corteza=cort1)], col, dict(surface='wood', wind=1, lod_dist=44, foliage='mp_costa'), fo)
    e['notes'] = 'Palmera canaria de 10 m, estípite de 0,70 m con cicatrices, 92 hojas y faldón seco. Pivote en el centro del estípite a cota de suelo.'
    return e


def mata_domo(pid, semilla, R, H, tallos, celdas_, reparto, alto, n, flores=0, r=0.016, lod=26, notas='', follaje=None, por=90, n1=0.35):
    """arbusto de muchos tallos desde el suelo, con la copa en masas."""
    rng = np.random.default_rng(semilla)
    E = P.Esq()
    masas = []
    k = 0
    while len(masas) < 16 and k < 5000:
        k += 1
        u, a = rng.random(), rng.uniform(0, 6.283)
        rr = R * 0.72 * math.sqrt(u)
        y = H * (0.82 - 0.30 * u) * rng.uniform(0.75, 1.02) if rng.random() < 0.62 else H * rng.uniform(0.22, 0.42)
        q = np.array((math.cos(a) * rr, y, math.sin(a) * rr))
        z = np.array((rng.uniform(0.26, 0.40), rng.uniform(0.24, 0.36), rng.uniform(0.26, 0.40))) * R / 1.1
        if all(np.linalg.norm(q - o) > 0.56 * (z[0] + w[0]) for o, w in masas):
            masas.append((q, z))
    raiz = E.cadena([(0, -0.10, 0), (0, 0.0, 0)])
    for m, z in masas:
        for j in range(tallos):
            b = np.array((rng.normal(0, 0.10), -0.06, rng.normal(0, 0.10))) * R / 1.1 + np.array((m[0], 0, m[2])) * 0.10
            f = m + rng.normal(0, 0.10, 3) * R - (0, z[1] * 0.5, 0)
            q = P.bezier([b, b + (0, f[1] * 0.45, 0) + (f - b) * 0.10, f - (f - b) * 0.25 + (0, 0.05, 0), f], max(6, int(np.linalg.norm(f - b) / 0.13)))
            E.cadena(P.tuerce(q, rng, 0.025, 1.4), raiz[1])
    # los tallos salen del suelo cada uno por su sitio: no se dibuja el tramo que los une a la raíz
    fijos = len(E.p)
    A, M = P.atractores(rng, masas, por, 0.9)
    P.coloniza(E, A, M, rng, di=0.7, dk=0.13, paso=0.11, tropismo=(0, 0.12, 0), desde=2)
    E.cierra(r_punta=0.0030, r_tronco=r * 3.2, suaviza=1, fijos=2)
    E.r[2:] = np.minimum(E.r[2:], r * 1.15)
    ramas_ = np.unique(E.rama)
    for i in range(2, len(E.P)):                                       # un tono por tallo
        E.rama[i] = i if E.pa[i] == raiz[1] else E.rama[E.pa[i]]
    fase = {k: v for k, v in zip(range(len(E.P)), np.random.default_rng(4).random(len(E.P)))}
    centro = np.array((0, H * 0.35, 0))
    pu = np.array([i for i in range(2, len(E.P)) if E.largo[i] < 0.30 and E.P[i][1] > 0.09 * H])
    pes = np.where(E.largo[pu] == 0, 3.0, 1.0)
    el = rng.choice(pu, n, replace=len(pu) < n, p=pes / pes.sum())
    mc, mr, ms = np.array([m[0] for m in masas]), np.array([m[1] for m in masas]), np.array(E.m)
    fuera = u_((E.P[el] - mc[ms[el]]) / mr[ms[el]])
    Y_ = u_(E.dir[el] * 0.8 + fuera * 0.45 + (0, 0.55, 0) + rng.normal(0, 0.28, (n, 3)))
    Z = u_(fuera * 0.6 + rng.normal(0, 0.7, (n, 3)))
    al = alto * rng.uniform(0.82, 1.12, n)
    B = E.P[el] - Y_ * (al * 0.12)[:, None]
    copa = P.Copa(B + Y_ * (al * 0.5)[:, None], 0.28 * al ** 2 * 1.2, 0.16, 0.9)
    AR = P.Arbol(E, masas, copa, H * 1.6, centro, fase, aleteo=0.7, r_rama=r * 1.2)
    cual, jit = rng.choice(len(celdas_), n, p=reparto), rng.random(n)
    pon = lambda sel, esc, nv: [P.tarjetas(c, B[q], Y_[q], Z[q], al[q] * esc, nu=1, nv=nv, cae=0.16, comba=0.0, atrib=AR.atr(el[q], jit[q]), normales=AR.nor(el[q], Y_[q])) for k, c in enumerate(celdas_) for q in [sel[cual[sel] == k]]]
    hojas = pon(np.arange(n), 1.0, 2)
    h1 = pon(rng.permutation(n)[:int(n * n1)], 1.5, 2)
    if flores:                                                         # cabezuelas en las puntas de fuera: dos tarjetas en cruz
        cand = np.array([i for i in pu if E.largo[i] < 0.02])
        arriba = E.P[cand][:, 1] + 0.5 * np.hypot(E.P[cand][:, 0], E.P[cand][:, 2])
        cand = cand[np.argsort(-arriba)[:max(flores, int(len(cand) * 0.75))]]
        ef = rng.choice(cand, flores, replace=len(cand) < flores)
        ff = u_((E.P[ef] - mc[ms[ef]]) / mr[ms[ef]])
        Yf = u_(ff * 0.6 + (0, 0.8, 0) + rng.normal(0, 0.2, (flores, 3)))
        Zf = u_(np.cross(Yf, rng.normal(size=(flores, 3))))
        hf = 0.17 * rng.uniform(0.85, 1.15, flores)
        Bf = E.P[ef] + Yf * rng.uniform(0.02, 0.12, flores)[:, None] * alto / 0.46 + rng.normal(0, 0.025, (flores, 3))
        jf = rng.random(flores)
        for g in range(2):
            Zg = Zf if g == 0 else np.cross(Yf, Zf)
            for c in range(2):
                q = np.arange(flores) % 5 != 0 if c == 0 else np.arange(flores) % 5 == 0
                t = P.tarjetas(f'flor_{c + 1}', Bf[q], Yf[q], Zg[q], hf[q], nu=1, nv=1, cae=0.05, comba=0.0, atrib=AR.atr(ef[q], jf[q]), normales=AR.nor(ef[q], Yf[q]))
                hojas.append(t)
                if g == 0:
                    q1 = np.where(q)[0][::2]
                    h1.append(P.tarjetas(f'flor_{c + 1}', Bf[q1], Yf[q1], Zg[q1], hf[q1] * 1.4, nu=1, nv=1, cae=0.05, comba=0.0, atrib=AR.atr(ef[q1], jf[q1]), normales=AR.nor(ef[q1], Yf[q1])))
    lad = lambda x: 5 if x > 0.012 else 4 if x > 0.008 else 3
    c0 = P.ramas(E, AR.nudo, r * 0.36, lad, 'ramita_clara', 'ramita_clara', salta=raiz, tol=lambda x: 0.4 * x + 0.012)
    c1 = P.ramas(E, AR.nudo, r * 0.75, lambda x: 3, 'ramita_clara', 'ramita_clara', salta=raiz, tol=lambda x: 0.8 * x + 0.03)
    fo = dict(follaje, atlas='mp_costa', cob=P.cob_media(celdas_))
    e = P.escribe(pid, [dict(hojas=P.junta(hojas), corteza=c0), dict(hojas=P.junta(h1), corteza=c1)], None, dict(surface='grass', wind=1, lod_dist=lod, foliage='mp_costa'), fo)
    e['notes'] = notas
    return e


def adelfa(pid):
    return mata_domo(pid, 5, 1.15, 2.25, 2, ['adelfa_1', 'adelfa_2'], [0.5, 0.5], 0.46, 520, flores=175, r=0.017, lod=30, por=150, n1=0.30,
                     follaje=dict(wrap=0.36, trans=[1.08, 1.12, 0.42], transK=0.9, rough=0.9, normalScale=0.55, albedo=1.0, tone=0.6), notas='Adelfa en flor, 2,3 m de alto y 2,4 m de ancho. Sin colisión. Pivote en el centro a cota de suelo.')


def baja(pid):
    """planta baja de jardinera: cojín de ramitas que nacen del suelo."""
    flor = pid.endswith('flor')
    rng = np.random.default_rng(41 if flor else 40)
    n = 74
    a, u = np.arange(n) * 2.399963 + rng.normal(0, 0.2, n), (np.arange(n) + 0.5) / n
    rr = 0.30 * np.sqrt(u)
    B = np.stack([np.cos(a) * rr, -0.02 + 0.13 * (1 - u) * rng.random(n), np.sin(a) * rr], 1)
    rad = np.stack([np.cos(a), 0 * a, np.sin(a)], 1)
    Y_ = u_(rad * (0.25 + 1.05 * u)[:, None] + (0, 1.0, 0) + rng.normal(0, 0.14, (n, 3)))
    Z = u_(rad + (0, 0.2, 0) + rng.normal(0, 0.6, (n, 3)))
    al = 0.33 * rng.uniform(0.85, 1.15, n) * (1.12 - 0.3 * u)
    copa = P.Copa(B + Y_ * (al * 0.5)[:, None], 0.24 * al ** 2, 0.08, 1.0)
    f = rng.random(n)

    def at(ids):
        def fn(p, t):
            W, V = np.zeros(p.shape), np.zeros(p.shape[:2] + (2,))
            W[..., 1], W[..., 2] = 0.45 * t, 0.6 * t
            V[..., 0], V[..., 1] = f[ids][:, None], copa.oclusion(p.reshape(-1, 3), None, 0.3).reshape(p.shape[:2]) * np.clip(0.5 + p[..., 1] / 0.16, 0.45, 1)
            return W, V
        return fn
    nor = lambda p, z, t: u_(u_(p - (0, -0.10, 0)) * 0.75 + (0, 0.35, 0) + 0.2 * np.where(z[:, None, 1:2] > 0, 1, -1) * z[:, None])
    c = np.array([('mata_2' if flor and k % 5 < 2 else 'mata_1') for k in range(n)])

    def pon(ids, esc):
        return P.junta([P.tarjetas(q, B[i], Y_[i], Z[i], al[i] * esc, nu=1, nv=2, cae=0.18, comba=0.0, atrib=at(i), normales=nor) for q in ('mata_1', 'mata_2') for i in [ids[c[ids] == q]] if len(i)])
    fo = dict(atlas='mp_costa', wrap=0.38, trans=[1.08, 1.12, 0.42], transK=1.0, rough=0.95, normalScale=0.5, albedo=1.0, tone=0.5, cob=P.cob_media(['mata_1', 'mata_2']))
    e = P.escribe(pid, [dict(hojas=pon(np.arange(n), 1.0)), dict(hojas=pon(np.arange(0, n, 3), 1.6))], None, dict(surface='grass', wind=1, lod_dist=18, foliage='mp_costa'), fo)
    e['notes'] = 'Mata baja de jardinera, 0,45 m. Para arriates en hilera: cada 0,45-0,55 m con giro al azar.'
    return e


def seto(pid):
    """tramo recto de seto recortado: 1,0 m en X, 0,95 de fondo, 0,90 de alto. La sección es simétrica: empalma consigo mismo, también
    girado media vuelta. Ramitas de hoja menuda en la piel y un macizo oscuro dentro; por debajo de 8 cm, cepas y tierra."""
    rng = np.random.default_rng(61)
    A, H, y0, rc = 0.445, 0.86, 0.09, 0.12                              # medio fondo, alto, arranque del verde y radio de los cantos

    def piel(q):
        """perfil de la sección: q 0 … 1 de un pie al otro → (z, y) y normal."""
        L1, La, Lt = H - rc - y0, rc * math.pi / 2, 2 * (A - rc)
        T = 2 * L1 + 2 * La + Lt
        d = np.asarray(q, float) * T
        z, y, nz, ny = (np.zeros(len(d)) for _ in range(4))
        for i, v in enumerate(d):
            m, v = (1, v) if v <= T / 2 else (-1, T - v)
            if v < L1:
                p = (A, y0 + v, 1.0, 0.0)
            elif v < L1 + La:
                a = (v - L1) / rc
                p = (A - rc + rc * math.cos(a), H - rc + rc * math.sin(a), math.cos(a), math.sin(a))
            else:
                p = (A - rc - (v - L1 - La), H, 0.0, 1.0)
            z[i], y[i], nz[i], ny[i] = p[0] * m, p[1], p[2] * m, p[3]
        return np.stack([z, y], 1), np.stack([nz, ny], 1)

    n = 400
    k = np.arange(n) + 0.5
    x = (k * 0.7548776662) % 1.0 - 0.5
    P2, N2 = piel((k * 0.5698402910) % 1.0)
    N = np.stack([0 * x, N2[:, 1], N2[:, 0]], 1)
    onda = rng.normal(0, 0.010, n)      # corte de tijera: casi plano
    come = 0.035 * (rng.random(n) < 0.10)                              # calvas en la piel
    B0 = np.stack([x, P2[:, 1], P2[:, 0]], 1) + N * (onda - come)[:, None]
    tan = u_(np.cross(N, rng.normal(size=(n, 3))))
    tan[:, 1] = np.abs(tan[:, 1]) * np.where(rng.random(n) < 0.8, 1, -1)  # los brotes miran sobre todo hacia arriba
    f = rng.uniform(0.35, 1.15, n)[:, None]                            # tumbadas sobre la piel (tapan) o de punta (dan el fleco)
    Y_ = u_(N * f + tan)
    Z = u_(N + rng.normal(0, 0.25, (n, 3)))
    al = 0.27 * rng.uniform(0.82, 1.12, n)
    B = B0 - Y_ * (al * 0.62)[:, None] - N * 0.02
    v0 = 0.62 + 0.38 * P.suave(0.0, 0.55, B0[:, 1])
    jit = rng.random(n)

    def at(ids):
        def fn(p, t):
            W, V = np.zeros(p.shape), np.zeros(p.shape[:2] + (2,))
            W[..., 1], W[..., 2] = 0.12 * t, 0.45 * t
            hondo = np.einsum('ijk,ik->ij', p - B0[ids][:, None], N[ids])
            V[..., 0], V[..., 1] = jit[ids][:, None], np.clip(0.95 + hondo * 5.0, 0.25, 1) * v0[ids][:, None]
            return W, V
        return fn

    def pon(ids, esc):
        nor = lambda p, z, t: u_(np.repeat(N[ids][:, None], p.shape[1], 1) * 0.85 + z[:, None] * 0.12 + Y_[ids][:, None] * 0.16 + np.sin(p * 9.0) * 0.12)
        return P.tarjetas('mata_1', B[ids], Y_[ids], Z[ids], al[ids] * esc, nu=1, nv=1, cae=0.0, comba=0.0, atrib=at(ids), normales=nor)
    # macizo: túnel de sección encogida, a oscuras
    q = np.linspace(0, 1, 13)
    S, SN = piel(q)
    S = np.stack([S[:, 0] * 0.84, y0 + 0.02 + (S[:, 1] - y0) * 0.88], 1)
    xs = np.array((-0.43, 0.43))
    X = np.stack([np.tile(xs[:, None], (1, 13)), np.tile(S[None, :, 1], (2, 1)), np.tile(S[None, :, 0], (2, 1))], -1)
    Nn = np.stack([np.zeros((2, 13)), np.tile(SN[None, :, 1], (2, 1)), np.tile(SN[None, :, 0], (2, 1))], -1)
    x0, w, _ = P.COLUMNA['ramita_pino']
    T = np.stack([np.tile((x0 + (0.1 + 0.8 * (np.arange(13) % 2)) * w)[None] / P.LADO, (2, 1)), np.repeat(xs[:, None] * 0.3, 13, 1)], -1)
    i = np.arange(26).reshape(2, 13)
    I = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
    osc = np.broadcast_to((0.5, 0.16), (2, 13, 2))
    macizo = [P._gira_caras(P.parte(X, Nn, T, 0 * X, osc, I))]
    for e, j in ((-0.43, 0), (0.43, 1)):                                  # testeros del macizo
        c = np.array(((e, (y0 + H) / 2, 0.0),))
        Xe = np.concatenate([X[j], c])
        macizo.append(P._gira_caras(P.parte(Xe, np.tile((np.sign(e), 0, 0), (14, 1)), np.repeat(T[j][:1], 14, 0), 0 * Xe, np.broadcast_to((0.5, 0.16), (14, 2)), [(a, a + 1, 13) for a in range(12)] + [(12, 0, 13)])))
    # testeros: ramitas hacia los extremos, para donde el seto se corta
    m = 96
    kk = np.arange(m) // 2 + 0.5                                       # reparto parejo por el testero, tumbadas: que no quede ningún claro
    ye, ze = y0 + 0.03 + (H - y0 - 0.06) * ((kk * 0.7548776662) % 1.0), (2 * A - 0.08) * ((kk * 0.5698402910) % 1.0 - 0.5)
    sg = np.where(np.arange(m) % 2 == 0, 1.0, -1.0)
    Ne = np.stack([sg, 0 * sg, 0 * sg], 1)
    te = u_(np.cross(Ne, rng.normal(size=(m, 3))))
    te[:, 1] = np.abs(te[:, 1]) * np.where(rng.random(m) < 0.75, 1, -1)
    Ye, Ze, ae = u_(Ne * rng.uniform(0.05, 0.45, m)[:, None] + te), u_(Ne + rng.normal(0, 0.18, (m, 3))), 0.30 * rng.uniform(0.85, 1.1, m)
    Be = np.stack([sg * rng.uniform(0.475, 0.515, m), ye, ze], 1) - Ye * (ae * 0.55)[:, None]
    ate = lambda p, t: (np.stack([0 * p[..., 0], 0 * p[..., 0] + 0.1 * t, 0.4 * t + 0 * p[..., 0]], -1), np.stack([np.broadcast_to(ye[:, None] % 0.1 * 10, p.shape[:2]), np.clip(0.40 + (np.abs(p[..., 0]) - 0.36) * 4, 0.25, 0.95)], -1))
    ext = P.tarjetas('mata_1', Be, Ye, Ze, ae, nu=1, nv=1, cae=0.0, comba=0.0, atrib=ate, normales=lambda p, z, t: u_(np.repeat(Ne[:, None], p.shape[1], 1) + z[:, None] * 0.3 + (0, 0.25, 0)))
    cepas = []
    for k_ in range(9):
        a, b = -0.45 + 0.9 * (k_ + 0.5) / 9 + rng.uniform(-0.04, 0.04), rng.uniform(-0.26, 0.26)
        cepas.append(P.tubo([(a, -0.05, b), (a + rng.normal(0, 0.02), 0.06, b * 1.05), (a + rng.normal(0, 0.05), 0.19, b * 1.2)], [0.016, 0.013, 0.010], 'ramita_pino', 4,
                            lambda p, r_: (0 * p, np.repeat([[0.5, 0.42]], len(p), 0)), v0=k_ * 0.2))
    fo = dict(atlas='mp_costa', wrap=0.34, trans=[1.08, 1.12, 0.42], transK=0.7, rough=0.95, normalScale=0.5, albedo=1.0, tone=0.5, cob=P.cob_media(['mata_1']))
    s1 = np.arange(0, n, 4)
    col = P.prisma([(0, 0, 0), (0, H - 0.04, 0)], [1, 1], 4)[1]
    V = np.array([(sx * 0.5, y, sz * 0.44) for y in (0.0, H - 0.05) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
    c = V.mean(0)
    col = np.array([t if np.dot(np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]]), V[list(t)].mean(0) - c) > 0 else t[::-1] for t in col.tolist()])
    e = P.escribe(pid, [dict(hojas=P.junta([pon(np.arange(n), 1.0), ext]), corteza=P.junta(macizo + cepas)), dict(hojas=pon(s1, 1.75), corteza=P.junta(macizo))], (V, col),
                  dict(surface='grass', wind=1, lod_dist=20, foliage='mp_costa'), fo)
    e['notes'] = 'Seto recortado, tramo de 1,0 m en X. Empalma en hilera cada 1,0 m, también girado 180°. COL = caja de 1,0 × 0,85 × 0,88 m.'
    return e


def hojarasca(pid):
    """hojas y pinocha caídas, pegadas al suelo: lámina fina recortada (6 mm) con unos cuantos bordes levantados."""
    rng = np.random.default_rng({'mp_pinaza_01': 1, 'mp_pinaza_rincon': 2, 'mp_hojas_caidas_01': 3, 'mp_hojas_caidas_rincon': 4}[pid])
    rincon, celda = pid.endswith('rincon'), 'pinaza' if 'pinaza' in pid else 'hojarasca'
    m = P.CELDA[celda][4]
    out = []
    k = 4 if rincon else 3
    for j in range(k):
        L = m * rng.uniform(0.86, 1.05)
        if rincon:                                                     # a lo largo de z = 0 (el muro), subiendo un poco contra él
            c = np.array(((j - (k - 1) / 2) * 0.30 + rng.uniform(-0.05, 0.05), 0, 0.17 + rng.uniform(0, 0.05)))
        else:
            c = np.array((rng.uniform(-0.17, 0.17), 0, rng.uniform(-0.17, 0.17)))
        a = rng.uniform(0, 6.283)
        s, t = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 5))
        x, z = (s - 0.5) * L, (0.5 - t) * L
        X = np.stack([c[0] + x * math.cos(a) - z * math.sin(a), 0 * x, c[2] + x * math.sin(a) + z * math.cos(a)], -1)
        d = np.hypot(x, z) / (L / 2)
        X[..., 1] = 0.004 + 0.0035 * j + 0.010 * np.clip(1 - d, 0, 1) + 0.006 * rng.random(X.shape[:2]) * (d < 0.9)
        if rincon:
            X[..., 2] = np.maximum(X[..., 2], 0.004)                    # contra el muro se amontona
            X[..., 1] += 0.05 * np.exp(-X[..., 2] / 0.05)
        i = np.arange(25).reshape(5, 5)
        I = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
        N = np.broadcast_to(u_(np.array((0, 1.0, 0.25 if rincon else 0))), X.shape)
        q = P.parte(X, N, P.uv_celda(celda, s, t), np.zeros(X.shape), np.broadcast_to((rng.random(), 0.9), X.shape[:2] + (2,)), I)
        out.append(P._gira_caras(q))
    p = P.junta(out)
    fo = dict(atlas='mp_costa', wrap=0.2, trans=[1, 1, 1], transK=0.0, rough=1.1, normalScale=0.7, albedo=1.0, tone=0.4, cob=P.cob_media([celda]))
    e = P.escribe(pid, [dict(hojas=p), dict(hojas=out[0])], None, dict(surface='grass', wind=0, lod_dist=22, foliage='mp_costa'), fo)
    e['notes'] = ('Para pegar a un muro o bordillo: el muro es el plano z = 0 y se extiende hacia +z.' if rincon else 'Mancha suelta de unos 0,9 m.') + ' Solo hojas: no estorba ni colisiona.'
    return e


P.MODELOS.update({**{k: frondoso for k in FRONDOSOS}, 'mp_palmera_canaria': palmera, 'mp_adelfa': adelfa, 'mp_planta_baja': baja, 'mp_planta_baja_flor': baja, 'mp_seto_1m': seto,
                  'mp_pinaza_01': hojarasca, 'mp_pinaza_rincon': hojarasca, 'mp_hojas_caidas_01': hojarasca, 'mp_hojas_caidas_rincon': hojarasca})


if __name__ == '__main__':
    orden, resto = P.args()
    if orden == 'hojas':
        P.hojas_blender(resto or list(P.HACE))
    elif orden == 'atlas':
        P.atlas_hojas()
    elif orden == 'modelos':
        P.modelos(resto)
