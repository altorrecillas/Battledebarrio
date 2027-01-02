#!/usr/bin/env python3
"""Battle de Barrio audio build.

Renders every registered sound (tools/audio/gen/*.py), post-processes, normalizes,
encodes OGG Vorbis into public/assets/audio/<cat>/ and writes the manifests
(public/assets/audio/manifest.json + src/audio/soundManifest.js).

Usage (from the repo root):
  tools/audio/.venv/bin/python tools/audio/build.py                 # everything
  tools/audio/.venv/bin/python tools/audio/build.py --only 'toro_ar.*'  --sheet
  tools/audio/.venv/bin/python tools/audio/build.py --list
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import math
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from lib import analysis as A  # noqa: E402
from lib.dsp import SR, fade, finish, limiter, undb  # noqa: E402
from lib.registry import SOUNDS  # noqa: E402

OUT_DIR = os.path.join(ROOT, "public", "assets", "audio")
WAV_DIR = os.path.join(HERE, "_build", "wav")
RENDERS = os.path.join(ROOT, "docs", "renders", "audio")
MODULES = ["gen.weapons", "gen.mechanics", "gen.footsteps", "gen.impacts", "gen.feedback", "gen.explosions",
           "gen.ambience", "gen.music",
           # recorded CC0 sources (tools/audio/sources.py): re-register names over the synthetic versions when
           # the source is downloaded; otherwise the synthetic generator above stays in place
           "gen.rec_weapons", "gen.rec_mechanics", "gen.rec_foley", "gen.rec_impacts", "gen.rec_ambience", "gen.verbena", "gen.calas", "gen.barrio"]


def load_modules(only_modules=None):
    import importlib

    for m in MODULES:
        if only_modules and m not in only_modules:
            continue
        try:
            importlib.import_module(m)
        except ModuleNotFoundError as e:
            if e.name == m:
                continue
            raise


def file_base(name, v, variants):
    base = name.replace(".", "_")
    return f"{base}_{v + 1}" if variants > 1 else base


def normalize(x, norm, loop=False):
    if norm is None:
        return limiter(x, -0.5, 1.0, 50.0) if np.max(np.abs(x)) > undb(-0.5) else x
    kind = norm[0]
    if kind == "peak":
        p = np.max(np.abs(x))
        return x * (undb(norm[1]) / p) if p > 0 else x
    target, ceiling = norm[1], norm[2]
    if kind == "lufs":
        cur = A.momentary_max(x)
    elif kind == "short":
        cur = A.short_max(x, 0.05)
    elif kind == "int":
        cur = A.integrated(x)
    else:
        raise ValueError(kind)
    y = x * undb(target - cur)
    if np.max(np.abs(y)) > undb(ceiling):
        if loop:
            # limiter state at the seam must match: limit a 3x tiled copy and keep the middle
            n = y.shape[-1]
            t = np.concatenate([y, y, y], axis=-1)
            t = limiter(t, ceiling, 1.5, 60.0)
            y = t[..., n:2 * n]
        else:
            y = limiter(y, ceiling, 1.5, 60.0)
    return y


def render_one(name, v):
    load_modules()
    spec = SOUNDS[name]
    from lib.dsp import rng_for

    rng = rng_for(name, v)
    x = spec["fn"](rng, v)
    x = np.asarray(x, dtype=np.float64)
    if spec["stereo"] and x.ndim == 1:
        x = np.vstack([x, x])
    if not spec["stereo"] and x.ndim == 2:
        x = 0.5 * (x[0] + x[1])
    if not spec["loop"]:
        x = finish(x, fout=0.015)
    else:
        x = x - np.mean(x, axis=-1, keepdims=True)  # DC removal keeps the loop seamless
    x = normalize(x, spec["norm"], spec["loop"])
    if not spec["loop"]:
        # tiny fade-in only if the very first sample is non-zero (avoid clicks, keep transients)
        if np.max(np.abs(x[..., :2])) > 1e-3:
            x = fade(x, 0.0004, 0.0)
    base = file_base(name, v, spec["variants"])
    cat = spec["cat"]
    os.makedirs(os.path.join(WAV_DIR, cat), exist_ok=True)
    os.makedirs(os.path.join(OUT_DIR, cat), exist_ok=True)
    wav = os.path.join(WAV_DIR, cat, base + ".wav")
    ogg = os.path.join(OUT_DIR, cat, base + ".ogg")
    data = x.T if x.ndim == 2 else x
    sf.write(wav, np.clip(data, -1, 1), SR, subtype="PCM_24")
    cmd = ["oggenc", "-Q", "-q", str(spec["q"]), "-o", ogg, wav]
    subprocess.run(cmd, check=True)
    return dict(name=name, v=v, file=f"{cat}/{base}.ogg", dur=x.shape[-1] / SR, ch=1 if x.ndim == 1 else 2,
                bytes=os.path.getsize(ogg))


def write_manifests(results):
    by = {}
    for r in sorted(results, key=lambda r: (r["name"], r["v"])):
        spec = SOUNDS[r["name"]]
        e = by.setdefault(r["name"], dict(files=[], dur=[], cat=spec["cat"], loop=spec["loop"], ch=r["ch"],
                                          desc=spec["desc"], aliases=spec["aliases"]))
        e["files"].append(r["file"])
        e["dur"].append(round(r["dur"], 3))
    # merge with an existing manifest so partial builds keep the rest
    mpath = os.path.join(OUT_DIR, "manifest.json")
    old = {}
    if os.path.exists(mpath):
        try:
            old = json.load(open(mpath))["sounds"]
        except Exception:
            old = {}
    old.update(by)
    known = set(SOUNDS.keys())
    sounds = {k: v for k, v in sorted(old.items()) if k in known}
    aliases = {}
    for k, v in sounds.items():
        for a in v.get("aliases", []):
            aliases[a] = k
    total = 0
    for v in sounds.values():
        for f in v["files"]:
            p = os.path.join(OUT_DIR, f)
            if os.path.exists(p):
                total += os.path.getsize(p)
    doc = {"version": 1, "base": "assets/audio/", "sampleRate": SR, "totalBytes": total, "sounds": sounds, "aliases": aliases}
    with open(mpath, "w") as fh:
        json.dump(doc, fh, indent=1)
    js = os.path.join(ROOT, "src", "audio", "soundManifest.js")
    slim = {k: {"files": v["files"], "dur": v["dur"], "cat": v["cat"], "loop": v["loop"], "ch": v["ch"]} for k, v in sounds.items()}
    with open(js, "w") as fh:
        fh.write("// AUTO-GENERATED by tools/audio/build.py — do not edit by hand.\n")
        fh.write("// name -> { files (relative to /assets/audio/), dur (s), cat, loop, ch }\n")
        fh.write("export const SOUND_FILES = " + json.dumps(slim, separators=(",", ":")) + ";\n")
        fh.write("export const SOUND_ALIASES = " + json.dumps(aliases, separators=(",", ":")) + ";\n")
        fh.write(f"export const AUDIO_TOTAL_BYTES = {total};\n")
    return doc


def analyse(results, sheets=True):
    """Decode the encoded OGGs back and measure them; spectrogram sheets per category."""
    os.makedirs(RENDERS, exist_ok=True)
    report = {}
    per_cat = {}
    for r in sorted(results, key=lambda r: (r["name"], r["v"])):
        p = os.path.join(OUT_DIR, r["file"])
        x, sr = sf.read(p, always_2d=True)
        x = x.T
        if x.shape[0] == 1:
            x = x[0]
        m = A.metrics(x)
        spec = SOUNDS[r["name"]]
        if spec["loop"]:
            m.update(A.loop_seam(x))
        m["bytes"] = r["bytes"]
        report[r["file"]] = m
        if r["v"] == 0 and spec["sheet"]:
            per_cat.setdefault(spec["cat"], []).append((r["name"], x))
    rpath = os.path.join(HERE, "_build", "report.json")
    old = {}
    if os.path.exists(rpath):
        try:
            old = json.load(open(rpath))
        except Exception:
            old = {}
    old.update(report)
    with open(rpath, "w") as fh:
        json.dump(old, fh, indent=1)
    if sheets:
        for cat, items in per_cat.items():
            for i in range(0, len(items), 16):
                chunk = items[i:i + 16]
                suffix = f"_{i // 16 + 1}" if len(items) > 16 else ""
                A.plot_sheet(chunk, os.path.join(RENDERS, f"sheet_{cat}{suffix}.png"), cols=4, title=f"{cat}{suffix}")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None, help="glob patterns of sound names")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--sheet", action="store_true", help="write spectrogram sheets")
    ap.add_argument("--no-analyse", action="store_true")
    ap.add_argument("--analyse-only", action="store_true")
    args = ap.parse_args()
    load_modules()
    names = sorted(SOUNDS.keys())
    if args.only:
        names = [n for n in names if any(fnmatch.fnmatch(n, p) for p in args.only)]
    if args.list:
        for n in names:
            s = SOUNDS[n]
            print(f"{n:34s} x{s['variants']}  {s['cat']:10s} {'loop' if s['loop'] else ''}")
        print(len(names), "sounds")
        return
    if args.analyse_only:
        results = []
        for n in names:
            spec = SOUNDS[n]
            for v in range(spec["variants"]):
                f = f"{spec['cat']}/{file_base(n, v, spec['variants'])}.ogg"
                p = os.path.join(OUT_DIR, f)
                if os.path.exists(p):
                    results.append(dict(name=n, v=v, file=f, bytes=os.path.getsize(p)))
        rep = analyse(results, sheets=args.sheet)
        for k, v in sorted(rep.items()):
            if k.endswith("_1.ogg") or not any(k.endswith(f"_{i}.ogg") for i in range(2, 9)):
                print(f"{k:46s} {v['dur']:6.2f}s pk{v['peak_db']:6.1f} r50{v['rms50_db']:6.1f} sub{v['sub<60']:.2f} "
                      f"low{v['low60-250']:.2f} mid{v['mid250-2k']:.2f} hi{v['hi2k-8k']:.2f} air{v['air>8k']:.2f} c{v['centroid']:6.0f}")
        return
    tasks = [(n, v) for n in names for v in range(SOUNDS[n]["variants"])]
    t0 = time.time()
    results = []
    errors = []
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(render_one, n, v): (n, v) for n, v in tasks}
        for f in as_completed(futs):
            try:
                results.append(f.result())
            except Exception as e:  # keep going, report at the end
                import traceback

                errors.append((futs[f], traceback.format_exc()))
    print(f"rendered {len(results)} files in {time.time() - t0:.1f}s")
    for (n, v), tb in errors:
        print(f"ERROR {n}[{v}]\n{tb}")
    if not results:
        sys.exit(1)
    doc = write_manifests(results)
    print(f"manifest: {len(doc['sounds'])} sounds, {doc['totalBytes'] / 1e6:.2f} MB total")
    if not args.no_analyse:
        rep = analyse(results, sheets=args.sheet)
        bad = [(k, v) for k, v in rep.items() if v["tp_db"] > -0.1 or abs(v["dc"]) > 2e-3 or v["clip"] > 0]
        for k, v in bad:
            print(f"WARN {k}: tp {v['tp_db']:.2f} dB, dc {v['dc']:.4f}, clip {v['clip']}")
        for k, v in sorted(rep.items()):
            extra = f" seam {v['jump_ratio']:.2f}/{v['rms_ratio_db']:+.1f}dB" if "jump_ratio" in v else ""
            print(f"{k:46s} {v['dur']:6.2f}s pk{v['peak_db']:6.1f} tp{v['tp_db']:6.1f} M{v['lufs_m']:6.1f} "
                  f"I{v['lufs_i']:6.1f} r50{v['rms50_db']:6.1f} dc{v['dc']:+.4f} sub{v['sub<60']:.2f} low{v['low60-250']:.2f} "
                  f"mid{v['mid250-2k']:.2f} hi{v['hi2k-8k']:.2f} air{v['air>8k']:.2f}{extra}")
    if errors:
        sys.exit(2)


if __name__ == "__main__":
    main()
