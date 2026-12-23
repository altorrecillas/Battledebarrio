#!/usr/bin/env python3
"""Relieve del horizonte: de EPSG:4258 a rejilla UTM 31N (EPSG:25831) de 25 m, y perfil de montañas visto desde cada mapa.
Uso: python3 -I horizonte_utm.py <raw/horizonte> <lamina.jpg>
Escribe mdt25_utm.npz con el mismo formato que los demás (z, x0, y0, paso)."""
import sys, os, json, math
sys.path.append(os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
D, LAM = sys.argv[1:3]; J = json.load(open(f'{D}/horizonte.json')); im = Image.open(f'{D}/mdt25_ign_epsg4258.tif')
t = im.tag_v2; sx, sy = t[33550][:2]; ti = t[33922]; lon0, lat0 = ti[3] - ti[0] * sx, ti[4] + ti[1] * sy; Z = np.asarray(im).astype(np.float32)
nd = t.get(42113); print('rejilla', Z.shape, 'paso', sx, sy, 'esquina', lat0, lon0, 'sin dato', nd, 'cotas', Z.min(), Z.max())
if nd is not None: Z[Z == float(str(nd).strip('\0 '))] = 0
Z[Z < -50] = 0

def geo(E, N, zona=31):
    a, f = 6378137.0, 1 / 298.257222101; e2 = f * (2 - f); ep = e2 / (1 - e2); k0 = .9996
    mu = N / k0 / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256)); q = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p = mu + (1.5 * q - 27 * q ** 3 / 32) * np.sin(2 * mu) + (21 * q * q / 16 - 55 * q ** 4 / 32) * np.sin(4 * mu) + 151 * q ** 3 / 96 * np.sin(6 * mu)
    s, c, t = np.sin(p), np.cos(p), np.tan(p) ** 2; C = ep * c * c; n = a / np.sqrt(1 - e2 * s * s); r = a * (1 - e2) / (1 - e2 * s * s) ** 1.5; d = (E - 500000) / (n * k0)
    la = p - n * np.tan(p) / r * (d * d / 2 - (5 + 3 * t + 10 * C - 4 * C * C - 9 * ep) * d ** 4 / 24)
    lo = (d - (1 + 2 * t + C) * d ** 3 / 6 + (5 - 2 * C + 28 * t) * d ** 5 / 120) / c
    return np.degrees(la), np.degrees(lo) + zona * 6 - 183

def cota(E, N):
    la, lo = geo(E, N); r = (lat0 - la) / sy - .5; c = (lo - lon0) / sx - .5
    r = np.clip(r, 0, Z.shape[0] - 1.001); c = np.clip(c, 0, Z.shape[1] - 1.001); i, j = r.astype(int), c.astype(int); u, v = r - i, c - j
    return (Z[i, j] * (1 - v) + Z[i, j + 1] * v) * (1 - u) + (Z[i + 1, j] * (1 - v) + Z[i + 1, j + 1] * v) * u

