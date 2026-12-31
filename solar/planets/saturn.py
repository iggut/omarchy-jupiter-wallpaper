"""Saturn — world-class ringed gas giant, polar hexagon, and 9 dark-ink moons.

Follows the exact flat-cutout + dry-brush visual language, dual-clock cadence
(16 s slow atmosphere/rings/hexagon, 8 s fast moons/plume/storm/stars), and
perceptual ``ThemePalette`` contract established by ``5-jupiter``.

Zero hardcoded hex colors: every fill, stop, and stroke resolves from the
active Omarchy ``ThemePalette`` across dark, light, and monochrome themes.
"""

from __future__ import annotations

from math import atan2, ceil, copysign, cos, exp, hypot, pi, radians, sin, sqrt, tau
from pathlib import Path

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..lighting import Sun, render_planet_lighting, shadow_ink, subsolar_focus
from ..geometry import SYSTEM_FRAMES
from ..orbits import limb_outline, orbit_frame
from ..rings import Band, ring_half, stripe
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad, strokes
from ..surface import SurfaceMap, jet_stroke, moon_ground, moon_terrain, render_eye_pair, rotating_cloud
from ..theme import ThemePalette, mix

OBLATE = 0.92
POLAR_RY = RADIUS * OBLATE  # 204.24
RING_RY_RATIO = 0.255
# Radii are compressed into the existing medallion. Widen the thin cuts
# while preserving their order and the dominance of the Cassini Division.
# https://pds-rings.seti.org/saturn/saturn_rings_table.html
_SATURN_BANDS = (
    Band(239, 245, .12, "cut_shadow", .26),       # C ring, Colombo gap
    Band(245.8, 246.6, .14, "gold", .54),         # Titan ringlet
    Band(247.6, 264, .20, "chalk_dark", .37),
    Band(265.2, 266.1, .22, "cut_highlight", .66),  # Maxwell ringlet
    Band(267.4, 275, .25, "slate_3", .48),
    Band(275, 331, .80, "gold", .90),             # B ring
    Band(333.5, 334.6, .19, "peach", .69),        # Huygens and Laplace ringlets
    Band(338.5, 339.3, .13, "chalk", .47),
    Band(345, 374.4, .55, "chalk", .72),          # A ring, Encke gap
    Band(377.6, 382.1, .45, "blush", .68),        # Keeler gap
    Band(383.6, 385.5, .35, "cut_highlight", .66),
)
SATURN_RING_SHADOW_BANDS = tuple(b.caster for b in _SATURN_BANDS)

# Storm center in Saturn's oblate local coords
STORM_CX = -74.0
STORM_CY = -50.0

# latitude height (in oblate-scaled coords), half width, arc travelled per 16s loop,
# phase, wave amplitude, warm wash attr (or None)
SATURN_BELTS = [
    (-164, 3.2, 98, 1.4, 0.36, None),
    (-138, 6.8, 128, 4.1, 0.66, "gold"),
    (-104, 11.4, 156, 1.9, 0.92, "peach"),
    (-64, 7.8, 134, 3.2, 0.78, "gold"),
    (-22, 14.8, 170, 5.0, 1.00, "storm_rim"),
    (20, 9.2, 144, 0.8, 0.80, "peach"),
    (64, 10.8, 126, 2.7, 0.70, "gold"),
    (110, 8.8, 114, 4.4, 0.56, "peach"),
    (146, 7.6, 104, 1.7, 0.42, "gold"),
    (176, 5.4, 92, 3.5, 0.30, None),
]

SOLO_TILT = -11.0

# 9 Saturnian moons:
#   5 major hero moons (Titan, Enceladus, Iapetus, Rhea, Mimas)
#   4 minor stone companions (Tethys, Dione, Hyperion, Phoebe)
# Tuple: (x, y, r, angle, orbit_vec, kind, name)
MOONS = (
    (1168, 398, 28, -10, (-1.4, 1.5, 4.9, 2.1), "major", "titan"),
    (734, 466, 21, 7, (-1.7, -0.9, 3.6, 2.8), "major", "enceladus"),
    (1198, 492, 22, -8, (1.2, 1.6, 4.4, -2.0), "major", "iapetus"),
    (1122, 356, 19, 11, (-1.1, 1.4, 4.1, 1.8), "major", "rhea"),
    (768, 394, 17, -12, (-1.5, 1.1, 4.4, -1.7), "major", "mimas"),
    (710, 536, 13, 9, (-1.3, 1.0, 3.8, -1.9), "minor", "tethys"),
    (1174, 334, 13, -6, (1.4, 1.1, 3.7, 1.9), "minor", "dione"),
    (800, 342, 12, 14, (-1.6, -1.1, 4.5, 2.2), "minor", "hyperion"),
    (1226, 424, 10, -15, (1.5, 1.3, 4.0, -2.4), "minor", "phoebe"),
)

# Minor stone contours & traits: (contour_d, tint_attr, blink_frame, rx, ry, tilt, gx, gy)
MINOR_SPECS = {
    "tethys": (
        "M-24 -2 C-23 -14 -13 -21 -2 -21 Q4 -23 11 -20 C21 -16 25 -6 24 4 "
        "C23 15 14 21 5 21 Q-3 23 -12 20 C-21 17 -26 8 -24 -2Z",
        "ice", 52, 6.0, 6.5, -2, 1.2, 0.8,
    ),
    "dione": (
        "M-23 -5 Q-22 -16 -12 -19 C-2 -23 9 -21 18 -14 Q25 -7 24 3 "
        "C23 14 14 21 3 22 Q-9 23 -18 15 C-25 9 -25 1 -23 -5Z",
        "blush", 118, 5.9, 6.6, 3, -1.1, 0.9,
    ),
    "hyperion": (
        "M-25 2 C-26 -9 -17 -18 -9 -21 Q-2 -25 7 -19 C17 -21 26 -13 24 -2 "
        "Q27 7 18 15 C11 23 -3 24 -13 18 Q-23 15 -25 2Z",
        "gold", 162, 5.8, 6.2, -5, 1.3, 0.5,
    ),
    "phoebe": (
        "M-22 -7 C-19 -17 -9 -23 2 -21 Q10 -22 18 -14 C26 -8 25 4 19 13 "
        "Q12 22 0 21 C-12 22 -22 14 -24 5 Q-26 -1 -22 -7Z",
        "rose", 84, 6.1, 6.3, 4, -1.3, 0.4,
    ),
}

INTRO_ORDER = (7, 8, 5, 6, 4, 3, 2, 1, 0)

STARS = (
    (696, 424, 5.0),
    (834, 326, 3.2),
    (1078, 304, 4.0),
    (1240, 488, 5.0),
    (1042, 294, 3.0),
)


def _q(v: float) -> float:
  """Quantize trig/float values to prevent IEEE-754 boundary flips (0.00 vs -0.00)."""
  return 0.0 if abs(v) < 1e-7 else round(v, 8)


def _major_contour(idx: int) -> str:
  pts = []
  for k in range(180):
    t = k * pi / 90
    z = 24 + 0.52 * sin(3 * t + idx) + 0.28 * cos(5 * t - idx) + 0.19 * sin(8 * t + idx)
    pts.append(f"{z * cos(t):.3f},{z * sin(t) * 0.955:.3f}")
  return "M" + " ".join(pts) + "Z"


def _ellipse_x_limit(y: float) -> float:
  val = 1.0 - (y / POLAR_RY) ** 2
  return RADIUS * sqrt(max(0.0, val))


def _storm_drift(w_fast: float) -> tuple[float, float]:
  return 2.0 * sin(w_fast), 0.48 * sin(2 * w_fast)


