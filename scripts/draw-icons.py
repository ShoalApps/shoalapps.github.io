"""Draws the Cuttle app icons: one cuttlefish, with a different mark on its back for each app.

Needs skia-pathops (pip install skia-pathops), which cuts the single-colour version out of the same
drawing. Run `python3 scripts/draw-icons.py <folder>` to write, for each app:

  <folder>/<app>/ic_launcher_foreground.xml   the adaptive icon's foreground, using @color/icon_*
  <folder>/<app>/ic_launcher_mono.xml         the themed icon, with the details cut out
  <folder>/<app>/ic_stat_cuttle.xml           the same for notifications, filling its 24dp
  <folder>/<app>/icon_colors.xml              the colours
  <folder>/<app>/icon.svg                     the whole icon, as a square

Everything is on Android's 108-unit grid, inside the 66-unit circle that no launcher crops.
"""
import math
import sys
from pathlib import Path

import pathops

# Each app keeps the outline and colours its icon has always had, so people still recognise it.
APPS = {
    "cuttle-apps": ("Cuttle Apps", "scallop", "#9FF2E2", "#006B5E", "#FFFFFF"),
    "cuttletube": ("CuttleTube", "screen", "#FFE1DF", "#DD4649", "#FFFFFF"),
    "cuttlefeed": ("CuttleFeed", "scallop", "#DFE8FF", "#007AED", "#FFFFFF"),
    "cuttlenotes": ("CuttleNotes", "flower", "#000000", "#FFFFFF", "#000000"),
}


