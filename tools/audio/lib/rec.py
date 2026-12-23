"""Recorded (CC0) sources: find, load, slice and analyse them for the generators in gen/rec_*.py.

Sources live in tools/audio/_cache/<id>/ (see sources.py / fetch_sources.py). Files are found by their own
basename (e.g. "C_28P.wav", "1361.flac"), so our code never spells the original folder names. If a source
is missing, `available()` is False and the rec_* modules leave the synthetic generator in place.
"""
from __future__ import annotations

import functools
import math
import os

import numpy as np
import soundfile as sf
from scipy import signal

from .dsp import SR, hp, lp

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(HERE, "_cache")
AUDIO_EXT = (".wav", ".flac", ".ogg", ".aif", ".aiff", ".mp3")


class MissingSource(Exception):
    pass


@functools.lru_cache(maxsize=None)
def _index(pid):
    root = os.path.join(CACHE, pid)
    idx = {}
    if not os.path.isdir(root):
        return idx
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            if f.lower().endswith(AUDIO_EXT):
                idx.setdefault(f.lower(), os.path.join(dp, f))
    return idx


def path(pid, name):
    p = _index(pid).get(name.lower())
    if not p:
        raise MissingSource(f"{pid}:{name}")
    return p


def available(pid, *names):
    try:
        for n in names:
            path(pid, n)
        if not names and not _index(pid):
            return False
        return True
    except MissingSource:
        return False


def files(pid, prefix="", ext=None):
    """Sorted basenames of a source (optionally filtered by prefix / extension)."""
    out = []
    for k, p in _index(pid).items():
        b = os.path.basename(p)
        if b.lower().startswith(prefix.lower()) and (ext is None or b.lower().endswith(ext)):
            out.append(b)
    return sorted(out)


