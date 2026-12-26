"""Earth — world-class ocean world with 3D rotating continents, aurora & hero Luna.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Continuous 360-degree 24 s eastward rotation via 3D unit-sphere
  ``SphereSurface`` with exact horizon clipping and live solar lighting.
- Refined stylized continents (Americas, Greenland, Europe/Scandinavia/Italy,
  Africa/Horn/Madagascar, Eurasia/India/SE Asia/Korea/Kamchatka, Japan,
  Indonesia, Australia, New Zealand, plus Antarctica) with delicate feathered
  turquoise coastal shelves, emerald rainforests, golden deserts, and snow-dusted
  mountain dry-brush spines (Rockies, Andes, Alps, Himalayas).
- True 3D nightside golden city lights computed strictly from live ``sun``
  direction (dark mode only).
- Lush curved flat-cutout frontal comma-cloud banks with soft shadows and two
  calligraphic organic spiral cyclones (no rigid spoke pinwheels).
- Gossamer Aurora Borealis (and subtle Australis hint) + dark-ink hero Luna.
"""

from __future__ import annotations

from math import cos, hypot, pi, radians, sin, tau
from pathlib import Path

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..geometry import SYSTEM_FRAMES
from ..lighting import Sun, subsolar_focus
from ..orbits import orbit_frame
from ..surface import SphereSurface, SurfaceMap, render_eye_pair
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad, strokes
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

# Refined stylized landmasses in (lon_deg, lat_deg)
NORTH_AMERICA = [
    (-166, 61), (-154, 70), (-132, 70), (-112, 70), (-95, 67), (-82, 62),
    (-76, 56), (-64, 59), (-56, 52), (-62, 45), (-70, 42), (-75, 35),
    (-81, 25), (-84, 29), (-92, 29), (-98, 26), (-97, 20), (-90, 21),
    (-87, 17), (-83, 12), (-79, 9), (-84, 10), (-93, 14), (-105, 20),
    (-111, 28), (-117, 33), (-123, 41), (-127, 50), (-138, 58), (-154, 59),
]
SOUTH_AMERICA = [
    (-78, 9), (-71, 11), (-61, 8), (-51, 1), (-39, -5), (-35, -10),
    (-39, -18), (-42, -23), (-48, -28), (-54, -35), (-62, -41), (-67, -49),
    (-69, -55), (-74, -49), (-73, -36), (-71, -22), (-76, -13), (-81, -4),
]
GREENLAND = [
    (-52, 61), (-54, 70), (-44, 79), (-26, 82), (-18, 76), (-22, 68), (-34, 62),
]
AFRICA = [
    (-17, 15), (-15, 24), (-10, 32), (-2, 35), (10, 37), (15, 33), (25, 32),
    (33, 30), (38, 21), (43, 12), (51, 11), (47, 2), (41, -8), (37, -19),
    (32, -28), (24, -34), (18, -34), (14, -22), (11, -10), (9, 3), (2, 6), (-8, 5), (-14, 10),
]
EURASIA = [
    (-9, 37), (-9, 43), (-2, 48), (4, 52), (10, 56), (12, 62), (20, 69),
    (36, 69), (58, 70), (80, 73), (108, 75), (138, 71), (166, 67), (170, 61),
    (158, 56), (144, 55), (138, 45), (129, 36), (122, 31), (118, 24), (109, 17),
    (104, 10), (98, 16), (92, 22), (82, 18), (77, 8), (72, 19), (66, 25),
    (56, 26), (51, 29), (44, 14), (36, 29), (34, 36), (26, 40), (20, 41),
    (15, 45), (12, 41), (6, 43), (0, 39),
]
AUSTRALIA = [
    (114, -22), (122, -16), (131, -12), (138, -14), (144, -12), (150, -21),
    (153, -29), (149, -37), (139, -36), (129, -32), (116, -34),
]

