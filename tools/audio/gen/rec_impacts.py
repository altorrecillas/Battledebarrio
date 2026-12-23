"""Impactos, balas, explosiones, granada y cuchillo con capas grabadas (CC0, ver sources.py).

Cada sonido mezcla la versión sintética (gen/impacts.py, gen/explosions.py, gen/mechanics.py: el chasquido
supersónico del impacto, la cola urbana de la explosión...) con una o varias capas reales del material:
  impact.<material>   Kenney «Impact Sounds» (roca, metal, chapa, madera, vidrio, blando, puñetazo), madera que
                      cruje y golpes de madera (OpenGameArt), roturas y caídas (OpenGameArt), bombillas que
                      estallan, salpicaduras, pala en tierra y piedras que caen (BigSoundBank)
  bullet.crack        latigazos reales (un latigazo es literalmente un pequeño estampido supersónico)
  bullet.whizz        silbidos reales de vara / tubo acelerados + el sintético
  bullet.ricochet     tintineo metálico real + silbido sintético
  explosion.*         estampidos reales de un cañón agrícola espantapájaros a 10, 150 y 250 m y lejano, petardos
                      (transitorio), piedras que caen (escombros) + núcleo y cola sintéticos
  grenade.*           mosquetón metálico (anilla), latigazo de vara (lanzamiento), bola de metal sobre baldosa (rebote)
  melee.*, wpn.draw_knife   silbidos de vara, puñetazos, cuchillo raspando piedra, cuchillo desenvainado
"""
from __future__ import annotations

import functools

import numpy as np

from gen import explosions as SE
from gen import impacts as SI
from gen import mechanics as SM
from lib import foley as F
from lib import rec
from lib.dsp import SR, eq, fit, hp, limiter, lp, ns, place, sat, undb
from lib.registry import sound

KI = "kenney_impact-sounds"
KR = "kenney_rpg-audio"
RD = "oga_breaking_rubberduck"
WC = "oga_wood_cracks"
BM = "oga_metal_impacts_bmac"


@functools.lru_cache(maxsize=None)
def _src(key):
    pid, name = key.split(":", 1)
    x = rec.bsb(name, mono=True) if pid == "bsb" else rec.load(pid, name, mono=True)
    x = hp(x - np.mean(x), 30.0, 2)
    return x / (np.max(np.abs(x)) + 1e-12)


def _u(x):
    return x / (np.max(np.abs(x)) + 1e-12)


def hit(key, dur, k=0, thr=-30.0, pre=0.001, tau=None, pitch=1.0, hp_f=200.0):
    """The k-th hit of a take (onset-aligned), `dur` seconds, optional extra decay and varispeed."""
    x = _src(key)
    on = rec.onsets(x, thresh_db=thr, min_gap=0.05, hp_f=hp_f)
    o = on[min(k, len(on) - 1)] if on else 0
    d = min(dur, len(x) / SR - o / SR)
    y = rec.cut(x, o, d, pre=pre, hold=(d * 0.35 if tau else None), tau=tau, fade_out=min(0.05, d * 0.3))
    if pitch != 1.0:
        y = rec.resample_pitch(y, pitch)
    return y


def mix(n, *parts):
    y = np.zeros(n)
    for at, s, g in parts:
        place(y, s, int(at * SR), g)
    return y


def pick(keys, v):
    return keys[v % len(keys)]


# ------------------------------------------------------------------------------------------------ impacts
def K(name, n=5):
    return [f"{KI}:{name}_{i:03d}.ogg" for i in range(n)]


