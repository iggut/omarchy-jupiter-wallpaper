"""Mars — world-class rusty world with Valles Marineris, Olympus Mons & Phobos/Deimos.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Continuous 360-degree 24 s eastward rotation via 3D unit-sphere
  ``SphereSurface`` with exact horizon clipping and live solar lighting.
- Grand Valles Marineris canyon rift with terraced north wall, tributary
  chasmata, outflow channels (Kasei & Ares Valles), and Noctis Labyrinthus.
- Sculpted Olympus Mons, 3 Tharsis Montes & Elysium Mons shield volcanoes with
  basal scarps, radial lava ridges, terraced calderas, and billowing lee-wave
  ice cloud veils.
- Varied Martian geology: wind-streaked dark-tail craters, frost-rimmed Korolev
  crater, eroded ghost basins, Syrtis Major/Acidalia/Mare Sirenum/Solis Lacus
  albedo provinces, and rotating Planum Boreum & Planum Australe spiral caps.
- Sweeping golden-ochre dust fronts, twilight water-ice cirrus, and dynamic
  sun-aligned salmon-gold limb scatter.
"""

from __future__ import annotations

from math import cos, hypot, pi, radians, sin, tau
from pathlib import Path

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..geometry import SYSTEM_FRAMES
from ..lighting import Sun, subsolar_focus
from ..orbits import orbit_frame
from ..surface import SphereSurface, SurfaceMap, render_minor_stone
from ..svg import SvgIds, oval, render_cut_grad
from ..theme import ThemePalette, mix


def _q(v: float) -> float:
  """Quantize floats to avoid signed-zero and IEEE-754 flip jitter at loop seams."""
  r = round(v, 8)
  return 0.0 if abs(r) < 1e-7 else r


STARS = (
    (686, 392, 4.9),
    (806, 352, 3.2),
    (914, 290, 2.8),
    (1046, 298, 3.6),
    (1218, 492, 4.8),
    (1176, 614, 3.2),
)

PHOBOS_D = (
    "M-25 -3 Q-24 -16 -12 -20 C-2 -24 10 -20 19 -13 "
    "C27 -6 25 6 19 14 Q11 22 -3 21 C-18 20 -27 9 -25 -3Z"
)
DEIMOS_D = (
    "M-22 -6 C-18 -16 -9 -22 3 -20 C14 -19 23 -11 24 0 "
    "Q24 13 13 19 C1 23 -12 20 -20 12 Q-26 3 -22 -6Z"
)

MOONS = (
    (742, 430, 25, -12, (-1.8, 0.9, 4.3, -1.6), PHOBOS_D, "chalk", 62, 5.9, 6.5, 3, 1.2, 0.8),
    (1168, 404, 17, 11, (1.4, -1.2, 3.9, 2.4), DEIMOS_D, "peach", 136, 5.8, 6.2, -3, -1.1, 0.6),
)

# Terraced hero craters (Gale, Jezero, Huygens, Schiaparelli, Cassini, Antoniadi)
HERO_CRATERS = (
    (148, -5, 6.8, "peach"),
    (76, 18, 6.2, "chalk"),
    (56, -12, 6.6, "peach"),
    (18, 4, 6.0, "chalk"),
    (32, 24, 6.4, "peach"),
    (-118, 50, 6.2, "chalk"),
)

MED_CRATERS = (
    (-156, 32, 4.6, "chalk"), (-88, 16, 4.0, "chalk"), (-54, 46, 4.8, "peach"),
    (-22, 6, 3.8, "chalk"), (16, 40, 4.4, "peach"), (48, 62, 4.2, "chalk"),
    (114, 48, 4.4, "chalk"), (168, 36, 4.0, "chalk"), (-138, -8, 4.4, "peach"),
    (-40, 24, 3.4, "chalk"), (36, 16, 3.6, "peach"), (92, -10, 4.2, "chalk"),
    (132, 18, 3.2, "peach"), (-68, 58, 3.8, "chalk"), (2, 54, 3.4, "peach"),
    (102, 32, 3.6, "chalk"), (-14, 28, 3.4, "peach"), (162, 14, 3.8, "chalk"),
)

