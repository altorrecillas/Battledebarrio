"""Core DSP toolkit for Battle de Barrio offline sound design.

Everything works on float64 numpy arrays at SR (48 kHz).  Mono signals are 1-D
arrays, stereo signals are (2, n) arrays.  All randomness comes from a numpy
Generator passed in by the caller so every sound is reproducible.
"""
from __future__ import annotations

import hashlib
import math

import numpy as np
from numba import njit
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR = 48000
LN1000 = 6.907755278982137  # ln(1000): t60 -> exp decay constant


# ----------------------------------------------------------------------------
# basics
# ----------------------------------------------------------------------------
def ns(sec: float) -> int:
    return max(1, int(round(sec * SR)))


def tvec(n: int) -> np.ndarray:
    return np.arange(n) / SR


def rng_for(*keys) -> np.random.Generator:
    h = hashlib.sha256("|".join(map(str, keys)).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def db(x):
    return 20.0 * np.log10(np.maximum(np.abs(x), 1e-12))


def undb(d):
    return 10.0 ** (np.asarray(d) / 20.0)


def zeros(sec_or_n, stereo=False):
    n = sec_or_n if isinstance(sec_or_n, (int, np.integer)) else ns(sec_or_n)
    return np.zeros((2, n)) if stereo else np.zeros(n)


def length(x) -> int:
    return x.shape[-1]


def to_stereo(x):
    if x.ndim == 2:
        return x
    return np.vstack([x, x])


def to_mono(x):
    if x.ndim == 1:
        return x
    return 0.5 * (x[0] + x[1])


def fit(x, n):
    """Pad with zeros / cut to n samples along last axis."""
    cur = x.shape[-1]
    if cur == n:
        return x
    if cur > n:
        return x[..., :n].copy()
    pad = [(0, 0)] * (x.ndim - 1) + [(0, n - cur)]
    return np.pad(x, pad)


def place(dst, src, at, gain=1.0):
    """Add src into dst starting at sample index (or seconds if float)."""
    if isinstance(at, float):
        at = int(round(at * SR))
    if dst.ndim == 2 and src.ndim == 1:
        src = np.vstack([src, src])
    if dst.ndim == 1 and src.ndim == 2:
        src = to_mono(src)
    n = dst.shape[-1]
    if at >= n:
        return dst
    s0 = 0
    if at < 0:
        s0 = -at
        at = 0
    m = min(src.shape[-1] - s0, n - at)
    if m <= 0:
        return dst
    dst[..., at:at + m] += gain * src[..., s0:s0 + m]
    return dst


def place_wrap(dst, src, at, gain=1.0):
    """Add src into dst circularly (for seamless loops)."""
    if isinstance(at, float):
        at = int(round(at * SR))
    if dst.ndim == 2 and src.ndim == 1:
        src = np.vstack([src, src])
    n = dst.shape[-1]
    at %= n
    pos = 0
    m_total = src.shape[-1]
    while pos < m_total:
        m = min(m_total - pos, n - at)
        dst[..., at:at + m] += gain * src[..., pos:pos + m]
        pos += m
        at = 0
    return dst


def pan(x, p):
    """Equal power pan of mono x; p in [-1, 1]. Returns stereo."""
    a = (p + 1.0) * math.pi / 4.0
    return np.vstack([x * math.cos(a), x * math.sin(a)])


def pan_tv(x, p):
    """Time-varying equal power pan; p is an array."""
    a = (np.clip(p, -1, 1) + 1.0) * np.pi / 4.0
    return np.vstack([x * np.cos(a), x * np.sin(a)])


def widen(x, amount=0.5):
    """Mid/side width on a stereo signal (amount 0 = mono, 1 = unchanged, >1 wider)."""
    m = 0.5 * (x[0] + x[1])
    s = 0.5 * (x[0] - x[1]) * amount
    return np.vstack([m + s, m - s])


def mix(*parts):
    """mix((sig, gain), ...) -> sum with length of the longest."""
    n = max(p[0].shape[-1] for p in parts)
    stereo = any(p[0].ndim == 2 for p in parts)
    out = zeros(n, stereo)
    for p in parts:
        sig, g = p[0], p[1]
        at = p[2] if len(p) > 2 else 0
        place(out, sig, at, g)
    return out


def peak(x):
    return float(np.max(np.abs(x))) if x.size else 0.0


def norm_peak(x, target_db=-1.0):
    p = peak(x)
    if p <= 0:
        return x
    return x * (undb(target_db) / p)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) if x.size else 0.0


