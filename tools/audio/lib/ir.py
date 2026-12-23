"""Procedural impulse responses for the barrio.

street_ir   : narrow Mediterranean street, facades 8-14 m apart -> flutter slapback
              + discrete reflections from far buildings + short diffuse tail.
room_ir     : interior (bar, stairwell, house): dense early reflections, short RT.
distant_ir  : what a far shot/explosion sounds like after bouncing around blocks:
              rolling echoes over several seconds, strongly low-passed.
All IRs exclude the direct sound (they are used to build tails / sends).
"""
from __future__ import annotations

import math

import numpy as np

from .dsp import LN1000, SR, bp, hp, lp, ns, place, tvec, white


def _smear(rng, ms, lpf, n_extra=0):
    """Short diffused reflection kernel (a facade is not a perfect mirror)."""
    k = max(8, int(ms * 1e-3 * SR))
    t = np.arange(k) / SR
    e = np.exp(-t / (ms * 1e-3 / 3.0))
    burst = rng.standard_normal(k) * e
    burst[0] += 3.0  # specular part
    burst = lp(burst, lpf, 2)
    burst /= np.sqrt(np.sum(burst ** 2)) + 1e-12
    return burst


def diffuse(n, rng, rt60_fn, start=0.02, rise=0.03, stereo=True, bands=None):
    bands = bands or [(20, 150), (150, 500), (500, 1500), (1500, 4000), (4000, 9000), (9000, 20000)]
    t = tvec(n)
    onset = np.clip((t - start) / max(rise, 1e-4), 0, 1)
    onset = onset * onset * (3 - 2 * onset)
    chans = []
    for _ in range(2 if stereo else 1):
        src = white(n, rng)
        acc = np.zeros(n)
        for lo, hi in bands:
            fc = math.sqrt(lo * hi)
            rt = max(0.02, rt60_fn(fc))
            acc += bp(src, lo, hi, 2) * np.exp(-LN1000 * np.maximum(t - start, 0) / rt)
        chans.append(acc * onset)
    out = np.vstack(chans) if stereo else chans[0]
    return out / (np.sqrt(np.mean(out ** 2)) + 1e-12) / math.sqrt(n)


def street_ir(rng, dur=2.2, width=11.0, rt60=1.5, flutter=1.0, far=1.0, diffuse_gain=0.5,
              hf=1.0, far_range=(25.0, 260.0), far_count=18, stereo_spread=0.7):
    n = ns(dur)
    ir = np.zeros((2, n))
    c = 343.0
    # --- flutter echoes between the two facades
    R = 0.78  # stucco/brick reflection coefficient (broadband-ish)
    k = 1
    while True:
        tk = k * width / c * (1.0 + rng.uniform(-0.035, 0.035))
        if tk > dur * 0.6:
            break
        amp = flutter * (R ** k) * (3.0 / (k * width / 3.0 + 3.0))
        side = -1 if (k % 2) else 1
        p = side * stereo_spread * (0.9 ** k)
        lpf = (2500.0 + 11000.0 * (0.72 ** k)) * hf
        ker = _smear(rng, 1.2 + 0.9 * k, lpf)
        a = (p + 1) * math.pi / 4
        place(ir[0], ker * amp * math.cos(a), int(tk * SR))
        place(ir[1], ker * amp * math.sin(a), int(tk * SR) + int(rng.uniform(0, 0.0006) * SR))
        k += 1
        if k > 40:
            break
    # --- discrete reflections from far buildings / street ends
    for _ in range(far_count):
        dist = math.exp(rng.uniform(math.log(far_range[0]), math.log(far_range[1])))
        tk = 2.0 * dist / c * rng.uniform(0.55, 1.0)
        if tk >= dur * 0.85:
            continue
        amp = far * rng.uniform(0.25, 1.0) * (12.0 / (dist + 12.0)) * 0.55
        lpf = max(900.0, 14000.0 * (20.0 / (dist + 20.0)) ** 0.8) * hf
        ker = _smear(rng, rng.uniform(4, 22), lpf)
        p = rng.uniform(-1, 1) * stereo_spread
        a = (p + 1) * math.pi / 4
        place(ir[0], ker * amp * math.cos(a), int(tk * SR))
        place(ir[1], ker * amp * math.sin(a), int((tk + rng.uniform(0, 0.002)) * SR))
    # --- diffuse field (outdoor: not very dense, bright parts die quickly)
    d = diffuse(n, rng, lambda f: rt60 * (1.15 if f < 300 else (1.0 if f < 2000 else 0.55 * (4000.0 / f) ** 0.25)),
                start=width / c * 0.8, rise=0.06)
    ir += d * diffuse_gain * 22.0
    ir = hp(ir, 60.0, 2)
    return ir


