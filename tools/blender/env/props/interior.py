"""Muebles y objetos de interior: casa, bar y almacén españoles de los años 60 a 90.

Dos orígenes:
  * modelos CC0 de Poly Haven (MODELOS): se importan de _cache/models/<id>/, se quitan marcas y caras ocultas, se
    aligeran y se exportan con sus propias texturas (directo) o rehorneadas en un atlas único (fuente + kit.standard);
  * piezas propias modeladas aquí con las texturas CC0 que ya usa el kit.

Descarga de los modelos (una vez, con el python del sistema; comprueba el md5 de cada archivo):
    python3 -I tools/blender/env/props/interior.py
"""
import hashlib
import json
import math
import os
import random
import sys

# modelos de Poly Haven (CC0) usados aquí; la lista es la que descarga este mismo archivo
MODELOS = ("worn_metal_rack", "vintage_cabinet_01", "modern_arm_chair_01", "Television_01",
           "bench_vice_01", "wine_barrel_01", "wooden_ladder", "metal_toolbox", "ornate_mirror_01", "Rockingchair_01",
           "wicker_basket_01", "pot_enamel_01", "brass_pan_01", "electric_stove", "vintage_suitcase", "hand_truck",
           "wooden_bookshelf_worn", "jug_01")
CACHE_MODELOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_cache", "models")


def descargar():
    import urllib.request
    ua = {"User-Agent": "asset-pipeline/1.0"}

    def get(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=120) as r:
            return r.read()
    cat = json.loads(get("https://api.polyhaven.com/assets?t=models"))
    for mid in MODELOS:
        d = os.path.join(CACHE_MODELOS, mid)
        os.makedirs(os.path.join(d, "textures"), exist_ok=True)
        g = json.loads(get("https://api.polyhaven.com/files/" + mid))["gltf"]["1k"]["gltf"]
        for rel, e in [(mid + ".gltf", g)] + list(g["include"].items()):
            p = os.path.join(d, rel)
            if os.path.exists(p) and os.path.getsize(p) == e["size"]:
                continue
            b = get(e["url"])
            if hashlib.md5(b).hexdigest() != e["md5"]:
                raise SystemExit("md5 distinto: " + rel)
            with open(p, "wb") as f:
                f.write(b)
        with open(os.path.join(d, "info.json"), "w") as f:
            json.dump({"id": mid, "name": cat[mid]["name"], "res": "1k", "authors": cat[mid]["authors"],
                       "license": "CC0", "source": "https://polyhaven.com/a/" + mid}, f, indent=1)
        print("ok", mid)


if __name__ == "__main__":
    descargar()
    sys.exit(0)

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils import noise as mnoise  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from lib import bake, core, export, geo, kit, mats, text2d  # noqa: E402

CAT = "interior"


def pieza(nombre, **meta):
    """kit.prop con las mallas ya en triángulos (sin eso, glTF no puede escribir las tangentes de los polígonos grandes)."""
    def deco(fn):
        def hecha():
            res = fn()
            for o in res["root"].children_recursive:
                if o.type == "MESH":
                    m = o.modifiers.new("Tri", "TRIANGULATE")
                    m.keep_custom_normals = True
                    core.apply_modifiers(o)
            return res
        hecha.__module__ = fn.__module__
        kit.prop(nombre, **meta)(hecha)
        return fn
    return deco


CACHE_MODELOS = os.path.join(core.CACHE, "models")
TAU = math.tau


# =========================================================================== modelos de Poly Haven
def autoria(mid):
    """Frase de crédito para las notas del manifiesto (y con ellas, para PROPS.md)."""
    d = json.load(open(os.path.join(CACHE_MODELOS, mid, "info.json")))
    return "Modelo CC0 «%s» de %s, Poly Haven (%s)." % (d["name"], " y ".join(d["authors"]), d["source"])


def importar(mid, quita=()):
    """Mallas del modelo, en metros, con la transformación aplicada y sin normales partidas."""
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(CACHE_MODELOS, mid, mid + ".gltf"))
    nuevos = [o for o in bpy.data.objects if o not in antes]
    out = []
    for o in nuevos:
        if o.type == "MESH" and len(o.data.materials) and not any(q in o.name for q in quita):
            mw = o.matrix_world.copy()
            o.parent = None
            o.modifiers.clear()
            o.matrix_world = mw
            core.apply_transform(o)
            out.append(o)
    for o in nuevos:
        if o not in out:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    for o in out:
        if o.data.has_custom_normals:
            core.select_only(o)
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        core.merge_by_distance(o, 2e-5)
    return out


def sin_ocultas(objs, rayos=40, dist=6.0, suelo=False):
    """Quita las caras que no se ven desde ningún sitio (interiores cerrados, uniones); suelo=True, también las bases apoyadas."""
    lista = objs if isinstance(objs, (list, tuple)) else [objs]
    vs, fs = [], []
    for o in lista:                      # en triángulos: el centro de un polígono alabeado cae por debajo de él mismo
        core.triangulate(o)
        k = len(vs)
        vs += [v.co.copy() for v in o.data.vertices]
        fs += [[k + i for i in p.vertices] for p in o.data.polygons]
    arbol = BVHTree.FromPolygons(vs, fs)
    zmin = min(v.z for v in vs)
    dirs = []
    for i in range(rayos):
        z = 1 - (i + 0.5) / rayos
        r, a = math.sqrt(1 - z * z), i * 2.399963
        dirs.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    n = m = 0
    for o in lista:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.normal_update()
        fuera = []
        for f in bm.faces:
            c = f.calc_center_median()
            if suelo and f.normal.z < -0.8 and c.z < zmin + 0.025:
                fuera.append(f)
                continue
            q = Vector((0, 0, 1)).rotation_difference(f.normal)
            # malla de puntos sobre el triángulo: uno grande puede asomar solo por una esquina o una tira
            a, b, e = (c.lerp(v.co, 0.985) for v in f.verts)
            k = min(14, 2 + int(max(l.calc_length() for l in f.edges) / 0.02))
            pts = [c] + [(a * i + b * j + e * (k - i - j)) / k for i in range(k + 1) for j in range(k + 1 - i)]
            if not any(arbol.ray_cast(p + f.normal * 4e-4, q @ d, dist)[0] is None for p in pts for d in dirs):
                fuera.append(f)
        n, m = n + len(fuera), m + len(bm.faces)
        if fuera:
            bmesh.ops.delete(bm, geom=fuera, context="FACES")
            bm.to_mesh(o.data)
        bm.free()
    print("  caras ocultas: %d de %d" % (n, m))
    return objs


def aligerar(ob, tris, ang=50, plano=2.5):
    n = core.tri_count(ob)
    if n > tris and plano:           # primero se funden las caras coplanares: no cambia la forma
        m = ob.modifiers.new("Plano", "DECIMATE")
        m.decimate_type, m.angle_limit, m.delimit = "DISSOLVE", math.radians(plano), {"UV", "MATERIAL"}
        core.apply_modifiers(ob)
        core.triangulate(ob)
        print("  fundidas: %d" % core.tri_count(ob))
    n = core.tri_count(ob)
    if n > tris:
        core.decimate(ob, tris / n)
    core.weighted_normals(ob, ang)
    print("  %s: %d -> %d tris" % (ob.name, n, core.tri_count(ob)))
    return ob


def girar(objs, grados):
    for o in objs if isinstance(objs, (list, tuple)) else [objs]:
        o.data.transform(Matrix.Rotation(math.radians(grados), 4, "Z"))


def escalar(objs, s):
    m = Matrix.Diagonal((*(s if isinstance(s, (tuple, list)) else (s, s, s)), 1))
    for o in objs if isinstance(objs, (list, tuple)) else [objs]:
        o.data.transform(m)


def _pix(img):
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)[::-1].copy()       # fila 0 = arriba, como en un editor de imagen


def _guardar(a, nombre, tag, lado, color):
    d = os.path.join(core.WORK, nombre)
    os.makedirs(d, exist_ok=True)
    h, w = a.shape[:2]
    img = bpy.data.images.new("%s_%s" % (nombre, tag), w, h, alpha=False)
    img.colorspace_settings.name = "sRGB" if color else "Non-Color"
    a[..., 3] = 1.0
    img.pixels.foreach_set(np.clip(a[::-1], 0, 1).astype(np.float32).ravel())
    if lado < w:
        img.scale(lado, lado)
    p = os.path.join(d, "%s_%s.png" % (nombre, tag))
    img.filepath_raw, img.file_format = p, "PNG"
    img.save()
    bpy.data.images.remove(img)
    img = bpy.data.images.load(p, check_existing=False)
    img.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return img


def texturas(nombre, mid, lado, base="", retoque=None, ao_base=0.25, lado_orm=None):
    """Texturas del modelo (color, normal, ORM) reducidas; retoque(c, n, o) edita las matrices (fila 0 = arriba)."""
    d = os.path.join(CACHE_MODELOS, mid, "textures")

    def carga(k, nc):
        img = bpy.data.images.load(os.path.join(d, "%s_%s_1k.jpg" % (base or mid, k)), check_existing=False)
        img.colorspace_settings.name = "Non-Color" if nc else "sRGB"
        return _pix(img)
    c, n, o = carga("diff", False), carga("nor_gl", True), carga("arm", True)
    if retoque:
        retoque(c, n, o)
    c[..., :3] *= (1 - (1 - o[..., :1]) * ao_base)
    lo = lado_orm or lado // 2
    return {"basecolor": _guardar(c, nombre, "basecolor", lado, True),
            "normal": _guardar(n, nombre, "normal", lado, False),
            "orm": _guardar(o, nombre, "orm", min(lo, lado), False)}


def directo(nombre, mid, objs, lado, tris, superficie, col, lod1=0.34, pivote="bottom", retoque=None, base="",
            ao_base=0.25, extra=()):
    """Exporta el modelo con sus propias texturas (sin volver a hornear)."""
    ob = core.join(objs, nombre + "_bake")
    aligerar(ob, tris)
    tex = texturas(nombre, mid, lado, base, retoque, ao_base)
    m = bake.export_material(nombre, tex)
    core.set_material(ob, m)
    for p in ob.data.polygons:
        p.material_index = 0
    root, *_ = export.assemble(nombre, [ob, *extra], superficie, CAT, col, lod1, pivote, {"texture_size": lado})
    return root


def fuente(objs, tinte=None, mezcla=None):
    """Prepara mallas de Poly Haven como fuente del horneado del kit: UV original en «phUV», despliegue conservado."""
    vistos = set()
    for o in objs:
        me = o.data
        for lay in list(me.uv_layers)[1:]:
            me.uv_layers.remove(lay)
        me.uv_layers[0].name = "UVMap"
        src = np.empty(len(me.loops) * 2)
        me.uv_layers["UVMap"].data.foreach_get("uv", src)
        me.uv_layers.new(name="phUV").data.foreach_set("uv", src)
        me.uv_layers.active = me.uv_layers["UVMap"]
        o["uv_mode"] = "own"
        # cada textura del modelo original ocupa el mismo 0..1: se separan para que el atlas no las superponga
        mi = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("material_index", mi)
        tot = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("loop_total", tot)
        src[0::2] += np.repeat(mi, tot) * 4.0
        me.uv_layers["UVMap"].data.foreach_set("uv", src)
        for m in me.materials:
            if m in vistos:
                continue
            vistos.add(m)
            m["bake_group"] = "main"
            nt = m.node_tree
            uv = nt.nodes.new("ShaderNodeUVMap")
            uv.uv_map = "phUV"
            for n in list(nt.nodes):
                if n.type == "TEX_IMAGE" and not n.inputs[0].is_linked:
                    nt.links.new(uv.outputs[0], n.inputs[0])
                elif n.type == "NORMAL_MAP" or n.type == "UVMAP":
                    n.uv_map = "phUV"
            k = (tinte or {}).get(m.name.split(".")[0]) if isinstance(tinte, dict) else tinte
            if k:
                p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
                mx = nt.nodes.new("ShaderNodeMix")
                mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
                mx.inputs[0].default_value = 1.0
                nt.links.new(p.inputs["Base Color"].links[0].from_socket, mx.inputs[6])
                mx.inputs[7].default_value = (*k, 1.0)
                nt.links.new(mx.outputs[2], p.inputs["Base Color"])
    return objs


# =========================================================================== materiales propios
def smart(nombre, color, *a, **k):
    """mats.smart con el tinte corregido: la media de la textura que usa el kit sale del valor codificado en sRGB, y oscurece."""
    if k.get("tex") and k.get("tex_mode") == "tint":
        img = mats.load_image(mats.tex_path(k["tex"], "diff"))
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)[::7, :3]
        lin = np.where(px <= 0.04045, px / 12.92, ((px + 0.055) / 1.055) ** 2.4) @ np.array([0.2126, 0.7152, 0.0722])
        g = k.get("tex_contrast", 1.0)
        color = tuple(c / float(np.mean((lin / mats.image_mean(img)) ** g)) for c in color)
    return mats.smart(nombre, color, *a, **k)


def veta(ob, rng):
    """UV en metros (capa dUV) con la veta de la madera a lo largo de la pieza; el azar cambia de tabla en cada pieza."""
    me = ob.data
    if "dUV" in me.uv_layers:
        return
    tumbada = any(m and m.get("veta") == 2 for m in me.materials)      # texturas con la veta en horizontal
    if ob.get("uv_mode") == "own":       # tubos y torneados: ya vienen con v a lo largo
        if tumbada:
            a = np.empty(len(me.loops) * 2)
            me.uv_layers["UVMap"].data.foreach_get("uv", a)
            me.uv_layers.new(name="dUV").data.foreach_set("uv", a.reshape(-1, 2)[:, ::-1].ravel())
        return
    mn, mx = core.world_bounds([ob])
    g = Vector((0, 0, 0))
    g[max(range(3), key=lambda i: mx[i] - mn[i])] = 1.0
    d = me.uv_layers.new(name="dUV").data
    ox, oy = rng.uniform(0, 4), rng.uniform(0, 4)
    for p in me.polygons:
        n = p.normal
        t = g if abs(n.dot(g)) < 0.85 else Vector((g.y, g.z, g.x))
        u = n.cross(t).normalized()
        v = u.cross(n)
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            d[li].uv = (c.dot(v) + oy, c.dot(u) + ox) if tumbada else (c.dot(u) + ox, c.dot(v) + oy)


def trocear(ob, largo=0.55):
    """Parte en tramos la tira UV de los tubos largos: una sola isla de varios metros vacía el atlas."""
    me = ob.data
    if ob.get("uv_mode") != "own" or "phUV" in me.uv_layers or "UVMap" not in me.uv_layers:
        return
    uv = me.uv_layers["UVMap"].data
    a = np.empty(len(uv) * 2)
    uv.foreach_get("uv", a)
    a = a.reshape(-1, 2)
    if np.ptp(a[:, 1]) < largo * 1.4:
        return
    ancho = np.ptp(a[:, 0]) + 0.02
    v0 = a[:, 1].min()
    for p in me.polygons:
        li = list(p.loop_indices)
        k = int((a[li, 1].min() - v0) / largo + 1e-6)
        a[li, 0] += k * ancho
    uv.foreach_set("uv", a.ravel())


def trasera(partes, peso=0.4):
    """La espalda del mueble (contra la pared) y los bajos van aparte y con pocos texels: se los quedan los frentes."""
    ymax = max(core.world_bounds([o])[1].y for o in partes)
    fuera = []
    for o in partes:
        if o.get("uv_mode") == "own":
            continue
        idx = [f.index for f in o.data.polygons if f.normal.z < -0.95
               or (f.normal.y > 0.95 and f.center.y > ymax - 0.06)]
        if sum(o.data.polygons[i].area for i in idx) < 0.12 or len(idx) == len(o.data.polygons):
            continue
        d = core.duplicate(o, o.name + "_detras")
        for ob, quita in ((o, set(idx)), (d, set(range(len(o.data.polygons))) - set(idx))):
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in quita], context="FACES")
            bm.to_mesh(ob.data)
            bm.free()
        d["texel_weight"] = peso
        fuera.append(d)
    return partes + fuera