# ----------------------------------------------------------------------------
# noise
# ----------------------------------------------------------------------------
def white(n, rng):
    return rng.standard_normal(n)


def shaped_noise(n, rng, slope_db_oct=-3.0, fmin=15.0, fmax=None):
    """Noise with spectral slope (dB/oct) built in the FFT domain.

    The result is periodic with period n, which makes it perfect for loops.
    """
    nf = n // 2 + 1
    X = rng.standard_normal(nf) + 1j * rng.standard_normal(nf)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f = np.maximum(f, fmin)
    mag = (f / 1000.0) ** (slope_db_oct / 6.0206)
    if fmax is not None:
        mag *= 1.0 / np.sqrt(1.0 + (f / fmax) ** 8)
    X *= mag
    X[0] = 0
    x = np.fft.irfft(X, n)
    s = np.std(x)
    return x / s if s > 0 else x


def pink(n, rng, **kw):
    return shaped_noise(n, rng, -3.0, **kw)


def brown(n, rng, **kw):
    return shaped_noise(n, rng, -6.0, **kw)


def band_noise_periodic(n, rng, lo, hi, slope_db_oct=0.0):
    """Periodic band-limited noise (FFT brickwall-ish with smooth skirts)."""
    nf = n // 2 + 1
    X = rng.standard_normal(nf) + 1j * rng.standard_normal(nf)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    fsafe = np.maximum(f, 1.0)
    w = 1.0 / np.sqrt(1.0 + (lo / fsafe) ** 8) / np.sqrt(1.0 + (fsafe / hi) ** 8)
    w *= (fsafe / 1000.0) ** (slope_db_oct / 6.0206)
    X *= w
    X[0] = 0
    x = np.fft.irfft(X, n)
    s = np.std(x)
    return x / s if s > 0 else x


def smooth_random(n, rng, rate_hz=1.0, periodic=False):
    """Smooth random control signal in roughly [-1, 1] (band-limited noise)."""
    if periodic:
        x = band_noise_periodic(n, rng, 0.0001, rate_hz)
    else:
        m = max(4, int(n * rate_hz / SR * 4) + 4)
        pts = rng.standard_normal(m)
        xs = np.linspace(0, n - 1, m)
        x = np.interp(np.arange(n), xs, pts)
        x = uniform_filter1d(x, size=max(3, int(SR / max(rate_hz, 1e-3) / 4)), mode="nearest")
    s = np.max(np.abs(x))
    return x / s if s > 0 else x


# ----------------------------------------------------------------------------
# filters
# ----------------------------------------------------------------------------
def _clampf(f):
    return float(min(max(f, 5.0), SR * 0.49))


def butter(x, kind, f, order=2):
    if kind == "bandpass":
        lo, hi = _clampf(f[0]), _clampf(f[1])
        if hi <= lo * 1.01:
            hi = lo * 1.01
        sos = signal.butter(order, [lo, hi], btype="bandpass", fs=SR, output="sos")
    else:
        sos = signal.butter(order, _clampf(f), btype=kind, fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=-1)


def lp(x, f, order=2):
    return butter(x, "lowpass", f, order)


def hp(x, f, order=2):
    return butter(x, "highpass", f, order)


def bp(x, lo, hi, order=2):
    return butter(x, "bandpass", (lo, hi), order)


