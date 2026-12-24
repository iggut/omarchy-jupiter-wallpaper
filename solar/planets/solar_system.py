"""An inclined orrery framed by two sweeping arms of stardust."""

from __future__ import annotations

import subprocess as sp
from functools import lru_cache
from math import atan2, cos, degrees, pi, radians, sin, tau
from pathlib import Path
from random import Random
from statistics import median

from ..base import FAST_FRAMES, FPS, RADIUS, PlanetWallpaper
from ..intro import orrery_intro_params
from ..svg import (
    CANVAS_H, CANVAS_W, OUT_H, OUT_W, SvgIds, contour, grad, group, oval, path, pts_d,
    render_shared_defs, render_star,
)
from ..theme import ThemePalette, mix
from . import earth, jupiter, saturn
from .mars import MarsWallpaper
from .mercury import MercuryWallpaper
from .neptune import NeptuneWallpaper
from .uranus import UranusWallpaper
from .venus import VenusWallpaper

# Tilt the orbital plane up towards the right. The optical centre sits above
# the frame centre to leave room for the larger, near side of each orbit.
CX, CY = 960, 503
CAM_Z = 5500
TILT_Y = 0.415
ROLL_DEG = -16
_CS_R, _SN_R = cos(radians(ROLL_DEG)), sin(radians(ROLL_DEG))
SUN_RADIUS = 111
ASTEROID_R = 481

# Only the planets and their wakes follow the full orbital period.
MOON_ORBIT_FRAMES = 24 * FPS
SUN_FRAMES = 48 * FPS
ASTEROID_FRAMES = 48 * FPS

# Planet, orbit radius, apparent globe radius, turns per 96 s, opening longitude.
ORRERY_SPECS = (
    (MercuryWallpaper(), 177, 24, 2, 179),
    (VenusWallpaper(), 262, 36, 1, 5),
    (earth.EarthWallpaper(), 347, 44, 1, 206),
    (MarsWallpaper(), 425, 32, 1, 293),
    (jupiter.JupiterWallpaper(), 542, 96, 1, 155),
    (saturn.SaturnWallpaper(), 652, 78, 1, 350),
    (UranusWallpaper(), 752, 52, 1, 258),
    (NeptuneWallpaper(), 835, 53, 1, 66),
)

STARS = (
    (166, 562, 6), (278, 448, 14), (314, 402, 4), (432, 322, 5),
    (598, 220, 10), (644, 249, 4), (810, 146, 5), (1144, 96, 6),
    (1726, 149, 9), (1765, 180, 4), (1809, 548, 6), (1640, 717, 12),
    (1683, 686, 4), (1450, 792, 6), (1338, 900, 9), (1296, 882, 4),
    (1094, 961, 4), (732, 982, 7), (247, 967, 5), (176, 938, 11),
    (606, 608, 7), (629, 593, 3), (740, 695, 5), (849, 341, 5),
    (1156, 376, 6), (1288, 285, 7), (1310, 280, 3), (1352, 404, 4),
)


def project_3d(wx: float, wy: float, wz: float) -> tuple[float, float, float]:
  """Project world (x, y-up, z-toward-camera) into screen coordinates and scale."""
  scale = CAM_Z / (CAM_Z - wz)
  x, y = wx * scale, (wz * TILT_Y - wy) * scale
  return CX + x * _CS_R - y * _SN_R, CY + x * _SN_R + y * _CS_R, scale