def estandar(n, partes, lado, superficie, ocultas=True, **k):
    """kit.standard con la veta puesta y sin las caras que quedan tapadas."""
    rng = random.Random(n)
    for o in partes:
        core.apply_modifiers(o)
        core.apply_transform(o)
        trocear(o)
        if any(m and m.get("veta") for m in o.data.materials):
            veta(o, rng)
    if ocultas:
        sin_ocultas(partes, suelo=True)
        partes = [o for o in partes if len(o.data.polygons)]
    partes = trasera(partes)
    k.setdefault("lod1_ratio", 0.34)
    k.setdefault("margin", 0.0025 if lado >= 1024 else 0.004)
    apretado = bake.atlas            # empaquetado cóncavo: aprovecha mejor el atlas con marcos y molduras
    bake.atlas = lambda ps, nom, margin=0.004: apretado(ps, nom, margin, "CONCAVE")
    try:
        root = kit.standard(n, partes, lado, superficie, CAT, **k)
    finally:
        bake.atlas = apretado
    medir_uv(next(o for o in root.children if o.name.endswith("_LOD0")), lado)
    for img in bpy.data.images:          # oclusión, rugosidad y metal a la mitad: un cuarto de memoria y no se nota
        if img.name.startswith(n + "_orm") and img.size[0] >= 512:
            img.scale(img.size[0] // 2, img.size[1] // 2)
    return root


def medir_uv(ob, lado):
    """Aprovechamiento del atlas y estiramiento del despliegue (para cazar islas deformadas)."""
    me = ob.data
    uv = me.uv_layers["UVMap"].data
    tot = usado = malo = 0.0
    dens = []
    for p in me.polygons:
        li = p.loop_indices
        for k in range(1, len(li) - 1):
            a, b, c = (me.vertices[me.loops[li[i]].vertex_index].co for i in (0, k, k + 1))
            ua, ub, uc = (uv[li[i]].uv for i in (0, k, k + 1))
            e1, e2 = b - a, c - a
            x = e1.length
            if x < 1e-7:
                continue
            ex = e1 / x
            y1 = e2.dot(ex)
            y2 = (e2 - ex * y1).length
            area = 0.5 * x * y2
            if area < 1e-9:
                continue
            d1, d2 = ub - ua, uc - ua
            fu = d1 / x
            fv = (d2 - fu * y1) / y2
            A, B, C = fu.length_squared, fu.dot(fv), fv.length_squared
            q = math.sqrt(max(0.0, (A - C) ** 2 + 4 * B * B))
            s1, s2 = math.sqrt((A + C + q) / 2), math.sqrt(max(1e-18, (A + C - q) / 2))
            tot += area
            usado += 0.5 * abs(d1.cross(d2))
            malo += area if s1 / s2 > 2.5 else 0
            dens.append((math.sqrt(s1 * s2) * lado / 100, area))
    dens.sort()
    m, acc = 0, 0
    for d, a in dens:
        acc += a
        if acc > tot / 2:
            m = d
            break
    print("  UV %s: %.0f %% del atlas, %.1f %% de superficie estirada, %.1f px/cm" % (ob.name, 100 * usado, 100 * malo / tot, m))


def madera(nombre, color=(0.20, 0.10, 0.045), rough=0.42, tex="plywood", escala=1.2, uso=0.45, polvo=0.25,
           suciedad=0.6, bump=0.12, contraste=1.6, extra=()):
    """Madera barnizada con el canto gastado."""
    claro = tuple(min(0.8, c * 1.9 + 0.04) for c in color)
    m = smart(nombre, color, rough, 0.0, tex=tex, tex_mode="tint", tex_scale=escala, bump_tex=bump, var=0.16, tex_coords="duv",
              var_scale=2.2, tex_contrast=contraste, rough_amt=0.35, bevel=0.003, layers=[
                          mats.edge_wear(color=claro, rough=0.7, metal=0.0, amount=uso, radius=0.006, scale=22.0,
                                         dh=-0.05),
                          *extra, mats.dirt(amount=suciedad, dist=0.06, rough=0.7),
                          mats.dust(amount=polvo, rough=0.85)])
    m["veta"] = 2 if tex in ("plywood", "wood_table_worn") else 1
    return m


def cromado(nombre, color=(0.62, 0.61, 0.58), rough=0.22, oxido=0.12):
    return mats.smart(nombre, color, rough, 1.0, var=0.08, var_scale=9.0, bevel=0.0, layers=[
        mats.rust(amount=oxido, scale=9.0) if oxido else None, mats.dirt(amount=0.6, dist=0.03)])


def liso(nombre, color, rough=0.5, metal=0.0, var=0.1, sucio=0.5, capas=(), bevel=0.0015):
    return mats.smart(nombre, color, rough, metal, var=var, var_scale=6.0, bevel=bevel,
                      layers=[*capas, mats.dirt(amount=sucio, dist=0.03)])


def cara(nombre, w, h, loc, mat, nx=1, ny=1):
    """Lámina vertical que mira al frente (-Y): geo.plane en XZ sale mirando hacia atrás y en el juego no se vería."""
    o = geo.plane(nombre, w, h, loc, mat, "XZ", nx, ny)
    o.data.flip_normals()
    return o


def suave(pts):
    """Perfil con un punto más entre cada dos (Catmull-Rom), para que el contorno no se vea a trozos."""
    out = [pts[0]]
    for i in range(1, len(pts)):
        a, b, c, d = pts[max(0, i - 2)], pts[i - 1], pts[i], pts[min(len(pts) - 1, i + 1)]
        out += [tuple(max(0.0, (9 * (q + w) - e - t) / 16) for e, q, w, t in zip(a, b, c, d)), c]
    return out


def desde_uv(u0, u1, v0, v1, ejeu="X", ejev="Z"):
    return mats.vec_plane(ejeu, ejev, u0, u1, v0, v1)


def tela_sobre(nombre, objs_col, centro, tam, celdas, fotogramas=55, alto=0.25, semilla=0, arrugas=0.02,
               rigidez=8.0, fija=None, encoge=0.0, holgura=0.006):
    """Tela simulada que cae sobre los objetos dados. Devuelve la malla resultante."""
    sx, sy = tam
    nx, ny = celdas
    ob = geo.plane(nombre, sx, sy, loc=(centro[0], centro[1], centro[2] + alto), nx=nx, ny=ny)
    off = Vector((semilla * 3.7, semilla * 1.9, 0))
    for v in ob.data.vertices:
        v.co.z += arrugas * mnoise.noise(v.co * 4.0 + off) * 3
        v.co.x += arrugas * mnoise.noise(v.co * 3.0 - off) * 2
    for o in objs_col:
        c = o.modifiers.new("Col", "COLLISION")
        c.settings.thickness_outer = holgura
        c.settings.cloth_friction = 18
    m = ob.modifiers.new("Cloth", "CLOTH")
    s = m.settings
    s.quality = 8
    s.mass = 0.3
    s.tension_stiffness = s.compression_stiffness = 12
    s.shear_stiffness = 4
    s.bending_stiffness = rigidez * 0.05
    s.air_damping = 2.5
    s.shrink_min = -encoge
    m.collision_settings.use_self_collision = True
    m.collision_settings.self_distance_min = 0.008
    m.collision_settings.distance_min = 0.006
    if fija:
        g = ob.vertex_groups.new(name="pin")
        g.add([v.index for v in ob.data.vertices if fija(v.co)], 1.0, "REPLACE")
        s.vertex_group_mass = "pin"
    sc = bpy.context.scene
    m.point_cache.frame_start, m.point_cache.frame_end = 1, fotogramas
    for f in range(1, fotogramas + 1):
        sc.frame_set(f)
    core.apply_modifiers(ob)
    for o in objs_col:
        for c in [x for x in o.modifiers if x.type == "COLLISION"]:
            o.modifiers.remove(c)
    sc.frame_set(1)
    return ob


def blando(nombre, tam, loc, semilla=0, hundido=0.02, ruido=0.012, bisel=0.3, cortes=2, rot=(0, 0, 0), panza=0.0):
    """Caja mullida (colchón, almohada, cojín)."""
    c = geo.box(nombre, tam, (0, 0, 0), None, bevel=min(tam) * bisel, seg=3)
    bm = bmesh.new()
    bm.from_mesh(c.data)
    lim = max(tam) / (cortes * 2.2)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > lim], cuts=cortes, use_grid_fill=True)
    bm.to_mesh(c.data)
    bm.free()
    off = Vector((semilla * 2.7, semilla * 1.3, 0))
    sx, sy, sz = tam
    for v in c.data.vertices:
        fx, fy = max(0.0, 1 - (2 * v.co.x / sx) ** 2), max(0.0, 1 - (2 * v.co.y / sy) ** 2)
        if v.co.z > 0:
            v.co.z += (panza - hundido) * fx * fy
        elif panza:
            v.co.z -= panza * fx * fy
        v.co += mnoise.noise_vector(v.co * 5.0 + off) * ruido
    c.data.transform(Matrix.Translation(loc) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y")
                     @ Matrix.Rotation(rot[0], 4, "X"))
    return core.smooth(c, 70)


VISTA = dict(floor="concrete", samples=64)


def vistas(az=235, elev=12, margin=1.12, atras=False):
    v = [dict(az=az, elev=elev, margin=margin)]
    if atras:
        v.append(dict(suffix="_b", az=az + 180, elev=elev, margin=margin))
    return dict(VISTA, views=v)


# =========================================================================== estantería de almacén
@pieza("shelf_metal_01", surface="metal", category=CAT, render=vistas(225, 10))
def shelf_metal_01():
    objs = importar("worn_metal_rack")
    z = (0.41, 0.90, 1.39, 1.88)
    cajas = [((0, 0, h), (0.90, 0.58, 0.05)) for h in z]
    cajas += [((sx * 0.43, sy * 0.27, 0.95), (0.05, 0.05, 1.9)) for sx in (-1, 1) for sy in (-1, 1)]
    root = directo("shelf_metal_01", "worn_metal_rack", objs, 1024, 3000, "metal", export.col_boxes(cajas))
    return {"root": root, "collider": "box",
            "notes": "Estantería metálica de almacén, 0,92 x 0,60 x 1,90 m. Baldas (para poner cosas) a 0,43, 0,92, 1,41 y 1,90 m, "
                     "útiles 0,86 x 0,56 m. "
                     + autoria("worn_metal_rack")}


# =========================================================================== aparador (y su versión con vitrina)
def _aparador(vitrina):
    objs = importar("vintage_cabinet_01")
    if not vitrina:
        objs = [o for o in objs if not any(o.name.endswith(k) for k in ("door_01", "door_03", "door_04"))]
        for o in bpy.data.objects:
            if o.type == "MESH" and o not in objs:
                bpy.data.objects.remove(o)
        bpy.context.view_layer.update()
    escalar(objs, (0.84, 0.86, 0.90))
    return objs


