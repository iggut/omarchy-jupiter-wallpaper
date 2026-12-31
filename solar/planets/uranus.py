"""Uranus — world-class sideways-tilted ice giant, Epsilon vertical ring & 7 moons.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Iconic ~98-degree sideways axial tilt (``rotate(82)``) with clean
  back-ring -> globe -> front-ring split.
- 8 serene, silky sideways ``url(#cut)`` atmospheric bands with gentle laminar
  shear rolls, misty cyan/mint/frost tonal washes, dry-brush wisps, a swirling
  layered north-polar methane hood, a sculpted Berg methane vortex cloud with
  feathered tail, and a vertical ring shadow cast across the cloud deck.
- Multi-ring vertical system featuring razor-crisp ringlets (6/5/4, α/β, η/γ/δ),
  an eccentric variable-width bright Epsilon (ε) ring, faint inner Zeta dust,
  curved back-ring planet shadow, and 6 pulsing ice-crystal specular glints.
- 7 dark-ink grounded moons: Titania (Messina Chasma), Oberon (Hamlet/Othello),
  Ariel (double-beveled Kachina Chasmata), Umbriel (glowing Wunda ring),
  Miranda (nested Inverness Corona chevron + Verona Rupes), Puck & Cordelia.
"""

from __future__ import annotations

from math import ceil, copysign, cos, exp, pi, sin, sqrt, tau
from pathlib import Path

from ..geometry import SYSTEM_FRAMES
from ..lighting import Sun, render_planet_lighting, ring_edges, shadow_ink, subsolar_focus
from ..orbits import limb_outline, orbit_frame
from ..rings import Band, ring_half, section
from ..base import FAST_FRAMES, RADIUS, PlanetWallpaper
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad, strokes
from ..surface import SurfaceMap, jet_stroke, moon_ground, moon_terrain, render_eye_pair, rotating_cloud
from ..theme import ThemePalette, mix

