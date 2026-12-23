"""Physically-flavoured foley building blocks (mono unless stated)."""
from __future__ import annotations

import math

import numpy as np
from scipy import signal

from .dsp import (LN1000, SR, bp, env_exp, fit, hp, inharmonic_set, lp, modal_ir,
                  ns, place, reson, sat, svf, white)


def strike(rng, ms=0.3, noise=0.35, bright=0.6):
    """Contact excitation: half-sine pulse + a little noise."""
    k = max(3, int(ms * 1e-3 * SR))
    x = np.sin(np.linspace(0, np.pi, k))
    x = x + noise * rng.standard_normal(k) * np.hanning(k)
    if bright < 1:
        x = lp(np.pad(x, (0, 32)), 3000 + 15000 * bright, 1)
    return x


def metal(rng, f0=2400.0, n_modes=7, kind="plate", t60=0.08, tilt=0.6, ms=0.25, dur=None, bright=0.8, jitter=0.05):
    """Metallic hit (click/ting/clank depending on f0 and t60)."""
    freqs = inharmonic_set(rng, f0, n_modes, kind=kind, jitter=jitter)
    t60s = np.clip(t60 * (f0 / freqs) ** 0.6 * rng.uniform(0.7, 1.3, len(freqs)), 0.004, 8.0)
    amps = rng.uniform(0.35, 1.0, len(freqs)) * (f0 / freqs) ** tilt
    dur = dur or min(3.0, float(np.max(t60s)) * 1.1 + 0.02)
    n = ns(dur)
    ex = strike(rng, ms, bright=bright)
    y = signal.fftconvolve(ex, modal_ir(n, freqs, t60s, amps, rng=rng))[:n]
    # contact noise
    cn = hp(white(ns(0.004), rng), 2500, 2) * env_exp(ns(0.004), 0.0007)
    place(y, cn * 0.15 * np.max(np.abs(y)) / (np.max(np.abs(cn)) + 1e-9), 0)
    return y / (np.max(np.abs(y)) + 1e-12)


def clack(rng, f0=1300.0, weight=0.6, t60=0.05, bright=0.7, body_f=260.0):
    """Heavier mechanical impact: metal modes + low body thud + contact snap."""
    m = metal(rng, f0, 8, "plate", t60, tilt=0.5, ms=0.35, bright=bright)
    n = len(m) + ns(0.05)
    out = np.zeros(n)
    place(out, m, 0, 1.0)
    th = thud(rng, body_f, 0.018, noise_lp=900)
    place(out, th, 0, weight)
    sn = hp(white(ns(0.003), rng), 3000, 2) * env_exp(ns(0.003), 0.0005)
    place(out, sn / (np.max(np.abs(sn)) + 1e-9), 0, 0.35 * bright)
    return out / (np.max(np.abs(out)) + 1e-12)


def plastic(rng, f0=1600.0, t60=0.025, ms=0.4):
    freqs = f0 * np.array([1.0, 1.7, 2.6, 3.9]) * rng.uniform(0.92, 1.08, 4)
    t60s = t60 * rng.uniform(0.6, 1.2, 4)
    n = ns(t60 * 1.5 + 0.03)
    ex = strike(rng, ms, noise=0.8, bright=0.5)
    y = signal.fftconvolve(ex, modal_ir(n, freqs, t60s, [1.0, 0.6, 0.35, 0.2], rng=rng))[:n]
    nz = bp(white(n, rng), 800, 5000) * env_exp(n, 0.004)
    y = y / (np.max(np.abs(y)) + 1e-9) + 0.35 * nz / (np.max(np.abs(nz)) + 1e-9)
    return y / (np.max(np.abs(y)) + 1e-12)


def thud(rng, f=120.0, tau=0.03, noise_lp=600.0, drop=0.7):
    n = ns(tau * 7 + 0.01)
    t = np.arange(n) / SR
    fr = f * (drop + (1 - drop) * np.exp(-t / (tau * 0.6)))
    s = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env_exp(n, tau, 0.0008)
    nz = lp(white(n, rng), noise_lp, 2) * env_exp(n, tau * 0.6, 0.0005)
    y = s + 0.6 * nz / (np.max(np.abs(nz)) + 1e-9)
    return y / (np.max(np.abs(y)) + 1e-12)


