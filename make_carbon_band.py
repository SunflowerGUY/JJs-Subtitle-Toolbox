"""Draws carbon_band.png, the band under the picture that holds the subtitles
(Save Video with Subtitle Band). All our own drawing, no outside artwork.

    python make_carbon_band.py [holes|honeycomb] [out.png]

Round perforations, or a honeycomb, with a soft spotlight: brightest in the
middle, fading to dark at the edges (Adrian, 11 Nov 2026). 1920 x 180: the app
scales it to the width of each film.
"""
import sys

import numpy as np
from PIL import Image

W, H = 1920, 180
SS = 4                          # drawn 4x too big, then shrunk, for clean edges
PITCH = 9.0                     # from one hole to the next, in final pixels

pattern = sys.argv[1] if len(sys.argv) > 1 else "holes"
out = sys.argv[2] if len(sys.argv) > 2 else "carbon_band.png"

R = PITCH / np.sqrt(3) * SS
ys, xs = np.mgrid[0:H * SS, 0:W * SS].astype(np.float64)

# Each pixel -> the centre of the nearest cell (a staggered grid of hexagons).
q = (np.sqrt(3) / 3 * xs - ys / 3) / R
r = (2 / 3 * ys) / R
s = -q - r
rq, rr, rs = np.round(q), np.round(r), np.round(s)
dq, dr, ds = np.abs(rq - q), np.abs(rr - r), np.abs(rs - s)
fix_q = (dq > dr) & (dq > ds)
fix_r = (~fix_q) & (dr > ds)
rq[fix_q] = -rr[fix_q] - rs[fix_q]
rr[fix_r] = -rq[fix_r] - rs[fix_r]
dx = (xs - R * np.sqrt(3) * (rq + rr / 2)) / R
dy = (ys - R * 1.5 * rr) / R

if pattern == "honeycomb":
    edge = np.clip(np.maximum.reduce([np.abs(dx) * 2 / np.sqrt(3), np.abs(dx / np.sqrt(3) + dy),
                                      np.abs(dx / np.sqrt(3) - dy)]), 0, 1)
    bevel = np.clip((edge - 0.45) / 0.55, 0, 1) ** 1.5
    value = 36.0 + 15.0 * (-dx * 0.6 - dy * 0.8) * bevel - 22.0 * np.clip((edge - 0.86) / 0.14, 0, 1)
else:
    rho = np.hypot(dx, dy)
    HOLE = 0.60
    inside = 1 - np.clip((rho - HOLE + 0.05) / 0.10, 0, 1)      # 1 in the hole, 0 on the metal
    value = 40.0 - 28.0 * inside
    # The rim of each hole: light from the upper left catches its lower right edge.
    rim = np.exp(-((rho - HOLE) / 0.10) ** 2)
    facing = (dx * 0.6 + dy * 0.8) / np.maximum(rho, 1e-6)
    value += rim * (8.0 + 18.0 * facing)

# The spotlight: wide across the band, and only a little fall-off top to bottom,
# because the band is so much wider than it is tall.
u = xs / (W * SS) - 0.5
v = ys / (H * SS) - 0.5
spot = np.exp(-((u / 0.33) ** 2 + (v / 0.95) ** 2))
value *= 0.42 + 0.95 * spot

img = Image.fromarray(np.clip(value, 4, 90).astype(np.uint8), "L").resize((W, H), Image.LANCZOS)
img.convert("RGB").save(out)
arr = np.asarray(img)
left, mid = arr[:, :200].mean(), arr[:, 860:1060].mean()
print(f"{out}: {W}x{H}  edge average {left:.1f}  middle average {mid:.1f}  brightest {arr.max()}")
