"""El pino que tumbó el temporal en la plaza del barrio (mp_jaen), en tres piezas con el mismo sitio y giro. Lo usa costa_juegos.py (python del sistema, sin Blender).

  mp_pino_cepellon   la torta de raíces levantada de canto: tierra con piedras y trozos de solera, raíces que se afinan y se ramifican, raicillas
  mp_pino_tronco     tronco con corteza en placas, cuello de raíz, rotura a 5,6 m y tocones; es lo que para las balas
  mp_pino_ramaje     la copa aplastada contra el suelo (colocar con noshoot: corta el paso y la vista, no las balas)
  mp_terrones        rodal de tierra, piedras y cascotes; suelto, para repartir alrededor del hoyo

Pivote: pie del cepellón, a ras de suelo. El árbol cae hacia +z; la cara de las raíces mira a −z y baja 30 cm por debajo del suelo (va en su hoyo).
Texturas: la tierra arrancada (../textures/mp_tierra_removida, 2 m, repite; hecha aquí por cálculo, la usa también el hoyo de ja_plaza.py) y los dos atlas de plantas de la costa.
COLOR_0 = tono y oclusión.
"""
import json
import math
import os
import struct

import numpy as np

import costa_pinos as P

u_ = P.unit
pi = math.pi
SALIDA = ''
TEXTURA = lambda: os.path.join(SALIDA, '..', 'textures', 'mp_tierra_removida')        # noqa: E731
ROTO = 5.6


# ------------------------------------------------------------------------------------------------ textura de la tierra
def tierra():
    """Corte de tierra seca del barranco: terrones de varios tamaños, piedra caliza suelta, raicillas y vetas más claras. 1024 px = 2 m, repite en los dos sentidos."""
    from PIL import Image
    n, m = 1024, 2.0
    px = m / n
    X, Y = P._malla_px(n, n)
    wx, wy = P.ruido(n, n, 90, 1, octavas=2) * 7, P.ruido(n, n, 90, 2, octavas=2) * 7
    alt, hue = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    gordo = P.suave(-.5, .9, P.ruido(n, n, 260, 3, octavas=2))
    for k, (c, h, s) in enumerate(((17, .016, 11), (44, .0075, 12), (118, .0030, 13))):
        b_, i, r = P.celdas(X + wx * (1 - .3 * k), Y + wy * (1 - .3 * k), n, n, c, c, s, azar=1.0)
        b_ = b_ * px
        R = m / c * .30
        cup = np.sqrt(np.clip(1 - np.square(1 - np.minimum(1, b_ / R)), 0, 1))      # terrón redondo
        peso = (.25 + .75 * r[i][..., 0]) * ((.35 + .65 * gordo) if k == 0 else 1)
        alt += h * cup * peso
        hue += (r[i][..., 1] - .5) * (.8, .5, .35)[k]
    alt += .0012 * P.ruido(n, n, 7, 21, octavas=2) + .004 * P.ruido(n, n, 200, 22)
    hondo = P.borroso(alt, 12) - alt                                       # positivo en las grietas
    c = P.mezcla((.285, .190, .108), (.420, .312, .196), P.suave(-1.1, 1.3, hue * 1.5 + .55 * P.ruido(n, n, 150, 23, octavas=3)))
    c = P.mezcla(c, (.300, .165, .088), P.suave(.5, 1.7, P.ruido(n, n, 330, 24)) * .55)                    # rodales rojizos
    c = P.mezcla(c, (.105, .066, .038), P.suave(.0005, .0065, hondo) * .80)
    c = c * (1 + .10 * P.ruido(n, n, 4, 25))[..., None]
    rug = np.full((n, n), .94, np.float32)
    rng = np.random.default_rng(31)

    def sello(x, y, r, pinta):
        k = int(r + 3)
        i, j = np.meshgrid(np.arange(-k, k + 1), np.arange(-k, k + 1))
        pinta(i - (x % 1), j - (y % 1), (int(y) + j) % n, (int(x) + i) % n)
    # raicillas arrancadas: hilos pálidos y oscuros
    for _ in range(210):
        x, y, a, l_, w = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(0, 2 * pi), rng.uniform(40, 230), rng.choice((1.0, 1.0, 1.5, 2.4))
        t, k = np.array(((.40, .285, .17), (.17, .10, .06), (.28, .17, .10))[rng.integers(3)], np.float32), rng.normal(0, .02)
        for s in range(int(l_)):
            k = k * .97 + rng.normal(0, .006)
            a += k
            x, y = x + math.cos(a), y + math.sin(a)
            ww = w * (1 - .7 * s / l_)
            for o in range(-2, 3):
                xx, yy = int(x - math.sin(a) * o) % n, int(y + math.cos(a) * o) % n
                f = max(0.0, 1 - max(0.0, abs(o) - ww * .5))
                if f > 0:
                    c[yy, xx] = c[yy, xx] * (1 - f * .85) + t * f * .85 * (1 - .35 * (o > 0))
                    alt[yy, xx] += .0016 * f * ww * (1 if o == 0 else .4)
    # piedras: cantos de caliza, del tamaño de una lenteja a un puño pequeño
    for r in sorted(rng.choice((2.2, 3, 4.5, 7, 11, 16, 22), 620, p=(.34, .26, .18, .12, .06, .03, .01)), reverse=True):
        x, y, a, e = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(0, pi), rng.uniform(.58, .95)
        ph, am = rng.uniform(0, 2 * pi, 3), rng.uniform(.02, .10, 3)
        t = np.array(((.52, .47, .39), (.44, .38, .30), (.60, .55, .46), (.40, .27, .19), (.34, .33, .30))[rng.integers(5)], np.float32) * rng.uniform(.8, 1.08)

        def pinta(i, j, jj, ii, r=r, a=a, e=e, ph=ph, am=am, t=t):
            u, v = i * math.cos(a) + j * math.sin(a), (-i * math.sin(a) + j * math.cos(a)) / e
            th = np.arctan2(v, u)
            d = np.hypot(u, v) / (r * (1 + am[0] * np.sin(2 * th + ph[0]) + am[1] * np.sin(3 * th + ph[1]) + am[2] * np.sin(5 * th + ph[2])))
            f = np.clip((1 - d) * r * .9 + .5, 0, 1)
            cu = np.sqrt(np.clip(1 - d * d, 0, 1))
            halo = np.clip(1 - (d - 1) * r / 2.5, 0, 1) * (d > 1)          # hueco entre la piedra y la tierra
            c[jj, ii] *= (1 - .45 * halo)[..., None]
            c[jj, ii] = c[jj, ii] * (1 - f)[..., None] + (t * (1 + .06 * np.sin(u * .9 + ph[1]) * np.sin(v * 1.3))[..., None] * (.62 + .38 * cu)[..., None]) * f[..., None]
            alt[jj, ii] = alt[jj, ii] * (1 - f) + (P.borroso(alt, 1)[jj, ii] * 0 + .010 + r * px * .55 * cu) * f - .002 * halo
            rug[jj, ii] = rug[jj, ii] * (1 - f) + .80 * f
        if r > 6:
            sello(x, y, r * 1.25, pinta)
        else:
            k = int(r * 1.3 + 2)
            i, j = np.meshgrid(np.arange(-k, k + 1), np.arange(-k, k + 1))
            d = np.hypot(i * math.cos(a) + j * math.sin(a), (-i * math.sin(a) + j * math.cos(a)) / e) / r
            f, cu = np.clip((1 - d) * r * .9 + .5, 0, 1), np.sqrt(np.clip(1 - d * d, 0, 1))
            jj, ii = (int(y) + j) % n, (int(x) + i) % n
            c[jj, ii] = c[jj, ii] * (1 - f)[..., None] + (t * (.6 + .4 * cu)[..., None]) * f[..., None]
            alt[jj, ii] += r * px * .6 * cu * f
    N, oc = P.relieve(alt, px, tope=1.25)
    c = np.clip(c, .004, .9) * (.42 + .58 * oc)[..., None]
    srgb = np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-8) ** (1 / 2.4) - .055)
    for k, im, q in (('albedo', srgb, 80), ('normal', N * .5 + .5, 76), ('orm', np.stack([oc, rug, np.zeros_like(oc)], -1), 76)):
        os.makedirs(TEXTURA(), exist_ok=True)
        f = os.path.join(TEXTURA(), k + '.webp')
        Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)).save(f + '.tmp~', 'WEBP', quality=q, method=6)
        os.replace(f + '.tmp~', f)
        print('mp_tierra_removida', os.path.basename(f), os.path.getsize(f) // 1024, 'KB; media', np.round(c.mean((0, 1)), 3) if k == 'albedo' else '')


# ------------------------------------------------------------------------------------------------ GLB con varios materiales y COLOR_0
MATS = {'tierra': ('mp_tierra_removida', '../textures/mp_tierra_removida/{}.webp', ('albedo', 'normal', 'orm')), 'madera': ('mp_costa_corteza', 'mp_costa_corteza_{}.webp', ('color', 'normal', 'orm'))}


class Glb:
    def __init__(s, pid, generador='costa_temporal.py', **extras):
        s.b, s.pid = bytearray(), pid
        s.j = dict(asset=dict(version='2.0', generator=generador), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(name=pid, children=[], extras=dict(prop=pid, pivot='origin', **extras))], meshes=[], accessors=[], bufferViews=[],
                   materials=[], textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'])
        s.mat = {}

    def material(s, m):
        if m not in s.mat:
            t, (nombre, uri, mapas) = [], MATS[m]
            for k in mapas:
                s.j['images'].append(dict(uri=uri.format(k), mimeType='image/webp', name=f'{nombre}_{k}'))
                s.j['textures'].append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(s.j['images']) - 1))))
                t.append(dict(index=len(s.j['textures']) - 1))
            s.j['materials'].append(dict(name=f'{nombre}_tinte', pbrMetallicRoughness=dict(baseColorTexture=t[0], metallicRoughnessTexture=t[2], metallicFactor=0.0, roughnessFactor=1.0), normalTexture=t[1], occlusionTexture=t[2], extras=dict(tinte=True)))
            s.mat[m] = len(s.j['materials']) - 1
        return s.mat[m]

    def acc(s, a, tipo, comp, norm=False, destino=34962, minmax=False):
        while len(s.b) % 4:
            s.b.append(0)
        a = np.ascontiguousarray(a)
        v = dict(buffer=0, byteOffset=len(s.b), byteLength=a.nbytes, target=destino)
        if destino == 34962:
            v['byteStride'] = a.strides[0]
        s.b += a.tobytes()
        s.j['bufferViews'].append(v)
        d = dict(bufferView=len(s.j['bufferViews']) - 1, componentType=comp, count=len(a), type=tipo, **({'normalized': True} if norm else {}))
        if minmax:
            d['min'], d['max'] = a.min(0).astype(float).tolist(), a.max(0).astype(float).tolist()
        s.j['accessors'].append(d)
        return len(s.j['accessors']) - 1

    def malla(s, nombre, partes, **extras):
        """partes: [(material o None, P, N, UV, color, I)]; las del mismo material se juntan."""
        junta = {}
        for q in partes:
            junta.setdefault(q[0], []).append(q)
        pr, nt = [], 0
        for m, qs in junta.items():
            o = np.cumsum([0] + [len(q[1]) for q in qs])
            V, I = np.concatenate([q[1] for q in qs]).astype(np.float32), np.concatenate([np.asarray(q[5]).reshape(-1, 3) + a for q, a in zip(qs, o)])
            at = dict(POSITION=s.acc(V, 'VEC3', 5126, minmax=True))
            if m:
                n, k = np.zeros((len(V), 4), np.int8), np.full((len(V), 4), 255, np.uint8)
                n[:, :3] = np.rint(u_(np.concatenate([q[2] for q in qs])) * 127)
                k[:, :3] = np.rint(np.clip(np.concatenate([q[4] for q in qs]), 0, 1) * 255)
                at.update(NORMAL=s.acc(n, 'VEC3', 5120, True), TEXCOORD_0=s.acc(np.concatenate([q[3] for q in qs]).astype(np.float32), 'VEC2', 5126), COLOR_0=s.acc(k, 'VEC4', 5121, True))
            g = len(V) > 65535
            pr.append(dict(attributes=at, indices=s.acc(I.astype(np.uint32 if g else np.uint16).reshape(-1, 1), 'SCALAR', 5125 if g else 5123, destino=34963), **({'material': s.material(m)} if m else {})))
            nt += len(I)
        s.j['meshes'].append(dict(name=f'{s.pid}_{nombre}', primitives=pr))
        s.j['nodes'].append(dict(name=nombre if nombre == 'COL' else f'{s.pid}_{nombre}', mesh=len(s.j['meshes']) - 1, **({'extras': extras} if extras else {})))
        s.j['nodes'][0]['children'].append(len(s.j['nodes']) - 1)
        return nt

    def guarda(s):
        while len(s.b) % 4:
            s.b.append(0)
        s.j['buffers'] = [dict(byteLength=len(s.b))]
        t = json.dumps(s.j, separators=(',', ':')).encode()
        t += b' ' * (-len(t) % 4)
        f = os.path.join(SALIDA, s.pid + '.glb')
        with open(f + '.tmp~', 'wb') as h:
            h.write(struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(s.b)) + struct.pack('<I4s', len(t), b'JSON') + t + struct.pack('<I4s', len(s.b), b'BIN\0') + s.b)
        os.replace(f + '.tmp~', f)
        return os.path.getsize(f)


