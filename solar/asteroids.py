"""Small, sunlit fragments for the belt, drawn in the moons' radius-24 coordinates."""

from functools import lru_cache
from math import cos, hypot, radians, sin, sqrt
from random import Random

from .lighting import MOON_TIERS, Sun, daylight_bands, shadow_ink
from .svg import group, path
from .theme import ThemePalette, mix


# Clockwise profiles, starting on the exposed upper face.
# Keep the notches in the necks of the paired lobes and the missing corners on slabs.
_PROFILES = (
    ((-26, -7), (-12, -20), (8, -22), (21, -11), (24, 4), (13, 19), (-5, 23), (-23, 13)),
    ((-31, -3), (-15, -17), (8, -15), (29, -7), (27, 5), (11, 13), (-9, 16), (-29, 9)),
    ((-30, -3), (-23, -17), (-10, -20), (2, -11), (15, -16), (28, -9), (29, 6),
     (21, 14), (9, 16), (1, 10), (-14, 19), (-26, 12)),
    ((-21, -17), (-8, -21), (21, -12), (25, -3), (9, 10), (-14, 24), (-24, 11)),
    ((-23, 2), (-14, -18), (0, -24), (16, -18), (22, -6), (17, 0), (21, 10),
     (12, 21), (-7, 23), (-20, 13)),
    ((-29, -10), (-17, -15), (13, -17), (27, -12), (23, 10), (9, 20), (0, 14), (-23, 12)),
    ((-24, -4), (-20, -17), (-4, -20), (5, -12), (17, -13), (24, 8), (15, 15),
     (10, 23), (-9, 20), (-18, 10)),
    ((-30, 1), (-8, -11), (4, -20), (18, -19), (28, -6), (23, 9), (1, 16), (-23, 12)),
)


def _polygon(points) -> str:
  return "M" + " ".join(f"{x},{y}" for x, y in points) + "Z"


