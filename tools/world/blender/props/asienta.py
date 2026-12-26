"""Deja caer los trozos de cada modelo y apunta cómo quedan quietos en suelo llano (Bullet, por procesador).

    blender -b --factory-startup --python-exit-code 1 -P asienta.py -- <rotos>

Añade a `rotos.json`, por modelo, `reposo`: tres maneras de quedar, cada una con [x,y,z, qx,qy,qz,qw] por trozo, en metros a tamaño 1,
con Y arriba y el suelo en 0. Vale para lo que se rompe lejos, para calidad Baja y para poner «ya roto» lo que mande un servidor.
"""
import bpy, json, math, random, sys
from mathutils import Matrix, Quaternion, Vector

ROT, *IDS = sys.argv[sys.argv.index('--') + 1:]
F = json.load(open(ROT + '/rotos.json'))
E = 10.0                                                         # Bullet va mejor con cosas de un metro que de un palmo
LADOS = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
CARAS = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
YZ = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def solido(o, tipo, forma, masa=1.0, roce=0.7, bote=0.1):
    bpy.context.view_layer.objects.active = o
    bpy.ops.rigidbody.object_add(type=tipo)
    r = o.rigid_body
    r.collision_shape, r.mass, r.friction, r.restitution = forma, masa, roce, bote
    r.use_margin, r.collision_margin = True, 0.0
    r.linear_damping, r.angular_damping = 0.05, 0.12


def simula(f, alto, semilla):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    e = bpy.context.scene
    e.gravity = (0, 0, -9.81 * E)
    bpy.ops.rigidbody.world_add()
    e.rigidbody_world.substeps_per_frame, e.rigidbody_world.solver_iterations = 20, 40
    e.rigidbody_world.point_cache.frame_end = 260
    bpy.ops.mesh.primitive_cube_add(size=1)
    g = bpy.context.object
    g.scale = (200, 200, 2)
    g.location = (0, 0, -1)
    bpy.ops.object.transform_apply(location=False)                   # el choque de caja se centra en el origen del objeto
    solido(g, 'PASSIVE', 'BOX', roce=0.8)
    rnd = random.Random(semilla)
    a = rnd.uniform(0, math.tau)
    tira = Vector((math.cos(a), math.sin(a), 0))
    cuerpos, veloc = [], []
    TABLAS = {p['n']: p['cajas'] for p in f['piezas'] if 'cajas' in p}
    sitios = [(p['n'], p['centro'], p['puntos'], p['masa'], None) for p in f['piezas']]
    if 'fruta' in f:
        r = f['fruta']['radio']
        sitios += [(f'naranja_{i}', s[:3], None, f['fruta']['masa'], r * s[3]) for i, s in enumerate(f['fruta']['sitios'])]
    lado = f.get('radio', 0) * 0.34                                  # la envolvente de un casco curvo se mete en el cepellón: se empieza ya abierto
    for n, c, pts, masa, radio in sitios:
        c = YZ @ Vector(c)
        if lado and n != 'cepellon':
            c += Vector((c.x, c.y, 0)).normalized() * lado
        if lado and n == 'cepellon':
            c.z += 0.02
        if not lado and not radio:                                   # las tablas, también algo abiertas
            c += Vector((c.x * 0.16, c.y * 0.3, (c.z - 0.13) * 0.1))
        if radio:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radio * E)
            o = bpy.context.object
        else:
            me = bpy.data.meshes.new(n)
            me.from_pydata([(YZ @ Vector(p)) * E for p in pts], [], [])
            if n in TABLAS:                                          # tablas clavadas: hueco de verdad entre ellas
                V, C = [], []
                for q in TABLAS[n]:
                    b = len(V)
                    V += [(YZ @ Vector([q[i] + s[i] * q[3 + i] * 0.92 for i in range(3)])) * E for s in LADOS]
                    C += [[b + i for i in cara] for cara in CARAS]
                me = bpy.data.meshes.new(n)
                me.from_pydata(V, [], C)
            o = bpy.data.objects.new(n, me)
            e.collection.objects.link(o)
        o.name = n
        o.rotation_mode = 'QUATERNION'
        o.location = (c + Vector((0, 0, alto + 0.05))) * E
        solido(o, 'ACTIVE', 'SPHERE' if radio else 'MESH' if n in TABLAS else 'CONVEX_HULL', masa, 0.45 if radio else 0.75, 0.25 if radio else 0.08)
        fuera = Vector((c.x, c.y, 0))
        v = (fuera.normalized() if fuera.length > 1e-3 else Vector()) * rnd.uniform(0.5, 1.7) + tira * rnd.uniform(0.1, 1.0) + Vector((0, 0, rnd.uniform(0, 1.2)))
        w = Vector([rnd.uniform(-2.5, 2.5) for _ in range(3)])
        if n == 'cepellon':
            v, w = tira * 0.35, Vector((-tira.y, tira.x, 0)) * -1.8
        if radio:
            v = v * 0.6 + tira * 0.3
            o.rigid_body.angular_damping, o.rigid_body.linear_damping = 0.75, 0.2
        cuerpos.append(o)
        veloc.append((v * E, w))
    # Blender no deja dar velocidad: se anima un cuadro como arrastrado y se suelta
    for o, (v, w) in zip(cuerpos, veloc):
        dt = 3 / 24
        r = o.rigid_body
        r.kinematic = True
        r.keyframe_insert('kinematic', frame=1)
        o.keyframe_insert('location', frame=1)
        o.keyframe_insert('rotation_quaternion', frame=1)
        o.location += v * dt * 0.5
        o.rotation_quaternion = Quaternion(w.normalized() if w.length else Vector((0, 0, 1)), w.length * dt * 0.5) @ o.rotation_quaternion
        o.keyframe_insert('location', frame=4)
        o.keyframe_insert('rotation_quaternion', frame=4)
        r.keyframe_insert('kinematic', frame=4)
        r.kinematic = False
        r.keyframe_insert('kinematic', frame=5)
    antes = None
    for q in range(1, 261):
        e.frame_set(q)
        if q == 245:
            antes = [o.matrix_world.translation.copy() for o in cuerpos]
    dg = bpy.context.evaluated_depsgraph_get()
    sale, quieto = {}, 0
    for o, p0 in zip(cuerpos, antes):
        M = o.evaluated_get(dg).matrix_world
        quieto = max(quieto, (M.translation - p0).length / E)
        G = YZ.inverted() @ M @ YZ
        t, q, _ = G.decompose()
        sale[o.name] = [round(t.x / E, 4), round(t.y / E, 4), round(t.z / E, 4), round(q.x, 4), round(q.y, 4), round(q.z, 4), round(q.w, 4)]
    return sale, quieto