def grains(rng, dur, rate, lo=1500.0, hi=9000.0, grain_ms=(0.3, 2.0), decay_curve=None, amp_jitter=1.0, n_extra=0.01):
    """Granular crackle: random tiny noise bursts (grit, gravel, debris, crinkle).

    rate: grains per second (scalar) or callable(t)->rate
    decay_curve: callable(t)->amplitude scale
    """
    n = ns(dur + n_extra)
    y = np.zeros(n)
    t = 0.0
    while t < dur:
        r = rate(t) if callable(rate) else rate
        if r <= 0.1:
            t += 0.005
            continue
        t += rng.exponential(1.0 / r)
        if t >= dur:
            break
        gm = rng.uniform(*grain_ms) * 1e-3
        k = max(4, int(gm * SR * 3))
        g = rng.standard_normal(k) * np.exp(-np.arange(k) / (gm * SR))
        a = rng.uniform(1 - 0.8 * amp_jitter, 1.0) ** 2
        if decay_curve is not None:
            a *= decay_curve(t)
        place(y, g * a, int(t * SR))
    if hi < SR * 0.45:
        y = bp(y, lo, hi, 2)
    else:
        y = hp(y, lo, 2)
    return y


def pings(rng, dur, rate, f_lo=3000.0, f_hi=11000.0, t60=(0.01, 0.06), decay_curve=None, modes=3):
    """Random tiny resonant pings (glass shards, metal fragments, brass)."""
    n = ns(dur + 0.2)
    y = np.zeros(n)
    t = 0.0
    while True:
        r = rate(t) if callable(rate) else rate
        t += rng.exponential(1.0 / max(r, 0.1))
        if t >= dur:
            break
        f0 = math.exp(rng.uniform(math.log(f_lo), math.log(f_hi)))
        fr = f0 * np.concatenate([[1.0], rng.uniform(1.3, 3.2, modes - 1)])
        d = rng.uniform(*t60)
        k = ns(d * 1.2 + 0.002)
        g = modal_ir(k, fr, [d] * modes, rng.uniform(0.3, 1.0, modes), rng=rng)
        a = rng.uniform(0.2, 1.0) ** 1.5
        if decay_curve is not None:
            a *= decay_curve(t)
        place(y, g * a, int(t * SR))
    return y


def scrape(rng, dur, lo=600.0, hi=5000.0, rough=0.6, res=None, env=None, density=900.0):
    """Friction / sliding: modulated noise (stick-slip) through a band + optional resonances."""
    n = ns(dur)
    base = white(n, rng)
    # stick-slip impulses
    imp = np.zeros(n)
    count = int(density * dur * rough) + 1
    idx = rng.integers(0, n, count)
    imp[idx] = rng.uniform(0.3, 1.0, count) * (rng.random(count) < 0.85)
    imp = signal.fftconvolve(imp, np.exp(-np.arange(int(0.002 * SR)) / (0.0004 * SR)))[:n]
    y = base * (1 - rough * 0.7) * 0.08 + imp * rough
    y = bp(y, lo, hi, 2)
    if not res:
        res = [(np.exp(rng.uniform(np.log(lo * 1.2), np.log(hi * 0.8))), rng.uniform(5, 10), 0.6) for _ in range(2)]
    if res:
        acc = np.zeros(n)
        for f, q, g in res:
            acc += g * reson(y, f, q)
        y = 0.5 * y + acc
    if env is None:
        e = np.sin(np.linspace(0, np.pi, n)) ** 0.7
    else:
        e = env
    y = y * e
    return y / (np.max(np.abs(y)) + 1e-12)


def cloth(rng, dur, intensity=1.0, bright=0.5, swish=0.6, crinkle=0.5, shape=None):
    """Fabric rustle / movement (military cordura-ish)."""
    n = ns(dur)
    t = np.arange(n) / SR
    if shape is None:
        a = rng.uniform(0.25, 0.5)
        shape = np.where(t < a * dur, (t / (a * dur)) ** 1.5, np.exp(-(t - a * dur) / (dur * 0.25)))
    sw = white(n, rng)
    fc = 900 + 2600 * bright + 1500 * shape
    sw = svf(sw, fc, 0.9, "bp")
    sw = hp(sw, 300, 2)
    cr = grains(rng, dur, lambda tt: 20 + 380 * intensity * np.interp(tt, t, shape), 1800, 11000, (0.2, 1.6), n_extra=0.0)
    cr = fit(cr, n) * (0.15 + 0.85 * shape)
    y = swish * sw / (np.max(np.abs(sw)) + 1e-9) * shape + crinkle * cr / (np.max(np.abs(cr)) + 1e-9)
    return y / (np.max(np.abs(y)) + 1e-12)


