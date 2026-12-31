"""Jupiter — sculptural 3D gas giant with Juno polar crown, Oval BA, and 13 dark-ink moons.

Preserves the exact 16 s / 8 s animation cadence, turbulent belt entrainment,
Great Red Spot fluid dynamics, and all 13 moons while elevating the globe with
a sunlit velvety underpainting, multi-hue mineral belt glazes, Juno equatorial
plume festoons, north-polar cyclone crown, southern Oval BA + pearls, and an
upper-right atmospheric scattering glow. The original untouched Catppuccin
baseline remains archived in ``outputs/``.
"""

from __future__ import annotations

from math import ceil, copysign, cos, exp, hypot, pi, radians, sin, sqrt, tau
from pathlib import Path
from statistics import median_low
import subprocess as sp

from ..geometry import SYSTEM_FRAMES, surface_frame
from ..lighting import Sun, shadow_ink, subsolar_focus
from ..orbits import SCALES, limb_outline, orbit_frame
from ..rings import Band, dust_rings
from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..svg import SvgIds, grad, group, oval, path, pts_d, strokes
from ..surface import SurfaceMap, moon_ground, moon_terrain, rotating_cloud
from ..theme import ThemePalette, mix


def _q(v: float) -> float:
  """Quantize floats to avoid signed-zero and IEEE-754 flip jitter at loop seams."""
  r = round(v, 8)
  return 0.0 if abs(r) < 1e-7 else r

# latitude height, half width, arc travelled per loop, phase, brush amplitude
BELTS = [
    (-182, 2.0, 106, 2.0, 0.39),
    (-156, 5.4, 144, 4.6, 0.73),
    (-119, 9.0, 186, 1.8, 1.0),
    (-79, 5.6, 147, 2.35, 0.87),
    (-36, 12.3, 211, 5.2, 1.0),
    (2, 2.8, 168, 1.6, 0.55),
    (28, 8.0, 151, 3.5, 0.85),
    (73, 6.8, 181, 1.2, 0.95),
]

# contour, palette tint attr, blink frame, eye radii, tilt, gaze (local x,y)
COMPANIONS = {
    0: (
        "M-23 -4 C-22 -14 -12 -21 -4 -21 Q1 -24 9 -21 C19 -17 25 -10 24 3 "
        "C24 15 15 21 7 21 Q3 23 -8 21 C-20 18 -26 8 -23 -4Z",
        "rose", 68, 6.1, 7.1, 4, 1.1, 1.6,
    ),
    1: (
        "M-25 0 Q-24 -13 -16 -16 C-10 -21 -3 -22 4 -20 Q15 -21 19 -13 "
        "C26 -10 27 0 24 7 Q22 16 12 18 C0 23 -7 22 -17 16 Q-27 12 -25 0Z",
        "mint", 22, 5.9, 6.1, -3, -0.6, 1.6,
    ),
    4: (
        "M-24 8 Q-27 2 -24 -7 C-21 -16 -11 -22 -4 -21 Q2 -23 10 -20 "
        "C22 -17 26 -6 25 2 C24 8 20 9 21 12 Q16 20 6 20 Q-5 23 -10 20 "
        "C-17 19 -22 15 -24 8Z",
        "rust", 115, 5.85, 6.65, 2, -1.5, 0.25,
    ),
    5: (
        "M-21 -9 Q-16 -17 -9 -19 C0 -24 6 -23 15 -19 Q22 -15 22 -8 "
        "C26 -2 23 9 18 14 Q16 21 5 22 C-3 25 -16 20 -18 14 Q-26 5 -21 -9Z",
        "blue", 148, 5.6, 6.8, -4, 1.55, 0.35,
    ),
    6: (
        "M-25 1 C-23 -10 -14 -20 -7 -19 Q-4 -22 7 -20 C19 -20 25 -11 25 0 "
        "Q25 11 19 14 C13 21 -5 23 -14 17 Q-25 13 -25 1Z",
        "gold", 47, 6.25, 5.9, 2, -0.5, 1.6,
    ),
    7: (
        "M-22 -1 Q-22 -15 -11 -20 Q-8 -23 -1 -22 C6 -25 16 -20 19 -14 "
        "Q25 -6 22 2 C24 12 14 22 5 22 C-9 26 -21 15 -20 9 Q-24 5 -22 -1Z",
        "mauve", 92, 5.8, 7.25, 4, 1.2, 1.2,
    ),
    9: (
        "M-24 -3 Q-23 -13 -15 -16 C-9 -22 1 -22 12 -18 Q20 -17 23 -8 "
        "C29 2 23 12 16 16 C9 18 9 22 0 21 Q-10 23 -17 16 C-25 12 -27 4 -24 -3Z",
        "blush", 56, 5.95, 6.25, 1, -1.45, 0.15,
    ),
    11: (
        "M-24 -6 C-20 -14 -12 -24 1 -21 C10 -23 17 -18 20 -12 Q27 -6 23 4 "
        "C24 12 16 20 10 20 Q6 23 -2 21 C-11 22 -20 16 -21 11 Q-27 5 -24 -6Z",
        "ice", 172, 6.1, 6.65, -2, -1.4, -0.55,
    ),
    12: (
        "M-22 -7 C-16 -17 -12 -20 -4 -20 Q2 -23 10 -20 C20 -18 27 -4 23 4 "
        "Q25 8 18 13 C11 21 4 24 -5 21 Q-13 21 -19 14 C-24 10 -26 0 -22 -7Z",
        "periwinkle", 133, 5.95, 7.0, -2, 0.85, 1.6,
    ),
}

MOONS = [
    (748, 379, 8, -15, (-2.1, 0.5, 5.8, 0.4)),
    (733, 409, 11, 9, (-1.4, 1.3, 4.8, -1.8)),
    (748, 444, 18, 5, (-1.7, -0.9, 3.3, 2.9)),
    (729, 493, 24, -7, (-2.1, -1, 4.7, 4.5)),
    (782, 477, 17, -12, (0.2, -2, -1.7, 4.6)),
    (764, 536, 14, 10, (-1.2, 1.1, 4.7, -2.1)),
    (1161, 343, 10, -8, (1.5, 1.6, 4.4, -4.4)),
    (1180, 382, 12, 12, (-1.2, 1.6, 5.6, 2.4)),
    (1154, 417, 27, -14, (-1.2, 1.6, 5.5, 2.4)),
    (1194, 403, 13, -6, (2, 0.5, 0.2, 5.7)),
    (1177, 596, 24, 11, (0.2, 1.9, -4, 1.6)),
    (1215, 586, 14, -9, (0.2, 1.9, -4, 1.7)),
    (1155, 551, 9, -6, (-2.1, 1.2, -6.9, 1.6)),
]

INTRO_ORDER = (6, 0, 7, 1, 9, 2, 8, 4, 3, 12, 5, 11, 10)
STARS = (
    (705, 459, 5),
    (807, 397, 3),
    (1126, 365, 4),
    (1227, 487, 5),
    (1197, 642, 3),
)


def storm_drift(w: float) -> tuple[float, float]:
  return 2.6 * sin(w), 0.55 * sin(2 * w)


def atan2_safe(y: float, x: float) -> float:
  from math import atan2

  return atan2(y, x)


ORRERY_BELTS = BELTS + [
    (118, 5.8, 136, 0.6, 0.72),
    (151, 7.1, 126, 3.1, 0.58),
    (185, 3.6, 94, 5.5, 0.41),
]
JET_TURN_OFFSETS = (1, -1, 0, -1, 1, 0, 0, -1, 1, 0, -1)