def lp0(x, f, order=2):
    """Zero-phase lowpass (for smoothing control signals)."""
    sos = signal.butter(order, _clampf(f), btype="lowpass", fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x, axis=-1)


def biquad_sos(kind, f0, q=0.7071, gain_db=0.0):
    f0 = _clampf(f0)
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / SR
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    if kind == "peak":
        b = [1 + alpha * A, -2 * cw, 1 - alpha * A]
        a = [1 + alpha / A, -2 * cw, 1 - alpha / A]
    elif kind == "lowshelf":
        sa = 2 * math.sqrt(A) * alpha
        b = [A * ((A + 1) - (A - 1) * cw + sa), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sa)]
        a = [(A + 1) + (A - 1) * cw + sa, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sa]
    elif kind == "highshelf":
        sa = 2 * math.sqrt(A) * alpha
        b = [A * ((A + 1) + (A - 1) * cw + sa), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sa)]
        a = [(A + 1) - (A - 1) * cw + sa, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sa]
    elif kind == "bp":  # constant 0 dB peak gain
        b = [alpha, 0.0, -alpha]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "notch":
        b = [1.0, -2 * cw, 1.0]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "lp":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "hp":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    else:
        raise ValueError(kind)
    b = np.array(b) / a[0]
    a = np.array(a) / a[0]
    return np.hstack([b, a])[None, :]


def eq(x, kind, f0, q=0.7071, gain_db=0.0):
    return signal.sosfilt(biquad_sos(kind, f0, q, gain_db), x, axis=-1)


def peq(x, *bands):
    """bands: (kind, f0, q, gain_db) tuples applied in series."""
    for b in bands:
        x = eq(x, *b)
    return x


def reson(x, f0, q):
    """Resonant bandpass (unity peak)."""
    return eq(x, "bp", f0, q)


@njit(cache=True)
def _svf_tv(x, fc, q, mode, sr):
    ic1 = 0.0
    ic2 = 0.0
    y = np.empty_like(x)
    n = x.shape[0]
    for i in range(n):
        f = fc[i]
        if f < 5.0:
            f = 5.0
        if f > 0.49 * sr:
            f = 0.49 * sr
        g = math.tan(math.pi * f / sr)
        k = 1.0 / q[i]
        a1 = 1.0 / (1.0 + g * (g + k))
        a2 = g * a1
        a3 = g * a2
        v3 = x[i] - ic2
        v1 = a1 * ic1 + a2 * v3
        v2 = ic2 + a2 * ic1 + a3 * v3
        ic1 = 2.0 * v1 - ic1
        ic2 = 2.0 * v2 - ic2
        if mode == 0:
            y[i] = v2
        elif mode == 1:
            y[i] = k * v1
        else:
            y[i] = x[i] - k * v1 - v2
    return y


def svf(x, fc, q=0.7071, mode="lp"):
    """Time-varying TPT state variable filter. fc / q scalars or arrays."""
    if x.ndim == 2:
        return np.vstack([svf(x[0], fc, q, mode), svf(x[1], fc, q, mode)])
    n = x.shape[0]
    fc = np.broadcast_to(np.asarray(fc, dtype=np.float64), (n,)).copy()
    q = np.broadcast_to(np.asarray(q, dtype=np.float64), (n,)).copy()
    m = {"lp": 0, "bp": 1, "hp": 2}[mode]
    return _svf_tv(np.ascontiguousarray(x, dtype=np.float64), fc, q, m, float(SR))


def dc_block(x, f=12.0):
    return hp(x, f, 1)


# ----------------------------------------------------------------------------
# envelopes / oscillators
# ----------------------------------------------------------------------------
def env_exp(n, tau, attack=0.0, sr=SR):
    t = np.arange(n) / sr
    e = np.exp(-t / max(tau, 1e-6))
    if attack > 0:
        e = e * (1.0 - np.exp(-t / (attack / 4.0)))
    return e


