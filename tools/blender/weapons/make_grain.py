"""Fine-grain tiles shared by every weapon (src/weapons/weaponMaterials.js): what a finish looks like from the eye's
distance, where one atlas texel (0.2-0.5 mm) is already too coarse.

    blender -b --factory-startup -P make_grain.py [-- out.webp]      (only numpy is used: no rendering, no GPU)

One tile is 64 mm wide (512 px, 0.125 mm/px) and wraps around in both directions: every field is filtered in the
frequency domain. The image is a grey sheet of 5 x 3 tiles. Columns: 0 moulded polymer, 1 sprayed ceramic paint, 2 bead-blasted
anodised aluminium, 3 phosphated steel, 4 machined or drawn steel (streaks along u). Rows: relief (the game takes its slopes);
marks (above 0.5 rubbed or scratched, below 0.5 pits and valleys); chip noise with a uniform histogram, which breaks the edge
wear into chips. Everything is generated here from fixed seeds.
"""
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', '..', 'public', 'assets', 'weapons', 'mat', 'grain.webp')
N, MM = 512, 64.0
PX = MM / N                                  # mm per pixel
F = np.fft.fftfreq(N, d=PX)                  # cycles per mm
FU, FV = np.meshgrid(F, F)                   # u = columns, v = rows
FR = np.hypot(FU, FV)


def norm(a):
    a = a - a.mean()
    return a / (a.std() + 1e-12)


def band(seed, wl, width=0.45, stretch=1.0):
    """Gaussian noise with its energy around wavelength wl (mm), octaves of `width`; stretch > 1 elongates it along u."""
    n = np.random.default_rng(seed).normal(size=(N, N))
    fr = np.hypot(FU * stretch, FV)
    with np.errstate(divide='ignore'):
        g = np.exp(-0.5 * (np.log2(np.maximum(fr, 1e-9) * wl) / width) ** 2)
    g[0, 0] = 0
    return norm(np.fft.ifft2(np.fft.fft2(n) * g).real)


def fbm(seed, wl_max, wl_min, gain=0.6):
    a, amp, wl, k = np.zeros((N, N)), 1.0, wl_max, 0
    while wl >= wl_min:
        a += amp * band(seed + k, wl)
        amp *= gain
        wl /= 2
        k += 1
    return norm(a)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def uniform_hist(a):
    r = np.empty(a.size)
    r[np.argsort(a, axis=None)] = (np.arange(a.size) + 0.5) / a.size
    return r.reshape(a.shape)