MICRO_PITS = tuple(
    (
        ((j * 47 + 23) % 360) - 180,
        -26 + ((j * 31) % 90),
        1.3 + 0.85 * ((j * 3) % 5) / 4.0,
        "peach" if j % 2 == 0 else "chalk",
    )
    for j in range(28)
)

# Dark wind-streak craters (aeolian dust tails downwind of rims)
WIND_STREAK_CRATERS = (
    (68, 10, 2.8, 14.0), (112, 22, 3.0, 12.5), (-32, 36, 2.6, 11.5),
    (18, -22, 2.9, 13.0), (156, 2, 2.5, 11.0),
)

PLANUM_BOREUM = [
    (lo, 74.5 + 3.6 * sin(radians(lo * 3.0)) + 2.0 * cos(radians(lo * 5.0)))
    for lo in range(-180, 180, 18)
]
PLANUM_AUSTRALE = [
    (lo, -75.0 + 3.0 * cos(radians(lo * 3.0)) + 1.8 * sin(radians(lo * 5.0)))
    for lo in range(-180, 180, 20)
]


def _draw_shield_volcano(
    m: SphereSurface,
    lon: float,
    lat: float,
    deg_r: float,
    pal: ThemePalette,
    hero: bool,
    *,
    is_olympus: bool = False,
) -> None:
  """Weathered Martian shield volcano with basal scarp, radial ridges, caldera & ice veils."""
  _, _, cz = m.project(lon, lat)
  if cz < 0.04:
    return
  fade = min(1.0, (cz - 0.02) / 0.18)
  clat = max(0.3, cos(radians(lat)))
  flank_dark = mix(pal.ridge_dark, pal.rust, 0.42)
  flank_lit = mix(pal.lava_apron, pal.peach, 0.50)
  caldera_floor = mix(pal.ridge_dark, pal.ink, 0.58)
  sun_ang, _ = m._sun_screen_angle_on_cap(lon, lat)
  s_cos, s_sin = cos(sun_ang), sin(sun_ang)
  m.dab(lon - deg_r * 0.14 * s_cos / clat, lat - deg_r * 0.14 * s_sin, deg_r * 1.18, pal.ink, 0.28 * fade, rough=0.14)
  m.dab(lon, lat, deg_r * 1.02, flank_dark, 0.64 * fade, rough=0.14)
  m.dab(lon + deg_r * 0.15 * s_cos / clat, lat + deg_r * 0.15 * s_sin, deg_r * 0.72, flank_lit, 0.60 * fade, rough=0.13)
  if hero:
    # Nested flows break into fingers down the flanks of the shield.
    flow_count = 14 if is_olympus else 7
    for i in range(flow_count):
      a = tau * i / flow_count + .24 * cos(i + lon)
      sector = cos(a - sun_ang)
      flows = [(lon + deg_r * d * cos(a + bend) / clat, lat + deg_r * d * sin(a + bend))
               for d, bend in ((.54 + .16 * sin(i), -.21), (.69, -.08), (.84, -.1),
                               (1.24 + .24 * sin(i), .04))]
      m.line(flows, 2.7, pal.ink, fade * (.47 - .2 * sector), steps=3)
      m.line([(x + .36, y + .36) for x, y in flows], 1.5, pal.gold,
             fade * (.42 + .28 * sector), steps=3)
    for ang_deg, w_scale, op in ((22, 1.0, 0.46), (118, 0.85, 0.36), (208, 1.05, 0.42), (304, 0.90, 0.38)):
      ang = radians(ang_deg)
      perp = ang + pi * 0.5
      knots = []
      for j in range(5):
        u = 0.26 + 0.78 * (j / 4.0)
        wob = 0.09 * sin(j * 2.3 + ang)
        knots.append((
            lon + deg_r * (u * cos(ang) + wob * cos(perp)) / clat,
            lat + deg_r * (u * sin(ang) + wob * sin(perp)),
        ))
      ridge_col = pal.gold if cos(ang - sun_ang) > 0.15 else pal.ridge_dark
      m.line(knots, (2.4 if is_olympus else 1.6) * w_scale, ridge_col, op * fade, steps=4)
    scarp_knots = [
        (lon + deg_r * 1.02 * cos(sun_ang + off) / clat, lat + deg_r * 1.02 * sin(sun_ang + off))
        for off in (-0.98, -0.32, 0.32, 0.98)
    ]
    m.line(scarp_knots, 2.2 if is_olympus else 1.5, pal.gold, 0.58 * fade, steps=4)
    if is_olympus:
      # Basal aureole shadow cliff on the antisolar flank
      sh_scarp = [
          (lon + deg_r * 1.04 * cos(sun_ang + pi + off) / clat, lat + deg_r * 1.04 * sin(sun_ang + pi + off))
          for off in (-0.98, -0.32, 0.32, 0.98)
      ]
      m.line(sh_scarp, 2.6, pal.ink, 0.54 * fade, steps=4)
  m.crater(
      lon + deg_r * 0.04,
      lat + deg_r * 0.02,
      max(1.8, deg_r * 0.30),
      pal.peach,
      floor_col=caldera_floor,
      central_peak=False,
      terraced=True,
      opacity=0.84 * fade,
  )
  if hero:
    plume_len = 26.0 if is_olympus else 18.0
    # Soft feathered lee-wave ice clouds with whisper-soft warm-rust surface shadow.
    plume = [(lon + plume_len * u, lat + dy) for u, dy in (
        (.14, .7), (.27, 3), (.37, 2.8), (.46, 5), (.66, 4.4), (.72, 3),
        (1.2, 2.2), (.76, .6), (.58, 1.1), (.42, -.3), (.28, .3),
    )]
    m.line([(lo + 0.8, la - 1.1) for lo, la in plume[5:]], 3.2 if is_olympus else 2.4, pal.ridge_dark, .18 * fade, steps=3)
    m.patch(plume, pal.frost, .38 * fade)
    m.line(plume[:7], 2.2, pal.catchlight, .72 * fade, steps=3)
    veil_a = [(lon + 2.5 + plume_len * (j / 5.0), lat + 1.8 * sin(j * 0.9) + j * 0.45) for j in range(6)]
    m.line(veil_a, 4.4 if is_olympus else 3.2, pal.frost, 0.28 * fade, steps=4)
    veil_b = [(lon + 4.5 + plume_len * 0.85 * (j / 4.0), lat + 2.8 + 1.2 * cos(j * 1.1)) for j in range(5)]
    m.line(veil_b, 2.6 if is_olympus else 2.0, pal.ice, 0.24 * fade, steps=4)


