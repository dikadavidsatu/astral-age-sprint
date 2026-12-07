#!/usr/bin/env python3
"""Astral Age Sprint — procedural video generator.

Renders 8 original 1080x1920 stills (nebula skies, chrome geometry, glowing
sigils, one hooded traveller who opens and closes the film), animates them
with slow Ken Burns moves, crossfades them into a 60 s vertical pilot, and
synthesizes an original synth-pad score. No external assets: every pixel and
every sample is computed here with numpy + Pillow + ffmpeg.
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
OUT = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(OUT, "frames")

# ---- palette: 80s New Age airbrush ---------------------------------------
DEEP = (10, 6, 32)
INDIGO = (27, 15, 58)
VIOLET = (59, 26, 94)
MAGENTA = (255, 79, 216)
CYAN = (55, 230, 255)
GOLD = (255, 215, 106)
SILVER = (223, 232, 242)
PINK = (255, 120, 190)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgrad(top, mid, bot):
    """Vertical three-stop gradient, 1080x1920."""
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    half = H // 2
    for i in range(3):
        arr[:half, :, i] = np.linspace(top[i], mid[i], half, dtype=np.uint8)[:, None]
        arr[half:, :, i] = np.linspace(mid[i], bot[i], H - half, dtype=np.uint8)[:, None]
    return Image.fromarray(arr, "RGB")


def nebula(img, seed, hues, strength=1.0):
    """Soft airbrushed nebula clouds: low-res noise, blurred, screen-blended."""
    rng = np.random.RandomState(seed)
    small = rng.rand(60, 34).astype(np.float32)
    field = np.array(
        Image.fromarray((small * 255).astype(np.uint8)).resize(
            (W, H), Image.BICUBIC
        ).filter(ImageFilter.GaussianBlur(90)),
        dtype=np.float32,
    ) / 255.0
    field2 = np.array(
        Image.fromarray((rng.rand(60, 34) * 255).astype(np.uint8)).resize(
            (W, H), Image.BICUBIC
        ).filter(ImageFilter.GaussianBlur(70)),
        dtype=np.float32,
    ) / 255.0
    base = np.asarray(img).astype(np.float32)
    for k, hue in enumerate(hues):
        mask = (field if k % 2 == 0 else field2) ** 2 * strength
        for c in range(3):
            base[:, :, c] += mask * hue[c] * 0.55
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


def stars(img, seed, n=420, ymax=None):
    """Starfield with a few bright cross-flare stars."""
    rng = np.random.RandomState(seed)
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    lim = ymax or H
    for _ in range(n):
        x = rng.randint(0, W)
        y = rng.randint(0, lim)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        b = int(rng.randint(140, 255))
        col = (b, b, min(255, b + 20)) if rng.rand() < 0.7 else (b, int(b * 0.85), int(b * 0.6))
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if r >= 3 and rng.rand() < 0.6:
            L = rng.randint(10, 26)
            g.line([x - L, y, x + L, y], fill=(90, 90, 110), width=1)
            g.line([x, y - L, x, y + L], fill=(90, 90, 110), width=1)
    glow = glow.filter(ImageFilter.GaussianBlur(2))
    img = Image.fromarray(
        np.clip(np.asarray(img).astype(int) + np.asarray(glow).astype(int), 0, 255).astype(np.uint8)
    )
    img.paste(Image.fromarray(np.clip(np.asarray(img).astype(int) + np.asarray(layer).astype(int), 0, 255).astype(np.uint8)), (0, 0))
    return img


def glow_layer(draw_fn, blur=18):
    """Draw on a transparent layer, blur it, return (layer, blurred) for screen blend."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    return layer, layer.filter(ImageFilter.GaussianBlur(blur))


def screen(base, layer):
    return Image.fromarray(
        np.clip(
            255 - (255 - np.asarray(base).astype(int)) * (255 - np.asarray(layer.convert("RGB")).astype(int)) / 255,
            0, 255,
        ).astype(np.uint8)
    )