def n(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def smooth(points):
    """A closed curve through the points."""
    path = pathops.Path()
    pen = path.getPen()
    pen.moveTo(points[0])
    count = len(points)
    for i in range(count):
        a, b, c, d = (points[(i + k) % count] for k in (-1, 0, 1, 2))
        pen.curveTo((b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6),
                    (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6), c)
    pen.closePath()
    return path


def shape(start, *segments):
    """A closed path: each segment is a line (1 point), a quadratic (2) or a cubic (3)."""
    path = pathops.Path()
    pen = path.getPen()
    pen.moveTo(start)
    for segment in segments:
        (pen.lineTo if len(segment) == 1 else pen.qCurveTo if len(segment) == 2 else pen.curveTo)(*segment)
    pen.closePath()
    return path


def oval(x, y, rx, ry):
    k = 0.5523
    return shape((x, y - ry), ((x + rx * k, y - ry), (x + rx, y - ry * k), (x + rx, y)),
                 ((x + rx, y + ry * k), (x + rx * k, y + ry), (x, y + ry)),
                 ((x - rx * k, y + ry), (x - rx, y + ry * k), (x - rx, y)),
                 ((x - rx, y - ry * k), (x - rx * k, y - ry), (x, y - ry)))


def box(x, y, w, h, r):
    return shape((x + r, y), ((x + w - r, y),), ((x + w, y), (x + w, y + r)), ((x + w, y + h - r),),
                 ((x + w, y + h), (x + w - r, y + h)), ((x + r, y + h),), ((x, y + h), (x, y + h - r)),
                 ((x, y + r),), ((x, y), (x + r, y)))


def arm(curve, width, end):
    """A tapering arm with a round tip, along one cubic curve."""
    a, b, c, d = curve
    left, right = [], []
    steps = 6
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x, y = (u ** 3 * a[k] + 3 * u * u * t * b[k] + 3 * u * t * t * c[k] + t ** 3 * d[k] for k in (0, 1))
        dx, dy = (u * u * (b[k] - a[k]) + 2 * u * t * (c[k] - b[k]) + t * t * (d[k] - c[k]) for k in (0, 1))
        long = math.hypot(dx, dy)
        r = (width + (end - width) * t) / 2
        left.append((x - dy / long * r, y + dx / long * r))
        right.append((x + dy / long * r, y - dx / long * r))
    tip = (x + dx / long * r, y + dy / long * r)
    return smooth(left + [tip] + right[::-1])


def union(*paths):
    # One at a time: mirrored pieces run the other way round, and would cancel out where they overlap.
    whole = pathops.Path()
    for path in paths:
        whole = pathops.op(whole, path, pathops.PathOp.UNION)
    return whole


def less(path, *cuts):
    for cut in cuts:
        path = pathops.op(path, cut, pathops.PathOp.DIFFERENCE)
    return path


def scaled(path, by):
    out = pathops.Path()
    path.draw(TransformPen(out.getPen(), by))
    return out


class TransformPen:
    """Passes a drawing on, scaled about the middle of the icon."""

    def __init__(self, pen, by):
        self.pen, self.by = pen, by

    def __getattr__(self, name):
        return lambda *points: getattr(self.pen, name)(*(tuple(54 + (v - 54) * self.by for v in p) for p in points))


def data(path):
    out = []
    for verb, points in path.segments:
        flat = " ".join(f"{n(x)},{n(y)}" for x, y in points)
        if verb == "qCurveTo" and len(points) > 2:  # several quadratics that share implied corners
            for i, (x, y) in enumerate(points[:-1]):
                nx, ny = points[i + 1]
                ex, ey = (nx, ny) if i == len(points) - 2 else ((x + nx) / 2, (y + ny) / 2)
                out.append(f"Q{n(x)},{n(y)} {n(ex)},{n(ey)}")
        else:
            out.append({"moveTo": "M", "lineTo": "L", "qCurveTo": "Q", "curveTo": "C"}.get(verb, "Z") + flat)
    return "".join(out)


def outline(kind):
    if kind == "screen":
        return box(23, 32, 62, 44, 14)
    lobes, base, depth = (12, 25.6, 1.6) if kind == "scallop" else (8, 27, 2.4)
    steps = lobes * 6
    return smooth([(54 + math.sin(a) * r, 54 - math.cos(a) * r) for a, r in
                   ((i / steps * math.tau, base + depth * math.cos(i / steps * math.tau * lobes)) for i in range(steps))])


def cuttlefish():
    """Fin, mantle and head-with-arms, as separate pieces with a gap between them."""
    mantle = shape((54, 33.6), ((60.4, 33.6), (64.4, 39.6), (64.4, 46)), ((64.4, 51.2), (61, 55), (54, 55)),
                   ((47, 55), (43.6, 51.2), (43.6, 46)), ((43.6, 39.6), (47.6, 33.6), (54, 33.6)))
    room = shape((54, 31.6), ((61.6, 31.6), (66.2, 38.8), (66.2, 46)), ((66.2, 52.6), (62, 56.8), (54, 56.8)),
                 ((46, 56.8), (41.8, 52.6), (41.8, 46)), ((41.8, 38.8), (46.4, 31.6), (54, 31.6)))
    # The fin frills down both sides and leaves the tip of the mantle clear.
    frill = []
    for side in (1, -1):
        edge = [(61, 35.4), (66.6, 37.2), (68, 41.2), (71, 44.4), (69.8, 48.6), (70.4, 53), (66, 54.8), (60, 51), (58, 42)]
        frill.append(smooth([(54 + side * (x - 54), y) for x, y in edge]))
    fin = less(union(*frill), room)
    head = shape((54, 55.6), ((60.6, 55.6), (63.6, 58), (63.6, 61.2)), ((63.6, 65), (60, 66.8), (54, 66.8)),
                 ((48, 66.8), (44.4, 65), (44.4, 61.2)), ((44.4, 58), (47.4, 55.6), (54, 55.6)))
    gap = shape((54, 54), ((62, 54), (65.4, 57), (65.4, 61.2)), ((65.4, 65),), ((42.6, 65),), ((42.6, 61.2),),
                ((42.6, 57), (46, 54), (54, 54)))
    arms = []
    for side in (1, -1):
        for curve, width, end in (([(60.4, 61.5), (62.5, 67.5), (69.5, 70), (70.6, 64.6)], 4.6, 2.6),
                                  ([(56.6, 63), (56.8, 69), (60, 73.6), (64.2, 72.4)], 4.6, 2.6)):
            arms.append(arm([(54 + side * (x - 54), y) for x, y in curve], width, end))
    return fin, mantle, gap, union(head, *arms)


def eyes():
    """Two eyes, each with a glint."""
    return union(*(less(oval(x, 61, 2.3, 2.6), oval(x + .8, 60, .75, .75)) for x in (49.3, 58.7)))


def mark(app):
    if app == "cuttletube":
        return shape((50.4, 40.8), ((50.4, 39.2), (51.8, 40)), ((59.6, 44.5),), ((61, 45.3), (59.6, 46.1)), ((51.8, 50.6),),
                     ((50.4, 51.4), (50.4, 49.8)))
    if app == "cuttlefeed":
        return union(box(47.6, 40.2, 12.8, 8.6, 3), shape((50.2, 47), ((55, 47),), ((50.8, 52),), ((50.2, 52.2), (50.2, 51.4))))
    if app == "cuttlenotes":
        nib = shape((51.4, 38.6), ((56.6, 38.6),), ((57.3, 41.6), (59, 44.4)), ((57.4, 48.6), (54, 52.6)),
                    ((50.6, 48.6), (49, 44.4)), ((50.7, 41.6), (51.4, 38.6)))
        return less(nib, oval(54, 44, 1.3, 1.3), box(53.55, 44.4, .9, 9, .3))
    return union(*(box(x, y, 5, 5, 1.6) for x in (48.2, 54.8) for y in (39.6, 46.2)))


def vector(paths, note):
    lines = "\n".join(f'    <path android:fillColor="{colour}" android:fillType="evenOdd" android:pathData="{d}"/>' for colour, d in paths)
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!-- {note} Drawn by scripts/draw-icons.py in the website's repo. -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
{lines}
</vector>
'''


def main():
    out = Path(sys.argv[1])
    fin, mantle, gap, head = cuttlefish()
    look = eyes()
    for app, (name, kind, back, colour, glyph) in APPS.items():
        body = union(less(fin, gap), less(mantle, gap, mark(app)), less(head, look))
        if kind == "screen":  # a little smaller, to sit inside the wide card
            body = scaled(body, .9)
        folder = out / app
        folder.mkdir(parents=True, exist_ok=True)
        fish, card = data(body), data(outline(kind))
        (folder / "ic_launcher_foreground.xml").write_text(
            vector([("@color/icon_shape", card), ("@color/icon_glyph", fish)], f"{name}."))
        (folder / "ic_launcher_mono.xml").write_text(vector([("#FFFFFFFF", fish)], f"{name}, in one colour for themed icons."))
        (folder / "ic_stat_cuttle.xml").write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<!-- {name}, for notifications. Drawn by scripts/draw-icons.py in the website's repo. -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp" android:viewportWidth="44" android:viewportHeight="44">
    <group android:translateX="-32" android:translateY="-31">
        <path android:fillColor="#FFFFFFFF" android:fillType="evenOdd" android:pathData="{fish}"/>
    </group>
</vector>
''')
        (folder / "icon_colors.xml").write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <!-- The icon's colours. The README header script reads this file too. -->
    <color name="icon_bg">#FF{back[1:]}</color>
    <color name="icon_shape">#FF{colour[1:]}</color>
    <color name="icon_glyph">#FF{glyph[1:]}</color>
</resources>
''')
        (folder / "icon.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="18 18 72 72" width="1024" height="1024"><title>{name}</title>'
            f'<path fill="{back}" d="M18 18H90V90H18Z"/><path fill="{colour}" d="{card}"/>'
            f'<path fill="{glyph}" fill-rule="evenodd" d="{fish}"/></svg>\n')


main()
