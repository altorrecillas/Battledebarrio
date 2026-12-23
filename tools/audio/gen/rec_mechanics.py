"""Mecánicas de arma con grabaciones reales CC0 (ver sources.py): cargadores, corredera, palanca de carga, bomba de
escopeta, cartuchos, cerrojo, selector, gatillo en vacío, desenfundar/enfundar e inspección.

Las grabaciones de mecánica (BigSoundBank: pistola semiautomática real — retroceso de corredera, carga de cargador,
martillo; OpenGameArt: recarga de escopeta de corredera y de pistola) son casi todo chasquidos de alta frecuencia sin
cuerpo (micro muy cerca, piezas pequeñas). Cada sonido coloca esos transitorios reales en la línea de tiempo de la
animación (WeaponSystem / Viewmodel) y les suma un «cuerpo» sintético corto (golpe sordo 120-300 Hz) para el peso
del arma; el tamaño del arma se da con varispeed (más grave = pieza mayor). La normalización es la misma que la de
los sintéticos (gen/mechanics.py) para que el balance de la mezcla no cambie.

Tiempos de animación usados (s desde el disparo / desde el evento):
  bomba (trueno_sg.pump, retardo 0,22 s en SoundDefs): atrás 0,22-0,36, adelante 0,42-0,56 → tope atrás a +0,12,
      tope delante a +0,32 dentro del sonido
  cerrojo (halcon_sr.bolt, retardo 0,42 s): palanca arriba +0,03, tope atrás +0,24, recámara +0,47, palanca abajo +0,56
Si faltan las fuentes, no se registra nada y quedan los sintéticos.
"""
from __future__ import annotations

import functools

import numpy as np

from gen.mechanics import MECH, j, seq
from lib import foley as F
from lib import rec
from lib.dsp import SR, eq, hp, lp, ns

SG = "oga_shotgun_reload"
HG = "oga_handgun_reload"
BM = "oga_gun_reload_bmac"


@functools.lru_cache(maxsize=None)
def _src(key):
    """Mono source by key: 'bsb:1984' or 'pid:file'. Normalised to peak 1, DC removed."""
    pid, name = key.split(":", 1)
    x = rec.bsb(name, mono=True) if pid == "bsb" else rec.load(pid, name, mono=True)
    x = hp(x - np.mean(x), 25.0, 2)
    return x / (np.max(np.abs(x)) + 1e-12)


def seg(key, t0, t1, fi=0.002, fo=0.015, pitch=1.0):
    """Slice [t0, t1) s of a source with short fades; pitch = varispeed ratio (<1 lower / longer)."""
    x = _src(key)
    a, b = max(0, int(t0 * SR)), min(len(x), int(t1 * SR))
    y = x[a:b].copy()
    nfi, nfo = max(1, int(fi * SR)), max(1, int(fo * SR))
    y[:nfi] *= np.linspace(0, 1, nfi) ** 2
    y[-nfo:] *= np.linspace(1, 0, nfo) ** 2
    if pitch != 1.0:
        y = rec.resample_pitch(y, pitch)
    return y


def body(rng, f=180.0, tau=0.02, g=1.0):
    """Synthetic low thump (weight of the weapon / the hand) under a recorded click."""
    return F.thud(rng, f * j(rng, 0.92, 1.08), tau, 900) * g


def _avail():
    return (rec.available(SG, "Rack.mp3", "Subsequent Shells.mp3", "First Shell.mp3", "4 Shell Reload.mp3")
            and rec.available(HG, "reload.wav")
            and rec.has_bsb("1984", "1985", "1986", "1988", "1989", "1990", "1991", "1992", "1993", "1994", "1995"))


# ------------------------------------------------------------------------------------------- takes (s, in file)
# magazine inserted into a semi-automatic pistol (BigSoundBank «Gun, loading»): slide-in + catch
MAG_IN = [("bsb:1988", 0.30, 0.62), ("bsb:1989", 0.34, 0.66), ("bsb:1990", 0.35, 0.72), ("bsb:1991", 0.44, 0.80),
          (f"{HG}:reload.wav", 0.57, 0.90)]
