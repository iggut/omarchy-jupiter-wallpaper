from __future__ import annotations

import re
import subprocess
import unittest
from itertools import combinations
from math import cos, hypot, radians, sin, sqrt, tau

from solar.base import FAST_FRAMES, FPS, INTRO_FRAMES, RADIUS
from solar.encode import rasterize_svg
from solar.geometry import SPIN_TURNS, surface_frame
from solar.orbits import SCALES, orbital_phase, positions
from solar.lighting import _light_cap
from solar.planets.solar_system import (
    MOONS, ORRERY_SPECS, SolarSystemWallpaper,
    _asteroids, _moons, _orbits, _planet, _sun, planet_position,
)
from solar.svg import CANVAS_H, CANVAS_W, SvgIds
from solar.theme import list_themes, load_theme
from solar.verify import check_unique_svg_ids, verify_wallpaper


class SolarSystemTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls) -> None:
    cls.ss = SolarSystemWallpaper()
    cls.catppuccin = load_theme("catppuccin")

  def test_fullscreen_no_medallion_circle(self) -> None:
    self.assertEqual(self.ss.status, "production")
    svg = self.ss.scene(0, self.catppuccin).decode("utf-8")
    self.assertNotIn('id="disc"', svg)
    self.assertNotIn('clip-path="url(#disc)"', svg)

  def test_embeds_all_eight_planets_with_unique_ids(self) -> None:
    svg = self.ss.scene(0, self.catppuccin)
    check_unique_svg_ids(svg, "9-solar-system scene(0)")
    check_unique_svg_ids(self.ss.intro_frame(80, self.catppuccin), "9-solar-system intro(80)")
    text = svg.decode("utf-8")
    for idx in range(1, 9):
      self.assertIn(f'id="p{idx}_cut"', text)

  def test_moon_portraits_resolve_their_own_gradients_and_clips(self) -> None:
    svg = self.ss.scene(0, self.catppuccin).decode()
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    references = set(re.findall(r'url\(#([^)]+)\)', svg))
    self.assertFalse(references - ids)
    counts = {key: len(moons) for key, moons in MOONS.items()}
    self.assertEqual(counts, {"earth": 1, "mars": 2, "jupiter": 13, "saturn": 9,
                              "uranus": 7, "neptune": 5})
    for planet, *_ in ORRERY_SPECS:
      portraits = MOONS.get(planet.slug, ())
      self.assertEqual(len(portraits), planet.companion_count)
      for index, pose, radius in portraits:
        self.assertIn(f"p{planet.index}_m{index}_eye_gal", references)
        self.assertAlmostEqual(radius*SCALES[planet.slug], pose[2])

  def test_planets_stay_in_frame_and_clear_of_each_other(self) -> None:
    for frame in range(self.ss.loop_frames):
      phase = tau * frame / self.ss.loop_frames
      bodies = [planet_position(i, phase) for i in range(len(ORRERY_SPECS))]
      for x, y, r, _ in bodies:
        self.assertGreater(min(x, CANVAS_W - x, y, CANVAS_H - y), r, frame)
      # Transits across the Sun are intentional. Planet globes stay distinct.
      for (x, y, r, _), (u, v, s, _) in combinations(bodies, 2):
        self.assertGreater(hypot(x - u, y - v), r + s, frame)

  def test_shared_orbits_sync_at_every_solo_wrap(self):
    for planet, *_ in ORRERY_SPECS:
      if planet.slug not in MOONS:
        continue
      self.assertEqual(self.ss.loop_frames % planet.loop_frames, 0)
      for frame in range(0, self.ss.loop_frames, 23):
        phase = orbital_phase(planet, frame)
        x, y, r, z = planet_position(planet.index-1, tau*frame/self.ss.loop_frames)
        scale = r/RADIUS
        layers, _ = _moons(planet, self.catppuccin, frame % FAST_FRAMES, phase, (x, y, scale, z))
        solo = positions(planet, tau*(frame % planet.moon_frames)/planet.moon_frames)
        angle = radians(planet.axial_tilt_deg)
        for (i, _, _), (depth, _, mx, my, _) in zip(MOONS[planet.slug], layers, strict=True):
          u, v, d = solo[i]
          self.assertAlmostEqual((mx-x)/scale, u*cos(angle) - v*sin(angle))
          self.assertAlmostEqual((my-y)/scale, u*sin(angle) + v*cos(angle))
          self.assertAlmostEqual((depth-z)/scale, d)

  def test_system_moons_clear_other_globes_and_each_other(self):
    for frame in range(self.ss.loop_frames):
      bodies = [planet_position(i, tau*frame/self.ss.loop_frames) for i in range(8)]
      moons = []
      for parent, (planet, *_) in enumerate(ORRERY_SPECS):
        if planet.slug not in MOONS:
          continue
        points = positions(planet, orbital_phase(planet, frame))
        x, y, radius, _ = bodies[parent]
        angle = radians(planet.axial_tilt_deg)
        scale = radius/RADIUS
        for index, _, size in MOONS[planet.slug]:
          u, v, _ = points[index]
          mx = x + scale*(u*cos(angle) - v*sin(angle))
          my = y + scale*(u*sin(angle) + v*cos(angle))
          self.assertGreater(min(mx, my, CANVAS_W-mx, CANVAS_H-my), scale*size + 12, frame)
          moons.append((mx, my, scale*size, parent))
          for j, (px, py, r, _) in enumerate(bodies):
            if j != parent:
              self.assertGreater(hypot(mx-px, my-py), r + scale*size + 15, frame)
      for (x, y, r, i), (u, v, s, j) in combinations(moons, 2):
        margin = 0 if i == j else 15
        self.assertGreater(hypot(x-u, y-v), r+s+margin, frame)

  def test_orbits_sun_and_moons_keep_their_own_clocks(self) -> None:
    from solar.planets.solar_system import ASTEROID_FRAMES
    self.assertEqual(self.ss.loop_frames, 96 * FPS)
    self.assertEqual(ASTEROID_FRAMES, self.ss.loop_frames)
    self.assertEqual([spec[3] for spec in ORRERY_SPECS], [3, 2, 1, 1, 1, 1, 1, 1])
    # Sample well into the second half, away from any clock boundary.
    frame = 71 * FPS + 5
    fast = frame % FAST_FRAMES
    p = self.catppuccin
    scene = self.ss.scene(frame, p).decode()
    orbit = tau * frame / (96 * FPS)
    self.assertTrue(_orbits(orbit, p, 1) in scene)
    for layer in _sun(p, SvgIds("ss_"), tau * fast / FAST_FRAMES, tau * frame / (48 * FPS), 1):
      self.assertIn(layer, scene)
    for idx, (planet, *_) in enumerate(ORRERY_SPECS):
      with self.subTest(planet=planet.slug):
        x, y, radius, z = planet_position(idx, orbit)
        self.assertTrue(f'translate({x:.3f} {y:.3f})' in scene)
        if planet.slug in MOONS:
          portraits, shadows = _moons(planet, p, fast, orbital_phase(planet, frame), (x, y, radius / RADIUS, z))
          self.assertTrue(shadows in scene)
          for _, node, *_ in portraits:
            self.assertTrue(node in scene)

  def test_asteroid_clearance_uses_line_of_sight_depth(self):
    def rocks(obstacles):
      return list(_asteroids(0, self.catppuccin, 1, obstacles))

    z, node = rocks([])[0]
    match = re.search(r"translate\(([-.0-9]+) ([-.0-9]+)\)", node)
    x, y = map(float, match.groups())
    self.assertNotIn(z, [depth for depth, _ in rocks([(x, y, z, 40)])])
    self.assertIn((z, node), rocks([(x, y, z+200, 40)]))
    # At moon scale even a distant rock could hide the portrait.
    belt = _asteroids(0, self.catppuccin, 1, [], [(x, y, 6)])
    self.assertNotIn(z, [depth for depth, _ in belt])

  def test_intro_before_planets_arrive(self):
    self.assertIn(b"<svg", self.ss.intro_frame(20, self.catppuccin))

  def test_mercury_stays_in_front_of_the_corona_when_it_crosses_depth_zero(self) -> None:
    p = self.catppuccin
    _, _, _, turns, origin = ORRERY_SPECS[0]
    crossing = (tau / 2 - radians(origin)) / turns * self.ss.loop_frames / tau
    for f in (crossing - 1, crossing + 1):
      x, y, _, depth = planet_position(0, tau * f / self.ss.loop_frames)
      mercury = f'translate({x:.3f} {y:.3f})'
      corona, disc = _sun(p, SvgIds("ss_"), tau * f / FAST_FRAMES, tau * f / (48 * FPS), 1)
      scene = self.ss.scene(f, p).decode()
      self.assertLess(scene.index(corona), scene.index(mercury))
      self.assertEqual(scene.index(disc) < scene.index(mercury), depth >= 0)

  def test_planet_spin_order_and_retrograde_clock(self) -> None:
    self.assertEqual(SPIN_TURNS[4], SPIN_TURNS[5])
    self.assertGreater(SPIN_TURNS[4], SPIN_TURNS[7])
    self.assertEqual(SPIN_TURNS[7], SPIN_TURNS[6])
    self.assertGreater(SPIN_TURNS[7], SPIN_TURNS[2])
    self.assertEqual(SPIN_TURNS[2], SPIN_TURNS[3])
    self.assertGreater(SPIN_TURNS[2], SPIN_TURNS[1])
    self.assertGreater(SPIN_TURNS[1], SPIN_TURNS[0])
    self.assertGreaterEqual(SPIN_TURNS[0], 1)
    for idx, (planet, *_) in enumerate(ORRERY_SPECS):
      with self.subTest(planet=planet.slug):
        self.assertEqual(surface_frame(planet, 0), surface_frame(planet, self.ss.loop_frames))
        direction = -1 if planet.slug == "uranus" else 1
        self.assertAlmostEqual(surface_frame(planet, 1) / planet.surface_frames,
                               direction * SPIN_TURNS[idx] / self.ss.loop_frames % 1)

  def test_same_rotating_globe_in_both_views(self) -> None:
    from solar.orbits import render_globe
    from solar.geometry import View
    for idx, (planet, *_) in enumerate(ORRERY_SPECS):
      self.assertEqual(planet.loop_frames, self.ss.loop_frames)
      for k in (37.5, 1152, 2303):
        with self.subTest(planet=planet.slug, frame=k):
          solo = planet.scene(k, self.catppuccin).decode()
          sun = View.at_frame(planet, k).sun()
          hero_globe = render_globe(planet, k % FAST_FRAMES, k, self.catppuccin, sun, "", detail="hero", id_prefix="h_")
          orrery_node = _planet(idx, tau*k/self.ss.loop_frames, k % FAST_FRAMES, k,
                                self.catppuccin, None)[0][1]
          body = orrery_node.split(">", 1)[1][:-4].replace(f"p{planet.index}_", "")
          # Both views share exact outline thickness, tilt, clock, and sun direction.
          self.assertEqual(body.count('stroke-width="4" stroke-opacity=".78"'), 1)
          self.assertEqual(solo.count('stroke-width="4" stroke-opacity=".78"'), 1)
          self.assertGreaterEqual(len(hero_globe), len(body))
          # Verify rasterized downscaled globe alignment matches closely across hero & orrery.
          if k == 1152:
            def _raster_globe(inner_svg: str) -> bytes:
              doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" '
                     f'viewBox="-240 -240 480 480"><rect x="-240" y="-240" width="480" height="480" fill="{self.catppuccin.void}"/>'
                     f'{inner_svg}</svg>').encode()
              png = rasterize_svg(doc)
              return subprocess.check_output(
                  ["ffmpeg", "-v", "error", "-i", "pipe:", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:"],
                  input=png)
            h_px = _raster_globe(hero_globe)
            o_px = _raster_globe(body)
            diff = sum(abs(a - b) for a, b in zip(h_px, o_px)) / len(h_px)
            self.assertLess(diff, 7.5, f"{planet.slug}: hero vs orrery globe drift={diff:.2f}")
    # Keep 9-solar-system SVG lean (< 2.5 MB) for fast rendering.
    ss_svg = self.ss.scene(0, self.catppuccin)
    self.assertLess(len(ss_svg), 2_500_000, f"9-solar-system SVG too large: {len(ss_svg)} bytes")

  def test_projected_light_caps_match_surface_normals(self) -> None:
    # Check the actual rendered caps at crescent, quarter and gibbous phases.
    cases = ((-1, .1), (-.999, .01), (1, .4), (.999, .01), (-.8, 0), (0, 0), (.8, 0), (-.8, .4), (0, .4), (.8, .4), (.8, .85))
    size = 100
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size * len(cases)}">']
    svg.append('<rect width="100%" height="100%" fill="black"/>')
    for row, (z, level) in enumerate(cases):
      svg.append(f'<path transform="translate(50 {size*row + 50}) scale({50/RADIUS})" '
                 f'fill="white" d="{_light_cap(level, z)}"/>')
    png = rasterize_svg(("".join(svg) + "</svg>").encode())
    pixels = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", "pipe:", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:"],
        input=png)
    for row, (z, level) in enumerate(cases):
      for py in range(5, 100, 5):
        for px in range(5, 100, 5):
          x, y = (px - 49.5) / 50, (py - 49.5) / 50
          if x*x + y*y > .90:
            continue
          dot = x * sqrt(1 - z*z) + z * sqrt(1 - x*x - y*y)
          if abs(dot - level) > .04:
            self.assertEqual(pixels[(row*size + py)*size + px] > 127, dot >= level,
                             (z, level, px, py))

  def test_unwrapped_loop_dual_clock_and_intro_handoff(self) -> None:
    res = verify_wallpaper(self.ss, self.catppuccin)
    self.assertTrue(res["unique_ids"])
    self.assertTrue(res["unwrapped_loop"])
    self.assertTrue(res["dual_clock"])
    self.assertTrue(res["intro_handoff"])
    self.assertNotEqual(self.ss.scene(0, self.catppuccin), self.ss.scene(FAST_FRAMES, self.catppuccin))
    self.assertEqual(self.ss.intro_frame(INTRO_FRAMES - 1, self.catppuccin), self.ss.scene(0, self.catppuccin))

  def test_renders_across_dark_light_and_monochrome_themes(self) -> None:
    available = set(list_themes())
    targets = [t for t in ("catppuccin", "tokyo-night", "gruvbox", "catppuccin-latte", "rose-pine", "vantablack") if t in available]
    rendered = {}
    for slug in targets:
      pal = load_theme(slug)
      png = rasterize_svg(self.ss.scene(0, pal), width=320)
      self.assertTrue(png.startswith(b"\x89PNG"))
      rendered[slug] = png
    if len(rendered) > 1:
      self.assertEqual(len(set(rendered.values())), len(rendered))


if __name__ == "__main__":
  unittest.main()