MAT = {
    "concrete": dict(keys=K("impactMining") + [f"{RD}:bfh1_rock_hit_01.ogg"], dur=0.35, g=0.8, pitch=(0.95, 1.1)),
    "brick": dict(keys=[f"{RD}:bfh1_rock_breaking_0{i}.ogg" for i in (1, 2, 3)] + K("impactMining"), dur=0.45, g=0.8,
                  pitch=(0.85, 0.95)),
    "plaster": dict(keys=K("impactSoft_heavy"), dur=0.3, g=0.7, pitch=(1.0, 1.15), extra=("rock", 0.35)),
    "tile": dict(keys=K("impactMining"), dur=0.3, g=0.6, pitch=(1.15, 1.3), extra=("glass_light", 0.25)),
    "metal": dict(keys=K("impactMetal_medium") + K("impactPlate_medium") + [f"{RD}:bfh1_metal_hit_0{i}.ogg" for i in range(1, 7)]
                  + [f"{BM}:clink2.wav", f"{BM}:bing1.wav"], dur=0.6, g=0.9, pitch=(0.95, 1.1)),
    "wood": dict(keys=[f"{WC}:impactwood{i:02d}.mp3.flac" for i in range(1, 26)] + K("impactWood_heavy"), dur=0.4, g=0.9,
                 pitch=(0.95, 1.08), extra=("crack", 0.3)),
    "glass": dict(keys=[f"bsb:{i}" for i in ("2039", "2040", "2041", "2042", "2043", "2044", "2045")] + K("impactGlass_heavy"),
                  dur=0.9, g=0.9, pitch=(0.95, 1.1)),
    "dirt": dict(keys=K("impactSoft_heavy"), dur=0.35, g=0.7, pitch=(0.8, 0.95), extra=("dig", 0.6)),
    "grass": dict(keys=K("impactSoft_medium"), dur=0.3, g=0.6, pitch=(0.85, 1.0), extra=("grass", 0.4)),
    "water": dict(keys=[f"bsb:{i}" for i in ("1529", "1530", "1531", "1532", "1533", "1534")], dur=0.8, g=1.0, pitch=(1.0, 1.25)),
    "fabric": dict(keys=K("impactSoft_medium"), dur=0.25, g=0.8, pitch=(1.0, 1.15)),
    "flesh": dict(keys=[f"bsb:{i}" for i in range(2459, 2469)] + K("impactPunch_medium"), dur=0.3, g=1.0, pitch=(0.8, 0.95)),
}


def _extra(rng, kind, v):
    if kind == "rock":
        return lp(hit(f"{RD}:bfh1_rock_breaking_0{1 + v % 3}.ogg", 0.4, tau=0.08, pitch=1.3), 5000, 2)
    if kind == "glass_light":
        return hit(f"{KI}:impactGlass_light_{v % 5:03d}.ogg", 0.25, pitch=0.9)
    if kind == "crack":
        return hit(f"{WC}:crack{1 + v % 10:02d}.mp3.flac", 0.3, tau=0.06)
    if kind == "dig":
        ev = rec.events(_src("bsb:1305"), thresh_db=-22, min_gap=0.3, dur=0.35, spread_db=6)
        return ev[(v * 5 + 3) % len(ev)] if ev else np.zeros(1)
    if kind == "grass":
        ev = rec.events(_src("bsb:1254"), thresh_db=-22, min_gap=0.2, dur=0.2, spread_db=6)
        return hp(ev[(v * 7 + 2) % len(ev)], 800, 2) if ev else np.zeros(1)
    return np.zeros(1)


def impact_rec(rng, v, s):
    M = MAT[s]
    syn = SI.impact(rng, s)
    key = M["keys"][(v * 3 + 1) % len(M["keys"])]
    layer = hit(key, M["dur"], tau=M["dur"] * 0.3, pitch=rng.uniform(*M["pitch"]))
    parts = [(0.0, syn / (np.max(np.abs(syn)) + 1e-12), 0.75), (0.0005, _u(layer), M["g"])]
    if "extra" in M:
        parts.append((0.002, _u(_extra(rng, M["extra"][0], v)), M["extra"][1]))
    y = mix(max(len(syn), len(layer) + ns(0.1)), *parts)
    # bullet hits are mid/high: keep the low end tight (pickaxe / soft-impact takes carry hand-held rumble)
    y = hp(y, {"flesh": 70, "dirt": 80, "grass": 90, "wood": 90, "fabric": 100}.get(s, 140), 2)
    return y


# ------------------------------------------------------------------------------------------------ bullets
def crack_rec(rng, v):
    """Supersonic crack-by: a real whip crack (tiny sonic boom) on top of the synthetic N-wave."""
    w = hit(f"bsb:{2949 + v % 4}", 0.06, thr=-26, pre=0.0005, tau=0.012, hp_f=1500)
    w = hp(w, 700, 2)
    syn = SI.crack(rng)
    return mix(max(len(syn), len(w)), (0.0, _u(syn), 0.7), (0.0, _u(w), 0.8))


