#!/usr/bin/env python3
"""La sierra de Albanchez: ortofoto del PNOA convertida en albedo, relieve del MDT y dos texturas de monte hechas a mano.

    nice -n 10 python3 -I tools/world/albanchez/texturas/sierra.py [cerca lejos suelo mata]
    python3 -P tools/world/process_textures.py --force --only alb_sierra,alb_monte

(-I: lee descargas.) Salida: tools/world/_cache/tex4k/<src>/<src>_{diff,nor_gl,arm}_4k.jpg

cerca  2,4 km de lado, con el centro del mapa en medio, y lejos 13,6 km, lo justo para todo lo que se ve desde el pueblo (hacia el
  este una loma lo tapa todo a 2 km). El norte, arriba. Los cuadros exactos, en MARCOS (malla_sierra.py).
  diff  albedo: PNOA dividido por la luz del vuelo (sol a 245° y 43° de altura, sacado por regresión de la luminancia contra la pendiente del
        MDT), sin velo, sin edificios del Catastro ni destellos, igualado entre pasadas y llevado a la claridad de una ladera seca.
  nor   normal del TERRENO en el mundo (R este, G norte, B arriba), con el matorral abultado: no depende de la malla que la lleve.
  arm   R cielo visible · B sol directo del terreno sobre sí mismo con el sol del juego (el matorral lo saca el sombreador del color).
Lo que no se ve desde ningún punto del pueblo queda emborronado: no se nota y la imagen ocupa la mitad.

suelo y mata son originales: puntos en 3D (briznas, hojas, chinas, lajas) vistos desde arriba, con el sol del juego ya puesto (no gira, y la
textura siempre cae con el norte arriba): así basta una imagen por textura. Las fotos del pueblo solo son referencia visual.
Salida de estas dos: tools/world/_gen/<id>_albedo.png
Obra derivada de PNOA 2022 CC-BY 4.0 scne.es · MDT05 y MDT25 CC-BY 4.0 scne.es · LiDAR de 1 m, Junta de Andalucía (REDIAM), CC BY 4.0.
"""
import json
import os
import site
import sys
import time

sys.path.append(site.getusersitepackages())
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '..', 'scripts'))
from malla_sierra import MARCOS, Relieve, sm, vista  # noqa: E402

BASE = os.path.normpath(os.path.join(AQUI, '..'))
CACHE = os.path.normpath(os.path.join(BASE, '..', '_cache', 'tex4k'))
GEN = os.path.normpath(os.path.join(BASE, '..', '_gen'))
CIELO = os.path.normpath(os.path.join(BASE, '..', '..', '..', 'public', 'assets', 'env', 'hdri', 'albanchez_sky.json'))
F = np.float32
LUMA = np.array([0.2126, 0.7152, 0.0722], F)
VUELO = (245.0, 43.0)                                       # rumbo y altura del sol en la ortofoto (R² 0,52)
AMBIENTE = np.array([0.30, 0.31, 0.42], F)                  # luz de cielo frente a la del sol, por canal, en la misma regresión
PRUEBAS = os.environ.get('SIERRA_PRUEBAS')                  # carpeta para láminas de control


def log(*a):
    print(f'[{time.time() - T0:5.0f} s]', *a, flush=True)


T0 = time.time()