def scratches(seed, count, length, half_w, spread=np.pi, strength=(0.35, 1.0)):
    """Straight marks (mm) with soft ends, wrapped around the tile. spread: half range of directions around u."""
    rng = np.random.default_rng(seed)
    out = np.zeros((N, N))
    for _ in range(count):
        L = rng.uniform(*length)
        a = rng.uniform(-spread, spread)
        cx, cy = rng.uniform(0, MM, 2)
        k = rng.uniform(*strength)
        w = half_w * rng.uniform(0.7, 1.4)
        n = int(np.ceil((L + 1.0) / PX)) + 2
        # local window, then wrapped
        i0, j0 = int(round(cx / PX)), int(round(cy / PX))
        r = np.arange(-n // 2, n // 2 + 1)
        xx, yy = np.meshgrid(r * PX, r * PX)
        bow = rng.uniform(-0.02, 0.02) / max(L, 1.0)
        al = xx * np.cos(a) + yy * np.sin(a)
        ac = -xx * np.sin(a) + yy * np.cos(a) + bow * al * al
        m = k * np.clip(1 - np.abs(ac) / w, 0, 1) * smooth(L / 2, L / 2 * 0.55, np.abs(al))
        ii, jj = np.ix_((r + j0) % N, (r + i0) % N)
        out[ii, jj] = np.maximum(out[ii, jj], m)
    return out


def polymer():
    # spark-eroded mould: flat-topped irregular grains of 0.6-1 mm between narrow valleys
    a = 0.8 * band(11, 0.95, 0.38) + 0.45 * band(12, 0.55, 0.35)
    top = smooth(-0.75, 0.35, norm(a))
    h = top + 0.10 * band(13, 0.32)
    mark = 0.55 * (top - 0.62) + 0.10 * band(14, 6.0) + 0.75 * scratches(15, 26, (3, 14), 0.10, strength=(0.2, 0.7))
    return h, mark


def paint():
    # sprayed ceramic coating: orange peel plus dry-spray specks
    speck = smooth(1.7, 2.6, band(23, 0.40))
    h = 0.9 * band(21, 1.7, 0.4) + 0.35 * band(22, 0.5) + 1.6 * speck
    mark = 0.22 * band(24, 0.45) + 0.12 * band(25, 5.0) - 0.35 * speck + 0.8 * scratches(26, 34, (2, 16), 0.10)
    return h, mark


def anodised():
    # bead-blasted, then anodised: fine even frosting, a few pits, hairline marks from handling
    pits = smooth(1.9, 2.7, band(33, 0.42))
    h = 0.8 * band(31, 0.42, 0.45) + 0.5 * band(32, 0.85, 0.4) - 1.5 * pits
    hair = np.maximum(0.85 * scratches(34, 70, (2, 20), 0.085, strength=(0.15, 0.8)),
                      0.9 * scratches(35, 9, (10, 34), 0.12, strength=(0.4, 1.0)))
    mark = 0.20 * band(36, 0.40) + 0.10 * band(37, 4.0) - 0.6 * pits + hair
    return h, mark


def phosphate():
    # zinc / manganese phosphate: matte crystals, darker and lighter patches where the oil stays
    h = band(41, 0.40, 0.35) + 0.5 * band(42, 0.75, 0.35)
    mark = 0.30 * band(43, 0.36) + 0.22 * band(44, 3.2, 0.7) + 0.7 * scratches(45, 24, (2, 12), 0.10)
    return h, mark


def machined():
    # tool marks along u: lines of several widths that start and end, plus a few marks across them
    a = 0.8 * band(51, 0.34, 0.4, 30) + 0.6 * band(52, 0.8, 0.5, 26) + 0.45 * band(53, 2.4, 0.5, 14)
    h = norm(a) + 0.12 * band(54, 0.4)
    hair = np.maximum(0.8 * scratches(55, 90, (4, 30), 0.085, spread=0.10, strength=(0.2, 0.9)),
                      0.9 * scratches(56, 16, (2, 14), 0.10, strength=(0.4, 1.0)))
    return h, 0.26 * norm(a) + hair


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    out = os.path.abspath(argv[0] if argv else OUT)
    cols = []
    for i, fn in enumerate((polymer, paint, anodised, phosphate, machined)):
        h, mark = fn()
        # chips: ragged patches from 0.3 to 4 mm; on machined steel they follow the streaks
        chip = fbm(100 + 10 * i, 3.6, 0.28, 0.72) if i != 4 else norm(fbm(140, 3.0, 0.28, 0.7) + 0.7 * band(150, 0.5, 0.5, 12))
        cols.append(np.concatenate([norm(h) / 7 + 0.5, np.clip(mark, -1, 1) * 0.5 + 0.5, uniform_hist(chip)], 0))
    a = (np.clip(np.concatenate(cols, 1), 0, 1) * 255 + 0.5).astype(np.uint8)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    code = ('import sys; from PIL import Image; w, h = int(sys.argv[1]), int(sys.argv[2]); '
            'Image.frombytes("L", (w, h), sys.stdin.buffer.read()).convert("RGB").save(sys.argv[3], quality=84, method=6)')
    subprocess.run(['python3', '-I', '-c', code, str(a.shape[1]), str(a.shape[0]), out], input=a.tobytes(), check=True)
    print('[grain]', out, a.shape, '%.0f KB' % (os.path.getsize(out) / 1024))


if __name__ == '__main__':
    main()
