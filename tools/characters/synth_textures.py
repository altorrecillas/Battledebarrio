#!/usr/bin/env python3
"""Battle de Barrio - síntesis de texturas del soldado realista. Ejecutar SIEMPRE con python3 -I:

  python3 -I tools/characters/synth_textures.py --work DIR --mh tools/characters/_cache/mh_sysassets/x [--res 2048]
                                                [--only uniform|heads]

Lee DIR/uniform.npz, DIR/heads.npz, DIR/info.json (build_human.py --stage geo) y, si existen, la oclusión
DIR/ao_uniform.png y DIR/ao_head.png (--stage bake). Escribe en DIR/tex/:
  uniform_A_color.png, uniform_B_color.png (sRGB), uniform_normal.png, uniform_orm.png (R=AO G=rugosidad B=0)
  head_fN_color.png (sRGB, una por cara), head_normal.png (compartida), head_orm.png (R=AO G=rugosidad B=SSS)
Todo procedural en 3D sobre las posiciones de reposo (sin costuras entre islas UV); la piel parte de las texturas
CC0 de MakeHuman (fotográficas), remuestreadas al atlas de la cabeza y enriquecidas (barba, pelo, poros, arrugas)."""
import sys, os, json, math
sys.path.append(os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'blender'))
import numpy as np
import hs_tex as HT
import hs_fields as HF

ARGS = sys.argv[1:]


def arg(name, default=None):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


def lin(h):
    return HT.srgb_to_lin(HT.hex_rgb(h))


def sst(e0, e1, x):
    return HF.smoothstep(e0, e1, x)


def lum(c):
    return c @ np.array([0.2126, 0.7152, 0.0722])


TEAMS = {
    # albedos de tela real: el negro de nailon/cuero queda en 0,03-0,06 lineal (#303030-#454545 sRGB)
    'A': dict(camo=['#626364', '#4a4b4d', '#848586', '#323335'], knit='#4b4c50', glove='#36383b', palm='#45464a',
              boot='#333335', lace='#28282a', sole='#2b2b2c', dust='#8a857b', grime='#3c3833', boot_rough=0.55),
    'B': dict(camo=['#8b7c63', '#6d5f4b', '#a5977c', '#4c4237'], knit='#857760', glove='#4f463a', palm='#5f5446',
              boot='#6b5843', lace='#43372b', sole='#2e2a26', dust='#b4a080', grime='#5a4a39', boot_rough=0.85),
}


# ------------------------------------------------------------------ utilidades
def gbuffer(uv, tris, res):
    tid, bary = HT.rasterize(uv, res)
    tid, bary = HT.conservative_fill(tid, bary, uv, res)
    # téxeles de borde: baricéntricas dentro del triángulo (sin extrapolar → sin puntos sueltos en las costuras)
    bary = np.clip(bary, 0.0, 1.0)
    bary /= np.maximum(bary.sum(axis=2, keepdims=True), 1e-6)
    return tid, bary


_GR = np.array([[1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0], [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
                [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1]], dtype=np.float64)


def gnoise3(P, freq, seed):
    """Ruido de gradiente 3D (Perlin) en ~[-1, 1]: sin el aspecto de bloques del ruido de valor."""
    Q = np.asarray(P, dtype=np.float64) * freq
    i0 = np.floor(Q).astype(np.int64)
    f = Q - i0
    u = f * f * f * (f * (f * 6 - 15) + 10)
    out = np.zeros(len(Q))
    for dx in (0, 1):
        wx = u[:, 0] if dx else 1 - u[:, 0]
        for dy in (0, 1):
            wy = u[:, 1] if dy else 1 - u[:, 1]
            for dz in (0, 1):
                wz = u[:, 2] if dz else 1 - u[:, 2]
                h = HF._hash3(i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz, seed)
                g = _GR[(h * 12).astype(np.int64) % 12]
                d = f - np.array([dx, dy, dz], dtype=np.float64)
                out += wx * wy * wz * (g * d).sum(axis=1)
    return out * 1.4


def rot(seed):
    r = np.random.default_rng(seed)
    q, _ = np.linalg.qr(r.normal(size=(3, 3)))
    return q


def strands(P, f, freq, stretch, seed, origin, sharp=5.0):
    """Hebras de pelo: crestas de ruido de gradiente estirado según el flujo f (0..1, 1 = hebra)."""
    q = P - origin
    along = (q * f).sum(axis=1, keepdims=True)
    q = (q - along * f * (1.0 - 1.0 / stretch)) @ rot(seed)
    a = 1.0 - np.abs(gnoise3(q, freq, seed))
    b = 1.0 - np.abs(gnoise3(q, freq * 1.83, seed + 7))
    return np.clip(np.maximum(a ** sharp, 0.7 * b ** sharp), 0, 1)


def finish(vals, mask, res, iters=16):
    img = HT.to_image(vals, mask, res)
    return HT.dilate(img, mask, iters)


def save_srgb(path, lin_vals, mask, res):
    HT.save_png(path, finish(HT.lin_to_srgb(lin_vals), mask, res))


def save_normal(path, n, mask, res):
    img = finish(n, mask, res)
    img /= np.maximum(np.linalg.norm(img, axis=2, keepdims=True), 1e-6)
    HT.save_png(path, img * 0.5 + 0.5)


def load_ao(path, res, mask):
    if not os.path.exists(path):
        return None
    a = HT.load_image(path)[..., 0]
    if a.shape[0] != res:
        from PIL import Image
        a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((res, res), Image.BILINEAR),
                       dtype=np.float32) / 255.0
    return a[mask]


def streaks(P, f, freq, stretch, seed, origin):
    """Ruido anisótropo (trazos de pelo / fibras) alargado según la dirección de flujo f (n,3)."""
    q = (P - origin)
    along = (q * f).sum(axis=1, keepdims=True)
    q = q - along * f * (1.0 - 1.0 / stretch)
    return HF.vnoise3(q, freq, seed)


def tangential(v, N):
    v = v - (v * N).sum(axis=1, keepdims=True) * N
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