def _current(i: int, w: float, color: str, sun: Sun, pal: ThemePalette, detail: str) -> str:
  hero = detail in ("hero", "full")
  height, half, travel, ph, amplitude = ORRERY_BELTS[i]
  rho = sqrt(RADIUS * RADIUS - height * height)
  inv_rho = 1.0 / rho
  limb = pi * rho * 0.5
  circ = tau * rho
  n_waves = max(3, round(circ / travel))
  step = circ / n_waves
  r2 = float(RADIUS * RADIUS)
  rolls = []
  accents = []
  flip = 1.0 if i in (0, 3, 6, 7) else -1.0
  # Co-rotate zonal bands on the 360° sphere with exact integer harmonics.
  for side, offset in [(-1, 0), (1, 0.48)]:
    for k in range(n_waves):
      lon0_co = tau * (k + offset) / n_waves - ph / n_waves
      lon0_co += 0.042 * (tau / n_waves) * sin(3.0 * lon0_co + side + ph)
      lon_s = ((lon0_co + w + pi) % tau) - pi
      for wrap in (0.0, -tau, tau):
        u0 = rho * (lon_s + wrap)
        if abs(u0) > limb + step:
          continue
        life = 0.5 + 0.5 * sin(4.0 * lon0_co + 1.8 * ph + side * 1.6 - w)
        bend = 0.5 + 0.5 * cos(11.0 * lon0_co - ph + side - w)
        reach = (0.123 + 0.104 * bend) * step
        depth = (5 + 4 * life + 4.3 * bend) * amplitude
        strength = (0.65 + 6.35 * life ** 1.9) * side * flip
        v0 = side * (half + depth * (-0.03 + 0.17 * cos(7.0 * lon0_co - w + ph)))
        rolls.append((u0, v0, reach, depth, 1.0 / reach, 1.0 / depth, 2.5 * reach, strength))
        accents.append((u0, v0, reach, strength, lon0_co))

        if (i, side) in ((2, 1), (4, -1), (6, 1), (3, -1)):
          r_rx = 0.48 * reach
          r_ry = 0.67 * depth
          rolls.append((u0 - reach * 0.94, v0 * 0.93, r_rx, r_ry, 1.0 / r_rx, 1.0 / r_ry, 2.5 * r_rx, -0.49 * strength))

  _cos, _sin, _exp, _sqrt = cos, sin, exp, sqrt
  _rolls = rolls

  def project(u, v, vortices=_rolls):
    for u0, v0, rx, ry, inv_rx, inv_ry, bound, turn in vortices:
      du = u - u0
      if -bound < du < bound:
        a = du * inv_rx
        b = (v - v0) * inv_ry
        theta = turn * _exp(-1.8 * (a * a + b * b))
        # Taper local eddy deformation smoothly to zero before support ends.
        t_env = (2.5 - abs(a)) / 1.1
        if t_env < 1.0:
          theta *= t_env * t_env * (3.0 - 2.0 * t_env)
        cs, sn = _cos(theta), _sin(theta)
        u = u0 + rx * (a * cs - b * sn)
        v = v0 + ry * (a * sn + b * cs)

    longitude = u * inv_rho
    z = _cos(longitude)
    if z < 0.0:
      z = 0.0
    lon_co = longitude - w
    q = n_waves * lon_co + ph
    r = 7.0 * lon_co + ph * 0.67
    swell = 3.9 * _sin(r) + 1.6 * _sin(16.0 * lon_co - ph)
    swell += 1.18 * _sin(2.0 * q + 0.07 * v) + 0.74 * _sin(37.0 * lon_co + ph + v * 0.18)
    swell += 0.37 * _sin(64.0 * lon_co + 0.3 * v + 2.0 * ph)
    width = 1.0 + 0.20 * _sin(q + 0.9) + 0.18 * _cos(11.0 * lon_co + ph) + 0.115 * _sin(3.0 * q - 0.1 * v)
    y = height + (v * width + amplitude * swell) * (0.7 + 0.3 * z) - 0.087 * rho * (1.0 - z)
    xr = r2 - y * y
    base_x = _sqrt(xr) if xr > 0.0 else 0.0
    x = base_x * _sin(longitude)
    if abs(u) > limb:
      x = copysign(base_x + abs(u) - limb, u)
    return (x, y)

  steps = ceil((limb + 4) * (2.0 if hero else 0.55))
  span_u = 2 * limb + 8
  inv_steps = span_u / steps
  edge = [(-limb - 4) + j * inv_steps for j in range(steps + 1)]
  strip = [project(u, -half) for u in edge]
  strip += [project(u, half) for u in reversed(edge)]
  strip_d = pts_d(strip)
  result = path(strip_d, color)

  # Subtle multi-hue mineral glazes giving Jupiter sculptural chromatic depth
  glaze_specs = (
      (mix(pal.periwinkle, pal.mauve, 0.50), 0.26),
      (pal.gold, 0.20),
      (pal.peach, 0.26),
      (pal.blush_bright, 0.20),
      (pal.gold, 0.28),
      (pal.storm_rim, 0.30),
      (pal.peach, 0.26),
      (pal.gold, 0.22),
      (pal.peach, 0.22),
      (pal.gold, 0.19),
      (pal.mauve, 0.24),
  )
  glaze_col, glaze_op = glaze_specs[i]
  result += path(strip_d, glaze_col, glaze_op)

  result += _curl_accents(project, accents, ph, half, w, pal, 86 if hero else 32)
  if i in (2, 4, 6) and (hero or i in (2, 4)):
    result += _split_jet(project, step, n_waves, rho, limb, ph, half, w, pal.ink, steps=96 if hero else 44)
  if hero and i == 4:
    # Juno Equatorial Zone ammonia-ice plume crests & slate-blue hot-spot festoons
    festoon_col = mix(pal.slate_2, pal.periwinkle, 0.42)
    for k in range(n_waves):
      lon_c_co = tau * (k + 0.52) / n_waves - ph / n_waves
      lon_c = ((lon_c_co + w + pi) % tau) - pi
      for wrap in (0.0, -tau, tau):
        c = rho * (lon_c + wrap)
        if abs(c) > limb + step:
          continue
        fade = 0.48 + 0.52 * sin(5.0 * lon_c_co + ph)
        fa, fb, pa, pb = [], [], [], []
        for j in range(37):
          t = j / 18.0 - 1.0
          u = c + step * 0.24 * t
          v_f = -half * 0.42 + 2.2 * sin(3.0 * t + ph - 6.0 * lon_c_co + w)
          h_f = (1.0 - t * t) ** 1.8 * half * 0.16
          fa.append(project(u, v_f - h_f))
          fb.append(project(u, v_f + h_f))
          v_p = half * 0.18 + 1.8 * cos(2.6 * t + ph + w)
          h_p = (1.0 - t * t) ** 1.7 * half * 0.18
          pa.append(project(u, v_p - h_p))
          pb.append(project(u, v_p + h_p))
        result += path(pts_d(fa + fb[::-1]), festoon_col, _q(0.24 + 0.26 * fade))
        result += path(pts_d(pa + pb[::-1]), pal.blush_bright, _q(0.22 + 0.24 * fade))
  if hero and half > 4:
    result += _cloud_relief(project, accents, half, ph, w, pal, sun)
  return result


def _cloud_relief(project, accents, half, ph, w, pal, sun):
  """Ink the edges of the jet rolls and catch small, raised clouds in their wakes."""
  light = radians(sun.angle)
  reach = 2.8 * sun.lateral
  offset = f"translate({-reach*cos(light):.2f} {-reach*sin(light):.2f})"
  lines, clouds = [], []
  for u0, v0, rx, turn, lon in accents:
    side = copysign(1, v0)
    direction = copysign(1, turn) * side
    crest = cos(7 * lon + ph)
    sweep = direction * rx * (3.1 + 0.62 * crest)
    # Both strokes travel through the same vortex field as the parent
    # ribbon, one biting into the band and the other trailing just outside.
    for bias, width, tint, density in (
        (-2.5, .88, pal.ink, .51),
        (4.7, 1.24, pal.periwinkle if side > 0 else pal.blush_bright, .49),
    ):
      left, right = [], []
      for j in range(69):
        t = j / 68
        taper = sin(pi*t)
        u = u0 + sweep * (t - .36)
        v = side * (half + bias + 1.6 * sin(6*t + ph + lon - w) * taper)
        h = width * taper**1.4 * (1 + .45 * sin(11*t + ph - w))
        left.append(project(u, v - h))
        right.append(project(u, v + h))
      lines.append(path(pts_d(left + right[::-1]), tint, density + .16 * crest))

    # Juno's bright pop-up clouds gather at the edges of swirls. Project
    # each little tuft before offsetting the shared shadow away from the Sun.
    if sin(3*lon + ph + side) > .3:
      for along, across, size in ((.63, 5, 1), (.93, 7, .59), (1.14, 5.4, .37)):
        u = u0 + direction * rx * along
        v = side * (half + across + 1.6 * sin(4*lon + w))
        x, y = project(u, v)
        # Let the foot drift with the eddy, but keep the cloud top compact.
        # The apparent east-west size collapses as it rounds the limb.
        radius = sqrt(max(1, RADIUS**2 - y*y))
        scale = size * (1 + .26 * crest)
        dx = direction * scale * sqrt(max(0, 1 - (x/radius)**2))
        dy = side * scale
        clouds.append(f"M{x-6*dx:.2f},{y:.2f} q{6*dx:.2f},{-4*dy:.2f} {10*dx:.2f},0 "
                      f"q{-2*dx:.2f},{4*dy:.2f} {-10*dx:.2f},0Z")
  tufts = "".join(clouds)
  if not tufts:
    return "".join(lines)
  return "".join(lines) + group(offset, path(tufts, pal.ink, .68)) + path(tufts, pal.catchlight, .88)


def _curl_accents(project, accents, ph: float, half: float, w: float, pal: ThemePalette, n: int) -> str:
  result = ""
  for u0, v0, rx, turn, lon0_co in accents:
    side = copysign(1, v0)
    wind = copysign(1, turn) * side
    length = rx * (2.1 + 0.55 * cos(7.0 * lon0_co + ph))
    strength = 0.51 + 0.49 * sin(5.0 * lon0_co + 1.2 * ph - w)
    outer, inner = [], []
    for j in range(n + 1):
      t = j / n
      taper = sin(t * pi) ** 1.25
      u = u0 + wind * length * (t - 0.36)
      v = side * (half - taper * (1.8 + 0.23 * half + 0.6 * cos(t * 9 + w)))
      h = taper * (0.4 + 0.12 * half + 0.9 * strength)
      outer.append(project(u, v - side * h))
      inner.append(project(u, v + side * h))
    ink, density = (
        (pal.cut_highlight, 0.22 + 0.34 * strength)
        if side < 0
        else (pal.cut_shadow, 0.25 + 0.48 * strength)
    )
    result += path(pts_d(outer + inner[::-1]), ink, density)
  return result


def _split_jet(project, step: float, n_waves: int, rho: float, limb: float, ph: float, half: float, w: float, ink_col: str, steps: int = 96) -> str:
  result = ""
  half_s = steps * 0.5
  for k in range(n_waves):
    lon_c_co = tau * (k + 0.24) / n_waves - ph / n_waves
    lon_c = ((lon_c_co + w + pi) % tau) - pi
    for wrap in (0.0, -tau, tau):
      c = rho * (lon_c + wrap)
      if abs(c) > limb + step:
        continue
      swoop = 0.55 + 0.45 * sin(5.0 * lon_c_co + ph)
      width = step * (0.285 + 0.125 * cos(7.0 * lon_c_co - w + ph))
      a, b = [], []
      for j in range(steps + 1):
        t = j / half_s - 1.0
        u = c + width * t
        v = half * (0.18 + 0.34 * sin(3 * t + ph - 8.0 * lon_c_co + w) + 0.15 * sin(7 * t + w + ph))
        h = (1 - t * t) ** 2 * half * 0.14 * (1 + 0.48 * sin(5 * t + 7.0 * lon_c_co - w))
        a.append(project(u, v - h))
        b.append(project(u, v + h))
      result += path(pts_d(a + b[::-1]), ink_col, 0.13 + 0.55 * swoop)
  return result


