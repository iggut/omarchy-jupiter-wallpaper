"""Projected ring material shared by the planet portraits and the orrery."""

from __future__ import annotations

from math import pi
from typing import NamedTuple

from .lighting import Sun, ring_edges, ring_shadow_filter
from .orbits import RING_WIDTH
from .svg import SvgIds, path, strokes
from .theme import ThemePalette


class Band(NamedTuple):
  inner: float
  outer: float
  shadow: float
  pigment: str
  opacity: float
  widening: float = 0.

  @property
  def caster(self):
    return self.inner, self.outer, self.shadow, self.widening


def _arc(right: float, left: float, ratio: float, front: bool, reverse: bool) -> str:
  r = (right + left) / 2
  x, end = (-left, right) if reverse else (right, -left)
  return f"{x:g} 0A{r:g} {r*ratio:g} 0 0 {int(front != reverse)} {end:g} 0"


def edge(band: Band, fraction: float, ratio: float, front: bool, reverse: bool = False) -> str:
  """Follow a fixed fraction of a band all the way between its two ansae."""
  def radius(a):
    ri, ro = ring_edges(band.inner, band.outer, a, band.widening)
    return ri + fraction*(ro-ri)

  # An ellipse offset by half the difference at the ansae matches the
  # cosine widening of Epsilon to within 0.02 local units at every angle.
  return _arc(radius(0.), radius(pi), ratio, front, reverse)


def section(band: Band, ratio: float, front: bool, lo: float = 0., hi: float = 1.) -> str:
  return ("M" + edge(band, hi, ratio, front) + "L"
          + edge(band, lo, ratio, front, reverse=True) + "Z")


def stripe(lo: float, hi: float, ratio: float, front: bool) -> str:
  return "M" + _arc(hi, hi, ratio, front, False) + "L" + _arc(lo, lo, ratio, front, True) + "Z"


def ring_half(
    bands: tuple[Band, ...], ratio: float, front: bool, pal: ThemePalette, ids: SvgIds,
    shadow_d: str, scale: float, *, bounds, blur: float, grooves: str, glints: str, fringe: str = "",
) -> str:
  """Light the material, leaving the gaps transparent even across the penumbra."""
  side = SvgIds(ids.prefix + ("front_ring_" if front else "back_ring_"))
  shapes = [section(b, ratio, front) for b in bands]
  base = "".join(path(d, getattr(pal, b.pigment), b.opacity) for b, d in zip(bands, shapes))
  # Clip the ink and the moving glints to the same tracks. The diffuse dust
  # has low optical depth and gets no sharp print or reflective strokes.
  solid = "".join(d for b, d in zip(bands, shapes) if b.shadow >= .1)
  clip = side.url("material")
  pitch = 2.8 / scale
  defs = (
      f'<clipPath id="{side.i("material")}"><path d="{solid}"/></clipPath>'
      f'<pattern id="{side.i("halftone")}" patternUnits="userSpaceOnUse" width="4" height="4" '
      f'patternTransform="scale({pitch/4:.6f})"><g fill="{pal.ink}">'
      '<circle cx="1" cy="1" r=".69"/><circle cx="3" cy="3" r=".69"/></g></pattern>'
  )
  # Scattered light catches the near arc. A cooler wash lets the far arc
  # recede. The bolder dots follow the moving shadow boundary on both arcs.
  tone = pal.sun_core if front else pal.slate_2
  dots = side.url("halftone")
  x, y, width, height = bounds
  plane = f"M{x} {y}h{width}v{height}h{-width}Z"
  ink = path(plane, tone, .09 if front else .14) + path(plane, dots, .09)
  mask = flt = ""
  if shadow_d:
    lighting, filter_id, mask_id = ring_shadow_filter(shadow_d, pal, side, bounds=bounds, blur_std=blur)
    defs += lighting
    flt = f' filter="url(#{filter_id})"'
    mask = f' mask="url(#{mask_id})"'
    ink += (f'<use href="#{side.i("rsh_mpath")}" fill="none" stroke="{dots}" stroke-width="{4*blur}" '
            'stroke-linecap="round" stroke-linejoin="round" stroke-opacity=".24"/>')
  border = strokes("M" + edge(bands[-1], 1, ratio, front), pal.ink, round(RING_WIDTH / scale, 6), .68)
  return (f'<defs>{defs}</defs>' + border + f'<g{flt}>' + base + fringe
          + f'<g clip-path="{clip}">{grooves}{ink}</g></g>'
          + (f'<g clip-path="{clip}"{mask}>{glints}</g>' if glints else ""))


def dust_rings(
    bands: tuple[Band, ...], ratio: float, sun: Sun, pal: ThemePalette, ids: SvgIds,
    screen_scale: float, *, main: Band, accents: tuple[str, str] = ("", ""),
    fade: tuple[tuple[float, float], ...] = (),
) -> tuple[str, str]:
  """Translucent equatorial dust. The planet blocks scattered light, leaving
  the gaps and the artwork behind it visible in the shadow.
  """
  reach = max(b.outer for b in bands) + 12
  h = round(reach*ratio + 12)
  bounds = f'x="{-reach}" y="{-h}" width="{2*reach}" height="{2*h}"'
  umbra = sun.ring_umbra_d(ratio, 1., max_r=reach, steps=96)
  # These thin rings scatter much more light toward the observer when
  # backlit. Exaggerate visibility at all phases for the illustration.
  scatter = (.5 - .5*sun.elevation)**2
  strength = .70 + .30*scatter
  profile, light = "", "white"
  if fade:
    # Falloff is radial in the ring plane, including the edges of the halo.
    light = ids.url("dust_fade")
    stops = "".join(f'<stop offset="{r/reach:.5f}" stop-color="white" stop-opacity="{opacity}"/>'
                    for r, opacity in fade)
    profile = (f'<radialGradient id="{ids.i("dust_fade")}" gradientUnits="userSpaceOnUse" '
               f'cx="0" cy="0" r="{reach}" gradientTransform="scale(1 {ratio})">{stops}</radialGradient>')
  defs = (
      f'<defs>{profile}'
      f'<filter id="{ids.i("dust_blur")}" filterUnits="userSpaceOnUse" {bounds}>'
      '<feGaussianBlur stdDeviation="3"/></filter>'
      f'<mask id="{ids.i("dust_shadow")}" maskUnits="userSpaceOnUse" {bounds}>'
      f'<rect {bounds} fill="{light}"/>'
      f'<path d="{umbra}" fill="black" fill-opacity=".84" filter="{ids.url("dust_blur")}"/></mask>'
      f'<pattern id="{ids.i("dust_halftone")}" patternUnits="userSpaceOnUse" width="4" height="4" '
      f'patternTransform="scale({.70/screen_scale:.6f})"><g fill="{pal.ink}">'
      '<circle cx="1" cy="1" r=".65"/><circle cx="3" cy="3" r=".65"/></g></pattern></defs>'
  )

  def half(front):
    side = ids.i("dust_front" if front else "dust_back")
    # Fine printed grain on the main band only. No solid silhouette edge.
    art = "".join(path(section(b, ratio, front), getattr(pal, b.pigment), b.opacity) for b in bands)
    art += path(section(main, ratio, front), ids.url("dust_halftone"), .15)
    art += accents[front]
    return (f'<g id="{side}" opacity="{strength:.4f}" mask="{ids.url("dust_shadow")}">'
            + art + '</g>')

  return defs + half(False), half(True)
