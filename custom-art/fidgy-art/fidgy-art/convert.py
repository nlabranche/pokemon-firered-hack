"""Convert Fidgy (Amazon parrot) art into pokefirered sprites.

Sources are clean dark-background renders: front-src.png, back-src.png, icon-src.png.
Front art faces right -> mirrored to face left (enemy convention).
Back art faces left -> mirrored to face right (player convention).
"""
import os
from collections import deque
from PIL import Image, ImageDraw

ART = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ART, "out")
os.makedirs(OUT, exist_ok=True)
REPO = "C:/Users/nlabr/pokemon-gba/pokefirered"
BG = (255, 0, 255)


def flood_bg(img, tol=18):
    """BFS from corners comparing against FIXED corner colors (no reference drift)."""
    im = img.convert("RGB")
    w, h = im.size
    px = im.load()
    refs = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    def is_bg(c):
        return any(sum((a - b) ** 2 for a, b in zip(c, r)) ** 0.5 <= tol for r in refs)
    mask = [[False] * w for _ in range(h)]
    q = deque()
    for sx, sy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        mask[sy][sx] = True
        q.append((sx, sy))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not mask[ny][nx] and is_bg(px[nx, ny]):
                mask[ny][nx] = True
                q.append((nx, ny))
    out = im.convert("RGBA")
    opx = out.load()
    for y in range(h):
        for x in range(w):
            if mask[y][x]:
                opx[x, y] = (0, 0, 0, 0)
    return out


def morph_close(rgba):
    w, h = rgba.size
    px = rgba.load()
    alpha = [[px[x, y][3] > 0 for x in range(w)] for y in range(h)]
    def neigh(x, y):
        return [(nx, ny) for nx in (x - 1, x, x + 1) for ny in (y - 1, y, y + 1)
                if 0 <= nx < w and 0 <= ny < h]
    dil = [[any(alpha[ny][nx] for nx, ny in neigh(x, y)) for x in range(w)] for y in range(h)]
    ero = [[all(dil[ny][nx] for nx, ny in neigh(x, y)) for x in range(w)] for y in range(h)]
    out = rgba.copy()
    opx = out.load()
    for y in range(h):
        for x in range(w):
            if ero[y][x] and px[x, y][3] == 0:
                ns = [px[nx, ny][:3] for nx, ny in neigh(x, y) if px[nx, ny][3] > 0]
                if ns:
                    opx[x, y] = tuple(sum(c) // len(ns) for c in zip(*ns)) + (255,)
    return out


def keep_largest_component(rgba):
    w, h = rgba.size
    px = rgba.load()
    seen = [[False] * w for _ in range(h)]
    best, bestn = None, 0
    for y0 in range(h):
        for x0 in range(w):
            if px[x0, y0][3] > 0 and not seen[y0][x0]:
                comp = []
                q = deque([(x0, y0)])
                seen[y0][x0] = True
                while q:
                    x, y = q.popleft()
                    comp.append((x, y))
                    for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1),(x+1,y+1),(x-1,y-1),(x+1,y-1),(x-1,y+1)):
                        if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and px[nx, ny][3] > 0:
                            seen[ny][nx] = True
                            q.append((nx, ny))
                if len(comp) > bestn:
                    best, bestn = comp, len(comp)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    opx = out.load()
    for x, y in best:
        opx[x, y] = px[x, y]
    return out