def _juno_polar_crown(w_slow: float, w_fast: float, pal: ThemePalette, detail: str, *, south: bool = False) -> str:
  """Juno north & south polar stratospheric haze & foreshortened cyclone crowns."""
  hero = detail in ("hero", "full")
  cy = 196.0 if south else -196.0
  n = 84 if hero else 32
  phase_off = 1.4 if south else 0.0
  spin_dir = -1.0 if south else 1.0
  layers = (
      (122.0, 26.0, mix(pal.cut_shadow, pal.periwinkle, 0.38), 0.36),
      (92.0, 19.0, mix(pal.mauve, pal.peach, 0.36), 0.30),
      (58.0, 12.0, pal.gold, 0.22),
  )
  out = ""
  for rx, ry, col, op in layers:
    pts = []
    for j in range(n):
      t = tau * j / n
      mod = 1.0 + 0.03 * cos(5 * (t + spin_dir * w_slow) + phase_off)
      pts.append((rx * mod * cos(t), cy + ry * mod * sin(t)))
    out += path(pts_d(pts), col, op)
  if hero:
    out += oval(0, cy, 15, 3.6, pal.ink, 0.68)
    # Subtle Juno-style circumpolar cyclonic eddies orbiting smoothly around the central eye
    eddy_dark = mix(pal.periwinkle, pal.slate_2, 0.48)
    for k in range(6):
      ang = tau * k / 6.0 + spin_dir * w_slow + phase_off
      ex, ey = 46.0 * cos(ang), cy + 9.6 * sin(ang)
      out += oval(f"{ex:.2f}", f"{ey:.2f}", 9.5, 2.2, eddy_dark, 0.36)
      out += oval(f"{ex - 0.6:.2f}", f"{ey - 0.35:.2f}", 5.2, 1.15, pal.blush_bright, 0.28)
    ribbon_specs = (
        (0.0, 0.06, 78.0, 16.0, 2.4, pal.storm_rim, 0.56),
        (1.05, 0.22, 68.0, 14.0, 2.2, pal.blush_bright, 0.52),
        (2.10, 0.38, 74.0, 15.0, 2.3, pal.periwinkle, 0.50),
        (3.15, 0.54, 66.0, 13.0, 2.1, pal.peach, 0.52),
        (4.20, 0.70, 62.0, 12.0, 2.0, pal.blush_bright, 0.48),
        (5.25, 0.86, 56.0, 11.0, 1.9, pal.storm_rim, 0.50),
    )
    for arm, age0, r0, r1, wid, col, op in ribbon_specs:
      age = (w_fast / tau + age0) % 1.0
      env = _q(1.0 - cos(pi * age) ** 6)
      la, lb = [], []
      for j in range(25):
        u = j / 24.0
        t = arm + phase_off - tau * age * 0.25 + u * 3.1
        r = r0 + (r1 - r0) * u
        h = wid * env * (sin(pi * u) ** 0.92)
        la.append(((r - h) * cos(t), cy + 0.21 * (r - h) * sin(t)))
        lb.append(((r + h) * cos(t), cy + 0.21 * (r + h) * sin(t)))
      out += path(pts_d(la + lb[::-1]), col, _q(op * env))
  return out


def _southern_ovals(w_slow: float, w_fast: float, cut_url: str, pal: ThemePalette, detail: str, sun: Sun = Sun(-35, .55)) -> str:
  """Southern temperate Oval BA (Red Spot Jr.) and String-of-Pearls anticyclones."""
  hero = detail in ("hero", "full")
  sa = radians(sun.angle)
  sh_dx, sh_dy = -2.2 * cos(sa), -2.2 * sin(sa)
  sh_op = 0.24 + 0.14 * max(0.0, sun.elevation)
  cx = -64.0 + 1.6 * sin(w_fast + 1.2)
  cy = 104.0 + 0.4 * cos(2 * w_fast)
  n = 64 if hero else 24
  collar_pts = []
  dome_pts = []
  for j in range(n):
    t = tau * j / n
    wob = 1.0 + 0.045 * sin(3 * t + w_slow) + 0.025 * cos(5 * t - w_fast)
    collar_pts.append((cx + 24.0 * wob * cos(t), cy + 10.5 * wob * sin(t)))
    dome_pts.append((cx + 18.5 * wob * cos(t), cy + 8.0 * wob * sin(t)))
  out = (
      oval(f"{cx + sh_dx:.2f}", f"{cy + sh_dy:.2f}", 28, 12.5, pal.ink, _q(sh_op))
      + path(pts_d(collar_pts), cut_url, 0.74)
      + path(pts_d(collar_pts), pal.blush_bright, 0.36)
      + path(pts_d(dome_pts), mix(pal.storm_rim, pal.peach, 0.45), 0.92)
  )
  if hero:
    ba_ribbons = (
        (0.2, 0.12, 16.5, 4.8, 1.8, pal.storm_fringe_warm, 0.78),
        (1.9, 0.36, 15.0, 4.2, 1.6, pal.gold, 0.80),
        (3.5, 0.62, 13.8, 3.6, 1.5, pal.ejecta_core, 0.82),
        (5.0, 0.84, 12.6, 3.2, 1.4, pal.storm_shade, 0.62),
    )
    for arm, age0, r0, r1, wid, col, op in ba_ribbons:
      age = (w_fast / tau + age0) % 1.0
      env = _q(1.0 - cos(pi * age) ** 6)
      la, lb = [], []
      for j in range(25):
        u = j / 24.0
        t = arm - tau * age * 0.25 + u * 3.4
        r = r0 + (r1 - r0) * u
        h = wid * env * (sin(pi * u) ** 0.88)
        la.append((cx + (r - h) * cos(t), cy + 0.43 * (r - h) * sin(t)))
        lb.append((cx + (r + h) * cos(t), cy + 0.43 * (r + h) * sin(t)))
      out += path(pts_d(la + lb[::-1]), col, _q(op * env))
    hl, hr = [], []
    for j in range(17):
      u = j / 16.0
      t = sa - 0.78 + 1.56 * u
      h = 1.25 * (sin(pi * u) ** 1.1)
      hl.append((cx + (17.8 + h) * cos(t), cy + (7.7 + h * 0.43) * sin(t)))
      hr.append((cx + (17.8 - h) * cos(t), cy + (7.7 - h * 0.43) * sin(t)))
    out += path(pts_d(hl + hr[::-1]), pal.ejecta_core, 0.78)

  out = rotating_cloud(out, w_slow, cx, cy)

  # String of Pearls white anticyclonic ovals
  for px, py, rx, ry, col in (
      (-126.0 + 1.2 * cos(w_fast), 116.0, 11.5, 5.0, pal.frost),
      (16.0 + 1.2 * sin(w_fast + 2.4), 122.0, 10.5, 4.6, pal.blush_bright),
  ):
    pearl = (
        oval(f"{px + 0.7 * sh_dx:.2f}", f"{py + 0.7 * sh_dy:.2f}", f"{rx + 2.0:.2f}", f"{ry + 1.1:.2f}", pal.ink, _q(0.88 * sh_op))
        + oval(f"{px:.2f}", f"{py:.2f}", f"{rx:.2f}", f"{ry:.2f}", col, 0.86)
        + oval(f"{px + 0.8:.2f}", f"{py - 0.5:.2f}", f"{rx * 0.48:.2f}", f"{ry * 0.46:.2f}", pal.gold, 0.52)
    )
    out += rotating_cloud(pearl, w_slow, px, py)
  return out


def _atmosphere(w: float, color: str, storm_phase: float, pal: ThemePalette, ids: SvgIds, detail: str, orbit: float = 0, sun: Sun = Sun(-35, .55)) -> str:
  del ids
  extras = _juno_polar_crown(w, storm_phase, pal, detail, south=False)
  extras += _juno_polar_crown(w, storm_phase, pal, detail, south=True)
  bands = "".join(
      _current(i, (w + turns * orbit) % tau, color, sun, pal, detail)
      for i, turns in enumerate(JET_TURN_OFFSETS)
  )
  extras += _southern_ovals(w, storm_phase, color, pal, detail, sun=sun)
  return bands + extras


