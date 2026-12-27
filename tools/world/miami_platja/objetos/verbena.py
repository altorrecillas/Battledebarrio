"""Muebles sueltos de la verbena: palé, pila de palés, mesa larga con mantel de papel, banco y cajón de tablas. Python del sistema, sin Blender.

    python3 -P tools/world/miami_platja/objetos/verbena.py <carpeta de trabajo> <carpeta de salida>

Todos usan el atlas del mobiliario de la costa (mp_mobiliario_*.webp, que el mapa ya carga): solo cuestan su malla. Llevan nodo COL, tres niveles y sombra propia por
vértice. Ejes de Blender al construir (frente en -Y, Z arriba); el GLB sale con Y arriba y el frente a +Z.
"""
import json
import os
import struct
import subprocess
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, '..', '..', '..', '..'))
VPACK = os.path.join(RAIZ, 'tools', 'blender', 'env', 'props', '_vpack.mjs')
MOB = ['mp_mobiliario_color.webp', 'mp_mobiliario_normal.webp', 'mp_mobiliario_orm.webp']
# trozos del atlas (x0, y0, x1, y1 en píxeles de 2048, y hacia abajo) y metros que cubren; la veta va por la y
R = dict(pino=(1040, 1530, 1148, 2036, .16, .75), roble=(100, 1350, 300, 1938, .33, 1.0), blanco=(1380, 390, 1640, 660, .60, .62), galva=(926, 1560, 1018, 2000, .30, .85), negro=(100, 440, 270, 720, .4, .7),
         vidrio=(170, 650, 250, 712, .1, .1), rojo=(1542, 1956, 1564, 1980, .1, .1), gris=(1510, 1540, 1562, 1562, .1, .1), pan=(196, 1380, 220, 1404, .1, .1))


def ejes(P):
    return np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)


