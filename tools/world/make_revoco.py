#!/usr/bin/env python3
"""Revoco viejo para fachadas: enlucido sano con los desconchones reunidos en pocas zonas.

    python3 -I tools/world/make_revoco.py          (después: python3 -I tools/world/process_textures.py --only plaster_old)

La foto de origen (damaged_plaster) está rota de lado a lado y repetida cada 1,85 m llenaba la fachada de manchas iguales. Aquí
solo asoma donde manda una máscara periódica; el resto es white_stucco con aguas y suciedad suaves. Las dos son de Poly Haven (CC0).
Salida: _cache/tex4k/mezcla_revoco_viejo/ (color, normal y ARM a 4096 px = 3,7 m).
"""
import os
import site
import sys

sys.path.append(site.getusersitepackages())
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from process_textures import srgb_to_lin, lin_to_srgb  # noqa: E402

C = os.path.join(HERE, '_cache', 'tex4k')
N = 4096
rng = np.random.default_rng(41)
LUM = np.array([0.2126, 0.7152, 0.0722])


def load(name, key):
    """Textura de 1,85 m repetida 2 × 2."""
    im = Image.open(os.path.join(C, name, f'{name}_{key}_4k.jpg')).convert('RGB').resize((N // 2, N // 2), Image.LANCZOS)
    return np.tile(np.asarray(im, dtype=np.float32) / 255, (2, 2, 1))


def noise(lo, hi, ax=1.0):
    """Ruido periódico de media 0 y desviación 1 con entre lo y hi ciclos por pieza; ax > 1 lo estira en vertical."""
    n = 1024
    f = np.fft.fftfreq(n) * n
    k = np.hypot(f[None, :], f[:, None] * ax)
    amp = np.where((k >= lo) & (k <= hi), 1 / np.maximum(k, 1) ** 1.1, 0)
    a = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * amp).real
    a = (a - a.mean()) / a.std()
    big = Image.fromarray(np.pad(a, 8, mode='wrap').astype(np.float32)).resize((N + 64, N + 64), Image.BICUBIC)
    return np.asarray(big)[32:-32, 32:-32]


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


dmg, sano = srgb_to_lin(load('damaged_plaster', 'diff')), srgb_to_lin(load('white_stucco', 'diff'))
rojo = (dmg[..., 0] - dmg[..., 2]) / (dmg[..., 0] + dmg[..., 2] + 1e-4)
ladrillo = np.asarray(Image.fromarray((ss(0.42, 0.66, rojo) * 255).astype(np.uint8)).resize((N // 4, N // 4), Image.BOX).resize((N, N), Image.BICUBIC), dtype=np.float32) / 255

# dónde se rompe: varios rodales por pieza, con el borde pegado al del ladrillo que asoma
zona = noise(1, 5) + 0.30 * noise(8, 40) + 0.16 * noise(50, 260)
corte = np.quantile(zona, 0.945)
w = ss(-0.05, 0.06, zona - corte + 0.60 * (ladrillo - 0.45) * ss(-0.5, -0.1, zona - corte))[..., None]
cerca = ss(-0.9, 0.0, zona - corte)[..., None]            # halo de revoco cansado alrededor

# enlucido de la foto rota sin sus tonos turquesa y naranja: el color lo pone la pintura de cada fachada
gris = (dmg @ LUM)[..., None]
viejo = gris / gris[ladrillo < 0.3].mean() * 0.29 * np.array([1.06, 1.0, 0.90])
roto = viejo * (1 - ladrillo[..., None]) + dmg * 1.15 * ladrillo[..., None]
s = sano / (sano @ LUM).mean() * 0.50
aguas = 1 + 0.050 * noise(1, 7) + 0.030 * noise(8, 40) + 0.035 * noise(6, 90, 9)
s = s * np.clip(aguas, 0.72, 1.2)[..., None] * (1 - 0.13 * cerca) * (1 - 0.10 * cerca * (1 - gris / gris.max()))
col = s * (1 - w) + roto * w
borde = w * (1 - w) * 4                                    # canto del enlucido, algo más oscuro
col = col * (1 - 0.16 * borde)

nd, ns = load('damaged_plaster', 'nor_gl') * 2 - 1, load('white_stucco', 'nor_gl') * 2 - 1
gy, gx = np.gradient(np.asarray(Image.fromarray(w[..., 0].astype(np.float32)).resize((N, N))))
esc = np.dstack([gx, -gy, np.zeros_like(gx)]) * 5           # escalón: el enlucido sobresale de la zona rota
nor = ns * (1 - w) + nd * w + esc
nor[..., 2] = np.maximum(nor[..., 2], 0.25)
nor /= np.linalg.norm(nor, axis=2, keepdims=True)
arm = load('white_stucco', 'arm') * (1 - w) + load('damaged_plaster', 'arm') * w
arm[..., 0] *= 1 - 0.25 * borde[..., 0]
arm[..., 2] = 0

d = os.path.join(C, 'mezcla_revoco_viejo')
os.makedirs(d, exist_ok=True)
for key, a in (('diff', lin_to_srgb(col)), ('nor_gl', nor * 0.5 + 0.5), ('arm', arm)):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
        os.path.join(d, f'mezcla_revoco_viejo_{key}_4k.jpg'), quality=96, subsampling=0)
print('zona rota %.0f %%, luminancia media %.2f' % (w.mean() * 100, (col @ LUM).mean()))
