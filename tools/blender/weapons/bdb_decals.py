#!/usr/bin/env python3
"""
bdb_decals.py - rasterise marking / sticker images for weapon decals.
Runs with the *system* python3 (needs Pillow). Called by bdb_lib.render_decal_images().

Spec JSON: {"fonts": {key: ttf_path}, "decals": [ {name, out, w, h, bg?, items:[...]} ]}
Item types (coordinates in pixels, colours RGBA 0-255):
  {"t":"text", "text":..., "font":key, "size":px, "xy":[x,y], "anchor":"mm", "fill":[r,g,b,a],
   "spacing":px (letter spacing, optional), "stroke":px, "stroke_fill":[...]}
  {"t":"poly", "pts":[[x,y],...], "fill":[...], "outline":[...], "width":px}
  {"t":"ellipse", "box":[x0,y0,x1,y1], "fill":[...], "outline":[...], "width":px}
  {"t":"rect", "box":[...], "fill":[...], "outline":[...], "width":px, "radius":px}
  {"t":"line", "pts":[[x,y],...], "fill":[...], "width":px}
Images are written as RGBA PNG. Supersampled 2x then downsampled for clean edges.
"""
import json, sys
from PIL import Image, ImageDraw, ImageFont

SS = 2


def S(v):
    if isinstance(v, (list, tuple)):
        return [S(x) for x in v]
    return v * SS


def draw_text(dr, it, fonts):
    font = ImageFont.truetype(fonts[it.get('font', 'sans_bold')], int(it['size'] * SS))
    fill = tuple(it.get('fill', [255, 255, 255, 255]))
    x, y = S(it['xy'])
    anchor = it.get('anchor', 'mm')
    sp = it.get('spacing', 0) * SS
    stroke = int(it.get('stroke', 0) * SS)
    sfill = tuple(it.get('stroke_fill', fill))
    text = it['text']
    if sp == 0:
        dr.text((x, y), text, font=font, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sfill)
        return
    # manual letter spacing
    widths = [font.getlength(c) for c in text]
    total = sum(widths) + sp * (len(text) - 1)
    if anchor[0] == 'm':
        cx = x - total / 2
    elif anchor[0] == 'r':
        cx = x - total
    else:
        cx = x
    for c, wdt in zip(text, widths):
        dr.text((cx, y), c, font=font, fill=fill, anchor='l' + anchor[1], stroke_width=stroke, stroke_fill=sfill)
        cx += wdt + sp


def main(path):
    spec = json.load(open(path))
    fonts = spec['fonts']
    for d in spec['decals']:
        W, H = d['w'] * SS, d['h'] * SS
        bg = tuple(d.get('bg', [255, 255, 255, 0]))
        im = Image.new('RGBA', (W, H), bg)
        dr = ImageDraw.Draw(im)
        for it in d['items']:
            t = it['t']
            if t == 'text':
                draw_text(dr, it, fonts)
            elif t == 'poly':
                dr.polygon([tuple(S(p)) for p in it['pts']], fill=tuple(it['fill']) if it.get('fill') else None,
                           outline=tuple(it['outline']) if it.get('outline') else None,
                           width=int(it.get('width', 1) * SS))
            elif t == 'ellipse':
                dr.ellipse(S(it['box']), fill=tuple(it['fill']) if it.get('fill') else None,
                           outline=tuple(it['outline']) if it.get('outline') else None,
                           width=int(it.get('width', 1) * SS))
            elif t == 'rect':
                if it.get('radius'):
                    dr.rounded_rectangle(S(it['box']), radius=it['radius'] * SS,
                                         fill=tuple(it['fill']) if it.get('fill') else None,
                                         outline=tuple(it['outline']) if it.get('outline') else None,
                                         width=int(it.get('width', 1) * SS))
                else:
                    dr.rectangle(S(it['box']), fill=tuple(it['fill']) if it.get('fill') else None,
                                 outline=tuple(it['outline']) if it.get('outline') else None,
                                 width=int(it.get('width', 1) * SS))
            elif t == 'line':
                dr.line([tuple(S(p)) for p in it['pts']], fill=tuple(it['fill']), width=int(it.get('width', 1) * SS),
                        joint='curve')
        im = im.resize((d['w'], d['h']), Image.LANCZOS)
        im.save(d['out'])
    print('decals ok', len(spec['decals']))


if __name__ == '__main__':
    main(sys.argv[1])
