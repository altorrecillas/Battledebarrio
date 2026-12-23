"""Procedural decal atlas for calle_del_sol (all original art, generated here).

  _gen/decals_albedo.png  2048 RGBA (alpha = coverage)
  _gen/decals_normal.png  2048 RGB  (tangent space, +Y up in image space = v up)
  _gen/decals_orm.png     2048 RGB  (R = AO 1, G = roughness, B = metalness)

Layout: tools/world/decals.py. Run: python3 -P tools/world/make_textures.py decals
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import decals as DC

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, '_gen')
F = {
    'bold': '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    'narrow': '/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf',
    'gothic': '/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf',
    'script': '/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf',
    'serif': '/usr/share/fonts/opentype/urw-base35/P052-Bold.otf',
    'cond': '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
    'mono': '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf',
}


def font(k, s):
    return ImageFont.truetype(F[k], int(s))


# ----------------------------------------------------------------------------------------- helpers
def fnoise(h, w, cells, octaves=4, seed=0, persist=0.5):
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    c = cells
    for _ in range(octaves):
        g = rng.random((max(2, int(c * h / max(h, w)) + 2), max(2, int(c * w / max(h, w)) + 2))).astype(np.float32)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += np.asarray(im).astype(np.float32) / 255.0 * amp
        tot += amp
        amp *= persist
        c *= 2
    return out / tot


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def grid(h, w):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return yy, xx


class Layer:
    """RGBA albedo + roughness + metal + height for one atlas rect."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rgb = np.zeros((h, w, 3), np.float32)
        self.a = np.zeros((h, w), np.float32)
        self.rough = np.full((h, w), 0.85, np.float32)
        self.metal = np.zeros((h, w), np.float32)
        self.hgt = np.zeros((h, w), np.float32)

    def over(self, rgb, a, rough=None, metal=None):
        """Alpha-composite a layer (rgb HxWx3 or tuple, a HxW) over this one."""
        rgb = np.broadcast_to(np.asarray(rgb, np.float32), self.rgb.shape)
        a = np.clip(a, 0, 1)
        na = a + self.a * (1 - a)
        self.rgb = np.where(na[..., None] > 1e-5, (rgb * a[..., None] + self.rgb * (self.a * (1 - a))[..., None]) /
                            np.maximum(na[..., None], 1e-5), self.rgb)
        if rough is not None:
            self.rough = self.rough * (1 - a) + np.asarray(rough, np.float32) * a
        if metal is not None:
            self.metal = self.metal * (1 - a) + np.asarray(metal, np.float32) * a
        self.a = na


def mask_from_draw(w, h, fn, blur=0.0):
    im = Image.new('L', (w, h), 0)
    fn(ImageDraw.Draw(im), im)
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(im).astype(np.float32) / 255.0


# ----------------------------------------------------------------------------------------- ground
def paint(w, h, seed, wear=0.55):
    L = Layer(w, h)
    yy, xx = grid(h, w)
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    n = fnoise(h, w, 24, 4, seed)
    a = sstep(1.0, 7.0, edge + (n - 0.5) * 9.0)
    grain = fnoise(h, w, 160, 2, seed + 1, 0.6)
    zones = fnoise(h, w, 5, 3, seed + 2)
    a *= np.clip((grain - zones * wear) * 4.0 + 0.55, 0, 1)
    shade = 0.82 + 0.1 * fnoise(h, w, 40, 3, seed + 3)
    L.over(np.stack([shade, shade, shade * 0.97], -1), a * 0.95, rough=0.58)
    L.hgt = a * 0.25
    return L


def zebra(w, h, seed):
    L = paint(w, h, seed, wear=0.35)
    yy, xx = grid(h, w)
    # two tyre tracks across the bar wear the paint away
    tr = np.exp(-((xx / w - 0.3) / 0.07) ** 2) + np.exp(-((xx / w - 0.72) / 0.07) ** 2)
    keep = 1.0 - np.clip(tr * (0.6 + 0.6 * fnoise(h, w, 30, 3, seed + 9)), 0, 0.85)
    L.a *= keep
    return L


