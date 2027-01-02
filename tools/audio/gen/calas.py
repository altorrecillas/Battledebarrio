"""Ambiente de las Calas de Miami Platja: todo sintetizado, sin grabaciones.

  amb.cl.orilla     el siseo que no para en la línea de agua (emisores a lo largo de la playa)
  amb.cl.ola        una ola pequeña: llega, rompe, sube por la arena y se retira (la lanza el juego cuando rompe la que se ve)
  amb.cl.gaviota    gaviotas lejanas
  amb.cl.chicharra  una chicharra en un pino: ráfagas cortas, unas cinco por segundo
  amb.cl.obra       la obra parada: lona que aletea, un tubo de andamio que toca con otro

Solo usa numpy (filtros por FFT), así que también funciona sin el resto de la fábrica de sonidos:
  python3 tools/audio/gen/calas.py <carpeta assets/audio>     escribe los .ogg (oggenc) y pone al día manifest.json y src/audio/soundManifest.js
"""
from __future__ import annotations

import numpy as np

SR = 48000


def ns(s):
    return int(round(s * SR))


def _u(x):
    return x / (np.max(np.abs(x)) + 1e-12)


def _banda(f, a, b, o=2):
    """Paso de banda suave, en amplitud: a…b Hz, caídas de orden o."""
    f = np.maximum(f, 1e-3)
    return 1 / np.sqrt((1 + (a / f) ** (2 * o)) * (1 + (f / b) ** (2 * o)))


def filtra(x, a, b, o=2):
    n = len(x)
    return np.fft.irfft(np.fft.rfft(x) * _banda(np.fft.rfftfreq(n, 1 / SR), a, b, o), n)


def ruido(n, rng, a, b, caida=0.0, o=2):
    """Ruido de banda que empalma consigo mismo. caida: dB por octava desde 1 kHz."""
    f = np.fft.rfftfreq(n, 1 / SR)
    e = _banda(f, a, b, o) * 10 ** (caida * np.log2(np.maximum(f, 20) / 1000) / 20)
    return _u(np.fft.irfft(e * np.exp(2j * np.pi * rng.random(len(f))), n))


def lenta(n, rng, hz, lo=0.0, hi=1.0):
    """Variación lenta y cíclica entre lo y hi."""
    f = np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.irfft(np.exp(-(f / hz) ** 2) * (f > 0) * np.exp(2j * np.pi * rng.random(len(f))), n)
    x = (x - x.min()) / (np.ptp(x) + 1e-12)
    return lo + (hi - lo) * x


def granos(n, rng, por_s, f0, f1, d0=0.004, d1=0.016):
    """Burbujas y arenilla: ráfagas brevísimas de tono amortiguado. por_s puede ser una curva."""
    y = np.zeros(n + ns(0.1))
    lam = np.broadcast_to(por_s, n) / SR
    for i in np.nonzero(rng.random(n) < lam)[0]:
        m = ns(rng.uniform(d0, d1))
        t = np.arange(m) / SR
        f = np.exp(rng.uniform(np.log(f0), np.log(f1)))
        y[i:i + m] += np.sin(2 * np.pi * f * t * (1 + 2.5 * t)) * np.exp(-t * 4.6 / (m / SR)) * rng.uniform(0.15, 1) ** 2
    return y[:n]


def curva(n, puntos, dur):
    t, v = zip(*puntos)
    return np.interp(np.arange(n) / SR, np.array(t) * dur, v)


def orilla(rng, v):
    n = ns(40.0)
    y = 0.5 * ruido(n, rng, 240, 1500, -3) * lenta(n, rng, 0.35, 0.45, 1)
    y += 0.34 * ruido(n, rng, 1500, 5200, -4) * lenta(n, rng, 0.5, 0.2, 1)
    y += 0.10 * ruido(n, rng, 4500, 9000, -3) * lenta(n, rng, 0.7, 0.05, 1)
    b = granos(n, rng, 26 * lenta(n, rng, 0.5, 0.2, 1), 500, 2600)
    return y + 0.16 * filtra(b, 300, 4000, 1)


