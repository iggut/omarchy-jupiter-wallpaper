"""Neptune — world-class supersonic ice giant, Great Dark Spot & Triton geyser plume.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- 8 continuous supersonic cobalt/periwinkle/ice ``url(#cut)`` zonal jets with
  localized eddy rolls, secondary counter-eddies, high-res curl accents, split-jet
  incisions, methane-ice cirrus filaments, and full vortex entrainment around the
  Great Dark Spot.
- Jupiter-GRS-grade Great Dark Spot: asymmetric 2-crest folded collar with tapered
  slivers, 4 internal eddy rolls deforming 10 staggered-lifetime cobalt/periwinkle/
  frost spiral ribbons (8 s fast clock), sunlit rim highlight, and 4 feathery
  wind-sheared companion cirrus ribbons.
- Sculpted Scooter teardrop + wake (one circuit per turn) and swirling Dark Spot 2.
- Five faint rings with a compact group of arcs in the Adams ring.
- 5 dark-ink grounded moons: Triton (reticulated cantaloupe terrain, scalloped
  nitrogen cap with dark streaks & billowing dark-and-icy geyser plume), boxy
  Proteus (terraced Pharos crater), Nereid, Larissa & Galatea.
"""

from __future__ import annotations

from math import atan2, ceil, copysign, cos, exp, floor, hypot, pi, radians, sin, sqrt, tau
from pathlib import Path

from ..geometry import SYSTEM_FRAMES
from ..lighting import Sun, subsolar_focus
from ..orbits import limb_outline, orbit_frame
from ..rings import Band, dust_rings
from ..base import FAST_FRAMES, RADIUS, PlanetWallpaper
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad
from ..surface import SurfaceMap, jet_stroke, moon_ground, moon_terrain, render_eye_pair, rotating_cloud
from ..theme import ThemePalette, mix

# Voyager 2's 1989 weather pattern. Project the observed southern latitudes
# onto the disc before tilting the whole planet, in both compositions.
GDS_CX, GDS_CY = -44.0, RADIUS * sin(radians(18))
SCOOTER_CY = RADIUS * sin(radians(41))
DS2_CX, DS2_CY = 54.0, RADIUS * sin(radians(53))

# latitude height, half width, arc travelled per turn, phase, amplitude, wash attr
NEPTUNE_BELTS = [
    (-182, 3.6, 116, 0.5, 0.45, "periwinkle"),
    (-150, 7.8, 148, 2.2, 0.78, "blue"),
    (-108, 12.2, 174, 4.1, 1.00, "ice"),
    (-62, 9.8, 160, 1.3, 0.90, "blue"),
    (-14, 13.8, 186, 3.6, 1.00, "periwinkle"),
    (36, 10.6, 156, 5.2, 0.88, "blue"),
    (86, 8.8, 138, 2.4, 0.68, "ice"),
    (136, 6.4, 120, 0.9, 0.48, None),
]
ORRERY_BELTS = NEPTUNE_BELTS + [
    (168, 5.7, 104, 3.2, 0.44, 'blue'),
    (195, 3.4, 92, 4.7, 0.35, 'periwinkle'),
]

# 5 Neptunian moons: Triton (hero + plume), Proteus (boxy Pharos), Nereid, Larissa, Galatea
MOONS = (
    (738, 444, 29, -9, (-1.8, -1.0, 4.2, 2.8), "major", "triton"),
    (1162, 396, 20, 10, (1.4, 1.2, 3.8, -1.5), "major", "proteus"),
    (1198, 478, 15, -7, (1.2, -1.1, 3.6, 2.1), "minor", "nereid"),
    (774, 368, 12, 12, (-1.2, 1.0, 3.5, -1.6), "minor", "larissa"),
    (1124, 336, 11, -11, (1.1, -0.9, 3.2, 1.5), "minor", "galatea"),
)

MINOR_SPECS = {
    "nereid": (
        "M-23 -5 Q-22 -17 -10 -20 C3 -24 14 -19 21 -9 C26 2 22 15 11 20 "
        "Q-2 24 -15 18 Q-26 10 -23 -5Z",
        "periwinkle", 142, 5.9, 6.3, 3, -1.2, 0.5,
    ),
    "larissa": (
        "M-24 -2 C-22 -14 -12 -22 0 -21 C12 -22 23 -13 24 0 "
        "C24 12 14 21 2 21 Q-12 22 -21 12 Q-26 5 -24 -2Z",
        "chalk", 54, 6.0, 6.4, -2, 1.1, 0.6,
    ),
    "galatea": (
        "M-22 -6 Q-21 -16 -9 -20 C4 -23 16 -17 22 -7 C26 4 20 16 9 20 "
        "Q-4 23 -16 16 Q-25 8 -22 -6Z",
        "ice", 168, 5.9, 6.2, 4, -1.0, 0.4,
    ),
}

INTRO_ORDER = (4, 3, 2, 1, 0)

# Moved star away from Triton's plume (was (688, 392) colliding with plume tip)
STARS = (
    (696, 538, 5.0),
    (818, 330, 3.2),
    (1018, 294, 3.8),
    (1224, 494, 4.8),
    (1188, 632, 3.2),
)


def _gds_drift(w_fast: float) -> tuple[float, float]:
  return 2.6 * sin(w_fast), 0.65 * sin(2 * w_fast)


def _major_contour(name: str) -> str:
  if name == "proteus":
    return (
        "M-23 -8 C-21 -18 -11 -23 2 -22 C14 -23 23 -14 25 -2 "
        "L23 12 C18 21 7 24 -7 22 C-19 20 -25 10 -23 -8Z"
    )
  pts = []
  for k in range(180):
    t = k * pi / 90
    z = 24 + 0.50 * sin(3 * t + 1) + 0.26 * cos(5 * t - 2) + 0.16 * sin(8 * t)
    pts.append(f"{z * cos(t):.3f},{z * sin(t) * 0.955:.3f}")
  return "M" + " ".join(pts) + "Z"