def tyre(w, h, seed):
    L = Layer(w, h)
    yy, xx = grid(h, w)
    band = np.exp(-((yy / h - 0.5) / 0.22) ** 2)
    streak = fnoise(h, w, 6, 3, seed)[..., ] * 0.5 + 0.5 * fnoise(h, w, 40, 2, seed + 1)
    st = np.asarray(Image.fromarray((streak * 255).astype(np.uint8)).resize((w, h // 8 + 1)).resize((w, h))) / 255.0
    ends = sstep(0, 0.15, xx / w) * sstep(0, 0.15, 1 - xx / w)
    L.over((0.02, 0.02, 0.022), band * (0.25 + 0.3 * st) * ends, rough=0.55)
    return L


def grime_strip(w, h, seed):
    """Wall-base grime on the ground: strongest along the top edge (the wall side)."""
    L = Layer(w, h)
    yy, xx = grid(h, w)
    v = yy / h
    n = fnoise(h, w, 14, 4, seed)
    a = np.clip((1 - v) ** 1.6 * (0.35 + 0.55 * n), 0, 1) * 0.75
    ends = sstep(0, 0.08, xx / w) * sstep(0, 0.08, 1 - xx / w)
    L.over((0.09, 0.08, 0.065), a * ends, rough=0.92)
    return L


def grate(w, h, seed, diag=False):
    L = Layer(w, h)
    yy, xx = grid(h, w)
    fr = 10
    inside = (xx > fr) & (xx < w - fr) & (yy > fr) & (yy < h - fr)
    hgt = np.where(inside, 0.0, 0.9).astype(np.float32)
    if diag:
        t = ((xx + yy * 0.6) % 22) / 22
    else:
        t = (xx % 20) / 20
    bar = (t > 0.62) | ~inside
    slot = inside & ~bar
    iron = 0.13 + 0.05 * fnoise(h, w, 20, 3, seed)
    rgb = np.stack([iron, iron * 0.97, iron * 0.93], -1)
    rgb = np.where(slot[..., None], 0.012, rgb)
    rust = fnoise(h, w, 10, 3, seed + 4)
    rgb = np.where((rust > 0.62)[..., None] & ~slot[..., None], rgb * np.array([1.6, 1.05, 0.7]), rgb)
    a = np.ones((h, w), np.float32)
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    a *= sstep(0.0, 2.0, edge)
    L.over(rgb, a, rough=np.where(slot, 0.9, np.where(bar, 0.42, 0.6)), metal=np.where(slot, 0.0, 0.55))
    L.hgt = np.where(slot, -0.6, hgt + bar * 0.5)
    return L


def manhole(S, seed, square=False, text='SANEAMIENTO'):
    L = Layer(S, S)
    yy, xx = grid(S, S)
    c = (S - 1) / 2
    if square:
        d = np.maximum(np.abs(xx - c), np.abs(yy - c))
    else:
        d = np.hypot(xx - c, yy - c)
    r = S / 2 - 5
    a = sstep(r + 1.5, r - 0.5, d)
    frame = (d > r - 13)
    gap = (d > r - 16) & ~frame
    plate = d <= r - 16
    hgt = np.where(frame, 0.7, np.where(gap, -0.8, 0.2)).astype(np.float32)
    if square:
        # diamond tread plate
        u = ((xx + yy) % 16) / 16
        v = ((xx - yy) % 16) / 16
        lump = (np.abs(u - 0.5) < 0.18) & (np.abs(v - 0.5) < 0.18)
    else:
        ang = np.arctan2(yy - c, xx - c)
        rings = (np.sin(d / 5.2) > 0.55)
        ribs = (np.abs(np.sin(ang * 12)) > 0.93)
        lump = (rings | ribs) & (d < r - 40) | ((d > r - 28) & (d < r - 24))
    hgt = hgt + np.where(plate & lump, 0.6, 0.0)
    worn = 0.1 + 0.05 * fnoise(S, S, 12, 3, seed)
    rgb = np.stack([worn, worn * 0.97, worn * 0.92], -1)
    rgb = np.where((plate & lump)[..., None] | frame[..., None], rgb * 1.7, rgb)       # polished by traffic
    rgb = np.where(gap[..., None], 0.015, rgb)
    rust = fnoise(S, S, 8, 3, seed + 2)
    rgb = np.where((rust > 0.6)[..., None] & ~(plate & lump)[..., None], rgb * np.array([1.9, 1.15, 0.7]), rgb)
    L.over(rgb, a, rough=np.where(plate & lump, 0.35, 0.68), metal=np.where(gap, 0.0, 0.65))
    L.hgt = hgt * a
    # embossed text (ring / band)
    tim = Image.new('L', (S, S), 0)
    td = ImageDraw.Draw(tim)
    if square:
        f = font('cond', S * 0.13)
        b = td.textbbox((0, 0), text, font=f)
        td.text(((S - (b[2] - b[0])) / 2 - b[0], S * 0.42 - b[1]), text, font=f, fill=255)
    else:
        f = font('cond', S * 0.075)
        R = r - 33
        n = len(text)
        for i, ch in enumerate(text):
            t = math.pi * (0.78 + 1.44 * i / max(n - 1, 1))          # along the upper arc
            ci = Image.new('L', (40, 40), 0)
            ImageDraw.Draw(ci).text((10, 6), ch, font=f, fill=255)
            ci = ci.rotate(-math.degrees(t) - 90, resample=Image.BICUBIC)
            x = c + math.cos(t) * R - 20
            y = c + math.sin(t) * R - 20
            tim.paste(ci, (int(x), int(y)), ci)
    tm = np.asarray(tim).astype(np.float32) / 255.0
    L.rgb = L.rgb * (1 + tm[..., None] * 0.7)
    L.hgt = L.hgt + tm * 0.5
    return L


def crack_paths(w, h, rng, n, step=(5, 12), branch=0.08, steps=(18, 60)):
    paths = []
    for _ in range(n):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        ang = rng.uniform(0, 2 * math.pi)
        stack = [(x, y, ang, rng.randint(*steps))]
        while stack:
            x, y, ang, k = stack.pop()
            pts = [(x, y)]
            for _ in range(k):
                ang += rng.gauss(0, 0.45)
                s = rng.uniform(*step)
                x += math.cos(ang) * s
                y += math.sin(ang) * s
                pts.append((x, y))
                if rng.random() < branch and len(stack) < 30:
                    stack.append((x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.6, 1.3), k // 2))
            paths.append(pts)
    return paths


def cracks(w, h, seed, sealed=False):
    rng = random.Random(seed)
    L = Layer(w, h)
    paths = crack_paths(w, h, rng, 9 if not sealed else 5, branch=0.06 if not sealed else 0.03)
    wid = 9 if sealed else 2

    def draw(d, im):
        for p in paths:
            d.line(p, fill=255, width=wid, joint='curve')
    m = mask_from_draw(w, h, draw, blur=1.2 if sealed else 0.6)
    halo = mask_from_draw(w, h, lambda d, im: [d.line(p, fill=255, width=wid + 8) for p in paths], blur=4)
    yy, xx = grid(h, w)
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    fade = sstep(0, 40, edge)
    if sealed:
        # betún de sellado viejo: casi negro, mate (0,9: el sol y el cielo no le sacan brillo azul) y sin borde
        # (ni halo claro ni relieve que dibuje un canto brillante)
        L.over((0.014, 0.014, 0.014), m * 0.93 * fade, rough=0.9)
        L.hgt = m * 0.06
    else:
        L.over((0.06, 0.055, 0.05), halo * 0.22 * fade, rough=0.9)
        L.over((0.01, 0.01, 0.01), m * 0.92 * fade, rough=0.95)
        L.hgt = -m * 0.6
    return L


def blob_mask(w, h, seed, rx=0.42, ry=0.4, rough_amt=0.35, cells=6):
    yy, xx = grid(h, w)
    dx = (xx / w - 0.5) / rx
    dy = (yy / h - 0.5) / ry
    d = np.sqrt(dx * dx + dy * dy)
    n = fnoise(h, w, cells, 4, seed)
    return d + (n - 0.5) * rough_amt * 2


def puddle(w, h, seed):
    L = Layer(w, h)
    d = blob_mask(w, h, seed, 0.44, 0.4, 0.5)
    wet = sstep(1.08, 0.86, d)
    water = sstep(0.92, 0.78, d)
    L.over((0.05, 0.048, 0.045), wet * 0.45, rough=0.38)
    L.over((0.03, 0.03, 0.031), water * 0.62, rough=0.07)
    return L


def patch(w, h, seed):
    L = Layer(w, h)
    yy, xx = grid(h, w)
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    n = fnoise(h, w, 20, 4, seed)
    a = sstep(2, 10, edge + (n - 0.5) * 14)
    grain = fnoise(h, w, 120, 2, seed + 1)
    base = 0.07 + 0.05 * grain + 0.02 * fnoise(h, w, 8, 3, seed + 2)
    L.over(np.stack([base, base, base * 1.02], -1), a * 0.93, rough=0.88)
    # junta de betún del parche: mate y sin relieve de canto (antes brillaba y reflejaba el cielo)
    seam = (a > 0.05) & (a < 0.6)
    L.over((0.016, 0.016, 0.016), seam.astype(np.float32) * 0.5, rough=0.92)
    L.hgt = a * 0.06
    return L


def oil(S, seed):
    L = Layer(S, S)
    d = blob_mask(S, S, seed, 0.36, 0.34, 0.55, 5)
    for k, (lo, hi, al) in enumerate(((1.05, 0.7, 0.09), (0.8, 0.45, 0.1), (0.5, 0.2, 0.09))):
        L.over((0.018, 0.016, 0.014), sstep(lo, hi, d + (fnoise(S, S, 10, 3, seed + k) - 0.5) * 0.3) * al, rough=0.35)
    return L


def dirt(S, seed, col=(0.2, 0.16, 0.11)):
    L = Layer(S, S)
    d = blob_mask(S, S, seed, 0.4, 0.4, 0.7, 4)
    n = fnoise(S, S, 30, 3, seed + 3)
    L.over(col, sstep(1.0, 0.45, d) * (0.25 + 0.45 * n), rough=0.95)
    return L


def scatter_items(w, h, seed, n_butts=40, n_paper=10, n_leaves=30, n_caps=6, leaves_only=False):
    rng = random.Random(seed)
    rgba = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sh = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(rgba)
    ds = ImageDraw.Draw(sh)

    def poly(pts, col):
        d.polygon(pts, fill=col)
        ds.polygon([(x + 2, y + 2) for x, y in pts], fill=110)

    def rect_rot(cx, cy, lw, lh, ang):
        c, s = math.cos(ang), math.sin(ang)
        return [(cx + c * x - s * y, cy + s * x + c * y) for (x, y) in
                ((-lw / 2, -lh / 2), (lw / 2, -lh / 2), (lw / 2, lh / 2), (-lw / 2, lh / 2))]
    m = 14
    if not leaves_only:
        for _ in range(n_butts):
            cx, cy, a = rng.uniform(m, w - m), rng.uniform(m, h - m), rng.uniform(0, 6.28)
            poly(rect_rot(cx, cy, 9, 3, a), (235, 230, 220, 255))
            poly(rect_rot(cx + math.cos(a) * 6, cy + math.sin(a) * 6, 4, 3.2, a), (200, 130, 60, 255))
        for _ in range(n_paper):
            cx, cy, a = rng.uniform(30, w - 30), rng.uniform(30, h - 30), rng.uniform(0, 6.28)
            col = rng.choice([(230, 228, 220), (240, 240, 235), (210, 60, 50), (60, 110, 190), (240, 200, 60)])
            pts = rect_rot(cx, cy, rng.uniform(14, 34), rng.uniform(10, 24), a)
            pts = [(x + rng.uniform(-3, 3), y + rng.uniform(-3, 3)) for x, y in pts]
            poly(pts, col + (255,))
        for _ in range(n_caps):
            cx, cy = rng.uniform(m, w - m), rng.uniform(m, h - m)
            col = rng.choice([(180, 30, 30), (200, 180, 60), (160, 160, 165)])
            d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=col + (255,))
            ds.ellipse([cx - 3, cy - 2, cx + 6, cy + 6], fill=110)
    for _ in range(n_leaves):
        cx, cy, a = rng.uniform(m, w - m), rng.uniform(m, h - m), rng.uniform(0, 6.28)
        L, W_ = rng.uniform(8, 16), rng.uniform(4, 8)
        col = rng.choice([(120, 90, 40), (150, 110, 50), (95, 75, 35), (170, 140, 60), (90, 110, 40), (60, 85, 30)])
        pts = []
        for i in range(10):
            t = i / 9 * 2 * math.pi
            x, y = math.cos(t) * L / 2, math.sin(t) * W_ / 2 * (1 - 0.3 * math.cos(t))
            pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
        poly(pts, col + (255,))
    arr = np.asarray(rgba).astype(np.float32) / 255.0
    s = np.asarray(sh.filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255.0
    Lr = Layer(w, h)
    Lr.over((0.0, 0.0, 0.0), s * 0.5, rough=0.9)
    Lr.over(arr[..., :3] ** 2.2, arr[..., 3], rough=0.8)
    return Lr


def stains(S, seed):
    rng = random.Random(seed)
    L = Layer(S, S)

    def draw(d, im):
        for _ in range(70):
            x, y, r = rng.uniform(6, S - 6), rng.uniform(6, S - 6), rng.uniform(1.5, 4.2)
            d.ellipse([x - r, y - r, x + r, y + r], fill=int(rng.uniform(140, 230)))
    m = mask_from_draw(S, S, draw, blur=0.5)
    L.over((0.14, 0.135, 0.13), m * 0.8, rough=0.6)
    for k in range(3):
        L.over((0.16, 0.11, 0.06), sstep(1.0, 0.5, blob_mask(S, S, seed + 10 + k, 0.12, 0.1, 0.6, 5)) * 0.3, rough=0.7)
    return L


def sidewalk_mix(w, h, seed):
    L = stains(h, seed)
    big = Layer(w, h)
    for i in range(w // h):
        s = stains(h, seed + i * 7)
        big.rgb[:, i * h:(i + 1) * h] = s.rgb
        big.a[:, i * h:(i + 1) * h] = s.a
        big.rough[:, i * h:(i + 1) * h] = s.rough
    n = fnoise(h, w, 10, 4, seed + 99)
    big.over((0.12, 0.1, 0.08), sstep(0.55, 0.8, n) * 0.25, rough=0.9)
    return big


# ----------------------------------------------------------------------------------------- walls
def graffiti(w, h, seed, text, fnt, fill_a, fill_b, outline, shadow=(20, 20, 30), drips=True, rot=None, tag=False):
    rng = random.Random(seed)
    rot = rng.uniform(-7, 7) if rot is None else rot
    big = Image.new('L', (w * 2, h * 2), 0)
    f = font(fnt, h * (1.1 if tag else 0.9))
    d = ImageDraw.Draw(big)
    b = d.textbbox((0, 0), text, font=f)
    tw, th = b[2] - b[0], b[3] - b[1]
    sc = min(1.0, (w * 1.6) / max(tw, 1), (h * 1.4) / max(th, 1))
    f = font(fnt, h * (1.1 if tag else 0.9) * sc)
    b = d.textbbox((0, 0), text, font=f)
    tw, th = b[2] - b[0], b[3] - b[1]
    ox, oy = w - tw / 2 - b[0], h - th / 2 - b[1]
    stroke = 3 if tag else 9
    fill_m = Image.new('L', big.size, 0)
    ImageDraw.Draw(fill_m).text((ox, oy), text, font=f, fill=255)
    out_m = Image.new('L', big.size, 0)
    ImageDraw.Draw(out_m).text((ox, oy), text, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
    sh_m = Image.new('L', big.size, 0)
    ImageDraw.Draw(sh_m).text((ox + 10, oy + 10), text, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
    if drips and not tag:
        dd = ImageDraw.Draw(out_m)
        fm = np.asarray(fill_m)
        for _ in range(14):
            x = int(rng.uniform(ox, ox + tw))
            col = np.nonzero(fm[:, min(max(x, 0), fm.shape[1] - 1)] > 128)[0]
            if len(col) == 0:
                continue
            y0 = col.max()
            L = rng.uniform(15, 70)
            dd.line([(x, y0), (x, y0 + L)], fill=255, width=rng.choice([3, 4, 5]))
            dd.ellipse([x - 3, y0 + L - 3, x + 3, y0 + L + 3], fill=255)
    ims = []
    for m in (fill_m, out_m, sh_m):
        m = m.rotate(rot, resample=Image.BICUBIC, center=(w, h)).resize((w, h), Image.LANCZOS)
        ims.append(np.asarray(m.filter(ImageFilter.GaussianBlur(0.9))).astype(np.float32) / 255.0)
    fm, om, sm = ims
    yy, xx = grid(h, w)
    g = np.clip(yy / h, 0, 1)[..., None]
    lin = lambda c: (np.array(c, np.float32) / 255.0) ** 2.2
    fill = lin(fill_a) * (1 - g) + lin(fill_b) * g
    L = Layer(w, h)
    spray = fnoise(h, w, 90, 2, seed + 5)
    over = np.clip(om * 1.25 - 0.1, 0, 1)
    if not tag:
        L.over(lin(shadow), sm * 0.85, rough=0.7)
        L.over(lin(outline), over * (0.85 + 0.15 * spray), rough=0.6)
        L.over(fill, fm * (0.9 + 0.1 * spray), rough=0.55)
        # highlights
        hl = np.clip(fm - np.roll(fm, 6, axis=0), 0, 1) * (rng.random() < 0.8)
        L.over((1, 1, 1), hl * 0.5, rough=0.55)
    else:
        L.over(lin(outline), over * 0.95, rough=0.6)
    # linearise colours (the atlas is sRGB)
    L.a *= sstep(0, 0.04, xx / w) * sstep(0, 0.04, 1 - xx / w) * sstep(0, 0.04, yy / h) * sstep(0, 0.04, 1 - yy / h)
    return L


def poster(w, h, seed, kind):
    rng = random.Random(seed)
    im = Image.new('RGB', (w, h), (235, 230, 215))
    d = ImageDraw.Draw(im)
    if kind == 0:     # fiestas
        im.paste((250, 205, 40), (0, 0, w, h))
        d.rectangle([0, 0, w, 70], fill=(200, 40, 40))
        d.text((12, 12), 'FIESTAS', font=font('narrow', 52), fill=(255, 245, 220))
        d.text((14, 82), 'DEL BARRIO', font=font('narrow', 40), fill=(150, 30, 30))
        d.text((14, 140), '15·16·17', font=font('bold', 44), fill=(40, 40, 40))
        d.text((14, 196), 'AGOSTO', font=font('bold', 34), fill=(40, 40, 40))
        for i in range(5):
            d.rectangle([14, 260 + i * 18, w - 30 - rng.randint(0, 80), 268 + i * 18], fill=(90, 60, 30))
        d.ellipse([w - 90, 230, w - 14, 306], fill=(200, 40, 40))
    elif kind == 1:   # se alquila with tear-off strips
        im.paste((248, 248, 245), (0, 0, w, h))
        d.text((16, 20), 'SE', font=font('bold', 54), fill=(200, 20, 20))
        d.text((16, 78), 'ALQUILA', font=font('narrow', 64), fill=(200, 20, 20))
        d.text((18, 160), 'PISO 3 HAB.', font=font('cond', 28), fill=(30, 30, 30))
        d.text((18, 196), 'SOLEADO', font=font('cond', 28), fill=(30, 30, 30))
        for i in range(8):
            x = 8 + i * (w - 16) / 8
            d.line([(x, h - 92), (x, h)], fill=(150, 150, 150), width=1)
            if rng.random() < 0.35:
                d.rectangle([x + 1, h - 90, x + (w - 16) / 8 - 1, h], fill=(0, 0, 0))   # torn strip (masked below)
            else:
                for k in range(4):
                    d.rectangle([x + 8, h - 84 + k * 20, x + 18, h - 72 + k * 20], fill=(60, 60, 60))
    elif kind == 2:   # concierto
        im.paste((25, 30, 60), (0, 0, w, h))
        d.ellipse([w * 0.15, 40, w * 0.85, 40 + w * 0.7], fill=(230, 120, 40))
        d.text((14, 230), 'LOS PÁJAROS', font=font('narrow', 40), fill=(250, 240, 220))
        d.text((14, 272), 'DEL SUR', font=font('narrow', 40), fill=(250, 240, 220))
        d.text((14, 326), 'SÁBADO · 22:00', font=font('cond', 22), fill=(230, 120, 40))
    else:             # circo
        im.paste((240, 235, 225), (0, 0, w, h))
        for i in range(10):
            d.polygon([(w / 2, 150), (i * w / 9 - 20, 0), ((i + 0.5) * w / 9 - 20, 0)], fill=(210, 30, 40))
        d.text((24, 170), 'CIRCO', font=font('serif', 66), fill=(30, 60, 150))
        d.text((40, 250), 'MAGNO', font=font('serif', 46), fill=(210, 30, 40))
        d.text((40, 320), 'ÚLTIMOS DÍAS', font=font('cond', 22), fill=(40, 40, 40))
    arr = (np.asarray(im).astype(np.float32) / 255.0) ** 2.2
    L = Layer(w, h)
    yy, xx = grid(h, w)
    # paper ageing, torn edges and missing corners
    age = fnoise(h, w, 10, 4, seed + 3)
    arr = arr * (0.82 + 0.18 * age[..., None]) * np.array([1.0, 0.97, 0.9])
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    tear = fnoise(h, w, 30, 3, seed + 4)
    a = sstep(1, 6, edge + (tear - 0.5) * 16)
    corner = rng.choice([0, 1, 2, 3])
    cx, cy = (corner % 2) * w, (corner // 2) * h
    cut = np.hypot(xx - cx, yy - cy) + (tear - 0.5) * 50
    a *= sstep(rng.uniform(60, 120), rng.uniform(130, 160), cut)
    if kind == 1:
        strip = (yy > h - 90) & (np.asarray(im)[..., 0] < 5)
        a = np.where(strip, 0.0, a)
    L.over(arr, a, rough=0.9)
    return L


def drips(w, h, seed):
    rng = random.Random(seed)
    L = Layer(w, h)
    yy, xx = grid(h, w)

    def draw(d, im):
        x = 6
        while x < w - 6:
            wd = rng.uniform(4, 16)
            ln = rng.uniform(0.25, 0.95) * h
            for k in range(int(ln)):
                t = k / ln
                d.line([(x, k), (x + wd * (1 - 0.6 * t), k)], fill=int(255 * (1 - t) ** 1.3))
            x += wd + rng.uniform(2, 20)
    m = mask_from_draw(w, h, draw, blur=2.5)
    top = sstep(0.08, 0.0, yy / h)
    side = sstep(0, 0.08, xx / w) * sstep(0, 0.08, 1 - xx / w)
    L.over((0.11, 0.095, 0.08), np.clip(m * 0.42 + top * 0.35, 0, 1) * side, rough=0.9)
    return L


def damp(S, seed):
    L = Layer(S, S)
    yy, xx = grid(S, S)
    v = 1 - yy / S                                    # 0 at the wall base (image bottom)
    n = fnoise(S, S, 6, 4, seed)
    line = 0.45 + 0.25 * fnoise(1, S, 5, 3, seed + 1)[0][None, :]
    inside = sstep(line + 0.03, line - 0.06, v + (n - 0.5) * 0.08)
    salt = np.exp(-((v - line) / 0.025) ** 2) * (0.5 + 0.5 * fnoise(S, S, 40, 2, seed + 2))
    side = sstep(0, 0.2, xx / S) * sstep(0, 0.2, 1 - xx / S)
    L.over((0.16, 0.14, 0.11), inside * (0.3 + 0.2 * n) * side, rough=0.95)
    L.over((0.85, 0.83, 0.78), salt * 0.45 * side, rough=0.95)
    flakes = (fnoise(S, S, 60, 2, seed + 3) > 0.7) & (v < line) & (v > 0.05)
    L.over((0.55, 0.42, 0.34), flakes.astype(np.float32) * 0.35 * side, rough=0.95)
    return L


# ----------------------------------------------------------------------------------------- atlas
def build():
    S = DC.ATLAS
    rgb = np.zeros((S, S, 3), np.float32)
    al = np.zeros((S, S), np.float32)
    rough = np.full((S, S), 0.9, np.float32)
    metal = np.zeros((S, S), np.float32)
    hgt = np.zeros((S, S), np.float32)
    gen = {
        'paint_a': lambda w, h: paint(w, h, 1, 0.45),
        'paint_b': lambda w, h: paint(w, h, 2, 0.75),
        'zebra': lambda w, h: zebra(w, h, 3),
        'tyre': lambda w, h: tyre(w, h, 4),
        'grime_strip': lambda w, h: grime_strip(w, h, 5),
        'drain': lambda w, h: grate(w, h, 6),
        'gully': lambda w, h: grate(w, h, 7, diag=True),
        'manhole': lambda w, h: manhole(w, 8, text='SANEAMIENTO'),
        'manhole_sq': lambda w, h: manhole(w, 9, square=True, text='AGUA'),
        'cracks_a': lambda w, h: cracks(w, h, 10),
        'cracks_b': lambda w, h: cracks(w, h, 11, sealed=True),
        'puddle': lambda w, h: puddle(w, h, 12),
        'patch': lambda w, h: patch(w, h, 13),
        'oil_a': lambda w, h: oil(w, 14),
        'oil_b': lambda w, h: oil(w, 15),
        'dirt_a': lambda w, h: dirt(w, 16),
        'dirt_b': lambda w, h: dirt(w, 17, (0.16, 0.15, 0.13)),
        'litter': lambda w, h: scatter_items(w, h, 18),
        'leaves': lambda w, h: scatter_items(w, h, 19, n_leaves=160, leaves_only=True),
        'stains': lambda w, h: stains(w, 20),
        'sidewalk_mix': lambda w, h: sidewalk_mix(w, h, 21),
        'graf_0': lambda w, h: graffiti(w, h, 22, 'KRONO', 'bold', (255, 210, 40), (240, 90, 20), (90, 20, 110)),
        'graf_1': lambda w, h: graffiti(w, h, 23, 'ZETA', 'gothic', (230, 235, 240), (130, 140, 160), (15, 15, 20),
                                        shadow=(200, 30, 60)),
        'graf_2': lambda w, h: graffiti(w, h, 24, 'rufo', 'script', (0, 0, 0), (0, 0, 0), (20, 20, 25), tag=True),
        'graf_3': lambda w, h: graffiti(w, h, 25, 'BARRIO', 'narrow', (255, 120, 190), (120, 200, 255), (30, 20, 60)),
        'graf_wide': lambda w, h: graffiti(w, h, 26, 'VIVA EL SOL', 'bold', (255, 230, 60), (250, 80, 30), (25, 25, 25),
                                           shadow=(40, 120, 200), rot=-3),
        'poster_0': lambda w, h: poster(w, h, 27, 0),
        'poster_1': lambda w, h: poster(w, h, 28, 1),
        'poster_2': lambda w, h: poster(w, h, 29, 2),
        'poster_3': lambda w, h: poster(w, h, 30, 3),
        'drips_a': lambda w, h: drips(w, h, 31),
        'drips_b': lambda w, h: drips(w, h, 32),
        'damp': lambda w, h: damp(w, 33),
    }
    for name, (x0, y0, x1, y1) in DC.RECTS.items():
        w, h = x1 - x0, y1 - y0
        L = gen[name](w, h)
        rgb[y0:y1, x0:x1] = L.rgb
        al[y0:y1, x0:x1] = L.a
        rough[y0:y1, x0:x1] = L.rough
        metal[y0:y1, x0:x1] = L.metal
        hgt[y0:y1, x0:x1] = L.hgt
    # colours were authored in sRGB-ish values for printed things; keep as is (albedo atlas is sRGB)
    srgb = np.clip(rgb, 0, 1) ** (1 / 2.2)
    img = Image.fromarray((np.concatenate([srgb, al[..., None]], -1) * 255).astype(np.uint8), 'RGBA')
    from make_textures import bleed
    img = bleed(img, passes=6)
    img.save(os.path.join(GEN, 'decals_albedo.png'))
    gy, gx = np.gradient(hgt * 3.0)
    n = np.stack([-gx, gy, np.ones_like(hgt)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(GEN, 'decals_normal.png'))
    orm = np.stack([np.ones_like(rough), rough, metal], -1)
    Image.fromarray((np.clip(orm, 0, 1) * 255).astype(np.uint8)).save(os.path.join(GEN, 'decals_orm.png'))
    Image.fromarray((np.concatenate([srgb, al[..., None]], -1) * 255).astype(np.uint8), 'RGBA').resize((1024, 1024)).save(
        os.path.join(GEN, 'decals_preview.png'))
