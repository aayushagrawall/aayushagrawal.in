"""The builder's room's own pictures: pegboard, whiteboard, notebook and rug for the bake, and the
view from the window (Bangalore: rain trees, rooftop water tanks, the metro) for the site.

  python3 scripts/room-blender/builders_textures.py FONT_DIR [name ...]

FONT_DIR holds caveat.ttf (Caveat) and mono.ttf (Space Mono), both SIL OFL, from google/fonts.
"""

import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, 'textures')
WIN = os.path.join(HERE, '..', '..', 'static', 'textures', 'builders-room')
FD = sys.argv[1]


def F(name, size):
    return ImageFont.truetype(os.path.join(FD, name + '.ttf'), size)


rng = np.random.default_rng(4)
R = random.Random(11)


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def grain(im, a):
    n = rng.normal(0, a, (im.height, im.width, 1))
    return Image.fromarray(np.uint8(np.clip(np.asarray(im.convert('RGB'), float) + n, 0, 255)))


def window(mood):
    W, H = 1200, 1500
    r = random.Random(5)
    pal = {
        'night': dict(
            sky=['#0a1230', '#1b2550', '#3a3560'],
            far='#1a2142',
            mid='#131831',
            near='#0c1022',
            tree='#0a1518',
            tree2='#10211f',
            lit=0.42,
            tank='#07090f',
        ),
        'sunset': dict(
            sky=['#3f3a66', '#b8586a', '#f3a45f'],
            far='#6d4a63',
            mid='#7d4f57',
            near='#5a3440',
            tree='#1f3026',
            tree2='#4a4a2c',
            lit=0.22,
            tank='#1a1518',
        ),
        'day': dict(
            sky=['#4f9fe0', '#9fd0f0', '#e6f1ee'],
            far='#a9bccb',
            mid='#d9c9b2',
            near='#c98f6e',
            tree='#2f6b35',
            tree2='#4b8a3f',
            lit=0,
            tank='#22252b',
        ),
    }[mood]
    im = Image.new('RGB', (W, H))
    d = ImageDraw.Draw(im)
    sk = [hexc(x) for x in pal['sky']]
    for y in range(H):
        t = y / (H * 0.72)
        c = lerp(sk[0], sk[1], min(1, t * 2)) if t < 0.5 else lerp(sk[1], sk[2], min(1, (t - 0.5) * 2))
        d.line([0, y, W, y], fill=c)
    if mood == 'night':
        for _ in range(120):
            x, y = r.randrange(W), r.randrange(int(H * 0.45))
            s = r.choice([1, 1, 2])
            d.ellipse([x, y, x + s, y + s], fill=(200, 205, 230))
        g = Image.new('RGB', (W, H))
        gd = ImageDraw.Draw(g)
        gd.ellipse([800, 150, 1040, 390], fill=(90, 95, 130))
        im = Image.fromarray(np.uint8(np.clip(np.asarray(im, int) + np.asarray(g.filter(ImageFilter.GaussianBlur(70)), int), 0, 255)))
        d = ImageDraw.Draw(im)
        d.ellipse([862, 212, 978, 328], fill=(240, 236, 214))
        for x, y, q in ((900, 250, 14), (935, 285, 18), (920, 232, 8)):
            d.ellipse([x - q, y - q, x + q, y + q], fill=(222, 216, 194))
    else:
        if mood == 'sunset':
            g = Image.new('RGB', (W, H))
            gd = ImageDraw.Draw(g)
            gd.ellipse([250, 560, 650, 960], fill=(120, 70, 20))
            im = Image.fromarray(np.uint8(np.clip(np.asarray(im, int) + np.asarray(g.filter(ImageFilter.GaussianBlur(110)), int), 0, 255)))
            ImageDraw.Draw(im).ellipse([395, 690, 505, 800], fill=(255, 226, 160))
        c = Image.new('L', (W, H))
        cd = ImageDraw.Draw(c)
        for cx, cy in ((260, 260), (900, 170), (1010, 430)):
            for k in range(14):
                a = r.uniform(-150, 150)
                q = r.uniform(30, 78) * (1 - abs(a) / 260)
                cd.ellipse([cx + a - q * 1.3, cy - q + r.uniform(-12, 18), cx + a + q * 1.3, cy + q * 0.6], fill=225)
        im.paste((255, 255, 255) if mood == 'day' else (226, 140, 130), mask=c.filter(ImageFilter.GaussianBlur(13)))
        d = ImageDraw.Draw(im)

    def block(x, w, top, base, col, cell, lit, tank):
        d.rectangle([x, top, x + w, base], fill=col)
        d.rectangle([x - 5, top - 9, x + w + 5, top], fill=lerp(col, (0, 0, 0), 0.18))
        for wy in range(top + 22, base - 18, int(cell * 1.5)):
            for wx in range(x + 14, x + w - cell, int(cell * 1.6)):
                on = r.random() < lit
                f = (
                    r.choice([(255, 206, 120), (255, 228, 170), (190, 215, 255)])
                    if on
                    else (lerp(col, (0, 0, 0), 0.35) if mood != 'day' else lerp(col, (40, 60, 80), 0.55))
                )
                d.rectangle([wx, wy, wx + int(cell * 0.8), wy + cell], fill=f)
        if tank:
            tx = x + int(w * 0.25)
            d.line([tx + 4, top - 26, tx + 4, top - 8], fill=hexc(pal['tank']), width=4)
            d.line([tx + 46, top - 26, tx + 46, top - 8], fill=hexc(pal['tank']), width=4)
            d.rounded_rectangle([tx - 2, top - 78, tx + 52, top - 24], 8, fill=hexc(pal['tank']))
            d.ellipse([tx + 14, top - 86, tx + 36, top - 72], fill=hexc(pal['tank']))
            for q in range(3):
                d.line([tx, top - 64 + q * 13, tx + 50, top - 64 + q * 13], fill=lerp(hexc(pal['tank']), (255, 255, 255), 0.12), width=2)

    x = -20
    while x < W:
        w = r.randint(70, 120)
        block(x, w, r.randint(690, 830), 1250, hexc(pal['far']), 12, pal['lit'] * 0.7, False)
        x += w + r.randint(0, 14)
    x = -30
    while x < W:
        w = r.randint(150, 230)
        c = lerp(hexc(pal['mid']), {'day': (255, 255, 255), 'sunset': (255, 170, 110), 'night': (60, 60, 110)}[mood], r.uniform(0, 0.25))
        block(x, w, r.randint(850, 970), 1330, c, 20, pal['lit'], True)
        x += w + r.randint(4, 30)
    # elevated metro line
    vy = 1120
    vc = lerp(hexc(pal['far']), (0, 0, 0), 0.1) if mood != 'day' else (176, 178, 178)
    for px in range(60, W, 260):
        d.rectangle([px, vy + 30, px + 34, 1400], fill=lerp(vc, (0, 0, 0), 0.15))
    d.rectangle([0, vy, W, vy + 36], fill=vc)
    for k in range(3):
        a = 470 + k * 170
        d.rounded_rectangle([a, vy - 62, a + 164, vy - 2], 10, fill={'day': (214, 218, 222), 'sunset': (176, 132, 128), 'night': (70, 74, 96)}[mood])
        d.rectangle([a, vy - 22, a + 164, vy - 12], fill=(120, 60, 150))
        for q in range(4):
            d.rectangle([a + 12 + q * 37, vy - 50, a + 38 + q * 37, vy - 28], fill=(255, 226, 160) if mood != 'day' else (60, 80, 95))
    d.rectangle([0, 1385, W, H], fill=lerp(hexc(pal['tree']), (0, 0, 0), 0.25))

    # rain trees: wide flat canopies
    def tree(cx, cy, s, c1, c2):
        d.polygon([(cx - 10 * s, 1500), (cx + 10 * s, 1500), (cx + 5 * s, cy), (cx - 5 * s, cy)], fill=lerp(c1, (40, 25, 15), 0.6))
        for sx in (-1, 1):
            d.line([cx, cy + 70 * s, cx + sx * 90 * s, cy - 5 * s], fill=lerp(c1, (40, 25, 15), 0.6), width=int(9 * s))
        for k in range(170):
            a = r.uniform(0, math.tau)
            q = r.random() ** 0.5
            px = cx + math.cos(a) * q * 190 * s
            py = cy - 20 * s + math.sin(a) * q * 62 * s
            z = r.uniform(13, 30) * s
            c = lerp(c1, c2, max(0, min(1, 0.5 - (py - cy + 20 * s) / (110 * s) + r.uniform(-0.25, 0.25))))
            d.ellipse([px - z, py - z * 0.62, px + z, py + z * 0.62], fill=c)

    t1, t2 = hexc(pal['tree']), hexc(pal['tree2'])
    tree(120, 1290, 1.25, t1, t2)
    tree(1090, 1270, 1.35, t1, t2)
    tree(610, 1370, 1.45, t1, t2)
    # a coconut palm
    px, py = 350, 1010
    d.line([(395, 1500), (372, 1250), (px, py)], fill=lerp(t1, (70, 50, 35), 0.7), width=13)
    for a in range(0, 360, 30):
        ra = math.radians(a)
        pts = [(px + math.cos(ra) * t * 125, py - math.sin(ra) * t * 62 + t * t * 78) for t in [i / 12 for i in range(13)]]
        d.line(pts, fill=lerp(t1, t2, 0.5), width=9)
        for i, (qx, qy) in enumerate(pts[2:]):
            d.line([qx, qy, qx - 7, qy + 26 - i], fill=t1, width=5)
            d.line([qx, qy, qx + 7, qy + 26 - i], fill=lerp(t1, t2, 0.4), width=4)
    im.filter(ImageFilter.GaussianBlur(1.1)).resize((720, 900), Image.LANCZOS).save(os.path.join(WIN, f'window-{mood}.webp'), quality=80, method=6)


