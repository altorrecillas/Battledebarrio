"""Original music: menu theme loop (tense hybrid + flamenco-ish guitar), match stingers, reward cue.

Everything here is composed and synthesized from scratch:
  key A minor with the Andalusian cadence (Am - G - F - E, E major gives the Phrygian-dominant colour),
  100 BPM, 16 bars = 38.4 s, rendered with wrap-around so reverb/note tails cross the loop point.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import signal

from lib.dsp import (SR, bp, compress, conv, env_exp, eq, hp, karplus, limiter, lp, ns, pan, peq, place,
                     place_wrap, sat, svf, white, brown)
from lib.ir import diffuse, room_ir
from lib.registry import sound

BPM = 100.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def hz(name):
    """'A3' -> Hz (A4 = 440)."""
    if name[1] in "#b":
        pc, octv = name[:2], int(name[2:])
    else:
        pc, octv = name[0], int(name[1:])
    if pc.endswith("b"):
        pc = list(NOTE)[(NOTE[pc[0]] - 1) % 12]
    midi = 12 * (octv + 1) + NOTE[pc]
    return 440.0 * 2 ** ((midi - 69) / 12)


def _u(x):
    p = np.max(np.abs(x))
    return x / p if p > 0 else x


# ------------------------------------------------------------------ instruments
def guitar_note(rng, f, dur=2.5, vel=1.0, bright=0.55, t60=2.2):
    n = ns(dur)
    y = karplus(n, f, decay_t60=t60, bright=bright * (0.75 + 0.25 * vel), pick_pos=rng.uniform(0.12, 0.22), rng=rng)
    # nail/pick noise
    pk = hp(white(ns(0.006), rng), 2500, 2) * env_exp(ns(0.006), 0.0012)
    place(y, pk, 0, 0.15 * vel * np.max(np.abs(y)))
    return y * vel


def guitar_body(x):
    x = peq(x, ("peak", 105, 2.0, 4.0), ("peak", 210, 2.0, 3.0), ("peak", 400, 1.5, 1.5), ("peak", 2500, 1.0, 2.0))
    return lp(x, 7500, 2)


def rasgueado(rng, notes, strokes=3, spread=0.012, gap=0.055, vel=1.0, down=True):
    """Flamenco strum: several fast strokes, each string slightly delayed."""
    out = np.zeros(ns(3.5))
    for s in range(strokes):
        order = notes if (down if s % 2 == 0 else not down) else notes[::-1]
        t0 = s * gap * rng.uniform(0.85, 1.15)
        for k, nn in enumerate(order):
            v = vel * rng.uniform(0.7, 1.0) * (0.75 if s < strokes - 1 else 1.0)
            place(out, guitar_note(rng, hz(nn), 3.0, v, 0.7, 2.0), int((t0 + k * spread * rng.uniform(0.7, 1.3)) * SR), 1.0)
    return out


def saw_voice(f, dur, rng, detune=0.006, voices=3):
    n = ns(dur)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for v in range(voices):
        d = 1 + detune * (v - (voices - 1) / 2)
        y += signal.sawtooth(2 * np.pi * f * d * t + rng.uniform(0, 6))
    return y / voices


def pad_chord(rng, notes, dur, cutoff=1100.0, attack=0.8, release=1.2):
    n = ns(dur + release)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for nn in notes:
        y += saw_voice(hz(nn), dur + release, rng)
    env = np.minimum(1, t / attack) * np.where(t > dur, np.exp(-(t - dur) / (release / 3)), 1.0)
    y = svf(y, cutoff * (0.8 + 0.2 * np.sin(2 * np.pi * 0.15 * t)), 0.9, "lp") * env
    return y


def bass_pulse(rng, f, dur, accent=1.0):
    n = ns(dur)
    t = np.arange(n) / SR
    y = 0.6 * signal.sawtooth(2 * np.pi * f * t) + 0.8 * np.sin(2 * np.pi * f * t)
    fc = 180 + 900 * accent * np.exp(-t / 0.06)
    y = svf(y, fc, 1.2, "lp") * np.minimum(1, t / 0.004) * np.exp(-t / 0.18) * np.minimum(1, (dur - t) / 0.01)
    return y


def taiko(rng, f=None, vel=1.0):
    j = rng.uniform
    f = f or j(70, 90)
    n = ns(1.2)
    t = np.arange(n) / SR
    fr = f * (0.75 + 0.6 * np.exp(-t / 0.035))
    body = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env_exp(n, 0.35, 0.002)
    skin = lp(white(n, rng), 1800, 2) * env_exp(n, 0.04, 0.0005)
    slap = bp(white(n, rng), 300, 3000) * env_exp(n, 0.012, 0.0003)
    return vel * sat(_u(body + 0.35 * _u(skin) + 0.25 * _u(slap)), 3.0)


def kick(rng):
    n = ns(0.5)
    t = np.arange(n) / SR
    fr = 48 + 90 * np.exp(-t / 0.03)
    y = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env_exp(n, 0.16, 0.001)
    clk = hp(white(ns(0.004), rng), 2000, 2) * env_exp(ns(0.004), 0.0008)
    place(y, clk, 0, 0.25)
    return sat(y, 4.0)


def snare(rng, vel=1.0):
    n = ns(0.4)
    t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 190 * t) * env_exp(n, 0.04, 0.001)
    nz = bp(white(n, rng), 1200, 8000) * env_exp(n, 0.09, 0.0005)
    return vel * _u(0.5 * tone + _u(nz))


def hat(rng, vel=1.0, open_=False):
    n = ns(0.3 if open_ else 0.08)
    y = hp(white(n, rng), 7000, 2) * env_exp(n, 0.09 if open_ else 0.018, 0.0003)
    return vel * _u(y)


def palmas(rng, vel=1.0):
    """Flamenco hand claps: 3-4 hands slightly apart."""
    out = np.zeros(ns(0.25))
    for _ in range(int(rng.uniform(3, 5))):
        n = ns(0.06)
        c = bp(white(n, rng), rng.uniform(900, 1400), rng.uniform(2600, 3800)) * env_exp(n, rng.uniform(0.007, 0.012), 0.0004)
        place(out, c, int(rng.uniform(0, 0.012) * SR), rng.uniform(0.6, 1.0))
    return vel * _u(out)


def cajon(rng, slap=False, vel=1.0):
    n = ns(0.4)
    t = np.arange(n) / SR
    if slap:
        y = bp(white(n, rng), 1500, 6000) * env_exp(n, 0.03, 0.0004) + 0.3 * np.sin(2 * np.pi * 220 * t) * env_exp(n, 0.03)
    else:
        y = np.sin(2 * np.pi * 85 * t) * env_exp(n, 0.09, 0.001) + 0.3 * lp(white(n, rng), 600, 2) * env_exp(n, 0.02)
    return vel * _u(y)


def hall_ir(rng, dur=2.6, rt60=1.9):
    n = ns(dur)
    d = diffuse(n, rng, lambda f: rt60 * (1.2 if f < 300 else (1.0 if f < 3000 else 0.6)), start=0.018, rise=0.04)
    er = room_ir(rng, dur=0.2, dims=(16, 11, 7), rt60=0.4, diffuse_gain=0.0)
    out = d * 40.0
    place(out, er, 0, 0.6)
    return hp(out, 120, 2)


# ------------------------------------------------------------------ composition
CHORDS = {
    "Am": ["A2", "E3", "A3", "C4", "E4"],
    "G": ["G2", "D3", "G3", "B3", "D4"],
    "F": ["F2", "C3", "F3", "A3", "C4"],
    "E": ["E2", "B2", "E3", "G#3", "B3", "E4"],
    "Dm": ["D3", "A3", "D4", "F4"],
}
ROOT = {"Am": "A1", "G": "G1", "F": "F1", "E": "E1", "Dm": "D2"}
ARP = {
    "Am": ["A3", "C4", "E4", "A4", "G4", "E4", "C4", "E4"],
    "G": ["G3", "B3", "D4", "G4", "F4", "D4", "B3", "D4"],
    "F": ["F3", "A3", "C4", "F4", "E4", "C4", "A3", "C4"],
    "E": ["E3", "G#3", "B3", "E4", "F4", "E4", "D4", "B3"],
    "Dm": ["D4", "F4", "A4", "D5", "C5", "A4", "F4", "A4"],
}
LEAD = [  # bars 13-16: melodic line (beat, note, length in beats)
    [(0, "E5", 0.5), (0.5, "F5", 0.25), (0.75, "E5", 0.25), (1, "D5", 0.5), (1.5, "C5", 0.5), (2, "B4", 0.5), (2.5, "C5", 0.5), (3, "A4", 1.0)],
    [(0, "G#4", 0.5), (0.5, "A4", 0.25), (0.75, "B4", 0.25), (1, "C5", 0.5), (1.5, "B4", 0.5), (2, "A4", 0.5), (2.5, "G#4", 0.5), (3, "E4", 1.0)],
    [(0, "C5", 0.5), (0.5, "D5", 0.25), (0.75, "C5", 0.25), (1, "B4", 0.5), (1.5, "A4", 0.5), (2, "G#4", 0.5), (2.5, "A4", 0.5), (3, "F4", 1.0)],
    [(0, "E4", 0.25), (0.25, "F4", 0.25), (0.5, "G#4", 0.25), (0.75, "A4", 0.25), (1, "B4", 0.5), (1.5, "C5", 0.5), (2, "B4", 0.5), (2.5, "A4", 0.25), (2.75, "G#4", 0.25), (3, "E4", 1.0)],
]
PROG = ["Am", "G", "F", "E"] * 3 + ["Dm", "E", "F", "E"]


def menu_theme(rng):
    bars = len(PROG)
    L = bars * BAR
    n = ns(L)
    gtr = np.zeros((2, n))
    pad = np.zeros((2, n))
    bass = np.zeros(n)
    drums = np.zeros((2, n))
    for b, ch in enumerate(PROG):
        t0 = b * BAR
        # pad (all bars), darker in the intro
        pc = pad_chord(rng, CHORDS[ch][1:], BAR, cutoff=700 if b < 4 else 1100, attack=0.6, release=1.5)
        place_wrap(pad, pan(pc, -0.3), int(t0 * SR), 0.5)
        place_wrap(pad, pan(pad_chord(rng, CHORDS[ch][1:], BAR, cutoff=700 if b < 4 else 1100, attack=0.6, release=1.5), 0.3), int(t0 * SR), 0.5)
        # pulsing low synth bass in 8ths (from bar 3)
        if b >= 2:
            for k in range(8):
                acc = 1.0 if k % 4 == 0 else (0.6 if k % 2 == 0 else 0.35)
                place_wrap(bass, bass_pulse(rng, hz(ROOT[ch]) * 2, BEAT / 2 * 0.95, acc), int((t0 + k * BEAT / 2) * SR), 0.5 + 0.3 * acc)
        # guitar arpeggio motif (8ths), sparser in the intro
        for k, nn in enumerate(ARP[ch]):
            if b < 4 and k % 2 == 1:
                continue
            if b >= 12:
                continue  # lead takes over
            v = 0.9 if k == 0 else rng.uniform(0.55, 0.8)
            g = guitar_note(rng, hz(nn), 2.6, v)
            place_wrap(gtr, pan(g, -0.25 + 0.5 * (k / 7)), int((t0 + k * BEAT / 2 + rng.uniform(0, 0.008)) * SR), 0.6)
        # rasgueado accents in the B section
        if 8 <= b < 16 and b % 2 == 0:
            r = rasgueado(rng, CHORDS[ch][:5], strokes=3, vel=0.8)
            place_wrap(gtr, pan(r, 0.15), int(t0 * SR), 0.45)
        if b >= 12:
            for beat, nn, ln in LEAD[b - 12]:
                g = guitar_note(rng, hz(nn), max(1.2, ln * BEAT * 2.5), 0.95, 0.6, 1.8)
                place_wrap(gtr, pan(g, 0.0), int((t0 + beat * BEAT) * SR), 0.75)
        # drums from bar 5
        if b >= 4:
            for beat in (0.0, 1.5, 2.5) if b % 2 == 0 else (0.0, 0.75, 2.0, 3.25):
                tk = taiko(rng, vel=1.0 if beat == 0 else 0.7)
                place_wrap(drums, pan(tk, rng.uniform(-0.2, 0.2)), int((t0 + beat * BEAT) * SR), 0.8)
            place_wrap(drums, pan(kick(rng), 0.0), int(t0 * SR), 0.6)
            place_wrap(drums, pan(kick(rng), 0.0), int((t0 + 2 * BEAT) * SR), 0.5)
            for k in range(16):  # 16th hats with accents
                v = 0.45 if k % 4 == 2 else 0.22
                place_wrap(drums, pan(hat(rng, v), 0.35), int((t0 + k * BEAT / 4 + rng.uniform(0, 0.004)) * SR), 0.35)
        if b >= 8:
            for beat in (1, 3):
                place_wrap(drums, pan(snare(rng, 0.8), -0.1), int((t0 + beat * BEAT) * SR), 0.45)
            for beat in (0.5, 1.5, 2.5, 3.5) if b < 12 else (0.5, 1.0, 1.5, 2.5, 3.0, 3.5):
                place_wrap(drums, pan(palmas(rng), rng.uniform(-0.5, 0.5)), int((t0 + beat * BEAT + rng.uniform(0, 0.01)) * SR), 0.35)
            place_wrap(drums, pan(cajon(rng, False), 0.1), int((t0 + 0.0) * SR), 0.3)
            place_wrap(drums, pan(cajon(rng, True), 0.1), int((t0 + 2.75 * BEAT) * SR), 0.25)
        if b == bars - 1:  # fill into the loop point
            for k in range(6):
                place_wrap(drums, pan(taiko(rng, 95 + 8 * k, 0.5 + 0.08 * k), -0.4 + 0.16 * k), int((t0 + (2.5 + k * 0.25) * BEAT) * SR), 0.6)
    per = lambda f, x: f(np.concatenate([x, x], axis=-1))[..., n:]  # noqa: E731  periodic filtering
    gtr = np.vstack([per(guitar_body, gtr[0]), per(guitar_body, gtr[1])])
    bass = per(lambda x: lp(x, 1200, 2), bass)
    # mix bus with circular reverb
    ir = hall_ir(rng)
    dry = 0.9 * gtr + 0.55 * pad + np.vstack([bass, bass]) * 0.6 + 0.8 * drums
    send = 0.35 * gtr + 0.4 * pad + 0.25 * drums
    wet = np.zeros((2, n))
    for ch in range(2):
        full = signal.fftconvolve(np.concatenate([send[ch], send[ch]]), ir[ch])
        wet[ch] = full[n:2 * n]  # steady-state periodic response (ir shorter than the loop)
    mix = dry + 0.5 * wet
    mix = hp(np.concatenate([mix, mix], axis=-1), 30, 2)[:, n:]
    mix = compress(np.concatenate([mix, mix], axis=-1), -18, 2.5, 10, 120, 6, 0)[:, n:]
    return mix


def stinger_start(rng):
    out = np.zeros((2, ns(4.5)))
    for k, f in enumerate((70, 78, 88)):
        place(out, pan(taiko(rng, f, 0.7 + 0.15 * k), -0.3 + 0.3 * k), ns(k * BEAT * 0.5), 0.8)
    pc = pad_chord(rng, ["E2", "B2", "E3", "G#3", "B3"], 1.4, cutoff=1600, attack=0.9, release=1.5)
    place(out, pan(pc, 0), ns(0.0), 0.5)
    r = rasgueado(rng, CHORDS["E"][:6], strokes=4, vel=1.0)
    place(out, pan(guitar_body(r), 0.1), ns(1.5 * BEAT), 0.8)
    place(out, pan(taiko(rng, 65, 1.0), 0), ns(1.5 * BEAT), 1.0)
    place(out, pan(kick(rng), 0), ns(1.5 * BEAT), 0.7)
    ir = hall_ir(rng, 2.5, 1.8)
    wet = conv(0.5 * (out[0] + out[1]), ir, out.shape[1])
    return out + 0.35 * wet


def stinger_end(rng, win=True):
    out = np.zeros((2, ns(5.5)))
    if win:
        seq = [("Am", 0.0), ("G", 0.5), ("F", 1.0)]
        for ch, b in seq:
            place(out, pan(guitar_body(rasgueado(rng, CHORDS[ch][:5], 2, vel=0.7)), 0.1), ns(b * BEAT * 2), 0.5)
        final = ["A2", "E3", "A3", "C#4", "E4", "A4"]  # picardy third: A major
        place(out, pan(guitar_body(rasgueado(rng, final, 4, vel=1.0)), 0.0), ns(3 * BEAT), 0.8)
        place(out, pan(pad_chord(rng, ["A2", "E3", "A3", "C#4", "E4"], 2.0, 2000, 0.3, 1.8), 0), ns(3 * BEAT), 0.6)
        place(out, pan(taiko(rng, 70, 1.0), 0), ns(3 * BEAT), 1.0)
        for k, nn in enumerate(["A4", "C#5", "E5", "A5"]):
            place(out, pan(guitar_note(rng, hz(nn), 2.0, 0.7, 0.7), 0.3), ns(3 * BEAT + 0.35 + k * 0.09), 0.5)
    else:
        for k, (ch, f) in enumerate([("Am", 0), ("F", 1), ("E", 2)]):
            notes = CHORDS[ch][:4]
            for i, nn in enumerate(notes):
                place(out, pan(guitar_note(rng, hz(nn) / 2 * 2, 2.5, 0.6, 0.35, 1.5), -0.1), ns(k * BEAT * 1.3 + i * 0.05), 0.6)
            place(out, pan(taiko(rng, 60 - 5 * k, 0.6), 0), ns(k * BEAT * 1.3), 0.7)
        n = ns(3.5)
        t = np.arange(n) / SR
        drone = (np.sin(2 * np.pi * hz("E1") * t) + 0.5 * saw_voice(hz("E2"), 3.5, rng)) * np.minimum(1, t / 0.5) * np.exp(-t / 1.5)
        place(out, pan(lp(drone, 500, 2), 0), ns(2 * BEAT * 1.3), 0.5)
    ir = hall_ir(rng, 3.0, 2.2)
    wet = conv(0.5 * (out[0] + out[1]), ir, out.shape[1])
    return out + 0.35 * wet


def ks_earned(rng):
    out = np.zeros((2, ns(2.2)))
    for k, nn in enumerate(["E4", "G#4", "B4", "E5"]):
        place(out, pan(guitar_body(guitar_note(rng, hz(nn), 1.6, 0.85, 0.75)), -0.3 + 0.2 * k), ns(k * 0.065), 0.7)
    place(out, pan(taiko(rng, 90, 0.8), 0), ns(0.2), 0.6)
    sh = hp(white(ns(1.0), rng), 6000, 2) * env_exp(ns(1.0), 0.25, 0.05)
    place(out, np.vstack([sh, sh * 0.9]), ns(0.15), 0.08)
    ir = hall_ir(rng, 2.0, 1.5)
    wet = conv(0.5 * (out[0] + out[1]), ir, out.shape[1])
    return out + 0.3 * wet


sound("music.menu", variants=1, cat="music", stereo=True, loop=True, norm=("int", -16.0, -1.5), q=4,
      desc="original menu theme loop (38.4 s, 100 BPM, Andalusian cadence, guitar + taiko + palmas)")(lambda r, v: menu_theme(r))
sound("stinger.match_start", variants=1, cat="music", stereo=True, norm=("lufs", -15.0, -1.5), q=4, desc="match start stinger")(lambda r, v: stinger_start(r))
sound("stinger.win", variants=1, cat="music", stereo=True, norm=("lufs", -15.0, -1.5), q=4, desc="match won stinger (A major resolve)")(lambda r, v: stinger_end(r, True))
sound("stinger.lose", variants=1, cat="music", stereo=True, norm=("lufs", -16.0, -1.5), q=4, desc="match lost stinger")(lambda r, v: stinger_end(r, False))
sound("ks.earned", variants=1, cat="music", stereo=True, norm=("lufs", -17.0, -1.5), q=4, desc="killstreak earned reward cue")(lambda r, v: ks_earned(r))
