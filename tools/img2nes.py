#!/usr/bin/env python3
"""Illustration -> NES converter (illustration as the 立繪 base).

Adapted (trimmed) from the same OKLab palette-fitting / tile-budgeting converter
used by the FCSF001 project (tools/nesimg.py, GPL-3.0).  An SDXL render is
down-scaled and fitted to the NES master palette with 4 background palettes and
a hard tile budget, so a full-colour picture becomes a Famicom cut-in.
"""
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

# 2C02 palette (Nestopia/FCEUX style RGB)
_P = """
626262 001FB2 2404C8 5200B2 730076 800024 730B00 522800 244400 005700 005C00 005324 003C76 000000 000000 000000
ABABAB 0D57FF 4B30FF 8A13FF BC08D6 D21269 C72E00 9D5400 607B00 209800 00A300 009942 007DB4 000000 000000 000000
FFFFFF 53AEFF 9085FF D365FF FF57FF FF5DCF FF7757 FA9E00 BDC700 7AE700 43F611 26EF7E 2CD5F6 4E4E4E 000000 000000
FFFFFF B6E1FF CED1FF E9C3FF FFBCFF FFBDF4 FFC6C3 FFD59A E9E681 CEF481 B6FB9A A9FAC3 A9F0F4 B8B8B8 000000 000000
""".split()
RGB = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in _P], dtype=np.float64)
USABLE = [c for c in range(64) if (c & 0x0F) < 0x0D] + [0x0F, 0x2D, 0x3D]
USABLE.remove(0x20)
BLACK = 0x0F


def oklab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    l = 0.4122214708 * c[..., 0] + 0.5363325363 * c[..., 1] + 0.0514459929 * c[..., 2]
    m = 0.2119034982 * c[..., 0] + 0.6806995451 * c[..., 1] + 0.1073969566 * c[..., 2]
    s = 0.0883024619 * c[..., 0] + 0.2817188376 * c[..., 1] + 0.6299787005 * c[..., 2]
    l, m, s = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack([0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
                     1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
                     0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s], -1)


CUSE = np.array(USABLE)
CLAB = oklab(RGB[CUSE])
WEIGHT = np.array([1.0, 1.35, 1.35])
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16 - 0.5


def dist_table(lab):
    d = lab[..., None, :] - CLAB
    return (d * d * WEIGHT).sum(-1)


def _best_palette(D, weights, bg, iters=3):
    bgd = D[:, bg]
    pal, cur = [], bgd.copy()
    for _ in range(3):
        cost = (np.minimum(cur[:, None], D) * weights[:, None]).sum(0)
        c = int(np.argmin(cost))
        pal.append(c)
        cur = np.minimum(cur, D[:, c])
    for _ in range(iters):
        changed = False
        for k in range(3):
            other = bgd.copy()
            for j in range(3):
                if j != k:
                    other = np.minimum(other, D[:, pal[j]])
            cost = (np.minimum(other[:, None], D) * weights[:, None]).sum(0)
            c = int(np.argmin(cost))
            if cost[c] < cost[pal[k]] - 1e-9:
                pal[k], changed = c, True
        if not changed:
            break
    return pal