def _minor_terrain(i: int, rot: float, pal: ThemePalette) -> str:
  m = SurfaceMap(rot, 0.71, radius=24, ink=pal.ink, ejecta_core=pal.ejecta_core)
  tint = getattr(pal, COMPANIONS[i][1])

  def hollow(x, y, r):
    m.dab(x, y, r, tint, 0.67, rough=0.079)
    m.dab(x + 0.13 * r, y - 0.18 * r, 0.75 * r, pal.ink, rough=0.059)

  if i == 0:
    m.patch([(1, -16), (7, -20), (13, -19), (19, -14), (16, -9), (9, -10)], tint, 0.19)
    hollow(10, -13, 5.1)
    m.line([(2, -15), (4, -11), (8, -9), (12, -9)], 1.36, tint, 0.73)
    m.dab(16, -7, 1.8, tint, 0.76)
  elif i == 1:
    m.patch([(-24, -5), (-17, -13), (-12, -17), (-2, -22), (5, -19), (2, -13),
             (-5, -12), (-9, -9), (-13, -11), (-18, -7)], tint, 0.32)
    m.line([(-23, -5), (-17, -9), (-12, -11), (-9, -9), (-5, -13), (3, -15)], 2.07, tint, 0.66)
    m.line([(-17, -12), (-11, -14), (-9, -12), (-6, -14)], 1.18, tint, 0.47)
    m.dab(14, 10, 2.6, tint, 0.7, 1.24, 0.2)
  elif i == 4:
    m.patch([(-17, 16), (-12, 12), (-6, 13), (1, 9), (7, 9), (12, 6), (16, 6),
             (21, -3), (25, -6), (23, 9), (11, 19), (3, 20), (-3, 17), (-10, 18)], tint, 0.32)
    m.line([(-18, 15), (-11, 12), (-5, 13), (2, 10), (6, 10), (11, 6), (16, 5), (21, -4)], 1.85, tint, 0.69)
    m.line([(-11, 16), (-5, 16), (1, 12), (5, 13)], 1.35, tint, 0.54)
    hollow(-13, -10, 5.5)
    m.dab(-5, -14, 1.9, tint, 0.78)
    m.dab(-3, -11, 1.1, tint, 0.58)
    hollow(10, 12, 3.4)
  elif i == 5:
    m.patch([(2, -17), (8, -20), (15, -18), (21, -10), (22, 1), (17, -5),
             (11, -7), (9, -11), (6, -11)], tint, 0.31)
    m.line([(1, -17), (7, -10), (11, -9), (14, -6), (18, -5), (22, 0)], 2.05, tint, 0.74)
    m.line([(5, -20), (10, -14), (10, -12), (16, -10), (20, -5)], 1.55, tint, 0.71)
    m.line([(-23, 1), (-18, 5), (-15, 5), (-12, 11), (-7, 14)], 1.68, tint, 0.66)
    m.dab(-9, 12, 2.46, tint, 0.74, 1.35, 0.16)
  elif i == 6:
    m.patch([(3, 15), (10, 8), (18, 5), (16, 10), (13, 14), (7, 16)], tint, 0.20)
    m.patch([(7, 12), (10, 8), (13, 7), (15, 9), (13, 13), (10, 14)], tint, 0.78)
    m.line([(8, 10), (11, 9), (12, 7), (15, 8)], 1.17, tint, 0.84)
    m.dab(4, 13, 1.65, tint, 0.67)
    m.dab(17, 5, 1.48, tint, 0.85)
  elif i == 7:
    m.patch([(-20, 6), (-14, 6), (-9, 9), (-3, 10), (2, 16), (-7, 18), (-15, 14)], tint, 0.18)
    hollow(-12, 10, 5.15)
    hollow(-3, 14, 3.3)
    m.line([(0, -10), (6, -12), (11, -12), (14, -14), (21, -8)], 2.05, tint, 0.78)
    m.line([(7, -15), (12, -17), (16, -14)], 1.3, tint, 0.51)
  elif i == 9:
    m.patch([(-16, -14), (-9, -21), (-1, -20), (-4, -15), (-2, -12), (-10, -10)], tint, 0.30)
    m.line([(-15, -18), (-12, -13), (-9, -10), (-5, -11), (0, -10), (6, -12),
            (12, -9), (16, -8), (17, -3), (22, 1)], 1.77, tint, 0.78)
    m.line([(4, -11), (9, -15), (14, -16)], 1.26, tint, 0.53)
    hollow(11, 11, 3.94)
  elif i == 11:
    m.patch([(-21, -16), (-16, -13), (-10, -14), (-6, -11), (0, -10), (3, -8),
             (7, -14), (11, -12), (17, -13), (22, -20), (9, -24), (-16, -23)], tint, 0.34)
    m.line([(-21, -15), (-13, -14), (-9, -12), (-5, -12), (2, -9), (7, -14),
            (12, -12), (18, -13)], 1.76, tint, 0.78)
    m.line([(-11, -16), (-6, -15), (-1, -16), (4, -13)], 1.18, tint, 0.5)
    hollow(14, 10, 4.1)
    hollow(6, 13, 2.68)
    m.dab(0, 12, 1.42, tint, 0.72)
  elif i == 12:
    m.patch([(-22, -1), (-19, -11), (-14, -14), (-9, -13), (-13, -10),
             (-14, -7), (-17, -6)], tint, 0.25)
    m.line([(-21, -1), (-18, -7), (-15, -9), (-14, -12), (-9, -13)], 2.32, tint, 0.73)
    hollow(15, 8, 4.28)
  return "".join(m.ink)


def _io_map(m: SurfaceMap, pal: ThemePalette) -> str:
  gold, pale, lava = pal.peach, pal.gold, pal.lava
  d = pal.ink
  m.patch([(-21, -12), (-15, -14), (-12, -18), (-9, -17), (-6, -18), (-5, -15), (-7, -11),
           (-6, -8), (-10, -9), (-14, -7), (-17, -10)], gold, 0.82)
  m.patch([(-18, -12), (-14, -13), (-11, -17), (-8, -16), (-6, -14), (-9, -12), (-8, -9),
           (-11, -10), (-14, -9)], pale)
  m.line([(-21, -7), (-18, -8), (-16, -6), (-14, -7)], 1.4, gold)
  m.dab(-9, -14, 1.4, d)
  m.line([(-15, -18), (-13, -16), (-10, -14), (-11, -12), (-8, -10)], 1.55, d)
  m.patch([(-2, -10), (1, -14), (0, -17), (6, -16), (10, -19), (12, -14), (9, -11),
           (7, -9), (4, -11), (2, -9)], pale, 0.95)
  m.line([(0, -14), (5, -14), (8, -16), (14, -16)], 1.4, gold)
  m.dab(6, -13, 1.9, d, 1, 0.73, 0.25)
  m.dab(6, -13, 0.84, lava)
  m.line([(-4, -13), (-2, -16), (-4, -19), (2, -20), (5, -18)], 1.05, gold)
  m.patch([(-23, 4), (-20, 2), (-16, 0), (-12, 2), (-8, 6), (-11, 12),
           (-14, 15), (-19, 13)], pal.lava_apron, 0.58)
  m.patch([(-22, 5), (-19, 2), (-15, 1), (-11, 3), (-10, 7), (-11, 11), (-15, 14),
           (-19, 12), (-20, 9)], lava, 0.95)
  m.patch([(-20, 5), (-17, 3), (-14, 4), (-12, 7), (-13, 10), (-16, 11), (-19, 9)], d)
  m.line([(-18, 6), (-17, 8), (-14, 8), (-13, 11), (-9, 12)], 1.4, gold)
  m.dab(-16, 7, 1.35, pale)
  m.patch([(10, -10), (14, -13), (18, -11), (19, -7), (18, -4), (19, -1), (15, 1),
           (12, -4)], pale)
  m.patch([(12, -7), (15, -11), (17, -9), (16, -6), (18, -3), (15, -2)], d)
  m.dab(15, -6, 1.1, gold)
  m.line([(11, -13), (14, -14), (17, -13), (19, -8), (21, -7)], 1.1, lava)
  m.patch([(-11, 17), (-8, 13), (-6, 10), (-2, 11), (1, 9), (4, 12), (1, 14), (3, 17),
           (-3, 19), (-6, 17)], pale)
  m.patch([(-4, 10), (-3, 13), (1, 14), (4, 12), (2, 16), (-1, 17), (-5, 14)], gold)
  m.line([(-11, 18), (-6, 14), (-3, 15), (0, 13), (2, 14)], 2.1, gold)
  m.patch([(8, 12), (13, 9), (15, 6), (18, 6), (20, 9), (16, 11), (15, 15), (12, 14)], pale)
  m.line([(11, 15), (14, 11), (17, 10), (18, 6)], 1.15, gold)
  m.dab(14, 10, 1.8, d, 1, 0.74)
  m.line([(2, 19), (6, 19), (7, 16), (11, 15), (15, 16)], 1.6, gold)
  m.dab(20, 1, 2.2, gold, 1, 1.35, 0.20)
  for x, y, r, c in [
      (-19, -4, 1.4, gold), (-3, -17, 1, lava), (5, 16, 1.45, lava),
      (8, 13, 0.73, pale), (18, -13, 1.1, gold), (-6, 13, 1.4, d), (21, 1, 0.75, pale),
  ]:
    m.dab(x, y, r, c)
  return "".join(m.ink)


def _europa_map(m: SurfaceMap, pal: ThemePalette) -> str:
  ice, frost, rust = pal.ice, pal.frost, pal.rust
  m.patch([(-24, -8), (-13, -15), (-6, -13), (3, -18), (14, -9), (20, 3), (7, 8),
           (-8, 18), (-19, 12)], pal.blue, 0.17)
  m.patch([(11, 5), (14, 1), (18, -2), (21, 1), (20, 5), (17, 10), (13, 8)], rust, 0.52)
  for x, y, r in [(15, 3, 1.5), (18, 1, 1.1), (18, 5, 1.48), (15, 7, 0.9), (20, 3, 0.7)]:
    m.dab(x, y, r, frost, 0.96, 1.25, 0.23)
  for vein in [
      [(-24, -9), (-17, -10), (-13, -13), (-8, -14), (-4, -23)],
      [(-19, 17), (-14, 10), (-14, 6), (-10, 2), (-7, -6), (-7, -14), (-10, -24)],
      [(4, -22), (5, -14), (9, -8), (12, -4), (19, -5), (23, -8)],
      [(0, 24), (5, 14), (9, 11), (12, 4), (16, -3), (14, -13)],
      [(-17, 9), (-10, 11), (-6, 14), (3, 14), (9, 18), (15, 18)],
  ]:
    m.line(vein, 0.85, ice, 0.94)
  for ridge in [
      [(-25, 3), (-19, -6), (-15, -9), (-8, -10), (-4, -13), (3, -14), (10, -18), (18, -18)],
      [(-14, -23), (-11, -16), (-6, -11), (-5, -6), (1, 3), (3, 11), (8, 16), (9, 23)],
      [(-19, 19), (-10, 17), (-6, 13), (1, 10), (7, 9), (12, 4), (14, -1), (20, -7), (22, -15)],
      [(-23, -7), (-17, 1), (-15, 8), (-9, 13), (-5, 20), (-1, 24)],
  ]:
    m.line(ridge, 2.32, pal.ridge_dark, 0.93)
    m.line(ridge, 0.84, pal.blush, 1, -0.67)
    m.line(ridge, 0.70, pal.blush_bright, 0.99, 0.72)
  m.line([(-22, 4), (-18, 1), (-17, -6), (-11, -15)], 0.7, ice)
  m.line([(-3, -11), (0, -12), (4, -10), (9, -11), (16, -18)], 0.74, frost, 0.8)
  m.line([(5, 11), (12, 14), (16, 11), (21, 10)], 0.86, rust)
  for a, b, c in [
      ((-20, 12), (-16, 11), (-12, 15)), ((-12, 15), (-7, 14), (-2, 18)),
      ((-2, 18), (3, 16), (8, 18)), ((8, 18), (12, 14), (17, 14)),
  ]:
    m.line([a, b, c], 1.22, ice)
  m.ejecta(-10, 10, 1.5, pal.blush_bright, [(-4, -2), (-5, 1), (-2, 4), (2, 3), (4, 1), (0, -3)])
  return "".join(m.ink)


