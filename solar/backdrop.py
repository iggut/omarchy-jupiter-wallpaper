"""Concept B widescreen backdrops: paper-cut nebula curtains, astrolabe & live solar compass.

Geometric invariant: around the medallion center ``(960, 540)``, a strict
``palette.void`` moat separates the inner animated zone (``r <= 396`` SVG units)
from the static outer backdrop (``r >= 404`` SVG units). That lets solo loops
encode only the ``800x800`` SVG center (``1600x1600`` at 4K) and composite it
losslessly over a cached 4K outer backdrop plate in both FFmpeg and the live
camera shader.
"""

from __future__ import annotations

from math import cos, hypot, pi, radians, sin, tau
from random import Random
from typing import TYPE_CHECKING

from .base import FAST_FRAMES
from .geometry import ROLL_DEG
from .intro import clamp
from .svg import (
    CANVAS_H,
    CANVAS_W,
    MEDALLION_CX,
    MEDALLION_CY,
    OUT_H,
    OUT_W,
    SvgIds,
    contour,
    group,
    oval,
    path,
    pts_d,
    render_star,
    strokes,
)
from .theme import mix

if TYPE_CHECKING:
  from .base import PlanetWallpaper
  from .theme import ThemePalette

INNER_ASTRO_MAX_R = 396.0
OUTER_ASTRO_MIN_R = 404.0


def _planet_tints(slug: str, p: ThemePalette) -> tuple[str, str, str]:
  """Return semantic (tint_a, tint_b, accent) tokens derived purely from ThemePalette."""
  if slug == "mercury":
    return p.peach, p.sun_mid, p.sun_outer
  if slug == "venus":
    return p.gold, p.peach, p.sun_mid
  if slug == "earth":
    return p.ice, p.mint, p.green
  if slug == "mars":
    return p.rust, p.peach, p.lava_apron
  if slug == "jupiter":
    return p.peach, p.rose, p.gold
  if slug == "saturn":
    return p.gold, p.blush_bright, p.peach
  if slug == "uranus":
    return p.ice, p.mint, p.periwinkle
  if slug == "neptune":
    return p.blue, p.periwinkle, p.ice
  return p.sky_start, p.sky_end, p.rim_light


def _ellipse_arc_d(rx: float, ry: float, start_deg: float, end_deg: float, steps: int = 44) -> str:
  """Return an open SVG polyline path along an ellipse centered at (0, 0)."""
  pts = []
  for j in range(steps + 1):
    a = radians(start_deg + (end_deg - start_deg) * (j / steps))
    pts.append(f"{rx * cos(a):.2f},{ry * sin(a):.2f}")
  return "M" + " ".join(pts)


def _paper_wave_svg(
    knots: list[tuple[float, float]],
    fill: str,
    edge_hi: str,
    edge_hi_op: float,
    edge_sh: str,
    edge_sh_op: float,
    *,
    bottom: bool,
) -> str:
  """Render one smooth layered paper-cut nebula curtain across the 16:9 canvas."""
  curve = contour(knots, closed=False, steps=16)
  edge_d = "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in curve)
  if bottom:
    poly = curve + [(CANVAS_W + 40, CANVAS_H + 40), (-40, CANVAS_H + 40)]
    shadow_passes = (
        (-7.0, 20.0, edge_sh_op * 0.24),
        (-4.5, 11.0, edge_sh_op * 0.44),
        (-2.0, 4.5, edge_sh_op * 0.70),
    )
  else:
    poly = [(-40, -40), (CANVAS_W + 40, -40)] + list(reversed(curve))
    shadow_passes = (
        (8.0, 20.0, edge_sh_op * 0.24),
        (5.5, 11.0, edge_sh_op * 0.44),
        (2.5, 4.5, edge_sh_op * 0.70),
    )
  sh_svg = "".join(
      strokes("M" + " ".join(f"{x:.1f},{y + dy:.1f}" for x, y in curve), edge_sh, sw, op)
      for dy, sw, op in shadow_passes
  )
  return sh_svg + path(pts_d(poly), fill) + strokes(edge_d, edge_hi, 1.55, edge_hi_op)


