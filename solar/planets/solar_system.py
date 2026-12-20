"""Full-screen fake-3D Paper Mario Solar System diorama composing all 8 solo planets.

No circular medallion: uses the full 1920x1080 (4K 3840x2160) widescreen stage
with true perspective projection, stacked cut-paper nebula stage wings, hanging
paper-theater stars, inlaid perspective orbital grooves, a 3D asteroid belt, a
multi-layered cut-paper Sun, and die-cut paper standees for all 8 planets built
directly from their solo ``render_body()`` and ``render_paper_backing()`` art.
"""

from __future__ import annotations

from math import atan2, cos, pi, radians, sin, tau
from pathlib import Path
from statistics import median
import subprocess as sp

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..intro import orrery_intro_params
from ..svg import CANVAS_H, CANVAS_W, OUT_H, OUT_W, SvgIds, group, oval, path, pts_d
from ..theme import ThemePalette, mix
from .earth import EarthWallpaper


def _q(v: float) -> float:
  """Quantize floats to avoid signed-zero and IEEE-754 flip jitter at loop seams."""
  r = round(v, 8)
  return 0.0 if abs(r) < 1e-7 else r
from .jupiter import JupiterWallpaper
from .mars import MarsWallpaper
from .mercury import MercuryWallpaper
from .neptune import NeptuneWallpaper
from .saturn import SaturnWallpaper
from .uranus import UranusWallpaper
from .venus import VenusWallpaper

# Perspective 3D diorama camera
CX, CY = 960.0, 500.0
CAM_Z = 2800.0
FOCAL = 2800.0
TILT_Y = 0.34
ROLL_DEG = -4.5
_ROLL_RAD = radians(ROLL_DEG)
_CS_R, _SN_R = cos(_ROLL_RAD), sin(_ROLL_RAD)

# (planet instance, orbit_radius_3d, body_radius_px, orbits_per_16s, initial_phase_deg)
ORRERY_SPECS = (
    (MercuryWallpaper(), 160.0, 18.0, 3, 18.0),
    (VenusWallpaper(), 230.0, 25.0, 2, 152.0),
    (EarthWallpaper(), 308.0, 29.0, 2, 232.0),
    (MarsWallpaper(), 384.0, 23.0, 1, 342.0),
    (JupiterWallpaper(), 520.0, 54.0, 1, 204.0),
    (SaturnWallpaper(), 640.0, 49.0, 1, 34.0),
    (UranusWallpaper(), 738.0, 32.0, 1, 162.0),
    (NeptuneWallpaper(), 820.0, 31.0, 1, 86.0),
)

ASTEROID_R = 448.0
ASTEROID_COUNT = 56
SUN_RADIUS = 72.0

# (x, y, radius, thread_hanging, points_6)
PAPER_STARS = (
    (118, 142, 13.0, True, False),
    (264, 210, 9.0, True, True),
    (412, 118, 11.0, True, False),
    (594, 152, 8.0, False, True),
    (776, 92, 10.0, True, False),
    (1152, 84, 11.5, True, True),
    (1346, 134, 9.0, False, False),
    (1524, 108, 12.5, True, False),
    (1692, 178, 10.0, True, True),
    (1814, 124, 8.5, False, False),
    (164, 876, 9.5, False, True),
    (362, 954, 11.0, False, False),
    (1568, 948, 10.5, False, False),
    (1762, 864, 9.0, False, True),
)


def project_3d(wx: float, wy: float, wz: float) -> tuple[float, float, float]:
  """Project world (x, y-up, z-toward-camera) into screen coordinates + perspective scale."""
  persp = FOCAL / (CAM_Z - wz)
  px = wx * persp
  py = (wz * TILT_Y - wy) * persp
  rx = px * _CS_R - py * _SN_R
  ry = px * _SN_R + py * _CS_R
  return CX + rx, CY + ry, persp


def _star_path(is_hex: bool) -> str:
  if is_hex:
    pts = []
    for k in range(12):
      t = tau * k / 12.0 - pi / 2.0
      r = 1.15 if k % 2 == 0 else 0.44
      pts.append((r * cos(t), r * sin(t)))
    return pts_d(pts)
  return "M0 -1.35 Q.16 -.16 1.1 0 Q.16 .16 0 1.35 Q-.16 .16 -1.1 0 Q-.16 -.16 0 -1.35Z"