def _saturn_current(
    i: int,
    w_slow: float,
    w_fast: float,
    cut_url: str,
    pal: ThemePalette,
    detail: str,
) -> str:
  hero = detail in ("hero", "full")
  height, half, travel, ph, amplitude, wash_attr = SATURN_BELTS[i]
  rho = _ellipse_x_limit(height)
  if rho < 8.0:
    return ""
  inv_rho = 1.0 / rho
  limb = pi * rho * 0.5
  circ = tau * rho
  n_waves = max(3, round(circ / travel))
  step = circ / n_waves
  inv_pr2 = 1.0 / (POLAR_RY * POLAR_RY)

  rolls = []
  accents = []
  flip = 1.0 if i in (0, 3, 5, 7) else -1.0
  # Co-rotate zonal bands on the 360° sphere with exact integer harmonics.
  for side, offset in ((-1, 0.0), (1, 0.5)):
    for k in range(n_waves):
      lon0_co = tau * (k + offset) / n_waves - ph / n_waves
      lon0_co += 0.036 * (tau / n_waves) * sin(3.0 * lon0_co + side + ph)
      lon_s = ((lon0_co + w_slow + pi) % tau) - pi
      for wrap in (0.0, -tau, tau):
        u0 = rho * (lon_s + wrap)
        if abs(u0) > limb + step:
          continue
        life = 0.5 + 0.5 * sin(4.0 * lon0_co + 1.5 * ph + side * 1.3 - w_slow)
        bend = 0.5 + 0.5 * cos(10.0 * lon0_co - ph + side - w_slow)
        reach = (0.14 + 0.09 * bend) * step
        depth = (3.8 + 3.0 * life + 2.4 * bend) * amplitude
        strength = (0.55 + 4.35 * life ** 1.8) * side * flip
        v0 = side * (half + depth * (-0.02 + 0.16 * cos(6.0 * lon0_co - w_slow + ph)))
        rolls.append((u0, v0, reach, depth, 1.0 / reach, 1.0 / depth, 2.3 * reach, strength))
        accents.append((u0, v0, reach, strength, lon0_co))
        if (i, side) in ((2, 1), (3, -1), (4, -1), (6, 1)):
          r_rx = 0.48 * reach
          r_ry = 0.68 * depth
          rolls.append((u0 - reach * 0.92, v0 * 0.92, r_rx, r_ry, 1.0 / r_rx, 1.0 / r_ry, 2.3 * r_rx, -0.52 * strength))

  _cos, _sin, _exp, _sqrt = cos, sin, exp, sqrt
  _rolls = rolls

  def project(u: float, v: float, use_rolls: bool = True) -> tuple[float, float]:
    if use_rolls:
      for u0, v0, rx, ry, inv_rx, inv_ry, bound, turn in _rolls:
        du = u - u0
        if -bound < du < bound:
          a = du * inv_rx
          b = (v - v0) * inv_ry
          theta = turn * _exp(-1.95 * (a * a + b * b))
          cs, sn = _cos(theta), _sin(theta)
          u = u0 + rx * (a * cs - b * sn)
          v = v0 + ry * (a * sn + b * cs)
    lon = u * inv_rho
    z = _cos(lon)
    if z < 0.0:
      z = 0.0
    lon_co = lon - w_slow
    q = n_waves * lon_co + ph
    swell = (
        2.7 * _sin(6.0 * lon_co + ph * 0.7)
        + 1.15 * _sin(14.0 * lon_co - ph)
        + 0.78 * _sin(2.0 * q + 0.05 * v)
        + 0.42 * _sin(32.0 * lon_co + ph)
    )
    width = 1.0 + 0.16 * _sin(q + 0.7) + 0.13 * _cos(10.0 * lon_co + ph) + 0.07 * _sin(3.0 * q - 0.08 * v)
    y = height + (v * width + amplitude * swell) * (0.72 + 0.28 * z) - 0.072 * rho * (1.0 - z)
    val = 1.0 - y * y * inv_pr2
    base_x = RADIUS * _sqrt(val) if val > 0.0 else 0.0
    x = base_x * _sin(lon)
    if abs(u) > limb:
      x = copysign(base_x + abs(u) - limb, u)
    return x, y

  steps = ceil((limb + 4.0) * (1.7 if hero else 0.45))
  span_u = 2.0 * limb + 8.0
  inv_steps = span_u / steps
  edge = [(-limb - 4.0) + j * inv_steps for j in range(steps + 1)]
  strip = [project(u, -half) for u in edge] + [project(u, half) for u in reversed(edge)]
  strip_d = pts_d(strip)

  # Silky golden-champagne / buttercream oblate bands (warmer & softer than Jupiter)
  res = path(strip_d, cut_url, 0.56 if i % 2 == 0 else 0.44)
  wash_col = getattr(pal, wash_attr) if wash_attr is not None else pal.blush_bright
  w_op = 0.46 if wash_attr in ("gold", "storm_rim") else 0.36
  res += path(strip_d, wash_col, w_op)

  res += _saturn_curl_accents(project, accents, ph, half, w_slow, pal, 68 if hero else 28)
  if i in (2, 4, 6, 7, 8):
    res += _saturn_split_jet(project, step, n_waves, rho, limb, ph, half, w_slow, pal, steps=54 if hero else 30)
  if hero and i not in (0, 9):
    res += _sheared_clouds(project, accents, half, ph, height, w_slow, pal)
  return res


def _sheared_clouds(project, accents, half, phase, height, w_slow, pal):
  """Cassini's slanted streaks on either side of the faster equatorial wind."""
  out = []
  cream = mix(pal.cut_highlight, pal.storm_rim, .64)
  equator = -copysign(1, height)
  for u, v, rx, turn, lon in accents:
    side = copysign(1, v)
    along = copysign(rx, turn) * side
    swell = sin(4*lon + phase - w_slow)
    # A sliver of ink climbs the inside wall of each billow.
    out.append(jet_stroke(project, [
        (u - 1.2*along, side * (half - 1), 0),
        (u - .3*along, side * (half - 2.4), .8),
        (u + .4*along, side * (half - 3.3 + swell), 1.15),
        (u + 1.2*along, side * (half - 1.5), .53),
        (u + 2*along, side * half, 0),
    ], pal.ink, .42 + .11*swell, steps=9))
    # Tilt a narrow fan of strokes toward the equator. Their positions are
    # tied to the cloud longitude, even while the eddy changes shape.
    if side == equator:
      y = side * (half + 2)
      length = rx * (1.1 + .24*swell)
      out.append(jet_stroke(project, [
          (u - length, y, 0), (u, y + side*2, 1.2),
          (u + .6*length, y + side*5, 2.3),
          (u + 1.4*length, y + side*7, .94), (u + 2.8*length, y + side*7, 0),
      ], cream, .53 + .15*swell, steps=9))
      for k in range(3):
        x = u + length * (.28 - .35*k)
        y0 = y + side * (7 + 1.5*k)
        out.append(jet_stroke(project, [
            (x - .32*length, y0 - side*2, 0), (x, y0, .94 - .17*k),
            (x + length * (.82 - .12*k), y0 + side*3, 0),
        ], pal.storm_rim, .58 - .1*k))
  return "".join(out)


def _saturn_curl_accents(project, accents, ph: float, half: float, w_slow: float, pal: ThemePalette, n: int) -> str:
  out = ""
  warm_hi = mix(pal.cut_highlight, pal.gold, 0.36)
  warm_sh = mix(pal.cut_shadow, pal.ridge_dark, 0.28)
  for u0, v0, rx, turn, lon0_co in accents:
    side = copysign(1.0, v0)
    wind = copysign(1.0, turn) * side
    length = rx * (2.1 + 0.52 * cos(6.0 * lon0_co + ph))
    strength = 0.48 + 0.52 * sin(4.0 * lon0_co + ph - w_slow)
    outer, inner = [], []
    for j in range(n + 1):
      t = j / n
      taper = sin(t * pi) ** 1.25
      u = u0 + wind * length * (t - 0.37)
      v = side * (half - taper * (1.6 + 0.22 * half + 0.5 * cos(t * 8 + w_slow)))
      h = taper * (0.40 + 0.12 * half + 0.78 * strength)
      outer.append(project(u, v - side * h))
      inner.append(project(u, v + side * h))
    ink, density = (warm_hi, 0.26 + 0.36 * strength) if side < 0 else (warm_sh, 0.24 + 0.44 * strength)
    out += path(pts_d(outer + inner[::-1]), ink, density)
  return out