def _wind(knots: list[tuple[float, float, float]], color: str, opacity: float, seed: float) -> str:
  """Lay a split brush along a backbone of hand-placed (x, y, width) knots."""
  banks = [([], []) for _ in range(3)]
  line = contour(knots, steps=34)
  for j, (x, y, width) in enumerate(line):
    u = j / (len(line)-1)
    a, b = line[max(0, j-1)], line[min(len(line)-1, j+1)]
    theta = atan2(b[1]-a[1], b[0]-a[0])
    dx, dy = -sin(theta), cos(theta)
    t = seed + 29*u
    for k, (upper, lower) in enumerate(banks):
      for bank, side in ((upper, 1), (lower, -1)):
        n = (side, 1.16 + side*.046, -1.05 - .14*sin(7*u) + side*.024)[k]
        v = width * n
        v += min(9, abs(width)*.29) * (
            .39*sin(t + n) + .32*sin(1.77*t - n) + .12*sin(5*t+n) + .06*cos(11*t)
        )
        # Shear each soft fold in the direction of the stroke.
        run = min(abs(width), 15) * (.7*cos(t + n) + .43*sin(1.75*t + n) + .16*cos(4*t))
        bank.append((x + v*dx + run*dy, y + v*dy - run*dx))
  return "".join(path(pts_d(a + b[::-1]), color, opacity * fade)
                 for (a, b), fade in zip(banks, (1, .74, .67)))


@lru_cache(maxsize=4)
def _stardust(p: ThemePalette, prefix: str, reveal: float) -> str:
  """Two arcs of windblown dust framing a cutout of the solo planets' sky."""
  bg = f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{p.void}"/>'
  if reveal <= 0:
    return bg
  ids = SvgIds(prefix)
  sky = ids.url("wash")
  defs = grad(ids.i("wash"), p.sky_start, p.sky_end,
              'gradientUnits="userSpaceOnUse" x1="-580" y1="235" x2="520" y2="-290"')
  ink = p.void
  art = (
      _wind([(-804, -5, 0), (-688, -121, 16), (-433, -213, 39), (-78, -258, 30),
             (390, -238, 22), (679, -147, 31), (785, -23, 17), (717, 121, 0)], sky, .21, .1)
      + _wind([(720, -176, 0), (839, 23, 15), (735, 169, 9), (492, 288, 0)], sky, .15, 2)
      + _wind([(816, 13, 0), (710, 130, 8), (571, 190, 28), (226, 274, 55),
               (-187, 306, 19), (-569, 258, 29), (-764, 163, 16), (-842, 16, 0)], sky, .24, .8)
      + _wind([(-810, 98, 0), (-635, 243, 8), (-349, 327, 20), (0, 353, 5), (330, 316, 0)], sky, .13, 2)
      + _wind([(-574, -160, 0), (-727, -14, 23), (-688, 109, 35), (-424, 172, 39),
               (-28, 268, 0)], sky, .22, 4)
      + _wind([(-609, -98, 0), (-66, -157, 94), (373, -175, 60), (574, -145, 50),
               (717, -60, 26), (695, 39, 0)], sky, .32, 3)
      + _wind([(-658, 56, 0), (-545, 27, 34), (-340, -35, 86), (-101, -29, 134),
               (264, -82, 101), (526, -93, 79), (666, -76, 31), (713, -16, 0)], sky, .94, 4)
      + _wind([(-531, -48, 0), (-616, 57, 42), (-545, 126, 65), (-311, 133, 76), (57, 67, 101),
               (329, 30, 72), (553, 5, 29), (653, -47, 0)], sky, .88, .4)
      + _wind([(-634, 118, 0), (-391, 220, 30), (-146, 205, 20), (277, 94, 0)], sky, .48, 3)
      + _wind([(-710, -41, 0), (-375, -156, 7), (23, -218, 17), (477, -191, 0)], sky, .49, 5)
      + _wind([(-648, 65, 0), (-565, 65, 11), (-362, 29, 14), (-215, -56, 0)], ink, .43, 1)
      + _wind([(100, 128, 0), (271, 99, 14), (446, 30, 21), (644, -19, 0)], ink, .34, 2)
      + _wind([(-604, 89, 0), (-430, 64, 6), (-319, 11, 7), (-128, -85, 0)], p.cut_highlight, .46, 5)
      + _wind([(62, 106, 0), (341, 34, 7), (466, -29, 9), (682, -68, 0)], p.cut_highlight, .51, 1)
      + _wind([(-228, -154, 0), (-421, -62, 4), (-558, -42, 14), (-665, 12, 9),
               (-627, 111, 0)], sky, .78, 6)
      + _wind([(476, -111, 0), (587, -133, 5), (701, -85, 16), (689, 4, 12),
               (541, 85, 4), (474, 130, 0)], sky, .74, 3)
      + _wind([(279, 199, 0), (473, 144, 4), (578, 78, 14), (673, 33, 0)], sky, .69, 1)
      + _wind([(-578, 135, 0), (-331, 167, 6), (-121, 113, 0)], p.cut_highlight, .4, 2)
      + _wind([(-74, -169, 0), (154, -139, 7), (478, -133, 0)], p.cut_highlight, .4, 5)
  )
  return bg + defs + group(f"translate({CX} {CY}) rotate({ROLL_DEG}) scale({reveal:.5f})", art)


