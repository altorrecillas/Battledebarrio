"""Noche de San Juan en la costa (mapa mp_plaza): lo que suena alrededor de la plaza, siempre lejos.

  amb.mp.grillos    cama: grillos de campo (grabación CC0, BigSoundBank 1020) y de árbol, a varias distancias
  amb.mp.mar        rompiente lejana, al otro lado de la vía (emisor posicional muy largo)
  amb.mp.gente      murmullo de gente en la playa: ninguna palabra, solo vocales mezcladas
  amb.mp.orquesta   lo que echan por los altavoces del escenario: un pasodoble y una cumbia compuestos para el juego
  amb.mp.generador  grupo electrógeno de feria
  amb.mp.petardo    petardo lejano (grabaciones CC0 1137 a 1140)
  amb.mp.cohete     cohete lejano: silbido que sube y golpe hondo
  amb.mp.autillo    autillo en los pinos

Petardos y cohetes NO pueden parecer disparos: sin chasquido (ataque de más de 12 ms, el de haber rebotado en medio pueblo), casi nada por
encima de 700 Hz y sueltos, nunca en ráfaga. Por eso no hay tracas. Lo comprueba tools/audio/petardos.py.
"""
from __future__ import annotations

import numpy as np

from gen.rec_ambience import _src, make_loop
from lib import rec
from lib.dsp import SR, band_noise_periodic, bp, conv, eq, hp, lp, ns, place, place_wrap, sat, svf, white
from lib.ir import distant_ir, plaza_ir
from lib.registry import sound


def _u(x):
    return x / (np.max(np.abs(x)) + 1e-12)


# ------------------------------------------------------------------------------------------------ grillos
def _grillo(rng, dur, fc, por_s, pulsos):
    """Grillo de campo: chirridos de tres a cinco pulsos de un tono casi puro."""
    y = np.zeros(ns(dur))
    t = rng.uniform(0, 1 / por_s)
    while t < dur - 0.2:
        for k in range(pulsos):
            n = ns(0.017 + 0.002 * k)
            u = np.arange(n) / n
            f = fc * (1.012 - 0.02 * u)
            place(y, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * u) ** 1.4, float(t + k * 0.031), 0.55 + 0.45 * k / pulsos)
        t += (1 / por_s) * rng.uniform(0.93, 1.09)
    return y


def _grillo_arbol(rng, dur, fc):
    """Grillo de árbol: trino dulce y seguido de un segundo, con su silencio."""
    y = np.zeros(ns(dur))
    t = rng.uniform(0, 1.2)
    while t < dur - 2.2:
        d = rng.uniform(0.9, 1.7)
        n = ns(d)
        x = np.arange(n) / SR
        am = 0.5 - 0.5 * np.cos(2 * np.pi * 43 * x)
        env = np.minimum(1, x / 0.16) * np.minimum(1, (d - x) / 0.1)
        place(y, np.sin(2 * np.pi * fc * (1 - 0.006 * np.exp(-x / 0.2)) * x) * am * env, float(t), rng.uniform(0.8, 1))
        t += d + rng.uniform(0.35, 1.3)
    return y


def grillos(rng, v):
    L = 48.0
    out = np.zeros((2, ns(L)))
    for _ in range(9):  # los de cerca, uno a uno
        d = rng.uniform(0.15, 1.0)
        arbol = rng.random()
        y = _grillo(rng, L, rng.uniform(4250, 5100), rng.uniform(1.9, 2.8), int(rng.integers(3, 5))) if arbol < 0.55 else _grillo_arbol(rng, L, rng.uniform(2550, 3050))
        p = rng.uniform(-0.9, 0.9)
        a = (p + 1) * np.pi / 4
        g = (0.055 if arbol < 0.55 else 0.026) / (0.25 + d)
        place_wrap(out, np.vstack([y * np.cos(a), y * np.sin(a)]), rng.uniform(0, L), g)
    x = make_loop(_u(hp(_src("1020"), 1200, 2)), 1.0, min(L, len(_src("1020")) / SR - 4.0))
    x = np.tile(x, int(np.ceil(ns(L) / len(x))))[:ns(L)] if len(x) == ns(L) else None
    if x is not None:
        out += 0.12 * np.vstack([x, np.roll(x, ns(11.3))])
    # el coro del campo: cientos a la vez, sin que se distinga ninguno
    for ch in range(2):
        coro = band_noise_periodic(ns(L), rng, 4100, 5200) * (1 + 0.35 * band_noise_periodic(ns(L), rng, 1.0, 6.0) / 3)
        coro2 = band_noise_periodic(ns(L), rng, 2500, 3100) * (1 + 0.3 * band_noise_periodic(ns(L), rng, 0.5, 3.0) / 3)
        out[ch] += 0.010 * coro + 0.006 * coro2 + 0.004 * band_noise_periodic(ns(L), rng, 150, 900, -3)
    return out


