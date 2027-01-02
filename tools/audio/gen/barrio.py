"""Barri de Jaén (mapa mp_jaen): una mañana de febrero, recién pasado un temporal. Nada de chicharras, golondrinas ni vencejos.

Camas y ráfagas (2D, estéreo):
  amb.ja.viento     viento entre casas, sin sobresaltos (CC0, BigSoundBank 0625 y 0907): los sobresaltos los pone el reloj de ráfagas
  amb.ja.racha      una racha entera: crece unos 3,2 s, pasa y se va (0625, 0147, 0907)
Lo que mueve cada racha, en su sitio del mapa (Ambience.js, `rachas`):
  amb.ja.lona       toldos y lonas: aletazos hondos, sin chasquido (con 0576)
  amb.ja.persiana   persiana de ventana suelta: listones contra el marco
  amb.ja.cierre     cierre metálico de un local: temblor de lamas
  amb.ja.chapa      la chapa de un contenedor que se comba y vuelve (con 1773 y 1777, mucho más graves)
  amb.ja.pino       el pino caído: crujido de fibra y roce de agujas (con 0907)
  amb.ja.columpio   el herraje del columpio: un quejido a la ida y otro a la vuelta, cada vez más corto
  amb.ja.hojas      hojarasca arrastrada por la acera
  amb.ja.cable      el cable de la luz que zumba con el aire (bucle; su volumen sigue a la racha)
Agua, bar y vida:
  amb.ja.goteo      gotas de un canalón en su charco (bucle)
  amb.ja.canalon    hilo de agua dentro de una bajante (bucle)
  amb.ja.radio      la radio del bar, olvidada y bajita: alguien habla, sin una sola palabra (bucle)
  amb.ja.tortola    tórtola turca en una antena
  amb.ja.coche      coche que pasa lejos, con la carretera mojada
Suelos y balas que no había:
  foot.caucho.*     la goma continua de la plaza: blanda y sorda
  foot.picon.*      grava volcánica: crujido ligero y vidrioso
  foot.mojado       lo que añade la suela sobre suelo mojado (encima de la pisada de siempre)
  impact.caucho / impact.picon / impact.chapa   (chapa grande y hueca: contenedor, caja de camión, autobús)

Nada de lo que mueve el viento puede pasar por un disparo: ataques blandos, poca energía por encima de 2 kHz y ningún compás seguido (se mide como
los petardos de la plaza, tools/audio/petardos.py).

  tools/audio/.venv/bin/python tools/audio/gen/barrio.py <carpeta assets/audio> [nombre…] [--fichas]
escribe los .ogg y pone al día <carpeta>/manifest.json y src/audio/soundManifest.js, sin tocar los demás sonidos. --fichas: los .ogg ya están en
la carpeta (recién copiados, por ejemplo) y solo hay que apuntarlos.
"""
from __future__ import annotations

import os
import sys

if __name__ == "__main__":
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from gen import impacts as SI
from gen import rec_foley as RF
from gen.rec_ambience import _src, make_loop
from gen.verbena import _frase
from lib import foley as F
from lib import rec
from lib.dsp import SR, band_noise_periodic, bp, conv, eq, hp, lp, lp0, modal_ir, ns, place, place_wrap, sat, svf, white
from lib.ir import distant_ir, street_ir
from lib.registry import sound

KI = "kenney_impact-sounds"
RD = "oga_breaking_rubberduck"


def _u(x):
    return x / (np.max(np.abs(x)) + 1e-12)