def room_ir(rng, dur=0.9, dims=(7.0, 5.0, 3.0), rt60=0.55, er_gain=1.0, diffuse_gain=1.0, hf=1.0):
    n = ns(dur)
    ir = np.zeros((2, n))
    c = 343.0
    # image-source style early reflections (first + some second order)
    for order in (1, 2):
        for _ in range(6 if order == 1 else 14):
            dim = dims[rng.integers(0, 3)]
            path = order * dim * rng.uniform(0.45, 1.05) + rng.uniform(0.2, 1.5)
            tk = path / c
            amp = er_gain * (0.75 ** order) * (2.0 / (path + 2.0))
            ker = _smear(rng, 0.6 + order * 0.8, (12000.0 if order == 1 else 7000.0) * hf)
            p = rng.uniform(-0.9, 0.9)
            a = (p + 1) * math.pi / 4
            place(ir[0], ker * amp * math.cos(a), int(tk * SR))
            place(ir[1], ker * amp * math.sin(a), int((tk + rng.uniform(0, 0.0008)) * SR))
    d = diffuse(n, rng, lambda f: rt60 * (1.2 if f < 250 else (1.0 if f < 2500 else 0.7)), start=0.006, rise=0.015)
    ir += d * diffuse_gain * 30.0
    ir = hp(ir, 70.0, 2)
    return ir


def distant_ir(rng, dur=4.0, rt60=2.6, count=46, lpf=3200.0, spread=0.9, early_density=1.0):
    """Rolling echoes heard from far away (no direct sound)."""
    n = ns(dur)
    ir = np.zeros((2, n))
    for _ in range(count):
        # more reflections early, fewer late (exponential-ish distribution)
        tk = 0.035 + rng.exponential(0.55 / early_density)
        if tk >= dur * 0.9:
            continue
        amp = rng.uniform(0.2, 1.0) * math.exp(-LN1000 * tk / (rt60 * 1.25)) * 0.9
        f = max(500.0, lpf * math.exp(-tk / 1.6) * rng.uniform(0.6, 1.1))
        ker = _smear(rng, rng.uniform(12, 70), f)
        p = rng.uniform(-1, 1) * spread
        a = (p + 1) * math.pi / 4
        place(ir[0], ker * amp * math.cos(a), int(tk * SR))
        place(ir[1], ker * amp * math.sin(a), int((tk + rng.uniform(0, 0.004)) * SR))
    d = diffuse(n, rng, lambda f: rt60 * (1.2 if f < 300 else (0.9 if f < 1500 else 0.45)), start=0.05, rise=0.25)
    d = lp(d, lpf * 0.8, 2)
    ir += d * 26.0
    ir = hp(ir, 40.0, 2)
    return ir


def plaza_ir(rng, dur=2.6, size=(38.0, 52.0), rt60=1.7, er_gain=1.0, diffuse_gain=0.35, hf=1.0, stereo_spread=0.85):
    """Open square (plaza) surrounded by facades: no flutter, a handful of discrete, well separated echoes from
    the facades 10-45 m away (70-260 ms), a few second-order ones, and a sparse, darker diffuse decay."""
    n = ns(dur)
    ir = np.zeros((2, n))
    c = 343.0
    w, d = size
    # listener somewhere in the square: distances to the four facades
    px, pz = rng.uniform(0.25, 0.75) * w, rng.uniform(0.25, 0.75) * d
    walls = [(px, -1.0), (w - px, 1.0), (pz, -0.35), (d - pz, 0.35)]
    for dist, side in walls:
        tk = 2.0 * dist / c
        amp = er_gain * 0.8 * (10.0 / (dist + 10.0))
        lpf = max(1800.0, 13000.0 * (15.0 / (dist + 15.0))) * hf
        ker = _smear(rng, rng.uniform(3, 9), lpf)
        p = side * stereo_spread * rng.uniform(0.6, 1.0)
        a = (p + 1) * math.pi / 4
        place(ir[0], ker * amp * math.cos(a), int(tk * SR))
        place(ir[1], ker * amp * math.sin(a), int((tk + rng.uniform(0, 0.0015)) * SR))
    # second order: corners, facade-to-facade, street mouths
    for _ in range(10):
        dist = rng.uniform(1.2, 2.6) * (w + d) / 2.0
        tk = dist / c
        if tk >= dur * 0.8:
            continue
        amp = er_gain * rng.uniform(0.15, 0.45) * (10.0 / (dist + 10.0))
        ker = _smear(rng, rng.uniform(8, 25), max(1200.0, 6000.0 * hf))
        p = rng.uniform(-1, 1) * stereo_spread
        a = (p + 1) * math.pi / 4
        place(ir[0], ker * amp * math.cos(a), int(tk * SR))
        place(ir[1], ker * amp * math.sin(a), int((tk + rng.uniform(0, 0.003)) * SR))
    dif = diffuse(n, rng, lambda f: rt60 * (1.2 if f < 300 else (1.0 if f < 1500 else 0.5 * (3000.0 / f) ** 0.3)),
                  start=0.06, rise=0.12)
    ir += lp(dif, 6500.0 * hf, 2) * diffuse_gain * 22.0
    ir = hp(ir, 55.0, 2)
    return ir
