"""Explosions: frag grenade close / far / debris, big mortar & barrage shells close / far."""
from __future__ import annotations

import numpy as np

from lib import foley as F
from lib.dsp import (SR, conv, env_exp, eq, fit, friedlander, glide_exp, hp, limiter, lp, ns, phase_from_freq,
                     place, sat, svf, undb, white, brown)
from lib.ir import distant_ir, street_ir
from lib.registry import sound


def _u(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def blast_core(rng, size=1.0, dur=3.0):
    """Mono dry blast (no reverb)."""
    j = rng.uniform
    n = ns(dur)
    t = np.arange(n) / SR
    y = np.zeros(n)
    fr = friedlander(ns(0.05), j(0.0016, 0.0024) * size, b=1.2, neg=0.5)
    place(y, _u(fr), 0, 1.0)
    place(y, _u(fr), int(0.004 * SR), 0.6)
    # broadband blast with falling brightness
    nz = white(n, rng)
    fc = 800 + 9000 * np.exp(-t / (0.12 * size))
    b = svf(nz, fc, 0.7, "lp") * env_exp(n, 0.2 * size, 0.0008)
    place(y, _u(b), 0, 1.0)
    # crunchy mids + crack
    m = svf(white(n, rng), 1100 * np.ones(n), 0.5, "bp") * env_exp(n, 0.09 * size, 0.0005)
    place(y, _u(m), 0, 0.85)
    c = hp(white(n, rng), 2500, 2) * env_exp(n, 0.012, 0.0002)
    place(y, _u(c), 0, 0.6)
    # low boom: tone + rumble
    f = glide_exp(n, 72 / size ** 0.3, 30, 0.06 * size)
    boom = np.sin(phase_from_freq(f)) * env_exp(n, 0.22 * size, 0.004)
    place(y, boom, 0, 0.45)
    rum = lp(brown(n, rng), 160, 2) * env_exp(n, 0.4 * size, 0.01)
    place(y, _u(rum), 0, 0.5)
    return y


def debris(rng, dur=2.6, amount=1.0, start=0.12):
    j = rng.uniform
    n = ns(dur + 0.3)
    y = np.zeros(n)
    rate = lambda tt: 1600 * amount * np.exp(-tt / 0.5) + 30  # noqa: E731
    g = F.grains(rng, dur, rate, 400, 7000, (0.5, 3.0), decay_curve=lambda tt: np.exp(-tt / 0.9))
    place(y, _u(g), int(start * SR), 0.6)
    # stones / clods
    for _ in range(int(14 * amount)):
        at = start + rng.exponential(0.5)
        if at > dur:
            continue
        th = F.thud(rng, j(150, 450), j(0.006, 0.015), 2500)
        place(y, th, int(at * SR), j(0.15, 0.5) * np.exp(-at / 1.2))
    # metal fragments and glass tinkles
    for _ in range(int(6 * amount)):
        at = start + rng.exponential(0.4)
        if at > dur:
            continue
        m = F.metal(rng, j(1800, 5000), 5, "random", j(0.03, 0.12), ms=0.1)
        place(y, m, int(at * SR), j(0.05, 0.18))
    gl = F.pings(rng, 1.2, lambda tt: 60 * np.exp(-tt / 0.4) + 3, 3000, 12000, (0.005, 0.03))
    place(y, _u(gl), int((start + 0.1) * SR), 0.12)
    return lp(y, 9000, 2)


def explosion_close(rng, big=False):
    size = 1.6 if big else 1.0
    dur = 4.6 if big else 3.6
    core = blast_core(rng, size, dur)
    st = np.vstack([core, core])
    # decorrelated layer for width
    core2 = blast_core(rng, size, dur)
    st[0] += 0.25 * core2
    st[1] -= 0.25 * core2
    ir = street_ir(rng, dur=dur * 0.8, width=rng.uniform(10, 14), rt60=2.0 if big else 1.6, far=1.2)
    wet = conv(lp(core, 6000, 2), ir, ns(dur))
    st = fit(st, ns(dur))
    st = st / np.max(np.abs(st))
    st = sat(st, 9.0 if big else 8.0, asym=0.05)
    st += 0.6 * wet / (np.max(np.abs(wet)) + 1e-9)
    d = debris(rng, dur - 0.4, 1.6 if big else 1.0)
    place(st[0], d, ns(0.05), 0.35)
    place(st[1], debris(rng, dur - 0.4, 1.6 if big else 1.0), ns(0.06), 0.35)
    st = hp(st, 25, 2)
    st = limiter(st / np.max(np.abs(st)) * undb(3.0), -1.5, 1.5, 120.0)
    return st


def explosion_far(rng, big=False):
    size = 1.6 if big else 1.0
    dur = 6.0 if big else 5.0
    core = blast_core(rng, size, 1.2)
    direct = lp(sat(core, 6.0), 1600 if big else 2000, 2)
    direct = eq(direct, "peak", 120, 0.8, 4.0)
    ir = distant_ir(rng, dur=dur, rt60=3.4 if big else 2.8, lpf=1800, count=60)
    wet = conv(direct, ir, ns(dur))
    wet = wet / (np.max(np.abs(wet)) + 1e-9)
    d = fit(direct, ns(dur))
    d = d / np.max(np.abs(d))
    st = np.vstack([d, d]) * 0.8 + wet * 0.7
    return hp(st, 30, 2)


sound("explosion.close", variants=3, cat="explosions", stereo=True, norm=("peak", -1.5), q=5,
      desc="frag grenade, close (blast + urban reverb + debris)", aliases=("explosion_frag",))(lambda r, v: explosion_close(r, False))
sound("explosion.far", variants=3, cat="explosions", stereo=True, norm=("peak", -1.5), q=4,
      desc="frag grenade, distant rolling boom")(lambda r, v: explosion_far(r, False))
sound("explosion.debris", variants=2, cat="explosions", norm=("lufs", -20.0, -1.0), q=4,
      desc="falling debris after a blast (positional)")(lambda r, v: debris(r, 2.4, 1.0, 0.0))
sound("explosion.big", variants=2, cat="explosions", stereo=True, norm=("peak", -1.5), q=5,
      desc="mortar / barrage shell impact, close", aliases=("explosion_mortar",))(lambda r, v: explosion_close(r, True))
sound("explosion.big_far", variants=2, cat="explosions", stereo=True, norm=("peak", -1.5), q=4,
      desc="mortar / barrage shell impact, distant")(lambda r, v: explosion_far(r, True))
