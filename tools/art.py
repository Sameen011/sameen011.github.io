#!/usr/bin/env python3
"""Generate CHR-ROM (8KB) and data tables for "FCSONG1 - Miku sings Romeo and Cinderella".

The singer is a large **bust portrait (立繪)** drawn into the background nametable
(no 8-sprites-per-scanline limit, so it can be big and detailed).  Only the face
parts are sprites: the eyes and mouth are independent tile sets the engine swaps
every frame - exactly the Live2D-style layering, but layered on a portrait.
"""
import math
import pathlib
import random
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD = ROOT / 'build'
BUILD.mkdir(exist_ok=True)
PREVIEW = ROOT / 'art'
PREVIEW.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / 'tools'))
import img2nes

# ---------------------------------------------------------------- NES palette
PAL = [0x626262, 0xb21f00, 0xc80424, 0xb20052, 0x760073, 0x240080, 0x000b73, 0x002852, 0x004424, 0x005700, 0x005c00, 0x245300, 0x763c00, 0x000000, 0x000000, 0x000000,
       0xababab, 0xff570d, 0xff304b, 0xff138a, 0xd608bc, 0x6912d2, 0x002ec7, 0x00549d, 0x007b60, 0x009820, 0x00a300, 0x429900, 0xb47d00, 0x000000, 0x000000, 0x000000,
       0xffffff, 0xffae53, 0xff8590, 0xff65d3, 0xff57ff, 0xcf5dff, 0x5777ff, 0x009efa, 0x00c7bd, 0x00e77a, 0x11f643, 0x7eef26, 0xf6d52c, 0x4e4e4e, 0x000000, 0x000000,
       0xffffff, 0xffe1b6, 0xffd1ce, 0xffc3e9, 0xffbcff, 0xf4bdff, 0xc3c6ff, 0x9ad5ff, 0x81e6e9, 0x81f4ce, 0x9afbb6, 0xc3faa9, 0xf4f0a9, 0xb8b8b8, 0x000000, 0x000000]


def rgb(i):
    v = PAL[i]
    return (v & 255, (v >> 8) & 255, (v >> 16) & 255)


