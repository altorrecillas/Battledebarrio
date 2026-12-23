"""Procedural textures for calle_del_sol (all original, generated here):

  _gen/foliage_albedo.png   1024 RGBA  4x4 cells of 256: row0 pot plants, row1 bushes, rows 2-3 tree clusters
  _gen/fabric_albedo.png    1024 RGB   8 awning colourways (rows of 128 px), last row = plain canvas
  _gen/louver_*.png         512        roller-blind / shutter slats (albedo, normal, orm)
  _gen/signs_albedo.png     2048 RGB   shop fascias, blade signs, street plaques, numbers (layout: signs.py)

Run: python3 -P tools/world/make_textures.py && python3 -P tools/world/process_textures.py
UV convention: v up from the image bottom (Blender/glTF with flipY=false textures).
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import signs as SG  # noqa: E402

GEN = os.path.join(HERE, '_gen')
FONTS = {
    'script': '/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf',
    'bold': '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    'narrow': '/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf',
    'serif': '/usr/share/fonts/opentype/urw-base35/P052-Bold.otf',
    'gothic': '/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf',
    'sans': '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    'cond': '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
}


def font(key, size):
    return ImageFont.truetype(FONTS[key], size)


def bleed(img, passes=12):
    """Spread RGB into transparent pixels (avoids dark fringes with mipmapped alpha cards)."""
    a = np.asarray(img).astype(np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3:4]
    w = (al > 0.02).astype(np.float32)
    acc = rgb * w
    for _ in range(passes):
        acc_b = np.asarray(Image.fromarray((np.clip(acc, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(2))).astype(np.float32) / 255
        w_b = np.asarray(Image.fromarray((w[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(2))).astype(np.float32)[..., None] / 255
        fill = acc_b / np.maximum(w_b, 1e-4)
        newm = (w_b > 0.01) & (w < 0.5)
        acc = np.where(newm, fill * 1.0, acc)
        w = np.maximum(w, (w_b > 0.01).astype(np.float32))
    out = np.concatenate([np.where(al > 0.02, rgb, acc), al], -1)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGBA')


# ----------------------------------------------------------------------------- foliage
def leaf_poly(cx, cy, L, Wd, ang):
    pts = []
    for i in range(12):
        t = i / 11
        x = (t - 0.5) * L
        y = math.sin(t * math.pi) * Wd / 2
        pts.append((x, y))
    for i in range(10, 0, -1):
        t = i / 11
        x = (t - 0.5) * L
        y = -math.sin(t * math.pi) * Wd / 2
        pts.append((x, y))
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + x * c - y * s, cy + x * s + y * c) for (x, y) in pts]


def blob_mask(S, rng, n=14, rx=0.42, ry=0.42, cy=0.5, bottom_flat=False):
    m = Image.new('L', (S, S), 0)
    d = ImageDraw.Draw(m)
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.0, 0.75)
        x = S * (0.5 + math.cos(a) * r * rx * 0.8)
        y = S * (cy + math.sin(a) * r * ry * 0.8)
        rr = S * rng.uniform(0.13, 0.24)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=255)
    if bottom_flat:
        d.rectangle([0, S * 0.92, S, S], fill=0)
    return np.asarray(m) > 0


def draw_cluster(S, rng, palette, leaf_len, leaf_w, density, fruit=None, flowers=None, mask=None, light=(-0.6, -0.8)):
    """Supersampled leaf cluster in a SxS RGBA canvas."""
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if mask is None:
        mask = blob_mask(S, rng)
    ys, xs = np.nonzero(mask)
    n = int(len(xs) * density / (leaf_len * leaf_w))
    idx = rng.sample(range(len(xs)), min(n, len(xs)))
    # sort back-to-front by a pseudo depth: draw darker (inner) leaves first
    items = []
    for i in idx:
        x, y = xs[i], ys[i]
        # distance from the cluster centre -> outer leaves lighter
        dx, dy = (x - S / 2) / S, (y - S / 2) / S
        rim = min(1.0, math.hypot(dx, dy) * 2.4)
        lit = 0.5 + 0.5 * (-(dx * light[0] + dy * light[1]) * 2.0)
        depth = rim * 0.6 + rng.random() * 0.4
        items.append((depth, x, y, lit))
    items.sort()
    for depth, x, y, lit in items:
        base = palette[rng.randrange(len(palette))]
        k = 0.55 + 0.45 * depth + 0.25 * (lit - 0.5)
        k *= rng.uniform(0.85, 1.12)
        col = tuple(int(max(0, min(255, c * k))) for c in base)
        L = leaf_len * rng.uniform(0.75, 1.25)
        Wd = leaf_w * rng.uniform(0.8, 1.2)
        poly = leaf_poly(x, y, L, Wd, rng.uniform(0, math.pi))
        d.polygon(poly, fill=col + (255,))
        # midrib highlight
        if L > 14:
            c2 = tuple(min(255, int(c * 1.25)) for c in col)
            a = math.atan2(poly[11][1] - poly[0][1], poly[11][0] - poly[0][0])
            d.line([poly[0], poly[11]], fill=c2 + (255,), width=1)
    if fruit:
        for _ in range(fruit['n']):
            i = rng.randrange(len(xs))
            x, y = xs[i], ys[i]
            r = fruit['r'] * rng.uniform(0.85, 1.15)
            c = fruit['color']
            d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(v * 0.7) for v in c) + (255,))
            d.ellipse([x - r * 0.85, y - r * 0.95, x + r * 0.75, y + r * 0.7], fill=c + (255,))
            d.ellipse([x - r * 0.5, y - r * 0.6, x - r * 0.05, y - r * 0.2], fill=tuple(min(255, int(v * 1.2) + 30) for v in c) + (255,))
    if flowers:
        for _ in range(flowers['n']):
            i = rng.randrange(len(xs))
            x, y = xs[i], ys[i]
            if y > S * flowers.get('ymax', 1.0):
                continue
            for _k in range(flowers.get('petals', 7)):
                r = flowers['r'] * rng.uniform(0.6, 1.0)
                ox, oy = rng.uniform(-1, 1) * flowers['r'] * 1.6, rng.uniform(-1, 1) * flowers['r'] * 1.3
                c = flowers['colors'][rng.randrange(len(flowers['colors']))]
                k = rng.uniform(0.8, 1.15)
                d.ellipse([x + ox - r, y + oy - r, x + ox + r, y + oy + r], fill=tuple(min(255, int(v * k)) for v in c) + (255,))
    return img


def pot_plant(S, rng, kind):
    """Plant growing from the bottom-centre of the cell."""
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    mask = blob_mask(S, rng, n=12, rx=0.5, ry=0.36, cy=0.52, bottom_flat=True)
    if kind == 'geranium':
        pal = [(48, 92, 34), (62, 110, 40), (38, 76, 28), (70, 118, 46)]
        img = draw_cluster(S, rng, pal, S * 0.07, S * 0.06, 1.6, mask=mask,
                           flowers=dict(n=16, r=S * 0.016, colors=[(200, 20, 30), (225, 35, 40), (170, 10, 25)], ymax=0.65, petals=9))
    elif kind == 'ivy':
        pal = [(40, 85, 35), (55, 100, 45), (30, 70, 30), (70, 115, 50)]
        img = draw_cluster(S, rng, pal, S * 0.06, S * 0.035, 1.8, mask=blob_mask(S, rng, n=16, rx=0.55, ry=0.45, cy=0.55, bottom_flat=True))
    elif kind == 'gitanilla':
        pal = [(50, 95, 38), (40, 82, 30), (66, 112, 44)]
        img = draw_cluster(S, rng, pal, S * 0.05, S * 0.045, 1.5, mask=blob_mask(S, rng, n=16, rx=0.55, ry=0.45, cy=0.6),
                           flowers=dict(n=26, r=S * 0.014, colors=[(220, 60, 150), (235, 90, 170), (190, 40, 120)], petals=5))
    else:  # white/pink geranium
        pal = [(48, 92, 34), (62, 110, 40), (38, 76, 28)]
        img = draw_cluster(S, rng, pal, S * 0.07, S * 0.06, 1.6, mask=mask,
                           flowers=dict(n=16, r=S * 0.016, colors=[(250, 235, 240), (245, 170, 190), (255, 250, 250)], ymax=0.65, petals=9))
    return img


def make_foliage():
    C = 256
    SS = 2                       # supersampling
    S = C * SS
    atlas = Image.new('RGBA', (4 * C, 4 * C), (0, 0, 0, 0))
    rng = random.Random(7)
    cells = {}
    # row 0 (image bottom row): pot plants
    for c, kind in enumerate(['geranium', 'ivy', 'gitanilla', 'geranium_w']):
        cells[(c, 0)] = pot_plant(S, rng, kind)
    # row 1: bushes
    bush = [
        dict(pal=[(46, 78, 32), (58, 92, 38), (36, 64, 26)], L=0.045, W=0.03, flowers=None),
        dict(pal=[(70, 110, 50), (85, 125, 60), (58, 96, 42)], L=0.06, W=0.035, flowers=None),
        dict(pal=[(52, 90, 40), (64, 104, 48), (44, 78, 34)], L=0.09, W=0.025,
             flowers=dict(n=30, r=0.014, colors=[(230, 110, 150), (240, 140, 175), (210, 80, 130)], petals=6)),
        dict(pal=[(80, 100, 70), (95, 115, 85), (66, 86, 58)], L=0.05, W=0.012,
             flowers=dict(n=40, r=0.008, colors=[(130, 110, 190), (150, 130, 210)], petals=4)),
    ]
    for c, b in enumerate(bush):
        fl = None
        if b['flowers']:
            fl = dict(b['flowers'])
            fl['r'] = fl['r'] * S
        cells[(c, 1)] = draw_cluster(S, rng, b['pal'], S * b['L'], S * b['W'], 1.7,
                                     mask=blob_mask(S, rng, n=18, rx=0.5, ry=0.5), flowers=fl)
    # rows 2-3: tree clusters: cols 0-1 orange tree (with oranges), cols 2-3 olive/generic
    orange_pal = [(28, 62, 22), (36, 74, 26), (22, 52, 18), (46, 86, 32), (30, 66, 24)]
    olive_pal = [(78, 96, 66), (92, 110, 78), (64, 80, 56), (104, 120, 88)]
    for r in (2, 3):
        for c in (0, 1):
            cells[(c, r)] = draw_cluster(S, rng, orange_pal, S * 0.085, S * 0.042, 2.2,
                                         mask=blob_mask(S, rng, n=20, rx=0.5, ry=0.5),
                                         fruit=dict(n=rng.randint(3, 6), r=S * 0.028, color=(236, 128, 22)))
        for c in (2, 3):
            cells[(c, r)] = draw_cluster(S, rng, olive_pal, S * 0.075, S * 0.018, 2.0, mask=blob_mask(S, rng, n=20, rx=0.5, ry=0.5))
    for (c, r), im in cells.items():
        im = im.resize((C, C), Image.LANCZOS)
        # cell (c, r): r counts from the bottom of the image
        atlas.paste(im, (c * C, (3 - r) * C), im)
    atlas = bleed(atlas)
    atlas.save(os.path.join(GEN, 'foliage_albedo.png'))
    # ORM: AO from luminance (darker = deeper), roughness 0.62
    a = np.asarray(atlas).astype(np.float32) / 255
    lum = a[..., :3].mean(-1)
    ao = np.clip(0.55 + lum * 1.6, 0, 1)
    orm = np.stack([ao, np.full_like(ao, 0.62), np.zeros_like(ao)], -1)
    Image.fromarray((orm * 255).astype(np.uint8)).save(os.path.join(GEN, 'foliage_orm.png'))


# ----------------------------------------------------------------------------- fabric (awnings)
AWNINGS = [
    ((34, 110, 62), (236, 233, 220)),
    ((172, 32, 36), (238, 234, 222)),
    ((32, 72, 142), (236, 233, 222)),
    ((214, 122, 34), (240, 226, 192)),
    ((112, 72, 42), (222, 202, 162)),
    ((40, 96, 56), None),
    ((112, 26, 36), (238, 226, 196)),
    ((235, 232, 224), None),      # plain canvas (laundry, screens, tinted by vertex colour)
]


def make_fabric():
    S = 1024
    rows = len(AWNINGS)
    H = S // rows
    rng = np.random.default_rng(3)
    img = np.zeros((S, S, 3), np.float32)
    x = np.arange(S)
    weave = (rng.random((S, S)) * 0.06 - 0.03) + 0.025 * np.sin(np.arange(S)[None, :] * 2.1) * np.sin(np.arange(S)[:, None] * 2.3)
    for r, (c1, c2) in enumerate(AWNINGS):
        y0 = (rows - 1 - r) * H
        if c2 is None:
            band = np.tile(np.array(c1, np.float32)[None, :], (S, 1))
        else:
            stripe = ((x // 128) % 2 == 0)
            band = np.where(stripe[:, None], np.array(c1, np.float32)[None, :], np.array(c2, np.float32)[None, :])
            if r == 6:   # thin pinstripes variant
                thin = ((x % 128) > 118)
                band = np.where(thin[:, None], np.array(c1, np.float32)[None, :], np.array(c2, np.float32)[None, :])
        block = np.tile(band[None, :, :], (H, 1, 1)) / 255.0
        # sun fading towards the front edge (row bottom) + dirt streaks
        yy = np.linspace(0, 1, H)[:, None, None]            # 0 top of row (valance), 1 bottom (front edge)
        fade = 1.0 + 0.12 * yy
        block = 1 - (1 - block) / fade
        streak = (rng.random(S) < 0.08).astype(np.float32) * rng.random(S)
        streak = np.convolve(streak, np.ones(9) / 9, mode='same')
        block *= (1 - 0.12 * streak[None, :, None] * yy)
        # valance hem (top 15 px of the row): darker seam line
        block[13:15] *= 0.7
        block[0:2] *= 0.8
        img[y0:y0 + H] = block
    img = img * (1 + weave[..., None])
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(os.path.join(GEN, 'fabric_albedo.png'))


# ----------------------------------------------------------------------------- louvers
def make_louver():
    S = 512
    period = 32
    y = np.arange(S) % period
    t = y / period
    # slat profile: convex slat, dark gap at the bottom
    h = np.sin(np.clip(t / 0.88, 0, 1) * math.pi)
    gap = (t > 0.88)
    alb = 0.78 + 0.18 * (1 - t) - 0.1 * gap
    rng = np.random.default_rng(5)
    noise = rng.random((S, S)) * 0.05
    a = np.clip(alb[:, None] + noise - 0.025, 0, 1)
    dirt = np.linspace(0.92, 1.0, S)[:, None]
    a = a * dirt
    Image.fromarray((np.stack([a, a, a], -1) * 255).astype(np.uint8)).save(os.path.join(GEN, 'louver_albedo.png'))
    dh = np.gradient(h)
    ny = -dh * 2.2
    nz = np.ones_like(ny)
    ln = np.sqrt(ny * ny + nz * nz)
    nrm = np.stack([np.full((S, S), 0.5), np.tile(((ny / ln) * 0.5 + 0.5)[:, None], (1, S)), np.tile((nz / ln)[:, None], (1, S))], -1)
    # OpenGL normal map: +Y up in the image (v up); our rows go top->bottom, so flip the sign
    nrm[..., 1] = 1 - nrm[..., 1]
    Image.fromarray((np.clip(nrm, 0, 1) * 255).astype(np.uint8)).save(os.path.join(GEN, 'louver_normal.png'))
    ao = np.tile(np.where(gap, 0.35, 0.85 + 0.15 * h)[:, None], (1, S))
    orm = np.stack([ao, np.full((S, S), 0.55), np.zeros((S, S))], -1)
    Image.fromarray((orm * 255).astype(np.uint8)).save(os.path.join(GEN, 'louver_orm.png'))


# ----------------------------------------------------------------------------- signs
def fit_font(key, text, max_w, max_h):
    size = int(max_h)
    while size > 8:
        f = font(key, size)
        b = f.getbbox(text)
        if b[2] - b[0] <= max_w and b[3] - b[1] <= max_h:
            return f
        size -= 2
    return font(key, 8)


def draw_text_center(d, box, text, f, fill, shadow=None):
    x0, y0, x1, y1 = box
    b = d.textbbox((0, 0), text, font=f)
    w, h = b[2] - b[0], b[3] - b[1]
    x = (x0 + x1 - w) / 2 - b[0]
    y = (y0 + y1 - h) / 2 - b[1]
    if shadow:
        d.text((x + 3, y + 3), text, font=f, fill=shadow)
    d.text((x, y), text, font=f, fill=fill)


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def make_signs():
    S = SG.ATLAS
    img = Image.new('RGB', (S, S), (60, 60, 60))
    d = ImageDraw.Draw(img)
    rng = random.Random(11)
    for i, (title, sub, st) in enumerate(SG.FASCIA):
        x0, y0, x1, y1 = SG.fascia_rect(i)
        bg, fg, fr = hexc(st['bg']), hexc(st['fg']), hexc(st['frame'])
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=fr)
        d.rectangle([x0 + 8, y0 + 8, x1 - 9, y1 - 9], fill=bg)
        d.rectangle([x0 + 14, y0 + 14, x1 - 15, y1 - 15], outline=fr, width=2)
        f = fit_font(st['font'], title, (x1 - x0) - 90, 84 if sub else 110)
        draw_text_center(d, (x0 + 20, y0 + 18, x1 - 20, y0 + (112 if sub else y1 - y0 - 18)), title, f, fg,
                         shadow=tuple(max(0, c - 40) for c in bg))
        if sub:
            fs = fit_font('cond', sub, (x1 - x0) - 160, 26)
            draw_text_center(d, (x0 + 20, y0 + 112, x1 - 20, y1 - 18), sub, fs, fg)
        # weathering: subtle vertical grime + sun fade
        reg = img.crop((x0, y0, x1, y1))
        a = np.asarray(reg).astype(np.float32)
        g = np.linspace(1.0, 0.86, y1 - y0)[:, None, None]
        n = np.random.default_rng(i).random((y1 - y0, x1 - x0, 1)) * 14 - 7
        a = np.clip(a * g + n, 0, 255)
        img.paste(Image.fromarray(a.astype(np.uint8)), (x0, y0))
    d = ImageDraw.Draw(img)
    # blade signs
    for i, (kind, text) in enumerate(SG.BLADE):
        x0, y0, x1, y1 = SG.blade_rect(i)
        if kind == 'cross':
            d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(20, 20, 20))
            g = (40, 200, 90)
            cx, cy, a = (x0 + x1) // 2, (y0 + y1) // 2, 70
            d.rectangle([cx - a / 3, cy - a, cx + a / 3, cy + a], fill=g)
            d.rectangle([cx - a, cy - a / 3, cx + a, cy + a / 3], fill=g)
        elif kind == 'tabaco':
            d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(150, 30, 25))
            d.rectangle([x0 + 10, y0 + 10, x1 - 11, y1 - 11], outline=(240, 200, 60), width=6)
            draw_text_center(d, (x0 + 20, y0 + 20, x1 - 20, y1 - 20), 'T', font('serif', 170), (240, 200, 60))
        else:
            bg = [(30, 60, 110), (120, 25, 25), (90, 55, 20), (20, 20, 20), (25, 90, 60), (160, 20, 20), (240, 200, 40), (60, 35, 20)][i]
            fg = (255, 255, 255) if i != 6 else (180, 20, 20)
            d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=bg)
            d.rectangle([x0 + 8, y0 + 8, x1 - 9, y1 - 9], outline=fg, width=4)
            draw_text_center(d, (x0 + 18, y0 + 18, x1 - 18, y1 - 18), text, fit_font('bold', text, 200, 120), fg)
    # street plaques: glazed ceramic tiles, blue border + blue text, little flower corners
    for i, text in enumerate(SG.PLAQUES):
        x0, y0, x1, y1 = SG.plaque_rect(i)
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(238, 234, 222))
        d.rectangle([x0 + 6, y0 + 6, x1 - 7, y1 - 7], outline=(30, 60, 140), width=5)
        d.rectangle([x0 + 14, y0 + 14, x1 - 15, y1 - 15], outline=(200, 150, 40), width=2)
        for (cx, cy) in ((x0 + 14, y0 + 14), (x1 - 15, y0 + 14), (x0 + 14, y1 - 15), (x1 - 15, y1 - 15)):
            d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(30, 60, 140))
        lines = text.split(' ', 1) if len(text) > 14 else [text]
        if len(lines) == 2:
            draw_text_center(d, (x0 + 22, y0 + 22, x1 - 22, y0 + 64), lines[0], fit_font('serif', lines[0], 200, 34), (25, 50, 125))
            draw_text_center(d, (x0 + 22, y0 + 62, x1 - 22, y1 - 22), lines[1], fit_font('serif', lines[1], 200, 34), (25, 50, 125))
        else:
            draw_text_center(d, (x0 + 22, y0 + 22, x1 - 22, y1 - 22), text, fit_font('serif', text, 200, 50), (25, 50, 125))
        # tile grid lines (4 tiles)
        d.line([((x0 + x1) // 2, y0 + 2), ((x0 + x1) // 2, y1 - 2)], fill=(205, 200, 190), width=2)
    # misc
    for i, key in enumerate(SG.MISC):
        x0, y0, x1, y1 = SG.misc_rect(i)
        if key == 'metro':
            d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(240, 240, 240))
            d.polygon([((x0 + x1) / 2, y0 + 3), (x1 - 3, (y0 + y1) / 2), ((x0 + x1) / 2, y1 - 3), (x0 + 3, (y0 + y1) / 2)], fill=(200, 20, 30))
            draw_text_center(d, (x0 + 10, y0 + 10, x1 - 10, y1 - 10), 'M', font('bold', 34), (255, 255, 255))
        elif key == 'parking':
            d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(20, 70, 160))
            draw_text_center(d, (x0 + 6, y0 + 6, x1 - 6, y1 - 6), 'P', font('bold', 50), (255, 255, 255))
        else:
            n = key[3:]
            d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(236, 232, 220))
            d.rectangle([x0 + 3, y0 + 3, x1 - 4, y1 - 4], outline=(30, 60, 140), width=3)
            draw_text_center(d, (x0 + 8, y0 + 8, x1 - 8, y1 - 8), n, fit_font('serif', n, 44, 40), (25, 50, 125))
    img.save(os.path.join(GEN, 'signs_albedo.png'))


def make_scrim():
    import make_scrim
    make_scrim.build()


def make_decals():
    import make_decals
    make_decals.build()


def make_netting():
    import make_netting
    make_netting.build()


def make_ads():
    import make_ads
    make_ads.build()


if __name__ == '__main__':
    os.makedirs(GEN, exist_ok=True)
    which = sys.argv[1:] or ['foliage', 'fabric', 'louver', 'signs']
    for w in which:
        globals()['make_' + w]()
        print('made', w)