# ------------------------------------------------------------------------------------------------ utilidades
def _azar3(i, j, k, s):
    h = (i * 374761393 + j * 668265263 + k * 1274126177 + s * 144269504) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF * 2 - 1


def ruido3(X, paso, semilla=0, octavas=1):
    """Ruido de valor en 3D, de −1 a 1."""
    X = np.asarray(X, float)
    out, w, tot = np.zeros(X.shape[:-1]), 1.0, 0.0
    for o in range(octavas):
        q = X / (paso / 2 ** o) + 100.0
        i = np.floor(q).astype(np.int64)
        f = q - i
        f = f * f * (3 - 2 * f)
        v = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    v = v + _azar3(i[..., 0] + a, i[..., 1] + b, i[..., 2] + c, semilla + o * 17) * (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
        out, tot, w = out + w * v, tot + w, w * .5
    return out / tot


def normales(V, I):
    n = np.zeros_like(V)
    f = np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]])
    for k in range(3):
        np.add.at(n, I[:, k], f)
    return u_(n)


def quieto(p, r_):
    return 0 * p, np.broadcast_to((.5, 1.0), (len(p), 2))


def tubo(pts, r, col, lados, tinte, **kw):
    """Tubo de corteza como parte de la malla. tinte: color o función (P (n, 3)) → color por vértice."""
    q = P.tubo(pts, r, col, lados, quieto, **kw)
    C = tinte(q['P']) if callable(tinte) else np.broadcast_to(np.asarray(tinte, float), q['P'].shape)
    return ('madera', q['P'], q['N'], q['T'], C, q['I'])