def _diorama_backdrop(palette: ThemePalette, ids: SvgIds, curtains: float = 1.0) -> str:
  is_light = palette.mode == "light"
  sky_id = ids.i("bg_sky")
  glow_c = mix(palette.sky_start, palette.void, 0.72 if not is_light else 0.45)
  edge_c = palette.void
  mid_c = mix(palette.sky_end, palette.void, 0.84 if not is_light else 0.62)

  defs = (
      f'<radialGradient id="{sky_id}" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="1180">'
      f'<stop offset="0" stop-color="{mid_c}"/>'
      f'<stop offset=".48" stop-color="{glow_c}"/>'
      f'<stop offset="1" stop-color="{edge_c}"/>'
      "</radialGradient>"
  )
  bg = defs + f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="url(#{sky_id})"/>'

  # Stacked cut-paper nebula stage wings framing the corners without touching the stage
  wing_dark = mix(palette.cut_shadow, palette.void, 0.42 if not is_light else 0.18)
  wing_mid = mix(palette.sky_start, palette.void, 0.68 if not is_light else 0.44)
  wing_hi = mix(palette.sky_end, palette.void, 0.62 if not is_light else 0.34)
  rim = palette.blush_bright if not is_light else palette.ink
  rim_op = 0.24 if not is_light else 0.28
  sh_op = 0.30 if not is_light else 0.14

  slide = (1.0 - max(0.0, min(1.0, curtains))) * 260.0

  def paper_sheet(d: str, fill: str, sh_dx: float, sh_dy: float) -> str:
    return (
        f'<path d="{d}" transform="translate({sh_dx} {sh_dy})" fill="{palette.ink}" fill-opacity="{sh_op:.2f}"/>'
        f'<path d="{d}" fill="{fill}" stroke="{rim}" stroke-width="2" stroke-opacity="{rim_op:.2f}"/>'
    )

  # Top-left nebula cloud stack
  tl_back = "M-40 -40 H540 C480 48 410 108 328 112 C278 114 238 158 176 196 C108 238 42 252 -40 284 Z"
  tl_front = "M-40 -40 H392 C352 30 296 74 226 84 C162 94 114 148 56 178 C18 198 -10 202 -40 218 Z"
  # Top-right nebula cloud stack
  tr_back = "M1960 -40 H1380 C1436 52 1518 112 1608 118 C1668 122 1708 168 1776 202 C1842 234 1902 254 1960 278 Z"
  tr_front = "M1960 -40 H1546 C1584 26 1648 76 1720 88 C1780 98 1838 144 1960 198 Z"
  # Bottom-left & bottom-right layered horizon hills (diorama footlights)
  bl_back = "M-40 1120 V854 C62 848 164 892 262 944 C358 996 446 1018 564 1120 Z"
  bl_front = "M-40 1120 V934 C46 926 138 964 218 1012 C276 1046 332 1068 398 1120 Z"
  br_back = "M1960 1120 V838 C1852 846 1742 894 1648 946 C1546 1002 1460 1024 1344 1120 Z"
  br_front = "M1960 1120 V922 C1864 926 1772 968 1686 1014 C1620 1050 1554 1072 1488 1120 Z"

  wings = (
      group(f"translate({-slide:.2f} 0)", paper_sheet(tl_back, wing_dark, 10, 14) + paper_sheet(tl_front, wing_mid, 8, 10))
      + group(f"translate({slide:.2f} 0)", paper_sheet(tr_back, wing_dark, -10, 14) + paper_sheet(tr_front, wing_hi, -8, 10))
      + group(f"translate({-slide:.2f} {slide * 0.4:.2f})", paper_sheet(bl_back, wing_dark, 8, -8) + paper_sheet(bl_front, wing_mid, 6, -6))
      + group(f"translate({slide:.2f} {slide * 0.4:.2f})", paper_sheet(br_back, wing_dark, -8, -8) + paper_sheet(br_front, wing_hi, -6, -6))
  )
  # Subtle cut-paper dust specks pinned to the corner nebula sheets
  specks = "".join(
      f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="{rim}" fill-opacity="{0.26 if not is_light else 0.22:.2f}"/>'
      for sx, sy, sr in (
          (64, 52, 2.6), (146, 84, 1.8), (222, 40, 2.0), (1798, 56, 2.4),
          (1708, 102, 1.8), (1864, 148, 2.0), (74, 1022, 2.2), (188, 1044, 1.7),
          (1816, 1004, 2.4), (1712, 1042, 1.8),
      )
  )
  return bg + wings + specks