def _saturn_split_jet(project, step: float, n_waves: int, rho: float, limb: float, ph: float, half: float, w_slow: float, pal: ThemePalette, steps: int = 54) -> str:
  out = ""
  half_s = steps * 0.5
  for k in range(n_waves):
    lon_c_co = tau * (k + 0.26) / n_waves - ph / n_waves
    lon_c = ((lon_c_co + w_slow + pi) % tau) - pi
    for wrap in (0.0, -tau, tau):
      c = rho * (lon_c + wrap)
      if abs(c) > limb + step:
        continue
      swoop = 0.52 + 0.48 * sin(4.0 * lon_c_co + ph)
      width = step * (0.30 + 0.11 * cos(6.0 * lon_c_co - w_slow + ph))
      a, b = [], []
      for j in range(steps + 1):
        t = j / half_s - 1.0
        u = c + width * t
        v = half * (0.14 + 0.26 * sin(2.7 * t + ph - 6.0 * lon_c_co + w_slow) + 0.08 * sin(5.5 * t + w_slow))
        h = (1.0 - t * t) ** 2 * half * 0.15 * (1.0 + 0.38 * sin(4 * t + 6.0 * lon_c_co - w_slow))
        a.append(project(u, v - h))
        b.append(project(u, v + h))
      out += path(pts_d(a + b[::-1]), pal.ridge_dark, 0.18 + 0.38 * swoop)
  return out


def _polar_hexagon(w_slow: float, w_fast: float, cut_url: str, pal: ThemePalette, detail: str) -> str:
  """Cassini's undulating north-polar hexagonal jet stream with swirling inner eye."""
  cy = -172.0
  hero = detail in ("hero", "full")
  n = 144 if hero else 48
  hex_base = mix(pal.cut_shadow, pal.slate_2, 0.35)
  hex_gold = mix(pal.gold, pal.peach, 0.42)

  def hex_pts(rx: float, ry: float, phase: float, amp: float = 0.082):
    pts = []
    for j in range(n):
      t = tau * j / n
      # 6-sided undulating jet stream rotating cleanly once per 16s slow cycle
      r_mod = 1.0 + amp * cos(6 * (t - phase)) + 0.020 * sin(12 * (t - phase)) + 0.008 * cos(18 * (t - phase))
      pts.append((rx * r_mod * cos(t), cy + ry * r_mod * sin(t)))
    return pts

  h_phase = -w_slow  # Rotate prograde locked to Saturn's spin (left-to-right on front edge)
  outer = hex_pts(82.0, 22.8, h_phase, 0.095)
  collar = hex_pts(66.0, 18.2, h_phase, 0.088)
  jet = hex_pts(51.0, 14.0, h_phase, 0.082)
  inner = hex_pts(32.0, 9.0, h_phase, 0.056)
  res = (
      path(pts_d(outer), hex_base, 0.56)
      + path(pts_d(collar), cut_url, 0.62)
      + path(pts_d(collar), hex_gold, 0.28)
      + path(pts_d(jet), mix(pal.slate_2, pal.ink, 0.56), 0.80)
      + path(pts_d(inner), hex_base, 0.72)
      + oval(0, cy, 14.5, 4.2, mix(pal.slate_2, pal.ink, 0.72), 0.88)
  )

  if hero:
    # Tapered shear ripples + corner vortex curls along each of the 6 hexagonal jet facets
    for k in range(6):
      c_ang = h_phase + tau * k / 6.0
      left, right = [], []
      hi_l, hi_r = [], []
      for j in range(25):
        u = j / 24.0
        t = c_ang + (u - 0.5) * 0.72
        r_mod = 1.0 + 0.086 * cos(6 * (t - h_phase)) + 0.018 * sin(12 * (t - h_phase))
        h = 2.1 * sin(pi * u) ** 1.15
        left.append(((61.0 - h) * r_mod * cos(t), cy + (16.8 - h * 0.28) * r_mod * sin(t)))
        right.append(((61.0 + h) * r_mod * cos(t), cy + (16.8 + h * 0.28) * r_mod * sin(t)))
        hh = 1.3 * sin(pi * u) ** 1.2
        hi_l.append(((54.0 - hh) * r_mod * cos(t), cy + (14.8 - hh * 0.28) * r_mod * sin(t)))
        hi_r.append(((54.0 + hh) * r_mod * cos(t), cy + (14.8 + hh * 0.28) * r_mod * sin(t)))
      res += path(pts_d(left + right[::-1]), pal.cut_shadow, 0.62)
      res += path(pts_d(hi_l + hi_r[::-1]), pal.cut_highlight, 0.50)
      # Corner shear curl eddy hugging each hexagonal vertex
      va = h_phase + tau * k / 6.0
      vr = 1.0 + 0.088
      vx, vy = 72.0 * vr * cos(va), cy + 19.8 * vr * sin(va)
      res += oval(f"{vx:.2f}", f"{vy:.2f}", 5.2, 1.7, pal.gold, 0.42)

    # 6 staggered-lifetime spiral streamers revolving calmly inside the polar eye (Jupiter GRS rate)
    for arm, age0, r0, r1, wid, col, op in (
        (0.0, 0.05, 29.0, 5.5, 2.3, pal.storm_rim, 0.84),
        (1.05, 0.22, 26.0, 5.0, 2.0, pal.gold, 0.78),
        (2.10, 0.40, 28.0, 6.2, 2.1, pal.rose, 0.72),
        (3.15, 0.58, 25.0, 5.2, 2.0, pal.cut_highlight, 0.76),
        (4.20, 0.74, 24.0, 4.8, 1.9, pal.peach, 0.74),
        (5.25, 0.90, 22.0, 4.4, 1.7, pal.gold, 0.70),
    ):
      age = (w_fast / tau + age0) % 1.0
      env = 1.0 - cos(pi * age) ** 6
      la, lb = [], []
      for j in range(29):
        u = j / 28.0
        t = arm - tau * age * 0.25 + u * 3.6
        r = r0 + (r1 - r0) * u
        h = wid * env * sin(pi * u) ** 0.85
        la.append(((r - h) * cos(t), cy + 0.28 * (r - h) * sin(t)))
        lb.append(((r + h) * cos(t), cy + 0.28 * (r + h) * sin(t)))
      res += path(pts_d(la + lb[::-1]), col, op * env)
  return res


def _dragon_storm_wake(cx: float, cy: float, w_fast: float, pal: ThemePalette, cut_url: str) -> str:
  """Jupiter-style fishtail eddy wake streaming westward from the Dragon Storm."""
  wt, wb = [], []
  n = 48
  for j in range(n + 1):
    u = j / n
    wx = cx - 22.0 - 78.0 * u
    slip = 2.8 * sin(u * 8.0 - w_fast) + 1.1 * sin(u * 15.0 - 2 * w_fast)
    wy = cy + slip + 5.5 * (u ** 1.3)
    h = (sin(pi * u) ** 1.15) * (6.2 + 2.2 * cos(u * 7.0 - w_fast))
    wt.append((wx, wy - h))
    wb.append((wx, wy + h))
  res = path(pts_d(wt + wb[::-1]), cut_url, 0.56)
  res += path(pts_d(wt + wb[::-1]), pal.storm_rim, 0.42)
  # Secondary delicate curled shear filament inside the wake
  ft, fb = [], []
  for j in range(32):
    u = j / 31.0
    wx = cx - 26.0 - 66.0 * u
    wy = cy - 1.5 + 3.6 * sin(u * 9.0 - w_fast + 0.8) + 4.5 * (u ** 1.3)
    h = 2.0 * (sin(pi * u) ** 1.1)
    ft.append((wx, wy - h))
    fb.append((wx, wy + h))
  res += path(pts_d(ft + fb[::-1]), pal.gold, 0.54)
  return res