# True 3D Arctic & Antarctic polar ice caps
ARCTIC_CAP = [(lo, 76.5 + 3.2 * sin(radians(lo * 3.0)) + 1.8 * cos(radians(lo * 5.0))) for lo in range(-180, 180, 20)]
ANTARCTIC_CAP = [(lo, -71.0 + 3.5 * cos(radians(lo * 3.0)) + 2.0 * sin(radians(lo * 5.0))) for lo in range(-180, 180, 20)]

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
  m.patch([(-22, -14), (-10, -22), (8, -22), (19, -13), (10, -9), (-11, -10)], pal.frost, 0.68)
  m.patch([(-18, 9), (-6, 6), (8, 9), (19, 6), (13, 19), (-10, 21), (-20, 14)], pal.chalk, 0.58)
  m.patch([(-12, 12), (-2, 9), (10, 13), (6, 20), (-8, 19)], pal.blush_bright, 0.50)
  # Deep basaltic nearside maria with sharp ink relief
  m.patch([(-18, -10), (-9, -15), (-2, -10), (-4, -3), (-14, -1)], pal.slate_2, 0.88)
  m.patch([(-20, -2), (-12, -3), (-9, 6), (-18, 9), (-22, 2)], pal.ink, 0.78)
  m.patch([(1, -12), (8, -14), (11, -8), (6, -3), (0, -5)], pal.slate_2, 0.86)
  m.patch([(4, -3), (12, -4), (14, 4), (7, 6), (2, 1)], pal.ink, 0.76)
  m.patch([(16, -6), (20, -7), (21, -1), (17, 1)], pal.slate_2, 0.88)
  m.patch([(10, 6), (14, 5), (16, 10), (11, 11)], pal.slate_3, 0.76)
  # Bright Montes Apenninus & Rupes Altai scarps
  m.line([(-11, -3), (-5, -7), (0, -9.5)], 1.45, pal.blush_bright, 0.94)
  m.line([(-16, 1), (-12, 4), (-11, 7)], 0.95, pal.chalk, 0.76)
  m.line([(3, -8), (7, -10), (9, -6)], 0.85, pal.chalk, 0.70)
  m.line([(12, 7), (15, 11), (11, 15)], 0.75, pal.frost, 0.68)
  for x, y, r in (
      (-14, 10, 2.3), (-9, 14, 1.6), (12, -15, 2.0), (15, 9, 2.3), (-2, -17, 1.7),
      (8, 12, 1.9), (-16, -15, 1.8), (18, 4, 1.4), (1, 8, 1.7), (-6, 17, 1.3),
      (14, -1, 1.1), (-19, -7, 1.2), (6, -18, 1.4), (-12, 17, 1.1),
  ):
    m.pit(x, y, r, pal.chalk)
  # Feathered Copernicus, Kepler & Tycho ejecta ray systems
  m.ejecta(-11, -1, 1.6, pal.blush_bright, [(-6, -3), (1, -7), (7, -2), (5, 5), (-5, 6), (-8, 2)])
  m.ejecta(2, 15, 2.2, pal.blush_bright, [(-13, -5), (-9, -14), (1, -16), (10, -9), (13, 2), (3, 7), (-7, 6), (-4, -10)])
  m.ejecta(-17, 3, 1.1, pal.frost, [(-4, -2), (2, -5), (5, 1), (0, 5)])
  return "".join(m.ink)


