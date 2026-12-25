# Battle de Barrio - soldado completo: une uniforme y botas (hs_uniforme), cabezas, pelo y manos (build_cabezas) y equipo táctico (hs_equipo) en un
# solo GLB con un esqueleto, y escribe su ficha.
#
#   blender -b --factory-startup -P tools/characters/blender/hs_unir.py -- --salida DIR [--base geo3.blend] [--equipo obra]
#   blender … -- --rehaz-base geo3.blend       antes: cuerpo base (cabezas.blend + uniforme de _cache/tela + huesos auxiliares)
#
# Deja DIR/soldado_crudo.glb (tools/characters/compacta_glb.py lo reduce a soldado.glb) y DIR/soldado.json. Lo llama tools/characters/unir.sh.
import bpy, bmesh, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import char_lib as CL

AQUI = os.path.dirname(os.path.abspath(__file__))
C = os.path.normpath(os.path.join(AQUI, '..', '_cache'))
MALLAS = ('Outfit', 'Boots', 'Head', 'Hands', 'Hair', 'G')


def rehaz_base(dst):
    """Cabezas, pelo y manos + uniforme y botas simulados, con los huesos auxiliares: el cuerpo sobre el que se construye el equipo."""
    import hs_uniforme as HU
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C, 'cabezas', 'cabezas.blend'))
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    with bpy.data.libraries.load(os.path.join(C, 'equipo', 'base', 'geo.blend')) as (s, d):
        d.objects = ['Armature']
    a2 = d.objects[0]
    for k in a2.keys():
        arm[k] = a2[k]
    bpy.data.objects.remove(a2)
    arm.name = 'Armature'
    tela = os.path.join(C, 'tela')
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
    nom = [str(x) for x in np.load(os.path.join(tela, 'prenda.npz'))['nombres']]
    reg = np.array([1 if n.startswith(('camisa', 'cuello')) else 2 if n.startswith(('manga', 'brazo')) else 5 if n.startswith('bota') else 4 for n in nom])
    for n, o in HU.objetos_blender(tela).items():
        if n.startswith('Outfit'):
            a = o.data.attributes.new('region', 'INT', 'FACE')
            a.data.foreach_set('value', reg[M[n]['pieza'][M[n]['F'][:, 0]]].astype(np.int32))
        CL.bind(o, arm)
    bpy.ops.wm.save_as_mainfile(filepath=dst)
    print('BASE OK', len(arm.data.bones), 'huesos')


def recorta_cuello(o):
    """La piel de los hombros va siempre bajo la camisa, y con el brazo en alto asomaba una astilla junto a la hombrera: fuera."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    f = [f for f in bm.faces if all(v.co.z < 1.548 for v in f.verts) and any(abs(v.co.x) > .068 for v in f.verts)]
    n = sum(len(x.verts) - 2 for x in f)
    bmesh.ops.delete(bm, geom=f, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    return n


def une(base, equipo, sal):
    import hs_equipo as HE
    bpy.ops.wm.open_mainfile(filepath=base)
    arm = bpy.data.objects['Armature']
    r = HE.monta(equipo)
    info = json.loads(arm['info'])
    quiero = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.split('_')[0] in MALLAS]
    print('cuello: triángulos fuera', {o.name: recorta_cuello(o) for o in quiero if o.name.startswith('Head_')})
    tris = {}
    for o in quiero:
        me = o.data
        uv = 'atlas' if 'atlas' in me.uv_layers else me.uv_layers[0].name
        for n in [l.name for l in me.uv_layers if l.name != uv]:
            me.uv_layers.remove(me.uv_layers[n])
        me.uv_layers[0].name = 'atlas'
        me.materials.clear()
        tris[o.name] = CL.tri_count(o)
        for k in list(o.keys()):
            del o[k]
    CL.deselect_all()
    for o in [arm] + quiero:
        o.hide_set(False)
        o.hide_render = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    os.makedirs(sal, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(sal, 'soldado_crudo.glb'), export_format='GLB', use_selection=True, export_apply=False, export_skins=True,
                              export_animations=False, export_morph=False, export_attributes=True, export_yup=True, export_texcoords=True, export_normals=True,
                              export_tangents=False, export_materials='NONE', export_vertex_color='NONE', export_extras=False)
    ficha = dict(version=3, model='soldado.glb', agarres=True, marks=info.get('marks'), sole=info.get('sole'),
                 bones=[b.name for b in arm.data.bones], jig=r['jig'], variantes=r['variantes'], tela=json.load(open(os.path.join(C, 'uniforme', 'uniforme.json'))), tris=tris)
    json.dump(ficha, open(os.path.join(sal, 'soldado.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    caras = json.load(open(os.path.join(equipo, 'equipo.json'))).get('caras', {})
    for v, pz in r['variantes'].items():
        print('  ', v, [sum(tris.get(p + q, 0) for p in pz) for q in ('', '_LOD1', '_LOD2')], caras.get(v, ''))
    print('UNIR OK', len(quiero), 'mallas', len(arm.data.bones), 'huesos')


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    arg = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    if arg('--rehaz-base'):
        rehaz_base(arg('--rehaz-base'))
    else:
        une(arg('--base', os.path.join(C, 'equipo', 'base', 'geo3.blend')), arg('--equipo', os.path.join(C, 'equipo', 'obra')), arg('--salida'))
