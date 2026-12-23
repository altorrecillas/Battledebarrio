# Tira de figuras de alambre para revisar una redirección sin abrir el juego (PIL).
import numpy as np
from PIL import Image, ImageDraw
from mate import qrot, qinv, qeje

PAL = {'l': (70, 140, 255), 'r': (255, 120, 60), 'c': (230, 230, 230)}
SEG = [('pelvis', 'spine_01', 'c'), ('spine_01', 'spine_02', 'c'), ('spine_02', 'spine_03', 'c'), ('spine_03', 'neck_01', 'c'), ('neck_01', 'Head', 'c')]
for s in 'lr':
    SEG += [('spine_03', f'clavicle_{s}', s), (f'clavicle_{s}', f'upperarm_{s}', s), (f'upperarm_{s}', f'lowerarm_{s}', s), (f'lowerarm_{s}', f'hand_{s}', s),
            ('pelvis', f'thigh_{s}', s), (f'thigh_{s}', f'calf_{s}', s), (f'calf_{s}', f'foot_{s}', s), (f'foot_{s}', f'ball_{s}', s)]


def tira(G, P, rig, cuadros, salida, C=None, vistas=('lado', 'frente'), sigue=True, alto=260, titulo=''):
    W = 190
    im = Image.new('RGB', (W * len(cuadros), alto * len(vistas)), (34, 36, 40))
    d = ImageDraw.Draw(im)
    e = alto / 2.15
    for r, vista in enumerate(vistas):
        for c, t in enumerate(cuadros):
            o = P['pelvis'][t] * np.array([1, 0, 1]) if sigue else P['pelvis'][cuadros[0]] * np.array([1, 0, 1])

            def pt(v):
                v = v - o
                x = {'lado': v[2], 'frente': v[0], 'arriba': v[0]}[vista]
                y = v[1] if vista != 'arriba' else v[2] + 1
                return (c * W + W / 2 + x * e, (r + 1) * alto - 18 - y * e)
            d.line([(c * W, (r + 1) * alto - 18), ((c + 1) * W - 2, (r + 1) * alto - 18)], fill=(80, 80, 80))
            for a, b, k in SEG:
                d.line([pt(P[a][t]), pt(P[b][t])], fill=PAL[k], width=3)
            hd = P['Head'][t] + qrot(G['Head'][t], qrot(qinv(rig.G['Head']), np.array([0, 0.11, 0.02])))
            x, y = pt(hd); d.ellipse([x - 13, y - 15, x + 13, y + 15], outline=(230, 230, 230), width=2)
            nz = hd + qrot(G['Head'][t], qrot(qinv(rig.G['Head']), np.array([0, 0, 0.14])))
            d.line([pt(hd), pt(nz)], fill=(255, 255, 0), width=2)
            if C is not None:
                for i, s in enumerate('lr'):
                    if C[t, 2 * i] or C[t, 2 * i + 1]:
                        x, y = pt(P[f'ball_{s}'][t]); d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(0, 220, 90))
            d.text((c * W + 4, r * alto + 4), f'{titulo if c == 0 else ""} {t}', fill=(200, 200, 200))
    im.save(salida, quality=90)
