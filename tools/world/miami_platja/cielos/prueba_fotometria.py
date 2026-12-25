"""Comprueba que las lámparas del horno dan los lux que dice la fotometría (CPU, 20 s):

    nice -n 10 blender -b --factory-startup -t 3 -P tools/world/miami_platja/cielos/prueba_fotometria.py
"""
import math
import os
import sys

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '..', '..', 'blender'))
import fotometria as F  # noqa: E402

N, M = 96, 48.0           # texels y metros del suelo


class Ctx:
    lights, markers = [], []


def suelo_medido(L):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = 'CPU', 256, False
    sc.world = bpy.data.worlds.new('negro')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
    bpy.ops.mesh.primitive_plane_add(size=M)
    ob = bpy.context.object
    m = bpy.data.materials.new('b')
    m.use_nodes = True
    ob.data.materials.append(m)
    img = bpy.data.images.new('t', N, N, float_buffer=True)
    n = m.node_tree.nodes.new('ShaderNodeTexImage')
    n.image = img
    m.node_tree.nodes.active = n
    F.crea(sc, 0, L)
    bk = sc.render.bake
    bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color, bk.margin = True, False, False, 0
    ob.select_set(True)
    bpy.ops.object.bake(type='DIFFUSE')
    a = np.empty(N * N * 4, np.float32)
    img.pixels.foreach_get(a)
    return math.pi * a.reshape(N, N, 4)[::-1, :, :3] @ np.array([.2126, .7152, .0722]) * F.LUX        # filas: z creciente hacia abajo (juego)


c = (np.arange(N) + .5) / N * M - M / 2
X, Z = np.meshgrid(c, c)


def teoria(L):
    p = np.array(L['p'], float)
    V = np.stack([X - p[0], 0 * X - p[1], Z - p[2]], -1)
    d2 = (V ** 2).sum(-1)
    v = V / np.sqrt(d2)[..., None]
    I = np.full(X.shape, L['intensity'] * F.LUX)
    f = L['forma']
    if f == 'perfil':
        ab, fr = np.array(L['dir']), np.array(L['frente'])
        lado = np.cross(fr, -ab)
        g = np.degrees(np.arccos(np.clip(v @ ab, -1, 1)))
        fr2 = np.cross(-ab, lado)
        C = np.degrees(np.arctan2(v @ fr2, v @ lado)) % 360
        G, Cc, T = F.tabla(L['perfil'])
        i, j = np.minimum(g / G[1], len(G) - 1.001), np.minimum(C / Cc[1], len(Cc) - 1.001)
        a, b, i, j = i % 1, j % 1, i.astype(int), j.astype(int)
        T = T * L['intensity'] * F.LUX * 4 * math.pi / 1000
        I = (T[i, j] * (1 - b) + T[i, j + 1] * b) * (1 - a) + (T[i + 1, j] * (1 - b) + T[i + 1, j + 1] * b) * a
    elif f == 'rect':
        I = I * np.clip(v @ np.array(L['dir']), 0, 1)
    elif f == 'foco':
        I = np.where(v @ np.array(L['dir']) > math.cos(math.radians(L['angulo'] / 2)), I, 0)
    return I * -v[..., 1] / d2


for nombre, L in (
        ('punto', F.bombilla(Ctx, (0, 3, 0), 1000)), ('tubo', F.tubo(Ctx, (0, 3, 0), (1, 0, 0))), ('sodio', F.farola(Ctx, 'sodio', (0, 8.5, 0), (0, 1))),
        ('sodio hacia +x', F.farola(Ctx, 'sodio', (0, 8.5, 0), (1, 0))), ('led', F.farola(Ctx, 'led', (0, 8.5, 0), (0.6, .8))), ('disco', F.farola(Ctx, 'disco', (0, 4, 0))),
        ('escaparate', F.escaparate(Ctx, (0, 4, 0), (0, -.6, .8), 1.2, 1.2)), ('foco', F.foco(Ctx, (0, 5, 0), (0, -1, 0)))):
    m, t = suelo_medido(L), teoria(L)
    k = t > t.max() * .1
    r = m[k] / t[k]
    print(f'PRUEBA {nombre:15s} máx medido {m.max():7.1f} lx, calculado {t.max():7.1f} lx; razón p10/p50/p90 {np.percentile(r, 10):.3f} {np.percentile(r, 50):.3f} {np.percentile(r, 90):.3f}; '
          f'flujo al suelo {m.sum() / t.sum():.3f}; centro de la mancha medido ({(m * X).sum() / m.sum():.1f}, {(m * Z).sum() / m.sum():.1f}) calculado ({(t * X).sum() / t.sum():.1f}, {(t * Z).sum() / t.sum():.1f})')
