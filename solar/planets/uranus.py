"""Uranus — world-class sideways-tilted ice giant, Epsilon vertical ring & 7 moons.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Iconic ~98-degree sideways axial tilt (``rotate(82)``) with clean
  back-ring -> globe -> front-ring split.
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

from math import ceil, copysign, cos, exp, pi, radians, sin, sqrt, tau
from pathlib import Path

from ..geometry import SYSTEM_FRAMES
from ..lighting import Sun
from ..orbits import limb_outline, orbit_frame
from ..base import FAST_FRAMES, RADIUS, PlanetWallpaper
from ..intro import back_out, default_intro_params
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad, strokes
from ..surface import SurfaceMap, limb_shading_svg, render_eye_pair, rotating_cloud
from ..theme import ThemePalette, mix

RING_RY_RATIO = 0.21
URANUS_RING_BANDS = (
    (242, 246, .14), (251, 256, .18), (262, 268, .24),
    (274, 281, .30), (290, 306, .46), (310, 326, .06),
)

# latitude height, half width, arc travelled per turn, phase, amplitude, wash attr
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
ORRERY_BELTS = URANUS_BELTS + [
    (171, 5.7, 96, 3.3, 0.36, 'mint'),
    (196, 3.4, 82, 1.7, 0.26, 'frost'),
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
    shadow_d: str = "",
    ring_scale: float = 1.0,
) -> str:
  if ring_scale <= 0:
    return ""
  hero = detail in ("hero", "full")
  start, end = (0.0, pi) if front else (pi, tau)
  steps = 88 if hero else 38
  shimmer = 0.03 * cos(w_slow)

  def band(rx_in: float, rx_out: float, color: str, op: float, ecc_var: float = 0.0) -> str:
    outer = []
    inner = []
    for j in range(steps + 1):
      t = start + (end - start) * j / steps
      w_extra = ecc_var * (0.5 - 0.5 * cos(t - pi))
      ro = rx_out + w_extra
      ri = rx_in - w_extra * 0.35
      outer.append((ro * cos(t), ro * RING_RY_RATIO * sin(t)))
      inner.append((ri * cos(t), ri * RING_RY_RATIO * sin(t)))
    return path(pts_d(outer + inner[::-1]), color, op)

  def ring_arc(rx: float, sw: float, color: str, op: float) -> str:
    pts = [(rx * cos(start + (end - start) * j / steps), rx * RING_RY_RATIO * sin(start + (end - start) * j / steps)) for j in range(steps + 1)]
    return strokes("M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in pts), color, sw, op)

  band_specs = (
      (242, 246, pal.slate_3, 0.28 + shimmer, 0.0),
      (251, 256, pal.periwinkle, 0.36 + shimmer, 0.0),
      (262, 268, pal.frost, 0.48 + shimmer, 0.0),
      (274, 281, pal.ice, 0.58 - shimmer, 0.0),
      (290, 304, pal.frost, 0.80 + shimmer, 6.5),
      (310, 326, pal.ice, 0.18 + shimmer * 0.5, 0.0),
  )
  outer_border = ring_arc(326, 3, pal.ink, .68)
  lit_parts = [band(ri, ro, col, op, ev) for ri, ro, col, op, ev in band_specs]
  if hero:
    lit_parts.append(ring_arc(265, 0.9, pal.cut_highlight, 0.44))
    lit_parts.append(ring_arc(277.5, 1.0, pal.ice, 0.52))
    lit_parts.append(ring_arc(298, 1.85, pal.cut_highlight, 0.68))
    lit_parts.append(ring_arc(304, 1.0, pal.catchlight, 0.54))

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
        lit_parts.append(path(pts_d(oa + ia[::-1]), pal.catchlight, 0.30))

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
          lit_parts.append(
              group(
                  f"translate({gx:.2f} {gy:.2f}) scale({gr * pulse:.3f})",
                  f'<path fill="{pal.catchlight}" fill-opacity="{0.92 * pulse:.3f}" '
                  'd="M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3"/>',
              )
          )

  lit_svg = "".join(lit_parts)
  if shadow_d:
    dark_svg = "".join(band(ri, ro, mix(pal.ink, col, 0.14), op, ev) for ri, ro, col, op, ev in band_specs)
    lit_clip = ids.i("ufront_lit" if front else "uback_lit")
    sh_clip = ids.i("ufront_sh" if front else "uback_sh")
    svg = (
        outer_border
        + f'<clipPath id="{lit_clip}" clip-rule="evenodd">'
          f'<path clip-rule="evenodd" d="M-400 -400 H400 V400 H-400 Z {shadow_d}"/></clipPath>'
        + f'<clipPath id="{sh_clip}"><path d="{shadow_d}"/></clipPath>'
        + f'<g clip-path="url(#{lit_clip})">{lit_svg}</g>'
        + f'<g clip-path="url(#{sh_clip})">{dark_svg}</g>'
    )
  else:
    svg = outer_border + lit_svg
  return group(f"rotate(82) scale({ring_scale:.4f})", svg) if ring_scale != 1.0 else group("rotate(82)", svg)


def _berg_x(w_slow: float) -> float:
  return ((220.0 + 480.0 * (w_slow / tau)) % 480.0) - 240.0


def _uranus_current(i: int, w_slow: float, cut_url: str, pal: ThemePalette, detail: str) -> str:
  hero = detail in ("hero", "full")
  height, half, travel, ph, amp, wash_attr = ORRERY_BELTS[i]
  rho = sqrt(max(1.0, RADIUS * RADIUS - height * height))
  inv_rho = 1.0 / rho
  limb = pi * rho * 0.5
  circ = tau * rho
  n_waves = max(3, round(circ / travel))
  step = circ / n_waves
  r2 = float(RADIUS * RADIUS)
  rolls = []
  accents = []
  flip = 1.0 if i in (1, 3, 5, 8) else -1.0
  # Co-rotate zonal bands at the exact spherical spin rate (Uranus is
  # retrograde via negative w_slow from surface_frame).
  for side, offset in ((-1, 0.0), (1, 0.5)):
    for k in range(n_waves):
      lon0_co = tau * (k + offset) / n_waves - ph / n_waves
      lon_s = ((lon0_co + w_slow + pi) % tau) - pi
      for wrap in (0.0, -tau, tau):
        u0 = rho * (lon_s + wrap)
        if abs(u0) > limb + step:
          continue
        life = 0.5 + 0.5 * sin(3.0 * lon0_co + 1.3 * ph + side - w_slow)
        reach = (0.19 + 0.07 * cos(6.0 * lon0_co - ph - w_slow)) * step
        depth = (3.4 + 2.6 * life) * amp
        strength = (0.40 + 2.65 * life ** 1.7) * side * flip
        v0 = side * (half + depth * (0.03 + 0.14 * cos(5.0 * lon0_co - w_slow + ph)))
        rolls.append((u0, v0, reach, depth, 1.0 / reach, 1.0 / depth, 2.2 * reach, strength))
        accents.append((u0, v0, reach, strength, lon0_co))

  _cos, _sin, _exp, _sqrt = cos, sin, exp, sqrt
  _rolls = rolls

  def project(u: float, v: float) -> tuple[float, float]:
    for u0, v0, rx, ry, inv_rx, inv_ry, bound, turn in _rolls:
      du = u - u0
      if -bound < du < bound:
        a = du * inv_rx
        b = (v - v0) * inv_ry
        theta = turn * _exp(-2.2 * (a * a + b * b))
        cs, sn = _cos(theta), _sin(theta)
        u = u0 + rx * (a * cs - b * sn)
        v = v0 + ry * (a * sn + b * cs)
    lon = u * inv_rho
    z = _cos(lon)
    if z < 0.0:
      z = 0.0
    lon_co = lon - w_slow
    q = n_waves * lon_co + ph
    swell = (
        2.2 * amp * _sin(5.0 * lon_co + ph)
        + 1.0 * amp * _cos(12.0 * lon_co)
        + 0.55 * amp * _sin(2.0 * q + 0.04 * v)
    )
    width = 1.0 + 0.15 * _sin(q + 0.5) + 0.09 * _cos(9.0 * lon_co + ph)
    y = height + (v * width + swell) * (0.72 + 0.28 * z) - 0.055 * rho * (1.0 - z)
    xr = r2 - y * y
    base_x = _sqrt(xr) if xr > 0.0 else 0.0
    x = base_x * _sin(lon)
    if abs(u) > limb:
      x = copysign(base_x + abs(u) - limb, u)
    return x, y

  steps = ceil((limb + 4.0) * (1.6 if hero else 0.42))
  span_u = 2.0 * limb + 8.0
  inv_steps = span_u / steps
  edge = [(-limb - 4.0) + j * inv_steps for j in range(steps + 1)]
  strip = [project(u, -half) for u in edge] + [project(u, half) for u in reversed(edge)]
  strip_d = pts_d(strip)
  res = path(strip_d, cut_url, 0.24 if i % 2 == 0 else 0.18)
  if wash_attr is not None:
    res += path(strip_d, getattr(pal, wash_attr), 0.28 if wash_attr == "ice" else 0.24)
  if hero and i not in (0, 9):
    hi_col = mix(pal.cut_highlight, pal.ice, 0.35)
    sh_col = mix(pal.slate_2, pal.mint, 0.30)
    for u0, v0, rx, turn, lon0_co in accents:
      side = copysign(1.0, v0)
      wind = copysign(1.0, turn) * side
      length = rx * 1.9
      strength = 0.42 + 0.58 * sin(4.0 * lon0_co + ph - w_slow)
      outer, inner = [], []
      n_curl = 52
      for j in range(n_curl + 1):
        t = j / n_curl
        taper = sin(t * pi) ** 1.32
        u = u0 + wind * length * (t - 0.38)
        v = side * (half - taper * (1.4 + 0.18 * half + 0.35 * cos(t * 7.0 - w_slow)))
        h = taper * (0.36 + 0.10 * half + 0.58 * strength)
        outer.append(project(u, v - side * h))
        inner.append(project(u, v + side * h))
      res += path(pts_d(outer + inner[::-1]), hi_col if side < 0 else sh_col, 0.26 + 0.28 * strength)
  return res


def _berg_storm_and_hood(w_slow: float, w_fast: float, pal: ThemePalette, detail: str) -> str:
  hero = detail in ("hero", "full")
  cy = -170.0
  n = 84 if hero else 32
  hood_col = mix(pal.frost, pal.ice, 0.36)
  mist_col = mix(pal.periwinkle, pal.frost, 0.52)
  hood = ""
  for rx, ry, col, op in (
      (132.0, 46.0, hood_col, 0.20),
      (104.0, 35.0, mist_col, 0.24),
      (74.0, 24.0, pal.blush_bright, 0.28),
      (42.0, 14.0, pal.frost, 0.30),
  ):
    pts = [
        (
            rx * (1.0 + 0.03 * sin(4 * (tau * j / n + w_slow))) * cos(tau * j / n),
            cy + ry * (1.0 + 0.03 * sin(4 * (tau * j / n + w_slow))) * sin(tau * j / n),
        )
        for j in range(n)
    ]
    hood += path(pts_d(pts), col, op)
  hood += oval(0, cy, 16.0, 5.4, mix(pal.slate_2, pal.mint, 0.30), 0.44)

  if hero:
    for arm, age0, r0, r1, wid, col, op in (
        (0.0, 0.06, 114.0, 30.0, 3.8, pal.frost, 0.48),
        (1.05, 0.22, 102.0, 26.0, 3.2, pal.cut_highlight, 0.42),
        (2.10, 0.38, 108.0, 28.0, 3.4, pal.periwinkle, 0.40),
        (3.15, 0.54, 96.0, 24.0, 3.0, pal.ice, 0.44),
        (4.20, 0.70, 92.0, 22.0, 2.8, pal.blush_bright, 0.40),
        (5.25, 0.86, 86.0, 20.0, 2.6, pal.frost, 0.44),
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
      hood += path(pts_d(la + lb[::-1]), col, _q(op * env))

  # Synchronized rotating Berg methane storm (shared longitude between hero and orrery)
  storm = (
      path("M-52 -42 Q-18 -42 -7 -48 Q15 -57 29 -49 Q37 -42 16 -38 Q-3 -36 -52 -42Z", pal.frost, .74)
      + oval(13, -46, 15, 3.4, pal.catchlight, .84)
  )
  if hero:
    for v_off, s_len, h_max, ph, col, op in (
        (-46.5, 68.0, 3.6, 0.4, pal.catchlight, 0.70),
        (-40.5, 52.0, 2.6, 1.9, pal.ice, 0.56),
    ):
      st, sb = [], []
      for j in range(25):
        u_t = j / 24.0
        uu = -s_len * (1.0 - u_t) + 14.0 * u_t
        vv = v_off + 2.4 * sin(u_t * 5.0 - w_fast + ph)
        hh = h_max * (sin(pi * u_t) ** 1.15)
        st.append((uu, vv - hh))
        sb.append((uu, vv + hh))
      storm += path(pts_d(st + sb[::-1]), col, op)
  hood += rotating_cloud(storm, w_slow, 0, -44)

  if hero:
    puff = oval(0, 38, 22, 4.4, pal.frost, 0.44) + oval(4, 37, 10, 2.2, pal.catchlight, 0.62)
    hood += rotating_cloud(puff, w_slow + pi * 0.75, 0, 38)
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


def _render_moon(idx: int, spec, w_fast: float, f_fast: float, pal: ThemePalette, ids: SvgIds, sc: float = 1.0, illumination: str = "") -> str:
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
  if illumination:
    rim_g, lighting = "", ""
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
  if illumination:
    s += f'<g clip-path="url(#{mid})">{group(f"rotate({-a})", illumination)}</g>'
  sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
  return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)


class UranusWallpaper(PlanetWallpaper):
  index = 7
  slug = "uranus"
  stem = "7-uranus"
  title = "Uranus"
  status = "production"
  subtitle = "98° sideways ice giant, eccentric Epsilon ring & 7 dark-ink moons"
  loop_frames = SYSTEM_FRAMES
  moon_frames = SYSTEM_FRAMES
  surface_frames = 3 * FAST_FRAMES
  axial_tilt_deg = 0.0
  companion_count = len(MOONS)
  companion_order = INTRO_ORDER
  stars = STARS

  orrery_radius = 16.0
  orrery_orbit_rx = 256.0
  orrery_orbit_ry = 107.0
  orrery_orbits_per_loop = 1
  orrery_phase_deg = 162.0

  def render_body(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      *,
      detail: str = "hero",
      id_prefix: str = "",
      anim: dict | None = None,
      illumination: str = "",
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    d_key = "hero" if hero else "orrery"
    w_slow = tau * f_slow / self.surface_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    ring_scale = 1.0 if anim is None else anim.get("rings", 1.0)
    p = render_cut_grad(palette, ids)
    c_url = ids.url("cut")
    ring_sun = Sun(sun.angle - 82.0, sun.elevation)
    globe_shadow, _ = ring_sun.ring_shadows(
        RING_RY_RATIO, ring_scale, palette.ink, bands=URANUS_RING_BANDS, max_r=360, steps=180 if hero else 90
    )
    umbra_d = ring_sun.ring_umbra_d(RING_RY_RATIO, ring_scale, max_r=360)
    back_ring = _vertical_ring(False, w_slow, w_fast, palette, ids, d_key, umbra_d, ring_scale=ring_scale)
    front_ring = _vertical_ring(True, w_slow, w_fast, palette, ids, d_key, umbra_d, ring_scale=ring_scale)

    deep_teal = mix(palette.slate_2, palette.mint, 0.34)
    sa = radians(sun.angle)
    fx = round(74.0 * sun.lateral * cos(sa), 1)
    fy = round(74.0 * sun.lateral * sin(sa), 1)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{ids.i("uhaze")}" gradientUnits="userSpaceOnUse" cx="{fx}" cy="{fy}" r="256">'
        f'<stop offset="0" stop-color="{palette.ice}" stop-opacity=".95"/>'
        f'<stop offset=".52" stop-color="{palette.mint}" stop-opacity=".76"/>'
        f'<stop offset=".86" stop-color="{deep_teal}" stop-opacity=".70"/>'
        f'<stop offset="1" stop-color="{palette.slate_2}" stop-opacity=".48"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("uhaze"))
    )
    bands = "".join(_uranus_current(i, w_slow, c_url, palette, d_key) for i in range(len(ORRERY_BELTS)))
    bands += _berg_storm_and_hood(w_slow, w_fast, palette, d_key)
    inner += group("rotate(82)", bands)
    if hero:
      rim_op = _q(0.50 + 0.10 * sin(w_fast))
      inner += group(
          f"rotate({sun.angle:.2f})",
          f'<circle r="{RADIUS - 2}" fill="none" stroke="{palette.ice}" stroke-width="3.8" '
          f'stroke-dasharray="260 1200" stroke-dashoffset="-130" stroke-linecap="round" stroke-opacity="{rim_op:.3f}"/>',
      )
    inner += limb_shading_svg(RADIUS, palette, ids, "limb", max_op=0.60, sun=sun)
    inner += illumination + (group("rotate(82)", globe_shadow) if globe_shadow else "") + "</g>"
    return p + back_ring + inner + limb_outline(palette) + front_ring

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
      moon_lights: list[str] | None = None,
  ) -> str:
    ids = SvgIds(id_prefix)
    w_fast = tau * f_fast / FAST_FRAMES
    return "".join(
        _render_moon(i, m, w_fast, f_fast, palette, ids, 1.0 if anim is None else anim["sprites"][i],
                     moon_lights[i] if moon_lights else "")
        for i, m in enumerate(MOONS)
    )

  def intro_params(self, k: int) -> dict:
    p = default_intro_params(k, self.companion_count, list(self.companion_order), n_stars=len(self.stars))
    p["rings"] = max(0.0, back_out((k - 42.0) / 24.0, 1.8))
    return p

  def draw_frame(self, f_fast: float, f_slow: float, palette: ThemePalette, anim: dict | None = None) -> bytes:
    return orbit_frame(self, MOONS, f_fast, f_slow, palette, anim)

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
