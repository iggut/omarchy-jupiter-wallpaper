"""Venus — luminous golden-marble super-rotating cloud deck & polar S-dipoles.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Luminous sunlit Venetian-marble sulfuric cloud canopy (gold, peach, buttercream
  & warm umber) carved with crisp cutout grooves — never murky or black.
- 11 continuous retrograde (westward) spherical-projected cloud ribbons with
  planetary-scale Y-shaped UV-absorber chevron, Kelvin-Helmholtz wave hooks,
  counter-eddies, and tapered curl accents.
- Optimized ``project()`` loops precomputing reciprocal roll radii and reusing
  strip paths so hero craft stays blazing fast.
- Foreshortened north & south polar dipole vortices with luminous golden collars
  and staggered-lifetime tapered spiral ribbons (8 s fast clock).
- Dynamic sun-aligned golden-ivory atmospheric scattering limb crescent.
"""

from __future__ import annotations

from math import ceil, copysign, cos, exp, pi, sin, sqrt, tau
from pathlib import Path

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..geometry import SYSTEM_FRAMES
from ..lighting import Sun, subsolar_focus
from ..orbits import orbit_frame
from ..surface import jet_stroke
from ..svg import SvgIds, oval, path, pts_d, render_cut_grad
from ..theme import ThemePalette, mix

STARS = (
    (718, 412, 5.8),
    (790, 344, 3.4),
    (912, 286, 3.0),
    (1122, 344, 4.6),
    (1208, 452, 5.4),
    (1176, 574, 3.6),
)

# latitude height, half width, arc travelled per turn (retrograde < 0), phase, amp, wash attr
VENUS_BELTS = [
    (-186, 4.2, -88, 0.7, 0.42, "sun_core"),
    (-160, 7.6, -110, 2.2, 0.68, "gold"),
    (-124, 12.2, -138, 4.1, 0.94, "peach"),
    (-82, 10.6, -154, 1.5, 1.00, "storm_rim"),
    (-38, 15.0, -172, 3.3, 1.00, "gold"),
    (8, 12.6, -164, 5.1, 0.96, "peach"),
    (52, 11.0, -142, 2.6, 0.84, "gold"),
    (94, 9.8, -120, 0.4, 0.68, "storm_rim"),
    (138, 8.2, -98, 3.9, 0.50, "peach"),
    (166, 6.4, -92, 2.2, 0.43, "gold"),
    (192, 4.0, -78, 4.1, 0.31, "sun_core"),
]


def _q(v: float) -> float:
  return 0.0 if abs(v) < 1e-7 else round(v, 8)


