#!/usr/bin/env python3
"""Battle de Barrio - equipo táctico: texturas finales a partir del horno (sin Blender).

  python3 -I tools/characters/blender/hs_equipo_texturas.py --trabajo DIR [--res 4096] [--solo A|B] [--color]

Lee DIR/horno/*.npy y escribe DIR/tex/gear_A_color.webp, gear_B_color.webp (sRGB), gear_normal.webp (+Y = +v de Blender) y
gear_orm.webp (R = oclusión, G = rugosidad, B = metal; a mitad de resolución). Con --color, solo los dos primeros.
Cada material tiene su tejido (relieve en coordenadas de tela, en metros), su albedo y rugosidad medidos en la gama real
(nailon 4-9 %, polímero negro 3-4 %, acero 45 %) y su forma de gastarse: el canto vivo descubre lo de debajo, los pliegues
salientes aclaran por roce, los huecos guardan polvo y suciedad."""
import sys, os, json, time
sys.path.append(os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]))
import numpy as np
from PIL import Image, ImageFilter

MATS = ['cordura', 'cincha', 'hilo', 'polimero', 'goma', 'metal', 'acero', 'velcro', 'gancho', 'malla3d', 'funda',
        'acento', 'punto', 'braga', 'lente', 'pintura', 'espuma', 'elastico', 'cuero', 'kydex', 'cargador', 'cordon',
        'gorra', 'parche', 'hilo_claro', 'laminado', 'tirador', 'luz', 'forro', 'pistola']
F = np.float32

# material: (rugosidad, metal, roce del canto 0..1, polvo 0..1)
FISICO = {
    'cordura': (.86, 0, .55, .75), 'cincha': (.62, 0, .55, .6), 'hilo': (.60, 0, .2, .4), 'polimero': (.46, 0, .60, .45), 'goma': (.72, 0, .25, .7),
    'metal': (.42, .55, .60, .25), 'acero': (.30, 1, .3, .2), 'velcro': (.96, 0, .2, .8), 'gancho': (.7, 0, .2, .6), 'malla3d': (.90, 0, .2, .5),
    'funda': (.90, 0, .45, .8), 'acento': (.80, 0, .35, .45), 'punto': (.95, 0, .3, .5), 'braga': (.93, 0, .3, .6), 'lente': (.07, .25, 0, .10),
    'pintura': (.62, 0, 1.0, .7), 'espuma': (.92, 0, .2, .5), 'elastico': (.72, 0, .35, .5), 'cuero': (.52, 0, .5, .25), 'kydex': (.50, 0, .7, .5),
    'cargador': (.50, 0, .7, .4), 'cordon': (.68, 0, .3, .5), 'gorra': (.90, 0, .65, .6), 'parche': (.82, 0, .4, .5), 'hilo_claro': (.6, 0, .2, .4),
    'laminado': (.74, 0, .5, .6), 'tirador': (.66, 0, .4, .4), 'luz': (.30, 0, 0, .1), 'forro': (.92, 0, .2, .3), 'pistola': (.40, .35, .42, .2)}