def bola(c, r, rng, n, tinte, mat='madera', uv=None, rugoso=.16, giro=None):
    """Piedra o terrón: esfera de anillos, abollada y con caras. n = lados."""
    m = max(3, n // 2 + 1)
    th, ph = np.meshgrid(np.linspace(0, pi, m), np.arange(n + 1) * 2 * pi / n)
    D = np.stack([np.sin(th) * np.cos(ph), np.cos(th), np.sin(th) * np.sin(ph)], -1)
    s = int(rng.integers(1 << 20))
    k = 1 + rugoso * ruido3(D * 1.0, .8, s) + rugoso * .5 * ruido3(D, .35, s + 3)
    for _ in range(4):                                             # planos de rotura
        a = u_(rng.normal(0, 1, 3))
        k = np.minimum(k, rng.uniform(.72, .95) / np.maximum(D @ a, 1e-3))
    G = np.linalg.qr(rng.normal(0, 1, (3, 3)))[0] if giro is None else giro
    V = (D * k[..., None] * np.asarray(r)) @ G.T + c
    i = np.arange(V.shape[0] * m).reshape(V.shape[0], m)
    I = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)])
    V = V.reshape(-1, 3)
    I = I[np.linalg.norm(np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]]), axis=1) > 1e-9]
    f = np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]])
    mal = (f * (V[I].mean(1) - c)).sum(1) < 0
    I[mal] = I[mal][:, ::-1]
    N = normales(V, I)
    N = u_(N + u_(V - c) * .5)
    a = np.linalg.norm(np.asarray(r)) * 1.2
    if mat == 'tierra':
        T = np.stack([ph.ravel() / (2 * pi) * a * 3 / 2.0 + rng.random(), th.ravel() / pi * a * 1.6 / 2.0 + rng.random()], -1)
    else:                                                          # parte lisa de la columna del chopo: gris claro con manchas, sirve de caliza
        u0, v0 = rng.uniform(0, .6), rng.uniform(.02, .30)
        T = np.stack([(1024 + 512 * (u0 + .38 * (.5 + .5 * np.cos(ph.ravel()) * np.sin(th.ravel())))) / 2048, v0 + np.minimum(.16, a * .5) * th.ravel() / pi], -1)
    C = np.broadcast_to(np.asarray(tinte, float), V.shape) * (.78 + .22 * np.clip((V[:, 1:2] - c[1]) / max(1e-3, max(r)) + .4, 0, 1))
    return (mat, V, N, T, C, I)


def losa(contorno, grueso, O, U, W, tinte, rng):
    """Trozo de solera de hormigón: contorno (u, w), de canto partido. O, U, W: sitio y ejes; la cara buena mira a U × W."""
    q = np.asarray(contorno, float)
    n = len(q)
    M = np.cross(U, W)
    a, b = q + rng.uniform(-.008, .008, q.shape), q * rng.uniform(.90, 1.04, (n, 1))
    A, B_ = O + a[:, :1] * U + a[:, 1:] * W, O + b[:, :1] * U + b[:, 1:] * W - M * grueso
    V, N, T, C, I = [], [], [], [], []
    uv = lambda p: np.stack([(1024 + 512 * (.5 + np.clip(p[:, 0], -.6, .6) * .7)) / 2048, .22 + np.clip(p[:, 1], -.6, .6) * .30], -1)      # noqa: E731
    o = 0
    for X, p, s in ((A, a, 1), (B_, b, -1)):
        V += [X, X.mean(0)[None]]
        N += [np.broadcast_to(M * s, (n + 1, 3))]
        T += [uv(p), uv(p.mean(0)[None])]
        C += [np.broadcast_to(np.asarray(tinte) * (1 if s > 0 else .72), (n + 1, 3))]
        t = [(o + i, o + (i + 1) % n, o + n) for i in range(n)]
        I += t if s > 0 else [v[::-1] for v in t]
        o += n + 1
    for i in range(n):
        k = (i + 1) % n
        f = np.array([A[i], A[k], B_[k], B_[i]])
        m = u_(np.cross(f[1] - f[0], f[3] - f[0]))
        if (m * (f.mean(0) - O)).sum() < 0:
            m, orden = -m, [(0, 2, 1), (0, 3, 2)]
        else:
            orden = [(0, 1, 2), (0, 2, 3)]
        V.append(f)
        N.append(np.broadcast_to(m, (4, 3)))
        l_ = np.linalg.norm(f[1] - f[0])
        T.append(np.array([((1040 + 440 * u) / 2048, .05 + v) for u, v in ((0, 0), (min(1, l_), 0), (min(1, l_), grueso * .5), (0, grueso * .5))]))
        C.append(np.broadcast_to(np.asarray(tinte) * .80, (4, 3)))
        I += [tuple(o + v for v in t) for t in orden]
        o += 4
    V, I, N = np.concatenate(V), np.array(I), np.concatenate(N)
    f = np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]])
    mal = (f * N[I[:, 0]]).sum(1) < 0
    I[mal] = I[mal][:, ::-1]
    return ('madera', V, N, np.concatenate(T), np.concatenate(C), I)


# ------------------------------------------------------------------------------------------------ cepellón
ZC = .70                                                            # altura del centro
RAIZ = np.array((.62, .44, .33))                                    # tinte de la raíz: pardo rojizo


class Torta:
    """Forma de la torta: cara(a, q, lado) → punto; lado −1 la de las raíces, +1 la que era el suelo."""

    def __init__(s):
        r = np.random.default_rng(907)
        s.ph, s.raices = r.uniform(0, 2 * pi, 12), []

    def radio(s, a):
        k = 1 + .085 * np.sin(2 * a + s.ph[0]) + .075 * np.sin(3 * a + s.ph[1]) + .055 * np.sin(5 * a + s.ph[2]) + .045 * np.sin(8 * a + s.ph[3]) + .03 * np.sin(13 * a + s.ph[4])
        sube = np.sin(a) > 0
        return 1.46 * np.cos(a) * k, np.where(sube, 1.38 * np.sin(a) * k, 1.02 * np.sin(a) * (1 + .03 * np.sin(5 * a)))

    def base(s, a, q, lado):
        x, y = s.radio(a)
        if lado < 0:
            z = -.20 - .46 * (1 - np.clip(q, 0, 1) ** 2.1)
        else:
            z = .06 + .05 * (1 - q) + .22 * np.exp(-((q * 1.45 / .42) ** 2))
        return np.stack([x * q, ZC + y * q, z + .05 * np.sin(a * 2 + s.ph[7]) * q], -1)


def _raiz(rng, p, d, largo, r0, r1, n, torcido=.20, cae=.05, hondo=-.26):
    """Línea de una raíz: curva que va torciendo, cada vez más fina."""
    Q, w = [np.asarray(p, float)], rng.normal(0, 1, 3) * torcido
    d = u_(np.asarray(d, float))
    for i in range(n):
        w = w * .72 + rng.normal(0, 1, 3) * torcido * .55
        d = u_(d + w * (1.2 / n ** .5) + (0, -cae * (i + 1) / n, 0))
        q = Q[-1] + d * largo / n
        q[1] = max(q[1], hondo)
        Q.append(q)
    return np.array(Q), r1 + (r0 - r1) * (1 - np.linspace(0, 1, n + 1)) ** .85


