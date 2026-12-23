#!/usr/bin/env python3
"""Inspection plots for rendered sounds (reads tools/audio/_build/wav).

  inspect_sounds.py --names toro_ar.fire chispa_smg.fire --zoom 0.12 --out docs/renders/audio/x.png
"""
import argparse, os, sys
import soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import analysis as A  # noqa
from lib.registry import SOUNDS  # noqa
import build  # noqa

ap = argparse.ArgumentParser()
ap.add_argument("--names", nargs="+", required=True)
ap.add_argument("--variant", type=int, default=0)
ap.add_argument("--zoom", type=float, default=0.0)
ap.add_argument("--spectra", action="store_true")
ap.add_argument("--sheet", action="store_true")
ap.add_argument("--out", required=True)
a = ap.parse_args()
build.load_modules()
items = []
for n in a.names:
    spec = SOUNDS[n]
    base = build.file_base(n, a.variant, spec["variants"])
    x, sr = sf.read(os.path.join(HERE, "_build", "wav", spec["cat"], base + ".wav"), always_2d=True)
    x = x.T
    items.append((n, x if x.shape[0] == 2 else x[0]))
if a.zoom:
    A.plot_zoom(items, a.out.replace(".png", "_zoom.png"), 0.0, a.zoom)
if a.spectra:
    A.plot_spectrum_compare(items, a.out.replace(".png", "_spectra.png"))
if a.sheet:
    A.plot_sheet(items, a.out, cols=min(4, len(items)))
print("ok")
