# Une varias imágenes en una cuadrícula con etiquetas: python3 tools/test/montage.py out.jpg cols img1 img2 ...
import sys
from PIL import Image, ImageDraw
out, cols, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
ims = [Image.open(f).convert('RGB') for f in files]
w = max(i.width for i in ims); h = max(i.height for i in ims)
rows = (len(ims) + cols - 1) // cols
M = Image.new('RGB', (w * cols, h * rows), (20, 20, 20))
d = ImageDraw.Draw(M)
for k, (im, f) in enumerate(zip(ims, files)):
    x, y = (k % cols) * w, (k // cols) * h
    M.paste(im, (x, y))
    d.rectangle([x, y, x + 8 + 7 * len(f.split('/')[-1]), y + 16], fill=(0, 0, 0))
    d.text((x + 4, y + 2), f.split('/')[-1], fill=(255, 255, 0))
M.save(out, quality=88)
print('saved', out, M.size)
