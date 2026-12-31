"""Unified directional lighting, cast shadows, ring penumbrae, and eclipses."""

from __future__ import annotations

from dataclasses import dataclass
from math import acos, atan2, cos, hypot, pi, radians, sin, sqrt, tau

from .base import RADIUS
from .svg import SvgIds, group, path, pts_d
from .theme import ThemePalette, mix

_R_EXT = 360.0
RING_BANDS = (
    (244, 274, .23),
    (275, 331, .63),
    (345, 372, .46),
    (375.5, 381.5, .35),
    (383.5, 385.5, .27),
)


def _q(v: float) -> float:
  """Quantize floats to avoid signed-zero and IEEE-754 flip jitter at loop seams."""
  r = round(v, 8)
  return 0.0 if abs(r) < 1e-7 else r


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
  return lo if v < lo else (hi if v > hi else v)


def shadow_ink(palette: ThemePalette) -> str:
  """Return a palette-harmonized shadow color for dark and light themes."""
  return palette.ink if palette.mode == "dark" else mix(palette.ink, palette.cut_shadow, 0.22)


def ring_edges(inner: float, outer: float, angle: float, widening: float = 0.) -> tuple[float, float]:
  """Use the same radial profile for the visible ring and its cast shadow."""
  if not widening:
    return inner, outer
  extra = widening * (.5 + .5*cos(angle))
  return inner - .35*extra, outer + extra


def subsolar_focus(sun: Sun, reach: float) -> tuple[float, float]:
  """Place base gradient focus along the sunlit side without illuminating the night center."""
  sa = radians(sun.angle)
  if sun.elevation >= 0.0:
    dist = reach * sun.lateral
  else:
    dist = min(0.92 * RADIUS, reach * (sun.lateral + 0.55 * (-sun.elevation)))
  return round(dist * cos(sa), 1), round(dist * sin(sa), 1)


@dataclass(frozen=True)
class PlanetLightProfile:
  airless: bool
  twilight_attr: str | None
  twilight_op: float
  rim_attr: str
  rim_width: float
  rim_op: float
  night_dark: float
  night_light: float


DEFAULT_PROFILE = PlanetLightProfile(
    airless=False,
    twilight_attr="peach",
    twilight_op=0.16,
    rim_attr="rim_light",
    rim_width=4.0,
    rim_op=0.60,
    night_dark=0.81,
    night_light=0.55,
)

PLANET_PROFILES: dict[str, PlanetLightProfile] = {
    "mercury": PlanetLightProfile(True, None, 0.0, "sun_mid", 4.4, 0.66, 0.84, 0.58),
    "venus": PlanetLightProfile(False, "peach", 0.22, "sun_core", 5.0, 0.72, 0.80, 0.54),
    "earth": PlanetLightProfile(False, "peach", 0.20, "ice", 4.8, 0.74, 0.83, 0.56),
    "mars": PlanetLightProfile(False, "lava_apron", 0.20, "peach", 4.2, 0.62, 0.82, 0.56),
    "jupiter": PlanetLightProfile(False, "rose", 0.16, "blush_bright", 4.0, 0.58, 0.81, 0.55),
    "saturn": PlanetLightProfile(False, "peach", 0.16, "gold", 3.8, 0.56, 0.81, 0.55),
    "uranus": PlanetLightProfile(False, "periwinkle", 0.16, "ice", 4.0, 0.60, 0.80, 0.55),
    "neptune": PlanetLightProfile(False, "periwinkle", 0.18, "ice", 4.2, 0.64, 0.82, 0.56),
}


def _light_cap(level: float, elevation: float) -> str:
  """Project the visible region where the surface normal dot light >= level."""
  lateral = sqrt(max(0.0, 1.0 - elevation**2))
  cap = sqrt(max(0.0, 1.0 - level**2))
  centre = RADIUS * level * lateral
  rx, ry = RADIUS * cap * abs(elevation), RADIUS * cap
  if level * elevation >= cap * lateral:
    if elevation <= 0:
      return ""
    return f"M{centre:.4f} {-ry:.4f} a{rx:.4f} {ry:.4f} 0 1 1 0 {2*ry:.4f} a{rx:.4f} {ry:.4f} 0 1 1 0 {-2*ry:.4f}Z"
  if level * elevation <= -cap * lateral:
    return ""
  x = RADIUS * level / lateral
  y = sqrt(max(0.0, RADIUS**2 - x*x))
  # Join the visible small-circle arc to the matching arc of the limb.
  large = int(elevation > 0)
  edge = f"A{rx:.4f} {ry:.4f} 0 {large} {large} {x:.4f} {-y:.4f}" if rx >= .0001 else f"L{x:.4f} {-y:.4f}"
  return f"M{x:.4f} {y:.4f}{edge}A{RADIUS} {RADIUS} 0 0 1 {x:.4f} {y:.4f}Z"