def _ganymede_map(m: SurfaceMap, pal: ThemePalette) -> str:
  blue, frost = pal.periwinkle, pal.frost
  m.patch([(-22, -22), (-14, -16), (-10, -18), (-4, -15), (-2, -17), (3, -16), (6, -19), (14, -15),
           (21, -17), (24, -26), (-22, -26)], frost, 0.64)
  m.line([(-16, -19), (-12, -18), (-8, -19), (-3, -17), (3, -20), (10, -18)], 1.6, frost)
  m.line([(-18, -15), (-10, -16), (-7, -14), (-3, -14), (1, -17)], 0.92, blue)
  m.patch([(-25, -10), (-15, -16), (-11, -14), (-7, -15), (-4, -12), (7, -7),
           (2, -3), (-7, -4), (-13, -8), (-17, -7)], pal.slate_1)
  m.patch([(-22, -7), (-15, -6), (-12, -9), (-11, -6), (-14, -4), (-17, 0), (-21, -1)], pal.slate_2, 0.73)
  m.line([(-24, -3), (-17, -5), (-12, -10), (-9, -15)], 1.22, blue)
  for j in range(4):
    m.line([(-21 + j * 2, -10 - j * 1.2), (-15 + j * 2, -11 - j), (-10 + j * 2, -9 - j * 1.25),
            (-7 + j * 2, -9 - j * 0.85), (1 + j * 1.4, -3 - j * 0.9)], 1.15, blue, 0.92)
  m.patch([(-24, 8), (-14, 9), (-10, 7), (-4, 10), (4, 8), (11, 10), (16, 7), (25, 6),
           (20, 13), (14, 14), (9, 17), (2, 16), (-2, 18), (-10, 15), (-16, 16)], pal.slate_3)
  for j in range(4):
    m.line([(-24, 9 + j), (-13, 10 + 1.5 * j), (-6, 10.6 + j * 1.8), (0, 11 + 1.44 * j),
            (8, 10 + 1.35 * j), (15, 11 + j * 0.75), (23, 7 + j * 1.6)], 0.98 + 0.18 * sin(j), blue)
  m.patch([(-9, 23), (-3, 17), (1, 15), (8, 7), (10, 3), (13, -1), (14, 3), (13, 8),
           (10, 12), (4, 16), (2, 20), (-5, 24)], pal.slate_4)
  m.line([(-19, 9), (-13, 12), (-9, 12), (-3, 15), (2, 13)], 1.35, pal.ink, 0.65)
  for j in range(3):
    m.line([(-9 + j * 3, 24), (-1 + 2 * j, 17), (4 + j * 2, 14), (7 + j * 2, 9), (12 + j, 1 + j)], 1.13, blue)
  for x, y, r in [(-17, 1, 2.1), (-15, 5, 0.8), (11, -12, 2.35), (16, -6, 1.2), (4, -13, 0.92), (-9, 18, 1.6)]:
    m.pit(x, y, r, blue)
  m.ejecta(14, 9, 1.8, pal.blush_bright, [(-8, -1), (-5, -4), (-2, -6), (1, -8), (3, -4), (6, -3),
                                          (4, 2), (0, 6), (-3, 5), (-5, 3)])
  return "".join(m.ink)


def _callisto_map(m: SurfaceMap, pal: ThemePalette) -> str:
  chalk, mauve = pal.chalk, pal.chalk_mauve

  def basin(x, y, core, rings):
    tilt = atan2_safe(y, x)
    squash = sqrt(1 - (x * x + y * y) / 576)
    m.dab(x, y, core * 1.55, pal.chalk_mid, 0.44, rough=0.12)
    m.dab(x, y, core, chalk, 0.88, rough=0.11)
    m.dab(x - 0.65, y + 0.46, core * 0.54, pal.blush_bright)
    for j, radius in enumerate(rings):
      for start, span in [(0.18, 2.1), (2.52, 1.06), (3.86, 2.37)]:
        pts = []
        for k in range(38):
          t = start + j * 1.37 + span * k / 37
          r = radius + 0.39 * sin(4 * t + j) + 0.25 * cos(7 * t - 2 * j) + 0.14 * sin(13 * t)
          u, v = squash * r * cos(t), r * sin(t)
          pts.append((x + u * cos(tilt) - v * sin(tilt), y + u * sin(tilt) + v * cos(tilt)))
        m.trace(pts, 1.24 - 0.09 * j, mauve, 0.96 - 0.11 * j)

  m.patch([(-23, 4), (-19, -1), (-14, 3), (-11, 9), (-6, 13), (5, 13), (2, 18),
           (-6, 20), (-13, 15), (-19, 14)], pal.chalk_dark, 0.46)
  m.patch([(8, -19), (11, -14), (15, -8), (22, -6), (21, -1), (15, -5), (9, -9)], pal.chalk_dark, 0.45)
  basin(-12.8, -8.7, 3.52, [5.35, 7.8, 10.5, 13.8])
  basin(14.6, -11, 2.0, [3.75, 5.85])
  for x, y, r in [
      (-17, 6, 2.5), (-15, 8, 1.05), (-11, 14, 3.25), (-6, 16, 1.55),
      (3, 13, 2.55), (8, 17, 1.65), (14, 7, 3.05), (17, 4, 1.23),
      (-2, -17, 2.45), (4, -13, 1.62), (1, -11, 1.13), (17, -3, 1.8),
  ]:
    m.pit(x, y, r, chalk)
  for j in range(26):
    t = 2.4 * j
    r = 16.6 + 4.8 * cos(7 * j)
    x, y = r * cos(t), r * sin(t)
    if hypot(x + 12.5, y + 9) < 5 or hypot(x - 16, y + 12.6) < 3 or (abs(x) < 13 and abs(y) < 8):
      x, y = 15 * sin(j * 1.68), 20 - 6 * sin(j * 1.68) ** 2
    m.pit(x, y, 0.53 + 0.61 * sin(j * 8) ** 2, mauve if j % 3 else chalk)
  return "".join(m.ink)


