#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded sofa cushion, no regrets.

Draws one editorial cartoon with nothing but the standard library: a small
span-filling rasteriser renders the scene at twice final size (for smooth
edges), box-downsamples it, and writes a PNG by hand with zlib/struct.
The dog sits proudly in the burst centre cushion, one paw raised in a calm
"wasn't me", eyes sliding sideways, a halo of cushion fluff over its head.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor

# ---------------------------------------------------------------- palette
INK = (59, 42, 32)
WALL_TOP = (250, 238, 210)
WALL_BOT = (240, 217, 176)
FLOOR = (176, 122, 74)
FLOOR_DARK = (148, 98, 58)
RUG = (188, 84, 62)
RUG_IN = (214, 122, 84)
SOFA = (46, 125, 120)
SOFA_LIGHT = (74, 156, 148)
SOFA_DARK = (32, 94, 92)
SOFA_DEEP = (24, 70, 70)
TEAR = (18, 48, 48)
GOLD = (232, 168, 84)
GOLD_LIGHT = (246, 196, 116)
GOLD_DARK = (196, 126, 54)
CREAM = (252, 236, 205)
FLUFF = (255, 253, 248)
FLUFF_SHADE = (214, 222, 232)
FLUFF_LINE = (178, 192, 208)
PINK = (232, 150, 140)
WOOD = (110, 72, 44)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Img:
    """RGB canvas at supersampled resolution, filled by horizontal spans."""

    def __init__(self):
        self.w = W * SS
        self.h = H * SS
        self.buf = bytearray(self.w * self.h * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, cx - dx, cx + dx, color)

    def ellipse_alpha(self, cx, cy, rx, ry, color, alpha):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            t = (yy - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            x0 = max(0, int(cx - dx))
            x1 = min(self.w - 1, int(cx + dx))
            base = (yy * self.w) * 3
            for xx in range(x0, x1 + 1):
                i = base + xx * 3
                for c in range(3):
                    self.buf[i + c] = int(self.buf[i + c] * (1 - alpha)
                                           + color[c] * alpha)

    def rrect(self, x, y, w, h, r, color):
        x, y, w, h, r = x * SS, y * SS, w * SS, h * SS, r * SS
        for yy in range(int(y), int(y + h)):
            dy = 0
            if yy < y + r:
                dy = (y + r) - yy
            elif yy > y + h - r:
                dy = yy - (y + h - r)
            inset = 0
            if dy:
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            self.span(yy, x + inset, x + w - inset - 1, color)

    def poly(self, points, color):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(max(0, int(min(ys))), min(self.h, int(max(ys)) + 1)):
            nodes = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], color)

    def line(self, points, width, color, closed=False):
        """Thick polyline: ribbon polygon plus round joints and caps."""
        pts = list(points)
        if closed:
            pts = pts + [pts[0]]
        left, right = [], []
        for i, (x, y) in enumerate(pts):
            if i == 0:
                dx, dy = pts[1][0] - x, pts[1][1] - y
            elif i == len(pts) - 1:
                dx, dy = x - pts[-2][0], y - pts[-2][1]
            else:
                dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln * width / 2, dx / ln * width / 2
            left.append((x + nx, y + ny))
            right.append((x - nx, y - ny))
        self.poly(left + right[::-1], color)
        for x, y in pts:
            self.ellipse(x, y, width / 2, width / 2, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * 24))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.line(pts, width, color)

    # outlined variants -------------------------------------------------
    def oellipse(self, cx, cy, rx, ry, color, ow=5):
        self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, INK)
        self.ellipse(cx, cy, rx, ry, color)

    def orrect(self, x, y, w, h, r, color, ow=5):
        self.rrect(x - ow / 2, y - ow / 2, w + ow, h + ow, r + ow / 2, INK)
        self.rrect(x, y, w, h, r, color)

    def opoly(self, points, color, ow=5):
        self.poly(points, color)
        self.line(points, ow, INK, closed=True)


def chaikin(points, rounds=3):
    """Corner-cut a closed polygon into a smooth blob outline."""
    pts = list(points)
    for _ in range(rounds):
        out = []
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            out.append((x0 * 0.75 + x1 * 0.25, y0 * 0.75 + y1 * 0.25))
            out.append((x0 * 0.25 + x1 * 0.75, y0 * 0.25 + y1 * 0.75))
        pts = out
    return pts


def bezier(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0]
                    + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1]
                    + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