def whizz_rec(rng, v):
    key = pick(["bsb:1800", "bsb:1801", "bsb:1797", "bsb:1798"], v)
    x = _src(key)
    e = rec.envelope_db(x, 0.01)
    pk = int(np.argmax(e))
    seg = x[max(0, pk - ns(0.25)):pk + ns(0.2)]
    w = rec.resample_pitch(seg, rng.uniform(2.2, 2.8))
    w = hp(w, 600, 2) * np.hanning(len(w)) ** 0.5
    syn = SI.whizz(rng)
    n = max(len(syn), len(w))
    c = (np.argmax(np.abs(syn)) - np.argmax(np.abs(w))) / SR
    return mix(n, (0.0, _u(syn), 0.8), (max(0.0, c), _u(w), 0.5))


def ricochet_rec(rng, v):
    ping = hit(pick([f"{KI}:impactMetal_light_000.ogg", f"{KI}:impactMetal_light_002.ogg", f"{BM}:clink1_0.wav",
                     f"{BM}:clink3.wav"], v), 0.25, tau=0.06, pitch=rng.uniform(1.0, 1.25))
    syn = SI.ricochet(rng)
    return mix(len(syn), (0.0, _u(syn), 0.9), (0.0, _u(ping), 0.55))


# ------------------------------------------------------------------------------------------------ explosions
def _boom(sid, pitch=1.0, dur=0.9):
    x = _src(f"bsb:{sid}")
    on = rec.onsets(x, thresh_db=-20, min_gap=0.2, hp_f=40)
    o = on[0] if on else 0
    y = rec.cut(x, o, min(dur, len(x) / SR - o / SR), pre=0.001, fade_out=0.15)
    return rec.resample_pitch(y, pitch) if pitch != 1.0 else y


def _crack(v):
    """Firecracker transient (first ~40 ms) for the bite of the blast."""
    y = hit(f"bsb:{1137 + v % 4}", 0.05, thr=-20, pre=0.0005, tau=0.01, hp_f=400)
    return hp(y, 150, 2)


def _debris_rec(rng, v, dur):
    x = _src("bsb:1022")
    ev = rec.events(x, thresh_db=-24, min_gap=0.12, dur=0.5, spread_db=10)
    y = np.zeros(ns(dur))
    t = 0.0
    i = v * 7
    while t < dur - 0.3 and ev:
        place(y, ev[i % len(ev)], int(t * SR), np.exp(-t / (dur * 0.35)) * rng.uniform(0.5, 1.0))
        t += rng.exponential(0.09) + 0.02
        i += 3
    falls = [f"{RD}:bfh1_rock_falling_0{k}.ogg" for k in range(1, 10)]
    place(y, _u(_src(falls[v % len(falls)]))[:ns(dur)], ns(0.05), 0.35)
    return lp(y, 7000, 2)


def explosion_close_rec(rng, v, big):
    syn = SE.explosion_close(rng, big)  # stereo, limited
    n = syn.shape[-1]
    boom = _boom("1808", pitch=(0.72 if big else 0.9) * rng.uniform(0.97, 1.03), dur=1.2)
    boom = sat(eq(boom, "lowshelf", 120, 0.7, 4.0 if big else 2.0), 6.0)
    cr = _crack(v)
    deb = _debris_rec(rng, v, 3.0 if big else 2.4)
    st = syn / (np.max(np.abs(syn)) + 1e-12) * 0.75
    for ch, sgn in ((0, 1.0), (1, 1.0)):
        place(st[ch], _u(boom), 0, 0.6)
        place(st[ch], _u(cr), 0, 0.45)
        place(st[ch], _u(deb), ns(0.12 + 0.02 * ch), 0.22 if not big else 0.3)
    st = hp(st, 25, 2)
    return limiter(st / np.max(np.abs(st)) * undb(6.0), -1.5, 1.5, 120.0)


def explosion_far_rec(rng, v, big):
    syn = SE.explosion_far(rng, big)
    n = syn.shape[-1]
    sid = ["1807", "1806", "1023"][v % 3] if not big else ["1023", "1806"][v % 2]
    boom = _boom(sid, pitch=(0.8 if big else 0.95), dur=4.0)
    boom = lp(eq(boom, "lowshelf", 150, 0.7, 3.0), 3500, 2)
    st = syn / (np.max(np.abs(syn)) + 1e-12) * 0.7
    for ch in (0, 1):
        place(st[ch], _u(boom), ns(0.003 * ch), 0.75)
    st = hp(st, 28, 2)
    return limiter(st / np.max(np.abs(st)) * undb(3.5), -1.5, 1.5, 150.0)


