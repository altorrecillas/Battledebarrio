#!/usr/bin/env python3
"""Battle de Barrio - texturas de cabezas, ojos, pelo y guantes (ronda 3). Ejecutar SIEMPRE con python3 -I:

  python3 -I tools/characters/tex_caras.py --work DIR [--caras f1,f4] [--escala 1.0]
  python3 -I tools/characters/tex_caras.py --work DIR --junta          (casillas → atlas de 4096²)
  python3 -I tools/characters/tex_caras.py --work DIR --guantes cabezas.webp SALIDA.webp   (solo los guantes, sobre el atlas ya hecho)

Lee DIR/cab_comun.npz y DIR/cab_fN.npz (blender/build_cabezas.py) y escribe DIR/tex/:
  casilla_fN_{color,normal,orm}.png   una casilla de 1365 x 2048 por cara
  cabezas_color.png    4096² RGBA: albedo + alfa (piel: 1 - 0,45·pelo; mechones: cobertura)
  cabezas_normal.png   4096² (OpenGL, +Y hacia arriba en la imagen; el material lo lee con vec2(1, -1))
  cabezas_orm.png      2048² (R oclusión, G rugosidad, B transluminiscencia)
La piel parte del color a gran escala de las fotos CC0 de MakeHuman; todo el detalle fino (poros, arrugas direccionales,
capilares, pecas, raíces de barba, sudor, polvo, pintura) es propio y se calcula en 3D sobre la cabeza canónica."""
import sys, os, json, time
from concurrent.futures import ThreadPoolExecutor
sys.path.append(os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]))
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, 'blender'))
import numpy as np
import hs_tex as HT
import hs_fields as HF
import hs_malla as HM
import hs_cabeza as HC

ARGS = sys.argv[1:]
sst = HF.smoothstep
MH = os.path.join(AQUI, '_cache', 'mh_sysassets', 'x', 'skins')


def arg(n, d=None):
    return ARGS[ARGS.index(n) + 1] if n in ARGS else d


def lin(h):
    return HT.srgb_to_lin(HT.hex_rgb(h)) if isinstance(h, str) else np.asarray(h, dtype=np.float64)


def lum(c):
    return c @ np.array([0.2126, 0.7152, 0.0722])


# ------------------------------------------------------------------------------------------------ piel por personaje
PIEL = {
    # fotos: mezcla de pieles CC0 (solo color a gran escala); tono: multiplicador; mel: manchas; rojo: riego; grasa; sudor; polvo
    'f1': dict(fotos={'young_caucasian_male2': 0.8, 'middleage_african_male': 0.2}, tono=(0.72, 0.69, 0.67), rojo=1.0, capil=0.35, pecas=0.15,
               lunares=9, manchas=0.3, acne=0, poro=1.0, grasa=1.0, sudor=0.55, polvo=0.6, iris=('#4a2f1a', '#24150b'), ojera=0.6, pintura=False),
    'f2': dict(fotos={'young_african_male': 1.0}, tono=(1.25, 1.18, 1.12), rojo=0.7, capil=0.0, pecas=0.0, lunares=6, manchas=0.35, acne=0,
               poro=0.8, grasa=1.35, sudor=0.9, polvo=0.45, iris=('#2e1a0f', '#170c07'), ojera=0.35, pintura=False),
    'f3': dict(fotos={'young_asian_male': 1.0}, tono=(0.77, 0.73, 0.68), rojo=0.75, capil=0.1, pecas=0.0, lunares=8, manchas=0.15, acne=26,
               poro=0.7, grasa=1.2, sudor=0.7, polvo=0.4, iris=('#33200f', '#1a0f07'), ojera=0.75, pintura=True),
    'f4': dict(fotos={'middleage_caucasian_male': 1.0}, tono=(0.74, 0.67, 0.62), rojo=1.2, capil=1.0, pecas=0.35, lunares=12, manchas=1.0,
               acne=0, poro=1.5, grasa=0.8, sudor=0.4, polvo=0.8, iris=('#7c8a8c', '#3f4a4d'), ojera=0.85, pintura=False),
    'f5': dict(fotos={'young_caucasian_male2': 0.5, 'middleage_african_male': 0.5}, tono=(0.86, 0.80, 0.73), rojo=0.8, capil=0.25, pecas=0.05,
               lunares=10, manchas=0.5, acne=0, poro=1.2, grasa=0.9, sudor=0.6, polvo=0.75, iris=('#5a3d1c', '#2b1a0b'), ojera=1.25, pintura=False),
    'f6': dict(fotos={'young_caucasian_male': 1.0}, tono=(0.82, 0.74, 0.71), rojo=1.15, capil=0.8, pecas=1.0, lunares=7, manchas=0.4, acne=4,
               poro=1.1, grasa=1.1, sudor=0.8, polvo=0.5, iris=('#5f7f86', '#2f4a55'), ojera=0.45, pintura=False),
}


# ------------------------------------------------------------------------------------------------ ruido
_GR = np.array([[1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0], [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1], [0, 1, 1], [0, -1, 1],
                [0, 1, -1], [0, -1, -1]], dtype=np.float32)


def _h(ix, iy, iz, seed):
    """Dispersión entera de 32 bits (rápida): uint32 → uint32."""
    h = ix * np.uint32(73856093) ^ iy * np.uint32(19349663) ^ iz * np.uint32(83492791) ^ np.uint32((seed * 2654435761) & 0xFFFFFFFF)
    h = (h ^ (h >> np.uint32(15))) * np.uint32(0x85EBCA6B)
    h = (h ^ (h >> np.uint32(13))) * np.uint32(0xC2B2AE35)
    return h ^ (h >> np.uint32(16))


_HILOS = ThreadPoolExecutor(4)


def _trozos(fn, n, paso=60000):
    list(_HILOS.map(lambda a: fn(slice(a, min(n, a + paso))), range(0, n, paso)))


def gn(P, f, seed):
    """Ruido de gradiente 3D en ~[-1, 1] (Perlin), por trozos en 4 hilos."""
    out = np.empty(len(P), dtype=np.float32)

    def trozo(sl):
        Q = P[sl].astype(np.float32) * np.float32(f) + np.float32(4096.0)
        fl = np.floor(Q)
        i0 = fl.astype(np.uint32)
        r = Q - fl
        u = r * r * r * (r * (r * 6 - 15) + 10)
        o = np.zeros(len(Q), dtype=np.float32)
        w = (1 - u, u)
        for dx in (0, 1):
            for dy in (0, 1):
                wxy = w[dx][:, 0] * w[dy][:, 1]
                for dz in (0, 1):
                    g = _GR[_h(i0[:, 0] + np.uint32(dx), i0[:, 1] + np.uint32(dy), i0[:, 2] + np.uint32(dz), seed) % np.uint32(12)]
                    o += wxy * w[dz][:, 2] * ((r[:, 0] - dx) * g[:, 0] + (r[:, 1] - dy) * g[:, 1] + (r[:, 2] - dz) * g[:, 2])
        out[sl] = o * 1.4
    _trozos(trozo, len(P))
    return out


def fb(P, f, oct_, seed):
    s, a, t = np.zeros(len(P), dtype=np.float32), 1.0, 0.0
    for k in range(oct_):
        s += a * gn(P, f * 2.03 ** k, seed + 17 * k)
        t += a
        a *= 0.5
    return s / t


def celdas(P, f, seed, jit=0.9):
    """Worley 3D: distancia (en celdas) al punto más cercano y su hash. f en 1/m."""
    d1 = np.empty(len(P), dtype=np.float32)
    hid = np.empty(len(P), dtype=np.float32)
    k = np.float32(1 / 1024.0)

    def trozo(sl):
        Q = P[sl].astype(np.float32) * np.float32(f) + np.float32(4096.0)
        fl = np.floor(Q)
        i0 = fl.astype(np.int64)
        r = Q - fl
        b = np.full(len(Q), 9.0, dtype=np.float32)
        hh = np.zeros(len(Q), dtype=np.uint32)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    h = _h((i0[:, 0] + dx).astype(np.uint32), (i0[:, 1] + dy).astype(np.uint32), (i0[:, 2] + dz).astype(np.uint32), seed)
                    qx = dx + 0.5 + ((h & np.uint32(1023)) * k - 0.5) * jit - r[:, 0]
                    qy = dy + 0.5 + (((h >> np.uint32(10)) & np.uint32(1023)) * k - 0.5) * jit - r[:, 1]
                    qz = dz + 0.5 + (((h >> np.uint32(20)) & np.uint32(1023)) * k - 0.5) * jit - r[:, 2]
                    d = (qx * qx + qy * qy + qz * qz).astype(np.float32)
                    m = d < b
                    b = np.where(m, d, b)
                    hh = np.where(m, h, hh)
        d1[sl] = np.sqrt(b)
        hid[sl] = ((hh * np.uint32(2654435769)) >> np.uint32(8)).astype(np.float32) / 16777216.0
    _trozos(trozo, len(P))
    return d1, hid


def estira(P, f, k):
    """Coordenadas comprimidas k veces a lo largo de f (unitario): el ruido sale en trazos de largo k."""
    al = (P * f).sum(1, keepdims=True)
    return P - al * f * (1 - 1.0 / k)


