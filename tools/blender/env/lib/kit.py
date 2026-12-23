"""Prop registry + the standard build pipeline used by every prop script."""
from . import bake, core, export

REGISTRY = {}


def prop(name, **meta):
    """Decorator: register a builder. The builder returns a dict (see run())."""
    def deco(fn):
        REGISTRY[name] = dict(fn=fn, **meta)
        return fn
    return deco


def standard(name, parts, size, surface, category, col=None, lod1_ratio=None, groups=None, extra_parts=(),
             pivot="bottom", extras=None, bake_kw=None, margin=0.004, lod1=None):
    """atlas -> bake -> export materials -> assemble (root / LOD0 / LOD1 / COL). Returns root."""
    bk = dict(bake_kw or {})
    import os as _os
    if _os.environ.get("ENV_FAST") == "1":
        size = max(256, size // 4)
        bk["samples_ao"] = 24
        bk["samples_emit"] = 6
        bk["samples_nrm"] = 4
    ob = bake.atlas(parts, name + "_bake", margin=margin)
    tex = bake.bake(ob, name, size, **bk)
    bake.assign_export_materials(ob, name, tex, groups)
    bake.strip_uv(ob)
    for p in extra_parts:
        core.apply_modifiers(p)
        core.apply_transform(p)
        bake.strip_uv(p, keep=("UVMap",) if p.get("keep_uv") else ())
        if "UVMap" not in p.data.uv_layers:
            p.data.uv_layers.new(name="UVMap")
    if callable(lod1):
        lod1 = lod1(ob, list(extra_parts))
    ex = dict(extras or {})
    ex.setdefault("texture_size", size)
    root, lod0, l1, c = export.assemble(name, [ob, *extra_parts], surface, category, col, lod1_ratio, pivot, ex,
                                        lod1=lod1)
    return root