def _saturn_oval_storm(w_fast: float, cut_url: str, pal: ThemePalette, ids: SvgIds, detail: str, sun: Sun = Sun(-35, .55)) -> str:
  """Jupiter-GRS-inspired Dragon Storm eddy with fishtail wake, 3 rolls & 7 ribbons."""
  hero = detail in ("hero", "full")
  sx, sy = _storm_drift(w_fast)
  cx, cy = STORM_CX + sx, STORM_CY + sy
  n = 96 if hero else 28
  collar = []
  outer = []
  for j in range(n):
    t = tau * j / n
    wob = 1.0 + 0.06 * sin(3 * t + w_fast) + 0.036 * cos(5 * t - 2 * w_fast) + 0.02 * sin(8 * t + w_fast)
    west = exp(-((t % tau - pi) / 0.45) ** 2)
    collar.append((cx + (36.0 + 8.5 * west) * wob * cos(t), cy + 16.5 * wob * sin(t)))
    outer.append((cx + 28.5 * wob * cos(t), cy + 13.0 * wob * sin(t)))

  sid = ids.i("sstorm_g")
  defs = (
      f'<radialGradient id="{sid}" cx=".46" cy=".42" r=".60">'
      f'<stop offset="0" stop-color="{pal.storm_rim}"/>'
      f'<stop offset=".52" stop-color="{pal.gold}"/>'
      f'<stop offset="1" stop-color="{pal.peach}"/>'
      "</radialGradient>"
  )
  res = defs
  res += _dragon_storm_wake(cx, cy, w_fast, pal, cut_url)
  res += path(pts_d(collar), cut_url, 0.76) + path(pts_d(outer), f"url(#{sid})", 0.96)

  # 3 internal eddy rolls deforming 7 staggered-lifetime tapered ribbons (8 s fast clock)
  rolls = (
      (0.4 + 0.25 * cos(w_fast), 20.0 + 1.2 * sin(w_fast), 0.50, 5.2, 2.2),
      (2.5 + 0.22 * cos(w_fast + 2.0), 17.0 + 1.0 * sin(w_fast + 2.0), 0.46, 4.8, -1.9),
      (4.6 + 0.24 * cos(w_fast + 4.0), 14.0 + 0.9 * sin(w_fast + 4.0), 0.44, 4.2, 1.8),
  )

  def spt(t: float, r: float) -> tuple[float, float]:
    for center, rad, reach, depth, turn in rolls:
      a = ((t - center + pi) % tau - pi) / reach
      b = (r - rad) / depth
      if a * a + b * b < 6.0:
        tw = turn * exp(-1.6 * (a * a + b * b))
        cs, sn = cos(tw), sin(tw)
        t += reach * (a * (cs - 1) - b * sn)
        r = rad + depth * (a * sn + b * cs)
    return cx + r * cos(t), cy + 0.45 * r * sin(t)

  n_rib = 38 if hero else 16
  ribbons = (
      (0.2, 0.08, 4.2, 25.0, 7.2, 2.5, pal.storm_shade, 0.78),
      (1.8, 0.24, 3.8, 23.0, 6.2, 2.2, pal.ridge_dark, 0.68),
      (3.4, 0.40, 3.6, 20.5, 4.5, 2.0, pal.storm_rim, 0.90),
      (4.9, 0.56, 4.0, 18.0, 3.8, 1.8, pal.gold, 0.84),
      (1.1, 0.72, 4.4, 15.5, 3.0, 1.6, pal.ejecta_core, 0.88),
      (2.9, 0.86, 3.5, 13.0, 2.4, 1.5, pal.storm_darks[1], 0.80),
      (5.4, 0.16, 3.2, 24.0, 10.0, 1.8, pal.storm_fringe_warm, 0.76),
  )
  for start, age0, sweep, r0, r1, wid, col, op in ribbons:
    age = (w_fast / tau + age0) % 1.0
    env = 1.0 - cos(pi * age) ** 6
    s0 = start - tau * age * 0.28
    la, lb = [], []
    for j in range(n_rib + 1):
      u = j / n_rib
      t = s0 + sweep * u
      r = r0 + (r1 - r0) * u
      h = wid * env * sin(pi * u) ** 0.86
      la.append(spt(t, r - h))
      lb.append(spt(t, r + h))
    res += path(pts_d(la + lb[::-1]), col, op * env)

  # Crisp sunlit rim highlight crescent on the storm dome aligned to live sunlight
  if hero:
    sa = radians(sun.angle)
    hl, hr = [], []
    for j in range(21):
      u = j / 20.0
      t = sa - 0.78 + 1.56 * u
      h = 1.7 * sin(pi * u) ** 1.1
      hl.append((cx + (27.5 + h) * cos(t), cy + (12.4 + h * 0.45) * sin(t)))
      hr.append((cx + (27.5 - h) * cos(t), cy + (12.4 - h * 0.45) * sin(t)))
    res += path(pts_d(hl + hr[::-1]), pal.ejecta_core, 0.82)
  return res


def _saturn_rings(
    front: bool,
    w_slow: float,
    w_fast: float,
    pal: ThemePalette,
    ids: SvgIds,
    detail: str,
    shadow_d: str = "",
    ring_scale: float = 1.0,
    screen_scale: float = 1.,
) -> str:
  if ring_scale <= 0:
    return ""
  hero = detail in ("hero", "full")
  start, end = (0.0, pi) if front else (pi, tau)
  steps = 92 if hero else 64
  # Draw narrow bands in the ring plane so even the finest lines compress
  # as they pass across the globe. Separate bright plateaus with ink cuts.
  grooves = []
  for lo, hi, col, op in (
      (249, 252, pal.periwinkle, .22), (253, 254.2, pal.ink, .30),
      (259, 261, pal.peach, .47), (269, 270, pal.ink, .44),
      (275, 290, pal.peach, .74), (290, 302, pal.gold, .62),
      (302, 314, pal.sun_core, .49), (314, 328, pal.peach, .60),
      (328, 331, pal.ridge_dark, .65), (275, 277, pal.sun_core, .88),
      (282, 284.2, pal.ridge_dark, .68), (284.2, 285.6, pal.sun_core, .75),
      (288, 289, pal.ink, .33), (295, 298, pal.sun_core, .87),
      (301, 302.3, pal.ridge_dark, .56), (307, 308.6, pal.peach, .80),
      (313, 315, pal.ridge_dark, .57), (315, 317, pal.cut_highlight, .77),
      (321, 322.4, pal.ink, .34), (326, 328, pal.sun_core, .82),
      (345, 348, pal.sun_core, .90), (348, 354, pal.ridge_dark, .30),
      (354, 355.6, pal.ink, .38), (363, 371, pal.blush_bright, .60),
      (370, 371.2, pal.ridge_dark, .52), (372.6, 374.4, pal.sun_core, .95),
      (377.6, 379.2, pal.ink, .42), (379.2, 381.5, pal.sun_core, .71),
  ):
    grooves.append(path(stripe(lo, hi, RING_RY_RATIO, front), col, op))
  spec_parts: list[str] = []

  # Faint azimuthal B-ring spokes revolving cleanly on the 16s slow clock
  for k in range(3):
    if front:
      ang = 0.25 + ((k / 3.0 + w_slow / tau) % 1.0) * (pi - 0.5)
      fade = sin(pi * ((ang - 0.25) / (pi - 0.5))) ** 1.15
    else:
      ang = pi + 0.25 + ((k / 3.0 + w_slow / tau) % 1.0) * (pi - 0.5)
      fade = sin(pi * ((ang - pi - 0.25) / (pi - 0.5))) ** 1.15
    a0, a1 = ang - 0.058, ang + 0.058
    spoke = [
        (278 * cos(a0), 278 * RING_RY_RATIO * sin(a0)),
        (328 * cos(a0 + 0.025), 328 * RING_RY_RATIO * sin(a0 + 0.025)),
        (328 * cos(a1 + 0.025), 328 * RING_RY_RATIO * sin(a1 + 0.025)),
        (278 * cos(a1), 278 * RING_RY_RATIO * sin(a1)),
    ]
    spec_parts.append(path(pts_d(spoke), pal.cut_highlight, 0.19 * fade))

  def shimmer_arcs(count, phase, span, radius, width, color, opacity, pitch=0):
    # Clip exactly at the two ansae, including the tail of the arc that
    # wraps through zero. A partial stroke keeps its original taper.
    spacing = tau / count
    for k in range(-1, count):
      az = k * spacing + phase % spacing
      lo = max(0., (start - az) / span)
      hi = min(1., (end - az) / span)
      if lo >= hi:
        continue
      outer, inner = [], []
      samples = 28 if hero else 10
      for j in range(samples + 1):
        t = lo + (hi - lo) * j / samples
        a = az + span * t
        r = radius + pitch * (t - .5)
        h = width * max(0., sin(pi * t)) ** 1.4
        x, y = cos(a), RING_RY_RATIO * sin(a)
        outer.append(((r+h)*x, (r+h)*y))
        inner.append(((r-h)*x, (r-h)*y))
      spec_parts.append(path(pts_d(outer + inner[::-1]), color, opacity))

  # The inner shimmer travels faster. The three A-ring density wave
  # trains spiral gently outward but leave the Encke gap open.
  shimmer_arcs(4, w_slow / 2, .72, 303, 21, pal.ejecta_core, .24)
  shimmer_arcs(3, w_slow / 3, .64, 358.5, 11.5, pal.cut_highlight, .20)
  for r, width, opacity in ((350, 1.7, .49), (357, 1.4, .43), (362, .95, .37)):
    shimmer_arcs(3, w_slow / 3 - .18, 1.22, r, width, pal.ink, opacity, pitch=6)
    shimmer_arcs(3, w_slow / 3 - .18, 1.22, r + 2*width, width, pal.catchlight, .65, pitch=6)

  # The thin F ring sits beyond the Roche Division.
  f_pts = []
  for j in range(steps + 1):
    t = start + (end - start) * j / steps
    fr = 394.0 + sin(9 * t - w_slow) + 0.6 * cos(15 * t + 2 * w_slow)
    f_pts.append((fr * cos(t), fr * RING_RY_RATIO * sin(t)))
  f_d = "M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in f_pts)
  fringe = strokes(f_d, pal.cut_shadow, 1.55, .42) + strokes(f_d, pal.cut_highlight, .86, .89)

  # 8 diamond ice-crystal glints gliding calmly along the sunlit front ring (16 s cycle)
  if front and hero:
    glint_tracks = (
        (0.06, 0.52, 314, 3.2), (0.38, 0.44, 355, 2.5), (0.72, 0.50, 298, 2.6), (1.06, 0.46, 322, 2.9),
        (1.42, 0.48, 306, 2.4), (1.84, 0.42, 353, 2.5), (2.18, 0.46, 310, 2.7), (2.52, 0.48, 378, 2.3),
    )
    for idx, (ang0, sweep, r, gr) in enumerate(glint_tracks):
      tp = (w_slow / tau + idx / 8.0) % 1.0
      ang = ang0 + sweep * tp
      gx, gy = r * cos(ang), r * RING_RY_RATIO * sin(ang)
      pulse = _q(sin(pi * tp) ** 1.2)
      if pulse > 0.03:
        spec_parts.append(
            group(
                f"translate({gx:.2f} {gy:.2f}) scale({gr * pulse:.3f})",
                f'<path fill="{pal.catchlight}" fill-opacity="{0.92 * pulse:.3f}" '
                'd="M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3"/>',
            )
        )

  svg = ring_half(
      _SATURN_BANDS, RING_RY_RATIO, front, pal, ids, shadow_d, screen_scale*ring_scale,
      bounds=(-440, -150, 880, 300), blur=6.5 if hero else 4.2,
      grooves="".join(grooves), glints="".join(spec_parts), fringe=fringe,
  )
  if ring_scale != 1.0:
    return group(f"scale({ring_scale:.4f})", svg)
  return svg