def _paper_stars_svg(w_fast: float, palette: ThemePalette, anim: dict | None) -> str:
  is_light = palette.mode == "light"
  fill = palette.blush_bright if not is_light else palette.sky_end
  edge = palette.ink
  thread_col = palette.cut_highlight if not is_light else palette.ink
  out = []
  for i, (x, y, r, hanging, is_hex) in enumerate(PAPER_STARS):
    ss = 1.0 if anim is None else anim["stars"][i]
    if ss <= 0:
      continue
    sway = 2.2 * sin(w_fast + i * 0.9) if hanging else 0.0
    sx = x + sway
    pulse = 0.88 + 0.12 * cos(w_fast + i * 1.45)
    sc = r * pulse * ss
    d = _star_path(is_hex)
    part = ""
    if hanging:
      part += f'<line x1="{x:.1f}" y1="0" x2="{sx:.2f}" y2="{y:.1f}" stroke="{thread_col}" stroke-width="1.2" stroke-opacity="0.18"/>'
    # Offset paper drop shadow + crisp die-cut star
    part += group(
        f"translate({sx + 4:.2f} {y + 5:.2f}) scale({sc:.3f})",
        f'<path d="{d}" fill="{palette.ink}" fill-opacity="0.30"/>',
    )
    part += group(
        f"translate({sx:.2f} {y:.2f}) rotate({0.0 if abs(sway) < 1e-6 else sway * 2.1:.2f}) scale({sc:.3f})",
        f'<path d="{d}" fill="{fill}" stroke="{edge}" stroke-width="{0.14 if is_light else 0.10:.2f}"/>',
    )
    out.append(part)
  return "".join(out)


def _orbit_tracks_svg(front: bool, palette: ThemePalette, stage_scale: float) -> str:
  if stage_scale <= 0:
    return ""
  start, end = (0.0, pi) if front else (pi, tau)
  steps = 72
  is_light = palette.mode == "light"
  base_col = palette.orbit_line
  hi_col = palette.cut_highlight if not is_light else palette.blush_bright
  parts = []
  for idx, (_, r_3d, _, _, _) in enumerate(ORRERY_SPECS):
    r_eff = r_3d * stage_scale
    pts = [project_3d(r_eff * cos(start + (end - start) * j / steps), 0.0, r_eff * sin(start + (end - start) * j / steps)) for j in range(steps + 1)]
    d = "M" + " ".join(f"{x:.2f},{y:.2f}" for x, y, _ in pts)
    w_outer = 2.8 if front else 1.8
    op_outer = (0.48 if front else 0.28) if not is_light else (0.52 if front else 0.30)
    parts.append(f'<path d="{d}" fill="none" stroke="{base_col}" stroke-width="{w_outer:.2f}" stroke-opacity="{op_outer:.2f}" stroke-linecap="round"/>')
    if front:
      parts.append(f'<path d="{d}" fill="none" stroke="{hi_col}" stroke-width="1.0" stroke-opacity="0.30" stroke-linecap="round"/>')
  return "".join(parts)


def _orbit_trails_svg(front: bool, w_slow: float, palette: ThemePalette, stage_scale: float) -> str:
  """Subtle gliding orbital comet-trail highlights trailing ~45 deg behind each planet."""
  if stage_scale <= 0:
    return ""
  is_light = palette.mode == "light"
  parts = []
  n_seg = 18
  trail_span = radians(46.0)
  for idx, (planet, r_3d, _, orbits, phase_deg) in enumerate(ORRERY_SPECS):
    r_eff = r_3d * stage_scale
    head = radians(phase_deg) + orbits * w_slow
    col = (
        palette.peach if planet.slug in ("mercury", "venus", "mars", "saturn")
        else (palette.ice if planet.slug in ("earth", "uranus", "neptune") else palette.gold)
    )
    segs = []
    cur = []
    for j in range(n_seg + 1):
      u = j / n_seg  # 0 = faint tail end, 1 = planet head
      ang = head - trail_span * (1.0 - u)
      if (sin(ang) >= -1e-9) == front:
        cur.append((u, project_3d(r_eff * cos(ang), 0.0, r_eff * sin(ang))))
      elif cur:
        if len(cur) >= 2:
          segs.append(cur)
        cur = []
    if len(cur) >= 2:
      segs.append(cur)
    for seg in segs:
      for k in range(len(seg) - 1):
        u0, (x0, y0, _) = seg[k]
        u1, (x1, y1, _) = seg[k + 1]
        um = 0.5 * (u0 + u1)
        sw = _q(1.2 + 3.2 * (um ** 1.35))
        base_op = 0.42 if front else 0.24
        if is_light:
          base_op *= 0.85
        op = _q(base_op * (um ** 1.65))
        parts.append(
            f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" '
            f'stroke="{col}" stroke-width="{sw:.2f}" stroke-opacity="{op:.3f}" stroke-linecap="round"/>'
        )
  return "".join(parts)


