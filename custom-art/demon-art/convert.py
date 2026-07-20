"""Convert Demon husky AI art into pokefirered sprite files.

Outputs into ./out:
  front.png back.png (64x64 indexed, shared 16-color palette, index 0 = bg)
  icon.png (32x64, remapped to one of the 3 shared icon palettes)
  footprint.png (16x16 paw print)
  normal.pal shiny.pal (JASC-PAL)
  preview-*.png (x4 upscales for human inspection)
Prints diagnostics + recommended coordinate values.
"""
import os, sys
from collections import deque
from PIL import Image, ImageDraw

ART = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ART, "out")
os.makedirs(OUT, exist_ok=True)
REPO = "C:/Users/nlabr/pokemon-gba/pokefirered"

BG = (255, 0, 255)  # palette index 0 / transparent


def flood_bg(img, tol=30):
    """Remove near-uniform background by BFS from the four corners. Returns RGBA."""
    im = img.convert("RGB")
    w, h = im.size
    px = im.load()
    mask = [[False] * w for _ in range(h)]  # True = background
    seeds = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    q = deque()
    for sx, sy in seeds:
        ref = px[sx, sy]
        q.append((sx, sy, ref))
        mask[sy][sx] = True
    while q:
        x, y, ref = q.popleft()
        for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if 0 <= nx < w and 0 <= ny < h and not mask[ny][nx]:
                c = px[nx, ny]
                if (sum((a-b)**2 for a, b in zip(c, ref))) ** 0.5 <= tol:
                    mask[ny][nx] = True
                    q.append((nx, ny, c))
    out = im.convert("RGBA")
    opx = out.load()
    for y in range(h):
        for x in range(w):
            if mask[y][x]:
                opx[x, y] = (0, 0, 0, 0)
    return out


def key_scene_bg(img, box):
    """Extract dog from a battle-scene mockup: crop, then classify background colors."""
    im = img.convert("RGB").crop(box)
    w, h = im.size
    px = im.load()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            greenish = g > r + 12 and g > b + 12
            pale_cool = r > 185 and g > 195 and b > 175 and (b >= r - 12) and (max(r,g,b)-min(r,g,b) < 30)
            tan_edge = r > 195 and g > 175 and b < 165 and (r - b) > 70 and g > (r - 35)
            shadowed_grass = g > r + 8 and g > 100 and b < g - 20 and r < 150
            if not (greenish or pale_cool or tan_edge or shadowed_grass):
                opx[x, y] = (r, g, b, 255)
    return keep_largest_component(morph_close(out))


