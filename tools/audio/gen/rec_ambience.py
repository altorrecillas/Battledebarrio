"""Ambiente grabado (CC0, BigSoundBank — ver sources.py).

Compartido por todos los mapas (sustituye a los sintéticos del mismo nombre):
  amb.dog        perros reales ladrando, filtrados como lejanos (aire + un poco de reverberación de calle)
  amb.bell       campana de iglesia real (una campanada / toque de horas), lejana
  amb.sparrow    gorriones reales (bandada piando en un arbusto)
Nuevos:
  amb.swallows        golondrinas reales (frases cortas)
  amb.rooster         gallo lejano
  amb.sparrows_flee   bandada de gorriones que sale volando (tras una explosión)
Cama sonora de Albanchez (pueblo de montaña, muy tranquilo), en bucle:
  amb.alb.cicadas   chicharras
  amb.alb.country   campo: rumor lejano, grillos y pájaros
  amb.alb.swallows  golondrinas y mirlos en una calle
  amb.alb.wind      viento suave en matorral
  amb.alb.fountain  caño de agua de un pilar (emisor posicional)
Los vencejos no tienen grabación CC0 localizable: «amb.swifts» sigue siendo sintético.
"""
from __future__ import annotations

import functools

import numpy as np

from lib import rec
from lib.dsp import SR, conv, eq, hp, lp, ns
from lib.ir import street_ir
from lib.registry import sound


@functools.lru_cache(maxsize=None)
def _src(sid, stereo=False):
    x = rec.bsb(sid, stereo=stereo) if stereo else rec.bsb(sid, mono=True)
    x = hp(x - np.mean(x, axis=-1, keepdims=True), 30.0, 2)
    return x / (np.max(np.abs(x)) + 1e-12)


def make_loop(x, start, L, xf=2.0):
    """Seamless loop of length L from x[start:start+L+xf]: the tail is equal-power crossfaded onto the head."""
    a = int(start * SR)
    n, m = ns(L), ns(xf)
    seg = x[..., a:a + n + m].copy()
    if seg.shape[-1] < n + m:
        raise rec.MissingSource("loop source too short")
    t = np.linspace(0, np.pi / 2, m)
    head = seg[..., :m] * np.sin(t) + seg[..., n:n + m] * np.cos(t)
    out = seg[..., :n].copy()
    out[..., :m] = head
    return out


def _st(x):
    return x if x.ndim == 2 else np.vstack([x, x])


def _far(rng, y, lp_f=4200, wet=0.35, width=12.0):
    """Distant one-shot: air absorption, less low end, a bit of street reverberation."""
    y = lp(hp(y, 180, 2), lp_f, 2)
    ir = street_ir(rng, dur=1.6, width=width, rt60=1.3, far=1.0)
    w = conv(y, ir if ir.ndim == 1 else ir[0], len(y) + ns(1.2))
    d = np.pad(y, (0, len(w) - len(y)))
    return d + wet * w * (np.max(np.abs(d)) / (np.max(np.abs(w)) + 1e-12))


def _phrase(sid, v, dur, thr=-22.0, gap=0.6):
    """A phrase (bark, crow, chirps) starting at the v-th clean onset of a take."""
    x = _src(sid)
    on = rec.onsets(x, thresh_db=thr, min_gap=gap, hp_f=300)
    o = on[v % len(on)] if on else 0
    d = min(dur, len(x) / SR - o / SR)
    return rec.cut(x, o, d, pre=0.02, fade_in=0.01, fade_out=min(0.4, d * 0.3))


DOGS = [("2352", 0), ("2353", 1), ("0612", 2), ("1061", 3), ("2354", 0), ("0612", 6)]
ROOSTERS = [("0104", 0), ("0283", 0), ("0474", 1)]


def dog(rng, v):
    sid, k = DOGS[v % len(DOGS)]
    return _far(rng, _phrase(sid, k, rng.uniform(1.6, 2.6)), lp_f=3800)


def rooster(rng, v):
    sid, k = ROOSTERS[v % len(ROOSTERS)]
    return _far(rng, _phrase(sid, k, 3.2, thr=-20, gap=1.5), lp_f=4500, wet=0.3)


