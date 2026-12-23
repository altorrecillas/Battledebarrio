"""Recorded gunshots for the five weapons (The Free Firearm Sound Library, CC0 — see sources.py).

Per weapon (the original recordings are named here only by their neutral file codes):
  <w>.fire        first-person / close shot: a real near-field shot (pair in front of the shooter), cut before
                  the range's own echoes (hold + exponential release), M/S narrowed, low-mid weight, plus two
                  small synthetic sweeteners (sub thump, action/mechanism click from gen/weapons.py)
  <w>.far         distance layer: a real mid-distance recording of the same class (natural air + echoes),
                  band-limited; the runtime adds level, delay, air absorption and occlusion per distance
  <w>.tail        narrow street: real direct blast convolved with a facade/flutter street IR
  <w>.tail_plaza  open square: real blast through a sparse plaza IR + the real open-air decay of the
                  mid-distance recording
  <w>.tail_in     interior: real blast convolved with a small-room IR
  <w>.tail_cal    lime-washed mountain-village alley (map 'albanchez'): 3.5-5.5 m between hard smooth walls →
                  dense bright flutter, short decay (0.6 × the city street's rt60)
If the library is not downloaded, nothing here registers and the synthetic versions stay.
"""
from __future__ import annotations

import functools

import numpy as np

from gen import weapons as SW
from lib import analysis as A
from lib import rec
from lib.dsp import SR, conv, eq, fit, hp, limiter, limiter_tp, lp, ns, place, sat, transient_shape, undb
from lib.ir import plaza_ir, room_ir, street_ir
from lib.registry import sound

PID = "oga_ffsl"

# takes with an infrasonic wobble after the blast (pressure on the mics): extra high-pass
WOBBLY = {"W_29P", "B_24P", "E_25P", "W_24P", "B_16P", "E_18P"}

# (file code, shot index inside the file)
NEAR = {
    "toro_ar": [("D_32P", 0), ("C_28P", 1), ("D_32P", 1), ("C_28P", 0), ("C_28P", 2), ("C_28P", 3)],
    "chispa_smg": [("G_31P", 0), ("P_30P", 1), ("G_31P", 1), ("P_30P", 2), ("G_31P", 2), ("P_30P", 3)],
    "bravo_pistol": [("A_42P", 0), ("F_47P", 0), ("A_42P", 1), ("F_47P", 1), ("X_39P", 1)],
    "trueno_sg": [("O_21P", 0), ("K_22P", 0), ("H_21P", 0), ("O_21P", 1), ("K_22P", 1), ("H_21P", 1)],
    "halcon_sr": [("M_21P", 0), ("W_29P", 0), ("M_21P", 2), ("B_24P", 0), ("E_25P", 0)],
}
MID = {
    "toro_ar": [("D_24P", 0), ("C_31P", 0), ("D_24P", 1), ("C_31P", 1)],
    "chispa_smg": [("G_20P", 0), ("P_16P", 1), ("G_20P", 2), ("P_16P", 2)],
    "bravo_pistol": [("A_34P", 0), ("F_41P", 0), ("A_34P", 1), ("X_31P", 0)],
    "trueno_sg": [("O_17P", 0), ("K_17P", 0), ("H_16P", 0), ("O_17P", 1)],
    "halcon_sr": [("W_24P", 0), ("M_26P", 0), ("B_16P", 0), ("M_26P", 1)],
}

