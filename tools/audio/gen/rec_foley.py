"""Foley grabado (CC0, ver sources.py): vainas, pisadas por superficie y velocidad, aterrizajes.

  casing.<pistol|rifle|sniper>        caída completa de una vaina real sobre hormigón (BigSoundBank)
  casing.tink_<pistol|rifle>[_x]      un solo rebote (el FX avisa de cada rebote); _x = superficie:
                                      (nada) duro, _metal, _soft (tierra / hierba), _wood
  foot.<superficie>.<walk|sprint>     pasos aislados de tomas largas (BigSoundBank, OpenGameArt, Kenney);
                                      superficies nuevas: cobble (adoquín), gravel (grava)
  foot.land / foot.land_heavy         aterrizajes reales con los dos pies (hormigón, madera)
Los cartuchos de escopeta (plástico) no tienen grabación libre fiable: siguen sintéticos. Las pisadas sobre metal y
vidrio son híbridas (paso real + chapa / vidrio real). Al correr se añade un poco de equipo (sintético).
"""
from __future__ import annotations

import functools

import numpy as np

from lib import foley as F
from lib import rec
from lib.dsp import SR, eq, hp, lp, ns, place
from lib.registry import sound

KI = "kenney_impact-sounds"
FZ = "oga_fantozzi_steps"


@functools.lru_cache(maxsize=None)
def _src(key):
    pid, name = key.split(":", 1)
    x = rec.bsb(name, mono=True) if pid == "bsb" else rec.load(pid, name, mono=True)
    x = hp(x - np.mean(x), 30.0, 2)
    return x / (np.max(np.abs(x)) + 1e-12)


@functools.lru_cache(maxsize=None)
def _events(key, gap, dur, thr=-24.0):
    return tuple(rec.events(_src(key), thresh_db=thr, min_gap=gap, dur=dur, spread_db=6.0))


def _pick(keys, v, nvar, gap, dur, salt=0):
    """Event number v (of nvar) spread evenly over the pooled events of several takes."""
    pool = []
    for k in keys:
        pool.extend(_events(k, gap, dur))
    if not pool:
        raise rec.MissingSource(",".join(keys))
    i = int((v + 0.5) / nvar * len(pool) + salt) % len(pool)
    return pool[i].copy()


def _u(x):
    return x / (np.max(np.abs(x)) + 1e-12)


def _mix(n, *parts):
    y = np.zeros(n)
    for at, s, g in parts:
        place(y, s, int(at * SR), g)
    return y


# ------------------------------------------------------------------------------------------------ casings
CAS = {"pistol": ["1355", "1356", "1357", "1358", "1359", "1360"],
       "rifle": ["1361", "1362", "1363", "1364", "1365", "1366"],
       "sniper": ["1367", "1368", "1369", "1370", "1371"]}


def casing_drop(rng, v, kind):
    sid = CAS[kind][v % len(CAS[kind])]
    x = _src(f"bsb:{sid}")
    on = rec.onsets(x, thresh_db=-30, min_gap=0.02, hp_f=1000)
    o = on[0] if on else 0
    y = rec.cut(x, o, min(1.2, len(x) / SR - o / SR), pre=0.002, fade_out=0.08)
    return rec.denoise_gate(y, -58.0)


def casing_tink(rng, v, kind, surf):
    """One bounce: the first impact of a real drop (or the 2nd for more variety), shaped per surface."""
    ids = CAS[kind]
    sid = ids[v % len(ids)]
    x = _src(f"bsb:{sid}")
    on = rec.onsets(x, thresh_db=-30, min_gap=0.025, hp_f=1000)
    k = 0 if v < len(ids) else min(1, len(on) - 1)
    o = on[k] if on else 0
    nxt = on[k + 1] if len(on) > k + 1 else o + int(0.2 * SR)
    dur = min(0.18, max(0.04, (nxt - o) / SR - 0.003))
    y = rec.cut(x, o, dur + 0.06, pre=0.001, hold=dur, tau=0.02, fade_out=0.02)
    if surf == "metal":  # ringing floor / plate under the brass
        y = _mix(len(y) + ns(0.08), (0.0, y, 1.0), (0.0, _u(F.metal(rng, rng.uniform(1300, 1900), 6, "plate", 0.09, ms=0.25)), 0.3))
    elif surf == "soft":  # earth / grass: the ring is damped, little thud
        y = lp(y, 3200, 2) * np.exp(-np.arange(len(y)) / (0.03 * SR))
        y = _mix(len(y), (0.0, y, 0.6), (0.0, F.thud(rng, 260, 0.01, 1500), 0.4))
    elif surf == "wood":
        y = _mix(len(y), (0.0, lp(y, 6500, 2), 1.0), (0.0, F.thud(rng, 420, 0.012, 2500), 0.35))
    return y