COLOR = {
    'A': {  # Lobos: equipo grafito, frío, sobre ropa azul acero; casco y gorra, del azul de la camisa. Ni negro (a la sombra se hundiría) ni gris claro (parecería piedra)
        'cordura': '#4d5257', 'cincha': '#44484d', 'hilo': '#7e858f', 'polimero': '#34363a', 'goma': '#2a2b2d', 'metal': '#4a4b4d', 'acero': '#b4b4b2',
        'velcro': '#484d56', 'gancho': '#3b4048', 'malla3d': '#3d424a', 'funda': '#47566b', 'acento': '#3466dc', 'punto': '#3e4b5e', 'braga': '#3d4c61',
        'lente': '#1a1d20', 'pintura': '#4a586c', 'espuma': '#34363a', 'elastico': '#43484f', 'cuero': '#34363a', 'kydex': '#3b3f45', 'cargador': '#303235',
        'cordon': '#43484f', 'gorra': '#45566c', 'parche': '#5b626c', 'hilo_claro': '#a9b4c8', 'laminado': '#53585f', 'tirador': '#8f4a33', 'luz': '#55595b',
        'forro': '#3f444b', 'pistola': '#303133', 'polvo': '#a29d92', 'mugre': '#2c2e32', 'debajo': '#26292e', 'aclara': '#8d949e'},
    'B': {  # Cuervos: equipo tabaco sobre camisa teja y pantalón arena; casco y chambergo, teja tostada
        'cordura': '#725a43', 'cincha': '#644e3b', 'hilo': '#a08a70', 'polimero': '#3f3731', 'goma': '#352e29', 'metal': '#4c443b', 'acero': '#b4b2ac',
        'velcro': '#6d5644', 'gancho': '#524236', 'malla3d': '#5d4a3b', 'funda': '#926241', 'acento': '#de5a1e', 'punto': '#75462c', 'braga': '#8c5638',
        'lente': '#1c1a17', 'pintura': '#895f40', 'espuma': '#3e352d', 'elastico': '#604c3c', 'cuero': '#4f3b2d', 'kydex': '#5d4a3b', 'cargador': '#423931',
        'cordon': '#604c3c', 'gorra': '#966442', 'parche': '#856c52', 'hilo_claro': '#e2c4a4', 'laminado': '#7a614d', 'tirador': '#8f4a33', 'luz': '#4e4f4b',
        'forro': '#5d4a3b', 'pistola': '#2f2e2d', 'polvo': '#b9a888', 'mugre': '#3b2e22', 'debajo': '#36291f', 'aclara': '#b39878'}}
# piezas que llevan otro color que el resto del equipo de su bando: {pieza: {material: color}}
PIEZA = {
    'A': {'mochila': {'cordura': '#475365', 'laminado': '#475365'}},
    'B': {'mochila': {'cordura': '#895739', 'laminado': '#895739'}}}
# tela de casco, gorra y chambergo: lisa, con el tinte comido por el sol a rodales
SOL = {'A': '#77889c', 'B': '#bc936f'}
# tinte propio de cada bolsa: tandas de tinte distintas, unas más lavadas que otras (valor, saturación hacia pardo)
TINTE = {'mag_abierto': .94, 'mag_tapa': 1.06, 'utilidad': .92, 'botiquin': 1.10, 'admin': 1.05, 'radio': .95, 'porta_pistola': .98, 'descarga': .90,
         'mochila': 1.12, 'cinturon': .90, 'faja': 1.0, 'hombrera': 1.02, 'placa_trasera': .98, 'torniquete': .8}


def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype(F)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-8), 1 / 2.4) - .055)


_P = np.random.default_rng(7).random(65536).astype(F)


def _h(x, y, z):
    return _P[(x * 7919 + y * 104729 + z * 15485863) & 65535]


def ruido(p, esc, s=0):
    """Ruido de valor 3D suavizado, −1..1. p (N, 3) en metros."""
    q = p * esc + s * 17.31 + 1000
    i = np.floor(q).astype(np.int64)
    f = (q - i).astype(F)
    f = f * f * (3 - 2 * f)
    x, y, z = i.T
    fx, fy, fz = f.T
    r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (fx if a else 1 - fx) * (fy if b else 1 - fy) * (fz if c else 1 - fz)
                r = r + w * _h(x + a, y + b, z + c)
    return r * 2 - 1


def fbm(p, esc, s=0, o=4):
    r, a, t = 0, 1, 0
    for k in range(o):
        r = r + ruido(p, esc * 2.03 ** k, s + k) * a
        t += a
        a *= .52
    return r / t * 1.6


def uv3(u, v):
    return np.stack([u, v, np.zeros_like(u)], 1)


