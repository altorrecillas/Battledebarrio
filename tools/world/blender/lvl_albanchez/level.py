"""Albanchez: junta los módulos del pueblo (contrato en docs/maps/albanchez/CONTRATO.md).

  gpu.sh blender -P tools/world/blender/build_map.py -- --map albanchez --level lvl_albanchez.level --bake none
         [--only terreno,casas,…] --out <carpeta>

Cada módulo es un archivo de esta carpeta con construir(B, ctx) y, si hace falta, RESERVA y ZONAS_SUELO. Un módulo que
falla se salta con un aviso (ALB_ESTRICTO=1: para en el error), así que un borrador ajeno roto no impide ver el tuyo.
"""
import importlib
import json
import math
import os
import sys
import time
import traceback

import numpy as np

import matlib
from lvl import geo
from lvl import level as _CDS
from lvl.geo import Builder

from . import base

geo.CELL = 48.0           # trozos de 48 m: buen equilibrio entre descarte por cámara y llamadas de dibujo

# juego llama a vida.py; suciedad va siempre la última: proyecta sus calcas sobre lo que ya han dibujado los demás
MODULOS = ('terreno', 'casas', 'iglesia', 'plaza', 'fuente', 'entorno', 'juego', 'suciedad')
BACKDROP = ('alb_sierra_cerca', 'alb_sierra_lejos')      # en modo 'nb' son horizonte: ni colisión, ni navmesh, ni sombra
SURFACE = {k: v.get('surface', 'concrete') for k, v in matlib.MATERIALS.items()} | {
    'iron': 'metal', 'paint': 'metal', 'plastic': 'plastic', 'glass': 'glass', 'flat': 'metal'}


def _datos():
    try:
        return importlib.import_module('lvl_albanchez.datos')
    except ModuleNotFoundError:
        return None


class Ctx:
    """Lo que comparten los módulos."""

    def __init__(self, datos, kit):
        self.datos = datos
        self.kit = kit
        self.props, self.cover, self.lights, self.rooms, self.markers, self.facades = [], [], [], [], [], []
        self.closed_shutters = []                       # (lo piden algunas piezas de lvl/building.py)
        self.audio = dict(emitters=[], indoor=[])
        self.reserva, self.zonas_suelo, self.modulos = {}, [], {}

    # suelo terminado del juego en (x, z): escalar o arrays
    def suelo(self, x, z):
        return self.datos.altura(x, z) if self.datos else _suelo_mdt(x, z)

    def reservada(self, parte):
        """Módulo que dibuja esa parte del Catastro ('2672501WG7227S_part1'), o None si le toca a casas.py."""
        return self.reserva.get(parte)

    def prop(self, pid, x, z, yaw=0.0, y=None, dy=0.0, escala=1.0, apoyo=None, suelo=None, **kw):
        """Objeto del kit (public/assets/env/props) apoyado en el suelo. yaw 0 = su frente mira al sur (+z).

        apoyo=(largo, ancho): distancia entre apoyos a lo largo y a lo ancho; el objeto se inclina con la cuesta y toca el
        suelo con los cuatro (coches: batalla y vía, p. ej. (2.5, 1.45)). Sin él queda a plomo, como una maceta o una farola.
        suelo: función (x, z) → cota para esos cuatro apoyos; por defecto, la de datos.py."""
        cota = suelo or self.suelo
        if pid not in self.kit:
            print(f'[albanchez] el kit no tiene «{pid}»')
            return False
        y = float(self.suelo(x, z)) if y is None else y
        d = dict(kind='kit', id=pid, pos=[round(x, 3), round(y + dy, 3), round(z, 3)], yaw=round(yaw, 4), scale=round(escala, 3))
        if apoyo:
            s, c = math.sin(yaw), math.cos(yaw)
            fx, fz, lx, lz = s * apoyo[0] / 2, c * apoyo[0] / 2, c * apoyo[1] / 2, -s * apoyo[1] / 2
            del_, tra = (float(cota(x + k * fx, z + k * fz)) for k in (1, -1))
            izq, der = (float(cota(x + k * lx, z + k * lz)) for k in (1, -1))
            a, b = (2 * fx, del_ - tra, 2 * fz), (2 * lx, izq - der, 2 * lz)
            n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
            k = math.copysign(math.sqrt(sum(v * v for v in n)), n[1])
            d['up'] = [round(v / k, 4) for v in n]
            y0 = (del_ + tra + izq + der) / 4
            aire = max(y0 - (n[0] * (i * fx + j * lx) + n[2] * (i * fz + j * lz)) / n[1] - float(cota(x + i * fx + j * lx, z + i * fz + j * lz)) for i in (1, -1) for j in (1, -1))
            d['pos'][1] = round(y0 - min(.07, max(0.0, aire)) + dy, 3)        # en suelo alabeado ninguna rueda queda en el aire
        d.update(kw)
        self.props.append(d)
        return True

    def cobertura(self, x, z, nx, nz, alto=1.1):
        """Sitio donde cubrirse: punto del suelo pegado al obstáculo, normal hacia el que se cubre y altura."""
        self.cover.append(dict(p=[round(x, 2), round(float(self.suelo(x, z)), 2), round(z, 2)],
                               n=[round(nx, 3), 0.0, round(nz, 3)], h=round(alto, 2)))

    def fondo(self, B, V, T, mat='alb_sierra_cerca', uvs=None, tinte=(1, 1, 1, 1), suave=True):
        """Malla de horizonte (V puntos 3D, T triángulos; uvs en metros, en planta si no se dan): solo se ve."""
        if mat not in BACKDROP:
            raise ValueError(f'{mat} no es de horizonte: usa uno de {BACKDROP}')
        base.malla(B, mat, V, T, uvs or [(p[0], -p[2]) for p in V], tinte, 'nb', suave)

    def sonido(self, nombre, x, y, z, volumen=1.0, radio=None):
        self.audio['emitters'].append(dict(sound=nombre, p=[round(x, 2), round(y, 2), round(z, 2)], volume=volumen, radius=radio))

    # compatibilidad con las piezas de Calle del Sol
    add_prop = _CDS.Ctx.add_prop

    def next_sign(self, rng):
        return -1

    def surface_of(self, mat):
        return SURFACE.get(mat, 'concrete')


