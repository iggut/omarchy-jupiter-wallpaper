"""Sweeping stardust, astrolabe and live solar compass for the eight planet portraits.

Geometric invariant: around the medallion center ``(960, 540)``, a strict
``palette.void`` moat separates the inner animated zone (``r <= 396`` SVG units)
from the moving outer backdrop (``r >= 404`` SVG units). The live camera
can composite the compact portrait over the flowing gas at any loop phase.
"""

from __future__ import annotations

from functools import lru_cache
from math import cos, degrees, hypot, pi, radians, sin, tau
from random import Random
from typing import TYPE_CHECKING

from .base import FAST_FRAMES
from .geometry import ROLL_DEG
from .intro import clamp, ease
from .nebula import FLOW_FRAMES, current, gas_bank, ink_flecks
from .sky import dust_screen, orbit_screen, orbit_stroke, pinprick, star_field
from .svg import (
    CANVAS_H,
    CANVAS_W,
    MEDALLION_CX,
    MEDALLION_CY,
    MEDALLION_R,
    OUT_H,
    OUT_W,
    SvgIds,
    grad,
    group,
    oval,
    path,
    wind,
)
from .theme import mix

if TYPE_CHECKING:
  from .base import PlanetWallpaper
  from .theme import ThemePalette

INNER_ASTRO_MAX_R = 396.0
OUTER_ASTRO_MIN_R = 404.0
DIAL_R = 356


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