# sprite palettes 0=eyes 1=mouth 2=notes 3=sparkle
SPR_PAL = [
    [0x0F, 0x0F, 0x2C, 0x30],      # black, lash, cyan iris, white  (eyes)
    [0x0F, 0x0F, 0x16, 0x30],      # black, lash, red mouth, white  (mouth)
    [0x0F, 0x0F, 0x27, 0x30],      # black, orange, white (notes)
    [0x0F, 0x0F, 0x30, 0x3C],      # black, white, cyan   (sparkle)
]
# background palettes.  pal0 draws the whole portrait + stage: black outline,
# teal hair/beams, skin face.  pal3 is only the lyric band.
BG_PAL = [
    [0x0F, 0x0F, 0x2C, 0x36],      # black, black, teal, skin
    [0x0F, 0x2C, 0x21, 0x30],
    [0x0F, 0x0F, 0x27, 0x30],
    [0x0F, 0x0F, 0x30, 0x27],      # black, black, white, gold (lyrics)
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
            s.map.setdefault(h, (i, 0x40))
            s.map.setdefault(v, (i, 0x80))
            s.map.setdefault(tuple(t[63 - k] for k in range(64)), (i, 0xC0))
        return s.map[t]

    def chr(s):
        assert len(s.tiles) <= 256, ('tiles over 256', len(s.tiles))
        out = bytearray()
        for t in s.tiles + [tuple([0] * 64)] * (256 - len(s.tiles)):
            for plane in (1, 2):
                for y in range(8):
                    out.append(sum((1 if t[y * 8 + x] & plane else 0) << (7 - x) for x in range(8)))
        return bytes(out)


spr = Bank(True)
bg = Bank(False)

W, H = 256, 240


# ---------------------------------------------------------------- palette helpers
def outline(im, col=1):
    """add an outline colour around the non-zero silhouette (in place)."""
    src = im.copy().load()
    b = im.load()
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            if not src[x, y] and (src[x - 1, y] or src[x + 1, y] or src[x, y - 1] or src[x, y + 1]):
                b[x, y] = col
    return im


def dither_ellipse(d, cx, cy, rx, ry, col, dens):
    """ordered-dither a soft glow into the background."""
    B = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
    for y in range(max(0, cy - ry), min(H, cy + ry)):
        for x in range(max(0, cx - rx), min(W, cx + rx)):
            dx, dy = (x - cx) / rx, (y - cy) / ry
            t = 1 - (dx * dx + dy * dy)
            if t <= 0:
                continue
            if t * dens > (B[y & 3][x & 3] + 0.5) / 16 * 3:
                d.point((x, y), fill=col)


# ---------------------------------------------------------------- the portrait
CX = 128
FACE_CY = 100


def draw_portrait(d):
    hair, skin, ink = 2, 3, 1
    # twin tails (behind everything)
    for s in (-1, 1):
        pts = [(CX + s * 44, 60), (CX + s * 66, 100), (CX + s * 74, 160), (CX + s * 66, 215)]
        for k in range(len(pts) - 1):
            x0, y0 = pts[k]
            x1, y1 = pts[k + 1]
            for t in range(0, 21):
                f = t / 20
                x = x0 + (x1 - x0) * f
                y = y0 + (y1 - y0) * f
                w = 17 - 3 * k
                d.ellipse([x - w, y - w * 1.05, x + w, y + w * 1.05], fill=hair)
    # back hair mass
    d.ellipse([CX - 50, 40, CX + 50, 150], fill=hair)
    d.ellipse([CX - 44, 60, CX + 44, 165], fill=hair)
    # shoulders / outfit
    d.polygon([(CX - 92, 240), (CX - 70, 168), (CX - 22, 152), (CX + 22, 152), (CX + 70, 168), (CX + 92, 240)], fill=ink)
    d.polygon([(CX - 30, 240), (CX - 26, 160), (CX, 150), (CX + 26, 160), (CX + 30, 240)], fill=hair)   # teal collar
    d.line([(CX - 70, 172), (CX + 70, 172)], fill=hair)
    # face
    d.ellipse([CX - 30, FACE_CY - 37, CX + 30, FACE_CY + 38], fill=skin)
    d.ellipse([CX - 22, FACE_CY + 26, CX + 2, FACE_CY + 44], fill=skin)   # chin / jaw
    # neck
    d.rectangle([CX - 10, FACE_CY + 36, CX + 10, FACE_CY + 54], fill=skin)
    # bangs
    d.polygon([(CX - 34, 50), (CX + 34, 50), (CX + 30, 86), (CX + 16, 62), (CX + 6, 84),
               (CX - 6, 84), (CX - 16, 62), (CX - 30, 86)], fill=hair)
    d.ellipse([CX - 34, 56, CX - 14, 104], fill=hair)                    # side lock L
    d.ellipse([CX + 14, 56, CX + 34, 104], fill=hair)                    # side lock R
    # ears hidden by hair; cheeks shading with the outline pass
    draw_portrait_features(d)


def draw_portrait_features(d):
    # eyebrows (static, part of the portrait) and a tiny nose
    d.polygon([(CX - 26, 82), (CX - 11, 80), (CX - 11, 82), (CX - 26, 84)], fill=1)
    d.polygon([(CX + 11, 80), (CX + 26, 82), (CX + 26, 84), (CX + 11, 82)], fill=1)
    d.point((CX, FACE_CY + 6), fill=1)
    d.point((CX - 1, FACE_CY + 7), fill=1)


def draw_scene():
    im = Image.new('P', (W, H), 0)
    d = ImageDraw.Draw(im)
    # two narrow teal light beams sweeping in from the top of the stage
    d.polygon([(58, 34), (72, 34), (110, 214), (40, 214)], fill=2)
    d.polygon([(184, 34), (198, 34), (216, 214), (146, 214)], fill=2)
    d.ellipse([CX - 96, FACE_CY - 100, CX + 96, FACE_CY + 92], fill=0)   # keep a dark disc behind the head
    draw_portrait(d)
    d.rectangle([0, 214, W, H], fill=1)
    d.line([0, 214, W, 214], fill=2)
    outline(im)
    d.rectangle([0, 226, W, H], fill=0)        # lyric band stays black for the pal3 text
    return im


def tiles_of(img, w, h):
    return [tuple(img.crop((x, y, x + 8, y + 8)).getdata()) for y in range(0, h, 8) for x in range(0, w, 8)]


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
}
FONT = {}
for ch, g in GLYPH.items():
    t = [0] * 64
    for y, row in enumerate(g.split()):
        for x, b in enumerate(row):
            if b == '1':
                t[y * 8 + x + 1] = 3
    FONT[ch] = bg.add(t)[0]