def _wind_fields(m: SphereSurface, pal: ThemePalette) -> None:
  """Tapered, wind-carved dune crests and low strips of drifting dust."""
  for lo, la, length, slant, count in (
      (-170, 12, 36, -7, 7), (-141, 40, 24, 6, 5), (-126, -8, 32, 4, 8),
      (-95, -27, 28, 6, 8), (-38, 52, 22, -4, 6), (-17, -17, 35, -6, 9),
      (24, 37, 30, 6, 6), (54, -28, 33, 8, 6), (83, 4, 20, -6, 5),
      (105, 28, 22, 4, 6), (116, -6, 28, 6, 6), (150, -23, 31, -5, 8),
  ):
    field = [(lo + u * length, la + slant * u + 2.6 * sin(pi * u)) for u in (0, .2, .5, .8, 1)]
    m.line(field, 15, pal.ridge_dark, .44, steps=3)
    for j in range(count):
      t = (j + 1) / (count + 1)
      x = lo + t * length + .6 * sin(j * 4)
      y = la + slant * t + 2.6 * sin(pi * t) + 2.3 * cos(j * 3 + la)
      h = sin(pi * t) * (3 + sin(j + lo))
      lean = slant / length + .23 * sin(j + lo)
      dune = [(x + u * h, y + h * (lean * u + .4 * cos(1.5 * u))) for u in (-1.8, -.5, .25, 1)]
      m.line(dune, 2.4, pal.ridge_dark, .40, steps=3)
      m.line([(a, b + .42) for a, b in dune], 1.35, pal.peach, .56, steps=3)


