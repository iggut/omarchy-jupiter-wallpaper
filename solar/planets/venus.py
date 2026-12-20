"""Venus — hypnotic retrograde Venetian-marble cloud deck & S-shaped polar dipole.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- 9 continuous retrograde (westward) spherical-projected ``url(#cut)`` cloud
  ribbons with faster equatorial super-rotation, liquid Kelvin-Helmholtz wave
  hooks, counter-eddies, and ``n=115`` tapered curl accents.
- Dark UV-absorber amber/umber shear ribbons and luminous golden cloud-crest
  ribbons woven directly through each belt's warped ``project(u, v)`` field so
  every Y-chevron wave and cloud streak curls seamlessly with the eddies (zero
  unwarped 2D bars or vertical scratch strokes).
- Foreshortened mini-GRS north polar S-dipole vortex: undulating 2-crest collar
  enclosing 8 staggered-lifetime tapered spiral ribbons deformed around two
  revolving eye centers (8 s fast clock).
"""

from __future__ import annotations

from math import ceil, copysign, cos, exp, pi, sin, sqrt, tau
from pathlib import Path
from statistics import median
import subprocess as sp

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad
from ..surface import limb_shading_svg
from ..theme import ThemePalette, mix

STARS = (
    (718, 412, 5.8),
    (790, 344, 3.4),
    (912, 286, 3.0),
    (1122, 344, 4.6),
    (1208, 452, 5.4),
    (1176, 574, 3.6),
)

# latitude height, half width, arc travelled per 16s loop (retrograde < 0; faster near equator!), phase, amp, wash attr
VENUS_BELTS = [
    (-186, 3.6, -88, 0.7, 0.42, "gold"),
    (-160, 7.0, -110, 2.2, 0.68, "peach"),
    (-124, 11.4, -138, 4.1, 0.94, "gold"),
    (-82, 9.8, -154, 1.5, 1.00, "storm_rim"),
    (-38, 14.2, -172, 3.3, 1.00, "peach"),
    (8, 11.8, -164, 5.1, 0.96, "gold"),
    (52, 10.2, -142, 2.6, 0.84, "peach"),
    (94, 9.2, -120, 0.4, 0.68, "gold"),
    (138, 7.6, -98, 3.9, 0.50, None),
]