P = 25.0; X0, Y1, X1, Y0 = 305000.0, 4572000.0, 350000.0, 4525000.0
E, N = np.meshgrid(np.arange(X0 + P / 2, X1, P), np.arange(Y1 - P / 2, Y0, -P)); U = cota(E, N).astype(np.float32)
np.savez_compressed(f'{D}/mdt25_utm.tmp.npz', z=U, x0=X0, y0=Y1, paso=P); os.replace(f'{D}/mdt25_utm.tmp.npz', f'{D}/mdt25_utm.npz')
# contraste con el terreno de 50 cm
L = np.load(f'{D}/../icgc/mdt_territorial_50cm_2021.npz'); lz = L['z']; k = 50; h, w = lz.shape[0] // k * k, lz.shape[1] // k * k
with np.errstate(all='ignore'): m = np.nanmean(lz[:h, :w].reshape(h // k, k, w // k, k).transpose(0, 2, 1, 3).reshape(h // k, w // k, -1), -1)
e = float(L['x0']) + (np.arange(w // k) + .5) * 25; n = float(L['y0']) - (np.arange(h // k) + .5) * 25; EE, NN = np.meshgrid(e, n); ok = np.isfinite(m) & (m > 3); df = (cota(EE, NN) - m)[ok]
print(f'contra el terreno de 50 cm: {ok.sum()} celdas, mediana {np.median(df):+.2f} m, p5-p95 {np.percentile(df,5):+.2f}..{np.percentile(df,95):+.2f}')

W, H = 1920, 250; G = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 20) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') else ImageFont.load_default(20)
ho = Image.new('RGB', (W, 3 * (H + 34) + 860), (18, 20, 24)); q = ImageDraw.Draw(ho); az = np.radians(np.arange(W) / W * 360); R = 6371000 / .87
dist = np.concatenate([np.arange(400, 4000, 25), np.arange(4000, 34000, 40)])
for i, (nom, ce, cn, ojo) in enumerate((('Plaça de Tarragona', 326785.6, 4541831.2, 28), ('Les Cales', 327463, 4542290, 20), ('Barri de Jaén', 326013, 4541009, 30))):
    A, B = np.meshgrid(az, dist); x, y = ce + B * np.sin(A), cn + B * np.cos(A); den = (x > X0) & (x < X1) & (y > Y0) & (y < Y1)
    z = np.where(den, cota(x, y), 0); an = np.degrees(np.arctan2(z - ojo - B ** 2 / 2 / R, B)); an[~den] = -9; top = np.maximum.accumulate(an, 0); y0 = i * (H + 34)
    q.rectangle((0, y0 + 34, W, y0 + 34 + H), fill=(150, 190, 225)); yy = lambda g: y0 + 34 + H - 60 - g * 28
    q.rectangle((0, yy(0), W, y0 + 34 + H), fill=(50, 90, 125)); vis = an >= top - 1e-6; esc = 28
    for c in range(W):
        for r in np.nonzero(vis[:, c] & (z[:, c] > 1))[0][::-1]:
            f = min(1, dist[r] / 26000); col = tuple(int(a * (1 - f) + b * f) for a, b in zip((92, 104, 66), (150, 175, 205))); q.line((c, yy(an[r, c]), c, yy(max(-1.5, top[r - 1, c] if r else -1.5))), fill=col)
    mx = top[-1]; c = int(np.argmax(mx)); r = int(np.argmax(an[:, c]))
    q.text((8, y0 + 6), f'{nom}: lo más alto a {mx[c]:.1f}° sobre el horizonte, rumbo {c/W*360:.0f}°, a {dist[r]/1000:.1f} km, {z[r,c]:.0f} m', font=G, fill=(255, 220, 120))
    print(f'{nom}: máximo {mx[c]:.2f}° rumbo {c/W*360:.0f}° a {dist[r]/1000:.1f} km cota {z[r,c]:.0f}')
    for g, s in ((0, 'N'), (90, 'E'), (180, 'S'), (270, 'O')): q.text((g / 360 * W + 4, y0 + 34 + H - 28), s, font=G, fill=(255, 255, 255))
y0 = 3 * (H + 34) + 10; O = Image.new('RGB', (6400, 6400))
for a in (319000, 327000):
    for b in (4534000, 4542000): O.paste(Image.open(f'{D}/orto_2m5_{a}_{b}.jpg'), ((a - 319000) * 2 // 5, (4550000 - b - 8000) * 2 // 5))
ho.paste(O.resize((840, 840), Image.LANCZOS), (0, y0)); gy, gx = np.gradient(U, 25); s = np.clip((-gx * -.6 + gy * -.6 + .7) / np.sqrt(gx ** 2 + gy ** 2 + 1), 0, 1.2) / 1.2; tm = np.clip(U / 900, 0, 1)[..., None]
C = (np.array([95, 125, 80]) * (1 - tm) + np.array([215, 200, 180]) * tm) * (.35 + .75 * s[..., None]); C[U < .5] = (45, 85, 125)
r = Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)); r = r.resize((int(840 * r.width / r.height), 840), Image.LANCZOS); ho.paste(r, (860, y0)); ho.save(LAM, quality=92)
