#!/usr/bin/env python3
"""MAIDRUN original art: bits (1<->0 flip), bit-counter icon and the three power-up icons.
Replaces the last Kenney sprites. Drawn in code at 4x and downsampled (like make_pcb.py).
Outputs: build_assets/spritesheet_bits.png (1024x128: 7 flip frames + counter icon)
         build_assets/spritesheet_powerups.png (384x128: wifi, firewall, overclock)
         sprites/bits/*.png (individual frames) and sprites/contact_sheet_bits.png
"""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageChops
ROOT = os.environ.get('MAIDRUN_WORK', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'work'))
S = 4; C = 128; T = C * S
OUT = ROOT + '/sprites/bits'; os.makedirs(OUT, exist_ok=True); os.makedirs(ROOT + '/build_assets', exist_ok=True)

AMBER = (255, 194, 58); AMBER_HI = (255, 242, 176); AMBER_CORE = (255, 251, 225); AMBER_DK = (214, 128, 20); OUTL = (46, 20, 2)
GLYPH = {
 '1': ['..#..', '.##..', '#.#..', '..#..', '..#..', '..#..', '#####'],
 '0': ['.###.', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
}
def r(v): return int(round(v * S))
def canvas(): return Image.new('RGBA', (T, T), (0, 0, 0, 0))
def down(im): return im.resize((C, C), Image.LANCZOS)

def glyph_mask(ch, cell, cx, cy):
    rows = GLYPH[ch]; w, h = 5 * cell, 7 * cell
    m = Image.new('L', (T, T), 0); d = ImageDraw.Draw(m)
    x0, y0 = cx - w / 2, cy - h / 2
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c == '#': d.rectangle([r(x0 + i * cell), r(y0 + j * cell), r(x0 + (i + 1) * cell) - 1, r(y0 + (j + 1) * cell) - 1], fill=255)
    return m, (r(x0), r(y0), r(x0 + w), r(y0 + h))

def glow_layer(mask, rad, col, alpha):
    g = mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(r(rad)))
    g = g.point(lambda v: int(v * alpha))
    lay = Image.new('RGBA', (T, T), col + (0,)); lay.putalpha(g); return lay

def solid(mask, col):
    lay = Image.new('RGBA', (T, T), col + (0,)); lay.putalpha(mask); return lay