# ------------------------------------------------------------------------------------------------ casilla
class Casilla:
    def __init__(self, work, fid, esc):
        g, c = np.load(os.path.join(work, 'cab_comun.npz')), np.load(os.path.join(work, f'cab_{fid}.npz'))
        self.fid, self.c, self.ojos = fid, c, c['ojos']
        iv, t, b = self.lee(esc, g['qf'], g['quv'], c['fP'], c['fN'], c['F'], c['uv'], c['P'], c['N'])
        self.P0, self.N0 = iv(g['P0']), iv(g['N0'])
        self.N0 /= np.maximum(np.linalg.norm(self.N0, axis=1, keepdims=True), 1e-9)
        self.ao, self.gro, self.Hg = iv(c['ao']), iv(c['gro']), iv(c['H'])
        qmh = g['qmh'].astype(np.float64)
        mh = np.concatenate([qmh[:, [0, 1, 2]], qmh[:, [0, 2, 3]]])
        self.uvmh = np.einsum('nkc,nk->nc', mh[t], b)
        self.zona = np.concatenate([g['zona']] * 2)[t]

    def lee(self, esc, qf, quv, fP, fN, F, luv, P, N):
        """Rasteriza la malla fina (posición y normal por téxel) y el marco de la malla del juego."""
        self.esc = esc
        W, H = self.W, self.H = int(round(HC.CASILLA[0] * esc)), int(round(HC.CASILLA[1] * esc))
        quv = quv.astype(np.float64)
        tri = np.concatenate([qf[:, [0, 1, 2]], qf[:, [0, 2, 3]]])
        uv = np.concatenate([quv[:, [0, 1, 2]], quv[:, [0, 2, 3]]])
        tid, ba = HM.raster(uv, W, H)
        tid, ba = HM.rellena(tid, ba, uv, W, H, 3)
        self.m = tid >= 0
        t, b = tid[self.m], ba[self.m]
        iv = lambda a: (np.einsum('nkc,nk->nc', a[tri[t]], b) if a.ndim == 2 else np.einsum('nk,nk->n', a[tri[t]], b))
        self.P, self.N = iv(fP), iv(fN)
        self.N /= np.maximum(np.linalg.norm(self.N, axis=1, keepdims=True), 1e-9)
        # malla del juego: normal interpolada y marco (T, B) de three
        tl, bl = HM.raster(luv, W, H)
        tl, bl = HM.rellena(tl, bl, luv, W, H, 6)
        k = tl[self.m]
        falta = k < 0
        k = np.where(falta, 0, k)
        bb = bl[self.m]
        self.NL = np.einsum('nkc,nk->nc', N[F[k]], bb)
        self.NL[falta] = self.N[falta]
        self.NL /= np.maximum(np.linalg.norm(self.NL, axis=1, keepdims=True), 1e-9)
        Tu, Tv = HT.tri_tangents(P, luv * np.array([W, H]), F)    # dP por píxel
        self.Tu, self.Tv = Tu[k], Tv[k]
        self.Tu[falta] = 0
        self.falta = falta
        return iv, t, b

    # imagen <-> téxeles
    def img(self, v, fill=0.0):
        v = np.asarray(v, dtype=np.float32)
        o = np.full((self.H, self.W) + v.shape[1:], fill, dtype=np.float32)
        o[self.m] = v
        return o

    def suaviza(self, v, r):
        """Media gaussiana dentro de la isla (normalizada por la máscara)."""
        w = self.img(np.ones(len(v)))
        a = self.img(v)
        if a.ndim == 2:
            a = a[..., None]
        for _ in range(2):
            a, w = caja(a, r), caja(w[..., None], r)[..., 0]
        o = a / np.maximum(w, 1e-6)[..., None]
        o = o[self.m]
        return o[:, 0] if np.asarray(v).ndim == 1 else o

    def gradiente(self, h):
        """Derivadas de una altura (m) por píxel a lo largo de +u y +v, sin saltar bordes de isla."""
        a = self.img(h)
        m = self.m
        out = []
        for ax, sg in ((1, 1), (0, -1)):
            p, n = np.roll(a, -1, ax), np.roll(a, 1, ax)
            mp, mn = np.roll(m, -1, ax), np.roll(m, 1, ax)
            gp, gn_ = np.where(mp, p - a, 0), np.where(mn, a - n, 0)
            g = (gp + gn_) / np.maximum(mp.astype(np.float32) + mn, 1)
            out.append(sg * g[m])
        return out

    def normal(self, h):
        """Normal fina + relieve h (m) → espacio tangente de la malla del juego con el marco por derivadas de three
        (T ∝ grad u, B ∝ grad v, escalados por el mayor). +Y = +v hacia arriba en la imagen."""
        gu, gv = self.gradiente(h)
        Tu, Tv, NL = self.Tu, self.Tv, self.NL
        Tu = Tu - (Tu * NL).sum(1, keepdims=True) * NL
        Tv = Tv - (Tv * NL).sum(1, keepdims=True) * NL
        a, b, c = (Tu * Tu).sum(1), (Tu * Tv).sum(1), (Tv * Tv).sum(1)
        det = np.maximum(a * c - b * b, 1e-20)
        Gu = (Tu * c[:, None] - Tv * b[:, None]) / det[:, None]     # grad u (px/m)
        Gv = (Tv * a[:, None] - Tu * b[:, None]) / det[:, None]
        n = self.N - Gu * gu[:, None] - Gv * gv[:, None]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        # el marco de three usa grad en uv (no en px): el atlas es isótropo en px, así que la proporción es la misma
        s = 1.0 / np.sqrt(np.maximum(np.maximum((Gu * Gu).sum(1), (Gv * Gv).sum(1)), 1e-20))
        T, B = Gu * s[:, None], Gv * s[:, None]
        # resolver T·x + B·y + NL·z = n
        z = (n * NL).sum(1)
        r = n - z[:, None] * NL
        tt, tb, bb = (T * T).sum(1), (T * B).sum(1), (B * B).sum(1)
        d = np.maximum(tt * bb - tb * tb, 1e-9)
        rt, rb = (r * T).sum(1), (r * B).sum(1)
        x, y = (rt * bb - rb * tb) / d, (rb * tt - rt * tb) / d
        o = np.stack([np.clip(x, -1.2, 1.2), np.clip(y, -1.2, 1.2), np.maximum(z, 0.30)], 1)   # sin picos donde la uv se estrecha
        o[self.falta] = (0, 0, 1)
        return o / np.linalg.norm(o, axis=1, keepdims=True)


def caja(a, r):
    """Desenfoque de caja separable con sumas acumuladas (H, W, C)."""
    for ax in (0, 1):
        p = [(0, 0)] * 3
        p[ax] = (r + 1, r)
        c = np.cumsum(np.pad(a, p), axis=ax, dtype=np.float64)
        n = a.shape[ax]
        i1 = np.arange(n) + 2 * r + 1
        i0 = np.arange(n)
        a = ((np.take(c, i1, ax) - np.take(c, i0, ax)) / (2 * r + 1)).astype(np.float32)
    return a


# ------------------------------------------------------------------------------------------------ piel
_FOTO = {}


def foto(nombre):
    if nombre not in _FOTO:
        d = os.path.join(MH, nombre)
        f = [x for x in sorted(os.listdir(d)) if x.endswith('.png')][0]
        _FOTO[nombre] = HT.srgb_to_lin(HT.load_image(os.path.join(d, f))[..., :3]).astype(np.float32)
    return _FOTO[nombre]


def zonas(P0, N0):
    """Máscaras de zona en coordenadas canónicas."""
    x, y, z = np.abs(P0[:, 0]), P0[:, 1], P0[:, 2]
    fr = sst(-0.080, -0.095, y)
    g = lambda cx, cz, sx, sz: np.exp(-((x - cx) / sx) ** 2 - ((z - cz) / sz) ** 2) * fr
    Z = dict(
        nariz=np.clip(g(0, 1.640, 0.015, 0.017) + g(0, 1.662, 0.008, 0.012), 0, 1),
        punta=g(0, 1.637, 0.012, 0.010), frente=g(0, 1.722, 0.040, 0.020), entrecejo=g(0, 1.694, 0.013, 0.012),
        mejilla=np.exp(-((x - 0.045) / 0.021) ** 2 - ((z - 1.645) / 0.020) ** 2) * sst(-0.07, -0.10, y),
        ojera=g(0.031, 1.6625, 0.016, 0.0062), parpado=g(0.032, 1.6850, 0.016, 0.0055),
        orbita=g(0.032, 1.676, 0.024, 0.016),
        oreja=np.exp(-((x - 0.0915) / 0.020) ** 2 - ((y + 0.045) / 0.020) ** 2 - ((z - 1.657) / 0.032) ** 2),
        menton=g(0, 1.573, 0.020, 0.012), bigote=g(0, 1.622, 0.022, 0.006))
    r = np.hypot(x / 0.0240, (z - 1.6050) / np.where(z > 1.6050, 0.0128, 0.0118))
    Z['labio'] = sst(1.06, 0.92, r) * (y < -0.122) * sst(0.0270, 0.0225, x)
    Z['labio_borde'] = np.exp(-((r - 1.0) / 0.09) ** 2) * (y < -0.122)
    Z['T'] = np.clip(Z['nariz'] + 0.8 * Z['frente'] + 0.7 * Z['entrecejo'] + 0.45 * Z['menton'], 0, 1)
    return Z


