"""Directional light and mutual occultations in globe-local coordinates."""

from dataclasses import dataclass
from math import acos, atan2, cos, hypot, pi, radians, sin, sqrt

from .base import RADIUS
from .svg import group, oval, path, pts_d
from .theme import ThemePalette


def _light_cap(level: float, elevation: float) -> str:
  """Project the visible region where the surface normal dot light >= level."""
  lateral = sqrt(max(0, 1 - elevation**2))
  cap = sqrt(1 - level**2)
  centre = RADIUS * level * lateral
  rx, ry = RADIUS * cap * abs(elevation), RADIUS * cap
  if level * elevation >= cap * lateral:
    if elevation <= 0:
      return ""
    return f"M{centre:.4f} {-ry:.4f} a{rx:.4f} {ry:.4f} 0 1 1 0 {2*ry:.4f} a{rx:.4f} {ry:.4f} 0 1 1 0 {-2*ry:.4f}Z"
  if level * elevation <= -cap * lateral:
    return ""
  x = RADIUS * level / lateral
  y = sqrt(max(0, RADIUS**2 - x*x))
  # Join the visible small-circle arc to the matching arc of the limb.
  large = int(elevation > 0)
  edge = f"A{rx:.4f} {ry:.4f} 0 {large} {large} {x:.4f} {-y:.4f}" if rx >= .0001 else f"L{x:.4f} {-y:.4f}"
  return f"M{x:.4f} {y:.4f}{edge}A{RADIUS} {RADIUS} 0 0 1 {x:.4f} {y:.4f}Z"


def _planet_light(direction: float, elevation: float, p: ThemePalette, *, steps: int = 64) -> str:
  # Keep sunlit hemispheres luminous with a light ambient base, and step shells
  # uniformly in surface normal cosine (N·L) with a smoothstep opacity curve so
  # both sunlit faces and backlit crescents render velvety with zero banding.
  light = oval(0, 0, RADIUS, RADIUS, p.ink, .06)
  for angle, z, color, opacity in (
      (direction, elevation, p.sun_mid, .27),
      (direction + 180, -elevation, p.ink, .76),
  ):
    layer = []
    previous = 0.0
    for i in range(steps):
      level = (i + .5) / steps
      d = _light_cap(level, z)
      strength = (i + 1) / steps
      alpha = opacity * strength * strength * (3 - 2*strength)
      if d:
        layer.append(f'<path fill="{color}" fill-opacity="{(alpha - previous) / (1 - previous):.5f}" d="{d}"/>')
      previous = alpha
    light += group(f"rotate({angle:.4f})", "".join(layer))
  return light