def _luminance(hex_col: str) -> float:
  h = hex_col.lstrip("#")
  r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _dust_arms(planet: PlanetWallpaper, p: ThemePalette, ids: SvgIds, reveal: float,
               frame: float = 0, *, atlas: bool = False) -> str:
  """Wrap the overview’s gas clouds around the two flanks of the compass."""
  if reveal <= 0:
    return ""
  a, b, accent = _planet_tints(planet.slug, p)
  dark = p.mode == "dark"
  paper = p.cut_highlight if dark else p.cut_shadow
  # Full ink makes the translucent folds too heavy on light skies.
  shadow = p.ink if dark else mix(p.ink, p.void, .62)
  sky_a, sky_b = mix(p.sky_start, a, .28), mix(p.sky_end, b, .30)
  if not dark:
    sky_a, sky_b = mix(sky_a, p.ink, .13), mix(sky_b, p.ink, .11)
  defs = dust_screen(p, ids) + orbit_screen(p, ids)

  def wake(rx, ry, start, span, width, color, strength):
    def ellipse(angle, offset):
      return (rx + offset) * cos(angle), (ry + offset) * sin(angle)

    return orbit_stroke(ellipse, radians(start), radians(span), width, color, strength, ids.url("orbit_screen"))

  out, tracks = [], []
  for side in (-1, 1):
    name = "wind_l" if side < 0 else "wind_r"
    wash = ids.url(name)
    accent_id = f"acc_{'l' if side < 0 else 'r'}"
    accent_url = ids.url(accent_id)
    defs += grad(
        ids.i(name), sky_a, sky_b,
        f'gradientUnits="userSpaceOnUse" x1="{-650*side}" y1="{150*side}" '
        f'x2="{650*side}" y2="{-180*side}"',
    )
    defs += grad(
        ids.i(accent_id), sky_a, accent,
        f'gradientUnits="userSpaceOnUse" x1="{380*side}" y1="{-220*side}" '
        f'x2="{820*side}" y2="{180*side}"',
    )
    seed = planet.index * 1.17 + side * 0.65
    lift = 18.0 * sin(seed)
    reach = 26.0 * cos(seed * 1.3)
    flare = 10.0 * sin(seed * 1.9 + 0.5)
    tuck = 12.0 * cos(planet.index * 0.85)
    angle_var = 4.2 * sin(planet.index * 1.1)
    tilt = round(angle_var * .65, 2) if abs(angle_var) >= .01 else 0.
    flow = current(frame, arm_angle=ROLL_DEG + tilt + (180 if side < 0 else 0))

    filament = name + "_filament"
    halo = name + "_glow"
    defs += grad(ids.i(filament), mix(a, p.ice, .42), mix(b, p.cut_highlight, .55),
                 'gradientUnits="userSpaceOnUse" x1="510" y1="-200" x2="730" y2="280"')
    glow = mix(sky_a if side < 0 else sky_b, accent, .33)
    defs += (f'<radialGradient id="{ids.i(halo)}"><stop offset="0" stop-color="{glow}"/>'
             f'<stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient>')

    def brush(knots, opacity, phase, delay=0., color=wash):
      return wind(knots, color, opacity, seed + phase, reveal=clamp((reveal - delay) / (1 - delay)),
                  screen=ids.url("dust_screen"), light=p.cut_highlight, fold_shadow=shadow, steps=23, project=flow)

    # Work in distance along the arm and distance across it. Offset the
    # turbulence per flank so opposing banks have different scallops.
    offset = 118*sin(seed*1.4)

    def bend(u, v):
      angle = (u - offset) / 510
      c = cos(angle)
      x, y = (660 + .6*reach + v)*c, (424 + .24*v*c + .36*lift)*sin(angle)
      return flow(x, y) if flow else (x, y)

    def cloud(knots, opacity, phase, delay, color=wash, rim=.18, reverse=False):
      line = [(u + offset, v, width) for u, v, width in knots]
      strength = opacity if color == p.void else opacity * (.74 if dark else .81)
      return gas_bank(line, color, strength, seed + phase, (reveal-delay)/(1-delay),
                      p.void, ids.url("dust_screen"), ids.url(filament), project=bend, shadow=shadow,
                      reverse=reverse, shade=.18, rim=.88*rim)

    art = (
        oval(650, 0, 220, 306, ids.url(halo), .10*ease(reveal/.7))
        + brush([(18, -452 - tuck*.2, 0), (242, -432, 12), (476, -342 + lift*.5, 22),
                 (684 + reach*.4, -198 + lift*.6, 28 + flare*.4), (814 + reach*.4, -36, 22),
                 (832 + reach*.3, 124, 12), (748, 258, 0)], .16, 1.)
        + brush([(772, -104, 0), (842 + reach*.2, 24, 13), (828, 154, 18), (724, 278, 20),
                 (532, 378, 14), (290, 434, 7), (36, 458, 0)], .19, 6., .12)
        # A translucent outer veil and a bright, irregular spine.
        + cloud([(-678, 62, 0), (-488, 74, 55), (-322, 22, 90), (-167, 44, 101),
                 (2, 36, 123), (169, 5, 116), (324, 60, 65), (491, 3, 72),
                 (664, 8, 0)], .26, 1., .02)
        + cloud([(-551, -58, 0), (-386, -38, 59), (-226, -54, 83), (-50, -32, 96),
                 (112, -45, 102), (292, 10, 87), (441, -15, 47), (629, -55, 0)],
                .33, 3., .09, reverse=True)
        + cloud([(-514, 53, 0), (-336, 18, 45), (-211, -34, 65), (-67, -32, 60),
                 (54, 9, 48), (210, -23, 61), (390, -48, 26), (532, -120, 0)],
                .45, 5., .13, rim=.25)
        + cloud([(-495, 99, 0), (-352, 89, 19), (-240, 45, 31), (-105, 79, 34),
                 (85, 83, 40), (239, 51, 28), (420, -9, 0)], .34, 4., .10, accent_url)
        + cloud([(-420, -122, 0), (-257, -118, 22), (-30, -78, 33), (106, -66, 34),
                 (254, -104, 22), (381, -74, 0)], .30, 7., .17, accent_url, reverse=True)
        # Ragged dust lanes and sparse ink clusters sit well out from the dial.
        + cloud([(-488, -10, 0), (-315, 6, 26), (-177, 35, 21), (-22, 44, 28),
                 (151, 24, 0)], .41, 6., .21, p.void, rim=.28)
        + cloud([(-72, -144, 0), (60, -91, 27), (158, -73, 21), (313, -45, 32),
                 (463, 38, 0)], .38, 8., .22, p.void, rim=.29, reverse=True)
        + ink_flecks(-163 + offset, 33, seed, p.void, .54*ease((reveal-.53)/.4), project=bend)
        + ink_flecks(234 + offset, -48, seed + 4, p.void, .43*ease((reveal-.61)/.35), project=bend)
        + brush([(342, -364 + tuck*.25, 0), (538, -276 + lift*.5, 4.5),
                 (694 + reach*.3, -140 + lift*.45, 7), (772 + reach*.2, 18, 0)],
                .25, .8 + planet.index*.5, .24, accent)
        + brush([(705, -64, 0), (682, 145, 5), (563, 288, 7),
                 (325, 389, 5), (124, 441, 0)], .24 if dark else .16, 1.9, .28, p.cut_highlight)
    )
    trails = (
        wake(876, 405, -96 + angle_var, 164, 1.05, paper, .15)
        + wake(846, 354, -72 + angle_var * 0.6, 138, 1.2, paper, .21)
        + wake(764, 308, -68, 132, 1.0, paper, .16)
        + wake(702, 254, -56, 110, 1.2, p.ink if dark else p.cut_shadow, .23)
        + wake(846, 354, -36 + angle_var * 0.4, 42, 2.8, paper, .31)
        + wake(764, 308, 22, 36, 2.0, wash, .33)
    )
    transform = f"scale({side})" + (f" rotate({tilt:.2f})" if tilt else "")
    lines = f'<g opacity="{ease((reveal-.15)/.85):.4f}">{trails}</g>'
    if atlas:
      tracks.append(group(transform, lines))
    out.append(group(transform, art if atlas else art + lines))
  pose = f"translate({MEDALLION_CX} {MEDALLION_CY}) rotate({ROLL_DEG})"
  body = defs + group(pose, "".join(out))
  if atlas:
    body += group(f"translate({CANVAS_W} 0)", group(pose, "".join(tracks)))
  return body


