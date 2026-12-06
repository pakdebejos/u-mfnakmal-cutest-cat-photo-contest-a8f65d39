#!/usr/bin/env python3
"""Cutest Cat Photo Contest — entry program.

Draws one endearing kitten picture, a ginger kitten on a coral rug, reaching for a ball of blue yarn, with a small
signed-distance rasteriser in pure Python (no dependencies), and writes
it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
Deterministic: two runs produce byte-identical PNG files.
"""
import math, os, struct, zlib

W = H = 1024
SCENE = "a"

# ---------- tiny PNG writer ----------
def png_write(path, w, h, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    blob = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(blob)

# ---------- canvas with smooth shapes ----------
class Canvas:
    def __init__(self, w, h, top, bottom):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        for y in range(h):
            t = y / (h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            row = y * w * 3
            for x in range(w):
                i = row + x * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def blend(self, x, y, color, a):
        if 0 <= x < self.w and 0 <= y < self.h and a > 0.0:
            i = (y * self.w + x) * 3
            ia = 1.0 - a
            self.px[i] = int(self.px[i] * ia + color[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * ia + color[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * ia + color[2] * a)

    def _fill(self, bbox, dist, color):
        x0, y0, x1, y1 = bbox
        for y in range(max(0, y0), min(self.h, y1)):
            for x in range(max(0, x0), min(self.w, x1)):
                d = dist(x, y)
                a = 0.5 - d
                if a > 0.0:
                    self.blend(x, y, color, min(1.0, a))

    def circle(self, cx, cy, r, color):
        self._fill((int(cx - r - 2), int(cy - r - 2), int(cx + r + 3), int(cy + r + 3)),
                   lambda x, y: math.hypot(x - cx, y - cy) - r, color)

    def ellipse(self, cx, cy, rx, ry, color):
        m = max(rx, ry)
        self._fill((int(cx - rx - 2), int(cy - ry - 2), int(cx + rx + 3), int(cy + ry + 3)),
                   lambda x, y: (math.hypot((x - cx) / rx, (y - cy) / ry) - 1.0) * m, color)

    def triangle(self, p1, p2, p3, color):
        def sd(x, y):
            def seg(px, py, ax, ay, bx, by):
                vx, vy = px - ax, py - ay
                wx, wy = bx - ax, by - ay
                t = max(0.0, min(1.0, (vx * wx + vy * wy) / (wx * wx + wy * wy)))
                return math.hypot(vx - wx * t, vy - wy * t)
            d = min(seg(x, y, *p1, *p2), seg(x, y, *p2, *p3), seg(x, y, *p3, *p1))
            s = ((p2[0] - p1[0]) * (y - p1[1]) - (p2[1] - p1[1]) * (x - p1[0]))
            s2 = ((p3[0] - p2[0]) * (y - p2[1]) - (p3[1] - p2[1]) * (x - p2[0]))
            s3 = ((p1[0] - p3[0]) * (y - p3[1]) - (p1[1] - p3[1]) * (x - p3[0]))
            inside = (s >= 0 and s2 >= 0 and s3 >= 0) or (s <= 0 and s2 <= 0 and s3 <= 0)
            return -d if inside else d
        xs = [p1[0], p2[0], p3[0]]; ys = [p1[1], p2[1], p3[1]]
        self._fill((int(min(xs) - 2), int(min(ys) - 2), int(max(xs) + 3), int(max(ys) + 3)), sd, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        def sd(x, y):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
            qx, qy = abs(x - cx) - (hx - r), abs(y - cy) - (hy - r)
            return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r
        self._fill((x0 - 2, y0 - 2, x1 + 3, y1 + 3), sd, color)

    def line(self, x1, y1, x2, y2, wdt, color):
        def sd(x, y):
            vx, vy = x - x1, y - y1
            wx, wy = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, (vx * wx + vy * wy) / (wx * wx + wy * wy)))
            return math.hypot(vx - wx * t, vy - wy * t) - wdt / 2
        self._fill((int(min(x1, x2) - wdt), int(min(y1, y2) - wdt),
                    int(max(x1, x2) + wdt + 1), int(max(y1, y2) + wdt + 1)), sd, color)

CREAM = (255, 243, 224); PEACH = (255, 214, 178)
GINGER = (240, 165, 90); GINGER_D = (214, 128, 58); GINGER_L = (250, 196, 130)
WHITE = (255, 251, 245); PINK = (244, 154, 164); PINK_D = (226, 106, 122)
BROWN = (96, 58, 40); EYE = (64, 120, 74); EYE_D = (30, 62, 40)


def draw_cat(c, cx, cy, s, body=(168, 172, 182), dark=(128, 132, 142), belly=WHITE):
    # tail curled around the box side
    c.ellipse(cx + 330 * s, cy + 250 * s, 130 * s, 40 * s, body)
    c.circle(cx + 438 * s, cy + 232 * s, 38 * s, dark)
    # body (sitting loaf, broader than a kitten)
    c.ellipse(cx, cy + 200 * s, 265 * s, 195 * s, body)
    c.ellipse(cx, cy + 250 * s, 165 * s, 130 * s, belly)
    # tabby back stripes
    for dx in (-120, -40, 40, 120):
        c.line(cx + dx * s, cy + 60 * s, cx + dx * s, cy + 130 * s, 15 * s, dark)
    # paws tucked
    c.ellipse(cx - 140 * s, cy + 360 * s, 66 * s, 32 * s, body)
    c.ellipse(cx + 140 * s, cy + 360 * s, 66 * s, 32 * s, body)
    # ears
    c.triangle((cx - 200 * s, cy - 110 * s), (cx - 148 * s, cy - 268 * s), (cx - 38 * s, cy - 158 * s), body)
    c.triangle((cx + 200 * s, cy - 110 * s), (cx + 148 * s, cy - 268 * s), (cx + 38 * s, cy - 158 * s), body)
    c.triangle((cx - 164 * s, cy - 138 * s), (cx - 141 * s, cy - 218 * s), (cx - 80 * s, cy - 156 * s), PINK)
    c.triangle((cx + 164 * s, cy - 138 * s), (cx + 141 * s, cy - 218 * s), (cx + 80 * s, cy - 156 * s), PINK)
    # head
    c.circle(cx, cy, 218 * s, body)
    for dx, ln in ((-64, 56), (0, 72), (64, 56)):
        c.line(cx + dx * s, cy - 208 * s, cx + dx * s, cy - 208 * s + ln * s, 16 * s, dark)
    c.ellipse(cx, cy + 88 * s, 112 * s, 72 * s, belly)
    # calm green eyes, half-lidded and content
    for sgn in (-1, 1):
        ex = cx + sgn * 88 * s
        c.ellipse(ex, cy - 14 * s, 42 * s, 40 * s, EYE)
        c.ellipse(ex, cy - 14 * s, 19 * s, 26 * s, EYE_D)
        c.circle(ex - 12 * s, cy - 32 * s, 12 * s, WHITE)
        c.circle(ex + 11 * s, cy + 2 * s, 6 * s, WHITE)
    c.triangle((cx - 20 * s, cy + 50 * s), (cx + 20 * s, cy + 50 * s), (cx, cy + 72 * s), PINK_D)
    c.line(cx, cy + 72 * s, cx, cy + 88 * s, 6 * s, BROWN)
    c.line(cx, cy + 88 * s, cx - 24 * s, cy + 100 * s, 6 * s, BROWN)
    c.line(cx, cy + 88 * s, cx + 24 * s, cy + 100 * s, 6 * s, BROWN)
    for sgn in (-1, 1):
        c.ellipse(cx + sgn * 146 * s, cy + 52 * s, 33 * s, 18 * s, PINK)
        for k, dy in enumerate((-8, 14, 36)):
            c.line(cx + sgn * 114 * s, cy + (54 + dy) * s, cx + sgn * 258 * s, cy + (30 + dy * 2) * s, 5 * s, (210, 200, 190))

def box_scene(cx_off=0):
    c = Canvas(W, H, (226, 244, 238), (190, 228, 210))
    c.ellipse(512, 892, 440, 110, (170, 205, 185))
    # cardboard box the cat sits in
    c.rrect(212, 560, 824, 930, 10, (196, 150, 100))
    c.rrect(212, 560, 824, 640, 10, (214, 170, 118))
    c.rrect(150, 520, 262, 640, 8, (206, 160, 108))   # left flap
    c.rrect(762, 520, 874, 640, 8, (206, 160, 108))   # right flap
    draw_cat(c, 512 + cx_off, 400, 1.0)
    # packing peanuts
    for px, py in ((250, 880), (330, 910), (700, 905), (790, 872), (610, 922)):
        c.ellipse(px, py, 22, 12, WHITE)
    return c

def window_scene():
    c = Canvas(W, H, (250, 230, 200), (244, 204, 168))
    c.rrect(112, 92, 912, 700, 26, (150, 116, 88))
    c.rrect(140, 120, 884, 672, 18, (250, 214, 150))
    c.circle(720, 250, 88, (255, 226, 130))
    c.ellipse(320, 290, 116, 42, WHITE); c.ellipse(408, 276, 96, 36, WHITE)
    c.line(512, 120, 512, 672, 16, (150, 116, 88))
    c.line(140, 396, 884, 396, 16, (150, 116, 88))
    c.rrect(80, 668, 944, 724, 12, (176, 140, 104))
    draw_cat(c, 512, 452, 0.94)
    return c

def garden_scene():
    c = Canvas(W, H, (238, 248, 224), (206, 234, 188))
    c.ellipse(512, 884, 440, 116, (182, 212, 158))
    draw_cat(c, 470, 430, 1.0, body=(226, 176, 128), dark=(196, 142, 88))
    # fish treat bowl
    c.ellipse(790, 838, 116, 38, (120, 150, 200))
    c.rrect(676, 802, 904, 852, 20, (140, 172, 222))
    c.ellipse(790, 804, 110, 28, (250, 190, 170))
    for fx, fy, col in ((140, 850, PINK), (215, 898, (250, 196, 90)), (890, 908, PINK), (120, 762, (250, 196, 90))):
        for a in range(5):
            c.circle(fx + 16 * math.cos(a * 1.2566), fy + 16 * math.sin(a * 1.2566), 11, col)
        c.circle(fx, fy, 9, (250, 220, 120))
    return c

def main():
    scene = {"a": box_scene, "b": window_scene, "c": garden_scene}[SCENE]()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    png_write(os.path.join(out_dir, "entry.png"), W, H, scene.px)

if __name__ == "__main__":
    main()