# ------------------------------------------------------------------ camuflaje propio «Barrio»
def camo_barrio(P, seed=3, q=None):
    """Camuflaje original en 3 escalas: manchas de tono medio de 8-12 cm, manchas oscuras de 4-7 cm y motas
    (claras y oscuras) de 1-3 cm alargadas en vertical, con bordes fractales. Índice 0..3 (fondo, medio, claro,
    oscuro). Los umbrales salen de cuantiles → el reparto de tonos no depende del tamaño de la muestra."""
    Q = HF.warp3(P, 16.0, 0.007, seed)                                   # contornos irregulares (cm)
    Q = Q + 0.0022 * np.stack([HF.vnoise3(P, 110.0, seed + 40 + k) for k in range(3)], 1)   # borde dentado (mm)
    big = HF.fbm3(Q, 5.0, 3, seed + 1)
    mid = HF.fbm3(Q * np.array([1.0, 1.0, 0.75]), 13.0, 3, seed + 2)
    Qs = Q * np.array([1.0, 1.0, 0.42])
    sm1 = HF.fbm3(Qs, 34.0, 2, seed + 3)
    sm2 = HF.fbm3(Qs, 40.0, 2, seed + 4)
    q = q or {}
    t_big = q.get('big', np.quantile(big, 0.60))
    t_mid = q.get('mid', np.quantile(mid, 0.82))
    t_s1 = q.get('s1', np.quantile(sm1, 0.86))
    t_s2 = q.get('s2', np.quantile(sm2, 0.90))
    idx = np.zeros(len(P), dtype=np.int64)
    idx[big > t_big] = 1
    idx[(sm1 > t_s1) & (mid < t_mid)] = 2                                # motas claras, nunca sobre lo oscuro
    idx[mid > t_mid] = 3
    idx[(sm2 > t_s2) & (big > t_big - 0.05)] = 3                         # motas oscuras dentro del tono medio
    return idx, dict(big=t_big, mid=t_mid, s1=t_s1, s2=t_s2)