def env_t60(n, t60, attack=0.0):
    return env_exp(n, t60 / LN1000, attack)


def env_pts(n, pts):
    ts = np.array([p[0] for p in pts], dtype=float)
    vs = np.array([p[1] for p in pts], dtype=float)
    return np.interp(np.arange(n) / SR, ts, vs)


def env_pts_db(n, pts, floor_db=-120.0):
    ts = np.array([p[0] for p in pts], dtype=float)
    vs = np.array([max(p[1], floor_db) for p in pts], dtype=float)
    return undb(np.interp(np.arange(n) / SR, ts, vs))


def env_hann(n):
    return np.hanning(n) if n > 2 else np.ones(n)


def bell(n, center, width):
    t = np.arange(n) / SR
    return np.exp(-0.5 * ((t - center) / width) ** 2)


def phase_from_freq(f):
    return 2.0 * np.pi * np.cumsum(f) / SR


def sine_f(f, phase0=0.0):
    return np.sin(phase_from_freq(np.asarray(f, dtype=float)) + phase0)


def glide_exp(n, f0, f1, tau):
    """Frequency trajectory: starts at f0 and decays exponentially to f1."""
    t = np.arange(n) / SR
    return f1 + (f0 - f1) * np.exp(-t / tau)


def friedlander(n, t_pos, b=1.5, neg=0.35):
    """Friedlander blast wave (positive phase t_pos seconds) with a softened negative phase.

    p(t) = (1 - t/t*) exp(-b t / t*).  The negative lobe is attenuated by `neg`
    to keep the energy in the overpressure spike (like a close mic'd report).
    """
    t = np.arange(n) / SR
    tt = t / t_pos
    p = (1.0 - tt) * np.exp(-b * tt)
    p[p < 0] *= neg
    # 30 us rise time instead of a mathematically vertical edge
    rise = min(n, max(2, int(0.00003 * SR)))
    p[:rise] *= np.linspace(0, 1, rise)
    return p


def n_wave(n, dur, rise=0.00002):
    """Supersonic bullet N-wave of total duration dur seconds."""
    t = np.arange(n) / SR
    y = np.where(t < dur, 1.0 - 2.0 * t / dur, 0.0)
    r = max(1, int(rise * SR))
    y[:r] *= np.linspace(0, 1, r)
    end = int(dur * SR)
    if end < n:
        k = min(r, n - end)
        y[end:end + k] = np.linspace(-1, 0, k)
    return y


# ----------------------------------------------------------------------------
# modal synthesis
# ----------------------------------------------------------------------------
def modal_ir(n, freqs, t60s, amps, phases=None, rng=None):
    t = np.arange(n) / SR
    y = np.zeros(n)
    for i, (f, d, a) in enumerate(zip(freqs, t60s, amps)):
        if f <= 0 or f >= SR * 0.46 or a == 0:
            continue
        ph = phases[i] if phases is not None else (rng.uniform(0, 2 * np.pi) if rng is not None else 0.0)
        y += a * np.exp(-LN1000 * t / max(d, 1e-4)) * np.sin(2 * np.pi * f * t + ph)
    return y


def modal_hit(excitation, freqs, t60s, amps, n=None, rng=None):
    n = n or (len(excitation) + int(max(t60s) * SR))
    ir = modal_ir(n, freqs, t60s, amps, rng=rng)
    return signal.fftconvolve(excitation, ir)[:n]