def sigil(img, cx, cy, r, color=CYAN, lw=4, runes=True, seed=7):
    """Glowing mandala sigil: concentric rings, radial ticks, rune glyphs."""
    def draw(d):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color + (255,), width=lw)
        d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78], outline=color + (200,), width=3)
        d.ellipse([cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45], outline=color + (160,), width=2)
        for k in range(24):
            a = 2 * math.pi * k / 24
            x1, y1 = cx + r * 0.86 * math.cos(a), cy + r * 0.86 * math.sin(a)
            x2, y2 = cx + r * 0.98 * math.cos(a), cy + r * 0.98 * math.sin(a)
            d.line([x1, y1, x2, y2], fill=color + (220,), width=3)
        if runes:
            rng = np.random.RandomState(seed)
            for k in range(12):
                a = 2 * math.pi * k / 12 + 0.26
                gx, gy = cx + r * 0.62 * math.cos(a), cy + r * 0.62 * math.sin(a)
                s = r * 0.09
                for _ in range(3):
                    dx, dy = rng.uniform(-s, s), rng.uniform(-s, s)
                    d.line([gx, gy, gx + dx, gy + dy], fill=GOLD + (230,), width=3)
        for k in range(8):
            a = 2 * math.pi * k / 8 + math.pi / 8
            x1, y1 = cx + r * 0.30 * math.cos(a), cy + r * 0.30 * math.sin(a)
            x2, y2 = cx + r * 0.52 * math.cos(a), cy + r * 0.52 * math.sin(a)
            d.line([x1, y1, x2, y2], fill=color + (200,), width=3)

    layer, blurred = glow_layer(draw, blur=14)
    img = screen(img, blurred)
    img.paste(layer, (0, 0), layer)
    return img


def chrome_sphere(img, cx, cy, r, bands=True):
    """Airbrushed chrome planet: dark disc, silver crescent, neon rim."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # body: radial-ish shading via stacked ellipses
    for i in range(r, 0, -6):
        t = i / r
        col = lerp((8, 10, 26), (150, 165, 200), (1 - t) ** 1.6)
        d.ellipse([cx - i, cy - i * 0.98, cx + i, cy + i * 0.98], fill=col + (255,))
    # bright crescent on the lit side
    d.ellipse([cx - r * 0.92, cy - r * 0.95, cx - r * 0.1, cy + r * 0.9],
              fill=(235, 242, 252, 210))
    d.ellipse([cx - r * 0.55, cy - r * 0.7, cx + r * 0.35, cy + r * 0.55],
              fill=(120, 140, 185, 160))
    if bands:
        for k in range(5):
            y = cy - r * 0.55 + k * r * 0.28
            wdt = math.sqrt(max(0.0, 1 - ((y - cy) / r) ** 2)) * r
            d.line([cx - wdt, y, cx + wdt, y], fill=(200, 120, 220, 90), width=5)
    blurred = layer.filter(ImageFilter.GaussianBlur(3))
    img.paste(blurred, (0, 0), blurred)
    # neon rim
    rim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.ellipse([cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3],
               outline=CYAN + (170,), width=5)
    rim = rim.filter(ImageFilter.GaussianBlur(6))
    img.paste(rim, (0, 0), rim)
    return img


def chrome_torus(img, cx, cy, rx, ry, tilt=0.42, color=SILVER):
    """A chrome ring (torus seen at an angle) with a neon edge."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=color + (255,), width=26)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(255, 255, 255, 220), width=6)
    # shadow arc on the lower half
    d.arc([cx - rx, cy - ry, cx + rx, cy + ry], start=20, end=160,
          fill=(40, 50, 90, 200), width=26)
    blurred = layer.filter(ImageFilter.GaussianBlur(2))
    img.paste(blurred, (0, 0), blurred)
    rim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.ellipse([cx - rx - 2, cy - ry - 2, cx + rx + 2, cy + ry + 2],
               outline=MAGENTA + (150,), width=4)
    rim = rim.filter(ImageFilter.GaussianBlur(5))
    img.paste(rim, (0, 0), rim)
    return img