def whiteboard():
    W, H = 1680, 1200
    im = Image.new('RGB', (W, H), (205, 208, 208))
    d = ImageDraw.Draw(im)
    for _ in range(26):
        x, y = R.randrange(W), R.randrange(H)
        d.line([x, y, x + R.randint(80, 300), y + R.randint(-20, 20)], fill=(197, 201, 203), width=R.randint(16, 40))
    im = im.filter(ImageFilter.GaussianBlur(8))
    d = ImageDraw.Draw(im)
    ink, red, blue, green = (34, 38, 48), (196, 40, 44), (36, 84, 176), (34, 130, 84)
    cols = [(170, [330, 470, 610, 750]), (420, [260, 390, 520, 650, 780]), (670, [260, 390, 520, 650, 780]), (900, [430, 570])]
    for (xa, A), (xb, B) in zip(cols, cols[1:]):
        for a in A:
            for b in B:
                d.line([xa + 30, a, xb - 30, b], fill=(120, 134, 160) if (a * b) % 3 else (90, 120, 190), width=3)
    for (x, ys), c in zip(cols, (green, blue, blue, red)):
        for y in ys:
            d.ellipse([x - 32, y - 32, x + 32, y + 32], outline=c, width=8, fill=(208, 211, 211))
    f = F('caveat', 84)
    fs = F('caveat', 62)
    d.text((70, 60), 'does it learn yet?', font=F('caveat', 118), fill=ink)
    d.line([72, 186, 690, 178], fill=red, width=7)
    for x, t in ((170, 'in'), (545, 'hidden'), (900, 'out')):
        d.text((x, 858), t, font=f, anchor='mm', fill=ink)
    ox, oy = 1090, 700
    d.line([ox, 250, ox, oy, 1600, oy], fill=ink, width=8)
    pts = [(ox + 18 + i * 4.7, oy - 40 - 370 * math.exp(-i / 22) - R.uniform(-9, 9)) for i in range(100)]
    d.line(pts, fill=red, width=8, joint='curve')
    d.text((1300, 300), 'loss', font=f, fill=red)
    d.text((1420, 740), 'epochs', font=fs, fill=ink)
    y = 850
    for t, done in (('fix the bot', 1), ('train again', 1), ('sleep', 0)):
        d.rectangle([1210, y, 1256, y + 46], outline=ink, width=6)
        if done:
            d.line([1216, y + 22, 1230, y + 40, 1266, y - 10], fill=green, width=9)
        d.text((1290, y - 22), t, font=f, fill=ink)
        y += 92
    d.line([80, 980, 900, 980], fill=(190, 196, 204), width=3)
    x = 90
    for i, t in enumerate(('idea', 'build', 'break', 'fix')):
        d.text((x, 1015), t, font=F('caveat', 92), fill=blue)
        x += int(d.textlength(t, font=F('caveat', 92))) + 22
        if i < 3:
            d.line([x, 1078, x + 62, 1078], fill=blue, width=7)
            d.line([x + 42, 1060, x + 62, 1078, x + 42, 1096], fill=blue, width=7)
            x += 84
    im.save(os.path.join(TEX, 'whiteboard.webp'), quality=88, method=6)