def digit_frame(ch, sx=1.0, shade=1.0):
    """Full glowing pixel digit, then squashed on X (coin-spin) around the centre."""
    cell = 13
    m, box = glyph_mask(ch, cell, C / 2, C / 2)
    out = canvas()
    out.alpha_composite(glow_layer(m, 9, AMBER, 0.55))
    outline = m.filter(ImageFilter.MaxFilter(r(2.5) * 2 + 1))
    out.alpha_composite(solid(outline, OUTL))
    out.alpha_composite(solid(m, AMBER))
    # inner bright core (eroded) + top highlight per row -> reads as a lit phosphor digit
    core = m.filter(ImageFilter.MinFilter(r(3) * 2 + 1))
    out.alpha_composite(solid(core, AMBER_HI))
    core2 = m.filter(ImageFilter.MinFilter(r(5) * 2 + 1))
    out.alpha_composite(solid(core2, AMBER_CORE))
    # bottom-edge shade for depth
    sh = ImageChops.subtract(m, m.transform(m.size, Image.AFFINE, (1, 0, 0, 0, 1, -r(3))))
    out.alpha_composite(solid(sh, AMBER_DK))
    if shade < 1:
        rgb = out.convert('RGB').point(lambda v: int(v * shade)); a = out.getchannel('A'); out = rgb.convert('RGBA'); out.putalpha(a)
    if sx < 1:
        w = max(1, int(T * sx)); sq = out.resize((w, T), Image.LANCZOS)
        out = canvas(); out.alpha_composite(sq, ((T - w) // 2, 0))
    return down(out)

def edge_frame():
    m = Image.new('L', (T, T), 0); d = ImageDraw.Draw(m)
    d.rounded_rectangle([r(C / 2 - 5), r(C / 2 - 45), r(C / 2 + 5), r(C / 2 + 45)], radius=r(3), fill=255)
    out = canvas()
    out.alpha_composite(glow_layer(m, 10, AMBER, 0.7))
    out.alpha_composite(solid(m.filter(ImageFilter.MaxFilter(r(2) * 2 + 1)), OUTL))
    out.alpha_composite(solid(m, AMBER_HI))
    core = m.filter(ImageFilter.MinFilter(r(3) * 2 + 1)); out.alpha_composite(solid(core, AMBER_CORE))
    return down(out)

def bit_icon():
    """HUD bit-counter icon: a little chip with a lit '1' on it."""
    out = canvas(); d = ImageDraw.Draw(out)
    for k in range(4):
        y = 34 + k * 18
        d.rounded_rectangle([r(8), r(y), r(26), r(y + 9)], radius=r(2), fill=(205, 210, 222), outline=OUTL, width=r(2))
        d.rounded_rectangle([r(102), r(y), r(120), r(y + 9)], radius=r(2), fill=(205, 210, 222), outline=OUTL, width=r(2))
    d.rounded_rectangle([r(20), r(14), r(108), r(114)], radius=r(10), fill=(26, 32, 46), outline=(6, 8, 14), width=r(4))
    d.rounded_rectangle([r(27), r(21), r(101), r(107)], radius=r(7), outline=AMBER_DK, width=r(3))
    m, _ = glyph_mask('1', 10, 64, 64)
    out.alpha_composite(glow_layer(m, 6, AMBER, 0.6)); out.alpha_composite(solid(m, AMBER))
    out.alpha_composite(solid(m.filter(ImageFilter.MinFilter(r(2.5) * 2 + 1)), AMBER_CORE))
    return down(out)

WIFI = (63, 216, 255); WIFI_HI = (214, 248, 255); WIFI_DK = (4, 40, 58)
def icon_wifi():
    out = canvas()
    m = Image.new('L', (T, T), 0); d = ImageDraw.Draw(m)
    cx, cy = 64, 100
    for rad in (34, 58, 82):
        d.arc([r(cx - rad), r(cy - rad), r(cx + rad), r(cy + rad)], 222, 318, fill=255, width=r(13))
    d.ellipse([r(cx - 11), r(cy - 11), r(cx + 11), r(cy + 11)], fill=255)
    # round the arc ends
    import math
    for rad in (34, 58, 82):
        for ang in (222, 318):
            a = math.radians(ang); px, py = cx + math.cos(a) * (rad - 6.5), cy + math.sin(a) * (rad - 6.5)
            d.ellipse([r(px - 6.5), r(py - 6.5), r(px + 6.5), r(py + 6.5)], fill=255)
    out.alpha_composite(glow_layer(m, 7, WIFI, 0.5))
    out.alpha_composite(solid(m.filter(ImageFilter.MaxFilter(r(2.5) * 2 + 1)), WIFI_DK))
    out.alpha_composite(solid(m, WIFI))
    out.alpha_composite(solid(m.filter(ImageFilter.MinFilter(r(3.5) * 2 + 1)), WIFI_HI))
    return down(out)

FIRE_O = (255, 122, 31); FIRE_Y = (255, 210, 63); FIRE_W = (255, 246, 214); BRICK = (184, 68, 42); BRICK_HI = (222, 104, 70); MORTAR = (58, 26, 20)
def icon_firewall():
    out = canvas(); d = ImageDraw.Draw(out)
    # flame (behind the wall top)
    fm = Image.new('L', (T, T), 0); fd = ImageDraw.Draw(fm)
    def flame(dd, cx, base, w, h, fill):
        pts = [(cx, base - h), (cx + w * 0.35, base - h * 0.62), (cx + w * 0.55, base - h * 0.30), (cx + w * 0.5, base), (cx - w * 0.5, base), (cx - w * 0.55, base - h * 0.32), (cx - w * 0.22, base - h * 0.55), (cx - w * 0.12, base - h * 0.80)]
        dd.polygon([(r(x), r(y)) for x, y in pts], fill=fill)
        dd.ellipse([r(cx - w * 0.5), r(base - w * 0.5), r(cx + w * 0.5), r(base + w * 0.5)], fill=fill)
    flame(fd, 64, 68, 76, 62, 255); flame(fd, 36, 70, 34, 34, 255); flame(fd, 94, 70, 36, 38, 255)
    out.alpha_composite(glow_layer(fm, 8, FIRE_O, 0.5))
    out.alpha_composite(solid(fm.filter(ImageFilter.MaxFilter(r(2.5) * 2 + 1)), (70, 18, 4)))
    out.alpha_composite(solid(fm, FIRE_O))
    ym = Image.new('L', (T, T), 0); yd = ImageDraw.Draw(ym); flame(yd, 64, 70, 46, 42, 255); flame(yd, 94, 72, 18, 20, 255); flame(yd, 36, 72, 16, 18, 255)
    out.alpha_composite(solid(ym, FIRE_Y))
    wm = Image.new('L', (T, T), 0); wd = ImageDraw.Draw(wm); flame(wd, 64, 72, 22, 22, 255)
    out.alpha_composite(solid(wm, FIRE_W))
    # brick wall
    d = ImageDraw.Draw(out)
    x0, x1, y0, rowh = 14, 114, 62, 17
    d.rectangle([r(x0 - 2), r(y0 - 2), r(x1 + 2), r(y0 + 3 * rowh + 2)], fill=MORTAR)
    for j in range(3):
        y = y0 + j * rowh; off = 0 if j % 2 == 0 else -16
        x = x0 + off
        while x < x1:
            bx0, bx1 = max(x, x0) + 1.5, min(x + 32, x1) - 1.5
            if bx1 - bx0 > 4:
                d.rectangle([r(bx0), r(y + 1.5), r(bx1), r(y + rowh - 1.5)], fill=BRICK)
                d.rectangle([r(bx0), r(y + 1.5), r(bx1), r(y + 5)], fill=BRICK_HI)
            x += 32
    d.rectangle([r(x0 - 2), r(y0 - 2), r(x1 + 2), r(y0 + 3 * rowh + 2)], outline=(30, 10, 6), width=r(3))
    return down(out)

OC = (182, 255, 59); OC_HI = (236, 255, 196); HEAT = (255, 96, 48)
def icon_overclock():
    out = canvas(); d = ImageDraw.Draw(out)
    bx0, by0, bx1, by1 = 40, 44, 108, 112
    # motion lines (left)
    for k, (y, ln) in enumerate([(58, 26), (78, 34), (98, 22)]):
        d.rounded_rectangle([r(bx0 - 8 - ln), r(y - 3), r(bx0 - 8), r(y + 3)], radius=r(3), fill=OC + (230,), outline=(20, 40, 6), width=r(1.5))
    # pins
    for k in range(4):
        p = by0 + 10 + k * 15
        d.rectangle([r(bx1), r(p), r(bx1 + 9), r(p + 6)], fill=(205, 210, 222), outline=(10, 10, 14), width=r(1.5))
        q = bx0 + 10 + k * 15
        d.rectangle([r(q), r(by1), r(q + 6), r(by1 + 9)], fill=(205, 210, 222), outline=(10, 10, 14), width=r(1.5))
        d.rectangle([r(q), r(by0 - 9), r(q + 6), r(by0)], fill=(205, 210, 222), outline=(10, 10, 14), width=r(1.5))
        d.rectangle([r(bx0 - 9), r(p), r(bx0), r(p + 6)], fill=(205, 210, 222), outline=(10, 10, 14), width=r(1.5))
    d.rounded_rectangle([r(bx0), r(by0), r(bx1), r(by1)], radius=r(6), fill=(32, 38, 50), outline=(6, 8, 12), width=r(3))
    # glowing die with double chevron
    dm = Image.new('L', (T, T), 0); dd = ImageDraw.Draw(dm)
    dd.rounded_rectangle([r(bx0 + 12), r(by0 + 12), r(bx1 - 12), r(by1 - 12)], radius=r(4), fill=255)
    out.alpha_composite(glow_layer(dm, 6, OC, 0.55)); out.alpha_composite(solid(dm, OC))
    d = ImageDraw.Draw(out)
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    for dx in (-9, 5):
        d.line([(r(cx + dx - 5), r(cy - 12)), (r(cx + dx + 6), r(cy)), (r(cx + dx - 5), r(cy + 12))], fill=(18, 44, 8), width=r(5), joint='curve')
    # heat lines (above), wavy
    import math
    for k, x in enumerate((54, 74, 94)):
        pts = [(r(x + math.sin(t / 3.0 + k) * 4), r(34 - t)) for t in range(0, 26)]
        d.line(pts, fill=HEAT + (255,), width=r(4.5), joint='curve')
    return down(out)

FLIP_NAMES = ['one_100', 'one_70', 'one_35', 'edge', 'zero_35', 'zero_70', 'zero_100']
frames = [digit_frame('1'), digit_frame('1', 0.70, 0.92), digit_frame('1', 0.36, 0.82), edge_frame(),
          digit_frame('0', 0.36, 0.82), digit_frame('0', 0.70, 0.92), digit_frame('0')]
icon = bit_icon()
bits = Image.new('RGBA', (8 * C, C), (0, 0, 0, 0))
for i, f in enumerate(frames): bits.alpha_composite(f, (i * C, 0)); f.save(f'{OUT}/bit_{FLIP_NAMES[i]}.png')
bits.alpha_composite(icon, (7 * C, 0)); icon.save(OUT + '/bitCounterIcon.png')
bits.save(ROOT + '/build_assets/spritesheet_bits.png')
pus = [('puWifi', icon_wifi()), ('puFirewall', icon_firewall()), ('puOverclock', icon_overclock())]
pu = Image.new('RGBA', (3 * C, C), (0, 0, 0, 0))
for i, (n, im) in enumerate(pus): pu.alpha_composite(im, (i * C, 0)); im.save(f'{OUT}/{n}.png')
pu.save(ROOT + '/build_assets/spritesheet_powerups.png')

# ---------- contact sheet ----------
from PIL import ImageFont
def font(sz, b=False):
    try: return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf' % ('-Bold' if b else ''), sz)
    except Exception: return ImageFont.load_default()
BG = (12, 14, 34)
W = 1240; H = 760
cs = Image.new('RGBA', (W, H), BG + (255,)); d = ImageDraw.Draw(cs)
d.text((24, 16), 'MAIDRUN original art: bits, bit counter and power-ups (replaces Kenney)', font=font(24, True), fill=(255, 255, 255))
d.text((24, 50), 'spritesheet_bits.png 1024x128 (8 cells of 128) - flip frames 0-6 + counter icon  |  spritesheet_powerups.png 384x128', font=font(15), fill=(180, 186, 210))
y = 84
for i, f in enumerate(frames + [icon]):
    X = 24 + i * 148
    d.rectangle([X - 1, y - 1, X + 128, y + 128], outline=(60, 66, 100))
    cs.alpha_composite(f, (X, y))
    d.text((X, y + 134), (FLIP_NAMES + ['bitCounterIcon'])[i], font=font(13), fill=(210, 210, 225))
# in-game scale row (28 px bits, 18 px icon) on a dark sky strip + over PCB green
y2 = 260
d.text((24, y2), 'At game size: bits 28 px (flip sequence), counter icon 18 px, pickups 24 px, HUD icons 18 px', font=font(15, True), fill=(255, 255, 255))
seq = [0, 0, 1, 2, 3, 4, 5, 6, 6, 5, 4, 3, 2, 1]
for k, fi in enumerate(seq):
    cs.alpha_composite(frames[fi].resize((28, 28), Image.LANCZOS), (30 + k * 40, y2 + 34))
cs.alpha_composite(icon.resize((18, 18), Image.LANCZOS), (30 + len(seq) * 40 + 20, y2 + 39))
for k, (n, im) in enumerate(pus):
    cs.alpha_composite(im.resize((24, 24), Image.LANCZOS), (720 + k * 60, y2 + 36))
    cs.alpha_composite(im.resize((18, 18), Image.LANCZOS), (724 + k * 60, y2 + 70))
# zoomed 4x of 28px bits to check legibility
d.text((24, y2 + 100), 'Legibility check: 28 px bit scaled x4 (nearest)', font=font(14), fill=(180, 186, 210))
for k, fi in enumerate([0, 2, 3, 4, 6]):
    small = frames[fi].resize((28, 28), Image.LANCZOS).resize((112, 112), Image.NEAREST)
    cs.alpha_composite(small, (30 + k * 124, y2 + 124))
# power-ups big
y3 = 520
d.text((24, y3), 'Power-ups (128 px cells) and HUD label colours', font=font(15, True), fill=(255, 255, 255))
labels = [('WI-FI', '#3fd8ff', 'pulls bits in (was magnet)'), ('FIREWALL', '#ff7a2b', 'blocks one hit (was shield)'), ('OVERCLOCK', '#b6ff3b', '1.5x speed (was speed)')]
for k, (n, im) in enumerate(pus):
    X = 24 + k * 300
    cs.alpha_composite(im, (X, y3 + 30))
    d.text((X + 140, y3 + 70), labels[k][0], font=font(20, True), fill=labels[k][1])
    d.text((X + 140, y3 + 100), labels[k][2], font=font(12), fill=(180, 186, 210))
cs.convert('RGB').save(ROOT + '/sprites/contact_sheet_bits.png')
print('ok', bits.size, pu.size)