def render_outer_backdrop(
    planet: PlanetWallpaper,
    p: ThemePalette,
    *,
    anim: dict | None = None,
    ids: SvgIds | None = None,
) -> str:
  """Render all static outer widescreen art strictly outside ``r >= 404`` around (960, 540)."""
  del ids  # No <defs> needed in the outer backdrop layer.
  _, _, accent = _planet_tints(planet.slug, p)
  is_dark = p.mode == "dark"
  astro = p.sky_start if is_dark else p.ink
  astro_hi = p.cut_highlight if is_dark else p.cut_shadow
  paper = astro_hi
  cx, cy = MEDALLION_CX, MEDALLION_CY

  if is_dark:
    w_top_far = mix(p.void, p.cut_shadow, 0.25)
    w_top_near = mix(p.void, p.sky_start, 0.14)
    w_bot_far = mix(p.void, p.cut_shadow, 0.35)
    w_bot_near = mix(p.void, mix(p.cut_shadow, accent, 0.24), 0.44)
    edge_hi = p.sky_end
    edge_sh = p.ink
    hi_op = 0.20
    sh_op = 0.32
  else:
    w_top_far = mix(p.void, p.sky_start, 0.11)
    w_top_near = mix(p.void, p.sky_end, 0.19)
    w_bot_far = mix(p.void, p.sky_start, 0.17)
    w_bot_near = mix(p.void, mix(p.sky_start, accent, 0.22), 0.24)
    edge_hi = p.cut_shadow
    edge_sh = p.ink
    hi_op = 0.16
    sh_op = 0.09

  # Four sculptural S-curving paper-cut curtains bowed cleanly outside r >= 404.
  top_waves = (
      _paper_wave_svg(
          [(-40, 415), (210, 290), (470, 235), (720, 128), (960, 108), (1240, 114), (1560, 56), (1960, 38)],
          w_top_far, edge_hi, hi_op * 0.85, edge_sh, sh_op * 0.72, bottom=False,
      )
      + _paper_wave_svg(
          [(-40, 225), (240, 132), (560, 134), (910, 48), (1280, 58), (1610, 14), (1960, -18)],
          w_top_near, edge_hi, hi_op, edge_sh, sh_op * 0.85, bottom=False,
      )
  )
  bot_waves = (
      _paper_wave_svg(
          [(-40, 1030), (310, 962), (660, 962), (960, 966), (1280, 932), (1560, 775), (1780, 668), (1960, 615)],
          w_bot_far, edge_hi, hi_op * 0.85, edge_sh, sh_op * 0.78, bottom=True,
      )
      + _paper_wave_svg(
          [(-40, 1096), (340, 1036), (740, 1038), (1140, 1002), (1510, 922), (1780, 835), (1960, 795)],
          w_bot_near, edge_hi, hi_op, edge_sh, sh_op * 0.88, bottom=True,
      )
  )

  if anim is not None:
    curtains = float(anim.get("curtains", 1.0))
    dy_top = -(1.0 - curtains) * 440.0
    dy_bot = (1.0 - curtains) * 440.0
    curtain_svg = group(f"translate(0 {dy_top:.2f})", top_waves) + group(f"translate(0 {dy_bot:.2f})", bot_waves)
  else:
    curtain_svg = top_waves + bot_waves

  # Wide -16° ecliptic orbital wing arcs (all points strictly r >= 425 > 404).
  ecliptic_parts = [
      strokes(_ellipse_arc_d(820, 290, -66, 66), astro, 1.15, 0.23 if is_dark else 0.19),
      strokes(_ellipse_arc_d(820, 290, 114, 246), astro, 1.15, 0.23 if is_dark else 0.19),
      strokes(_ellipse_arc_d(860, 315, -68, 68), astro_hi, 0.9, 0.14 if is_dark else 0.12, 'stroke-dasharray="14 22"'),
      strokes(_ellipse_arc_d(860, 315, 112, 248), astro_hi, 0.9, 0.14 if is_dark else 0.12, 'stroke-dasharray="14 22"'),
      f'<line x1="-900" y1="0" x2="-412" y2="0" stroke="{astro}" stroke-width="0.85" stroke-opacity="{0.17 if is_dark else 0.14}"/>',
      f'<line x1="412" y1="0" x2="900" y2="0" stroke="{astro}" stroke-width="0.85" stroke-opacity="{0.17 if is_dark else 0.14}"/>',
  ]
  for end_deg in (-66, 66, 114, 246):
    a = radians(end_deg)
    ecliptic_parts.append(
        f'<circle cx="{820 * cos(a):.2f}" cy="{290 * sin(a):.2f}" r="2.0" '
        f'fill="{astro}" fill-opacity="{0.36 if is_dark else 0.28}"/>'
    )
  for ex in (-820, 820):
    ecliptic_parts.append(render_star(ex, 0, 5.2, 0.0, 0, astro_hi, scale_mult=1.0))
  for ang_deg in (-38, 142):
    a = radians(ang_deg)
    ecliptic_parts.append(
        f'<circle cx="{820 * cos(a):.1f}" cy="{290 * sin(a):.1f}" r="3.2" '
        f'fill="{p.void}" stroke="{astro}" stroke-width="1.1" stroke-opacity="0.34"/>'
    )
  outer_art = [group(f"translate({cx} {cy}) rotate({ROLL_DEG})", "".join(ecliptic_parts))]

  # Outer broken hairline astrolabe ring (r = 448) with 4 cardinal diamond node anchors.
  r_outer = 448.0
  for start_deg, span_deg in ((22, 54), (112, 54), (202, 54), (292, 54)):
    a1, a2 = radians(start_deg), radians(start_deg + span_deg)
    x1, y1 = cx + r_outer * cos(a1), cy + r_outer * sin(a1)
    x2, y2 = cx + r_outer * cos(a2), cy + r_outer * sin(a2)
    outer_art.append(
        f'<path d="M{x1:.2f} {y1:.2f} A{r_outer:.0f} {r_outer:.0f} 0 0 1 {x2:.2f} {y2:.2f}" '
        f'fill="none" stroke="{astro}" stroke-width="0.95" stroke-opacity="{0.22 if is_dark else 0.18}"/>'
    )
  for node_deg in (10, 100, 190, 280):
    a = radians(node_deg)
    outer_art.append(render_star(cx + r_outer * cos(a), cy + r_outer * sin(a), 4.4, 0.0, 0, astro_hi, scale_mult=1.0))

  # Deterministic outer starfield strictly outside r >= 415.
  rng = Random(2041 + planet.index * 53)
  placed = 0
  while placed < 150:
    x = rng.uniform(32, CANVAS_W - 32)
    y = rng.uniform(32, CANVAS_H - 32)
    if hypot(x - cx, y - cy) < 415.0:
      continue
    color = (p.sky_start, paper, p.sky_end, p.ink)[placed % 4]
    r = rng.uniform(0.65, 1.9)
    op = rng.uniform(0.28, 0.78) if is_dark else rng.uniform(0.24, 0.56)
    outer_art.append(oval(f"{x:.1f}", f"{y:.1f}", f"{r:.1f}", f"{r:.1f}", color, op))
    placed += 1

  # Two balanced constellation hairline threads on the left and right wings.
  left_const = [(164, 272), (274, 214), (386, 278), (456, 178)]
  right_const = [(1458, 862), (1560, 774), (1688, 818), (1774, 718)]
  for pts in (left_const, right_const):
    d = "M" + " ".join(f"{x},{y}" for x, y in pts)
    outer_art.append(strokes(d, astro, 0.9, 0.22 if is_dark else 0.18))
    for i, (x, y) in enumerate(pts):
      outer_art.append(render_star(x, y, 5.4 if i in (1, 2) else 4.0, 0.0, i, paper, scale_mult=1.0))

  extras = (
      (124, 786, 7.6), (266, 866, 4.2), (412, 688, 6.2), (1522, 214, 7.8),
      (1676, 304, 4.8), (1792, 168, 5.4), (166, 514, 5.0), (1754, 498, 5.6),
  )
  for i, (x, y, r) in enumerate(extras):
    col = (p.sky_start, paper, p.sky_end)[i % 3] if is_dark else (p.cut_shadow, p.ink, p.sky_start)[i % 3]
    outer_art.append(render_star(x, y, r, 0.0, i, col, scale_mult=1.0))

  outer_svg = "".join(outer_art)
  if anim is not None:
    astro_t = float(anim.get("astro", 1.0))
    if astro_t <= 0.0:
      outer_svg = ""
    else:
      sc = 0.94 + 0.06 * astro_t
      outer_svg = (
          f'<g opacity="{clamp(astro_t):.4f}" '
          f'transform="translate({cx} {cy}) scale({sc:.4f}) translate({-cx} {-cy})">'
          f"{outer_svg}</g>"
      )
  return curtain_svg + outer_svg


