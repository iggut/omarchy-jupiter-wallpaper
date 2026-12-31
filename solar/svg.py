"""Shared SVG primitives and medallion layout helpers matching Jupiter's style."""

from __future__ import annotations

from math import atan2, cos, sin
from typing import TYPE_CHECKING

from .intro import ease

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


def _brush_path(points) -> str:
  # A tenth of a viewBox unit is a fifth of a pixel at 4K. These long,
  # densely sampled strokes dominate the sky's SVG size.
  pairs = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
  return "M" + pairs.replace(",-", "-").replace(" -", "-") + "Z"


def _nebula_folds(upper, lower, indices: range, seed, opacity, shadow, screen, light) -> str:
  """Roll the edge of a translucent fold back into the dust stream.

  Work in brush coordinates so the lights and shadows turn together. The
  distance along the stroke uses its full length, even during the reveal.
  """
  count = len(indices) - 1
  rolls = ((.32 + .09*sin(seed), .049, 4.6 + sin(3*seed)),
           (.63 + .10*cos(2*seed), .036, -3.7 + cos(seed)))

  def point(index, q):
    a, b = upper[index], lower[index]
    return a[0] + (b[0]-a[0])*q, a[1] + (b[1]-a[1])*q

  edges = [[], [], [], []]
  for j in range(len(upper) - 1):
    u = indices[j] / count
    center, span, twist = min(rolls, key=lambda roll: abs(roll[0] - u))
    # Only the tight turns need sub-samples of the brush.
    steps = 3 if abs(u - center) < span + .01 else 1
    for k in range(steps):
      t = (indices[j] + indices.step * k / steps) / count
      x = (t - center) / span
      swell = .5 + .5*sin(24*t + seed + .6*sin(12*t))
      lip = .37 + .18*swell + .055*cos(51*t + seed)
      for edge, q in zip(edges, (lip - .10 - .14*swell, lip, lip + .025, lip + .035 + .10*swell)):
        if steps == 1:
          edge.append(point(j, q))
          continue
        # Twist inside an ellipse, easing to zero at its boundary.
        y = (q - .47) / .37
        angle = twist * max(0., 1 - x*x - y*y)**2
        c, s = cos(angle), sin(angle)
        along = (count * (center + span*(x*c - y*s)) - indices.start) * indices.step
        across = .47 + .37*(x*s + y*c)
        # Interpolate the actual bristles, narrowing to zero at the wet tip.
        i = min(int(along), len(upper) - 2)
        f = min(1., along - i)
        a, b = point(i, across), point(i+1, across)
        edge.append((a[0] + (b[0]-a[0])*f, a[1] + (b[1]-a[1])*f))
  for edge in edges:
    edge.append(upper[-1])
  stipple, fold, rim, crest = edges
  return (
      path(_brush_path(upper + fold[::-1]), shadow, .09 + .17*opacity)
      + path(_brush_path(stipple + fold[::-1]), screen, .13 + .16*opacity)
      + path(_brush_path(rim + crest[::-1]), light, .04 + .11*opacity)
  )


