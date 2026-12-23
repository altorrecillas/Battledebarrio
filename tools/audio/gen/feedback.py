"""Feedback (hitmarker, headshot, kill), UI, player state, killstreak cues."""
from __future__ import annotations

import numpy as np
from scipy import signal

from lib import foley as F
from lib.dsp import (SR, bp, env_exp, eq, hp, lp, ns, pan, place, place_wrap, sat, svf, white, conv)
from lib.ir import room_ir, street_ir
from lib.registry import sound


def _u(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def tone(f, dur, tau=None, attack=0.002, harm=(1.0,), detune=0.0):
    n = ns(dur)
    t = np.arange(n) / SR
    f = np.broadcast_to(np.asarray(f, dtype=float), (n,))
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.zeros(n)
    for k, a in enumerate(harm):
        y += a * np.sin((k + 1) * ph * (1 + detune * k))
    e = (1 - np.exp(-t / max(attack / 4, 1e-5)))
    e *= np.exp(-t / tau) if tau else np.ones(n)
    r = min(n, ns(0.012))
    e[n - r:] *= np.cos(np.linspace(0, np.pi / 2, r)) ** 2
    return y * e


def tick(rng, f=3800.0, tau=0.0011, body=0.35):
    n = ns(0.05)
    y = _u(bp(white(n, rng), f * 0.6, f * 1.6, 2) * env_exp(n, tau, 0.00005))
    clk = np.zeros(n)
    clk[0] = 1.0
    y = y + 0.6 * _u(hp(clk, 1500, 2))
    y = y + body * _u(bp(white(n, rng), 800, 1600, 2) * env_exp(n, 0.003, 0.0001))
    return _u(y)


# ------------------------------------------------------------------ combat feedback
def hitmarker(rng):
    j = rng.uniform
    y = np.zeros(ns(0.08))
    place(y, tick(rng, j(3400, 4200), j(0.0009, 0.0013), 0.4), 0, 1.0)
    place(y, tick(rng, j(5200, 6200), 0.0007, 0.0), int(j(0.004, 0.007) * SR), 0.35)  # tiny double for crispness
    return y


def headshot(rng):
    j = rng.uniform
    y = np.zeros(ns(0.45))
    place(y, tick(rng, 4200, 0.0012, 0.3), 0, 0.8)
    ding = F.metal(rng, j(2050, 2350), 9, "bell", j(0.28, 0.36), tilt=0.5, ms=0.08, bright=1.0, jitter=0.01)
    place(y, ding, int(0.002 * SR), 0.9)
    return y


def kill(rng, hs=False):
    j = rng.uniform
    y = np.zeros(ns(0.6))
    n = ns(0.3)
    t = np.arange(n) / SR
    f = 120 * (0.6 + 0.4 * np.exp(-t / 0.015))
    thump = sat(np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 0.024, 0.001), 4.0)
    place(y, thump, 0, 0.3)
    tok = F.metal(rng, j(650, 760), 6, "random", 0.07, tilt=0.4, ms=0.35, bright=0.6)  # wood-block-ish knock
    place(y, tok, 0, 0.9)
    place(y, F.metal(rng, j(1700, 1900), 5, "random", 0.04, tilt=0.4, ms=0.2), 0, 0.35)
    place(y, tick(rng, 4600, 0.0012, 0.2), 0, 0.85)
    air = hp(white(ns(0.35), rng), 4000, 2) * env_exp(ns(0.35), 0.09, 0.004)
    place(y, _u(air), int(0.01 * SR), 0.12)
    if hs:
        place(y, F.metal(rng, 2250, 9, "bell", 0.35, tilt=0.5, ms=0.08, bright=1.0, jitter=0.01), int(0.004 * SR), 0.7)
    return y


# ------------------------------------------------------------------ UI
def ui_hover(rng):
    return tick(rng, rng.uniform(4500, 5200), 0.0006, 0.15)


