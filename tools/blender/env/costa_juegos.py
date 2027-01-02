#!/usr/bin/env python3
"""Piezas sueltas de la plaza del barrio (mp_jaen): red de trepa, columpio de arco, matas de lavanda y santolina y el pino que tumbó el temporal (costa_temporal.py).
Python del sistema, sin Blender.

    MP_SALIDA=<borrador>/assets/env/props python3 tools/blender/env/costa_juegos.py [lamina] [tierra] [ids…]

La red y el columpio comparten una lámina pequeña de 1024 × 512 (mp_juegos_{color,normal,orm}.webp, hecha aquí por cálculo): una tira por material, que se repite a lo
largo (cuerda trenzada, pintura naranja, galvanizado, acero oscuro, el mismo acero con el óxido del pie y plástico negro). Las matas son tiras de malla
con el atlas de plantas de la costa (mp_costa), teñidas de gris verdoso con el color base del material.
Ejes del juego: y arriba, el origen a ras de suelo. Escribe props_manifest.mas.2.json. Todo es de creación propia.
"""
import json
import math
import os
import struct
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.environ.get('MP_SALIDA')
if not SALIDA:
    sys.exit(__doc__)
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.abspath(os.path.join(AQUI, '..', '..', 'world', 'miami_platja', 'plantas')))
u_ = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)  # noqa: E731