def lineas(P0, N0):
    """Dirección de las líneas de tensión de la piel (Langer), tangente: horizontales en la frente, en abanico junto a los
    ojos, oblicuas en la mejilla, radiales en los labios, horizontales en el cuello."""
    x, y, z = P0[:, 0], P0[:, 1], P0[:, 2]
    a, sg = np.abs(x), np.sign(x) + (x == 0)
    H = np.stack([np.ones_like(x), 0 * x, 0 * x], 1)
    ob = np.stack([sg * 0.55, 0 * x, -np.ones_like(x)], 1)                                      # mejilla: baja hacia fuera
    ab = np.stack([(a - 0.036) * sg, 0 * x, z - 1.6768], 1)                                     # radial desde el ojo
    ab /= np.maximum(np.linalg.norm(ab, axis=1, keepdims=True), 1e-6)
    V = np.stack([0 * x, 0 * x, np.ones_like(x)], 1)
    ko = (np.exp(-((a - 0.056) / 0.013) ** 2 - ((z - 1.676) / 0.017) ** 2))[:, None]
    km = (sst(0.018, 0.034, a) * sst(1.672, 1.655, z) * sst(1.575, 1.59, z))[:, None]
    kl = (np.exp(-(a / 0.028) ** 4 - ((z - 1.605) / 0.017) ** 4) * (y < -0.12))[:, None]
    f = H * (1 - km) + ob * km
    f = f * (1 - ko) + ab * ko
    f = f * (1 - kl) + V * kl
    f = f - (f * N0).sum(1, keepdims=True) * N0
    return f / np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9)


def salpica(C, n, rmin, rmax, seed, zona, pot=1.0):
    """n manchas redondeadas irregulares sembradas en la cara: perfil 0..1 por téxel."""
    rg = np.random.default_rng(seed)
    k = np.nonzero(zona > 0.35)[0]
    out = np.zeros(len(C.P0), dtype=np.float32)
    if len(k) == 0 or n == 0:
        return out
    cen = C.P0[rg.choice(k, n)]
    for c in cen:
        r = rmin + (rmax - rmin) * rg.random() ** 2
        d2 = ((C.P0 - c) ** 2).sum(1)
        j = np.nonzero(d2 < (2.2 * r) ** 2)[0]
        if len(j) == 0:
            continue
        w = 1 + 0.35 * gn(C.P0[j], 0.9 / r, seed + 5)
        out[j] = np.maximum(out[j], np.exp(-(np.sqrt(d2[j]) / (r * w)) ** 4) * rg.uniform(0.6, 1.0))
    return out ** pot


