"""Earth — world-class ocean world with 3D rotating continents, aurora & hero Luna.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Continuous 360-degree 16 s eastward rotation via 3D unit-sphere
  ``SphereSurface`` with exact horizon clipping (zero chords or bowties).
- Detailed stylized continents (Americas, Greenland, Europe, Africa, Asia,
  India, SE Asia, Australia, Madagascar, Japan, UK, Indonesia, New Zealand) with
  turquoise coastal shelves, warm golden deserts (Sahara, Arabia, Gobi, Outback),
  snow-dusted mountain dry-brush ridges (Rockies, Andes, Himalayas), and a true
  3D rotating Arctic polar ice cap.
- Subtle evening-limb golden city lights (dark mode only) on major hubs.
- Organic broken comma-cloud arcs & wispy cumulus bands + 2 sculpted multi-arm
  spiral cyclones (8 s fast clock).
- Dual-curtain shimmering Aurora Borealis with vertical light-pillar rays (8 s).
- Dark-ink grounded hero Moon (Luna) with detailed basalt maria, Apennine
  wrinkle ridges, feathered Tycho & Copernicus ejecta rays, and Totoro eyes.
"""

from __future__ import annotations

from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path
from statistics import median
import subprocess as sp

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad, strokes
from ..surface import SphereSurface, SurfaceMap, limb_shading_svg, render_eye_pair
from ..theme import ThemePalette, mix

STARS = (
    (712, 412, 5.0),
    (790, 344, 3.2),
    (902, 286, 2.8),
    (1038, 292, 3.4),
    (1224, 492, 4.9),
    (1176, 616, 3.2),
)

MOON_POS = (1148, 404, 35, -9, (-1.8, 1.5, 4.6, 2.2))

LUNA_D = "M" + " ".join(
    f"{(24 + 0.45 * sin(3 * (k * pi / 90) + 2) + 0.25 * cos(5 * (k * pi / 90) - 1)) * cos(k * pi / 90):.3f},"
    f"{(24 + 0.45 * sin(3 * (k * pi / 90) + 2) + 0.25 * cos(5 * (k * pi / 90) - 1)) * sin(k * pi / 90) * 0.96:.3f}"
    for k in range(180)
) + "Z"

# Detailed stylized landmasses in (lon_deg, lat_deg)
NORTH_AMERICA = [
    (-162, 60), (-148, 69), (-126, 70), (-106, 69), (-90, 62), (-78, 61),
    (-64, 58), (-58, 49), (-70, 42), (-76, 34), (-81, 26), (-84, 30),
    (-94, 29), (-98, 22), (-90, 21), (-86, 15), (-80, 9), (-84, 10),
    (-94, 15), (-106, 20), (-112, 28), (-118, 34), (-124, 44), (-132, 54), (-150, 58),
]
SOUTH_AMERICA = [
    (-79, 9), (-72, 11), (-62, 9), (-50, 2), (-38, -6), (-35, -12),
    (-40, -22), (-48, -28), (-56, -36), (-64, -46), (-68, -54), (-73, -46),
    (-72, -30), (-76, -16), (-81, -4),
]
GREENLAND = [
    (-54, 62), (-52, 72), (-40, 80), (-22, 81), (-18, 72), (-26, 64), (-40, 60),
]
AFRICA = [
    (-16, 14), (-14, 24), (-10, 32), (2, 36), (12, 34), (24, 32), (33, 30),
    (38, 20), (43, 12), (51, 11), (46, 0), (40, -12), (34, -24), (26, -34),
    (18, -34), (14, -22), (10, -8), (8, 4), (0, 6), (-12, 8),
]
EURASIA = [
    (-9, 38), (-4, 44), (2, 50), (10, 56), (16, 66), (30, 70), (52, 69),
    (76, 72), (106, 74), (138, 70), (162, 66), (156, 56), (142, 52), (130, 42),
    (122, 32), (114, 22), (106, 12), (100, 14), (94, 22), (82, 20), (76, 8),
    (70, 22), (60, 26), (52, 24), (44, 14), (36, 28), (34, 36), (26, 40),
    (16, 42), (6, 43),
]
AUSTRALIA = [
    (114, -22), (124, -14), (136, -12), (146, -18), (153, -27), (148, -36),
    (138, -36), (126, -33), (115, -34),
]

