"""Objective checks + spectrogram sheets (we cannot listen, so we look and measure)."""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy import signal  # noqa: E402

from .dsp import SR, to_mono  # noqa: E402

# ITU-R BS.1770 K-weighting at 48 kHz
_K1_B = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285])
_K1_A = np.array([1.0, -1.69065929318241, 0.73248077421585])
_K2_B = np.array([1.0, -2.0, 1.0])
_K2_A = np.array([1.0, -1.99004745483398, 0.99007225036621])


def kweight(x):
    y = signal.lfilter(_K1_B, _K1_A, x, axis=-1)
    return signal.lfilter(_K2_B, _K2_A, y, axis=-1)


def _ms_channels(x):
    k = kweight(x)
    if k.ndim == 1:
        return k * k
    return np.sum(k * k, axis=0)


def momentary_max(x, win=0.4):
    """Max momentary loudness (LUFS) with a sliding window, zero padded."""
    e = _ms_channels(x)
    w = int(win * SR)
    e = np.pad(e, (w, w))
    c = np.cumsum(e)
    ms = (c[w:] - c[:-w]) / w
    m = float(np.max(ms)) if ms.size else 0.0
    return -0.691 + 10 * math.log10(max(m, 1e-20))


def short_max(x, win=0.05):
    return momentary_max(x, win)


def integrated(x):
    """Gated integrated loudness (BS.1770-4)."""
    e = _ms_channels(x)
    w = int(0.4 * SR)
    hop = int(0.1 * SR)
    if len(e) < w:
        return momentary_max(x)
    c = np.concatenate([[0.0], np.cumsum(e)])
    starts = np.arange(0, len(e) - w + 1, hop)
    blocks = (c[starts + w] - c[starts]) / w
    lk = -0.691 + 10 * np.log10(np.maximum(blocks, 1e-20))
    g = blocks[lk > -70]
    if g.size == 0:
        return -70.0
    rel = -0.691 + 10 * math.log10(np.mean(g)) - 10
    g2 = blocks[(lk > -70) & (lk > rel)]
    if g2.size == 0:
        return -70.0
    return -0.691 + 10 * math.log10(np.mean(g2))


def true_peak(x):
    up = signal.resample_poly(x, 4, 1, axis=-1)
    return float(np.max(np.abs(up))) if up.size else 0.0


def band_energy(x):
    """Exact energy split per band (full-length FFT, no window: transients at t=0 count fully)."""
    m = to_mono(x)
    p = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1.0 / SR)
    tot = np.sum(p) + 1e-20
    bands = {"sub<60": (0, 60), "low60-250": (60, 250), "mid250-2k": (250, 2000), "hi2k-8k": (2000, 8000), "air>8k": (8000, 24000)}
    out = {k: float(np.sum(p[(f >= lo) & (f < hi)]) / tot) for k, (lo, hi) in bands.items()}
    out["centroid"] = float(np.sum(f * p) / tot)
    return out


def metrics(x):
    a = np.abs(x)
    pk = float(np.max(a)) if a.size else 0.0
    r = float(np.sqrt(np.mean(np.square(x)))) if x.size else 0.0
    m = {
        "dur": x.shape[-1] / SR,
        "ch": 1 if x.ndim == 1 else x.shape[0],
        "peak_db": 20 * math.log10(max(pk, 1e-12)),
        "tp_db": 20 * math.log10(max(true_peak(x), 1e-12)),
        "rms_db": 20 * math.log10(max(r, 1e-12)),
        "lufs_m": momentary_max(x),
        "lufs_s50": short_max(x, 0.05),
        "lufs_i": integrated(x),
        "dc": float(np.mean(x)),
        "clip": int(np.sum(a >= 0.999)),
        "start_abs": float(np.max(np.abs(x[..., :4]))) if x.shape[-1] >= 4 else 0.0,
        "end_abs": float(np.max(np.abs(x[..., -4:]))) if x.shape[-1] >= 4 else 0.0,
    }
    m["crest_db"] = m["peak_db"] - m["rms_db"]
    mm = to_mono(x)
    w = max(1, int(0.05 * SR))
    if len(mm) > w:
        c = np.concatenate([[0.0], np.cumsum(mm * mm)])
        r50 = float(np.max((c[w:] - c[:-w]) / w))
    else:
        r50 = float(np.mean(mm * mm))
    m["rms50_db"] = 10 * math.log10(max(r50, 1e-20))
    m.update(band_energy(x))
    return m


def loop_seam(x):
    """Discontinuity at the loop point relative to typical sample-to-sample step."""
    m = to_mono(x)
    d = np.abs(np.diff(m))
    typical = np.percentile(d, 99) + 1e-12
    jump = abs(m[0] - m[-1])
    # RMS continuity (50 ms windows)
    w = int(0.05 * SR)
    r0 = np.sqrt(np.mean(m[:w] ** 2)) + 1e-12
    r1 = np.sqrt(np.mean(m[-w:] ** 2)) + 1e-12
    return {"jump_ratio": float(jump / typical), "rms_ratio_db": float(20 * math.log10(r1 / r0))}