def _venus_current(i: int, w_slow: float, cut_url: str, pal: ThemePalette, detail: str) -> str:
  hero = detail == "hero"
  height, half, travel, ph, amp, wash_attr = VENUS_BELTS[i]
  rho = sqrt(max(1.0, RADIUS * RADIUS - height * height))
  inv_rho = 1.0 / rho
  limb = pi * rho * 0.5
  circ = tau * rho
  abs_tr = abs(travel)
  n_waves = max(3, round(circ / abs_tr))
  step = circ / n_waves
  r2 = float(RADIUS * RADIUS)

  rolls = []
  accents = []
  flip = 1.0 if i in (1, 3, 5, 7) else -1.0
  # Co-rotate clouds westward (retrograde) at Venus's full 360° cloud-deck spin rate.
  for side, offset in ((-1, 0.0), (1, 0.5)):
    for k in range(n_waves):
      lon0_co = tau * (k + offset) / n_waves + ph / n_waves
      lon0_co += 0.038 * (tau / n_waves) * sin(3.0 * lon0_co + side + ph)
      lon_s = ((lon0_co - w_slow + pi) % tau) - pi
      for wrap in (0.0, -tau, tau):
        u0 = rho * (lon_s + wrap)
        if abs(u0) > limb + step:
          continue
        life = 0.5 + 0.5 * sin(3.0 * lon0_co + 1.4 * ph + side * 1.2 + w_slow)
        bend = 0.5 + 0.5 * cos(7.0 * lon0_co - ph + side + w_slow)
        reach = (0.14 + 0.095 * bend) * step
        depth = (4.6 + 3.8 * life + 3.0 * bend) * amp
        strength = (0.55 + 4.90 * life ** 1.8) * side * flip
        v0 = side * (half + depth * (-0.01 + 0.16 * cos(5.0 * lon0_co + w_slow + ph)))
        inv_rx = 1.0 / reach
        inv_ry = 1.0 / depth
        rolls.append((u0, v0, reach, depth, inv_rx, inv_ry, 2.35 * reach, strength))
        accents.append((u0, v0, reach, strength, lon0_co))
        if (i, side) in ((2, 1), (3, -1), (4, -1), (5, 1), (6, -1)):
          r_rx = 0.48 * reach
          r_ry = 0.68 * depth
          rolls.append((u0 - reach * 0.90, v0 * 0.92, r_rx, r_ry, 1.0 / r_rx, 1.0 / r_ry, 2.35 * r_rx, -0.52 * strength))

  lat_fac = 1.0 - min(1.0, abs(height + 10.0) / RADIUS)
  chev_amp = 24.0 * amp * (lat_fac ** 1.15)
  _cos, _sin, _exp, _sqrt = cos, sin, exp, sqrt
  _rolls = rolls

  def project(u: float, v: float) -> tuple[float, float]:
    for u0, v0, rx, ry, inv_rx, inv_ry, bound, turn in _rolls:
      du = u - u0
      if -bound < du < bound:
        a = du * inv_rx
        b = (v - v0) * inv_ry
        theta = turn * _exp(-1.90 * (a * a + b * b))
        cs, sn = _cos(theta), _sin(theta)
        u = u0 + rx * (a * cs - b * sn)
        v = v0 + ry * (a * sn + b * cs)
    lon = u * inv_rho
    z = _cos(lon)
    if z < 0.0:
      z = 0.0
    lon_co = lon + w_slow
    q = n_waves * lon_co + ph
    chevron = chev_amp * _sin(2.0 * lon_co + ph * 0.45)
    swell = (
        3.1 * _sin(6.0 * lon_co + ph * 0.7)
        + 1.45 * _sin(13.0 * lon_co - ph)
        + 0.92 * _sin(2.0 * q + 0.05 * v)
        + 0.42 * _sin(29.0 * lon_co + ph)
    )
    width = 1.0 + 0.19 * _sin(q + 0.6) + 0.13 * _cos(9.0 * lon_co + ph) + 0.08 * _sin(3.0 * q)
    y = height + (v * width + chevron + amp * swell) * (0.72 + 0.28 * z) - 0.08 * rho * (1.0 - z)
    xr = r2 - y * y
    base_x = _sqrt(xr) if xr > 0.0 else 0.0
    x = base_x * _sin(lon)
    if abs(u) > limb:
      x = copysign(base_x + abs(u) - limb, u)
    return x, y

  steps = ceil((limb + 4.0) * (1.7 if hero else 0.36))
  span_u = 2.0 * limb + 8.0
  inv_steps = span_u / steps
  edge = [(-limb - 4.0) + j * inv_steps for j in range(steps + 1)]
  strip = [project(u, -half) for u in edge] + [project(u, half) for u in reversed(edge)]
  strip_d = pts_d(strip)

  # Luminous golden-cream cloud ribbons carved over the warm honey-ivory deck
  band_col = getattr(pal, wash_attr) if wash_attr is not None else pal.gold
  res = path(strip_d, band_col, 0.84 if i % 2 == 0 else 0.72)
  res += path(strip_d, cut_url, 0.14 if i % 2 == 0 else 0.09)

  if hero:
    hi_col = mix(pal.sun_core, pal.gold, 0.28)
    sh_col = mix(pal.peach, pal.ridge_dark, 0.76)
    uv_col = mix(pal.ridge_dark, pal.ink, 0.24)
    crest_col = mix(pal.sun_core, pal.blush_bright, 0.30)
    if i not in (0, 10):
      for u0, v0, rx, turn, lon0_co in accents:
        side = copysign(1.0, v0)
        wind = copysign(1.0, turn) * side
        length = rx * 2.12
        strength = 0.48 + 0.52 * sin(4.0 * lon0_co + w_slow + ph)
        outer, inner = [], []
        n_curl = 68
        for j in range(n_curl + 1):
          t = j / n_curl
          taper = sin(t * pi) ** 1.25
          u = u0 + wind * length * (t - 0.36)
          v = side * (half - taper * (1.6 + 0.22 * half + 0.48 * cos(t * 8.0 - w_slow)))
          h = taper * (0.40 + 0.12 * half + 0.78 * strength)
          outer.append(project(u, v - side * h))
          inner.append(project(u, v + side * h))
        ink, op = (hi_col, 0.42 + 0.36 * strength) if side < 0 else (sh_col, 0.30 + 0.40 * strength)
        res += path(pts_d(outer + inner[::-1]), ink, op)
        # Trace the folded edge through the same westward-moving rolls.
        # The bright tops break into long streaks at middle latitudes.
        run = wind * rx
        edge_v = side * half
        res += jet_stroke(project, [
            (u0 - 1.8*run, edge_v - side, 0), (u0 - .48*run, edge_v, .88),
            (u0, edge_v, 1.1), (u0 + .7*run, edge_v + side, .66),
            (u0 + (1.4 + strength)*run, edge_v, 0),
        ], uv_col, .35 + .24*strength, steps=14)
        if side < 0:
          res += jet_stroke(project, [
              (u0 + .15*run, edge_v - 2, 0), (u0 + .70*run, edge_v - 2.9, 1.4),
              (u0 + 1.27*run, edge_v - 3.8, 1.1), (u0 + 2.55*run, edge_v - 2, 0),
          ], pal.sun_core, .55 + .26*strength, steps=10)
    # Warped UV-absorber umber shear ribbons + luminous buttercream cloud crests
    if i in (2, 3, 4, 5, 6, 7):
      for k in range(n_waves):
        lon_c_co = tau * (k + 0.25) / n_waves + ph / n_waves
        lon_c = ((lon_c_co - w_slow + pi) % tau) - pi
        for wrap in (0.0, -tau, tau):
          c = rho * (lon_c + wrap)
          if abs(c) > limb + step:
            continue
          swoop = 0.52 + 0.48 * sin(4.0 * lon_c_co + ph)
          width = step * 0.30
          a_pts, b_pts, ca, cb = [], [], [], []
          for j in range(49):
            t = j / 24.0 - 1.0
            u = c + width * t
            v = half * (0.12 + 0.28 * sin(2.8 * t + ph + w_slow))
            h = (1.0 - t * t) ** 1.9 * half * 0.19
            a_pts.append(project(u, v - h))
            b_pts.append(project(u, v + h))
            vc = -half * (0.36 - 0.20 * cos(2.6 * t - ph + w_slow))
            hc = (1.0 - t * t) ** 1.8 * half * 0.14
            ca.append(project(u, vc - hc))
            cb.append(project(u, vc + hc))
          res += path(pts_d(a_pts + b_pts[::-1]), uv_col, 0.24 + 0.28 * swoop)
          res += path(pts_d(ca + cb[::-1]), crest_col, 0.26 + 0.36 * swoop)
          # Venus Express shows a mottled, convective equatorial region
          # in UV. Break the dark streak into little scalloped cells.
          if i in (4, 5, 6):
            bloom = sin(lon_c_co * 3 + ph + w_slow)
            res += jet_stroke(project, [
                (c - 48, half, 0), (c - 12, half + 3, 5 + bloom),
                (c + 14, half + 4 + 3*bloom, 3), (c + 40, half + 5, 0),
            ], pal.ridge_dark, .23 + .1*bloom, steps=9)
            for cell in range(6):
              phase = lon_c_co * 3 + ph + 1.8*cell
              u = c + (cell - 2.3)*9.4 + 4.1*cos(phase)
              v = half + 4.8 + 4.0*sin(phase + w_slow)
              r = 1.4 + .95*cos(phase - w_slow)
              res += jet_stroke(project, [
                  (u - 4.2*r, v + 0.9, 0), (u - .8*r, v, r * 0.85),
                  (u + .5*r, v - .25, .68*r), (u + 2.4*r, v - 0.9, 0),
              ], uv_col, .20 + .18*swoop, steps=4)
              res += jet_stroke(project, [
                  (u - 3.2*r, v - .4, 0), (u - .8*r, v - r * 0.9 - .5, .68),
                  (u + 1.2*r, v - r * 0.8, 0),
              ], pal.sun_core, .48, steps=3)
  return res