def _titan_map(m: SurfaceMap, pal: ThemePalette) -> str:
  # Clean golden-peach haze across the eye band (no mustache!) + lower hydrocarbon dune shading
  m.patch([(-23, -16), (-11, -22), (8, -22), (22, -13), (23, 6), (12, 9), (-10, 8), (-23, 5)], pal.peach, 0.68)
  m.patch([(-21, -18), (-8, -23), (10, -22), (20, -14), (10, -10), (-12, -11)], pal.gold, 0.70)
  # Asymmetric lower & side-limb dark hydrocarbon dune plains (kept well below eye zone)
  m.patch([(-22, 11), (-8, 13), (9, 10), (21, 9), (16, 19), (2, 22), (-14, 19)], pal.ridge_dark, 0.68)
  m.line([(-19, 13), (-6, 15), (8, 12), (18, 14)], 2.2, pal.lava_apron, 0.64)
  # Interrupted streamlines in the dune fields and a broken bank of cloud.
  for lane in (
      [(-20, 10), (-14, 12), (-8, 12), (-2, 11)],
      [(-15, 15), (-9, 17), (0, 16), (8, 14), (16, 15)],
      [(-8, 19), (-3, 19), (4, 17), (12, 17)],
  ):
    m.line(lane, 1.35, pal.chalk_dark, .85)
    m.line(lane, .68, pal.gold, .90, -.67)
  m.patch([(-23, -3), (-19, -7), (-16, -6), (-12, -8), (-7, -8), (-15, -5), (-18, -3)], pal.gold, .82)
  m.line([(9, 9), (13, 6), (18, 6), (23, 2)], 1.6, pal.storm_rim, .87)
  m.line([(-20, -10), (-8, -13), (6, -11), (19, -9)], 2.0, pal.storm_rim, 0.78)
  # Luminous north-polar haze hood
  m.patch([(-17, -20), (-5, -24), (9, -23), (18, -18), (8, -15), (-8, -16)], pal.blush_bright, 0.78)
  m.line([(-19, -14), (-10, -17), (-5, -16), (1, -17), (11, -15)], 1.95, pal.ridge_dark, .60)
  m.line([(-10, -18), (-4, -17), (2, -18), (8, -17)], .86, pal.catchlight, .90)
  # Cassini's iconic thin detached cyan-periwinkle high-altitude photochemical haze crescent
  m.line([(5, -22), (13, -18), (20, -10), (22, 0)], 1.35, pal.ice, 0.86)
  m.line([(7, -21), (14, -17), (19, -10)], 0.75, pal.periwinkle, 0.78)
  return "".join(m.ink)


def _enceladus_map(m: SurfaceMap, pal: ThemePalette) -> str:
  # Dark-ink grounded icy shell with gleaming frost plates & glowing cyan tiger stripes
  m.patch([(-22, -12), (-12, -21), (6, -22), (20, -13), (17, -4), (4, -7), (-10, -3), (-21, -6)], pal.frost, 0.72)
  m.patch([(-18, -14), (-6, -19), (9, -17), (16, -10), (6, -8), (-10, -10)], pal.blush_bright, 0.64)
  m.patch([(-21, 5), (-8, 3), (6, 6), (20, 4), (16, 19), (2, 22), (-14, 20), (-21, 12)], pal.slate_3, 0.56)
  # Fractured northern plates and branching folds along the polar terrain.
  for fault in (
      [(-21, -1), (-17, -6), (-16, -13), (-10, -15), (-8, -20)],
      [(-15, -13), (-6, -11), (-3, -14), (3, -13), (11, -18)],
      [(6, -21), (4, -16), (9, -11), (15, -11), (21, -6)],
      [(-21, 5), (-16, 7), (-15, 11), (-11, 12), (-8, 19)],
      [(19, -5), (17, 2), (19, 6), (14, 8), (12, 15)],
  ):
    m.trace(fault, 1.65, pal.slate_3, .87)
    m.trace(fault, .8, pal.catchlight, .92, .7)
  for x, y, r in ((-4, -17, 2.2), (1, -9, 1.5), (11, -14, 1.4), (-18, 2, 1.8)):
    m.pit(x, y, r, pal.catchlight)
  # Four crisp south-polar tiger-stripe fissures glowing with cryovolcanic ice
  for x0, y0, x1, y1 in (
      (-14, 8, 9, 12),
      (-12, 12, 12, 15.5),
      (-9, 16, 11, 18.5),
      (-15, 14, -2, 19.5),
  ):
    m.line([(x0, y0), ((x0 + x1) / 2, (y0 + y1) / 2 - 1.2), (x1, y1)], 3.4, pal.ink, .86)
    m.line([(x0, y0), ((x0 + x1) / 2, (y0 + y1) / 2 - 1.2), (x1, y1)], 2.1, pal.ice, 0.94)
    m.line([(x0, y0 + 0.3), ((x0 + x1) / 2, (y0 + y1) / 2 - 0.8), (x1, y1 + 0.3)], 0.85, pal.catchlight, 0.92)
  m.pit(-11, -9, 2.2, pal.periwinkle)
  m.pit(13, -6, 1.7, pal.ice)
  m.dab(-4, 15, 1.2, pal.catchlight, 0.88)
  return "".join(m.ink)