def hx(s):
    v = [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return np.array([c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in v])


# tira: (y, alto, metros que mide a lo largo la lámina). El color y el relieve se pintan en `lamina`
TIRAS = {'azul': (0, 64, .25), 'roja': (64, 64, .25), 'negro': (128, 64, .5), 'naranja': (192, 128, 1.6), 'galva': (320, 64, 1.0), 'acero': (384, 64, 1.2), 'pie': (448, 64, .5)}
LW, LH = 1024, 512


def lamina():
    """Pinta la lámina: color, normal y ORM. Repite en horizontal; cada tira se estira dos píxeles por arriba y por abajo para que no se mezclen."""
    from PIL import Image
    rng = np.random.default_rng(77)

    def ruido(h, w, px, py):
        """Ruido de valor, continuo en horizontal: px, py = tamaño de la mancha en píxeles."""
        nx, ny = max(2, round(w / px)), max(2, round(h / py) + 2)
        g = rng.random((ny, nx))
        x, y = np.arange(w) / w * nx, np.arange(h) / py
        i, j = np.floor(x).astype(int), np.minimum(np.floor(y).astype(int), ny - 2)
        fx, fy = x - i, y - j
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        f = lambda jj: g[jj][:, i % nx] * (1 - fx) + g[jj][:, (i + 1) % nx] * fx  # noqa: E731
        return f(j) * (1 - fy)[:, None] + f(j + 1) * fy[:, None]
    col, alt, rug, met = np.zeros((LH, LW, 3)), np.zeros((LH, LW)), np.zeros((LH, LW)), np.zeros((LH, LW))
    s_ = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))  # noqa: E731
    for n, (y0, h, m) in TIRAS.items():
        X, Y = np.meshgrid(np.arange(LW) / LW, (np.arange(h) + .5) / h)
        f, g = ruido(h, LW, 5, 5), ruido(h, LW, 90, 26) * .6 + ruido(h, LW, 30, 14) * .4
        if n in ('azul', 'roja'):                                     # trenza de dieciséis cabos: espigas en dos sentidos
            k = 36
            a, b = (X * k + Y * 2) % 1, (X * k - Y * 2 + .5) % 1
            arriba = (np.floor(X * k + Y * 2) + np.floor(X * k - Y * 2 + .5)) % 2 == 0
            cabo = np.where(arriba, np.sin(np.pi * a), np.sin(np.pi * b))
            hilo = .5 + .5 * np.sin((np.where(arriba, a, b) + np.where(arriba, Y, -Y) * 2) * 31)
            z = .8 * cabo ** .6 + .12 * hilo + .1 * f
            c = (hx('#2f66a3') if n == 'azul' else hx('#a5382f')) * (.34 + .80 * cabo ** .8)[..., None] * (.9 + .25 * hilo)[..., None]
            c = c * (.72 + .5 * g)[..., None] + np.array((.05, .048, .042)) * s_(.5, .9, g)[..., None]
            r, me, esc = .86 + 0 * z, 0 * z, 5.0
        elif n == 'negro':
            z = .15 * f + .1 * g
            c = np.array((.026, .026, .028)) * (.7 + .9 * g)[..., None]
            r, me, esc = .55 + .2 * f, 0 * z, 1.0
        elif n == 'naranja':
            salta = s_(.79, .83, .62 * g + .38 * f) * s_(.35, .75, ruido(h, LW, 160, 60))       # desconchones: borde vivo, imprimación y óxido
            raya = s_(.90, .99, ruido(h, LW, 120, 2.2)) * .5
            c = hx('#df6a1d') * (.84 + .28 * g)[..., None] * (1 + .04 * (f - .5))[..., None]
            c = c * (1 - raya[..., None] * .35) + np.array((.55, .40, .30)) * (raya * .28)[..., None]
            c = c * (1 - salta[..., None]) + (np.array((.16, .062, .026)) * (.6 + .9 * f)[..., None]) * salta[..., None]
            chor = s_(.55, .95, ruido(h, LW, 420, 7)) * .30                # churretes a lo largo
            c = c * (1 - chor[..., None] * .6)
            z = .10 * f - .55 * salta - .05 * raya
            r, me, esc = .36 + .10 * g + .42 * salta + .15 * chor, 0 * z, 1.3
        elif n == 'galva':
            flor = np.floor(ruido(h, LW, 16, 16) * 5) / 5
            c = np.array((.40, .415, .425)) * (.74 + .34 * flor + .16 * g)[..., None]
            blanco = s_(.62, .9, g)
            c = c * (1 - .35 * blanco[..., None]) + np.array((.62, .62, .60)) * (.35 * blanco)[..., None]
            z, r, me, esc = .06 * f, .40 + .22 * blanco + .08 * flor, .75 - .6 * blanco, .6
        else:
            c = np.array((.060, .064, .070)) * (.75 + .5 * g)[..., None]
            z, r, me = .10 * f, .48 + .12 * g, 0 * f
            if n == 'pie':
                o = s_(.40, .62, .6 * g + .4 * f)
                c = c * (1 - o[..., None]) + np.array((.21, .085, .034)) * (.45 + .9 * f)[..., None] * o[..., None]
                z, r = z + .35 * o * f, r + .34 * o
            esc = 1.0
        v = slice(y0, y0 + h)
        col[v], alt[v], rug[v], met[v] = c, z * esc, r, me
    for y0, h, _ in TIRAS.values():
        for a, b in ((y0, y0 + 2), (y0 + 1, y0 + 2), (y0 + h - 1, y0 + h - 3), (y0 + h - 2, y0 + h - 3)):
            col[a], alt[a], rug[a], met[a] = col[b], alt[b], rug[b], met[b]
    gx, gy = (np.roll(alt, -1, 1) - np.roll(alt, 1, 1)) / 2, np.gradient(alt, axis=0)
    N = u_(np.stack([-gx, gy, np.ones_like(gx)], -1))
    srgb = np.where(col <= .0031308, col * 12.92, 1.055 * np.clip(col, 1e-9, 1) ** (1 / 2.4) - .055)
    for k, im, q in (('color', srgb, 88), ('normal', N * .5 + .5, 86), ('orm', np.stack([np.ones_like(rug), np.clip(rug, 0, 1), np.clip(met, 0, 1)], -1), 84)):
        f = os.path.join(SALIDA, f'mp_juegos_{k}.webp')
        Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)).save(f + '.tmp~', 'WEBP', quality=q, method=6)
        os.replace(f + '.tmp~', f)
        print(os.path.basename(f), os.path.getsize(f) // 1024, 'KB')


# ------------------------------------------------------------------------------------------------ mallas
class Malla:
    def __init__(self):
        self.p = []

    def pon(self, P, N, T, I):
        self.p.append((np.asarray(P, np.float32).reshape(-1, 3), np.asarray(N, np.float32).reshape(-1, 3), np.asarray(T, np.float32).reshape(-1, 2), np.asarray(I, np.uint32).reshape(-1)))

    def tubo(self, mat, eje, r, lados=8, tapas=True, u0=0.0):
        """Tubo por una curva. La tira de la lámina va a lo largo y da media vuelta y vuelve, así no hay costura."""
        E = np.asarray(eje, float)
        n = len(E)
        r = np.broadcast_to(np.asarray(r, float), (n,))
        t = u_(np.gradient(E, axis=0))
        a = np.cross(t[0], (0, 1, 0) if abs(t[0][1]) < .9 else (1, 0, 0))
        A = []
        for i in range(n):
            a = u_(a - t[i] * np.dot(a, t[i]))
            A.append(a)
        A = np.array(A)
        Q = np.cross(t, A)
        an = np.arange(lados) * 2 * np.pi / lados
        D = np.cos(an)[None, :, None] * A[:, None] + np.sin(an)[None, :, None] * Q[:, None]
        P = E[:, None] + D * r[:, None, None]
        y, h, m = TIRAS[mat]
        L = u0 + np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(E, axis=0), axis=1))]) / m
        v = 1 - np.abs(2 * np.arange(lados) / lados - 1)
        T = np.stack([np.repeat(L[:, None], lados, 1), np.broadcast_to((y + 3 + v * (h - 6)) / LH, (n, lados))], -1)
        I = []
        for i in range(n - 1):
            for j in range(lados):
                k = (j + 1) % lados
                I += [i * lados + j, i * lados + k, (i + 1) * lados + k, i * lados + j, (i + 1) * lados + k, (i + 1) * lados + j]
        self.pon(P, D, T, I)
        if tapas:
            for i, s in ((0, -1), (n - 1, 1)):
                f = [(0, j + 1, j) for j in range(1, lados - 1)] if s < 0 else [(0, j, j + 1) for j in range(1, lados - 1)]
                q = np.stack([np.cos(an) * r[i] / m, (y + h / 2 + np.sin(an) * min(h / 2 - 3, r[i] / m * LW)) / LH], -1)
                self.pon(P[i], np.broadcast_to(t[i] * s, (lados, 3)), q, f)

    def caja(self, mat, c, t, ejes=np.eye(3)):
        y, h, m = TIRAS[mat]
        for k in range(3):
            for s in (-1, 1):
                i, j = (k + 1) % 3, (k + 2) % 3
                e = ((-1, -1), (1, -1), (1, 1), (-1, 1))
                v = [np.asarray(c, float) + ejes[k] * s * t[k] / 2 + ejes[i] * a * t[i] / 2 + ejes[j] * b * t[j] / 2 for a, b in e]
                q = [(a * t[i] / 2 / m + .3 * k, (y + h / 2 + b * min(h / 2 - 3, t[j] / 2 / m * LW)) / LH) for a, b in e]
                self.pon(v, np.broadcast_to(ejes[k] * s, (4, 3)), q, (0, 1, 2, 0, 2, 3) if s > 0 else (0, 2, 1, 0, 3, 2))

    def nudo(self, mat, c, r, n=(0, 1, 0), l=6):
        """Abrazadera o nudo: dos conos bajos de `l` lados."""
        n = u_(np.asarray(n, float))
        a = u_(np.cross(n, (1, 0, 0) if abs(n[0]) < .8 else (0, 0, 1)))
        b = np.cross(n, a)
        an = np.arange(l) * 2 * np.pi / l
        D = np.cos(an)[:, None] * a + np.sin(an)[:, None] * b
        P = np.concatenate([np.asarray(c) + D * r, [np.asarray(c) + n * r * .7, np.asarray(c) - n * r * .7]])
        I = [i for j in range(l) for i in (j, (j + 1) % l, l, (j + 1) % l, j, l + 1)]
        y, h, m = TIRAS[mat]
        T = np.stack([(P[:, 0] + P[:, 2]) / m, np.full(l + 2, (y + h / 2) / LH)], -1)
        T[:l, 1] += .3 * h / LH * np.sin(an)
        self.pon(P, np.concatenate([D, [n, -n]]), T, I)

    def tris(self):
        return sum(len(q[3]) // 3 for q in self.p)


def escribe(pid, lods, col, ficha):
    """GLB con LOD0…LOD2 y el nodo COL (lista de mallas (P, I))."""
    j = dict(asset=dict(version='2.0', generator='costa_juegos.py'), scene=0, scenes=[dict(nodes=[0])], nodes=[], meshes=[], accessors=[], bufferViews=[], extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'],
             images=[dict(uri=f'mp_juegos_{k}.webp', mimeType='image/webp', name=f'mp_juegos_{k}') for k in ('color', 'normal', 'orm')], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=33071)],
             textures=[dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=i))) for i in range(3)],
             materials=[dict(name='mp_juegos', pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2)), normalTexture=dict(index=1))])
    b = bytearray()

    def acc(a, tipo, comp, destino):
        a = np.ascontiguousarray(a)
        while len(b) % 4:
            b.append(0)
        j['bufferViews'].append(dict(buffer=0, byteOffset=len(b), byteLength=a.nbytes, target=destino))
        b.extend(a.tobytes())
        d = dict(bufferView=len(j['bufferViews']) - 1, componentType=comp, count=len(a), type=tipo)
        if tipo == 'VEC3' and comp == 5126:
            d.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        if comp == 5121:
            d['normalized'] = True
        j['accessors'].append(d)
        return len(j['accessors']) - 1
    nodos = []
    for k, m in enumerate(lods):
        P, N, T = (np.concatenate([q[i] for q in m.p]).astype(np.float32) for i in range(3))
        ini = np.cumsum([0] + [len(q[0]) for q in m.p])
        I = np.concatenate([q[3] + b0 for q, b0 in zip(m.p, ini)]).astype(np.uint32)
        pr = [dict(attributes=dict(POSITION=acc(P, 'VEC3', 5126, 34962), NORMAL=acc(u_(N).astype(np.float32), 'VEC3', 5126, 34962), TEXCOORD_0=acc(T, 'VEC2', 5126, 34962)), indices=acc(I, 'SCALAR', 5125, 34963), material=0)]
        j['meshes'].append(dict(name=f'{pid}_LOD{k}', primitives=pr))
        nodos.append(dict(name=f'{pid}_LOD{k}', mesh=len(j['meshes']) - 1))
    P, I, base = [], [], 0
    for p, i in col:
        P.append(np.asarray(p, np.float32).reshape(-1, 3))
        I.append(np.asarray(i, np.uint32).reshape(-1) + base)
        base += len(P[-1])
    j['meshes'].append(dict(name=f'{pid}_COL', primitives=[dict(attributes=dict(POSITION=acc(np.concatenate(P), 'VEC3', 5126, 34962)), indices=acc(np.concatenate(I), 'SCALAR', 5125, 34963))]))
    nodos.append(dict(name='COL', mesh=len(j['meshes']) - 1, extras=dict(collider=True, surface=ficha['surface'])))
    j['nodes'] = [dict(name=pid, children=list(range(1, len(nodos) + 1)), extras=dict(prop=pid, category=ficha['category'], surface=ficha['surface'], pivot='origin', lod_dist=ficha['lod'][0], lod2_dist=ficha['lod'][1]))] + nodos
    while len(b) % 4:
        b.append(0)
    j['buffers'] = [dict(byteLength=len(b))]
    t = json.dumps(j, separators=(',', ':')).encode()
    t += b' ' * (-len(t) % 4)
    dat = struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(b)) + struct.pack('<I4s', len(t), b'JSON') + t + struct.pack('<I4s', len(b), b'BIN\0') + bytes(b)
    f = os.path.join(SALIDA, pid + '.glb')
    with open(f + '.tmp~', 'wb') as h:
        h.write(dat)
    os.replace(f + '.tmp~', f)
    Q = np.concatenate([q[0] for q in lods[0].p])
    return dict(id=pid, file=pid + '.glb', node=pid, size=[round(float(v), 3) for v in np.ptp(Q, axis=0)], tris=lods[0].tris(), sizeKB=round(len(dat) / 1024), surface=ficha['surface'], category=ficha['category'], collider='mesh', colliderNode='COL',
                lod1=pid + '_LOD1', lod1Tris=lods[1].tris(), lod2Tris=lods[2].tris(), materials=['mp_juegos'], pivot='origin', notes=ficha['notas'])


