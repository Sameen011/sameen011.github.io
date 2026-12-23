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



# ---- base 立繪 : a complete bust (head, shoulders, torso, twin-tails) ------
def _pick_portrait():
    for name in ('bust_10.png', 'bust_8.png', 'bust_5.png', 'portrait_7.png'):
        p = PREVIEW / name
        if p.exists():
            return p
    raise SystemExit('no source illustration found in art/')


import numpy as np
from PIL import ImageEnhance, ImageFilter

PORTRAIT = _pick_portrait()
PW, PH = 112, 144                    # the complete bust, 7:9 (1/8 of 896x1152)
CW, CH = 128, 160                    # canvas, padded to the 16px attribute grid
OX, OY = (CW - PW) // 2, 0
PX, PY = 64, 32                      # screen position, 16px aligned
PBSW, PBSH = CW // 16, CH // 16

# 1) smooth away the generator's grain, then pull the pink/magenta cast on the
#    skin toward a warm peach so the 3-palette fit stays consistent on the face.
_src = Image.open(PORTRAIT).convert('RGB')
if _src.size != (896, 1152):
    _src = _src.resize((896, 1152), Image.LANCZOS)
_src = _src.filter(ImageFilter.GaussianBlur(3))
_a = np.asarray(_src).astype(float)
_R, _G, _B = _a[..., 0], _a[..., 1], _a[..., 2]
_lum = 0.299 * _R + 0.587 * _G + 0.114 * _B
_skin = (_R > 170) & (_R > _G + 18) & (_R > _B + 5) & (_lum > 120) & (_G < _B + 60)
_tgt = np.array([255.0, 215.0, 175.0])
_scaled = np.clip(_tgt[None, :] * (_lum[_skin][:, None] / np.median(_lum[_skin])), 0, 255)
_a[_skin] = _a[_skin] * 0.25 + _scaled * 0.75
_src = Image.fromarray(np.clip(_a, 0, 255).astype('uint8'))

# 2) fit the complete bust into the 128x160 canvas (x aligned to 16px blocks)
_canvas = Image.new('RGB', (CW, CH), (0, 0, 0))
_b = _src.resize((PW, PH), Image.LANCZOS)
_b = ImageEnhance.Color(_b).enhance(1.12)
_b = ImageEnhance.Contrast(_b).enhance(1.03)
_canvas.paste(_b, (OX, OY))
_rgb = np.asarray(_canvas).astype(float)

# 3) erase the illustration's own eyes + mouth.  An onion-peel fill propagates
#    the neighbouring skin colour inward, so the flat 3-palette fit underneath
#    the eye/mouth sprites stays seamless (no rectangle patch, no leftovers).
ERASE = ((37, 38, 55, 61),        # left eye   (canvas coords, x0,y0,x1,y1)
         (69, 38, 91, 59),        # right eye
         (49, 70, 73, 81))        # mouth
_R, _G, _B = _rgb[..., 0], _rgb[..., 1], _rgb[..., 2]
_sk = (_R > 140) & (_R > _G + 20) & (_R > _B + 10)
_mask = np.zeros((CH, CW), bool)
for (_x0, _y0, _x1, _y1) in ERASE:
    _mask[_y0:_y1, _x0:_x1] = True
_known = (~_mask) & _sk
_unknown = _mask.copy()
for _ in range(60):
    if not _unknown.any():
        break
    _upd = []
    for _y, _x in zip(*np.nonzero(_unknown)):
        _acc = np.zeros(3); _n = 0
        for _dy, _dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            _ny, _nx = _y + _dy, _x + _dx
            if 0 <= _ny < CH and 0 <= _nx < CW and _known[_ny, _nx]:
                _acc += _rgb[_ny, _nx]; _n += 1
        if _n:
            _upd.append((_y, _x, _acc / _n))
    if not _upd:
        break
    for _y, _x, _c in _upd:
        _rgb[_y, _x] = _c
        _known[_y, _x] = True
        _unknown[_y, _x] = False
if _unknown.any():
    _rgb[_unknown] = np.median(_rgb[(~_mask) & _sk], axis=0)

# 4) fade only the bottom rows of the bust into the stage black.
_yy = np.mgrid[0:CH, 0:CW][0]
_wb = np.clip((PH - 1 - (_yy - OY)) / 14.0, 0.0, 1.0)
_wb = _wb * _wb * (3.0 - 2.0 * _wb)
_wb = np.where((_yy >= OY) & (_yy < OY + PH), _wb, 0.0)
_rgb = _rgb * _wb[..., None]

