#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Pure-stdlib rasterizer: draws a 1024x1024 PNG of a cat caught sitting on a
keyboard, one paw raised in denial, the other still planted on DELETE,
gibberish glowing on the monitor behind it.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def set_px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def rect(x0, y0, x1, y1, c):
    x0, x1 = max(0, int(x0)), min(W, int(x1))
    y0, y1 = max(0, int(y0)), min(H, int(y1))
    row = bytes(c) * max(0, x1 - x0)
    for y in range(y0, y1):
        i = (y * W + x0) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        if not 0 <= y < H:
            continue
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        rect(cx - dx, y, cx + dx, y + 1, c)


def ring(cx, cy, rx, ry, thick, c, tilt=0.0):
    # tilted ellipse outline, stamped with small discs
    steps = 220
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        x = cx + ex * math.cos(tilt) - ey * math.sin(tilt)
        y = cy + ex * math.sin(tilt) + ey * math.cos(tilt)
        ellipse(x, y, thick, thick, c)


def poly(points, c):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        if not 0 <= y < H:
            continue
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(nodes[i], y, nodes[i + 1], y + 1, c)


def line(x1, y1, x2, y2, thick, c):
    dist = max(1, int(math.hypot(x2 - x1, y2 - y1)))
    r = thick / 2
    for i in range(dist + 1):
        t = i / dist
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, c)


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, c)


def arc(cx, cy, rx, ry, a0, a1, thick, c):
    steps = max(8, int(abs(a1 - a0) * 60))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                thick / 2, thick / 2, c)


