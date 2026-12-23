"""Footsteps (tactical boots) per surface, walk / sprint; jump, land, slide."""
from __future__ import annotations

import numpy as np

from lib import foley as F
from lib.dsp import SR, bp, env_exp, hp, lp, ns, place, svf, white
from lib.registry import sound


def _u(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def noise_burst(rng, dur, lo, hi, tau, attack=0.0003):
    n = ns(dur)
    return _u(bp(white(n, rng), lo, hi, 2) * env_exp(n, tau, attack))


def surface_hit(rng, surface, strength=1.0, part="heel"):
    """One foot contact (heel or toe) on a surface. Returns mono."""
    j = rng.uniform
    soft = 0.6 if part == "toe" else 1.0
    y = np.zeros(ns(0.5))
    # boot sole thud (common)
    place(y, F.thud(rng, j(95, 135), j(0.012, 0.02), 450), 0, 0.55 * soft)
    if surface == "concrete":
        place(y, noise_burst(rng, 0.03, 1500, 7000, j(0.0015, 0.0025)), 0, 0.5 * soft)
        g = F.grains(rng, j(0.05, 0.09), lambda t: 3500 * np.exp(-t / 0.03), 2500, 11000, (0.15, 0.6),
                     decay_curve=lambda t: np.exp(-t / 0.035))
        place(y, _u(g), int(j(0.0, 0.004) * SR), 0.45 * strength)
        place(y, noise_burst(rng, 0.06, 400, 2500, 0.012), 0, 0.25)
    elif surface == "asphalt":
        place(y, noise_burst(rng, 0.03, 1200, 6000, j(0.002, 0.003)), 0, 0.4 * soft)
        g = F.grains(rng, j(0.06, 0.1), lambda t: 4500 * np.exp(-t / 0.035), 2000, 10000, (0.15, 0.7),
                     decay_curve=lambda t: np.exp(-t / 0.04))
        place(y, _u(g), 0, 0.55 * strength)
        place(y, noise_burst(rng, 0.06, 300, 2000, 0.014), 0, 0.28)
    elif surface == "tile":
        place(y, noise_burst(rng, 0.02, 2500, 10000, j(0.001, 0.0016)), 0, 0.75 * soft)
        place(y, F.metal(rng, j(1300, 2200), 5, "plate", j(0.03, 0.05), tilt=0.8, ms=0.3, bright=0.7), 0, 0.22 * soft)
        place(y, noise_burst(rng, 0.04, 500, 1000, 0.01), 0, 0.3)  # hollow tile on mortar
        g = F.grains(rng, 0.03, 900, 4000, 12000, (0.1, 0.4), decay_curve=lambda t: np.exp(-t / 0.012))
        place(y, _u(g), 0, 0.15 * strength)
    elif surface == "metal":
        place(y, F.metal(rng, j(170, 260), 9, "plate", j(0.18, 0.35), tilt=0.35, ms=0.9, bright=0.5), 0, 0.6 * soft * strength)
        place(y, F.metal(rng, j(900, 1500), 6, "plate", j(0.04, 0.08), tilt=0.5, ms=0.5, bright=0.6), 0, 0.3 * soft)
        place(y, noise_burst(rng, 0.02, 1500, 6000, 0.002), 0, 0.3 * soft)
        if rng.random() < 0.4:  # loose plate rattle
            place(y, F.rattle(rng, 0.05, 3, 600, 2000, 0.03), int(j(0.01, 0.03) * SR), 0.25)
    elif surface == "wood":
        freqs = rng.uniform(110, 900, 7)
        from lib.dsp import modal_ir
        ir = modal_ir(ns(0.25), np.sort(freqs), rng.uniform(0.03, 0.09, 7), rng.uniform(0.3, 1.0, 7), rng=rng)
        ex = noise_burst(rng, 0.004, 200, 4000, 0.0008)
        from scipy.signal import fftconvolve
        place(y, _u(fftconvolve(ex, ir)[:ns(0.25)]), 0, 0.7 * soft * strength)
        place(y, noise_burst(rng, 0.02, 1500, 6000, 0.0018), 0, 0.3 * soft)
        if part == "toe" and rng.random() < 0.35:  # board creak
            n = ns(j(0.08, 0.16))
            t = np.arange(n) / SR
            fr = j(300, 520) * (1 + 0.15 * t / t[-1])
            from lib.dsp import fit
            src = fit(F.grains(rng, t[-1], 1800, 200, 3000, (0.3, 1.0), n_extra=0.0), n)
            cr = svf(src, fr, 12.0, "bp") * np.sin(np.pi * t / t[-1])
            place(y, _u(cr), int(0.01 * SR), 0.25)
    elif surface == "dirt":
        place(y, noise_burst(rng, 0.05, 150, 900, 0.014), 0, 0.5 * soft)
        g = F.grains(rng, j(0.08, 0.13), lambda t: 2600 * np.exp(-t / 0.045), 800, 6500, (0.3, 1.2),
                     decay_curve=lambda t: np.exp(-t / 0.05))
        place(y, _u(g), int(0.003 * SR), 0.6 * strength)
        p = F.pings(rng, 0.06, 60, 1200, 3500, (0.004, 0.012))
        place(y, _u(p), int(0.005 * SR), 0.12)
    elif surface == "grass":
        place(y, noise_burst(rng, 0.05, 120, 700, 0.016), 0, 0.45 * soft)
        n = ns(j(0.1, 0.16))
        t = np.arange(n) / SR
        sw = hp(white(n, rng), 1800, 2) * np.sin(np.pi * t / t[-1]) ** 1.5
        place(y, _u(sw), 0, 0.4 * strength)
        g = F.grains(rng, 0.1, lambda t: 1200 * np.exp(-t / 0.05), 2500, 10000, (0.2, 0.8))
        place(y, _u(g), int(0.004 * SR), 0.35 * strength)
    elif surface == "glass":
        place(y, noise_burst(rng, 0.03, 900, 6000, 0.003), 0, 0.3 * soft)
        g = F.grains(rng, j(0.08, 0.14), lambda t: 6000 * np.exp(-t / 0.04), 2000, 12000, (0.1, 0.5),
                     decay_curve=lambda t: np.exp(-t / 0.05))
        place(y, _u(g), 0, 0.55 * strength)
        p = F.pings(rng, j(0.12, 0.2), lambda t: 400 * np.exp(-t / 0.05), 3000, 12000, (0.006, 0.03))
        place(y, _u(p), int(0.002 * SR), 0.5 * strength)
    elif surface == "water":
        place(y, noise_burst(rng, 0.12, 300, 4000, 0.03, 0.002), 0, 0.6 * soft)
        for _ in range(int(j(5, 10))):
            place(y, F.bubble(rng, j(500, 1600), j(0.01, 0.04), j(1.3, 2.2)), int(j(0.005, 0.12) * SR), j(0.1, 0.35))
        drips = F.pings(rng, 0.25, 30, 1500, 4500, (0.005, 0.015))
        place(y, _u(drips), int(0.04 * SR), 0.12)
    return y


def footstep(rng, surface, sprint=False):
    j = rng.uniform
    y = np.zeros(ns(0.7))
    strength = 1.25 if sprint else 1.0
    place(y, surface_hit(rng, surface, strength, "heel"), 0, 1.0)
    gap = j(0.03, 0.05) if sprint else j(0.055, 0.09)
    place(y, surface_hit(rng, surface, strength * 0.8, "toe"), int(gap * SR), j(0.45, 0.65))
    # sole scuff / roll
    sc = F.scrape(rng, j(0.04, 0.08), 500, 5000, rough=0.4)
    place(y, sc, int(0.006 * SR), 0.1 if surface not in ("dirt", "grass", "glass") else 0.18)
    if sprint:
        place(y, F.cloth(rng, j(0.15, 0.22), 0.8), int(j(0.0, 0.03) * SR), 0.12)
        if rng.random() < 0.7:  # gear jingle
            place(y, F.rattle(rng, 0.08, int(j(2, 5)), 2500, 7000, 0.02), int(j(0.0, 0.03) * SR), 0.12)
    else:
        place(y, F.cloth(rng, j(0.12, 0.18), 0.5), int(j(0.0, 0.03) * SR), 0.06)
    return y


def jump(rng):
    j = rng.uniform
    y = np.zeros(ns(0.6))
    place(y, F.scrape(rng, 0.06, 600, 6000, rough=0.6), 0, 0.35)  # push-off
    place(y, F.thud(rng, j(110, 140), 0.012, 500), 0, 0.3)
    place(y, F.cloth(rng, 0.35, 1.0, bright=0.6), int(0.01 * SR), 0.45)
    place(y, F.rattle(rng, 0.15, 5, 2500, 7000, 0.025), int(0.02 * SR), 0.3)
    place(y, F.breath(rng, 0.16, "exhale", 650, 1200, 2600, voice=0.12, f0=125), int(0.015 * SR), 0.22)
    return y


def land(rng, heavy=False):
    j = rng.uniform
    y = np.zeros(ns(0.8))
    for k in range(2):  # both feet
        at = 0 if k == 0 else int(j(0.012, 0.03) * SR)
        place(y, F.thud(rng, j(75, 100) if heavy else j(95, 120), j(0.025, 0.035), 400), at, 0.8 if k == 0 else 0.55)
        place(y, surface_hit(rng, "concrete", 1.3, "heel"), at, 0.55)
    place(y, F.rattle(rng, 0.18, int(j(5, 8)), 2200, 7000, 0.03), int(0.008 * SR), 0.35)
    place(y, F.cloth(rng, 0.25, 1.0), 0, 0.35)
    if heavy:
        place(y, F.breath(rng, 0.2, "exhale", 600, 1150, 2500, voice=0.15, f0=115), int(0.02 * SR), 0.18)
    return y


def slide(rng):
    j = rng.uniform
    dur = j(0.85, 1.0)
    n = ns(dur + 0.1)
    t = np.arange(n) / SR
    speed = np.clip(1 - t / dur, 0, 1) ** 1.3
    env = (1 - np.exp(-t / 0.02)) * speed
    src = white(n, rng)
    fc = 600 + 2600 * speed
    fr = svf(src, fc, 0.8, "lp") * env
    grit = F.grains(rng, dur, lambda tt: 200 + 3500 * max(0.0, 1 - tt / dur), 1800, 9000, (0.15, 0.6))
    grit = grit[:n] if len(grit) >= n else np.pad(grit, (0, n - len(grit)))
    cl = F.cloth(rng, dur, 1.0, bright=0.4, swish=0.8, crinkle=0.3, shape=np.clip(speed[:ns(dur)], 0, 1))
    y = np.zeros(n)
    place(y, _u(fr), 0, 0.7)
    place(y, _u(grit) * (0.3 + 0.7 * speed), 0, 0.45)
    place(y, cl, 0, 0.35)
    place(y, F.thud(rng, j(90, 120), 0.03, 400), 0, 0.6)  # drop onto the hip/knee
    place(y, F.rattle(rng, 0.2, 5, 2500, 7000, 0.03), 0, 0.25)
    return y


def glove_slap(rng, strength=1.0):
    """Gloved palm slapping onto a stone/concrete ledge: padded thump + leather smack + a little grit."""
    j = rng.uniform
    y = np.zeros(ns(0.25))
    place(y, F.thud(rng, j(170, 240), j(0.008, 0.012), 1800, drop=0.4), 0, 0.8 * strength)
    place(y, noise_burst(rng, 0.025, 700, 4500, j(0.0015, 0.0028)), 0, 0.55 * strength)  # leather smack
    place(y, noise_burst(rng, 0.012, 2500, 9000, 0.0008), 0, 0.18 * strength)
    g = F.grains(rng, j(0.03, 0.06), lambda t: 1500 * np.exp(-t / 0.02), 2500, 10000, (0.15, 0.5))
    place(y, _u(g), int(0.002 * SR), 0.12 * strength)
    return y


def mantle(rng, high=False):
    """Vault / climb onto a ledge: two hand slaps, body + gear rustle, boot scuff on the wall, palms pushing off;
    a soft effort exhale on high ledges. The game's 'land' event plays the feet at the end."""
    j = rng.uniform
    dur = 0.75 if high else 0.6
    y = np.zeros(ns(dur))
    t2 = j(0.035, 0.075)
    place(y, glove_slap(rng, 1.0), 0, 1.0)
    place(y, glove_slap(rng, j(0.7, 0.9)), int(t2 * SR), 1.0)
    # body moving up: cloth + webbing/mag rattle + sling knock on the weapon
    place(y, F.cloth(rng, j(0.3, 0.38), 1.0, bright=0.55, swish=0.7, crinkle=0.45), int(0.015 * SR), 0.5)
    place(y, F.rattle(rng, 0.16, int(j(4, 7)), 2200, 6500, 0.03), int(j(0.05, 0.09) * SR), 0.28)
    place(y, F.clack(rng, j(900, 1400), weight=0.5, t60=0.035, bright=0.5), int(j(0.1, 0.16) * SR), 0.16)
    # boot toe scuffing the wall / knee on the ledge
    sc = F.scrape(rng, j(0.07, 0.11), 500, 5000, rough=0.7)
    place(y, _u(sc), int(j(0.13, 0.2) * SR), 0.3)
    place(y, F.thud(rng, j(110, 150), 0.014, 600), int(j(0.16, 0.22) * SR), 0.3)
    # palms sliding / pushing off the top
    ps = F.scrape(rng, j(0.06, 0.09), 900, 6000, rough=0.4)
    place(y, _u(ps), int(j(0.24, 0.32) * SR), 0.2)
    if high:
        # soft effort: short voiced exhale while pulling up
        br = F.breath(rng, j(0.22, 0.3), "exhale", j(550, 650), j(1100, 1250), 2500, voice=j(0.2, 0.3), f0=j(105, 125))
        place(y, br, int(j(0.07, 0.11) * SR), 0.3)
    return y


SURF = ["concrete", "asphalt", "tile", "metal", "wood", "dirt", "grass", "glass", "water"]
for s in SURF:
    sound(f"foot.{s}.walk", variants=4, cat="footsteps", norm=("short", -25.0, -1.0), q=4,
          desc=f"boot step on {s} (walk)")(lambda rng, v, s=s: footstep(rng, s, False))
    sound(f"foot.{s}.sprint", variants=4, cat="footsteps", norm=("short", -22.0, -1.0), q=4,
          desc=f"boot step on {s} (sprint, gear)")(lambda rng, v, s=s: footstep(rng, s, True))

sound("foot.jump", variants=2, cat="footsteps", norm=("short", -24.0, -1.0), q=4, desc="jump push-off + gear")(lambda r, v: jump(r))
sound("foot.land", variants=3, cat="footsteps", norm=("short", -19.0, -1.0), q=4, desc="landing, both feet + gear")(lambda r, v: land(r, False))
sound("foot.land_heavy", variants=2, cat="footsteps", norm=("short", -16.0, -1.0), q=4, desc="hard landing")(lambda r, v: land(r, True))
sound("foot.slide", variants=2, cat="footsteps", norm=("lufs", -21.0, -1.0), q=4, desc="sprint slide on concrete")(lambda r, v: slide(r))
sound("foot.mantle", variants=3, cat="footsteps", norm=("short", -21.0, -1.0), q=4,
      desc="vault onto a low ledge: gloved hand slaps on stone + gear/cloth rustle + boot scuff")(lambda r, v: mantle(r, False))
sound("foot.mantle_high", variants=2, cat="footsteps", norm=("short", -20.0, -1.0), q=4,
      desc="climb a high ledge (> 1.1 m): hand slaps + gear + soft effort exhale")(lambda r, v: mantle(r, True))