# True 3D Arctic polar ice cap knots
ARCTIC_CAP = [(lo, 76.5 + 3.2 * sin(radians(lo * 3.0)) + 1.8 * cos(radians(lo * 5.0))) for lo in range(-180, 180, 20)]

# Major evening-limb city-light constellations (lon_deg, lat_deg, weight)
CITY_LIGHTS = (
    (-74, 40, 1.3), (-78, 38, 1.0), (-82, 35, 0.9), (-87, 41, 1.1), (-95, 30, 1.0), (-118, 34, 1.2), (-122, 38, 1.0),
    (-46, -23, 1.1), (-58, -34, 1.0), (-70, -33, 0.9), (-77, -12, 0.8),
    (0, 51, 1.3), (2, 48, 1.1), (8, 50, 1.1), (12, 42, 1.0), (14, 52, 1.0), (24, 55, 0.9),
    (30, 31, 1.2), (32, 26, 0.9), (33, 21, 0.8), (37, 56, 1.1),
    (46, 24, 0.9), (55, 25, 1.0), (72, 19, 1.2), (77, 28, 1.3), (88, 22, 1.1), (104, 1, 1.0),
    (114, 22, 1.2), (121, 31, 1.3), (116, 40, 1.2), (127, 37, 1.1), (139, 36, 1.3),
    (151, -34, 1.0), (18, -34, 0.9), (28, -26, 0.9),
)


def _q(v: float) -> float:
  return 0.0 if abs(v) < 1e-7 else round(v, 8)


def _luna_map(rot: float, pal: ThemePalette) -> str:
  m = SurfaceMap(rot, 0.68, radius=24, ink=pal.ink, ejecta_core=pal.ejecta_core)
  # Dark-ink grounded sculpted highland provinces (no uniform flat frost wash!)
  m.patch([(-22, -14), (-10, -22), (8, -22), (19, -13), (10, -9), (-11, -10)], pal.frost, 0.66)
  m.patch([(-18, 9), (-6, 6), (8, 9), (19, 6), (13, 19), (-10, 21), (-20, 14)], pal.chalk, 0.56)
  m.patch([(-12, 12), (-2, 9), (10, 13), (6, 20), (-8, 19)], pal.blush_bright, 0.48)
  # Deep basaltic nearside maria with sharp ink relief
  m.patch([(-18, -10), (-9, -15), (-2, -10), (-4, -3), (-14, -1)], pal.slate_2, 0.88)   # Mare Imbrium
  m.patch([(-20, -2), (-12, -3), (-9, 6), (-18, 9), (-22, 2)], pal.ink, 0.78)         # Oceanus Procellarum
  m.patch([(1, -12), (8, -14), (11, -8), (6, -3), (0, -5)], pal.slate_2, 0.86)        # Mare Serenitatis
  m.patch([(4, -3), (12, -4), (14, 4), (7, 6), (2, 1)], pal.ink, 0.76)                # Mare Tranquillitatis
  m.patch([(16, -6), (20, -7), (21, -1), (17, 1)], pal.slate_2, 0.88)                 # Mare Crisium
  m.patch([(10, 6), (14, 5), (16, 10), (11, 11)], pal.slate_3, 0.76)                  # Mare Nectaris
  # Bright Montes Apenninus scarp & sinuous maria wrinkle ridges
  m.line([(-11, -3), (-5, -7), (0, -9.5)], 1.45, pal.blush_bright, 0.94)
  m.line([(-16, 1), (-12, 4), (-11, 7)], 0.95, pal.chalk, 0.76)
  m.line([(3, -8), (7, -10), (9, -6)], 0.85, pal.chalk, 0.70)
  # Multi-scale weathered crater scatter
  for x, y, r in (
      (-14, 10, 2.3), (-9, 14, 1.6), (12, -15, 2.0), (15, 9, 2.3), (-2, -17, 1.7),
      (8, 12, 1.9), (-16, -15, 1.8), (18, 4, 1.4), (1, 8, 1.7), (-6, 17, 1.3),
      (14, -1, 1.1), (-19, -7, 1.2), (6, -18, 1.4), (-12, 17, 1.1),
  ):
    m.pit(x, y, r, pal.chalk)
  # Rich feathered Copernicus & Tycho ejecta ray systems
  m.ejecta(-11, -1, 1.6, pal.blush_bright, [(-6, -3), (1, -7), (7, -2), (5, 5), (-5, 6), (-8, 2)])
  m.ejecta(2, 15, 2.2, pal.blush_bright, [(-13, -5), (-9, -14), (1, -16), (10, -9), (13, 2), (3, 7), (-7, 6), (-4, -10)])
  return "".join(m.ink)


