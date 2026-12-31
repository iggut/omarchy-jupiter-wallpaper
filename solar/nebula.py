"""Layered gas, dust lanes and fine wisps for the overview and the portrait skies."""

from __future__ import annotations

from functools import lru_cache
from math import cos, hypot, radians, sin, tau
from random import Random

from .base import FPS
from .geometry import CX, CY, ROLL_DEG
from .intro import clamp, ease
from .sky import dust_screen
from .svg import SvgIds, contour, grad, group, oval, path, wind
from .theme import ThemePalette, mix


# Six complete currents in one orbit. The fractional frame comes from the
# same continuous clock during the 30 fps approach and the 24 fps loop.
FLOW_FRAMES = 16 * FPS


def _smooth(t):
  t = clamp(t)
  return t*t*(3 - 2*t)


def current(frame: float, *, arm_angle: float | None = None):
  """Advect the ink, edges and highlights together, leaving the dot screen fixed.

  Each point follows a small ellipse. Offset its phase along the cloud so a
  ripple travels through it. Subtract the initial offset to keep the original
  drawing at frame zero without stopping the current at the seam.
  """
  theta = tau * (frame % FLOW_FRAMES) / FLOW_FRAMES
  if not theta:
    return None
  s, c = sin(theta), cos(theta) - 1

  def wave(phi):
    u, v = sin(phi), cos(phi)
    return s*v + c*u, c*v - s*u

  if arm_angle is None:
    def stream(x, y):
      # Flow along the diagonal sweep. Keep the Sun's immediate sky quiet.
      w = .18 + .82*_smooth(hypot(x, y)/360)
      a, b = wave(.009*x + .004*y)
      return x + w*(5.4*a - .009*y*b), y + w*(2.5*b + .003*x*a)
    return stream

  # The live shader samples the inverse of this field in screen coordinates.
  cs, sn = cos(radians(arm_angle)), sin(radians(arm_angle))

  def swirl(u, v):
    x, y = cs*u - sn*v, sn*u + cs*v
    w = _smooth((hypot(x, y)-408)/107) * (1 - _smooth((abs(y)-425)/93))
    a, b = wave(.010*y*x/580 + .006*x)
    dx = -5*a*y/370 + 2.35*b*x/680
    dy = 4.8*a*x/680 + 2.35*b*y/370
    return u + w*(cs*dx + sn*dy), v + w*(cs*dy - sn*dx)
  return swirl


def _drift(x: float, y: float) -> tuple[float, float]:
  """Shear all layers together, from broad billows down to small ripples."""
  x += 29*sin(.017*y + .011*x) + 12*sin(.043*y + .009*x)
  y += 10*cos(.023*x + .012*y) + 9*sin(.034*x - .014*y)
  x += 18*sin(.038*y - .012*x) + 6*cos(.096*y + .037*x)
  y += 6*sin(.057*x + .031*y) + 2.4*cos(.149*x - .061*y)
  x += 5*cos(.062*x - .106*y) + 1.8*sin(.23*y + .11*x)
  return x, y


def _edge_path(points) -> str:
  # Compact relative coordinates keep the full scene within its SVG budget.
  # Round vertices before taking differences to avoid drift along a long edge.
  prev_x = prev_y = 0
  pairs = []
  for x, y in points:
    x, y = round(x, 1), round(y, 1)
    pairs.append(f"{x-prev_x:g} {y-prev_y:g}")
    prev_x, prev_y = x, y
  return "m" + " ".join(pairs).replace(" -", "-").replace(" 0.", " .").replace("-0.", "-.") + "Z"


def _contours(knots, seed, progress, reverse):
  """Keep the lit edges, halftone and shadow on the same warped contours."""
  line = contour(knots, steps=29)
  edges = [[] for _ in range(6)]
  for j, (x, y, width) in enumerate(reversed(line) if reverse else line):
    tip = progress - .62*j/(len(line)-1)
    scale = ease(tip/.38)
    swell = .5 + .5*sin(.017*x + seed + 1.24*sin(.039*x + .01*y))
    offsets = (-1, -.98 + .105*swell, -.68 + .32*swell, .35 + .41*swell, .912 + .083*swell, 1)
    for edge, offset in zip(edges, offsets):
      # Reveal the finished folds from the spine. Sampling drift at the
      # moving tip instead would make the fine ripples swim during the intro.
      u, v = _drift(x, y + width*offset)
      edge.append((x + (u-x)*scale, y + (v-y)*scale))
    if tip <= 0:
      break
  return edges