# ------------------------------------------------------------------ uniforme
def synth_uniform(work, out, res):
    d = np.load(os.path.join(work, 'uniform.npz'))
    uv, tris, co, nrm, reg = d['uv'], d['tris'], d['co'], d['nrm'], d['reg']
    J = {str(n): (v[:3], v[3:]) for n, v in zip(d['jnames'], d['jvals'])}
    sk = HF.Skel(J)
    tid, bary = gbuffer(uv, tris, res)
    P, m = HT.interp(co, tris, tid, bary)
    N, _ = HT.interp(nrm, tris, tid, bary)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    t = tid[m]
    R = reg[t]
    dPdu, dPdv = HT.tri_tangents(co, uv, tris)
    Tu, Tv = dPdu[t], dPdv[t]
    n = len(P)
    print('uniforme: téxeles', n)
    sleeve, pants, shirt = R == HF.R_SLEEVE, R == HF.R_PANTS, R == HF.R_SHIRT
    glove, boot, sole = R == HF.R_GLOVE, R == HF.R_BOOT, R == HF.R_SOLE
    cloth = sleeve | pants | shirt
    # coordenadas de tela (a lo largo, alrededor) para el ripstop y el punto
    A = np.zeros(n)
    B = np.zeros(n)
    for side in ('l', 'r'):
        for mm, fn in ((sleeve & (HF.side_of(P) == side), sk.arm_coords), (pants & (HF.side_of(P) == side), sk.leg_coords)):
            if mm.any():
                c = fn(P[mm], side)
                A[mm] = c['s']
                B[mm] = c['th'] * np.clip(c['r'], 0.03, 0.12)
    if shirt.any():
        tc = sk.torso_coords(P[shirt])
        A[shirt] = tc['z']
        B[shirt] = tc['th'] * 0.16
    # botas: marco local del pie
    foot = {}
    for s in ('l', 'r'):
        Hp, K, F, Bl = sk.leg[s]
        foot[s] = (F, Bl)
    bside = HF.side_of(P)

    def boot_fields(Pq):
        """Cordones cruzados en el empeine, ojales, puntera y vira de goma: (altura, máscara cordón, máscara puntera)."""
        h = np.zeros(len(Pq))
        lace = np.zeros(len(Pq))
        toe = np.zeros(len(Pq))
        for s in ('l', 'r'):
            F, Bl = foot[s]
            mm = (bside == s) & (boot | sole)
            if not mm.any():
                continue
            q = Pq[mm]
            x = q[:, 0] - F[0]
            yf = q[:, 1] - F[1]
            z = q[:, 2]
            # lengüeta/cordonera: franja delantera que sube por el empeine (y < F.y - 0.02 abajo, hacia la caña arriba)
            front_y = F[1] - 0.035 + (z - 0.07) * 0.55
            onlace = (yf < front_y - F[1] + 0.02) & (z > 0.075) & (z < 0.225) & (np.abs(x) < 0.03)
            u = x / 0.022
            pitch = 0.0165
            ph1 = np.mod((z + 0.45 * x * 1.0) / pitch, 1.0)
            ph2 = np.mod((z - 0.45 * x * 1.0) / pitch, 1.0)
            l1 = np.exp(-((ph1 - 0.5) / 0.16) ** 2)
            l2 = np.exp(-((ph2 - 0.5) / 0.16) ** 2)
            cross = np.maximum(l1, l2) * (np.abs(u) < 0.95)
            # ojales a ambos lados
            eye = np.zeros_like(z)
            for sx in (-1, 1):
                ez_ = np.mod((z - 0.075) / pitch, 1.0)
                eye = np.maximum(eye, np.exp(-((x - sx * 0.021) / 0.0028) ** 2 - ((ez_ - 0.5) / 0.14) ** 2))
            hh = np.where(onlace, cross * 0.0016 + eye * 0.0006, 0.0)
            lace[mm] = np.where(onlace, cross, 0.0)
            # puntera reforzada y vira (franja de goma abajo)
            tz = sst(0.06, 0.03, z) * sst(-0.04, -0.07, yf)
            rand = sst(0.042, 0.034, z)
            hh += tz * 0.0008 + rand * 0.0006
            # pespuntes del contorno de la puntera
            hh -= np.exp(-((z - 0.058) / 0.0006) ** 2) * 0.00012 * (yf < -0.03)
            toe[mm] = np.maximum(tz, rand)
            h[mm] = hh
        return h, lace, toe

    def joints(Pq):
        """Zonas de pliegue fuerte: codos, corvas/rodillas e ingles (0..1)."""
        j = np.zeros(len(Pq))
        for s_ in ('l', 'r'):
            Hp, K, F, Bl = sk.leg[s_]
            E = sk.arm[s_][1]
            j = np.maximum(j, np.exp(-((Pq - E) ** 2).sum(1) / 0.075 ** 2))
            j = np.maximum(j, np.exp(-((Pq - K) ** 2).sum(1) / 0.08 ** 2) * (0.6 + 0.4 * (Pq[:, 1] > K[1])))
            G = np.array([Hp[0] * 0.55, Hp[1] - 0.01, Hp[2] - 0.07])
            j = np.maximum(j, np.exp(-((Pq - G) ** 2).sum(1) / 0.07 ** 2))
        return j

    cuff_s = {}
    for s_ in ('l', 'r'):
        mm = sleeve & (HF.side_of(P) == s_)
        if mm.any():
            cuff_s[s_] = float(np.quantile(sk.arm_coords(P[mm], s_)['s'], 0.998))

    def cuff(Pq):
        """Distancia (m) al borde del puño de la manga, a lo largo del brazo (grande fuera de las mangas)."""
        dd = np.full(len(Pq), 1.0)
        for s_, smax in cuff_s.items():
            mm = (R == HF.R_SLEEVE) & (HF.side_of(Pq) == s_)
            if mm.any():
                dd[mm] = smax - sk.arm_coords(Pq[mm], s_)['s']
        return dd

    def hfun(Pq):
        h = HF.folds(Pq, R, sk) * (1.05 + 0.75 * joints(Pq))
        cd = cuff(Pq)
        hem = sst(0.032, 0.026, cd) * 0.00045 - np.exp(-((cd - 0.024) / 0.0005) ** 2) * 0.00012
        dist = HF.seam_lines(Pq, R, sk)
        seam = np.exp(-(dist / 0.0028) ** 2) * 0.0006
        stitch = (np.exp(-((dist - 0.0022) / 0.0005) ** 2) + np.exp(-((dist - 0.0052) / 0.0005) ** 2)) * 0.00016
        h = h + np.where(cloth, seam - stitch, 0.0) + np.where(sleeve, hem, 0.0)
        # ripstop: rejilla de 6 mm levantada + grano del tejido
        rip = ripstop(A, B) * 0.00006
        grain = HF.vnoise3(Pq, 900.0, 11) * 0.00003
        h = h + np.where(sleeve | pants, rip + grain, 0.0)
        # punto del jersey de combate (torso)
        h = h + np.where(shirt, HF.vnoise3(Pq * np.array([1.0, 1.0, 0.35]), 1400.0, 12) * 0.00004, 0.0)
        # guantes: nudillos acolchados y costuras de dedos (ruido suave) ; botas
        h = h + np.where(glove, HF.fbm3(Pq, 220.0, 3, 13) * 0.0003, 0.0)
        bh, _, _ = boot_fields(Pq)
        h = h + np.where(boot | sole, bh + HF.fbm3(Pq, 400.0, 3, 14) * 0.00012, 0.0)
        # suela: tacos horizontales
        h = h + np.where(sole, (np.mod(Pq[:, 2] / 0.004, 1.0) < 0.5) * 0.0005, 0.0)
        return h

    def ripstop(a, b):
        ga = np.abs(np.mod(a / 0.006, 1.0) - 0.5)
        gb = np.abs(np.mod(b / 0.006, 1.0) - 0.5)
        return np.clip(np.exp(-((ga - 0.5) / 0.09) ** 2) + np.exp(-((gb - 0.5) / 0.09) ** 2), 0, 1)

    nrm_t, h0 = HT.height_to_normal(hfun, P, N, Tu, Tv, eps=0.00035)
    save_normal(os.path.join(out, 'uniform_normal.png'), nrm_t, m, res)
    print('normal ok')
    _, lace, toe = boot_fields(P)
    camo, _ = camo_barrio(P, seed=3)                    # patrón propio: manchas de 3-12 cm en tres escalas
    rip = ripstop(A, B) * (sleeve | pants)
    jt = joints(P)
    cd = cuff(P)
    hemz = np.where(sleeve, sst(0.05, 0.0, cd), 0.0) + np.where(pants, sst(sk.hem_z + 0.12, sk.hem_z, P[:, 2]), 0.0)
    hF = HF.folds(P, R, sk)
    dist = HF.seam_lines(P, R, sk)
    z = P[:, 2]
    # suciedad: polvo en piernas bajas, rodillas, codos, asiento; en pliegues (cavidades); desgaste en crestas
    nz1 = HF.fbm3(P, 7.0, 4, 21)
    nz2 = HF.fbm3(P, 31.0, 3, 22)
    knees = np.zeros(n)
    elbows = np.zeros(n)
    for s in ('l', 'r'):
        K = sk.leg[s][1]
        E = sk.arm[s][1]
        knees = np.maximum(knees, np.exp(-((P - K) ** 2).sum(1) / 0.06 ** 2) * (P[:, 1] < K[1] + 0.02))
        elbows = np.maximum(elbows, np.exp(-((P - E) ** 2).sum(1) / 0.05 ** 2))
    seat = np.exp(-((z - (sk.pelvis[2] - 0.05)) / 0.08) ** 2) * (P[:, 1] > sk.pelvis[1] + 0.03)
    dust = (0.10 + 0.6 * sst(0.62, 0.08, z) + 0.75 * knees + 0.45 * elbows + 0.2 * seat + 0.45 * hemz)
    dust *= np.clip(0.55 + 0.9 * nz1 + 0.35 * nz2, 0, 1.6)
    dust += np.clip(-hF / 0.0025, 0, 1) * 0.22
    wear = np.clip(hF / 0.0028, 0, 1) * 0.35 + knees * 0.45 + elbows * 0.4 + np.exp(-(dist / 0.003) ** 2) * 0.3 + \
        hemz * 0.35
    wear *= np.clip(0.6 + nz2, 0, 1.4)
    ao = load_ao(os.path.join(work, 'ao_uniform.png'), res, m)
    for team, T in TEAMS.items():
        pal = np.array([lin(c) for c in T['camo']])
        pal = pal.mean(axis=0) + (pal - pal.mean(axis=0)) * 0.8       # estampado algo lavado
        col = pal[camo]
        # variación de tinte/estampado (tinta irregular dentro de cada mancha) y descolorido
        col *= (0.93 + 0.12 * HF.fbm3(P, 3.0, 3, 31))[:, None]
        col *= (0.95 + 0.08 * HF.fbm3(P, 55.0, 2, 35))[:, None]
        col *= (0.96 + 0.08 * HF.vnoise3(P, 900.0, 32))[:, None]
        # ripstop visible de cerca: los hilos gruesos de la rejilla, algo más claros
        col *= (1 + 0.07 * rip)[:, None]
        # desaturar un poco (tela lavada al sol)
        g = lum(col)[:, None]
        col = g + (col - g) * 0.85
        knit = lin(T['knit']) * (0.92 + 0.1 * HF.vnoise3(P * np.array([1, 1, 0.3]), 1400.0, 33))[:, None]
        col = np.where(shirt[:, None], knit, col)
        gl = lin(T['glove']) * (0.9 + 0.2 * HF.fbm3(P, 220.0, 3, 13))[:, None]
        col = np.where(glove[:, None], gl, col)
        bt = lin(T['boot']) * (0.85 + 0.25 * HF.fbm3(P, 60.0, 4, 34))[:, None]
        bt = np.where((toe > 0.5)[:, None], bt * 0.8, bt)
        bt = np.where((lace > 0.35)[:, None], lin(T['lace']) * (0.8 + 0.4 * lace)[:, None], bt)
        col = np.where(boot[:, None], bt, col)
        col = np.where(sole[:, None], lin(T['sole']), col)
        # costuras: hilo un poco más claro
        st = (np.exp(-((dist - 0.0022) / 0.0004) ** 2) + np.exp(-((dist - 0.0052) / 0.0004) ** 2)) * cloth
        col = col * (1 + 0.25 * st[:, None])
        # desgaste (aclara y desatura) y polvo
        gray = lum(col)[:, None] * np.ones(3)
        col = col + (gray * 1.35 - col) * (np.clip(wear, 0, 1) * 0.35 * cloth)[:, None]
        dcol = lin(T['dust'])
        dw = np.clip(dust * 0.48, 0, 0.66)
        dw = np.where(boot | sole, np.clip(dw * 1.3 + 0.12, 0, 0.75), dw)
        dw = np.where(glove, dw * 0.6, dw)
        col = col + (dcol - col) * dw[:, None]
        # mugre oscura en las cavidades más profundas
        col = col + (lin(T['grime']) - col) * (np.clip(-hF / 0.004, 0, 1) * 0.18 * cloth)[:, None]
        save_srgb(os.path.join(out, f'uniform_{team}_color.png'), col, m, res)
        print('color', team)
    rough = np.where(cloth, 0.9, 0.8)
    rough = np.where(glove, 0.62 + 0.15 * HF.fbm3(P, 220.0, 3, 13), rough)
    rough = np.where(boot, 0.6, rough)
    rough = np.where(lace > 0.35, 0.85, rough)
    rough = np.where(sole, 0.92, rough)
    rough = np.clip(rough + dust * 0.06 - wear * 0.04 - rip * 0.05, 0.3, 1.0)
    # oclusión de cavidad de los pliegues (la AO horneada no ve el relieve del mapa de normales)
    cav = 1 - np.clip(-hF * (1.05 + 0.75 * jt) / 0.003, 0, 1) * 0.4 * cloth
    aoo = (ao if ao is not None else np.ones(n)) * cav
    orm = np.stack([aoo, rough, np.zeros(n)], axis=1)
    HT.save_png(os.path.join(out, 'uniform_orm.png'), finish(orm, m, res))
    # rugosidad de las botas por equipo (cuero liso / ante): canal propio para el runtime (B = 1 → ante)
    print('uniforme ok')


