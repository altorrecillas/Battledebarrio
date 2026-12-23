"""Procedural 'smart' materials (Cycles node trees) used as BAKE SOURCES.

A material is built from a base (solid colour or a CC0 texture, optionally re-tinted)
and a stack of wear layers (edge wear, chips, cavity dirt, bottom grime, top dust,
rust streaks/patches, painted masks, decals...). Everything is evaluated in object
space (meters) so it bakes consistently into the atlas.

Every material carries mat["bake_group"]:
  'main'   baked into the prop atlas
  'paint'  baked into the atlas too, exported as a separate tintable material
  'glass' / 'emit' / 'keep'   not baked: exported as-is (simple constant material)
"""
import json
import math
import os

import bpy
import numpy as np

from . import core

TEX = os.path.join(core.CACHE, "tex")
_img_cache = {}
_stats_cache = {}


# --------------------------------------------------------------------------- texture access
def tex_path(tid, kind="diff"):
    d = os.path.join(TEX, tid)
    for f in os.listdir(d):
        if f.startswith(f"{tid}_{kind}_") and f.endswith(".jpg"):
            return os.path.join(d, f)
    raise FileNotFoundError(f"{tid} {kind}")


def tex_size_m(tid):
    try:
        info = json.load(open(os.path.join(TEX, tid, "info.json")))
        dims = info.get("dimensions_mm") or [1000, 1000]
        return dims[0] / 1000.0
    except Exception:
        return 1.0


def load_image(path, noncolor=False):
    key = (path, noncolor)
    img = _img_cache.get(key)
    if img is not None:
        try:
            if img.name in bpy.data.images and bpy.data.images[img.name] == img:
                return img
        except ReferenceError:
            pass
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    _img_cache[key] = img
    return img


def image_mean(img):
    """Mean luminance (linear) of an image, cached."""
    key = img.filepath
    if key in _stats_cache:
        return _stats_cache[key]
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    lum = float(np.mean(px[:, 0] * 0.2126 + px[:, 1] * 0.7152 + px[:, 2] * 0.0722))
    _stats_cache[key] = max(lum, 1e-3)
    return _stats_cache[key]