def _mars_surface(w_slow: float, pal: ThemePalette, detail: str, sun: Sun) -> str:
  hero = detail == "hero"
  sa = radians(sun.angle)
  m = SphereSurface(
      w_slow,
      radius=RADIUS,
      ink=pal.ink,
      ejecta_core=pal.ejecta_core,
      axial_pitch_deg=16.0,
      sun_dir=(cos(sa), sin(sa)),
  )

  # Bright ochre dust highlands (Tharsis, Arabia Terra, Elysium)
  m.patch([(-124, 14), (-52, 34), (18, 22), (-14, 58), (-96, 54)], pal.peach, 0.54)
  m.patch([(18, 12), (76, 8), (82, 42), (32, 48), (6, 26)], pal.gold, 0.32)
  m.patch([(116, 12), (164, 14), (172, 46), (126, 54), (104, 34)], pal.peach, 0.46)
  m.patch([(-148, -16), (-98, -28), (-56, -8), (-88, 18), (-138, 10)], pal.lava_apron, 0.40)

  # Dark basaltic albedo provinces: Syrtis Major, Acidalia, Mare Erythraeum, Utopia, Solis Lacus, Mare Sirenum
  m.patch([(-48, 38), (-10, 56), (26, 48), (12, 28), (-34, 28)], pal.ridge_dark, 0.72)
  m.patch([(78, 2), (96, 28), (108, 24), (114, 8), (102, -14), (82, -6)], pal.ink, 0.66)
  m.patch([(-36, -12), (4, -18), (24, -8), (6, 2), (-28, 0)], pal.ridge_dark, 0.62)
  m.patch([(110, 42), (146, 56), (162, 44), (132, 36)], pal.ridge_dark, 0.52)
  m.patch([(-68, -16), (-50, -20), (-42, -10), (-58, -6)], pal.ink, 0.48)
  m.patch([(-168, -28), (-132, -32), (-106, -24), (-128, -18)], pal.ridge_dark, 0.54)
  if hero:
    _wind_fields(m, pal)

  # Hellas & Argyre Planitia multi-ring frost-dusted basins
  m.basin(132, -20, 12.2, pal.blush, pal.chalk, rings=(1.28, 1.62), opacity=0.54)
  m.basin(-42, -28, 8.2, pal.peach, pal.chalk_mauve, rings=(1.30,), opacity=0.46)

  # Valles Marineris sculpted terraced chasmata (Melas, Candor, Coprates, Hebes) + outflow channels
  canyon_deep = mix(pal.ridge_dark, pal.ink, 0.68)
  m.scarp([(-54, 6), (-28, 10), (-4, 8), (22, 14), (48, 12)], 11.0, pal.peach, canyon_deep, opacity=0.90)
  m.line([(-48, 5), (-26, 9), (-3, 7), (21, 13), (44, 11)], 4.0, pal.gold, 0.54)
  if hero:
    # Layered stepped canyon walls and asymmetric sunlit rim shelves (no zipper hatch marks).
    m.line([(-52, 8.8), (-26, 12.6), (-2, 10.6), (24, 16.4), (44, 14.0)], 4.6, pal.rust, 0.52, steps=4)
    m.line([(-46, 10.4), (-22, 14.0), (2, 12.0), (26, 17.6)], 2.2, pal.peach, 0.56, steps=4)
    m.line([(-50, 4.4), (-26, 8.0), (-4, 6.2), (20, 12.0), (42, 10.2)], 2.6, canyon_deep, 0.62, steps=4)
    for lo, la, span_d, slope, w_s in (
        (-42, 10.2, 14, 0.16, 3.4),
        (-19, 11.6, 16, -0.09, 4.0),
        (6, 12.8, 13, 0.24, 3.2),
        (24, 16.0, 11, -0.06, 2.8),
    ):
      shelf = [(lo + u * span_d, la + u * span_d * slope + 0.9 * sin(pi * u)) for u in (0.0, 0.35, 0.7, 1.0)]
      m.scarp(shelf, w_s, pal.gold, pal.ridge_dark, .62, steps=3)
    m.line([(-46, 8.2), (-22, 12.0), (2, 10.6), (26, 16.0)], 1.8, pal.blush_bright, 0.48, steps=4)
    # Tributary chasmata: Candor, Melas, Coprates, Hebes
    for seg in (
        [(-34, 11), (-28, 17), (-18, 18)],
        [(-16, 9), (-10, 14), (-2, 13)],
        [(6, 10), (14, 17), (24, 18)],
        [(-24, 5), (-18, 1), (-8, 2)],
    ):
      m.line(seg, 3.4, canyon_deep, 0.72, steps=4)
      m.line([(lo + 0.8, la - 0.5) for lo, la in seg], 1.2, pal.peach, 0.42, steps=4)
    # Outflow channels carving northward into Chryse/Acidalia (Kasei & Ares Valles)
    for seg in (
        [(-56, 14), (-44, 24), (-32, 34), (-22, 42)],
        [(36, 12), (40, 22), (32, 32), (24, 38)],
    ):
      m.line(seg, 2.8, canyon_deep, 0.50, steps=4)
      m.line([(lo + 1.0, la - 0.5) for lo, la in seg], 1.2, pal.peach, 0.44, steps=4)
    # Fractured western web of Noctis Labyrinthus
    for seg in (
        [(-68, 2), (-58, 5), (-52, 6)],
        [(-64, 10), (-56, 8), (-50, 12)],
        [(-60, -2), (-55, 4), (-59, 13)],
        [(-72, 6), (-62, 6), (-54, 3)],
    ):
      m.line(seg, 2.8, canyon_deep, 0.68, steps=4)

  # Olympus Mons, 3 Tharsis Montes & Elysium Mons shield volcanoes
  _draw_shield_volcano(m, -98, 24, 12.2, pal, hero, is_olympus=True)
  for lon, lat, r in ((-76, 8, 6.8), (-66, 18, 6.2), (-56, 28, 5.8)):
    _draw_shield_volcano(m, lon, lat, r, pal, hero)
  if hero:
    _draw_shield_volcano(m, 148, 25, 6.4, pal, hero)

  # True 3D rotating Planum Boreum & Planum Australe spiral polar ice caps
  m.patch(PLANUM_BOREUM, pal.frost, 0.94, steps=3)
  m.patch([(lo, 81.5 + 2.2 * cos(radians(lo * 3.0))) for lo in range(-180, 180, 24)], pal.blush_bright, 0.72, steps=3)
  m.patch(PLANUM_AUSTRALE, pal.frost, 0.90, steps=3)
  if hero:
    for idx in range(6):
      start_lo = -180.0 + idx * 60.0 + (8.0 if idx % 2 else -6.0)
      wid = 3.2 if idx % 2 == 0 else 2.1
      trough = [
          (start_lo + k * 21.0 + 3.8 * sin(k * 0.8), 72.8 + k * 3.25)
          for k in range(5)
      ]
      rim = [(lo + 1.2, la - 0.85) for lo, la in trough]
      m.line(trough, wid, pal.ridge_dark, 0.76, steps=4)
      m.line(rim, wid * 0.48, pal.blush_bright, 0.72, steps=4)
    # High-latitude frost-filled Korolev crater icon
    m.dab(-164, 68, 4.4, pal.frost, 0.86, rough=0.06)
    m._emit_chain_ribbon(m._cap_arc_chain(-164, 68, 4.8, 0.5, 2.5, n=12), 1.4, pal.ridge_dark, 0.62)

  # Varied weathered crater hierarchy (avoiding uniform olive-pit polka dots)
  dust_floor = mix(pal.ridge_dark, pal.ink, 0.36)
  for i, (lo, la, dr, tint_attr) in enumerate(HERO_CRATERS if hero else HERO_CRATERS[:4]):
    m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=dust_floor, central_peak=False, terraced=True, opacity=0.64)
    if hero:
      # Softened fractured outer lip and a band of fine wind-rippled material inside.
      lip_col = mix(pal.ridge_dark, pal.ink, 0.55)
      for offset, span in ((.2, 1.8), (2.4, .7), (3.7, 2)):
        edge = m._cap_arc_chain(lo, la, dr * 1.15, lo + offset, span, n=11, rough=.1)
        m._emit_chain_ribbon(edge, 2.0, lip_col, .48)
      for idx in range(2 + i % 3):
        y = la + .88 * idx - 1.5
        m.line([(lo - 3 + idx * .4, y + sin(lo)), (lo, y + .6), (lo + 2.5, y + cos(lo))],
               1.55, pal.peach, .46 - .08 * idx, steps=3)
  for lo, la, dr, tint_attr in (MED_CRATERS if hero else MED_CRATERS[:7]):
    m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=dust_floor, central_peak=False, opacity=0.56)
  if hero:
    for lo, la, dr, tlen in WIND_STREAK_CRATERS:
      for offset, width, tint in ((0, 6, pal.ink), (1.8, 2, pal.peach), (-1.4, 2.6, pal.ink)):
        tail = [(lo - tlen * t, la + offset - 2.6 * t - sin(t * pi)) for t in (.06, .35, .72, 1)]
        m.line(tail, width, tint, .68, steps=4)
      m.crater(lo, la, dr, pal.peach, floor_col=dust_floor, opacity=0.62)
    for lo, la, dr, tint_attr in MICRO_PITS:
      m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=dust_floor, opacity=0.44)

  return "".join(m.ink)