def notebook():
    W, H = 1100, 760
    im = Image.new('RGB', (W, H), (170, 161, 142))
    d = ImageDraw.Draw(im)
    for y in range(70, H, 38):
        d.line([0, y, W, y], fill=(160, 168, 182), width=2)
    for x in (70, W // 2 + 60):
        d.line([x, 0, x, H], fill=(190, 110, 110), width=2)
    for i in range(60):
        d.line([W // 2 - 60 + i, 0, W // 2 - 60 + i, H], fill=lerp((170, 161, 142), (120, 112, 98), i / 60))
        d.line([W // 2 + 60 - i, 0, W // 2 + 60 - i, H], fill=lerp((170, 161, 142), (120, 112, 98), i / 60))
    f = F('caveat', 58)
    ink = (18, 24, 64)
    for i, t in enumerate(('room v3', '- slats + pegboard', '- robot on the desk', '- cat stays')):
        d.text((90, 50 + i * 76), t, font=F('caveat', 70) if i == 0 else f, fill=ink)
    d.rectangle([110, 420, 430, 660], outline=ink, width=4)
    d.rectangle([150, 460, 270, 560], outline=ink, width=4)
    d.line([110, 600, 430, 600], fill=ink, width=4)
    for i, t in enumerate(('def sleep():', '    raise NotImplementedError')):
        d.text((W // 2 + 80, 60 + i * 60), t, font=F('mono', 25), fill=ink)
    for k in range(5):
        d.line([(W // 2 + 90 + q * 8, 330 + k * 60 + 7 * math.sin(q * 0.7 + k)) for q in range(R.randint(26, 46))], fill=ink, width=3)
    im.save(os.path.join(TEX, 'notebook.webp'), quality=88, method=6)


def rug():
    W, H = 1600, 1100
    yy, xx = np.mgrid[0:H, 0:W]
    col = np.zeros((H, W, 3)) + np.array([38, 38, 44.0])
    sq = 170
    ox = (W - sq * 8) / 2
    oy = (H - sq * 5) / 2
    ins = (xx > ox) & (xx < W - ox) & (yy > oy) & (yy < H - oy)
    wob = 1.6 * np.sin(yy * 0.09) + 1.2 * np.sin(xx * 0.11)
    c = (np.floor((xx - ox + wob) / sq) + np.floor((yy - oy + wob) / sq)).astype(int) % 2 == 0
    col[ins & c] = [206, 196, 178]
    col[ins & ~c] = [46, 46, 54]
    e = np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy))
    col[(e > 70) & (e < 86)] = [158, 34, 40]
    weave = 1 + 0.13 * np.sin(xx * 1.05) * np.cos(yy * 0.52) + 0.10 * np.sin(yy * 1.05 + np.floor(xx / 6) * math.pi)
    col *= weave[..., None] * (1 + 0.08 * rng.normal(0, 1, (H, W, 1)))
    n = np.asarray(Image.fromarray(np.uint8(rng.uniform(0, 255, (12, 17)))).resize((W, H), 3), float) / 255
    col *= (0.86 + 0.24 * n)[..., None]
    Image.fromarray(np.uint8(np.clip(col, 0, 255))).filter(ImageFilter.GaussianBlur(0.6)).save(
        os.path.join(TEX, 'rug-woven.webp'), quality=88, method=6
    )


def pegboard():
    W, H = 1500, 1020
    im = Image.new('RGB', (W, H), (214, 205, 186))
    d = ImageDraw.Draw(im)
    for y in range(30, H, 60):
        for x in range(30, W, 60):
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(70, 62, 52))
    grain(im, 4).save(os.path.join(TEX, 'pegboard.webp'), quality=88, method=6)


STEPS = {
    'pegboard': pegboard,
    'whiteboard': whiteboard,
    'notebook': notebook,
    'rug': rug,
    'windows': lambda: [window(m) for m in ('day', 'sunset', 'night')],
}
if __name__ == '__main__':
    os.makedirs(WIN, exist_ok=True)
    for step in sys.argv[2:] or STEPS:
        STEPS[step]()
        print(step)
