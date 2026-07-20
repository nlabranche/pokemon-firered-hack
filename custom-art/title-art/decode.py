"""Decode GBA BG tilemaps + tilesheets into viewable screen-layer images."""
import os, struct
from PIL import Image

REPO = "C:/Users/nlabr/pokemon-gba/pokefirered"
FR = REPO + "/graphics/title_screen/firered"
OUT = os.path.dirname(os.path.abspath(__file__))


def load_tiles(png_path):
    """Return list of 8x8 tiles, each a list of 64 palette indices, plus palette."""
    im = Image.open(png_path)
    w, h = im.size
    px = im.load()
    tiles = []
    for ty in range(h // 8):
        for tx in range(w // 8):
            tiles.append([px[tx * 8 + x, ty * 8 + y] for y in range(8) for x in range(8)])
    return tiles, im.getpalette()


def render(map_path, tiles, palette, out_name, map_w=32):
    data = open(map_path, "rb").read()
    entries = struct.unpack("<%dH" % (len(data) // 2), data)
    map_h = len(entries) // map_w
    img = Image.new("P", (map_w * 8, map_h * 8), 0)
    img.putpalette(palette + [0] * (768 - len(palette)))
    ipx = img.load()
    pal_used = set()
    tile_used = set()
    for i, e in enumerate(entries):
        tid = e & 0x3FF
        hf, vf = (e >> 10) & 1, (e >> 11) & 1
        pal = (e >> 12) & 0xF
        pal_used.add(pal)
        tile_used.add(tid)
        cx, cy = (i % map_w) * 8, (i // map_w) * 8
        t = tiles[tid] if tid < len(tiles) else [0] * 64
        for y in range(8):
            for x in range(8):
                sx = 7 - x if hf else x
                sy = 7 - y if vf else y
                ipx[cx + x, cy + y] = t[sy * 8 + sx]
    print(out_name, "map %dx%d" % (map_w, map_h), "palettes used:", sorted(pal_used),
          "tile ids: %d unique, max %d" % (len(tile_used), max(tile_used)))
    img.convert("RGB").resize((img.width * 2, img.height * 2), Image.NEAREST).save(os.path.join(OUT, out_name))
    return entries


boxtiles, boxpal = load_tiles(FR + "/box_art_mon.png")
print("box art: %d tiles in sheet" % len(boxtiles))
render(FR + "/box_art_mon.bin", boxtiles, boxpal, "layer-boxart.png")

logotiles, logopal = load_tiles(FR + "/game_title_logo.png")
print("logo: %d tiles in sheet" % len(logotiles))
render(FR + "/game_title_logo.bin", logotiles, logopal, "layer-logo.png")