def _moon(i: int, x: float, y: float, r: float, a: float, o, w: float, f: float, pal: ThemePalette, ids: SvgIds, sc: float = 1, illumination: str = "", coverage: float = 0.0) -> str:
  if sc <= 0:
    return ""
  d_ink = pal.ink
  u, v, h, j = o
  x += u * (1 - cos(w)) + v * sin(w)
  y += h * (1 - cos(w)) + j * sin(w)
  companion = COMPANIONS.get(i)
  if companion:
    d, tint_attr, bc, rx_base, ry_base, tilt_deg, gx, gy = companion
    tint = getattr(pal, tint_attr)
    strength = .40
    phase = w + i * 1.8
    a += 4.8 * sin(phase) + 1.45 * sin(2 * w - i)
  else:
    pts = []
    for k in range(180):
      t = k * pi / 90
      z = 24 + 0.58 * sin(3 * t + i) + 0.32 * cos(5 * t - i) + 0.22 * sin(8 * t + i) + 0.18 * cos(17 * t + i)
      pts.append(f"{z * cos(t):.3f},{z * sin(t) * 0.945:.3f}")
    d = "M" + " ".join(pts) + "Z"
    # Bright ice on Europa, sulfur on Io, grooved Ganymede and darker Callisto.
    tint, strength = {
        2: (mix(pal.ice, pal.frost, .42), .67),
        3: (mix(pal.gold, pal.peach, .32), .69),
        8: (pal.periwinkle, .53),
        10: (pal.chalk, .41),
    }[i]
  s = moon_ground(d, ids.i(f"ground{i}"), pal, tint, strength)
  b = ""
  plume = ""
  rot = 6 * sin(w + i)

  if companion:
    rot = 10 * sin(phase - 0.6) + 2 * sin(2 * w + i)
    b = _minor_terrain(i, rot, pal)
  elif i == 3:
    b = _io_map(SurfaceMap(rot, 0.82, radius=24, ink=d_ink, ejecta_core=pal.ejecta_core), pal)
    b3 = 3 * w
    cx = 0.45 * sin(2 * w)
    vg = 0.82 + 0.28 * sin(b3 + 0.4)
    b += group(
        "rotate(-38) translate(0 -23)",
        oval(0, 0.45, f"{2.3 * vg:.2f}", f"{0.95 * vg:.2f}", pal.peach, 0.90)
        + oval(0, 0.35, f"{1.15 * vg:.2f}", f"{0.5 * vg:.2f}", pal.plume_core, 0.98),
    )
    pback = ids.i("plume_back")
    phaze = ids.i("plume_haze")
    pjet = ids.i("plume_jet")
    pg = (
        f'<radialGradient id="{pback}" gradientUnits="userSpaceOnUse" cx="0" cy="-2.8" r="6.8">'
        f'<stop offset="0" stop-color="{pal.plume_shadow}" stop-opacity=".42"/>'
        f'<stop offset=".65" stop-color="{pal.plume_shadow}" stop-opacity=".30"/>'
        f'<stop offset="1" stop-color="{pal.plume_shadow}" stop-opacity="0"/>'
        "</radialGradient>"
        f'<radialGradient id="{phaze}" gradientUnits="userSpaceOnUse" cx="0" cy="-2.6" r="6.6">'
        f'<stop offset="0" stop-color="{pal.gold}" stop-opacity=".82"/>'
        f'<stop offset=".45" stop-color="{pal.peach}" stop-opacity=".54"/>'
        f'<stop offset=".82" stop-color="{pal.rust}" stop-opacity=".26"/>'
        f'<stop offset="1" stop-color="{pal.rust}" stop-opacity="0"/>'
        "</radialGradient>"
        f'<linearGradient id="{pjet}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="-7.6">'
        f'<stop offset="0" stop-color="{pal.plume_core}" stop-opacity=".96"/>'
        f'<stop offset=".55" stop-color="{pal.peach}" stop-opacity=".70"/>'
        f'<stop offset="1" stop-color="{pal.rust}" stop-opacity="0"/>'
        "</linearGradient>"
    )
    sx, sy = 0.90 + 0.14 * sin(b3 - 0.6), 0.80 + 0.22 * sin(b3)
    umbrella = (
        path("M-5.8 1.4 C-5.7 -5.2 -3.1 -7.4 0 -7.4 C3.1 -7.4 5.7 -5.2 5.8 1.4 Z", f"url(#{pback})")
        + path("M-6.0 1.4 C-5.9 -5.5 -3.3 -7.7 0 -7.7 C3.3 -7.7 5.9 -5.5 6.0 1.4 Z", f"url(#{phaze})")
        + path(
            f"M-1.4 1.4 Q{-0.6 + 0.4 * cx:.2f} -3.0 {-3.0 + cx:.2f} -6.0 "
            f"Q{cx:.2f} -7.3 {3.0 + cx:.2f} -6.0 Q{0.6 + 0.4 * cx:.2f} -3.0 1.4 1.4 Z",
            f"url(#{pjet})",
        )
    )
    waves = ""
    for k in range(3):
      tp = (3 * f / FAST_FRAMES + k / 3) % 1
      wy = -0.6 - 6.8 * tp**0.82
      wx = cx * tp
      rw = 1.0 + 3.6 * tp**1.15
      rh = 0.65 + 1.05 * tp
      wop = 0.88 * sin(pi * tp) ** 0.85
      waves += path(
          f"M{wx - rw:.2f} {wy + rh * 0.4:.2f} Q{wx:.2f} {wy - rh * 1.15:.2f} {wx + rw:.2f} {wy + rh * 0.4:.2f} "
          f"Q{wx:.2f} {wy - rh * 0.25:.2f} {wx - rw:.2f} {wy + rh * 0.4:.2f} Z",
          pal.plume_core,
          wop,
      )
    pg += group(f"scale({sx:.3f} {sy:.3f})", umbrella) + waves
    for k in range(8):
      tp = (3 * f / FAST_FRAMES + k / 8) % 1
      uu = 0.60 + 0.40 * ((k * 3) % 8) / 7
      sig = 1 if k % 2 == 0 else -1
      px = sig * (1.0 + 6.4 * uu * tp)
      py = -34.0 * uu * tp * (1 - tp)
      pr = 0.82 * (1 - 0.50 * tp)
      pop = 0.95 * sin(pi * tp) ** 0.7
      scol = (pal.plume_core, pal.peach, pal.gold, pal.lava)[k % 4]
      pg += f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{pr:.2f}" fill="{scol}" fill-opacity="{pop:.2f}"/>'
    plume_dim = _q(1.0 - 0.55 * max(0.0, min(1.0, coverage)))
    plume = group("rotate(-38) translate(0 -22.2)", f'<g opacity="{plume_dim:.3f}">{pg}</g>' if plume_dim < 0.999 else pg)
  elif i == 2:
    b = _europa_map(SurfaceMap(rot, 0.66, radius=24, ink=d_ink, ejecta_core=pal.ejecta_core), pal)
  elif i == 8:
    b = _ganymede_map(SurfaceMap(rot, 0.71, radius=24, ink=d_ink, ejecta_core=pal.ejecta_core), pal)
  elif i == 10:
    b = _callisto_map(SurfaceMap(rot, 0.45, radius=24, ink=d_ink, ejecta_core=pal.ejecta_core), pal)

  s += moon_terrain(d, b, i, a, pal, ids, illuminated=bool(illumination))

  if plume:
    s = plume + s

  if not companion:
    bc = {2: 38, 3: 100, 8: 162, 10: 108}[i]
    iris_col, iris_op, rx_base, ry_base, tilt_deg, asym_r, asym_y = {
        3: (pal.peach, 0.45, 5.7, 6.1, -2.0, 0.20, 0.25),
        2: (pal.ice, 0.52, 5.8, 6.2, 2.5, -0.15, 0.20),
        8: (pal.periwinkle, 0.48, 5.6, 6.0, -1.5, 0.25, -0.15),
        10: (pal.chalk, 0.42, 5.5, 5.9, 1.8, -0.20, 0.15),
    }[i]
    gx = (1.35 if x < 960 else -1.35) + 0.55 * sin(w + i * 1.7)
    gy = 0.75 + 0.30 * cos(2 * w + i)
  else:
    iris_col, iris_op = tint, 0.35
    asym_r, asym_y = 0.27 * cos(i), 0.37 * sin(i)
    glance = ((1 + cos(w + 2.37 * i)) / 2) ** 10
    gx += 0.44 * sin(phase) + (1.9 if gx < 0 else -1.9) * glance
    gy += 0.33 * cos(2 * w + i) - 1.2 * glance

  df = f - bc
  if -4 < df < 0:
    blink = 0.5 * (1 - cos(pi * (df + 4) / 4))
  elif 0 <= df <= 1:
    blink = 1.0
  elif 1 < df < 7:
    blink = 0.5 * (1 + cos(pi * (df - 1) / 6))
  else:
    blink = 0.0
  la = radians(-(a + tilt_deg))
  cx1 = 0.85 * cos(la) + 0.85 * sin(la)
  cy1 = 0.85 * sin(la) - 0.85 * cos(la)
  c_r = 1.05 if companion else (0.95 if i == 2 else 0.88)
  halos = ""
  eyes = ""
  for k, sign in enumerate((-1, 1)):
    X = sign * (6.32 if companion else 6.05)
    Y = -0.8 + (asym_y if sign > 0 else -asym_y)
    erx = rx_base + (asym_r if sign > 0 else -asym_r)
    ery = ry_base + (asym_r * 0.8 if sign > 0 else -asym_r * 0.8)
    halos += oval(f"{X:.2f}", f"{Y:.2f}", f"{erx + 1.35:.2f}", f"{ery + 1.35:.2f}", d_ink)
    if blink >= 0.88:
      eyes += strokes(
          f"M{X - erx * 0.65:.2f} {Y + 1.2:.2f} Q{X:.2f} {Y + 2.3:.2f} {X + erx * 0.65:.2f} {Y + 1.2:.2f}",
          pal.eye_blink,
          0.60,
          0.42,
      )
    else:
      cid = ids.i(f"e{i}_{k}")
      eyes += f'<clipPath id="{cid}"><ellipse cx="{X:.2f}" cy="{Y:.2f}" rx="{erx:.2f}" ry="{ery:.2f}"/></clipPath>'
      inner = group(
          f"translate({X:.2f} {Y:.2f}) rotate({-(a + tilt_deg)}) translate({-X:.2f} {-Y:.2f})",
          oval(f"{X:.2f}", f"{Y:.2f}", f"{erx + 0.2:.2f}", f"{ery + 0.2:.2f}", ids.url("eye_gal")),
      )
      inner += oval(f"{X:.2f}", f"{Y - ery * 0.82:.2f}", f"{erx * 1.15:.2f}", f"{ery * 0.42:.2f}", d_ink, 0.14)
      px, py, pr = X - sign * 0.45 + gx, Y + gy, 2.75 if companion else 2.45
      inner += oval(f"{px - 0.12:.2f}", f"{py + 0.12:.2f}", f"{pr + 0.55:.2f}", f"{pr + 0.55:.2f}", iris_col, iris_op)
      inner += oval(f"{px:.2f}", f"{py:.2f}", f"{pr:.2f}", f"{pr * 1.04:.2f}", d_ink)
      inner += oval(f"{px + cx1:.2f}", f"{py + cy1:.2f}", f"{c_r:.2f}", f"{c_r:.2f}", pal.catchlight, 0.94)
      inner += oval(f"{px - cx1 * 0.65:.2f}", f"{py - cy1 * 0.65:.2f}", "0.36", "0.36", pal.catchlight_soft, 0.55)
      if blink > 0.005:
        lid_y = (Y - ery - 1.5) + blink * (2 * ery + 2.2)
        inner += path(
            f"M{X - erx - 2:.2f} {Y - ery - 4:.2f} H{X + erx + 2:.2f} V{lid_y:.2f} "
            f"Q{X:.2f} {lid_y + 1.3 * (1 - 0.5 * blink):.2f} {X - erx - 2:.2f} {lid_y:.2f} Z",
            d_ink,
        )
        if blink > 0.3:
          bot_y = (Y + ery + 1.5) - blink * (0.35 * ery + 1.2)
          inner += path(
              f"M{X - erx - 2:.2f} {Y + ery + 4:.2f} H{X + erx + 2:.2f} V{bot_y:.2f} "
              f"Q{X:.2f} {bot_y - 0.9:.2f} {X - erx - 2:.2f} {bot_y:.2f} Z",
              d_ink,
          )
      eyes += f'<g clip-path="url(#{cid})">{inner}</g>'
  s += group(f"rotate({tilt_deg} 0 -0.8)", halos + eyes)
  if illumination:
    s += f'<g clip-path="url(#{ids.i(f"m{i}")})">{group(f"rotate({-a})", illumination)}</g>'
  sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
  return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)