# ------------------------------------------------------------------------------------------------ footsteps
# walk: brisk walking takes; sprint: running takes. (key list, min gap between steps, step length)
STEPS = {
    "concrete": {"walk": [f"{KI}:footstep_concrete_00{i}.ogg" for i in range(5)] + ["bsb:1318"],
                 "sprint": ["bsb:1319", "bsb:0514"]},
    "asphalt": {"walk": ["bsb:1318", f"{KI}:footstep_concrete_002.ogg", f"{KI}:footstep_concrete_004.ogg"],
                "sprint": ["bsb:0514", "bsb:1319"]},
    "tile": {"walk": [f"{FZ}:Fantozzi-Stone{s}{i}.flac" for s in "LR" for i in (1, 2, 3)] + ["bsb:0606"],
             "sprint": ["bsb:0606", f"{FZ}:Fantozzi-StoneL1.flac", f"{FZ}:Fantozzi-StoneR2.flac"]},
    "cobble": {"walk": ["bsb:0606"] + [f"{FZ}:Fantozzi-Stone{s}{i}.flac" for s in "LR" for i in (1, 2, 3)],
               "sprint": ["bsb:0606", "bsb:1319"]},
    "wood": {"walk": [f"{KI}:footstep_wood_00{i}.ogg" for i in range(5)] + ["bsb:0165", "bsb:1516"],
             "sprint": ["bsb:1515", "bsb:1517", "bsb:1518"]},
    "grass": {"walk": [f"{KI}:footstep_grass_00{i}.ogg" for i in range(5)] + ["bsb:0854"],
              "sprint": ["bsb:1254"]},
    "dirt": {"walk": [f"{FZ}:Fantozzi-Sand{s}{i}.flac" for s in "LR" for i in (1, 2, 3)] + ["bsb:0085"],
             "sprint": ["bsb:3216", "bsb:0510"]},
    "gravel": {"walk": ["bsb:0510", "bsb:1117", "bsb:0085"], "sprint": ["bsb:3216", "bsb:1117"]},
    "water": {"walk": ["bsb:0690"], "sprint": ["bsb:0690"]},
    "metal": {"walk": [f"{KI}:footstep_concrete_00{i}.ogg" for i in range(5)], "sprint": ["bsb:0514", "bsb:1319"]},
    "glass": {"walk": [f"{KI}:footstep_concrete_00{i}.ogg" for i in range(5)] + ["bsb:1318"],
              "sprint": ["bsb:0514", "bsb:1319"]},
}
NVAR = 6


def _plate(rng, v):
    """Thin metal floor answering the step (real plate impact, darker)."""
    x = _src(f"{KI}:impactPlate_light_00{v % 5}.ogg")
    on = rec.onsets(x, thresh_db=-30, min_gap=0.05)
    y = rec.cut(x, on[0] if on else 0, 0.35, fade_out=0.08)
    return lp(rec.resample_pitch(y, rng.uniform(0.7, 0.85)), 4500, 2)


def _glass_crunch(rng, v):
    x = _src(f"bsb:{['2039', '2040', '2041', '2042', '2043', '2044', '2045'][v % 7]}")
    ev = rec.events(x, thresh_db=-30, min_gap=0.05, dur=0.12, spread_db=12)
    y = ev[(v * 3) % len(ev)] if ev else x[:ns(0.1)]
    return hp(y, 1500, 2)