def _earth_surface(w_slow: float, pal: ThemePalette, detail: str) -> str:
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=18.0)

  # Subtle shallow turquoise coastal shelves beneath major continents
  if detail == "full":
    for poly in (NORTH_AMERICA, SOUTH_AMERICA, AFRICA, EURASIA, AUSTRALIA):
      m.line(poly + [poly[0]], 8.5, pal.ice, 0.28, steps=4)

  # Primary stylized continents
  m.patch(NORTH_AMERICA, pal.mint, 0.92, steps=3)
  m.patch(SOUTH_AMERICA, pal.green, 0.92, steps=3)
  m.patch(GREENLAND, pal.frost, 0.94, steps=4)
  m.patch(EURASIA, pal.green, 0.90, steps=3)
  m.patch(AFRICA, pal.mint, 0.92, steps=3)
  m.patch(AUSTRALIA, pal.peach, 0.90, steps=4)

  # Subtle dark emerald tropical rainforest canopies (Amazon & Congo)
  rainforest = mix(pal.green, pal.ink, 0.28)
  m.patch([(-72, 2), (-54, 0), (-50, -10), (-68, -12)], rainforest, 0.44)
  m.patch([(12, 4), (28, 4), (26, -8), (14, -6)], rainforest, 0.42)

  # Warm golden arid desert interiors (Sahara, Arabia, Gobi, Sonora, Outback)
  m.patch([(-12, 27), (12, 29), (30, 23), (22, 15), (-8, 16)], pal.gold, 0.58)
  m.patch([(36, 25), (48, 23), (45, 14), (37, 17)], pal.gold, 0.52)
  m.patch([(86, 44), (108, 46), (114, 38), (92, 36)], pal.gold, 0.44)
  m.patch([(-116, 36), (-104, 34), (-105, 25), (-113, 26)], pal.gold, 0.48)
  m.patch([(122, -22), (138, -22), (140, -30), (124, -30)], pal.lava_apron, 0.38)

  # Recognizable islands (Madagascar, Japan, UK, Indonesia, New Zealand)
  m.patch([(44, -14), (49, -18), (47, -25), (43, -21)], pal.green, 0.88)
  m.patch([(131, 32), (139, 38), (144, 44), (139, 44), (131, 36)], pal.mint, 0.90)
  m.patch([(-8, 52), (-2, 58), (2, 55), (-2, 50)], pal.green, 0.88)
  m.patch([(98, 2), (106, -4), (116, -6), (122, -4), (112, 0)], pal.mint, 0.84)
  m.patch([(168, -42), (174, -36), (176, -44), (170, -46)], pal.green, 0.84)

  # True 3D rotating Arctic polar ice cap
  m.patch(ARCTIC_CAP, pal.frost, 0.94, steps=3)
  m.patch([(lo, 82.0 + 2.0 * cos(radians(lo * 4.0))) for lo in range(-180, 180, 30)], pal.blush_bright, 0.72, steps=3)

  if detail == "full":
    # Mountain ridge dry-brush strokes (Rockies, Andes, Himalayas)
    m.line([(-124, 58), (-114, 48), (-108, 36), (-102, 24)], 3.8, pal.frost, 0.56)
    m.line([(-76, -4), (-72, -18), (-70, -34), (-69, -46)], 3.6, pal.frost, 0.62)
    m.line([(72, 34), (84, 29), (98, 28), (106, 32)], 4.8, pal.frost, 0.74)
    # Subtle coastal highlight crests
    m.line([(-126, 68), (-88, 64), (-66, 50)], 3.0, pal.ice, 0.48)
    m.line([(26, 64), (68, 68), (122, 66)], 3.0, pal.frost, 0.46)

    # Subtle evening-limb golden city-light constellations (dark mode only!)
    if pal.mode == "dark":
      for lo, la, wt in CITY_LIGHTS:
        x, y, z = m.project(lo, la)
        if z < 0.08:
          continue
        illum = (x * 0.682 + y * -0.731) / RADIUS
        night = max(0.0, min(1.0, (-illum - 0.14) / 0.42))
        if night > 0.08:
          m.dab(lo, la, 1.45 * wt, pal.gold, 0.85 * night, rough=0.10)
          if wt >= 1.1:
            m.dab(lo, la, 0.70 * wt, pal.sun_core, 0.92 * night, rough=0.08)
  return "".join(m.ink)


