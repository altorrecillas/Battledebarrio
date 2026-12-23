"""Printed construction-site scrim (malla de obra) for the fence panels: original fictional builder
"CONSTRUCCIONES RUIZ" (same brand as the scaffolding banner) + "OBRA — PROHIBIDO EL PASO".

  _gen/scrim_albedo.png  1024 x 512 RGB   (one fence panel, ~3.5 m x 1.75 m)
  _gen/scrim_normal.png  weave normal map
  _gen/scrim_orm.png     AO 1, roughness ~0.9, metal 0

Run: python3 -P tools/world/make_textures.py scrim
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, '_gen')
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
COND = '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
NARROW = '/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf'


def fit(path, text, width, size):
    f = ImageFont.truetype(path, size)
    while size > 8:
        b = f.getbbox(text)
        if b[2] - b[0] <= width:
            break
        size -= 1
        f = ImageFont.truetype(path, size)
    return f


def build():
    W, H = 1024, 512
    rng = np.random.default_rng(5)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # knitted shade-net weave: diagonal ribs + holes
    rib = 0.5 + 0.5 * np.sin((xx + yy) * 2 * math.pi / 5.0) * np.sin((xx - yy) * 2 * math.pi / 5.0)
    holes = (np.sin(xx * 2 * math.pi / 5.0) > 0.85) & (np.sin(yy * 2 * math.pi / 5.0) > 0.85)
    base = np.array([31, 78, 46], np.float32) / 255.0
    col = base[None, None, :] * (0.82 + 0.3 * rib[..., None])
    col = np.where(holes[..., None], col * 0.35, col)
    img = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    # printed white band
    y0, y1 = 140, 372
    d.rectangle([0, y0, W, y1], fill=(236, 234, 226))
    # hazard stripes along the band edges
    for (ya, yb) in ((y0, y0 + 16), (y1 - 16, y1)):
        for x in range(-40, W + 40, 40):
            d.polygon([(x, yb), (x + 20, ya), (x + 40, ya), (x + 20, yb)], fill=(242, 183, 5))
            d.polygon([(x + 20, yb), (x + 40, ya), (x + 60, ya), (x + 40, yb)], fill=(26, 26, 26))
    # builder logo: yellow square with a black crane silhouette
    lx, ly, ls = 34, y0 + 36, 158
    d.rectangle([lx, ly, lx + ls, ly + ls], fill=(242, 183, 5))
    d.rectangle([lx + 8, ly + 8, lx + ls - 8, ly + ls - 8], outline=(26, 26, 26), width=5)
    # crane: mast, jib, counter-jib, hook
    mx = lx + 58
    d.rectangle([mx, ly + 30, mx + 12, ly + ls - 22], fill=(26, 26, 26))
    d.rectangle([mx - 30, ly + 34, lx + ls - 22, ly + 44], fill=(26, 26, 26))
    d.line([(mx + 6, ly + 20), (lx + ls - 24, ly + 36)], fill=(26, 26, 26), width=3)
    d.line([(mx + 6, ly + 20), (mx - 28, ly + 36)], fill=(26, 26, 26), width=3)
    d.rectangle([mx - 30, ly + 44, mx - 14, ly + 60], fill=(26, 26, 26))
    hx = lx + ls - 44
    d.line([(hx, ly + 44), (hx, ly + 96)], fill=(26, 26, 26), width=3)
    d.rectangle([hx - 14, ly + 96, hx + 14, ly + 118], fill=(26, 26, 26))
    d.rectangle([mx - 22, ly + ls - 30, mx + 34, ly + ls - 18], fill=(26, 26, 26))
    # company name + slogan
    f1 = fit(NARROW, 'CONSTRUCCIONES RUIZ', 520, 76)
    d.text((222, y0 + 30), 'CONSTRUCCIONES RUIZ', font=f1, fill=(26, 26, 26))
    f2 = fit(COND, 'REHABILITACIÓN DE FACHADAS · OBRA NUEVA', 520, 26)
    d.text((224, y0 + 114), 'REHABILITACIÓN DE FACHADAS · OBRA NUEVA', font=f2, fill=(70, 70, 70))
    f3 = fit(BOLD, 'OBRA — PROHIBIDO EL PASO', 520, 40)
    d.rectangle([222, y0 + 152, 760, y0 + 206], fill=(200, 20, 26))
    d.text((234, y0 + 158), 'OBRA — PROHIBIDO EL PASO', font=f3, fill=(255, 255, 255))
    # no-entry pictogram (red circle, white bar) + hard-hat warning (blue circle)
    cx, cy, r = 850, (y0 + y1) // 2, 70
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(200, 20, 26))
    d.rectangle([cx - 46, cy - 12, cx + 46, cy + 12], fill=(255, 255, 255))
    cx2, r2 = 960, 44
    d.ellipse([cx2 - r2, cy - r2, cx2 + r2, cy + r2], fill=(20, 80, 170))
    d.pieslice([cx2 - 26, cy - 22, cx2 + 26, cy + 26], 180, 360, fill=(255, 255, 255))
    d.rectangle([cx2 - 32, cy + 2, cx2 + 32, cy + 9], fill=(255, 255, 255))
    # the print sits on the net: let the weave show through
    a = np.asarray(img).astype(np.float32) / 255.0
    band = ((yy >= y0) & (yy <= y1)).astype(np.float32)
    a = a * (1 - band[..., None] * (0.18 * (1 - rib[..., None])))
    a = np.where((holes & (band > 0))[..., None], a * 0.55, a)
    # weathering: dust from the ground, sun fading, dirty streaks
    dust = np.clip((yy / H - 0.65) / 0.35, 0, 1) ** 1.5
    n = np.asarray(Image.fromarray((rng.random((H // 16, W // 16)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255.0
    dcol = np.array([0.55, 0.48, 0.38])
    k = (dust * (0.35 + 0.4 * n))[..., None]
    a = a * (1 - k) + dcol * k
    streak = np.asarray(Image.fromarray((rng.random((1, W // 8)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255.0
    a = a * (0.92 + 0.08 * streak[..., None])
    alb = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    alb.save(os.path.join(GEN, 'scrim_albedo.png'))
    # normal from the weave height
    h = (rib * 0.6 - holes * 0.8).astype(np.float32)
    h = np.asarray(Image.fromarray(((h - h.min()) / (np.ptp(h) + 1e-6) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))) / 255.0
    gy, gx = np.gradient(h * 2.0)
    nrm = np.stack([-gx, gy, np.ones_like(h)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    Image.fromarray(((nrm * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(GEN, 'scrim_normal.png'))
    orm = np.stack([np.ones_like(h), np.full_like(h, 0.88), np.zeros_like(h)], -1)
    Image.fromarray((orm * 255).astype(np.uint8)).save(os.path.join(GEN, 'scrim_orm.png'))