def cepellon(pid):
    T = Torta()
    rng = np.random.default_rng(411)
    # --- raíces gordas: salen del cuello, corren pegadas a la cara y asoman por el borde
    gordas = []
    A0 = np.linspace(-.42, pi + .42, 13) + rng.uniform(-.10, .10, 13)
    for i, a in enumerate(A0):
        L, r0 = [], rng.uniform(.058, .098) * (1.12 if i % 3 == 0 else .9)
        k1, k2 = rng.normal(0, .22), rng.uniform(0, 6)
        for q in np.linspace(.10, .97, 9):
            L.append(T.base(np.array(a + k1 * (q - .1) + .10 * np.sin(q * 6 + k2)), np.array(q), -1) + (0, 0, -.015 - .035 * np.sin(q * 5 + k2) ** 2))
        L = np.array(L)
        d = u_(L[-1] - L[-3]) + (0, 0, rng.uniform(-.55, .25))
        fuera = rng.uniform(.28, .95) * (.6 if abs(math.cos(a)) > .85 else 1)
        C, _ = _raiz(rng, L[-1], d, fuera, 1, 1, 6, .22, .10 + .25 * max(0, math.cos(a) ** 2))
        C = np.concatenate([L, C[1:]])
        s_ = np.linspace(0, 1, len(C))
        rota = rng.random() < .45                                   # partida en seco: punta gorda y astillada
        gordas.append((C, np.maximum(r0 * (1 - s_ * (.70 if rota else .93)) ** .9, .006), rota))
    for a, k in ((.5, .44), (2.2, .36), (3.9, .40), (5.3, .30)):    # raíces de anclaje: salen del centro hacia abajo (aquí, hacia −z), casi todas partidas
        C, _ = _raiz(rng, (.05 * math.cos(a), ZC + .05 * math.sin(a), -.50), (.55 * math.cos(a), .55 * math.sin(a), -1), k, 1, 1, 8, .16, .12)
        gordas.append((C, .078 * (1 - np.linspace(0, 1, 9) * .55), True))
    eje = [g[0] for g in gordas]

    def realce(V):
        """La tierra queda agarrada alrededor de las raíces."""
        out = np.zeros(len(V))
        for C in eje:
            d = np.full(len(V), 9.0)
            for p, q in zip(C, C[1:]):
                e = q - p
                t = np.clip((V - p) @ e / max(e @ e, 1e-9), 0, 1)
                d = np.minimum(d, np.linalg.norm(V - p - t[:, None] * e, axis=1))
            out = np.maximum(out, np.exp(-(d / .13) ** 2))
        return out

    def masa(nu, nf, nb, fina):
        """Malla cerrada de la torta. nu: vueltas; nf, nb: filas de delante y de detrás."""
        a = np.linspace(0, 2 * pi, nu + 1)
        filas = [T.base(a, np.full(nu + 1, q), -1) for q in np.linspace(0, 1, nf) ** .8]
        b0, b1 = T.base(a, np.full(nu + 1, 1.0), -1), T.base(a, np.full(nu + 1, 1.0), 1)
        rumbo = np.stack([np.cos(a), np.sin(a), 0 * a], -1)
        for t in (.25, .55, .82):
            filas.append(b0 * (1 - t) + b1 * t + rumbo * .07 * math.sin(pi * t))
        filas += [T.base(a, np.full(nu + 1, q), 1) for q in np.linspace(1, 0, nb) ** .8]
        V = np.stack(filas)
        m = len(filas)
        # hacia fuera: −z delante, +z detrás, radial en el canto
        s_ = np.concatenate([np.linspace(0, 1, nf) ** 3 * .9, np.ones(3), np.linspace(1, 0, nb) ** 3 * .9])
        lado = np.concatenate([-np.ones(nf), (-.5, 0, .5), np.ones(nb)])
        D = u_(rumbo[None] * s_[:, None, None] + np.array((0, 0, 1.0)) * (lado * np.sqrt(1 - np.minimum(s_, .999) ** 2))[:, None, None])
        X = V.reshape(-1, 3)
        r = realce(X).reshape(m, nu + 1)
        delante = np.clip(-lado, 0, 1)[:, None] + .45 * (np.abs(lado) < 1)[:, None]
        bulto = ruido3(V, .46, 5, 2)
        hueco = P.suave(.02, .62, ruido3(V + 9, .34, 8, 2))                # donde la tierra se ha caído entre raíces
        d = .085 * bulto * (.45 + .55 * delante) - .17 * hueco * (1 - r) * delante + .05 * r * delante
        if fina:
            cel = ruido3(V, .105, 21, 2)
            d = d + .034 * np.abs(cel) ** .8 * np.sign(cel) * (.5 + .5 * delante) + .011 * ruido3(V, .036, 33)
        V = V + D * d[..., None]
        V[:, -1] = V[:, 0]
        X = V.reshape(-1, 3)
        i = np.arange(m * (nu + 1)).reshape(m, nu + 1)
        I = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
        ar = np.cross(X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]])
        I, ar = I[np.linalg.norm(ar, axis=1) > 1e-10], ar[np.linalg.norm(ar, axis=1) > 1e-10]
        if (ar * D.reshape(-1, 3)[I[:, 0]]).sum() < 0:
            I = I[:, ::-1]
        N = normales(X, I).reshape(m, nu + 1, 3)
        N[:, 0] = N[:, -1] = u_(N[:, 0] + N[:, -1])
        for fila in (0, -1):
            N[fila] = u_(N[fila].mean(0))
        # tono: fresca y oscura en los huecos, seca y pálida en lo que sobresale; por detrás, la costra de arriba con arena
        conc = np.clip(.5 - d / .16, 0, 1)
        seco = np.clip(.55 - conc * .9 + .35 * ruido3(V, .7, 41, 2) + .25 * np.clip(N[..., 1], 0, 1), 0, 1)
        C = np.array((.50, .46, .44)) * (1 - seco[..., None]) + np.array((.98, .94, .90)) * seco[..., None]
        rojo = P.suave(.1, .8, ruido3(V, .55, 47, 2))[..., None] * .5
        C = C * (1 - rojo) + C * np.array((1.0, .84, .72)) * rojo
        ao = (1 - .52 * conc ** 1.3) * np.clip(.50 + .55 * (V[..., 1] + .28) / .55, .42, 1)       # se oscurece dentro del hoyo
        C = C * ao[..., None]
        # proyección plana de cada cara; en el canto manda el ángulo
        k_ = P.suave(.55, .95, np.abs(D[..., 2]) * 0 + s_[:, None])
        TT = np.stack([V[..., 0] + .31 * V[..., 2] + (lado[:, None] > 0) * .77, -V[..., 1] + .45 * V[..., 2] * (1 - k_) + V[..., 2] * k_], -1) / 2.0
        return ('tierra', X, N.reshape(-1, 3), TT.reshape(-1, 2), C.reshape(-1, 3), I), D

    def madera(C, rr, lad, tono, **kw):
        s_ = int(rng.integers(1 << 16))

        def tinte(V):
            t = RAIZ * tono
            polvo = P.suave(-.1, .6, ruido3(V, .16, s_, 2))[:, None]        # con tierra pegada a rodales
            ao = np.clip(.45 + .8 * (-.18 - V[:, 2]) / .5, .5, 1)[:, None] * np.clip(.55 + .5 * (V[:, 1] + .25) / .5, .45, 1)[:, None]
            return (t * (1 - polvo * .6) + np.array((.80, .62, .44)) * polvo * .6) * np.where(V[:, 2:3] > -.25, 1.0, ao)
        return tubo(C, rr, 'ramita_pino', lad, tinte, v0=rng.random(), **kw)

    def punta(C, rr, n=5):
        """Rotura: madera clara con astillas."""
        d, o, r = u_(C[-1] - C[-2]), C[-1], rr[-1]
        a = u_(np.cross(d, (.3, .2, .93)))
        b_ = np.cross(d, a)
        out = []
        for i in range(n):
            g = 2 * pi * i / n + rng.uniform(-.3, .3)
            e = (a * math.cos(g) + b_ * math.sin(g)) * r
            out.append(tubo([o - d * r + e * .35, o + e * .55 + d * r * rng.uniform(.4, 1.1), o + e * rng.uniform(.3, .9) + d * r * rng.uniform(1.4, 4.5)], [r * .62, r * .42, .001], 'ramita_clara', 4, np.array((.95, .74, .50)) * rng.uniform(.8, 1)))
        return out

    hijas, nietas, pelos = [], [], []
    for C, rr, rota in gordas:
        n = len(C)
        for k in range(int(rng.integers(5, 8)) if n > 9 else 4):
            i = int(rng.integers(2, n - 2))
            t = u_(C[i + 1] - C[i])
            d = u_(t * rng.uniform(.25, .9) + np.array((0, 0, -1)) * rng.uniform(.15, 1.0) * (1 if i < 9 else .4) + rng.normal(0, .55, 3))
            if d[2] > .1 and i < 9:
                d[2] = -d[2]
            r0 = rr[i] * rng.uniform(.34, .60)
            H = _raiz(rng, C[i], d, rng.uniform(.30, .85) * (r0 / .03) ** .4, r0, max(.0022, r0 * .10), 6, .30, .26)
            hijas.append((*H, rng.random() < .25))
    for C, rr, _ in hijas:
        for k in range(int(rng.integers(2, 4))):
            i = int(rng.integers(1, len(C) - 1))
            d = u_(u_(C[i + 1] - C[i]) * rng.uniform(.3, 1) + rng.normal(0, .62, 3) + (0, -.15, 0))
            nietas.append(_raiz(rng, C[i], d, rng.uniform(.14, .46), rr[i] * rng.uniform(.38, .62), .0014, 4, .36, .45))
    fuentes = [(c[i], u_(c[i] - c[i - 1])) for c in [h[0] for h in hijas] + [h[0] for h in nietas] for i in range(1, len(c))]
    for k in rng.choice(len(fuentes), 330, replace=True):           # raicillas: cuelgan
        o, d = fuentes[k]
        pelos.append(_raiz(rng, o, d * .6 + rng.normal(0, .6, 3), rng.uniform(.07, .30), .0021, .0008, 3, .5, 1.0))
    for _ in range(150):                                            # y las que salen de la propia tierra
        a, q = rng.uniform(-.3, pi + .3), rng.uniform(.15, 1.0)
        pelos.append(_raiz(rng, T.base(np.array(a), np.array(q), -1) + (0, 0, .03), (rng.normal(0, .4), rng.normal(-.1, .4), -1), rng.uniform(.10, .30), .0026, .0008, 3, .5, 1.0))

    def piedras(tope, n):
        out = []
        r_ = np.random.default_rng(66)
        for i in range(tope):
            lado = -1 if r_.random() < .78 else 1
            a, q = r_.uniform(-.5, pi + .5), math.sqrt(r_.uniform(.03, 1.0))
            o = T.base(np.array(a), np.array(q), lado)
            t = float(r_.choice((.022, .032, .045, .065, .095), p=(.30, .28, .22, .14, .06)))
            o = o + (0, 0, lado * (.045 * ruido3(o[None], .46, 5, 2)[0] - t * .05))
            col = np.array(((.78, .70, .58), (.62, .54, .44), (.88, .82, .70), (.56, .40, .29)))[r_.integers(4)]
            out.append(bola(o, t * r_.uniform(.7, 1.2, 3), r_, n, col * r_.uniform(.75, 1)))
        return out

    def soleras(cuantas):
        """Trozos de la solera de hormigón de debajo de la goma, cogidos entre las raíces."""
        out, r_ = [], np.random.default_rng(88)
        for a, q, lado, t, g in ((1.05, .93, 1, .24, .3), (2.25, .90, 1, .29, 1.2), (.30, .88, 1, .20, 2.0), (2.75, .96, -1, .19, .6), (.72, .97, -1, .22, 2.6), (1.62, 1.0, 1, .17, 1.9), (1.90, .55, -1, .15, .4))[:cuantas]:
            o = T.base(np.array(a), np.array(q), lado) + (0, 0, lado * .05)
            m = u_(np.array((math.cos(a) * r_.uniform(.1, .5), math.sin(a) * r_.uniform(.1, .6), lado)))
            U = u_(np.cross((0, 1, 0), m) + r_.normal(0, .12, 3))
            W = np.cross(m, U)
            c, s_ = math.cos(g), math.sin(g)
            U, W = U * c + W * s_, W * c - U * s_
            k = np.sort(r_.uniform(0, 2 * pi, 7))
            con = np.stack([np.cos(k), np.sin(k)], -1) * (t * r_.uniform(.72, 1.15, 7))[:, None]
            out.append(losa(con, .075, o, U, W, np.array((.86, .82, .74)) * r_.uniform(.8, 1), r_))
        return out

    g = Glb(pid, category='prop', surface='dirt', lod_dist=13, lod2_dist=34)
    corta = lambda C, r, k: (C[::k] if (len(C) - 1) % k == 0 else np.concatenate([C[::k], C[-1:]]), r[::k] if (len(r) - 1) % k == 0 else np.concatenate([r[::k], r[-1:]]))  # noqa: E731
    nudo = lambda n: bola(np.array((0, ZC, -.55)), np.array((.19, .17, .15)), np.random.default_rng(4), n, RAIZ * .8, 'madera', rugoso=.20)     # noqa: E731
    l0 = [masa(150, 30, 17, True)[0], nudo(14)]
    l0 += [madera(C, r, 10, 1.0, tapa=rota) for C, r, rota in gordas] + [q for C, r, rota in gordas if rota for q in punta(C, r)]
    l0 += [madera(C, r, 6, 1.05) for C, r, _ in hijas] + [q for C, r, rota in hijas if rota and r[-1] > .002 for q in punta(C[:5], r[:5], 3)]
    l0 += [madera(C, r, 4, 1.12) for C, r in nietas] + [madera(C, r, 3, 1.35) for C, r in pelos]
    l0 += piedras(95, 8) + soleras(7)
    l1 = [masa(72, 14, 9, True)[0], nudo(8)] + [madera(*corta(C, r, 2), 6, 1.0) for C, r, _ in gordas] + [madera(*corta(C, r, 2), 4, 1.05) for C, r, _ in hijas] + [madera(*corta(C, r, 4), 3, 1.12) for C, r in nietas[::2]] + piedras(40, 6) + soleras(7)
    l2 = [masa(30, 7, 5, False)[0]] + [madera(*corta(C, r, 7), 4, 1.0) for C, r, _ in gordas] + [madera(*corta(C, r, 3), 3, 1.05) for C, r, _ in hijas[::3]] + soleras(3)
    nt = [g.malla(f'LOD{i}', v) for i, v in enumerate((l0, l1, l2))]
    # colisión: la torta en 12 lados, sin las raíces que asoman
    a = np.arange(12) * 2 * pi / 12
    F, D = T.base(a, np.full(12, .97), -1), T.base(a, np.full(12, .97), 1)
    c0, c1 = np.array((0, ZC, -.58)), np.array((0, ZC, .22))
    V = np.concatenate([F + (0, 0, -.02), T.base(a, np.full(12, .55), -1), D, [c0, c1]])
    I = []
    nF, nM, nD, iC0, iC1 = 0, 12, 24, 36, 37
    for i in range(12):
        k = (i + 1) % 12
        I += [(iC0, nM + i, nM + k), (nM + i, nF + i, nF + k), (nM + i, nF + k, nM + k), (nF + i, nD + i, nD + k), (nF + i, nD + k, nF + k), (iC1, nD + k, nD + i)]
    I = np.array(I)
    ce = V.mean(0)
    f = np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]])
    mal = (f * (V[I].mean(1) - ce)).sum(1) < 0
    I[mal] = I[mal][:, ::-1]
    g.malla('COL', [(None, V, None, None, None, I)], collider=True)
    kb = g.guarda()
    Q = np.concatenate([q[1] for q in l0])
    print(f'{pid}: {nt} triángulos; x {Q[:, 0].min():.2f}…{Q[:, 0].max():.2f}, y {Q[:, 1].min():.2f}…{Q[:, 1].max():.2f}, z {Q[:, 2].min():.2f}…{Q[:, 2].max():.2f}; {kb // 1024} KB')
    return dict(id=pid, file=pid + '.glb', node=pid, size=[round(float(v), 3) for v in np.ptp(Q, axis=0)], tris=nt[0], sizeKB=round(kb / 1024), surface='dirt', category='prop', collider='mesh', colliderNode='COL', lod1=pid + '_LOD1',
                lod1Tris=nt[1], lod2Tris=nt[2], materials=[m['name'] for m in g.j['materials']], pivot='origin',
                notes='Cepellón del pino caído: tierra con piedras y trozos de solera, raíces ramificadas y raicillas. El tronco sale hacia +z a 0,62 m; la cara de las raíces mira a −z y baja 0,3 m (va en su hoyo). La goma rota la pone ja_plaza.')


