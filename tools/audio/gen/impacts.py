"""Bullet impacts per surface, flesh hit (dull thud, no gore), whizz / crack-by, ricochets."""
from __future__ import annotations

import numpy as np
from scipy.signal import fftconvolve

from lib import foley as F
from lib.dsp import (SR, bp, env_exp, eq, fit, hp, lp, modal_ir, moving_source, n_wave, ns, place, sat, svf,
                     white)
from lib.registry import sound


def _u(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def burst(rng, dur, lo, hi, tau, attack=0.0002):
    n = ns(dur)
    return _u(bp(white(n, rng), lo, hi, 2) * env_exp(n, tau, attack))


def tick(rng, bright=1.0):
    """Bullet strike transient: sharp click + 'zip'."""
    n = ns(0.012)
    y = np.zeros(n)
    y[0] = 1.0
    y[1] = -0.6
    y = hp(y, 900, 2)
    z = hp(white(n, rng), 2500, 2) * env_exp(n, 0.0018 * bright, 0.0001)
    return _u(_u(y) + 0.8 * _u(z))


def debris(rng, dur, rate0, lo, hi, tau_rate, tau_amp, grain_ms=(0.2, 1.2)):
    g = F.grains(rng, dur, lambda t: rate0 * np.exp(-t / tau_rate), lo, hi, grain_ms, decay_curve=lambda t: np.exp(-t / tau_amp))
    return _u(g)


def impact(rng, s):
    j = rng.uniform
    y = np.zeros(ns(1.0))
    if s == "concrete":
        place(y, tick(rng), 0, 1.0)
        place(y, burst(rng, 0.03, 1200, 9000, j(0.003, 0.005)), 0, 0.8)
        place(y, burst(rng, 0.05, 300, 1500, j(0.007, 0.01)), 0, 0.55)  # chunk
        place(y, debris(rng, j(0.3, 0.45), 2800, 1500, 9000, 0.08, 0.12), int(0.004 * SR), 0.5)
        place(y, _u(F.pings(rng, 0.12, 60, 2000, 6000, (0.008, 0.025))), int(0.003 * SR), 0.25)
    elif s == "brick":
        place(y, tick(rng, 1.3), 0, 0.8)
        place(y, burst(rng, 0.04, 600, 2600, j(0.008, 0.012)), 0, 0.9)  # thock
        place(y, burst(rng, 0.03, 1500, 7000, 0.004), 0, 0.5)
        place(y, debris(rng, j(0.3, 0.4), 2200, 900, 6000, 0.09, 0.12), int(0.004 * SR), 0.5)
        place(y, burst(rng, 0.25, 150, 2200, 0.06, 0.004), int(0.004 * SR), 0.25)  # dust puff
    elif s == "plaster":
        place(y, tick(rng, 1.5), 0, 0.5)
        place(y, burst(rng, 0.15, 200, 3500, j(0.02, 0.03), 0.001), 0, 0.9)  # pff
        place(y, debris(rng, 0.3, 900, 700, 5000, 0.1, 0.1, (0.4, 2.0)), int(0.01 * SR), 0.45)
    elif s == "tile":
        place(y, tick(rng, 0.8), 0, 1.0)
        place(y, burst(rng, 0.02, 2000, 11000, 0.003), 0, 0.7)
        place(y, _u(F.pings(rng, 0.25, lambda t: 500 * np.exp(-t / 0.06), 2000, 9000, (0.008, 0.04))), 0, 0.7)
        place(y, debris(rng, 0.25, 1500, 1500, 8000, 0.07, 0.08), int(0.004 * SR), 0.35)
    elif s == "metal":
        thin = rng.random() < 0.5
        place(y, tick(rng, 0.7), 0, 0.7)
        if thin:  # car body, sign, shutter: dense inharmonic 'tonk-clank'
            m = F.metal(rng, j(380, 650), 14, "random", j(0.1, 0.2), tilt=0.15, ms=0.15, bright=0.9, jitter=0.0)
            m2 = F.metal(rng, j(1800, 2600), 8, "random", j(0.05, 0.09), tilt=0.2, ms=0.1, bright=1.0)
            place(y, m, 0, 1.0)
            place(y, m2, 0, 0.5)
        else:  # pipe, pole, container corner: 'tang' with beating partials
            m = F.metal(rng, j(1100, 1900), 10, "tube", j(0.18, 0.32), tilt=0.3, ms=0.1, bright=1.0, jitter=0.08)
            m2 = F.metal(rng, j(2500, 3800), 8, "random", j(0.06, 0.12), tilt=0.2, ms=0.1, bright=1.0)
            place(y, m, 0, 1.0)
            place(y, m2, 0, 0.45)
        place(y, burst(rng, 0.02, 3000, 12000, 0.002), 0, 0.5)
    elif s == "wood":
        place(y, tick(rng, 1.2), 0, 0.6)
        freqs = np.sort(rng.uniform(180, 1600, 8))
        ir = modal_ir(ns(0.2), freqs, rng.uniform(0.02, 0.07, 8), rng.uniform(0.3, 1.0, 8), rng=rng)
        place(y, _u(fftconvolve(burst(rng, 0.004, 300, 5000, 0.0007), ir)[:ns(0.2)]), 0, 1.0)  # thock
        place(y, debris(rng, 0.12, 1800, 2000, 9000, 0.03, 0.04, (0.1, 0.5)), int(0.002 * SR), 0.45)  # splinters
    elif s == "glass":
        place(y, tick(rng, 0.6), 0, 0.8)
        place(y, burst(rng, 0.08, 2000, 12000, j(0.012, 0.02)), 0, 0.8)  # crash
        sh = F.pings(rng, j(0.5, 0.7), lambda t: 900 * np.exp(-t / 0.07) + 25, 2800, 13000, (0.005, 0.05))
        place(y, _u(sh), 0, 0.9)
        place(y, debris(rng, 0.4, 1500, 3000, 12000, 0.1, 0.15, (0.1, 0.4)), 0, 0.3)
    elif s == "dirt":
        place(y, F.thud(rng, j(80, 110), 0.02, 700), 0, 0.7)
        place(y, burst(rng, 0.12, 200, 2500, j(0.015, 0.025), 0.001), 0, 0.8)  # pfft
        place(y, debris(rng, j(0.3, 0.4), 1800, 600, 5000, 0.07, 0.1, (0.3, 1.5)), int(0.005 * SR), 0.6)
    elif s == "grass":
        place(y, F.thud(rng, j(80, 110), 0.018, 600), 0, 0.6)
        place(y, burst(rng, 0.12, 300, 3000, 0.02, 0.001), 0, 0.6)
        n = ns(0.15)
        t = np.arange(n) / SR
        place(y, _u(hp(white(n, rng), 2500, 2) * np.exp(-t / 0.04)), 0, 0.4)
        place(y, debris(rng, 0.25, 1000, 800, 5000, 0.06, 0.08), int(0.005 * SR), 0.4)
    elif s == "water":
        place(y, tick(rng, 2.0), 0, 0.3)
        place(y, burst(rng, 0.15, 400, 6000, j(0.02, 0.035), 0.001), 0, 0.9)
        for _ in range(int(j(6, 12))):
            place(y, F.bubble(rng, j(600, 2200), j(0.01, 0.05), j(1.3, 2.5)), int(j(0.003, 0.08) * SR), j(0.15, 0.5))
        place(y, _u(F.pings(rng, 0.4, lambda t: 80 * np.exp(-t / 0.15) + 5, 1500, 5000, (0.004, 0.015))), int(0.06 * SR), 0.25)
    elif s == "fabric":
        place(y, burst(rng, 0.06, 150, 2500, 0.012, 0.0008), 0, 1.0)
        place(y, F.thud(rng, j(110, 150), 0.012, 600), 0, 0.5)
        place(y, F.cloth(rng, 0.12, 0.6), 0, 0.25)
    elif s == "flesh":
        # body hit: dull low thud + soft slap. deliberately no wet/gore layer
        place(y, F.thud(rng, j(120, 160), j(0.013, 0.018), 700, drop=0.7), 0, 0.85)
        place(y, burst(rng, 0.07, 250, 1100, j(0.014, 0.02), 0.0008), 0, 0.9)
        place(y, burst(rng, 0.02, 900, 2600, 0.004, 0.0003), 0, 0.3)  # slap
        place(y, F.cloth(rng, 0.1, 0.8), 0, 0.15)  # clothing / vest
    return y


def whizz(rng):
    """Subsonic bullet passing near the head: doppler 'fwip'."""
    j = rng.uniform
    dur = 0.6
    n = ns(dur)
    v = j(280, 330)
    miss = j(0.6, 2.0)
    t = np.arange(n) / SR
    tc = 0.3
    x = (t - tc) * v
    path = np.vstack([np.full(n, miss * rng.choice([-1, 1])), np.full(n, j(-0.3, 0.4)), x])
    src = svf(white(n, rng), j(1400, 2200), 1.4, "bp") + 0.35 * hp(white(n, rng), 3000, 2)
    tone = np.sin(2 * np.pi * np.cumsum(np.full(n, j(2300, 3100)) * (1 + 0.02 * np.sin(2 * np.pi * 60 * t))) / SR)
    src = src / np.std(src) + 0.25 * tone
    y = moving_source(src, path, c=343.0, ref=1.0, air=True, stereo=False, min_dist=0.4)
    y = y[ns(0.18):ns(0.5)]
    return y


def crack(rng):
    """Supersonic crack-by: N-wave + zip + ground reflection."""
    j = rng.uniform
    n = ns(0.35)
    y = np.zeros(n)
    nw = n_wave(ns(0.004), j(0.00018, 0.00035))
    place(y, nw, 0, 1.0)
    place(y, lp(nw, 6000, 2), int(j(0.002, 0.005) * SR), 0.45)  # ground
    z = hp(white(ns(0.04), rng), 3000, 2) * env_exp(ns(0.04), j(0.004, 0.008), 0.0002)
    z = svf(z, np.linspace(9000, 4000, len(z)), 1.0, "bp")
    place(y, _u(z), int(0.0005 * SR), 0.35)
    # short slap from nearby walls
    for k in range(3):
        place(y, lp(nw, j(3000, 6000), 2), int(j(0.02, 0.09) * SR), j(0.08, 0.18))
    y = sat(_u(y), 4.0)
    return y


def ricochet(rng):
    j = rng.uniform
    dur = j(0.45, 0.8)
    n = ns(dur)
    t = np.arange(n) / SR
    f0 = j(2200, 4300)
    f1 = f0 * j(0.45, 0.7)
    tumble = j(30, 80)
    f = (f1 + (f0 - f1) * np.exp(-t / (dur * 0.45))) * (1 + j(0.03, 0.09) * np.sin(2 * np.pi * tumble * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.3 * np.sin(2 * ph + 0.5)
    am = 1 + 0.35 * np.sin(2 * np.pi * tumble * 0.5 * t + j(0, 6))
    env = (1 - np.exp(-t / 0.004)) * np.exp(-t / (dur * 0.35))
    nz = svf(white(n, rng), f * 1.1, 3.0, "bp")
    y = (tone * 0.8 + nz * 0.5 / (np.std(nz) + 1e-9) * 0.3) * am * env
    out = np.zeros(n + ns(0.05))
    place(out, F.metal(rng, j(2500, 4000), 6, "plate", 0.05, ms=0.08), 0, 0.6)  # spang
    place(out, _u(y), int(0.003 * SR), 0.8)
    return out


IMPACT_SURF = ["concrete", "brick", "plaster", "tile", "metal", "wood", "glass", "dirt", "grass", "water", "fabric", "flesh"]
for s in IMPACT_SURF:
    sound(f"impact.{s}", variants=4, cat="impacts", norm=("short", -16.0 if s not in ("fabric",) else -20.0, -1.0), q=5,
          desc=f"bullet impact on {s}" if s != "flesh" else "bullet hits a body: dull thud (no gore)")(
        lambda rng, v, s=s: impact(rng, s))
sound("bullet.whizz", variants=4, cat="impacts", norm=("short", -18.0, -1.0), q=5, desc="subsonic bullet passing by")(lambda r, v: whizz(r))
sound("bullet.crack", variants=4, cat="impacts", norm=("peak", -1.5), q=6, desc="supersonic crack-by (snap)")(lambda r, v: crack(r))
sound("bullet.ricochet", variants=4, cat="impacts", norm=("short", -18.0, -1.0), q=5, desc="ricochet whine")(lambda r, v: ricochet(r))