def _asteroids_svg(front: bool, w_slow: float, palette: ThemePalette, stage_scale: float) -> str:
  if stage_scale <= 0:
    return ""
  parts = []
  r_eff = ASTEROID_R * stage_scale
  for k in range(ASTEROID_COUNT):
    theta = tau * k / ASTEROID_COUNT + w_slow
    if (sin(theta) >= -1e-9) != front:
      continue
    jitter = 1.0 + 0.036 * sin(5 * k) + 0.018 * cos(9 * k)
    wx = r_eff * jitter * cos(theta)
    wz = r_eff * jitter * sin(theta)
    wy = 5.0 * sin(3 * k)
    sx, sy, persp = project_3d(wx, wy, wz)
    gx, gy, _ = project_3d(wx, 0.0, wz)
    pr = (2.1 + 1.5 * (0.5 + 0.5 * cos(7 * k))) * persp * stage_scale
    col = (palette.chalk, palette.chalk_mauve, palette.slate_3, palette.blush_bright)[k % 4]
    parts.append(f'<ellipse cx="{gx:.2f}" cy="{gy:.2f}" rx="{pr * 1.1:.2f}" ry="{pr * 0.4:.2f}" fill="{palette.ink}" fill-opacity="0.22"/>')
    parts.append(
        f'<circle cx="{sx:.2f}" cy="{sy:.2f}" r="{pr:.2f}" fill="{col}" stroke="{palette.ink}" stroke-width="1.0" '
        f'fill-opacity="{0.92 if front else 0.66:.2f}"/>'
    )
  return "".join(parts)