def inharmonic_set(rng, f0, count, spread=(1.0, 6.0), jitter=0.04, kind="plate"):
    """Generate inharmonic mode ratios for metal-like objects."""
    if kind == "bar":
        base = np.array([1.0, 2.756, 5.404, 8.933, 13.344, 18.64, 24.81])
    elif kind == "plate":
        base = np.array([1.0, 1.59, 2.14, 2.30, 2.65, 2.92, 3.16, 3.50, 4.15, 4.62, 5.04, 5.80])
    elif kind == "tube":
        base = np.array([1.0, 2.32, 4.25, 6.63, 9.38, 12.5])
    elif kind == "bell":
        base = np.array([0.5, 1.0, 1.183, 1.506, 2.0, 2.514, 2.662, 3.011, 4.166, 5.433, 6.796])
    else:
        base = np.sort(rng.uniform(spread[0], spread[1], count))
        base[0] = 1.0
    r = base[:count] * (1.0 + rng.uniform(-jitter, jitter, min(count, len(base))))
    return f0 * r


# ----------------------------------------------------------------------------
# non-linear / dynamics
# ----------------------------------------------------------------------------
def sat(x, drive_db=6.0, asym=0.0):
    g = undb(drive_db)
    y = np.tanh(g * (x + asym * x * x))
    return y / np.tanh(g)


def softclip(x, ceiling=1.0):
    return ceiling * np.tanh(x / ceiling)


def fold(x, amount=1.0):
    return np.sin(x * amount * np.pi / 2)


def limiter(x, ceiling_db=-1.0, lookahead_ms=2.0, release_ms=80.0):
    """Offline look-ahead brickwall limiter (never exceeds ceiling)."""
    c = undb(ceiling_db)
    a = np.abs(x) if x.ndim == 1 else np.max(np.abs(x), axis=0)
    req = np.minimum(1.0, c / np.maximum(a, 1e-12))
    L = max(1, int(lookahead_ms * 1e-3 * SR))
    gmin = minimum_filter1d(req, size=2 * L + 1, mode="nearest")
    g = uniform_filter1d(gmin, size=L, mode="nearest")
    g = np.minimum(g, gmin)  # safety
    g = _release(g, math.exp(-1.0 / (release_ms * 1e-3 * SR)))
    return x * g


@njit(cache=True)
def _release(g, coef):
    out = np.empty_like(g)
    cur = g[0]
    for i in range(g.shape[0]):
        if g[i] < cur:
            cur = g[i]
        else:
            cur = g[i] + (cur - g[i]) * coef
        out[i] = cur
    return out


@njit(cache=True)
def _comp_gain(level_db, thr, ratio, knee, att, rel):
    n = level_db.shape[0]
    gr = np.empty(n)
    env = 0.0
    for i in range(n):
        over = level_db[i] - thr
        if over <= -knee / 2:
            target = 0.0
        elif over >= knee / 2:
            target = over * (1.0 - 1.0 / ratio)
        else:
            z = over + knee / 2
            target = (1.0 - 1.0 / ratio) * z * z / (2 * knee)
        if target > env:
            env = target + (env - target) * att
        else:
            env = target + (env - target) * rel
        gr[i] = env
    return gr


def compress(x, thresh_db=-18.0, ratio=4.0, attack_ms=5.0, release_ms=80.0, knee_db=6.0, makeup_db=0.0, rms_ms=0.0):
    a = np.abs(x) if x.ndim == 1 else np.max(np.abs(x), axis=0)
    if rms_ms > 0:
        a = np.sqrt(uniform_filter1d(a * a, size=max(1, int(rms_ms * 1e-3 * SR))))
    lvl = db(a)
    att = math.exp(-1.0 / (max(attack_ms, 0.01) * 1e-3 * SR))
    rel = math.exp(-1.0 / (max(release_ms, 0.01) * 1e-3 * SR))
    gr = _comp_gain(lvl, float(thresh_db), float(ratio), float(knee_db), att, rel)
    return x * undb(-gr + makeup_db)


def transient_shape(x, attack_gain_db=6.0, sustain_gain_db=0.0, fast_ms=1.0, slow_ms=30.0):
    """Envelope-difference transient shaper."""
    a = np.abs(x) if x.ndim == 1 else np.max(np.abs(x), axis=0)
    fast = _follow(a, math.exp(-1.0 / (fast_ms * 1e-3 * SR)))
    slow = _follow(a, math.exp(-1.0 / (slow_ms * 1e-3 * SR)))
    d = np.clip((fast - slow) / (fast + 1e-9), 0, 1)
    g = undb(d * attack_gain_db + (1 - d) * sustain_gain_db)
    return x * g


