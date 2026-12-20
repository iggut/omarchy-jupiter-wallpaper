"""Uranus — world-class sideways-tilted ice giant, Epsilon vertical ring & 7 moons.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Iconic ~98-degree sideways axial tilt (``rotate(82)``) with clean
  back-ring -> globe -> front-ring split (plus matching
  ``render_paper_backing()`` for the Paper Mario 3D Solar System).
- 8 serene, silky sideways ``url(#cut)`` atmospheric bands with gentle laminar
  shear rolls, misty cyan/mint/frost tonal washes, dry-brush wisps, a swirling
  layered north-polar methane hood, a sculpted Berg methane vortex cloud with
  feathered tail, and a vertical ring shadow cast across the cloud deck.
- Multi-ring vertical system featuring razor-crisp ringlets (6/5/4, α/β, η/γ/δ),
  an eccentric variable-width bright Epsilon (ε) ring, outer dusty μ blue veil,
  curved back-ring planet shadow, and 6 pulsing ice-crystal specular glints.
- 7 dark-ink grounded moons: Titania (Messina Chasma), Oberon (Hamlet/Othello),
  Ariel (double-beveled Kachina Chasmata), Umbriel (glowing Wunda ring),
  Miranda (nested Inverness Corona chevron + Verona Rupes), Puck & Cordelia.
"""

from __future__ import annotations

from math import ceil, copysign, cos, exp, pi, sin, sqrt, tau
from pathlib import Path
from statistics import median
import subprocess as sp

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..intro import back_out, default_intro_params
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad, strokes
from ..surface import SurfaceMap, limb_shading_svg, render_eye_pair
from ..theme import ThemePalette, mix

RING_RY_RATIO = 0.21
SOLO_TX = 960.0
SOLO_TY = 720.0
SOLO_SCALE = 0.90

# latitude height, half width, arc travelled per 16s loop, phase, amplitude, wash attr
URANUS_BELTS = [
    (-176, 5.2, 96, 0.4, 0.34, "frost"),
    (-142, 9.6, 116, 1.9, 0.48, "ice"),
    (-98, 13.6, 136, 3.3, 0.60, "mint"),
    (-52, 11.4, 128, 0.9, 0.56, "frost"),
    (-4, 14.8, 146, 4.6, 0.64, "ice"),
    (46, 12.2, 124, 2.2, 0.52, "mint"),
    (96, 10.6, 112, 5.1, 0.44, "frost"),
    (142, 7.8, 98, 1.2, 0.32, None),
]

# 7 Uranian moons: 5 major (Titania, Oberon, Ariel, Umbriel, Miranda) + 2 minor (Puck, Cordelia)
MOONS = (
    (1182, 444, 24, 6, (1.5, -1.0, 3.8, 2.0), "major", "titania"),
    (1152, 528, 22, -8, (-1.2, 1.4, 3.9, 1.7), "major", "oberon"),
    (756, 474, 20, 7, (-1.5, -0.9, 3.3, 2.3), "major", "ariel"),
    (1162, 374, 18, -12, (1.4, 1.1, 4.1, -1.6), "major", "umbriel"),
    (734, 410, 17, -9, (-1.3, 0.8, 3.8, 1.4), "major", "miranda"),
    (788, 354, 11, 13, (-1.2, 1.0, 3.6, -1.5), "minor", "puck"),
    (1118, 326, 10, -10, (1.1, -1.0, 3.2, 1.4), "minor", "cordelia"),
)

MINOR_SPECS = {
    "puck": (
        "M-24 -2 C-23 -15 -11 -22 1 -21 C14 -21 24 -12 24 0 "
        "Q24 14 12 20 C-2 24 -15 19 -22 10 Q-26 4 -24 -2Z",
        "chalk", 46, 5.9, 6.2, -3, 1.1, 0.7,
    ),
    "cordelia": (
        "M-23 -4 Q-22 -16 -10 -20 C2 -23 14 -18 22 -8 C26 2 21 15 10 20 "
        "Q-3 23 -15 17 Q-25 8 -23 -4Z",
        "frost", 128, 6.0, 6.4, 2, -1.1, 0.5,
    ),
}

INTRO_ORDER = (6, 5, 4, 3, 2, 1, 0)

STARS = (
    (706, 396, 5.0),
    (832, 316, 3.0),
    (1024, 294, 3.8),
    (1224, 488, 4.8),
    (1188, 626, 3.2),
)