def _terminator_region(
    level: float,
    elevation: float,
    *,
    radius: float = RADIUS,
    r_ext: float = _R_EXT,
) -> str:
  """Exact region where N·L <= level (Sun at +x), extended radially to ``r_ext``."""
  lat = sqrt(max(0.0, 1.0 - elevation * elevation))
  max_nl = 1.0 if elevation >= 0.0 else lat
  min_nl = -1.0 if elevation <= 0.0 else -lat
  if level >= max_nl - 1e-6:
    return (
        f"M{-r_ext:.2f} 0 A{r_ext:.2f} {r_ext:.2f} 0 1 0 {r_ext:.2f} 0 "
        f"A{r_ext:.2f} {r_ext:.2f} 0 1 0 {-r_ext:.2f} 0 Z"
    )
  if level <= min_nl + 1e-6:
    return ""
  cap = sqrt(max(0.0, 1.0 - level * level))
  centre = radius * level * lat
  rx = radius * cap * abs(elevation)
  ry = radius * cap
  if abs(level) >= lat - 1e-6:
    if elevation > 0.0 and level > 0.0:
      outer = (
          f"M{-r_ext:.2f} 0 A{r_ext:.2f} {r_ext:.2f} 0 1 1 {r_ext:.2f} 0 "
          f"A{r_ext:.2f} {r_ext:.2f} 0 1 1 {-r_ext:.2f} 0 Z"
      )
      inner = (
          f"M{centre:.3f} {-ry:.3f} a{rx:.3f} {ry:.3f} 0 1 0 0 {2*ry:.3f} "
          f"a{rx:.3f} {ry:.3f} 0 1 0 0 {-2*ry:.3f} Z"
      )
      return outer + inner
    if elevation < 0.0 and level < 0.0:
      return (
          f"M{centre:.3f} {-ry:.3f} a{rx:.3f} {ry:.3f} 0 1 1 0 {2*ry:.3f} "
          f"a{rx:.3f} {ry:.3f} 0 1 1 0 {-2*ry:.3f} Z"
      )
    return ""
  x = radius * level / lat
  y = sqrt(max(0.0, radius * radius - x * x))
  xe = x * (r_ext / radius)
  ye = y * (r_ext / radius)
  sweep_e = 1 if elevation > 0.0 else 0
  large_e = 1 if (level * elevation > 0.0) else 0
  large_o = 1 if x > 0.0 else 0
  if rx < 0.01:
    mid = f"L{x:.3f} {-y:.3f}"
  else:
    mid = f"A{rx:.3f} {ry:.3f} 0 {large_e} {sweep_e} {x:.3f} {-y:.3f}"
  return (
      f"M{x:.3f} {y:.3f}{mid}"
      f"L{xe:.2f} {-ye:.2f}"
      f"A{r_ext:.2f} {r_ext:.2f} 0 {large_o} 0 {xe:.2f} {ye:.2f}Z"
  )


def sunlit_rim_svg(
    sun: Sun,
    color: str,
    palette: ThemePalette | None = None,
    *,
    ry: float = RADIUS,
    width: float = 4.2,
    base_op: float = 0.65,
    fast_phase: float = 0.0,
    detail: str = "hero",
) -> str:
  """Tapered sunlit crescent rim centered strictly on ``sun.angle``."""
  hero = detail in ("hero", "full")
  el = sun.elevation
  t_vis = _clamp((0.96 - el) / 1.45)
  out = ""
  if t_vis > 0.02:
    half_deg = 42.0 + 44.0 * _clamp((0.25 - el) / 1.15)
    breathe = (0.90 + 0.10 * _q(sin(fast_phase))) if hero else 1.0
    op = _q(base_op * (0.28 + 0.72 * t_vis) * breathe)
    r_x = RADIUS - 1.8
    r_y = ry - 1.8 * (ry / RADIUS)
    y_ratio = ry / RADIUS
    n = 48 if hero else 24
    sa = radians(sun.angle)
    outer, inner = [], []
    for j in range(n + 1):
      u = j / n
      ang = sa + radians(-half_deg + 2.0 * half_deg * u)
      hw = width * (sin(pi * u) ** 1.35)
      ca, sn = cos(ang), sin(ang)
      outer.append((r_x * ca, r_y * sn))
      inner.append(((r_x - hw) * ca, (r_y - hw * y_ratio) * sn))
    out += path(pts_d(outer + inner[::-1]), color, op)

  # Subtle cool separation rim on the far night limb during backlit dark-mode phases.
  if palette is not None and palette.mode == "dark" and el < 0.1:
    back_t = _clamp((0.1 - el) / 0.8)
    sep_col = mix(palette.cut_shadow, palette.periwinkle, 0.45)
    r_x = RADIUS - 1.4
    r_y = ry - 1.4 * (ry / RADIUS)
    y_ratio = ry / RADIUS
    anti = radians(sun.angle + 180.0)
    half_d = 52.0 if hero else 58.0
    rim_w = 1.8 if hero else 3.2
    rim_op = 0.11 if hero else 0.18
    outer, inner = [], []
    for j in range(29):
      u = j / 28.0
      ang = anti + radians(-half_d + 2.0 * half_d * u)
      hw = rim_w * (sin(pi * u) ** 1.4)
      ca, sn = cos(ang), sin(ang)
      outer.append((r_x * ca, r_y * sn))
      inner.append(((r_x - hw) * ca, (r_y - hw * y_ratio) * sn))
    out += path(pts_d(outer + inner[::-1]), sep_col, _q(rim_op * back_t))
  return out