def morph_close(rgba):
    """Dilate then erode the alpha by 1px to heal thin anti-aliasing gaps (ear tips)."""
    w, h = rgba.size
    px = rgba.load()
    alpha = [[px[x, y][3] > 0 for x in range(w)] for y in range(h)]
    def neigh(x, y):
        return [(nx, ny) for nx in (x-1, x, x+1) for ny in (y-1, y, y+1)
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
            elif not ero[y][x] and px[x, y][3] > 0:
                pass  # keep original alpha; erosion only fills, never cuts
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


def trim(rgba):
    return rgba.crop(rgba.getbbox())


def fit_sprite(rgba, max_w, max_h):
    """NEAREST-downscale keeping aspect so it fits max_w x max_h."""
    w, h = rgba.size
    s = min(max_w / w, max_h / h)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    return rgba.resize((nw, nh), Image.NEAREST)


def compose(rgba, canvas=64, bottom=1):
    c = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    x = (canvas - rgba.width) // 2
    y = canvas - rgba.height - bottom
    c.paste(rgba, (x, y), rgba)
    return c


def build_palette(rgba_list, ncolors=15):
    """Median-cut palette with reserved slots for signature accents (blue eyes, red mark)."""
    allpix = []
    for im in rgba_list:
        allpix += [p[:3] for p in im.getdata() if p[3] > 0]
    blues = [c for c in allpix if c[2] > c[0] + 25 and c[2] > 110]
    reds = [c for c in allpix if c[0] > 130 and c[0] > c[1] + 50 and c[0] > c[2] + 50]
    forced = []
    for group in (blues, reds):
        if group:
            n = len(group)
            forced.append(tuple(sum(ch) // n for ch in zip(*group)))
    base_n = ncolors - len(forced)
    rest = [c for c in allpix if c not in set(blues) | set(reds)]
    strip = Image.new("RGB", (len(rest), 1))
    strip.putdata(rest)
    q = strip.quantize(colors=base_n, method=Image.MEDIANCUT)
    pal = q.getpalette()[: base_n * 3]
    cols = [tuple(pal[i:i+3]) for i in range(0, len(pal), 3)]
    # merge near-duplicates to free slots for shading variety
    merged = []
    for c in cols:
        if all(sum((a-b)**2 for a, b in zip(c, m)) ** 0.5 > 10 for m in merged):
            merged.append(c)
    print("forced accent colors:", forced)
    return merged + forced


def nearest(c, cols):
    return min(range(len(cols)), key=lambda i: sum((a-b)**2 for a, b in zip(c, cols[i])))


def to_indexed(rgba, palette16):
    """Map RGBA to indexed image with exact palette order (index 0 = transparent bg)."""
    im = Image.new("P", rgba.size, 0)
    flat = []
    for c in palette16:
        flat += list(c)
    flat += [0, 0, 0] * (256 - len(palette16))
    im.putpalette(flat)
    px = rgba.load()
    ipx = im.load()
    for y in range(rgba.height):
        for x in range(rgba.width):
            p = px[x, y]
            ipx[x, y] = 0 if p[3] == 0 else nearest(p[:3], palette16[1:]) + 1
    return im


def save_png4(img, path):
    img.save(path, bits=4)


def jasc(path, cols):
    with open(path, "w", newline="\r\n") as f:
        f.write("JASC-PAL\n0100\n16\n")
        for c in cols:
            f.write(f"{c[0]} {c[1]} {c[2]}\n")
        # pad if short
        for _ in range(16 - len(cols)):
            f.write("0 0 0\n")


def shiny_transform(c):
    r, g, b = c
    if b > r + 30 and b > 100:          # blue eyes -> red
        return (min(255, b + 20), g // 2, r // 2)
    mx = max(r, g, b)
    if mx < 100:                         # dark fur -> deep chocolate brown
        return (min(255, int(r * 1.5) + 25), int(g * 1.05) + 8, int(b * 0.8))
    if r > 150 and r >= g >= b:          # cream -> gold
        return (min(255, r + 12), max(0, g - 18), max(0, b - 70))
    return (r, g, b)


def preview(img, path, scale=4):
    img.convert("RGB").resize((img.width * scale, img.height * scale), Image.NEAREST).save(path)


# ---------- FRONT (from the light-background battle mockup) ----------
front_raw = Image.open(os.path.join(ART, "front-mockup.png"))
fw_, fh_ = front_raw.size
fbox = (int(fw_ * 0.44), int(fh_ * 0.07), int(fw_ * 0.81), int(fh_ * 0.69))
front_cut = trim(key_scene_bg(front_raw, fbox))
print("front subject px:", front_cut.size)
front_fit = compose(fit_sprite(front_cut, 60, 62), bottom=1)

# ---------- BACK ----------
back_raw = Image.open(os.path.join(ART, "back-mockup.png"))
bw, bh = back_raw.size
# dog occupies the upper-middle of the scene; crop generously (relative coords)
box = (int(bw * 0.30), int(bh * 0.10), int(bw * 0.72), int(bh * 0.76))
back_cut = trim(key_scene_bg(back_raw, box))
print("back subject px:", back_cut.size)
back_fit = compose(fit_sprite(back_cut, 62, 58), bottom=0)

# ---------- shared palette ----------
pal15 = build_palette([front_fit, back_fit], 15)
pal16 = [BG] + pal15
print("palette (%d+bg):" % len(pal15), pal16)

front_idx = to_indexed(front_fit, pal16)
back_idx = to_indexed(back_fit, pal16)
save_png4(front_idx, os.path.join(OUT, "front.png"))
save_png4(back_idx, os.path.join(OUT, "back.png"))
preview(front_idx, os.path.join(OUT, "preview-front.png"))
preview(back_idx, os.path.join(OUT, "preview-back.png"))

jasc(os.path.join(OUT, "normal.pal"), pal16)
jasc(os.path.join(OUT, "shiny.pal"), [BG] + [shiny_transform(c) for c in pal15])

# used-area diagnostics for coordinate tables
def used_box(idx):
    px = idx.load()
    xs = [x for y in range(64) for x in range(64) if px[x, y] != 0]
    ys = [y for y in range(64) for x in range(64) if px[x, y] != 0]
    return (min(xs), min(ys), max(xs), max(ys))

fb, bb = used_box(front_idx), used_box(back_idx)
def coords(b):
    w = b[2] - b[0] + 1
    h = b[3] - b[1] + 1
    w8 = min(64, (w + 7) // 8 * 8)
    h8 = min(64, (h + 7) // 8 * 8)
    return w8, h8, max(0, 64 - h8 - 0)
fw, fh, fyo = coords(fb)
bw8, bh8, byo = coords(bb)
print(f"FRONT used {fb} -> MON_COORDS_SIZE({fw},{fh}), y_offset {max(0,64-fh-1)}")
print(f"BACK  used {bb} -> MON_COORDS_SIZE({bw8},{bh8}), y_offset {max(0,64-bh8-1)}")

# ---------- ICON ----------
# full-body icon: reuse the front-sprite extraction, shrunk to menu size
icon_cut = front_cut
print("icon subject px:", icon_cut.size)
icon_fit = fit_sprite(icon_cut, 30, 28)

def icon_pal_from_png(path):
    im = Image.open(path)
    pal = im.getpalette()[:48]
    return [tuple(pal[i:i+3]) for i in range(0, 48, 3)]

candidates = {
    0: f"{REPO}/graphics/pokemon/squirtle/icon.png",   # palette 0 user
    1: f"{REPO}/graphics/pokemon/charmander/icon.png", # palette 1 user
    2: f"{REPO}/graphics/pokemon/rattata/icon.png",    # palette 2 user
}
def remap_error(rgba, cols):
    e = n = 0
    for p in rgba.getdata():
        if p[3] > 0:
            i = nearest(p[:3], cols[1:]) + 1
            e += sum((a-b)**2 for a, b in zip(p[:3], cols[i]))
            n += 1
    return e / max(1, n)

pals = {k: icon_pal_from_png(v) for k, v in candidates.items()}
errs = {k: remap_error(icon_fit, v) for k, v in pals.items()}
print("icon palette remap errors:", errs)
ipal_idx = 0  # visual judgment: palette 0's grays/blues beat palette 2's purples for a husky
ipal = pals[ipal_idx]
print("chosen icon palette:", ipal_idx, ipal)

frame = Image.new("P", (32, 32), 0)
flat = []
for c in ipal:
    flat += list(c)
flat += [0, 0, 0] * (256 - 16)
frame.putpalette(flat)
fpx = frame.load()
ox = (32 - icon_fit.width) // 2
oy = (32 - icon_fit.height) // 2
cpx = icon_fit.load()
mono = [1, 2, 3, 12, 14, 15]  # grays, white, pale blue, dark grays: husky colors only
for y in range(icon_fit.height):
    for x in range(icon_fit.width):
        p = cpx[x, y]
        if p[3] > 0:
            r, g, b = p[:3]
            if r > g + 50 and r > b + 50:          # the red forehead mark
                fpx[ox + x, oy + y] = 6
            else:
                cand = [ipal[i] for i in mono]
                fpx[ox + x, oy + y] = mono[nearest((r, g, b), cand)]
icon = Image.new("P", (32, 64), 0)
icon.putpalette(flat)
icon.paste(frame, (0, 0))
frame2 = Image.new("P", (32, 32), 0)
frame2.putpalette(flat)
frame2.paste(frame.crop((0, 0, 32, 31)), (0, 1))
icon.paste(frame2, (0, 32))
save_png4(icon, os.path.join(OUT, "icon.png"))
preview(icon, os.path.join(OUT, "preview-icon.png"))
print("icon done, uses shared palette", ipal_idx)

# ---------- FOOTPRINT ----------
fp_ref = Image.open(f"{REPO}/graphics/pokemon/squirtle/footprint.png")
bg_val = fp_ref.load()[0, 0]          # match vanilla polarity exactly
ink_val = 0 if bg_val else 255
print("footprint polarity: bg=%s ink=%s" % (bg_val, ink_val))
fp = Image.new(fp_ref.mode, (16, 16), bg_val)
if fp_ref.mode == "P":
    fp.putpalette(fp_ref.getpalette())
d = ImageDraw.Draw(fp)
d.ellipse((5, 8, 10, 13), fill=ink_val)                 # main pad
for tx, ty in ((3, 3), (7, 2), (11, 3)):                # three toes
    d.ellipse((tx, ty, tx + 2, ty + 4), fill=ink_val)
d.ellipse((1, 7, 3, 10), fill=ink_val)                  # side toe
fp.save(os.path.join(OUT, "footprint.png"), bits=1)
preview(fp, os.path.join(OUT, "preview-footprint.png"), scale=8)
print("footprint done (mode %s)" % fp_ref.mode)
print("ALL DONE -> %s" % OUT)
