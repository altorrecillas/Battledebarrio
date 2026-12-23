"""Hojas de contacto de las capturas de tools/test/vegshots.mjs (agente de VEGETACIÓN).

  python3 -I tools/test/vegsheet.py grid OUT.jpg --cols 6 --cell 480x270 [--crop 1.0] [--zoom 1.0] img1.jpg img2.jpg …
      rejilla con etiqueta (nombre del archivo sin prefijo); --crop f recorta el centro (fracción del ancho/alto) antes
      de escalar, para las vistas lejanas en que la planta ocupa poco.
  python3 -I tools/test/vegsheet.py lod OUT.jpg --cols 4 --cell 400x300 --crop 0.42 dir/prefijo
      pares LOD0 | LOD1 (capturas *_L0.jpg / *_L1.jpg de --lodab) recortados al centro, con la diferencia media
      absoluta (0-255) del recorte entre ambos; imprime una línea por planta.
"""
import glob
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageStat


def _args(argv):
    opts, files = {}, []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            files.append(argv[i])
            i += 1
    return opts, files


def _crop(im, f):
    W, H = im.size
    cw, ch = int(W * f), int(H * f)
    return im.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2))


def _label(d, x, y, text):
    d.rectangle([x, y, x + 8 + 6 * len(text), y + 13], fill=(0, 0, 0))
    d.text((x + 4, y + 1), text, fill=(255, 235, 90))


def grid(out, files, cols=6, cell=(480, 270), crop=1.0, strip=None):
    rows = (len(files) + cols - 1) // cols
    M = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (16, 16, 16))
    d = ImageDraw.Draw(M)
    for k, f in enumerate(files):
        im = _crop(Image.open(f).convert("RGB"), crop).resize(cell, Image.LANCZOS)
        x, y = (k % cols) * cell[0], (k // cols) * cell[1]
        M.paste(im, (x, y))
        lab = os.path.basename(f).rsplit(".", 1)[0]
        if strip and lab.startswith(strip):
            lab = lab[len(strip):]
        _label(d, x, y, lab[-60:])
    M.save(out, quality=90)
    print("saved", out, M.size)


def lod(out, prefix, cols=4, cell=(400, 300), crop=0.42):
    pairs = sorted(glob.glob(prefix + "*_L0.jpg"))
    n = len(pairs)
    rows = (n + cols - 1) // cols
    M = Image.new("RGB", (cell[0] * 2 * cols, cell[1] * rows), (16, 16, 16))
    d = ImageDraw.Draw(M)
    strip = os.path.basename(prefix)
    for k, f0 in enumerate(pairs):
        f1 = f0[:-7] + "_L1.jpg"
        a = _crop(Image.open(f0).convert("RGB"), crop)
        b = _crop(Image.open(f1).convert("RGB"), crop)
        diff = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
        name = os.path.basename(f0)[len(strip):-7]
        print(f"{name}: diferencia media LOD0/LOD1 = {diff:.1f}")
        x, y = (k % cols) * cell[0] * 2, (k // cols) * cell[1]
        M.paste(a.resize(cell, Image.LANCZOS), (x, y))
        M.paste(b.resize(cell, Image.LANCZOS), (x + cell[0], y))
        d.line([x + cell[0], y, x + cell[0], y + cell[1]], fill=(255, 255, 255), width=1)
        _label(d, x, y, f"{name}  LOD0 | LOD1  dif {diff:.1f}")
    M.save(out, quality=90)
    print("saved", out, M.size)


def main(argv):
    mode, out = argv[0], argv[1]
    opts, files = _args(argv[2:])
    cell = tuple(int(v) for v in opts.get("cell", "480x270").split("x"))
    cols = int(opts.get("cols", 6))
    crop = float(opts.get("crop", 1.0))
    if mode == "grid":
        grid(out, files, cols, cell, crop, opts.get("strip"))
    elif mode == "lod":
        lod(out, files[0], cols, cell, crop)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv[1:])