def _stars(w: float, p: ThemePalette, anim: dict | None) -> str:
  paper = p.cut_highlight if p.mode == "dark" else p.cut_shadow
  out = []
  for i, (x, y, r) in enumerate(STARS):
    scale = 1 if anim is None else anim["stars"][i]
    color = (p.sky_start, paper, p.sky_end)[i % 3] if i < 20 else p.ink
    out.append(render_star(x, y, r, w, i, color, scale))
  # Seeded pinpricks are stationary. Only the larger four-point stars pulse.
  rng = Random(1977)
  for i in range(290):
    a, r = rng.uniform(0, tau), rng.uniform(350, 1010)
    x, y, _ = project_3d(r * cos(a), rng.gauss(0, 50), r * sin(a))
    color = (p.sky_start, paper, p.sky_end, p.ink)[i % 4]
    size = rng.uniform(.55, 2.1)
    out.append(oval(f"{x:.1f}", f"{y:.1f}", f"{size:.1f}", f"{size:.1f}", color, rng.uniform(.35, .9)))
  opacity = 1 if anim is None else min(1, anim["dust"])
  return f'<g opacity="{opacity:.4f}">' + "".join(out) + "</g>"


def _arc(r: float, start: float, span: float, width: float, color: str, alpha: float) -> str:
  """Taper both sides of a projected arc to hairlines at the endpoints."""
  inner, outer = [], []
  steps = int(abs(span) * 35) + 2
  for j in range(steps + 1):
    u = j / steps
    a = start + span * u
    h = width * sin(pi * u) ** .72
    x, z = cos(a), sin(a)
    inner.append(project_3d((r - h) * x, 0, (r - h) * z)[:2])
    outer.append(project_3d((r + h) * x, 0, (r + h) * z)[:2])
  return path(pts_d(inner + outer[::-1]), color, alpha)


def _orbits(w: float, p: ThemePalette, stage: float) -> str:
  if stage <= 0:
    return ""
  out = []
  bright = p.cut_highlight if p.mode == "dark" else p.cut_shadow
  for i, (_, r, _, turns, phase) in enumerate(ORRERY_SPECS):
    r *= stage
    line = p.ink if i < 4 else bright
    out.append(_arc(r, 0, pi, 1.6, line, .34))
    out.append(_arc(r, pi, pi, 1.3, line, .24))
    # Sliding flecks of light along the wakes, brightest just behind each planet.
    a = radians(phase) + turns * w
    color = (p.sun_core, p.rim_light, p.frost)[i % 3]
    out.append(_arc(r, a - 1.13, 1.13, 3.6, color, .62))
    out.append(_arc(r + 6, a - .73, .51, 1.1, bright, .52))
  return "".join(out)


def _rotation(angle: float) -> float:
  # A half-frame advances by exactly 0.15625 degrees. Rounding that to four
  # places can send equivalent angles on opposite sides of a raster boundary.
  return round(degrees(atan2(sin(angle), cos(angle))), 5)