def piel(C, work):
    fid = C.fid
    S, cfg, s = PIEL[fid], HC.PELO[fid], HC.CARAS[fid]['s']
    P0, N0 = C.P0, C.N0
    n = len(P0)
    seed = 1000 * int(fid[1:])
    Z = zonas(P0, N0)
    x, y, z = np.abs(P0[:, 0]), P0[:, 1], P0[:, 2]
    boca = C.zona == 1
    cara = sst(-0.05, -0.09, y)
    f = lineas(P0, N0)
    lat = np.cross(N0, f)
    barba = HC.zona_barba(P0, cfg['barba'] or 'rala') * ~boca
    barba_tot = HC.zona_barba(P0, 'cerrada') * ~boca
    cuero = HC.zona_pelo(P0) * ~boca
    ceja = HC.zona_ceja(P0, cfg['ceja'], cfg['mella'])

    # ---------------------------------------------------------------- relieve fino (metros)
    h = np.zeros(n, dtype=np.float32)
    # surcos de tensión: dos familias de rayitas alargadas, más hondas en frente, ojos y cuello
    edad = 0.5 + 0.55 * s['frente']
    a1 = 1 - np.abs(gn(estira(P0, f, 5.0), 900.0, seed + 1))
    a2 = 1 - np.abs(gn(estira(P0, lat, 2.6), 1150.0, seed + 2))
    a3 = 1 - np.abs(gn(estira(P0, f, 6.0), 430.0, seed + 3))
    kw = 0.45 + 0.75 * Z['orbita'] * edad + 0.35 * Z['frente'] * edad + 0.4 * sst(1.575, 1.55, z) + 0.2 * Z['mejilla']
    h -= (a1 ** 6 * 0.000042 + a2 ** 6 * 0.000024) * kw
    h -= a3 ** 9 * 0.000060 * kw * edad
    # poros: hoyitos en nariz, mejillas y frente; estirados en la mejilla
    kp = np.clip(0.30 + 1.0 * Z['nariz'] + 0.85 * Z['mejilla'] + 0.45 * Z['frente'] + 0.6 * Z['menton'] - 0.5 * Z['parpado'] - 0.5 * Z['ojera'], 0.05, 1.3) * S['poro']
    d1, hid = celdas(estira(P0, f, 1.35), 1250.0, seed + 4)
    poro = np.exp(-(d1 / 0.30) ** 2) * (0.35 + 0.65 * hid)
    h -= poro * 0.000088 * kp * cara
    d2, hid2 = celdas(P0, 620.0, seed + 7)
    pg = np.exp(-(d2 / 0.20) ** 2) * (hid2 > 0.45)
    h -= pg * 0.000110 * np.clip(Z['nariz'] * 1.2 + 0.6 * Z['mejilla'], 0, 1) * S['poro']
    # granulado general
    h += gn(P0, 520.0, seed + 9) * 0.000030 + gn(P0, 240.0, seed + 10) * 0.000045
    # labios: estrías verticales y pielecitas
    es = 1 - np.abs(gn(estira(P0, np.tile([0.0, 0.0, 1.0], (n, 1)), 7.0), 700.0, seed + 11))
    h -= Z['labio'] * (es ** 4) * 0.00011
    h += Z['labio_borde'] * 0.00020 * (1 - 0.4 * s['frente'])
    # folículos de la barba y del cráneo (granitos)
    d3, hid3 = celdas(P0, 1450.0, seed + 12)
    fol = np.exp(-(d3 / 0.33) ** 2)
    h += fol * 0.000030 * np.maximum(barba_tot, 0.7 * cuero)
    # acné (juventud) y costras
    gran = salpica(C, S['acne'], 0.0008, 0.0021, seed + 20, np.maximum(Z['mejilla'], 0.8 * Z['frente']) * cara)
    h += gran * 0.00022
    lun = salpica(C, S['lunares'], 0.0007, 0.0017, seed + 21, cara * (1 - Z['labio']) * (1 - cuero))
    h += lun * 0.00012
    # gotas y regueros de sudor
    gota = np.zeros(n, dtype=np.float32)
    ds, hs_ = celdas(estira(P0, np.tile([0.0, 0.0, 1.0], (n, 1)), 1.5), 330.0, seed + 30)
    kd = np.clip(Z['frente'] + 0.7 * Z['bigote'] + 0.6 * Z['nariz'] + 0.7 * np.exp(-((x - 0.060) / 0.012) ** 2 - ((z - 1.695) / 0.03) ** 2) * cara, 0, 1)
    gota = sst(0.34, 0.16, ds) * (hs_ > 1 - 0.15 * S['sudor']) * kd
    h += gota * 0.00011
    # cicatriz: ya está en la malla; aquí la textura lisa
    cic = cicatriz(C, s.get('cicatriz'))

    # ---------------------------------------------------------------- color
    tot = sum(S['fotos'].values())
    A = sum(HT.sample(foto(k), C.uvmh) * (w / tot) for k, w in S['fotos'].items()).astype(np.float32)
    # la foto trae pelo en el cráneo y restos de barba: solo se usa su color suave; el detalle fino es nuestro
    r = max(2, int(5 * C.esc))
    det = A / np.maximum(C.suaviza(A, r), 1e-4)
    A = C.suaviza(A, r)
    ref = np.median(A[(Z['frente'] > 0.6)], axis=0)
    # el cuero cabelludo de la foto se cambia por piel
    A = A + (ref * np.array([0.92, 0.88, 0.86]) - A) * np.clip(cuero, 0, 1)[:, None]
    A = A * (1 + (np.clip(det, 0.7, 1.3) - 1) * 0.55 * (1 - cuero)[:, None])
    A = A * np.array(S['tono'], dtype=np.float32)
    ref = ref * np.array(S['tono'])
    osc = float(np.clip((0.30 - lum(ref)) / 0.22, 0, 1))     # piel oscura: el riego se nota menos

    def mancha(k, col):                                      # col: multiplicador rgb con k = 1
        nonlocal A
        A = A * (1 + (np.asarray(col, dtype=np.float32) - 1) * np.asarray(k, dtype=np.float32)[:, None])
    riego = (1 - 0.6 * osc) * S['rojo']
    nb = 0.55 + 0.75 * np.clip(0.5 + 0.9 * fb(P0, 75.0, 3, seed + 40), 0, 1)
    fl = np.clip(0.50 * Z['mejilla'] + 0.50 * Z['nariz'] + 0.45 * Z['oreja'] + 0.25 * Z['menton'] + 0.2 * Z['entrecejo'], 0, 1) * nb
    mancha(fl * riego, (0.99, 0.74, 0.70))
    mancha(np.clip(fb(P0, 150.0, 3, seed + 41) * 0.9 + 0.25, 0, 1) * riego * 0.55 * cara, (1.0, 0.84, 0.82))
    mancha(np.clip(fb(P0, 60.0, 2, seed + 42) * 0.9 + 0.2, 0, 1) * 0.6, (0.93, 0.92, 0.86))          # melanina irregular
    mancha(np.clip(fb(P0, 420.0, 2, seed + 43), -1, 1), (0.94, 0.90, 0.90))                           # grano fino
    mancha(Z['frente'] * 0.5, (1.0, 1.0, 0.92))
    # ojeras violáceas y párpados finos
    mancha(Z['ojera'] * S['ojera'] * (0.8 + 0.4 * nb), (0.74, 0.62, 0.68))
    mancha(Z['parpado'] * (0.35 + 0.4 * S['ojera']), (0.84, 0.70, 0.70))
    # capilares rotos en nariz y pómulos
    if S['capil']:
        rid = 1 - np.abs(gn(P0 + 0.0012 * np.stack([gn(P0, 300.0, seed + k) for k in (44, 45, 46)], 1), 330.0, seed + 47))
        cp = sst(0.955, 0.992, rid) * np.clip(Z['nariz'] * 1.1 + Z['mejilla'] * 0.9, 0, 1) * sst(-0.1, 0.35, fb(P0, 110.0, 2, seed + 48))
        mancha(cp * S['capil'] * 0.8, (0.86, 0.45, 0.42))
    # pecas, manchas de sol, lunares, granos
    if S['pecas']:
        for fr, rr, k in ((520.0, 0.30, 0.75), (300.0, 0.27, 0.9)):
            dp, hp = celdas(P0, fr, seed + int(fr))
            pe = sst(rr, rr * 0.45, dp + 0.10 * gn(P0, 1400.0, seed + 50)) * (hp > 1 - 0.62 * S['pecas'])
            zp = np.clip(1.2 * Z['nariz'] + 1.1 * Z['mejilla'] + 0.55 * Z['frente'] + 0.25 * cara, 0, 1)
            mancha(pe * zp * k, (0.66, 0.50, 0.40))
    ms = salpica(C, int(26 * S['manchas']), 0.0015, 0.0050, seed + 51, np.maximum(Z['frente'], np.maximum(Z['mejilla'], cuero * 0.6)))
    mancha(ms * 0.55 * min(1, S['manchas'] + 0.2), (0.74, 0.62, 0.52))
    mancha(lun * 0.95, (0.30, 0.20, 0.16))
    mancha(gran, (0.95, 0.56, 0.52))
    mancha(np.clip(cic, 0, 1), (1.05, 0.84, 0.82))
    # poros y surcos: algo más oscuros y rojizos
    mancha(poro * kp * cara * 0.85, (0.80, 0.70, 0.66))
    mancha(pg * np.clip(Z['nariz'], 0, 1) * 0.8 * S['poro'], (0.58, 0.46, 0.40))
    mancha(np.clip(a3 ** 9 * kw * edad, 0, 1) * 0.45, (0.80, 0.70, 0.66))
    hs = C.Hg - C.suaviza(C.Hg.astype(np.float32), max(2, int(9 * C.esc)))
    surco = np.clip(-hs / 0.00045, 0, 1)
    mancha(surco * 0.55, (0.72, 0.58, 0.54))
    mancha(np.clip(hs / 0.0006, 0, 1) * 0.25, (1.08, 1.04, 1.02))
    # labios: bermellón irregular, seco
    lc = (lum(ref) * np.array([1.50, 0.80, 0.76]) * 0.45 + ref * np.array([0.88, 0.62, 0.62]) * 0.50) * (1 - 0.10 * osc)
    lc = lc * (1.0 if fid != 'f2' else 0.88)
    lk = Z['labio'] * (0.66 if osc < 0.5 else 0.55)
    A = A + (lc * (0.88 + 0.22 * (es - 0.5))[:, None] * (0.9 + 0.2 * nb)[:, None] - A) * lk[:, None]
    mancha(Z['labio'] * np.exp(-((z - (1.6047 - 1.2 * x ** 2)) / 0.0011) ** 2), (0.55, 0.38, 0.36))   # línea de la boca
    mancha(Z['labio'] * np.clip(es ** 4, 0, 1) * 0.35, (0.74, 0.62, 0.60))

    # ---------------------------------------------------------------- borde del párpado
    dm = np.full(n, 9.0, dtype=np.float32)
    for o in C.ojos:
        q = C.P - o[:3]
        fr = q[:, 1] < -0.2 * o[3]
        dm = np.where(fr, np.minimum(dm, np.linalg.norm(q, axis=1) - o[3]), dm)
    borde = sst(0.0017, 0.0004, dm) * Z['orbita'] ** 0.3
    alto = z > 1.6772
    mancha(borde, (0.98, 0.72, 0.68))
    raiz = np.exp(-((dm - 0.0013) / 0.00055) ** 2) * (Z['orbita'] > 0.2)
    mancha(raiz * np.where(alto, 0.85, 0.35), (0.22, 0.17, 0.15))

    # ---------------------------------------------------------------- pelo pintado (sombra de raíz bajo las tarjetas)
    pelo = lin(cfg['color'])
    canas = cfg['canas']
    fb_ = HC.flujo(P0, 'barba')
    fb_ = fb_ - (fb_ * N0).sum(1, keepdims=True) * N0
    fb_ /= np.maximum(np.linalg.norm(fb_, axis=1, keepdims=True), 1e-9)
    fp_ = HC.flujo(P0, 'pelo')
    fp_ = fp_ - (fp_ * N0).sum(1, keepdims=True) * N0
    fp_ /= np.maximum(np.linalg.norm(fp_, axis=1, keepdims=True), 1e-9)
    # hebras: crestas de ruido muy estiradas a favor del pelo (0,9 y 0,6 mm entre hebras); el umbral sigue la densidad de la zona
    hebra = lambda f_, k1, k2, s0: np.maximum(1 - np.abs(gn(estira(P0, f_, k1), 620.0, s0)) * 1.5, 1 - np.abs(gn(estira(P0, f_, k2), 900.0, s0 + 1)) * 1.6)
    heb = np.clip(hebra(fb_, 6.0, 5.0, seed + 60), 0, 1)
    hep = np.clip(hebra(fp_, 7.0, 6.0, seed + 62), 0, 1)
    con = lambda h_, dens: sst(1.02 - dens, 1.30 - dens, h_) * sst(0.0, 0.10, dens)
    azul = {'cerrada': 0.52, 'perilla': 0.30, 'rala': 0.26, None: 0.12}[cfg['barba']]
    sombra = barba * azul + (barba_tot * 0.12 if cfg['barba'] in ('perilla', None) else 0)
    mm = 0.001 * float(np.median(1.0 / np.maximum(np.linalg.norm(C.Tu, axis=1), 1e-7)))      # px por milímetro
    lisa = lambda q, r_mm: C.suaviza(q.astype(np.float32), max(1, int(round(r_mm * mm * 0.8))))
    sombra = lisa(sombra, 3.0) * ~boca * (1 - 0.8 * Z['labio'])                              # la raíz bajo la piel se funde en 3-5 mm
    A = A + (A * np.array([0.62, 0.57, 0.57]) * (1 - 0.25 * osc) - A) * np.clip(sombra * 1.3, 0, 1)[:, None]
    # pelo corto dibujado pelo a pelo. La zona entra con un degradado de varios milímetros y por fuera quedan pelillos sueltos: es lo que hay
    # debajo del borde de las tarjetas, así que el borde no se ve como un recorte
    nolabio = ~boca * (1 - np.clip(1.6 * Z['labio'], 0, 1))
    degr = lambda q, dentro, fuera: np.clip(0.75 * lisa(q, dentro) ** 1.3 + 0.35 * lisa(q, fuera), 0, 1)
    corte = cfg['corte']
    tipo = cfg['barba']
    zb = degr(barba, 2.2, 5.5) * nolabio if tipo else np.zeros(n)
    cb, tb, m1 = pelillos(C, zb, fb_, {'cerrada': 210, 'perilla': 120, 'rala': 95, None: 0}[tipo], np.clip(0.0022 + 0.0030 * zb, 0, 0.0052), 0.00021, seed + 60) \
        if tipo else (np.zeros(n), np.zeros(n), 0)
    kb = np.clip(cb * 1.15, 0, 1) * 0.94
    if tipo in ('perilla', None):                            # sombra de afeitado en el resto: solo la punta de cada pelo
        c2, _, _ = pelillos(C, degr(barba_tot, 3, 6) * nolabio * (1 - zb), fb_, 60 if tipo else 34, np.full(n, 0.0007), 0.00020, seed + 61)
        kb = np.maximum(kb, c2 * 0.55)
    if tipo == 'cerrada':                                    # bajo la barba tupida casi no se ve piel
        kb = np.maximum(kb, 0.88 * sst(0.45, 0.98, lisa(barba, 2.5)) * nolabio)
    zc = degr(cuero, 2.5, 6.0) * ~boca
    if fid == 'f4':                                          # entradas y coronilla clareando
        zc = zc * (1 - 0.55 * sst(1.735, 1.76, z))
    cc, tc, m2 = pelillos(C, zc, fp_, 60 if corte == 0 else 200, np.clip(0.0009 if corte == 0 else 0.0024 + 0.0034 * zc, 0, 0.0055) * np.ones(n), 0.00021, seed + 62)
    kc = np.maximum(np.clip(cc * 1.15, 0, 1) * (0.6 if corte == 0 else 0.94), sst(0.5, 0.98, lisa(cuero, 3.0)) * (0.20 if corte == 0 else 0.84))
    fc_ = HC.flujo(P0, 'ceja')
    fc_ = fc_ - (fc_ * N0).sum(1, keepdims=True) * N0
    fc_ /= np.maximum(np.linalg.norm(fc_, axis=1, keepdims=True), 1e-9)
    zj = np.clip(0.9 * lisa(ceja, 0.5) + 0.25 * lisa(ceja, 1.4), 0, 1)
    cj, tj, m3 = pelillos(C, zj, fc_, 330, 0.0030 + 0.0022 * zj, 0.00022, seed + 65)
    kj = np.clip(0.26 * lisa(ceja, 0.9) + 0.95 * cj, 0, 0.92)
    print('  pelillos', fid, 'barba', m1, 'cráneo', m2, 'cejas', m3, 'px/mm', round(mm, 2), flush=True)
    kh = np.clip(np.maximum(np.maximum(kb, kc), kj), 0, 0.95)
    entre = lambda t_, c_: t_ * np.clip(c_ * 1.3, 0, 1) + 0.12 * (1 - np.clip(c_ * 1.3, 0, 1))      # entre pelo y pelo, el fondo es más oscuro
    tono_ = np.where(kb >= np.maximum(kc, kj), entre(tb, cb), np.where(kc >= kj, entre(tc, cc), tj))
    gris = np.clip(canas * (0.6 + 1.1 * gn(P0, 1500.0, seed + 66) + 0.5 * Z['menton']), 0, 1)[:, None]
    if canas > 0.3:                                          # pelo cano: unos pelos blancos y otros oscuros, no una media
        gris = np.clip(0.45 * gris + sst(0.50, 0.62, tono_)[:, None] * min(1, canas * 1.5), 0, 1)
    gris = gris * (1 - 0.62 * np.clip(ceja * 2, 0, 1))[:, None]              # las cejas encanecen después
    pcol = pelo * (0.70 + 1.1 * np.clip(tono_, 0, 0.9))[:, None] * (1 - gris) + np.array([0.36, 0.35, 0.34]) * gris
    A = A + (pcol - A) * kh[:, None]

    # ---------------------------------------------------------------- suciedad, polvo, pintura
    if S['pintura']:
        k, col = pintura(P0, seed)
        desg = np.clip(0.86 - 0.40 * poro * kp - 0.30 * surco + 0.16 * fb(P0, 130.0, 3, seed + 70) - 0.35 * gota - 0.35 * Z['labio'], 0, 1)
        # con poca carga solo agarra en el relieve del poro: el borde se deshace en la textura de la piel
        fino = 0.5 + 0.5 * gn(P0, 900.0, seed + 74)
        k = np.clip(k * (1 + 0.55 * (fino - 0.5) * sst(1.0, 0.45, k)), 0, 1)
        kk = k * desg * (1 - 0.65 * kh)
        A = A + (col * (0.85 + 0.3 * nb)[:, None] - A) * (kk * 0.80)[:, None]
    else:
        kk = np.zeros(n)
    pol = np.clip(fb(P0, 55.0, 4, seed + 71) * 1.3 + 0.18, 0, 1) * S['polvo']
    tizne = np.clip(fb(P0 + 3.0, 38.0, 4, seed + 72) * 1.6 - 0.45, 0, 1) * S['polvo'] * cara
    pmask = pol * (0.55 * cara + 0.35 * cuero + 0.35 * sst(1.57, 1.55, z)) * (1 - 0.8 * Z['labio']) * (1 - 0.7 * Z['orbita'])
    A = A + (np.array([0.36, 0.29, 0.21]) * (0.6 + 0.6 * lum(ref) / 0.3) - A) * (0.20 * pmask)[:, None]
    A = A * (1 - (0.34 * tizne * (1 - 0.6 * Z['labio']))[:, None] * np.array([0.8, 0.95, 1.0]))
    mancha(surco * S['polvo'] * 0.5, (0.72, 0.68, 0.64))
    # interior de la boca y narinas
    fondo = np.clip((-0.095 - y) / 0.04, 0.06, 1)             # 1 en las encías, casi 0 en la garganta
    A = np.where(boca[:, None], np.array([0.24, 0.045, 0.036]) * np.clip(fondo * 1.3, 0.25, 1)[:, None], A)
    nar = sst(0.30, 0.12, C.ao) * (np.abs(x) < 0.018) * (y < -0.12)
    mancha(nar, (0.45, 0.25, 0.22))
    A = A * (0.72 + 0.28 * C.ao)[:, None]

    # ---------------------------------------------------------------- rugosidad (la grasa baja la rugosidad: el material
    # saca de ahí el segundo lóbulo especular) y transluminiscencia
    R = 0.545 - 0.150 * np.clip(Z['T'], 0, 1) * S['grasa'] - 0.045 * Z['mejilla'] + 0.03 * Z['oreja']
    R = R + 0.05 * poro * kp + 0.06 * gn(P0, 180.0, seed + 80) * 0.6 + 0.045 * fb(P0, 700.0, 2, seed + 81)
    R = R + 0.10 * pmask + 0.12 * kk + 0.05 * tizne
    R = R + (0.40 + 0.08 * (es - 0.5) - R) * Z['labio'] * 0.9
    R = np.where(cic > 0.3, R - 0.07, R)
    brillo = np.clip(fb(P0, 28.0, 2, seed + 82) * 0.8 + 0.5, 0, 1) * np.clip(Z['T'] + 0.35 * cara, 0, 1) * S['sudor']
    R = R - 0.10 * brillo
    R = R + (0.24 - R) * gota
    R = R + (0.60 - R) * np.clip(kh, 0, 1) * 0.8
    R = R + (0.14 - R) * borde
    R = np.where(boca, 0.42, R)
    T = np.clip((0.0165 - C.gro) / 0.0125, 0, 1) * np.clip(1.2 * Z['oreja'] + 1.0 * Z['nariz'] + 0.7 * Z['parpado'] + 0.5 * Z['labio'], 0.12, 1)
    T = T * (1 - 0.7 * kh)
    alfa = 1 - 0.45 * kh
    orm = np.stack([np.where(boca, 0.03 + 0.42 * fondo ** 1.5, C.ao * (1 - 0.35 * surco)), np.clip(R, 0.12, 0.85), T], 1)
    return np.clip(A, 0.002, 0.95), alfa, h * ~boca, orm


