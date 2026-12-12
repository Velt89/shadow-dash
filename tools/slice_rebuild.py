#!/usr/bin/env python3
"""Slice rebuild sheets (arena plate, blue-eye drone, rings/HUD) + emit deadstop-assets.js.
Soft green key: alpha from green dominance so the translucent searchlight cone survives."""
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
            d = g - max(r, b)
            if d > 110:
                px[x, y] = (r, g, b, 0)
            elif d > 8:
                na = int(255 * (1 - (d - 8) / 102.0))
                px[x, y] = (r, min(g, max(r, b) + 24), b, na)
            elif g > r and g > b:
                px[x, y] = (r, max(r, b), b, a)
    return img

def col_groups(img, min_w=14, merge_gap=16):
    w, h = img.size
    px = img.split()[3].load()
    col_has = [any(px[x, y] > 24 for y in range(0, h, 3)) for x in range(w)]
    groups, cur = [], None
    for x, has in enumerate(col_has):
        if has and cur is None: cur = [x, x]
        elif has: cur[1] = x
        elif cur is not None:
            if cur[1] - cur[0] > min_w: groups.append(tuple(cur))
            cur = None
    if cur: groups.append(tuple(cur))
    merged = []
    for g in groups:
        if merged and g[0] - merged[-1][1] < merge_gap: merged[-1] = (merged[-1][0], g[1])
        else: merged.append(g)
    return merged

def row_groups(img, min_h=14, merge_gap=16):
    w, h = img.size
    px = img.split()[3].load()
    row_has = [any(px[x, y] > 24 for x in range(0, w, 3)) for y in range(h)]
    groups, cur = [], None
    for y, has in enumerate(row_has):
        if has and cur is None: cur = [y, y]
        elif has: cur[1] = y
        elif cur is not None:
            if cur[1] - cur[0] > min_h: groups.append(tuple(cur))
            cur = None
    if cur: groups.append(tuple(cur))
    merged = []
    for g in groups:
        if merged and g[0] - merged[-1][1] < merge_gap: merged[-1] = (merged[-1][0], g[1])
        else: merged.append(g)
    return merged

def crop_box(img, x0, x1, y0, y1, pad=5):
    w, h = img.size
    c = img.crop((max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad + 1), min(h, y1 + pad + 1)))
    bbox = c.getbbox()
    return c.crop(bbox) if bbox else c

def save(img, name, max_w=None, max_h=None):
    if max_w and img.width > max_w:
        img = img.resize((max_w, int(img.height * max_w / img.width)), Image.LANCZOS)
    if max_h and img.height > max_h:
        img = img.resize((int(img.width * max_h / img.height), max_h), Image.LANCZOS)
    img.save(os.path.join(OUT, name), optimize=True)
    print(f"  saved {name} {img.size}")

def find(prefix):
    for f in sorted(os.listdir(SRC)):
        if f.startswith(prefix): return os.path.join(SRC, f)
    raise FileNotFoundError(prefix)

print("arena plate")
arena = Image.open(find("media-generation-arena-plate")).convert("RGB")
aw, ah = arena.size  # 1920x1280 -> 16:9 center crop y=100..1180
arena = arena.crop((0, 100, aw, 1180)).resize((1280, 720), Image.LANCZOS)
arena.save(os.path.join(OUT, "arena.jpg"), quality=84)
print(f"  saved arena.jpg {arena.size}")

print("drone sheet")
drone = key_green(Image.open(find("media-generation-drone-sheet")))
groups = col_groups(drone)
print("  col groups:", groups)
# 3/4 drone and cone overlap in columns; split manually at x=1290 (drone ends ~1270, cone starts ~1240 at its widest base but narrow at drone heights)
save(crop_box(drone, groups[0][0], groups[0][1], 0, drone.height), "drone-blue.png", max_w=320)
d34 = crop_box(drone, 671, 1290, 0, drone.height)
px = d34.load()
for y in range(int(d34.height * 0.62), d34.height):  # erase cone-tip fragment bottom-left
    for x in range(0, int(d34.width * 0.10)):
        r, g, b, a = px[x, y]
        px[x, y] = (r, g, b, 0)
bbox = d34.getbbox()
if bbox: d34 = d34.crop(bbox)
save(d34, "drone-blue34.png", max_w=320)
save(crop_box(drone, 1230, 1893, 0, drone.height), "cone.png", max_w=300)

print("rings/hud sheet")
sheet = key_green(Image.open(find("media-generation-rings-hud-sheet")))
rows = row_groups(sheet)
print("  row groups:", rows)
row_names = [["ring-gold.png", "ring-red.png", "plate-score.png"],
             ["plate-banner.png", "btn-brake.png", "frame-map.png"]]
maxws = {"ring-gold.png": 380, "ring-red.png": 380, "plate-score.png": 560,
         "plate-banner.png": 680, "btn-brake.png": 320, "frame-map.png": 360}
for (y0, y1), rnames in zip(rows[:2], row_names):
    band = sheet.crop((0, y0, sheet.width, y1 + 1))
    cols = col_groups(band)
    print(f"  row y{y0}-{y1} cols:", cols)
    for (x0, x1), n in zip(cols[:3], rnames):
        save(crop_box(band, x0, x1, 0, band.height), n, max_w=maxws[n])

want = ["arena", "fox-run-0", "fox-run-1", "fox-run-2", "fox-run-3", "fox-idle",
        "fox-brake", "fox-slide", "fox-hero", "drone-blue", "drone-blue34", "cone",
        "crystal", "crystal-cracked", "ring-gold", "ring-red", "flash-orb",
        "plate-score", "plate-banner", "btn-brake", "frame-map"]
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
