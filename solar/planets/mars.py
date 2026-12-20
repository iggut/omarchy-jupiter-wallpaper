"""Mars — world-class rusty world with 3D Valles Marineris, Olympus Mons & Phobos/Deimos.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Continuous 360-degree 16 s eastward rotation via 3D unit-sphere
  ``SphereSurface`` with exact horizon clipping (zero chords or bowties).
- Rich terracotta/ochre/rust sunlit globe with dark basaltic albedo provinces
  (Syrtis Major, Acidalia Planitia, Mare Erythraeum, Utopia Planitia, Solis
  Lacus) and bright ochre dust highlands (Tharsis, Arabia Terra, Elysium).
- Multi-layered Valles Marineris canyon rift (shadow floor, sunlit north wall,
  branching Candor/Melas/Coprates/Hebes tributaries) + fractured Noctis Labyrinthus.
- Sculpted terraced Olympus Mons & 3 Tharsis Montes shield volcanoes with
  recessed calderas and curved feathered wispy orographic lee-wave clouds.
- True 3D rotating Planum Boreum polar ice cap with 3 spiral Chasma Boreale
  troughs + multi-ring frost-dusted Hellas & Argyre basins.
- Artisanal crescent-lit crater hierarchy: 6 hero terraced craters, 18 medium
  craters, and 26 micro-pits (no olive-pit polka dots).
- Sweeping Martian dust-storm eddies & high-altitude wispy cirrus fronts.
- Dark-ink grounded Phobos (sculpted Stickney Crater + grooves) and Deimos
  (Voltaire & Swift craters) with Totoro eyes.
"""

from __future__ import annotations

from math import cos, pi, radians, sin, tau
from pathlib import Path
from statistics import median
import subprocess as sp

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..svg import SvgIds, oval, render_cut_grad
from ..surface import SphereSurface, SurfaceMap, limb_shading_svg, render_minor_stone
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
        -18 + ((j * 31) % 82),
        1.4 + 0.9 * ((j * 5) % 5) / 4.0,
        "peach" if j % 2 == 0 else "chalk",
    )
    for j in range(26)
)

# True 3D Planum Boreum polar cap contour
PLANUM_BOREUM = [
    (lo, 74.5 + 3.6 * sin(radians(lo * 3.0)) + 2.0 * cos(radians(lo * 5.0)))
    for lo in range(-180, 180, 18)
]


def _draw_shield_volcano(
    m: SphereSurface,
    lon: float,
    lat: float,
    deg_r: float,
    pal: ThemePalette,
    detail: str,
    *,
    is_olympus: bool = False,
) -> None:
  """Weathered Martian shield volcano with radial lava-flow ridges, terraced caldera & billowing lee-wave veils."""
  _, _, cz = m.project(lon, lat)
  if cz < 0.04:
    return
  fade = min(1.0, (cz - 0.02) / 0.18)
  clat = max(0.3, cos(radians(lat)))
  flank_dark = mix(pal.ridge_dark, pal.rust, 0.42)
  flank_lit = mix(pal.lava_apron, pal.peach, 0.50)
  caldera_floor = mix(pal.ridge_dark, pal.ink, 0.58)
  # Organic weathered basal aureole shadow & dark-rust asymmetric shield flanks (no fried-egg rings)
  m.dab(lon - deg_r * 0.12, lat - deg_r * 0.10, deg_r * 1.18, pal.ink, 0.28 * fade, rough=0.14)
  m.dab(lon, lat, deg_r * 1.02, flank_dark, 0.62 * fade, rough=0.14)
  m.dab(lon + deg_r * 0.14, lat + deg_r * 0.11, deg_r * 0.72, flank_lit, 0.58 * fade, rough=0.13)
  if detail == "full":
    # 4 radial lava-flow ridge lines fanning outward down the weathered shield
    for ang_deg, w_scale, op in ((22, 1.0, 0.44), (118, 0.85, 0.36), (208, 1.05, 0.42), (304, 0.90, 0.38)):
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
      ridge_col = pal.gold if ang_deg in (22, 304) else pal.ridge_dark
      m.line(knots, (2.4 if is_olympus else 1.6) * w_scale, ridge_col, op * fade, steps=4)
    # Basal scarp cliff highlight facing upper-right Sun
    scarp_knots = [
        (lon + deg_r * 0.98 * cos(ang) / clat, lat + deg_r * 0.98 * sin(ang))
        for ang in (-0.35, 0.30, 0.95, 1.60)
    ]
    m.line(scarp_knots, 2.0 if is_olympus else 1.4, pal.gold, 0.54 * fade, steps=4)
  # Crescent-lit terraced summit caldera
  m.crater(
      lon + deg_r * 0.04,
      lat + deg_r * 0.02,
      max(1.8, deg_r * 0.30),
      pal.peach,
      floor_col=caldera_floor,
      central_peak=False,
      terraced=True,
      opacity=0.82 * fade,
  )
  if detail == "full":
    # Soft billowing multi-puff translucent frost/ice lee-wave cloud veils (no stiff wiggly worms)
    plume_len = 26.0 if is_olympus else 18.0
    puffs = (
        (0.18, 0.8, 3.6, 0.24, pal.frost),
        (0.38, 2.2, 5.2, 0.30, pal.frost),
        (0.60, 1.8, 4.4, 0.22, pal.ice),
        (0.82, 3.2, 3.8, 0.16, pal.frost),
        (0.98, 2.6, 2.8, 0.12, pal.ice),
    )
    for u, dy_off, pr, op, col in puffs:
      m.dab(lon + plume_len * u, lat + dy_off, pr * (1.0 if is_olympus else 0.78), col, op * fade, rough=0.16)
    veil_a = [(lon + 2.5 + plume_len * (j / 5.0), lat + 1.8 * sin(j * 0.9) + j * 0.45) for j in range(6)]
    m.line(veil_a, 4.4 if is_olympus else 3.2, pal.frost, 0.26 * fade, steps=4)
    veil_b = [(lon + 4.5 + plume_len * 0.85 * (j / 4.0), lat + 2.8 + 1.2 * cos(j * 1.1)) for j in range(5)]
    m.line(veil_b, 2.6 if is_olympus else 2.0, pal.ice, 0.22 * fade, steps=4)