def plot_sheet(items, path, cols=4, title=None, fmax=20000, cell_w=4.2, cell_h=3.3, dyn=80):
    """items: list of (label, signal).  Each cell: waveform on top, log-f spectrogram below."""
    nitems = len(items)
    cols = min(cols, max(1, nitems))
    rows = int(math.ceil(nitems / cols))
    fig = plt.figure(figsize=(cell_w * cols, cell_h * rows), dpi=80)
    fig.patch.set_facecolor("#111")
    for i, (label, x) in enumerate(items):
        m = to_mono(x)
        r, c = divmod(i, cols)
        x0 = c / cols
        y0 = 1 - (r + 1) / rows
        w = 1 / cols
        h = 1 / rows
        axw = fig.add_axes([x0 + 0.06 * w, y0 + 0.62 * h, 0.9 * w, 0.26 * h])
        axs = fig.add_axes([x0 + 0.06 * w, y0 + 0.08 * h, 0.9 * w, 0.52 * h])
        t = np.arange(len(m)) / SR
        if x.ndim == 2:
            axw.plot(t, x[0], lw=0.4, color="#5fd3ff", alpha=0.8)
            axw.plot(t, -np.abs(x[1]), lw=0.4, color="#ffb35f", alpha=0.6)
        else:
            axw.plot(t, m, lw=0.4, color="#5fd3ff")
        axw.set_xlim(0, t[-1] if len(t) else 1)
        yl = max(0.05, float(np.max(np.abs(x)))) * 1.05
        axw.set_ylim(-yl, yl)
        axw.set_facecolor("#1b1b1b")
        axw.tick_params(colors="#aaa", labelsize=6)
        pk = 20 * math.log10(max(np.max(np.abs(x)), 1e-9))
        try:
            lm = momentary_max(x)
        except Exception:
            lm = float("nan")
        axw.set_title(f"{label}  {len(m)/SR:.2f}s  pk {pk:.1f}dB  M {lm:.1f}LUFS", color="#eee", fontsize=7, loc="left")
        nper = 512 if len(m) < SR * 2 else 2048
        nper = min(nper, max(64, len(m)))
        f, tt, S = signal.spectrogram(m, SR, nperseg=nper, noverlap=int(nper * 0.85), window="hann", mode="magnitude")
        S = 20 * np.log10(np.maximum(S, 1e-10))
        top = np.max(S) if S.size else 0
        f = np.maximum(f, 1)
        axs.pcolormesh(tt, f, S, vmin=top - dyn, vmax=top, cmap="magma", shading="auto")
        axs.set_yscale("log")
        axs.set_ylim(30, fmax)
        axs.set_xlim(0, len(m) / SR)
        axs.tick_params(colors="#aaa", labelsize=6)
        axs.set_yticks([50, 100, 200, 500, 1000, 2000, 5000, 10000])
        axs.set_yticklabels(["50", "100", "200", "500", "1k", "2k", "5k", "10k"])
    if title:
        fig.suptitle(title, color="#fff", fontsize=10)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def plot_spectrum_compare(items, path, title=None):
    """Average spectra (1/6 oct smoothed) of several signals on one log-f plot."""
    fig, ax = plt.subplots(figsize=(10, 5), dpi=80)
    fig.patch.set_facecolor("#111")
    ax.set_facecolor("#1b1b1b")
    for label, x in items:
        m = to_mono(x)
        m = np.pad(m, (4096, 4096))  # so the window taper does not hide the onset
        f, p = signal.welch(m, SR, nperseg=min(8192, len(m)), scaling="spectrum")
        p = 10 * np.log10(np.maximum(p, 1e-20))
        # smooth on log axis
        lf = np.log2(np.maximum(f, 1))
        ps = np.copy(p)
        for i in range(len(f)):
            sel = np.abs(lf - lf[i]) < 1 / 12
            ps[i] = 10 * np.log10(np.mean(10 ** (p[sel] / 10)))
        ax.semilogx(np.maximum(f, 1), ps, lw=1, label=label)
    ax.set_xlim(25, 20000)
    ax.grid(True, which="both", color="#333", lw=0.4)
    ax.tick_params(colors="#aaa")
    ax.legend(fontsize=7, facecolor="#222", labelcolor="#ddd")
    if title:
        ax.set_title(title, color="#eee")
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def plot_zoom(items, path, t0=0.0, t1=0.15, title=None):
    """Zoomed waveform view (first ms of transients) for several signals."""
    fig, axs = plt.subplots(len(items), 1, figsize=(10, 1.6 * len(items)), dpi=80, squeeze=False)
    fig.patch.set_facecolor("#111")
    for ax, (label, x) in zip(axs[:, 0], items):
        m = to_mono(x)
        a, b = int(t0 * SR), int(t1 * SR)
        t = np.arange(a, min(b, len(m))) / SR * 1000
        ax.plot(t, m[a:b][: len(t)], lw=0.6, color="#5fd3ff")
        ax.set_facecolor("#1b1b1b")
        ax.tick_params(colors="#aaa", labelsize=6)
        ax.set_title(label, color="#eee", fontsize=7, loc="left")
        ax.set_ylim(-1.05, 1.05)
    axs[-1, 0].set_xlabel("ms", color="#aaa")
    if title:
        fig.suptitle(title, color="#fff")
    fig.tight_layout()
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)