def _halftone(
    sun: Sun, ids: SvgIds, ink: str, rx: float, ry: float, *,
    pitch: float, levels: tuple[float, float], blur: float = 14., extent: int = 300,
) -> tuple[str, str]:
  """Keep a staggered print grid in body coordinates. Only its curved mask turns with the Sun."""
  hi, lo = (_terminator_region(level, sun.elevation, radius=rx, r_ext=1.2*extent) for level in levels)
  if not hi or hi == lo:
    return "", ""
  band = f'<path fill="white" d="{hi}"/>' + (f'<path fill="black" d="{lo}"/>' if lo else "")
  band = group(f"rotate({_q(sun.angle):.5f})", band)
  if ry != rx:
    band = group(f"scale(1 {ry/rx:.8f})", band)
  bounds = f'x="{-extent}" y="{-extent}" width="{2*extent}" height="{2*extent}"'
  defs = (
      f'<filter id="{ids.i("twi_blur")}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
      f'{bounds}><feGaussianBlur stdDeviation="{blur:g}"/></filter>'
      f'<mask id="{ids.i("twi_mask")}" maskUnits="userSpaceOnUse" {bounds}>'
      f'<rect {bounds} fill="black"/><g filter="{ids.url("twi_blur")}">{band}</g></mask>'
      f'<pattern id="{ids.i("halftone")}" patternUnits="userSpaceOnUse" width="10" height="10" '
      f'patternTransform="scale({pitch:.8f})" fill="{ink}">'
      '<circle cx="2.5" cy="2.5" r="1.6"/><circle cx="7.5" cy="7.5" r="1.6"/>'
      '</pattern>'
  )
  dots = (
      f'<ellipse rx="{rx}" ry="{ry:.2f}" fill="{ids.url("halftone")}" '
      f'fill-opacity=".28" mask="{ids.url("twi_mask")}"/>'
  )
  return defs, dots


def render_planet_lighting(
    sun: Sun,
    palette: ThemePalette,
    ids: SvgIds | None = None,
    *,
    slug: str = "",
    ry: float = RADIUS,
    detail: str = "hero",
    screen_scale: float = 1.,
    cast_shadows: str = "",
    ring_shadows: str = "",
    fast_phase: float = 0.0,
) -> str:
  """Render unified planetary terminator, twilight scattering, cast shadows, and rim."""
  ids = ids or SvgIds("pl_")
  hero = detail in ("hero", "full")
  prof = PLANET_PROFILES.get(slug, DEFAULT_PROFILE)
  sh_col = shadow_ink(palette)
  night_op = prof.night_dark if palette.mode == "dark" else prof.night_light
  oblate_scale = ry / RADIUS

  if prof.airless:
    tiers = (
        (0.24, 0.08), (0.14, 0.20), (0.05, 0.40),
        (-0.02, 0.65), (-0.09, 0.86), (-0.16, 1.00),
    )
    sigma = 7.0 if hero else 4.5
  else:
    tiers = (
        (0.42, 0.06), (0.28, 0.16), (0.16, 0.30), (0.06, 0.48),
        (-0.03, 0.68), (-0.12, 0.86), (-0.21, 1.00),
    )
    sigma = 13.0 if hero else 8.5

  # 1. Gentle spherical limb curvature falloff (keeps sunlit faces crisp & saturated).
  limb_id = ids.i("soft_limb")
  limb_max = 0.22 if palette.mode == "dark" else 0.15
  limb_svg = (
      f'<radialGradient id="{limb_id}" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="{RADIUS}">'
      f'<stop offset=".56" stop-color="{sh_col}" stop-opacity="0"/>'
      f'<stop offset=".88" stop-color="{sh_col}" stop-opacity="{limb_max * 0.35:.3f}"/>'
      f'<stop offset="1" stop-color="{sh_col}" stop-opacity="{limb_max:.3f}"/>'
      "</radialGradient>"
      + f'<ellipse rx="{RADIUS}" ry="{ry:.2f}" fill="url(#{limb_id})"/>'
  )

  # 2. Smooth extended Gaussian terminator (zero 8-bit contour rings, zero backlit donut).
  term_fid = ids.i("term_blur")
  defs = (
      f'<filter id="{term_fid}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
      f'x="-300" y="-300" width="600" height="600"><feGaussianBlur stdDeviation="{sigma:.2f}"/></filter>'
  )
  t_layers: list[str] = []
  prev = 0.0
  for lvl, target in tiers:
    d = _terminator_region(lvl, sun.elevation)
    op = (target - prev) / (1.0 - prev)
    if d:
      t_layers.append(f'<path fill="{sh_col}" fill-opacity="{op:.4f}" d="{d}"/>')
    prev = target
  term_inner = group(f"rotate({_q(sun.angle):.5f})", "".join(t_layers))
  if abs(oblate_scale - 1.0) > 1e-6:
    term_inner = group(f"scale(1 {oblate_scale:.8f})", term_inner)
  term_svg = f'<g filter="url(#{term_fid})">{term_inner}</g>'

  # 3. The print screen stays put while the twilight band sweeps across it.
  # The atmospheric tint and the ink use the same moving band.
  twi_svg = ""
  screen_defs, dots = _halftone(
      sun, ids, sh_col, RADIUS, ry, pitch=1. if hero else .4 / screen_scale,
      levels=(.13, -.09) if prof.airless else (.20, -.14),
  )
  defs += screen_defs
  if dots and hero and prof.twilight_attr:
    twi_col = getattr(palette, prof.twilight_attr)
    twi_svg = (
        f'<ellipse rx="{RADIUS}" ry="{ry:.2f}" fill="{twi_col}" '
        f'fill-opacity="{prof.twilight_op:.3f}" mask="{ids.url("twi_mask")}"/>'
    )

  # 4. Daylight-masked cast shadows (moon transits + ring shadows) inside the unified group.
  cast_bundle = (ring_shadows or "") + (cast_shadows or "")
  masked_casts = ""
  if cast_bundle:
    d_night = _terminator_region(0.10, sun.elevation)
    if d_night:
      dl_fid = ids.i("dl_blur")
      dl_mid = ids.i("dl_mask")
      dl_sigma = 18.0 if hero else 11.0
      night_el = group(f"rotate({_q(sun.angle):.5f})", f'<path fill="black" d="{d_night}"/>')
      if abs(oblate_scale - 1.0) > 1e-6:
        night_el = group(f"scale(1 {oblate_scale:.8f})", night_el)
      defs += (
          f'<filter id="{dl_fid}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
          f'x="-300" y="-300" width="600" height="600"><feGaussianBlur stdDeviation="{dl_sigma:.1f}"/></filter>'
          f'<mask id="{dl_mid}" maskUnits="userSpaceOnUse" x="-300" y="-300" width="600" height="600">'
          f'<rect x="-300" y="-300" width="600" height="600" fill="white"/>'
          f'<g filter="url(#{dl_fid})">{night_el}</g>'
          "</mask>"
      )
      masked_casts = f'<g mask="url(#{dl_mid})">{cast_bundle}</g>'
    else:
      masked_casts = cast_bundle

  # 5. Sunlit crescent rim aligned strictly to sun.angle.
  rim_col = getattr(palette, prof.rim_attr)
  rim_svg = sunlit_rim_svg(
      sun,
      rim_col,
      palette,
      ry=ry,
      width=prof.rim_width,
      base_op=prof.rim_op,
      fast_phase=fast_phase,
      detail=detail,
  )

  clip_id = ids.i("lit_clip")
  defs += f'<clipPath id="{clip_id}"><ellipse rx="{RADIUS}" ry="{ry:.2f}"/></clipPath>'
  unified_shadows = f'<g opacity="{night_op:.3f}">{term_svg}{dots}{masked_casts}</g>'
  return f'<defs>{defs}</defs><g clip-path="url(#{clip_id})">{limb_svg}{twi_svg}{unified_shadows}{rim_svg}</g>'