def _mars_surface(w_slow: float, pal: ThemePalette, detail: str) -> str:
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=16.0)

  # Bright ochre dust highlands (Tharsis, Arabia Terra, Elysium)
  m.patch([(-124, 14), (-52, 34), (18, 22), (-14, 58), (-96, 54)], pal.peach, 0.50)
  m.patch([(18, 12), (76, 8), (82, 42), (32, 48), (6, 26)], pal.gold, 0.30)
  m.patch([(116, 12), (164, 14), (172, 46), (126, 54), (104, 34)], pal.peach, 0.44)
  m.patch([(-148, -16), (-98, -28), (-56, -8), (-88, 18), (-138, 10)], pal.lava_apron, 0.38)

  # Dark basaltic albedo provinces: Syrtis Major, Acidalia Planitia, Mare Erythraeum, Utopia, Solis Lacus
  m.patch([(-48, 38), (-10, 56), (26, 48), (12, 28), (-34, 28)], pal.ridge_dark, 0.72)        # Acidalia
  m.patch([(78, 2), (96, 28), (108, 24), (114, 8), (102, -14), (82, -6)], pal.ink, 0.66)     # Syrtis Major
  m.patch([(-36, -12), (4, -18), (24, -8), (6, 2), (-28, 0)], pal.ridge_dark, 0.62)          # Mare Erythraeum
  m.patch([(110, 42), (146, 56), (162, 44), (132, 36)], pal.ridge_dark, 0.50)                # Utopia
  m.patch([(-68, -16), (-50, -20), (-42, -10), (-58, -6)], pal.ink, 0.48)                    # Solis Lacus

  # Hellas & Argyre Planitia multi-ring frost-dusted basins
  m.basin(132, -20, 12.2, pal.blush, pal.chalk, rings=(1.28, 1.62), opacity=0.52)
  m.basin(-42, -28, 8.2, pal.peach, pal.chalk_mauve, rings=(1.30,), opacity=0.44)

  # Valles Marineris equatorial canyon rift + sunlit north wall + tributary fingers + Noctis Labyrinthus
  m.scarp([(-54, 6), (-28, 10), (-4, 8), (22, 14), (48, 12)], 10.5, pal.peach, pal.ink, opacity=0.90)
  m.line([(-48, 5), (-26, 9), (-3, 7), (21, 13), (44, 11)], 4.0, pal.gold, 0.54)
  if detail == "full":
    # Tributary chasmata: Candor, Melas, Coprates, Hebes
    for seg in (
        [(-34, 11), (-28, 17), (-18, 18)],
        [(-16, 9), (-10, 14), (-2, 13)],
        [(6, 10), (14, 17), (24, 18)],
        [(-24, 5), (-18, 1), (-8, 2)],
    ):
      m.line(seg, 3.6, pal.ink, 0.80, steps=4)
    # Fractured western web of Noctis Labyrinthus
    for seg in (
        [(-68, 2), (-58, 5), (-52, 6)],
        [(-64, 10), (-56, 8), (-50, 12)],
        [(-60, -2), (-55, 4), (-59, 13)],
        [(-72, 6), (-62, 6), (-54, 3)],
    ):
      m.line(seg, 2.8, pal.ink, 0.78, steps=4)

  # Olympus Mons & 3 aligned Tharsis Montes shield volcanoes
  _draw_shield_volcano(m, -98, 24, 12.0, pal, detail, is_olympus=True)
  for lon, lat, r in ((-76, 8, 6.8), (-66, 18, 6.2), (-56, 28, 5.8)):
    _draw_shield_volcano(m, lon, lat, r, pal, detail)

  # True 3D rotating Planum Boreum polar ice cap + 6 gracefully curving spiral Chasma Boreale troughs
  m.patch(PLANUM_BOREUM, pal.frost, 0.94, steps=3)
  m.patch([(lo, 81.5 + 2.2 * cos(radians(lo * 3.0))) for lo in range(-180, 180, 24)], pal.blush_bright, 0.72, steps=3)
  if detail == "full":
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

  # Multi-scale crescent-lit weathered dusty crater hierarchy
  dust_floor = mix(pal.ridge_dark, pal.ink, 0.36)
  for lo, la, dr, tint_attr in (HERO_CRATERS if detail == "full" else HERO_CRATERS[:4]):
    m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=dust_floor, central_peak=True, terraced=True, opacity=0.66)
  for lo, la, dr, tint_attr in (MED_CRATERS if detail == "full" else MED_CRATERS[:7]):
    m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=dust_floor, central_peak=(dr > 4.4), opacity=0.58)
  if detail == "full":
    for lo, la, dr, tint_attr in MICRO_PITS:
      m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=dust_floor, opacity=0.46)

  return "".join(m.ink)