@lru_cache(maxsize=16)
def _outer_stars(planet: PlanetWallpaper, p: ThemePalette, prefix: str) -> str:
  rng = Random(2041 + planet.index * 53)
  stars = []
  while len(stars) < 200:
    x, y = rng.uniform(32, CANVAS_W - 32), rng.uniform(32, CANVAS_H - 32)
    if hypot(x - MEDALLION_CX, y - MEDALLION_CY) < 418:
      continue
    r = rng.uniform(.55, 2.05)
    stars.append(pinprick(x, y, r, rng.uniform(.35, .89), len(stars), p))
  anchors = (
      (134, 433, 11), (172, 401, 4), (298, 271, 6), (411, 177, 9), (455, 209, 4),
      (612, 107, 5), (87, 886, 5), (263, 936, 11), (306, 905, 4), (423, 732, 6),
      (1218, 93, 5), (1570, 157, 11), (1618, 177, 5), (1816, 312, 6),
      (1766, 613, 12), (1727, 646, 4), (1543, 807, 8), (1398, 956, 5), (1843, 925, 6),
  )
  return "".join(stars) + star_field(anchors, p, SvgIds(prefix), 0., bright=len(anchors))


@lru_cache(maxsize=16)
def _outer_plate(planet: PlanetWallpaper, p: ThemePalette, prefix: str, frame: float) -> str:
  return _dust_arms(planet, p, SvgIds(prefix), 1., frame) + _outer_stars(planet, p, prefix)


def render_outer_backdrop(
    planet: PlanetWallpaper,
    p: ThemePalette,
    *,
    anim: dict | None = None,
    ids: SvgIds | None = None,
    frame: float = 0,
) -> str:
  """Keep the brushwork outside the live portrait, including the incoming stroke tips."""
  ids = ids or SvgIds("bg_")
  if anim is None or anim["dust"] >= 1:
    return _outer_plate(planet, p, ids.prefix, frame % FLOW_FRAMES)
  dust = anim["dust"]
  return (_dust_arms(planet, p, ids, dust, frame)
          + f'<g opacity="{ease(dust*1.8):.4f}">{_outer_stars(planet, p, ids.prefix)}</g>')


def render_outer_backdrop_svg(planet: PlanetWallpaper, p: ThemePalette, frame: float = 0, *, atlas=False) -> bytes:
  """Draw the outer sky, optionally separating the fixed transparent layer for the live shader."""
  panels = 2 if atlas else 1
  if atlas:
    body = _dust_arms(planet, p, SvgIds("bg_"), 1., atlas=True)
    body += group(f"translate({CANVAS_W} 0)", _outer_stars(planet, p, "bg_"))
  else:
    body = render_outer_backdrop(planet, p, frame=frame)
  svg = (
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{OUT_W*panels}" height="{OUT_H}" '
      f'viewBox="0 0 {CANVAS_W*panels} {CANVAS_H}">'
      f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{p.void}"/>'
      f"{body}</svg>"
  )
  return svg.encode("utf-8")