# --- tiny 5x7 bitmap font (only the glyphs the scene needs) ---
FONT = {
    'a': ["     ", "     ", " ####", "    #", " ####", "#   #", " ####"],
    's': ["     ", "     ", " ####", "#    ", " ### ", "    #", "#### "],
    'd': ["    #", "    #", " ####", "#   #", "#   #", "#   #", " ####"],
    'f': ["  ## ", " #   ", "#####", " #   ", " #   ", " #   ", " #   "],
    'g': ["     ", "     ", " ####", "#   #", "#   #", " ####", "    #"],
    'h': ["#    ", "#    ", "# ## ", "##  #", "#   #", "#   #", "#   #"],
    'j': ["    #", "     ", "   ##", "    #", "    #", "#   #", " ### "],
    'k': ["#    ", "#    ", "#  # ", "# #  ", "##   ", "# #  ", "#  # "],
    'l': ["##   ", " #   ", " #   ", " #   ", " #   ", " #   ", "###  "],
    ';': ["     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", " #   "],
    'q': ["     ", "     ", " ####", "#   #", "#   #", " ####", "    #"],
    'w': ["     ", "     ", "#   #", "#   #", "# # #", "## ##", " # # "],
    'e': ["     ", "     ", " ### ", "#   #", "#####", "#    ", " ### "],
    'r': ["     ", "     ", "# ## ", "##  #", "#    ", "#    ", "#    "],
    't': [" #   ", " #   ", "#####", " #   ", " #   ", " #  #", "  #  "],
    'y': ["     ", "     ", "#   #", "#   #", " ####", "    #", " ### "],
    'u': ["     ", "     ", "#   #", "#   #", "#   #", "#  ##", " ## #"],
    'i': ["  #  ", "     ", " ##  ", "  #  ", "  #  ", "  #  ", " ### "],
    'o': ["     ", "     ", " ### ", "#   #", "#   #", "#   #", " ### "],
    'p': ["     ", "     ", "# ## ", "##  #", "#### ", "#    ", "#    "],
    '[': ["  ###", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  ###"],
    ']': ["###  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "###  "],
    'z': ["     ", "     ", "#####", "   # ", "  #  ", " #   ", "#####"],
    'x': ["     ", "     ", "#   #", " # # ", "  #  ", " # # ", "#   #"],
    'c': ["     ", "     ", " ####", "#    ", "#    ", "#    ", " ####"],
    'v': ["     ", "     ", "#   #", "#   #", "#   #", " # # ", "  #  "],
    'b': ["#    ", "#    ", "# ## ", "##  #", "#   #", "#   #", "#### "],
    'n': ["     ", "     ", "# ## ", "##  #", "#   #", "#   #", "#   #"],
    'm': ["     ", "     ", "## # ", "# # #", "# # #", "#   #", "#   #"],
    ',': ["     ", "     ", "     ", "     ", " ##  ", " ##  ", " #   "],
    '.': ["     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "],
    '/': ["    #", "    #", "   # ", "  #  ", " #   ", "#    ", "#    "],
    'D': ["#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "],
    'E': ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    'L': ["#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"],
    'T': ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    'A': [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    'S': [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "],
    '?': [" ### ", "#   #", "    #", "   # ", "  #  ", "     ", "  #  "],
    '!': ["  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "],
    ' ': ["     "] * 7,
}


def text(x, y, s, scale, c):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for gy, row in enumerate(glyph):
            for gx, px in enumerate(row):
                if px == '#':
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale, y + (gy + 1) * scale, c)
        cx += 6 * scale
    return cx


# --- palette ---
WALL = (38, 62, 84)
WALL2 = (30, 50, 70)
DESK = (122, 78, 48)
DESK_D = (96, 58, 34)
FRAME = (24, 26, 34)
SCREEN = (190, 240, 235)
SCREEN_D = (140, 215, 215)
INK = (18, 60, 80)
RED = (220, 48, 48)
ORANGE = (245, 150, 52)
ORANGE_D = (205, 105, 28)
CREAM = (255, 238, 205)
PINK = (250, 140, 160)
DARK = (40, 30, 26)
GOLD = (255, 205, 40)
KEY = (238, 240, 245)
KEY_D = (190, 196, 208)
KB = (52, 56, 70)
WHITE = (255, 255, 255)


def draw():
    # wall + desk
    for y in range(H):
        rect(0, y, W, y + 1, WALL if y < 800 else DESK)
    rect(0, 790, W, 812, DESK_D)
    # faint wall stripes
    for x in range(0, W, 128):
        rect(x, 0, x + 6, 790, WALL2)

    # ---- monitor (behind cat) ----
    rrect(66, 36, 958, 452, 26, FRAME)
    rrect(92, 62, 932, 406, 14, SCREEN)
    rect(92, 62, 932, 118, SCREEN_D)          # title bar
    for i, col in enumerate((RED, GOLD, (80, 200, 110))):
        ellipse(128 + i * 46, 90, 15, 15, col)
    text(300, 72, "asdfghjkl;;;;", 7, INK)    # big gibberish, title bar
    # gibberish lines across the glowing screen
    text(120, 138, "qwertyuiop[]", 9, INK)
    text(120, 222, "asdfghjkl;;;;", 9, INK)
    text(620, 306, "zxcvbnm", 7, RED)
    # blinking cursor block
    rect(120, 306, 168, 366, INK)
    # monitor stand (mostly hidden by cat)
    rect(462, 452, 562, 512, FRAME)
    ellipse(512, 520, 130, 20, FRAME)

    # ---- tail curling round the right side ----
    arc(760, 760, 150, 120, -1.2, 2.4, 64, ORANGE)
    arc(760, 760, 150, 120, -1.2, 2.4, 64, ORANGE)  # solid pass
    for a in (0.2, 0.9, 1.6):
        x = 760 + 150 * math.cos(a)
        y = 760 + 120 * math.sin(a)
        line(x - 18, y - 26, x + 18, y + 26, 16, ORANGE_D)
    ellipse(884, 668, 40, 40, CREAM)          # tail tip

    # ---- raised left arm ("wasn't me") ----
    line(330, 700, 196, 540, 92, ORANGE)
    line(330, 700, 196, 540, 92, ORANGE)

    # ---- body sitting down ----
    ellipse(512, 748, 272, 208, ORANGE)
    ellipse(512, 790, 168, 150, CREAM)        # belly
    # haunches
    ellipse(300, 840, 110, 96, ORANGE)
    ellipse(724, 840, 110, 96, ORANGE)

    # ---- keyboard foreground (cat sits ON it) ----
    poly([(52, 812), (972, 812), (1004, 1006), (20, 1006)], KB)
    # key rows left/right of the cat + front row in front of belly
    rows = [(828, 52), (884, 58), (942, 56)]
    for ri, (ky, kh) in enumerate(rows):
        x = 66 - ri * 6
        while x < 920:
            kw = 74
            if not (300 < x + kw // 2 < 724 and ri < 2):
                rrect(x, ky, x + kw, ky + kh, 10, KEY)
                rrect(x, ky + kh - 12, x + kw, ky + kh, 6, KEY_D)
            x += kw + 12
    # space bar front-centre
    rrect(330, 942, 640, 998, 12, KEY)
    rrect(330, 986, 640, 998, 6, KEY_D)
    # cat's butt planted ON the middle keys (drawn over the keyboard)
    ellipse(512, 846, 238, 92, ORANGE)
    ellipse(512, 858, 96, 62, CREAM)          # belly continues onto the keys
    ellipse(318, 896, 76, 44, ORANGE)         # hind paws splayed on the keys
    ellipse(706, 896, 76, 44, ORANGE)
    # the big DELETE key, glowing red, right where the paw lands;
    # its label sits below the paw so it stays readable
    rrect(712, 884, 964, 998, 12, RED)
    text(758, 954, "DELETE", 5, WHITE)

    # ---- planted right arm + paw ON the keys ----
    line(668, 700, 812, 866, 96, ORANGE)
    ellipse(828, 896, 86, 58, ORANGE)         # paw pressing DELETE
    for dx in (-52, -18, 18, 52):             # toe separations
        line(828 + dx, 866, 828 + dx, 902, 7, ORANGE_D)
    # impact starburst around the pressed key
    for a in (-2.6, -2.0, -1.4, -0.6, 0.1):
        x1 = 828 + 104 * math.cos(a)
        y1 = 896 + 76 * math.sin(a)
        x2 = 828 + 140 * math.cos(a)
        y2 = 896 + 104 * math.sin(a)
        line(x1, y1, x2, y2, 11, GOLD)

    # left front foot resting on keys too
    ellipse(212, 918, 82, 46, ORANGE)
    for dx in (-40, 0, 40):
        line(212 + dx, 892, 212 + dx, 922, 7, ORANGE_D)

    # ---- raised paw, palm out, toe beans ----
    ellipse(188, 500, 82, 92, ORANGE)
    ellipse(188, 522, 46, 40, PINK)           # main pad
    for dx, dy in ((-48, -52), (-16, -68), (16, -68), (48, -52)):
        ellipse(188 + dx, 500 + dy, 17, 22, PINK)

    # ---- head ----
    # ears
    poly([(322, 372), (300, 168), (470, 282)], ORANGE)
    poly([(702, 372), (724, 168), (554, 282)], ORANGE)
    poly([(340, 336), (330, 222), (428, 292)], PINK)
    poly([(684, 336), (694, 222), (596, 292)], PINK)
    ellipse(512, 470, 238, 202, ORANGE)
    # tabby forehead stripes
    for dx in (-92, -32, 32, 92):
        line(512 + dx, 292, 512 + dx * 0.8, 356, 20, ORANGE_D)
    # cheek stripes
    for sgn in (-1, 1):
        line(512 + sgn * 226, 500, 512 + sgn * 160, 516, 16, ORANGE_D)
        line(512 + sgn * 218, 556, 512 + sgn * 156, 560, 16, ORANGE_D)
    # cream muzzle
    ellipse(512, 580, 150, 96, CREAM)
    # eyes: huge, pupils slid sideways (looking away, denying)
    for sgn in (-1, 1):
        ex = 512 + sgn * 102
        ellipse(ex, 462, 62, 72, WHITE)
        ellipse(ex - 30, 442, 30, 38, DARK)   # pupil up-left
        ellipse(ex - 40, 428, 11, 13, WHITE)  # glint
        arc(ex, 462, 62, 72, math.pi * 1.05, math.pi * 1.95, 10, DARK)
    # raised innocent brows
    arc(410, 372, 62, 30, math.pi * 1.15, math.pi * 1.85, 13, DARK)
    arc(614, 372, 62, 30, math.pi * 1.15, math.pi * 1.85, 13, DARK)
    # nose + small "o" mouth
    poly([(486, 548), (538, 548), (512, 578)], PINK)
    ring(512, 616, 24, 28, 9, DARK)
    # whiskers
    for sgn in (-1, 1):
        for dy, tilt in ((-18, -26), (8, 0), (34, 26)):
            line(512 + sgn * 92, 578 + dy, 512 + sgn * 252, 578 + dy + tilt,
                 7, WHITE)
    # blush
    ellipse(352, 566, 40, 22, (250, 170, 150))
    ellipse(672, 566, 40, 22, (250, 170, 150))

    # ---- tilted halo (extra gag: innocence, slightly crooked) ----
    ring(512, 196, 118, 34, 15, GOLD, tilt=-0.22)
    for sx, sy in ((372, 150), (652, 128)):
        line(sx - 18, sy, sx + 18, sy, 8, GOLD)
        line(sx, sy - 18, sx, sy + 18, 8, GOLD)

    # ---- shocked computer mouse, bottom-left of desk ----
    ellipse(120, 742, 52, 66, (90, 96, 112))
    ellipse(120, 742, 52, 66, (90, 96, 112))
    rect(116, 692, 124, 736, DARK)
    ellipse(102, 756, 11, 14, WHITE)
    ellipse(138, 756, 11, 14, WHITE)
    ellipse(102, 760, 5, 7, DARK)
    ellipse(138, 760, 5, 7, DARK)
    ring(120, 788, 10, 12, 5, WHITE)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        write_png(os.path.join(out_dir, "entry.png"))
    except OSError:
        write_png(os.path.join(os.getcwd(), "entry.png"))


if __name__ == "__main__":
    main()