def _paper_sun_svg(f_fast: float, palette: ThemePalette, ids: SvgIds, scale: float = 1.0, w_slow: float = 0.0) -> str:
  if scale <= 0:
    return ""
  w_fast = tau * f_fast / FAST_FRAMES
  glow_id = ids.i("sun_glow")
  core_id = ids.i("sun_core")
  sx, sy, _ = project_3d(0.0, 12.0, 0.0)
  gx, gy, _ = project_3d(0.0, 0.0, 0.0)
  sticker = palette.blush_bright if palette.mode == "dark" else mix(palette.catchlight, palette.sun_core, 0.12)

  defs = (
      f'<radialGradient id="{glow_id}" cx=".5" cy=".5" r=".5">'
      f'<stop offset="0" stop-color="{palette.sun_core}" stop-opacity=".68"/>'
      f'<stop offset=".42" stop-color="{palette.sun_mid}" stop-opacity=".34"/>'
      f'<stop offset=".78" stop-color="{palette.sun_outer}" stop-opacity=".10"/>'
      f'<stop offset="1" stop-color="{palette.sun_outer}" stop-opacity="0"/>'
      "</radialGradient>"
      f'<radialGradient id="{core_id}" cx=".36" cy=".34" r=".68">'
      f'<stop offset="0" stop-color="{palette.sun_core}"/>'
      f'<stop offset=".55" stop-color="{palette.sun_mid}"/>'
      f'<stop offset="1" stop-color="{palette.sun_outer}"/>'
      "</radialGradient>"
  )

  # Scalloped back sunburst (16 petals, rotating CW once per 8s)
  n_back = 128
  back_pts = []
  for j in range(n_back):
    t = tau * j / n_back
    r = (SUN_RADIUS + 20.0) + 12.0 * cos(16 * (t - w_fast / 16.0))
    back_pts.append((r * cos(t), r * sin(t)))
  back_d = pts_d(back_pts)

  # Undulating mid corona (12 waves, counter-rotating)
  n_mid = 96
  mid_pts = []
  for j in range(n_mid):
    t = tau * j / n_mid
    r = (SUN_RADIUS + 10.5) + 6.8 * sin(12 * (t + w_fast / 12.0)) + 2.5 * cos(6 * t - w_fast)
    mid_pts.append((r * cos(t), r * sin(t)))
  mid_d = pts_d(mid_pts)

  # Stage floor light pool beneath the Sun
  floor_pool = oval(gx, gy + 8, 170 * scale, 56 * scale, palette.sun_mid, 0.14)

  # Layer 3: front golden core standee + centered GRS-inspired solar convection vortex
  sun_clip = ids.i("sun_core_clip")
  granulation = "".join(
      oval(
          f"{28.0 * cos(idx * 2.1 + 0.3) * (0.45 + 0.5 * ((idx * 3) % 5) / 4.0):.2f}",
          f"{28.0 * sin(idx * 2.1 + 0.3) * (0.45 + 0.5 * ((idx * 3) % 5) / 4.0):.2f}",
          f"{9.0 + 3.0 * (idx % 3):.1f}",
          f"{6.0 + 2.0 * ((idx + 1) % 3):.1f}",
          palette.sun_outer if idx % 2 == 0 else palette.sun_mid,
          0.22,
      )
      for idx in range(7)
  )
  # 8 staggered-lifetime interlocking golden/amber/coral/cream plasma ribbons
  ribbons = ""
  palette_cycle = (palette.sun_outer, palette.sun_flare, palette.gold, palette.sun_core)
  for k in range(8):
    age0 = k / 8.0
    age = (w_fast / tau + age0) % 1.0
    life = _q(1.0 - (cos(pi * age) ** 6))
    arm = tau * k / 8.0 - tau * age * 0.25 + 0.18 * sin(w_fast + k * 0.8)
    r0 = 58.0 - 16.0 * age
    r1 = 10.0 + 8.0 * (1.0 - age)
    wid = (4.2 + 2.2 * (k % 2)) * (0.45 + 0.55 * life)
    col = palette_cycle[k % 4]
    op = _q((0.52 if k % 4 == 3 else 0.42) * life)
    if op < 0.01:
      continue
    la, lb = [], []
    for j in range(25):
      u = j / 24.0
      t = arm + u * 2.85 + 0.28 * sin(u * 5.0 - w_fast)
      r = r0 + (r1 - r0) * u
      h = wid * (sin(pi * u) ** 0.82)
      la.append(((r - h) * cos(t), (r - h) * sin(t)))
      lb.append(((r + h) * cos(t), (r + h) * sin(t)))
    ribbons += path(pts_d(la + lb[::-1]), col, op)

  # 4 curling cut-paper solar prominence loop arcs reaching visibly OUTSIDE back_d
  prominences = ""
  for k, base_ang in enumerate((-0.48, 1.12, 2.58, 4.18)):
    pulse = _q(0.62 + 0.38 * sin(w_fast + k * 1.57))
    r_anchor = SUN_RADIUS + 14.0
    reach = SUN_RADIUS + 34.0 + 18.0 * pulse
    a0, a1 = base_ang - 0.22, base_ang + 0.22
    curl = 0.14 * sin(w_fast + k * 1.9)
    x0, y0 = r_anchor * cos(a0), r_anchor * sin(a0)
    x1, y1 = r_anchor * cos(a1), r_anchor * sin(a1)
    c1x, c1y = reach * cos(base_ang - 0.18 + curl), reach * sin(base_ang - 0.18 + curl)
    c2x, c2y = reach * cos(base_ang + 0.18 + curl), reach * sin(base_ang + 0.18 + curl)
    arc_d = f"M{x0:.2f},{y0:.2f} C{c1x:.2f},{c1y:.2f} {c2x:.2f},{c2y:.2f} {x1:.2f},{y1:.2f}"
    w_outer = _q(5.8 + 2.2 * pulse)
    prominences += (
        f'<path d="{arc_d}" fill="none" stroke="{palette.ink}" stroke-width="{_q(w_outer + 3.4):.2f}" '
        f'stroke-linecap="round" stroke-opacity="0.88"/>'
        f'<path d="{arc_d}" fill="none" stroke="{palette.sun_flare}" stroke-width="{w_outer:.2f}" '
        f'stroke-linecap="round" stroke-opacity="{_q(0.82 + 0.16 * pulse):.3f}"/>'
        f'<path d="{arc_d}" fill="none" stroke="{palette.sun_core}" stroke-width="{_q(2.2 + 0.8 * pulse):.2f}" '
        f'stroke-linecap="round" stroke-opacity="{_q(0.76 + 0.20 * pulse):.3f}"/>'
    )

  swirl_a = f'<clipPath id="{sun_clip}"><circle r="{SUN_RADIUS - 1}"/></clipPath>' + (
      f'<g clip-path="url(#{sun_clip})">'
      + group(f"rotate({(w_slow * 180.0 / pi):.2f})", granulation)
      + ribbons
      + "</g>"
  )
  art = (
      defs
      + oval(0, 0, SUN_RADIUS * 2.9, SUN_RADIUS * 2.9, f"url(#{glow_id})")
      # Layer 1: drop shadow + thick die-cut border behind sunburst
      + group("translate(6 10)", f'<path d="{back_d}" fill="{palette.ink}" fill-opacity="0.34"/>')
      + f'<path d="{back_d}" fill="{palette.ink}" transform="scale(1.06)"/>'
      + f'<path d="{back_d}" fill="{sticker}"/>'
      + f'<path d="{back_d}" fill="{palette.sun_flare}" transform="scale(0.95)"/>'
      # Curling cut-paper prominence loop arcs perched outside back_d, framed behind mid_d
      + prominences
      # Layer 2: mid undulating paper corona
      + group("translate(3 5)", f'<path d="{mid_d}" fill="{palette.ink}" fill-opacity="0.28"/>')
      + f'<path d="{mid_d}" fill="{palette.sun_outer}" stroke="{palette.ink}" stroke-width="2.2"/>'
      # Layer 3: front golden core standee + granulation + hypnotic convection vortex
      + oval(0, 0, SUN_RADIUS, SUN_RADIUS, f"url(#{core_id})")
      + swirl_a
      + f'<circle r="{SUN_RADIUS}" fill="none" stroke="{palette.ink}" stroke-width="3.2"/>'
      + oval(-18, -22, 20, 12, palette.sun_core, 0.45)
  )
  return floor_pool + group(f"translate({sx:.2f} {sy:.2f}) scale({scale:.4f})", art)