def _neptune_current(i: int, w_slow: float, w_fast: float, cut_url: str, pal: ThemePalette, detail: str, sun: Sun = Sun(-35, .55)) -> str:
  hero = detail in ("hero", "full")
  height, half, travel, ph, amp, wash_attr = ORRERY_BELTS[i]
  rho = sqrt(max(1.0, RADIUS * RADIUS - height * height))
  inv_rho = 1.0 / rho
  limb = pi * rho * 0.5
  circ = tau * rho
  n_waves = max(3, round(circ / travel))
  step = circ / n_waves
  r2 = float(RADIUS * RADIUS)
  rolls = []
  accents = []
  flip = 1.0 if i in (0, 2, 5, 7) else -1.0
  # Co-rotate zonal jets on the 360° sphere with exact integer harmonics.
  for side, offset in ((-1, 0.0), (1, 0.48)):
    for k in range(n_waves):
      lon0_co = tau * (k + offset) / n_waves - ph / n_waves
      lon0_co += 0.040 * (tau / n_waves) * sin(3.0 * lon0_co + side + ph)
      lon_s = ((lon0_co + w_slow + pi) % tau) - pi
      for wrap in (0.0, -tau, tau):
        u0 = rho * (lon_s + wrap)
        if abs(u0) > limb + step:
          continue
        life = 0.5 + 0.5 * sin(4.0 * lon0_co + 1.5 * ph + side * 1.4 - w_slow)
        bend = 0.5 + 0.5 * cos(11.0 * lon0_co - ph + side - w_slow)
        reach = (0.13 + 0.095 * bend) * step
        depth = (4.6 + 3.8 * life + 3.2 * bend) * amp
        strength = (0.62 + 5.45 * life ** 1.85) * side * flip
        v0 = side * (half + depth * (-0.02 + 0.16 * cos(6.0 * lon0_co - w_slow + ph)))
        rolls.append((u0, v0, reach, depth, 1.0 / reach, 1.0 / depth, 2.4 * reach, strength))
        accents.append((u0, v0, reach, strength, lon0_co))
        if (i, side) in ((1, -1), (2, 1), (4, -1), (5, 1)):
          r_rx = 0.48 * reach
          r_ry = 0.68 * depth
          rolls.append((u0 - reach * 0.92, v0 * 0.93, r_rx, r_ry, 1.0 / r_rx, 1.0 / r_ry, 2.4 * r_rx, -0.52 * strength))

  _cos, _sin, _exp, _sqrt = cos, sin, exp, sqrt
  _rolls = rolls

  def project(u: float, v: float) -> tuple[float, float]:
    for u0, v0, rx, ry, inv_rx, inv_ry, bound, turn in _rolls:
      du = u - u0
      if -bound < du < bound:
        a = du * inv_rx
        b = (v - v0) * inv_ry
        theta = turn * _exp(-1.85 * (a * a + b * b))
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
        3.4 * _sin(7.0 * lon_co + ph * 0.7)
        + 1.6 * _sin(15.0 * lon_co - ph)
        + 1.0 * _sin(2.0 * q + 0.06 * v)
        + 0.45 * _sin(35.0 * lon_co + ph)
    )
    width = 1.0 + 0.19 * _sin(q + 0.8) + 0.15 * _cos(11.0 * lon_co + ph) + 0.09 * _sin(3.0 * q - 0.1 * v)
    y = height + (v * width + amp * swell) * (0.72 + 0.28 * z) - 0.08 * rho * (1.0 - z)
    xr = r2 - y * y
    base_x = _sqrt(xr) if xr > 0.0 else 0.0
    x = base_x * _sin(lon)
    if abs(u) > limb:
      x = copysign(base_x + abs(u) - limb, u)
    return x, y

  steps = ceil((limb + 4.0) * (1.8 if hero else 0.46))
  span_u = 2.0 * limb + 8.0
  inv_steps = span_u / steps
  edge = [(-limb - 4.0) + j * inv_steps for j in range(steps + 1)]
  strip = [project(u, -half) for u in edge] + [project(u, half) for u in reversed(edge)]
  strip_d = pts_d(strip)
  res = path(strip_d, cut_url, 0.46)
  wash_col = getattr(pal, wash_attr) if wash_attr is not None else pal.blue
  res += path(strip_d, wash_col, 0.56)

  if hero:
    if i not in (0, 9):
      for u0, v0, rx, turn, lon0_co in accents:
        side = copysign(1.0, v0)
        wind = copysign(1.0, turn) * side
        length = rx * 2.05
        strength = 0.48 + 0.52 * sin(4.0 * lon0_co + ph - w_slow)
        outer, inner = [], []
        n_curl = 68
        for j in range(n_curl + 1):
          t = j / n_curl
          taper = sin(t * pi) ** 1.24
          u = u0 + wind * length * (t - 0.36)
          v = side * (half - taper * (1.6 + 0.22 * half + 0.45 * cos(t * 9.0 + w_slow)))
          h = taper * (0.40 + 0.12 * half + 0.84 * strength)
          outer.append(project(u, v - side * h))
          inner.append(project(u, v + side * h))
        ink, op = (pal.frost, 0.34 + 0.40 * strength) if side < 0 else (pal.slate_2, 0.32 + 0.46 * strength)
        res += path(pts_d(outer + inner[::-1]), ink, op)
        # Broken nib lines roll into the crests. Pull the second, shorter
        # one out into the interleaving dark lane to show the wind shear.
        run = rx * wind
        edge_v = side * half
        res += jet_stroke(project, [
            (u0 - 1.3*run, edge_v, 0), (u0 - .3*run, edge_v, .9),
            (u0, edge_v, 1.4), (u0 + .5*run, edge_v, 1),
            (u0 + 2.1*run, edge_v - side, 0),
        ], pal.ink, .50 + .30*strength, steps=14)
        if side < 0:
          res += jet_stroke(project, [
              (u0 - .45*run, edge_v - 3, 0), (u0 + .25*run, edge_v - 3, .86),
              (u0 + 1.2*run, edge_v - 5, 1.24), (u0 + 2.8*run, edge_v - 8, 0),
          ], pal.ice, .36 + .36*strength, steps=10)
    # High-altitude bright methane-ice cirrus filaments with offset Voyager-2 cloud shadow relief
    if i in (1, 3, 5, 6, 8):
      for k in range(n_waves):
        lon_c_co = tau * (k + 0.62) / n_waves - ph / n_waves
        lon_c = ((lon_c_co + w_slow + pi) % tau) - pi
        for wrap in (0.0, -tau, tau):
          c = rho * (lon_c + wrap)
          if abs(c) > limb + step:
            continue
          fade = 0.5 + 0.5 * cos(5.0 * lon_c_co + ph)
          sa = radians(sun.angle)
          sh_u, sh_v = -2.2 * cos(sa), -2.2 * sin(sa)
          a_pts, b_pts, sa_pts, sb_pts = [], [], [], []
          for j in range(37):
            t = j / 18.0 - 1.0
            u = c + step * 0.25 * t
            v = -half * 0.35 + 1.9 * sin(3.5 * t + w_slow + ph)
            h = (1.0 - t * t) ** 1.75 * 1.65
            a_pts.append(project(u, v - h))
            b_pts.append(project(u, v + h))
            sa_pts.append(project(u + sh_u, v + sh_v - h * 0.9))
            sb_pts.append(project(u + sh_u, v + sh_v + h * 0.9))
          res += path(pts_d(sa_pts + sb_pts[::-1]), pal.ink, 0.26 * fade)
          res += path(pts_d(a_pts + b_pts[::-1]), pal.catchlight, 0.58 * fade)
          # Small elevated clouds cast distinct shadows in Voyager images.
          # Group the bright tips unevenly, with long, sheared-out tails.
          if cos(3*lon_c_co + ph) > -.15:
            for offset, lift, size in ((0, 5, 1), (-24, 10, .58), (18, 8, .34)):
              u = c + offset
              v = -half - lift + 1.5*sin(lon_c_co + ph + w_fast)
              plume = [
                  (u - 54*size, v + 4, 0), (u - 16*size, v + 1, 1.4*size),
                  (u - 5*size, v, 2.8*size), (u + 3*size, v - .4, 3.4*size),
                  (u + 15*size, v + 2.5, 0),
              ]
              shadow = [(x + sh_u, y + sh_v, h) for x, y, h in plume]
              res += jet_stroke(project, shadow, pal.ink, .23 + .25*fade)
              res += jet_stroke(project, plume, pal.catchlight, .46 + .49*fade)
    if i in (2, 4, 7):
      for k in range(n_waves):
        lon_c_co = tau * (k + 0.25) / n_waves - ph / n_waves
        lon_c = ((lon_c_co + w_slow + pi) % tau) - pi
        for wrap in (0.0, -tau, tau):
          c = rho * (lon_c + wrap)
          if abs(c) > limb + step:
            continue
          swoop = 0.52 + 0.48 * sin(4.0 * lon_c_co + ph)
          a_pts, b_pts = [], []
          for j in range(49):
            t = j / 24.0 - 1.0
            u = c + step * 0.27 * t
            v = half * (0.14 + 0.30 * sin(3.0 * t + ph + w_slow) + 0.10 * sin(6.0 * t + w_slow))
            h = (1.0 - t * t) ** 2 * half * 0.15
            a_pts.append(project(u, v - h))
            b_pts.append(project(u, v + h))
          res += path(pts_d(a_pts + b_pts[::-1]), pal.ink, 0.18 + 0.46 * swoop)
  return res