RING_RY_RATIO = 0.21
# Preserve the spacing of the three inner groups while expanding their
# widths enough to resolve them at wallpaper scale. The diffuse dust is
# inside ring 6. Distant Nu and Mu lie beyond the illustrated main system.
# https://pds-rings.seti.org/uranus/uranus_rings_table.html
_URANUS_BANDS = (
    Band(229, 235, .05, "ice", .15),              # Zeta
    Band(239.2, 240.8, .16, "slate_3", .68),      # 6, 5, 4
    Band(242, 244, .20, "periwinkle", .76),
    Band(245.1, 246.9, .17, "slate_2", .59),
    Band(256.2, 259.7, .28, "periwinkle", .78),   # Alpha, Beta
    Band(261.4, 265, .26, "slate_3", .73),
    Band(271.2, 272.8, .21, "slate_2", .65),      # Eta, Gamma, Delta
    Band(274, 276.2, .24, "frost", .84),
    Band(278.3, 281.4, .34, "ice", .87),
    Band(284.5, 285.9, .10, "slate_3", .55),      # Lambda
    Band(290, 304, .46, "slate_2", .82, 6.5),     # Epsilon
)
URANUS_RING_BANDS = tuple(b.caster for b in _URANUS_BANDS)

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
    screen_scale: float = 1.,
) -> str:
  if ring_scale <= 0:
    return ""
  hero = detail in ("hero", "full")
  start, end = (0.0, pi) if front else (pi, tau)
  epsilon = _URANUS_BANDS[-1]
  grooves = []
  for band, color in zip(_URANUS_BANDS[1:-1], (
      pal.ice, pal.frost, pal.periwinkle, pal.frost, pal.ice,
      pal.frost, pal.ice, pal.cut_highlight, pal.periwinkle,
  ), strict=True):
    grooves.append(path(section(band, RING_RY_RATIO, front, .18, .59), color, .82))

  # Epsilon is brightest. Dark rails break up the ice-blue wash, following
  # the local width, including where the ring passes in front of the globe.
  for lo, hi, color, opacity in (
      (.00, .09, pal.ink, .48), (.09, .94, pal.frost, .89),
      (.12, .25, pal.ice, .93), (.27, .35, pal.slate_3, .69),
      (.35, .45, pal.catchlight, .93), (.53, .66, pal.periwinkle, .91),
      (.66, .74, pal.slate_2, .52), (.76, .91, pal.cut_highlight, .95),
  ):
    grooves.append(path(section(epsilon, RING_RY_RATIO, front, lo, hi), color, opacity))

  def at(t, f):
    ri, ro = ring_edges(epsilon.inner, epsilon.outer, t, epsilon.widening)
    r = ri + f*(ro-ri)
    return r*cos(t), r*RING_RY_RATIO*sin(t)

  # Clip at the exact endpoints of each half so a glint can travel
  # through the tip of the ellipse without jumping across the seam.
  spec_parts = []
  span = .68
  for k in range(-1, 3):
    az = (k*tau + w_slow) / 3
    low, high = max(0., (start-az)/span), min(1., (end-az)/span)
    if low >= high:
      continue
    outer, inner = [], []
    for j in range(21):
      u = low + (high-low)*j/20
      t = az + span*u
      width = .38 * max(0., sin(pi*u))**1.4
      outer.append(at(t, .49+width))
      inner.append(at(t, .49-width))
    spec_parts.append(path(pts_d(outer + inner[::-1]), pal.catchlight, .43))

  if front and hero:
    for idx, (a, fraction, size) in enumerate((
        (.08, .39, 2.7), (.56, .79, 2.2), (1.08, .19, 2.5),
        (1.62, .42, 2.6), (2.14, .78, 2.2), (2.56, .54, 2.1),
    )):
      tp = (w_slow / tau + idx / 6.) % 1.
      gx, gy = at(a + .46*tp, fraction)
      pulse = _q(sin(pi*tp)**1.2)
      if pulse > .03:
        spec_parts.append(group(
            f"translate({gx:.2f} {gy:.2f}) scale({size*pulse:.3f})",
            path("M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3", pal.catchlight, .92*pulse),
        ))

  svg = ring_half(
      _URANUS_BANDS, RING_RY_RATIO, front, pal, ids, shadow_d, screen_scale*ring_scale,
      bounds=(-370, -110, 740, 220), blur=5.5 if hero else 3.6,
      grooves="".join(grooves), glints="".join(spec_parts),
  )
  return group(f"rotate(82) scale({ring_scale:.4f})", svg) if ring_scale != 1.0 else group("rotate(82)", svg)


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
      # Long single pulls of the pen preserve the quieter, hazy zonal bands.
      run = wind * rx
      v = side * half
      res += jet_stroke(project, [
          (u0 - 1.8*run, v, 0), (u0 - .35*run, v, .86),
          (u0 + .4*run, v, 1.04), (u0 + 2.4*run, v + side, 0),
      ], pal.frost if side < 0 else pal.ink, .24 + .26*strength, steps=10)
      if side < 0 and i in (2, 4, 5, 7):
        wave = 1.8*sin(ph + lon0_co*4 - w_slow)
        res += jet_stroke(project, [
            (u0 - 2.8*run, wave, 0), (u0 - run, wave - 2.8, 1.5),
            (u0 + .2*run, -wave, .82), (u0 + 1.3*run, -wave + 1, 0),
        ], pal.catchlight, .26 + .18*strength)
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
    # Webb resolves a dark lane below the bright polar cap. Follow the
    # outline of the existing hood with tapered arcs and a broken white lip.
    def polar(t, r):
      r *= 1 + .03*sin(4*(t + w_slow))
      return r*cos(t), cy + .348*r*sin(t)

    for start in (0, pi):
      a = start - w_slow
      hood += jet_stroke(polar, [
          (a, 120, 0), (a + .72, 118, 5), (a + 1.7, 122, 7),
          (a + 2.6, 120, 4), (a + pi, 120, 0),
      ], mix(pal.slate_2, pal.ink, 0.45), .26, steps=13)
      hood += jet_stroke(polar, [
          (a + .4, 112, 0), (a + 1.1, 108, 3.5),
          (a + 1.9, 110, 4.6), (a + 2.9, 111, 0),
      ], pal.frost, .52, steps=13)
      hood += jet_stroke(polar, [
          (a - .1, 51, 0), (a + .9, 44, 4),
          (a + 1.6, 38, 5.4), (a + 2.8, 22, 0),
      ], pal.catchlight, .48, steps=10)

    # A few isolated bright storms straddle the lower edge of the cap.
    cloud = (
        path("M-43 4 Q-20 3 -10 -1 Q7 -9 20 0 Q11 6 -9 4Z", pal.slate_2, .64)
        + path("M-49 1 Q-20 3 -6 -5 C0 -9 11 -7 16 -3 Q8 3 -7 1Z", pal.frost, .94)
        + path("M-16 -2 Q1 -10 9 -4 Q3 -2 -16 -2Z", pal.catchlight)
        + path("M-30 -2 Q-18 -5 -13 -4 Q-17 -2 -30 -2Z", pal.catchlight, .8)
    )
    for angle, y, scale in ((-.32, -115, .95), (1.37, -129, .64), (3.58, -119, .82)):
      crest = group(f"translate(0 {y}) scale({scale})", cloud)
      hood += rotating_cloud(crest, w_slow + angle, 0, y)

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
    # Branch around the dark floor at both ends of the chasm.
    chasm = [(-23, -8), (-16, -10), (-11, -6), (7, 3), (14, 4), (17, 8), (22, 10)]
    m.line(chasm, 4.2, pal.slate_3, .78)
    m.line(chasm, 2.3, pal.ink, .93)
    m.line(chasm, 1.05, pal.frost, .96, -1.5)
    m.trace([(-21, -4), (-16, -7), (-13, -5), (-9, -2)], 1.35, pal.ice, .85)
    m.trace([(9, 8), (13, 7), (15, 11), (18, 14)], 1.25, pal.periwinkle)
    m.line([(-16, 14), (-8, 14), (1, 17), (13, 14)], 1.65, pal.ink, .84)
    m.line([(-13, 15), (-5, 16), (2, 18), (9, 16)], .94, pal.frost, .82)
    m.pit(-11, 12, 2.8, pal.chalk)
    m.pit(13, -12, 2.4, pal.frost)
    m.pit(-5, -17, 3.1, pal.periwinkle)
    m.pit(1, -16, 1.45, pal.frost)
    m.trace([(-11, -12), (-9, -15), (-7, -17), (-6, -21)], 1.08, pal.frost)
  elif name == "oberon":
    # Heavily cratered mauve-chalk globe with dark-floored Hamlet/Othello & rays
    m.patch([(-22, -10), (-10, -22), (12, -20), (20, -8), (14, 4), (-8, 2), (-20, -2)], pal.chalk_mid, 0.48)
    for x, y, r in ((-11, -9, 4.0), (11, 9, 3.6), (12, -12, 2.5), (-9, 13, 2.3)):
      m.pit(x, y, r, pal.chalk)
    m.ejecta(-11, -9, 1.4, pal.blush_bright, [(-7, -3), (-2, -8), (5, -4), (2, 4)])
    for x, y, r in ((-17, 4, 2.6), (-2, -16, 3.1), (5, -18, 1.2),
                    (18, -4, 1.8), (2, 15, 2.2), (-4, 18, 1.3), (-2, 11, .8)):
      m.pit(x, y, r, pal.chalk_mauve)
    # Bright ejecta streaks cut into the old, darker plains.
    for dx, dy in ((4, -7), (8, -2), (5, 5), (-4, 8), (-8, 3)):
      m.trace([(11+dx, 9+dy), (11+.6*dx, 9+.62*dy), (11+.31*dx, 9+.31*dy)], .98, pal.chalk)
    m.trace([(-16, 8), (-13, 12), (-15, 14), (-9, 18), (-6, 19)], 1.6, pal.blush, .74)
  elif name == "ariel":
    # Europa-grade double-beveled bright Kachina Chasmata rift valleys
    m.patch([(-22, -12), (-8, -22), (10, -21), (20, -10), (14, 2), (-10, 0), (-20, -4)], pal.ice, 0.46)
    for vein in (
        [(-22, -6), (-13, -7), (-6, -11), (5, -8), (12, -5), (22, -10)],
        [(-18, 14), (-8, 11), (-2, 8), (11, 14), (20, 11)],
        [(-13, -8), (-15, -2), (-12, 5), (-14, 12)],
    ):
      m.line(vein, 3.4, pal.ink, .89)
      m.line(vein, 1.15, pal.frost, .94, -1.15)
      m.line(vein, .86, pal.ice, .96, .98)
    m.trace([(-7, -11), (-2, -15), (6, -16), (9, -20)], 1.8, pal.slate_2)
    m.trace([(-6, -10), (-1, -14), (6, -15), (12, -21)], 1., pal.frost)
    m.trace([(-14, 11), (-5, 16), (5, 17), (11, 15)], 2., pal.ice)
    m.trace([(-11, 14), (-5, 18), (4, 19), (10, 16)], 1.35, pal.frost)
    m.line([(15, -6), (17, 2), (12, 9), (13, 14)], 1.6, pal.frost)
    m.pit(-9, -15, 2.4, pal.frost)
    m.pit(12, -14, 2.0, pal.frost)
  elif name == "umbriel":
    # Deep charcoal-ink ancient globe with glowing Wunda Crater bright frost beacon
    m.patch([(-21, -12), (-8, -21), (10, -20), (20, -10), (16, 12), (-10, 18), (-21, 4)], pal.slate_2, 0.56)
    m.dab(12, -10, 4.8, pal.frost, 0.94, rough=0.06)
    m.dab(12, -10, 2.5, pal.ink, 0.90, rough=0.06)
    m.dab(12, -10, 1.1, pal.catchlight, 0.92, rough=0.08)
    m.pit(-11, 11, 2.5, pal.slate_3)
    # Low-contrast, overlapping basins keep Wunda the brightest landmark.
    for x, y, r in ((-11, -12, 4.1), (-4, -15, 1.8), (-17, -4, 2.3),
                    (6, 14, 4.2), (12, 10, 1.6), (-4, 16, 2.6), (18, 2, 2.1)):
      m.pit(x, y, r, pal.slate_3)
    m.line([(-17, -9), (-14, -15), (-10, -17), (-5, -16)], .95, pal.periwinkle, .72)
    m.line([(-1, 13), (3, 19), (8, 20), (12, 15)], 1.12, pal.periwinkle, .75)
    m.trace([(5, -11), (7, -15), (12, -16), (17, -13)], 1.6, pal.slate_3)
  elif name == "miranda":
    # Iconic nested Inverness Corona chevron + towering Verona Rupes scarp
    m.patch([(-21, -12), (-8, -21), (10, -20), (20, -10), (14, 2), (-8, 2), (-20, -4)], pal.slate_3, 0.46)
    m.patch([(-19, 10), (-7, 2), (5, 8), (17, -2), (17, 14), (6, 21), (-11, 18)], pal.ink, .73)
    for j, col in enumerate((pal.blush_bright, pal.ice, pal.frost, pal.periwinkle)):
      ridge = [(-18+j*3, 10+j*2), (-6, 3+j*3), (5, 12+j*2.7), (19-j*2, 1+j*4)]
      m.trace(ridge, 2.7-j*.3, pal.slate_3)
      m.trace(ridge, 1.55-j*.18, col, .98, -.56)
    m.line([(-18, -10), (-6, -14), (8, -10), (18, -13)], 5.6, pal.ink, .77)
    m.line([(-18, -10), (-6, -14), (8, -10)], 2.0, pal.frost, 0.84)
    m.line([(-18, -8.5), (-6, -12.5), (8, -8.5)], 1.0, pal.ink, 0.78)
    m.trace([(5, -13), (14, -10), (12, -4), (16, -1)], 1.7, pal.frost)
    m.trace([(8, -15), (18, -11), (15, -5), (19, -1)], 1.65, pal.ice)
    m.pit(-15, 0, 2.6, pal.periwinkle)
    m.pit(1, -17, 1.9, pal.chalk)
  elif name == "puck":
    m.patch([(-18, -12), (2, -20), (18, -10), (14, 8), (-10, 10)], pal.chalk, 0.34)
    m.dab(10, -10, 4.2, pal.chalk, 0.78)
    m.dab(11, -11, 2.6, pal.ink, 0.90)
    m.pit(-11, -11, 3.4, pal.chalk_mauve)
    m.pit(-7, 12, 5.1, pal.chalk)
    m.pit(5, 15, 2.5, pal.chalk_mauve)
    m.trace([(-16, 10), (-13, 15), (-8, 18), (-4, 17)], 1.8, pal.blush)
    m.trace([(-4, -13), (1, -16), (6, -14), (9, -10)], 1.6, pal.ink)
  else:  # cordelia
    m.patch([(-16, -14), (6, -18), (18, -6), (10, 10), (-12, 6)], pal.frost, 0.38)
    m.pit(-10, 11, 3.6, pal.frost)
    for crest in ([(-16, -10), (-5, -14), (5, -11), (15, -13)],
                  [(-3, 19), (0, 13), (10, 10), (18, 3)]):
      m.trace(crest, 4.2, pal.ink, .82)
      m.trace(crest, 1.7, pal.periwinkle, .95, -1.6)
    m.pit(14, -6, 2.4, pal.ice)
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

  strength = {"titania": .56, "oberon": .46, "ariel": .68, "umbriel": .43, "miranda": .53}
  s = moon_ground(cd, ids.i(f"ground{idx}"), pal, tint, strength.get(name, .40))
  terrain = _uranus_moon_map(name, rot, pal)
  mid = ids.i(f"m{idx}")
  s += moon_terrain(cd, terrain, idx, a, pal, ids, illuminated=bool(illumination))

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
      screen_scale: float = 1.,
      moon_shadows: str = "",
      fast_phase: float = 0.0,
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
        RING_RY_RATIO, ring_scale, shadow_ink(palette),
        bands=URANUS_RING_BANDS, max_r=380,
        # Keep thin grazing arcs at the same orbital phases in both views.
        steps=240, ids=ids, refine_edges=True,
        blur_std=1.5 if hero else 1.0,
    )
    umbra_d = ring_sun.ring_umbra_d(RING_RY_RATIO, ring_scale, max_r=380)
    back_ring = _vertical_ring(False, w_slow, w_fast, palette, ids, d_key, umbra_d,
                               ring_scale=ring_scale, screen_scale=screen_scale)
    front_ring = _vertical_ring(True, w_slow, w_fast, palette, ids, d_key, umbra_d,
                               ring_scale=ring_scale, screen_scale=screen_scale)

    deep_teal = mix(palette.slate_2, palette.mint, 0.34)
    fx, fy = subsolar_focus(sun, 74.0)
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
    rotated_rsh = group("rotate(82)", globe_shadow) if globe_shadow else ""
    if illumination:
      inner += illumination + rotated_rsh + "</g>"
    else:
      lighting = render_planet_lighting(
          sun, palette, SvgIds(f"{id_prefix}lit_"),
          slug="uranus", detail=d_key,
          cast_shadows=moon_shadows, ring_shadows=rotated_rsh,
          fast_phase=fast_phase, screen_scale=screen_scale,
      )
      inner += lighting + "</g>"
    return p + back_ring + inner + limb_outline(palette, screen_scale) + front_ring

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

  def draw_frame(self, f_fast: float, f_slow: float, palette: ThemePalette, anim: dict | None = None) -> bytes:
    return orbit_frame(self, MOONS, f_fast, f_slow, palette, anim)

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