def gas_bank(knots, color, opacity, seed, progress, ink, dots, pale, *,
             reverse=False, rim=.2, shade=.2, project=None, shadow=""):
  """Warp every layer of a cloud together before drawing the tapered edges."""
  if progress <= 0:
    return ""
  edges = _contours(knots, seed, progress, reverse)
  if project:
    edges = [[project(x, y) for x, y in edge] for edge in edges]

  def band(i, j, fill, alpha):
    return path(_edge_path(edges[i] + edges[j][::-1]), fill, alpha)

  body = band(0, 5, color, opacity)
  if shadow:
    body += band(1, 2, shadow, .08)
  body += band(0, 2, dots, shade)
  if color == ink:
    return body + band(0, 1, pale, rim) + band(4, 5, pale, rim*.58)
  return (body + band(0, 1, pale, rim*.65) + band(3, 5, ink, .12*opacity)
          + band(4, 5, pale, rim))


def ink_flecks(x, y, seed, ink, opacity, *, project=None):
  """Sparse clusters of ink breaking away from the dust lanes."""
  if opacity <= 0:
    return ""
  rng = Random(seed)
  marks = []
  for i in range(31):
    r = (1 + 3.4*rng.random()**3) * (1 - i/50)
    px, py = _drift(x + rng.gauss(0, 35), y + rng.gauss(0, 12))
    if project:
      px, py = project(px, py)
    marks.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}"/>')
  return f'<g fill="{ink}" fill-opacity="{opacity:.3f}">{"".join(marks)}</g>'