def crystal(img, x, ybase, h, wdt, color=CYAN, seed=3):
    """A faceted crystal shard with a glowing core."""
    rng = np.random.RandomState(seed)
    tip = (x + rng.randint(-wdt // 4, wdt // 4), ybase - h)
    pts = [(x - wdt // 2, ybase), (x - wdt // 4, ybase - h * 0.55),
           tip, (x + wdt // 4, ybase - h * 0.55), (x + wdt // 2, ybase)]
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon(pts, fill=color + (70,))
    d.polygon([pts[0], pts[1], tip], fill=(255, 255, 255, 150))
    d.polygon([tip, pts[3], pts[4]], fill=color + (170,))
    d.line([pts[1], tip, pts[3]], fill=(255, 255, 255, 220), width=3)
    d.line([x - wdt // 6, ybase, tip], fill=(255, 255, 255, 110), width=2)
    blurred = layer.filter(ImageFilter.GaussianBlur(4))
    img.paste(blurred, (0, 0), blurred)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([x - wdt, ybase - h * 0.25, x + wdt, ybase + 10], fill=color + (60,))
    glow = glow.filter(ImageFilter.GaussianBlur(30))
    img.paste(glow, (0, 0), glow)
    return img


def traveller(img, cx, base_y, scale=1.0, staff=True, halo=True, glow_color=CYAN):
    """The hooded traveller: dark cloak silhouette, cyan rim light, glowing eyes.

    One original character, drawn the same way in every shot so the viewer
    recognises them from the first frame to the last.
    """
    s = scale
    # --- rim-light glow behind the silhouette
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([cx - 150 * s, base_y - 640 * s, cx + 150 * s, base_y - 260 * s],
               fill=glow_color + (70,))
    glow = glow.filter(ImageFilter.GaussianBlur(40))
    img.paste(glow, (0, 0), glow)
    # --- cloak silhouette
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    hood_c = (cx, base_y - 560 * s)
    hood_r = 92 * s
    # hood: rounded dome with a pointed tip
    d.ellipse([hood_c[0] - hood_r, hood_c[1] - hood_r, hood_c[0] + hood_r, hood_c[1] + hood_r * 0.9],
              fill=(6, 5, 16, 255))
    d.polygon([(cx - hood_r * 0.95, hood_c[1] - hood_r * 0.1),
               (cx + hood_r * 0.95, hood_c[1] - hood_r * 0.1),
               (cx + 150 * s, base_y - 430 * s),
               (cx - 150 * s, base_y - 430 * s)], fill=(6, 5, 16, 255))
    # shoulders + cloak body, flaring to the ground
    d.polygon([(cx - 150 * s, base_y - 440 * s),
               (cx + 150 * s, base_y - 440 * s),
               (cx + 235 * s, base_y),
               (cx - 235 * s, base_y)], fill=(6, 5, 16, 255))
    # face shadow inside the hood
    d.ellipse([cx - 58 * s, hood_c[1] - 52 * s, cx + 58 * s, hood_c[1] + 62 * s],
              fill=(2, 1, 8, 255))
    # staff
    if staff:
        sx = cx + 205 * s
        d.line([sx, base_y - 700 * s, sx + 18 * s, base_y - 8 * s],
               fill=(10, 8, 22, 255), width=int(16 * s))
        d.ellipse([sx - 34 * s, base_y - 762 * s, sx + 52 * s, base_y - 676 * s],
                  fill=glow_color + (255,))
    blurred = layer.filter(ImageFilter.GaussianBlur(2))
    img.paste(blurred, (0, 0), blurred)
    # --- rim light on the cloak edge + glowing eyes + chest sigil
    rim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.arc([hood_c[0] - hood_r, hood_c[1] - hood_r, hood_c[0] + hood_r, hood_c[1] + hood_r * 0.9],
           start=200, end=340, fill=glow_color + (230,), width=5)
    rd.line([cx - 150 * s, base_y - 430 * s, cx - 235 * s, base_y],
            fill=glow_color + (180,), width=4)
    rd.line([cx + 150 * s, base_y - 430 * s, cx + 235 * s, base_y],
            fill=MAGENTA + (160,), width=4)
    # eyes
    ey = hood_c[1] + 6 * s
    rd.ellipse([cx - 34 * s, ey - 7 * s, cx - 12 * s, ey + 7 * s], fill=(190, 250, 255, 255))
    rd.ellipse([cx + 12 * s, ey - 7 * s, cx + 34 * s, ey + 7 * s], fill=(190, 250, 255, 255))
    # small sigil on the chest
    chx, chy = cx, base_y - 360 * s
    rd.ellipse([chx - 26 * s, chy - 26 * s, chx + 26 * s, chy + 26 * s],
               outline=GOLD + (240,), width=3)
    rd.line([chx - 26 * s, chy, chx + 26 * s, chy], fill=GOLD + (200,), width=2)
    rd.line([chx, chy - 26 * s, chx, chy + 26 * s], fill=GOLD + (200,), width=2)
    rim = rim.filter(ImageFilter.GaussianBlur(2))
    img.paste(rim, (0, 0), rim)
    # --- halo sigil behind the head
    if halo:
        img = sigil(img, cx, hood_c[1] - 10 * s, int(150 * s), color=GOLD, lw=3, runes=False, seed=11)
    return img


def ridge(img, ybase, color=(16, 10, 38), glow_color=MAGENTA):
    """A dark chrome ridge the traveller stands on."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(0, ybase + 60), (300, ybase - 90), (760, ybase - 40), (W, ybase + 110), (W, H), (0, H)],
              fill=color + (255,))
    d.line([(300, ybase - 90), (760, ybase - 40)], fill=glow_color + (140,), width=3)
    blurred = layer.filter(ImageFilter.GaussianBlur(3))
    img.paste(blurred, (0, 0), blurred)
    return img


def ground_mist(img, ybase, color=MAGENTA):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(14):
        x = (k * 173) % W
        r = 120 + (k * 37) % 160
        d.ellipse([x - r, ybase - 30, x + r, ybase + 120], fill=color + (26,))
    layer = layer.filter(ImageFilter.GaussianBlur(36))
    img.paste(layer, (0, 0), layer)
    return img


def aurora(img, seed=5):
    """Bands of aurora light across the upper sky."""
    rng = np.random.RandomState(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for band in range(3):
        col = [CYAN, MAGENTA, (140, 120, 255)][band]
        pts = []
        y0 = 260 + band * 170
        for x in range(0, W + 60, 60):
            pts.append((x, y0 + rng.randint(-40, 40)))
        for x in range(W, -60, -60):
            pts.append((x, y0 + 130 + rng.randint(-40, 40)))
        d.polygon(pts, fill=col + (52,))
    layer = layer.filter(ImageFilter.GaussianBlur(42))
    img.paste(layer, (0, 0), layer)
    return img


def shooting_star(img, x0, y0, x1, y1):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.line([x0, y0, x1, y1], fill=(255, 255, 255, 235), width=4)
    d.line([x0, y0, (x0 + x1) // 2, (y0 + y1) // 2], fill=(160, 220, 255, 160), width=8)
    d.ellipse([x1 - 8, y1 - 8, x1 + 8, y1 + 8], fill=(255, 255, 255, 255))
    layer = layer.filter(ImageFilter.GaussianBlur(3))
    img.paste(layer, (0, 0), layer)
    return img


# ---- the eight shots --------------------------------------------------------
def shot1():
    """Opening: the traveller on a chrome ridge under a ringed chrome planet."""
    img = vgrad((8, 5, 26), (30, 14, 62), (74, 28, 110))
    img = nebula(img, 11, [MAGENTA, (120, 60, 255), CYAN])
    img = stars(img, 21, 520)
    img = shooting_star(img, 120, 300, 330, 430)
    img = chrome_sphere(img, 540, 560, 330)
    img = chrome_torus(img, 540, 560, 470, 92)
    img = ridge(img, 1560)
    img = ground_mist(img, 1560)
    img = traveller(img, 540, 1560, scale=1.0)
    return img


def shot2():
    """The crystal field: walking among glowing shards under aurora bands."""
    img = vgrad((10, 6, 34), (34, 16, 74), (86, 30, 118))
    img = nebula(img, 23, [(150, 60, 255), CYAN, MAGENTA])
    img = stars(img, 31, 460)
    img = aurora(img, 5)
    img = ridge(img, 1620)
    for x, h, wdt, col, sd in [(140, 420, 130, CYAN, 3), (300, 640, 170, (140, 120, 255), 4),
                               (880, 560, 150, CYAN, 5), (1010, 380, 120, MAGENTA, 6),
                               (60, 300, 110, (140, 120, 255), 7)]:
        img = crystal(img, x, 1620, h, wdt, color=col, seed=sd)
    img = ground_mist(img, 1620, color=CYAN)
    img = traveller(img, 540, 1620, scale=0.92)
    return img


def shot3():
    """Close-up: the hooded traveller, eyes glowing, a great sigil behind."""
    img = vgrad((12, 6, 30), (44, 18, 84), (96, 32, 120))
    img = nebula(img, 37, [MAGENTA, (120, 60, 255), GOLD])
    img = stars(img, 41, 380)
    img = sigil(img, 540, 700, 430, color=CYAN, lw=5)
    img = sigil(img, 540, 700, 250, color=GOLD, lw=3, runes=False, seed=9)
    img = traveller(img, 540, 1700, scale=1.55, staff=False, halo=False)
    return img


def shot4():
    """Chrome geometry: a floating torus and pyramids over a nebula sea."""
    img = vgrad((8, 5, 28), (28, 14, 66), (70, 26, 104))
    img = nebula(img, 53, [CYAN, MAGENTA, (120, 60, 255)])
    img = stars(img, 59, 500)
    img = chrome_torus(img, 540, 620, 380, 130)
    img = chrome_sphere(img, 540, 620, 130, bands=False)
    # chrome pyramids
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for (px, py, ps) in [(220, 1180, 190), (860, 1240, 150)]:
        d.polygon([(px, py - ps), (px - ps, py), (px + ps, py)], fill=(200, 210, 235, 235))
        d.polygon([(px, py - ps), (px + ps, py), (px, py)], fill=(120, 130, 175, 235))
        d.line([(px, py - ps), (px, py)], fill=(255, 255, 255, 230), width=3)
    layer = layer.filter(ImageFilter.GaussianBlur(2))
    img.paste(layer, (0, 0), layer)
    img = ridge(img, 1640)
    img = ground_mist(img, 1640)
    img = traveller(img, 540, 1640, scale=0.8, staff=True)
    return img


def shot5():
    """The crossing: a bridge of light over the void, a portal ahead."""
    img = vgrad((6, 4, 24), (24, 12, 58), (60, 22, 96))
    img = nebula(img, 67, [(120, 60, 255), MAGENTA, CYAN])
    img = stars(img, 71, 560)
    # portal ring high in the sky
    img = sigil(img, 540, 480, 260, color=GOLD, lw=5)
    img = chrome_sphere(img, 540, 480, 120, bands=False)
    # light bridge
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(430, 1920), (650, 1920), (600, 700), (480, 700)], fill=(90, 200, 255, 120))
    d.line([(540, 1920), (540, 700)], fill=(255, 255, 255, 200), width=4)
    for k in range(9):
        y = 800 + k * 130
        t = (y - 700) / 1220
        wdt = 60 + t * 90
        d.line([540 - wdt, y, 540 + wdt, y], fill=(190, 240, 255, 170), width=4)
    layer = layer.filter(ImageFilter.GaussianBlur(3))
    img.paste(layer, (0, 0), layer)
    img = traveller(img, 540, 1560, scale=0.95)
    return img


def shot6():
    """The choir of stars: staff raised, the orb bursts, sigil rings expand."""
    img = vgrad((10, 6, 32), (38, 16, 80), (90, 30, 116))
    img = nebula(img, 83, [MAGENTA, CYAN, GOLD])
    img = stars(img, 89, 620)
    img = sigil(img, 540, 760, 520, color=CYAN, lw=5)
    img = sigil(img, 540, 760, 330, color=MAGENTA, lw=4, runes=False, seed=13)
    # burst of light from the staff orb
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ox, oy = 745, 900
    for k in range(16):
        a = 2 * math.pi * k / 16
        L = 300 + (k % 3) * 90
        d.line([ox, oy, ox + L * math.cos(a), oy + L * math.sin(a)],
               fill=(255, 240, 190, 150), width=5)
    d.ellipse([ox - 60, oy - 60, ox + 60, oy + 60], fill=(255, 250, 220, 255))
    layer = layer.filter(ImageFilter.GaussianBlur(6))
    img.paste(layer, (0, 0), layer)
    img = ridge(img, 1620)
    img = ground_mist(img, 1620, color=GOLD)
    img = traveller(img, 540, 1620, scale=1.0)
    return img


def shot7():
    """The portal: a radiant star-gate between chrome monoliths."""
    img = vgrad((8, 5, 26), (30, 14, 64), (78, 28, 108))
    img = nebula(img, 97, [(120, 60, 255), MAGENTA, CYAN])
    img = stars(img, 101, 540)
    # monoliths
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for (mx, mw, mh) in [(90, 130, 900), (860, 130, 980)]:
        d.polygon([(mx, 1920), (mx, 1920 - mh), (mx + mw, 1920 - mh), (mx + mw, 1920)],
                  fill=(24, 18, 52, 255))
        d.line([(mx + mw, 1920 - mh), (mx + mw, 1920)], fill=CYAN + (170,), width=4)
    layer = layer.filter(ImageFilter.GaussianBlur(2))
    img.paste(layer, (0, 0), layer)
    # the gate: bright vertical oval of light
    img = sigil(img, 540, 820, 420, color=GOLD, lw=5)
    gate = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gate)
    gd.ellipse([400, 420, 680, 1220], fill=(255, 244, 200, 235))
    gd.ellipse([440, 480, 640, 1160], fill=(255, 255, 255, 255))
    gate = gate.filter(ImageFilter.GaussianBlur(10))
    img.paste(gate, (0, 0), gate)
    img = ridge(img, 1640)
    img = traveller(img, 540, 1640, scale=0.9)
    return img


def shot8():
    """Remembered: the opening framing returns — traveller, planet, star in hand."""
    img = vgrad((8, 5, 26), (30, 14, 62), (74, 28, 110))
    img = nebula(img, 11, [MAGENTA, (120, 60, 255), CYAN])
    img = stars(img, 21, 520)
    img = shooting_star(img, 760, 260, 950, 380)
    img = chrome_sphere(img, 540, 560, 330)
    img = chrome_torus(img, 540, 560, 470, 92)
    img = ridge(img, 1560)
    img = ground_mist(img, 1560)
    img = traveller(img, 540, 1560, scale=1.0, staff=False)
    # a small star held up in the traveller's hand
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    hx, hy = 700, 1080
    for k in range(8):
        a = math.pi * k / 4
        L = 70 if k % 2 == 0 else 26
        d.line([hx, hy, hx + L * math.cos(a), hy + L * math.sin(a)],
               fill=(255, 240, 190, 255), width=6)
    d.ellipse([hx - 26, hy - 26, hx + 26, hy + 26], fill=(255, 250, 230, 255))
    layer = layer.filter(ImageFilter.GaussianBlur(3))
    img.paste(layer, (0, 0), layer)
    # title
    draw = ImageDraw.Draw(img, "RGBA")
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 96)
        sub_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
    except OSError:
        title_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()
    title = "ASTRAL AGE"
    tw = draw.textlength(title, font=title_font)
    draw.text(((W - tw) / 2, 1690), title, font=title_font,
              fill=(245, 240, 255, 255), stroke_width=2, stroke_fill=(120, 60, 200, 255))
    sub = "one minute of star magic"
    sw = draw.textlength(sub, font=sub_font)
    draw.text(((W - sw) / 2, 1805), sub, font=sub_font, fill=(200, 220, 255, 230))
    return img


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]


# ---- original synth-pad score ------------------------------------------------
def synth_audio(path, seconds=60.0, sr=44100):
    """Slow synth pads: Am9 -> Fmaj7 -> Cmaj7 -> G6, one chord per 15 s,
    detuned saws approximated by stacked sines, plus a soft sparkle arpeggio
    and a sub-bass root. Fully synthesized, no samples."""
    chords = [
        [110.00, 164.81, 220.00, 261.63, 329.63],   # Am9
        [87.31, 174.61, 220.00, 261.63, 329.63],   # Fmaj7
        [130.81, 164.81, 196.00, 246.94, 329.63],  # Cmaj7
        [98.00, 146.83, 196.00, 246.94, 293.66],   # G6
    ]
    t = np.arange(int(seconds * sr), dtype=np.float32) / sr
    out = np.zeros_like(t)
    seg = seconds / len(chords)
    for ci, freqs in enumerate(chords):
        lo, hi = ci * seg, (ci + 1) * seg
        m = (t >= lo) & (t < hi)
        tt = t[m] - lo
        env = np.minimum(1.0, tt / 2.5) * np.minimum(1.0, (seg - tt) / 3.0)
        env = env ** 1.5
        for f in freqs:
            for det in (-1.5, 0.0, 1.5):
                out[m] += 0.05 * np.sin(2 * np.pi * (f + det) * tt) * env
                out[m] += 0.022 * np.sin(2 * np.pi * 2 * (f + det) * tt) * env
        # slow shimmer: gentle tremolo on the pad
        out[m] *= 1.0 + 0.12 * np.sin(2 * np.pi * 0.11 * tt)
        # sub-bass root
        out[m] += 0.06 * np.sin(2 * np.pi * freqs[0] / 2 * tt) * env
    # sparkle arpeggio: soft sine plucks, pentatonic, every 0.75 s
    penta = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
    rng = np.random.RandomState(4)
    for k in range(int(seconds / 0.75)):
        start = k * 0.75 + rng.uniform(0, 0.2)
        f = penta[rng.randint(0, len(penta))]
        i0 = int(start * sr)
        ln = int(0.9 * sr)
        if i0 + ln > len(t):
            break
        tt = np.arange(ln, dtype=np.float32) / sr
        pluck = 0.05 * np.exp(-tt * 4.0) * np.sin(2 * np.pi * f * tt)
        out[i0:i0 + ln] += pluck
    # fade in/out, normalize, stereo with a slow width wobble
    fade = np.minimum(1.0, t / 1.5) * np.minimum(1.0, (seconds - t) / 2.5)
    out *= fade
    out /= max(1e-6, np.max(np.abs(out))) * 1.05
    wob = 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t)
    stereo = np.stack([out * (0.85 + 0.15 * wob), out * (1.0 - 0.15 * wob)], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---- assembly ----------------------------------------------------------------
def run(cmd, **kw):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


def build_video():
    stills = [os.path.join(FRAMES, f"shot-{i}.png") for i in range(8)]
    seg = 8.0
    fade = 0.6
    clips = []
    for i, p in enumerate(stills):
        c = os.path.join(FRAMES, f"clip-{i}.mp4")
        if os.path.exists(c):
            os.remove(c)
        zoom = ("zoompan=z='min(zoom+0.00045,1.09)':x='iw/2-(iw/zoom/2)':"
                "y='ih/2-(ih/zoom/2)':d=192:s=1080x1920:fps=24")
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", p,
             "-vf", zoom, "-t", str(seg), "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-r", "24", c])
        clips.append(c)

    # xfade chain: offsets 7.4, 14.8, 22.2, 29.6, 37.0, 44.4, 51.8
    wav = os.path.join(FRAMES, "score.wav")
    synth_audio(wav, 60.0)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for c in clips:
        cmd += ["-i", c]
    cmd += ["-i", wav]
    filt = "[0:v][1:v]xfade=transition=fade:duration=0.6:offset=7.4[v1]"
    for k in range(2, 8):
        off = 7.4 + (k - 1) * (seg - fade)
        filt += f";[v{k-1}][{k}:v]xfade=transition=fade:duration=0.6:offset={off:.1f}[v{k}]"
    # total = 59.8 s; pad the tail to 60.0 s with a freeze of the last frame
    filt += ";[v7]tpad=stop_duration=0.2[vout]"
    cmd += ["-filter_complex", filt, "-map", "[vout]", "-map", "8:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            os.path.join(OUT, "video.mp4")]
    run(cmd)
    # keyframes sheet with the exact commands from the brief
    video = os.path.join(OUT, "video.mp4")
    d = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video], text=True).strip()
    print("duration:", d)
    for i in range(8):
        t = subprocess.check_output(
            ["awk", "-v", f"i={i}", "-v", f"d={d}",
             "BEGIN { printf \"%.3f\", (i + 0.5) * d / 8 }"], text=True).strip()
        run(["ffmpeg", "-v", "error", "-y", "-ss", t, "-i", video, "-frames:v", "1",
             "-vf", "scale=248:441:force_original_aspect_ratio=decrease,"
                    "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
             os.path.join(FRAMES, f"still-{i}.png")])
    run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(FRAMES, "still-%d.png"),
         "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
         os.path.join(OUT, "keyframes.jpg")])
    print("video:", video)
    print("keyframes:", os.path.join(OUT, "keyframes.jpg"))


if __name__ == "__main__":
    os.makedirs(FRAMES, exist_ok=True)
    for i, fn in enumerate(SHOTS):
        p = os.path.join(FRAMES, f"shot-{i}.png")
        print(f"rendering shot {i + 1}/8 ...", flush=True)
        fn().save(p)
    build_video()
