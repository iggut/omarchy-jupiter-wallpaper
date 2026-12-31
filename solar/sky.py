"""Theme-aware marks for the distant sky, shared by both compositions."""

from __future__ import annotations

from collections.abc import Callable
from itertools import batched
from math import ceil, cos, pi, sin

from .svg import SvgIds, path
from .theme import ThemePalette, mix


def dust_screen(p: ThemePalette, ids: SvgIds) -> str:
  """A light wash with staggered ink dots, in the brush's coordinate system."""
  return (
      f'<pattern id="{ids.i("dust_screen")}" patternUnits="userSpaceOnUse" width="6" height="6" '
      f'patternTransform="rotate(12)"><g fill="{p.ink}">'
      '<rect width="6" height="6" fill-opacity=".14"/>'
      '<circle cx="1.5" cy="1.5" r=".76"/><circle cx="4.5" cy="4.5" r=".76"/>'
      '</g></pattern>'
  )


def orbit_screen(p: ThemePalette, ids: SvgIds) -> str:
  """Keep the small dots still as a wake passes through the printed sky."""
  return (
      f'<pattern id="{ids.i("orbit_screen")}" patternUnits="userSpaceOnUse" '
      f'width="5" height="5" patternTransform="rotate(18)" fill="{p.ink}">'
      '<circle cx="1.25" cy="1.25" r=".8"/><circle cx="3.75" cy="3.75" r=".8"/>'
      '</pattern>'
  )


def orbit_stroke(
    project: Callable[[float, float], tuple[float, float]], start: float, span: float,
    width: float, color: str, strength: float, screen: str,
) -> str:
  """A tapered hairline with a light inner edge and a screened outer edge.

  Project each bank from its own radius so the pen foreshortens with the orbit.
  The same pen follows the elliptical arcs through the portrait surrounds.
  """
  if span <= 0:
    return ""
  steps = max(3, ceil(span / .21))
  samples = []
  for i in range(2 * steps + 1):
    u = i / (2 * steps)
    pressure = sin(pi * u) ** .72 * min(1., span / .15)
    samples.append((start + span * u, pressure))

  def ribbon(inner, outer, pigment, opacity):
    # Fit quadratics through each midpoint. This keeps even the longest
    # hairlines smooth without tessellating three dense polygons per track.
    x, y = project(start, 0.)
    d = [f"M{x:.2f},{y:.2f}Q"]
    for offset, points in ((outer, samples[1:]), (inner, samples[-2::-1])):
      edge = (project(a, offset * h) for a, h in points)
      for (mx, my), (ex, ey) in batched(edge, 2):
        d.append(f"{2*mx-(x+ex)/2:.2f},{2*my-(y+ey)/2:.2f} {ex:.2f},{ey:.2f}")
        x, y = ex, ey
    return path(" ".join(d) + "Z", pigment, opacity)

  return (
      ribbon(.45 * width, width + 3.2, screen, strength * .75)
      + ribbon(-.8 * width, .85 * width, color, strength * .54)
      + ribbon(-.8 * width, -.13 * width, color, strength * .72)
  )


def pinprick(x: float, y: float, radius: float, strength: float, index: int, p: ThemePalette) -> str:
  """Separate the far specks from the nearer points with a soft shoulder."""
  paper = p.cut_highlight if p.mode == "dark" else p.cut_shadow
  color = (p.sky_start, paper, p.sky_end, p.ink)[index % 4]
  # Reserve the crisp core for the nearest layer. Keep the same sky positions
  # in every frame, including while the camera pulls back.
  r = radius * (.66 if radius < 1.45 else .84)
  center = f'cx="{x:.1f}" cy="{y:.1f}"'
  if radius < 1.8:
    return f'<circle {center} r="{r:.1f}" fill="{color}" fill-opacity="{strength*.81:.2f}"/>'
  return (f'<circle {center} r="{r*2.2:.1f}" fill="{color}" fill-opacity=".07"/>'
          f'<circle {center} r="{r:.1f}" fill="{color}" fill-opacity="{strength:.2f}"/>')


def star_field(
    anchors: tuple[tuple[float, float, float], ...], p: ThemePalette, ids: SvgIds,
    phase: float, scales: list[float] | None = None, *, bright: int = 0,
) -> str:
  """Layer a soft aureole, four tapered rays and a small faceted core.

  Stars on the light medallion and the inner orrery are ink silhouettes.
  Only the brighter stars on the outer sky get secondary diffraction rays.
  """
  dark = p.mode == "dark"
  paper = p.cut_highlight if dark else p.cut_shadow
  colors = (mix(p.sky_start, p.ice, .33), paper, mix(p.sky_end, p.gold, .25))
  # Applying opacity to each paint avoids a full-canvas compositing layer per star.
  rays = "M0-1.3Q.08-.13 1 0Q.11.06 0 1.27Q-.08.12-1 0Q-.11-.07 0-1.3Z"
  halo, glint = ids.i("halo"), ids.i("glint")
  art = [f'<defs><path id="{glint}" d="{rays}"/>']
  if bright:
    art.append(
        f'<radialGradient id="{halo}"><stop stop-color="{paper}" stop-opacity=".42"/>'
        f'<stop offset=".29" stop-color="{p.sky_start}" stop-opacity=".14"/>'
        f'<stop offset="1" stop-color="{p.sky_end}" stop-opacity="0"/></radialGradient>'
    )
  art.append('</defs>')
  for i, (x, y, radius) in enumerate(anchors):
    reveal = 1 if scales is None else scales[i]
    if reveal <= 0:
      continue
    size = radius * reveal * (.87 + .085*cos(phase + 2*i))
    ink = i >= bright
    pigment = p.ink if ink else colors[i % 3]
    core = p.cut_highlight if ink or dark else p.void
    art.append(f'<g transform="translate({x} {y}) scale({size:.5f})" fill="{pigment}">')
    if not ink:
      glow = min(1., radius / 11)
      art.append(f'<circle r="2.45" fill="url(#{halo})" fill-opacity="{glow:.2f}"/>')
      if radius >= 8:
        art.append(f'<use href="#{glint}" transform="rotate(43) scale(.74)" fill-opacity=".35"/>')
    art.append(f'<use href="#{glint}" fill-opacity=".88"/>')
    art.append(f'<path d="M0-.86 .14 0 0 .43-.12 0Z" fill="{core}" fill-opacity=".68"/>')
    art.append(f'<circle r=".115" fill="{core}"/></g>')
  return "".join(art)