# slide pulled back (stop) and released (slam) — BigSoundBank «Pistol, cocking»
RACK = [("bsb:1985", 0.07, 0.46), ("bsb:1986", 0.055, 0.44)]
SLAM = [("bsb:1984", 1.45, 1.62), ("bsb:1985", 0.29, 0.46), ("bsb:1986", 0.335, 0.44), (f"{HG}:reload.wav", 1.17, 1.45)]
BACK = [("bsb:1984", 0.11, 0.30), ("bsb:1985", 0.07, 0.25), ("bsb:1986", 0.055, 0.25)]
# small hard clicks: hammer cocked / lowered, magazine release button
CLICK = [("bsb:1992", 0.075, 0.2), ("bsb:1993", 0.085, 0.2), ("bsb:1994", 0.095, 0.22), ("bsb:1995", 0.07, 0.2)]
BUTTON = [(f"{HG}:reload.wav", 0.095, 0.17), ("bsb:1994", 0.038, 0.09), ("bsb:1989", 0.105, 0.125)]

WEAP = {  # varispeed (size), body freq, body gain
    "toro_ar": dict(pitch=0.84, f=165, g=0.3),
    "chispa_smg": dict(pitch=0.92, f=200, g=0.25),
    "bravo_pistol": dict(pitch=1.0, f=240, g=0.2),
    "halcon_sr": dict(pitch=0.8, f=150, g=0.35),
}


def mag_in_rec(rng, v, wid):
    W = WEAP[wid]
    key, t0, t1 = MAG_IN[v % len(MAG_IN)]
    p = W["pitch"] * j(rng, 0.97, 1.03)
    x = seg(key, t0, t1, pitch=p)
    # seat point = loudest sample of the take
    seat = np.argmax(np.abs(x)) / SR
    ev = [(0.0, x, 1.0),
          (max(0.0, seat - 0.002), body(rng, W["f"], 0.012, W["g"]), 1.0),       # mag seats
          (seat + j(rng, 0.0, 0.004), F.rattle(rng, 0.06, 3, 2500, 6500, 0.02), 0.12),  # rounds settle
          (0.0, F.cloth(rng, 0.25, 0.5), 0.05)]
    if wid != "bravo_pistol":  # palm slap under the magazine
        ev.append((seat + j(rng, 0.0, 0.003), F.thud(rng, j(rng, 140, 180), 0.012, 1500), 0.35 * W["g"]))
    return seq(len(x) / SR + 0.2, ev)


def mag_out_rec(rng, v, wid):
    W = WEAP[wid]
    key, t0, t1 = BUTTON[v % len(BUTTON)]
    p = W["pitch"]
    btn = seg(key, t0, t1, fo=0.01, pitch=p * j(rng, 1.0, 1.1))
    # the magazine slides out of the well: low recorded rack noise (back stroke) pitched well down + friction
    bk, b0, b1 = BACK[(v + 1) % len(BACK)]
    slide = seg(bk, b0, b1, pitch=p * 0.72)
    size = {"bravo_pistol": 0.6, "chispa_smg": 0.8, "toro_ar": 1.0, "halcon_sr": 1.15}[wid]
    t = j(rng, 0.02, 0.03)
    ev = [(0.0, btn, 0.8),
          (t, slide, 0.35),
          (t + 0.005, F.scrape(rng, 0.08 * size, 700, 5000, rough=0.5, res=[(1300 / size, 7, 0.6)]), 0.18),
          (t + 0.06 * size, F.rattle(rng, 0.08, 3, 2000, 6000, 0.02), 0.15),  # rounds inside
          (t + 0.1 * size, body(rng, W["f"] * 0.9, 0.014, W["g"] * 0.5), 1.0),  # hand catches the magazine
          (0.0, F.cloth(rng, 0.3, 0.5), 0.06)]
    return seq(0.45 * size + 0.2, ev)


