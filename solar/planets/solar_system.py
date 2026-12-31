"""An inclined orrery against a tilted sweep of interstellar dust."""

from __future__ import annotations

import subprocess as sp
from functools import lru_cache
from math import atan2, cos, degrees, hypot, pi, radians, sin, tau
from pathlib import Path
from random import Random
from statistics import median

from ..asteroids import asteroid
from ..base import FAST_FRAMES, FPS, RADIUS, PlanetWallpaper
from ..geometry import CX, CY, ORBITS, ROLL_DEG, SYSTEM_FRAMES, View, planet_position, project_3d
from ..orbits import SCALES, orbital_phase, positions, render_globe
from ..lighting import moon_light, shadow_ink
from ..intro import orrery_intro_params
from ..nebula import stardust as _stardust
from ..sky import orbit_screen, orbit_stroke, pinprick, star_field
from ..svg import (
    CANVAS_H, CANVAS_W, OUT_H, OUT_W, SvgIds, group, oval,
    render_eye_gal_def, render_shared_defs,
)
from ..sun import SUN_RADIUS as SUN_RADIUS, solar_layers
from ..theme import ThemePalette
from . import earth, jupiter, mars, neptune, saturn, uranus
from .mercury import MercuryWallpaper
from .venus import VenusWallpaper

ASTEROID_R = 481

# Two solar rotations per complete orbit of the belt.
SUN_FRAMES = 48 * FPS
ASTEROID_FRAMES = SYSTEM_FRAMES

PLANETS = (
    MercuryWallpaper(), VenusWallpaper(), earth.EarthWallpaper(), mars.MarsWallpaper(),
    jupiter.JupiterWallpaper(), saturn.SaturnWallpaper(), uranus.UranusWallpaper(), neptune.NeptuneWallpaper(),
)
ORRERY_SPECS = tuple((planet, *orbit) for planet, orbit in zip(PLANETS, ORBITS, strict=True))

STARS = (
    (166, 562, 6), (278, 448, 14), (314, 402, 4), (432, 322, 5),
    (598, 220, 10), (644, 249, 4), (810, 146, 5), (1144, 96, 6),
    (1726, 149, 9), (1765, 180, 4), (1809, 548, 6), (1640, 717, 12),
    (1683, 686, 4), (1450, 792, 6), (1338, 900, 9), (1296, 882, 4),
    (1094, 961, 4), (732, 982, 7), (247, 967, 5), (176, 938, 11),
    (606, 608, 7), (629, 593, 3), (740, 695, 5), (849, 341, 5),
    (1156, 376, 6), (1288, 285, 7), (1310, 280, 3), (1352, 404, 4),
)


def _camera_scale(distance: float) -> float:
  return 1 + 1.14 * distance


def _camera(art: str, distance: float) -> str:
  """Frame one depth plane of the pullback about the Sun's optical centre."""
  if distance <= 0:
    return art
  return group(
      f"translate({CX} {CY}) rotate({-5 * distance:.5f}) scale({_camera_scale(distance):.6f}) "
      f"translate({-CX} {-CY})", art,
  )


def _expose(art: str, amount: float) -> str:
  return art if amount >= 1 else f'<g opacity="{amount:.5f}">{art}</g>'


@lru_cache(maxsize=8)
def _star_pinpricks(p: ThemePalette) -> str:
  """Precompute stationary background star pinpricks once per palette."""
  rng = Random(1977)
  out = []
  for i in range(290):
    a, r = rng.uniform(0, tau), rng.uniform(350, 1010)
    x, y, _ = project_3d(r * cos(a), rng.gauss(0, 50), r * sin(a))
    size = rng.uniform(.55, 2.1)
    out.append(pinprick(x, y, size, rng.uniform(.35, .9), i, p))
  return "".join(out)


def _stars(w: float, p: ThemePalette, anim: dict | None) -> str:
  stars = star_field(STARS, p, SvgIds("ss_stars_"), w,
                     None if anim is None else anim["stars"], bright=20)
  opacity = 1 if anim is None else anim["pinpricks"]
  return f'<g opacity="{opacity:.4f}">' + _star_pinpricks(p) + stars + "</g>"