# ------------------------------------------------------------------ cabezas
def profile_marks(co, eye_z):
    """Perfil sagital (vértices con |x| pequeño): punta de nariz, subnasal, labios, comisura y mentón (z, y)."""
    sel = np.abs(co[:, 0]) < 0.004
    z, y = co[sel, 2], co[sel, 1]
    zs = np.arange(eye_z - 0.135, eye_z - 0.005, 0.002)
    yf = np.full(len(zs), np.nan)
    for i, a in enumerate(zs):
        k = (z >= a - 0.0025) & (z < a + 0.0025)
        if k.any():
            yf[i] = y[k].min()
    ok = ~np.isnan(yf)
    yf = np.interp(zs, zs[ok], yf[ok])
    yf = np.convolve(np.pad(yf, 1, mode='edge'), np.ones(3) / 3, mode='valid')
    o = np.argsort(-zs)                      # de arriba abajo
    zs, yf = zs[o], yf[o]
    up = zs > eye_z - 0.065
    i_tip = int(np.argmin(np.where(up, yf, 9)))

    def nxt(i, want_max):
        j = i + 1
        while j < len(yf) - 1:
            if want_max and yf[j] >= yf[j - 1] and yf[j] >= yf[j + 1]:
                return j
            if not want_max and yf[j] <= yf[j - 1] and yf[j] <= yf[j + 1]:
                return j
            j += 1
        return len(yf) - 1
    i_sn = nxt(i_tip, True)
    i_ul = nxt(i_sn, False)
    i_st = nxt(i_ul, True)
    i_ll = nxt(i_st, False)
    i_sl = nxt(i_ll, True)
    i_ch = nxt(i_sl, False)
    g = lambda i: (float(zs[i]), float(yf[i]))
    return dict(tip=g(i_tip), sn=g(i_sn), ul=g(i_ul), st=g(i_st), ll=g(i_ll), chin=g(i_ch))