def _gds_collar(w_fast: float, pal: ThemePalette, ids: SvgIds, detail: str) -> tuple[str, str]:
  """Asymmetric 2-crest folded collar echoing Jupiter's Great Red Spot."""
  phase = w_fast
  crests = [
      (pi + 0.15 * cos(phase), 0.34, 7.2, 2.9 + 1.3 * sin(phase + 0.5)),
      (-0.28 + 0.18 * cos(phase + 1.3), 0.27, 6.0, 2.2 + 1.6 * cos(phase - 0.3)),
  ]

  def pt(t: float, v: float) -> tuple[float, float]:
    for center, reach, depth, turn in crests:
      a = ((t - center + pi) % tau - pi) / reach
      b = v / depth
      ang = turn * exp(-1.8 * (a * a + b * b))
      cs, sn = cos(ang), sin(ang)
      t += reach * (a * (cs - 1) - b * sn)
      v = depth * (a * sn + b * cs)
    west = exp(-((t % tau - pi - 0.10 * sin(w_fast)) / 0.46) ** 2)
    east = exp(-(((t + pi) % tau - pi + 0.13 * cos(w_fast)) / 0.5) ** 2)
    r = 52.0 + v + 1.1 * sin(4 * t + phase) + 0.8 * cos(7 * t + 2 * phase)
    tail = (9.5 * west + 6.5 * east) * exp(0.04 * v)
    return (r + tail) * cos(t), 0.53 * r * sin(t) - 0.11 * tail * cos(t)

  hero = detail in ("hero", "full")
  n_edge = 220 if hero else 72
  edge = pts_d([pt(tau * j / n_edge, 0.0) for j in range(n_edge)])
  ink = path(edge, ids.url("cut"), 0.80) + path(edge, pal.periwinkle, 0.24)
  if hero:
    for center, reach, _, _ in crests:
      for offset, width, tint, opacity, lead in (
          (0.6, 1.4, pal.ink, 0.92, 0.18),
          (-3.2, 2.3, pal.slate_2, 0.72, -0.10),
          (-6.6, 1.2, pal.frost, 0.78, 0.34),
      ):
        a, b = [], []
        for j in range(81):
          u = j / 80.0
          t = center + reach * (4.4 * u - 1.65) + lead + 0.12 * sin(phase + center)
          y = offset + 1.15 * sin(5 * u + 2 * center + phase)
          h = width * sin(pi * u) ** 1.45
          a.append(pt(t, y - h))
          b.append(pt(t, y + h))
        ink += path(pts_d(a + b[::-1]), tint, opacity)
  return edge, ink


