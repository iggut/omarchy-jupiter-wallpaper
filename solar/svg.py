"""Shared SVG primitives and medallion layout helpers matching Jupiter's style."""

from __future__ import annotations

from math import cos, sin
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from .theme import ThemePalette

CANVAS_W = 1920
CANVAS_H = 1080
OUT_W = 3840
OUT_H = 2160
MEDALLION_CX = 960
MEDALLION_CY = 540
MEDALLION_R = 308
PLANET_Y = 743


class SvgIds:
  """Scope SVG ``id`` and ``url(#...)`` references so planets compose cleanly."""

  def __init__(self, prefix: str = "") -> None:
    self.prefix = prefix

  def i(self, name: str) -> str:
    return f"{self.prefix}{name}"

  def url(self, name: str) -> str:
    return f"url(#{self.prefix}{name})"


def path(d: str, c: str, op: float = 1) -> str:
  op_a = f' fill-opacity="{op:.2f}"' if op != 1 else ""
  return f'<path fill="{c}"{op_a} d="{d}"/>'


def oval(x, y, r, h, c: str, op: float = 1) -> str:
  op_a = f' fill-opacity="{op:.2f}"' if op != 1 else ""
  return f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{h}" fill="{c}"{op_a}/>'


def grad(i: str, a: str, b: str, atr: str = "") -> str:
  return f'<linearGradient id="{i}" {atr}><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'


def group(t: str, s: str) -> str:
  return f'<g transform="{t}">{s}</g>'


def strokes(ds: str, c: str, w, op: float = 1, extra: str = "") -> str:
  if not ds:
    return ""
  op_a = f' stroke-opacity="{op:.2f}"' if op != 1 else ""
  ex = f" {extra}" if extra else ""
  return f'<path d="{ds}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"{op_a}{ex}/>'


def pts_d(pts) -> str:
  return "M" + " ".join([f"{x:.2f},{y:.2f}" for x, y in pts]) + "Z"


def contour(knots, closed: bool = False, steps: int = 7):
  """Cubic ink contour through unevenly spaced, hand-placed landmarks."""
  pts = []
  controls = (
      [knots[-1]] + knots + knots[:2]
      if closed
      else [knots[0]] + knots + [knots[-1]]
  )
  for a, b, c, d in zip(controls, controls[1:], controls[2:], controls[3:]):
    for k in range(steps):
      t = k / steps
      h = t * t * (3 - 2 * t)
      pts.append(
          tuple(
              y + h * (z - y) + 0.44 * t * (1 - t) * ((1 - t) * (z - x) - t * (u - y))
              for x, y, z, u in zip(a, b, c, d)
          )
      )
  if not closed:
    pts.append(knots[-1])
  return pts


def weather(x: float, y: float, scale: float) -> tuple[float, float]:
  """Fixed surface displacement so crossing faults and ejecta bend together."""
  return (
      x + scale * (0.32 * sin(0.8 * y + 0.29 * x) + 0.12 * sin(1.7 * y - 0.54 * x)),
      y + scale * (0.29 * sin(0.95 * x + 0.18 * y) + 0.13 * cos(1.8 * x - 0.7 * y)),
  )


def render_star(x: float, y: float, r: float, w: float, idx: int, fill: str, scale_mult: float = 1.0) -> str:
  if scale_mult <= 0:
    return ""
  s = r * (0.88 + 0.12 * cos(w + 2 * idx)) * scale_mult
  scale_str = f"{s}" if scale_mult == 1.0 else f"{s:.4f}"
  return group(
      f"translate({x} {y}) scale({scale_str})",
      path("M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3", fill),
  )


def render_shared_defs(palette: ThemePalette, ids: SvgIds) -> str:
  d = palette.ink
  return (
      grad(
          ids.i("sky"),
          palette.sky_start,
          palette.sky_end,
          'gradientUnits="userSpaceOnUse" x1="650" y1="850" x2="1270" y2="230"',
      )
      + grad(ids.i("eye"), palette.eye_grad_0, palette.eye_grad_1)
      + (
          f'<radialGradient id="{ids.i("eye_gal")}" cx=".66" cy=".30" r=".78">'
          f'<stop offset="0" stop-color="{palette.eye_sclera[0]}"/>'
          f'<stop offset=".45" stop-color="{palette.eye_sclera[1]}"/>'
          f'<stop offset=".82" stop-color="{palette.eye_sclera[2]}"/>'
          f'<stop offset="1" stop-color="{palette.eye_sclera[3]}"/>'
          "</radialGradient>"
      )
      + (
          f'<radialGradient id="{ids.i("shade")}" cx=".68" cy=".32" r=".78">'
          f'<stop offset=".42" stop-color="{d}" stop-opacity="0"/>'
          f'<stop offset="1" stop-color="{d}" stop-opacity=".82"/>'
          "</radialGradient>"
      )
  )


def render_cut_grad(palette: ThemePalette, ids: SvgIds) -> str:
  return grad(
      ids.i("cut"),
      palette.sky_start,
      palette.sky_end,
      'gradientUnits="userSpaceOnUse" x1="-362" y1="44" x2="345" y2="-477"',
  )


def render_medallion_frame(
    palette: ThemePalette,
    body_svg: str,
    companions_svg: str,
    stars_svg: str,
    *,
    extra_defs: str = "",
    planet_transform: str | None = None,
    disc_scale: float | None = None,
    medallion_content_svg: str | None = None,
    outer_bg_svg: str = "",
    inner_bg_svg: str = "",
    ids: SvgIds | None = None,
) -> bytes:
  """Wrap a planet body or full medallion scene in the canonical 4K Omarchy frame."""
  ids = ids or SvgIds()
  d = palette.ink
  s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{OUT_W}" height="{OUT_H}" viewBox="0 0 {CANVAS_W} {CANVAS_H}">'
  s += render_shared_defs(palette, ids)
  s += extra_defs
  s += f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{palette.void}"/>'
  s += outer_bg_svg
  s += inner_bg_svg

  if disc_scale is not None:
    if disc_scale <= 0:
      return (s + "</svg>").encode()
    s += f'<g transform="translate({MEDALLION_CX} {MEDALLION_CY}) scale({disc_scale:.4f}) translate({-MEDALLION_CX} {-MEDALLION_CY})">'

  s += f'<clipPath id="{ids.i("disc")}"><circle cx="{MEDALLION_CX}" cy="{MEDALLION_CY}" r="{MEDALLION_R}"/></clipPath>'
  s += f'<g clip-path="{ids.url("disc")}"><rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{ids.url("sky")}"/>'
  if medallion_content_svg is not None:
    s += medallion_content_svg
  else:
    pt = planet_transform or f"translate({MEDALLION_CX} {PLANET_Y}) rotate(-9)"
    s += group(pt, body_svg)
  s += "</g>"
  s += f'<circle cx="{MEDALLION_CX}" cy="{MEDALLION_CY}" r="{MEDALLION_R + 1}" stroke="{d}" stroke-width="4" fill="none"/>'
  s += companions_svg
  s += stars_svg

  if disc_scale is not None:
    s += "</g>"
  return (s + "</svg>").encode()
