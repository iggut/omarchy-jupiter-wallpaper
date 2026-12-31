from __future__ import annotations

import re
import subprocess
import unittest
import xml.etree.ElementTree as ET
from itertools import combinations
from math import atan2, cos, hypot, radians, sin, sqrt, tau

from solar.asteroids import asteroid
from solar.base import FAST_FRAMES, FPS, INTRO_FRAMES, RADIUS
from solar.encode import rasterize_svg
from solar.geometry import SPIN_TURNS, View, surface_frame
from solar.orbits import SCALES, orbital_phase, positions, render_globe
from solar.raster import render_svg_raw_bgr0
from solar.lighting import Sun, _light_cap
from solar.planets.neptune import _adams_arcs
from solar.planets.solar_system import (
    MOONS, ORRERY_SPECS, SolarSystemWallpaper,
    _asteroids, _moons, _orbits, _planet, _sun, planet_position,
)
from solar.svg import CANVAS_H, CANVAS_W, SvgIds
from solar.sun import SUN_RADIUS, _surface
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

  def test_moon_terrain_and_ink_match_across_views(self) -> None:
    # Compare the clipped surface before the eyes and the scale-dependent
    # halftone are applied. Use a moving frame so the projection matters.
    def terrain(scene, clip):
      layer = scene.find(f'.//{{*}}g[@clip-path="url(#{clip})"]')
      self.assertIsNotNone(layer)
      self.assertGreater(len(layer), 1)
      self.assertEqual(layer[-1].get("stroke"), self.catppuccin.ink)
      return [ET.tostring(node) for node in layer]

    frame = 110
    overview = ET.fromstring(self.ss.scene(frame, self.catppuccin))
    for planet, *_ in ORRERY_SPECS:
      if planet.slug not in MOONS:
        continue
      portrait = ET.fromstring(planet.scene(frame, self.catppuccin))
      for i, _, _ in MOONS[planet.slug]:
        with self.subTest(planet=planet.slug, moon=i):
          self.assertEqual(terrain(overview, f"p{planet.index}_m{i}_m{i}"), terrain(portrait, f"m{i}"))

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
    self.assertTrue(_orbits(orbit, p) in scene)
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

  def test_asteroid_shapes_stay_with_their_orbits(self):
    def belt(w):
      return [node for _, node in _asteroids(w, self.catppuccin, 1, [])]

    def outlines(nodes):
      return [ET.fromstring(n).find(".//clipPath/path").get("d") for n in nodes]

    start = belt(0)
    self.assertEqual(len(start), 84)
    self.assertEqual(start, belt(tau))
    self.assertEqual(outlines(start), outlines(belt(1.61)))
    self.assertEqual(len(set(outlines(start))), len(start))
    self.assertFalse(list(_asteroids(0, self.catppuccin, 0, [])))

  def test_asteroid_light_follows_the_sun_as_rocks_spin(self):
    for phase in (0, 2.13):
      for z, node in _asteroids(phase, self.catppuccin, 1, []):
        root = ET.fromstring(node)
        x, y, spin, scale = map(float, re.findall(r"[-.\d]+", root.get("transform")))
        sun = View(x, y, scale, z, spin).sun()
        terminator = root.find(".//g[@clip-path]/g[@fill]/g[@transform]")
        angle = float(terminator.get("transform").removeprefix("rotate(").removesuffix(")"))
        self.assertAlmostEqual(cos(radians(angle - sun.angle)), 1., places=6)

  def test_asteroid_daylight_and_print_screen(self):
    # Reverse the light on the same stone, leaving the terrain fixed.
    def sample(angle, elevation):
      rock = asteroid(10, 4.5, Sun(angle, elevation), self.catppuccin)
      svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" '
             f'viewBox="-32 -32 64 64">{rock}</svg>')
      pixels = render_svg_raw_bgr0(svg.encode(), 64, 64)
      def light(start):
        return sum(pixels[(y*64+x)*4+1] for y in range(20, 44) for x in range(start, start+14))
      dots = ET.fromstring(svg).findall(".//{*}g[@fill-opacity='.28']/{*}circle")
      return light(16), light(34), len(dots)

    left, right, dots = sample(0, 0)
    self.assertGreater(right, left * 1.4)
    self.assertGreater(dots, 0)
    left, right, _ = sample(180, 0)
    self.assertGreater(left, right * 1.4)
    front = sample(0, 1)
    back = sample(0, -1)
    self.assertGreater(sum(front[:2]), 2*sum(back[:2]))
    self.assertEqual(front[2] + back[2], 0)

  def test_intro_pulls_back_once_and_paints_the_worlds_in_order(self):
    frames = [self.ss.intro_params(k) for k in range(INTRO_FRAMES)]
    self.assertGreater(frames[0]["camera"], 0)
    self.assertEqual(frames[-1]["camera"], 0)
    for prev, cur in zip(frames, frames[1:]):
      self.assertLessEqual(cur["camera"], prev["camera"])
      for key in ("sun", "dust", "belt", "pinpricks"):
        self.assertLessEqual(prev[key], cur[key])
      for key in ("orbits", "planets", "moons", "stars"):
        for a, b in zip(prev[key], cur[key], strict=True):
          self.assertTrue(0 <= a <= b <= 1)
    for idx in range(len(ORRERY_SPECS)):
      trace, globe, satellites = [
          next(k for k, params in enumerate(frames) if params[key][idx] > 0)
          for key in ("orbits", "planets", "moons")
      ]
      self.assertLess(trace, globe)
      self.assertLess(globe, satellites)
      if idx:
        self.assertGreater(globe, previous_globe)
      previous_globe = globe

  def test_intro_leaves_orbit_positions_and_final_motion_intact(self):
    p = self.catppuccin
    early = self.ss.intro_frame(18, p)
    self.assertIn(b'id="ss_photosphere"', early)
    self.assertNotIn(b'id="p1_cut"', early)
    # Even a partly exposed giant occupies its real orbit under the camera.
    anim = self.ss.intro_params(63)
    self.assertTrue(0 < anim["planets"][4] < 1)
    f = self.ss.loop_frames - 80
    x, y, *_ = planet_position(4, tau * f / self.ss.loop_frames)
    self.assertIn(f'translate({x:.3f} {y:.3f})'.encode(), self.ss.scene(f, p, anim))
    # Compare the actual artwork before the final frame override can hide a
    # discontinuity. The pullback must already be over while the orbits move.
    for k, f in ((INTRO_FRAMES - 12, -8.8), (INTRO_FRAMES - 2, -.8)):
      self.assertEqual(self.ss.scene(f, p, self.ss.intro_params(k)), self.ss.scene(f, p))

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

  def test_sun_is_luminous_with_a_shaded_printed_limb(self):
    # Sample all four quadrants. A displaced highlight like a planet's would
    # leave a bright edge on one side and a dark edge on the other.
    for theme in ("catppuccin", "catppuccin-latte"):
      wp = self.ss
      for frame in (0, 379, 774):
        body = wp.render_body(frame % FAST_FRAMES, frame, load_theme(theme))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="320" '
               f'viewBox="800 343 320 320">{body}</svg>').encode()
        pixels = render_svg_raw_bgr0(svg, 320, 320)
        for quadrant in range(4):
          def brightness(r):
            total = 0
            for step in range(64):
              a = tau * (64*quadrant + step) / 256
              x, y = int(160+r*cos(a)), int(160+r*sin(a))
              total += pixels[4*(320*y+x)+1]
            return total / 64
          self.assertGreater(brightness(42), brightness(107) + 25, (theme, frame, quadrant))
        self.assertIn('url(#sun_halftone)', body)

  def test_sunspots_foreshorten_and_vanish_on_the_far_side(self):
    # The projected area of a patch scales by the cosine to the viewer.
    for angle in range(-180, 181, 15):
      for latitude in (-22, 0, 18):
        _, _, mu, a, b, c, d = _surface(radians(angle), radians(latitude))
        self.assertAlmostEqual(a*d - b*c, mu)
    p = self.catppuccin
    def spots(t):
      art = self.ss.render_body(0, t*FPS, p)
      return [list(map(float, m.split())) for m in re.findall(r'transform="matrix\(([^)]+)\)', art)]

    initial = spots(0)
    self.assertTrue(initial)
    self.assertNotEqual(initial, spots(12))
    self.assertEqual(initial, spots(48))
    for t in range(0, 48, 3):
      for a, b, c, d, x, y in spots(t):
        self.assertGreater(a*d - b*c, 0)
        self.assertLessEqual(hypot(x, y), SUN_RADIUS + .001)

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

  def test_dust_rings_wrap_the_globe_in_both_views(self):
    for idx in (4, 7):
      planet = ORRERY_SPECS[idx][0]
      for f in (0, 561, 1165):
        solo = planet.scene(f, self.catppuccin).decode()
        tiny = _planet(idx, tau*f/self.ss.loop_frames, f % FAST_FRAMES, f, self.catppuccin, None)[0][1]
        shapes = []
        for svg, prefix in ((solo, ""), (tiny, f"p{idx+1}_")):
          with self.subTest(planet=planet.slug, frame=f, prefix=prefix):
            self.assertIn(f'id="{prefix}dust_shadow"', svg)
            back = svg.index(f'id="{prefix}dust_back"')
            front = svg.index(f'id="{prefix}dust_front"')
            self.assertLess(back, svg.index(f'id="{prefix}ball"'))
            self.assertLess(svg.index(f'id="{prefix}lit_halftone"'), front)
            root = ET.fromstring(svg)
            rings = [root.find(f'.//*[@id="{prefix}dust_{side}"]') for side in ("back", "front")]
            self.assertTrue(all(g.get("mask") == f"url(#{prefix}dust_shadow)" for g in rings))
            shapes.append([[p.get("d") for p in g.iter() if p.get("d")] for g in rings])
            self.assertTrue(all(len(side) >= 5 for side in shapes[-1]))
        self.assertEqual(len(shapes), 2)
        self.assertEqual(shapes[0], shapes[1])

  def test_adams_arcs_stay_clustered_across_the_ring_ends(self):
    # The longest arc straddles each end of the ellipse in turn. The
    # foreground and background pieces should meet at the same radii.
    for phase in (0., tau/2):
      halves = _adams_arcs(phase, self.catppuccin)
      self.assertEqual(halves, _adams_arcs(phase + tau, self.catppuccin))
      crossings = []
      for side, svg in zip((-1, 1), halves):
        edge = []
        for contour in re.findall(r'd="M([^Z]+)Z"', svg):
          for point in contour.split():
            x, y = map(float, point.split(","))
            self.assertGreaterEqual(side*y, 0.)
            radius = hypot(x, y/.22)
            self.assertLess(abs(radius - 338), 2.5)
            angle = (atan2(y/.22, x) - phase + tau/2) % tau - tau/2
            self.assertTrue(radians(-5) < angle < radians(35))
            if y == 0:
              edge.append(x)
        crossings.append(sorted(edge))
      self.assertEqual(len(crossings[0]), 2)
      self.assertEqual(crossings[0], crossings[1])

  def test_projected_outlines_hold_their_weight_in_both_views_and_intros(self):
    # Measure the emitted transform chain. An identical local stroke-width
    # would be much heavier on a portrait or a nearby gas giant.
    def projected_ink(node, scale=1.):
      for factor in re.findall(r"scale\(([-.\d]+)\)", node.get("transform", "")):
        scale *= float(factor)
      if node.get("id", "").endswith("_lit_halftone") and node.get("id").startswith("p"):
        tile = float(node.get("width"))
        repeat = float(node.get("patternTransform").removeprefix("scale(").removesuffix(")"))
        yield "halftone", tile * repeat * scale
      if node.get("id", "").endswith(("_ring_halftone", "dust_halftone")):
        tile = float(node.get("width"))
        repeat = float(node.get("patternTransform").removeprefix("scale(").removesuffix(")"))
        yield "ring dots", tile * repeat * scale
      if re.fullmatch(r"(?:p\d+_)?ml\d+_halftone", node.get("id", "")):
        repeat = float(node.get("patternTransform").removeprefix("scale(").removesuffix(")"))
        # A moon is drawn in a local radius of 24. Check the actual on-screen
        # pitch even for the smallest moons and during the introductory zoom.
        pixels = 2 * scale * float(node.get("width")) * repeat
        self.assertAlmostEqual(pixels, max(5., 6.4*scale), places=3)
      if node.get("stroke") == self.catppuccin.ink:
        if node.get("stroke-opacity") == ".78" and node.get("rx") == str(RADIUS):
          yield "limb", scale * float(node.get("stroke-width"))
        if node.get("stroke-opacity") == "0.68" and node.tag.endswith("}path"):
          yield "ring", scale * float(node.get("stroke-width"))
      for child in node:
        yield from projected_ink(child, scale)

    for wp in [self.ss, *(planet for planet, *_ in ORRERY_SPECS)]:
      expected = ["limb"] * (8 if wp is self.ss else 1)
      if wp is self.ss:
        expected += ["ring", "ring dots"] * 4 + ["halftone"] * 8 + ["ring dots"] * 2
      elif wp.slug in ("saturn", "uranus"):
        expected += ["ring", "ring dots"] * 2
      elif wp.slug in ("jupiter", "neptune"):
        expected += ["ring dots"]
      for name, svg in (("orbit", wp.scene(37.5, self.catppuccin)),
                        ("opposite", wp.scene(1152, self.catppuccin)),
                        ("intro", wp.intro_frame(81 if wp is self.ss else 15, self.catppuccin))):
        with self.subTest(planet=wp.slug, phase=name):
          ink = list(projected_ink(ET.fromstring(svg)))
          self.assertCountEqual([kind for kind, _ in ink], expected)
          for kind, width in ink:
            self.assertAlmostEqual(width, {"limb": 1., "ring": .75, "halftone": 4., "ring dots": 2.8}[kind], places=4)

  def test_same_rotating_globe_in_both_views(self) -> None:
    def raster_globe(inner_svg):
      doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" '
             f'viewBox="-240 -240 480 480"><rect x="-240" y="-240" width="480" height="480" fill="{self.catppuccin.void}"/>'
             f'{inner_svg}</svg>').encode()
      pixels = render_svg_raw_bgr0(doc, 96, 96)
      return pixels[0::4] + pixels[1::4] + pixels[2::4]

    for idx, (planet, *_) in enumerate(ORRERY_SPECS):
      self.assertEqual(planet.loop_frames, self.ss.loop_frames)
      for k in (0, 37.5, 1152, 2303):
        with self.subTest(planet=planet.slug, frame=k):
          view = View.at_frame(planet, k)
          # Include the same transits in both renders, especially Luna's
          # shadow on the early frames of Earth's sunlit hemisphere.
          _, shadows = _moons(planet, self.catppuccin, k % FAST_FRAMES, orbital_phase(planet, k),
                              (view.x, view.y, view.scale, view.z))
          hero_globe = render_globe(planet, k % FAST_FRAMES, k, self.catppuccin, view.sun(), shadows,
                                    screen_scale=view.scale, detail="hero", id_prefix="h_")
          orrery_node = _planet(idx, tau*k/self.ss.loop_frames, k % FAST_FRAMES, k,
                                self.catppuccin, None)[0][1]
          body = orrery_node.split(">", 1)[1][:-4].replace(f"p{planet.index}_", "")
          self.assertGreaterEqual(len(hero_globe), len(body))
          # At the same apparent size, the extra marks should resolve into
          # the same broad shapes on both the day and night hemispheres.
          self.assertIn('id="h_lit_halftone"', hero_globe)
          self.assertIn('id="lit_halftone"', body)
          h_px = raster_globe(hero_globe)
          o_px = raster_globe(body)
          diff = sum(abs(a - b) for a, b in zip(h_px, o_px)) / len(h_px)
          self.assertLess(diff, 7.5, f"{planet.slug}: hero vs orrery globe drift={diff:.2f}")
    # Keep 9-solar-system SVG lean (< 2.5 MB) with zero redundant defs, empty paths, or dangling refs.
    ss_svg = self.ss.scene(0, self.catppuccin)
    self.assertLess(len(ss_svg), 2_500_000, f"9-solar-system SVG too large: {len(ss_svg)} bytes")
    ss_txt = ss_svg.decode("utf-8")
    ss_root = ET.fromstring(ss_svg)
    ss_ids = {el.get("id") for el in ss_root.iter() if el.get("id")}
    self.assertEqual(set(re.findall(r"url\(#([^)]+)\)", ss_txt)) - ss_ids, set())
    self.assertFalse([el for el in ss_root.iter() if el.tag.endswith("}path") and el.get("d") == ""])
    self.assertFalse([i for i in ss_ids if re.search(r"_m\d+_(sky|shade|eye)$", i) or "solar_face" in i])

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