def _great_dark_spot(w_slow: float, w_fast: float, pal: ThemePalette, ids: SvgIds, detail: str, sun: Sun = Sun(-35, .55)) -> str:
  """Full Jupiter-GRS-architecture Great Dark Spot with feathery cirrus ribbons."""
  sx, sy = _gds_drift(w_fast)
  cx, cy = GDS_CX + sx, GDS_CY + sy
  ring_d, collar_svg = _gds_collar(w_fast, pal, ids, detail)

  # 4 internal eddy rolls deforming 10 staggered-lifetime tapered ribbons (8 s fast clock)
  rolls = [
      (0.32 + 0.28 * cos(w_fast - 0.5), 30.0 + 1.5 * sin(w_fast), 0.44, 8.2, 3.4 * (0.8 + 0.25 * sin(w_fast))),
      (1.88 + 0.26 * cos(w_fast - 2.2), 39.0 + 1.4 * sin(w_fast + 1.8), 0.34, 7.6, -2.7 * (0.8 + 0.25 * sin(w_fast + 2))),
      (3.45 + 0.28 * cos(w_fast - 4.0), 26.0 + 1.3 * sin(w_fast + 3.4), 0.48, 7.8, 3.2 * (0.8 + 0.25 * sin(w_fast + 4))),
      (4.95 + 0.25 * cos(w_fast - 5.4), 35.0 + 1.4 * sin(w_fast + 5.0), 0.38, 7.2, -2.3 * (0.8 + 0.25 * sin(w_fast + 5))),
  ]

  def pt(t: float, r: float) -> tuple[float, float]:
    for center, radius, reach, depth, turn in rolls:
      a = ((t - center + pi) % tau - pi) / reach
      b = (r - radius) / depth
      if a * a + b * b < 7.5:
        tw = turn * exp(-1.5 * (a * a + b * b))
        cs, sn = cos(tw), sin(tw)
        t += reach * (a * (cs - 1) - b * sn)
        r = radius + depth * (a * sn + b * cs)
    r += min(1.0, (r / 26.0) ** 1.8) * (
        1.15 * sin(2 * t + 0.11 * r + w_fast)
        + 0.78 * sin(5 * t - 0.16 * r + 2 * w_fast)
    )
    return r * cos(t), r * sin(t)

  hero = detail in ("hero", "full")
  n_rib = 56 if hero else 24

  def ribbon(start: float, sweep: float, r0: float, r1: float, width: float, tint: str, alpha: float, seed: float) -> str:
    left, right = [], []
    for j in range(n_rib + 1):
      u = j / n_rib
      t = start + sweep * u
      r = r0 + (r1 - r0) * u + 0.8 * sin(7 * u + seed + w_fast) * sin(pi * u)
      h = width * sin(pi * u) ** 0.85 * (1.0 + 0.22 * sin(9 * u + seed - w_fast))
      left.append(pt(t, r - h))
      right.append(pt(t, r + h))
    return path(pts_d(left + right[::-1]), tint, alpha)

  n_body = 160 if hero else 56
  body_d = pts_d([pt(tau * j / n_body, 43.0) for j in range(n_body)])
  deep_indigo = mix(pal.ink, pal.slate_2, 0.35)
  gds_id = ids.i("gds_grad")
  gds_sh = ids.i("gds_shade")
  gds_rim = ids.i("gds_rim")
  gds_clip = ids.i("gds_clip")

  sa = radians(sun.angle)
  sh_cx, sh_cy = round(22.0 * cos(sa), 1), round(14.0 * sin(sa), 1)
  rx0, ry0 = round(-26.0 * cos(sa), 1), round(-22.0 * sin(sa), 1)
  rx1, ry1 = round(26.0 * cos(sa), 1), round(22.0 * sin(sa), 1)
  defs = (
      f'<radialGradient id="{gds_id}" cx=".46" cy=".42" r=".58">'
      f'<stop offset="0" stop-color="{pal.slate_2}"/>'
      f'<stop offset=".52" stop-color="{deep_indigo}"/>'
      f'<stop offset="1" stop-color="{pal.ink}"/>'
      "</radialGradient>"
      f'<radialGradient id="{gds_sh}" gradientUnits="userSpaceOnUse" cx="{sh_cx}" cy="{sh_cy}" r="56">'
      f'<stop offset=".35" stop-color="{pal.ink}" stop-opacity="0"/>'
      f'<stop offset="1" stop-color="{pal.ink}" stop-opacity=".62"/>'
      "</radialGradient>"
      f'<linearGradient id="{gds_rim}" gradientUnits="userSpaceOnUse" x1="{rx0}" y1="{ry0}" x2="{rx1}" y2="{ry1}">'
      f'<stop offset="0" stop-color="{pal.ice}" stop-opacity="0"/>'
      f'<stop offset=".58" stop-color="{pal.ice}" stop-opacity="0"/>'
      f'<stop offset="1" stop-color="{pal.frost}" stop-opacity=".92"/>'
      "</linearGradient>"
  )

  # 12 interlocking staggered-lifetime tapered cobalt/ice/periwinkle/frost spiral ribbons
  swirls = ""
  specs = (
      (0.3, 0.08, 4.0, 44, 22, 3.6, pal.slate_1, 0.86, 0.25),
      (2.4, 0.24, 3.6, 42, 16, 4.2, pal.blue, 0.78, 0.25),
      (4.5, 0.40, 3.2, 41, 22, 3.2, pal.slate_3, 0.86, 0.25),
      (1.4, 0.56, 4.4, 37, 10, 3.0, pal.ice, 0.80, 1 / 3),
      (3.7, 0.72, 3.8, 36, 12, 3.0, pal.periwinkle, 0.88, 1 / 3),
      (5.2, 0.88, 3.0, 34, 15, 2.4, pal.ice, 0.86, 1 / 3),
      (0.9, 0.16, 3.4, 29, 9, 2.2, pal.frost, 0.82, 1 / 3),
      (2.9, 0.48, 3.8, 31, 8, 2.5, pal.blue, 0.76, 1 / 3),
      (4.9, 0.64, 3.3, 27, 7, 2.1, pal.slate_2, 0.84, 1 / 3),
  )
  for launch, age0, sweep, r0, r1, width, tint, alpha, rate in specs:
    age = (w_fast / tau + age0) % 1.0
    strength = 1.0 - cos(pi * age) ** 6
    start = launch - tau * age * rate
    swirls += ribbon(start, sweep, r0, r1, width * strength, tint, alpha * strength, launch)
  # Core counter-rotating eye ribbons (calm inner cobalt/frost vortex depth)
  swirls += ribbon(-w_slow + 0.4, 7.6, 22.0, 2.2, 2.6, pal.slate_2, 0.92, 1.4)
  swirls += ribbon(-w_slow + 2.6, 6.4, 18.0, 2.6, 2.0, pal.periwinkle, 0.92, 0.5)
  swirls += ribbon(-w_slow + 4.2, 4.4, 11.5, 1.2, 1.6, pal.frost, 0.92, 2.1)

  # Subtle fishtail eddy wake streaming westward behind the Great Dark Spot
  wake_svg = ""
  if hero:
    wt, wb = [], []
    for j in range(36):
      u = j / 35.0
      wx = -36.0 - 92.0 * u
      wy = 3.2 * sin(u * 8.0 - w_fast) - 4.0 * (u ** 1.2)
      hh = 7.4 * (sin(pi * u) ** 1.15) * (0.85 + 0.15 * cos(u * 6.0 - w_fast))
      wt.append((wx, wy - hh))
      wb.append((wx, wy + hh))
    wake_d = pts_d(wt + wb[::-1])
    wake_svg = path(wake_d, ids.url("cut"), 0.50) + path(wake_d, pal.periwinkle, 0.30)
    wake_svg += path(
        "M-126 -6 Q-101 2 -82 -3 T-49 -3 C-78 -6 -79 9 -126 -6Z "
        "M-113 2 Q-87 12 -66 5 Q-86 15 -113 2Z", pal.frost, .76,
    )

  ef = "scale(1 .50)"
  vortex = (
      defs
      + wake_svg
      + collar_svg
      + f'<clipPath id="{gds_clip}"><path transform="{ef}" d="{body_d}"/></clipPath>'
      + f'<path transform="{ef}" d="{body_d}" fill="url(#{gds_id})"/>'
      + f'<g clip-path="url(#{gds_clip})">{group(ef, swirls)}<rect x="-48" y="-26" width="96" height="52" fill="url(#{gds_sh})"/></g>'
      + f'<g clip-path="url(#{gds_clip})"><path transform="{ef}" d="{body_d}" fill="none" stroke="url(#{gds_rim})" stroke-width="2.8"/></g>'
  )

  # 4 feathery companion methane-ice cirrus ribbons curving organically along the elliptical collar
  cirrus = ""
  if hero:
    for t0, span_t, r_mult, h_max, ph, col, op in (
        (-2.35, 1.35, 1.01, 3.6, 0.2, pal.frost, 0.92),
        (-1.62, 1.08, 0.96, 2.8, 1.6, pal.catchlight, 0.90),
        (-2.78, 0.92, 1.05, 2.4, 3.0, pal.ice, 0.80),
        (0.58, 1.12, 1.02, 2.4, 4.4, pal.frost, 0.72),
    ):
      top, bot, sht, shb = [], [], [], []
      for j in range(31):
        u = j / 30.0
        t = t0 + span_t * u
        wob = 1.0 + 0.032 * sin(u * 6.0 - w_fast + ph)
        rx_c, ry_c = 54.0 * r_mult * wob, 27.0 * r_mult * wob
        px, py = rx_c * cos(t), ry_c * sin(t)
        nx, ny = cos(t), sin(t)
        hh = h_max * (sin(pi * u) ** 1.18) * (0.78 + 0.22 * cos(u * 9.0 + w_fast + ph))
        top.append((px + nx * hh, py + ny * hh * 0.75))
        bot.append((px - nx * hh, py - ny * hh * 0.75))
        sht.append((px + nx * hh * 0.9 - 2.2 * cos(sa), py + ny * hh * 0.6 - 2.2 * sin(sa)))
        shb.append((px - nx * hh * 0.9 - 2.2 * cos(sa), py - ny * hh * 0.6 - 2.2 * sin(sa)))
      cirrus += path(pts_d(sht + shb[::-1]), pal.ink, 0.24)
      cirrus += path(pts_d(top + bot[::-1]), col, op)
  storm = group(f"translate({cx:.2f} {cy:.2f})", vortex + cirrus)
  return rotating_cloud(storm, w_slow, GDS_CX, GDS_CY)