def _ss(a, b, t):
    u = np.clip((t - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def _llana(x, seg=1.5, suelo=0.25):
    """Quita a una grabación sus propias subidas y bajadas: deja la textura a nivel constante."""
    m = x if x.ndim == 1 else np.sqrt(np.mean(x ** 2, axis=0))
    e = np.sqrt(np.maximum(lp0(m ** 2, 1 / seg), 0))
    return x / np.maximum(e, suelo * np.median(e))


def _vaga(n, rng, hz, amp, lo=0.5, hi=1.6):
    """Curva que se pasea alrededor de 1, con desviación `amp`."""
    x = lp0(white(n, rng), hz)
    return np.clip(1 + amp * x / (np.std(x) + 1e-12), lo, hi)


def _cola(x, seg=0.25):
    y = x.copy()
    m = min(ns(seg), y.shape[-1])
    y[..., -m:] *= np.linspace(1, 0, m) ** 2
    return y


def _aire(rng, y, corte=4200.0, mojado=0.25, ancho=14.0, cola=1.1):
    """Oído a unos metros, en la calle: algo menos de agudos y un rastro de fachadas."""
    y = lp(hp(y, 60, 2), corte, 2)
    ir = street_ir(rng, dur=cola, width=ancho, rt60=0.9, far=0.6)
    w = conv(y, ir if ir.ndim == 1 else ir[0], len(y) + ns(cola * 0.7))
    d = np.pad(y, (0, len(w) - len(y)))
    return _cola(d + mojado * w * (np.max(np.abs(d)) / (np.max(np.abs(w)) + 1e-12)), 0.3)


# ------------------------------------------------------------------------------------------------ el viento
def viento(rng, v):
    L, xf = 34.0, 4.0
    a = _llana(_src("0625", stereo=True))
    b = hp(_llana(_src("0907", stereo=True)), 700, 1)
    y = make_loop(a, 1.0, L, xf) + 0.16 * make_loop(b, 52.0, L, xf)
    n = y.shape[-1]
    y *= 1 + 0.16 * band_noise_periodic(n, rng, 0.03, 0.35) / 3  # respira muy poco
    return hp(y, 55, 1)


def _trozo(x, t, n):
    a = int(t * SR)
    return x[..., a:a + n]


def racha(rng, v):
    """Sube a empujones, aúlla un poco en los rincones (dos resonancias que trepan con la fuerza) y se apaga antes por los agudos."""
    dur, pico = [(8.6, 3.2), (7.8, 3.0), (9.2, 3.4), (8.2, 3.2), (7.4, 2.9)][v]
    n = ns(dur)
    t = np.arange(n) / SR
    env = _ss(0, pico, t) ** 1.7 * (1 - _ss(pico + 0.5, dur, t)) ** 1.35
    fuerza = np.clip(env * _vaga(n, rng, 1.1, 0.26, 0.4, 1.7), 0, 1.3)
    env = fuerza * _vaga(n, rng, 4.5, 0.18)
    cuerpo = _trozo(_llana(_src("0625", stereo=True), 2.5), [24.0, 32.5, 40.0, 16.0, 55.0][v], n)
    silba = _trozo(_llana(_src("0147"), 2.5), [55.0, 66.0, 24.0, 88.0, 32.0][v], n)
    hojas = _trozo(_llana(_src("0907", stereo=True), 2.5), [18.0, 30.0, 44.0, 88.0, 2.0][v], n)
    corte = 340 + 2100 * fuerza ** 1.4
    tono = rng.uniform(0.85, 1.15)
    fuera = np.zeros((2, n))
    va = np.clip((t - pico) / 3.2, -1, 1) * rng.choice([-1, 1]) * 0.55  # cruza de un lado a otro
    for ch in range(2):
        g = np.sqrt(0.5 * (1 + (va if ch else -va)))
        c = svf(cuerpo[ch], corte, 0.6, "lp")
        a = svf(cuerpo[ch], tono * (190 + 260 * fuerza) * (1 + 0.04 * ch), 7.0, "bp") + 0.55 * svf(cuerpo[ch], tono * (430 + 420 * fuerza) * (1 - 0.05 * ch), 9.0, "bp")
        fuera[ch] = g * (0.8 * c + 1.0 * a * fuerza + 0.45 * bp(silba, 200, 900) * fuerza + 0.20 * hp(hojas[ch], 900, 2) * fuerza) * env
    return hp(fuera, 45, 2)


# ------------------------------------------------------------------------------------------------ lo que mueve
def lona(rng, v):
    """Tela floja que coge aire: bate de cinco a nueve veces por segundo sin callarse entre medias. Ningún golpe suelto: eso sería un tiro."""
    dur = [2.4, 3.2, 2.0, 2.8, 3.6, 2.2][v]
    n = ns(dur)
    t = np.arange(n) / SR
    soplo = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.9 * _vaga(n, rng, 1.6, 0.25)
    y = np.zeros(n)
    todo = np.zeros(n)
    for lo, sube, g in ((3.4, 3.0, 1.0), (5.6, 4.2, 0.62)):  # dos bordes de la tela, cada uno a su aire: si batieran a compás, sería una ráfaga
        ritmo = np.clip((lo + sube * soplo) * _vaga(n, rng, 3.5, 0.34, 0.45, 1.8), 2.4, 11.0)
        fase = np.cumsum(ritmo) / SR + rng.random()
        u = fase % 1.0
        vez = np.floor(fase).astype(int)
        fuerza = rng.uniform(0.45, 1.0, vez.max() + 1)[vez]
        bate = np.maximum(lp0(np.clip(u / 0.30, 0, 1) ** 1.4 * np.exp(-np.clip(u - 0.30, 0, None) * 3.0) * fuerza, 20), 0)  # se hincha y se vacía
        seco = np.maximum(lp0(np.clip(u / 0.20, 0, 1) ** 2 * np.exp(-np.clip(u - 0.20, 0, None) * 8) * fuerza, 30), 0)
        y += g * (0.9 * bp(white(n, rng), 110, 560) * (0.24 + bate) + 0.66 * bp(white(n, rng), 480, 2000) * (0.10 + seco))
        todo += g * bate
    bate = todo
    roce = bp(white(n, rng), 1400, 3600) * (0.25 + 0.75 * bate)
    y = _u((y + 0.11 * roce) * soplo)
    bolsa = rec.events(_src("0576"), thresh_db=-26, min_gap=0.25, dur=0.4, spread_db=14)
    for i in np.nonzero(np.diff(vez))[0][::3]:  # y lona gruesa de verdad por debajo
        b = lp(hp(bolsa[int(rng.integers(len(bolsa)))], 140, 2), 1700, 2)
        place(y, _u(b * np.clip(np.arange(len(b)) / ns(0.020), 0, 1) ** 2), int(i), 0.20 * soplo[i])
    return _aire(rng, _u(y), 2600, 0.2)


def _toque(key, pitch, corte, dur=0.22):
    x = _src_ki(key)
    on = rec.onsets(x, thresh_db=-26, min_gap=0.05)
    y = rec.cut(x, on[0] if on else 0, min(dur, len(x) / SR - 0.02), fade_out=0.06)
    y = lp(rec.resample_pitch(y, pitch), corte, 2)
    return _u(y * np.clip(np.arange(len(y)) / ns(0.011), 0, 1) ** 1.3)  # un golpe blando, no un chasquido


def _src_ki(name, pid=KI):
    x = rec.load(pid, name, mono=True)
    return _u(hp(x - np.mean(x), 30, 2))


def persiana(rng, v):
    """Persiana de ventana con la cinta floja: el aire la levanta un dedo y la suelta contra el marco."""
    golpes = [3, 2, 4, 3][v]
    y = np.zeros(ns(golpes * 0.62 + 0.9))
    t = 0.05
    for i in range(golpes):
        g = [1.0, 0.7, 0.5, 0.35][i] * rng.uniform(0.85, 1.1)
        place(y, _u(hp(_toque(f"impactPlank_medium_00{int(rng.integers(5))}.ogg", rng.uniform(0.85, 1.0), 2300), 260, 2)), float(t), g)
        place(y, F.thud(rng, rng.uniform(150, 190), 0.016, 620), float(t), 0.16 * g)
        for _ in range(int(rng.integers(11, 18))):  # los listones, uno tras otro
            place(y, _toque(f"impactWood_light_00{int(rng.integers(5))}.ogg", rng.uniform(1.0, 1.25), 2800, 0.07), float(t + 0.015 + rng.exponential(0.085)), 0.46 * g * rng.uniform(0.4, 1))
        t += rng.uniform(0.28, 0.72)
    return _aire(rng, _u(y), 3000, 0.22)


def cierre(rng, v):
    """Cierre enrollable de un local: lamas de acero que tiemblan en la guía y un golpe al asentar."""
    dur = [1.8, 2.4, 1.5][v]
    n = ns(dur + 0.5)
    y = np.zeros(n)
    t = 0.05
    ritmo = rng.uniform(13, 18)  # temblor de la hoja, en hercios
    while t < dur:
        u = t / dur
        g = np.sin(np.pi * min(1, u + 0.06)) ** 1.2 * rng.uniform(0.35, 1)
        f = rng.uniform(190, 330)
        m = F.metal(rng, f, 9, "random", rng.uniform(0.05, 0.10), tilt=0.9, ms=1.6, bright=0.25, jitter=0.05)
        m = m * np.clip(np.arange(len(m)) / ns(0.022), 0, 1)
        place(y, lp(m, 1900, 2), float(t), g)
        t += rng.uniform(0.75, 1.3) / ritmo
    g = hp(_toque(f"impactPlate_heavy_00{v}.ogg", 0.7, 1100, 0.4), 120, 2)
    g = g + 0.35 * np.pad(F.thud(rng, 104, 0.035, 400), (0, len(g)))[:len(g)]
    sube = np.clip(np.arange(len(g)) / ns(0.045), 0, 1)
    place(y, g * sube * sube * (3 - 2 * sube), float(dur * 0.62), 1.15)  # entra en 45 ms: nada de lo que mueve el viento pega como un disparo
    return _aire(rng, _u(y), 2600, 0.28)


def chapa(rng, v):
    """La pared de un contenedor de seis metros: se comba hacia dentro y salta al volver. Casi todo entre 70 y 400 Hz."""
    dur = [2.6, 3.2, 2.2, 3.0][v]
    n = ns(dur)
    y = np.zeros(n)
    f0 = rng.uniform(66, 84)
    frec = f0 * np.array([1, 1.58, 2.24, 2.92, 3.6, 4.85, 6.3, 8.1]) * rng.uniform(0.97, 1.03, 8)
    ir = modal_ir(ns(1.5), frec, np.array([1.1, .95, .85, .7, .6, .45, .3, .22]), np.array([.55, .9, 1, .85, .7, .5, .35, .2]), rng=rng)
    bom = _src("1777" if v % 2 else "1773")
    on = rec.onsets(bom, thresh_db=-20, min_gap=0.1)
    bom = rec.cut(bom, on[0] if on else 0, 0.5, fade_out=0.2)
    bom = lp(rec.resample_pitch(bom, 0.3), 620, 2)
    bom = _u(bom * np.clip(np.arange(len(bom)) / ns(0.012), 0, 1))
    veces = [(0.15, 1.0)] + [(0.15 + rng.uniform(0.5, 0.9), rng.uniform(0.4, 0.75)), (0.15 + rng.uniform(1.1, 1.7), rng.uniform(0.2, 0.45))][:1 + v % 2]
    for t, g in veces:
        k = ns(0.03)
        pulso = np.hanning(k) + 0.25 * white(k, rng) * np.hanning(k)  # empuja, no golpea
        place(y, _u(conv(pulso, ir, len(ir) + k)), float(t), g)
        place(y, bom, float(t + 0.008), 0.42 * g)
    quejido = F.scrape(rng, dur * 0.6, 160, 900, 0.7, res=[(240, 9, .6), (410, 11, .5), (680, 12, .4)], density=70)
    place(y, _u(lp(quejido, 900, 2)) * np.hanning(len(quejido)), 0.05, 0.16)
    return _aire(rng, hp(_u(y), 62, 2), 1700, 0.22, 18.0, 1.3)


def pino(rng, v):
    """Tronco vencido que vuelve a cargar: la fibra avanza a saltitos (20 a 90 por segundo) y la oyes a través de la madera."""
    dur = [2.8, 3.6, 2.4, 3.2][v]
    n = ns(dur)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for k in range(int(rng.integers(2, 4))):
        a = rng.uniform(0.05, dur * 0.55)
        d = rng.uniform(0.5, 1.3)
        m = ns(d)
        u = np.arange(m) / m
        ritmo = rng.uniform(13, 24) * (1 + rng.uniform(0.6, 1.6) * np.sin(np.pi * u) ** 1.3) * _vaga(m, rng, 9, 0.10)
        fase = np.cumsum(np.maximum(ritmo, 6)) / SR
        saltos = np.nonzero(np.diff(np.floor(fase)) > 0)[0]
        tren = np.zeros(m + ns(0.25))
        for s in saltos:
            q = ns(rng.uniform(0.0012, 0.003))
            tren[s:s + q] += np.hanning(q) * rng.uniform(0.35, 1) * np.sin(np.pi * s / m) ** 0.7
        base = rng.uniform(0.85, 1.15)
        ir = modal_ir(ns(0.2), np.array([205, 395, 640, 980, 1450, 2150]) * base, np.array([.05, .05, .042, .034, .024, .015]), np.array([.35, .8, 1, .95, .7, .35]), rng=rng)
        place(y, _u(conv(tren, ir, len(tren))), float(a), rng.uniform(0.55, 1))
    agujas = _trozo(hp(_llana(_src("0907"), 0.6), 1100, 2), [20.0, 31.0, 98.0, 7.0][v], n)
    y = _u(y) + 0.20 * agujas / (np.std(agujas) + 1e-9) * 0.28 * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.2
    return _aire(rng, _u(y), 3600, 0.18)


def columpio(rng, v):
    """Gancho de hierro sin engrasar: a cada vaivén (2,6 s, cadena de 1,7 m) un quejido a la ida y otro, más grave, a la vuelta."""
    T = 2.6
    veces = [3, 4, 3][v]
    y = np.zeros(ns(veces * T + 1.0))
    f0 = [1480.0, 1320.0, 1610.0][v]
    for i in range(veces * 2):
        ida = i % 2 == 0
        g = 0.82 ** i * rng.uniform(0.85, 1.05)
        d = (0.42 if ida else 0.33) * 0.95 ** i
        m = ns(d)
        u = np.arange(m) / m
        f = f0 * (1.0 if ida else 0.83) * (1 + 0.13 * np.sin(np.pi * u) ** 0.8 - 0.05 * u) * _vaga(m, rng, 30, 0.005)
        ph = 2 * np.pi * np.cumsum(f) / SR
        roza = 1 + 0.55 * np.sign(np.sin(2 * np.pi * np.cumsum(np.full(m, rng.uniform(70, 110))) / SR)) * np.sin(np.pi * u)
        s = (np.sin(ph) + 0.5 * np.sin(2.01 * ph + 1) + 0.28 * np.sin(3.02 * ph) + 0.12 * np.sin(4.9 * ph)) * lp(roza, 900, 1)
        s = s + 0.18 * bp(white(m, rng), 900, 3800)
        place(y, s * np.sin(np.pi * u) ** 0.6, float(0.1 + i * T / 2 + rng.normal(0, 0.02)), 0.8 * g)
        place(y, lp(F.rattle(rng, 0.25, 4, 900, 2600, 0.03), 3000, 2), float(0.1 + i * T / 2 + d * 0.6), 0.10 * g)
    return _aire(rng, _u(y), 4200, 0.2, 30.0)


def hojas(rng, v):
    """Hojarasca seca por encima y mojada por debajo: raspa la acera mientras dura el soplo."""
    dur = [3.0, 2.4, 3.6, 2.8][v]
    n = ns(dur)
    t = np.arange(n) / SR
    env = _ss(0, dur * 0.4, t) * (1 - _ss(dur * 0.55, dur, t))
    forma = lambda q: float(np.interp(q, t[::480], env[::480]))  # noqa: E731
    y = _u(F.grains(rng, dur, lambda q: 20 + 260 * forma(q), 900, 5200, (0.6, 3.5), decay_curve=forma))[:n]
    y = np.pad(y, (0, max(0, n - len(y))))
    for _ in range(int(9 + 5 * (v % 2))):  # alguna hoja grande que da tumbos
        a = rng.uniform(0.1, dur - 0.5)
        k = ns(rng.uniform(0.05, 0.14))
        place(y, bp(white(k, rng), 500, 2600) * np.hanning(k), float(a), rng.uniform(0.1, 0.35) * forma(a))
    roce = _trozo(hp(_llana(_src("0907"), 0.5), 1500, 2), [5.0, 24.0, 88.0, 14.0][v], n)
    return _cola(lp(_u(y) + 0.07 * roce * env, 6500, 1), 0.3)


def cable(rng, v):
    """Remolinos tras un cable de 2 cm a 6–10 m/s: bandas estrechas que vagan, oídas a través del poste. Sin tono fijo."""
    L = 20.0
    n = ns(L)
    y = np.zeros(n)
    for f, a, q in ((96, .55, 9), (143, .8, 9), (191, 1.0, 8), (288, .75, 10), (383, .5, 12), (575, .22, 18)):
        b = band_noise_periodic(n, rng, f - q, f + q)
        y += a * b * (0.55 + 0.45 * np.clip(0.5 + band_noise_periodic(n, rng, 0.05, 0.5) / 3, 0, 1.4))
    silbo = band_noise_periodic(n, rng, 640, 780) * np.clip(band_noise_periodic(n, rng, 0.05, 0.4) / 2.2, 0, 1) ** 1.5
    y = y + 0.10 * silbo + 0.05 * band_noise_periodic(n, rng, 150, 900, -3)
    return y


# ------------------------------------------------------------------------------------------------ agua
def _gota(rng, hondo):
    """Gota en un charco: el golpecito y, a los 8 ms, la burbuja que canta (sube de tono y se apaga en 20 ms)."""
    y = np.zeros(ns(0.16))
    k = ns(0.004)
    place(y, bp(white(k, rng), 1500, 6000) * np.hanning(k), 0, 0.10)
    f = rng.uniform(900, 1500) if hondo else rng.uniform(1500, 3000)
    place(y, F.bubble(rng, f, rng.uniform(0.022, 0.045), rng.uniform(1.25, 1.7)), 0.008, 1.0)
    if rng.random() < 0.45:  # la gotita que salta detrás
        place(y, F.bubble(rng, f * rng.uniform(1.3, 1.9), 0.014, 1.3), float(rng.uniform(0.05, 0.10)), 0.35)
    return y


def goteo(rng, v):
    L = [22.0, 26.0][v]
    n = ns(L)
    y = np.zeros(n)
    # cada punto del alero gotea a su ritmo; todos cierran el ciclo
    for cada, g, hondo in (((0.84, 1.0, True), (1.9, .6, False), (2.75, .8, True), (4.4, .4, False)), ((1.25, .9, False), (0.62, .45, False), (3.1, 1.0, True), (5.3, .5, True)))[v]:
        k = int(round(L / cada))
        fase = rng.uniform(0, cada)
        for i in range(k):
            place_wrap(y, _gota(rng, hondo), float((fase + i * L / k + rng.normal(0, cada * 0.045)) % L), g * rng.uniform(0.55, 1))
    y = _u(y)
    w = np.zeros(n)
    ir = street_ir(rng, dur=0.7, width=5.0, rt60=0.5, far=0.2)
    place_wrap(w, conv(y, ir if ir.ndim == 1 else ir[0], n + ns(0.7)), 0)
    y = y + 0.10 * _u(w)
    e = lp0(np.abs(y), 20)  # entre gota y gota, silencio de verdad: el soplo de la cola no se oye y pesaba la mitad del archivo
    return lp(y * np.clip(e / 0.0006, 0, 1), 7000, 2)


def canalon(rng, v):
    """Hilo de agua que baja por un tubo de zinc de tres metros: burbujas, y el tubo que les pone voz de botella."""
    L = 12.0
    n = ns(L)
    y = np.zeros(n)
    for _ in range(int(L * 85)):
        place_wrap(y, F.bubble(rng, float(np.exp(rng.uniform(np.log(420), np.log(2400)))), rng.uniform(0.008, 0.03), rng.uniform(1.1, 1.5)), float(rng.uniform(0, L)), rng.uniform(0.1, 1) ** 2)
    y = _u(y) + 0.05 * band_noise_periodic(n, rng, 300, 3600, -4) * (0.7 + 0.3 * band_noise_periodic(n, rng, 0.3, 3) / 3)
    y = np.concatenate([y, y])
    for f, q, g in ((286, 7, 8), (572, 8, 6), (860, 9, 4), (1430, 9, 3)):
        y = eq(y, "peak", f, q, g)
    return lp(hp(y, 180, 2), 4800, 2)[n:]


# ------------------------------------------------------------------------------------------------ gente y bichos
def radio(rng, v):
    """Dos voces que se turnan leyendo las noticias, por un altavoz de ocho centímetros: cadencia de habla y ninguna palabra."""
    L = 38.0
    n = ns(L)
    y = np.zeros(n)
    t = 0.0
    voz = 0
    while t < L - 1.5:
        g = [1.0, 0.85][voz % 2]
        for _ in range(int(rng.integers(3, 6))):
            f = _frase(rng)
            if t + len(f) / SR > L - 0.3:
                f = f[:0]
                t += 0.3
                continue
            place(y, _u(f), float(t), g * rng.uniform(0.8, 1))
            t += len(f) / SR + rng.uniform(0.12, 0.42)
        t += rng.uniform(0.5, 1.1)
        voz += 1
    y = y + 0.012 * band_noise_periodic(n, rng, 400, 3600)  # soplo de la emisora
    y = np.concatenate([y, y])
    y = lp(hp(y, 420, 2), 2700, 3)
    y = eq(eq(y, "peak", 980, 1.6, 5.0), "peak", 2050, 2.2, 4.0)
    return sat(_u(y), 2.0)[n:]


def tortola(rng, v):
    """Tórtola turca: «cu-cuuu-cu», con el acento en la segunda, seis o siete veces seguidas."""
    veces = [5, 6, 4][v]
    f0 = [472.0, 448.0, 500.0][v]
    paso = rng.uniform(1.62, 1.78)
    y = np.zeros(ns(veces * paso + 0.5))
    for i in range(veces):
        for at, d, a, b, g in ((0.0, 0.20, .97, .99, .55), (0.27, 0.60, .99, 1.13, 1.0), (1.02, 0.27, .98, .94, .6)):
            m = ns(d * rng.uniform(0.96, 1.04))
            u = np.arange(m) / m
            f = f0 * (a + (b - a) * np.sin(np.pi * np.clip(u * 0.62, 0, 1))) * (1 + 0.004 * np.sin(2 * np.pi * 27 * u * d))
            ph = 2 * np.pi * np.cumsum(f) / SR
            soplo = bp(white(m, rng), f0 * 0.8, f0 * 1.7)
            s = np.sin(ph) + 0.10 * np.sin(2 * ph + .6) + 0.03 * np.sin(3 * ph) + 0.05 * soplo / (np.std(soplo) + 1e-9)
            s *= np.minimum(1, u / (0.055 / d)) * np.minimum(1, (1 - u) / (0.09 / d))
            place(y, s, float(0.05 + i * paso + at), g * rng.uniform(0.92, 1.0) * (0.75 if i == 0 else 1))
    ir = street_ir(rng, dur=1.3, width=16.0, rt60=1.0, far=0.8)
    w = conv(y, ir if ir.ndim == 1 else ir[0], len(y) + ns(0.8))
    y = np.pad(y, (0, len(w) - len(y)))
    return _cola(lp(y + 0.28 * _u(w), 2600, 2), 0.5)


def coche(rng, v):
    """Un coche por la carretera de arriba, mojada: todo es el agua que levantan las ruedas; del motor queda un fondo."""
    dur = [8.5, 7.5, 9.5][v]
    n = ns(dur)
    t = np.arange(n) / SR - dur * 0.47
    vel, lejos = [22.0, 25.0, 19.0][v], 48.0
    r = np.sqrt(lejos ** 2 + (vel * t) ** 2)
    env = (lejos / r) ** 2.1
    dop = 1 / (1 + vel * vel * t / r / 343)
    agua = svf(white(n, rng), np.clip(1500 * dop * (0.55 + 0.45 * env), 200, 4000), 0.55, "bp") + 0.35 * svf(white(n, rng), np.clip(2900 * dop, 200, 6000), 0.5, "bp") * env
    motor = lp(white(n, rng), 160, 2) * 1.1 + 0.20 * np.sin(2 * np.pi * np.cumsum(92 * dop) / SR)
    y = (agua * _vaga(n, rng, 9, 0.16) + 0.35 * motor) * env
    y *= np.clip((np.arange(n) / SR) / 1.0, 0, 1) * np.clip((n - np.arange(n)) / SR / 1.6, 0, 1)
    ir = distant_ir(rng, dur=1.8, rt60=1.2, lpf=1500)[0]
    return lp(_u(y) + 0.18 * _u(conv(y, ir, n)), 3000, 2) * np.clip((n - np.arange(n)) / SR / 0.6, 0, 1)


# ------------------------------------------------------------------------------------------------ pisadas
def _equipo(rng, y):
    return RF._mix(len(y), (0.0, y, 1.0), (0.01, F.rattle(rng, 0.12, 4, 2500, 7000, 0.025), 0.05), (0.0, F.cloth(rng, 0.18, 0.8), 0.05))


def pisa_caucho(rng, v, corre):
    """Goma in situ de tres o cuatro centímetros: traga los agudos y devuelve un «pum» corto. Mojada, la suela se despega."""
    if corre:
        y = RF._pick(["bsb:0514", "bsb:1319"], v, 6, 0.15, 0.17)
    else:
        y = RF._pick([f"{KI}:footstep_carpet_00{i}.ogg" for i in range(5)] + ["bsb:1318"], v, 6, 0.25, 0.30)
    k = int(np.argmax(np.convolve(y * y, np.ones(ns(0.005)), "same")))
    y = y[max(0, k - ns(0.012)):].copy()
    y = lp(rec.resample_pitch(y, rng.uniform(0.9, 0.97)), 1900 if not corre else 2200, 2)
    y *= np.clip(np.arange(len(y)) / ns(0.004), 0, 1)
    m = len(y) + ns(0.12)
    partes = [(0.0, _u(y), 0.8), (0.006, F.thud(rng, rng.uniform(92, 118), 0.024 if corre else 0.022, 380, 0.8), 0.5 if corre else 0.45)]
    q = ns(rng.uniform(0.018, 0.030))  # el despegue: una ventosa muy floja
    u = np.arange(q) / q
    f = rng.uniform(900, 1500) * (1 + 0.5 * u)
    partes.append((rng.uniform(0.085, 0.12) if not corre else rng.uniform(0.06, 0.08), np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(q) + 0.5 * bp(white(q, rng), 900, 3000) * np.hanning(q), 0.085 if v % 2 else 0.05))
    y = _cola(hp(RF._mix(m, *partes), 55, 2), 0.05)
    return _equipo(rng, y) if corre else y


def pisa_picon(rng, v, corre):
    """Picón: piedra llena de agujeros, pesa la mitad que la grava y suena a cristal roto pequeño."""
    keys = ["bsb:3216", "bsb:1117"] if corre else ["bsb:0510", "bsb:1117", "bsb:0085"]
    y = RF._pick(keys, v, 6, 0.15 if corre else 0.25, 0.24 if corre else 0.36, salt=3)
    k = int(np.argmax(np.convolve(y * y, np.ones(ns(0.012)), "same")))  # la pisada, no el roce de antes: si no, suena tarde
    y = y[max(0, k - ns(0.018)):].copy()
    y *= np.clip(np.arange(len(y)) / ns(0.004), 0, 1) * np.exp(-np.clip(np.arange(len(y)) / SR - 0.05, 0, None) / (0.05 if corre else 0.085))
    fo = min(len(y) // 3, ns(0.05))
    y[-fo:] *= np.linspace(1, 0, fo) ** 2
    y = rec.resample_pitch(y, rng.uniform(1.12, 1.22))
    y = eq(eq(y, "lowshelf", 260, 0.7, -3.0), "highshelf", 3200, 0.7, 3.0)
    d = 0.16 if corre else 0.22
    baja = lambda t: np.exp(-t / (0.05 if corre else 0.075))  # noqa: E731
    g = _u(F.grains(rng, d, 1500, 2200, 8200, (0.25, 1.1), decay_curve=baja))
    p = _u(F.pings(rng, d, lambda t: 260 * np.exp(-t / 0.07), 2400, 6200, (0.004, 0.014), decay_curve=baja))
    y = RF._mix(len(y) + ns(0.1), (0.0, _u(y), 1.0), (0.006, g, 0.34), (0.008, p, 0.26))
    y = _cola(lp(hp(y, 110, 2), 9500, 2), 0.05)
    return _equipo(rng, y) if corre else y


def pisa_mojado(rng, v):
    """Solo el agua de la suela: el chasquidito al pisar y el hilo al despegar."""
    y = np.zeros(ns(0.26))
    k = ns(0.030)
    u = np.arange(k) / k
    place(y, bp(white(k, rng), 1300, 5200) * np.clip(u / 0.15, 0, 1) * np.exp(-u * 3.2), 0.004, 0.7)
    for _ in range(int(rng.integers(3, 7))):
        place(y, F.bubble(rng, rng.uniform(1100, 3200), rng.uniform(0.006, 0.016), 1.4), float(rng.uniform(0.005, 0.06)), rng.uniform(0.15, 0.5))
    t0 = rng.uniform(0.10, 0.15)
    k = ns(rng.uniform(0.035, 0.06))
    u = np.arange(k) / k
    place(y, svf(white(k, rng), 1400 + 2600 * u, 1.4, "bp") * np.hanning(k), float(t0), 0.5)
    return _cola(y, 0.04)


# ------------------------------------------------------------------------------------------------ impactos
def _golpe(key, dur, pitch=1.0, pid=KI, tau=None):
    x = _src_ki(key, pid)
    on = rec.onsets(x, thresh_db=-30, min_gap=0.05)
    o = on[0] if on else 0
    d = min(dur, len(x) / SR - o / SR)
    y = rec.cut(x, o, d, pre=0.001, hold=d * 0.35 if tau else None, tau=tau, fade_out=min(0.05, d * 0.3))
    return _u(rec.resample_pitch(y, pitch))


def bala_caucho(rng, v):
    y = np.zeros(ns(0.5))
    place(y, _u(SI.tick(rng, 2.2)), 0, 0.30)
    place(y, _u(SI.burst(rng, 0.06, 220, 1500, 0.011, 0.0006)), 0, 0.8)
    place(y, F.thud(rng, rng.uniform(135, 175), 0.016, 520), 0, 0.8)
    place(y, lp(_golpe(f"impactSoft_medium_00{v % 5}.ogg", 0.22, rng.uniform(1.05, 1.2)), 2600, 2), 0, 0.6)
    place(y, _u(lp(SI.debris(rng, 0.28, 900, 500, 3000, 0.06, 0.08, (0.5, 1.6)), 2600, 2)), ns(0.012), 0.16)  # migas de goma
    return hp(y, 90, 2)


def bala_picon(rng, v):
    y = np.zeros(ns(0.85))
    place(y, _u(SI.tick(rng, 1.2)), 0, 0.5)
    place(y, _u(SI.burst(rng, 0.06, 500, 4200, 0.010, 0.0006)), 0, 0.75)
    place(y, F.thud(rng, rng.uniform(95, 130), 0.016, 600), 0, 0.45)
    pala = rec.events(_u(_src("1305")), thresh_db=-22, min_gap=0.3, dur=0.35, spread_db=6)
    if pala:
        place(y, _u(hp(rec.resample_pitch(pala[(v * 5 + 1) % len(pala)], 1.25), 500, 2)), ns(0.004), 0.5)
    place(y, _u(SI.debris(rng, 0.55, 2400, 1800, 8200, 0.11, 0.16, (0.2, 1.0))), ns(0.006), 0.45)  # la que salta y vuelve a caer
    place(y, _u(F.pings(rng, 0.5, lambda t: 150 * np.exp(-t / 0.12) + 10, 2300, 6400, (0.005, 0.018))), ns(0.01), 0.35)
    return hp(y, 110, 2)


def bala_chapa(rng, v):
    """Chapa grande con aire detrás: el taladro, el «clonc» de la plancha y el cajón que se queda sonando."""
    y = np.zeros(ns(1.25))
    place(y, _u(SI.tick(rng, 0.8)), 0, 0.55)
    place(y, _golpe([f"impactPlate_heavy_00{v % 5}.ogg", f"impactTin_medium_00{v % 5}.ogg"][v % 2], 0.6, rng.uniform(0.78, 0.92), tau=0.16), 0, 0.85)
    place(y, _golpe(f"bfh1_metal_hit_0{1 + v % 6}.ogg", 0.5, rng.uniform(0.7, 0.85), RD, 0.12), 0, 0.5)
    f0 = rng.uniform(88, 128)
    k = f0 * np.array([1, 1.62, 2.31, 3.1, 4.2, 5.6, 7.4])
    ir = modal_ir(ns(0.95), k * rng.uniform(0.96, 1.04, 7), np.array([.55, .5, .42, .34, .26, .2, .15]), np.array([.9, 1, .85, .6, .45, .3, .2]), rng=rng)
    m = ns(0.003)
    place(y, _u(conv(np.hanning(m), ir, len(ir))), 0, 0.75)
    return _cola(hp(y, 75, 2), 0.2)


# ------------------------------------------------------------------------------------------------ registro
def _v(fn, corre):
    return lambda rng, v: fn(rng, v, corre)


CAMA = ("int", -33.0, -3.0)
LISTA = {  # nombre: (función, variantes, bucle, estéreo, sonoridad, calidad, categoría, descripción)
    "amb.ja.viento": (viento, 1, True, True, CAMA, 2, "ambience", "Barri de Jaén: steady wind between houses (34 s loop)"),
    "amb.ja.racha": (racha, 4, False, True, ("lufs", -27.0, -3.0), 2, "ambience", "Barri de Jaén: one gust, peaks about 3 s in"),
    "amb.ja.lona": (lona, 6, False, False, ("lufs", -24.0, -3.0), 1, "ambience", "Barri de Jaén: tarpaulin flapping, no crack"),
    "amb.ja.persiana": (persiana, 4, False, False, ("lufs", -27.0, -3.0), 1, "ambience", "Barri de Jaén: loose window blind knocking"),
    "amb.ja.cierre": (cierre, 3, False, False, ("lufs", -26.0, -3.0), 1, "ambience", "Barri de Jaén: shop roller shutter trembling"),
    "amb.ja.chapa": (chapa, 4, False, False, ("lufs", -25.0, -3.0), 1, "ambience", "Barri de Jaén: container wall buckling"),
    "amb.ja.pino": (pino, 4, False, False, ("lufs", -26.0, -3.0), 1, "ambience", "Barri de Jaén: fallen pine creaking"),
    "amb.ja.columpio": (columpio, 3, False, False, ("lufs", -28.0, -3.0), 1, "ambience", "Barri de Jaén: swing hook squeaking, 2.6 s period"),
    "amb.ja.hojas": (hojas, 4, False, False, ("lufs", -27.0, -3.0), 1, "ambience", "Barri de Jaén: leaves dragged along the pavement"),
    "amb.ja.cable": (cable, 1, True, False, ("int", -30.0, -3.0), 1, "ambience", "Barri de Jaén: overhead cable humming in the wind (20 s loop)"),
    "amb.ja.goteo": (goteo, 2, True, False, ("lufs", -27.0, -3.0), 1, "ambience", "Barri de Jaén: gutter dripping into a puddle (loops)"),
    "amb.ja.canalon": (canalon, 1, True, False, ("int", -29.0, -3.0), 1, "ambience", "Barri de Jaén: trickle inside a downpipe (12 s loop)"),
    "amb.ja.radio": (radio, 1, True, False, ("int", -27.0, -3.0), 1, "ambience", "Barri de Jaén: bar radio, speech cadence without words (38 s loop)"),
    "amb.ja.tortola": (tortola, 3, False, False, ("lufs", -26.0, -3.0), 1, "ambience", "Barri de Jaén: collared dove"),
    "amb.ja.coche": (coche, 2, False, False, ("lufs", -25.0, -3.0), 1, "ambience", "Barri de Jaén: car on the wet road up the hill"),
    "foot.caucho.walk": (_v(pisa_caucho, False), 6, False, False, ("short", -25.0, -1.0), 2, "footsteps", "Footstep on poured rubber (walk)"),
    "foot.caucho.sprint": (_v(pisa_caucho, True), 6, False, False, ("short", -22.0, -1.0), 2, "footsteps", "Footstep on poured rubber (sprint)"),
    "foot.picon.walk": (_v(pisa_picon, False), 6, False, False, ("short", -25.0, -1.0), 2, "footsteps", "Footstep on volcanic gravel (walk)"),
    "foot.picon.sprint": (_v(pisa_picon, True), 6, False, False, ("short", -22.0, -1.0), 2, "footsteps", "Footstep on volcanic gravel (sprint)"),
    "foot.mojado": (pisa_mojado, 5, False, False, ("short", -29.0, -1.0), 2, "footsteps", "Wet sole, layered over any footstep"),
    "impact.caucho": (bala_caucho, 4, False, False, ("short", -19.0, -1.0), 3, "impacts", "Bullet into poured rubber"),
    "impact.picon": (bala_picon, 4, False, False, ("short", -16.0, -1.0), 3, "impacts", "Bullet into volcanic gravel"),
    "impact.chapa": (bala_chapa, 5, False, False, ("short", -16.0, -1.0), 3, "impacts", "Bullet into large hollow sheet metal"),
}


def hay_fuentes():
    return rec.has_bsb("0625", "0907", "0147", "0576", "1773", "1777", "1305", "1318", "1319", "0514", "0510", "1117", "0085", "3216") and rec.available(KI, "footstep_carpet_000.ogg", "impactPlank_medium_000.ogg", "impactPlate_heavy_000.ogg") and rec.available(RD, "bfh1_metal_hit_01.ogg")


def _hace(tarea):
    """Un archivo: síntesis, sonoridad como en build.py y oggenc."""
    import subprocess
    import tempfile

    import soundfile as sf
    from scipy.signal import resample, resample_poly

    from build import normalize
    from lib.dsp import fade, finish, rng_for

    destino, nombre, v = tarea
    fn, variantes, bucle, estereo, norma, q, cat, _ = LISTA[nombre]
    x = np.asarray(fn(rng_for(nombre, v), v), dtype=np.float64)
    if not estereo and x.ndim == 2:
        x = x.mean(0)
    x = x - np.mean(x, axis=-1, keepdims=True) if bucle else finish(x, fout=0.015)
    x = normalize(x, norma, bucle)
    if not bucle and np.max(np.abs(x[..., :2])) > 1e-3:
        x = fade(x, 0.0004, 0.0)
    base = nombre.replace(".", "_") + (f"_{v + 1}" if variantes > 1 else "")
    os.makedirs(os.path.join(destino, cat), exist_ok=True)
    ogg = os.path.join(destino, cat, base + ".ogg")
    hz = SR
    if cat == "ambience":  # nada de esto pasa de 7 kHz y el juego lo lee a 24 kHz (SoundDefs, `sr`): a 24 kHz pesa la mitad
        hz = SR // 2
        x = resample(x[..., :x.shape[-1] // 2 * 2], x.shape[-1] // 2, axis=-1) if bucle else resample_poly(x, 1, 2, axis=-1)  # el bucle, sin perder la costura
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        sf.write(wav, np.clip(x.T, -1, 1), hz, subtype="PCM_24")
        subprocess.run(["oggenc", "-Q", "-q", str(q), "-o", ogg + "~", wav], check=True)
        os.replace(ogg + "~", ogg)


def main(destino, solo=(), rehace=True):
    import json
    import re
    from concurrent.futures import ProcessPoolExecutor

    import soundfile as sf
    from scipy.signal import resample, resample_poly

    from lib import analysis as A

    raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    peso = lambda fichas: sum(os.path.getsize(p) for n in LISTA for f in fichas.get(n, {}).get("files", ()) for p in [os.path.join(destino, f)] if os.path.exists(p))  # noqa: E731
    js = os.path.join(raiz, "src", "audio", "soundManifest.js")
    corta = lambda s: (s.index("SOUND_FILES = ") + len("SOUND_FILES = "), s.index(";\nexport const SOUND_ALIASES"))  # noqa: E731
    lee_js = lambda s: json.loads(s[slice(*corta(s))])  # noqa: E731
    mapa = os.path.join(destino, "manifest.json")
    base = mapa if os.path.exists(mapa) else os.path.join(raiz, "public", "assets", "audio", "manifest.json")
    antes = peso(lee_js(open(js).read())), peso(json.load(open(base))["sounds"]) if base == mapa else 0
    if rehace:
        assert hay_fuentes(), "faltan grabaciones CC0: tools/audio/fetch_sources.py"
        with ProcessPoolExecutor(4) as ex:
            list(ex.map(_hace, [(destino, n, v) for n, e in LISTA.items() if not solo or n in solo for v in range(e[1])]))
    nuevos, total = {}, 0
    for nombre, (_, variantes, bucle, _, norma, _, cat, desc) in LISTA.items():
        e = nuevos[nombre] = dict(files=[], dur=[], cat=cat, loop=bucle, ch=1, desc=desc, aliases=[])
        for v in range(variantes):
            f = f"{cat}/{nombre.replace('.', '_')}{f'_{v + 1}' if variantes > 1 else ''}.ogg"
            y, hz = sf.read(os.path.join(destino, f), always_2d=True)
            y = y.T if hz == SR else resample(y.T, y.shape[0] * 2, axis=-1) if bucle else resample_poly(y.T, SR // hz, 1, axis=-1)
            e["files"].append(f), e["dur"].append(round(y.shape[-1] / SR, 3))
            e["ch"], k = len(y), os.path.getsize(os.path.join(destino, f))
            total += k
            if solo and nombre not in solo:
                continue
            y = y[0] if len(y) == 1 else y
            s = A.integrated(y) if norma[0] == "int" else A.short_max(y, 0.05) if norma[0] == "short" else A.momentary_max(y)
            salto = f"  salto {A.loop_seam(y)['jump_ratio']:4.2f} ({A.loop_seam(y)['rms_ratio_db']:+.1f} dB)" if bucle else ""
            print(f"{f:36s} {y.shape[-1] / SR:6.2f} s  {'mono   ' if e['ch'] == 1 else 'estéreo'} {s:6.1f} LUFS ({norma[0]})  pico real {20 * np.log10(A.true_peak(y)):5.1f} dB  {k / 1024:6.1f} kB{salto}")
    print(f"{total / 1024:.0f} kB en {sum(len(e['files']) for e in nuevos.values())} archivos")
    doc = json.load(open(base))
    doc["sounds"] = dict(sorted({**doc["sounds"], **nuevos}.items()))
    doc["totalBytes"] += total - antes[1]
    s = open(js).read()
    a, b = corta(s)
    todos = lee_js(s)
    todos.update({k: {c: e[c] for c in ("files", "dur", "cat", "loop", "ch")} for k, e in nuevos.items()})
    s = s[:a] + json.dumps(dict(sorted(todos.items())), separators=(",", ":")) + s[b:]
    s = re.sub(r"AUDIO_TOTAL_BYTES = (\d+)", lambda m: f"AUDIO_TOTAL_BYTES = {int(m[1]) + total - antes[0]}", s)
    for ruta, txt in ((mapa, json.dumps(doc, indent=1)), (js, s)):
        if os.path.exists(ruta) and open(ruta).read() == txt:  # al apuntar en otra carpeta, el del programa no cambia
            continue
        with open(ruta + "~", "w") as fh:
            fh.write(txt)
        os.replace(ruta + "~", ruta)


if __name__ == "__main__":
    _a = [x for x in sys.argv[1:] if x != "--fichas"]
    main(os.path.abspath(_a[0]), _a[1:], rehace="--fichas" not in sys.argv)
elif hay_fuentes():
    for _n, (_f, _k, _b, _s, _l, _q, _c, _d) in LISTA.items():
        sound(_n, variants=_k, cat=_c, loop=_b, stereo=_s, norm=_l, q=_q, desc=_d)(_f)
