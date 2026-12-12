#!/usr/bin/env python3
"""Slice Dead Stop sheets (fox brake poses + props) and emit deadstop-assets.js.
Standalone (does not import slice_assets.py, whose top level re-slices old sheets)."""
import base64, json, os
from PIL import Image

SRC = os.path.expanduser("~/workspace/cloud9-event-mini-game/assets-src")
OUT = os.path.expanduser("~/workspace/cloud9-event-mini-game/assets")

def key_green(img):
    img = img.convert("RGBA")
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if g > 90 and g > r * 1.35 and g > b * 1.35:
                d = min(1.0, (g - max(r, b)) / 120.0)
                px[x, y] = (r, g, b, int(255 * (1 - d)) if d < 0.85 else 0)
            elif g > r and g > b:
                px[x, y] = (r, max(r, b), b, a)
    return img

def slices(img, n_expected):
    w, h = img.size
    alpha = img.split()[3]
    px = alpha.load()
    col_has = [any(px[x, y] > 20 for y in range(0, h, 3)) for x in range(w)]
    groups, cur = [], None
    for x, has in enumerate(col_has):
        if has and cur is None: cur = [x, x]
        elif has: cur[1] = x
        elif cur is not None:
            if cur[1] - cur[0] > 12: groups.append(tuple(cur))
            cur = None
    if cur: groups.append(tuple(cur))
    merged = []
    for g in groups:
        if merged and g[0] - merged[-1][1] < 14: merged[-1] = (merged[-1][0], g[1])
        else: merged.append(g)
    print(f"  slices found: {len(merged)} (expected {n_expected}) -> {merged}")
    out = []
    for (x0, x1) in merged:
        crop = img.crop((max(0, x0 - 4), 0, min(w, x1 + 5), h))
        bbox = crop.getbbox()
        if bbox: crop = crop.crop(bbox)
        out.append(crop)
    return out

def save(img, name, max_h=260):
    if img.height > max_h:
        img = img.resize((int(img.width * max_h / img.height), max_h), Image.LANCZOS)
    img.save(os.path.join(OUT, name), optimize=True)
    print(f"  saved {name} {img.size}")

def find(prefix):
    for f in sorted(os.listdir(SRC)):
        if f.startswith(prefix): return os.path.join(SRC, f)
    raise FileNotFoundError(prefix)

def slices_upper(img, frac=0.5):
    """Split by column gaps using only the top `frac` rows (spark streaks below don't bridge)."""
    w, h = img.size
    px = img.split()[3].load()
    ymax = int(h * frac)
    col_has = [any(px[x, y] > 20 for y in range(0, ymax, 3)) for x in range(w)]
    groups, cur = [], None
    for x, has in enumerate(col_has):
        if has and cur is None: cur = [x, x]
        elif has: cur[1] = x
        elif cur is not None:
            if cur[1] - cur[0] > 12: groups.append(tuple(cur))
            cur = None
    if cur: groups.append(tuple(cur))
    merged = []
    for g in groups:
        if merged and g[0] - merged[-1][1] < 110: merged[-1] = (merged[-1][0], g[1])
        else: merged.append(g)
    groups = [g for g in merged if g[1] - g[0] > 200]
    print(f"  upper slices: {len(groups)} -> {groups}")
    out = []
    for (x0, x1) in groups:
        crop = img.crop((max(0, x0 - 44), 0, min(w, x1 + 7), h))
        bbox = crop.getbbox()
        if bbox: crop = crop.crop(bbox)
        out.append(crop)
    return out

print("fox brake sheet")
brake = slices_upper(key_green(Image.open(find("media-generation-fox-brake-sheet"))))
for fr, n in zip(brake[:3], ["fox-brake.png", "fox-slide.png", "fox-hero.png"]):
    if n == "fox-slide.png":
        # upper-row split already ends the slice at the nose; erase any streak pixels
        # right of the nose in the mouth band (y 45%-68%) so sparks read at paws only
        px = fr.load()
        w, h = fr.size
        nose_x = int(w * 0.94)
        for y in range(int(h * 0.45), int(h * 0.68)):
            for x in range(nose_x, w):
                r, g, b, a = px[x, y]
                px[x, y] = (r, g, b, 0)
        bbox = fr.getbbox()
        if bbox: fr = fr.crop(bbox)
    save(fr, n)

print("deadstop props sheet")
props = slices(key_green(Image.open(find("media-generation-deadstop-props-sheet"))), 5)
for fr, n in zip(props[:5], ["crystal.png", "crystal-cracked.png", "ring.png", "flash-orb.png", "minimap-frame.png"]):
    save(fr, n, max_h=300)

want = ["bg", "fox-run-0", "fox-run-1", "fox-run-2", "fox-run-3", "fox-idle",
        "fox-brake", "fox-slide", "fox-hero", "drone", "crystal", "crystal-cracked",
        "ring", "flash-orb", "minimap-frame", "cloud", "lamp"]
assets = {}
for name in want:
    for ext, mime in ((".png", "image/png"), (".jpg", "image/jpeg")):
        p = os.path.join(OUT, name + ext)
        if os.path.exists(p):
            assets[name] = f"data:{mime};base64," + base64.b64encode(open(p, "rb").read()).decode()
            break
    else:
        print("MISSING", name)
js = "const DS_ASSETS = " + json.dumps(assets) + ";\n"
open(os.path.expanduser("~/workspace/cloud9-event-mini-game/deadstop-assets.js"), "w").write(js)
print(f"deadstop-assets.js written, {len(js)//1024} KB, {len(assets)} assets")