def _render_planet_standee(
    planet: PlanetWallpaper,
    idx: int,
    r_3d: float,
    r_px: float,
    orbits: int,
    phase_deg: float,
    f_fast: float,
    f_slow: float,
    palette: ThemePalette,
    anim: dict | None,
) -> tuple[float, str, str]:
  """Return (wz_depth, ground_shadow_svg, standee_svg) for painter's sorting."""
  w_fast = tau * f_fast / FAST_FRAMES
  w_slow = tau * f_slow / SolarSystemWallpaper.loop_frames
  pop = 1.0 if anim is None else anim["planets"][idx]
  if pop <= 0:
    return 0.0, "", ""
  stage_sc = 1.0 if anim is None else anim["stage"]
  r_eff = r_3d * stage_sc

  theta = radians(phase_deg) + orbits * w_slow
  wx = r_eff * cos(theta)
  wz = r_eff * sin(theta)
  bob = 5.5 * sin(w_fast + idx * 1.15)
  wy = 22.0 + bob

  gx, gy, g_persp = project_3d(wx, 0.0, wz)
  sx, sy, persp = project_3d(wx, wy, wz)

  # Subtle cast shadow directly onto the orbital plane beneath the floating standee
  sh_rx = r_px * g_persp * (1.45 if planet.slug == "saturn" else 1.05) * pop
  sh_ry = sh_rx * 0.34
  sh_op = max(0.14, 0.34 - bob * 0.012)
  ground_shadow = oval(f"{gx:.2f}", f"{gy:.2f}", f"{sh_rx:.2f}", f"{sh_ry:.2f}", palette.ink, sh_op)

  # Standee scale, slight Paper Mario wobble, and gentle planar yaw turn
  sc = (r_px / RADIUS) * persp * pop
  wobble = 2.6 * sin(w_fast + idx * 1.35)
  yaw_sx = 0.96 + 0.04 * cos(theta)

  # Die-cut backing layers (merged fill stack so Saturn/Uranus rings have zero internal seam!)
  is_light = palette.mode == "light"
  sticker_fill = palette.blush_bright if not is_light else mix(palette.catchlight, palette.sun_core, 0.18)
  card_edge = mix(palette.cut_shadow, palette.ink, 0.35 if is_light else 0.12)
  drop_dx = (1.0 if wx >= 0 else -1.0) * 14.0
  drop_dy = 22.0
  edge_dx = -max(-1.0, min(1.0, wx / 820.0)) * 14.0
  edge_dy = 8.0

  backing_drop = planet.render_paper_backing(border_px=21.0)
  backing_edge = planet.render_paper_backing(border_px=20.0)
  backing_rim = planet.render_paper_backing(border_px=22.0)
  backing_card = planet.render_paper_backing(border_px=15.0)

  body = planet.render_body(f_fast, f_slow, palette, detail="orrery", id_prefix=f"p{planet.index}_")

  # Subtle Sun-facing directional rim highlight arc on the planet standee
  sun_ang = atan2(-wy, -wx) * 180.0 / pi if (abs(wx) + abs(wy)) > 1.0 else -35.0
  sun_rim = group(
      f"rotate({sun_ang:.1f})",
      f'<circle r="{RADIUS - 4}" fill="none" stroke="{palette.sun_core}" stroke-width="10" '
      'stroke-dasharray="280 1200" stroke-dashoffset="-140" stroke-linecap="round" stroke-opacity="0.42"/>',
  )

  # Subtle far-side atmospheric haze so background planets recede naturally
  haze_svg = ""
  if wz < -60.0:
    haze_op = min(0.24, (-wz - 60.0) / 820.0 * 0.28)
    haze_svg = f'<g fill="{palette.void}" fill-opacity="{haze_op:.3f}">{planet.render_paper_backing(border_px=0.0)}</g>'

  standee = (
      group(f"translate({drop_dx:.2f} {drop_dy:.2f})", f'<g fill="{palette.ink}" fill-opacity="0.28">{backing_drop}</g>')
      + group(f"translate({edge_dx:.2f} {edge_dy:.2f})", f'<g fill="{card_edge}">{backing_edge}</g>')
      + f'<g fill="{palette.ink}">{backing_rim}</g>'
      + f'<g fill="{sticker_fill}">{backing_card}</g>'
      + body
      + sun_rim
      + haze_svg
  )

  # Orbiting miniature die-cut hero moons (Earth Luna, Jupiter Io/Europa, Saturn Titan) on 8 s fast clock
  mini_back = ""
  mini_front = ""

  def _mini_pin(mx: float, my: float, mr: float, core: str, accent: str, rim: str) -> str:
    return (
        group("translate(8 11)", f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="{mr + 14:.1f}" fill="{palette.ink}" fill-opacity="0.24"/>')
        + f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="{mr + 14:.1f}" fill="{palette.ink}"/>'
        + f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="{mr + 7:.1f}" fill="{sticker_fill}"/>'
        + f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="{mr:.1f}" fill="{core}"/>'
        + f'<circle cx="{mx - mr * 0.22:.2f}" cy="{my - mr * 0.16:.2f}" r="{mr * 0.34:.1f}" fill="{accent}" fill-opacity="0.72"/>'
        + f'<circle cx="{mx + mr * 0.30:.2f}" cy="{my + mr * 0.20:.2f}" r="{mr * 0.22:.1f}" fill="{rim}" fill-opacity="0.58"/>'
    )

  if planet.slug == "earth":
    ma = 2.0 * w_slow + 0.65
    mx, my = (RADIUS + 94.0) * cos(ma), 42.0 * sin(ma)
    m_svg = _mini_pin(mx, my, 27.0, palette.frost, palette.slate_2, palette.catchlight)
    if sin(ma) < 0:
      mini_back += m_svg
    else:
      mini_front += m_svg
  elif planet.slug == "jupiter":
    # Io (warm gold/lava) and Europa (ice/rust) orbiting Jupiter standee
    for phase_m, rx_m, ry_m, mr, c1, c2, c3 in (
        (0.4, RADIUS + 76.0, 38.0, 22.0, palette.gold, palette.lava, palette.peach),
        (3.4, RADIUS + 114.0, 52.0, 20.0, palette.ice, palette.rust, palette.frost),
    ):
      ma = 2.0 * w_slow + phase_m
      mx, my = rx_m * cos(ma), ry_m * sin(ma)
      m_svg = _mini_pin(mx, my, mr, c1, c2, c3)
      if sin(ma) < 0:
        mini_back += m_svg
      else:
        mini_front += m_svg
  elif planet.slug == "saturn":
    # Titan (golden-peach haze pin) orbiting outside Saturn's compact 392 rings
    ma = 2.0 * w_slow + 2.1
    mx, my = (RADIUS + 218.0) * cos(ma), 82.0 * sin(ma)
    m_svg = (
        f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="42" fill="{palette.peach}" fill-opacity="0.28"/>'
        + _mini_pin(mx, my, 24.0, palette.peach, palette.ridge_dark, palette.gold)
    )
    if sin(ma) < 0:
      mini_back += m_svg
    else:
      mini_front += m_svg

  # Anchor pop-up scaling cleanly toward the ground shadow during the intro
  node = group(
      f"translate({sx:.2f} {sy:.2f}) rotate({wobble:.2f}) scale({sc * yaw_sx:.4f} {sc:.4f})",
      mini_back + standee + mini_front,
  )
  return wz, ground_shadow, node


class SolarSystemWallpaper(PlanetWallpaper):
  index = 9
  slug = "solar-system"
  stem = "9-solar-system"
  title = "Solar System"
  status = "production"
  subtitle = "Full-screen fake-3D Paper Mario diorama combining all 8 solo planets"
  loop_frames = 3 * LOOP_FRAMES
  axial_tilt_deg = ROLL_DEG
  stars = ()
  companion_count = 0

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
    return _paper_sun_svg(f_fast, palette, SvgIds(id_prefix), w_slow=tau * f_slow / self.loop_frames)

  def draw_frame(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      anim: dict | None = None,
  ) -> bytes:
    ids = SvgIds("ss_")
    w_fast = tau * f_fast / FAST_FRAMES
    w_slow = tau * f_slow / self.loop_frames
    curtains = 1.0 if anim is None else anim["curtains"]
    stage_sc = 1.0 if anim is None else anim["stage"]
    sun_sc = 1.0 if anim is None else anim["sun"]

    # Shared eye/shade defs for completeness
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{OUT_W}" height="{OUT_H}" viewBox="0 0 {CANVAS_W} {CANVAS_H}">'
    s += _diorama_backdrop(palette, ids, curtains=curtains)
    s += _paper_stars_svg(w_fast, palette, anim)

    # Back orbital tracks, comet trails & asteroids (behind Sun)
    s += _orbit_tracks_svg(False, palette, stage_sc)
    s += _orbit_trails_svg(False, w_slow, palette, stage_sc)
    s += _asteroids_svg(False, w_slow, palette, stage_sc)

    back_items: list[tuple[float, str, str]] = []
    front_items: list[tuple[float, str, str]] = []
    for idx, (planet, r_3d, r_px, orbits, phase_deg) in enumerate(ORRERY_SPECS):
      wz, gsh, node = _render_planet_standee(
          planet, idx, r_3d, r_px, orbits, phase_deg, f_fast, f_slow, palette, anim
      )
      if not node:
        continue
      if wz < 0.0:
        back_items.append((wz, gsh, node))
      else:
        front_items.append((wz, gsh, node))

    back_items.sort(key=lambda item: item[0])
    front_items.sort(key=lambda item: item[0])

    # Ground shadows under back planets -> back standees
    s += "".join(gsh for _, gsh, _ in back_items)
    s += "".join(node for _, _, node in back_items)

    # Central multi-layered Paper Mario Sun
    s += _paper_sun_svg(f_fast, palette, ids, scale=sun_sc, w_slow=w_slow)

    # Front orbital tracks, comet trails & asteroids (in front of Sun)
    s += _orbit_tracks_svg(True, palette, stage_sc)
    s += _orbit_trails_svg(True, w_slow, palette, stage_sc)
    s += _asteroids_svg(True, w_slow, palette, stage_sc)

    # Ground shadows under front planets -> front standees
    s += "".join(gsh for _, gsh, _ in front_items)
    s += "".join(node for _, _, node in front_items)

    return (s + "</svg>").encode()

  def intro_params(self, k: int) -> dict:
    return orrery_intro_params(k, n_planets=len(ORRERY_SPECS), n_stars=len(PAPER_STARS))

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
        print(f"SolarSystem {name} RGB change at frame {k} {step:.3f}, nearby median {nearby:.3f}")
        if not ((nearby > 0 and 0.75 <= step / nearby <= 1.25) or abs(step - nearby) <= abs_tol):
          raise ValueError(f"SolarSystem {name} hesitates or jumps at frame {k} ({step:.3f} vs {nearby:.3f})")

    check_crop("Paper Sun", "420:420:1710:790", 420, 420)
    check_crop("Foreground Orbit", "900:260:1470:1240", 900, 260)