def _earth_surface(w_slow: float, pal: ThemePalette, detail: str, sun: Sun) -> str:
  hero = detail == "hero"
  sa = radians(sun.angle)
  sx_l = cos(sa) * sun.lateral
  sy_l = sin(sa) * sun.lateral
  sz_l = sun.elevation
  m = SphereSurface(
      w_slow,
      radius=RADIUS,
      ink=pal.ink,
      ejecta_core=pal.ejecta_core,
      axial_pitch_deg=18.0,
      sun_dir=(cos(sa), sin(sa)),
  )

  # Delicate feathered turquoise coastal shelves beneath major continents
  if hero:
    for poly in (NORTH_AMERICA, SOUTH_AMERICA, AFRICA, EURASIA, AUSTRALIA):
      m.line(poly + [poly[0]], 5.6, pal.ice, 0.24, steps=4)

  # Primary stylized continents
  m.patch(NORTH_AMERICA, pal.mint, 0.94, steps=3)
  m.patch(SOUTH_AMERICA, pal.green, 0.94, steps=3)
  m.patch(GREENLAND, pal.frost, 0.94, steps=4)
  m.patch(EURASIA, pal.green, 0.92, steps=3)
  m.patch(AFRICA, pal.mint, 0.94, steps=3)
  m.patch(AUSTRALIA, pal.peach, 0.92, steps=4)

  # Deep emerald tropical & boreal canopies
  rainforest = mix(pal.green, pal.ink, 0.30)
  m.patch([(-72, 2), (-54, 0), (-50, -10), (-68, -12)], rainforest, 0.46)
  m.patch([(12, 4), (28, 4), (26, -8), (14, -6)], rainforest, 0.44)
  if hero:
    m.patch([(42, 62), (96, 66), (126, 58), (82, 54)], rainforest, 0.28)
    m.patch([(-132, 62), (-96, 60), (-82, 52), (-122, 54)], rainforest, 0.26)

  # Warm golden arid desert interiors (Sahara, Arabia, Gobi, Sonora, Outback)
  m.patch([(-12, 27), (12, 29), (30, 23), (22, 15), (-8, 16)], pal.gold, 0.62)
  m.patch([(36, 25), (48, 23), (45, 14), (37, 17)], pal.gold, 0.56)
  m.patch([(86, 44), (108, 46), (114, 38), (92, 36)], pal.gold, 0.46)
  m.patch([(-116, 36), (-104, 34), (-105, 25), (-113, 26)], pal.gold, 0.50)
  m.patch([(122, -22), (138, -22), (140, -30), (124, -30)], pal.lava_apron, 0.40)

  # Recognizable islands (Madagascar, Japan, UK, Scandinavia tip, Indonesia, New Zealand)
  m.patch([(44, -14), (49, -18), (47, -25), (43, -21)], pal.green, 0.90)
  m.patch([(131, 32), (139, 38), (144, 44), (139, 44), (131, 36)], pal.mint, 0.92)
  m.patch([(-8, 52), (-2, 58), (2, 55), (-2, 50)], pal.green, 0.90)
  m.patch([(98, 2), (106, -4), (116, -6), (122, -4), (112, 0)], pal.mint, 0.86)
  m.patch([(168, -42), (174, -36), (176, -44), (170, -46)], pal.green, 0.86)

  # True 3D rotating Arctic & Antarctic polar ice caps
  m.patch(ARCTIC_CAP, pal.frost, 0.95, steps=3)
  m.patch([(lo, 82.0 + 2.0 * cos(radians(lo * 4.0))) for lo in range(-180, 180, 30)], pal.blush_bright, 0.74, steps=3)
  m.patch(ANTARCTIC_CAP, pal.frost, 0.94, steps=3)

  if hero:
    # Subtle Sahara wind-swept dune striations
    m.line([(-8, 24), (8, 25), (22, 21)], 1.6, pal.peach, 0.36)
    m.line([(-4, 19), (12, 20), (24, 17)], 1.4, pal.peach, 0.32)
    # Snow-dusted mountain ridge dry-brush spines (Rockies, Andes, Alps, Himalayas/Tibet)
    m.line([(-124, 58), (-114, 48), (-108, 36), (-102, 24)], 3.8, pal.frost, 0.62)
    m.line([(-76, -4), (-72, -18), (-70, -34), (-69, -46)], 3.6, pal.frost, 0.66)
    m.line([(5, 46), (12, 47), (18, 45)], 2.8, pal.frost, 0.56)
    m.line([(72, 34), (84, 29), (98, 28), (106, 32)], 5.0, pal.frost, 0.78)
    m.line([(-126, 68), (-88, 64), (-66, 50)], 2.6, pal.ice, 0.44)
    m.line([(26, 64), (68, 68), (122, 66)], 2.6, pal.frost, 0.44)

    # Nightside golden city-light constellations driven by true live 3D N·L
    if pal.mode == "dark":
      for lo, la, wt in CITY_LIGHTS:
        x, y, z = m.project(lo, la)
        if z < 0.06:
          continue
        dot = (x * sx_l + y * sy_l) / RADIUS + z * sz_l
        night = max(0.0, min(1.0, (-dot - 0.08) / 0.38))
        if night > 0.08:
          m.dab(lo, la, 1.35 * wt, pal.gold, 0.88 * night, rough=0.10)
          if wt >= 1.1:
            m.dab(lo, la, 0.65 * wt, pal.sun_core, 0.94 * night, rough=0.08)
  return "".join(m.ink)