def _polar_collar_dipole(cy: float, y_squash: float, w_slow: float, w_fast: float, cut_url: str, pal: ThemePalette, detail: str, *, south: bool = False) -> str:
  """Mini-GRS polar S-dipole vortex: 2-crest collar + staggered spiral ribbons."""
  hero = detail == "hero"
  n = 112 if hero else 36
  col_dark = mix(pal.peach, pal.ridge_dark, 0.46)
  phase_off = pi * 0.6 if south else 0.0
  spin_dir = -1.0 if south else 1.0
  rx_scale = 0.86 if south else 1.0
  crests = (
      (pi + 0.15 * cos(w_fast + phase_off), 0.38, 5.2, 2.1 + 0.8 * sin(w_fast + phase_off)),
      (0.10 + 0.16 * cos(w_fast + 1.5 + phase_off), 0.34, 4.6, 1.8 + 0.7 * cos(w_fast + phase_off)),
  )

  def cpt(t: float, v: float) -> tuple[float, float]:
    for center, reach, depth, turn in crests:
      a = ((t - center + pi) % tau - pi) / reach
      b = v / depth
      ang = turn * exp(-1.8 * (a * a + b * b))
      cs, sn = cos(ang), sin(ang)
      t += reach * (a * (cs - 1) - b * sn)
      v = depth * (a * sn + b * cs)
    r = (88.0 * rx_scale) + v + 2.8 * cos(2 * (t - spin_dir * w_slow)) + 1.6 * sin(5 * (t - spin_dir * w_slow))
    return r * cos(t), cy + y_squash * r * sin(t)

  outer = [cpt(tau * j / n, 8.0) for j in range(n)]
  collar = [cpt(tau * j / n, -12.0) for j in range(n)]
  collar_d = pts_d(collar)
  res = (
      path(pts_d(outer), pal.sun_core, 0.42)
      + path(collar_d, pal.gold, 0.56)
      + path(collar_d, col_dark, 0.38)
  )
  if hero:
    # Sweep interrupted ink arcs around the bright polar collar.
    for turn in (0, pi):
      a = turn + spin_dir*w_slow
      res += jet_stroke(cpt, [(a, -12, 0), (a + .5, -12, 2.2),
                              (a + 1.45, -10, 1.8), (a + 2.6, -12, 0)],
                        pal.ridge_dark, .82, steps=15)
      res += jet_stroke(cpt, [(a + .16, -6, 0), (a + .94, -4, 3.2),
                              (a + 1.84, -6, 0)], pal.sun_core, .85, steps=15)

  rolls = (
      (0.0 + spin_dir * w_slow, 24.0 * rx_scale, 0.65, 10.0, 2.4),
      (pi + spin_dir * w_slow, 24.0 * rx_scale, 0.65, 10.0, 2.4),
  )

  def spt(t: float, r: float) -> tuple[float, float]:
    for center, rad, reach, depth, turn in rolls:
      a = ((t - center + pi) % tau - pi) / reach
      b = (r - rad) / depth
      if a * a + b * b < 6.0:
        tw = turn * exp(-1.55 * (a * a + b * b))
        cs, sn = cos(tw), sin(tw)
        t += reach * (a * (cs - 1) - b * sn)
        r = rad + depth * (a * sn + b * cs)
    return r * cos(t), cy + (y_squash - 0.01) * r * sin(t)

  n_rib = 36 if hero else 14
  specs = (
      (0.0, 0.06, 4.0, 62.0 * rx_scale, 12.0, 3.4, pal.sun_core, 0.90),
      (pi, 0.18, 4.0, 62.0 * rx_scale, 12.0, 3.2, pal.storm_rim, 0.88),
      (0.9, 0.31, 3.6, 56.0 * rx_scale, 14.0, 2.8, pal.peach, 0.82),
      (pi + 0.9, 0.44, 3.6, 56.0 * rx_scale, 14.0, 2.8, pal.blush_bright, 0.80),
      (1.8, 0.56, 3.8, 48.0 * rx_scale, 10.0, 2.6, col_dark, 0.72),
      (pi + 1.8, 0.69, 3.8, 48.0 * rx_scale, 10.0, 2.6, col_dark, 0.72),
      (2.5, 0.81, 3.4, 42.0 * rx_scale, 8.0, 2.4, pal.gold, 0.88),
      (pi + 2.5, 0.93, 3.4, 42.0 * rx_scale, 8.0, 2.4, pal.ejecta_core, 0.88),
  )
  for arm_off, age0, sweep, r0, r1, wid, col, op in specs:
    age = (w_fast / tau + age0) % 1.0
    env = 1.0 - cos(pi * age) ** 6
    s0 = arm_off - tau * age * 0.25
    la, lb = [], []
    for j in range(n_rib + 1):
      u = j / n_rib
      t = s0 + sweep * u
      r = r0 + (r1 - r0) * u
      h = wid * env * sin(pi * u) ** 0.84
      la.append(spt(t, r - h))
      lb.append(spt(t, r + h))
    res += path(pts_d(la + lb[::-1]), col, _q(op * env))

  # Fluid asymmetric S-dipole vortex tongues replacing twin hard ovals
  for idx_d, (off, col, op, span, r_start, r_end, wid) in enumerate((
      (0.0, pal.sun_core, 0.66, 2.3, 28.0 * rx_scale, 7.5 * rx_scale, 3.0),
      (pi + 0.14, pal.ejecta_core, 0.62, 2.1, 25.0 * rx_scale, 6.5 * rx_scale, 2.6),
  )):
    s0 = off + spin_dir * w_slow
    ta, tb = [], []
    n_t = 18 if hero else 10
    for j in range(n_t + 1):
      u = j / n_t
      ang = s0 + spin_dir * span * u
      r = r_start + (r_end - r_start) * (u ** 0.9)
      h = wid * (sin(pi * u) ** 0.92) * (1.0 - 0.18 * idx_d)
      ta.append(spt(ang, max(2.0, r - h)))
      tb.append(spt(ang, r + h))
    res += path(pts_d(ta + tb[::-1]), col, op)
  return res


