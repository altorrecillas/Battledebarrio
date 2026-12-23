"""Golden-hour Cycles previews of an imported GLB (call export.verify() first)."""
import math
import os

import bmesh
import bpy
from mathutils import Euler, Vector

from . import core, mats

HDRI_DIR = os.path.join(core.CACHE, "hdri")
# horizontal position (u) of the sun in each equirect, measured once (see PROPS.md)
HDRI_SUN_U = {"quattro_canti_2k.hdr": 0.595, "venice_sunset_2k.hdr": 0.600}


def _look(sc, names=("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Punchy", "Punchy")):
    sc.view_settings.view_transform = "AgX"
    for n in names:
        try:
            sc.view_settings.look = n
            return n
        except TypeError:
            continue
    return None


def world(hdri="quattro_canti_2k.hdr", strength=0.28, sun_az=300.0):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("preview_world")
    sc.world = w
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(HDRI_DIR, hdri), check_existing=True)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    u = HDRI_SUN_U.get(hdri, 0.5)
    a0 = -(u - 0.5) * 2 * math.pi
    mp.inputs["Rotation"].default_value = (0, 0, a0 - math.radians(sun_az))
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], env.inputs[0])
    nt.links.new(env.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs[0])
    return w


def sun(az=300.0, elev=22.0, strength=6.5, color=(1.0, 0.78, 0.56), angle=0.7):
    ld = bpy.data.lights.new("sun", "SUN")
    ld.energy = strength
    ld.color = color
    ld.angle = math.radians(angle)
    ob = bpy.data.objects.new("sun", ld)
    core.link(ob)
    # light points along its local -Z; aim it from (az, elev) toward the origin
    d = Vector((math.cos(math.radians(elev)) * math.cos(math.radians(az)),
                math.cos(math.radians(elev)) * math.sin(math.radians(az)),
                math.sin(math.radians(elev))))
    ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return ob


def _pbr_mat(name, tid, scale_m, tint=(1, 1, 1), rough_add=0.0):
    nb = mats.NB(name, "keep")
    uvs = nb.vscale(nb.tc.outputs["UV"], 1.0 / scale_m)
    c, _ = nb.image(mats.load_image(mats.tex_path(tid, "diff")), uvs)
    if tuple(tint) != (1, 1, 1):
        c = nb.cmul(c, tint)
    r, _ = nb.image(mats.load_image(mats.tex_path(tid, "rough"), True), uvs)
    n, _ = nb.image(mats.load_image(mats.tex_path(tid, "nor_gl"), True), uvs)
    nm = nb.node("ShaderNodeNormalMap")
    nb.L.new(n, nm.inputs["Color"])
    nb.finish(c, nb.add(nb.bw(r), rough_add, clamp=True), 0.0, nm.outputs[0])
    return nb.mat


def ground(kind="cobble", size=60.0):
    tid, sc_m = {"cobble": ("cobblestone_floor_04", 1.5), "asphalt": ("asphalt_02", 3.0),
                 "concrete": ("concrete_floor_worn_001", 3.0)}[kind]
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2)
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x, lp.vert.co.y)
    ob = core.obj_from_bmesh("ground", bm, _pbr_mat("ground_mat", tid, sc_m))
    return ob


def wall(y=0.0, width=12.0, height=8.0, tid="white_stucco", tint=(0.95, 0.83, 0.62)):
    """Plaster wall occupying y >= y0 (prop sits in front of it, toward -Y)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new(v) for v in ((-width / 2, y, -0.1), (width / 2, y, -0.1), (width / 2, y, height), (-width / 2, y, height))]
    f = bm.faces.new(vs)
    for lp in f.loops:
        lp[uvl].uv = (lp.vert.co.x, lp.vert.co.z)
    bm.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    return core.obj_from_bmesh("wall", bm, _pbr_mat("wall_mat", tid, 2.0, tint))


def camera(bmin, bmax, az=235.0, elev=14.0, lens=50.0, margin=1.0, target=None, dist=None, res=(1280, 720)):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.clip_start = 0.02
    cd.clip_end = 400
    ob = bpy.data.objects.new("cam", cd)
    core.link(ob)
    c = (bmin + bmax) / 2 if target is None else Vector(target)
    hfov = 2 * math.atan(18.0 / lens)
    vfov = 2 * math.atan(math.tan(hfov / 2) * res[1] / res[0])
    d = Vector((math.cos(math.radians(elev)) * math.cos(math.radians(az)),
                math.cos(math.radians(elev)) * math.sin(math.radians(az)),
                math.sin(math.radians(elev))))
    if dist is None:
        fwd = -d
        right = fwd.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(fwd)
        corners = [Vector((x, y, z)) for x in (bmin.x, bmax.x) for y in (bmin.y, bmax.y) for z in (bmin.z, bmax.z)]
        tx, ty = math.tan(hfov / 2) / margin, math.tan(vfov / 2) / margin

        def fits(D):
            cam = c + d * D
            for p in corners:
                v = p - cam
                depth = v.dot(fwd)
                if depth <= 0.05:
                    return False
                if abs(v.dot(right)) / depth > tx or abs(v.dot(up)) / depth > ty:
                    return False
            return True
        lo, hi = 0.05, 200.0
        for _ in range(50):
            mid = (lo + hi) / 2
            if fits(mid):
                hi = mid
            else:
                lo = mid
        dist = hi
    ob.location = c + d * dist
    ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.camera = ob
    return ob


def setup_render(res=(1280, 720), samples=96, exposure=0.0):
    sc = bpy.context.scene
    core.setup_cycles(samples)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 16
    sc.render.film_transparent = False
    _look(sc)
    sc.view_settings.exposure = exposure
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"


def render_to(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    try:
        bpy.ops.render.render(write_still=True)
    except RuntimeError as e:
        print("render failed on GPU, retrying on CPU:", e)
        sc.cycles.device = "CPU"
        bpy.ops.render.render(write_still=True)
    return path


def preview(name, kind="ground", floor="cobble", views=None, res=(1280, 720), samples=96, exposure=0.25,
            sun_az=300.0, sun_elev=22.0, out_dir=None, show_lod1=False, lens=50.0, extra=None, lift=0.0):
    """Render the currently loaded (imported) prop. views: list of dicts
    {suffix, az, elev, lens, margin, target, dist}. First view -> docs/renders/env/<name>.png"""
    out_dir = out_dir or core.RENDER_DIR
    sc = bpy.context.scene
    lod0 = [o for o in sc.objects if o.type == "MESH" and o.name.endswith("_LOD0")]
    if lift:
        for o in sc.objects:
            if o.parent is None:
                o.location.z += lift
        bpy.context.view_layer.update()
    for o in sc.objects:
        if o.type == "MESH" and (o.name == "COL" or o.name.startswith("COL") or (o.name.endswith("_LOD1") and not show_lod1)):
            o.hide_render = True
    bmin, bmax = core.world_bounds(lod0)
    world(sun_az=sun_az)
    sun(sun_az, sun_elev)
    ground(floor)
    if kind == "wall":
        wall(bmax.y + 0.001)
    if extra:
        extra()
    setup_render(res, samples, exposure)
    views = views or [dict(suffix="", az=235, elev=14)]
    outs = []
    for v in views:
        cam = camera(bmin, bmax, az=v.get("az", 235), elev=v.get("elev", 14), lens=v.get("lens", lens),
                     margin=v.get("margin", 1.08), target=v.get("target"), dist=v.get("dist"), res=res)
        p = os.path.join(out_dir, f"{name}{v.get('suffix', '')}.png")
        render_to(p)
        bpy.data.objects.remove(cam)
        outs.append(p)
    return outs