@njit(cache=True)
def _follow(a, coef):
    out = np.empty_like(a)
    cur = 0.0
    for i in range(a.shape[0]):
        cur = a[i] + (cur - a[i]) * coef
        out[i] = cur
    return out


# ----------------------------------------------------------------------------
# convolution / delay / pitch
# ----------------------------------------------------------------------------
def conv(x, ir, n=None):
    """Convolve mono/stereo x with mono/stereo ir."""
    if x.ndim == 1 and ir.ndim == 1:
        y = signal.fftconvolve(x, ir)
    else:
        xs = to_stereo(x)
        irs = to_stereo(ir)
        y = np.vstack([signal.fftconvolve(xs[0], irs[0]), signal.fftconvolve(xs[1], irs[1])])
    if n is not None:
        y = fit(y, n)
    return y


def delay(x, sec, n=None):
    d = int(round(sec * SR))
    y = np.pad(x, [(0, 0)] * (x.ndim - 1) + [(d, 0)])
    return fit(y, n) if n is not None else y


def resample_ratio(x, ratio):
    """Pitch/time change by playback-rate ratio (>1 = higher & shorter)."""
    from fractions import Fraction

    fr = Fraction(1.0 / ratio).limit_denominator(200)
    if fr.numerator == fr.denominator:
        return x.copy()
    return signal.resample_poly(x, fr.numerator, fr.denominator, axis=-1)


@njit(cache=True)
def _vardelay(x, dsamp):
    n = dsamp.shape[0]
    y = np.zeros(n)
    m = x.shape[0]
    for i in range(n):
        p = i - dsamp[i]
        if p < 0 or p >= m - 1:
            continue
        k = int(p)
        f = p - k
        y[i] = x[k] * (1.0 - f) + x[k + 1] * f
    return y


def moving_source(x, path_xyz, n_out=None, c=343.0, ref=1.0, air=True, stereo=True, min_dist=0.5):
    """Render mono x emitted by a moving source to a listener at the origin facing -Z.

    path_xyz: (3, n_out) source positions per output sample.  Applies propagation
    delay (doppler), 1/r spreading, air absorption and equal power panning.
    """
    n_out = n_out or path_xyz.shape[1]
    P = path_xyz[:, :n_out]
    d = np.maximum(np.sqrt(np.sum(P * P, axis=0)), min_dist)
    y = _vardelay(np.ascontiguousarray(x, dtype=np.float64), d / c * SR)
    y = y * (ref / d)
    if air:
        fc = np.clip(18000.0 * (12.0 / (d + 12.0)) ** 0.9, 1200.0, 18000.0)
        y = svf(y, fc, 0.6, "lp")
    if not stereo:
        return y
    az = np.arctan2(P[0], -P[2])  # + = right
    return pan_tv(y, np.sin(az) * 0.85)


def karplus(n, freq, decay_t60=2.0, bright=0.5, pick_pos=0.18, rng=None, excitation=None):
    """Extended Karplus-Strong plucked string."""
    rng = rng or np.random.default_rng(0)
    N = SR / freq
    L = int(math.floor(N - 0.5))
    frac = N - 0.5 - L
    ex_len = max(2, L)
    if excitation is None:
        ex = rng.uniform(-1, 1, ex_len)
        ex = lp(ex, 1500 + 9000 * bright, 1)
        # pick position comb
        k = max(1, int(pick_pos * ex_len))
        ex = ex - np.roll(ex, k) * 0.9
    else:
        ex = fit(excitation, ex_len)
    # loop gain per period from desired T60
    g = 10 ** (-3.0 / (decay_t60 * freq))
    s = 0.5 - 0.42 * bright  # loop lowpass amount
    apc = (1 - frac) / (1 + frac)
    return _ks(n, ex, L, g, s, apc)