# ------------------------------------------------------------------------------------------------ mar y gente
def mar(rng, v):
    L = 54.0
    n = ns(L)
    y = 0.16 * band_noise_periodic(n, rng, 70, 420, -4)  # el fondo no para
    t = 0.0
    while t < L:  # olas de seis a diez segundos que se pisan
        d = rng.uniform(6.5, 10.0)
        m = ns(d)
        u = np.arange(m) / m
        sube = np.clip(u / 0.34, 0, 1) ** 2.2
        baja = np.exp(-np.clip(u - 0.34, 0, 1) * 5.0) * np.clip((1 - u) / 0.15, 0, 1)
        golpe = lp(white(m, rng), 240, 2) * 1.6
        espuma = svf(white(m, rng), 380 + 900 * np.exp(-((u - 0.40) / 0.17) ** 2), 0.6, "lp")
        place_wrap(y, (golpe * np.exp(-((u - 0.36) / 0.10) ** 2) + espuma * sube * baja), t, rng.uniform(0.6, 1.0))
        t += d * rng.uniform(0.5, 0.72)
    y = np.concatenate([y, y])
    return lp(hp(y, 45, 2), 1250, 2)[n:]


VOCALES = [(730, 1180, 2450), (500, 1800, 2500), (300, 2200, 2950), (520, 930, 2400), (330, 800, 2250)]


def _frase(rng):
    """Habla sin palabras: tono que baja al final y vocales a unas cinco por segundo."""
    d = rng.uniform(0.9, 2.6)
    n = ns(d)
    x = np.arange(n) / SR
    mujer = rng.random() < 0.5
    f0 = (rng.uniform(170, 240) if mujer else rng.uniform(95, 145)) * (1 + 0.09 * np.sin(2 * np.pi * rng.uniform(0.4, 0.9) * x + rng.uniform(0, 6)) - 0.16 * x / d)
    ph = np.cumsum(f0) / SR
    voz = lp(2 * (ph % 1) - 1, 2600, 1) + 0.05 * white(n, rng)
    k = max(2, int(d * rng.uniform(4.2, 5.6)))
    q = np.sort(rng.uniform(0, d, k))
    f = np.array([VOCALES[int(rng.integers(0, 5))] for _ in range(k)]) * (1.12 if mujer else 1.0)
    suave = lambda c: lp(np.interp(x, q, c), 18, 1)
    y = sum(g * svf(voz, np.maximum(120, suave(f[:, i])), 7.0, "bp") for i, g in ((0, 1.0), (1, 0.55), (2, 0.2)))
    silabas = 0.25 + 0.75 * np.clip(np.interp(x, np.linspace(0, d, 2 * k + 1), [0.05 if i % 2 == 0 else rng.uniform(0.6, 1) for i in range(2 * k + 1)]), 0, 1)
    return y * silabas * np.minimum(1, x / 0.05) * np.minimum(1, (d - x) / 0.15)


def gente(rng, v):
    L = 44.0
    n = ns(L)
    y = np.zeros(n)
    for _ in range(560):
        place_wrap(y, _frase(rng), rng.uniform(0, L), 0.25 + 0.75 * rng.random() ** 3)
    for _ in range(3):  # de vez en cuando se anima un grupo
        t = rng.uniform(0, L)
        for _ in range(26):
            place_wrap(y, _frase(rng), t + rng.normal(0, 0.9), rng.uniform(0.5, 1.1))
    ir = distant_ir(rng, dur=2.2, rt60=1.5, lpf=1800)[0]
    w = np.zeros(n)
    place_wrap(w, conv(y, ir, n + len(ir)), 0)
    y = _u(y) + 0.8 * _u(w)
    y = np.concatenate([y, y])
    return lp(hp(y, 190, 2), 1500, 2)[n:]


