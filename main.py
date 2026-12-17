#!/usr/bin/env python3
"""Retro-futuristic mission patch for an autonomous night-shift operator.

Drawn pixel by pixel with the standard library only: supersampled shapes,
a hand-built 5x7 bitmap font for the lettering, and a hand-rolled PNG
encoder. No logos, no external assets. The chest clock reads 03:00,
the hour every autonomous operator knows by heart.
"""
import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor, box-downsampled at the end
W = SIZE * SS

# Retro mission-patch palette: cream and gold on deep navy.
CREAM = (238, 226, 199)
NAVY = (13, 27, 62)
NAVY_DEEP = (9, 18, 44)
GOLD = (242, 183, 64)
ORANGE = (232, 93, 47)
TEAL = (42, 180, 168)
TEAL_DARK = (18, 110, 108)
PAPER = (232, 220, 196)

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    " ": ("00000",) * 7,
}


class Canvas:
    """RGB pixel buffer; all coordinates are in final-image units."""

    def __init__(self):
        self.px = bytearray(W * W * 3)

    def put(self, x, y, color):
        if 0 <= x < W and 0 <= y < W:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(color)

    def fill(self, color):
        self.px[:] = bytes(color) * (W * W)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS)):
            for x in range(int(x0 * SS), int(x1 * SS)):
                self.put(x, y, color)

    def disc(self, cx, cy, r, color):
        cx, cy, r = cx * SS, cy * SS, r * SS
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.put(x, y, color)

    def ring(self, cx, cy, r, width, color):
        cx, cy, r, width = cx * SS, cy * SS, r * SS, width * SS
        lo, hi = r - width / 2, r + width / 2
        for y in range(int(cy - hi), int(cy + hi) + 1):
            for x in range(int(cx - hi), int(cx + hi) + 1):
                d = math.hypot(x - cx, y - cy)
                if lo <= d <= hi:
                    self.put(x, y, color)

    def rounded_rect(self, x0, y0, x1, y1, radius, color):
        for y in range(int(y0 * SS), int(y1 * SS)):
            for x in range(int(x0 * SS), int(x1 * SS)):
                fx, fy = x / SS, y / SS
                qx = min(max(fx, x0 + radius), x1 - radius)
                qy = min(max(fy, y0 + radius), y1 - radius)
                if math.hypot(fx - qx, fy - qy) <= radius:
                    self.put(x, y, color)

    def thick_line(self, x0, y0, x1, y1, width, color):
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * SS) + 1
        for s in range(steps + 1):
            t = s / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, color)

    def trapezoid(self, y_top, y_bottom, half_top, half_bottom, cx, color):
        for fy in range(int(y_top * SS), int(y_bottom * SS)):
            t = (fy / SS - y_top) / (y_bottom - y_top)
            half = (half_top + (half_bottom - half_top) * t) * SS
            for x in range(int(cx * SS - half), int(cx * SS + half)):
                self.put(x, fy, color)

    def star(self, cx, cy, r, color):
        """Four-point sparkle star."""
        for y in range(int((cy - r) * SS), int((cy + r) * SS) + 1):
            for x in range(int((cx - r) * SS), int((cx + r) * SS) + 1):
                dx, dy = abs(x / SS - cx), abs(y / SS - cy)
                if dx + dy <= r and (dx <= r * 0.28 or dy <= r * 0.28
                                     or dx + dy <= r * 0.45):
                    self.put(x, y, color)

    def ellipse_ring(self, cx, cy, rx, ry, tilt_deg, width, color):
        tilt = math.radians(tilt_deg)
        cos_t, sin_t = math.cos(tilt), math.sin(tilt)
        reach = rx + width
        for y in range(int((cy - reach) * SS), int((cy + reach) * SS) + 1):
            for x in range(int((cx - reach) * SS), int((cx + reach) * SS) + 1):
                dx, dy = x / SS - cx, y / SS - cy
                u = dx * cos_t + dy * sin_t
                v = -dx * sin_t + dy * cos_t
                d = math.hypot(u / rx, v / ry)
                if abs(d - 1.0) * ry <= width / 2:
                    self.put(x, y, color)

    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        for y in range(SIZE):
            for x in range(SIZE):
                for c in range(3):
                    total = 0
                    for dy in range(SS):
                        for dx in range(SS):
                            total += self.px[((y * SS + dy) * W + x * SS + dx) * 3 + c]
                    out[(y * SIZE + x) * 3 + c] = total // (SS * SS)
        return bytes(out)


def draw_text(cv, text, cx, top, scale, color):
    """Draw one straight line of bitmap lettering, centered on cx."""
    width = len(text) * 6 * scale - scale
    x = cx - width / 2
    for ch in text:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    cv.rect(x + gx * scale, top + gy * scale,
                            x + (gx + 1) * scale, top + (gy + 1) * scale, color)
        x += 6 * scale