# --------------------------------------------------------------------------- node builder
class NB:
    """Small wrapper that makes building node trees from Python readable."""

    def __init__(self, name, group="main"):
        self.mat = bpy.data.materials.new(name)
        self.mat["bake_group"] = group
        self.mat.use_backface_culling = True
        nt = self.mat.node_tree
        nt.nodes.clear()
        self.nt, self.N, self.L = nt, nt.nodes, nt.links
        self.out = self.N.new("ShaderNodeOutputMaterial")
        self.bsdf = self.N.new("ShaderNodeBsdfPrincipled")
        self.L.new(self.bsdf.outputs[0], self.out.inputs["Surface"])
        self._tc = None
        self._geo = None
        self._uvn = {}

    # ---- plumbing
    def _set(self, inp, x):
        if isinstance(x, bpy.types.NodeSocket):
            self.L.new(x, inp)
        elif x is not None:
            if inp.type in ("RGBA",):
                x = tuple(x) if isinstance(x, (tuple, list)) else (x, x, x)
                inp.default_value = (*x[:3], 1.0) if len(x) < 4 else x
            elif inp.type == "VECTOR":
                inp.default_value = tuple(x) if isinstance(x, (tuple, list)) else (x, x, x)
            else:
                inp.default_value = x
        return inp

    def node(self, t, **kw):
        n = self.N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def value(self, v):
        n = self.N.new("ShaderNodeValue")
        n.outputs[0].default_value = float(v)
        return n.outputs[0]

    def rgb(self, c):
        n = self.N.new("ShaderNodeRGB")
        n.outputs[0].default_value = (*c[:3], 1.0)
        return n.outputs[0]

    # ---- coordinates
    @property
    def tc(self):
        if self._tc is None:
            self._tc = self.N.new("ShaderNodeTexCoord")
        return self._tc

    @property
    def geo(self):
        if self._geo is None:
            self._geo = self.N.new("ShaderNodeNewGeometry")
        return self._geo

    def P(self):
        return self.tc.outputs["Object"]

    def uv(self, name="dUV"):
        if name not in self._uvn:
            n = self.N.new("ShaderNodeUVMap")
            n.uv_map = name
            self._uvn[name] = n
        return self._uvn[name].outputs[0]

    def sep(self, v):
        n = self.N.new("ShaderNodeSeparateXYZ")
        self._set(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z):
        n = self.N.new("ShaderNodeCombineXYZ")
        for i, a in enumerate((x, y, z)):
            self._set(n.inputs[i], a)
        return n.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        n = self.N.new("ShaderNodeVectorMath")
        n.operation = op
        self._set(n.inputs[0], a)
        if b is not None:
            self._set(n.inputs[1], b)
        if scale is not None:
            self._set(n.inputs[3], scale)
        return n.outputs[1] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def vscale(self, v, s):
        if isinstance(s, (int, float)):
            s = (s, s, s)
        return self.vmath("MULTIPLY", v, s)

    def vadd(self, v, o):
        return self.vmath("ADD", v, o)

    # ---- math
    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        self._set(n.inputs[0], a)
        if b is not None:
            self._set(n.inputs[1], b)
        if c is not None:
            self._set(n.inputs[2], c)
        return n.outputs[0]

    def mul(self, a, b, clamp=False):
        return self.math("MULTIPLY", a, b, clamp=clamp)

    def add(self, a, b, clamp=False):
        return self.math("ADD", a, b, clamp=clamp)

    def sub(self, a, b, clamp=False):
        return self.math("SUBTRACT", a, b, clamp=clamp)

    def inv(self, a):
        return self.math("SUBTRACT", 1.0, a, clamp=True)

    def clamp01(self, a):
        return self.math("MULTIPLY", a, 1.0, clamp=True)

    def maxf(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minf(self, a, b):
        return self.math("MINIMUM", a, b)

    def mr(self, v, a, b, c=0.0, d=1.0, clamp=True, smooth=False):
        n = self.N.new("ShaderNodeMapRange")
        n.clamp = clamp
        n.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        self._set(n.inputs[0], v)
        n.inputs[1].default_value = a
        n.inputs[2].default_value = b
        self._set(n.inputs[3], c)
        self._set(n.inputs[4], d)
        return n.outputs[0]

    def mixc(self, fac, a, b, blend="MIX"):
        n = self.N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        n.clamp_result = True
        self._set(n.inputs[0], fac)
        self._set(n.inputs[6], a)
        self._set(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.N.new("ShaderNodeMix")
        n.data_type = "FLOAT"
        self._set(n.inputs[0], fac)
        self._set(n.inputs[2], a)
        self._set(n.inputs[3], b)
        return n.outputs[0]

    def cmul(self, a, b):
        return self.mixc(1.0, a, b, "MULTIPLY")

    def bw(self, c):
        n = self.N.new("ShaderNodeRGBToBW")
        self._set(n.inputs[0], c)
        return n.outputs[0]

    def hsv(self, c, h=0.5, s=1.0, v=1.0):
        n = self.N.new("ShaderNodeHueSaturation")
        self._set(n.inputs["Hue"], h)
        self._set(n.inputs["Saturation"], s)
        self._set(n.inputs["Value"], v)
        self._set(n.inputs["Color"], c)
        return n.outputs[0]

    def ramp(self, fac, stops, interp="LINEAR"):
        n = self.N.new("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        for i, (pos, col) in enumerate(stops):
            e = cr.elements[0] if i == 0 else cr.elements.new(pos)
            e.position = pos
            col = col if isinstance(col, (tuple, list)) else (col, col, col)
            e.color = (*col[:3], 1.0)
        self._set(n.inputs[0], fac)
        return n.outputs[0]

    # ---- textures
    def noise(self, vec=None, scale=5.0, detail=4.0, rough=0.5, distortion=0.0, lac=2.0, dims="3D", w=0.0):
        n = self.N.new("ShaderNodeTexNoise")
        n.noise_dimensions = dims
        self._set(n.inputs["Vector"], vec if vec is not None else self.P())
        if dims in ("4D", "1D"):
            n.inputs["W"].default_value = w
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Lacunarity"].default_value = lac
        n.inputs["Distortion"].default_value = distortion
        return n.outputs[0], n.outputs[1]

    def voronoi(self, vec=None, scale=5.0, feature="F1", metric="EUCLIDEAN", rand=1.0, dims="3D"):
        n = self.N.new("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = dims
        n.feature = feature
        n.distance = metric
        self._set(n.inputs["Vector"], vec if vec is not None else self.P())
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def wave(self, vec=None, scale=5.0, distortion=0.0, detail=0.0, kind="BANDS", direction="X", profile="SIN"):
        n = self.N.new("ShaderNodeTexWave")
        n.wave_type = kind
        if kind == "BANDS":
            n.bands_direction = direction
        else:
            n.rings_direction = direction
        n.wave_profile = profile
        self._set(n.inputs["Vector"], vec if vec is not None else self.P())
        n.inputs["Scale"].default_value = scale
        n.inputs["Distortion"].default_value = distortion
        n.inputs["Detail"].default_value = detail
        return n.outputs[1]

    def image(self, img, vec=None, proj="FLAT", blend=0.2, extension="REPEAT", interp="Linear"):
        n = self.N.new("ShaderNodeTexImage")
        n.image = img
        n.projection = proj
        n.projection_blend = blend
        n.extension = extension
        n.interpolation = interp
        if vec is not None:
            self._set(n.inputs[0], vec)
        return n.outputs[0], n.outputs[1]

    def tex(self, tid, kind="diff", scale=1.0, coords="object", blend=0.25, vec=None, offset=(0, 0, 0)):
        """CC0 texture lookup, real-world scaled. coords='object' -> box projection;
        'duv' -> original (meter) UVs of the part."""
        img = load_image(tex_path(tid, kind), noncolor=(kind != "diff"))
        tile = tex_size_m(tid) * scale
        if vec is None:
            base = self.P() if coords == "object" else self.uv("dUV")
            vec = self.vscale(base, 1.0 / tile)
            if any(offset):
                vec = self.vadd(vec, offset)
        proj = "BOX" if coords == "object" else "FLAT"
        return self.image(img, vec, proj=proj, blend=blend)[0]

    # ---- masks
    def edge(self, radius=0.006, lo=0.02, hi=0.25):
        """~1 on (convex and concave) edges, from the bevel shader."""
        b = self.N.new("ShaderNodeBevel")
        b.samples = 8
        b.inputs["Radius"].default_value = radius
        d = self.vmath("DOT_PRODUCT", b.outputs[0], self.geo.outputs["Normal"])
        return self.mr(self.sub(1.0, d), lo, hi)

    def ao(self, dist=0.2, samples=16):
        """AO factor: 1 = open, 0 = occluded."""
        n = self.N.new("ShaderNodeAmbientOcclusion")
        n.samples = samples
        n.only_local = True
        n.inputs["Distance"].default_value = dist
        return n.outputs["AO"]

    def convex(self, radius=0.006):
        """Edge mask restricted to exposed (convex) edges."""
        e = self.edge(radius)
        a = self.mr(self.ao(radius * 6, 8), 0.75, 0.95)
        return self.mul(e, a)

    def height(self, z0, z1, smooth=True):
        """0 at z0 -> 1 at z1 (object space)."""
        _, _, z = self.sep(self.P())
        return self.mr(z, z0, z1, smooth=smooth)

    def up(self, lo=0.4, hi=0.9):
        _, _, nz = self.sep(self.geo.outputs["Normal"])
        return self.mr(nz, lo, hi)

    def down(self, lo=-0.3, hi=-0.9):
        _, _, nz = self.sep(self.geo.outputs["Normal"])
        return self.mr(nz, lo, hi)

    def bump(self, height, strength=0.5, distance=0.01, normal=None):
        n = self.N.new("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        self._set(n.inputs["Height"], height)
        if normal is not None:
            self._set(n.inputs["Normal"], normal)
        return n.outputs[0]

    def bevel_normal(self, radius=0.005):
        b = self.N.new("ShaderNodeBevel")
        b.samples = 8
        b.inputs["Radius"].default_value = radius
        return b.outputs[0]

    # ---- final hookup
    def finish(self, col, rough, metal, normal=None, emit=None, emit_strength=0.0, alpha=None, spec=0.5):
        p = self.bsdf
        self._set(p.inputs["Base Color"], col)
        self._set(p.inputs["Roughness"], rough)
        self._set(p.inputs["Metallic"], metal)
        if normal is not None:
            self._set(p.inputs["Normal"], normal)
        if emit is not None:
            self._set(p.inputs["Emission Color"], emit)
            p.inputs["Emission Strength"].default_value = emit_strength or 1.0
        if alpha is not None:
            self._set(p.inputs["Alpha"], alpha)
        p.inputs["Specular IOR Level"].default_value = spec
        return self.mat


# --------------------------------------------------------------------------- smart material
class St(dict):
    """Material state passed through the layer stack: col, rough, metal, h (bump height),
    emit (colour socket or None), alpha, plus 'nb'."""
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


def smart(name, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, tex=None, tex_mode="color", tex_scale=1.0,
          tex_coords="object", rough_tex=True, rough_amt=0.6, bump_tex=0.0, var=0.12, var_scale=1.5,
          micro=0.0, micro_scale=60.0, bevel=0.004, bump_dist=0.004, layers=(), group="main", spec=0.5,
          sat=1.0, emit=None, emit_strength=0.0, tex_contrast=1.0):
    """Build a layered procedural material. Returns the bpy material."""
    nb = NB(name, group)
    st = St(nb=nb, emit=None, alpha=None)
    # --- base colour
    if tex:
        diff = nb.tex(tex, "diff", tex_scale, tex_coords)
        if tex_mode == "tint":
            img = load_image(tex_path(tex, "diff"))
            mean = image_mean(img)
            lum = nb.bw(diff)
            k = nb.math("DIVIDE", lum, mean)
            if tex_contrast != 1.0:
                k = nb.math("POWER", k, tex_contrast)
            col = nb.mixc(1.0, color, nb.comb(k, k, k), "MULTIPLY")
        elif tex_mode == "color":
            col = diff
            if tuple(color[:3]) != (1, 1, 1) and tuple(color[:3]) != (1.0, 1.0, 1.0):
                col = nb.cmul(col, color)
        else:
            col = nb.rgb(color)
        if sat != 1.0:
            col = nb.hsv(col, 0.5, sat, 1.0)
    else:
        col = nb.rgb(color)
    if var > 0:
        f, _ = nb.noise(scale=var_scale, detail=3, rough=0.55)
        f2, _ = nb.noise(scale=var_scale * 4.1, detail=2)
        v = nb.add(nb.mul(nb.sub(f, 0.5), 2 * var), nb.mul(nb.sub(f2, 0.5), var))
        col = nb.mixc(1.0, col, nb.comb(nb.add(1, v), nb.add(1, v), nb.add(1, v)), "MULTIPLY")
    # --- roughness
    r = rough
    if tex and rough_tex:
        rt = nb.bw(nb.tex(tex, "rough", tex_scale, tex_coords))
        r = nb.clamp01(nb.add(rough, nb.mul(nb.sub(rt, 0.5), rough_amt)))
    st.col, st.rough, st.metal = col, r, metal
    # --- height
    h = 0.0
    if tex and bump_tex > 0:
        h = nb.mul(nb.bw(nb.tex(tex, "disp", tex_scale, tex_coords)), bump_tex)
    if micro > 0:
        f, _ = nb.noise(scale=micro_scale, detail=6, rough=0.6)
        h = nb.add(h, nb.mul(f, micro))
    st.h = h
    if emit is not None:
        st.emit = nb.rgb(emit) if not isinstance(emit, bpy.types.NodeSocket) else emit
    for layer in layers:
        if layer is not None:
            layer(nb, st)
    nrm = nb.bevel_normal(bevel) if bevel > 0 else None
    if not (isinstance(st.h, (int, float)) and st.h == 0):
        nrm = nb.bump(st.h, 1.0, bump_dist, nrm)
    mat = nb.finish(st.col, st.rough, st.metal, nrm, st.emit, emit_strength, st.alpha, spec)
    mat["smart"] = True
    return mat


# --------------------------------------------------------------------------- layers
def _apply(nb, st, m, color=None, rough=None, metal=None, dh=None, emit=None):
    if color is not None:
        st.col = nb.mixc(m, st.col, color if isinstance(color, bpy.types.NodeSocket) else tuple(color))
    if rough is not None:
        st.rough = nb.mixf(m, st.rough, rough)
    if metal is not None:
        st.metal = nb.mixf(m, st.metal, metal)
    if dh:
        st.h = nb.add(st.h, nb.mul(m, dh))


def grime(color=(0.16, 0.13, 0.10), height=0.5, amount=0.7, rough=0.85, scale=3.0, z0=0.0):
    """Road / splash grime fading upwards from z0."""
    def f(nb, st):
        g = nb.mr(nb.sep(nb.P())[2], z0 + height, z0, smooth=True)
        n, _ = nb.noise(scale=scale, detail=5, rough=0.6)
        n2, _ = nb.noise(nb.vscale(nb.P(), (12, 12, 3)), scale=1.0, detail=3)
        m = nb.mul(nb.mul(g, nb.mr(nb.add(n, nb.mul(n2, 0.3)), 0.35, 0.85)), amount, clamp=True)
        _apply(nb, st, m, color, rough, 0.0)
    return f


def dirt(color=(0.10, 0.085, 0.07), amount=0.8, dist=0.15, rough=0.9, lo=0.15, hi=0.75, scale=8.0):
    """Dirt collecting in cavities / contact areas (AO driven)."""
    def f(nb, st):
        occ = nb.mr(nb.ao(dist), hi, lo)   # 1 when occluded
        n, _ = nb.noise(scale=scale, detail=4)
        m = nb.mul(nb.mul(occ, nb.mr(n, 0.3, 0.7, 0.5, 1.0)), amount, clamp=True)
        _apply(nb, st, m, color, rough, 0.0)
    return f


def dust(color=(0.42, 0.39, 0.34), amount=0.5, rough=0.92, scale=6.0, lo=0.35, hi=0.95):
    """Dust on up-facing surfaces."""
    def f(nb, st):
        u = nb.up(lo, hi)
        n, _ = nb.noise(scale=scale, detail=6, rough=0.6)
        m = nb.mul(nb.mul(u, nb.mr(n, 0.35, 0.7)), amount, clamp=True)
        _apply(nb, st, m, color, rough, 0.0)
    return f


def edge_wear(color=(0.55, 0.55, 0.55), rough=0.35, metal=1.0, amount=0.5, radius=0.008, scale=18.0, dh=-0.15):
    """Paint worn off on exposed edges revealing `color` (bare metal by default)."""
    def f(nb, st):
        e = nb.convex(radius)
        n, _ = nb.noise(scale=scale, detail=10, rough=0.7)
        v = nb.add(nb.mul(e, 1.3), nb.mul(nb.sub(n, 0.5), 1.2))
        m = nb.mr(v, 1.05 - amount * 0.8, 1.12 - amount * 0.8)
        _apply(nb, st, m, color, rough, metal, dh)
    return f


def chips(color=(0.45, 0.45, 0.44), rough=0.4, metal=1.0, amount=0.3, scale=7.0, dh=-0.2, edge_boost=0.4):
    """Scattered paint chips (more frequent near edges)."""
    def f(nb, st):
        n, _ = nb.noise(scale=scale, detail=12, rough=0.72, distortion=0.2)
        e = nb.edge(0.01)
        v = nb.add(n, nb.mul(e, edge_boost))
        t = 0.75 - amount * 0.3
        m = nb.mr(v, t, t + 0.02)
        _apply(nb, st, m, color, rough, metal, dh)
    return f


def streaks(color=(0.32, 0.16, 0.07), amount=0.5, rough=0.8, metal=0.0, stretch=(25, 25, 1.4), scale=1.0,
            top=None, top_fade=0.4):
    """Vertical run-off streaks (rust / water / soot). `top` = z where streaks start."""
    def f(nb, st):
        v = nb.vscale(nb.P(), stretch)
        n, _ = nb.noise(v, scale=scale, detail=3, rough=0.5)
        n2, _ = nb.noise(scale=2.0, detail=2)
        m = nb.mul(nb.mr(n, 0.52, 0.72), nb.mr(n2, 0.4, 0.65))
        if top is not None:
            m = nb.mul(m, nb.mr(nb.sep(nb.P())[2], top, top - top_fade, smooth=True))
        m = nb.mul(m, amount, clamp=True)
        _apply(nb, st, m, color, rough, metal)
    return f


def rust(amount=0.4, scale=3.0, tex="rusty_metal_02", tex_scale=0.6, edge_boost=0.5, bottom=None, dh=0.25,
         tint=(1, 1, 1), crisp=0.06, rough=None):
    """Rust patches with a real rust texture, boosted on edges and optionally near the bottom."""
    def f(nb, st):
        rc = nb.tex(tex, "diff", tex_scale)
        if tuple(tint) != (1, 1, 1):
            rc = nb.cmul(rc, tint)
        rr = nb.clamp01(nb.add(nb.bw(nb.tex(tex, "rough", tex_scale)), 0.15)) if rough is None else rough
        n, _ = nb.noise(scale=scale, detail=8, rough=0.65, distortion=0.3)
        v = nb.add(n, nb.mul(nb.edge(0.012), edge_boost))
        if bottom is not None:
            v = nb.add(v, nb.mul(nb.mr(nb.sep(nb.P())[2], bottom, 0.0), 0.35))
        t = 0.78 - amount * 0.35
        m = nb.mr(v, t, t + crisp)
        disp = nb.bw(nb.tex(tex, "disp", tex_scale))
        _apply(nb, st, m, rc, rr, 0.0)
        st.h = nb.add(st.h, nb.mul(m, nb.mul(disp, dh)))
    return f


def scratches(color=(0.5, 0.5, 0.5), amount=0.4, rough=0.35, metal=0.8, scale=3.0, stretch=(1, 1, 60),
              dh=-0.05):
    """Fine directional scratches (default: horizontal, e.g. from rolling / scraping)."""
    def f(nb, st):
        v = nb.vscale(nb.P(), stretch)
        n, _ = nb.noise(v, scale=scale * 10, detail=4, rough=0.6, distortion=1.5)
        line = nb.mr(nb.math("ABSOLUTE", nb.sub(n, 0.5)), 0.012, 0.0)
        n2, _ = nb.noise(scale=scale, detail=2)
        m = nb.mul(nb.mul(line, nb.mr(n2, 0.62 - amount * 0.3, 0.7 - amount * 0.3)), 1.0, clamp=True)
        _apply(nb, st, m, color, rough, metal, dh)
    return f


def fade(amount=0.3, lighten=0.25, desat=0.35, z0=0.0, z1=1.0):
    """Sun bleaching: lighter, desaturated paint on top-facing / upper areas."""
    def f(nb, st):
        u = nb.up(-0.2, 0.9)
        hgt = nb.height(z0, z1)
        n, _ = nb.noise(scale=2.0, detail=3)
        m = nb.mul(nb.mul(nb.maxf(u, nb.mul(hgt, 0.6)), nb.mr(n, 0.3, 0.7, 0.6, 1.0)), amount, clamp=True)
        faded = nb.hsv(st.col, 0.5, 1.0 - desat, 1.0 + lighten)
        st.col = nb.mixc(m, st.col, faded)
    return f


def mask_layer(mask_fn, color=None, rough=None, metal=None, dh=None, emit=None):
    """Generic: mask_fn(nb, st) -> float socket."""
    def f(nb, st):
        m = mask_fn(nb, st)
        _apply(nb, st, m, color, rough, metal, dh)
        if emit is not None:
            st.emit = nb.mixc(m, st.emit or (0, 0, 0), emit)
    return f


def decal(img, vec_fn, opacity=1.0, rough=None, metal=None, dh=None, wear=0.0, wear_scale=20.0, multiply=False,
          tint=None, mask_fn=None):
    """Image overlay (RGBA) using a vector built by vec_fn(nb) (usually from the dUV layer)."""
    def f(nb, st):
        c, a = nb.image(img, vec_fn(nb), extension="CLIP")
        if tint is not None:
            c = nb.cmul(c, tint)
        m = nb.mul(a, opacity)
        if mask_fn is not None:
            m = nb.mul(m, mask_fn(nb))
        if wear > 0:
            n, _ = nb.noise(scale=wear_scale, detail=8, rough=0.7)
            n2, _ = nb.noise(scale=wear_scale * 0.2, detail=3)
            t = 0.36 + wear * 0.3
            m = nb.mul(m, nb.mr(nb.add(n, nb.mul(nb.sub(n2, 0.5), 0.5)), t - 0.03, t + 0.03))
        if multiply:
            c = nb.mixc(1.0, st.col, c, "MULTIPLY")
        _apply(nb, st, m, c, rough, metal, dh)
    return f


def vec_plane(u_axis="X", v_axis="Z", u0=0.0, u1=1.0, v0=0.0, v1=1.0):
    """Decal vector from object-space coordinates of an axis-aligned plane
    (default: a face looking at -Y, u to the right (+X), v up (+Z))."""
    def f(nb):
        x, y, z = nb.sep(nb.P())
        c = {"X": x, "Y": y, "Z": z, "-X": nb.mul(x, -1), "-Y": nb.mul(y, -1)}
        u = nb.mr(c[u_axis], u0, u1, 0.0, 1.0, clamp=False)
        v = nb.mr(c[v_axis], v0, v1, 0.0, 1.0, clamp=False)
        return nb.comb(u, v, 0.0)
    return f


def vec_cyl(a0, a1, z0, z1):
    """Decal vector wrapped on a Z-axis cylinder: angle (radians, atan2(y, x)) a0->a1, height z0->z1."""
    def f(nb):
        x, y, z = nb.sep(nb.P())
        a = nb.math("ARCTAN2", y, x)
        u = nb.mr(a, a0, a1, 0.0, 1.0, clamp=False)
        v = nb.mr(z, z0, z1, 0.0, 1.0, clamp=False)
        return nb.comb(u, v, 0.0)
    return f


def custom(fn):
    """fn(nb, st) free-form modification."""
    return fn


# --------------------------------------------------------------------------- simple non-baked materials
def simple(name, color, rough=0.5, metal=0.0, group="keep", alpha=None, emit=None, emit_strength=0.0,
           double_sided=False, blend=False, transmission=0.0):
    nb = NB(name, group)
    nb.finish(tuple(color), rough, metal, emit=emit, emit_strength=emit_strength,
              alpha=alpha if alpha is not None else None)
    m = nb.mat
    m.use_backface_culling = not double_sided
    if blend or (alpha is not None and alpha < 1):
        m.surface_render_method = "BLENDED"
    return m


def glass(name="glass", color=(0.05, 0.07, 0.075), alpha=0.45, rough=0.04):
    m = simple(name, color, rough, 0.0, "glass", alpha=alpha, blend=True, double_sided=False)
    m.diffuse_color = (*color, alpha)
    return m


def emissive(name, color=(1.0, 0.78, 0.45), strength=8.0, base=(0.9, 0.85, 0.7)):
    return simple(name, base, 0.4, 0.0, "emit", emit=color, emit_strength=strength)


# --------------------------------------------------------------------------- common palettes
RUST_DARK = (0.20, 0.09, 0.04)
RUST = (0.38, 0.17, 0.07)
GRIME = (0.13, 0.11, 0.09)
DUST = (0.45, 0.41, 0.35)
PRIMER = (0.42, 0.42, 0.40)
STEEL = (0.56, 0.56, 0.55)
GALV = (0.62, 0.63, 0.62)


def painted_metal(name, color, rough=0.5, wear=0.5, rust_amt=0.25, dirt_amt=0.6, dust_amt=0.4, grime_h=0.6,
                  tex="painted_metal_shutter", tex_scale=1.0, group="main", streak_amt=0.35, chip_amt=0.25,
                  extra=(), bevel=0.004, metal_under=STEEL):
    """Workhorse for street furniture: paint + chips + edge wear + rust + dirt + dust."""
    layers = [
        chips(color=PRIMER if chip_amt < 0.2 else metal_under, amount=chip_amt, metal=0.7),
        edge_wear(color=metal_under, amount=wear, metal=0.9),
        rust(amount=rust_amt, bottom=0.3) if rust_amt > 0 else None,
        streaks(color=RUST, amount=streak_amt) if streak_amt > 0 else None,
        dirt(amount=dirt_amt),
        grime(height=grime_h, amount=dirt_amt * 0.8) if grime_h > 0 else None,
        dust(amount=dust_amt),
        *extra,
    ]
    return smart(name, color, rough, 0.0, tex=tex, tex_mode="tint", tex_scale=tex_scale, bump_tex=0.15,
                 layers=layers, group=group, bevel=bevel)