def wind(
    knots: list[tuple[float, float, float]], color: str, opacity: float, seed: float,
    *, reveal: float = 1, reverse: bool = False, screen: str = "", light: str = "",
    fold_shadow: str = "", steps: int = 34, project=None,
) -> str:
  """Lay a split brush along a backbone of hand-placed (x, y, width) knots."""
  if reveal <= 0:
    return ""
  banks = [([], []) for _ in range(3)]
  line = contour(knots, steps=steps)
  indices = range(len(line))
  if reverse and reveal < 1:
    indices = indices[::-1]
  for j in indices:
    x, y, width = line[j]
    u = j / (len(line)-1)
    # Keep the bristle pattern fixed as the wet tip sweeps along the curve.
    # Close the banks together just beyond the tip to avoid a hard end cap.
    tip = reveal - .65 * (1 - u if reverse else u)
    if reveal < 1:
      width *= ease(tip / .35)
    a, b = line[max(0, j-1)], line[min(len(line)-1, j+1)]
    theta = atan2(b[1]-a[1], b[0]-a[0])
    dx, dy = -sin(theta), cos(theta)
    t = seed + 29*u
    for k, (upper, lower) in enumerate(banks):
      for bank, side in ((upper, 1), (lower, -1)):
        n = (side, 1.16 + side*.046, -1.05 - .14*sin(7*u) + side*.024)[k]
        v = width * n
        v += min(9, abs(width)*.29) * (
            .39*sin(t + n) + .32*sin(1.77*t - n) + .12*sin(5*t+n) + .06*cos(11*t)
        )
        # Shear each soft fold in the direction of the stroke.
        run = min(abs(width), 15) * (.7*cos(t + n) + .43*sin(1.75*t + n) + .16*cos(4*t))
        point = (x + v*dx + run*dy, y + v*dy - run*dx)
        bank.append(project(*point) if project else point)
    if tip <= 0:
      break
  art = "".join(path(_brush_path(a + b[::-1]), color, opacity * fade)
                for (a, b), fade in zip(banks, (1, .74, .67)))
  if not screen or max(k[2] for k in knots) < 16:
    return art

  # Work between the actual bristles. The shadow and the glancing light
  # narrow with the brush, including at the moving tip during the intro.
  upper, lower = banks[0]
  shade, gleam, glints, flecks = [], [], [], []
  # Anchor grains to the same samples during both directions of reveal.
  offset = int(19*seed) % 36
  for k, (a, b) in enumerate(zip(upper, lower)):
    j = indices[k]
    if j % 4 and k not in (0, len(upper) - 1):
      continue
    u = j / (len(line)-1)
    spread = .5 + .5*cos(13*u + seed)

    def between(q):
      return (a[0] + (b[0]-a[0])*q, a[1] + (b[1]-a[1])*q)

    if not fold_shadow:
      shade.append(between(.12 + .25*spread))
    gleam.append(between(.82 - .08*spread))
    glints.append(between(.83 - .025*spread))
    if (j//4 + offset) % 28 in (0, 2, 5):
      x, y = between(.63 + .12*sin(4*j + seed))
      r = min(1., abs(a[0]-b[0]) / 46 + abs(a[1]-b[1]) / 46) * (.9 + .4*cos(j))
      if r > .15:
        flecks.append(f"M{x-r:.1f},{y:.1f}l{r:.1f}-{r:.1f} {r:.1f},{r:.1f}-{r:.1f},{r:.1f}Z")
  if len(gleam) > 1:
    if fold_shadow:
      art += _nebula_folds(upper, lower, indices, seed, opacity, fold_shadow, screen, light)
    else:
      art += path(_brush_path(upper + shade[::-1]), screen, .13*opacity + .12)
    art += path(_brush_path(gleam + glints[::-1]), light, .14*opacity + .09)
    if flecks:
      art += path("".join(flecks), light, .38)
  return art


def render_star(x: float, y: float, r: float, w: float, idx: int, fill: str, scale_mult: float = 1.0) -> str:
  if scale_mult <= 0:
    return ""
  s = r * (0.88 + 0.12 * cos(w + 2 * idx)) * scale_mult
  scale_str = f"{s}" if scale_mult == 1.0 else f"{s:.4f}"
  return group(
      f"translate({x} {y}) scale({scale_str})",
      path("M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3", fill),
  )


def render_eye_gal_def(palette: ThemePalette, ids: SvgIds) -> str:
  return (
      f'<radialGradient id="{ids.i("eye_gal")}" cx=".66" cy=".30" r=".78">'
      f'<stop offset="0" stop-color="{palette.eye_sclera[0]}"/>'
      f'<stop offset=".45" stop-color="{palette.eye_sclera[1]}"/>'
      f'<stop offset=".82" stop-color="{palette.eye_sclera[2]}"/>'
      f'<stop offset="1" stop-color="{palette.eye_sclera[3]}"/>'
      "</radialGradient>"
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
      + render_eye_gal_def(palette, ids)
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
    intro: dict | None = None,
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
  if disc_scale is not None and disc_scale <= 0:
    return (s + inner_bg_svg + "</svg>").encode()
  if intro is not None:
    # Pan back along the tilted ecliptic, moving the compass with the globe.
    travel = intro["camera"]
    s += f'<g opacity="{intro["exposure"]:.5f}" transform="translate({-118*travel:.4f} {34*travel:.4f})">'
  if disc_scale is not None:
    s += f'<g transform="translate({MEDALLION_CX} {MEDALLION_CY}) scale({disc_scale:.6f}) translate({-MEDALLION_CX} {-MEDALLION_CY})">'
  s += inner_bg_svg

  s += f'<clipPath id="{ids.i("disc")}"><circle cx="{MEDALLION_CX}" cy="{MEDALLION_CY}" r="{MEDALLION_R}"/></clipPath>'
  wash = f' opacity="{intro["sky"]:.5f}"' if intro is not None else ""
  s += f'<g clip-path="{ids.url("disc")}"><rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{ids.url("sky")}"{wash}/>'

  if medallion_content_svg is not None:
    s += medallion_content_svg
  else:
    pt = planet_transform or f"translate({MEDALLION_CX} {PLANET_Y}) rotate(-9)"
    s += group(pt, body_svg)
  s += "</g>"
  # A translucent keyline keeps the clipped sky clean inside the raised rim.
  rim_ink = .86 if palette.mode == "dark" else .54
  s += (f'<circle cx="{MEDALLION_CX}" cy="{MEDALLION_CY}" r="{MEDALLION_R + 1}" '
        f'stroke="{d}" stroke-width="4" stroke-opacity="{rim_ink}" fill="none"{wash}/>')
  s += companions_svg
  s += stars_svg

  if disc_scale is not None:
    s += "</g>"
  if intro is not None:
    s += "</g>"
  return (s + "</svg>").encode()