def quantize(rgb, block=16, npal=4, bg=BLACK, dither=0.0, seed=0, fixed=None, tries=4, yoff=0):
    best = None
    lab = oklab(rgb)
    for t in range(tries):
        out = _quantize(rgb, block, npal, bg, dither, seed + t * 7, fixed, yoff)
        shown = render(out[0], out[1], out[2], block)
        d = ((oklab(shown.astype(float)) - lab) ** 2 * WEIGHT).sum(-1)
        score = d.sum() + 3 * np.sort(d.ravel())[-d.size // 20:].sum()
        if best is None or score < best[0]:
            best = (score, out)
    return best[1]


def _quantize(rgb, block, npal, bg, dither, seed, fixed, yoff):
    fixed = fixed or {}
    H, W = rgb.shape[:2]
    lab = oklab(rgb)
    bgi = list(CUSE).index(bg)
    fx = {p: [list(CUSE).index(c) for c in v] for p, v in fixed.items()}
    D = dist_table(lab)
    bh = bw = block
    by, bx = H // bh, W // bw
    Db = D.reshape(by, bh, bx, bw, -1).transpose(0, 2, 1, 3, 4).reshape(by * bx, bh * bw, -1)
    means = lab.reshape(by, bh, bx, bw, 3).mean((1, 3)).reshape(by * bx, 3)
    rng = np.random.default_rng(seed)
    cent = [means[rng.integers(len(means))]]
    for _ in range(npal - 1):
        dd = np.min([((means - c) ** 2).sum(1) for c in cent], 0)
        cent.append(means[int(np.argmax(dd * rng.uniform(0.6, 1.0, len(dd))))])
    cent = np.array(cent)
    for _ in range(8):
        a = np.argmin(((means[:, None] - cent[None]) ** 2).sum(-1), 1)
        for k in range(npal):
            if (a == k).any():
                cent[k] = means[a == k].mean(0)
    pals = [None] * npal
    errs = None
    for it in range(10):
        for k in range(npal):
            if k in fx:
                pals[k] = fx[k]
                continue
            sel = np.nonzero(a == k)[0]
            if len(sel) == 0:
                sel = np.argsort(errs)[-max(4, by * bx // 20):] if errs is not None else np.arange(by * bx)
            pals[k] = _best_palette(Db[sel].reshape(-1, len(CUSE)), np.ones(len(sel) * bh * bw), bgi)
        E = np.stack([np.minimum(Db[..., pals[k]].min(-1), Db[..., bgi]).sum(1) for k in range(npal)], 1)
        na = np.argmin(E, 1)
        errs = E[np.arange(len(na)), na]
        if it > 2 and np.array_equal(na, a):
            a = na
            break
        a = na
    palmap = a.reshape(by, bx)
    idx = np.zeros((H, W), np.uint8)
    for y in range(by):
        for x in range(bx):
            cols = [bgi] + pals[palmap[y, x]]
            sl = np.s_[y * bh:(y + 1) * bh, x * bw:(x + 1) * bw]
            d = D[sl][..., cols]
            order = np.argsort(d, -1)
            best = order[..., 0]
            if dither:
                c = CLAB[cols]
                p = lab[sl]
                i0, i1 = order[..., 0], order[..., 1]
                a0, a1 = c[i0], c[i1]
                v = a1 - a0
                t = np.clip(((p - a0) * v).sum(-1) / ((v * v).sum(-1) + 1e-9), 0, 1)
                close = np.abs(a0[..., 0] - a1[..., 0]) < dither
                yy, xx = np.mgrid[sl[0].start + yoff:sl[0].stop + yoff, sl[1]]
                pick = (t > 0.5 + BAYER[yy % 4, xx % 4] * 0.6) & close
                best = np.where(pick, i1, i0)
            idx[sl] = best
    out = [[int(CUSE[c]) for c in [bgi] + pals[k]] for k in range(npal)]
    return idx, palmap, out


def render(idx, palmap, pals, block=16):
    full = np.kron(palmap, np.ones((block, block), int))[:idx.shape[0], :idx.shape[1]]
    lut = np.array([[RGB[c] for c in p] for p in pals])
    return lut[full, idx].astype(np.uint8)


def tiles_of(idx):
    H, W = idx.shape
    return idx.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)


def limit_tiles(tiles, pal_rgb, limit):
    keys, ref, uniq = {}, np.zeros(len(tiles), int), []
    for i, t in enumerate(tiles):
        k = t.tobytes()
        if k not in keys:
            keys[k] = len(uniq)
            uniq.append(t)
        ref[i] = keys[k]
    uniq = np.array(uniq)
    if len(uniq) <= limit:
        return uniq, ref
    n = len(uniq)
    avg, cnt = np.zeros((n, 4, 3)), np.zeros(n)
    for i, r in enumerate(ref):
        avg[r] += pal_rgb[i]
        cnt[r] += 1
    avg /= cnt[:, None, None]
    look = np.array([oklab(avg[i])[uniq[i]] for i in range(n)])
    soft = look.copy()
    soft[:, 1:-1] = (look[:, :-2] + 2 * look[:, 1:-1] + look[:, 2:]) / 4
    feat = np.concatenate([look.reshape(n, -1), soft.reshape(n, -1) * 1.5], 1).astype(np.float32)
    order = np.argsort(-cnt)
    sq = (feat ** 2).sum(1)
    chosen = [order[0]]
    mind = ((feat - feat[order[0]]) ** 2).sum(1)
    while len(chosen) < limit:
        j = int(np.argmax(mind * np.sqrt(cnt)))
        chosen.append(j)
        mind = np.minimum(mind, ((feat - feat[j]) ** 2).sum(1))
    cent = feat[chosen].copy()
    for _ in range(12):
        dd = sq[:, None] - 2 * feat @ cent.T + (cent ** 2).sum(1)[None]
        a = np.argmin(dd, 1)
        for k in range(limit):
            m = a == k
            if m.any():
                cent[k] = (feat[m] * cnt[m, None]).sum(0) / cnt[m].sum()
    dd = sq[:, None] - 2 * feat @ cent.T + (cent ** 2).sum(1)[None]
    med = np.unique(np.argmin(dd, 0))
    d2 = sq[:, None] - 2 * feat @ feat[med].T + sq[med][None]
    a = np.argmin(d2, 1)
    return uniq[med], a[ref]


def tile8(a):
    a = np.asarray(a, dtype=np.uint8)
    return bytes(np.packbits(a & 1, axis=1)[:, 0]) + bytes(np.packbits(a >> 1, axis=1)[:, 0])


def load_bust(path, size):
    """crop the upper-body/face area to a square and downscale."""
    im = Image.open(path).convert('RGB')
    W, H = im.size
    cw, ch = int(W * 0.70), int(H * 0.62)
    x0 = (W - cw) // 2
    y0 = int(H * 0.02)
    im = im.crop((x0, y0, x0 + cw, y0 + ch))
    im = im.resize((size, size), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(1.15)
    im = ImageEnhance.Contrast(im).enhance(1.06)
    return np.asarray(im, float)