# ---- base 立繪 : the OpenVINO illustration, fitted to the NES --------------
def _pick_portrait():
    for name in ('bust_5.png', 'bust_8.png', 'face_21.png', 'portrait_7.png'):
        p = PREVIEW / name
        if p.exists():
            return p
    raise SystemExit('no source illustration found in art/')


import numpy as np
from PIL import ImageEnhance, ImageFilter

PORTRAIT = _pick_portrait()
PSIZE, PX, PY = 128, 64, 32          # 8x8 blocks of 16x16, screen-aligned
PBS = PSIZE // 16

# The base 立繪 has its OWN eyes + mouth removed (filled with face skin), so the
# engine can draw clean, matching eye + mouth sprites on top every frame.
_src = Image.open(PORTRAIT).convert('RGB')
_ox, _oy, _x1, _y1 = 0, 70, 896, 966
_crop = _src.crop((_ox, _oy, _x1, _y1))
_carr = np.asarray(_crop).astype(int)
_R, _G, _B = _carr[..., 0], _carr[..., 1], _carr[..., 2]
_skin = (_R > 120) & (_R > _G + 15) & (_R > _B + 15)     # warm skin, not hair/dark


def _med_skin(xa, ya, xb, yb):
    xa, ya = max(0, xa), max(0, ya)
    xb, yb = min(_crop.width, xb), min(_crop.height, yb)
    if xb <= xa or yb <= ya:
        return np.array([233, 200, 150])
    sub = _carr[ya:yb, xa:xb]
    msk = _skin[ya:yb, xa:xb]
    return np.median(sub[msk], axis=0) if msk.any() else np.median(sub.reshape(-1, 3), axis=0)


for (_a, _b, _c, _d) in ((282, 600, 452, 806),            # left eye
                         (556, 596, 758, 806),            # right eye
                         (360, 828, 468, 906)):           # mouth
    ax, ay, cx, cy = _a - _ox, _b - _oy, _c - _ox, _d - _oy
    _pad = 12
    xa, ya = max(0, ax - _pad), max(0, ay - _pad)
    xb, yb = min(_crop.width, cx + _pad), min(_crop.height, cy + _pad)
    if xb <= xa or yb <= ya:
        continue
    top, bot = _med_skin(ax, ay - 40, cx, ay), _med_skin(ax, cy, cx, cy + 40)
    lft, rgt = _med_skin(ax - 40, ay, ax, cy), _med_skin(cx, ay, cx + 40, cy)
    fill = Image.new('RGB', (xb - xa, yb - ya))
    fp = fill.load()
    for yy in range(ya, yb):
        ty = max(0.0, min(1.0, (yy - ay) / max(1, cy - ay)))
        for xx in range(xa, xb):
            tx = max(0.0, min(1.0, (xx - ax) / max(1, cx - ax)))
            col = 0.5 * (top * (1 - ty) + bot * ty) + 0.5 * (lft * (1 - tx) + rgt * tx)
            fp[xx - xa, yy - ya] = tuple(int(v) for v in col)
    mask = Image.new('L', (xb - xa, yb - ya), 0)
    ImageDraw.Draw(mask).rectangle([_pad, _pad, xb - xa - 1 - _pad, yb - ya - 1 - _pad], fill=255)
    _crop.paste(fill, (xa, ya), mask.filter(ImageFilter.GaussianBlur(_pad * 0.7)))