def _cloud_comma_arc(lon0_deg: float, lat_deg: float, span_deg: float, half_w: float, curve_deg: float, w_slow: float, pal: ThemePalette, detail: str) -> str:
  """Lush, wispy layered flat-cutout frontal cloud bank sweeping across the 3D globe."""
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=18.0)
  n = 12 if detail == "full" else 7
  knots = []
  sh_knots = []
  wisp_a = []
  wisp_b = []
  for j in range(n):
    u = j / (n - 1)
    lo = lon0_deg + span_deg * u
    la = lat_deg + curve_deg * sin(pi * u) + 3.0 * sin(u * 6.0 + lon0_deg * 0.05)
    knots.append((lo, la))
    sh_knots.append((lo - 1.6, la - 2.6))
    if 0.10 <= u <= 0.86:
      wisp_a.append((lo - 4.0, la + 3.8 + 1.4 * cos(u * 5.0)))
    if 0.22 <= u <= 0.96:
      wisp_b.append((lo + 5.5, la - 3.2 + 1.6 * sin(u * 5.5)))
  if detail == "full":
    m.line(sh_knots, half_w * 1.45, pal.ink, 0.20, steps=4)
  # Soft layered cloud bank base + sunlit crest + feathered trailing wisps
  m.line(knots, half_w * 1.38, pal.frost, 0.56, steps=4)
  if detail == "full" and len(wisp_a) >= 2:
    m.line(wisp_a, half_w * 0.92, pal.cut_highlight, 0.62, steps=4)
  if detail == "full" and len(wisp_b) >= 2:
    m.line(wisp_b, half_w * 0.72, pal.frost, 0.48, steps=4)
  m.line(knots, half_w * 0.78, pal.catchlight, 0.72, steps=4)
  return "".join(m.ink)


def _spiral_cyclone(lon0_deg: float, lat_deg: float, deg_r: float, w_slow: float, w_fast: float, pal: ThemePalette, phase: float) -> str:
  """Connected comma-cyclone system: sweeping frontal tails feeding a 5-arm eyewall."""
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=18.0)
  _, _, cz = m.project(lon0_deg, lat_deg)
  if cz < 0.06:
    return ""
  fade = min(1.0, (cz - 0.04) / 0.22)
  clat = max(0.3, cos(radians(lat_deg)))
  # Soft cloud shield base & subtle ocean drop shadow
  m.dab(lon0_deg - 1.5, lat_deg - 1.8, deg_r * 1.05, pal.ink, 0.22 * fade, rough=0.12)
  m.dab(lon0_deg, lat_deg, deg_r * 0.96, pal.frost, 0.46 * fade, rough=0.14)
  # Sweeping broad frontal comma tail feeding right into the hurricane
  tail_knots = [
      (lon0_deg - 24.0, lat_deg - 10.0),
      (lon0_deg - 14.0, lat_deg - 4.0),
      (lon0_deg - 6.0, lat_deg + 2.0),
      (lon0_deg + 2.0, lat_deg + 3.0),
  ]
  m.line(tail_knots, 10.5, pal.frost, 0.56 * fade, steps=4)
  m.line([(lo + 0.5, la + 0.8) for lo, la in tail_knots], 5.6, pal.catchlight, 0.70 * fade, steps=4)
  # 6 symmetric alternating hurricane arms rotating calmly (2 rev / 48 s = 3x slower)
  for k in range(6):
    arm = tau * k / 6.0
    knots = []
    for j in range(10):
      u = j / 9.0
      t = arm - 2.0 * w_slow + phase + u * 3.4
      r = deg_r * (0.18 + 0.92 * u)
      knots.append((lon0_deg + r * cos(t) / clat, lat_deg + r * sin(t)))
    m.line(knots, 4.4 if k % 2 == 0 else 3.2, pal.catchlight if k % 2 == 0 else pal.frost, 0.84 * fade, steps=4)
  m.dab(lon0_deg, lat_deg, deg_r * 0.21, pal.blue, 0.58 * fade, rough=0.06)
  m.dab(lon0_deg, lat_deg, deg_r * 0.13, pal.ink, 0.54 * fade, rough=0.06)
  return "".join(m.ink)


