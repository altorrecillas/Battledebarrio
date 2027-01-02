#!/usr/bin/env python3
"""Aligera las texturas del Barri de Jaén sin que se note: lado y calidad de cada mapa, elegidos con la misma medida que usa el juego
(src/core/TextureCompressor.js, LIMITES), mirados en el juego a 1 y a 5 m y sin perder más de 0,4 niveles de detalle de un píxel al de al lado.

    python3 -P tools/world/miami_platja/texturas/aligera.py --de <env sin aligerar> --a <env de salida> [--maestros carpeta]… [mp_granate …]

Entra lo que dejan goma.py, barrio_suelo.py, barrio_sur.py, barrio_norte.py, pinaza.py y costa_bar/laminas.py; si en --maestros está el PNG de origen
(<material>_nor.png, _orm.png, _diff.png) parte de él. Se pasa una vez, al publicar; sobre lo ya aligerado no se vuelve a pasar.
  · normales: solo X e Y; la Z va a tope (el juego la rehace: BC5) y el canal azul deja de pesar · JPEG de canales sueltos, como siempre
  · lisos (cal, repinte, gotelé, raspado): el juego ya tiraba el nivel grande al cargarlos
  · láminas del kit: mismo nombre y formato; en mp_barrio_obra el alfa (dónde tiñe el color de la pieza) se guarda con once niveles: era el 65 % del archivo"""
import io, os, sys
import numpy as np
from PIL import Image, ImageFile

ImageFile.MAXBLOCK = 1 << 26
RGB = dict(subsampling=0, optimize=True, progressive=True, keep_rgb=True)
# material: normal (lado, calidad), orm (lado, calidad), albedo (lado, calidad[, del alfa])
TEX = {
    'mp_caucho': ((1152, 58), (640, 58), (1536, 54)),
    'mp_granate': ((1344, 50), (640, 58), (1536, 80)),
    'mp_losa_trabada': ((1152, 66), (512, 72), (1536, 78)),
    'mp_grava_volcanica': ((1024, 50), (512, 50), (1024, 76)),
    'mp_hormigon_blanco': ((1024, 72), (640, 58), (1152, 84)),
    'mp_podotactil': ((684, 76), (340, 76), (1024, 72)),
    'mp_pintura_tactica': ((768, 62), (340, 72), (1024, 70, 60)),
    'mp_bloque': ((1536, 46), (640, 62), (1536, 74)),
    'mp_canizo': ((1024, 50), (512, 50), (1024, 78)),
    'mp_cal': ((768, 86), (512, 66), (768, 90)),
    'mp_raspado': ((1152, 52), (512, 66), (768, 88)),
    'mp_repinte': ((768, 86), (512, 66), (768, 90)),
    'mp_gotele': ((768, 58), (512, 52), (512, 90)),
    'mp_polietileno': ((512, 62), (256, 70), (512, 86)),
}
WEBP = {   # los que van enteros en WebP
    'textures/mp_tierra_removida/albedo.webp': (1024, 72),
    'textures/mp_pinaza/albedo.webp': (1536, 76, 70), 'textures/mp_pintadas/albedo.webp': (2048, 72, 60),
    'props/mp_barrio_color.webp': (2048, 68), 'props/mp_barrio_normal.webp': (2048, 52), 'props/mp_barrio_orm.webp': (1024, 70),
    'props/mp_barrio_obra_color.webp': (2048, 72, 45), 'props/mp_barrio_obra_normal.webp': (1536, 80), 'props/mp_barrio_obra_orm.webp': (1024, 72),
}
DETALLE = {'textures/detail/mp_caucho.jpg': (512, 88)}


def lado(im, l):
    w, h = im.size
    if w == l:
        return im
    t = (l, round(h * l / w / 4) * 4)
    return im.resize(t, Image.BOX if w % l == 0 else Image.LANCZOS)


def solo_xy(im):
    a = np.array(im.convert('RGB'))
    a[..., 2] = 255
    return Image.fromarray(a)


def codifica(im, formato, **k):
    b = io.BytesIO()
    im.save(b, formato, **k)
    return b.getvalue()


def webp(im, q, qa=None):
    return codifica(im, 'WEBP', quality=q, method=6, exact=True, **({} if qa is None else dict(alpha_quality=qa)))


def main():
    a = sys.argv[1:]
    def saca(k):
        r = []
        while k in a:
            i = a.index(k)
            r.append(a[i + 1])
            del a[i:i + 2]
        return r
    de, sal, maestros = saca('--de')[0], saca('--a')[0], saca('--maestros')
    antes = ahora = 0

    def origen(f, mat=None, clase=None):
        for d in maestros if mat else ():
            p = os.path.join(d, f'{mat}_{clase}.png')
            if os.path.exists(p):
                return Image.open(p)
        return Image.open(os.path.join(de, f))

    def escribe(f, datos):
        nonlocal antes, ahora
        d, viejo = os.path.join(sal, f), os.path.getsize(os.path.join(de, f))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        with open(d + '.tmp~', 'wb') as h:
            h.write(datos)
        os.replace(d + '.tmp~', d)
        antes, ahora = antes + viejo, ahora + len(datos)
        print(f'{f:46} {viejo / 1e3:6.0f} → {len(datos) / 1e3:5.0f} kB', flush=True)

    quiero = lambda f: not a or any(x in f for x in a)
    for m, (n, o, c) in TEX.items():
        f = f'textures/{m}/'
        if quiero(f):
            escribe(f + 'normal.jpg', codifica(solo_xy(lado(origen(f + 'normal.jpg', m, 'nor').convert('RGB'), n[0])), 'JPEG', quality=n[1], **RGB))
            escribe(f + 'orm.jpg', codifica(lado(origen(f + 'orm.jpg', m, 'orm').convert('RGB'), o[0]), 'JPEG', quality=o[1], **RGB))
            im = origen(f + 'albedo.webp', m, 'diff')
            escribe(f + 'albedo.webp', webp(lado(im if im.mode in ('RGB', 'RGBA') else im.convert('RGB'), c[0]), c[1], c[2] if len(c) > 2 else None))
    for f, r in WEBP.items():
        if quiero(f):
            im = lado(origen(f), r[0])
            if 'normal' in f:
                im = solo_xy(im)
            escribe(f, webp(im, r[1], r[2] if len(r) > 2 else None))
    for f, (l, q) in DETALLE.items():
        if quiero(f):
            escribe(f, codifica(lado(origen(f).convert('RGB'), l), 'JPEG', quality=q, **RGB))
    print(f'total {antes / 1e6:.2f} → {ahora / 1e6:.2f} MB')


if __name__ == '__main__':
    main()