def _storm_collar(w: float, spin: float, color: str, pal: ThemePalette, detail: str) -> tuple[str, str]:
  phase = w - 1.5 * radians(spin)
  crests = [
      (pi + 0.16 * cos(phase), 0.35, 7.6, 3.1 + 1.5 * sin(phase + 0.6)),
      (-0.30 + 0.20 * cos(phase + 1.4), 0.28, 6.3, 2.35 + 1.8 * cos(phase - 0.2)),
  ]

  def point(t, v):
    for center, reach, depth, turn in crests:
      a = ((t - center + pi) % tau - pi) / reach
      b = v / depth
      angle = turn * exp(-1.8 * (a * a + b * b))
      cs, sn = cos(angle), sin(angle)
      t += reach * (a * (cs - 1) - b * sn)
      v = depth * (a * sn + b * cs)
    west = exp(-((t % tau - pi - 0.11 * sin(w)) / 0.46) ** 2)
    east = exp(-(((t + pi) % tau - pi + 0.14 * cos(w)) / 0.5) ** 2)
    r = 56 + v + 1.2 * sin(4 * t + phase) + 0.9 * cos(7 * t + 2 * phase) + 0.45 * sin(12 * t + 4 * phase)
    tail = (11 * west + 7 * east) * exp(0.043 * v)
    return 66 + (r + tail) * cos(t), 44 + 0.54 * r * sin(t) - 0.13 * tail * cos(t)

  n_edge = 540 if detail == "full" else 140
  edge = pts_d([point(tau * j / n_edge, 0) for j in range(n_edge)])
  ink = path(edge, color)
  if detail == "full":
    for center, reach, _, _ in crests:
      for offset, width, tint, opacity, lead in [
          (0.8, 1.5, pal.ink, 1, 0.19),
          (-3.6, 2.5, pal.cut_shadow, 0.72, -0.12),
          (-7.4, 1.25, pal.cut_highlight, 0.76, 0.35),
      ]:
        a, b = [], []
        for j in range(121):
          u = j / 120
          t = center + reach * (4.6 * u - 1.7) + lead + 0.13 * sin(phase + center)
          y = offset + 1.25 * sin(5 * u + 2 * center + phase)
          h = width * sin(pi * u) ** 1.45
          a.append(point(t, y - h))
          b.append(point(t, y + h))
        ink += path(pts_d(a + b[::-1]), tint, opacity)
  return edge, ink


def _storm_interior(w: float, spin: float, pal: ThemePalette, detail: str) -> tuple[str, str, str]:
  # A full turn permutes translucent quarter-speed ribbons. Keep their
  # paint order identical at equivalent phases, even in small thumbnails.
  w %= tau
  phase = w - radians(spin)
  rolls = []
  for angle, r, reach, depth, turn in [
      (0.28, 32, 0.43, 9, 3.8),
      (1.75, 43, 0.31, 8, -2.85),
      (2.85, 27, 0.53, 8.5, 3.8),
      (4.1, 44, 0.38, 8, 3.55),
      (5.16, 21, 0.44, 6, -2.1),
  ]:
    center = angle + 0.30 * cos(phase - 1.4 * angle)
    rolls.append((center, r + 1.6 * sin(phase + angle), reach, depth, turn * (0.78 + 0.30 * sin(phase + 2 * angle))))

  def point(t, r):
    for center, radius, reach, depth, turn in rolls:
      a = ((t - center + pi) % tau - pi) / reach
      b = (r - radius) / depth
      if a * a + b * b < 8:
        twist = turn * exp(-1.45 * (a * a + b * b))
        cs, sn = cos(twist), sin(twist)
        t += reach * (a * (cs - 1) - b * sn)
        r = radius + depth * (a * sn + b * cs)
    r += min(1, (r / 28) ** 1.8) * (
        1.26 * sin(2 * t + 0.11 * r + phase)
        + 0.85 * sin(5 * t - 0.17 * r + 2 * phase)
        + 0.47 * cos(9 * t + 0.13 * r + 3 * phase)
    )
    return r * cos(t), r * sin(t)

  n_rib = 160 if detail == "full" else 48

  def ribbon(start, sweep, r0, r1, width, tint, alpha, seed):
    left, right = [], []
    for j in range(n_rib + 1):
      u = j / n_rib
      t = start + sweep * u
      r = r0 + (r1 - r0) * u + 0.87 * sin(7 * u + seed + phase) * sin(pi * u)
      h = width * sin(pi * u) ** 0.84 * (
          1 + 0.24 * sin(9 * u + seed - phase) + 0.16 * cos(19 * u + 2 * seed - 2 * phase)
      )
      left.append(point(t, r - h))
      right.append(point(t, r + h))
    return path(pts_d(left + right[::-1]), tint, alpha)

  n_body = 420 if detail == "full" else 110
  body = pts_d([point(tau * j / n_body, 45.5) for j in range(n_body)])
  ink = ""
  for az in (0, pi):
    ink += ribbon(az - 0.5 * phase, 4.8, 45, 19, 1.6, pal.storm_vein_ochre, 0.74, 0.4)

  dk = pal.storm_darks
  lt = pal.storm_lights
  ribbons_spec = [
      (0.4, 0.28, 4.1, 47, 26, 3.65, dk[0], 0.74, 0.25),
      (3.3, 0.63, 3.5, 45, 20, 5.1, dk[1], 0.8, 0.25),
      (5.0, 0.93, 2.9, 44, 28, 3.5, dk[2], 0.8, 0.25),
      (1.7, 0.78, 4.8, 39, 9, 3.8, dk[3], 1, 1 / 3),
      (4.8, 0.42, 4.0, 39, 12, 4.0, dk[2], 1, 1 / 3),
      (3.2, 0.11, 4.6, 35, 11, 3.2, dk[2], 1, 1 / 3),
      (1.2, 0.08, 2.9, 40, 17, 2.3, lt[0], 0.98, 1 / 3),
      (2.3, 0.47, 3.7, 35, 16, 2.4, lt[1], 0.97, 1 / 3),
      (5.0, 0.75, 3.2, 34, 17, 2.6, lt[2], 0.96, 1 / 3),
  ]
  for launch, age0, sweep, r0, r1, width, tint, alpha, rate in ribbons_spec:
    age = (w / tau + age0) % 1
    strength = 1 - cos(pi * age) ** 6
    start = launch - tau * age * rate + 0.6 * radians(spin)
    ink += ribbon(start, sweep, r0, r1, width * strength, tint, alpha * strength, launch)

  ink += ribbon(-phase + 0.4, 8.45, 23, 1.85, 3.15, dk[4], 1, 1.7)
  ink += ribbon(-phase + 2.5, 7.0, 19, 2.2, 1.84, lt[3], 0.98, 0.3)
  ink += ribbon(-phase + 4.5, 3.9, 18, 5, 2.05, dk[5], 0.92, 0.75)
  ink += ribbon(-phase + 3.8, 4.4, 7.8, 0.65, 1.55, lt[4], 0.96, 1.8)

  fringe = ""
  for start in (0, pi / 2, pi, 3 * pi / 2):
    az = start - w / 4 + 0.5 * radians(spin)
    bias = 0.82 + 0.34 * sin(az + w)
    fringe += ribbon(az, 1.7, 51, 39, 2.3 * bias, pal.storm_fringe_warm, 0.92, az)
    ink += ribbon(az + 0.72, 1.18, 47, 38, 1.85 * bias, pal.storm_fringe_cool, 1, az)
  return body, ink, fringe


# Projected radial distances are compressed to fit the medallion. The two
# gossamer sheets overlap from the main ring to Amalthea's outer boundary.
# https://pds-rings.seti.org/jupiter/jupiter_rings_table.html
_MAIN_RING = Band(280, 295, 0, "peach", .20)
_JOVIAN_DUST = (
    Band(240, 280, 0, "slate_3", .05),   # diffuse inner halo
    Band(250, 280, 0, "cut_shadow", .06),
    Band(268, 280, 0, "blush", .07),
    Band(280, 374, 0, "cut_shadow", .07),  # Thebe
    Band(280, 342, 0, "ridge_dark", .07),  # Amalthea
    _MAIN_RING,
    Band(280, 285, 0, "slate_2", .17),
    Band(286, 291, 0, "gold", .20),
    Band(291, 294, 0, "sun_core", .46),
    Band(294, 295, 0, "ridge_dark", .30),
)