# ------------------------------------------------------------------ relieve del tejido (m) y tono fino (−1..1)
def trama(m, u, v):
    s = np.sin
    pi2 = 2 * np.pi
    if m in ('cordura', 'laminado'):
        p = .00165                                              # trenzado 2×2 grueso
        a, b = u / p, v / p
        ch = np.sign(s(np.pi * a) * s(np.pi * b))
        h = np.where(ch > 0, np.abs(s(np.pi * a)) ** .6 * (.55 + .45 * np.abs(s(np.pi * b))), np.abs(s(np.pi * b)) ** .6 * (.55 + .45 * np.abs(s(np.pi * a))))
        return h * .00016, (h - .6) * 1.1 + .5 * ruido(uv3(u * .25, v), 900, 3) * .5
    if m == 'cincha':
        col = np.abs(((v / .0052) % 1) - .5) * .0052 * 2       # espiga
        h = .5 + .5 * s(pi2 * (u + col) / .0019)
        return h * .00013, (h - .5) * .9
    if m in ('elastico',):
        h = np.abs(s(np.pi * v / .0016)) * (.7 + .3 * s(pi2 * u / .0014))
        return h * .00016, (h - .55) * 1.0
    if m == 'velcro':
        q = uv3(u, v)
        h = .5 + .5 * fbm(q, 1050, 5, 3)
        return h * .00034, (h - .5) * 1.7
    if m == 'gancho':
        h = np.maximum(s(pi2 * u / .0017), 0) * np.maximum(s(pi2 * v / .0014), 0)
        return h * .0003, (h - .3)
    if m == 'malla3d':
        a, b = u / .0036, v / .0036 * 1.155
        b2 = b * 1.0
        d = np.minimum(np.hypot((a % 1) - .5, (b2 % 2) - .5), np.minimum(np.hypot(((a + .5) % 1) - .5, ((b2 + 1) % 2) - .5), 9))
        h = sst(.24, .40, d)
        return h * .0006, (h - .8) * 2.2
    if m in ('funda',):
        p = .00125
        h = .5 + .5 * s(pi2 * (u + v) / p)
        g = np.minimum(np.abs(((u / .0066) % 1) - .5), np.abs(((v / .0066) % 1) - .5)) * .0066       # antidesgarro
        rip = sst(.0008, .0003, g)
        return h * .00006 + rip * .00014, (h - .5) * .45 + rip * .35
    if m in ('gorra', 'parche', 'acento', 'forro'):
        h = .5 + .5 * s(pi2 * (u + v * .9) / .00155)           # sarga
        return h * .00011, (h - .5) * .8 + .35 * ruido(uv3(u, v * .2), 800, 9)
    if m == 'punto':
        col = (u / .0030) % 1
        zz = np.abs(col - .5) * 2
        h = (1 - np.abs(zz - .5) * 2) ** .7 * (.62 + .38 * s(pi2 * (v / .0021 + zz * .55)))
        return h * .00042, (h - .45) * 1.6
    if m == 'braga':
        col = (u / .0018) % 1
        zz = np.abs(col - .5) * 2
        h = (1 - np.abs(zz - .5) * 2) ** .8 * (.7 + .3 * s(pi2 * (v / .0015 + zz * .5)))
        return h * .00016, (h - .5) * .8
    if m == 'espuma':
        h = .5 + .5 * fbm(uv3(u, v), 700, 11, 3)
        return h * .00022, (h - .5) * .8
    if m == 'cuero':
        n = np.abs(fbm(uv3(u, v), 420, 13, 3))
        h = sst(0, .25, n)
        return h * .00012, (h - .7) * .5
    if m in ('polimero', 'kydex', 'cargador', 'pistola'):
        h = .5 + .5 * fbm(uv3(u, v), 800, 17, 2)
        return h * (.00004 if m == 'pistola' else .00007), (h - .5) * .25
    if m == 'goma':
        h = .5 + .5 * fbm(uv3(u, v), 500, 19, 2)
        return h * .00006, (h - .5) * .3
    if m == 'pintura':
        h = .5 + .5 * fbm(uv3(u, v), 620, 23, 3)               # pintura antideslizante con arenilla
        return h * .00016, (h - .5) * .5
    if m in ('cordon', 'hilo', 'hilo_claro', 'tirador'):
        h = .5 + .5 * s(pi2 * (u + v) / .0011)
        return h * .00006, (h - .5) * .6
    return np.zeros_like(u), np.zeros_like(u)


