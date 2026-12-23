"""Rasgos de desgaste de calle_del_sol → lista de dicts que tools/world/blender/wearmask.py convierte en el mapa de
desgaste (<map>_wear.webp, mismo UV1 que el lightmap; lo muestrean los materiales del nivel).

Canales del mapa (RGB):  R suciedad (salpicadura al pie del muro, polvo en esquinas y bordillos, bajo los coches)
                         G chorretones (agua bajo alféizares, balcones, aires acondicionados y cornisas)
                         B en los muros: humedad (capilaridad en la base de los muros viejos, pie de las bajantes)
                           en el suelo: mojado (película de agua / charco: fuente, imbornales, goteo de aires y
                           coches, baldeo)

Cada rasgo: dict(t=tipo, ...) en coordenadas de juego (X este, Y arriba, Z sur). Tipos:
  splash  p0 U W len h=(hmin,hmax) k s     banda de suciedad al pie de una fachada (muro)
  damp    p0 U W len h=(hmin,hmax) k s     humedad de capilaridad (muro)
  foot    p0 U W len d k s                 polvo en el suelo al pie de una fachada
  drip    p p U W w L k s                  chorretón que baja desde p (muro)
  dspot   p U W w h k s                    mancha de humedad en el muro (pie de bajante)
  dirt    p=(x,z) y r=(rx,rz) yaw k s      suciedad en el suelo (elipse)
  wet     p=(x,z) y r=(rx,rz) yaw k s      mojado en el suelo (k > 0,55: charco con agua)
  ring    p=(x,z) y r0 r1 k s              anillo mojado alrededor de la fuente
  band    a=(x,z) b=(x,z) y w ch k s       banda a lo largo de un bordillo / canal (ch 'R' o 'A')
Los creadores (decal_place.py, building.drainpipe) añaden algunos a B.wear; collect() añade el resto.
"""
import math

from . import layout as LY
from . import palette as PAL

KIT_VEHICLE = ('car_', 'van_', 'scooter_')


def _seed(rng):
    return rng.randrange(1 << 20)


