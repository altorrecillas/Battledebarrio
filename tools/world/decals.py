"""Decal atlas layout (2048 x 2048, pixel rects with the origin at the image top-left).

Shared by make_textures.py (generation) and the level builder (placement, lvl/decal_place.py).
Ground decals: road paint, manholes, drains, cracks, patches, oil, puddles, tyre wear, grime, litter.
Wall decals: graffiti (original tags), posters, water drips, rising damp.
"""
ATLAS = 2048

RECTS = {
    # ---- road paint (tinted by vertex colour: white / yellow)
    'paint_a':      (0, 0, 1024, 128),
    'paint_b':      (0, 128, 1024, 256),
    'tyre':         (1024, 0, 1536, 128),
    'grime_strip':  (1024, 128, 1536, 256),
    'drain':        (1536, 0, 1792, 128),
    'gully':        (1536, 128, 1792, 256),
    'manhole':      (1792, 0, 2048, 256),
    # ---- asphalt damage, liquids, dirt
    'cracks_a':     (0, 256, 512, 768),
    'cracks_b':     (512, 256, 1024, 768),
    'puddle':       (1024, 256, 1536, 512),
    'patch':        (1024, 512, 1536, 768),
    'manhole_sq':   (1536, 256, 1792, 512),
    'oil_a':        (1792, 256, 2048, 512),
    'oil_b':        (1536, 512, 1792, 768),
    'dirt_a':       (1792, 512, 2048, 768),
    # ---- graffiti (original), litter, stains
    'graf_0':       (0, 768, 512, 1024),
    'graf_1':       (512, 768, 1024, 1024),
    'graf_2':       (0, 1024, 512, 1280),
    'graf_3':       (512, 1024, 1024, 1280),
    'litter':       (1024, 768, 1536, 1024),
    'stains':       (1536, 768, 1792, 1024),
    'dirt_b':       (1792, 768, 2048, 1024),
    'graf_wide':    (1024, 1024, 2048, 1280),
    # ---- posters, drips, damp
    'poster_0':     (0, 1280, 256, 1664),
    'poster_1':     (256, 1280, 512, 1664),
    'poster_2':     (512, 1280, 768, 1664),
    'poster_3':     (768, 1280, 1024, 1664),
    'drips_a':      (1024, 1280, 1280, 1792),
    'drips_b':      (1280, 1280, 1536, 1792),
    'damp':         (1536, 1280, 2048, 1792),
    'leaves':       (0, 1664, 512, 2048),
    'zebra':        (512, 1664, 1024, 2048),
    'sidewalk_mix': (1024, 1792, 2048, 2048),
}


def rect_uv(name, inset=2):
    """-> (u0, v0, u1, v1) with v measured from the image bottom (glTF/Blender convention used by the map)."""
    x0, y0, x1, y1 = RECTS[name]
    s = float(ATLAS)
    return ((x0 + inset) / s, 1.0 - (y1 - inset) / s, (x1 - inset) / s, 1.0 - (y0 + inset) / s)