def fill_interior_holes(rgba, color=(255, 255, 255, 255)):
    """Fill transparent pixels enclosed by the subject (not reachable from the border)."""
    w, h = rgba.size
    px = rgba.load()
    outside = [[False] * w for _ in range(h)]
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if px[x, y][3] == 0 and not outside[y][x]:
                outside[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if px[x, y][3] == 0 and not outside[y][x]:
                outside[y][x] = True
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if 0 <= nx < w and 0 <= ny < h and not outside[ny][nx] and px[nx, ny][3] == 0:
                outside[ny][nx] = True
                q.append((nx, ny))
    filled = 0
    for y in range(h):
        for x in range(w):
            if px[x, y][3] == 0 and not outside[y][x]:
                px[x, y] = color
                filled += 1
    print("  filled %d interior hole px" % filled)
    return rgba


def cut(path, tol=26):
    img = Image.open(path)
    c = keep_largest_component(morph_close(flood_bg(img, tol)))
    return fill_interior_holes(c.crop(c.getbbox()))


def fit_sprite(rgba, mw, mh):
    w, h = rgba.size
    s = min(mw / w, mh / h)
    return rgba.resize((max(1, round(w * s)), max(1, round(h * s))), Image.NEAREST)


def compose(rgba, canvas=64, bottom=0):
    c = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    c.paste(rgba, ((canvas - rgba.width) // 2, canvas - rgba.height - bottom), rgba)
    return c


def build_palette(rgba_list, ncolors=15):
    allpix = []
    for im in rgba_list:
        allpix += [p[:3] for p in im.getdata() if p[3] > 0]
    # reserved accents: beak/claw gray and branch/eye brown get guaranteed slots
    grays = [c for c in allpix if 70 < max(c) < 200 and max(c) - min(c) < 25]
    browns = [c for c in allpix if c[0] > c[1] > c[2] and c[0] > 95 and (c[0] - c[2]) > 45 and c[1] < c[0] * 0.8]
    whites = [c for c in allpix if min(c) > 225]
    forced = []
    for group, name in ((grays, "beak gray"), (browns, "branch brown"), (whites, "feather white")):
        if group:
            n = len(group)
            col = tuple(sum(ch) // n for ch in zip(*group))
            forced.append(col)
            print("forced accent (%s):" % name, col, "from", n, "px")
    ncolors -= len(forced)
    drop = set(grays) | set(browns) | set(whites)
    allpix = [c for c in allpix if c not in drop]
    strip = Image.new("RGB", (len(allpix), 1))
    strip.putdata(allpix)
    q = strip.quantize(colors=ncolors, method=Image.MEDIANCUT)
    pal = q.getpalette()[: ncolors * 3]
    cols = [tuple(pal[i:i + 3]) for i in range(0, len(pal), 3)]
    merged = []
    for c in cols:
        if all(sum((a - b) ** 2 for a, b in zip(c, m)) ** 0.5 > 10 for m in merged):
            merged.append(c)
    return merged + forced


def nearest(c, cols):
    return min(range(len(cols)), key=lambda i: sum((a - b) ** 2 for a, b in zip(c, cols[i])))


def to_indexed(rgba, palette16):
    im = Image.new("P", rgba.size, 0)
    flat = []
    for c in palette16:
        flat += list(c)
    flat += [0, 0, 0] * (256 - len(palette16))
    im.putpalette(flat)
    px, ipx = rgba.load(), im.load()
    for y in range(rgba.height):
        for x in range(rgba.width):
            p = px[x, y]
            ipx[x, y] = 0 if p[3] == 0 else nearest(p[:3], palette16[1:]) + 1
    return im


def jasc(path, cols):
    with open(path, "w", newline="\r\n") as f:
        f.write("JASC-PAL\n0100\n16\n")
        for c in cols:
            f.write(f"{c[0]} {c[1]} {c[2]}\n")
        for _ in range(16 - len(cols)):
            f.write("0 0 0\n")


def shiny_transform(c):
    r, g, b = c
    if g >= r and g >= b and g > 60:          # green feathers -> blue mutation
        return (int(r * 0.45), int(g * 0.8), min(255, int(g * 1.1) + 45))
    if r > 180 and g > 150 and b < 130:       # yellow crown -> pale cream
        return (min(255, r + 10), min(255, g + 35), min(255, b + 110))
    return (r, g, b)


def preview(img, path, scale=4):
    img.convert("RGB").resize((img.width * scale, img.height * scale), Image.NEAREST).save(path)


front_cut = cut(os.path.join(ART, "front-src.png")).transpose(Image.FLIP_LEFT_RIGHT)
back_cut = cut(os.path.join(ART, "back-src.png")).transpose(Image.FLIP_LEFT_RIGHT)
print("front subject px:", front_cut.size, "| back subject px:", back_cut.size)

front_fit = compose(fit_sprite(front_cut, 60, 62), bottom=1)
back_fit = compose(fit_sprite(back_cut, 62, 58), bottom=0)

pal15 = build_palette([front_fit, back_fit], 15)
pal16 = [BG] + pal15
print("palette (%d+bg):" % len(pal15), pal16)

front_idx = to_indexed(front_fit, pal16)
back_idx = to_indexed(back_fit, pal16)
front_idx.save(os.path.join(OUT, "front.png"), bits=4)
back_idx.save(os.path.join(OUT, "back.png"), bits=4)
preview(front_idx, os.path.join(OUT, "preview-front.png"))
preview(back_idx, os.path.join(OUT, "preview-back.png"))
jasc(os.path.join(OUT, "normal.pal"), pal16)
jasc(os.path.join(OUT, "shiny.pal"), [BG] + [shiny_transform(c) for c in pal15])

def report(idx, tag):
    px = idx.load()
    xs = [x for y in range(64) for x in range(64) if px[x, y] != 0]
    ys = [y for y in range(64) for x in range(64) if px[x, y] != 0]
    w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    print(f"{tag} -> MON_COORDS_SIZE({min(64,(w+7)//8*8)},{min(64,(h+7)//8*8)}), y_offset {max(0, 64 - (h+7)//8*8)}")
report(front_idx, "FRONT")
report(back_idx, "BACK")

# ---------- icon on shared palette 1 (sampled from venusaur = confirmed index 1) ----------
vpal = Image.open(f"{REPO}/graphics/pokemon/venusaur/icon.png").getpalette()[:48]
ipal = [tuple(vpal[i:i + 3]) for i in range(0, 48, 3)]
print("palette 1:", ipal)
# auto-restrict to parrot-appropriate entries: greens, yellows, neutrals
allowed = []
for i, (r, g, b) in enumerate(ipal):
    if i == 0:
        continue
    sat = max(r, g, b) - min(r, g, b)
    greenish = g >= r and g >= b
    yellowish = r > 150 and g > 130 and b < 120
    neutral = sat < 45
    if greenish or yellowish or neutral:
        allowed.append(i)
print("allowed palette-1 entries:", [(i, ipal[i]) for i in allowed])

icon_cut = cut(os.path.join(ART, "icon-src.png"))
icon_fit = fit_sprite(icon_cut, 30, 28)
flat = []
for c in ipal:
    flat += list(c)
flat += [0, 0, 0] * (256 - 16)
frame = Image.new("P", (32, 32), 0)
frame.putpalette(flat)
fpx = frame.load()
ox, oy = (32 - icon_fit.width) // 2, (32 - icon_fit.height) // 2
cpx = icon_fit.load()
cand = [ipal[i] for i in allowed]
for y in range(icon_fit.height):
    for x in range(icon_fit.width):
        p = cpx[x, y]
        if p[3] > 0:
            fpx[ox + x, oy + y] = allowed[nearest(p[:3], cand)]
icon = Image.new("P", (32, 64), 0)
icon.putpalette(flat)
icon.paste(frame, (0, 0))
frame2 = Image.new("P", (32, 32), 0)
frame2.putpalette(flat)
frame2.paste(frame.crop((0, 0, 32, 31)), (0, 1))
icon.paste(frame2, (0, 32))
icon.save(os.path.join(OUT, "icon.png"), bits=4)
preview(icon, os.path.join(OUT, "preview-icon.png"))

# ---------- footprint: parrot X-foot (two toes forward, two back) ----------
fp_ref = Image.open(f"{REPO}/graphics/pokemon/charmander/footprint.png")
bg_val = fp_ref.load()[0, 0]
ink_val = 0 if bg_val else 255
fp = Image.new(fp_ref.mode, (16, 16), bg_val)
if fp_ref.mode == "P":
    fp.putpalette(fp_ref.getpalette())
d = ImageDraw.Draw(fp)
d.line((7, 8, 3, 2), fill=ink_val, width=2)    # front-left toe
d.line((8, 8, 12, 2), fill=ink_val, width=2)   # front-right toe
d.line((7, 8, 4, 13), fill=ink_val, width=2)   # back-left toe
d.line((8, 8, 11, 13), fill=ink_val, width=2)  # back-right toe
d.ellipse((6, 7, 9, 10), fill=ink_val)         # foot pad
fp.save(os.path.join(OUT, "footprint.png"), bits=1)
preview(fp, os.path.join(OUT, "preview-footprint.png"), scale=8)
print("DONE ->", OUT)
