"""Minimapa del barrio, con la paleta de los de la plaza y las calas: las capas de suelo de ja_calles, la goma azul de ja_plaza y las piezas del trazado. Con el Python del sistema (necesita PIL):

  python3 -P tools/world/blender/lvl_costa/ja_minimapa.py salida.png [x0 z0 x1 z1]
"""
import math
import os
import sys

if __name__ == '__main__':
    sys.path += [os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]), *(os.path.abspath(os.path.join(os.path.dirname(__file__), *p)) for p in (('..',), ('..', '..')))]
    os.environ.setdefault('BDB_MAPA', 'mp_jaen')
import numpy as np  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

from lvl_costa import datos as D  # noqa: E402
from lvl_costa import ja_calles as C  # noqa: E402
from lvl_costa import ja_plano as P  # noqa: E402
from lvl_costa import ja_plaza as Z  # noqa: E402

SUELOS = {'mp_asfalto_viejo': (74, 76, 80), 'mp_asfalto_parche': (64, 66, 70), 'mp_panot': (122, 117, 108), 'mp_losa_trabada': (134, 129, 120), 'mp_granate': (124, 72, 66), 'mp_podotactil': (120, 82, 72),
          'mp_grava_volcanica': (92, 62, 54), 'mp_tierra': (108, 94, 72), 'mp_tierra_mojada': (92, 78, 58), 'mp_hormigon': (128, 126, 120)}
CASA, FILO, SALA, TAPIA = (196, 200, 203, 255), (84, 88, 92, 255), (150, 146, 140, 255), (206, 200, 186, 255)
COLOR = {'seto': (66, 92, 52, 255), 'obra': (172, 96, 66, 255), 'poda': (112, 104, 66, 255)}
PPM, SS = 8, 2


def fondo(caja):
    x0, z0, x1, z1 = caja
    q = .2
    X, Y = np.meshgrid(np.arange(x0, x1, q) + q / 2, np.arange(z0, z1, q) + q / 2)
    capas = C.trazado()['capas']
    tono = np.array([SUELOS.get(c['mat'], (118, 114, 106)) for c in capas] + [(96, 92, 84)], float)
    k = np.asarray(C.capa_en(X.ravel(), Y.ravel())).reshape(X.shape)
    im = tono[np.where((k < 0) | (k >= len(capas)), len(capas), k).astype(int)]
    m = P.dentro(Z.PLAZA, X, Y)                            # la goma: lo último que contiene al punto, manda
    for _, t, an in Z._zonas():
        n = m if an is None else m & P.dentro([tuple(v) for v in an], X, Y)
        c = np.clip(np.array(t[:3], float), 0, 1) ** (1 / 2.2) * 255
        im[n] = c * .62 + np.array((84, 92, 100)) * .26
    return np.clip(im, 0, 255).astype(np.uint8)