for pid, f in F.items():
    if IDS and pid not in IDS:
        continue
    f['reposo'] = []
    for k, alto in enumerate((0.0, 0.3, 1.2)):
        for otra in range(9):                                        # si alguno sale rebotado o no se para, otra semilla
            s, mueve = simula(f, alto, 7 + 13 * k + 101 * otra)
            lejos = max(math.hypot(v[0], v[2]) for v in s.values())
            if mueve < 0.004 and lejos < (1.3 if 'radio' in f else 2.6) and min(v[1] for v in s.values()) > 0:
                break
        else:
            raise SystemExit(f'{pid}: no se queda quieto')
        f['reposo'].append(list(s.values()))
        # cuánto se levanta del suelo (o se hunde) el punto más bajo de cada trozo suelto
        luz = []
        for p in f['piezas']:
            v = s[p['n']]
            q = Quaternion((v[6], *v[3:6]))
            P = [Vector([c[i] + l[i] * c[3 + i] for i in range(3)]) for c in p.get('cajas', []) for l in LADOS] or [Vector(x) for x in p['puntos']]
            luz.append(v[1] + min((q @ x).y for x in P))
        print(f'[asienta]   luz con el suelo: de {min(luz) * 1000:.1f} a {max(luz) * 1000:.1f} mm; posados {sum(abs(x) < 0.006 for x in luz)} de {len(luz)}')
        print(f'[asienta] {pid} {k}: el más lejano a {lejos:.2f} m, más alto {max(v[1] for v in s.values()):.3f}, se mueve aún {mueve * 1000:.1f} mm')
json.dump(F, open(ROT + '/rotos.json', 'w'), ensure_ascii=False, separators=(',', ':'))
