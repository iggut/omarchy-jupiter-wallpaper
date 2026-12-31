"""Self-luminous photosphere, magnetic active regions and plasma above the limb."""

from __future__ import annotations

from functools import lru_cache
from math import asin, cos, pi, radians, sin, sqrt, tau
from random import Random

from .geometry import ROLL_DEG, TILT_Y
from .svg import SvgIds, group, oval, path, pts_d
from .theme import ThemePalette, mix

SUN_RADIUS = 111
# View the solar equator in the plane of the illustrated planetary orbits.
_NORTH = sqrt(1 - TILT_Y**2)


def _surface(longitude: float, latitude: float):
  """Project a rotating point and the east/south basis of its tangent plane.

  The determinant of the projected basis is mu, the cosine to the observer.
  It flattens features against the limb and changes sign on the far side.
  """
  s, c = sin(longitude), cos(longitude)
  h, r = sin(latitude), cos(latitude)
  x, y, mu = r*s, TILT_Y*r*c - _NORTH*h, _NORTH*r*c + TILT_Y*h
  return (SUN_RADIUS*x, SUN_RADIUS*y, mu, c, -TILT_Y*s, h*s, TILT_Y*h*c + _NORTH*r)


def _bisect(poly, a, b, d):
  """Clip a granule to its side of the bisector with a neighbouring cell."""
  out = []
  u, v = poly[-1]
  prev = a*u + b*v - d
  for x, y in poly:
    side = a*x + b*y - d
    if (prev > 0) != (side > 0):
      t = prev / (prev - side)
      out.append((u + t*(x-u), v + t*(y-v)))
    if side <= 0:
      out.append((x, y))
    u, v, prev = x, y, side
  return out


@lru_cache(maxsize=1)
def _granules():
  """Cache a mottled Voronoi surface. Seed it on the sphere to avoid a map seam."""
  rng = Random(771)
  count = 3290
  spacing = sqrt(4*pi / count)
  seeds, bins = [], {}
  for i in range(count):
    lat = asin(2*(i+.5)/count - 1) + rng.uniform(-.42, .42)*spacing
    h, r = sin(lat), cos(lat)
    lon = i*pi*(3-sqrt(5)) + rng.uniform(-.42, .42)*spacing/r
    point = (r*sin(lon), h, r*cos(lon))
    key = tuple(int((v+1)/(2*spacing)) for v in point)
    bins.setdefault(key, []).append(point)
    seeds.append((point, key, lon, r))
  cells = []
  for (x, h, z), (i, j, k), lon, r in seeds:
    poly = [(-spacing, -spacing), (spacing, -spacing), (spacing, spacing), (-spacing, spacing)]
    # In the tangent plane each neighbour cuts a half-plane. Only the
    # nearest few seeds can share an edge, even across the longitude seam.
    for a in range(i-1, i+2):
      for b in range(j-1, j+2):
        for c in range(k-1, k+2):
          for u, v, w in bins.get((a, b, c), ()):
            d = 1 - (x*u + h*v + z*w)
            if 1e-10 < d < 2*spacing**2:
              poly = _bisect(poly, u*cos(lon)-w*sin(lon), h*(u*sin(lon)+w*cos(lon))-r*v, d)
    cells.append((lon, h, r, poly, rng.random()*tau, rng.randrange(4)))
  return cells


def _convection(p: ThemePalette, slow: float, w: float) -> str:
  """Bright upflows expand into darker lanes. Individual cells breathe out of phase."""
  patches = [[] for _ in range(5)]
  for lon, h, r, poly, phase, shade in _granules():
    s, c = sin(lon-slow), cos(lon-slow)
    mu = _NORTH*r*c + TILT_Y*h
    if mu <= 0:
      continue
    x, y = r*s, TILT_Y*r*c - _NORTH*h
    width = .81 + .12*sin(w + phase) + .05*cos(2*w - phase)
    # Pack the path in tenths of a design pixel so thousands of cells fit
    # inside the same frame budget as the original brush strokes.
    points = []
    for a, b in poly:
      dx = a*c + b*h*s
      dy = -a*TILT_Y*s + b*(TILT_Y*h*c + _NORTH*r)
      points.append(f"{round(10*SUN_RADIUS*(x + width*dx))},{round(10*SUN_RADIUS*(y + width*dy))}")
    patches[shade].append("M" + " ".join(points) + "Z")
    if shade == 3:
      # A small bright kernel breaks up the larger convection cells.
      patches[4].append(f"M{round(10*SUN_RADIUS*x)},{round(10*SUN_RADIUS*y)}"
                        f"l{round(14*width*c)},-8 9,8 -12,9Z")
  return group("scale(.1)", "".join(
      path("".join(polys), p.sun_core, opacity)
      for polys, opacity in zip(patches, (.05, .13, .22, .32, .62))
  ))