def dibuja(ruta, caja):
    x0, z0, x1, z1 = caja
    k = PPM * SS
    suelo = Image.fromarray(fondo(caja)).resize((int((x1 - x0) * k), int((z1 - z0) * k)), Image.BICUBIC).convert('RGBA')
    im = suelo.copy()
    f = lambda q: ((q[0] - x0) * k, (q[1] - z0) * k)  # noqa: E731
    casas = [p['anillos'][0] for p in D.catastro('mp_jaen')['partes'] if p['m2'] > 8 and p['plantas'] > 0]
    sombra = Image.new('L', im.size, 0)
    ds = ImageDraw.Draw(sombra)
    for r in casas:
        ds.polygon([(x + .9 * k, y + .9 * k) for x, y in map(f, r)], fill=120)
    im.alpha_composite(Image.merge('RGBA', [Image.new('L', im.size, 0)] * 3 + [sombra.filter(ImageFilter.GaussianBlur(k * .35))]))
    d = ImageDraw.Draw(im)
    for a in P.de_tipo('parcela'):                         # tapias de las fincas, sin lo que está abierto
        d.line([f(q) for q in a['poli'] + a['poli'][:1]], fill=TAPIA, width=int(.34 * k))
    hueco = Image.new('L', im.size, 0)
    dh = ImageDraw.Draw(hueco)
    for h in P.de_tipo('hueco', 'patio'):
        dh.polygon([f(q) for q in h['poli']], fill=255)
    im.paste(suelo, (0, 0), hueco)
    d = ImageDraw.Draw(im)
    for r in casas:
        d.polygon([f(q) for q in r], fill=CASA, outline=FILO)
    im.paste(suelo, (0, 0), hueco)                         # los patios que el Catastro cuenta como casa
    d = ImageDraw.Draw(im)
    for p in P.de_tipo('macizo'):
        d.polygon([f(q) for q in p['poli']], fill=CASA, outline=FILO)
    for p in P.de_tipo('sala'):                            # lo que se cruza por dentro, en hueco
        d.polygon([f(q) for q in p['poli']], fill=SALA, outline=FILO, width=3)
    vanos, muros = Image.new('RGBA', im.size, (0, 0, 0, 0)), Image.new('L', im.size, 0)        # puertas y ventanas, solo en el grueso del muro
    dv, dm = ImageDraw.Draw(vanos), ImageDraw.Draw(muros)
    for r in casas + [p['poli'] for p in P.de_tipo('macizo')]:
        dm.polygon([f(q) for q in r], fill=255)
    for p in P.de_tipo('puerta', 'ventana'):
        dv.polygon([f(q) for q in p['poli']], fill=SALA if p['tipo'] == 'puerta' else (140, 172, 190, 255))
    vanos.putalpha(ImageChops.darker(vanos.getchannel('A'), muros))
    im.alpha_composite(vanos)
    d = ImageDraw.Draw(im)
    x, z, r = P.CRATER                                     # el cuenco de hormigón blanco, con su hueco
    d.ellipse([*f((x - r * .72, z - r * .72)), *f((x + r * .72, z + r * .72))], outline=(214, 212, 204, 255), width=int(.9 * k))
    d.ellipse([*f((x - r * .46, z - r * .46)), *f((x + r * .46, z + r * .46))], outline=(168, 166, 160, 255), width=int(.25 * k))
    for p in P.de_tipo('muro', 'reja', 'peto'):
        d.polygon([f(q) for q in p['poli']], fill=TAPIA, outline=(70, 66, 58, 255))
    for p in P.de_tipo('azotea', 'escalera'):
        d.polygon([f(q) for q in p['poli']], fill=(214, 148, 70, 255), outline=(70, 50, 30, 255))
    G = []
    for p in P.SUELTAS:
        n = p.get('nombre') or ''
        G.append(([f(q) for q in p['poli']], COLOR['obra'] if 'valla' in n else COLOR['poda'] if 'poda' in n else COLOR['seto'] if p['clase'] == 'setoalto' else (214, 178, 104, 255)))
    capa = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa)
    for q, _ in G:
        dc.polygon([(x + 6, y + 8) for x, y in q], fill=(0, 0, 0, 95))
    for q, c in G:
        dc.polygon(q, fill=c, outline=(40, 36, 30, 255))
    im.alpha_composite(capa)
    copas = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(copas)
    for p in P.de_tipo('copa'):
        q = np.array(p['poli'])
        c, r = q.mean(0), float(np.hypot(*(q - q.mean(0)).T).max())
        r = min(r, 3.0)
        dc.ellipse([*f((c[0] - r, c[1] - r)), *f((c[0] + r, c[1] + r))], fill=(62, 88, 50, 170), outline=(44, 62, 36, 200))
    im.alpha_composite(copas)
    fuera = Image.new('RGBA', im.size, (12, 14, 16, 120))
    ImageDraw.Draw(fuera).polygon([f(p) for p in P.LIMITE], fill=(0, 0, 0, 0))
    im.alpha_composite(fuera)
    ImageDraw.Draw(im).line([f(p) for p in P.LIMITE + P.LIMITE[:1]], fill=(230, 226, 214, 130), width=4, joint='curve')
    im = im.convert('RGB').resize((im.width // SS, im.height // SS), Image.LANCZOS).quantize(128, dither=Image.Dither.NONE)
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    im.save(ruta + '.tmp~', 'PNG', optimize=True)
    os.replace(ruta + '.tmp~', ruta)
    print('[juego del barrio] minimapa', im.size, os.path.getsize(ruta) // 1024, 'kB')


if __name__ == '__main__':
    dibuja(sys.argv[1], [float(v) for v in sys.argv[2:6]] if len(sys.argv) > 5 else [-69.0, -85.0, 82.0, 66.0])