# ------------------------------------------------------------------------------------------------ petardos y cohetes
def _lejos(rng, x, corte, dur):
    """Un estallido oído a medio kilómetro: el golpe llega repartido en decenas de milisegundos y detrás ruedan los ecos."""
    k = ns(0.14)
    t = np.arange(k) / SR
    nucleo = lp(white(k, rng), corte, 2) * (t / 0.02) ** 2.4 * np.exp(-t / 0.02)
    nucleo /= np.sqrt(np.sum(nucleo ** 2)) + 1e-12
    y = conv(x, nucleo, len(x) + k)
    ir = distant_ir(rng, dur=dur, rt60=2.1, count=30, lpf=corte)[0]
    w = conv(y, ir, len(y) + len(ir))
    out = np.zeros(ns(dur))
    place(out, _u(y), 0, 1.0)
    place(out, _u(w), ns(0.05), 0.42)
    out = lp(hp(out, 42, 2), corte, 4)
    m = ns(0.5)
    out[-m:] *= np.linspace(1, 0, m) ** 2
    return out


def petardo(rng, v):
    x = _src(("1137", "1138", "1139", "1140")[v % 4])
    e = rec.envelope_db(hp(x, 200, 2), 0.004)
    o = int(np.argmax(e))
    y = rec.cut(x, max(0, o - ns(0.004)), 0.22, pre=0.0, fade_out=0.12)
    n = len(y)
    y = _u(y) + 0.9 * _u(lp(white(n, rng), 130, 2) * np.exp(-np.arange(n) / SR / 0.05))  # el golpe hondo que la grabación, de cerca, no trae
    return _lejos(rng, y, rng.uniform(430, 640), 2.8)


def cohete(rng, v):
    sube = rng.uniform(1.1, 1.7)
    n = ns(sube)
    u = np.arange(n) / n
    f = 900 + 1500 * u ** 0.7 + 25 * np.sin(2 * np.pi * 9 * u * sube)
    silba = svf(white(n, rng), f, 14, "bp") + 0.35 * svf(white(n, rng), f * 1.5, 5, "bp")
    silba *= np.minimum(1, u / 0.12) * (1 - u) ** 0.8
    silba = lp(silba, 2600, 2)
    n = ns(0.25)
    golpe = _lejos(rng, lp(white(n, rng), 160, 2) * np.exp(-np.arange(n) / SR / 0.06), rng.uniform(380, 520), 2.8)
    out = np.zeros(ns(sube + 0.35 + 2.9))
    place(out, _u(silba), 0.0, 0.30)
    place(out, golpe, float(sube + rng.uniform(0.12, 0.3)), 0.9)
    if v % 2:  # unos llevan lluvia de chispas
        y = np.zeros(ns(1.6))
        for _ in range(70):
            t = rng.exponential(0.45) + 0.1
            m = ns(0.012)
            place(y, lp(white(m, rng), 2200, 2) * np.hanning(m), float(t), rng.uniform(0.2, 1) * np.exp(-t / 0.7))
        place(out, bp(y, 500, 2000), float(sube + 0.35), 0.10)
    return out


# ------------------------------------------------------------------------------------------------ generador y autillo
def generador(rng, v):
    """Grupo de gasolina a 3.000 vueltas: 25 explosiones por segundo, el zumbido de 50 Hz y la carcasa que vibra."""
    L = 12.0
    n = ns(L)
    y = np.zeros(n)
    for k in range(int(L * 25)):
        m = ns(0.034)
        t = np.arange(m) / SR
        esc = lp(white(m, rng), 520, 2) * np.exp(-t / 0.007) + 0.9 * np.sin(2 * np.pi * 88 * t) * np.exp(-t / 0.011)
        place_wrap(y, esc, k / 25 + rng.normal(0, 0.0006), rng.uniform(0.85, 1.1))
    t = np.arange(n) / SR
    zumba = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in ((50, .5, 0), (100, .8, 1.1), (150, .3, .4), (200, .35, 2), (300, .22, .7), (400, .1, 1.9), (600, .06, .2)))
    chapa = band_noise_periodic(n, rng, 900, 3600, -2) * (0.6 + 0.4 * np.sin(2 * np.pi * 25 * t))
    aire = band_noise_periodic(n, rng, 250, 5200, -4)
    y = _u(y) * 0.8 + 0.17 * zumba + 0.045 * chapa + 0.05 * aire
    y = np.concatenate([y, y])
    return hp(lp(y, 6500, 1), 38, 2)[n:]