def collect(B, ctx):
    rng = PAL.rng_for('wear')
    F = B.wear
    # ------------------------------------------------------------------ fachadas
    for f in ctx.facades:
        fr, W, H, ops = f['frame'], f['W'], f['H'], f['ops']
        U2, W2 = (fr.U[0], fr.U[2]), (fr.W[0], fr.W[2])
        p0 = fr.p(0.0, 0.0, 0.0)
        old = f.get('old', False)
        street = f['kind'] in ('street', 'side', 'blank')
        # salpicadura y polvo al pie (más en las calles que en el patio, más en las casas viejas)
        F.append(dict(t='splash', p0=p0, U=U2, W=W2, len=W, h=(0.15, 0.62 if old else 0.48),
                      k=rng.uniform(0.65, 0.95) if street else rng.uniform(0.35, 0.55), s=_seed(rng)))
        if street:
            F.append(dict(t='foot', p0=p0, U=U2, W=W2, len=W, d=rng.uniform(0.35, 0.6), k=rng.uniform(0.45, 0.75),
                          s=_seed(rng)))
        # capilaridad: casi todas las viejas y algunas de las demás
        if old or rng.random() < 0.35:
            F.append(dict(t='damp', p0=p0, U=U2, W=W2, len=W, h=(0.45, 1.25 if old else 0.85),
                          k=rng.uniform(0.6, 0.95) if old else rng.uniform(0.35, 0.6), s=_seed(rng)))
        # chorretones bajo alféizares y balcones
        for o in ops:
            if o.kind in ('window', 'gwindow') and o.v0 > 0.6:
                if rng.random() < (0.85 if old else 0.6):
                    F.append(dict(t='drip', p=fr.p(o.uc, o.v0 - 0.07, 0.0), U=U2, W=W2, w=o.w + 0.12,
                                  L=rng.uniform(0.5, 1.6) * (1.4 if old else 1.0), k=rng.uniform(0.35, 0.75), s=_seed(rng)))
            elif o.kind == 'balcony':
                F.append(dict(t='drip', p=fr.p(o.uc, o.v0 - 0.2, 0.0), U=U2, W=W2, w=o.w + 0.5,
                              L=rng.uniform(1.0, 2.6), k=rng.uniform(0.45, 0.85), s=_seed(rng)))
                if rng.random() < 0.3:      # riego de las macetas: gotea sobre la acera
                    x, _, z = fr.p(o.uc + rng.uniform(-0.4, 0.4), 0.0, rng.uniform(0.55, 0.85))
                    F.append(dict(t='wet', p=(x, z), y=None, r=(rng.uniform(0.25, 0.45), rng.uniform(0.2, 0.35)),
                                  yaw=rng.uniform(0, 6.28), k=rng.uniform(0.35, 0.6), s=_seed(rng)))
            elif o.kind in ('door', 'shop', 'barfront', 'opening', 'garage'):
                x, _, z = fr.p(o.uc, 0.0, 0.7)
                F.append(dict(t='dirt', p=(x, z), y=None, r=(max(0.6, o.w * 0.6), 0.7), yaw=math.atan2(W2[0], W2[1]),
                              k=rng.uniform(0.25, 0.45), s=_seed(rng)))
        # cornisa: chorretones anchos y flojos desde arriba
        if H > 3.0 and f['kind'] != 'blank':
            u = rng.uniform(0.2, 1.2)
            while u < W - 0.3:
                w = rng.uniform(0.25, 0.9)
                F.append(dict(t='drip', p=fr.p(u, H - 0.25, 0.0), U=U2, W=W2, w=w, L=rng.uniform(0.8, 3.2),
                              k=rng.uniform(0.12, 0.3) * (1.5 if old else 1.0), s=_seed(rng)))
                u += w + rng.uniform(0.4, 2.2)
    # ------------------------------------------------------------------ bajantes (building.drainpipe)
    for e in [e for e in F if e['t'] == 'pipe']:
        x, y, z = e['p']
        F.append(dict(t='dspot', p=e['p'], U=e['U'], W=e['W'], w=rng.uniform(0.5, 0.9), h=rng.uniform(0.7, 1.5),
                      k=rng.uniform(0.5, 0.85), s=_seed(rng)))
        F.append(dict(t='drip', p=(x, e['top'] - 0.1, z), U=e['U'], W=e['W'], w=0.32, L=rng.uniform(1.0, 3.0),
                      k=rng.uniform(0.2, 0.4), s=_seed(rng)))
        wx, wz = e['W']
        F.append(dict(t='wet', p=(x + wx * 0.25, z + wz * 0.25), y=None, r=(0.3, 0.22), yaw=math.atan2(wx, wz),
                      k=rng.uniform(0.3, 0.5), s=_seed(rng)))
    # ------------------------------------------------------------------ props generados y del kit
    acs = [dict(kind='aircon', pos=e['p'], yaw=e['yaw']) for e in F if e['t'] == 'ac']
    for p in acs + list(ctx.props):
        kind, pid = p.get('kind'), p.get('id', '')
        x, y, z = p['pos']
        yaw = p.get('yaw', 0.0)
        W2 = (math.sin(yaw), math.cos(yaw))
        U2 = (math.cos(yaw), -math.sin(yaw))
        if kind == 'aircon':
            # goteo del condensado: chorretón hasta el suelo y, si está en marcha, charquito en la acera
            if rng.random() < 0.7:
                F.append(dict(t='drip', p=(x, y - 0.02, z), U=U2, W=W2, w=0.2, L=y + 0.2, k=rng.uniform(0.45, 0.7),
                              s=_seed(rng)))
            if y < 9.0 and rng.random() < 0.4:
                F.append(dict(t='wet', p=(x + W2[0] * 0.3, z + W2[1] * 0.3), y=None,
                              r=(rng.uniform(0.25, 0.4), rng.uniform(0.2, 0.32)), yaw=rng.uniform(0, 6.28),
                              k=rng.uniform(0.6, 0.85), s=_seed(rng)))
        elif kind == 'kit' and pid.startswith(KIT_VEHICLE):
            big = not pid.startswith('scooter_')
            F.append(dict(t='dirt', p=(x, z), y=y, r=(1.0, 2.0) if big else (0.4, 0.9), yaw=yaw,
                          k=rng.uniform(0.3, 0.5), s=_seed(rng)))
            if big and rng.random() < 0.45:   # condensado del aire acondicionado del coche (lado del copiloto)
                F.append(dict(t='wet', p=(x + U2[0] * 0.45 + W2[0] * 1.1, z + U2[1] * 0.45 + W2[1] * 1.1), y=y,
                              r=(0.22, 0.3), yaw=rng.uniform(0, 6.28), k=rng.uniform(0.6, 0.8), s=_seed(rng)))
        elif kind == 'kit' and pid.startswith('orange_tree'):
            F.append(dict(t='dirt', p=(x, z), y=y, r=(1.15, 1.15), yaw=0.0, k=rng.uniform(0.3, 0.45), s=_seed(rng)))
    # ------------------------------------------------------------------ imbornales, tapas, canales, bordillos
    for e in [e for e in F if e['t'] == 'fixture']:
        x, z = e['p']
        if e['kind'] in ('drain', 'gully'):
            F.append(dict(t='dirt', p=(x, z), y=e['y'], r=(0.55, 0.75), yaw=e['yaw'], k=0.6, s=_seed(rng)))
            if rng.random() < 0.6:
                F.append(dict(t='wet', p=(x + rng.uniform(-0.2, 0.2), z + rng.uniform(-0.5, 0.5)), y=e['y'],
                              r=(rng.uniform(0.35, 0.6), rng.uniform(0.6, 1.2)), yaw=e['yaw'], k=rng.uniform(0.5, 0.8),
                              s=_seed(rng)))
        else:
            F.append(dict(t='dirt', p=(x, z), y=e['y'], r=(0.55, 0.55), yaw=0.0, k=0.35, s=_seed(rng)))
    for zn in LY.ground_zones():
        # solo bordillos y canales de verdad (prio 11); las bandas de granito de la plaza (12) están enrasadas
        if zn.get('mat') != 'curb' or zn.get('prio') != 11:
            continue
        a, b, c, d = zn['rect']
        y = zn.get('y', 0.0)
        if c - a > d - b:       # bordillo / canal a lo largo de X
            for zz in (b, d):
                F.append(dict(t='band', a=(a, zz), b=(c, zz), y=y, w=0.28, ch='R', k=0.55, s=_seed(rng)))
        else:
            for xx in (a, c):
                F.append(dict(t='band', a=(xx, b), b=(xx, d), y=y, w=0.28, ch='R', k=0.55, s=_seed(rng)))
    # canal central de la calle oeste: hilo de agua intermitente (baldeo / riego de macetas)
    F.append(dict(t='band', a=(-40.5, -50.0), b=(-40.5, 44.0), y=0.0, w=0.22, ch='A', k=0.55, s=_seed(rng)))
    # ------------------------------------------------------------------ fuente, mercado, patio, bar
    F.append(dict(t='ring', p=(-2.0, 0.0), y=0.0, r0=3.2, r1=4.6, k=0.95, s=_seed(rng)))
    for (x, z, rx, rz) in ((-20.0, -64.0, 1.4, 0.9), (-6.0, -61.0, 1.0, 0.8), (2.5, -66.0, 1.2, 1.0),
                           (-14.0, -67.5, 0.8, 0.6)):
        F.append(dict(t='wet', p=(x, z), y=0.0, r=(rx, rz), yaw=rng.uniform(0, 6.28), k=rng.uniform(0.65, 0.9),
                      s=_seed(rng)))
    a, b, c, d = LY.PATIO
    for _ in range(4):
        F.append(dict(t='wet', p=(rng.uniform(a + 1, c - 1), rng.uniform(b + 1, d - 1)), y=0.0,
                      r=(rng.uniform(0.3, 0.7), rng.uniform(0.3, 0.6)), yaw=rng.uniform(0, 6.28), k=rng.uniform(0.4, 0.7),
                      s=_seed(rng)))
    # bar: pisadas delante de la barra (x -30..-21, frente en z -1,2) y fregado detrás de ella
    F.append(dict(t='dirt', p=(-25.5, -0.3), y=0.0, r=(4.6, 0.9), yaw=0.0, k=0.35, s=_seed(rng)))
    F.append(dict(t='wet', p=(-23.5, -2.5), y=0.0, r=(0.5, 0.35), yaw=0.3, k=0.5, s=_seed(rng)))
    return F
