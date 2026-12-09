"""Draw the tile icon as SVG. Letters are outlines of Archivo (OFL) at width 62, weight 800."""
import math, sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
font_path, out, theme, layout = sys.argv[1:5]
font = instantiateVariableFont(TTFont(font_path), {"wdth": 62, "wght": 800})
glyphs, cmap, upm = font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm
cap = font["OS/2"].sCapHeight
def word(text, x, baseline, height, tracking=0):
    scale = height / cap; paths = []; pen_x = x
    for ch in text:
        g = glyphs[cmap[ord(ch)]]; pen = SVGPathPen(glyphs)
        g.draw(TransformPen(pen, (scale, 0, 0, -scale, pen_x, baseline)))
        paths.append(pen.getCommands()); pen_x += g.width * scale + tracking
    return " ".join(paths), pen_x - tracking
T = {"light": dict(bg="#eceff3", ink="#12151c", track="#cfd6df", laser="#d2331f"),
     "dark": dict(bg="#12151c", ink="#eceff3", track="#333c4a", laser="#ff5f49")}[theme]
def ring(cx, cy, r, w, a0, a1, color):
    # an arc band of width w at radius r from angle a0 to a1 (degrees, clockwise from 12 o'clock)
    p = lambda a: (cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a)))
    (x0, y0), (x1, y1) = p(a0), p(a1); large = 1 if (a1 - a0) % 360 > 180 else 0
    return f'<path d="M{x0:.2f} {y0:.2f}A{r:.2f} {r:.2f} 0 {large} 1 {x1:.2f} {y1:.2f}" fill="none" stroke="{color}" stroke-width="{w:.2f}"/>'
parts = [f'<rect width="512" height="512" fill="{T["bg"]}"/>']
weights = [1, 1, 4, 3, 1, 12, 2]
if layout == "corner":
    cx, cy, inner, outer, gap = 512, 0, 64, 292, 7
    unit = (outer - inner - gap * 6) / sum(weights); at = inner
    for i, wt in enumerate(weights):
        w = unit * wt; r = at + w / 2
        if i == 5:
            parts.append(ring(cx, cy, r, w, 180, 270, T["track"]))
            parts.append(ring(cx, cy, r, w, 180, 236, T["laser"]))
        else:
            parts.append(ring(cx, cy, r, w, 180, 270, T["ink"]))
        at += w + gap
    d, end = word("MW2", 0, 0, 164, 5)
    x = (512 - end) / 2
    d, _ = word("MW2", x, 470, 164, 5)
    parts.append(f'<path d="{d}" fill="{T["ink"]}"/>')
else:  # full disc, letters below
    cx, cy, inner, outer, gap = 256, 196, 40, 168, 5
    unit = (outer - inner - gap * 6) / sum(weights); at = inner
    for i, wt in enumerate(weights):
        w = unit * wt; r = at + w / 2
        if i == 5:
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r:.2f}" fill="none" stroke="{T["track"]}" stroke-width="{w:.2f}"/>')
            parts.append(ring(cx, cy, r, w, 0, 150, T["laser"]))
        else:
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r:.2f}" fill="none" stroke="{T["ink"]}" stroke-width="{w:.2f}"/>')
        at += w + gap
    d, end = word("MW2", 0, 0, 104, 4); x = (512 - end) / 2
    d, _ = word("MW2", x, 488, 104, 4)
    parts.append(f'<path d="{d}" fill="{T["ink"]}"/>')
open(out, "w").write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">' + "".join(parts) + "</svg>\n")