def ui_click(rng):
    y = np.zeros(ns(0.12))
    place(y, F.plastic(rng, rng.uniform(1500, 1800), t60=0.02, ms=0.25), 0, 0.8)
    place(y, F.thud(rng, 170, 0.008, 1200), 0, 0.3)
    place(y, tick(rng, 4200, 0.0009, 0.0), 0, 0.6)
    return y


def ui_back(rng):
    f = np.linspace(950, 620, ns(0.12))
    y = tone(f, 0.12, 0.05, 0.002, (1.0, 0.25, 0.1))
    out = np.zeros(ns(0.2))
    place(out, y, 0, 0.7)
    place(out, tick(rng, 3000, 0.001, 0.3), 0, 0.5)
    return out


def ui_confirm(rng):
    out = np.zeros(ns(0.35))
    place(out, tone(660, 0.12, 0.06, 0.002, (1.0, 0.3, 0.12)), 0, 0.7)
    place(out, tone(990, 0.2, 0.08, 0.002, (1.0, 0.3, 0.12)), int(0.075 * SR), 0.8)
    place(out, tick(rng, 4000, 0.001, 0.2), 0, 0.4)
    return out


def ui_error(rng):
    out = np.zeros(ns(0.35))
    for k in range(2):
        b = signal.square(2 * np.pi * 170 * np.arange(ns(0.09)) / SR) * env_exp(ns(0.09), 0.05, 0.002)
        place(out, lp(b, 1800, 2), int(k * 0.12 * SR), 0.6)
    return out


def ui_toggle(rng):
    out = np.zeros(ns(0.1))
    place(out, F.metal(rng, 3600, 5, "plate", 0.015, ms=0.1), 0, 0.6)
    place(out, F.plastic(rng, 1900, t60=0.012), 0, 0.6)
    return out


def ui_slider(rng):
    return tick(rng, rng.uniform(3000, 3600), 0.0005, 0.1)


def ui_whoosh(rng, up=True):
    out = np.zeros(ns(0.4))
    place(out, F.whoosh(rng, 0.28, 400 if up else 2400, 2400 if up else 400, 1.0, 0.6 if up else 0.3, 0.4), 0, 0.6)
    place(out, F.thud(rng, 120, 0.02, 600), int((0.16 if up else 0.0) * SR), 0.35)
    return out


def ui_countdown(rng, final=False):
    f = 1500 if final else 1000
    out = np.zeros(ns(0.3))
    place(out, tone(f, 0.16, 0.1 if not final else 0.15, 0.002, (1.0, 0.2, 0.08)), 0, 0.8)
    return out


# ------------------------------------------------------------------ player state
def hurt(rng):
    j = rng.uniform
    y = np.zeros(ns(0.5))
    place(y, F.thud(rng, j(110, 150), j(0.016, 0.022), 700), 0, 0.9)  # impact on body/vest
    place(y, _u(bp(white(ns(0.08), rng), 250, 1200) * env_exp(ns(0.08), 0.015)), 0, 0.6)
    place(y, F.cloth(rng, 0.15, 1.0), 0, 0.25)
    if rng.random() < 0.85:  # short pained exhale (unvoiced/breathy, optional character)
        place(y, F.breath(rng, j(0.14, 0.2), "exhale", j(550, 700), j(1100, 1300), 2500, voice=j(0.15, 0.3),
                          f0=j(105, 135)), int(j(0.01, 0.03) * SR), 0.45)
    return y


def heartbeat_loop(rng):
    period = 0.75  # 80 bpm
    n = ns(period * 2)
    y = np.zeros(n)
    for b in range(2):
        t0 = b * period
        for k, (dt, f, a, tau) in enumerate([(0.0, 58, 1.0, 0.045), (0.27, 66, 0.7, 0.04)]):
            m = ns(0.25)
            t = np.arange(m) / SR
            fr = f * (0.8 + 0.2 * np.exp(-t / 0.02))
            s = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env_exp(m, tau, 0.004)
            s += 0.4 * lp(white(m, rng), 180, 2) * env_exp(m, tau * 0.7, 0.003) / 3.0
            place_wrap(y, s, int((t0 + dt) * SR), a)
    y = sat(_u(y), 3.0)
    return y


