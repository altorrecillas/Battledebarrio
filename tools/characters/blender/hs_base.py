# Battle de Barrio - base del soldado (geo3.blend): uniforme y botas (hs_uniforme.py) + cabezas, pelo y manos + esqueleto con los huesos auxiliares.
# Es el cuerpo sobre el que se monta el equipo (hs_equipo.py --cuerpo) y el que lee unir.sh.
#
#   blender -b --factory-startup -P tools/characters/blender/hs_base.py -- cabezas.blend geo.blend CARPETA_TELA salida.blend
#     cabezas.blend: _cache/cabezas (después de pelo_borde.py) · geo.blend: _cache/equipo/base (solo se usan las propiedades del esqueleto)
import bpy, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import char_lib as CL, hs_uniforme as HU

cab, geo, tela, sal = sys.argv[sys.argv.index('--') + 1:][:4]
bpy.ops.wm.open_mainfile(filepath=cab)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
with bpy.data.libraries.load(geo) as (s, d):
    d.objects = ['Armature']
a2 = d.objects[0]
for k in a2.keys():
    arm[k] = a2[k]
bpy.data.objects.remove(a2)
arm.name = 'Armature'
M = HU.mallas(tela)
hs = M['Outfit']['huesos']
CL.activate(arm)
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
for n in hs:
    q = HU.aux(n)
    if q and n not in eb:
        o = eb[q[0]]
        b = eb.new(n)
        b.head, b.tail, b.roll = o.head.copy(), o.tail.copy(), o.roll
        b.parent = eb[q[1]]
bpy.ops.object.mode_set(mode='OBJECT')
falta = [h for h in hs if h not in arm.data.bones]
assert not falta, falta
nom = [str(x) for x in np.load(os.path.join(tela, 'prenda.npz'))['nombres']]
reg = np.array([1 if n.startswith(('camisa', 'cuello')) else 2 if n.startswith(('manga', 'brazo')) else 5 if n.startswith('bota') else 4 for n in nom])
for n, o in HU.objetos_blender(tela).items():
    if n.startswith('Outfit'):
        a = o.data.attributes.new('region', 'INT', 'FACE')
        f = M[n]['F']
        a.data.foreach_set('value', reg[M[n]['pieza'][f[:, 0]]].astype(np.int32))
    CL.bind(o, arm)
bpy.ops.wm.save_as_mainfile(filepath=sal)
print('BASE OK', len(arm.data.bones), [o.name for o in bpy.data.objects if 'LOD' not in o.name])
