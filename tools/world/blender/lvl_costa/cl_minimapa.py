"""Minimapa de las calas, con la paleta del de la plaza y el mar pintado por su hondura. Con el Python del sistema (necesita PIL):

  python3 -P tools/world/blender/lvl_costa/cl_minimapa.py salida.png [x0 z0 x1 z1]
"""
import math
import os
import sys

if __name__ == '__main__':
    sys.path += [os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]), os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from lvl_costa import cl_plano as P  # noqa: E402
from lvl_costa import datos as D  # noqa: E402

LOSA, ASFALTO, TIERRA, MATA, ARENA, MOJADA, ROCA = (118, 114, 106), (72, 74, 78), (98, 86, 64), (64, 80, 50), (176, 154, 112), (146, 126, 92), (122, 102, 78)
AGUA = [(.35, (120, 150, 142)), (-.2, (74, 138, 142)), (-1.0, (46, 112, 126)), (-2.4, (32, 84, 106)), (-5.0, (24, 60, 84))]
PPM, SS = 10, 2


def fondo(caja):
    x0, z0, x1, z1 = caja
    q = .1
    X, Z = np.meshgrid(np.arange(x0, x1, q) + q / 2, np.arange(z0, z1, q) + q / 2)
    Y = np.concatenate([D.altura(X[i:i + 200], Z[i:i + 200]) for i in range(0, X.shape[0], 200)])
    no = P.rejilla('no')[P.casilla(X, Z)]
    gz, gx = np.gradient(Y, q)
    cuesta = np.hypot(gx, gz)
    C = np.empty((*X.shape, 3))
    C[:] = LOSA
    C[(X < -57.4) & (Z > 76) & (Z < 147)] = ASFALTO
    C[(X > -73) & (X < -47) & (Z > 38) & (Z < 76)] = TIERRA
    C[(X > -15) & (Z < 137) & (Z > 118)] = TIERRA
    C[(X > 0) & (X < 24) & (Z >= 137)] = (86, 92, 62)
    C[(Z < 80) & (X > -23)] = TIERRA
    for p in P.de_tipo('bancal'):
        C[P.dentro(p['poligono'], X, Z)] = (132, 114, 84)
    bajo = (Y < 5.2) & (X > -18)
    C[bajo] = ARENA
    C[(no | (cuesta > .85)) & (Y < 18.6)] = MATA
    C[(cuesta > 1.35) & (X > -12)] = ROCA
    k = np.clip((1.5 - Y) / .7, 0, 1)[..., None] * (bajo & (cuesta < .8))[..., None]
    C = C * (1 - k) + np.array(MOJADA) * k
    # relieve: luz del mar, como en la foto aérea
    s = np.clip(1 + (gx * .50 - gz * .18) / np.sqrt(1 + cuesta ** 2) * -1.0, .62, 1.3)
    tierra = Y > .1
    C = np.where(tierra[..., None], C * s[..., None], C)
    h = [a for a, _ in AGUA][::-1]
    M = np.stack([np.interp(Y, h, [c[i] for _, c in AGUA][::-1]) for i in range(3)], -1)
    w = np.clip((.16 - Y) / .16, 0, 1)[..., None]
    espuma = (np.exp(-((Y + .06) / .07) ** 2) * (X > 30))[..., None] * .55
    C = C * (1 - w) + M * w
    return np.clip(C * (1 - espuma) + np.array((206, 220, 214)) * espuma, 0, 255).astype(np.uint8)