def breath_loop(rng):
    """Low-health heavy breathing (2 cycles), unvoiced."""
    n = ns(3.2)
    y = np.zeros(n)
    for c in range(2):
        t0 = c * 1.6
        place_wrap(y, F.breath(rng, 0.55, "inhale", 500, 1250, 2600), int(t0 * SR), 0.7)
        place_wrap(y, F.breath(rng, 0.65, "exhale", 600, 1100, 2400, voice=0.08, f0=110), int((t0 + 0.7) * SR), 0.8)
    return lp(y, 5000, 2)


def respawn(rng):
    out = np.zeros((2, ns(1.6)))
    n = ns(0.9)
    t = np.arange(n) / SR
    riser = svf(white(n, rng), 300 + 3500 * (t / t[-1]) ** 2, 1.5, "bp") * (t / t[-1]) ** 1.5
    place(out, pan(_u(riser), -0.2), 0, 0.35)
    place(out, pan(_u(svf(white(n, rng), 300 + 3500 * (t / t[-1]) ** 2, 1.5, "bp") * (t / t[-1]) ** 1.5), 0.2), 0, 0.35)
    # chord swell (A minor add9, soft saws)
    m = ns(1.1)
    tt = np.arange(m) / SR
    chord = np.zeros(m)
    for f in (110.0, 164.8, 220.0, 246.9, 329.6):
        for d in (-0.004, 0.004):
            chord += signal.sawtooth(2 * np.pi * f * (1 + d) * tt)
    chord = lp(chord, 1800, 2) * np.minimum(1, tt / 0.6) ** 2 * np.exp(-np.maximum(tt - 0.65, 0) / 0.15)
    place(out, np.vstack([_u(chord), _u(chord)]), ns(0.15), 0.25)
    imp = F.thud(rng, 70, 0.08, 300)
    place(out, np.vstack([imp, imp]), ns(0.9), 0.8)
    rat = F.rattle(rng, 0.25, 6, 2500, 7000, 0.03)
    place(out, np.vstack([rat * 0.8, rat]), ns(0.9), 0.3)
    cl = F.cloth(rng, 0.4, 1.0)
    place(out, np.vstack([cl, cl * 0.8]), ns(0.85), 0.35)
    return out


def death(rng):
    out = np.zeros((2, ns(2.6)))
    th = F.thud(rng, 65, 0.09, 250)
    place(out, np.vstack([th, th]), 0, 1.0)
    n = ns(2.4)
    t = np.arange(n) / SR
    drone = lp(white(n, rng), 120, 2) * np.exp(-t / 0.9) * 3 + np.sin(2 * np.pi * 41 * t) * np.exp(-t / 0.8) * 0.6
    place(out, np.vstack([_u(drone), _u(drone)]), 0, 0.5)
    ring = np.sin(2 * np.pi * 3100 * t) * (1 - np.exp(-t / 0.2)) * np.exp(-t / 0.7) * 0.12
    place(out, np.vstack([ring, ring * 0.8]), 0, 1.0)
    return out


def tinnitus(rng):
    n = ns(4.0)
    t = np.arange(n) / SR
    env = (1 - np.exp(-t / 0.03)) * np.exp(-t / 1.3)
    l = np.sin(2 * np.pi * 3800 * t) + 0.5 * np.sin(2 * np.pi * 4060 * t + 1.0)
    r = np.sin(2 * np.pi * 3812 * t + 0.4) + 0.5 * np.sin(2 * np.pi * 4045 * t)
    nb = svf(white(n, rng), 3900, 6.0, "bp")
    nb = nb / np.std(nb) * 0.15
    return np.vstack([(l + nb) * env, (r + nb) * env])