def _scooter_and_ds2(w_slow: float, w_fast: float, pal: ThemePalette, detail: str) -> str:
  hero = detail in ("hero", "full")
  # The Scooter: sculpted bright methane teardrop + wispy shear wake rotating along parallel
  wt, wb = [], []
  steps = 20 if hero else 8
  for j in range(steps + 1):
    u = j / steps
    wx = -44.0 * (1.0 - u) + 12.0 * u
    wy = 1.8 * sin(u * 5.0 - w_fast)
    hh = 5.2 * (u ** 0.7) * (1.0 - u) ** 0.45 * (1.0 + 0.2 * sin(u * 7.0))
    wt.append((wx, wy - hh))
    wb.append((wx, wy + hh))
  scooter = (
      path(pts_d(wt + wb[::-1]), pal.frost, 0.56)
      + path("M-18,0 Q2,-7 20,0 Q2,7 -18,0Z", pal.catchlight, 0.94)
  )
  out = rotating_cloud(group(f"translate(0 {SCOOTER_CY:.2f})", scooter), w_slow, 0, SCOOTER_CY)

  # Dark Spot 2 ("Wizard's Eye"): rotating synchronously with the cloud deck
  dx, dy = DS2_CX + 2.0 * sin(w_fast), DS2_CY + 0.6 * cos(2 * w_fast)
  n = 48 if hero else 20
  ring = []
  for j in range(n):
    t = tau * j / n
    wob = 1.0 + 0.055 * sin(3 * t + w_fast) + 0.03 * cos(5 * t - 2 * w_fast)
    ring.append((dx + 31.0 * wob * cos(t), dy + 13.5 * wob * sin(t)))
  ds2 = path(pts_d(ring), pal.slate_1, 0.48) + oval(f"{dx:.2f}", f"{dy:.2f}", 25.5, 11.2, pal.ink, 0.88)
  la, lb = [], []
  for j in range(25):
    u = j / 24.0
    t = -w_slow + u * 4.4
    r = 19.0 * (1.0 - 0.62 * u)
    hh = 1.8 * sin(pi * u) ** 0.85
    la.append((dx + (r - hh) * cos(t), dy + 0.44 * (r - hh) * sin(t)))
    lb.append((dx + (r + hh) * cos(t), dy + 0.44 * (r + hh) * sin(t)))
  ds2 += path(pts_d(la + lb[::-1]), pal.blue, 0.72)
  ds2 += path(
      f"M{dx - 9.5:.2f},{dy:.2f} Q{dx:.2f},{dy - 5.0:.2f} {dx + 9.5:.2f},{dy:.2f} "
      f"Q{dx:.2f},{dy + 5.0:.2f} {dx - 9.5:.2f},{dy:.2f}Z",
      pal.frost,
      0.88,
  )
  out += rotating_cloud(ds2, w_slow, DS2_CX, DS2_CY)
  return out


# The historical Voyager arc configuration. The outer enhancement of the
# diffuse Lassell ring is Arago. The wide interval to Adams stays clear.
# https://pds-rings.seti.org/neptune/neptune_rings_table.html
_ADAMS = Band(335.5, 340.5, 0, "slate_2", .29)
_NEPTUNE_DUST = (
    Band(244, 253, 0, "slate_3", .09),    # Galle
    Band(294, 298, 0, "slate_2", .31),    # Le Verrier
    Band(295, 297, 0, "ice", .31),
    Band(298, 315, 0, "periwinkle", .12),  # Lassell
    Band(311, 315, 0, "slate_3", .17),    # Arago
    Band(313, 315, 0, "ice", .18),
    _ADAMS,
    Band(336.5, 339, 0, "frost", .36),
)