def _orbits(w: float, p: ThemePalette, traces: list[float] | None = None) -> str:
  ids = SvgIds("ss_")
  out = []

  def arc(radius, start, span, width, color, strength):
    def projected(angle, offset):
      r = radius + offset
      return project_3d(r * cos(angle), 0, r * sin(angle))[:2]

    return orbit_stroke(projected, start, span, width, color, strength, ids.url("orbit_screen"))

  bright = p.cut_highlight if p.mode == "dark" else p.cut_shadow
  for i, (_, r, _, turns, phase) in enumerate(ORRERY_SPECS):
    trace = 1 if traces is None else traces[i]
    if trace <= 0:
      continue
    # Draw the near and far sides on their actual paths. The tips meet at
    # the two nodes and the luminous wake unfurls behind its moving world.
    line = p.ink if i < 4 else bright
    out.append(arc(r, 0, pi * trace, 1.6, line, .21))
    out.append(arc(r, pi, pi * trace, 1.3, line, .14))
    # Sliding flecks of light along the wakes, brightest just behind each planet.
    a = radians(phase) + turns * w
    color = (p.sun_core, p.rim_light, p.frost)[i % 3]
    out.append(arc(r, a - 1.13 * trace, 1.13 * trace, 3.6, color, .31))
    out.append(arc(r + 6, a - .73 * trace, .51 * trace, 1.1, bright, .22))
  return orbit_screen(p, ids) + "".join(out) if out else ""


def _rotation(angle: float) -> float:
  # A half-frame advances by exactly 0.15625 degrees. Rounding that to four
  # places can send equivalent angles on opposite sides of a raster boundary.
  return round(degrees(atan2(sin(angle), cos(angle))), 5)


def _asteroids(w: float, p: ThemePalette, stage: float, obstacles, moons=()):
  if stage <= 0:
    return
  rng = Random(433)
  for i in range(84):
    a = tau * i / 84 + w + rng.uniform(-.03, .03)
    r = ASTEROID_R + rng.gauss(0, 14)
    altitude = rng.gauss(0, 7)
    radius = rng.uniform(1.0, 4.6)
    size = radius * stage
    x, y, scale = project_3d(r * cos(a), altitude, r * sin(a))
    z = r * sin(a)
    # The compressed belt intersects the giants' illustrated orbits.
    # Fade only in the clearance zone where a depth swap could be visible.
    clearance = min((hypot(x-px, y-py, z-pz) - radius for px, py, pz, radius in obstacles), default=24 + size*scale)
    # Even a distant rock can obscure a small moon in projection. Leave
    # a soft margin around its portrait, without dimming the moon itself.
    for mx, my, mr in moons:
      clearance = min(clearance, hypot(x-mx, y-my) - mr - 3)
    fade = max(0, min(1, (clearance - size*scale) / 24))
    if fade == 0:
      continue
    turns = (3, -2, 5, 2, -4, 1, -3)[i % 7]
    spin = (i * 137 + _rotation(turns * w)) % 360
    sun = View(x, y, scale, z, spin).sun()
    rock = asteroid(i, radius, sun, p)
    rock = f'<g opacity="{fade*fade*(3-2*fade):.4f}">{rock}</g>'
    yield z, group(f"translate({x:.2f} {y:.2f}) rotate({spin:.5f}) scale({size * scale / 24:.6f})", rock)


def _sun(p: ThemePalette, ids: SvgIds, w: float, slow: float, reveal: float) -> tuple[str, str]:
  """Keep the diffuse halo behind all orbits and the luminous body at depth zero."""
  if reveal <= 0:
    return "", ""
  surface_defs, disc = solar_layers(p, ids, w, slow)
  defs = (
      f'<radialGradient id="{ids.i("halo")}">'
      f'<stop stop-color="{p.sun_mid}" stop-opacity=".85"/>'
      f'<stop offset=".37" stop-color="{p.sun_outer}" stop-opacity=".6"/>'
      f'<stop offset=".65" stop-color="{p.sun_flare}" stop-opacity=".22"/>'
      f'<stop offset="1" stop-color="{p.sun_flare}" stop-opacity="0"/>'
      '</radialGradient>'
  ) + surface_defs
  halo = oval(0, 0, 302, 302, ids.url("halo"))
  placement = f"translate({CX} {CY}) scale(1.00000)"
  return (defs + group(placement, _expose(halo, reveal ** .5)),
          group(placement, _expose(disc, reveal)))