@lru_cache(maxsize=84)
def _shape(index: int) -> tuple[tuple[int, int], ...]:
  # Keep shape randomness independent from the orbit generator and the frame.
  rng = Random(8103 + index)
  profile = rng.choice(_PROFILES)
  points = []
  for x, y in profile:
    x += rng.randint(-3, 3)
    y += rng.randint(-3, 3)
    # Chip the longer edges, leaving the larger planes legible at a distance.
    if points and hypot(x-points[-1][0], y-points[-1][1]) > 16:
      u, v = points[-1]
      points.append(((x+u)//2 + rng.randint(-3, 3), (y+v)//2 + rng.randint(-3, 3)))
    points.append((x, y))
  return tuple(points)


def _rim(points, dx: float, dy: float, p: ThemePalette) -> str:
  """Taper the exposed edge into the shadow using each vertex's outward normal."""
  inner = []
  for i, (x, y) in enumerate(points):
    a, b = points[i-1]
    u, v = points[(i+1) % len(points)]
    nx, ny = v-b, a-u
    weight = max(0., (nx*dx + ny*dy) / (hypot(nx, ny) or 1))
    inset = 1 - .22 * weight
    inner.append((round(x*inset, 1), round(y*inset, 1)) if weight else (x, y))
  return path(_polygon(points) + _polygon(inner[::-1]), p.sun_core, .74)


def _terrain(index: int, p: ThemePalette, dx: float, dy: float, size: float) -> str:
  """One primary landmark per stone, with finer broken edges on the larger pieces."""
  if size < 2.:
    return ""
  kind = index % 5
  if kind == 0:
    # Branching fracture with a narrow sunlit lip.
    return (path("M-26 11 -9 -2 -6 -2 -4 -4 0 -3 9 -9 24 -10 11 -6 5 0 1 1 6 7 9 17 4 8 -3 2 -8 1Z", p.ink, .9)
            + path("M-24 9 -8 -5 -2 -7 1 -5 9 -10 19 -10 10 -8 0 -2 -4 -4 -9 -2Z", p.cut_highlight, .8))
  if kind == 1:
    # Two displaced strata, exposed by a break across the short axis.
    return (path("M-27 -12 Q-9 1 3 -6L14 -3 26 -7 17 1 8 2 -3 0 -16 4Z M-19 9 4 4 14 8 26 6 12 14 3 10Z", p.ink, .6)
            + path("M-20 7 -7 0 3 1 10 4 19 0 10 8 3 5Z", p.blush_bright, .69))
  x, y = index * 13 % 19 - 9, index * 5 % 11 - 5
  r = 6 + index % 4
  # The inner wall of a pit catches light on the side opposite the Sun.
  lip = path("M-10 2 -9 -4 -3 -9 1 -8 8 -6 10 1 8 5 2 10 -5 9Z", p.cut_highlight, .76)
  pit = path("M-8 0 Q-7 -9 0 -7L6 -5 8 2 3 7 -4 6 -7 4Z", p.ink, .94)
  crater = lip + group(f"translate({2*dx:.1f} {2*dy:.1f})", pit)
  if kind == 2:
    crater += path("M-7 -5 -13 -15 -4 -8Z M5 -6 21 -12 9 -4Z M7 4 13 17 4 7Z", p.chalk, .9)
  result = group(f"translate({x} {y}) scale({r/9:.2f})", crater)
  if size > 3:
    chips = path("M-5 0 -2 -4 3 -3 5 1 2 4 -3 4Z M5 -8 7 -12 10 -9 8 -6Z", p.ink, .84)
    result += group(f"translate({-11 if x >= 0 else 10} {6-y})", chips)
  return result


def _dots(sun: Sun, dx: float, dy: float, size: float) -> str:
  # At 4–20 pixels across there are only a few visible dots. Sample the same
  # N·L band as the moon mask directly, keeping the lattice locked to the rock.
  pitch = 5 * 24 / (2 * size)  # five pixels at the mean orbital distance in 4K
  dots = []
  for row in range(-3, 4):
    y = row * pitch / 2
    for col in range(-2, 2):
      x = (col + .5 * (row % 2)) * pitch
      z2 = 24**2 - x*x - y*y
      if z2 <= 0:
        continue
      light = (x*dx + y*dy + sqrt(z2)*sun.elevation) / 24
      weight = max(0., min(1., (.28 - abs(light - .06)) / .17))
      if weight:
        radius = min(4., .16 * pitch) * sqrt(weight)
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.2f}"/>')
  return '<g fill-opacity=".28">' + "".join(dots) + '</g>' if dots else ""


def asteroid(index: int, size: float, sun: Sun, p: ThemePalette) -> str:
  """Illuminate a tumbling stone. Choose detail by intrinsic size to avoid popping."""
  points = _shape(index)
  outline = _polygon(points)
  clip = f"rock{index}"
  tint = (p.chalk, p.frost, p.peach, p.chalk_mauve, p.periwinkle, p.blush_bright)[index % 6]
  ground = mix(p.ink, tint, .72)
  dx = sun.lateral * cos(radians(sun.angle))
  dy = sun.lateral * sin(radians(sun.angle))
  facet = _polygon((*points[:5], (3, -5), (-9, -3)))
  terrain = path(facet, p.sun_core, .25 - .22 * dy)
  terrain += path("M-29 -11 -8 8 6 6 25 2 17 26 -26 24Z", p.ink, .30 - .19*dy)
  terrain += _terrain(index, p, dx, dy, size)
  # Subpixel bands merge on the small fragments. Keep the night limit fixed.
  tiers = MOON_TIERS
  if size < 2:
    tiers = (MOON_TIERS[2], MOON_TIERS[-1])
  elif size < 3.5:
    tiers = MOON_TIERS[::2]
  ink = shadow_ink(p)
  opacity = .72 if p.mode == "dark" else .54
  shadow = daylight_bands(sun, ink, tiers) + _dots(sun, dx, dy, size)
  return (
      f'<clipPath id="{clip}"><path d="{outline}"/></clipPath>'
      f'<path d="{outline}" fill="{ground}" stroke="{p.ink}" stroke-width="{max(3, 6/size):.1f}" stroke-linejoin="round"/>'
      f'<g clip-path="url(#{clip})">{terrain}<g fill="{ink}" opacity="{opacity}">{shadow}</g>'
      f'{_rim(points, dx, dy, p)}</g>'
  )