def debris_rec(rng, v):
    return _debris_rec(rng, v, 2.4)


# ------------------------------------------------------------------------------------------------ grenade / knife
def pin_rec(rng, v):
    car = hit(f"bsb:{1237 + v % 5}", 0.35, thr=-24, tau=0.08, pitch=rng.uniform(1.05, 1.2))
    latch = hit(f"{KR}:metalLatch.ogg", 0.3, tau=0.06, pitch=1.2)
    return mix(ns(0.55), (0.0, F.cloth(rng, 0.2, 0.5), 0.15), (0.03, _u(latch), 0.45), (0.09, _u(car), 0.9))


def throw_rec(rng, v):
    x = _src(pick(["bsb:1797", "bsb:1798", "bsb:1799"], v))
    e = rec.envelope_db(x, 0.01)
    pk = int(np.argmax(e))
    w = x[max(0, pk - ns(0.22)):pk + ns(0.18)].copy()
    w *= np.hanning(len(w)) ** 0.6
    cl = _src(f"{KR}:cloth{1 + v % 4}.ogg")
    return mix(ns(0.75), (0.0, _u(cl), 0.35), (0.04, _u(w), 0.8),
               (0.22, F.metal(rng, rng.uniform(2200, 2700), 7, "plate", 0.1, tilt=0.4, ms=0.1), 0.18))


def bounce_rec(rng, v):
    b = hit(f"bsb:{2242 + v % 4}", 0.3, thr=-26, tau=0.07, pitch=rng.uniform(0.62, 0.72))
    return mix(ns(0.45), (0.0, _u(b), 1.0), (0.0, F.thud(rng, rng.uniform(150, 200), 0.012, 1200), 0.45),
               (0.0, F.grains(rng, 0.08, 400, 1500, 8000, (0.2, 1.0), decay_curve=lambda t: np.exp(-t / 0.02)), 0.15))


def swing_rec(rng, v):
    x = _src(pick(["bsb:1797", "bsb:1800", "bsb:1801", "bsb:1802", "bsb:1798"], v))
    e = rec.envelope_db(x, 0.01)
    pk = int(np.argmax(e))
    seg = x[max(0, pk - ns(0.16)):pk + ns(0.12)]
    seg = rec.resample_pitch(seg, rng.uniform(1.25, 1.45))
    seg = seg * np.hanning(len(seg)) ** 0.6
    return mix(ns(0.4), (0.0, _u(seg), 1.0), (0.0, F.cloth(rng, 0.25, 0.8), 0.25))


def knife_hit_rec(rng, v):
    p = hit(f"bsb:{2459 + (v * 3) % 10}", 0.25, thr=-24, tau=0.05, pitch=rng.uniform(0.85, 0.95))
    k = hit(f"{KI}:impactPunch_heavy_{v % 5:03d}.ogg", 0.25, tau=0.05)
    return mix(ns(0.35), (0.0, _u(p), 0.9), (0.0, _u(k), 0.45), (0.0, F.cloth(rng, 0.15, 1.0), 0.15))


def knife_world_rec(rng, v):
    s = hit(f"bsb:{327 + v % 3:04d}", 0.22, thr=-24, tau=0.05)
    return mix(ns(0.4), (0.0, _u(s), 0.9), (0.0, _u(SI.tick(rng, 1.2)), 0.35),
               (0.0, F.metal(rng, rng.uniform(2600, 3400), 7, "plate", 0.05, ms=0.1), 0.3))


def knife_draw_rec(rng, v):
    d = _src(f"{KR}:drawKnife{1 + v % 3}.ogg")
    on = rec.onsets(d, thresh_db=-30, min_gap=0.05)
    y = rec.cut(d, on[0] if on else 0, 0.6, fade_out=0.08)
    return mix(ns(0.7), (0.0, _u(y), 1.0), (0.0, F.cloth(rng, 0.3, 0.5), 0.12))