def pelillos(C, dens, dire, n_cm2, largo, ancho, seed):
    """Pelo corto dibujado en la piel: trazos sueltos que nacen según dens (0..1) y siguen la dirección dire (n, 3). n_cm2: pelos por cm² con
    densidad 1; largo (n,) y ancho en metros. Devuelve cobertura 0..1 y tono 0..1 por téxel."""
    from PIL import Image, ImageDraw
    rg = np.random.default_rng(seed)
    area = np.linalg.norm(np.cross(C.Tu, C.Tv), axis=1) * 1e4                      # cm² por téxel
    esp = np.clip(dens, 0, 1) * np.clip(area, 0, np.quantile(area, 0.99)) * n_cm2
    i = np.flatnonzero(rg.random(len(esp)) < esp)
    ys, xs = np.nonzero(C.m)
    # dirección en px: mínimos cuadrados de d = Tu a + Tv b
    d = dire[i] + rg.normal(0, 0.24, (len(i), 3))
    a, b, c = (C.Tu[i] ** 2).sum(1), (C.Tu[i] * C.Tv[i]).sum(1), (C.Tv[i] ** 2).sum(1)
    du, dv = (C.Tu[i] * d).sum(1), (C.Tv[i] * d).sum(1)
    det = np.maximum(a * c - b * b, 1e-20)
    p = np.stack([(du * c - dv * b) / det, -(dv * a - du * b) / det], 1)           # +v va hacia arriba en la imagen
    lar = np.asarray(largo)[i] * rg.uniform(0.6, 1.15, len(i))
    p = p * lar[:, None]
    q = np.linalg.norm(p, axis=1, keepdims=True)
    p = p * np.minimum(1, 26 * C.esc / np.maximum(q, 1e-6))
    ss = 4
    W, H = C.W * ss, C.H * ss
    ima, imt = Image.new('L', (W, H), 0), Image.new('L', (W, H), 128)
    da, dt = ImageDraw.Draw(ima), ImageDraw.Draw(imt)
    pxm = np.median(1.0 / np.maximum(np.linalg.norm(C.Tu, axis=1), 1e-7))          # px por metro
    w = max(1, int(round(ancho * pxm * ss)))
    x0, y0 = (xs[i] + rg.random(len(i))) * ss, (ys[i] + rg.random(len(i))) * ss
    tono = rg.integers(70, 226, len(i))
    cv = rg.normal(0, 0.16, len(i))
    for k in range(len(i)):
        P = [(x0[k], y0[k])]
        for t in (0.5, 1.0):
            P.append((x0[k] + (p[k, 0] * t - p[k, 1] * cv[k] * t * t) * ss, y0[k] + (p[k, 1] * t + p[k, 0] * cv[k] * t * t) * ss))
        da.line(P[:2], fill=255, width=w)
        da.line(P[1:], fill=205, width=max(1, w - 1))
        dt.line(P, fill=int(tono[k]), width=w)
    f = lambda im: np.asarray(im, dtype=np.float32).reshape(C.H, ss, C.W, ss).mean((1, 3)) / 255.0
    return f(ima)[C.m], f(imt)[C.m], len(i)


def cicatriz(C, cual):
    L = {'ceja': [[(-0.0405, 1.7020), (-0.0385, 1.6945), (-0.0372, 1.6880)], [(-0.0385, 1.6610), (-0.0402, 1.6530), (-0.0440, 1.6440)]],
         'labio': [[(0.0130, 1.6275), (0.0122, 1.6215), (0.0132, 1.6155), (0.0128, 1.6100)]],
         'menton': [[(0.0060, 1.5760), (0.0115, 1.5735), (0.0165, 1.5745)]]}.get(cual, [])
    out = np.zeros(len(C.P0), dtype=np.float32)
    x, z, y = C.P0[:, 0], C.P0[:, 2], C.P0[:, 1]
    for pts in L:
        q = HC.Lienzo.curva(np.array(pts), 16)
        d = np.full(len(x), 9.0)
        for a, b in zip(q[:-1], q[1:]):
            ab = b - a
            t = np.clip(((x - a[0]) * ab[0] + (z - a[1]) * ab[1]) / (ab @ ab), 0, 1)
            d = np.minimum(d, np.hypot(x - a[0] - t * ab[0], z - a[1] - t * ab[1]))
        out = np.maximum(out, np.exp(-(d / 0.0011) ** 2) * (y < -0.09))
    return out