def rattle(rng, dur, count=6, f_lo=2500.0, f_hi=7000.0, t60=0.03, spread="exp"):
    """Loose small metal parts jingling (sling swivels, buckles, spoon)."""
    n = ns(dur + 0.1)
    y = np.zeros(n)
    for _ in range(count):
        at = rng.exponential(dur / 3) if spread == "exp" else rng.uniform(0, dur)
        if at >= dur:
            at = rng.uniform(0, dur)
        f0 = math.exp(rng.uniform(math.log(f_lo), math.log(f_hi)))
        m = metal(rng, f0, 5, "plate", t60 * rng.uniform(0.6, 1.4), tilt=0.4, ms=0.12)
        place(y, m * rng.uniform(0.25, 1.0), int(at * SR))
    return y / (np.max(np.abs(y)) + 1e-12)


def spring(rng, f=900.0, dur=0.09, gain=1.0):
    """Short coil-spring ring (buffer spring / mag spring), kept subtle."""
    n = ns(dur)
    t = np.arange(n) / SR
    fr = f * (1.0 + 0.08 * np.exp(-t / 0.01)) * (1 + 0.01 * np.sin(2 * np.pi * 37 * t))
    y = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env_exp(n, dur / 4.0, 0.001)
    y += 0.5 * np.sin(2 * np.pi * np.cumsum(fr * 2.31) / SR) * env_exp(n, dur / 7.0, 0.001)
    y += 0.25 * np.sin(2 * np.pi * np.cumsum(fr * 3.97) / SR) * env_exp(n, dur / 10.0, 0.001)
    return gain * y / (np.max(np.abs(y)) + 1e-12)


def whoosh(rng, dur, f0=500.0, f1=2500.0, q=1.2, peak=0.5, bright=0.5):
    """Air movement (throw, swing, ADS motion)."""
    n = ns(dur)
    t = np.arange(n) / SR
    pk = peak * dur
    env = np.where(t < pk, (t / pk) ** 2, np.exp(-((t - pk) / (dur - pk + 1e-9)) * 3.0))
    fc = f0 + (f1 - f0) * np.where(t < pk, t / pk, 1 - 0.6 * (t - pk) / (dur - pk + 1e-9))
    y = svf(white(n, rng), fc, q, "bp") * env
    y += 0.35 * bright * hp(white(n, rng), 3000, 2) * env ** 2
    return y / (np.max(np.abs(y)) + 1e-12)


def breath(rng, dur=0.35, kind="exhale", f1=600.0, f2=1150.0, f3=2500.0, voice=0.0, f0=110.0):
    """Unvoiced (optionally lightly voiced) breath with vowel-ish formants."""
    n = ns(dur)
    t = np.arange(n) / SR
    if kind == "exhale":
        env = np.where(t < 0.04, t / 0.04, np.exp(-(t - 0.04) / (dur * 0.35)))
    else:  # inhale: slower attack, sharper end
        env = np.sin(np.clip(t / dur, 0, 1) * np.pi) ** 0.8
    src = white(n, rng)
    if voice > 0:
        ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.03 * np.sin(2 * np.pi * 5 * t)) * (1 - 0.15 * t / dur)) / SR
        pulse = signal.sawtooth(ph) + 0.3 * rng.standard_normal(n)
        src = (1 - voice) * src + voice * pulse * 2.0
    y = 0.9 * reson(src, f1, 4) + 0.7 * reson(src, f2, 6) + 0.45 * reson(src, f3, 8) + 0.25 * hp(src, 3500, 2)
    y = y * env
    return y / (np.max(np.abs(y)) + 1e-12)


def bubble(rng, f0=600.0, dur=0.04, rise=1.6):
    """Single water bubble/drop (rising sinusoid, Minnaert-ish)."""
    n = ns(dur)
    t = np.arange(n) / SR
    fr = f0 * (1 + (rise - 1) * (t / dur))
    y = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env_exp(n, dur / 3.5, 0.0005)
    return y