def _enceladus_plume(f: float, w: float, pal: ThemePalette, ids: SvgIds) -> str:
  """Io-grade billowing south-polar cryogeyser fountain (2 eruptive cycles / 8 s)."""
  b2 = 2 * w
  cx = 0.45 * sin(2 * w)
  pback = ids.i("eplume_back")
  phaze = ids.i("eplume_haze")
  pjet = ids.i("eplume_jet")
  pg = (
      f'<radialGradient id="{pback}" gradientUnits="userSpaceOnUse" cx="0" cy="-3.6" r="8.4">'
      f'<stop offset="0" stop-color="{pal.slate_2}" stop-opacity=".76"/>'
      f'<stop offset=".55" stop-color="{pal.cut_shadow}" stop-opacity=".50"/>'
      f'<stop offset="1" stop-color="{pal.cut_shadow}" stop-opacity="0"/>'
      "</radialGradient>"
      f'<radialGradient id="{phaze}" gradientUnits="userSpaceOnUse" cx="0" cy="-3.0" r="7.4">'
      f'<stop offset="0" stop-color="{pal.frost}" stop-opacity=".92"/>'
      f'<stop offset=".48" stop-color="{pal.ice}" stop-opacity=".68"/>'
      f'<stop offset=".85" stop-color="{pal.periwinkle}" stop-opacity=".30"/>'
      f'<stop offset="1" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      "</radialGradient>"
      f'<linearGradient id="{pjet}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="-9.6">'
      f'<stop offset="0" stop-color="{pal.catchlight}" stop-opacity=".98"/>'
      f'<stop offset=".55" stop-color="{pal.ice}" stop-opacity=".82"/>'
      f'<stop offset="1" stop-color="{pal.frost}" stop-opacity="0"/>'
      "</linearGradient>"
  )
  sx, sy = 0.90 + 0.14 * sin(b2 - 0.5), 0.82 + 0.24 * sin(b2)
  fan = (
      path("M-6.8 1.2 C-6.6 -6.2 -3.6 -9.0 0 -9.0 C3.6 -9.0 6.6 -6.2 6.8 1.2 Z", f"url(#{pback})")
      + path("M-6.0 1.2 C-5.8 -5.8 -3.2 -8.2 0 -8.2 C3.2 -8.2 5.8 -5.8 6.0 1.2 Z", f"url(#{phaze})")
      + path(
          f"M-1.4 1.2 Q{-0.6 + 0.4 * cx:.2f} -3.6 {-3.4 + cx:.2f} -7.2 "
          f"Q{cx:.2f} -8.8 {3.4 + cx:.2f} -7.2 Q{0.6 + 0.4 * cx:.2f} -3.6 1.4 1.2 Z",
          f"url(#{pjet})",
      )
  )
  waves = ""
  for k in range(3):
    tp = (2 * f / FAST_FRAMES + k / 3.0) % 1.0
    wy = -0.8 - 7.8 * tp**0.82
    wx = cx * tp
    rw = 1.1 + 4.1 * tp**1.15
    rh = 0.65 + 1.05 * tp
    wop = 0.88 * sin(pi * tp) ** 0.85
    waves += path(
        f"M{wx - rw:.2f} {wy + rh * 0.4:.2f} Q{wx:.2f} {wy - rh * 1.15:.2f} {wx + rw:.2f} {wy + rh * 0.4:.2f} "
        f"Q{wx:.2f} {wy - rh * 0.25:.2f} {wx - rw:.2f} {wy + rh * 0.4:.2f} Z",
        pal.catchlight,
        wop,
    )
  pg += group(f"scale({sx:.3f} {sy:.3f})", fan) + waves
  for k in range(10):
    tp = (2 * f / FAST_FRAMES + k / 10.0) % 1.0
    uu = 0.58 + 0.42 * ((k * 3) % 10) / 9.0
    sig = 1 if k % 2 == 0 else -1
    px = sig * (0.9 + 6.9 * uu * tp)
    py = -36.0 * uu * tp * (1.0 - tp)
    pr = 0.82 * (1.0 - 0.48 * tp)
    pop = 0.95 * sin(pi * tp) ** 0.7
    scol = (pal.catchlight, pal.frost, pal.ice, pal.periwinkle)[k % 4]
    pg += f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{pr:.2f}" fill="{scol}" fill-opacity="{pop:.2f}"/>'
  return group("rotate(155) translate(0 -22.2) scale(1.52)", pg)


def _iapetus_map(m: SurfaceMap, pal: ThemePalette) -> str:
  # Dramatic two-toned yin-yang: dark Cassini Regio vs sculpted gleaming frost Roncevaux Terra
  m.patch([(-23, -12), (-14, -22), (8, -23), (22, -12), (20, -6), (6, -3), (-8, -7), (-22, -3)], pal.frost, 0.86)
  m.patch([(-18, -14), (-8, -20), (6, -20), (16, -13), (8, -9), (-10, -10)], pal.blush_bright, 0.72)
  # Dark Cassini Regio with jagged weathered terminator
  m.patch([(-23, -1), (-14, -5), (-5, -1), (6, -6), (17, -3), (23, -8), (22, 12), (10, 22), (-12, 22), (-23, 12)], pal.ridge_dark, 0.56)
  m.patch([(-18, 7), (-7, 4), (5, 8), (16, 4), (19, 13), (4, 20), (-13, 16)], pal.ink, 0.68)
  # Frost tongues interrupt the dark coating at both poles.
  m.patch([(-20, 9), (-10, 14), (-8, 12), (-4, 17), (4, 15), (9, 18), (14, 17),
           (6, 23), (-10, 22)], pal.chalk, .83)
  m.line([(-19, 9), (-13, 11), (-9, 9), (-6, 13), (0, 14)], 1.5, pal.frost, .95)
  m.line([(-19, -8), (-8, -9), (-3, -6), (4, -10), (15, -9), (21, -13)], 2.1, pal.chalk_dark, .68)
  for x, y, r in ((-16, -7, 1.6), (2, -16, 3.1), (10, -15, 1.7), (-14, 10, 2.3), (4, 19, 1.8)):
    m.pit(x, y, r, pal.blush_bright)
  # Iconic equatorial walnut mountain ridge
  m.line([(-23, -1), (-11, -3), (1, -2), (12, -4), (23, -1)], 2.2, pal.chalk, 0.82)
  m.line([(-22, 1), (-10, -1), (2, 0), (13, -2), (22, 1)], 1.0, pal.blush_bright, 0.74)
  for x in (-21, -17, 14, 18):
    m.paint([(x, 0), (x+1.6, -3.4), (x+3.5, 1.2), (x+2.3, 2.4)], pal.chalk_mauve, .92)
    m.paint([(x, 0), (x+1.6, -3.4), (x+1.1, 1.2)], pal.ink, .78)
  m.pit(-11, -13, 2.7, pal.chalk)
  m.pit(12, 11, 3.0, pal.chalk_mauve)
  return "".join(m.ink)


def _rhea_map(m: SurfaceMap, pal: ThemePalette) -> str:
  # Dark-ink slate world carved by Europa-style double-beveled wispy ice cliffs
  m.patch([(-22, -10), (-11, -21), (8, -21), (20, -12), (16, -2), (0, -6), (-14, -2), (-22, -5)], pal.slate_3, 0.52)
  m.patch([(-18, 8), (-6, 5), (8, 9), (19, 7), (14, 18), (-8, 20), (-19, 13)], pal.slate_2, 0.58)
  m.dab(-6, -15, 5.6, pal.frost, .56, rough=.07)
  m.dab(-5, -15, 4.3, pal.slate_2, .90, rough=.05)
  m.line([(-10, -17), (-7, -13), (-3, -12), (-1, -14)], 1.12, pal.ice, .88)
  for x, y, r in ((-17, -5, 2.), (-3, -10, 1.4), (1, -19, 1.5), (4, -11, 1.4),
                  (17, 5, 2.2), (-15, 9, 1.4), (6, 17, 2.0)):
    m.pit(x, y, r, pal.frost)
  for vein in (
      [(-22, -8), (-12, -11), (-2, -15), (10, -14), (20, -9)],
      [(-18, 11), (-6, 9), (4, 13), (16, 11)],
      [(8, -21), (6, -9), (12, 2), (8, 16)],
  ):
    m.line(vein, 2.1, pal.ridge_dark, 0.72)
    m.line(vein, 1.0, pal.frost, 0.94, -0.55)
    m.line(vein, 0.7, pal.blush_bright, 0.90, 0.6)
  for x, y, r in ((-14, -12, 2.4), (13, -11, 2.0), (-11, 13, 2.5), (12, 12, 1.8)):
    m.pit(x, y, r, pal.periwinkle)
  m.ejecta(-2, 13, 1.7, pal.blush_bright, [(-8, -3), (-5, -9), (4, -8), (9, -2), (3, 6)])
  return "".join(m.ink)


