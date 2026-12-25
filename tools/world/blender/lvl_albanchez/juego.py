"""Lo que hace del pueblo un escenario de juego: salidas, coberturas, zonas de sonda y sonido, cámaras de menú, cierres y minimapa.

Va el último: mira los colisores y objetos que han puesto los demás módulos y busca sitio libre entre ellos.
Minimapa suelto:  python3 -P tools/world/blender/lvl_albanchez/juego.py --minimapa salida.png
"""
import json
import math
import os
import struct
import subprocess
import sys

import numpy as np

if __package__:
    from . import base as b
else:                                                 # como programa: solo dibuja el minimapa
    sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')]
    from lvl_albanchez import base as b

MINIMAPA = (-110.0, -140.0, 110.0, 140.0)
CENTRO = (-2.0, 10.0)
CENTRO_CALLE = (-1.5, 9.0)                            # en medio de la Cuesta de los Caños

# sitios de salida (x, z): se afinan solos al hueco más holgado de alrededor. Los tres primeros de cada equipo, los de partida
SALIDAS_A = [(-17.0, -53.0), (10.0, -36.0), (-31.0, -76.0), (-35.0, -42.0), (-1.0, -28.0), (-20.0, -33.0), (-50.0, -67.0), (-25.0, -92.0), (-62.0, -28.0),
             (40.0, -7.0), (3.0, -108.0), (-9.0, -43.0)]
SALIDAS_B = [(-48.0, 67.0), (-14.4, 91.0), (12.0, 91.8), (-62.0, 84.0), (-4.0, 112.5), (-31.0, 119.0), (-50.0, 101.0), (-30.0, 65.5), (10.5, 102.0),
             (-79.0, 109.5), (-66.0, 119.0), (21.5, 121.4)]
SALIDAS_T = [(47.0, 2.0), (14.0, 26.0), (30.0, 41.0), (42.0, 60.0), (78.5, 62.0), (77.0, 104.0), (-39.0, 27.0), (-25.0, -14.0), (-9.5, 37.0), (-33.0, -41.0),
             (-52.0, 76.0), (-71.0, 0.0), (33.0, -4.0), (22.0, 13.0), (-31.0, -76.0), (-49.0, 116.6), (45.0, 92.0), (-7.0, 6.0), (62.0, 34.0), (-14.0, -47.0)]

CAMARAS = [  # (desde, hasta, mira): x, z, metros sobre el suelo. El menú empieza por la primera
    ((-73.0, 68.5, 2.2), (-61.0, 65.4, 2.8), (-46.0, 95.0, 6.0)),            # la plaza con la torre al fondo
    ((-26.0, -70.0, 1.8), (-22.8, -66.4, 2.1), (-7.0, -38.0, 5.5)),          # la Cuesta de los Caños vista desde la carretera
    ((-6.8, 27.0, 2.0), (-3.6, 16.0, 2.0), (1.6, -17.0, 0.6)),                  # la Cuesta hacia abajo
    ((2.9, -23.0, 1.7), (1.2, -22.1, 1.8), (-12.1, -14.7, 1.9)),             # la escalinata desde abajo
    ((-44.3, 91.8, 1.7), (-45.0, 93.6, 1.8), (-41.0, 101.0, 2.6)),           # la portada y el jardín de la iglesia
]


# ------------------------------------------------------------------------------------------------ sitio libre
_col = {}


def caja_kit(pid, kit):
    """Caja que de verdad choca en un objeto del kit (x0, y0, z0, x1, y1, z1), o None si se atraviesa: en un árbol, el tronco."""
    if pid not in _col:
        q, c = kit.get(pid) or {}, None
        if q.get('collider') and q.get('size'):
            w, h, f = q['size']
            c = (-w / 2, 0.0, -f / 2, w / 2, h, f / 2)
            if q['collider'] == 'mesh':
                try:
                    with open(os.path.join(b.RAIZ, 'public', 'assets', 'env', 'props', q.get('file') or f'{pid}.glb'), 'rb') as g:
                        g.read(12)
                        j = json.loads(g.read(struct.unpack('<II', g.read(8))[0]))
                    a = [j['accessors'][r['attributes']['POSITION']] for o in j['nodes'] if o.get('name', '').startswith('COL') and 'mesh' in o
                         for r in j['meshes'][o['mesh']]['primitives']]
                    c = tuple(min(r['min'][i] for r in a) for i in range(3)) + tuple(max(r['max'][i] for r in a) for i in range(3))
                except (OSError, ValueError, KeyError, struct.error):
                    pass
        _col[pid] = c
    return _col[pid]