def footstep(rng, v, surf, sprint):
    gap, dur = (0.15, 0.17) if sprint else (0.25, 0.30)
    keys = STEPS[surf]["sprint" if sprint else "walk"]
    y = _pick(keys, v, NVAR, gap, dur, salt=7 if surf in ("asphalt", "cobble") else 0)
    # the onset may fire on a little scuff before the real footfall: start 12 ms before the loudest 5 ms
    e = np.convolve(y * y, np.ones(ns(0.005)), "same")
    k = int(np.argmax(e))
    if k > ns(0.035) and len(y) - k > ns(0.07):
        y = y[k - ns(0.012):].copy()
        y[:ns(0.004)] *= np.linspace(0, 1, ns(0.004))
    fo = min(len(y) // 3, ns(0.04))
    y[-fo:] *= np.linspace(1, 0, fo) ** 2
    y = rec.resample_pitch(y, rng.uniform(0.97, 1.03))
    if surf == "asphalt":  # softer, a little grit
        y = eq(eq(y, "highshelf", 5000, 0.7, -4.0), "peak", 180, 1.0, 1.5)
        g = F.grains(rng, 0.08, 900, 2500, 9000, (0.2, 0.6), decay_curve=lambda t: np.exp(-t / 0.02))
        y = _mix(len(y), (0.0, y, 1.0), (0.0, _u(g), 0.08))
    elif surf == "cobble":  # stone setts: harder, uneven, a bit of grit in the joints
        y = eq(y, "peak", 2500, 1.0, 2.0)
        g = F.grains(rng, 0.06, 1200, 2000, 9000, (0.2, 0.5), decay_curve=lambda t: np.exp(-t / 0.015))
        y = _mix(len(y), (0.0, y, 1.0), (0.004, _u(g), 0.1))
    elif surf == "metal":
        y = hp(_mix(len(y) + ns(0.25), (0.0, y, 0.8), (0.002, _plate(rng, v), 0.55 if not sprint else 0.7)), 70, 2)
    elif surf == "glass":
        y = _mix(len(y) + ns(0.1), (0.0, y, 0.85), (0.004, _glass_crunch(rng, v), 0.4))
    elif surf == "dirt":
        y = eq(y, "highshelf", 7000, 0.7, -2.0)
    if sprint:  # webbing / magazines / sling on the run
        y = _mix(len(y), (0.0, y, 1.0), (0.01, F.rattle(rng, 0.12, 4, 2500, 7000, 0.025), 0.05),
                 (0.0, F.cloth(rng, 0.18, 0.8), 0.05))
    return y


# ------------------------------------------------------------------------------------------------ landings
LAND = [("1836", 0.38, 0.75), ("1835", 0.95, 1.35), ("1842", 0.6, 0.98), ("1841", 0.56, 0.95)]


def land(rng, v, heavy):
    sid, t0, t1 = LAND[v % len(LAND)]
    x = _src(f"bsb:{sid}")
    y = x[int(t0 * SR):int(t1 * SR)].copy()
    y[:ns(0.003)] *= np.linspace(0, 1, ns(0.003))
    y[-ns(0.05):] *= np.linspace(1, 0, ns(0.05)) ** 2
    if heavy:
        y = rec.resample_pitch(y, 0.86)
        y = eq(y, "lowshelf", 160, 0.7, 3.0)
    on = int(np.argmax(np.abs(y)))
    n = len(y) + ns(0.3)
    return _mix(n, (0.0, y, 1.0),
                (on / SR + 0.01, F.rattle(rng, 0.2 if heavy else 0.14, 6 if heavy else 4, 2200, 6500, 0.03), 0.08 if heavy else 0.05),
                (on / SR, F.cloth(rng, 0.3, 1.0), 0.06))


def _avail():
    need_bsb = ["1318", "1319", "0514", "0510", "1117", "0085", "3216", "1515", "1516", "1517", "1518", "0165", "0606",
                "1254", "0854", "0690", "1835", "1836", "1841", "1842", "2039", "2045"] + sum(CAS.values(), [])
    return (rec.has_bsb(*need_bsb) and rec.available(KI, "footstep_concrete_000.ogg", "impactPlate_light_000.ogg")
            and rec.available(FZ, "Fantozzi-StoneL1.flac", "Fantozzi-SandL1.flac"))


def _register():
    for kind, nv, lufs in (("pistol", 4, -26.0), ("rifle", 4, -26.0), ("sniper", 3, -25.0)):
        sound(f"casing.{kind}", variants=nv, cat="mechanics", norm=("short", lufs, -1.0), q=5,
              desc=f"real {kind} brass falling on concrete")(lambda r, v, k=kind: casing_drop(r, v, k))
    for kind, lufs in (("pistol", -25.0), ("rifle", -24.0)):
        for surf, suf, nv in (("hard", "", 6), ("metal", "_metal", 3), ("soft", "_soft", 3), ("wood", "_wood", 3)):
            sound(f"casing.tink_{kind}{suf}", variants=nv, cat="mechanics",
                  norm=("short", lufs - (4.0 if surf == "soft" else 0.0), -1.0), q=5,
                  desc=f"single brass bounce ({surf})")(lambda r, v, k=kind, s=surf: casing_tink(r, v, k, s))
    for s in STEPS:
        sound(f"foot.{s}.walk", variants=NVAR, cat="footsteps", norm=("short", -25.0, -1.0), q=4,
              desc=f"recorded step on {s} (walk)")(lambda r, v, s=s: footstep(r, v, s, False))
        sound(f"foot.{s}.sprint", variants=NVAR, cat="footsteps", norm=("short", -22.0, -1.0), q=4,
              desc=f"recorded step on {s} (run)")(lambda r, v, s=s: footstep(r, v, s, True))
    sound("foot.land", variants=3, cat="footsteps", norm=("short", -19.0, -1.0), q=4,
          desc="recorded two-feet landing")(lambda r, v: land(r, v, False))
    sound("foot.land_heavy", variants=2, cat="footsteps", norm=("short", -16.0, -1.0), q=4,
          desc="recorded hard landing (pitched)")(lambda r, v: land(r, v + 1, True))


if _avail():
    _register()