def _venus_current(i: int, w_slow: float, cut_url: str, pal: ThemePalette, detail: str) -> str:
  height, half, travel, ph, amp, wash_attr = VENUS_BELTS[i]
  rho = sqrt(max(1.0, RADIUS**2 - height**2))
  limb = pi * rho / 2.0
  abs_tr = abs(travel)

  rolls = []
  accents = []
  span = ceil(limb / abs_tr) + 3
  for side, offset in ((-1, 0.0), (1, 0.5)):
    for k in range(-span, span + 1):
      # Retrograde westward drift (travel < 0)
      u0 = abs_tr * (k - (w_slow - ph) / tau + offset)
      u0 += 0.038 * abs_tr * sin(0.031 * u0 + side + ph)
      if abs(u0) > limb + abs_tr:
        continue
      life = 0.5 + 0.5 * sin(0.016 * u0 + 1.4 * ph + side * 1.2 + w_slow)
      bend = 0.5 + 0.5 * cos(0.044 * u0 - ph + side + w_slow)
      reach = (0.14 + 0.095 * bend) * abs_tr
      depth = (4.6 + 3.8 * life + 3.0 * bend) * amp
      strength = (0.55 + 4.90 * life**1.8) * side * (1 if i in (1, 3, 5, 7) else -1)
      v0 = side * (half + depth * (-0.01 + 0.16 * cos(u0 * 0.026 + w_slow + ph)))
      rolls.append((u0, v0, reach, depth, strength))
      accents.append((u0, v0, reach, strength))
      if (i, side) in ((2, 1), (3, -1), (4, -1), (5, 1), (6, -1)):
        rolls.append((u0 - reach * 0.90, v0 * 0.92, 0.48 * reach, 0.68 * depth, -0.52 * strength))

  def project(u: float, v: float) -> tuple[float, float]:
    for u0, v0, rx, ry, turn in rolls:
      if abs(u - u0) < 2.35 * rx:
        a, b = (u - u0) / rx, (v - v0) / ry
        theta = turn * exp(-1.90 * (a * a + b * b))
        cs, sn = cos(theta), sin(theta)
        u, v = u0 + rx * (a * cs - b * sn), v0 + ry * (a * sn + b * cs)
    lon = u / rho
    z = max(0.0, cos(lon))
    q = tau * u / abs_tr + w_slow + ph
    # Integrated equatorial Y-chevron bowing westward toward the equator
    lat_fac = 1.0 - min(1.0, abs(height + 16.0) / RADIUS)
    chevron = 20.0 * amp * (lat_fac ** 1.2) * sin(0.0155 * u + w_slow + ph * 0.45)
    swell = (
        3.1 * sin(0.028 * u + w_slow + ph * 0.7)
        + 1.45 * sin(0.064 * u + 2 * w_slow - ph)
        + 0.92 * sin(2 * q + 0.05 * v)
        + 0.42 * sin(0.15 * u + 3 * w_slow + ph)
    )
    width = 1.0 + 0.19 * sin(q + 0.6) + 0.13 * cos(0.044 * u + w_slow + ph) + 0.08 * sin(3 * q)
    y = height + (v * width + chevron + amp * swell) * (0.72 + 0.28 * z) - 0.08 * rho * (1.0 - z)
    x = sqrt(max(0.0, RADIUS**2 - y * y)) * sin(lon)
    if abs(u) > limb:
      x = copysign(sqrt(max(0.0, RADIUS**2 - y * y)) + abs(u) - limb, u)
    return x, y

  steps = ceil((limb + 4.0) * (2.6 if detail == "full" else 0.52))
  edge = [(-limb - 4.0) + (2.0 * limb + 8.0) * j / steps for j in range(steps + 1)]
  strip = [project(u, -half) for u in edge] + [project(u, half) for u in reversed(edge)]
  res = path(pts_d(strip), cut_url, 0.86 if i % 2 == 0 else 0.74)
  if wash_attr is not None:
    res += path(pts_d(strip), getattr(pal, wash_attr), 0.36 if wash_attr in ("gold", "storm_rim") else 0.26)

  if detail == "full":
    hi_col = mix(pal.cut_highlight, pal.gold, 0.45)
    sh_col = mix(pal.ridge_dark, pal.cut_shadow, 0.30)
    uv_col = mix(pal.ridge_dark, pal.ink, 0.28)
    crest_col = mix(pal.sun_core, pal.gold, 0.38)
    if i not in (0, 8):
      for u0, v0, rx, turn in accents:
        side = copysign(1.0, v0)
        wind = copysign(1.0, turn) * side
        length = rx * 2.12
        strength = 0.48 + 0.52 * sin(u0 * 0.018 + w_slow + ph)
        outer, inner = [], []
        for j in range(116):
          t = j / 115.0
          taper = sin(t * pi) ** 1.25
          u = u0 + wind * length * (t - 0.36)
          v = side * (half - taper * (1.6 + 0.22 * half + 0.48 * cos(t * 8 - w_slow)))
          h = taper * (0.40 + 0.12 * half + 0.78 * strength)
          outer.append(project(u, v - side * h))
          inner.append(project(u, v + side * h))
        ink, op = (hi_col, 0.30 + 0.34 * strength) if side < 0 else (sh_col, 0.28 + 0.42 * strength)
        res += path(pts_d(outer + inner[::-1]), ink, op)
    # Warped UV-absorber amber/umber shear ribbons + luminous golden cloud-crest ribbons
    if i in (2, 3, 4, 5, 6):
      for k in range(-span, span + 1):
        c = abs_tr * (k - (w_slow - ph) / tau + 0.25)
        if abs(c) > limb + abs_tr:
          continue
        swoop = 0.52 + 0.48 * sin(c * 0.02 + ph)
        width = abs_tr * 0.30
        a, b = [], []
        ca, cb = [], []
        for j in range(73):
          t = j / 36.0 - 1.0
          u = c + width * t
          v = half * (0.12 + 0.28 * sin(2.8 * t + ph + w_slow))
          h = (1.0 - t * t) ** 1.9 * half * 0.18
          a.append(project(u, v - h))
          b.append(project(u, v + h))
          vc = -half * (0.34 - 0.20 * cos(2.6 * t - ph + w_slow))
          hc = (1.0 - t * t) ** 1.8 * half * 0.12
          ca.append(project(u, vc - hc))
          cb.append(project(u, vc + hc))
        res += path(pts_d(a + b[::-1]), uv_col, 0.22 + 0.42 * swoop)
        res += path(pts_d(ca + cb[::-1]), crest_col, 0.18 + 0.32 * swoop)
  return res


