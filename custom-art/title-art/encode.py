"""Rebuild the FireRed title screen: trio of starters + LABRANCHE VERSION text."""
import os, struct
from PIL import Image, ImageDraw, ImageFont

REPO = "C:/Users/nlabr/pokemon-gba/pokefirered"
FR = REPO + "/graphics/title_screen/firered"
HERE = os.path.dirname(os.path.abspath(__file__))
MAPW, MAPH = 32, 20


def load_sprite(mon):
    """Load a starter front sprite as RGBA with index-0 as transparency."""
    im = Image.open(f"{REPO}/graphics/pokemon/{mon}/front.png")
    pal = im.getpalette()
    rgba = Image.new("RGBA", im.size, (0, 0, 0, 0))
    px, rp = im.load(), rgba.load()
    for y in range(im.height):
        for x in range(im.width):
            i = px[x, y]
            if i != 0:
                rp[x, y] = (pal[i*3], pal[i*3+1], pal[i*3+2], 255)
    return rgba.crop(rgba.getbbox())


def scale(im, h):
    w = round(im.width * h / im.height)
    return im.resize((w, h), Image.NEAREST)


def nearest(c, cols):
    return min(range(len(cols)), key=lambda i: sum((a-b)**2 for a, b in zip(c, cols[i])))


