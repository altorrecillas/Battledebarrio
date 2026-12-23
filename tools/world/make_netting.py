"""Malla de andamio (red de sombreo de HDPE tejida en punto de rachel) para el andamio de la avenida.

  _gen/netting_albedo.png  512 x 512 RGBA, 0,25 m x 0,25 m (matlib 'netting', tile 0.25)
      RGB: luminancia de la cinta (gris claro; el tono verde va en COLOR_0 del generador)
      A:   cobertura (1 cinta, 0 hueco). Con mipmaps, a distancia queda la media (~0,7 = malla del 70 %)

Patrón: cadenetas verticales cada 5 mm (punto con su abultamiento cada 7 mm) unidas por dos cintas en zigzag
de fase opuesta que dejan huecos en rombo, con irregularidad por cinta y algún enganchón. Todo propio.

Run: python3 -P tools/world/make_textures.py netting
"""
import math
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, '_gen')


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def build(S=512, seed=11):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float64) + 0.5
    P = 10.0          # separación de cadenetas (px): 512 px = 0,25 m -> 4,9 mm
    PV = 14.0         # paso del punto (px)
    nch = int(S / P)
    nrow = int(S / PV)
    # irregularidad: cada cadeneta se desvía un poco y cada fila de punto tiene su propio paso
    jit = rng.normal(0.0, 0.35, nch + 1)
    ci = np.floor(xx / P).astype(int) % nch
    lx = xx - (ci * P + P * 0.5 + jit[ci])                   # distancia a la cadeneta (px)
    ry = np.floor(yy / PV).astype(int) % nrow
    fy = (yy / PV) - np.floor(yy / PV)
    # cadeneta: ancho 2,4 px con el bulto del punto (más ancha en el centro de cada punto)
    wch = 1.1 + 0.5 * np.sin(fy * math.pi) ** 2
    chain = sstep(wch + 0.6, wch - 0.3, np.abs(lx))
    # cintas en zigzag entre cadenetas: x(y) = triángulo con período PV, amplitud P; dos fases opuestas
    u = (xx - P * 0.5) % P                                    # posición dentro de la celda entre dos cadenetas
    tri = np.abs(((yy / PV) % 1.0) * 2.0 - 1.0)               # 0..1..0
    slope = math.hypot(1.0, 2.0 * P / PV)
    tw = 0.64 + rng.normal(0.0, 0.07, (nrow + 1, nch + 1))[ry, ci]   # media anchura de cada cinta (px)
    dA = np.abs(u - tri * P) / slope
    dB = np.abs(u - (1.0 - tri) * P) / slope
    tapeA = sstep(tw + 0.6, tw - 0.3, dA)
    tapeB = sstep(tw + 0.6, tw - 0.3, dB)
    cov = np.maximum(chain, np.maximum(tapeA, tapeB))
    # enganchones: unas pocas cintas rotas (hueco más grande)
    for _ in range(5):
        cx, cy = rng.uniform(0, S, 2)
        r = rng.uniform(3.0, 6.0)
        dx = np.minimum(np.abs(xx - cx), S - np.abs(xx - cx))
        dy = np.minimum(np.abs(yy - cy), S - np.abs(yy - cy))
        cov *= 1.0 - sstep(r, r - 1.5, np.hypot(dx, dy * 0.7)) * (1.0 - chain)
    # luminancia: cinta de polietileno (algo más clara en los cruces, que van doblados) con su variación
    lum = 0.82 + 0.06 * rng.normal(0.0, 1.0, (nrow + 1, nch + 1))[ry, ci]
    lum = lum + 0.1 * np.minimum(chain, np.maximum(tapeA, tapeB)) + 0.05 * chain * np.sin(fy * math.pi)
    lum = lum * (1.0 + rng.normal(0.0, 0.025, (S, S)))
    lum = np.clip(lum, 0.0, 1.0)
    # en los huecos (alfa 0) la luminancia media, para que los mipmaps no se oscurezcan por el borde
    lum = np.where(cov > 0.02, lum, 0.84)
    rgb = (np.clip(lum, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    a = (np.clip(cov, 0, 1) * 255 + 0.5).astype(np.uint8)
    img = np.dstack([rgb, rgb, rgb, a])
    os.makedirs(GEN, exist_ok=True)
    Image.fromarray(img, 'RGBA').save(os.path.join(GEN, 'netting_albedo.png'))
    print(f'netting: cobertura media {cov.mean():.3f}')


if __name__ == '__main__':
    build()