def _asteroids(front: bool, w: float, p: ThemePalette, stage: float) -> str:
  if stage <= 0:
    return ""
  rng = Random(433)
  out = []
  for i in range(84):
    a = tau * i / 84 + w + rng.uniform(-.03, .03)
    r = (ASTEROID_R + rng.gauss(0, 14)) * stage
    altitude = rng.gauss(0, 7)
    size = rng.uniform(1.0, 4.6) * stage
    if (sin(a) > 0) != front:
      continue
    x, y, scale = project_3d(r * cos(a), altitude, r * sin(a))
    rock = path("M-1.1 -.1 L-.55 -.85 .2 -1 .95 -.38 1 .38 .3 .85 -.63 .76Z", p.ink, .85)
    rock += path("M-1.1 -.1 L-.55 -.85 .2 -1 .95 -.38 .1 -.5Z", p.blush_bright)
    out.append(group(f"translate({x:.2f} {y:.2f}) rotate({i * 137 + _rotation(w):.5f}) scale({size * scale:.3f})", rock))
  return "".join(out)


def _sun(p: ThemePalette, ids: SvgIds, w: float, slow: float, scale: float) -> str:
  """A backlit ball of plasma with a windblown corona and looping prominences."""
  if scale <= 0:
    return ""
  glow, surface, clip = ids.i("halo"), ids.i("sun"), ids.i("photosphere")
  defs = (
      f'<radialGradient id="{glow}">'
      f'<stop stop-color="{p.sun_mid}" stop-opacity=".85"/>'
      f'<stop offset=".37" stop-color="{p.sun_outer}" stop-opacity=".6"/>'
      f'<stop offset=".65" stop-color="{p.sun_flare}" stop-opacity=".22"/>'
      f'<stop offset="1" stop-color="{p.sun_flare}" stop-opacity="0"/>'
      '</radialGradient>'
      f'<radialGradient id="{surface}" cx=".69" cy=".24" r=".85">'
      f'<stop stop-color="{p.sun_core}"/>'
      f'<stop offset=".51" stop-color="{mix(p.sun_core, p.sun_mid, .56)}"/>'
      f'<stop offset=".81" stop-color="{p.sun_outer}"/>'
      f'<stop offset="1" stop-color="{p.sun_flare}"/>'
      '</radialGradient>'
      f'<clipPath id="{clip}"><circle r="{SUN_RADIUS}"/></clipPath>'
  )
  halo = oval(0, 0, 302, 302, ids.url("halo"))
  # Pull wet edges into long, uneven points in the direction of the wind.
  for k, (color, width, opacity) in enumerate((
      (p.sun_flare, 47, .36), (p.sun_flare, 32, .89),
      (p.sun_outer, 25, 1), (p.sun_mid, 14, .89), (p.sun_core, 7, .93),
  )):
    pts = []
    for j in range(450):
      a = tau * j / 450
      wave = a + .042 * sin(6*a - w) + .016 * cos(11*a + w + .3*k)
      plume = (.48 + .24*sin(9*wave - slow + .2*k) + .15*cos(17*wave + w)
               + .09*sin(23*wave - w + k) + .05*sin(47*wave + .4*k))
      h = width * (.19 + plume**2)
      t = a + .006*h
      pts.append(((SUN_RADIUS + h)*cos(t), (SUN_RADIUS + h)*sin(t)))
    halo += path(pts_d(pts), color, opacity)
  # The inner and outer strands share moving roots. Their arches peel
  # apart as fresh plasma rises off the limb, then subside together.
  lift = 7 * sin(w)
  bend = 5 * cos(w)
  halo += (
      _wind([(-74, -69, 0), (-101, -100, 11), (-137, -103 - lift, 8),
             (-154 - bend, -85, 5), (-146, -57, 7), (-89, -48, 0)], p.sun_flare, .97, 2)
      + _wind([(-49, -108, 0), (-94, -110, 6), (-134, -111 - lift, 4),
               (-153 - bend, -91, 2), (-158, -73, 0)], p.sun_outer, .89, 6)
      + _wind([(-66, -78, 0), (-110, -98, 6), (-140, -97 - lift, 2),
               (-148 - bend, -80, 1), (-123, -63, 0)], p.sun_mid, 1, 1)
      + _wind([(-88, -44, 0), (-136, -51, 5), (-167 - bend, -82, 1),
               (-146, -111 - lift, 0)], p.sun_mid, .86, 4)
      + _wind([(-96, -55, 0), (-133, -66, 5), (-139, -82, 2), (-127, -91, 0)], p.sun_core, .81, 2)
      + _wind([(87, 44, 0), (124, 52, 10), (152, 76 + bend, 6), (174, 65 + lift, 0)], p.sun_flare, .95, 5)
      + _wind([(68, 85, 0), (104, 92, 8), (118, 73 - lift, 7),
               (135, 67 - lift, 3), (158, 79, 0)], p.sun_outer, .94, 3)
      + _wind([(73, 101, 0), (107, 84, 4), (124, 59 - lift, 3), (144, 68, 0)], p.sun_mid, .97, 1)
      + _wind([(83, 86, 0), (121, 103 + bend, 3), (138, 87, 0)], p.sun_flare, .87, 6)
  )
  # Interleaved, tapered curls, each swept from the limb through a different
  # part of the disc. Their fringes follow the very same flow as the cores.
  clouds = ""
  for i, (angle, reach, span, width, color, alpha) in enumerate((
      (1.26, 78, 2.81, 8, p.sun_flare, .66), (2.96, 63, 1.95, 10, p.sun_core, .93),
      (.24, 42, 2.37, 11, p.sun_flare, .39), (4.18, 36, 2.74, 4, p.sun_outer, .77),
      (5.35, 53, 2.22, 9, p.sun_core, .82), (1.86, 32, 1.6, 11, p.sun_mid, .64),
      (.85, 15, 1.88, 5, p.sun_core, .82), (3.87, 12, 1.46, 6, p.sun_core, .69),
  )):
    for offset, size, opacity in ((0, 1, alpha), (-1.4, .16, alpha), (1.27, .26, alpha*.7)):
      left, right = [], []
      for j in range(81):
        u = j / 80
        a = angle + span*u + .1*sin(6*u - w + i)
        t = 12*u - .55*i - w
        r = 124 - reach*u + 3.4*sin(t) + 1.6*sin(t*3 + w) + .6*sin(9*t)
        r += width * offset * (1 + .24*cos(t))
        h = size * width * sin(pi*u)**.8 * (.87 + .29*cos(t) + .14*cos(5*t))
        left.append(((r-h)*cos(a), (r-h)*sin(a)))
        right.append(((r+h)*cos(a), (r+h)*sin(a)))
      clouds += path(pts_d(left + right[::-1]), color, opacity)
  clouds += (
      _wind([(-114, 21, 0), (-89, 50, 6), (-40, 54, 7), (-7, 26, 4),
             (21, 21, 2), (42, 35, 0)], p.sun_core, .72, 4)
      + _wind([(92, -62, 0), (56, -39, 6), (40, -7, 2), (24, 7, 0)], p.sun_outer, .55, 1)
      + _wind([(-73, -32, 0), (-32, -30, 4), (3, -9, 3), (22, -10, 0)], p.sun_mid, .71, 3)
      + path("M-71 24 Q-62 10 -53 19 Q-49 26 -64 31 Q-74 30 -71 24Z M-50 14 Q-44 5 -39 11 Q-40 19 -50 14Z",
             p.sun_flare, .52)
      + oval(-63, 23, 5, 3.8, p.storm_shade, .32)
  )
  # Small islands of granulation follow the convection bands.
  rng = Random(11)
  for i in range(61):
    a = rng.uniform(0, tau)
    r = rng.uniform(43, 103)
    x, y = r*cos(a), r*sin(a)
    size = rng.uniform(.45, 2.1)
    clouds += oval(f"{x:.2f}", f"{y:.2f}", f"{size:.2f}", f"{size*.74:.2f}",
                   p.sun_core if i % 3 else p.sun_outer, .64)
  disc = (oval(0, 0, SUN_RADIUS, SUN_RADIUS, ids.url("sun"))
          + f'<g clip-path="url(#{clip})">' + group(f"rotate({_rotation(slow):.5f})", clouds) + '</g>')
  return defs + group(f"translate({CX} {CY}) scale({scale:.5f})", halo + disc)