def _cloud_shadow_offset(m: SphereSurface, lon_deg: float, lat_deg: float, sun: Sun, scale: float = 2.6) -> tuple[float, float, float]:
  """Return tangent-plane (dlo, dla, day_fade) pushing cloud shadows away from live sunlight."""
  cx, cy, cz = m.project(lon_deg, lat_deg)
  if cz < 0.04:
    return 0.0, 0.0, 0.0
  sa = radians(sun.angle)
  sx_l = cos(sa) * sun.lateral
  sy_l = sin(sa) * sun.lateral
  nl = (cx * sx_l + cy * sy_l) / RADIUS + cz * sun.elevation
  day = max(0.0, min(1.0, (nl + 0.05) / 0.35))
  if day <= 0.02:
    return 0.0, 0.0, 0.0
  _, east, north = m._tangent_basis(lon_deg, lat_deg)
  re = m._rot_vec(*east)
  rn = m._rot_vec(*north)
  de = -(re[0] * cos(sa) + re[1] * sin(sa))
  dn = -(rn[0] * cos(sa) + rn[1] * sin(sa))
  mag = hypot(de, dn) or 1.0
  clat = max(0.3, cos(radians(lat_deg)))
  return scale * (de / mag) / clat, scale * (dn / mag), day


def _cloud_comma_arc(lon0_deg: float, lat_deg: float, span_deg: float, half_w: float, curve_deg: float, w_slow: float, pal: ThemePalette, detail: str, sun: Sun) -> str:
  """Lush curved flat-cutout frontal cloud bank with sun-aligned cast shadow and trailing wisps."""
  hero = detail == "hero"
  sa = radians(sun.angle)
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=18.0, sun_dir=(cos(sa), sin(sa)))
  n = 14 if hero else 7
  knots = []
  sh_knots = []
  wisp_a = []
  wisp_b = []
  sh_dlo, sh_dla, sh_day = _cloud_shadow_offset(m, lon0_deg + 0.5 * span_deg, lat_deg + 0.5 * curve_deg, sun, 2.7)
  for j in range(n):
    u = j / (n - 1)
    lo = lon0_deg + span_deg * u
    la = lat_deg + curve_deg * sin(pi * u) + 2.4 * sin(u * 5.0 + lon0_deg * 0.05)
    knots.append((lo, la))
    sh_knots.append((lo + sh_dlo, la + sh_dla))
    if 0.14 <= u <= 0.82:
      wisp_a.append((lo - 3.5, la + 4.2 + 1.1 * cos(u * 4.5)))
    if 0.28 <= u <= 0.94:
      wisp_b.append((lo + 4.5, la - 3.6 + 1.2 * sin(u * 4.8)))
  if hero and sh_day > 0.02:
    m.line(sh_knots, half_w * 1.48, pal.ink, 0.16 * sh_day, steps=4)
  # Soft layered cloud billow puffs + sunlit ribbon crest
  m.line(knots, half_w * 1.48, pal.frost, 0.36, steps=4)
  if hero:
    for idx in (2, 5, 8, 11):
      if idx < len(knots):
        pl, pa = knots[idx]
        m.dab(pl, pa, 2.8 + 0.30 * half_w, pal.frost, 0.26, rough=0.16)
    if len(wisp_a) >= 2:
      m.line(wisp_a, half_w * 0.68, pal.cut_highlight, 0.44, steps=4)
    if len(wisp_b) >= 2:
      m.line(wisp_b, half_w * 0.52, pal.frost, 0.34, steps=4)
  m.line(knots, half_w * 0.80, pal.catchlight, 0.70, steps=4)
  return "".join(m.ink)