# ------------------------------------------------------------------- fluff
# One puff cluster, reused at many scales: shadow blobs, white blobs, curls.
PUFFS = [(-0.85, 0.18, 0.42), (-0.45, -0.12, 0.55), (0.0, -0.28, 0.66),
         (0.48, -0.10, 0.56), (0.88, 0.20, 0.40), (-0.25, 0.22, 0.52),
         (0.30, 0.24, 0.50)]


def fluff(img, cx, cy, scale, flip=1, squash=0.78):
    for dx, dy, r in PUFFS:
        img.ellipse(cx + flip * dx * scale,
                    cy + dy * scale * squash + scale * 0.13,
                    r * scale, r * scale * squash, FLUFF_SHADE)
    for dx, dy, r in PUFFS:
        img.ellipse(cx + flip * dx * scale, cy + dy * scale * squash,
                    r * scale, r * scale * squash, FLUFF)
    # a few short, uneven curls so it reads as stuffing, not clouds
    for dx, dy, r, a0 in ((-0.42, -0.05, 0.30, 1.15), (0.08, -0.20, 0.34, 1.3),
                          (0.52, 0.02, 0.26, 1.05), (-0.05, 0.24, 0.30, 1.45)):
        img.arc(cx + flip * dx * scale, cy + dy * scale * squash,
                r * scale, r * scale * squash * 0.7,
                math.pi * a0, math.pi * (a0 + 0.55),
                max(2.0, scale * 0.035), FLUFF_LINE)


def stitches(img, points, color=CREAM):
    """Dashed seam along a polyline."""
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        ln = math.hypot(x1 - x0, y1 - y0)
        t = 4.0
        while t < ln - 6:
            a = t / ln
            b = min(1.0, (t + 11) / ln)
            img.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a),
                      (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)], 3.5, color)
            t += 22


# ------------------------------------------------------------------- scene
def draw_room(img):
    for yy in range(H):
        t = yy / H
        img.rect(0, yy, W, 1, lerp(WALL_TOP, WALL_BOT, t))
    # floor with plank seams
    img.rect(0, 786, W, H - 786, FLOOR)
    for i, yy in enumerate(range(812, H, 42)):
        img.rect(0, yy, W, 3, FLOOR_DARK)
        for xx in range((i * 173) % 340, W, 340):
            img.rect(xx, yy - 39, 3, 39, FLOOR_DARK)
    img.rect(0, 764, W, 24, (252, 244, 226))          # skirting board
    img.rect(0, 764, W, 4, (214, 190, 152))
    # rug
    img.ellipse(512, 912, 448, 96, INK)
    img.ellipse(512, 910, 444, 93, RUG)
    img.ellipse(512, 910, 372, 72, RUG_IN)
    img.ellipse(512, 910, 300, 54, RUG)
    img.ellipse(512, 910, 228, 38, RUG_IN)

    # crooked picture: the sofa, back when it was intact
    frame = [(84, 104), (282, 84), (296, 262), (98, 282)]
    img.opoly(frame, WOOD, 6)
    img.poly([(104, 122), (264, 105), (275, 244), (115, 261)], (198, 226, 232))
    img.rrect(128, 176, 128, 44, 16, SOFA)
    img.rrect(120, 198, 30, 44, 12, SOFA_DARK)
    img.rrect(234, 198, 30, 44, 12, SOFA_DARK)
    img.rrect(146, 212, 92, 30, 10, SOFA_LIGHT)
    img.ellipse(228, 140, 17, 17, (250, 205, 92))

    # crooked clock, hands stopped at the moment of the incident
    img.oellipse(838, 176, 74, 74, (252, 248, 238), 7)
    for k in range(12):
        a = k * math.pi / 6
        img.line([(838 + 58 * math.cos(a), 176 + 58 * math.sin(a)),
                  (838 + 66 * math.cos(a), 176 + 66 * math.sin(a))], 4, INK)
    img.line([(838, 176), (838, 128)], 7, INK)
    img.line([(838, 176), (878, 196)], 7, INK)
    img.ellipse(838, 176, 8, 8, RUG)