# Reuse the portraits (including their terrain, gazes and blinks) from the
# solo scenes. Place each orbit in the equatorial plane of its planet.
# Companion index, solo pose, orbital radius, height, moon radius, phase.
MOONS = {
    "earth": ((0, earth.MOON_POS, 344, 99, 54, .6),),
    "jupiter": ((3, jupiter.MOONS[3], 300, 76, 33, .42),
                (2, jupiter.MOONS[2], 357, 92, 28, 3.52)),
    "saturn": ((0, saturn.MOONS[0], 457, 106, 37, 2.23),),
}


def _moons(planet: PlanetWallpaper, p: ThemePalette, f_fast: float, moon_phase: float) -> tuple[str, str]:
  back, front = "", ""
  for i, pose, rx, ry, radius, phase in MOONS.get(planet.slug, ()):
    a = moon_phase + phase
    x, y, size = pose[:3]
    mult = [0.0] * planet.companion_count
    mult[i] = 1.0
    ids = SvgIds(f"p{planet.index}_m{i}_")
    art = render_shared_defs(p, ids) + planet.render_companions(
        f_fast, p, anim={"sprites": mult}, id_prefix=ids.prefix)
    pose_svg = group(
        f"translate({rx*cos(a):.2f} {ry*sin(a):.2f}) scale({radius/size:.5f}) translate({-x} {-y})",
        art,
    )
    if sin(a) < 0:
      back += pose_svg
    else:
      front += pose_svg
  return back, front


