"""Stage 5: palette from the PFP. dominant = most common saturated colour; accent = most vivid colour
with a clearly different hue (fallback: complementary). Contrast-checked (WCAG) against the dark bg."""
import json, sys, colorsys
import numpy as np
from PIL import Image
from .common import hdir, save

def lum(rgb):
    c = [x / 255 for x in rgb]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)
def hx(rgb): return '#%02X%02X%02X' % tuple(int(round(x)) for x in rgb)
def hsv2rgb(h, s, v): return [x * 255 for x in colorsys.hsv_to_rgb(h, s, v)]

def run(handle):
    im = Image.open(hdir(handle, 'media', 'pfp.jpg')).convert('RGB').resize((96, 96))
    px = np.asarray(im).reshape(-1, 3).astype(int)
    q = (px // 24) * 24 + 12
    keys, counts = np.unique(q, axis=0, return_counts=True)
    cols = []
    for k, c in zip(keys, counts):
        h, s, v = colorsys.rgb_to_hsv(*(k / 255)); cols.append((int(c), h, s, v, k))
    vivid = [c for c in cols if c[2] > 0.35 and c[3] > 0.35]
    if vivid:
        dom = max(vivid, key=lambda c: c[0])
    else:  # greyscale PFP -> default CT purple
        dom = (0, 0.72, 0.65, 0.9, np.array(hsv2rgb(0.72, 0.65, 0.9)))
    dh = dom[1]
    def hdist(a, b): d = abs(a - b) % 1; return min(d, 1 - d)
    others = [c for c in vivid if hdist(c[1], dh) > 0.12 and c[0] >= 3]
    if others:
        acc = max(others, key=lambda c: c[2] * c[3] * np.log1p(c[0]) * (1 + hdist(c[1], dh)))
        ah, as_, av = acc[1], max(acc[2], 0.8), max(acc[3], 0.95)
    else:
        ah, as_, av = (dh + 0.5) % 1, 0.8, 1.0
    # primary: dominant hue, pushed vivid
    prim = hsv2rgb(dh, min(max(dom[2], 0.55), 0.85), max(dom[3], 0.85))
    accent = hsv2rgb(ah, as_, av)
    soft = hsv2rgb(dh, 0.30, 1.0)
    bg = hsv2rgb(dh, 0.55, 0.11); bg2 = hsv2rgb(dh, 0.6, 0.20)
    white = [255, 255, 255]; ink = [14, 12, 22]
    checks = {}
    for name, c in (('primary', prim), ('accent', accent), ('soft', soft), ('white', white)):
        r = contrast(c, bg)
        # lift brightness until >= 4.5 vs bg
        h, s, v = colorsys.rgb_to_hsv(*(np.array(c) / 255)); it = 0
        while r < 4.5 and it < 20:
            s *= 0.92; v = min(1, v + 0.04); c[:] = hsv2rgb(h, s, v); r = contrast(c, bg); it += 1
        checks[name + '_on_bg'] = round(r, 2)
    # text colour that sits ON primary / accent fills
    on_prim = white if contrast(white, prim) >= contrast(ink, prim) else ink
    on_acc = white if contrast(white, accent) >= contrast(ink, accent) else ink
    checks['on_primary'] = round(contrast(on_prim, prim), 2); checks['on_accent'] = round(contrast(on_acc, accent), 2)
    pal = dict(primary=hx(prim), accent=hx(accent), soft=hx(soft), bg=hx(bg), bg2=hx(bg2), ink=hx(ink),
               on_primary=hx(on_prim), on_accent=hx(on_acc), dominant_source=hx(dom[4]), contrast=checks)
    save(handle, 'palette.json', pal); print(json.dumps(pal))
    return pal
if __name__ == '__main__':
    run(sys.argv[1])