# ============ BOX ART: the trio ============
canvas = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
demon = scale(load_sprite("squirtle"), 52)
lucky = scale(load_sprite("bulbasaur"), 52)
fidgy = scale(load_sprite("charmander"), 46)
canvas.paste(fidgy, (48 - fidgy.width // 2 + 14, 0), fidgy)          # perched top right
canvas.paste(demon, (0, 96 - demon.height), demon)                    # bottom left
canvas.paste(lucky, (95 - lucky.width, 96 - lucky.height), lucky)     # bottom right

# quantize trio to 15 colors
pixels = [p[:3] for p in canvas.getdata() if p[3] > 0]
strip = Image.new("RGB", (len(pixels), 1))
strip.putdata(pixels)
q = strip.quantize(colors=15, method=Image.MEDIANCUT)
qp = q.getpalette()[:45]
pal15 = [tuple(qp[i:i+3]) for i in range(0, 45, 3)]
pal16 = [(0, 255, 255)] + pal15  # index 0 = transparent

art = Image.new("P", (96, 96), 0)
flat = []
for c in pal16:
    flat += list(c)
art.putpalette(flat + [0] * (768 - len(flat)))
cp, ap = canvas.load(), art.load()
for y in range(96):
    for x in range(96):
        p = cp[x, y]
        if p[3] > 0:
            ap[x, y] = nearest(p[:3], pal15) + 1

# cut into tiles, dedupe
def tile_at(img, tx, ty):
    px = img.load()
    return tuple(px[tx*8+x, ty*8+y] for y in range(8) for x in range(8))

BLANK = tuple([0]*64)
tiles = [BLANK]
tilemap_ids = {}
for ty in range(12):
    for tx in range(12):
        t = tile_at(art, tx, ty)
        if t not in tiles:
            tiles.append(t)
        tilemap_ids[(tx, ty)] = tiles.index(t)
print("box art unique tiles:", len(tiles), "(budget 144)")
assert len(tiles) <= 144, "over tile budget - shrink sprites"

# tile sheet png (12x12 tiles = 96x96, padded with blanks)
sheet = Image.new("P", (96, 96), 0)
sheet.putpalette(flat + [0] * (768 - len(flat)))
sp = sheet.load()
for i in range(144):
    t = tiles[i] if i < len(tiles) else BLANK
    ox, oy = (i % 12) * 8, (i // 12) * 8
    for y in range(8):
        for x in range(8):
            sp[ox + x, oy + y] = t[y * 8 + x]
sheet.save(FR + "/box_art_mon.png", bits=4)

# tilemap: original art occupied the right side; find its cell rect from original bin
orig = struct.unpack("<640H", open(FR + "/box_art_mon.bin", "rb").read())
art_cells = [i for i, e in enumerate(orig) if (e & 0x3FF) != 0]
xs = [i % MAPW for i in art_cells]
ys = [i // MAPW for i in art_cells]
x0, y0 = min(xs), min(ys)
print("original art region cells: x", min(xs), "-", max(xs), " y", min(ys), "-", max(ys))
# place our 12x12 block anchored at same bottom-right region
bx = x0 + ((max(xs) - x0 + 1) - 12) // 2
by = max(ys) - 11
entries = []
for i in range(640):
    cx, cy = i % MAPW, i // MAPW
    if bx <= cx < bx + 12 and by <= cy < by + 12:
        tid = tilemap_ids[(cx - bx, cy - by)]
    else:
        tid = 0
    entries.append(tid | (13 << 12))
open(FR + "/box_art_mon.bin", "wb").write(struct.pack("<640H", *entries))

# palette file
with open(FR + "/box_art_mon.pal", "w", newline="\r\n") as f:
    f.write("JASC-PAL\n0100\n16\n")
    for c in pal16:
        f.write("%d %d %d\n" % c)

# ============ LOGO: LABRANCHE VERSION ============
# decode current layer
ltiles_img = Image.open(FR + "/game_title_logo.png")
lpal = ltiles_img.getpalette()
lp = ltiles_img.load()
ltiles = []
for ty in range(ltiles_img.height // 8):
    for tx in range(ltiles_img.width // 8):
        ltiles.append([lp[tx*8+x, ty*8+y] for y in range(8) for x in range(8)])
lorig = struct.unpack("<640H", open(FR + "/game_title_logo.bin", "rb").read())
layer = Image.new("P", (256, 160), 0)
layer.putpalette(lpal + [0] * (768 - len(lpal)))
lyp = layer.load()
for i, e in enumerate(lorig):
    tid, hf, vf = e & 0x3FF, (e >> 10) & 1, (e >> 11) & 1
    cx, cy = (i % MAPW) * 8, (i // MAPW) * 8
    t = ltiles[tid] if tid < len(ltiles) else [0]*64
    for y in range(8):
        for x in range(8):
            lyp[cx + x, cy + y] = t[(7-y if vf else y)*8 + (7-x if hf else x)]

# locate the FIRERED VERSION text block: non-zero pixels below y=56, left of x=140
erase_box = None
pxs = [(x, y) for y in range(56, 104) for x in range(0, 150) if lyp[x, y] != 0]
if pxs:
    ex0 = min(x for x, y in pxs); ex1 = max(x for x, y in pxs)
    ey0 = min(y for x, y in pxs); ey1 = max(y for x, y in pxs)
    print("subtitle found at", (ex0, ey0, ex1, ey1))
    for x, y in pxs:
        lyp[x, y] = 0
    erase_box = (ex0, ey0, ex1, ey1)

# draw LABRANCHE VERSION in the same spot, white with black outline
lcols = [tuple(lpal[i:i+3]) for i in range(0, 768, 3)]
white = nearest((255, 255, 255), lcols[1:]) + 1
black = nearest((16, 16, 16), lcols[1:]) + 1
text_img = Image.new("RGBA", (256, 60), (0, 0, 0, 0))
d = ImageDraw.Draw(text_img)
try:
    f1 = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 21)
    f2 = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 14)
except OSError:
    f1 = f2 = ImageFont.load_default()
cx_mid = (erase_box[0] + erase_box[2]) // 2 if erase_box else 85
w1 = d.textlength("LABRANCHE", font=f1)
w2 = d.textlength("VERSION", font=f2)
d.text((cx_mid - w1 / 2, 2), "LABRANCHE", font=f1, fill=(255, 255, 255, 255),
       stroke_width=2, stroke_fill=(10, 10, 10, 255))
d.text((cx_mid - w2 / 2, 28), "VERSION", font=f2, fill=(255, 255, 255, 255),
       stroke_width=2, stroke_fill=(10, 10, 10, 255))
tp = text_img.load()
ty0 = erase_box[1] - 2 if erase_box else 58
for y in range(60):
    for x in range(256):
        p = tp[x, y]
        if p[3] > 128 and 0 <= ty0 + y < 160:
            lyp[x, ty0 + y] = white if p[0] > 128 else black

# re-encode logo layer -> tiles + map (8bpp, no flips)
ntiles = [tuple([0]*64)]
nmap = []
for i in range(640):
    cx, cy = (i % MAPW) * 8, (i // MAPW) * 8
    t = tuple(lyp[cx + x, cy + y] for y in range(8) for x in range(8))
    if t not in ntiles:
        ntiles.append(t)
    nmap.append(ntiles.index(t))
print("logo unique tiles:", len(ntiles), "(budget 256)")
assert len(ntiles) <= 256, "logo over tile budget"

nsheet = Image.new("P", (256, 64), 0)
nsheet.putpalette(lpal + [0] * (768 - len(lpal)))
np_ = nsheet.load()
for i in range(256):
    t = ntiles[i] if i < len(ntiles) else tuple([0]*64)
    ox, oy = (i % 32) * 8, (i // 32) * 8
    for y in range(8):
        for x in range(8):
            np_[ox + x, oy + y] = t[y * 8 + x]
nsheet.save(FR + "/game_title_logo.png")
open(FR + "/game_title_logo.bin", "wb").write(struct.pack("<640H", *nmap))

# previews
layer.convert("RGB").resize((512, 320), Image.NEAREST).save(os.path.join(HERE, "preview-logo-new.png"))
prev = Image.new("P", (256, 160), 0)
prev.putpalette(flat + [0] * (768 - len(flat)))
pv = prev.load()
for i, e in enumerate(entries):
    tid = e & 0x3FF
    cx, cy = (i % MAPW) * 8, (i // MAPW) * 8
    t = tiles[tid] if tid < len(tiles) else BLANK
    for y in range(8):
        for x in range(8):
            pv[cx + x, cy + y] = t[y * 8 + x]
prev.convert("RGB").resize((512, 320), Image.NEAREST).save(os.path.join(HERE, "preview-boxart-new.png"))
print("DONE")