# design per weapon: cut (len/hold/tau, s), stereo width, EQ, sweeteners (gain vs. shot peak), target = momentary
# loudness (LUFS, 400 ms) of a single shot at -1.5 dBFS peak (heavier gun = louder; consistent across round-robin),
# tails (street rt60 + LUFS, plaza, interior), far layer length / low-pass
P = {
    "toro_ar": dict(len=0.46, hold=0.10, tau=0.065, width=0.55, low=(170, 3.5), mud=(520, -2.5), pres=(3400, 2.0),
                    sub=0.10, body=0.07, mech=0.15, target=-17.0, sus=4.0,
                    street=dict(rt60=1.45, dur=2.3, lufs=-19.0), plaza=dict(rt60=1.8, dur=2.8, lufs=-20.5),
                    room=dict(rt60=0.55, dur=1.1, lufs=-18.0), far_lufs=-18.0, far_len=2.6, far_lp=6000),
    "chispa_smg": dict(len=0.40, hold=0.08, tau=0.055, width=0.55, low=(190, 3.0), mud=(480, -2.0), pres=(3800, 1.5),
                       sub=0.06, body=0.06, mech=0.17, target=-17.5, sus=4.0,
                       street=dict(rt60=1.2, dur=1.9, lufs=-21.0), plaza=dict(rt60=1.5, dur=2.4, lufs=-22.0),
                       room=dict(rt60=0.45, dur=0.9, lufs=-20.0), far_lufs=-19.0, far_len=2.2, far_lp=6500),
    "bravo_pistol": dict(len=0.45, hold=0.09, tau=0.06, width=0.5, low=(170, 3.0), mud=(520, -2.0), pres=(2800, 1.5),
                         sub=0.08, body=0.07, mech=0.16, target=-16.5, sus=4.0,
                         street=dict(rt60=1.3, dur=2.0, lufs=-20.0), plaza=dict(rt60=1.6, dur=2.5, lufs=-21.5),
                         room=dict(rt60=0.5, dur=1.0, lufs=-19.0), far_lufs=-18.5, far_len=2.3, far_lp=5500),
    "trueno_sg": dict(len=0.58, hold=0.12, tau=0.085, width=0.6, low=(150, 4.0), mud=(450, -2.0), pres=(2600, 1.5),
                      sub=0.12, body=0.08, mech=0.10, target=-14.5, sus=5.0,
                      street=dict(rt60=1.9, dur=2.9, lufs=-17.0), plaza=dict(rt60=2.2, dur=3.3, lufs=-18.5),
                      room=dict(rt60=0.65, dur=1.3, lufs=-16.0), far_lufs=-16.5, far_len=3.0, far_lp=5000),
    "halcon_sr": dict(len=0.65, hold=0.13, tau=0.10, width=0.6, low=(140, 4.0), mud=(480, -2.0), pres=(3000, 2.0),
                      sub=0.12, body=0.08, mech=0.10, target=-15.0, sus=6.0,
                      street=dict(rt60=2.3, dur=3.5, lufs=-16.0), plaza=dict(rt60=2.6, dur=3.8, lufs=-17.5),
                      room=dict(rt60=0.75, dur=1.5, lufs=-15.5), far_lufs=-16.5, far_len=3.4, far_lp=5500),
}


@functools.lru_cache(maxsize=None)
def _onsets(code, min_gap):
    x = rec.load(PID, code + ".wav", mono=True)
    return tuple(rec.onsets(x, thresh_db=-18.0, min_gap=min_gap))


def _shot(code, k, dur, hold=None, tau=None, pre=0.002, min_gap=1.2):
    x = rec.load(PID, code + ".wav", stereo=True)
    on = _onsets(code, min_gap)
    i = k % len(on)
    o = on[i]
    fo = 0.03
    if i + 1 < len(on):  # never run into the next shot of the take
        room = (on[i + 1] - o) / SR - pre - 0.06
        if room < dur:
            dur, fo = room, 0.12
    y = rec.cut(x, o, dur, pre=pre, hold=hold, tau=tau, fade_out=fo)
    return hp(y, 38.0, 4)  # drops the LF wobble some heavy-rifle takes have after the blast