# ------------------------------------------------------------------------------------------------ tronco
def eje_pino():
    a = P.bezier([(0, .62, -.05), (.02, .60, 1.5), (-.04, .50, 3.6), (-.02, .40, ROTO)], 24)
    b = P.bezier([(.10, .46, ROTO + .05), (-.05, .40, 7.2), (-.45, .55, 9.2), (-1.0, .95, 11.4), (-1.3, 1.25, 12.6)], 24)
    return a, b


_PINO = {}
# hueco de la copa en el trazado: a +x va la tapia del callejón
HUECO = np.array([(-4.9, 8.9), (-4.4, 14.9), (-1.4, 15.3), (1.1, 14.5), (1.4, 9.6), (-1.6, 8.5)])


def _borde(poli, x, z):
    p, m = np.array((x, z)), 9e9
    for i in range(len(poli)):
        a, b = poli[i], poli[(i + 1) % len(poli)]
        t = np.clip(np.dot(p - a, b - a) / np.dot(b - a, b - a), 0, 1)
        m = min(m, np.linalg.norm(p - a - t * (b - a)))
    d, j = False, len(poli) - 1
    for i in range(len(poli)):
        (x0, z0), (x1, z1) = poli[i], poli[j]
        if (z0 > z) != (z1 > z) and x < (x1 - x0) * (z - z0) / (z1 - z0) + x0:
            d = not d
        j = i
    return m if d else -m