def _aurora_borealis(w_fast: float, pal: ThemePalette, ids: SvgIds) -> str:
  """Gossamer 3-curtain silk Aurora Borealis with feathered vertical fold ribbons (no sticks!)."""
  gid1 = ids.i("aurora_g1")
  gid2 = ids.i("aurora_g2")
  gid3 = ids.i("aurora_g3")
  defs = (
      f'<linearGradient id="{gid1}" gradientUnits="userSpaceOnUse" x1="-112" y1="-190" x2="112" y2="-258">'
      f'<stop offset="0" stop-color="{pal.green}" stop-opacity="0"/>'
      f'<stop offset=".28" stop-color="{pal.green}" stop-opacity=".86"/>'
      f'<stop offset=".58" stop-color="{pal.mint}" stop-opacity=".78"/>'
      f'<stop offset=".84" stop-color="{pal.ice}" stop-opacity=".46"/>'
      f'<stop offset="1" stop-color="{pal.green}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid2}" gradientUnits="userSpaceOnUse" x1="-90" y1="-198" x2="90" y2="-262">'
      f'<stop offset="0" stop-color="{pal.mint}" stop-opacity="0"/>'
      f'<stop offset=".38" stop-color="{pal.mint}" stop-opacity=".68"/>'
      f'<stop offset=".70" stop-color="{pal.ice}" stop-opacity=".54"/>'
      f'<stop offset="1" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid3}" gradientUnits="userSpaceOnUse" x1="-70" y1="-206" x2="70" y2="-268">'
      f'<stop offset="0" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      f'<stop offset=".42" stop-color="{pal.periwinkle}" stop-opacity=".46"/>'
      f'<stop offset=".76" stop-color="{pal.ice}" stop-opacity=".34"/>'
      f'<stop offset="1" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      "</linearGradient>"
  )
  out = [defs]
  for gid, ang0, span, amp1, amp2, ph, op in (
      (gid1, -pi * 0.76, pi * 0.52, 26.0, 6.2, 0.0, 0.90),
      (gid2, -pi * 0.71, pi * 0.44, 32.0, 7.6, 1.8, 0.78),
      (gid3, -pi * 0.65, pi * 0.34, 37.0, 8.2, 3.6, 0.62),
  ):
    n = 48
    top, bot = [], []
    for j in range(n + 1):
      t = j / n
      ang = ang0 + span * t
      env = sin(pi * t) ** 1.15
      r_top = 223.0 + amp1 * env + amp2 * sin(t * 13.0 - w_fast + ph) * env
      bot.append((220.5 * cos(ang), 220.5 * sin(ang)))
      top.append((r_top * cos(ang), r_top * sin(ang)))
    out.append(path(pts_d(top + bot[::-1]), f"url(#{gid})", op))

  # Soft feathered tapered vertical silk fold ribbons nestled inside the glowing curtain
  for k in range(13):
    t = 0.08 + 0.84 * (k / 12.0)
    ang = -pi * 0.73 + pi * 0.46 * t
    env = sin(pi * t) ** 1.15
    pulse = _q(0.35 + 0.65 * (0.5 + 0.5 * sin(w_fast + k * 0.85)))
    length = (10.0 + 20.0 * env) * (0.55 + 0.45 * pulse)
    nx, ny = -sin(ang), cos(ang)
    cx_a, cy_a = cos(ang), sin(ang)
    fold_l, fold_r = [], []
    for j in range(9):
      u = j / 8.0
      r = 221.0 + length * u
      sway = 2.4 * sin(u * 4.5 + w_fast + k * 0.6) * sin(pi * u)
      hw = 3.6 * (sin(pi * u) ** 0.9) * (0.65 + 0.35 * pulse)
      fold_l.append((r * cx_a + (sway - hw) * nx, r * cy_a + (sway - hw) * ny))
      fold_r.append((r * cx_a + (sway + hw) * nx, r * cy_a + (sway + hw) * ny))
    col = pal.green if k % 3 == 0 else (pal.mint if k % 3 == 1 else pal.ice)
    out.append(path(pts_d(fold_l + fold_r[::-1]), col, _q(0.46 * pulse)))
  return "".join(out)


