"""Gunshots: close/first-person layer, exterior + interior tails, distant layer.

Close layer anatomy (all synthesized, per round-robin variant):
  crack     Friedlander blast wave (+ ground bounce 3.5 ms later)  -> the transient
  snap      very short bright noise burst                           -> sizzle of the report
  blast_hi  bright noise, fast decay                                -> expanding gas 'tsch'
  blast_mid band-passed noise, slower decay                         -> the 'BANG' (main energy)
  thump     low-passed noise                                        -> weight (noise, not a tone)
  body      short pitched sweep                                     -> chest punch sweetener
  sub       short low sweep                                         -> headphone low end sweetener
  ER        early reflections (ground, nearby walls), L/R different -> width, realism
  mech      action cycling (bolt carrier, slide, open bolt), added after the drive stage
Tails = shot excitation convolved with procedural street / room IRs.
Far   = air-absorbed report + rolling urban echoes.
"""
from __future__ import annotations

import numpy as np

from lib import foley as F
from lib.dsp import (SR, bp, conv, env_exp, eq, fit, friedlander, glide_exp, hp, limiter, lp, ns,
                     phase_from_freq, place, sat, undb, white)
from lib.ir import distant_ir, room_ir, street_ir
from lib.registry import sound

W = {
    "toro_ar": dict(
        crack_t=0.0004, crack=1.0, snap=0.45, snap_tau=0.001,
        bhi=0.85, bhi_tau=0.007, bhi_lp=8500,
        bmid=1.0, bmid_tau=0.026, bmid_band=(200, 3500), presence=(2200, 3.0), mud=(450, -2.0),
        body=0.32, body_f=(185, 75), body_tau=0.025,
        thump=0.45, thump_lp=320, thump_tau=0.025,
        sub=0.22, sub_f=(86, 42), sub_tau=0.045,
        er=0.3, drive=11.0, dur=0.55, mech="ar", mech_gain=0.2, pitch_var=0.03,
        tail=dict(width=11.0, rt60=1.45, dur=2.3, lufs=-19.0), tail_in=dict(rt60=0.55, dur=1.1, lufs=-18.0),
        far=dict(lpf=3000, rt60=2.4, dur=3.0, direct=1.0, pop=(800, 5.0)),
        aliases=("toro_fire",), tail_alias=("rifle_tail",), far_alias=("toro_far",),
    ),
    "chispa_smg": dict(
        crack_t=0.0003, crack=0.9, snap=0.55, snap_tau=0.0009,
        bhi=0.85, bhi_tau=0.0055, bhi_lp=9500,
        bmid=1.0, bmid_tau=0.016, bmid_band=(260, 4200), presence=(3000, 4.0), mud=(400, -3.0),
        body=0.25, body_f=(215, 98), body_tau=0.02,
        thump=0.32, thump_lp=380, thump_tau=0.018,
        sub=0.12, sub_f=(98, 55), sub_tau=0.035,
        er=0.3, drive=10.5, dur=0.4, mech="smg", mech_gain=0.24, pitch_var=0.035,
        tail=dict(width=11.0, rt60=1.2, dur=1.8, lufs=-21.0), tail_in=dict(rt60=0.45, dur=0.9, lufs=-20.0),
        far=dict(lpf=3400, rt60=2.0, dur=2.4, direct=1.0, pop=(1000, 5.0)),
        aliases=("chispa_fire",), tail_alias=("smg_tail",), far_alias=("chispa_far",),
    ),
    "bravo_pistol": dict(
        crack_t=0.0004, crack=0.85, snap=0.35, snap_tau=0.0011,
        bhi=0.6, bhi_tau=0.006, bhi_lp=7200,
        bmid=1.0, bmid_tau=0.024, bmid_band=(180, 2800), presence=(1600, 3.0), mud=(520, -1.0),
        body=0.36, body_f=(175, 80), body_tau=0.026,
        thump=0.42, thump_lp=360, thump_tau=0.024,
        sub=0.16, sub_f=(92, 48), sub_tau=0.04,
        er=0.35, drive=9.5, dur=0.45, mech="pistol", mech_gain=0.24, pitch_var=0.03,
        tail=dict(width=11.0, rt60=1.3, dur=2.0, lufs=-20.0), tail_in=dict(rt60=0.5, dur=1.0, lufs=-19.0),
        far=dict(lpf=2800, rt60=2.0, dur=2.4, direct=1.0, pop=(900, 5.0)),
        aliases=("bravo_fire",), tail_alias=("pistol_tail",), far_alias=("bravo_far",),
    ),
    "trueno_sg": dict(
        crack_t=0.0008, crack=1.0, snap=0.35, snap_tau=0.0014,
        bhi=0.7, bhi_tau=0.01, bhi_lp=7000,
        bmid=1.0, bmid_tau=0.045, bmid_band=(120, 2500), presence=(1400, 3.0), mud=(380, -1.0),
        body=0.5, body_f=(150, 52), body_tau=0.05,
        thump=0.7, thump_lp=280, thump_tau=0.06,
        sub=0.26, sub_f=(80, 40), sub_tau=0.075,
        er=0.4, drive=10.5, dur=0.9, mech="sg", mech_gain=0.14, pitch_var=0.03,
        tail=dict(width=11.0, rt60=1.9, dur=2.9, lufs=-17.0), tail_in=dict(rt60=0.65, dur=1.3, lufs=-16.0),
        far=dict(lpf=2400, rt60=2.8, dur=3.6, direct=1.1, pop=(560, 5.0)),
        aliases=("trueno_fire",), tail_alias=("shotgun_tail",), far_alias=("trueno_far",),
    ),
    "halcon_sr": dict(
        crack_t=0.00055, crack=1.2, snap=0.7, snap_tau=0.0013,
        bhi=0.85, bhi_tau=0.009, bhi_lp=10000,
        bmid=1.0, bmid_tau=0.035, bmid_band=(150, 3500), presence=(2500, 4.0), mud=(420, -2.0),
        body=0.5, body_f=(165, 55), body_tau=0.05,
        thump=0.65, thump_lp=300, thump_tau=0.055,
        sub=0.26, sub_f=(75, 38), sub_tau=0.085,
        er=0.45, drive=10.5, dur=1.1, mech="sr", mech_gain=0.12, pitch_var=0.025,
        tail=dict(width=11.0, rt60=2.3, dur=3.5, lufs=-16.0), tail_in=dict(rt60=0.75, dur=1.5, lufs=-15.5),
        far=dict(lpf=3600, rt60=3.3, dur=4.4, direct=1.2, pop=(680, 5.0)),
        aliases=("halcon_fire",), tail_alias=("sniper_tail",), far_alias=("halcon_far",),
    ),
}