def _adams_arcs(phase: float, pal: ThemePalette) -> tuple[str, str]:
  """One clumped sector with trailing Fraternité and a double Égalité."""
  arcs = [[], []]
  for offset, length, weight in (
      (0., 9.5, 1.), (10.7, 3.1, .82), (14.2, 2.7, .74),
      (26.2, 4., .58), (33.5, 2.8, .43),
  ):
    center = (phase + radians(offset)) % tau
    span = radians(length)
    # Solve each crossing at a multiple of pi. The same taper continues
    # across the ansa even when the arc straddles zero longitude.
    a = center - span/2
    half = floor(a/pi)
    for side in (half, half+1):
      lo = max(0., (side*pi-a)/span)
      hi = min(1., ((side+1)*pi-a)/span)
      if hi <= lo:
        continue
      outer, inner = [], []
      for j in range(13):
        u = lo + (hi-lo)*j/12
        t = a + span*u
        width = (2.1 + .35*cos(5*pi*u))*max(0., sin(pi*u))**.6
        x, y = cos(t), .22*sin(t)
        outer.append(((338+width)*x, (338+width)*y))
        inner.append(((338-width)*x, (338-width)*y))
      arcs[side%2 == 0].append(path(pts_d(outer + inner[::-1]), pal.ice, .79*weight))
  return "".join(arcs[0]), "".join(arcs[1])


def _triton_plume(f: float, w: float, pal: ThemePalette, ids: SvgIds) -> str:
  """Voyager-2 nitrogen geyser: slender dark-vented stem shearing downwind into a soft icy banner."""
  b2 = 2 * w
  sway = 0.0 if abs(sin(2 * w)) < 1e-9 else 0.45 * sin(2 * w)
  pstem = ids.i("tplume_stem")
  phaze = ids.i("tplume_haze")
  pjet = ids.i("tplume_jet")
  pg = (
      f'<linearGradient id="{pstem}" gradientUnits="userSpaceOnUse" x1="0" y1="1.2" x2="1.2" y2="-6.2">'
      f'<stop offset="0" stop-color="{pal.ink}" stop-opacity=".82"/>'
      f'<stop offset=".55" stop-color="{pal.slate_2}" stop-opacity=".48"/>'
      f'<stop offset="1" stop-color="{pal.ice}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{phaze}" gradientUnits="userSpaceOnUse" x1="-1.0" y1="-5.2" x2="12.5" y2="-7.8">'
      f'<stop offset="0" stop-color="{pal.frost}" stop-opacity=".56"/>'
      f'<stop offset=".45" stop-color="{pal.ice}" stop-opacity=".34"/>'
      f'<stop offset="1" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{pjet}" gradientUnits="userSpaceOnUse" x1="0" y1="0.8" x2="9.4" y2="-7.6">'
      f'<stop offset="0" stop-color="{pal.catchlight}" stop-opacity=".86"/>'
      f'<stop offset=".48" stop-color="{pal.frost}" stop-opacity=".58"/>'
      f'<stop offset="1" stop-color="{pal.ice}" stop-opacity="0"/>'
      "</linearGradient>"
  )
  sx, sy = 0.94 + 0.08 * sin(b2 - 0.5), 0.88 + 0.14 * sin(b2)
  banner = (
      # Broad translucent downwind nitrogen-ice banner
      path(
          "M-1.2 -4.8 C0.2 -7.6 4.8 -9.0 12.2 -7.6 C8.8 -5.4 3.4 -4.6 -0.6 -4.0 Z",
          f"url(#{phaze})",
      )
      # Slender dark-vented rising column curving cleanly downwind
      + path(
          f"M-0.95 1.2 C-0.8 -2.2 -0.5 {(-5.2 + sway * 0.4):.2f} {1.2 + sway:.2f} -6.6 "
          f"C{0.6 + sway:.2f} -4.6 0.45 -1.8 0.95 1.2 Z",
          f"url(#{pstem})",
      )
      # Luminous backlit ice core streaming off the top of the column
      + path(
          f"M-0.55 0.6 C-0.45 -2.8 -0.1 -5.8 {1.4 + sway:.2f} -6.9 "
          f"Q{5.0 + sway:.2f} -8.0 {9.8 + sway:.2f} -7.1 "
          f"Q{4.6 + sway:.2f} -6.0 {0.8 + sway * 0.5:.2f} -5.1 "
          f"C0.35 -3.6 0.35 -1.2 0.55 0.6 Z",
          f"url(#{pjet})",
      )
  )
  waves = ""
  for k in range(3):
    tp = (2 * f / FAST_FRAMES + k / 3.0) % 1.0
    wx = 0.4 + 9.2 * tp + sway * tp
    wy = -6.0 - 1.5 * sin(pi * tp) - 0.5 * tp
    rw = 1.1 + 2.8 * tp
    rh = 0.42 + 0.52 * (1.0 - 0.3 * tp)
    wop = 0.56 * sin(pi * tp) ** 0.9
    waves += path(
        f"M{wx - rw:.2f} {wy + rh * 0.35:.2f} Q{wx:.2f} {wy - rh * 1.15:.2f} {wx + rw:.2f} {wy + rh * 0.35:.2f} "
        f"Q{wx:.2f} {wy - rh * 0.20:.2f} {wx - rw:.2f} {wy + rh * 0.35:.2f} Z",
        pal.frost,
        wop,
    )
  pg += group(f"scale({sx:.3f} {sy:.3f})", banner) + waves
  for k in range(7):
    tp = (2 * f / FAST_FRAMES + k / 7.0) % 1.0
    px = 0.8 + 10.6 * tp + sway * tp
    py = -6.4 - 1.4 * sin(pi * tp + k * 0.6) + 0.9 * tp * tp
    pr = 0.56 * (1.0 - 0.45 * tp)
    pop = 0.72 * (sin(pi * tp) ** 0.8)
    scol = (pal.catchlight, pal.frost, pal.ice)[k % 3]
    pg += f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{pr:.3f}" fill="{scol}" fill-opacity="{pop:.3f}"/>'
  return group("rotate(-46) translate(0 -22.2) scale(1.42)", pg)