_crop = _crop.filter(ImageFilter.GaussianBlur(1.2))
_img = _crop.resize((PSIZE, PSIZE), Image.LANCZOS)
_img = ImageEnhance.Color(_img).enhance(1.18)
_img = ImageEnhance.Contrast(_img).enhance(1.02)
_rgb = np.asarray(_img, float)
# Fade only the bottom rows into black so the cut-off neck/chest blends into
# the stage (the sides are already the illustration's own black background).
_yy2 = np.mgrid[0:PSIZE, 0:PSIZE][0]
_wb = np.clip((PSIZE - 1 - _yy2) / 16.0, 0.0, 1.0)
_wb = _wb * _wb * (3.0 - 2.0 * _wb)
_rgb = _rgb * _wb[..., None]
# 3 palettes for the portrait, flat (no dither) for clean cel shading;
# palette 3 is the white title/lyric band.
_idx, _palmap, _pals = img2nes.quantize(_rgb, block=16, npal=3, dither=0.0)
PALMAP = _palmap
BG_PAL[0], BG_PAL[1], BG_PAL[2] = _pals[0], _pals[1], _pals[2]
BG_PAL[3] = [0x0F, 0x0F, 0x30, 0x30]                 # black, black, white, white (text)
TEXT_PAL = 3
print('portrait', PORTRAIT.name, 'palettes', BG_PAL[:4])

SCENE = Image.new('P', (W, H), 0)
SCENE.paste(Image.fromarray(_idx.astype('uint8'), 'P'), (PX, PY))

PBX, PBY = PX // 16, PY // 16


def bg_pal(bx, by):
    if by <= 1 or by >= 14:
        return TEXT_PAL                                # top title + bottom lyric band
    if PBX <= bx < PBX + PBS and PBY <= by < PBY + PBS:
        return int(PALMAP[by - PBY, bx - PBX])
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


# ---- build the nametable, merging tiles until they fit in 256 ----------------
want = tiles_of(SCENE, W, H)
from collections import Counter
cnt = Counter(want)
uniq = list(cnt)
print('scene unique tiles', len(uniq))
alias = {}
room = 256 - len(bg.tiles)
if len(uniq) > room:
    import numpy as np
    A = np.array(uniq, dtype=np.int16)
    n = np.array([cnt[t] for t in uniq], dtype=np.int64)
    cost = (A[:, None, :] != A[None, :, :]).sum(2).astype(np.int64) * np.minimum(n[:, None], n[None, :])
    BIG = 1 << 60
    np.fill_diagonal(cost, BIG)
    alive = len(uniq)
    while alive > room:
        i, j = divmod(int(cost.argmin()), len(uniq))
        if n[i] < n[j]:
            i, j = j, i
        alias[uniq[j]] = uniq[i]
        n[i] += n[j]
        cost[j, :] = BIG
        cost[:, j] = BIG
        alive -= 1


def resolve(t):
    while t in alias:
        t = alias[t]
    return bg.add(t)[0]


ids = [resolve(t) for t in want]
nt = [[ids[y * 32 + x] for x in range(32)] for y in range(30)]
attr = attrs(bg_pal)


