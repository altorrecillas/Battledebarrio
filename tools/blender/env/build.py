"""Environment-kit build driver.

  blender -b --factory-startup -P tools/blender/env/build.py -- <prop|module|all> [...] [options]

options:
  --no-render        skip the Cycles preview
  --render-only      do not rebuild, just re-render the existing GLB(s)
  --samples N        preview samples (default 96)
  --list             list registered props

Each prop: build (model + procedural materials) -> bake texture set -> GLB in
public/assets/env/props/ -> re-import + verify -> props_manifest.json -> preview PNG
in docs/renders/env/.
"""
import importlib
import json
import os
import pkgutil
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from lib import core, export, kit, render  # noqa: E402


def load_modules():
    import props
    mods = {}
    for m in pkgutil.iter_modules(props.__path__):
        mods[m.name] = importlib.import_module(f"props.{m.name}")
    return mods


def main(argv):
    opts = {"render": True, "render_only": False, "samples": 96}
    names = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--no-render":
            opts["render"] = False
        elif a == "--render-only":
            opts["render_only"] = True
        elif a == "--samples":
            opts["samples"] = int(argv[i + 1])
            i += 1
        elif a == "--list":
            names.append("__list__")
        else:
            names.append(a)
        i += 1
    mods = load_modules()
    if "__list__" in names:
        for n, spec in kit.REGISTRY.items():
            print(n, spec.get("module"))
        return 0
    todo = []
    for n in names:
        if n == "all":
            todo += list(kit.REGISTRY)
        elif n in kit.REGISTRY:
            todo.append(n)
        elif n in mods:
            todo += [k for k, s in kit.REGISTRY.items() if s["fn"].__module__ == f"props.{n}"]
        else:
            print("unknown prop/module", n)
    failures = []
    for name in todo:
        spec = kit.REGISTRY[name]
        t0 = time.time()
        try:
            path = os.path.join(core.OUT_DIR, f"{name}.glb")
            rcfg = {}
            if not opts["render_only"]:
                core.reset()
                res = spec["fn"]() or {}
                root = res["root"]
                rcfg = res.get("render", {})
                export.export_glb(root, path, quality=res.get("quality", 88), attributes=res.get("attributes", False))
                info = export.verify(path)
                has_col = any(k == "COL" for k in info["mesh_tris"])
                entry = {
                    "id": name, "file": info["file"], "node": name, "size": info["size"], "tris": info["tris"],
                    "sizeKB": info["sizeKB"],
                    "surface": spec.get("surface") or res.get("surface"), "category": spec.get("category"),
                    "collider": res.get("collider", "mesh") if has_col else None,
                    "colliderNode": "COL" if has_col else None,
                    "lod1": next((k for k in info["mesh_tris"] if k.endswith("_LOD1")), None),
                    "lod1Tris": next((v for k, v in info["mesh_tris"].items() if k.endswith("_LOD1")), None),
                    "materials": info["materials"], "pivot": (info.get("extras") or {}).get("pivot", "bottom"),
                    "notes": res.get("notes", spec.get("notes", "")),
                }
                for k in ("tint", "variants", "placement", "tags", "animated", "lights"):
                    if k in res:
                        entry[k] = res[k]
                export.update_manifest(name, entry)
                print("VERIFY", json.dumps(info))
            else:
                export.verify(path)
            if opts["render"]:
                rc = dict(spec.get("render", {}))
                rc.update(rcfg)
                rc.setdefault("samples", opts["samples"] if os.environ.get("ENV_FAST") != "1" else 32)
                outs = render.preview(name, **rc)
                print("RENDER", outs)
            print(f"DONE {name} in {time.time() - t0:.1f}s")
        except Exception:
            traceback.print_exc()
            failures.append(name)
    if failures:
        print("FAILED:", failures)
        return 1
    return 0


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    code = main(argv)
    sys.stdout.flush()
    if code:
        sys.exit(code)