@functools.lru_cache(maxsize=256)
def _load(p):
    x, sr = sf.read(p, always_2d=True, dtype="float64")
    x = x.T  # (ch, n)
    if sr != SR:
        g = math.gcd(int(sr), SR)
        x = signal.resample_poly(x, SR // g, int(sr) // g, axis=-1)
    x.setflags(write=False)
    return x


def load(pid, name, mono=False, stereo=False):
    """(ch, n) float64 at 48 kHz (or (n,) if mono=True; stereo=True duplicates mono files)."""
    x = _load(path(pid, name))
    if mono:
        return x.mean(axis=0)
    if stereo and x.shape[0] == 1:
        return np.vstack([x[0], x[0]])
    return x.copy() if x.shape[0] > 1 else x[0].copy()


def bsb(sid, **kw):
    """BigSoundBank sound by id ('1361' or 1361): whichever format the fetcher stored."""
    sid = f"{int(sid):04d}"
    pid = f"bsb_{sid}"
    idx = _index(pid)
    if not idx:
        raise MissingSource(pid)
    name = sorted(idx.keys())[0]
    return load(pid, name, **kw)


def has_bsb(*sids):
    return all(_index(f"bsb_{int(s):04d}") for s in sids)


# ------------------------------------------------------------------ analysis helpers
def envelope_db(x, win=0.002):
    m = x if x.ndim == 1 else np.mean(x, axis=0)
    w = max(1, int(SR * win))
    e = np.sqrt(np.convolve(m * m, np.ones(w) / w, "same") + 1e-20)
    return 20 * np.log10(e / (np.max(e) + 1e-20) + 1e-12)


def onsets(x, thresh_db=-22.0, min_gap=0.08, rel_to="global", hp_f=300.0, win=0.0015):
    """Sample indices where the (high-passed) envelope rises above thresh_db after being below it.

    rel_to="global": threshold relative to the file's maximum. Returns precise onsets: walks back from the
    crossing to the first sample above -40 dB of the local peak (attack start)."""
    m = x if x.ndim == 1 else np.mean(x, axis=0)
    mh = hp(m, hp_f, 2)
    e = envelope_db(mh, win)
    n = len(e)
    out = []
    i = 0
    gap = int(min_gap * SR)
    above = e > thresh_db
    while i < n:
        if above[i]:
            j = i
            seg = np.abs(mh[max(0, i - int(0.01 * SR)):i + int(0.004 * SR)])
            pk = seg.max() if len(seg) else 0
            k = i
            lim = max(0, i - int(0.01 * SR))
            while k > lim and abs(mh[k]) > pk * 0.01:
                k -= 1
            out.append(k)
            i = j + gap
            while i < n and above[i]:
                i += 1
        else:
            i += 1
    return out


def cut(x, start, dur, pre=0.002, fade_in=0.0003, hold=None, tau=None, fade_out=0.02):
    """Slice [start - pre, start + dur) with a short fade-in. If hold/tau are given, keep the natural sound for
    `hold` seconds after `start`, then impose an extra exponential decay (time constant tau) - shortens a
    recorded room/range tail without an audible edit."""
    s0 = max(0, int(start - pre * SR))
    s1 = int(start + dur * SR)
    y = x[..., s0:s1].copy()
    n = y.shape[-1]
    if n <= 0:
        return y
    fi = max(1, int(fade_in * SR))
    ramp = np.ones(n)
    ramp[:fi] = np.linspace(0, 1, fi)
    if hold is not None and tau is not None:
        t = (np.arange(n) - (start - s0)) / SR
        ramp *= np.where(t > hold, np.exp(-(t - hold) / tau), 1.0)
    fo = min(n, int(fade_out * SR))
    if fo > 1:
        ramp[-fo:] *= np.linspace(1, 0, fo) ** 2
    return y * ramp


def narrow(x, width=0.6):
    """Mid/side width control for a stereo (2, n) signal."""
    if x.ndim == 1:
        return x
    m = 0.5 * (x[0] + x[1])
    s = 0.5 * (x[0] - x[1]) * width
    return np.vstack([m + s, m - s])


def denoise_gate(x, floor_db=-60.0, release=0.05):
    """Gentle downward expander under floor_db (relative to peak) to drop recording hiss between events."""
    e = envelope_db(x, 0.01)
    g = np.clip((e - floor_db) / 12.0 + 1.0, 0.0, 1.0)
    k = max(1, int(release * SR))
    g = np.convolve(g, np.ones(k) / k, "same")
    return x * g


def peak_norm(x, db=-1.0):
    p = np.max(np.abs(x))
    return x * (10 ** (db / 20) / p) if p > 0 else x


def resample_pitch(x, ratio):
    """Varispeed (pitch + duration) by `ratio` (>1 = higher/shorter)."""
    if abs(ratio - 1.0) < 1e-4:
        return x
    n = x.shape[-1]
    m = max(8, int(round(n / ratio)))
    return signal.resample(x, m, axis=-1)


def match_len(x, n):
    if x.shape[-1] >= n:
        return x[..., :n]
    pad = [(0, 0)] * (x.ndim - 1) + [(0, n - x.shape[-1])]
    return np.pad(x, pad)


def band_split(x, f):
    return lp(x, f, 4), hp(x, f, 4)


def events(x, thresh_db=-26.0, min_gap=0.2, hp_f=120.0, dur=0.3, pre=0.004, fade_out=0.03, clean_db=14.0,
           spread_db=8.0, max_n=64, local_win=4.0):
    """Cut isolated one-shots (footsteps, drops...) out of a long take.

    Onsets are searched with a threshold relative to the *local* maximum (window `local_win` s) so quieter
    passages of a long walk still count. Each event runs until `dur` or just before the next onset. Events whose
    pre-roll (30 ms before the onset) is less than `clean_db` under their own peak (overlaps / noisy starts) are
    dropped, as are those more than `spread_db` away from the median peak. Returns a list of mono arrays."""
    m = x if x.ndim == 1 else np.mean(x, axis=0)
    n = len(m)
    W = int(local_win * SR)
    out_on = []
    for a in range(0, n, W):
        seg = m[a:a + W + int(0.05 * SR)]
        if len(seg) < int(0.05 * SR) or np.max(np.abs(seg)) < 1e-4:
            continue
        for o in onsets(seg, thresh_db=thresh_db, min_gap=min_gap, hp_f=hp_f):
            if o < W:
                out_on.append(a + o)
    out_on = sorted(set(out_on))
    # merge onsets closer than min_gap (window borders)
    on = []
    for o in out_on:
        if not on or o - on[-1] >= int(min_gap * SR):
            on.append(o)
    cand = []
    for i, o in enumerate(on):
        end = on[i + 1] - int(0.01 * SR) if i + 1 < len(on) else n
        length = min(int(dur * SR), end - o)
        if length < int(0.06 * SR):
            continue
        y = cut(m, o, length / SR, pre=pre, fade_out=fade_out)
        pk = 20 * np.log10(np.max(np.abs(y)) + 1e-12)
        pr = m[max(0, o - int(0.03 * SR)):max(0, o - int(0.003 * SR))]
        pre_db = 20 * np.log10(np.sqrt(np.mean(pr * pr)) + 1e-12) if len(pr) else -120.0
        if pk - pre_db < clean_db:
            continue
        cand.append((pk, y))
    if not cand:
        return []
    med = float(np.median([c[0] for c in cand]))
    keep = [y for pk, y in cand if abs(pk - med) <= spread_db]
    return keep[:max_n]
