"""Lightmap encoding shared by the bake (Blender writer) and tools/world/encode_lightmap.py (PIL writer).

8-bit code per channel = (log2 E - LOG_MIN) / LOG_STOPS * 255  (E 2^-12 ... 2^3, 4.2 % per code everywhere)
plus a TPDF dither of +-1 code: random per texel (seeded, reproducible), the same value on R, G and B. An
ordered (Bayer 4x4) dither showed as a regular ~22 cm dot grid on smooth interior walls once auto-exposure
lifted them; random dither reads as fine grain that TRAA and the film grain absorb.
Runtime decode (src/world/materials.js): E = 2^(texel * LOG_STOPS + LOG_MIN), texture sampled linear.
"""
import numpy as np

LOG_MIN = -12.0
LOG_STOPS = 15.0


def encode_codes(E, seed=7):
    """E: (H, W, 3) irradiance (row order is kept) -> (H, W, 3) uint8 codes."""
    h, w = E.shape[:2]
    v = (np.log2(np.maximum(E.astype(np.float32), 2.0 ** LOG_MIN)) - LOG_MIN) / LOG_STOPS
    rng = np.random.default_rng(seed)
    d = rng.random((h, w), dtype=np.float32) + rng.random((h, w), dtype=np.float32) - 1.0   # TPDF in (-1, 1)
    return np.clip(np.rint(np.clip(v, 0.0, 1.0) * 255.0 + d[..., None]), 0, 255).astype(np.uint8)


def decode_codes(c):
    """Inverse (without the dither): uint8 codes -> irradiance."""
    return np.exp2(c.astype(np.float32) / 255.0 * LOG_STOPS + LOG_MIN)