def _polar_collar_dipole(w_slow: float, w_fast: float, cut_url: str, pal: ThemePalette, detail: str) -> str:
  """Mini-GRS north polar S-dipole vortex: 2-crest collar + 8 staggered spiral ribbons."""
  cy = -182.0
  n = 136 if detail == "full" else 40
  col_dark = mix(pal.ink, pal.ridge_dark, 0.36)
  crests = (
      (pi + 0.15 * cos(w_fast), 0.38, 5.2, 2.1 + 0.8 * sin(w_fast)),
      (0.10 + 0.16 * cos(w_fast + 1.5), 0.34, 4.6, 1.8 + 0.7 * cos(w_fast)),
  )

  def cpt(t: float, v: float) -> tuple[float, float]:
    for center, reach, depth, turn in crests:
      a = ((t - center + pi) % tau - pi) / reach
      b = v / depth
      ang = turn * exp(-1.8 * (a * a + b * b))
      cs, sn = cos(ang), sin(ang)
      t += reach * (a * (cs - 1) - b * sn)
      v = depth * (a * sn + b * cs)
    r = 88.0 + v + 2.8 * cos(2 * (t - w_slow)) + 1.6 * sin(5 * t + w_slow)
    return r * cos(t), cy + 0.25 * r * sin(t)

  outer = [cpt(tau * j / n, 8.0) for j in range(n)]
  collar = [cpt(tau * j / n, -12.0) for j in range(n)]
  res = (
      path(pts_d(outer), pal.gold, 0.46)
      + path(pts_d(collar), cut_url, 0.62)
      + path(pts_d(collar), col_dark, 0.54)
  )

  # 2 revolving eye rolls creating the iconic Venetian S-dipole twist (180 deg / 16 s, seamless)
  rolls = (
      (0.0 - 0.5 * w_slow, 24.0, 0.65, 10.0, 2.4),
      (pi - 0.5 * w_slow, 24.0, 0.65, 10.0, 2.4),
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
    return r * cos(t), cy + 0.24 * r * sin(t)

  # 8 staggered-lifetime tapered spiral ribbons (8 s fast clock)
  n_rib = 42 if detail == "full" else 18
  specs = (
      (0.0, 0.06, 4.0, 62.0, 12.0, 3.4, pal.storm_rim, 0.90),
      (pi, 0.18, 4.0, 62.0, 12.0, 3.2, pal.gold, 0.88),
      (0.9, 0.31, 3.6, 56.0, 14.0, 2.8, pal.peach, 0.82),
      (pi + 0.9, 0.44, 3.6, 56.0, 14.0, 2.8, pal.cut_highlight, 0.80),
      (1.8, 0.56, 3.8, 48.0, 10.0, 2.6, pal.ink, 0.78),
      (pi + 1.8, 0.69, 3.8, 48.0, 10.0, 2.6, pal.ink, 0.78),
      (2.5, 0.81, 3.4, 42.0, 8.0, 2.4, pal.storm_rim, 0.86),
      (pi + 2.5, 0.93, 3.4, 42.0, 8.0, 2.4, pal.ejecta_core, 0.86),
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
    res += path(pts_d(la + lb[::-1]), col, op * env)

  for off in (0.0, pi):
    ang = off - 0.5 * w_slow
    res += oval(f"{19.0 * cos(ang):.2f}", f"{cy + 4.5 * sin(ang):.2f}", 8.5, 2.6, pal.ejecta_core, 0.68)
  return res


class VenusWallpaper(PlanetWallpaper):
  index = 2
  slug = "venus"
  stem = "2-venus"
  title = "Venus"
  status = "production"
  subtitle = "Hypnotic retrograde Venetian-marble clouds & S-shaped polar dipole"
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
      detail: str = "full",
      id_prefix: str = "",
      anim: dict | None = None,
  ) -> str:
    ids = SvgIds(id_prefix)
    w_slow = tau * f_slow / LOOP_FRAMES
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    c_url = ids.url("cut")
    umber = mix(palette.ink, palette.ridge_dark, 0.42)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{ids.i("vbase")}" gradientUnits="userSpaceOnUse" cx="72" cy="-96" r="250">'
        f'<stop offset="0" stop-color="{umber}" stop-opacity="0.72"/>'
        f'<stop offset=".70" stop-color="{palette.ink}" stop-opacity="0.90"/>'
        f'<stop offset="1" stop-color="{palette.ink}"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("vbase"))
    )
    inner += "".join(_venus_current(i, w_slow, c_url, palette, detail) for i in range(len(VENUS_BELTS)))
    inner += _polar_collar_dipole(w_slow, w_fast, c_url, palette, detail)
    # Dense sulfuric upper-right atmospheric scattering glow
    inner += (
        f'<radialGradient id="{ids.i("vglow")}" gradientUnits="userSpaceOnUse" cx="76" cy="-120" r="245">'
        f'<stop offset="0" stop-color="{palette.sun_core}" stop-opacity=".36"/>'
        f'<stop offset=".52" stop-color="{palette.gold}" stop-opacity=".15"/>'
        f'<stop offset="1" stop-color="{palette.peach}" stop-opacity="0"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("vglow"))
    )
    if detail == "full":
      inner += group(
          "rotate(-22)",
          f'<circle r="{RADIUS - 2}" fill="none" stroke="{palette.sun_core}" stroke-width="4.5" '
          'stroke-dasharray="300 1200" stroke-dashoffset="-150" stroke-linecap="round" stroke-opacity="0.62"/>',
      )
    inner += limb_shading_svg(RADIUS, palette, ids, "limb", max_op=0.62)
    return p + inner + "</g>"

  def verify_extra(self, video_path: Path) -> None:
    def check_crop(name: str, crop: str, width: int, height: int, abs_tol: float = 0.30) -> None:
      size = width * height * 3
      pixels = sp.check_output([
          "ffmpeg", "-v", "error", "-i", str(video_path), "-vf",
          f"crop={crop}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
      ])
      if len(pixels) != self.loop_frames * size:
        raise ValueError(f"Expected {self.loop_frames} decoded frames for {name}")

      def change(k: int) -> float:
        a = ((k - 1) % self.loop_frames) * size
        b = (k % self.loop_frames) * size
        return sum(abs(pixels[a + i] - pixels[b + i]) for i in range(0, size, 3)) / (size // 3)

      for k in range(0, self.loop_frames, self.fast_frames):
        nearby = median(change(k + j) for j in range(-5, 6) if j)
        step = change(k)
        print(f"Venus {name} RGB change at frame {k} {step:.3f}, nearby median {nearby:.3f}")
        if not ((nearby > 0 and 0.75 <= step / nearby <= 1.25) or abs(step - nearby) <= abs_tol):
          raise ValueError(f"Venus {name} hesitates or jumps at frame {k} ({step:.3f} vs {nearby:.3f})")

    check_crop("Y-Chevron", "480:220:1680:1240", 480, 220)
    check_crop("Polar Collar", "340:140:1760:1060", 340, 140)
