"""Convert Lucky (black/tan dog) art into pokefirered sprites — back sprite stage.

Currently processes: back-mockup.png -> out/back.png + normal.pal + shiny.pal.
When front/icon art arrives, extend like demon-art/convert.py (palette is
rebuilt across front+back at that point).
"""
import os
from collections import deque
from PIL import Image

ART = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ART, "out")
os.makedirs(OUT, exist_ok=True)

BG = (255, 0, 255)


def key_scene_bg(img, box):
    im = img.convert("RGB").crop(box)
    w, h = im.size
    px = im.load()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            greenish = g > r + 12 and g > b + 12
            pale_cool = r > 185 and g > 195 and b > 175 and (b >= r - 12) and (max(r, g, b) - min(r, g, b) < 30)
            tan_edge = r > 195 and g > 175 and b < 165 and (r - b) > 70 and g > (r - 35)
            shadowed_grass = g > r + 8 and g > 100 and b < g - 20 and r < 150
            if not (greenish or pale_cool or tan_edge or shadowed_grass):
                opx[x, y] = (r, g, b, 255)
    return keep_largest_component(morph_close(out))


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


def trim(rgba):
    return rgba.crop(rgba.getbbox())


def fit_sprite(rgba, max_w, max_h):
    w, h = rgba.size
    s = min(max_w / w, max_h / h)
    return rgba.resize((max(1, round(w * s)), max(1, round(h * s))), Image.NEAREST)


def compose(rgba, canvas=64, bottom=0):
    c = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    c.paste(rgba, ((canvas - rgba.width) // 2, canvas - rgba.height - bottom), rgba)
    return c


def build_palette(rgba_list, ncolors=15):
    allpix = []
    for im in rgba_list:
        allpix += [p[:3] for p in im.getdata() if p[3] > 0]
    # reserve a slot for the pink tongue
    pinks = [c for c in allpix if c[0] > 195 and c[0] > c[1] + 55 and c[2] > c[1] + 10]
    forced = []
    if pinks:
        n = len(pinks)
        forced.append(tuple(sum(ch) // n for ch in zip(*pinks)))
        print("forced tongue pink:", forced)
    ncolors -= len(forced)
    allpix = [c for c in allpix if c not in set(pinks)]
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
    mx = max(r, g, b)
    if mx < 100:                          # black coat -> smoky blue-gray
        return (int(r * 0.9) + 15, int(g * 0.9) + 18, min(255, int(b * 1.2) + 35))
    if r > 120 and r > b + 40:            # tan/orange -> silvery cream
        avg = (r + g + b) // 3
        return (min(255, avg + 55), min(255, avg + 50), min(255, avg + 40))
    return (r, g, b)


def preview(img, path, scale=4):
    img.convert("RGB").resize((img.width * scale, img.height * scale), Image.NEAREST).save(path)


REPO = "C:/Users/nlabr/pokemon-gba/pokefirered"

back_raw = Image.open(os.path.join(ART, "back-mockup.png"))
bw, bh = back_raw.size
box = (int(bw * 0.30), int(bh * 0.15), int(bw * 0.72), int(bh * 0.78))
back_cut = trim(key_scene_bg(back_raw, box))
print("back subject px:", back_cut.size)
back_fit = compose(fit_sprite(back_cut, 62, 58), bottom=0)

front_raw = Image.open(os.path.join(ART, "front-mockup.png"))
fw, fh = front_raw.size
fbox = (int(fw * 0.42), int(fh * 0.13), int(fw * 0.79), int(fh * 0.67))
front_cut = trim(key_scene_bg(front_raw, fbox))
print("front subject px:", front_cut.size)
front_fit = compose(fit_sprite(front_cut, 60, 62), bottom=1)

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
    w = max(xs) - min(xs) + 1
    h = max(ys) - min(ys) + 1
    print(f"{tag} used w{w} h{h} -> MON_COORDS_SIZE({min(64,(w+7)//8*8)},{min(64,(h+7)//8*8)}), y_offset {max(0, 64 - (h+7)//8*8)}")
report(front_idx, "FRONT")
report(back_idx, "BACK")

# ---------- full-body icon on a shared system palette ----------
def icon_pal_from_png(path):
    im = Image.open(path)
    pal = im.getpalette()[:48]
    return [tuple(pal[i:i+3]) for i in range(0, 48, 3)]

pals = {
    0: icon_pal_from_png(f"{REPO}/graphics/pokemon/growlithe/icon.png"),
    1: icon_pal_from_png(f"{REPO}/graphics/pokemon/charmander/icon.png"),
    2: icon_pal_from_png(f"{REPO}/graphics/pokemon/rattata/icon.png"),
}
def remap_error(rgba, cols):
    e = n = 0
    for p in rgba.getdata():
        if p[3] > 0:
            i = nearest(p[:3], cols[1:]) + 1
            e += sum((a-b)**2 for a, b in zip(p[:3], cols[i]))
            n += 1
    return e / max(1, n)

icon_fit = fit_sprite(front_cut, 30, 28)
ipal_idx = 2  # palette 2 has real browns for a tan dog; restrict to dog colors below
ipal = pals[ipal_idx]
allowed = [1, 2, 3, 6, 7, 14, 15]  # grays, white, brown, tan, dark grays
print("chosen icon palette:", ipal_idx, [ipal[i] for i in allowed])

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

# ---------- footprint ----------
from PIL import ImageDraw
fp_ref = Image.open(f"{REPO}/graphics/pokemon/bulbasaur/footprint.png")
bg_val = fp_ref.load()[0, 0]
ink_val = 0 if bg_val else 255
fp = Image.new(fp_ref.mode, (16, 16), bg_val)
if fp_ref.mode == "P":
    fp.putpalette(fp_ref.getpalette())
d = ImageDraw.Draw(fp)
d.ellipse((5, 8, 10, 13), fill=ink_val)
for tx, ty in ((3, 3), (7, 2), (11, 3)):
    d.ellipse((tx, ty, tx + 2, ty + 4), fill=ink_val)
d.ellipse((1, 7, 3, 10), fill=ink_val)
fp.save(os.path.join(OUT, "footprint.png"), bits=1)
print("DONE ->", OUT)