def _avail():
    bsb = ["1022", "1305", "1254", "1808", "1807", "1806", "1023", "1137", "1138", "1139", "1140", "2949", "2950", "2951",
           "2952", "1797", "1798", "1799", "1800", "1801", "1802", "2242", "2243", "2244", "2245", "1237", "1241",
           "0327", "0328", "0329"] + [str(i) for i in range(2459, 2469)] + ["2039", "2045", "1529", "1534"]
    return (rec.has_bsb(*bsb) and rec.available(KI, "impactMining_000.ogg", "impactMetal_medium_000.ogg")
            and rec.available(KR, "drawKnife1.ogg", "metalLatch.ogg") and rec.available(RD, "bfh1_rock_hit_01.ogg")
            and rec.available(WC, "impactwood01.mp3.flac") and rec.available(BM, "clink2.wav"))


def _register():
    for s in MAT:
        sound(f"impact.{s}", variants=6, cat="impacts", norm=("short", -16.0 if s != "fabric" else -20.0, -1.0), q=5,
              desc=f"bullet impact on {s} (recorded material + synthetic snap)")(lambda r, v, s=s: impact_rec(r, v, s))
    sound("bullet.crack", variants=4, cat="impacts", norm=("peak", -1.5), q=6,
          desc="supersonic crack-by (real whip crack + N-wave)")(lambda r, v: crack_rec(r, v))
    sound("bullet.whizz", variants=4, cat="impacts", norm=("short", -18.0, -1.0), q=5,
          desc="subsonic pass-by (recorded swish, sped up)")(lambda r, v: whizz_rec(r, v))
    sound("bullet.ricochet", variants=4, cat="impacts", norm=("short", -18.0, -1.0), q=5,
          desc="ricochet (real metal ping + whine)")(lambda r, v: ricochet_rec(r, v))
    sound("explosion.close", variants=3, cat="explosions", stereo=True, norm=("peak", -1.5), q=5, aliases=("explosion_frag",),
          desc="frag grenade, close (real boom + crack + debris over the synthetic blast)")(lambda r, v: explosion_close_rec(r, v, False))
    sound("explosion.big", variants=2, cat="explosions", stereo=True, norm=("peak", -1.5), q=5, aliases=("explosion_mortar",),
          desc="big blast, close")(lambda r, v: explosion_close_rec(r, v, True))
    sound("explosion.far", variants=3, cat="explosions", stereo=True, norm=("peak", -1.5), q=4,
          desc="distant blast (real 150-250 m booms)")(lambda r, v: explosion_far_rec(r, v, False))
    sound("explosion.big_far", variants=2, cat="explosions", stereo=True, norm=("peak", -1.5), q=4,
          desc="big blast, distant")(lambda r, v: explosion_far_rec(r, v, True))
    sound("explosion.debris", variants=2, cat="explosions", norm=("lufs", -20.0, -1.0), q=4,
          desc="falling stones after a blast (recorded)")(lambda r, v: debris_rec(r, v))
    sound("grenade.pin", variants=2, cat="mechanics", norm=("short", -18.0, -3.0), q=5, aliases=("grenade_pin",))(lambda r, v: pin_rec(r, v))
    sound("grenade.throw", variants=2, cat="mechanics", norm=SM.MECH["norm"], q=5, aliases=("grenade_throw",))(lambda r, v: throw_rec(r, v))
    sound("grenade.bounce", variants=4, cat="mechanics", norm=("short", -16.0, -1.0), q=5, aliases=("grenade_bounce",))(
        lambda r, v: bounce_rec(r, v))
    sound("melee.swing", variants=3, cat="mechanics", norm=SM.MECH["norm"], q=5, aliases=("knife_swing",))(lambda r, v: swing_rec(r, v))
    sound("melee.hit", variants=3, cat="mechanics", norm=("short", -16.0, -1.0), q=5, aliases=("knife_hit",))(lambda r, v: knife_hit_rec(r, v))
    sound("melee.hit_world", variants=3, cat="mechanics", norm=("short", -16.0, -1.0), q=5, aliases=("knife_hit_world",))(
        lambda r, v: knife_world_rec(r, v))
    sound("wpn.draw_knife", variants=3, cat="mechanics", norm=SM.MECH["norm"], q=5, aliases=("draw_knife",),
          desc="knife out of its sheath (recorded)")(lambda r, v: knife_draw_rec(r, v))


if _avail():
    _register()