def ola(rng, v):
    """La rompiente cae en 0,5 s: es donde el juego espera la cresta."""
    fuerza = [1.0, 0.8, 0.9, 0.65, 1.1, 0.75][v % 6]
    d = 5.6
    n = ns(d)
    t = np.arange(n) / SR
    r = rng.uniform(0.9, 1.1)
    empuje = np.clip(t / 0.5, 0, 1) ** 2 * np.exp(-np.clip(t - 0.5, 0, None) * 2.6)
    rompe = np.clip((t - 0.34) / 0.15, 0, 1) ** 1.4 * np.exp(-np.clip(t - 0.52, 0, None) * 3.4 / r)
    sube = np.clip((t - 0.45) / 0.5, 0, 1) * np.exp(-np.clip(t - 1.0, 0, None) * 1.5 / r)
    baja = np.clip((t - 1.5) / 0.9, 0, 1) * np.exp(-np.clip(t - 2.5, 0, None) * 1.05) * np.clip((d - t) / 1.2, 0, 1)
    y = 0.75 * ruido(n, rng, 70, 330, -3) * empuje * fuerza
    y += 0.95 * ruido(n, rng, 260, 1900, -4) * rompe * fuerza * (1 + 0.35 * ruido(n, rng, 8, 30))
    y += 0.40 * ruido(n, rng, 1500, 6500, -4) * (0.9 * rompe + 0.75 * sube)
    y += 0.21 * ruido(n, rng, 3500, 10500, -3) * (0.5 * sube + 0.9 * baja)
    y += 0.14 * ruido(n, rng, 500, 2400, -4) * baja * (1 + 0.5 * ruido(n, rng, 2, 9))
    b = granos(n, rng, 260 * rompe + 130 * sube + 70 * baja, 700, 5200)
    return y + 0.13 * filtra(b, 500, 8000, 1)


def _lejos(x, rng, aire=3400, cola=1.3, mojado=0.32):
    """A cien metros y al aire libre: menos agudos y un rastro difuso de lo que devuelven las paredes de la cala."""
    m = ns(cola)
    t = np.arange(m) / SR
    ir = rng.standard_normal(m) * np.exp(-t * 5.2) * np.clip(t / 0.09, 0, 1)
    ir /= np.sqrt(np.sum(ir ** 2))
    k = len(x) + m
    h = np.fft.irfft(np.fft.rfft(x, k) * np.fft.rfft(filtra(ir, 300, 2200, 1), k), k)
    y = np.concatenate([x, np.zeros(m)])
    return filtra(y * (1 - mojado) + h * mojado, 250, aire, 2)


def _grito(rng, d, f0, pico, f1):
    """Un grito de gaviota: sube deprisa, aguanta rasgado y cae."""
    n = ns(d)
    u = np.arange(n) / n
    f = np.interp(u, [0, 0.14, 0.45, 1], [f0, pico, pico * 0.93, f1]) * (1 + 0.012 * np.interp(u, np.linspace(0, 1, 14), rng.standard_normal(14)))
    fase = 2 * np.pi * np.cumsum(f) / SR
    y = np.zeros(n)
    for k in range(1, 9):
        fk = f * k
        formante = np.exp(-((fk - 2350) / 900) ** 2) + 0.55 * np.exp(-((fk - 1150) / 420) ** 2) + 0.3 * np.exp(-((fk - 3900) / 800) ** 2)
        y += np.sin(k * fase + rng.uniform(0, 6.28)) * formante
    y *= 1 + 0.35 * np.sin(2 * np.pi * np.cumsum(np.full(n, rng.uniform(68, 88))) / SR)  # garganta rota
    y += 0.25 * ruido(n, rng, 1700, 3400) * np.max(np.abs(y))
    return y * np.clip(u / 0.06, 0, 1) * np.clip((1 - u) / 0.28, 0, 1) ** 1.3


def gaviota(rng, v):
    y = np.zeros(ns(4.6))
    t = 0.05
    tono = rng.uniform(0.9, 1.08)
    if v % 5 in (0, 3):  # risa: tirada de gritos cada vez más cortos
        k, d, paso = int(rng.integers(5, 8)), 0.34, 0.40
        for i in range(k):
            g = _grito(rng, d * rng.uniform(0.9, 1.1), 620 * tono, (1060 - 24 * i) * tono, 690 * tono) * (0.7 + 0.3 * np.sin(np.pi * (i + 0.6) / k))
            a = ns(t)
            y[a:a + len(g)] += g
            t += paso
            d, paso = d * 0.93, paso * 0.95
    else:  # uno, dos o tres gritos largos
        for i in range([0, 2, 1, 0, 3][v % 5]):
            g = _grito(rng, rng.uniform(0.55, 0.85), 560 * tono, rng.uniform(880, 1010) * tono, 600 * tono) * rng.uniform(0.7, 1)
            a = ns(t)
            y[a:a + len(g)] += g
            t += rng.uniform(0.95, 1.3)
    y = _lejos(_u(y[:ns(t + 0.6)]), rng)
    return y * np.clip((len(y) - np.arange(len(y))) / ns(0.3), 0, 1)


