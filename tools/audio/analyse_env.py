"""Objective look at tools/audio/_build/capture/env.wav (written by capture_env.mjs).

Per space, on the first player shot of its segment:
  M max      momentary loudness max (BS.1770, 400 ms)
  T20→RT60   decay of the Schroeder backward integral between -5 and -25 dB, extrapolated to 60 dB
  EDT        early decay time (0 to -10 dB, ×6)
  echo       strongest autocorrelation peak of the 40-400 ms after the shot (flutter / slapback period)
  L/R corr   inter-channel correlation of the tail (lower = wider)
Usage: tools/audio/.venv/bin/python -I tools/audio/analyse_env.py
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import analysis as A  # noqa: E402

CAP = os.path.join(HERE, "_build", "capture")
x, sr = sf.read(os.path.join(CAP, "env.wav"), always_2d=True)
x = x.T
meta = json.load(open(os.path.join(CAP, "env.json")))
marks = meta["marks"]


def schroeder(y):
    e = np.cumsum((y ** 2)[::-1])[::-1]
    return 10 * np.log10(e / (e[0] + 1e-20) + 1e-20)


def t_at(curve, db):
    i = np.argmax(curve <= db)
    return i / sr if curve[i] <= db else np.nan


def shot_metrics(seg):
    m = seg.mean(axis=0)
    on = int(np.argmax(np.abs(m) > 0.05 * np.max(np.abs(m))))
    y = m[on:]
    sc = schroeder(y)
    t5, t25, t10 = t_at(sc, -5), t_at(sc, -25), t_at(sc, -10)
    tail = y[int(0.04 * sr):int(0.4 * sr)]
    tail = tail - tail.mean()
    nf = 1 << int(np.ceil(np.log2(2 * len(tail))))
    F = np.fft.rfft(tail, nf)
    ac = np.fft.irfft(F * np.conj(F), nf)[:len(tail)]
    ac /= ac[0] + 1e-20
    lo, hi = int(0.008 * sr), int(0.3 * sr)
    k = lo + int(np.argmax(ac[lo:hi]))
    tl = seg[:, on + int(0.08 * sr):on + int(0.8 * sr)]
    corr = float(np.corrcoef(tl[0], tl[1])[0, 1]) if tl.shape[1] > 10 else float("nan")
    return [A.momentary_max(seg), 3 * (t25 - t5), 6 * t10, k / sr * 1000, ac[k], corr]


# the three single shots of each space (1.6 s apart); the fire / tail variants are round-robin, so the
# composite metrics are averaged over the three
rows = []
for i, (t, label) in enumerate(marks):
    if "player AR" not in label:
        continue
    ms = []
    for k in range(3):
        a = int((t + 1.6 * k) * sr)
        ms.append(shot_metrics(x[:, a:a + int(1.55 * sr)]))
    ms = np.array(ms)
    rows.append((label.split(":")[0], *ms.mean(axis=0), ms[:, 1].std(), ms[:, 2].std()))

print(f"{'space':22s} {'M max':>7s} {'RT60(T20)':>12s} {'EDT':>11s} {'echo ms':>8s} {'ac':>5s} {'L/R corr':>8s}   (mean of 3 shots ± sd)")
for r in rows:
    print(f"{r[0]:22s} {r[1]:7.1f} {r[2]:6.2f}±{r[7]:4.2f} {r[3]:5.2f}±{r[8]:4.2f} {r[4]:8.1f} {r[5]:5.2f} {r[6]:8.2f}")
print(json.dumps(meta["stats"], indent=0)[:1500])