def _unit(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


def fire(rng, wid, v):
    D = P[wid]
    S = SW.W[wid]
    lst = NEAR[wid]
    code, k = lst[v % len(lst)]
    x = _shot(code, k, D["len"], D["hold"], D["tau"])
    if code in WOBBLY:
        x = hp(x, 55.0, 4)
    if v >= len(lst):  # extra round-robin slots: same take, slightly different 'gun'
        x = rec.resample_pitch(x, 1.0 + rng.uniform(-0.035, 0.035))
    x = rec.narrow(x, D["width"] * rng.uniform(0.9, 1.1))
    x = eq(x, "lowshelf", D["low"][0], 0.7, D["low"][1] + rng.uniform(-0.6, 0.6))
    x = eq(x, "peak", D["mud"][0], 1.0, D["mud"][1])
    x = eq(x, "peak", D["pres"][0], 0.8, D["pres"][1] + rng.uniform(-0.8, 0.8))
    x = _unit(x)
    n = x.shape[-1]
    pre = int(0.002 * SR)
    L = SW.shot_layers(rng, S, n - pre, 1.0 + rng.uniform(-0.03, 0.03))
    x = punch(x, D["target"], D["sus"])
    # sweeteners after the loudness stage (a tanh would pump a long sub sine far above the shot)
    sweet = np.zeros(n)
    place(sweet, L["sub"] * D["sub"] + L["body"] * D["body"], pre)
    mech = np.zeros(n)
    place(mech, SW.mechanics(rng, S["mech"], n - pre) * D["mech"], pre)
    x = x + sweet + mech * np.array([[undb(rng.uniform(-1, 1))], [undb(rng.uniform(-1, 1))]])
    return limiter_tp(x, -2.4, 0.8, 40.0)  # Vorbis adds up to ~2 dB of inter-sample overshoot on this material


def punch(x, target, sus=4.0):
    """Real shots are all spike: same peak, 5-8 dB less loudness than a game-ready shot. Lift the body (sustain
    shaping), then search the gentlest treatment that reaches `target` LUFS (momentary, 400 ms): first a fast
    look-ahead limiter on the spike (0..8 dB), then a tanh that rounds the first-millisecond spike on top. Every
    round-robin take lands at the same loudness."""
    x = _unit(transient_shape(_unit(x), 0.0, sus, 1.0, 25.0))
    y = x
    for d2 in np.arange(0.0, 8.5, 0.5):
        y = limiter(x * undb(d2), -2.0, 0.5, 5.0)
        if A.momentary_max(y) >= target:
            return y
    for d1 in np.arange(1.0, 14.5, 0.5):
        y = limiter(_unit(sat(x, d1, 0.03)) * undb(8.0), -2.0, 0.5, 5.0)
        if A.momentary_max(y) >= target:
            break
    return y


def _excitation(rng, wid, v):
    """Direct blast of a (different) near take, mono: drives the environment IRs."""
    lst = NEAR[wid]
    code, k = lst[(v * 2 + 1) % len(lst)]
    x = _shot(code, k, 0.16, hold=0.025, tau=0.025).mean(axis=0)
    return hp(x, 70.0, 2)


def _tail_finish(y, indoor=False):
    y = hp(y, 80, 2)
    y = eq(y, "lowshelf", 250, 0.7, -1.0)
    y = lp(y, 9500 if not indoor else 7500, 2)
    if indoor:
        y = eq(y, "highshelf", 3000, 0.7, -3.0)
    return y


def tail_street(rng, wid, v):
    T = P[wid]["street"]
    ex = _excitation(rng, wid, v)
    ir = street_ir(rng, dur=T["dur"], width=rng.uniform(8.5, 12.5), rt60=T["rt60"], flutter=0.75)
    return _tail_finish(conv(ex, ir, ns(T["dur"] + 0.2)))


def tail_cal(rng, wid, v):
    T = P[wid]["street"]
    ex = _excitation(rng, wid, v)
    dur = T["dur"] * 0.7
    ir = street_ir(rng, dur=dur, width=rng.uniform(3.5, 5.5), rt60=T["rt60"] * 0.6, flutter=0.95, far=0.5, hf=1.25)
    y = conv(ex, ir, ns(dur + 0.2))
    y = hp(y, 90, 2)
    y = eq(y, "lowshelf", 250, 0.7, -2.0)
    y = eq(y, "highshelf", 4000, 0.7, 1.5)  # lime wash: hard, smooth, little HF absorption
    return lp(y, 12000, 2)


def tail_room(rng, wid, v):
    T = P[wid]["room"]
    ex = _excitation(rng, wid, v)
    ir = room_ir(rng, dur=T["dur"], dims=(rng.uniform(5, 9), rng.uniform(4, 7), 3.0), rt60=T["rt60"])
    return _tail_finish(conv(ex, ir, ns(T["dur"] + 0.2)), indoor=True)


def tail_plaza(rng, wid, v):
    D = P[wid]
    T = D["plaza"]
    ex = _excitation(rng, wid, v)
    ir = plaza_ir(rng, dur=T["dur"], size=(rng.uniform(30, 45), rng.uniform(40, 60)), rt60=T["rt60"])
    y = conv(ex, ir, ns(T["dur"] + 0.2))
    y = y / (np.max(np.abs(y)) + 1e-12)
    # the real open-air decay of a mid-distance take (from 90 ms on: no direct sound)
    code, k = MID[wid][v % len(MID[wid])]
    m = _shot(code, k, T["dur"], pre=0.0, min_gap=1.5)
    n0 = int(0.09 * SR)
    m = m[:, n0:]
    ramp = np.clip(np.arange(m.shape[-1]) / (0.08 * SR), 0, 1)
    m = rec.narrow(m * ramp, 1.2)
    m = fit(m / (np.max(np.abs(m)) + 1e-12), y.shape[-1])
    y = y + 0.45 * m
    return _tail_finish(y)


def far(rng, wid, v):
    D = P[wid]
    code, k = MID[wid][v % len(MID[wid])]
    x = _shot(code, k, D["far_len"], hold=D["far_len"] * 0.55, tau=D["far_len"] * 0.18, pre=0.004, min_gap=1.5)
    x = hp(x, 45.0, 2)
    x = lp(x, D["far_lp"], 2)
    x = eq(x, "lowshelf", 220, 0.7, 5.0)  # distance keeps the low rumble, loses the crack
    x = rec.narrow(x, 0.8)
    # same loudness for every take (the crack of one take can be 6 dB hotter than another's)
    return punch(x, D["far_lufs"], 3.0)


def _register():
    if not rec.available(PID, "D_32P.wav", "M_21P.wav"):
        return
    for wid in P:
        old = SW.W[wid]
        sound(f"{wid}.fire", variants=len(NEAR[wid]) + 1, cat="weapons", stereo=True, norm=("peak", -1.5), q=6,
              desc=f"{wid}: real near shot + sub/mechanism sweeteners", aliases=old["aliases"])(
            lambda rng, v, w=wid: fire(rng, w, v))
        sound(f"{wid}.far", variants=len(MID[wid]), cat="weapons", stereo=True, norm=("lufs", P[wid]["far_lufs"], -1.0), q=5,
              desc=f"{wid}: real mid-distance shot (distance layer)", aliases=old["far_alias"])(
            lambda rng, v, w=wid: far(rng, w, v))
        sound(f"{wid}.tail", variants=2, cat="weapons", stereo=True, norm=("lufs", P[wid]["street"]["lufs"], -3.0), q=5,
              desc=f"{wid}: narrow-street tail (real blast x facade/flutter IR)", aliases=old["tail_alias"])(
            lambda rng, v, w=wid: tail_street(rng, w, v))
        sound(f"{wid}.tail_plaza", variants=2, cat="weapons", stereo=True, norm=("lufs", P[wid]["plaza"]["lufs"], -3.0),
              q=5, desc=f"{wid}: open-square tail (plaza IR + real open-air decay)")(
            lambda rng, v, w=wid: tail_plaza(rng, w, v))
        sound(f"{wid}.tail_in", variants=2, cat="weapons", stereo=True, norm=("lufs", P[wid]["room"]["lufs"], -3.0), q=5,
              desc=f"{wid}: interior tail (real blast x room IR)")(lambda rng, v, w=wid: tail_room(rng, w, v))
        sound(f"{wid}.tail_cal", variants=2, cat="weapons", stereo=True, norm=("lufs", P[wid]["street"]["lufs"], -3.0),
              q=5, desc=f"{wid}: lime-washed village alley tail (Albanchez: short, bright flutter)")(
            lambda rng, v, w=wid: tail_cal(rng, w, v))


_register()