# ------------------------------------------------------------------ killstreaks
def ks_radio(rng):
    """Friendly activation: radio key-up click, squelch, two confirm chirps, static tail."""
    out = np.zeros(ns(1.0))
    place(out, F.plastic(rng, 1400, t60=0.015), 0, 0.5)
    sq = bp(white(ns(0.09), rng), 500, 3200) * env_exp(ns(0.09), 0.03, 0.001)
    place(out, _u(sq), int(0.01 * SR), 0.6)
    for k, f in enumerate((1250, 1650)):
        c = tone(f, 0.07, None, 0.004, (1.0, 0.3, 0.15))
        place(out, c, int((0.12 + k * 0.09) * SR), 0.55)
    st = bp(white(ns(0.5), rng), 800, 3500) * env_exp(ns(0.5), 0.12, 0.01)
    st = st * (0.6 + 0.4 * (rng.random(ns(0.5)) < 0.6))
    place(out, _u(st), int(0.3 * SR), 0.25)
    place(out, F.plastic(rng, 1300, t60=0.012), int(0.78 * SR), 0.4)
    return bp(out, 280, 4500, 2)


def ks_alarm(rng):
    """Enemy artillery called on your team: air-raid style siren with urban reverb."""
    dur = 3.0
    n = ns(dur)
    t = np.arange(n) / SR
    f = 380 + 420 * np.sin(np.clip(t / 1.4, 0, 1) * np.pi / 2) ** 2 - 250 * np.clip((t - 1.8) / 1.2, 0, 1) ** 1.5
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.zeros(n)
    for k, a in enumerate((1.0, 0.55, 0.35, 0.2, 0.12)):
        s += a * np.sin((k + 1) * ph)
    s = sat(s * 0.6, 4.0)
    env = np.minimum(1, t / 0.35) * np.where(t > 2.3, np.exp(-(t - 2.3) / 0.25), 1.0) * np.minimum(1, (dur - t) / 0.05)
    s = bp(s * env, 250, 3500, 2)
    ir = street_ir(rng, dur=2.2, width=14, rt60=1.8, flutter=0.6)
    wet = conv(s, ir, n + ns(1.5))
    dry = np.vstack([s, s])
    out = np.zeros((2, n + ns(1.5)))
    place(out, dry, 0, 0.7)
    place(out, wet / (np.max(np.abs(wet)) + 1e-9), 0, 0.6)
    return out


def ks_warning(rng):
    """Enemy radar online: three short descending warning beeps."""
    out = np.zeros(ns(0.8))
    for k, f in enumerate((1180, 1180, 880)):
        place(out, tone(f, 0.11, None, 0.004, (1.0, 0.4, 0.2)), int(k * 0.16 * SR), 0.7)
    return out


def radar_loop(rng):
    """Subtle sonar-ish sweep/ping while the radar (CHIVATO) is active. 2.4 s loop."""
    L = 2.4
    n = ns(L)
    y = np.zeros(n)
    ping = tone(1320, 0.5, 0.09, 0.002, (1.0, 0.15)) + 0.4 * tone(1985, 0.5, 0.05, 0.002)
    for k, (d, g) in enumerate([(0.0, 1.0), (0.21, 0.35), (0.42, 0.15)]):
        place_wrap(y, ping, int(d * SR), g)
    sw = svf(white(n, rng), 500 + 2500 * ((np.arange(n) / n) % 1.0), 4.0, "bp")
    y = _u(y) + 0.06 * sw / (np.std(sw) + 1e-9) * 0.3
    return y


