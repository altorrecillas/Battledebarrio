"""¿Se puede confundir un petardo de la verbena con un disparo? Lo compara tal como llegan al jugador.

  tools/audio/.venv/bin/python tools/audio/petardos.py [carpeta de sonidos]

Monta la cadena del juego (nivel según la distancia, filtro del aire y de las paredes; Voice.js y EventRouter.js) para los disparos lejanos de
cada arma entre 40 y 250 m, con y sin casa de por medio, y para petardos y cohetes a las distancias de Ambience.js. De cada uno saca:
  ataque   ms que tarda en subir del 10 al 90 % de su primer golpe (un disparo chasquea; un petardo que ha rebotado, no)
  agudos   parte de la energía por encima de 700 Hz
  nivel    dB del golpe más fuerte en 50 ms
Sale mal (código 1) si algún petardo ataca tan deprisa como el disparo más lento, si lleva tantos agudos o si suena más fuerte que la mitad
de los disparos que importan (a menos de 150 m).
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib.dsp import SR, hp, lp  # noqa: E402

RAIZ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "public", "assets", "audio")
FICHAS = json.load(open(os.path.join(RAIZ, "manifest.json")))["sounds"]
FAR_GAIN = {"toro_ar": 1.82, "chispa_smg": 1.83, "bravo_pistol": 1.73, "trueno_sg": 1.8, "halcon_sr": 1.8}
AMBIENTE = 0.7  # volumen de serie del ambiente (config.js); el de los efectos es 1


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def aire(x, k, d):
    return lp(x, min(20000, 22000 / (1 + k * d / 60)), 2)


def lee(f):
    x, sr = sf.read(os.path.join(RAIZ, f), always_2d=True)
    assert sr == SR
    return x.mean(axis=1)


def rasgos(x):
    x = x[max(0, int(np.argmax(np.abs(x))) - int(0.25 * SR)):][:int(0.6 * SR)]  # el golpe, sin el silbido del cohete
    x = np.pad(x, (int(0.02 * SR), 0))
    w = int(0.008 * SR)  # más corta, sigue la propia onda grave y no el golpe
    e = np.sqrt(np.convolve(x * x, np.ones(w) / w, "same"))
    p = int(np.argmax(e > 0.9 * e.max()))
    q = p - int(np.argmax(e[:p + 1][::-1] < 0.1 * e.max()))
    X = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    w50 = int(0.05 * SR)
    return dict(ataque=1000 * (p - q) / SR, agudos=100 * X[f > 700].sum() / X.sum(), nivel=10 * np.log10(np.max(np.convolve(hp(x, 60, 1) ** 2, np.ones(w50) / w50, "same")) + 1e-12))


def main():
    disp, pet = [], []
    for arma, g in FAR_GAIN.items():
        for f in FICHAS[f"{arma}.far"]["files"]:
            x = lee(f)
            for d in (40, 60, 90, 120, 150, 200, 250):
                for tapado in (0, 1):
                    v = suave(12, 60, d) * 0.13 * (60 / max(d, 60)) ** 0.85 * g
                    y = aire(x, 0.35, d) * v
                    if tapado:
                        y = lp(y, 800, 2)
                    disp.append((f"{arma} a {d} m{', tras una casa' if tapado else ''}", d, tapado, rasgos(y)))
    # Ambience.js: dist, vol; SoundDefs.js: ref, roll, air
    for nombre, dist, vol, ref, roll, k in (("amb.mp.petardo", (170, 260, 380), 0.4, 45, 0.8, 1.0), ("amb.mp.cohete", (170, 260, 380), 0.4, 45, 0.8, 0.6)):
        for f in FICHAS[nombre]["files"]:
            x = lee(f)
            for d in dist:
                y = aire(x, k, d) * vol * AMBIENTE * ref / (ref + roll * (d - ref))
                pet.append((f"{nombre} a {d} m ({os.path.basename(f)})", d, 0, rasgos(y)))
    cerca = [r for r in disp if r[1] <= 150]
    for que, l in (("disparos", disp), ("petardos y cohetes", pet)):
        print(f"{que} ({len(l)}):", "  ".join(f"{k} {min(r[3][k] for r in l):.1f} … {np.median([r[3][k] for r in l]):.1f} … {max(r[3][k] for r in l):.1f}" for k in ("ataque", "agudos", "nivel")))
    peor = {
        "ataque (ms)": (max(r[3]["ataque"] for r in disp), min(r[3]["ataque"] for r in pet), 1),
        "agudos sin casa (%)": (min(r[3]["agudos"] for r in disp if not r[2]), max(r[3]["agudos"] for r in pet), -1),
        "nivel hasta 150 m (dB)": (np.median([r[3]["nivel"] for r in cerca]), max(r[3]["nivel"] for r in pet), -1),
    }
    mal = 0
    for k, (a, b, s) in peor.items():
        ok = (b - a) * s > 0
        mal += not ok
        print(f"  {k:24s} disparos {a:7.1f}   petardos {b:7.1f}   {'aparte' if ok else 'SE PISAN'}")
    # ¿alguno se parece más a un disparo que a los suyos? El vecino más cercano en los tres rasgos, cada uno medido en su dispersión
    V = np.array([[np.log(max(r[3]["ataque"], 0.05)), np.log(r[3]["agudos"] + 0.05), r[3]["nivel"] / 8] for r in disp + pet])
    V = (V - V.mean(0)) / V.std(0)
    n = len(disp)
    D = np.linalg.norm(V[:, None] - V[None], axis=2) + 1e9 * np.eye(len(V))
    malos = [i for i in range(len(V)) if (np.argmin(D[i]) < n) != (i < n)]
    print(f"  confundidos por el vecino más cercano: {len(malos)} de {len(V)}", [(disp + pet)[i][0] for i in malos][:4])
    return 1 if mal or malos else 0


if __name__ == "__main__":
    sys.exit(main())