class Sitio:
    """Obstáculos de todo el nivel en planta, con su banda de cotas, y distancia a ellos."""

    def __init__(self, B, ctx):
        self.D = D = ctx.datos
        seg = [(*a, *c, -99.0, 99.0) for p in D.partes() if p.en_zona for r in p.anillos for a, c in zip(r, r[1:] + r[:1])]
        for q in B.colliders:
            if q.get('solid') is False:
                continue
            if q['kind'] == 'tris':
                for t in q['tris']:
                    self._tri(seg, t)
            else:
                if q['kind'] == 'box':
                    c, s, y = [(m + n) / 2 for m, n in zip(q['min'], q['max'])], [n - m for m, n in zip(q['min'], q['max'])], 0.0
                else:                                  # la caja girada lleva la cota de su base, no la del centro
                    s, y = q['size'], q.get('yaw', 0.0)
                    c = (q['center'][0], q['center'][1] + s[1] / 2, q['center'][2])
                self._caja(seg, c[0], c[2], s[0], s[2], y, c[1] - s[1] / 2, c[1] + s[1] / 2)
        kit = getattr(B, 'kit', None) or {}
        for p in ctx.props:
            if p.get('kind') != 'kit':
                continue
            c = caja_kit(p['id'], kit)
            if not c:
                continue
            k, q, y = p.get('scale', 1.0), p['pos'], p.get('yaw', 0.0)
            if (c[4] - c[1]) * k > 0.12:
                u, w = (c[0] + c[3]) / 2 * k, (c[2] + c[5]) / 2 * k
                self._caja(seg, q[0] + u * math.cos(y) + w * math.sin(y), q[2] - u * math.sin(y) + w * math.cos(y), (c[3] - c[0]) * k, (c[5] - c[2]) * k, y,
                           q[1] + c[1] * k, q[1] + c[4] * k)
        self.S = np.array(seg, float)
        self.terreno = getattr(ctx, 'terreno', None)
        self._raster()
        for m in getattr(self.terreno, 'mesetas', ()):
            (nx, nz), f, w = m['normal'], m['fondo'], m['largo']
            c = (m['x'] + nx * f / 2, m['z'] + nz * f / 2)
            self.caja(c[0], c[1], w, f, 0.0, -99, 99, normal=(nx, nz))

    @staticmethod
    def _tri(seg, t):
        a, bb, c = t
        u, v = [bb[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        L = math.sqrt(sum(k * k for k in n))
        if L < 1e-9 or abs(n[1]) / L > 0.6:
            return
        p, q = max(((a, bb), (bb, c), (c, a)), key=lambda e: math.hypot(e[0][0] - e[1][0], e[0][2] - e[1][2]))
        seg.append((p[0], p[2], q[0], q[2], min(a[1], bb[1], c[1]), max(a[1], bb[1], c[1])))

    @staticmethod
    def _caja(seg, x, z, w, f, yaw, y0, y1):
        c, s = math.cos(yaw), math.sin(yaw)
        P = [(x + u * w / 2 * c + v * f / 2 * s, z - u * w / 2 * s + v * f / 2 * c) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        seg += [(*p, *q, y0, y1) for p, q in zip(P, P[1:] + P[:1])]

    def caja(self, x, z, w, f, yaw, y0, y1, normal=None):
        """Añade un estorbo; con `normal`, w va a lo largo de la pared y f en la dirección de la normal."""
        seg = []
        if normal:
            nx, nz = normal
            P = [(x - nz * u * w / 2 + nx * v * f / 2, z + nx * u * w / 2 + nz * v * f / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            seg = [(*p, *q, y0, y1) for p, q in zip(P, P[1:] + P[:1])]
        else:
            self._caja(seg, x, z, w, f, yaw, y0, y1)
        self.S = np.concatenate([self.S, np.array(seg, float)])

    def _activos(self, x, z, r, y, alto=(0.40, 1.75)):
        S = self.S
        m = (np.maximum(S[:, 0], S[:, 2]) > x - r) & (np.minimum(S[:, 0], S[:, 2]) < x + r) & (np.maximum(S[:, 1], S[:, 3]) > z - r) & \
            (np.minimum(S[:, 1], S[:, 3]) < z + r) & (S[:, 5] > y + alto[0]) & (S[:, 4] < y + alto[1])
        return S[m]

    def holgura(self, x, z, y=None, tope=4.0):
        """metros libres alrededor de un punto."""
        y = self.y_(x, z) if y is None else y
        S = self._activos(x, z, tope, y)
        if not len(S):
            return tope
        dx, dz = S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]
        t = np.clip(((x - S[:, 0]) * dx + (z - S[:, 1]) * dz) / np.maximum(dx * dx + dz * dz, 1e-12), 0, 1)
        return min(tope, float(np.sqrt(((x - S[:, 0] - t * dx) ** 2 + (z - S[:, 1] - t * dz) ** 2).min())))

    def libre(self, x, z, dx, dz, tope=40.0, alto=(0.9, 1.7)):
        """metros sin estorbos en una dirección, a la altura de los ojos y siguiendo la cuesta."""
        y = self.y_(x, z)
        S = self._activos(x + dx * tope / 2, z + dz * tope / 2, tope / 2 + 1, y - 6, (0, 14))
        if not len(S):
            return tope
        ex, ez = S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]
        ox, oz = x - S[:, 0], z - S[:, 1]
        den = dx * ez - dz * ex
        with np.errstate(divide='ignore', invalid='ignore'):
            t, w = (-ox * ez + oz * ex) / den, (-ox * dz + oz * dx) / den
        ok = np.nonzero((np.abs(den) > 1e-9) & (t > 0) & (w >= 0) & (w <= 1) & (t < tope))[0]
        for i in ok[np.argsort(t[ok])]:
            g = self.y_(x + dx * t[i], z + dz * t[i])
            if S[i, 4] < g + alto[1] and S[i, 5] > g + alto[0]:
                return float(t[i])
        return tope

    NO_PISA = ('patio', 'campo', 'barranco', 'talud')
    RASTER = 0.25

    def _raster(self):
        """Zona y cota del suelo cada 25 cm: consultas rápidas; las cotas que se publican salen de `y`."""
        from . import terreno as Te
        x0, z0, x1, z1 = self.D.ZONA
        k = self.RASTER
        self.ox, self.oz = x0 - 4, z0 - 4
        X, Z = np.meshgrid(np.arange(self.ox, x1 + 4, k), np.arange(self.oz, z1 + 4, k))
        self.H, self.Q = np.full(X.shape, np.nan), np.full(X.shape, -1, int)
        self.nombres = []
        T = self.terreno
        if T is not None:
            L = [(q.id, q.tipo, q.z.anillos, T.cota) for q in T.zonas]
            L += [(z.id, z.tipo, z.anillos, self.D.altura_zona) for z in self.D.zonas_suelo(campo=True) if z.id in T.reservadas]
        else:
            L = [(z.id, z.tipo, z.anillos, self.D.altura_zona) for z in self.D.zonas_suelo(campo=True) if z.tipo != 'muro']
        for zid, tipo, an, cota in L:
            c = Te.Suelo._caja(an[0])
            i0, i1 = max(0, int((c[0] - self.ox) / k)), min(X.shape[1], int((c[2] - self.ox) / k) + 2)
            j0, j1 = max(0, int((c[1] - self.oz) / k)), min(X.shape[0], int((c[3] - self.oz) / k) + 2)
            if i0 >= i1 or j0 >= j1:
                continue
            x, z = X[j0:j1, i0:i1].ravel(), Z[j0:j1, i0:i1].ravel()
            m = b.dentro_anillos(an, x, z)
            if not m.any():
                continue
            jj, ii = np.nonzero(m.reshape(j1 - j0, i1 - i0))
            self.H[jj + j0, ii + i0] = cota(zid, x[m], z[m])
            self.Q[jj + j0, ii + i0] = len(self.nombres)
            self.nombres.append((zid, tipo))

    def _celda(self, x, z):
        i, j = int(round((x - self.ox) / self.RASTER)), int(round((z - self.oz) / self.RASTER))
        return (j, i) if 0 <= i < self.Q.shape[1] and 0 <= j < self.Q.shape[0] else None

    def zona(self, x, z):
        """(id, tipo) de la zona de suelo que hay en un punto, o None."""
        c = self._celda(x, z)
        return self.nombres[self.Q[c]] if c and self.Q[c] >= 0 else None

    def alcance(self, x, z):
        """Marca lo que se puede pisar andando desde (x, z): inunda la rejilla sin cruzar estorbos ni saltos de más de medio metro."""
        k, (nj, ni) = self.RASTER, self.H.shape
        tapa = np.isnan(self.H)
        for p0, q0, p1, q1, y0, y1 in self.S:
            n = max(2, int(max(abs(p1 - p0), abs(q1 - q0)) / (k * .6)) + 2)
            i = np.round((np.linspace(p0, p1, n) - self.ox) / k).astype(int)
            j = np.round((np.linspace(q0, q1, n) - self.oz) / k).astype(int)
            ok = (i >= 0) & (i < ni) & (j >= 0) & (j < nj)
            i, j = i[ok], j[ok]
            h = self.H[j, i]
            m = ~np.isnan(h) & (y1 > h + .45) & (y0 < h + 1.7)
            tapa[j[m], i[m]] = True
        ancha = tapa.copy()                           # el cuerpo ocupa: una celda más en cruz
        ancha[1:] |= tapa[:-1]
        ancha[:-1] |= tapa[1:]
        ancha[:, 1:] |= tapa[:, :-1]
        ancha[:, :-1] |= tapa[:, 1:]
        H = np.where(ancha, np.nan, self.H).tolist()
        c = self._celda(x, z)
        visto = np.zeros((nj, ni), bool)
        V = visto.tolist()
        pila = [c]
        V[c[0]][c[1]] = True
        while pila:
            j, i = pila.pop()
            h = H[j][i]
            for a, e in ((j + 1, i), (j - 1, i), (j, i + 1), (j, i - 1)):
                if 0 <= a < nj and 0 <= e < ni and not V[a][e]:
                    g = H[a][e]
                    if g == g and abs(g - h) < .42:
                        V[a][e] = True
                        pila.append((a, e))
        self.V = np.array(V)

    def llega(self, x, z):
        """¿se llega andando a menos de 35 cm de aquí?"""
        c = self._celda(x, z)
        return bool(c and self.V[max(0, c[0] - 1):c[0] + 2, max(0, c[1] - 1):c[1] + 2].any())

    def y_(self, x, z):
        """cota aproximada (±5 cm)."""
        c = self._celda(x, z)
        h = self.H[c] if c else math.nan
        return float(h) if h == h else float(self.D.altura(x, z))

    def y(self, x, z):
        q = self.zona(x, z)
        if q is None:
            return float(self.D.altura(x, z))
        f = self.terreno.cota if self.terreno is not None and q[0] in self.terreno.por_id else self.D.altura_zona
        return float(f(q[0], np.array([x]), np.array([z]))[0])

    def pendiente(self, x, z, d=0.5):
        g = [self.y_(x + d, z) - self.y_(x - d, z), self.y_(x, z + d) - self.y_(x, z - d)]
        return math.hypot(*g) / (2 * d)

    def pisable(self, x, z):
        q = self.zona(x, z)
        return q is not None and q[1] not in self.NO_PISA and not q[0].startswith(('graderio', 'escalinata', 'foso', 'pie_muro', 'ladera', 'rambla_molinos', 'ribazo'))


# ------------------------------------------------------------------------------------------------ salidas
def salidas(S, ctx):
    out, usados = dict(A=[], B=[], FFA=[]), []
    x0, z0, x1, z1 = S.D.ZONA

    def pon(lado, x, z, hacia, r=3.5):
        mejor = None
        for i in range(-int(r / .3), int(r / .3) + 1):
            for j in range(-int(r / .3), int(r / .3) + 1):
                p, q = x + i * .3, z + j * .3
                d = math.hypot(i, j) * .3
                if d > r or not (x0 + 2 < p < x1 - 2 and z0 + 2 < q < z1 - 2) or not S.pisable(p, q) or not S.llega(p, q):
                    continue
                if any(math.dist((p, q), u) < 2.4 for u in usados):
                    continue
                h = S.holgura(p, q, None, 2.2)
                if h < 0.95:
                    continue
                g = S.pendiente(p, q)
                if g > .25:
                    continue
                v = min(h, 1.8) - 3.0 * max(0.0, g - .08) - .10 * d
                if mejor is None or v > mejor[0]:
                    mejor = (v, p, q, h)
        if mejor is None:
            return False
        _, p, q, h = mejor
        y = S.y(p, q)
        obj = math.atan2(hacia[0] - p, hacia[1] - q)
        yaw, vm = 0.0, -1
        for k in range(48):
            g = 2 * math.pi * k / 48
            dx, dz = -math.sin(g), -math.cos(g)
            L = min(S.libre(p, q, dx, dz), S.libre(p + dz * .3, q - dx * .3, dx, dz), S.libre(p - dz * .3, q + dx * .3, dx, dz))
            v = min(L, 26.0) * (.72 + .28 * math.cos(math.atan2(dx, dz) - obj))
            if v > vm:
                vm, yaw, lm = v, g, L
        out[lado].append(dict(p=[round(p, 2), round(y, 3), round(q, 2)], yaw=round(yaw, 4)))
        usados.append((p, q))
        S.datos_salidas.append((lado, len(out[lado]) - 1, round(h, 2), round(S.pendiente(p, q) * 100), round(lm, 1)))
        return True

    S.datos_salidas = []
    for lado, lista in (('A', SALIDAS_A), ('B', SALIDAS_B)):
        for x, z in lista:
            if not pon(lado, x, z, CENTRO):
                print(f'[juego] salida {lado} sin sitio cerca de {x}, {z}')
    for x, z in SALIDAS_T:
        if len(out['FFA']) < 16 and not pon('FFA', x, z, CENTRO):
            print(f'[juego] salida suelta sin sitio cerca de {x}, {z}')
    return out


# ------------------------------------------------------------------------------------------------ coberturas
def coberturas(S, ctx):
    D = S.D
    x0, z0, x1, z1 = D.ZONA
    puestos = []

    def pon(x, z, nx, nz, h, sep=2.2):
        if not (x0 + 1 < x < x1 - 1 and z0 + 1 < z < z1 - 1) or not S.pisable(x, z) or not S.llega(x, z):
            return False
        if any(math.dist((x, z), q[:2]) < sep and q[2] * nx + q[3] * nz > .5 for q in puestos) or S.holgura(x, z, None, 1.0) < .40:
            return False
        ctx.cover.append(dict(p=[round(x, 2), round(S.y(x, z), 2), round(z, 2)], n=[round(nx, 3), 0.0, round(nz, 3)], h=round(h, 2)))
        puestos.append((x, z, nx, nz))
        return True
    # esquinas de casas que asoman a dos calles
    esq = {}
    for a in D.aristas():
        if a.tipo == 'calle' and a.anillo == 0 and a.largo > 1.2:
            for q, s in ((a.a, 0), (a.b, 1)):
                esq.setdefault((round(q[0], 1), round(q[1], 1)), []).append((a, s))
    for q, l in sorted(esq.items()):
        if len(l) != 2:
            continue
        (a, sa), (c, sc) = l
        if a.normal[0] * c.normal[0] + a.normal[1] * c.normal[1] > .35:
            continue
        for e, s, o in ((a, sa, c), (c, sc, a)):
            p, m = (e.a, e.b) if s == 0 else (e.b, e.a)
            t = ((m[0] - p[0]) / e.largo, (m[1] - p[1]) / e.largo)
            if t[0] * o.normal[0] + t[1] * o.normal[1] > 0:       # esquina entrante: no tapa nada
                continue
            pon(p[0] + t[0] * .5 + e.normal[0] * .52, p[1] + t[1] * .5 + e.normal[1] * .52, *e.normal, 1.9, 4.0)
    n1 = len(puestos)
    # muretes y pretiles por los que se asoma uno
    for m in getattr(S.terreno, 'muros', ()):
        eje, top = m['eje'], m['top']
        for i in range(len(eje) - 1):
            p, q = eje[i], eje[i + 1]
            L = math.dist(p, q)
            if L < 1.0:
                continue
            nx, nz = (q[1] - p[1]) / L, -(q[0] - p[0]) / L
            for k in range(max(1, int(L / 3.2))):
                f = (k + .5) / max(1, int(L / 3.2))
                x, z, t = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, top[i] + (top[i + 1] - top[i]) * f
                for s, d in ((1, m['d0']), (-1, m['d1'])):
                    X, Z = x + nx * (d + s * .5), z + nz * (d + s * .5)
                    if S.pisable(X, Z) and .75 < t - S.y_(X, Z) < 1.75:
                        pon(X, Z, nx * s, nz * s, t - S.y(X, Z), 3.0)
    n2 = len(puestos)
    # objetos grandes: coches, contenedores, obra
    kit = getattr(ctx, 'kit', None) or {}
    cosas = [(x, z, y, s, 1.0) for x, z, y, s in getattr(S, 'bultos', ())]
    for p in list(ctx.props):
        s = (kit.get(p.get('id')) or {}).get('size')
        if not s or s[1] * p.get('scale', 1) < .75 or max(s[0], s[2]) < 1.1 or 'tree' in p['id'] or 'shrub' in p['id'] or p['id'].startswith(('agave', 'prickly', 'esparto', 'bougain', 'grapevine', 'parasol')):
            continue
        cosas.append((p['pos'][0], p['pos'][2], p.get('yaw', 0.0), s, p.get('scale', 1.0)))
    for x, z, y, s, k in cosas:
        ejes = ((math.cos(y), -math.sin(y), s[0]), (math.sin(y), math.cos(y), s[2]))
        for (ux, uz, w), (vx, vz, _) in (ejes, ejes[::-1]):
            for g in (1, -1):
                for l in (0, .14, -.14, .28, -.28):   # detrás de lo que va pegado a la pared hay que ponerse un poco hacia fuera
                    if pon(x + ux * g * (w * k / 2 + .52) + vx * l, z + uz * g * (w * k / 2 + .52) + vz * l, ux * g, uz * g, s[1] * k, 1.6):
                        break
    print(f'[juego] {len(puestos)} coberturas: {n1} esquinas, {n2 - n1} muretes, {len(puestos) - n2} objetos')


# ------------------------------------------------------------------------------------------------ zonas, sondas y sonido
def zonas(S, B, ctx):
    D = S.D
    x0, z0, x1, z1 = D.ZONA
    T, n = D.tramos(), 0
    LARGO = 36.0
    for tid, t in T.items():
        if tid in ('carretera_so', 'pista_sur', 'glorieta', 'beneficiado') or t.largo < 7:
            continue
        plaza = float(np.median(t.ancho)) > 9.5
        k = max(1, int(t.largo / (LARGO * (1.4 if plaza else 1)) + .5))
        for i in range(k):
            m = (np.asarray(t.s) >= t.largo * i / k - .6) & (np.asarray(t.s) <= t.largo * (i + 1) / k + .6)
            e = np.array(t.eje)[m]
            if len(e) < 3:
                continue
            e2 = e[(e[:, 0] > x0) & (e[:, 0] < x1) & (e[:, 1] > z0) & (e[:, 1] < z1)]
            if len(e2) < 3:
                continue
            d = np.gradient(e2[:, :2], axis=0)
            d /= np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
            M = np.nonzero(m)[0][(e[:, 0] > x0) & (e[:, 0] < x1) & (e[:, 1] > z0) & (e[:, 1] < z1)]
            iz, de = np.minimum(np.asarray(t.izq)[M], 14.0), np.minimum(np.asarray(t.der)[M], 14.0)
            L = np.stack([d[:, 1], -d[:, 0]], 1)
            P = np.concatenate([e2[:, :2] + L * iz[:, None], e2[:, :2] - L * de[:, None]])
            c = e2[len(e2) // 2]
            if any(math.dist(c[:2], (r['probe'][0], r['probe'][2])) < 9 for r in ctx.rooms):
                continue
            y = float(c[2]) + 1.6
            ctx.rooms.append(dict(id=f'{tid}_{i + 1}' if k > 1 else tid, kind='plaza' if plaza else 'street',
                                  min=[round(float(P[:, 0].min()), 2), round(float(e2[:, 2].min()) - .6, 2), round(float(P[:, 1].min()), 2)],
                                  max=[round(float(P[:, 0].max()), 2), round(float(e2[:, 2].max()) + (11.0 if plaza else 7.5), 2), round(float(P[:, 1].max()), 2)],
                                  probe=[round(float(c[0]), 2), round(y, 2), round(float(c[1]), 2)]))
            n += 1
    # sondas de luz para armas y personajes: a lo largo de las calles
    pts = [tuple(p) for p in B.probes]
    for tid, t in T.items():
        s, paso = 3.0, 14.0
        while s < t.largo:
            j = int(np.argmin(np.abs(np.asarray(t.s) - s)))
            e = t.eje[j]
            if x0 < e[0] < x1 and z0 < e[1] < z1 and all(math.dist((e[0], e[1]), (p[0], p[2])) > 9 for p in pts):
                pts.append((round(float(e[0]), 2), round(float(e[2]) + 1.6, 2), round(float(e[1]), 2)))
            s += paso
    B.probes[:] = pts
    print(f'[juego] {n} zonas, {len(pts)} sondas')


def sonidos(S, ctx):
    D = S.D
    ya = {e['sound'] for e in ctx.audio['emitters']}
    y = S.y
    son = ctx.sonido
    if 'amb.fountain' not in ya:
        son('amb.fountain', -35.3, y(-35.3, -83.0) + .8, -84.7, 1.0, 26.0)
        son('amb.fountain', -31.6, y(-32.6, 67.4) + .9, 67.6, .5, 12.0)
    if 'amb.pigeons' not in ya:
        son('amb.pigeons', -52.0, y(-52, 74) + 3.0, 74.0, .6, 24.0)
        son('amb.pigeons', -29.5, y(-38, 92) + 11.0, 103.0, .5, 26.0)
    if 'amb.alb.swallows' not in ya:                  # bucles de verdad: «amb.swifts» es una pasada suelta y repetida suena a disco rayado
        son('amb.alb.swallows', -30.0, y(-38, 92) + 15.0, 101.0, .55, 45.0)
        son('amb.alb.swallows', 6.0, y(0, 30) + 14.0, 34.0, .4, 45.0)
        for x, z in ((-52.0, 69.0), (-33.0, -66.0), (30.0, 20.0)):          # pájaros en los árboles
            son('amb.birds', x, y(x, z) + 4.5, z, .45, 24.0)
    if 'amb.tv' not in ya:                            # televisores tras las persianas
        for x, z in ((-3.4, 24.0), (24.0, 60.5), (-41.5, 33.0), (22.0, 89.0), (52.0, 32.5), (-9.0, -9.0), (-55.0, 97.0)):
            son('amb.tv', x, y(x, z) + 1.6, z, .35, 9.0)
    if 'amb.ac_unit' not in ya:
        n = 0
        for p in ctx.props:
            if p.get('id') == 'ac_unit_01' and n < 12 and p['pos'][1] - y(p['pos'][0], p['pos'][2]) < 9:
                son('amb.ac_unit', p['pos'][0], p['pos'][1] + .3, p['pos'][2], .4, 12.0)
                n += 1


# ------------------------------------------------------------------------------------------------ cierres y trastos de calle
def _borde():
    """Puntos del límite de la zona cada medio metro: (x, z, hacia dentro)."""
    from . import datos as D
    x0, z0, x1, z1 = D.ZONA
    out = []
    for i in range(int((x1 - x0) * 2) + 1):
        out += [((x0 + i * .5, z0), (0, 1)), ((x0 + i * .5, z1), (0, -1))]
    for i in range(int((z1 - z0) * 2) + 1):
        out += [((x0, z0 + i * .5), (1, 0)), ((x1, z0 + i * .5), (-1, 0))]
    return out


def cierres(S, B, ctx):
    """Donde una calle sale de la zona, obra o valla de pared a pared; en el campo, cerca ganadera."""
    T = S.terreno
    S.cierres = []
    if T is None:
        return
    x0, z0, x1, z1 = S.D.ZONA
    dentro = lambda x, z, m=1.2: x0 + m < x < x1 - m and z0 + m < z < z1 - m  # noqa: E731
    for tid, t in S.D.tramos().items():
        n = len(t.eje)
        if n < 4 or tid in ('plaza_n', 'plaza_s', 'plaza_e'):
            continue
        d = np.gradient(np.array(t.eje)[:, :2], axis=0)
        d /= np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
        L = np.stack([d[:, 1], -d[:, 0]], 1)
        e = np.array(t.eje)[:, :2]
        iz, de = e + L * np.asarray(t.izq)[:, None], e - L * np.asarray(t.der)[:, None]
        # en los cruces la anchura se abre hasta la otra calle: ahí manda la normal del tramo
        wi, wd = (np.minimum(np.asarray(w), 1.4 * np.median(w)) for w in (t.izq, t.der))
        vivo = [dentro(*p, 0) for p in e]
        cruces = [i for i in range(1, n) if vivo[i] != vivo[i - 1]]
        if not cruces:
            continue
        # la que cruza el límite de frente se corta justo en él; la que lo cruza al bies, antes de que la parta a lo largo
        i = cruces[0]
        q = np.minimum(np.abs(e[i] - (x0, z0)), np.abs(e[i] - (x1, z1)))
        if abs(d[i][int(q[1] < q[0])]) > .75:
            for i in cruces:
                f = i if not vivo[i] else i - 1       # la primera sección de fuera
                g = f + (1 if not vivo[i] else -1) if dentro(*e[f], -.3) else f
                g = min(max(g, 0), n - 1)
                _corta(S, B, ctx, tid, iz[g], de[g], d[g] if not vivo[i] else -d[g])
            continue
        ok = [dentro(*e[i]) and dentro(*(e[i] + L[i] * wi[i])) and dentro(*(e[i] - L[i] * wd[i])) for i in range(n)]
        total = np.asarray(t.izq) + np.asarray(t.der)

        def estrecho(i, paso):                        # la sección más corta de los tres metros anteriores al límite
            return min((j for j in range(i, i + 4 * paso, paso) if 0 <= j < n and ok[j]), key=lambda j: total[j] + .25 * abs(j - i))
        i = 0
        while i < n:
            if not ok[i]:
                i += 1
                continue
            k = i
            while k + 1 < n and ok[k + 1]:
                k += 1
            if k - i > 2:
                if i > 0:
                    j = estrecho(i, 1)
                    _corta(S, B, ctx, tid, iz[j], de[j], -d[j])
                if k < n - 1:
                    j = estrecho(k, -1)
                    _corta(S, B, ctx, tid, iz[j], de[j], d[j])
            i = k + 1
    lados = {}
    for (x, z), n in _borde():
        q, tipo = S.zona(x + n[0] * .8, z + n[1] * .8) or (None, None)
        k = tipo in ('campo', 'barranco', 'tierra', 'bancal', 'talud', 'jardin') or (tipo == 'patio' and q in T.por_id and T.por_id[q].z.area > 120)
        lados.setdefault(n, []).append((x, z, k))
    for n, P in lados.items():
        i = 0
        while i < len(P):
            j = i
            while j + 1 < len(P) and P[j + 1][2] == P[i][2]:
                j += 1
            if P[i][2] and math.dist(P[i][:2], P[j][:2]) > 1.0:
                _cerca(S, B, P[i][:2], P[j][:2], n)
            i = j + 1


def _corta(S, B, ctx, tid, a, c, fuera):
    """Fila de vallas de obra o new jersey de pared a pared en a-c, y delante lo que la explica. `fuera`: hacia donde sigue la calle."""
    r = b.azar('cierre', tid, round(float(a[0])), round(float(a[1])))
    a, c = np.array(a, float), np.array(c, float)
    largo = float(np.hypot(*(c - a)))
    if largo < 1.0 or any(math.dist((a + c) / 2, q[1]) < 6 for q in S.cierres):
        return
    t, f = (c - a) / largo, np.array(fuera, float)
    yaw = math.atan2(-t[1], t[0])
    en = lambda s, k: tuple(map(float, a + t * s + f * k))  # noqa: E731
    ancho = largo > 6.5
    pieza, paso = ('jersey_barrier_01', 2.2) if ancho else ('fence_panel_01', 3.72)
    m = max(1, int(math.ceil((largo - .3) / paso)))
    esc = min(1.0, max(.72, largo / (m * paso)))
    for i in range(m):
        s = largo / 2 + (i - (m - 1) / 2) * paso * esc
        x, z = en(s, 0)
        ctx.prop(pieza, x, z, yaw + r.uniform(-.03, .03), y=S.y(x, z) - .03, escala=round(esc, 3))      # el letrero, hacia quien llega
    if ancho:                                        # y detrás, valla de obra
        m2 = max(1, int(math.ceil((largo - .3) / 3.72)))
        for i in range(m2):
            x, z = en(largo / 2 + (i - (m2 - 1) / 2) * 3.72, 1.0)
            ctx.prop('fence_panel_01', x, z, yaw, y=S.y(x, z) - .03)
    # plano invisible: nadie se cuela por los lados
    n = max(1, int(largo / 2.5))
    pts, tr = [], []
    for i in range(n + 1):
        x, z = en(-.4 + (largo + .8) * i / n, 0)
        y = S.y(*en(min(max(-.4 + (largo + .8) * i / n, .3), largo - .3), 0))
        pts += [(x, y - .4, z), (x, y + 2.6, z)]
        if i:
            k = 2 * i
            tr += [(k - 2, k, k + 1), (k - 2, k + 1, k - 1), (k - 2, k + 1, k), (k - 2, k - 1, k + 1)]
    b.col_tris(B, pts, tr, 'metal')
    for pid, s, k, g in (('cement_sacks_01', .22, -1.4, .3), ('pallet_wood_01', .78, -1.3, 1.2), ('concrete_mixer_01', .5, 3.0, .6)):
        if largo * min(s, 1 - s) > .75 and (k > 0 or r.random() < .7):
            x, z = en(largo * s, k)
            if S.zona(x, z) and S.holgura(x, z, None, 1.2) > .55:
                ctx.prop(pid, x, z, yaw + g + r.uniform(-.3, .3), y=S.y(x, z) - .01)
    S.cierres.append((tid, tuple(round(float(v), 1) for v in (a + c) / 2), round(largo, 1), pieza))


def _cerca(S, B, a, c, n):
    """Cerca ganadera: postes de madera y dos alambres, medio metro dentro del límite."""
    L = math.dist(a, c)
    k = max(1, int(L / 3.8 + .5))
    P = [(a[0] + (c[0] - a[0]) * i / k + n[0] * .35, a[1] + (c[1] - a[1]) * i / k + n[1] * .35) for i in range(k + 1)]
    Y = [S.y(*p) for p in P]
    r = b.azar('cerca', round(a[0]), round(a[1]))
    for (x, z), y in zip(P, Y):
        h = r.uniform(1.05, 1.25)
        B.obox('alb_madera', (x, y - .3, z), (.08, h + .3, .08), r.uniform(0, 1.5), (.62, .52, .44, 1), 'vc', 'frlkt')
    for h in (.52, 1.0):
        B.tube('steel', [(x, y + h, z) for (x, z), y in zip(P, Y)], .006, seg=3, color=(.30, .27, .24, 1), smooth=False)


# (tramo, s, lado (1 izquierda, -1 derecha), objeto, giro sobre la calle, separación de la pared, apoyo)
COCHE = (2.5, 1.45)                                    # solo dos modelos de coche en todo el pueblo: cada uno son 70 MB de texturas en la gráfica
TRASTOS = [
    ('cuesta', 74, 1, 'scooter_01', 0.12, .55, None), ('cuesta', 118, -1, 'bin_container_green', 1.57, .78, None), ('cuesta', 138, 1, 'planter_concrete_01', 0, .72, None),
    ('cuesta', 172, 1, 'cement_sacks_01', 0.1, .60, None), ('cuesta', 48, -1, 'car_hatch_01', 0, 1.12, COCHE), ('garcia', 22, 1, 'pallet_wood_01', 0.05, .55, None),
    ('garcia', 44, -1, 'scooter_01', 0.1, .5, None), ('parba', 46, -1, 'planter_concrete_01', 0, .7, None),
    ('parba', 68, 1, 'scooter_01', -0.1, .52, None), ('virgen', 22, -1, 'planter_concrete_01', 0, .7, None), ('virgen', 50, 1, 'planter_concrete_01', 0, .7, None),
    ('san_fernando', 34, 1, 'scooter_01', 0.1, .52, None), ('san_fernando', 60, -1, 'cement_sacks_01', 0, .62, None), ('san_gil', 28, -1, 'planter_concrete_01', 0, .7, None),
    ('andalucia', 40, 1, 'car_sedan_01', 0, 1.14, COCHE), ('andalucia', 44, -1, 'scooter_01', 0.1, .5, None), ('puerta_vera', 20, 1, 'car_hatch_01', 0, 1.1, COCHE),
    ('puerta_vera', 44, -1, 'bin_container_yellow', 1.57, .78, None), ('puerta_vera', 70, 1, 'car_hatch_01', 0, 1.1, COCHE), ('real', 12, 1, 'scooter_01', 0, .5, None),
    ('huerta', 40, -1, 'car_hatch_01', 0, 1.2, COCHE), ('huerta', 78, -1, 'car_sedan_01', 0, 1.2, COCHE), ('huerta', 105, 1, 'car_sedan_01', 0, 1.3, COCHE),
    ('huerta', 58, -1, 'car_sedan_01', 0.02, 1.2, COCHE), ('huerta', 20, -1, 'car_hatch_01', -.02, 1.2, COCHE), ('carretera', 30, 1, 'car_sedan_01', 0, 1.2, COCHE),
    ('carretera', 62, -1, 'car_hatch_01', 0.02, 1.2, COCHE),
    ('aparcamiento', 10, 1, 'car_sedan_01', 1.35, 3.0, COCHE), ('aparcamiento', 13, 1, 'car_hatch_01', 1.4, 2.8, COCHE), ('aparcamiento', 19, 1, 'car_hatch_01', 1.38, 2.8, COCHE),
    ('aparcamiento', 34, -1, 'car_sedan_01', 0.05, 1.4, COCHE), ('rambla', 34, 1, 'bin_container_blue', 1.57, .8, None), ('era_norte', 5, 1, 'car_hatch_01', 0.1, 1.3, COCHE),
    ('explanada', 10, 1, 'car_sedan_01', 0.2, 1.4, COCHE), ('explanada', 24, -1, 'cement_sacks_01', 0.3, .8, None), ('mirador', 5, 1, 'planter_concrete_01', 0, 1.0, None),
    # calles estrechas: bultos arrimados a la pared (vida.BULTOS), uno cada 15-20 m por aceras alternas
    ('cuesta', 31, 1, 'maceton', 0, .38, None), ('cuesta', 84, -1, 'cajas', 0, .24, None), ('cuesta', 168, -1, 'maceton', 0, .38, None),
    ('garcia', 52, 1, 'lena', 0, .27, None), ('garcia', 64, -1, 'maceton', 0, .38, None), ('garcia', 30, 1, 'maceton', 0, .38, None),
    ('san_fernando', 42, 1, 'maceton', 0, .38, None), ('san_fernando', 53, -1, 'maceton', 0, .38, None), ('san_fernando', 68, 1, 'lena', 0, .27, None),
    ('parba', 10, 1, 'cajas', 0, .24, None), ('parba', 33, -1, 'maceton', 0, .38, None), ('parba', 78, -1, 'lena', 0, .27, None),
    ('virgen', 10, 1, 'maceton', 0, .38, None), ('virgen', 38, -1, 'lena', 0, .27, None), ('virgen', 62, 1, 'maceton', 0, .38, None),
    ('san_gil', 24, 1, 'maceton', 0, .38, None), ('san_gil', 41, -1, 'cajas', 0, .24, None), ('san_juan', 15, 1, 'maceton', 0, .38, None),
    ('centro', 14, 1, 'maceton', 0, .38, None), ('centro', 36, -1, 'lena', 0, .27, None),
    ('molina', 14, -1, 'lena', 0, .27, None), ('sin_salida', 17, 1, 'maceton', 0, .38, None), ('juan_franco', 32, 1, 'maceton', 0, .38, None),
    ('carretera', 80, 1, 'car_hatch_01', 0, 1.2, COCHE),
    ('carretera', 122, -1, 'car_sedan_01', 0, 1.2, COCHE), ('rampa_este', 20, 1, 'pallet_wood_01', 0, .8, None), ('fuente', 32, 1, 'bidones', 0, .6, None),
]


def trastos(S, B, ctx):
    """Lo que hay arrimado a las paredes y de paso sirve para cubrirse. Deja siempre 1,8 m de paso y no tapa puertas."""
    if S.terreno is None:
        return
    T, kit = S.D.tramos(), getattr(B, 'kit', None) or {}
    from . import terreno_piezas as pz
    from . import vida
    S.bultos = []
    try:
        puertas = [(p['x'], p['z'], p['ancho']) for p in pz.puertas(ctx)]
    except Exception:                                 # noqa: BLE001
        puertas = []
    n, faltan = 0, []
    zx0, zz0, zx1, zz1 = (q + k for q, k in zip(S.D.ZONA, (2.5, 2.5, -2.5, -2.5)))
    for tid, s0, lado, pid, giro, sep, apoyo in TRASTOS:
        if tid not in T or tid in S.terreno.reservadas or pid not in kit and pid not in vida.BULTOS:
            continue
        t, tam, por, sep0 = T[tid], vida.BULTOS.get(pid) or kit[pid]['size'], [], sep
        # primero donde se pidió y alrededor; si no, en la acera de enfrente, y así cada vez más lejos
        for ds, sep, lado in ((q, sep0 + g, l) for d in range(0, 14) for l in (lado, -lado) for q in ((d * 1.5, -d * 1.5) if d else (0,)) for g in (0, .16, .34)):
            i = int(np.argmin(np.abs(np.asarray(t.s) - s0 - ds)))
            i = min(max(i, 1), len(t.eje) - 2)
            d = (t.eje[i + 1][0] - t.eje[i - 1][0], t.eje[i + 1][1] - t.eje[i - 1][1])
            k = math.hypot(*d)
            d = (d[0] / k, d[1] / k)
            w = float(t.izq[i] if lado > 0 else t.der[i])
            m = (d[1] * lado, -d[0] * lado)           # hacia la pared
            x, z = t.eje[i][0] + m[0] * (w - sep), t.eje[i][1] + m[1] * (w - sep)
            yaw = math.atan2(d[0], d[1]) + giro
            ex, ez = abs(math.cos(giro)) * tam[0] / 2 + abs(math.sin(giro)) * tam[2] / 2, abs(math.cos(giro)) * tam[2] / 2 + abs(math.sin(giro)) * tam[0] / 2
            esq = [(x + m[0] * u * ex + d[0] * v * ez, z + m[1] * u * ex + d[1] * v * ez) for u in (-1, 0, 1) for v in (-1, 0, 1)]
            if not (zx0 < x < zx1 and zz0 < z < zz1):
                por.append('fuera')
                continue
            if not all(S.pisable(*p) for p in esq) or min(S.holgura(*p, None, 1.0) for p in esq) < .03:
                por.append('choca')
                continue
            G = np.array([(u * ex, v * ez, S.y(x + m[0] * u * ex + d[0] * v * ez, z + m[1] * u * ex + d[1] * v * ez)) for u in np.linspace(-1, 1, 5) for v in np.linspace(-1, 1, 9)])
            A = np.c_[G[:, :2], np.ones(len(G))]
            pl = np.linalg.lstsq(A, G[:, 2], rcond=None)[0]
            if np.abs(A @ pl - G[:, 2]).max() > .10 or math.hypot(*pl[:2]) > (.21 if apoyo else .30):      # a caballo de un escalón o de un murete
                por.append('desnivel')
                continue
            if any(math.dist((x, z), q[:2]) < ez + q[2] / 2 + .45 for q in puertas) or S.en_paso(x, z):
                por.append('puerta')
                continue
            if float(t.izq[i] + t.der[i]) - sep - ex < 1.85 or \
                    min(S.libre(x - m[0] * (ex + .1) + d[0] * v, z - m[1] * (ex + .1) + d[1] * v, -m[0], -m[1], 4.0, (.3, 1.7)) for v in np.linspace(-ez - 1, ez + 1, 9)) < 1.85:
                por.append('estrecha')
                continue
            if pid in vida.BULTOS:
                vida.bulto(B, ctx, pid, x, z, m, S.y, b.azar('bulto', tid, s0))
                S.bultos.append((x, z, yaw, tam))
            else:
                ctx.prop(pid, x, z, yaw, y=S.y(x, z), apoyo=apoyo, suelo=S.y)
            S.caja(x, z, tam[0], tam[2], yaw, S.y(x, z), S.y(x, z) + tam[1])
            n += 1
            break
        else:
            faltan.append(f'{pid} en {tid} {s0} ({max(set(por), key=por.count)})')
    # pinturas de los noventa: sin esto eran dieciséis coches blancos iguales. None = el blanco de fábrica, que en el pueblo sigue siendo el que más hay
    pinta = [(.40, .43, .46), None, (.20, .018, .016), (.34, .285, .215), None, (.028, .060, .145), (.085, .10, .125), None, (.045, .085, .060), (.02, .02, .022), (.56, .56, .54)]
    for i, c in enumerate(p for p in ctx.props if p['id'].startswith('car_') and 'color' not in p):
        if pinta[i % len(pinta)]:
            c['color'] = list(pinta[i % len(pinta)])
    print(f'[juego] {n} de {len(TRASTOS)} objetos arrimados a las paredes' + (', sin sitio: ' + ', '.join(faltan) if faltan else ''))


def camaras(S, ctx):
    p = lambda q: [round(q[0], 2), round(S.y(q[0], q[1]) + q[2], 2), round(q[1], 2)]  # noqa: E731
    ctx.camaras_menu = []

    def aire(a, c):
        n = max(2, int(math.dist(a[:2], c[:2]) / .25) + 1)
        return min((S.holgura(a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n), round(k / n, 2)) for k in range(n + 1))
    for i, (a, c, m) in enumerate(CAMARAS):              # el travelín no puede atravesar una casa ni rozar un muro: si roza, se aparta lo justo
        h = aire(a, c)
        if h[0] < .6:
            D_ = [(u * .4, w * .4) for u in range(-7, 8) for w in range(-7, 8)]
            la = sorted((math.hypot(*d), (a[0] + d[0], a[1] + d[1], a[2])) for d in D_ if S.holgura(a[0] + d[0], a[1] + d[1]) > .7)[:26]
            lc = sorted((math.hypot(*d), (c[0] + d[0], c[1] + d[1], c[2])) for d in D_ if S.holgura(c[0] + d[0], c[1] + d[1]) > .7)[:26]
            for _, a2, c2 in sorted((da + dc, p_, q_) for da, p_ in la for dc, q_ in lc if math.dist(p_[:2], q_[:2]) > .55 * math.dist(a[:2], c[:2])):
                h2 = aire(a2, c2)
                if h2[0] >= .6:
                    print(f'[juego] cámara de menú {i}: de {tuple(round(v, 1) for v in a2)} a {tuple(round(v, 1) for v in c2)} (antes a {h[0]:.2f} m de un estorbo)')
                    a, c, h = a2, c2, h2
                    break
        ctx.camaras_menu.append(dict(frm=p(a), to=p(c), target=p(m)))
        if h[0] < .5:
            print(f'[juego] aviso: la cámara de menú {i} pasa a {h[0]:.2f} m de un estorbo en el {h[1]:.0%} del recorrido')


# ------------------------------------------------------------------------------------------------ minimapa
def minimapa(ruta, ppm=5, ss=2):
    from PIL import Image, ImageDraw, ImageFilter

    from lvl_albanchez import datos as D
    X0, Z0, X1, Z1 = MINIMAPA
    k = ppm * ss
    im = Image.new('RGBA', (int((X1 - X0) * k), int((Z1 - Z0) * k)), (30, 32, 34, 235))
    d = ImageDraw.Draw(im)
    f = lambda q: ((q[0] - X0) * k, (q[1] - Z0) * k)  # noqa: E731
    col = dict(campo=(62, 58, 46), barranco=(52, 56, 48), patio=(74, 70, 62), adoquin_rojo=(112, 82, 74), adoquin_gris=(104, 102, 100), asfalto=(70, 73, 78), acera=(112, 88, 82),
               hormigon=(100, 99, 95), cemento=(96, 95, 92), losa=(136, 124, 108), tierra=(74, 66, 50), talud=(84, 80, 72), bancal=(82, 74, 54), jardin=(66, 82, 52), canto=(100, 100, 98),
               escalinata=(140, 132, 122))
    Z = [z for z in D.zonas_suelo(campo=True) if z.tipo != 'muro']
    orden = {'campo': 0, 'barranco': 1, 'patio': 2, 'tierra': 2, 'talud': 2, 'bancal': 2}
    for z in sorted(Z, key=lambda z: orden.get(z.tipo, 3)):
        c = col.get(z.tipo, (92, 92, 90))
        if z.id.startswith('carretera_so'):
            c = col['tierra']
        d.polygon([f(p) for p in z.anillos[0]], fill=(*c, 235))
    for e in D.escaleras():
        for p in e.peldanos:
            d.line([f(p.izq1), f(p.der1)], fill=(176, 166, 150, 255), width=ss)
    for m in D.muros():
        if m.tipo != 'tapia' and len(m.pie) > 1:
            d.line([f(p) for p in m.pie], fill=(168, 164, 154, 255), width=int(.45 * k))
    for a in D.arboles():
        x, z = (a['x'], a['z']) if isinstance(a, dict) else (a.x, a.z)
        r = (a.get('r') or a.get('radio') or 1.6) if isinstance(a, dict) else getattr(a, 'radio', getattr(a, 'r', 1.6))
        if X0 < x < X1 and Z0 < z < Z1:
            r = min(3.2, float(r)) * .8
            d.ellipse([*f((x - r, z - r)), *f((x + r, z + r))], fill=(74, 98, 58, 235))
    sombra = Image.new('L', im.size, 0)
    ds = ImageDraw.Draw(sombra)
    P = [p for p in D.partes() if min(q[0] for q in p.anillos[0]) < X1 and max(q[0] for q in p.anillos[0]) > X0]
    for p in P:
        ds.polygon([(x + 1.0 * k, y + 1.0 * k) for x, y in map(f, p.anillos[0])], fill=120)
    im.alpha_composite(Image.merge('RGBA', [Image.new('L', im.size, 0)] * 3 + [sombra.filter(ImageFilter.GaussianBlur(k * .35))]))
    for p in P:
        d.polygon([f(q) for q in p.anillos[0]], fill=(196, 200, 203, 245))
        for h in p.anillos[1:]:
            d.polygon([f(q) for q in h], fill=(*col['patio'], 235))
    for a in D.aristas():
        d.line([f(a.a), f(a.b)], fill=(138, 143, 147, 255) if a.tipo == 'medianera' else (84, 88, 92, 255), width=max(1, ss // 2) if a.tipo == 'medianera' else ss)
    igl = {'2672501WG7227S', '2672407WG7227S'}        # iglesia y ayuntamiento, en cálido: orientan
    for p in P:
        if any(p.id.startswith(r) for r in igl) and p.area > 30:
            d.polygon([f(q) for q in p.anillos[0]], fill=(168, 148, 118, 250), outline=(226, 208, 170, 255))
    x0, z0, x1, z1 = D.ZONA
    fuera = Image.new('RGBA', im.size, (12, 14, 16, 120))
    ImageDraw.Draw(fuera).rectangle([*f((x0, z0)), *f((x1, z1))], fill=(0, 0, 0, 0))
    im.alpha_composite(fuera)
    im = im.resize((im.width // ss, im.height // ss), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    im.save(ruta, optimize=True)
    print('[juego] minimapa', ruta, im.size, os.path.getsize(ruta) // 1024, 'kB')


def _carpeta_salida():
    a = sys.argv
    if '--out' in a:
        return a[a.index('--out') + 1]
    # sin --out solo escribe en public/ la compilación de verdad; las vistas previas no dejan nada
    return os.path.join(b.RAIZ, 'public', 'assets', 'env', 'maps') if any(k.endswith('build_map.py') for k in a) else None


# ------------------------------------------------------------------------------------------------ montaje
def poda(B, D, margen=12.0):
    """Quita los colisores adonde no se puede llegar (lo visible sigue parando las balas). Hace falta: NavSystem pasa a celdas de 25 cm si
    la caja de todo el suelo y los colisores supera 250.000 m2, y con ellas los callejones de menos de 1,5 m quedan cortados para los bots."""
    x0, z0, x1, z1 = D.ZONA[0] - margen, D.ZONA[1] - margen, D.ZONA[2] + margen, D.ZONA[3] + margen
    fuera = lambda P: max(p[0] for p in P) < x0 or min(p[0] for p in P) > x1 or max(p[2] for p in P) < z0 or min(p[2] for p in P) > z1  # noqa: E731
    out, n = [], 0
    for q in B.colliders:
        if q['kind'] == 'tris':
            t = [v for v in q['tris'] if not fuera(v)]
            n += len(q['tris']) - len(t)
            if not t:
                continue
            q['tris'] = t
        else:
            if q['kind'] == 'box':
                P = [q['min'], q['max']]
            else:
                r = math.hypot(q['size'][0], q['size'][2]) / 2
                P = [[q['center'][0] + a * r, 0, q['center'][2] + a * r] for a in (-1, 1)]
            if fuera(P):
                n += 12
                continue
        out.append(q)
    B.colliders[:] = out
    print(f'[juego] {n} triángulos de colisión quitados por inalcanzables')


def precision_glb(bits=19):
    """El exportador comprime con meshopt a 12 bits por coordenada: a más de 64 m del centro cada vértice se redondea a 62,5 mm y se comen
    molduras, rejas, juntas y pintura. Con 19 bits el paso es de medio milímetro. Lo llama level.py."""
    try:
        from io_scene_gltf2.io.exp import meshopt as M
    except ImportError:
        print('[juego] aviso: no encuentro el exportador; las posiciones saldrán redondeadas a 6 cm')
        return
    if getattr(M, '_alb_bits', None):
        M._alb_bits = bits
        return
    M._alb_bits, normal, codifica = bits, M.EXP_FILTER_BITS, M.MeshoptEncoder.encode_attribute

    def encode_attribute(nombre, *a, **k):
        M.EXP_FILTER_BITS = M._alb_bits if nombre == 'POSITION' else normal
        try:
            return codifica(nombre, *a, **k)
        finally:
            M.EXP_FILTER_BITS = normal
    M.MeshoptEncoder.encode_attribute = staticmethod(encode_attribute)


def construir(B, ctx):
    poda(B, ctx.datos)
    S = Sitio(B, ctx)
    S.en_paso = lambda x, z: any(math.dist((x, z), (m['x'], m['z'])) < 1.4 + m['largo'] / 2 for m in getattr(S.terreno, 'mesetas', ()))
    trastos(S, B, ctx)
    cierres(S, B, ctx)
    from . import vida
    S1 = Sitio(B, ctx)                                # con lo que se acaba de poner
    S1.en_paso = S.en_paso
    vida.construir(B, ctx, S1)
    S2 = Sitio(B, ctx)
    S2.cierres, S2.bultos = getattr(S, 'cierres', []), getattr(S, 'bultos', [])
    S2.alcance(*CENTRO_CALLE)
    print(f'[juego] se llega andando a {S2.V.sum() * S2.RASTER ** 2:.0f} m2 de suelo')
    ctx.salidas = salidas(S2, ctx)
    coberturas(S2, ctx)
    zonas(S2, B, ctx)
    sonidos(S2, ctx)
    camaras(S2, ctx)
    ctx.juego = S2
    n = {k: len(v) for k, v in ctx.salidas.items()}
    peor = min(S2.datos_salidas, key=lambda q: q[2])
    print(f'[juego] salidas {n}; la más justa a {peor[2]} m de un estorbo; pendiente máxima {max(q[3] for q in S2.datos_salidas)} %; vista mínima {min(q[4] for q in S2.datos_salidas)} m')
    print('[juego] cierres:', S2.cierres)
    if _carpeta_salida() is None:
        return
    try:
        r = subprocess.run(['python3', '-P', os.path.abspath(__file__), '--minimapa', os.path.join(_carpeta_salida(), 'albanchez_minimap.png')],
                           capture_output=True, text=True, timeout=120, env={k: v for k, v in os.environ.items() if not k.startswith('PYTHON')})
        print(r.stdout.strip() or r.stderr.strip()[-600:])
    except Exception as e:                            # noqa: BLE001
        print('[juego] sin minimapa:', e)


if __name__ == '__main__':
    minimapa(sys.argv[sys.argv.index('--minimapa') + 1])
