#!/usr/bin/env python3
"""Generate CHR-ROM (8KB) and data tables for "FCSONG1 - Miku sings Romeo and Cinderella".

Everything is drawn procedurally with Pillow.  The singer is assembled from
layers (body / hair / eyes / mouth) exactly like a Live2D model: eyes and mouth
are independent tiles that the NES swaps and slides every frame, so expressions
and lip-sync come for free.
"""
import math
import pathlib
import random
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD = ROOT / 'build'
BUILD.mkdir(exist_ok=True)
PREVIEW = ROOT / 'art'
PREVIEW.mkdir(exist_ok=True)

# ---------------------------------------------------------------- NES palette
# 0xBBGGRR values, the palette jsnes uses (kept in sync with web/palette.js)
PAL = [0x626262, 0xb21f00, 0xc80424, 0xb20052, 0x760073, 0x240080, 0x000b73, 0x002852, 0x004424, 0x005700, 0x005c00, 0x245300, 0x763c00, 0x000000, 0x000000, 0x000000,
       0xababab, 0xff570d, 0xff304b, 0xff138a, 0xd608bc, 0x6912d2, 0x002ec7, 0x00549d, 0x007b60, 0x009820, 0x00a300, 0x429900, 0xb47d00, 0x000000, 0x000000, 0x000000,
       0xffffff, 0xffae53, 0xff8590, 0xff65d3, 0xff57ff, 0xcf5dff, 0x5777ff, 0x009efa, 0x00c7bd, 0x00e77a, 0x11f643, 0x7eef26, 0xf6d52c, 0x4e4e4e, 0x000000, 0x000000,
       0xffffff, 0xffe1b6, 0xffd1ce, 0xffc3e9, 0xffbcff, 0xf4bdff, 0xc3c6ff, 0x9ad5ff, 0x81e6e9, 0x81f4ce, 0x9afbb6, 0xc3faa9, 0xf4f0a9, 0xb8b8b8, 0x000000, 0x000000]


def rgb(i):
    v = PAL[i]
    return (v & 255, (v >> 8) & 255, (v >> 16) & 255)


# sprite palettes: 0 = Miku, 1 = metal (mic/stand), 2 = notes, 3 = extra
SPR_PAL = [
    [0x0F, 0x0F, 0x2C, 0x30],      # black, cyan, white   (Miku)
    [0x0F, 0x0F, 0x10, 0x30],      # black, grey, white   (microphone / stand)
    [0x0F, 0x0F, 0x27, 0x30],      # black, orange, white (music notes)
    [0x0F, 0x0F, 0x24, 0x30],      # black, magenta, white
]
# background palettes
BG_PAL = [
    [0x0F, 0x02, 0x03, 0x2C],      # backdrop: black, indigo, violet, cyan glow
    [0x0F, 0x03, 0x21, 0x30],      # spotlights: violet, sky, white
    [0x0F, 0x0B, 0x17, 0x27],      # stage floor: dark green, brown, orange
    [0x0F, 0x16, 0x27, 0x30],      # marquee / text: red, gold, white
]

# ---------------------------------------------------------------- tile banks
class Bank:
    def __init__(s, flips):
        s.tiles = [tuple([0] * 64)]
        s.map = {s.tiles[0]: (0, 0)}
        s.flips = flips

    def add(s, t):
        t = tuple(t)
        if t in s.map:
            return s.map[t]
        i = len(s.tiles)
        s.tiles.append(t)
        s.map[t] = (i, 0)
        if s.flips:
            h = tuple(t[y * 8 + 7 - x] for y in range(8) for x in range(8))
            v = tuple(t[(7 - y) * 8 + x] for y in range(8) for x in range(8))
            for f, a in ((h, 0x40), (v, 0x80), (h and v, 0xC0)):
                s.map.setdefault(f, (i, a))
        return s.map[t]

    def chr(s):
        assert len(s.tiles) <= 256, ('sprite/bg tiles over 256', len(s.tiles))
        out = bytearray()
        for t in s.tiles + [tuple([0] * 64)] * (256 - len(s.tiles)):
            for plane in (1, 2):
                for y in range(8):
                    out.append(sum((1 if t[y * 8 + x] & plane else 0) << (7 - x) for x in range(8)))
        return bytes(out)