# Keep the same moon-to-globe proportions as the individual portraits.
MOONS = {
    slug: tuple((i, pose, pose[2] / SCALES[slug]) for i, pose in enumerate(poses))
    for slug, poses in (
        ("earth", (earth.MOON_POS,)), ("mars", mars.MOONS),
        ("jupiter", jupiter.MOONS), ("saturn", saturn.MOONS),
        ("uranus", uranus.MOONS), ("neptune", neptune.MOONS),
    )
}


def _moons(
    planet: PlanetWallpaper, p: ThemePalette, f_fast: float, moon_phase: float,
    parent: tuple[float, float, float, float], *, zoom: float = 1.,
) -> tuple[list, str]:
  layers, shadows = [], ""
  if planet.slug not in MOONS:
    return layers, shadows
  view = View(*parent, planet.axial_tilt_deg)
  sun = view.sun()
  oblate = getattr(planet, "oblate", 1.0)
  sh_col = shadow_ink(p)
  points = positions(planet, moon_phase)
  for i, pose, radius in MOONS[planet.slug]:
    x, y, size, _, (dx, vx, dy, vy) = pose[:5]
    wobble = tau*f_fast / FAST_FRAMES
    x += dx*(1-cos(wobble)) + vx*sin(wobble)
    y += dy*(1-cos(wobble)) + vy*sin(wobble)
    u, v, depth = points[i]
    mx, my, mz = view.project(points[i])
    shadow, coverage = sun.eclipse(
        u, v, depth, radius, sh_col,
        ids=SvgIds(f"p{planet.index}_msh{i}_"), oblate=oblate, detail="orrery",
    )
    shadows += shadow
    _, u_m, v_m = sun.moon_eclipse_info(u, v, depth, radius)
    light = moon_light(
        view.sun(points[i]),
        coverage,
        p,
        ids=SvgIds(f"p{planet.index}_ml{i}_"),
        eclipse_info=(u_m, v_m, radius),
        blood_moon=(planet.slug == "earth"),
        screen_radius=radius * view.scale * zoom,
        detail="orrery",
    )
    mult = [0.0] * planet.companion_count
    mult[i] = 1.0
    ids = SvgIds(f"p{planet.index}_m{i}_")
    if planet.slug == "earth":
      lighting = {"illumination": light}
    elif planet.slug in ("jupiter", "saturn", "neptune"):
      lighting = {"moon_lights": [light]*len(mult), "moon_coverages": [coverage]*len(mult)}
    else:
      lighting = {"moon_lights": [light]*len(mult)}
    art = render_eye_gal_def(p, ids) + planet.render_companions(
        f_fast, p, anim={"sprites": mult}, id_prefix=ids.prefix, **lighting)
    pose_svg = group(
        f"translate({u:.2f} {v:.2f}) scale({radius/size:.5f}) translate({-x} {-y})",
        art,
    )
    layers.append((mz, pose_svg, mx, my, radius*view.scale))
  return layers, shadows