_mdt = None


def _suelo_mdt(x, z):
    """Respaldo mientras no exista datos.py: el relieve LiDAR de 1 m tal cual (sin rasantes de calle)."""
    global _mdt
    if _mdt is None:
        L = open(os.path.join(base.DERIVADOS, 'mdt01_600m.asc')).read().split('\n')
        h = {q.split()[0].lower(): float(q.split()[1]) for q in L[:6]}
        _mdt = h, np.array([[float(v) for v in q.split()] for q in L[6:] if q.strip()])
    h, M = _mdt
    k = h['cellsize']
    x, z = np.asarray(x, float), np.asarray(z, float)
    c = (x + 572622.96 - h['xllcorner']) / k - 0.5
    r = (h['yllcorner'] + M.shape[0] * k - (4127113.45 - z)) / k - 0.5
    c0 = np.clip(np.floor(c).astype(int), 0, M.shape[1] - 2)
    r0 = np.clip(np.floor(r).astype(int), 0, M.shape[0] - 2)
    fc, fr = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
    return (M[r0, c0] * (1 - fc) * (1 - fr) + M[r0, c0 + 1] * fc * (1 - fr) + M[r0 + 1, c0] * (1 - fc) * fr
            + M[r0 + 1, c0 + 1] * fc * fr) - 470.54


# ------------------------------------------------------------------------------------------ lo que lee build_map.py
class LY:
    NAME = 'Albanchez'
    PLAY = dict(x0=-100.0, x1=100.0, z0=-130.0, z1=130.0)
    MINIMAP_BOUNDS = (-110.0, -140.0, 110.0, 140.0)
    GROUND_HOLES = []
    MENU_CAMERAS = []
    _salidas = None

    @classmethod
    def spawns(cls):
        return cls._salidas

    @staticmethod
    def ground_zones():
        return []


def _salidas_provisionales(ctx):
    a = json.load(open(os.path.join(base.FUENTES, 'area.json')))
    s = {k['id']: (k['local_m'][0], -k['local_m'][1]) for k in a['salidas']}
    sp = lambda q, yaw: dict(p=[round(q[0], 2), round(float(ctx.suelo(*q)), 3), round(q[1], 2)], yaw=yaw)  # noqa: E731
    return dict(A=[sp(v, math.pi) for k, v in s.items() if k[0] == 'A'], B=[sp(v, 0.0) for k, v in s.items() if k[0] == 'B'],
                FFA=[sp(v, 0.0) for k, v in s.items() if k[0] == 'F'])