def _martian_dust_plumes(w_slow: float, pal: ThemePalette, detail: str, sun: Sun) -> str:
  """Calm drifting golden-ochre Martian dust fronts & shimmering twilight cirrus."""
  hero = detail == "hero"
  sa = radians(sun.angle)
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=16.0, sun_dir=(cos(sa), sin(sa)))
  plumes = (
      (-152, 24, 64, 12.5, 11.0, "peach", 0.30),
      (-48, -6, 72, 14.0, -12.0, "gold", 0.28),
      (36, 38, 58, 10.5, 9.5, "blush", 0.26),
      (118, -12, 54, 11.5, -9.0, "peach", 0.28),
      (162, 18, 46, 9.0, 7.5, "gold", 0.24),
  )
  for lo0, la0, span, wid, curve, col_attr, op in (plumes if hero else plumes[:2]):
    n = 12
    knots = []
    sh_knots = []
    mid_lo, mid_la = lo0 + 0.5 * span, la0 + 0.5 * curve
    mx, my, mz = m.project(mid_lo, mid_la)
    nl = (mx * cos(sa) * sun.lateral + my * sin(sa) * sun.lateral) / RADIUS + mz * sun.elevation
    sh_day = max(0.0, min(1.0, (nl + 0.05) / 0.35)) if mz >= 0.04 else 0.0
    _, east, north = m._tangent_basis(mid_lo, mid_la)
    re, rn = m._rot_vec(*east), m._rot_vec(*north)
    de = -(re[0] * cos(sa) + re[1] * sin(sa))
    dn = -(rn[0] * cos(sa) + rn[1] * sin(sa))
    dmag = hypot(de, dn) or 1.0
    clat = max(0.3, cos(radians(mid_la)))
    sh_dlo, sh_dla = 2.4 * (de / dmag) / clat, 2.4 * (dn / dmag)
    for j in range(n):
      u = j / (n - 1)
      lo = lo0 + span * u
      la = la0 + curve * sin(pi * u) + 3.2 * sin(u * 6.0 + lo0 * 0.04)
      knots.append((lo, la))
      sh_knots.append((lo + sh_dlo, la + sh_dla))
    if hero and sh_day > 0.02:
      m.line(sh_knots, wid * 1.10, pal.ridge_dark, op * 0.54 * sh_day, steps=4)
    m.line(knots, wid, getattr(pal, col_attr), op, steps=4)
    if hero:
      m.line([(lo + 1.8, la + 1.6) for lo, la in knots[1:-1]], wid * 0.42, pal.frost, op * 0.78, steps=4)
  if hero:
    for lo0, la0, span, wid, curve, col, op in (
        (-112, 54, 78, 4.2, 6.5, pal.frost, 0.28),
        (-12, 48, 66, 3.6, -5.0, pal.ice, 0.26),
        (92, 56, 70, 3.8, 5.5, pal.frost, 0.24),
        (-86, -18, 52, 3.2, 4.5, pal.ice, 0.20),
    ):
      cknots = [
          (lo0 + span * (j / 7.0), la0 + curve * sin(pi * (j / 7.0)))
          for j in range(8)
      ]
      m.line(cknots, wid, col, op, steps=4)
  return "".join(m.ink)