def charging_rec(rng, v, wid):
    """AR / SMG charging handle: grab, pull to the rear stop, release → bolt carrier slams home."""
    W = WEAP[wid]
    key, t0, t1 = RACK[v % len(RACK)]
    x = seg(key, t0, t1, pitch=W["pitch"] * j(rng, 0.98, 1.02))
    pk = np.argsort(np.abs(x))[::-1]
    slam = pk[0] / SR
    ev = [(0.0, F.plastic(rng, j(rng, 1500, 2000)), 0.12),
          (0.03, x, 1.0),
          (0.03 + 0.05, body(rng, W["f"] * 1.1, 0.012, W["g"] * 0.6), 1.0),  # rear stop
          (0.03 + slam, body(rng, W["f"], 0.014, W["g"] * 0.9), 1.0),       # slam
          (0.03 + slam + 0.004, F.spring(rng, j(rng, 900, 1100), 0.08), 0.05)]
    return seq(0.03 + len(x) / SR + 0.25, ev)


def slide_rec(rng, v):
    """Pistol slide release (empty reload): slide stop pressed → slide slams forward."""
    W = WEAP["bravo_pistol"]
    key, t0, t1 = SLAM[v % len(SLAM)]
    x = seg(key, t0, t1, pitch=j(rng, 0.97, 1.03))
    c, c0, c1 = CLICK[(v + 2) % len(CLICK)]
    lever = seg(c, c0, c1, pitch=1.25)
    hit = np.argmax(np.abs(x)) / SR
    ev = [(0.0, lever, 0.25), (0.012, x, 1.0), (0.012 + hit, body(rng, W["f"], 0.012, 0.3), 1.0)]
    return seq(0.012 + len(x) / SR + 0.2, ev)


# ------------------------------------------------------------------------------------------- shotgun
def pump_rec(rng, v):
    """Pump: back stroke (rack noise + rear stop), short hold, forward stroke (chamber + lock)."""
    p = [1.0, 0.97, 1.03][v % 3] * j(rng, 0.99, 1.01)
    back = seg(f"{SG}:Rack.mp3", 0.615, 0.815, fo=0.01, pitch=p)
    fwd = seg(f"{SG}:Rack.mp3", 0.812, 1.05, fi=0.004, pitch=p)
    t_f = 0.215 + j(rng, -0.01, 0.01)
    b_stop = np.argmax(np.abs(back)) / SR
    f_stop = np.argmax(np.abs(fwd)) / SR
    ev = [(0.0, back, 1.0), (t_f, fwd, 1.0),
          (b_stop, body(rng, 170, 0.014, 0.9), 1.0),
          (t_f + f_stop, body(rng, 210, 0.017, 1.1), 1.0),
          (b_stop + 0.01, F.whoosh(rng, 0.12, 900, 2500, 1.5, 0.3), 0.05)]  # hull ejected
    return eq(seq(t_f + len(fwd) / SR + 0.25, ev), "highshelf", 8000, 0.7, -3.0)


SHELL = [("Subsequent Shells.mp3", 0.665, 0.985), ("4 Shell Reload.mp3", 1.14, 1.75), ("First Shell.mp3", 0.35, 0.62),
         ("Subsequent Shells.mp3", 0.665, 1.17)]


def shell_in_rec(rng, v):
    name, t0, t1 = SHELL[v % len(SHELL)]
    x = seg(f"{SG}:{name}", t0, t1, pitch=j(rng, 0.97, 1.04))
    hit = np.argmax(np.abs(x)) / SR
    ev = [(0.0, x, 1.0), (hit, body(rng, 260, 0.014, 0.7), 1.0), (0.0, F.cloth(rng, 0.2, 0.4), 0.05)]
    return eq(seq(len(x) / SR + 0.15, ev), "highshelf", 7000, 0.7, -2.0)