@dataclass(frozen=True)
class Sun:
  """Light direction in the drawing's frame.

  Angle is clockwise from screen right in degrees. Elevation is the
  unit vector's camera-facing component, ranging from -1 to 1.
  """
  angle: float
  elevation: float

  @property
  def lateral(self) -> float:
    return sqrt(max(0, 1 - self.elevation**2))

  def project(self, x: float, y: float, z: float) -> tuple[float, float, float]:
    """Return two sky-plane coordinates as seen from the Sun, and sunward distance."""
    a = radians(self.angle)
    along = x*cos(a) + y*sin(a)
    return (self.elevation*along - self.lateral*z, y*cos(a) - x*sin(a),
            self.lateral*along + self.elevation*z)

  def footprint(self, low, high, interval, steps, min_cosine=0.):
    """Map scanlines in the Sun's view onto the visible, illuminated hemisphere."""
    left, right, paths = [], [], []
    for i in range(steps + 1):
      v = low + (high-low)*i/steps
      radius = sqrt(max(0, RADIUS**2 - v*v))
      lo, hi = interval(v)
      # Solar depth / globe radius is the local incidence cosine.
      # Inset darker contours from the terminator as direct light fades.
      bound = sqrt(max(0, radius**2 - (RADIUS*min_cosine)**2))
      lo, hi = max(lo, -bound), min(hi, bound)
      # In the solar frame z_camera = elevation*z_sun - lateral*u.
      hi = min(hi, self.elevation*radius)
      if lo <= hi:
        for edge, u in ((left, lo), (right, hi)):
          depth = sqrt(max(0, radius*radius - u*u))
          edge.append((self.elevation*u + self.lateral*depth, v))
      if lo > hi or i == steps:
        if len(left) > 1:
          paths.append(pts_d(left + right[::-1]))
        left, right = [], []
    return "".join(paths)

  def eclipse(self, x: float, y: float, z: float, radius: float, ink: str, *, steps: int = 72) -> tuple[str, float]:
    """Return the globe shadow SVG and fraction of a moon covered by the planet."""
    u, v, depth = self.project(x, y, z)
    distance = hypot(u, v)
    if radius <= 0 or distance >= RADIUS + radius*(1 if depth < 0 else 1.16):
      return "", 0.
    if depth < 0:
      if distance <= RADIUS - radius:
        return "", 1.
      # Area of intersection of the apparent discs in parallel sunlight.
      offset = (distance**2 + radius**2 - RADIUS**2) / (2*distance)
      chord = sqrt(max(0, radius**2 - offset**2))
      area = radius**2 * acos(max(-1, min(1, offset/radius)))
      area += RADIUS**2 * acos(min(1, (distance-offset)/RADIUS)) - distance*chord
      return "", max(0, min(1, area/(pi*radius**2)))
    shadow = ""
    # Nested contours feather both the penumbra and the day/night edge.
    previous = 0.
    for i in range(12):
      t = (i + .5)/12
      r = radius*(1.16 - .44*t)
      level = .84*t*t*(3 - 2*t)
      opacity = (level - previous)/(1 - previous)
      previous = level
      incidence = .42*t
      limit = RADIUS*sqrt(1 - incidence**2)
      if distance >= limit + r:
        break

      def interval(row):
        half = sqrt(max(0, r*r - (row-v)**2))
        return u-half, u+half

      contour = self.footprint(max(-limit, v-r), min(limit, v+r), interval, steps, incidence)
      if contour:
        shadow += path(contour, ink, opacity)
    return (group(f"rotate({self.angle:.5f})", shadow) if shadow else ""), 0.

  def ring_umbra_d(self, ratio: float, scale: float, *, max_r: float = 440, oblate: float = 1.0) -> str:
    """Return the SVG path data for the antisolar planet shadow ellipse on the ring plane."""
    if scale <= 0:
      return ""
    rise = sqrt(1 - ratio**2)
    a, b, sx = self.project(1, 0, 0)
    c, d, sy = self.project(0, ratio, rise)
    determinant = a*d - b*c
    if oblate != 1.0:
      det_eff = determinant / sqrt(
          max(1e-12, oblate*oblate*max(0.0, 1.0 - determinant*determinant) + determinant*determinant)
      )
    else:
      det_eff = determinant
    bearing = atan2(-sy, -sx)
    points = []
    for i in range(181):
      t = pi*(i/180 - .5)
      r = min(max_r, RADIUS/(scale*max(1e-6, hypot(sin(t), det_eff*cos(t)))))
      points.append((r*cos(t+bearing), ratio*r*sin(t+bearing)))
    return pts_d(points)

  def ring_shadows(self, ratio: float, scale: float, ink: str, *, bands=None, max_r: float = 440,
                   steps: int = 240, oblate: float = 1.0) -> tuple[str, str]:
    """Project the near half of each annulus onto the globe and its umbra back onto the rings."""
    if scale <= 0:
      return "", ""
    ring_bands = RING_BANDS if bands is None else bands
    rise = sqrt(1 - ratio**2)
    a, b, sx = self.project(1, 0, 0)
    c, d, sy = self.project(0, ratio, rise)
    determinant = a*d - b*c
    across = hypot(b, d)
    globe = ""
    if abs(determinant) > 1e-6 and across > 1e-6:
      # A ring circle in the solar view is an ellipse. At fixed v its
      # sunward half lies on the branch with positive line-of-sight depth.
      slope = (a*b + c*d) / across**2
      fade_layers = 10 if steps >= 160 else 4
      # Resolve both sides of the projected annulus independently and feather
      # the shadow smoothly into the terminator using smoothstep cosine tiers.
      for inner, outer, opacity in ring_bands:
        if opacity <= 0:
          continue
        previous = 0.0
        for layer in range(fade_layers):
          t = (layer + 1) / fade_layers
          level = opacity * t * t * (3 - 2*t)
          layer_op = (level - previous) / (1 - previous)
          previous = level
          min_cos = 0.06 + 0.40 * (layer / max(1, fade_layers - 1)) if fade_layers > 1 else 0.0
          limit_r = RADIUS * sqrt(max(0.0, 1.0 - min_cos*min_cos))
          if inner * scale * abs(determinant) >= limit_r:
            break
          bound = min(limit_r, outer*scale*across)
          contours = []
          for sign in (-1, 1):
            def interval(v, _inner=inner, _outer=outer, _sign=sign):
              def edge(r):
                extent = sqrt(max(0, (r*scale)**2 - (v/across)**2))
                return slope*v + _sign*abs(determinant)/across * extent
              lo, hi = sorted((edge(_inner), edge(_outer)))
              # For a ring outside the globe, depth cannot change sign
              # inside the solar disc. Sample the portion inside that disc.
              limit = sqrt(max(0, RADIUS**2 - v*v))
              mid = (max(lo, -limit)+min(hi, limit))/2
              depth = (sx*(d*mid-c*v) + sy*(a*v-b*mid))/determinant
              return (lo, hi) if depth > 0 else (1, -1)
            contours.append(self.footprint(-bound, bound, interval, steps, min_cos))
          if any(contours):
            globe += path("".join(contours), ink, layer_op)
    umbra_d = self.ring_umbra_d(ratio, scale, max_r=max_r, oblate=oblate)
    return (group(f"rotate({self.angle:.5f})", globe) if globe else ""), (path(umbra_d, ink, .81) if umbra_d else "")


RING_BANDS = ((244, 274, .23), (275, 331, .63), (345, 372, .46),
              (375.5, 381.5, .35), (383.5, 385.5, .27))


def moon_light(sun: Sun, coverage: float, palette: ThemePalette, *, steps: int = 10) -> str:
  light = _planet_light(sun.angle, sun.elevation, palette, steps=steps)
  if coverage:
    # Reduce direct lighting as the planet covers the Sun. Keep diffuse
    # fill on the face so the eyes and terrain survive totality.
    light = f'<g opacity="{1 - .75*coverage:.4f}">{light}</g>'
    light += oval(0, 0, RADIUS, RADIUS, palette.ink, .55 * coverage)
  return group(f"scale({26 / RADIUS:.8f})", light)
