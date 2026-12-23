"""Flat graphics (lettering, plates, stencils, simple shapes) rendered to RGBA PNGs.

Coordinates are in pixels, origin bottom-left. Rendered with Cycles in a temporary scene
(emission shaders, Standard view transform, transparent film) so colours are exact.

items:
  {"text": "BAR MANOLO", "font": "dejavu_bold", "size": 120, "x": 512, "y": 60, "color": (r,g,b),
   "align": "CENTER", "spacing": 1.0, "rot": 0, "skew": 0, "scale_x": 1.0}
  {"rect": (x0, y0, x1, y1), "color": ..., "radius": 0}
  {"circle": (cx, cy, r), "color": ..., "ring": 0}       ring>0 -> annulus of that width
  {"poly": [(x, y), ...], "color": ...}
Later items draw on top of earlier ones.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import core

FONTS = {
    "dejavu": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "dejavu_bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "dejavu_cond_bold": "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
    "dejavu_serif_bold": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "dejavu_mono_bold": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "narrow_bold": "/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf",
    "narrow": "/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Regular.otf",
    "sans_bold": "/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf",
    "sans_bold_italic": "/usr/share/fonts/opentype/urw-base35/NimbusSans-BoldItalic.otf",
    "gothic_demi": "/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf",
    "gothic_book": "/usr/share/fonts/opentype/urw-base35/URWGothic-Book.otf",
    "serif_bold": "/usr/share/fonts/opentype/urw-base35/C059-Bold.otf",
    "serif_bold_italic": "/usr/share/fonts/opentype/urw-base35/C059-BdIta.otf",
    "bookman_demi": "/usr/share/fonts/opentype/urw-base35/URWBookman-Demi.otf",
    "script": "/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf",
    "mono_bold": "/usr/share/fonts/opentype/urw-base35/NimbusMonoPS-Bold.otf",
    "quicksand_bold": "/usr/share/fonts/extra/Quicksand_Bold.otf",
}


def _font(name):
    path = FONTS.get(name, name)
    if not os.path.exists(path):
        path = FONTS["dejavu_bold"]
    return bpy.data.fonts.load(path, check_existing=True)


def _emit_mat(color, cache):
    key = tuple(round(c, 4) for c in color[:3])
    if key in cache:
        return cache[key]
    m = bpy.data.materials.new("gfx_%d" % len(cache))
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (*color[:3], 1.0)
    e.inputs[1].default_value = 1.0
    nt.links.new(e.outputs[0], o.inputs[0])
    cache[key] = m
    return m


def render(path, w, h, items, bg=None, samples=16, supersample=1):
    """Render the graphic to `path` (PNG RGBA). Returns path."""
    prev = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    sc = bpy.data.scenes.new("__gfx")
    sc.render.engine = "CYCLES"
    core_prefs_device = bpy.context.scene.cycles.device if hasattr(bpy.context.scene, "cycles") else "CPU"
    sc.cycles.device = core_prefs_device
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.pixel_filter_type = "BOX"
    sc.render.resolution_x = w * supersample
    sc.render.resolution_y = h * supersample
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = bg is None
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    world = bpy.data.worlds.new("__gfxw")
    world.color = (0, 0, 0)
    sc.world = world
    cam_d = bpy.data.cameras.new("__gfxcam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = max(w, h)
    cam_d.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("__gfxcam", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (w / 2, h / 2, 100)
    sc.camera = cam
    cache = {}
    made = []

    def add(ob):
        sc.collection.objects.link(ob)
        made.append(ob)
        return ob

    z = 0.0
    if bg is not None:
        items = [{"rect": (0, 0, w, h), "color": bg}] + list(items)
    for it in items:
        z += 0.01
        col = it.get("color", (1, 1, 1))
        mat = _emit_mat(col, cache)
        if "text" in it:
            cu = bpy.data.curves.new("__t", "FONT")
            cu.body = it["text"]
            cu.font = _font(it.get("font", "dejavu_bold"))
            cu.size = it.get("size", 64)
            cu.align_x = it.get("align", "CENTER")
            cu.align_y = it.get("valign", "BOTTOM")
            cu.space_character = it.get("spacing", 1.0)
            cu.space_line = it.get("line", 1.0)
            cu.shear = it.get("skew", 0.0)
            cu.offset_x = 0
            cu.resolution_u = 6
            ob = bpy.data.objects.new("__t", cu)
            ob.data.materials.append(mat)
            ob.location = (it.get("x", w / 2), it.get("y", h / 2), z)
            ob.rotation_euler = (0, 0, math.radians(it.get("rot", 0)))
            ob.scale = (it.get("scale_x", 1.0), it.get("scale_y", 1.0), 1)
            add(ob)
        else:
            bm = bmesh.new()
            if "rect" in it:
                x0, y0, x1, y1 = it["rect"]
                r = it.get("radius", 0)
                if r > 0:
                    from .geo import rounded_rect_pts
                    pts = rounded_rect_pts(x1 - x0, y1 - y0, r, 6, (x0 + x1) / 2, (y0 + y1) / 2)
                else:
                    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                vs = [bm.verts.new((x, y, z)) for x, y in pts]
                bm.faces.new(vs)
                if it.get("ring"):
                    pass
            elif "circle" in it:
                cx, cy, r = it["circle"]
                n = max(24, int(r * 0.8))
                ring = it.get("ring", 0)
                if ring > 0:
                    outer = [bm.verts.new((cx + r * math.cos(a), cy + r * math.sin(a), z)) for a in [math.tau * i / n for i in range(n)]]
                    inner = [bm.verts.new((cx + (r - ring) * math.cos(a), cy + (r - ring) * math.sin(a), z)) for a in [math.tau * i / n for i in range(n)]]
                    for i in range(n):
                        j = (i + 1) % n
                        bm.faces.new([outer[i], outer[j], inner[j], inner[i]])
                else:
                    vs = [bm.verts.new((cx + r * math.cos(a), cy + r * math.sin(a), z)) for a in [math.tau * i / n for i in range(n)]]
                    bm.faces.new(vs)
            elif "poly" in it:
                vs = [bm.verts.new((x, y, z)) for x, y in it["poly"]]
                f = bm.faces.new(vs)
                bmesh.ops.triangulate(bm, faces=[f])
            me = bpy.data.meshes.new("__g")
            bm.to_mesh(me)
            bm.free()
            ob = bpy.data.objects.new("__g", me)
            me.materials.append(mat)
            add(ob)
    sc.render.filepath = path
    with bpy.context.temp_override(scene=sc):
        bpy.ops.render.render(write_still=True, scene=sc.name)
    # cleanup
    for ob in made:
        data = ob.data
        bpy.data.objects.remove(ob)
        if isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
        elif data is not None:
            bpy.data.meshes.remove(data)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cam_d)
    bpy.data.scenes.remove(sc)
    bpy.data.worlds.remove(world)
    for m in cache.values():
        bpy.data.materials.remove(m)
    if supersample > 1:
        img = bpy.data.images.load(path)
        img.scale(w, h)
        img.save()
        bpy.data.images.remove(img)
    return path


def graphic(name, w, h, items, bg=None, samples=16):
    """Render (cached by name in _work/gfx) and return the loaded bpy image."""
    d = os.path.join(core.WORK, "gfx")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name + ".png")
    render(p, w, h, items, bg, samples)
    img = bpy.data.images.load(p, check_existing=False)
    img.colorspace_settings.name = "sRGB"
    img.alpha_mode = "STRAIGHT"
    return img