@lru_cache(maxsize=4)
def stardust(p: ThemePalette, prefix: str, reveal: float, frame: float = 0) -> str:
  """Sweep two wisps around a diagonal band of luminous interstellar gas."""
  if reveal <= 0:
    return ""
  ids = SvgIds(prefix)
  flow = current(frame)
  sky, gas, pale = ids.url("wash"), ids.url("gas"), ids.url("filament")
  ink, dots = p.void, ids.url("dust_screen")
  angle = 'gradientUnits="userSpaceOnUse" x1="-660" y1="130" x2="620" y2="-80"'
  defs = (
      dust_screen(p, ids)
      + grad(ids.i("wash"), p.sky_start, p.sky_end, angle)
      + grad(ids.i("gas"), mix(p.blue, p.sky_start, .36), mix(p.lava, p.sky_end, .36), angle)
      + grad(ids.i("filament"), mix(p.ice, p.frost, .46), mix(p.peach, p.cut_highlight, .55), angle)
  )
  art = ""
  for name, x, y, rx, ry, color, opacity in (
      ("violet", -350, 28, 570, 306, p.sky_start, .34),
      ("rose", 330, -20, 553, 297, p.sky_end, .33),
      ("blue", -575, -2, 322, 175, p.blue, .26),
      ("red", 503, -63, 331, 167, p.lava, .24),
  ):
    defs += (f'<radialGradient id="{ids.i(name)}"><stop offset="0" stop-color="{color}"/>'
             f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')
    art += oval(x, y, rx, ry, ids.url(name), opacity * ease(reveal/.72))

  def brush(knots, opacity, seed, *, reverse=False, color=sky):
    delay = .023 * seed
    return wind(knots, color, opacity, seed, reveal=(reveal-delay)/(1-delay), reverse=reverse,
                screen=dots, light=p.cut_highlight, steps=20, project=flow)

  def bank(knots, opacity, seed, *, color=sky, reverse=False, rim=.2, shade=.2):
    delay = .017 * seed
    if reveal <= delay:
      return ""
    return gas_bank(knots, color, opacity, seed, (reveal-delay)/(1-delay), ink, dots, pale,
                    reverse=reverse, rim=rim, shade=shade, project=flow)

  art += (
      brush([(-804, -5, 0), (-688, -121, 16), (-433, -213, 39), (-78, -258, 30),
             (390, -238, 22), (679, -147, 31), (785, -23, 17), (717, 121, 0)], .24, .1)
      + brush([(816, 13, 0), (710, 130, 8), (571, 190, 28), (226, 274, 55),
               (-187, 306, 19), (-569, 258, 29), (-764, 163, 16), (-842, 16, 0)], .23, .8)
      # Overlapping washes give the inner planets a quieter field of colour.
      + bank([(-803, 86, 0), (-742, 43, 64), (-652, 46, 88), (-567, -14, 132), (-456, -41, 150),
              (-307, -58, 105), (-185, -30, 180), (47, -35, 130), (289, -95, 137), (393, -99, 77),
              (565, -72, 103), (697, -70, 75), (757, -65, 41), (771, 11, 0)], .28, 1, color=gas)
      + bank([(-739, 82, 0), (-603, 111, 89), (-422, 129, 101), (-263, 79, 147), (-75, 102, 140),
              (83, 68, 118), (364, 27, 130), (483, 19, 97), (634, -19, 74), (737, -40, 0)], .41, 3, reverse=True)
      + bank([(-751, 125, 0), (-652, 91, 55), (-547, 33, 61), (-439, 38, 100), (-236, 13, 106),
              (11, -24, 159), (177, -52, 66), (340, -73, 109), (525, -69, 61), (701, -68, 0)], .74, 4, rim=.32)
      + bank([(-693, 47, 0), (-574, -41, 25), (-417, -85, 30), (-257, -115, 47),
              (-39, -103, 45), (167, -132, 0)], .40, 6, reverse=True)
      + bank([(-446, 162, 0), (-313, 148, 23), (-157, 146, 45), (20, 132, 40),
              (137, 61, 42), (267, 72, 52), (487, 23, 26), (656, -17, 0)], .40, 5, color=gas)
      + bank([(-544, -2, 0), (-344, 36, 39), (-184, 25, 43), (-53, 24, 56),
              (127, -16, 71), (235, -13, 40), (466, -90, 0)], .28, 2, reverse=True, rim=.16, shade=.14)
      # Leave the strongest ink and rim light near the two ends of the sweep.
      + bank([(-735, -39, 0), (-648, -4, 34), (-528, -36, 18), (-421, -39, 34),
              (-342, -55, 18), (-239, -45, 0)], .32, 5, color=ink, rim=.39)
      + bank([(100, 102, 0), (306, 83, 29), (416, 50, 17), (525, 46, 46),
              (641, 17, 24), (763, 37, 0)], .37, 2, color=ink, reverse=True, rim=.42)
      + bank([(-681, 110, 0), (-591, 141, 22), (-419, 152, 13),
              (-361, 150, 33), (-190, 157, 0)], .30, 3, color=ink, rim=.42)
      + bank([(170, -89, 0), (305, -125, 28), (396, -156, 19),
              (528, -143, 31), (603, -85, 0)], .32, 4, color=ink, reverse=True, rim=.46)
  )
  for x, y, seed, opacity in ((-408, -33, 24, .63), (428, 41, 48, .66),
                              (-460, 172, 22, .47), (412, -131, 23, .54)):
    art += ink_flecks(x, y, seed, ink, opacity * ease((reveal-.55)/.4), project=flow)
  art += (
      brush([(-740, 107, 0), (-572, 164, 7), (-317, 202, 14),
             (-88, 157, 8), (173, 121, 0)], .26, 2, color=p.cut_highlight)
      + brush([(167, -228, 0), (428, -187, 10), (628, -153, 7),
               (733, -67, 0)], .24, 2, reverse=True, color=p.cut_highlight)
      + brush([(-810, 58, 0), (-741, -58, 9), (-552, -155, 18), (-279, -189, 13), (-48, -164, 0)], .32, 3, color=gas)
      + brush([(-708, 146, 0), (-493, 199, 4), (-220, 232, 9), (48, 178, 10), (224, 124, 0)], .28, 5, color=pale)
      + brush([(4, -211, 0), (286, -251, 10), (546, -198, 14), (721, -110, 0)], .30, 4, reverse=True)
      + brush([(731, 31, 0), (640, 132, 7), (429, 183, 20), (147, 186, 0)], .29, 3, reverse=True, color=gas)
  )
  return defs + group(f"translate({CX} {CY}) rotate({ROLL_DEG})", art)
