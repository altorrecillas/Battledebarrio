"""Lo que hay detrás del mapa: sierras, pueblo y mar en panorama, trazado sobre los relieves del disco, con la luz y el aire de cada cielo.

De 230 m a 1,3 km, relieve de 50 cm, copas del modelo de superficie de 1 m y ortofoto de 25 cm (ICGC, CC BY 4.0), con las plantas de los edificios
del Catastro levantadas hasta la altura medida; más allá, el relieve de 25 m del IGN (CC BY 4.0) con la
ortofoto de 2,5 m. No sale nada reconocible: son siluetas de medio metro por píxel a medio kilómetro. Lo llama hace_cielo.py.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

AQUI = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(AQUI, '..', 'raw')
EC, NC, GIRO = 326785.6, 4541831.2, 33.7         # centro de los ejes de juego y rumbo de +x
R_TIERRA = 6371000.0 * 7 / 6                     # con la refracción de siempre
Image.MAX_IMAGE_PIXELS = None


def a_mapa(x, z):
    a, b = math.radians(GIRO), math.radians(GIRO + 90)
    return EC + x * math.sin(a) + z * math.sin(b), NC + x * math.cos(a) + z * math.cos(b)


def _lin(im):
    v = im.astype(np.float32) / 255.0
    return np.where(v < .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def _bil(a, i, j):
    i, j = np.clip(i, 0, a.shape[0] - 1.001), np.clip(j, 0, a.shape[1] - 1.001)
    p, q = i.astype(np.int32), j.astype(np.int32)
    f, g = (i - p).astype(np.float32), (j - q).astype(np.float32)
    if a.ndim == 3:
        f, g = f[..., None], g[..., None]
    return (a[p, q] * (1 - g) + a[p, q + 1] * g) * (1 - f) + (a[p + 1, q] * (1 - g) + a[p + 1, q + 1] * g) * f


class Terreno:
    def __init__(self):
        d = np.load(os.path.join(RAW, 'horizonte', 'mdt25_utm.npz'))
        self.lej, self.lx, self.ly = d['z'].astype(np.float32), float(d['x0']), float(d['y0'])
        d = np.load(os.path.join(RAW, 'icgc', 'mds_territorial_1m.npz'))
        self.cer, self.cx, self.cy = np.nan_to_num(d['z'].astype(np.float32), nan=0.0), float(d['x0']), float(d['y0'])
        d = np.load(os.path.join(RAW, 'icgc', 'mdt_territorial_50cm_2021.npz'))
        s = np.nan_to_num(d['z'][::2, ::2].astype(np.float32), nan=0.0)
        self.sue = s[: self.cer.shape[0], : self.cer.shape[1]]
        # ortofotos: 1 m cerca y 5 m lejos
        self.oc = np.full((3072, 3200, 3), .12, np.float32)                   # esquina noroeste (325200, 4543272)
        for f in os.listdir(os.path.join(RAW, 'icgc', 'orto')):
            if '_color_' not in f or not f.endswith('.jpg'):
                continue
            e, n = (int(q) for q in f[:-4].split('_')[-2:])
            im = Image.open(os.path.join(RAW, 'icgc', 'orto', f)).convert('RGB')
            m = int(round(im.width * .25))
            a = _lin(np.asarray(im.resize((m, m), Image.BOX)))
            i, j = 4543272 - (n + m), e - 325200
            if i < 0 or j < 0 or i >= 3072 or j >= 3200:
                continue
            h, w = min(m, 3072 - i), min(m, 3200 - j)
            self.oc[i:i + h, j:j + w] = a[:h, :w]
        self.ol = np.full((3200, 3200, 3), (.075, .085, .045), np.float32)    # esquina noroeste (319000, 4550000), 5 m
        for e in (319000, 327000):
            for n in (4534000, 4542000):
                im = Image.open(os.path.join(RAW, 'horizonte', f'orto_2m5_{e}_{n}.jpg')).convert('RGB').resize((1600, 1600), Image.BOX)
                a = _lin(np.asarray(im))
                a = np.where((a.min(-1) > .9)[..., None], (.02, .05, .07), a)
                i, j = (4550000 - (n + 8000)) // 5, (e - 319000) // 5
                self.ol[i:i + 1600, j:j + 1600] = a

        # el relieve de 1 m, de cerca, parece roto: se rehace a medio metro con suelo limpio, copas redondeadas y edificios a plomo
        g = self.sue_fino = np.nan_to_num(np.load(os.path.join(RAW, 'icgc', 'mdt_territorial_50cm_2021.npz'))['z'].astype(np.float32), nan=0.0)
        H_, W_ = g.shape
        alto = np.maximum(self.cer[: H_ // 2, : W_ // 2] - self.sue, 0)
        o = self.oc[72: 72 + H_ // 2, : W_ // 2]                               # la ortofoto empieza 72 m más al norte
        self.num, self.pared, media = self._edificios(alto, o)
        verde = (o[..., 1] > o[..., 0] * 1.02) & (alto > 1.2) & (alto < 22) & (self.num[::2, ::2] == 0)
        v = np.where(verde, alto, 0)
        q = lambda a, f: f.reduce([np.roll(a, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)])     # noqa: E731
        v = q(q(v, np.minimum), np.maximum)
        for _ in range(2):
            v = sum(np.roll(v, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
        self.copa = np.maximum(np.asarray(Image.fromarray(v.astype(np.float32)).resize((W_, H_), Image.BICUBIC)), 0) * 1.12
        self.copa[(self.copa < .9) | (self.num > 0)] = 0
        self.cer = np.where(self.num > 0, media[self.num], g + self.copa)

    bloques = None

    def pueblos(self):
        """Los pueblos de la costa lejana como bloques de 25 m sobre el relieve del IGN (a 10 km, dos o tres píxeles) y la playa como tira clara."""
        agua = self.sue_fino < .8                                              # el modelo de superficie trae ruido sobre el mar: salían árboles
        self.cer = np.where(agua, self.sue_fino, self.cer)
        self.copa, self.num = np.where(agua, 0, self.copa), np.where(agua, 0, self.num)
        r = np.random.default_rng(11)
        h, w = self.lej.shape
        N, E = np.meshgrid(self.ly - (np.arange(h) + .5) * 25, self.lx + (np.arange(w) + .5) * 25, indexing='ij')
        mar = self.lej < .4
        cerca = mar.copy()
        anillos = []
        for k in range(1, 37):                                                 # casillas de tierra por su distancia al agua
            q = cerca.copy()
            q[1:] |= cerca[:-1]; q[:-1] |= cerca[1:]; q[:, 1:] |= cerca[:, :-1]; q[:, :-1] |= cerca[:, 1:]      # noqa: E702
            anillos.append(q & ~cerca)
            cerca = q
        self.bloques = np.zeros((h, w), np.uint8)
        self.bloques[(anillos[0] | anillos[1]) & (self.lej < 6)] = 1
        orilla = np.any(anillos[2:], 0) & (self.lej < 45) & (np.hypot(E - EC, N - NC) > 5500)      # más cerca se vería que son bultos
        suma = np.zeros((h, w), np.float32)
        for e, n, rad, alto, k in COSTA:
            g = k * np.exp(-((E - e) ** 2 + (N - n) ** 2) / (2 * rad * rad))
            m = orilla & (r.random((h, w)) < g) & (suma == 0)
            suma[m] = (alto * r.uniform(.45, 1.25, (h, w)))[m]
        self.bloques[suma > 0] = 2
        self.lej = self.lej + suma

    def _edificios(self, alto, orto):
        """Número de edificio de cada medio metro, color de cada fachada y cota de cada cubierta (la mediana de lo medido dentro)."""
        gen = os.path.join(AQUI, '..', '..', '_gen', 'mp_horizonte_edificios.json')
        if not os.path.exists(gen):
            subprocess.run([sys.executable, '-I', os.path.join(AQUI, 'edificios.py'), os.path.join(RAW, 'catastro', 'A.ES.SDGC.BU.43093.zip'), gen,
                            '325200', '4540200', '328400', '4543200'], check=True)
        E = json.load(open(gen))
        H_, W_ = self.sue_fino.shape
        im = Image.new('I', (W_, H_), 0)
        d = ImageDraw.Draw(im)
        self.giro = np.zeros(len(E) + 1, np.float32)                          # rumbo del lado más largo de cada uno
        for i, (_, *anillos) in enumerate(E):
            v = np.diff(np.array(anillos[0][1]), axis=0)
            v = v[np.argmax((v ** 2).sum(1))]
            self.giro[i + 1] = math.atan2(v[1], v[0])
            for fuera, a in anillos:
                d.polygon([((x - 325200) * 2, (4543200 - y) * 2) for x, y in a], fill=i + 1 if fuera else 0)
        num = np.asarray(im).astype(np.int32)
        n1 = num[::2, ::2].ravel()
        orden = np.argsort(n1, kind='stable')
        ini = np.searchsorted(n1[orden], np.arange(len(E) + 2))
        al, su, co = alto.ravel()[orden], self.sue.ravel()[orden], orto.reshape(-1, 3)[orden]
        cota, self.techo = np.zeros(len(E) + 1, np.float32), np.full((len(E) + 1, 3), .3, np.float32)
        for i in range(1, len(E) + 1):
            s = slice(ini[i], ini[i + 1])
            if s.stop - s.start < 6:
                continue
            h = float(np.percentile(al[s], 60))
            if h > 2.1:
                cota[i] = float(np.median(su[s])) + min(h, E[i - 1][0] * 3.6 + 3.5)
                self.techo[i] = np.median(co[s], 0)
        num[cota[num] == 0] = 0
        # encalados, cremas, ocres y algún ladrillo, por edificio
        t = np.array([[.62, .59, .53], [.56, .50, .41], [.50, .40, .28], [.60, .57, .52], [.44, .30, .20], [.36, .19, .12]])
        r = np.random.default_rng(4)
        pared = t[r.choice(6, len(E) + 1, p=[.34, .24, .14, .16, .08, .04])] * r.uniform(.82, 1.06, (len(E) + 1, 1))
        return num, pared.astype(np.float32), cota

    def _ij(self, E, N):
        return np.clip(((4543200 - N) * 2).astype(np.int32), 0, self.cer.shape[0] - 1), np.clip(((E - 325200) * 2).astype(np.int32), 0, self.cer.shape[1] - 1)

    def z(self, E, N, cerca):
        if cerca:                                     # a la casilla de medio metro: así los muros quedan a plomo
            return self.cer[self._ij(E, N)]
        return _bil(self.lej, (self.ly - N) / 25 - .5, (E - self.lx) / 25 - .5)

    def _suelo(self, E, N):
        return self.sue_fino[self._ij(E, N)]

    def color(self, E, N, cerca):
        if cerca:
            return _bil(self.oc, 4543272 - N - .5, E - 325200 - .5)
        dentro = (E > 319000) & (E < 335000) & (N > 4534000) & (N < 4550000)
        c = _bil(self.ol, (4550000 - N) / 5 - .5, (E - 319000) / 5 - .5)
        return np.where(dentro[..., None], c, np.array([.075, .085, .045], np.float32))

    def normal(self, E, N, cerca, e):
        q = lambda a, b: self.z(E + a, N + b, cerca)                          # noqa: E731
        gx, gy = (q(e, 0) - q(-e, 0)) / (2 * e), (q(0, e) - q(0, -e)) / (2 * e)
        n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)


def _despeja(z, suelo, phi, d, ojo, claro):
    """Relieve sin nada encima dentro del claro, y por debajo de la línea que va del ojo a la orilla: lo que quede de tierra no tapa el agua."""
    a = np.abs((np.degrees(phi) - claro[0] + 180) % 360 - 180)
    k = np.clip((claro[1] + claro[2] - a) / claro[2], 0, 1)[:, None]
    bajo = np.minimum(suelo, np.maximum(ojo - 6.0 - .040 * d, 0.0) if d[-1] < 1400 else 0 * d)
    return np.where(k >= 1, bajo, np.where(k > 0, suelo + (z - suelo) * (1 - k) ** 1.4, z))


def self_grad(T, e, n):
    """Hacia dónde cae la superficie en un radio de tres metros (normal horizontal de una pared)."""
    q = lambda a, b: T.z(e + a, n + b, True)                                  # noqa: E731
    return (sum(q(-k, 0) - q(k, 0) for k in (1.5, 3)), sum(q(0, -k) - q(0, k) for k in (1.5, 3)))


# pueblos de la costa que se ven de día: (este, norte, radio m, alto de sus bloques m, cuánto llenan)
COSTA = ((328300, 4543900, 500, 9, .30), (330200, 4544300, 900, 8, .35), (333500, 4545600, 1300, 9, .40), (336700, 4547600, 1700, 15, .62), (339800, 4548300, 1500, 15, .50),
         (343200, 4549000, 1700, 26, .70), (346300, 4547000, 1300, 15, .42), (325250, 4540000, 700, 13, .55), (314600, 4528300, 1100, 11, .45))


def _azar(*a):
    h = np.zeros(a[0].shape, np.uint32)
    for k, q in zip((374761393, 668265263, 2246822519), a):
        h = (h ^ (np.asarray(q).astype(np.int64) & 0xFFFFFFFF).astype(np.uint32) * np.uint32(k))
        h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    return ((h ^ (h >> np.uint32(16))) & np.uint32(0xFFFFFF)).astype(np.float32) / 0xFFFFFF


def panorama(W, el_alto, bajo, ojo, luz, muestras=3, d0=230.0, claro=None, malla=None):
    """Devuelve (rgb, cubre, z-buffer, ángulos): panorama de W columnas desde +el_alto hasta −bajo grados, a la resolución vertical de W.

    claro: (centro, medio ancho, transición) en grados desde +x hacia +z: en ese abanico se quitan edificios y copas y el terreno baja hasta el agua,
    para que se vea el mar. malla: caja (x0, z0, x1, z1) que ya dibuja el mapa: ahí dentro no se pinta tierra, solo mar, y la costa lejana lleva
    sus pueblos; un quinto número, opcional, es la parte de su cota de la que no baja el suelo de dentro. ojo: (x, y, z) de juego. luz: dict con sol (dirección ENU o None), E_sol (rgb), E_cielo(n) → rgb, cielo(el, az_juego_rad) → rgb,
    aire(el, phi, d_km) → rgb, trans(el, d_km) → rgb, noche (bool), lamparas (unidades por candela)."""
    T = Terreno()
    if malla:
        T.pueblos()
    filas = int(round((el_alto + bajo) / 360 * W))
    phi = ((np.arange(W) + .5) / W - .5) * 2 * math.pi
    E0, N0 = a_mapa(ojo[0], ojo[2])
    dx, dz = np.cos(phi), np.sin(phi)
    de, dn = a_mapa(dx, dz)
    de, dn = (de - EC).astype(np.float64), (dn - NC).astype(np.float64)       # rumbo de cada columna en el mapa
    # los edificios a caballo del radio d0 saldrían cortados: esos no se dibujan
    t = np.linspace(0, 2 * math.pi, 6000)
    corta = np.unique(np.concatenate([T.num[T._ij(E0 + r * np.sin(t), N0 + r * np.cos(t))] for r in (d0 - 1, d0, d0 + 1.5)]))
    corta = np.isin(T.num, corta[corta > 0])
    T.cer[corta], T.num[corta] = T.sue_fino[corta], 0
    dn0 = np.arange(12.0, d0, 6.0)                                            # hasta d0, solo el terreno: lo que hay encima lo pone el mapa
    dc = np.arange(d0, 1340.0, .5)
    dl = 1340.0 * (50000 / 1340.0) ** (np.arange(1500) / 1499)
    el = np.radians(el_alto - (np.arange(filas * muestras) + .5) / (filas * muestras) * (el_alto + bajo))
    out, cubre, prof = np.zeros((filas, W, 3), np.float32), np.zeros((filas, W), np.float32), np.zeros((filas, W), np.float32)
    borde = []
    for c0 in range(0, W, 512):
        s = slice(c0, min(W, c0 + 512))
        ang, zz = [], []
        z = _bil(T.sue, T.cy - (N0 + dn[s, None] * dn0), E0 + de[s, None] * dn0 - T.cx)
        if malla:
            z = np.zeros_like(z)
        zz.append(z)
        ang.append(np.arctan2(z - ojo[1], dn0))
        for d, cerca in ((dc, True), (dl, False)):
            Ex, Nx = E0 + de[s, None] * d, N0 + dn[s, None] * d
            z = T.z(Ex, Nx, cerca)
            if cerca:                                        # fuera del relieve de 1 m, el de 25
                f = (Ex < 325202) | (Ex > 328398) | (Nx > 4543198) | (Nx < 4540203)
                if f.any():
                    z = np.where(f, T.z(Ex, Nx, False), z)
            if claro:
                z = _despeja(z, T._suelo(Ex, Nx) if cerca else z, phi[s], d, ojo[1], claro)
            if malla:
                mx_, mz_ = ojo[0] + dx[s, None] * d, ojo[2] + dz[s, None] * d
                den = (mx_ > malla[0]) & (mx_ < malla[2]) & (mz_ > malla[1]) & (mz_ < malla[3])
                # tierra adentro, el suelo pelado sube poco a poco hasta el borde de la caja: con el corte a plomo salía un muro a rayas
                sube = np.maximum(np.clip((-130.0 - mx_) / (-130.0 - malla[0]), 0, 1), np.clip((np.abs(mz_) - .6 * malla[3]) / (.4 * malla[3]), 0, 1) * (mx_ < 250))
                if len(malla) > 4:
                    sube = np.maximum(sube, malla[4])
                z = np.where(den, (np.where(f, z, T._suelo(Ex, Nx)) if cerca else z) * sube, z)
            zz.append(z)
            ang.append(np.arctan2(z - d * d / (2 * R_TIERRA) - ojo[1], d))
        ang, zz, d = np.concatenate(ang, 1), np.concatenate(zz, 1), np.concatenate([dn0, dc, dl])
        mx = np.maximum.accumulate(ang, 1)
        borde.append(mx)
        n = s.stop - s.start
        k = np.stack([np.searchsorted(mx[i], el, 'left') for i in range(n)], 1)          # (fila fina, columna)
        toca = k < len(d)
        k = np.minimum(k, len(d) - 1)
        i, j = np.nonzero(toca)
        kk = k[i, j]
        k0 = np.maximum(kk - 1, 0)
        # punto exacto entre los dos pasos
        a0, a1 = ang[j, k0], ang[j, kk]
        f = np.clip((el[i] - a0) / np.maximum(a1 - a0, 1e-9), 0, 1)
        muro = (zz[j, kk] - zz[j, k0] > .9) & (d[kk] < 1340)
        dd = np.where(muro, d[kk], d[k0] + (d[kk] - d[k0]) * f)                          # un muro está todo a la misma distancia
        zt = zz[j, k0] + (zz[j, kk] - zz[j, k0]) * f
        if malla:                                          # dentro de la caja la cota va rebajada: para la luz vale la de verdad, o todo saldría en sombra
            ex, nx = E0 + de[s][j] * dd, N0 + dn[s][j] * dd
            px, pz = ojo[0] + dx[s][j] * dd, ojo[2] + dz[s][j] * dd
            m = (px > malla[0]) & (px < malla[2]) & (pz > malla[1]) & (pz < malla[3]) & (zt > .35)
            zt[m] = np.maximum(T.z(ex[m], nx[m], True), .5)
        rgb = _sombrea(T, E0 + de[s][j] * dd, N0 + dn[s][j] * dd, zt, dd, el[i], phi[s][j], luz, (kk == len(dn0)) | muro, d0)
        fino = np.zeros((len(el), n, 3), np.float32)
        fino[i, j] = rgb
        out[:, s] = fino.reshape(filas, muestras, n, 3).mean(1)
        cubre[:, s] = toca.reshape(filas, muestras, n).mean(1)
        pr = np.zeros((len(el), n), np.float32)
        pr[i, j] = dd
        prof[:, s] = pr.reshape(filas, muestras, n).max(1)
    if luz['noche']:
        _luces(T, out, np.concatenate(borde, 0), np.concatenate([dn0, dc, dl]), W, filas, el_alto, bajo, ojo, E0, N0, luz)
    return out, cubre, prof


def _sombrea(T, E, N, z, d, el, phi, luz, canto, d0):
    out = np.empty((len(E), 3), np.float32)
    cerca = (d < 1340) & (E > 325204) & (E < 328396) & (N < 4543196) & (N > 4540204)
    mar = z < .35
    for m, c in ((cerca & ~mar, True), (~cerca & ~mar, False)):
        if not m.any():
            continue
        e, n, zz, dd = E[m], N[m], z[m], d[m]
        nn = T.normal(e, n, c, 1.8 if c else 30.0)
        alb = np.minimum(T.color(e, n, c) * 1.05, .75)
        if c:
            alto = zz - _bil(T.sue, T.cy - n, e - T.cx)
            q = T._ij(e, n)
            num, arbol = T.num[q], (T.copa[q] > 0) & (dd > d0)
            casa = (num > 0) & (dd > d0)
            muro = casa & canto[m]
            # la pared mira hacia donde cae el relieve, a escuadra con el edificio
            gx, gy = self_grad(T, e, n)
            g_ = T.giro[num] + np.round((np.arctan2(gy, gx) - T.giro[num]) / (math.pi / 2)) * (math.pi / 2)
            nn = np.where(muro[:, None], np.stack([np.cos(g_), np.sin(g_), 0 * g_], -1), nn)
            nn = np.where((casa & ~muro)[:, None], (0., 0., 1.), nn)
            # huecos: uno cada tres metros por planta; unos con la persiana echada, otros con el cristal oscuro y el balcón delante
            hx, hz = (n * np.cos(g_) - e * np.sin(g_)) / 3.1, alto / 2.9
            hueco = muro & (np.abs(hx % 1 - .5) < .19) & (np.abs(hz % 1 - .52) < .30)
            r = _azar(np.floor(hx) + 3 * num, np.floor(hz) + 17)
            sup = zz > T.cer[q] - .55                                             # remate de la cubierta, algo más claro
            pared = T.pared[num] * (1 + .12 * sup)[:, None] * np.where(np.abs(hz % 1 - .08) < .05, .86, 1)[:, None]
            alb = np.where(muro[:, None], pared, alb)
            alb = np.where(hueco[:, None], np.where((r > .55)[:, None], pared * .72, (.045, .055, .065)), alb)
            alb = np.where((casa & ~muro)[:, None], T.techo[num] * .85, alb)
            llano = dd < d0                                                      # lo que pisa el mapa: aceras y calzadas, sin sombras de lo que aquí no se ve
            alb = np.where(llano[:, None], alb * .15 + .07 if luz['noche'] else np.array([.20, .185, .165]), alb)
            nn = np.where(llano[:, None], (0., 0., 1.), nn)
            copa = np.minimum(np.where(arbol[:, None], alb, 1), (.075, .09, .04))
            alb = np.where(arbol[:, None], copa, alb)
            nn = np.where(arbol[:, None], nn * .5 + np.array([0, 0, .5]), nn)
            hoja = .62 + .76 * _azar(np.floor(e / .7), np.floor(n / .7), np.floor(zz / .7))
            alb = np.where(arbol[:, None], alb * hoja[:, None], alb)
        else:
            rug = _azar(np.floor(e / 9), np.floor(n / 9))
            alb = alb * (.78 + .44 * rug)[:, None]                             # copas y matas
            if T.bloques is not None:                                          # bloques blancos de la costa lejana, y su arena
                b = T.bloques[np.clip(((T.ly - n) / 25).astype(int), 0, T.lej.shape[0] - 1), np.clip(((e - T.lx) / 25).astype(int), 0, T.lej.shape[1] - 1)]
                alb = np.where((b > 1)[:, None], np.array([.60, .56, .50]) * (.72 + .36 * rug)[:, None], alb)
                alb = np.where((b == 1)[:, None], (.52, .43, .30), alb)
        L = alb * luz['E_cielo'](nn) / math.pi
        if luz['sol'] is not None:
            s = luz['sol']
            cs = np.maximum(nn @ s, 0)
            if c:                                                              # sombra arrojada, a pasos de 1,5 m
                ta = np.arange(1.5, 60, 1.5)[:, None]
                h = math.hypot(s[0], s[1])
                zs = T.z(e + s[0] / h * ta, n + s[1] / h * ta, True)
                cs = cs * np.where(llano, 1, 1 - np.clip((zs - (zz + ta * s[2] / h)).max(0) / 1.0, 0, 1))
            L = L + alb * (cs[:, None] * luz['E_sol'](zz / 1000)) / math.pi
        if luz['noche'] and c:
            enc = hueco & (_azar(np.floor(hx) + 91, np.floor(hz) * 7 + num) < .15)
            t = _azar(np.floor(hx) + 5, np.floor(hz) + 11)[:, None]
            L = L + enc[:, None] * (np.array([1.6, .87, .30]) * (1 - t) + np.array([1.05, .98, .85]) * t) * 38 * luz['lamparas']
            # charcos de luz de las calles sobre lo de abajo
            L = L + alb * np.array([1.9, .8, .2]) * (6 * np.exp(-np.maximum(alto, 0) / 3.5))[:, None] / math.pi * luz['lamparas'] * (_azar(np.floor(e / 26), np.floor(n / 26)) > .45)[:, None]
        # con `calima`, el aire pesa más en las laderas que sobre el mar: sierras azules sin borrar la tira clara de la costa
        da = dd * (1 + (luz.get('calima', 1.0) - 1) * np.clip((z[m] - 25) / 90, 0, 1)) / 1000
        if T.bloques is not None:                                              # la tira baja de la costa, algo más limpia: que se lea clara
            da = da * np.where(z[m] < 25, .6, 1)
        out[m] = L * luz['trans'](el[m], da) + luz['aire'](el[m], phi[m], da)
    if mar.any():
        e, p, dd = el[mar], phi[mar], d[mar]
        onda = _azar(np.floor(E[mar] / 25), np.floor(N[mar] / 60))
        refl = luz['cielo'](np.radians(7 + 9 * onda), p)
        L = refl * .36 + luz['E_cielo'](np.tile([0., 0., 1.], (len(e), 1))) * np.array([.010, .030, .042]) / math.pi * 1.6
        if luz['sol'] is not None:                                             # destello del sol en las olas (Cox y Munk, viento de 4 m/s)
            v = -np.stack([np.cos(e) * np.cos(p), np.sin(e), np.cos(e) * np.sin(p)], -1)
            s = luz['sol_juego']
            h = v + s
            h /= np.linalg.norm(h, axis=-1, keepdims=True)
            cb, sg = h[:, 1], .003 + .00512 * 4
            pen = (1 - cb ** 2) / cb ** 2
            F = .02 + .98 * (1 - np.clip((v * h).sum(-1), 0, 1)) ** 5
            b = F * np.exp(-pen / sg) / (math.pi * sg) / (4 * .16 * cb ** 4) * (.45 + 1.1 * onda)
            L = L + b[:, None] * luz['E_sol'](np.zeros(len(e)))
        out[mar] = L * luz['trans'](e, dd / 1000) + luz['aire'](e, p, dd / 1000)
    return out


# pueblos de la costa y del interior: (este, norte, radio m, número de luces). Coordenadas geográficas de conocimiento general
PUEBLOS = ((328500, 4550300, 420, 260), (325250, 4540000, 520, 420), (336700, 4548000, 1500, 900), (343200, 4549100, 1700, 1100), (346300, 4547000, 1300, 420),
           (352500, 4552500, 2500, 700), (333500, 4545600, 1100, 260), (330200, 4543700, 700, 220), (341100, 4557700, 1700, 500), (317600, 4542600, 160, 40), (323500, 4545900, 160, 26))


def _luces(T, out, borde, dist, W, filas, el_alto, bajo, ojo, E0, N0, luz):
    rng = np.random.default_rng(20250623)
    P = []
    for e, n, r, k in PUEBLOS:
        q = rng.normal(0, r, (k, 2))
        P.append(np.c_[e + q[:, 0], n + q[:, 1], np.full(k, 9.0), rng.uniform(300, 1000, k), rng.random(k)])
    k = 520                                                                    # las calles del pueblo de alrededor
    q = np.c_[rng.uniform(325300, 328100, k), rng.uniform(4540400, 4543100, k)]
    P.append(np.c_[q, np.full(k, 8.0), rng.uniform(250, 700, k), rng.random(k)])
    q = np.c_[rng.uniform(319000, 330000, 120), rng.uniform(4541000, 4552000, 120)]                 # masías sueltas
    P.append(np.c_[q, np.full(120, 4.0), rng.uniform(40, 200, 120), rng.random(120)])
    P.append(np.array([[334500, 4537500, 8, 2500, .9], [331800, 4534200, 8, 1800, .85], [339000, 4541500, 8, 2600, .95], [329500, 4531000, 8, 1500, .9]], float))   # barcas a la luz
    P = np.concatenate(P)
    tierra = T.z(P[:, 0], P[:, 1], False) > .5
    P = P[tierra | (P[:, 3] >= 1500)]
    dE, dN = P[:, 0] - E0, P[:, 1] - N0
    d = np.hypot(dE, dN)
    a = math.radians(GIRO)
    x, z = dE * math.sin(a) + dN * math.cos(a), dE * math.cos(a) - dN * math.sin(a)      # a ejes de juego (ortogonal)
    ph = np.arctan2(z, x)
    el = np.arctan2(np.maximum(T.z(P[:, 0], P[:, 1], False), 0) + P[:, 2] - d * d / (2 * R_TIERRA) - ojo[1], d)
    col = (ph / (2 * math.pi) + .5) * W
    fil = (el_alto - np.degrees(el)) / (el_alto + bajo) * filas
    n = 0
    for c, f, dd, e, p, (_, _, _, cd, t) in zip(col, fil, d, el, ph, P):
        if dd < 260 or not 3 < f < filas - 4:
            continue
        i = min(np.searchsorted(dist, dd * .985), len(dist) - 1)
        if borde[int(c) % W, i] > e + .0002:
            continue
        cl = np.array([2.06, .775, .10]) if t < .5 else (np.array([1.45, .92, .41]) if t < .78 else np.array([1.0, 1.0, .95]))
        px = 2 * math.pi / W
        s = max(.62, .22 / dd / px)                                           # gaussiana de algo más de medio píxel
        g = np.arange(-3, 4)
        yy, xx = np.meshgrid(int(f) + g, int(c) + g, indexing='ij')
        w = np.exp(-((yy + .5 - f) ** 2 + (xx + .5 - c) ** 2) / (2 * s * s))
        L = cd / (dd * dd) / (px * px) * w / w.sum()
        L = np.minimum(L * luz['lamparas'], 5.0) * .8
        out[yy, xx % W] += L[..., None] * cl * luz['trans'](np.array([e]), np.array([dd / 1000]))[0]
        n += 1
    print(f'horizonte: {n} luces de pueblo a la vista')