def render_outer_backdrop_svg(planet: PlanetWallpaper, p: ThemePalette) -> bytes:
  """Return a standalone 4K SVG document containing only ``void`` + outer backdrop."""
  body = render_outer_backdrop(planet, p)
  svg = (
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{OUT_W}" height="{OUT_H}" '
      f'viewBox="0 0 {CANVAS_W} {CANVAS_H}">'
      f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{p.void}"/>'
      f"{body}</svg>"
  )
  return svg.encode("utf-8")


def render_inner_astrolabe(
    planet: PlanetWallpaper,
    p: ThemePalette,
    screen_sun_deg: float,
    f_fast: float,
    *,
    anim: dict | None = None,
    ids: SvgIds | None = None,
) -> str:
  """Render the medallion halo, shadow, inner astrolabe ring & live solar compass (``r <= 396``)."""
  ids = ids or SvgIds("bg_")
  _, _, accent = _planet_tints(planet.slug, p)
  is_dark = p.mode == "dark"
  astro = p.sky_start if is_dark else p.ink
  astro_hi = p.cut_highlight if is_dark else p.cut_shadow
  cx, cy = MEDALLION_CX, MEDALLION_CY

  # Medallion backlight halo (r = 394 < 396) + soft offset paper-cut drop shadow.
  halo_id = ids.i("med_halo")
  drop_id = ids.i("med_drop")
  defs = (
      f'<radialGradient id="{halo_id}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="394">'
      f'<stop offset=".70" stop-color="{mix(p.sky_start, accent, 0.35)}" stop-opacity="{0.27 if is_dark else 0.18}"/>'
      f'<stop offset=".86" stop-color="{mix(p.sky_end, accent, 0.20)}" stop-opacity="{0.11 if is_dark else 0.08}"/>'
      f'<stop offset="1" stop-color="{p.void}" stop-opacity="0"/>'
      "</radialGradient>"
      f'<radialGradient id="{drop_id}" gradientUnits="userSpaceOnUse" cx="{cx + 5}" cy="{cy + 9}" r="342">'
      f'<stop offset=".80" stop-color="{p.ink}" stop-opacity="{0.42 if is_dark else 0.20}"/>'
      f'<stop offset=".86" stop-color="{p.ink}" stop-opacity="{0.26 if is_dark else 0.12}"/>'
      f'<stop offset=".91" stop-color="{p.ink}" stop-opacity="{0.13 if is_dark else 0.06}"/>'
      f'<stop offset=".96" stop-color="{p.ink}" stop-opacity="{0.04 if is_dark else 0.02}"/>'
      f'<stop offset="1" stop-color="{p.ink}" stop-opacity="0"/>'
      "</radialGradient>"
  )
  disc_backing = (
      oval(cx, cy, 394, 394, f"url(#{halo_id})")
      + oval(cx + 5, cy + 9, 342, 342, f"url(#{drop_id})")
  )
  if anim is not None:
    disc_s = max(0.0, float(anim.get("disc", 1.0)))
    if disc_s <= 0.0:
      disc_backing = ""
    else:
      disc_backing = group(f"translate({cx} {cy}) scale({disc_s:.4f}) translate({-cx} {-cy})", disc_backing)

  # Inner hairline astrolabe ring (r = 356), fine bevel ring (r = 326), ticks, and axial pins.
  r_inner = 356.0
  ring_parts = [
      f'<circle cx="{cx}" cy="{cy}" r="{r_inner:.0f}" fill="none" stroke="{astro}" '
      f'stroke-width="1.15" stroke-opacity="{0.29 if is_dark else 0.24}"/>',
      f'<circle cx="{cx}" cy="{cy}" r="326" fill="none" stroke="{astro_hi}" '
      f'stroke-width="0.7" stroke-opacity="{0.16 if is_dark else 0.12}" stroke-dasharray="4 10"/>',
  ]
  for base in (-130, 50):
    for deg in range(base, base + 81, 5):
      rel = deg - base
      t_len = 13.0 if rel % 40 == 0 else (8.5 if rel % 15 == 0 else 4.5)
      sw = 1.2 if rel % 40 == 0 else 0.8
      op = 0.44 if rel % 40 == 0 else (0.30 if rel % 15 == 0 else 0.19)
      a = radians(deg)
      x1, y1 = cx + r_inner * cos(a), cy + r_inner * sin(a)
      x2, y2 = cx + (r_inner + t_len) * cos(a), cy + (r_inner + t_len) * sin(a)
      ring_parts.append(
          f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
          f'stroke="{astro}" stroke-width="{sw}" stroke-opacity="{op}"/>'
      )

  display_tilt = 82.0 if planet.slug == "uranus" else planet.axial_tilt_deg
  for pole_deg in (display_tilt - 90.0, display_tilt + 90.0):
    a = radians(pole_deg)
    x1, y1 = cx + 318.0 * cos(a), cy + 318.0 * sin(a)
    x2, y2 = cx + 378.0 * cos(a), cy + 378.0 * sin(a)
    tx, ty = cx + 381.0 * cos(a), cy + 381.0 * sin(a)
    ring_parts.append(
        f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
        f'stroke="{astro_hi}" stroke-width="1.0" stroke-opacity="{0.42 if is_dark else 0.34}"/>'
        f'<circle cx="{tx:.2f}" cy="{ty:.2f}" r="3.0" fill="none" '
        f'stroke="{astro_hi}" stroke-width="1.05" stroke-opacity="{0.52 if is_dark else 0.42}"/>'
    )

  inner_ring_svg = "".join(ring_parts)
  if anim is not None:
    astro_t = float(anim.get("astro", 1.0))
    if astro_t <= 0.0:
      inner_ring_svg = ""
    else:
      sc = 0.88 + 0.12 * astro_t
      inner_ring_svg = (
          f'<g opacity="{clamp(astro_t):.4f}" '
          f'transform="translate({cx} {cy}) scale({sc:.4f}) translate({-cx} {-cy})">'
          f"{inner_ring_svg}</g>"
      )

  # Live solar compass synced strictly to screen_sun_deg (r <= 356 + 28 = 384 < 396).
  sun_rad = radians(screen_sun_deg)
  s_a1, s_a2 = sun_rad - radians(36.0), sun_rad + radians(36.0)
  sx1, sy1 = cx + r_inner * cos(s_a1), cy + r_inner * sin(s_a1)
  sx2, sy2 = cx + r_inner * cos(s_a2), cy + r_inner * sin(s_a2)
  sun_arc_d = f"M{sx1:.2f} {sy1:.2f} A{r_inner:.0f} {r_inner:.0f} 0 0 1 {sx2:.2f} {sy2:.2f}"
  sun_col = p.sun_mid if is_dark else p.sun_outer
  px1, py1 = cx + 320.0 * cos(sun_rad), cy + 320.0 * sin(sun_rad)
  px2, py2 = cx + 340.0 * cos(sun_rad), cy + 340.0 * sin(sun_rad)
  bx, by = cx + r_inner * cos(sun_rad), cy + r_inner * sin(sun_rad)
  badge_halo = ids.i("sun_badge")
  shimmer = 0.95 + 0.05 * cos(tau * f_fast / FAST_FRAMES)

  defs += (
      f'<radialGradient id="{badge_halo}" gradientUnits="userSpaceOnUse" cx="{bx:.2f}" cy="{by:.2f}" r="28">'
      f'<stop offset="0" stop-color="{p.sun_mid}" stop-opacity="{0.54 if is_dark else 0.36}"/>'
      f'<stop offset=".55" stop-color="{p.sun_outer}" stop-opacity="{0.18 if is_dark else 0.14}"/>'
      f'<stop offset="1" stop-color="{p.sun_outer}" stop-opacity="0"/>'
      "</radialGradient>"
  )
  core_stroke = "" if is_dark else f' stroke="{p.ink}" stroke-width="1.2"'
  anti_rad = sun_rad + pi
  ux, uy = cx + r_inner * cos(anti_rad), cy + r_inner * sin(anti_rad)

  compass_svg = (
      f'<path d="{sun_arc_d}" fill="none" stroke="{sun_col}" stroke-width="7.0" stroke-linecap="round" stroke-opacity="{0.22 if is_dark else 0.24}"/>'
      f'<path d="{sun_arc_d}" fill="none" stroke="{p.sun_core if is_dark else p.sun_outer}" stroke-width="2.4" stroke-linecap="round" stroke-opacity="0.88"/>'
      f'<line x1="{px1:.2f}" y1="{py1:.2f}" x2="{px2:.2f}" y2="{py2:.2f}" '
      f'stroke="{p.sun_core if is_dark else p.ink}" stroke-width="1.35" stroke-opacity="0.72"/>'
      + oval(f"{bx:.2f}", f"{by:.2f}", 28, 28, f"url(#{badge_halo})")
      + render_star(bx, by, 10.5 * shimmer, 0.0, 0, p.sun_mid if is_dark else p.sun_outer, 1.0)
      + group(
          f"translate({bx:.2f} {by:.2f}) rotate(45) scale({6.4 * shimmer:.4f})",
          path("M0 -1.25 Q.12 -.12 1 0 Q.12 .12 0 1.25 Q-.12 .12 -1 0 Q-.12 -.12 0 -1.25", p.sun_core if is_dark else p.sun_outer),
      )
      + f'<circle cx="{bx:.2f}" cy="{by:.2f}" r="4.8" fill="{p.sun_core}"{core_stroke}/>'
      + f'<circle cx="{ux:.2f}" cy="{uy:.2f}" r="5.2" fill="{p.void}" stroke="{astro_hi}" stroke-width="1.35" stroke-opacity="{0.65 if is_dark else 0.55}"/>'
      + f'<circle cx="{ux:.2f}" cy="{uy:.2f}" r="1.8" fill="{accent}" fill-opacity="0.55"/>'
  )
  if anim is not None:
    comp_t = float(anim.get("compass", 1.0))
    if comp_t <= 0.0:
      compass_svg = ""
    else:
      compass_svg = f'<g opacity="{clamp(comp_t):.4f}">{compass_svg}</g>'

  return defs + disc_backing + inner_ring_svg + compass_svg