def _spiral_cyclone(lon0_deg: float, lat_deg: float, deg_r: float, w_slow: float, pal: ThemePalette, phase: float, sun: Sun) -> str:
  """Calligraphic 4-band fluid spiral cyclone with sweeping comma tail (no spoke pinwheel)."""
  sa = radians(sun.angle)
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=18.0, sun_dir=(cos(sa), sin(sa)))
  _, _, cz = m.project(lon0_deg, lat_deg)
  if cz < 0.06:
    return ""
  fade = min(1.0, (cz - 0.04) / 0.22)
  clat = max(0.3, cos(radians(lat_deg)))
  # Soft cloud shield base & sun-aligned ocean drop shadow
  sh_dlo, sh_dla, sh_day = _cloud_shadow_offset(m, lon0_deg, lat_deg, sun, 2.4)
  if sh_day > 0.02:
    m.dab(lon0_deg + sh_dlo, lat_deg + sh_dla, deg_r * 1.10, pal.ink, 0.18 * fade * sh_day, rough=0.15)
  m.dab(lon0_deg, lat_deg, deg_r * 1.02, pal.frost, 0.40 * fade, rough=0.16)
  # Sweeping organic frontal comma tail feeding into the eyewall
  tail_knots = [
      (lon0_deg - 28.0, lat_deg - 11.0),
      (lon0_deg - 16.0, lat_deg - 4.5),
      (lon0_deg - 6.0, lat_deg + 2.5),
      (lon0_deg + 3.0, lat_deg + 3.5),
  ]
  m.line(tail_knots, 12.0, pal.frost, 0.52 * fade, steps=4)
  m.line([(lo + 0.6, la + 0.9) for lo, la in tail_knots], 6.4, pal.catchlight, 0.72 * fade, steps=4)
  # 4 broad overlapping calligraphic spiral arms rotating calmly (2 turns per rotation)
  for k, (wid, col, op, span) in enumerate((
      (7.4, pal.frost, 0.76, 4.1),
      (5.6, pal.catchlight, 0.86, 3.6),
      (6.8, pal.frost, 0.72, 3.9),
      (4.8, pal.catchlight, 0.84, 3.4),
  )):
    arm = tau * k / 4.0
    knots = []
    for j in range(11):
      u = j / 10.0
      t = arm - 2.0 * w_slow + phase + u * span
      r = deg_r * (0.20 + 0.90 * (u ** 0.95))
      knots.append((lon0_deg + r * cos(t) / clat, lat_deg + r * sin(t)))
    m.line(knots, wid, col, op * fade, steps=4)
  m.dab(lon0_deg, lat_deg, deg_r * 0.23, pal.blue, 0.56 * fade, rough=0.07)
  m.dab(lon0_deg, lat_deg, deg_r * 0.13, pal.ink, 0.58 * fade, rough=0.06)
  return "".join(m.ink)