def armazon():
    """Esqueleto del árbol tumbado: tronco en dos trozos, ramas madre y ramas finas hacia unas masas de copa apoyadas en el suelo."""
    if _PINO:
        return _PINO
    rng = np.random.default_rng(47)
    a, b = eje_pino()
    E = P.Esq()
    t1 = E.cadena(P.tuerce(a, rng, .03, 1.2))
    t2 = E.cadena(P.tuerce(b, rng, .05, 1.2), t1[-1])
    masas, k = [], 0
    while len(masas) < 54 and k < 40000:
        k += 1
        x, z = rng.uniform(-5, 2.3), rng.uniform(8.4, 15.4)
        ruedo, d = len(masas) < 30, _borde(HUECO, x, z)                        # las de debajo, aplastadas por el peso del árbol
        if d < .45:
            continue
        r = np.array((rng.uniform(.70, 1.10), rng.uniform(.20, .34) if ruedo else rng.uniform(.34, .52), rng.uniform(.70, 1.10)))
        p = np.array((x, rng.uniform(.10, .24) if ruedo else rng.uniform(.5, .55 + 1.5 * min(1.0, d / 1.6)), z))
        if all(np.linalg.norm((p - o[0]) / (1.0, .55, 1.0)) > (.40 if ruedo else .50) * (r[0] + o[1][0]) for o in masas):
            masas.append((p, r))
    for i, (p, r) in enumerate(sorted(masas, key=lambda m: -m[0][1])[:10]):
        j = t2[min(int(np.interp(p[2], [7.5, 14.5], [6, 23])), len(t2) - 1)]
        d = p - E.p[j]
        q = P.bezier([E.p[j], E.p[j] + d * .4 + (0, .25, 0), p - (0, r[1] * .4, 0)], max(5, int(np.linalg.norm(d) / .2)))
        E.cadena(P.tuerce(q, rng, .07, 1.5)[1:], j)
    fijos = len(E.p)
    A, M = P.atractores(rng, masas, 62)
    A[:, 1] = np.maximum(A[:, 1], .05)
    P.coloniza(E, A, M, rng, di=1.0, dk=.19, paso=.16, tropismo=(0, .02, .05), desde=len(t1) + 5)
    E.cierra(r_punta=.0040, r_tronco=.30, suaviza=2, fijos=len(t1) + len(t2))
    E.P[:, 1] = np.maximum(E.P[:, 1], .035)
    it = np.array(t1 + t2)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(E.P[it], axis=0), axis=1))])
    E.r[it] = np.interp(s, [0, 1.0, 6, 9, s[-1]], [.33, .28, .235, .17, .05])
    _PINO.update(E=E, masas=masas, t1=t1, t2=t2, fijos=fijos)
    return _PINO


def astillas(p, d, r, rng, n, largo, clara=1.0, fuera=0.0, grueso=(.05, .13)):
    """Madera abierta en la rotura: fibras finas y alguna cuña, de largos muy distintos, más oscuras hacia dentro. fuera: a qué parte del radio empiezan."""
    out, a = [], u_(np.cross(d, (0, 1, 0)))
    b = np.cross(d, a)
    for i in range(n):
        g, q = 2.399963 * i + rng.uniform(-.3, .3), fuera + (.93 - fuera) * math.sqrt((i + .5) / n)
        e = a * math.cos(g) + b * math.sin(g)
        o, l_ = p + e * r * q, largo * (rng.random() ** 2.2 * .85 + .12)
        m = o + d * l_ + e * l_ * rng.uniform(-.05, .14) + rng.normal(0, .007, 3)
        w = r * rng.uniform(*grueso) * (1.5 if rng.random() < .15 else 1)
        out.append(tubo([o - d * .16, o + (m - o) * .55 + rng.normal(0, .006, 3), m], [w, w * .70, .0015], 'ramita_clara', 4, np.array((.90, .68, .44)) * clara * rng.uniform(.55, 1) * (.55 + .45 * q), v0=rng.random()))
    return out


def desgarra(parte, p, d, r, semilla, corto=.30):
    """Corteza arrancada en el cabo de un tubo que acaba en p y mira a d: borde a picos, más corta por arriba, y pegada a la madera de dentro."""
    m, V, N, T, col, I = parte
    V = V.copy()
    a = u_(np.cross(d, (0, 1, 0)))
    b = np.cross(d, a)
    s, w = (p - V) @ d, V - p
    g = np.arctan2(w @ b, w @ a)
    arriba = np.clip(.5 + .5 * (np.cos(g)[:, None] * a + np.sin(g)[:, None] * b)[:, 1], 0, 1)
    X = np.stack([np.cos(g), np.sin(g), np.full(len(g), .3)], 1)
    c = np.clip(.05 + corto * arriba + .15 * ruido3(X, .30, semilla) + .09 * ruido3(X, .11, semilla + 1), .012, .62)
    t = np.clip(s / .80, 0, 1)
    eje = p - s[:, None] * d
    V = eje + (V - eje) * np.where(s < .10, .87 + .13 * np.clip(s / .10, 0, 1), 1.0)[:, None] - d * (c * (1 - t) ** 1.4)[:, None]
    return (m, V, N, T, col, I)