def altura(x, z):
    """Cota del suelo terminado: la usa lightgrid.py. Sin ella las capas se cuentan desde la cota 0 y en lo alto del pueblo quedan todas bajo tierra."""
    d = _datos()
    return float((d.altura if d else _suelo_mdt)(x, z))


def build(only=None):
    t0 = time.time()
    datos = _datos()
    if datos is None:
        print('[albanchez] sin datos.py todavía: suelo del relieve de 1 m')
    B = Builder()
    B.kit = _CDS.load_kit(base.RAIZ)
    ctx = Ctx(datos, B.kit)
    ctx.solo_desgaste = os.path.basename(sys.argv[0]) == 'make_wear.py'      # Python del sistema: solo cuentan los rasgos de B.wear
    estricto = os.environ.get('ALB_ESTRICTO') == '1'
    for n in MODULOS:             # todos los que existan, aunque no se dibujen: sus reservas valen siempre
        if not os.path.exists(os.path.join(os.path.dirname(__file__), n + '.py')):
            continue
        try:
            m = ctx.modulos[n] = importlib.import_module('lvl_albanchez.' + n)
            ctx.reserva.update({p: n for p in getattr(m, 'RESERVA', ())})
            ctx.zonas_suelo += [dict(z, modulo=n) for z in getattr(m, 'ZONAS_SUELO', ())]
        except Exception:
            print(f'[albanchez] el módulo {n} no se puede cargar:')
            traceback.print_exc()
            if estricto:
                raise
    sueltos = [n for n in (only or ()) if n not in MODULOS]        # módulos de prueba: --only prueba
    for n in sueltos:
        ctx.modulos[n] = importlib.import_module('lvl_albanchez.' + n)
    for n in [n for n in MODULOS if n in ctx.modulos] + sueltos:
        if only and n not in only or ctx.solo_desgaste and n == 'juego':
            continue
        t, tri = time.time(), B.tri_count
        try:
            ctx.modulos[n].construir(B, ctx)
            print(f'[albanchez] {n}: {B.tri_count - tri} triángulos en {time.time() - t:.1f} s')
        except Exception:
            print(f'[albanchez] el módulo {n} ha fallado:')
            traceback.print_exc()
            if estricto:
                raise
    _despeja_borde(ctx, B)
    for kp in B.kitprops:
        ctx.add_prop('kit', kp['pos'], kp['yaw'], round(kp['scale'], 3), id=kp['id'],
                     **{k: v for k, v in kp.items() if k not in ('id', 'pos', 'yaw', 'scale')})
    LY._salidas = getattr(ctx, 'salidas', None) or _salidas_provisionales(ctx)
    LY.MENU_CAMERAS = getattr(ctx, 'camaras_menu', None) or [
        dict(frm=[2.0, float(ctx.suelo(2, -14)) + 2.2, -14.0], to=[0.5, float(ctx.suelo(0, -4)) + 2.2, -4.0],
             target=[-9.0, float(ctx.suelo(-9, 40)) + 4.0, 40.0])]
    if datos is not None:
        x0, z0, x1, z1 = datos.ZONA
        LY.PLAY = dict(x0=x0, x1=x1, z0=z0, z1=z1)
    if not B.probes:
        B.probes = [(0.0, float(ctx.suelo(0, 0)) + 1.6, 0.0)]
    global _ctx
    _ctx = ctx
    if not only and not ctx.solo_desgaste:
        from . import costuras                            # también con ALB_SIN_PODA: el banco de física recorre lo mismo que se publica
        costuras.cose(B, ctx)
    if not only and not ctx.solo_desgaste and os.environ.get('ALB_SIN_PODA') != '1':
        from . import oculto                              # necesita mathutils: solo dentro de Blender
        oculto.poda(B, ctx)
    _agrupa(B)
    _baja_oclusor(B)
    if 'juego' in ctx.modulos:
        ctx.modulos['juego'].precision_glb()              # sin esto, a 100 m del centro el detalle se redondea a 6 cm
    print(f'[albanchez] {B.tri_count} triángulos en total, {len(ctx.props)} objetos del kit, {time.time() - t0:.1f} s')
    return B, ctx, []


