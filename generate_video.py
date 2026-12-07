#!/usr/bin/env python3
"""Astral Age Sprint — generate a 60 s vertical (1080x1920, 24 fps) pilot video.

Programmatic 80s New Age space-magic fantasy: 8 shots x 7.5 s, hooded
traveller, chrome geometry, nebula, synthwave sun/grid. Every shot's base
scene is rendered ONCE at 1200x2133, then each frame is a cheap crop+resize
plus twinkling stars and pulsing glow overlays, piped as raw RGB to ffmpeg.
Original synth-pad audio is synthesized with numpy (no borrowed music).
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1080, 1920
BW, BH = 1200, 2133
FPS = 24
DUR = 60
NFRAMES = DUR * FPS
SHOTS = 8
SHOT_LEN = NFRAMES // SHOTS  # 180 frames = 7.5 s
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

PAL_MAIN = [(0.0, (8, 4, 20)), (0.25, (38, 12, 66)), (0.50, (96, 32, 120)),
            (0.70, (178, 42, 122)), (0.85, (255, 94, 138)), (1.0, (255, 214, 236))]
PAL_VISTA = [(0.0, (6, 6, 26)), (0.30, (24, 16, 80)), (0.55, (70, 40, 140)),
             (0.75, (150, 60, 160)), (0.90, (255, 110, 170)), (1.0, (255, 220, 240))]
PAL_CLOSE = [(0.0, (10, 2, 18)), (0.30, (48, 8, 64)), (0.55, (110, 24, 110)),
             (0.75, (190, 40, 120)), (0.90, (255, 90, 150)), (1.0, (255, 200, 220))]
PAL_CLOUD = [(0.0, (10, 4, 24)), (0.30, (44, 14, 78)), (0.55, (110, 36, 130)),
             (0.75, (200, 50, 140)), (0.90, (255, 110, 160)), (1.0, (255, 220, 235))]


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def composite(img, overlay_rgba):
    """Alpha-composite a full-size RGBA overlay onto an RGB image in place."""
    base = img.convert("RGBA")
    base.alpha_composite(overlay_rgba)
    img.paste(base.convert("RGB"), (0, 0))
    return img


# ---------------------------------------------------------------- nebula
def _noise_layer(rng, w, h, blur):
    arr = (rng.random((h, w)) * 255).astype(np.uint8)
    img = Image.fromarray(arr, "L").filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(img, dtype=np.float32) / 255.0


def _colorize(v, stops):
    pos = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    out = np.zeros(v.shape + (3,), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(v, pos, cols[:, c])
    return out.astype(np.uint8)


def make_nebula(seed, stops):
    rng = np.random.default_rng(seed)
    coarse = _noise_layer(rng, 150, 267, 26)
    fine = _noise_layer(rng, 150, 267, 9)
    ci = Image.fromarray((coarse * 255).astype(np.uint8)).resize((BW, BH), Image.BICUBIC)
    fi = Image.fromarray((fine * 255).astype(np.uint8)).resize((BW, BH), Image.BICUBIC)
    v = (np.asarray(ci, np.float32) / 255.0) * 0.62 + (np.asarray(fi, np.float32) / 255.0) * 0.30
    v = v / v.max()
    v = np.clip(v, 0, 1) ** 1.7
    img = Image.fromarray(_colorize(v, stops), "RGB")
    # cyan cloud accents
    cn = _noise_layer(rng, 150, 267, 18)
    cni = Image.fromarray((cn * 255).astype(np.uint8)).resize((BW, BH), Image.BICUBIC)
    cnv = np.asarray(cni, np.float32) / 255.0
    mask = np.clip((cnv - 0.62) * 3.0, 0, 1)[..., None]
    arr = np.asarray(img, np.float32)
    arr = np.clip(arr + mask * np.array([40, 200, 255], dtype=np.float32) * 0.4, 0, 255)
    # vignette
    y, x = np.mgrid[0:BH, 0:BW]
    dx = (x - BW / 2) / (BW / 2)
    dy = (y - BH / 2) / (BH / 2)
    d = np.sqrt(dx * dx + dy * dy)
    vig = np.clip(1 - 0.45 * np.clip(d - 0.45, 0, 1) ** 1.5, 0, 1)
    arr = arr * vig[..., None]
    return Image.fromarray(arr.astype(np.uint8), "RGB")


# ---------------------------------------------------------------- helpers
def glow_sprite(radius, color):
    d = radius * 2
    y, x = np.mgrid[0:d, 0:d]
    dist = np.sqrt((x - radius) ** 2 + (y - radius) ** 2) / radius
    alpha = np.clip(1 - dist, 0, 1) ** 2.5
    img = np.zeros((d, d, 4), dtype=np.uint8)
    img[..., 0], img[..., 1], img[..., 2] = color
    img[..., 3] = (alpha * 255).astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def chrome_gradient(w, h):
    stops = [(0.00, (13, 13, 18)), (0.22, (120, 126, 140)), (0.32, (245, 247, 250)),
             (0.42, (90, 96, 110)), (0.58, (232, 236, 242)), (0.68, (52, 58, 70)),
             (0.85, (190, 196, 208)), (1.00, (16, 16, 22))]
    pos = np.array([s[0] for s in stops])
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    lut = np.zeros((h, 3), dtype=np.float32)
    t = np.linspace(0, 1, h)
    for c in range(3):
        lut[:, c] = np.interp(t, pos, cols[:, c])
    arr = np.repeat(lut[:, None, :], w, axis=1)
    sheen = 1.0 + 0.12 * np.sin(np.linspace(0, math.pi, w))[None, :, None]
    return Image.fromarray(np.clip(arr * sheen, 0, 255).astype(np.uint8), "RGB")


def draw_grid(img, horizon_y):
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    vx, vy = BW // 2, horizon_y
    for x in range(-1200, 2401, 150):
        d.line([vx, vy, x, BH], fill=(255, 60, 180, 135), width=3)
    y = horizon_y
    step = 14
    while y < BH:
        d.line([0, y, BW, y], fill=(255, 60, 180, 155), width=3)
        y += step
        step = int(step * 1.35) + 4
    return composite(img, ov)


def draw_ring_planet(img, cx, cy, r):
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rx, ry = int(r * 2.1), int(r * 0.42)
    d.arc([cx - rx, cy - ry, cx + rx, cy + ry], 180, 360,
          fill=(200, 205, 220, 220), width=max(4, r // 28))
    disc = Image.new("RGB", (2 * r, 2 * r), (0, 0, 0))
    dd = ImageDraw.Draw(disc)
    bands = [(255, 120, 170), (180, 60, 160), (120, 40, 140),
             (255, 170, 120), (90, 30, 120), (230, 90, 150)]
    y = 0
    bh = 2 * r // len(bands)
    for col in bands:
        dd.rectangle([0, y, 2 * r, y + bh + 2], fill=col)
        y += bh
    mask = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 2 * r, 2 * r], fill=255)
    ov.paste(disc, (cx - r, cy - r), mask)
    term = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
    ImageDraw.Draw(term).ellipse([int(r * 0.5), -int(r * 0.2), int(r * 2.3), int(r * 2.2)],
                                 fill=(10, 5, 30, 150))
    term2 = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
    term2.paste(term, (0, 0), mask)
    ov.alpha_composite(term2, (cx - r, cy - r))
    d.arc([cx - rx, cy - ry, cx + rx, cy + ry], 0, 180,
          fill=(235, 238, 248, 255), width=max(5, r // 22))
    glow = glow_sprite(int(r * 1.5), (255, 90, 160))
    under = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    under.paste(glow, (cx - int(r * 1.5), cy - int(r * 1.5)), glow)
    base = img.convert("RGBA")
    base.alpha_composite(under)
    base.alpha_composite(ov)
    img.paste(base.convert("RGB"), (0, 0))
    return img


def draw_sun(img, cx, cy, r):
    sun = Image.new("RGB", (2 * r, 2 * r), (0, 0, 0))
    sd = ImageDraw.Draw(sun)
    for i in range(r, 0, -6):
        t = i / r
        col = lerp_color((255, 210, 80), (255, 60, 140), t)
        sd.ellipse([r - i, r - i, r + i, r + i], fill=col)
    mask = Image.new("L", (2 * r, 2 * r), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, 2 * r, 2 * r], fill=255)
    y = r
    gap = 4
    while y < 2 * r:
        md.rectangle([0, y, 2 * r, y + gap], fill=0)
        y += gap + int((y - r) * 0.12) + 14
    img.paste(sun, (cx - r, cy - r), mask)
    return img


def draw_moon(img, cx, cy, r):
    glow = glow_sprite(int(r * 1.6), (220, 220, 255))
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    ov.paste(glow, (cx - int(r * 1.6), cy - int(r * 1.6)), glow)
    composite(img, ov)
    d = ImageDraw.Draw(img)
    for i in range(r, 0, -4):
        t = i / r
        col = lerp_color((235, 235, 245), (90, 90, 120), t)
        d.ellipse([cx - i, cy - i, cx + i, cy + i], fill=col)
    rng = np.random.default_rng(cx + cy)
    for _ in range(7):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0, r * 0.6)
        cr = rng.uniform(r * 0.06, r * 0.14)
        mx, my = cx + rr * math.cos(a), cy + rr * math.sin(a)
        d.ellipse([mx - cr, my - cr, mx + cr, my + cr], fill=(150, 150, 175))
    return img


def draw_sigil(ov, cx, cy, r, color):
    d = ImageDraw.Draw(ov)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=max(3, r // 40))
    rr = int(r * 0.72)
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=color, width=max(2, r // 60))
    for k in range(24):
        a = 2 * math.pi * k / 24
        x1 = cx + int(r * 0.86 * math.cos(a))
        y1 = cy + int(r * 0.86 * math.sin(a))
        x2 = cx + int(r * 0.98 * math.cos(a))
        y2 = cy + int(r * 0.98 * math.sin(a))
        d.line([x1, y1, x2, y2], fill=color, width=max(2, r // 70))
    pts = []
    for k in range(8):
        a = math.pi / 4 * k + math.pi / 8
        rad = r * 0.45 if k % 2 == 0 else r * 0.20
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    d.polygon(pts, outline=color, width=max(2, r // 70))
    cr = r * 0.06
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=color)


def add_sigil(img, cx, cy, r, color):
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    draw_sigil(ov, cx, cy, r, color)
    blur = ov.filter(ImageFilter.GaussianBlur(max(4, r // 12)))
    base = img.convert("RGBA")
    base.alpha_composite(blur)
    base.alpha_composite(ov)
    img.paste(base.convert("RGB"), (0, 0))
    return img


def draw_monolith(img, cx, top, w, bottom):
    x0, x1 = int(cx - w / 2), int(cx + w / 2)
    grad = chrome_gradient(x1 - x0, bottom - top)
    mask = Image.new("L", (BW, BH), 0)
    ImageDraw.Draw(mask).rounded_rectangle([x0, top, x1, bottom], radius=18, fill=255)
    img.paste(grad, (x0, top), mask.crop((x0, top, x1, bottom)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0, top, x1, bottom], radius=18, outline=(230, 235, 245), width=4)
    d.line([x0 + 14, top + 10, x0 + 14, bottom - 10], fill=(255, 255, 255), width=3)
    return img


def draw_pyramid(img, apex, base_y, half_w):
    ax, ay = apex
    x0, x1 = ax - half_w, ax + half_w
    grad = chrome_gradient(x1 - x0, base_y - ay)
    mask = Image.new("L", (BW, BH), 0)
    ImageDraw.Draw(mask).polygon([(ax, ay), (x1, base_y), (x0, base_y)], fill=255)
    img.paste(grad, (x0, ay), mask.crop((x0, ay, x1, base_y)))
    d = ImageDraw.Draw(img)
    d.line([apex, (x1, base_y)], fill=(240, 244, 250), width=4)
    d.line([apex, (x0, base_y)], fill=(120, 126, 140), width=3)
    for row in range(4):
        y = ay + (base_y - ay) * (0.35 + 0.15 * row)
        half = half_w * (y - ay) / (base_y - ay)
        for k in range(-2, 3):
            wx = ax + k * half / 2.2
            d.rectangle([wx - 4, y - 4, wx + 4, y + 4], fill=(120, 240, 255))
    return img


def draw_octa(img, cx, cy, r):
    hw = int(r * 0.75)
    pts = [(cx, cy - r), (cx + hw, cy), (cx, cy + r), (cx - hw, cy)]
    grad = chrome_gradient(2 * hw, 2 * r)
    mask = Image.new("L", (BW, BH), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    img.paste(grad, (cx - hw, cy - r),
              mask.crop((cx - hw, cy - r, cx + hw, cy + r)))
    d = ImageDraw.Draw(img)
    d.polygon(pts, outline=(240, 244, 250), width=3)
    d.line([(cx, cy - r), (cx, cy + r)], fill=(255, 255, 255), width=2)
    d.line([(cx - hw, cy), (cx + hw, cy)], fill=(200, 205, 220), width=2)
    return img


def draw_traveller(img, cx, base_y, s, arm_to=None):
    """Deep-violet hooded cloak + cyan-glowing staff. Same silhouette in shots 1,3,4,6,8."""
    # soft violet aura behind
    aura = glow_sprite(int(260 * s), (150, 60, 220))
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    a = aura.split()[3].point(lambda v: int(v * 0.35))
    aura.putalpha(a)
    ov.paste(aura, (int(cx - 260 * s), int(base_y - 200 * s - 260 * s)), aura)
    composite(img, ov)
    d = ImageDraw.Draw(img)
    # ground shadow
    d.ellipse([cx - 150 * s, base_y - 12 * s, cx + 150 * s, base_y + 22 * s], fill=(5, 2, 14))
    # staff (behind cloak edge)
    sx = cx + 130 * s
    d.line([sx, base_y - 330 * s, sx, base_y + 30 * s], fill=(165, 170, 185), width=max(3, int(5 * s)))
    # cloak
    pts = [(cx, base_y - 360 * s), (cx - 55 * s, base_y - 300 * s),
           (cx - 95 * s, base_y - 180 * s), (cx - 150 * s, base_y),
           (cx + 150 * s, base_y), (cx + 95 * s, base_y - 180 * s),
           (cx + 55 * s, base_y - 300 * s)]
    d.polygon(pts, fill=(36, 16, 74))
    # hood
    d.ellipse([cx - 62 * s, base_y - 400 * s, cx + 62 * s, base_y - 290 * s], fill=(30, 12, 64))
    # face void + cyan eye glints
    d.ellipse([cx - 38 * s, base_y - 375 * s, cx + 38 * s, base_y - 310 * s], fill=(8, 4, 18))
    d.ellipse([cx - 16 * s, base_y - 350 * s, cx - 6 * s, base_y - 342 * s], fill=(120, 240, 255))
    d.ellipse([cx + 6 * s, base_y - 350 * s, cx + 16 * s, base_y - 342 * s], fill=(120, 240, 255))
    # cyan rim light on the right edge
    rim = [(cx + 55 * s, base_y - 300 * s), (cx + 95 * s, base_y - 180 * s),
           (cx + 150 * s, base_y)]
    d.line(rim, fill=(90, 220, 255), width=max(2, int(4 * s)))
    # reaching arm toward the portal
    if arm_to is not None:
        d.line([(cx + 45 * s, base_y - 280 * s), arm_to], fill=(36, 16, 74),
               width=max(6, int(11 * s)))
        d.ellipse([arm_to[0] - 9 * s, arm_to[1] - 9 * s, arm_to[0] + 9 * s, arm_to[1] + 9 * s],
                  fill=(220, 240, 255))
    # staff orb + glow
    orb = glow_sprite(int(60 * s), (0, 220, 255))
    ov2 = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    ov2.paste(orb, (int(sx - 60 * s), int(base_y - 330 * s - 60 * s)), orb)
    composite(img, ov2)
    d = ImageDraw.Draw(img)
    d.ellipse([sx - 15 * s, base_y - 345 * s, sx + 15 * s, base_y - 315 * s],
              fill=(190, 245, 255))
    return img


def draw_title(img, lines):
    """Centered title block. lines = [(text, size, fill, y), ...]"""
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for text, size, fill, y in lines:
        f = ImageFont.truetype(FONT_BOLD, size)
        tw = d.textlength(text, font=f)
        d.text(((BW - tw) / 2, y), text, font=f, fill=fill + (255,),
               stroke_width=max(2, size // 22), stroke_fill=(24, 6, 48, 255))
    glow = ov.filter(ImageFilter.GaussianBlur(10))
    base = img.convert("RGBA")
    base.alpha_composite(glow)
    base.alpha_composite(ov)
    img.paste(base.convert("RGB"), (0, 0))
    return img


# ---------------------------------------------------------------- scenes
def scene_opening():
    img = make_nebula(11, PAL_MAIN)
    draw_ring_planet(img, 880, 820, 290)
    draw_grid(img, 1500)
    draw_traveller(img, 600, 1790, 1.5)
    draw_title(img, [
        ("ASTRAL AGE", 165, (255, 255, 255), 170),
        ("ONE MINUTE OF STAR MAGIC", 44, (200, 240, 255), 380),
        ("EPISODE I  -  THE RINGED WORLD", 34, (255, 180, 220), 450),
    ])
    return img


def scene_monolith():
    img = make_nebula(23, PAL_MAIN)
    draw_monolith(img, 180, 700, 220, 1500)
    draw_monolith(img, 1020, 700, 220, 1500)
    draw_monolith(img, 600, 480, 440, 1750)
    add_sigil(img, 600, 980, 270, (120, 240, 255, 255))
    add_sigil(img, 600, 980, 130, (255, 120, 200, 255))
    return img


def scene_bridge():
    img = make_nebula(37, PAL_CLOUD)
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    for (x, y, r) in [(200, 1600, 420), (1000, 1800, 480), (600, 2050, 500), (350, 1200, 300)]:
        g = glow_sprite(r, (200, 40, 140))
        g.putalpha(g.split()[3].point(lambda v: int(v * 0.35)))
        ov.alpha_composite(g, (x - r, y - r))
    composite(img, ov)
    draw_ring_planet(img, 850, 450, 180)
    # chrome deck
    deck = [(120, BH), (1080, BH), (640, 900), (560, 900)]
    grad = chrome_gradient(960, BH - 900)
    mask = Image.new("L", (BW, BH), 0)
    ImageDraw.Draw(mask).polygon(deck, fill=255)
    img.paste(grad, (120, 900), mask.crop((120, 900, 1080, BH)))
    d = ImageDraw.Draw(img)
    d.polygon(deck, outline=(235, 238, 248), width=4)
    for y in (950, 1020, 1110, 1220, 1360, 1540, 1760, 2020):
        hw = 40 + 440 * (y - 900) / (BH - 900)
        d.line([600 - hw, y, 600 + hw, y], fill=(200, 210, 225), width=3)
    # rails + posts
    for (x0, x1) in ((120, 560), (1080, 640)):
        d.line([x0, BH, x1, 900], fill=(220, 225, 235), width=8)
        for t in (0.15, 0.35, 0.55, 0.75, 0.9):
            px = lerp(x0, x1, t)
            py = lerp(BH, 900, t)
            ph = 60 + 120 * t
            d.line([px, py, px, py - ph], fill=(200, 205, 220), width=5)
    draw_traveller(img, 600, 1300, 1.05)
    return img


def scene_closeup():
    img = make_nebula(113, PAL_CLOSE)
    add_sigil(img, 600, 900, 520, (120, 240, 255, 255))
    add_sigil(img, 600, 900, 300, (255, 120, 200, 255))
    draw_traveller(img, 820, 2050, 2.6)
    return img


def scene_city():
    img = make_nebula(97, PAL_MAIN)
    draw_moon(img, 280, 420, 110)
    draw_moon(img, 950, 330, 80)
    draw_pyramid(img, (600, 800), 1750, 420)
    draw_pyramid(img, (220, 1050), 1750, 300)
    draw_pyramid(img, (990, 1000), 1750, 320)
    draw_grid(img, 1750)
    return img


def scene_portal():
    img = make_nebula(53, PAL_MAIN)
    cx, cy, rx, ry = 620, 1050, 330, 640
    glow = glow_sprite(520, (220, 40, 180))
    ov = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    ov.paste(glow, (cx - 520, cy - 520), glow)
    composite(img, ov)
    port = Image.new("RGB", (2 * rx, 2 * ry), (0, 0, 0))
    pd = ImageDraw.Draw(port)
    for i in range(rx, 0, -8):
        t = i / rx
        if t < 0.4:
            col = lerp_color((255, 255, 255), (0, 220, 255), t / 0.4)
        else:
            col = lerp_color((0, 220, 255), (200, 40, 160), (t - 0.4) / 0.6)
        pd.ellipse([rx - i, ry - int(i * ry / rx), rx + i, ry + int(i * ry / rx)], fill=col)
    mask = Image.new("L", (2 * rx, 2 * ry), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 2 * rx, 2 * ry], fill=255)
    img.paste(port, (cx - rx, cy - ry), mask)
    ov2 = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(ov2)
    d2.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(140, 245, 255, 255), width=8)
    for k in range(3):
        a0 = 30 + k * 110
        d2.arc([cx - int(rx * 0.75), cy - int(ry * 0.75), cx + int(rx * 0.75), cy + int(ry * 0.75)],
               a0, a0 + 70, fill=(255, 255, 255, 200), width=5)
    composite(img, ov2)
    draw_grid(img, 1750)
    draw_traveller(img, 330, 1750, 1.2, arm_to=(642, 1354))
    return img


def scene_vista():
    img = make_nebula(71, PAL_VISTA)
    draw_grid(img, 1500)
    draw_sun(img, 600, 1420, 260)
    draw_ring_planet(img, 300, 520, 210)
    draw_octa(img, 880, 620, 130)
    draw_octa(img, 420, 900, 90)
    draw_octa(img, 760, 1150, 70)
    draw_traveller(img, 600, 1680, 0.5)
    return img


def scene_closing():
    img = make_nebula(11, PAL_MAIN)
    draw_ring_planet(img, 880, 820, 290)
    draw_grid(img, 1500)
    draw_traveller(img, 600, 1790, 1.5)
    draw_title(img, [
        ("TO BE CONTINUED...", 58, (255, 255, 255), 260),
        ("ASTRAL AGE", 56, (200, 240, 255), 1860),
    ])
    return img


# ---------------------------------------------------------------- per-frame
def make_stars(seed, n=170):
    rng = np.random.default_rng(seed)
    stars = []
    for _ in range(n):
        x = rng.uniform(0, BW)
        y = rng.uniform(0, BH)
        r = int(rng.choice([1, 1, 1, 2, 2, 3]))
        bright = rng.uniform(0.5, 1.0)
        phase = rng.uniform(0, 2 * math.pi)
        freq = rng.uniform(0.3, 1.5)
        roll = rng.random()
        col = (255, 255, 255) if roll < 0.75 else ((140, 230, 255) if roll < 0.9 else (255, 150, 200))
        stars.append((x, y, r, phase, freq, bright, col))
    return stars


def make_glows(specs):
    glows = []
    for (x, y, r, color, a, freq, phase) in specs:
        glows.append({"x": x, "y": y, "r": r, "sprite": glow_sprite(r, color),
                      "a": a, "freq": freq, "phase": phase})
    return glows


SHOT_DEFS = [
    dict(fn=scene_opening, z=(1.00, 1.06), c=((600, 1066), (600, 1020)),
         stars=make_stars(101), glows=make_glows([
             (795, 1295, 90, (0, 220, 255), 0.8, 1.2, 0.0),
             (880, 820, 380, (255, 90, 160), 0.25, 0.3, 1.0)])),
    dict(fn=scene_monolith, z=(1.07, 1.00), c=((600, 1066), (600, 1066)),
         stars=make_stars(102), glows=make_glows([
             (600, 980, 260, (0, 220, 255), 0.7, 1.0, 0.0),
             (600, 1750, 300, (0, 220, 255), 0.4, 0.6, 2.0)])),
    dict(fn=scene_bridge, z=(1.02, 1.08), c=((600, 1100), (600, 1000)),
         stars=make_stars(103), glows=make_glows([
             (737, 954, 70, (0, 220, 255), 0.8, 1.2, 0.5),
             (600, 1800, 400, (255, 60, 150), 0.2, 0.4, 0.0)])),
    dict(fn=scene_closeup, z=(1.00, 1.10), c=((650, 1050), (600, 950)),
         stars=make_stars(104), glows=make_glows([
             (600, 900, 520, (0, 220, 255), 0.5, 0.8, 0.0),
             (600, 900, 300, (255, 120, 200), 0.45, 1.1, 1.5)])),
    dict(fn=scene_city, z=(1.06, 1.00), c=((600, 1066), (600, 1066)),
         stars=make_stars(105), glows=make_glows([
             (280, 420, 200, (220, 220, 255), 0.3, 0.5, 0.0),
             (600, 800, 150, (0, 220, 255), 0.5, 1.1, 0.7)])),
    dict(fn=scene_portal, z=(1.00, 1.05), c=((600, 1066), (620, 1050)),
         stars=make_stars(106), glows=make_glows([
             (620, 1050, 420, (0, 220, 255), 0.55, 0.7, 0.0),
             (486, 1354, 80, (0, 220, 255), 0.8, 1.3, 0.3)])),
    dict(fn=scene_vista, z=(1.00, 1.07), c=((600, 1066), (600, 1000)),
         stars=make_stars(107), glows=make_glows([
             (600, 1420, 320, (255, 120, 60), 0.4, 0.5, 0.0),
             (300, 520, 260, (255, 90, 160), 0.3, 0.4, 1.0)])),
    dict(fn=scene_closing, z=(1.05, 1.00), c=((600, 1066), (600, 1066)),
         stars=make_stars(108), glows=make_glows([
             (795, 1295, 90, (0, 220, 255), 0.8, 1.2, 0.0),
             (880, 820, 380, (255, 90, 160), 0.25, 0.3, 1.0)])),
]

BASES = None


def render_frame(shot_idx, idx):
    cfg = SHOT_DEFS[shot_idx]
    base = BASES[shot_idx]
    f = idx / SHOT_LEN
    t_local = idx / FPS
    z = lerp(cfg["z"][0], cfg["z"][1], f)
    cx = lerp(cfg["c"][0][0], cfg["c"][1][0], f)
    cy = lerp(cfg["c"][0][1], cfg["c"][1][1], f)
    cw, ch = BW / z, BH / z
    x0 = clamp(cx - cw / 2, 0, BW - cw)
    y0 = clamp(cy - ch / 2, 0, BH - ch)
    frame = base.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
    sx, sy = W / cw, H / ch
    d = ImageDraw.Draw(frame)
    for (sx0, sy0, r, phase, freq, bright, col) in cfg["stars"]:
        fx = (sx0 - x0) * sx
        fy = (sy0 - y0) * sy
        if 0 <= fx < W and 0 <= fy < H:
            b = bright * (0.45 + 0.55 * (0.5 + 0.5 * math.sin(2 * math.pi * freq * t_local + phase)))
            d.ellipse([fx - r, fy - r, fx + r, fy + r],
                      fill=tuple(int(v * b) for v in col))
    rgba = frame.convert("RGBA")
    for g in cfg["glows"]:
        alpha = g["a"] * (0.8 + 0.2 * math.sin(2 * math.pi * g["freq"] * t_local + g["phase"]))
        rr = g["r"] * sx
        gx = (g["x"] - x0) * sx - rr
        gy = (g["y"] - y0) * sy - rr
        if gx < -2 * rr or gy < -2 * rr or gx > W or gy > H:
            continue
        spr = g["sprite"].resize((int(rr * 2), int(rr * 2)), Image.BILINEAR)
        spr.putalpha(spr.split()[3].point(lambda v: int(v * alpha)))
        rgba.alpha_composite(spr, (int(gx), int(gy)))
    return rgba.convert("RGB")


# ---------------------------------------------------------------- audio
def synth_audio(path):
    sr = 44100
    chords = [
        ([110.00, 130.81, 164.81, 196.00, 246.94], 55.00),
        ([87.31, 110.00, 130.81, 164.81], 43.65),
        ([130.81, 164.81, 196.00, 246.94], 65.41),
        ([98.00, 123.47, 146.83, 164.81], 49.00),
    ]
    seg = 15 * sr
    mono = np.zeros(DUR * sr, dtype=np.float32)
    for ci, (notes, root) in enumerate(chords):
        t = np.arange(seg, dtype=np.float32) / sr
        a = np.clip(t / 4.0, 0, 1)
        a = a * a * (3 - 2 * a)
        r = np.clip((15.0 - t) / 4.0, 0, 1)
        r = r * r * (3 - 2 * r)
        env = np.minimum(a, r).astype(np.float32)
        lfo = 1.0 + 0.12 * np.sin(2 * np.pi * 0.07 * t + ci)
        sig = np.zeros(seg, dtype=np.float32)
        for f in notes:
            for det in (-1, 0, 1):
                fd = f * 2 ** (det * 4 / 1200.0)
                sig += np.sin(2 * np.pi * fd * t) * 1.0
                sig += np.sin(2 * np.pi * fd * 2 * t) * 0.4
                sig += np.sin(2 * np.pi * fd * 3 * t) * 0.18
        sig /= (len(notes) * 3 * 1.58)
        sig += 0.5 * np.sin(2 * np.pi * root * t)
        mono[ci * seg:(ci + 1) * seg] += (sig * env * lfo).astype(np.float32)
    # stereo width via short Haas delay on the right channel
    left = mono
    right = np.concatenate([np.zeros(350, dtype=np.float32), mono[:-350]])
    # master fades + normalize
    n = len(mono)
    fade_in = np.clip(np.arange(n) / sr, 0, 1)
    fade_out = np.clip((n - np.arange(n)) / (2 * sr), 0, 1)
    left = left * fade_in * fade_out
    right = right * fade_in * fade_out
    peak = max(np.abs(left).max(), np.abs(right).max(), 1e-6)
    left = (left / peak * 0.7 * 32767).astype(np.int16)
    right = (right / peak * 0.7 * 32767).astype(np.int16)
    inter = np.empty((n * 2,), dtype=np.int16)
    inter[0::2] = left
    inter[1::2] = right
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(inter.tobytes())
    return path


# ---------------------------------------------------------------- main
def main():
    global BASES
    print("rendering 8 base scenes ...", flush=True)
    BASES = []
    for i, cfg in enumerate(SHOT_DEFS):
        BASES.append(cfg["fn"]())
        print(f"  scene {i + 1}/8 done", flush=True)

    audio_path = os.path.join(HERE, "audio.wav")
    print("synthesizing audio ...", flush=True)
    synth_audio(audio_path)
    print(f"  audio.wav {os.path.getsize(audio_path)} bytes", flush=True)

    video_path = os.path.join(HERE, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-",
           "-i", audio_path,
           "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k",
           "-movflags", "+faststart", video_path]
    print("encoding video (1440 frames) ...", flush=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(NFRAMES):
            shot = f // SHOT_LEN
            idx = f % SHOT_LEN
            if idx >= SHOT_LEN - 12 and shot < SHOTS - 1:
                fa = render_frame(shot, idx)
                fb = render_frame(shot + 1, idx - (SHOT_LEN - 12))
                frame = Image.blend(fa, fb, (idx - (SHOT_LEN - 12)) / 12.0)
            else:
                frame = render_frame(shot, idx)
            if f < 12:
                frame = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), frame, f / 12.0)
            elif f >= NFRAMES - 12:
                frame = Image.blend(frame, Image.new("RGB", (W, H), (0, 0, 0)),
                                    (f - (NFRAMES - 12)) / 12.0)
            proc.stdin.write(frame.tobytes())
            if f % 240 == 0:
                print(f"  frame {f}/{NFRAMES}", flush=True)
    finally:
        proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        print("ffmpeg FAILED", file=sys.stderr)
        sys.exit(1)
    print(f"done: video.mp4 {os.path.getsize(video_path)} bytes", flush=True)


if __name__ == "__main__":
    main()
