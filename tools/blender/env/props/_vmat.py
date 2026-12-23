"""Vehicle materials (procedural, baked later): three sets - body, wheel, interior.

Paint is baked NEUTRAL (near white) so the game tints it per instance (material <id>_paint); everything that
is not paint on a painted panel (rust, mud, dust, chips, stickers) is tracked in st.cover and written to the
alpha channel of the base colour as "how much paint is left" (1 = clean paint), see _vpipe.paint_mask.
Brands / plates are invented.
"""
import math

import bpy

from lib import mats, text2d

BRAND_TYRE = "TORMES"


# --------------------------------------------------------------------------- helpers
def masked(layer, keep=0.0):
    """Run a mats layer and accumulate its coverage in st.cover (keep = fraction that still takes the tint)."""
    def f(nb, st):
        orig = mats._apply

        def spy(nb_, st_, m, color=None, rough=None, metal=None, dh=None, emit=None):
            orig(nb_, st_, m, color, rough, metal, dh, emit)
            if color is not None:
                c = nb_.mul(m, 1.0 - keep, clamp=True)
                st_["cover"] = c if st_.get("cover") is None else nb_.maxf(st_["cover"], c)
        mats._apply = spy
        try:
            layer(nb, st)
        finally:
            mats._apply = orig
    return f


def cover_to_emit(nb, st):
    """Park the paint coverage in the (strength 0) emission colour: baked as an extra pass, no visual effect."""
    if st.get("cover") is not None:
        c = st["cover"]
        st.emit = nb.comb(c, c, c)


def no_glow(mat):
    """The emission colour only carries the paint coverage to the bake: strength 0."""
    for nd in mat.node_tree.nodes:
        if nd.type == "BSDF_PRINCIPLED":
            nd.inputs["Emission Strength"].default_value = 0.0
    return mat


