#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy — draws a cozy robot holding a cup of coffee.

Pure Python stdlib (zlib, struct, math). No randomness, no time, no
network. Renders at 2x (2048) and downsamples to 1024x1024, then writes
/output/entry.png.
"""
import math
import struct
import zlib

SS = 2            # supersample factor
W = 1024 * SS     # 2048
H = 1024 * SS
OUT = "/output/entry.png"

# ---- palette (warm, cozy) -------------------------------------------
BG_IN = (255, 243, 223)    # #FFF3DF
BG_OUT = (244, 214, 160)   # warm edge
GLOW = (255, 249, 236)
CREAM = (246, 231, 206)    # #F6E7CE robot metal
CREAM_DK = (232, 211, 172)
SAGE = (157, 184, 154)     # #9DB89A
SAGE_DK = (125, 156, 122)
TERRA = (217, 111, 74)     # #D96F4A
TERRA_DK = (190, 88, 54)
COFFEE = (107, 66, 38)     # #6B4226
COFFEE_LT = (138, 90, 51)
OUTLINE = (92, 64, 51)     # #5C4033 soft brown (never hard black)
DARK = (58, 42, 32)        # eyes
WHITE = (255, 255, 255)
CUP = (255, 248, 236)
BLUSH = (242, 165, 148)
STEAM = (232, 220, 200)
HEART = (217, 111, 74)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = [bytearray(w * 3) for _ in range(h)]

    def blend(self, x, y, color, alpha):
        """Alpha-blend one pixel. alpha 0..255."""
        if x < 0 or x >= self.w or y < 0 or y >= self.h:
            return
        if alpha >= 255:
            row = self.px[y]
            i = x * 3
            row[i] = color[0]
            row[i + 1] = color[1]
            row[i + 2] = color[2]
            return
        if alpha <= 0:
            return
        row = self.px[y]
        i = x * 3
        inv = 255 - alpha
        row[i] = (color[0] * alpha + row[i] * inv) // 255
        row[i + 1] = (color[1] * alpha + row[i + 1] * inv) // 255
        row[i + 2] = (color[2] * alpha + row[i + 2] * inv) // 255

    def hline(self, x0, x1, y, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        row = self.px[y]
        if alpha >= 255:
            n = x1 - x0 + 1
            row[x0 * 3:(x1 + 1) * 3] = bytes(color) * n
            return
        inv = 255 - alpha
        for x in range(x0, x1 + 1):
            i = x * 3
            row[i] = (color[0] * alpha + row[i] * inv) // 255
            row[i + 1] = (color[1] * alpha + row[i + 1] * inv) // 255
            row[i + 2] = (color[2] * alpha + row[i + 2] * inv) // 255

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        rx = float(rx)
        ry = float(ry)
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.hline(cx - dx, cx + dx, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=255):
        """Filled rounded rectangle."""
        r = min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        for y in range(int(y0), int(y1) + 1):
            if y < y0 + r:
                dy = (y0 + r) - y
                dx = r * math.sqrt(max(0.0, 1.0 - (dy / r) ** 2))
                self.hline(x0 + r - dx, x1 - r + dx, y, color, alpha)
            elif y > y1 - r:
                dy = y - (y1 - r)
                dx = r * math.sqrt(max(0.0, 1.0 - (dy / r) ** 2))
                self.hline(x0 + r - dx, x1 - r + dx, y, color, alpha)
            else:
                self.hline(x0, x1, y, color, alpha)

    def polygon(self, pts, color, alpha=255):
        """Scanline fill of a simple polygon."""
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    t = (y - y_a) / (y_b - y_a)
                    xs.append(x_a + t * (x_b - x_a))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.hline(xs[k], xs[k + 1], y, color, alpha)

    def capsule(self, x0, y0, x1, y1, width, color, alpha=255):
        """Thick round-capped line segment."""
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length == 0:
            self.circle(x0, y0, width / 2.0, color, alpha)
            return
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                      (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)],
                     color, alpha)
        self.circle(x0, y0, width / 2.0, color, alpha)
        self.circle(x1, y1, width / 2.0, color, alpha)

    def arc(self, cx, cy, r, a0, a1, width, color, alpha=255):
        """Stroke an arc (angles in degrees)."""
        steps = max(8, int(abs(a1 - a0) / 3))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        width / 2.0, color, alpha)

    def heart(self, cx, cy, s, color, alpha=255):
        """Small heart: two circles + a downward triangle."""
        self.circle(cx - s * 0.42, cy - s * 0.18, s * 0.5, color, alpha)
        self.circle(cx + s * 0.42, cy - s * 0.18, s * 0.5, color, alpha)
        self.polygon([(cx - s * 0.88, cy - s * 0.05),
                      (cx + s * 0.88, cy - s * 0.05),
                      (cx, cy + s * 0.95)], color, alpha)


def draw():
    c = Canvas(W, H)

    # ---- background: warm radial gradient (concentric rings) --------
    cx, cy, rmax = W / 2, H * 0.46, W * 0.72
    steps = 110
    for i in range(steps, 0, -1):
        t = i / steps
        col = lerp(BG_IN, BG_OUT, t * t)
        c.circle(cx, cy, rmax * t, col)
    # soft glow behind the robot
    c.ellipse(cx, H * 0.5, 820, 830, GLOW, 120)
    c.ellipse(cx, H * 0.5, 640, 660, GLOW, 110)

    # ---- ground shadow ----------------------------------------------
    c.ellipse(1024, 1690, 430, 62, (120, 84, 52), 70)

    # ---- feet --------------------------------------------------------
    for fx in (880, 1168):
        c.ellipse(fx, 1622, 128, 70, OUTLINE)
        c.ellipse(fx, 1622, 118, 60, CREAM_DK)
        c.ellipse(fx, 1608, 118, 52, CREAM)

    # ---- body --------------------------------------------------------
    c.rrect(692, 952, 1356, 1590, 150, OUTLINE)
    c.rrect(704, 964, 1344, 1578, 140, CREAM)
    # belly shading at the bottom
    c.rrect(704, 1420, 1344, 1578, 140, CREAM_DK, 90)
    # chest buttons (sage)
    for bx in (792, 1256):
        c.circle(bx, 1180, 34, OUTLINE)
        c.circle(bx, 1180, 26, SAGE)
        c.circle(bx - 8, 1172, 8, WHITE, 200)

    # ---- ears --------------------------------------------------------
    for ex in (700, 1348):
        c.circle(ex, 640, 58, OUTLINE)
        c.circle(ex, 640, 48, SAGE)
        c.circle(ex, 640, 24, SAGE_DK)

    # ---- head --------------------------------------------------------
    c.circle(1024, 620, 328, OUTLINE)
    c.circle(1024, 620, 318, CREAM)
    # soft top highlight on the dome
    c.ellipse(1024, 430, 240, 120, WHITE, 46)

    # ---- antenna + coffee-bean tip -----------------------------------
    c.capsule(1024, 300, 1024, 216, 18, OUTLINE)
    c.ellipse(1024, 180, 56, 72, OUTLINE)
    c.ellipse(1024, 180, 46, 62, COFFEE)
    c.ellipse(1024, 180, 30, 46, COFFEE_LT, 160)
    # bean crease
    c.arc(1024, 180, 40, 55, 305, 10, (58, 36, 20))

    # ---- face: big shiny eyes ----------------------------------------
    for ex in (895, 1153):
        c.ellipse(ex, 620, 80, 108, OUTLINE)
        c.ellipse(ex, 620, 70, 98, DARK)
        c.circle(ex - 22, 585, 28, WHITE)
        c.circle(ex + 24, 655, 12, WHITE, 220)
    # raised happy eyebrows
    c.arc(895, 505, 62, 195, 345, 15, OUTLINE)
    c.arc(1153, 505, 62, 195, 345, 15, OUTLINE)
    # blush cheeks
    c.ellipse(800, 752, 66, 38, BLUSH, 210)
    c.ellipse(1248, 752, 66, 38, BLUSH, 210)
    # warm little smile
    c.arc(1024, 690, 88, 25, 155, 16, OUTLINE)
    # tiny smile dimples
    c.circle(944, 748, 10, OUTLINE)
    c.circle(1104, 748, 10, OUTLINE)

    # ---- arms reaching to the cup ------------------------------------
    # left arm
    c.capsule(742, 1120, 902, 1300, 96, OUTLINE)
    c.capsule(742, 1120, 902, 1300, 78, SAGE)
    # right arm
    c.capsule(1306, 1120, 1146, 1300, 96, OUTLINE)
    c.capsule(1306, 1120, 1146, 1300, 78, SAGE)
    # little hands gripping the cup sides
    for hx in (892, 1156):
        c.circle(hx, 1312, 52, OUTLINE)
        c.circle(hx, 1312, 42, CREAM)

    # ---- coffee cup (held in front of the chest) ---------------------
    # saucer
    c.ellipse(1024, 1522, 238, 46, OUTLINE)
    c.ellipse(1024, 1522, 226, 36, SAGE)
    c.ellipse(1024, 1514, 226, 30, (178, 201, 175))
    # cup body (trapezoid)
    cup = [(862, 1240), (1186, 1240), (1146, 1500), (902, 1500)]
    c.polygon(cup, OUTLINE)
    cup_in = [(874, 1252), (1174, 1252), (1138, 1488), (910, 1488)]
    c.polygon(cup_in, CUP)
    # terracotta band
    band = [(868, 1342), (1180, 1342), (1168, 1412), (880, 1412)]
    c.polygon(band, TERRA)
    c.polygon([(868, 1342), (1180, 1342), (1176, 1368), (872, 1368)],
              TERRA_DK, 120)
    # handle (right side)
    c.arc(1196, 1370, 72, -70, 70, 40, OUTLINE)
    c.arc(1196, 1370, 72, -70, 70, 24, CUP)
    # coffee seen from above
    c.ellipse(1024, 1240, 164, 46, OUTLINE)
    c.ellipse(1024, 1240, 152, 38, COFFEE)
    c.ellipse(1000, 1232, 90, 20, COFFEE_LT, 170)

    # ---- steam rising, ending in a little heart ----------------------
    for (sx, sy, srx, sry, al) in [
            (1000, 1190, 42, 60, 150),
            (972, 1112, 40, 58, 145),
            (1006, 1036, 38, 56, 140),
            (984, 968, 34, 50, 135)]:
        c.ellipse(sx, sy, srx, sry, STEAM, al)
    c.heart(1000, 992, 54, HEART, 235)

    # ---- floating coffee beans (frame dressing) ----------------------
    for (bx, by, s, ang) in [(470, 900, 46, 25), (1578, 860, 42, -20),
                             (1560, 1300, 34, 15)]:
        c.ellipse(bx, by, s, s * 1.35, OUTLINE)
        c.ellipse(bx, by, s - 8, (s - 8) * 1.35, COFFEE)
        c.arc(bx, by, s * 0.8, 40 + ang, 320 + ang, 8, (58, 36, 20))
    # tiny sparkles
    for (sx, sy, r) in [(520, 620, 14), (1530, 560, 12), (420, 1250, 10),
                        (1620, 1080, 10)]:
        c.circle(sx, sy, r, TERRA, 200)
        c.circle(sx, sy, r // 2, WHITE, 220)

    return c


def downsample(c):
    """Box-average 2x2 -> 1024x1024 rows of RGB bytes."""
    out = []
    for y in range(0, H, SS):
        row = bytearray(1024 * 3)
        r0, r1 = c.px[y], c.px[y + 1]
        for x in range(0, W, SS):
            i0 = x * 3
            o = (x // SS) * 3
            row[o] = (r0[i0] + r0[i0 + 3] + r1[i0] + r1[i0 + 3] + 2) // 4
            row[o + 1] = (r0[i0 + 1] + r0[i0 + 4] + r1[i0 + 1] + r1[i0 + 4] + 2) // 4
            row[o + 2] = (r0[i0 + 2] + r0[i0 + 5] + r1[i0 + 2] + r1[i0 + 5] + 2) // 4
        out.append(bytes(row))
    return out


def write_png(rows, path):
    raw = b"".join(b"\x00" + r for r in rows)
    comp = zlib.compress(raw, 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    canvas = draw()
    rows = downsample(canvas)
    size = write_png(rows, OUT)
    print(f"wrote {OUT} ({size} bytes)")


if __name__ == "__main__":
    main()
