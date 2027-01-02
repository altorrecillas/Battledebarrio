"""Mapas de la costa: junta los módulos de cada mapa (contrato en docs/maps/miami_platja/CONTRATO.md).

  gpu.sh blender -P tools/world/blender/build_map.py -- --map mp_corte_noche --level lvl_costa.level --bake none
         [--only terreno,esfera,…] --out <carpeta>

El mapa sale de --map: su ficha (centro, giro, caja, módulos, momento) está en lvl_costa/__init__.py. Cada módulo es un
archivo de esta carpeta con construir(B, ctx) y, si hace falta, RESERVA y ZONAS_SUELO. El que no exista todavía se salta;
el que falla se salta con un aviso (COSTA_ESTRICTO=1: para en el error).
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

from . import base, ficha
from . import datos as D

geo.CELL = 48.0           # trozos de 48 m: buen equilibrio entre descarte por cámara y llamadas de dibujo

F = ficha()
BACKDROP = ('mp_fondo_cerca', 'mp_fondo_lejos')          # en modo 'nb' son horizonte: ni colisión, ni navmesh, ni sombra
BORRADOR = os.environ.get('BDB_BORRADOR') or os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte/borrador')

# materiales nuevos: los da matlib_mp_*.py cuando existe; mientras tanto, superficie para pasos e impactos y color medio para hornear
_MP = {   # id: (superficie, color medio lineal)
    'mp_asfalto_viejo': ('asphalt', (.27, .26, .24)), 'mp_asfalto_parche': ('asphalt', (.105, .105, .108)), 'mp_rojo': ('concrete', (.39, .10, .07)),
    'mp_losa': ('tile', (.58, .55, .50)), 'mp_panot': ('tile', (.56, .52, .45)), 'mp_rosada': ('tile', (.62, .39, .32)), 'mp_bordillo': ('concrete', (.45, .43, .39)),
    'mp_tierra': ('dirt', (.62, .50, .30)), 'mp_pintura': ('asphalt', (.70, .69, .66)), 'mp_enfoscado': ('plaster', (.60, .58, .54)), 'mp_hormigon': ('concrete', (.42, .40, .37)),
    'mp_ladrillo': ('brick', (.36, .16, .10)), 'mp_piedra': ('concrete', (.46, .34, .19)), 'mp_azulejo': ('tile', (.62, .60, .56)), 'mp_terrazo': ('tile', (.50, .46, .40)),
    'mp_metal_pintado': ('metal', (.60, .60, .60)), 'mp_lona': ('fabric', (.70, .66, .58)), 'mp_madera': ('wood', (.22, .13, .07)), 'mp_rotulos': ('metal', (.40, .38, .35)),
    'mp_calcas': ('concrete', (.25, .24, .22)), 'mp_fondo_cerca': ('dirt', (.17, .17, .11)), 'mp_fondo_lejos': ('dirt', (.12, .14, .10)),
}


_FASE2 = {}


def _materiales():
    """Suma a matlib lo que declaren matlib_mp_*.py y, para el horno, el color medio de los manifiestos del borrador."""
    for m in ('matlib_mp_suelos', 'matlib_mp_muros') + (('matlib_mp_barrio_norte', 'matlib_mp_barrio_sur') if F.id == 'mp_jaen' else ()):
        try:
            x = importlib.import_module(m)
        except ModuleNotFoundError as e:
            if e.name != m:
                raise
            continue
        except Exception as e:
            print(f'[costa] {m} no se puede leer todavía: {e}')
            continue
        for k, v in getattr(x, 'MATERIALS', {}).items():
            matlib.MATERIALS.setdefault(k, v)
        for k, v in getattr(x, 'FLAT', {}).items():
            matlib.FLAT.setdefault(k, v)
    for k, (_, c) in _MP.items():
        matlib.FLAT.setdefault(k, c)
    hechos = {}
    if F.id == 'mp_jaen':                                                       # los del barrio, ya publicados: superficie, color medio y si se pisan salen de materials.json, no del borrador
        pub = json.load(open(os.path.join(base.RAIZ, 'public', 'assets', 'env', 'textures', 'materials.json')))
        hechos = {k: v for k, v in pub.get('materials', pub).items() if k.startswith('mp_') and isinstance(v, dict) and v.get('fase2')}
    for k, v in {**hechos, **_manifiestos('textures', 'materials', 'materials')}.items():
        if isinstance(v, dict) and v.get('avg'):
            matlib.FLAT[k] = tuple(v['avg'][:3])
        if isinstance(v, dict) and v.get('fase2'):                              # texturas/fase2.py: la superficie, en su ficha
            _FASE2[k] = v.get('surface', 'concrete')
        if isinstance(v, dict) and v.get('ground'):
            base.SUELOS.add(k)
    for k, v in matlib.MATERIALS.items():
        if v.get('ground') and k.startswith('mp_'):
            base.SUELOS.add(k)


def _manifiestos(carpeta, nombre, clave):
    """Lo que añade cada equipo en el borrador: assets/env/<carpeta>/<nombre>.mas.<equipo>.json, fundido por orden alfabético."""
    d, out = os.path.join(BORRADOR, 'assets', 'env', carpeta), {}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else ():
        if f.startswith(nombre + '.mas.') and f.endswith('.json'):
            try:
                j = json.load(open(os.path.join(d, f)))
                out.update(j.get(clave, j))
            except (ValueError, OSError) as e:
                print(f'[costa] {f} no se puede leer todavía: {e}')
    return out


_materiales()
SURFACE = {k: v.get('surface', 'concrete') for k, v in matlib.MATERIALS.items()} | {
    'iron': 'metal', 'paint': 'metal', 'plastic': 'plastic', 'glass': 'glass', 'flat': 'metal'}
for _k, (_s, _) in _MP.items():
    SURFACE.setdefault(_k, _s)
SURFACE.update(_FASE2)


class Ctx:
    """Lo que comparten los módulos."""

    def __init__(self, kit):
        self.ficha, self.momento, self.datos = F, F.momento, D
        self.noche = F.momento == 'noche'
        self.kit = kit
        self.props, self.cover, self.lights, self.rooms, self.markers, self.facades = [], [], [], [], [], []
        self.closed_shutters = []                       # (lo piden algunas piezas de lvl/building.py)
        self.audio = dict(emitters=[], indoor=[])
        self.reserva, self.zonas_suelo, self.modulos = {}, [], {}
        self._faltan = set()

    # suelo terminado del juego en (x, z): escalar o arrays
    def suelo(self, x, z):
        return D.altura(x, z)

    def reservada(self, parte):
        """Módulo que dibuja esa parte del Catastro ('6720203CF2462S_part3'), o None si le toca a entorno.py."""
        return self.reserva.get(parte)

    def en_caja(self, x, z, margen=0.0):
        x0, z0, x1, z1 = F.caja
        return x0 - margen <= x <= x1 + margen and z0 - margen <= z <= z1 + margen

    def prop(self, pid, x, z, yaw=0.0, y=None, dy=0.0, escala=1.0, apoyo=None, suelo=None, **kw):
        """Objeto del kit (public/assets/env/props y el borrador) apoyado en el suelo. yaw 0 = su frente mira al sur (+z).

        apoyo=(largo, ancho): distancia entre apoyos a lo largo y a lo ancho; el objeto se inclina con la cuesta y toca el
        suelo con los cuatro (coches: batalla y vía, p. ej. (2.5, 1.45)). Sin él queda a plomo, como una maceta o una farola.
        suelo: función (x, z) → cota para esos cuatro apoyos; por defecto, la de datos.py."""
        cota = suelo or self.suelo
        if pid not in self.kit:
            if pid not in self._faltan:
                self._faltan.add(pid)
                print(f'[costa] el kit todavía no tiene «{pid}»: se deja su sitio vacío')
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

    def fondo(self, B, V, T, mat='mp_fondo_cerca', uvs=None, tinte=(1, 1, 1, 1), suave=True):
        """Malla de horizonte (V puntos 3D, T triángulos; uvs en metros, en planta si no se dan): solo se ve."""
        if mat not in BACKDROP:
            raise ValueError(f'{mat} no es de horizonte: usa uno de {BACKDROP}')
        base.malla(B, mat, V, T, uvs or [(p[0], -p[2]) for p in V], tinte, 'nb', suave)

    def luz(self, x, y, z, color=(1.0, .72, .42), intensidad=8.0, radio=9.0, solo_noche=True, en_vivo=False, **kw):
        """Luz puntual (docs/assets/WORLD.md: candelas, alcance en metros). Por defecto solo existe para el horno (rebote=True);
        en_vivo=True la enciende además en el juego: hay 12 en total por mapa. De día no se pone, salvo solo_noche=False."""
        if solo_noche and not self.noche:
            return None
        d = dict(p=[round(x, 3), round(y, 3), round(z, 3)], color=[round(c, 4) for c in color], intensity=round(intensidad, 3), distance=round(radio, 2))
        if not en_vivo:
            d['rebote'] = d['horno'] = True
        d.update(kw)
        self.lights.append(d)
        return d

    def sonido(self, nombre, x, y, z, volumen=1.0, radio=None):
        self.audio['emitters'].append(dict(sound=nombre, p=[round(x, 2), round(y, 2), round(z, 2)], volume=volumen, radius=radio))

    # compatibilidad con las piezas de Calle del Sol
    add_prop = _CDS.Ctx.add_prop

    def next_sign(self, rng):
        return -1

    def surface_of(self, mat):
        return SURFACE.get(mat, 'concrete')


# ------------------------------------------------------------------------------------------ lo que lee build_map.py
class LY:
    NAME = F.nombre
    PLAY = dict(x0=F.caja[0], z0=F.caja[1], x1=F.caja[2], z1=F.caja[3])
    if F.poligono:                                         # contorno jugable que no es una caja: la caja lo contiene
        PLAY = dict(x0=min(p[0] for p in F.poligono), z0=min(p[1] for p in F.poligono), x1=max(p[0] for p in F.poligono), z1=max(p[1] for p in F.poligono), poly=[list(p) for p in F.poligono])
    MINIMAP_BOUNDS = tuple(F.minimapa)
    GROUND_HOLES = []
    MENU_CAMERAS = []
    _salidas = None

    @classmethod
    def spawns(cls):
        return cls._salidas

    @staticmethod
    def ground_zones():
        return []


def altura(x, z):
    """Cota del suelo terminado: la usa lightgrid.py."""
    return D.altura(x, z)


def _salidas_provisionales(ctx):
    """Mientras juego.py no las ponga: cuatro por bando en los extremos del eje z y ocho repartidas."""
    x0, z0, x1, z1 = F.caja
    sp = lambda x, z, yaw: dict(p=[round(x, 2), round(float(ctx.suelo(x, z)), 3), round(z, 2)], yaw=yaw)  # noqa: E731
    X = [x0 + (x1 - x0) * k for k in (.2, .4, .6, .8)]
    return dict(A=[sp(x, z0 + 4, math.pi) for x in X], B=[sp(x, z1 - 4, 0.0) for x in X],
                FFA=[sp(x, z0 + (z1 - z0) * k, 0.0) for x in X for k in (.35, .65)])


def build(only=None):
    t0 = time.time()
    B = Builder()
    B.kit = {**_CDS.load_kit(base.RAIZ), **_manifiestos('props', 'props_manifest', 'props')}
    ctx = Ctx(B.kit)
    ctx.solo_desgaste = os.path.basename(sys.argv[0]) == 'make_wear.py'      # Python del sistema: solo cuentan los rasgos de B.wear
    estricto = os.environ.get('COSTA_ESTRICTO') == '1'
    aqui = os.path.dirname(os.path.abspath(__file__))
    pendientes = [n for n in F.modulos if not os.path.exists(os.path.join(aqui, n + '.py'))]
    if pendientes:
        print(f'[costa] módulos que aún no existen: {", ".join(pendientes)}')
    for n in F.modulos:             # todos los que existan, aunque no se dibujen: sus reservas valen siempre
        if n in pendientes:
            continue
        try:
            m = ctx.modulos[n] = importlib.import_module('lvl_costa.' + n)
            ctx.reserva.update({p: n for p in getattr(m, 'RESERVA', ())})
            ctx.zonas_suelo += [dict(z, modulo=n) for z in getattr(m, 'ZONAS_SUELO', ())]
        except Exception:
            print(f'[costa] el módulo {n} no se puede cargar:')
            traceback.print_exc()
            if estricto:
                raise
    sueltos = [n for n in (only or ()) if n not in F.modulos]        # módulos de prueba o de otro mapa: --only prueba
    for n in sueltos:
        ctx.modulos[n] = importlib.import_module('lvl_costa.' + n)
    for n in [n for n in F.modulos if n in ctx.modulos] + sueltos:
        if only and n not in only or ctx.solo_desgaste and n == 'juego' or not hasattr(ctx.modulos[n], 'construir'):
            continue
        t, tri = time.time(), B.tri_count
        try:
            ctx.modulos[n].construir(B, ctx)
            print(f'[costa] {n}: {B.tri_count - tri} triángulos en {time.time() - t:.1f} s')
        except Exception:
            print(f'[costa] el módulo {n} ha fallado:')
            traceback.print_exc()
            if estricto:
                raise
    for kp in B.kitprops:
        ctx.add_prop('kit', kp['pos'], kp['yaw'], round(kp['scale'], 3), id=kp['id'],
                     **{k: v for k, v in kp.items() if k not in ('id', 'pos', 'yaw', 'scale')})
    LY._salidas = getattr(ctx, 'salidas', None) or _salidas_provisionales(ctx)
    cx, cz = (F.caja[0] + F.caja[2]) / 2, (F.caja[1] + F.caja[3]) / 2
    LY.MENU_CAMERAS = getattr(ctx, 'camaras_menu', None) or [
        dict(frm=[cx + 12, float(ctx.suelo(cx + 12, cz + 14)) + 2.2, cz + 14], to=[cx + 6, float(ctx.suelo(cx + 6, cz + 12)) + 2.2, cz + 12],
             target=[cx - 6, float(ctx.suelo(cx, cz)) + 2.5, cz - 8])]
    if not B.probes:
        B.probes = [(cx, float(ctx.suelo(cx, cz)) + 1.6, cz)]
    for L in ctx.lights:                                   # las que se hornean (directa y rebote) no salen al JSON
        if L.get('horno'):
            L.setdefault('rebote', True)
    if F.id == 'mp_jaen':                                  # charcos y suelo mojado: las pisadas y las balas que caen dentro suenan a agua (src/audio/EventRouter.js)
        ch = [(w['p'][0], w['y'] if w.get('y') is not None else ctx.suelo(*w['p']), w['p'][1], *w['r'], w.get('yaw', 0.0), w['k']) for w in B.wear if w['t'] == 'wet' and w['k'] >= .3]
        ctx.extra = {**(getattr(ctx, 'extra', None) or {}), 'charcos': [[round(float(v), 2) for v in c] for c in ch]}
    global _ctx
    _ctx = ctx
    if F.id == 'mp_jaen' and 'ja_suelo' in ctx.modulos:
        ctx.modulos['ja_suelo'].hunde_juntas(B)
        ctx.modulos['ja_suelo'].iguala_juntas(B)
    _cambia(B)
    _agrupa(B, 3200 if F.trazado else 2500)
    _baja_oclusor(B)
    print(f'[costa] {F.id}: {B.tri_count} triángulos en total, {len(ctx.props)} objetos del kit, {time.time() - t0:.1f} s')
    return B, ctx, []


def _cambia(B):
    """Lo que diga `cambia` en la ficha del mapa: {material: (otro que pesa menos, 'color', 'luz' o de 0 a 1)}. El tinte se corrige para que
    quede el mismo color medio, solo la misma luminancia, o a medio camino (la teja: ni naranja viva ni, de noche, violeta). Así bajan megas y mallas sin tocar cada módulo; donde falte el nuevo, se deja el viejo."""
    if not F.cambia:
        return
    luma, hechos = (.2126, .7152, .0722), {}
    pub = json.load(open(os.path.join(base.RAIZ, 'public', 'assets', 'env', 'textures', 'materials.json')))
    pub = pub.get('materials', pub)
    for (mat, modo, celda) in [k for k in B.buckets if k[0] in F.cambia]:
        otro, como = F.cambia[mat]
        if F.id == 'mp_calas' and pub.get(otro, {}).get('avg'):               # ya publicado: su color medio está en la ficha y no hace falta el borrador de la plaza
            n = pub[otro]['avg']
        elif otro in matlib.FLAT:
            n = matlib.FLAT[otro]
        else:
            continue
        a = pub.get(mat, {}).get('avg') or matlib.FLAT.get(mat)
        if not a:
            continue
        l = sum(x * y for x, y in zip(a, luma)) / sum(x * y for x, y in zip(n, luma))
        m = {'color': 1.0, 'luz': 0.0}.get(como, como)
        k = [(x / y) ** m * l ** (1 - m) for x, y in zip(a, n)]
        q = B.buckets.pop((mat, modo, celda))
        c = np.array(q.col, float).reshape(-1, 4)
        c[:, :3] *= k
        q.col = c.ravel().tolist()
        d = B.bucket(otro, modo, celda)
        hechos[mat] = hechos.get(mat, 0) + sum(len(p) - 2 for p in q.polys)
        _junta(d, q)
    if hechos:
        print('[costa] cambiados: ' + ', '.join(f'{m} → {F.cambia[m][0]} ({t})' for m, t in sorted(hechos.items())))


def _junta(d, q):
    """Añade el cubo q al d."""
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
        _junta(d, q)
    B.buckets = nuevos
    print(f'[costa] mallas: {antes} trozos de {geo.CELL:.0f} m agrupados en {luego}')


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
SIN_DETALLE = {'mp_teja': .35, 'mp_rasilla': .35, 'roof_tiles': .35, 'terrace': .35, 'mp_tierra': .88}       # densidad relativa de lightmap


def _importancia(cen, mat):
    """Densidad relativa de lightmap por cara. cen en Blender (x, −z, y)."""
    x, z, y = cen[:, 0], -cen[:, 1], cen[:, 2]
    h = y - _ctx.suelo(x, z)
    imp = np.ones(len(cen))
    imp[h > 4.5] = 0.6
    imp *= SIN_DETALLE.get(mat, 1.0)
    p = LY.PLAY
    d = np.maximum.reduce([p['x0'] - x, x - p['x1'], p['z0'] - z, z - p['z1'], np.zeros(len(x))])       # metros fuera de la caja
    imp[d > 2] = np.minimum(imp[d > 2], 0.35)
    imp[d > 25] = np.minimum(imp[d > 25], 0.12)
    return imp


def _instala_ganchos():
    import bpy
    import bake
    import lmpack
    islas0, pack0, unwrap0 = lmpack.islands_of, lmpack.pack, bake.unwrap

    def parches(co, ls, lt, lvi, nrm, max_tile=14.0, skip=None):
        """Suelo: parches cuadrados proyectados en planta (un campo de alturas nunca se pisa a sí mismo)."""
        g, de_pie = {}, []
        if F.id == 'mp_jaen' and len(ls):                  # un zócalo de terrazo o el canto de una losa son «suelo» pero están de pie: en planta se quedan en una raya de un téxel (salían negros). Esos, como las paredes
            n = np.abs(nrm[:, 2]) / np.maximum(np.linalg.norm(nrm, axis=1), 1e-12) < .30
            if n.any():
                de_pie = islas(co, ls, lt, lvi, nrm, max_tile, ~n if skip is None else ~n | np.asarray(skip, bool))
                skip = n if skip is None else n | np.asarray(skip, bool)
                parches.de_pie = getattr(parches, 'de_pie', 0) + int(n.sum())
        for f in range(len(ls)):
            if skip is not None and skip[f]:
                continue
            c = co[lvi[ls[f]:ls[f] + lt[f]]].mean(0)
            g.setdefault((int(c[0] // 12.0), int(c[1] // 12.0)), []).append(f)
        u, v = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
        # una calle que corre pegada a la raya de la cuadrícula dejaba triángulos sueltos en el parche de al lado: islas de tres téxeles que
        # el filtro de ruido oscurece. Los parches de menos de 14 m² se cosen al vecino con el que más vértices comparten
        pl = lambda f: co[lvi[ls[f]:ls[f] + lt[f]]][:, :2]  # noqa: E731
        sup = lambda q: abs(sum(q[i, 0] * q[i - 1, 1] - q[i - 1, 0] * q[i, 1] for i in range(len(q)))) / 2  # noqa: E731
        info = {}
        for k, fs in g.items():
            P = [pl(f) for f in fs]
            T = np.concatenate(P)
            info[k] = [sum(map(sup, P)), set(map(tuple, np.round(T * 100).astype(int).tolist())), T.min(0), T.max(0)]
        for k in sorted(g, key=lambda k: info[k][0]) if F.id == 'mp_jaen' else ():
            if info[k][0] > 14.0:
                continue
            mejor = None
            for d in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                q = (k[0] + d[0], k[1] + d[1])
                if q not in g:
                    continue
                n = len(info[k][1] & info[q][1])
                caja = np.maximum(info[k][3], info[q][3]) - np.minimum(info[k][2], info[q][2])
                if n and caja.max() < 19 and (mejor is None or n > mejor[0]):
                    mejor = (n, q)
            if mejor:
                q = mejor[1]
                g[q] += g.pop(k)
                a, c = info.pop(k), info[q]
                info[q] = [a[0] + c[0], a[1] | c[1], np.minimum(a[2], c[2]), np.maximum(a[3], c[3])]
        return [(fs, u, v) for fs in g.values()] + list(de_pie)

    def islas(co, ls, lt, lvi, nrm, max_tile=14.0, skip=None):
        """islands_of agrupa las caras por normal y plano REDONDEADOS: dos triángulos del mismo muro que caían a un lado y otro del redondeo acababan en islas
        distintas, con una costura de luz entre ellos. Aquí los grupos vecinos que son el mismo plano se igualan antes (solo en los mapas enteros: la prueba de corte no cambia)."""
        if F.id not in ('mp_plaza', 'mp_calas', 'mp_jaen') or not len(ls):
            return islas0(co, ls, lt, lvi, nrm, max_tile, skip)
        cen = np.add.reduceat(co[lvi], ls) / lt[:, None]
        n = nrm / np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)[:, None]
        d = (n * cen).sum(1)
        k = np.concatenate([np.round(n * 24), np.round(d / .02)[:, None]], 1).astype(np.int64)
        U, prim, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
        inv, ind = inv.ravel(), {tuple(q): i for i, q in enumerate(U.tolist())}
        padre = list(range(len(U)))

        def raiz(i):
            while padre[i] != i:
                padre[i] = padre[padre[i]]
                i = padre[i]
            return i
        vec = [(a, b_, c, e) for a in (-1, 0, 1) for b_ in (-1, 0, 1) for c in (-1, 0, 1) for e in (-1, 0, 1) if (a, b_, c, e) > (0, 0, 0, 0)]
        for i, q in enumerate(U.tolist()):
            fi = prim[i]
            for v in vec:
                j = ind.get((q[0] + v[0], q[1] + v[1], q[2] + v[2], q[3] + v[3]))
                if j is not None and n[fi] @ n[prim[j]] > .99998 and abs(n[fi] @ (cen[prim[j]] - cen[fi])) < .003:
                    padre[raiz(j)] = raiz(i)
        rep = np.array([prim[raiz(i)] for i in range(len(U))])[inv]
        n2 = nrm.copy()
        cambian = rep != prim[inv]
        n2[:] = nrm[rep]
        # el plano se calcula con el centro de cada cara: se lleva al del representante moviendo una copia de los vértices de las caras que cambian
        c2 = co[lvi].copy()
        car = np.repeat(np.arange(len(ls)), lt)
        nn = n[rep]
        falta = ((cen[rep] - cen) * nn).sum(1)
        c2 += (nn * falta[:, None])[car]
        islas.unidas = getattr(islas, 'unidas', 0) + int(cambian.sum())
        return islas0(c2, ls, lt, np.arange(len(lvi)), n2, max_tile, skip)

    def pack(objs, size, margin=3, min_tex=3):
        orden = iter(list(_MATS))                       # islands_of se llama una vez por objeto y en orden
        lmpack.islands_of = lambda *a, **k: (parches if next(orden, '') in base.SUELOS else islas)(*a, **k)
        for od, mat in zip(objs, _MATS):
            tot = np.add.reduceat(od['co'][od['lvi']], od['ls']) / od['lt'][:, None]
            od['imp'] = _importancia(tot, mat)
        try:
            return pack0(objs, size, margin, min_tex)
        finally:
            lmpack.islands_of = islas0
            print(f'[costa] islas del mapa de luz: {getattr(islas, "unidas", 0)} caras devueltas a su plano')

    def unwrap(lm_objs, cfg, play=None):
        _MATS[:] = [o['mat'] for o in lm_objs]
        return unwrap0(lm_objs, cfg, play)

    def _bajo_tierra(x0, z0, x1, z1):
        """Las calas tienen cortados y fosos de escalera: una rejilla de 4 m los cruzaba por encima y dejaba los peldaños a oscuras. Nudos cada metro, a la cota
        más baja que tiene la hoja del terreno en metro y cuarto a la redonda."""
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        from . import cl_terreno
        h = cl_terreno.hoja()
        arbol, abajo = BVHTree.FromPolygons(h.V.tolist(), h.T.tolist()), Vector((0, -1, 0))
        xs, zs = np.arange(x0, x1 + .01, .5), np.arange(z0, z1 + .01, .5)
        X, Z = np.meshgrid(xs, zs)
        Y = np.array(_ctx.suelo(X, Z), float)
        for i, z in enumerate(zs.tolist()):
            for j, x in enumerate(xs.tolist()):
                q = arbol.ray_cast(Vector((x, 60, z)), abajo, 90)[0]
                if q is not None and q.y < Y[i, j]:
                    Y[i, j] = q.y
        for eje in (0, 1):
            A = np.pad(Y, [(3, 3) if k == eje else (0, 0) for k in (0, 1)], mode='edge')
            Y = np.min([np.roll(A, -k, eje) for k in range(7)], 0)[tuple(slice(0, Y.shape[k]) for k in (0, 1))]
        return xs[::2], zs[::2], Y[::2, ::2]

    def oclusor(sc, holes, y=-0.04, ext=160.0):
        """Tapa la luz que entraría por debajo: el terreno, 30 cm más abajo."""
        x0, z0, x1, z1 = F.caja
        xs, zs = np.arange(x0 - 70, x1 + 70.1, 4.0), np.arange(z0 - 70, z1 + 70.1, 4.0)
        if F.id == 'mp_calas':
            xs, zs, Y = _bajo_tierra(x0 - 70, z0 - 70, x1 + 70, z1 + 70)
            X, Z = np.meshgrid(xs, zs)
        elif F.id == 'mp_jaen':                            # el bar y el taller tienen el piso más bajo que la calle: nudos cada metro y, dentro de cada local, la cota de su piso
            from . import ja_juego, ja_plano
            xs, zs = np.arange(x0 - 70, x1 + 70.1, 1.0), np.arange(z0 - 70, z1 + 70.1, 1.0)
            X, Z = np.meshgrid(xs, zs)
            Y = np.array(_ctx.suelo(X, Z), float)
            for id_, n in ja_juego.INTERIORES.items():
                q = ja_plano.de_tipo('sala', nombre=n)[0]['poli']
                m = np.any([ja_plano.dentro(q, X + i, Z + j) for i in (-1.2, 0, 1.2) for j in (-1.2, 0, 1.2)], 0)
                Y[m] = np.minimum(Y[m], ja_juego._piso(_ctx, id_))
        else:
            X, Z = np.meshgrid(xs, zs)
            Y = _ctx.suelo(X, Z)
        v = np.stack([X, -Z, Y - 0.3], -1).reshape(-1, 3).tolist()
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
        print(f'[costa] luz por vértice {"directa" if direct else "rebotada"}: {len(objs)} objetos en {time.time() - t:.0f} s')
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
        if F.id == 'mp_jaen':                              # cara larga y estrecha con cantoneras o filetes (un rótulo, un pilar): 20 cm en diagonal no la sacaban de debajo de ellos y quedaba negra. Al menos 5 cm hacia dentro desde cada borde
            sig = np.arange(m0) + 1
            sig[ini + cuantas - 1] = ini
            borde = np.add.reduceat(np.linalg.norm(P[sig] - P, axis=1), ini)
            sup = np.linalg.norm(np.add.reduceat(np.cross(P - cen, P[sig] - cen), ini, axis=0), axis=1) / 2
            firme = np.repeat([ob.get('mat') != 'rust' for ob in objs], np.diff(cortes))      # los flejes de corten no: van medio enterrados y el punto bajaría a la tierra
            k = np.where(firme[:, None], np.minimum(.35, np.maximum(k, .05 * (borde / np.maximum(sup, 1e-9))[cara][:, None])), k)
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
        if F.id in ('mp_plaza', 'mp_calas', 'mp_jaen'):
            col = _suelda(col, P, N)
        for ob, i0, i1 in zip(objs, cortes, cortes[1:]):
            ob.data.color_attributes['_bake'].data.foreach_set('color', col[i0:i1].ravel())

    def _suelda(col, P, N, cos=.86):
        """Superficies curvas de caras planas (la lona de una valla, un toldo con bolsa): las esquinas que comparten punto y miran casi igual reciben la
        misma luz. Antes solo se promediaban las de normal idéntica y cada paño salía con la suya: rectángulos de distinta claridad con el borde recto."""
        _, g = np.unique(np.round(P * 1000).astype(np.int64), axis=0, return_inverse=True)
        o = np.argsort(g.ravel(), kind='stable')
        g, n, c = g.ravel()[o], N[o], col[o].astype(np.float64)
        s, w = c.copy(), np.ones(len(o))
        for k in range(1, 25):
            m = np.flatnonzero(g[k:] == g[:-k])
            if not len(m):
                break
            m = m[(n[m] * n[m + k]).sum(1) > cos]
            np.add.at(s, m, c[m + k]); np.add.at(s, m + k, c[m])
            np.add.at(w, m, 1); np.add.at(w, m + k, 1)
        r = np.empty_like(col)
        r[o] = s / w[:, None]
        return r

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
    wearmask.ground_y_fn = lambda zonas: (lambda x, z: np.asarray(D.altura(x, z), np.float32))
    _desgaste0 = wearmask.build

    def _desgaste(pos, nrm, valid, feats, zones, log=print):
        """mp_plaza: el azul de los suelos dice además si están a cielo abierto (0 bajo techo; fuera, de 0,16 a 1): el agua de look.mojado (materials.js) solo
        moja donde pudo llegar la manguera. Sale de la luz directa del cielo que acaba de guardar el horneado."""
        m = _desgaste0(pos, nrm, valid, feats, zones, log)
        f = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), 'world', '_cache', 'build', F.id, 'lm0_dsky.npy')
        if F.id not in ('mp_plaza', 'mp_jaen') or not os.path.exists(f):
            return m
        cielo = np.load(f).astype(np.float32) @ np.array([.2126, .7152, .0722], np.float32)
        suelo = valid & (nrm[..., 1] > .75)
        abierto = float(np.percentile(cielo[suelo], 90))
        x = np.where(suelo, np.clip((cielo / max(abierto, 1e-9) - .10) / .28, 0, 1), 0).astype(np.float32)
        if F.id == 'mp_jaen':                              # bajo la copa de los pinos densos no ha llovido: ni brillo ni charco
            from . import ja_calles
            for cx, cz, r in ja_calles.SECOS:
                x *= np.clip((np.hypot(pos[..., 0] - cx, pos[..., 2] - cz) - .55 * r) / (.45 * r), 0, 1)
        x, s_ = wearmask.half(wearmask.dilate(x[..., None], suelo, 6))[..., 0], wearmask.half(wearmask.dilate(suelo.astype(np.float32)[..., None], suelo, 6))[..., 0] > .5
        a = m[..., 2].astype(np.float32) / 255
        m[..., 2] = np.where(s_, np.round(255 * x * (.16 + .84 * a)), m[..., 2]).astype(np.uint8)
        log(f'suelos a cielo abierto: {100 * float((x[s_] > .5).mean()):.0f} %')
        return m
    wearmask.build = _desgaste
except ImportError:
    pass