@njit(cache=True)
def _ks(n, ex, L, g, s, apc):
    buf = np.zeros(L + 2)
    y = np.zeros(n)
    for i in range(min(L, ex.shape[0])):
        buf[i] = ex[i]
    idx = 0
    prev = 0.0
    ap_x1 = 0.0
    ap_y1 = 0.0
    for i in range(n):
        out = buf[idx]
        # two-point averaging lowpass with brightness control
        lpv = (1.0 - s) * out + s * prev
        prev = out
        # first-order allpass for fractional delay tuning
        apo = apc * lpv + ap_x1 - apc * ap_y1
        ap_x1 = lpv
        ap_y1 = apo
        buf[idx] = apo * g
        y[i] = out
        idx += 1
        if idx >= L:
            idx = 0
    return y


# ----------------------------------------------------------------------------
# finishing
# ----------------------------------------------------------------------------
def fade(x, fin=0.0, fout=0.0, curve=2.0):
    x = x.copy()
    n = x.shape[-1]
    if fin > 0:
        k = min(n, max(1, int(fin * SR)))
        x[..., :k] *= np.linspace(0, 1, k) ** curve
    if fout > 0:
        k = min(n, max(1, int(fout * SR)))
        x[..., n - k:] *= np.linspace(1, 0, k) ** curve
    return x


def trim_tail(x, thresh_db=-72.0, keep=0.02):
    a = np.abs(x) if x.ndim == 1 else np.max(np.abs(x), axis=0)
    p = np.max(a) if a.size else 0
    if p <= 0:
        return x
    idx = np.nonzero(a > p * undb(thresh_db))[0]
    if idx.size == 0:
        return x
    end = min(x.shape[-1], idx[-1] + int(keep * SR))
    return x[..., :end]


def finish(x, fout=0.02, dc=True, trim=True, thresh_db=-70.0):
    if dc:
        x = dc_block(x, 10.0)
    if trim:
        x = trim_tail(x, thresh_db)
    return fade(x, 0.0, fout)


def loop_seam_fix(x, xf=0.05):
    """Crossfade the end of x into its beginning (equal power).  Returns len - xf."""
    k = int(xf * SR)
    n = x.shape[-1]
    head = x[..., :k].copy()
    tail = x[..., n - k:].copy()
    t = np.linspace(0, 1, k)
    fi = np.sin(t * np.pi / 2)
    fo = np.cos(t * np.pi / 2)
    y = x[..., :n - k].copy()
    y[..., :k] = head * fi + tail * fo
    return y


def limiter_tp(x, ceiling_db=-1.5, lookahead_ms=1.5, release_ms=60.0, os=4):
    """True-peak look-ahead limiter: the gain is computed on a 4x oversampled copy (inter-sample peaks), then
    applied to the original. Keeps heavily saturated material (gunshots) under the ceiling after decoding."""
    from scipy.signal import resample_poly

    c = undb(ceiling_db)
    up = resample_poly(x, os, 1, axis=-1)
    a = np.abs(up) if up.ndim == 1 else np.max(np.abs(up), axis=0)
    n = x.shape[-1]
    a = a[: n * os]
    if a.shape[0] < n * os:
        a = np.pad(a, (0, n * os - a.shape[0]))
    a = a.reshape(n, os).max(axis=1)
    req = np.minimum(1.0, c / np.maximum(a, 1e-12))
    L = max(1, int(lookahead_ms * 1e-3 * SR))
    gmin = minimum_filter1d(req, size=2 * L + 1, mode="nearest")
    g = uniform_filter1d(gmin, size=L, mode="nearest")
    g = np.minimum(g, gmin)
    g = _release(g, math.exp(-1.0 / (release_ms * 1e-3 * SR)))
    return x * g
