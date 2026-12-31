from __future__ import annotations

import subprocess as sp
import unittest
from importlib import import_module
from math import atan2, cos, degrees, dist, hypot, radians, remainder, sin, sqrt, tau
from xml.etree import ElementTree as ET

from solar.base import FAST_FRAMES, RADIUS
from solar.catalog import list_wallpapers
from solar.geometry import SYSTEM_FRAMES, View
from solar.lighting import Sun, _planet_light, moon_light, render_planet_lighting, sunlit_rim_svg
from solar.orbits import SCALES, TRACKS, orbital_phase, positions
from solar.planets.saturn import OBLATE as SATURN_OBLATE, RING_RY_RATIO, SATURN_RING_SHADOW_BANDS
from solar.planets.solar_system import MOONS, ORRERY_SPECS, _moons, _planet, planet_position
from solar.planets.uranus import RING_RY_RATIO as URANUS_RING_RY, URANUS_RING_BANDS
from solar.raster import rasterize_svg_png, render_svg_raw_bgr0
from solar.svg import SvgIds
from solar.theme import hex_to_rgb, load_theme


def _raster_rgb(svg_body: str, width: int = 240, height: int = 240, viewbox: str = "-250 -250 500 500", bg: str = "#89b4fa") -> bytes:
  doc = (
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{viewbox}">'
      f'<rect x="-600" y="-600" width="1200" height="1200" fill="{bg}"/>{svg_body}</svg>'
  ).encode("utf-8")
  png = rasterize_svg_png(doc, width=width)
  return sp.check_output(
      ["ffmpeg", "-v", "error", "-i", "pipe:", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:"],
      input=png,
  )


def _pixel(raw: bytes, width: int, x: int, y: int) -> tuple[int, int, int]:
  i = (y * width + x) * 3
  return raw[i], raw[i + 1], raw[i + 2]


def _luma(rgb: tuple[int, int, int]) -> float:
  return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


class EclipseTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls) -> None:
    cls.palette = load_theme("catppuccin")
    cls.light_palette = load_theme("catppuccin-latte")

  def test_sunward_moon_casts_shadow_and_opposite_moon_goes_dark(self) -> None:
    sun = Sun(0, 1)
    shadow, coverage = sun.eclipse(0, 0, 320, 24, self.palette.ink, ids=SvgIds("t1_"))
    self.assertIn("<path", shadow)
    self.assertEqual(coverage, 0)
    self.assertEqual(sun.eclipse(0, 0, -320, 24, self.palette.ink), ("", 1))
    self.assertEqual(sun.eclipse(260, 0, 320, 24, self.palette.ink), ("", 0))
    self.assertEqual(Sun(0, -1).eclipse(0, 0, -320, 24, self.palette.ink), ("", 0))

  def test_penumbra_arrives_before_geometric_contact(self) -> None:
    sun = Sun(0, 1)

    def count_paths(offset: float) -> int:
      return sun.eclipse(RADIUS + offset, 0, 330, 30, self.palette.ink, ids=SvgIds(f"p_{int(offset)}_"))[0].count("<path")

    # Outside penumbra cone: zero shadow.
    self.assertEqual(count_paths(36), 0)
    # Penumbra touches before geometric contact (only penumbra disc).
    self.assertEqual(count_paths(31), 1)
    # Geometric contact adds core umbra disc inside the penumbra.
    self.assertEqual(count_paths(15), 2)
    self.assertEqual(count_paths(-60), 2)

  def test_inner_tracks_move_faster_and_close_exactly(self) -> None:
    for planet in list_wallpapers()[2:8]:
      with self.subTest(planet=planet.slug):
        tracks = TRACKS[planet.slug]
        self.assertEqual(len(tracks), planet.companion_count)
        self.assertEqual(len({t.radius for t in tracks}), len(tracks))
        rates = [abs(t.turns) for t in sorted(tracks, key=lambda t: t.radius)]
        self.assertTrue(all(a > b > 0 for a, b in zip(rates, rates[1:])))
        start = positions(planet, 0)
        before = start
        winding = [0.] * len(start)
        for k in range(1, planet.moon_frames + 1):
          after = positions(planet, orbital_phase(planet, k))
          for i, ((x, y, _), (u, v, z)) in enumerate(zip(before, after, strict=True)):
            self.assertAlmostEqual(hypot(u, v, z), tracks[i].radius)
            winding[i] += remainder(atan2(v, u) - atan2(y, x), tau)
          before = after
        for i, track in enumerate(tracks):
          self.assertLess(dist(start[i], before[i]), 1e-9)
          self.assertAlmostEqual(winding[i] / tau, track.turns)

  def test_partial_eclipse_changes_continuously_across_limb(self) -> None:
    sun = Sun(0, 1)
    fractions = [sun.eclipse(RADIUS + x, 0, -350, 30, self.palette.ink)[1] for x in range(-30, 31)]
    self.assertEqual((fractions[0], fractions[-1]), (1, 0))
    self.assertTrue(all(0 < a - b < .03 for a, b in zip(fractions, fractions[1:])))

  def test_saturn_shadows_follow_sun_on_both_surfaces(self) -> None:
    def shadows(angle: float):
      return Sun(angle, .35).ring_shadows(
          RING_RY_RATIO, 1, self.palette.ink, bands=SATURN_RING_SHADOW_BANDS, oblate=SATURN_OBLATE, ids=SvgIds("s_")
      )

    globe, rings = shadows(-60)
    other_globe, other_rings = shadows(120)
    self.assertIn("<path", globe)
    self.assertIn("<path", rings)
    self.assertNotEqual(globe, other_globe)
    self.assertNotEqual(rings, other_rings)
    self.assertEqual(Sun(0, 0).ring_shadows(RING_RY_RATIO, 0, self.palette.ink), ("", ""))
    sun_oblique = Sun(-60, .35)
    self.assertNotEqual(
        sun_oblique.ring_umbra_d(RING_RY_RATIO, 1, oblate=SATURN_OBLATE),
        sun_oblique.ring_umbra_d(RING_RY_RATIO, 1, oblate=1.0),
    )
    sun_eq = Sun(0, 0)
    self.assertEqual(
        sun_eq.ring_umbra_d(RING_RY_RATIO, 1, oblate=SATURN_OBLATE),
        sun_eq.ring_umbra_d(RING_RY_RATIO, 1, oblate=1.0),
    )
    saturn = list_wallpapers()[5]
    for frame in (576, 1152, 1728):
      with self.subTest(frame=frame):
        sun = View.at_frame(saturn, frame).sun()
        umbra_d = sun.ring_umbra_d(RING_RY_RATIO, 1.0, max_r=460, oblate=SATURN_OBLATE)
        solo = saturn.scene(frame, self.palette).decode()
        body = _planet(5, tau * frame / SYSTEM_FRAMES, frame % FAST_FRAMES, frame, self.palette, None)[0][1]
        self.assertIn(umbra_d, solo)
        self.assertIn(umbra_d, body)
        for suffix in ("front_ring_rsh_flt", "front_ring_rsh_lit_mask", "back_ring_rsh_flt", "back_ring_rsh_lit_mask"):
          self.assertIn(f'id="{suffix}"', solo)
          self.assertIn(f'id="p6_{suffix}"', body)
        self.assertNotIn(f'<path fill="{self.palette.ink}" fill-opacity="0.81"', solo)
        self.assertNotIn(f'<path fill="{self.palette.ink}" fill-opacity="0.81"', body)

  def test_solo_orbits_clear_each_other_and_exhibit_both_eclipses(self) -> None:
    for planet in list_wallpapers()[2:8]:
      with self.subTest(planet=planet.slug):
        module = import_module(type(planet).__module__)
        poses = (module.MOON_POS,) if planet.slug == "earth" else module.MOONS
        scale = SCALES[planet.slug]
        extent = {"saturn": 392, "uranus": 326}.get(planet.slug, RADIUS)
        for pose, point in zip(poses, positions(planet, 0), strict=True):
          self.assertGreater(hypot(*point) - pose[2] / scale, extent)
        samples = planet.moon_frames * 8
        padded = []
        for pose, track in zip(poses, TRACKS[planet.slug], strict=True):
          rate = abs(track.turns)
          for k, (rc, tc, rs, ts) in enumerate(track.precession, 1):
            rate += k * (hypot(rc, rs) + hypot(tc, ts))
          padded.append(pose[2] + scale * track.radius * rate * tau / (2 * samples))

        transit = eclipsed = False
        for k in range(samples):
          phase = tau * k / samples
          points = positions(planet, phase)
          for i, (x, y, z) in enumerate(points):
            self.assertLess(hypot(x, y) * scale + padded[i], 308)
            for j, (u, v, _) in enumerate(points[:i]):
              self.assertGreater(hypot(x - u, y - v) * scale, padded[i] + padded[j])
            if k % 64 == 0:
              radius = poses[i][2]
              sun = View.at_frame(planet, k / 8).sun()
              shadow, coverage = sun.eclipse(x, y, z, radius / scale, self.palette.ink)
              transit |= bool(shadow)
              eclipsed |= coverage > .95 and hypot(x, y) > RADIUS
        self.assertTrue(transit)
        self.assertTrue(eclipsed)

  def test_solo_and_system_share_the_same_sun(self) -> None:
    for idx, (planet, *_) in enumerate(ORRERY_SPECS):
      with self.subTest(planet=planet.slug):
        self.assertEqual(SYSTEM_FRAMES % planet.loop_frames, 0)
        for frame in range(SYSTEM_FRAMES):
          x, y, r, z = planet_position(idx, tau * frame / SYSTEM_FRAMES)
          expected = View(x, y, r / RADIUS, z, planet.axial_tilt_deg).sun()
          actual = View.at_frame(planet, frame % planet.loop_frames).sun()
          self.assertAlmostEqual(actual.elevation, expected.elevation)
          self.assertAlmostEqual(remainder(actual.angle - expected.angle, 360), 0)
        frame = 1754
        solo = planet.scene(frame, self.palette).decode()
        body = _planet(idx, tau * frame / SYSTEM_FRAMES, frame % FAST_FRAMES, frame, self.palette, None)[0][1]
        sun = View.at_frame(planet, frame).sun()
        self.assertIn('id="lit_term_blur"', solo)
        self.assertIn(f'id="p{planet.index}_lit_term_blur"', body)
        if planet.slug == "saturn":
          umbra_d = sun.ring_umbra_d(RING_RY_RATIO, 1.0, max_r=460, oblate=SATURN_OBLATE)
          self.assertIn(umbra_d, solo)
          self.assertIn(umbra_d, body)

  def test_inner_planets_use_centered_portraits(self) -> None:
    for planet in list_wallpapers()[:2]:
      svg = planet.scene(0, self.palette).decode()
      placement = f'translate(960 540) rotate({planet.axial_tilt_deg:g}) scale({SCALES[planet.slug]})'
      self.assertIn(placement, svg)

  def test_uranus_ring_shadows_follow_sun_and_clip_cleanly(self) -> None:
    def shadows(angle: float):
      return Sun(angle, .35).ring_shadows(
          URANUS_RING_RY, 1, self.palette.ink, bands=URANUS_RING_BANDS, max_r=380, ids=SvgIds("u_")
      )

    globe, rings = shadows(-60)
    other_globe, other_rings = shadows(120)
    self.assertIn("<path", globe)
    self.assertIn("<path", rings)
    self.assertNotEqual(globe, other_globe)
    self.assertNotEqual(rings, other_rings)
    self.assertEqual(
        Sun(0, 0).ring_shadows(URANUS_RING_RY, 0, self.palette.ink, bands=URANUS_RING_BANDS, max_r=380),
        ("", ""),
    )
    eq_globe, _ = Sun(90, 0.0).ring_shadows(
        URANUS_RING_RY, 1, self.palette.ink, bands=URANUS_RING_BANDS, max_r=380
    )
    self.assertEqual(eq_globe, "")
    uranus = list_wallpapers()[6]
    for frame in (384, 1152):
      with self.subTest(frame=frame):
        sun = View.at_frame(uranus, frame).sun()
        rsun = Sun(sun.angle - 82.0, sun.elevation)
        umbra_d = rsun.ring_umbra_d(URANUS_RING_RY, 1.0, max_r=380)
        solo = uranus.scene(frame, self.palette).decode()
        body = _planet(6, tau * frame / SYSTEM_FRAMES, frame % FAST_FRAMES, frame, self.palette, None)[0][1]
        self.assertIn(umbra_d, solo)
        self.assertIn(umbra_d, body)
        for suffix in ("front_ring_rsh_flt", "back_ring_rsh_flt"):
          self.assertIn(f'id="{suffix}"', solo)
          self.assertIn(f'id="p7_{suffix}"', body)

  def test_ringlets_and_gaps_survive_shading_in_both_views(self) -> None:
    from solar.planets.saturn import _saturn_rings
    from solar.planets.uranus import _vertical_ring

    # Resolve the ansa at high magnification. The background must remain
    # visible through the gaps even under the planet's shadow.
    for painter, ratio, tilt, bands, gaps in (
        (_saturn_rings, RING_RY_RATIO, 0, (251, 296, 334, 359, 380), (336, 376, 383)),
        (_vertical_ring, URANUS_RING_RY, -82, (240, 243, 246, 258, 263, 272, 275, 280, 285, 302),
         (241.5, 244.5, 251, 260.5, 268, 273.5, 277, 283, 287)),
    ):
      umbra = Sun(180, .1).ring_umbra_d(ratio, 1)
      for detail in ("hero", "orrery"):
        with self.subTest(tilt=tilt, detail=detail):
          art = painter(True, 0., 0., self.palette, SvgIds(), detail, umbra)
          svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1408" height="32" '
                 f'viewBox="224 0 176 4"><g transform="rotate({tilt})">{art}</g></svg>')
          raw = render_svg_raw_bgr0(svg.encode(), 1408, 32)
          def light(r):
            i = 4*(8*1408 + round((r-224)*8))
            return sum(raw[i:i+3])
          for r in bands:
            self.assertGreater(light(r), 0, r)
          for r in gaps:
            self.assertEqual(light(r), 0, r)
          self.assertIn('url(#front_ring_halftone)', art)

  def test_uranus_uses_one_ring_shadow_in_both_views(self) -> None:
    def paths(svg):
      for g in ET.fromstring(svg).iter():
        if g.get("filter", "").endswith("rsh_blur)"):
          return [child.get("d") for child in g]
      return []

    uranus = list_wallpapers()[6]
    # At 1029 a narrow sunlit sliver used to slip between overview samples.
    for frame in (384, 1029):
      with self.subTest(frame=frame):
        portrait = paths(uranus.scene(frame, self.palette))
        overview = _planet(6, tau*frame/SYSTEM_FRAMES, frame % FAST_FRAMES, frame, self.palette, None)
        self.assertTrue(portrait)
        self.assertEqual(portrait, paths(overview[0][1]))

  def test_uranus_epsilon_shadow_matches_the_visible_ring_in_both_views(self) -> None:
    # Reverse a ray from the cloud deck to the ring plane at 16 seconds.
    frame = 384
    uranus = list_wallpapers()[6]
    sun = View.at_frame(uranus, frame).sun()
    a = radians(sun.angle - 82)
    lx, ly, lz = sun.lateral*cos(a), sun.lateral*sin(a), sun.elevation
    ratio = URANUS_RING_RY
    rise = sqrt(1 - ratio**2)
    for name, svg in (
        ("portrait", uranus.scene(frame, self.palette)),
        ("overview", _planet(6, tau*frame/SYSTEM_FRAMES, 0, frame, self.palette, None)[0][1]),
    ):
      with self.subTest(view=name):
        shadows = next(
            g for g in ET.fromstring(svg).iter() if g.get("filter", "").endswith("rsh_blur)")
        )
        # Epsilon is the outermost band and the only one that widens.
        epsilon = shadows[-1].get("d")
        points = [tuple(map(float, xy.split(","))) for xy in epsilon[1:-1].split()]
        mid = len(points)//2
        # Both edges must meet at the visibility limit, without a closing chord.
        self.assertLess(dist(points[0], points[-1]), 1)
        self.assertLess(dist(points[mid-1], points[mid]), 1)
        for edge, is_outer in ((points[:mid], True), (points[mid:], False)):
          checked = 0
          for x, y in edge:
            z = sqrt(max(0, RADIUS**2 - x*x - y*y))
            # The limb and the terminator clip the bands. Only interior
            # points on the sunlit face must trace an actual ring edge.
            if min(z, x*lx + y*ly + z*lz) < .05*RADIUS:
              continue
            t = (rise*y - ratio*z) / (ratio*lz - rise*ly)
            u, v = x + lx*t, (y + ly*t)/ratio
            theta = atan2(v, u)
            extra = 3.25*(1 + cos(theta))
            self.assertAlmostEqual(hypot(u, v), 304+extra if is_outer else 290-.35*extra, delta=.06)
            checked += 1
          self.assertGreater(checked, 8)

  def test_orrery_exposes_shadow_and_eclipsed_portrait(self) -> None:
    for idx, moon, transit, eclipse in (
        (2, 0, 0, 1096), (3, 1, 621, 82), (4, 3, 0, 57), (4, 8, 87, 560),
        (5, 7, 8, 334), (6, 5, 144, 291), (7, 0, 43, 707),
    ):
      planet = ORRERY_SPECS[idx][0]
      self.assertIn(planet.slug, MOONS)

      def layers(frame: int):
        x, y, radius, z = planet_position(idx, tau * frame / SYSTEM_FRAMES)
        return _moons(planet, self.palette, frame % FAST_FRAMES, orbital_phase(planet, frame), (x, y, radius / RADIUS, z))

      shadows = layers(transit)[1]
      self.assertIn("<path", shadows)
      self.assertIn(f'id="p{planet.index}_msh', shadows)
      portraits, _ = layers(eclipse)
      self.assertIn(f'id="p{planet.index}_ml{moon}_mterm"', portraits[moon][1])
      self.assertIn(f'id="ml{moon}_mterm"', planet.scene(eclipse, self.palette).decode())

  # --- Pixel-level visual regression guards for the Unified Shadow Engine ---

  def test_each_moon_has_its_own_halftone_in_both_views(self) -> None:
    system = list_wallpapers()[-1].scene(0, self.palette).decode()
    for planet in list_wallpapers()[:-1]:
      if planet.slug not in MOONS:
        continue
      solo = planet.scene(0, self.palette).decode()
      for i, _, _ in MOONS[planet.slug]:
        for prefix, scene in (("", solo), (f"p{planet.index}_", system)):
          with self.subTest(planet=planet.slug, moon=i, prefix=prefix):
            screen = f'{prefix}ml{i}_halftone'
            self.assertEqual(scene.count(f'id="{screen}"'), 1)
            self.assertEqual(scene.count(f'fill="url(#{screen})"'), 1)

  def test_all_moons_have_a_rounded_base(self) -> None:
    # Isolate the ground under each moon's terrain. A plain ink fill cannot
    # show the day-night gradient in a dark theme, even with the right mask.
    strips = []
    names = []
    for planet in list_wallpapers():
      if planet.slug not in MOONS:
        continue
      layers, _ = _moons(planet, self.palette, 0, 0, (400., 500., .4, 0.))
      for i, (_, body, *_) in enumerate(layers):
        root = ET.fromstring(f"<svg>{body}</svg>")
        gradient = f"p{planet.index}_m{i}_ground{i}"
        ground = root.find(f'.//path[@fill="url(#{gradient})"]')
        self.assertIsNotNone(ground)
        strips.append(f'<g transform="translate({25+len(names)*50} 25)">')
        strips.append(ET.tostring(root.find(f'.//radialGradient[@id="{gradient}"]'), encoding="unicode"))
        strips.append(ET.tostring(ground, encoding="unicode"))
        strips.append("</g>")
        names.append((planet.slug, i))
    width = len(names) * 50
    raw = _raster_rgb("".join(strips), width, 50, f"0 0 {width} 50", self.palette.ink)
    for i, (slug, moon) in enumerate(names):
      with self.subTest(planet=slug, moon=moon):
        cx = 25 + i*50
        self.assertGreater(_luma(_pixel(raw, width, cx, 25)), _luma(_pixel(raw, width, cx+20, 25)) + 12)

  def test_moon_daylight_has_depth_in_both_views(self) -> None:
    # Light falls off across the sunlit hemisphere as well as at the terminator.
    for detail in ("hero", "orrery"):
      for angle, direction in ((0, 1), (180, -1)):
        with self.subTest(detail=detail, angle=angle):
          art = moon_light(Sun(angle, .6), 0., self.palette, detail=detail)
          raw = _raster_rgb(art, 100, 100, "-25 -25 50 50", self.palette.frost)
          peak, shoulder, night = (_luma(_pixel(raw, 100, 50 + direction*x, 50)) for x in (37, 0, -40))
          self.assertGreater(peak, shoulder + 10)
          self.assertGreater(shoulder, night + 40)

  def test_moon_dots_turn_with_the_light_and_disappear_in_totality(self) -> None:
    for mode, angle, size, pal in (("hero", 0, 96, self.palette), ("orrery", 90, 40, self.light_palette)):
      def dots(coverage):
        art = moon_light(Sun(angle, 0), coverage, pal, detail=mode, screen_radius=size/4)
        fill = 'fill="url(#ml_halftone)"'
        with_dots, plain = [
            _raster_rgb(body, size, size, "-24 -24 48 48", bg=pal.frost)
            for body in (art, art.replace(fill, 'fill="none"'))
        ]
        return [(i % size, i // size) for i in range(size**2)
                if plain[3*i] - with_dots[3*i] > 4]

      with self.subTest(mode=mode):
        marked = dots(0.)
        self.assertGreater(len(marked), .003 * size**2)
        for x, y in marked:
          self.assertLess(abs((x if angle == 0 else y) + .5 - size/2), .2*size)
        self.assertFalse(dots(1.))

  def test_halftone_follows_terminator_in_both_views(self) -> None:
    # At quarter phase the boundary is a diameter perpendicular to the Sun.
    # Compare to the same plate with just the print screen lifted out.
    for slug, angle, palette, detail, size in (
        ("mercury", 0, self.palette, "hero", 500),
        ("earth", 90, self.light_palette, "hero", 500),
        ("mercury", 0, self.palette, "orrery", 110),
        ("jupiter", 90, self.light_palette, "orrery", 420),
    ):
      with self.subTest(slug=slug, detail=detail):
        art = render_planet_lighting(Sun(angle, 0), palette, SvgIds("proof_"), slug=slug,
                                     detail=detail, screen_scale=size/1000)
        screen = next(node for node in ET.fromstring(f"<svg>{art}</svg>").iter()
                      if node.get("fill") == "url(#proof_halftone)")
        self.assertLessEqual(float(screen.get("fill-opacity")), .32)
        bare = art.replace('fill="url(#proof_halftone)"', 'fill="none"')
        pixels = _raster_rgb(art, size, size, bg=palette.frost)
        plain = _raster_rgb(bare, size, size, bg=palette.frost)
        marked = 0
        for y in range(size//5, 4*size//5):
          for x in range(size//5, 4*size//5):
            i = (y * size + x) * 3
            if plain[i] - pixels[i] > 6:
              marked += 1
              self.assertLess(abs((x if angle == 0 else y) - size/2), .15*size)
        self.assertGreater(marked, .002*size**2)

  def test_no_backlit_donut_on_planet_terminator(self) -> None:
    # Sun strongly behind the planet (el = -0.85, angle = 0 -> right limb sunlit, left interior & limb dark).
    svg = (
        f'<circle r="{RADIUS}" fill="{self.palette.peach}"/>'
        + render_planet_lighting(Sun(0.0, -0.85), self.palette, SvgIds("dn_"), slug="venus", detail="hero")
    )
    raw = _raster_rgb(svg, width=250, height=250, viewbox="-250 -250 500 500", bg=self.palette.void)
    # x = -0.90*R (~25px), x = -0.35*R (~86px), center x=0 (~125px)
    far_dark = _luma(_pixel(raw, 250, 26, 125))
    mid_dark = _luma(_pixel(raw, 250, 86, 125))
    sunlit_edge = _luma(_pixel(raw, 250, 234, 125))
    self.assertLessEqual(far_dark, mid_dark + 3.0, f"Backlit night limb brightened ({far_dark:.1f} vs {mid_dark:.1f})")
    self.assertGreater(sunlit_edge, mid_dark + 60.0)

  def test_no_double_darkening_in_unified_shadow_group(self) -> None:
    # Moon shadow overlapping deep night side must not crush darker than the night side itself.
    sun = Sun(0.0, -0.5)
    base_light = render_planet_lighting(sun, self.palette, SvgIds("nd1_"), slug="jupiter", detail="hero")
    dark_sh = '<circle cx="-110" cy="0" r="60" fill="#181826"/>'
    with_sh = render_planet_lighting(sun, self.palette, SvgIds("nd2_"), slug="jupiter", detail="hero", cast_shadows=dark_sh)
    raw_a = _raster_rgb(f'<circle r="{RADIUS}" fill="{self.palette.peach}"/>{base_light}', 250, 250, "-250 -250 500 500", self.palette.void)
    raw_b = _raster_rgb(f'<circle r="{RADIUS}" fill="{self.palette.peach}"/>{with_sh}', 250, 250, "-250 -250 500 500", self.palette.void)
    pa = _pixel(raw_a, 250, 70, 125)
    pb = _pixel(raw_b, 250, 70, 125)
    self.assertLessEqual(max(abs(a - b) for a, b in zip(pa, pb)), 2, f"Double-darkening detected: {pa} vs {pb}")

  def test_no_chromatic_mud_on_sunlit_blue_sphere(self) -> None:
    sun = Sun(0.0, 0.92)
    base = hex_to_rgb(self.palette.blue)
    svg = f'<circle r="{RADIUS}" fill="{self.palette.blue}"/>' + _planet_light(sun.angle, sun.elevation, self.palette, steps=64, ids=SvgIds("cm_"), slug="earth")
    raw = _raster_rgb(svg, 250, 250, "-250 -250 500 500", self.palette.void)
    subsolar = _pixel(raw, 250, 145, 125)
    # Blue channel must remain strongly dominant (no yellow wash muddying Earth/Neptune).
    self.assertGreater(subsolar[2] - subsolar[0], 70, f"Sunlit blue shifted muddy: {subsolar} vs {base}")
    self.assertLess(abs(subsolar[2] - base[2]), 18, f"Subsolar blue dimmed too much: {subsolar} vs {base}")

  def test_soft_ring_penumbra_and_untouched_gaps(self) -> None:
    saturn = list_wallpapers()[5]
    # Frame 1728 has prominent ring umbra cutting cleanly across Saturn's left back rings.
    svg = saturn.scene(1728, self.palette).decode()
    self.assertIn('operator="atop"', svg)
    # Render a standalone translucent band with ring_shadow_filter over a bright sky gap.
    from solar.lighting import ring_shadow_filter
    umbra = Sun(0.0, 0.35).ring_umbra_d(0.255, 1.0, max_r=460)
    r_defs, flt_id, _ = ring_shadow_filter(umbra, self.palette, SvgIds("rp_"), bounds=(-440, -150, 880, 300), blur_std=8.0)
    band = (
        f'<defs>{r_defs}</defs>'
        f'<g filter="url(#{flt_id})">'
        f'<rect x="-400" y="-40" width="800" height="80" fill="{self.palette.gold}" fill-opacity="0.55"/>'
        f'<rect x="-400" y="60" width="800" height="20" fill="{self.palette.gold}" fill-opacity="0"/>'
        f'</g>'
    )
    bg_hex = self.palette.sky_end
    bg_rgb = hex_to_rgb(bg_hex)
    raw = _raster_rgb(band, width=440, height=200, viewbox="-440 -100 880 200", bg=bg_hex)
    # Sky gap at y=70 (row 170) must remain 100% untouched even inside umbra!
    gap_rgb = _pixel(raw, 440, 60, 170)
    self.assertLessEqual(max(abs(a - b) for a, b in zip(gap_rgb, bg_rgb)), 1)
    # Sample across the entire band interior (x=20..420 -> viewBox -400..400) to capture the smooth penumbra edge.
    row_lumas = [_luma(_pixel(raw, 440, x, 100)) for x in range(24, 416, 2)]
    lo, hi = min(row_lumas), max(row_lumas)
    mid_vals = [v for v in row_lumas if lo + 0.15 * (hi - lo) < v < hi - 0.15 * (hi - lo)]
    self.assertGreaterEqual(len(mid_vals), 3, f"Ring shadow lacks smooth penumbra transition (range {lo:.1f}..{hi:.1f})")

  def test_sunlit_rim_peaks_on_sun_angle(self) -> None:
    target_deg = 35.0
    sun = Sun(target_deg, -0.35)
    rim = sunlit_rim_svg(sun, "#ffffff", self.palette, width=6.0, base_op=1.0, detail="hero")
    raw = _raster_rgb(rim, width=250, height=250, viewbox="-250 -250 500 500", bg="#000000")
    sx = 0.0
    sy = 0.0
    for deg in range(-180, 180, 2):
      rad = radians(deg)
      val = 0.0
      for r in (212.0, 214.0, 216.0, 218.0, 220.0, 222.0):
        px = int(round((r * cos(rad) + 250.0) * 250.0 / 500.0))
        py = int(round((r * sin(rad) + 250.0) * 250.0 / 500.0))
        val += _luma(_pixel(raw, 250, px, py))
      sx += val * cos(rad)
      sy += val * sin(rad)
    peak_ang = degrees(atan2(sy, sx))
    err = abs(remainder(peak_ang - target_deg, 360.0))
    self.assertLessEqual(err, 8.0, f"Sunlit rim centered at {peak_ang:.1f}° instead of {target_deg}°")

  def test_partial_lunar_eclipse_sweeps_curved_shadow_across_face(self) -> None:
    sun = Sun(0.0, 0.85)
    # Moon partially behind planet on right edge of shadow -> left vs right side must differ strongly!
    ml = moon_light(sun, 0.50, self.palette, ids=SvgIds("plm_"), eclipse_info=(222.0, 0.0, 26.0), blood_moon=True, detail="hero")
    raw = _raster_rgb(f'<circle r="24" fill="{self.palette.frost}"/>{ml}', width=120, height=120, viewbox="-30 -30 60 60", bg="#181826")
    left_luma = _luma(_pixel(raw, 120, 32, 60))
    right_luma = _luma(_pixel(raw, 120, 88, 60))
    self.assertGreater(abs(left_luma - right_luma), 25.0, f"Partial lunar eclipse looked flat ({left_luma:.1f} vs {right_luma:.1f})")

  def test_earth_city_lights_render_post_lighting_in_dark_mode_only(self) -> None:
    from solar.geometry import surface_frame
    earth = list_wallpapers()[2]
    sun = View.at_frame(earth, 1152).sun()
    sf = surface_frame(earth, 1152)
    dark_em = earth.render_emissive(0, sf, self.palette, detail="hero", sun=sun)
    light_em = earth.render_emissive(0, sf, self.light_palette, detail="hero", sun=sun)
    orrery_em = earth.render_emissive(0, sf, self.palette, detail="orrery", sun=sun)
    self.assertIn(self.palette.sun_core, dark_em)
    self.assertEqual(light_em, "")
    self.assertEqual(orrery_em, "")
    # Confirm emissive lights sit strictly AFTER the night terminator inside the globe clip.
    solo = earth.scene(1152, self.palette).decode("utf-8")
    self.assertGreater(solo.index(dark_em), solo.index('id="lit_term_blur"'))


if __name__ == "__main__":
  unittest.main()