# ---------------------------------------------------------------- face sprites
# The illustration keeps its own (pretty) eyes; these sprites are 24x24 lids /
# accents that fully cover an eye only for the closed-eye expressions.  expr 0
# ("open") draws nothing, so the illustration's eyes show through.
def eye_img(expr, side):
    im = Image.new('P', (26, 32), 0)
    d = ImageDraw.Draw(im)
    lash, iris, white = 1, 2, 3
    if expr == 0 or (expr == 2 and side == 1):            # open eye (wink keeps right open)
        d.ellipse([2, 4, 23, 31], fill=white)             # sclera
        d.ellipse([6, 9, 19, 31], fill=iris)              # iris
        d.ellipse([8, 14, 17, 30], fill=lash)             # pupil
        d.ellipse([7, 12, 16, 23], fill=lash)
        d.rectangle([8, 11, 12, 15], fill=white)          # highlight
        d.point((13, 24), fill=white)
        d.arc([1, 3, 24, 24], 185, 355, fill=lash, width=3)
        d.line([1, 10, 4, 5], fill=lash, width=2)
        d.line([23, 6, 25, 11], fill=lash, width=2)
        d.line([2, 7, 23, 7], fill=lash, width=2)
    elif expr == 4:                                       # wide / surprised
        d.ellipse([2, 3, 23, 31], fill=white)
        d.ellipse([7, 8, 18, 30], fill=iris); d.ellipse([9, 12, 16, 30], fill=lash)
        d.rectangle([9, 10, 13, 14], fill=white)
        d.arc([1, 2, 24, 22], 185, 355, fill=lash, width=3)
        d.line([1, 9, 4, 4], fill=lash, width=2); d.line([23, 5, 25, 10], fill=lash, width=2)
    elif expr == 1:                                       # happy ^ ^
        d.arc([2, 8, 23, 30], 200, 340, fill=lash, width=3)
    elif expr == 5:                                       # relaxed / closed
        d.arc([2, 10, 23, 32], 200, 340, fill=lash, width=3)
        d.line([2, 20, 24, 18], fill=lash, width=2)
    else:                                                 # blink / wink-left: closed lash
        d.arc([2, 10, 23, 32], 200, 340, fill=lash, width=3)
        d.line([2, 20, 24, 18], fill=lash, width=2)
    return im


def mouth_img(m):
    im = Image.new('P', (16, 10), 0)
    d = ImageDraw.Draw(im)
    black, red, white = 1, 2, 3
    if m == 0:
        d.arc([4, 1, 11, 9], 20, 160, fill=black, width=1)
    elif m == 1:
        d.ellipse([6, 3, 10, 7], fill=black); d.ellipse([7, 4, 9, 6], fill=red)
    elif m == 2:
        d.ellipse([5, 2, 11, 8], fill=black); d.ellipse([6, 3, 10, 7], fill=red)
    elif m == 3:
        d.ellipse([5, 2, 11, 8], fill=black); d.ellipse([6, 3, 10, 7], fill=red)
        d.rectangle([6, 2, 10, 2], fill=white)
    elif m == 4:
        d.ellipse([4, 4, 12, 6], fill=black); d.ellipse([5, 4, 11, 6], fill=red)
    else:
        d.ellipse([7, 2, 9, 8], fill=black); d.ellipse([8, 3, 8, 7], fill=red)
    return im


EYE_L = (103, 106)                                        # sprite top-left, screen coords
EYE_R = (144, 106)
MOUTH = (114, 140)


def cut(img, ox, oy, pal):
    out = []
    for y in range(0, img.height, 8):
        for x in range(0, img.width, 8):
            sub = img.crop((x, y, x + 8, y + 8))
            if sub.getbbox() is None:
                continue
            i, a = spr.add(list(sub.getdata()))
            out.append((ox + x, oy + y, i, a | pal))
    return out


eyes_meta = []
for e in range(6):
    eyes_meta.append(cut(eye_img(e, 0), EYE_L[0], EYE_L[1], 0) + cut(eye_img(e, 1), EYE_R[0], EYE_R[1], 0))
mouth_meta = [cut(mouth_img(m), MOUTH[0], MOUTH[1], 1) for m in range(6)]