def incoming(rng):
    """Falling shell whistle, 1.4 s, ends at impact (runtime aligns the end with eta)."""
    j = rng.uniform
    dur = 1.4
    n = ns(dur)
    t = np.arange(n) / SR
    u = t / dur
    f = j(1500, 1900) * (1 - 0.62 * u ** 1.6) * (1 + 0.004 * np.sin(2 * np.pi * 9 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) + 0.18 * np.sin(2 * ph)
    breath = svf(white(n, rng), f * 1.05, 6.0, "bp")
    s = s + 0.5 * breath / (np.std(breath) + 1e-9) * 0.4
    env = (0.08 + 0.92 * u ** 2.2) * np.minimum(1, (dur - t) / 0.01)
    return _u(s * env)


def reg(name, fn, variants=1, cat="ui", norm=("short", -20.0, -1.0), stereo=False, loop=False, q=5, desc="", aliases=()):
    sound(name, variants=variants, cat=cat, norm=norm, stereo=stereo, loop=loop, q=q, desc=desc, aliases=aliases)(fn)


reg("ui.hitmarker", lambda r, v: hitmarker(r), 3, norm=("short", -19.0, -1.0), desc="hit confirm tick")
reg("ui.headshot", lambda r, v: headshot(r), 2, norm=("short", -18.0, -1.0), desc="headshot 'tink'")
reg("ui.kill", lambda r, v: kill(r, False), 2, norm=("short", -16.0, -1.0), desc="kill confirm")
reg("ui.kill_headshot", lambda r, v: kill(r, True), 1, norm=("short", -15.0, -1.0), desc="headshot kill confirm")
reg("ui.hover", lambda r, v: ui_hover(r), 2, norm=("short", -30.0, -1.0))
reg("ui.click", lambda r, v: ui_click(r), 2, norm=("short", -22.0, -1.0))
reg("ui.back", lambda r, v: ui_back(r), 1, norm=("short", -24.0, -1.0))
reg("ui.confirm", lambda r, v: ui_confirm(r), 1, norm=("short", -22.0, -1.0))
reg("ui.error", lambda r, v: ui_error(r), 1, norm=("short", -24.0, -1.0))
reg("ui.toggle", lambda r, v: ui_toggle(r), 1, norm=("short", -24.0, -1.0))
reg("ui.slider", lambda r, v: ui_slider(r), 1, norm=("short", -30.0, -1.0))
reg("ui.open", lambda r, v: ui_whoosh(r, True), 1, norm=("short", -26.0, -1.0))
reg("ui.close", lambda r, v: ui_whoosh(r, False), 1, norm=("short", -26.0, -1.0))
reg("ui.countdown", lambda r, v: ui_countdown(r, False), 1, norm=("short", -20.0, -1.0))
reg("ui.countdown_final", lambda r, v: ui_countdown(r, True), 1, norm=("short", -18.0, -1.0))
reg("player.hurt", lambda r, v: hurt(r), 4, cat="player", norm=("short", -17.0, -1.0), desc="player takes damage (thud + breath)")
reg("player.heartbeat", lambda r, v: heartbeat_loop(r), 1, cat="player", norm=("int", -20.0, -1.0), loop=True, desc="low-health heartbeat loop")
reg("player.breath_low", lambda r, v: breath_loop(r), 1, cat="player", norm=("int", -28.0, -1.0), loop=True, desc="low-health breathing loop")
reg("player.respawn", lambda r, v: respawn(r), 1, cat="player", stereo=True, norm=("lufs", -18.0, -1.0), desc="deploy / respawn")
reg("player.death", lambda r, v: death(r), 1, cat="player", stereo=True, norm=("lufs", -18.0, -1.0), desc="player death")
reg("player.tinnitus", lambda r, v: tinnitus(r), 1, cat="player", stereo=True, norm=("lufs", -26.0, -1.0), desc="ear ringing after close blast")
reg("ks.radio", lambda r, v: ks_radio(r), 1, cat="ui", norm=("short", -20.0, -1.0), desc="friendly killstreak activation (radio)")
reg("ks.alarm", lambda r, v: ks_alarm(r), 1, cat="ui", stereo=True, norm=("lufs", -17.0, -1.0), desc="enemy artillery warning siren")
reg("ks.warning", lambda r, v: ks_warning(r), 1, cat="ui", norm=("short", -20.0, -1.0), desc="enemy radar warning beeps")
reg("ks.radar_loop", lambda r, v: radar_loop(r), 1, cat="ui", norm=("int", -30.0, -1.0), loop=True, desc="radar active sweep/ping loop")
reg("ks.incoming", lambda r, v: incoming(r), 3, cat="explosions", norm=("lufs", -16.0, -1.0), desc="falling shell whistle (1.4 s, ends at impact)")