def col_tubo(eje, r, lados=6):
    m = Malla()
    m.tubo('acero', eje, r, lados)
    b, P, I = 0, [], []
    for q in m.p:
        P.append(q[0])
        I.append(q[3] + b)
        b += len(q[0])
    return np.concatenate(P), np.concatenate(I)


# ------------------------------------------------------------------------------------------------ red de trepa
def red_trepa(pid):
    """Tienda de cuerda a dos aguas: tres postes con cable de cumbrera y dos paños de malla anclados al suelo. 7,0 × 3,0 × 2,75 m."""
    L, H, A = 3.15, 2.62, 1.36                                    # medio largo, alto de la cumbrera, medio ancho al pie
    rng = np.random.default_rng(21)

    def punto(u, v, s):
        """u de 0 a 1 a lo largo, v de 0 (cumbrera) a 1 (suelo): el paño cuelga un poco y se mete hacia dentro en los bordes."""
        x = (-1 + 2 * u) * L * (1 + .035 * v)
        hoyo = .16 * (4 * (u % .5) * 2 * (.5 - u % .5) * 2) * (1 - v) ** 2          # la cumbrera baja entre postes
        y = (H - hoyo) * (1 - v) + .10 * v
        cae = .13 * math.sin(math.pi * v) * (.5 + .5 * math.sin(math.pi * u))
        return np.array((x, y - cae * .55, s * (.03 + (A - .03) * v - cae * .5)))

    def hace(n):
        m = Malla()
        nu, nv = (22, 11) if n == 0 else (22, 11) if n == 1 else (11, 6)
        lad, r = (4, .0085) if n == 0 else (3, .0095) if n == 1 else (3, .014)
        for x in (-L - .12, 0, L + .12):
            e = [(x, -.15, 0), (x, .02, 0), (x, .35, 0), (x, H + .05, 0)]
            m.tubo('pie', e[:3], .0572, 12 if n == 0 else 7, False)
            m.tubo('acero', e[2:], .057, 12 if n == 0 else 7, False)
            if n < 2:
                m.tubo('naranja', [(x, H + .05, 0), (x, H + .09, 0), (x, H + .13, 0)], [.062, .060, .030], 12 if n == 0 else 7)
            if n == 0:
                m.tubo('galva', [(x, .0, 0), (x, .022, 0)], .125, 14)
                for a in range(4):
                    m.nudo('galva', (x + .095 * math.cos(a * 1.571 + .78), .026, .095 * math.sin(a * 1.571 + .78)), .016)
        for s in (-1, 1):
            G = np.array([[punto(i / nu, k / nv, s) for k in range(nv + 1)] for i in range(nu + 1)])
            pv, pu = (1, 2) if n == 0 else (4, 5) if n == 1 else (3, 11)
            idx = lambda a, p: sorted({*range(0, a + 1, p), a})  # noqa: E731
            for i in range(nu + 1):
                b_ = i in (0, nu)
                m.tubo('roja' if b_ else 'azul', G[i, idx(nv, pv * (2 if n == 0 else 1))], r * (1.5 if b_ else 1), lad, False, rng.random())
            for k in range(nv + 1):
                b_ = k in (0, nv)
                m.tubo('roja' if b_ else 'azul', G[idx(nu, pu), k], r * (1.5 if b_ else 1), lad, False, rng.random())
            if n == 0:
                nn = u_(np.cross(G[1, 0] - G[0, 0], G[0, 1] - G[0, 0]))
                for i in range(1, nu):
                    for k in range(1, nv):
                        m.nudo('negro', G[i, k], .0205, nn, 4)
            for i in range(0, nu + 1, max(2, nu // 11)):            # anclajes
                p = G[i, nv]
                if n < 2:
                    e = [p, (p[0], -.05, p[2] + s * .05)]
                    m.tubo('galva', e, .008, 5)
                if n == 0:
                    m.tubo('galva', [(p[0], .0, p[2] + s * .045), (p[0], .012, p[2] + s * .045)], .05, 10)
        for a, c in ((-L - .12, 0), (0, L + .12)):                  # cable de cumbrera
            e = [punto((x / (2 * (L + .12)) + .5), 0, 1) * (1, 1, 0) + (0, .012, 0) for x in np.linspace(a, c, 7 if n < 2 else 3)]
            m.tubo('negro', e, .013, 6 if n == 0 else 4)
        return m
    col = [col_tubo([(x, 0, 0), (x, H + .1, 0)], .06) for x in (-L - .12, 0, L + .12)]
    for s in (-1, 1):
        G = np.array([[punto(i / 8, k / 3, s) for k in range(4)] for i in range(9)]).reshape(-1, 3)
        I = [v for i in range(8) for k in range(3) for v in (i * 4 + k, i * 4 + k + 1, i * 4 + k + 5, i * 4 + k, i * 4 + k + 5, i * 4 + k + 4)]
        col.append((G, I))
    return escribe(pid, [hace(0), hace(1), hace(2)], col, dict(surface='fabric', category='street', lod=(11, 30), notas='Red de trepa en tienda: tres postes, cable de cumbrera y dos paños de cuerda azul con nudos negros. 7,0 × 3,0 × 2,75 m. Chocan los postes y los paños (a las balas las paran como tela).'))


# ------------------------------------------------------------------------------------------------ columpio de arco
def columpio(pid):
    """Dos arcos naranja de 5,6 m que se juntan arriba y una cesta colgada en medio; por los lados se pasa por debajo."""
    R, H = 2.72, 4.65                                               # alto a propósito: el naranja asoma por encima de los setos desde la avenida
    rng = np.random.default_rng(5)

    def arco(s, n):
        t = np.linspace(0, np.pi, n)
        y = H * np.sin(t) ** .82
        z = s * (.92 - .78 * (y / H) ** 1.4)
        return np.stack([-R * np.cos(t), y, z], 1)

    def hace(n):
        m = Malla()
        for s in (-1, 1):
            e = arco(s, (34, 20, 12)[n])
            m.tubo('naranja', e, .070, (16, 9, 6)[n], u0=.37 * (s + 1))
            for x in (-R, R):                                       # placa de pie, cartelas y pernos
                m.caja('pie', (x, .012, s * .92), (.34, .024, .34))
                if n == 0:
                    for a in range(4):
                        q = (x + .125 * (1 if a % 2 else -1), .034, s * .92 + .125 * (1 if a > 1 else -1))
                        m.tubo('galva', [(q[0], .02, q[2]), (q[0], .05, q[2])], .014, 6)
                    m.caja('naranja', (x - np.sign(x) * .02, .10, s * .92), (.20, .16, .012))
                    m.caja('naranja', (x, .10, s * .92), (.012, .16, .20))
        for x in (-.62, .62):                                       # travesaños de arriba, con sus rodamientos
            y = H * (1 - (x / R) ** 2) ** .41
            m.tubo('naranja', [(x, y, -.20), (x, y, .20)], .040, 10 if n == 0 else 6)
            if n < 2:
                m.tubo('galva', [(x, y - .04, 0), (x, y - .15, 0)], .024, 8)
                m.nudo('galva', (x, y - .17, 0), .034)
        yc, rc = .52, .56                                           # cesta: aro forrado y malla
        t = np.linspace(0, 2 * np.pi, (28, 18, 10)[n])
        aro = np.stack([rc * np.cos(t), np.full(len(t), yc), rc * np.sin(t)], 1)
        m.tubo('azul', aro, .034, (10, 6, 4)[n], False)
        if n < 2:
            for k in range(-4, 5):
                w = math.sqrt(max(0, rc ** 2 - (k * .115) ** 2))
                for e in ([(k * .115, yc, -w), (k * .115, yc - .075, 0), (k * .115, yc, w)], [(-w, yc, k * .115), (0, yc - .07, k * .115), (w, yc, k * .115)]):
                    e = np.array(e)
                    q = np.linspace(0, 1, 5)[:, None]
                    e = (1 - q) ** 2 * e[0] + 2 * q * (1 - q) * (e[1] * 2 - (e[0] + e[2]) / 2) + q ** 2 * e[2]
                    m.tubo('roja', e, .009, 4 if n == 0 else 3, False)
        for x in (-1, 1):
            y = H * (1 - (.62 / R) ** 2) ** .41 - .18
            junta = np.array((x * .60, 1.55, 0))
            m.tubo('galva', [(x * .62, y, 0), junta], .0085, 6 if n == 0 else 4, False)
            for z in (-1, 1):
                p = np.array((x * rc * .78, yc + .02, z * rc * .62))
                m.tubo('azul', [junta, junta * .5 + p * .5 + rng.normal(0, .004, 3), p], .012, 6 if n == 0 else 4, False)
            if n == 0:
                m.nudo('galva', junta, .026)
        return m
    col = [col_tubo(arco(s, 11), .08) for s in (-1, 1)] + [col_tubo([(0, yy, 0), (0, yy + .15, 0)], .58, 10) for yy in (.42,)]
    return escribe(pid, [hace(0), hace(1), hace(2)], col, dict(surface='metal', category='street', lod=(13, 34), notas='Columpio de cesta colgado de dos arcos naranja: 5,6 m de luz, 4,7 m de alto. Por los lados de la cesta se pasa por debajo.'))


# ------------------------------------------------------------------------------------------------ lavanda y santolina
def mata(pid):
    """Mata redonda de jardín seco en febrero. Lavanda: hojas finas en haces, gris verde, con las varas secas del verano; santolina: bola apretada y plateada."""
    import monte as M
    P = M.P
    lav = pid == 'mp_lavanda'
    rng = np.random.default_rng(61 if lav else 62)
    R, H = (.33, .40) if lav else (.30, .30)
    ramas, hojas = (62, 9) if lav else (84, 7)                      # haces y hojas por haz
    a, u = np.arange(ramas) * 2.399963 + rng.normal(0, .2, ramas), (np.arange(ramas) + .5) / ramas
    el = np.pi / 2 * (1 - .96 * u ** .62)                           # de arriba hacia los lados
    D = np.stack([np.cos(a) * np.cos(el), np.sin(el), np.sin(a) * np.cos(el)], 1)
    fuera = D * (R, H, R) * rng.uniform(.80, 1.05, (ramas, 1))
    fase = rng.random(ramas)

    def capa(esc, paso, seg):
        C, lad, W, N, F = [], [], [], [], []
        q = np.linspace(0, 1, seg + 1)[:, None]
        for i in range(0, ramas):
            for k in range(0, hojas, paso):
                b = fuera[i] * rng.uniform(.38, .84) * (1, 1, 1) + rng.normal(0, .016, 3)
                d = u_(D[i] * (1, 1.05, 1) + (0, .42, 0) + rng.normal(0, .40 if lav else .55, 3))
                l = (rng.uniform(.085, .165) if lav else rng.uniform(.06, .11))
                e = b + d * l * q + np.array((0, -1, 0)) * (l * .16) * q ** 2
                e[:, 1] = np.maximum(e[:, 1], .004)
                C.append(e)
                lad.append(u_(np.cross(d, rng.normal(0, 1, 3))))
                W.append((.0062 if lav else .0075) * esc * rng.uniform(.75, 1.3))
                N.append(u_(D[i] + (0, .35, 0)))
                F.append(fase[i])
        C, lad, W, N, F = (np.array(v) for v in (C, lad, W, N, F))

        def at(X, t_):
            w, v = np.zeros(X.shape), np.zeros(X.shape[:-1] + (2,))
            w[..., 1], w[..., 2] = .22 * np.clip(X[..., 1] / H, 0, 1) ** 1.5, .35 * t_[None, :, None]
            d = np.linalg.norm(X / (R, H, R), axis=-1)
            v[..., 0], v[..., 1] = F[:, None, None], np.clip(.10 + .85 * (d - .30), .22, 1)
            return w, v
        return M.cinta('brizna_seca', C, lad, W, None, at, lambda X: np.broadcast_to(N[:, None, None], X.shape) + 0.0, pie=.7)
    l0, l1 = [capa(1.0, 1, 2)], [capa(2.6, 4, 1)]
    if lav:                                                         # varas secas con su espiga
        n = 26
        g, rr = rng.uniform(0, 6.283, n), np.sqrt(rng.random(n))
        b = np.stack([np.cos(g) * rr * R * .7, np.full(n, H * .55), np.sin(g) * rr * R * .7], 1)
        d = u_(np.stack([np.cos(g) * rr * .55, np.full(n, 1.0), np.sin(g) * rr * .55], 1) + rng.normal(0, .10, (n, 3)))
        l = rng.uniform(.20, .36, n)
        q = np.linspace(0, 1, 3)
        C = b[:, None] + d[:, None] * (l[:, None] * q)[..., None]
        W0 = lambda X, t_: (np.stack([0 * X[..., 0], .5 * np.clip(X[..., 1] / .7, 0, 1) ** 1.5, 0 * X[..., 0]], -1), np.stack([np.broadcast_to((g / 6.283)[:, None, None], X.shape[:-1]), np.full(X.shape[:-1], .9)], -1))  # noqa: E731
        nor = lambda X: u_(np.broadcast_to((0, 1.0, 0), X.shape) + d[:, None, None] * .4)  # noqa: E731
        lad = u_(np.cross(d, rng.normal(0, 1, (n, 3))))
        v = M.cinta('brizna_seca', C, lad, np.full(n, .0042), None, W0, nor, pie=1, punta=.8)
        l0.append(v)
        for k in range(3):                                          # espiga: tres pares de tiras cortas cruzadas
            p = C[:, -1] + d * (.012 * k - .004)
            E = p[:, None] + d[:, None] * (np.full(n, .034)[:, None] * q)[..., None]
            l0.append(M.cinta('brizna_seca', E, u_(np.cross(d, rng.normal(0, 1, (n, 3)))), np.full(n, .0125), None, W0, nor, pie=.5))
    fo = dict(M.FOLLAJE, tone=.35, wrap=.42, transK=.55, rough=1.0)
    P.SALIDA = SALIDA
    e = P.escribe(pid, [dict(hojas=P.junta(l0)), dict(hojas=P.junta(l1))], None, dict(surface='grass', wind=1, lod_dist=9, foliage='mp_costa'), fo)
    f = os.path.join(SALIDA, pid + '.glb')                          # el gris verdoso va en el color base: el atlas es el de siempre
    d = open(f, 'rb').read()
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + n])
    for m in j['materials']:
        m['pbrMetallicRoughness']['baseColorFactor'] = [.50, .70, .86, 1.0] if lav else [.74, .93, 1.0, 1.0]
        m['name'] = pid
    t = json.dumps(j, separators=(',', ':')).encode()
    t += b' ' * (-len(t) % 4)
    d = struct.pack('<4sII', b'glTF', 2, 20 + len(t) + len(d) - 20 - n) + struct.pack('<I4s', len(t), b'JSON') + t + d[20 + n:]
    with open(f + '.tmp~', 'wb') as h:
        h.write(d)
    os.replace(f + '.tmp~', f)
    e['materials'] = [pid]
    e['notes'] = ('Lavanda en febrero, 0,6 m: sin flor, con varas secas.' if lav else 'Santolina, 0,35 m: bola apretada gris plata.') + ' Sin colisión.'
    return e


import costa_temporal as TEM  # noqa: E402  (el pino caído)

TEM.SALIDA = SALIDA
MODELOS = {'mp_red_trepa': red_trepa, 'mp_columpio_arco': columpio, 'mp_lavanda': mata, 'mp_santolina': mata, **TEM.MODELOS}

if __name__ == '__main__':
    os.makedirs(SALIDA, exist_ok=True)
    f = os.path.join(SALIDA, 'props_manifest.mas.2.json')
    d = json.load(open(f)) if os.path.exists(f) else {'props': {}}
    a = sys.argv[1:]
    if not a or 'lamina' in a:
        lamina()
    if not a or 'tierra' in a:
        TEM.tierra()
    for i in [v for v in a if v not in ('lamina', 'tierra')] if a else MODELOS:
        d['props'][i] = MODELOS[i](i)
        print(i, {k: d['props'][i].get(k) for k in ('size', 'tris', 'lod1Tris', 'lod2Tris', 'sizeKB')})
    with open(f + '.tmp~', 'w') as h:
        json.dump(d, h, indent=1, ensure_ascii=False)
    os.replace(f + '.tmp~', f)