# ---------------------------------------------------------------- font
def put_center(y, s):
    x = max(0, (32 - len(s)) // 2)
    for i, ch in enumerate(s):
        if ch in FONT:
            nt[y][x + i] = FONT[ch]


put_center(1, "ROMEO AND CINDERELLA")
put_center(3, "HATSUNE MIKU  -  FCSONG1")
LYRICS = ["NEE WATASHI NO KOI WO", "ROMEO TO CINDERELLA", "KIRA KIRA NO ENSOU",
          "UTATTE MIRU YO MIKU", "YUME NO NAKA DE ODORU", "ARIGATOU SOSHITE MATA"]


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


# ---------------------------------------------------------------- music notes
def note_sprite(kind):
    im = Image.new('P', (8, 8), 0)
    d = ImageDraw.Draw(im)
    if kind == 0:
        d.ellipse([0, 4, 4, 7], fill=2); d.line([3, 5, 3, 1], fill=1)
        d.line([4, 5, 4, 1], fill=2); d.line([4, 1, 6, 2], fill=2)
    elif kind == 1:
        d.ellipse([0, 4, 3, 7], fill=2); d.ellipse([4, 3, 7, 6], fill=2)
        d.line([3, 5, 3, 1], fill=2); d.line([7, 4, 7, 0], fill=2)
        d.rectangle([3, 0, 7, 2], fill=3)
    elif kind == 2:
        d.line([3, 0, 3, 7], fill=3); d.line([0, 3, 7, 3], fill=2); d.point((3, 3), fill=3)
    else:
        d.ellipse([1, 1, 4, 4], fill=2); d.ellipse([3, 1, 6, 4], fill=2)
        d.polygon([(1, 3), (7, 3), (4, 7)], fill=2)
    return im


NOTE_TILES = []
for k in range(4):
    sub = note_sprite(k)
    NOTE_TILES.append(spr.add(list(sub.getdata()))[0])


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
        data += [y - 1, i, a, x]          # OAM y is screen y - 1
    bytes_(label, data + [0x80])


for i, m in enumerate(eyes_meta):
    meta('eyes%d' % i, m)
for i, m in enumerate(mouth_meta):
    meta('mouth%d' % i, m)
bytes_('nt_stage', sum(nt, []) + attr)
bytes_('note_tiles', NOTE_TILES)
for i, row in enumerate(lyric_rows()):
    bytes_('lyric%d' % i, row)
bytes_('pal_anim', [v for val in (0x21, 0x2C, 0x31, 0x30)
                    for v in (BG_PAL[0][0], BG_PAL[0][1], val, BG_PAL[0][3])])
asm.append('.segment "RODATA"')
bytes_('pal_spr', sum(SPR_PAL, []))
bytes_('pal_bg', sum(BG_PAL, []))
(BUILD / 'data.inc').write_text('\n'.join(asm) + '\n')

# ---------------------------------------------------------------- preview
prev = Image.new('RGB', (W, H))
px = prev.load()
for y in range(H):
    for x in range(W):
        b = (y // 32) * 8 + (x // 32)
        q = ((y % 32) // 16) * 2 + ((x % 32) // 16)
        p = BG_PAL[(attr[b] >> (q * 2)) & 3]
        px[x, y] = rgb(p[SCENE.getpixel((x, y))])


def blit(canvas, m, pal):
    for (x, y, i, a) in m:
        t = spr.tiles[i]
        fx, fy = a & 0x40, a & 0x80
        for yy in range(8):
            for xx in range(8):
                v = t[(7 - yy if fy else yy) * 8 + (7 - xx if fx else xx)]
                if v and 0 <= x + xx < W and 0 <= y + yy < H:
                    canvas.putpixel((x + xx, y + yy), rgb(pal[v]))


blit(prev, eyes_meta[0], SPR_PAL[0])
blit(prev, mouth_meta[0], SPR_PAL[1])
prev.resize((W * 2, H * 2), Image.NEAREST).save(PREVIEW / 'preview.png')

sheet = Image.new('RGB', (6 * 44, 2 * 24), (12, 12, 18))
for e in range(6):
    blit(sheet, eyes_meta[e], SPR_PAL[0]) if False else None
    tmp = Image.new('RGB', (W, H), (12, 12, 18))
    blit(tmp, eyes_meta[e], SPR_PAL[0]); blit(tmp, mouth_meta[0], SPR_PAL[1])
    sheet.paste(tmp.crop((102, 84, 154, 122)), (e * 44, 0))
for m in range(6):
    tmp = Image.new('RGB', (W, H), (12, 12, 18))
    blit(tmp, eyes_meta[0], SPR_PAL[0]); blit(tmp, mouth_meta[m], SPR_PAL[1])
    sheet.paste(tmp.crop((102, 84, 154, 122)), (m * 44, 24))
sheet.save(PREVIEW / 'sheet.png')

print('sprite tiles', len(spr.tiles), 'bg tiles', len(bg.tiles), 'merged', len(alias))