spr = Bank(True)
bg = Bank(False)


# ---------------------------------------------------------------- drawing tools
OX, OY, SZ = 48, 48, 128
SX = 0.70
SY = 0.84                # slight horizontal squeeze keeps sprites-per-row under 6


def canvas():
    im = Image.new('P', (SZ, SZ), 0)
    return im, ImageDraw.Draw(im)


def P(*pts):
    return [(OX + round(x * SX), OY + round(y * SY)) for x, y in pts]


def ellipse(d, cx, cy, rx, ry, c):
    d.ellipse([OX + round(cx * SX) - round(rx * SX), OY + round(cy * SY) - round(ry * SY),
               OX + round(cx * SX) + round(rx * SX), OY + round(cy * SY) + round(ry * SY)], fill=c)


def poly(d, pts, c):
    d.polygon(P(*pts), fill=c)


def cut(im, pal=0, anchor='top'):
    """Full 8x8 grid split of an image.  Returns (x,y,tile,attr) with x,y relative to OX,OY."""
    box = im.getbbox()
    if not box:
        return []
    out = []
    for y in range(0, SZ, 8):
        for x in range(0, SZ, 8):
            sub = im.crop((x, y, x + 8, y + 8))
            if sub.getbbox() is None:
                continue
            i, a = spr.add(list(sub.getdata()))
            out.append((x - OX, y - OY, i, a | pal))
    return out