# ------------------------------------------------------------------------------------------------ utilidades
def a_lineal(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def a_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def _caja(a, r, eje):
    """media móvil de 2r + 1 con los bordes repetidos"""
    a = np.moveaxis(a, eje, 0)
    p = np.concatenate([np.repeat(a[:1], r + 1, 0), a, np.repeat(a[-1:], r, 0)]).astype(np.float64)
    c = np.cumsum(p, 0)
    return np.moveaxis(((c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)).astype(F), 0, eje)


def borroso(a, s):
    """gaussiana de sigma s píxeles (tres medias móviles; por debajo de 1,3, pasadas de tres píxeles con el peso justo)"""
    if s < 0.1:
        return a
    if s < 1.3:
        k = int(np.ceil(s * s / 0.5))
        w = s * s / k / 2
        for _ in range(k):
            for e in (0, 1):
                b = np.moveaxis(a, e, 0)
                a = np.moveaxis((1 - 2 * w) * b + w * (np.concatenate([b[:1], b[:-1]]) + np.concatenate([b[1:], b[-1:]])), 0, e).astype(F)
        return a
    if s > 12:                                              # a menos resolución da lo mismo y es mucho más rápido
        k = int(s // 4)
        b = borroso(reduce(a, k), s / k)
        return amplia(b, a.shape[:2])
    r = np.sqrt(4 * s * s + 1)
    n = max(1, int(round((r - 1) / 2)))
    for _ in range(3):
        a = _caja(_caja(a, n, 0), n, 1)
    return a


def reduce(a, k):
    n, m = -(-a.shape[0] // k), -(-a.shape[1] // k)
    a = np.pad(a, ((0, n * k - a.shape[0]), (0, m * k - a.shape[1])) + ((0, 0),) * (a.ndim - 2), mode='edge')
    return a.reshape(n, k, m, k, *a.shape[2:]).mean((1, 3), dtype=F)


def _escala(a, tam, modo):
    if a.ndim == 3:
        return np.stack([_escala(a[..., i], tam, modo) for i in range(a.shape[2])], -1)
    return np.asarray(Image.fromarray(a.astype(F)).resize((tam[1], tam[0]), modo))


def amplia(a, tam):
    return _escala(a, tam, Image.BICUBIC)


def talla(a, n):
    return a if a.shape[0] == n else _escala(a, (n, n), Image.LANCZOS)


def lamina(a, nombre, n=1600):
    if PRUEBAS:
        a = np.asarray(a)
        a = np.repeat(a[..., None], 3, 2) if a.ndim == 2 else a
        Image.fromarray((np.clip(talla(a.astype(F), n), 0, 1) * 255).astype(np.uint8)).save(os.path.join(PRUEBAS, nombre + '.jpg'), quality=92)


def guardar(src, diff, nor, arm, disp=None):
    d = os.path.join(CACHE, src)
    os.makedirs(d, exist_ok=True)
    pon = lambda a, k: Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, f'{src}_{k}_4k.jpg'), quality=97, subsampling=0)  # noqa: E731
    pon(a_srgb(diff), 'diff')
    pon(nor * 0.5 + 0.5, 'nor_gl')
    pon(arm, 'arm')
    log(src, 'albedo medio', diff.mean((0, 1)).round(3), 'claridad', round(float((diff @ LUMA).mean()), 3))


# ------------------------------------------------------------------------------------------------ ortofoto → albedo
def orto(carpeta, pref):
    d = os.path.join(BASE, 'raw', 'pnoa', carpeta)
    f = [[np.asarray(Image.open(os.path.join(d, f'{pref}_r{j}_c{i}.png')).convert('RGB')) for i in (0, 1)] for j in (0, 1)]
    return a_lineal(np.vstack([np.hstack(r) for r in f]).astype(F) / 255)


def direccion(az, el):
    a, e = np.radians(az), np.radians(el)
    return np.array([np.sin(a) * np.cos(e), np.sin(e), -np.cos(a) * np.cos(e)])


def pendientes(H, s):
    gx = np.gradient(H, s, axis=1).astype(F)
    gz = np.gradient(H, s, axis=0).astype(F)
    return gx, gz


def normales(gx, gz):
    k = 1 / np.sqrt(1 + gx * gx + gz * gz)
    return -gx * k, k, -gz * k


def muestra(H, i, j):
    """bilineal con los bordes repetidos; i columna, j fila"""
    n, m = H.shape
    i, j = np.clip(i, 0, m - 1.001), np.clip(j, 0, n - 1.001)
    a, b = np.floor(i).astype(np.int32), np.floor(j).astype(np.int32)
    u, v = (i - a).astype(F), (j - b).astype(F)
    return (H[b, a] * (1 - u) + H[b, a + 1] * u) * (1 - v) + (H[b + 1, a] * (1 - u) + H[b + 1, a + 1] * u) * v


def sombra(H, s, S, alcance, blando=0.03):
    """Parte del sol que llega a cada punto (0-1): se marcha hacia S sobre el relieve H de paso s."""
    n = H.shape[0]
    J, I = np.mgrid[0:n, 0:n].astype(F)
    h = np.hypot(S[0], S[2])
    d, peor = 1.5 * s, np.full(H.shape, -1.0, F)
    while d < alcance:
        q = muestra(H, I + S[0] / h * d / s, J + S[2] / h * d / s)
        np.maximum(peor, (q - H) / d - S[1] / h, out=peor)
        d += max(s, d * 0.12)
    return 1 - sm(-blando, blando, peor).astype(F)


def cielo_visible(H, s, alcance, dirs=16):
    n = H.shape[0]
    J, I = np.mgrid[0:n, 0:n].astype(F)
    out = np.zeros_like(H)
    for a in np.arange(dirs) * 2 * np.pi / dirs:
        t, d = np.zeros_like(H), 1.5 * s
        while d < alcance:
            np.maximum(t, (muestra(H, I + np.cos(a) * d / s, J + np.sin(a) * d / s) - H) / d, out=t)
            d *= 1.5
        out += 1 / (1 + t * t)
    return out / dirs


def edificios(x0, z0, res, n, holgura):
    """Máscara de lo construido (Catastro): lo que la geometría del mapa ya dibuja o lo que cantaría pintado en el suelo."""
    from malla_sierra import E0, N0
    im = Image.new('L', (n, n))
    dib = ImageDraw.Draw(im)
    for f in ('catastro_partes', 'catastro_edificios', 'catastro_otras_construcciones'):
        for g in json.load(open(os.path.join(BASE, 'derived', f + '.geojson'), encoding='utf-8'))['features']:
            g = g['geometry']
            for pol in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
                r = [((e - E0 - x0) / res, (N0 - q - z0) / res) for e, q in (c[:2] for c in pol[0])]
                dib.polygon(r, fill=255)
                dib.line(r + r[:1], fill=255, width=max(1, int(2 * holgura / res)))
    return np.asarray(im) > 0


def rellena(a, m, s):
    """Tapa la máscara m con el color de alrededor (de cerca a lejos) y con el grano de un trozo vecino."""
    out, falta = a.copy(), m.copy()
    w = (~m).astype(F)
    base = np.zeros_like(a)
    peso = np.zeros(a.shape[:2], F)
    for r in (6, 18, 54, 160):                              # metros
        b = borroso(w, r / s)
        q = borroso(a * w[..., None], r / s) / np.maximum(b, 1e-4)[..., None]
        k = np.clip(b * 6, 0, 1) * (1 - peso)
        base += q * k[..., None]
        peso += k
    base += q * (1 - peso)[..., None]
    media = borroso(a * w[..., None], 8 / s) / np.maximum(borroso(w, 8 / s), 1e-3)[..., None]
    grano = np.clip(a / np.maximum(media, 1e-3), 0.4, 2.0)
    for dx, dz in ((45, 0), (0, 45), (-45, 0), (0, -45), (70, 70), (-70, 70), (110, 0), (0, -110), (-150, -60), (190, 40), (260, 0), (0, 260)):
        i, j = int(dx / s), int(dz / s)
        libre = falta & ~np.roll(m, (j, i), (0, 1))
        out[libre] = base[libre] * np.roll(grano, (j, i), (0, 1))[libre]
        falta &= ~libre
    out[falta] = base[falta]
    k = borroso(m.astype(F), 1.0 / s)[..., None]            # canto sin escalón
    return a * (1 - k) + np.where(m[..., None], out, a) * k


def albedo(I, H, s, tejados=None):
    """Ortofoto lineal → albedo lineal y máscara de matorral. s: metros por píxel."""
    Hs = borroso(H, max(2.0 / s, 0.4))
    nx, ny, nz = normales(*pendientes(Hs, s))
    S = direccion(*VUELO)
    k = max(1, int(round(4 / s)))
    sol = amplia(sombra(reduce(Hs, k), s * k, S, 600, 0.05), H.shape)
    luz = np.maximum(nx * S[0] + ny * S[1] + nz * S[2], 0) * sol
    velo = np.array([np.percentile(I[::3, ::3, c], 0.15) for c in range(3)], F) * 0.85
    log('velo restado', velo.round(4))
    out = np.empty_like(I)
    for c in range(3):
        E = (AMBIENTE[c] + luz) / (AMBIENTE[c] + S[1])
        out[..., c] = np.maximum(I[..., c] - velo[c], 0.004) / np.maximum(E, 0.30) ** 0.94
    if tejados is not None:
        out = rellena(out, tejados, s)
        log('edificios fuera', round(float(tejados.mean()) * 100, 1), '% de la imagen')
    # sombras arrojadas (azules y oscuras): se aclaran y toman el tono del suelo de alrededor
    m = borroso(out, 70 / s)
    tono = m / (m @ LUMA)[..., None]
    L = out @ LUMA
    azul = (out[..., 2] / np.maximum(out[..., 0], 1e-3)) / (m[..., 2] / m[..., 0])
    k = (sm(0.95, 0.40, L / (m @ LUMA)) * sm(1.05, 1.45, azul))[..., None].astype(F)
    log('sombras aclaradas', round(float(k.mean()) * 100, 1), '%')
    return out * (1 - k) + tono * (L * 1.5 + 0.018)[..., None] * k


def matorral(a, s):
    """0 suelo, 1 mata: más oscuro que el suelo de alrededor y más verde que él."""
    L = a @ LUMA
    g = (2 * a[..., 1] - a[..., 0] - a[..., 2]) / np.maximum(a.sum(-1), 1e-3)
    m = borroso(L, 14 / s)
    suelo = borroso(np.maximum(L, m), 14 / s)               # claridad del suelo desnudo del entorno
    osc = 1 - L / np.maximum(suelo, 1e-3)
    return np.clip(sm(0.16, 0.50, osc) * 0.75 + sm(-0.035, 0.06, g) * sm(0.02, 0.35, osc) * 0.6 + sm(0.02, 0.09, g) * sm(0.11, 0.05, L) * 0.5, 0, 1).astype(F)


def gradua(a, objetivo, contraste=1.0, sat=1.0):
    """Color medio de ladera seca (lineal), verdor del monte y contraste; hombro suave para que ni la cantera ni un camino pasen de 0,34."""
    L = a @ LUMA
    q = (L > np.percentile(L[::4, ::4], 4)) & (L < np.percentile(L[::4, ::4], 96))
    med = a[q].mean(0)
    g = np.array(objetivo, F) / med
    a = a * (g / 1.0)
    L = (a @ LUMA)[..., None]
    a = L + (a - L) * sat
    # el sol del PNOA dora también el monte: lo que es más verde que la ladera media recupera su verde oliva y se oscurece un poco
    v = (2 * a[..., 1] - a[..., 0] - a[..., 2]) / np.maximum(a.sum(-1), 1e-3)
    k = (sm(0.0, 0.10, v - np.median(v[::4, ::4])) * sm(0.24, 0.10, L[..., 0]))[..., None].astype(F)
    a = a * (1 - k * (1 - np.array(VERDE, F)))
    lm = float(L[q].mean())
    a = a * np.power(np.maximum(L, 1e-3) / lm, contraste - 1)
    a = a * (np.array(objetivo, F) / a[q].mean(0))          # la saturación y el contraste mueven la media: se devuelve a su sitio
    L = (a @ LUMA)[..., None]
    t = 0.20
    M = np.where(L > t, t + 0.14 * (1 - np.exp(-(L - t) / 0.14)), L)
    return np.clip(a * (M / np.maximum(L, 1e-3)), 0.012, 0.62)


# color medio (lineal): ladera seca del pueblo, claridad 0,140; la sierra, con más monte, 0,130. Sale de las fotos 017 y 018 (ladera frente a
# paredes encaladas al mismo sol) y casa con `alb_tierra`, que es lo que pisa el jugador junto a la costura
OBJETIVO = {'cerca': (0.185, 0.133, 0.076), 'lejos': (0.173, 0.123, 0.071)}
VERDE = (0.80, 0.97, 0.78)                                  # tinte del monte y la vega


def iguala(a, s, radio, fuerza):
    """Quita parte de las diferencias entre pasadas del vuelo: manchas de más de `radio` metros."""
    b = borroso(a, radio / s)
    m = b.mean((0, 1))
    return a * np.power(m / np.maximum(b, 1e-3), fuerza)


def visible(R, f, x0, z0, lado, n, dilata):
    """Máscara suave (0-1) de lo que se ve desde el pueblo, ensanchada `dilata` metros."""
    k = 512
    s = lado / k
    x, z = x0 + (np.arange(k) + 0.5) * s, z0 + (np.arange(k) + 0.5) * s
    X, Z = np.meshgrid(x, z)
    v = np.zeros((k, k), bool)
    for dx, dz in ((0, 0), (0.33, 0.2), (-0.33, -0.2), (0.2, -0.33), (-0.2, 0.33)):
        v |= f(X + dx * s, Z + dz * s)
    b = np.clip(borroso(v.astype(F), dilata / s) * 7, 0, 1)
    log('se ve el', round(float(v.mean()) * 100), '% del cuadro; se conserva nítido el', round(float((b > 0.5).mean()) * 100), '%')
    return np.clip(amplia(b, (n, n)), 0, 1)[..., None]


def esconde(a, v, s):
    """Emborrona lo que no se ve (por escalones, para que no quede un borde)."""
    b = borroso(a if a.ndim == 3 else a[..., None], s)
    return a * v + b * (1 - v)


def mapa(que):
    R = Relieve()
    solj = np.array(json.load(open(CIELO))['sunDirection'])
    solj /= np.linalg.norm(solj)
    cerca = que == 'cerca'
    nombre = 'alb_sierra_' + que
    x0, z0, lado = MARCOS[nombre]
    I = orto('pnoa_050m_2400m', 'pnoa_0.50m') if cerca else orto('pnoa_340m_13600m', 'pnoa_3.40m')
    n = I.shape[0]
    s = lado / n
    x, z = x0 + (np.arange(n) + 0.5) * s, z0 + (np.arange(n) + 0.5) * s
    H = R.rejilla(np.clip(x, -9997, 9997), np.clip(z, -9986, 9986))
    log(que, n, 'px,', round(s, 3), 'm/px; cotas', H.min().round(), H.max().round())
    A = albedo(I, H, s, edificios(x0, z0, s, n, 2.2) if cerca else None)
    del I
    A = gradua(iguala(A, s, 450 if cerca else 1500, 0.25 if cerca else 0.30), OBJETIVO[que], 1.18 if cerca else 1.30, 1.15)
    veg = matorral(A, s)
    f = vista(R)
    ve = visible(R, f, x0, z0, lado, n, 26 if cerca else 70)
    lamina(a_srgb(A), que + '_albedo')
    lamina(veg, que + '_matorral')
    lamina(ve[..., 0], que + '_visible')

    # relieve: normal del terreno con las matas abultadas, cielo visible y sombra propia con el sol del juego
    m = 2048
    q = lado / m
    xm, zm = x0 + (np.arange(m) + 0.5) * q, z0 + (np.arange(m) + 0.5) * q
    Hm = R.rejilla(np.clip(xm, -9997, 9997), np.clip(zm, -9986, 9986))
    vm = talla(veg, m)
    vem = talla(ve[..., 0], m)[..., None]
    bulto = borroso(vm, 1.4) * (0.8 if cerca else 2.0)
    gx, gz = pendientes(Hm + bulto, q)
    k = 1.10 if cerca else 1.25                             # el MDT suaviza cárcavas y bancales: se devuelve algo de relieve
    N = np.stack(normales(gx * k, gz * k), -1)
    k = 2 if cerca else 1
    Hr = reduce(Hm, k)
    cie = amplia(cielo_visible(Hr, q * k, 350 if cerca else 2500), (m, m))
    luz = amplia(sombra(reduce(Hm, 2) if cerca else Hm, q * (2 if cerca else 1), solj, 500 if cerca else 2500), (m, m))
    gris = esconde(np.stack([cie, np.full_like(cie, 0.95), luz], -1), vem, 24)
    N = esconde(np.stack([N[..., 0], -N[..., 2], N[..., 1]], -1), vem, 24)      # R este, G norte, B arriba
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    lamina(N * 0.5 + 0.5, que + '_normal')
    lamina(gris, que + '_mascaras')
    if cerca:                                               # bajo el pueblo y sus calles no se dibuja
        X, Z = np.meshgrid(x, z)
        ve = ve * np.clip(np.maximum(np.abs(X) - 104, np.abs(Z) - 134) / 6, 0, 1)[..., None].astype(F)
        A = borroso(A, 0.45)                                # el grano fino lo ponen las texturas de monte
    A = esconde(A, ve, 24 if cerca else 14)
    guardar(nombre, talla(A, 4096), N, gris)


# ------------------------------------------------------------------------------------------------ monte visto desde arriba (original)
class Monte:
    """Tesela periódica de T metros donde se siembran puntos (x, z, altura, color): en cada píxel queda el más alto."""

    def __init__(self, T, semilla, n=4096):
        self.T, self.n, self.px = T, n, T / n
        self.r = np.random.default_rng(semilla)
        self.fz = np.fft.fftfreq(n, self.px).astype(F)[:, None]
        self.fx = np.fft.rfftfreq(n, self.px).astype(F)[None, :]
        self.h = np.zeros(n * n, F)
        self.c = np.zeros((n * n, 3), F)
        self.mata = np.zeros(n * n, F)
        self.gana = np.zeros(n * n, np.int64)
        self.cola = []

    def ruido(self, lmin, lmax, beta=2.0):
        """espectral, media 0 y desviación 1, con ondas de lmin a lmax metros"""
        k = np.maximum(np.sqrt(self.fx ** 2 + self.fz ** 2), 1e-6)
        a = k ** (-beta / 2) * np.exp(-(k * lmin) ** 2 * 0.7) * (1 - np.exp(-(k * lmax) ** 2 * 1.4))
        f = np.fft.irfft2(np.fft.rfft2(self.r.standard_normal((self.n, self.n), dtype=F)) * a, s=(self.n, self.n)).astype(F)
        return (f - f.mean()) / f.std()

    def suelo(self, x, z):
        """altura del terreno ya sembrado bajo unos puntos (para apoyar encima)"""
        return self.base[(z / self.px).astype(int) % self.n, (x / self.px).astype(int) % self.n]

    def pon(self, x, z, y, col, mata=0.0):
        """y: altura absoluta; col (n, 3) o (3,)"""
        i = ((np.floor(z / self.px).astype(np.int64) % self.n) * self.n + np.floor(x / self.px).astype(np.int64) % self.n).ravel()
        y = y.ravel().astype(F)
        o = np.argsort(y, kind='stable')
        i, y = i[o], y[o]
        self.gana[i] = np.arange(len(i))                                                # gana el último que escribe: el más alto
        k = np.flatnonzero(self.gana[i] == np.arange(len(i)))
        i, y, o = i[k], y[k], o[k]
        q = y > self.h[i]
        i, y, o = i[q], y[q], o[q]
        self.h[i] = y
        self.c[i] = col.reshape(-1, 3)[o] if np.ndim(col) > 1 else np.asarray(col, F)
        self.mata[i] = mata

    def matas_hierba(self, X, Z, largo, hojas, color, abre=(0.25, 1.25), mata=0.0, grueso=1, corona=0.03):
        """Macollas: briznas que salen del pie, se abren y caen por el peso. largo, color: por macolla."""
        paso = self.px * 0.8
        for a in range(0, len(X), 400):
            x0, z0, L, col = X[a:a + 400], Z[a:a + 400], largo[a:a + 400], color[a:a + 400]
            m, b = len(x0), hojas
            az = self.r.uniform(0, 2 * np.pi, (m, b)).astype(F)
            inc = self.r.uniform(abre[0], abre[1], (m, b)).astype(F)
            l = (L[:, None] * self.r.uniform(0.45, 1.0, (m, b))).astype(F)
            s = np.linspace(0, 1, max(6, int(L.max() / paso)), dtype=F)
            th = inc[..., None] * (0.55 + 0.75 * s)                                    # el ángulo con la vertical crece hacia la punta
            ds = l[..., None] / len(s)
            rad = np.cumsum(np.sin(th) * ds, -1)
            alt = np.cumsum(np.cos(th) * ds, -1)
            r0 = corona * np.sqrt(self.r.random((m, b), dtype=F))[..., None]
            va = self.r.uniform(0, 2 * np.pi, m)                                        # cada macolla, vencida hacia un lado
            ve = (self.r.uniform(0.05, 0.45, m) * L)[:, None, None] * (s ** 1.6)
            x = x0[:, None, None] + (r0 + rad) * np.sin(az)[..., None] + ve * np.sin(va)[:, None, None]
            z = z0[:, None, None] + (r0 + rad) * np.cos(az)[..., None] + ve * np.cos(va)[:, None, None]
            y = self.suelo(x0, z0)[:, None, None] + np.maximum(alt, 0.004)
            tono = self.r.uniform(0.72, 1.22, (m, b, 1, 1)).astype(F)
            c = col[:, None, None, :] * tono * (0.70 + 0.45 * s)[None, None, :, None]
            c = np.broadcast_to(c, x.shape + (3,))
            for k in range(grueso):
                self.pon(x + k * self.px * np.cos(az)[..., None], z - k * self.px * np.sin(az)[..., None], y, c, mata)

    def arbusto(self, x0, z0, R, alto, color, densidad=1.0, hoja=0.011, claro=1.0):
        """Mata leñosa: ramilletes repartidos por una cúpula abollada; cada uno, un puñado de hojas en estrella."""
        ram = max(12, int(120 * R * R * densidad / 0.05 ** 2 * 0.012))
        u = np.sqrt(self.r.random(ram)) * self.r.uniform(0.75, 1.08, ram)
        a = self.r.uniform(0, 2 * np.pi, ram)
        bulto = 1 + 0.22 * np.sin(a * 3 + self.r.uniform(0, 6)) + 0.13 * np.sin(a * 5 + self.r.uniform(0, 6)) + 0.08 * np.sin(a * 9 + self.r.uniform(0, 6))
        cx, cz = u * R * bulto * np.sin(a), u * R * bulto * np.cos(a)
        cy = alto * np.sqrt(np.clip(1 - (u * 0.93) ** 2.2, 0.02, 1)) * self.r.uniform(0.62, 1.05, ram)
        h = 26
        az = self.r.uniform(0, 2 * np.pi, (ram, h))
        sale = self.r.uniform(0.2, 1.0, (ram, h))
        largo = self.r.uniform(1.6, 4.5, (ram, 1)) * hoja
        t = np.linspace(0, 1, max(3, int(hoja * 1.8 / self.px)))
        # hacia fuera de la mata y hacia arriba
        px = cx[:, None] + largo * sale * np.sin(az) + 0.35 * largo * np.sin(a)[:, None]
        pz = cz[:, None] + largo * sale * np.cos(az) + 0.35 * largo * np.cos(a)[:, None]
        py = cy[:, None] + largo * (1 - sale) * 0.9
        x = x0 + px[..., None] + t * hoja * np.sin(az)[..., None]
        z = z0 + pz[..., None] + t * hoja * np.cos(az)[..., None]
        y = self.suelo(np.array([x0]), np.array([z0]))[0] + py[..., None] + t * hoja * 0.3
        k = (cy / alto)[:, None, None]
        tono = (0.42 + 0.75 * k) * self.r.uniform(0.75, 1.25, (ram, 1, 1)) * self.r.uniform(0.85, 1.15, (ram, h, 1)) * claro
        c = np.broadcast_to((tono[..., None] * np.asarray(color, F)).astype(F), x.shape + (3,))
        self.cola.append([a.reshape(-1).astype(F) for a in np.broadcast_arrays(x, z, y)] + [c.reshape(-1, 3)])
        if sum(len(q[0]) for q in self.cola) > 5e6:
            self.vacia()

    def vacia(self):
        if self.cola:
            self.pon(*(np.concatenate(q) for q in zip(*self.cola)), 1.0)
            self.cola = []

    def piedras(self, X, Z, r, alto, color, angulosa=0.5):
        """Chinas y lajas: contorno de tres a cinco cortes, cara casi plana e inclinada."""
        for a in range(0, len(X), 1500):
            q = slice(a, a + 1500)
            R = float(r[q].max())
            g = np.arange(-R, R + self.px, self.px * 0.9, dtype=F)
            U, V = np.meshgrid(g, g)
            m = len(X[q])
            th = self.r.uniform(0, np.pi, m)[:, None]
            u = (U.ravel()[None] * np.cos(th) + V.ravel()[None] * np.sin(th)) / r[q][:, None]
            v = (-U.ravel()[None] * np.sin(th) + V.ravel()[None] * np.cos(th)) / r[q][:, None] / self.r.uniform(0.55, 0.95, (m, 1))
            d = np.sqrt(u * u + v * v)
            for _ in range(5):                                                          # cortes rectos: canto de esquisto
                f = self.r.uniform(0, 2 * np.pi, (m, 1))
                d = np.maximum(d, (u * np.cos(f) + v * np.sin(f)) / self.r.uniform(1 - angulosa * 0.55, 1.0, (m, 1)))
            cara = 1 - np.clip(d, 0, 1) ** 6
            y = self.suelo(X[q], Z[q])[:, None] + alto[q][:, None] * (cara * (1 + 0.45 * u * self.r.uniform(-1, 1, (m, 1)) + 0.45 * v * self.r.uniform(-1, 1, (m, 1))) - 0.18)
            ok = d < 1
            x = np.broadcast_to(X[q][:, None] + U.ravel()[None], d.shape)[ok]
            z = np.broadcast_to(Z[q][:, None] + V.ravel()[None], d.shape)[ok]
            c = np.broadcast_to(color[q][:, None, :], d.shape + (3,))[ok] * (0.9 + 0.2 * self.r.random(int(ok.sum()), dtype=F))[:, None]
            self.pon(x, z, y[ok], c)

    def siembra(self, n, hueco=0.0, donde=None):
        """n posiciones al azar; con `donde` (mapa 0-1) se quedan sobre todo en lo alto del mapa."""
        x, z = self.r.uniform(0, self.T, (2, n * 4 if donde is not None else n)).astype(F)
        if donde is not None:
            p = donde[(z / self.px).astype(int) % self.n, (x / self.px).astype(int) % self.n]
            k = np.flatnonzero(self.r.random(len(x)) < p)[:n]
            x, z = x[k], z[k]
        return x, z

    # ---- salida
    def acaba(self, nombre, sol=(245.0, 40.0), sombra_a=0.60, suave=1.2):
        self.vacia()
        h = self.h.reshape(self.n, self.n)
        c = self.c.reshape(self.n, self.n, 3)
        k = 2
        H = h.reshape(self.n // k, k, self.n // k, k).max((1, 3))
        px = self.px * k
        luz = np.full(H.shape, -1.0, F)                                                 # sombra arrojada con el sol del mapa (no se mueve)
        S = direccion(*sol)
        d = px * 1.5
        while d < 2.2:
            i, j = int(round(S[0] / np.hypot(S[0], S[2]) * d / px)), int(round(S[2] / np.hypot(S[0], S[2]) * d / px))
            np.maximum(luz, (np.roll(H, (-j, -i), (0, 1)) - H) / (np.hypot(i, j) * px) - S[1] / np.hypot(S[0], S[2]), out=luz)
            d *= 1.13 if d > 0.1 else 1.3
        luz = 1 - sm(-0.10, 0.22, luz).astype(F)
        ao = np.zeros_like(H)
        for a in np.arange(12) * np.pi / 6:
            t = np.zeros_like(H)
            for d in (0.02, 0.05, 0.11, 0.24, 0.5):
                i, j = int(round(np.cos(a) * d / px)), int(round(np.sin(a) * d / px))
                np.maximum(t, (np.roll(H, (-j, -i), (0, 1)) - H) / d, out=t)
            ao += 1 / (1 + t * t)
        ao = amplia(ao / 12, h.shape)
        luz = np.clip(amplia(borroso(luz, 0.8), h.shape), 0, 1)
        g = lambda a, s: np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * s) ** 2 * (self.fx ** 2 + self.fz ** 2)), s=a.shape).astype(F)  # noqa: E731
        hs = g(h, suave * self.px)
        dx = (np.roll(hs, -1, 1) - np.roll(hs, 1, 1)) / (2 * self.px)
        dz = (np.roll(hs, -1, 0) - np.roll(hs, 1, 0)) / (2 * self.px)
        m = np.hypot(dx, dz)
        t = 0.8 * np.tanh(m / 0.8) / np.maximum(m, 1e-4)                                # las briznas dan paredes verticales: se acotan
        nx, ny, nz = normales(dx * t, dz * t)
        lado = np.clip((nx * S[0] + ny * S[1] + nz * S[2]) / S[1], 0, 1.7)                 # cara al sol, relativo al suelo llano
        directo = 0.76                                                                  # del total, lo que pone el sol
        c = c * (np.clip(ao, 0.25, 1) ** 0.5 * (1 - directo) + directo * lado * (0.16 + 0.84 * luz) * np.clip(ao, 0.25, 1) ** 0.2)[..., None]
        c = np.clip(c, 0.008, 0.6)
        mata = self.mata.reshape(self.n, self.n)
        if PRUEBAS:
            lamina(a_srgb(c), nombre + '_color', 2048)
            Image.fromarray((np.clip(a_srgb(c[:1400, :1400]), 0, 1) * 255).astype(np.uint8)).save(os.path.join(PRUEBAS, nombre + '_trozo.jpg'), quality=92)
        r = c[..., 0] / c[..., 1]
        log(nombre, 'mata cubre', round(float(mata.mean()), 3), 'R/G mata', round(float(np.median(r[mata > 0.5])), 2), 'suelo', round(float(np.median(r[mata < 0.5])), 2))
        os.makedirs(GEN, exist_ok=True)
        Image.fromarray((np.clip(a_srgb(talla(c, 2048)), 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(GEN, nombre + '_albedo.png'))
        log(nombre, 'albedo medio', c.mean((0, 1)).round(3))


TIERRA = np.array([0.165, 0.115, 0.069], F)                 # tierra parda de esquisto
PAJA = np.array([0.70, 0.49, 0.235], F)                     # pasto seco de julio
ESQUISTO = np.array([0.20, 0.175, 0.145], F)


def tierra(M, relieve=0.016):
    """Suelo de ladera: ondulación, escorrentía hacia ninguna parte (la pendiente la da el terreno), costra y china menuda."""
    h = M.ruido(0.6, 4.0, 2.8) * relieve + M.ruido(0.03, 0.5, 2.4) * 0.0028 + M.ruido(0.006, 0.05, 1.5) * 0.0016
    M.base = (h - h.min()).astype(F)
    a, b, d = M.ruido(0.8, 6, 2.2), M.ruido(0.05, 0.8, 2.0), M.ruido(0.006, 0.05, 1.0)
    c = TIERRA * np.exp(0.15 * a + 0.10 * b + 0.10 * d)[..., None]
    c = c * (1 + np.array([0.05, 0, -0.06], F) * np.clip(M.ruido(0.5, 5, 2.4), -2, 2)[..., None])
    M.h = M.base.ravel().copy()
    M.c = c.reshape(-1, 3).astype(F)
    M.seco = np.clip(0.5 + 0.33 * a + 0.25 * b, 0, 1)       # dónde agarra el pasto


def color_piedra(M, n):
    k = M.r.random((n, 1)).astype(F)
    c = ESQUISTO * (1 - k) + np.array([0.30, 0.225, 0.15], F) * k
    return c * np.exp(M.r.normal(0, 0.28, (n, 1))).astype(F)


def pasto(M, n, largo=(0.10, 0.34), hojas=95):
    x, z = M.siembra(n, donde=M.seco)
    k = M.r.random((len(x), 1)).astype(F)
    c = PAJA * (1 - 0.45 * k) + np.array([0.235, 0.18, 0.105], F) * 0.45 * k
    c = c * M.r.uniform(0.7, 1.12, (len(x), 1)).astype(F)
    M.matas_hierba(x, z, M.r.uniform(*largo, len(x)).astype(F), hojas, c)


def monte(que):
    if que == 'suelo':
        M = Monte(11.3, 41)
        tierra(M)
        x, z = M.siembra(26000)
        M.piedras(x, z, (0.007 + 0.03 * M.r.random(len(x)) ** 3).astype(F), (0.006 + 0.018 * M.r.random(len(x)) ** 2).astype(F), color_piedra(M, len(x)))
        x, z = M.siembra(420)
        r = (0.04 + 0.13 * M.r.random(len(x)) ** 2.5).astype(F)
        M.piedras(x, z, r, (r * M.r.uniform(0.25, 0.6, len(x))).astype(F), color_piedra(M, len(x)), 0.8)
        pasto(M, 2300)
        pasto(M, 3000, (0.05, 0.14), 40)
        x, z = M.siembra(60, donde=M.seco)                                              # tomillos sueltos
        for a, b in zip(x, z):
            R = M.r.uniform(0.09, 0.22)
            M.arbusto(a, b, R, R * M.r.uniform(0.7, 1.0), np.array([0.155, 0.142, 0.088]) * M.r.uniform(0.8, 1.2), 1.0, 0.008)
        M.acaba('alb_monte_suelo')
    else:
        M = Monte(17.9, 77)
        tierra(M, 0.03)
        x, z = M.siembra(16000)
        M.piedras(x, z, (0.010 + 0.04 * M.r.random(len(x)) ** 3).astype(F), (0.008 + 0.02 * M.r.random(len(x)) ** 2).astype(F), color_piedra(M, len(x)))
        pasto(M, 1500, (0.12, 0.38), 40)
        cl = np.clip(0.55 + 0.5 * M.ruido(1.2, 7, 2.2), 0.05, 1)
        # esparto y albardín: macollas grandes, verde grisáceo por dentro y paja por fuera
        x, z = M.siembra(330, donde=cl)
        k = M.r.random((len(x), 1)).astype(F)
        c = np.array([0.175, 0.170, 0.088], F) * (1 - k) + np.array([0.27, 0.225, 0.115], F) * k
        M.matas_hierba(x, z, M.r.uniform(0.35, 0.75, len(x)).astype(F), 420, c, (0.15, 1.35), 1.0, 2, 0.12)
        # leñosas: tomillo, bolina, romero, retama, coscoja
        clases = ((520, (0.14, 0.34), (0.65, 0.95), (0.158, 0.138, 0.084), 0.009), (240, (0.30, 0.62), (0.6, 0.9), (0.118, 0.110, 0.058), 0.012),
                  (85, (0.55, 1.05), (0.65, 0.95), (0.098, 0.099, 0.048), 0.016), (26, (0.8, 1.35), (0.8, 1.1), (0.066, 0.074, 0.034), 0.022))
        for n, rad, alto, col, hoja in clases:
            x, z = M.siembra(n, donde=cl)
            for a, b in zip(x, z):
                R = M.r.uniform(*rad)
                M.arbusto(a, b, R, R * M.r.uniform(*alto), np.array(col) * M.r.uniform(0.8, 1.25) * (1 + M.r.normal(0, 0.05, 3)), 1.0, hoja)
        M.acaba('alb_monte_mata', suave=1.6)


if __name__ == '__main__':
    que = [a for a in sys.argv[1:] if not a.startswith('-')] or ['cerca', 'lejos', 'suelo', 'mata']
    for q in que:
        if q in ('cerca', 'lejos'):
            mapa(q)
        else:
            monte(q)