def rellena(im, ok, n=10):
    """Sangrado: extiende el borde de cada carta n téxeles y después el resto con el promedio por niveles."""
    im, ok = im.copy(), ok.copy()
    for _ in range(n):
        s, w = np.zeros_like(im), np.zeros(ok.shape, F)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            o = np.roll(ok, d, ax)
            s += np.where(o[..., None], np.roll(im, d, ax), 0)
            w += o
        q = ~ok & (w > 0)
        im[q] = s[q] / w[q][:, None]
        ok |= q
    # huecos grandes: pirámide
    niv = [(im * ok[..., None], ok.astype(F))]
    while niv[-1][0].shape[0] > 4:
        a, w = niv[-1]
        n2 = a.shape[0] // 2
        niv.append((a.reshape(n2, 2, n2, 2, -1).sum((1, 3)), w.reshape(n2, 2, n2, 2).sum((1, 3))))
    a, w = niv[-1]
    r = a / np.maximum(w, 1e-6)[..., None]
    for a, w in niv[-2::-1]:
        r = np.repeat(np.repeat(r, 2, 0), 2, 1)
        q = w > 0
        r[q] = a[q] / w[q][:, None]
    return r


def afina(p, l90, l99, T=64):
    """Rebaja el grano más fino (lo que no cabe en la mitad de tamaño) hasta que el 10 % y el 1 % peor de las teselas queden bajo esos errores (0..255).
    El compresor del juego (TextureCompressor.js, LIMITES) sube entonces la mitad de tamaño: unos 17 MB menos de gráfica en el color y 4 en el ORM.
    La usan también tex_uniforme.py y tools/blender/weapons/arms_hi.py."""
    a = np.asarray(p, np.float32)
    h, w = a.shape[:2]
    up = np.stack([np.asarray(Image.fromarray(a[..., c]).resize((w // 2, h // 2), Image.BOX).resize((w, h), Image.BILINEAR)) for c in range(3)], -1)
    d = a - up
    e = np.sort(np.sqrt((np.abs(d).max(-1) ** 2).reshape(T, h // T, T, w // T).mean((1, 3))).ravel())
    k = min(1.0, l90 / e[int(.90 * e.size)], l99 / e[int(.99 * e.size)])
    print('   grano fino x', round(float(k), 3), 'error p90, p99:', e[int(.90 * e.size)].round(2), e[int(.99 * e.size)].round(2))
    return p if k >= 1 else Image.fromarray((np.clip(up + d * k, 0, 255) + .5).astype(np.uint8))


def main():
    ar = sys.argv[1:]
    g = lambda n, d=None: ar[ar.index(n) + 1] if n in ar else d
    tr = g('--trabajo')
    t0 = time.time()
    L = lambda n: np.load(os.path.join(tr, 'horno', n + '.npy'))
    H = json.load(open(os.path.join(tr, 'horno', 'horno.json')))
    res, dens = H['res'], H['dens'] * H['res'] / 4096
    datos, comp = L('datos'), L('comp')
    ok = comp >= 0
    I = np.nonzero(ok)
    mid = datos[..., 2][ok].astype(np.int16)
    u, v = datos[..., 0][ok].astype(F), datos[..., 1][ok].astype(F)
    pos = L('pos')[ok].astype(F)
    nor = L('normal')[ok].astype(F) / 255 * 2 - 1
    ao = L('ao')[ok].astype(F) / 255
    can = 1 - L('canto')[ok].astype(F) / 255
    co = comp[ok]
    ag = L('aogrande').astype(F) / 255
    k = res // ag.shape[0]
    ag = np.asarray(Image.fromarray(ag).resize((res, res), Image.BICUBIC))[ok]
    N = len(mid)
    noms = H['comps']
    print('leído', N, round(time.time() - t0, 1), flush=True)
    # telas arrugadas: donde el rayo dio en la vuelta de un pliegue (cara de canto o del revés) se rellena con lo de alrededor
    for i in [i for i, x in enumerate(noms) if x.startswith('braga')]:
        e_ = co == i
        mal = e_ & (nor[:, 2] < .30)
        W0 = np.zeros((res, res, 5), F)
        b = e_ & ~mal
        W0[I[0][b], I[1][b]] = np.concatenate([nor[b], ao[b, None], np.ones((b.sum(), 1), F)], 1)
        pir = [W0]
        while pir[-1].shape[0] > 32:
            q = pir[-1]
            pir.append(.25 * (q[::2, ::2] + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2]))
        c_ = pir[-1]
        for q in pir[-2::-1]:
            g_ = np.repeat(np.repeat(c_, 2, 0), 2, 1)
            for ax in (0, 1):
                g_ = .25 * np.roll(g_, 1, ax) + .5 * g_ + .25 * np.roll(g_, -1, ax)
            c_ = q + g_ * (1 - np.clip(q[..., 4:5], 0, 1)) * .999
        r_ = c_[I[0][mal], I[1][mal]]
        r_ = r_ / np.maximum(r_[:, 4:5], 1e-6)
        nor[mal] = r_[:, :3] / np.maximum(np.linalg.norm(r_[:, :3], axis=1, keepdims=True), 1e-6)
        ao[mal] = r_[:, 3] * .85
        print('   pliegues rellenados en', noms[i], round(float(mal.sum() / max(e_.sum(), 1)), 3), flush=True)
    # ---- relieve del tejido y pendiente en el atlas
    alt, tono = np.zeros(N, F), np.zeros(N, F)
    for i, m in enumerate(MATS):
        s = mid == i
        if s.any():
            a, b = trama(m, u[s], v[s])
            alt[s], tono[s] = a, b
    M = np.zeros((res, res), F)
    M[I] = alt
    G = np.full((res, res), -1, np.int32)
    G[I] = mid.astype(np.int32) + co.astype(np.int32) * 64
    pend = []
    for ax in (1, 0):                                         # x, y del atlas (fila 0 = v 0)
        a, b = np.roll(M, -1, ax), np.roll(M, 1, ax)
        ga, gb = np.roll(G, -1, ax) == G, np.roll(G, 1, ax) == G
        d = (np.where(ga, a, M) - np.where(gb, b, M)) / np.maximum(ga.astype(F) + gb, 1)
        pend.append((d * dens)[ok])
    # curvatura del relieve horneado: saliente (+) / hueco (−), a dos escalas
    Z = np.zeros((res, res, 2), F)
    Z[I] = nor[:, :2] / np.maximum(nor[:, 2:3], .3)

    def curva(n):
        c = Z.copy()
        w = ok.astype(F)
        for _ in range(n):
            for ax in (0, 1):
                c = (np.roll(c, 1, ax) + 2 * c + np.roll(c, -1, ax)) * .25
                w = (np.roll(w, 1, ax) + 2 * w + np.roll(w, -1, ax)) * .25
        c = c / np.maximum(w, .25)[..., None]
        d = (np.roll(c[..., 0], -1, 1) - np.roll(c[..., 0], 1, 1) + np.roll(c[..., 1], -1, 0) - np.roll(c[..., 1], 1, 0)) * .5
        return d[ok]
    c1, c2 = curva(1), curva(6)
    sal = np.clip(c1 * 1.3, 0, 1) * .6 + np.clip(c2 * 5, 0, 1) * .7
    hue = np.clip(-c1 * 1.3, 0, 1) * .6 + np.clip(-c2 * 5, 0, 1) * .7
    del Z
    nx, ny = nor[:, 0] / np.maximum(nor[:, 2], .2) - pend[0], nor[:, 1] / np.maximum(nor[:, 2], .2) - pend[1]
    # el fondo de un pliegue de tela, visto casi de canto, salía como un desgarrón negro: pendiente con tope y sombra con suelo
    pliegue = np.isin(co, [i for i, x in enumerate(H['comps']) if x.startswith(('braga', 'pasamontanas'))])
    tp = np.where(pliegue, 1.1, 3.0).astype(F)
    q = np.minimum(1, tp / np.maximum(np.sqrt(nx * nx + ny * ny), 1e-6))
    # el brazalete va tirante: sus arrugas pequeñas, a pleno color y con el sol de lado, se leían como manchas claras
    q = np.where(co == H['comps'].index('brazalete'), q * .30, q) if 'brazalete' in H['comps'] else q
    nx, ny = nx * q, ny * q
    ao = np.where(pliegue, .42 + .58 * ao, ao)
    # las cintas de la rodillera: de pie, su frente queda tapado por la cazoleta (negro), pero agachado asoma
    if 'rodillera' in H['comps']:
        cin = (co == H['comps'].index('rodillera')) & np.isin(mid, [MATS.index(x) for x in ('cincha', 'elastico', 'velcro') if x in MATS])
        ao, ag = np.where(cin, .62 + .38 * ao, ao), np.where(cin, .70 + .30 * ag, ag)
    # mochila: el nivel de lejos no lleva el bolsillo y enseñaba el paño que queda debajo, negro por la oclusión del propio bolsillo.
    # Se aclara lo tapado, no el borde: de cerca sigue la sombra de contacto y de lejos queda el dibujo del bolsillo
    if 'mochila' in H['comps']:
        s_ = (co == H['comps'].index('mochila')) & np.isin(mid, [MATS.index(x) for x in ('cordura', 'laminado')])
        b_ = np.ones((res, res), F)
        b_[I[0][s_], I[1][s_]] = np.minimum(ao, ag)[s_]
        b_ = Image.fromarray((np.clip(b_, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(res // 128)).filter(ImageFilter.BoxBlur(res // 128))
        b_ = np.asarray(b_)[ok].astype(F) / 255
        piso = np.where(s_, .84 * sst(.60, .34, b_), 0)
        ao, ag = np.maximum(ao, piso), np.maximum(ag, piso)
    nz = 1 / np.sqrt(1 + nx * nx + ny * ny)
    print('relieve', round(time.time() - t0, 1), flush=True)
    # ---- ruidos en el espacio (sin saltos entre cartas)
    des = pos + co[:, None] * np.array([3.7, 1.9, 5.3], F)
    n1, n2, n3 = fbm(des, 14, 1), fbm(des, 60, 5), fbm(des, 260, 9, 3)
    fis = np.array([FISICO[m] for m in MATS], F)
    rug, met, roc, pol = fis[mid].T
    nm = np.array(noms)[co] if N < 0 else None
    ic = {n: i for i, n in enumerate(noms)}
    es = lambda *q: np.isin(co, [ic[x] for x in q if x in ic])
    mt = lambda *q: np.isin(mid, [MATS.index(x) for x in q])
    # canto vivo: solo en lo rígido descubre el material; en tela aclara
    e = sst(.10, .55, can)
    e2 = sst(.02, .30, can)
    rig = mt('polimero', 'metal', 'kydex', 'cargador', 'pistola', 'pintura', 'goma')
    roce = np.clip(e * (.75 + .9 * n3 + .5 * n2) + .35 * e2 * sst(.1, .7, n2 + n3), 0, 1) * roc
    vivo = np.clip(sst(.40, .85, can) * (.45 + .7 * n3 + .5 * n2), 0, 1) * roc
    # desconchones de la pintura del casco: islas nítidas, más en los cantos y en la coronilla
    pin = mt('pintura')
    dsc = sst(.02, .10, n3 * .55 + n2 * .6 + e2 * .75 + .20 * n1 - .74) * pin
    halo = sst(-.10, .02, n3 * .55 + n2 * .6 + e2 * .75 + .20 * n1 - .74) * pin * (1 - dsc)
    ara = np.zeros(N, F)                                      # arañazos finos y rectos sobre lo rígido
    for s_, (ax, ay, az) in enumerate(((.8, .5, .3), (-.4, .9, .2), (.3, -.2, .93), (.9, -.3, -.4))):
        t = des @ np.array([ax, ay, az], F)
        w = des @ np.array([-ay, ax, .35], F)
        r = ruido(np.stack([t * 900, w * 14, np.full(N, s_ * 9.1, F)], 1), 1, 31 + s_)
        ara = np.maximum(ara, sst(.80, .93, r) * sst(.1, .6, ruido(des, 22, 40 + s_)))
    ara *= rig
    # polvo: en los huecos, en lo que mira arriba de las rodilleras y abajo de lo que roza el suelo
    baj = es('rodillera').astype(F) * .75 + es('pernera', 'funda_pistola').astype(F) * .25 + es('mochila', 'descarga', 'botiquin').astype(F) * .12
    abierto = sst(.18, .60, ao)                               # el polvo no llega al fondo de una rendija
    polvo = np.clip((hue * .55 + (1 - ao) * .30 + sst(0, .95, n1) * .45 + sst(.15, .95, n2) * .20 - .22 + baj * (.45 + .4 * n2)), 0, 1) * pol * abierto
    mugre = np.clip((1 - ao) * .85 + sst(.25, .95, -n1) * .45 - .18, 0, 1)
    cav = .55 + .45 * np.clip(ao * 1.08, 0, 1)                # sombra propia de cinchas y puntadas
    tex = os.path.join(tr, 'tex')
    os.makedirs(tex, exist_ok=True)
    A2 = lambda x: x[:, None]

    def guarda(nom, canales, r=None, q=88, detalle=None):
        im = np.zeros((res, res, 3), F)
        im[I] = canales
        im = rellena(im, ok)
        a = (np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)[::-1]      # la fila 0 de Blender es la de abajo
        p = Image.fromarray(a)
        if r and r != res:
            p = p.resize((r, r), Image.LANCZOS if 'normal' not in nom else Image.BOX)
        if detalle:
            p = afina(p, *detalle)
        f = os.path.join(tex, nom + '.webp')
        p.save(f + '.tmp~', 'WEBP', quality=q, method=5)
        os.replace(f + '.tmp~', f)
        print(nom, os.path.getsize(f) // 1024, 'KB', round(time.time() - t0, 1), flush=True)
    for eq in ('A', 'B'):
        if g('--solo') and eq not in g('--solo'):
            continue
        K = COLOR[eq]
        base = np.stack([lin(K[m]) for m in MATS])
        c = base[mid].copy()
        for x, q in PIEZA[eq].items():
            for m, h in q.items():
                c[es(x) & mt(m)] = lin(h)
        # tela de cabeza y pintura del casco: el sol se come el tinte a rodales
        cm = mt('funda', 'gorra', 'pintura') | (es('mochila') & mt('cordura', 'laminado'))
        c[cm] += (lin(SOL[eq]) - c[cm]) * A2(.30 * sst(.0, .75, fbm(pos[cm], 9, 71, 3)))
        tin = np.array([TINTE.get(x, 1.0) for x in noms], F)[co]
        c *= A2(np.where(mt('cordura', 'cincha', 'elastico', 'velcro'), tin, 1))
        # deslavado por zonas, tono del hilo y variación a mediana escala
        tela = ~(rig | mt('lente', 'luz', 'acero'))
        # el brazalete es tela lisa recién teñida: sin manchas de lavado, que a pleno color se leían como suciedad digital
        br = np.where(es('brazalete'), .25, 1.).astype(F)
        c *= A2(1 + br * (np.where(tela, .16, .08) * n1 + .07 * n2) + np.where(tela, .20, .10) * tono)
        c *= A2(cav)
        # tela: los pliegues salientes y los cantos aclaran
        ac = np.clip(sal * .55 + e2 * .5 + roce * .35, 0, 1) * (.6 + .5 * n2) * (tela & ~mt('hilo')) * roc * np.where(mt('parche', 'cordon', 'hilo_claro'), .35, 1.)
        cl = np.minimum(c * 1.55 + .012, lin(K['aclara']))
        c += (cl - c) * A2(np.clip(ac * br, 0, .8))
        # visera y borde de gorra deshilachados
        # rígido: descubre polímero claro / metal
        deb = np.tile(lin(K['debajo']), (N, 1))
        mtl = mt('metal', 'pistola')
        deb[mtl] = np.array([.46, .45, .43], F)
        plz = mt('polimero', 'kydex', 'cargador', 'goma')
        deb[plz] = c[plz] * 2.1 + .02
        k_ = np.clip(np.where(mtl, vivo * 1.1 + ara * .35, np.where(plz, roce * .55 + ara * .35, 0)), 0, 1)
        k_ = np.where(pin, np.maximum(dsc, np.clip(ara * .5, 0, 1)), k_)
        c += (deb - c) * A2(k_)
        c += (np.minimum(c * 1.5 + .02, 1) - c) * A2(halo * .45)
        c += (lin(K['mugre']) - c) * A2(mugre * br * np.where(mt('lente', 'luz'), .1, .38))
        c += (lin(K['polvo']) - c) * A2(polvo * br * .42)
        guarda(f'gear_{eq}_color', srgb(np.clip(c, .012, .9)), q=86, detalle=(4.1, 8.2))
    if '--color' in ar:
        return
    k_ = np.clip(np.where(mt('metal', 'pistola'), vivo * 1.1 + ara * .35, 0), 0, 1)
    metal = np.clip(met + (1 - met) * k_ * (mt('metal', 'pistola')), 0, 1) * (1 - polvo * .5)
    rug = rug + .05 * n2 + .05 * tono - np.where(tela, .05, .10) * np.where(tela, sal, roce) + (.93 - rug) * polvo * .55 - .05 * ara
    rug = np.where(mt('metal', 'pistola'), rug + (.33 - rug) * k_ * .7, rug)
    rug = np.where(pin, rug + (.50 - rug) * dsc, rug)
    grasa = sst(.35, .9, -n1 + n2 * .3) * mt('polimero', 'kydex', 'goma', 'cuero', 'lente') * .12
    rug = np.clip(rug - np.where(mt('lente'), -grasa, grasa), .05, 1)
    occ = np.clip(ao ** .9 * np.clip(ag, 0, 1) ** .85, .10, 1)
    # pasamontañas: por delante va pegado a la cara y la oclusión horneada contra ella dejaba una mancha en forma de barba
    occ = np.where(es('pasamontanas') & (pos[:, 1] < -.05), np.maximum(occ, .60), occ)
    guarda('gear_orm', np.stack([occ, rug, metal], 1), r=res // 2, q=88, detalle=(8.8, 13.2))
    guarda('gear_normal', np.stack([nx * nz, ny * nz, nz], 1) * .5 + .5, q=92)
    print('TEXTURAS OK', round(time.time() - t0, 1))


if __name__ == '__main__':
    main()