def pintura(P0, seed):
    """Pintura de camuflaje aplicada con los dedos: brochazos sueltos de dos tonos, anchos y rotos, distintos en cada lado."""
    x, y, z = P0[:, 0], P0[:, 1], P0[:, 2]
    wx, wz = 0.0045 * fb(P0, 85.0, 3, seed + 91), 0.0045 * fb(P0, 85.0, 3, seed + 92)
    X, Z = x + wx, z + wz
    oliva, pardo = lin('#4a4c30'), lin('#2b231b')
    T = [([(-0.060, 1.722), (-0.030, 1.716), (0.012, 1.700)], 0.0115, oliva), ([(0.030, 1.742), (0.052, 1.722), (0.066, 1.696)], 0.0105, pardo),
         ([(0.062, 1.668), (0.034, 1.656), (0.004, 1.650), (-0.012, 1.655)], 0.0085, pardo), ([(-0.018, 1.640), (-0.044, 1.632), (-0.070, 1.612)], 0.0125, oliva),
         ([(0.074, 1.636), (0.056, 1.612), (0.040, 1.590)], 0.0110, oliva), ([(0.014, 1.590), (-0.010, 1.575), (-0.034, 1.570)], 0.0090, pardo),
         ([(-0.080, 1.690), (-0.074, 1.660)], 0.0085, pardo), ([(-0.045, 1.548), (0.0, 1.538), (0.040, 1.552)], 0.0110, oliva)]
    k, col = np.zeros(len(x)), np.zeros((len(x), 3))
    for j, (pts, an, tono) in enumerate(T):
        q = HC.Lienzo.curva(np.array(pts), 14)
        d, s_, L = np.full(len(x), 9.0), np.zeros(len(x)), 0.0
        for a, b in zip(q[:-1], q[1:]):
            ab = b - a
            l = np.linalg.norm(ab)
            t = np.clip(((X - a[0]) * ab[0] + (Z - a[1]) * ab[1]) / (l * l), 0, 1)
            e = np.hypot(X - a[0] - t * ab[0], Z - a[1] - t * ab[1])
            m = e < d
            d[m], s_[m] = e[m], L + t[m] * l
            L += l
        # arrastre de los dedos: surcos a lo largo de la pasada
        raya = gn(np.stack([s_ * 0.10, d, 0 * d + j * 0.013], 1), 420.0, seed + 93)
        # la grasa se queda sin carga hacia el borde: degradado de 4-5 mm, comido por la pasada del dedo, sin contorno
        e = sst(an * 1.05 + 0.0008, an * 1.05 - 0.0042, d + 0.0010 * raya + 0.0012 * gn(P0, 210.0, seed + 94 + j)) ** 1.25
        e = e * (0.86 + 0.14 * raya * sst(0.95, 0.35, e))
        col += tono * e[:, None] * (1 - k)[:, None]              # donde se cruzan dos tonos, se mezclan
        k = k + e * (1 - k)
    cara = sst(-0.045, -0.075, y) * sst(1.53, 1.545, z)
    ojo = np.exp(-((np.abs(x) - 0.032) / 0.017) ** 4 - ((z - 1.676) / 0.0085) ** 4)
    return k * cara * (1 - 0.9 * ojo), col / np.maximum(k, 1e-3)[:, None]


# ------------------------------------------------------------------------------------------------ ojos, boca, mechones
def rect_px(nombre, esc):
    x0, y0, x1, y1 = HC.RECT[nombre]
    return [int(round(v * esc)) for v in (x0, y0, x1, y1)]