def draw_arc_text(cv, text, cx, cy, radius, scale, color, spread_deg):
    """Letters standing on a circular arc, tops pointing outward."""
    n = len(text)
    for i, ch in enumerate(text):
        angle = math.radians(-90 - spread_deg / 2
                             + spread_deg * i / max(n - 1, 1))
        dir_x, dir_y = math.cos(angle), math.sin(angle)
        tan_x, tan_y = -dir_y, dir_x
        for gy, row in enumerate(FONT[ch]):
            for gx, bit in enumerate(row):
                if bit != "1":
                    continue
                lx = (gx - 2) * scale
                ly = (gy - 3) * scale
                px = cx + radius * dir_x + tan_x * lx - dir_x * ly
                py = cy + radius * dir_y + tan_y * lx - dir_y * ly
                cv.disc(px, py, scale * 0.74, color)


def build_patch():
    cv = Canvas()
    cv.fill(PAPER)
    # faint halftone dots on the cloth around the patch
    for gy in range(32, SIZE, 64):
        for gx in range(32, SIZE, 64):
            if math.hypot(gx - 512, gy - 512) > 478:
                cv.disc(gx, gy, 5, (214, 200, 168))

    # patch body: gold rim, navy field
    cv.disc(512, 512, 464, GOLD)
    cv.disc(512, 512, 442, NAVY)
    cv.ring(512, 512, 400, 5, TEAL_DARK)

    # retro horizon stripes, clipped to the field
    for i, (y, color) in enumerate([(596, TEAL), (628, GOLD), (660, ORANGE)]):
        half = math.sqrt(max(442 ** 2 - (y + 11 - 512) ** 2, 0))
        cv.rect(512 - half, y, 512 + half, y + 22, color)

    # stars and a crescent moon
    cv.disc(212, 428, 40, GOLD)
    cv.disc(238, 412, 36, NAVY)
    for sx, sy, sr in [(812, 430, 26), (858, 520, 18), (168, 548, 16),
                       (300, 262, 14), (724, 262, 14), (790, 330, 12)]:
        cv.star(sx, sy, sr, CREAM)

    # saturn ring sweeping behind the operator
    cv.ellipse_ring(512, 452, 332, 80, -12, 20, ORANGE)
    cv.ellipse_ring(512, 452, 332, 80, -12, 7, GOLD)

    # --- the operator ---
    cv.thick_line(512, 318, 512, 268, 13, GOLD)          # antenna
    cv.star(512, 244, 30, ORANGE)
    cv.rounded_rect(330, 424, 366, 512, 16, ORANGE)      # ears
    cv.rounded_rect(658, 424, 694, 512, 16, ORANGE)
    cv.rounded_rect(360, 312, 664, 584, 72, CREAM)       # head shell
    cv.rounded_rect(390, 344, 634, 552, 52, NAVY_DEEP)  # face screen
    cv.disc(462, 446, 27, TEAL)                          # eyes
    cv.disc(562, 446, 27, TEAL)
    cv.disc(470, 438, 9, CREAM)
    cv.disc(570, 438, 9, CREAM)
    for i in range(3):                                   # mouth grille
        cv.rect(462, 502 + i * 16, 562, 510 + i * 16, TEAL)
    cv.rect(480, 584, 544, 618, TEAL_DARK)               # neck
    cv.trapezoid(614, 742, 128, 216, 512, TEAL)          # shoulders
    cv.disc(322, 692, 46, ORANGE)                        # shoulder pads
    cv.disc(702, 692, 46, ORANGE)
    cv.rounded_rect(438, 638, 586, 742, 26, NAVY)        # chest panel
    cv.disc(512, 690, 41, CREAM)                         # chest clock: 03:00
    cv.ring(512, 690, 41, 6, GOLD)
    cv.thick_line(512, 690, 512, 662, 8, NAVY)           # minute hand up
    cv.thick_line(512, 690, 538, 690, 8, ORANGE)         # hour hand at 3
    cv.disc(512, 690, 7, NAVY)

    # --- lettering ---
    draw_arc_text(cv, "NIGHT SHIFT", 512, 512, 348, 10, CREAM, 104)
    draw_text(cv, "AUTONOMOUS OPERATOR", 512, 758, 4, TEAL)
    draw_text(cv, "03:00", 512, 800, 10, GOLD)
    cv.star(330, 834, 20, ORANGE)
    cv.star(694, 834, 20, ORANGE)

    # stitched edge, dashed ring over everything
    for deg in range(0, 360, 3):
        if deg % 6 == 0:
            a = math.radians(deg)
            cv.disc(512 + 420 * math.cos(a), 512 + 420 * math.sin(a), 5, CREAM)
    return cv


def write_png(path, rgb):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + rgb[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out is None:
        out = "/output" if os.path.isdir("/output") else "output"
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "entry.png")
    size = write_png(path, build_patch().downsample())
    print(f"mission patch written: {path} ({SIZE}x{SIZE} PNG, {size} bytes)")


if __name__ == "__main__":
    main()