def _aurora_borealis(w_fast: float, pal: ThemePalette, ids: SvgIds) -> str:
  """Gossamer 3-curtain silk Aurora Borealis + gradient-faded Aurora Australis shimmer."""
  gid1 = ids.i("aurora_g1")
  gid2 = ids.i("aurora_g2")
  gid3 = ids.i("aurora_g3")
  gid_s = ids.i("aurora_gs")
  defs = (
      f'<linearGradient id="{gid1}" gradientUnits="userSpaceOnUse" x1="-112" y1="-190" x2="112" y2="-248">'
      f'<stop offset="0" stop-color="{pal.green}" stop-opacity="0"/>'
      f'<stop offset=".28" stop-color="{pal.green}" stop-opacity=".72"/>'
      f'<stop offset=".58" stop-color="{pal.mint}" stop-opacity=".64"/>'
      f'<stop offset=".84" stop-color="{pal.ice}" stop-opacity=".36"/>'
      f'<stop offset="1" stop-color="{pal.green}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid2}" gradientUnits="userSpaceOnUse" x1="-90" y1="-198" x2="90" y2="-252">'
      f'<stop offset="0" stop-color="{pal.mint}" stop-opacity="0"/>'
      f'<stop offset=".38" stop-color="{pal.mint}" stop-opacity=".54"/>'
      f'<stop offset=".70" stop-color="{pal.ice}" stop-opacity=".42"/>'
      f'<stop offset="1" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid3}" gradientUnits="userSpaceOnUse" x1="-70" y1="-206" x2="70" y2="-256">'
      f'<stop offset="0" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      f'<stop offset=".42" stop-color="{pal.periwinkle}" stop-opacity=".38"/>'
      f'<stop offset=".76" stop-color="{pal.ice}" stop-opacity=".26"/>'
      f'<stop offset="1" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid_s}" gradientUnits="userSpaceOnUse" x1="-76" y1="206" x2="76" y2="236">'
      f'<stop offset="0" stop-color="{pal.mint}" stop-opacity="0"/>'
      f'<stop offset=".35" stop-color="{pal.mint}" stop-opacity=".42"/>'
      f'<stop offset=".68" stop-color="{pal.ice}" stop-opacity=".34"/>'
      f'<stop offset="1" stop-color="{pal.periwinkle}" stop-opacity="0"/>'
      "</linearGradient>"
  )
  out = [defs]
  for gid, ang0, span, amp1, amp2, ph, op in (
      (gid1, -pi * 0.74, pi * 0.48, 19.0, 4.8, 0.0, 0.78),
      (gid2, -pi * 0.69, pi * 0.40, 24.0, 5.8, 1.8, 0.66),
      (gid3, -pi * 0.63, pi * 0.30, 28.0, 6.4, 3.6, 0.50),
  ):
    n = 48
    top, bot = [], []
    for j in range(n + 1):
      t = j / n
      ang = ang0 + span * t
      env = sin(pi * t) ** 1.25
      r_top = 222.5 + amp1 * env + amp2 * sin(t * 13.0 - w_fast + ph) * env
      bot.append((220.5 * cos(ang), 220.5 * sin(ang)))
      top.append((r_top * cos(ang), r_top * sin(ang)))
    out.append(path(pts_d(top + bot[::-1]), f"url(#{gid})", op))

  # Feathered vertical silk fold ribbons inside the north curtain
  for k in range(13):
    t = 0.08 + 0.84 * (k / 12.0)
    ang = -pi * 0.71 + pi * 0.42 * t
    env = sin(pi * t) ** 1.2
    pulse = _q(0.32 + 0.68 * (0.5 + 0.5 * sin(w_fast + k * 0.85)))
    length = (8.0 + 15.0 * env) * (0.55 + 0.45 * pulse)
    nx, ny = -sin(ang), cos(ang)
    cx_a, cy_a = cos(ang), sin(ang)
    fold_l, fold_r = [], []
    for j in range(9):
      u = j / 8.0
      r = 221.0 + length * u
      sway = 2.0 * sin(u * 4.5 + w_fast + k * 0.6) * sin(pi * u)
      hw = 3.0 * (sin(pi * u) ** 0.9) * (0.65 + 0.35 * pulse)
      fold_l.append((r * cx_a + (sway - hw) * nx, r * cy_a + (sway - hw) * ny))
      fold_r.append((r * cx_a + (sway + hw) * nx, r * cy_a + (sway + hw) * ny))
    col = pal.green if k % 3 == 0 else (pal.mint if k % 3 == 1 else pal.ice)
    out.append(path(pts_d(fold_l + fold_r[::-1]), col, _q(0.42 * pulse)))

  # Delicate gradient-faded southern Aurora Australis shimmer
  sb, st = [], []
  for j in range(29):
    t = j / 28.0
    ang = pi * 0.36 + pi * 0.28 * t
    env = sin(pi * t) ** 1.35
    r_out = 221.8 + 11.5 * env + 3.0 * sin(t * 9.0 + w_fast) * env
    sb.append((220.5 * cos(ang), 220.5 * sin(ang)))
    st.append((r_out * cos(ang), r_out * sin(ang)))
  out.append(path(pts_d(st + sb[::-1]), f"url(#{gid_s})", 0.72))
  return "".join(out)


