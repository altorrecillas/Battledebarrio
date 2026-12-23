"""Comparativas antes / después: une capturas de views.mjs lado a lado (o arriba / abajo) con rótulo.

  python3 tools/world/test/compare.py --before docs/renders/world/before --after docs/renders/world/after \
      --pairs before_menu0:after_menu0,before_close_cobble_1m:after_close_cobble_1m --out docs/renders/world \
      [--prefix cmp] [--width 1920] [--crop x0,y0,x1,y1]

Cada par se guarda como <out>/<prefix>_<nombre del después sin prefijo>.jpg (antes a la izquierda).
"""
import argparse
import os

from PIL import Image, ImageDraw, ImageFont


def label(img, text):
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype('DejaVuSans-Bold.ttf', max(18, img.height // 28))
    except OSError:
        f = ImageFont.load_default()
    pad = 8
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f)
    d.rectangle((0, 0, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), fill=(0, 0, 0))
    d.text((pad - x0, pad - y0), text, font=f, fill=(255, 255, 255))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--before', required=True)
    ap.add_argument('--after', required=True)
    ap.add_argument('--pairs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--prefix', default='cmp')
    ap.add_argument('--width', type=int, default=1920)
    ap.add_argument('--crop', default=None)
    ap.add_argument('--vertical', action='store_true')
    ap.add_argument('--labels', default='antes,después', help='rótulos de la izquierda y la derecha')
    a = ap.parse_args()
    for pr in a.pairs.split(','):
        b, f = pr.split(':')
        A = Image.open(os.path.join(a.before, b + '.jpg')).convert('RGB')
        B = Image.open(os.path.join(a.after, f + '.jpg')).convert('RGB')
        if a.crop:
            box = tuple(int(v) for v in a.crop.split(','))
            A, B = A.crop(box), B.crop(box)
        if a.vertical:
            w = a.width
            h = round(A.height * w / A.width)
            A, B = A.resize((w, h), Image.LANCZOS), B.resize((w, h), Image.LANCZOS)
            out = Image.new('RGB', (w, 2 * h + 6), (0, 0, 0))
            out.paste(A, (0, 0))
            out.paste(B, (0, h + 6))
        else:
            w = (a.width - 6) // 2
            h = round(A.height * w / A.width)
            A, B = A.resize((w, h), Image.LANCZOS), B.resize((w, h), Image.LANCZOS)
            out = Image.new('RGB', (2 * w + 6, h), (0, 0, 0))
            out.paste(A, (0, 0))
            out.paste(B, (w + 6, 0))
        la, lb = a.labels.split(',')
        label(A, la)
        label(B, lb)
        if a.vertical:
            out.paste(A, (0, 0))
            out.paste(B, (0, h + 6))
        else:
            out.paste(A, (0, 0))
            out.paste(B, (w + 6, 0))
        name = f.split('_', 1)[1] if '_' in f else f
        dst = os.path.join(a.out, f'{a.prefix}_{name}.jpg')
        out.save(dst, quality=90)
        print('[compare]', dst, out.size)


if __name__ == '__main__':
    main()