def _neptune_moon_map(name: str, rot: float, pal: ThemePalette) -> str:
  m = SurfaceMap(rot, 0.74, radius=24, ink=pal.ink, ejecta_core=pal.ejecta_core)
  if name == "triton":
    # Dark-ink grounded cantaloupe terrain + asymmetric tilted nitrogen polar cap (no grey beard!)
    m.patch([(-22, -11), (-11, -21), (9, -21), (21, -10), (19, 6), (4, 8), (-14, 2), (-22, -2)], pal.blush, 0.44)
    m.patch([(-18, -14), (-6, -18), (8, -16), (16, -7), (6, -4), (-12, -8)], pal.chalk_mauve, 0.36)
    # A network of low ridges surrounds the dimples of the cantaloupe terrain.
    for x, y, r in ((-15, -11, 3.2), (-7, -14, 3.4), (1, -12, 3.0), (8, -16, 2.8),
                    (13, -10, 3.4), (17, -4, 2.5), (-17, -3, 2.8), (-1, -19, 2.3)):
      m.dab(x, y, r, pal.chalk_dark, .78, rough=.14)
      m.dab(x + .3, y + .55, r * .71, pal.blush, .68, rough=.12)
    for ridge in (
        [(-22, -6), (-13, -7), (-11, -12), (-4, -10), (2, -8), (8, -12), (13, -13), (16, -16)],
        [(-13, -7), (-14, -1), (-19, 3), (-23, 1)],
        [(-11, -12), (-11, -17), (-6, -19), (-2, -16), (4, -16), (8, -12)],
        [(8, -12), (11, -6), (16, -7), (22, -10)],
    ):
      m.trace(ridge, 2.05, pal.slate_2, .88)
      m.trace(ridge, .94, pal.chalk, .94, -.68)
    m.patch([(9, 6), (14, 3), (20, -1), (23, 3), (18, 11), (12, 13)], pal.slate_2, .6)
    m.line([(9, 8), (14, 4), (18, 3), (22, -1)], 1.65, pal.ice, .87)
    m.trace([(11, 10), (15, 7), (20, 6), (21, 3)], 1.18, pal.frost)
    # Asymmetric tilted south-polar nitrogen-ice cap hugging lower-left limb with dark geyser streaks
    m.patch([(-22, 6), (-14, 8), (-5, 11), (5, 14), (11, 18), (-2, 22), (-15, 20), (-22, 13)], pal.frost, 0.78)
    m.line([(-22, 6), (-15, 7), (-11, 10), (-5, 10), (3, 13), (10, 17)], 2.6, pal.ice, .88)
    m.line([(-22, 6), (-15, 7), (-11, 10), (-5, 10), (3, 13), (10, 17)], 1.2, pal.catchlight, .92, .72)
    for x, y, length in ((-18, 9, 8), (-12, 14, 11), (-5, 13, 8), (1, 17, 6)):
      m.dab(x, y, .87, pal.ink, .86)
      m.trace([(x, y), (x+.27*length, y+1.6), (x+.65*length, y+2), (x+length, y+3)], 1.2, pal.ink, .91)
  elif name == "proteus":
    # Boxy dark-ink irregular world dominated by deeply sculpted Pharos crater
    m.patch([(-20, -12), (-4, -20), (16, -14), (20, 8), (-10, 14)], pal.slate_2, 0.62)
    m.dab(-10, -10, 8.4, pal.ink, .79, rough=.08)
    m.dab(-10, -10, 7.0, pal.chalk_mauve, .86, rough=.08)
    m.dab(-10, -10.8, 5.6, pal.ink, .95, rough=.07)
    m.dab(-10, -11.7, 3.6, pal.slate_2, .87, rough=.11)
    m.trace([(-17, -7), (-14, -5), (-8, -3), (-4, -6), (-2, -10)], 1.36, pal.blush_bright)
    m.trace([(-18, -10), (-14, -16), (-8, -18), (-3, -15)], 1.55, pal.slate_3)
    # Stepped facets break up the opposite rim and dark southern plain.
    m.paint([(-20, 7), (-10, 10), (0, 7), (9, 12), (16, 10), (9, 18), (-6, 17)], pal.slate_3, .7)
    for lip in ([(-19, 6), (-13, 11), (-7, 9), (1, 12), (10, 10), (18, 5)],
                [(3, -17), (7, -9), (14, -8), (17, -3), (20, -2)]):
      m.trace(lip, 3.5, pal.ink, .85)
      m.trace(lip, 1.25, pal.periwinkle, .96, -1.16)
    for x, y, r in ((2, -13, 2.6), (11, -14, 1.9), (16, 2, 2.3), (12, 10, 3.2),
                    (-3, 14, 3.8), (-11, 14, 1.85), (5, 17, 1.6)):
      m.pit(x, y, r, pal.periwinkle)
  elif name == "nereid":
    m.patch([(-18, -12), (0, -20), (18, -10), (12, 10), (-12, 10)], pal.periwinkle, 0.42)
    m.patch([(-21, 3), (-12, 9), (-6, 8), (10, 13), (19, 9), (10, 16), (-6, 18)], pal.ice, .43)
    for crest in ([(-20, 6), (-10, 11), (-4, 9), (9, 14), (17, 10)],
                  [(-18, -6), (-9, -12), (0, -11), (5, -14)]):
      m.line(crest, 3.3, pal.ink, .8)
      m.line(crest, 1.4, pal.frost, .95, -.87)
    m.pit(10, -10, 4.9, pal.periwinkle)
    m.pit(-6, 14, 2.6, pal.frost)
    m.pit(-13, -8, 1.65, pal.ice)
    m.trace([(5, -14), (10, -17), (15, -13), (16, -9)], 1.45, pal.ice)
  elif name == "larissa":
    m.patch([(-18, -12), (4, -18), (18, -8), (12, 10), (-12, 10)], pal.chalk, 0.38)
    for x, y, r in ((-11, 10, 4.5), (-8, -12, 3.3), (9, -11, 4.1),
                    (6, 14, 2.7), (13, 8, 1.8), (-1, -16, 1.6)):
      m.pit(x, y, r, pal.chalk)
    m.trace([(-20, 6), (-14, 15), (-7, 17), (0, 12), (8, 10)], 2.2, pal.chalk_mauve)
    m.trace([(-3, -9), (3, -11), (8, -17), (16, -12)], 1.7, pal.ink, .83)
  else:  # galatea
    m.patch([(-16, -14), (8, -18), (18, -6), (10, 10), (-10, 8)], pal.ice, 0.40)
    m.paint([(-21, -5), (-9, -17), (1, -20), (-4, -11), (-12, -5), (-17, 9)], pal.slate_2, .87)
    for ridge in ([(-18, 6), (-13, 12), (-4, 13), (4, 9), (15, 8)],
                  [(-15, -6), (-6, -12), (-3, -17), (10, -15)]):
      m.trace(ridge, 3.2, pal.ink, .88)
      m.trace(ridge, 1.6, pal.ice, 1., -.93)
    m.pit(11, 10, 3.8, pal.ice)
    m.pit(-9, -11, 2.45, pal.frost)
  return "".join(m.ink)