# 5) fit to 3 flat background palettes (4th is the white text/lyric palette).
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
    if PBX <= bx < PBX + PBSW and PBY <= by < PBY + PBSH:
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
# The base 立繪 has its own eyes + mouth erased (flat skin), so the engine draws
# the complete eyes + mouth as sprites on top of the face every frame, aligned
# to where the illustration's real features were.  "Open" is a full anime eye.
SPW, SPH = 24, 24


def eye_img(expr, side):
    im = Image.new('P', (SPW, SPH), 0)
    d = ImageDraw.Draw(im)
    lash, iris, white = 1, 2, 3
    if expr == 0 or (expr == 2 and side == 1):            # open eye (wink keeps right open)
        d.ellipse([3, 4, 20, 20], fill=white)             # sclera
        d.ellipse([6, 5, 17, 20], fill=iris)              # iris
        d.ellipse([8, 8, 15, 19], fill=lash)              # pupil
        d.rectangle([9, 7, 12, 10], fill=white)           # highlight
        d.arc([2, 3, 21, 18], 190, 350, fill=lash, width=2)   # upper lash
        d.line([2, 5, 4, 3], fill=lash, width=1)          # inner corner
        d.line([19, 4, 22, 2], fill=lash, width=1)        # outer lash
        d.arc([4, 6, 19, 21], 30, 150, fill=lash, width=1)    # lower lid
    elif expr == 4:                                       # wide / surprised
        d.ellipse([2, 3, 21, 21], fill=white)
        d.ellipse([6, 4, 17, 21], fill=iris); d.ellipse([8, 7, 15, 20], fill=lash)
        d.rectangle([9, 6, 12, 9], fill=white)
        d.arc([1, 2, 22, 17], 190, 350, fill=lash, width=2)
        d.line([1, 5, 3, 2], fill=lash, width=1); d.line([20, 3, 23, 1], fill=lash, width=1)
    elif expr == 1:                                       # happy ^ ^
        d.arc([3, 6, 20, 18], 200, 340, fill=lash, width=2)
        d.line([3, 10, 1, 9], fill=lash, width=1); d.line([20, 10, 22, 9], fill=lash, width=1)
    elif expr == 5:                                       # relaxed / closed
        d.arc([3, 8, 20, 18], 25, 155, fill=lash, width=2)
        d.line([4, 14, 19, 14], fill=lash, width=1)
    else:                                                 # blink / wink-left: closed
        d.arc([3, 8, 20, 18], 25, 155, fill=lash, width=2)
        d.line([3, 12, 2, 14], fill=lash, width=1); d.line([20, 12, 21, 14], fill=lash, width=1)
    return im


def mouth_img(m):
    im = Image.new('P', (24, 10), 0)
    d = ImageDraw.Draw(im)
    black, red, white = 1, 2, 3
    if m == 0:
        d.arc([3, 1, 20, 9], 20, 160, fill=black, width=1)
    elif m == 1:
        d.ellipse([10, 3, 13, 9], fill=black); d.ellipse([11, 4, 12, 8], fill=red)
    elif m == 2:
        d.ellipse([8, 2, 15, 9], fill=black); d.ellipse([9, 3, 14, 8], fill=red)
    elif m == 3:
        d.ellipse([7, 1, 16, 9], fill=black); d.ellipse([8, 2, 15, 8], fill=red)
        d.rectangle([9, 1, 14, 1], fill=white)
    elif m == 4:
        d.ellipse([5, 4, 18, 8], fill=black); d.ellipse([6, 4, 17, 8], fill=red)
    else:
        d.ellipse([10, 2, 13, 9], fill=black); d.ellipse([11, 3, 12, 8], fill=red)
    return im


EYE_L = (97, 70)                                          # sprite top-left, screen coords
EYE_R = (132, 69)
MOUTH = (112, 102)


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
BASE = prev.copy()                    # portrait with no face sprites yet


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

sheet = Image.new('RGB', (6 * 72, 2 * 72), (12, 12, 18))
FACEBOX = (92, 56, 160, 124)
for e in range(6):
    tmp = BASE.copy()
    blit(tmp, eyes_meta[e], SPR_PAL[0]); blit(tmp, mouth_meta[0], SPR_PAL[1])
    sheet.paste(tmp.crop(FACEBOX), (e * 72, 0))
for m in range(6):
    tmp = BASE.copy()
    blit(tmp, eyes_meta[0], SPR_PAL[0]); blit(tmp, mouth_meta[m], SPR_PAL[1])
    sheet.paste(tmp.crop(FACEBOX), (m * 72, 72))
sheet.save(PREVIEW / 'sheet.png')

print('sprite tiles', len(spr.tiles), 'bg tiles', len(bg.tiles), 'merged', len(alias))