def _mimas_map(m: SurfaceMap, pal: ThemePalette) -> str:
  # Dark-ink grounded chalk-mauve sphere dominated by the sculpted Herschel Basin
  m.patch([(-22, -10), (-10, -21), (8, -20), (20, -10), (14, -1), (-4, -4), (-16, 1)], pal.chalk_mauve, 0.42)
  m.patch([(-18, 8), (-4, 6), (12, 10), (19, 14), (4, 21), (-14, 18)], pal.chalk_dark, 0.50)
  hx, hy, hr = -10.5, -10.0, 7.2
  # Scarps and radial fractures outside the terraced Herschel rim.
  for ray in ([(-10, -11), (-9, -17), (-6, -21)], [(-8, -12), (-3, -15), (4, -18)],
              [(-6, -10), (0, -11), (9, -8)], [(-13, -7), (-17, -2), (-20, 5)]):
    m.line(ray, 1.1, pal.chalk, .83)
  for x, y, r in ((6, -15, 1.7), (17, -4, 1.4), (-7, 14, 1.8), (-2, 18, 1.4), (10, 15, 1.25)):
    m.pit(x, y, r, pal.chalk_mauve)
  m.dab(hx, hy, hr * 1.24, pal.chalk, 0.86, rough=0.06)
  m.dab(hx + 0.7, hy - 0.7, hr * 0.82, pal.ink, 0.95, rough=0.06)
  m.dab(hx, hy, hr * .62, pal.chalk_dark, .9)
  m.line([(-15, -9), (-12, -6), (-8, -6), (-6, -9)], 1.45, pal.chalk_mauve, .88)
  m.line([(hx - hr * 0.85, hy + hr * 0.35), (hx - hr * 0.4, hy + hr * 0.88), (hx + hr * 0.45, hy + hr * 0.78)], 1.25, pal.blush_bright, 0.90)
  m.dab(hx, hy, hr * 0.25, pal.chalk, 0.95, rough=0.08)
  for x, y, r in ((12, -11, 2.9), (15, 7, 2.5), (-13, 11, 2.6), (4, 15, 2.2), (11, -3, 1.5)):
    m.pit(x, y, r, pal.chalk)
  return "".join(m.ink)


def _minor_saturn_terrain(name: str, rot: float, tint: str, pal: ThemePalette) -> str:
  m = SurfaceMap(rot, 0.72, radius=24, ink=pal.ink, ejecta_core=pal.ejecta_core)

  def hollow(x: float, y: float, r: float) -> None:
    m.dab(x, y, r, tint, 0.76, rough=0.08)
    m.dab(x + 0.14 * r, y - 0.18 * r, 0.74 * r, pal.ink, rough=0.06)

  if name == "tethys":
    m.patch([(-22, -10), (-10, -22), (10, -22), (22, -10), (14, -4), (-12, -4)], tint, 0.34)
    # A softened basin and a long, stepped ice canyon.
    m.dab(11, -11, 7.2, pal.frost, .7, rough=.05)
    hollow(11, -11, 5.4)
    m.dab(10, -11, 3.4, pal.periwinkle, .74)
    m.trace([(8, -10), (11, -13), (13, -12), (15, -11)], 1.5, pal.frost, .94)
    trench = [(-22, 2), (-17, 9), (-12, 12), (-6, 10), (5, 13), (10, 12), (17, 7)]
    m.line(trench, 3.8, pal.ink, .86)
    m.line(trench, 1.5, pal.frost, .96, -1.3)
    m.line(trench, 1.1, tint, .91, 1.5)
    m.pit(-11, -12, 3.1, pal.frost)
    m.pit(-5, -14, 1.6, tint)
  elif name == "dione":
    m.patch([(-20, -14), (-6, -22), (14, -18), (22, -6), (12, 2), (-14, -2)], tint, 0.34)
    # Splintered bright ice cliffs, splitting and rejoining around impact pits.
    for cliff in (
        [(-20, -10), (-9, -12), (2, -9), (14, -13), (21, -6)],
        [(-14, -16), (-9, -12), (-1, -14), (10, -11)],
        [(14, -13), (17, -4), (15, 1), (18, 8)],
        [(-19, 7), (-14, 12), (-2, 14), (10, 11)],
    ):
      m.line(cliff, 2.5, pal.ink, .8)
      m.line(cliff, 1.3, pal.frost, .96, -.7)
    hollow(12, 10, 3.3)
    hollow(-8, 15, 2.4)
    hollow(4, -16, 2.5)
  elif name == "hyperion":
    m.patch([(-22, -8), (-10, -21), (10, -20), (22, -6), (18, 14), (-12, 16)], tint, 0.28)
    # Deep, closely packed cavities with thin walls between them.
    for x, y, r in ((-12, -11, 4.6), (10, -12, 5.0), (13, 9, 4.4), (-10, 12, 4.0), (0, 15, 3.0),
                    (-3, -15, 4.0), (1, -9, 2.5), (17, -3, 3.6), (-18, 4, 2.9), (7, 14, 2.4)):
      hollow(x, y, r)
      m.trace([(x-r, y), (x-r*.4, y+r*.72), (x+r*.7, y+r*.58)], 1.3, pal.peach, .85)
  elif name == "phoebe":
    m.patch([(-4, -20), (12, -22), (21, -12), (14, -5), (-2, -8)], tint, 0.38)
    hollow(10, -13, 5.0)
    m.line([(3, -14), (6, -9), (12, -8), (17, -11)], 1.6, pal.chalk, .91)
    # A bright sliver of exposed material around a dark excavated wall.
    m.patch([(-21, 4), (-14, 8), (-6, 8), (-2, 11), (8, 17), (-7, 20), (-16, 14)], pal.ink, .72)
    m.line([(-21, 4), (-15, 7), (-8, 7), (-3, 10), (1, 11)], 2.2, pal.chalk, .84)
    hollow(-12, 11, 3.7)
    hollow(-12, -10, 2.4)
    hollow(-7, -14, 1.6)
    hollow(13, 9, 2.9)
    m.pit(7, 14, 1.5, pal.chalk)
  return "".join(m.ink)