def _render_moon(idx: int, spec, w_fast: float, f_fast: float, pal: ThemePalette, ids: SvgIds, sc: float = 1.0, illumination: str = "", coverage: float = 0.0) -> str:
  if sc <= 0:
    return ""
  x, y, r, a, ovec, kind, name = spec
  u, v, h, j = ovec
  x += u * (1 - cos(w_fast)) + v * sin(w_fast)
  y += h * (1 - cos(w_fast)) + j * sin(w_fast)
  phase = w_fast + idx * 1.8
  is_minor = kind == "minor"

  if is_minor:
    cd, tint_attr, bc, rx, ry, tilt, gx, gy = MINOR_SPECS[name]
    tint = getattr(pal, tint_attr)
    a += 4.6 * sin(phase) + 1.5 * sin(2 * w_fast - idx)
    rot = 10.0 * sin(phase - 0.6)
  else:
    cd = _major_contour(name)
    rot = 6.0 * sin(w_fast + idx)
    cfg = {
        "triton": (pal.ice, 0.48, 76, 5.8, 6.2, -2.0),
        "proteus": (pal.slate_3, 0.44, 118, 5.6, 6.0, 2.0),
    }
    tint, iris_op, bc, rx, ry, tilt = cfg[name]
    gx = (1.30 if x < 960 else -1.30) + 0.52 * sin(w_fast + idx * 1.6)
    gy = 0.72 + 0.28 * cos(2 * w_fast + idx)

  strength = {"triton": .65, "proteus": .49, "nereid": .45}
  s = moon_ground(cd, ids.i(f"ground{idx}"), pal, tint, strength.get(name, .40))
  terrain = _neptune_moon_map(name, rot, pal)
  if name == "triton":
    b2 = 2 * w_fast
    vg = 0.85 + 0.25 * sin(b2 + 0.3)
    terrain += group(
        "rotate(-46) translate(0 -22.5)",
        oval(0, 0.45, f"{2.4 * vg:.2f}", f"{0.95 * vg:.2f}", pal.ice, 0.90)
        + oval(0, 0.35, f"{1.2 * vg:.2f}", f"{0.5 * vg:.2f}", pal.catchlight, 0.96),
    )
  plume = _triton_plume(f_fast, w_fast, pal, ids) if name == "triton" else ""
  dim_op = 1.0 - 0.55 * max(0.0, min(1.0, coverage))
  if plume and dim_op < 0.999:
    plume = f'<g opacity="{dim_op:.3f}">{plume}</g>'
  mid = ids.i(f"m{idx}")
  s += moon_terrain(cd, terrain, idx, a, pal, ids, illuminated=bool(illumination))
  if plume:
    s = plume + s

  if is_minor:
    asym_r, asym_y = 0.25 * cos(idx), 0.32 * sin(idx)
    glance = ((1 + cos(w_fast + 2.37 * idx)) / 2) ** 10
    gx += 0.42 * sin(phase) + (1.8 if gx < 0 else -1.8) * glance
    gy += 0.30 * cos(2 * w_fast + idx) - 1.1 * glance
    iris_op, cr = 0.36, 1.02
  else:
    asym_r, asym_y, cr = 0.18 * cos(idx), 0.22 * sin(idx), 0.92

  s += render_eye_pair(
      pal, ids, f"e{idx}",
      frame=f_fast, blink_frame=bc, angle_deg=a, tilt_deg=tilt,
      rx_base=rx, ry_base=ry, asym_r=asym_r, asym_y=asym_y,
      iris_color=tint, iris_opacity=iris_op,
      gaze_x=gx, gaze_y=gy, is_minor=is_minor, catchlight_r=cr,
  )
  if illumination:
    s += f'<g clip-path="url(#{mid})">{group(f"rotate({-a})", illumination)}</g>'
  sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
  return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)


class NeptuneWallpaper(PlanetWallpaper):
  index = 8
  slug = "neptune"
  stem = "8-neptune"
  title = "Neptune"
  status = "production"
  subtitle = "Supersonic cobalt jets, GRS-grade Great Dark Spot, Scooter & Triton plume"
  loop_frames = SYSTEM_FRAMES
  moon_frames = SYSTEM_FRAMES
  surface_frames = 3 * FAST_FRAMES
  axial_tilt_deg = -16.0
  companion_count = len(MOONS)
  companion_order = INTRO_ORDER
  stars = STARS

  orrery_radius = 15.0
  orrery_orbit_rx = 282.0
  orrery_orbit_ry = 118.0
  orrery_orbits_per_loop = 1
  orrery_phase_deg = 96.0

  def draw_frame(self, f_fast: float, f_slow: float, palette: ThemePalette, anim: dict | None = None) -> bytes:
    return orbit_frame(self, MOONS, f_fast, f_slow, palette, anim)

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
      orbit_phase: float = 0.,
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    d_key = "hero" if hero else "orrery"
    w_slow = tau * f_slow / self.surface_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    c_url = ids.url("cut")
    back_arcs, front_arcs = dust_rings(
        _NEPTUNE_DUST, .22, sun, palette, ids, screen_scale, main=_ADAMS,
        accents=_adams_arcs(8*orbit_phase + .58, palette),
    )

    fx, fy = subsolar_focus(sun, 76.0)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{ids.i("nhaze")}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="256">'
        f'<stop offset="0" stop-color="{palette.blue}" stop-opacity=".95"/>'
        f'<stop offset=".62" stop-color="{palette.slate_2}" stop-opacity=".76"/>'
        f'<stop offset="1" stop-color="{palette.ink}" stop-opacity=".38"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("nhaze"))
    )
    inner += "".join(_neptune_current(i, w_slow, w_fast, c_url, palette, d_key, sun=sun) for i in range(len(ORRERY_BELTS)))
    inner += _great_dark_spot(w_slow, w_fast, palette, ids, d_key, sun=sun)
    inner += _scooter_and_ds2(w_slow, w_fast, palette, d_key)
    inner += illumination + "</g>"
    return p + back_arcs + inner + limb_outline(palette, screen_scale) + front_arcs

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
      moon_lights: list[str] | None = None,
      moon_coverages: list[float] | None = None,
  ) -> str:
    ids = SvgIds(id_prefix)
    w_fast = tau * f_fast / FAST_FRAMES
    return "".join(
        _render_moon(
            i, m, w_fast, f_fast, palette, ids, 1.0 if anim is None else anim["sprites"][i],
            moon_lights[i] if moon_lights else "",
            moon_coverages[i] if moon_coverages else 0.0,
        )
        for i, m in enumerate(MOONS)
    )

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