def _agrupa(B, chica=2500, tope=12000):
    """Une los trozos pequeños del mismo material. Con más de 50 materiales y trozos de 48 m salían 1.072 mallas, 649 de ellas con menos
    de 200 triángulos, y en el juego manda la CPU: cada malla cuesta unos 15 µs por pase (cámara y cuatro capas de sombra). Un trozo con
    menos de `chica` triángulos se une al más cercano sin pasar de `tope` (el motor vuelve a trocear a partir de 15.000)."""
    planos = getattr(sys.modules.get('__main__'), 'MERGE_FLAT', {})      # materiales sin textura: build_map.py los funde en «flat»
    grupos = {}
    for (mat, modo, celda), q in B.buckets.items():
        if q.npoly:
            grupos.setdefault(('flat' if mat in planos else mat, modo), {}).setdefault(celda, []).append((mat, q))
    destino, antes, luego = {}, 0, 0
    for (mat, modo), celdas in grupos.items():
        L = []                                            # [triángulos, x, z, celdas]
        for celda, qs in celdas.items():
            L.append([sum(len(p) - 2 for _, q in qs for p in q.polys), celda[0], celda[1], [celda]])
        antes += len(L)
        while len(L) > 1:
            L.sort(key=lambda g: (g[0], g[3]))
            g = L[0]
            if g[0] >= chica:
                break
            cerca = [h for h in L[1:] if h[0] + g[0] <= tope] or L[1:2]
            h = min(cerca, key=lambda h: (math.hypot(h[1] - g[1], h[2] - g[2]), h[3]))
            t = g[0] + h[0]
            h[1], h[2] = (g[1] * g[0] + h[1] * h[0]) / t, (g[2] * g[0] + h[2] * h[0]) / t
            h[0] = t
            h[3] = h[3] + g[3]
            L.pop(0)
        luego += len(L)
        for g in L:
            for celda in g[3]:
                destino[(mat, modo, celda)] = g[3][0]
    nuevos = {}
    for (mat, modo, celda), q in B.buckets.items():
        if not q.npoly:
            continue
        k = (mat, modo, destino[('flat' if mat in planos else mat, modo, celda)])
        d = nuevos.get(k)
        if d is None:
            nuevos[k] = q
            q.key = k
            continue
        n = d.nverts()
        if q.nrm is not None or d.nrm is not None:
            for r in (d, q):
                if r.nrm is None:
                    r.nrm = geo.corner_normals(r.verts, r.polys, r.smooth)
            d.nrm.extend(q.nrm)
        if q.isl is not None or d.isl is not None:
            d.isl = (d.isl or [0] * d.npoly) + (q.isl or [0] * q.npoly)
        d.verts.extend(q.verts)
        d.polys.extend(tuple(i + n for i in p) for p in q.polys)
        d.uv.extend(q.uv)
        d.col.extend(q.col)
        d.smooth.extend(q.smooth)
        d.flags |= q.flags
        d.npoly += q.npoly
    B.buckets = nuevos
    print(f'[albanchez] mallas: {antes} trozos de {geo.CELL:.0f} m agrupados en {luego}')


def _despeja_borde(ctx, B):
    """Ningún tronco sobre el límite de juego: entre su bulto y la pared invisible quedaba una cuña por la que se podía atravesar la ladera."""
    if ctx.datos is None:
        return
    x0, z0, x1, z1 = ctx.datos.ZONA
    for d in [*ctx.props, *B.kitprops]:
        x, y, z = d['pos']
        if '_tree_' not in d['id'] or not (z0 < z < z1 or x0 < x < x1):
            continue
        for k, a, s in ((0, x0, -1), (0, x1, 1), (2, z0, -1), (2, z1, 1)):
            if abs(d['pos'][k] - a) < 1.4:
                n = [x, y, z]
                n[k] = a + s * 1.9
                n[1] = y + float(ctx.suelo(n[0], n[2])) - float(ctx.suelo(x, z))
                d['pos'] = [round(float(v), 3) for v in n]
                print(f"[albanchez] {d['id']} apartado del límite: {x:.1f}, {z:.1f} -> {n[0]:.1f}, {n[2]:.1f}")
                break


