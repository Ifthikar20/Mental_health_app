"""Procedural stand-in footage frames for the GoodSolace mockups.

These are synthetic scene stills (no photographs, no people). Each one stands in
for a frame of slow ambient footage that the product would license or shoot.
Outputs: soft-focus stills for cards and posters, plus a contact sheet.
"""
import os
import numpy as np
from PIL import Image, ImageFilter

W, H = 960, 540
OUT = os.path.dirname(os.path.abspath(__file__))
X = (np.arange(W)[None, :] / W).astype(np.float32) * np.ones((H, 1), np.float32)
Y = (np.arange(H)[:, None] / H).astype(np.float32) * np.ones((1, W), np.float32)


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255


def lin(h):
    return np.power(hexrgb(h), 2.2)


def vgrad(stops):
    ys = np.array([s[0] for s in stops])
    cols = np.array([lin(s[1]) for s in stops])
    y = np.linspace(0, 1, H)
    col = np.stack([np.interp(y, ys, cols[:, k]) for k in range(3)], axis=1)
    return np.repeat(col[:, None, :], W, axis=1).astype(np.float32)


def noise(seed, sx, sy, octaves=4, persistence=0.5):
    r = np.random.default_rng(seed)
    total = np.zeros((H, W), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        gx = max(2, int(round(sx * 2 ** o)))
        gy = max(2, int(round(sy * 2 ** o)))
        g = (r.random((gy, gx)) * 255).astype(np.uint8)
        im = Image.fromarray(g).resize((W, H), Image.BICUBIC)
        total += amp * np.asarray(im, dtype=np.float32) / 255
        norm += amp
        amp *= persistence
    n = total / norm
    lo, hi = np.percentile(n, 1), np.percentile(n, 99)
    return np.clip((n - lo) / (hi - lo), 0, 1)


def blob(cx, cy, sx, sy):
    return np.exp(-(((X - cx) / sx) ** 2 + ((Y - cy) / sy) ** 2) / 2).astype(np.float32)


def disc(cx, cy, r, soft=0.25):
    d = np.hypot((X - cx), (Y - cy) * H / W) / r
    return np.clip((1 - d) / soft, 0, 1).astype(np.float32)


def ridge(seed, base, amp, cells=6, octaves=4):
    r = np.random.default_rng(seed)
    x = np.linspace(0, 1, W)
    y = np.zeros(W)
    a, norm = 1.0, 0.0
    for o in range(octaves):
        n = cells * 2 ** o + 1
        y += a * np.interp(x, np.linspace(0, 1, n), r.random(n))
        norm += a
        a *= 0.5
    y = y / norm
    return (base - amp * (y - 0.5) * 2).astype(np.float32)


def below(ridge_y, soft=0.004):
    return np.clip((Y - ridge_y[None, :]) / soft, 0, 1).astype(np.float32)


def mix(a, col, m):
    c = lin(col)[None, None, :] if isinstance(col, str) else col
    return a * (1 - m[..., None]) + c * m[..., None]


def add(a, col, m):
    return a + lin(col)[None, None, :] * m[..., None]


def ember_dusk():
    hz = 0.60
    img = vgrad([(0, '#121630'), (0.22, '#28244a'), (0.40, '#5e3b5c'), (0.50, '#b3604f'),
                 (0.57, '#eda463'), (hz, '#f7c27e'), (1, '#f7c27e')])
    c = noise(11, 2.5, 9, 5)
    cm = np.clip((c - 0.5) * 3.2, 0, 1)
    img = mix(img, '#33264a', cm * np.exp(-((Y - 0.30) / 0.15) ** 2) * 0.75)
    img = add(img, '#ff9a5e', cm * np.exp(-((Y - 0.46) / 0.06) ** 2) * 0.30)
    img = add(img, '#ffd595', blob(0.66, 0.585, 0.045, 0.04) * 1.2)
    img = add(img, '#ff8f4f', blob(0.66, 0.585, 0.26, 0.14) * 0.32)
    r1 = ridge(21, 0.585, 0.022, 5)
    img = mix(img, '#2b2138', below(r1) * (Y < hz + 0.004))
    rows = np.arange(H)
    hy = int(hz * H)
    src = np.clip(hy - (rows - hy) * 0.85, 0, hy - 1).astype(int)
    refl = img[src]
    rip = noise(31, 1.5, 70, 3)
    refl = refl * (0.50 + 0.30 * rip[..., None]) + lin('#101830')[None, None, :] * 0.10
    wm = (Y > hz).astype(np.float32)
    img = img * (1 - wm[..., None]) + refl * wm[..., None]
    glit = blob(0.66, 0.80, 0.035, 0.22) * np.clip((rip - 0.5) * 4, 0, 1) * wm
    img = add(img, '#ffc988', glit * 0.9)
    return img


def deep_water():
    img = vgrad([(0, '#3d9fbb'), (0.12, '#1a6c8e'), (0.5, '#0b3f5e'), (1, '#041a2c')])
    n = noise(12, 8, 1.0, 2)
    sh = np.zeros_like(n)
    for y in range(H):
        sh[y] = np.roll(n[y], int((y / H) * W * 0.10))
    sh = np.asarray(Image.fromarray((sh * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(14)), dtype=np.float32) / 255
    shafts = np.clip((sh - 0.42) * 1.9, 0, 1) ** 1.6 * np.exp(-(Y / 0.42))
    img = add(img, '#9fe3ee', shafts * 0.42)
    surf = noise(13, 5, 18, 3)
    surf = np.asarray(Image.fromarray((surf * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), dtype=np.float32) / 255
    img = add(img, '#dffbff', np.clip((surf - 0.45) * 2.4, 0, 1) * np.exp(-(Y / 0.07)) * 0.7)
    return img


def violet_hour():
    img = vgrad([(0, '#0e0f2e'), (0.32, '#27215c'), (0.58, '#573d84'), (0.76, '#94669a'),
                 (0.87, '#d4a199'), (1, '#e8c2a5')])
    c = noise(5, 2.2, 8, 5)
    cm = np.clip((c - 0.47) * 3.4, 0, 1) * np.exp(-((Y - 0.48) / 0.26) ** 2)
    img = mix(img, '#1a1842', cm * 0.8)
    c2 = noise(6, 2.2, 8, 5)
    img = add(img, '#e58fa5', np.clip((c2 - 0.55) * 3, 0, 1) * np.exp(-((Y - 0.72) / 0.09) ** 2) * 0.28)
    img = add(img, '#f6f0ff', disc(0.74, 0.20, 0.016) * 2.2)
    img = add(img, '#b6a2ff', blob(0.74, 0.20, 0.07, 0.12) * 0.22)
    r = ridge(77, 0.905, 0.03, 14, 5)
    img = mix(img, '#0a0919', below(r, 0.003))
    return img


def moss_light():
    img = vgrad([(0, '#2c4d30'), (0.45, '#1c3524'), (1, '#0b1810')])
    n = noise(21, 7, 5, 5)
    img = mix(img, '#4c7a40', np.clip((n - 0.5) * 2.2, 0, 1) * 0.55 * (1 - Y))
    rr = np.random.default_rng(22)
    tm = np.zeros((H, W), np.float32)
    for _ in range(9):
        cx, wd = rr.random(), 0.008 + rr.random() * 0.02
        band = np.exp(-(((X - cx) / wd) ** 4))
        tm = np.maximum(tm, band * (0.6 + 0.4 * rr.random()))
    img = mix(img, '#08120b', tm * 0.85)
    img = add(img, '#eef4a6', blob(0.74, 0.10, 0.15, 0.20) * 0.6)
    for _ in range(46):
        x, y, s = 0.42 + rr.random() * 0.55, rr.random() * 0.55, 0.010 + rr.random() * 0.022
        img = add(img, '#dff0a0', disc(x, y, s, 0.35) * (0.05 + 0.12 * rr.random()))
    return img


def dawn():
    img = vgrad([(0, '#a9bcd6'), (0.32, '#e3cdc6'), (0.52, '#f6d8b6'), (1, '#f2e1ce')])
    img = add(img, '#fff0cc', blob(0.30, 0.50, 0.16, 0.11) * 0.5)
    for base, amp, col, cells, seed in [(0.52, 0.045, '#a3b3c7', 5, 41), (0.63, 0.055, '#8196af', 6, 42),
                                        (0.74, 0.065, '#5f7794', 7, 43), (0.87, 0.075, '#3d5571', 8, 44)]:
        r = ridge(seed, base, amp, cells)
        m = below(r, 0.004)
        depth = np.clip((Y - r[None, :]) / 0.16, 0, 1)
        layer = lin(col)[None, None, :] * (1 - depth[..., None] * 0.55) + lin('#ece4dc')[None, None, :] * (depth[..., None] * 0.55)
        img = img * (1 - m[..., None]) + layer * m[..., None]
    return img


def night_field():
    img = vgrad([(0, '#060a1b'), (0.5, '#0f1938'), (0.72, '#1e3257'), (0.80, '#3a5672'), (1, '#3a5672')])
    rr = np.random.default_rng(61)
    for _ in range(170):
        x, y = rr.random(), rr.random() * 0.7
        img = add(img, '#ffffff', disc(x, y, 0.0016 + rr.random() * 0.0014, 0.6) * (0.5 + rr.random()))
    img = add(img, '#f5f2e6', disc(0.23, 0.25, 0.03) * 1.8)
    img = add(img, '#8ea6da', blob(0.23, 0.25, 0.09, 0.15) * 0.3)
    r = ridge(62, 0.80, 0.022, 10, 5)
    img = mix(img, '#050912', below(r, 0.003))
    img = add(img, '#6f88aa', np.exp(-((Y - 0.815) / 0.025) ** 2) * 0.10)
    return img


def clay_sun():
    img = vgrad([(0, '#b96a4b'), (1, '#8c4835')])
    n = noise(71, 5, 4, 4)
    img = img * (0.88 + 0.24 * n[..., None])
    u = (X - 0.30) - (Y - 0.2) * 0.32
    quad = ((u > 0) & (u < 0.40) & (Y > 0.16) & (Y < 0.84)).astype(np.float32)
    bars = ((np.abs(u - 0.20) < 0.009) | (np.abs(Y - 0.50) < 0.014)).astype(np.float32)
    light = quad * (1 - bars)
    leaves = noise(72, 8, 6, 3)
    light = light * (1 - 0.75 * np.clip((leaves - 0.52) * 5, 0, 1))
    light = np.asarray(Image.fromarray((light * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), dtype=np.float32) / 255
    img = add(img, '#ffdca6', light * 0.6)
    return img


def fog():
    img = vgrad([(0, '#ccd5db'), (1, '#b3bfc8')])
    for base, col, seed, amp, count in [(0.46, '#b5c1ca', 81, 0.030, 150), (0.59, '#93a2ae', 82, 0.050, 100),
                                        (0.73, '#6a7b88', 83, 0.075, 90), (0.90, '#3e4d59', 84, 0.110, 80)]:
        rr = np.random.default_rng(seed)
        top = ridge(seed, base, amp * 0.5, 5, 3)
        xs = np.arange(W) / W
        trees = np.zeros(W, np.float32)
        for _ in range(count):
            x0, hw, ht = rr.random(), amp * (0.10 + rr.random() * 0.14), amp * (0.5 + rr.random() * 1.1)
            trees = np.maximum(trees, ht * np.clip(1 - np.abs(xs - x0) / hw, 0, 1))
        r = top - trees
        m = below(r, 0.003)
        depth = np.clip((Y - top[None, :]) / 0.20, 0, 1)
        layer = lin(col)[None, None, :] * (1 - depth[..., None] * 0.5) + lin('#ccd5db')[None, None, :] * (depth[..., None] * 0.5)
        img = img * (1 - m[..., None]) + layer * m[..., None]
    return img


def sea_glass():
    from scipy.ndimage import map_coordinates
    img = vgrad([(0, '#48bdb4'), (1, '#1c7c85')])
    s = noise(93, 3, 2, 3)
    img = img * (0.84 + 0.32 * s[..., None])
    wx, wy = noise(94, 4, 3, 3), noise(95, 4, 3, 3)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    def warped(n, k):
        return map_coordinates(n, [np.clip(yy + (wy - 0.5) * k, 0, H - 1), np.clip(xx + (wx - 0.5) * k, 0, W - 1)], order=1)
    ca = (1 - np.abs(warped(noise(91, 7, 5, 3), 90) - 0.5) * 2) ** 9
    cb = (1 - np.abs(warped(noise(92, 11, 8, 3), 60) - 0.5) * 2) ** 12
    c = np.asarray(Image.fromarray((np.clip(ca * 0.7 + cb * 0.5, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255
    img = add(img, '#dcfff3', c * 0.42)
    return img


def plum():
    img = vgrad([(0, '#150c23'), (0.38, '#371b43'), (0.66, '#76385f'), (0.80, '#b46578'), (0.89, '#dd9d88'), (1, '#dd9d88')])
    st = noise(8, 1.8, 13, 4)
    img = mix(img, '#28133a', np.clip((st - 0.52) * 3, 0, 1) * np.exp(-((Y - 0.55) / 0.2) ** 2) * 0.65)
    r1 = ridge(3, 0.87, 0.028, 4)
    img = mix(img, '#1a0f25', below(r1))
    rr = np.random.default_rng(9)
    for _ in range(70):
        x, y, s = rr.random(), 0.90 + rr.random() * 0.085, 0.0035 + rr.random() * 0.005
        img = add(img, '#ffd08c' if rr.random() < 0.8 else '#c3d4ff', disc(x, y, s, 0.6) * (0.5 + rr.random()))
    return img


SCENES = [('01-ember-dusk', ember_dusk), ('02-deep-water', deep_water), ('03-violet-hour', violet_hour),
          ('04-moss-light', moss_light), ('05-dawn', dawn), ('06-night-field', night_field),
          ('07-clay-sun', clay_sun), ('08-fog', fog), ('09-sea-glass', sea_glass), ('10-plum', plum)]


def to_image(arr):
    a = np.power(np.clip(arr, 0, 1), 1 / 2.2)
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8), 'RGB')


def main():
    sheet = Image.new('RGB', (5 * 384 + 6 * 12, 4 * 216 + 5 * 12), (24, 26, 34))
    for i, (name, fn) in enumerate(SCENES):
        im = to_image(fn())
        sharp = im.filter(ImageFilter.GaussianBlur(1.2))
        soft = im.filter(ImageFilter.GaussianBlur(9))
        sharp.save(os.path.join(OUT, f'frame-{name}.png'))
        sharp.save(os.path.join(OUT, f'frame-{name}.jpg'), quality=88, optimize=True)
        soft.resize((640, 360), Image.LANCZOS).save(os.path.join(OUT, f'still-{name}.jpg'), quality=86, optimize=True)
        col, row = i % 5, i // 5
        sheet.paste(sharp.resize((384, 216), Image.LANCZOS), (12 + col * 396, 12 + row * 2 * 228))
        sheet.paste(soft.resize((384, 216), Image.LANCZOS), (12 + col * 396, 12 + (row * 2 + 1) * 228))
    sheet.save(os.path.join(OUT, 'contact.png'))
    for f in sorted(os.listdir(OUT)):
        if f.startswith('still-'):
            print(f, os.path.getsize(os.path.join(OUT, f)))


if __name__ == '__main__':
    main()