def autillo(rng, v):
    """Un silbido corto y limpio cada tres segundos, siempre igual."""
    f0 = rng.uniform(1220, 1360)
    veces = 3 + v % 2
    y = np.zeros(ns(veces * 2.9 + 0.6))
    for k in range(veces):
        d = 0.24
        x = np.arange(ns(d)) / SR
        f = f0 * (1 + 0.035 * np.sin(np.pi * x / d) - 0.02 * x / d)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR)
        place(y, (s + 0.06 * s * s * s) * np.minimum(1, x / 0.045) * np.minimum(1, (d - x) / 0.07), float(0.1 + k * 2.75 + rng.normal(0, 0.05)))
    ir = distant_ir(rng, dur=1.6, rt60=1.1, lpf=2600)[0]
    w = conv(y, ir, len(y))
    return y + 0.35 * _u(w)


# ------------------------------------------------------------------------------------------------ la música de los altavoces
TONO = {c: i for i, c in enumerate(("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"))}


def hz(nota):
    return 440.0 * 2 ** ((TONO[nota[:-1]] + 12 * (int(nota[-1]) + 1) - 69) / 12)


def lee(txt):
    """«A4 2, C5 1, - 1»: nota y duración en corcheas; el guion calla."""
    out, t = [], 0.0
    for q in txt.replace("|", ",").split(","):
        if q.strip():
            nota, d = q.split()
            if nota != "-":
                out.append((t, nota, float(d)))
            t += float(d)
    return out, t


def _sierra(f, n, tope=5200):
    """Diente de sierra por suma de armónicos, sin nada por encima de `tope`. f: escalar o vector."""
    ph = 2 * np.pi * np.cumsum(np.broadcast_to(f, (n,))) / SR
    return sum(np.sin(k * ph) / k for k in range(1, max(2, int(tope / np.max(f))) + 1))


def trompeta(rng, f, d, fuerza=1.0):
    n = ns(d + 0.06)
    x = np.arange(n) / SR
    vib = 1 + 0.0055 * np.sin(2 * np.pi * 5.4 * x) * np.clip((x - 0.16) / 0.2, 0, 1) - 0.02 * np.exp(-x / 0.02)
    env = np.minimum(1, x / 0.028) * (0.78 + 0.22 * np.exp(-x / 0.12)) * np.clip((d + 0.04 - x) / 0.06, 0, 1)
    return fuerza * svf(_sierra(f * vib, n), np.minimum(6500, f * (1.6 + 4.2 * fuerza * env)), 0.8, "lp") * env


def clarinete(rng, f, d, fuerza=1.0):
    n = ns(d + 0.06)
    x = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(f * (1 + 0.003 * np.sin(2 * np.pi * 5 * x))) / SR
    y = sum(np.sin(k * ph) * a for k, a in ((1, 1), (2, .06), (3, .42), (5, .22), (7, .12), (9, .05)) if k * f < 6000)
    return fuerza * y * np.minimum(1, x / 0.04) * np.clip((d + 0.04 - x) / 0.06, 0, 1)


def acordeon(rng, f, d, fuerza=1.0):
    n = ns(d + 0.05)
    x = np.arange(n) / SR
    y = _sierra(f * 1.0032, n) + _sierra(f * 0.9968, n) + 0.5 * _sierra(f * 2.0, n)
    return fuerza * 0.42 * eq(lp(y, 3900, 2), "peak", 1100, 0.9, 4.0) * np.minimum(1, x / 0.03) * np.clip((d + 0.03 - x) / 0.05, 0, 1)


def bajo(rng, f, d, fuerza=1.0):
    n = ns(d + 0.08)
    x = np.arange(n) / SR
    y = lp(_sierra(f, n, 900), 520, 2) + 0.6 * np.sin(2 * np.pi * f * x)
    return fuerza * y * np.minimum(1, x / 0.012) * np.exp(-x / 0.45) * np.clip((d + 0.06 - x) / 0.08, 0, 1)


