"""Barrio Las Flores at golden hour: beds (seamless loops), positional loops and one-shots.

Loops are built periodic by construction: FFT-shaped noise of exactly the loop length,
modulators with an integer number of cycles per loop, events placed with wrap-around, and
time-varying filters run over two periods keeping the second one (settled state).
"""
from __future__ import annotations

import math

import numpy as np
from scipy import signal

from lib import foley as F
from lib.dsp import (SR, band_noise_periodic, bp, brown, conv, env_exp, hp, lp, moving_source, ns, pan, pink,
                     place, place_wrap, sat, svf, white)
from lib.ir import distant_ir, room_ir, street_ir
from lib.registry import sound


def _u(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def periodic_lfo(n, rng, cycles=(1, 2, 3, 5, 7), depth=1.0):
    t = np.arange(n) / n
    y = np.zeros(n)
    for c in cycles:
        y += rng.uniform(0.3, 1.0) / c ** 0.5 * np.sin(2 * np.pi * c * t + rng.uniform(0, 2 * np.pi))
    return depth * y / (np.max(np.abs(y)) + 1e-9)


def svf_periodic(x, fc, q, mode):
    """Run a time-varying filter over two periods and keep the second (seamless)."""
    n = len(x)
    xx = np.concatenate([x, x])
    ff = np.concatenate([fc, fc]) if np.ndim(fc) else fc
    return svf(xx, ff, q, mode)[n:]


def lp_p(x, f, order=2):
    """Periodic (seamless) low-pass: filter two periods, keep the second."""
    n = x.shape[-1]
    return lp(np.concatenate([x, x], axis=-1), f, order)[..., n:]


def bp_p(x, lo, hi, order=2):
    n = x.shape[-1]
    return bp(np.concatenate([x, x], axis=-1), lo, hi, order)[..., n:]


def distance(x, d, stereo_pan=None, reverb=None, rng=None):
    """Simple far-field rendering: air absorption + 1/r-ish level + optional urban reverb."""
    y = lp(x, max(900.0, 16000.0 * (15.0 / (d + 15.0)) ** 0.9), 2)
    y = y * (10.0 / (d + 10.0))
    if reverb is not None:
        wet = conv(y, reverb, len(y) + reverb.shape[-1])
        dry = np.vstack([y, y]) if stereo_pan is None else pan(y, stereo_pan)
        out = np.zeros((2, wet.shape[-1]))
        place(out, dry, 0, 1.0)
        out += wet * (0.35 + 0.4 * min(1.0, d / 80.0))
        return out
    return y


# ============================================================================ sources
def sparrow_chirp(rng, f0=None):
    j = rng.uniform
    f0 = f0 or j(3300, 5200)
    dur = j(0.04, 0.09)
    n = ns(dur)
    t = np.arange(n) / SR
    u = t / dur
    shape = rng.integers(0, 3)
    if shape == 0:
        f = f0 * (1.0 + 0.25 * np.sin(np.pi * u))
    elif shape == 1:
        f = f0 * (1.25 - 0.35 * u)
    else:
        f = f0 * (0.85 + 0.4 * u ** 2)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    env = np.sin(np.pi * u) ** 1.2
    return y * env


def sparrow_phrase(rng):
    j = rng.uniform
    y = np.zeros(ns(2.0))
    t = 0.0
    base = j(3500, 5000)
    for _ in range(int(j(3, 9))):
        place(y, sparrow_chirp(rng, base * j(0.92, 1.08)), int(t * SR), j(0.5, 1.0))
        t += j(0.08, 0.22)
        if t > 1.8:
            break
    return y


def swift_scream(rng):
    """One swift scream: buzzy pulse train of tiny high chirps with descending pitch."""
    j = rng.uniform
    dur = j(0.3, 0.7)
    n = ns(dur)
    t = np.arange(n) / SR
    u = t / dur
    f = j(5200, 7200) * (1.0 - 0.25 * u) * (1 + 0.03 * np.sin(2 * np.pi * j(8, 14) * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    carrier = np.sin(ph) + 0.3 * np.sin(2 * ph)
    rate = j(160, 260)
    am = 0.5 + 0.5 * np.sign(np.sin(2 * np.pi * rate * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * rate * 2 * t))
    am = lp(am, 2500, 1)
    env = np.sin(np.pi * u) ** 0.6
    return carrier * am * env


def swifts_pass(rng):
    """A screaming party of swifts flying past overhead (mono, doppler baked)."""
    j = rng.uniform
    dur = 3.2
    n = ns(dur)
    y = np.zeros(n)
    nb = int(j(3, 7))
    for _ in range(nb):
        src = np.zeros(n)
        tt = j(0.0, 0.4)
        while tt < dur - 0.6:
            place(src, swift_scream(rng), int(tt * SR), j(0.5, 1.0))
            tt += j(0.35, 0.9)
        v = j(14, 24)
        h = j(8, 25)
        x0 = j(-1.5, 0.5) * v
        t = np.arange(n) / SR
        path = np.vstack([x0 + v * t, np.full(n, h), np.full(n, j(-8, 8))])
        place(y, moving_source(src, path, ref=8.0, stereo=False), 0, 1.0)
    return _u(hp(y, 2500, 2))


def pigeon_coo(rng):
    j = rng.uniform
    out = np.zeros(ns(2.4))
    t0 = 0.0
    f0 = j(460, 560)
    for k, (d, rise) in enumerate([(j(0.25, 0.35), 1.12), (j(0.15, 0.22), 0.95), (j(0.5, 0.75), 1.05)]):
        n = ns(d)
        t = np.arange(n) / SR
        u = t / d
        f = f0 * (1 + (rise - 1) * np.sin(np.pi * u)) * (1 + 0.015 * np.sin(2 * np.pi * 22 * t))
        ph = 2 * np.pi * np.cumsum(f) / SR
        v = np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)
        v += 0.15 * lp(white(n, rng), 1200, 2)
        env = np.sin(np.pi * u) ** 0.8
        place(out, lp(v * env, 1400, 2), int(t0 * SR), 1.0)
        t0 += d + j(0.02, 0.08)
    return out


def pigeon_flap(rng):
    """Flock taking off: overlapping wing claps."""
    j = rng.uniform
    out = np.zeros(ns(2.2))
    for _ in range(int(j(3, 8))):
        t = j(0.0, 0.3)
        rate = j(7, 10)
        amp = 1.0
        while t < 1.9 and amp > 0.05:
            clap = bp(white(ns(0.03), rng), 500, 4000) * env_exp(ns(0.03), 0.006, 0.0008)
            place(out, clap, int(t * SR), amp * j(0.6, 1.0))
            t += 1.0 / rate * j(0.9, 1.1)
            amp *= j(0.82, 0.95)
    return _u(out)


def dog_bark(rng, f0=None):
    j = rng.uniform
    dur = j(0.11, 0.2)
    n = ns(dur)
    t = np.arange(n) / SR
    u = t / dur
    f0 = f0 or j(320, 520)
    f = f0 * (1.15 - 0.4 * u) * (1 + 0.04 * rng.standard_normal(n).cumsum() / np.sqrt(n))
    ph = 2 * np.pi * np.cumsum(f) / SR
    src = signal.sawtooth(ph, 0.3) + 0.5 * rng.standard_normal(n)
    y = 0.9 * svf(src, j(700, 950), 5.0, "bp") + 0.7 * svf(src, j(1600, 2000), 6.0, "bp") + 0.4 * svf(src, 2900, 7.0, "bp")
    env = np.minimum(1, t / 0.008) * np.exp(-np.maximum(t - 0.03, 0) / (dur * 0.5))
    return sat(_u(y * env), 3.0)


def dog_barks(rng):
    j = rng.uniform
    out = np.zeros(ns(3.0))
    t = 0.0
    f0 = j(330, 500)
    for _ in range(int(j(2, 6))):
        place(out, dog_bark(rng, f0 * j(0.93, 1.07)), int(t * SR), j(0.6, 1.0))
        t += j(0.25, 0.6)
        if t > 2.6:
            break
    return out


def car_engine(rng, n, f0=40.0, moped=False):
    t = np.arange(n) / SR
    wob = 1 + 0.03 * np.sin(2 * np.pi * rng.uniform(0.2, 0.5) * t)
    f = f0 * wob
    ph = 2 * np.pi * np.cumsum(f) / SR
    if moped:  # two-stroke single: buzzy pulse, nasal resonance
        src = signal.square(ph, 0.25) + 0.3 * rng.standard_normal(n)
        y = svf(src, 1200.0 * np.ones(n), 2.5, "bp") + 0.5 * svf(src, 2600.0 * np.ones(n), 3.0, "bp") + 0.3 * lp(src, 400, 2)
    else:
        y = np.zeros(n)
        for k in range(1, 12):
            y += np.sin(k * ph + rng.uniform(0, 6)) / k ** 0.8
        y = lp(y, 900, 2)
        tyre = bp(white(n, rng), 300, 1600, 2) * 0.7
        y = y / (np.std(y) + 1e-9) * 0.6 + tyre / (np.std(tyre) + 1e-9)
    return y


def vehicle_pass(rng, moped=False):
    j = rng.uniform
    dur = j(5.0, 7.0)
    n = ns(dur)
    v = j(9, 14) if not moped else j(8, 12)
    d = j(6, 20)
    t = np.arange(n) / SR
    x = (t - dur / 2) * v * rng.choice([-1, 1])
    src = car_engine(rng, n, j(36, 48) if not moped else j(120, 150), moped)
    path = np.vstack([x, np.full(n, -1.0), np.full(n, -d)])
    y = moving_source(src, path, ref=6.0, stereo=False)
    return _u(y) * np.minimum(1, t / 0.3) * np.minimum(1, (dur - t) / 0.3)


def horn(rng):
    j = rng.uniform
    out = np.zeros(ns(1.4))
    fa, fb = j(380, 430), j(470, 520)
    t0 = 0.0
    for _ in range(int(j(1, 3))):
        d = j(0.15, 0.45)
        n = ns(d)
        tt = np.arange(n) / SR
        s = signal.square(2 * np.pi * fa * tt) + signal.square(2 * np.pi * fb * tt)
        s = lp(s, 3000, 2) * np.minimum(1, tt / 0.01) * np.minimum(1, (d - tt) / 0.02)
        place(out, s, int(t0 * SR), 1.0)
        t0 += d + j(0.1, 0.2)
    return out


def shutter(rng):
    """Metal roller shutter (persiana metálica) rolling down: rattling slats + final thud."""
    j = rng.uniform
    dur = j(1.6, 2.4)
    out = np.zeros(ns(dur + 0.6))
    t = 0.0
    rate0 = j(22, 34)
    while t < dur:
        u = t / dur
        rate = rate0 * (1.0 - 0.45 * u)
        m = F.metal(rng, j(700, 1500), 6, "plate", j(0.02, 0.05), tilt=0.5, ms=0.3)
        place(out, m, int(t * SR), j(0.4, 1.0))
        t += 1.0 / rate * j(0.85, 1.15)
    rumble = bp(white(ns(dur), rng), 150, 1200) * np.sin(np.pi * np.linspace(0, 1, ns(dur))) ** 0.5
    place(out, _u(rumble), 0, 0.35)
    place(out, F.thud(rng, 110, 0.05, 500), int(dur * SR), 0.9)
    place(out, F.rattle(rng, 0.3, 6, 800, 3000, 0.05), int(dur * SR), 0.6)
    return _u(out)


def church_bell(rng):
    """Three tolls of an (original) bronze bell, minor-third tierce."""
    j = rng.uniform
    f0 = j(290, 330)
    ratios = [0.5, 1.0, 1.183, 1.506, 2.0, 2.514, 2.662, 3.011, 4.166]
    decays = [6.0, 4.0, 3.5, 2.5, 2.2, 1.5, 1.3, 1.0, 0.6]
    amps = [0.6, 1.0, 0.8, 0.5, 0.7, 0.35, 0.3, 0.25, 0.15]
    out = np.zeros(ns(9.0))
    for k in range(3):
        n = ns(6.5)
        t = np.arange(n) / SR
        y = np.zeros(n)
        for r, d, a in zip(ratios, decays, amps):
            fr = f0 * r * (1 + j(-0.002, 0.002))
            y += a * np.exp(-6.9 * t / d) * np.sin(2 * np.pi * fr * t + j(0, 6)) * (1 + 0.04 * np.sin(2 * np.pi * j(0.7, 2.0) * t))
        strike = bp(white(ns(0.02), rng), 1000, 6000) * env_exp(ns(0.02), 0.003)
        place(y, _u(strike), 0, 0.3)
        place(out, y, int(k * j(2.2, 2.6) * SR), 1.0)
    return _u(out)


def door_slam(rng):
    out = np.zeros(ns(0.8))
    place(out, F.thud(rng, rng.uniform(90, 130), 0.05, 600), 0, 1.0)
    place(out, F.metal(rng, rng.uniform(1500, 2500), 6, "plate", 0.08, ms=0.3), int(0.005 * SR), 0.25)
    place(out, F.rattle(rng, 0.15, 4, 1500, 4000, 0.04), int(0.01 * SR), 0.2)
    return out


# ============================================================================ beds
def city_bed(rng):
    L = 60.0
    n = ns(L)
    traffic = lp_p(brown(n, rng), 420, 2) * 0.9 + lp_p(pink(n, rng), 1300, 2) * 0.4
    trafficR = lp_p(brown(n, rng), 420, 2) * 0.9 + lp_p(pink(n, rng), 1300, 2) * 0.4
    mod = 1.0 + 0.35 * periodic_lfo(n, rng, (2, 3, 5, 8, 13))
    st = np.vstack([traffic * mod, trafficR * (1.0 + 0.35 * periodic_lfo(n, rng, (2, 3, 5, 8, 13)))])
    st = st / np.max(np.abs(st)) * 0.5
    rev = street_ir(rng, dur=1.6, width=14, rt60=1.4, flutter=0.5)
    # far vehicle passes
    for k in range(9):
        moped = rng.random() < 0.3
        y = vehicle_pass(rng, moped)
        y = distance(y, rng.uniform(60, 160))
        p = rng.uniform(-0.8, 0.8)
        place_wrap(st, pan(y, p), int(rng.uniform(0, L) * SR), rng.uniform(0.8, 1.5))
    # a far horn and a far dog
    place_wrap(st, distance(horn(rng), 120.0, 0.3, rev, rng), int(rng.uniform(0, L) * SR), 0.3)
    place_wrap(st, distance(dog_barks(rng), 140.0, -0.5, rev, rng), int(rng.uniform(0, L) * SR), 0.3)
    # low city hum
    hum = band_noise_periodic(n, rng, 50, 140) * 0.12
    st += np.vstack([hum, hum])
    return st


def wind_bed(rng):
    L = 45.0
    n = ns(L)
    gust = 0.55 + 0.45 * periodic_lfo(n, rng, (2, 3, 4, 7, 11, 17))
    gust = np.clip(gust, 0.05, 1.0) ** 1.5
    out = []
    for ch in range(2):
        base = band_noise_periodic(n, rng, 40, 4000, -3.0)
        fc = 250 + 900 * gust * (0.9 + 0.1 * periodic_lfo(n, rng, (5, 9)))
        w = svf_periodic(base, fc, 0.9, "bp") * (0.25 + gust)
        whistle = svf_periodic(band_noise_periodic(n, rng, 200, 8000), 1400 + 900 * gust, 9.0, "bp") * gust ** 2 * 0.15
        leaves = band_noise_periodic(n, rng, 2500, 9000) * gust ** 3 * 0.12
        out.append(w + whistle + leaves)
    return np.vstack(out)


def birds_bed(rng):
    L = 60.0
    n = ns(L)
    st = np.zeros((2, n))
    for _ in range(48):
        y = distance(sparrow_phrase(rng), rng.uniform(12, 45))
        place_wrap(st, pan(y, rng.uniform(-0.9, 0.9)), int(rng.uniform(0, L) * SR), rng.uniform(0.4, 1.0))
    for _ in range(11):
        y = distance(swifts_pass(rng), rng.uniform(25, 70))
        place_wrap(st, pan(y, rng.uniform(-0.7, 0.7)), int(rng.uniform(0, L) * SR), rng.uniform(0.3, 0.7))
    for _ in range(4):
        y = distance(pigeon_coo(rng), rng.uniform(15, 40))
        place_wrap(st, pan(y, rng.uniform(-0.8, 0.8)), int(rng.uniform(0, L) * SR), rng.uniform(0.3, 0.6))
    return st


# ---------------------------------------------------------------- TV / radio murmur (no music copyright)
VOWELS = {"a": (750, 1250, 2600), "e": (480, 1850, 2600), "i": (310, 2250, 3000), "o": (480, 900, 2500), "u": (330, 800, 2400)}


def speech(rng, dur, f0=120.0):
    """Unintelligible Spanish-like formant babble."""
    n = ns(dur)
    y = np.zeros(n)
    t = 0.0
    while t < dur - 0.2:
        phrase = rng.uniform(0.8, 2.6)
        end = min(dur - 0.1, t + phrase)
        pitch0 = f0 * rng.uniform(0.95, 1.15)
        while t < end:
            sd = rng.uniform(0.11, 0.2)
            m = ns(sd)
            tt = np.arange(m) / SR
            u = tt / sd
            decl = 1.0 - 0.18 * (t - (end - phrase)) / phrase
            f = pitch0 * decl * (1 + 0.06 * np.sin(np.pi * u + rng.uniform(-1, 1)))
            ph = 2 * np.pi * np.cumsum(f) / SR
            src = signal.sawtooth(ph, 0.1) + 0.1 * rng.standard_normal(m)
            v = VOWELS[rng.choice(list(VOWELS))]
            s = sum(g * svf(src, fq * rng.uniform(0.95, 1.05) * np.ones(m), q, "bp") for fq, g, q in zip(v, (1.0, 0.6, 0.3), (6, 9, 11)))
            env = np.sin(np.pi * np.clip(u * 1.15, 0, 1)) ** 0.7
            place(y, s * env, int(t * SR), 1.0)
            c = rng.random()
            if c < 0.35:  # fricative s / f
                fr = hp(white(ns(0.07), rng), 4000, 2) * np.hanning(ns(0.07))
                place(y, fr, int((t + sd * 0.9) * SR), 0.25)
            elif c < 0.6:  # plosive
                pl = bp(white(ns(0.015), rng), 1500, 5000) * env_exp(ns(0.015), 0.003)
                place(y, pl, int((t + sd) * SR), 0.3)
            t += sd * rng.uniform(1.0, 1.25)
        t = end + rng.uniform(0.25, 0.7)
    return y


def tv_loop(rng):
    L = 30.0
    n = ns(L)
    y = np.zeros(n)
    # two presenters alternating + a jingle-like chord bed (original, generic)
    a = speech(rng, L, rng.uniform(110, 130))
    b = speech(rng, L, rng.uniform(200, 230))
    gate = (periodic_lfo(n, rng, (3, 5, 7)) > 0).astype(float)
    gate = np.convolve(gate, np.hanning(ns(0.2)) / np.sum(np.hanning(ns(0.2))), mode="same")
    y += _u(a) * gate + _u(b) * (1 - gate) * 0.9
    tt = np.arange(n) / SR
    bed = np.zeros(n)
    for f in (196.0, 246.9, 293.7):
        bed += signal.sawtooth(2 * np.pi * f * tt) * 0.2
    bed_gate = np.clip((periodic_lfo(n, rng, (1, 2, 3)) - 0.35) / 0.3, 0, 1)  # an occasional jingle, not a drone
    bed = lp(bed, 1200, 2) * bed_gate
    y += 0.1 * bed
    # small TV speaker in a room, heard from outside the window
    y = bp(y, 280, 4200, 2)
    ir = room_ir(rng, dur=0.5, dims=(4.0, 3.5, 2.6), rt60=0.45)
    yy = signal.fftconvolve(np.concatenate([y, y]), ir[0])[n:2 * n]
    out = 0.6 * y + 0.5 * yy / (np.max(np.abs(yy)) + 1e-9) * np.max(np.abs(y))
    return lp(np.concatenate([out, out]), 3600, 2)[n:]


def fountain_loop(rng):
    L = 16.0
    n = ns(L)
    stream = band_noise_periodic(n, rng, 250, 6000, -2.0) * (1 + 0.15 * periodic_lfo(n, rng, (7, 11, 19)))
    y = 0.5 * stream
    for _ in range(int(L * 45)):
        b = F.bubble(rng, rng.uniform(450, 2600), rng.uniform(0.008, 0.035), rng.uniform(1.3, 2.4))
        place_wrap(y, b, int(rng.uniform(0, L) * SR), rng.uniform(0.1, 0.6))
    splash = np.zeros(n)
    for _ in range(int(L * 30)):
        s = bp(white(ns(0.03), rng), 800, 7000) * env_exp(ns(0.03), 0.005)
        place_wrap(splash, s, int(rng.uniform(0, L) * SR), rng.uniform(0.2, 1.0))
    return y + 0.4 * splash


def ac_loop(rng):
    L = 8.0
    n = ns(L)
    t = np.arange(n) / SR
    fan = band_noise_periodic(n, rng, 150, 3000, -4.0)
    blade = 60.0  # 4 blades * 15 rev/s; 480 cycles per loop (integer)
    tone = sum(np.sin(2 * np.pi * blade * k * t + rng.uniform(0, 6)) / k for k in (1, 2, 3, 4))
    hum = np.sin(2 * np.pi * 100 * t) + 0.4 * np.sin(2 * np.pi * 200 * t)
    y = fan * 0.6 * (1 + 0.1 * np.sin(2 * np.pi * blade * t)) + 0.08 * tone + 0.05 * hum
    for k in range(3):  # loose panel rattle
        place_wrap(y, F.rattle(rng, 0.15, 3, 700, 2200, 0.03), int(rng.uniform(0, L) * SR), 0.15)
    return lp_p(y, 5000, 2)


def pigeons_loop(rng):
    L = 24.0
    n = ns(L)
    y = np.zeros(n)
    for _ in range(7):
        place_wrap(y, pigeon_coo(rng), int(rng.uniform(0, L) * SR), rng.uniform(0.5, 1.0))
    for _ in range(3):  # little shuffles / wing adjustments
        place_wrap(y, F.cloth(rng, 0.3, 0.6) * 0.3, int(rng.uniform(0, L) * SR), 0.3)
    return y


# ============================================================================ registry
def oneshot(name, fn, variants, desc, norm=("lufs", -24.0, -1.0), dist=None):
    def gen(rng, v):
        y = fn(rng)
        if dist:
            y = distance(y, dist)
        return y

    sound(name, variants=variants, cat="ambience", norm=norm, q=4, desc=desc)(gen)


sound("amb.city", variants=1, cat="ambience", stereo=True, loop=True, norm=("int", -27.0, -3.0), q=3,
      desc="distant city/traffic bed, far car & moped passes, far horn/dog (60 s loop)")(lambda r, v: city_bed(r))
sound("amb.wind", variants=1, cat="ambience", stereo=True, loop=True, norm=("int", -31.0, -3.0), q=3,
      desc="gusty warm wind + leaves (45 s loop)")(lambda r, v: wind_bed(r))
sound("amb.birds", variants=1, cat="ambience", stereo=True, loop=True, norm=("int", -31.0, -3.0), q=3,
      desc="sparrows, distant swifts and pigeons bed (60 s loop)")(lambda r, v: birds_bed(r))
sound("amb.tv", variants=1, cat="ambience", loop=True, norm=("int", -26.0, -3.0), q=3,
      desc="TV/radio murmur through a window (positional, 30 s loop)")(lambda r, v: tv_loop(r))
sound("amb.fountain", variants=1, cat="ambience", loop=True, norm=("int", -24.0, -3.0), q=4,
      desc="plaza fountain water (positional, 16 s loop)")(lambda r, v: fountain_loop(r))
sound("amb.ac_unit", variants=1, cat="ambience", loop=True, norm=("int", -27.0, -3.0), q=3,
      desc="air-conditioner fan/compressor (positional, 8 s loop)")(lambda r, v: ac_loop(r))
sound("amb.pigeons", variants=1, cat="ambience", loop=True, norm=("int", -28.0, -3.0), q=3,
      desc="pigeons cooing on a ledge (positional, 24 s loop)")(lambda r, v: pigeons_loop(r))

oneshot("amb.swifts", swifts_pass, 4, "swifts screaming party flying past (vencejos)")
oneshot("amb.sparrow", sparrow_phrase, 4, "sparrow chirps")
oneshot("amb.pigeon_coo", pigeon_coo, 3, "pigeon coo")
oneshot("amb.pigeon_flap", pigeon_flap, 2, "pigeon flock taking off")
oneshot("amb.dog", dog_barks, 3, "dog barking far away", dist=60.0)
oneshot("amb.car_pass", lambda r: vehicle_pass(r, False), 2, "car passing in a side street", dist=25.0)
oneshot("amb.moped", lambda r: vehicle_pass(r, True), 2, "two-stroke moped passing", dist=25.0)
oneshot("amb.horn", horn, 2, "distant car horn", dist=70.0)
oneshot("amb.shutter", shutter, 2, "metal roller shutter coming down", dist=20.0)
oneshot("amb.bell", church_bell, 1, "distant church bell, three tolls", dist=120.0)
oneshot("amb.door", door_slam, 2, "door slam far away", dist=35.0)