class Malla:
    def __init__(self):
        self.P, self.N, self.U, self.A, self.T, self.n = [], [], [], [], [], 0

    def cara(self, q, n, uv, ao):
        self.P += [tuple(p) for p in q]
        self.N += [tuple(n)] * len(q)
        self.U += uv
        self.A += [tuple(a) if isinstance(a, tuple) else (a, a, a) for a in ao]
        self.T += [(self.n, self.n + k, self.n + k + 1) for k in range(1, len(q) - 1)]
        self.n += len(q)

    def caja(self, c, d, que, veta=0, giro=None, r=None, sin='', ao=(.55, 1.0), semilla=0):
        """Caja de centro c y medidas d. veta: eje a lo largo del que va la madera. giro: matriz 3×3. ao: sombra de abajo y de arriba de la pieza."""
        x0, y0, x1, y1, mu, mv = R[que]
        g = np.random.default_rng(int(abs(hash((round(c[0], 3), round(c[1], 3), round(c[2], 3), semilla))) % (1 << 31)))
        c, h, M = np.array(c, float), np.array(d, float) / 2, np.eye(3) if giro is None else giro
        t = g.uniform(.88, 1.0)
        for e in range(3):
            for s in (-1, 1):
                if '-+'[s > 0] + 'xyz'[e] in sin:
                    continue
                a, b_ = [k for k in range(3) if k != e]
                if a == veta:
                    a, b_ = b_, a
                # b_ corre por la veta (si la cara la tiene)
                q, uv = [], []
                w, l = min(1.0, 2 * h[a] / mu), min(1.0, 2 * h[b_] / mv)
                ox, oy = g.uniform(0, 1 - w), g.uniform(0, 1 - l)
                for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = np.zeros(3)
                    p[e], p[a], p[b_] = s * h[e], sa * h[a], sb * h[b_]
                    q.append(c + M @ p)
                    uv.append(((x0 + (x1 - x0) * (ox + w * (sa + 1) / 2)) / 2048, (y0 + (y1 - y0) * (oy + l * (sb + 1) / 2)) / 2048))
                n = M @ (np.eye(3)[e] * s)
                k = [t * (ao[0] if n[2] < -.5 else ao[1] if n[2] > .5 else (ao[0] + ao[1]) / 2)] * 4
                if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), n) < 0:
                    q, uv = q[::-1], uv[::-1]
                self.cara(q, n, uv, k)
        return self

    def torno(self, c, perfil, col, m=8, que='blanco', giro=0.0):
        """Pieza de revolución menuda (vaso, botella, plato): perfil de (radio, altura) de abajo arriba y de fuera adentro. col: tono de 0 a 1 (el juego solo lee la sombra del color de vértice: el color sale del trozo del atlas), o uno por tramo."""
        x0, y0, x1, y1 = R[que][:4]
        for k, ((r0, z0), (r1, z1)) in enumerate(zip(perfil, perfil[1:])):
            q = col[k] if isinstance(col, list) else col
            L = max(1e-6, np.hypot(r1 - r0, z1 - z0))
            for j in range(m):
                a0, a1 = giro + 2 * np.pi * j / m, giro + 2 * np.pi * (j + 1) / m
                u = lambda r, a, z: np.array((c[0] + r * np.cos(a), c[1] + r * np.sin(a), c[2] + z))  # noqa: E731
                P = [u(r0, a0, z0), u(r0, a1, z0), u(r1, a1, z1), u(r1, a0, z1)]
                P = P[:3] if r1 == 0 else [P[0], P[2], P[3]] if r0 == 0 else P
                n = np.array((np.cos((a0 + a1) / 2) * (z1 - z0) / L, np.sin((a0 + a1) / 2) * (z1 - z0) / L, -(r1 - r0) / L))
                if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), n) < 0:
                    P = P[::-1]
                e = .75 + .25 * (z0 > .03)
                self.cara(P, n, [((x0 + (x1 - x0) * (.3 + .2 * (i % 2))) / 2048, (y0 + (y1 - y0) * (.3 + .2 * (i // 2))) / 2048) for i in range(len(P))], [q * e] * len(P))
        return self

    def une(self):
        return [np.array(v, float) for v in (self.P, self.N, self.U, self.A)] + [np.array(self.T, int)]


def gz(a):
    c, s = np.cos(a), np.sin(a)
    return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1.0)))


def gx(a):
    c, s = np.cos(a), np.sin(a)
    return np.array(((1.0, 0, 0), (0, c, -s), (0, s, c)))


def pale(M, z, nivel, giro=0.0, dx=0.0, dy=0.0, s=0):
    """Un palé de 1,20 × 0,80 × 0,144: tabla de arriba, travesaños, tacos y patines."""
    g = gz(giro)
    en = lambda x, y, h: (g @ np.array((x, y, 0)) + (dx, dy, z + h)).tolist()  # noqa: E731
    r = np.random.default_rng(s + 5)
    if nivel == 2:
        M.caja(en(0, 0, .128), (1.2, .8, .03), 'pino', 0, g)
        M.caja(en(0, 0, .06), (1.18, .78, .10), 'negro', 0, g, sin='+z')
        return
    anchos = (.145, .10, .145, .10, .145) if nivel == 0 else (.145, .22, .22)
    y = np.linspace(-.40 + anchos[0] / 2, .40 - anchos[-1] / 2, len(anchos))
    for k, (yy, w) in enumerate(zip(y, anchos)):
        M.caja(en(r.uniform(-.006, .006), yy, .133), (1.2, w, .022), 'pino', 0, g, ao=(.45, 1.0), semilla=s + k)
    for x in (-.55, 0, .55):
        if nivel == 0:
            M.caja(en(x, 0, .111), (.10, .8, .022), 'pino', 1, g, sin='+z', ao=(.3, .5), semilla=s)
        for yy in (-.35, 0, .35) if nivel == 0 else (-.35, .35):
            M.caja(en(x, yy, .061), (.10, .10, .078), 'pino', 0, g, sin='+z-z', ao=(.45, .7), semilla=s)
    for yy in (-.35, 0, .35):
        M.caja(en(0, yy, .011), (1.2, .10, .022), 'pino', 0, g, ao=(.35, .6), semilla=s)


def palet(n):
    M = Malla()
    pale(M, 0, n)
    return M, [((0, 0, .072), (1.2, .8, .144))]


def pila(n):
    M = Malla()
    r = np.random.default_rng(3)
    for k in range(8):
        pale(M, .144 * k, max(n, 1 if k < 7 else 0), r.uniform(-.05, .05), r.uniform(-.03, .03), r.uniform(-.03, .03), k * 11)
    return M, []


def mesa(n):
    M = Malla()
    M.caja((0, 0, .725), (2.2, .70, .03), 'roble', 0, ao=(.4, .9))
    # mantel de papel, con las puntas caídas y algo levantado
    M.caja((0, 0, .7435), (2.14, .724, .004), 'blanco', 0, sin='-z', ao=(.9, 1.0))
    for s in (-1, 1):                                                          # faldón de una pieza, en tres tramos que se abren un poco más o menos
        q0 = [(x, s * .362, .7455) for x in ((-1.07, 1.07) if n else (-1.07, -.36, .36, 1.07))]
        q1 = [(x * (1 if n else 1.0 + .004 * k), s * (.374 + .016 * (k % 2)), .585 + .012 * ((k * 5 + s) % 3)) for k, (x, _, _) in enumerate(q0)]
        for k in range(len(q0) - 1):
            P = [q0[k], q0[k + 1], q1[k + 1], q1[k]]
            for o, m in ((s, 0.0), (-s, -.003)):
                x0, y0, x1, y1 = R['blanco'][:4]
                T = [((x0 + (x1 - x0) * (.1 + .8 * u)) / 2048, (y0 + (y1 - y0) * (.2 + .25 * v)) / 2048) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                q = [np.array(p) + (0, s * m, 0) for p in P]
                if np.cross(q[1] - q[0], q[2] - q[0])[1] * o < 0:
                    q, T = [q[i] for i in (0, 3, 2, 1)], [T[i] for i in (0, 3, 2, 1)]   # la misma diagonal en las dos caras: el paño está alabeado y si no se cruzan
                M.cara(q, (0, o * .995, 0), T, [.95, .95, .82, .82] if o == s else [.5] * 4)
    if n < 2:                                                                  # lo que ha quedado encima: vasos de papel, botellas, platos con migas de coca y servilletas
        g, z, m = np.random.default_rng(12), .7455, 9 if n == 0 else 5
        for x, y, q in ((-.62, .10, 'blanco'), (-.40, -.20, 'rojo'), (.18, .22, 'blanco'), (.30, .15, 'rojo'), (.80, -.12, 'blanco')):
            M.torno((x, y, z), [(.026, 0), (.037, .092), (.033, .092), (.026, .05), (0, .05)] if n == 0 else [(.026, 0), (.037, .092), (0, .09)], .97, m, q)
        for x, y in ((-.50, .06), (.24, -.02), (.33, -.06)):
            M.torno((x, y, z), [(.031, 0), (.031, .135), (.012, .185), (.012, .235), (0, .238)], [.9, 1.0, 1.0, .6], m, 'vidrio')
        for x, y in ((-.80, -.17), (.05, -.20), (.60, .17)):
            M.torno((x, y, z), [(.075, .001), (.108, .012), (.078, .006), (0, .005)] if n == 0 else [(.075, .001), (.108, .012), (0, .006)], 1.0, m)
            if n == 0:
                M.caja((x + g.uniform(-.02, .02), y + g.uniform(-.02, .02), z + .017), (.07, .045, .020), 'pan', 0, gz(g.uniform(0, 3)), sin='-z', ao=(.7, 1.0))
        for x, y in ((-.20, .12), (.46, -.22), (.93, .20)) if n == 0 else ():
            M.caja((x, y, z + .003), (.12, .11, .004), 'blanco', 0, gz(g.uniform(0, 3)), sin='-z', ao=(.8, 1.0))
    for x in (-.86, .86):                                                      # patas plegables de tubo
        for s in (-1, 1):
            M.caja((x, s * .29, .355), (.028, .028, .71), 'galva', 2, sin='+z', ao=(.6, .8))
        if n < 2:
            M.caja((x, 0, .10), (.024, .56, .024), 'galva', 1)
            M.caja((x, 0, .69), (.03, .60, .03), 'galva', 1, sin='+z')
            t = np.arctan2(.46, .42)
            q = np.array(((np.cos(t), 0, np.sin(t)), (0, 1.0, 0), (-np.sin(t), 0, np.cos(t)))) if x < 0 else np.array(((np.cos(t), 0, -np.sin(t)), (0, 1.0, 0), (np.sin(t), 0, np.cos(t))))
            M.caja((x * .74, 0, .49), (.56, .022, .022), 'galva', 0, q)
    return M, [((0, 0, .372), (2.2, .72, .745))]


def banc(n):
    M = Malla()
    M.caja((0, 0, .445), (2.2, .25, .03), 'roble', 0, ao=(.4, 1.0))
    for x in (-.86, .86):
        for s in (-1, 1):
            M.caja((x, s * .095, .215), (.026, .026, .43), 'galva', 2, sin='+z', ao=(.6, .8))
        if n < 2:
            M.caja((x, 0, .09), (.022, .18, .022), 'galva', 1)
    return M, [((0, 0, .23), (2.2, .25, .46))]


def caixo(n):
    """Cajón de feriante de 60 × 40 × 32, de tablas con cantoneras."""
    M = Malla()
    if n == 2:
        M.caja((0, 0, .16), (.60, .40, .32), 'pino', 0)
        return M, []
    for s in (-1, 1):
        for k, z in enumerate((.055, .160, .265)):
            M.caja((0, s * .192, z), (.60, .016, .096), 'pino', 0, ao=(.6, .95), semilla=k)
            M.caja((s * .292, 0, z), (.016, .368, .096), 'pino', 1, ao=(.6, .95), semilla=k + 4)
        if n == 0:
            for t in (-1, 1):
                M.caja((s * .262, t * .206, .16), (.05, .014, .32), 'pino', 2, ao=(.6, 1.0))
    M.caja((0, 0, .30), (.568, .368, .012), 'pino', 0, sin='-z', ao=(.4, .85))
    M.caja((0, 0, .006), (.58, .38, .012), 'negro', 0, sin='+z')
    return M, [((0, 0, .16), (.60, .42, .32))]


COSAS = dict(
    mp_palet=(palet, 'Palé de madera de 120 × 80', 'wood', (8, 26), 'box'), mp_palet_pila=(pila, 'Pila de ocho palés; sin colisión propia, la pone el mapa', 'wood', (10, 32), None),
    mp_mesa_verbena=(mesa, 'Mesa plegable de verbena de 2,20 m con mantel de papel', 'wood', (10, 30), 'box'), mp_banco_verbena=(banc, 'Banco plegable de verbena de 2,20 m', 'wood', (10, 30), 'box'),
    mp_caixo=(caixo, 'Cajón de tablas de feriante, 60 × 40 × 32 cm', 'wood', (8, 24), 'box'))


def main(tra, sal):
    os.makedirs(tra, exist_ok=True)
    os.makedirs(sal, exist_ok=True)
    F = {}
    for cid, (f, nota, sup, lejos, col) in COSAS.items():
        binario, vistas, acc, nodos, mallas, tris = bytearray(), [], [], [], [], []

        def arreglo(A, comp, tipo, blanco, norm=False, lim=False):
            while len(binario) % 4:
                binario.append(0)
            vistas.append(dict(buffer=0, byteOffset=len(binario), byteLength=A.nbytes, target=blanco))
            binario.extend(A.tobytes())
            a = dict(bufferView=len(vistas) - 1, componentType=comp, count=len(A), type=tipo)
            if norm:
                a['normalized'] = True
            if lim:
                a['min'], a['max'] = [float(q) for q in A.min(0)], [float(q) for q in A.max(0)]
            acc.append(a)
            return len(acc) - 1

        def prim(P, N, T, U=None, A=None):
            at = dict(POSITION=arreglo(ejes(P).astype(np.float32), 5126, 'VEC3', 34962, lim=True), NORMAL=arreglo(ejes(N).astype(np.float32), 5126, 'VEC3', 34962))
            if U is not None:
                at['TEXCOORD_0'] = arreglo(U.astype(np.float32), 5126, 'VEC2', 34962)
                c = np.concatenate([(np.clip(A, 0, 1) * 255 + .5).astype(np.uint8), np.full((len(A), 1), 255, np.uint8)], 1)
                at['COLOR_0'] = arreglo(c, 5121, 'VEC4', 34962, norm=True)
            p = dict(attributes=at, indices=arreglo(T.astype(np.uint16).ravel(), 5123, 'SCALAR', 34963))
            return p | (dict(material=0) if U is not None else {})
        cajas, P0 = None, None
        for n in range(3):
            M, C = f(n)
            cajas = cajas if n else C
            P, N, U, A, T = M.une()
            P0 = P if n == 0 else P0
            mallas.append(dict(name=f'{cid}_LOD{n}', primitives=[prim(P, N, T, U, A)]))
            nodos.append(dict(name=f'{cid}_LOD{n}', mesh=n, extras=dict(surface=sup)))
            tris.append(len(T))
        if cajas:
            M = Malla()
            for c, d in cajas:
                M.caja(c, d, 'negro')
            P, N, _, _, T = M.une()
            mallas.append(dict(name='COL', primitives=[prim(P, N, T)]))
            nodos.append(dict(name='COL', mesh=3, extras=dict(surface=sup, collider=True)))
        hijos = list(range(len(nodos)))
        nodos.append(dict(name=cid, children=hijos, extras=dict(prop=cid, surface=sup, category='street', pivot='bottom', texture_size=2048, lod_dist=lejos[0], lod2_dist=lejos[1])))
        while len(binario) % 4:
            binario.append(0)
        J = dict(asset=dict(version='2.0', generator='verbena.py'), extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'], scene=0, scenes=[dict(nodes=[len(nodos) - 1])], nodes=nodos, meshes=mallas,
                 materials=[dict(name='mp_mobiliario', pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2)), normalTexture=dict(index=1), occlusionTexture=dict(index=2))],
                 textures=[dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=i))) for i in range(3)], images=[dict(uri=u, mimeType='image/webp', name=u[:-5]) for u in MOB],
                 samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], accessors=acc, bufferViews=vistas, buffers=[dict(byteLength=len(binario))])
        j = json.dumps(J, separators=(',', ':'), ensure_ascii=False).encode()
        j += b' ' * (-len(j) % 4)
        crudo, fin = os.path.join(tra, cid + '.crudo.glb'), os.path.join(sal, cid + '.glb')
        with open(crudo, 'wb') as s:
            s.write(struct.pack('<III', 0x46546C67, 2, 20 + len(j) + 8 + len(binario)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(binario), 0x004E4942) + binario)
        subprocess.run(['node', VPACK, crudo, fin + '.tmp~', '--quiet'], check=True, cwd=RAIZ)
        os.replace(fin + '.tmp~', fin)
        os.remove(crudo)
        F[cid] = dict(id=cid, file=cid + '.glb', node=cid, size=[round(float(q), 3) for q in np.ptp(ejes(P0), axis=0)], tris=tris[0], sizeKB=max(1, os.path.getsize(fin) // 1024), surface=sup, category='street', collider=col, colliderNode='COL' if col else None,
                      lod1=f'{cid}_LOD1', lod1Tris=tris[1], lod2Tris=tris[2], materials=['mp_mobiliario'], pivot='bottom', notes=nota + '.', meshopt=True)
        print(cid, tris, F[cid]['sizeKB'], 'KB', F[cid]['size'])
    r = os.path.join(sal, 'props_manifest.mas.verbena.json')
    with open(r + '.tmp~', 'w') as s:
        json.dump(dict(props=F), s, ensure_ascii=False, indent=1)
    os.replace(r + '.tmp~', r)


main(*sys.argv[1:3])