# ------------------------------------------------------------------------------------------- bolt action
def _bolt_parts(rng, v):
    """Lift click, rear stroke (slide + stop), forward stroke (slide + chamber), lock click — all from real
    semi-automatic pistol mechanics pitched down (a rifle bolt is a larger, slower piece of the same steel)."""
    p = 0.74 * j(rng, 0.97, 1.03)
    c1 = CLICK[v % len(CLICK)]
    c2 = CLICK[(v + 1) % 2 + 2]  # lowering clicks (hammer lowered) for the lock
    bk = BACK[v % len(BACK)]
    sl = SLAM[(v + 1) % len(SLAM)]
    lift = seg(c1[0], c1[1], c1[2], pitch=0.7)
    back = seg(bk[0], bk[1], bk[2], pitch=p)
    fwd = seg(sl[0], sl[1], sl[2], pitch=p)
    lock = seg(c2[0], c2[1], c2[2], pitch=0.66)
    return lift, back, fwd, lock


def bolt_cycle_rec(rng, v):
    lift, back, fwd, lock = _bolt_parts(rng, v)
    tb = 0.08
    b_stop = tb + np.argmax(np.abs(back)) / SR
    tf = 0.47 - np.argmax(np.abs(fwd)) / SR
    tl = 0.56 + j(rng, -0.01, 0.01)
    ev = [(0.03, lift, 0.7), (0.03, body(rng, 300, 0.01, 0.25), 1.0),
          (tb, back, 0.9), (b_stop, body(rng, 200, 0.012, 0.28), 1.0),
          (tb + 0.01, F.scrape(rng, 0.1, 900, 6000, rough=0.5, res=[(1900, 8, 0.6), (3700, 10, 0.5)]), 0.08),
          (0.36, F.scrape(rng, 0.1, 900, 6000, rough=0.5, res=[(1700, 8, 0.6), (3400, 10, 0.5)],
                          env=np.linspace(0.4, 1.0, ns(0.1))), 0.08),
          (tf, fwd, 1.0), (0.47, body(rng, 180, 0.015, 0.4), 1.0),
          (tl, lock, 0.8), (tl, body(rng, 260, 0.012, 0.3), 1.0)]
    return seq(tl + 0.3, ev)


def bolt_open_rec(rng, v):
    lift, back, _, _ = _bolt_parts(rng, v)
    b_stop = 0.045 + np.argmax(np.abs(back)) / SR
    ev = [(0.0, lift, 0.7), (0.0, body(rng, 300, 0.01, 0.25), 1.0), (0.045, back, 0.9),
          (b_stop, body(rng, 200, 0.012, 0.28), 1.0)]
    return seq(0.045 + len(back) / SR + 0.2, ev)


def bolt_close_rec(rng, v):
    _, _, fwd, lock = _bolt_parts(rng, v + 1)
    h = np.argmax(np.abs(fwd)) / SR
    tl = h + 0.07
    ev = [(0.0, fwd, 1.0), (h, body(rng, 180, 0.015, 0.4), 1.0), (tl, lock, 0.8), (tl, body(rng, 260, 0.012, 0.3), 1.0)]
    return seq(tl + 0.3, ev)


# ------------------------------------------------------------------------------------------- small mechanics
def firemode_rec(rng, v):
    c = CLICK[v % 2]
    a = seg(c[0], c[1], c[2], pitch=1.1)
    b = seg(CLICK[(v + 1) % 2][0], CLICK[(v + 1) % 2][1], CLICK[(v + 1) % 2][2], pitch=1.2)
    return seq(0.2, [(0.0, a, 1.0), (0.045, b, 0.45), (0.0, body(rng, 420, 0.006, 0.15), 1.0)])


def dryfire_rec(rng, v, pistol):
    c = CLICK[2 + v % 2]
    a = seg(c[0], c[1] + (0.04 if c[0] == "bsb:1994" else 0.0), c[2], pitch=1.15 if pistol else 0.95)
    return seq(0.18, [(0.0, F.plastic(rng, j(rng, 1800, 2400), t60=0.015), 0.25), (0.004, a, 1.0),
                      (0.004, body(rng, 380, 0.006, 0.12), 1.0)])