def _corta(ob, z):
    """Quita el alzado del mueble: las piezas sueltas que suben por encima de la encimera y lo que quede sobre z."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    visto, alzado = set(), []
    for v0 in bm.verts:
        if v0 in visto:
            continue
        pila, isla = [v0], []
        visto.add(v0)
        while pila:
            v = pila.pop()
            isla.append(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w not in visto:
                    visto.add(w)
                    pila.append(w)
        if max(v.co.z for v in isla) > z + 0.05 and min(v.co.z for v in isla) > z - 0.12:
            alzado += isla
    bmesh.ops.delete(bm, geom=alzado, context="VERTS")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z > z], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


@pieza("cabinet_old_01", surface="wood", category=CAT, render=vistas(238, 14))
def cabinet_old_01():
    n = "cabinet_old_01"
    objs = _aparador(False)
    ob = core.join(objs, n + "_src")
    _corta(ob, 0.8205)
    sin_ocultas(ob)
    aligerar(ob, 5200)
    fuente([ob], tinte=(2.1, 1.85, 1.6))
    mn, mx = core.world_bounds([ob])
    col = export.col_boxes([(tuple((mn + mx) / 2), tuple(mx - mn))])
    root = estandar(n, [ob], 1024, "wood", col=col, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Aparador de comedor de cuatro puertas, madera oscura barnizada; encimera a 0,82 m para poner cosas. "
                     + autoria("vintage_cabinet_01")}


@pieza("cabinet_glass_01", surface="wood", category=CAT, render=vistas(238, 8))
def cabinet_glass_01():
    n = "cabinet_glass_01"
    objs = _aparador(True)
    vidrios = []
    for o in objs:
        k = [i for i, m in enumerate(o.data.materials) if "glass" in m.name]
        if not k:
            continue
        v = core.duplicate(o, "vidrio")
        for ob, dentro in ((o, False), (v, True)):
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.material_index in k) != dentro], context="FACES")
            bm.to_mesh(ob.data)
            bm.free()
        vidrios.append(v)
    ob = core.join(objs, n + "_src")
    for i in reversed(range(len(ob.data.materials))):
        if "glass" in ob.data.materials[i].name:
            ob.data.materials.pop(index=i)
    sin_ocultas(ob)
    aligerar(ob, 5700)
    fuente([ob], tinte=(2.1, 1.85, 1.6))
    vid = core.join(vidrios, "vidrio")
    core.set_material(vid, mats.glass(n + "_glass", (0.10, 0.11, 0.10), 0.16, 0.05))
    for p in vid.data.polygons:
        p.material_index = 0
    mn, mx = core.world_bounds([ob])
    c = (mn + mx) / 2
    col = export.col_boxes([((c.x, c.y, 0.43), (mx.x - mn.x, mx.y - mn.y, 0.86)),
                            ((c.x, mx.y - 0.17, 1.44), (mx.x - mn.x - 0.12, 0.34, 1.14))])
    root = estandar(n, [ob], 1024, "wood", col=col, extra_parts=[vid],
                        bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "El aparador cabinet_old_01 con su alzado de vitrina (encimera a 0,82 m; baldas tras el cristal a 1,23 y "
                     "1,44 m; cristal en el material "
                     "'cabinet_glass_01_glass'). " + autoria("vintage_cabinet_01")}


# =========================================================================== sillón
@pieza("armchair_old_01", surface="fabric", category=CAT, render=vistas(232, 14))
def armchair_old_01():
    n = "armchair_old_01"
    ob = core.join(importar("modern_arm_chair_01"), n + "_src")
    sin_ocultas(ob)
    aligerar(ob, 4200)
    fuente([ob])
    # el escay negro pasa a marrón oscuro, con el asiento gastado
    for m in ob.data.materials:
        nt = m.node_tree
        p = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        s = p.inputs["Base Color"].links[0].from_socket
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.inputs[0].default_value = 1.0
        nt.links.new(s, mx.inputs[6])
        if "pillow" in m.name:
            mx.blend_type = "ADD"
            mx.inputs[7].default_value = (0.052, 0.020, 0.009, 1)
        else:
            mx.blend_type = "MULTIPLY"
            mx.inputs[7].default_value = (0.62, 0.50, 0.40, 1)
        nt.links.new(mx.outputs[2], p.inputs["Base Color"])
    escalar(ob, 0.94)
    col = export.col_boxes([((0, -0.02, 0.22), (0.72, 0.72, 0.44)), ((0, 0.36, 0.62), (0.62, 0.26, 0.62))])
    root = estandar(n, [ob], 1024, "fabric", col=col, bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "box",
            "notes": "Sillón de los 70 de escay marrón con brazos y patas de madera. " + autoria("modern_arm_chair_01")}


# =========================================================================== cama deshecha
@pieza("bed_old_01", surface="fabric", category=CAT, render=vistas(215, 24))
def bed_old_01():
    n = "bed_old_01"
    hierro = mats.painted_metal(n + "_hierro", (0.62, 0.60, 0.53), rough=0.45, wear=0.55, rust_amt=0.42, dirt_amt=0.6, dust_amt=0.3,
                                grime_h=0.0, chip_amt=0.30, streak_amt=0.2, metal_under=(0.16, 0.10, 0.07))
    laton = liso(n + "_laton", (0.50, 0.35, 0.13), 0.35, 1.0, sucio=0.8)
    M = []

    def testero(y, h, barras):
        x, r = 0.455, 0.11
        arco = [(-x, y, 0.0), (-x, y, h - r)] + [(-x + r - r * math.cos(a), y, h - r + r * math.sin(a)) for a in (0.4, 0.8, 1.2, 1.57)]
        arco += [(-px, py, pz) for px, py, pz in reversed(arco)]
        M.append(geo.tube("arco", arco, 0.0165, 9, mat=hierro, up_hint=(0, 1, 0)))
        z0, z1 = 0.36, h - 0.17
        for z in (z0, z1):
            M.append(geo.tube("trav", [(-x, y, z), (x, y, z)], 0.0105, 7, mat=hierro, caps=False))
        for i in range(barras):
            bx = -x + 2 * x * (i + 1) / (barras + 1)
            M.append(geo.tube("barra", [(bx, y, z0), (bx, y, z1)], 0.0068, 6, mat=hierro, caps=False))
            M.append(geo.sphere("nudo", 0.0155, 8, 5, (bx, y, z1), hierro, 0.8))
            if i % 2 == 0:
                M.append(geo.tube("barra", [(bx, y, z1), (bx, y, h)], 0.0068, 6, mat=hierro, caps=False))
        for s in (-1, 1):
            M.append(geo.sphere("bola", 0.024, 10, 7, (s * x, y, h - r + 0.012), laton, 1.0))
            M.append(geo.cylinder("taco", 0.022, 0.03, 9, (s * x, y, 0), hierro))
    testero(0.99, 1.14, 7)
    testero(-0.99, 0.84, 7)
    for s in (-1, 1):
        M.append(geo.box("larguero", (0.006, 1.97, 0.045), (s * 0.445, 0, 0.405), hierro, bevel=0.002, seg=1))
        M.append(geo.box("larguero", (0.035, 1.97, 0.005), (s * 0.427, 0, 0.385), hierro))
    for k in range(7):
        M.append(geo.box("lama", (0.86, 0.035, 0.004), (0, -0.84 + k * 0.28, 0.392), hierro))
    zs = 0.395
    colchon = blando("colchon", (0.84, 1.86, 0.17), (0, 0, zs + 0.085), 3, hundido=0.015, ruido=0.006, bisel=0.32, cortes=3)
    almohada = blando("almohada", (0.70, 0.36, 0.11), (0.02, 0.70, zs + 0.235), 9, hundido=0.03, ruido=0.022, bisel=0.42,
                      cortes=3, rot=(0.10, 0.03, 0.09), panza=0.03)
    suelo = geo.plane("suelo", 4, 4)
    base = geo.box("caja", (0.84, 1.90, 0.40), (0, 0, zs - 0.2))
    sab = tela_sobre("sabana", [colchon, almohada, base, suelo], (0.02, -0.22, zs + 0.20), (1.16, 1.35), (52, 60), 45, 0.10,
                     2, 0.035, 0.6, encoge=0.05)
    core.solidify(sab, 0.003, offset=0, even=False)
    manta = tela_sobre("manta", [colchon, base, suelo, sab], (0.10, -0.52, zs + 0.26), (1.32, 0.98), (56, 42), 60, 0.16, 5,
                       0.05, 2.5, encoge=0.08, holgura=0.016)
    for o in (sab, manta):
        core.smooth(o, 80)
    core.decimate(sab, min(1.0, 1500 / core.tri_count(sab)))
    core.decimate(manta, min(1.0, 1100 / core.tri_count(manta)))
    core.solidify(manta, 0.012, offset=1, even=False)
    # la sábana que queda bajo la manta baja un poco para que no asome al aligerar las dos mallas
    arb = BVHTree.FromPolygons([v.co for v in manta.data.vertices], [p.vertices for p in manta.data.polygons])
    for v in sab.data.vertices:
        if arb.ray_cast(v.co + v.normal * -0.02, Vector((0, 0, 1)), 0.4)[0] is not None and v.co.z > zs + 0.10:
            v.co.z -= 0.012
    core.smooth(manta, 80)
    core.delete([suelo, base])

    def rayas(nb, st):          # terliz de rayas
        x, _, z = nb.sep(nb.P())
        nx, _, _ = nb.sep(nb.geo.outputs["Normal"])     # en los costados, rayas a lo largo
        k = nb.mr(nb.math("ABSOLUTE", nx), 0.70, 0.72)
        x = nb.add(nb.mul(x, nb.sub(1.0, k)), nb.mul(z, k))
        w = nb.math("PINGPONG", nb.mul(x, 1.0), 0.035)
        m = nb.mr(w, 0.011, 0.009)
        mats._apply(nb, st, nb.mul(m, 0.75), (0.13, 0.20, 0.36))
        y = nb.math("PINGPONG", nb.add(nb.mul(x, 1.0), 0.018), 0.035)
        mats._apply(nb, st, nb.mul(nb.mr(y, 0.0045, 0.0035), 0.8), (0.40, 0.10, 0.09))
    mc = smart(n + "_terliz", (0.70, 0.66, 0.57), 0.92, 0.0, tex="rough_linen", tex_mode="tint", tex_scale=1.0, bump_tex=0.3,
                    var=0.08, bevel=0.0, layers=[mats.custom(rayas), mats.mask_layer(
                        lambda nb, st: nb.mul(nb.mr(nb.noise(scale=2.4, detail=6)[0], 0.56, 0.68), 0.5), (0.42, 0.32, 0.18), 0.95),
                        mats.dirt(amount=0.5, dist=0.08)])
    def pliegues(nb, st):
        a = nb.math("ABSOLUTE", nb.sub(nb.noise(nb.vscale(nb.P(), (5.0, 9.0, 7.0)), 1.0, 3, 0.55, 1.2)[0], 0.5))
        b = nb.math("ABSOLUTE", nb.sub(nb.noise(nb.vscale(nb.P(), (17.0, 11.0, 13.0)), 1.0, 2, 0.5, 0.8)[0], 0.5))
        k = nb.add(nb.mr(a, 0.09, 0.0, smooth=True), nb.mul(nb.mr(b, 0.08, 0.0, smooth=True), 0.35))
        st.h = nb.add(st.h, nb.mul(k, 0.9))
        mats._apply(nb, st, nb.mul(nb.mr(a, 0.06, 0.0), 0.12), (0.45, 0.42, 0.38))
    ms = smart(n + "_sabana", (0.66, 0.63, 0.55), 0.9, 0.0, tex="cotton_jersey", tex_mode="tint", tex_scale=1.0, bump_tex=0.15,
                    var=0.07, bevel=0.0, bump_dist=0.010, layers=[mats.custom(pliegues), mats.dirt(color=(0.45, 0.40, 0.33), amount=0.35, dist=0.05)])

    def cuadros(nb, st):        # manta de cuadros
        x, y, _ = nb.sep(nb.uv("telaUV"))
        for e, c, k in ((x, (0.42, 0.30, 0.16), 0.55), (y, (0.42, 0.30, 0.16), 0.55)):
            mats._apply(nb, st, nb.mul(nb.mr(nb.math("PINGPONG", e, 0.11), 0.045, 0.043), k), c)
        for e in (x, y):
            mats._apply(nb, st, nb.mul(nb.mr(nb.math("ABSOLUTE", nb.sub(nb.math("PINGPONG", e, 0.11), 0.085)), 0.005, 0.004), 0.8),
                        (0.72, 0.62, 0.42))
    mm = smart(n + "_manta", (0.20, 0.045, 0.035), 0.95, 0.0, tex="hessian_230", tex_mode="tint", tex_scale=0.7, bump_tex=0.4,
                    var=0.1, bevel=0.0, layers=[mats.custom(cuadros), mats.dirt(amount=0.4, dist=0.04)])
    for o, m in ((colchon, mc), (almohada, ms), (sab, ms), (manta, mm)):
        core.set_material(o, m)
    uvs = manta.data.uv_layers
    uvs[0].name = "telaUV"
    manta["uv_mode"] = "smart"
    sab["uv_mode"] = "smart"
    manta["uv_angle"] = sab["uv_angle"] = 80
    manta["texel_weight"] = 1.2
    col = export.col_boxes([((0, 0, 0.29), (0.92, 2.0, 0.58)), ((0, 0.99, 0.85), (0.92, 0.05, 0.58)),
                            ((0, -0.99, 0.70), (0.92, 0.05, 0.28))])
    root = estandar(n, M + [colchon, almohada, sab, manta], 1024, "fabric", col=col,
                        bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "box",
            "notes": "Cama individual de hierro blanco desconchado, deshecha: colchón de terliz, sábana, almohada y manta de "
                     "cuadros revuelta (tela simulada). 0,95 x 2,02 x 1,14 m; cabecero en -Z, pies en +Z. Modelo propio."}


# =========================================================================== armario de luna
@pieza("wardrobe_old_01", surface="wood", category=CAT, render=vistas(240, 6))
def wardrobe_old_01():
    n = "wardrobe_old_01"
    W, D, H = 1.32, 0.54, 1.98
    m = madera(n + "_nogal", (0.150, 0.056, 0.020), 0.34, suciedad=0.35, tex="wood_table_worn", escala=1.3, uso=0.5, polvo=0.10, bump=0.05, contraste=1.5)
    mp = madera(n + "_panel", (0.200, 0.078, 0.027), 0.30, suciedad=0.35, tex="wood_table_worn", escala=1.1, uso=0.3, polvo=0.05, bump=0.05, contraste=2.0)
    lat = liso(n + "_laton", (0.48, 0.33, 0.12), 0.34, 1.0, sucio=0.8)

    def azogue(nb, st):         # espejo picado por los bordes
        x, _, z = nb.sep(nb.P())
        d = nb.minf(nb.sub(0.235, nb.math("ABSOLUTE", x)), nb.minf(nb.sub(z, 0.50), nb.sub(1.72, z)))
        k = nb.add(nb.mr(d, 0.10, 0.0), nb.mul(nb.sub(nb.noise(scale=16, detail=8, rough=0.7)[0], 0.5), 1.5))
        mats._apply(nb, st, nb.mr(k, 0.92, 1.02), (0.10, 0.085, 0.07), 0.55, 0.3)
        mats._apply(nb, st, nb.mul(nb.mr(nb.noise(scale=5, detail=6)[0], 0.52, 0.75), 0.4), (0.60, 0.58, 0.52), 0.25)
    me = smart(n + "_luna", (0.80, 0.82, 0.80), 0.07, 1.0, var=0.0, bevel=0.0, layers=[mats.custom(azogue)])
    P = []
    # zócalo con cajón, cuerpo y cornisa
    P.append(geo.box("zoc", (W, D, 0.05), (0, 0, 0.125), m, bevel=0.012, seg=2))
    P.append(geo.box("caj", (W - 0.05, D - 0.03, 0.22), (0, 0, 0.255), m, bevel=0.004, seg=1))
    P.append(geo.box("mol", (W + 0.01, D + 0.01, 0.035), (0, 0, 0.375), m, bevel=0.014, seg=3))
    P.append(geo.box("cuerpo", (W - 0.06, D - 0.04, 1.42), (0, 0, 1.10), m, bevel=0.012, seg=2))
    P.append(geo.box("cor1", (W - 0.02, D, 0.04), (0, 0, 1.825), m, bevel=0.012, seg=2))
    P.append(geo.box("cor2", (W + 0.05, D + 0.06, 0.035), (0, 0, 1.86), m, bevel=0.014, seg=3))
    arco = [(-0.60, 1.875), (0.60, 1.875), (0.60, 1.90)] + [
        (0.60 - 1.2 * i / 18, 1.90 + 0.115 * math.sin(math.pi * i / 18) ** 1.6) for i in range(1, 18)] + [(-0.60, 1.90)]
    P.append(geo.extrude("copete", arco, 0.03, m, "XZ", offset=-D / 2 + 0.035, bevel=0.007, seg=2))
    adorno = geo.sphere("adorno", 0.05, 14, 8, loc=(0, -D / 2 + 0.004, 1.945), mat=m, squash=0.7)
    for v in adorno.data.vertices:
        v.co.x *= 2.1
        v.co.y = (v.co.y - (-D / 2 + 0.004)) * 0.35 - D / 2 + 0.004
    P.append(adorno)
    for sx in (-1, 1):
        for y in (-D / 2 + 0.07, D / 2 - 0.07):
            P.append(geo.lathe("pata", [(0, 0), (0.026, 0), (0.044, 0.03), (0.046, 0.055), (0.030, 0.085), (0.034, 0.105)],
                               12, m, loc=(sx * (W / 2 - 0.08), y, 0)))
    yf = -(D - 0.04) / 2
    # cajón del zócalo
    P.append(geo.box("frente", (1.06, 0.022, 0.155), (0, -(D - 0.03) / 2 - 0.004, 0.255), mp, bevel=0.008, seg=2))
    for sx in (-1, 1):
        P.append(geo.lathe("pomo", [(0.007, 0), (0.007, 0.012), (0.016, 0.02), (0.017, 0.028), (0.0, 0.034)], 12, lat))
        P[-1].data.transform(Matrix.Translation((sx * 0.30, -(D - 0.03) / 2 - 0.014, 0.255)) @ Matrix.Rotation(math.pi / 2, 4, "X"))

    def hoja(x, w, z0, z1, luna=False):
        t, a = 0.024, 0.062
        y = yf - t / 2 + 0.004
        for sx in (-1, 1):
            P.append(geo.box("larg", (a, t, z1 - z0), (x + sx * (w - a) / 2, y, (z0 + z1) / 2), m, bevel=0.006, seg=2))
        for z in (z0 + a / 2, z1 - a / 2):
            P.append(geo.box("trav", (w - 2 * a + 0.004, t, a), (x, y, z), m, bevel=0.006, seg=2))
        iw, ih, zc = w - 2 * a, z1 - z0 - 2 * a, (z0 + z1) / 2
        if luna:
            P.append(cara("luna", iw, ih, (x, yf - 0.006, zc), me))
            for sx in (-1, 1):
                P.append(geo.box("junq", (0.012, 0.012, ih), (x + sx * (iw / 2 - 0.004), yf - 0.012, zc), lat, bevel=0.004, seg=1))
            for sz in (-1, 1):
                P.append(geo.box("junq", (iw, 0.012, 0.012), (x, yf - 0.012, zc + sz * (ih / 2 - 0.004)), lat, bevel=0.004, seg=1))
        else:
            P.append(geo.box("panel", (iw + 0.004, 0.012, ih + 0.004), (x, yf - 0.006, zc), mp))
            P.append(geo.box("panel2", (iw - 0.055, 0.016, ih - 0.055), (x, yf - 0.012, zc), mp, bevel=0.012, seg=2))
    hoja(0.0, 0.60, 0.405, 1.795, True)
    for sx in (-1, 1):
        hoja(sx * 0.458, 0.31, 0.405, 1.795)
    # bocallaves y llave
    for x in (0.27, -0.335):
        P.append(geo.box("boca", (0.022, 0.004, 0.052), (x, yf - 0.0225, 1.08), lat, bevel=0.0018, seg=1))
    P.append(geo.tube("llave", [(0.27, yf - 0.02, 1.08), (0.27, yf - 0.045, 1.08)], 0.0035, 6, mat=lat))
    P.append(geo.tube("ojo", [(0.27 + 0.011 * math.cos(a), yf - 0.05, 1.08 + 0.014 * math.sin(a)) for a in
                              [TAU * i / 10 for i in range(10)]], 0.003, 5, mat=lat, closed=True))
    col = export.col_boxes([((0, 0, 0.94), (W, D, 1.88))])
    root = estandar(n, P, 1024, "wood", col=col, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Armario de luna de los años 40-50: puerta central con espejo picado, dos hojas de cuarterones, cajón "
                     "de zócalo y copete, 1,37 x 0,60 x 2,0 m. Modelo propio."}


# =========================================================================== nevera
@pieza("fridge_old_01", surface="metal", category=CAT, render=vistas(232, 10))
def fridge_old_01():
    n = "fridge_old_01"
    W, D, H = 0.60, 0.56, 1.36
    esm = (0.74, 0.72, 0.63)

    def roce(nb, st):           # mugre de manos junto al tirador
        x, y, z = nb.sep(nb.P())
        d = nb.vmath("LENGTH", nb.comb(nb.mul(nb.add(x, 0.19), 1.0), 0.0, nb.mul(nb.sub(z, 0.93), 0.5)))
        k = nb.mul(nb.mr(d, 0.15, 0.02, smooth=True), nb.mr(nb.noise(scale=22, detail=5)[0], 0.35, 0.65))
        mats._apply(nb, st, nb.mul(k, 0.45), (0.34, 0.27, 0.17), 0.6)
    capas = [mats.chips(color=(0.07, 0.05, 0.04), amount=0.10, metal=0.0, rough=0.7, scale=9.0),
             mats.rust(amount=0.16, scale=6.0, bottom=0.35), mats.streaks(color=mats.RUST, amount=0.22, top=0.45, top_fade=0.4),
             mats.custom(roce), mats.dirt(amount=0.7, dist=0.05), mats.grime(height=0.30, amount=0.45),
             mats.dust(amount=0.45)]
    m = smart(n + "_esmalte", esm, 0.26, 0.0, var=0.05, bevel=0.003, layers=capas)
    cr = cromado(n + "_cromo")
    go = liso(n + "_goma", (0.10, 0.095, 0.085), 0.8, sucio=0.8)
    P = []

    def redondo(nm, w, h, d, y, z, r, mat, bisel, panza=0.0):
        """Cuerpo de esquinas redondas visto de frente, con el canto suavizado."""
        o = geo.extrude(nm, geo.rounded_rect_pts(w, h, r, 6, 0, z), d, mat, "XZ", offset=y + d, bevel=bisel, seg=3)
        if panza:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            for k in range(1, 6):
                for eje, tam, c in (((1, 0, 0), w, 0.0), ((0, 0, 1), h, z)):
                    p = Vector(eje) * (c + tam * (k / 6 - 0.5))
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=p, plane_no=Vector(eje))
            for v in bm.verts:
                if v.co.y < y + bisel * 1.5:
                    fx, fz = 1 - (2 * v.co.x / w) ** 2, 1 - (2 * (v.co.z - z) / h) ** 2
                    v.co.y -= panza * max(0, fx) ** 0.7 * max(0, fz) ** 0.5
            bm.to_mesh(o.data)
            bm.free()
            core.weighted_normals(o, 40)
        return o
    zc = 0.06 + (H - 0.06) / 2
    P.append(redondo("cuerpo", W, H - 0.06, D - 0.07, -D / 2 + 0.075, zc, 0.075, m, 0.018))
    P.append(redondo("junta", W - 0.03, H - 0.10, 0.02, -D / 2 + 0.058, zc, 0.065, go, 0.004))
    P.append(redondo("puerta", W - 0.006, H - 0.075, 0.058, -D / 2 + 0.004, zc, 0.075, m, 0.022, panza=0.014))
    P.append(geo.box("rodapie", (W - 0.08, D - 0.14, 0.08), (0, 0.02, 0.05), go))
    for sx in (-1, 1):
        for y in (-0.16, 0.20):
            P.append(geo.cylinder("pie", 0.02, 0.02, 10, (sx * 0.22, y, 0), go))
    yd = -D / 2 - 0.008
    # tirador de palanca cromado, con su placa
    P.append(geo.box("placa", (0.046, 0.010, 0.20), (-0.232, yd + 0.006, 0.93), cr, bevel=0.004, seg=2))
    tir = geo.tube("tirador", [(-0.232, yd - 0.004, 1.02), (-0.232, yd - 0.030, 1.012), (-0.231, yd - 0.040, 0.98),
                               (-0.229, yd - 0.042, 0.90), (-0.226, yd - 0.038, 0.83), (-0.224, yd - 0.030, 0.80)], 1.0, 8, mat=cr,
                   radii=[0.011, 0.013, 0.013, 0.012, 0.011, 0.007], profile=[(1.5 * a, 0.75 * b) for a, b in geo.circle_pts(1, 8)],
                   up_hint=(1, 0, 0))
    P.append(tir)
    # bisagras, moldura y anagrama inventado
    for z in (H - 0.12, 0.20):
        P.append(geo.box("bisagra", (0.02, 0.03, 0.06), (W / 2 - 0.004, -D / 2 + 0.05, z), cr, bevel=0.004, seg=1))
    P.append(geo.box("moldura", (0.30, 0.006, 0.010), (0.06, yd - 0.004, 1.175), cr, bevel=0.002, seg=1))
    t = geo.text_mesh("marca", "Nevasol", text2d.FONTS["script"], 0.082, 0.003, 0.0, mat=cr, resolution=2)
    t.data.transform(Matrix.Translation((0.06, yd - 0.002, 1.195)))
    P.append(t)
    # nota de la compra sujeta con un imán y otro imán suelto
    def nota(nb, st):
        x, _, z = nb.sep(nb.P())
        ren = nb.mr(nb.math("PINGPONG", z, 0.006), 0.0008, 0.0003)
        mats._apply(nb, st, nb.mul(ren, 0.4), (0.25, 0.35, 0.55))
        garab = nb.mul(nb.mr(nb.math("ABSOLUTE", nb.sub(nb.noise(nb.vscale(nb.P(), (90, 1, 160)), 1.0, 3)[0], 0.5)), 0.03, 0.01),
                       nb.mul(nb.mr(nb.math("PINGPONG", nb.add(z, 0.004), 0.012), 0.004, 0.005), nb.mr(x, 0.135, 0.125)))
        mats._apply(nb, st, garab, (0.05, 0.07, 0.22))
    pap = cara("nota", 0.085, 0.125, (0.10, yd - 0.0125, 0.93), mats.smart(
        n + "_papel", (0.80, 0.77, 0.66), 0.85, 0.0, var=0.05, bevel=0.0, layers=[mats.custom(nota)]), 3, 4)
    for v in pap.data.vertices:
        v.co.y -= 0.010 * max(0, (0.93 - v.co.z) / 0.0625) ** 2
    P.append(pap)
    P.append(geo.cylinder("iman", 0.013, 0.007, 12, (0, 0, 0), liso(n + "_iman", (0.55, 0.05, 0.04), 0.4), bevel=0.002))
    P[-1].data.transform(Matrix.Translation((0.10, yd - 0.008, 0.985)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    P.append(geo.cylinder("iman2", 0.016, 0.007, 12, (0, 0, 0), liso(n + "_iman2", (0.70, 0.48, 0.06), 0.4), bevel=0.002))
    P[-1].data.transform(Matrix.Translation((-0.06, yd - 0.010, 1.04)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    # trasera: condensador negro
    neg = liso(n + "_negro", (0.025, 0.025, 0.025), 0.6, 0.3, sucio=0.9)
    pts = []
    for k in range(9):
        z = 0.35 + k * 0.10
        s = 1 if k % 2 else -1
        pts += [(-s * 0.22, D / 2 + 0.022, z), (s * 0.22, D / 2 + 0.022, z)]
    P.append(geo.tube("serpentin", pts, 0.005, 4, mat=neg))
    for x in (-0.16, 0.0, 0.16):
        P.append(geo.box("varilla", (0.03, 0.012, 0.88), (x, D / 2 + 0.012, 0.75), neg))
    P.append(geo.cylinder("compresor", 0.075, 0.14, 14, (0.0, D / 2 - 0.02, 0.09), neg, bevel=0.03))
    col = export.col_boxes([((0, 0, H / 2), (W, D + 0.02, H))])
    root = estandar(n, P, 1024, "metal", col=col, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Nevera de los 60 de una puerta, esmalte crema con óxido y roces, tirador cromado y anagrama inventado "
                     "«Nevasol»; nota de la compra con un imán. 0,60 x 0,62 x 1,36 m. Modelo propio."}


# =========================================================================== televisor
def _tapa_rect(a, x0, y0, x1, y1):
    """Borra lo que hay en el rectángulo con el tono de su borde (filas y columnas vecinas)."""
    izq, der = a[y0:y1, x0 - 3:x0].mean(1), a[y0:y1, x1:x1 + 3].mean(1)
    t = np.linspace(0, 1, x1 - x0)[None, :, None]
    a[y0:y1, x0:x1] = izq[:, None] * (1 - t) + der[:, None] * t


@pieza("tv_old_01", surface="plastic", category=CAT, render=vistas(238, 12))
def tv_old_01():
    n = "tv_old_01"
    gfx = text2d.graphic(n + "_marca", 512, 128, [
        {"text": "Telbarrio", "font": "serif_bold_italic", "size": 96, "x": 256, "y": 26, "color": (0.05, 0.05, 0.05), "spacing": 1.05}])
    marca = _pix(gfx)

    def retoque(c, nr, o):
        for (x0, y0, x1, y1) in ((381, 710, 476, 730), (512, 752, 533, 848), (853, 40, 890, 122), (654, 748, 790, 846)):
            for a in (c, nr, o):
                _tapa_rect(a, x0, y0, x1, y1)
        # anagrama inventado en la chapita
        w, h = 72, 18
        k = marca[:, :, 3]
        ys = (np.arange(h) + 0.5) * 128 / h
        xs = (np.arange(w) + 0.5) * 512 / w
        al = np.zeros((h, w), np.float32)
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                al += k[np.clip(ys + dy, 0, 127).astype(int)][:, np.clip(xs + dx, 0, 511).astype(int)]
        al = np.rot90(al / 49)[..., None] * 0.9
        # chapa de imitación madera más cálida
        m = (c[..., 0] - c[..., 2] > 0.055)[..., None]
        c[..., :3] = np.where(m, c[..., :3] * np.array([1.25, 1.02, 0.80]), c[..., :3])
        for z, v in ((c, (0.80, 0.77, 0.68)), (o, (1.0, 0.5, 0.0))):     # letras pintadas sobre la chapita de metal
            z = z[799 - w // 2:799 + w // 2, 515:515 + h, :3]       # la chapita está tumbada en la textura
            z[:] = z * (1 - al) + np.array(v) * al
    root = directo(n, "Television_01", importar("Television_01"), 1024, 1920, "plastic",
                   export.col_boxes([((0, 0.0, 0.215), (0.60, 0.42, 0.43))]), lod1=0.4, retoque=retoque)
    return {"root": root, "collider": "box",
            "notes": "Televisor de tubo de los 70, chapa imitación madera, dos mandos; anagrama inventado «Telbarrio» (se borró el "
                     "original). 0,60 x 0,46 x 0,47 m. " + autoria("Television_01")}


# =========================================================================== banco de trabajo
@pieza("workbench_01", surface="wood", category=CAT, render=vistas(232, 18))
def workbench_01():
    n = "workbench_01"
    rng = random.Random(77)
    W, D, H = 1.70, 0.68, 0.88

    def gastada(nb, st):        # manchas de aceite y pintura en la tapa
        _, _, z = nb.sep(nb.P())
        arriba = nb.mul(nb.up(0.7, 0.95), nb.mr(z, H - 0.03, H - 0.01))
        mats._apply(nb, st, nb.mul(nb.mul(arriba, nb.mr(nb.noise(scale=4.0, detail=6)[0], 0.55, 0.66)), 0.75), (0.035, 0.028, 0.022), 0.55)
        d, col, _ = nb.voronoi(scale=17.0)
        got = nb.mul(nb.mr(d, 0.16, 0.13), nb.mr(nb.noise(scale=3.0)[0], 0.58, 0.60))
        mats._apply(nb, st, nb.mul(arriba, got), (0.45, 0.42, 0.36), 0.6)
    tapa = smart(n + "_tapa", (0.92, 0.80, 0.66), 0.75, 0.0, tex="rough_wood", tex_scale=0.9, tex_coords="duv", bump_tex=0.6, var=0.25, layers=[
        mats.edge_wear(color=(0.45, 0.32, 0.19), rough=0.85, metal=0.0, amount=0.5, radius=0.008), mats.custom(gastada),
        mats.dirt(amount=0.8, dist=0.05), mats.dust(amount=0.25)])
    pata = smart(n + "_pata", (0.62, 0.50, 0.38), 0.8, 0.0, tex="old_planks_02", tex_scale=1.0, tex_coords="duv", bump_tex=0.4, var=0.2, layers=[
        mats.edge_wear(color=(0.42, 0.30, 0.18), rough=0.85, metal=0.0, amount=0.45), mats.dirt(amount=0.8, dist=0.08),
        mats.grime(height=0.35, amount=0.7), mats.dust(amount=0.4)])
    tapa["veta"] = pata["veta"] = True
    hie = liso(n + "_hierro", (0.20, 0.19, 0.18), 0.5, 0.8, sucio=0.8, capas=[mats.rust(amount=0.35, scale=8.0)])
    P = []
    ys = [-D / 2 + 0.105, 0.0, D / 2 - 0.105]
    for k, y in enumerate(ys):
        o = geo.box("tablon", (W + rng.uniform(-0.012, 0.012), 0.212, 0.065), (rng.uniform(-0.006, 0.006), y, H - 0.0325 - rng.uniform(0, 0.004)),
                    tapa, bevel=0.007, seg=2)
        P.append(o)
    for sx in (-1, 1):
        for sy in (-1, 1):
            P.append(geo.box("pata", (0.09, 0.09, H - 0.065), (sx * (W / 2 - 0.10), sy * (D / 2 - 0.08), (H - 0.065) / 2), pata, bevel=0.006, seg=1))
        P.append(geo.box("trav", (0.045, D - 0.10, 0.10), (sx * (W / 2 - 0.10), 0, H - 0.125), pata, bevel=0.005, seg=1))
        P.append(geo.box("trav", (0.045, D - 0.25, 0.08), (sx * (W / 2 - 0.10), 0, 0.20), pata, bevel=0.005, seg=1))
    for sy in (-1, 1):
        P.append(geo.box("faldon", (W - 0.29, 0.035, 0.11), (0, sy * (D / 2 - 0.075), H - 0.125), pata, bevel=0.005, seg=1))
    for k in range(4):
        P.append(geo.box("balda", (W - 0.22, 0.125, 0.022), (rng.uniform(-0.01, 0.01), -0.205 + k * 0.137, 0.25), pata, bevel=0.003, seg=1))
    # cajón con tirador
    P.append(geo.box("cajon", (0.42, 0.025, 0.095), (0.30, -D / 2 + 0.052, H - 0.125), tapa, bevel=0.005, seg=1))
    P.append(geo.tube("asa", [(0.25, -D / 2 + 0.04, H - 0.12), (0.25, -D / 2 + 0.015, H - 0.125), (0.35, -D / 2 + 0.015, H - 0.125),
                              (0.35, -D / 2 + 0.04, H - 0.12)], 0.005, 6, mat=hie))
    # tornillo de banco (Poly Haven) en la esquina izquierda
    tor = core.join(importar("bench_vice_01"), "tornillo")
    escalar(tor, 0.92)
    aligerar(tor, 1500)
    fuente([tor])
    tor.data.transform(Matrix.Translation((-W / 2 + 0.26, -D / 2 + 0.13, H - 0.002)))
    tor["texel_weight"] = 1.6
    P.append(tor)
    # bote de brochas, trapo y martillo
    lata = liso(n + "_lata", (0.52, 0.51, 0.48), 0.4, 0.9, sucio=0.7, capas=[mats.rust(amount=0.3, scale=10)])
    P.append(geo.lathe("bote", [(0, 0.004), (0.043, 0.004), (0.043, 0.0), (0.046, 0.0), (0.046, 0.115), (0.043, 0.118), (0.042, 0.112),
                                (0.042, 0.02), (0, 0.02)], 18, lata, loc=(0.56, 0.17, H)))
    man = [liso(n + "_mango%d" % i, c, 0.5) for i, c in enumerate(((0.50, 0.30, 0.10), (0.45, 0.06, 0.04)))]
    cer = liso(n + "_cerda", (0.12, 0.09, 0.06), 0.9)
    for k, (a, inc) in enumerate(((0.4, 0.16), (2.4, 0.20), (4.4, 0.12))):
        d = Vector((math.cos(a) * inc, math.sin(a) * inc, 1)).normalized()
        b = Vector((0.56, 0.17, H + 0.022)) - Vector((math.cos(a), math.sin(a), 0)) * 0.015
        P.append(geo.tube("mango", [b, b + d * 0.14], 0.006, 6, mat=man[k % 2]))
        P.append(geo.tube("cerda", [b + d * 0.14, b + d * 0.165, b + d * 0.21], 1.0, 8, mat=cer, radii=[0.011, 0.012, 0.010]))
    P.append(geo.tube("mmart", [(0.05, -0.06, H + 0.014), (0.30, 0.02, H + 0.014)], 0.011, 8, mat=man[0]))
    cab = geo.box("cabeza", (0.025, 0.11, 0.026), (0, 0, 0), hie, bevel=0.005, seg=2)
    cab.data.transform(Matrix.Translation((0.30, 0.02, H + 0.015)) @ Matrix.Rotation(math.atan2(0.08, 0.25), 4, "Z"))
    P.append(cab)
    col = export.col_boxes([((0, 0, H / 2), (W, D, H)), ((-W / 2 + 0.26, -D / 2 + 0.12, H + 0.09), (0.19, 0.36, 0.18))])
    root = estandar(n, P, 1024, "wood", col=col, bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "box",
            "notes": "Banco de trabajo de tablones, 1,70 x 0,68 m, tapa a 0,88 m, con tornillo de banco, cajón, balda baja, bote de "
                     "brochas y martillo. Modelo propio; tornillo: " + autoria("bench_vice_01")}


# =========================================================================== modelos directos de Poly Haven
def _caja(objs, encoge=(1, 1, 1), sube=0.0):
    """Colisión de caja; se calcula antes de fijar el pivote, en el mismo sitio que la malla."""
    mn, mx = core.world_bounds(objs)
    c, s = (mn + mx) / 2, mx - mn
    return export.col_boxes([((c.x, c.y, c.z + sube), (s.x * encoge[0], s.y * encoge[1], s.z * encoge[2]))])


@pieza("barrel_wine_01", surface="wood", category=CAT, render=vistas(235, 14))
def barrel_wine_01():
    n = "barrel_wine_01"
    objs = importar("wine_barrel_01")
    ob = sin_ocultas(core.join(objs, "b"))
    col = core.join([geo.lathe("c", [(0, 0), (0.29, 0), (0.365, 0.30), (0.365, 0.57), (0.29, 0.87), (0, 0.87)], 10)], "COL")
    root = directo(n, "wine_barrel_01", [ob], 1024, 5000, "wood", col, lod1=0.28)
    return {"root": root, "collider": "mesh",
            "notes": "Barril de vino de roble con aros, 0,74 x 0,87 m, de pie (sirve de mesa alta). " + autoria("wine_barrel_01")}


@pieza("ladder_wood_01", surface="wood", category=CAT, render=vistas(215, 10))
def ladder_wood_01():
    n = "ladder_wood_01"
    objs = importar("wooden_ladder")
    girar(objs, 90)
    escalar(objs, (1, 1, 1.12))
    mn, mx = core.world_bounds(objs)
    cy = (mn.y + mx.y) / 2
    # dos hojas inclinadas: cada una en tres cajas escalonadas
    cajas = []
    for k in range(4):
        z = 0.18 + k * 0.36
        ab = (1 - z / 1.62) * (mx.y - mn.y - 0.12) / 2
        for s in (-1, 1):
            cajas.append((((mn.x + mx.x) / 2, cy + s * ab, z), (mx.x - mn.x, 0.16, 0.37)))
    root = directo(n, "wooden_ladder", objs, 512, 3200, "wood", export.col_boxes(cajas))
    return {"root": root, "collider": "box",
            "notes": "Escalera de tijera de madera vieja, abierta, 1,5 m de alto; los peldaños miran a +Z. " + autoria("wooden_ladder")}


@pieza("toolbox_01", surface="metal", category=CAT, render=vistas(228, 24))
def toolbox_01():
    n = "toolbox_01"
    objs = importar("metal_toolbox")
    escalar(objs, 1.12)
    col = _caja(objs, (1, 0.8, 1))

    def sin_marca(c, nr, o):    # la chapa redonda pierde su rótulo y queda como una estrella lisa
        y, x = np.ogrid[:c.shape[0], :c.shape[1]]
        m = np.clip((25.0 - np.hypot(x - 221, y - 80)) / 3.0, 0, 1)[..., None]
        gris = np.array([0.50, 0.50, 0.49]) * (0.9 + 0.2 * np.random.default_rng(5).random(c.shape[:2] + (1,)))
        c[..., :3] = c[..., :3] * (1 - m) + gris * m
        nr[..., :3] = nr[..., :3] * (1 - m) + np.array([0.5, 0.5, 1.0]) * m
    root = directo(n, "metal_toolbox", objs, 512, 4200, "metal", col, retoque=sin_marca)
    return {"root": root, "collider": "box",
            "notes": "Caja de herramientas de chapa verde, abierta y con su bandeja, 0,45 m de ancho. " + autoria("metal_toolbox")}


@pieza("mirror_old_01", surface="glass", category=CAT,
          render=dict(VISTA, kind="wall", lift=1.2, views=[dict(az=250, elev=4, margin=1.4)]))
def mirror_old_01():
    n = "mirror_old_01"
    objs = importar("ornate_mirror_01")
    escalar(objs, 1.15)
    root = directo(n, "ornate_mirror_01", objs, 512, 2600, "glass", None, pivote="wall")
    return {"root": root, "collider": None,
            "notes": "Espejo de pared con marco dorado de medio punto, 0,56 x 0,86 m, luna picada (metal pulido: refleja la sonda de "
                     "la sala). Pivote de pared: espalda en z = 0, y = 0 abajo. " + autoria("ornate_mirror_01")}


@pieza("rocking_chair_01", surface="wood", category=CAT, render=vistas(228, 14))
def rocking_chair_01():
    n = "rocking_chair_01"
    objs = importar("Rockingchair_01")
    mn, _ = core.world_bounds(objs)
    col = export.col_boxes([((0, -0.06, mn.z + 0.22), (0.60, 0.62, 0.44)), ((0, 0.24, mn.z + 0.68), (0.54, 0.22, 0.60))])
    root = directo(n, "Rockingchair_01", objs, 512, 5200, "wood", col, lod1=0.28)
    return {"root": root, "collider": "box",
            "notes": "Mecedora de madera oscura, 0,71 x 0,83 x 1,0 m. " + autoria("Rockingchair_01")}


@pieza("basket_wicker_01", surface="wood", category=CAT, render=vistas(228, 30))
def basket_wicker_01():
    n = "basket_wicker_01"
    objs = importar("wicker_basket_01")
    escalar(objs, (1.15, 1.15, 1.35))

    def clara(c, nr, o):         # mimbre pelado: el original sale casi negro a la sombra
        c[..., :3] = np.clip(c[..., :3], 0, 1) ** 0.72 * np.array([1.0, 0.95, 0.86])
        o[..., 0] = 0.35 + 0.65 * o[..., 0]
    root = directo(n, "wicker_basket_01", objs, 512, 6000, "wood", None, lod1=0.25, retoque=clara, ao_base=0.1)
    return {"root": root, "collider": None,
            "notes": "Cesta baja de mimbre, 0,44 x 0,34 x 0,16 m, vacía. Sin colisión. " + autoria("wicker_basket_01")}


@pieza("pot_enamel_01", surface="metal", category=CAT, render=vistas(228, 20))
def pot_enamel_01():
    n = "pot_enamel_01"
    objs = importar("pot_enamel_01")
    ob = sin_ocultas(core.join(objs, "o"))
    root = directo(n, "pot_enamel_01", [ob], 512, 2400, "metal", None, lod1=0.25)
    return {"root": root, "collider": None,
            "notes": "Olla de porcelana marrón con tapa y dibujo de llamas, 0,26 x 0,18 m. Sin colisión. " + autoria("pot_enamel_01")}


@pieza("pan_brass_01", surface="metal", category=CAT, render=vistas(228, 30))
def pan_brass_01():
    n = "pan_brass_01"
    objs = importar("brass_pan_01")
    escalar(objs, 1.25)
    root = directo(n, "brass_pan_01", objs, 512, 1600, "metal", None, lod1=0.3)
    return {"root": root, "collider": None,
            "notes": "Sartén de latón con mango de madera hacia -Z, 0,24 x 0,56 m. Sin colisión. " + autoria("brass_pan_01")}


@pieza("jug_ceramic_01", surface="ceramic", category=CAT, render=vistas(250, 14))
def jug_ceramic_01():
    n = "jug_ceramic_01"
    objs = importar("jug_01")

    def crema(c, nr, o):
        c[..., :3] *= np.array([0.86, 0.83, 0.74])
    root = directo(n, "jug_01", objs, 512, 1900, "ceramic", None, lod1=0.3, retoque=crema)
    return {"root": root, "collider": None,
            "notes": "Jarra de loza con ramo de tulipanes, 0,28 x 0,21 m. Sin colisión. " + autoria("jug_01")}


@pieza("stove_old_01", surface="metal", category=CAT, render=vistas(232, 16))
def stove_old_01():
    n = "stove_old_01"
    objs = importar("electric_stove", quita=("sheet", "grid", "hinge"))
    ob = core.join(objs, "s")
    # el cristal del horno se vuelve opaco (el interior no se ve): una sola llamada de dibujo
    ob = sin_ocultas(ob)
    col = export.col_boxes([((0, -0.01, 0.425), (0.50, 0.62, 0.85))])

    def sin_rotulo(c, nr, o):   # fuera el nombre del mando y la etiqueta de la trasera
        t = np.linspace(0, 1, 12)[None, :, None]
        for a in (c, nr, o):
            a[988:1015, 677:689] = a[988:1015, 676:677] * (1 - t) + a[988:1015, 689:690] * t
            a[276:302, 15:31] = a[276:302, 40:56]
    root = directo(n, "electric_stove", [ob], 1024, 4600, "metal", col, retoque=sin_rotulo)
    return {"root": root, "collider": "box",
            "notes": "Cocina de cuatro fuegos con horno, esmalte blanco con óxido, 0,50 x 0,65 x 0,86 m. " + autoria("electric_stove")}


@pieza("suitcase_old_01", surface="leather", category=CAT, render=vistas(232, 16))
def suitcase_old_01():
    n = "suitcase_old_01"
    objs = [o for o in importar("vintage_suitcase", quita=("suitcase_02",))]
    ob = sin_ocultas(core.join(objs, n + "_src"))
    aligerar(ob, 2600)
    fuente([ob], tinte=(1.9, 1.15, 0.85))
    mn, mx = core.world_bounds([ob])
    col = export.col_boxes([(tuple((mn + mx) / 2), (mx.x - mn.x, 0.20, mx.z - mn.z))])
    root = estandar(n, [ob], 512, "leather", col=col, bake_kw=dict(ao_dist=0.15))
    return {"root": root, "collider": "box",
            "notes": "Maleta vieja de cuero, de pie y cerrada, 0,69 x 0,24 x 0,57 m. " + autoria("vintage_suitcase")}


@pieza("hand_truck_01", surface="metal", category=CAT, render=vistas(228, 12))
def hand_truck_01():
    n = "hand_truck_01"
    objs = importar("hand_truck")
    ob = sin_ocultas(core.join(objs, "c"))
    mn, mx = core.world_bounds([ob])
    col = export.col_boxes([((0, mx.y - 0.16, 0.65), (0.46, 0.16, 1.30)), ((0, (mn.y + mx.y) / 2 - 0.05, 0.10), (0.56, 0.60, 0.20))])

    def sin_etiqueta(c, nr, o):
        for a in (c, nr, o):
            a[983:1021, 814:852] = a[983:1021, 772:810]
    root = directo(n, "hand_truck", [ob], 512, 3600, "metal", col, retoque=sin_etiqueta)
    return {"root": root, "collider": "box",
            "notes": "Carretilla de almacén roja, desconchada, 0,59 x 0,69 x 1,40 m. " + autoria("hand_truck")}


@pieza("shelf_wood_01", surface="wood", category=CAT, render=vistas(228, 10))
def shelf_wood_01():
    n = "shelf_wood_01"
    objs = importar("wooden_bookshelf_worn")
    escalar(objs, (0.86, 0.68, 0.94))
    W, D, H = 1.18, 0.39, 1.94
    z = [h * 0.94 for h in (0.10, 0.38, 0.66, 0.95, 1.27, 1.65, 2.04)]
    cajas = [((0, 0, h), (W, D, 0.035)) for h in z] + [((s * (W / 2 - 0.03), 0, H / 2), (0.06, D, H)) for s in (-1, 1)]
    mn, mx = core.world_bounds(objs)
    cajas.append(((0, mx.y - 0.02, H / 2), (W, 0.03, H)))

    def calido(c, nr, o):
        c[..., :3] = c[..., :3] * np.array([0.92, 0.80, 0.68])
    root = directo(n, "wooden_bookshelf_worn", objs, 1024, 3200, "wood", export.col_boxes(cajas), retoque=calido)
    return {"root": root, "collider": "box",
            "notes": "Estantería de madera gastada, 1,18 x 0,40 x 1,94 m. Baldas a 0,10, 0,37, 0,63, 0,90, 1,20 y 1,56 m, útiles "
                     "1,05 x 0,34 m. " + autoria("wooden_bookshelf_worn")}


# =========================================================================== radio de válvulas
@pieza("radio_old_01", surface="wood", category=CAT, render=vistas(238, 14))
def radio_old_01():
    n = "radio_old_01"
    W, D, H = 0.46, 0.20, 0.29
    dial = text2d.graphic(n + "_dial", 1024, 256, [
        {"rect": (0, 0, 1024, 256), "color": (0.055, 0.045, 0.03)}]
        + [{"rect": (40, y, 984, y + 3), "color": (0.75, 0.62, 0.30)} for y in (64, 128, 192)]
        + [{"rect": (60 + i * 22.4, y + 3, 62 + i * 22.4, y + (16 if i % 5 == 0 else 9)), "color": (0.8, 0.68, 0.36)}
           for y in (64, 128, 192) for i in range(42)]
        + [{"text": t, "font": "narrow_bold", "size": 34, "x": 110 + i * 160, "y": y + 22, "color": (0.86, 0.76, 0.46)}
           for y, r in ((64, ("Almería", "Cádiz", "Oporto", "Orán", "Argel", "Roma")),
                        (128, ("540", "700", "900", "1100", "1300", "1500")),
                        (192, ("Lisboa", "Vigo", "Bilbao", "París", "Génova", "Viena"))) for i, t in enumerate(r)])
    mad = madera(n + "_madera", (0.135, 0.052, 0.019), 0.25, escala=0.8, uso=0.5, polvo=0.25)
    lat = liso(n + "_laton", (0.55, 0.39, 0.15), 0.32, 1.0, sucio=0.9)
    marfil = liso(n + "_marfil", (0.62, 0.54, 0.38), 0.35, sucio=0.8)

    def trama(nb, st):          # tela del altavoz, con hilo dorado
        x, _, z = nb.sep(nb.P())
        a = nb.mul(nb.math("SINE", nb.mul(x, 1500.0)), nb.math("SINE", nb.mul(z, 1500.0)))
        k = nb.mr(a, -0.2, 0.5)
        mats._apply(nb, st, nb.mul(k, 0.55), (0.42, 0.29, 0.11), 0.7)
        l = nb.mr(nb.math("PINGPONG", nb.add(x, z), 0.011), 0.0016, 0.0008)
        mats._apply(nb, st, nb.mul(l, 0.8), (0.55, 0.42, 0.18), 0.6)
        st.h = nb.add(st.h, nb.mul(k, 0.12))
    tela = smart(n + "_tela", (0.16, 0.085, 0.035), 0.9, 0.0, bevel=0.0, var=0.1, layers=[mats.custom(trama), mats.dirt(amount=0.6, dist=0.04)])
    md = smart(n + "_cristal", (0.05, 0.04, 0.03), 0.12, 0.0, var=0.0, bevel=0.0, layers=[
        mats.decal(dial, mats.vec_plane("X", "Z", -0.195, 0.195, 0.052, 0.112), rough=0.12), mats.dust(amount=0.3)])
    P = [geo.extrude("mueble", [(-W / 2, 0.014), (W / 2, 0.014)] + [
        (W / 2 - 0.065 + 0.065 * math.cos(a), H - 0.065 + 0.065 * math.sin(a)) for a in [math.radians(d) for d in range(0, 91, 15)]] + [
        (-W / 2 + 0.065 - 0.065 * math.sin(a), H - 0.065 + 0.065 * math.cos(a)) for a in [math.radians(d) for d in range(0, 91, 15)]],
        D, mad, "XZ", offset=D / 2, bevel=0.008, seg=2)]
    yf = -D / 2
    P.append(geo.extrude("marco", geo.rounded_rect_pts(0.418, 0.146, 0.03, 4, 0, 0.196), 0.010, mad, "XZ", offset=yf + 0.004, bevel=0.004, seg=2))
    P.append(geo.extrude("tela", geo.rounded_rect_pts(0.392, 0.120, 0.022, 4, 0, 0.196), 0.003, tela, "XZ", offset=yf - 0.0045, bevel=0.0))
    P.append(geo.box("marcod", (0.412, 0.010, 0.078), (0, yf - 0.002, 0.082), lat, bevel=0.003, seg=1))
    P.append(cara("dial", 0.392, 0.062, (0, yf - 0.0095, 0.082), md))
    P[-1]["texel_weight"] = 2.6
    P.append(geo.box("aguja", (0.0022, 0.002, 0.052), (0.045, yf - 0.0102, 0.082), liso(n + "_rojo", (0.6, 0.05, 0.03), 0.4)))
    for x in (-0.15, -0.05, 0.05, 0.15):
        P.append(geo.box("listel", (0.004, 0.006, 0.12), (x, yf - 0.009, 0.196), lat, bevel=0.0015, seg=1))
    for x in (-0.185, 0.185):
        k = geo.lathe("mando", [(0.0215, 0), (0.0215, 0.007), (0.018, 0.010), (0.0175, 0.021), (0.014, 0.024), (0, 0.024)], 18, marfil)
        k.data.transform(Matrix.Translation((x, yf - 0.002, 0.030)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        P.append(k)
    for x in (-0.06, -0.02, 0.02, 0.06):
        P.append(geo.box("tecla", (0.032, 0.014, 0.014), (x, yf - 0.006, 0.030), marfil, bevel=0.004, seg=2))
    for x in (-0.19, 0.19):
        for y in (-0.07, 0.07):
            P.append(geo.cylinder("pie", 0.012, 0.016, 10, (x, y, 0), liso(n + "_goma", (0.05, 0.05, 0.05), 0.8)))
    P.append(geo.box("trasera", (W - 0.05, 0.004, H - 0.06), (0, D / 2 + 0.001, H / 2 + 0.004), liso(n + "_carton", (0.16, 0.10, 0.055), 0.9)))
    t = geo.text_mesh("marca", "Ondalba", text2d.FONTS["script"], 0.026, 0.0014, 0.0, mat=lat, resolution=2)
    t.data.transform(Matrix.Translation((0.10, yf - 0.0088, 0.146)))
    P.append(t)
    root = estandar(n, P, 1024, "wood", col=export.col_boxes([((0, 0, H / 2), (W, D, H))]),
                        bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": "box",
            "notes": "Radio de válvulas de los 50 en mueble de madera, dial con emisoras y anagrama inventado «Ondalba». "
                     "0,46 x 0,21 x 0,29 m, para encima de un mueble. Modelo propio."}


# =========================================================================== ventilador de mesa
@pieza("fan_desk_01", surface="metal", category=CAT, render=vistas(236, 10))
def fan_desk_01():
    n = "fan_desk_01"
    ver = smart(n + "_verde", (0.18, 0.30, 0.25), 0.35, 0.0, var=0.06, layers=[
        mats.chips(color=(0.35, 0.34, 0.32), amount=0.22, metal=0.7), mats.edge_wear(amount=0.45), mats.dirt(amount=0.7, dist=0.03),
        mats.dust(amount=0.6)])
    cr = smart(n + "_cromo", (0.60, 0.59, 0.56), 0.28, 1.0, var=0.15, var_scale=20, bevel=0.0)
    neg = liso(n + "_negro", (0.04, 0.04, 0.045), 0.5)
    R, zc, y0 = 0.165, 0.30, -0.035
    P = [geo.lathe("base", [(0, 0), (0.105, 0), (0.112, 0.008), (0.108, 0.022), (0.080, 0.036), (0.045, 0.048), (0.024, 0.062), (0.018, 0.10),
                            (0.016, 0.20), (0.024, 0.215), (0, 0.225)], 24, ver)]
    P.append(geo.box("inter", (0.024, 0.016, 0.012), (0, -0.088, 0.036), neg, bevel=0.003, seg=1))
    mot = geo.lathe("motor", [(0, -0.075), (0.030, -0.073), (0.050, -0.055), (0.056, -0.02), (0.056, 0.035), (0.045, 0.05), (0.014, 0.055), (0.010, 0.075)], 20, ver)
    mot.data.transform(Matrix.Translation((0, y0 + 0.07, zc)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    P.append(mot)
    P.append(geo.box("horq", (0.05, 0.05, 0.07), (0, y0 + 0.07, zc - 0.065), ver, bevel=0.012, seg=2))
    # palas: tres hojas alabeadas
    pala = liso(n + "_pala", (0.45, 0.46, 0.44), 0.35, 0.9, sucio=0.8)
    for k in range(3):
        bm = bmesh.new()
        filas = []
        for i in range(6):
            r = 0.022 + (R - 0.042) * i / 5
            an = 0.42 + 0.42 * math.sin(math.pi * min(1, i / 5 * 0.85 + 0.12))
            filas.append([bm.verts.new((r * math.cos(a0), r * math.sin(a0), 0.022 * (t - 0.5) * 2 * (0.55 + 0.45 * i / 5)))
                          for t in (0, 0.33, 0.66, 1) for a0 in [(t - 0.5) * 2 * an + 0.10 * i / 5]])
        for i in range(5):
            for j in range(3):
                bm.faces.new([filas[i][j], filas[i + 1][j], filas[i + 1][j + 1], filas[i][j + 1]])
        o = core.obj_from_bmesh("pala", bm, pala)
        core.solidify(o, 0.0014, offset=0)
        core.smooth(o, 60)
        o.data.transform(Matrix.Translation((0, y0 - 0.022, zc)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(k * TAU / 3 + 0.3, 4, "Z"))
        P.append(o)
    cubo = geo.lathe("cubo", [(0.024, -0.02), (0.024, 0.012), (0.014, 0.024), (0, 0.026)], 14, cr)
    cubo.data.transform(Matrix.Translation((0, y0 - 0.022, zc)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    P.append(cubo)

    def anillo(r, y, g, nseg=28):
        P.append(geo.tube("aro", [(r * math.cos(TAU * i / nseg), y, zc + r * math.sin(TAU * i / nseg)) for i in range(nseg)], g, 4, mat=cr, closed=True))
    anillo(R, y0 - 0.02, 0.0038, 32)
    anillo(R * 0.985, y0 - 0.052, 0.0020)
    anillo(R * 0.60, y0 - 0.068, 0.0016, 20)
    anillo(R * 0.60, y0 + 0.022, 0.0016, 20)
    N = 26
    for k in range(N):
        a = TAU * k / N
        ca, sa = math.cos(a), math.sin(a)
        for pts in ([(0.030, -0.071), (R * 0.60, -0.068), (R * 0.93, -0.058), (R * 0.985, -0.046), (R, -0.02)],
                    [(0.050, 0.030), (R * 0.60, 0.022), (R * 0.94, 0.004), (R, -0.02)]):
            o = geo.tube("vari", [(r * ca, y0 + y, zc + r * sa) for r, y in pts], 0.0013, 3, mat=cr, caps=False, up_hint=(sa, 0.01, -ca))
            o["uv_share"] = "vari%d" % len(pts)
            P.append(o)
    ch = geo.lathe("chapa", [(0.034, 0), (0.034, 0.003), (0.028, 0.006), (0, 0.008)], 20, ver)
    ch.data.transform(Matrix.Translation((0, y0 - 0.070, zc)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    P.append(ch)
    P.append(geo.tube("cable", [(0, 0.10, 0.012), (0.01, 0.14, 0.004), (0.05, 0.18, 0.004), (0.10, 0.19, 0.004)], 0.003, 6, mat=neg))
    root = estandar(n, P, 512, "metal", col=export.col_boxes([((0, 0, 0.23), (0.30, 0.20, 0.46))]),
                        bake_kw=dict(ao_dist=0.08))
    return {"root": root, "collider": "box",
            "notes": "Ventilador de mesa de los 60, chapa verde con jaula cromada, 0,33 x 0,47 m, quieto. Modelo propio."}


# =========================================================================== montón de libros
@pieza("books_stack_01", surface="paper", category=CAT, render=vistas(238, 22))
def books_stack_01():
    n = "books_stack_01"
    rng = random.Random(41)
    libros = [("HISTORIA DE LA MAR", (0.10, 0.035, 0.025), 0.235, 0.165, 0.044), ("El huerto y la acequia", (0.05, 0.10, 0.055), 0.22, 0.155, 0.032),
              ("DICCIONARIO", (0.14, 0.09, 0.035), 0.225, 0.16, 0.052), ("Cuentos del faro", (0.05, 0.075, 0.14), 0.20, 0.135, 0.024),
              ("COCINA DE CUCHARA", (0.45, 0.34, 0.16), 0.205, 0.14, 0.028), ("Aritmética II", (0.30, 0.09, 0.04), 0.19, 0.13, 0.018),
              ("La casa de las tres llaves", (0.32, 0.30, 0.25), 0.18, 0.115, 0.022)]
    pag = smart(n + "_paginas", (0.62, 0.52, 0.36), 0.95, 0.0, var=0.15, var_scale=20, bevel=0.0, layers=[
        mats.custom(lambda nb, st: mats._apply(nb, st, nb.mul(nb.mr(nb.noise(nb.vscale(nb.P(), (3, 3, 900)), 1.0, 2)[0], 0.45, 0.6), 0.5),
                                               (0.34, 0.26, 0.16), None, None, -0.1))])
    P, z = [], 0.0
    for i, (tit, c, a, b, g) in enumerate(libros):
        rot = Matrix.Translation((rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012), z)) @ Matrix.Rotation(
            rng.uniform(-0.30, 0.30) + (math.pi if i in (3,) else 0), 4, "Z")
        dorado = i in (0, 2, 3)
        gf = text2d.graphic("%s_%d" % (n, i), 512, 64, [
            {"text": tit, "font": ("serif_bold", "gothic_demi", "narrow_bold")[i % 3], "size": 40, "x": 256, "y": 18,
             "color": (0.62, 0.45, 0.16) if dorado else (0.75, 0.70, 0.58)}] + [
            {"rect": (x, 0, x + 5, 64), "color": (0.62, 0.45, 0.16)} for x in (10, 497)])
        cub = smart(n + "_t%d" % i, c, 0.6, 0.0, tex="brown_leather" if dorado else "rough_linen", tex_mode="tint", tex_scale=0.5,
                         bump_tex=0.2, var=0.12, var_scale=8, bevel=0.0, layers=[
                             mats.decal(gf, mats.vec_plane("X", "Z", -a / 2 + 0.008, a / 2 - 0.008, 0.002, g - 0.002), rough=0.4, wear=0.25, wear_scale=60,
                                        mask_fn=lambda nb, b=b: nb.mr(nb.sep(nb.P())[1], -b / 2 + 0.008, -b / 2 + 0.006)),
                             mats.edge_wear(color=(0.45, 0.36, 0.24), rough=0.9, metal=0.0, amount=0.5, radius=0.003, scale=40),
                             mats.dirt(amount=0.4, dist=0.02), mats.dust(amount=0.4)])
        t = 0.0032
        tapas = []
        for zz in (t / 2, g - t / 2):
            tapas.append(geo.box("tapa", (a, b, t), (0, 0, zz), cub, bevel=0.0012, seg=1))
        lomo = geo.extrude("lomo", [(-b / 2 - 0.004 + 0.004 * abs(2 * k / 6 - 1) ** 2, g * k / 6) for k in range(7)] + [(-b / 2 + 0.004, g), (-b / 2 + 0.004, 0)],
                           a, cub, "YZ", offset=-a / 2, bevel=0.0)
        hojas = geo.box("hojas", (a - 0.010, b - 0.008, g - 2 * t), (0, 0.001, g / 2), pag)
        for o in tapas + [lomo, hojas]:
            # el rótulo se calcula en el sistema del libro: se hornea cada libro con coordenadas propias
            o["libro"] = i
            o["texel_weight"] = 2.4 if o is lomo else 0.7
        P.append((tapas + [lomo, hojas], rot))
        z += g + 0.0006
    # el horneado usa coordenadas de objeto: se gira la proyección con el libro en vez de mover la malla a mano
    todo = []
    for objs, rot in P:
        inv = rot.inverted()
        for o in objs:
            m = o.data.materials[0]
            if m.name.startswith(n + "_t") and not m.get("girado"):
                m["girado"] = 1
                nt = m.node_tree
                tc = [x for x in nt.nodes if x.type == "TEX_COORD"][0]
                dest = [l.to_socket for l in list(nt.links) if l.from_node == tc and l.from_socket.name == "Object"]
                mp = nt.nodes.new("ShaderNodeMapping")
                mp.inputs["Location"].default_value = inv.to_translation()
                mp.inputs["Rotation"].default_value = inv.to_euler()
                nt.links.new(tc.outputs["Object"], mp.inputs[0])
                for d in dest:
                    nt.links.new(mp.outputs[0], d)
            o.data.transform(rot)
            todo.append(o)
    root = estandar(n, todo, 512, "paper", col=None, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.05))
    return {"root": root, "collider": None,
            "notes": "Siete libros viejos apilados (lomos a +Z, títulos inventados), 0,25 x 0,19 x 0,22 m. Sin colisión. Modelo propio."}


# =========================================================================== silla de enea
@pieza("chair_rush_01", surface="wood", category=CAT, render=vistas(232, 16))
def chair_rush_01():
    n = "chair_rush_01"
    mad = madera(n + "_madera", (0.30, 0.165, 0.080), 0.5, escala=0.8, uso=0.6, polvo=0.3)
    W1, W0, D, zs = 0.42, 0.36, 0.36, 0.445       # ancho delante y detrás, fondo, altura del asiento

    def pata(p0, p1, h0, tope):
        a, b = Vector(p0), Vector(p1)
        d = b - a
        perf = [(0.0, 0.013), (0.03, 0.017), (0.15, 0.0185), (0.17, 0.0145), (0.185, 0.0195), (0.20, 0.0145), (0.215, 0.018), (0.93, 0.018)]
        if tope:
            perf = [(x * h0, r) for x, r in perf] + [(h0 + 0.02, 0.0175), (0.955, 0.0150), (0.963, 0.011), (0.975, 0.0165), (0.992, 0.0135), (1.0, 0.004)]
        else:
            perf = perf[:-1] + [(0.985, 0.0185), (1.0, 0.012)]
        P.append(geo.tube("pata", [a + d * t for t, _ in perf], 1.0, 9, mat=mad, radii=[r for _, r in perf], up_hint=(1, 0, 0), smooth_angle=50))
    P = []
    f = [(-W1 / 2, -D / 2, 0), (W1 / 2, -D / 2, 0)]
    for x, y, _ in f:
        pata((x, y, 0), (x, y, zs + 0.012), 1.0, False)
    for s in (-1, 1):
        pata((s * W0 / 2, D / 2 - 0.015, 0), (s * (W0 / 2 + 0.008), D / 2 + 0.085, 0.94), 0.47, True)

    def tras(s, z):
        t = z / 0.94
        return Vector((s * (W0 / 2 + 0.008 * t), D / 2 - 0.015 + 0.10 * t, z))
    # travesaños
    for z in (0.13, 0.25):
        P.append(geo.tube("trav", [(-W1 / 2, -D / 2, z + 0.02), (0, -D / 2, z + 0.02), (W1 / 2, -D / 2, z + 0.02)], 1.0, 7, mat=mad, radii=[0.008, 0.012, 0.008]))
        for s in (-1, 1):
            a, b = Vector((s * W1 / 2, -D / 2, z)), tras(s, z)
            P.append(geo.tube("trav", [a, (a + b) / 2, b], 1.0, 7, mat=mad, radii=[0.008, 0.012, 0.008]))
    P.append(geo.tube("trav", [tras(-1, 0.2), tras(1, 0.2)], 0.010, 7, mat=mad))
    # travesaños del respaldo, curvados
    for z, h in ((0.62, 0.052), (0.73, 0.052), (0.845, 0.068)):
        a, b = tras(-1, z), tras(1, z)
        pts = [a.lerp(b, t) + Vector((0, 0.028 * math.sin(math.pi * t), 0)) for t in [i / 8 for i in range(9)]]
        prof = [(-h / 2, -0.005), (h / 2 - 0.006, -0.005), (h / 2, 0.0), (h / 2 - 0.006, 0.005), (-h / 2, 0.005)]
        P.append(geo.tube("resp", pts, 1.0, mat=mad, profile=prof, up_hint=(0, 0, 1), smooth_angle=40))

    # asiento de enea: cuatro triángulos de cordón que se juntan en aspa
    def enea(nb, st):
        x, y, _ = nb.sep(nb.P())
        ancho = nb.mr(y, -D / 2, D / 2, W1 / 2 + 0.015, W0 / 2 + 0.015, clamp=False)
        u = nb.math("DIVIDE", nb.math("ABSOLUTE", x), ancho)
        v = nb.math("DIVIDE", nb.math("ABSOLUTE", y), D / 2 + 0.018)
        lado = nb.mr(nb.sub(u, v), -0.004, 0.004)            # 1 = triángulos laterales (cordones a lo largo de y)
        e = nb.mixf(lado, nb.mul(v, D / 2 + 0.018), nb.mul(u, W1 / 2 + 0.015))
        e = nb.add(e, nb.mul(nb.sub(nb.noise(scale=30, detail=2)[0], 0.5), 0.0016))
        c = nb.math("ABSOLUTE", nb.math("SINE", nb.mul(e, math.pi / 0.0068)))
        tor = nb.noise(nb.vscale(nb.P(), (260, 260, 50)), 1.0, 2)[0]
        mats._apply(nb, st, nb.mul(nb.mr(c, 0.55, 0.05), 0.85), (0.11, 0.065, 0.025), 0.95)
        mats._apply(nb, st, nb.mul(nb.mr(tor, 0.5, 0.7), 0.35), (0.62, 0.46, 0.22))
        mats._apply(nb, st, nb.mul(nb.mr(nb.noise(scale=7, detail=4)[0], 0.52, 0.7), 0.45), (0.22, 0.14, 0.06))
        st.h = nb.add(st.h, nb.mul(c, 0.55))
    me = smart(n + "_enea", (0.44, 0.30, 0.125), 0.8, 0.0, var=0.18, var_scale=9, bevel=0.0, bump_dist=0.005,
                    layers=[mats.custom(enea), mats.dirt(amount=0.5, dist=0.03)])
    bm = bmesh.new()
    N = 10
    lados = {}
    for cara, sg in (("arr", 1), ("ab", -1)):
        g = []
        for j in range(N + 1):
            y = -1 + 2 * j / N
            w = (W1 * (1 - (y + 1) / 2) + W0 * (y + 1) / 2) / 2 + 0.012
            fila = []
            for i in range(N + 1):
                x = -1 + 2 * i / N
                borde = max(abs(x), abs(y))
                zz = zs - 0.012 + sg * (0.017 * math.sqrt(max(0.0, 1 - borde ** 6))) - 0.012 * (1 - x * x) * (1 - y * y)
                fila.append(bm.verts.new((x * w, y * (D / 2 + 0.014), zz)))
            g.append(fila)
        for j in range(N):
            for i in range(N):
                q = [g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]]
                bm.faces.new(q if sg > 0 else q[::-1])
        lados[cara] = g
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    P.append(core.smooth(core.obj_from_bmesh("enea", bm, me), 70))
    P[-1]["texel_weight"] = 1.5
    # el cordón envuelve los cuatro largueros del asiento
    e = [Vector((-W1 / 2, -D / 2, zs - 0.014)), Vector((W1 / 2, -D / 2, zs - 0.014)), tras(1, zs - 0.014), tras(-1, zs - 0.014)]
    for i in range(4):
        P.append(geo.tube("larg", [e[i], e[(i + 1) % 4]], 0.0165, 8, mat=me, caps=False))
    col = export.col_boxes([((0, 0, 0.225), (0.42, 0.40, 0.45)), ((0, D / 2 + 0.05, 0.70), (0.40, 0.06, 0.48))])
    root = estandar(n, P, 1024, "wood", col=col, bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": "box",
            "notes": "Silla de enea de respaldo de tablillas, patas torneadas, 0,46 x 0,49 x 0,94 m, asiento a 0,45 m. Modelo propio."}


# =========================================================================== lámparas
def _pantalla(P, mat, r0, r1, z0, z1, fru=36, lat=None):
    """Pantalla de tela plisada (doble cara) con sus aros."""
    for s, d in ((1, 0.0), (-1, 0.0022)):
        o = geo.lathe("pant", [(r0 - d, z0), (r0 + (r1 - r0) * 0.5 - d, (z0 + z1) / 2), (r1 - d, z1)], fru, mat, smooth_angle=80)
        for v in o.data.vertices:
            a = math.atan2(v.co.y, v.co.x)
            k = 1 + 0.010 * math.cos(a * fru / 2)
            v.co.x *= k
            v.co.y *= k
        if s < 0:
            o.data.flip_normals()
        P.append(o)
    for r, z in ((r0, z0), (r1, z1)):
        P.append(geo.tube("aro", [(r * math.cos(TAU * i / 24), r * math.sin(TAU * i / 24), z) for i in range(24)], 0.004, 5, mat=lat or mat, closed=True))


def _tela_pantalla(n, color):
    def plisado(nb, st):
        x, y, z = nb.sep(nb.P())
        a = nb.math("ARCTAN2", y, x)
        w = nb.math("SINE", nb.mul(a, 72.0))
        st.h = nb.add(st.h, nb.mul(w, 0.25))
        mats._apply(nb, st, nb.mul(nb.mr(w, 0.3, -0.9), 0.25), tuple(c * 0.55 for c in color))
        mats._apply(nb, st, nb.mul(nb.mr(nb.noise(scale=6, detail=5)[0], 0.55, 0.75), 0.4), tuple(c * 0.6 for c in (0.62, 0.45, 0.22)))
    return smart(n, color, 0.9, 0.0, tex="rough_linen", tex_mode="tint", tex_scale=0.6, bump_tex=0.2, var=0.06, bevel=0.0,
                      layers=[mats.custom(plisado), mats.dust(amount=0.3)])


@pieza("lamp_table_01", surface="ceramic", category=CAT, render=vistas(235, 8))
def lamp_table_01():
    n = "lamp_table_01"
    lat = liso(n + "_laton", (0.50, 0.35, 0.14), 0.32, 1.0, sucio=0.8)

    def franja(nb, st):         # loza vidriada con dos franjas y ramitas azules
        x, y, z = nb.sep(nb.P())
        for z0, g in ((0.070, 0.0022), (0.077, 0.001), (0.196, 0.0022), (0.189, 0.001)):
            mats._apply(nb, st, nb.mr(nb.math("ABSOLUTE", nb.sub(z, z0)), g, g * 0.7), (0.05, 0.09, 0.26))
        a = nb.mul(nb.math("ARCTAN2", y, x), 7 / TAU)
        u = nb.sub(nb.math("PINGPONG", a, 0.5), 0.25)
        t = nb.mul(nb.sub(z, 0.133), 18.0)
        on = nb.add(nb.mul(nb.math("SINE", nb.mul(t, 5.0)), 0.07), 0.0)
        k = nb.mr(nb.math("ABSOLUTE", nb.sub(u, on)), 0.028, 0.018)
        mats._apply(nb, st, nb.mul(k, nb.mr(nb.math("ABSOLUTE", t), 0.86, 0.80)), (0.06, 0.12, 0.32))
        h = nb.mul(nb.math("ABSOLUTE", nb.math("SINE", nb.mul(t, 9.0))), nb.mr(nb.math("ABSOLUTE", nb.sub(u, on)), 0.125, 0.10))
        mats._apply(nb, st, nb.mul(nb.mr(h, 0.62, 0.70), nb.mr(nb.math("ABSOLUTE", t), 0.80, 0.74)), (0.06, 0.12, 0.32))
    loza = smart(n + "_loza", (0.72, 0.69, 0.60), 0.14, 0.0, var=0.05, bevel=0.0, layers=[mats.custom(franja), mats.dirt(amount=0.4, dist=0.03)])
    P = [geo.lathe("pie", [(0, 0), (0.062, 0), (0.064, 0.010), (0.052, 0.016), (0, 0.016)], 24, lat),
         geo.lathe("cuerpo", [(0.046, 0.016), (0.054, 0.030), (0.080, 0.070), (0.094, 0.115), (0.090, 0.155), (0.064, 0.196), (0.036, 0.222), (0.028, 0.240),
                              (0.030, 0.248), (0, 0.250)], 28, loza),
         geo.lathe("cuello", [(0.018, 0.248), (0.018, 0.262), (0.007, 0.268), (0.007, 0.33), (0.017, 0.332), (0.017, 0.375), (0, 0.378)], 12, lat),
         geo.sphere("bombilla", 0.028, 12, 8, (0, 0, 0.408), liso(n + "_vidrio", (0.75, 0.72, 0.62), 0.12), 1.25)]
    _pantalla(P, _tela_pantalla(n + "_tela", (0.62, 0.50, 0.32)), 0.165, 0.095, 0.285, 0.485, lat=lat)
    for k in range(3):
        a = TAU * k / 3
        P.append(geo.tube("radio", [(0.015 * math.cos(a), 0.015 * math.sin(a), 0.372), (0.1 * math.cos(a), 0.1 * math.sin(a), 0.47)], 0.0018, 4, mat=lat))
    P.append(geo.tube("cable", [(0, 0.06, 0.006), (0.02, 0.10, 0.004), (0.07, 0.13, 0.004), (0.12, 0.13, 0.004)], 0.0028, 6, mat=liso(n + "_cable", (0.30, 0.22, 0.12), 0.6)))
    root = estandar(n, P, 512, "ceramic", col=None, bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": None, "lights": [{"type": "point", "pos": [0, 0.41, 0], "color": [1.0, 0.72, 0.42], "intensity": 4, "distance": 4}],
            "notes": "Lámpara de mesilla de loza pintada con pantalla plisada, 0,33 x 0,49 m, apagada (la bombilla está a y = 0,41). "
                     "Sin colisión. Modelo propio."}


@pieza("lamp_floor_01", surface="metal", category=CAT, render=vistas(235, 6))
def lamp_floor_01():
    n = "lamp_floor_01"
    lat = liso(n + "_laton", (0.46, 0.32, 0.12), 0.34, 1.0, sucio=0.9, capas=[mats.rust(amount=0.08, scale=12)])
    mad = madera(n + "_madera", (0.15, 0.065, 0.028), 0.32, escala=0.8)
    P = [geo.lathe("base", [(0, 0), (0.140, 0), (0.146, 0.012), (0.138, 0.024), (0.095, 0.034), (0.050, 0.045), (0.026, 0.060)], 28, mad),
         geo.lathe("fuste", [(0.020, 0.055), (0.022, 0.10), (0.031, 0.13), (0.020, 0.16), (0.017, 0.20), (0.0165, 0.62), (0.026, 0.65), (0.034, 0.685),
                             (0.026, 0.72), (0.017, 0.75), (0.0155, 1.18), (0.024, 1.20), (0.014, 1.225)], 16, mad),
         geo.lathe("portal", [(0.016, 1.22), (0.016, 1.235), (0.007, 1.24), (0.007, 1.32), (0.018, 1.322), (0.018, 1.37), (0, 1.374)], 12, lat),
         geo.sphere("bombilla", 0.031, 12, 8, (0, 0, 1.405), liso(n + "_vidrio", (0.75, 0.72, 0.62), 0.12), 1.25)]
    tela = _tela_pantalla(n + "_tela", (0.55, 0.40, 0.20))
    _pantalla(P, tela, 0.225, 0.125, 1.265, 1.535, 40, lat)
    # fleco de cordoncillo
    fl = geo.lathe("fleco", [(0.224, 1.225), (0.226, 1.265)], 72, liso(n + "_fleco", (0.36, 0.20, 0.07), 0.95, bevel=0.0), smooth_angle=80)
    for i, v in enumerate(fl.data.vertices):
        if v.co.z < 1.24:
            v.co.z -= 0.012 * (i % 2)
    fi = core.duplicate(fl, "flecoi")
    fi.data.flip_normals()
    P += [fl, fi]
    P.append(geo.tube("cable", [(0, 0.13, 0.012), (0.02, 0.19, 0.004), (0.10, 0.25, 0.004), (0.17, 0.25, 0.004)], 0.003, 6, mat=liso(n + "_cable", (0.10, 0.08, 0.06), 0.6)))
    root = estandar(n, P, 512, "wood", col=export.col_boxes([((0, 0, 0.75), (0.20, 0.20, 1.50))]), bake_kw=dict(ao_dist=0.15))
    return {"root": root, "collider": "box", "lights": [{"type": "point", "pos": [0, 1.40, 0], "color": [1.0, 0.72, 0.42], "intensity": 7, "distance": 6}],
            "notes": "Lámpara de pie torneada con pantalla plisada y flecos, 0,46 x 1,54 m, apagada (la bombilla está a y = 1,40). Modelo propio."}


# =========================================================================== perchero de pie
@pieza("coat_rack_01", surface="wood", category=CAT, render=vistas(235, 6))
def coat_rack_01():
    n = "coat_rack_01"
    mad = madera(n + "_madera", (0.115, 0.045, 0.020), 0.28, escala=0.9, uso=0.5)
    P = [geo.lathe("poste", [(0, 0.16), (0.018, 0.165), (0.024, 0.20), (0.021, 0.42), (0.020, 1.20), (0.020, 1.66), (0.026, 1.69), (0.014, 1.715), (0.024, 1.745),
                             (0.018, 1.775), (0, 1.785)], 14, mad)]

    def curva(pts, a, r, g=8):
        c, s = math.cos(a), math.sin(a)
        q = []
        for i in range(len(pts) - 1):        # Catmull-Rom
            p = [Vector((*pts[max(0, min(len(pts) - 1, i + k))], 0)) for k in (-1, 0, 1, 2)]
            for j in range(4):
                t = j / 4
                q.append(0.5 * ((2 * p[1]) + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3))
        q.append(Vector((*pts[-1], 0)))
        return geo.tube("curva", [(v.x * c, v.x * s, v.y) for v in q], r, g, mat=mad, up_hint=(-s, c, 0))
    for k in range(4):
        P.append(curva([(0.022, 0.62), (0.028, 0.46), (0.075, 0.30), (0.17, 0.20), (0.245, 0.10), (0.265, 0.014)], math.pi / 4 + k * math.pi / 2, 0.0135))
    P.append(geo.tube("aro", [(0.135 * math.cos(TAU * i / 28), 0.135 * math.sin(TAU * i / 28), 0.245) for i in range(28)], 0.009, 6, mat=mad, closed=True))
    for k in range(6):
        a = k * TAU / 6 + 0.2
        P.append(curva([(0.020, 1.40), (0.060, 1.44), (0.110, 1.53), (0.105, 1.62), (0.130, 1.70), (0.185, 1.715), (0.205, 1.76)], a, 0.0095, 7))
        P.append(curva([(0.052, 1.43), (0.105, 1.415), (0.150, 1.44), (0.160, 1.49)], a, 0.0085, 6))
        c, s = math.cos(a), math.sin(a)
        P.append(geo.sphere("bola", 0.0145, 8, 6, (0.205 * c, 0.205 * s, 1.765), mad))
        P.append(geo.sphere("bola", 0.012, 8, 6, (0.160 * c, 0.160 * s, 1.495), mad))
    # paraguas colgado
    neg = liso(n + "_tela", (0.018, 0.018, 0.022), 0.85, sucio=0.5)
    ang = 0.2 + TAU / 6 * 4
    c, s = math.cos(ang), math.sin(ang)
    bx, by = 0.150 * c, 0.150 * s
    par = geo.lathe("paraguas", [(0, 0.56), (0.004, 0.62), (0.020, 0.70), (0.030, 0.95), (0.034, 1.14), (0.022, 1.18), (0.006, 1.19)], 16, neg, loc=(bx * 1.15, by * 1.15, 0))
    for v in par.data.vertices:
        dx, dy = v.co.x - bx * 1.15, v.co.y - by * 1.15
        a = math.atan2(dy, dx) + v.co.z * 5
        k = 1 + 0.22 * math.cos(8 * a)
        v.co.x, v.co.y = bx * 1.15 + dx * k, by * 1.15 + dy * k
    P.append(par)
    P.append(geo.tube("mango", [(bx * 1.15, by * 1.15, 1.18), (bx * 1.15, by * 1.15, 1.40)] + [
        (bx * 1.15 - (0.028 - 0.028 * math.cos(t)) * c, by * 1.15 - (0.028 - 0.028 * math.cos(t)) * s, 1.40 + 0.030 * math.sin(t)) for t in (0.5, 1.0, 1.57, 2.1, 2.6, 3.14)],
        0.0075, 7, mat=madera(n + "_mango", (0.30, 0.15, 0.05), 0.3, escala=0.4)))
    root = estandar(n, P, 512, "wood", col=export.col_boxes([((0, 0, 0.12), (0.42, 0.42, 0.24)), ((0, 0, 0.95), (0.12, 0.12, 1.65))]),
                        bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": "box",
            "notes": "Perchero de pie de madera curvada con un paraguas colgado, 0,43 x 0,42 x 1,77 m. Modelo propio."}


# =========================================================================== botijo
@pieza("botijo_01", surface="ceramic", category=CAT, render=vistas(238, 12))
def botijo_01():
    n = "botijo_01"

    def torno(nb, st):          # estrías del torno, sudor y cal
        _, _, z = nb.sep(nb.P())
        st.h = nb.add(st.h, nb.mul(nb.math("SINE", nb.mul(z, 900.0)), 0.10))
        hum = nb.mul(nb.mr(nb.add(z, nb.mul(nb.noise(scale=11, detail=4)[0], 0.09)), 0.150, 0.125, smooth=True), 0.6)
        mats._apply(nb, st, hum, (0.44, 0.25, 0.13), 0.75)
        mats._apply(nb, st, nb.mul(nb.mr(nb.noise(scale=26, detail=5)[0], 0.58, 0.72), 0.55), (0.80, 0.72, 0.60), 0.95)
    bar = smart(n + "_barro", (0.62, 0.41, 0.25), 0.88, 0.0, var=0.12, var_scale=7, micro=0.05, micro_scale=160, bevel=0.0,
                     layers=[mats.custom(torno), mats.dirt(amount=0.4, dist=0.02)])
    cu = [(0, 0), (0.062, 0), (0.066, 0.004), (0.064, 0.012), (0.085, 0.035), (0.106, 0.070), (0.112, 0.105), (0.104, 0.140), (0.080, 0.170), (0.048, 0.190),
          (0.026, 0.200), (0, 0.203)]
    P = [geo.lathe("cuerpo", cu[:4] + suave(cu[3:]), 36, bar, smooth_angle=60)]
    # asa de aro arriba, boca ancha a un lado y pitorro al otro
    P.append(geo.tube("asa", [(0.050 * math.cos(a), 0, 0.196 + 0.062 * math.sin(a)) for a in [math.radians(d) for d in range(-30, 211, 12)]], 1.0, 9, mat=bar,
                      profile=[(1.35 * x, 0.9 * y) for x, y in geo.circle_pts(0.0115, 9)], up_hint=(0, 1, 0)))
    boca = geo.lathe("boca", [(0.021, 0), (0.017, 0.022), (0.020, 0.036), (0.025, 0.042), (0.024, 0.045), (0.018, 0.042), (0.014, 0.030), (0, 0.028)], 16, bar, smooth_angle=70)
    boca.data.transform(Matrix.Translation((-0.078, 0, 0.160)) @ Matrix.Rotation(-0.75, 4, "Y"))
    pit = geo.lathe("pitorro", [(0.019, 0), (0.012, 0.022), (0.0085, 0.050), (0.0075, 0.060), (0.004, 0.061), (0.003, 0.054), (0, 0.053)], 14, bar, smooth_angle=70)
    pit.data.transform(Matrix.Translation((0.080, 0, 0.158)) @ Matrix.Rotation(0.72, 4, "Y"))
    P += [boca, pit]
    root = estandar(n, P, 512, "ceramic", col=None, bake_kw=dict(ao_dist=0.06))
    return {"root": root, "collider": None, "notes": "Botijo de barro, 0,24 x 0,22 x 0,27 m, pitorro hacia +X. Sin colisión. Modelo propio."}


# =========================================================================== extintor
@pieza("extinguisher_01", surface="metal", category=CAT,
          render=dict(VISTA, kind="wall", lift=0.9, views=[dict(az=245, elev=6, margin=1.4)]))
def extinguisher_01():
    n = "extinguisher_01"
    et = text2d.graphic(n + "_etq", 512, 512, [
        {"rect": (0, 0, 512, 512), "color": (0.78, 0.76, 0.70)}, {"rect": (0, 400, 512, 512), "color": (0.55, 0.03, 0.02)},
        {"text": "EXTINTOR", "font": "narrow_bold", "size": 104, "x": 256, "y": 424, "color": (0.85, 0.83, 0.78)},
        {"text": "POLVO SECO · 6 kg", "font": "narrow_bold", "size": 46, "x": 256, "y": 344, "color": (0.05, 0.05, 0.05)}]
        + [it for k, t in enumerate(("Quite el pasador", "Apunte a la base", "Apriete la maneta")) for it in (
            {"rect": (30, 228 - k * 92, 110, 308 - k * 92), "color": (0.55, 0.03, 0.02), "radius": 10},
            {"text": str(k + 1), "font": "narrow_bold", "size": 70, "x": 70, "y": 244 - k * 92, "color": (0.85, 0.83, 0.78)},
            {"text": t, "font": "narrow", "size": 42, "x": 130, "y": 254 - k * 92, "color": (0.05, 0.05, 0.05), "align": "LEFT"})]
        + [{"text": "Timbrado 03·88 - Extintores La Peña", "font": "narrow", "size": 24, "x": 256, "y": 8, "color": (0.15, 0.15, 0.15)}])
    r, yc = 0.078, -0.105
    rojo = smart(n + "_rojo", (0.42, 0.016, 0.010), 0.32, 0.0, var=0.06, bevel=0.002, layers=[
        mats.decal(et, lambda nb: nb.comb(nb.mr(nb.math("ARCTAN2", nb.sep(nb.P())[0], nb.mul(nb.add(nb.sep(nb.P())[1], -yc), -1.0)), -1.0, 1.0, 0, 1, clamp=False),
                                          nb.mr(nb.sep(nb.P())[2], 0.155, 0.325, 0, 1, clamp=False), 0.0), rough=0.4, wear=0.06,
                   mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], yc + 0.01, yc)),
        mats.chips(color=(0.35, 0.34, 0.33), amount=0.12, metal=0.7), mats.rust(amount=0.10, scale=8), mats.dirt(amount=0.6, dist=0.04), mats.dust(amount=0.5)])
    neg = liso(n + "_negro", (0.022, 0.022, 0.022), 0.6, sucio=0.8)
    lat = liso(n + "_laton", (0.50, 0.36, 0.15), 0.38, 1.0, sucio=0.8)
    gal = liso(n + "_soporte", (0.45, 0.45, 0.44), 0.5, 0.9, sucio=0.8, capas=[mats.rust(amount=0.2, scale=9)])
    P = [geo.lathe("cuerpo", [(0, 0.012), (0.060, 0.012), (0.062, 0), (0.069, 0), (0.075, 0.012), (r, 0.03), (r, 0.36), (0.072, 0.40), (0.052, 0.432), (0.028, 0.448),
                              (0.020, 0.455), (0.020, 0.466), (0, 0.466)], 26, rojo, loc=(0, yc, 0)),
         geo.lathe("valvula", [(0.024, 0.462), (0.024, 0.482), (0.017, 0.486), (0.017, 0.520), (0, 0.522)], 12, lat, loc=(0, yc, 0))]
    P.append(geo.box("maneta1", (0.024, 0.125, 0.012), (0, yc - 0.045, 0.514), neg, bevel=0.003, seg=1))
    m2 = geo.box("maneta2", (0.024, 0.135, 0.010), (0, -0.05, 0), neg, bevel=0.003, seg=1)
    m2.data.transform(Matrix.Translation((0, yc, 0.532)) @ Matrix.Rotation(-0.26, 4, "X"))
    P.append(m2)
    P.append(geo.tube("pasador", [(0.024 + 0.013 * math.cos(a), yc - 0.02, 0.524 + 0.013 * math.sin(a)) for a in [TAU * i / 12 for i in range(12)]], 0.0016, 5, mat=gal, closed=True))
    man = geo.lathe("manometro", [(0.015, 0), (0.017, 0.004), (0.017, 0.012), (0.013, 0.014), (0, 0.013)], 14, lat)
    man.data.transform(Matrix.Translation((0.016, yc, 0.500)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    P.append(man)
    P.append(geo.tube("manguera", [(-0.018, yc, 0.500), (-0.050, yc - 0.004, 0.502), (-0.085, yc - 0.012, 0.470), (-0.098, yc - 0.020, 0.40), (-0.097, yc - 0.024, 0.28),
                                   (-0.092, yc - 0.024, 0.19)], 0.0095, 8, mat=neg))
    P.append(geo.lathe("boquilla", [(0, 0.12), (0.010, 0.12), (0.017, 0.085), (0.020, 0.085), (0.013, 0.13), (0.013, 0.185), (0.011, 0.20)], 12, neg, loc=(-0.092, yc - 0.024, 0)))
    # soporte de pared
    P.append(geo.box("pletina", (0.045, 0.005, 0.26), (0, -0.0025, 0.33), gal, bevel=0.0012, seg=1))
    P.append(geo.box("gancho", (0.030, 0.10, 0.004), (0, -0.05, 0.457), gal))
    P.append(geo.tube("cincho", [((r + 0.002) * math.cos(a), yc + (r + 0.002) * math.sin(a), 0.10) for a in [TAU * i / 24 for i in range(24)]], 1.0, mat=gal,
                      profile=[(-0.010, -0.0012), (0.010, -0.0012), (0.010, 0.0012), (-0.010, 0.0012)], closed=True, up_hint=(0, 0, 1)))
    P.append(geo.box("cuna", (0.03, 0.03, 0.02), (0, -0.015, 0.10), gal))
    root = estandar(n, P, 512, "metal", col=export.col_boxes([((0, yc, 0.26), (0.19, 0.17, 0.52))]), pivot="wall",
                        bake_kw=dict(ao_dist=0.08, ground=False))
    return {"root": root, "collider": "box",
            "notes": "Extintor de polvo colgado de su soporte, con etiqueta inventada («Extintores La Peña»), 0,21 x 0,56 m. Pivote de pared: "
                     "espalda en z = 0, y = 0 en la base del extintor (colócalo a 0,9-1,1 m). Modelo propio."}


# =========================================================================== mesa camilla
@pieza("table_camilla_01", surface="fabric", category=CAT, render=vistas(235, 20))
def table_camilla_01():
    n = "table_camilla_01"
    R, H = 0.45, 0.74
    seg = 96
    rng = random.Random(9)
    fase = [rng.uniform(0, TAU) for _ in range(4)]

    def faldon(rad, zt, zb, amp, nplie, filas):
        anillos = [[(0, 0, zt)] * seg]
        for r in (rad * 0.5, rad * 0.93):
            anillos.append([(r * math.cos(TAU * i / seg), r * math.sin(TAU * i / seg), zt) for i in range(seg)])
        for k in range(1, 5):
            a = math.pi / 2 * k / 4
            anillos.append([((rad * 0.93 + rad * 0.07 * math.sin(a)) * math.cos(TAU * i / seg), (rad * 0.93 + rad * 0.07 * math.sin(a)) * math.sin(TAU * i / seg),
                             zt - 0.03 * (1 - math.cos(a))) for i in range(seg)])
        for k in range(1, filas + 1):
            t = k / filas
            fila = []
            for i in range(seg):
                a = TAU * i / seg
                w = (math.cos(nplie * a + fase[0] + 0.5 * math.sin(3 * a + fase[1])) + 0.45 * math.cos((nplie * 2 + 1) * a + fase[2])) / 1.45
                r = rad + 0.012 + amp * (t ** 0.75) * (0.55 + w)
                fila.append((r * math.cos(a), r * math.sin(a), zt - 0.03 - (zt - 0.03 - zb) * t))
            anillos.append(fila)
        o = geo.loft("faldon", list(reversed(anillos)), None, smooth_angle=85)
        core.merge_by_distance(o, 1e-5)
        return o
    falda = faldon(R, H, 0.012, 0.055, 13, 6)
    pano = faldon(R + 0.006, H + 0.006, H - 0.16, 0.018, 13, 2)

    def flores(nb, st):         # tapete de cretona
        x, y, z = nb.sep(nb.P())
        a = nb.mul(nb.math("ARCTAN2", y, x), 0.52)
        u = nb.comb(a, nb.mul(z, 1.0), 0.0)
        for e, c, r in ((9.0, (0.48, 0.12, 0.09), 0.26), (13.0, (0.52, 0.36, 0.10), 0.20), (17.0, (0.10, 0.17, 0.08), 0.24)):
            d, _, _ = nb.voronoi(u, e, rand=0.8, dims="3D")
            pet = nb.add(d, nb.mul(nb.sub(nb.noise(u, e * 5, 2)[0], 0.5), 0.35))
            mats._apply(nb, st, nb.mul(nb.mr(pet, r, r - 0.05), 0.85), c)
    mf = smart(n + "_cretona", (0.30, 0.20, 0.115), 0.95, 0.0, tex="rough_linen", tex_mode="tint", tex_scale=0.9, bump_tex=0.35, var=0.08, bevel=0.0,
                    layers=[mats.custom(flores), mats.dirt(amount=0.4, dist=0.05), mats.grime(height=0.12, amount=0.5)])

    def ganchillo(nb, st):      # tapete de ganchillo: puntos en anillos
        x, y, z = nb.sep(nb.P())
        r = nb.add(nb.vmath("LENGTH", nb.comb(x, y, 0.0)), nb.mr(z, H, H - 0.17, 0.0, 0.17))
        a = nb.math("ARCTAN2", y, x)
        k = nb.mul(nb.math("ABSOLUTE", nb.math("SINE", nb.mul(r, 260.0))), nb.math("ABSOLUTE", nb.math("SINE", nb.mul(a, 60.0))))
        mats._apply(nb, st, nb.mul(nb.mr(k, 0.42, 0.30), 0.55), (0.30, 0.22, 0.14), 0.95)
        ros = nb.math("SINE", nb.add(nb.mul(a, 12.0), nb.mul(r, 40.0)))
        mats._apply(nb, st, nb.mul(nb.mr(ros, 0.55, 0.7), 0.35), (0.42, 0.33, 0.22))
        st.h = nb.add(st.h, nb.mul(k, 0.5))
    mp = smart(n + "_ganchillo", (0.74, 0.69, 0.57), 0.95, 0.0, var=0.06, bevel=0.0, layers=[mats.custom(ganchillo), mats.dirt(amount=0.3, dist=0.03)])
    core.set_material(falda, mf)
    core.set_material(pano, mp)
    for o in (falda, pano):
        o["uv_mode"], o["uv_angle"] = "smart", 75
    bm = bmesh.new()             # la tapa de la falda no se ve bajo el tapete
    bm.from_mesh(falda.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z > H - 0.004], context="FACES")
    bm.to_mesh(falda.data)
    bm.free()
    root = estandar(n, [falda, pano], 512, "fabric", col=core.join([geo.cylinder("c", R + 0.03, H, 12)], "COL"),
                        bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": "mesh",
            "notes": "Mesa camilla con faldas de cretona floreada y tapete de ganchillo, 1,07 m de diámetro con las faldas, tablero a 0,73 m. Modelo propio."}