def dibuja(ruta, caja):
    x0, z0, x1, z1 = caja
    k = PPM * SS
    im = Image.fromarray(fondo(caja)).resize((int((x1 - x0) * k), int((z1 - z0) * k)), Image.BICUBIC).convert('RGBA')
    f = lambda q: ((q[0] - x0) * k, (q[1] - z0) * k)  # noqa: E731
    d = ImageDraw.Draw(im)
    for e in P.EXACTAS:                                    # escaleras con sus peldaños, sendas y repisa como franja clara
        if 'linea' not in e or e['tipo'] not in ('escalera', 'senda'):
            continue
        for a, c in zip(e['linea'], e['linea'][1:]):
            L = math.dist(a[:2], c[:2])
            u, v = (c[0] - a[0]) / L, (c[1] - a[1]) / L
            w = e['ancho'] / 2
            d.polygon([f((a[0] - v * w, a[1] + u * w)), f((c[0] - v * w, c[1] + u * w)), f((c[0] + v * w, c[1] - u * w)), f((a[0] + v * w, a[1] - u * w))], fill=(170, 158, 134, 255) if e['tipo'] == 'escalera' else (150, 132, 98, 255))
            if e['tipo'] == 'escalera' and abs(a[2] - c[2]) > .5:
                n = int(L / .62)
                for i in range(n + 1):
                    q = (a[0] + u * L * i / n, a[1] + v * L * i / n)
                    d.line([f((q[0] - v * w, q[1] + u * w)), f((q[0] + v * w, q[1] - u * w))], fill=(112, 102, 84, 255), width=3)
    casas = [p['anillos'][0] for p in D.catastro('mp_calas')['partes'] if p['m2'] > 8 and p['plantas'] > 0]
    sombra = Image.new('L', im.size, 0)
    ds = ImageDraw.Draw(sombra)
    for r in casas:
        ds.polygon([(x + .9 * k, y + .9 * k) for x, y in map(f, r)], fill=120)
    salas = P.de_tipo('interior')
    im.alpha_composite(Image.merge('RGBA', [Image.new('L', im.size, 0)] * 3 + [sombra.filter(ImageFilter.GaussianBlur(k * .35))]))
    d = ImageDraw.Draw(im)
    for r in casas:
        d.polygon([f(q) for q in r], fill=(196, 200, 203, 255), outline=(84, 88, 92, 255))
    for p in salas:                                        # lo que se cruza por dentro, en hueco
        d.polygon([f(q) for q in p['poligono']], fill=(150, 146, 140, 255), outline=(96, 94, 90, 255))
    for p in P.de_tipo('matorral'):
        d.polygon([f(q) for q in p['poligono']], outline=(50, 62, 40, 110))
    estilo = {'parterre': (82, 98, 60, 255), 'seto': (60, 84, 48, 255), 'cresta de roca': (104, 88, 68, 255), 'celosía': (206, 190, 150, 255), 'panel': (206, 190, 150, 255), 'jardinera': (82, 98, 60, 255), 'edificio': (196, 200, 203, 255)}
    for p in P.de_tipo('tapia', 'muro', 'muro de contención', 'muro de bancal', 'murete', 'edificio', 'parterre', 'seto', 'cresta de roca', 'celosía', 'panel', 'jardinera'):
        d.polygon([f(q) for q in p['poligono']], fill=estilo.get(p['tipo'], (206, 200, 186, 255)), outline=(70, 66, 58, 255))
    for p in P.de_tipo('techo'):
        d.polygon([f(q) for q in p['poligono']], fill=(188, 178, 156, 255), outline=(70, 66, 58, 255))
    casa = [('caseta', 9.5, 143.0, 90)]
    G = []
    for c, x, z, r in P.COBERTURAS + casa:
        a, e, _ = P.MEDIDAS[c]
        u, w = (math.sin(math.radians(r)), math.cos(math.radians(r))), (math.cos(math.radians(r)), -math.sin(math.radians(r)))
        Q = [(x + u[0] * i * a / 2 + w[0] * j * e / 2, z + u[1] * i * a / 2 + w[1] * j * e / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        G.append((c, Q))
    capa = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa)
    for c, Q in G:
        dc.polygon([(x + 7, y + 9) for x, y in map(f, Q)], fill=(0, 0, 0, 95))
    for c, Q in G:
        dc.polygon([f(q) for q in Q], fill=(128, 108, 84, 255) if c.startswith('roca') else (214, 178, 104, 255), outline=(40, 36, 30, 255))
    im.alpha_composite(capa)
    copas = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(copas)
    for x, z, h in P.PINOS:
        r = 1.0 + min(h, 20) * .07
        dc.ellipse([*f((x - r, z - r)), *f((x + r, z + r))], fill=(62, 88, 50, 190), outline=(44, 62, 36, 200))
    im.alpha_composite(copas)
    fuera = Image.new('RGBA', im.size, (12, 14, 16, 120))
    ImageDraw.Draw(fuera).polygon([f(p) for p in P.LIMITE], fill=(0, 0, 0, 0))
    im.alpha_composite(fuera)
    ImageDraw.Draw(im).line([f(p) for p in P.LIMITE + P.LIMITE[:1]], fill=(230, 226, 214, 130), width=4, joint='curve')
    im = im.convert('RGB').resize((im.width // SS, im.height // SS), Image.LANCZOS).quantize(128, dither=Image.Dither.NONE)
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    im.save(ruta + '.tmp~', 'PNG', optimize=True)
    os.replace(ruta + '.tmp~', ruta)
    print('[juego de las calas] minimapa', im.size, os.path.getsize(ruta) // 1024, 'kB')


if __name__ == '__main__':
    os.environ.setdefault('BDB_MAPA', 'mp_calas')
    dibuja(sys.argv[1], [float(v) for v in sys.argv[2:6]] if len(sys.argv) > 5 else [-96.0, -6.0, 104.0, 174.0])