def _photosphere_defs(p: ThemePalette, ids: SvgIds) -> str:
  # Limb darkening is radial. Keep the centre hot and let the contrast
  # build towards grazing angles, without putting a night side on the Sun.
  stops = ((0, mix(p.sun_core, p.sun_mid, .24)), (.49, mix(p.sun_core, p.sun_mid, .77)),
           (.79, mix(p.sun_mid, p.sun_outer, .63)), (.91, p.sun_outer),
           (.975, mix(p.sun_outer, p.sun_flare, .75)), (1, mix(p.sun_flare, p.storm_shade, .34)))
  ramp = "".join(f'<stop offset="{r}" stop-color="{c}"/>' for r, c in stops)
  return (
      f'<radialGradient id="{ids.i("sun")}">{ramp}</radialGradient>'
      f'<clipPath id="{ids.i("photosphere")}"><circle r="{SUN_RADIUS}"/></clipPath>'
      f'<radialGradient id="{ids.i("limb_ink")}">'
      f'<stop offset=".66" stop-color="{p.storm_shade}" stop-opacity="0"/>'
      f'<stop offset=".94" stop-color="{p.storm_shade}"/>'
      f'<stop offset="1" stop-color="{p.storm_shade}" stop-opacity=".3"/></radialGradient>'
      f'<pattern id="{ids.i("sun_halftone")}" patternUnits="userSpaceOnUse" width="4" height="4">'
      '<circle cx="1" cy="1" r=".66" fill="white"/><circle cx="3" cy="3" r=".66" fill="white"/>'
      '</pattern>'
      f'<mask id="{ids.i("print")}" maskUnits="userSpaceOnUse" x="-112" y="-112" width="224" height="224">'
      f'<circle r="{SUN_RADIUS}" fill="{ids.url("sun_halftone")}"/></mask>'
  )


def _spot(p: ThemePalette, seed: int, bridge: bool) -> str:
  """Scalloped penumbra with radial filaments round a cooler, much darker umbra."""
  rng = Random(seed)
  edge, rays = [], []
  for i in range(23):
    a = tau*i/23
    r = rng.uniform(6.3, 8.6) + .9*sin(3*a+seed)
    edge.append((r*cos(a), .77*r*sin(a)))
    rays.append(pts_d([(r*cos(a), .77*r*sin(a)),
                       (3*cos(a-.13), 2*sin(a-.13)),
                       ((r-1)*cos(a+.13), .77*(r-1)*sin(a+.13))]))
  penumbra = path(pts_d(edge), mix(p.sun_outer, p.storm_shade, .76), .93)
  penumbra += path("".join(rays), p.sun_mid, .79)
  core = path("M-4.7 -.3Q-4 -4 -1 -3L.3 -3.6Q5 -3 4 1Q3 4 1 3L-2 3Q-5 2 -4.7 -.3Z",
              mix(p.storm_shade, p.ink, .66))
  if bridge:
    core += path("M-3 -4Q-.6 -2 -.9 -.6L2.6 3.7 1 3 -1.5 .2Z", p.sun_mid, .87)
  return penumbra + core


# Longitude, latitude, extent and tilt in each local tangent plane. Active
# regions on both hemispheres come into view at different points in a turn.
_REGIONS = (
    (-31, 18, 1.08, -11), (34, -13, .82, 14), (69, 26, .49, -18),
    (132, -20, .97, 9), (177, 22, .75, -7), (224, -9, .59, 16),
    (276, 12, .83, -14),
)


