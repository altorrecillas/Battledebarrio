"""Banco de aspecto en Blender: monta la malla tal cual (sin texturas) y la fotografía.
   gpu.sh blender -t 3 -P costa_veh/prueba.py -- mp_coche_01 [--nivel 0] [--modo franjas|foto|alambre] [--v 34d,lado] [--out carpeta]"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from costa_veh import modelos, monta  # noqa: E402
from lib import core  # noqa: E402

HDRI = os.path.join(core.CACHE, "hdri", "venice_sunset_2k.hdr")


def objeto(nombre, d, mat):
    me = bpy.data.meshes.new(nombre)
    n, m = len(d["P"]), len(d["T"])
    me.vertices.add(n)
    me.vertices.foreach_set("co", d["P"].ravel())
    me.loops.add(m * 3)
    me.loops.foreach_set("vertex_index", d["T"].ravel().astype(np.int32))
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, m * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    a = me.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.repeat(d["ao"], 4).astype(np.float32))
    uv = me.uv_layers.new(name="UVMap")
    U = d["UV"].copy()
    U[:, 1] = 1 - U[:, 1]
    uv.data.foreach_set("uv", U[d["T"].ravel()].ravel().astype(np.float32))
    me.polygons.foreach_set("use_smooth", np.ones(m, bool))
    me.normals_split_custom_set_from_vertices([tuple(v) for v in d["N"]])
    ob = bpy.data.objects.new(nombre, me)
    core.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def material(nombre, modo, color=(0.10, 0.16, 0.26)):
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    if modo == "franjas":
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Reflection"], sep.inputs[0])
        asin = nt.nodes.new("ShaderNodeMath"); asin.operation = "ARCSINE"
        nt.links.new(sep.outputs[2], asin.inputs[0])
        mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = 46
        nt.links.new(asin.outputs[0], mu.inputs[0])
        si = nt.nodes.new("ShaderNodeMath"); si.operation = "SINE"
        nt.links.new(mu.outputs[0], si.inputs[0])
        mm = nt.nodes.new("ShaderNodeMapRange")
        mm.inputs[1].default_value, mm.inputs[2].default_value = -0.12, 0.12
        mm.inputs[3].default_value, mm.inputs[4].default_value = 0.02, 0.8
        nt.links.new(si.outputs[0], mm.inputs[0])
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(mm.outputs[0], em.inputs[0])
        nt.links.new(em.outputs[0], out.inputs[0])
        return m
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = 0.35
    p.inputs["Metallic"].default_value = 0.35
    p.inputs["Coat Weight"].default_value = 1
    p.inputs["Coat Roughness"].default_value = 0.03
    if nombre == "glass":
        p.inputs["Base Color"].default_value = (0.02, 0.03, 0.03, 1)
        p.inputs["Roughness"].default_value = 0.02
        p.inputs["Metallic"].default_value = 0
        p.inputs["Alpha"].default_value = 0.55
    if nombre == "lente":
        p.inputs["Base Color"].default_value = (0.5, 0.5, 0.52, 1)
        p.inputs["Alpha"].default_value = 0.35
    if nombre == "comun":
        p.inputs["Base Color"].default_value = (0.03, 0.03, 0.032, 1)
        p.inputs["Roughness"].default_value = 0.55
        p.inputs["Coat Weight"].default_value = 0
    if modo == "alambre":
        w = nt.nodes.new("ShaderNodeWireframe"); w.use_pixel_size = True; w.inputs[0].default_value = 0.7
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
        nt.links.new(w.outputs[0], mx.inputs[0])
        mx.inputs[6].default_value, mx.inputs[7].default_value = (0.5, 0.52, 0.55, 1), (0, 0, 0, 1)
        nt.links.new(mx.outputs[2], p.inputs["Base Color"])
        p.inputs["Coat Weight"].default_value = 0
        p.inputs["Metallic"].default_value = 0
        p.inputs["Roughness"].default_value = 0.8
    return m


def escena(sol_az=300.0, sol_alt=35.0, fuerza=0.5, suelo=0.18):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    nt = w.node_tree
    bg = nt.nodes["Background"]
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(HDRI, check_existing=True)
    nt.links.new(env.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = fuerza
    me = bpy.data.meshes.new("suelo")
    me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("suelo", me)
    core.link(o)
    m = bpy.data.materials.new("suelo")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (suelo, suelo, suelo * 0.97, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    me.materials.append(m)
    ld = bpy.data.lights.new("sol", "SUN")
    ld.energy, ld.angle, ld.color = 3.5, 0.01, (1, 0.93, 0.82)
    lo = bpy.data.objects.new("sol", ld)
    core.link(lo)
    a, e = np.radians(sol_az), np.radians(sol_alt)
    d = Vector((np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)))
    lo.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


def foto(vista, ruta, W=1280, H=720, muestras=48):
    from costa_veh.mira import VISTAS
    az, el, dist, mira, foc = VISTAS[vista] if isinstance(vista, str) else vista
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("c")
    cd.lens, cd.sensor_width, cd.clip_start = foc, 36, 0.02
    o = bpy.data.objects.new("c", cd)
    core.link(o)
    a, e = np.radians(az), np.radians(el)
    d = Vector((np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)))
    o.location = Vector(mira) + d * dist
    o.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.cycles.samples = muestras
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.render.filepath = ruta
    bpy.ops.render.render(write_still=True)
    print("FOTO", ruta)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    op = {"--nivel": "0", "--modo": "foto", "--v": "34d", "--out": "/tmp", "--w": "1280"}
    ids = []
    while a:
        k = a.pop(0)
        if k in op:
            op[k] = a.pop(0)
        else:
            ids.append(k)
    for cid in ids:
        core.reset()
        s = modelos.COCHES[cid]()
        for nivel in op["--nivel"].split(","):
            nivel = int(nivel)
            t0 = time.time()
            M, sitios = monta.monta(s, nivel)
            t1 = time.time()
            if "--ao" in sys.argv:
                monta.oclusion(M)
                print("oclusión", round(time.time() - t1, 1), "s")
            print("por material", {m: M.tris(m) for m in M.mats()})
            por = {}
            for t in M.tr:
                por[t["et"]] = por.get(t["et"], 0) + len(t["T"])
            print(f"NIVEL {nivel}: {M.tris()} triángulos en {time.time() - t0:.1f} s", por)
            for modo in op["--modo"].split(","):
                for o in list(bpy.data.objects):
                    bpy.data.objects.remove(o)
                for m in M.mats():
                    objeto(m, M.junta(m), material(m, modo))
                escena()
                for v in op["--v"].split(","):
                    foto(v, os.path.join(op["--out"], f"{cid}_{modo}_n{nivel}_{v}.png"), int(op["--w"]), int(op["--w"]) * 9 // 16)