class MarsWallpaper(PlanetWallpaper):
  index = 4
  slug = "mars"
  stem = "4-mars"
  title = "Mars"
  status = "production"
  subtitle = "3D Valles Marineris, Olympus Mons, dual spiral polar caps & Phobos/Deimos"
  loop_frames = SYSTEM_FRAMES
  moon_frames = SYSTEM_FRAMES
  surface_frames = 3 * LOOP_FRAMES
  axial_tilt_deg = -14.0
  companion_count = len(MOONS)
  companion_order = (0, 1)
  stars = STARS

  orrery_radius = 14.0
  orrery_orbit_rx = 142.0
  orrery_orbit_ry = 59.0
  orrery_orbits_per_loop = 1
  orrery_phase_deg = 336.0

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
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    d_key = "hero" if hero else "orrery"
    w_slow = tau * f_slow / self.surface_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    rust_base = mix(palette.lava_apron, palette.rust, 0.35)
    fx, fy = subsolar_focus(sun, 76.0)
    inner += (
        f'<radialGradient id="{ids.i("mbase")}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="264">'
        f'<stop offset="0" stop-color="{rust_base}" stop-opacity=".94"/>'
        f'<stop offset=".60" stop-color="{palette.ridge_dark}" stop-opacity=".76"/>'
        f'<stop offset="1" stop-color="{palette.ink}" stop-opacity=".42"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("mbase"))
    )
    inner += _mars_surface(w_slow, palette, d_key, sun)
    inner += _martian_dust_plumes(w_slow, palette, d_key, sun)
    return p + inner + "</g>"

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
      moon_lights: list[str] | None = None,
  ) -> str:
    ids = SvgIds(id_prefix)
    w = tau * f_fast / FAST_FRAMES
    out = []
    for i, (x, y, r, a, ovec, cd, tint_attr, bc, rx, ry, tilt, gx, gy) in enumerate(MOONS):
      tint = getattr(palette, tint_attr)
      sc = 1.0 if anim is None else anim["sprites"][i]

      def _terrain(rot, idx=i, col=tint):
        m = SurfaceMap(rot, 0.74, radius=24, ink=palette.ink, ejecta_core=palette.ejecta_core)
        if idx == 0:  # Phobos: Stickney, ejecta streaks and parallel grooves.
          m.patch([(-22, -9), (-10, -20), (4, -19), (9, -14), (16, -13), (21, -6),
                   (13, -9), (5, -8), (-2, -11), (-13, -4)], col, .39)
          m.patch([(-19, 5), (-11, 7), (-4, 5), (5, 10), (15, 7), (18, 12),
                   (5, 17), (-6, 13), (-12, 14)], palette.ridge_dark, .37)
          m.line([(-15, 14), (-9, 11), (-3, 13), (3, 14), (12, 10)], 1.82, col, .69)
          for ang_deg, length, op in ((-28, 13.0, 0.44), (16, 15.0, 0.38), (58, 11.5, 0.36), (-68, 9.5, 0.34)):
            a_r = radians(ang_deg)
            m.line([
                (-9.5 + 5.8 * cos(a_r), -8.0 + 5.8 * sin(a_r)),
                (-9.5 + (5.8 + length) * cos(a_r), -8.0 + (5.8 + length) * sin(a_r)),
            ], 1.1, palette.blush_bright, op)
          for dy in (-3.2, 2.0, 6.8, 11.2):
            m.line([(-19, dy + 0.4), (-5, dy - 1.8), (10, dy + 2.2), (20, dy - 0.2)], 1.25, palette.ink, 0.72)
            m.line([(-18, dy - 0.5), (-5, dy - 2.6), (10, dy + 1.4), (19, dy - 1.0)], 0.58, palette.blush_bright, 0.54)
          m.dab(-9.5, -8.0, 7.6, col, 0.88, rough=0.07)
          m.dab(-8.8, -8.6, 6.0, mix(palette.ridge_dark, col, 0.38), 0.90, rough=0.06)
          m.dab(-8.3, -9.1, 4.4, palette.ink, 0.96, rough=0.06)
          m.line([(-15.5, -4.2), (-11.2, -1.2), (-5.8, -2.5)], 1.35, palette.blush_bright, 0.90)
          # Broken benches on the wall and a smaller pit inside Stickney.
          m.line([(-16, -9), (-13, -14.5), (-10, -15), (-4, -13)], 1.37, palette.ink, .88)
          m.line([(-16, -6), (-15, -10), (-12, -12)], 1.12, palette.ejecta_core, .92)
          m.line([(-13, -8), (-9, -5), (-6, -6), (-4, -9)], 1.68, col, .70)
          m.pit(-9, -10, 1.65, col)
          m.pit(-16, 10, 2.2, col)
          m.pit(15, -7, 2.4, col)
          m.pit(12, 11, 2.9, col)
          m.pit(4, -14, 1.9, col)
          for px, py in ((-19, -3), (-17, -1), (7, -13), (10, -12), (13, -11), (1, 16), (4, 16)):
            m.dab(px, py, .86, palette.ink, .82)
        else:  # Deimos: dust-mantled contour with Voltaire & Swift dust-apron streaks
          m.patch([(-17, -12), (-6, -18), (6, -16), (15, -12), (10, -9), (2, -8),
                   (-7, -10), (-19, -4)], col, .37)
          m.patch([(-21, 2), (-13, 6), (-10, 10), (-2, 11), (5, 15), (14, 13),
                   (7, 19), (-6, 17), (-16, 12)], palette.ridge_dark, .42)
          m.line([(-20, 4), (-14, 7), (-10, 11), (-2, 12), (3, 15)], 2.2, col, .76)
          m.line([(-11, -16), (-4, -15), (0, -12), (6, -11)], 1.4, palette.chalk, .72)
          m.line([(12, -10), (16, -6), (18, 1), (16, 6)], 2.6, col, .58)
          m.line([(15, -6), (17, -1), (16, 5)], .92, palette.blush_bright, .82)
          m.dab(10, -10, 6.4, palette.ridge_dark, .70, rough=.07)
          for x0, y0, x1, y1 in ((10, -10, -2, -14), (10, -10, 4, 2), (-11, 10, -2, 13)):
            m.line([(x0, y0), (x1, y1)], 1.4, palette.blush_bright, 0.36)
          m.dab(10, -10, 4.9, col, 0.84)
          m.dab(10.8, -10.8, 3.1, palette.ink, 0.92)
          m.line([(6, -8), (9, -6), (12.5, -7)], 1.0, palette.blush_bright, 0.84)
          m.dab(-11, 10, 3.3, col, 0.74)
          m.dab(-10, 9, 1.9, palette.ink, 0.88)
          m.line([(-15, 10), (-13, 13), (-9, 13), (-5, 11)], .96, palette.blush_bright, .79)
          m.pit(-13, -10, 1.72, col)
          m.pit(9, 11, 2.01, col)
          m.dab(6, 12, 1.14, palette.ink, .64)
          m.dab(2, -16, .86, palette.ink, .81)
        return "".join(m.ink)

      out.append(
          render_minor_stone(
              i, x, y, r, a, ovec, w, f_fast, palette, ids,
              contour_d=cd, tint=tint, blink_frame=bc,
              ground_strength=.43 if i == 0 else .48,
              rx_base=rx, ry_base=ry, tilt_deg=tilt,
              gaze_x=gx, gaze_y=gy, terrain_fn=_terrain,
              sc=sc, is_minor=True, illumination=moon_lights[i] if moon_lights else "",
          )
      )
    return "".join(out)

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