def golpe(rng, que):
    n = ns({"bombo": 0.28, "caja": 0.16, "plato": 0.5, "guiro": 0.11, "conga": 0.25, "conga2": 0.3, "campana": 0.16}[que])
    x = np.arange(n) / SR
    if que == "bombo":
        return np.sin(2 * np.pi * (52 * x + 3.2 * (1 - np.exp(-x / 0.03)))) * np.exp(-x / 0.09) + 0.2 * lp(white(n, rng), 900) * np.exp(-x / 0.01)
    if que == "caja":
        return 0.5 * np.sin(2 * np.pi * 185 * x) * np.exp(-x / 0.035) + 0.5 * bp(white(n, rng), 900, 6500) * np.exp(-x / 0.05)
    if que == "plato":
        return 0.5 * bp(white(n, rng), 3200, 8500) * np.exp(-x / 0.16)
    if que == "guiro":
        return 0.5 * bp(white(n, rng), 2400, 6000) * (np.sin(2 * np.pi * 68 * x) > 0) * np.sin(np.pi * x / x[-1]) ** 0.7
    if que == "campana":
        return (np.sin(2 * np.pi * 812 * x) + 0.7 * np.sin(2 * np.pi * 1186 * x)) * np.exp(-x / 0.05) * 0.5
    f = 208 if que == "conga" else 156
    return np.sin(2 * np.pi * (f * x + 0.5 * (1 - np.exp(-x / 0.01)))) * np.exp(-x / 0.075) + 0.15 * bp(white(n, rng), 800, 4000) * np.exp(-x / 0.008)


ACORDES = {"Am": "A C E", "E7": "E G# B D", "Dm": "D F A", "F": "F A C", "A": "A C# E", "D": "D F# A", "F#7": "F# A# C# E", "Bm": "B D F#",
           "Em": "E G B", "B7": "B D# F# A", "C": "C E G", "G": "G B D"}

PASO_A = ("A4 2, C5 1, E5 1 | D5 .5, C5 .5, B4 1, A4 2 | G#4 2, B4 1, D5 1 | C5 .5, B4 .5, A4 1, G#4 2 | E5 1.5, F5 .5, E5 1, D5 1 | C5 1, B4 1, G#4 1, B4 1 |"
          "A4 1.5, B4 .5, C5 1, E5 1 | A5 3, - 1 | F5 2, E5 .5, F5 .5, A5 1 | G5 1, F5 1, E5 1, D5 1 | E5 2, D5 .5, E5 .5, C5 1 | B4 1, A4 1, C5 1, E5 1 |"
          "F5 1.5, E5 .5, D5 1, C5 1 | B4 1, C5 .5, B4 .5, G#4 1, B4 1 |")
PASO_A1, PASO_A2 = PASO_A + "A4 2, E5 1, C5 1 | B4 1, G#4 1, E4 2", PASO_A + "A4 1, C5 1, E5 1, A5 1 | A5 2, - 2"
PASO_B = ("C#5 3, D5 1 | E5 2, C#5 1, A4 1 | B4 3, C#5 1 | D5 2, B4 1, G#4 1 | D5 3, E5 1 | F#5 1.5, E5 .5, D5 1, B4 1 | C#5 1, E5 1, A5 2 |"
          "A5 .5, G#5 .5, F#5 1, E5 2 | F#5 3, G#5 1 | A5 2, F#5 1, D5 1 | E5 3, F#5 1 | E5 1, C#5 1, A#4 1, C#5 1 | D5 1.5, C#5 .5, B4 1, F#5 1 |"
          "E5 1, D5 1, B4 1, G#4 1 | A4 1, C#5 1, E5 1, A5 1 | A5 2, E5 1, - 1")
PASO_ENTRA = "E4 1, F4 1, G#4 1, B4 1 | D5 1, C5 1, B4 1, G#4 1 | A4 .5, B4 .5, C5 .5, D5 .5, E5 2 | E5 1, E5 1, E5 2"
ARM_A = "Am Am E7 E7 E7 E7 Am Am Dm Dm Am Am F E7 Am".split()
ARM_B = "A A E7 E7 E7 E7 A A D D A F#7 Bm E7 A A".split()

CUM_V = ("- 1, E5 1, G5 1, E5 1, B4 1.5, - .5, E5 1, F#5 1 | A5 1.5, G5 .5, F#5 1, D#5 1, B4 2, - 2 | - 1, B4 1, D#5 1, F#5 1, A5 1.5, - .5, G5 1, F#5 1 |"
         "G5 1.5, F#5 .5, E5 1, G5 1, E5 2, - 2 | - 1, E5 1, G5 1, B5 1, B5 1.5, - .5, A5 1, G5 1 | A5 1.5, G5 .5, E5 1, C5 1, A4 2, - 1, C5 1 |"
         "B4 1, D#5 1, F#5 1, A5 1, G5 1, F#5 1, D#5 1, F#5 1 | E5 3, - 1, E5 1, - 3")