def _planet_light(
    direction: float,
    elevation: float,
    p: ThemePalette,
    *,
    steps: int = 64,
    ids: SvgIds | None = None,
    slug: str = "",
    ry: float = RADIUS,
    detail: str | None = None,
    cast_shadows: str = "",
    ring_shadows: str = "",
    fast_phase: float = 0.0,
) -> str:
  """Unified planetary day/night shading (replaces stacked cap polygons)."""
  resolved_detail = detail if detail is not None else ("hero" if steps >= 48 else "orrery")
  return render_planet_lighting(
      Sun(direction, elevation),
      p,
      ids,
      slug=slug,
      ry=ry,
      detail=resolved_detail,
      cast_shadows=cast_shadows,
      ring_shadows=ring_shadows,
      fast_phase=fast_phase,
  )


def ring_shadow_filter(
    umbra_d: str,
    palette: ThemePalette,
    ids: SvgIds,
    *,
    bounds: tuple[float, float, float, float],
    blur_std: float = 6.5,
    shadow_op: float | None = None,
) -> tuple[str, str, str]:
  """Build soft-penumbra ``feComposite operator='atop'`` ring shadow filter + lit mask."""
  bx, by, bw, bh = bounds
  sh_col = shadow_ink(palette)
  op = shadow_op if shadow_op is not None else (0.84 if palette.mode == "dark" else 0.62)
  sh_id = ids.i("rsh_path")
  flt_id = ids.i("rsh_flt")
  msh_id = ids.i("rsh_mpath")
  mblur_id = ids.i("rsh_mblur")
  lit_mask_id = ids.i("rsh_lit_mask")
  defs = (
      f'<path id="{msh_id}" d="{umbra_d}"/>'
      f'<path id="{sh_id}" d="{umbra_d}" fill="{sh_col}" fill-opacity="{op:.3f}"/>'
      f'<filter id="{flt_id}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
      f'x="{bx:.0f}" y="{by:.0f}" width="{bw:.0f}" height="{bh:.0f}">'
      f'<feImage href="#{sh_id}" result="raw"/>'
      f'<feGaussianBlur in="raw" stdDeviation="{blur_std:.2f}" result="blur"/>'
      f'<feComposite in="blur" in2="SourceGraphic" operator="atop"/>'
      "</filter>"
      f'<filter id="{mblur_id}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
      f'x="{bx:.0f}" y="{by:.0f}" width="{bw:.0f}" height="{bh:.0f}">'
      f'<feGaussianBlur stdDeviation="{blur_std:.2f}"/>'
      "</filter>"
      f'<mask id="{lit_mask_id}" maskUnits="userSpaceOnUse" '
      f'x="{bx:.0f}" y="{by:.0f}" width="{bw:.0f}" height="{bh:.0f}">'
      f'<rect x="{bx:.0f}" y="{by:.0f}" width="{bw:.0f}" height="{bh:.0f}" fill="white"/>'
      f'<use href="#{msh_id}" fill="black" filter="url(#{mblur_id})"/>'
      "</mask>"
  )
  return defs, flt_id, lit_mask_id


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
    return sqrt(max(0.0, 1.0 - self.elevation**2))

  def project(self, x: float, y: float, z: float) -> tuple[float, float, float]:
    """Return two sky-plane coordinates as seen from the Sun, and sunward distance."""
    a = radians(self.angle)
    along = x * cos(a) + y * sin(a)
    return (
        self.elevation * along - self.lateral * z,
        y * cos(a) - x * sin(a),
        self.lateral * along + self.elevation * z,
    )

  def moon_eclipse_info(self, x: float, y: float, z: float, radius: float) -> tuple[float, float, float]:
    """Return ``(coverage, u, v)`` of a moon relative to the planet's parallel shadow."""
    u, v, depth = self.project(x, y, z)
    distance = hypot(u, v)
    if radius <= 0 or depth >= 0 or distance >= RADIUS + radius:
      return 0.0, u, v
    if distance <= RADIUS - radius:
      return 1.0, u, v
    offset = (distance**2 + radius**2 - RADIUS**2) / (2.0 * distance)
    chord = sqrt(max(0.0, radius**2 - offset**2))
    area = radius**2 * acos(max(-1.0, min(1.0, offset / radius)))
    area += RADIUS**2 * acos(max(-1.0, min(1.0, (distance - offset) / RADIUS))) - distance * chord
    return _clamp(area / (pi * radius**2)), u, v

  def eclipse(
      self,
      x: float,
      y: float,
      z: float,
      radius: float,
      ink: str,
      *,
      ids: SvgIds | None = None,
      oblate: float = 1.0,
      steps: int = 96,
      detail: str = "hero",
  ) -> tuple[str, float]:
    """Return the distance-calibrated moon shadow SVG on the globe and moon eclipse coverage."""
    u, v, depth = self.project(x, y, z)
    distance = hypot(u, v)
    if radius <= 0:
      return "", 0.0
    if depth < 0:
      coverage, _, _ = self.moon_eclipse_info(x, y, z, radius)
      return "", coverage

    surf_dist = max(0.0, depth - RADIUS)
    pen_frac = max(0.15, min(0.32, 0.13 + 0.09 * (surf_dist / RADIUS)))
    r_pen = radius * (1.0 + 1.08 * pen_frac)
    if distance >= RADIUS + r_pen:
      return "", 0.0

    sa = radians(self.angle)
    lat = self.lateral
    Lx, Ly, Lz = lat * cos(sa), lat * sin(sa), self.elevation
    e1x, e1y, e1z = self.elevation * cos(sa), self.elevation * sin(sa), -lat
    e2x, e2y, e2z = -sin(sa), cos(sa), 0.0
    inv_e2 = 1.0 / (oblate * oblate)
    r2 = float(RADIUS * RADIUS)
    a_coeff = Lx * Lx + Ly * Ly * inv_e2 + Lz * Lz
    n_steps = steps if detail in ("hero", "full") else max(40, steps // 2)

    def cast_disc(r_disc: float) -> tuple[str, tuple[float, float, float, float] | None]:
      left: list[tuple[float, float]] = []
      right: list[tuple[float, float]] = []
      paths: list[str] = []
      min_x = min_y = 1e9
      max_x = max_y = -1e9

      def hit_du(dv: float, du: float):
        px = x + du * e1x + dv * e2x
        py = y + du * e1y + dv * e2y
        pz = z + du * e1z + dv * e2z
        b_coeff = px * Lx + py * Ly * inv_e2 + pz * Lz
        c_coeff = px * px + py * py * inv_e2 + pz * pz - r2
        disc = b_coeff * b_coeff - a_coeff * c_coeff
        if disc < 0.0:
          return None
        s = (b_coeff - sqrt(disc)) / a_coeff
        if s <= 0.0:
          return None
        qx, qy, qz = px - s * Lx, py - s * Ly, pz - s * Lz
        return (qx, qy, qz) if qz >= 0.0 else None

      for i in range(n_steps + 1):
        ang = pi * i / n_steps
        dv = r_disc * cos(ang)
        half_u = r_disc * sin(ang)
        h_lo = hit_du(dv, -half_u)
        h_hi = hit_du(dv, half_u)
        h_mid = hit_du(dv, 0.0)
        if h_lo is None and h_hi is None and h_mid is None:
          found = None
          for t_s in (-0.6, -0.3, 0.3, 0.6):
            ht = hit_du(dv, t_s * half_u)
            if ht is not None:
              found = (t_s * half_u, ht)
              break
          if found is None:
            if len(left) > 1:
              paths.append(pts_d(left + right[::-1]))
            left, right = [], []
            continue
          seed_u, seed_h = found
        else:
          seed_u, seed_h = (
              (0.0, h_mid) if h_mid is not None else ((-half_u, h_lo) if h_lo is not None else (half_u, h_hi))
          )

        def refine(u_good: float, u_bad: float, p_good):
          lo_u, hi_u, best = u_good, u_bad, p_good
          for _ in range(10):
            mu = 0.5 * (lo_u + hi_u)
            hm = hit_du(dv, mu)
            if hm is not None:
              lo_u, best = mu, hm
            else:
              hi_u = mu
          return best

        p_l = h_lo if h_lo is not None else refine(seed_u, -half_u, seed_h)
        p_r = h_hi if h_hi is not None else refine(seed_u, half_u, seed_h)
        left.append((p_l[0], p_l[1]))
        right.append((p_r[0], p_r[1]))
        min_x = min(min_x, p_l[0], p_r[0])
        max_x = max(max_x, p_l[0], p_r[0])
        min_y = min(min_y, p_l[1], p_r[1])
        max_y = max(max_y, p_l[1], p_r[1])
      if len(left) > 1:
        paths.append(pts_d(left + right[::-1]))
      if not paths:
        return "", None
      return "".join(paths), (min_x, min_y, max_x, max_y)

    r_umb = radius * max(0.50, 1.0 - 0.25 * pen_frac)
    d_pen, b_pen = cast_disc(r_pen)
    if not d_pen or b_pen is None:
      return "", 0.0
    d_umb, b_umb = cast_disc(r_umb)

    ids = ids or SvgIds(f"msh_{abs(round(x))}_{abs(round(y))}_")
    sig_pen = max(2.2, radius * pen_frac * 0.85)
    sig_umb = max(1.4, radius * pen_frac * 0.42)
    pad_p = sig_pen * 3.2 + 4.0
    px0 = max(-260.0, b_pen[0] - pad_p)
    py0 = max(-260.0, b_pen[1] - pad_p)
    px1 = min(260.0, b_pen[2] + pad_p)
    py1 = min(260.0, b_pen[3] + pad_p)

    fid_pen = ids.i("pen")
    defs = (
        f'<filter id="{fid_pen}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
        f'x="{px0:.1f}" y="{py0:.1f}" width="{max(1.0, px1 - px0):.1f}" height="{max(1.0, py1 - py0):.1f}">'
        f'<feGaussianBlur stdDeviation="{sig_pen:.2f}"/></filter>'
    )
    body = f'<path fill="{ink}" fill-opacity="0.42" d="{d_pen}" filter="url(#{fid_pen})"/>'
    if d_umb and b_umb is not None:
      pad_u = sig_umb * 3.2 + 4.0
      ux0 = max(-260.0, b_umb[0] - pad_u)
      uy0 = max(-260.0, b_umb[1] - pad_u)
      ux1 = min(260.0, b_umb[2] + pad_u)
      uy1 = min(260.0, b_umb[3] + pad_u)
      fid_umb = ids.i("umb")
      defs += (
          f'<filter id="{fid_umb}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
          f'x="{ux0:.1f}" y="{uy0:.1f}" width="{max(1.0, ux1 - ux0):.1f}" height="{max(1.0, uy1 - uy0):.1f}">'
          f'<feGaussianBlur stdDeviation="{sig_umb:.2f}"/></filter>'
      )
      body += f'<path fill="{ink}" d="{d_umb}" filter="url(#{fid_umb})"/>'
    return f"<defs>{defs}</defs>{body}", 0.0

  def ring_umbra_d(self, ratio: float, scale: float, *, max_r: float = 460, oblate: float = 1.0,
                   steps: int = 180) -> str:
    """Return the antisolar planet shadow polygon on the ring plane, closed inside the globe."""
    if scale <= 0:
      return ""
    rise = sqrt(1.0 - ratio**2)
    a, b, sx = self.project(1, 0, 0)
    c, d, sy = self.project(0, ratio, rise)
    determinant = a * d - b * c
    if oblate != 1.0:
      det_eff = determinant / sqrt(
          max(1e-12, oblate * oblate * max(0.0, 1.0 - determinant * determinant) + determinant * determinant)
      )
    else:
      det_eff = determinant
    bearing = atan2(-sy, -sx)
    points = []
    for i in range(steps + 1):
      t = pi * (i / steps - 0.5)
      r = min(max_r, RADIUS / (scale * max(1e-6, hypot(sin(t), det_eff * cos(t)))))
      points.append((r * cos(t + bearing), ratio * r * sin(t + bearing)))
    # Close smoothly inside the opaque globe so penumbra blur never softens inner ring edges.
    inner_r = RADIUS * 0.85 / scale
    for i in range(1, 16):
      t = pi * (0.5 + i / 16.0)
      points.append((inner_r * cos(t + bearing), ratio * inner_r * sin(t + bearing)))
    return pts_d(points)

  def ring_shadows(
      self,
      ratio: float,
      scale: float,
      ink: str,
      *,
      bands=None,
      max_r: float = 460,
      steps: int = 180,
      oblate: float = 1.0,
      ids: SvgIds | None = None,
      blur_std: float = 2.0,
      refine_edges: bool = False,
  ) -> tuple[str, str]:
    """Project ring bands onto the oblate/spherical globe via exact 3D ray-ellipsoid intersection."""
    if scale <= 0:
      return "", ""
    ring_bands = RING_BANDS if bands is None else bands
    rise = sqrt(max(0.0, 1.0 - ratio * ratio))
    sa = radians(self.angle)
    lat = self.lateral
    Lx, Ly, Lz = lat * cos(sa), lat * sin(sa), self.elevation
    ring_n_dot_l = -rise * Ly + ratio * Lz
    globe = ""
    if abs(ring_n_dot_l) >= 1e-4:
      inv_e2 = 1.0 / (oblate * oblate)
      r2 = float(RADIUS * RADIUS)
      a_coeff = Lx * Lx + Ly * Ly * inv_e2 + Lz * Lz

      def hit(rr: float, th: float):
        ct, st = cos(th), sin(th)
        px, py, pz = rr * ct, rr * ratio * st, rr * rise * st
        b_coeff = px * Lx + py * Ly * inv_e2 + pz * Lz
        c_coeff = px * px + py * py * inv_e2 + pz * pz - r2
        disc = b_coeff * b_coeff - a_coeff * c_coeff
        if disc < 0.0:
          return None
        s = (b_coeff - sqrt(disc)) / a_coeff
        if s <= 0.0:
          return None
        return (px - s * Lx, py - s * Ly, pz - s * Lz)

      parts: list[str] = []
      for r_in, r_out, op, *widening in ring_bands:
        if op <= 0.0:
          continue
        outer_pts: list[tuple[float, float]] = []
        inner_pts: list[tuple[float, float]] = []
        band_paths: list[str] = []
        def sample(th):
          ri, ro = ring_edges(r_in, r_out, th, *widening)
          ri, ro = ri * scale, ro * scale
          hi, ho = hit(ri, th), hit(ro, th)
          visible = (hi is not None and hi[2] >= 0., ho is not None and ho[2] >= 0.)
          return th, ri, ro, hi, ho, visible

        def between(left, right, depth):
          # Close a grazing shadow where each edge actually vanishes. A
          # uniform azimuth step can span tens of pixels at tangency.
          if depth and left[-1] != right[-1]:
            mid = sample((left[0] + right[0]) * .5)
            yield from between(left, mid, depth - 1)
            yield from between(mid, right, depth - 1)
          else:
            yield right

        def samples():
          previous = sample(0.)
          yield previous
          for k in range(1, steps + 1):
            current = sample(tau * k / steps)
            if refine_edges and current[-1] != previous[-1]:
              yield from between(previous, current, 14)
            else:
              yield current
            previous = current

        for th, ri, ro, hi, ho, (oki, oko) in samples():
          if oki or oko:
            def refine_r(r_good: float, r_bad: float, p_good):
              lo_r, hi_r, best = r_good, r_bad, p_good
              for _ in range(18 if refine_edges else 10):
                mr = 0.5 * (lo_r + hi_r)
                hm = hit(mr, th)
                if hm is not None and hm[2] >= 0.0:
                  lo_r, best = mr, hm
                else:
                  hi_r = mr
              return best

            p_in = hi if oki else refine_r(ro, ri, ho)
            p_out = ho if oko else refine_r(ri, ro, hi)
            inner_pts.append((p_in[0], p_in[1]))
            outer_pts.append((p_out[0], p_out[1]))
          else:
            if len(inner_pts) > 1:
              band_paths.append(pts_d(outer_pts + inner_pts[::-1]))
            inner_pts, outer_pts = [], []
        if len(inner_pts) > 1:
          band_paths.append(pts_d(outer_pts + inner_pts[::-1]))
        if band_paths:
          parts.append(f'<path fill="{ink}" fill-opacity="{op:.3f}" d="{"".join(band_paths)}"/>')
      if parts:
        ids = ids or SvgIds("rs_")
        fid = ids.i("rsh_blur")
        defs = (
            f'<filter id="{fid}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
            f'x="-260" y="-260" width="520" height="520">'
            f'<feGaussianBlur stdDeviation="{blur_std:.2f}"/></filter>'
        )
        globe = f'<defs>{defs}</defs><g filter="url(#{fid})">{"".join(parts)}</g>'
    umbra_d = self.ring_umbra_d(ratio, scale, max_r=max_r, oblate=oblate)
    return globe, (path(umbra_d, ink, 0.84) if umbra_d else "")


# Projected surface normal dot Sun direction, cumulative shadow opacity.
MOON_TIERS = ((.90, .05), (.72, .13), (.50, .21), (.26, .32), (.12, .44), (0., .67), (-.12, 1.))


def daylight_bands(sun: Sun, ink: str, tiers=MOON_TIERS) -> str:
  """Shade a radius-24 body. Composite nested caps to reach each target opacity."""
  layers = []
  prev = 0.
  for level, target in tiers:
    d = _terminator_region(level, sun.elevation, radius=24., r_ext=48.)
    if d:
      op = (target - prev) / (1. - prev)
      layers.append(f'<path fill="{ink}" fill-opacity="{op:.4f}" d="{d}"/>')
    prev = target
  return group(f"rotate({_q(sun.angle):.5f})", "".join(layers))


def moon_light(
    sun: Sun,
    coverage: float,
    palette: ThemePalette,
    *,
    steps: int = 10,
    ids: SvgIds | None = None,
    eclipse_info: tuple[float, float, float] | None = None,
    blood_moon: bool = False,
    screen_radius: float = 24.,
    detail: str = "hero",
) -> str:
  """Shade the moon in local coordinates, using its projected SVG radius for the dot spacing."""
  del steps
  ids = ids or SvgIds("ml_")
  hero = detail in ("hero", "full")
  r_m = 24.0
  r_ext = 48.0
  sh_col = shadow_ink(palette)

  sigma = 2.4 if hero else 1.6
  fid = ids.i("mterm")
  defs = (
      f'<filter id="{fid}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
      f'x="-48" y="-48" width="96" height="96"><feGaussianBlur stdDeviation="{sigma:.2f}"/></filter>'
  )
  term_svg = f'<g filter="url(#{fid})">{daylight_bands(sun, sh_col)}</g>'

  # Sprites are drawn at radius 24. Give the smallest moons a five-pixel
  # repeat at 4K and let larger moons carry a little more of the print grain.
  pitch = max(.32, 6. / max(screen_radius, .1))
  screen_defs, dots = _halftone(
      sun, ids, sh_col, r_m, r_m, pitch=pitch, levels=(.24, -.12), blur=1.6, extent=36,
  )
  defs += screen_defs

  ecl_svg = ""
  blood_svg = ""
  cov = _clamp(coverage)
  if cov > 0.0:
    blood_col = mix(palette.lava_apron, palette.rust, 0.45) if blood_moon else ""
    if cov >= 0.999 or eclipse_info is None:
      ecl_svg = f'<circle r="{r_ext:.1f}" fill="{sh_col}" fill-opacity="{1.0 if cov >= 0.999 else cov:.3f}"/>'
      if blood_moon:
        blood_svg = f'<circle r="{r_m + 2:.1f}" fill="{blood_col}" fill-opacity="{0.24 * cov:.3f}"/>'
    else:
      u_off, v_off, moon_r = eclipse_info
      sc_m = r_m / max(1e-3, moon_r)
      dist = max(1e-6, hypot(u_off, v_off))
      r_u = RADIUS * sc_m
      gx, gy = u_off * sun.elevation, v_off
      gn = hypot(gx, gy)
      if gn < 1e-4:
        ecl_svg = f'<circle r="{r_ext:.1f}" fill="{sh_col}" fill-opacity="{cov:.3f}"/>'
        if blood_moon:
          blood_svg = f'<circle r="{r_m + 2:.1f}" fill="{blood_col}" fill-opacity="{0.24 * cov:.3f}"/>'
      else:
        d_edge = r_u - dist * sc_m
        cx_s = -(gx / gn) * (r_u - d_edge)
        cy_s = -(gy / gn) * (r_u - d_edge)
        efid = ids.i("mecl_b")
        defs += (
            f'<filter id="{efid}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB" '
            f'x="-48" y="-48" width="96" height="96"><feGaussianBlur stdDeviation="3.6"/></filter>'
        )
        ecl_svg = group(
            f"rotate({_q(sun.angle):.5f})",
            f'<circle cx="{cx_s:.2f}" cy="{cy_s:.2f}" r="{r_u:.2f}" fill="{sh_col}" filter="url(#{efid})"/>',
        )
        if blood_moon:
          blood_svg = group(
              f"rotate({_q(sun.angle):.5f})",
              f'<circle cx="{cx_s:.2f}" cy="{cy_s:.2f}" r="{r_u:.2f}" fill="{blood_col}" '
              f'fill-opacity="{0.24 * cov:.3f}" filter="url(#{efid})"/>',
          )

  # Sunlit crescent rim highlight on the moon (dims naturally into eclipse).
  rim_svg = ""
  if cov < 0.98:
    el = sun.elevation
    t_vis = _clamp((0.95 - el) / 1.45) * (1.0 - cov)
    if t_vis > 0.04:
      half_deg = 48.0 + 36.0 * _clamp((0.25 - el) / 1.15)
      sa = radians(sun.angle)
      rim = r_m - .8
      outer, inner = [], []
      for j in range(25):
        u = j / 24.0
        ang = sa + radians(-half_deg + 2.0 * half_deg * u)
        hw = 2.0 * (sin(pi * u) ** 1.3)
        ca, sn = cos(ang), sin(ang)
        outer.append((rim * ca, rim * sn))
        inner.append(((rim - hw) * ca, (rim - hw) * sn))
      rim_svg = path(pts_d(outer + inner[::-1]), palette.rim_light, _q(0.55 * t_vis))

  max_op = 0.72 if palette.mode == "dark" else 0.54
  return (
      f"<defs>{defs}</defs>"
      f'<g opacity="{max_op:.3f}">{term_svg}{dots}{ecl_svg}</g>'
      f"{blood_svg}{rim_svg}"
  )