class VenusWallpaper(PlanetWallpaper):
  index = 2
  slug = "venus"
  stem = "2-venus"
  title = "Venus"
  status = "production"
  subtitle = "Luminous retrograde Venetian-marble clouds, Y-chevron & polar S-dipoles"
  loop_frames = SYSTEM_FRAMES
  surface_frames = LOOP_FRAMES
  axial_tilt_deg = 6.0
  stars = STARS

  orrery_radius = 16.0
  orrery_orbit_rx = 98.0
  orrery_orbit_ry = 41.0
  orrery_orbits_per_loop = 2
  orrery_phase_deg = 152.0

  def render_body(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      *,
      detail: str = "hero",
      id_prefix: str = "",
      anim: dict | None = None,
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    d_key = "hero" if hero else "orrery"
    w_slow = tau * f_slow / LOOP_FRAMES
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    c_url = ids.url("cut")
    # Warm honey-ivory cloud deck base so Venus unmistakably glows like sunlit marble
    base_hi = mix(palette.sun_core, palette.gold, 0.42)
    base_mid = mix(palette.gold, palette.peach, 0.48)
    base_lo = mix(palette.peach, palette.ridge_dark, 0.34)
    fx, fy = subsolar_focus(sun, 74.0)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, base_lo)
    inner += (
        f'<radialGradient id="{ids.i("vbase")}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="268">'
        f'<stop offset="0" stop-color="{base_hi}"/>'
        f'<stop offset=".58" stop-color="{base_mid}"/>'
        f'<stop offset="1" stop-color="{base_lo}"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("vbase"))
    )
    inner += "".join(_venus_current(i, w_slow, c_url, palette, d_key) for i in range(len(VENUS_BELTS)))
    inner += _polar_collar_dipole(-182.0, 0.25, w_slow, w_fast, c_url, palette, d_key, south=False)
    inner += _polar_collar_dipole(184.0, 0.23, w_slow, w_fast, c_url, palette, d_key, south=True)
    return p + inner + "</g>"

  def draw_frame(self, f_fast, f_slow, palette, anim=None):
    return orbit_frame(self, (), f_fast, f_slow, palette, anim)

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