CUM_E = ("G5 3, E5 1, C5 2, E5 2 | A5 3, F#5 1, D5 2, F#5 2 | B5 3, A5 1, G5 2, D5 2 | E5 2, G5 1, F#5 1, E5 2, B4 2 | C5 1, E5 1, A5 2, G5 1, E5 1, C5 2 |"
         "B4 1, E5 1, G5 2, F#5 1, E5 1, B4 2 | D#5 1, F#5 1, A5 1, G5 1, F#5 1, E5 1, D#5 1, F#5 1 | E5 4, - 4")
ARM_V, ARM_E = "Em B7 B7 Em Em Am B7 Em".split(), "C D G Em Am Em B7 Em".split()


def _abajo(nota, semis):
    m = TONO[nota[:-1]] + 12 * int(nota[-1]) - semis
    return f"{list(TONO)[m % 12]}{m // 12}"


def _tercera(nota, acorde):
    """La segunda voz: la nota del acorde que quede entre tres y ocho semitonos por debajo."""
    for s in (3, 4, 5, 7, 8):
        q = _abajo(nota, s)
        if q[:-1] in ACORDES[acorde].split():
            return q
    return _abajo(nota, 12)


def pasodoble(rng):
    bpm = 116.0
    co = 60 / bpm / 2  # una corchea; compás de cuatro
    partes = [(PASO_ENTRA, "E7 E7 Am E7".split(), "todos"), (PASO_A1, ARM_A + ["E7"], "clarinete"), (PASO_A2, ARM_A + ["Am"], "trompeta"),
              (PASO_B, ARM_B, "clarinete"), (PASO_B, ARM_B, "todos")]
    out = np.zeros(ns(sum(len(a) for _, a, _ in partes) * 4 * co + 2.0))
    t0 = 0.0
    hum = lambda: rng.normal(0, 0.006)
    for txt, arm, quien in partes:
        notas, _ = lee(txt)
        for t, nota, d in notas:
            f = hz(nota)
            ac = arm[min(len(arm) - 1, int(t // 4))]
            if quien != "trompeta":
                place(out, clarinete(rng, f, d * co * 0.92), max(0.0, float(t0 + t * co + hum())), 0.20)
            if quien != "clarinete":
                place(out, trompeta(rng, f, d * co * 0.86, 0.9), max(0.0, float(t0 + t * co + hum())), 0.24)
                place(out, trompeta(rng, hz(_tercera(nota, ac)), d * co * 0.86, 0.75), max(0.0, float(t0 + t * co + hum())), 0.15)
        for c, ac in enumerate(arm):
            t = t0 + c * 4 * co
            q = ACORDES[ac].split()
            for k in (0, 1):
                place(out, bajo(rng, hz(f"{q[0] if k == 0 else q[2]}2"), 1.6 * co), float(max(0, t + 2 * k * co + hum())), 0.50)
                place(out, golpe(rng, "bombo"), float(max(0, t + 2 * k * co + hum())), 0.50 if k == 0 else 0.34)
                for nota in q[:3]:
                    place(out, acordeon(rng, hz(f"{nota}4"), 0.7 * co, 0.8), float(max(0, t + (2 * k + 1) * co + hum())), 0.085)
            for k, g in ((0, .5), (1, .3), (1.5, .22), (2, .45), (3, .32), (3.5, .24)):
                place(out, golpe(rng, "caja"), float(max(0, t + k * co + hum() * 0.5)), g * 0.34 * rng.uniform(0.85, 1.1))
            if c % 8 == 0:
                place(out, golpe(rng, "plato"), float(t), 0.30)
        t0 += len(arm) * 4 * co
    return out


def cumbia(rng):
    co = 60 / 98.0 / 2  # compás de ocho corcheas
    partes = [(CUM_V, ARM_V, "acordeon"), (CUM_E, ARM_E, "todos"), (CUM_V, ARM_V, "trompeta"), (CUM_E, ARM_E, "todos")]
    out = np.zeros(ns(sum(len(a) for _, a, _ in partes) * 8 * co + 2.0))
    t0 = 0.0
    hum = lambda: rng.normal(0, 0.007)
    for txt, arm, quien in partes:
        for t, nota, d in lee(txt)[0]:
            f = hz(nota)
            ac = arm[min(len(arm) - 1, int(t // 8))]
            at = max(0.0, float(t0 + t * co + hum()))
            if quien != "trompeta":
                place(out, acordeon(rng, f, d * co * 0.9), at, 0.30)
            if quien != "acordeon":
                place(out, trompeta(rng, f, d * co * 0.8, 0.8), at, 0.15)
                place(out, trompeta(rng, hz(_tercera(nota, ac)), d * co * 0.8, 0.7), at, 0.10)
        for c, ac in enumerate(arm):
            t = t0 + c * 8 * co
            q = ACORDES[ac].split()
            for k, nota, d in ((0, q[0], 2.6), (3, q[1], 0.9), (4, q[2], 2.0), (6, q[0], 1.7)):
                place(out, bajo(rng, hz(f"{nota}2"), d * co), float(max(0, t + k * co + hum())), 0.46)
            for k in (2, 6):  # el teclado, a contratiempo
                for nota in q[:3]:
                    place(out, acordeon(rng, hz(f"{nota}4"), 0.8 * co, 0.8), float(max(0, t + k * co + hum())), 0.07)
            for k in (0, 4):
                place(out, golpe(rng, "bombo"), float(max(0, t + k * co)), 0.46)
                place(out, golpe(rng, "guiro"), float(max(0, t + k * co)), 0.17)
                place(out, golpe(rng, "guiro"), float(max(0, t + (k + 2) * co)), 0.13)
                place(out, golpe(rng, "guiro"), float(max(0, t + (k + 3) * co)), 0.13)
            for k, q_, g in ((1, "conga", .2), (2, "conga2", .3), (3, "conga", .22), (5, "conga", .2), (6, "conga2", .32), (7, "conga2", .28)):
                place(out, golpe(rng, q_), float(max(0, t + k * co + hum() * 0.5)), g)
            for k in (0, 2, 4, 6):
                place(out, golpe(rng, "campana"), float(max(0, t + k * co)), 0.06)
        t0 += len(arm) * 8 * co
    return out


def orquesta(rng, v):
    a, b = _u(pasodoble(rng)), _u(cumbia(rng))
    calla = ns(5.0)
    y = np.concatenate([a, np.zeros(calla), b, np.zeros(calla)])
    n = len(y)
    # por altavoces de feria, en una plaza: sin graves hondos ni brillo, algo apretados, y con las fachadas contestando
    y = sat(eq(lp(hp(y, 110, 2), 5200, 2), "peak", 1700, 0.8, 3.5) * 1.5, 1.0)
    ir = plaza_ir(rng, dur=2.0, size=(60.0, 90.0), rt60=1.3)[0]
    w = np.zeros(n)
    place_wrap(w, conv(y, ir, n + len(ir)), 0)
    return _u(y) + 0.42 * _u(w)


def _register():
    uno = dict(cat="ambience", q=3)
    lazo = dict(cat="ambience", loop=True)
    sound("amb.mp.grillos", stereo=True, norm=("int", -36.0, -3.0), q=2, desc="Plaza: crickets at night (48 s loop)", **lazo)(grillos)
    sound("amb.mp.mar", norm=("int", -26.0, -3.0), q=1, desc="Plaza: distant surf (54 s loop)", **lazo)(mar)
    sound("amb.mp.gente", norm=("int", -26.0, -3.0), q=1, desc="Plaza: distant crowd murmur, synthetic (44 s loop)", **lazo)(gente)
    sound("amb.mp.orquesta", norm=("int", -20.0, -2.0), q=2, desc="Plaza: fair PA playing an original pasodoble and cumbia (loop)", **lazo)(orquesta)
    sound("amb.mp.generador", norm=("int", -22.0, -3.0), q=2, desc="Plaza: petrol generator (12 s loop)", **lazo)(generador)
    sound("amb.mp.petardo", variants=8, norm=("lufs", -24.0, -2.0), desc="distant firecracker, no crack", **uno)(petardo)
    sound("amb.mp.cohete", variants=6, norm=("lufs", -24.0, -2.0), desc="distant rocket: whistle and thump", **uno)(cohete)
    sound("amb.mp.autillo", variants=2, norm=("lufs", -25.0, -2.0), desc="scops owl", **uno)(autillo)


if rec.has_bsb("1020", "1137", "1138", "1139", "1140"):
    _register()
