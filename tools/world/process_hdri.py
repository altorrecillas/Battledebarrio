#!/usr/bin/env python3
"""Prepare the golden-hour sky for runtime IBL/background and for the Cycles bake.

    python3 -P tools/world/process_hdri.py [--map calle_del_sol] [--hdri qwantani_late_afternoon_puresky]
                                           [--az 245] [--el 22]

  --map   id del mapa (nombres de salida)       --hdri  id Poly Haven del cielo (en _cache/hdri/<id>_{1k,2k}.hdr)
  --az    azimut del sol, grados desde el norte en sentido horario   --el  elevación del sol (grados)

Input : tools/world/_cache/hdri/qwantani_late_afternoon_puresky_{1k,2k}.hdr (Poly Haven, CC0)
Output: public/assets/env/hdri/<map>_sky_2k.hdr  (sun disc removed, lower hemisphere = warm ground,
                                                   rotated so the sun sits at SUN_AZIMUTH)
        tools/world/_gen/<map>_sky_bake_1k.hdr   (same, 1k, for the Blender world)
        public/assets/env/hdri/<map>_sky.json     (sun direction / colour / irradiance ratio)

Coordinate convention: game/three.js world, Y up, north = -Z, east = +X.
three.js equirect: u = 0.5 + atan2(z, x) / 2pi, v = 0.5 + asin(y) / pi   (Blender's mapping of the same
file is identical once the glTF Z-up -> Y-up conversion is applied, see docs/assets/WORLD.md).
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hdrio import read_hdr, write_hdr  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
def _arg(k, d):
    return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d


MAP_ID = _arg('--map', 'calle_del_sol')
HDRI_ID = _arg('--hdri', 'qwantani_late_afternoon_puresky')
SRC = os.path.join(HERE, '_cache', 'hdri', HDRI_ID + '_{}.hdr')
OUT_DIR = os.path.join(ROOT, 'public', 'assets', 'env', 'hdri')
GEN = os.path.join(HERE, '_gen')

SUN_AZIMUTH = float(_arg('--az', 245.0))     # degrees clockwise from north (calle_del_sol: sun to the WSW)
SUN_ELEVATION = float(_arg('--el', 22.0))    # degrees (the directional light uses this; the HDRI sun disc is removed)
LUM = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def sun_dir_game(az_deg, el_deg):
    az, el = math.radians(az_deg), math.radians(el_deg)
    # north = -Z, east = +X
    return np.array([math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)])


def solid_angles(h, w):
    # per-pixel solid angle of an equirect image (rows top->bottom)
    v = (np.arange(h) + 0.5) / h
    theta = v * math.pi  # polar angle from +Y
    dw = (2 * math.pi / w) * (math.pi / h) * np.sin(theta)
    return np.repeat(dw[:, None], w, axis=1)


def dirs(h, w):
    v = (np.arange(h) + 0.5) / h
    u = (np.arange(w) + 0.5) / w
    el = (0.5 - v) * math.pi              # +pi/2 at top
    phi = (u - 0.5) * 2 * math.pi         # three.js: u = 0.5 + atan2(z, x)/2pi
    cel = np.cos(el)[:, None]
    x = cel * np.cos(phi)[None, :]
    z = cel * np.sin(phi)[None, :]
    y = np.repeat(np.sin(el)[:, None], w, axis=1)
    return x, y, z


def remove_sun(rgb, thresh):
    h, w, _ = rgb.shape
    lum = rgb @ LUM
    mask = lum > thresh
    if not mask.any():
        return rgb, mask
    ys, xs = np.nonzero(mask)
    cy, cx = int(ys.mean()), int(xs.mean())
    r = int(max(ys.max() - ys.min(), xs.max() - xs.min()) * 2.5 + 8)
    y0, y1 = max(0, cy - r), min(h, cy + r)
    x0, x1 = max(0, cx - r), min(w, cx + r)
    crop = rgb[y0:y1, x0:x1].copy()
    m = mask[y0:y1, x0:x1].copy()
    # dilate the mask a little
    for _ in range(3):
        m2 = m.copy()
        m2[1:] |= m[:-1]; m2[:-1] |= m[1:]; m2[:, 1:] |= m[:, :-1]; m2[:, :-1] |= m[:, 1:]
        m = m2
    known = ~m
    # diffusion inpainting, initialised with the mean of the mask border
    border = m & ~np.roll(m, 1, 0) | m & ~np.roll(m, -1, 0) | m & ~np.roll(m, 1, 1) | m & ~np.roll(m, -1, 1)
    ring = (~m) & (np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1))
    crop[m] = crop[ring].mean(0)
    for _ in range(600):
        p = np.pad(crop, ((1, 1), (1, 1), (0, 0)), mode='edge')
        avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) * 0.25
        crop = np.where(known[..., None], crop, avg)
    out = rgb.copy()
    out[y0:y1, x0:x1] = crop
    full = np.zeros_like(mask)
    full[y0:y1, x0:x1] = m
    return out, full


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(GEN, exist_ok=True)
    info = {}
    for res in ('2k', '1k'):
        rgb = read_hdr(SRC.format(res)).astype(np.float32)
        h, w, _ = rgb.shape
        dw = solid_angles(h, w)
        lum = rgb @ LUM
        # --- the sun
        sun_thresh = 60.0
        sun_mask = lum > sun_thresh
        ys, xs = np.nonzero(sun_mask)
        wts = lum[sun_mask] * dw[sun_mask]
        cy = float((ys * wts).sum() / wts.sum())
        cx = float((xs * wts).sum() / wts.sum())
        sun_el = 90.0 - (cy + 0.5) / h * 180.0
        sun_u = (cx + 0.5) / w
        e_sun_rgb = (rgb[sun_mask] * dw[sun_mask][:, None]).sum(0)  # irradiance at normal incidence
        clean, removed = remove_sun(rgb, 8.0)
        # --- rotate so that the sun is at SUN_AZIMUTH (column shift)
        target = sun_dir_game(SUN_AZIMUTH, sun_el)
        target_u = 0.5 + math.atan2(target[2], target[0]) / (2 * math.pi)
        shift = int(round((target_u - sun_u) * w)) % w
        clean = np.roll(clean, shift, axis=1)
        # --- lower hemisphere: warm, darker "city ground" fading from the horizon haze
        x, y, z = dirs(h, w)
        hor_row = int(h * 0.5) - 2
        horizon = clean[hor_row - 6:hor_row].mean(axis=(0, 1))
        sky_up = (y > 0)
        # sky irradiance on a horizontal surface (no sun)
        e_sky = (clean * (np.clip(y, 0, 1) * dw)[..., None])[sky_up].sum(0)
        sun_el_r = math.radians(SUN_ELEVATION)
        e_ground = e_sky + e_sun_rgb * math.sin(sun_el_r)
        ground_albedo = np.array([0.20, 0.17, 0.14])
        ground_rad = ground_albedo * e_ground / math.pi
        t = np.clip(-y / 0.12, 0, 1)[..., None]  # 0 at horizon -> 1 at ~7deg below
        low = horizon * (1 - t) + ground_rad * t
        clean = np.where((y < 0)[..., None], low, clean).astype(np.float32)
        if res == '2k':
            write_hdr(os.path.join(OUT_DIR, f'{MAP_ID}_sky_2k.hdr'), clean)
            sun_rgb = e_sun_rgb / max(e_sun_rgb.max(), 1e-6)
            info = {
                'source': f'Poly Haven {HDRI_ID} (CC0)',
                'sunAzimuthDeg': SUN_AZIMUTH, 'sunElevationDeg': SUN_ELEVATION,
                'hdriSunElevationDeg': round(sun_el, 2),
                'sunDirection': [round(float(v), 5) for v in sun_dir_game(SUN_AZIMUTH, SUN_ELEVATION)],
                'sunColorHdri': [round(float(v), 4) for v in sun_rgb],
                'sunIrradiance': [round(float(v), 3) for v in e_sun_rgb],
                'skyIrradianceHorizontal': [round(float(v), 4) for v in e_sky],
                'sunToSkyRatio': round(float((e_sun_rgb @ LUM) * math.sin(sun_el_r) / (e_sky @ LUM)), 3),
                'columnShift': shift,
                'horizon': [round(float(v), 4) for v in horizon],
                'zenith': [round(float(v), 4) for v in clean[2].mean(0)],
            }
            with open(os.path.join(OUT_DIR, f'{MAP_ID}_sky.json'), 'w') as f:
                json.dump(info, f, indent=1)
            print(json.dumps(info, indent=1))
        else:
            write_hdr(os.path.join(GEN, f'{MAP_ID}_sky_bake_1k.hdr'), clean)
    print('done')


if __name__ == '__main__':
    main()