def _unit(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def shot_layers(rng, P, n, pitch=1.0):
    """Mono layers of a shot at unit peak (design gains applied by the caller)."""
    L = {}
    fr = friedlander(ns(0.02), P["crack_t"] / pitch, b=1.6, neg=0.4)
    crack = np.zeros(n)
    place(crack, fr, 0)
    place(crack, fr * 0.55, int(0.0035 * SR))  # ground bounce
    L["crack"] = _unit(hp(crack, 35, 2))
    L["snap"] = _unit(hp(white(n, rng), 2600, 2) * env_exp(n, P["snap_tau"], 0.00004))
    bh = hp(lp(white(n, rng), P["bhi_lp"] * pitch, 2), 900, 2)
    L["blast_hi"] = _unit(bh * env_exp(n, P["bhi_tau"], 0.00012))
    lo, hi = P["bmid_band"]
    bm = bp(white(n, rng), lo * pitch, hi * pitch, 2)
    bm = eq(bm, "peak", P["presence"][0] * pitch, 0.9, P["presence"][1])
    bm = eq(bm, "peak", P["mud"][0], 1.0, P["mud"][1])
    # slightly slower 'bloom' than the hi blast: attack 0.6 ms
    L["blast_mid"] = _unit(bm * env_exp(n, P["bmid_tau"], 0.0006))
    L["thump"] = _unit(lp(white(n, rng), P["thump_lp"], 2) * env_exp(n, P["thump_tau"], 0.0008))
    f = glide_exp(n, P["body_f"][0] * pitch, P["body_f"][1] * pitch, 0.01)
    L["body"] = _unit(np.sin(phase_from_freq(f)) * env_exp(n, P["body_tau"], 0.0006))
    f = glide_exp(n, P["sub_f"][0] * pitch, P["sub_f"][1] * pitch, 0.03)
    L["sub"] = _unit(np.sin(phase_from_freq(f)) * env_exp(n, P["sub_tau"], 0.002))
    return L


def mechanics(rng, kind, n):
    """Action cycling layer (mono, unit peak)."""
    y = np.zeros(n)
    j = lambda a, b: rng.uniform(a, b)  # noqa: E731
    if kind == "ar":
        # bolt carrier: unlock tick, carrier hits buffer (clunk + faint spring), bolt forward lock (clack)
        place(y, F.metal(rng, j(3800, 4600), 6, "plate", 0.02, ms=0.15), int(j(0.004, 0.006) * SR), 0.35)
        place(y, F.clack(rng, j(1100, 1400), weight=0.9, t60=0.04, bright=0.5, body_f=j(220, 280)), int(j(0.018, 0.024) * SR), 0.85)
        place(y, F.spring(rng, j(1050, 1250), 0.05), int(j(0.02, 0.026) * SR), 0.12)
        place(y, F.clack(rng, j(1900, 2300), weight=0.5, t60=0.05, bright=0.8, body_f=j(300, 360)), int(j(0.05, 0.058) * SR), 1.0)
    elif kind == "smg":
        place(y, F.clack(rng, j(900, 1150), weight=1.0, t60=0.03, bright=0.55, body_f=j(200, 250)), int(j(0.012, 0.016) * SR), 0.9)
        place(y, F.clack(rng, j(1600, 2000), weight=0.6, t60=0.035, bright=0.75, body_f=j(280, 340)), int(j(0.036, 0.042) * SR), 1.0)
        place(y, F.rattle(rng, 0.03, 3, 3000, 7000, 0.015), int(j(0.04, 0.05) * SR), 0.25)
    elif kind == "pistol":
        place(y, F.clack(rng, j(1500, 1800), weight=0.6, t60=0.03, bright=0.7, body_f=j(280, 330)), int(j(0.007, 0.01) * SR), 0.8)
        place(y, F.clack(rng, j(2300, 2800), weight=0.4, t60=0.04, bright=0.85, body_f=j(330, 390)), int(j(0.026, 0.032) * SR), 1.0)
    elif kind == "sg":
        place(y, F.rattle(rng, 0.06, 4, 1500, 4500, 0.03), int(j(0.01, 0.02) * SR), 0.8)
        place(y, F.thud(rng, j(160, 200), 0.02, 700), int(j(0.012, 0.018) * SR), 0.6)
    elif kind == "sr":
        # muzzle brake / barrel: short noisy metallic ring + scope mount rattle
        ring = F.metal(rng, j(2400, 2900), 7, "tube", 0.09, tilt=0.4, ms=0.25)
        ring += 0.4 * _unit(bp(white(len(ring), rng), 2000, 6000) * env_exp(len(ring), 0.012))
        place(y, ring, int(0.002 * SR), 0.45)
        place(y, F.rattle(rng, 0.05, 3, 2500, 6000, 0.025), int(j(0.02, 0.03) * SR), 0.7)
    return _unit(y)


def early_reflections(rng, dry, n, gain):
    """Ground + nearby surfaces; returns stereo."""
    out = np.zeros((2, n))
    for ch in (0, 1):
        taps = [(rng.uniform(0.006, 0.009), 0.55), (rng.uniform(0.012, 0.017), 0.4),
                (rng.uniform(0.019, 0.027), 0.3), (rng.uniform(0.03, 0.042), 0.2)]
        for d, g in taps:
            place(out[ch], lp(dry, rng.uniform(3500, 6500), 2), int(d * SR), g)
    return out * gain


def close_shot(rng, wid, v):
    P = W[wid]
    pitch = 1.0 + rng.uniform(-P["pitch_var"], P["pitch_var"])
    n = ns(P["dur"])
    L = shot_layers(rng, P, n, pitch)
    L2 = shot_layers(rng, P, n, pitch)  # decorrelated noise for width
    g = lambda k: P[k] * undb(rng.uniform(-1.0, 1.0))  # noqa: E731
    center = L["crack"] * g("crack") + L["body"] * g("body") + L["thump"] * g("thump") + L["sub"] * g("sub")
    gm, gh, gs = g("bmid"), g("bhi"), g("snap")
    left = center + (0.8 * L["blast_mid"] + 0.2 * L2["blast_mid"]) * gm + (0.7 * L["blast_hi"] + 0.3 * L2["blast_hi"]) * gh + L["snap"] * gs
    right = center + (0.8 * L["blast_mid"] - 0.2 * L2["blast_mid"]) * gm + (0.7 * L["blast_hi"] - 0.3 * L2["blast_hi"]) * gh + L2["snap"] * gs
    st = np.vstack([left, right])
    dry = L["crack"] * 0.7 + L["blast_mid"] + L["blast_hi"] * 0.6 + L["thump"] * 0.3
    st += early_reflections(rng, dry, n, P["er"])
    st = st / np.max(np.abs(st))
    st = sat(st, P["drive"], asym=0.06)
    st = hp(st, 30, 2)
    st = eq(st, "highshelf", 5000, 0.7, 3.0)
    m = mechanics(rng, P["mech"], n)
    st[0] += m * P["mech_gain"] * undb(rng.uniform(-1, 1))
    st[1] += m * P["mech_gain"] * undb(rng.uniform(-1, 1))
    st = limiter(st / np.max(np.abs(st)) * undb(2.0), -1.5, 0.8, 40.0)
    return st


def shot_excitation(rng, P, n):
    L = shot_layers(rng, P, n)
    return L["crack"] * 0.5 + L["blast_mid"] * 1.0 + L["blast_hi"] * 0.5 + L["thump"] * 0.45 + L["body"] * 0.2


def tail(rng, wid, v, indoor=False):
    P = W[wid]
    ex = shot_excitation(rng, P, ns(0.2))
    if indoor:
        T = P["tail_in"]
        ir = room_ir(rng, dur=T["dur"], dims=(rng.uniform(5, 9), rng.uniform(4, 7), 3.0), rt60=T["rt60"])
    else:
        T = P["tail"]
        ir = street_ir(rng, dur=T["dur"], width=T["width"] * rng.uniform(0.85, 1.2), rt60=T["rt60"])
    y = conv(ex, ir, ns(T["dur"] + 0.2))
    y = hp(y, 90, 2)
    y = eq(y, "lowshelf", 250, 0.7, -4.0)
    y = lp(y, 9500 if not indoor else 7500, 2)
    if indoor:
        y = eq(y, "highshelf", 3000, 0.7, -3.0)
    return y


def far_shot(rng, wid, v):
    P = W[wid]
    Fp = P["far"]
    n = ns(0.35)
    L = shot_layers(rng, P, n, 1.0 + rng.uniform(-0.02, 0.02))
    direct = L["crack"] * 0.5 + L["blast_mid"] * 1.0 + L["blast_hi"] * 0.4 + L["thump"] * 0.6 + L["body"] * 0.35 + L["sub"] * 0.2
    direct = sat(direct / np.max(np.abs(direct)), 6.0)
    direct = lp(direct, Fp["lpf"], 2)
    direct = eq(direct, "peak", Fp["pop"][0], 0.8, Fp["pop"][1])
    direct = hp(direct, 70, 2)
    ir = distant_ir(rng, dur=Fp["dur"], rt60=Fp["rt60"], lpf=Fp["lpf"] * 1.1)
    rev = conv(direct, ir, ns(Fp["dur"]))
    rev = eq(rev, "lowshelf", 200, 0.7, -3.0)
    rev = rev / (np.max(np.abs(rev)) + 1e-9)
    d = fit(direct, ns(Fp["dur"]))
    d = d / np.max(np.abs(d))
    return np.vstack([d, d]) * Fp["direct"] * 0.75 + rev * 0.55


def _register():
    for wid, P in W.items():
        sound(f"{wid}.fire", variants=4, cat="weapons", stereo=True, norm=("peak", -1.5), q=6,
              desc=f"{wid} close / first-person shot", aliases=P["aliases"])(lambda rng, v, w=wid: close_shot(rng, w, v))
        sound(f"{wid}.tail", variants=2, cat="weapons", stereo=True, norm=("lufs", P["tail"]["lufs"], -3.0), q=5,
              desc=f"{wid} exterior urban tail (slapback + flutter)", aliases=P["tail_alias"])(
            lambda rng, v, w=wid: tail(rng, w, v, False))
        sound(f"{wid}.tail_in", variants=2, cat="weapons", stereo=True, norm=("lufs", P["tail_in"]["lufs"], -3.0), q=5,
              desc=f"{wid} interior tail")(lambda rng, v, w=wid: tail(rng, w, v, True))
        sound(f"{wid}.far", variants=3, cat="weapons", stereo=True, norm=("peak", -1.5), q=5,
              desc=f"{wid} distant layer (air-absorbed report + rolling echoes)", aliases=P["far_alias"])(
            lambda rng, v, w=wid: far_shot(rng, w, v))


_register()