def chicharra(rng, v):
    n = ns(16.0)
    y = np.zeros(n)
    paso = 16.0 / 78  # unas cinco ráfagas por segundo, cerrando el ciclo
    brio = lenta(n, rng, 0.25, 0.55, 1)
    for i in range(78):
        d = rng.uniform(0.085, 0.11)
        m = ns(d)
        u = np.arange(m) / m
        tren = np.zeros(m)  # cada ráfaga son chasquidos del timbal
        for k in range(int(d * 230)):
            a = int(k / 230 * SR + rng.uniform(0, 20))
            q = np.arange(min(m - a, ns(0.006))) / SR
            tren[a:a + len(q)] += (np.sin(2 * np.pi * 4650 * q) + 0.6 * np.sin(2 * np.pi * 5480 * q + 1) + 0.35 * np.sin(2 * np.pi * 7300 * q)) * np.exp(-q * 900)
        tren *= np.clip(u / 0.25, 0, 1) * np.clip((1 - u) / 0.2, 0, 1)
        j = (ns(i * paso + rng.uniform(0, 0.006)) + np.arange(m)) % n
        y[j] += tren * brio[j[0]] * rng.uniform(0.85, 1)
    return y + 0.05 * ruido(n, rng, 4000, 7500)


def obra(rng, v):
    y = np.zeros(ns(3.4))
    n = len(y)
    if v % 2 == 0:  # la lona del andamio coge aire y golpea
        t = 0.15
        for _ in range(int(rng.integers(3, 6))):
            m = ns(rng.uniform(0.16, 0.34))
            u = np.arange(m) / m
            g = ruido(m, rng, 130, 900, -4) * np.sin(np.pi * u) ** 1.5 + 0.5 * ruido(m, rng, 900, 3800, -4) * np.exp(-((u - 0.62) / 0.1) ** 2)
            a = ns(t)
            y[a:a + m] += g * rng.uniform(0.4, 1)
            t += rng.uniform(0.22, 0.7)
    else:  # un tubo toca a otro: modos de un tubo de acero, sin armónicos
        t0 = np.arange(n) / SR
        f = rng.uniform(310, 420)
        for g0, a0 in [(0.12, 1.0), (0.12 + rng.uniform(0.25, 0.6), 0.45), (0.12 + rng.uniform(0.9, 1.3), 0.25)]:
            q = np.clip(t0 - g0, 0, None)
            for r, a, k in [(1, 0.5, 2.2), (2.76, 1, 3.4), (5.4, 0.7, 5.5), (8.93, 0.4, 9), (13.3, 0.2, 15)]:
                y += (t0 >= g0) * a0 * a * np.sin(2 * np.pi * f * r * q + a * 9) * np.exp(-q * k) * np.clip(q / 0.0012, 0, 1)
    y = _lejos(_u(y), rng, aire=4200, cola=0.9, mojado=0.25)
    return y * np.clip((len(y) - np.arange(len(y))) / ns(0.3), 0, 1)


LISTA = {  # nombre: (función, variantes, bucle, sonoridad, calidad de oggenc, descripción)
    "amb.cl.orilla": (orilla, 1, True, ("int", -26.0, -3.0), 1, "Calas: steady wash at the waterline (40 s loop)"),
    "amb.cl.ola": (ola, 6, False, ("lufs", -23.0, -3.0), 2, "Calas: one small wave: break at 0.5 s, run-up, backwash"),
    "amb.cl.gaviota": (gaviota, 5, False, ("lufs", -25.0, -3.0), 1, "Calas: distant gulls"),
    "amb.cl.chicharra": (chicharra, 1, True, ("int", -27.0, -3.0), 2, "Calas: one cicada in a pine (16 s loop)"),
    "amb.cl.obra": (obra, 4, False, ("lufs", -26.0, -3.0), 1, "Calas: stopped building site: tarpaulin, scaffold tube"),
}