def in_paint(mat, sp=None):
    """Dark unpainted material that shares the paint material (same draw call, and no light fringe where it
    meets the neutral paint texels): tinting black gives black. Its coverage is 1 (emission colour white,
    strength 0), so an engine that tints through the paint mask leaves it alone."""
    mat["bake_group"] = (sp.paint_group if sp is not None and sp.paint_group else "paint")
    for nd in mat.node_tree.nodes:
        if nd.type == "BSDF_PRINCIPLED":
            nd.inputs["Emission Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            nd.inputs["Emission Strength"].default_value = 0.0
    return mat


def ao_floor(mat, v):
    """Minimum baked AO for this material (lamp internals behind their lens, glass): see _vpipe.fix_ao."""
    mat["ao_floor"] = float(v)
    return mat


def attr(nb, name):
    n = nb.N.new("ShaderNodeAttribute")
    n.attribute_type = "GEOMETRY"
    n.attribute_name = name
    return n.outputs["Fac"]


def xyz(nb):
    return nb.sep(nb.P())


def polar_x(nb):
    """(radius, angle, x) around the X axis of the object (wheels are baked at the origin)."""
    x, y, z = xyz(nb)
    r = nb.math("SQRT", nb.add(nb.mul(y, y), nb.mul(z, z)))
    a = nb.math("ARCTAN2", z, y)
    return r, a, x


def stripes(nb, v, period, duty=0.5, soft=0.08):
    """0..1 stripes of v with the given period (1 inside the stripe)."""
    f = nb.math("FRACT", nb.mul(v, 1.0 / period))
    t = nb.math("ABSOLUTE", nb.sub(f, 0.5))
    return nb.mr(t, duty / 2 + soft / 2, duty / 2 - soft / 2)


def droppings(amount=0.2):
    def f(nb, st):
        n, _ = nb.noise(scale=2.3, detail=1)
        v, _, _ = nb.voronoi(scale=26, feature="F1")
        m = nb.mul(nb.mul(nb.mr(v, 0.14, 0.09), nb.mr(n, 0.72 - amount * 0.3, 0.76 - amount * 0.3)), nb.up(0.5, 0.9))
        mats._apply(nb, st, m, (0.80, 0.79, 0.72), 0.85, 0.0, 0.4)
    return f


def sun_fade_plastic(amount=0.5):
    """Old unpainted plastic goes grey and chalky where the sun hits it."""
    def f(nb, st):
        n, _ = nb.noise(scale=3.0, detail=4)
        m = nb.mul(nb.mul(nb.up(-0.3, 0.8), nb.mr(n, 0.25, 0.75, 0.5, 1.0)), amount, clamp=True)
        mats._apply(nb, st, m, (0.13, 0.13, 0.135), 0.8, 0.0)
    return f


# --------------------------------------------------------------------------- graphics
def plate_graphic(text, name, band=(0.03, 0.30, 0.22)):
    """Invented plate: white field, green band with a sun, two alphanumeric groups split by a sun emblem
    (no real-world format)."""
    a, b = text.split(" ")
    return text2d.graphic(name, 1040, 220, [
        {"rect": (0, 0, 1040, 220), "color": (0.90, 0.90, 0.88), "radius": 18},
        {"rect": (8, 8, 1032, 212), "color": (0.05, 0.05, 0.05), "radius": 14},
        {"rect": (14, 14, 1026, 206), "color": (0.93, 0.93, 0.91), "radius": 11},
        {"rect": (14, 14, 118, 206), "color": band},
        {"circle": (66, 142, 24), "color": (0.96, 0.82, 0.18)},
        {"circle": (66, 142, 36), "color": (0.96, 0.82, 0.18), "ring": 5},
        {"text": "CS", "font": "sans_bold", "size": 58, "x": 66, "y": 30, "color": (0.95, 0.95, 0.95)},
        {"text": a, "font": "narrow_bold", "size": 164, "x": 330, "y": 48, "color": (0.04, 0.04, 0.04), "spacing": 1.1, "scale_x": 1.1},
        {"circle": (566, 110, 17), "color": (0.04, 0.04, 0.04)},
        {"circle": (566, 110, 30), "color": (0.04, 0.04, 0.04), "ring": 5},
        {"text": b, "font": "narrow_bold", "size": 164, "x": 806, "y": 48, "color": (0.04, 0.04, 0.04), "spacing": 1.1, "scale_x": 1.1},
    ])


def sidewall_graphic(name, brand=BRAND_TYRE, size="175/65 R14 82T"):
    items = []
    w = 2048
    for k in range(2):
        x0 = k * w // 2
        items.append({"text": brand, "font": "sans_bold_italic", "size": 74, "x": x0 + 300, "y": 30, "color": (1, 1, 1), "spacing": 1.15})
        items.append({"text": size, "font": "narrow_bold", "size": 46, "x": x0 + 770, "y": 40, "color": (1, 1, 1)})
        items.append({"rect": (x0 + 560, 58, x0 + 600, 66), "color": (1, 1, 1)})
        items.append({"rect": (x0 + 940, 58, x0 + 1000, 66), "color": (1, 1, 1)})
    return text2d.graphic(name, w, 128, items, bg=(0, 0, 0))


def gauges_graphic(name):
    it = [{"rect": (0, 0, 512, 144), "color": (0.012, 0.012, 0.014)}]
    for cx in (140, 372):
        it.append({"circle": (cx, 72, 62), "color": (0.75, 0.75, 0.72), "ring": 3})
        for k in range(9):
            a = math.radians(210 - k * 30)
            x, y = cx + 52 * math.cos(a), 72 + 52 * math.sin(a)
            it.append({"circle": (x, y, 3.2), "color": (0.85, 0.85, 0.8)})
        it.append({"poly": [(cx - 3, 72), (cx + 3, 72), (cx + 34, 104), (cx + 30, 108)], "color": (0.85, 0.2, 0.08)})
        it.append({"circle": (cx, 72, 8), "color": (0.05, 0.05, 0.05)})
    it.append({"rect": (226, 40, 286, 62), "color": (0.10, 0.16, 0.10)})
    it.append({"text": "084512", "font": "dejavu_mono_bold", "size": 15, "x": 256, "y": 45, "color": (0.6, 0.7, 0.55)})
    return text2d.graphic(name, 512, 144, it)


# --------------------------------------------------------------------------- paint weathering
def top_dust(amount=0.5, color=(0.80, 0.76, 0.69)):
    """Thin dust film on up-facing panels + dried rain spots. It mostly kills the gloss; little colour."""
    def f(nb, st):
        u = nb.up(0.45, 0.97)
        n, _ = nb.noise(scale=1.3, detail=3, rough=0.5)
        film = nb.mul(u, nb.mr(n, 0.2, 0.8, 0.55, 1.0))
        v, _, _ = nb.voronoi(scale=34.0, feature="F1")
        n2, _ = nb.noise(scale=3.5, detail=2)
        ring = nb.mul(nb.mul(nb.mr(v, 0.20, 0.30), nb.mr(v, 0.44, 0.33)), nb.mr(n2, 0.42, 0.6))      # dried drops
        m = nb.mul(nb.add(nb.mul(film, 0.6), nb.mul(nb.mul(ring, u), 0.4)), amount, clamp=True)
        mats._apply(nb, st, nb.mul(m, 0.6), color, None, None)
        st.rough = nb.mixf(m, st.rough, 0.64)
    return f


def road_film(sp, amount=0.5, color=(0.40, 0.345, 0.28)):
    """Dry road spray on the lower body, heavier behind each wheel."""
    def f(nb, st):
        x, y, z = xyz(nb)
        n, _ = nb.noise(nb.vscale(nb.P(), (2.0, 0.7, 5.0)), scale=1.0, detail=5, rough=0.62)
        n2, _ = nb.noise(scale=24.0, detail=3)
        z0 = sp.sill_z or 0.2
        g = nb.mr(z, sp.film_top or 0.64, z0, smooth=True)
        base = nb.mul(g, g)
        for (yw, ra) in sp.arches or []:
            dy = nb.math("ABSOLUTE", nb.sub(y, yw + ra + 0.17))           # behind each wheel (rear = +Y)
            b = nb.mul(nb.mr(dy, 0.40, 0.0, smooth=True), nb.mr(z, sp.wheel_z + ra + 0.20, sp.wheel_z, smooth=True))
            base = nb.maxf(base, nb.mul(b, 0.8))
        m = nb.mul(nb.mul(base, nb.mr(nb.add(n, nb.mul(n2, 0.22)), 0.25, 0.85, 0.3, 1.0)), amount, clamp=True)
        mats._apply(nb, st, m, color, 0.80, None)
    return f


def dust_coat(sp, amount=0.6, color=(0.60, 0.53, 0.42)):
    """Country track dust all over the body: an even dry film on every panel, thicker low on the sides and on the
    up-facing surfaces, broken by the streaks the last rain left."""
    def f(nb, st):
        x, y, z = xyz(nb)
        n, _ = nb.noise(scale=0.9, detail=4, rough=0.55)
        n2, _ = nb.noise(nb.vscale(nb.P(), (9.0, 9.0, 0.6)), scale=1.0, detail=3, rough=0.6)      # vertical run marks
        n3, _ = nb.noise(scale=45.0, detail=2)
        up = nb.up(0.2, 0.95)
        low = nb.mr(z, (sp.belt_z or 1.0) + 0.15, sp.sill_z or 0.2, smooth=True)
        base = nb.add(nb.add(nb.mul(up, 0.40), nb.mul(low, 0.40)), 0.42)
        streak = nb.mr(n2, 0.38, 0.72, 1.0, 0.5)
        grain = nb.mr(n3, 0.2, 0.8, 0.85, 1.0)
        m = nb.mul(nb.mul(nb.mul(nb.mul(base, nb.mr(n, 0.15, 0.85, 0.55, 1.0)), streak), grain), amount, clamp=True)
        mats._apply(nb, st, m, color, 0.84, None)
    return f


def stone_chips(amount=0.5):
    """Small chips on the surfaces that face the road ahead."""
    def f(nb, st):
        ny = nb.sep(nb.geo.outputs["Normal"])[1]
        front = nb.mr(ny, -0.2, -0.7)
        v, _, _ = nb.voronoi(scale=58.0, feature="F1")
        n, _ = nb.noise(scale=6.0, detail=3)
        m = nb.mul(nb.mul(nb.mr(v, 0.17, 0.11), nb.mr(n, 0.62 - amount * 0.2, 0.68 - amount * 0.2)), front)
        mats._apply(nb, st, m, (0.15, 0.15, 0.155), 0.6, None, -0.35)
    return f


def arch_rust(sp, amount=0.35):
    """Rust bubbling through the paint around the wheel arches and along the sills / door bottoms."""
    def f(nb, st):
        x, y, z = xyz(nb)
        rc = nb.cmul(nb.tex("rust_coarse_01", "diff", 0.35), (0.80, 0.60, 0.48))
        n, _ = nb.noise(scale=24.0, detail=4, rough=0.6)
        n2, _ = nb.noise(scale=2.3, detail=2)
        z0 = sp.sill_z or 0.2
        zone = nb.mul(nb.mr(z, z0 + 0.075, z0 + 0.02), 0.75)
        for (yw, ra) in sp.arches or []:
            dy, dz = nb.sub(y, yw), nb.sub(z, sp.wheel_z)
            d = nb.sub(nb.math("SQRT", nb.add(nb.mul(dy, dy), nb.mul(dz, dz))), ra)
            zone = nb.maxf(zone, nb.mr(d, 0.045, 0.004))
        v = nb.add(nb.mul(zone, 0.5), nb.mul(n, 0.6))
        t = 0.93 - amount * 0.2
        m = nb.mul(nb.mr(v, t, t + 0.025), nb.mr(n2, 0.4, 0.58))
        mats._apply(nb, st, m, rc, 0.86, None, 0.4)
        halo = nb.mul(nb.mul(nb.mr(v, t - 0.07, t), nb.mr(n2, 0.4, 0.58)), 0.45)                    # stained paint around
        mats._apply(nb, st, halo, (0.36, 0.20, 0.10), 0.6, None)
    return f


def scuffs(sp, amount=0.5):
    """Parking scuffs on the bumper corners: horizontal scrapes down to the primer / plastic."""
    def f(nb, st):
        x, y, z = xyz(nb)
        ax, ay = nb.math("ABSOLUTE", x), nb.math("ABSOLUTE", y)
        y0 = sp.scuff_y or 1.45
        corner = nb.mul(nb.mr(ax, sp.hw - 0.34, sp.hw - 0.14), nb.mr(ay, y0, y0 + 0.2))
        band = nb.mul(nb.mr(z, 0.30, 0.38), nb.mr(z, 0.64, 0.52))
        n, _ = nb.noise(nb.vscale(nb.P(), (3.0, 3.0, 70.0)), scale=6.0, detail=3, rough=0.6, distortion=0.6)
        line = nb.mr(nb.math("ABSOLUTE", nb.sub(n, 0.5)), 0.035, 0.0)
        n2, _ = nb.noise(scale=4.0, detail=2)
        m = nb.mul(nb.mul(nb.mul(line, corner), band), nb.mul(nb.mr(n2, 0.42, 0.6), amount), clamp=True)
        mats._apply(nb, st, m, (0.26, 0.26, 0.27), 0.6, None, -0.15)
    return f


def clear_fail(amount=0.4):
    """Sun-burnt clear coat on the roof / bonnet: chalky lighter patches with peeling edges."""
    def f(nb, st):
        u = nb.up(0.70, 0.93)
        n, _ = nb.noise(scale=1.7, detail=7, rough=0.62, distortion=0.5)
        t = 0.72 - amount * 0.28
        m = nb.mul(u, nb.mr(n, t, t + 0.03))
        edge = nb.mul(u, nb.mul(nb.mr(n, t - 0.02, t), nb.mr(n, t + 0.03, t)))
        st.col = nb.mixc(m, st.col, (0.99, 0.99, 0.985))
        st.rough = nb.mixf(m, st.rough, 0.62)
        st.h = nb.sub(st.h, nb.mul(m, 0.25))
        st.col = nb.mixc(nb.mul(edge, 0.3), st.col, (0.70, 0.70, 0.70))
    return f


def rain_marks(top=0.95, amount=0.3):
    """Run-off marks below the windows: slightly duller vertical streaks (no colour)."""
    def f(nb, st):
        n, _ = nb.noise(nb.vscale(nb.P(), (30, 30, 0.8)), scale=1.0, detail=3, rough=0.5)
        n2, _ = nb.noise(scale=1.8, detail=2)
        m = nb.mul(nb.mul(nb.mr(n, 0.55, 0.72), nb.mr(n2, 0.4, 0.65)), nb.mr(nb.sep(nb.P())[2], top, top - 0.4, smooth=True))
        st.rough = nb.mixf(nb.mul(m, amount), st.rough, 0.55)
    return f


# --------------------------------------------------------------------------- body set
PAINT_BASE = 0.86          # neutral paint albedo (headroom for chalky / dusty areas, which are lighter)


def body_materials(sp):
    n = sp.name
    M = {}
    dust_k = sp.dust if sp.dust is not None else 0.5
    mud_k = sp.mud if sp.mud is not None else 0.5
    rust_k = sp.rust if sp.rust is not None else 0.35
    lay = list(sp.paint_layers or [])
    lay.append(mats.fade(amount=0.3, lighten=0.05, desat=0.0, z0=0.8, z1=1.5))
    if sp.clear_fail:
        lay.append(clear_fail(sp.clear_fail))
    lay += [
        rain_marks(sp.belt_z or 0.95, 0.3),
        masked(stone_chips(sp.chips if sp.chips is not None else 0.5)),
        masked(scuffs(sp, sp.scuffs if sp.scuffs is not None else 0.6)),
        masked(arch_rust(sp, rust_k)),
        masked(mats.dirt(amount=0.55, dist=0.03, color=(0.10, 0.085, 0.07), lo=0.25, hi=0.8)),
        masked(road_film(sp, mud_k), keep=0.25),
        masked(top_dust(dust_k), keep=0.5),
    ]
    if sp.dust_coat:
        lay.append(masked(dust_coat(sp, sp.dust_coat, sp.dust_coat_color or (0.60, 0.53, 0.42)), keep=0.2))
    lay += [
        masked(droppings(sp.droppings if sp.droppings is not None else 0.12)),
        mats.custom(cover_to_emit),
    ]
    b = PAINT_BASE
    pc = sp.paint_color or (b, b, b)
    M["paint"] = mats.smart(n + "_paint_src", pc, sp.paint_rough or 0.14, 0.0, var=0.012, var_scale=0.7,
                            micro=0.0, bevel=0.004, group=sp.paint_group or "paint", layers=lay)
    no_glow(M["paint"])
    M["trim"] = mats.smart(n + "_trim", (0.035, 0.035, 0.037), 0.58, 0.0, var=0.08, micro=0.0007, micro_scale=220, layers=[
        sun_fade_plastic(0.55), mats.dirt(amount=0.4, dist=0.04), mats.grime(height=0.5, amount=0.6), mats.dust(amount=0.45)])
    M["rubber"] = mats.smart(n + "_rubber", (0.018, 0.018, 0.019), 0.72, 0.0, var=0.06, bevel=0.002, layers=[
        sun_fade_plastic(0.35), mats.dust(amount=0.5, color=(0.36, 0.33, 0.29))])
    M["gap"] = mats.smart(n + "_gap", (0.006, 0.006, 0.006), 0.9, 0.0, var=0.0, bevel=0.0, layers=[
        mats.dust(amount=0.3, color=(0.2, 0.18, 0.16))])
    M["under"] = mats.smart(n + "_under", (0.05, 0.047, 0.043), 0.9, 0.0, var=0.2, layers=[
        mats.rust(0.45, scale=4, tex="rust_coarse_01", tex_scale=0.5, tint=(0.6, 0.5, 0.42)),
        mats.grime(height=0.6, amount=0.85, color=(0.17, 0.14, 0.11))])
    M["arch"] = mats.smart(n + "_arch", (0.028, 0.028, 0.028), 0.88, 0.0, var=0.2, layers=[
        mats.grime(height=0.9, amount=0.85, color=(0.115, 0.098, 0.078), scale=4)])
    M["bumper"] = mats.smart(n + "_bumper", sp.bumper_color or (0.045, 0.045, 0.048), 0.62, 0.0, var=0.08, micro=0.001,
                             micro_scale=170, layers=[
        sun_fade_plastic(0.5),
        mats.scratches(color=(0.20, 0.20, 0.20), amount=0.6, rough=0.7, metal=0.0, stretch=(1, 0.2, 25), scale=2),
        mats.dirt(amount=0.5, dist=0.05), mats.grime(height=0.5, amount=0.7), mats.dust(amount=0.5)])

    def slats(nb, st):
        _, _, z = xyz(nb)
        s = stripes(nb, z, sp.grille_pitch or 0.021, 0.45, 0.2)
        st.col = nb.mixc(s, st.col, (0.004, 0.004, 0.004))
        st.rough = nb.mixf(s, st.rough, 0.9)
        st.h = nb.sub(st.h, nb.mul(s, 2.2))
    M["grille"] = mats.smart(n + "_grille", (0.04, 0.04, 0.042), 0.5, 0.0, var=0.05, bump_dist=0.006, layers=[
        mats.custom(slats), mats.dirt(amount=0.6, dist=0.05), mats.dust(amount=0.45)])
    for k in ("trim", "rubber", "gap", "under", "arch", "bumper", "grille"):
        if k == "bumper" and sp.bumper_own:      # big unpainted bumpers: sun-faded plastic is grey, and grey takes
            continue                             # the instance tint (a maroon bumper on a red car) -> main material
        in_paint(M[k], sp)
    # lamp internals sit behind an alpha-blended lens: with a mirror finish the engine traces screen-space
    # reflections on them (blocky garbage in such a small concave shape, and the lens on top repeats it). A satin
    # finish (roughness above the SSR cut-off of 0.62) takes the reflection of the surroundings instead.
    M["lamp_house"] = mats.smart(n + "_lamphouse", (0.66, 0.66, 0.68), 0.68, 0.6, var=0.02, layers=[
        mats.dirt(amount=0.5, dist=0.03, color=(0.12, 0.11, 0.1))])

    def facets(nb, st):
        x, _, z = xyz(nb)
        sx = stripes(nb, x, 0.012, 0.5, 0.5)
        sz = stripes(nb, z, 0.012, 0.5, 0.5)
        st.h = nb.add(st.h, nb.mul(nb.add(sx, sz), 0.5))
    M["lamp_back"] = mats.smart(n + "_lampback", (0.90, 0.90, 0.91), 0.68, 0.7, var=0.0, bump_dist=0.003, bevel=0.0,
                                layers=[mats.custom(facets), mats.dirt(amount=0.4, dist=0.03, color=(0.1, 0.09, 0.08))])
    M["reflector"] = mats.smart(n + "_reflector", (0.93, 0.93, 0.94), 0.68, 0.7, var=0.0, bevel=0.0, layers=[
        mats.dirt(amount=0.35, dist=0.03, color=(0.12, 0.11, 0.1))])
    M["bulb_clear"] = mats.smart(n + "_bulb", (0.85, 0.86, 0.84), 0.08, 0.0, var=0.0, bevel=0.0, spec=1.0)
    M["bulb_amber"] = mats.smart(n + "_bulba", (0.85, 0.36, 0.03), 0.10, 0.0, var=0.0, bevel=0.0, spec=1.0)
    M["bulb_red"] = mats.smart(n + "_bulbr", (0.55, 0.02, 0.02), 0.10, 0.0, var=0.0, bevel=0.0, spec=1.0)
    for k in ("lamp_house", "lamp_back", "reflector", "bulb_clear", "bulb_amber", "bulb_red"):
        ao_floor(M[k], 0.7)
    M["lens_lod"] = M["lamp_house"]
    M["chrome"] = mats.smart(n + "_chrome", (0.86, 0.86, 0.87), 0.10, 1.0, var=0.04, layers=[
        mats.dirt(amount=0.6, dist=0.04), mats.rust(amount=0.06, scale=15)])
    M["mirror"] = mats.smart(n + "_mirrorglass", (0.82, 0.84, 0.85), 0.04, 1.0, var=0.02, bevel=0.0, layers=[
        mats.dirt(amount=0.3, dist=0.02)])
    M["exhaust"] = mats.smart(n + "_exhaust", (0.25, 0.24, 0.23), 0.6, 0.6, layers=[
        mats.rust(amount=0.7, scale=10), mats.dirt(amount=0.8, dist=0.03, color=(0.03, 0.03, 0.03))])

    # ---- transparent set (group 'glass')
    def lens_clear(nb, st):
        x, _, z = xyz(nb)
        fl = stripes(nb, x, 0.009, 0.5, 0.5)
        st.h = nb.add(st.h, nb.mul(fl, 0.55))
        hz, _ = nb.noise(scale=3, detail=2)
        haze = nb.mul(nb.mr(hz, 0.3, 0.85), nb.up(-0.6, 0.7))                # yellowed, sanded-looking top
        haze = nb.mul(haze, sp.lens_haze if sp.lens_haze is not None else 0.6)
        st.col = nb.mixc(nb.mul(haze, 0.5), st.col, (0.78, 0.72, 0.52))
        st.rough = nb.add(st.rough, nb.mul(haze, 0.35))
        st.alpha = nb.add(sp.lens_alpha or 0.22, nb.mul(haze, 0.3), clamp=True)
        if sp.head_amber:                                                     # indicator section outboard of this |x|
            m = nb.mr(nb.math("ABSOLUTE", x), sp.head_amber - 0.002, sp.head_amber + 0.002)
            st.col = nb.mixc(m, st.col, (0.86, 0.38, 0.03))
            st.alpha = nb.mixf(m, st.alpha, 0.66)
    M["lens_clear"] = mats.smart(n + "_lensclear", (0.80, 0.83, 0.85), 0.08, 0.0, var=0.0, bump_dist=0.0025, bevel=0.003,
                                 group="glass", spec=1.0, layers=[mats.custom(lens_clear), mats.dust(amount=0.3)])
    M["lens_clear"].surface_render_method = "BLENDED"
    ao_floor(M["lens_clear"], 1.0)

    def lens_red(nb, st):
        x, y, z = xyz(nb)
        cell = nb.maxf(stripes(nb, x, 0.0075, 0.25, 0.2), stripes(nb, z, 0.0075, 0.25, 0.2))
        st.h = nb.sub(st.h, nb.mul(cell, 0.6))
        st.col = nb.mixc(nb.mul(cell, 0.35), st.col, (0.16, 0.004, 0.004))
        a = sp.tail_alpha or 0.80
        st.alpha = a
        for (z0, z1, col, al) in sp.tail_bands or []:
            m = nb.mul(nb.mr(z, z0 - 0.002, z0 + 0.002), nb.mr(z, z1 + 0.002, z1 - 0.002))
            st.col = nb.mixc(m, st.col, col)
            st.alpha = nb.mixf(m, st.alpha, al)
        ax = nb.math("ABSOLUTE", x)
        for (x0, x1, col, al) in sp.tail_xbands or []:
            m = nb.mul(nb.mr(ax, x0 - 0.002, x0 + 0.002), nb.mr(ax, x1 + 0.002, x1 - 0.002))
            st.col = nb.mixc(m, st.col, col)
            st.alpha = nb.mixf(m, st.alpha, al)
    M["lens_red"] = mats.smart(n + "_lensred", (0.50, 0.012, 0.012), 0.10, 0.0, var=0.03, bump_dist=0.002, bevel=0.003,
                               group="glass", spec=1.0, layers=[mats.custom(lens_red), mats.dust(amount=0.4)])
    M["lens_red"].surface_render_method = "BLENDED"
    ao_floor(M["lens_red"], 1.0)

    def glass_fn(frit_w, wipers):
        def f(nb, st):
            x, y, z = xyz(nb)
            e = attr(nb, "v_edge")
            a = sp.glass_alpha or 0.28
            alpha = nb.value(a)
            # dust film: stronger low on the pane and on upward-facing glass, cleaner where the wipers sweep
            n1, _ = nb.noise(scale=5.0, detail=5, rough=0.6)
            n2, _ = nb.noise(nb.vscale(nb.P(), (30, 30, 1.2)), scale=1.0, detail=2)
            film = nb.mul(nb.mr(n1, 0.25, 0.8, 0.35, 1.0), nb.add(0.25, nb.mul(nb.up(0.0, 0.9), 0.6)))
            film = nb.add(film, nb.mul(nb.mr(n2, 0.55, 0.75), 0.25))
            edge_d = nb.mr(e, 0.11, 0.0, 0.0, 0.5)                                # dirt collects near the seals
            film = nb.add(film, edge_d, clamp=True)
            if wipers:
                clean = None
                for (px, py, rad) in wipers:
                    d = nb.math("SQRT", nb.add(nb.mul(nb.sub(x, px), nb.sub(x, px)), nb.mul(nb.sub(y, py), nb.sub(y, py))))
                    c = nb.mul(nb.mr(d, rad + 0.012, rad - 0.012), nb.mr(d, rad * 0.30, rad * 0.30 + 0.02))
                    clean = c if clean is None else nb.maxf(clean, c)
                film = nb.mul(film, nb.sub(1.0, nb.mul(clean, 0.82)))
            film = nb.mul(film, sp.glass_dust if sp.glass_dust is not None else 0.6, clamp=True)
            st.col = nb.mixc(film, st.col, (0.40, 0.37, 0.32))
            st.rough = nb.mixf(film, st.rough, 0.7)
            st.metal = nb.sub(1.0, film)                                          # see 'mirror glass' below
            alpha = nb.add(alpha, nb.mul(film, 0.55), clamp=True)
            if frit_w:
                fr = nb.mr(e, frit_w, frit_w * 0.72)
                dots = nb.mul(nb.mr(e, frit_w * 1.9, frit_w), stripes(nb, nb.add(x, nb.mul(z, 0.5)), 0.006, 0.5, 0.3))
                fr = nb.maxf(fr, nb.mul(dots, 0.8))
                st.col = nb.mixc(fr, st.col, (0.008, 0.008, 0.009))
                st.rough = nb.mixf(fr, st.rough, 0.25)
                st.metal = nb.mul(st.metal, nb.sub(1.0, fr))
                alpha = nb.maxf(alpha, nb.mul(fr, 0.97))
            st.alpha = alpha
        return f
    for key, frit, wip in (("glass", 0.0, None), ("glass_ws", 0.028, sp.wiper_sweep), ("glass_rw", 0.022, sp.rear_sweep)):
        decs = [mats.decal(d["img"], d["vec"], opacity=1.0, rough=0.5, mask_fn=d.get("mask")) for d in (sp.glass_decals or {}).get(key, [])]

        def decal_alpha(nb, st, decs=(sp.glass_decals or {}).get(key, [])):
            for d in decs:
                _, a = nb.image(d["img"], d["vec"](nb), extension="CLIP")
                if d.get("mask") is not None:
                    a = nb.mul(a, d["mask"](nb))
                st.alpha = nb.maxf(st.alpha, a)
                st.metal = nb.mul(st.metal, nb.sub(1.0, a))
        # 'mirror glass': an alpha-blended material has its reflection scaled by alpha too, so a dielectric pane at
        # alpha 0.28 reflects ~1 % and the window reads as a hole. Clean glass is exported metallic with a grey-green
        # base colour instead: no diffuse, reflection = alpha * F0 (0.13 head-on, 0.28 grazing), cabin seen at 0.72.
        M[key] = mats.smart(f"{n}_{key}_src", sp.glass_color or (0.46, 0.52, 0.50), 0.035, 1.0, var=0.0, bevel=0.0, group="glass",
                            spec=1.0, layers=[mats.custom(glass_fn(frit, wip))] + decs + [mats.custom(decal_alpha)])
        M[key].surface_render_method = "BLENDED"
        ao_floor(M[key], 1.0)
    # ---- plates
    for key, text in (("plate_f", sp.plate_text or "B47 21KD"), ("plate_r", sp.plate_text or "B47 21KD")):
        img = plate_graphic(text, f"{n}_{key}")
        z = sp.plate_f_z if key == "plate_f" else sp.plate_r_z
        z = z if z is not None else 0.4
        px = sp.get(key + "_x") or 0.0
        vec = (mats.vec_plane("X", "Z", px - 0.26, px + 0.26, z - 0.056, z + 0.056) if key == "plate_f" else
               mats.vec_plane("-X", "Z", -px - 0.26, -px + 0.26, z - 0.056, z + 0.056))
        M[key] = mats.smart(f"{n}_{key}", (0.9, 0.9, 0.88), 0.35, 0.0, var=0.03, bevel=0.002, layers=[
            mats.decal(img, vec, opacity=1.0, rough=0.4), mats.dirt(amount=0.6, dist=0.02),
            mats.grime(height=0.9, amount=0.35, color=(0.3, 0.27, 0.22)), mats.dust(amount=0.3)])
    for fn in sp.extra_mats or []:              # design-specific materials (livery vinyl...): fn(sp, M)
        fn(sp, M)
    return M


# --------------------------------------------------------------------------- wheel set
def wheel_materials(sp, R=0.292, Rr=0.178, W=0.175):
    n = sp.name
    M = {}
    te = W / 2 * 0.80
    side_img = sidewall_graphic(n + "_sidewall", sp.tyre_brand or BRAND_TYRE, sp.tyre_size or "175/65 R14 82T")

    def tread(nb, st):
        r, a, x = polar_x(nb)
        ax = nb.math("ABSOLUTE", x)
        on_tread = nb.mul(nb.mr(r, R - 0.016, R - 0.010), nb.mr(ax, te + 0.004, te - 0.002))
        arc = nb.mul(a, R)
        # lateral sipes, alternating between ribs; shoulder lugs
        rib = nb.math("FLOOR", nb.mul(nb.add(x, te), 1.0 / (2 * te / 5)))
        sh = nb.mul(rib, 0.0137)
        sipe = stripes(nb, nb.add(nb.add(arc, sh), nb.mul(x, 0.45)), 0.031, 0.16, 0.06)
        fine = stripes(nb, nb.add(arc, nb.mul(x, -0.8)), 0.0155, 0.10, 0.05)
        hgt = nb.mul(on_tread, nb.maxf(sipe, nb.mul(fine, 0.5)))
        st.h = nb.sub(st.h, nb.mul(hgt, 2.4))
        st.col = nb.mixc(nb.mul(hgt, 0.6), st.col, (0.010, 0.010, 0.011))
        shoulder = nb.mul(nb.mr(ax, te - 0.004, te + 0.004), nb.mr(r, R - 0.034, R - 0.022))
        lug = stripes(nb, arc, 0.031, 0.3, 0.08)
        st.h = nb.sub(st.h, nb.mul(nb.mul(shoulder, lug), 1.6))
        # sidewall: lettering + concentric ribs
        rs0, rs1 = Rr + 0.028, R - 0.040
        v = nb.mr(r, rs0, rs1, 0.0, 1.0, clamp=False)
        u = nb.sub(1.0, nb.mul(nb.add(a, math.pi), 1.0 / math.tau))       # reads left to right seen from outside (+X)
        txt, _ = nb.image(side_img, nb.comb(u, v, 0.0), extension="REPEAT")
        on_side = nb.mul(nb.mr(r, rs0 - 0.002, rs0 + 0.002), nb.mr(r, rs1 + 0.002, rs1 - 0.002))
        letter = nb.mul(nb.bw(txt), on_side)
        st.h = nb.add(st.h, nb.mul(letter, 0.9))
        ribs = nb.mul(stripes(nb, r, 0.004, 0.35, 0.3), nb.mul(nb.mr(r, Rr + 0.004, Rr + 0.010), nb.mr(r, Rr + 0.026, Rr + 0.020)))
        st.h = nb.add(st.h, nb.mul(ribs, 0.35))
        ring = nb.mr(nb.math("ABSOLUTE", nb.sub(r, R - 0.036)), 0.0016, 0.0006)
        st.h = nb.add(st.h, nb.mul(ring, 0.5))
        # road dust: packed in the grooves, film on the tread, brown haze on the sidewall
        n1, _ = nb.noise(scale=9, detail=4)
        st.col = nb.mixc(nb.mul(on_tread, 0.45), st.col, (0.11, 0.10, 0.085))
        haze = nb.mul(nb.mr(n1, 0.3, 0.75), nb.mr(r, Rr, R))
        st.col = nb.mixc(nb.mul(haze, 0.35), st.col, (0.16, 0.13, 0.10))
        st.rough = nb.add(st.rough, nb.mul(haze, 0.08), clamp=True)
    M["tyre"] = mats.smart(n + "_tyre", (0.022, 0.022, 0.024), 0.84, 0.0, var=0.05, micro=0.0004, micro_scale=320,
                           bump_dist=0.0032, bevel=0.0025, layers=[mats.custom(tread), mats.dirt(amount=0.55, dist=0.012, color=(0.17, 0.14, 0.11))])

    def brake_dust(amount=0.7):
        def f(nb, st):
            r, a, x = polar_x(nb)
            n1, _ = nb.noise(scale=14, detail=5)
            m = nb.mul(nb.mul(nb.mr(n1, 0.2, 0.8, 0.4, 1.0), nb.mr(nb.ao(0.035), 0.95, 0.35)), amount, clamp=True)
            mats._apply(nb, st, m, (0.075, 0.06, 0.05), 0.85, 0.0)
            film = nb.mul(nb.mr(n1, 0.35, 0.7), amount * 0.35)
            mats._apply(nb, st, film, (0.13, 0.105, 0.085), 0.7, None)
        return f

    def curb_rash(r0):
        def f(nb, st):
            r, a, x = polar_x(nb)
            n1, _ = nb.noise(nb.comb(nb.mul(a, 1.2), 0.0, 0.0), scale=2.0, detail=2)
            n2, _ = nb.noise(scale=90, detail=3)
            m = nb.mul(nb.mul(nb.mr(r, r0 - 0.012, r0), nb.mr(n1, 0.56, 0.62)), nb.mr(n2, 0.35, 0.6))
            mats._apply(nb, st, m, (0.55, 0.55, 0.56), 0.55, 0.6, -0.5)
        return f
    M["hubcap"] = mats.smart(n + "_hubcap", sp.hubcap_color or (0.56, 0.57, 0.59), 0.36, 0.35, var=0.04, bump_dist=0.003,
                             bevel=0.003, layers=[curb_rash(Rr - 0.006),
                                                  mats.scratches(color=(0.30, 0.30, 0.31), amount=0.4, metal=0.2, stretch=(1, 1, 1), scale=6),
                                                  brake_dust(0.75)])
    M["alloy"] = mats.smart(n + "_alloy", sp.alloy_color or (0.70, 0.71, 0.72), 0.30, 0.9, var=0.03, bevel=0.003, layers=[
        curb_rash(Rr + 0.010), brake_dust(0.8)])
    M["rim"] = mats.smart(n + "_rim", (0.20, 0.20, 0.21), 0.5, 0.7, var=0.08, layers=[
        curb_rash(Rr + 0.012), mats.rust(amount=0.22, scale=12, tex_scale=0.3), brake_dust(0.7)])
    M["steel"] = mats.smart(n + "_steel", (0.035, 0.035, 0.037), 0.6, 0.4, var=0.1, layers=[
        mats.rust(amount=0.3, scale=14, tex_scale=0.3), brake_dust(0.6)])

    def disc(nb, st):
        r, a, x = polar_x(nb)
        rings = stripes(nb, r, 0.0021, 0.5, 0.5)
        st.h = nb.add(st.h, nb.mul(rings, 0.10))
        n1, _ = nb.noise(nb.comb(r, 0.0, 0.0), scale=260, detail=2)
        st.rough = nb.add(st.rough, nb.mul(nb.sub(n1, 0.5), 0.25), clamp=True)
        st.col = nb.mixc(nb.mul(nb.mr(n1, 0.55, 0.8), 0.5), st.col, (0.30, 0.25, 0.22))
    M["brake"] = mats.smart(n + "_brake", (0.46, 0.45, 0.44), 0.32, 1.0, var=0.04, bump_dist=0.001, bevel=0.002, layers=[
        mats.custom(disc), mats.rust(amount=0.5, scale=9, tex_scale=0.25, edge_boost=1.2, tint=(0.8, 0.6, 0.5)),
        mats.dirt(amount=0.6, dist=0.02, color=(0.07, 0.05, 0.04))])
    M["caliper"] = mats.smart(n + "_caliper", (0.10, 0.10, 0.105), 0.7, 0.5, var=0.1, micro=0.0015, micro_scale=160, layers=[
        mats.rust(amount=0.45, scale=10, tex_scale=0.3), brake_dust(0.8)])
    M["nut"] = mats.smart(n + "_nut", (0.48, 0.48, 0.49), 0.35, 1.0, var=0.05, bevel=0.0015, layers=[
        mats.rust(amount=0.35, scale=30, tex_scale=0.2), brake_dust(0.6)])
    M["wheel_dark"] = mats.smart(n + "_wdark", (0.02, 0.02, 0.021), 0.8, 0.2, var=0.1, bevel=0.002, layers=[brake_dust(0.5)])
    M["chrome"] = mats.smart(n + "_wchrome", (0.82, 0.82, 0.83), 0.14, 1.0, var=0.03, layers=[brake_dust(0.5)])
    return M


# --------------------------------------------------------------------------- interior set
def interior_materials(sp):
    n = sp.name
    M = {}
    seat_col = sp.seat_color or (0.20, 0.21, 0.24)
    lay = [mats.dirt(amount=0.6, dist=0.08), mats.dust(amount=0.25)]
    M["seat"] = mats.smart(n + "_seat", seat_col, 0.9, 0.0, tex=sp.seat_tex or "cotton_jersey", tex_mode="tint", tex_scale=0.25,
                           bump_tex=0.25, var=0.1, bevel=0.006, layers=[
        mats.custom(lambda nb, st: st.__setitem__("col", nb.mixc(nb.mul(stripes(nb, nb.sep(nb.P())[0], 0.045, 0.12, 0.1), 0.35), st.col, (0.02, 0.02, 0.022)))),
        *lay])
    M["int_plastic"] = mats.smart(n + "_iplastic", sp.dash_color or (0.075, 0.075, 0.08), 0.55, 0.0, var=0.06, micro=0.0007,
                                  micro_scale=240, bevel=0.005, layers=[mats.dirt(amount=0.4, dist=0.05), mats.dust(amount=0.5, color=(0.35, 0.33, 0.30))])
    M["int_dark"] = mats.smart(n + "_idark", (0.018, 0.018, 0.02), 0.6, 0.0, var=0.05, layers=[mats.dust(amount=0.4)])
    M["int_door"] = mats.smart(n + "_idoor", sp.door_color or (0.15, 0.155, 0.165), 0.8, 0.0, tex="rough_linen", tex_mode="tint",
                               tex_scale=0.4, var=0.08, layers=lay)
    M["int_trim"] = mats.smart(n + "_itrim", sp.trim_color or (0.20, 0.20, 0.20), 0.7, 0.0, var=0.05, micro=0.0006, micro_scale=200,
                               layers=[mats.dirt(amount=0.5, dist=0.06)])
    M["headliner"] = mats.smart(n + "_headliner", sp.head_color or (0.40, 0.39, 0.36), 0.95, 0.0, tex="rough_linen", tex_mode="tint",
                                tex_scale=0.3, var=0.06, layers=[mats.dirt(amount=0.5, dist=0.1, color=(0.2, 0.18, 0.15))])
    M["carpet"] = mats.smart(n + "_carpet", (0.055, 0.055, 0.06), 0.97, 0.0, tex="terry_cloth", tex_mode="tint", tex_scale=0.3,
                             bump_tex=0.3, var=0.15, layers=[mats.dirt(amount=0.5, dist=0.1, color=(0.16, 0.13, 0.10)),
                                                             mats.dust(amount=0.5, color=(0.25, 0.22, 0.18))])
    M["chrome_int"] = mats.smart(n + "_ichrome", (0.8, 0.8, 0.81), 0.18, 1.0, var=0.03)
    gi = gauges_graphic(n + "_gauges")
    cab = sp.cab
    gx = cab.get("steer_x", 0.36)
    gz = cab.dash_z + 0.012
    M["gauges"] = mats.smart(n + "_gauges", (0.012, 0.012, 0.014), 0.2, 0.0, var=0.0, bevel=0.0, layers=[
        mats.decal(gi, mats.vec_plane("-X", "Z", -gx - 0.135, -gx + 0.135, gz - 0.036, gz + 0.036), opacity=1.0, rough=0.25),
        mats.dust(amount=0.3)])
    M["mirror"] = mats.smart(n + "_imirror", (0.8, 0.82, 0.83), 0.05, 1.0, var=0.0, bevel=0.0)
    M["freshener"] = mats.smart(n + "_fresh", (0.05, 0.30, 0.12), 0.85, 0.0, var=0.1, bevel=0.0)
    M["shade"] = mats.smart(n + "_shade", (0.72, 0.73, 0.74), 0.32, 0.85, var=0.05, micro=0.004, micro_scale=35, bump_dist=0.004,
                            layers=[mats.dust(amount=0.3)])
    M["jacket"] = mats.smart(n + "_jacket", sp.jacket_color or (0.12, 0.16, 0.24), 0.9, 0.0, tex="denim_fabric", tex_mode="tint",
                             tex_scale=0.3, bump_tex=0.4, var=0.12, bevel=0.0, layers=[mats.dirt(amount=0.4, dist=0.05)])
    M["cardboard"] = mats.smart(n + "_cardboard", (0.42, 0.31, 0.19), 0.9, 0.0, var=0.12, micro=0.001, micro_scale=90,
                                layers=[mats.dirt(amount=0.5, dist=0.04), mats.edge_wear(color=(0.55, 0.45, 0.32), amount=0.4, metal=0.0, rough=0.9)])
    M["paper"] = mats.smart(n + "_paper", (0.80, 0.79, 0.74), 0.8, 0.0, var=0.06, bevel=0.0)
    M["bottle"] = mats.smart(n + "_bottle", (0.30, 0.45, 0.55), 0.15, 0.0, var=0.02, bevel=0.002, spec=1.0)
    return M