def tronco(pid):
    q = armazon()
    E, t1, t2 = q['E'], q['t1'], q['t2']
    rng = np.random.default_rng(5)
    ph = rng.uniform(0, 2 * pi, 6)

    def corteza(V):
        """Pardo rojizo y hondo al pie, ceniza hacia la copa; verdín y mugre por abajo, y la cara de arriba algo lavada."""
        z = V[:, 2:3]
        pie, alto = np.array((.44, .320, .248)), np.array((.50, .435, .370))
        C = pie + (alto - pie) * np.clip(z / 9, 0, 1)
        n = ruido3(V, .55, 3, 3)[:, None]
        C = C * (1 + .20 * n)
        rojo = P.suave(.25, .75, ruido3(V + 5, .42, 9, 2))[:, None]                          # placas saltadas: corteza de dentro, anaranjada
        C = C * (1 - .55 * rojo) + np.array((.60, .365, .225)) * .55 * rojo
        return np.clip(C, 0, 1) * np.clip(.52 + .55 * (V[:, 1:2] - .22) / .45, .50, 1)

    def fuste(ids, lados, paso, rel, cuello=False):
        ids = np.array(ids)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(E.P[ids], axis=0), axis=1))])
        ss = np.linspace(0, s[-1], max(3, int(s[-1] / paso)))
        X = np.stack([np.interp(ss, s, E.P[ids][:, k]) for k in range(3)], 1)
        R = np.interp(ss, s, E.r[ids])
        f = None
        if cuello:                                                                           # costillas de las raíces en el arranque
            f = lambda g, i: 1 + math.exp(-max(0, ss[i] - .05) / .30) * (.30 + .20 * np.sin(5 * g + ph[0]) + .10 * np.sin(3 * g + ph[1])) + .035 * np.sin(2 * g + ss[i] * .9 + ph[2])      # noqa: E731
        return tubo(X, R, 'pino', lados, corteza, vueltas_u=2 if R.max() > .15 else 1, relieve_=rel, v0=.2, forma=f)
    d, d2 = u_(E.P[t1[-1]] - E.P[t1[-3]]), u_(E.P[t2[0]] - E.P[t2[2]])

    def roto(n):
        """Lo que se ve donde quebró: la madera de dentro abierta en vetas, sin cortar del todo, y las fibras que se soltaron."""
        ids = t1[-4:] + t2[:4]
        c, r_ = E.P[ids], E.r[ids] * np.array((.70, .86, .885, .885, .885, .885, .86, .70))
        veta = lambda g, i: 1 + .035 * np.sin(11 * g + ph[3] + i * .8) + .025 * np.sin(23 * g + ph[4] - i * .5) + .03 * np.sin(4 * g + ph[5])  # noqa: E731

        def madera_(V):
            q = ruido3(V * (1, 1, .12), .045, 21, 2)[:, None]
            return np.clip(np.array((.84, .62, .40)) * (.78 + .34 * q) * np.clip(.62 + .55 * (V[:, 1:2] - .3) / .45, .5, 1), 0, 1)
        mm = (E.P[t1[-1]] + E.P[t2[0]]) / 2
        sube = np.array((0, 1, 0))
        out = [tubo(c, r_, 'ramita_clara', 30 // n, madera_, vueltas_u=6, forma=veta)]
        for p, v in ((E.P[t1[-1]] - d * .24, d), (E.P[t2[0]] - d2 * .20, d2)):                # fibras levantadas por la cara de arriba
            for f in astillas(p, u_(v + sube * .10), E.r[t1[-1]] * .97, rng, 60 // n, .40, 1.0, .93, (.014, .045)):
                if f[1][:, 1].mean() > mm[1] + .02:
                    out.append(f)
        return out
    toc = []
    for z, g, l_, r in ((2.1, .7, .42, .055), (2.9, 1.9, .16, .038), (3.3, 2.4, .30, .045), (4.4, -.3, .55, .050), (5.0, 1.2, .20, .040), (6.6, .9, .35, .045), (7.6, 2.3, .50, .05), (8.3, .5, .28, .045)):
        i = min(t1 + t2, key=lambda k: abs(E.P[k][2] - z))
        o = E.P[i]
        v = u_(np.array((math.cos(g), math.sin(g), .55)))
        toc.append(tubo([o + v * E.r[i] * .6, o + v * (E.r[i] + l_ * .25), o + v * (E.r[i] + l_ * .6), o + v * (E.r[i] + l_)], [r * 1.55, r * 1.15, r, r * .92], 'pino', 8, corteza, v0=z % 1, tapa=True))
        toc += astillas(o + v * (E.r[i] + l_ - .03), v, r * .9, rng, 9, .14)

    def gordas(rmin, lad, tol):
        h = P.ramas(E, lambda ids: (np.zeros((len(ids), 3)), np.broadcast_to((.5, 1.0), (len(ids), 2))), rmin, lad, 'pino', 'ramita_pino', salta=t1 + t2, tol=tol)
        return [] if h is None else [('madera', h['P'], h['N'], h['T'], corteza(h['P']), h['I'])]
    g = Glb(pid, category='prop', surface='wood', lod_dist=15, lod2_dist=40)
    nt = [g.malla('LOD0', [desgarra(fuste(t1, 44, .045, 1.5, True), E.P[t1[-1]], d, E.r[t1[-1]], 31), desgarra(fuste(t2, 30, .07, 1.1), E.P[t2[0]], d2, E.r[t2[0]], 37, .22)] + gordas(.030, lambda r: 10 if r > .1 else 7 if r > .06 else 5, lambda r: .14 * r + .012) + roto(1) + toc),
          g.malla('LOD1', [desgarra(fuste(t1, 20, .16, 1.1, True), E.P[t1[-1]], d, E.r[t1[-1]], 31), desgarra(fuste(t2, 14, .2, .6), E.P[t2[0]], d2, E.r[t2[0]], 37, .22)] + gordas(.030, lambda r: 5, lambda r: .25 * r + .02) + roto(2) + toc[::2]),
          g.malla('LOD2', [fuste(t1, 10, .6, 0, True), fuste(t2, 7, 1.0, 0)] + gordas(.045, lambda r: 4, lambda r: .4 * r + .03))]
    V, I, o = [], [], 0
    for ids, k, l_ in ((t1, (0, 6, 13, 21, len(t1) - 1), 8), (t2, (0, 7, 14, 22), 6)):
        c = np.array([E.P[ids[j]] for j in k])
        r = np.array([E.r[ids[j]] * 1.02 for j in k])
        t = u_(np.gradient(c, axis=0))
        an = np.arange(l_) * 2 * pi / l_
        for j in range(len(c)):
            a = u_(np.cross(t[j], (0, 1, 0)))
            b = np.cross(a, t[j])
            V.append(c[j] + (np.cos(an)[:, None] * a + np.sin(an)[:, None] * b) * r[j])
        m = len(c)
        for j in range(m - 1):
            for i in range(l_):
                n_ = (i + 1) % l_
                I += [(o + j * l_ + i, o + j * l_ + n_, o + (j + 1) * l_ + n_), (o + j * l_ + i, o + (j + 1) * l_ + n_, o + (j + 1) * l_ + i)]
        I += [(o, o + i + 1, o + i) for i in range(1, l_ - 1)] + [(o + (m - 1) * l_, o + (m - 1) * l_ + i, o + (m - 1) * l_ + i + 1) for i in range(1, l_ - 1)]
        o += m * l_
    V, I = np.concatenate(V), np.array(I)
    f = np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]])
    ejes = np.concatenate([E.P[t1], E.P[t2]])
    ce = V[I].mean(1)
    cerca = ejes[np.argmin(((ce[:, None] - ejes[None]) ** 2).sum(-1), 1)]
    mal = (f * (ce - cerca)).sum(1) < 0
    I[mal] = I[mal][:, ::-1]
    g.malla('COL', [(None, V, None, None, None, I)], collider=True)
    kb = g.guarda()
    print(f'{pid}: {nt} triángulos, {kb // 1024} KB')
    return dict(id=pid, file=pid + '.glb', node=pid, size=[2.5, 1.6, 13.0], tris=nt[0], sizeKB=round(kb / 1024), surface='wood', category='prop', collider='mesh', colliderNode='COL', lod1=pid + '_LOD1', lod1Tris=nt[1], lod2Tris=nt[2],
                materials=[m['name'] for m in g.j['materials']], pivot='origin', notes='Tronco del pino caído, partido a 5,6 m, con cuello de raíz, tocones y ramas gordas. Mismo sitio y giro que mp_pino_cepellon; cae hacia +z. COL = tronco (para las balas).')