def _martian_dust_plumes(w_slow: float, pal: ThemePalette, detail: str) -> str:
  """Calm drifting golden-ochre Martian dust fronts & shimmering twilight cirrus."""
  dw_slow = w_slow  # 1 rev / 48 s matching Mars's unhurried rotation
  m = SphereSurface(dw_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=16.0)
  plumes = (
      (-152, 24, 64, 12.5, 11.0, "peach", 0.30),
      (-48, -6, 72, 14.0, -12.0, "gold", 0.28),
      (36, 38, 58, 10.5, 9.5, "blush", 0.26),
      (118, -12, 54, 11.5, -9.0, "peach", 0.28),
      (162, 18, 46, 9.0, 7.5, "gold", 0.24),
  )
  for lo0, la0, span, wid, curve, col_attr, op in (plumes if detail == "full" else plumes[:2]):
    n = 12
    knots = []
    sh_knots = []
    for j in range(n):
      u = j / (n - 1)
      lo = lo0 + span * u
      la = la0 + curve * sin(pi * u) + 3.2 * sin(u * 6.0 + lo0 * 0.04)
      knots.append((lo, la))
      sh_knots.append((lo - 1.4, la - 2.1))
    if detail == "full":
      m.line(sh_knots, wid * 1.12, pal.ridge_dark, op * 0.56, steps=4)
    m.line(knots, wid, getattr(pal, col_attr), op, steps=4)
    if detail == "full":
      m.line([(lo + 1.8, la + 1.6) for lo, la in knots[1:-1]], wid * 0.42, pal.frost, op * 0.78, steps=4)
  if detail == "full":
    # Shimmering high-altitude twilight water-ice cirrus ribbons
    cirrus = (
        (-112, 54, 78, 4.2, 6.5, pal.frost, 0.28),
        (-12, 48, 66, 3.6, -5.0, pal.ice, 0.26),
        (92, 56, 70, 3.8, 5.5, pal.frost, 0.24),
        (-86, -18, 52, 3.2, 4.5, pal.ice, 0.20),
    )
    for lo0, la0, span, wid, curve, col, op in cirrus:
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
  subtitle = "3D Valles Marineris, Olympus Mons, rotating polar spiral & Phobos/Deimos"
  loop_frames = 3 * LOOP_FRAMES
  axial_tilt_deg = -14.0
  companion_count = len(MOONS)
  companion_order = (0, 1)
  stars = STARS

  orrery_radius = 14.0
  orrery_orbit_rx = 142.0
  orrery_orbit_ry = 59.0
  orrery_orbits_per_loop = 1
  orrery_phase_deg = 336.0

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
    rust_base = mix(palette.lava_apron, palette.rust, 0.35)
    inner += (
        f'<radialGradient id="{ids.i("mbase")}" gradientUnits="userSpaceOnUse" cx="56" cy="-84" r="260">'
        f'<stop offset="0" stop-color="{rust_base}" stop-opacity=".90"/>'
        f'<stop offset=".60" stop-color="{palette.ridge_dark}" stop-opacity=".72"/>'
        f'<stop offset="1" stop-color="{palette.ink}" stop-opacity=".38"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("mbase"))
    )
    inner += _mars_surface(w_slow, palette, detail)
    inner += _martian_dust_plumes(w_slow, palette, detail)
    if detail == "full":
      # Breathing salmon-gold atmospheric limb glow
      glow_op = _q(0.48 + 0.14 * sin(w_fast))
      limb_col = mix(palette.peach, palette.gold, 0.34)
      inner += (
          f'<circle r="{RADIUS - 2.5}" fill="none" stroke="{limb_col}" stroke-width="5.5" stroke-opacity="{_q(glow_op * 0.44)}"/>'
          f'<circle r="{RADIUS - 1.5}" fill="none" stroke="{palette.peach}" stroke-width="2.4" stroke-opacity="{glow_op}"/>'
      )
    inner += limb_shading_svg(RADIUS, palette, ids, "limb", max_op=0.68)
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
    out = []
    for i, (x, y, r, a, ovec, cd, tint_attr, bc, rx, ry, tilt, gx, gy) in enumerate(MOONS):
      tint = getattr(palette, tint_attr)
      sc = 1.0 if anim is None else anim["sprites"][i]

      def _terrain(rot, idx=i, col=tint):
        m = SurfaceMap(rot, 0.74, radius=24, ink=palette.ink, ejecta_core=palette.ejecta_core)
        if idx == 0:  # Phobos: Stickney crater terraces, ejecta streaks & crisp tidal groove bundles
          m.patch([(-22, -12), (-10, -21), (10, -20), (20, -8), (14, 10), (-12, 14)], col, 0.32)
          # Radiating Stickney ejecta streaks across upper hemisphere
          for ang_deg, length, op in ((-28, 13.0, 0.44), (16, 15.0, 0.38), (58, 11.5, 0.36), (-68, 9.5, 0.34)):
            a_r = radians(ang_deg)
            m.line([
                (-9.5 + 5.8 * cos(a_r), -8.0 + 5.8 * sin(a_r)),
                (-9.5 + (5.8 + length) * cos(a_r), -8.0 + (5.8 + length) * sin(a_r)),
            ], 1.1, palette.blush_bright, op)
          # Crisp tidal groove bundles (shadow floor + sunlit lip)
          for dy in (-3.2, 2.0, 6.8, 11.2):
            m.line([(-19, dy + 0.4), (-5, dy - 1.8), (10, dy + 2.2), (20, dy - 0.2)], 1.25, palette.ink, 0.72)
            m.line([(-18, dy - 0.5), (-5, dy - 2.6), (10, dy + 1.4), (19, dy - 1.0)], 0.58, palette.blush_bright, 0.54)
          # Terraced Stickney Crater
          m.dab(-9.5, -8.0, 7.6, col, 0.88, rough=0.07)
          m.dab(-8.8, -8.6, 6.0, mix(palette.ridge_dark, col, 0.38), 0.90, rough=0.06)
          m.dab(-8.3, -9.1, 4.4, palette.ink, 0.96, rough=0.06)
          m.line([(-15.5, -4.2), (-11.2, -1.2), (-5.8, -2.5)], 1.35, palette.blush_bright, 0.90)
          m.pit(12, 11, 2.9, col)
          m.pit(4, -14, 1.9, col)
        else:  # Deimos: dust-mantled dark-ink contour with Voltaire & Swift dust-apron streaks
          m.patch([(-18, -14), (-2, -21), (16, -15), (18, 4), (4, 12), (-16, 8)], col, 0.38)
          for x0, y0, x1, y1 in ((10, -10, -2, -14), (10, -10, 4, 2), (-11, 10, -2, 13)):
            m.line([(x0, y0), (x1, y1)], 1.4, palette.blush_bright, 0.36)
          m.dab(10, -10, 4.9, col, 0.84)
          m.dab(10.8, -10.8, 3.1, palette.ink, 0.92)
          m.line([(6, -8), (9, -6), (12.5, -7)], 1.0, palette.blush_bright, 0.84)
          m.dab(-11, 10, 3.3, col, 0.74)
          m.dab(-10, 9, 1.9, palette.ink, 0.88)
        return "".join(m.ink)

      out.append(
          render_minor_stone(
              i, x, y, r, a, ovec, w, f_fast, palette, ids,
              contour_d=cd, tint=tint, blink_frame=bc,
              rx_base=rx, ry_base=ry, tilt_deg=tilt,
              gaze_x=gx, gaze_y=gy, terrain_fn=_terrain,
              sc=sc, is_minor=True,
          )
      )
    return "".join(out)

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
        print(f"Mars {name} RGB change at frame {k} {step:.3f}, nearby median {nearby:.3f}")
        if not ((nearby > 0 and 0.75 <= step / nearby <= 1.25) or abs(step - nearby) <= abs_tol):
          raise ValueError(f"Mars {name} hesitates or jumps at frame {k} ({step:.3f} vs {nearby:.3f})")

    check_crop("Valles/Dust", "460:240:1690:1200", 460, 240)
    check_crop("Phobos", "160:160:1400:780", 160, 160)