class JupiterWallpaper(PlanetWallpaper):
  index = 5
  slug = "jupiter"
  stem = "5-jupiter"
  title = "Jupiter"
  status = "production"
  subtitle = "Turbulent shear belts, Great Red Spot, 4 Galilean & 9 minor moons"
  axial_tilt_deg = -9.0
  loop_frames = SYSTEM_FRAMES
  moon_frames = SYSTEM_FRAMES
  surface_frames = LOOP_FRAMES
  companion_count = len(MOONS)
  companion_order = INTRO_ORDER
  stars = STARS

  orrery_radius = 36.0
  orrery_orbit_rx = 162.0
  orrery_orbit_ry = 68.0
  orrery_orbits_per_loop = 1
  orrery_phase_deg = 212.0

  def _storm_grad_def(self, pal: ThemePalette, ids: SvgIds) -> str:
    return (
        f'<radialGradient id="{ids.i("stormg")}" cx=".5" cy=".5" r=".55">'
        f'<stop offset="0" stop-color="{pal.storm_grad[0]}"/>'
        f'<stop offset=".6" stop-color="{pal.storm_grad[1]}"/>'
        f'<stop offset="1" stop-color="{pal.storm_grad[2]}"/>'
        "</radialGradient>"
    )

  def render_body(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      *,
      detail: str = "hero",
      id_prefix: str = "",
      anim: dict | None = None,
      include_cut: bool = True,
      illumination: str = "",
      screen_scale: float = 1.,
      orbit_phase: float = 0,
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    d_key = "hero" if hero else "orrery"
    w = tau * f_fast / FAST_FRAMES
    cut_id = ids.i("cut")
    ball_id = ids.i("ball")
    p = self._storm_grad_def(palette, ids)
    if include_cut:
      p += grad(cut_id, palette.sky_start, palette.sky_end, 'gradientUnits="userSpaceOnUse" x1="-362" y1="44" x2="345" y2="-477"')
    c_url = f"url(#{cut_id})"
    jbase_id = ids.i("jbase")
    jbase_hi = mix(mix(palette.ink, palette.mauve, 0.34), palette.ridge_dark, 0.28)
    jbase_mid = mix(palette.ink, palette.cut_shadow, 0.18)
    sa = radians(sun.angle)
    fx, fy = subsolar_focus(sun, 80.0)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{jbase_id}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="256">'
        f'<stop offset="0" stop-color="{jbase_hi}" stop-opacity=".86"/>'
        f'<stop offset=".62" stop-color="{jbase_mid}" stop-opacity=".90"/>'
        f'<stop offset="1" stop-color="{palette.ink}"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("jbase"))
    )
    rotation = tau * f_slow / LOOP_FRAMES
    inner += _atmosphere(rotation, c_url, w, palette, ids, d_key, orbit_phase, sun=sun)

    storm_sc = 1 if anim is None else anim.get("storm", 1)
    if storm_sc > 0:
      spin = 0 if anim is None else anim.get("spin", 0)
      storm_detail = "full" if hero else "orrery"
      ring_d, st = _storm_collar(w, spin, c_url, palette, storm_detail)
      ef = "translate(66 44) scale(1 .5)"
      bd, ink, fringe = _storm_interior(w, spin, palette, storm_detail)
      arms_svg = group(ef, ink)
      grsring_id = ids.i("grsring")
      grs_id = ids.i("grs")
      grsshade_id = ids.i("grsshade")
      grsrim_id = ids.i("grsrim")
      scx = round(66 + 24 * cos(sa), 1)
      scy = round(44 + 14 * sin(sa), 1)
      rx0 = round(66 - 26 * cos(sa), 1)
      ry0 = round(44 - 22 * sin(sa), 1)
      rx1 = round(66 + 28 * cos(sa), 1)
      ry1 = round(44 + 22 * sin(sa), 1)
      st += f'<clipPath id="{grsring_id}"><path d="{ring_d}"/></clipPath>'
      st += f'<clipPath id="{grs_id}"><path transform="{ef}" d="{bd}"/></clipPath>'
      st += (
          f'<radialGradient id="{grsshade_id}" gradientUnits="userSpaceOnUse" cx="{scx}" cy="{scy}" r="64">'
          f'<stop offset=".35" stop-color="{palette.storm_shade}" stop-opacity="0"/>'
          f'<stop offset="1" stop-color="{palette.storm_shade}" stop-opacity=".58"/>'
          "</radialGradient>"
      )
      st += (
          f'<linearGradient id="{grsrim_id}" gradientUnits="userSpaceOnUse" x1="{rx0}" y1="{ry0}" x2="{rx1}" y2="{ry1}">'
          f'<stop offset="0" stop-color="{palette.storm_rim}" stop-opacity="0"/>'
          f'<stop offset=".55" stop-color="{palette.storm_rim}" stop-opacity="0"/>'
          f'<stop offset="1" stop-color="{palette.storm_rim}" stop-opacity=".95"/>'
          "</linearGradient>"
      )
      st += f'<g clip-path="url(#{grsring_id})">{group(ef, fringe)}</g>'
      st += f'<path transform="{ef}" d="{bd}" fill="{ids.url("stormg")}"/>'
      st += f'<g clip-path="url(#{grs_id})">{arms_svg}<rect x="10" y="10" width="112" height="68" fill="url(#{grsshade_id})"/></g>'
      st += f'<g clip-path="url(#{grs_id})"><path transform="{ef}" d="{bd}" fill="none" stroke="url(#{grsrim_id})" stroke-width="3"/></g>'
      # Turbulent westward fishtail wake rotating glued to the Great Red Spot
      wake_svg = ""
      if hero:
        wt, wb = [], []
        for j in range(37):
          u = j / 36.0
          wx = 14.0 - 94.0 * u
          wy = 45.0 + 3.2 * sin(u * 9.0 - w) + 4.5 * (u ** 1.3)
          hh = (sin(pi * u) ** 1.15) * (8.5 + 2.4 * cos(u * 7.0 - w))
          wt.append((wx, wy - hh))
          wb.append((wx, wy + hh))
        wake_d = pts_d(wt + wb[::-1])
        wake_svg = path(wake_d, c_url, 0.56) + path(wake_d, palette.storm_rim, 0.24)
      sx, sy = storm_drift(w)
      sh_dx, sh_dy = -3.0 * cos(sa), -3.0 * sin(sa)
      sh_op = _q(0.20 + 0.14 * max(0.0, sun.elevation))
      shadow = oval(f"{66 + sx + sh_dx:.2f}", f"{44 + sy + sh_dy:.2f}", 66, 35, shadow_ink(palette), sh_op)
      st_tr = f"translate({sx:.3f} {sy:.3f}) translate(66 44) rotate(33.7) scale(.934 1) rotate(-33.7) translate(-66 -44)"
      if anim is not None:
        st_tr += f" translate(66 44) scale({storm_sc:.4f}) translate(-66 -44)"
      storm = wake_svg + shadow + group(st_tr, st)
      inner += rotating_cloud(storm, rotation, 66, 44)

    jglow_id = ids.i("jglow")
    jglow_vis = _q(max(0.0, min(1.0, (sun.elevation + 0.25) / 0.85)))
    inner += (
        f'<radialGradient id="{jglow_id}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="248">'
        f'<stop offset="0" stop-color="{palette.sun_core}" stop-opacity="{_q(0.22 * jglow_vis):.3f}"/>'
        f'<stop offset=".52" stop-color="{palette.peach}" stop-opacity="{_q(0.08 * jglow_vis):.3f}"/>'
        f'<stop offset="1" stop-color="{palette.peach}" stop-opacity="0"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("jglow"))
    )

    back, front = dust_rings(
        _JOVIAN_DUST, .11, sun, palette, ids, screen_scale, main=_MAIN_RING,
        fade=((240, 0), (271, .84), (280, 1), (295, 1), (341, .74), (374, 0)),
    )
    return p + back + inner + "</g>" + illumination + limb_outline(palette, screen_scale) + front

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
    w = tau * f_fast / FAST_FRAMES
    return "".join(
        _moon(
            i, *m, w, f_fast, palette, ids, 1 if anim is None else anim["sprites"][i],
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
    width, height = 288, 176
    size = width * height * 3
    pixels = sp.check_output([
        "ffmpeg", "-v", "error", "-i", str(video_path), "-vf",
        f"crop={width}:{height}:1876:1038", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
    ])
    if len(pixels) != self.loop_frames * size:
      raise ValueError(f"Expected {self.loop_frames} decoded frames")
    eye, collar = [], []
    scale = 2 * SCALES[self.slug]
    c, s = cos(radians(-self.axial_tilt_deg)), sin(radians(-self.axial_tilt_deg))
    for row in range(height):
      for col in range(width):
        x, y = (col - width / 2) / scale, (row - height / 2) / scale
        u, v = c * x - s * y, s * x + c * y
        i = 3 * (row * width + col)
        if abs(x) < 28 and abs(y) < 11:
          eye.extend((i, i + 1, i + 2))
        elif (u / 48) ** 2 + (v / 24) ** 2 > 1 and (u / 62) ** 2 + (v / 34) ** 2 <= 1:
          collar.extend((i, i + 1, i + 2))

    def sample_shift(frame):
      # Follow the projected storm centre at the midpoint of each frame
      # pair. Apply one mask to both frames so a jump remains measurable.
      phase = tau * surface_frame(self, frame - .5) / self.surface_frames
      depth = sqrt(RADIUS**2 - 44**2 - 66**2)
      x = 66*cos(phase) + depth*sin(phase)
      if depth*cos(phase) - 66*sin(phase) <= 0:
        return 0  # Check the background belts while the storm is hidden.
      dx = scale * (x - 66)
      return 3 * (round(dx*c) + width*round(-dx*s))

    from ..verify import iframe_baseline_offset, video_keyframe_indices
    keyframes = video_keyframe_indices(video_path)

    def check_region(offsets, label):
      def change(k):
        a, b = ((k - 1) % self.loop_frames) * size, (k % self.loop_frames) * size
        shift = sample_shift(k)
        a, b = a + shift, b + shift
        return sum(abs(pixels[a + i] - pixels[b + i]) for i in offsets) / len(offsets)

      offset = iframe_baseline_offset(
          change, keyframes, FAST_FRAMES, self.loop_frames, median_fn=median_low, max_allowed=0.75
      )
      # Each spin has different sunlight. Compare with adjacent frames so
      # illumination stays comparable. The lower median rejects a passing
      # shadow even when it covers all five samples on one side of the wrap.
      for k in range(0, self.loop_frames, FAST_FRAMES):
        nearby = median_low(change(k + j) for j in range(-5, 6) if j)
        step = change(k)
        # An I-frame can add an upward quantization bump (up to offset), but a
        # clean night-side keyframe must not be flagged as hesitating against a
        # bright-side offset.
        hi = nearby + (offset if k in keyframes else 0.0)
        if nearby <= 0 or step < 0.8 * nearby or step > 1.2 * hi:
          raise ValueError(f"{label} hesitates or jumps at frame {k} ({step:.3f} vs {nearby:.3f}..{hi:.3f})")

    check_region(eye, "Eye")
    check_region(collar, "Collar")