def _q(v: float) -> float:
  return 0.0 if abs(v) < 1e-7 else round(v, 8)


def _major_contour(idx: int) -> str:
  pts = []
  for k in range(180):
    t = k * pi / 90
    z = 24 + 0.48 * sin(3 * t + idx) + 0.26 * cos(5 * t - idx) + 0.16 * sin(8 * t + idx)
    pts.append(f"{z * cos(t):.3f},{z * sin(t) * 0.96:.3f}")
  return "M" + " ".join(pts) + "Z"


def _vertical_ring(
    front: bool,
    w_slow: float,
    w_fast: float,
    pal: ThemePalette,
    ids: SvgIds,
    detail: str,
    ring_scale: float = 1.0,
) -> str:
  if ring_scale <= 0:
    return ""
  start, end = (0.0, pi) if front else (pi, tau)
  steps = 84 if detail == "full" else 38
  shimmer = 0.03 * cos(w_slow)

  def band(rx_in: float, rx_out: float, color: str, op: float, ecc_var: float = 0.0) -> str:
    outer = []
    inner = []
    for j in range(steps + 1):
      t = start + (end - start) * j / steps
      # Variable width for eccentric Epsilon ring (wider at upper apoapsis t ~ pi)
      w_extra = ecc_var * (0.5 - 0.5 * cos(t - pi))
      ro = rx_out + w_extra
      ri = rx_in - w_extra * 0.35
      outer.append((ro * cos(t), ro * RING_RY_RATIO * sin(t)))
      inner.append((ri * cos(t), ri * RING_RY_RATIO * sin(t)))
    return path(pts_d(outer + inner[::-1]), color, op)

  def ring_arc(rx: float, sw: float, color: str, op: float) -> str:
    pts = [(rx * cos(start + (end - start) * j / steps), rx * RING_RY_RATIO * sin(start + (end - start) * j / steps)) for j in range(steps + 1)]
    return strokes("M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in pts), color, sw, op)

  parts = [
      # Delicate inner 6/5/4 and alpha/beta dusty ringlets
      band(242, 246, pal.slate_3, 0.28 + shimmer),
      band(251, 256, pal.periwinkle, 0.36 + shimmer),
      # Crisp eta/gamma/delta ringlets
      band(262, 268, pal.frost, 0.48 + shimmer),
      band(274, 281, pal.ice, 0.58 - shimmer),
      # Bright eccentric Epsilon (ε) ring — wider at sunlit upper apoapsis
      band(290, 304, pal.frost, 0.78 + shimmer, ecc_var=6.5),
      # Delicate outer dusty mu (μ) blue veil
      band(310, 326, pal.ice, 0.18 + shimmer * 0.5),
  ]
  if detail == "full":
    parts.append(ring_arc(265, 0.9, pal.cut_highlight, 0.44))
    parts.append(ring_arc(277.5, 1.0, pal.ice, 0.52))
    parts.append(ring_arc(298, 1.85, pal.cut_highlight, 0.66))
    parts.append(ring_arc(304, 1.0, pal.catchlight, 0.52))

    # 3 gliding luminous ice-shimmer arcs orbiting along the eccentric Epsilon ring (1-slot / 24 s)
    for k in range(3):
      az0 = (tau * k / 3.0 + w_slow / 3.0) % tau
      span = 0.68
      segs = []
      for s_idx in range(20):
        u0, u1 = s_idx / 20.0, (s_idx + 1) / 20.0
        tm = (az0 + span * (u0 + u1) * 0.5) % tau
        if (0.0 <= tm < pi) == front:
          segs.append((u0, u1))
      if not segs:
        continue
      runs: list[list[tuple[float, float]]] = [[segs[0]]]
      for sg in segs[1:]:
        if abs(sg[0] - runs[-1][-1][1]) < 1e-6:
          runs[-1].append(sg)
        else:
          runs.append([sg])
      for run in runs:
        u_lo, u_hi = run[0][0], run[-1][1]
        oa, ia = [], []
        for j in range(16):
          u = u_lo + (u_hi - u_lo) * (j / 15.0)
          t = az0 + span * u
          env = sin(pi * u) ** 1.4
          w_e = 6.5 * (0.5 - 0.5 * cos(t - pi))
          r_mid = 297.0 + w_e * 0.35
          hw = (7.2 + w_e * 0.55) * env
          oa.append(((r_mid + hw) * cos(t), (r_mid + hw) * RING_RY_RATIO * sin(t)))
          ia.append(((r_mid - hw) * cos(t), (r_mid - hw) * RING_RY_RATIO * sin(t)))
        parts.append(path(pts_d(oa + ia[::-1]), pal.catchlight, 0.28))

    # 6 diamond ice-crystal glints gliding continuously along the sunlit front ring
    if front:
      glint_tracks = (
          (0.08, 0.48, 298, 2.7), (0.56, 0.44, 299, 2.2), (1.08, 0.48, 300, 2.5),
          (1.62, 0.46, 302, 2.6), (2.14, 0.44, 301, 2.2), (2.56, 0.38, 278, 2.1),
      )
      for idx, (ang0, sweep, r, gr) in enumerate(glint_tracks):
        tp = (w_slow / tau + idx / 6.0) % 1.0
        ang = ang0 + sweep * tp
        w_e = 6.5 * (0.5 - 0.5 * cos(ang - pi)) * (1.0 if r > 290 else 0.0)
        rr = r + w_e * 0.35
        gx, gy = rr * cos(ang), rr * RING_RY_RATIO * sin(ang)
        pulse = _q(sin(pi * tp) ** 1.2)
        if pulse > 0.03:
          parts.append(
              group(
                  f"translate({gx:.2f} {gy:.2f}) scale({gr * pulse:.3f})",
                  f'<path fill="{pal.catchlight}" fill-opacity="{0.90 * pulse:.3f}" '
                  'd="M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3"/>',
              )
          )

  svg = "".join(parts)
  if not front:
    clip_id = ids.i("uback_clip")
    sh_id = ids.i("uring_sh")
    full_back = band(240, 328, pal.ink, 1.0, ecc_var=6.8)
    sh_grad = (
        f'<linearGradient id="{sh_id}" gradientUnits="userSpaceOnUse" x1="-185" y1="-28" x2="-318" y2="-56">'
        f'<stop offset="0" stop-color="{pal.ink}" stop-opacity="0.64"/>'
        f'<stop offset=".7" stop-color="{pal.ink}" stop-opacity="0.30"/>'
        f'<stop offset="1" stop-color="{pal.ink}" stop-opacity="0"/>'
        "</linearGradient>"
    )
    # Analytically curved planet-limb shadow on rear ring ansa
    sh_pts = [(RADIUS * 0.99 * cos(pi + 0.55 * j / 14.0), RADIUS * 0.99 * sin(pi + 0.55 * j / 14.0)) for j in range(15)]
    sh_pts.extend([(-336, -78), (-336, -2), (-220, -2)])
    svg += sh_grad + f'<clipPath id="{clip_id}">{full_back}</clipPath><g clip-path="url(#{clip_id})">{path(pts_d(sh_pts), f"url(#{sh_id})")}</g>'
  return group(f"rotate(82) scale({ring_scale:.4f})", svg) if ring_scale != 1.0 else group("rotate(82)", svg)


def _berg_x(w_slow: float) -> float:
  return ((220.0 + 480.0 * (w_slow / tau)) % 480.0) - 240.0


def _uranus_current(i: int, w_slow: float, cut_url: str, pal: ThemePalette, detail: str) -> str:
  height, half, travel, ph, amp, wash_attr = URANUS_BELTS[i]
  rho = sqrt(max(1.0, RADIUS**2 - height**2))
  limb = pi * rho / 2.0
  rolls = []
  accents = []
  span = ceil(limb / travel) + 3
  for side, offset in ((-1, 0.0), (1, 0.5)):
    for k in range(-span, span + 1):
      u0 = travel * (k + (w_slow - ph) / tau + offset)
      if abs(u0) > limb + travel:
        continue
      life = 0.5 + 0.5 * sin(0.016 * u0 + 1.3 * ph + side - w_slow)
      reach = (0.19 + 0.07 * cos(0.032 * u0 - ph - w_slow)) * travel
      depth = (3.4 + 2.6 * life) * amp
      strength = (0.40 + 2.65 * life**1.7) * side * (1 if i in (1, 3, 5) else -1)
      v0 = side * (half + depth * (0.03 + 0.14 * cos(u0 * 0.025 - w_slow + ph)))
      rolls.append((u0, v0, reach, depth, strength))
      accents.append((u0, v0, reach, strength))

  bx = _berg_x(w_slow)

  def project(u: float, v: float) -> tuple[float, float]:
    for u0, v0, rx, ry, turn in rolls:
      if abs(u - u0) < 2.2 * rx:
        a, b = (u - u0) / rx, (v - v0) / ry
        theta = turn * exp(-2.2 * (a * a + b * b))
        cs, sn = cos(theta), sin(theta)
        u, v = u0 + rx * (a * cs - b * sn), v0 + ry * (a * sn + b * cs)
    lon = u / rho
    z = max(0.0, cos(lon))
    q = tau * u / travel - w_slow + ph
    swell = (
        2.2 * amp * sin(0.024 * u - w_slow + ph)
        + 1.0 * amp * cos(0.056 * u - 2 * w_slow)
        + 0.55 * amp * sin(2 * q + 0.04 * v)
    )
    width = 1.0 + 0.15 * sin(q + 0.5) + 0.09 * cos(0.042 * u - w_slow + ph)
    y = height + (v * width + swell) * (0.72 + 0.28 * z) - 0.055 * rho * (1.0 - z)
    # Subtle jet deflection around the gliding Berg methane storm on belt 3
    if i == 3:
      x0 = rho * sin(lon)
      y += 6.5 * exp(-((x0 - bx) / 38.0) ** 2)
    x = sqrt(max(0.0, RADIUS**2 - y * y)) * sin(lon)
    if abs(u) > limb:
      x = copysign(sqrt(max(0.0, RADIUS**2 - y * y)) + abs(u) - limb, u)
    return x, y

  steps = ceil((limb + 4.0) * (2.0 if detail == "full" else 0.45))
  edge = [(-limb - 4.0) + (2.0 * limb + 8.0) * j / steps for j in range(steps + 1)]
  strip = [project(u, -half) for u in edge] + [project(u, half) for u in reversed(edge)]
  # Soft translucent cutout layering (ethereal ice-giant haze, no harsh candy-cane stripes!)
  res = path(pts_d(strip), cut_url, 0.24 if i % 2 == 0 else 0.18)
  if wash_attr is not None:
    res += path(pts_d(strip), getattr(pal, wash_attr), 0.26 if wash_attr == "ice" else 0.22)
  if detail == "full" and i not in (0, 7):
    hi_col = mix(pal.cut_highlight, pal.ice, 0.35)
    sh_col = mix(pal.slate_2, pal.mint, 0.30)
    for u0, v0, rx, turn in accents:
      side = copysign(1.0, v0)
      wind = copysign(1.0, turn) * side
      length = rx * 1.9
      strength = 0.42 + 0.58 * sin(u0 * 0.018 + ph - w_slow)
      outer, inner = [], []
      for j in range(85):
        t = j / 84.0
        taper = sin(t * pi) ** 1.32
        u = u0 + wind * length * (t - 0.38)
        v = side * (half - taper * (1.4 + 0.18 * half + 0.35 * cos(t * 7 - w_slow)))
        h = taper * (0.36 + 0.10 * half + 0.58 * strength)
        outer.append(project(u, v - side * h))
        inner.append(project(u, v + side * h))
      res += path(pts_d(outer + inner[::-1]), hi_col if side < 0 else sh_col, 0.24 + 0.28 * strength)
  return res


def _vertical_ring_shadow(pal: ThemePalette) -> str:
  """Subtle translucent ring shadow cast across Uranus's sunlit ice deck."""
  steps = 48
  outer = [(232.0 * cos(pi * j / steps), 10.0 + 36.0 * sin(pi * j / steps)) for j in range(steps + 1)]
  inner = [(232.0 * cos(pi * j / steps), -6.0 + 32.0 * sin(pi * j / steps)) for j in range(steps + 1)]
  return path(pts_d(outer + inner[::-1]), pal.ink, 0.22)


def _berg_storm_and_hood(w_slow: float, w_fast: float, pal: ThemePalette, detail: str) -> str:
  # Soft glowing JWST-inspired north-polar cyclone cap (no stiff wire-loop rings!)
  cy = -170.0
  n = 96 if detail == "full" else 32
  hood_col = mix(pal.frost, pal.ice, 0.36)
  mist_col = mix(pal.periwinkle, pal.frost, 0.52)
  hood = ""
  for rx, ry, col, op in (
      (132.0, 46.0, hood_col, 0.18),
      (104.0, 35.0, mist_col, 0.22),
      (74.0, 24.0, pal.blush_bright, 0.26),
      (42.0, 14.0, pal.frost, 0.28),
  ):
    pts = [
        (
            rx * (1.0 + 0.03 * sin(4 * (tau * j / n - w_slow))) * cos(tau * j / n),
            cy + ry * (1.0 + 0.03 * sin(4 * (tau * j / n - w_slow))) * sin(tau * j / n),
        )
        for j in range(n)
    ]
    hood += path(pts_d(pts), col, op)
  # Subtle dark-teal polar eye vortex
  hood += oval(0, cy, 16.0, 5.4, mix(pal.slate_2, pal.mint, 0.30), 0.42)

  if detail == "full":
    # 6 delicate staggered-lifetime feathered spiral cloud wisps around the polar eye
    for arm, age0, r0, r1, wid, col, op in (
        (0.0, 0.06, 114.0, 30.0, 3.8, pal.frost, 0.46),
        (1.05, 0.22, 102.0, 26.0, 3.2, pal.cut_highlight, 0.40),
        (2.10, 0.38, 108.0, 28.0, 3.4, pal.periwinkle, 0.38),
        (3.15, 0.54, 96.0, 24.0, 3.0, pal.ice, 0.42),
        (4.20, 0.70, 92.0, 22.0, 2.8, pal.blush_bright, 0.38),
        (5.25, 0.86, 86.0, 20.0, 2.6, pal.frost, 0.42),
    ):
      age = (w_fast / tau + age0) % 1.0
      env = 1.0 - cos(pi * age) ** 6
      la, lb = [], []
      for j in range(30):
        u = j / 29.0
        t = arm - tau * age * 0.22 + u * 3.4
        r = r0 + (r1 - r0) * u
        h = wid * env * sin(pi * u) ** 1.05
        la.append(((r - h) * cos(t), cy + 0.34 * (r - h) * sin(t)))
        lb.append(((r + h) * cos(t), cy + 0.34 * (r + h) * sin(t)))
      hood += path(pts_d(la + lb[::-1]), col, op * env)

    # Belt-aligned horizontally sheared Berg methane cloud eddy (zero vertical diamond!)
    # Drawn curving naturally along the sphere in Uranus's local band coordinates
    by = -44.0
    rho_b = sqrt(max(1.0, RADIUS**2 - by * by))

    def bproj(u: float, v: float) -> tuple[float, float]:
      lon = u / rho_b
      z = max(0.0, cos(lon))
      y = by + v * (0.72 + 0.28 * z)
      x = sqrt(max(0.0, RADIUS**2 - y * y)) * sin(lon)
      return x, y

    cx_u = _berg_x(w_slow)
    fade = max(0.0, 1.0 - (abs(cx_u) / 212.0) ** 2.4)
    if fade > 0.04:
      # Soft frosted-ice oval eddy core elongated ALONG the belt (u axis), not across it!
      core_pts = [bproj(cx_u + 26.0 * cos(tau * j / 32), 6.2 * sin(tau * j / 32)) for j in range(32)]
      inner_pts = [bproj(cx_u + 4.0 + 13.0 * cos(tau * j / 24), 3.0 * sin(tau * j / 24)) for j in range(24)]
      hood += path(pts_d(core_pts), pal.frost, 0.54 * fade)
      # 2 curling feathered methane cirrus streamers trailing organically behind the core
      for v_off, s_len, h_max, ph, col, op in (
          (-2.5, 68.0, 3.8, 0.4, pal.catchlight, 0.72),
          (3.4, 52.0, 2.8, 1.9, pal.ice, 0.58),
      ):
        st, sb = [], []
        for j in range(29):
          u_t = j / 28.0
          uu = cx_u - s_len * (1.0 - u_t) + 18.0 * u_t
          vv = v_off + 2.4 * sin(u_t * 5.0 - w_slow + ph)
          hh = h_max * (sin(pi * u_t) ** 1.15)
          st.append(bproj(uu, vv - hh))
          sb.append(bproj(uu, vv + hh))
        hood += path(pts_d(st + sb[::-1]), col, op * fade)
      hood += path(pts_d(inner_pts), pal.catchlight, 0.78 * fade)

    # Secondary gentle methane puff drifting out of phase along a parallel (16 s slow clock)
    cx2 = ((40.0 + 480.0 * (w_slow / tau)) % 480.0) - 240.0
    f2 = max(0.0, 1.0 - (abs(cx2) / 210.0) ** 2.4)
    if f2 > 0.04:
      by2 = 38.0
      rho2 = sqrt(max(1.0, RADIUS**2 - by2 * by2))
      p2 = [
          (sqrt(max(0.0, RADIUS**2 - (by2 + 4.4 * sin(tau * j / 24)) ** 2)) * sin((cx2 + 24.0 * cos(tau * j / 24)) / rho2),
           by2 + 4.4 * sin(tau * j / 24))
          for j in range(24)
      ]
      hood += path(pts_d(p2), pal.frost, 0.42 * f2)
  return hood


def _uranus_moon_map(name: str, rot: float, pal: ThemePalette) -> str:
  m = SurfaceMap(rot, 0.68, radius=24, ink=pal.ink, ejecta_core=pal.ejecta_core)
  if name == "titania":
    # Dark-ink grounded icy world split by sweeping Messina Chasma canyon
    m.patch([(-22, -12), (-8, -22), (10, -20), (20, -8), (12, -2), (-6, -4), (-20, -4)], pal.periwinkle, 0.46)
    m.patch([(-18, 8), (-4, 5), (10, 9), (19, 14), (4, 21), (-12, 18)], pal.slate_2, 0.54)
    m.line([(-20, -9), (-7, -3), (6, 3), (19, 9)], 2.8, pal.ink, 0.88)
    m.line([(-19, -10.5), (-6, -4.5), (7, 1.5), (20, 7.5)], 1.4, pal.frost, 0.92)
    m.pit(-11, 12, 2.8, pal.chalk)
    m.pit(13, -12, 2.4, pal.frost)
  elif name == "oberon":
    # Heavily cratered mauve-chalk globe with dark-floored Hamlet/Othello & rays
    m.patch([(-22, -10), (-10, -22), (12, -20), (20, -8), (14, 4), (-8, 2), (-20, -2)], pal.chalk_mid, 0.48)
    for x, y, r in ((-11, -9, 4.0), (11, 9, 3.6), (12, -12, 2.5), (-9, 13, 2.3)):
      m.pit(x, y, r, pal.chalk)
    m.ejecta(-11, -9, 1.4, pal.blush_bright, [(-7, -3), (-2, -8), (5, -4), (2, 4)])
  elif name == "ariel":
    # Europa-grade double-beveled bright Kachina Chasmata rift valleys
    m.patch([(-22, -12), (-8, -22), (10, -21), (20, -10), (14, 2), (-10, 0), (-20, -4)], pal.ice, 0.46)
    for vein in (
        [(-20, -6), (-6, -10), (10, -6), (20, -10)],
        [(-16, 12), (-2, 8), (12, 14)],
    ):
      m.line(vein, 2.4, pal.slate_2, 0.78)
      m.line(vein, 1.1, pal.frost, 0.94, -0.55)
      m.line(vein, 0.75, pal.catchlight, 0.88, 0.65)
    m.pit(12, -14, 2.0, pal.frost)
  elif name == "umbriel":
    # Deep charcoal-ink ancient globe with glowing Wunda Crater bright frost beacon
    m.patch([(-21, -12), (-8, -21), (10, -20), (20, -10), (16, 12), (-10, 18), (-21, 4)], pal.slate_2, 0.56)
    m.dab(12, -10, 4.8, pal.frost, 0.94, rough=0.06)
    m.dab(12, -10, 2.5, pal.ink, 0.90, rough=0.06)
    m.dab(12, -10, 1.1, pal.catchlight, 0.92, rough=0.08)
    m.pit(-11, 11, 2.5, pal.slate_3)
  elif name == "miranda":
    # Iconic nested Inverness Corona chevron + towering Verona Rupes scarp
    m.patch([(-21, -12), (-8, -21), (10, -20), (20, -10), (14, 2), (-8, 2), (-20, -4)], pal.slate_3, 0.46)
    m.line([(-15, 11), (-4, 2), (6, 10), (16, 2)], 2.4, pal.blush_bright, 0.94)
    m.line([(-13, 15), (-4, 7), (6, 14), (14, 8)], 1.6, pal.ice, 0.90)
    m.line([(-11, 18), (-4, 12), (6, 18)], 1.0, pal.catchlight, 0.86)
    m.line([(-18, -10), (-6, -14), (8, -10)], 2.0, pal.frost, 0.84)
    m.line([(-18, -8.5), (-6, -12.5), (8, -8.5)], 1.0, pal.ink, 0.78)
  elif name == "puck":
    m.patch([(-18, -12), (2, -20), (18, -10), (14, 8), (-10, 10)], pal.chalk, 0.34)
    m.dab(10, -10, 4.2, pal.chalk, 0.78)
    m.dab(11, -11, 2.6, pal.ink, 0.90)
  else:  # cordelia
    m.patch([(-16, -14), (6, -18), (18, -6), (10, 10), (-12, 6)], pal.frost, 0.38)
    m.dab(-9, 10, 3.2, pal.frost, 0.76)
  return "".join(m.ink)


def _render_moon(idx: int, spec, w_fast: float, f_fast: float, pal: ThemePalette, ids: SvgIds, sc: float = 1.0) -> str:
  if sc <= 0:
    return ""
  x, y, r, a, ovec, kind, name = spec
  u, v, h, j = ovec
  x += u * (1 - cos(w_fast)) + v * sin(w_fast)
  y += h * (1 - cos(w_fast)) + j * sin(w_fast)
  phase = w_fast + idx * 1.8
  is_minor = kind == "minor"

  if is_minor:
    cd, tint_attr, bc, rx, ry, tilt, gx, gy = MINOR_SPECS[name]
    tint = getattr(pal, tint_attr)
    a += 4.5 * sin(phase) + 1.4 * sin(2 * w_fast - idx)
    rot = 10.0 * sin(phase - 0.6)
  else:
    cd = _major_contour(idx)
    rot = 6.0 * sin(w_fast + idx)
    cfg = {
        "titania": (pal.periwinkle, 0.46, 62, 5.7, 6.1, -2.0),
        "oberon": (pal.chalk, 0.44, 152, 5.6, 6.0, 1.8),
        "ariel": (pal.ice, 0.50, 88, 5.8, 6.2, -1.6),
        "umbriel": (pal.slate_3, 0.46, 122, 5.7, 6.0, 2.2),
        "miranda": (pal.frost, 0.48, 36, 5.8, 6.1, -2.0),
    }
    tint, iris_op, bc, rx, ry, tilt = cfg[name]
    gx = (1.28 if x < 960 else -1.28) + 0.50 * sin(w_fast + idx * 1.6)
    gy = 0.72 + 0.28 * cos(2 * w_fast + idx)

  s = path(cd, pal.ink)
  terrain = _uranus_moon_map(name, rot, pal)
  rim_id = ids.i(f"rim{idx}")
  mid = ids.i(f"m{idx}")
  rim_g = (
      f'<linearGradient id="{rim_id}" gradientUnits="userSpaceOnUse" '
      f'x1="-17" y1="17" x2="17" y2="-17" gradientTransform="rotate({-a})">'
      f'<stop offset="0" stop-color="{pal.rim_light}" stop-opacity="0"/>'
      f'<stop offset=".55" stop-color="{pal.rim_light}" stop-opacity="0"/>'
      f'<stop offset="1" stop-color="{pal.rim_light}" stop-opacity=".9"/>'
      "</linearGradient>"
  )
  lighting = (
      group(f"rotate({-a})", f'<rect x="-26" y="-26" width="52" height="52" fill="{ids.url("shade")}"/>')
      + strokes(cd, f"url(#{rim_id})", 2.4)
  )
  s += rim_g + f'<clipPath id="{mid}"><path d="{cd}"/></clipPath><g clip-path="url(#{mid})">{terrain}{lighting}</g>'

  if is_minor:
    asym_r, asym_y = 0.25 * cos(idx), 0.32 * sin(idx)
    glance = ((1 + cos(w_fast + 2.37 * idx)) / 2) ** 10
    gx += 0.42 * sin(phase) + (1.8 if gx < 0 else -1.8) * glance
    gy += 0.30 * cos(2 * w_fast + idx) - 1.1 * glance
    iris_op, cr = 0.36, 1.02
  else:
    asym_r, asym_y, cr = 0.18 * cos(idx), 0.22 * sin(idx), 0.90

  s += render_eye_pair(
      pal, ids, f"e{idx}",
      frame=f_fast, blink_frame=bc, angle_deg=a, tilt_deg=tilt,
      rx_base=rx, ry_base=ry, asym_r=asym_r, asym_y=asym_y,
      iris_color=tint, iris_opacity=iris_op,
      gaze_x=gx, gaze_y=gy, is_minor=is_minor, catchlight_r=cr,
  )
  sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
  return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)