def draw_sofa(img):
    img.ellipse_alpha(512, 852, 440, 46, (90, 55, 30), 0.35)
    # legs
    for x in (150, 830):
        img.opoly([(x, 796), (x + 44, 796), (x + 36, 856), (x + 8, 856)], WOOD, 5)
    # backrest
    img.orrect(112, 352, 800, 330, 78, SOFA, 6)
    img.rrect(112, 352, 800, 60, 78, SOFA_LIGHT)       # top light
    img.rrect(112, 352, 800, 26, 78, SOFA)
    # back cushions with buttons
    for x in (150, 382, 614):
        img.orrect(x, 392, 216, 238, 42, SOFA_LIGHT, 4)
        img.rrect(x + 14, 406, 188, 60, 30, lerp(SOFA_LIGHT, (255, 255, 255), 0.16))
        for bx in (x + 58, x + 108, x + 158):
            for by in (468, 548):
                img.ellipse(bx, by, 7, 7, SOFA_DEEP)
    # seat base
    img.orrect(126, 636, 772, 176, 44, SOFA_DARK, 6)
    img.rrect(126, 636, 772, 34, 44, SOFA)
    # intact side seat cushions
    img.orrect(196, 618, 238, 92, 34, SOFA_LIGHT, 5)
    img.orrect(590, 618, 238, 92, 34, SOFA_LIGHT, 5)
    stitches(img, [(222, 640), (408, 640)])
    stitches(img, [(616, 640), (802, 640)])
    # the burst centre cushion: dark torn hollow
    hole = [(392, 648), (448, 622), (512, 640), (578, 620), (636, 650),
            (648, 700), (596, 728), (512, 716), (428, 730), (378, 698)]
    img.opoly(hole, TEAR, 5)
    # fabric flaps curling out of the tear
    flap_l = chaikin([(404, 656), (330, 612), (300, 660), (356, 700),
                      (402, 706)], 2)
    flap_r = chaikin([(622, 656), (700, 606), (734, 658), (674, 702),
                      (626, 706)], 2)
    img.opoly(flap_l, SOFA_LIGHT, 5)
    img.opoly(flap_r, SOFA_LIGHT, 5)
    img.poly(chaikin([(392, 668), (340, 640), (330, 672), (378, 696)], 2),
             CREAM)
    img.poly(chaikin([(634, 668), (688, 636), (698, 670), (648, 696)], 2),
             CREAM)
    stitches(img, [(368, 640), (322, 664)], SOFA_DEEP)
    stitches(img, [(660, 638), (706, 662)], SOFA_DEEP)
    # a torn strip hanging over the front, jagged end
    strip = [(486, 712), (540, 712), (536, 786), (522, 764), (508, 792),
             (494, 766), (488, 788)]
    img.opoly(strip, SOFA_LIGHT, 5)
    stitches(img, [(500, 724), (498, 764)], SOFA_DEEP)
    # arms, in front of everything sofa-ish
    for x in (66, 806):
        img.orrect(x, 496, 152, 316, 64, SOFA, 6)
        img.rrect(x + 12, 510, 128, 66, 52, SOFA_LIGHT)
        img.rrect(x + 12, 510, 128, 30, 52, lerp(SOFA_LIGHT, (255, 255, 255), 0.18))
        stitches(img, [(x + 30, 640), (x + 30, 756)], SOFA_DEEP)