def _dial_point(angle: float, radius: float) -> tuple[float, float]:
  return MEDALLION_CX + radius * cos(angle), MEDALLION_CY + radius * sin(angle)


def _bevel(radius: float, angle: float, width: float, color: str, opacity: float) -> str:
  """A crescent between a circle and a slightly raised half ellipse.

  Move the edge with the light while leaving the printed dots fixed on the
  paper. Split each half at its apex to avoid rounding errors on 180° arcs.
  """
  def point(a, r):
    x, y = _dial_point(a, r)
    return f"{x:.3f} {y:.3f}"

  start = point(angle - pi / 2, radius)
  end = point(angle + pi / 2, radius)
  outer = f"A{radius + width} {radius} {degrees(angle):.4f} 0 1 "
  inner = f"A{radius} {radius} 0 0 0 "
  return path(f"M{start} {outer}{point(angle, radius + width)} {outer}{end} "
              f"{inner}{point(angle, radius)} {inner}{start}Z", color, opacity)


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
  sun_rad = radians(screen_sun_deg)
  anti_rad = sun_rad + pi
  screen = ids.url("frame_screen")

  # Medallion backlight halo (r = 394 < 396) + soft offset paper-cut drop shadow.
  halo_id = ids.i("med_halo")
  drop_id = ids.i("med_drop")
  defs = (
      f'<pattern id="{ids.i("frame_screen")}" patternUnits="userSpaceOnUse" '
      f'width="6" height="6" patternTransform="rotate(12)" fill="{astro}">'
      '<circle cx="1.5" cy="1.5" r=".86"/><circle cx="4.5" cy="4.5" r=".86"/>'
      '</pattern>'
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
      + _bevel(MEDALLION_R + 3, anti_rad, 10, p.ink, .24 if is_dark else .07)
      + _bevel(MEDALLION_R + 4, anti_rad, 10, screen, .16 if is_dark else .12)
      + _bevel(MEDALLION_R + 3, sun_rad, 4.5, mix(astro_hi, accent, .32), .10)
      + _bevel(MEDALLION_R + 3, sun_rad, 1.35, p.cut_highlight if is_dark else p.void, .24)
  )
  if anim is not None:
    disc_backing = f'<g opacity="{anim["sky"]:.5f}">{disc_backing}</g>'

  # Inner hairline astrolabe ring (r = 356), fine bevel ring (r = 326), ticks, and axial pins.
  ring_parts = [
      _bevel(DIAL_R, anti_rad, 4.5, screen, .12),
      _bevel(DIAL_R - 2, sun_rad, 1.3, astro_hi, .09),
      f'<circle cx="{cx}" cy="{cy}" r="{DIAL_R}" fill="none" stroke="{astro}" '
      f'stroke-width="1" stroke-opacity="{.21 if is_dark else .16}"/>',
      f'<circle cx="{cx}" cy="{cy}" r="326" fill="none" stroke="{astro_hi}" '
      f'stroke-width="1.35" stroke-opacity=".13" stroke-linecap="round" stroke-dasharray=".1 6.3"/>',
  ]
  for base in (-130, 50):
    for deg in range(base, base + 81, 5):
      rel = deg - base
      major = rel % 40 == 0
      t_len = 13.0 if major else (8.5 if rel % 15 == 0 else 4.5)
      half = 1.3 if major else .78
      tick = path(f"M0 {-half} L{t_len} 0 L0 {half}Z", astro, .32 if major else .21)
      if major:
        tick += path(f"M0 0 L{t_len} 0 L0 .95Z", astro_hi, .19)
      ring_parts.append(group(f"translate({cx} {cy}) rotate({deg}) translate({DIAL_R} 0)", tick))

  display_tilt = 82.0 if planet.slug == "uranus" else planet.axial_tilt_deg
  for pole_deg in (display_tilt - 90.0, display_tilt + 90.0):
    a = radians(pole_deg)
    x1, y1 = _dial_point(a, 318)
    x2, y2 = _dial_point(a, 378)
    tx, ty = _dial_point(a, 381)
    hx, hy = tx + .9 * cos(sun_rad), ty + .9 * sin(sun_rad)
    ring_parts.append(
        f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
        f'stroke="{astro_hi}" stroke-width="1" stroke-opacity=".26"/>'
        f'<circle cx="{tx:.2f}" cy="{ty:.2f}" r="3.0" fill="{p.void}" '
        f'stroke="{astro_hi}" stroke-width="1" stroke-opacity=".34"/>'
        f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="1.1" fill="{astro}" fill-opacity=".28"/>'
    )

  inner_ring_svg = "".join(ring_parts)
  if anim is not None:
    inner_ring_svg = f'<g opacity="{anim["astro"]:.5f}">{inner_ring_svg}</g>'

  reveal = 1. if anim is None else anim["compass"]
  return defs + disc_backing + inner_ring_svg + _solar_compass(p, ids, accent, sun_rad, f_fast, reveal)