def head_marks(d, fid, info):
    co = d['co_' + fid]
    le, re = d[f'mk_joint-l-eye_{fid}'], d[f'mk_joint-r-eye_{fid}']
    eye = (le + re) * 0.5
    pm = profile_marks(co, float(eye[2]))
    ear = info['marks']['ear']
    top = co[:, 2].max()
    back = co[co[:, 2] > eye[2], 1].max()
    yc = (back + pm['tip'][1]) * 0.5
    return dict(eye=eye, eye_x=abs(le[0]), pm=pm, ear=ear, top=top, yc=yc, back=back)


def phi_of(P, yc):
    return np.arctan2(np.abs(P[:, 0]), -(P[:, 1] - yc))     # 0 delante, pi detrás (simétrico)


def beard_mask(P, L):
    """Zona de barba (0..1) en 3D: bigote, perilla, mejillas bajo la línea del pómulo, patillas y papada."""
    ez = L['eye'][2]
    pm = L['pm']
    z_sn, z_st, z_chin = pm['sn'][0], pm['st'][0], pm['chin'][0]
    phi = np.degrees(phi_of(P, L['yc']))
    z = P[:, 2]
    x = np.abs(P[:, 0])
    # borde superior (línea de las mejillas) en función del ángulo
    top = np.interp(phi, [0, 9, 16, 24, 45, 70, 84, 92, 100],
                    [z_sn - 0.004, z_sn - 0.006, z_st + 0.006, z_st + 0.014, ez - 0.04, ez - 0.026, ez - 0.005,
                     ez + 0.006, ez + 0.004])
    top += HF.fbm3(P, 160.0, 3, 41) * 0.005
    up = sst(top + 0.006, top - 0.016, z)
    # borde inferior (cuello): bajo la barbilla, más alto en los lados
    bot = np.interp(phi, [0, 30, 60, 90, 100], [z_chin - 0.05, z_chin - 0.045, z_st - 0.065, z_st - 0.05, ez - 0.03])
    lo = sst(bot - 0.012, bot + 0.012, z)
    behind = sst(102, 94, phi)                       # nada detrás de la patilla
    # labios fuera (bermellón)
    lip = ((x / 0.027) ** 2 + ((z - (z_st + 0.0005)) / 0.0105) ** 2) < 1.0
    lipm = np.where(lip & (phi < 30), 0.0, 1.0)
    return up * lo * behind * lipm


def scalp_mask(P, L):
    """Cuero cabelludo (0..1): por encima de la línea del pelo (frente, entradas, patillas, nuca), sin orejas."""
    ez = L['eye'][2]
    phi = np.degrees(phi_of(P, L['yc']))
    z = P[:, 2]
    hl = np.interp(phi, [0, 22, 38, 60, 80, 92, 110, 140, 180],
                   [ez + 0.072, ez + 0.07, ez + 0.06, ez + 0.05, ez + 0.03, ez + 0.006, ez + 0.0, ez - 0.07, ez - 0.095])
    hl += HF.fbm3(P, 120.0, 3, 42) * 0.005
    s = sst(hl - 0.004, hl + 0.006, z)
    ex, ey, ezz = L['ear']
    ear = np.exp(-(((np.abs(P[:, 0]) - ex) / 0.03) ** 2 + ((P[:, 1] - ey) / 0.026) ** 2 + ((z - ezz) / 0.036) ** 2))
    return s * (1 - sst(0.3, 0.7, ear))