def _baja_oclusor(B):
    """El oclusor del horneado es una rejilla de 4 m a la cota del terreno menos 30 cm: en los bancales, la hondonada y el foso
    corta por la cuerda y asomaba hasta 4 m por encima del suelo dibujado, que se hornearía negro. Aquí se envuelve para que cada nudo
    baje hasta el suelo más hondo que haya a su alrededor (el de todos los módulos)."""
    try:
        import bake
    except ImportError:
        return
    previo = getattr(bake.add_ground_occluder, 'previo', bake.add_ground_occluder)

    def oclusor(sc, holes, *a, **k):
        ob = previo(sc, holes, *a, **k)
        if ob is None:
            return ob
        P = []
        for (mat, _, _), q in B.buckets.items():
            if mat not in base.SUELOS or not q.polys:
                continue
            v = np.array(q.verts, float).reshape(-1, 3)
            P.append(v)
            for n in (3, 4):                              # y puntos por dentro de las caras grandes
                f = np.array([p for p in q.polys if len(p) == n])
                if len(f):
                    c = v[f]
                    g_ = np.linalg.norm(c.max(1) - c.min(1), axis=1) > 2.0
                    m = c[g_].mean(1, keepdims=True)
                    P += [(c[g_] * w + m * (1 - w)).reshape(-1, 3) for w in (0, .35, .7)]
        P = np.concatenate(P)
        x0, z0 = P[:, 0].min() - 6, P[:, 2].min() - 6
        i, j = (P[:, 0] - x0).astype(int), (P[:, 2] - z0).astype(int)
        R = np.full((i.max() + 8, j.max() + 8), np.inf)
        np.minimum.at(R, (i, j), P[:, 1])
        co = np.empty(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        for t in co:
            u, w = int(math.floor(t[0] - x0)), int(math.floor(-t[1] - z0))
            r = R[max(0, u - 5):max(0, u + 6), max(0, w - 5):max(0, w + 6)]
            if r.size and np.isfinite(r.min()):
                t[2] = min(t[2], r.min() - .30)
        ob.data.vertices.foreach_set('co', co.ravel())
        ob.data.update()
        return ob
    oclusor.previo = previo
    bake.add_ground_occluder = oclusor


# ------------------------------------------------------------------------------------------ horneado en cuesta
# bake.py, lmpack.py y wearmask.py suponen suelo llano en y = 0. Se adaptan desde aquí, sin tocarlos.
_ctx = None
_MATS = []                # material de cada objeto 'lm', en el orden en que bake.unwrap los pasa a lmpack.pack


def _importancia(cen, mat):
    """Densidad relativa de lightmap por cara. cen en Blender (x, −z, y)."""
    x, z, y = cen[:, 0], -cen[:, 1], cen[:, 2]
    h = y - _ctx.suelo(x, z)
    imp = np.ones(len(cen))
    imp[h > 4.5] = 0.6
    if mat in ('alb_teja', 'terrace', 'roof_tiles'):
        imp[:] = 0.35
    elif mat in ('alb_tierra', 'alb_bancal', 'dirt'):
        imp[:] = 0.4
    p = LY.PLAY
    fuera = (x < p['x0'] - 3) | (x > p['x1'] + 3) | (z < p['z0'] - 3) | (z > p['z1'] + 3)
    imp[fuera] = np.minimum(imp[fuera], 0.2)
    oc = getattr(_ctx, 'lm_oculto', None)                 # lo que no se ve desde ningún sitio no gasta atlas (oculto.py)
    if oc:
        from .oculto import _llave
        for i in range(len(cen)):
            k = _llave(x[i], y[i], z[i])
            if any((k[0] + a, k[1] + c, k[2] + d) in oc for a in (0, -1, 1) for c in (0, -1, 1) for d in (0, -1, 1)):
                imp[i] = min(imp[i], 0.15)
    return imp


def _instala_ganchos():
    import bpy
    import bake
    import lmpack
    islas0, pack0, unwrap0 = lmpack.islands_of, lmpack.pack, bake.unwrap

    def parches(co, ls, lt, lvi, nrm, max_tile=14.0, skip=None):
        """Suelo: parches cuadrados proyectados en planta (un campo de alturas nunca se pisa a sí mismo)."""
        g = {}
        for f in range(len(ls)):
            if skip is not None and skip[f]:
                continue
            c = co[lvi[ls[f]:ls[f] + lt[f]]].mean(0)
            g.setdefault((int(c[0] // 12.0), int(c[1] // 12.0)), []).append(f)
        u, v = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
        return [(fs, u, v) for fs in g.values()]

    def pack(objs, size, margin=3, min_tex=3):
        orden = iter(list(_MATS))                       # islands_of se llama una vez por objeto y en orden
        lmpack.islands_of = lambda *a, **k: (parches if next(orden, '') in base.SUELOS else islas0)(*a, **k)
        for od, mat in zip(objs, _MATS):
            tot = np.add.reduceat(od['co'][od['lvi']], od['ls']) / od['lt'][:, None]
            od['imp'] = _importancia(tot, mat)
        try:
            return pack0(objs, size, margin, min_tex)
        finally:
            lmpack.islands_of = islas0

    def unwrap(lm_objs, cfg, play=None):
        _MATS[:] = [o['mat'] for o in lm_objs]
        return unwrap0(lm_objs, cfg, play)

    def oclusor(sc, holes, y=-0.04, ext=160.0):
        """Tapa la luz que entraría por debajo: el terreno, 30 cm más abajo."""
        xs, zs = np.arange(-ext, ext + 0.1, 4.0), np.arange(-ext - 40, ext + 40.1, 4.0)
        X, Z = np.meshgrid(xs, zs)
        v = np.stack([X, -Z, _ctx.suelo(X, Z) - 0.3], -1).reshape(-1, 3).tolist()
        w = len(xs)
        f = [(r * w + c, r * w + w + c, r * w + w + c + 1, r * w + c + 1) for r in range(len(zs) - 1) for c in range(w - 1)]
        me = bpy.data.meshes.new('kit_ground_occluder')
        me.from_pydata(v, [], f)
        m = bpy.data.materials.new('bake_ground_dark')
        m.use_nodes = True
        m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.12, 0.11, 0.1, 1)
        me.materials.append(m)
        ob = bpy.data.objects.new('kit_ground_occluder', me)
        sc.collection.objects.link(ob)
        return ob

    cada0 = bake.bake_pass_each

    def cada(objs, direct, indirect, target, samples):
        """La luz por vértice, por tandas. Dos motivos: con más de mil celdas, una sesión de Cycles por objeto eran 20 minutos con la gráfica
        cogida y parada; y tomada justo en la esquina, una persiana o un cierre metidos en su hueco salían negros, porque sus cuatro esquinas
        tocan la jamba. Aquí se hornea una copia de cada cara encogida hacia su centro y separada 2 mm, que no proyecta sombra, y luego se
        promedian las esquinas que comparten punto y normal."""
        if target != 'VERTEX_COLORS' or len(objs) < 8:
            return cada0(objs, direct, indirect, target, samples)
        t, tanda, n = time.time(), [], 0
        for ob in objs:
            tanda.append(ob)
            n += len(ob.data.loops)
            if n > 400000:
                _tanda(tanda, direct, indirect, target, samples)
                tanda, n = [], 0
        if tanda:
            _tanda(tanda, direct, indirect, target, samples)
        print(f'[albanchez] luz por vértice {"directa" if direct else "rebotada"}: {len(objs)} objetos en {time.time() - t:.0f} s')
        return time.time() - t

    def _tanda(objs, *a):
        P, N, ini, cortes, m0 = [], [], [], [0], 0
        for ob in objs:
            me = ob.data
            nl, np_ = len(me.loops), len(me.polygons)
            co, vi, nor = np.empty(len(me.vertices) * 3), np.empty(nl, np.int32), np.empty(nl * 3)
            me.vertices.foreach_get('co', co)
            me.loops.foreach_get('vertex_index', vi)
            me.corner_normals.foreach_get('vector', nor)
            ls = np.empty(np_, np.int32)
            me.polygons.foreach_get('loop_start', ls)
            M = np.array(ob.matrix_world)
            P.append(co.reshape(-1, 3)[vi] @ M[:3, :3].T + M[:3, 3])
            N.append(nor.reshape(-1, 3) @ M[:3, :3].T)
            ini.append(ls + m0)
            m0 += nl
            cortes.append(m0)
        P, N, ini = (np.concatenate(q) for q in (P, N, ini))
        assert (np.diff(ini) > 0).all(), 'caras desordenadas'
        cuantas = np.diff(np.append(ini, m0))
        cara = np.repeat(np.arange(len(ini)), cuantas)
        cen = np.add.reduceat(P, ini, 0)[cara] / cuantas[cara][:, None]
        d = cen - P
        L = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        k = np.minimum(.35, .20 / L)[:, None]
        nuevo = bpy.data.meshes.new('luz_vertice')
        nuevo.vertices.add(m0)
        nuevo.vertices.foreach_set('co', (P + d * k + N * .002).ravel())
        nuevo.loops.add(m0)
        nuevo.loops.foreach_set('vertex_index', np.arange(m0, dtype=np.int32))
        nuevo.polygons.add(len(ini))
        nuevo.polygons.foreach_set('loop_start', ini.astype(np.int32))
        blanco = bpy.data.materials.get('luz_blanca') or bpy.data.materials.new('luz_blanca')     # los del mapa multiplican por el color de vértice: sin él, negro
        blanco.use_nodes = True
        nuevo.materials.append(blanco)
        nuevo.update(calc_edges=True)
        nuevo.normals_split_custom_set(N.tolist())
        nuevo.color_attributes.active_color = nuevo.color_attributes.new('_bake', 'FLOAT_COLOR', 'CORNER')
        j = bpy.data.objects.new('luz_vertice', nuevo)
        bpy.context.scene.collection.objects.link(j)
        for q in ('diffuse', 'glossy', 'transmission', 'shadow', 'volume_scatter'):
            setattr(j, f'visible_{q}', False)
        try:
            bake.bake_pass([j], *a)
            col = np.empty(m0 * 4, np.float32)
            nuevo.color_attributes['_bake'].data.foreach_get('color', col)
        finally:
            bpy.data.objects.remove(j, do_unlink=True)
            bpy.data.meshes.remove(nuevo)
        col = col.reshape(-1, 4)
        _, g = np.unique(np.concatenate([np.round(P * 1000), np.round(N * 20)], 1).astype(np.int64), axis=0, return_inverse=True)
        g = g.ravel()
        cuenta = np.bincount(g)
        col = np.stack([np.bincount(g, col[:, q]) / cuenta for q in range(4)], 1)[g].astype(np.float32)
        for ob, i0, i1 in zip(objs, cortes, cortes[1:]):
            ob.data.color_attributes['_bake'].data.foreach_set('color', col[i0:i1].ravel())

    suaviza0 = bake.suaviza

    def suaviza(me, e, *a, **k):
        """Luz por vértice con el color templado. En un canto de pocos centímetros un solo rebote (una puerta pintada, el cielo del fondo del
        portal) teñía la cara entera de azul, rosa o magenta; el lightmap de al lado reparte ese tinte en muchos téxeles. Se conserva la luma."""
        e = np.maximum(np.asarray(suaviza0(me, e, *a, **k), float), 0)
        Y, M = e @ np.array([.2126, .7152, .0722]), e.max(1)
        s_ = (M - e.min(1)) / np.maximum(M, 1e-9)
        t = np.where(s_ > .16, .16 + (s_ - .16) * .30, s_)
        k_ = np.where(s_ > 1e-6, t / np.maximum(s_, 1e-6), 1.0)[:, None]
        r = Y[:, None] + (e - Y[:, None]) * k_
        return r * (Y / np.maximum(r @ np.array([.2126, .7152, .0722]), 1e-9))[:, None]

    lmpack.pack, bake.unwrap, bake.add_ground_occluder, bake.bake_pass_each, bake.suaviza = pack, unwrap, oclusor, cada, suaviza


try:
    _instala_ganchos()
except ImportError:                # Python del sistema: solo se genera la geometría
    pass
try:                               # make_wear.py: altura real del terreno en vez de zonas rectangulares
    import wearmask

    def _suelo_desgaste(zonas):
        d = _datos()
        f = d.altura if d else _suelo_mdt
        return lambda x, z: np.asarray(f(x, z), np.float32)
    wearmask.ground_y_fn = _suelo_desgaste
except ImportError:
    pass