class EarthWallpaper(PlanetWallpaper):
  index = 3
  slug = "earth"
  stem = "3-earth"
  title = "Earth"
  status = "production"
  subtitle = "3D rotating continents, Arctic/Antarctic ice, live city lights, cyclones, aurora & Luna"
  loop_frames = SYSTEM_FRAMES
  moon_frames = SYSTEM_FRAMES
  surface_frames = 3 * LOOP_FRAMES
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
      detail: str = "hero",
      id_prefix: str = "",
      anim: dict | None = None,
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    d_key = "hero" if hero else "orrery"
    w_slow = tau * f_slow / self.surface_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    sa = radians(sun.angle)
    fx, fy = subsolar_focus(sun, 84.0)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{ids.i("ocean")}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="256">'
        f'<stop offset="0" stop-color="{palette.blue}" stop-opacity=".94"/>'
        f'<stop offset=".60" stop-color="{palette.slate_2}" stop-opacity=".72"/>'
        f'<stop offset="1" stop-color="{palette.ink}" stop-opacity=".44"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("ocean"))
    )
    # Specular ocean sunglint positioned at half-vector H = normalize(L + V); vanishes when backlit.
    glint_vis = max(0.0, min(1.0, (sun.elevation + 0.12) / 0.55))
    if glint_vis > 0.01:
      lx, ly, lz = sun.lateral * cos(sa), sun.lateral * sin(sa), sun.elevation
      hx_v, hy_v, hz_v = lx, ly, lz + 1.0
      hm = max(1e-6, (hx_v * hx_v + hy_v * hy_v + hz_v * hz_v) ** 0.5)
      gx_f = round(RADIUS * hx_v / hm, 1)
      gy_f = round(RADIUS * hy_v / hm, 1)
      inner += (
          f'<radialGradient id="{ids.i("sunglint")}" gradientUnits="userSpaceOnUse" cx="{gx_f}" cy="{gy_f}" r="112">'
          f'<stop offset="0" stop-color="{palette.catchlight}" stop-opacity="{_q(0.28 * glint_vis):.3f}"/>'
          f'<stop offset=".45" stop-color="{palette.ice}" stop-opacity="{_q(0.13 * glint_vis):.3f}"/>'
          f'<stop offset="1" stop-color="{palette.ice}" stop-opacity="0"/>'
          "</radialGradient>"
          + oval(0, 0, RADIUS, RADIUS, ids.url("sunglint"))
      )
    inner += _earth_surface(w_slow, palette, d_key, sun)

    cloud_specs = (
        (-152, 48, 54, 9.6, 10.0),
        (-112, 18, 46, 7.8, -7.0),
        (-74, 38, 60, 10.0, -8.0),
        (-36, 4, 48, 7.6, 6.0),
        (12, 44, 62, 9.4, 12.0),
        (46, 16, 44, 8.0, -6.0),
        (82, 36, 54, 8.8, 8.0),
        (122, 12, 54, 8.6, -7.0),
        (156, 38, 50, 8.2, 9.0),
        (-168, -8, 46, 7.6, -8.0),
        (28, -14, 56, 9.2, 10.0),
        (-62, -20, 48, 8.0, -7.0),
    )
    for lo, la, sp_deg, hw, cv in (cloud_specs if hero else cloud_specs[:5]):
      inner += _cloud_comma_arc(lo, la, sp_deg, hw, cv, w_slow, palette, d_key, sun)

    if hero:
      inner += _spiral_cyclone(-42, 20, 12.2, w_slow, palette, 0.4, sun)
      inner += _spiral_cyclone(138, 22, 10.8, w_slow, palette, 2.6, sun)
      # Subtle atmospheric Rayleigh envelope hugging the planet disc.
      inner += f'<circle r="{RADIUS - 2}" fill="none" stroke="{palette.ice}" stroke-width="3.6" stroke-opacity="0.26"/>'
    return p + inner + "</g>"

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
      illumination: str = "",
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
    if illumination:
      rim_g, lighting = "", ""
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
    if illumination:
      s += f'<g clip-path="url(#{mid})">{group(f"rotate({-a})", illumination)}</g>'
    sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
    return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)

  def draw_frame(self, f_fast: float, f_slow: float, palette: ThemePalette, anim: dict | None = None) -> bytes:
    aurora = _aurora_borealis(tau * f_fast / FAST_FRAMES, palette, SvgIds())
    return orbit_frame(self, (MOON_POS,), f_fast, f_slow, palette, anim, backdrop=aurora)

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