def synth_heads(work, out, res, mhdir):
    d = np.load(os.path.join(work, 'heads.npz'))
    info = json.load(open(os.path.join(work, 'info.json')))
    uv, uvmh, tris = d['uv'], d['uvmh'], d['tris']
    tid, bary = gbuffer(uv, tris, res)
    UVMH, m = HT.interp_corner(uvmh, tid, bary)
    t = tid[m]
    n = len(t)
    print('cabezas: téxeles', n)
    skins = {}

    def skin(name):
        if name not in skins:
            dd = os.path.join(mhdir, 'skins', name)
            png = [f for f in sorted(os.listdir(dd)) if f.endswith('.png')][0]
            skins[name] = HT.srgb_to_lin(HT.load_image(os.path.join(dd, png))[..., :3]).astype(np.float32)
        return HT.sample(skins[name], UVMH)

    def lowpass(vals, r=10):
        img = finish(vals, m, res, iters=r + 2)
        return HT.blur(HT.blur(img, r), r)[m]

    ao = load_ao(os.path.join(work, 'ao_head.png'), res, m)
    # ---- normal y rugosidad compartidas (geometría de la cara f1; misma topología → mismas UV)
    co1, nr1 = d['co_f1'], d['nrm_f1']
    P1, _ = HT.interp(co1, tris, tid, bary)
    N1, _ = HT.interp(nr1, tris, tid, bary)
    N1 /= np.maximum(np.linalg.norm(N1, axis=1, keepdims=True), 1e-9)
    dPdu, dPdv = HT.tri_tangents(co1, uv, tris)
    L1 = head_marks(d, 'f1', info)
    ez = L1['eye'][2]
    pm = L1['pm']
    ex = L1['eye_x']

    def wrinkles(Pq):
        x, y, z = np.abs(Pq[:, 0]), Pq[:, 1], Pq[:, 2]
        front = sst(L1['yc'] - 0.02, L1['yc'] - 0.06, y)
        h = np.zeros(len(Pq))
        # frente: 4 líneas horizontales onduladas
        wob = HF.vnoise3(Pq, 40.0, 51) * 0.003
        for k in range(4):
            zk = ez + 0.036 + k * 0.0085 + wob
            h -= np.exp(-((z - zk) / 0.0007) ** 2) * sst(0.055, 0.02, x) * 0.00011 * front
        # patas de gallo: líneas desde el rabillo del ojo
        cx, cz = ex + 0.03, ez - 0.002
        ang = np.arctan2(z - cz, x - cx)
        rr = np.hypot(x - cx, z - cz)
        for a0 in (-0.45, -0.1, 0.25):
            h -= np.exp(-((ang - a0) / 0.07) ** 2) * sst(0.0, 0.006, rr) * sst(0.022, 0.012, rr) * 0.00008 * front
        # surco nasogeniano: del ala de la nariz a la comisura
        zn, zm = pm['sn'][0] + 0.008, pm['st'][0] - 0.006
        tt = np.clip((zn - z) / max(zn - zm, 1e-3), 0, 1)
        xl = 0.021 + tt * 0.012
        on = (z < zn + 0.004) & (z > zm - 0.008)
        h -= np.exp(-((x - xl) / 0.0028) ** 2) * on * 0.00045 * front
        # párpado inferior y ojeras
        h -= np.exp(-((z - (ez - 0.013 - 0.004 * ((x - ex) / 0.02) ** 2)) / 0.0012) ** 2) * sst(0.06, 0.04, x) * \
            sst(0.0, 0.01, x) * 0.00008 * front
        # labios: estrías verticales finas
        lip = ((x / 0.026) ** 2 + ((z - pm['st'][0]) / 0.010) ** 2) < 1.0
        h -= lip * (np.abs(np.sin(Pq[:, 0] * 2400.0 + HF.vnoise3(Pq, 300.0, 52) * 2)) ** 6) * 0.00003
        # piel: poros (hoyitos) y microrrelieve; más poros en nariz y mejillas
        pore_d = 0.6 + 0.6 * np.exp(-((x / 0.035) ** 2) - ((z - (ez - 0.035)) / 0.03) ** 2)
        pn = HF.vnoise3(Pq, 3600.0, 53)
        h -= np.clip((pn - 0.62) / 0.38, 0, 1) * 0.000035 * pore_d
        h += HF.fbm3(Pq, 1200.0, 3, 54) * 0.000012
        return h

    def lid_margin(P, Lm, dd):
        """Borde libre de los párpados: piel a < 1-2 mm del globo ocular, delante del centro del ojo (0..1)."""
        out = np.zeros(len(P))
        for k in ('l', 'r'):
            c = dd[f'mk_joint-{k}-eye_{Lm}']
            dist = np.linalg.norm(P - c, axis=1)
            near = dist < 0.03
            r0 = np.quantile(dist[near & (P[:, 1] < c[1])], 0.01)          # radio del globo (piel apoyada)
            front = sst(c[1] + 0.002, c[1] - 0.004, P[:, 1])
            out = np.maximum(out, sst(r0 + 0.0026, r0 + 0.0008, dist) * front)
        return out

    marg1 = lid_margin(P1, 'f1', d)
    beard1g = beard_mask(P1, L1)
    _fl1 = tangential(np.tile(np.array([0.0, -0.25, -1.0]), (len(P1), 1)), N1)

    def wrinkles_b(Pq):
        # folículos / raíz del vello de la barba: relieve muy fino a lo largo del flujo (todas las caras)
        o = np.array([0.0, L1['pm']['st'][1], L1['pm']['st'][0]])
        return wrinkles(Pq) + beard1g * (strands(Pq, _fl1, 1700.0, 2.5, 81, o) - 0.5) * 0.000022

    nrm_t, _ = HT.height_to_normal(wrinkles_b, P1, N1, dPdu[t], dPdv[t], eps=0.00012)
    save_normal(os.path.join(out, 'head_normal.png'), nrm_t, m, res)
    print('normal cabeza ok')
    scalp1 = scalp_mask(P1, L1)
    beard1 = beard_mask(P1, L1)
    x1, z1 = np.abs(P1[:, 0]), P1[:, 2]
    tz = np.exp(-((x1 / 0.018) ** 2) - ((z1 - (ez + 0.04)) / 0.03) ** 2) + \
        np.exp(-((x1 / 0.012) ** 2) - ((z1 - (ez - 0.03)) / 0.02) ** 2)
    lipm = ((x1 / 0.027) ** 2 + ((z1 - pm['st'][0]) / 0.0105) ** 2 < 1.0) & (P1[:, 1] < L1['yc'] - 0.06)
    rough = 0.5 - 0.1 * np.clip(tz, 0, 1) + 0.12 * scalp1 + 0.05 * beard1
    rough = np.where(lipm, 0.42, rough) + HF.vnoise3(P1, 600.0, 55) * 0.04
    ex_, ey_, ez_ = L1['ear'] if isinstance(L1['ear'], (list, tuple)) else L1['ear']
    ear = np.exp(-(((x1 - ex_) / 0.025) ** 2 + ((P1[:, 1] - ey_) / 0.022) ** 2 + ((z1 - ez_) / 0.032) ** 2))
    nose = np.exp(-((x1 / 0.016) ** 2) - ((z1 - pm['tip'][0]) / 0.014) ** 2) * (P1[:, 1] < pm['tip'][1] + 0.025)
    rough = rough + (0.1 - rough) * marg1                       # línea húmeda del párpado
    sss = np.clip(0.35 + 0.65 * ear + 0.35 * nose + 0.25 * lipm + 0.3 * marg1, 0, 1)
    orm = np.stack([ao if ao is not None else np.ones(n), np.clip(rough, 0.1, 0.8), sss], axis=1)
    HT.save_png(os.path.join(out, 'head_orm.png'), finish(orm, m, res))
    # ---- color por cara
    for fid, spec in info['faces'].items():
        co, nr = d['co_' + fid], d['nrm_' + fid]
        P, _ = HT.interp(co, tris, tid, bary)
        N, _ = HT.interp(nr, tris, tid, bary)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        L = head_marks(d, fid, info)
        ezf = L['eye'][2]
        ws = spec['skin']
        main = max(ws, key=ws.get)
        A1 = skin(main)
        if len(ws) > 1:
            mix = sum(skin(k) * w for k, w in ws.items()) / sum(ws.values())
            A = A1 + (lowpass(mix) - lowpass(A1))          # detalle de la foto principal, tono de la mezcla
        else:
            A = A1
        A = np.clip(A * np.array(spec['tone']), 0, 1)
        hair = lin(spec['hair'])
        skin_ref = np.median(A[(P[:, 2] > ezf + 0.02) & (P[:, 2] < ezf + 0.045) & (np.abs(P[:, 0]) < 0.03)], axis=0)
        # rubor de mejillas/nariz/orejas y ojeras (sutil)
        red = np.array([1.0, 0.78, 0.76])
        cheeks = np.exp(-(((np.abs(P[:, 0]) - 0.045) / 0.026) ** 2) - ((P[:, 2] - (ezf - 0.03)) / 0.026) ** 2)
        nose = np.exp(-((P[:, 0] / 0.016) ** 2) - ((P[:, 2] - L['pm']['tip'][0]) / 0.017) ** 2)
        ex2, ey2, ez2 = L['ear']
        ears = np.exp(-(((np.abs(P[:, 0]) - ex2) / 0.02) ** 2 + ((P[:, 1] - ey2) / 0.025) ** 2 + ((P[:, 2] - ez2) / 0.033) ** 2))
        blot = 0.6 + 0.8 * np.clip(HF.fbm3(P, 60.0, 3, 61) * 0.6 + HF.fbm3(P, 220.0, 2, 62) * 0.4, 0, 1)
        flush = np.clip((cheeks * 0.75 + nose * 0.9 + ears * 0.85) * blot, 0, 1)
        A = A * (1 + (red - 1) * 0.5 * flush[:, None])
        # manchas de hemoglobina/melanina por toda la cara (piel no uniforme)
        mott = HF.fbm3(P, 140.0, 3, 63)
        A = A * (1 + 0.06 * (mott - 0.5)[:, None] * np.array([0.6, 1.3, 1.2]))
        # poros: puntitos algo más oscuros (más en nariz y mejillas)
        pn = HF.vnoise3(P, 3600.0, 53)
        pd = 0.6 + 0.6 * np.exp(-((P[:, 0] / 0.035) ** 2) - ((P[:, 2] - (ezf - 0.035)) / 0.03) ** 2)
        A = A * (1 - 0.07 * np.clip((pn - 0.62) / 0.38, 0, 1) * pd)[:, None]
        # labios: borde del bermellón difuminado y menos saturados (que no parezcan pintados)
        st_z = L['pm']['st'][0]
        le = np.sqrt((P[:, 0] / 0.027) ** 2 + ((P[:, 2] - st_z) / 0.0105) ** 2)
        front_l = P[:, 1] < L['yc'] - 0.06
        lb = np.exp(-((le - 1.0) / 0.22) ** 2) * front_l
        A = A + (lowpass(A, 4) - A) * (0.85 * lb)[:, None]
        lin_ = (le < 1.1) & front_l
        gl = lum(A)[:, None]
        A = np.where(lin_[:, None], gl + (A - gl) * 0.8, A)
        # borde de los párpados: raíz de las pestañas (arriba, oscura) y línea de agua rosada (abajo)
        mg = lid_margin(P, fid, d)
        upper = P[:, 2] > ezf + 0.001
        A = A + (hair[None, :] * 0.7 - A) * (mg * upper * 0.55)[:, None]
        A = A * (1 + (np.array([1.08, 0.86, 0.84]) - 1) * (mg * (~upper) * 0.7)[:, None])
        under = np.exp(-(((np.abs(P[:, 0]) - L['eye_x']) / 0.018) ** 2) - ((P[:, 2] - (ezf - 0.016)) / 0.007) ** 2)
        A = A * (1 - 0.12 * under[:, None] * np.array([1.0, 1.1, 0.9]))
        # grano fotográfico: paso alto de la luminancia de la foto principal (pelo real de la foto en el cráneo)
        Lp = lum(A1)
        grain = np.clip(Lp / np.maximum(lowpass(Lp[:, None], 5)[:, 0], 1e-4), 0.45, 1.7)
        # cuero cabelludo: pelo rapado / corto con el grano de la foto, desvanecido hacia la línea del pelo
        sc = scalp_mask(P, L)
        crown = np.array([0.0, L['back'] - 0.06, L['top'] - 0.01])
        fl_s = tangential(P - crown, N)
        scalp_kind = spec.get('scalp', 'buzz')
        cover = {'shaved': 0.35, 'buzz': 0.8, 'short': 0.93}.get(scalp_kind, 0.8)
        s1 = strands(P, fl_s, 1500.0, {'shaved': 2.0, 'buzz': 4.0, 'short': 8.0}.get(scalp_kind, 4.0), 71, crown) * 2 - 1
        fade = np.clip(sst(0.0, 0.85, sc) * (0.9 + 0.2 * gnoise3(P, 300.0, 74)), 0, 1)
        dens = np.clip(cover * fade + 0.1 * s1 * fade, 0, 1)
        scalp_skin = lum(skin_ref) * np.array([1.0, 0.86, 0.8]) * 1.1
        hc = hair[None, :] * (grain ** 1.3)[:, None] * (1 + 0.15 * s1)[:, None]
        hair_col = scalp_skin[None, :] * (grain ** 0.5)[:, None] + (hc - scalp_skin[None, :] * (grain ** 0.5)[:, None]) * dens[:, None]
        A = A + (hair_col - A) * sc[:, None]
        # barba: sombra de afeitado + vello fino con flujo hacia abajo, borde irregular que se aclara
        bm = beard_mask(P, L)
        kind = spec.get('beard', 'none')
        fl_b = tangential(np.tile(np.array([0.0, -0.25, -1.0]), (len(P), 1)), N)
        origin = np.array([0.0, L['pm']['st'][1], L['pm']['st'][0]])
        # el interior de la boca (normales hacia dentro) no lleva barba
        rad = P - np.array([0.0, L['yc'], ezf - 0.03])
        rad /= np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-9)
        bm = bm * sst(-0.05, 0.25, (N * rad).sum(axis=1))
        fine = strands(P, fl_b, 1700.0, {'none': 1.5, 'stubble': 2.5, 'short': 5.0, 'full': 8.0}[kind], 81, origin) * 2 - 1
        fine2 = gnoise3(P, 2600.0, 85)
        edge = np.clip(sst(0.0, 0.9, bm) * (0.8 + 0.4 * gnoise3(P, 250.0, 84)), 0, 1)
        shade, cov = {'none': (0.07, 0.0), 'stubble': (0.18, 0.34), 'short': (0.22, 0.6), 'full': (0.25, 0.78)}[kind]
        A = A * (1 - shade * bm)[:, None] * (1 - 0.06 * bm[:, None] * np.array([1.0, 0.6, 0.2]))
        # pelos sueltos en el borde: la densidad cae con el borde y el umbral de cada hebra
        bdens = np.clip((cov + 0.22 * fine + 0.1 * fine2) * edge ** 1.6, 0, 1)
        bdens = bdens * np.clip(0.55 + 0.6 * (fine * 0.5 + 0.5) + 0.4 * edge, 0, 1)
        hb = hair[None, :] * (0.85 + 0.3 * fine)[:, None]
        A = A + (hb - A) * bdens[:, None]
        # sombra propia de la masa de pelo (más cuanto más poblada) y entre hebras
        vol = {'none': 0.0, 'stubble': 0.08, 'short': 0.2, 'full': 0.32}[kind]
        A = A * (1 - vol * edge * (0.6 + 0.4 * (0.5 - 0.5 * fine)))[:, None]
        # cantidad de pelo (barba + cuero cabelludo) → alfa del color: el material la usa para la rugosidad,
        # el brillo de fibras (sheen) y para quitar la dispersión de la piel bajo el pelo
        hk = np.maximum(np.clip(bdens * 1.15, 0, 1),
                        dens * sc * {'shaved': 0.25, 'buzz': 0.75, 'short': 1.0}.get(scalp_kind, 0.75))
        HT.save_png(os.path.join(out, f'head_{fid}_hair.png'), finish(np.repeat(np.clip(hk, 0, 1)[:, None], 3, 1), m, res))
        # base de las cejas (rellena por debajo de las tarjetas)
        brow = np.exp(-(((np.abs(P[:, 0]) - (L['eye_x'] + 0.004)) / 0.022) ** 2) -
                      ((P[:, 2] - (ezf + 0.019 - 0.12 * (np.abs(P[:, 0]) - L['eye_x']) ** 2 * 10)) / 0.0045) ** 2)
        brow *= (P[:, 1] < L['yc'] - 0.05)
        A = A + (hair * 1.2 - A) * (np.clip(brow, 0, 1) * 0.35)[:, None]
        if ao is not None:
            A = A * (0.55 + 0.45 * ao)[:, None] ** 0.5
        save_srgb(os.path.join(out, f'head_{fid}_color.png'), np.clip(A, 0, 1), m, res)
        print('cara', fid, kind, scalp_kind)


