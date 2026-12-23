"""Battle de Barrio - textura del guante y de los dedos desnudos (ronda 3). La llama tex_caras.py (casilla de cada cara).
Dorso de punto elástico, refuerzos de cuero sintético, palma de ante con grano, pespuntes, roce en los cantos, polvo; uñas y piel."""
import os
import numpy as np
import hs_tex as HT
import hs_fields as HF
import hs_manos as MA

sst = HF.smoothstep


def guante(T, work, fid, esc, piel):
    """T: módulo tex_caras. Devuelve (color lineal, normal, orm, alfa, máscara) en imagen de casilla."""
    c = np.load(os.path.join(work, f'guante_{fid}.npz'))
    G = MA.GUANTES[fid]
    S = T.Casilla.__new__(T.Casilla)
    S.fid = fid
    iv, t, b = S.lee(esc, c['qf'], c['quv'], c['fP'], c['fN'], c['F'], c['uv'], c['P'], c['N'])
    A = {k: iv(c[k]) for k in ('u0', 'u1', 'u2', 'lat', 'dor', 'r', 'dedo', 'L1', 'L2', 'L3', 'k', 'puño', 'hx', 'hy', 'hz', 'hd', 'x_tela', 'x_alm',
                               'x_yema', 'x_ref', 'x_sd', 'x_fin', 'x_une', 'ao', 'H')}
    P0 = iv(c['fP0'])
    n, seed = len(P0), 9000 + int(fid[1:])
    g = lambda v, s: np.exp(-(v / s) ** 2)
    tela, k, dor, hd = A['x_tela'], A['k'], A['dor'], A['hd']
    ds = np.where(k > 0.5, dor, hd)                           # +1 dorso, -1 palma
    refuerzo = np.clip(np.maximum(A['x_alm'], np.maximum(A['x_ref'], A['x_yema'])), 0, 1)
    palma = sst(-0.05, -0.12, np.where(k > 0.5, dor, hd + 0.05)) * tela * (1 - sst(0.05, 0.3, A['puño']))
    # ---------------------------------------------------------------- relieve (m)
    h = np.zeros(n, dtype=np.float32)
    # punto elástico del dorso: canales finos a lo largo
    x = np.where(k > 0.5, A['lat'] * A['r'], A['hx'])
    y = np.where(k > 0.5, A['u0'], A['hy'])
    pt = np.sin(x * 2 * np.pi / 0.0011) * 0.5 + np.sin(y * 2 * np.pi / 0.0009 + np.sin(x * 2 * np.pi / 0.0022) * 1.2) * 0.5
    dorso = tela * (1 - palma) * (1 - refuerzo)
    h += dorso * pt * 0.000050
    # ante y cuero: grano por celdas y arruguitas
    d1, h1 = T.celdas(P0, 900.0, seed)
    grano = sst(0.25, 0.75, d1)
    cu = np.clip(palma + refuerzo, 0, 1) * tela
    h -= cu * grano * 0.000055
    ar = 1 - np.abs(T.gn(P0, 330.0, seed + 1))
    h -= cu * ar ** 7 * 0.00010
    # pespuntes: a 1,3 mm del borde de cada refuerzo y a los dos lados de la costura lateral del dedo
    punt = lambda v: sst(0.15, 0.45, np.sin(v * 2 * np.pi / 0.0026))
    sd = A['x_sd']
    s1 = g(sd - 0.0013, 0.00042) * (A['x_ref'] > 0.5) * punt(A['hx'] + A['hy'])
    lat = (dor + 0.08) * A['r']
    s2 = (g(lat - 0.0016, 0.00040) + g(lat + 0.0016, 0.00040)) * (k > 0.5) * tela * punt(A['u0'])
    s3 = g(A['x_fin'] + 0.0026, 0.0004) * (k > 0.4) * tela * punt(A['lat'] * A['r'] * 1.3 + 0.01)
    hilo = np.clip(s1 + s2 + s3, 0, 1)
    h += hilo * 0.00022
    h -= g(lat, 0.00035) * (k > 0.5) * tela * 0.00020         # la propia costura
    # canto de las almohadillas: surco
    al = A['x_alm']
    h -= 0.00012 * al * (1 - al) * 4
    # ---------------------------------------------------------------- piel de los dedos
    desn = 1 - tela
    if desn.max() > 0.5:
        a1 = 1 - np.abs(T.gn(T.estira(P0, np.tile([1.0, 0, 0], (n, 1)), 1.0), 900.0, seed + 5))
        h -= desn * (1 - A['x_une']) * a1 ** 6 * 0.000035
        for u in (A['u1'], A['u2']):                          # arrugas del nudillo
            q = np.stack([x * 0.3, u, 0 * u], 1)
            h -= desn * sst(0.1, 0.5, dor) * g(u, 0.0055) * (1 - np.abs(T.gn(q, 900.0, seed + 6))) ** 5 * 0.00020
        # huellas y estrías de la yema
        h += desn * sst(0.1, 0.5, -dor) * np.sin((y + 0.4 * np.abs(x)) * 2 * np.pi / 0.00055) * 0.000012
        h += A['x_une'] * np.sin(x * 2 * np.pi / 0.0009) * 0.000006
    # ---------------------------------------------------------------- color
    L = T.lin
    col = np.ones((n, 1)) * L(G['dorso'])
    col = col * (1 + 0.16 * pt)[:, None]
    col = col + (L(G['palma']) * (0.92 + 0.2 * (h1 - 0.5))[:, None] - col) * palma[:, None]
    col = col + (L(G['refuerzo']) * (0.95 + 0.12 * (h1 - 0.5))[:, None] - col) * refuerzo[:, None]
    col = col + (L(G['dorso']) * 0.75 - col) * sst(0.1, 0.4, A['puño'])[:, None]
    col = col + (L(G['hilo']) - col) * (hilo * 0.85)[:, None]
    uso = G['uso']
    # roce: cantos de refuerzos, nudillos, yemas y palma → más claro y gastado
    nz = T.fb(P0, 160.0, 4, seed + 7)
    canto = 4 * al * (1 - al) + g(sd, 0.0007) * (A['x_ref'] > 0.05) + 0.6 * A['x_yema'] + 0.5 * g(A['u1'], 0.005) * sst(0.3, 0.8, dor) * k
    canto = np.clip(canto, 0, 1) * np.clip(0.6 + 1.2 * nz, 0, 1) * uso
    col = col + (np.array([0.20, 0.165, 0.12]) * 0.8 - col) * (canto * 0.45 * tela)[:, None]
    # mugre en pliegues, polvo por encima
    hueco = np.clip(-(A['H'] - S.suaviza(A['H'], max(2, int(6 * esc)))) / 0.00035, 0, 1)
    col = col * (1 - (0.45 * hueco * tela))[:, None]
    grasa = sst(0.0, 0.5, T.fb(P0, 60.0, 3, seed + 8)) * palma * uso
    col = col * (1 - 0.35 * grasa)[:, None]
    polvo = np.clip(T.fb(P0, 70.0, 4, seed + 9) * 1.2 + 0.25, 0, 1) * uso * tela * (0.35 + 0.65 * np.clip(ds, 0, 1))
    col = col + (np.array([0.30, 0.245, 0.175]) - col) * (0.22 * polvo)[:, None]
    R = 0.80 * np.ones(n)
    R = R + (0.66 - R) * palma + (0.52 - R) * refuerzo * 0.9
    R = R - 0.14 * canto - 0.16 * grasa + 0.10 * polvo * refuerzo
    trans = np.zeros(n)
    if desn.max() > 0.5:
        nb = T.fb(P0, 140.0, 3, seed + 10)
        pc = piel * (1 + 0.16 * nz + 0.10 * nb)[:, None]
        pc = pc * (1 + (np.array([1.02, 0.80, 0.76]) - 1) * np.clip(0.7 * g(A['u2'], 0.006) + 0.8 * g(A['u1'], 0.007) + 0.6 * sst(0.010, 0.020, A['u2']), 0, 1)[:, None])
        pc = pc + (piel * np.array([1.25, 1.12, 1.10]) - pc) * (0.5 * sst(0.1, 0.6, -dor))[:, None]
        un = A['x_une']
        uc = piel * 0.45 + np.array([0.42, 0.27, 0.23]) * 0.55
        luna = sst(0.0145, 0.0165, A['u2'])
        uc = uc * np.ones((n, 1)) + (np.array([0.45, 0.40, 0.33]) - uc) * (0.6 * sst(-0.0012, -0.0004, A['u2'] - A['L3'] * 0.98))[:, None]
        pc = pc + (uc - pc) * un[:, None]
        cerco = 4 * un * (1 - un)
        pc = pc * (1 - 0.55 * cerco)[:, None] * (1 - 0.35 * hueco)[:, None]
        pc = pc * (1 - 0.20 * np.clip(nz + 0.3, 0, 1) * uso)[:, None]     # manos sucias
        col = col * tela[:, None] + pc * desn[:, None]
        R = R * tela + (0.52 - 0.22 * un) * desn
        trans = desn * 0.25
        del luna
    # sombra del borde de la tela sobre el dedo
    col = col * (1 - 0.55 * g(np.maximum(A['x_fin'], 0), 0.0015) * desn)[:, None]
    col = np.clip(col, 0.004, 0.9) * (0.75 + 0.25 * A['ao'])[:, None]
    orm = np.stack([A['ao'] * (1 - 0.3 * hueco), np.clip(R, 0.2, 0.95), trans], 1)
    nrm = S.normal(h)
    return S.img(col.astype(np.float32)), S.img(nrm), S.img(orm), S.img(np.ones(n), 1.0), S.m
