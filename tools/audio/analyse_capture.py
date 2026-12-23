"""Analyse a runtime capture (capture_mix.mjs): loudness over time per scenario segment + spectrogram sheet."""
import json
import os
import sys

import numpy as np
import soundfile as sf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import signal

sys.path.insert(0, os.path.dirname(__file__))
from lib import analysis as A  # noqa: E402

base = os.path.join(os.path.dirname(__file__), "_build", "capture")
x, sr = sf.read(os.path.join(base, "scenario.wav"), always_2d=True)
meta = json.load(open(os.path.join(base, "scenario.json")))
marks = meta["marks"]
m = x.mean(1)
# momentary loudness (400 ms, 100 ms hop) on the K-weighted signal
kw = np.vstack([A.kweight(x[:, 0]), A.kweight(x[:, 1])])
hop = int(0.1 * sr)
win = int(0.4 * sr)
t_l, lufs = [], []
for i in range(0, x.shape[0] - win, hop):
    e = np.mean(kw[:, i:i + win] ** 2) * 2
    t_l.append((i + win / 2) / sr)
    lufs.append(-0.691 + 10 * np.log10(e + 1e-12))
t_l = np.array(t_l)
lufs = np.array(lufs)
ends = [mk[0] for mk in marks[1:]] + [x.shape[0] / sr]
rows = []
for (t0, label), t1 in zip(marks, ends):
    a, b = int(t0 * sr), int(t1 * sr)
    seg = x[a:b]
    pk = 20 * np.log10(np.max(np.abs(seg)) + 1e-12)
    # only windows that lie completely inside the segment (no leakage from the next event)
    sel = (t_l - 0.2 >= t0) & (t_l + 0.2 <= t1)
    mm = lufs[sel].max() if sel.any() else -99
    med = np.median(lufs[sel]) if sel.any() else -99
    clip = int(np.sum(np.abs(seg) > 0.995))
    # 50 ms K-weighted maximum: transients (steps, clicks) that the 400 ms window smooths away
    s50 = A.momentary_max(seg.T, 0.05) if seg.shape[0] > int(0.05 * sr) else -99
    rows.append((t0, label, pk, mm, med, clip))
    print(f"{t0:6.2f}s  {label:40s} peak {pk:6.1f} dBFS  M max {mm:6.1f}  M median {med:6.1f}  S50 max {s50:6.1f} LUFS  clip {clip}")

fig, ax = plt.subplots(2, 1, figsize=(16, 7), sharex=True, gridspec_kw=dict(height_ratios=[1, 1.4]))
fig.patch.set_facecolor("#111")
for a_ in ax:
    a_.set_facecolor("#181818")
    a_.tick_params(colors="#aaa", labelsize=8)
ax[0].plot(t_l, lufs, color="#4fb3ff", lw=1)
ax[0].set_ylim(-60, 0)
ax[0].set_ylabel("momentary LUFS", color="#aaa")
ax[0].grid(alpha=0.15)
for t0, label, pk, mm, med, clip in rows:
    for a_ in ax:
        a_.axvline(t0, color="#f0a830", lw=0.8, alpha=0.6)
    ax[0].text(t0 + 0.05, -5, label, color="#f0a830", fontsize=7, rotation=0, va="top")
f, tt, S = signal.spectrogram(m, sr, nperseg=2048, noverlap=1536)
S = 10 * np.log10(S + 1e-14)
ax[1].pcolormesh(tt, f, S, shading="auto", cmap="magma", vmin=S.max() - 80, vmax=S.max())
ax[1].set_yscale("symlog", linthresh=200)
ax[1].set_ylim(30, sr / 2)
ax[1].set_ylabel("Hz", color="#aaa")
ax[1].set_xlabel("s", color="#aaa")
fig.suptitle("runtime mix capture (AudioSystem master, headless Chromium)", color="#ddd")
fig.tight_layout()
out = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "renders", "audio", "runtime_scenario.png")
fig.savefig(out, dpi=90)
print("wrote", os.path.normpath(out))