def inspect_rec(rng, v):
    """Weapon inspection: cloth, sling rattle, magazine tap, a check of the charging handle (half pull)."""
    bk = BACK[v % len(BACK)]
    half = seg(bk[0], bk[1], bk[1] + 0.09, pitch=0.86)
    c = CLICK[v % 2]
    tap = seg(c[0], c[1], c[2], pitch=0.6)
    ev = [(0.0, F.cloth(rng, 0.9, 0.9, bright=0.6), 0.35),
          (0.1, F.rattle(rng, 0.35, 5, 2500, 7000, 0.03), 0.25),
          (0.55, tap, 0.45), (0.55, body(rng, 190, 0.016, 0.5), 1.0),
          (0.95, half, 0.55), (1.12, F.cloth(rng, 0.5, 0.6), 0.25),
          (1.35, seg(c[0], c[1], c[2], pitch=0.75), 0.4)]
    return seq(1.8, ev)


def _register():
    from lib.registry import sound

    def reg(name, fn, variants=2, aliases=(), desc="", **kw):
        opts = dict(MECH)
        opts.update(kw)
        sound(name, variants=variants, aliases=aliases, desc=desc, **opts)(fn)

    for wid, tag in (("toro_ar", "ar"), ("chispa_smg", "smg"), ("bravo_pistol", "pistol"), ("halcon_sr", "sr")):
        reg(f"{wid}.mag_out", functools.partial(lambda r, v, w: mag_out_rec(r, v, w), w=wid), variants=3,
            aliases=(f"{tag}_mag_out",), desc="magazine out (recorded button + slide)")
        reg(f"{wid}.mag_in", functools.partial(lambda r, v, w: mag_in_rec(r, v, w), w=wid), variants=4,
            aliases=(f"{tag}_mag_in",), desc="magazine in + seat (recorded)")
    reg("toro_ar.bolt", lambda r, v: charging_rec(r, v, "toro_ar"), variants=2, aliases=("ar_bolt",),
        desc="charging handle (recorded rack, pitched)")
    reg("chispa_smg.bolt", lambda r, v: charging_rec(r, v, "chispa_smg"), variants=2, aliases=("smg_bolt",))
    reg("bravo_pistol.slide", lambda r, v: slide_rec(r, v), variants=3, aliases=("pistol_slide",),
        desc="slide release (recorded)")
    reg("trueno_sg.pump", lambda r, v: pump_rec(r, v), variants=3, aliases=("sg_pump",),
        desc="pump back+forward (recorded), anim-aligned")
    reg("trueno_sg.shell_in", lambda r, v: shell_in_rec(r, v), variants=4, aliases=("sg_shell_in",))
    reg("halcon_sr.bolt", lambda r, v: bolt_cycle_rec(r, v), variants=2, aliases=("sr_bolt",),
        desc="bolt cycle after a shot (recorded clicks/strokes), anim-aligned")
    reg("halcon_sr.bolt_open", lambda r, v: bolt_open_rec(r, v), variants=1)
    reg("halcon_sr.bolt_close", lambda r, v: bolt_close_rec(r, v), variants=1)
    reg("wpn.firemode", lambda r, v: firemode_rec(r, v), variants=2, aliases=("firemode",), norm=("short", -22.0, -1.0))
    reg("wpn.dryfire", lambda r, v: dryfire_rec(r, v, False), variants=2, aliases=("dryfire_rifle",),
        norm=("short", -22.0, -1.0))
    reg("wpn.dryfire_pistol", lambda r, v: dryfire_rec(r, v, True), variants=2, aliases=("dryfire_pistol",),
        norm=("short", -22.0, -1.0))
    reg("wpn.inspect", lambda r, v: inspect_rec(r, v), variants=2, aliases=("inspect",), norm=("short", -24.0, -1.0),
        desc="weapon inspection foley")


if _avail():
    _register()