def tile_of(im, pal=0):
    """Single 8x8 -> (x,y,tile,attr); x,y are -OX,-OY of the drawn spot."""
    box = im.getbbox()
    if not box:
        return None
    x = (box[0] // 8) * 8
    y = (box[1] // 8) * 8
    sub = im.crop((x, y, x + 8, y + 8))
    i, a = spr.add(list(sub.getdata()))
    return (x - OX, y - OY, i, a | pal)


# ---------------------------------------------------------------- the singer
# character-local coordinates: hair top ~ y=-40, feet ~ y=+40
HEAD_CX, HEAD_CY, HEAD_R = 0, -18, 15
EYE_DY = -18            # eye band centre, relative to head
MOUTH_DY = -7

HAIRC = 2
SKINC = 3
LINEC = 1
WHITE = 3


def draw_hair_back(d):
    # back hair mass, drawn behind the face
    ellipse(d, 0, -18, 19, 20, HAIRC)
    ellipse(d, 0, 2, 17, 18, HAIRC)
    poly(d, [(-17, -16), (-15, 26), (-4, 26), (-5, -16)], HAIRC)
    poly(d, [(17, -16), (15, 26), (4, 26), (5, -16)], HAIRC)


def draw_face(d):
    ellipse(d, 0, HEAD_CY + 3, 13, 12, SKINC)


def draw_bangs(d):
    # front hair, side locks and the little side tufts Miku has
    poly(d, [(-15, -30), (15, -30), (14, -18), (8, -26), (2, -19), (-2, -19), (-8, -26), (-14, -18)], HAIRC)
    ellipse(d, -12, -24, 3, 7, HAIRC)
    ellipse(d, 12, -24, 3, 7, HAIRC)
    poly(d, [(-16, -14), (-19, 28), (-14, 31), (-11, 28), (-12, -14)], HAIRC)
    poly(d, [(16, -14), (19, 28), (14, 31), (11, 28), (12, -14)], HAIRC)


def draw_twintails(d, s, phase):
    """s = -1 left, +1 right.  Twin-tails are drawn long and get the sway baked in
    as a series of overlapping blobs, so the NES only has to move whole sprites."""
    top = s * 13
    pts = [(top, -24), (top + s * 3, -8), (top + s * 4, 8), (top + s * 3, 24), (top, 36)]
    for k in range(len(pts) - 1):
        x0, y0 = pts[k]
        x1, y1 = pts[k + 1]
        w = 8 - k
        for t in range(0, 11):
            f = t / 10
            x = x0 + (x1 - x0) * f
            y = y0 + (y1 - y0) * f
            ellipse(d, x, y, w * (1 - .25 * f), w * 1.05, HAIRC)
    ellipse(d, pts[0][0], pts[0][1] - 2, 5, 4, HAIRC)


def draw_face_base(d):
    # catch-light / blush left as skin
    ellipse(d, -10, HEAD_CY + 6, 3, 2, SKINC)


def draw_body(d):
    # torso / idol outfit
    poly(d, [(-11, 2), (11, 2), (10, 26), (-10, 26)], LINEC)
    poly(d, [(0, 2), (6, 2), (5, 22), (-5, 22), (-6, 2)], HAIRC)      # teal necktie panel
    poly(d, [(-11, 2), (-3, 2), (-1, 8), (-9, 8)], HAIRC)             # collar L
    poly(d, [(11, 2), (3, 2), (1, 8), (9, 8)], HAIRC)                 # collar R
    # skirt
    poly(d, [(-12, 24), (12, 24), (16, 38), (-16, 38)], LINEC)
    poly(d, [(-16, 36), (16, 36), (16, 38), (-16, 38)], HAIRC)
    # arms
    poly(d, [(-11, 4), (-14, 6), (-17, 20), (-13, 22), (-9, 8)], LINEC)
    poly(d, [(11, 4), (14, 6), (16, 16), (12, 18), (9, 8)], LINEC)
    ellipse(d, -15, 21, 2, 2, SKINC)
    ellipse(d, 14, 17, 2, 2, SKINC)


def draw_legs(d):
    poly(d, [(-9, 37), (-2, 37), (-2, 40), (-8, 40)], LINEC)
    poly(d, [(2, 37), (9, 37), (8, 40), (2, 40)], LINEC)
    ellipse(d, -5, 40, 3, 2, LINEC)
    ellipse(d, 5, 40, 3, 2, LINEC)


def draw_base(phase):
    im, d = canvas()
    draw_hair_back(d)
    draw_twintails(d, -1, phase)
    draw_twintails(d, 1, phase)
    draw_body(d)
    draw_legs(d)
    draw_face(d)
    draw_bangs(d)
    return im


# ---- eyes: five expressions, each 8x8 for left and right -------------------
def eye_tile(expr, side):
    im = Image.new('P', (8, 8), 0)
    d = ImageDraw.Draw(im)
    if expr == 0:                       # normal big aqua eye
        d.ellipse([0, 1, 7, 6], fill=LINEC)
        d.ellipse([1, 2, 6, 5], fill=HAIRC)
        d.point((2, 2), fill=WHITE); d.point((3, 2), fill=WHITE)
        d.point((5, 4), fill=WHITE)
    elif expr == 1:                     # happy ^^
        d.arc([0, 2, 7, 7], 200, 340, fill=LINEC)
        d.arc([1, 3, 6, 7], 200, 340, fill=HAIRC)
    elif expr == 2:                     # wink (only right eye open)
        if side == 0:
            d.arc([0, 2, 7, 7], 200, 340, fill=LINEC)
        else:
            d.ellipse([0, 1, 7, 6], fill=LINEC); d.ellipse([1, 2, 6, 5], fill=HAIRC)
            d.point((2, 2), fill=WHITE)
    elif expr == 3:                     # closed (blink)
        d.line([0, 4, 7, 4], fill=LINEC)
    elif expr == 4:                     # sparkle / star
        d.line([3, 0, 3, 7], fill=WHITE); d.line([0, 3, 7, 3], fill=WHITE)
        d.line([1, 1, 6, 6], fill=HAIRC); d.line([6, 1, 1, 6], fill=HAIRC)
        d.point((3, 3), fill=WHITE)
    elif expr == 5:                     # surprised (wide)
        d.ellipse([0, 0, 7, 7], fill=LINEC); d.ellipse([1, 1, 6, 6], fill=HAIRC)
        d.ellipse([2, 2, 5, 5], fill=LINEC); d.point((3, 2), fill=WHITE)
    return im


# ---- mouth shapes: 6 tiles -------------------------------------------------
def mouth_tile(m):
    im = Image.new('P', (8, 8), 0)
    d = ImageDraw.Draw(im)
    if m == 0:                          # closed : smile
        d.arc([1, 0, 6, 6], 20, 160, fill=LINEC)
    elif m == 1:                        # small "u"
        d.ellipse([2, 2, 5, 5], fill=LINEC); d.ellipse([3, 3, 4, 4], fill=SKINC)
    elif m == 2:                        # medium "o"
        d.ellipse([1, 1, 6, 6], fill=LINEC); d.ellipse([2, 2, 5, 4], fill=SKINC)
    elif m == 3:                        # wide open "a"
        d.ellipse([1, 0, 6, 7], fill=LINEC); d.ellipse([2, 1, 5, 5], fill=SKINC)
        d.rectangle([2, 5, 5, 5], fill=HAIRC)
    elif m == 4:                        # "i" (width)
        d.ellipse([1, 2, 6, 5], fill=LINEC); d.ellipse([2, 3, 5, 4], fill=SKINC)
    elif m == 5:                        # "o" round
        d.ellipse([2, 1, 5, 6], fill=LINEC); d.ellipse([3, 2, 4, 5], fill=SKINC)
    return im


# ---------------------------------------------------------------- build the parts
base = draw_base(0)
base_meta = cut(base, pal=0)

# eyes / mouth are positioned by the engine; here we only collect tiles.
EYE_LX, EYE_RX, EYE_Y = -9, 1, -18
eyes_meta = []
for e in range(6):
    m = []
    for side, dx in ((0, EYE_LX), (1, EYE_RX)):
        t = tile_of(eye_tile(e, side), pal=0)
        m.append((dx, EYE_Y, t[2], t[3]))
    eyes_meta.append(m)

MOUTH_X, MOUTH_Y = -4, -8
mouth_meta = []
for m in range(6):
    t = tile_of(mouth_tile(m), pal=0)
    mouth_meta.append([(MOUTH_X, MOUTH_Y, t[2], t[3])])


# ---------------------------------------------------------------- font
GLYPH = {
    '0': "01110 10011 10101 10101 11001 10001 01110", '1': "00100 01100 00100 00100 00100 00100 01110",
    '2': "01110 10001 00001 00110 01000 10000 11111", '3': "11110 00001 00001 01110 00001 00001 11110",
    '4': "00010 00110 01010 10010 11111 00010 00010", '5': "11111 10000 11110 00001 00001 10001 01110",
    '6': "00110 01000 10000 11110 10001 10001 01110", '7': "11111 00001 00010 00100 01000 01000 01000",
    '8': "01110 10001 10001 01110 10001 10001 01110", '9': "01110 10001 10001 01111 00001 00010 01100",
    'A': "01110 10001 10001 11111 10001 10001 10001", 'B': "11110 10001 10001 11110 10001 10001 11110",
    'C': "01110 10001 10000 10000 10000 10001 01110", 'D': "11100 10010 10001 10001 10001 10010 11100",
    'E': "11111 10000 10000 11110 10000 10000 11111", 'F': "11111 10000 10000 11110 10000 10000 10000",
    'G': "01110 10001 10000 10111 10001 10001 01111", 'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "01110 00100 00100 00100 00100 00100 01110", 'J': "00111 00010 00010 00010 10010 10010 01100",
    'K': "10001 10010 10100 11000 10100 10010 10001", 'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001", 'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110", 'P': "11110 10001 10001 11110 10000 10000 10000",
    'Q': "01110 10001 10001 10001 10101 10010 01101", 'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110", 'T': "11111 00100 00100 00100 00100 00100 00100",
    'U': "10001 10001 10001 10001 10001 10001 01110", 'V': "10001 10001 10001 10001 10001 01010 00100",
    'W': "10001 10001 10001 10101 10101 10101 01010", 'X': "10001 10001 01010 00100 01010 10001 10001",
    'Y': "10001 10001 01010 00100 00100 00100 00100", 'Z': "11111 00001 00010 00100 01000 10000 11111",
    '.': "00000 00000 00000 00000 00000 01100 01100", ',': "00000 00000 00000 00000 01100 01100 00100",
    '!': "00100 00100 00100 00100 00100 00000 00100", '-': "00000 00000 00000 11111 00000 00000 00000",
    '&': "01100 10010 10100 01000 10101 10010 01101", ' ': "00000 00000 00000 00000 00000 00000 00000",
    '#': "01010 01010 11111 01010 11111 01010 01010", "'": "00100 00100 00000 00000 00000 00000 00000",
    '(': "00010 00100 01000 01000 01000 00100 00010", ')': "01000 00100 00010 00010 00010 00100 01000",
}
FONT = {}
for ch, g in GLYPH.items():
    t = [0] * 64
    for y, row in enumerate(g.split()):
        for x, b in enumerate(row):
            if b == '1':
                t[y * 8 + x + 1] = 3          # colour 3 -> block palette colour 3
    FONT[ch] = bg.add(t)[0]
# a filled block and a half block for bars / marquee decoration
SOLID = bg.add([3] * 64)[0]
HALF = bg.add([3 if y < 4 else 0 for y in range(8) for x in range(8)])[0]

# ---------------------------------------------------------------- background
W, H = 256, 240


def draw_bg():
    im = Image.new('P', (W, H), 0)
    d = ImageDraw.Draw(im)
    for y in range(H):
        # vertical glow: darker at the very top, bright band behind the singer
        t = y / H
        band = math.exp(-((y - 120) / 70) ** 2)
        c = 1 if t < .12 else 2 if band > .45 else 1
        d.line([0, y, W, y], fill=c)
    # spotlight beams
    for bx in (40, 128, 216):
        d.polygon([(bx - 4, 0), (bx + 4, 0), (bx + 46, H), (bx - 46, H)], fill=1)
    d.polygon([(70, 0), (96, 0), (150, H), (110, H)], fill=2)
    d.polygon([(160, 0), (186, 0), (146, H), (106, H)], fill=2)
    # stage floor
    d.rectangle([0, 196, W, H], fill=3)
    d.rectangle([0, 196, W, 200], fill=2)
    for x in range(0, W, 32):
        d.line([x, 200, x + 16, H], fill=2)
    # risers / monitor speakers
    for sx in (4, W - 4):
        x0 = sx - 26 if sx < 128 else sx - 18
        d.rectangle([x0, 120, x0 + 40, 196], fill=2)
        d.rectangle([x0 + 6, 132, x0 + 34, 160], fill=1)
        ellipse(d, x0 + 20, 146, 11, 11, 3)
        ellipse(d, x0 + 20, 180, 6, 6, 1)
        ellipse(d, x0 + 20, 180, 3, 3, 3)
    # sparkles
    rnd = random.Random(7)
    for _ in range(60):
        x, y = rnd.randrange(W), rnd.randrange(0, 196)
        v = rnd.choice((1, 2, 3))
        ellipse(d, x, y, rnd.choice((0, 1)), rnd.choice((0, 1)), v)
    return im


def tiles_of(img, w, h):
    return [tuple(img.crop((x, y, x + 8, y + 8)).getdata()) for y in range(0, h, 8) for x in range(0, w, 8)]


BG_IMG = draw_bg()
# choose a background palette per 16x16 block by region
def bg_pal(bx, by):
    if by >= 14:          # front stage edge / lyric band
        return 3
    if by >= 12:          # floor
        return 2
    if by >= 6 and (bx <= 2 or bx >= 13):   # speaker stacks
        return 1
    return 0


def attrs(palfn):
    out = []
    for ay in range(8):
        for ax in range(8):
            b = 0
            for q, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
                b |= palfn(ax * 2 + dx, ay * 2 + dy) << (q * 2)
            out.append(b)
    return out


bg_tile_img = Image.new('P', (W, H), 0)
bg_ids = [[0] * 32 for _ in range(30)]
for ty in range(30):
    for tx in range(32):
        t = tuple(BG_IMG.crop((tx * 8, ty * 8, tx * 8 + 8, ty * 8 + 8)).getdata())
        bg_ids[ty][tx] = bg.add(t)[0]
bg_attr = attrs(bg_pal)


# ---------------------------------------------------------------- text helper
def put_text(nt, x, y, s, col=None):
    for i, ch in enumerate(s):
        if ch in FONT:
            nt[y][x + i] = FONT[ch]


def put_center(nt, y, s):
    put_text(nt, max(0, (32 - len(s)) // 2), y, s)


# ---------------------------------------------------------------- music notes
def note_sprite(kind):
    im = Image.new('P', (8, 8), 0)
    d = ImageDraw.Draw(im)
    if kind == 0:                       # quarter note
        d.ellipse([0, 4, 4, 7], fill=2)
        d.line([3, 5, 3, 1], fill=1); d.line([4, 5, 4, 1], fill=2)
        d.line([4, 1, 6, 2], fill=2)
    elif kind == 1:                     # beamed pair
        d.ellipse([0, 4, 3, 7], fill=2); d.ellipse([4, 3, 7, 6], fill=2)
        d.line([3, 5, 3, 1], fill=2); d.line([7, 4, 7, 0], fill=2)
        d.rectangle([3, 0, 7, 2], fill=3)
    elif kind == 2:                     # sparkle
        d.line([3, 0, 3, 7], fill=3); d.line([0, 3, 7, 3], fill=2)
        d.point((3, 3), fill=3)
    else:                               # heart
        d.ellipse([1, 1, 4, 4], fill=2); d.ellipse([3, 1, 6, 4], fill=2)
        d.polygon([(1, 3), (7, 3), (4, 7)], fill=2)
    return im


NOTE_TILES = [tile_of(note_sprite(k), pal=2)[2] for k in range(4)]

# title marquee and lyric rows
put_center(bg_ids, 1, "ROMEO AND CINDERELLA")
put_center(bg_ids, 3, "HATSUNE MIKU  -  FCSONG1")
put_center(bg_ids, 28, "FAN CHIPTUNE ARRANGEMENT")
LYRICS = [
    "NEE WATASHI NO KOI WO",
    "ROMEO TO CINDERELLA",
    "KIRA KIRA NO ENSOU",
    "UTATTE MIRU YO MIKU",
    "YUME NO NAKA DE ODORU",
    "ARIGATOU SOSHITE MATA",
]


def lyric_rows():
    rows = []
    for s in LYRICS:
        row = [FONT[' ']] * 26
        x = max(0, (26 - len(s)) // 2)
        for i, ch in enumerate(s):
            if ch in FONT:
                row[x + i] = FONT[ch]
        rows.append(row)
    return rows


# ---------------------------------------------------------------- output
(BUILD / 'chr.bin').write_bytes(spr.chr() + bg.chr())
asm = ['; generated by tools/art.py']
def bytes_(label, data):
    asm.append(label + ':')
    for i in range(0, len(data), 16):
        asm.append('  .byte ' + ','.join('$%02X' % (v & 255) for v in data[i:i + 16]))


def meta(label, lst):
    data = []
    for x, y, i, a in lst:
        data += [y, i, a, x]
    bytes_(label, data + [0x80])


for i, m in enumerate(eyes_meta):
    meta('eyes%d' % i, m)
for i, m in enumerate(mouth_meta):
    meta('mouth%d' % i, m)
meta('body0', base_meta)
bytes_('nt_stage', sum(bg_ids, []) + bg_attr)
bytes_('note_tiles', NOTE_TILES)
for i, row in enumerate(lyric_rows()):
    bytes_('lyric%d' % i, row)
bytes_('pal_anim', [v for val in (0x21, 0x2C, 0x31, 0x30)
                    for v in (BG_PAL[1][0], BG_PAL[1][1], val, BG_PAL[1][3])])
asm.append('.segment "RODATA"')
asm.append('PAL_SPR:')
bytes_('pal_spr', sum(SPR_PAL, []))
bytes_('pal_bg', sum(BG_PAL, []))
(BUILD / 'data.inc').write_text('\n'.join(asm) + '\n')

# ---------------------------------------------------------------- preview
def nes_rgb(idx):
    return rgb(idx)


prev = Image.new('RGB', (W, H))
px = prev.load()
for y in range(H):
    for x in range(W):
        b = (y // 32) * 8 + (x // 32)
        q = ((y % 32) // 16) * 2 + ((x % 32) // 16)
        p = BG_PAL[(bg_attr[b] >> (q * 2)) & 3]
        px[x, y] = nes_rgb(p[BG_IMG.getpixel((x, y))])
# overlay the singer at (128, 150)
def blit_sprite(canvas, meta, base_x, base_y, pal):
    for x, y, i, a in meta:
        t = spr.tiles[i]
        flipx = a & 0x40
        flipy = a & 0x80
        for yy in range(8):
            for xx in range(8):
                v = t[(7 - yy if flipy else yy) * 8 + (7 - xx if flipx else xx)]
                if v:
                    cx, cy = base_x + x + xx, base_y + y + yy
                    if 0 <= cx < W and 0 <= cy < H:
                        canvas.putpixel((cx, cy), nes_rgb(pal[v]))


blit_sprite(prev, base_meta, 128, 150, SPR_PAL[0])
blit_sprite(prev, eyes_meta[0], 128, 150, SPR_PAL[0])
blit_sprite(prev, mouth_meta[0], 128, 150, SPR_PAL[0])
prev.resize((W * 2, H * 2), Image.NEAREST).save(PREVIEW / 'preview.png')

# a sheet of all expression variants
sheet = Image.new('RGB', (6 * 40, 3 * 40), (20, 20, 28))
for e in range(6):
    blit_sprite(sheet, eyes_meta[e], e * 40 + 8, 0, SPR_PAL[0])
for m in range(6):
    blit_sprite(sheet, mouth_meta[m], m * 40 + 8, 40, SPR_PAL[0])
char = Image.new('RGB', (W, H))
def blit_all(canvas, e, m):
    blit_sprite(canvas, base_meta, 128, 150, SPR_PAL[0])
    blit_sprite(canvas, eyes_meta[e], 128, 150, SPR_PAL[0])
    blit_sprite(canvas, mouth_meta[m], 128, 150, SPR_PAL[0])
for k, (e, m) in enumerate([(0, 0), (1, 2), (4, 3), (2, 1), (3, 0), (5, 5)]):
    c = Image.new('RGB', (W, H), (10, 10, 16))
    blit_all(c, e, m)
    sheet.paste(c.crop((88, 100, 168, 200)).resize((40, 50), Image.NEAREST), (k * 40, 80))
sheet.save(PREVIEW / 'sheet.png')

print('sprite tiles', len(spr.tiles), 'bg tiles', len(bg.tiles))