def draw_dog(img):
    # tail sweeping out to the right, over the arm, wagging despite everything
    tail = bezier((624, 664), (764, 700), (852, 624), (836, 528), 28)
    img.line(tail, 52, INK)
    img.line(tail, 42, GOLD)
    img.line(bezier((648, 652), (756, 678), (828, 616), (826, 542), 24),
             16, GOLD_LIGHT)
    # (no wag arcs: against the sofa they read as scratches)

    # hind legs splayed either side of the fluff
    img.oellipse(372, 676, 86, 58, GOLD, 6)
    img.oellipse(652, 676, 86, 58, GOLD, 6)
    img.ellipse(348, 656, 52, 30, GOLD_LIGHT)
    img.ellipse(676, 656, 52, 30, GOLD_LIGHT)

    # proud pear-shaped body
    body = chaikin([(512, 408), (618, 452), (656, 574), (616, 700),
                    (512, 728), (408, 700), (368, 574), (406, 452)], 3)
    img.opoly(body, GOLD, 6)
    chest = chaikin([(512, 452), (576, 500), (588, 612), (544, 700),
                     (512, 712), (480, 700), (436, 612), (448, 500)], 3)
    img.poly(chest, CREAM)
    # chest fur zigzags
    for yy, half in ((540, 34), (586, 42), (632, 46)):
        img.line([(512 - half, yy), (512 - half // 2, yy + 18), (512, yy),
                  (512 + half // 2, yy + 18), (512 + half, yy)], 4,
                 (226, 200, 160))

    # planted front leg (viewer left), paw resting on the fluff
    img.line([(448, 548), (440, 668)], 58, INK)
    img.line([(448, 548), (440, 668)], 48, GOLD)
    img.oellipse(438, 694, 46, 30, GOLD_LIGHT, 5)
    for dx in (-18, 0, 18):
        img.line([(438 + dx, 682), (438 + dx, 700)], 4, GOLD_DARK)

    # raised front leg (viewer right): the universal "wasn't me"
    img.line([(584, 540), (700, 466)], 58, INK)
    img.line([(584, 540), (700, 466)], 48, GOLD)
    img.oellipse(732, 436, 50, 60, GOLD_LIGHT, 6)
    # paw pads facing the viewer
    img.ellipse(732, 458, 24, 19, (146, 92, 74))
    for dx, dy in ((-30, 420), (-11, 406), (10, 406), (30, 420)):
        img.ellipse(732 + dx, dy, 10, 13, (146, 92, 74))
    for r in (76, 98):  # denial wave arcs, cream against the teal sofa
        img.arc(732, 436, r, r, -0.55, 0.15, 5, CREAM)

    # floppy ears, wide and dark against the sofa so they read at a glance
    ear_l = chaikin([(438, 232), (348, 252), (312, 384), (344, 502),
                     (424, 514), (456, 402), (458, 290)], 3)
    ear_r = chaikin([(586, 232), (676, 252), (712, 384), (680, 502),
                     (600, 514), (568, 402), (566, 290)], 3)
    img.opoly(ear_l, GOLD_DARK, 6)
    img.opoly(ear_r, GOLD_DARK, 6)
    img.poly(chaikin([(414, 292), (358, 336), (362, 452), (412, 464),
                      (432, 362)], 3), lerp(GOLD_DARK, GOLD, 0.45))
    img.poly(chaikin([(610, 292), (666, 336), (662, 452), (612, 464),
                      (592, 362)], 3), lerp(GOLD_DARK, GOLD, 0.45))

    # head, chin up
    img.oellipse(512, 340, 152, 138, GOLD, 6)
    img.ellipse(452, 268, 84, 52, GOLD_LIGHT)          # forehead light
    img.ellipse(512, 340, 152, 138, GOLD)              # restore base
    img.ellipse(456, 262, 76, 44, GOLD_LIGHT)
    # muzzle
    img.oellipse(512, 414, 92, 64, CREAM, 5)
    img.oellipse(512, 382, 34, 24, (52, 38, 34), 4)     # nose
    img.ellipse(500, 374, 11, 7, (140, 120, 112))       # nose shine
    img.line([(512, 404), (512, 424)], 5, INK)
    # small, smug, utterly innocent smile, slid to one side
    img.arc(500, 420, 30, 20, math.pi * 0.15, math.pi * 0.75, 6, INK)
    img.arc(548, 420, 22, 15, math.pi * 0.25, math.pi * 0.8, 6, INK)
    # rosy cheeks
    img.ellipse_alpha(408, 408, 30, 18, PINK, 0.45)
    img.ellipse_alpha(616, 408, 30, 18, PINK, 0.45)

    # half-lidded eyes sliding sideways, away from the evidence
    for cx in (448, 576):
        img.oellipse(cx, 330, 30, 34, (255, 252, 246), 5)
        img.ellipse(cx - 16, 336, 14, 18, (46, 32, 26))
        img.ellipse(cx - 21, 328, 5, 6, (255, 255, 255))
        lid = [(cx + 31 * math.cos(math.pi + i * math.pi / 12),
                330 + 35 * math.sin(math.pi + i * math.pi / 12))
               for i in range(13)]
        img.poly(lid + [(cx + 31, 318), (cx - 31, 318)], GOLD)
        img.arc(cx, 330, 31, 35, math.pi * 1.08, math.pi * 1.92, 7, INK)
        img.line([(cx - 29, 319), (cx + 29, 319)], 6, INK)
    # raised innocent brows
    img.arc(448, 282, 34, 18, math.pi * 1.12, math.pi * 1.88, 7, GOLD_DARK)
    img.arc(576, 282, 34, 18, math.pi * 1.12, math.pi * 1.88, 7, GOLD_DARK)
    # forehead wrinkle of concern (for the cushion, obviously)
    img.arc(512, 258, 30, 12, math.pi * 1.15, math.pi * 1.85, 4, GOLD_DARK)


def draw_fluff_everywhere(img):
    # the mound the dog is planted in, low enough that the torn cushion,
    # its curled flaps and the intact side cushions stay in the story
    fluff(img, 512, 730, 148)
    fluff(img, 382, 742, 88, flip=-1)
    fluff(img, 646, 742, 88)
    fluff(img, 512, 776, 118, flip=-1, squash=0.66)
    # drifts on the seat and arms
    fluff(img, 262, 640, 50, squash=0.66)
    fluff(img, 764, 638, 46, flip=-1, squash=0.66)
    fluff(img, 142, 518, 42, squash=0.66)
    fluff(img, 882, 516, 40, flip=-1, squash=0.66)
    # drifts escaping across the floor and rug, flattened like real drifts
    fluff(img, 226, 856, 78, squash=0.58)
    fluff(img, 800, 860, 82, flip=-1, squash=0.58)
    fluff(img, 512, 892, 66, flip=-1, squash=0.58)
    fluff(img, 128, 942, 56, flip=-1, squash=0.58)
    fluff(img, 904, 946, 58, squash=0.58)
    fluff(img, 356, 956, 46, squash=0.58)
    fluff(img, 672, 960, 44, flip=-1, squash=0.58)
    # airborne puffs, still settling
    for cx, cy, s in ((232, 424, 34), (836, 352, 32), (310, 296, 24),
                      (728, 272, 22), (170, 648, 28), (862, 664, 28),
                      (408, 150, 20), (626, 134, 18)):
        fluff(img, cx, cy, s)
    # one tuft stuck on the ear, one on the tail tip
    fluff(img, 356, 462, 28)
    fluff(img, 836, 522, 26, flip=-1)
    # halo of fluff over a thin gold ring: an angel, clearly
    img.arc(512, 164, 122, 36, 0, math.pi * 2, 7, (214, 164, 62))
    for k in range(10):
        a = k / 10 * math.pi * 2
        hx = 512 + 122 * math.cos(a)
        hy = 164 + 36 * math.sin(a) - 8 * math.cos(a)
        fluff(img, hx, hy, 21)


def render():
    img = Img()
    draw_room(img)
    draw_sofa(img)
    draw_dog(img)
    draw_fluff_everywhere(img)
    # torn cushion flaps draped over the mound, cream undersides out,
    # so the burst seam itself is part of the joke and not buried in fluff
    for sx in (-1, 1):
        # each half of the burst cushion: rounded outer corners, a jagged
        # torn edge facing the dog, stuffing still escaping along the rip
        half = [(512 + sx * 292, 648), (512 + sx * 272, 626),
                (512 + sx * 196, 620), (512 + sx * 158, 640),
                (512 + sx * 182, 664), (512 + sx * 152, 690),
                (512 + sx * 180, 716), (512 + sx * 164, 740),
                (512 + sx * 250, 746), (512 + sx * 290, 726)]
        img.opoly(half, SOFA_LIGHT, 5)
        stitches(img, [(512 + sx * 276, 652), (512 + sx * 204, 644)],
                 SOFA_DEEP)
        for dy in (648, 678, 708, 732):
            fluff(img, 512 + sx * 166, dy, 26, flip=sx, squash=0.8)
    # the planted front leg angles down from the shoulder over the mound
    # to one neat paw; hind paws half-sunk either side. Composed.
    img.line([(408, 532), (438, 716)], 54, INK)
    img.line([(408, 532), (438, 716)], 44, GOLD)
    img.ellipse(410, 530, 40, 36, GOLD)      # shoulder blends into the body
    img.oellipse(444, 736, 48, 29, GOLD_LIGHT, 5)
    for dx in (-18, 0, 18):
        img.line([(444 + dx, 726), (444 + dx, 742)], 4, GOLD_DARK)
    for px in (330, 694):
        img.oellipse(px, 756, 50, 27, GOLD_LIGHT, 5)
        for dx in (-18, 0, 18):
            img.line([(px + dx, 747), (px + dx, 762)], 4, GOLD_DARK)
    fluff(img, 444, 772, 52, squash=0.55)
    fluff(img, 330, 784, 44, flip=-1, squash=0.55)
    fluff(img, 694, 784, 44, squash=0.55)
    return img


def downsample(img):
    """Box-average the supersampled canvas down to 1024x1024 RGB bytes."""
    src, sw = img.buf, img.w
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1]
                          + src[i1 + 4] + 2) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2]
                          + src[i1 + 5] + 2) >> 2
            o += 3
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample(render()))


if __name__ == "__main__":
    main()