def _solar_compass(
    p: ThemePalette, ids: SvgIds, accent: str, sun_rad: float, f_fast: float, reveal: float,
) -> str:
  """Keep the arc centered on the projected Sun through the entire pullback."""
  if reveal <= 0:
    return ""
  is_dark = p.mode == "dark"
  astro_hi = p.cut_highlight if is_dark else p.cut_shadow
  half_span = radians(36) * reveal
  sun_outer_vis = p.sun_outer
  if not is_dark and abs(_luminance(p.sun_outer) - _luminance(p.void)) < 90.0:
    sun_outer_vis = mix(p.sun_outer, p.ink, .42)
  ray = p.sun_mid if is_dark else sun_outer_vis
  gleam = mix(p.sun_core, ray, .24) if is_dark else mix(ray, p.ink, .26)
  bx, by = _dial_point(sun_rad, DIAL_R)
  ux, uy = _dial_point(sun_rad + pi, DIAL_R)
  shimmer = .95 + .05 * cos(tau * f_fast / FAST_FRAMES)
  halo = (
      f'<radialGradient id="{ids.i("sun_badge")}">'
      f'<stop stop-color="{ray}" stop-opacity=".34"/>'
      f'<stop offset=".50" stop-color="{sun_outer_vis}" stop-opacity=".10"/>'
      f'<stop offset="1" stop-color="{sun_outer_vis}" stop-opacity="0"/>'
      '</radialGradient>'
  )

  def dial(angle, offset):
    return _dial_point(angle, DIAL_R + offset)

  # The same tapered pen as the orbit trails, with a small faceted sun at
  # its midpoint. Only the rays pulse, keeping the bearing easy to follow.
  compass_svg = (
      orbit_stroke(dial, sun_rad - half_span, 2 * half_span, 1.6, gleam, .40, ids.url("frame_screen"))
      + group(f"translate({MEDALLION_CX} {MEDALLION_CY}) rotate({degrees(sun_rad):.5f})",
              path("M320 0 L340 -1.1 L337 0 L340 1.1Z", gleam, .45))
      + oval(f"{bx:.2f}", f"{by:.2f}", 25, 25, ids.url("sun_badge"))
      + group(f"translate({bx:.2f} {by:.2f}) scale({shimmer:.4f})",
              path("M0 -13 Q1 -1 10 0 Q1 1 0 13 Q-1 1 -10 0 Q-1 -1 0 -13Z", gleam, .68)
              + path("M-5 -5 L0 -2 L5 -5 L2 0 L5 5 L0 2 L-5 5 L-2 0Z", ray, .46))
      + f'<circle cx="{bx:.2f}" cy="{by:.2f}" r="4.8" fill="{ray}" fill-opacity=".76" '
        f'stroke="{gleam}" stroke-width=".8" stroke-opacity=".58"/>'
      + group(f"translate({bx:.2f} {by:.2f})",
              path("M-4 0 Q-2 -6 3 -2 L0 1 L-3 2Z", p.sun_core, .82)
              + path("M-3 2 L0 1 L4 0 Q3 5 -3 2Z", sun_outer_vis, .54))
      + f'<circle cx="{ux:.2f}" cy="{uy:.2f}" r="5.2" fill="{p.void}" '
        f'stroke="{astro_hi}" stroke-width="1" stroke-opacity=".36"/>'
      + f'<circle cx="{ux:.2f}" cy="{uy:.2f}" r="1.8" fill="{accent}" fill-opacity=".38"/>'
  )
  if reveal < .5:
    compass_svg = f'<g opacity="{ease(2 * reveal):.5f}">{compass_svg}</g>'
  return halo + compass_svg