def pack(work, dst):
    """PNG de trabajo → WebP finales del juego (public/assets/characters/tex/)."""
    from PIL import Image
    src = os.path.join(work, 'tex')
    os.makedirs(dst, exist_ok=True)
    jobs = []
    for f in sorted(os.listdir(src)):
        if not f.endswith('.png') or f in ('gear_alpha.png', 'gear_orm_r.png') or f.endswith('_hair.png'):
            continue
        name = f[:-4]
        half = name.endswith('_orm')                       # ORM a 1K (baja frecuencia)
        q = 92 if ('normal' in name or half) else 90
        jobs.append((f, name, half, q))
    total = 0
    for f, name, half, q in jobs:
        im = Image.open(os.path.join(src, f))
        im.load()
        im = im.convert('RGB')
        if name.startswith('gear_') and name.endswith('_color'):
            a = Image.open(os.path.join(src, 'gear_alpha.png')).convert('L')
            im = Image.merge('RGBA', (*im.split(), a))
        exact = False
        hairf = os.path.join(src, name[:-len('_color')] + '_hair.png')
        if name.startswith('head_') and name.endswith('_color') and os.path.exists(hairf):
            # alfa = 1 - 0,9·pelo (nunca 0: la piel conserva su color con cualquier decodificador)
            # máscara suave (el material solo la usa para rugosidad, sheen y SSS): alfa con pérdida, 1/3 del tamaño
            from PIL import ImageFilter
            h = Image.open(hairf).convert('L').filter(ImageFilter.GaussianBlur(1.5)).point(lambda v: 255 - round(v * 0.9))
            im = Image.merge('RGBA', (*im.split(), h))
            exact = True
        if half:
            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
        rf = os.path.join(src, 'gear_orm_r.png')
        if name == 'gear_orm' and os.path.exists(rf):
            # oclusión del equipo por variante (blender/gear_ao.py): sustituye el canal R donde su alfa > 0
            ra = Image.open(rf).convert('RGBA')
            assert ra.size == im.size, (ra.size, im.size)
            r, g, b = im.split()
            r = Image.composite(ra.getchannel('R'), r, ra.getchannel('A').point(lambda v: 255 if v > 0 else 0))
            im = Image.merge('RGB', (r, g, b))
            print('gear_orm: canal R de gear_orm_r.png')
        out = os.path.join(dst, name + '.webp')
        im.save(out, 'WEBP', quality=q, method=6, alpha_quality=50 if exact else 100, exact=exact)
        total += os.path.getsize(out)
        print('webp', name, im.size, os.path.getsize(out) // 1024, 'KB')
    # atlas combinados del cuerpo: [uniforme | cabeza] (u del cuerpo ∈ [0, 2] → u/2)
    for name, a, b, q in (('body_normal', 'uniform_normal.png', 'head_normal.png', 92),
                          ('body_orm', 'uniform_orm.png', 'head_orm.png', 92)):
        A = Image.open(os.path.join(src, a)).convert('RGB')
        B = Image.open(os.path.join(src, b)).convert('RGB')
        if name == 'body_orm':                             # ORM a la mitad, como los sueltos
            A = A.resize((A.width // 2, A.height // 2), Image.LANCZOS)
            B = B.resize((B.width // 2, B.height // 2), Image.LANCZOS)
        assert A.size == B.size
        im = Image.new('RGB', (A.width * 2, A.height))
        im.paste(A, (0, 0))
        im.paste(B, (A.width, 0))
        out = os.path.join(dst, name + '.webp')
        im.save(out, 'WEBP', quality=q, method=6)
        total += os.path.getsize(out)
        print('webp', name, im.size, os.path.getsize(out) // 1024, 'KB')
    print('total', total // 1024, 'KB')


if __name__ == '__main__':
    work = arg('--work')
    if arg('--pack'):
        pack(work, arg('--pack'))
        sys.exit(0)
    mh = arg('--mh')
    res = int(arg('--res', '2048'))
    only = arg('--only')
    out = os.path.join(work, 'tex')
    os.makedirs(out, exist_ok=True)
    if only in (None, 'uniform'):
        synth_uniform(work, out, res)
    if only in (None, 'heads'):
        synth_heads(work, out, res, mh)
