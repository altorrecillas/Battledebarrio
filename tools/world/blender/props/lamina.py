"""Lámina de una pieza: entera, agrietada (los trozos en su sitio), abierta y rota en el suelo. Cycles por procesador.
    blender -b --factory-startup -P lamina.py -- <proyecto> <rotos> <salida.png> <id> [reposo 0-2] [modo]
"""
import bpy, json, math, sys, os
from mathutils import Matrix, Quaternion, Vector
PRO, ROT, SALE, PID, *R = sys.argv[sys.argv.index('--') + 1:]
MODO = R[1] if len(R) > 1 else 'lamina'
bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene
YZ = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # del juego (Y arriba) a Blender
def importa(f):
    a = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f); return [o for o in bpy.data.objects if o not in a]
ent = importa(f'{PRO}/public/assets/env/props/{PID}.glb')
lod = next(o for o in ent if o.name.endswith('_LOD0'))
MAT = {m.name: m for m in lod.data.materials}
rot = importa(f'{ROT}/{PID}.glb')
F = json.load(open(ROT + '/rotos.json'))[PID]
for o in rot:
    if o.type == 'MESH':
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = MAT[m.name.split('.0')[0]]
for o in ent:
    if o is not lod: o.hide_render = True
mallas = [o for o in rot if o.type == 'MESH']
for o in mallas: o.hide_render = True
def copia(o, M):
    c = bpy.data.objects.new(o.name + '_c', o.data); esc.collection.objects.link(c); c.matrix_world = M; return c
S = 0.68 if F['clase'] == 'tiesto' else 1.0
base = YZ @ Vector(F['base'])
col = F['alto'] if 'alto' in F else 0.27
an = max(0.62, col * 2.4) * S * (1.7 if PID.startswith(('palm', 'agave')) else 1.0) * (1.25 if F['clase'] == 'caja' else 1)
lod.matrix_world = Matrix.Translation((-1.5 * an, 0, 0)) @ Matrix.Scale(S, 4) @ Matrix.Translation(-base)
if F['clase'] == 'tiesto' and 'wall' in PID: lod.matrix_world = Matrix.Translation((-1.5 * an, 0, 0)) @ Matrix.Scale(S, 4) @ Matrix.Translation(-base)
din = [o for o in mallas if o.name in [p['n'] for p in F['piezas']]]
fr = next((o for o in mallas if o.name == 'naranja'), None)
def monta(x, abre):
    for o in din:
        c = o.location.copy(); k = c.copy(); k.z -= col * 0.45
        if o.name == 'cepellon': continue_ = abre > 0; d = Vector((0, 0, col * 0.55 * abre))
        else: d = Vector((c.x, c.y, (c.z - col * 0.45) * 0.55)) * (1.0 * abre)
        copia(o, Matrix.Translation((x, 0, 0)) @ Matrix.Scale(S, 4) @ Matrix.Translation(c + d))
    if fr:
        for p in F['fruta']['sitios']: copia(fr, Matrix.Translation((x, 0, 0)) @ Matrix.Scale(S, 4) @ Matrix.Translation(YZ @ Vector(p[:3]) + Vector((0, 0, col * 0.8 * abre))) @ Matrix.Scale(p[3], 4))
if MODO == 'lamina':
    monta(-0.5 * an, 0.0); monta(0.5 * an, 0.9)
else:
    lod.hide_render = True
K = int(R[0]) if R else 0                                         # cuál de las tres maneras de quedar
def tirada(x, y, giro=0.0):
    ns = [p['n'] for p in F['piezas']] + [f'naranja_{i}' for i in range(len(F.get('fruta', {}).get('sitios', [])))]
    G = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(giro, 4, 'Z') @ Matrix.Scale(S, 4)
    for n, v in zip(ns, F['reposo'][K]):
        o = fr if n.startswith('naranja') else next(o for o in mallas if o.name == n)
        esc_ = F['fruta']['sitios'][int(n[8:])][3] if n.startswith('naranja') else 1
        M = Matrix.Translation(Vector(v[:3])) @ Quaternion((v[6], *v[3:6])).to_matrix().to_4x4() @ Matrix.Scale(esc_, 4)
        copia(o, G @ YZ @ M @ YZ.inverted())
    t = next((o for o in mallas if o.name == 'tierra'), None)
    if t: copia(t, G)
tirada(1.62 * an, 0)
me = bpy.data.meshes.new('suelo'); me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)]); g = bpy.data.objects.new('suelo', me); esc.collection.objects.link(g)
m = bpy.data.materials.new('suelo'); m.use_nodes = True; bs = m.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value = (0.34, 0.31, 0.27, 1); bs.inputs['Roughness'].default_value = 0.9; me.materials.append(m)
s = bpy.data.lights.new('sol', 'SUN'); s.energy = 4; s.angle = 0.01; s.color = (1, 0.94, 0.85); so = bpy.data.objects.new('sol', s); so.rotation_euler = (math.radians(42), 0, math.radians(38)); esc.collection.objects.link(so)
w = bpy.data.worlds.new('w'); esc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.68, 0.9, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.8
c = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', c); esc.collection.objects.link(co); esc.camera = co
def mira(de, a): co.location = de; co.rotation_euler = (Vector(a) - Vector(de)).to_track_quat('-Z', 'Y').to_euler()
esc.render.engine = 'CYCLES'; esc.cycles.device = 'CPU'; esc.cycles.samples = 20; esc.cycles.use_denoising = True; esc.render.threads_mode = 'FIXED'; esc.render.threads = 5
esc.view_settings.view_transform = 'AgX' ; esc.render.image_settings.file_format = 'JPEG'; esc.render.image_settings.quality = 90
if MODO == 'lamina':
    c.type = 'ORTHO'; c.ortho_scale = an * 4.6; esc.render.resolution_x, esc.render.resolution_y = 1720, 560
    mira((0.12 * an, -5, 3.0), (0.12 * an, 0, col * S * 0.62))
    esc.render.filepath = SALE; bpy.ops.render.render(write_still=True)
else:                                                      # agachado, con el ojo a 1,5 m del montón y campo de 45° (el del juego es de 80°: se vería a la mitad)
    c.sensor_fit = 'VERTICAL'; c.angle = math.radians(45); esc.render.resolution_x, esc.render.resolution_y = 1280, 720
    x = 1.62 * an
    mira((x + 0.25, -1.12, 1.0), (x, 0, 0.06)); esc.render.filepath = SALE; bpy.ops.render.render(write_still=True)