# ------------------------------------------------------------------------------------------------ copa aplastada
def ramaje(pid):
    q = armazon()
    E, masas, t1, t2, fijos = q['E'], q['masas'], q['t1'], q['t2'], q['fijos']
    rng = np.random.default_rng(6)
    H, centro = 6.0, np.array((-1.4, .2, 12.0))
    fase = {k: v for k, v in zip(np.unique(E.rama), rng.random(len(np.unique(E.rama))))}
    pu = np.array([i for i in range(fijos, len(E.P)) if E.r[i] < .0115 and E.largo[i] < .34])
    ns = 4300
    el = rng.choice(pu, ns, replace=len(pu) < ns)
    mc, mr, ms = np.array([m[0] for m in masas]), np.array([m[1] for m in masas]), np.maximum(np.array(E.m), 0)
    fuera = u_((E.P[el] - mc[ms[el]]) / mr[ms[el]])
    bajo = E.P[el][:, 1] < .42
    Y = u_(E.dir[el] * .80 + fuera * .5 + (0, .06, .32) + rng.normal(0, .34, (ns, 3)))
    Y[:, 1] = np.where(bajo, np.abs(Y[:, 1]) * .30 - .02, Y[:, 1])               # lo de debajo queda tendido contra el suelo
    Z = u_(fuera * .6 + (0, .8, 0) + rng.normal(0, .5, (ns, 3)))
    Z[bajo] = u_(np.array((0, 1.0, 0)) + rng.normal(0, .22, (int(bajo.sum()), 3)))
    al = .47 * rng.uniform(.78, 1.18, ns)
    B = E.P[el] - Y * (al * .1)[:, None]
    B[:, 1] = np.maximum(B[:, 1], .03)
    Y[:, 1] = np.maximum(Y[:, 1], (.022 - B[:, 1]) / al)
    Y = u_(Y)
    copa = P.Copa(B + Y * (al * .5)[:, None], .22 * al ** 2 * 1.2, .30, .95)
    Ar = P.Arbol(E, masas, copa, H, centro, fase, aleteo=.5)
    jit, cual = rng.random(ns), rng.integers(0, 4, ns)

    def lote(ids, k):
        return [P.tarjetas(f'pino_{c + 1}', B[q_], Y[q_], Z[q_], al[q_] * k, nu=1, nv=1, cae=.05, comba=0, atrib=Ar.atr(el[q_], jit[q_]), normales=Ar.nor(el[q_], Y[q_])) for c in range(4) for q_ in [ids[cual[ids] == c]]]
    fino = [i for i in range(len(E.P)) if E.r[i] >= .030]
    c0 = P.ramas(E, Ar.nudo, .0078, lambda r: 5 if r > .02 else 3, 'pino', 'ramita_pino', salta=t1 + t2 + fino, tol=lambda r: .16 * r + .026)
    c1 = P.ramas(E, Ar.nudo, .020, lambda r: 3, 'pino', 'ramita_pino', salta=t1 + t2 + fino, tol=lambda r: .4 * r + .05)
    pinas, gr = [], np.array([i for i in range(fijos, len(E.P)) if .006 < E.r[i] < .02])
    for i in rng.choice(gr, 34, replace=False):
        v = u_(np.array((rng.normal(), rng.uniform(-.3, .8), rng.normal())))
        pinas.append(P.pina(E.P[i] + v * .02, v, rng.uniform(.075, .10), 6, 3, Ar.atr(np.array([i]), np.array([.5]))))
    poli = [(-5.1, 9.3), (-4.6, 15.2), (-1.4, 15.6), (1.7, 15.0), (1.9, 9.6), (-1.7, 8.3)]
    c = np.mean(poli, 0)
    an = lambda k, y: [(c[0] + (x - c[0]) * k, y, c[1] + (z - c[1]) * k) for x, z in poli]       # noqa: E731
    V, I = [], []
    for caja in (an(.96, .0) + an(.93, 1.25), an(.80, 1.25) + an(.52, 2.35)):
        w, m, o = np.asarray(caja, float), len(poli), len(V) * 2 * len(poli)
        t = [(0, i, i + 1) for i in range(1, m - 1)] + [(m, m + i + 1, m + i) for i in range(1, m - 1)] + [v for i in range(m) for j in [(i + 1) % m] for v in ((i, m + j, j), (i, m + i, m + j))]
        t = np.array(t)
        f = np.cross(w[t[:, 1]] - w[t[:, 0]], w[t[:, 2]] - w[t[:, 0]])
        mal = (f * (w[t].mean(1) - w.mean(0))).sum(1) < 0
        t[mal] = t[mal][:, ::-1]
        V.append(w)
        I.append(t + o)
    k1 = rng.permutation(ns)[:int(ns * .34)]
    P_ = P.SALIDA
    P.SALIDA = SALIDA
    e = P.escribe(pid, [dict(hojas=P.junta(lote(np.arange(ns), 1.0) + pinas), corteza=c0), dict(hojas=P.junta(lote(k1, 1.55)), corteza=c1)], (np.concatenate(V), np.concatenate(I)),
                  dict(surface='grass', wind=1, lod_dist=30, foliage='mp_costa'), dict(P.FOLLAJE_PINO, cob=P.cob_media(['pino_1', 'pino_2', 'pino_3', 'pino_4'])), carpeta=SALIDA)
    P.SALIDA = P_
    e['notes'] = 'Copa del pino caído, aplastada contra el suelo; mismo sitio y giro que mp_pino_tronco. Colocar con noshoot: corta el paso y la vista, no las balas.'
    return e


# ------------------------------------------------------------------------------------------------ tierra y cascotes
def terrones(pid):
    """Rodal de tierra caída del cepellón: una capa fina que muere en el suelo, terrones, piedras y algún trozo de solera. Sin colisión."""
    rng = np.random.default_rng(73)

    def capa(nu, nr):
        a, q = np.meshgrid(np.linspace(0, 2 * pi, nu + 1), np.linspace(0, 1, nr), indexing='ij')
        R = .62 * (1 + .16 * np.sin(2 * a + 1) + .11 * np.sin(3 * a + .4) + .08 * np.sin(5 * a + 2) + .05 * np.sin(9 * a)) * q
        V = np.stack([R * np.cos(a), np.zeros_like(R), R * np.sin(a)], -1)
        V[..., 1] = .062 * (1 - q ** 1.6) * (1 + .7 * ruido3(V, .22, 3, 2)) + .020 * ruido3(V, .07, 5, 2) * (1 - q ** 3) - .022 * q ** 2
        i = np.arange((nu + 1) * nr).reshape(nu + 1, nr)
        I = np.concatenate([np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3)])
        X = V.reshape(-1, 3)
        I = I[np.linalg.norm(np.cross(X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]]), axis=1) > 1e-10]
        if np.cross(X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]])[:, 1].sum() < 0:
            I = I[:, ::-1]
        N = normales(X, I).reshape(nu + 1, nr, 3)
        N[0] = N[-1] = u_(N[0] + N[-1])
        N[:, 0] = u_(N[:, 0].mean(0))
        C = np.broadcast_to(np.array((.92, .88, .84)), X.shape) * (.86 + .25 * ruido3(X, .3, 9, 2)[:, None])
        return ('tierra', X, N.reshape(-1, 3), X[:, [0, 2]] / 2.0 + .3, np.clip(C, 0, 1), I)
    sitio = []
    for k in range(64):
        r = float(rng.choice((.016, .024, .036, .052, .075), p=(.34, .28, .20, .12, .06)))
        d, a = .66 * math.sqrt(rng.random()) * (1.25 if r < .03 else .9), rng.uniform(0, 2 * pi)
        sitio.append((np.array((d * math.cos(a), .030 * (1 - min(1, d / .6)) + r * .28, d * math.sin(a))), r, rng.random() < .72, rng.uniform(.7, 1.2, 3)))

    def cantos(minimo, n):
        out, g = [], np.random.default_rng(12)
        for c, r, terron, k in sitio:
            if r < minimo:
                continue
            if terron:
                out.append(bola(c, r * k, g, n, np.array((.95, .90, .86)) * g.uniform(.75, 1.05), 'tierra', rugoso=.30))
            else:
                out.append(bola(c, r * k * .8, g, n, np.array(((.78, .70, .58), (.62, .54, .44), (.88, .82, .70)))[g.integers(3)] * g.uniform(.75, 1), rugoso=.14))
        return out

    def trozos():
        out, g = [], np.random.default_rng(15)
        for x, z, t, gi in ((.22, .12, .13, .4), (-.30, .20, .10, 2.0), (-.05, -.36, .085, 1.1)):
            M = u_(np.array((g.normal(0, .25), 1, g.normal(0, .25))))
            U = u_(np.cross(M, (math.sin(gi), 0, math.cos(gi))))
            k = np.sort(g.uniform(0, 2 * pi, 6))
            out.append(losa(np.stack([np.cos(k), np.sin(k)], -1) * (t * g.uniform(.75, 1.1, 6))[:, None], .05, np.array((x, .075, z)), U, np.cross(M, U), np.array((.84, .80, .72)), g))
        return out
    g = Glb(pid, category='prop', surface='dirt', lod_dist=9, lod2_dist=24)
    l0 = [capa(34, 9)] + cantos(0, 7) + trozos()
    nt = [g.malla('LOD0', l0), g.malla('LOD1', [capa(18, 5)] + cantos(.03, 5) + trozos()), g.malla('LOD2', [capa(12, 4)] + cantos(.07, 4))]
    kb = g.guarda()
    Q = np.concatenate([q[1] for q in l0])
    print(f'{pid}: {nt} triángulos, {kb // 1024} KB')
    return dict(id=pid, file=pid + '.glb', node=pid, size=[round(float(v), 3) for v in np.ptp(Q, axis=0)], tris=nt[0], sizeKB=round(kb / 1024), surface='dirt', category='prop', collider=None, colliderNode=None, lod1=pid + '_LOD1', lod1Tris=nt[1],
                lod2Tris=nt[2], materials=[m['name'] for m in g.j['materials']], pivot='origin', notes='Tierra, piedras y cascotes caídos del cepellón; 1,3 m. Sin colisión.')


MODELOS = {'mp_terrones': terrones, 'mp_pino_cepellon': cepellon, 'mp_pino_tronco': tronco, 'mp_pino_ramaje': ramaje}