def ojo(fid, esc):
    """Disco del globo ocular: esclerótica con venas, limbo, iris de fibras y pupila; oclusión de los párpados."""
    S = PIEL[fid]
    x0, y0, x1, y1 = HC.RECT['ojo']
    W, H = int(round((x1 - x0) * esc)), int(round((y1 - y0) * esc))
    ss = 3
    X, Y = np.meshgrid((np.arange(W * ss) + 0.5) / ss / esc, (np.arange(H * ss) + 0.5) / ss / esc)
    X, Y = X - (x1 - x0) / 2, (y1 - y0) / 2 - Y
    rr = (x1 - x0) / 2 - 3
    rho = np.hypot(X, Y) / rr
    ph = np.arctan2(Y, X)
    th = np.clip(rho, 0, 1.1) ** (1 / 0.72) * HC.TH_MAX
    tl = np.arcsin(HC.IRIS_R / 0.0155)
    r = th / tl                                              # 1 = limbo
    q = np.stack([np.cos(ph), np.sin(ph), 0 * ph], -1).reshape(-1, 3)
    rf = r.reshape(-1)
    seed = 7000 + int(fid[1:])
    g = lambda P, f, s: gn(P.astype(np.float32), f, s).reshape(r.shape)
    c1, c2 = lin(S['iris'][0]), lin(S['iris'][1])
    fib = g(np.c_[q[:, :2] * 9.0, rf * 0.9], 1.0, seed) * 0.6 + g(np.c_[q[:, :2] * 22.0, rf * 1.5], 1.0, seed + 1) * 0.6
    cor = sst(0.52, 0.40, r + 0.05 * fib)                    # collarete
    k = np.clip(0.62 + 0.75 * fib + 0.35 * cor, 0, 1.6)[..., None]
    iris = (c2 + (c1 - c2) * np.clip(1.25 - r, 0, 1)[..., None]) * k * 1.7
    iris = iris + c1 * np.array([1.2, 0.95, 0.6]) * (cor * 0.35)[..., None]
    iris = iris * (1 - 0.72 * sst(0.80, 0.99, r))[..., None]
    # esclerótica: marfil, más rosada y oscura hacia los lados
    pb = np.c_[X.reshape(-1), Y.reshape(-1), 0 * rf] / rr
    esc_ = np.array([0.50, 0.43, 0.375]) * (1 - 0.10 * g(pb * 3, 1.0, seed + 2))[..., None]
    lados = sst(1.2, 2.6, r) * (np.abs(np.cos(ph)) ** 1.5)
    esc_ = esc_ * (1 + (np.array([0.88, 0.60, 0.55]) - 1) * (0.55 * lados)[..., None])
    wq = pb + 0.05 * np.stack([gn(pb.astype(np.float32), 6.0, seed + 3), gn(pb.astype(np.float32), 6.0, seed + 4), 0 * rf], 1)
    ven = np.maximum(0.7 * sst(0.975, 0.999, 1 - np.abs(gn(np.c_[wq[:, 0] * 2.2, wq[:, 1] * 6.0, 0 * rf].astype(np.float32), 1.6, seed + 5))),
                     0.5 * sst(0.965, 0.997, 1 - np.abs(gn(np.c_[wq[:, 0] * 4.0, wq[:, 1] * 11.0, 0 * rf].astype(np.float32), 1.6, seed + 6)))).reshape(r.shape)
    ven = ven * sst(1.25, 2.4, r) * (0.55 + 0.25 * S['ojera'])
    esc_ = esc_ * (1 + (np.array([0.85, 0.32, 0.28]) - 1) * ven[..., None])
    li = sst(0.965, 1.10, r)[..., None]
    c = iris * (1 - li) + esc_ * li
    pup = sst(0.315, 0.275, r)[..., None]
    c = c * (1 - pup) + 0.0035 * pup
    # sombra propia de los párpados (arriba más) y de los rincones
    zz = np.sin(th) * np.sin(ph) * 0.0155
    xx = np.sin(th) * np.cos(ph) * 0.0155
    som = 1 - 0.70 * sst(0.0008, 0.0060, zz) - 0.30 * sst(-0.0030, -0.0070, zz) - 0.42 * sst(0.0065, 0.0125, np.abs(xx))
    c = c * np.clip(som, 0.12, 1)[..., None]
    f = lambda a: a.reshape(H, ss, W, ss, -1).mean((1, 3))
    rug = 0.40 * (1 - li[..., 0]) + 0.24 * li[..., 0]
    alt = (0.35 * fib + 0.6 * cor) * (1 - li[..., 0]) * (1 - pup[..., 0])
    alt = f(alt[..., None])[..., 0]
    gx, gy = np.gradient(alt)[1], -np.gradient(alt)[0]
    nn = np.stack([-gx * 1.2, -gy * 1.2, np.ones_like(gx)], -1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    return f(c), nn, np.concatenate([f(np.clip(som, 0.25, 1)[..., None]), f(rug[..., None]), np.zeros((H, W, 1))], -1)


def dientes_tex(fid, esc):
    out = {}
    rg = np.random.default_rng(90 + int(fid[1:]))
    x0, y0, x1, y1 = HC.RECT['dientes']
    W, H = int(round((x1 - x0) * esc)), int(round((y1 - y0) * esc))
    X, Y = np.meshgrid((np.arange(W) + 0.5) / W, (np.arange(H) + 0.5) / H)
    sup = Y < 0.5
    v = np.where(sup, Y * 2, Y * 2 - 1)
    u = (X * 10) % 1.0
    i = np.floor(X * 10).astype(int).clip(0, 9)
    tono = (0.88 + 0.12 * rg.random(20))[np.where(sup, i, i + 10)]
    viejo = {'f4': 0.75, 'f5': 0.82, 'f1': 0.9}.get(fid, 1.0)
    d = np.array([0.52, 0.44, 0.32]) * np.array([1.0, viejo ** 0.7, viejo ** 1.6])
    c = d * (tono * (0.80 + 0.25 * v))[..., None]
    c = c * (1 - 0.70 * np.exp(-((np.minimum(u, 1 - u)) / 0.045) ** 2))[..., None]
    c = c * (1 - 0.6 * sst(0.22, 0.5, np.abs(X - 0.5)))[..., None]          # las muelas quedan en sombra tras la mejilla
    enc = sst(0.33, 0.26, v + 0.10 * np.cos(u * 2 * np.pi))[..., None]
    c = c * (1 - enc) + np.array([0.26, 0.075, 0.065]) * (0.8 + 0.3 * HF.vnoise3(np.c_[X.ravel() * 40, Y.ravel() * 20, 0 * X.ravel()], 1.0, 5).reshape(X.shape))[..., None] * enc
    out['dientes'] = (c, np.full((H, W), 0.22))
    x0, y0, x1, y1 = HC.RECT['lengua']
    W, H = int(round((x1 - x0) * esc)), int(round((y1 - y0) * esc))
    X, Y = np.meshgrid((np.arange(W) + 0.5) / W, (np.arange(H) + 0.5) / H)
    nz = gn(np.c_[X.ravel() * 60, Y.ravel() * 40, 0 * X.ravel()].astype(np.float32), 1.0, 6).reshape(X.shape)
    c = np.array([0.34, 0.115, 0.095]) * (0.85 + 0.25 * nz - 0.35 * np.exp(-((X - 0.5) / 0.03) ** 2))[..., None]
    out['lengua'] = (c, np.full((H, W), 0.36))
    return out


RALOS = dict(barba=2, corta=2, pelo=2, ceja=3)              # desde qué dibujo son «ralos» (los usa pelo_borde.py en las tarjetas del borde)


def mechones(fid, esc):
    """Hoja de mechones: hebras afinadas dibujadas a 6x y reducidas. Devuelve rgb lineal, alfa, normal (cilindros) y rugosidad."""
    from PIL import Image, ImageDraw
    cfg = HC.PELO[fid]
    rg = np.random.default_rng(4000 + int(fid[1:]))
    x0, y0, x1, y1 = HC.RECT['pelo']
    W, H = int(round((x1 - x0) * esc)), int(round((y1 - y0) * esc))
    ss = 6
    k = ss * esc
    ima = Image.new('L', (W * ss, H * ss), 0)
    imt = Image.new('L', (W * ss, H * ss), 128)               # tono de cada hebra
    imn = Image.new('L', (W * ss, H * ss), 128)               # normal x
    da, dt, dn = ImageDraw.Draw(ima), ImageDraw.Draw(imt), ImageDraw.Draw(imn)
    # tipo: nº de hebras, ancho en la raíz (px de casilla), curvatura, dispersión de largos
    conf = dict(barba=(30, 2.1, 13, (0.45, 1.0)), corta=(28, 2.0, 8, (0.42, 1.0)), ceja=(15, 1.8, 10, (0.45, 1.0)), pestana=(5, 2.4, 5, (0.70, 1.0)),
                pelo=(34, 2.1, 9, (0.50, 1.0)))
    for tipo, (_, _, nd) in HC.MECHONES.items():
        nh, an, cu, (l0, l1) = conf[tipo]
        for i in range(nd):
            ax0, ay0, ax1, ay1 = HC.mechon_rect(tipo, i)
            ax0, ax1, ay0, ay1 = ax0 - x0, ax1 - x0, ay0 - y0, ay1 - y0
            w, h = ax1 - ax0, ay1 - ay0
            ralo = tipo in RALOS and i >= RALOS[tipo]                 # dibujos para el borde de la zona: pocos pelos, sueltos y más finos
            nh = conf[tipo][0] if not ralo else max(5, int(conf[tipo][0] * 0.34))
            for j in rg.permutation(nh):
                f = (j + 0.5 + rg.uniform(-0.45, 0.45)) / nh
                xr = ax0 + 5 + (w - 10) * f
                L = (h - 6) * rg.uniform(l0, l1)
                if tipo == 'pestana':
                    L = (h - 5) * (0.72 + 0.28 * rg.random())
                sube = 0.0 if tipo == 'pestana' else rg.uniform(0, 0.24) * h      # cada hebra nace a su altura: la raíz no dibuja una línea
                L = min(L, h - 6 - sube)
                L *= 1 - (0.0 if tipo == 'pestana' else 0.62) * abs(2 * f - 1) ** 1.4         # mechón en punta: la tarjeta no enseña su rectángulo
                b, inc = rg.normal(0, cu * 0.6), rg.normal(0, cu * 0.8) + (f - 0.5) * cu * 0.6
                n = 12
                t = np.linspace(0, 1, n)
                xs = np.clip(xr + inc * t + b * t * t, ax0 + 2.5, ax1 - 2.5)
                ys = ay1 - 2 - sube - L * t
                wd = an * rg.uniform(0.75, 1.25) * np.clip(1.0 - 0.80 * t ** 1.8, 0.18, 1) * (1.0 if tipo == 'pestana' else 0.45 + 0.55 * np.clip(t * 6, 0, 1)) * (0.85 if ralo else 1.0)
                cana = rg.random() < cfg['canas'] * (1.0 if tipo in ('barba', 'corta', 'pelo') else 0.4)
                tn = int(np.clip(((225 if cfg['canas'] > 0.3 else 172) if cana else 95 + 60 * rg.random()), 0, 255))
                for a in range(n - 1):
                    p = [(xs[a] * k, ys[a] * k), (xs[a + 1] * k, ys[a + 1] * k)]
                    ww = max(1, int(round((wd[a] + wd[a + 1]) / 2 * k)))
                    # se apaga hacia la punta y en la raíz: con el recorte repartido entre fotogramas, la punta se afina en vez de cortarse
                    op = 1.0 if tipo == 'pestana' else (0.55 + 0.45 * min(1, t[a] * 5)) * (1 - 0.62 * t[a] ** 2.2)
                    da.line(p, fill=int(255 * op), width=ww)
                    dt.line(p, fill=int(tn * (0.74 + 0.26 * min(1, t[a] * 2.2))) if not cana else tn, width=ww)
                    dn.line(p, fill=128, width=ww)
                    dn.line([(p[0][0] - ww * 0.3, p[0][1]), (p[1][0] - ww * 0.3, p[1][1])], fill=70, width=max(1, ww // 3))
                    dn.line([(p[0][0] + ww * 0.3, p[0][1]), (p[1][0] + ww * 0.3, p[1][1])], fill=186, width=max(1, ww // 3))
    f = lambda im: np.asarray(im, dtype=np.float32).reshape(H, ss, W, ss).mean((1, 3)) / 255.0
    al, to, nx = f(ima), f(imt), f(imn)
    # tono premultiplicado por la cobertura: el hueco entre hebras toma el color de sus vecinas
    ton = np.asarray(imt, dtype=np.float32) / 255.0 * (np.asarray(ima) > 0)
    ton = ton.reshape(H, ss, W, ss).mean((1, 3))
    hay = (np.asarray(ima) > 0).astype(np.float32).reshape(H, ss, W, ss).mean((1, 3))
    a3, t3 = hay[..., None].copy(), ton[..., None].copy()
    for r in (1, 2, 4):
        t3, a3 = np.maximum(t3, 0) + caja(t3, r) * 0.05, a3 + caja(a3, r) * 0.05
    to = (t3 / np.maximum(a3, 1e-4))[..., 0]
    pelo = lin(cfg['color'])
    cn = sst(0.72, 0.86, to)[..., None]
    # algo más claro que el pelo pintado: las tarjetas reciben menos luz (miran de lado) y sobre la piel se leían negras
    c = pelo * 2.1 * (0.70 + 1.20 * np.clip(to, 0, 0.7))[..., None] * (1 - cn) + np.array([0.30, 0.29, 0.28]) * cn
    nn = np.stack([(nx - 0.5) * 1.5, 0 * nx, np.ones_like(nx)], -1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    # cobertura algo dilatada: el recorte a 0,5 conserva las puntas finas
    al = np.clip(al * 1.12, 0, 1)
    return c, al, nn, np.full((H, W), 0.45)


AO_BOCA = dict(dientes=0.55, lengua=0.22)                   # dentro de la boca llega poca luz y rebotada en carne


def casilla(work, out, fid, esc):
    t0 = time.time()
    C = Casilla(work, fid, esc)
    A, alfa, h, orm = piel(C, work)
    nrm = C.normal(h)
    H, W = C.H, C.W
    col = C.img(HT.lin_to_srgb(A).astype(np.float32))
    al = C.img(alfa, 1.0)
    N = C.img(nrm)
    O = C.img(orm)
    m = C.m.copy()

    def pega(nombre, c, n=None, rug=None, o=None, a=None):
        x0, y0, x1, y1 = rect_px(nombre, esc)
        hh, ww = min(y1 - y0, c.shape[0], H - y0), min(x1 - x0, c.shape[1], W - x0)
        s = np.s_[y0:y0 + hh, x0:x0 + ww]
        col[s] = HT.lin_to_srgb(c)[:hh, :ww]
        N[s] = (0, 0, 1) if n is None else n[:hh, :ww]
        O[s] = np.stack([np.ones((hh, ww)), rug[:hh, :ww], np.zeros((hh, ww))], -1) if o is None else o[:hh, :ww]
        al[s] = 1.0 if a is None else a[:hh, :ww]
        m[s] = True
    c, n, o = ojo(fid, esc)
    pega('ojo', c, n, o=o)
    x0, y0, x1, y1 = rect_px('humedo', esc)
    sk = np.array([0.42, 0.20, 0.165]) if fid != 'f2' else np.array([0.26, 0.115, 0.095])
    g = np.linspace(0, 1, y1 - y0)[:, None, None]
    pega('humedo', (np.array([0.30, 0.20, 0.17]) * (1 - g) + sk * 0.8 * g) * np.ones((y1 - y0, x1 - x0, 1)), rug=np.full((y1 - y0, x1 - x0), 0.12))
    for k, (c, r) in dientes_tex(fid, esc).items():
        pega(k, c, o=np.stack([0 * r + AO_BOCA[k], r, 0 * r], -1))
    c, a, n, r = mechones(fid, esc)
    pega('pelo', c, n, r, a=a)
    x0, y0, x1, y1 = rect_px('pelo', esc)
    mp = np.zeros_like(m)
    mp[y0:y1, x0:x1] = True
    g = os.path.join(work, f'guante_{fid}.npz')
    if os.path.exists(g):
        import tex_manos as TM
        c, n, o, a, mg = TM.guante(sys.modules[__name__], work, fid, esc, piel_mano(fid))
        for dst, src in ((col, HT.lin_to_srgb(c)), (N, n), (O, o)):
            dst[mg] = src[mg]
        al[mg] = a[mg]
        m |= mg
    # márgenes para los mipmaps
    it = int(24 * esc)
    col = HT.dilate(col, m, it)
    N = HT.dilate(N, m, it)
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6)
    O = HT.dilate(O, m, it)
    al = np.where(m, al, 1.0)
    os.makedirs(out, exist_ok=True)
    HT.save_png(os.path.join(out, f'casilla_{fid}_color.png'), np.concatenate([col, al[..., None]], 2))
    HT.save_png(os.path.join(out, f'casilla_{fid}_normal.png'), N * 0.5 + 0.5)
    HT.save_png(os.path.join(out, f'casilla_{fid}_orm.png'), O)
    print('casilla', fid, (W, H), round(time.time() - t0, 1), 's', flush=True)


def piel_mano(fid):
    return lin('#8a5f48') if fid != 'f2' else lin('#3d2519')


def solo_guantes(work, atlas, dest):
    """Repinta solo el color de los guantes (GUANTES en hs_manos.py) sobre un atlas de cabezas ya hecho; de `work` solo lee guante_fX.npz."""
    from PIL import Image
    import tex_manos as TM
    im = np.asarray(Image.open(atlas).convert('RGBA')).copy()
    l = im.shape[0]
    for i in range(6):
        f, c, r = f'f{i + 1}', i % 3, i // 3
        xa, xb, ya, yb = round(c * l / 3), round((c + 1) * l / 3), round(r * l / 2), round((r + 1) * l / 2)
        col, _, _, _, m = TM.guante(sys.modules[__name__], work, f, 1.0, piel_mano(f))
        ancho = m.copy()                                    # el guante y su margen; lo demás se queda como estaba
        for _ in range(24):
            ancho[1:] |= ancho[:-1]
            ancho[:-1] |= ancho[1:]
            ancho[:, 1:] |= ancho[:, :-1]
            ancho[:, :-1] |= ancho[:, 1:]
        col = HT.dilate(HT.lin_to_srgb(col), m, 24)
        t, a = (Image.fromarray(q).resize((xb - xa, yb - ya), Image.LANCZOS) for q in (
            (np.clip(col, 0, 1) * 255 + .5).astype(np.uint8), (ancho * 255).astype(np.uint8)))
        t, a = np.asarray(t).astype(np.float32), np.asarray(a).astype(np.float32)[..., None] / 255
        z = im[ya:yb, xa:xb]
        z[..., :3] = np.clip(z[..., :3] * (1 - a) + t * a + .5, 0, 255).astype(np.uint8)
        print('guantes', f, flush=True)
    Image.fromarray(im).save(dest + '.tmp~', 'WEBP', quality=92, method=5, alpha_quality=95, exact=True)
    os.replace(dest + '.tmp~', dest)


def hojas(out, fid, esc):
    """Rehace solo la hoja de mechones y el ojo dentro de una casilla ya hecha (segundos en vez de un minuto)."""
    from PIL import Image
    im = {k: np.asarray(Image.open(os.path.join(out, f'casilla_{fid}_{k}.png')), dtype=np.float32) / 255.0 for k in ('color', 'normal', 'orm')}
    im = {k: v.copy() for k, v in im.items()}
    H, W = im['color'].shape[:2]
    c, a, n, r = mechones(fid, esc)
    co, no, oo = ojo(fid, esc)
    z = np.zeros_like(r)
    L = [('pelo', c, n, np.stack([z + 1, r, z], -1), a), ('ojo', co, no, oo, None)]
    for k, (cd, rd) in dientes_tex(fid, esc).items():
        L.append((k, cd, np.array([0.0, 0.0, 1.0]) * np.ones(cd.shape), np.stack([0 * rd + AO_BOCA[k], rd, 0 * rd], -1), None))
    for nombre, col, nn, orm, al in L:
        x0, y0, x1, y1 = rect_px(nombre, esc)
        hh, ww = min(y1 - y0, col.shape[0], H - y0), min(x1 - x0, col.shape[1], W - x0)
        s = np.s_[y0:y0 + hh, x0:x0 + ww]
        im['color'][s] = np.concatenate([HT.lin_to_srgb(col)[:hh, :ww], (np.ones((hh, ww)) if al is None else al[:hh, :ww])[..., None]], 2)
        im['normal'][s] = nn[:hh, :ww] * 0.5 + 0.5
        im['orm'][s] = orm[:hh, :ww]
    for k, v in im.items():
        HT.save_png(os.path.join(out, f'casilla_{fid}_{k}.png'), v)
    print('hojas', fid, flush=True)


def junta(out, lado=4096):
    """Casillas → atlas de cabezas (3 columnas x 2 filas)."""
    from PIL import Image
    for k, modo, l in (('color', 'RGBA', lado), ('normal', 'RGB', lado), ('orm', 'RGB', lado // 2)):
        im = Image.new(modo, (l, l), {'color': (90, 70, 60, 255), 'normal': (128, 128, 255), 'orm': (255, 128, 0)}[k])
        for i in range(6):
            f = os.path.join(out, f'casilla_f{i + 1}_{k}.png')
            if not os.path.exists(f):
                continue
            t = Image.open(f).convert(modo)
            c, r = i % 3, i // 3
            xa, xb = round(c * l / 3), round((c + 1) * l / 3)
            ya, yb = round(r * l / 2), round((r + 1) * l / 2)
            if t.size != (xb - xa, yb - ya):
                if modo == 'RGBA':                          # sin mezclar color con alfa
                    R = [ch.resize((xb - xa, yb - ya), Image.LANCZOS) for ch in t.split()]
                    t = Image.merge('RGBA', R)
                else:
                    t = t.resize((xb - xa, yb - ya), Image.LANCZOS)
            im.paste(t, (xa, ya))
        # WebP: el color y el ORM con pérdida leve; la normal, a calidad alta (luego la gráfica la pasa a BC5)
        f = os.path.join(out, f'cabezas_{k}.webp')
        im.save(f + '.tmp~', 'WEBP', quality={'color': 88, 'normal': 92, 'orm': 86}[k], method=5, alpha_quality=95, exact=True)
        os.replace(f + '.tmp~', f)
        print('atlas', k, im.size, round(os.path.getsize(f) / 1e6, 2), 'MB')


def empaqueta(out, normal, orm, dest):
    """Une [uniforme | cabezas]: mitad izquierda del body_normal / body_orm dado + atlas de cabezas a la derecha (8192x4096 y 4096x2048)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    for k, ruta, l, q in (('normal', normal, 4096, 92), ('orm', orm, 2048, 86)):
        a = Image.open(ruta).convert('RGB')
        a = a.crop((0, 0, a.width // 2, a.height)) if a.width == 2 * a.height else a       # ya combinado, o solo el uniforme
        w = Image.new('RGB', (2 * l, l))
        w.paste(a if a.size == (l, l) else a.resize((l, l), Image.LANCZOS), (0, 0))
        w.paste(Image.open(os.path.join(out, f'cabezas_{k}.webp')).convert('RGB').resize((l, l), Image.LANCZOS), (l, 0))
        f = os.path.join(dest, f'body_{k}.webp')
        w.save(f + '.tmp~', 'WEBP', quality=q, method=5)
        os.replace(f + '.tmp~', f)
        print('empaquetado', f, w.size, round(os.path.getsize(f) / 1e6, 2), 'MB')


if __name__ == '__main__':
    work = arg('--work')
    out = arg('--out', os.path.join(work, 'tex'))
    if '--empaqueta' in ARGS:                               # --empaqueta normal_uniforme orm_uniforme carpeta
        i = ARGS.index('--empaqueta')
        empaqueta(out, *ARGS[i + 1:i + 4])
        sys.exit(0)
    if '--guantes' in ARGS:                                 # --guantes atlas.webp salida.webp
        i = ARGS.index('--guantes')
        solo_guantes(work, *ARGS[i + 1:i + 3])
        sys.exit(0)
    if '--junta' in ARGS:
        junta(out, int(arg('--lado', '4096')))
        sys.exit(0)
    esc = float(arg('--escala', '1.0'))
    for fid in (arg('--caras') or 'f1,f2,f3,f4,f5,f6').split(','):
        (hojas(out, fid, esc) if '--solo-hojas' in ARGS else casilla(work, out, fid, esc))