def _southern_belts(planet: PlanetWallpaper, w: float, p: ThemePalette) -> str:
  """Continue the jets below the latitude where the solo medallion crops them."""
  out = []
  for i, (latitude, width, opacity) in enumerate(((108, 4, .44), (145, 9, .64), (178, 6, .44), (198, 2, .32))):
    if i == 0 and planet.slug != "jupiter":
      continue
    if i == 1 and planet.slug != "jupiter":
      latitude = 159
    left, right = [], []
    for j in range(141):
      a = pi * (j/140 - .5)
      t = (9 - i)*a - w + 2.25*i
      y = latitude + 17*(cos(a)-1) + 3.3*sin(t) + 1.9*cos(3*t + a) + .94*sin(8*t)
      h = width * (.77 + .24*sin(t + i) + .19*cos(4*t))
      for bank, v in ((left, y-h), (right, y+h)):
        bank.append(((RADIUS**2 - v**2)**.5 * sin(a), v))
    tint = p.periwinkle if planet.slug == "neptune" else p.rim_light
    out.append(path(pts_d(left + right[::-1]), tint, opacity))
  return "".join(out)


def planet_position(idx: int, slow: float, stage: float = 1) -> tuple[float, float, float, float]:
  """Return screen centre, projected radius and depth at a given orbital phase."""
  _, orbit, size, turns, phase = ORRERY_SPECS[idx]
  a = radians(phase) + turns * slow
  orbit *= stage
  z = orbit * sin(a)
  x, y, perspective = project_3d(orbit * cos(a), 0, z)
  return x, y, size * perspective, z