class UranusWallpaper(PlanetWallpaper):
  index = 7
  slug = "uranus"
  stem = "7-uranus"
  title = "Uranus"
  status = "production"
  subtitle = "98° sideways ice giant, eccentric Epsilon ring & 7 dark-ink moons"
  loop_frames = 3 * FAST_FRAMES
  axial_tilt_deg = 0.0
  companion_count = len(MOONS)
  companion_order = INTRO_ORDER
  stars = STARS

  orrery_radius = 16.0
  orrery_orbit_rx = 256.0
  orrery_orbit_ry = 107.0
  orrery_orbits_per_loop = 1
  orrery_phase_deg = 162.0

  def render_paper_backing(self, border_px: float = 18.0) -> str:
    rx_ring = 316.0 + border_px
    ry_ring = rx_ring * RING_RY_RATIO
    return (
        f'<circle r="{RADIUS + border_px:.2f}"/>'
        f'<g transform="rotate(82)"><ellipse rx="{rx_ring:.2f}" ry="{ry_ring:.2f}"/></g>'
    )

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
    w_slow = tau * f_slow / self.loop_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    ring_scale = 1.0 if anim is None else anim.get("rings", 1.0)
    p = render_cut_grad(palette, ids)
    c_url = ids.url("cut")
    back_ring = _vertical_ring(False, w_slow, w_fast, palette, ids, detail, ring_scale=ring_scale)
    front_ring = _vertical_ring(True, w_slow, w_fast, palette, ids, detail, ring_scale=ring_scale)

    deep_teal = mix(palette.slate_2, palette.mint, 0.34)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{ids.i("uhaze")}" gradientUnits="userSpaceOnUse" cx="72" cy="-94" r="248">'
        f'<stop offset="0" stop-color="{palette.ice}" stop-opacity=".92"/>'
        f'<stop offset=".52" stop-color="{palette.mint}" stop-opacity=".70"/>'
        f'<stop offset=".86" stop-color="{deep_teal}" stop-opacity=".68"/>'
        f'<stop offset="1" stop-color="{palette.slate_2}" stop-opacity=".46"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("uhaze"))
    )
    bands = "".join(_uranus_current(i, w_slow, c_url, palette, detail) for i in range(len(URANUS_BELTS)))
    bands += _berg_storm_and_hood(w_slow, w_fast, palette, detail)
    bands += _vertical_ring_shadow(palette)
    inner += group("rotate(82)", bands)
    inner += limb_shading_svg(RADIUS, palette, ids, "limb", max_op=0.64)
    inner += "</g>"
    return p + back_ring + inner + front_ring

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
  ) -> str:
    ids = SvgIds(id_prefix)
    w_fast = tau * f_fast / FAST_FRAMES
    return "".join(
        _render_moon(i, m, w_fast, f_fast, palette, ids, 1.0 if anim is None else anim["sprites"][i])
        for i, m in enumerate(MOONS)
    )

  def intro_params(self, k: int) -> dict:
    p = default_intro_params(k, self.companion_count, list(self.companion_order), n_stars=len(self.stars))
    p["rings"] = max(0.0, back_out((k - 42.0) / 24.0, 1.8))
    return p

  def draw_frame(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      anim: dict | None = None,
  ) -> bytes:
    from ..svg import render_medallion_frame

    ids = SvgIds()
    if anim is not None and anim.get("disc", 1.0) <= 0:
      return render_medallion_frame(palette, "", "", "", disc_scale=anim["disc"], ids=ids)
    body = self.render_body(f_fast, f_slow, palette, detail="full", id_prefix="", anim=anim)
    companions = self.render_companions(f_fast, palette, anim=anim, id_prefix="")
    stars = self.render_stars(f_fast, palette, anim=anim)
    dy = 0.0 if anim is None else anim["dy"]
    pt = f"translate({SOLO_TX:g} {SOLO_TY + dy:.2f}) scale({SOLO_SCALE:g})"
    return render_medallion_frame(
        palette,
        body,
        companions,
        stars,
        planet_transform=pt,
        disc_scale=None if anim is None else anim["disc"],
        ids=ids,
    )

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
        print(f"Uranus {name} RGB change at frame {k} {step:.3f}, nearby median {nearby:.3f}")
        if not ((nearby > 0 and 0.75 <= step / nearby <= 1.25) or abs(step - nearby) <= abs_tol):
          raise ValueError(f"Uranus {name} hesitates or jumps at frame {k} ({step:.3f} vs {nearby:.3f})")

    check_crop("Vertical Ring/Hood", "360:240:1740:980", 360, 240)
    check_crop("Miranda", "160:160:1390:740", 160, 160)
