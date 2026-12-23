"""Weapon handling foley: reloads, pump, bolt, dry fire, draw/holster, ADS, casings, grenade, knife."""
from __future__ import annotations

import numpy as np

from lib import foley as F
from lib.dsp import SR, bp, env_exp, eq, hp, lp, ns, place, white
from lib.registry import sound

MECH = dict(cat="mechanics", norm=("short", -18.0, -1.0), q=5)


def _u(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def _add(a, b, gb=1.0):
    n = max(len(a), len(b))
    y = np.zeros(n)
    y[:len(a)] += a
    y[:len(b)] += gb * b
    return y


def seq(dur, events):
    """events: list of (time_s, signal, gain)."""
    y = np.zeros(ns(dur))
    for at, s, g in events:
        place(y, s, int(at * SR), g)
    return y


def j(rng, a, b):
    return rng.uniform(a, b)


# ---------------------------------------------------------------------------------------- magazines
def mag_out(rng, size=1.0, poly=0.5):
    """size: 1 rifle, 0.8 smg, 0.6 pistol, 1.2 sniper. poly: polymer amount of the magazine."""
    f = 1.0 / size
    ev = [
        (0.0, F.metal(rng, j(rng, 3300, 4200) * f ** 0.3, 6, "plate", 0.015, ms=0.12), 0.45),  # release button
        (j(rng, 0.015, 0.025), F.clack(rng, j(rng, 1100, 1400) * f ** 0.5, weight=0.5, t60=0.03, bright=0.6), 0.8),
        (j(rng, 0.03, 0.04), F.scrape(rng, 0.09 * size, 900, 6000, rough=0.6, res=[(1500 * f ** 0.4, 8, 0.6), (3300 * f ** 0.4, 10, 0.4)]), 0.3),
        (j(rng, 0.05, 0.08), F.rattle(rng, 0.1, 4, 2200, 6000, 0.02), 0.3),  # rounds inside
        (j(rng, 0.0, 0.05), F.cloth(rng, 0.3, 0.5), 0.12),
    ]
    if poly > 0:
        ev.append((j(rng, 0.018, 0.028), F.plastic(rng, j(rng, 900, 1300)), 0.5 * poly))
    return seq(0.55 * size + 0.1, ev)


def mag_in(rng, size=1.0, poly=0.5, slap=True):
    f = 1.0 / size
    t_seat = j(rng, 0.13, 0.17) * size
    ev = [
        (0.0, F.cloth(rng, 0.3, 0.5), 0.1),
        (0.02, F.scrape(rng, t_seat - 0.01, 800, 5500, rough=0.5, res=[(1300 * f ** 0.4, 7, 0.6), (2900 * f ** 0.4, 9, 0.4)],
                        env=np.linspace(0.3, 1.0, ns(t_seat - 0.01)) ** 1.5), 0.28),
        (t_seat, F.clack(rng, j(rng, 1150, 1450) * f ** 0.5, weight=1.0, t60=0.05, bright=0.75, body_f=240 * f ** 0.3), 1.0),
        (t_seat + j(rng, 0.006, 0.01), F.metal(rng, j(rng, 3600, 4400), 6, "plate", 0.03, ms=0.1), 0.5),  # catch
        (t_seat + 0.01, F.rattle(rng, 0.08, 3, 2500, 6500, 0.02), 0.25),
    ]
    if poly > 0:
        ev.append((t_seat, F.plastic(rng, j(rng, 800, 1100)), 0.6 * poly))
    if slap:
        ev.append((t_seat + j(rng, 0.0, 0.004), F.thud(rng, j(rng, 150, 190), 0.015, 900), 0.6))
    return seq(t_seat + 0.35, ev)


def charging_handle(rng, size=1.0):
    """AR/SMG: grab, pull back against the spring, release -> bolt slams home."""
    f = 1.0 / size
    pull = j(rng, 0.12, 0.16) * size
    t_rel = 0.03 + pull + j(rng, 0.03, 0.06)
    tension = np.linspace(0.4, 1.0, ns(pull)) ** 2
    ev = [
        (0.0, F.plastic(rng, j(rng, 1500, 2000)), 0.35),
        (0.03, F.scrape(rng, pull, 1200, 7000, rough=0.7, res=[(2100 * f ** 0.4, 6, 0.5), (4300 * f ** 0.4, 9, 0.4)], env=tension), 0.32),
        (0.03 + pull, F.metal(rng, j(rng, 2600, 3200), 6, "plate", 0.03, ms=0.12), 0.5),  # stop at rear
        (t_rel, F.clack(rng, j(rng, 1400, 1700) * f ** 0.5, weight=0.85, t60=0.07, bright=0.85, body_f=280 * f ** 0.3), 1.0),
        (t_rel + 0.002, F.spring(rng, j(rng, 950, 1150) * f ** 0.4, 0.08), 0.18),
        (t_rel + 0.004, F.rattle(rng, 0.06, 3, 2500, 6500, 0.025), 0.3),
        (t_rel + j(rng, 0.03, 0.05), F.metal(rng, j(rng, 3000, 3600), 5, "plate", 0.02, ms=0.1), 0.35),  # handle latch
    ]
    return seq(t_rel + 0.35, ev)


def slide_release(rng):
    """Pistol: slide stop pressed -> slide slams forward."""
    ev = [
        (0.0, F.metal(rng, j(rng, 3500, 4200), 5, "plate", 0.012, ms=0.1), 0.4),
        (j(rng, 0.008, 0.014), F.scrape(rng, 0.025, 1500, 8000, rough=0.8), 0.35),
        (j(rng, 0.03, 0.036), F.clack(rng, j(rng, 2100, 2500), weight=0.6, t60=0.06, bright=0.9, body_f=360), 1.0),
        (0.04, F.rattle(rng, 0.04, 2, 3500, 7000, 0.02), 0.25),
    ]
    return seq(0.4, ev)


# ---------------------------------------------------------------------------------------- shotgun
def pump(rng):
    back = j(rng, 0.07, 0.09)
    gap = j(rng, 0.1, 0.14)
    ev = [
        (0.0, F.scrape(rng, back, 500, 4500, rough=0.6, res=[(900, 5, 0.6), (2100, 7, 0.4)]), 0.55),
        (back, F.clack(rng, j(rng, 850, 1050), weight=1.0, t60=0.06, bright=0.7, body_f=j(rng, 170, 210)), 1.0),
        (back + 0.004, F.rattle(rng, 0.05, 3, 1800, 5000, 0.03), 0.3),
        (back + 0.02, F.whoosh(rng, 0.12, 900, 2500, 1.5, 0.3), 0.12),  # hull ejected
        (back + gap - 0.08, F.scrape(rng, 0.08, 600, 5000, rough=0.6, res=[(1100, 5, 0.6), (2500, 7, 0.4)]), 0.5),
        (back + gap, F.clack(rng, j(rng, 1300, 1600), weight=0.8, t60=0.07, bright=0.85, body_f=j(rng, 230, 270)), 1.0),
        (back + gap + 0.004, F.rattle(rng, 0.05, 3, 2500, 6000, 0.03), 0.3),
    ]
    return seq(back + gap + 0.4, ev)


def shell_in(rng):
    t = j(rng, 0.05, 0.07)
    ev = [
        (0.0, F.cloth(rng, 0.18, 0.4), 0.15),
        (0.01, F.scrape(rng, t, 900, 5000, rough=0.4, res=[(1700, 6, 0.6)]), 0.4),  # brass/plastic into the port
        (t, F.plastic(rng, j(rng, 900, 1200), t60=0.03), 0.6),
        (t + 0.004, F.metal(rng, j(rng, 2800, 3400), 6, "plate", 0.035, ms=0.15), 0.8),  # shell latch
        (t + 0.006, F.thud(rng, j(rng, 260, 320), 0.012, 1200), 0.45),  # spring compress
    ]
    return seq(t + 0.25, ev)


# ---------------------------------------------------------------------------------------- sniper bolt
def bolt_open(rng):
    pull = j(rng, 0.11, 0.14)
    ev = [
        (0.0, F.metal(rng, j(rng, 2300, 2700), 7, "plate", 0.05, ms=0.2), 0.75),  # lift: cam click
        (0.004, F.thud(rng, 300, 0.01, 1500), 0.3),
        (j(rng, 0.05, 0.07), F.scrape(rng, pull, 1000, 7000, rough=0.5, res=[(1900, 8, 0.6), (3700, 10, 0.5)],
                                     env=np.sin(np.linspace(0.2, np.pi * 0.9, ns(pull)))), 0.55),
        (0.065 + pull, F.clack(rng, j(rng, 1700, 2000), weight=0.5, t60=0.06, bright=0.85, body_f=320), 0.85),  # rear stop
    ]
    return seq(0.065 + pull + 0.3, ev)


def bolt_close(rng):
    push = j(rng, 0.1, 0.13)
    ev = [
        (0.0, F.scrape(rng, push, 900, 6500, rough=0.5, res=[(1700, 8, 0.6), (3400, 10, 0.5)],
                       env=np.linspace(0.4, 1.0, ns(push))), 0.55),
        (push, F.clack(rng, j(rng, 1250, 1500), weight=0.9, t60=0.07, bright=0.75, body_f=250), 1.0),  # chambers round
        (push + j(rng, 0.07, 0.1), F.metal(rng, j(rng, 2100, 2500), 7, "plate", 0.06, ms=0.2), 0.8),  # handle down lock
        (push + 0.08, F.rattle(rng, 0.05, 2, 2500, 6000, 0.02), 0.2),
    ]
    return seq(push + 0.4, ev)


def bolt_cycle(rng):
    a = bolt_open(rng)
    b = bolt_close(rng)
    gap = j(rng, 0.05, 0.09)
    y = np.zeros(len(a) + len(b))
    place(y, a, 0, 1.0)
    place(y, b, ns(len(a) / SR - 0.25 + gap), 1.0)
    return y


# ---------------------------------------------------------------------------------------- misc weapon
def dryfire(rng, pistol=False):
    f0 = j(rng, 3800, 4600) if pistol else j(rng, 3000, 3600)
    ev = [
        (0.0, F.plastic(rng, j(rng, 1800, 2400), t60=0.015), 0.35),  # trigger
        (j(rng, 0.004, 0.008), F.metal(rng, f0, 7, "plate", 0.03, ms=0.12), 1.0),  # hammer/striker
        (j(rng, 0.006, 0.01), F.thud(rng, 400, 0.006, 2000), 0.2),
    ]
    return seq(0.15, ev)


def draw(rng, kind="rifle"):
    if kind == "rifle":
        dur = j(rng, 0.45, 0.55)
        ev = [
            (0.0, F.cloth(rng, dur * 0.8, 1.0, bright=0.6), 0.55),
            (j(rng, 0.05, 0.12), F.rattle(rng, 0.25, 5, 2500, 7000, 0.03), 0.4),  # sling swivels
            (dur * 0.55, F.plastic(rng, j(rng, 700, 900), t60=0.03), 0.5),  # hand on grip
            (dur * 0.55 + 0.01, F.thud(rng, j(rng, 150, 200), 0.02, 800), 0.4),
            (dur * 0.6, F.metal(rng, j(rng, 2200, 2800), 6, "plate", 0.05, ms=0.2), 0.35),
        ]
        return seq(dur + 0.3, ev)
    if kind == "pistol":
        dur = j(rng, 0.32, 0.4)
        ev = [
            (0.0, F.scrape(rng, 0.14, 300, 3000, rough=0.3), 0.45),  # out of the holster
            (0.0, F.cloth(rng, dur * 0.7, 0.6), 0.35),
            (0.15, F.plastic(rng, j(rng, 1000, 1300), t60=0.02), 0.4),
            (0.17, F.metal(rng, j(rng, 3000, 3600), 5, "plate", 0.03, ms=0.12), 0.35),
        ]
        return seq(dur + 0.25, ev)
    # holster
    dur = j(rng, 0.3, 0.38)
    ev = [
        (0.0, F.cloth(rng, dur, 0.7), 0.5),
        (dur * 0.6, F.thud(rng, j(rng, 130, 170), 0.025, 700), 0.45),
        (dur * 0.6, F.rattle(rng, 0.12, 3, 2500, 6000, 0.025), 0.25),
    ]
    return seq(dur + 0.25, ev)


def ads(rng, into=True, scope=False):
    dur = j(rng, 0.18, 0.24)
    t = np.arange(ns(dur)) / SR
    shape = (1 - np.exp(-t / 0.012)) * np.exp(-t / (dur * 0.28)) if into else (1 - np.exp(-t / 0.02)) * np.exp(-t / (dur * 0.22))
    ev = [(0.0, F.cloth(rng, dur, 0.8, bright=0.55, shape=shape / np.max(shape)), 0.8)]
    if into:
        ev.append((dur * 0.55, F.plastic(rng, j(rng, 600, 800), t60=0.02), 0.25))  # cheek weld
        ev.append((dur * 0.5, F.rattle(rng, 0.08, 2, 3000, 7000, 0.015), 0.15))
    if scope:
        ev.append((dur * 0.4, F.metal(rng, j(rng, 1700, 2100), 5, "tube", 0.04, ms=0.25), 0.18))
    return seq(dur + 0.15, ev)


def firemode(rng):
    a = F.metal(rng, j(rng, 3200, 3800), 6, "plate", 0.02, ms=0.1)
    b = F.plastic(rng, j(rng, 1500, 1900), t60=0.015)
    return seq(0.15, [(0.0, b, 0.5), (0.002, a, 1.0), (0.045, a * 0.6, 0.6)])


def hold_breath(rng):
    y = F.breath(rng, 0.42, "inhale", 450, 1300, 2600) * 0.9
    return seq(0.6, [(0.0, y, 1.0)])


# ---------------------------------------------------------------------------------------- casings
def casing(rng, kind="rifle"):
    if kind == "shell":
        f_lo, f_hi, t60, n_b = 700, 1400, 0.03, 3
    elif kind == "pistol":
        f_lo, f_hi, t60, n_b = 5200, 7600, 0.12, 4
    elif kind == "sniper":
        f_lo, f_hi, t60, n_b = 2600, 3600, 0.22, 4
    else:
        f_lo, f_hi, t60, n_b = 3600, 5200, 0.16, 4
    f0 = j(rng, f_lo, f_hi)
    y = np.zeros(ns(1.0))
    at, amp, gap = 0.0, 1.0, j(rng, 0.09, 0.15)
    for i in range(n_b):
        if kind == "shell":
            hit = _add(F.plastic(rng, f0 * j(rng, 0.9, 1.1), t60=t60) * 0.8, F.metal(rng, j(rng, 3500, 4500), 5, "tube", 0.04, ms=0.1), 0.35)
        else:
            hit = F.metal(rng, f0 * j(rng, 0.97, 1.03), 6, "tube", t60 * (0.6 + 0.4 * amp), tilt=0.3, ms=0.08, jitter=0.01)
            hit = _add(hit, F.thud(rng, 900, 0.004, 3000), 0.15)  # concrete contact
        place(y, hit, int(at * SR), amp)
        at += gap
        gap *= j(rng, 0.45, 0.65)
        amp *= j(rng, 0.45, 0.6)
    # short roll / settle
    roll = F.grains(rng, 0.15, 120, 2500, 9000, (0.2, 0.8), decay_curve=lambda t: np.exp(-t / 0.06))
    place(y, roll, int(at * SR), 0.15)
    return y


def casing_tink(rng, kind="rifle"):
    """A single casing bounce (the runtime triggers one per physical bounce reported by the FX system)."""
    y = np.zeros(ns(0.35))
    if kind == "shell":
        hit = _add(F.plastic(rng, j(rng, 700, 1400), t60=0.03) * 0.8, F.metal(rng, j(rng, 3500, 4500), 5, "tube", 0.04, ms=0.1), 0.35)
        hit = _add(hit, F.thud(rng, 500, 0.006, 2500), 0.3)
    else:
        f_lo, f_hi, t60 = {"pistol": (5200, 7600, 0.1), "rifle": (3600, 5200, 0.14)}[kind]
        hit = F.metal(rng, j(rng, f_lo, f_hi), 6, "tube", t60 * j(rng, 0.7, 1.0), tilt=0.3, ms=0.08, jitter=0.01)
        hit = _add(hit, F.thud(rng, 900, 0.004, 3000), 0.15)
    place(y, hit, 0, 1.0)
    return y


def exhale(rng):
    y = F.breath(rng, 0.7, "exhale", 520, 1150, 2500, voice=0.08, f0=105) * 0.8
    return seq(0.9, [(0.0, y, 1.0)])


# ---------------------------------------------------------------------------------------- grenade
def grenade_pin(rng):
    ev = [
        (0.0, F.cloth(rng, 0.2, 0.5), 0.2),
        (0.03, F.scrape(rng, 0.07, 2000, 9000, rough=0.7, res=[(3600, 10, 0.6)]), 0.45),  # ring over the pin
        (0.1, F.metal(rng, j(rng, 3300, 3900), 7, "plate", 0.06, tilt=0.5, ms=0.1), 0.85),  # pin out: ting
        (0.11, F.rattle(rng, 0.06, 2, 4000, 8000, 0.04), 0.3),
    ]
    return seq(0.5, ev)


def grenade_throw(rng):
    ev = [
        (0.0, F.whoosh(rng, 0.32, 350, 1800, 1.2, 0.55, bright=0.6), 0.8),
        (0.0, F.cloth(rng, 0.35, 0.9), 0.4),
        (j(rng, 0.2, 0.24), F.metal(rng, j(rng, 2200, 2700), 7, "plate", 0.1, tilt=0.4, ms=0.1), 0.3),  # spoon flies
    ]
    return seq(0.75, ev)


def grenade_bounce(rng):
    ev = [
        (0.0, F.metal(rng, j(rng, 950, 1350), 8, "plate", 0.09, tilt=0.6, ms=0.5, bright=0.6), 1.0),
        (0.0, F.thud(rng, j(rng, 160, 220), 0.012, 1200), 0.45),
        (0.0, F.grains(rng, 0.08, 400, 1500, 8000, (0.2, 1.0), decay_curve=lambda t: np.exp(-t / 0.02)), 0.25),
    ]
    if rng.random() < 0.6:  # little second hop/roll
        ev.append((j(rng, 0.08, 0.14), F.metal(rng, j(rng, 1100, 1400), 6, "plate", 0.05, ms=0.4, bright=0.5), 0.3))
    return seq(0.45, ev)


# ---------------------------------------------------------------------------------------- knife
def knife_swing(rng):
    return seq(0.4, [(0.0, F.whoosh(rng, 0.22, 900, 4200, 1.6, 0.45, bright=0.9), 1.0),
                     (0.0, F.cloth(rng, 0.25, 0.8), 0.35)])


def knife_hit(rng):
    th = F.thud(rng, j(rng, 100, 130), 0.03, 500)
    slap = _u(bp(white(ns(0.05), rng), 700, 2500) * env_exp(ns(0.05), 0.007))
    return seq(0.35, [(0.0, th, 1.0), (0.0, slap, 0.45), (0.0, F.cloth(rng, 0.15, 1.0), 0.3)])


def knife_hit_world(rng):
    return seq(0.45, [(0.0, F.metal(rng, j(rng, 2600, 3400), 7, "plate", 0.05, ms=0.1), 0.8),
                      (0.0, F.scrape(rng, 0.06, 2000, 9000, rough=0.9), 0.5),
                      (0.0, F.grains(rng, 0.1, 500, 1500, 7000, decay_curve=lambda t: np.exp(-t / 0.03)), 0.3)])


# ---------------------------------------------------------------------------------------- registry
def reg(name, fn, variants=2, aliases=(), desc="", **kw):
    opts = dict(MECH)
    opts.update(kw)
    sound(name, variants=variants, aliases=aliases, desc=desc, **opts)(fn)


reg("toro_ar.mag_out", lambda r, v: mag_out(r, 1.0, 0.6), aliases=("ar_mag_out",), desc="AR magazine out")
reg("toro_ar.mag_in", lambda r, v: mag_in(r, 1.0, 0.6), aliases=("ar_mag_in",), desc="AR magazine in + seat")
reg("toro_ar.bolt", lambda r, v: charging_handle(r, 1.0), aliases=("ar_bolt",), desc="AR charging handle")
reg("chispa_smg.mag_out", lambda r, v: mag_out(r, 0.8, 0.3), aliases=("smg_mag_out",))
reg("chispa_smg.mag_in", lambda r, v: mag_in(r, 0.8, 0.3), aliases=("smg_mag_in",))
reg("chispa_smg.bolt", lambda r, v: charging_handle(r, 0.85), aliases=("smg_bolt",))
reg("bravo_pistol.mag_out", lambda r, v: mag_out(r, 0.6, 0.0), aliases=("pistol_mag_out",))
reg("bravo_pistol.mag_in", lambda r, v: mag_in(r, 0.6, 0.0, slap=True), aliases=("pistol_mag_in",))
reg("bravo_pistol.slide", lambda r, v: slide_release(r), aliases=("pistol_slide",), desc="pistol slide release")
reg("trueno_sg.pump", lambda r, v: pump(r), variants=3, aliases=("sg_pump",), desc="pump action back+forward")
reg("trueno_sg.shell_in", lambda r, v: shell_in(r), variants=4, aliases=("sg_shell_in",))
reg("halcon_sr.bolt", lambda r, v: bolt_cycle(r), aliases=("sr_bolt",), desc="full bolt cycle after a shot")
reg("halcon_sr.bolt_open", lambda r, v: bolt_open(r), variants=1)
reg("halcon_sr.bolt_close", lambda r, v: bolt_close(r), variants=1)
reg("halcon_sr.mag_out", lambda r, v: mag_out(r, 1.2, 0.2), aliases=("sr_mag_out",))
reg("halcon_sr.mag_in", lambda r, v: mag_in(r, 1.2, 0.2), aliases=("sr_mag_in",))
reg("wpn.dryfire", lambda r, v: dryfire(r, False), aliases=("dryfire_rifle",), norm=("short", -22.0, -1.0))
reg("wpn.dryfire_pistol", lambda r, v: dryfire(r, True), aliases=("dryfire_pistol",), norm=("short", -22.0, -1.0))
reg("wpn.draw_rifle", lambda r, v: draw(r, "rifle"), variants=3, aliases=("draw_rifle", "wpn.switch"), desc="weapon switch / raise (cloth + metal)")
reg("wpn.draw_pistol", lambda r, v: draw(r, "pistol"), variants=2, aliases=("draw_pistol",))
reg("wpn.holster", lambda r, v: draw(r, "holster"), variants=2, aliases=("holster",))
reg("wpn.ads_in", lambda r, v: ads(r, True), variants=3, aliases=("ads_in",), norm=("short", -24.0, -1.0))
reg("wpn.ads_out", lambda r, v: ads(r, False), variants=3, aliases=("ads_out",), norm=("short", -26.0, -1.0))
reg("wpn.scope_in", lambda r, v: ads(r, True, True), variants=2, aliases=("scope_in",), norm=("short", -24.0, -1.0))
reg("wpn.firemode", lambda r, v: firemode(r), variants=1, aliases=("firemode",), norm=("short", -22.0, -1.0))
reg("wpn.hold_breath", lambda r, v: hold_breath(r), variants=1, aliases=("hold_breath",), norm=("short", -24.0, -1.0))
reg("casing.pistol", lambda r, v: casing(r, "pistol"), variants=4, norm=("short", -26.0, -1.0), desc="9mm/.45 brass on concrete")
reg("casing.rifle", lambda r, v: casing(r, "rifle"), variants=4, norm=("short", -26.0, -1.0))
reg("casing.sniper", lambda r, v: casing(r, "sniper"), variants=3, norm=("short", -25.0, -1.0))
reg("casing.shell", lambda r, v: casing(r, "shell"), variants=3, norm=("short", -26.0, -1.0), desc="12ga hull")
reg("casing.tink_rifle", lambda r, v: casing_tink(r, "rifle"), variants=4, norm=("short", -24.0, -1.0), desc="single brass bounce (per FX bounce event)")
reg("casing.tink_pistol", lambda r, v: casing_tink(r, "pistol"), variants=4, norm=("short", -25.0, -1.0), desc="single pistol brass bounce")
reg("casing.tink_shell", lambda r, v: casing_tink(r, "shell"), variants=3, norm=("short", -25.0, -1.0), desc="single shotgun hull bounce")
reg("wpn.exhale", lambda r, v: exhale(r), variants=1, norm=("short", -26.0, -1.0), desc="release held breath")
reg("grenade.pin", lambda r, v: grenade_pin(r), variants=2, aliases=("grenade_pin",))
reg("grenade.throw", lambda r, v: grenade_throw(r), variants=2, aliases=("grenade_throw",))
reg("grenade.bounce", lambda r, v: grenade_bounce(r), variants=4, aliases=("grenade_bounce",), norm=("short", -16.0, -1.0))
reg("melee.swing", lambda r, v: knife_swing(r), variants=3, aliases=("knife_swing",))
reg("melee.hit", lambda r, v: knife_hit(r), variants=2, aliases=("knife_hit",), norm=("short", -16.0, -1.0))
reg("melee.hit_world", lambda r, v: knife_hit_world(r), variants=2, aliases=("knife_hit_world",), norm=("short", -16.0, -1.0))