def bell(rng, v):
    if v == 0:
        x = _src("3446")
        on = rec.onsets(x, thresh_db=-20, min_gap=1.0, hp_f=200)
        y = rec.cut(x, on[0] if on else 0, 7.5, pre=0.01, fade_out=1.0)
    else:
        x = _src("0135")
        on = rec.onsets(x, thresh_db=-20, min_gap=1.0, hp_f=200)
        y = rec.cut(x, on[0] if on else 0, 9.0, pre=0.01, fade_out=1.5)
    return _far(rng, y, lp_f=5000, wet=0.25, width=20.0)


def sparrow(rng, v):
    x = _src("1068")
    a = ns(3.0 + v * 9.7)
    y = x[a:a + ns(2.6)].copy()
    y[:ns(0.15)] *= np.linspace(0, 1, ns(0.15))
    y[-ns(0.4):] *= np.linspace(1, 0, ns(0.4)) ** 2
    return hp(y, 900, 2)


def swallows(rng, v):
    y = _phrase("1015", v * 2 + 1, 2.8, thr=-20, gap=1.2)
    return hp(y, 700, 2)


def sparrows_flee(rng, v):
    x = _src("1067")
    e = rec.envelope_db(x, 0.05)
    pk = int(np.argmax(e))
    y = x[max(0, pk - ns(0.6)):pk + ns(3.4)].copy()
    y[:ns(0.1)] *= np.linspace(0, 1, ns(0.1))
    y[-ns(0.8):] *= np.linspace(1, 0, ns(0.8)) ** 2
    return hp(y, 250, 2)


def bed(sid, start, L, hp_f=40, lp_f=None, tilt=None):
    x = _st(_src(sid, stereo=True))
    y = make_loop(x, start, L)
    y = hp(y, hp_f, 2)
    if lp_f:
        y = lp(y, lp_f, 2)
    if tilt:
        y = eq(y, "highshelf", tilt[0], 0.7, tilt[1])
    return y


def _avail():
    return rec.has_bsb("3002", "1911", "3572", "0907", "0913", "1015", "1067", "1068", "3446", "0135", "0104", "0283",
                       "0474", "2352", "2353", "2354", "0612", "1061")


def _register():
    one = dict(cat="ambience", q=4)
    sound("amb.dog", variants=6, norm=("lufs", -24.0, -1.0), desc="real dog barks, distant", **one)(dog)
    sound("amb.rooster", variants=3, norm=("lufs", -24.0, -1.0), desc="rooster crowing, distant", **one)(rooster)
    sound("amb.bell", variants=2, norm=("lufs", -22.0, -1.0), desc="church bell, distant", **one)(bell)
    sound("amb.sparrow", variants=4, norm=("lufs", -26.0, -1.0), desc="real sparrows chirping", **one)(sparrow)
    sound("amb.swallows", variants=3, norm=("lufs", -26.0, -1.0), desc="real swallows (golondrinas)", **one)(swallows)
    sound("amb.sparrows_flee", variants=1, norm=("lufs", -22.0, -1.0), desc="sparrow flock flying off", **one)(sparrows_flee)
    bedopt = dict(cat="ambience", stereo=True, loop=True, q=3)
    sound("amb.alb.cicadas", variants=1, norm=("int", -31.0, -3.0), desc="Albanchez: cicadas (40 s loop)", **bedopt)(
        lambda r, v: bed("3002", 4.0, 40.0, hp_f=500, lp_f=11000))
    sound("amb.alb.country", variants=1, norm=("int", -30.0, -3.0), desc="Albanchez: countryside, crickets, birds (50 s loop)",
          **bedopt)(lambda r, v: bed("1911", 20.0, 50.0, hp_f=60))
    sound("amb.alb.swallows", variants=1, norm=("int", -32.0, -3.0), desc="Albanchez: swallows and blackbirds (40 s loop)",
          **bedopt)(lambda r, v: bed("3572", 30.0, 40.0, hp_f=250))
    sound("amb.alb.wind", variants=1, norm=("int", -33.0, -3.0), desc="Albanchez: soft wind in scrub (45 s loop)", **bedopt)(
        lambda r, v: bed("0907", 40.0, 45.0, hp_f=50, tilt=(6000, -3.0)))
    sound("amb.alb.fountain", variants=1, cat="ambience", loop=True, norm=("int", -24.0, -3.0), q=4, aliases=("amb.pilar",),
          desc="Albanchez: spout of a village water trough (positional, 20 s loop)")(
        lambda r, v: make_loop(_src("0913"), 10.0, 20.0, xf=1.5))


if _avail():
    _register()