def _render_moon(
    idx: int,
    spec,
    w_fast: float,
    f_fast: float,
    pal: ThemePalette,
    ids: SvgIds,
    sc: float = 1.0,
    illumination: str = "",
    coverage: float = 0.0,
) -> str:
  if sc <= 0:
    return ""
  x, y, r, a, ovec, kind, name = spec
  d_ink = pal.ink
  u, v, h, j = ovec
  x += u * (1 - cos(w_fast)) + v * sin(w_fast)
  y += h * (1 - cos(w_fast)) + j * sin(w_fast)
  phase = w_fast + idx * 1.8

  is_minor = kind == "minor"
  if is_minor:
    contour_d, tint_attr, bc, rx_base, ry_base, tilt_deg, gx, gy = MINOR_SPECS[name]
    tint = getattr(pal, tint_attr)
    strength = {"tethys": .54, "dione": .43, "hyperion": .40, "phoebe": .35}[name]
    a += (7.6 if name == "hyperion" else 4.6) * sin(phase) + 1.5 * sin(2 * w_fast - idx)
    rot = (14.5 if name == "hyperion" else 10.0) * sin(phase - 0.6) + 2.0 * sin(2 * w_fast + idx)
    b = _minor_saturn_terrain(name, rot, tint, pal)
  else:
    contour_d = _major_contour(idx)
    rot = 6.0 * sin(w_fast + idx)
    major_cfg = {
        "titan": (pal.peach, 0.46, 98, 5.7, 6.1, -2.0, .62),
        "enceladus": (pal.ice, 0.50, 42, 5.8, 6.2, 2.2, .69),
        "iapetus": (pal.chalk, 0.44, 146, 5.6, 6.0, -1.6, .51),
        "rhea": (pal.periwinkle, 0.46, 74, 5.7, 6.1, 1.8, .61),
        "mimas": (pal.chalk_mauve, 0.42, 168, 5.6, 5.9, -2.2, .55),
    }
    tint, iris_op, bc, rx_base, ry_base, tilt_deg, strength = major_cfg[name]
    m = SurfaceMap(rot, 0.68, radius=24, ink=d_ink, ejecta_core=pal.ejecta_core)
    if name == "titan":
      b = _titan_map(m, pal)
    elif name == "enceladus":
      b = _enceladus_map(m, pal)
      b2 = 2 * w_fast
      vg = 0.85 + 0.25 * sin(b2 + 0.4)
      b += group(
          "rotate(162) translate(0 -22.5)",
          oval(0, 0.45, f"{2.6 * vg:.2f}", f"{1.0 * vg:.2f}", pal.ice, 0.92)
          + oval(0, 0.35, f"{1.3 * vg:.2f}", f"{0.55 * vg:.2f}", pal.catchlight, 0.98),
      )
    elif name == "iapetus":
      b = _iapetus_map(m, pal)
    elif name == "rhea":
      b = _rhea_map(m, pal)
    else:
      b = _mimas_map(m, pal)
    gx = (1.30 if x < 960 else -1.30) + 0.52 * sin(w_fast + idx * 1.7)
    gy = 0.72 + 0.28 * cos(2 * w_fast + idx)

  s = moon_ground(contour_d, ids.i(f"ground{idx}"), pal, tint, strength)
  cov = max(0.0, min(1.0, coverage))
  dim_op = _q(1.0 - 0.55 * cov)
  if name == "titan":
    hz_id = ids.i("titan_haze")
    haze = (
        f'<radialGradient id="{hz_id}" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="31.0">'
        f'<stop offset=".68" stop-color="{pal.peach}" stop-opacity="{_q(0.50 * dim_op):.3f}"/>'
        f'<stop offset=".88" stop-color="{pal.gold}" stop-opacity="{_q(0.22 * dim_op):.3f}"/>'
        f'<stop offset="1" stop-color="{pal.gold}" stop-opacity="0"/>'
        "</radialGradient>"
        + oval(0, 0, 31.0, 31.0, f"url(#{hz_id})")
    )
    s = haze + s

  plume = _enceladus_plume(f_fast, w_fast, pal, ids) if name == "enceladus" else ""
  if plume and dim_op < 0.999:
    plume = f'<g opacity="{dim_op:.3f}">{plume}</g>'

  s += moon_terrain(contour_d, b, idx, a, pal, ids, illuminated=bool(illumination))

  if plume:
    s = plume + s

  if is_minor:
    asym_r, asym_y = 0.26 * cos(idx), 0.34 * sin(idx)
    glance = ((1 + cos(w_fast + 2.37 * idx)) / 2) ** 10
    gx += 0.42 * sin(phase) + (1.8 if gx < 0 else -1.8) * glance
    gy += 0.32 * cos(2 * w_fast + idx) - 1.1 * glance
    iris_op = 0.36
    cr = 1.02
  else:
    asym_r, asym_y = 0.18 * cos(idx), 0.22 * sin(idx)
    cr = 0.92

  s += render_eye_pair(
      pal,
      ids,
      f"e{idx}",
      frame=f_fast,
      blink_frame=bc,
      angle_deg=a,
      tilt_deg=tilt_deg,
      rx_base=rx_base,
      ry_base=ry_base,
      asym_r=asym_r,
      asym_y=asym_y,
      iris_color=tint,
      iris_opacity=iris_op,
      gaze_x=gx,
      gaze_y=gy,
      is_minor=is_minor,
      catchlight_r=cr,
  )
  if illumination:
    s += f'<g clip-path="url(#{ids.i(f"m{idx}")})">{group(f"rotate({-a})", illumination)}</g>'
  sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
  return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)


class SaturnWallpaper(PlanetWallpaper):
  index = 6
  slug = "saturn"
  stem = "6-saturn"
  title = "Saturn"
  status = "production"
  subtitle = "Silky oblate belts, swirling polar hexagon, Cassini-split rings & 9 dark-ink moons"
  axial_tilt_deg = SOLO_TILT
  oblate = OBLATE
  loop_frames = SYSTEM_FRAMES
  moon_frames = SYSTEM_FRAMES
  surface_frames = LOOP_FRAMES
  companion_count = len(MOONS)
  companion_order = INTRO_ORDER
  stars = STARS

  orrery_radius = 19.5
  orrery_orbit_rx = 220.0
  orrery_orbit_ry = 92.0
  orrery_orbits_per_loop = 1
  orrery_phase_deg = 38.0

  def render_body(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      *,
      detail: str = "hero",
      id_prefix: str = "",
      anim: dict | None = None,
      illumination: str = "",
      screen_scale: float = 1.,
      moon_shadows: str = "",
      fast_phase: float = 0.0,
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    d_key = "hero" if hero else "orrery"
    w_slow = tau * f_slow / LOOP_FRAMES
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    base_id = ids.i("sat_base")
    ring_scale = 1.0 if anim is None else anim.get("rings", 1.0)

    defs = render_cut_grad(palette, ids)
    c_url = ids.url("cut")

    globe_shadow, _ = sun.ring_shadows(
        RING_RY_RATIO, ring_scale, shadow_ink(palette),
        bands=SATURN_RING_SHADOW_BANDS, max_r=460,
        steps=180 if hero else 96, oblate=OBLATE, ids=ids,
        blur_std=1.9 if hero else 1.2,
    )
    umbra_d = sun.ring_umbra_d(RING_RY_RATIO, ring_scale, max_r=460, oblate=OBLATE)
    back_ring = _saturn_rings(False, w_slow, w_fast, palette, ids, d_key, umbra_d,
                               ring_scale=ring_scale, screen_scale=screen_scale)
    front_ring = _saturn_rings(True, w_slow, w_fast, palette, ids, d_key, umbra_d,
                               ring_scale=ring_scale, screen_scale=screen_scale)

    # Silky golden-amber champagne underpainting so Saturn reads luminous & softer than Jupiter
    fx, fy = subsolar_focus(sun, 78.0)
    champagne = mix(palette.gold, palette.peach, 0.46)
    umber = mix(palette.ridge_dark, palette.ink, 0.34)
    inner = f'<clipPath id="{ball_id}"><ellipse rx="{RADIUS}" ry="{POLAR_RY:.2f}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, f"{POLAR_RY + 3:.2f}", palette.ink)
    inner += (
        f'<radialGradient id="{base_id}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="256">'
        f'<stop offset="0" stop-color="{champagne}" stop-opacity="0.88"/>'
        f'<stop offset=".58" stop-color="{palette.ridge_dark}" stop-opacity="0.84"/>'
        f'<stop offset="1" stop-color="{umber}"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, f"{POLAR_RY:.2f}", f"url(#{base_id})")
    )
    inner += "".join(
        _saturn_current(i, w_slow, w_fast, c_url, palette, d_key)
        for i in range(len(SATURN_BELTS))
    )
    inner += _polar_hexagon(w_slow, w_fast, c_url, palette, d_key)
    inner += rotating_cloud(_saturn_oval_storm(w_fast, c_url, palette, ids, d_key, sun=sun), w_slow, STORM_CX, STORM_CY)
    if illumination:
      inner += group(f"scale(1 {POLAR_RY / RADIUS:.8f})", illumination) + globe_shadow + "</g>"
    else:
      lighting = render_planet_lighting(
          sun, palette, SvgIds(f"{id_prefix}lit_"),
          slug="saturn", ry=POLAR_RY, detail=d_key,
          cast_shadows=moon_shadows, ring_shadows=globe_shadow,
          fast_phase=fast_phase, screen_scale=screen_scale,
      )
      inner += lighting + "</g>"
    return defs + back_ring + inner + limb_outline(palette, screen_scale, POLAR_RY) + front_ring

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
      illumination: str = "",
      moon_lights: list[str] | None = None,
      moon_coverages: list[float] | None = None,
  ) -> str:
    ids = SvgIds(id_prefix)
    w_fast = tau * f_fast / FAST_FRAMES
    return "".join(
        _render_moon(
            i, m, w_fast, f_fast, palette, ids, 1.0 if anim is None else anim["sprites"][i],
            moon_lights[i] if moon_lights else illumination,
            moon_coverages[i] if moon_coverages else 0.0,
        )
        for i, m in enumerate(MOONS)
    )

  def draw_frame(self, f_fast: float, f_slow: float, palette: ThemePalette, anim: dict | None = None) -> bytes:
    return orbit_frame(self, MOONS, f_fast, f_slow, palette, anim)

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