def _planet(
    idx: int, orbit_phase: float, f_fast: float, f_slow: float, p: ThemePalette, anim: dict | None,
) -> list:
  planet = ORRERY_SPECS[idx][0]
  reveal = 1 if anim is None else anim["planets"][idx]
  if reveal <= 0:
    return []
  x, y, radius, z = planet_position(idx, orbit_phase)
  sc = radius / RADIUS
  sun = View(x, y, sc, z, planet.axial_tilt_deg).sun()
  zoom = 1 if anim is None else _camera_scale(anim["camera"])
  moons, shadows = _moons(planet, p, f_fast, orbital_phase(planet, f_slow), (x, y, sc, z), zoom=zoom)
  art = render_globe(planet, f_fast, f_slow, p, sun, shadows,
                     screen_scale=sc * zoom, detail="orrery", id_prefix=f"p{planet.index}_")
  placement = f"translate({x:.3f} {y:.3f}) scale({sc:.6f}) rotate({planet.axial_tilt_deg:g})"
  extent = {"saturn": 1.8, "uranus": 1.48}.get(planet.slug, 1.04)
  layers = [(z, _expose(group(placement, art), reveal), x, y, radius*extent)]
  moon_reveal = 1 if anim is None else anim["moons"][idx]
  for depth, node, mx, my, size in moons:
    layers.append((depth, _expose(group(placement, node), moon_reveal), mx, my, size))
  return layers


class SolarSystemWallpaper(PlanetWallpaper):
  index = 9
  slug = "solar-system"
  stem = "9-solar-system"
  title = "Solar System"
  status = "production"
  subtitle = "Eight worlds in orbit through sweeping currents of stardust"
  loop_frames = SYSTEM_FRAMES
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
    return "".join(_sun(palette, SvgIds(id_prefix), tau * f_fast / FAST_FRAMES,
                        tau * f_slow / SUN_FRAMES, 1 if anim is None else anim["sun"]))

  def draw_frame(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      anim: dict | None = None,
  ) -> bytes:
    ids = SvgIds("ss_")
    orbit_phase = tau * f_slow / self.loop_frames
    camera = 0 if anim is None else anim["camera"]
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{OUT_W}" height="{OUT_H}" viewBox="0 0 {CANVAS_W} {CANVAS_H}">'
    s += f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{palette.void}"/>'
    s += _camera(_stardust(palette, ids.prefix, 1 if anim is None else anim["dust"], f_slow), .54 * camera)
    s += _camera(_stars(tau * f_fast / FAST_FRAMES, palette, anim), .16 * camera)
    orbits = _orbits(orbit_phase, palette, None if anim is None else anim["orbits"])
    corona, photosphere = _sun(palette, ids, tau * f_fast / FAST_FRAMES,
                              tau * f_slow / SUN_FRAMES, 1 if anim is None else anim["sun"])
    layers = [(0, photosphere)]
    obstacles, moons = [], []
    for i in range(len(ORRERY_SPECS)):
      system = _planet(i, orbit_phase, f_fast, f_slow, palette, anim)
      for index, (z, node, x, y, radius) in enumerate(system):
        layers.append((z, node))
        if index == 0:
          obstacles.append((x, y, z, radius))
        else:
          moons.append((x, y, radius))
    belt = 1 if anim is None else anim["belt"]
    layers.extend(_asteroids(tau * f_slow / ASTEROID_FRAMES, palette, belt, obstacles, moons))
    bodies = "".join(node for _, node in sorted(layers, key=lambda layer: layer[0]))
    s += _camera(orbits + corona + bodies, camera)
    return (s + "</svg>").encode()

  def intro_params(self, k: int) -> dict:
    return orrery_intro_params(k, n_planets=len(ORRERY_SPECS), n_stars=len(STARS))

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import iframe_baseline_offset, video_keyframe_indices
    keyframes = video_keyframe_indices(video_path)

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

      offset = iframe_baseline_offset(change, keyframes, self.fast_frames, self.loop_frames)
      for k in range(0, self.loop_frames, self.fast_frames):
        nearby = median(change(k + j) for j in range(-5, 6) if j)
        step = change(k)
        expected = nearby + (offset if k in keyframes else 0.0)
        print(f"SolarSystem {name} RGB change at frame {k} {step:.3f}, expected {expected:.3f}")
        if not ((expected > 0 and 0.75 <= step / expected <= 1.25) or abs(step - expected) <= abs_tol):
          raise ValueError(f"SolarSystem {name} hesitates or jumps at frame {k} ({step:.3f} vs {expected:.3f})")

    check_crop("Sun", "420:420:1710:796", 420, 420)
    check_crop("Foreground Orbit", "900:260:1470:1240", 900, 260)