def _planet(
    idx: int, orbit_phase: float, f_fast: float, f_slow: float, p: ThemePalette, anim: dict | None,
) -> tuple[float, str]:
  planet = ORRERY_SPECS[idx][0]
  pop = 1 if anim is None else anim["planets"][idx]
  if pop <= 0:
    return 0, ""
  x, y, radius, z = planet_position(idx, orbit_phase, 1 if anim is None else anim["stage"])
  sc = radius * pop / RADIUS
  # A dark paper edge and a tapered sliver of reflected sunlight. The far
  # limb carries a trace of reflected colour from the sky.
  edge = f'<g fill="{p.ink}">{planet.render_paper_backing(border_px=7)}</g>'
  detail = "full" if planet.slug in ("mercury", "earth") else "orrery"
  # Supply the same local surface frame as the solo scene. The cloud
  # generators only lay out a finite set of neighbouring bands per turn.
  surface_frame = f_slow % planet.loop_frames
  art = planet.render_body(f_fast, surface_frame, p, detail=detail, id_prefix=f"p{planet.index}_")
  if planet.slug in ("jupiter", "venus", "neptune"):
    drift = tau * surface_frame / planet.loop_frames
    art += _southern_belts(planet, -drift if planet.slug == "venus" else drift, p)
  limb = f'<circle r="220" fill="none" stroke="{p.sky_end}" stroke-width="5" stroke-opacity=".36"/>'
  rim = path("M0 -222 A222 222 0 0 1 0 222 A215 222 0 0 0 0 -222Z", p.sun_mid, .88)
  direction = degrees(atan2(CY - y, CX - x)) - planet.axial_tilt_deg
  # Turn a translucent terminator towards the Sun as the planet orbits.
  shade = f"p{planet.index}_night"
  lighting = (
      f'<linearGradient id="{shade}">'
      f'<stop stop-color="{p.ink}" stop-opacity=".43"/>'
      f'<stop offset=".58" stop-color="{p.ink}" stop-opacity="0"/>'
      f'<stop offset=".82" stop-color="{p.sun_outer}" stop-opacity=".04"/>'
      f'<stop offset="1" stop-color="{p.sun_mid}" stop-opacity=".29"/>'
      '</linearGradient>'
      + oval(0, 0, RADIUS, RADIUS, f"url(#{shade})")
  )
  light = limb + group(f"rotate({direction:.3f})", lighting + rim)
  if planet.slug == "saturn":
    light = group("scale(1 .92)", light)
  art += light
  behind, ahead = _moons(planet, p, f_fast, tau * f_slow / MOON_ORBIT_FRAMES)
  return z, group(
      f"translate({x:.3f} {y:.3f}) scale({sc:.6f}) rotate({planet.axial_tilt_deg:g})",
      behind + edge + art + ahead,
  )


class SolarSystemWallpaper(PlanetWallpaper):
  index = 9
  slug = "solar-system"
  stem = "9-solar-system"
  title = "Solar System"
  status = "production"
  subtitle = "Eight worlds in orbit through sweeping currents of stardust"
  loop_frames = 96 * FPS
  axial_tilt_deg = ROLL_DEG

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
    return _sun(palette, SvgIds(id_prefix), tau * f_fast / FAST_FRAMES,
                tau * f_slow / SUN_FRAMES, 1 if anim is None else anim["sun"])

  def draw_frame(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      anim: dict | None = None,
  ) -> bytes:
    ids = SvgIds("ss_")
    orbit_phase = tau * f_slow / self.loop_frames
    stage = 1 if anim is None else anim["stage"]
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{OUT_W}" height="{OUT_H}" viewBox="0 0 {CANVAS_W} {CANVAS_H}">'
    s += _stardust(palette, ids.prefix, 1 if anim is None else anim["dust"])
    s += _stars(tau * f_fast / FAST_FRAMES, palette, anim)
    s += _orbits(orbit_phase, palette, stage)
    bodies = sorted(_planet(i, orbit_phase, f_fast, f_slow, palette, anim) for i in range(len(ORRERY_SPECS)))
    for front in (False, True):
      if front:
        s += self.render_body(f_fast, f_slow, palette, id_prefix=ids.prefix, anim=anim)
      s += _asteroids(front, tau * f_slow / ASTEROID_FRAMES, palette, stage)
      s += "".join(node for z, node in bodies if (z >= 0) == front)
    return (s + "</svg>").encode()

  def intro_params(self, k: int) -> dict:
    return orrery_intro_params(k, n_planets=len(ORRERY_SPECS), n_stars=len(STARS))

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

    check_crop("Sun", "420:420:1710:796", 420, 420)
    check_crop("Foreground Orbit", "900:260:1470:1240", 900, 260)