class EarthWallpaper(PlanetWallpaper):
  index = 3
  slug = "earth"
  stem = "3-earth"
  title = "Earth"
  status = "production"
  subtitle = "3D rotating continents, Arctic ice cap, city lights, cyclones, aurora & Luna"
  loop_frames = 3 * LOOP_FRAMES
  axial_tilt_deg = -23.4
  companion_count = 1
  companion_order = (0,)
  stars = STARS

  orrery_radius = 18.0
  orrery_orbit_rx = 122.0
  orrery_orbit_ry = 51.0
  orrery_orbits_per_loop = 2
  orrery_phase_deg = 232.0

  def render_body(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      *,
      detail: str = "full",
      id_prefix: str = "",
      anim: dict | None = None,
  ) -> str:
    ids = SvgIds(id_prefix)
    w_slow = tau * f_slow / self.loop_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{ids.i("ocean")}" gradientUnits="userSpaceOnUse" cx="62" cy="-98" r="248">'
        f'<stop offset="0" stop-color="{palette.blue}" stop-opacity=".88"/>'
        f'<stop offset=".64" stop-color="{palette.slate_2}" stop-opacity=".58"/>'
        f'<stop offset="1" stop-color="{palette.ink}" stop-opacity=".30"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("ocean"))
        # Soft subsolar ocean specular "sunglint" glow
        + f'<radialGradient id="{ids.i("sunglint")}" gradientUnits="userSpaceOnUse" cx="68" cy="-88" r="118">'
        f'<stop offset="0" stop-color="{palette.catchlight}" stop-opacity=".28"/>'
        f'<stop offset=".45" stop-color="{palette.ice}" stop-opacity=".14"/>'
        f'<stop offset="1" stop-color="{palette.ice}" stop-opacity="0"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("sunglint"))
    )
    inner += _earth_surface(w_slow, palette, detail)

    # Calm clouds co-drifting smoothly over 48 s rotating continents
    cw_slow = w_slow
    cloud_specs = (
        (-152, 48, 52, 9.2, 10.0),
        (-112, 18, 46, 7.6, -7.0),
        (-74, 38, 58, 9.6, -8.0),
        (-36, 4, 48, 7.4, 6.0),
        (12, 44, 60, 9.2, 12.0),
        (46, 16, 44, 7.8, -6.0),
        (82, 36, 52, 8.6, 8.0),
        (122, 12, 54, 8.4, -7.0),
        (156, 38, 50, 8.2, 9.0),
        (-168, -8, 44, 7.4, -8.0),
        (28, -14, 54, 9.0, 10.0),
        (-62, -20, 48, 7.8, -7.0),
    )
    for lo, la, sp_deg, hw, cv in (cloud_specs if detail == "full" else cloud_specs[:5]):
      inner += _cloud_comma_arc(lo, la, sp_deg, hw, cv, cw_slow, palette, detail)

    if detail == "full":
      inner += _spiral_cyclone(-42, 20, 12.0, cw_slow, w_slow, palette, 0.4)
      inner += _spiral_cyclone(138, 22, 10.5, cw_slow, w_slow, palette, 2.6)
      # Crisp Rayleigh atmospheric blue limb glow
      inner += f'<circle r="{RADIUS - 2}" fill="none" stroke="{palette.ice}" stroke-width="4.5" stroke-opacity="0.68"/>'
    inner += limb_shading_svg(RADIUS, palette, ids, "limb", max_op=0.66)
    return p + inner + "</g>"

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
  ) -> str:
    ids = SvgIds(id_prefix)
    w = tau * f_fast / FAST_FRAMES
    sc = 1.0 if anim is None else anim["sprites"][0]
    if sc <= 0:
      return ""
    x, y, r, a, ovec = MOON_POS
    u, v, h, j = ovec
    x += u * (1 - cos(w)) + v * sin(w)
    y += h * (1 - cos(w)) + j * sin(w)
    rot = 6.0 * sin(w)
    terrain = _luna_map(rot, palette)
    rim_id = ids.i("rim0")
    mid = ids.i("m0")
    s = path(LUNA_D, palette.ink)
    rim_g = (
        f'<linearGradient id="{rim_id}" gradientUnits="userSpaceOnUse" '
        f'x1="-17" y1="17" x2="17" y2="-17" gradientTransform="rotate({-a})">'
        f'<stop offset="0" stop-color="{palette.rim_light}" stop-opacity="0"/>'
        f'<stop offset=".55" stop-color="{palette.rim_light}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{palette.rim_light}" stop-opacity=".9"/>'
        "</linearGradient>"
    )
    lighting = (
        group(f"rotate({-a})", f'<rect x="-26" y="-26" width="52" height="52" fill="{ids.url("shade")}"/>')
        + strokes(LUNA_D, f"url(#{rim_id})", 2.4)
    )
    s += rim_g + f'<clipPath id="{mid}"><path d="{LUNA_D}"/></clipPath><g clip-path="url(#{mid})">{terrain}{lighting}</g>'
    gx = -1.35 + 0.55 * sin(w)
    gy = 0.72 + 0.28 * cos(2 * w)
    s += render_eye_pair(
        palette, ids, "e0",
        frame=f_fast, blink_frame=86, angle_deg=a, tilt_deg=-2.0,
        rx_base=5.7, ry_base=6.1, asym_r=0.18, asym_y=0.20,
        iris_color=palette.periwinkle, iris_opacity=0.46,
        gaze_x=gx, gaze_y=gy, is_minor=False, catchlight_r=0.92,
    )
    sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
    return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)

  def draw_frame(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      anim: dict | None = None,
  ) -> bytes:
    from ..svg import render_medallion_frame

    ids = SvgIds()
    if anim is not None and anim.get("disc", 1.0) <= 0:
      return render_medallion_frame(palette, "", "", "", disc_scale=anim["disc"], ids=ids)
    w_fast = tau * f_fast / FAST_FRAMES
    aurora = _aurora_borealis(w_fast, palette, ids)
    body = self.render_body(f_fast, f_slow, palette, detail="full", id_prefix="", anim=anim)
    companions = self.render_companions(f_fast, palette, anim=anim, id_prefix="")
    stars = self.render_stars(f_fast, palette, anim=anim)
    dy = 0.0 if anim is None else anim["dy"]
    pt = f"translate(960 {743 + dy:.2f}) rotate({self.axial_tilt_deg:g})"
    return render_medallion_frame(
        palette,
        "",
        companions,
        stars,
        medallion_content_svg=group(pt, aurora + body),
        disc_scale=None if anim is None else anim["disc"],
        ids=ids,
    )

  def verify_extra(self, video_path: Path) -> None:
    def check_crop(name: str, crop: str, width: int, height: int, abs_tol: float = 0.30) -> None:
      size = width * height * 3
      pixels = sp.check_output([
          "ffmpeg", "-v", "error", "-i", str(video_path), "-vf",
          f"crop={crop}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
      ])
      if len(pixels) != self.loop_frames * size:
        raise ValueError(f"Expected {self.loop_frames} decoded frames for {name}")

      def change(k: int) -> float:
        a = ((k - 1) % self.loop_frames) * size
        b = (k % self.loop_frames) * size
        return sum(abs(pixels[a + i] - pixels[b + i]) for i in range(0, size, 3)) / (size // 3)

      for k in range(0, self.loop_frames, self.fast_frames):
        nearby = median(change(k + j) for j in range(-5, 6) if j)
        step = change(k)
        print(f"Earth {name} RGB change at frame {k} {step:.3f}, nearby median {nearby:.3f}")
        if not ((nearby > 0 and 0.75 <= step / nearby <= 1.25) or abs(step - nearby) <= abs_tol):
          raise ValueError(f"Earth {name} hesitates or jumps at frame {k} ({step:.3f} vs {nearby:.3f})")

    check_crop("Clouds/Aurora", "460:260:1680:1040", 460, 260)
    check_crop("Moon", "180:180:2200:720", 180, 180)