def _sonoridad(x, bucle):
    """LUFS: con la ponderación K hecha en frecuencia. Bucles, de todo el sonido; el resto, el trozo de 0,4 s más fuerte."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    s = 1j * np.maximum(f, 1e-3)
    estante = (1.585 * s ** 2 + 1.7 * 1500 * s + 1500 ** 2) / (s ** 2 + 1.414 * 1500 * s + 1500 ** 2)
    grave = s ** 2 / (s ** 2 + 2 * 38 * s + 38 ** 2)
    y = np.fft.irfft(np.fft.rfft(x) * estante * grave, n) ** 2
    if bucle:
        p = y.mean()
    else:
        c = np.concatenate([[0], np.cumsum(y)])
        m = min(ns(0.4), n)
        p = np.max(c[m:] - c[:-m]) / m
    return -0.691 + 10 * np.log10(p + 1e-20)


def main(destino):
    import json
    import os
    import re
    import subprocess
    import tempfile
    import wave
    import zlib

    raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    carpeta = os.path.join(destino, "ambience")
    os.makedirs(carpeta, exist_ok=True)
    nuevos = {}
    for nombre, (fn, variantes, bucle, (_, lufs, techo), q, desc) in LISTA.items():
        e = nuevos[nombre] = dict(files=[], dur=[], cat="ambience", loop=bucle, ch=1, desc=desc, aliases=[])
        for v in range(variantes):
            x = np.asarray(fn(np.random.default_rng(zlib.crc32(f"{nombre}:{v}".encode())), v), float)
            x -= x.mean()
            x *= 10 ** ((lufs - _sonoridad(x, bucle)) / 20)
            pico = np.max(np.abs(x))
            if pico > 10 ** (techo / 20):
                x = np.tanh(x / 10 ** (techo / 20)) * 10 ** (techo / 20)
            if not bucle:
                x[:96] *= np.linspace(0, 1, 96)
                x[-960:] *= np.linspace(1, 0, 960)
            base = nombre.replace(".", "_") + (f"_{v + 1}" if variantes > 1 else "")
            with tempfile.TemporaryDirectory() as tmp:
                wav = os.path.join(tmp, "a.wav")
                with wave.open(wav, "wb") as w:
                    w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
                    w.writeframes((np.clip(x + (np.random.default_rng(1).random(len(x)) - 0.5) / 32768, -1, 1) * 32767).astype("<i2").tobytes())
                ogg = os.path.join(carpeta, base + ".ogg")
                subprocess.run(["oggenc", "-Q", "-q", str(q), "-o", ogg + "~", wav], check=True)
                os.replace(ogg + "~", ogg)
            e["files"].append(f"ambience/{base}.ogg")
            e["dur"].append(round(len(x) / SR, 3))
            print(f"{base:24s} {len(x) / SR:6.2f} s  {_sonoridad(x, bucle):6.1f} LUFS  pico {20 * np.log10(np.max(np.abs(x))):5.1f} dB  {os.path.getsize(ogg) / 1024:6.1f} kB")
    bytes_ = sum(os.path.getsize(os.path.join(destino, f)) for e in nuevos.values() for f in e["files"])
    # manifiestos: el de los archivos, junto a ellos; el del juego, en src/
    viejo = os.path.join(raiz, "public", "assets", "audio", "manifest.json")
    if os.path.exists(viejo):
        doc = json.load(open(viejo))
        ya = doc["totalBytes"] if not any(k in doc["sounds"] for k in nuevos) else None
        doc["sounds"] = dict(sorted({**doc["sounds"], **nuevos}.items()))
        if ya is not None:
            doc["totalBytes"] = ya + bytes_
        with open(os.path.join(destino, "manifest.json~"), "w") as fh:
            json.dump(doc, fh, indent=1)
        os.replace(os.path.join(destino, "manifest.json~"), os.path.join(destino, "manifest.json"))
    js = os.path.join(raiz, "src", "audio", "soundManifest.js")
    s = open(js).read()
    a = s.index("SOUND_FILES = ") + len("SOUND_FILES = ")
    b = s.index(";\nexport const SOUND_ALIASES")
    todos = json.loads(s[a:b])
    antes = set(todos)
    todos.update({k: {c: e[c] for c in ("files", "dur", "cat", "loop", "ch")} for k, e in nuevos.items()})
    s = s[:a] + json.dumps(dict(sorted(todos.items())), separators=(",", ":")) + s[b:]
    if not antes & set(nuevos):
        s = re.sub(r"AUDIO_TOTAL_BYTES = (\d+)", lambda m: f"AUDIO_TOTAL_BYTES = {int(m[1]) + bytes_}", s)
    with open(js + "~", "w") as fh:
        fh.write(s)
    os.replace(js + "~", js)
    print(f"{bytes_ / 1024:.0f} kB en {sum(len(e['files']) for e in nuevos.values())} archivos")


if __name__ == "__main__":
    import sys

    main(sys.argv[1])
else:
    from lib.registry import sound

    for _n, (_f, _v, _b, _l, _q, _d) in LISTA.items():
        sound(_n, variants=_v, cat="ambience", loop=_b, norm=_l, q=_q, desc=_d)(_f)