def _active_region(p: ThemePalette, index: int, mu: float, w: float, slow: float) -> str:
  # The bright, broken edges of faculae are most conspicuous near the limb.
  faculae = (
      "M-28 1Q-19 -14 -8 -10L-3 -13 8 -11 2 -9 -8 -8Q-20 -9 -28 1Z"
      "M-23 8L-17 4 -18 8 -7 9 3 6Q-3 14 -16 11Z"
      "M3 -8L8 -9 14 -5 17 -6 23 0 12 -4 10 -3Z"
      "M5 7L9 3 14 5 21 0 18 6 11 8 7 6Z M-15 -13L-7 -17 2 -15Z"
  )
  s = path(faculae, p.sun_core, .77 - .36*mu)
  s += path("M-11 1Q-6 -6 1 -4Q7 -2 19 2L7 1 1 4 -4 2Z", p.sun_outer, .6)
  s += group(f"translate(-8 0) rotate({index*41})", _spot(p, index, index % 3 == 0))
  s += group(f"translate({10+3*sin(index):.1f} {4*cos(index):.1f}) rotate({-index*13}) scale({.43+.11*(index%3):.2f})",
             _spot(p, index+9, False))
  pores = ("M-20 3q3 -3 4 0t-4 0Z M-1 -6l3 -1 -1 3Z M6 6l-2 -2 4 -1Z "
           "M14 0q2 -4 5 -1l-1 2Z M11 -3l2 -3 2 2Z M-4 6l2 -2 2 2 -2 1Z")
  s += group(f"rotate({index*29})", path(pores, mix(p.ink, p.storm_shade, .62), .8))
  # Paired flare ribbons brighten between the leading and following spots.
  # Separate this brief burst from the more persistent off-limb loops.
  pulse = (.5 + .5*cos(3*slow - index*2.7 - .26))**12
  intensity = pulse * (.93 + .07*sin(2*w + index))
  if intensity > .001:
    ribbons = ("M-5 -9Q5 -4 -1 0Q-3 3 4 7Q-6 5 -3 0Q0 -4 -5 -9Z"
               "M1 -8Q9 -4 5 -1Q1 2 11 6Q0 4 3 -1Q7 -4 1 -8Z")
    s += (f'<g opacity="{intensity:.4f}">'
          + oval(2, 0, 12, 9, p.sun_core, .32)
          + group("scale(1.25)", path(ribbons, p.sun_outer, .9))
          + path(ribbons, p.catchlight)
          + path("M-5 -3L1 -2 4 -10 4 -3 13 -5 5 -1 4 4 2 0 -6 1Z", p.sun_core)
          + '</g>')
  return s


def _activity(p: ThemePalette, slow: float, w: float) -> str:
  art = []
  for i, (lon, lat, size, angle) in enumerate(_REGIONS):
    x, y, mu, a, b, c, d = _surface(radians(lon)-slow, radians(lat))
    if mu <= 0:
      continue
    local = _active_region(p, i, mu, w, slow)
    art.append(group(f"matrix({a:.5f} {b:.5f} {c:.5f} {d:.5f} {x:.3f} {y:.3f}) "
                     f"rotate({angle}) scale({size})", local))
  return "".join(art)


def _filaments(p: ThemePalette, slow: float, w: float) -> str:
  """Broken, fine plasma threads tracing the curvature of the visible hemisphere."""
  out = []
  for i, (lon, lat, length, slope) in enumerate((
      (-50, -9, 43, -9), (-7, 42, 56, 8), (17, 7, 31, 10), (51, 45, 34, -5),
      (77, -1, 36, 9), (119, 31, 49, -15), (153, -5, 36, -9), (179, 45, 49, 7),
      (208, 12, 47, -12), (257, -7, 36, 8), (286, 35, 33, 6), (333, -29, 49, 9),
  )):
    # Short overlapping pieces taper at both ends. A thread rolls out of
    # sight gradually rather than flipping across the back of the sphere.
    for strand in range(4):
      left, right = [], []
      for j in range(34):
        u = j/33
        s = u + .036*strand
        t = i + 6*s + .22*sin(w+i)
        h = lat + slope*(s-.5) + 5*sin(t) + 1.3*sin(2*t) + .34*sin(6*t - w)
        h += (strand-1)*(1.65+.67*sin(3*t + strand))
        l = radians(lon + length*(s-.5) + (1.9+1.8*sin(i))*cos(2*t+.3*strand)) - slow
        x, y, mu, _, _, dx, dy = _surface(l, radians(h))
        if mu <= 0:
          continue
        width = (4.4, 1.9, .89, .32)[strand] * sin(pi*u)**.8 * (.9+.3*cos(3*t+w)+.17*sin(7*t))
        left.append((x-width*dx, y-width*dy))
        right.append((x+width*dx, y+width*dy))
      if len(left) >= 2:
        color = (p.sun_outer, p.sun_flare, p.sun_core, p.storm_shade)[strand]
        out.append(path(pts_d(left + right[::-1]), color, (.4, .55, 1, .54)[strand]))
  return "".join(out)


def _prominence(p: ThemePalette, phase: float, height: float, span: float, lean: float) -> str:
  """A bundle of looping strands with two persistent footpoints on the limb."""
  out = []
  rise = height * (.84 + .16*sin(phase))
  for strand, (offset, width, color, opacity) in enumerate((
      (0, 5.2, p.sun_flare, .92), (1, 3.3, p.sun_outer, 1),
      (1, 1.08, p.sun_mid, 1), (-6, 2.2, p.sun_outer, .97),
      (-7, .69, p.sun_core, 1), (3, .49, p.sun_core, .9),
  )):
    outer, inner = [], []
    for j in range(35):
      u = pi*j/34
      t = phase + u*4
      fold = sin(u)
      wick = sin(t + .24*strand) + .49*sin(3*t - phase + strand)
      x = 104 + (rise + 7 + offset + wick)*fold
      y = -span*cos(u) + (lean + 3*cos(phase) + .48*offset + 1.6*wick)*fold
      y += 2*sin(3*u + .42*strand)
      half = width*(1.3 - .59*fold + .22*wick + .15*sin(7*u-phase))
      # The ribbon's banks meet the disc below the visible edge.
      outer.append((x + half*fold, y - half*cos(u)))
      inner.append((x - half*fold, y + half*cos(u)))
    out.append(path(pts_d(outer + inner[::-1]), color, opacity))
  # Swept-back wisps trace a second, lower arcade across the first.
  tip = 110 + .78*rise
  out.append(path(f"M103 21 Q116 16 122 2 Q{tip:.2f} -15 111 -22 "
                  f"C{tip+5:.2f} -20 {tip:.2f} -6 123 6 Q114 13 113 24Z", p.sun_mid, .8))
  out.append(path(f"M102 14 Q{tip:.2f} -1 118 -14 Q{tip+1:.2f} 1 104 19Z", p.sun_core, .86))
  return "".join(out)


def _corona(p: ThemePalette, slow: float, w: float) -> str:
  # Keep the outer reach below the near edge of Mercury at depth crossings.
  arches = []
  for i, (angle, height, span, lean) in enumerate((
      (209, 29, 25, 6), (27, 23, 21, -14), (308, 16, 10, 7), (118, 12, 11, -3),
  )):
    phase = (i+2)*slow + .42*sin(w + i) + i*2 + 1
    arc = _prominence(p, phase, height, span, lean)
    arches.append(group(f"rotate({angle + 3*sin(phase):.4f}) scale(1 {1 if i == 0 else -.83})", arc))
  # The chromospheric fringe partly covers the feet of the arches.
  for k, (color, extent, opacity) in enumerate((
      (p.sun_flare, 19, .36), (p.sun_flare, 13, .94),
      (p.sun_outer, 9, 1), (p.sun_mid, 5, .96), (p.sun_core, 2, 1),
  )):
    pts = []
    for j in range(360):
      a = tau*j/360
      wave = a + .035*sin(7*a-w) + .014*cos(11*a+w)
      plume = (.55 + .24*sin(9*wave-slow) + .19*cos(17*wave+w)
               + .12*sin(27*wave-w) + .08*sin(63*wave + .4*k))
      h = extent * (.19 + plume**2 + .07*sin(71*a + w + .6*k)**2)
      t = a + .005*h
      pts.append(((SUN_RADIUS+h)*cos(t), (SUN_RADIUS+h)*sin(t)))
    arches.append(path(pts_d(pts), color, opacity))
  # Fine, uneven tongues of plasma break the hard outline of the chromosphere.
  for i in range(21):
    a = 17*i + 6*cos(i*3 + slow)
    h = 8 + 4*sin(w+i) + 2*cos(i*4 - slow)
    tongue = (path(f"M109 -5 Q122 -1 {111+h:.2f} 13 Q116 1 109 1Z", p.sun_mid, .85)
              + path(f"M109 -4 Q{113+h:.2f} 2 117 10 Q119 6 109 -1Z", p.sun_core, .66))
    arches.append(group(f"rotate({a:.3f}) scale(1 {.35 + .68*sin(i*7.2):.3f})", tongue))
  return "".join(arches)


def solar_layers(p: ThemePalette, ids: SvgIds, w: float, slow: float) -> tuple[str, str]:
  """Return the definitions and the complete depth-sorted solar body."""
  # Keep projection and procedural texture identical at unwrapped loop samples.
  w = round(w % tau, 10)
  slow = round(slow % tau, 10)
  surface = _convection(p, slow, w) + _filaments(p, slow, w) + _activity(p, slow, w)
  disc = (
      f'<circle r="{SUN_RADIUS}" fill="{ids.url("sun")}"/>'
      f'<g clip-path="{ids.url("photosphere")}">'
      + group(f"rotate({ROLL_DEG})", surface)
      + f'<circle r="{SUN_RADIUS}" fill="{ids.url("limb_ink")}" opacity=".28" mask="{ids.url("print")}"/>'
      + '</g>'
      + f'<circle r="{SUN_RADIUS}" fill="none" stroke="{p.storm_shade}" stroke-width="1.1" stroke-opacity=".66"/>'
  )
  return _photosphere_defs(p, ids), _corona(p, slow, w) + disc
